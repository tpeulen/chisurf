from __future__ import annotations

import argparse

import numpy as np

import chisurf.core.fluorescence
import chisurf.core.fluorescence.anisotropy.kappa2  # noqa: F401  (not auto-imported by the package)
import chisurf.core.fluorescence.general  # noqa: F401
from chisurf.core.structure import trajectory_data as md

#: A dye's atom indices: the anchor and, for a dipole, the second atom.
DyeAtoms = tuple[int, int | None]


def convert_chain_id_to_numbers(chain_id):
    import string

    # ``string.letters`` was Python 2; it raised AttributeError on every call here.
    di = {c: ord(c) % 32 for c in string.ascii_letters}
    try:
        return int(chain_id)
    except ValueError:
        return di[chain_id]


def mdtraj_selection_string(chain_id: str, res_id: int, atom_name: str):
    return f"(chainid == {convert_chain_id_to_numbers(chain_id)}) and (resid == {int(res_id) - 1}) and (name == {atom_name})"


def traj2anisotropy(traj: md.Trajectory, t_step: float, d1: int, d2: int, t_max: float):
    """
    Biophysical Journal Volume 89 December 2005 3757-3770
    Gunnar F. Schroder, Ulrike Alexiev,y and Helmut Grubmuller

    Time-dependent fluorescence depolarization and Brownian rotational
    diffusion coefficients of macromolecules Terence Tao, Biopolymers, 1969

    :return:
    """
    n_t_max = int(t_max / t_step)

    def p2(x):
        return (3.0 * x**2.0 - 1.0) / 2.0

    d = traj.xyz[:, d1, :] - traj.xyz[:, d2, :]
    n = np.sqrt((d**2).sum(axis=1))
    dn = (d.T / n).T
    r = np.zeros(n_t_max, dtype=np.float64)
    for i in range(0, len(traj) - n_t_max):
        for j in range(0, n_t_max):
            dp = np.dot(dn[i], dn[i + j])
            r[j] += 2.0 / 5.0 * p2(dp)
    r /= len(traj) - n_t_max
    t = np.arange(0, n_t_max, t_step)
    return t, r


def integrate_rate_traj(k: np.ndarray, t_step: float, t_max: float):
    """Calculates an average array of rate constants, k, up to a maximum time t_max.

    :param k: array (list) of rate constants
    :param t_step: time between the rate constants (time-step of trajectory)
    :param t_max: maximum time for summation of rate constants
    :return:
    """
    n_t_max = int(t_max / t_step)
    sk = np.zeros(n_t_max, dtype=np.float64)
    frame_max = k.shape[0] - k.shape[0] % n_t_max
    n_windows = frame_max - n_t_max
    if n_windows <= 0:
        return sk

    # The inner `k[f : f + dt].sum()` re-adds the same elements for every
    # window and every lag, which makes the original cubic in the trajectory
    # length. A prefix sum turns each window sum into a difference,
    # `C[f + dt] - C[f]`, and the sum over windows into two slice sums -- so
    # this is now one pass per lag rather than one pass per (window, lag) pair.
    cumulative = np.zeros(k.shape[0] + 1, dtype=np.float64)
    np.cumsum(k, out=cumulative[1:])

    base = cumulative[:n_windows].sum()
    for dt_i in range(n_t_max):
        sk[dt_i] = cumulative[dt_i : dt_i + n_windows].sum() - base

    sk /= k.shape[0]
    return sk * t_step


def traj2decay(k: np.ndarray, t_step: float, t_max: float, tau0: float | None = None):
    """Converts a FRET-rate constant trajectory to a FRET-induced donor decay
    or a fluorescence intensity decay.
    If the parameter tau0 is None the FRET-induced donor decay is calculated. If tau0
    is a number the fluorescence decay is calculated.

    The function returns a time-axis and the decay

    :param k: the trajectory of FRET-rate constants (list-like)
    :param t_step: time between the frames
    :param t_max: maximum time of the decay
    :param tau0: fluorescence lifetime or None
    :return: time-axis and decay
    """
    ki = integrate_rate_traj(k, t_step, t_max)
    times = np.arange(0, t_max, t_step, dtype=np.float64)
    fret_decay = np.exp(-ki)
    if tau0 is None:
        return times, fret_decay
    else:
        fd0 = np.exp(-times / tau0)
        return times, fd0 * fret_decay


class CalculateTransfer:
    def __init__(
        self,
        trajectory_file: str | None = None,
        topology_file: str | None = None,
        dipoles: bool = True,
        tau0: float = 2.6,
        stride: int = 1,
        verbose: bool = True,
        kappa2: float = 0.66666667,
        forster_radius: float = 52.0,
        t_step: float = 1.0,
        **kwargs,
    ):
        """

        :param trajectory: TrajectoryFile
            A list of PDB-filenames
        :param dipoles: bool
            If dipoles is True the transfer-efficiency is calculated using the distance and
            the orientation factor kappa2. If dipoles is False only the first atoms defining the
            Donor and the Acceptor are used to calculate the transfer-efficiency. If dipoles is True
            the first and the second atom of donor and acceptor are used.
        :param kappa2: float
            This parameter defines kappa2 if dipoles is False.
        :param verbose: bool
            If verbose is True -> output to std-out.
        """
        self._trajectory_file = trajectory_file
        #: PDB naming the atoms. Required for DCD, which stores
        #: coordinates only -- without it the reader cannot say which atom is
        #: the donor.
        self.topology_file = topology_file
        self._dipoles = dipoles
        self._tau0 = tau0
        self._stride = stride
        self._t_step = t_step
        self.verbose = verbose
        self._kappa2 = float(kappa2)
        self.__forster_radius = forster_radius

        self.__donorAtomID: DyeAtoms | None = None
        self.__acceptorAtomID: DyeAtoms | None = None
        self._kappa2s = None
        self.__distances = None

    @property
    def stride(self) -> int:
        return self._stride

    @stride.setter
    def stride(self, v: int):
        self._stride = v

    @property
    def dipoles(self):
        return self._dipoles

    @dipoles.setter
    def dipoles(self, v):
        self._dipoles = v

    @property
    def trajectory_file(self):
        return self._trajectory_file

    @trajectory_file.setter
    def trajectory_file(self, v):
        self._trajectory_file = v

    @property
    def donor(self) -> DyeAtoms:
        """The donor's ``(first, second)`` dipole atom indices."""
        if self.__donorAtomID is None:
            raise ValueError("no donor atoms set")
        return self.__donorAtomID

    @donor.setter
    def donor(self, v: DyeAtoms):
        self.__donorAtomID = v

    @property
    def acceptor(self) -> DyeAtoms:
        """The acceptor's ``(first, second)`` dipole atom indices."""
        if self.__acceptorAtomID is None:
            raise ValueError("no acceptor atoms set")
        return self.__acceptorAtomID

    @acceptor.setter
    def acceptor(self, v: DyeAtoms):
        self.__acceptorAtomID = v

    @property
    def kappa2(self):
        """Per-frame orientation factors if :attr:`dipoles`, else the fixed scalar."""
        if self.dipoles:
            return self._kappa2s
        else:
            return self._kappa2

    @kappa2.setter
    def kappa2(self, v):
        if isinstance(v, np.ndarray):
            self._kappa2s = v
        else:
            self._kappa2 = float(v)

    @property
    def distances(self):
        return self.__distances

    @property
    def t_step(self) -> float:
        """Time between successive trajectory frames in nanoseconds."""
        return self._t_step

    @t_step.setter
    def t_step(self, v: float):
        self._t_step = float(v)

    @property
    def tau0(self) -> float:
        return self._tau0

    @tau0.setter
    def tau0(self, v: float):
        self._tau0 = float(v)

    @property
    def forster_radius(self) -> float:
        return self.__forster_radius

    @forster_radius.setter
    def forster_radius(self, v: float):
        self.__forster_radius = float(v)

    def calc(
        self,
        output_file: str,
        trajectory_file: str | None = None,
        stride: int | None = None,
        chunk: int = 1000,
        **kwargs,
    ) -> np.ndarray:
        """Compute the FRET observables along a trajectory and write them to a file.

        For every frame the donor-acceptor distance ``RDA``, the orientation
        factor ``kappa`` (and ``kappa2``) and the FRET-rate constant are computed
        and streamed as a tab-separated table to *output_file*. The stacked result
        is also returned so callers (e.g. tests) can inspect it without re-reading
        the file. If :attr:`dipoles` is False only the first atom of each dye is
        used, the orientation factor is not computed, and the fixed :attr:`kappa2`
        (isotropic 2/3 by default) is used for the rate and written to the
        ``kappa2`` column.

        Parameters
        ----------
        output_file : str
            Destination CSV file (one row per processed frame).
        trajectory_file : str, optional
            Trajectory to process; defaults to :attr:`trajectory_file`.
        stride : int, optional
            Read every ``stride``-th frame; defaults to :attr:`stride`.
        chunk : int
            Number of frames loaded per iteration (keeps memory bounded).

        Returns
        -------
        np.ndarray
            Array of shape ``(n_frames, 6)`` with columns
            ``[frame, time[ns], RDA[Ang], kappa, kappa2, FRETrate[1/ns]]``.
        """
        verbose = kwargs.get("verbose", self.verbose)
        if trajectory_file is None:
            trajectory_file = self.trajectory_file
        if stride is None:
            stride = self.stride

        donor = self.donor
        acceptor = self.acceptor
        time_step = self.t_step * stride
        dipoles = kwargs.get("dipoles", self.dipoles)

        if verbose:
            print(f"Trajectory: {trajectory_file}")
            print("Donor-Dipole atoms: {}, {}".format(*donor))
            print("Acceptor-Dipole atoms: {}, {}".format(*acceptor))
            print(f"Stride: {stride}")
            print(f"time_step: {time_step}")
            print(f"Calculate kappa: {dipoles}")
            print(f"Donor fluorescence lifetime: {self.tau0}")
            print(f"Output file: {output_file}")
            print("-------------------------")

        # Write header (text mode, consistent with the appended rows below)
        with open(output_file, "w", encoding="utf-8") as f_handle:
            f_handle.write("Frame\ttime[ns]\tRDA[Ang]\tkappa\tkappa2\tFRETrate[1/ns]\n")
        n = 0
        results = []
        for chunk_traj in md.iterload(
            trajectory_file, stride=stride, chunk=chunk, top=self.topology_file or None
        ):
            if dipoles:
                d2, a2 = donor[1], acceptor[1]
                if d2 is None or a2 is None:
                    raise ValueError("an orientation (dipoles) needs two atoms per dye")
                ds, ks = chisurf.core.fluorescence.anisotropy.kappa2.calculate_kappa_distance(
                    chunk_traj.xyz, donor[0], d2, acceptor[0], a2
                )
                k2 = ks**2
            else:
                # Only the first atom of each dye is used, so there is no dipole
                # orientation to compute: the fixed kappa2 (isotropic 2/3 by
                # default) stands in for it.
                k2 = np.full(chunk_traj.n_frames, self._kappa2, dtype=np.float64)
                ks = np.sqrt(k2)
                d1 = chunk_traj.xyz[:, donor[0], :]
                a1 = chunk_traj.xyz[:, acceptor[0], :]
                ds = np.sqrt(np.sum((a1 - d1) ** 2, axis=1))
            i = np.arange(0, ds.shape[0]) + n
            time = i * time_step
            n += ds.shape[0]

            r = np.array(
                [
                    i * stride,  # frame number
                    time,  # time
                    ds,  # RDA-distance in Angstrom, as the coordinates are
                    ks,  # kappa
                    k2,  # kappa2
                    chisurf.core.fluorescence.general.distance_to_fret_rate_constant(
                        ds, self.forster_radius, self.tau0, k2
                    ),
                ]  # FRET-rate constant
            ).T
            with open(output_file, "a", encoding="utf-8") as f_handle:
                np.savetxt(
                    f_handle, r, delimiter="\t", fmt=["%d", "%.3f", "%.2f", "%.4e", "%.4e", "%.4e"]
                )
            results.append(r)
        if verbose:
            print("\nFinished!")
        if results:
            return np.concatenate(results, axis=0)
        return np.empty((0, 6), dtype=np.float64)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="""
TRAJ2FRET\n
=========\n
Converts a MD-trajectory provided as .h5 file (MDtraj format
into a trajectory of donor-acceptor (DA) distances (RDA)
and orientation factors (kappa). For convenience also the FRET-
efficiency (E) is calculated if the Forster-radius (R0)
of the DA-pair is provided. If the fluorescence lifetime of
the donor in absence of FRET (tau0) is given the FRET-rate
constant (kRET) is calculated.

By default a R0 of 52 Angstrom and a tau0 of 2.3 nanoseconds
 (ns) are used in the calculations. The dipoles of the
fluorophores are defined by choosing two atoms of the trajectory
 for each fluorophore. The atoms are chosen by providing
the chain-id, the residue number and the atom-name. This
selection is passed as a list to the arguments "-d" and "a"
for the donor and acceptor, respectively.

In case the parameter "C" deCay is set the anisotropy decay of
the donor and the acceptor are calculated and saved to the file
passed as an argument. In the generated decay file the first column
corresponds to the time-axis. The first and second column are the
anisotropy decay of the donor and acceptor, respectively.

Example
-------

python traj2fret.py traj.h5 -a A 22 CA A 32 CA -d A 101 CA A 152 CA -o output.csv

""",
        formatter_class=argparse.RawTextHelpFormatter,
    )
    parser.add_argument(
        "--topology",
        dest="topology_file",
        type=str,
        default=None,
        help="PDB naming the atoms. Required for .dcd, which store coordinates only.",
    )
    parser.add_argument(
        "trajectory_file", metavar="file", type=str, help="Filename of the .h5 trajectory file"
    )

    parser.add_argument("-o", "--output", type=str, required=True, help="The output csv-file")

    parser.add_argument(
        "-td0",
        "--tauD0",
        type=float,
        default=2.3,
        required=False,
        help="Fluorescence lifetime of the donor in ns",
    )

    parser.add_argument(
        "-d",
        "--donor",
        type=lambda x: x.split(" ")[0],
        nargs="+",
        required=True,
        help="Definition of the donor dipole chain-ids, residue-ids and the atom names, "
        'e.g. "A 201 CA B 302 N" chooses the "CA" atom on resiude 201 of chain A'
        'and the "N" atoms on residue 302 of chain "B". The chain is either numbered'
        'or the PDB-typical chain identifier, e.g. "A". The resiude numbers start with 1.',
    )
    parser.add_argument(
        "-a",
        "--acceptor",
        nargs="+",
        type=lambda x: x.split(" ")[0],
        required=True,
        help="Definition of the acceptor dipole analogous to the donor",
    )

    parser.add_argument(
        "-p",
        "--dipoles",
        help="If this is set to False the orientation factor is not calculated"
        "and only the distance between the first two chosen D and A atom"
        "are calculated.",
        default=1,
        required=False,
        type=int,
    )
    parser.add_argument(
        "-dt",
        "--t_step",
        type=float,
        default=None,
        required=False,
        help="Time-step of trajectory in ns",
    )
    parser.add_argument(
        "-s",
        "--stride",
        type=int,
        default=1,
        required=False,
        help="Load only every stride-th frame from the input file(s), to subsample",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        type=bool,
        default=False,
        required=False,
        help="If True outputs more information to the stdout.",
    )
    parser.add_argument(
        "-r",
        "--forster_radius",
        type=float,
        default=52.0,
        required=False,
        help="Forster-radius of the dye pair.",
    )
    parser.add_argument(
        "-c",
        "--decay_file",
        type=str,
        default=None,
        required=False,
        help="File to save time-resolved decays",
    )
    parser.add_argument(
        "-cm",
        "--decay_time_max",
        type=float,
        default=100.0,
        required=False,
        help="Maximum time of the decays",
    )
    parser.add_argument(
        "-nk",
        "--chunk",
        type=int,
        default=5000,
        required=False,
        help="Chunk size used to process trajectory",
    )
    parser.add_argument(
        "-qa",
        "--quenching_atoms",
        type=lambda x: x.split(" ")[0],
        nargs="+",
        default=None,
        required=False,
        help="List of quenching atoms",
    )
    parser.add_argument(
        "-qd",
        "--quenching_distance",
        type=float,
        default=2.5,
        required=False,
        help="Characteristic distance for PET",
    )
    parser.add_argument(
        "-qk",
        "--quenching_constant",
        type=float,
        default=3.0,
        required=False,
        help="Quenching rate constant of PET (at zero distance)",
    )

    args = parser.parse_args()
    if args.verbose:
        print("\nMDFRET (FRET-MD analysis)")
        print("=========================")
        print("")
    kwargs = vars(args)
    kwargs["dipoles"] = kwargs["dipoles"] > 0
    # Save the first frame to a PDB and pick the atom numbers
    if args.verbose:
        print("Opening first frame of trajectory.")
    frame = md.load_frame(args.trajectory_file, 0, top=args.topology_file)
    if kwargs["t_step"] is None:
        # One frame carries no time step (mdtraj raised ValueError there, and the
        # in-tree Trajectory has no ``timestep`` at all, so this crashed): the
        # step defaults to one time unit per frame.
        kwargs["t_step"] = 1.0

    calc_fret = CalculateTransfer(**kwargs)
    if args.verbose:
        print("Applying user parameters.")

    d1_atom = frame.top.select(
        mdtraj_selection_string(args.donor[0], args.donor[1], args.donor[2])
    )[0]
    a1_atom = frame.top.select(
        mdtraj_selection_string(args.acceptor[0], args.acceptor[1], args.acceptor[2])
    )[0]

    if kwargs["dipoles"]:
        a2_atom = frame.top.select(
            mdtraj_selection_string(args.acceptor[3], args.acceptor[4], args.acceptor[5])
        )[0]
        d2_atom = frame.top.select(
            mdtraj_selection_string(args.donor[3], args.donor[4], args.donor[5])
        )[0]
    else:
        d2_atom = None
        a2_atom = None

    calc_fret.donor = d1_atom, d2_atom
    calc_fret.acceptor = a1_atom, a2_atom
    calc_fret.forster_radius = args.forster_radius

    if args.verbose:
        print("Calculating FRET-parameters.")
    calc_fret.calc(args.output, verbose=args.verbose, chunk=args.chunk)

    # If the decay-file is provided calculate the anisotropy decay
    if args.verbose:
        print("Calculating fluorescence decays.")
    if args.decay_file is not None:
        traj = md.load(args.trajectory_file, top=args.topology_file)
        t_step = kwargs["t_step"]
        t, rD = traj2anisotropy(
            traj, t_step, args.donor[0], args.donor[1], t_max=args.decay_time_max
        )
        t, rA = traj2anisotropy(
            traj, t_step, args.acceptor[0], args.acceptor[1], t_max=args.decay_time_max
        )
        d = np.vstack([t, rD, rA]).T
        np.savetxt(args.decay_file, d, delimiter="\t", fmt=["%.3f", "%.3f", "%.3f"])
