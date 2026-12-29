"""Exercise portable project persistence in a fresh MMFDB-free interpreter."""

from __future__ import annotations

import os
import subprocess
import sys
import textwrap
from pathlib import Path


def test_lightpath_optional_database_boundary(tmp_path):
    """Pure optical helpers work offline; database operations report capability loss."""
    script = textwrap.dedent(
        r"""
        import importlib.abc
        import sys

        class NoMMFDB(importlib.abc.MetaPathFinder):
            def find_spec(self, fullname, path=None, target=None):
                if fullname == "mmfdb" or fullname.startswith("mmfdb."):
                    raise ModuleNotFoundError("MMFDB deliberately unavailable", name=fullname)
                return None

        sys.meta_path.insert(0, NoMMFDB())
        import numpy as np
        from chisurf.plugins.core.lightpath_simulator.core import workflow
        from chisurf.plugins.core.lightpath_simulator.backend.simulator import OpticalPathSimulator

        assert workflow.has_absorption(["excitation"])
        assert workflow.serialize_numpy(np.array([488.])) == [488.]
        assert workflow.resolve_db_path("explicit.sqlite") == "explicit.sqlite"
        simulator = OpticalPathSimulator(None)
        simulator.load_from_dict({"nodes": [{
            "id": "laser", "type": "light_source", "title": "Laser",
            "inputs": [], "outputs": [{"name": "Light", "is_output": True}],
            "config": {"source_mode": "manual", "manual_lines": "488:1.0"},
        }], "edges": []})
        assert "laser" in simulator.propagate()
        assert simulator.to_instrument_setting().lasers[0].wavelength_nm == 488.
        for operation, arguments in (
            (workflow.simulate_lightpath, ({},)),
            (workflow.save_lightpath, ({},)),
            (workflow.list_lightpaths, ()),
            (workflow.get_lightpath, ("missing",)),
            (workflow.get_probes_info, ()),
        ):
            try:
                operation(*arguments, db_path="explicit.sqlite")
            except RuntimeError as error:
                assert "MMFDB" in str(error) and "unavailable" in str(error)
            else:
                raise AssertionError("Database operation unexpectedly succeeded")
        assert not any(n == "mmfdb" or n.startswith("mmfdb.") for n in sys.modules)
        """
    )
    repo = Path(__file__).resolve().parents[2]
    env = dict(os.environ, CHISURF_SETTINGS_DIR=str(tmp_path / "settings"))
    result = subprocess.run(
        [sys.executable, "-c", script],
        cwd=repo,
        env=env,
        text=True,
        capture_output=True,
        timeout=60,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_real_session_roundtrip_when_mmfdb_is_unavailable(tmp_path):
    """A clean process must save, reload and resave real curve data without MMFDB."""
    script = textwrap.dedent(
        r"""
        import importlib.abc
        import sys
        from pathlib import Path

        class NoMMFDB(importlib.abc.MetaPathFinder):
            def find_spec(self, fullname, path=None, target=None):
                if fullname == "mmfdb" or fullname.startswith("mmfdb."):
                    raise ModuleNotFoundError("MMFDB deliberately unavailable", name=fullname)
                return None

        for name in list(sys.modules):
            if name == "mmfdb" or name.startswith("mmfdb."):
                del sys.modules[name]
        sys.meta_path.insert(0, NoMMFDB())

        import numpy as np
        import chisurf as cs
        from chisurf.core.data import DataCurve, DataGroup
        from chisurf.core.project.storage import load_file, save_file, select_backend
        from chisurf.macros.core_fit import get_project_payload, load_project, save_project

        assert select_backend({"client": {"mode": "embedded"}}) == "file"
        a = DataCurve(x=np.arange(6.), y=np.arange(6.) + 3., name="a", unique_identifier="curve-a")
        b = DataCurve(x=np.arange(6.), y=np.arange(6.) + 8., name="b", unique_identifier="curve-b")
        a.meta_data["sample"] = "portable sample"
        cs.imported_datasets[:] = [DataGroup([a, b], name="measurements", unique_identifier="group-a")]
        cs.fits[:] = []
        target = save_file(get_project_payload("portable"), Path(sys.argv[1]) / "portable")
        assert target.name == "portable.cs.pto"
        cs.imported_datasets[:] = []
        load_project(str(target))
        assert len(cs.imported_datasets) == 1
        restored = cs.imported_datasets[0]
        assert restored[0].unique_identifier == "curve-a"
        assert restored[0].meta_data["sample"] == "portable sample"
        np.testing.assert_array_equal(restored[1].y, b.y)
        changed = restored[1].y.copy()
        changed[2] = 123.
        restored[1].y = changed
        second = save_project(str(Path(sys.argv[1]) / "second.cs.pto"), "second")
        state = load_file(second)
        cs.imported_datasets[:] = []
        load_project(str(second))
        assert cs.imported_datasets[0][1].y[2] == 123.
        assert not any(name == "mmfdb" or name.startswith("mmfdb.") for name in sys.modules)
        print("MMFDB-free real-session save/reload/resave verified")
        """
    )
    repo = Path(__file__).resolve().parents[2]
    env = dict(os.environ, CHISURF_SETTINGS_DIR=str(tmp_path / "settings"))
    paths = [
        repo / "modules/mmfdb/src",
        repo / "modules/imp-tricks/src",
        repo / "modules/chimol",
        repo,
    ]
    # The tree first; the caller's path stays, it names the tttrlib and IMP.bff under test.
    env["PYTHONPATH"] = os.pathsep.join([*map(str, paths), env.get("PYTHONPATH", "")])
    result = subprocess.run(
        [sys.executable, "-c", script, str(tmp_path)],
        cwd=repo,
        env=env,
        text=True,
        capture_output=True,
        timeout=60,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "MMFDB-free real-session save/reload/resave verified" in result.stdout
