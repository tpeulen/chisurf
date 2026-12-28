"""Three-colour PDA is a setting of the PDA experiment, not an experiment.

The colour count decides what a burst becomes — a cell of an S1S2 histogram or a
row of a five-column photon table — but nothing else about PDA changes with it:
the same reader reads the same files, the same burst search finds the same
windows. These tests pin the consequences of that: one experiment holds both
model families, the model list is filtered by what the loaded dataset actually
carries.
"""

from __future__ import annotations

import numpy as np

from chisurf.core.experiments import packaged_experiment_config


def _two_colour_curve():
    """Return a minimal dataset carrying a two-colour S1S2 payload."""
    import chisurf.core.data

    return chisurf.core.data.DataCurve(
        name="s1s2",
        load_filename_on_init=False,
        x=np.arange(4.0),
        y=np.ones(4),
        pda={"s1s2": np.ones((2, 2)), "ndim": 2},
    )


def _three_colour_curve():
    """Return a simulated three-colour burst table."""
    from chisurf.core.experiments.pda3c import Pda3cSimulatorReader

    return Pda3cSimulatorReader(n_bursts=200, seed=5).read()[0]


# ── one experiment ─────────────────────────────────────────────────────────


def test_the_configuration_holds_a_single_pda_experiment():

    config = packaged_experiment_config()
    pda_sections = [k for k in config if k.startswith("pda")]
    assert pda_sections == ["pda"]

    models = config["pda"]["models"]
    assert any("pda2c" in m for m in models)
    assert any("pda3c" in m for m in models)


def test_both_model_families_and_all_readers_are_registered():
    from chisurf.core.experiments.bootstrap import ensure_experiments_registered

    registry = ensure_experiments_registered()
    assert [name for name in registry if name.upper().startswith("PDA")] == ["PDA"]

    pda = registry["PDA"]
    assert "PDA3c (three-colour)" in pda["models"]
    assert "PDA2c-discrete" in pda["models"]
    assert "Simulator (3-colour)" in pda["readers"]


# ── the model list follows the data ────────────────────────────────────────


def test_a_model_is_offered_only_for_the_data_it_can_fit():
    from chisurf.core.experiments.core import Experiment
    from chisurf.core.models.pda2c.simple import Pda2cSimpleModel
    from chisurf.core.models.pda3c.pda3c import Pda3cModel

    experiment = Experiment(name="PDA")
    experiment.add_model_classes([Pda2cSimpleModel, Pda3cModel])

    assert experiment.get_model_names(_two_colour_curve()) == [Pda2cSimpleModel.name]
    assert experiment.get_model_names(_three_colour_curve()) == [Pda3cModel.name]
    # No selection filters nothing out.
    assert len(experiment.get_model_names()) == 2


def test_the_model_list_looks_through_the_group_a_reader_returns():
    """The dataset list holds the group, not the curve: its model list was the wrong one."""
    from chisurf.core.data import ExperimentDataCurveGroup
    from chisurf.core.experiments.core import Experiment
    from chisurf.core.experiments.pda3c import Pda3cSimulatorReader
    from chisurf.core.models.pda2c.simple import Pda2cSimpleModel
    from chisurf.core.models.pda3c.pda3c import Pda3cModel

    experiment = Experiment(name="PDA")
    experiment.add_model_classes([Pda2cSimpleModel, Pda3cModel])

    three = Pda3cSimulatorReader(n_bursts=200, seed=5).read()
    assert experiment.get_model_names(three) == [Pda3cModel.name]
    two = ExperimentDataCurveGroup([_two_colour_curve()])
    assert experiment.get_model_names(two) == [Pda2cSimpleModel.name]


def test_a_model_that_declares_nothing_stays_offered():
    """The filter may only remove models that would fail, never surprise ones."""
    from chisurf.core.experiments.core import Experiment
    from chisurf.core.models.description import tcspc_lifetime as LifetimeModel

    experiment = Experiment(name="TCSPC")
    experiment.add_model_class(LifetimeModel)
    assert experiment.get_model_names(_two_colour_curve()) == [LifetimeModel.name]
