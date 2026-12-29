# Burst Selection

Finds the bursts single molecules leave in a photon stream, and stores them in the
container of the measurement.

- Menu: **Burst Selection**, and step 2 of **Burst Analysis**.
- Help of the tool: `gui/help.md`; workflow: `docs/guides/13_burst_identification.md`.

## Input and output

| | |
| --- | --- |
| Input | photon files (`.spc`, `.ptu`, `.ht3`, `.sm`, …) or PTO containers |
| Output | one run per search in the measurement's container, `m000.pto/<run>`: the burst table with its settings, detectors and PIE windows |

The name of the run states the search, the channels, the largest time between photons (ms)
and the smallest number of photons (`sliding_window_All 0.1500#60`). A search with other
settings is a new run; the same settings again replace it.
[Burst folder export](chisurf:tool/burst_folder_export) writes a run as `.bur` tables.

## Interfaces

- Python: `chisurf.plugins.burst.burst_selection.api`
- Command line: `csc burst-selection`; `csc burst-selection contract` prints the contract
- RPC: `burst_selection.jobs.analyze_files`, `burst_selection.jobs.store_results`,
  `burst_selection.results.inspect_bur`, `burst_selection.gmm.fit`,
  `burst_selection.diagnostics.load`, `burst_selection.contract.describe`

The requests and results are described in [`docs/CONTRACT.md`](docs/CONTRACT.md), the
layering of the code, which other tools copy, in
[`docs/REFERENCE_IMPLEMENTATION.md`](docs/REFERENCE_IMPLEMENTATION.md).

## Code

- `api/` — the search (`selection.py`), its settings and results (`models.py`), storing
  (`io.py`), the recorded settings and repeating a search (`record.py`, `reproduce.py`,
  `replay.py`), registration in MMFDB (`mmfdb.py`)
- `backend/services.py` — the RPC handlers
- `server/` — the same handlers as a ZMQ server
- `cli/main.py` — the command line
- `gui/` — the emtk window: view (`native.view.json`), model (`model.py`), app (`native.py`)

Registration in MMFDB is optional and runs after the search: the photon file is archived as
`raw_measurement`, the bursts as `burst_table`, the container as `processed_data`. A failed
registration is a warning; the search keeps its result.
