from __future__ import annotations

import copy
import pathlib
from collections.abc import MutableSequence
from typing import overload

import IMP.bff as _bff
import numpy as np
import yaml

import chisurf.core.base
import chisurf.core.curve
import chisurf.plugins.core.formats
import chisurf.plugins.core.formats.ascii
from chisurf import typing
from chisurf.plugins.core.formats.address import canonical_address, container_of, split_address
from chisurf.plugins.core.formats.pto import SUFFIX
from chisurf.plugins.core.formats.pto import is_measurement as _is_measurement


def _is_container(filename) -> bool:
    """Whether *filename* names a photon container or a member inside one."""
    return _is_measurement(container_of(filename))


from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from chisurf.core.experiments.core.experiment import Experiment
    from chisurf.core.experiments.core.reader import ExperimentReader


class ExperimentalData(chisurf.core.base.Data):
    """Base class for experimental datasets in ChiSurf.

    Extends :class:`chisurf.core.base.Data` with optional links to an
    experiment reader and an experiment description. Concrete curve
    types such as :class:`DataCurve` derive from this class.
    """

    data_reader: ExperimentReader | None = None
    _experiment: Experiment | None = None

    @property
    def experiment(self) -> Experiment | None:
        """Return the experiment associated with this dataset.

        If ``_experiment`` is not set, attempts to retrieve it from the
        associated :attr:`data_reader`; ``None`` when neither knows one.
        """
        if self._experiment is not None:
            return self._experiment
        try:
            from chisurf.core.experiments.core.reader import ExperimentReader as _Reader
        except Exception:
            return None
        if isinstance(self.data_reader, _Reader):
            return self.data_reader.experiment
        return None

    @experiment.setter
    def experiment(self, v: Experiment | None) -> None:
        """Set the experiment associated with this dataset."""
        self._experiment = v

    def __getstate__(self):
        """Return the instance ``__dict__`` for pickling/serialization."""
        state = self.__dict__.copy()
        return state

    def __init__(
        self,
        data_reader: ExperimentReader | None = None,
        experiment: Experiment | None = None,
        filename: str = "None",
        data: bytes | None = None,
        embed_data: bool | None = None,
        read_file_size_limit: int | None = None,
        name: object = None,
        verbose: bool = False,
        unique_identifier: str | None = None,
        **kwargs,
    ):
        super().__init__(
            filename=filename,
            data=data,
            embed_data=embed_data,
            read_file_size_limit=read_file_size_limit,
            name=name,
            verbose=verbose,
            unique_identifier=unique_identifier,
            **kwargs,
        )
        self._experiment = experiment
        self.data_reader = data_reader

    def to_dict(
        self,
        remove_protected: bool = True,
        copy_values: bool = True,
        convert_values_to_elementary: bool = False,
        skip_qt_widgets: bool = False,
    ):
        """Serialize this dataset, including its reader and experiment, to a dict.

        Parameters
        ----------
        remove_protected : bool
            Whether to omit protected (underscore-prefixed) attributes.
        copy_values : bool
            Whether to copy values instead of returning references.
        convert_values_to_elementary : bool
            If True, convert compound types to elementary Python types.

        Returns
        -------
        dict
            A dictionary representation of the dataset.
        """
        d = super().to_dict(
            remove_protected=remove_protected,
            copy_values=copy_values,
            convert_values_to_elementary=convert_values_to_elementary,
            skip_qt_widgets=skip_qt_widgets,
        )
        for key, owner in (("data_reader", self.data_reader), ("experiment", self.experiment)):
            to_dict = getattr(owner, "to_dict", None)
            if to_dict is None:
                import logging

                logging.debug(f"{key} has no to_dict method")
                d[key] = None
                continue
            d[key] = to_dict(
                remove_protected=remove_protected,
                copy_values=copy_values,
                convert_values_to_elementary=convert_values_to_elementary,
            )
        return d


#: Whether the installed ``IMP.bff`` carries the ``Dataset`` calculus.
#:
#: ``DataCurve`` inherits its probability calculus from ``IMP.bff.FitDataset``
#: where that exists, and works without it where it does not. The check is not
#: defensive habit: chisurf declares ``imp>=2.25`` and ``Dataset`` is newer
#: than any release of it, so an environment holding a perfectly good IMP has
#: no ``Dataset`` -- and naming it in a base-class list evaluates at *import*
#: time, which turned a missing feature into `chisurf.core.data` failing to
#: import at all. A curve is not the place to make that trade.
_HAS_BFF_DATASET = hasattr(_bff, "FitDataset") and hasattr(_bff, "sync_dataset")


class _NoFitDataset:
    """Stand-in third base of :class:`DataCurve` on an IMP.bff without ``Dataset``.

    Empty on purpose: the curve's calculus methods check ``_HAS_BFF_DATASET``
    and say what is missing (:data:`_NO_BFF_DATASET`).
    """


# A fixed base list the type checker can read, with the third base chosen at
# import time: bff's Dataset where it exists, an empty stand-in where it does not.
if TYPE_CHECKING:
    from IMP.bff import FitDataset as _FitDatasetBase
elif _HAS_BFF_DATASET:
    _FitDatasetBase = _bff.FitDataset
else:  # pragma: no cover - IMP.bff without Dataset
    _FitDatasetBase = _NoFitDataset

_NO_BFF_DATASET = (
    "this DataCurve was built against an IMP.bff without Dataset, so it "
    "carries no probability calculus. Everything else about the curve works; "
    "objective(), variance() and residuals() need a newer IMP.bff."
)


class DataCurve(chisurf.core.curve.Curve, ExperimentalData, _FitDatasetBase):
    """One-dimensional experimental curve with error estimates.

    Combines :class:`chisurf.core.curve.Curve` with :class:`ExperimentalData`
    and adds error arrays ``ex`` and ``ey`` for the x- and y-values.

    For flattened multi-dimensional datasets (e.g. 2D histograms or images
    represented as 1D arrays), experiment readers may populate the generic
    grid description ``meta_data['grid']`` with a dictionary containing
    fields such as::

        {
            'ndim': 2,
            'shape': (ny, nx),
            'order': 'C' or 'F',  # NumPy-style memory order for flattening
            # optional sparse/indexed representations:
            'row_indices': np.ndarray,
            'col_indices': np.ndarray,
            'size': int,
        }

    GUI components (e.g. the fitting range controller and 2D residual plots)
    can use this metadata to reconstruct logical grid coordinates and build
    selection masks without needing experiment-specific knowledge.

    Examples
    --------
    >>> import numpy as np
    >>> from chisurf.core.data import DataCurve
    >>> dc = DataCurve(x=np.array([0.0, 1.0]), y=np.array([1.0, 2.0]))
    >>> dc.data.shape
    (5, 2)

    Notes
    -----
    ``ex``, ``ey`` and ``mask`` are per-sample arrays and are write-locked
    alongside ``x`` and ``y``; see :class:`chisurf.core.curve.NCurve`. Use
    ``with curve.unlocked('ey'): ...`` to edit one in place.
    """

    array_attributes = chisurf.core.curve.Curve.array_attributes + ("ex", "ey", "mask")

    @property
    def coordinates(self) -> typing.Dict[str, np.ndarray]:
        """Where each value sits: ``{name: flat array}``, one entry per value.

        A curve has one coordinate, its ``x``. A flattened multi-dimensional
        measurement -- a correlation carpet, an image -- has as many as its
        reader records under ``meta_data['coordinates']``, and a model fitted
        to it is a function of those names. Nothing here knows which
        experiment produced them.
        """
        meta = getattr(self, "meta_data", None) or {}
        recorded = meta.get("coordinates")
        if isinstance(recorded, dict) and recorded:
            return {str(k): np.asarray(v, dtype=float).ravel() for k, v in recorded.items()}
        return {"x": np.asarray(self.x, dtype=float)}

    @property
    def data(self) -> np.ndarray:
        """Return a stacked 5-row array ``(x, y, ex, ey, mask)``."""
        return np.vstack(
            [
                self.x,
                self.y,
                self.ex,
                self.ey,
                self.mask if self.mask is not None else np.ones_like(self.y),
            ]
        )

    @data.setter
    def data(self, v: np.ndarray):
        """Set the curve data from a stacked array ``(x, y, ex, ey, mask)``.

        Parameters
        ----------
        v : np.ndarray
            Array where each row corresponds to x, y, ex, ey, mask.
        """
        self.set_data(*v)

    def __init__(
        self,
        x: np.ndarray | None = None,
        y: np.ndarray | None = None,
        ex: np.ndarray | None = None,
        ey: np.ndarray | None = None,
        mask: np.ndarray | None = None,
        copy_array: bool = True,
        filename: str = "",
        data_reader: ExperimentReader | None = None,
        experiment: Experiment | None = None,
        load_filename_on_init: bool = True,
        **kwargs,
    ):
        # Before the chisurf half, because `super().__init__` writes the
        # arrays and `set_data` syncs into a Dataset that must already exist.
        if _HAS_BFF_DATASET:
            _bff.FitDataset.__init__(self)
        super().__init__(
            x=x,
            y=y,
            copy_array=copy_array,
            filename=filename,
            data_reader=data_reader,
            experiment=experiment,
            **kwargs,
        )
        # The companions are initialised *before* the file is read, because
        # `load` writes the file's own `ex`/`ey`/`mask` columns and they must
        # survive. Doing it the other way round overwrites a 3-, 4- or 5-column
        # file's uncertainties with the argument defaults (`ex`/`ey`/`mask` are
        # `None` for every caller that passes a filename), leaving unit weights.
        # A file therefore wins over the passed arrays, exactly as it already
        # does for `x` and `y`.
        if not isinstance(ex, np.ndarray):
            ex = np.zeros_like(self.x)
        if not isinstance(ey, np.ndarray):
            ey = np.ones_like(self.y)
        if not isinstance(mask, np.ndarray):
            mask = np.ones_like(self.y)
        self.ex: np.ndarray = np.copy(ex) if copy_array else ex
        self.ey: np.ndarray = np.copy(ey) if copy_array else ey
        self.mask: np.ndarray = np.copy(mask) if copy_array else mask

        # `filename` is empty for every curve built in-memory (model decays,
        # shifted IRFs, arithmetic results), and Path('').is_file() is still a
        # filesystem stat. Curves are constructed inside the fit's hot loop, so
        # skip the syscall when there is obviously nothing to load.
        if load_filename_on_init and filename:
            if pathlib.Path(filename).is_file():
                self.load(filename, **kwargs)

        # A curve built with `x=`/`y=` never routes through `set_data`, so
        # without this the Dataset half stays empty until something asks for
        # the calculus and syncs it — and `get_size()` would read 0 meanwhile.
        self._sync_dataset()

    def _resize_companions(self, size: int) -> None:
        """Keep ``ex``, ``ey`` and ``mask`` at the curve's number of samples.

        :meth:`chisurf.core.curve.Curve._set_axis` resizes the 2×N storage
        whenever an axis is assigned a different length. Without this the error
        and mask arrays would keep the previous length, and ``data``,
        ``__getitem__`` and ``to_dict`` would describe a dataset whose columns
        disagree about how many samples it has.

        Parameters
        ----------
        size : int
            The curve's new number of samples.
        """
        # `ex`/`ey`/`mask` are assigned in __init__, after `super().__init__`
        # has already written the axes, so a companion may not exist yet.
        for name, fill in (("ex", 0.0), ("ey", 1.0), ("mask", 1.0)):
            previous = getattr(self, name, None)
            if not isinstance(previous, np.ndarray) or previous.size == size:
                continue
            resized = np.full(size, fill, dtype=previous.dtype)
            kept = min(previous.size, size)
            resized[:kept] = previous[:kept]
            setattr(self, name, resized)

    def __repr__(self):
        """Return ``<DataCurve 'name' n=points>``, not the wrapped IMP.bff proxy."""
        try:
            n = len(self.x)
        except Exception:  # noqa: BLE001 - a half-built curve still has a repr
            n = 0
        return f"<{type(self).__name__} {str(getattr(self, 'name', '') or '')!r} n={n}>"

    def __str__(self):
        """Return a human-readable summary: the file, the length and the first/last rows."""

        def row(i: int) -> str:
            return "\t".join(f"{v[i]:<12.3e}" for v in (self.x, self.y, self.ex, self.ey))

        lines = [f"Dataset: {getattr(self, 'name', '')}"]
        try:
            lines.append(f"filename: {self.filename}")
            n = len(self.x)
            lines.append(f"length  : {n}")
            lines.append("x\ty\terror-x\terror-y")
            if n > 10:
                lines += [row(i) for i in range(3)] + ["...."] + [row(i) for i in range(n - 2, n)]
            else:
                lines += [row(i) for i in range(n)]
        except (AttributeError, KeyError, TypeError, IndexError) as e:
            import logging

            logging.debug(f"Error in Dataset.__str__: {e}")
            lines.append("This curve does not have complete data...")
        return "\n".join(lines) + "\n"

    def to_dict(
        self,
        remove_protected: bool = False,
        copy_values: bool = True,
        convert_values_to_elementary: bool = False,
        skip_qt_widgets: bool = False,
    ) -> typing.Dict:
        """Serialize the curve to a dict, including error arrays and mask.

        Parameters
        ----------
        remove_protected : bool
            Whether to omit protected attributes.
        copy_values : bool
            Whether to copy values.
        convert_values_to_elementary : bool
            Whether to convert to elementary types.

        Returns
        -------
        dict
            Dictionary with keys ``'ex'``, ``'ey'``, ``'mask'`` plus
            keys from the parent :meth:`chisurf.core.curve.Curve.to_dict`.
        """
        d = super().to_dict(
            remove_protected=remove_protected,
            copy_values=copy_values,
            convert_values_to_elementary=convert_values_to_elementary,
            skip_qt_widgets=skip_qt_widgets,
        )
        # The FitDataset half is rebuilt from these arrays, not serialized.
        d.pop("this", None)
        d["ex"] = self.ex.tolist()
        d["ey"] = self.ey.tolist()
        d["mask"] = self.mask.tolist()
        return d

    def from_dict(self, v: typing.Dict) -> None:
        """Restore curve state from a dictionary produced by :meth:`to_dict`.

        Parameters
        ----------
        v : dict
            Dictionary containing ``'ex'``, ``'ey'``, and optionally ``'mask'``
            keys with list-of-float values.
        """
        super().from_dict(v)
        self.ex = np.array(v["ex"], dtype=np.float64)
        self.ey = np.array(v["ey"], dtype=np.float64)
        if "mask" in v:
            self.mask = np.array(v["mask"], dtype=np.float64)

    def load(
        self,
        filename: str,
        file_type: str = "csv",
        verbose: bool = False,
        skiprows: int = 0,
        **kwargs,
    ) -> None:
        """Load curve data from a file.

        Supports CSV files with 1–5 columns (x, y, ex, ey, mask).
        Delegates to the parent class for other file types.

        Parameters
        ----------
        filename : str
            Path to the file.
        file_type : str
            File format (``'csv'`` or any format supported by the parent).
        verbose : bool
            Passed to the parent loader for non-CSV formats.
        skiprows : int
            Number of header rows to skip.
        **kwargs
            Additional arguments passed to the file reader.
        """
        if _is_container(filename):
            self._load_container(filename)
            return
        if file_type == "csv":
            csv = chisurf.plugins.core.formats.ascii.Csv()
            csv.load(filename=filename, skiprows=skiprows, file_type=file_type, **kwargs)
            n_col, _ = csv.data.shape
            if n_col == 1:
                self.x = csv.data[0]
                self.y = np.ones_like(self.x)
                self.ex = np.zeros_like(self.x)
                self.ey = np.ones_like(self.y)
            elif n_col == 2:
                self.x = csv.data[0]
                self.y = csv.data[1]
                self.ex = np.zeros_like(self.x)
                self.ey = np.ones_like(self.y)
            elif n_col == 3:
                self.x = csv.data[0]
                self.y = csv.data[1]
                self.ex = np.zeros_like(self.x)
                self.ey = csv.data[2]
            elif n_col == 4:
                self.x = csv.data[0]
                self.y = csv.data[1]
                self.ex = csv.data[2]
                self.ey = csv.data[3]
                self.mask = np.ones_like(self.x)
            elif n_col == 5:
                self.x = csv.data[0]
                self.y = csv.data[1]
                self.ex = csv.data[2]
                self.ey = csv.data[3]
                self.mask = csv.data[4]
            else:
                self.x = np.ones(1)
                self.y = np.ones(1)
                self.ex = np.ones(1)
                self.ey = np.ones(1)
        else:
            super().load(filename=filename, file_type=file_type, verbose=verbose, **kwargs)
        # `load` assigns x/y/ex/ey/mask directly rather than through
        # `set_data`, so without this the Dataset half would still hold what
        # the constructor put there. Third write path, and the one every
        # file-backed curve takes.
        self._sync_dataset()

    def save(
        self,
        filename: str,
        file_type: str = "yaml",
        verbose: bool = False,
        xmin: int | None = None,
        xmax: int | None = None,
    ) -> None:
        """Save the curve data to a file.

        Parameters
        ----------
        filename : str
            Output file path.
        file_type : str
            Output format (``'csv'`` or ``'yaml'``).
        verbose : bool
            If True, print progress information.
        xmin : int, optional
            Start index for a slice of the data to save.
        xmax : int, optional
            End index for a slice of the data to save.
        """
        self.filename = filename
        if file_type in ("pto", "container") or str(filename).endswith(SUFFIX):
            self._save_container(filename, xmin=xmin, xmax=xmax)
        elif file_type == "csv":
            csv = chisurf.plugins.core.formats.ascii.Csv()
            # self[xmin:xmax] now returns (x, y, ex, ey, mask)
            x, y, ex, ey, mask = self[xmin:xmax]
            csv.save(data=np.vstack([x, y, ex, ey, mask]), filename=filename)
        else:
            super().save(filename=filename, file_type=file_type, verbose=verbose)

    #: What this curve *is*, as an ``_mmfdb_artifact.artifact_kind`` term, and
    #: what produced it, as an ``_mmfdb_operation.operation_type`` term.
    #:
    #: The honest general pair. A subclass that knows better — a decay, a
    #: correlation, an anisotropy — should say so, because that is the field a
    #: reader consults to know what it is looking at.
    ARTIFACT_KIND = "model_curve"
    OPERATION_TYPE = "analysis"

    #: Units of the two axes, as ``_mmfdb_column.units`` terms.
    #:
    #: Empty means *unknown*, which is the truthful default: an FCS lag axis is
    #: milliseconds and a TCSPC axis is nanoseconds, nothing about the numbers
    #: says which, and guessing is a mistake that never shows up as an error.
    X_UNITS = ""
    Y_UNITS = ""

    def _save_container(self, filename, *, xmin=None, xmax=None) -> None:
        """Write this curve into a container as a ``curve_point`` artifact.

        One shape for every curve ChiSurf writes, in the same file as the
        measurement it came from. What this replaces is five ChiSurf-authored
        ways to write the same five arrays — CSV, YAML, ``save_xy``, the vv/vh
        stack and the FCS writers — none of which could say what the x axis was
        in, and only one of which kept the mask.
        """
        from chisurf.plugins.core.formats.pto import Measurement, is_measurement

        x, y, ex, ey, mask = self[xmin:xmax]
        path = pathlib.Path(filename)
        opener = (
            Measurement.open(path, writable=True)
            if is_measurement(path)
            else Measurement.create_empty(path)
        )
        with opener as m:
            m.put_curve(
                self.name or path.stem,
                x,
                y,
                artifact_kind=self.ARTIFACT_KIND,
                operation_type=self.OPERATION_TYPE,
                # Written only when they carry information. A curve whose ex is
                # all zeros is saying "no x uncertainty", and a curve that never
                # had one should not say that.
                ex=ex if np.any(ex) else None,
                ey=ey if np.any(ey) else None,
                mask=mask if not np.all(mask) else None,
                x_units=self.X_UNITS,
                y_units=self.Y_UNITS,
            )

    def _load_container(self, filename) -> None:
        """Read this curve back out of a container."""
        from chisurf.plugins.core.formats.pto import Measurement

        found, member = split_address(filename)
        path = found if found is not None else pathlib.Path(filename)
        member = member or ""
        with Measurement.open(path) as m:
            names = [
                o.name
                for o in m.artifacts()
                if m.tag(o.uid, "_mmfdb_artifact.row_grain") == "curve_point"
            ]
            if not names:
                raise ValueError(f"{path} holds no curve")
            if member and member not in names:
                raise ValueError(f"{path} has no curve {member!r}; it holds {', '.join(names)}")
            curve = m.get_curve(member or names[0])
        self.set_data(
            x=curve["x"],
            y=curve["y"],
            ex=curve.get("ex"),
            ey=curve.get("ey"),
            mask=curve.get("mask"),
        )

    def set_data(
        self,
        x: np.ndarray,
        y: np.ndarray,
        ex: np.ndarray | None = None,
        ey: np.ndarray | None = None,
        mask: np.ndarray | None = None,
    ) -> None:
        """Assign x, y, error, and mask arrays to the curve.

        Parameters
        ----------
        x : np.ndarray
            X-values.
        y : np.ndarray
            Y-values.
        ex : np.ndarray, optional
            X-errors (default: ones).
        ey : np.ndarray, optional
            Y-errors (default: ones).
        mask : np.ndarray, optional
            Fit mask (default: ones).
        """
        self.x = x
        self.y = y
        if ex is None:
            ex = np.ones_like(x)
        if ey is None:
            ey = np.ones_like(y)
        if mask is None:
            mask = np.ones_like(y)
        self.ex = ex
        self.ey = ey
        self.mask = mask
        self._sync_dataset()

    def _sync_dataset(self) -> None:
        """Push the arrays into the `IMP.bff.FitDataset` half of this curve.

        `DataCurve` keeps its own numpy arrays and inherits the probability
        calculus -- variance, residuals, objective, uncertainty propagation --
        from `Dataset` rather than growing a second copy of it beside every
        curve class. Two stores mean they can disagree, so this runs wherever
        the arrays change: `set_data`, which every write funnels through, and
        the calculus entry points below, which cost microseconds and remove
        the hazard for a caller who assigned `y` directly.

        The arrays go through the ndarray setters, not the list ones: 316 us
        against 3.9 ms for 117k points. A sync costing more than the
        arithmetic gets skipped, and then the halves drift.

        On the noise family: an `ey` that is present and not all zero is taken
        as a stored variance of `ey**2`; otherwise the values are counts.

        `DataCurve` defaults `ey` to **ones**, and that is deliberate rather
        than an oversight -- zeros would divide into NaN, and ones mean "use
        the differences as they are". The mapping preserves it exactly: a
        stored variance of one gives `(y - model)`, which is what an
        unweighted fit is. So a curve with no measured errors keeps scoring
        the way it always has.

        The one thing it cannot express is the difference between "no errors
        were given" and "the errors are all 1.0", because both arrive here as
        the same array and produce the same arithmetic. Nothing depends on
        telling them apart today.
        """
        if not _HAS_BFF_DATASET:
            return
        # An empty curve is a real thing -- a placeholder before a file is
        # loaded, and the global-fit dataset, which never carries samples of
        # its own -- but it is not a describable `Dataset`: a shape has to
        # have positive extent, and `set_values` refuses one that does not.
        # So an empty curve simply has nothing to sync, and the calculus is
        # asked for only once there is data to ask about.
        if np.asarray(self.y).size == 0:
            return
        _bff.sync_dataset(self, self.y, self.ey, self.x, self.mask)

    # -- copies: the Dataset half is rebuilt by bff, never shared ------------
    #
    # The `IMP.bff.FitDataset` half lives in C++ behind the SWIG pointer
    # `this`, which sits in `__dict__` beside the Python state. It is not
    # state: `sync_dataset` rebuilds it from the arrays. A copy that carried
    # `__dict__` over would hand two curves one C++ object, so a copy leaves
    # the pointer out, gets its own Dataset and syncs it.

    def _python_state(self) -> dict:
        state = dict(self.__dict__)
        state.pop("this", None)
        return state

    def _restored(self, state: dict) -> DataCurve:
        new = self.__class__.__new__(self.__class__)
        if _HAS_BFF_DATASET:
            _bff.FitDataset.__init__(new)
        new.__dict__.update(state)
        chisurf.core.base.Base._uuid_index[str(new.unique_identifier)] = new
        new.lock()
        new._sync_dataset()
        return new

    def __copy__(self):
        state = self._python_state()
        state["meta_data"] = copy.deepcopy(state.get("meta_data", {}))
        return self._restored(state)

    def __deepcopy__(self, memodict=None):
        return self._restored(
            copy.deepcopy(self._python_state(), {} if memodict is None else memodict)
        )

    # -- the calculus, synced first so a direct `y = ...` cannot go stale ----
    def objective(self, model):
        self._sync_dataset()
        if not _HAS_BFF_DATASET:
            raise NotImplementedError(_NO_BFF_DATASET)
        return _bff.FitDataset.objective(self, model)

    def variance(self, model):
        self._sync_dataset()
        if not _HAS_BFF_DATASET:
            raise NotImplementedError(_NO_BFF_DATASET)
        return _bff.FitDataset.variance(self, model)

    def residuals(self, model, kind):
        self._sync_dataset()
        if not _HAS_BFF_DATASET:
            raise NotImplementedError(_NO_BFF_DATASET)
        return _bff.FitDataset.residuals(self, model, kind)

    def set_weights(self, w: np.ndarray):
        """Set y-weights (inverse of y-errors).

        Parameters
        ----------
        w : np.ndarray
            Weight values; ``ey`` is set to ``1 / w``.
        """
        self.ey = 1.0 / w

    def __getitem__(
        self, key: typing.Union[slice, int, np.ndarray, str]
    ) -> typing.Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        """Index or slice the curve columns ``(x, y, ex, ey, mask)``.

        Parameters
        ----------
        key : slice, int, np.ndarray, or str
            Index used to slice each column.

        Returns
        -------
        tuple of np.ndarray
            Five-element tuple ``(x, y, ex, ey, mask)``.
        """
        return self.x[key], self.y[key], self.ex[key], self.ey[key], self.mask[key]


#: The member type of a group: any dataset (a curve, a structure), or a curve
#: in a curve group.
_D = typing.TypeVar("_D", bound=chisurf.core.base.Base)


class DataGroup(chisurf.core.base.Base, MutableSequence[_D]):
    """Container for multiple experimental datasets.

    A mutable sequence of datasets that tracks a *current* dataset and provides
    helpers to export the group to YAML.

    A group is identified like every :class:`~chisurf.core.base.Base` -- by its
    ``unique_identifier`` -- so two groups holding the same curves are two
    groups, and a group is hashable. It used to *be* a ``list``, which compared
    by contents and was unhashable, contradicting the UID it carried; the
    members now live in a list the group holds. Everything callers use from a
    list -- iteration, ``len``, indexing and slicing, ``index``, ``append``,
    ``extend``, ``insert``, ``pop``, ``remove``, ``in`` -- is the
    :class:`~collections.abc.MutableSequence` protocol, which the group
    implements; it is no longer an ``isinstance(x, list)``.
    """

    def __repr__(self):
        """Return ``<DataCurveGroup 'name' [members]>``: the group's name and its curves."""
        name = str(getattr(self, "name", "") or "")
        return f"<{type(self).__name__} {name!r} {self._members!r}>"

    # -- the sequence protocol, over the members ------------------------------
    @overload
    def __getitem__(self, index: int) -> _D: ...

    @overload
    def __getitem__(self, index: slice) -> typing.List[_D]: ...

    def __getitem__(self, index: int | slice) -> _D | typing.List[_D]:
        """Return a member, or a list of members for a slice (as a list did)."""
        return self._members[index]

    @overload
    def __setitem__(self, index: int, value: _D) -> None: ...

    @overload
    def __setitem__(self, index: slice, value: typing.Iterable[_D]) -> None: ...

    def __setitem__(self, index, value) -> None:
        """Replace a member (or a slice of members)."""
        self._members[index] = value

    def __delitem__(self, index: int | slice) -> None:
        """Remove a member (or a slice of members)."""
        del self._members[index]

    def __len__(self) -> int:
        """Return the number of members."""
        return len(self._members)

    def __iter__(self) -> typing.Iterator[_D]:
        """Iterate over the members."""
        return iter(self._members)

    def insert(self, index: int, value: _D) -> None:
        """Insert a member at *index*."""
        self._members.insert(index, value)

    def sort(self, *, key=None, reverse: bool = False) -> None:
        """Sort the members in place, as ``list.sort`` does."""
        self._members.sort(key=key, reverse=reverse)

    def to_dict(
        self,
        remove_protected: bool = False,
        copy_values: bool = True,
        convert_values_to_elementary: bool = False,
        skip_qt_widgets: bool = False,
    ) -> typing.Dict:
        """Serialise the group's own state; the members are serialised by the caller.

        The members live in ``__dict__`` now, where :meth:`Base.to_dict` would
        pick them up; a list subclass kept them out of ``__dict__``, and
        :meth:`to_yaml` adds them under ``data`` itself.
        """
        d = super().to_dict(
            remove_protected=remove_protected,
            copy_values=copy_values,
            convert_values_to_elementary=convert_values_to_elementary,
            skip_qt_widgets=skip_qt_widgets,
        )
        if d is self.__dict__:
            d = dict(d)
        d.pop("_members", None)
        return d

    def __getstate__(self):
        """Pickle the members and the selection along with Base's state."""
        state = super().__getstate__()
        state["_members"] = list(self._members)
        state["_current_dataset"] = self._current_dataset
        return state

    def __copy__(self):
        """Shallow copy with its own member list (same members, same identity)."""
        c = super().__copy__()
        c.__dict__["_members"] = list(self._members)
        return c

    @property
    def names(self) -> typing.List[str]:
        """Return the names of all datasets in this group."""
        return [d.name for d in self]

    @property
    def current_dataset(self) -> _D:
        """Return the currently selected dataset.

        Raises
        ------
        IndexError
            If the group is empty.
        """
        if len(self) == 0:
            raise IndexError("Empty DataGroup has no current dataset")
        return self[self._current_dataset]

    @current_dataset.setter
    def current_dataset(self, i: int):
        """Set the index of the current (active) dataset.

        Parameters
        ----------
        i : int
            Index into this group.
        """
        self._current_dataset = i

    @property
    def name(self) -> str:
        """Return the group name, falling back to the current dataset's name.

        The fallback was unreachable: ``Base.__init__`` stamps
        ``self.__class__.__name__`` into ``__dict__['name']`` whenever no name
        is passed, so the ``KeyError`` branch could never be taken and every
        unnamed group called itself ``ExperimentDataCurveGroup``. That is what
        the dataset list showed after loading an FCS file. A stamped class name
        is not a name anyone chose, so it counts as absent here.
        """
        name = self.__dict__.get("name")
        if name and name != type(self).__name__:
            return name
        if len(self) == 0:
            # Nothing to fall back to, so the stamp stands.
            return name or "Empty group"
        return self.names[self._current_dataset]

    @name.setter
    def name(self, v: str) -> None:
        """Name the group explicitly, overriding the fallback.

        The getter reads ``self.__dict__['name']`` first, so a group is meant to
        carry a name of its own; without a setter nothing could ever put one
        there and ``group.name = ...`` raised ``AttributeError: can't set
        attribute`` — which is what grouping datasets does.
        """
        self.__dict__["name"] = str(v)

    @property
    def filename(self) -> str:
        """Return the filename of the first dataset in the group."""
        if len(self) == 0:
            return "Empty group"
        first = self[0]
        fn = getattr(first, "_filename", None)
        if fn:
            return fn
        return getattr(first, "filename", str(first.name))

    def to_yaml(
        self,
        remove_protected: bool = False,
        convert_values_to_elementary: bool = True,
        skip_qt_widgets: bool = False,
    ):
        """Serialize the group (including all contained datasets) to a YAML string.

        Parameters
        ----------
        remove_protected : bool
            Whether to omit protected attributes.
        convert_values_to_elementary : bool
            Whether to convert compound types to elementary types.
        skip_qt_widgets : bool
            If True, skip Qt widgets during serialization.

        Returns
        -------
        str
            YAML-formatted string.
        """
        d = self.to_dict(
            remove_protected=remove_protected,
            convert_values_to_elementary=convert_values_to_elementary,
            skip_qt_widgets=skip_qt_widgets,
        )
        data = [
            d.to_dict(
                remove_protected=remove_protected,
                convert_values_to_elementary=convert_values_to_elementary,
                skip_qt_widgets=skip_qt_widgets,
            )
            for d in self
        ]
        d["data"] = data
        return yaml.dump(data=d)

    def append(self, dataset: _D):
        """Append a dataset (or list of datasets) to the group.

        Only :class:`ExperimentalData` instances are accepted; others
        are silently ignored.

        Parameters
        ----------
        dataset : ExperimentalData or list
            Dataset(s) to append.
        """
        if isinstance(dataset, ExperimentalData):
            self._members.append(dataset)
        elif isinstance(dataset, (list, tuple, DataGroup)):
            for d in dataset:
                if isinstance(d, ExperimentalData):
                    self._members.append(d)

    def __init__(self, seq: typing.Iterable = (), *args, **kwargs):
        # Directly into __dict__: Base.__setattr__ routes through properties,
        # and the members must exist before anything (a name lookup) reads them.
        self.__dict__["_members"] = list(seq)
        self._current_dataset = 0
        chisurf.core.base.Base.__init__(self, *args, **kwargs)


class DataCurveGroup(DataGroup[DataCurve]):
    """Data group whose elements are :class:`DataCurve` instances.

    Convenience properties proxy ``x``, ``y``, ``ex`` and ``ey`` to the
    current dataset.
    """

    @property
    def x(self) -> np.ndarray:
        """Return the x-values of the current dataset."""
        return self.current_dataset.x

    @x.setter
    def x(self, v: np.ndarray):
        """Set the x-values of the current dataset."""
        self.current_dataset.x = v

    @property
    def y(self) -> np.ndarray:
        """Return the y-values of the current dataset."""
        return self.current_dataset.y

    @y.setter
    def y(self, v: np.ndarray):
        """Set the y-values of the current dataset."""
        self.current_dataset.y = v

    @property
    def ex(self) -> np.ndarray:
        """Return the x-errors of the current dataset."""
        return self.current_dataset.ex

    @ex.setter
    def ex(self, v: np.ndarray):
        """Set the x-errors of the current dataset."""
        self.current_dataset.ex = v

    @property
    def ey(self) -> np.ndarray:
        """Return the y-errors of the current dataset."""
        return self.current_dataset.ey

    @ey.setter
    def ey(self, v: np.ndarray):
        """Set the y-errors of the current dataset."""
        self.current_dataset.ey = v

    @property
    def mask(self) -> np.ndarray:
        """Return the fit mask of the current dataset."""
        return self.current_dataset.mask

    @mask.setter
    def mask(self, v: np.ndarray):
        """Set the fit mask of the current dataset."""
        self.current_dataset.mask = v

    def __str__(self):
        """Return the summaries of the member datasets, separated by rules."""
        return "------\n".join(str(d) for d in self)

    def __getitem__(self, key):
        """Index or slice the group, returning 5-tuple for slices.

        Parameters
        ----------
        key : slice, int, np.ndarray, or str
            Index or slice.

        Returns
        -------
        tuple or DataCurve
            A 5-tuple ``(x, y, ex, ey, mask)`` for slices, or a
            :class:`DataCurve` for integer/string keys.
        """
        if isinstance(key, slice):
            return self.x[key], self.y[key], self.ex[key], self.ey[key], self.mask[key]
        return super().__getitem__(key)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)


class ExperimentDataGroup(DataGroup[_D]):
    """Data group specialized for experiment-based datasets."""

    @property
    def setup(self):
        """Return the setup of the current dataset."""
        if len(self) == 0:
            return getattr(self, "_setup", None)
        return self[self._current_dataset].setup

    @setup.setter
    def setup(self, v):
        self._setup = v
        for item in self:
            try:
                item.setup = v
            except (AttributeError, TypeError):
                pass

    @property
    def experiment(self):
        """Return the experiment of the current dataset."""
        if len(self) == 0:
            return getattr(self, "_experiment", None)
        return self[self._current_dataset].experiment

    @experiment.setter
    def experiment(self, v):
        self._experiment = v
        for item in self:
            try:
                item.experiment = v
            except (AttributeError, TypeError):
                pass

    @property
    def data_kind(self) -> str:
        """Return the data_kind of the group, falling back to member kind."""
        if hasattr(self, "_data_kind") and self._data_kind:
            return self._data_kind
        if len(self) > 0:
            member = self[self._current_dataset]
            kind = getattr(member, "data_kind", None)
            if kind:
                return str(kind)
            from chisurf.core.data_kinds import kind_of

            k = kind_of(member)
            if k:
                return str(k)
        return ""

    @data_kind.setter
    def data_kind(self, v: str):
        self._data_kind = str(v or "")
        for item in self:
            try:
                item.data_kind = self._data_kind
            except (AttributeError, TypeError):
                pass

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)


class ExperimentDataCurveGroup(ExperimentDataGroup[DataCurve], DataCurveGroup):
    """Hybrid group combining experimental metadata and curve access."""

    @property
    def setup(self):
        """Return the setup of the first dataset in the group."""
        return self[0].setup

    @setup.setter
    def setup(self, v):
        # TODO: needs docstring — setter is a no-op; unclear why it exists
        pass

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)


class LinkedDataset(ExperimentalData):
    """A dataset whose data stays in a file (or a container member) the workspace points at.

    It is never read into memory as a whole and never copied: the project keeps its
    :mod:`link <chisurf.core.project.links>` (address, size, sha256). ``data_kind`` is what it is
    (``"photons"``, ``"bursts"``, ``"image"`` — :mod:`chisurf.core.data_kinds`). After a project
    is opened, ``link_status`` says whether the file was found and matches (``"ok"``), or why not;
    ``link_problem`` is that sentence for the user.
    """

    data_kind = ""

    def __init__(
        self,
        address: str,
        *,
        data_kind: str,
        link: dict | None = None,
        name: str | None = None,
        unique_identifier: str | None = None,
        result_of: str = "",
        **kwargs,
    ):
        self._address = canonical_address(address)
        super().__init__(
            filename="None",
            embed_data=False,
            name=name or pathlib.PurePath(self._address).name,
            unique_identifier=unique_identifier,
            **kwargs,
        )
        self.data_kind = str(data_kind)
        #: The uid of the dataset this one is a result of (a burst run of a photon stream): the
        #: workspace shows it as that dataset's child row, of that dataset's experiment.
        self.result_of: str = str(result_of or "")
        if link is None:
            from chisurf.core.project.links import add_link

            link = add_link(self._address)
        self.link: dict = dict(link)
        self.link_status = "ok"
        self.link_problem = ""

    @property
    def address(self) -> str:
        """Where the data is read from: a file path or a container member's address."""
        return self._address

    @address.setter
    def address(self, value: str) -> None:
        self._address = canonical_address(value)

    # The source shown and saved is the address; the file is never read into the dataset.
    @property
    def filename(self) -> str:
        """The dataset's address (the workspace's Source column)."""
        return getattr(self, "_address", "")

    @filename.setter
    def filename(self, value: str) -> None:
        if value not in (None, "", "None"):
            self._address = canonical_address(value)

    @property
    def resolved(self) -> bool:
        """Whether the linked file was found and matches."""
        return self.link_status == "ok"

    @property
    def read_address(self) -> str:
        """Where the data is read from now: :attr:`address`, or, for an MMFDB object
        (``mmfdb://...``), its copy in the local link cache once fetched."""
        from chisurf.core.project.remote_links import is_remote

        if not is_remote(self.link):
            return self._address
        from chisurf.core.project.links import resolve

        resolution = resolve(self.link)
        if not resolution.ok:
            raise FileNotFoundError(resolution.reason or f"{self._address} is not fetched yet")
        return str(resolution.address)

    def recheck(self) -> str:
        """Resolve the link again (after a fetch, a sign-in or a repair); returns the new status."""
        from chisurf.core.project.links import resolve

        resolution = resolve(self.link)
        self.link_status, self.link_problem = resolution.status, resolution.reason
        return self.link_status


class ImageDataset(LinkedDataset):
    """An image in the workspace, in one of two representations (the *Imaging* experiment).

    ``representation`` says which: ``"photons"`` -- photon events with a position (a scanning
    confocal TTTR stream with line/frame markers, or a photon-counting camera): the photons stay
    linked like a photon stream and an image is built on demand with the binning a tool chooses
    (:meth:`photons`); ``"intensity"`` -- frames of pixel values (a TIFF stack).
    """

    data_kind = "image"
    #: The two representations, in the order the workspace names them.
    REPRESENTATIONS = ("photons", "intensity")

    def __init__(
        self,
        address: str,
        *,
        representation: str,
        link: dict | None = None,
        header_json: str = "",
        **kwargs,
    ):
        if representation not in self.REPRESENTATIONS:
            raise ValueError(f"unknown image representation {representation!r}")
        super().__init__(address, data_kind="image", link=link, **kwargs)
        self.representation = str(representation)
        self.header_json = str(header_json or "")
        if self.header_json:
            self.meta_data["tttr_header_json"] = self.header_json

    @classmethod
    def from_address(cls, address: str, **kwargs) -> ImageDataset:
        """Import the image at *address*, detecting its representation from what the file is."""
        from chisurf.plugins.core.formats.address import container_of
        from chisurf.plugins.core.formats.classify import is_photon_image

        source = container_of(str(address)) or str(address)
        if is_photon_image(source):
            from chisurf.plugins.core.formats.staging import open_tttr

            try:
                header = open_tttr(str(address)).header.json
            except Exception:  # noqa: BLE001 - the listing works without it
                header = ""
            return cls(str(address), representation="photons", header_json=header, **kwargs)
        return cls(str(address), representation="intensity", **kwargs)

    def photons(self):
        """Open the photon events of a photon image (``tttrlib.TTTR``); an intensity image has none."""
        if self.representation != "photons":
            raise TypeError(f"{self.name} is an intensity image: it holds no photons")
        if not self.resolved:
            raise FileNotFoundError(self.link_problem or f"{self.address} is not available")
        from chisurf.plugins.core.formats.staging import open_tttr

        return open_tttr(self.read_address)


class PhotonStreamDataset(LinkedDataset):
    """A single-photon (TTTR) stream in the workspace: the file stays where it is.

    Holds what the workspace lists without opening the photons again — the tttr header (JSON), the
    routing channels, the number of photons and the duration; :meth:`photons` opens the stream
    lazily through :func:`chisurf.plugins.core.formats.staging.open_tttr` (cached, staged when slow).
    """

    data_kind = "photons"

    def __init__(
        self,
        address: str,
        *,
        link: dict | None = None,
        header_json: str = "",
        channels: typing.Sequence[int] = (),
        n_photons: int = 0,
        duration_s: float = 0.0,
        name: str | None = None,
        unique_identifier: str | None = None,
        **kwargs,
    ):
        super().__init__(
            address,
            data_kind="photons",
            link=link,
            name=name,
            unique_identifier=unique_identifier,
            **kwargs,
        )
        self.header_json = str(header_json or "")
        self.channels = [int(c) for c in channels]
        self.n_photons = int(n_photons)
        self.duration_s = float(duration_s)
        if self.header_json:
            self.meta_data["tttr_header_json"] = self.header_json

    @classmethod
    def from_address(cls, address: str, **kwargs) -> PhotonStreamDataset:
        """Import the photon stream at *address*: read its header and channels once, link the file."""
        from chisurf.plugins.core.formats.photon_views import photon_column
        from chisurf.plugins.core.formats.staging import open_tttr

        tttr = open_tttr(str(address))
        try:
            header_json = tttr.header.json
        except Exception:
            header_json = ""
        routing = photon_column(tttr, "routing_channels")
        macro = photon_column(tttr, "macro_times")
        try:
            resolution = float(tttr.header.macro_time_resolution)
        except Exception:
            resolution = 0.0
        duration = float(macro[-1] - macro[0]) * resolution if macro.size > 1 else 0.0
        return cls(
            str(address),
            header_json=header_json,
            channels=sorted({int(c) for c in np.unique(routing)}),
            n_photons=int(routing.size),
            duration_s=duration,
            **kwargs,
        )

    def photons(self):
        """Open the photon stream (``tttrlib.TTTR``); refuses an unresolved link."""
        if not self.resolved:
            raise FileNotFoundError(self.link_problem or f"{self.address} is not available")
        from chisurf.plugins.core.formats.staging import open_tttr_joined

        files = self.meta_data.get("files")
        return open_tttr_joined(files if files and len(files) > 1 else [self.read_address])


def get_data(
    curve_type: str = "experiment",
    data_set: typing.List[chisurf.core.data.ExperimentalData] | None = None,
    excludes_names: typing.List[str] | None = None,
) -> typing.List[ExperimentalData | ExperimentDataGroup]:
    """Return experimental datasets, optionally excluding some by name.

    Parameters
    ----------
    curve_type : str
        if this value is set to `experiment` only curves
        that are experimental curves, i.e., curves that inherit from
        `experiments.data.ExperimentalData` are returned.
    data_set : list
        A list containing the
    excludes_names : list
        A list containing names that should be excluded (default:
        ["Global-fit"]).

    Returns
    -------
    list
        A list containing datasets. If ``curve_type`` is ``'experiment'``
        only objects inheriting from :class:`ExperimentalData` or
        :class:`ExperimentDataGroup` are returned.

    Examples
    --------
    >>> from chisurf.core.data import ExperimentalData, get_data
    >>> d1 = ExperimentalData(name='A')
    >>> d2 = ExperimentalData(name='Global-fit')
    >>> [d.name for d in get_data(curve_type='experiment', data_set=[d1, d2])]
    ['A']

    """
    if excludes_names is None:
        excludes_names = ["Global-fit"]
    if data_set is None:
        # Iterating the default raised a TypeError.
        data_set = []
    if curve_type == "experiment":
        return [
            d
            for d in data_set
            if (
                (isinstance(d, ExperimentalData) or isinstance(d, ExperimentDataGroup))
                and d.name not in excludes_names
            )
        ]
    else:  # elif curve_type == 'all':
        return [
            d
            for d in data_set
            if isinstance(d, ExperimentalData) or isinstance(d, ExperimentDataGroup)
        ]


def ensure_unique_dataset_uids(dataset: typing.Any, existing_datasets: typing.Any) -> None:
    """Ensure *dataset* and its member curves have scientific UIDs distinct from *existing_datasets*."""
    import uuid

    existing: set[str] = set()
    for d in existing_datasets or ():
        if d is dataset:
            continue
        uid = getattr(d, "unique_identifier", None)
        if uid:
            existing.add(str(uid))
        if isinstance(d, (DataGroup, list, tuple)):
            for m in d:
                muid = getattr(m, "unique_identifier", None)
                if muid:
                    existing.add(str(muid))

    uid = getattr(dataset, "unique_identifier", None)
    if not uid or str(uid) in existing:
        new_uid = str(uuid.uuid4())
        try:
            dataset.unique_identifier = new_uid
        except Exception:
            pass
        existing.add(str(getattr(dataset, "unique_identifier", new_uid)))
    else:
        existing.add(str(uid))

    if isinstance(dataset, (DataGroup, list, tuple)):
        for m in dataset:
            muid = getattr(m, "unique_identifier", None)
            if not muid or str(muid) in existing:
                new_muid = str(uuid.uuid4())
                try:
                    m.unique_identifier = new_muid
                except Exception:
                    pass
                existing.add(str(getattr(m, "unique_identifier", new_muid)))
            else:
                existing.add(str(muid))
