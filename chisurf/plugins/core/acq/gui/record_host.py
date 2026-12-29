"""What the Record model's mixins read and call on the model they are mixed into (types only).

Every mixin of :class:`~chisurf.plugins.core.acq.gui.record_app.RecordModel` uses state and
actions that the model or another mixin owns. :class:`RecordHost` declares that seam once, for
the type checker; at runtime it is plain ``object``, so it adds no attribute, no default and no
import.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import threading
    from pathlib import Path
    from typing import Any

    from chisurf.plugins.core.acq.gui.user_modes import UserMode
    from chisurf.plugins.core.acq.live.average_power import PowerBook
    from chisurf.plugins.core.acq.live.laser import LaserBackend
    from chisurf.plugins.core.acq.live.points import PiScanner, PointSequence
    from chisurf.plugins.core.acq.live.realism import Realism
    from chisurf.plugins.core.acq.live.scanner import ScanSettings
    from chisurf.plugins.core.acq.live.session import RecordSession
    from chisurf.plugins.core.acq.live.setups import BurstParameters, Experiment

    class RecordHost:
        """The Record model as its mixins see it."""

        # -- the form (RecordModel) --------------------------------------------------------------
        output_dir: Path
        source_kind: str
        mode: str
        advanced: bool
        run_name: str
        stop_after: bool
        duration_s: float
        operator_name: str
        project_name: str
        recording_store: str
        min_photons: int
        window_photons: int
        window_time_ms: float
        burst_algorithm: str
        burst_significance: float
        sim_e_low: float
        sim_e_high: float
        sim_s: float
        sim_concentration: float
        sim_seed: int
        img_beads: int
        img_tau_1_ns: float
        img_tau_2_ns: float
        img_brightness: float
        #: the Scan panel's raster (``RecordModel.set_scan`` writes every ``scan_`` field)
        scan_area_x_um: float
        scan_area_y_um: float
        scan_x0_um: float
        scan_y0_um: float
        # -- the run (RecordModel) ---------------------------------------------------------------
        session: RecordSession | None
        snapshot: dict[str, Any] | None
        saved_path: Path | None
        recorded_paths: list[Path]
        _registered: bool
        archive_directory: str | None
        #: windows that replace the Experiment setup's (from the laser or from a measurement)
        window_override: dict | None
        # -- the hardware: phacq devices (no stubs), a laser backend, the piezo stage ------------
        device: Any
        device_index: str
        device_values: dict[str, Any]
        shutters: Any
        laser: LaserBackend | None
        laser_program: dict
        laser_applied: bool
        _emission_on: bool
        connecting: bool
        _connect_thread: threading.Thread | None
        scanner: PiScanner | None
        scanner_section: dict | None
        scanner_text: str
        # -- the picked points and the image they are on (ScanPointsMixin) -----------------------
        points: list[dict]
        points_text: str
        molecules: dict[int, Any]
        autopick_max: int
        sequence: PointSequence | None
        _sequence_finished: bool
        _run_tags: dict
        image_scan: ScanSettings | None
        image_ptu: Path | None
        image_uid: str

        @property
        def ui(self) -> UserMode: ...
        @property
        def busy(self) -> bool: ...
        @property
        def running(self) -> bool: ...
        @property
        def points_running(self) -> bool: ...
        @property
        def survey_active(self) -> bool: ...
        @property
        def laser_connected(self) -> bool: ...
        @property
        def sync_offset_ps(self) -> float: ...
        @property
        def power_book(self) -> PowerBook: ...

        def start(self) -> bool: ...
        def stop(self) -> bool: ...
        def poll(self, force: bool = False) -> None: ...
        def make_experiment(self, n_micro: int, micro_res_s: float | None = None) -> Experiment: ...
        def burst_parameters(self) -> BurstParameters: ...
        def realism(self) -> Realism: ...
        def _set_realism(self, realism: Realism) -> None: ...
        def set_scan(self, scan: Any) -> None: ...
        def scan_settings(self) -> ScanSettings: ...
        def setup_editor_setup(self) -> dict | None: ...
        def count_rate_rows(self) -> list[dict]: ...
        def strip_rates(self) -> list[tuple[str, float]]: ...
        def run_header_tags(self) -> dict: ...
        def _run_settings(self) -> dict | None: ...
        def _run_shutters(self, start: bool) -> None: ...
        def _shutters_at_start(self) -> None: ...
        def _shutters_at_end(self) -> None: ...
        def operator_block_text(self) -> str: ...
        def colour_name(self, name: str) -> str | None: ...
        def curve_colour(self, name: str, default: Any) -> Any: ...
        def chosen_colour(self, name: str, default: Any) -> Any: ...

        def connect_device(self) -> bool: ...
        def update_device_parameter(self, key: str, value: Any) -> Any: ...
        def _device_form_from_device(self) -> None: ...
        def _clock(self) -> tuple[int, float]: ...
        def laser_off(self, user: bool = False) -> None: ...
        def laser_emission_on(self) -> bool: ...
        def apply_laser_program(self) -> bool: ...
        def set_shutter(self, name: str, open_: bool) -> bool: ...
        def request_power_target(self, value: Any) -> bool: ...
        def calculate_diode_offset(self, exclude_slot: Any) -> float: ...
        def _power_label(self, head: Any) -> str: ...

        def connect_scanner(self, section: dict | None = None) -> bool: ...
        def _scanner_form_from_device(self) -> None: ...
        def find_molecules(self) -> tuple[list[tuple[float, float, float]], int]: ...
        def add_point(
            self, x_um: float, y_um: float, origin: str = "click", brightness: float | None = None
        ) -> dict: ...
        def clear_points(self) -> None: ...
        def measure_points(self) -> bool: ...
else:
    RecordHost = object

__all__ = ["RecordHost"]
