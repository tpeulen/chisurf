"""``fake_hydro.sh`` for Windows: the recorded report for the structure the input file names."""

import os
import shutil
import sys
import time
from pathlib import Path

recorded = Path(os.environ.get("HYDRO_RECORDED_DIR") or Path(__file__).parent / "recorded")
name = sys.stdin.readline().strip()
lines = Path(name).read_text(encoding="utf-8").splitlines()
generic, structure = lines[1].split()[0], lines[2].split()[0]
stem = Path(structure).stem
print(f"HYDRO fake: read {name} ({generic}) for {stem}")
if "slow" in stem:
    time.sleep(2)
if "fails" in stem:
    sys.exit((print("fake HYDRO: cannot open structure", file=sys.stderr), 3)[1])
if "silent" not in stem and (recorded / f"{stem}-res.txt").is_file():
    shutil.copyfile(recorded / f"{stem}-res.txt", f"{generic}-res.txt")
