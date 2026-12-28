"""Reading binned traces for hidden-Markov-model analysis.

Click-free on purpose: the GUI's view model loads traces through this module,
and the web release ships no :mod:`click` -- a GUI that reached for the CLI
module for one loader made the tool unopenable there (``ModuleNotFoundError:
No module named 'click'``). The CLI imports this; nothing imports the CLI.
"""

from __future__ import annotations

import pathlib

import numpy as np

__all__ = ["load_trace"]


#: Columns of a trace table that are no detection channel.
_NOT_COUNTS = {"time_s", "hmm_state"}


def _is_number(text: str) -> bool:
    try:
        float(text)
    except ValueError:
        return False
    return True


def load_trace(path: str) -> np.ndarray:
    """Load a binned trace from ``.npy`` or a delimited text file.

    Parameters
    ----------
    path : str
        File to read. ``.npy`` is loaded as-is; anything else is parsed as
        delimited text, comma-separated if the first non-comment line contains
        a comma. A first line that is not all numbers names the columns: the time
        (``time_s``) and the state (``HMM_State``) that the trace browser writes
        beside the counts are left out.

    Returns
    -------
    numpy.ndarray
        Trace of shape ``(n_bins, n_channels)``.
    """
    file = pathlib.Path(path)
    if file.suffix.lower() == ".npy":
        data = np.load(file)
    else:
        text = file.read_text(encoding="utf-8", errors="replace").splitlines()
        sample = next((line for line in text if line and not line.startswith("#")), "")
        delimiter = "," if "," in sample else None
        names = [name.strip() for name in sample.split(delimiter)]
        header = not all(_is_number(name) for name in names)
        data = np.loadtxt(
            [line for line in text if line.strip() and not (header and line == sample)],
            delimiter=delimiter,
        )
        if header and data.size % len(names) == 0:
            data = data.reshape(-1, len(names))
            counts = [i for i, name in enumerate(names) if name.lower() not in _NOT_COUNTS]
            if not counts:
                raise ValueError("the file holds no detection channel")
            data = data[:, counts]
    return data if data.ndim == 2 else data[:, None]
