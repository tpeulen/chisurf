"""Tests for how a documentation page is turned into what the reader sees.

Each of these covers something that was showing on screen as raw markup: a MyST
target, an admonition fence, a LaTeX formula, a cross-reference role. They are
written against the *rendered output* rather than the pipeline, because that is
what the defect looked like.
"""

import pathlib
import re

import pytest

from chisurf.plugins.core.help.api import theme as theme_api
from chisurf.plugins.core.help.api.markdown import render_body, render_markdown
from chisurf.plugins.core.help.api.mathtext import (
    MathRenderer,
    html_math,
    math_rows,
    normalise_latex,
    split_math,
)
from chisurf.plugins.core.help.api.rst import render_rst

# ── MyST constructs ─────────────────────────────────────────────────


def test_cross_reference_target_is_not_shown():
    """``(concept-fret)=`` is an anchor; every concept page opened on it."""
    html = render_body("(concept-fret)=\n# FRET\n\nText.\n")
    assert "(concept-fret)=" not in html
    assert 'name="concept-fret"' in html


def test_admonition_becomes_a_box_not_a_fence():
    html = render_body(":::{note}\nMind the gap.\n:::\n")
    assert ":::" not in html
    assert "admonition" in html and "Note" in html
    # A one-cell table: Qt paints a div's background behind its own line only.
    assert "<table" in html and "<td" in html


def test_admonition_keeps_its_own_title():
    html = render_body("```{seealso}\nTheory\n\nMore.\n```\n")
    assert "See also" in html


def test_figure_directive_renders_the_image_and_caption():
    html = render_body(
        "```{figure} figures/x.png\n:name: fig-x\n:width: 90%\n\nThe caption.\n```\n"
    )
    assert "<img" in html and 'src="figures/x.png"' in html
    assert "The caption." in html
    assert 'name="fig-x"' in html
    assert "{figure}" not in html


def test_a_directive_fence_is_not_read_as_inline_code():
    """The closing back-ticks used to pair with the opening ones as a code span."""
    text = "Before.\n\n```{figure} figures/x.png\n\nCaption.\n```\n\nAfter.\n"
    html = render_body(text)
    assert "<code>" not in html
    assert "After." in html


def test_code_fence_survives_intact():
    html = render_body("```python\nx = 1  # {note}\n```\n")
    assert "<pre>" in html and "x = 1" in html
    assert "admonition" not in html


def test_toctree_is_navigation_and_is_dropped():
    html = render_body("```{toctree}\n:maxdepth: 1\n\nsomething\n```\n\nText.\n")
    assert "toctree" not in html
    assert "Text." in html


def test_tables_render_as_tables():
    html = render_body("| a | b |\n|---|---|\n| 1 | 2 |\n")
    assert "<table>" in html and "<th>" in html


# ── mathematics ─────────────────────────────────────────────────────


def test_inline_maths_is_text_not_a_picture():
    """An image sits at its own baseline and in its own font; text does not."""
    renderer = MathRenderer()
    out = renderer.to_html(r"\tau_D", display=False)
    assert "<img" not in out
    assert "τ" in out and "<sub>" in out


def test_inline_maths_almost_never_becomes_an_image():
    """A picture in the middle of a sentence is what "horrible" looked like.

    An inline image sits at its own baseline, at its own size, and a tall one
    (a fraction, a sum with limits) shoves the line apart and floats above the
    words around it. Inline mathematics is therefore converted to HTML text —
    slashed fractions, sub/superscript limits, combining accents — and only
    genuinely two-dimensional constructs (matrices) may fall through.
    """
    import re

    from chisurf.plugins.core.help.api.toc import docs_root

    rasterised = []
    for page in sorted(docs_root().rglob("*.md")):
        text = re.sub(r"```.*?```", " ", page.read_text(encoding="utf-8"), flags=re.DOTALL)
        text = re.sub(r"`[^`\n]*`", " ", text)
        for kind, payload in split_math(text):
            if kind != "inline":
                continue
            if html_math(payload.strip()) is None:
                rasterised.append((page.name, payload.strip()[:60]))
    assert len(rasterised) <= 6, rasterised


def test_a_fraction_in_a_sentence_is_slashed_not_stacked():
    assert html_math(r"x_i = a_i/\sum_j a_j") is not None
    assert html_math(r"\frac{\tau_{DA}}{\tau_D}") == (
        "τ<sub><i>D</i><i>A</i></sub>/τ<sub><i>D</i></sub>"
    )
    # ...and precedence is kept when the slash would otherwise change the sense.
    assert html_math(r"\frac{a+b}{c}") == "(<i>a</i>+<i>b</i>)/<i>c</i>"


@pytest.mark.parametrize(
    "latex, shown",
    [
        (r"\lceil n/b\rceil", "⌈<i>n</i>/<i>b</i>⌉"),
        (r"\lfloor n/b\rfloor", "⌊<i>n</i>/<i>b</i>⌋"),
        (r"r\otimes I", "<i>r</i>&#8201;⊗&#8201;<i>I</i>"),
        (r"t\bmod T", "<i>t</i>&#8201;mod&#8201;<i>T</i>"),
    ],
)
def test_rounding_convolution_and_modulo_stay_text_in_a_sentence(latex, shown):
    assert html_math(latex) == shown


def test_an_inline_image_is_centred_on_the_line():
    """The few that remain must not hang below the baseline."""
    renderer = MathRenderer()
    out = renderer.to_html(r"\begin{pmatrix}a & b\\ c & d\end{pmatrix}", display=False)
    if "<img" in out:
        assert "vertical-align: middle" in out


def test_display_maths_is_typeset():
    renderer = MathRenderer()
    out = renderer.to_html(r"E = \frac{1}{1 + (R/R_0)^6}", display=True)
    assert "<img" in out and "data:image/png;base64," in out


def test_typeset_maths_has_no_opaque_background():
    """A white card behind every formula is what a dark theme showed before."""
    import base64
    import io

    renderer = MathRenderer(colour="#ffffff")
    out = renderer.to_html(r"\sqrt{x}", display=True)
    payload = out.split("base64,")[1].split('"')[0]
    data = base64.b64decode(payload)
    Image = pytest.importorskip("PIL.Image", reason="Pillow not installed")
    image = Image.open(io.BytesIO(data)).convert("RGBA")
    assert image.getpixel((0, 0))[3] == 0


def test_latex_the_engine_cannot_read_is_rewritten():
    for source in (r"\tfrac12", r"\lVert x\rVert", r"\big(x\big)", r"a \le b"):
        assert MathRenderer()._image_tag(source, False) is not None, source


def test_every_formula_in_the_documentation_typesets():
    """A page of unreadable LaTeX is worse than no page; keep it at zero."""
    import re

    from chisurf.plugins.core.help.api.toc import docs_root

    renderer = MathRenderer()
    failures = []
    for page in sorted(docs_root().rglob("*.md")):
        text = page.read_text(encoding="utf-8")
        text = re.sub(r"```.*?```", " ", text, flags=re.DOTALL)
        text = re.sub(r"`[^`\n]*`", " ", text)
        for kind, payload in split_math(text):
            if kind == "text":
                continue
            for row in math_rows(payload) if kind == "display" else [payload]:
                if kind == "inline" and html_math(row) is not None:
                    continue
                if renderer._image_tag(row, kind == "display") is None:
                    failures.append((page.name, row[:60]))
    assert not failures, failures[:5]


def test_a_wide_formula_is_stacked_rather_than_shrunk():
    """``A, \\qquad B`` that does not fit becomes two lines, both full size.

    Shrinking is the wrong answer twice over: it leaves one equation on a page
    visibly smaller than the rest, and it is only reached because the formula
    was going to overflow — which in Qt gives the *whole page* a horizontal
    scrollbar, so every paragraph starts sliding sideways under the reader.
    """
    renderer = MathRenderer(font_size=10.5, max_width=200)
    html = renderer.to_html(
        r"E = \frac{a}{b}, \qquad S = \frac{c}{d}, \qquad R = \frac{e}{f}", display=True
    )
    assert html.count("<img") == 3
    assert "<br>" in html


def test_a_split_never_orphans_part_of_an_expression():
    """A ``\\quad`` inside a group is spacing, not a place to break."""
    from chisurf.plugins.core.help.api.mathtext import _side_by_side

    assert _side_by_side(r"\frac{a \quad b}{c}") == [r"\frac{a \quad b}{c}"]
    assert _side_by_side(r"E = a, \qquad S = b") == ["E = a,", "S = b"]
    # A thin space separates neighbours inside one expression; breaking there
    # would leave the arrow alone on a line of its own.
    assert _side_by_side(r"A \;\longrightarrow\; B") == [r"A \;\longrightarrow\; B"]


def test_no_formula_in_the_documentation_overflows_the_text_column():
    """At the size pages are read at, every formula fits the column it is in."""
    import re as _re

    from chisurf.plugins.core.help.api.toc import docs_root

    renderer = MathRenderer(font_size=10.5)
    over = []
    root = docs_root()
    for page in sorted(root.rglob("*.md")) + sorted(root.rglob("*.rst")):
        if "_build" in page.parts:
            continue
        text = _re.sub(r"```.*?```", " ", page.read_text(encoding="utf-8"), flags=_re.DOTALL)
        text = _re.sub(r"`[^`\n]*`", " ", text)
        for kind, payload in split_math(text):
            if kind != "display":
                continue
            html = renderer.to_html(payload, display=True)
            for width in _re.findall(r'width="(\d+)"', html):
                if int(width) >= renderer.max_width:
                    over.append((page.name, int(width), payload.strip()[:60]))
    assert not over, over[:5]


def test_a_label_under_a_term_stays_under_it():
    """``\\underbrace{X}_{label}`` must not turn the label into a subscript.

    The rewrite used to be a regex with one level of nesting baked in, so a
    braced term one level deeper — a fraction inside a delimiter — silently fell
    through to the fallback and the label came out stuck to the end of the
    expression as "amplitudedecay".
    """
    out = normalise_latex(
        r"\underbrace{\Bigl(1 + \tfrac{\mathrm{MSD}}{w_r^2}\Bigr)^{-1}}_{\text{amplitude decay}}"
    )
    assert "underset" in out
    assert "underbrace" not in out
    # ...and the space inside the label survives: mathtext drops ordinary
    # spaces in maths mode, so the two words ran together.
    assert r"amplitude\ decay" in out


def test_a_matrix_keeps_its_shape_when_it_is_flattened():
    """Mathtext has no matrix, so one becomes "[a, b; c, d]" — not "[abcd]"."""
    out = normalise_latex(r"\begin{bmatrix}a & b\\ c & d\end{bmatrix}")
    assert "," in out and ";" in out and "bmatrix" not in out
    assert out.startswith("[") and out.endswith("]")
    # Small enough to be text, so an inline matrix is no longer a picture.
    assert html_math(r"D=\left[\begin{smallmatrix}1&\alpha\\0&\gamma\end{smallmatrix}\right]")


def test_multiline_display_maths_becomes_several_lines():
    rows = math_rows(r"a = b \\ c = d")
    assert rows == ["a = b", "c = d"]
    assert "\n" not in normalise_latex("a = b\n\\qquad c = d")


# ── reStructuredText ────────────────────────────────────────────────


def test_rst_seealso_is_rendered_not_dropped():
    """Unknown directives are dropped silently; the manual's links were in one."""
    html = render_rst("Title\n=====\n\n.. seealso::\n\n   Read this.\n")
    assert "See also" in html and "Read this." in html


def test_rst_reference_role_becomes_a_link():
    html = render_rst("Title\n=====\n\nTheory: :ref:`concept-fcs-correlation`.\n")
    assert "<a" in html and "fcs_correlation.md" in html
    # And it reads as the page, not as the label.
    assert "concept-fcs-correlation<" not in html


def test_rst_page_title_is_a_first_level_heading():
    """Manual pages were split out mid-document and kept their depth."""
    html = render_rst('Deep page\n"""""""""\n\nText.\n')
    assert "<h1" in html


def test_rst_gets_the_theme():
    html = render_rst("Title\n=====\n\nText.\n", theme=theme_api.DARK)
    assert theme_api.DARK.background in html


# ── page assembly ───────────────────────────────────────────────────


def test_rendered_page_carries_the_running_theme():
    html = render_markdown("# Title\n\nText.\n", theme=theme_api.DARK)
    assert theme_api.DARK.background in html
    assert theme_api.DARK.link in html


def test_front_matter_is_metadata_not_prose():
    html = render_body("---\ntitle: x\n---\n\n# Real title\n")
    assert "title: x" not in html


def _as_the_browser_renders(page: pathlib.Path, math: "MathRenderer") -> str:
    """Render *page* through the same chain the browser uses.

    The browser expands cross-reference, citation and source roles *before*
    handing the text to a renderer, so a test that calls the renderer alone
    checks something no reader ever sees.
    """
    from chisurf.emtk.doc_links import expand_roles
    from chisurf.plugins.core.help.api.bibliography import expand_citations
    from chisurf.plugins.core.help.api.render import render_document
    from chisurf.plugins.core.help.api.source_links import expand_source_roles

    text = page.read_text(encoding="utf-8")
    if page.suffix == ".md":
        text = expand_source_roles(expand_citations(expand_roles(text, page.parent)))
    return render_document(text, page, math=math) or ""


#: Markup that means the renderer gave up and the reader is looking at source.
_LEAKED_MARKUP = (
    ":::{",
    "```{",
    "$$",
    "{ref}",
    "{doc}",
    "{numref}",
    "{cite}",
    "{src}",
    "{term}",
    ":ref:`",
    ":doc:`",
    ":numref:`",
    ":cite:`",
    ":src:`",
)

_CODE_BLOCK = re.compile(r"<pre.*?</pre>|<code.*?</code>", re.DOTALL)
# A rendered equation is an image whose alt text is its LaTeX source, and LaTeX braces
# (``k^\mathrm{ref}``) look like a role; alt text is not prose, so it is not searched.
_ALT_TEXT = re.compile(r'\salt="[^"]*"')


def test_no_page_in_the_tree_leaks_its_markup():
    """Every shipped page, in both languages, reaches the reader as prose.

    Not a spot check: a role registered for Markdown and forgotten for
    reStructuredText renders as its own source text — visible to any reader and
    to no assertion that only looks at the pages it already knew about. Code
    spans are excluded, because a page that *documents* the syntax must be able
    to show it.
    """
    from chisurf.plugins.core.help.api.toc import docs_root

    root = docs_root()
    renderer = MathRenderer()
    offenders = []
    pages = [
        p
        for p in sorted(root.rglob("*.md")) + sorted(root.rglob("*.rst"))
        if "_build" not in p.parts
    ]
    assert len(pages) > 100, "the documentation tree was not found"
    for page in pages:
        html = _CODE_BLOCK.sub(" ", _as_the_browser_renders(page, renderer))
        html = _ALT_TEXT.sub(" ", html)
        for marker in _LEAKED_MARKUP:
            if marker in html:
                offenders.append((str(page.relative_to(root)), marker))
    assert not offenders, offenders[:10]


def test_documents_dispatch_on_suffix():
    from chisurf.plugins.core.help.api.render import render_document

    assert "<h1" in render_document("# Title\n", pathlib.Path("x.md"))
    assert "<h1" in render_document("Title\n=====\n", pathlib.Path("x.rst"))


# ── citations ───────────────────────────────────────────────────────


def test_a_citation_becomes_a_link_to_the_paper():
    """``{cite}`key``` is the one way a page cites, in both renderers."""
    from chisurf.plugins.core.help.api import bibliography as bib

    entries = bib.bibliography()
    if not entries:
        pytest.skip("no bibliography in this checkout")
    key = "magde1972"
    assert key in entries
    expanded = bib.expand_citations(f"See {{cite}}`{key}`.")
    assert "doi.org" in expanded and "Magde" in expanded
    assert "{cite}" not in expanded


def test_a_work_without_a_doi_still_leads_somewhere():
    """A reader wants the paper, so an entry with no identifier gets a search."""
    from chisurf.plugins.core.help.api import bibliography as bib

    entry = bib.Entry(key="x", authors="A. Author", title="Some title", year="2020")
    url = bib.entry_url(entry)
    assert url.startswith("https://") and "Some+title" in url


def test_every_citation_in_the_documentation_resolves():
    """A key with no entry would render as a dead code span."""
    from chisurf.plugins.core.help.api import bibliography as bib
    from chisurf.plugins.core.help.api.toc import docs_root

    unknown = {}
    for page in list(docs_root().rglob("*.md")) + list(docs_root().rglob("*.rst")):
        if "_build" in page.parts:
            continue
        missing = bib.unknown_keys(page.read_text(encoding="utf-8"))
        if missing:
            unknown[page.name] = missing
    assert not unknown, unknown


def test_every_source_link_in_the_documentation_resolves():
    """A link into the code must land on a file, and on the symbol it names.

    This is the whole reason source links are addressed by symbol rather than by
    line: a rename has to fail here, in a test, rather than quietly open the
    right file at the wrong place for a reader.
    """
    from chisurf.plugins.core.help.api import source_links as src
    from chisurf.plugins.core.help.api.toc import docs_root

    root = docs_root()
    rst_role = re.compile(r":src:`([^`]+)`")
    broken = []
    for page in list(root.rglob("*.md")) + list(root.rglob("*.rst")):
        if "_build" in page.parts:
            continue
        text = page.read_text(encoding="utf-8")
        for match in list(src.SRC_ROLE.finditer(text)) + list(rst_role.finditer(text)):
            body = match.group(1).strip()
            if "<" in body and body.endswith(">"):
                body = body[body.index("<") + 1 : -1]
            resolved = src.resolve(body)
            if resolved is None:
                broken.append((page.name, body, "no such file"))
            elif resolved.missing_symbol:
                broken.append((page.name, body, "no such symbol"))
    assert not broken, broken[:10]


def test_a_source_link_reads_as_the_path_it_points_at():
    """Both renderers label a link the same way, or the app and site diverge."""
    from chisurf.plugins.core.help.api.source_links import expand_source_roles

    out = expand_source_roles("{src}`chisurf/core/fitting/fit.py#sample_fit`")
    assert "chisurf/core/fitting/fit.py::sample_fit" in out
    assert "](chisurf/core/fitting/fit.py#sample_fit)" in out


def test_the_literature_page_lists_every_work():
    """The page is generated; a work added to the bibliography must appear."""
    from chisurf.plugins.core.help.api import bibliography as bib
    from chisurf.plugins.core.help.api.toc import docs_root

    page = docs_root() / "references" / "index.md"
    if not page.is_file():
        pytest.skip("no Literature page in this checkout")
    text = page.read_text(encoding="utf-8")
    for key, entry in bib.bibliography().items():
        assert f"({key})=" in text, key
        assert bib.entry_url(entry) in text, key


def test_a_heading_with_maths_keeps_a_usable_id():
    """A placeholder token inside an id spilled the attribute into the page."""
    html = render_body("## Where the reference $D$ comes from\n", math=MathRenderer())
    import re

    match = re.search(r'<h2[^>]*id="([^"]*)"', html)
    assert match, html
    assert "<" not in match.group(1) and match.group(1) == "where-the-reference-comes-from"
    # ...and nothing of the attribute leaked into the words the reader sees.
    visible = re.sub(r"<[^>]+>", "", html.split("</h2>")[0])
    assert visible.strip() == "Where the reference D comes from"


def test_a_comment_line_is_not_shown():
    page = (
        "% checked in December\n\nOne.\n\n% a note\n% of two lines\nTwo.\n\n```\n%run a.py\n```\n"
    )
    shown = render_body(page)
    assert "checked" not in shown and "note" not in shown and "of two lines" not in shown
    assert "One." in shown and "Two." in shown and "%run a.py" in shown
    # a percent sign that only the line break put there is text
    assert "% of the bursts" in render_body("It keeps 95\n% of the bursts.")


def test_no_sentence_is_lost_as_a_comment():
    """A line of a paragraph that starts with ``%`` is missing on the web page: MyST reads a comment."""
    from chisurf.plugins.core.help.api.toc import docs_root, repository_root

    lost = []
    for root in (docs_root(), repository_root() / "chisurf" / "plugins"):
        for page in root.rglob("*.md"):
            if "_build" in page.parts:
                continue
            fence, before = "", ""
            for number, line in enumerate(page.read_text(encoding="utf-8").splitlines(), 1):
                mark = line.strip()[:3]
                if mark in ("```", "~~~"):
                    fence = "" if mark == fence else fence or mark
                elif not fence and line.startswith("%") and before.strip():
                    if not before.startswith("%"):
                        lost.append(f"{page.relative_to(repository_root())}:{number}")
                before = line
    assert not lost, lost


def test_no_page_writes_a_reference_by_hand():
    """A citation is a key, or the same paper gets said two different ways.

    A bullet whose whole content is a DOI link is a reference written out in
    place; it belongs in the bibliography with a key, so that the wording, the
    link and the entry on the Literature page cannot drift apart.
    """
    import re

    from chisurf.plugins.core.help.api.toc import docs_root, repository_root

    patterns = [
        # A bullet whose whole content is a DOI link.
        re.compile(r"^\s*[-*]\s.*\[10\.\d{4,9}/[^\]]+\]\(https?://[^)]*doi\.org[^)]*\)\s*$", re.M),
        # A bullet that writes the reference out: "Author, A. (1999). Title. ..."
        re.compile(r"^\s*[-*]\s.{0,120}\((?:19|20)\d{2}\)\.\s", re.M),
        # ...or ends in a bare DOI, which is the same duplication upside down.
        re.compile(r"^\s*[-*]\s(?:.|\n(?!\s*$))*?doi:\s*10\.\d{4,9}/", re.M | re.I),
    ]
    offenders = []
    roots = [docs_root(), repository_root() / "chisurf" / "plugins"]
    for root in roots:
        for page in root.rglob("*.md"):
            if "_build" in page.parts or page.parent.name == "references":
                continue
            text = page.read_text(encoding="utf-8")
            if any(pattern.search(text) for pattern in patterns):
                offenders.append(str(page.relative_to(repository_root())))
    assert not offenders, offenders


def test_a_reference_bullet_says_why_it_is_there():
    """A list of bare citations tells the reader nothing they can act on.

    "Geyer (1992)" as a whole bullet leaves a reader who has not read it no way
    to decide whether it is worth finding. One clause of *why* is the difference
    between a bibliography and a reading list.
    """
    from chisurf.plugins.core.help.api.toc import docs_root

    bare = re.compile(r"^\s*[-*]\s+\{cite\}`[^`]+`\s*$", re.M)
    offenders = []
    for page in sorted(docs_root().rglob("*.md")):
        if "_build" in page.parts or page.parent.name == "references":
            continue
        if bare.search(page.read_text(encoding="utf-8")):
            offenders.append(page.name)
    assert not offenders, offenders


def test_every_recorded_doi_looks_like_one():
    """A malformed identifier resolves to nothing and is silently a dead link."""
    import re

    from chisurf.plugins.core.help.api import bibliography as bib

    wrong = [
        (key, entry.doi)
        for key, entry in bib.bibliography().items()
        if entry.doi and not re.fullmatch(r"10\.\d{4,9}/\S+", entry.doi)
    ]
    assert not wrong, wrong
    # Supplementary-material identifiers point at the SI, not at the paper.
    supplementary = [
        (key, entry.doi)
        for key, entry in bib.bibliography().items()
        if re.search(r"\.s\d+$", entry.doi or "")
    ]
    assert not supplementary, supplementary


def test_the_help_modal_renders_like_the_browser():
    """A plugin's `?` shows the same dialect the browser does.

    The modal used Qt's own Markdown, which knows nothing of MyST: a plugin's
    help page showed `:::{note}`, `{cite}` and raw LaTeX as literal text —
    exactly the defects fixed in the browser, in the window most readers open.
    """
    from chisurf.plugins.core.help.api.bibliography import expand_citations
    from chisurf.plugins.core.help.api.render import render_document
    from chisurf.plugins.core.help.api.toc import repository_root
    from chisurf.plugins.core.help.api.xref import expand_roles

    page = repository_root() / "chisurf/plugins/calculator/fcs_saturation_calc/gui/help.md"
    if not page.is_file():
        pytest.skip("plugin not present in this checkout")
    shown = expand_citations(expand_roles(page.read_text(encoding="utf-8"), page.parent))
    html = render_document(shown, page, theme=theme_api.from_tokens())
    assert html is not None
    for marker in ("{cite}", ":::{", "```{"):
        assert marker not in html, marker
    assert "doi.org" in html, "citations must resolve to links"


def test_the_theme_follows_the_emtk_palette_tokens():
    """``from_tokens`` reads emtk's palette at call time: no toolkit, re-theming is followed."""
    from emtk import style

    assert theme_api.from_tokens().dark  # emtk's default palette is dark
    previous = style.use_palette({"WINDOW_BG": (250, 250, 250, 255), "TEXT": (20, 20, 20)})
    try:
        light = theme_api.from_tokens()
        assert not light.dark and light.background == "#fafafa" and light.text == "#141414"
    finally:
        style.use_palette(previous)
    assert theme_api.from_colours(None) is theme_api.LIGHT
    assert theme_api.from_colours("#202020", "#eeeeee").text == "#eeeeee"
