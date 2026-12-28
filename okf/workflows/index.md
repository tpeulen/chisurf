# Workflows

* [Knowledge bundle validation](okf-validation.md) — Exact findings, safe fixes and shrinking debt ownership.

* [PRD154 completion prompt](prd-154-execution.md) — Family-sized batches, explicit workstream handoffs and proportionate release verification.

* [Change Tracking](change-tracking.md) - The mandatory loop for every material change: update the matching OKF concept + burn-down, append to the log, mark done, and commit (locally). Keeps changes traceable.
* [Environment & Build](build-and-env.md) - Pixi as the canonical environment/build manager, and building the compiled extensions.
* [IMP from source](imp-local-build.md) - Why `arm64` runs IMP built from `../imp` with `modules/bff` symlinked at `../imp.bff`, how one `.pth` wires the build tree into the env so rebuilds land with no re-install, and how imp-tricks was shadowing `IMP.bff.restraints` out of existence.
* [Testing](testing.md) - The test tasks (non-GUI, GUI, smoke, doctest) and how to run a single test.
* [Windows, macOS and Linux](platforms.md) - What differs between the systems for code and tests, and how an installer is checked with its own Python.
* [Browser version](browser-version.md) - How the web page is built from its wheels and tested in Chrome and inside Pyodide, what a page does not have, and the traps.
* [UI coverage before the prerelease](ui-coverage.md) - Every tool, model editor and guide: what was clicked and computed, the result, what was fixed, what is left, and how to run the sweeps again.
* [Documentation review for the release](documentation-review.md) - The documentation as a whole: reading order, the page names and anchors the program's help links to (tool -> introduction, theory, guide, manual), findings and what is open.
* [Single-molecule FRET pipelines](pipelines-burst.md) - The matrix of inputs, windows, commands and steps from raw photons to the last export: which test holds which combination, the accuracy against simulated truth, and what is not covered.
* [Ensemble, FCS and imaging pipelines](pipelines-analysis.md) - The matrix from raw file to saved project for decays, FCS, images, counting histograms, PDA and DEER: which test holds which path, the accuracy against simulated truth, and what is not covered.
* [Scheduled Maintenance Jobs](scheduled-jobs.md) - Durable macOS LaunchAgents that wake Claude Code headlessly to translate the UI, reconcile docs with the source, and advance the roadmap (`build_tools/jobs/`).
* [Reference checkouts](reference-checkouts.md) — `junk/` holds ~40 reference implementations; annotate what you have mined in the file itself (`CHISURF-REVIEWED` / `TAKEN` / `SKIPPED`), header only, and measure the coverage so "is this source exhausted?" has an answer.
