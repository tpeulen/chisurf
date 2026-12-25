"""A burst run of the simulated µs-ALEX measurement (``alex_suite.demo``), made headlessly.

The demo stream is converted (alternation folded into the micro time), searched with the default
burst search into its container, and returned as the run address with its detector setup -- the
input every burst variance / cleanup / PDA test needs, without the window.
"""

from __future__ import annotations

from pathlib import Path


def demo_run(folder: Path) -> tuple[str, dict]:
    """Write the demo into *folder*, convert and search it; return ``(run, setup)``."""
    from chisurf.core.fluorescence.burst.streams import gates_record
    from chisurf.plugins.burst.alex_suite.api.convert import detect_and_convert
    from chisurf.plugins.burst.alex_suite.demo import make_demo
    from chisurf.plugins.burst.alex_suite.gui.alternation_model import build_setup
    from chisurf.plugins.burst.burst_selection.api.contract import analysis_request_from_payload
    from chisurf.plugins.burst.burst_selection.api.selection import analyze_request
    from chisurf.plugins.burst.burst_selection.api.serialization import settings_from_dict
    from chisurf.plugins.core.formats.pto import Measurement

    folder = Path(folder)
    stream = make_demo(folder)
    outcome = detect_and_convert([stream], out_dir=folder)
    setup = build_setup(
        outcome["windows"],
        outcome["donor_channels"],
        outcome["acceptor_channels"],
        outcome["period"],
    )
    pto = Path(outcome["converted"][0])
    request = analysis_request_from_payload(
        {
            "files": [str(pto)],
            "filetype": "PTO",
            "windows": gates_record(setup["detectors"], None, setup["windows"]),
            "detectors": setup["detectors"],
            "settings": settings_from_dict({}),
            "output_dir": None,
            "legacy_output": False,
        }
    )
    analyze_request(request)
    with Measurement.open(pto, writable=False) as m:
        names = [
            str(m.provenance(a.uid).get("name", ""))
            for a in m.artifacts()
            if m.provenance(a.uid).get("kind") == "burst_table"
        ]
    run = next(n.split("/bi4_bur/")[0] for n in names if "/bi4_bur/" in n)
    return f"{pto}/{run}", setup
