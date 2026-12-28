"""File search tools for the agent: ripgrep-backed content search and file globbing.

These mirror the ``grep``/``glob`` tools of the better coding harnesses (pi,
Claude Code): the model should find files by *content* and by *name pattern*
instead of guessing paths or shelling out.  Both run through ``rg`` when it is
on PATH and fall back to a pure-Python walk otherwise, so they work on every
machine the agent runs on.

Results are capped (``limit`` matches / ``max_result_chars`` on the context)
and always carry file:line for matches, so one verbose directory cannot blow
the context window.
"""

from __future__ import annotations

import logging
import os
import pathlib
import re
import shutil
import subprocess
from typing import Any

from chisurf.core.agent.context import AgentContext
from chisurf.core.agent.spec import SAFETY_READ, ToolError, ToolRegistry

logger = logging.getLogger(__name__)

registry = ToolRegistry()

#: Default cap on returned matches per call.
DEFAULT_LIMIT = 100
#: Lines of context shown around each match.
DEFAULT_CONTEXT = 0
#: Skip these directory names when walking (VCS, caches, build output).
_SKIP_DIRS = {
    ".git",
    ".hg",
    ".svn",
    "__pycache__",
    "node_modules",
    ".pixi",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    "build",
    "dist",
    ".venv",
    "venv",
    ".tox",
    ".idea",
    ".vscode",
}
#: Binary-ish suffixes never content-searched.
_SKIP_SUFFIXES = {
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".bmp",
    ".ico",
    ".svg",
    ".pdf",
    ".zip",
    ".gz",
    ".tar",
    ".bz2",
    ".xz",
    ".7z",
    ".whl",
    ".so",
    ".dylib",
    ".dll",
    ".pyc",
    ".pyo",
    ".o",
    ".a",
    ".exe",
    ".bin",
    ".dat",
    ".ptu",
    ".ht3",
    ".pt3",
    ".spc",
    ".sm",
    ".h5",  # nomenclature: ok (third-party files)
    ".hdf5",  # nomenclature: ok
    ".npy",
    ".npz",
    ".pto",
    ".bur",
}
#: Files are only content-read up to this size.
_MAX_FILE_BYTES = 2 * 1024 * 1024


def _rg_available() -> str | None:
    """Return the ripgrep binary path, or None."""
    return shutil.which("rg")


def _iter_files(root: pathlib.Path, pattern: str, recursive: bool) -> list[pathlib.Path]:
    """Return files under *root* matching the glob *pattern*."""
    matches = root.rglob(pattern) if recursive else root.glob(pattern)
    out = []
    for entry in matches:
        try:
            if entry.is_file():
                out.append(entry)
        except OSError:
            continue
    return sorted(out)


def _is_skipped_dir(path: pathlib.Path) -> bool:
    return any(part in _SKIP_DIRS for part in path.parts)


@registry.add(
    name="grep_files",
    description=(
        "Search file contents for a regex pattern, like ripgrep. Returns "
        "matching lines with file path and line number, so you can find where "
        "something is defined or used without guessing paths.\n"
        "Use this to locate data files by their headers, find which file a "
        "setting lives in, or search notes/scripts. Respects common ignore "
        "dirs (.git, node_modules, __pycache__); binary and large data files "
        "are skipped.\n"
        "Args: pattern (regex), directory (default: working directory), "
        "glob (only search files matching this, e.g. '*.py'), "
        "ignore_case (bool), context (lines of context around each match), "
        "limit (max matches, default 100), recursive (default true)."
    ),
    parameters={
        "type": "object",
        "properties": {
            "pattern": {"type": "string", "description": "Regex pattern to search for."},
            "directory": {
                "type": "string",
                "description": "Directory to search. Default: working directory.",
            },
            "glob": {
                "type": "string",
                "description": "Only search files whose name matches this glob, e.g. '*.py' or '*.md'.",
            },
            "ignore_case": {
                "type": "boolean",
                "description": "Case-insensitive search. Default false.",
            },
            "context_lines": {
                "type": "integer",
                "description": "Lines of context before/after each match. Default 0.",
            },
            "limit": {
                "type": "integer",
                "description": "Maximum number of matches to return. Default 100.",
            },
            "recursive": {
                "type": "boolean",
                "description": "Descend into sub-directories. Default true.",
            },
        },
        "required": ["pattern"],
    },
    safety=SAFETY_READ,
)
def grep_files(
    context: AgentContext,
    pattern: str,
    directory: str | None = None,
    glob: str | None = None,
    ignore_case: bool = False,
    context_lines: int = 0,
    limit: int = DEFAULT_LIMIT,
    recursive: bool = True,
) -> dict[str, Any]:
    """Search file contents under *directory* for *pattern*."""
    root = context.resolve_path(directory) if directory else pathlib.Path(context.working_directory)
    if not root.exists():
        raise ToolError(
            f"directory does not exist: {root}. The {context.describe_working_directory()}"
        )
    if not root.is_dir():
        # searching a single file is legitimate
        if root.is_file():
            return _grep_one(context, root, pattern, ignore_case, context_lines, limit)
        raise ToolError(f"not a directory: {root}")

    try:
        regex = re.compile(pattern, re.IGNORECASE if ignore_case else 0)
    except re.error as error:
        raise ToolError(f"invalid regex: {error}") from error

    rg = _rg_available()
    if rg and recursive:
        return _grep_rg(context, root, regex, pattern, glob, ignore_case, context_lines, limit)

    # pure-python fallback
    files = _iter_files(root, glob or "*", recursive)
    matches: list[dict[str, Any]] = []
    n_files = 0
    for path in files:
        if path.suffix.lower() in _SKIP_SUFFIXES:
            continue
        try:
            if path.stat().st_size > _MAX_FILE_BYTES:
                continue
        except OSError:
            continue
        n_files += 1
        text = path.read_text(encoding="utf-8", errors="replace")
        lines = text.splitlines()
        for lineno, line in enumerate(lines, start=1):
            if regex.search(line):
                entry: dict[str, Any] = {
                    "file": str(path),
                    "line": lineno,
                    "text": line[:500],
                }
                if context_lines > 0:
                    lo = max(0, lineno - 1 - context_lines)
                    hi = min(len(lines), lineno + context_lines)
                    entry["context"] = lines[lo:hi]
                matches.append(entry)
                if len(matches) >= int(limit):
                    break
        if len(matches) >= int(limit):
            break
    return {
        "ok": True,
        "pattern": pattern,
        "directory": str(root),
        "n_files_searched": n_files,
        "n_matches": len(matches),
        "truncated": len(matches) >= int(limit),
        "matches": matches,
    }


def _grep_one(
    context: AgentContext,
    path: pathlib.Path,
    pattern: str,
    ignore_case: bool,
    ctx_lines: int,
    limit: int,
) -> dict[str, Any]:
    try:
        regex = re.compile(pattern, re.IGNORECASE if ignore_case else 0)
    except re.error as error:
        raise ToolError(f"invalid regex: {error}") from error
    text = path.read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()
    matches = []
    for lineno, line in enumerate(lines, start=1):
        if regex.search(line):
            matches.append({"file": str(path), "line": lineno, "text": line[:500]})
            if len(matches) >= int(limit):
                break
    return {
        "ok": True,
        "pattern": pattern,
        "directory": str(path),
        "n_files_searched": 1,
        "n_matches": len(matches),
        "truncated": len(matches) >= int(limit),
        "matches": matches,
    }


def _grep_rg(
    context: AgentContext,
    root: pathlib.Path,
    regex: re.Pattern[str],
    pattern: str,
    glob: str | None,
    ignore_case: bool,
    ctx_lines: int,
    limit: int,
) -> dict[str, Any]:
    rg = _rg_available()
    assert rg is not None
    cmd = [rg, "--no-heading", "--line-number", f"--max-count={int(limit)}"]
    if ignore_case:
        cmd.append("-i")
    if ctx_lines > 0:
        cmd += ["-C", str(int(ctx_lines))]
    for skip in _SKIP_DIRS:
        cmd += ["--glob", f"!{skip}/**"]
    if glob:
        cmd += ["--glob", glob]
    cmd += ["--", pattern, "."]
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            timeout=60,
            cwd=str(root),
        )
    except subprocess.TimeoutExpired:
        raise ToolError("grep timed out after 60 s — narrow the directory or the pattern") from None
    matches: list[dict[str, Any]] = []
    for line in proc.stdout.splitlines():
        if not line:
            continue
        # rg output: path:lineno:text  (with -C, context lines use path-lineno-text)
        parts = line.split(":", 2)
        if len(parts) < 3:
            continue
        f, ln, txt = parts
        try:
            lineno = int(ln)
        except ValueError:
            # context line separator "--" or path-lineno with '-'
            continue
        fpath = str(root / f) if f not in (".", "") and not f.startswith("/") else f
        matches.append({"file": fpath, "line": lineno, "text": txt[:500]})
        if len(matches) >= int(limit):
            break
    return {
        "ok": True,
        "pattern": pattern,
        "directory": str(root),
        "engine": "ripgrep",
        "n_matches": len(matches),
        "truncated": len(matches) >= int(limit),
        "matches": matches[: int(limit)],
    }


@registry.add(
    name="glob_files",
    description=(
        "Find files by name pattern (glob), like the glob tool of a coding "
        "harness. Returns matching paths with sizes.\n"
        "Use this to discover data files ('*.cor', '**/*_pwr_*'), scripts, "
        "or notes without listing directories one level at a time.\n"
        "Args: pattern (glob, e.g. '*.py' or '**/*.cor'), directory (default: "
        "working directory), recursive is implied by '**'; limit (max "
        "results, default 200)."
    ),
    parameters={
        "type": "object",
        "properties": {
            "pattern": {
                "type": "string",
                "description": "Glob pattern, e.g. '*.cor' or '**/*pwr*.cor'.",
            },
            "directory": {
                "type": "string",
                "description": "Directory to search. Default: working directory.",
            },
            "limit": {"type": "integer", "description": "Maximum number of results. Default 200."},
        },
        "required": ["pattern"],
    },
    safety=SAFETY_READ,
)
def glob_files(
    context: AgentContext,
    pattern: str,
    directory: str | None = None,
    limit: int = 200,
) -> dict[str, Any]:
    """Return files under *directory* matching the glob *pattern*."""
    root = context.resolve_path(directory) if directory else pathlib.Path(context.working_directory)
    if not root.exists():
        raise ToolError(
            f"directory does not exist: {root}. The {context.describe_working_directory()}"
        )
    if not root.is_dir():
        raise ToolError(f"not a directory: {root}")
    recursive = "**" in pattern
    files = _iter_files(root, pattern, recursive or True)
    out = []
    for path in files:
        try:
            out.append(
                {
                    "path": str(path),
                    "name": path.name,
                    "size_kb": round(path.stat().st_size / 1024.0, 1),
                }
            )
        except OSError:
            continue
        if len(out) >= int(limit):
            break
    return {
        "ok": True,
        "pattern": pattern,
        "directory": str(root),
        "n_matches": len(out),
        "truncated": len(out) >= int(limit),
        "files": out,
    }
