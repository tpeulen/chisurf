---
type: Development Note
title: Operating and checking a window without a screen
description: Keyboard navigation, persisted window geometry, and the shared emtk Driver used to verify ChiSurf controls.
tags: [development, headless, emtk, interaction, testing]
audience: developer
---

# Operating and checking a window without a screen

Forms support Tab and Shift-Tab within the current window. Enter
and Space activate a focused button or toggle. Left and Right adjust sliders;
Up and Down change a focused combo. Tab into a text field to edit its contents.
The focused control has a visible outline. Games accept Shift and keypad arrow
keys; Control, Alt and Meta remain application shortcuts.

![A form with a focused control](../guides/figures/emtk_keyboard_focus.png)

Standalone plugin windows restore size, position and dock layout. A position
outside the primary screen is discarded. An offscreen host has no desktop position.
Viewport-derived panel regions continue following the host size.

The documentation browser inherits the application font and font size. Reset
zoom returns to that configured size. Code blocks retain their code font.

![Documentation using the application font](../guides/figures/emtk_help_font.png)

Use `emtk.testing.Driver` to drive real input into an app without opening a
window. It records screenshot font metrics, locates named controls or captions,
and delivers pointer press/release and keyboard events:

```python
from emtk.keys import KEY_TAB, KEY_RETURN
from emtk.testing import Driver

# app is an existing plugin factory result; disable persistence for test runs.
driver = Driver(app, (1100, 720))
driver.frame(2)
print(driver.ids())
driver.click("run")
driver.settle(timeout=30)
driver.press(KEY_TAB)
driver.press(KEY_RETURN)
driver.screenshot("renders/checked.png")
app.close()
```

Unknown targets raise `LookupError`; unfinished workers raise `TimeoutError`.
The driver does not close the app. Tables and node editors consume handled
wheel events once; idle redraws must leave their scroll or zoom unchanged.

Run targeted files through the project test environment:

```sh
CHISURF_SETTINGS_DIR=/tmp/chisurf-ui-check \
PYTHONPATH="<folder of emtk>:modules/chimol:modules/mmfdb/src:." \
pixi run -e test python -m pytest test/gui/test_autoform_state.py -q
```

Adapt the emtk checkout path to your machine. Build compiled providers with
`pixi run -e test build-extensions` first. Sibling builds use their target
prefix for both tools and HDF5 validation; they must not inherit pixi's
`CONDA_PREFIX`.

A recorded target without a rectangle is currently unavailable, for example an
image canvas before data loads. Driver excludes it from `ids()` and raises
`LookupError` rather than inventing a click location. Composite hosts forward
optional key-release hooks only when a child implements them. Form callbacks
receive the committed field value.

## Declared initial dimensions

A tool reads its first window size from its view spec with
`window_size(spec, default)`: 1200 × 800 pixels where the spec names none, 800 × 600
for Help. A size the user gave the window takes precedence.

## Help on host headers

Shared imaging panels, AI Settings and Photon Table expose their existing panel
explanations when you hover the dock tab or floating window title. The explanation
uses the active language and normal tooltip delay. Close and collapse buttons
keep their own help. Panels without a description add no extra control or row.

When a host draws only a panel's children, or suppresses form titles, it must
pass the panel description to the dock window's `tooltip` field. A description
in the spec alone does not prove it is reachable. Use real delayed hover and
paint checks for docked and floating states, then compare unhovered controls and
geometry at default and narrow sizes. Specific field/table help retains priority.

## Isolated plugin interaction gate

`test/e2e/test_click_all_plugins.py` opens every plugin that declares a window. Each plugin runs in its own process with scratch
settings, metadata, object storage and cache. Worker JSON/log/PNG artifacts
live in `renders/e2e`; their harness_sha256 must match the tested source.
Timeouts, native crashes, missing tours/tooltips and unreachable controls are
explicit failures. A failed factory cannot retain an older PNG as evidence.

Native clicks require a visible effective clip and real engine delivery to
the intended context. The recorder maps translated/scaled child painters to
global coordinates, distinguishes independent engines with identical IDs,
opens actual AutoForm folds and scrolls reachable controls. Tour checks walk
introductions and operate the first real awaited target; duplicate labels
resolve through authoritative geometry/context, and ambiguity fails.
Field text retained for interaction is private to the worker, not serialized.
OS dialogs cancel; service/network and external-process actions remain
guarded. Slow local computations must expose a working Cancel/Stop control.

Re-derive the harness regressions with
`pixi run -e test python -m pytest test/e2e/test_click_all_harness.py -q`
(36 passed), and select real plugin cases with `-k <plugin_id>` on the click-all
file.

## Session curves retain group-member identity

Session curve inputs use ChiSurfAPI, separately from file/MMFDB materialization.
Dataset summaries retain the outer index and list direct members, including
one-member groups. Keep the parent UID and selected member UID together.
get_dataset_info/get_dataset_curve_data accept member_uid; an unknown supplied
UID fails without index/name fallback and never changes the active group member.
IRF/model dataset actions forward these identities while retaining fit_index
and action_fixed slots; a copied IRF retains the selected name.

## Declared tabs and pending edits

Tabs expose scoped header targets such as simulator.decay and
simulator.preview, submit only the selected page and preserve values across
reopen/translation. Switching pages commits pending ordinary values using
the existing parsing/bounds/callback rules before the next page reads them.
Custom controls with their own nested FormState own those pending edits;
the simulator explicitly flushes its auxiliary spectrum input lifecycle.

## Cached curve groups across the API

Add sends the displayed curve group through dataset.load without regenerating
its simulation. The existing payload accepts a validated group envelope with
all member arrays/errors/masks, group/member identities, selected index and
scientific metadata. Trusted reader calibration and its measured IRF survive
JSON transfer. Validation finishes before any session append. Explicit local
API state remains authoritative; the live aliased state keeps its macro/history
route. Local cached Structure groups stay unchanged; remote noncurve data
requires its owning importer and is never silently flattened. Boolean masks
roundtrip through transport/project capture/restore; measurement/error arrays
retain the finite numeric-vector contract.

## Installed runtime resources

Source-only plugin tests and fixtures are excluded from runtime wheel/sdist
resources. Reader JSON, settings and rendering shaders remain installed.
The molecular viewer resolves its bundled 148L/topology/trajectory demos via
its own resource catalogue, retaining explicit user data directories.

## Dense marker and table access regressions

Marker primitives preserve alpha, transforms, clipping and DPI.
Explicit zero marker
weight removes only the outline and keeps automatic fill/visible legends.
Stable column-visibility calls preserve horizontal scroll/selection/revision;
actual visibility transitions still reset and notify once. Test real offscreen
action access after scrolling, rather than assuming a horizontal bar proves it.

## Help windows

Help windows retain the complete document and live links. Header actions and
category filters wrap to the available width; the document scrolls inside its
body while Close remains visible. Dragging the dialog preserves the current
reading position. Check the last category and the last live link at narrow
window sizes and at 2 × device scale, not only the first screen.

Regression examples are
`test/gui/test_native_help_scrolling.py` and
`test/gui/test_help_window_markdown.py`.

## Game input and state contracts

GameApp resolves ordered binding declarations without changing each game's
physical-key/text precedence or result shape. Keep application-shortcut filtering
outside lookup; never inject common Enter/Escape shortcuts that a game does not
have. Scalar model fields are declared for shared export where applicable, while
nested round preparation and atomic commit remain explicit in each game.

Test late validation failure against live model identity, pending input, frame
demand and audio calls. Export equality alone can hide a partially replaced model.
For board-generating input fixtures, seed the actual RNG per case rather than
removing random board/adjacency fields from a comparison.
