"""The settings the burst-FCS app writes go to the temporary folder, never to the account's ~/.chisurf."""

from chisurf.plugins.emtk_hermetic import REAL_CHISURF, assert_untouched, snapshot


def test_the_native_settings_path_is_the_temporary_folder(tmp_path):
    from chisurf.plugins.burst.burst_fcs_correlator.gui.app import create_app

    app = create_app()
    app.close()

    before = snapshot(words=("burst_fcs",))
    from chisurf.core.settings import get_path

    path = get_path("settings")
    assert str(tmp_path) in str(path) and REAL_CHISURF not in path.parents
    assert_untouched(before, words=("burst_fcs",))
