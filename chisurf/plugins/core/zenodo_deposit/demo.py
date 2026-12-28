"""A small record of made-up files, to learn the deposit tool without data of one's own."""

from __future__ import annotations

from pathlib import Path

#: The example's record name: its folder, its archive and its row in the list.
RECORD = "example-record"

_FILES = {
    "measurement": ("2024-05-02_buffer", "run-0001.txt", "time_ms,counts\n0,12\n1,15\n2,11\n"),
    "calibration": ("water", "irf-0001.txt", "channel,counts\n0,3\n1,250\n2,41\n"),
}


def example_records(folder: str | Path | None = None) -> Path:
    """Write the example record into *folder* and return the folder that holds it.

    Parameters
    ----------
    folder : path, optional
        The records folder; the examples folder of the settings when left out.

    Returns
    -------
    pathlib.Path
        The records folder with one record: a measurement, a calibration and the Zenodo
        metadata, nothing of it approved yet. An example that exists already is kept,
        with the decisions made in it.
    """
    from mmfdb.deposit import refresh_metadata_item, scan
    from mmfdb.deposit.compose import add_data, new_record, template

    if folder is None:
        from chisurf.core.settings import get_path

        folder = get_path("settings") / "demos" / "zenodo_deposit"
    root = Path(folder)
    records = root / "records"
    if (records / RECORD).is_dir():
        return records
    raw = root / "files"
    raw.mkdir(parents=True, exist_ok=True)
    records.mkdir(parents=True, exist_ok=True)
    record = new_record(str(records), RECORD, "Example record: two made-up files")
    for role, (item, name, text) in _FILES.items():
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
