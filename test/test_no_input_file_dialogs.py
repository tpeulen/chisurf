"""No plugin UI asks the user for an input file: data enters ChiSurf through one drop.

The owner's rule (okf/specs/data-workspace.md, *Acceptance*): the shell's drop is the only place
the UI takes an input file; a plugin takes its input from the Datasets workspace (its manifest's
``accepts[].from_workspace``, chisurf.core.plugin.workspace_input). Saving and exporting outputs
keep their save dialogs, and the API and CLI keep their file paths.

This scans the plugins' GUI code (everything under ``chisurf/plugins`` except tests and CLIs) for
the three ways an input file used to come in:

* ``dialog`` -- an emtk ``FileDialog`` that is not a save dialog, or a helper asked for one
  (``choose_file``, ``ask``, ``open_file_dialog``, ... called with mode ``"open"``/``"folder"``);
* ``drop`` -- a drop hook (``files_dropped``, ``on_files_dropped``, ``on_paths_dropped``,
  ``take_drop``): files dropped on a plugin go to the workspace through the shell (or, for a hub's
  step named in :data:`DROP_JOINS_WORKSPACE`, through the step, which registers them there first);
* ``mmfdb`` -- the MMFDB ``DatasetPicker``, which hands a plugin a local file path.

A dialog that is not an input -- it repairs a link, or names where an output goes -- carries a
``# not-input: <reason>`` comment on its line or the line above, and its file is named with that
reason in :data:`NOT_INPUT` here: the exception is explicit, reviewed, and does not spread.

``test/input_file_dialog_allowlist.txt`` lists what is still there (``<file>: <kind>``). It only
**shrinks**: a migrated plugin is struck from it, a new entry fails, and a stale entry (the code
is gone) fails too, so the list stays the truth.
"""

from __future__ import annotations

import ast
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
PLUGINS = ROOT / "chisurf" / "plugins"
ALLOWLIST = ROOT / "test" / "input_file_dialog_allowlist.txt"

DROP_HOOKS = {"files_dropped", "on_files_dropped", "on_paths_dropped", "take_drop"}
#: Helpers that open a file dialog for their caller; asked for an input when called with an open
#: or folder mode (a save mode is fine).
DIALOG_HELPERS = {
    "choose_file",
    "ask",
    "open_file_dialog",
    "choose_open",
    "choose_folder",
    "_ask_path",
    "ask_path",
    "_open_dialog",
    "open_dialog",
    "_dialog",
}
INPUT_MODES = {"open", "folder"}
#: Card tools (chisurf/emtk/card_shell.py) open an input file through these, without a mode.
CARD_OPEN_HELPERS = {"open_file"}
#: ... and the MMFDB picker through this.
CARD_DATABASE_HELPERS = {"open_database"}
PRAGMA = "# not-input:"
#: Files whose ``# not-input:`` dialogs are allowed for good, with the reason. Not a worklist.
NOT_INPUT = {
    "chisurf/plugins/core/acq/live/cmc_light/gui.py": (
        "The CMC Light panel's own settings JSON and excitation step-sequence CSV: tool state it "
        "saves and reloads (Save writes them, an output); measurements come from the workspace."
    ),
    "chisurf/plugins/modelling/fret/gui/docking_card.py": (
        "Docking output directory: where the docking results are written, an output (the structures "
        "and the project or FPS plan come from the workspace)."
    ),
    "chisurf/plugins/quenching_estimator/gui/analysis_card.py": (
        "Write results: the folder the analysis tables are written to, an output (the measurement "
        "tables come from the workspace)."
    ),
    "chisurf/plugins/burst/alex_suite/gui/step_apps.py": (
        "Titration export: the CSV the fitted series is written to, an output (the titration's "
        "burst runs come from the workspace)."
    ),
    "chisurf/plugins/microscopy/clsm/gui/app.py": (
        "CLSM exports (TIFF image, decay CSV, saved regions, settings) are saved; Load regions reads "
        "this tool's own region file (its state, not measurement data, as the imaging base's saved "
        "regions)."
    ),
    "chisurf/plugins/microscopy/region_mle/gui/app.py": (
        "Region MLE exports a region table (saved); Open results and Load regions reopen this "
        "tool's own output (a results table) and region file, not measurement data."
    ),
    "chisurf/plugins/microscopy/spot_finder/gui/app.py": (
        "Spot Finder exports (region table, regions, settings) are saved; Load regions reads this "
        "tool's own region file (its state, not measurement data)."
    ),
    "chisurf/plugins/microscopy/imaging_emtk/app_base.py": (
        "The imaging tools' dialogs: save dialogs (exports, HDF5, regions) and a tool's own state "
        "files (STATE_DIALOGS: saved regions); a request for measurement data is refused -- it comes "
        "from the workspace."
    ),
    "chisurf/plugins/core/acq/gui/settings_file_dialog.py": (
        "Record, Settings: Load…: the acquisition settings file the tool saved (its state, not "
        "measurement data)."
    ),
    "chisurf/plugins/core/formats/burst_folders/gui/app.py": (
        "Locate the TTTR files: the moved originals of a legacy burst folder that was dropped on the "
        "workspace -- a repair of its links, not data entering it."
    ),
    "chisurf/plugins/core/project_data/gui/app.py": (
        "Locate missing data: 'Search in folder…' / 'Use this file' find the moved original of a "
        "linked dataset -- a repair of the project, not data entering it."
    ),
    "chisurf/plugins/fluorescence_decay/maxent_decay/gui/app.py": (
        "Export / Sample: the folder the MEM result or the sampling chains are written to, an output."
    ),
    "chisurf/plugins/fluorescence_decay/tr_anisotropy/gui/app.py": (
        "Spectra / corrected IRFs: a saved spectrum is the tool's own component list (its state, "
        "like a saved region), the rest are outputs; the polarized decays come from the workspace."
    ),
    "chisurf/plugins/burst/burst_ebfret/gui/dialogs.py": (
        "FileChooser: Save / Export summary / Export traces / Export SMD targets; it refuses any "
        "mode but save (the time series come from the workspace)."
    ),
    "chisurf/plugins/fluorescence_decay/lltf/gui/app.py": (
        "Output directory: where the fit's JSON and plot are written, an output."
    ),
    "chisurf/plugins/tttr/trace_browser/gui/app.py": (
        "Export / CSV: the folder the exported files or their CSV traces are written to, an output."
    ),
    "chisurf/plugins/core/pto_inspector/gui/app.py": (
        "Pack: the folder the new container is written to, an output."
    ),
    "chisurf/plugins/tttr/ptu_alex_creator/gui/app.py": (
        "Batch output folder: where the batch's converted files are written, an output."
    ),
    "chisurf/plugins/tttr/tttr_image_browser/gui/app.py": (
        "Copy raw files / TIFF: the folder the copies or the TIFF stacks are written to, an output."
    ),
    "chisurf/plugins/tttr/tttr_microtime_shifter/gui/app.py": (
        "Output folder: where the shifted copies are written, an output."
    ),
    "chisurf/plugins/tttr/tttr_splitter/gui/controller.py": (
        "Output folder: where the split or converted files are written, an output."
    ),
    "chisurf/plugins/core/acq/gui/record_app.py": (
        "Record, Settings: Save as…: where the acquisition settings file is written, an output "
        "(settings files come in through the workspace drop)."
    ),
    "chisurf/plugins/tttr/tttr_time_windows/gui/controller.py": (
        "Output folder: where a new container is written when a vendor file has none, an output."
    ),
    "chisurf/plugins/burst/burst_fcs_correlator/gui/app.py": (
        "Save settings / pairs / Export curves: files written, outputs (saved settings and pairs come back as setup rows of the workspace)."
    ),
    "chisurf/plugins/burst/burst_fusion/gui/controller.py": (
        "Save settings / Export fusion report: files written, outputs (saved settings come back as setup rows)."
    ),
    "chisurf/plugins/burst/burst_h2mm/gui/native.py": (
        "Save settings, dwell and table exports, plots: files written, outputs (saved settings come back as setup rows)."
    ),
    "chisurf/plugins/burst/burst_mle_analysis/gui/native.py": (
        "Save settings: a file written, an output (it comes back as a setup row of the workspace)."
    ),
    "chisurf/plugins/burst/burst_selection/gui/native.py": (
        "flrCIF export and Save settings: files written, outputs (saved settings come back as setup rows)."
    ),
    "chisurf/plugins/core/code_editor/gui/editor_app.py": (
        "The code editor opens and saves source documents and its project folder (code, not measurement data)."
    ),
    "chisurf/plugins/core/globalview/gui/app.py": (
        "The global-fit network: its own saved document (tool state) and exports."
    ),
    "chisurf/plugins/core/lightpath_simulator/gui/app.py": (
        "The simulator's own graph documents (Load / Save graph), tool state, not measurement data."
    ),
    "chisurf/plugins/core/mmfdb_admin/gui/app.py": (
        "Database administration: importing a CIF into the MMFDB server and exporting samples, not data entering the workspace."
    ),
    "chisurf/plugins/core/plugin_manager/gui/app.py": (
        "Installing plugins (archive or folder), choosing a plugin icon, exporting the plugin table: software, not measurement data."
    ),
    "chisurf/plugins/core/project_browser/gui/app.py": (
        "Project archives imported into / exported from the project database: project management (as Open Project), not data an analysis reads."
    ),
    "chisurf/plugins/core/setup/gui/acq_app.py": ("The acquisition output folder, an output."),
    "chisurf/plugins/core/setup/gui/app.py": (
        "ChiSurf's own configuration file (application settings), not measurement data."
    ),
    "chisurf/plugins/core/style_manager/gui/app.py": (
        "Style sheets: the application's look, not measurement data."
    ),
    "chisurf/plugins/core/updater/gui/package_app.py": (
        "Environment YAML import/export: software packages, not measurement data."
    ),
    "chisurf/plugins/core/zenodo_deposit/gui/app.py": (
        "Files packed into a Zenodo deposit (publication of results), not data an analysis reads."
    ),
    "chisurf/plugins/modelling/hydropro/app.py": (
        "The HYDRO program to run (software) and the CSV/log outputs; the structures come from the workspace."
    ),
    "chisurf/plugins/traj/emtk_tool.py": (
        "A target folder the trajectory tool writes into (an output row); its trajectories and topology come from the workspace."
    ),
}


_BURST_GUI = "chisurf/plugins/burst/burst_analysis/gui"
#: Steps of a hub that take a drop themselves, because the step it lands on says what the files are
#: (the first data, further samples, the recording a setup is read from), and that put every file into
#: the workspace before they use it: ``{file: file that registers what the hook takes}``.
DROP_JOINS_WORKSPACE = {
    f"{_BURST_GUI}/data_selection_app.py": f"{_BURST_GUI}/data_selection_app.py",
    f"{_BURST_GUI}/more_samples_app.py": f"{_BURST_GUI}/more_samples_app.py",
    f"{_BURST_GUI}/setup_selection_app.py": f"{_BURST_GUI}/native.py",
}


def _skipped(path: pathlib.Path) -> bool:
    parts = set(path.relative_to(PLUGINS).parts)
    return bool(parts & {"test", "tests", "cli", "cookiecutter-chisurf-plugin"}) or (
        path.name.startswith("test_")
    )


def _mode_of(call: ast.Call, positional_index: int) -> str | None:
    for kw in call.keywords:
        if kw.arg == "mode" and isinstance(kw.value, ast.Constant):
            return str(kw.value.value)
    if len(call.args) > positional_index:
        arg = call.args[positional_index]
        if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
            return arg.value
    return None


def _name(func: ast.AST) -> str:
    if isinstance(func, ast.Name):
        return func.id
    if isinstance(func, ast.Attribute):
        return func.attr
    return ""


def _pragma(lines: list[str], lineno: int) -> bool:
    """Whether the call on *lineno* (1-based) is marked ``# not-input:`` on its line or above."""
    return any(PRAGMA in lines[i] for i in (lineno - 1, lineno - 2) if 0 <= i < len(lines))


def findings_of(path: pathlib.Path, *, pragmas: list[int] | None = None) -> set[str]:
    """``{"dialog", "drop", "mmfdb"}`` -- which of the three input routes *path* still has.

    Dialogs marked ``# not-input:`` are left out and their line numbers appended to *pragmas*.
    """
    try:
        text = path.read_text(encoding="utf-8")
        tree = ast.parse(text)
    except (SyntaxError, UnicodeDecodeError):
        return set()
    lines = text.splitlines()
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name in DROP_HOOKS:
            found.add("drop")
        if not isinstance(node, ast.Call):
            continue
        name = _name(node.func)
        if name in (
            "FileDialog",
            *DIALOG_HELPERS,
            *CARD_OPEN_HELPERS,
            *CARD_DATABASE_HELPERS,
        ) and _pragma(lines, node.lineno):
            if pragmas is not None:
                pragmas.append(node.lineno)
            continue
        if name == "FileDialog":
            mode = _mode_of(node, 1)
            if mode in (None, *INPUT_MODES):  # the dialog opens for reading unless told to save
                found.add("dialog")
        elif name in DIALOG_HELPERS:
            mode = _mode_of(node, 1)
            if mode in INPUT_MODES:
                found.add("dialog")
        elif name in CARD_OPEN_HELPERS and len(node.args) >= 3:
            # A card tool's own open dialog (chisurf/emtk/card_shell.py: title, filters, on_pick):
            # always for reading. A one-argument ``open_file(path)`` loads a path, no dialog.
            found.add("dialog")
        elif (name in CARD_DATABASE_HELPERS and len(node.args) >= 2) or name == "DatasetPicker":
            found.add("mmfdb")
    return found


def current_entries() -> set[str]:
    """Every ``<file>: <kind>`` the plugins' GUI code holds today."""
    entries: set[str] = set()
    for path in sorted(PLUGINS.rglob("*.py")):
        if _skipped(path):
            continue
        name = path.relative_to(ROOT).as_posix()
        for kind in findings_of(path):
            if kind == "drop" and name in DROP_JOINS_WORKSPACE:
                continue
            entries.add(f"{name}: {kind}")
    return entries


def allowed_entries() -> set[str]:
    return {
        line.strip()
        for line in ALLOWLIST.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    }


def test_no_new_input_file_dialog_drop_hook_or_mmfdb_path_in_a_plugin_ui():
    new = sorted(current_entries() - allowed_entries())
    assert not new, (
        "A plugin UI asks for an input file. Data enters ChiSurf by the one drop and lives in the "
        "workspace: declare accepts[].from_workspace in the manifest and use the generated Input "
        "section (chisurf.core.plugin.workspace_input). New:\n  " + "\n  ".join(new)
    )


def test_the_allowlist_only_shrinks():
    stale = sorted(allowed_entries() - current_entries())
    assert not stale, (
        "These are gone from the code -- strike them from test/input_file_dialog_allowlist.txt:\n  "
        + "\n  ".join(stale)
    )


def test_a_not_input_dialog_is_only_allowed_where_the_guard_names_its_reason():
    marked = {}
    for path in sorted(PLUGINS.rglob("*.py")):
        if _skipped(path):
            continue
        lines: list[int] = []
        findings_of(path, pragmas=lines)
        if lines:
            marked[path.relative_to(ROOT).as_posix()] = lines
    unexplained = sorted(set(marked) - set(NOT_INPUT))
    assert not unexplained, (
        "'# not-input:' dialogs in files NOT_INPUT does not name (a dialog that adds data is an "
        f"input; a repair or output dialog is named there with its reason): {unexplained}"
    )
    assert not sorted(set(NOT_INPUT) - set(marked)), "NOT_INPUT names a file with no marked dialog"


def _registers(path: pathlib.Path) -> bool:
    """Whether *path* calls ``register_result``: what it takes becomes a workspace dataset."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    return any(
        isinstance(node, ast.Call) and _name(node.func) == "register_result"
        for node in ast.walk(tree)
    )


def test_a_step_that_takes_a_drop_registers_it_in_the_workspace():
    for hook, registrar in DROP_JOINS_WORKSPACE.items():
        assert "drop" in findings_of(ROOT / hook), f"{hook} has no drop hook any more: strike it"
        assert _registers(ROOT / registrar), f"{registrar} does not register what {hook} takes"


def test_the_scanner_sees_each_route():
    import textwrap

    def scan(code: str) -> set[str]:
        tmp = PLUGINS / "_scanner_probe.py"
        tmp.write_text(textwrap.dedent(code), encoding="utf-8")
        try:
            return findings_of(tmp)
        finally:
            tmp.unlink()

    assert scan("FileDialog('Open', mode='open')") == {"dialog"}
    assert scan("FileDialog('Open')") == {"dialog"}
    assert scan("FileDialog('Save', mode='save')") == set()
    assert scan("self.ask('Open', 'open', filters, cb)") == {"dialog"}
    assert scan("self.ask('Save', 'save', filters, cb)") == set()
    assert scan("class A:\n    def on_paths_dropped(self, paths):\n        pass") == {"drop"}
    assert scan("DatasetPicker(kinds=['raw_data'])") == {"mmfdb"}
    assert scan("# not-input: repair\nFileDialog('Find', mode='folder')") == set()
