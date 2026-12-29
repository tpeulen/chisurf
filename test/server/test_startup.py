from __future__ import annotations

from unittest.mock import patch

from chisurf.server.startup import rpc_is_available


def test_rpc_is_available_returns_false_for_unreachable():
    available = rpc_is_available("127.0.0.1", 1, timeout_ms=100)
    assert available is False


def test_session_state_from_live_chisurf_returns_none_when_chisurf_unavailable():
    import sys

    orig = sys.modules.get("chisurf")
    if "chisurf" in sys.modules:
        del sys.modules["chisurf"]
    try:
        # Clear cached imports
        for mod in list(sys.modules.keys()):
            if mod.startswith("chisurf.server.startup"):
                del sys.modules[mod]
        from chisurf.server.startup import session_state_from_live_chisurf

        result = session_state_from_live_chisurf()
        assert result is None
    finally:
        if orig is not None:
            sys.modules["chisurf"] = orig


def test_session_state_from_live_chisurf_with_mock():
    from unittest.mock import MagicMock

    import chisurf.server.startup as startup_mod

    mock_cs = MagicMock()
    mock_cs.fits = ["fit1"]
    mock_cs.imported_datasets = ["ds1"]
    # The in-process lists, as chisurf.local_session_lists hands them over.
    mock_cs.local_session_lists.return_value = (["ds1"], ["fit1"])

    with patch.dict("sys.modules", {"chisurf": mock_cs}):
        with patch.object(startup_mod, "sync_current_fit_uid_from_live_chisurf") as mock_sync:
            state = startup_mod.session_state_from_live_chisurf()
            assert state is not None
            assert state.fits == ["fit1"]
            assert state.datasets == ["ds1"]
            mock_sync.assert_called_once_with(state)


def test_sync_current_fit_uid_from_chisurf_current_fit():
    from unittest.mock import MagicMock

    import chisurf.server.startup as startup_mod
    from chisurf.server.session import SessionState

    mock_fit = MagicMock()
    mock_fit.unique_identifier = "fit-gui-1"
    mock_cs = MagicMock()
    mock_cs.current_fit = mock_fit
    mock_cs.fits = [mock_fit]

    state = SessionState(current_fit_uid=None)
    with patch.dict("sys.modules", {"chisurf": mock_cs}):
        startup_mod.sync_current_fit_uid_from_live_chisurf(state)
    assert state.current_fit_uid == "fit-gui-1"


def test_sync_current_fit_uid_from_list_selected():
    from unittest.mock import MagicMock, PropertyMock

    import chisurf.server.startup as startup_mod
    from chisurf.server.session import SessionState

    mock_fit = MagicMock()
    mock_fit.unique_identifier = "fit-selected-1"
    mock_cs = MagicMock(spec_set=["current_fit", "cs", "current_fit_idx", "fits"])
    type(mock_cs).current_fit = PropertyMock(return_value=None)
    mock_cs.current_fit_idx = -1
    type(mock_cs).cs = PropertyMock(return_value=None)
    mock_cs.fits = MagicMock()
    mock_cs.fits.selected = mock_fit

    state = SessionState(current_fit_uid=None)
    with patch.dict("sys.modules", {"chisurf": mock_cs}):
        startup_mod.sync_current_fit_uid_from_live_chisurf(state)
    assert state.current_fit_uid == "fit-selected-1"


def test_no_session_is_built_over_server_proxies():
    """With the fits on a server there are no in-process lists to share."""
    import chisurf
    import chisurf.server.startup as startup_mod
    from chisurf.core.api._proxies import ProxyDatasetList, ProxyFitList

    client = object()
    with (
        patch.object(chisurf, "fits", ProxyFitList(client)),
        patch.object(chisurf, "imported_datasets", ProxyDatasetList(client)),
    ):
        try:
            chisurf.local_session_lists()
        except RuntimeError:
            pass
        else:
            raise AssertionError("proxies were handed over as local lists")
        assert startup_mod.session_state_from_live_chisurf() is None
