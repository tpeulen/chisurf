"""PhAcq reads and writes its text files as UTF-8 everywhere: Windows' default (cp1252) turns a
view spec's "µW" into "ÂµW" (seen on the instrument PC)."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
#: a read_text() with no argument, or a write_text(...) whose call never names an encoding
READ = re.compile(r"\.read_text\(\s*\)")
WRITE = re.compile(r"\.write_text\(")


def _call(src: str, start: int) -> str:
    depth, i = 0, src.index("(", start)
    for j in range(i, len(src)):
        depth += {"(": 1, ")": -1}.get(src[j], 0)
        if depth == 0:
            return src[i : j + 1]
    return src[i:]


def test_every_read_text_and_write_text_names_its_encoding():
    bad = []
    for path in [*ROOT.glob("gui/**/*.py"), *ROOT.glob("live/**/*.py")]:
        if "cmc_light" in path.parts:  # the light controller's own package
            continue
        src = path.read_text(encoding="utf-8")
        hits = [m.start() for m in READ.finditer(src)]
        hits += [
            m.start()
            for m in WRITE.finditer(src)
            if "encoding" not in _call(src, m.start()) and "utf" not in _call(src, m.start())
        ]
        bad += [f"{path.relative_to(ROOT)}:{src.count(chr(10), 0, h) + 1}" for h in hits]
    assert not bad, bad
