"""The example the burst tools share: a small burst run whose answer is known.

:func:`build` writes ``m000.spc`` (Becker & Hickl SPC-130, 12.5 ns macro-time ticks, donor on routing
channel 0, acceptor on channel 1) and its burst table: 60 bursts of 120 photons. Of the bursts
that do not change, one half have 15 % of their photons on the acceptor detector and the other half 80 %; every fourth burst switches between
the two levels in its middle. A tool that looks for changes within a burst (BVA, 2CDE, H2MM) must therefore
pick out that quarter, and an efficiency histogram shows the two levels. Nothing here is a measurement.

:func:`burst_run` puts it into the Datasets workspace as a measurement and its burst run: the
"Load example" of an Input section (``accepts[].from_workspace.example`` of a manifest).
"""

from __future__ import annotations

import pathlib

import numpy as np

TICK = 12.5e-9

#: Donor excitation in the first half of the micro-time range, acceptor excitation in the second.
PIE_WINDOWS = {"prompt": [0, 2048], "delayed": [2048, 4096]}


def build(
    root: pathlib.Path,
    n_bursts: int = 60,
    photons: int = 120,
    seed: int = 3,
    acceptor_excitation: float = 0.0,
) -> pathlib.Path:
    """Write the measurement and its burst table under *root*; return the analysis folder.

    With *acceptor_excitation*, this fraction of the photons is acceptor emission after acceptor
    excitation, in the second half of the micro-time range (:data:`PIE_WINDOWS`).
    """
    import tttrlib

    rng = np.random.default_rng(seed)
    macro: list[int] = []
    chan: list[int] = []
    micro: list[int] = []
    rows: list[tuple[int, int]] = []
    t = 0
    for b in range(n_bursts):
        start = len(macro)
        dynamic = b % 4 == 3
        low, high = (0.15, 0.8) if b % 2 else (0.8, 0.15)
        for k in range(photons):
            t += int(rng.exponential(800.0)) + 1  # ~100 kHz in 12.5 ns ticks
            p_acc = (low if k < photons // 2 else high) if dynamic else low
            macro.append(t)
            chan.append(1 if rng.random() < p_acc else 0)
            direct = acceptor_excitation > 0 and rng.random() < acceptor_excitation
            micro.append(2500 if direct else 0)
            if direct:
                chan[-1] = 1
        rows.append((start, len(macro) - 1))
        t += 40_000_000  # 0.5 s between bursts
    data = tttrlib.TTTR()
    data.append_events(
        np.asarray(macro, np.uint64),
        np.asarray(micro, np.uint16),
        np.asarray(chan, np.int8),
        np.zeros(len(macro), np.int8),
        False,
        0,
    )
    data.header.set_macro_time_resolution(TICK)
    root.mkdir(parents=True, exist_ok=True)
    data.write(str(root / "m000.spc"))

    folder = root / "burstwise"
    (folder / "bi4_bur").mkdir(parents=True, exist_ok=True)
    channels = np.asarray(chan)
    # The column names of the Paris format, which other programs read.
    counts = "Number of Photons (green)\tNumber of Photons (red)"  # nomenclature: ok
    lines = [f"First Photon\tLast Photon\t{counts}\tFirst File"]
    for first, last in rows:
        red = int(np.sum(channels[first : last + 1] == 1))
        lines += ["0\t0\t0\t0\t", f"{first}\t{last}\t{last - first + 1 - red}\t{red}\tm000.spc"]
    lines.append(
        "0\t0\t0\t0\t"
    )  # the format ends in a zero row; without it the grid is not recognised
    (folder / "bi4_bur" / "m000.bur").write_text("\n".join(lines), encoding="utf-8")
    return folder


def example_folder() -> pathlib.Path:
    """Where the example measurement is kept: in the user's settings folder."""
    from chisurf.core.settings import get_path

    return get_path("settings") / "demos" / "burst_run"


def alex_measurement(folder: pathlib.Path) -> tuple[str, dict]:
    """Simulate a µs-ALEX measurement, convert it and search its bursts; ``(run, setup)``.

    The alternation of the simulated stream (``alex_suite.demo``) is folded into the micro time
    and the bursts are searched with the default settings, so the run holds donor-only,
    acceptor-only and doubly labelled molecules and its container records the detector setup.
    """
    from chisurf.core.fluorescence.burst.streams import gates_record
    from chisurf.plugins.burst.alex_suite.api.convert import detect_and_convert
    from chisurf.plugins.burst.alex_suite.demo import make_demo
    from chisurf.plugins.burst.alex_suite.gui.alternation_model import build_setup
    from chisurf.plugins.burst.burst_selection.api.contract import analysis_request_from_payload
    from chisurf.plugins.burst.burst_selection.api.selection import analyze_request
    from chisurf.plugins.burst.burst_selection.api.serialization import settings_from_dict
    from chisurf.plugins.core.formats.pto import Measurement

    folder = pathlib.Path(folder)
    stream = make_demo(folder)
    outcome = detect_and_convert([stream], out_dir=folder)
    setup = build_setup(
        outcome["windows"],
        outcome["donor_channels"],
        outcome["acceptor_channels"],
        outcome["period"],
    )
    pto = pathlib.Path(outcome["converted"][0])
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


def alex_run(folder: pathlib.Path | None = None) -> dict:
    """Add a simulated µs-ALEX measurement and its burst run to the workspace.

    For the steps that need the acceptor-excitation detector (stoichiometry) as well.
    """
    from chisurf.core.plugin.workspace_input import register_result
    from chisurf.core.settings import get_path

    root = (
        pathlib.Path(folder) if folder is not None else get_path("settings") / "demos" / "alex_run"
    )
    run, _setup = alex_measurement(root)
    stream = register_result(run.rsplit("/", 1)[0], kind="photons", name="example ALEX photons")
    dataset = register_result(run, kind="bursts", result_of=stream.unique_identifier)
    return {
        "datasets": [dataset.unique_identifier],
        "note": (
            "Example: the bursts of a simulated µs-ALEX measurement, with donor-only, acceptor-only "
            "and doubly labelled molecules."
        ),
    }


def burst_run(folder: pathlib.Path | None = None) -> dict:
    """Add the example measurement and its burst run to the workspace.

    Parameters
    ----------
    folder : pathlib.Path, optional
        Where the photon file is written; :func:`example_folder` by default.

    Returns
    -------
    dict
        ``datasets``: the uid of the burst run, for the tool to take; ``note``: what it holds.
    """
    from chisurf.core.plugin.workspace_input import register_result
    from chisurf.core.project.analysis import container_dir
    from chisurf.plugins.burst.burst_selection.api.io import write_container
    from chisurf.plugins.core.formats.classify import container_entries
    from chisurf.plugins.core.formats.fluorescence.burst import read_bur_file
    from chisurf.plugins.core.formats.fluorescence.burst_container import deinterleave_bursts

    analysis = build(pathlib.Path(folder) if folder is not None else example_folder())
    photons = analysis.parent / "m000.spc"
    stream = register_result(str(photons), kind="photons", name="example bursts")
    container = write_container(
        photons,
        deinterleave_bursts(read_bur_file(analysis / "bi4_bur" / "m000.bur")),
        parameters={"run": 1},
        out_dir=container_dir(stream.unique_identifier),
        run="runBursts#1",
        raw_data="sidecar",
    )
    address = next(a for kind, a in container_entries(container) if kind == "bursts")
    run = register_result(address, kind="bursts", result_of=stream.unique_identifier)
    return {
        "datasets": [run.unique_identifier],
        "note": (
            "Example: 60 simulated bursts at two FRET levels (15 % and 80 % acceptor photons); "
            "every fourth burst switches between them."
        ),
    }
