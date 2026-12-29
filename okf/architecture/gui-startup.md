---
type: Architecture
title: GUI Startup
description: The staged, JSON-declared GUI startup path and the laziness invariants that keep it fast.
resource: chisurf/startup/
tags: [startup, gui, performance, plugins]
timestamp: '2026-10-05T00:00:00Z'
---

# Where to pick this up

0. Measure: **All 122 emtk plugins draw a first frame under 100 ms** (worst `ndxplorer` 85 ms;
   26 were over, `chimol` 1634 ms). Re-derive with `python -m build_tools.dev_utils.plugin_frame_times`
   (table in `docs/development/benchmarks.md`). It now also reports `next5` (max of the five frames after
   the first) and `settle` (max frame while worker results land): a first-frame fix that only moves the
   cost one frame later shows there -- `psf_calculator`'s settle was 1290 ms (chimol starting when the
   first volume landed) although its first frame was 48 ms. Traps: the harness shares one warmed emtk
   font cache per run (`EMTK_CACHE_DIR`); on a machine with load average > 10 (parallel agents) first
   frames of 80-ms plugins read 100-180 ms -- check `uptime` and repeat before believing a regression.
   - Open: any new hub or first-frame read follows the pattern -- a hub makes the tool it shows with `chisurf.emtk.background_build.BackgroundBuild` and draws
     `draw_opening(...)`; `ensure_child`/`select` stay synchronous and join a build under way. chimol
     (`ChimolHostApp`, `ChimolView.start/ready`) starts the same way. A store/registry read on the first
     frame goes to a thread and is adopted in `poll()` (`SetupToolbar.reload_async`,
     `catalog.prefetch()`, the saturation dye list). Test drivers that draw frames back to back call
     `background_build.join_all()` first (the shared `emtk_test_input.Driver`, `imaging_emtk.testing`,
     count-rate `Pointer` do); a new local `draw()` helper in a test must too, or it sees the placeholder.
   - Open: closest to the budget are `ndxplorer` 85, `structure_tools` 78 (the rail and heading font;
     its card's `fio.structure` import now lands on the adopt frame), `user_editor` 78
     (markdown details + its own first-frame job thread contending for the GIL), `filetools` 75 and
     the phasor calculator 71. Profile with cProfile around `Driver.frame()` in the harness subprocess.
   - Open: worker threads contend for the GIL with the UI thread: `fcs_saturation`'s `next5` is 26 ms
     while the MMFDB import runs beside it. Heavy imports belong in the plugin's backend process, not a
     thread, if this grows.
   - Tried and reverted: a small `_vocabulary_cache.json` in mmfdb `models.py` -- no gain, because
     `mmfdb.schema.schema` loads the full dictionary cache (~130 ms, 19k `from_dict`) at import anyway
     for six DDL strings. The real fix is a faster dictionary cache load (pickle-speed ~40 ms) or lazy DDL
     in mmfdb; until then the MMFDB open stays off the first frame by threading.

1. Measure: **Embedded server ctor is ~2.2 s** (was 4.3 s on 2026-10-05). Measure with
   `python -X importtime -c "from chisurf.server.app import ChiSurfServer; ChiSurfServer(cmd_port=0, pub_port=0)"`
   and walk each heavy leaf (`scipy.*`, `matplotlib`, `fastapi`, `IMP.bff`, `mmfdb.models`)
   up to its nearest `chisurf.plugins.*.backend.services` ancestor -- that ancestor is
   what the registration loop imported. Trap: `ServiceDispatcher` is created and
   torn down in-process, so time the ctor, not `python -m chisurf` wall time
   (that is noise-dominated on a loaded machine, ±1 s).
2. Open: Left on that path: `IMP.bff` via `core.fitting` (0.3 s; pinned eager by
   `test_bff_is_the_backend`, see `core/fitting/__init__.py`), ebfret `dist`
   (scipy.special, 0.06 s -- goes away with the bff numerics), `mmfdb.models` (0.15 s).
3. Measure: Every RPC method has exactly one owner. The dispatcher's registration
   transaction raises on a second registration; a startup log line
   `Failed to register services for plugin` means a manifest `services` entry
   duplicates the central config (`server_methods.json`, the mmfdb startup
   service). Drop the manifest entry, keep the central owner.

## Resume history (moved out of Where to pick this up)

Moved here unchanged: notes that are history, done work or standing rules rather than the next step.

4. **A service sees only the dependencies it declares**: `context.dependencies` is built from `depends_on`.

# Staged startup

GUI startup is declarative. `AppStartupServiceManager`
(`chisurf/startup/services.py`) loads service specs from JSON files in
`chisurf/startup/services.d/` and runs them in dependency order, grouped by
`surface` (`emtk` for the window, `server`) and `phase`. The entrypoints of the window live in
`chisurf/emtk/session.py` and `chisurf/emtk/post_show.py`.

Two phases matter:

* **`splash`**: what the window needs before it can be used, behind the splash screen
  (`25_emtk_splash.json`: experiments, server, connection, session).
* **`post_show`**: work that waits until the window stands (`35_emtk_post_show.json`: the check for updates).

`_start_service` times every stage. Stages slower than `_SLOW_STAGE_SECONDS`
log at INFO; the full map is available as `AppStartupServiceManager.timings`.
That timing is the measurement tool for any startup regression — read it before
optimizing anything here.

# Laziness invariants

Startup cost is dominated by work that is *discarded*, not by work that is
inherently needed. Four invariants keep it that way; breaking any of them
silently costs seconds.

**Collecting packages do not import their parts.** `chisurf/plugins/core/formats/__init__.py` and
`chisurf/core/fluorescence/__init__.py` serve their submodules through a module `__getattr__` (PEP 562). A
small reader must not bring the whole fluorescence, pandas and scipy stack with it.

**Plugin discovery is cached.** `chisurf.plugins.iter_plugins()` memoizes a
full-tree walk that reads and parses every plugin `__init__.py` and
`manifest.json`. Startup calls it from several places (main window, ribbon
categories). Anything that installs, renames or removes a plugin must call
`invalidate_plugin_cache()`.

**Building a menu imports no plugin.** Names, descriptions and icons come from `manifest.json` and the icon
files (`chisurf/emtk/plugin_icons.py`).

**Service registration imports every plugin backend, so backends import lazily.**
`ChiSurfServer.__init__` calls each manifest's `services` entrypoint, which
imports that plugin's backend module and everything it imports at module
scope. A heavy library imported at module scope in *any* backend -- or in a
core module a backend reaches -- is paid by every start-up whether the tool is
ever opened or not. scipy.signal (via the IRF estimator), scipy.optimize (burst
background, `core.fluorescence.general`), pyplot (FCS MaxEnt) and fastapi (the
FRET API's optional HTTP surface) were each costing 0.3-0.8 s this way; they are
imported inside the function that uses them now.
