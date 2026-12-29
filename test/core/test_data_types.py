"""The data-type register (chisurf.core.registry.data_types): what a file is and which tool opens it.

Written 2026-11-12 by claude-code/Opus 5.5 for the owner. What makes each check fail:

* ChiSurf's own types must sort every file exactly as the classify chain did before the register
  existed (the chain alone, the register switched off) -- a type that disagrees changes what a drop
  does and fails here;
* a malformed type, a duplicate id or two types claiming one (suffix, profile) is refused at load;
* a .pto naming a registered profile in its root tag is of that type whatever its name, a plain
  .pto stays a container, and the longest registered suffix wins over a shorter one;
* a plugin's type defaults to opening in that plugin.
"""

from __future__ import annotations

import pytest

from chisurf.core.registry import data_types as dt
from chisurf.plugins.core.formats import classify as classify_module

UCFRET = {
    "id": "ucfret.queue",
    "label": "UCFRET queue",
    "classify": "setup",
    "kind": "setup",
    "suffixes": [".ucfret.pto"],
    "pto_profile": "UCFRET.Queue",
}


@pytest.fixture
def with_plugin(monkeypatch):
    """The register with ChiSurf's types and one plugin's (ucfret's queue file)."""
    types = dt.load_data_types(plugins={"ucfret_polarized_fret": [UCFRET]})
    monkeypatch.setattr(dt, "_TYPES", types)
    return types


def _write_pto(path, profile: str | None):
    tttrlib = pytest.importorskip("tttrlib")
    handle = tttrlib.PtoFile()
    assert handle.create(str(path), "test"), handle.error()
    if profile is not None:
        tag = tttrlib.PtoTag()
        tag.name, tag.type, tag.target, tag.text = (
            "chisurf.profile",
            tttrlib.PtoType_Text,
            0,
            profile,
        )
        handle.add_tag(tag)
    assert handle.add("test.object", "json", "x", b"{}"), handle.error()
    assert handle.commit(), handle.error()
    handle.close()
    return path


def test_chisurfs_own_types_sort_files_as_the_chain_does(tmp_path, monkeypatch):
    types = dt.load_data_types(plugins={})
    checked = 0
    for t in types:
        for suffix in t.suffixes:
            path = tmp_path / f"probe{suffix}"
            path.write_bytes(b"")
            with monkeypatch.context() as m:
                m.setattr(dt, "data_type", lambda p, types=None: None)  # the chain alone
                before = classify_module.classify(path)
            assert before == t.classify, (t.id, suffix, before)
            assert dt.data_type(path, types).id == t.id
            checked += 1
    assert checked >= 15


@pytest.mark.parametrize(
    "entry,why",
    [
        (dict(UCFRET, classify="queue"), "classify"),
        (dict(UCFRET, kind="queue"), "kind"),
        (dict(UCFRET, suffixes=["ucfret.pto"]), "dot"),
        (dict(UCFRET, colour="red"), "unknown keys"),
        (
            {k: v for k, v in UCFRET.items() if k not in ("suffixes", "pto_profile")},
            "suffixes or a pto_profile",
        ),
    ],
)
def test_a_malformed_type_is_refused(entry, why):
    with pytest.raises(dt.DataTypeError, match=why):
        dt.load_data_types(plugins={"p": [entry]})


def test_duplicates_are_refused_not_resolved_by_order():
    with pytest.raises(dt.DataTypeError, match="declared by"):
        dt.load_data_types(plugins={"a": [UCFRET], "b": [UCFRET]})
    other = dict(UCFRET, id="other.queue")
    with pytest.raises(dt.DataTypeError, match="both claim"):
        dt.load_data_types(plugins={"a": [UCFRET], "b": [other]})
    # same suffix, another profile: two types, both fine
    dt.load_data_types(plugins={"a": [UCFRET], "b": [dict(other, pto_profile="UCFRET.Result")]})


def test_a_pto_is_known_by_its_profile(tmp_path, with_plugin):
    named = _write_pto(tmp_path / "jobs.ucfret.pto", "UCFRET.Queue")
    renamed = _write_pto(tmp_path / "renamed.pto", "UCFRET.Queue")
    plain = _write_pto(tmp_path / "measurement.pto", None)
    other = _write_pto(tmp_path / "foreign.pto", "Someone.Else")
    assert dt.data_type(named).id == "ucfret.queue"
    assert dt.data_type(renamed).id == "ucfret.queue"  # the profile decides, not the name
    assert dt.data_type(plain).id == "pto.container"
    assert dt.data_type(other).id == "pto.container"
    assert (
        classify_module.classify(renamed) == "setup"
        and classify_module.classify(plain) == "container"
    )


def test_the_longest_suffix_wins_and_a_plugin_type_opens_in_its_plugin(tmp_path, with_plugin):
    path = tmp_path / "no-container-yet.ucfret.pto"
    path.write_bytes(b"")  # unreadable: the suffix decides
    t = dt.data_type(path)
    assert t.id == "ucfret.queue" and t.opens_with == "ucfret_polarized_fret"
    assert dt.default_tool(path) == "ucfret_polarized_fret"
    assert dt.default_tool(tmp_path / "x.cs.pto") == ""  # ChiSurf's project: opened, no tool
    assert dt.data_type(tmp_path / "x.unknown") is None


def test_the_shipped_manifests_types_load():
    dt.load_data_types()  # every discovered plugin's types


def test_the_models_offered_for_a_dataset_are_the_registers():
    """A dataset's experiment (what the Datasets dock lists models from) holds exactly the model
    classes the register declares for it, in its order."""
    import chisurf
    from chisurf.core.experiments.bootstrap import ensure_experiments_registered, resolve_class

    ensure_experiments_registered()
    for name in ("TCSPC", "FCS", "PDA", "DEER", "PCH"):
        declared = [resolve_class(p) for p in dt.experiment_models(name)]
        assert declared and None not in declared, name
        assert list(chisurf.experiment[name].model_classes) == declared, name
    assert (
        dt.experiment_models("tcspc") == dt.experiment_models("TCSPC")
        and dt.experiment_models("nothing") == []
    )


def test_every_file_type_of_the_read_data_list_has_a_plain_name():
    """The list showed ``StructureReader``, the name of a class, for a type registered without one."""
    import json
    from pathlib import Path

    register = json.loads(
        Path(dt.__file__).with_name("data_types.json").read_text(encoding="utf-8")
    )
    readers = [
        reader
        for experiment in register["experiments"].values()
        for reader in experiment.get("readers", [])
    ]
    assert readers
    assert not [r["class"] for r in readers if not r.get("params", {}).get("name")]
