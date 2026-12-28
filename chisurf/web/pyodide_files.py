"""The Pyodide files the page needs, collected for serving from the page's own folder.

Without them the page loads Python, NumPy and SciPy from a public file server
(``cdn.jsdelivr.net``) on every first visit, which then sees who opens the page. With them no
request leaves the web address the page is served from::

    python -m chisurf.web.pyodide_files pyodide-files
    python -m chisurf.web --build-only --out site --pyodide pyodide-files

Only what the page loads is collected (about 33 MB; a whole Pyodide release is over 400 MB): the
interpreter, its standard library, and the packages of the page with all they depend on. Every
file is compared with its checksum: the five files of the interpreter with :data:`CORE`, the
packages with Pyodide's own lock file, which is one of the five.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import shutil
import sys
import urllib.request
from collections.abc import Iterable

#: The release the wheels are built for (``pyodide_2025_0``) and emtk's page asks for.
VERSION = "0.28.0"

#: Where the files come from.
SOURCE = f"https://cdn.jsdelivr.net/pyodide/v{VERSION}/full/"

#: The interpreter's files with their SHA-256.
CORE = {
    "pyodide.js": "564b1acbfeb07eda9ba849ee0a0ed1eb8587aab62d9f18082ed905ed36432384",
    "pyodide.asm.js": "da195d86c80caece821124dcd4f049e6465a7a73797f1b2b4147283e445d02a2",
    "pyodide.asm.wasm": "4ee3dc1deab639b454fdc6683651b4cf6c86fc587072e4f7b6c8eaed777d9db6",
    "python_stdlib.zip": "1cc90fccf52e5145bd1bd3ef3540f5e1dd8bf17c5fc66c3e037802ef06ea62af",
    "pyodide-lock.json": "6c6ba6e257a75193fc935a456963b0bfd3f9f4e307c52378b030e25b0b968227",
}


def packages_with_dependencies(lock: dict, names: Iterable[str]) -> list[dict]:
    """The lock file's entries of *names* and of everything they depend on, each once.

    Raises
    ------
    KeyError
        A name Pyodide does not have.
    """
    entries: dict[str, dict] = {}
    waiting = [str(name) for name in names]
    while waiting:
        key = waiting.pop().lower().replace("_", "-")
        if key in entries:
            continue
        if key not in lock["packages"]:
            raise KeyError(f"Pyodide {VERSION} has no package {key!r}")
        entries[key] = lock["packages"][key]
        waiting += entries[key].get("depends", [])
    return [entries[key] for key in sorted(entries)]


def _digest(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _fetch(name: str, sha256: str, folder: pathlib.Path, source: str) -> pathlib.Path:
    """*name* in *folder*, from *source* (a web address or a folder) unless it is there already."""
    target = folder / name
    if target.is_file() and _digest(target) == sha256:
        return target
    part = folder / f"{name}.part"
    if source.startswith("https://"):
        with urllib.request.urlopen(source.rstrip("/") + "/" + name, timeout=120) as reply:
            with part.open("wb") as out:
                shutil.copyfileobj(reply, out)
    else:
        shutil.copyfile(pathlib.Path(source) / name, part)
    found = _digest(part)
    if found != sha256:
        part.unlink()
        raise ValueError(f"{name} from {source}: checksum {found}, expected {sha256}")
    part.replace(target)
    return target


def collect(folder: pathlib.Path, packages: Iterable[str], source: str = SOURCE) -> int:
    """Put the interpreter and *packages* into *folder*; the number of bytes there.

    Parameters
    ----------
    folder : pathlib.Path
        Made when missing. Files that are there with the right checksum are kept.
    packages : iterable of str
        Names of Pyodide packages; their dependencies come along.
    source : str
        A web address (``https://``) or a folder that holds the files.
    """
    folder = pathlib.Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    files = [_fetch(name, sha256, folder, source) for name, sha256 in CORE.items()]
    lock = json.loads((folder / "pyodide-lock.json").read_text(encoding="utf-8"))
    for entry in packages_with_dependencies(lock, packages):
        files.append(_fetch(entry["file_name"], entry["sha256"], folder, source))
    return sum(path.stat().st_size for path in files)


def main(argv: list[str] | None = None) -> int:
    """Collect the files of the page's packages (``python -m chisurf.web.pyodide_files FOLDER``)."""
    from chisurf.web import bundle

    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("folder", type=pathlib.Path, help="where the files go")
    parser.add_argument("--source", default=SOURCE, help="web address or folder to take them from")
    args = parser.parse_args(argv)
    size = collect(args.folder, bundle().pyodide_packages, args.source)
    print(f"{args.folder}: Pyodide {VERSION}, {size / 1e6:.1f} MB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
