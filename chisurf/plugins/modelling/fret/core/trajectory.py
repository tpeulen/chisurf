from __future__ import annotations

import json
import re
import tempfile
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import numpy as np

import chisurf.plugins.core.formats
from chisurf.core.structure import trajectory_data as md
from chisurf.core.structure.insertion_code import site_residue


@dataclass(frozen=True)
class ResidueSite:
    chain_id: str
    resseq: int
    resname: str
    atom_name: str
    atom_index: int


@dataclass(frozen=True)
class LabelPosition:
    name: str
    atom_index: int
    chain_id: str
    resseq: int
    resname: str
    atom_name: str
    #: PDB insertion code (the "A" of 52A); "" for none.
    insertion_code: str = ""


def parse_residue_ranges(text: str) -> list[int]:
    text = (text or "").strip()
    if not text:
        return []

    parts = re.split(r"[;,\s]+", text)
    out: list[int] = []
    for part in parts:
        if not part:
            continue
        if "-" in part:
            a, b = part.split("-", 1)
            a_i = int(a)
            b_i = int(b)
            lo = min(a_i, b_i)
            hi = max(a_i, b_i)
            out.extend(range(lo, hi + 1))
        else:
            out.append(int(part))

    return sorted(set(out))


def require_topology(traj: md.Trajectory, source: str = "the trajectory") -> md.Topology:
    """The topology of *traj*; chains, residues and atom selections all need one.

    Parameters
    ----------
    traj : Trajectory
        Coordinates, possibly without a topology (a bare DCD).
    source : str
        Names the input in the error message.

    Raises
    ------
    ValueError
        When *traj* has no topology.
    """
    if traj.topology is None:
        raise ValueError(f"{source} carries no topology (atom names, residues, chains)")
    return traj.topology


def _chain_id_of(chain) -> str:
    cid = getattr(chain, "id", None)
    if cid is None:
        cid = getattr(chain, "chain_id", None)
    if cid is None:
        return str(chain.index)
    return str(cid)


def get_chain(top: md.Topology, chain_spec: str):
    chain_spec = (chain_spec or "").strip()
    if not chain_spec:
        return top.chain(0)

    if chain_spec.isdigit():
        return top.chain(int(chain_spec))

    for ch in top.chains:
        if _chain_id_of(ch) == chain_spec:
            return ch
    raise ValueError(f"Chain '{chain_spec}' not found in topology")


def _chain_residues(top, chain):
    """The residues of *chain*: the chain's own list on a topology that has one, else the topology's, filtered."""
    own = getattr(chain, "residues", None)
    if own is not None:
        return list(own)
    return [
        r for r in top.residues if getattr(getattr(r, "chain", None), "index", None) == chain.index
    ]


def _residue_index(top) -> dict[int, list]:
    """The atoms of every residue of *top*, by residue index, in one pass (the core Topology builds an object per access)."""
    index: dict[int, list] = {}
    for atom in top.atoms:
        index.setdefault(atom.residue.index, []).append(atom)
    return index


def _residue_atoms(top, residue, index: dict[int, list] | None = None):
    """The atoms of *residue*: its own list on a topology that has one, else the topology's (from *index* when given)."""
    own = getattr(residue, "atoms", None)
    if own is not None:
        return list(own)
    return (index if index is not None else _residue_index(top)).get(residue.index, [])


def find_residue(chain, resseq: int, top=None):
    residues = _chain_residues(top, chain) if top is not None else chain.residues
    for res in residues:
        # residue 52 is the one without an insertion code, not 52A
        if getattr(res, "resSeq", None) == resseq and not getattr(res, "insertion_code", ""):
            return res
    return None


def pick_atom_index(
    residue,
    atom_name: str,
    fallback_atom_name: str | None = None,
    top=None,
    index: dict[int, list] | None = None,
) -> tuple[int, str] | None:
    atoms = _residue_atoms(top, residue, index) if top is not None else residue.atoms
    for at in atoms:
        if at.name == atom_name:
            return at.index, atom_name
    if fallback_atom_name:
        for at in atoms:
            if at.name == fallback_atom_name:
                return at.index, fallback_atom_name
    return None


def build_sites(
    traj: md.Trajectory,
    chain_spec: str,
    residue_numbers: Sequence[int],
    atom_name: str,
    fallback_atom_name: str | None = None,
) -> list[ResidueSite]:
    topology = require_topology(traj)
    chain = get_chain(topology, chain_spec)
    chain_id = _chain_id_of(chain)
    index = _residue_index(topology)

    sites: list[ResidueSite] = []
    for resseq in residue_numbers:
        res = find_residue(chain, int(resseq), traj.topology)
        if res is None:
            continue
        picked = pick_atom_index(res, atom_name, fallback_atom_name, traj.topology, index)
        if picked is None:
            continue
        atom_index, used_atom = picked
        sites.append(
            ResidueSite(
                chain_id=chain_id,
                resseq=int(resseq),
                resname=str(res.name),
                atom_name=str(used_atom),
                atom_index=int(atom_index),
            )
        )

    return sites


def build_atom_pairs(sites: Sequence[ResidueSite]) -> tuple[np.ndarray, list[str]]:
    if len(sites) < 2:
        return np.zeros((0, 2), dtype=np.int32), []

    atom_indices = np.array([s.atom_index for s in sites], dtype=np.int32)
    idx_i, idx_j = np.triu_indices(len(sites), k=1)
    pairs = np.vstack([atom_indices[idx_i], atom_indices[idx_j]]).T.astype(np.int32, copy=False)

    pair_names: list[str] = []
    for i, j in zip(idx_i.tolist(), idx_j.tolist()):
        si = sites[i]
        sj = sites[j]
        pair_names.append(
            f"{si.chain_id}:{si.resname}{si.resseq}-{sj.chain_id}:{sj.resname}{sj.resseq}"
        )

    return pairs, pair_names


def compute_efficiencies(
    traj: md.Trajectory,
    atom_pairs: np.ndarray,
    r0_angstrom: float,
) -> np.ndarray:
    if atom_pairs.size == 0:
        return np.zeros((traj.n_frames, 0), dtype=np.float32)

    distances = md.compute_distances(traj, atom_pairs, periodic=False, opt=True)
    x = distances.astype(np.float32, copy=False) / float(r0_angstrom)
    return (1.0 / (1.0 + x**6)).astype(np.float32, copy=False)


# `_select_av_backend` is gone. It chose between LabelLib and an
# `imp` branch that imported `quest.lib.imp_av` — a module QuEst stopped
# shipping in July 2026 when `quest/lib` became `quest/core` — so `HAS_IMP_BFF`
# was always False and the `imp` branch was unreachable. There is now one
# backend, `IMP.bff`, reached through `chisurf.core.structure.av.BasicAV`.


def _downsample_points(points: np.ndarray, max_points: int) -> np.ndarray:
    if points.shape[0] <= max_points:
        return points
    idx = np.random.choice(points.shape[0], size=int(max_points), replace=False)
    return points[idx]


def _mean_efficiency_from_points(
    points1: np.ndarray,
    points2: np.ndarray,
    r0_angstrom: float,
    n_samples: int,
) -> float:
    n1 = int(points1.shape[0])
    n2 = int(points2.shape[0])
    if n1 == 0 or n2 == 0:
        return float("nan")

    i1 = np.random.randint(0, n1, size=int(n_samples))
    i2 = np.random.randint(0, n2, size=int(n_samples))
    d = points1[i1] - points2[i2]
    r = np.sqrt((d * d).sum(axis=1))
    x = r / float(r0_angstrom)
    return float(np.mean(1.0 / (1.0 + x**6)))


def compute_efficiencies_from_fps_av(
    traj: md.Trajectory,
    fps: dict,
    pair_position_names: Sequence[tuple[str, str]],
    r0s_angstrom: np.ndarray,
    n_samples: int = 5000,
    max_points_per_av: int = 20000,
) -> np.ndarray:
    pos_cfg = fps.get("Positions") or {}
    if not isinstance(pos_cfg, dict):
        raise ValueError("fps.json: 'Positions' must be a dict")

    needed_positions = set()
    for p1, p2 in pair_position_names:
        needed_positions.add(p1)
        needed_positions.add(p2)
    for name in needed_positions:
        if name not in pos_cfg:
            raise ValueError(f"fps.json is missing position '{name}'")

    fd, tmp_pdb = tempfile.mkstemp(suffix=".pdb")
    try:
        effs = np.empty((traj.n_frames, len(pair_position_names)), dtype=np.float32)

        for frame_idx in range(traj.n_frames):
            traj[frame_idx].save_pdb(tmp_pdb)

            av_points: dict[str, np.ndarray] = {}
            import chisurf.core.structure
            import chisurf.core.structure.av

            structure = chisurf.core.structure.Structure(tmp_pdb)
            for name in needed_positions:
                cfg = pos_cfg[name] or {}

                def given(key):
                    # absent is None: BasicAV then takes IMP.bff's (FPS's) default
                    value = cfg.get(key)
                    return None if value is None else float(value)

                av_obj = chisurf.core.structure.av.BasicAV(
                    structure,
                    simulation_grid_resolution=given("simulation_grid_resolution"),
                    allowed_sphere_radius=given("allowed_sphere_radius"),
                    radius1=given("radius1"),
                    radius2=given("radius2"),
                    radius3=given("radius3"),
                    linker_width=given("linker_width"),
                    linker_length=given("linker_length"),
                    simulation_type=str(cfg.get("simulation_type", "AV1")),
                    chain_identifier=str(cfg.get("chain_identifier") or "").strip() or None,
                    residue_name=str(cfg.get("residue_name") or "").strip() or None,
                    residue_seq_number=site_residue(cfg)[0],
                    insertion_code=site_residue(cfg)[1],
                    atom_name=str(cfg.get("atom_name") or "CA").strip() or "CA",
                    position_name=str(name),
                )
                pts = np.asarray(av_obj.points[:, :3], dtype=np.float64)
                pts = _downsample_points(pts, max_points_per_av)
                av_points[name] = pts

            for pair_idx, (p1, p2) in enumerate(pair_position_names):
                e = _mean_efficiency_from_points(
                    av_points[p1],
                    av_points[p2],
                    float(r0s_angstrom[pair_idx]),
                    int(n_samples),
                )
                effs[frame_idx, pair_idx] = np.float32(e)

        return effs

    finally:
        try:
            import os

            os.close(fd)
        except Exception:
            pass
        try:
            import os

            os.remove(tmp_pdb)
        except Exception:
            pass


def rmsd_matrix(traj: md.Trajectory, atom_selection: str | None = None) -> np.ndarray:
    """The RMSD of every frame against every other after superposition, in ångströms."""
    if atom_selection:
        atom_indices = require_topology(traj).select(atom_selection)
        if atom_indices.size == 0:
            raise ValueError(f"RMSD selection '{atom_selection}' matched 0 atoms")
    else:
        atom_indices = None

    n = traj.n_frames
    out = np.empty((n, n), dtype=np.float32)
    for i in range(n):
        out[:, i] = md.rmsd(traj, traj, frame=i, atom_indices=atom_indices)
    return out


def load_fps_json(path: str | Path) -> dict:
    p = Path(path)
    with chisurf.plugins.core.formats.zipped.open_maybe_zipped(filename=str(p), mode="r") as fp:
        return json.load(fp)


def positions_from_fps_json(traj: md.Trajectory, fps: dict) -> list[LabelPosition]:
    pos_dict = fps.get("Positions") or {}
    if not isinstance(pos_dict, dict):
        raise ValueError("fps.json: 'Positions' must be a dict")

    positions: list[LabelPosition] = []
    index = _residue_index(traj.topology)
    for name, cfg in pos_dict.items():
        if not isinstance(cfg, dict):
            continue

        chain_identifier = str(cfg.get("chain_identifier") or "").strip()
        atom_name = str(cfg.get("atom_name") or "").strip() or "CA"
        if cfg.get("residue_seq_number") is None:
            continue
        # number + insertion code: a site on 52A is not one on 52
        resseq, icode = site_residue(cfg)
        resname_cfg = str(cfg.get("residue_name") or "").strip()

        found_atom: tuple[int, str, int, str, str] | None = None
        for chain in require_topology(traj).chains:
            chain_id = _chain_id_of(chain)
            if chain_identifier and chain_id != chain_identifier:
                continue
            for res in _chain_residues(traj.topology, chain):
                if getattr(res, "resSeq", None) != resseq:
                    continue
                if (getattr(res, "insertion_code", "") or "") != icode:
                    continue
                if resname_cfg and str(res.name) != resname_cfg:
                    continue
                picked = pick_atom_index(
                    res, atom_name, fallback_atom_name="CA", top=traj.topology, index=index
                )
                if picked is None:
                    continue
                atom_index, used_atom_name = picked
                found_atom = (int(atom_index), used_atom_name, int(resseq), str(res.name), chain_id)
                break
            if found_atom is not None:
                break

        if found_atom is None:
            continue

        atom_index, used_atom_name, resseq_found, resname_found, chain_id_found = found_atom
        positions.append(
            LabelPosition(
                name=str(name),
                atom_index=int(atom_index),
                chain_id=str(chain_id_found),
                resseq=int(resseq_found),
                resname=str(resname_found),
                atom_name=str(used_atom_name),
                insertion_code=icode,
            )
        )

    return positions


def candidate_pairs_from_fps_json(
    positions: Sequence[LabelPosition],
    fps: dict,
    default_r0_angstrom: float,
) -> tuple[np.ndarray, list[str], np.ndarray, list[tuple[str, str]]]:
    pos_by_name = {p.name: p for p in positions}
    if len(pos_by_name) < 2:
        return np.zeros((0, 2), dtype=np.int32), [], np.zeros((0,), dtype=np.float32), []

    effs_section = fps.get("Mean FRET Efficiencies")
    dist_section = fps.get("Distances") or {}

    pairs: list[tuple[int, int]] = []
    pair_names: list[str] = []
    r0s: list[float] = []
    pair_position_names: list[tuple[str, str]] = []

    def add_pair(p1_name: str, p2_name: str, r0: float):
        p1 = pos_by_name.get(p1_name)
        p2 = pos_by_name.get(p2_name)
        if p1 is None or p2 is None:
            return
        if p1.atom_index == p2.atom_index:
            return
        pairs.append((int(p1.atom_index), int(p2.atom_index)))
        pair_names.append(f"{p1.name}_{p2.name}")
        r0s.append(float(r0))
        pair_position_names.append((str(p1.name), str(p2.name)))

    if isinstance(effs_section, dict) and effs_section:
        for _, v in effs_section.items():
            if not isinstance(v, dict):
                continue
            p1_name = str(v.get("position1_name") or "").strip()
            p2_name = str(v.get("position2_name") or "").strip()
            if not p1_name or not p2_name:
                continue
            r0 = float(v.get("Forster_radius") or default_r0_angstrom)
            add_pair(p1_name, p2_name, r0)

    else:
        use_distances_as_candidates = False
        if isinstance(dist_section, dict) and dist_section:
            use_distances_as_candidates = True
            for _, v in dist_section.items():
                if not isinstance(v, dict):
                    use_distances_as_candidates = False
                    break

                # If this distance entry looks like an experimental constraint, do not
                # treat it as a candidate pair list.
                if ("rda" in v) or ("prda" in v):
                    use_distances_as_candidates = False
                    break

                # Some templates store placeholders (distance/error = -1) to indicate
                # "not measured yet"; treat those as candidate definitions.
                if ("distance" in v) or ("error_pos" in v) or ("error_neg" in v):
                    d = v.get("distance", None)
                    en = v.get("error_neg", None)
                    ep = v.get("error_pos", None)
                    is_placeholder = True
                    if d is not None and float(d) >= 0.0:
                        is_placeholder = False
                    if en is not None and float(en) >= 0.0:
                        is_placeholder = False
                    if ep is not None and float(ep) >= 0.0:
                        is_placeholder = False
                    if not is_placeholder:
                        use_distances_as_candidates = False
                        break

        if use_distances_as_candidates:
            for _, v in dist_section.items():
                p1_name = str(v.get("position1_name") or "").strip()
                p2_name = str(v.get("position2_name") or "").strip()
                if not p1_name or not p2_name:
                    continue
                r0 = float(v.get("Forster_radius") or default_r0_angstrom)
                add_pair(p1_name, p2_name, r0)

        else:
            # Olga-style: candidate pool = all combinations of labeling positions.
            pos_list = list(positions)
            for i in range(len(pos_list) - 1):
                for j in range(i + 1, len(pos_list)):
                    pairs.append((int(pos_list[i].atom_index), int(pos_list[j].atom_index)))
                    pair_names.append(f"{pos_list[i].name}_{pos_list[j].name}")
                    r0s.append(float(default_r0_angstrom))

    if not pairs:
        return np.zeros((0, 2), dtype=np.int32), [], np.zeros((0,), dtype=np.float32), []

    return (
        np.asarray(pairs, dtype=np.int32),
        pair_names,
        np.asarray(r0s, dtype=np.float32),
        pair_position_names,
    )


def compute_efficiencies_per_pair_r0(
    traj: md.Trajectory,
    atom_pairs: np.ndarray,
    r0s_angstrom: np.ndarray,
) -> np.ndarray:
    if atom_pairs.size == 0:
        return np.zeros((traj.n_frames, 0), dtype=np.float32)
    if r0s_angstrom.shape[0] != atom_pairs.shape[0]:
        raise ValueError("r0s must have same length as atom_pairs")

    distances = md.compute_distances(traj, atom_pairs, periodic=False, opt=True)
    r0 = r0s_angstrom.astype(np.float32, copy=False)
    x = distances.astype(np.float32, copy=False) / r0[None, :]
    return (1.0 / (1.0 + x**6)).astype(np.float32, copy=False)
