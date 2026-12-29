# Burst Selection Workflow Contract

Burst Selection is the reference ChiSurf plugin for workflow-ready plugins. It
has a defined input model, output model, API layer, CLI adapter, ZMQ/RPC adapter,
GUI client, and MMFDB archival adapter. The broader implementation pattern is
documented in `REFERENCE_IMPLEMENTATION.md`.

## Boundary Rule

Keep responsibilities split:

- `api/`: pure Python domain API. No GUI, no RPC transport, no CLI parsing.
- `api/models.py`: dataclass input/output models.
- `api/contract.py`: JSON-safe workflow contract, RPC method names, and payload normalization.
- `api/mmfdb.py`: plugin-owned MMFDB archival for successful analysis results.
- `backend/services.py`: ServiceDispatcher/RPC handlers. It accepts JSON payloads and delegates to `api/`.
- `server/`: ZMQ entry points. It delegates to `backend/services.py`.
- `cli/`: command-line adapter. It builds the same `AnalysisRequest` used by RPC.
- `gui/`: presentation only. It calls `BurstSelectionClient`; it should not own analysis behavior.

Other tools call the API or the RPC contract, never the window.

## Discovering The Contract

CLI:

```bash
csc burst-selection contract
```

RPC:

```json
{
  "method": "burst_selection.contract.describe",
  "params": {}
}
```

Python:

```python
from chisurf.plugins.burst.burst_selection.api import contract_descriptor

contract = contract_descriptor()
```

## Main Analysis Input

Canonical RPC method:

```text
burst_selection.jobs.analyze_files
```

Input payload:

```json
{
  "files": ["/data/m000.spc", "/data/m001.spc"],
  "filetype": null,
  "windows": {
    "prompt": [0, 2048],
    "delayed": [2048, 4095]
  },
  "detectors": {
    "green": {
      "chs": [8, 0, 3],
      "micro_time_ranges": [[0, 4095]],
      "g_factor": 1,
      "l1": 0,
      "l2": 0
    }
  },
  "settings": {
    "photon_filter": {
      "channels": [0, 1, 8, 9],
      "microtime_ranges": [],
      "filter_active": true,
      "used_filter": "burst"
    },
    "burst_detection": {
      "min_photons": 60,
      "photon_window": 5,
      "time_window": 0.06
    }
  },
  "output_dir": "/data/analysis",
  "store": true,
  "selected_setup": "Test",
  "mmfdb": {
    "enabled": true,
    "sample_id": "sample_1",
    "source_artifact_ids": {},
    "register_missing_inputs": true,
    "setup_id": "tttr_detector_setup:bh_spc_130",
    "setup_version": 1
  }
}
```

The adapter normalizes this payload to `AnalysisRequest`.

The bursts go into the container of each measurement, as a run named by the search. A
`.pto` file is its own container; for a photon file of another format the container is
made in `output_dir`, or beside the file without one. `container_dirs` (`{file: folder}`)
names a folder per file. `"store": false` searches without writing;
`burst_selection.jobs.store_results` writes that result later.

## Main Analysis Output

The service envelope is always:

```json
{
  "ok": true,
  "result": {
    "files": ["/data/m000.spc"],
    "dataframes": {
      "/data/m000.spc": []
    },
    "feature_dataframe": null,
    "gmm_fit": null,
    "output_paths": {
      "pto": "/data/analysis/m000.pto",
      "output_folder": "/data/analysis/m000.pto/burst_All 0.1500#60"
    },
    "output_paths_by_file": {
      "/data/m000.spc": {
        "pto": "/data/analysis/m000.pto",
        "output_folder": "/data/analysis/m000.pto/burst_All 0.1500#60"
      }
    },
    "metadata": {
      "n_files": 1,
      "n_bursts": 0,
      "n_selected": 0,
      "n_photons": 0
    },
    "mmfdb_artifacts": {
      "input_artifacts": {
        "/data/m000.spc": "raw_artifact_id"
      },
      "burst_table_artifacts": {
        "/data/m000.spc": "burst_table_artifact_id"
      },
      "container_artifacts": {
        "/data/m000.spc": "container_artifact_id"
      },
      "warnings": []
    },
    "warnings": []
  }
}
```

On failure:

```json
{
  "ok": false,
  "error": "message",
  "error_code": "operation_failed"
}
```

## Supported Methods

- `burst_selection.jobs.analyze_files`: search photon files and store the bursts.
- `burst_selection.jobs.store_results`: store the bursts of a search that ran with `store` off.
- `burst_selection.results.inspect_bur`: inspect a saved `.bur` file.
- `burst_selection.gmm.fit`: fit a Gaussian mixture to burst features.
- `burst_selection.diagnostics.load`: what the window's diagnostics show, as JSON.
- `burst_selection.contract.describe`: return the machine-readable contract descriptor.

## MMFDB Context

MMFDB archival context is nested under `mmfdb`:

```json
{
  "mmfdb": {
    "enabled": true,
    "sample_id": "sample_1",
    "source_artifact_ids": {
      "/data/m000.spc": "existing_raw_artifact_id"
    },
    "register_missing_inputs": true,
    "setup_id": "tttr_detector_setup:bh_spc_130",
    "setup_version": 1
  }
}
```

Semantics:

- `enabled=false`: skip archival.
- `sample_id`: link registered artifacts to an existing sample.
- `source_artifact_ids`: reuse pre-existing raw artifacts by normalized input path.
- `register_missing_inputs=true`: archive inputs not already present in
  `source_artifact_ids`.
- `setup_id`: link MMFDB operations to the detector/PIE setup in `mmfdb_setup`.
- `setup_version`: optional setup version stored in operation/artifact metadata.

GUI behavior:

- When registration in MMFDB is switched on, the window checks whether each raw input's content
  MD5 is already associated with a sample in the object store.
- If the raw content has no sample association, the GUI opens the sample
  registration dialog before calling `burst_selection.jobs.analyze_files`.
- The request contains the selected `sample_id` and any pre-registered
  raw artifacts under the nested `mmfdb` object shown above.
- The selected detector setup is stored in MMFDB before analysis and included as
  `mmfdb.setup_id`, so processed data can be traced to the setup used.
