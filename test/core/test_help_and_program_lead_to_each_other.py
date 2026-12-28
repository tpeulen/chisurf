"""Help and program lead to each other, and no link of either is dead.

* From the program: every model, file type, plot and panel of the main window has pages in
  ``help_topics.yaml``; every tool has a help page that leads to the documentation, and a guided tour.
* From the documentation: a program link (``chisurf:...``) in a help page, a tour or a page of the
  documentation names something the program has; every theory page and every guide leads to a tool.
* Every page and label a link names exists. The labels are read from the pages, so a renamed section
  fails here and nowhere needs a list.
"""

from __future__ import annotations

import functools
import importlib
import json
import re
from pathlib import Path

import pytest

from chisurf.core.support import help_topics, program_links
from chisurf.core.support.help_topics import Page
from chisurf.core.support.tool_search import find_tools
from chisurf.plugins.core.help.api.markdown import slugify_heading

REPO = Path(__file__).resolve().parents[2]
DOCS = REPO / "docs"
PLUGINS = REPO / "chisurf" / "plugins"

#: Pages about no single part of the program: principles, overviews, and pages for developers.
GENERAL_PAGES = {
    "concepts/index": "overview",
    "concepts/biofilm_growth": "a method without a tool of its own",
    "concepts/deconvolution": "a method without a tool of its own",
    "concepts/frap": "a method without a tool of its own",
    "concepts/super_resolution": "a method without a tool of its own",
    "guides/index": "overview",
}


def _files(*patterns: str) -> list[Path]:
    found = [path for pattern in patterns for path in PLUGINS.rglob(pattern)]
    return sorted(
        p for p in found if "cookiecutter" not in str(p) and "node_modules" not in p.parts
    )


HELP = _files("help*.md", "*_help.md")
GUIDES = _files("guide*.json", "*_guide.json")
TOOLS = sorted(program_links.tools())


def _without_code(text: str) -> str:
    """The text of a page without its code blocks; a directive (```` ```{note} ````) is text."""
    kept, fence, code = [], "", False
    for line in text.splitlines():
        mark = re.match(r"\s*(`{3,}|~{3,})(.*)$", line)
        if not fence and mark:
            fence, code = mark[1], not mark[2].startswith("{")
        elif fence and mark and mark[1].startswith(fence) and not mark[2].strip():
            fence, code = "", False
        elif not code:
            kept.append(line)
    return "\n".join(kept)


@functools.cache
def _labels(path: Path) -> frozenset[str]:
    """The ``(label)=`` lines of a page."""
    if not path.is_file():
        return frozenset()
    prose = _without_code(path.read_text(encoding="utf-8"))
    return frozenset(re.findall(r"^\(([A-Za-z0-9_.:-]+)\)=", prose, re.M))


@functools.cache
def _targets(path: Path) -> frozenset[str]:
    """What ``#...`` may name on a page: its labels, its headings and the names of its figures."""
    text = path.read_text(encoding="utf-8")
    prose = _without_code(text)
    found = set(_labels(path))
    found |= {slugify_heading(h) for h in re.findall(r"^#{1,6}\s+(.+?)\s*$", prose, re.M)}
    found |= set(re.findall(r"^[ \t]*:name:[ \t]*(\S+)", text, re.M))
    found |= set(re.findall(r"<a (?:id|name)=\"([^\"]+)\"", text))
    return frozenset(found)


def _dead(page: Page) -> str:
    """Why *page* cannot be opened (``""`` when it can)."""
    for ending in (".md", ".rst"):
        path = DOCS / f"{page.path}{ending}"
        if path.is_file():
            if page.label and ending == ".md" and page.label not in _targets(path):
                return f"{page.path} has no section {page.label!r}"
            return ""
    return f"no page {page.path}"


def _links(path: Path) -> list[str]:
    """Every link of a help page or a guided tour."""
    text = path.read_text(encoding="utf-8")
    if path.suffix == ".md":
        return help_topics.links_of(text)
    found: list[str] = []

    def walk(item: object) -> None:
        if isinstance(item, dict):
            found.extend(str(item[key]) for key in ("doc", "url") if isinstance(item.get(key), str))
            for value in item.values():
                walk(value)
        elif isinstance(item, list):
            for value in item:
                walk(value)

    walk(json.loads(text))
    return found


def _leaves(item: object) -> list[str]:
    if isinstance(item, dict):
        return [text for value in item.values() for text in _leaves(value)]
    if isinstance(item, list):
        return [text for value in item for text in _leaves(value)]
    return [str(item)]


# -- the form of a help page ---------------------------------------------------------------------- #
#: Tools whose help keeps the name of the window instead of the entry of the menu.
OTHER_TITLES = {
    "acq": "Record",
    "python_terminal": "Python Terminal",
    "terminal": "Python Terminal",
}


@pytest.mark.parametrize("tool", TOOLS)
def test_every_help_page_has_the_same_form(tool):
    """Title as in the menu, the purpose first, then the steps, the results and where to read more."""
    path = program_links.help_file(tool)
    text = re.sub(r"^```.*?^```", "", path.read_text(encoding="utf-8"), flags=re.M | re.S)
    titles = re.findall(r"^# (.+)$", text, re.M)
    assert len(titles) == 1, "one title"
    menu = program_links.tools()[tool]
    name = str(menu.get("display_name") or menu.get("name"))
    assert titles[0] == OTHER_TITLES.get(tool) or name.endswith(titles[0]), (titles[0], name)
    purpose = text.split("\n\n")[1]
    assert len(purpose) > 40 and not purpose.startswith(("#", "-", "|")), "the purpose comes first"
    parts = re.findall(r"^## (.+)$", text, re.M)
    assert "Steps" in parts
    assert {"Results", "Problems"} & set(parts)
    assert parts[-1] == "Learn more", "the last part leads to the documentation"


# -- from the program to the documentation ------------------------------------------------------- #
def _register() -> dict:
    from chisurf.core.experiments import packaged_experiment_config

    return packaged_experiment_config()


def test_every_model_of_the_register_has_pages_and_no_page_is_for_a_model_that_is_gone():
    assert set(help_topics.table()["models"]) == set(program_links.model_table())


def test_every_file_type_of_the_read_data_panel_has_pages():
    register = _register()
    names = register["experiment_types"]
    expected = {}
    for section, config in register.items():
        if section == "experiment_types":
            continue
        shown = (names.get(section) or {}).get("name") or config.get("name")
        expected[shown] = {
            str(r["reader_params"].get("name") or str(r["reader_class"]).rpartition(".")[2])
            for r in config.get("readers") or ()
        }
    assert {k: set(v) for k, v in help_topics.table()["readers"].items()} == expected


def test_every_plot_of_a_fit_window_has_pages():
    from chisurf.emtk.fit_pages.plots import PLOT_CLASSES

    assert set(help_topics.table()["fit_pages"]) == set(PLOT_CLASSES)


def test_every_panel_of_the_main_window_has_pages():
    assert set(help_topics.table()["panels"]) == set(program_links.MAIN_PANELS)


def test_every_page_of_the_table_exists():
    table = {key: value for key, value in help_topics.table().items() if key != "messages"}
    texts = _leaves(table) + [page for m in help_topics.table()["messages"] for page in m["pages"]]
    dead = {text: _dead(Page.of(text)) for text in texts}
    assert not {text: why for text, why in dead.items() if why}


def test_every_message_with_a_page_is_one_the_program_gives():
    sources = "\n".join(
        path.read_text(encoding="utf-8")
        for folder in ("emtk", "core", "server")
        for path in (REPO / "chisurf" / folder).rglob("*.py")
    )
    # A long message is written over several lines of the source.
    joined = re.sub(r"\"\s*\n\s*f?\"", "", sources)
    missing = [m["says"] for m in help_topics.table()["messages"] if m["says"] not in joined]
    assert not missing


@pytest.mark.parametrize("tool", TOOLS)
def test_every_tool_has_a_help_page_that_leads_to_the_documentation(tool):
    path = program_links.help_file(tool)
    assert path is not None, f"{tool} has no help.md"
    pages = [page for page in help_topics.tool_pages(tool) if page.role in ("theory", "guide")]
    assert pages, f"{path.relative_to(REPO)} links to no theory page and no guide"
    assert program_links.guide_file(tool) is not None, f"{tool} has no guided tour"


@pytest.mark.parametrize("path", HELP + GUIDES, ids=lambda p: str(p.relative_to(PLUGINS)))
def test_every_link_of_the_help_leads_somewhere(path):
    dead = {}
    for target in _links(path):
        if program_links.is_program_link(target):
            why = program_links.problem(program_links.parse(target))
        elif target.startswith("#"):
            why = "" if target[1:] in _targets(path) else "no such section on this page"
        else:
            page = help_topics.page_of_link(target)
            outside = target.startswith(("http://", "https://", "mailto:"))
            why = "" if outside else "not in docs/"
            why = _dead(page) if page is not None else why
            if not why and page is not None and page.label in _labels(DOCS / f"{page.path}.md"):
                why = "name the heading: the web page resolves no label in the link to a file"
        if why:
            dead[target] = why
    assert not dead


@pytest.mark.parametrize("path", HELP + GUIDES, ids=lambda p: str(p.relative_to(PLUGINS)))
def test_no_help_page_or_tour_is_left_over(path):
    """A file nothing opens is out of date before anyone notices."""
    known = {program_links.help_file(tool) for tool in TOOLS}
    known |= {program_links.guide_file(tool) for tool in TOOLS}
    if path in known:
        return
    plugin = next(p for p in path.parents if (p / "manifest.json").is_file())
    code = "\n".join(p.read_text(encoding="utf-8") for p in plugin.rglob("*.py"))
    # A name made of parts (f"{name}_help.md") counts by its fixed part.
    stem = path.name if path.name not in ("help.md", "guide.json") else path.parent.name
    assert stem in code or f'_{path.name.rpartition("_")[2]}"' in code


def test_the_tour_of_every_window_is_walked():
    """A tool of several windows has a tour for each; the walk (test/e2e) must know them all."""
    from test.e2e.tour_sweep import PARTS, WORKFLOW_STEPS

    walked = [name.split(".")[0] for name in (*PARTS, *WORKFLOW_STEPS)]
    first = {program_links.guide_file(tool) for tool in TOOLS}
    others: dict[str, list[str]] = {}
    for path in GUIDES:
        if path in first or path.name.endswith(".view.json"):
            continue
        plugin = next(p for p in path.parents if (p / "manifest.json").is_file())
        tool = json.loads((plugin / "manifest.json").read_text(encoding="utf-8"))["id"]
        others.setdefault(tool, []).append(path.name)
    missing = {tool: names for tool, names in others.items() if walked.count(tool) < len(names)}
    assert not missing, "name the window in PARTS of test/e2e/tour_sweep.py"


def test_the_walk_does_not_take_a_greyed_control_for_a_used_one():
    """The guide lets the reader pass a greyed control; a tour that needs this cannot be finished."""
    from chisurf.emtk.help_guide import EmTkGuidedTour
    from test.e2e.tour_sweep import hold_at_greyed_controls

    steps = [{"title": "Run", "text": "Press it.", "target": {"name": "run"}, "await": True}]
    reader = EmTkGuidedTour(steps, wait_for_controls=True)
    walked = hold_at_greyed_controls(EmTkGuidedTour(steps, wait_for_controls=True))
    for tour in (reader, walked):
        tour.start()
        tour._refused = True  # what a press on the greyed control sets
    assert not reader.awaiting and walked.awaiting
    walked.notify_used("run")
    assert not walked.awaiting


# -- from the documentation into the program ------------------------------------------------------ #
def _documentation() -> list[Path]:
    return sorted(
        path
        for path in DOCS.rglob("*.md")
        if not {"_build", "_old_manual", "development"} & set(path.relative_to(DOCS).parts)
    )


def test_every_program_link_of_the_documentation_names_something_the_program_has():
    dead = {}
    for path in _documentation():
        for target in help_topics.links_of(path.read_text(encoding="utf-8")):
            if program_links.is_program_link(target):
                why = program_links.problem(program_links.parse(target))
                if why:
                    dead[f"{path.relative_to(DOCS)}: {target}"] = why
    assert not dead


def test_every_theory_page_and_every_guide_leads_into_the_program():
    lost = []
    for folder in ("concepts", "guides"):
        for path in sorted((DOCS / folder).glob("*.md")):
            page = f"{folder}/{path.stem}"
            if page not in GENERAL_PAGES and not help_topics.ways_in(page):
                lost.append(page)
    assert not lost, "name these pages in the help of the tool they are about"


def test_a_page_leads_to_the_tools_that_name_it():
    assert "burst_variance" in help_topics.tools_of_page("concepts/burst_variance")
    links = [str(link) for link in help_topics.ways_in("reference/plugins/fret_line")]
    assert links == [
        "chisurf:tool/fret_line",
        "chisurf:example/fret_line",
        "chisurf:guide/fret_line",
    ]


def test_the_reference_page_of_a_tool_holds_its_help_and_says_where_the_tool_is(monkeypatch):
    from build_tools.docs import generate_plugin_docs as docs

    path = program_links.help_file("fret_line")
    folder = next(p for p in path.parents if (p / "manifest.json").is_file())
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    page = docs._plugin_page(manifest, folder, {})
    purpose = path.read_text(encoding="utf-8").split("\n\n")[1]
    head = page.partition("## Identity")[0]
    assert purpose in head and "## Steps" in head and "](docs/" not in page
    assert "(chisurf:tool/fret_line) · [load the example](chisurf:example/fret_line)" in head
    assert len(re.findall(r"^# ", page, re.M)) == 1


def test_a_web_page_never_links_to_itself_for_a_control_of_its_own_tool():
    from docs._ext import program_links as web

    text = "[Load example](chisurf:example/fret_line), then [ndX](chisurf:tool/ndxplorer#map)"
    shown = web.rewrite(text, docname="reference/plugins/fret_line")
    assert shown.startswith("**Load example**, then [ndX](/reference/plugins/ndxplorer.md ")


# -- the grammar of a program link ----------------------------------------------------------------- #
@pytest.mark.parametrize(
    "url",
    [
        "chisurf:tool/fret_line",
        "chisurf:example/fret_line",
        "chisurf:guide/fret_line",
        "chisurf:settings/plots",
        "chisurf:panel/read_data",
        "chisurf:panel/read_data#browse",
        "chisurf:model/GeneralFCSModel",
    ],
)
def test_a_link_the_program_follows(url):
    link = program_links.parse(url)
    assert link is not None and str(link) == url
    assert program_links.problem(link) == ""
    said = program_links.describe(link)
    assert said.startswith("In ChiSurf: ") and said.endswith(".") and "{" not in said


@pytest.mark.parametrize(
    "url",
    [
        "chisurf:",
        "chisurf:tool/",
        "chisurf:exec/os.system",
        "chisurf:tool/../../../etc/passwd",
        "chisurf:tool/fret_line#a#b",
        "chisurf:tool/fret_line#x\nimport os",
        "chisurf:tool/fret_line?run=1",
        "chisurf:example/fret_line#anything",
        "chisurf://tool/fret_line",
        "javascript:alert(1)",
        "",
        None,
    ],
)
def test_a_link_that_is_not_well_formed_is_refused(url):
    link = program_links.parse(url)
    assert link is None or program_links.problem(link)
    assert program_links.problem(None)


def test_the_path_to_a_step_goes_through_the_tool_it_belongs_to():
    assert program_links.tool_path("burst_h2mm")[-2:] == ["Burst Analysis", "H2MM"]
    assert program_links.tool_path("updater")[-2:] == ["Settings", "Updates & Packages"]


@pytest.mark.parametrize(
    "tool, host",
    sorted(
        (tool, str(data["opened_from"]))
        for tool, data in program_links.tools().items()
        if data.get("opened_from")
    ),
)
def test_the_tool_named_as_host_offers_the_step(tool, host):
    folder = program_links.tools()[tool]["_folder"].relative_to(PLUGINS).as_posix()
    module = program_links.tools()[host]["entrypoints"]["emtk"].partition(":")[0]
    package = PLUGINS.joinpath(*module.split(".")[2:-1])
    code = "\n".join(p.read_text(encoding="utf-8") for p in package.rglob("*.py"))
    names = (f'"{folder}"', f'"{tool}"', f".{folder.replace('/', '.')}.")
    assert any(name in code for name in names), f"{host} does not open {tool}"
    importlib.import_module(module)


# -- finding a tool by the words a user would type ------------------------------------------------- #
@pytest.mark.parametrize(
    "words, tool",
    [
        ("anisotropy", "tr_anisotropy"),
        ("polarization", "tr_anisotropy"),
        ("g factor", "vv_vh_g_factor"),
        ("G-factor", "vv_vh_g_factor"),
        ("E-S plot", "accurate_fret"),
        ("es histogram", "alex_suite"),
        ("crosstalk", "accurate_fret"),
        ("gamma", "accurate_fret"),
        ("find bursts", "burst_selection"),
        ("burst search", "burst_selection"),
        ("smfret", "burst_analysis"),
        ("bva", "burst_variance"),
        ("dynamics", "burst_h2mm"),
        ("hidden markov", "hmm"),
        ("dwell time", "burst_h2mm"),
        ("autocorrelation", "fcs_correlator"),
        ("correlate", "fcs_correlator"),
        ("diffusion coefficient", "fcs_calculator"),
        ("confocal volume", "fcs_calculator"),
        ("triplet", "fcs_saturation"),
        ("flcs", "fcs_filter_calculator"),
        ("flim", "img_pixel_phasor"),
        ("lifetime image", "img_pixel_mle"),
        ("phasor", "phasor_calculator"),
        ("colocalisation", "img_coloc"),
        ("co-localisation", "img_coloc"),
        ("single particle tracking", "img_tracking"),
        ("rics", "rics_precision"),
        ("resolution", "img_frc"),
        ("irf", "irf_estimator"),
        ("instrument response", "irf_estimator"),
        ("lifetime distribution", "maxent_decay"),
        ("simulate decay", "synthetic_decay"),
        ("ptu to decay", "microtime_histogram"),
        ("convert ptu", "tttr_splitter"),
        ("photon-hdf5", "tttr_splitter"),
        ("count rate", "tttr_count_rate_analysis"),
        ("time trace", "intensity_trace"),
        ("förster radius", "spectra_downloader"),
        ("kappa squared", "kappa2_dist"),
        ("PET", "quenching_estimator"),
        ("pdb", "chimol"),
        ("dock", "fret_docking"),
        ("jupyter", "code_editor"),
        ("theme", "style_manager"),
        ("dark", "style_manager"),
        ("update", "updater"),
        ("doi", "zenodo_deposit"),
        ("login", "switch_user"),
        ("ask", "agent"),
        ("photon counting histogram", "pch"),
        ("photon distribution analysis", "pda_histogram"),
        ("nonlinearity", "tttr_lut_tools"),
        ("recurrence", "burst_fusion"),
        ("oligomerisation", "img_pixel_nb"),
    ],
)
def test_the_words_of_a_user_find_the_tool(words, tool):
    found = find_tools(program_links.tools().values(), words)
    assert tool in found[:5], f"{words!r} finds {found[:8]}"


def test_a_tool_is_found_by_its_name_first():
    known = program_links.tools()
    for tool, data in known.items():
        name = str(data["display_name"]).rpartition(":")[2]
        assert tool in find_tools(known.values(), name)[:2], name


def test_words_that_fit_nothing_find_nothing():
    assert find_tools(program_links.tools().values(), "xyzzy") == []
    assert find_tools(program_links.tools().values(), "  ") == []
