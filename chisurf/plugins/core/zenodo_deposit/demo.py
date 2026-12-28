"""A small record of made-up files, to learn the deposit tool without data of one's own."""

from __future__ import annotations

import shutil
from pathlib import Path

#: The example's record name: its folder, its archive and its row in the list.
RECORD = "example-record"
#: The files of the record: role -> (item, file name, content).
DEMO = {
    "measurement": ("2024-05-02_buffer", "run-0001.txt", "time_ms,counts\n0,12\n1,15\n2,11\n"),
    "calibration": ("water", "irf-0001.txt", "channel,counts\n0,3\n1,250\n2,41\n"),
}


def demo_folder() -> Path:
    """The folder of the example record in the settings."""
    from chisurf.core.settings import get_path

    return get_path("settings") / "demos" / "zenodo_deposit"


def make_demo(folder: str | Path | None = None, *, overwrite: bool = False) -> Path:
    """Write the example record into *folder* and return the folder that holds it.

    Parameters
    ----------
    folder : path, optional
        Where to write; the examples folder of the settings when left out.
    overwrite : bool
        Write the record anew; the decisions made in it are lost.

    Returns
    -------
    pathlib.Path
        The records folder with one record: a measurement, a calibration and the Zenodo
        metadata, nothing of it approved yet. An example that exists already is kept,
        with the decisions made in it.
    """
    from mmfdb.deposit import refresh_metadata_item, scan
    from mmfdb.deposit.compose import add_data, new_record, template

    root = demo_folder() if folder is None else Path(folder)
    records = root / "records"
    if (records / RECORD).is_dir():
        if not overwrite:
            return records
        shutil.rmtree(records / RECORD)
    raw = root / "files"
    raw.mkdir(parents=True, exist_ok=True)
    records.mkdir(parents=True, exist_ok=True)
    record = new_record(str(records), RECORD, "Example record: two made-up files")
    for role, (item, name, text) in DEMO.items():
        (raw / name).write_text(text, encoding="utf-8")
        group = "2024-05-02_setup-a" if role == "calibration" else ""
        add_data(record, [str(raw / name)], role, item, group)
    record = scan(record.folder)
    record.metadata = {
        **template(record.title),
        "description": "Made-up files that show how a record is reviewed. Do not upload.",
        "creators": [{"name": "Example, Person", "affiliation": "Example University"}],
        "keywords": ["example"],
    }
    refresh_metadata_item(record)
    record.save()
    return records
