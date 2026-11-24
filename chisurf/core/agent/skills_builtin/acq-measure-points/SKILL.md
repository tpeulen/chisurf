---
name: acq-measure-points
description: >-
  Drive the experimental setup through phacq (the Acq / Record plugin) from the
  agent: measure point scans (xy positions) for a set duration, stop a
  measurement automatically when the count rate falls too low (bleaching or an
  empty spot), run FCS power series at increasing laser power, and watch the
  live count rates. Use when the user asks to record/measure with the
  instrument, scan xy, do a point measurement, stop on low count rate, or run
  an acquisition series.
triggers:
  - measure
  - record
  - acquisition
  - acq
  - phacq
  - measure xy
  - point measurement
  - scan xy
  - image scan
  - stop when count rate
  - count rate too low
  - bleached
  - bleaching
  - stop measurement
  - live measurement
  - laser power series
  - acquisition series
  - record for
  - measure for
  - 2 hours
  - timed measurement
experiments: [TTTR, TCSPC, FCS]
tools:
  - list_files
  - run_python
  - ask_user
  - describe_session
---

# Driving acquisition (phacq / Record) from the agent

ChiSurf's acquisition plugin (`chisurf.plugins.core.acq`) records TTTR photon
streams through libphacq: a `RecordSession` starts/stops a photon source
(simulated, replayed, or a real TCSPC device via `devices.attached_devices`),
writes each run to its own PTU, and registers it in the project. Point
measurements (`live.points.PointSequence`) park the scanner on each picked xy
point and record there; `BleachDetector` ends a point automatically when the
count rate stays at background.

The agent does not click the GUI — it drives the same model code headless with
`run_python` (safety `dangerous`; the session must allow code execution). All
paths below are relative to the chisurf package root.

## 1. What is connected

```python
from chisurf.plugins.core.acq.live import devices
rows = devices.attached_devices()          # passive listing, never opens hardware
print([(r.key, r.label) for r in rows])
```

`devices.open_device(entry)` opens one (on the instrument machine this can
grab the live unit — only do it when the user asked for a real measurement).

## 2. Measure xy points for a duration, stop early on low count rate

```python
from chisurf.plugins.core.acq.live.points import PointSequence, BleachDetector
from chisurf.plugins.core.acq.live.session import RecordSession

points = [(10.0, 20.0), (30.0, 40.0)]       # µm, stage coordinates
bleach = BleachDetector(background_cps=200.0, fraction=0.2, bin_s=1.0,
                        baseline_s=5.0, hold_s=10.0)
seq = PointSequence(source, points=points, duration_s=2*3600,   # 2 h per point
                    bleach=bleach)                              # stop when rate too low
seq.start()
while not seq.finished:                     # poll; each point ends on timeout OR bleach
    time.sleep(5)
    print(seq.status())                     # per-point stop_reason: "duration" | "bleached"
seq.stop()
```

`BleachDetector` semantics: the first `baseline_s` seconds set the
molecule's level; the point ends when the rate stays below
`fraction × level` (but above `background_cps`) for `hold_s` seconds — i.e.
the molecule bleached / left the focus. Tune `fraction` (0.1–0.3) and
`hold_s` to the sample; ask the user for the count-rate threshold if they
named one ("stop when the rate drops below 5 kcps" → set `background_cps`
and `fraction` accordingly).

## 3. FCS power series acquisition

Same point, looped over laser powers — set the power through the laser device
(`live.laser` / the Sepia head's power) between runs, one `RecordSession` per
power, each saved to its own PTU (`output_paths.py` naming), then correlate
and fit with the `fcs-power-series` skill:

```python
powers_uw = [10, 50, 100, 500, 1000]
for p in powers_uw:
    laser.set_power_uw(p)                  # only on a connected real/sim laser
    session = RecordSession(source, duration_s=60.0, name=f"pwr_{p}uW")
    session.start(); session.wait(); session.stop()
```

Each run lands as a dataset; name files so the power is parseable
(`pwr_10uW.ptu` …) — the `fcs-power-series` skill reads exactly that pattern.

## 4. Safety rules (instrument)

* **Never open or command real hardware unless the user explicitly asked for
  a live measurement on the instrument machine.** Enumeration
  (`attached_devices`) is passive and safe; opening a device is not.
* Timed stopping is opt-in: always pass an explicit `duration_s` unless the
  user said "run until I stop it".
* Each measurement → its own output file; never overwrite a live recording.
* Report per-detector count rates from `session.snapshot()` /
  `trace_1s()` — the QC block (`live.qc`) has `background_cps` and the 1 s
  rate trace.
* After acquisition, register the run: `session.register()` lands it in the
  project as a photons dataset with its burst run; then `detect_smfret` /
  `run_burst_analysis` / `create_fit` continue the chain.

## 5. Simulated acquisition (no hardware)

For tests/demos use the built-in simulator source
(`live.instrument_sim` / the acq plugin's `acq.simulation.run` RPC): it
produces a PIE smFRET photon stream with known E/S, so a scripted
measure→analyse chain can be verified end to end without the bench.
