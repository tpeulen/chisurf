"""``chisurf.core.fio`` moved into the core formats plugin; no code may reach it as an attribute.

``chisurf/core/fio`` is an import alias kept until the move finishes, but ``cs.core.fio.X`` as an
*attribute chain* is resolved by ``chisurf.core``'s lazy ``__getattr__``, which does not know the
alias -- the call raised ``AttributeError`` at run time. Saving a sampled chain failed this way,
which broke every ``sample_fit`` that wrote its chain to disk.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "chisurf"
PATTERN = re.compile(r"\b(?:cs|chisurf)\.core\.fio\.")


def test_no_code_reaches_core_fio_as_an_attribute():
    offenders = []
    for path in ROOT.rglob("*.py"):
        if "core/fio" in path.as_posix():
            continue
        for number, line in enumerate(path.read_text(errors="replace").splitlines(), 1):
            stripped = line.strip()
            if stripped.startswith((">>>", "#", "- ", "...")):
                continue  # doctests, comments and prose
            if PATTERN.search(line) and not stripped.startswith(("import ", "from ")):
                offenders.append(f"{path.relative_to(ROOT.parent)}:{number}: {stripped}")
    assert not offenders, "use chisurf.plugins.core.formats:\n" + "\n".join(offenders)
