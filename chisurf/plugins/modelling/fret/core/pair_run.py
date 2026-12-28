"""One pair-selection run: trajectory + candidate sites in, the informative pairs and the RMSD decay out.

The pair selection window and headless callers run :func:`run_pair_selection` with a :class:`PairParams`; nothing of
the run lives in a widget.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

import numpy as np

from chisurf.core.structure import trajectory_data as md

from .olga_greedy import select_informative_pairs
from .trajectory import (
    build_atom_pairs,
    build_sites,
    candidate_pairs_from_fps_json,
    compute_efficiencies,
    compute_efficiencies_from_fps_av,
    compute_efficiencies_per_pair_r0,
    load_fps_json,
    parse_residue_ranges,
    positions_from_fps_json,
    rmsd_matrix,
)

ATTACHMENT_ATOMS = ("CB", "CA")


@dataclass
class PairParams:
    """What the user chose: the files, the candidate sites, the FRET parameters and how many pairs to add."""

    trajectory: str = ""
    topology: str = ""
    fps_json: str = ""
    use_av: bool = True
    av_samples: int = 5000
    av_max_points: int = 20000
    chain: str = "A"
    residues: str = "35-50,85-95,115-120"
    atom: str = "CB"
    r0: float = 52.0
    err: float = 0.06
    max_pairs: int = 10
    unique_only: bool = True
    stride: int = 1
    rmsd_selection: str = "name CA"
    #: With an FPS JSON and the AV backend the run is IMP.bff's
    #: ``design_probe_network``: ``olga`` (Olga's pair greedy), ``sites``
    #: (greedy over labelling sites, homo-oligomers) or ``network``
    #: (resolution, labelling, confidence, benefit and kinetics terms).
    method: str = "network"
    #: What is predicted per frame: ``E`` (AV-averaged <E>), ``Emp``,
    #: ``RDAMean``, ``RDAMeanE`` or ``Rmp``.
    measure: str = "E"
    #: Further ``design_probe_network`` options as JSON (weights, label_scores, ...).
    options_json: str = ""


@dataclass
class PairResult:
    """The pairs chosen, in the order they were added, and the mean RMSD after each."""

    pair_names: list[str]
    selected: np.ndarray
    decay: np.ndarray
    warnings: list[str] = field(default_factory=list)
    #: IMP.bff's ProbeNetworkDesign when the run was IMP.bff's (term losses, the plan as fps.json).
    design: object | None = None
    #: What the run says about itself (no message box): a fallback, candidates left out.
    notes: list[str] = field(default_factory=list)

    def rows(self) -> list[tuple[int, str, float]]:
        """``(number, pair, <<RMSD>>)`` per chosen pair, in the order they were added."""
        return [
            (i + 1, self.pair_names[int(self.selected[i])], float(self.decay[i]))
            for i in range(int(self.selected.shape[0]))
        ]

    def export_text(self) -> str:
        """The text file Export writes: a header, then one tab-separated line per pair."""
        lines = ["#\tPair_added\t<<RMSD>>/A\n"]
        lines += [f"{n}\t{pair}\t{rmsd:.2f}\n" for n, pair, rmsd in self.rows()]
        return "".join(lines)

    def export(self, path: str | Path) -> None:
        Path(path).write_text(self.export_text(), encoding="utf-8")


def missing_trajectory(params: PairParams) -> str:
    """What to do about the trajectory before a run; ``""`` when its file is there."""
    name = params.trajectory.strip()
    if not name:  # Path("") is the working directory, which exists
        return "Pick a trajectory in the Input section first."
    return "" if Path(name).exists() else f"The trajectory file does not exist: {Path(name).name}"


def load_trajectory(params: PairParams) -> md.Trajectory:
    """Read the trajectory (with the topology when it exists), every ``stride``-th frame."""
    traj_path = Path(params.trajectory.strip())
    if missing_trajectory(params):
        raise ValueError(missing_trajectory(params))
    top_text = params.topology.strip()
    top_path = Path(top_text) if top_text else None
    stride = int(params.stride)
    if top_path and top_path.exists():
        return md.load(str(traj_path), top=str(top_path), stride=stride)
    return md.load(str(traj_path), stride=stride)


def design_options(params: PairParams) -> dict:
    """The ``design_probe_network`` options a :class:`PairParams` says."""
    import json  # noqa: PLC0415

    options = {
        "method": params.method,
        "measure": params.measure,
        "error": float(params.err),
        "max_pairs": int(params.max_pairs),
        "unique_only": bool(params.unique_only),
        "stride": int(params.stride),
        "n_samples": int(params.av_samples),
        "forster_radius": float(params.r0),
    }
    if params.options_json.strip():
        options.update(json.loads(params.options_json))
    return options


def _design_with_bff(params: PairParams, fps_path: Path) -> PairResult | None:
    """IMP.bff's probe-network design on the files as given; None when they are not
    files it reads (an MDTraj-only format), so the caller takes the old path."""
    import json  # noqa: PLC0415

    import IMP.bff as bff  # noqa: PLC0415

    if not hasattr(bff, "design_probe_network"):
        return None
    traj, top = Path(params.trajectory.strip()), params.topology.strip()
    if missing_trajectory(params):
        raise ValueError(missing_trajectory(params))
    suffix = traj.suffix.lower()
    if suffix in (".pdb", ".ent"):
        structures, trajectory = [str(traj)], ""
    elif suffix in (".dcd", ".xtc") and top and Path(top).exists():
        structures, trajectory = [top], str(traj)
    else:
        return None
    text = fps_path.read_text(encoding="utf-8")
    if len(json.loads(text).get("Positions") or {}) < 2:
        raise ValueError("fps.json did not yield at least 2 valid labeling positions")
    d = bff.design_probe_network(text, structures, trajectory, json.dumps(design_options(params)))
    names = list(d.get_pair_names())
    selected = np.asarray(d.get_selected(), dtype=int)
    decay = np.asarray(d.get_expected_rmsd(), dtype=float)
    if params.method == "sites" or len(d.get_selected_sites()):
        # one decay value per site; a pair takes the value of the step that
        # chose the second of its sites
        step = {int(site): k for k, site in enumerate(d.get_selected_sites())}
        p1, p2 = d.get_pair_position1(), d.get_pair_position2()
        decay = np.array([decay[max(step[p1[c]], step[p2[c]])] for c in selected], dtype=float)
    return PairResult(names, selected, decay, [], design=d, notes=list(d.get_notes()))


def run_pair_selection(
    params: PairParams, warn: Callable[[str, str], None] | None = None
) -> PairResult:
    """Run the selection; *warn(title, text)* hears of the AV backend falling back to attachment-atom distances."""
    warnings: list[str] = []
    fps_text = params.fps_json.strip()
    fps_path = Path(fps_text) if fps_text else None
    if fps_path is not None and fps_path.exists() and params.use_av:
        designed = _design_with_bff(params, fps_path)
        if designed is not None:
            return designed
    if params.measure != "E":
        raise ValueError(
            f"measure {params.measure!r} needs an FPS JSON, the AV backend and a PDB, "
            "multi-model PDB, DCD or XTC trajectory"
        )
    notes: list[str] = []
    if params.method != "olga":
        # The probe network's terms need the FPS JSON's positions and their volumes;
        # with the resolution term alone it picks what Olga picks.
        notes.append(
            f"{params.method}: needs an FPS JSON, the AV backend and a PDB/DCD/XTC "
            "trajectory; Olga's pair greedy was used"
        )
    traj = load_trajectory(params)
    default_r0 = float(params.r0)
    if fps_path is not None and fps_path.exists():
        fps = load_fps_json(fps_path)
        positions = positions_from_fps_json(traj, fps)
        if len(positions) < 2:
            raise ValueError("fps.json did not yield at least 2 valid labeling positions")
        atom_pairs, pair_names, r0s, pair_position_names = candidate_pairs_from_fps_json(
            positions=positions, fps=fps, default_r0_angstrom=default_r0
        )
        if atom_pairs.shape[0] == 0:
            raise ValueError("No candidate pairs found in fps.json")
        if params.use_av:
            try:
                effs = compute_efficiencies_from_fps_av(
                    traj=traj,
                    fps=fps,
                    pair_position_names=pair_position_names,
                    r0s_angstrom=r0s,
                    n_samples=int(params.av_samples),
                    max_points_per_av=int(params.av_max_points),
                )
            except Exception as av_exc:  # noqa: BLE001 - any AV failure falls back
                text = (
                    "Failed to compute AV-based efficiencies (falling back to attachment-atom distances)."
                    f"\n\n{av_exc}"
                )
                warnings.append(text)
                if warn is not None:
                    warn("AV backend unavailable", text)
                effs = compute_efficiencies_per_pair_r0(traj, atom_pairs, r0s)
        else:
            effs = compute_efficiencies_per_pair_r0(traj, atom_pairs, r0s)
    else:
        residue_numbers = parse_residue_ranges(params.residues)
        if not residue_numbers:
            raise ValueError("No residues specified")
        atom_name = str(params.atom)
        sites = build_sites(
            traj,
            chain_spec=params.chain.strip(),
            residue_numbers=residue_numbers,
            atom_name=atom_name,
            fallback_atom_name="CA" if atom_name == "CB" else None,
        )
        if len(sites) < 2:
            raise ValueError("Need at least 2 valid residues with an attachment atom")
        atom_pairs, pair_names = build_atom_pairs(sites)
        effs = compute_efficiencies(traj, atom_pairs, r0_angstrom=default_r0)

    rmsds = rmsd_matrix(traj, atom_selection=params.rmsd_selection.strip() or None)
    selected, decay = select_informative_pairs(
        effs=effs,
        rmsds=rmsds,
        err=float(params.err),
        max_pairs=int(params.max_pairs),
        unique_only=bool(params.unique_only),
    )
    return PairResult(list(pair_names), selected, decay, warnings, notes=notes)


__all__ = [
    "ATTACHMENT_ATOMS",
    "PairParams",
    "PairResult",
    "design_options",
    "load_trajectory",
    "run_pair_selection",
]
