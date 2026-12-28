"""The installer takes emtk and imp-bff at the commits the tests ran with."""

from __future__ import annotations

import io
import re
import sys
import zipfile
from pathlib import Path

import pytest

from build_tools import build_installer

COMMIT = "3" * 40
OTHER = "4" * 40


@pytest.mark.parametrize("name", ["emtk", "imp-bff"])
def test_the_pin_is_the_one_of_the_lock_file(name):
    repository, commit = build_installer.locked_requirement(name)
    lock = (Path(build_installer.REPO_ROOT) / "pixi.lock").read_text(encoding="utf-8")
    assert repository.startswith("https://github.com/") and re.fullmatch(r"[0-9a-f]{40}", commit)
    assert f"#{commit}" in lock


def test_a_package_that_moved_to_pypi_has_a_version_and_no_repository(tmp_path, monkeypatch):
    (tmp_path / "pixi.lock").write_text(
        "packages:\n- pypi: https://files.pythonhosted.org/emtk-0.2.0-py3-none-any.whl\n"
        "  name: emtk\n  version: 0.2.0\n- conda: https://conda.anaconda.org/x/emtk.conda\n"
    )
    monkeypatch.setattr(build_installer, "REPO_ROOT", tmp_path)
    assert build_installer.locked_requirement("emtk") == ("", "0.2.0")
    with pytest.raises(SystemExit, match="imp-bff"):
        build_installer.locked_requirement("imp-bff")


@pytest.mark.parametrize(
    ("system", "machine", "fits"),
    [
        ("mac", "arm64", "macosx_14_0_arm64"),
        ("mac", "x86_64", "macosx_13_0_x86_64"),
        ("linux", "x86_64", "manylinux_2_28_x86_64"),
        ("win", "AMD64", "win_amd64"),
    ],
)
def test_one_published_wheel_fits_each_system(monkeypatch, system, machine, fits):
    monkeypatch.setattr(build_installer, "IS_MAC", system == "mac")
    monkeypatch.setattr(build_installer, "IS_WIN", system == "win")
    monkeypatch.setattr(build_installer.platform, "machine", lambda: machine)
    targets = "macosx_14_0_arm64 macosx_13_0_x86_64 manylinux_2_28_x86_64 win_amd64".split()
    wheels = [f"imp_bff-0.15.0a2-cp{v}-cp{v}-{t}.whl" for v in (311, 312, 313) for t in targets]
    assert [w for w in wheels if build_installer._wheel_fits(w)] == [
        f"imp_bff-0.15.0a2-cp312-cp312-{fits}.whl"
    ]


@pytest.fixture
def github(monkeypatch):
    """A GitHub that knows one release (of OTHER) and one CI artifact (of COMMIT)."""
    monkeypatch.setattr(build_installer, "IS_MAC", False)
    monkeypatch.setattr(build_installer, "IS_WIN", False)
    monkeypatch.setattr(build_installer.platform, "machine", lambda: "x86_64")
    monkeypatch.delenv("IMP_BFF_WHEELS", raising=False)
    archive = io.BytesIO()
    with zipfile.ZipFile(archive, "w") as z:
        z.writestr("imp_bff-0.15.0a2-cp313-cp313-manylinux_2_28_x86_64.whl", b"wrong")
        z.writestr("imp_bff-0.15.0a2-cp312-cp312-manylinux_2_28_x86_64.whl", b"artifact")
    wheel = "imp_bff-0.15.0a1-cp312-cp312-manylinux_2_28_x86_64.whl"

    def answer(url, *, raw=False):
        if raw:
            return archive.getvalue() if url == "zip" else b"release"
        if "/releases" in url:
            return [{"tag_name": "v0.15.0a1", "assets": [{"name": wheel, "url": "asset"}]}]
        if "/commits/" in url:
            return {"sha": OTHER}
        artifact = {"expired": False, "name": "wheels-ubuntu", "archive_download_url": "zip"}
        return {"artifacts": [{**artifact, "workflow_run": {"head_sha": COMMIT}}]}

    monkeypatch.setattr(build_installer, "_github", answer)


@pytest.mark.parametrize(("commit", "content"), [(OTHER, b"release"), (COMMIT, b"artifact")])
def test_the_wheel_is_the_one_of_the_commit(github, tmp_path, commit, content):
    wheel = build_installer.imp_bff_wheel("https://github.com/x/IMP.bff.git", commit, tmp_path)
    assert "-cp312-" in wheel.name and wheel.read_bytes() == content


def test_a_commit_without_a_wheel_stops_the_build(github, tmp_path):
    with pytest.raises(SystemExit, match="no wheel of 5555"):
        build_installer.imp_bff_wheel("https://github.com/x/IMP.bff.git", "5" * 40, tmp_path)


def test_the_modules_are_built_for_the_runtime_not_for_the_build_environment(tmp_path, monkeypatch):
    """tttrlib refuses an HDF5 that is not the active environment's: the runtime is the active one."""
    seen = []

    class RuntimeComplete(Exception):
        """The modules are installed; what follows needs the real environment."""

    def run(command, env=None, **_kwargs):
        seen.append(([str(c) for c in command], env))
        if "-c" in seen[-1][0] and any("import tttrlib" in c for c in seen[-1][0]):
            raise RuntimeComplete

    module = tmp_path / "modules" / "tttrlib"
    module.mkdir(parents=True)
    (module / "pyproject.toml").write_text("")
    prefix = tmp_path / "dist" / "runtime"
    monkeypatch.setenv("CONDA_PREFIX", str(tmp_path / "build-environment"))
    monkeypatch.setattr(build_installer, "run", run)
    monkeypatch.setattr(build_installer, "MODULES_DIR", module.parent)
    monkeypatch.setattr(build_installer, "install_pinned", lambda *_args: COMMIT)
    monkeypatch.setattr(build_installer, "bundle_vcpkg_hdf5", lambda *_args: None)
    with pytest.raises(RuntimeComplete):
        build_installer.make_runtime(prefix, conda_extras=[], pip_nodeps=[], pip_withdeps=[])
    env = next(env for command, env in seen if str(module) in command)
    assert env["CONDA_PREFIX"] == str(prefix) == env["CMAKE_PREFIX_PATH"]


def test_the_linux_runtime_is_tried_with_the_library_path_the_app_starts_with(
    tmp_path, monkeypatch
):
    """tttrlib's wheel looks for HDF5 beside itself only: the finished runtime was refused."""
    tried = []

    class Tried(Exception):
        """The import check ran; what follows needs the real environment."""

    def run(command, env=None, **_kwargs):
        if any("import tttrlib" in str(c) for c in command):
            tried.append(env["LD_LIBRARY_PATH"])
            raise Tried

    prefix = tmp_path / "dist" / "runtime"
    (tmp_path / "modules").mkdir()
    for name, value in {
        "IS_MAC": False,
        "IS_WIN": False,
        "run": run,
        "MODULES_DIR": tmp_path / "modules",
        "install_pinned": lambda *_args: COMMIT,
        "tttrlib_cmake_args": lambda _prefix: "",
    }.items():
        monkeypatch.setattr(build_installer, name, value)
    with pytest.raises(Tried):
        build_installer.make_runtime(prefix, conda_extras=[], pip_nodeps=[], pip_withdeps=[])
    assert tried == [str(prefix / "lib")]
    assert 'LD_LIBRARY_PATH="$APPDIR/usr/runtime/lib' in build_installer._LINUX_APPRUN


@pytest.mark.skipif(
    sys.platform == "win32", reason="Windows files have no mode bits; the AppImage is made on Linux"
)
def test_every_user_can_read_the_folder_the_appimage_is_made_of(tmp_path, monkeypatch):
    """A temporary folder belongs to its maker alone (0700); packed like that, the program
    started for nobody else, and appimagetool refuses it."""
    seen = []

    def run(command, env=None, **_kwargs):
        if "--appdir" in command:
            appdir = Path(command[command.index("--appdir") + 1])
            seen.append((appdir.stat().st_mode & 0o777, (appdir / "AppRun").stat().st_mode & 0o777))

    (tmp_path / "linuxdeploy-x86_64.AppImage").touch()
    for name, value in {
        "DIST": tmp_path,
        "run": run,
        "make_runtime": lambda *_args, **_kwargs: None,
        "relocate_scripts": lambda *_args: None,
    }.items():
        monkeypatch.setattr(build_installer, name, value)
    build_installer.package_linux("26.1", {})
    assert seen == [(0o755, 0o755)]


def test_the_mac_app_names_its_architecture():
    """Its executable is a script: without this macOS starts it under Rosetta on Apple silicon,
    and the arm64 Python in it stops at a symbol only Intel has."""
    import plistlib

    text = build_installer._MAC_PLIST.format(app="ChiSurf", version="1.0", arch="arm64")
    assert plistlib.loads(text.encode())["LSArchitecturePriority"] == ["arm64"]
