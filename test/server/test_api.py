from __future__ import annotations

import pytest

import chisurf as cs
from chisurf.core.api import ChiSurfAPI
from chisurf.core.api.context import PluginContext


class DummyDataset:
    def __init__(self, name="test", uid="dummy-uid"):
        self.name = name
        self.unique_identifier = uid
        self.experiment = type("Exp", (), {"name": "TCSPC"})()


class DummyParameter:
    def __init__(self, name="tau", value=1.0):
        self.name = name
        self.value = value
        self.fixed = False
        self.bounds = (0.0, 10.0)
        self.bounds_on = True
        self.link = None
        self.error_estimate = 0.1


class DummyModel:
    def __init__(self):
        self.parameters_all_dict = {"tau": DummyParameter("tau", 3.8)}
        self.name = "TestModel"

    def update(self):
        pass

    def finalize(self):
        pass


class DummyFit:
    def __init__(self, name="Fit1", uid="fit-uid-1"):
        self.name = name
        self.unique_identifier = uid
        self.chi2 = 1.23
        self.data = DummyDataset(name="Data1", uid="data-uid-1")
        self.model = DummyModel()

    def run(self):
        self.chi2 = 0.95


class DummyClient:
    def __init__(self):
        self._calls = []

    def meta__ping(self):
        self._calls.append("meta__ping")
        return {"ok": True, "status": "alive"}

    def dataset__list(self):
        self._calls.append("dataset__list")
        return [
            {"index": 0, "uid": "ds-1", "name": "d1", "type": "DataCurve", "experiment": "TCSPC"},
        ]

    def dataset__get(self, dataset_index=None, dataset_uid=None):
        self._calls.append("dataset__get")
        return {"index": 0, "uid": "ds-1", "name": "d1", "type": "DataCurve", "experiment": "TCSPC"}

    def dataset__remove(self, dataset_indices=None, dataset_uids=None):
        self._calls.append("dataset__remove")
        return {"ok": True}

    def dataset__clear(self):
        self._calls.append("dataset__clear")
        return {"ok": True}

    def fit__list(self):
        self._calls.append("fit__list")
        return []

    def fit__get(self, fit_index=None, fit_uid=None):
        self._calls.append("fit__get")
        return {"uid": "f1", "name": "Fit1", "index": 0}

    def fit__run(self, fit_index=None, fit_uid=None):
        self._calls.append("fit__run")
        return {"ok": True}

    def fit__remove(self, fit_indices=None, fit_uids=None):
        self._calls.append("fit__remove")
        return {"ok": True}

    def fit__clear(self):
        self._calls.append("fit__clear")
        return {"ok": True}

    def parameter__get(self, parameter_name, fit_index=0, fit_uid=None):
        self._calls.append("parameter__get")
        return {"name": parameter_name, "value": 3.8}

    def parameter__set_value(self, parameter_name, value, fit_index=0, fit_uid=None):
        self._calls.append("parameter__set_value")
        return {"ok": True}

    def parameter__set_fixed(self, parameter_name, fixed, fit_index=0, fit_uid=None):
        self._calls.append("parameter__set_fixed")
        return {"ok": True}

    def parameter__set_bounds(self, parameter_name, lower, upper, fit_index=0, fit_uid=None):
        self._calls.append("parameter__set_bounds")
        return {"ok": True}

    def graph__build(
        self, fit_indices=None, fit_uids=None, include_fixed=True, connect_owners=False
    ):
        self._calls.append("graph__build")
        return {"ok": True, "graph": {"nodes": [], "edges": []}}

    def project__info(self):
        self._calls.append("project__info")
        return {"ok": True, "fit_count": 0, "dataset_count": 0}

    def project__save(self, target_path, project_name=None):
        self._calls.append("project__save")
        return {"ok": True}

    def project__load(self, project_path):
        self._calls.append("project__load")
        return {"ok": True}

    def call(self, method, params=None):
        self._calls.append(f"call:{method}")
        return {"ok": True}


class TestChiSurfAPI:
    @pytest.fixture(autouse=True)
    def _isolated_global_lists(self, monkeypatch):
        # These facade tests use DummyDataset, not ExperimentalData. A real
        # DataGroup inherited from an earlier project test deliberately rejects
        # those dummies on append. Own the fixture containers and restore the
        # original globals by identity, rather than leaking order assumptions.
        monkeypatch.setattr(cs, "imported_datasets", [])
        monkeypatch.setattr(cs, "fits", [])

    def test_create_local_mode(self):
        api = ChiSurfAPI(mode="local")
        assert api.mode == "local"
        assert api.client is None

    def test_create_server_mode(self):
        client = DummyClient()
        api = ChiSurfAPI(client=client, mode="server")
        assert api.mode == "server"
        assert api.client is client

    def test_an_unknown_mode_is_refused(self):
        with pytest.raises(ValueError, match="local"):
            ChiSurfAPI(mode="remote")

    def test_state_aliases_globals_when_empty(self):
        """The state must alias the globals even if they are empty (RF-718)."""
        cs.fits.clear()
        cs.imported_datasets.clear()
        api = ChiSurfAPI(mode="local")
        assert api._state.fits is cs.fits
        assert api._state.datasets is cs.imported_datasets

    def test_empty_state_sees_later_global_appends(self):
        """A fit added after construction is visible to the state half (RF-718)."""
        cs.fits.clear()
        api = ChiSurfAPI(mode="local")
        fit = DummyFit(name="LateFit", uid="late-uid")
        cs.fits.append(fit)
        try:
            assert [f["name"] for f in api.list_fits()] == ["LateFit"]
            assert api.get_fit_info(fit_index=0)["ok"] is True
            assert api.fit_count == 1
            assert api.clear_fits()["ok"] is True
            assert len(cs.fits) == 0
        finally:
            cs.fits.clear()

    def test_ping_no_client(self):
        api = ChiSurfAPI(mode="local")
        result = api.ping()
        assert result["ok"] is True

    def test_ping_with_client(self):
        client = DummyClient()
        api = ChiSurfAPI(client=client, mode="server")
        result = api.ping()
        assert result["ok"] is True
        assert "meta__ping" in client._calls

    def test_list_datasets_local(self):
        dataset = DummyDataset(name="test", uid="uid-1")
        cs.imported_datasets.append(dataset)
        try:
            api = ChiSurfAPI(mode="local")
            result = api.list_datasets()
            assert isinstance(result, list)
            assert len(result) >= 1
        finally:
            cs.imported_datasets.clear()

    def test_list_datasets_server(self):
        client = DummyClient()
        api = ChiSurfAPI(client=client, mode="server")
        result = api.list_datasets()
        assert isinstance(result, list)
        assert len(result) == 1
        assert result[0]["name"] == "d1"

    def test_list_fits_local(self):
        fit = DummyFit(name="TestFit", uid="fit-uid")
        cs.fits.append(fit)
        try:
            api = ChiSurfAPI(mode="local")
            result = api.list_fits()
            assert isinstance(result, list)
            assert len(result) >= 1
            assert result[0]["name"] == "TestFit"
            # the server's row: what the last run reached (None: never run), nothing evaluated
            assert result[0]["chi2"] is None
            fit._last_chi2 = 1.23
            assert api.list_fits()[0]["chi2"] == 1.23
            assert "chi2r_current" in api.list_fits(statistics=True)[0]
        finally:
            cs.fits.clear()

    def test_list_fits_server(self):
        client = DummyClient()
        api = ChiSurfAPI(client=client, mode="server")
        result = api.list_fits()
        assert isinstance(result, list)

    def test_run_fit_local(self):
        fit = DummyFit(name="MyFit", uid="run-uid")
        cs.fits.append(fit)
        try:
            api = ChiSurfAPI(mode="local")
            result = api.run_fit(fit_index=0)
            assert result["ok"] is True
            assert result["fit_uid"] == "run-uid"
        finally:
            cs.fits.clear()

    def test_run_fit_server(self):
        client = DummyClient()
        api = ChiSurfAPI(client=client, mode="server")
        result = api.run_fit(fit_index=0)
        assert result["ok"] is True
        assert "fit__run" in client._calls

    def test_get_parameter_local(self):
        fit = DummyFit(name="Fit", uid="p-uid")
        cs.fits.append(fit)
        try:
            api = ChiSurfAPI(mode="local")
            result = api.get_parameter("tau", fit_index=0)
            assert result["ok"] is True
            assert result["parameter"]["value"] == 3.8
        finally:
            cs.fits.clear()

    def test_set_parameter_value_local(self):
        fit = DummyFit(name="Fit", uid="set-uid")
        cs.fits.append(fit)
        try:
            api = ChiSurfAPI(mode="local")
            result = api.set_parameter_value("tau", 5.0, fit_index=0)
            assert result["ok"] is True
        finally:
            cs.fits.clear()

    def test_stale_fit_uid_does_not_fall_back_to_index(self):
        """A uid that matches nothing must not retarget fit 0 (RF-720)."""
        cs.fits.clear()
        cs.fits.append(DummyFit(name="First", uid="uid-a"))
        cs.fits.append(DummyFit(name="Second", uid="uid-b"))
        try:
            api = ChiSurfAPI(mode="local")
            result = api.set_parameter_value("tau", 5.0, fit_uid="closed-uid")
            assert result["ok"] is False
            assert result["error"] == "fit not found"
            assert cs.fits[0].model.parameters_all_dict["tau"].value == 3.8
            assert api.get_parameter("tau", fit_uid="closed-uid")["ok"] is False
            assert api.model_finalize(fit_uid="closed-uid")["ok"] is False
            # A matching uid still wins over the index the signature supplies.
            assert api.set_parameter_value("tau", 5.0, fit_uid="uid-b")["ok"] is True
            assert cs.fits[1].model.parameters_all_dict["tau"].value == 5.0
            assert cs.fits[0].model.parameters_all_dict["tau"].value == 3.8
            # An empty uid means "unspecified" and keeps using the index.
            assert api.set_parameter_value("tau", 2.0, fit_index=0, fit_uid="")["ok"] is True
            assert cs.fits[0].model.parameters_all_dict["tau"].value == 2.0
        finally:
            cs.fits.clear()

    def test_stale_dataset_uid_does_not_fall_back_to_index(self):
        """The same identity rule holds for datasets (RF-720)."""
        cs.imported_datasets.clear()
        cs.imported_datasets.append(DummyDataset(name="First", uid="ds-a"))
        try:
            api = ChiSurfAPI(mode="local")
            result = api.get_dataset_info(dataset_uid="gone")
            assert result["ok"] is False
            assert result["error"] == "dataset not found"
            assert api.get_dataset_info(dataset_uid="ds-a")["dataset"]["name"] == "First"
        finally:
            cs.imported_datasets.clear()

    def test_get_project_info_local(self):
        api = ChiSurfAPI(mode="local")
        result = api.get_project_info()
        assert result["ok"] is True
        assert "fit_count" in result
        assert "dataset_count" in result

    def test_clear_datasets_server(self):
        client = DummyClient()
        api = ChiSurfAPI(client=client, mode="server")
        result = api.clear_datasets()
        assert result["ok"] is True
        assert "dataset__clear" in client._calls

    def test_clear_fits_local(self):
        fit = DummyFit()
        cs.fits.append(fit)
        try:
            api = ChiSurfAPI(mode="local")
            result = api.clear_fits()
            assert result["ok"] is True
            assert len(cs.fits) == 0
        finally:
            cs.fits.clear()

    def test_build_fit_graph_local(self):
        """Local mode builds a real graph instead of raising (RF-719).

        The local branch used to be a hand-copied, drifted duplicate of the
        server service that called a helper it never imported, so it raised
        ``NameError`` for every fit with at least one parameter.
        """
        target = DummyParameter("tau", 3.0)
        linked = DummyParameter("tau", 3.0)
        linked.is_linked = True
        linked.link = target
        fixed = DummyParameter("bg", 1.0)
        fixed.fixed = True

        fit1 = DummyFit(name="Fit1", uid="graph-uid-1")
        fit1.model.parameters_all = [target]
        fit2 = DummyFit(name="Fit2", uid="graph-uid-2")
        fit2.model.parameters_all = [linked, fixed]
        cs.fits.extend([fit1, fit2])
        try:
            api = ChiSurfAPI(mode="local")
            result = api.build_fit_graph()
            assert result["ok"] is True
            nodes = result["graph"]["nodes"]
            edges = result["graph"]["edges"]

            assert [n["node_type"] for n in nodes] == [
                "fit",
                "parameter",
                "fit",
                "parameter",
                "parameter",
            ]
            assert nodes[1]["value"] == 3.0
            # Every parameter hangs off its own fit ...
            assert {(1, 0), (3, 2), (4, 2)} <= {(e["source"], e["target"]) for e in edges}
            # ... the link joins the two same-named parameters ...
            assert {"source": 3, "target": 1, "kind": "link"} in edges
            # ... and a linked parameter never links to itself.
            assert not [e for e in edges if e["source"] == e["target"]]

            # Selection and the fixed-parameter filter reach the service too.
            assert len(api.build_fit_graph(include_fixed=False)["graph"]["nodes"]) == 4
            assert len(api.build_fit_graph(fit_uids=["graph-uid-2"])["graph"]["nodes"]) == 3
            assert len(api.build_fit_graph(fit_indices=[0])["graph"]["nodes"]) == 2
        finally:
            cs.fits.clear()

    def test_build_fit_graph_server(self):
        """Server mode delegates to the client rather than the local service."""
        client = DummyClient()
        api = ChiSurfAPI(client=client, mode="server")
        result = api.build_fit_graph()
        assert result["ok"] is True
        assert "graph__build" in client._calls


class TestPluginContext:
    def test_creation(self):
        client = DummyClient()
        api = ChiSurfAPI(client=client, mode="server")
        ctx = PluginContext(api=api, client=client)
        assert ctx.api is api
        assert ctx.client is client

    def test_list_fits(self):
        client = DummyClient()
        api = ChiSurfAPI(client=client, mode="server")
        ctx = PluginContext(api=api, client=client)
        result = ctx.list_fits()
        assert isinstance(result, list)

    def test_ping(self):
        client = DummyClient()
        api = ChiSurfAPI(client=client, mode="server")
        ctx = PluginContext(api=api, client=client)
        result = ctx.ping()
        assert result["ok"] is True

    def test_no_api(self):
        ctx = PluginContext()
        result = ctx.list_fits()
        assert result == []

    def test_with_main_window(self):
        ctx = PluginContext(api=None, main_window="fake_window")
        assert ctx.main_window == "fake_window"
