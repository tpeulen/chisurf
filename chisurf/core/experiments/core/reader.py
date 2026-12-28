"""Experiment readers and their optional GUI controllers.

This module defines abstract base classes that connect low-level I/O
(:class:`ExperimentReader`) with higher-level controllers
(:class:`ExperimentReaderController`). Concrete readers are responsible
for turning files into :class:`chisurf.core.data.ExperimentalData` objects.

When ``record_provenance`` is enabled and a database connection is available,
:meth:`ExperimentReader.get_data` automatically registers source files and
derived data in the object store and records provenance in MMFDB.
"""

from __future__ import annotations

import abc
import logging
import pathlib
import uuid

import chisurf.core.base
import chisurf.core.curve
import chisurf.core.data
from chisurf import typing

logger = logging.getLogger(__name__)


class ExperimentReader(chisurf.core.base.Base):
    """Abstract base class for loading experimental data.

    Subclasses implement :meth:`read` (file I/O) and
    :meth:`autofitrange`. The helper :meth:`get_data` wraps a single
    dataset into an :class:`chisurf.core.data.ExperimentDataGroup` and
    attaches experiment and setup references.

    When ``record_provenance`` is True and ``db`` is set, ``get_data()``
    automatically registers source files and derived data in the object
    store and records provenance in MMFDB.

    Class Attributes
    ----------------
    operation_type : str
        Operation type for provenance recording.
    artifact_kind_source : str
        Artifact kind for source files.
    artifact_kind_derived : str
        Artifact kind for derived data.
    derived_data_format : str
        Format string for derived data (e.g. ``'json'``).
    derived_mime_type : str
        MIME type for derived data.

    Examples
    --------
    Create a tiny reader that returns a synthetic curve and expose it as
    a one-element :class:`chisurf.core.data.ExperimentDataGroup`:

    >>> import numpy as np
    >>> class _DummyReader(ExperimentReader):
    ...     def __init__(self, *args, **kwargs):
    ...         super().__init__(*args, **kwargs)
    ...         self.experiment = None
    ...     def autofitrange(self, data, **kwargs):
    ...         return 0, len(data)
    ...     def read(self, *args, **kwargs):
    ...         return chisurf.core.data.DataCurve(x=np.array([0.0, 1.0]),
    ...                                      y=np.array([1.0, 2.0]))
    >>> r = _DummyReader(name="dummy")
    >>> group = r.get_data()
    >>> len(group)
    1
    """

    operation_type: str = "measurement_import"
    #: Whether a file chosen for this reader is followed by the question which
    #: MMFDB sample it is of (stored as :attr:`sample_id`).
    asks_sample: bool = False
    artifact_kind_source: str = "raw_data"
    artifact_kind_derived: str = "processed_data"
    derived_data_format: str = "json"
    derived_mime_type: str = "application/json"

    def __init__(
        self,
        *args,
        controller: ExperimentReaderController | None = None,
        db=None,
        object_store=None,
        record_provenance: bool = True,
        sample_id: str | None = None,
        **kwargs,
    ):
        """Initialize the experiment reader.

        Parameters
        ----------
        controller : ExperimentReaderController, optional
            Associated controller instance.
        db : MFDatabase, optional
            Database connection for provenance recording.
        object_store : ObjectStore, optional
            Object store for content-addressed storage.
        record_provenance : bool
            Whether to record provenance when ``get_data()`` is called.
        sample_id : str, optional
            Sample ID to attach to loaded datasets and provenance metadata.
        """
        super().__init__(*args, **kwargs)
        self._controller = controller
        self._controller_factory = None
        self._controller_building = False
        self.db = db
        self.object_store = object_store
        self.record_provenance = record_provenance
        self.sample_id = sample_id
        self.experiment = kwargs.get("experiment", None)
        self._last_operation_id: str | None = None
        self._source_md5s: dict[str, str] = {}
        self._source_object_uuids: list[str] = []
        self._pending_sample_files: list[tuple[str, str, str]] = []
        self._derived_object_uuids: list[str] = []
        # Optional GUI callbacks for slow-file staging progress (see
        # set_stage_callbacks / _open_tttr). Left unset in headless use.
        self._stage_progress_cb = None
        self._stage_cancel_cb = None

    @property
    def controller(self) -> ExperimentReaderController | None:
        """The controller widget for this reader, built on first access (``None`` headless).

        Startup registers a controller *factory* rather than an instance: the
        GUI configures many experiments with several readers each, but only the
        currently selected reader's widget is ever shown, so building them all
        eagerly wasted most of the work.
        """
        if self._controller is None and self._controller_factory is not None:
            if self._controller_building:
                # Controllers assign themselves to the reader during __init__;
                # re-entering here would recurse.
                return None
            self._controller_building = True
            try:
                self._controller = self._controller_factory()
            finally:
                self._controller_building = False
                self._controller_factory = None
        return self._controller

    @controller.setter
    def controller(self, value: ExperimentReaderController | None) -> None:
        """Set the controller instance, discarding any pending factory."""
        self._controller = value
        if value is not None:
            self._controller_factory = None

    def set_controller_factory(self, factory) -> None:
        """Register a zero-argument callable that builds the controller lazily.

        Parameters
        ----------
        factory : callable
            Called at most once, on first access to :attr:`controller`.
        """
        self._controller = None
        self._controller_factory = factory

    def set_stage_callbacks(self, progress_cb=None, cancel_cb=None) -> None:
        """Install progress/cancel callbacks used when staging slow files.

        The GUI load path uses this to show copy progress and transfer speed
        while a large file is fetched from slow/network storage; headless
        callers leave these unset, in which case staging still happens
        transparently but silently. See
        :func:`chisurf.plugins.core.formats.staging.open_tttr`.
        """
        self._stage_progress_cb = progress_cb
        self._stage_cancel_cb = cancel_cb

    def _open_tttr(
        self,
        path,
        routine=None,
        *,
        channel_luts=None,
        channel_shifts=None,
        apply_lut=None,
        cache=True,
        markers=True,
    ):
        """Build a ``tttrlib.TTTR``, staging the file locally first if slow.

        Drop-in replacement for ``tttrlib.TTTR(path[, routine])`` used by the
        concrete TTTR readers so that loading from slow/network storage does
        not block on a single opaque read and can report progress.

        When the reader is bound to a channel-definition setup, the setup's
        per-routing-channel LUTs/shifts flow through here (falling back to the
        reader's own ``channel_luts``/``channel_shifts``/``apply_lut`` attributes
        when the arguments are not given) so reading is LUT-aware.

        The stream is shared with every other reader of the file unless *cache* is false, which
        a caller that changes it (``append``) must ask for. ``markers=False`` leaves out the
        scanner's markers (:func:`~chisurf.plugins.core.formats.photon_views.photons_only`).
        """
        from chisurf.plugins.core.formats import staging
        from chisurf.plugins.core.formats.photon_views import photons_only

        if channel_luts is None:
            channel_luts = getattr(self, "channel_luts", None)
        if channel_shifts is None:
            channel_shifts = getattr(self, "channel_shifts", None)
        if apply_lut is None:
            # Leave as None when the reader carries no explicit gate so
            # open_tttr falls back to the active-setup context.
            apply_lut = getattr(self, "apply_lut", None)

        stream = staging.open_tttr(
            path,
            routine,
            channel_luts=channel_luts,
            channel_shifts=channel_shifts,
            apply_lut=apply_lut,
            cache=cache,
            progress_cb=getattr(self, "_stage_progress_cb", None),
            cancel_cb=getattr(self, "_stage_cancel_cb", None),
        )
        return stream if markers else photons_only(stream)

    @abc.abstractmethod
    def autofitrange(self, data: chisurf.core.base.Data, **kwargs) -> typing.Tuple[int, int]:
        """Determine the default fit range for a dataset.

        Parameters
        ----------
        data : chisurf.core.base.Data
            The experimental data to estimate a fit range for.

        Returns
        -------
        tuple of int
            ``(start, stop)`` indices defining the fit interval.
        """
        if isinstance(data, chisurf.core.data.DataCurve):
            return 0, len(data)
        else:
            return 0, 0

    def __getstate__(self):
        """Serialize the reader state, skipping Qt widgets.

        Returns
        -------
        dict
            Pickle-friendly state dictionary.
        """
        state = super().__getstate__()
        state.update(chisurf.core.base.to_elementary(self.__dict__.copy(), skip_qt_widgets=True))
        return state

    def reads_table(self, path: str | pathlib.Path) -> bool:
        """Whether this reader takes the table file *path* itself.

        A file of named columns is linked into the workspace as a table, unless the reader chosen
        in Read data reads that kind of file (the PDA readers read ``.bur`` burst tables).

        Parameters
        ----------
        path : str or pathlib.Path
            The dropped file.

        Returns
        -------
        bool
            ``False`` here; readers that read tables override it.
        """
        return False

    @abc.abstractmethod
    def read(
        self, filename: str | None = None, *args, **kwargs
    ) -> chisurf.core.base.Data | chisurf.core.data.DataGroup:
        """Read experimental data from a file.

        Parameters
        ----------
        filename : str, optional
            Path to the data file.

        Returns
        -------
        chisurf.core.base.Data or chisurf.core.data.DataGroup
            The loaded dataset, or a group of them (most readers return a group).
        """
        raise NotImplementedError(f"{type(self).__name__} does not implement read()")

    def get_data(self, **kwargs) -> chisurf.core.base.Data | chisurf.core.data.DataGroup:
        """Read data and wrap it in an :class:`ExperimentDataGroup`.

        A reader that returns another group (a plain ``DataCurveGroup``) or a
        bare :class:`~chisurf.core.base.Data` gets it back unchanged.

        Attaches the experiment, setup, and data_reader references
        to each dataset in the group. When ``record_provenance`` is
        enabled, also registers source files and derived data in the
        object store and records provenance in MMFDB.

        Parameters
        ----------
        **kwargs
            Forwarded to :meth:`read`.

        Returns
        -------
        chisurf.core.data.ExperimentDataGroup
            Group containing the loaded data with metadata attached.
        """
        # Decode first. A corrupt input must not create a source artifact before
        # the reader knows that it can produce a usable ChiSurf dataset.
        # Some readers still hand back a plain list/tuple of datasets.
        read: object = self.read(**kwargs)
        data: chisurf.core.base.Data | chisurf.core.data.DataGroup
        if isinstance(read, (list, tuple)) and not isinstance(read, chisurf.core.data.DataGroup):
            group_type = (
                chisurf.core.data.ExperimentDataCurveGroup
                if all(isinstance(d, chisurf.core.data.DataCurve) for d in read)
                else chisurf.core.data.ExperimentDataGroup
            )
            data = group_type(read)
        elif isinstance(read, chisurf.core.data.ExperimentalData):
            data = chisurf.core.data.ExperimentDataGroup([read])
        elif isinstance(read, (chisurf.core.base.Data, chisurf.core.data.DataGroup)):
            data = read
        else:
            raise TypeError(f"{type(self).__name__}.read() returned {type(read).__name__}")
        if isinstance(data, chisurf.core.data.ExperimentDataGroup):
            for d in data:
                d.experiment = self.experiment
                d.setup = self
                try:
                    d.data_reader = self
                except Exception:
                    pass
            try:
                if not hasattr(data, "data_reader"):
                    data.data_reader = self
            except Exception:
                pass

        source_uuids, derived_uuids, op_id = self._register_provenance(
            filename=kwargs.get("filename"),
            data=data,
        )
        self._stamp_data(data, source_uuids, derived_uuids, op_id)
        return data

    def _register_provenance(self, *, filename, data) -> tuple[list[str], list[str], str | None]:
        """Register one successfully decoded read as an atomic MMFDB unit.

        Source artifacts, serialized outputs, and their operation links either
        commit together or are all rolled back. Provenance remains optional:
        archival failure never discards successfully decoded scientific data.
        """
        self._source_object_uuids = []
        self._derived_object_uuids = []
        self._pending_sample_files = []
        self._last_operation_id = None
        if not self.record_provenance or self.db is None:
            return [], [], None

        transaction = getattr(self.db, "transaction", None)
        if not callable(transaction):
            logger.warning(
                "MMFDB provenance skipped for %s: the injected database does not "
                "provide transactional registration",
                type(self).__name__,
            )
            return [], [], None

        try:
            with transaction():
                source_uuids = self._register_sources(filename)
                derived_uuids = self._register_derived(data)
                op_id = self._record_read_operation(source_uuids, derived_uuids)
        except Exception as exc:
            self._source_object_uuids = []
            self._derived_object_uuids = []
            self._pending_sample_files = []
            self._last_operation_id = None
            logger.warning(
                "MMFDB provenance registration rolled back for %s: %s",
                type(self).__name__,
                exc,
            )
            return [], [], None

        # Files with no MMFDB sample stay in ``_pending_sample_files``; the front end asks
        # (the emtk shell's sample picker), the reader never opens a dialog.
        return source_uuids, derived_uuids, op_id

    def _ensure_sample_exists(self, sample_id: str) -> None:
        """Create a selected sample in MMFDB if it does not exist yet.

        Parameters
        ----------
        sample_id : str
            Sample ID to ensure exists.
        """
        if not self.db or not sample_id:
            return
        try:
            if self.db.get_sample(sample_id) is None:
                self.db.add_sample(sample_id, details="")
        except Exception as e:
            logger.warning("Failed to ensure sample %s exists: %s", sample_id, e)

    def _register_sources(self, filename) -> list[str]:
        """Register source file(s) in the object store.

        Parameters
        ----------
        filename : str or list of str or None
            Path(s) to source file(s).

        Returns
        -------
        list of str
            Object UUIDs of registered source files.
        """
        if not self.record_provenance or self.db is None:
            return []
        paths = self._normalize_filenames(filename)
        uuids = []
        pending = []
        for p in paths:
            if not p.is_file():
                continue
            result = self.db.put_object(path=str(p), filename=str(p))
            obj_uuid = result["object_uuid"]
            content_md5 = result.get("content_md5")
            self._source_md5s[str(p)] = content_md5 or ""
            uuids.append(obj_uuid)
            sample_id = None
            if content_md5:
                sample_id = self.db.lookup_sample_by_md5(content_md5)
            if sample_id:
                self.sample_id = sample_id
            elif self.sample_id:
                sample_id = self.sample_id
            if sample_id:
                self._ensure_sample_exists(sample_id)
                self.db.set_object_sample_id(obj_uuid, sample_id)
            else:
                pending.append((str(p), content_md5 or "", obj_uuid))
            artifact_id = f"src_{obj_uuid[:12]}"
            self.db.register_artifact(
                artifact_id=artifact_id,
                artifact_kind=self.artifact_kind_source,
                storage_mode="local_file",
                file_path=str(p),
                object_uuid=obj_uuid,
                data_format=self._source_data_format(p),
                size_bytes=result["size_bytes"],
            )
        self._source_object_uuids = uuids
        self._pending_sample_files = pending
        return uuids

    def _register_derived(self, data) -> list[str]:
        """Serialize and register derived data in the object store.

        Each DataCurve gets its own object UUID.

        Parameters
        ----------
        data : Data
            The computed data to register.

        Returns
        -------
        list of str
            Object UUIDs of registered derived objects.
        """
        if not self.record_provenance or self.db is None:
            return []
        from chisurf.core.experiments.core.serialize import data_to_json

        uuids = []
        curves = self._extract_curves(data)
        for curve in curves:
            blob = data_to_json(
                curve,
                data_type=self.artifact_kind_derived,
                created_by=type(self).__name__,
                source_object_uuids=self._source_object_uuids,
                reader_settings=self._reader_settings_dict(),
            )
            result = self.db.put_object(
                data=blob,
                filename=f"{getattr(curve, 'name', 'derived')}.json",
                mime_type=self.derived_mime_type,
            )
            obj_uuid = result["object_uuid"]
            uuids.append(obj_uuid)
            artifact_id = f"der_{obj_uuid[:12]}"
            self.db.register_artifact(
                artifact_id=artifact_id,
                artifact_kind=self.artifact_kind_derived,
                storage_mode="embedded_json",
                object_uuid=obj_uuid,
                data_format=self.derived_data_format,
                size_bytes=result["size_bytes"],
            )
        self._derived_object_uuids = uuids
        return uuids

    def _record_read_operation(
        self, source_uuids: list[str], derived_uuids: list[str]
    ) -> str | None:
        """Record an MMFDB operation linking source and derived artifacts.

        Parameters
        ----------
        source_uuids : list of str
            Object UUIDs of source files.
        derived_uuids : list of str
            Object UUIDs of derived data.

        Returns
        -------
        str or None
            The operation ID, or None if provenance recording is disabled.
        """
        if not self.record_provenance or self.db is None:
            return None
        if not source_uuids and not derived_uuids:
            return None

        op_id = f"op_{uuid.uuid4().hex[:12]}"
        input_artifacts = [
            {"artifact_id": f"src_{u[:12]}", "role": "source_file"} for u in source_uuids
        ]
        output_artifacts = [
            {"artifact_id": f"der_{u[:12]}", "role": "derived_data"} for u in derived_uuids
        ]
        self.db.record_operation_with_artifacts(
            operation_id=op_id,
            operation_type=self.operation_type,
            status="succeeded",
            input_artifacts=input_artifacts,
            output_artifacts=output_artifacts,
            settings=self._reader_settings_dict(),
            software_module=type(self).__name__,
        )
        self._last_operation_id = op_id
        return op_id

    def _stamp_data(
        self,
        data,
        source_uuids: list[str],
        derived_uuids: list[str],
        op_id: str | None,
    ) -> None:
        """Attach provenance UUIDs to returned data objects.

        Parameters
        ----------
        data : Data
            The data to stamp.
        source_uuids : list of str
            Source object UUIDs.
        derived_uuids : list of str
            Derived object UUIDs.
        op_id : str or None
            Operation ID.
        """
        curves = self._extract_curves(data)
        if not source_uuids and not derived_uuids and op_id is None:
            if self.sample_id:
                for curve in curves:
                    if not hasattr(curve, "meta_data") or curve.meta_data is None:
                        curve.meta_data = {}
                    curve.meta_data["sample_id"] = self.sample_id
            return
        provenance = {
            "source_object_uuids": source_uuids,
            "derived_object_uuids": derived_uuids,
            "operation_id": op_id,
        }
        if self.sample_id:
            provenance["sample_id"] = self.sample_id
        for i, curve in enumerate(curves):
            if not hasattr(curve, "meta_data") or curve.meta_data is None:
                curve.meta_data = {}
            if self.sample_id:
                curve.meta_data["sample_id"] = self.sample_id
            curve.meta_data["mmfdb"] = {
                **provenance,
                "derived_object_uuid": derived_uuids[i] if i < len(derived_uuids) else None,
            }

    def _normalize_filenames(self, filename) -> list[pathlib.Path]:
        """Normalize filename argument to a list of Paths."""
        if filename is None:
            return []
        if isinstance(filename, (str, pathlib.Path)):
            return [pathlib.Path(str(filename))]
        if isinstance(filename, (list, tuple)):
            return [pathlib.Path(str(f)) for f in filename]
        return []

    @staticmethod
    def _source_data_format(path: pathlib.Path) -> str:
        """Map arbitrary reader suffixes onto the MMFDB format vocabulary."""
        suffix = path.suffix.lower().lstrip(".")
        aliases = {"h5": "hdf5", "ht3": "tttr", "dta": "bin", "dsc": "unknown"}
        value = aliases.get(suffix, suffix or "unknown")
        try:
            from mmfdb.models import DATA_FORMATS

            return value if value in DATA_FORMATS else "unknown"
        except Exception:
            return value

    def _extract_curves(self, data) -> list:
        """Extract individual DataCurves from data."""
        if isinstance(data, chisurf.core.data.DataCurve):
            return [data]
        if isinstance(data, (chisurf.core.data.DataGroup, chisurf.core.data.ExperimentDataGroup)):
            curves = []
            for item in data:
                if isinstance(item, chisurf.core.data.DataCurve):
                    curves.append(item)
                elif isinstance(item, chisurf.core.data.DataCurveGroup):
                    for sub in item:
                        if isinstance(sub, chisurf.core.data.DataCurve):
                            curves.append(sub)
            return curves
        return []

    def _reader_settings_dict(self) -> dict:
        """Serialize reader configuration for provenance recording."""
        state: dict[str, typing.Any] = {}
        for key, value in self.__dict__.items():
            if key.startswith("_") or key in ("db", "object_store", "controller", "experiment"):
                continue
            try:
                state[key] = chisurf.core.base.to_elementary(value, skip_qt_widgets=True)
            except Exception:
                state[key] = str(value)
        return state


class ExperimentReaderController(chisurf.core.base.Base):
    """Base class that couples a reader to higher-level UIs.

    The controller can manage file selection and other GUI-related
    aspects while delegating computational work to the underlying
    :class:`ExperimentReader` instance.
    """

    experiment_reader: ExperimentReader | None = None

    def __init__(self, experiment_reader: ExperimentReader | None = None, *args, **kwargs):
        """Initialize the reader controller.

        Parameters
        ----------
        experiment_reader : ExperimentReader, optional
            The reader instance the controller manages.
        """
        super().__init__(*args, **kwargs)
        self.experiment_reader = experiment_reader
        self._call_dict: dict = dict()
        if isinstance(experiment_reader, ExperimentReader):
            experiment_reader.controller = self

    def __getattr__(self, item: str):
        """Delegate attribute access to the underlying experiment reader."""
        return getattr(self.experiment_reader, item)

    @property
    @abc.abstractmethod
    def filename(self) -> str:
        """The filename of the currently selected data file."""
        pass

    @abc.abstractmethod
    def get_filename(self) -> pathlib.Path:
        """Return the path to the currently selected data file.

        Returns
        -------
        pathlib.Path
            Path object for the selected file.
        """
        pass
