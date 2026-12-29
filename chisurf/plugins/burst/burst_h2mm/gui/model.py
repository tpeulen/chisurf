"""Toolkit-free settings and result model behind the emtk H2MM app (card H0).

Holds the burst folder, every setting that goes into
:class:`~..api.models.H2mmSettings`, the detector-to-stream assignment, and the result of the last fit
(``result``, ``bundle`` and the bootstrap ``uncertainty``). The actions run on a snapshot of this model through
:class:`chisurf.emtk.jobs.SnapshotJob`; the numerical work is the unchanged :func:`..backend.services.run_analysis`.

Nothing here imports Qt or emtk.
"""

from __future__ import annotations

import copy
import json
import pathlib
import threading
from typing import Any, Callable

from tttrlib import ranges_to_inclusive

from chisurf.core.fluorescence.detector_names import ACCEPTOR, DONOR, detector_of_role
from chisurf.core.fluorescence.excitation import WindowsPreflightMixin, format_ranges
from chisurf.plugins.core.pto_inspector.core import RunPickerMixin

from ..api.models import H2mmSettings, StreamSettings

#: Bump in the same change that alters what this tool computes, so results written by the previous version stop
#: reading as current.
ALGORITHM_VERSION = 1

#: Engines and decoders offered, in the order the choices list them.
ENGINES = [
    ("Fast EM (float32)", "em-float32"),
    ("Exact EM (float64)", "em"),
    ("Neural surrogate", "neural"),
]
DECODERS = [("Viterbi", "viterbi"), ("Jitter", "jitter"), ("FFBS", "ffbs")]
CRITERIA = ["bic", "icl"]
#: The entry of a detector choice that is left empty.
NO_AEX = "(none)"

#: Fields saved to and loaded from a settings file.
SETTING_FIELDS = (
    "donor",
    "acceptor",
    "aex",
    "min_states",
    "max_states",
    "criterion",
    "patience",
    "engine",
    "restarts",
    "seed",
    "max_iter",
    "min_photons",
    "time_scale",
    "fold_alternation",
    "divisors",
    "decoder",
    "decoder_seed",
    "write_state_tttr",
    "state_tttr_ptu",
    "state_tttr_sidecar",
)


def parse_channels(text: str) -> list[int]:
    """``"0, 8"`` -> ``[0, 8]`` (empty or malformed parts are ignored)."""
    out: list[int] = []
    for part in str(text).replace(";", ",").split(","):
        part = part.strip()
        if part.lstrip("-").isdigit():
            out.append(int(part))
    return out


class H2mmViewModel(WindowsPreflightMixin, RunPickerMixin):
    """State and actions of the photon-by-photon HMM tool (no GUI toolkit).

    The excitation-window pre-flight (:class:`WindowsPreflightMixin`) holds the stream detectors'
    micro-time gates against the excitation pulses of the measurements a fit reads; *Use detected
    windows* takes the detected gates into the detector definition (the burst table does not
    depend on them: the next fit reproduces the analysis with them).
    """

    def __init__(self) -> None:
        self._observers: list[Callable[[str], None]] = []
        self._cancel = threading.Event()
        #: Burst folder (``.bur`` tables, the photons they name beside them) or a measurement ``.pto``.
        self.data_folder: str = ""
        # The detector definition (edited by the shared detector editor) and which of its
        # detectors is the donor, acceptor and (optional) acceptor-excitation stream.
        self.setup: dict = {
            "detectors": {
                DONOR: {
                    "chs": [0, 8],
                    "micro_time_ranges": [],
                    "g_factor": 1.0,
                    "l1": 0.0,
                    "l2": 0.0,
                },
                ACCEPTOR: {
                    "chs": [1, 9],
                    "micro_time_ranges": [],
                    "g_factor": 1.0,
                    "l1": 0.0,
                    "l2": 0.0,
                },
            },
            "windows": {},
            "tttr_reading": {
                "file_type": "SPC-130",
                "macro_time_resolution": 0.0,
                "micro_time_resolution": 0.0,
                "micro_time_binning": 1,
            },
        }
        self.donor: str = DONOR
        self.acceptor: str = ACCEPTOR
        self.aex: str = NO_AEX
        # Model selection
        self.min_states: int = 1
        self.max_states: int = 3
        self.criterion: str = "bic"
        self.patience: int = 1  # -1 = off (scan all)
        # Optimisation
        self.engine: str = "em-float32"
        self.restarts: int = 2
        self.seed: int = 0
        self.max_iter: int = 500
        self.min_photons: int = 5
        self.time_scale: int = 1
        self.fold_alternation: bool = True
        self.divisors: int = 1
        self.decoder: str = "viterbi"
        self.decoder_seed: int = 0
        self.write_state_tttr: bool = False
        self.state_tttr_ptu: bool = True
        self.state_tttr_sidecar: bool = True
        # Outcome of the last run
        self.scans: list = []  # likelihood profiles
        self.nav_burst: int = 0  # burst shown in the state-path plot
        self.dynamic_only: bool = False
        self.fingerprint: str = ""  # of the inputs + settings the shown fit was computed from
        self.result: Any = None  # H2mmResult summary
        self.bundle: Any = None  # H2mmAnalysisBundle (analysis, data, settings)
        self.uncertainty: Any = None
        self.status_text: str = "Pick a burst run, then press Run."
        self.running: bool = False
        #: The excitation-window pre-flight of the last fit (the first measurement with a finding).
        self.windows_check = None

    # -- observers ------------------------------------------------------------------------------------------- #
    def notify(self, event: str = "updated") -> None:
        for observer in list(self._observers):
            observer(event)

    # -- derived --------------------------------------------------------------------------------------------- #
    @property
    def analysis(self):
        """The in-memory ``H2mmAnalysis`` of the last fit (``None`` before one)."""
        return getattr(self.bundle, "analysis", None)

    # -- detector setup ---------------------------------------------------------------------------------------- #
    def detector_names(self) -> list[str]:
        """Names of the defined detectors (the donor and acceptor choices)."""
        return list(self.setup.get("detectors", {}))

    def acceptor_options(self) -> list[str]:
        """The acceptor choices; none is one of them while the setup has a donor only."""
        names = self.detector_names()
        return names if self.acceptor in names else [self.acceptor, *names]

    def aex_options(self) -> list[str]:
        """The acceptor-excitation choices: no third stream, or one of the detectors."""
        return [NO_AEX, *self.detector_names()]

    @property
    def file_type(self) -> str:
        """Container type from the detector definition's reading routine."""
        return str((self.setup.get("tttr_reading") or {}).get("file_type", "SPC-130"))

    def set_setup(self, settings: dict) -> None:
        """Take a new detector definition (the editor calls this on every change); keep the stream choices valid."""
        self.setup = copy.deepcopy(settings)
        names = self.detector_names()
        if self.donor not in names:
            self.donor = detector_of_role(names, "donor") or (names[0] if names else "")
        if self.acceptor not in names:
            # one detector is no pair: never the donor a second time
            self.acceptor = detector_of_role(names, "acceptor") or next(
                (n for n in names if n != self.donor), NO_AEX
            )
        if self.aex not in names:
            self.aex = NO_AEX
        self.notify("setup")

    def _stream(self, name: str) -> StreamSettings:
        info = (self.setup.get("detectors") or {}).get(name, {})
        return StreamSettings(
            name=name or "stream",
            channels=[int(c) for c in info.get("chs", [])],
            # the setup's gates are [start, stop); a stream's ranges inclusive
            micro_time_ranges=ranges_to_inclusive(info.get("micro_time_ranges")),
        )

    def streams(self) -> list[StreamSettings]:
        """Donor, acceptor and optional acceptor-excitation stream."""
        streams = [self._stream(self.donor), self._stream(self.acceptor)]
        if self.aex and self.aex != NO_AEX and self.aex in self.setup.get("detectors", {}):
            streams.append(self._stream(self.aex))
        return streams

    # -- the excitation windows against the data (the shared pre-flight) ---------------------- #
    def preflight_setup(self) -> dict:
        """The detectors the fit reads as streams, with the setup's detectors that share their
        routing channels (PIE's prompt/delayed split of one detector), in the setup's own gates."""
        from chisurf.core.fluorescence.burst.streams import preflight_detectors

        detectors = self.setup.get("detectors") or {}
        streams = {
            s.name: (s.channels, s.micro_time_ranges) for s in self.streams() if s.name in detectors
        }
        return {
            "detectors": preflight_detectors(streams, detectors),
            "tttr_reading": copy.deepcopy(self.setup.get("tttr_reading") or {}),
        }

    def take_preflight_setup(self, setup: dict) -> None:
        """The user took the detected gates: they become the detectors' gates of the next fit."""
        full = copy.deepcopy(self.setup)
        detectors = full.setdefault("detectors", {})
        for name, det in (setup.get("detectors") or {}).items():
            if name in detectors:
                detectors[name]["micro_time_ranges"] = copy.deepcopy(det.get("micro_time_ranges"))
        self.set_setup(full)
        self.status_text = (
            "Detector gates from the data: "
            + format_ranges(
                {
                    n: d["micro_time_ranges"]
                    for n, d in (setup.get("detectors") or {}).items()
                    if d.get("micro_time_ranges")
                }
            )
            + ". Press Run."
        )
        self.notify("detected_windows")

    def check_windows(self, tttrs) -> str | None:
        """Check the stream gates against every measurement in *tttrs*; keep the first finding
        and return its line (``None``: the gates hold the pulses, or nothing is gated)."""
        self.windows_check = None
        detectors = self.preflight_setup()["detectors"]
        if not any(d.get("micro_time_ranges") for d in detectors.values()):
            return None
        for key, tttr in dict(tttrs or {}).items():
            message = self.run_windows_preflight(tttr)
            if message:
                return message if len(tttrs) == 1 else f"{pathlib.Path(str(key)).name}: {message}"
        return None

    def build_settings(self) -> H2mmSettings:
        """The backend settings these fields describe (what ``H2mmTool._gather_settings`` builds from its widgets)."""
        from tttrlib import setup_micro_time_resolution

        width = setup_micro_time_resolution(self.setup)
        return H2mmSettings(
            streams=self.streams(),
            micro_time_resolution_ps=width * 1e12 if width else None,
            min_states=int(self.min_states),
            max_states=max(int(self.max_states), int(self.min_states)),
            criterion=self.criterion,
            n_restarts=int(self.restarts),
            seed=int(self.seed),
            max_iter=int(self.max_iter),
            min_photons=int(self.min_photons),
            time_scale=int(self.time_scale),
            fold_alternation=bool(self.fold_alternation),
            divisors=int(self.divisors),
            file_type=self.file_type,
            engine=self.engine or "em",
            decoder=self.decoder or "viterbi",
            decoder_seed=int(self.decoder_seed),
            write_state_tttr=bool(self.write_state_tttr),
            state_tttr_ptu=bool(self.state_tttr_ptu),
            state_tttr_sidecar=bool(self.state_tttr_sidecar),
            patience=None if int(self.patience) < 0 else int(self.patience),
        )

    def nav_bursts(self) -> list[int]:
        """Bursts the state-path plot can show: all of them, or only the dynamic ones."""
        ana = self.analysis
        if ana is None or self.bundle is None or self.bundle.data is None:
            return []
        if self.dynamic_only:
            dyn = [int(t.burst) for t in ana.transitions]
            dyn = sorted(set(dyn))
            if dyn:
                return dyn
        return list(range(int(self.bundle.data.n_bursts)))

    def rate_rows(self) -> list[dict]:
        """Rows of the rate table: every transition i -> j with its rate and mean waiting time (empty before a fit).

        A rate below :func:`.result_view.rate_bound` (less than one event in the time spent in state i; the EM floor among
        them) was not measured: it is listed as the bound ``< bound`` (waiting time ``> 1/bound``), never as a number
        that reads like a result.
        """
        import numpy as np

        from . import result_view

        rates = result_view.rate_matrix(self.analysis)
        if rates is None:
            return []
        bound = result_view.rate_bound(self.analysis)
        unresolved = result_view.rates_unresolved(self.analysis, rates)
        rows = []
        for i in range(rates.shape[0]):
            for j in range(rates.shape[0]):
                if i == j:
                    continue
                k = float(rates[i, j])
                if unresolved[i, j]:
                    rate, time = f"< {bound[i]:.2g}", f"> {1e3 / bound[i]:.3g}"
                else:
                    wait = (1e3 / k) if np.isfinite(k) and k > 0 else float("nan")
                    rate, time = (f"{k:.1f}" if abs(k) >= 10 else f"{k:.3g}"), f"{wait:.3g}"
                rows.append({"transition": f"S{i} -> S{j}", "rate": rate, "time": time})
        return rows

    def state_rows(self) -> list[dict]:
        """Rows of the state table: E and occupancy per state (empty before a fit)."""
        ana = self.analysis
        if ana is None:
            return []
        from . import result_view

        pops = result_view.occupancy(ana)
        return [
            {"state": f"S{i}", "efficiency": f"{float(e):.3f}", "population": f"{float(p):.3f}"}
            for i, (e, p) in enumerate(zip(ana.fret, pops))
        ]

    run_picker_attr = "data_folder"

    def set_run(self, address) -> None:
        """Take the burst run (or legacy folder) *address*; a fit of another one goes."""
        address = str(address)
        changed = address != self.input_path()
        self.data_folder, self.run_path = address, ""
        if changed:
            self._drop_fit()
        self.notify("data_folder")

    def select_run(self, row) -> None:
        """Take the run picked in the Runs table; a fit of the one before goes."""
        before = self.input_path()
        super().select_run(row)
        if self.input_path() != before:
            self._drop_fit()

    def _drop_fit(self) -> None:
        """Forget the fit on show: it is not of the bursts the step has now."""
        had = self.result is not None
        self.result = self.bundle = self.uncertainty = self.windows_check = None
        self.scans, self.nav_burst, self.fingerprint = [], 0, ""
        self.status_text = "Press Run: these bursts have not been fitted yet." if had else "Ready"

    def input_path(self) -> str:
        """What the fit reads: the run chosen in the Runs table, else the data folder.

        A run only counts while it belongs to the container the data field names,
        so pointing the field somewhere else is not undone by an earlier choice.
        """
        from chisurf.plugins.core.formats.analysis_path import split_container_path

        if (
            self.run_path
            and split_container_path(self.run_path)[0] == split_container_path(self.data_folder)[0]
        ):
            return self.run_path
        return str(self.data_folder)

    def container_path(self) -> str:
        """The ``.pto`` behind :meth:`input_path`, or ``""`` when the input is a folder."""
        from chisurf.plugins.core.formats.analysis_path import split_container_path

        container, _run = split_container_path(self.input_path())
        return str(container) if container is not None else ""

    def can_run(self) -> str:
        """Why Run is unavailable (empty when it is available); it names the missing folder."""
        if not self.data_folder or not (
            pathlib.Path(self.data_folder).is_dir() or self.container_path()
        ):
            return "Pick a burst run in the Input section first."
        if not self._stream(self.donor).channels or not self._stream(self.acceptor).channels:
            return "Define the donor and the acceptor detector (routing channels) first."
        if self.donor == self.acceptor:
            return "Choose two different detectors for the donor and the acceptor."
        return ""

    # -- actions (run on a snapshot through SnapshotJob) ------------------------------------------------------ #
    def input_files(self) -> list:
        """Everything the fit reads: the burst tables and the raw photons they name."""
        from chisurf.plugins.core.formats.fluorescence.burst_manifest import source_inputs

        if not self.data_folder:
            return []
        if self.container_path():
            return [pathlib.Path(self.container_path())]
        tables = sorted(pathlib.Path(self.data_folder).glob("**/*.bur"))
        return tables + list(source_inputs(self.data_folder))

    def analysis_fingerprint(self, settings) -> str:
        """Fingerprint of the inputs, the settings, the read context and the code."""
        from chisurf.core.runtime import analysis_cache

        return analysis_cache.fingerprint(
            self.input_files(),
            {"settings": settings, "_read_context": analysis_cache.photon_read_context()},
            extra=analysis_cache.algorithm_tag("h2mm", ALGORITHM_VERSION, "tttrlib"),
        )

    def compute(self, force: bool = False) -> None:
        """Fit every state count of the scan (the work of ``H2mmTool._fit_worker``); raises on a stop or an error.

        A fit whose burst files and settings are identical to the one shown is kept (Run says so); ``force`` refits
        (Restart). The restarts are seeded, so a forced refit reproduces the answer; change the seed to resample.
        """
        from ..backend.services import run_analysis, write_result_tables

        problem = self.can_run()
        if problem:
            raise ValueError(problem)
        settings = self.build_settings()
        fingerprint = self.analysis_fingerprint(settings)
        if not force and self.result is not None and fingerprint == self.fingerprint:
            self.status_text = "Unchanged - kept the previous H2MM fit (Restart refits it)."
            self.notify("unchanged")
            return

        def progress(done, total, fits):
            if self._cancel.is_set():
                raise InterruptedError("The H2MM fit was stopped.")
            self.status_text = f"Fitting ... {int(done)}/{total} state counts done"
            self.notify("progress")

        result, bundle = run_analysis(
            settings, analysis_folder=self.input_path(), progress=progress, window_check=False
        )
        message = self.check_windows(bundle.tttrs)
        if message:
            result.warnings = [message]
        if getattr(settings, "write_photons", True):
            try:
                # The run is recorded in the measurement's container -- the per-burst states,
                # dwells, photon states and state decays -- and nowhere else; loose tables are an
                # explicit export (export_tables).
                write_result_tables(result, bundle, pathlib.Path(self.input_path() or "."))
            except Exception as exc:  # disk / permission path: the fit itself succeeded
                self.status_text = f"Fitted, but the tables could not be written: {exc}"
        self.result, self.bundle, self.uncertainty, self.scans = result, bundle, None, []
        self.fingerprint = fingerprint
        self.nav_burst = 0
        seed = (result.settings_applied or {}).get("seed")
        self.status_text = (
            f"Selected {result.n_states} states ({result.criterion.upper()}) from {result.n_bursts} bursts / "
            f"{result.n_photons} photons" + (f" (seed {seed})" if seed is not None else "")
        )
        if result.posterior_populations:
            self.status_text += " - occupancy " + ", ".join(
                f"{x:.3f}" for x in result.posterior_populations
            )
        if warning := result.convergence_warning():
            self.status_text += f" - {warning}"
        if message:
            self.status_text += " - see the excitation-window check under Data"
        self.notify("result")

    def restart(self) -> None:
        """Refit even when nothing changed."""
        self.compute(force=True)

    def bootstrap(self, n_boot: int = 20) -> None:
        """Bootstrap the selected model over bursts."""
        from ..core.analysis import bootstrap_uncertainty

        if self.bundle is None:
            raise ValueError("Run a fit before estimating uncertainty.")
        ana, data, settings = self.bundle.analysis, self.bundle.data, self.bundle.settings

        def progress(done, total):
            if self._cancel.is_set():
                raise InterruptedError("The bootstrap was stopped.")
            self.status_text = f"Bootstrapping ... {int(done)}/{int(total)} resamples"
            self.notify("progress")

        unc = bootstrap_uncertainty(
            data,
            int(ana.best.n_states),
            n_boot=n_boot,
            engine=getattr(settings, "engine", "em"),
            n_restarts=1,
            max_iter=300,
            donor_streams=getattr(ana, "donor_streams", (0,)),
            acceptor_streams=getattr(ana, "acceptor_streams", (1,)),
            aex_streams=getattr(ana, "aex_streams", None),
            progress=progress,
        )
        self.uncertainty = unc
        self.status_text = f"Uncertainty from {unc.n_boot} bootstrap resamples ({unc.ci[0]:.0f}-{unc.ci[1]:.0f}% CI)"
        self.notify("uncertainty")

    def ll_scan(self, n_points: int = 25) -> None:
        """Profile the log-likelihood of every state's E (and S)."""
        from ..core.analysis import profile_likelihood

        if self.bundle is None:
            raise ValueError("Run a fit before the likelihood scan.")
        ana, data = self.bundle.analysis, self.bundle.data

        def progress(done, total):
            if self._cancel.is_set():
                raise InterruptedError("The likelihood scan was stopped.")
            self.status_text = f"Likelihood scan ... {int(done)}/{int(total)} evaluations"
            self.notify("progress")

        scans = profile_likelihood(
            data,
            ana.best.model,
            donor_streams=getattr(ana, "donor_streams", (0,)),
            acceptor_streams=getattr(ana, "acceptor_streams", (1,)),
            aex_streams=getattr(ana, "aex_streams", None),
            n_points=n_points,
            progress=progress,
        )
        self.scans = list(scans or [])
        self.status_text = (
            f"Likelihood scan: {len(self.scans)} parameter profiles"
            if self.scans
            else "Likelihood scan: nothing to profile"
        )
        self.notify("scans")

    def dwell_table(self):
        """The per-dwell table of the shown fit (what ``h2mm_dwells.csv`` holds), or ``None``."""
        bundle = self.bundle
        meta = getattr(bundle, "meta", None)
        if bundle is None or meta is None:
            return None
        from ..core.decays import colour_groups
        from ..core.export import build_dwell_table

        ana = bundle.analysis
        micro_ns = getattr(bundle, "micro_time_ns", None)
        return build_dwell_table(
            bundle.data,
            meta,
            ana.dwells,
            ana.base_time_s,
            stream_groups=colour_groups(ana, bundle.settings),
            micro_time_ns=(micro_ns or None),
        )

    def export_tables(self, path: str | pathlib.Path) -> list[str]:
        """Write the fit's files -- the summary (*path*, ``h2mm_result.json``) and, beside it, the
        per-photon, burst, dwell and state-decay tables -- into the folder of *path*; returns the
        paths written. The run's container already holds the per-burst states and dwells."""
        from ..backend.services import write_result_tables

        if self.result is None or self.bundle is None:
            raise ValueError("No fit to export: run a fit first.")
        before = dict(self.result.output_paths)
        folder = pathlib.Path(path).parent
        write_result_tables(self.result, self.bundle, folder, files=True, containers=False)
        return [str(v) for k, v in self.result.output_paths.items() if before.get(k) != v]

    def export_dwells(self, path: str | pathlib.Path) -> int:
        """Write the dwell table as CSV; returns the number of dwells."""
        from chisurf.core.datastore import row_count, write_csv_table

        table = self.dwell_table()
        if table is None or row_count(table) == 0:
            raise ValueError("No dwells to export: run a fit first.")
        write_csv_table(pathlib.Path(path), table, delimiter=",")
        return int(row_count(table))

    def apply_workflow_context(self, context: dict) -> None:
        """Apply a burst-workflow context: the bursts (a run of a measurement container, or a legacy
        folder) and the detector definition."""
        from chisurf.plugins.burst.workspace_io import is_burst_source

        folder = context.get("burst_folder") or context.get("analysis_folder")
        if folder and is_burst_source(folder):
            self.set_run(folder)
        channel_settings = context.get("channel_settings") or {}
        if channel_settings.get("detectors"):
            self.set_setup(channel_settings)
        else:
            file_type = (channel_settings.get("tttr_reading") or {}).get("file_type")
            if file_type:
                self.setup.setdefault("tttr_reading", {})["file_type"] = file_type
        self.notify("context")

    def stop(self) -> None:
        """Ask a running fit to stop at its next progress checkpoint."""
        self._cancel.set()

    # -- settings file ---------------------------------------------------------------------------------------- #
    def settings_dict(self) -> dict[str, Any]:
        return {name: getattr(self, name) for name in SETTING_FIELDS}

    def save_settings(self, path: str | pathlib.Path) -> None:
        # The schema makes the file a setup row the workspace hands back to this tool.
        # The donor and the acceptor are names of detectors: the file carries their definition.
        data = {
            "schema": "chisurf.tool/burst_h2mm/1",
            **self.settings_dict(),
            "channel_settings": self.setup,
        }
        pathlib.Path(path).write_text(json.dumps(data, indent=2), encoding="utf-8")

    def load_settings(self, path: str | pathlib.Path) -> None:
        data = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
        if (data.get("channel_settings") or {}).get("detectors"):  # not in older files
            self.set_setup(data["channel_settings"])
        for name in SETTING_FIELDS:
            if name in data:
                setattr(self, name, type(getattr(self, name))(data[name]))
        self.notify("settings")
