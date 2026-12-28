"""The public logs of CI show where a private package failed, not its code (``test/private_sources.py``)."""

import importlib.util
import json
import os
import pathlib
import subprocess
import sys
import textwrap

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent

#: Every line of code of the package carries a mark, so one that is shown is found.
PACKAGE = """
import logging, warnings  # SECRET
def outer(value):  # SECRET
    before = value + 1  # SECRET
    return inner(before)  # SECRET
def inner(value):  # SECRET
    if value:  # SECRET
        raise ValueError(  # SECRET
            f"the grid has {value} points")  # SECRET
def chained():  # SECRET
    try:  # SECRET
        outer(1)  # SECRET
    except ValueError as exc:  # SECRET
        raise RuntimeError("no map was drawn") from exc  # SECRET
def logged():  # SECRET
    try:  # SECRET
        outer(2)  # SECRET
    except ValueError:  # SECRET
        logging.getLogger("grid").exception("could not draw")  # SECRET
def warned():  # SECRET
    warnings.warn("an old file")  # SECRET
"""
TESTS = """
import logging, subprocess, sys
import secretpkg

def test_plain():
    values = [1, 2]
    secretpkg.outer(values[0])

def test_chained():
    secretpkg.chained()

def test_logged():
    secretpkg.logged()
    assert not "open", "the public line stays"

def test_another_program():
    done = subprocess.run([sys.executable, "-c", "import secretpkg; secretpkg.outer(3)"], capture_output=True, text=True)
    print(done.stderr)
    assert done.returncode == 0, done.stderr

def test_shader():
    raise RuntimeError("Shader 'fog' parsing error: unknown name\\n  \\u250c\\u2500 wgsl:3:5\\n  \\u2502\\n3 \\u2502 let x = SEC" + "RET;\\n")

def test_warned():
    secretpkg.warned()
"""


@pytest.fixture
def printed(tmp_path):
    """What pytest prints and writes about :data:`TESTS`, with and without the protection."""
    package = tmp_path / "lib" / "secretpkg"
    package.mkdir(parents=True)
    (package / "__init__.py").write_text(PACKAGE, encoding="utf-8")
    (package / "broken.py").write_text("raise OSError('no card')  # SECRET\n", encoding="utf-8")
    tests = tmp_path / "tests"
    tests.mkdir()
    (tests / "test_all.py").write_text(TESTS, encoding="utf-8")
    (tests / "test_import.py").write_text("import secretpkg.broken\n", encoding="utf-8")
    (tests / "conftest.py").write_text(
        (ROOT / "test" / "private_sources.py").read_text(encoding="utf-8"), encoding="utf-8"
    )

    def run(private: str, style: str) -> str:
        env = {
            **os.environ,
            "CHISURF_PRIVATE_SOURCES": private,
            "PYTHONPATH": str(tmp_path / "lib"),
            "PYTHONUTF8": "1",
        }
        done = subprocess.run(
            [sys.executable, "-m", "pytest", "-p", "no:cacheprovider", f"--tb={style}"]
            + ["--continue-on-collection-errors", "--junitxml=all.xml", "."],
            cwd=tests,
            env=env,
            capture_output=True,
            encoding="utf-8",
            errors="replace",
        )
        return done.stdout + done.stderr + (tests / "all.xml").read_text(encoding="utf-8")

    return run


@pytest.mark.parametrize("style", ["auto", "long", "short", "native"])
def test_messages_and_places_stay_and_the_code_does_not(printed, style):
    said = printed("secretpkg", style)
    assert "SECRET" not in said, "\n".join(ln for ln in said.splitlines() if "SECRET" in ln)
    for wanted in (
        "the grid has 2 points",
        "no map was drawn",
        "could not draw",
        "the grid has 4 points",
        "unknown name",
        "an old file",
        "no card",
        "the public line stays",
        "secretpkg.outer(values[0])",  # the code of the test itself is public
        "__init__.py",
    ):
        assert wanted in said, wanted


def test_nothing_is_hidden_unless_it_is_asked_for(printed):
    assert "raise ValueError(  # SECRET" in printed("", "auto")


def test_the_output_of_a_group_is_filtered_too():
    """A stack that is printed when a test takes too long never becomes a report."""
    sys.path.insert(0, str(ROOT / "test"))
    try:
        import private_sources
    finally:
        sys.path.remove(str(ROOT / "test"))
    shown = private_sources.without_source(
        textwrap.dedent(f"""\
        ~~~ Stack of render (123) ~~~
          File "{os.__file__}", line 1, in run
            public()
        """)
    )
    assert "public()" in shown


def test_a_web_page_shows_where_it_failed_and_not_the_code(monkeypatch):
    """The packages of a page are files in the browser, and it quotes the shader it refuses."""
    monkeypatch.setenv("CHISURF_PRIVATE_SOURCES", "chimol")
    spec = importlib.util.spec_from_file_location("filter", ROOT / "test" / "private_sources.py")
    private_sources = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(private_sources)
    shown = private_sources.without_source(
        textwrap.dedent("""\
        E   pageerror: Traceback (most recent call last):
        E     File "/emtk_app/emtk/web/page.py", line 286, in draw
        E       public()
        E     File "/emtk_app/chimol/viewport/canvas.py", line 816, in frame
        E       SECRET()
        E       ~~~~~~^^
        E   RuntimeError: no buffer
        E   GPUValidationError: :12:9 error: unresolved value 'x'
        E       let SECRET = x;
        E                    ^
        E   the message goes on
        """)
    )
    assert "SECRET" not in shown
    for wanted in ("public()", "canvas.py", "no buffer", "unresolved value", "goes on"):
        assert wanted in shown, wanted


@pytest.mark.parametrize("name", ["test-coverage.yml", "test-shards.yml"])
def test_the_public_workflows_ask_for_it(name):
    text = (ROOT / ".github" / "workflows" / name).read_text(encoding="utf-8")
    assert "  CHISURF_PRIVATE_SOURCES: chimol\n" in text.split("\njobs:")[0]


def test_a_folder_of_logs_is_cleaned_before_it_is_published(tmp_path):
    """The windows of the click test write their tracebacks into files, which CI attaches."""
    package = tmp_path / "secretpkg"
    package.mkdir()
    (package / "__init__.py").write_text("")
    logs = tmp_path / "renders" / "deep"
    logs.mkdir(parents=True)
    trace = (
        "Traceback (most recent call last):\n"
        f'  File "{pathlib.Path(os.__file__).as_posix()}", line 1, in run\n    public()\n'
        f'  File "{(package / "view.py").as_posix()}", line 3, in draw\n'
        "    SECRET(\n    ~~~~~~^\n"
        "IndexError: list index out of range\n"
    )
    (logs / "tool.log").write_text(trace, encoding="utf-8")
    (logs / "tool.json").write_text(json.dumps({"tool": ["clicked", {"error": trace}]}))
    (logs / "cut.json").write_text(json.dumps({"error": trace})[:-1])
    (logs / "tool.png").write_bytes(b"\x89PNG\xff\x00")
    env = {**os.environ, "CHISURF_PRIVATE_SOURCES": "secretpkg", "PYTHONPATH": str(tmp_path)}
    command = [sys.executable, str(ROOT / "test" / "private_sources.py"), str(tmp_path / "renders")]
    done = subprocess.run(command, env=env, capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    assert done.stdout.count("taken out") == 3
    for name in ("tool.log", "tool.json", "cut.json"):
        said = (logs / name).read_text(encoding="utf-8")
        assert "SECRET" not in said, name
        for wanted in ("view.py", "line 3, in draw", "list index out of range"):
            assert wanted in said, (name, wanted)
        if name != "cut.json":  # a text with its line ends written as \\n loses all code
            assert "public()" in said, name
    assert json.loads((logs / "tool.json").read_text())["tool"][0] == "clicked"
    assert (logs / "tool.png").read_bytes() == b"\x89PNG\xff\x00"
    env["CHISURF_PRIVATE_SOURCES"] = "not_installed_here"  # nothing would be recognised: no upload
    done = subprocess.run(command, env=env, capture_output=True, text=True)
    assert done.returncode != 0 and "not_installed_here" in done.stderr


def test_ci_attaches_the_logs_only_when_they_are_clean():
    text = (ROOT / ".github" / "workflows" / "test-coverage.yml").read_text(encoding="utf-8")
    assert "python test/private_sources.py renders/e2e" in text
    upload = text.split("Upload plugin screenshots and measurements")[1].split("uses:")[0]
    assert "steps.clean.outcome == 'success'" in upload
