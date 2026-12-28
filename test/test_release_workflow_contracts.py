"""Release checks gate packaging and keep plugin render evidence inspectable."""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

WORKFLOWS = Path(__file__).resolve().parents[1] / ".github" / "workflows"
PRIVATE_MODULE_WORKFLOWS = (
    "test-coverage.yml",
    "test-shards.yml",
    "pixi-ci.yml",
    "pixi-act-test.yml",
)


def _workflow(name):
    """Read workflow YAML without treating GitHub's ``on`` key as a boolean."""
    return yaml.load((WORKFLOWS / name).read_text(encoding="utf-8"), Loader=yaml.BaseLoader)


def _checkout(steps, module):
    """Find the source checkout that supplies one module's sibling symlink."""
    return next(
        step
        for step in steps
        if "git clone" in step.get("run", "") and f'"$GITHUB_WORKSPACE/../{module}"' in step["run"]
    )


def test_release_readiness_checks_run_on_pushes_and_pull_requests():
    """The programme branch and review events must reach the test workflow."""
    events = _workflow("test-coverage.yml")["on"]
    assert {"dev", "development", "main"} <= set(events["push"]["branches"])
    assert "pull_request" in events
    assert "workflow_dispatch" in events


def test_every_test_runs_on_every_system_unless_linux_alone_was_asked_for():
    """Pushes, tags and pull requests run three systems; a start by hand may ask for Linux."""
    workflow = _workflow("test-coverage.yml")
    assert workflow["on"]["push"]["tags"] == ["v*"]
    systems = workflow["on"]["workflow_dispatch"]["inputs"]["systems"]
    assert systems["options"] == ["linux", "all"] and systems["default"] == "linux"
    jobs = workflow["jobs"]
    assert "if" not in jobs["linux"]
    for name in ("macos", "windows"):
        wanted = "github.event_name != 'workflow_dispatch' || inputs.systems == 'all'"
        assert jobs[name]["if"] == wanted
    for name in ("linux", "macos", "windows"):
        given = jobs[name]["with"]
        assert yaml.safe_load(given["list"]) == list(range(1, int(given["shards"]) + 1))
    assert int(jobs["macos"]["with"]["parallel"]) == 2
    assert set(jobs["tests-summary"]["needs"]) == {"linux", "macos", "windows"}
    expected = jobs["tests-summary"]["steps"][-1]["run"]
    for name, start in (("linux", "expect="), ("macos", "expect + "), ("windows", "expect + ")):
        assert f"{start}{jobs[name]['with']['shards']}" in expected


def test_e2e_renders_are_uploaded_even_when_a_plugin_fails():
    """A failed plugin still leaves screenshots and timing evidence in CI."""
    job = _workflow("test-coverage.yml")["jobs"]["e2e"]
    assert job["runs-on"] == "ubuntu-22.04"
    assert int(job["timeout-minutes"]) == 90
    assert not job.get("needs")
    steps = job["steps"]
    assert any(
        step.get("run") == "xvfb-run -a pixi run --environment test test-e2e" for step in steps
    )
    artifact = next(
        step
        for step in steps
        if step.get("uses", "").startswith("actions/upload-artifact@")
        and step["with"].get("name") == "e2e-renders"
    )
    # The artifact is public: it goes up only after private code was taken out of its logs.
    clean = next(step for step in steps if step.get("id") == "clean")
    assert clean["if"] == "always()" and clean["run"].endswith("private_sources.py renders/e2e")
    assert steps.index(clean) < steps.index(artifact)
    assert artifact["if"] == "always() && steps.clean.outcome == 'success'"
    assert artifact["with"]["path"] == "renders/e2e"


def test_e2e_uses_the_same_module_sources_as_unit_tests():
    """Plugin tests must exercise the same source builds as ordinary tests."""
    shards, calling = _workflow("test-shards.yml"), _workflow("test-coverage.yml")
    regular, e2e = shards["jobs"]["tests"]["steps"], calling["jobs"]["e2e"]["steps"]
    # the called workflow does not see the caller's env: the two lists must agree
    assert shards["env"] == calling["env"]
    for module in ("mmfdb", "tttrlib", "chimol"):  # QuEst is a plugin now, no sibling checkout
        assert _checkout(e2e, module)["run"] == _checkout(regular, module)["run"]
    assert any("xvfb" in step.get("run", "") and "libgl1-mesa-dev" in step["run"] for step in e2e)


@pytest.mark.skipif(
    sys.platform == "win32", reason="runs a step's bash script; `bash` on Windows starts WSL"
)
@pytest.mark.parametrize("name", PRIVATE_MODULE_WORKFLOWS)
def test_missing_private_module_key_fails_with_an_actionable_error(name, tmp_path):
    """A missing key is a failed prerequisite, never a silently skipped module."""
    jobs = _workflow(name)["jobs"]
    checked = 0
    for job in jobs.values():
        steps = job.get("steps", [])
        agents = [
            step
            for step in steps
            if step.get("uses", "").startswith("webfactory/ssh-agent@")
            and "CHIMOL_DEPLOY_KEY" in step.get("with", {}).get("ssh-private-key", "")
        ]
        if not agents:
            continue
        checked += 1
        assert job["env"]["CHIMOL_KEY"] == "${{ secrets.CHIMOL_DEPLOY_KEY }}"
        assert agents[0]["if"] == "env.CHIMOL_KEY != ''"
        clone = _checkout(steps, "chimol")
        assert clone["if"] == "env.CHIMOL_KEY != ''"
        missing = next(step for step in steps if step.get("if") == "env.CHIMOL_KEY == ''")
        assert steps.index(missing) == steps.index(clone) + 1
        assert missing["shell"] == "bash"
        result = subprocess.run(
            ["bash", "-c", missing["run"]], cwd=tmp_path, capture_output=True, text=True
        )
        assert result.returncode == 1
        assert "::error::CHIMOL_DEPLOY_KEY" in result.stdout
        assert "no published wheel" in result.stdout
        assert "read-only deploy key" in result.stdout
    assert checked, f"{name} did not validate any private module prerequisite"


def test_every_packaging_platform_runs_smoke_checks_first():
    """The source app must start before an installer is built for any OS."""
    job = _workflow("pixi-ci.yml")["jobs"]["build"]
    steps = job["steps"]
    setup = next(
        step for step in steps if step.get("uses", "").startswith("prefix-dev/setup-pixi@")
    )
    assert {"build", "test"} <= set(setup["with"]["environments"].split())
    package = next(
        index
        for index, step in enumerate(steps)
        if "pixi run -e build build-installer" in step.get("run", "")
    )
    smoke = [
        (index, step)
        for index, step in enumerate(steps)
        if "pixi run --environment test test-smoke" in step.get("run", "")
    ]
    assert smoke
    assert all(index < package for index, step in smoke)
    conditions = {step.get("if"): step for index, step in smoke}
    assert {"runner.os == 'Linux'", "runner.os != 'Linux'"} <= set(conditions)
    assert "xvfb-run -a" in conditions["runner.os == 'Linux'"]["run"]
    # No Qt platform plugin to point at "offscreen" any more: the Qt shell left
    # with W9, and the emtk smoke run needs no env override on macOS/Windows.
    assert "QT_QPA_PLATFORM" not in conditions["runner.os != 'Linux'"].get("env", {})


def test_the_imp_bff_sdist_is_released_beside_every_installer():
    """LGPL 2.1 section 6: IMP.bff's source goes onto the same release page as the installers."""
    from build_tools import build_installer

    folder = build_installer.IMP_BFF_SDIST_DIR
    build = _workflow("pixi-ci.yml")["jobs"]["build"]["steps"]
    upload = next(
        step
        for step in build
        if step.get("uses", "").startswith("actions/upload-artifact@")
        and step["with"].get("path") == f"dist/{folder}/*.tar.gz"
    )
    # Every OS that builds an installer uploads its sdist: no runner.os filter.
    assert "if" not in upload
    assert upload["with"]["if-no-files-found"] == "error"
    assert upload["with"]["name"].startswith("imp-bff-sdist-")
    package = next(i for i, step in enumerate(build) if "build-installer" in step.get("run", ""))
    assert build.index(upload) > package

    release = _workflow("pixi-ci.yml")["jobs"]["release"]["steps"]
    download = next(
        step
        for step in release
        if step.get("uses", "").startswith("actions/download-artifact@")
        and step["with"].get("pattern") == "imp-bff-sdist-*"
    )
    assert download["with"]["merge-multiple"] == "true"
    gh = next(step for step in release if step.get("uses", "").startswith("softprops/"))
    files = gh["with"]["files"].split()
    source = f"{download['with']['path']}/*.tar.gz"
    assert source in files
    assert {
        "artifacts/linux/*.AppImage",
        "artifacts/macos/*.dmg",
        "artifacts/windows/*.exe",
    } <= set(files)
    assert gh["with"]["fail_on_unmatched_files"] == "true"


def test_installers_are_kept_only_for_a_tag_or_when_asked():
    """The installers hold private code and everyone can download an artifact: a trial builds,
    tests and starts them without keeping them, a tag keeps them for its release."""
    workflow = _workflow("pixi-ci.yml")
    asked = workflow["on"]["workflow_dispatch"]["inputs"]["upload_installers"]
    assert asked["type"] == "boolean" and asked["default"] == "false"
    build = workflow["jobs"]["build"]
    assert build["env"]["KEEP_INSTALLERS"] == (
        "${{ startsWith(github.ref, 'refs/tags/') || inputs.upload_installers == true }}"
    )

    keep = "env.KEEP_INSTALLERS == 'true' && "
    kept, always = {}, {}
    for step in build["steps"]:
        if step.get("uses", "").startswith("actions/upload-artifact@"):
            chosen = kept if step.get("if", "").startswith(keep) else always
            chosen[step["with"]["name"]] = step["with"]["path"]
    assert set(kept) == {"installer-windows", "installer-macos", "appimage-linux"}
    for name, path in always.items():
        assert all(line.endswith((".conda", ".tar.gz")) for line in path.split("\n") if line), name
    # Building, testing and starting them does not depend on keeping them.
    others = [step for step in build["steps"] if "upload-artifact" not in step.get("uses", "")]
    assert not [step for step in others if "KEEP_INSTALLERS" in str(step)]

    release = workflow["jobs"]["release"]
    assert release["if"] == "startsWith(github.ref, 'refs/tags/')"
    fetched = {
        step["with"].get("name")
        for step in release["steps"]
        if step.get("uses", "").startswith("actions/download-artifact@")
    }
    assert set(kept) <= fetched


def test_the_installer_builds_the_sdist_and_names_it_in_the_notice():
    """make_runtime builds the sdist and hands its file name to NOTICE.txt."""
    import inspect

    from build_tools import build_installer

    body = inspect.getsource(build_installer.make_runtime)
    assert "build_imp_bff_sdist(py, DIST, imp_bff_commit)" in body
    assert "imp_bff_sdist=sdist.name" in body
    notice = (build_installer.LICENCES_DIR / "NOTICE.txt").read_text(encoding="utf-8")
    assert "{imp_bff_sdist}" in notice and "same release page" in notice


def test_the_installer_checks_every_requirement_once_it_is_complete():
    """The conda package's test cannot: emtk, imp-bff and mmfdb come with the installer."""
    import inspect

    from build_tools import build_installer

    body = inspect.getsource(build_installer.make_runtime)
    check = body.index('"pip", "check"')
    assert body.index("MODULES_DIR.iterdir()") < check < body.index("--strip-only")
    recipe = (WORKFLOWS.parents[1] / "rattler-recipe" / "recipe.yaml").read_text(encoding="utf-8")
    assert "pip_check: false" in recipe


@pytest.mark.parametrize(
    ("version", "direct_url", "rev"),
    [
        ("0.15.0a2.dev248+g127e1b104", None, "127e1b104"),
        ("0.15.0a2.dev248+g127e1b104.d20261020", None, "127e1b104"),
        ("0.15.0", None, "v0.15.0"),
        ("ab5de21", None, "ab5de21"),
        (
            "0.15.0a2.dev248+g127e1b104",
            {
                "url": "https://github.com/tpeulen/IMP.bff.git",
                "vcs_info": {"vcs": "git", "commit_id": "127e1b104e659add434992d24bdfb606c8c4ce8b"},
            },
            "127e1b104e659add434992d24bdfb606c8c4ce8b",
        ),
    ],
)
def test_the_sdist_source_revision_is_the_bundled_one(version, direct_url, rev):
    from build_tools import build_installer

    assert build_installer.imp_bff_source_revision(version, direct_url) == rev


def test_an_unknown_imp_bff_version_cannot_be_released():
    from build_tools import build_installer

    with pytest.raises(ValueError):
        build_installer.imp_bff_source_revision("unknown")


def test_the_sdist_must_be_of_the_bundled_version():
    from build_tools import build_installer

    match = build_installer.imp_bff_sdist_matches
    assert match("imp_bff-0.15.0a2.dev248+g127e1b104.tar.gz", "0.15.0a2.dev248+g127e1b104")
    assert not match("imp_bff-0.15.0a2.dev249+gdeadbeef0.tar.gz", "0.15.0a2.dev248+g127e1b104")
    assert not match("imp-bff-0.15.0.zip", "0.15.0")
    assert match("bff-0.14.4.dev547+gab5de21d3.tar.gz", "ab5de21")  # before the rename
    assert not match("numpy-2.0.tar.gz", "2.0")
    # bundled as an IMP module build, which reports only its commit
    assert match("imp_bff-0.15.0a2.dev248+g127e1b104.tar.gz", "127e1b1")
    assert not match("imp_bff-0.15.0a2.dev248+g127e1b104.tar.gz", "ab5de21")


def test_the_start_check_of_every_installer_is_one_the_program_answers():
    """The variables the pipeline sets are those the program reads: a start check that nothing
    in the program closes stands until the pipeline ends it, on every system."""
    from chisurf.emtk import smoke

    source = Path(smoke.__file__).read_text(encoding="utf-8")
    steps = _workflow("pixi-ci.yml")["jobs"]["build"]["steps"]
    checks = [step["run"] for step in steps if step.get("name", "").startswith("Smoke-test ")]
    assert len(checks) == 3
    for run in checks:
        names = set(re.findall(r"CHISURF_SMOKE_[A-Z_]+", run))
        assert "CHISURF_SMOKE_TEST" in names
        assert {name for name in names if f'"{name}"' not in source} == set()
        assert smoke.LIMIT_S < 180 and "180" in run


def test_the_page_is_deposited_only_after_its_tests_with_the_sources_of_the_release():
    """The deposit came from emtk's and mmfdb's old main branches, and no browser had opened it."""
    flow = _workflow("deploy-web.yml")
    assert flow["on"]["push"]["branches"] == ["dev"]
    (job,) = flow["jobs"].values()  # one job: a step that fails ends it before the deposit
    steps = job["steps"]
    assert not any(
        "continue-on-error" in step or "always()" in step.get("if", "") for step in steps
    )
    runs = [step.get("run", "") for step in steps]

    def position(text):
        (index,) = [i for i, run in enumerate(runs) if text in run]
        return index

    order = [
        "sha256sum --check",
        "test_web_release.py",
        "chisurf.web --build-only --out site --pyodide",
        "test_web_page_in_chrome.py",
        "rsync -r --delete",
    ]
    assert [position(text) for text in order] == sorted(position(text) for text in order)
    assert 'CHISURF_WEB_SITE="$PWD/site"' in runs[position("test_web_page_in_chrome.py")]
    deposit = steps[position("rsync -r --delete")]
    assert "github.ref == 'refs/heads/dev'" in deposit["if"]
    # chimol is private: its code is in the page's archive, so no artifact and no code in the logs
    assert not any("upload-artifact" in step.get("uses", "") for step in steps)
    assert flow["env"]["CHISURF_PRIVATE_SOURCES"] == "chimol"
    # the same sources as in the tests and the installers; emtk is the commit that pixi.toml pins
    tested = _workflow("test-shards.yml")["env"]
    assert "emtk@" not in (WORKFLOWS / "deploy-web.yml").read_text(encoding="utf-8")
    sources = {step["with"].get("repository"): step["with"] for step in steps if "with" in step}
    assert sources["tpeulen/mmfdb"]["ref"] == "${{ env.MMFDB_REF }}"
    assert sources["tpeulen/chimol"]["ref"] == "${{ env.CHIMOL_REF }}"
    assert all(flow["env"][name] == tested[name] for name in ("MMFDB_REF", "CHIMOL_REF"))


def test_the_checksums_name_one_wheel_of_each_library_for_the_page():
    lines = (WORKFLOWS / "web-wheels.sha256").read_text(encoding="utf-8").splitlines()
    names = []
    for line in lines:
        digest, name = line.split("  ")
        assert re.fullmatch(r"[0-9a-f]{64}", digest) and name.endswith("_wasm32.whl")
        names.append(name.split("-")[0])
    assert names == ["imp_bff", "tttrlib"]
