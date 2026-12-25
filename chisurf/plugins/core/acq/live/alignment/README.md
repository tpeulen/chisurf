# Alignment (PhAcq)

Motorised and guided alignment of a confocal instrument on count rate and FCS counts per molecule (CPM). It was
developed and tested on the RVZingle digital twin (`rvzingle/cad/twin`, package `rvz_twin`), which runs the real
stepper-box firmware, the mount mechanics with backlash, a ray-traced light path and tttrlib photon streams.

| Module | Content |
|---|---|
| `../motors.py` | Stepper-box driver (cmc stepper box, firmware 0.5, USB text). `StepperBox` checks BUSY and STATUS after every MOVE; `MotorAxis` moves approach-only with overshoot, has soft limits and refuses DOUBTFUL axes. |
| `scan.py` | Objectives: `RateObjective` (σ from sub-intervals), `CpmObjective` (FCS, s × p cross-correlation). Line scans with slope following. `align_group` with a never-worse guard. `DEFAULT_GROUPS` and `default_procedure` for the RVZingle axes. |
| `guided.py` | The foolproof procedure `GuidedAlignment`: motors check → signal (laser / dye / concentration) → quick check → automatic alignment → detector balance with a knob `Meter` → verdict. Also `Instrument`, `Operator` (`ConsoleOperator`, `VirtualOperator` for the twin), `Limits`. |
| `../../gui/guided_alignment.py`, `.view.json` | The operator's panel (emtk / AutoForm). |
| `../../test/test_guided_alignment.py` | Meter, diagnoses, headless panel. |

Run:
- panel on the twin: `python -m chisurf.plugins.core.acq.gui.guided_alignment --twin` (rvz_twin importable);
- the scenario suite: `python -m rvz_twin guided` in `rvzingle/cad/twin`.

The procedure, the rules behind it and the test results are documented in
`rvzingle/cad/twin/docs/01_alignment_procedure.md` and in the HTML report `rvzingle/cad/twin/docs/report.html`.
