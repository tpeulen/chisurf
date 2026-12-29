"""Pure EMTK Help Browser and Documentation Assistant.

Provides an immediate-mode documentation reader, table-of-contents navigator,
live search, markdown source editor, and AI-grounded Ask Assistant with zero Qt
dependencies.
"""

from __future__ import annotations

import getpass
import json
import logging
import pathlib
import re
import threading
from collections.abc import Sequence
from dataclasses import dataclass, field
from functools import lru_cache
from queue import Empty, Queue
from typing import TYPE_CHECKING, Callable

from emtk import im
from emtk import style as _style
from emtk.app import ImApp
from emtk.dialog_window import DialogWindow
from emtk.docking import DockManager, Region, Split
from emtk.i18n import tr
from emtk.im_core import Col
from emtk.texture import Texture
from emtk.type_scale import math_args, pop_text_style, push_text_style, ui_font_pt
from emtk.widgets.chat import ChatHistory, draw_chat_input_bar, draw_chat_transcript
from emtk.widgets.text_editor import TextEditor

from chisurf.core.support.weak_registry import WeakOrderedRegistry
from chisurf.emtk.help_guide import EmTkGuidedTour, literal_asterisks
from chisurf.emtk.plot_ink import LEAST_FOR_TEXT, readable, readable_text
from chisurf.plugins.core.help.api import io as help_io
from chisurf.plugins.core.help.api import review as help_review
from chisurf.plugins.core.help.api import search as help_search
from chisurf.plugins.core.help.api import toc as help_toc
from chisurf.plugins.core.help.api.mathtext import _unicode_fallback, html_math, normalise_latex
from chisurf.plugins.core.help.api.xref import document_reference, resolve_document, resolve_ref
from chisurf.plugins.core.help.gui.ask_text import EMPTY_STATE, compose_answer
from chisurf.plugins.core.help.gui.reader import (
    MAX_TEXT_WIDTH,
    FigureViewer,
    figure_size,
    load_figure,
    measure_margin,
)
from chisurf.plugins.emtk_layout import SHORTCUT, action_button, open_menu_below, window_size

if TYPE_CHECKING:
    from chisurf.plugins.ai_settings.gui.app import AISettingsApp

_LOGGER = logging.getLogger(__name__)


@lru_cache(maxsize=8192)
def _resolved(path: str | pathlib.Path) -> str:
    """``str(Path(path).resolve())``, remembered.

    The tree, the breadcrumb and the page order compare every node's file against the open
    page on every frame; resolving each one walks the file system (``realpath``), several
    hundred times a frame for the full documentation tree. A documentation path does not
    move while the reader is open.
    """
    return str(pathlib.Path(path).resolve())


START_PAGES = [
    (
        "docs/getting_started/index.md",
        "Getting Started",
        "Install, launch, and find your way around",
    ),
    (
        "docs/manual/data_import.md",
        "Data Import",
        "Import TTTR / photon data and setup your workspace",
    ),
    (
        "docs/manual/fit_interface.md",
        "Fitting Interface",
        "ChiSurf fitting interface parameter guide",
    ),
    ("docs/guides/index.md", "Workflow Guides", "Step-by-step guides for burst and decay analysis"),
    (
        "docs/concepts/accurate_fret.md",
        "Accurate FRET",
        "Correction factors, FRET lines and photophysics",
    ),
    (
        "docs/concepts/bva.md",
        "Burst Variance Analysis",
        "Diagnosing dynamic FRET from burst variance",
    ),
]

QUICK_QUESTIONS = [
    "How do I fit a fluorescence decay?",
    "What is burst variance analysis (BVA)?",
    "How does accurate FRET calculation work?",
    "How do I import TTTR photon data?",
]

_SUBSCRIPTS = str.maketrans("0123456789+-=()aeoxhklmnpstij", "₀₁₂₃₄₅₆₇₈₉₊₋₌₍₎ₐₑₒₓₕₖₗₘₙₚₛₜᵢⱼ")
_SUPERSCRIPTS = str.maketrans("0123456789+-=()ni", "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁼⁽⁾ⁿⁱ")


def format_inline_math(latex: str) -> str:
    """Format an inline LaTeX snippet into high-legibility Unicode text."""
    try:
        from emtk import latex_to_unicode

        res = latex_to_unicode(latex.strip(), markup=True)  # I_{DD}: drawn as a subscript
        if res:
            return res
    except Exception:
        pass
    h = html_math(latex.strip())
    if not h:
        return _unicode_fallback(latex.strip())

    def _sub_repl(m: re.Match) -> str:
        inner = re.sub(r"<[^>]+>", "", m.group(1))
        return inner.translate(_SUBSCRIPTS)

    def _sup_repl(m: re.Match) -> str:
        inner = re.sub(r"<[^>]+>", "", m.group(1))
        return inner.translate(_SUPERSCRIPTS)

    s = re.sub(r"<sub>(.*?)</sub>", _sub_repl, h)
    s = re.sub(r"<sup>(.*?)</sup>", _sup_repl, s)
    s = re.sub(r"<[^>]+>", "", s)
    return s.replace("&nbsp;", " ").replace("&#8201;", " ")


def _text_wrapped_coloured(colour, text: str) -> None:
    """``im.text_wrapped`` in *colour*: a heading or a table header wraps like prose.

    ``im.text_colored`` does not wrap, so a long title ran past the reader's right
    edge at 800 px and a header cell ran into the next column.
    """
    im.push_style_color(Col.TEXT, colour)
    im.text_wrapped(text)
    im.pop_style_color()


class HelpTextureManager:
    """Manages and caches EMTK Textures for rendered LaTeX math and figure images."""

    #: Device pixels per CSS pixel an SVG figure is rasterised at: drawn at half its
    #: texel size it stays sharp on a 2x display.
    SVG_SCALE = 2.0

    #: Texels of the figures kept in the GPU image atlas (4096 x 4096 at most, for everything).
    ATLAS_TEXELS = 6_000_000

    def __init__(self) -> None:
        self._fig_cache: dict[str, Texture | None] = {}
        self._fig_doc: pathlib.Path | None = None
        #: ``id(texture) -> display scale`` (texels per logical pixel; 0.5 for an SVG).
        self._fig_scale: dict[int, float] = {}
        self._math_cache: dict[tuple[str, str, float], Texture | None] = {}
        #: Figures the GPU image atlas holds: ``cache key -> texels``, longest ago drawn first.
        self._drawn: dict[str, int] = {}

    def figure_drawn(self, rel_path: str, doc_path: pathlib.Path | None = None) -> None:
        """The figure is drawn in this frame; figures scrolled away long ago leave the atlas.

        The atlas is one texture that also holds the glyphs. A page of screenshots filled it, so
        its later figures were stored at half size and a letter could find no room at all.
        """
        key = f"{doc_path}::{rel_path.strip()}"
        texture = self._fig_cache.get(key)
        if texture is None:
            return
        self._drawn.pop(key, None)
        self._drawn[key] = texture.width * texture.height
        while len(self._drawn) > 1 and sum(self._drawn.values()) > self.ATLAS_TEXELS:
            old = next(iter(self._drawn))
            del self._drawn[old]
            gone = self._fig_cache.get(old)
            if gone is not None:
                # The same picture in a new handle: the atlas frees the place of the old one.
                fresh = Texture(1, 1, filter=gone.filter)
                fresh.width, fresh.height, fresh.px = gone.width, gone.height, gone.px
                self._fig_cache[old] = fresh
                scale = self._fig_scale.pop(id(gone), None)
                if scale is not None:
                    self._fig_scale[id(fresh)] = scale

    def figure_scale(self, texture: Texture) -> float:
        """How large to draw *texture* relative to its texel size (an SVG is rasterised at 2x)."""
        return self._fig_scale.get(id(texture), 1.0)

    def resolve_figure(self, rel_path: str, doc_path: pathlib.Path | None = None):
        """The file a figure reference names, or ``None``: relative to the page first."""
        arg = rel_path.strip()
        d_root = help_toc.docs_root()
        r_root = help_toc.repository_root()
        cands = []
        if doc_path is not None and not arg.startswith("/"):
            cands.append(doc_path.parent / arg)
        cands.extend(
            [
                d_root / arg.lstrip("/"),
                r_root / arg.lstrip("/"),
                d_root / re.sub(r"^(\.\./|docs/)+", "", arg),
                r_root / "docs" / re.sub(r"^(\.\./|docs/)+", "", arg),
                d_root / "guides" / "figures" / pathlib.Path(arg).name,
                d_root / "concepts" / "figures" / pathlib.Path(arg).name,
                d_root / "manual" / "pic" / pathlib.Path(arg).name,
                d_root / "manual" / "_images" / pathlib.Path(arg).name,
                d_root / "manual" / "figures" / pathlib.Path(arg).name,
            ]
        )
        for c in cands:
            try:
                res = c.resolve()
            except OSError:
                continue
            if res.is_file():
                return res
        return None

    def get_figure_texture(
        self, rel_path: str, doc_path: pathlib.Path | None = None
    ) -> Texture | None:
        if not rel_path:
            return None
        if doc_path != self._fig_doc:
            # Only the open page's figures stay loaded: a texture kept alive holds its
            # space in the GPU image atlas, and every page browsed used to keep its own.
            self._fig_cache.clear()
            self._fig_scale.clear()
            self._drawn.clear()
            self._fig_doc = doc_path
        arg = rel_path.strip()
        cache_key = f"{doc_path}::{arg}"
        if cache_key in self._fig_cache:
            return self._fig_cache[cache_key]
        target_file = self.resolve_figure(arg, doc_path)
        if target_file is None:
            _LOGGER.warning("Figure not found: %s (page %s)", arg, doc_path)
            self._fig_cache[cache_key] = None
            return None
        try:
            svg = target_file.suffix.lower() in (".svg", ".svgz")
            tex = Texture.from_file(target_file, svg_scale=self.SVG_SCALE if svg else 1.0)
        except Exception as e:
            _LOGGER.warning("Failed to load figure %s: %s", target_file, e)
            self._fig_cache[cache_key] = None
            return None
        self._fig_cache[cache_key] = tex
        if svg:
            self._fig_scale[id(tex)] = 1.0 / self.SVG_SCALE
        return tex

    def get_math_texture(
        self,
        formula: str,
        colour: str = "#d8dee9",
        font_size: float = 13.0,
    ) -> Texture | None:
        raw = formula.strip()
        if not raw:
            return None

        cache_key = (raw, colour, font_size)
        if cache_key in self._math_cache:
            return self._math_cache[cache_key]

        # The help viewer's own rewrite first (environments, \\boxed, \\text...),
        # then emtk's typesetter. A formula outside it returns None and the
        # caller shows the Unicode approximation.
        try:
            from emtk import render_math_to_texture

            tex = render_math_to_texture(normalise_latex(raw), colour=colour, font_size=font_size)
        except Exception as e:
            _LOGGER.debug("emtk.render_math_to_texture failed for %r: %s", raw, e)
            tex = None
        self._math_cache[cache_key] = tex
        return tex


@dataclass
class MarkdownBlock:
    """A parsed block of documentation content for immediate-mode rendering."""

    kind: str  # "h1", "h2", "h3", "h4", "p", "code", "admonition", "list_item", "hr", "math", "figure", "table"
    text: str = ""
    arg: str = ""  # language for code, kind for admonition, image path for figure
    items: list[str] = field(default_factory=list)
    anchors: list[str] = field(default_factory=list)


_OPTION = re.compile(r"^[ \t]*:([\w-]+):\s*(.*)$")


def _split_directive_body(body_lines: list[str]) -> tuple[dict[str, str], str]:
    options: dict[str, str] = {}
    idx = 0
    while idx < len(body_lines):
        line = body_lines[idx]
        if not line.strip():
            idx += 1
            if options:
                break
            continue
        opt_match = _OPTION.match(line)
        if opt_match is None:
            break
        options[opt_match.group(1).lower()] = opt_match.group(2).strip()
        idx += 1
    caption = "\n".join(body_lines[idx:]).strip()
    return options, caption


def table_cells(line: str) -> list[str]:
    """Cells of one Markdown table row; ``\\|`` is a pipe inside a cell (GitHub Markdown)."""
    cells = re.split(r"(?<!\\)\|", line.strip().removeprefix("|"))
    if len(cells) > 1 and not cells[-1].strip():
        cells.pop()  # after the closing pipe
    return [c.strip().replace("\\|", "|") for c in cells]


def table_column_widths(
    natural: Sequence[float], minimal: Sequence[float], available: float
) -> list[float]:
    """Widths of a table's columns within *available*.

    *natural* is a column's widest cell on one line, *minimal* its longest word. Columns get
    their natural width if all fit; else each keeps its longest word and the wide ones share
    the rest, so a column of short words does not collapse beside one of sentences.
    """
    if sum(natural) <= available:
        return list(natural)
    if sum(minimal) >= available:
        return [m * available / max(1.0, sum(minimal)) for m in minimal]
    share = (available - sum(minimal)) / (sum(natural) - sum(minimal))
    return [m + (n - m) * share for n, m in zip(natural, minimal)]


def parse_markdown_blocks(
    raw_text: str, base_dir: pathlib.Path | None = None
) -> list[MarkdownBlock]:
    """Parse Markdown or reStructuredText into immediate-mode renderable blocks."""
    blocks: list[MarkdownBlock] = []
    lines = raw_text.splitlines()
    n = len(lines)
    i = 0
    pending_anchors: list[str] = []

    def slugify(s: str) -> str:
        return re.sub(r"[^\w.-]+", "-", s.lower()).strip("-")

    def add_block(b: MarkdownBlock) -> None:
        nonlocal pending_anchors
        if pending_anchors:
            b.anchors = list(dict.fromkeys(b.anchors + pending_anchors))
            pending_anchors = []
        blocks.append(b)

    # Skip YAML front-matter if present
    if n > 1 and lines[0].strip() == "---":
        i = 1
        while i < n and lines[i].strip() != "---":
            i += 1
        if i < n:
            i += 1

    p_lines: list[str] = []

    def flush_p():
        nonlocal p_lines
        if p_lines:
            text = " ".join(line.strip() for line in p_lines if line.strip())
            if text:
                add_block(MarkdownBlock(kind="p", text=text))
            p_lines = []

    while i < n:
        line = lines[i]
        stripped = line.strip()

        # 1. Target anchor: (anchor-id)=
        m_anc = re.match(r"^\(([\w.-]+)\)=\s*$", stripped)
        if m_anc:
            pending_anchors.append(m_anc.group(1).lower().strip())
            i += 1
            continue

        # 2. MyST Directive Fence (``` {directive} or ::: {directive})
        d_match = re.match(
            r"^(?P<fence>`{3,}|~{3,}|:{3,})\{(?P<name>[\w.-]+)\}\s*(?P<arg>.*)$", stripped
        )
        if d_match:
            flush_p()
            fence = d_match.group("fence")
            name = d_match.group("name").lower()
            arg = d_match.group("arg").strip()
            marker = fence[0]
            body_lines = []
            i += 1
            while i < n:
                sub = lines[i].strip()
                c_match = re.match(r"^(?P<fence>`{3,}|~{3,}|:{3,})\s*$", sub)
                if (
                    c_match
                    and c_match.group("fence")[0] == marker
                    and len(c_match.group("fence")) >= len(fence)
                ):
                    i += 1
                    break
                body_lines.append(lines[i])
                i += 1

            opts, body_text = _split_directive_body(body_lines)
            dir_anchors: list[str] = []
            if "name" in opts:
                dir_anchors.append(opts["name"].lower().strip())

            if name in ("figure", "image"):
                fig_arg = arg or opts.get("figure", "")
                add_block(
                    MarkdownBlock(
                        kind="figure",
                        text=body_text,
                        arg=fig_arg,
                        items=[opts.get("alt", ""), opts.get("width", "")],
                        anchors=dir_anchors,
                    )
                )
            elif name == "math":
                add_block(
                    MarkdownBlock(
                        kind="math", text="\n".join(body_lines).strip(), anchors=dir_anchors
                    )
                )
            elif name in ("code-block", "code", "sourcecode"):
                add_block(
                    MarkdownBlock(
                        kind="code",
                        text="\n".join(body_lines).rstrip(),
                        arg=arg,
                        anchors=dir_anchors,
                    )
                )
            elif name in (
                "note",
                "warning",
                "tip",
                "important",
                "caution",
                "danger",
                "error",
                "hint",
                "seealso",
                "admonition",
                "details",
                "dropdown",
            ):
                title = arg or opts.get("title", "") or name.capitalize()
                add_block(
                    MarkdownBlock(
                        kind="admonition",
                        text=body_text,
                        arg=name,
                        items=[title],
                        anchors=dir_anchors,
                    )
                )
            elif name in ("toctree", "contents", "index", "meta", "raw", "only"):
                pass
            else:
                add_block(
                    MarkdownBlock(
                        kind="admonition",
                        text=body_text,
                        arg="note",
                        items=[arg or name.capitalize()],
                        anchors=dir_anchors,
                    )
                )
            continue

        # 3. RST Directive: .. name:: arg
        rst_match = re.match(r"^\.\.\s+([\w-]+)::\s*(.*)$", stripped)
        if rst_match:
            flush_p()
            name = rst_match.group(1).lower()
            arg = rst_match.group(2).strip()
            body_lines = []
            i += 1
            while i < n:
                cur_line = lines[i]
                # Any indented line continues the directive — options are
                # sometimes indented by two spaces rather than three, and
                # stopping short leaked them into the text as literal
                # ":align: center" (the bug that motivated this branch).
                if cur_line.strip() and not (
                    cur_line.startswith((" ", "\t")) or cur_line.startswith("..")
                ):
                    break
                body_lines.append(cur_line.strip())
                i += 1

            opts, body_text = _split_directive_body(body_lines)
            dir_anchors = []
            if "name" in opts:
                dir_anchors.append(opts["name"].lower().strip())

            if name in ("image", "figure"):
                add_block(
                    MarkdownBlock(
                        kind="figure",
                        text=body_text,
                        arg=arg,
                        items=[opts.get("alt", ""), opts.get("width", "")],
                        anchors=dir_anchors,
                    )
                )
            elif name == "math":
                add_block(
                    MarkdownBlock(
                        kind="math", text="\n".join(body_lines).strip(), anchors=dir_anchors
                    )
                )
            elif name in ("code-block", "sourcecode"):
                add_block(
                    MarkdownBlock(
                        kind="code",
                        text="\n".join(body_lines).rstrip(),
                        arg=arg,
                        anchors=dir_anchors,
                    )
                )
            elif name in ("note", "warning", "tip", "important", "seealso", "admonition"):
                add_block(
                    MarkdownBlock(
                        kind="admonition",
                        text=body_text,
                        arg=name,
                        items=[name.capitalize()],
                        anchors=dir_anchors,
                    )
                )
            elif name in ("toctree", "contents", "index"):
                pass
            else:
                if body_text:
                    add_block(MarkdownBlock(kind="p", text=body_text, anchors=dir_anchors))
            continue

        # 4. Plain Code Fence (``` or ~~~ without directive)
        if stripped.startswith("```") or stripped.startswith("~~~"):
            flush_p()
            code_lang = stripped.lstrip("`~").strip()
            marker = stripped[0]
            body_lines = []
            i += 1
            while i < n:
                sub = lines[i].strip()
                if sub.startswith(marker * 3) and all(c == marker for c in sub):
                    i += 1
                    break
                body_lines.append(lines[i])
                i += 1
            add_block(MarkdownBlock(kind="code", text="\n".join(body_lines), arg=code_lang))
            continue

        # 5. Display math block: $$ ... $$
        if stripped.startswith("$$"):
            flush_p()
            if stripped.endswith("$$") and len(stripped) > 2:
                math_content = stripped[2:-2].strip()
                add_block(MarkdownBlock(kind="math", text=math_content))
                i += 1
                continue
            else:
                math_lines = [stripped.lstrip("$").strip()]
                i += 1
                while i < n and not lines[i].strip().endswith("$$"):
                    math_lines.append(lines[i].strip())
                    i += 1
                if i < n:
                    math_lines.append(lines[i].strip().rstrip("$").strip())
                    i += 1
                add_block(MarkdownBlock(kind="math", text="\n".join(math_lines).strip()))
                continue

        # 6. Standard Markdown Image: ![alt](path)
        img_match = re.match(r"^!\[(.*?)\]\((.*?)\)\s*$", stripped)
        if img_match:
            flush_p()
            add_block(
                MarkdownBlock(
                    kind="figure",
                    text="",
                    arg=img_match.group(2).strip(),
                    items=[img_match.group(1).strip(), ""],
                )
            )
            i += 1
            continue

        # 7. HTML <img> tag
        if stripped.startswith("<img") and "src=" in stripped:
            flush_p()
            s_m = re.search(r'src=[\'"]([^\'"]+)[\'"]', stripped)
            a_m = re.search(r'alt=[\'"]([^\'"]+)[\'"]', stripped)
            if s_m:
                add_block(
                    MarkdownBlock(
                        kind="figure",
                        text="",
                        arg=s_m.group(1).strip(),
                        items=[a_m.group(1).strip() if a_m else "", ""],
                    )
                )
                i += 1
                continue

        # 8. GitHub style blockquote callouts: > [!NOTE], > [!WARNING], > [!TIP]
        if stripped.startswith("> [!"):
            flush_p()
            m = re.match(r"^>\s*\[!(\w+)\]\s*(.*)", stripped)
            adm_k = m.group(1).lower() if m else "note"
            adm_t = (m.group(2).strip() if m else "") or adm_k.capitalize()
            b_lines: list[str] = []
            i += 1
            while i < n and lines[i].strip().startswith(">"):
                b_lines.append(lines[i].strip().lstrip(">").strip())
                i += 1
            add_block(
                MarkdownBlock(kind="admonition", text=" ".join(b_lines), arg=adm_k, items=[adm_t])
            )
            continue

        # Regular blockquote: > text
        if stripped.startswith(">"):
            flush_p()
            b_lines = [stripped.lstrip(">").strip()]
            i += 1
            while i < n and lines[i].strip().startswith(">"):
                b_lines.append(lines[i].strip().lstrip(">").strip())
                i += 1
            add_block(
                MarkdownBlock(
                    kind="admonition", text=" ".join(b_lines), arg="quote", items=["Quote"]
                )
            )
            continue

        # 9. Markdown table: | cell | cell |
        if stripped.startswith("|") and stripped.endswith("|"):
            flush_p()
            table_rows: list[list[str]] = []
            while i < n and lines[i].strip().startswith("|") and lines[i].strip().endswith("|"):
                cells = table_cells(lines[i])
                if not all(re.match(r"^:?-+:?$", c) for c in cells):
                    table_rows.append(cells)
                i += 1
            if table_rows:
                add_block(MarkdownBlock(kind="table", items=["\t".join(r) for r in table_rows]))
            continue

        # 10. Headings (# H1, ## H2, ### H3, #### H4)
        if stripped.startswith("#"):
            flush_p()
            lvl = len(stripped) - len(stripped.lstrip("#"))
            h_title = stripped.lstrip("#").strip()
            custom_id = ""
            m_id = re.search(r"\{\s*#([-\w]+)\s*\}\s*$", h_title)
            if m_id:
                custom_id = m_id.group(1).lower().strip()
                h_title = re.sub(r"\{\s*#[-\w]+\s*\}\s*$", "", h_title).strip()
            h_slug = slugify(h_title)
            h_anchors = [h_slug, h_title.lower()]
            if custom_id:
                h_anchors.append(custom_id)
            add_block(MarkdownBlock(kind=f"h{min(lvl, 4)}", text=h_title, anchors=h_anchors))
            i += 1
            continue

        # RST Heading underline (=== or --- or ~~~ under text)
        if i + 1 < n:
            next_strip = lines[i + 1].strip()
            if (
                stripped
                and len(next_strip) >= 3
                and all(c == next_strip[0] for c in next_strip)
                and next_strip[0] in ("=", "-", "~", "^", '"')
            ):
                flush_p()
                char = next_strip[0]
                kind = "h1" if char == "=" else ("h2" if char == "-" else "h3")
                r_slug = slugify(stripped)
                add_block(
                    MarkdownBlock(kind=kind, text=stripped, anchors=[r_slug, stripped.lower()])
                )
                i += 2
                continue

        # 11. Horizontal rule
        if stripped in ("---", "***", "___", "===="):
            flush_p()
            add_block(MarkdownBlock(kind="hr"))
            i += 1
            continue

        # 12. List Items (- , * , + , or 1. , 2. )
        list_m = re.match(r"^([-*+]|\d+\.)\s+(.*)", stripped)
        if list_m:
            flush_p()
            bullet = list_m.group(1)
            item_lines = [list_m.group(2).strip()]
            i += 1
            while i < n:
                next_l = lines[i]
                next_s = next_l.strip()
                if not next_s:
                    break
                if (
                    re.match(r"^([-*+]|\d+\.)\s+", next_s)
                    or next_s.startswith(("#", "```", "~~~", ":::", ">", "$$", "<img", "|"))
                    or next_s in ("---", "***", "___", "====")
                ):
                    break
                if (
                    i + 1 < n
                    and lines[i + 1].strip()
                    and len(lines[i + 1].strip()) >= 3
                    and all(c == lines[i + 1].strip()[0] for c in lines[i + 1].strip())
                    and lines[i + 1].strip()[0] in ("=", "-", "~", "^", '"')
                ):
                    break
                item_lines.append(next_s)
                i += 1
            add_block(MarkdownBlock(kind="list_item", text=" ".join(item_lines), arg=bullet))
            continue

        # 13. Blank line separates paragraphs
        if not stripped:
            flush_p()
            i += 1
            continue

        # Ordinary text line
        p_lines.append(line)
        i += 1

    flush_p()
    return blocks


_ACTIVE_HELP_INSTANCES = WeakOrderedRegistry()


def register_help_model(model: HelpModel) -> None:
    """Register an active EMTK help model instance."""
    if model not in _ACTIVE_HELP_INSTANCES:
        _ACTIVE_HELP_INSTANCES.append(model)


def unregister_help_model(model: HelpModel) -> None:
    """Unregister an EMTK help model instance."""
    if model in _ACTIVE_HELP_INSTANCES:
        _ACTIVE_HELP_INSTANCES.remove(model)


def receive_open_page(app, payload: dict) -> None:
    """Hand-off receiver (manifest ``accepts`` ``open_page``): show ``payload["path"]``.

    ``payload["anchor"]`` (optional) is the heading to land on. A page that cannot be found
    raises, so the host says so in its status line instead of showing the wrong page.
    """
    anchor = payload.get("anchor") or None
    if not app.model.open_page(str(payload["path"]), anchor=anchor):
        raise FileNotFoundError(f"no documentation page {payload['path']}")
    request = getattr(app, "request_frame", None)
    if callable(request):
        request()


def open_help_page(path: str | pathlib.Path, anchor: str | None = None) -> bool:
    """Target and open a documentation page and optional anchor in an active EMTK help viewer."""
    for model in reversed(_ACTIVE_HELP_INSTANCES):
        if model is not None:
            return model.open_page(path, anchor=anchor)
    return False


class HelpModel:
    """Document state, table-of-contents navigation, search, and AI assistant."""

    def __init__(self) -> None:
        self.toc: help_toc.Node | None = None
        self.doc_nodes: dict[str, help_toc.Node] = {}
        self.order: list[help_toc.Node] = []

        self.current_path: pathlib.Path | None = None
        self.current_title: str = "ChiSurf Documentation"
        self.current_content: str = ""
        self.current_blocks: list[MarkdownBlock] = []
        self.editor: TextEditor = TextEditor(text="", language=None)
        self.is_modified: bool = False
        self.edit_mode: bool = False

        self.current_anchor: str | None = None
        self.target_anchor: str | None = None

        # Embedded Source Viewer
        self.source_view: bool = False
        self.source_path: pathlib.Path | None = None
        self.source_line: int | None = None
        self.source_symbol: str = ""
        from emtk.widgets.text_editor import Language

        self.source_editor: TextEditor = TextEditor(text="", language=Language.python())

        self.search_query: str = ""
        self.search_results: list[dict] = []
        self._search_index = help_search.Index()

        self.history: list[pathlib.Path | None] = []
        self._history_anchors: list[str | None] = []
        self.history_idx: int = -1

        self.review_status: str = help_review.STATUS_UNREVIEWED
        self.address_text = ""
        self.navigation_error = ""
        self.authoring_mode = False
        self.review_filter = "all"
        self.include_development = False
        self.review_summary = ""
        #: The reader's body size in emtk points: the interface size (emtk's type scale) until
        #: the reader zooms. Not the Qt ``application_font_size`` -- a Qt point is not an emtk
        #: point, and a 13 pt body under an 8 pt interface is what made the reader too large.
        self.font_size = ui_font_pt()
        self._review_cache: dict[str, str] = {}
        self.event_queue: Queue[Callable[[], None]] = Queue()

        # Embedded AI Docs Assistant
        self.chat_history: ChatHistory = ChatHistory()
        self.is_asking: bool = False
        self._closed = False
        self._ask_generation = 0
        self.input_prompt: str = ""

        register_help_model(self)
        self._load_toc()
        self.show_home()

    def _load_toc(self) -> None:
        try:
            self.toc = help_toc.build_toc(include_development=self.include_development)
            self.doc_nodes.clear()
            self.order.clear()

            for node in self.toc.walk():
                if node.path:
                    resolved = pathlib.Path(node.path).resolve()
                    self.doc_nodes[str(resolved)] = node
                    self.order.append(node)
        except Exception as e:
            _LOGGER.warning(f"Failed to build documentation TOC: {e}")

    def set_include_development(self, include: bool) -> None:
        """List architecture notes and module READMEs in the tree too (the Qt *Developer docs*)."""
        include = bool(include)
        if include != self.include_development:
            self.include_development = include
            self._load_toc()

    # -- Navigation -----------------------------------------------------------

    def show_home(self, add_history: bool = True) -> None:
        self.current_path = None
        self.review_status = help_review.STATUS_UNREVIEWED
        self.address_text = ""
        self.navigation_error = ""
        self.current_title = "ChiSurf Documentation"
        self.current_content = self._build_home_content()
        self.current_blocks = parse_markdown_blocks(self.current_content)
        self.editor.text = self.current_content
        self.is_modified = False
        self.edit_mode = False
        self.source_view = False
        self.current_anchor = None
        self.target_anchor = None

        if add_history:
            self._record_history(None, None)

    def _record_history(self, path: pathlib.Path | None, anchor: str | None) -> None:
        if self.history_idx >= 0:
            if (
                self.history[self.history_idx] == path
                and self._history_anchors[self.history_idx] == anchor
            ):
                return
        self.history = self.history[: self.history_idx + 1]
        self._history_anchors = self._history_anchors[: self.history_idx + 1]
        self.history.append(path)
        self._history_anchors.append(anchor)
        self.history_idx = len(self.history) - 1

    #: The Qt start page's "Start here" list (same pages, same descriptions).
    START_HERE = (
        ("docs/getting_started/what_chisurf_is", "What the program is for"),
        ("docs/getting_started/first_hour", "From the installation to a first result"),
        ("docs/getting_started/choosing_a_path", "From your question to the right tool"),
        ("docs/getting_started/index", "Introductions to the methods, and the main window"),
        ("docs/manual/data_import", "Read data and add the first fit"),
        ("docs/guides/index", "One page for each workflow"),
        ("docs/getting_started/glossary", "What a word of the program means"),
    )

    def _build_home_content(self) -> str:
        """The start page: the *Start here* pages, then one link per top section of the table of contents."""
        root = help_toc.repository_root()
        lines = [
            "# ChiSurf documentation",
            "",
            "ChiSurf analyses time-resolved and single-molecule fluorescence data: decays (TCSPC), "
            "correlation curves (FCS), single-molecule FRET and images. The documentation has an "
            "**introduction** to each method, its **theory**, **guides** that lead from the data to "
            "the result, a **manual** of the main window and a **reference** of every tool, file "
            "format and parameter.",
            "",
            "## Start here",
            "",
        ]
        for stem, description in self.START_HERE:
            path = next(
                (
                    root / f"{stem}{ext}"
                    for ext in (".md", ".rst")
                    if (root / f"{stem}{ext}").is_file()
                ),
                None,
            )
            if path is None:
                continue
            title = help_toc.page_title(path) or path.stem
            lines.append(f"- [{title}]({path.relative_to(root).as_posix()}) — {description}")
        lines += ["", "## The parts of the documentation", ""]
        for section in self.toc.children if self.toc else []:
            target = section.path or (section.children[0].path if section.children else None)
            heading = section.title
            if target is not None:
                try:
                    heading = f"[{section.title}]({pathlib.Path(target).resolve().relative_to(root).as_posix()})"
                except ValueError:
                    heading = f"[{section.title}]({target})"
            lines.append(f"- {heading}" + (f" — {section.summary}" if section.summary else ""))
            lines.append("")
            names = [child.title for child in section.children[:6]]
            if names:
                lines.append(" · ".join(names) + ("…" if len(section.children) > 6 else ""))
                lines.append("")
        lines += [
            "---",
            "",
            "Type into the box above the tree to search every page; the names of tools and the words "
            "for what they do are found too. The line **In ChiSurf** above a page opens the tool, "
            "the panel or the model the page is about. In a tool, **Help** explains that tool and "
            "**Guide** walks through it; in the main window, the **?** of a panel or a fit window "
            "opens the pages about the file type, the model or the plot in view.",
        ]
        return "\n".join(lines)

    def ways_in(self) -> tuple:
        """The program links of the open page (:func:`chisurf.core.support.help_topics.ways_in`)."""
        from chisurf.core.support.help_topics import page_of_link, ways_in

        page = page_of_link(str(self.current_path)) if self.current_path is not None else None
        return ways_in(page.path) if page is not None else ()

    def breadcrumb(self) -> list[str]:
        """Titles of the sections above the open page, as the Qt help shows them."""
        if self.current_path is None or self.toc is None:
            return []
        target = str(self.current_path)

        def walk(node, trail):
            for child in node.children:
                if child.path and _resolved(child.path) == target:
                    return trail
                found = walk(child, trail + [child.title])
                if found is not None:
                    return found
            return None

        return walk(self.toc, []) or []

    def jump_to_anchor(self, anchor: str) -> None:
        """Target and scroll to an anchor on the current page."""
        clean = anchor.strip().lstrip("#")
        self.current_anchor = clean if clean else None
        self.target_anchor = self.current_anchor

    def open_source(
        self, path: str | pathlib.Path, line: int | None = None, symbol: str = ""
    ) -> bool:
        """Display a source code file with syntax highlighting in the embedded reader."""
        resolved = pathlib.Path(path).resolve()
        if not resolved.is_file():
            candidate = help_toc.repository_root() / path
            if candidate.is_file():
                resolved = candidate.resolve()
            else:
                return False

        try:
            with open(resolved, encoding="utf-8") as f:
                code = f.read()
            self.source_path = resolved
            self.source_line = line
            self.source_symbol = symbol
            from emtk.widgets.text_editor import Language, Pos

            ext = resolved.suffix.lower()
            lang = (
                Language.python()
                if ext in (".py", ".pyx", ".pyi")
                else (Language.json() if ext == ".json" else Language.c_plus_plus())
            )
            self.source_editor.language = lang
            self.source_editor.set_text(code)
            if line:
                t_line = max(0, int(line) - 1)
                self.source_editor.set_cursor(Pos(t_line, 0))
                self.source_editor.scroll_to_line(t_line, align="middle")
            self.source_view = True
            return True
        except Exception as e:
            _LOGGER.error(f"Failed to open source file {resolved}: {e}")
            return False

    def open_page(
        self, path: str | pathlib.Path, anchor: str | None = None, add_history: bool = True
    ) -> bool:
        path_str = str(path).strip()
        if "#" in path_str:
            clean_path, _, hash_anchor = path_str.partition("#")
            path = clean_path
            if not anchor:
                anchor = hash_anchor

        candidate_path = pathlib.Path(path)
        if not candidate_path.is_absolute() and self.current_path is not None:
            relative = self.current_path.parent / candidate_path
            if relative.is_file():
                candidate_path = relative
        resolved = candidate_path.resolve()
        if not resolved.is_file():
            # Try resolving relative to docs root
            docs_r = help_toc.docs_root()
            candidate = docs_r / path
            if candidate.is_file():
                resolved = candidate.resolve()
            else:
                repo_r = help_toc.repository_root()
                candidate2 = repo_r / path
                if candidate2.is_file():
                    resolved = candidate2.resolve()
                else:
                    for sub in ("guides", "concepts", "manual", "getting_started"):
                        c = docs_r / sub / path
                        if c.is_file():
                            resolved = c.resolve()
                            break

        if not resolved.is_file():
            _LOGGER.warning(f"Documentation page not found: {path}")
            return False

        try:
            content = help_io.read_doc(str(resolved))
            if content is None:
                with open(resolved, encoding="utf-8") as f:
                    content = f.read()

            self.current_path = resolved
            node = self.doc_nodes.get(str(resolved))
            self.current_title = node.title if node else resolved.stem.replace("_", " ").title()
            self.current_content = content
            self.current_blocks = parse_markdown_blocks(content, base_dir=resolved.parent)
            self.editor.text = content
            self.is_modified = False
            self.edit_mode = False
            self.source_view = False

            # Set targeted anchor
            clean_anc = anchor.strip().lstrip("#") if anchor else None
            self.current_anchor = clean_anc
            self.target_anchor = clean_anc
            try:
                address = resolved.relative_to(help_toc.repository_root()).as_posix()
            except ValueError:
                address = str(resolved)
            self.address_text = address + (f"#{clean_anc}" if clean_anc else "")
            self.navigation_error = ""

            # Check review status
            self.review_status = self._get_review_status(resolved)

            if add_history:
                self._record_history(resolved, clean_anc)

            return True
        except Exception as e:
            _LOGGER.error(f"Failed to open page {path}: {e}")
            return False

    def set_font_size(self, size: float) -> None:
        self.font_size = max(7.0, min(24.0, float(size)))

    def zoom(self, steps: int = 1) -> None:
        self.set_font_size(self.font_size + steps * 0.5)

    def reset_zoom(self) -> None:
        self.font_size = ui_font_pt()

    def zoom_factor(self) -> float:
        """The reader's zoom on emtk's type scale: its body size over the interface size."""
        return self.font_size / ui_font_pt()

    def _get_review_status(self, path: pathlib.Path) -> str:
        return help_review.status_of(path).status

    def refresh_review_summary(self) -> None:
        self._review_cache.clear()
        try:
            self.review_summary = help_review.scan().summary()
        except Exception as error:
            self.review_summary = f"Could not read review summary: {error}"

    def set_review_status(self, status: str) -> bool:
        path = self.current_path
        if path is None or not help_review.is_tracked(path):
            self.navigation_error = (
                "Review sign-off is available only for tracked documentation pages."
            )
            return False
        if self.editor.text != self.current_content:
            self.navigation_error = "Save source changes before recording review status."
            return False
        try:
            reviewer = "agent" if status == help_review.STATUS_AI_REVIEWED else getpass.getuser()
            kind = "ai" if status == help_review.STATUS_AI_REVIEWED else "human"
            if not help_review.set_status(path, status, reviewer=reviewer, reviewer_kind=kind):
                self.navigation_error = f"Could not record review status for {path.name}."
                return False
            self.review_status = self._get_review_status(path)
            self.navigation_error = ""
            self.refresh_review_summary()
            return True
        except Exception as error:
            self.navigation_error = f"Could not record review status: {error}"
            return False

    def review_status_for(self, path) -> str:
        key = str(path)
        if key not in self._review_cache:
            self._review_cache[key] = self._get_review_status(pathlib.Path(path))
        return self._review_cache[key]

    def address_suggestions(self, query: str) -> list[str]:
        if query.startswith("cite:"):
            from chisurf.plugins.core.help.api.bibliography import bibliography

            return [
                f"cite:{key}" for key in bibliography() if key.lower().startswith(query[5:].lower())
            ][:8]
        options = []
        for node in self.order:
            if not node.path:
                continue
            path = pathlib.Path(node.path)
            try:
                address = path.relative_to(help_toc.repository_root()).as_posix()
            except ValueError:
                address = str(path)
            if query.lower() in address.lower():
                options.append(address)
        return options[:8]

    def navigate_address(self, address: str) -> bool:
        text = address.strip()
        self.address_text = text
        self.navigation_error = ""
        if not text:
            return False
        base = self.current_path.parent if self.current_path else None
        if text.startswith("chisurf:"):
            from chisurf.emtk.program_links import follow

            self.navigation_error = follow(text)
            return not self.navigation_error
        if text.startswith(("http://", "https://", "ftp://", "doi:", "mailto:", "cite:")):
            from chisurf.emtk.doc_links import open_link

            if open_link(text, base):
                return True
            self.navigation_error = f"Unknown citation: {text[5:]}" if text[:5] == "cite:" else ""
            return False
        from chisurf.plugins.core.help.api.source_links import is_source_path

        if text.startswith(("src:", "source:", "code:")) or is_source_path(text):
            from chisurf.emtk.code_links import open_source

            if open_source(text, base):
                return True
            self.navigation_error = f"Source target was not found: {text}"
            return False
        if text.startswith("#"):
            self.jump_to_anchor(text[1:])
            return True
        if text.startswith("ref:"):
            target = resolve_ref(text[4:])
            if target is not None:
                return self.open_page(target, anchor=text[4:])
        target_text, _, anchor = text.partition("#")
        target = resolve_document(target_text, base)
        if target is not None:
            return self.open_page(target, anchor=anchor or None)
        self.update_search(text)
        return True

    def save_current_page(self) -> bool:
        if not self.current_path:
            return False
        new_text = self.editor.text
        ok = help_io.save_doc(str(self.current_path), new_text)
        if ok:
            self.current_content = new_text
            self.current_blocks = parse_markdown_blocks(new_text, base_dir=self.current_path.parent)
            self.is_modified = False
            self.editor.mark_saved()
            self.review_status = self._get_review_status(self.current_path)
            self._review_cache.clear()
            if self.authoring_mode:
                self.refresh_review_summary()
        else:
            self.navigation_error = f"Could not save {self.current_path}."
        return ok

    def go_back(self) -> None:
        if self.history_idx > 0:
            self.history_idx -= 1
            target = self.history[self.history_idx]
            if target is None:
                self.show_home(add_history=False)
            else:
                self.open_page(
                    target, anchor=self._history_anchors[self.history_idx], add_history=False
                )

    def go_forward(self) -> None:
        if self.history_idx < len(self.history) - 1:
            self.history_idx += 1
            target = self.history[self.history_idx]
            if target is None:
                self.show_home(add_history=False)
            else:
                self.open_page(
                    target, anchor=self._history_anchors[self.history_idx], add_history=False
                )

    def go_prev_order(self) -> None:
        if not self.current_path or not self.order:
            return
        curr_str = str(self.current_path)
        for i, node in enumerate(self.order):
            if node.path and _resolved(node.path) == curr_str:
                previous = self.order[i - 1].path if i > 0 else None
                if previous:
                    self.open_page(previous)
                return

    def go_next_order(self) -> None:
        if not self.current_path or not self.order:
            return
        curr_str = str(self.current_path)
        for i, node in enumerate(self.order):
            if node.path and _resolved(node.path) == curr_str:
                following = self.order[i + 1].path if i < len(self.order) - 1 else None
                if following:
                    self.open_page(following)
                return

    # -- Search ---------------------------------------------------------------

    def update_search(self, query: str) -> None:
        self.search_query = query
        q = query.strip()
        if not q:
            self.search_results.clear()
            return
        try:
            # The Qt browser's ranking (help.api.search): words scored by title, headings,
            # file name and body over the table of contents, each hit with a prose excerpt.
            found = help_search.rank(self.order, q, self._search_index)
            tools = help_search.tool_hits(q, tr)
            named = {hit["path"] for hit in tools}
            self.search_results = (tools + [hit for hit in found if hit["path"] not in named])[:25]
        except Exception as e:
            _LOGGER.warning(f"Error during search: {e}")
            self.search_results.clear()

    search = update_search

    # -- AI Ask Docs Assistant ------------------------------------------------

    def ask(self, question: str) -> None:
        clean_q = question.strip()
        if not clean_q or self.is_asking or self._closed:
            return

        self.chat_history.add_message("user", clean_q)
        self.is_asking = True

        self._ask_generation += 1
        threading.Thread(
            target=self._run_ask_thread, args=(clean_q, self._ask_generation), daemon=True
        ).start()

    def cancel_ask(self) -> None:
        self._ask_generation += 1
        self.is_asking = False
        self.chat_history.finish_generation("cancelled")

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        self.cancel_ask()
        unregister_help_model(self)
        while not self.event_queue.empty():
            try:
                self.event_queue.get_nowait()
            except Empty:
                break

    def _queue_ask_event(self, generation: int, callback: Callable[[], None]) -> None:
        if not self._closed:
            self.event_queue.put(
                lambda: (
                    callback() if not self._closed and generation == self._ask_generation else None
                )
            )

    def _run_ask_thread(self, question: str, generation: int | None = None) -> None:
        generation = self._ask_generation if generation is None else generation
        try:
            from chisurf.plugins.core.help.api.ask import ask as ask_api

            # The text of the answer is the retired Qt panel's (ask_text.compose_answer): the
            # pages it was read from as links, bare page paths linked, a flag when no page was
            # opened, the pages it named that do not exist, and a failure with its reason.
            role, resp_text = compose_answer(ask_api(question))
            self._queue_ask_event(
                generation, lambda: self.chat_history.add_message(role, resp_text)
            )
        except Exception as err:
            error_text = f"Could not answer from docs: {err}"
            self._queue_ask_event(
                generation, lambda: self.chat_history.add_message("error", error_text)
            )
        finally:
            self._queue_ask_event(generation, self._finish_ask)

    def _finish_ask(self) -> None:
        self.is_asking = False
        self.chat_history.finish_generation("complete")

    def process_events(self) -> None:
        if self._closed:
            return
        while not self.event_queue.empty():
            try:
                fn = self.event_queue.get_nowait()
                fn()
            except Empty:
                break
            except Exception as e:
                _LOGGER.error(f"Error executing queued help event: {e}")


def _with_shortcut(tooltip: str, key: str) -> str:
    """*tooltip* followed by the translated ``Shortcut: <key>`` note."""
    return f"{tooltip} {tr(SHORTCUT).format(key=key)}"


class HelpGui:
    """EMTK immediate-mode rendering and interaction for the Help Browser."""

    def __init__(self, model: HelpModel | None = None) -> None:
        self.model = model or HelpModel()
        self.texture_mgr = HelpTextureManager()
        self.provider_settings: AISettingsApp | None = None
        self.provider_settings_open = False
        self._search_focus = False
        #: Rectangles of the controls the guided tour points at, by name.
        self.item_rects: dict[str, tuple[float, float, float, float]] = {}
        self.tour = EmTkGuidedTour(
            steps=pathlib.Path(__file__).with_name("guide.json"),
            owner=self,
            wait_for_controls=True,
            get_target_rect=self.item_rects.get,
        )

        # Keep navigation and the assistant in tabs so the document has room to read.
        layout = Split("h", 0.24, Region("toc"), Region("document"))
        self.docks = DockManager(layout)
        self.docks.add_window(
            "toc", "Documentation", self._draw_toc_pane, dock="toc", closable=True, scrollable=False
        )
        self.docks.add_window(
            "document",
            "Document",
            self._draw_document_pane,
            dock="document",
            closable=True,
            scrollable=False,
        )
        self.docks.add_window(
            "ask", "Ask Docs", self._draw_ask_pane, dock="toc", closable=True, scrollable=False
        )
        self._reveal_keys: set[int] = set()
        self._revealed_for: pathlib.Path | None = None
        #: ``(x, y, w, h, name)`` of every figure the reader drew last frame (click to enlarge).
        self.figure_rects: list[tuple[float, float, float, float, str]] = []
        #: The figure under the pointer last frame (its tooltip offers to open it), or ``""``.
        self.hovered_figure = ""
        #: The figure opened out of the page, and the window it is shown in.
        self.figure_viewer: FigureViewer | None = None
        self.figure_window = DialogWindow("Figure", size=(900.0, 650.0), key="help_figure")
        self.figure_window.open = False

    # -- figures --------------------------------------------------------------

    def _figure_click(
        self, tex: Texture, name: str, scale: float, shown: tuple[float, float]
    ) -> None:
        """Record the figure just drawn and open it when it is clicked (it has no item id)."""
        box = im.get_item_rect()
        if not box:
            return
        bx, by, bw, _bh = box
        x0 = bx + max(0.0, (bw - shown[0]) * 0.5)
        rect = (x0, by, shown[0], shown[1])
        self.figure_rects.append((*rect, name))
        io = im.get_io()
        mx, my = io.mouse_pos
        if rect[0] <= mx < rect[0] + rect[2] and rect[1] <= my < rect[1] + rect[3]:
            if im.is_window_hovered():
                self.hovered_figure = name
                im.set_tooltip(tr("Click to open the figure at full size"))
                if io.mouse_clicked[0]:
                    self.show_figure_texture(tex, name, scale)

    def show_figure_texture(self, tex: Texture, name: str, scale: float = 1.0) -> None:
        """Open *tex* in the figure window, fitted."""
        self.figure_viewer = FigureViewer(tex, title=pathlib.Path(str(name)).name, scale=scale)
        self.figure_window.title = self.figure_viewer.title or "Figure"
        self.figure_window.show()

    def open_figure(self, name: str) -> bool:
        """Open the figure *name* names (a path, relative to the page, or a data URI).

        Returns
        -------
        bool
            ``False`` for an empty or unreadable reference (nothing opens).
        """
        page = self.model.current_path
        tex = None
        if name and not str(name).startswith("data:"):
            resolved = self.texture_mgr.resolve_figure(str(name), page)
            if resolved is not None:
                tex = load_figure(str(resolved))
        if tex is None:
            tex = load_figure(name, page.parent if page else None)
        if tex is None:
            return False
        svg = str(name).lower().endswith((".svg", ".svgz"))
        self.show_figure_texture(tex, name, 0.5 if svg else 1.0)
        return True

    def _draw_figure_window(self, width: float, height: float) -> None:
        if self.figure_viewer is None or not self.figure_window.open:
            return
        closed = self.figure_window.begin((0.0, 0.0, width, height)) == "close"
        self.figure_viewer.draw(self.figure_window.content_box)
        self.figure_window.end()
        if closed:
            self.figure_window.hide()
            self.figure_viewer = None

    # -- keyboard shortcuts ---------------------------------------------------

    def focus_search(self) -> None:
        """Move the keyboard to the documentation search field (Ctrl/Cmd+F)."""
        self.docks.focus("toc")
        self._search_focus = True

    def show_ask(self) -> None:
        """Bring the Ask Docs assistant to the front (Ctrl/Cmd+Shift+A)."""
        self.docks.focus("ask")

    def handle_key(self, key: int, text: str = "", modifiers: int = 0) -> bool:
        """Run the browser shortcut *key* names, calling what its button calls.

        Returns
        -------
        bool
            Whether the key was a shortcut and has been handled.
        """
        from emtk.events import ALT_MODIFIER, CONTROL_MODIFIER, SHIFT_MODIFIER
        from emtk.keys import KEY_HOME, KEY_LEFT, KEY_RIGHT, letter_of

        model = self.model
        if modifiers & ALT_MODIFIER and not modifiers & CONTROL_MODIFIER:
            if key == KEY_LEFT:
                model.go_back()
            elif key == KEY_RIGHT:
                model.go_forward()
            elif key == KEY_HOME:
                model.show_home()
            else:
                return False
            return True
        if not modifiers & CONTROL_MODIFIER:
            return False
        letter = letter_of(key, text)
        if letter == "f":
            self.focus_search()
        elif letter == "a" and modifiers & SHIFT_MODIFIER:
            self.show_ask()
        elif letter == "0":
            model.reset_zoom()
        elif key in (ord("="), ord("+")) or text in ("=", "+"):
            model.zoom(1)
        elif key in (ord("-"), ord("_")) or text in ("-", "_"):
            model.zoom(-1)
        else:
            return False
        return True

    def draw(self, w: float = 0.0, h: float = 0.0) -> None:
        self.model.process_events()
        if self.provider_settings is not None:
            self.provider_settings.process_events()
        io = im.get_io()
        # Ctrl/Cmd + wheel zooms, and so does Shift + wheel: on a trackpad Ctrl + scroll is the
        # operating system's screen magnifier and never reaches the application. Shift + wheel
        # is horizontal scrolling on most mice, so its delta may arrive on the x axis.
        notch = io.mouse_wheel or io.mouse_wheel_h
        if (io.key_ctrl or io.key_super or io.key_shift) and notch:
            self.model.zoom(1 if notch > 0 else -1)
            io.mouse_wheel = 0.0
            io.mouse_wheel_h = 0.0

        vp = im.get_main_viewport()
        width = float(w or vp.size[0] or 1200.0)
        height = float(h or vp.size[1] or 760.0)

        self.docks.draw((0.0, 0.0, width, height))
        self._draw_figure_window(width, height)
        self._draw_provider_settings()
        self.tour.draw(width, height)

    def _expand_inline_markup(
        self, text: str, as_markdown: bool = False
    ) -> tuple[str, list[tuple[str, str]]]:
        """Expand inline math and Sphinx/MyST roles, returning clean text and links.

        With ``as_markdown`` the roles become ``[label](target)`` Markdown links and the
        text keeps its emphasis, code spans and ``$math$``, for ``draw_inline`` to draw as runs.
        """
        base_dir = self.model.current_path.parent if self.model.current_path else None
        links: list[tuple[str, str]] = []

        text = literal_asterisks(text)

        # 1. Expand roles: {ref}`...`, {doc}`...`, {src}`...`, {cite}`...`
        def role_repl(m: re.Match) -> str:
            role, body = m.group(1), m.group(2)
            if role == "src":
                from chisurf.plugins.core.help.api import source_links

                clean_body = body.strip()
                caption = ""
                if "<" in clean_body and clean_body.endswith(">"):
                    caption, clean_body = (
                        clean_body[: clean_body.index("<")].strip(),
                        clean_body[clean_body.index("<") + 1 : -1],
                    )
                resolved = source_links.resolve(clean_body, base_dir)
                label = caption or source_links.link_label(clean_body, resolved)
                target = f"src:{clean_body}"
                if (label, target) not in links:
                    links.append((label, target))
                return f"[{label}]({target})" if as_markdown else f"`{label}`"

            if role == "cite":
                from chisurf.plugins.core.help.api import bibliography as bib
                from chisurf.plugins.core.help.api.xref import ref_index

                entries = bib.bibliography()
                refs = ref_index()
                labels = []
                for key in (k.strip() for k in body.split(",")):
                    if not key:
                        continue
                    entry = entries.get(key)
                    if entry is not None:
                        label = bib.short_citation(entry)
                        target = bib.entry_url(entry)
                        if (label, target) not in links:
                            links.append((label, target))
                        labels.append(f"[{label}]({target})" if as_markdown else label)
                    elif key in refs:
                        ref_entry = refs[key]
                        label = ref_entry[1] or key
                        target = f"{ref_entry[0]}#{key}"
                        if (label, target) not in links:
                            links.append((label, target))
                        labels.append(f"[{label}]({target})" if as_markdown else label)
                    else:
                        labels.append(f"`{key}`")
                return "; ".join(labels) if labels else body

            path, anchor, label = document_reference(role, body, base_dir)
            target = f"{path}#{anchor}" if (path and anchor) else (str(path) if path else body)
            caption = label or body
            if path or anchor:
                if (caption, target) not in links:
                    links.append((caption, target))
                return f"[{caption}]({target})" if as_markdown else caption
            return caption

        s = re.sub(r"\{(ref|doc|numref|eq|term|src|cite)\}`([^`]+)`", role_repl, text)

        # 2. Extract standard markdown links: [label](target)
        def link_repl(m: re.Match) -> str:
            label, target = m.group(1), m.group(2)
            from chisurf.plugins.core.help.api.source_links import is_source_path

            if is_source_path(target):
                if not target.startswith(("src:", "code:", "source:")):
                    target = f"src:{target}"
            if (label, target) not in links:
                links.append((label, target))
            return f"[{label}]({target})" if as_markdown else label

        s = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", link_repl, s)
        if as_markdown:
            return s, links

        # 3. Format inline math: $...$
        def math_repl(m: re.Match) -> str:
            expr = m.group(1).strip()
            return format_inline_math(expr)

        s = re.sub(r"(?<!\$)\$(?!\$)(.+?)(?<!\$)\$(?!\$)", math_repl, s)

        # 4. Strip stray markdown bold/italic asterisks for clean reading
        s = re.sub(r"\*\*([^*]+)\*\*", r"\1", s)
        s = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"\1", s)

        return s, links

    # -- Left Pane: Table of Contents & Search --------------------------------

    def _ancestors_of_current(self) -> set[int]:
        """ids of the tree nodes above the open page."""
        target = str(self.model.current_path) if self.model.current_path else None
        if target is None or self.model.toc is None:
            return set()

        def walk(node, trail):
            for child in node.children:
                if child.path and _resolved(child.path) == target:
                    return trail
                found = walk(child, trail | {id(child)})
                if found is not None:
                    return found
            return None

        return walk(self.model.toc, set()) or set()

    def _draw_toc_pane(self, box: tuple[float, float, float, float]) -> None:
        avail_w = box[2]
        if self.model.current_path != self._revealed_for:
            self._revealed_for = self.model.current_path
            self._reveal_keys = self._ancestors_of_current()

        if self.model.authoring_mode:
            statuses = [
                "all",
                help_review.STATUS_UNREVIEWED,
                help_review.STATUS_AI_REVIEWED,
                help_review.STATUS_REVIEWED,
                help_review.STATUS_STALE,
            ]
            im.set_next_item_width(avail_w)
            changed_filter, selected = im.combo(
                "##review_filter",
                statuses.index(self.model.review_filter),
                ["All pages", "Unreviewed", "AI-reviewed", "Human-reviewed", "Stale"],
            )
            im.set_item_tooltip(tr("Filter tracked documentation by its review status"))
            if changed_filter:
                self.model.review_filter = statuses[selected]
        # Search bar
        im.set_next_item_width(avail_w)
        if self._search_focus:
            from emtk.im_core import get_current_context

            get_current_context().state(("focus",)).pop("id", None)
            im.set_keyboard_focus_here()
            self._search_focus = False
        # The tree (or the results) scrolls under the search field, which stays in sight.
        changed, new_q = im.begin_filtered_list(
            "toc_tree_view",
            self.model.search_query,
            tr("Search documentation..."),
            tooltip=_with_shortcut(tr("Search documentation titles and text"), "Ctrl/Cmd+F"),
        )
        if changed:
            self.model.update_search(new_q)

        # Show Search Results if query active
        if self.model.search_query.strip():
            im.text_disabled(f"Search results for '{self.model.search_query.strip()}':")
            im.dummy(0.0, 4.0)

            if not self.model.search_results:
                im.text_disabled(tr("No matching documentation found."))
            else:
                for idx, res in enumerate(self.model.search_results):
                    im.push_id(f"sr_{idx}")
                    title = res.get("title") or "Untitled"
                    path_str = res.get("path", "")
                    excerpt = res.get("excerpt", "")

                    active = bool(
                        self.model.current_path
                        and _resolved(path_str) == str(self.model.current_path)
                    )
                    if im.selectable(title, active):
                        self.model.open_page(path_str)
                    im.set_item_tooltip(f"{title}\n{tr('Open this documentation item')}")
                    self._draw_document_context_menu(path_str)

                    if excerpt:
                        im.text_disabled(f"  {excerpt[:90]}...")
                    im.dummy(0.0, 2.0)
                    im.pop_id()
        else:
            # Show TOC Tree
            if self.model.toc:
                for idx, section in enumerate(self.model.toc.children):
                    self._draw_toc_node(section, f"sec_{idx}")
            else:
                im.text_disabled(tr("Documentation TOC is unavailable."))

        im.end_filtered_list()
        self._reveal_keys = set()

    def _matches_review_filter(self, node) -> bool:
        if not self.model.authoring_mode or self.model.review_filter == "all":
            return True
        if node.children:
            return any(self._matches_review_filter(child) for child in node.children)
        return (
            not node.path
            or not help_review.is_tracked(node.path)
            or self.model.review_status_for(node.path) == self.model.review_filter
        )

    def _draw_toc_node(self, node: help_toc.Node, key: str) -> None:
        if not self._matches_review_filter(node):
            return
        im.push_id(key)
        has_children = bool(node.children)

        if has_children:
            # The branch holding the open page opens itself once per page, as the
            # Qt tree expands to the selected item. `collapsing_header(label, True)`
            # plus the indent is `tree_node` opened from outside: emtk's tree_node
            # ignores `set_next_item_open`.
            if id(node) in self._reveal_keys:
                expanded = im.collapsing_header(node.title, True)
                if expanded:
                    im.indent()
            else:
                expanded = im.tree_node(node.title)
            im.set_item_tooltip(f"Expand or collapse {node.title}")
            if expanded:
                for idx, child in enumerate(node.children):
                    self._draw_toc_node(child, f"c_{idx}")
                im.tree_pop()
        else:
            is_active = bool(
                self.model.current_path
                and node.path
                and _resolved(node.path) == str(self.model.current_path)
            )
            label = node.title
            status = (
                self.model.review_status_for(node.path)
                if self.model.authoring_mode and node.path and help_review.is_tracked(node.path)
                else None
            )
            colors = {
                help_review.STATUS_REVIEWED: (130, 220, 140, 255),
                help_review.STATUS_AI_REVIEWED: (110, 190, 255, 255),
                help_review.STATUS_STALE: (235, 185, 95, 255),
                help_review.STATUS_UNREVIEWED: (225, 125, 125, 255),
            }
            if status in colors:
                colour = readable_text(colors[status])
                if is_active:  # the open page's row has a ground of its own
                    ground = [255.0 * part for part in im.get_style_color_vec4(Col.HEADER)[:3]]
                    colour = readable(colour, LEAST_FOR_TEXT, ground)
                im.push_style_color(Col.TEXT, colour)
            if im.selectable(label, is_active):
                if node.path:
                    self.model.open_page(node.path)
            if status in colors:
                im.pop_style_color()
            im.set_item_tooltip(f"{node.title} — {status}" if status else node.title)
            self._draw_document_context_menu(node.path)

        im.pop_id()

    def _draw_document_context_menu(self, path: str | pathlib.Path | None) -> None:
        if not path or not im.begin_popup_context_item("document_actions"):
            return
        if im.menu_item("Open document"):
            self.model.open_page(path)
        im.set_item_tooltip(tr("Open document"))
        if im.menu_item("View source"):
            if self.model.open_page(path):
                self.model.edit_mode = True
        im.set_item_tooltip(tr("View source"))
        if im.menu_item("Copy path"):
            im.set_clipboard_text(str(pathlib.Path(path).resolve()))
        im.set_item_tooltip(tr("Copy path"))
        im.end_popup()

    # -- Center Pane: Document Reader & Editor --------------------------------

    def _draw_document_pane(self, box: tuple[float, float, float, float]) -> None:
        im.set_next_item_width(max(100.0, box[2] - 64.0))
        changed, address = im.input_text(
            "##doc_address",
            self.model.address_text,
            hint=tr("docs/page.md#anchor, src:path#symbol, cite:key, URL or search"),
        )
        self.model.address_text = address
        im.set_item_tooltip(
            tr("Enter a document, source symbol, citation key or web address; press Enter or Go")
        )
        self.item_rects["doc_address"] = im.get_item_rect()
        if changed:
            self.tour.notify_used("doc_address")
        entered = im.is_item_active() and im.is_key_pressed(im.Key.ENTER)
        if changed and self.model.address_suggestions(address):
            im.open_popup("address_suggestions")
        im.same_line()
        pressed_go = im.button(tr("Go"))
        self.item_rects["go"] = im.get_item_rect()
        if pressed_go or entered:
            self.model.navigate_address(address)
            self.tour.notify_used("go")
        im.set_item_tooltip(tr("Navigate to this address or search for its text"))
        if im.begin_popup("address_suggestions"):
            if pressed_go or entered:
                im.close_current_popup()
            for index, suggestion in enumerate(self.model.address_suggestions(address)):
                if im.selectable(f"{suggestion}##address_{index}"):
                    self.model.navigate_address(suggestion)
                    im.close_current_popup()
                im.set_item_tooltip(tr("Open this documentation address"))
            im.end_popup()
        if self.model.navigation_error:
            im.text_wrapped(self.model.navigation_error)
        # Navigation toolbar. Each button has its own id: "Back" and "Prev" are both "Zurück"
        # in German, and a caption-derived id made the second press the first (disabled) one.
        if im.button(tr("Home") + "##home"):
            self.model.show_home()
            self.tour.notify_used("home")
        self.item_rects["home"] = im.get_item_rect()
        im.set_item_tooltip(_with_shortcut(tr("Show documentation start page"), "Alt+Home"))
        im.same_line()
        can_back = self.model.history_idx > 0
        im.begin_disabled(not can_back)
        if im.button(tr("Back") + "##history_back"):
            self.model.go_back()
        im.set_item_tooltip(
            _with_shortcut(tr("Return to the previous page in navigation history"), "Alt+Left")
        )
        im.end_disabled()

        im.same_line()
        can_fwd = self.model.history_idx < len(self.model.history) - 1
        im.begin_disabled(not can_fwd)
        if im.button(tr("Fwd") + "##history_forward"):
            self.model.go_forward()
        im.set_item_tooltip(
            _with_shortcut(tr("Advance to the next page in navigation history"), "Alt+Right")
        )
        im.end_disabled()

        im.same_line()
        if im.button(tr("Prev") + "##toc_previous"):
            self.model.go_prev_order()
        im.set_item_tooltip(tr("Open the previous document in the table of contents"))
        im.same_line()
        if im.button(tr("Next") + "##toc_next"):
            self.model.go_next_order()
        im.set_item_tooltip(tr("Open the next document in the table of contents"))

        im.dummy(0.0, 2.0)
        import webbrowser

        if im.button(tr("Online docs")):
            from chisurf.core.info import help_url

            webbrowser.open_new(help_url)
        im.set_item_tooltip(tr("Open the documentation website in a browser"))
        im.same_line()
        if im.button(tr("Videos")):
            webbrowser.open_new("https://www.peulen.xyz/tutorial/")
        im.set_item_tooltip(tr("Open tutorial videos in your web browser"))
        im.same_line()
        if action_button("guide"):
            self.tour.start()
        self.item_rects["guide"] = im.get_item_rect()

        im.same_line()
        im.text_disabled("|")
        im.same_line()

        # View / Edit Mode Toggle
        mode_btn_label = "Read" if self.model.edit_mode else "Source"
        im.begin_disabled(self.model.current_path is None)
        if im.button(mode_btn_label):
            self.model.edit_mode = not self.model.edit_mode
        im.set_item_tooltip(
            tr(
                "Switch between reading the document and editing its source; the virtual Home page has no source file"
            )
        )
        im.end_disabled()

        if self.model.edit_mode:
            im.same_line()
            if action_button(
                "save", tooltip=tr("Save changes to the current documentation source")
            ):
                self.model.save_current_page()

        im.same_line()
        # Review status badge with explicit icon
        if self.model.current_path is not None and help_review.is_tracked(self.model.current_path):
            badge_col, badge_text = self._status_badge(self.model.review_status)
            im.text_colored(badge_col, badge_text)
        im.same_line()
        # The three zoom buttons stay together and move to the next row when they do not fit
        # beside the others (a narrow dock, or the window magnified in Settings ▸ Fonts).
        pad = 2.0 * im.get_style().frame_padding[0]
        zoom_w = sum(im.calc_text_size(t)[0] + pad for t in ("A−", "Reset zoom", "A+"))
        zoom_w += 2.0 * im.get_style().item_spacing[0]
        if im.get_content_region_avail()[0] < zoom_w:
            im.new_line()
        if im.small_button("A−"):
            self.model.zoom(-1)
        im.set_item_tooltip(
            _with_shortcut(tr("Reduce document text by half a point"), "Ctrl/Cmd+-")
        )
        im.same_line()
        if im.small_button("Reset zoom"):
            self.model.reset_zoom()
        im.set_item_tooltip(
            _with_shortcut(tr("Restore the application font size", context="Help"), "Ctrl/Cmd+0")
        )
        im.same_line()
        if im.small_button("A+"):
            self.model.zoom(1)
            self.tour.notify_used("zoom_in")
        self.item_rects["zoom_in"] = im.get_item_rect()
        im.set_item_tooltip(
            _with_shortcut(
                tr("Increase document text by half a point; Ctrl/Command+wheel also zooms"),
                "Ctrl/Cmd+=",
            )
        )
        changed_authoring, authoring = im.checkbox(tr("Authoring tools"), self.model.authoring_mode)
        im.set_item_tooltip(
            tr(
                "Show human and AI review sign-off actions, status filters and manual review summary"
            )
        )
        if changed_authoring:
            self.model.authoring_mode = authoring
            if authoring:
                self.model.refresh_review_summary()
            else:
                self.model.review_filter = "all"
        if self.model.authoring_mode:
            im.same_line()
            changed_dev, include_dev = im.checkbox(
                tr("Developer docs"), self.model.include_development
            )
            im.set_item_tooltip(
                tr("Also list architecture notes and the bundled modules' documentation.")
            )
            if changed_dev:
                self.model.set_include_development(include_dev)
            tracked = self.model.current_path is not None and help_review.is_tracked(
                self.model.current_path
            )
            if tracked:
                for label, status in [
                    ("Mark human reviewed", help_review.STATUS_REVIEWED),
                    ("Mark AI reviewed", help_review.STATUS_AI_REVIEWED),
                    ("Clear review", help_review.STATUS_UNREVIEWED),
                ]:
                    if im.small_button(label):
                        self.model.set_review_status(status)
                    im.set_item_tooltip(
                        tr(
                            "Record this saved page's review status; later edits make the sign-off stale"
                        )
                    )
                    im.same_line()
                im.text_disabled("")
            else:
                im.text_disabled(
                    tr("Review sign-off is available for tracked documentation pages.")
                )
            im.text_wrapped(self.model.review_summary)
        crumbs = self.model.breadcrumb()
        if crumbs:
            im.text_disabled(" › ".join(crumbs))
        self._draw_ways_in()
        im.separator()
        # The scroll region starts clear of the toolbar's separator, so a row scrolled
        # half out of view reads as scrolled, not as cut off by the toolbar.
        im.dummy(0.0, 2.0)

        curr_y = im.get_cursor_screen_pos()[1]
        avail_w = box[2]
        avail_h = max(20.0, box[1] + box[3] - curr_y)

        if self.model.source_view and self.model.source_path:
            # Embedded Source Code Viewer
            if im.button(tr("Back to document")):
                self.model.source_view = False
            im.set_item_tooltip(tr("Return from the source view to the document"))

            im.same_line()
            im.text_disabled("|")
            im.same_line()
            sym_str = f" :: {self.model.source_symbol}" if self.model.source_symbol else ""
            line_str = f" (Line {self.model.source_line})" if self.model.source_line else ""
            im.text_colored(_style.HEADING_1, f"{self.model.source_path.name}{sym_str}{line_str}")

            im.same_line()
            im.text_disabled("|")
            im.same_line()
            if im.small_button("Open in code editor##open_ext"):
                from chisurf.emtk.code_links import open_source

                t = f"{self.model.source_path}#{self.model.source_symbol or (self.model.source_line or '')}"
                open_source(t)
            im.set_item_tooltip(tr("Open this source file in the code editor"))

            im.separator()
            curr_v_y = im.get_cursor_screen_pos()[1]
            rem_h = max(20.0, box[1] + box[3] - curr_v_y)
            im.text_editor("##doc_source_viewer", self.model.source_editor, (avail_w, rem_h))
            im.set_item_tooltip(
                tr("Read the referenced source; open the full code editor to edit it")
            )
            return

        if self.model.edit_mode:
            # Source Editor mode
            im.text_editor("##doc_source_editor", self.model.editor, (avail_w, avail_h))
            self.model.is_modified = self.model.editor.text != self.model.current_content
            im.set_item_tooltip(
                tr("Edit the documentation source; Save writes your changes to the document")
            )
        else:
            # Formatted Reader view
            self._draw_markdown_reader(avail_w, avail_h)

    def _draw_ways_in(self) -> None:
        """*In ChiSurf:* one button for each place of the program the open page is about."""
        from chisurf.core.support import program_links

        ways = self.model.ways_in()
        if not ways or self.model.edit_mode:
            return
        im.align_text_to_frame_padding()
        im.text_disabled(tr("In ChiSurf:"))
        pad = 2.0 * im.get_style().frame_padding[0]
        gap = im.get_style().item_spacing[0]
        more = im.calc_text_size("…")[0] + pad + gap

        def follow(link) -> None:
            self._handle_link_click(str(link))
            self.tour.notify_used("ways_in")

        for number, link in enumerate(ways):
            label = tr(program_links.caption(link))
            im.same_line()
            last = number == len(ways) - 1
            room = im.get_content_region_avail()[0] - (0.0 if last else more)
            if number and im.calc_text_size(label)[0] + pad > room:
                # What does not fit beside the others is in a menu, so the row stays one row.
                if im.small_button("…##ways_in"):
                    open_menu_below("ways_in")
                im.set_item_tooltip(tr("More places in ChiSurf this page is about."))
                if im.begin_popup("ways_in"):
                    for rest in ways[number:]:
                        if im.menu_item(f"{tr(program_links.caption(rest))}##{rest}"):
                            follow(rest)
                        im.set_item_tooltip(program_links.describe(rest, tr))
                    im.end_popup()
                break
            if im.small_button(f"{label}##{link}"):
                follow(link)
            if number == 0:
                self.item_rects["ways_in"] = im.get_item_rect()
            im.set_item_tooltip(program_links.describe(link, tr))

    def _status_badge(self, status: str) -> tuple[tuple[int, int, int, int], str]:
        if status == help_review.STATUS_REVIEWED:
            colour, label = (130, 220, 140, 255), "[Reviewed]"
        elif status == help_review.STATUS_AI_REVIEWED:
            colour, label = (110, 190, 255, 255), "[AI reviewed]"
        elif status == help_review.STATUS_STALE:
            colour, label = (235, 185, 95, 255), "[Needs review]"
        else:
            colour, label = (180, 185, 195, 255), "[Draft]"
        return readable_text(colour), label

    def _handle_link_click(self, target: str) -> None:
        target = str(target or "").strip()
        if not target:
            return

        if target.startswith(
            ("chisurf:", "cite:", "doi:", "http://", "https://", "ftp://", "mailto:")
        ):
            shown = self.model.address_text
            self.model.navigate_address(target)
            self.model.address_text = shown  # the page stays; the link opened elsewhere
            return

        from chisurf.plugins.core.help.api.source_links import is_source_path

        if target.startswith(("src:", "code:", "source:")) or is_source_path(target):
            base = self.model.current_path.parent if self.model.current_path else None
            from chisurf.emtk.code_links import open_source

            open_source(target, base)
            return

        if target.startswith("#"):
            self.model.jump_to_anchor(target.lstrip("#"))
            return

        self.model.open_page(target)

    def _draw_rich(
        self, text: str, tag: str, colour=None, bold: bool = False, prefix: str = ""
    ) -> None:
        """Draw inline Markdown as runs: links in place, real bold and code spans."""
        from emtk.widgets.markdown import draw_inline

        source, _ = self._expand_inline_markup(text, as_markdown=True)
        draw_inline(
            source,
            self._handle_link_click,
            tag,
            colour=colour,
            bold=bold,
            prefix=prefix,
            zoom=self.model.zoom_factor(),
        )

    def _draw_markdown_reader(self, width: float, height: float) -> None:
        """Render formatted markdown elements in an immediate-mode child container."""
        child_id = f"doc_{self.model.current_path or 'home'}"
        child_start_y = im.get_cursor_screen_pos()[1]
        self.figure_rects = []
        self.hovered_figure = ""
        # The reading column is centred and at most MAX_TEXT_WIDTH wide (scaled with the zoom),
        # measured every frame so it follows the window when it narrows.
        x0, y0 = im.get_cursor_screen_pos()
        margin = measure_margin(width, MAX_TEXT_WIDTH * self.model.zoom_factor())
        gutter = max(0.0, margin - 10.0)
        self.item_rects["doc_reader"] = (x0, y0, width, height)
        self.reader_column = width - 2.0 * gutter
        im.begin_child((x0 + gutter, y0, width - 2.0 * gutter, height), child_id=child_id)
        width = width - 2.0 * gutter

        if not self.model.current_blocks:
            im.dummy(0.0, 20.0)
            im.text_disabled(tr("No document content loaded."))
            im.end_child()
            return

        # One type scale for the reader and every other text (emtk.type_scale): the body is the
        # interface size, headings fixed steps above it; A-/A+ is a zoom on the whole scale.
        zoom = self.model.zoom_factor()
        push_text_style("body", zoom=zoom)

        for idx, block in enumerate(self.model.current_blocks):
            im.push_id(f"blk_{idx}")

            # Check targeted anchor
            if self.model.target_anchor and getattr(block, "anchors", None):
                wanted = self.model.target_anchor.lower().strip()
                wanted_stem = wanted.rstrip("s")
                words = [w.rstrip("s") for w in re.split(r"[^\w]+", wanted) if len(w) > 2]
                match = any(
                    wanted == a.lower()
                    or wanted in a.lower()
                    or a.lower() in wanted
                    or (wanted_stem and wanted_stem in a.lower())
                    or any(w in a.lower() for w in words)
                    for a in block.anchors
                )
                if match:
                    block_rel_y = im.get_cursor_screen_pos()[1] - child_start_y + im.get_scroll_y()
                    im.set_scroll_y(max(0.0, block_rel_y - 12.0))
                    self.model.target_anchor = None

            if block.kind == "h1":
                im.dummy(0.0, 12.0)
                clean_title, _ = self._expand_inline_markup(block.text)
                push_text_style("h1", zoom=zoom)
                _text_wrapped_coloured(_style.HEADING_1, clean_title)
                pop_text_style()
                im.dummy(0.0, 2.0)
                im.separator()
                im.dummy(0.0, 6.0)

            elif block.kind == "h2":
                im.dummy(0.0, 10.0)
                clean_title, _ = self._expand_inline_markup(block.text)
                push_text_style("h2", zoom=zoom)
                _text_wrapped_coloured(_style.HEADING_2, clean_title)
                pop_text_style()
                im.dummy(0.0, 4.0)

            elif block.kind == "h3":
                im.dummy(0.0, 8.0)
                clean_title, _ = self._expand_inline_markup(block.text)
                push_text_style("h3", zoom=zoom)
                _text_wrapped_coloured(_style.HEADING_3, clean_title)
                pop_text_style()
                im.dummy(0.0, 3.0)

            elif block.kind == "h4":
                im.dummy(0.0, 6.0)
                clean_title, _ = self._expand_inline_markup(block.text)
                push_text_style("h4", zoom=zoom)
                _text_wrapped_coloured(_style.HEADING_4, clean_title)
                pop_text_style()
                im.dummy(0.0, 2.0)

            elif block.kind == "p":
                self._draw_rich(block.text, f"p{idx}")
                im.dummy(0.0, 4.0)

            elif block.kind == "math":
                im.dummy(0.0, 4.0)
                im.math(
                    block.text,
                    colour=_style.TEXT,
                    **math_args("body", zoom=zoom),
                    align_center=True,
                    max_width=max(50.0, width - 28.0),
                )
                im.dummy(0.0, 4.0)

            elif block.kind == "figure":
                tex = self.texture_mgr.get_figure_texture(block.arg, self.model.current_path)
                # A caption is prose: its source line breaks are not line breaks, or it
                # wraps at the source column instead of the reader's.
                caption = ""
                if block.text:
                    caption, _ = self._expand_inline_markup(block.text)
                    caption = re.sub(r"(?<!\n)\n(?!\n)", " ", caption).strip()
                im.dummy(0.0, 6.0)
                if tex is not None:
                    max_w = max(100.0, width - 28.0)
                    pct = 1.0
                    if block.items and len(block.items) > 1 and "%" in str(block.items[1]):
                        try:
                            pct = float(str(block.items[1]).replace("%", "").strip()) / 100.0
                        except ValueError:
                            pct = 1.0
                    target_max_w = max_w * pct
                    scale = self.texture_mgr.figure_scale(tex)
                    # Enlarged to the column (at most MAX_UPSCALE times its own pixels), never
                    # taller than the reader, so a narrow plot does not sit there as a thumbnail.
                    shown = figure_size(
                        tex.width * scale,
                        tex.height * scale,
                        target_max_w,
                        max_height=max(160.0, height - 40.0),
                    )
                    column = im.get_content_region_avail()[0]
                    if im.is_rect_visible((max(column, shown[0]), shown[1])):
                        self.texture_mgr.figure_drawn(block.arg, self.model.current_path)
                        im.image(tex, size=shown, align_center=True)
                        self._figure_click(tex, block.arg, scale, shown)
                    else:  # scrolled away: its place, not its pixels
                        x, y = im.get_cursor_screen_pos()
                        left = x + max(0.0, (column - shown[0]) * 0.5)
                        self.figure_rects.append((left, y, *shown, block.arg))
                        im.dummy(column, shown[1])
                else:
                    self._draw_missing_figure(block.arg, width)
                if caption:
                    im.dummy(0.0, 2.0)
                    push_text_style("caption", zoom=zoom)
                    im.push_style_color(Col.TEXT, _style.TEXT_QUOTE)
                    im.text_wrapped(f"{tr('Figure')}: {caption}")
                    im.pop_style_color()
                    pop_text_style()
                im.dummy(0.0, 6.0)

            elif block.kind == "code":
                im.dummy(0.0, 2.0)
                lang_tag = f" [{block.arg}]" if block.arg else ""
                im.text_disabled(f"Code{lang_tag}")
                im.same_line()
                if action_button(
                    "copy", id=f"cp_{idx}", tooltip=tr("Copy this code block to the clipboard")
                ):
                    try:
                        from emtk.clipboard import copy as copy_to_clipboard

                        copy_to_clipboard(block.text)
                    except Exception:
                        pass

                push_text_style("code", zoom=zoom)
                im.push_style_color(Col.FRAME_BG, _style.CODE_BG)
                im.text_wrapped(block.text)
                im.pop_style_color()
                pop_text_style()
                im.dummy(0.0, 4.0)

            elif block.kind == "admonition":
                adm_color = (
                    (110, 190, 255, 255)
                    if block.arg in ("note", "tip", "hint", "seealso")
                    else (
                        (235, 185, 95, 255)
                        if block.arg in ("warning", "caution", "attention")
                        else (245, 110, 110, 255)
                    )
                )
                adm_title = block.items[0] if block.items else block.arg.capitalize()
                clean_body, _ = self._expand_inline_markup(block.text)
                clean_body = clean_body.replace("`", "")
                im.dummy(0.0, 4.0)
                x, y = im.get_cursor_screen_pos()
                body_w = max(40.0, width - 24.0)
                measured_w, measured_h = im.calc_text_size(clean_body, wrap_width=body_w)
                line_height = im.get_text_line_height_with_spacing()
                estimated_lines = max(1, int((measured_h + line_height - 1) // line_height))
                if measured_w > body_w:
                    estimated_lines *= max(1, int((measured_w + body_w - 1) // body_w))
                panel_h = 20.0 + line_height * (1 + estimated_lines)
                draw_list = im.get_window_draw_list()
                draw_list.add_rect_filled((x, y), (x + width, y + panel_h), _style.CODE_BG)
                draw_list.add_rect_filled((x, y), (x + 3.0, y + panel_h), adm_color)
                im.indent(12.0)
                im.dummy(0.0, 6.0)
                push_text_style("body", bold=True, zoom=zoom)
                im.text_colored(adm_color, adm_title)
                pop_text_style()
                self._draw_rich(block.text, f"adm{idx}")
                im.dummy(0.0, 8.0)
                im.unindent(12.0)
                remaining = y + panel_h - im.get_cursor_screen_pos()[1]
                if remaining > 0:
                    im.dummy(0.0, remaining)
                im.dummy(0.0, 6.0)

            elif block.kind == "table" and block.items:
                rows = [item.split("\t") for item in block.items]
                cols = max(len(r) for r in rows) if rows else 1
                im.dummy(0.0, 4.0)
                natural, minimal = [], []
                for column in range(cols):
                    texts = [
                        self._expand_inline_markup(row[column])[0].replace("`", "")
                        for row in rows
                        if column < len(row)
                    ]
                    words = [max(text.split(), key=len, default="") for text in texts]
                    code = max(
                        (
                            word
                            for row in rows
                            if column < len(row)
                            for span in re.findall(r"`([^`]+)`", row[column])
                            for word in span.split()
                        ),
                        key=len,
                        default="",
                    )
                    push_text_style("code", zoom=zoom)
                    code_width = im.calc_text_size(code)[0] + 8.0 if code else 0.0
                    pop_text_style()
                    natural.append(max(im.calc_text_size(t)[0] for t in texts) + 24.0)
                    minimal.append(
                        max(code_width, *(im.calc_text_size(w)[0] for w in words)) + 24.0
                    )
                    natural[-1] = max(natural[-1], minimal[-1])
                column_widths = table_column_widths(natural, minimal, max(100.0, width - 28.0))
                table_width = sum(column_widths)
                if im.begin_table(
                    f"tbl_{idx}",
                    cols,
                    flags=im.TableFlags.BORDERS | im.TableFlags.ROW_BG,
                    size=(table_width, 0.0),
                ):
                    for column, column_width in enumerate(column_widths):
                        im.table_setup_column(
                            str(column),
                            flags=im.TableColumnFlags.WIDTH_FIXED,
                            init_width_or_weight=column_width,
                        )
                    for r_idx, row in enumerate(rows):
                        im.table_next_row()
                        for c_idx in range(cols):
                            cell_text = row[c_idx] if c_idx < len(row) else ""
                            im.table_next_column()
                            if r_idx == 0:
                                self._draw_rich(
                                    cell_text,
                                    f"c{idx}_{r_idx}_{c_idx}",
                                    colour=_style.HEADING_1,
                                    bold=True,
                                )
                            else:
                                self._draw_rich(cell_text, f"c{idx}_{r_idx}_{c_idx}")
                    im.end_table()
                im.dummy(0.0, 4.0)

            elif block.kind == "list_item":
                bullet = (
                    block.arg if block.arg and not block.arg.startswith(("-", "*", "+")) else "•"
                )
                self._draw_rich(block.text, f"li{idx}", prefix=f"  {bullet}  ")
                im.dummy(0.0, 1.0)

            elif block.kind == "hr":
                im.dummy(0.0, 4.0)
                im.separator()
                im.dummy(0.0, 4.0)

            im.pop_id()

        im.dummy(0.0, 50.0)
        pop_text_style()
        im.end_child()

    def _draw_missing_figure(self, path: str, width: float) -> None:
        """A visible placeholder where a figure could not be loaded: never a blank box."""
        x, y = im.get_cursor_screen_pos()
        box_w = min(max(160.0, width - 28.0), 520.0)
        box_h = 3.0 * im.get_text_line_height_with_spacing()
        draw_list = im.get_window_draw_list()
        draw_list.add_rect_filled((x, y), (x + box_w, y + box_h), _style.CODE_BG)
        draw_list.add_rect((x, y), (x + box_w, y + box_h), _style.TEXT_DANGER)
        im.dummy(0.0, 4.0)
        im.indent(8.0)
        im.push_style_color(Col.TEXT, _style.TEXT_DANGER)
        im.text_wrapped(tr("missing: {path}").format(path=path))
        im.pop_style_color()
        im.unindent(8.0)
        remaining = y + box_h - im.get_cursor_screen_pos()[1]
        if remaining > 0:
            im.dummy(0.0, remaining)

    def _draw_provider_settings(self) -> None:
        if not self.provider_settings_open or self.provider_settings is None:
            return
        im.set_next_window_size((700, 660), im.Cond.FIRST_USE_EVER)
        if im.begin("Provider settings##help_provider_settings"):
            if im.button(tr("Close provider settings")):
                self.provider_settings_open = False
            im.set_item_tooltip(tr("Close the shared provider configuration form"))
            im.begin_child(
                (*im.get_cursor_screen_pos(), *im.get_content_region_avail()),
                child_id="help_provider_fields",
            )
            self.provider_settings.draw_inline()
            im.end_child()
        im.end()

    # -- Right Pane: Ask AI Assistant -----------------------------------------

    def _draw_ask_pane(self, box: tuple[float, float, float, float]) -> None:
        avail_w = box[2]

        im.text_colored(_style.HEADING_1, "Ask Documentation AI")
        im.text_disabled(tr("Grounded Q&A from ChiSurf docs"))
        if im.small_button("Provider settings…"):
            if self.provider_settings is None:
                # (was AISettingsGui, which no longer exists: this button raised ImportError)
                from chisurf.plugins.ai_settings.gui.app import AISettingsApp

                self.provider_settings = AISettingsApp()
            self.provider_settings_open = True
        im.set_item_tooltip(
            tr("Configure the shared API provider, masked credential, models and sampling")
        )
        im.separator()

        if not self.model.chat_history.messages:
            # The empty pane says what it is for: a blank box teaches a first-time reader nothing.
            for paragraph in EMPTY_STATE:
                im.text_wrapped(tr(paragraph))
            im.separator()

        # Quick question prompt buttons
        for q_idx, q_text in enumerate(QUICK_QUESTIONS):
            if im.small_button(f"{q_text}##quick_{q_idx}"):
                self.model.ask(q_text)
            im.set_item_tooltip(f"Ask the documentation assistant: {q_text}")

        im.separator()

        # Transcript and input bar
        input_total_h = 52.0 + 30.0 + 14.0
        curr_y = im.get_cursor_screen_pos()[1]
        rem_h = max(70.0, box[1] + box[3] - curr_y - input_total_h)
        transcript_h = rem_h

        draw_chat_transcript(
            self.model.chat_history,
            size=(avail_w, transcript_h),
            on_insert_code=None,
            on_replace_code=None,
            on_link=self._handle_link_click,
        )

        im.separator()

        new_prompt, send_requested = draw_chat_input_bar(
            self.model.input_prompt,
            is_generating=self.model.is_asking,
            on_send=self.model.ask,
            on_cancel=self.model.cancel_ask,
            on_clear=self.model.chat_history.clear,
            input_height=52.0,
        )
        self.model.input_prompt = new_prompt


class HelpApp(ImApp):
    """Standalone pure EMTK Application for the ChiSurf Help Browser."""

    def __init__(self) -> None:
        spec = json.loads(
            pathlib.Path(__file__).with_suffix(".view.json").read_text(encoding="utf-8")
        )
        self.window_size = window_size(spec, (800, 600))
        self.model = HelpModel()
        self.help_gui = HelpGui(model=self.model)
        super().__init__(gui=self._render, continuous=False)

    def key(self, key, text="", modifiers=0):
        """Browser shortcuts: Ctrl/Cmd+F search, Alt+Left/Right history, Alt+Home, Ctrl/Cmd+Shift+A ask, zoom."""
        if self.help_gui.handle_key(key, text, modifiers):
            self.wants_frame = True
            return True
        return super().key(key, text, modifiers)

    def export_settings(self) -> dict:
        return {"font_size": self.model.font_size}

    def restore_settings(self, settings: dict) -> None:
        value = settings.get("font_size")
        if isinstance(value, (int, float)):
            self.model.set_font_size(value)

    def close(self) -> None:
        self.model.close()
        if self.help_gui.provider_settings is not None:
            self.help_gui.provider_settings.close()

    def animating(self) -> bool:
        if self.model._closed:
            return False
        return (
            super().animating()
            or self.model.is_asking
            or not self.model.event_queue.empty()
            or (
                self.help_gui.provider_settings is not None and self.help_gui.provider_settings.busy
            )
        )

    def _render(self) -> None:
        self.help_gui.draw()


def make_help_app() -> HelpApp:
    """Factory for pure EMTK execution (e.g. via emtk.native or emtk.web)."""
    return HelpApp()


def main() -> None:
    """Run Help Browser directly via pure EMTK without Qt."""
    from emtk.native import main as emtk_main

    emtk_main(["--app", "chisurf.plugins.core.help.gui.help_app:make_help_app"])


if __name__ == "__main__":
    main()
