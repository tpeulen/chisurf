"""Data models for the Burst Selection API."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
from pathlib import Path
from typing import TYPE_CHECKING, Any


class BurstFilterMode(str, Enum):
    """Supported photon/burst filter modes."""

    COUNT_RATE = "count_rate"
    BURST = "burst"
    BOCPD = "bocpd"
    KALMAN = "kalman"
    CUSUM = "cusum"
    TTTRLIB = "tttrlib"
    LEE = "lee"


@dataclass
class CountRateFilterSettings:
    """Count-rate photon filter settings."""

    n_ph_max: int = 60
    time_window: float = 1e-3
    invert: bool = False


@dataclass
class BocpdFilterSettings:
    """BOCPD photon filter settings."""

    prior_count: float = 1.0
    prior_duration: float = 0.1
    changepoint_prob: float = 1e-5
    dt: float = 0.001


@dataclass
class KalmanFilterSettings:
    """Kalman photon filter settings."""

    q: float = 0.01
    r_scale: float = 0.1
    z_thresh: float = 3.0
    min_len: int = 2
    merge_gap: int = 5
    dt: float = 0.001


@dataclass
class CusumFilterSettings:
    """CUSUM/SPRT photon filter settings."""

    min_photons: int = 50
    background_rate: int = 2000
    sb_ratio: float = 30.0
    alpha: float = 0.05
    beta: float = 0.05


@dataclass
class DeltaMacroTimeFilterSettings:
    """Delta macro-time filter settings."""

    dT_min: float = 1e-4
    dT_max: float = 0.15
    dT_min_active: bool = False
    dT_max_active: bool = True


@dataclass
class LeeFilterSettings:
    """Lee-filtered inter-photon-time burst search (the legacy Paris burstwise search).

    ``m`` photons on each side of the filter window, ``s0`` and ``threshold`` in ms,
    ``plus_minus`` photons added on each side of a burst. The minimum number of
    photons (``BurstDetectionSettings.min_photons``) applies to the burst core.
    """

    m: int = 30
    s0: float = 10.0
    threshold: float = 0.1
    plus_minus: int = 7


@dataclass
class TttrlibSearchSettings:
    """Settings for a burst search selected from tttrlib's registry.

    Unlike the other filter settings, the parameters are not fixed fields: the
    algorithm and its parameters are whatever tttrlib advertises through
    ``TTTR.burst_search_algorithms()``. Keeping them as a free-form dict is what
    lets a new tttrlib algorithm work here — and in the generated GUI — without a
    code change. Anything left out of ``parameters`` takes the algorithm's
    registry default, so an empty dict is a valid, fully specified request.
    """

    algorithm: str = "sliding_window"
    parameters: dict[str, Any] = field(default_factory=dict)


@dataclass
class PhotonFilterSettings:
    """Photon pre-filter settings used before burst detection.

    The defaults are the Burst Selection window's: tttrlib's sliding-window search, photons
    closer than 0.15 ms, gaps of up to 3 photons filled.
    """

    #: ``None`` (a GUI/RPC caller with nothing set) is normalised to ``[]`` = all photons
    channels: list[int] | None = field(default_factory=list)
    microtime_ranges: list[tuple[int, int]] | None = field(default_factory=list)
    filter_active: bool = True
    used_filter: BurstFilterMode = BurstFilterMode.TTTRLIB
    count_rate_filter: CountRateFilterSettings = field(default_factory=CountRateFilterSettings)
    bocpd_filter: BocpdFilterSettings = field(default_factory=BocpdFilterSettings)
    kalman_filter: KalmanFilterSettings = field(default_factory=KalmanFilterSettings)
    cusum_filter: CusumFilterSettings = field(default_factory=CusumFilterSettings)
    tttrlib_search: TttrlibSearchSettings = field(default_factory=TttrlibSearchSettings)
    lee_filter: LeeFilterSettings = field(default_factory=LeeFilterSettings)
    delta_macro_time_filter: DeltaMacroTimeFilterSettings = field(
        default_factory=DeltaMacroTimeFilterSettings
    )
    invert_filter: bool = False
    max_gap: int = 3
    use_gap_fill: bool = True

    def __post_init__(self) -> None:
        """Normalize unset optional collections from GUI/RPC callers."""
        if self.channels is None:
            self.channels = []
        if self.microtime_ranges is None:
            self.microtime_ranges = []


@dataclass
class BurstDetectionSettings:
    """Burst search settings."""

    min_photons: int = 60
    photon_window: int = 10
    time_window: float = 1e-3


@dataclass
class GMMSettings:
    """Gaussian mixture model fitting settings."""

    covariance_type: str = "full"
    random_state: int = 42
    max_iter: int = 300
    n_init: int = 10
    tol: float = 1e-3
    max_components: int = 10
    reg_covar: float = 1e-6
    auto_components: bool = False


@dataclass
class AnalysisSettings:
    """Complete burst-selection analysis settings.

    Attributes
    ----------
    photon_filter : PhotonFilterSettings
        Photon filtering settings applied before burst detection.
    burst_detection : BurstDetectionSettings
        Burst search parameters.
    gmm : GMMSettings
        Optional Gaussian mixture model settings.
    output_formats : list of str
        Where the bursts go. There are two destinations and they are not a
        preference: ``"pto"`` puts them into the measurement's own container
        beside the instrument file, which is ChiSurf's format for photon data,
        and ``"bur"`` writes the tab-separated legacy companion folder for the
        external tools that read one. A `.pto` source takes the first; anything
        else has nowhere to put them and takes the second. An MFD-HDF5 output
        also existed and is gone — it had one writer, no reader, and a
        timestamped name that left a new file nobody opened on every re-run.
    zip_output : bool
        Whether legacy output folders should be zipped after processing.
    remove_folder : bool
        Whether the unzipped legacy output folder should be removed after
        zipping.

    """

    photon_filter: PhotonFilterSettings = field(default_factory=PhotonFilterSettings)
    burst_detection: BurstDetectionSettings = field(default_factory=BurstDetectionSettings)
    gmm: GMMSettings = field(default_factory=GMMSettings)
    output_formats: list[str] = field(default_factory=lambda: ["pto"])
    zip_output: bool = False
    remove_folder: bool = False


@dataclass
class MMFDBContext:
    """MMFDB archival context for a burst-selection request.

    Attributes
    ----------
    enabled : bool
        If ``False``, skip MMFDB registration for this request.
    sample_id : str
        Optional existing MMFDB sample identifier linked to registered artifacts.
    source_artifact_ids : dict
        Mapping from normalized input file path to an existing raw artifact ID.
    register_missing_inputs : bool
        If ``True``, archive input files that do not already have a source
        artifact ID.
    setup_id : str
        Optional MMFDB setup identifier linked to registered operations.
    setup_version : int, optional
        Optional setup version for traceability metadata.

    """

    enabled: bool = False
    sample_id: str = ""
    source_artifact_ids: dict[str, str] = field(default_factory=dict)
    register_missing_inputs: bool = True
    setup_id: str = ""
    setup_version: int | None = None


@dataclass
class AnalysisRequest:
    """Workflow input object for burst-selection analysis.

    This is the canonical input passed from GUI, CLI, RPC and future node-based
    workflow runners into the pure API layer.

    Attributes
    ----------
    files : list of str
        TTTR files to analyze.
    filetype : str, optional
        Explicit tttrlib file type. ``None`` lets tttrlib infer the type.
    windows : dict
        The windows record (``tttrlib.micro_time_windows``): the PIE windows, the detector gates
        and the channel width they are in, e.g. ``{"windows": {"prompt": [0, 2048]}, "gates":
        {}, "micro_time_resolution_ps": 50.0}``. Each measurement applies them in its own
        channels.
    detectors : dict
        Detector setup definitions used for burst summary columns (their routing channels; the
        gates are the record's).
    settings : AnalysisSettings
        Analysis and output settings.
    output_dir : str, optional
        Directory for direct output files.
    container_dirs : dict
        Per input file, the folder its measurement container is written into (the photon
        dataset's analysis container of the project, ``chisurf.core.project.analysis``);
        files not named here get theirs in ``output_dir``, else beside the file.
    legacy_output : bool
        If ``True``, write the legacy ``burstwise...`` output folder layout.
    legacy_output_folder_name : str, optional
        Override for the legacy output folder name.
    selected_setup : str, optional
        Detector setup label stored in output metadata.
    legacy_parameters : dict
        Additional metadata written to legacy ``Info`` files.
    mmfdb : MMFDBContext
        Optional MMFDB archival context.

    """

    files: list[str]
    filetype: str | None = None
    windows: dict[str, Any] = field(
        default_factory=lambda: {"windows": {}, "gates": {}, "micro_time_resolution_ps": None}
    )
    detectors: dict[str, dict[str, Any]] = field(default_factory=dict)
    channel_settings: dict[str, Any] = field(default_factory=dict)
    settings: AnalysisSettings = field(default_factory=AnalysisSettings)
    output_dir: str | None = None
    container_dirs: dict[str, str] = field(default_factory=dict)
    legacy_output: bool = False
    legacy_output_folder_name: str | None = None
    selected_setup: str | None = None
    legacy_parameters: dict[str, Any] = field(default_factory=dict)
    mmfdb: MMFDBContext = field(default_factory=MMFDBContext)


@dataclass
class AnalysisResult:
    """Workflow output object returned by burst-selection analysis.

    Attributes
    ----------
    files : list of str
        Files included in the analysis.
    dataframes : dict
        Per-file burst rows as JSON-compatible records.
    feature_dataframe : dict, optional
        Optional combined feature table.
    gmm_fit : dict, optional
        Optional GMM result.
    output_paths : dict
        Paths written by the analysis, keyed by output role.
    output_paths_by_file : dict
        Per-input output paths, keyed first by input file and then by role.
    metadata : dict
        Counts and additional run metadata.
    mmfdb_artifacts : dict
        MMFDB artifact IDs returned by the archival layer.
    warnings : list
        Non-fatal analysis or MMFDB archival warnings.

    """

    files: list[str]
    dataframes: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    feature_dataframe: dict[str, Any] | None = None
    gmm_fit: dict[str, Any] | None = None
    output_paths: dict[str, str] = field(default_factory=dict)
    output_paths_by_file: dict[str, dict[str, str]] = field(default_factory=dict)
    metadata: dict[str, Any] = field(default_factory=dict)
    mmfdb_artifacts: dict[str, Any] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)

    if TYPE_CHECKING:  # set by the search for an in-process caller; no fields, never exported
        _table: Any = field(init=False)
        _tables: Any = field(init=False)

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serializable dictionary representation."""
        return asdict(self)


def dataclass_to_dict(value: Any) -> object:
    """Convert a dataclass to a dictionary with tuple-safe serialization.

    Recursive: a field's value comes back as its JSON-compatible form (a path
    as text, a tuple as a list, an enum as its value), so only a dataclass or
    a mapping returns a dictionary.
    """
    if hasattr(value, "to_dict"):
        return value.to_dict()
    if hasattr(value, "__dataclass_fields__"):
        return {key: dataclass_to_dict(val) for key, val in asdict(value).items()}
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, tuple):
        return list(value)
    if isinstance(value, list):
        return [dataclass_to_dict(item) for item in value]
    if isinstance(value, dict):
        return {str(key): dataclass_to_dict(val) for key, val in value.items()}
    if isinstance(value, Enum):
        return value.value
    return value
