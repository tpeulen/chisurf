"""The burst-companion column names resolve to dictionary terms without a sample.

``rename_columns`` maps the headers of ``.bur``/``.bg4``/``.br4`` files onto the
``mmfdb_burst_column`` vocabulary. The red-channel MLE results of a ``.br4`` companion were
reported as unmapped while their green twins resolved, because the dictionary had no red items.
The detectors carry ``emission|excitation`` names there (R|G is the FRET acceptor signal).
"""

from chisurf.plugins.core.formats.fluorescence.burst_folder_import import (
    dictionary_columns,
    rename_columns,
)


def test_the_red_mle_columns_are_dictionary_terms():
    d = dictionary_columns()
    for name, term in (
        ("Tau (R|G)", "tau_red"),
        ("2I*  (R|G)", "two_istar_red"),
        ("gamma (R|G)", "gamma_red"),
        ("r0 (R|G)", "r0_red"),
        ("rho (R|G)", "rho_red"),
    ):
        assert d[name]["term"] == f"_mmfdb_burst_column.{term}"
    renames, unmapped = rename_columns(
        ["Tau (R|G)", "2I* (R|G)", "gamma (R|G)", "r0 (R|G)", "rho (R|G)", "Tau  (R|G)"], d
    )
    assert renames == {"2I* (R|G)": "2I*  (R|G)", "Tau  (R|G)": "Tau (R|G)"}
    assert unmapped == []


def test_the_historic_detector_names_of_an_old_file_are_kept_and_flagged():
    """Old burst files are not translated (chisurf.core.fluorescence.detector_names)."""
    renames, unmapped = rename_columns(["Tau (green)", "Tau (red)"])
    assert renames == {} and unmapped == ["Tau (green)", "Tau (red)"]


def test_an_unknown_column_is_flagged_not_coined():
    renames, unmapped = rename_columns(["Something New", "First Photon"])
    assert renames == {} and unmapped == ["Something New"]
