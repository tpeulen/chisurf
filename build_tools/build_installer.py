#!/usr/bin/env python3
"""Unified cross-platform installer builder for ChiSurf.

Produces a native installer for the current platform:

    Linux   -> AppImage   (linuxdeploy)
    macOS   -> DMG        (.app bundle + hdiutil)
    Windows -> setup.exe  (Inno Setup)

One shared pipeline does the heavy lifting on every platform; only the final
"wrap" differs. This replaces the old per-platform scripts (build-osx-app.sh,
linuxdeploy/build.sh, build-setup.bat and its helpers).

The conda recipe (`pip install .`) produces a package containing only chisurf
itself, so the installer assembles a full runtime env on top of
it: chisurf (conda) + runtime libs + emtk and imp-bff at the versions of
``pixi.lock`` (no conda channel carries them, see :func:`install_pinned`) +
latexify-py + the local ``modules/*`` (tttrlib/ndxplorer/chimol/mmfdb). It then
slims the env aggressively (strip debug symbols, build tools, test
suites) before wrapping it.

Usage:
    python build_tools/build_installer.py [--no-build] [--platform PLAT]
                                          [--output-dir DIR] [--audit]
"""
from __future__ import annotations

import argparse
import gzip
import io
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_tttrlib import _cmake_args as tttrlib_cmake_args  # noqa: E402

# --------------------------------------------------------------------------- #
# Paths / constants
# --------------------------------------------------------------------------- #
REPO_ROOT = Path(__file__).resolve().parent.parent
RECIPE_DIR = REPO_ROOT / "rattler-recipe"
WIN_DIR = REPO_ROOT / "build_tools" / "win"
LINUX_DIR = REPO_ROOT / "build_tools" / "linuxdeploy"
MODULES_DIR = REPO_ROOT / "modules"
#: Licence texts the installer ships beside the runtime (see install_licence_texts).
LICENCES_DIR = REPO_ROOT / "build_tools" / "licenses"
CONDA_BLD = REPO_ROOT / "conda-bld"
DIST = REPO_ROOT / "dist"
PYVER = "3.12"
APP_NAME = "ChiSurf"

IS_WIN = sys.platform.startswith("win")
IS_MAC = sys.platform == "darwin"

#: Where the source of the bundled IMP.bff comes from. LGPL 2.1 §6 is met by
#: publishing that source -- the sdist of the exact imp-bff version in the
#: runtime -- beside every installer on the same release page (see
#: build_imp_bff_sdist and the release job in .github/workflows/pixi-ci.yml).
IMP_BFF_REPO = os.environ.get("IMP_BFF_REPO", "https://github.com/tpeulen/IMP.bff.git")
#: Folder under DIST that build_imp_bff_sdist writes the one sdist into; the release
#: workflow uploads ``dist/source/*.tar.gz``. (Its distribution name is ``imp_bff``;
#: IMP.bff revisions before the rename built it as ``bff``.)
IMP_BFF_SDIST_DIR = "source"
IMP_BFF_SDIST_NAMES = ("imp_bff", "bff")

# Packages whose bundled "tests" dirs are safe to drop (NOT tables/pytables,
# which imports its tests at runtime).
TEST_PKGS = ("numpy", "pandas", "skimage", "mdtraj")

# Build tools pulled in only to compile modules/* during assembly; removed after.
BUILD_TOOLS_TO_REMOVE = ("cmake", "ninja", "swig", "cython", "pythran", "vs2022_win-64", "doxygen")

# ChiSurf + bundled modules whose installed payload carries test data and
# source/provenance artifacts never read at runtime. The repo keeps all of
# these; only the shipped runtime drops them.
PAYLOAD_PKGS = ("chisurf", "ndxplorer", "quest")
# Whole subtrees (by dir name) that are test-only. Not "examples": the Load example buttons of
# docking, dye quenching and the trajectory tools, and the assistant's prompts, read them.
PRUNE_DIR_NAMES = ("test", "tests")
# In chisurf/core/structure/potential/database only the binary lookups are
# loaded at runtime; the rest (.csv/.xlsx/.gnumeric/.pdf/.md/...) are sources.
POTENTIAL_DB_KEEP_SUFFIXES = (".npy", ".dat")


# --------------------------------------------------------------------------- #
# Small helpers
# --------------------------------------------------------------------------- #
def run(cmd, **kw) -> None:
    cmd = [str(c) for c in cmd]
    print("+", " ".join(cmd), flush=True)
    subprocess.check_call(cmd, **kw)


def rmtree(p: Path) -> None:
    if p.is_symlink() or p.is_file():
        p.unlink(missing_ok=True)
    elif p.exists():
        shutil.rmtree(p, ignore_errors=True)


# NOTE: all traversal uses os.walk(followlinks=False). Path.rglob("**") follows
# symlinked directories on Python 3.12, and conda envs can contain symlink cycles
# -> infinite recursion -> C-stack overflow -> SIGSEGV. os.walk is iterative and
# does not follow symlinks here.
def _walk_files(root: Path):
    for dp, _dns, fns in os.walk(root, followlinks=False):
        for fn in fns:
            yield Path(dp) / fn


def _walk_dirs(root: Path):
    for dp, dns, _fns in os.walk(root, followlinks=False):
        for dn in dns:
            yield Path(dp) / dn


def du_mb(p: Path) -> float:
    total = 0
    for f in _walk_files(p):
        try:
            if not f.is_symlink():
                total += f.stat().st_size
        except OSError:
            pass
    return total / (1024 * 1024)


def _render_template(text: str, params: dict) -> str:
    """Minimal {{ VAR }} substitution (no jinja2 dependency). Single pass, so
    substituted values containing braces (e.g. the Inno {{GUID}} AppId) are not
    re-scanned, and Inno's own {app}/{group} single-brace tokens are untouched."""
    return re.sub(r"\{\{\s*(\w+)\s*\}\}", lambda m: str(params[m.group(1)]), text)


def load_info() -> dict:
    """Exec chisurf/core/info.py in isolation (stdlib-only) to read static app
    metadata without importing the chisurf package."""
    info_path = REPO_ROOT / "chisurf" / "core" / "info.py"
    ns: dict = {"__file__": str(info_path)}
    exec(compile(info_path.read_text(), str(info_path), "exec"), ns)
    return ns


def get_version() -> str:
    env = os.environ.get("CHISURF_VERSION")
    if env:
        return env.strip()
    try:
        out = subprocess.check_output(
            [sys.executable, str(RECIPE_DIR / "generate_version.py"), "--print"], text=True
        ).strip()
        if out:
            return out
    except Exception as exc:  # pragma: no cover
        print(f"WARNING: generate_version failed ({exc}); using fallback", file=sys.stderr)
    return "26.dev0"


# --------------------------------------------------------------------------- #
# Conda package + runtime env (shared)
# --------------------------------------------------------------------------- #
def build_conda_package() -> None:
    channels = ["--channel", "conda-forge"]
    if not IS_WIN:
        channels += ["--channel", "bioconda"]
    run(["rattler-build", "build", "--recipe", RECIPE_DIR, "--output-dir", CONDA_BLD,
         *channels, "--test", "skip"])


def find_conda_pkg() -> Path:
    matches = sorted(CONDA_BLD.rglob("chisurf-*.conda"), key=lambda p: p.stat().st_mtime)
    if not matches:
        sys.exit(f"ERROR: no chisurf-*.conda under {CONDA_BLD}. Run without --no-build.")
    print(f"Using conda package: {matches[-1]}")
    return matches[-1]


def site_packages(prefix: Path) -> Path:
    return prefix / ("Lib" if IS_WIN else f"lib/python{PYVER}") / "site-packages"


# --------------------------------------------------------------------------- #
# emtk and imp-bff: on no conda channel at the version ChiSurf needs
# --------------------------------------------------------------------------- #
def locked_requirement(name: str) -> tuple[str, str]:
    """``(repository, commit)`` of the package *name* in ``pixi.lock``, or ``("", version)``.

    The environment the tests ran in and the installer are thereby one pin, set by the
    package's line in ``pixi.toml``. A package that moved to PyPI there has a version and
    no repository. One that moved to a conda channel belongs into the recipe's ``run:``
    list and out of :func:`install_pinned`.
    """
    text = (REPO_ROOT / "pixi.lock").read_text(encoding="utf-8")
    for entry in re.split(r"^- (?=pypi:|conda:)", text, flags=re.MULTILINE):
        if not re.search(rf"^  name: {re.escape(name)}$", entry, flags=re.MULTILINE):
            continue
        git = re.match(r"pypi: git\+(https://[^?#\s]+)[^#\s]*#([0-9a-f]{40})", entry)
        if git:
            return git.group(1), git.group(2)
        version = re.search(r"^  version: (\S+)$", entry, flags=re.MULTILINE)
        if entry.startswith("pypi:") and version:
            return "", version.group(1)
    sys.exit(f"ERROR: pixi.lock has no pip package {name}; is it in the recipe's run: list?")


def _github(url: str, *, raw: bool = False):
    """The JSON at the GitHub API address *url* (the bytes with *raw*).

    ``GH_TOKEN`` / ``GITHUB_TOKEN`` is sent when set: GitHub hands out a workflow artifact only
    to somebody signed in. It is not sent on to the storage host the download redirects to.
    """
    request = urllib.request.Request(url, headers={"User-Agent": "chisurf-build"})
    # A release asset is its description unless octet-stream is asked for; the archive of a
    # workflow artifact is refused (415) when it is.
    asset = raw and "/releases/assets/" in url
    request.add_header("Accept", "application/octet-stream" if asset else "application/json")
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if token:
        request.add_unredirected_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(request, timeout=300) as reply:
        body = reply.read()
    return body if raw else json.loads(body)


def _wheel_fits(filename: str) -> bool:
    """Whether the wheel *filename* is for this system, processor and :data:`PYVER`."""
    system = "win" if IS_WIN else "macosx" if IS_MAC else "manylinux"
    machine = {"aarch64": "aarch64", "arm64": "arm64"}.get(platform.machine().lower(), "64")
    tag = f"cp{PYVER.replace('.', '')}"
    python, _abi, target = filename.removesuffix(".whl").split("-")[-3:]
    if machine == "64" and ("arm64" in target or "aarch64" in target):
        return False
    return python == tag and target.startswith(system) and machine in target


def imp_bff_wheel(repository: str, commit: str, dest: Path) -> Path:
    """The published wheel of IMP.bff *commit* for this machine, downloaded into *dest*.

    From the GitHub release whose tag is that commit; without one, from the ``wheels-*``
    artifacts its CI run uploaded (kept for 90 days, needs a token). ``IMP_BFF_WHEELS``
    names a folder to take the wheel from instead. Building it here would need IMP.bff's
    whole toolchain and give a wheel nobody tested.
    """
    dest.mkdir(parents=True, exist_ok=True)
    local = os.environ.get("IMP_BFF_WHEELS")
    if local:
        found = [w for w in sorted(Path(local).glob("imp_bff-*.whl")) if _wheel_fits(w.name)]
        if len(found) != 1:
            sys.exit(f"ERROR: IMP_BFF_WHEELS={local} holds {len(found)} fitting wheels, not one")
        return found[0]
    api = "https://api.github.com/repos/" + repository.removesuffix(".git").split("github.com/")[1]
    for release in _github(f"{api}/releases?per_page=50"):
        for asset in release["assets"]:
            name = asset["name"]
            if not (name.startswith("imp_bff-") and name.endswith(".whl") and _wheel_fits(name)):
                continue
            if _github(f"{api}/commits/{release['tag_name']}")["sha"] != commit:
                break
            print(f"[imp-bff] {name} of release {release['tag_name']}", flush=True)
            (dest / name).write_bytes(_github(asset["url"], raw=True))
            return dest / name
    for page in range(1, 11):
        artifacts = _github(f"{api}/actions/artifacts?per_page=100&page={page}")["artifacts"]
        for artifact in artifacts:
            if (
                artifact["expired"]
                or not artifact["name"].startswith("wheels-")
                or artifact["workflow_run"]["head_sha"] != commit
            ):
                continue
            with zipfile.ZipFile(
                io.BytesIO(_github(artifact["archive_download_url"], raw=True))
            ) as archive:
                for member in archive.namelist():
                    name = Path(member).name
                    if name.startswith("imp_bff-") and _wheel_fits(name):
                        print(f"[imp-bff] {name} of artifact {artifact['name']}", flush=True)
                        (dest / name).write_bytes(archive.read(member))
                        return dest / name
        if len(artifacts) < 100:
            break
    sys.exit(
        f"ERROR: {repository} has no wheel of {commit} for this machine, neither in a release "
        "nor in the artifacts of its CI. Pin a commit whose CI is green, or set IMP_BFF_WHEELS."
    )


def install_pinned(py: Path, env: dict) -> str:
    """Install emtk and imp-bff into the runtime of *py*; returns the IMP.bff commit
    (``""`` when it came from PyPI, where the version is the tag)."""
    pip = [py, "-m", "pip", "install", "--no-deps"]
    repository, version = locked_requirement("emtk")
    run([*pip, f"emtk @ git+{repository}@{version}" if repository else f"emtk=={version}"], env=env)
    repository, version = locked_requirement("imp-bff")
    if not repository:
        run([*pip, f"imp-bff=={version}"], env=env)
        return ""
    with tempfile.TemporaryDirectory(prefix="imp-bff-wheel-") as folder:
        run([*pip, imp_bff_wheel(repository, version, Path(folder))], env=env)
    return version


def bundle_vcpkg_hdf5(prefix: Path) -> None:
    """Windows: put the DLLs tttrlib was linked to beside its extension.

    tttrlib builds against vcpkg's HDF5 there (see ``build_tttrlib``), which is on the build
    machine and on no user's. Windows looks for a DLL in the folder of the extension first.
    """
    if not IS_WIN:
        return
    root = Path(os.environ.get("VCPKG_INSTALLATION_ROOT") or r"C:\vcpkg")
    package = site_packages(prefix) / "tttrlib"
    for dll in sorted((root / "installed" / "x64-windows" / "bin").glob("*.dll")):
        shutil.copy2(dll, package / dll.name)
        print(f"[tttrlib] bundled {dll.name}", flush=True)


#: What the modules need beyond ChiSurf's own requirements: they are installed without theirs.
#: chimol's three codecs of the chunks in a .chm.pto; without one of them a file written with
#: it does not draw. The same in pixi.toml [dependencies].
MODULE_REQUIREMENTS = ("zstandard", "lz4", "brotli-python")


def make_runtime(prefix: Path, *, conda_extras: list[str], pip_nodeps: list[str],
                 pip_withdeps: list[str]) -> Path:
    """Create a slimmed, self-contained runtime env at ``prefix`` from the
    locally-built chisurf conda package plus the extra packages that the recipe
    does not bundle. Returns the python executable path."""
    rmtree(prefix)
    prefix.parent.mkdir(parents=True, exist_ok=True)

    channels = ["-c", CONDA_BLD.as_uri(), "-c", "conda-forge"]
    if not IS_WIN:
        channels += ["-c", "bioconda"]
    run(["micromamba", "create", "-y", "-p", prefix,
         f"python={PYVER}", "chisurf", *MODULE_REQUIREMENTS, *conda_extras, *channels, "--no-channel-priority"])

    py = prefix / ("python.exe" if IS_WIN else "bin/python")

    # Env so the pip installs below find the prefix. Of the local modules/* only
    # tttrlib is compiled: against the prefix, with the arguments build-tttrlib uses.
    env = dict(os.environ)
    env["PATH"] = str(prefix / ("Scripts" if IS_WIN else "bin")) + os.pathsep + env.get("PATH", "")
    # The prefix is the environment that is built for, not the build environment this runs in:
    # tttrlib refuses the HDF5 of another environment than the active one.
    env["CONDA_PREFIX"] = str(prefix)
    env["CMAKE_PREFIX_PATH"] = str(prefix)
    env["CMAKE_ARGS"] = tttrlib_cmake_args(prefix)

    imp_bff_commit = install_pinned(py, env)
    for pkg in pip_nodeps:
        run([py, "-m", "pip", "install", pkg, "--no-deps"], env=env)
    for pkg in pip_withdeps:
        run([py, "-m", "pip", "install", pkg], env=env)

    for mod in sorted(MODULES_DIR.iterdir()):
        if (mod / "setup.py").exists() or (mod / "pyproject.toml").exists():
            run([py, "-m", "pip", "install", mod, "--no-deps"], env=env)
    bundle_vcpkg_hdf5(prefix)
    # Fail here, with a traceback, rather than at the installed app's first start.
    # glfw is the binding the windows open with; without it emtk draws offscreen, unseen.
    # tttrlib looks for HDF5 beside itself only; on Linux AppRun names the runtime's lib folder.
    if not (IS_MAC or IS_WIN):
        env["LD_LIBRARY_PATH"] = str(prefix / "lib")
    run([py, "-c", "import tttrlib, IMP.bff, emtk, glfw; "
         "print(tttrlib.__version__, emtk.__version__, glfw.__version__)"], env=env)

    # The runtime is complete here: every requirement of every package in it is met. The conda
    # package's own test leaves this out, it lacks what pip has just added.
    run([py, "-m", "pip", "check"])

    # Slimming is optional for correctness — isolate it in a child process so a
    # crash (e.g. a native tool segfaulting) can't fail the installer build.
    rc = subprocess.call([sys.executable, str(Path(__file__).resolve()), "--strip-only", str(prefix)])
    if rc != 0:
        print(f"WARNING: slimming step exited {rc}; shipping un-slimmed env", file=sys.stderr, flush=True)
    sdist = build_imp_bff_sdist(py, DIST, imp_bff_commit)
    install_licence_texts(prefix, py, imp_bff_sdist=sdist.name)
    return py


def _installed_version(py: Path, dist: str) -> str:
    """The version of distribution *dist* in the runtime whose interpreter is *py*."""
    try:
        out = subprocess.run(
            [str(py), "-c", f"import importlib.metadata as m; print(m.version({dist!r}))"],
            capture_output=True, text=True, timeout=120, check=True)
        return out.stdout.strip() or "unknown"
    except (OSError, subprocess.SubprocessError):
        return "unknown"


def bundled_imp_bff_version(py: Path) -> str:
    """The version of the IMP.bff in the runtime of *py*.

    The pip package records it as distribution ``imp-bff``. An IMP module build
    (the conda ``imp.bff`` package) has no such metadata; its
    ``IMP.bff.get_module_version()`` is the short source commit instead.
    """
    version = _installed_version(py, "imp-bff")
    if version != "unknown":
        return version
    try:
        out = subprocess.run(
            [str(py), "-c", "import IMP.bff as b; print(b.get_module_version())"],
            capture_output=True, text=True, timeout=120, check=True)
        return out.stdout.strip() or "unknown"
    except (OSError, subprocess.SubprocessError):
        return "unknown"


def install_licence_texts(prefix: Path, py: Path, *, imp_bff_sdist: str) -> Path:
    """Write ``<prefix>/licenses``: every licence text the installer must carry.

    Slimming deletes ``conda-meta`` and ``share/doc``, and a conda package keeps its
    licence file in the package archive's ``info/`` rather than in the prefix, so
    nothing in the runtime would otherwise carry the LGPL text IMP.bff is
    distributed under. The folder holds ChiSurf's MIT licence, the documentation's
    CC BY-SA 4.0, tttrlib's BSD-3-Clause, the LGPL 2.1 and ``NOTICE.txt``, which
    states how IMP.bff is shipped (separate, unmodified, dynamically loaded,
    replaceable) and where its source is, with the shipped imp-bff version and the
    file name of its sdist (*imp_bff_sdist*, published on the same release page as
    the installer) filled in.
    """
    out = prefix / "licenses"
    rmtree(out)
    out.mkdir(parents=True)
    shutil.copy2(REPO_ROOT / "LICENSE", out / "LICENSE-ChiSurf.txt")
    shutil.copy2(REPO_ROOT / "docs" / "LICENSE", out / "LICENSE-docs.txt")
    for name in ("LGPL-2.1.txt", "tttrlib-BSD-3-Clause.txt"):
        shutil.copy2(LICENCES_DIR / name, out / name)
    notice = (LICENCES_DIR / "NOTICE.txt").read_text(encoding="utf-8")
    (out / "NOTICE.txt").write_text(
        notice.format(chisurf_version=get_version(),
                      releases_url=load_info()["update_url"],
                      imp_bff_version=bundled_imp_bff_version(py),
                      imp_bff_sdist=imp_bff_sdist),
        encoding="utf-8")
    print(f"[licences] wrote {out}", flush=True)
    return out


def imp_bff_source_revision(version: str, direct_url: dict | None = None) -> str:
    """The IMP.bff git revision whose source is the bundled imp-bff *version*.

    A pip install from git records the commit in ``direct_url.json``
    (*direct_url*), which wins. Otherwise a setuptools-scm version past a tag
    carries the commit as ``+g<hash>``; a plain release version is its tag,
    ``v<version>`` (IMP.bff tags are ``vX.Y.Z``). A bare commit hash (what an
    IMP module build reports, see bundled_imp_bff_version) is itself the revision.
    """
    commit = ((direct_url or {}).get("vcs_info") or {}).get("commit_id")
    if commit:
        return str(commit)
    m = re.search(r"\+g([0-9a-f]{7,40})(?:\.|$)", version)
    if m:
        return m.group(1)
    if re.fullmatch(r"[0-9a-f]{7,40}", version):  # an IMP module build's commit
        return version
    if not version or version == "unknown":
        raise ValueError("imp-bff version unknown: cannot name the source to publish")
    return f"v{version}"


def imp_bff_sdist_matches(sdist_name: str, version: str) -> bool:
    """Whether *sdist_name* is the sdist of imp-bff *version* (PEP 625 file name)."""
    m = re.fullmatch(r"([a-z_]+)-(.+)\.tar\.gz", sdist_name)
    if m is None or m.group(1) not in IMP_BFF_SDIST_NAMES:
        return False
    built = m.group(2)
    if re.fullmatch(r"[0-9a-f]{7,40}", version):
        # Bundled as a bare commit: the sdist of that commit is "<tag>" when the
        # commit is tagged, else "<next>.devN+g<hash>" with a matching hash.
        m = re.search(r"\+g([0-9a-f]{7,40})", built)
        if m is None:
            return "+" not in built
        a, b = m.group(1), version
        return a.startswith(b) or b.startswith(a)
    try:
        from packaging.version import Version
        return Version(built) == Version(version)
    except Exception:  # packaging missing or a non-PEP 440 string: compare literally
        return built == version


def _direct_url(py: Path, dist: str) -> dict | None:
    """``direct_url.json`` of distribution *dist* in the runtime of *py*, if any."""
    code = ("import importlib.metadata as m, json, sys; "
            f"t = m.distribution({dist!r}).read_text('direct_url.json'); "
            "sys.stdout.write(t or '')")
    try:
        out = subprocess.run([str(py), "-c", code], capture_output=True, text=True,
                             timeout=120, check=True).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return None
    if not out:
        return None
    try:
        return json.loads(out)
    except ValueError:
        return None


def build_imp_bff_sdist(py: Path, out_dir: Path, commit: str = "") -> Path:
    """Build the sdist of the imp-bff version bundled in the runtime of *py*.

    LGPL 2.1 §6: the installer carries IMP.bff as object code, so its complete
    source is published beside every installer on the same release page. This
    clones IMP.bff (full history and tags, which setuptools-scm needs to reproduce
    the version), checks out the bundled revision, runs ``python -m build --sdist``
    in a throw-away venv, checks the built version equals the bundled one, and
    writes the file into ``<out_dir>/source/``, which the release workflow uploads
    beside the installers. Any failure stops the build: an installer without its
    source is not releasable.
    """
    version = bundled_imp_bff_version(py)
    rev = commit or imp_bff_source_revision(version, _direct_url(py, "imp-bff"))
    print(f"[sdist] imp-bff {version} -> {IMP_BFF_REPO} @ {rev}", flush=True)
    work = Path(tempfile.mkdtemp(prefix="imp-bff-sdist-"))
    try:
        src, venv, built = work / "src", work / "venv", work / "dist"
        run(["git", "clone", "--filter=blob:none", "--no-checkout", IMP_BFF_REPO, src])
        run(["git", "-C", src, "checkout", "--detach", rev])
        run([sys.executable, "-m", "venv", venv])
        vpy = venv / ("Scripts/python.exe" if IS_WIN else "bin/python")
        run([vpy, "-m", "pip", "install", "--quiet", "build"])
        run([vpy, "-m", "build", "--sdist", "--outdir", built, src])
        found = sorted(built.glob("*.tar.gz"))
        if len(found) != 1:
            sys.exit(f"ERROR: expected one sdist in {built}, got {found}")
        if not imp_bff_sdist_matches(found[0].name, version):
            sys.exit(f"ERROR: built {found[0].name}, but the runtime ships imp-bff {version}")
        dest_dir = out_dir / IMP_BFF_SDIST_DIR
        rmtree(dest_dir)
        dest_dir.mkdir(parents=True)
        dest = dest_dir / found[0].name
        shutil.copy2(found[0], dest)
        print(f"[sdist] wrote {dest}", flush=True)
        return dest
    finally:
        rmtree(work)


# --------------------------------------------------------------------------- #
# Slimming (shared): measure -> trim proven offenders -> re-measure
# --------------------------------------------------------------------------- #
def _step(msg: str) -> None:
    print(f"[strip] {msg}", flush=True)


def _strip_chisurf_payload(sp: Path) -> None:
    """Drop test data and non-runtime source artifacts from
    the installed chisurf + bundled-module packages (kept in the repo)."""
    for pkg in PAYLOAD_PKGS:
        root = sp / pkg
        if not root.exists():
            continue
        for d in [d for d in _walk_dirs(root) if d.name in PRUNE_DIR_NAMES]:
            rmtree(d)

    # Structural-potential database: keep only the binary lookups the code reads.
    db = sp / "chisurf" / "core" / "structure" / "potential" / "database"
    if db.exists():
        for f in list(_walk_files(db)):
            if f.name == "__init__.py" or f.suffix.lower() in POTENTIAL_DB_KEEP_SUFFIXES:
                continue
            f.unlink(missing_ok=True)


def _gzip_mmcif_dicts(sp: Path) -> None:
    """Compress bundled mmCIF dictionaries to .dic.gz. The loader reads either
    form (chisurf/core/mmfdb/pdbx_metadata.py), and they are only parsed when the
    JSON cache is (re)built, so the on-disk win is effectively free at runtime."""
    data_dir = sp / "chisurf" / "core" / "mmfdb" / "data"
    if not data_dir.exists():
        return
    for dic in list(data_dir.glob("*.dic")):
        gz = dic.with_name(dic.name + ".gz")
        try:
            with open(dic, "rb") as fi, gzip.open(gz, "wb", compresslevel=9) as fo:
                shutil.copyfileobj(fi, fo)
            dic.unlink(missing_ok=True)
        except Exception as exc:
            print(f"[strip] gzip {dic.name} skipped: {exc}", flush=True)


def strip_bloat(prefix: Path) -> None:
    sp = site_packages(prefix)
    _step("measuring size")
    before = du_mb(prefix)

    _step("removing build tools")
    try:
        subprocess.run(["micromamba", "remove", "-y", "-p", str(prefix), *BUILD_TOOLS_TO_REMOVE],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False, timeout=300)
    except Exception as exc:
        print(f"[strip] build-tool removal skipped: {exc}", flush=True)

    _step("removing generic cruft")
    for rel in ("include", "share/doc", "share/man", "share/info", "conda-meta", "man"):
        rmtree(prefix / rel)
    for f in _walk_files(prefix):
        if f.suffix in (".a", ".la") or (IS_WIN and f.suffix == ".lib"):
            f.unlink(missing_ok=True)
    for d in [d for d in _walk_dirs(prefix) if d.name == "__pycache__"]:
        rmtree(d)
    rmtree(sp / "pip")
    rmtree(sp / "wheel")

    _step("removing test suites")
    for pkg in TEST_PKGS:
        pkg_dir = sp / pkg
        if pkg_dir.exists():
            for d in [d for d in _walk_dirs(pkg_dir) if d.name == "tests"]:
                rmtree(d)

    _step("trimming chisurf test data / source artifacts")
    _strip_chisurf_payload(sp)

    _step("compressing mmCIF dictionaries (.dic -> .dic.gz)")
    _gzip_mmcif_dicts(sp)

    _step("measuring size (after)")
    after = du_mb(prefix)
    print(f"[strip] env: {before:.0f} MB -> {after:.0f} MB (saved {before - after:.0f} MB)", flush=True)


# --------------------------------------------------------------------------- #
# Relocation: make bin/ console scripts independent of the build prefix
# --------------------------------------------------------------------------- #
# A plain shebang (``#!/build/prefix/bin/python3.12``) or the setuptools
# long-shebang form (``#!/bin/sh`` + ``'''exec' "/build/prefix/bin/python3.12"``).
_PLAIN_SHEBANG = re.compile(rb"^#!\s*(\S+)(.*)$")
_SH_EXEC_SHEBANG = re.compile(rb"""^'''exec' ("|')(\S+)\1 .*#'''$""")

# Self-locating replacement: the interpreter is a sibling of the script in bin/.
# Valid sh *and* a Python string literal, so the Python body below is untouched.
_RELOC_PREAMBLE = (
    b"#!/bin/sh\n"
    b"'''exec' \"$(cd -- \"$(dirname -- \"$0\")\" && pwd)/%s\" \"$0\" \"$@\" #'''\n"
)


def relocate_scripts(bin_dir: Path, build_prefix: Path) -> int:
    """Rewrite build-prefix interpreter paths in ``bin_dir`` to resolve at runtime.

    micromamba and pip bake the absolute build-time prefix into the shebang of
    every console script they generate. On a CI runner that is
    ``/Users/runner/work/.../dist/osx/bin/python3.12``, a path that does not
    exist on any user machine, so ``chisurf``/``csg_*`` inside the shipped
    bundle die with "bad interpreter". Replacing the absolute interpreter with
    one derived from the script's own location makes ``bin/`` relocatable.

    Parameters
    ----------
    bin_dir : Path
        The ``bin`` directory inside the assembled bundle.
    build_prefix : Path
        Environment prefix the scripts were generated against; only shebangs
        pointing into it are rewritten.

    Returns
    -------
    int
        Number of scripts rewritten.
    """
    marker = str(build_prefix.resolve()).encode()
    rewritten = 0
    for script in sorted(bin_dir.iterdir()):
        if not script.is_file() or script.is_symlink():
            continue
        try:
            raw = script.read_bytes()
        except OSError:
            continue
        if not raw.startswith(b"#!"):
            continue
        lines = raw.split(b"\n")

        interp, drop = None, 0
        m = _PLAIN_SHEBANG.match(lines[0])
        if m and m.group(1).startswith(marker):
            interp, drop = Path(m.group(1).decode()).name.encode(), 1
        elif len(lines) > 1:
            m = _SH_EXEC_SHEBANG.match(lines[1])
            if m and m.group(2).startswith(marker):
                interp, drop = Path(m.group(2).decode()).name.encode(), 2
        if interp is None:
            continue
        if not interp.startswith(b"python"):
            # The sh-exec wrapper is only valid inside a Python payload.
            print(f"[reloc] WARNING: {script.name} keeps build-prefix "
                  f"interpreter {interp.decode()}", flush=True)
            continue

        body = b"\n".join(lines[drop:])
        script.write_bytes(_RELOC_PREAMBLE % interp + body)
        script.chmod(script.stat().st_mode | 0o111)
        rewritten += 1

    print(f"[reloc] rewrote {rewritten} script shebang(s) in {bin_dir}", flush=True)
    return rewritten


# --------------------------------------------------------------------------- #
# Platform packagers
# --------------------------------------------------------------------------- #
def package_macos(version: str, info: dict) -> Path:
    prefix = DIST / "osx"
    make_runtime(prefix,
                 conda_extras=["hdf5", "zstd", "libarchive", "libffi",
                               "openblas", "libgfortran5", "llvm-openmp"],
                 pip_nodeps=[], pip_withdeps=["latexify-py"])

    app = DIST / f"{APP_NAME}.app"
    rmtree(app)
    contents = app / "Contents"
    (contents / "MacOS").mkdir(parents=True)
    (contents / "Resources").mkdir(parents=True)
    shutil.copytree(prefix / "bin", contents / "bin", symlinks=True)
    relocate_scripts(contents / "bin", prefix)
    shutil.copytree(prefix / "lib" / f"python{PYVER}", contents / "lib" / f"python{PYVER}", symlinks=True)
    for dylib in (prefix / "lib").glob("*.dylib"):
        shutil.copy2(dylib, contents / "lib" / dylib.name, follow_symlinks=False)
    for f in (contents / "lib").glob("libc++*.dylib"):  # OS-provided; bundling => SIGBUS
        f.unlink()

    # The runtime's lib/ and bin/ are copied piecemeal, so the licence folder is copied on its own.
    shutil.copytree(prefix / "licenses", contents / "Resources" / "licenses")

    icon = REPO_ROOT / "chisurf" / "gui" / "resources" / "icons" / "cs_logo.icns"
    if icon.exists():
        shutil.copy2(icon, contents / "Resources" / "ChiSurf.icns")
    (contents / "PkgInfo").write_text("APPL????")
    (contents / "Info.plist").write_text(
        _MAC_PLIST.format(app=APP_NAME, version=version, arch=platform.machine())
    )
    launcher = contents / "MacOS" / APP_NAME
    launcher.write_text(_MAC_LAUNCHER)
    launcher.chmod(0o755)

    dmg = DIST / f"{APP_NAME}-{version}.dmg"
    dmg.unlink(missing_ok=True)
    dmg_tmp = DIST / "dmg_tmp"
    rmtree(dmg_tmp)
    dmg_tmp.mkdir()
    run(["cp", "-a", app, dmg_tmp / f"{APP_NAME}.app"])
    (dmg_tmp / "Applications").symlink_to("/Applications")
    run(["hdiutil", "create", "-volname", APP_NAME, "-srcfolder", dmg_tmp,
         "-ov", "-format", "ULFO", dmg])  # lzfse: smaller than UDZO zlib
    rmtree(dmg_tmp)
    return dmg


def package_linux(version: str, info: dict) -> Path:
    prefix = DIST / "linux" / "runtime"
    make_runtime(prefix,
                 conda_extras=["hdf5", "zstd", "libarchive", "openblas"],
                 pip_nodeps=[], pip_withdeps=["latexify-py"])

    appdir = Path(tempfile.mkdtemp(prefix="chisurf-appdir-"))
    appdir.chmod(0o755)  # mkdtemp's 0700 goes into the image: only the user who built it could start it
    try:
        (appdir / "usr").mkdir(parents=True)
        run(["cp", "-a", prefix, appdir / "usr" / "runtime"])
        # AppImages mount at a fresh /tmp/.mount_* path on every launch, so the
        # baked build prefix is wrong there too.
        relocate_scripts(appdir / "usr" / "runtime" / "bin", prefix)
        (appdir / "AppRun").write_text(_LINUX_APPRUN)
        (appdir / "AppRun").chmod(0o755)
        desktop = LINUX_DIR / "chisurf.desktop"
        if desktop.exists():
            shutil.copy2(desktop, appdir / "chisurf.desktop")
        png = REPO_ROOT / "chisurf" / "gui" / "resources" / "icons" / "cs_logo.png"
        if png.exists():
            shutil.copy2(png, appdir / "chisurf-logo.png")

        linuxdeploy = DIST / "linuxdeploy-x86_64.AppImage"
        if not linuxdeploy.exists():
            run(["curl", "-L", "-o", linuxdeploy,
                 "https://github.com/linuxdeploy/linuxdeploy/releases/download/continuous/linuxdeploy-x86_64.AppImage"])
            linuxdeploy.chmod(0o755)

        out = DIST / f"{APP_NAME}-{version}-x86_64.AppImage"
        out.unlink(missing_ok=True)
        env = dict(os.environ, OUTPUT=str(out), COMP="xz", APPIMAGE_EXTRACT_AND_RUN="1")
        run([linuxdeploy, "--appdir", appdir, "--output", "appimage"], env=env)
        return out
    finally:
        rmtree(appdir)


def package_windows(version: str, info: dict) -> Path:
    prefix = DIST / "win"
    make_runtime(prefix,
                 conda_extras=["vs2022_win-64", "hdf5", "zstd", "libarchive", "openblas"],
                 pip_nodeps=[],
                 pip_withdeps=["latexify-py"])

    icon = REPO_ROOT / "chisurf" / str(info["setup_icon"]).lstrip("/")
    params = {
        "AppId": info["__app_id__"],
        "AppName": info["__name__"],
        "AppVerName": f"{info['__name__']} {version}" + (" (Dev)" if info.get("__status__") == "Dev" else ""),
        "AppVersion": version,
        "AppPublisher": info["__author__"],
        "AppURL": info["__url__"],
        "LicenseFile": str(REPO_ROOT / "LICENSE"),
        "Output_dir": str(DIST),
        "App_dir": str(prefix),
        "SetupIconFile": str(icon),
    }
    iss = _render_template((WIN_DIR / "setup_template.jinja2").read_text(), params)
    iss_path = WIN_DIR / "installer_config.iss"
    iss_path.write_text(iss)
    try:
        run([_find_iscc(), str(iss_path)], cwd=WIN_DIR)
    finally:
        iss_path.unlink(missing_ok=True)

    out = DIST / f"ChiSurf-Windows-Setup-{version}.exe"
    if not out.exists():
        sys.exit(f"ERROR: expected installer not found: {out}")
    return out


def _find_iscc() -> str:
    found = shutil.which("ISCC") or shutil.which("iscc")
    if found:
        return found
    for c in (r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe",
              r"C:\Program Files\Inno Setup 6\ISCC.exe"):
        if Path(c).exists():
            return c
    sys.exit("ERROR: Inno Setup (ISCC.exe) not found. Install via 'choco install innosetup'.")


# --------------------------------------------------------------------------- #
# Static templates
# --------------------------------------------------------------------------- #
# The app starts through a script, which names no architecture. Without LSArchitecturePriority
# macOS runs it under Rosetta on Apple silicon (or asks to install Rosetta); the arm64 Python it
# starts then takes the processor for an Intel one, and no window opens.
_MAC_PLIST = """<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>CFBundleIconFile</key><string>ChiSurf</string>
    <key>CFBundleDevelopmentRegion</key><string>en</string>
    <key>CFBundleDisplayName</key><string>{app}</string>
    <key>CFBundleExecutable</key><string>{app}</string>
    <key>CFBundleIdentifier</key><string>xyz.peulen.chisurf</string>
    <key>CFBundleInfoDictionaryVersion</key><string>6.0</string>
    <key>CFBundleName</key><string>{app}</string>
    <key>CFBundlePackageType</key><string>APPL</string>
    <key>CFBundleShortVersionString</key><string>{version}</string>
    <key>CFBundleVersion</key><string>{version}</string>
    <key>LSArchitecturePriority</key><array><string>{arch}</string></array>
    <key>LSMinimumSystemVersion</key><string>11.0</string>
    <key>NSHighResolutionCapable</key><true/>
    <key>NSPrincipalClass</key><string>NSApplication</string>
    <key>NSSupportsAutomaticGraphicsSwitching</key><true/>
</dict>
</plist>
"""

_MAC_LAUNCHER = """#!/usr/bin/env bash
SCRIPT_DIR="$(cd "$(dirname "$0")/../.." && pwd)"
PYVER=python3.12
export PYTHONNOUSERSITE=1
export PYTHONPATH="$SCRIPT_DIR/Contents/lib/$PYVER/site-packages"
export PATH="$SCRIPT_DIR/Contents/bin:$PATH"
cd "$HOME"
exec "$SCRIPT_DIR/Contents/bin/python" -m chisurf "$@"
"""

_LINUX_APPRUN = """#!/bin/bash
SELF="$(readlink -f "${0}")"
APPDIR="$(dirname "${SELF}")"
export PATH="$APPDIR/usr/runtime/bin:$PATH"
export LD_LIBRARY_PATH="$APPDIR/usr/runtime/lib:$LD_LIBRARY_PATH"
exec "$APPDIR/usr/runtime/bin/python3" -m chisurf "$@"
"""


# --------------------------------------------------------------------------- #
# Entry point
# --------------------------------------------------------------------------- #
def main() -> None:
    # Hidden mode: run only the (isolated) slimming pass on an existing prefix.
    if len(sys.argv) == 3 and sys.argv[1] == "--strip-only":
        strip_bloat(Path(sys.argv[2]))
        return

    ap = argparse.ArgumentParser(description="Build the ChiSurf installer for this platform.")
    ap.add_argument("--no-build", action="store_true", help="reuse an existing conda package")
    ap.add_argument("--platform", choices=["macos", "linux", "windows"], help="override target")
    ap.add_argument("--output-dir", help="conda-bld dir (default ./conda-bld)")
    ap.add_argument("--audit", action="store_true", help="print the largest dirs in the runtime env")
    args = ap.parse_args()

    global CONDA_BLD
    if args.output_dir:
        CONDA_BLD = Path(args.output_dir).resolve()

    target = args.platform or ("macos" if IS_MAC else "windows" if IS_WIN else "linux")
    info = load_info()
    version = get_version()
    print(f"=== Building {APP_NAME} {version} installer for {target} ===")

    if not args.no_build:
        build_conda_package()
    find_conda_pkg()

    artifact = {"macos": package_macos, "linux": package_linux, "windows": package_windows}[target](version, info)

    if args.audit:
        _audit(target)
    print(f"\n=== Created {artifact}  ({artifact.stat().st_size / 1024 / 1024:.0f} MB) ===")


def _audit(target: str) -> None:
    prefix = {"macos": DIST / "osx", "linux": DIST / "linux" / "runtime", "windows": DIST / "win"}[target]
    if not prefix.exists():
        return
    sizes = [(du_mb(d), d) for d in _walk_dirs(prefix)]
    sizes.sort(reverse=True)
    print("\n[audit] largest directories:")
    for mb, d in sizes[:30]:
        print(f"  {mb:8.1f} MB  {d.relative_to(prefix)}")


if __name__ == "__main__":
    main()
