"""OLGA FRET pair selection functionality."""

from __future__ import annotations

import glob
import os

import numpy as np


def write_pair_selection_report(
    selected_pair_names: list[str],
    precision_decay: np.ndarray,
    initial_rmsd: float,
    output_path: str,
) -> None:
    """Write OLGA-format precision decay report (tab-separated).

    Format::

        #\tPair_added\t<<RMSD>>/A
        0\t--\t<initial_rmsd>
        1\t<pair_name>\t<rmsd>
        ...

    Parameters
    ----------
    selected_pair_names : list of str
        Pair names in selection order.
    precision_decay : (n_selected,) ndarray
        Expected mean RMSD after adding each pair.
    initial_rmsd : float
        Expected mean RMSD before any pair is added.
    output_path : str
        Destination file path.
    """
    lines = ["#\tPair_added\t<<RMSD>>/A"]
    lines.append(f"0\t--\t{initial_rmsd:.4f}")
    for idx, pname in enumerate(selected_pair_names):
        lines.append(f"{idx + 1}\t{pname}\t{precision_decay[idx]:.4f}")
    with open(output_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def design_from_pdb_dir(
    fps_path: str,
    pdb_dir: str,
    options: dict | None = None,
    pattern: str = "*.pdb",
):
    """IMP.bff's probe-network design over a directory of PDB files.

    Every model of every file (sorted by name) is a frame. ``options`` are
    ``IMP.bff.design_probe_network``'s (``method`` olga/sites/network,
    ``measure``, ``error``, ``max_pairs``, ``weights``, ...).

    Returns
    -------
    selected_names : list of str
        The chosen pairs, in the order they were added.
    decay : numpy.ndarray
        Expected RMSD after each step (per site for ``method="sites"``).
    initial_rmsd : float
        Expected RMSD before any measurement.
    design : IMP.bff.ProbeNetworkDesign
        Everything else: predictions, RMSD matrix, term losses, the plan as fps.json.
    """
    import json

    import IMP.bff as bff

    paths = sorted(glob.glob(os.path.join(pdb_dir, pattern)))
    if not paths:
        raise ValueError(f"no {pattern} in {pdb_dir}")
    with open(fps_path, encoding="utf-8") as fh:
        text = fh.read()
    d = bff.design_probe_network(text, paths, "", json.dumps(options or {}))
    names = list(d.get_pair_names())
    selected = [names[i] for i in d.get_selected()]
    return selected, np.asarray(d.get_expected_rmsd(), float), float(d.get_initial_rmsd()), d
