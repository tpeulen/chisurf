"""Keyword plumbing of the labelled-structure helpers and the AV parameter groups."""

from __future__ import annotations

import numpy as np

PDB = "./test/data/atomic_coordinates/pdb_files/hGBP1_closed.pdb"


def test_fret_rate_spectrum_reads_kappa2_from_its_own_key():
    """The FRET rate is proportional to kappa^2 at a fixed Foerster radius.

    ``kappa2`` was read from the ``forster_radius`` key, so a caller's
    orientation factor was ignored (and a Foerster radius of ~50 A used as one).
    Halving kappa^2 must halve every rate.
    """
    import chisurf.core.structure
    import chisurf.core.structure.labeled_structure as labeled

    structure = chisurf.core.structure.Structure(PDB)
    donor = {"residue_seq_number": 18, "atom_name": "CB"}
    acceptor = {"residue_seq_number": 577, "atom_name": "CB"}
    common = dict(forster_radius=52.0, interleave=False)
    full = labeled.av_fret_rate_spectrum(structure, donor, acceptor, kappa2=2 / 3, **common)
    half = labeled.av_fret_rate_spectrum(structure, donor, acceptor, kappa2=1 / 3, **common)
    rates_full = np.asarray(full)[0, 1]
    rates_half = np.asarray(half)[0, 1]
    assert rates_full.max() > 0.0
    np.testing.assert_allclose(rates_half, 0.5 * rates_full, rtol=1e-10)


def test_filter_weights_of_a_structure_are_its_decay_seen_by_the_filters():
    """The weights named a class and a function that do not exist, so every call raised."""
    import chisurf.core.structure
    import chisurf.core.structure.labeled_structure as labeled
    from chisurf.core.fluorescence.general import calculate_fluorescence_decay

    structure = chisurf.core.structure.Structure(PDB)
    times = np.linspace(0.0, 20.0, num=50)
    spectrum = dict(
        donor_lifetime_spectrum=np.array([1.0, 4.0]),
        donor_av_parameter={"residue_seq_number": 18, "atom_name": "CB"},
        acceptor_av_parameter={"residue_seq_number": 577, "atom_name": "CB"},
    )
    filters = np.vstack([np.ones(times.size), times])
    weights = labeled.av_filtered_fcs_weights(structure, filters, times, **spectrum)
    assert weights.shape == (2,) and np.all(np.isfinite(weights)) and weights[0] > 0.0

    class Response:
        def convolve(self, data, **kwargs):
            return 2.0 * calculate_fluorescence_decay(data, time_axis=times)[1]

    # The accessible volumes are sampled at random: only the convolution's own factor is exact.
    convolved = labeled.av_filtered_fcs_weights(
        structure, filters, times, convolve=Response(), **spectrum
    )
    np.testing.assert_allclose(convolved[0], 2.0 * weights[0], rtol=0.1)


def test_sticking_keeps_the_fit_out_of_its_parameter_list():
    """``Sticking(fit, structure)`` passed the fit as the group's parameter list."""
    from chisurf.core.structure.av.parameters import Sticking

    owner = object()
    sticking = Sticking(owner, None)
    assert sticking.fit is owner
    assert list(sticking.parameters) == []


#: Two exposed sites of T4 lysozyme and FPS's first dye.
T4L = "./test/data/atomic_coordinates/pdb_files/148l.pdb"
LABEL = dict(linker_length=20.0, linker_width=4.5, radius1=3.5, atom_name="CB")


def test_the_distance_distribution_has_the_mean_of_the_sampled_distances():
    """``sum(p * r)`` is <R_DA> of the same two volumes, taken without a histogram.

    The probabilities stood beside the lower edge of their bin, which made the
    mean half a bin (2.6 % on the logarithmic axis, 1.3 A here) too short.
    """
    from chisurf.core.structure import Structure
    from chisurf.core.structure.av import BasicAV

    structure = Structure(T4L)
    donor = BasicAV(structure, residue_seq_number=44, **LABEL)
    acceptor = BasicAV(structure, residue_seq_number=150, **LABEL)
    rng = np.random.default_rng(5)
    ends = []
    for av in (donor, acceptor):
        weight = av.points[:, 3] / av.points[:, 3].sum()
        ends.append(av.points[rng.choice(len(weight), 200_000, p=weight), :3])
    exact = np.sqrt(((ends[0] - ends[1]) ** 2).sum(axis=1)).mean()  # +- 0.02 A

    p, r = donor.pRDA(acceptor)
    assert len(p) == len(r)
    np.testing.assert_allclose(p.sum(), 1.0, atol=1e-9)
    np.testing.assert_allclose(np.sum(p * r), exact, atol=0.3)
    linear = np.linspace(0.0, 150.0, 76)  # wide bins, 2 A
    p, r = donor.pRDA(acceptor, rda_axis=linear)
    np.testing.assert_allclose(np.sum(p * r), exact, atol=0.3)

    counts, edges = donor.pRDA(acceptor, rda_axis=linear, same_size=False)
    assert len(counts) == len(edges) - 1
    np.testing.assert_allclose(np.sum(counts * 0.5 * (edges[1:] + edges[:-1])), exact, atol=0.3)


def test_each_label_has_its_own_accessible_volume():
    """The acceptor's volume was built from the donor's description: R_mp was about zero."""
    from chisurf.core.structure.labeled_structure import LabeledStructure

    structure = LabeledStructure(T4L)
    structure.donor_label = {"residue_seq_number": 44, **LABEL}
    structure.acceptor_label = {"residue_seq_number": 150, **LABEL}
    atoms = structure.atoms
    for av, residue in ((structure.donor_av, 44), (structure.acceptor_av, 150)):
        anchor = atoms["xyz"][(atoms["res_id"] == residue) & (atoms["atom_name"] == "CB")][0]
        reach = np.sqrt(((av.points[:, :3] - anchor) ** 2).sum(axis=1)).max()
        assert reach < LABEL["linker_length"] + 5.0, f"the dye of residue {residue} is elsewhere"
    assert 40.0 < structure.dRmp < 60.0
