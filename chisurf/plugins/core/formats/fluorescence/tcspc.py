from __future__ import annotations

import os

import numpy as np

import chisurf.core.data
import chisurf.core.fluorescence
import chisurf.plugins.core.formats
from chisurf import typing


def _safe_float(
    value: typing.Any, default: typing.Optional[float] | None = None
) -> typing.Optional[float]:
    """Convert a value to float, returning default on failure.

    Parameters
    ----------
    value : any
        Value to convert.
    default : float, optional
        Fallback value.

    Returns
    -------
    float or None
    """
    try:
        if value is None:
            return default
        return float(value)
    except Exception:
        return default


def _annotate_anisotropy_meta(data_group, g_factor, l1, l2, source: str):
    """Annotate anisotropy calibration metadata on a DataCurveGroup.

    Parameters
    ----------
    data_group : DataCurveGroup
        The data group to annotate.
    g_factor : float or None
        G-factor for anisotropy correction.
    l1, l2 : float or None
        L-factor calibration values.
    source : str
        Source description of the calibration.
    """
    group_meta = getattr(data_group, "meta_data", None)
    if not isinstance(group_meta, dict):
        group_meta = {}
        data_group.meta_data = group_meta

    if g_factor is not None:
        group_meta["g_factor"] = float(g_factor)
    if l1 is not None:
        group_meta["l1"] = float(l1)
    if l2 is not None:
        group_meta["l2"] = float(l2)
    group_meta["anisotropy_calibration_source"] = source

    try:
        for curve in data_group:
            curve_meta = getattr(curve, "meta_data", None)
            if not isinstance(curve_meta, dict):
                curve_meta = {}
                curve.meta_data = curve_meta
            if g_factor is not None:
                curve_meta.setdefault("g_factor", float(g_factor))
            if l1 is not None:
                curve_meta.setdefault("l1", float(l1))
            if l2 is not None:
                curve_meta.setdefault("l2", float(l2))
            curve_meta.setdefault("anisotropy_calibration_source", source)
    except Exception:
        pass


def _describe(curve) -> None:
    """Say what a decay is and what its axes are in.

    ``x`` is ``arange(n) * dt`` and ``dt`` is nanoseconds, so the axis is
    nanoseconds — a fact the numbers do not carry and that a reader would
    otherwise have to infer from which function produced the curve.
    """
    curve.X_UNITS = "nanoseconds"
    curve.Y_UNITS = "counts"
    curve.ARTIFACT_KIND = "tcspc_decay"
    curve.OPERATION_TYPE = "tcspc_curve_load"


def read_tcspc_csv(
    filename: str | None = None,
    skiprows: int | None = None,
    rebin: typing.Tuple[int, int] = (1, 1),
    dt: float = 1.0,
    matrix_columns: typing.Tuple[int, ...] = (0, 1),
    use_header: bool = False,
    is_vv_vh: bool = False,
    polarization: str = "vm",
    g_factor: float = 1.0,
    l1: float = 0.0,
    l2: float = 0.0,
    experiment: chisurf.core.experiments.core.Experiment | None = None,
    file_type: str = "csv",
    colspecs=None,
    delimiter: str | None = None,
    col_ex: int = 0,
    col_ey: int = 0,
    error_x_on: bool = False,
    error_y_on: bool = False,
    x_on: bool = True,
    *args,
    **kwargs,
) -> chisurf.core.data.DataCurveGroup:
    """Read TCSPC data from a CSV or VV/VH file.

    Parameters
    ----------
    filename : str, optional
        Path to the data file.
    skiprows : int, optional
        Number of rows to skip.
    rebin : tuple of int
        Rebinning factors (x, y).
    dt : float
        Time bin width in nanoseconds.
    matrix_columns : tuple of int
        Column indices for x and y data.
    use_header : bool
        Whether to use header row.
    is_vv_vh : bool
        If True, read as VV/VH format.
    polarization : str
        Polarization channel ('vm', 'vv', 'vh', 'vv/vh').
    g_factor : float
        G-factor for anisotropy correction.
    l1, l2 : float
        L-factor calibration parameters.
    experiment : Experiment, optional
        Experiment to associate with the data.

    Returns
    -------
    DataCurveGroup
        DataCurveGroup containing the TCSPC curves.
    """
    if filename is None:
        raise ValueError("read_tcspc_csv needs a filename")
    # Load data
    rebin_x, rebin_y = rebin

    if is_vv_vh:
        infer_delimiter = False
        mc = None
    else:
        mc = matrix_columns
        infer_delimiter = True

    if is_vv_vh and (error_x_on or error_y_on):
        raise ValueError("explicit error columns require an ordinary CSV decay")
    if (error_x_on or error_y_on) and (mc is None or len(mc) != 2):
        raise ValueError("explicit error columns require one selected X/Y pair")
    selected = list(mc) if mc is not None else None
    if selected is not None:
        if error_x_on:
            selected.append(int(col_ex))
        if error_y_on:
            selected.append(int(col_ey))
    csvSetup = chisurf.plugins.core.formats.ascii.Csv(
        *args, file_type=file_type, colspecs=colspecs, **kwargs
    )
    csvSetup.load(
        filename,
        skiprows=skiprows,
        use_header=use_header,
        usecols=selected,
        delimiter=delimiter,
        file_type=file_type,
        infer_delimiter=infer_delimiter,
    )
    data = csvSetup.data
    supplied_ex = supplied_ey = None
    error_index = 2
    if error_x_on:
        supplied_ex = np.asarray(data[error_index], dtype=float)
        error_index += 1
    if error_y_on:
        supplied_ey = np.asarray(data[error_index], dtype=float)
    if error_x_on or error_y_on:
        data = data[:2]

    calibration_source = "reader"

    if is_vv_vh:
        # Read vv_vh file with the new format
        from chisurf.plugins.core.formats.vv_vh import read_vv_vh

        # Read the data with metadata
        channels, meta = read_vv_vh(filename, split=True, return_metadata=True)

        # Get available channels
        available_channels = list(channels.keys())

        # Get anisotropy calibration from metadata if available
        meta_g = _safe_float(meta.get("g_factor", None), None)
        meta_l1 = _safe_float(meta.get("l1", None), None)
        meta_l2 = _safe_float(meta.get("l2", None), None)
        if meta_g is not None:
            g_factor = meta_g
            calibration_source = "vv_vh_metadata"
        if meta_l1 is not None:
            l1 = meta_l1
            calibration_source = "vv_vh_metadata"
        if meta_l2 is not None:
            l2 = meta_l2
            calibration_source = "vv_vh_metadata"

        # Convert data to numpy arrays
        n_data_sets = 1  # Default to 1 dataset

        # Handle different polarization cases
        if polarization == "vv":
            if "VV" not in available_channels:
                raise ValueError("VV channel not found in the vv_vh file")
            y = channels["VV"]
            if y.ndim == 1:
                y = y.reshape(1, -1)
                n_data_sets = 1
            else:
                n_data_sets = y.shape[0]
            ey = chisurf.core.fluorescence.tcspc.counting_noise(decay=y)

        elif polarization == "vh":
            if "VH" not in available_channels:
                raise ValueError("VH channel not found in the vv_vh file")
            y = channels["VH"]
            if y.ndim == 1:
                y = y.reshape(1, -1)
                n_data_sets = 1
            else:
                n_data_sets = y.shape[0]

            # Apply integer VH shift if provided by data_reader
            data_reader = kwargs.get("data_reader", None)
            vh_shift = int(getattr(data_reader, "vh_shift", 0) or 0)
            if vh_shift != 0:
                if vh_shift > 0:
                    # Shift to the right: prepend zeros and trim end
                    pad = ((0, 0), (vh_shift, 0)) if n_data_sets > 1 else ((vh_shift, 0),)
                    y = np.pad(y, pad, mode="constant")
                    y = y[:, :-vh_shift] if n_data_sets > 1 else y[:-vh_shift]
                else:
                    # Shift to the left: append zeros and trim beginning
                    s = abs(vh_shift)
                    pad = ((0, 0), (0, s)) if n_data_sets > 1 else ((0, s),)
                    y = np.pad(y, pad, mode="constant")
                    y = y[:, s:] if n_data_sets > 1 else y[s:]

            ey = chisurf.core.fluorescence.tcspc.counting_noise(decay=y)

        elif polarization == "vm":
            if "VM" not in available_channels:
                # Calculate VM from VV and VH if not directly available
                if "VV" not in available_channels or "VH" not in available_channels:
                    raise ValueError(
                        "VM channel not found and cannot be calculated (missing VV or VH)"
                    )
                vv = channels["VV"]
                vh = channels["VH"]
                y = vv + 2.0 * g_factor * vh
            else:
                y = channels["VM"]

            if y.ndim == 1:
                y = y.reshape(1, -1)
                n_data_sets = 1
            else:
                n_data_sets = y.shape[0]

            ey = chisurf.core.fluorescence.tcspc.counting_noise(decay=y)

        elif polarization == "vv/vh":
            if "VV" not in available_channels or "VH" not in available_channels:
                raise ValueError("Both VV and VH channels are required for vv/vh polarization")

            vv = channels["VV"]
            vh = channels["VH"]

            # Handle single dataset case
            if vv.ndim == 1:
                vv = vv.reshape(1, -1)
                vh = vh.reshape(1, -1)
                n_data_sets = 1
            else:
                n_data_sets = vv.shape[0]

            # Stack VV and VH channels - this creates 2-channel stacked data
            y = np.vstack([vv, vh])

            # Calculate errors
            e1 = chisurf.core.fluorescence.tcspc.counting_noise(decay=vv)
            e2 = chisurf.core.fluorescence.tcspc.counting_noise(decay=vh)
            ey = np.vstack([e1, e2])

            # For VV,VH stacked data, we have 2 channels (VV and VH) regardless of n_data_sets

        else:  # Default to VM calculation
            if "VM" in available_channels:
                y = channels["VM"]
            elif "VV" in available_channels and "VH" in available_channels:
                vv = channels["VV"]
                vh = channels["VH"]
                y = vv + 2.0 * g_factor * vh
            else:
                raise ValueError(
                    "Cannot determine polarization. Available channels: "
                    + ", ".join(available_channels)
                )

            if y.ndim == 1:
                y = y.reshape(1, -1)
                n_data_sets = 1
            else:
                n_data_sets = y.shape[0]

            ey = chisurf.core.fluorescence.tcspc.counting_noise(decay=y)

        # Apply rebinning
        n_data_points = y.shape[-1]
        new_channels = int(n_data_points / rebin_y)

        # For VV,VH stacked data, use n_channels=2, otherwise use n_data_sets
        if polarization == "vv/vh":
            n_rebin_groups = 2  # VV and VH channels
        else:
            n_rebin_groups = n_data_sets

        # Reshape and sum for rebinning
        if n_rebin_groups > 1:
            y = y.reshape([n_rebin_groups, new_channels, rebin_y]).sum(axis=2)
            ey = ey.reshape([n_rebin_groups, new_channels, rebin_y]).sum(axis=2)
        else:
            y = y.reshape([1, new_channels, rebin_y]).sum(axis=2)
            ey = ey.reshape([1, new_channels, rebin_y]).sum(axis=2)

        n_data_points = y.shape[1]
        x = np.arange(n_data_points, dtype=np.float64) * dt
    else:
        x = (data[0] if x_on else np.arange(data.shape[1], dtype=float)) * dt
        y = data[1:]

        n_datasets, n_data_points = y.shape
        n_data_points = int(n_data_points / rebin_y)
        try:
            y = y.reshape([n_datasets, n_data_points, rebin_y]).sum(axis=2)
            ey = chisurf.core.fluorescence.tcspc.counting_noise(y)
            if supplied_ey is not None:
                ey = np.sqrt(np.square(supplied_ey).reshape(1, n_data_points, rebin_y).sum(axis=2))
            x = np.average(x.reshape([n_data_points, rebin_y]), axis=1) / rebin_y
        except ValueError:
            print("Cannot reshape array")

    # TODO: in future adaptive binning of time axis
    # from scipy.stats import binned_statistic
    # dt = xn[1]-xn[0]
    # xb = np.logspace(np.log10(dt), np.log10(np.max(xn)), 512)
    # tmp = binned_statistic(xn, yn, statistic='sum', bins=xb)
    # xn = xb[:-1]
    # print xn
    # yn = tmp[0]
    # print tmp[1].shape

    # rebin along x-axis
    y_rebin = np.zeros_like(y)
    ib = 0
    for ix in range(0, y.shape[0], rebin_x):
        y_rebin[ib] += y[ix : ix + rebin_x, :].sum(axis=0)
        ib += 1
    y_rebin = y_rebin[:ib, :]
    data_curves = list()
    n_data_sets = y_rebin.shape[0]
    # A curve is named after its file, not its path: the full path filled the
    # dataset list, the fit titles and the IRF field with the directory.
    fn = os.path.basename(str(csvSetup.filename)) or str(csvSetup.filename)
    ex = np.zeros(x.shape)  # Initialize ex variable
    if supplied_ex is not None:
        ex = np.sqrt(np.square(supplied_ex * dt).reshape(-1, rebin_y).sum(axis=1)) / rebin_y**2
    if supplied_ey is not None and rebin_x != 1:
        ey = np.asarray(
            [
                np.sqrt(np.square(ey[i : i + rebin_x]).sum(axis=0))
                for i in range(0, ey.shape[0], rebin_x)
            ]
        )

    # Create descriptive names based on polarization type
    if is_vv_vh and polarization == "vv/vh":
        # For VV/VH stacked data, create VV and VH names
        if n_data_sets >= 2:
            base_name = fn
            # Add polarization suffixes
            polarization_names = ["VV", "VH"]
            for i, yi in enumerate(y_rebin[:2]):  # Only take first 2 for VV/VH
                eyi = ey[i]
                name = f"{base_name} {polarization_names[i]}"
                data = chisurf.core.data.DataCurve(
                    x=x, y=yi, ex=ex, ey=eyi, experiment=experiment, name=name, **kwargs
                )
                data.filename = filename
                data.meta_data["polarization"] = polarization_names[i].lower()
                _describe(data)
                data_curves.append(data)
        else:
            # Fallback for single dataset
            name = f"{fn} VV"  # Default to VV if only one dataset
            data = chisurf.core.data.DataCurve(
                x=x, y=y_rebin[0], ex=ex, ey=ey[0], experiment=experiment, name=name, **kwargs
            )
            data.filename = filename
            data.meta_data["polarization"] = "vv"
            _describe(data)
            data_curves.append(data)
    elif is_vv_vh and polarization in ["vv", "vh", "vm"]:
        # For single polarization data
        pol_name = polarization.upper()
        if n_data_sets > 1:
            for i, yi in enumerate(y_rebin):
                eyi = ey[i]
                name = f"{fn} {pol_name}_{i + 1}"
                data = chisurf.core.data.DataCurve(
                    x=x, y=yi, ex=ex, ey=eyi, experiment=experiment, name=name, **kwargs
                )
                data.filename = filename
                data.meta_data["polarization"] = polarization
                _describe(data)
                data_curves.append(data)
        else:
            name = f"{fn} {pol_name}"
            data = chisurf.core.data.DataCurve(
                x=x, y=y_rebin[0], ex=ex, ey=ey[0], experiment=experiment, name=name, **kwargs
            )
            data.filename = filename
            data.meta_data["polarization"] = polarization
            _describe(data)
            data_curves.append(data)
    else:
        # Original naming logic for non-vv_vh or other cases
        for i, yi in enumerate(y_rebin):
            eyi = ey[i]
            if n_data_sets > 1:
                name = f"{fn} {i:d}_{n_data_sets:d}"
            else:
                name = fn
            data = chisurf.core.data.DataCurve(
                x=x, y=yi, ex=ex, ey=eyi, experiment=experiment, name=name, **kwargs
            )
            data.filename = filename
            _describe(data)
            data_curves.append(data)
    data_group = chisurf.core.data.DataCurveGroup(data_curves, fn)
    _annotate_anisotropy_meta(
        data_group=data_group, g_factor=g_factor, l1=l1, l2=l2, source=calibration_source
    )
    return data_group
