"""Native EMTK app for importing legacy burstwise folders to PTO containers."""

from __future__ import annotations

import logging
from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path
from threading import Event
from typing import Any

from emtk import im
from emtk.app import ImApp
from emtk.docking import DockManager, Region, Split
from emtk.i18n import tr

from chisurf.emtk.help_guide import EmTkGuidedTour, EmTkHelpWindow, TourTarget
from chisurf.emtk.idle import RestsWhenIdle
from chisurf.plugins.emtk_layout import (
    action_button,
    action_caption,
    window_size,
)

from .view_model import BurstwiseImportViewModel

logger = logging.getLogger(__name__)


class BurstwiseImportApp(RestsWhenIdle, ImApp, TourTarget):
    """EMTK application for importing legacy burstwise analysis folders into PTO containers."""

    def __init__(self, model: BurstwiseImportViewModel | None = None) -> None:
        self.item_rects: dict[str, tuple[float, float, float, float]] = {}
        self.model = model or BurstwiseImportViewModel()

        spec = {"window": {"width": 1100, "height": 720}}
        self.window_size = window_size(spec, (1100, 720))

        super().__init__(self._draw_ui)

        self.running: bool = False
        #: The folder picker of *Locate folder…*, and its window, while open.
        self.folder_dialog: Any = None
        self.folder_window: Any = None
        self.status: str = tr("Select a legacy burstwise folder to import.")
        self.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="burstwise-importer")
        self.future: Future[Any] | None = None
        self.cancel = Event()

        self.docks = DockManager(
            Split("h", 0.50, Region("setup"), Split("v", 0.65, Region("results"), Region("log"))),
            name="burstwise_import",
        )
        self.docks.add_window(
            "setup", tr("Burstwise folder & settings"), self.draw_setup, dock="setup"
        )
        self.docks.add_window(
            "results", tr("Conversion results"), self.draw_results, dock="results"
        )
        self.docks.add_window("log", tr("Import log"), self.draw_log, dock="log")

        gui = Path(__file__).parent
        self.help_window = EmTkHelpWindow(
            title=tr("Burstwise → PTO help"),
            resource=gui / "help.md",
            owner=self,
            on_start_guide=self.start_guide,
            size=(700.0, 520.0),
        )
        self.tour = EmTkGuidedTour(
            steps=gui / "guide.json",
            get_target_rect=lambda key: self.item_rects.get(key),
            owner=self,
            wait_for_controls=True,
        )

    def start_guide(self) -> None:
        """Start the interactive guided tour."""
        self.help_window.hide()
        self.tour.start()

    def scan(self, folder: str | Path | None = None) -> dict | None:
        """Scan target folder and populate detected tables and parameters."""
        try:
            inv = self.model.scan(folder)
            self.status = self.model.status_text
            return inv
        except Exception as exc:
            err = f"Scan failed: {exc}"
            self.model.status_text = err
            self.model.messages.append(err)
            self.status = err
            return None

    def convert(self) -> None:
        """Start conversion in background thread."""
        if self.running or not self.model.inventory:
            return
        missing = self.model.missing_sources()
        if missing and not self.model.dry_run:
            self.status = self.model.status_text = tr(
                "No measurement file for {stems}: locate the folder with the TTTR files first."
            ).format(stems=", ".join(missing))
            self.model.messages.append(self.status)
            return
        self.running = True
        self.model.is_running = True
        self.cancel.clear()
        self.model.status_text = tr("Converting...")
        self.status = self.model.status_text
        # Written into a private staging folder, then moved into the project's analysis
        # containers (adopt_into_project) -- never beside the legacy folder.
        import tempfile

        staging = tempfile.mkdtemp(prefix="burstwise-import-")
        self.future = self.executor.submit(self.model.convert, out_dir=staging)

    def cancel_conversion(self) -> None:
        """Signal cancellation of ongoing conversion."""
        self.cancel.set()
        self.model.messages.append(tr("Conversion cancelled by user."))

    def poll(self) -> None:
        """Check status of asynchronous conversion."""
        if self.future is not None and self.future.done():
            try:
                report = self.future.result()
                self.model.report = report
                self.status = report.summary()
                if not self.model.dry_run:
                    added = adopt_into_project(report.containers)
                    self.model.messages.append(
                        tr("{n} burst run(s) added to the Datasets workspace.").format(n=added)
                    )
            except Exception as exc:
                err = f"Conversion error: {exc}"
                self.model.status_text = err
                self.model.messages.append(err)
                self.status = err
            finally:
                self.future = None
                self.running = False
                self.model.is_running = False

    def draw_setup(self, box) -> None:
        """Draw setup pane: folder, scan summary, resolution options, and convert action."""
        pad = 2 * im.get_style().frame_padding[0]
        im.begin_disabled(self.running)

        # Toolbar
        if action_button("guide"):
            self.start_guide()
        self.remember("guide")

        if im.get_line_avail() >= im.calc_text_size(action_caption("help"))[0] + pad:
            im.same_line()
        if action_button("help"):
            self.help_window.show()
        self.remember("help")

        im.separator()

        # Folder selection & scan
        im.text(tr("Burstwise analysis folder:"))
        im.text_wrapped(
            self.model.folder
            or tr("Drop a legacy burstwise folder on the ChiSurf window, or load the example.")
        )
        im.set_item_tooltip(
            tr("Legacy burstwise directory (containing bi4_bur, bg4, br4, Info, .mti).")
        )
        self.remember("folder_input")

        scan_caption = tr("🔍  Scan")
        if im.button(scan_caption, role="primary"):
            self.scan()
            self.tour.notify_used("scan_button")
        im.set_item_tooltip(tr("Scan folder for measurement tables, Info, MTI, and parameters."))
        self.remember("scan_button")

        example_w = im.calc_text_size(action_caption("example"))[0] + pad
        if im.get_line_avail() >= example_w:
            im.same_line()
        if action_button(
            "example",
            tooltip=tr(
                "Point the importer at the legacy sample folder that ships with the plugin "
                "(.bur splits, an .mti file, bg4 backgrounds) and scan it."
            ),
        ):
            self.model.load_example()
            self.tour.notify_used("load_example")
        self.remember("load_example")

        # Inventory details
        if self.model.inventory is not None:
            inv = self.model.inventory
            stems = list(inv.get("tables", {}).keys())
            roles_count: dict[str, int] = {}
            for r_dict in inv.get("tables", {}).values():
                for r in r_dict:
                    roles_count[r] = roles_count.get(r, 0) + 1
            roles_str = ", ".join(f"{r} ({cnt})" for r, cnt in sorted(roles_count.items()))

            im.begin_child("inventory_frame", (0.0, 130.0))
            im.text_colored(
                tr("✓ Found {n} measurement stems").format(n=len(stems)), (0.3, 0.8, 0.3, 1.0)
            )
            if roles_str:
                im.text_wrapped(tr("Tables: {roles}").format(roles=roles_str))

            params = inv.get("parameters", {})
            if params:
                im.text_wrapped(
                    tr(
                        "Folder parameters: selection={sel}, threshold={th}, min_photons={mp}"
                    ).format(
                        sel=params.get("selection", "-"),
                        th=params.get("threshold", "-"),
                        mp=params.get("min_photons", "-"),
                    )
                )

            info_path = inv.get("info")
            if info_path:
                im.text_wrapped(tr("Info file: {name}").format(name=Path(info_path).name))

            mti_path = inv.get("mti")
            if mti_path:
                im.text_wrapped(
                    tr("MTI file: {name} ({n} entries)").format(
                        name=Path(mti_path).name, n=len(self.model.mti_entries)
                    )
                )
            im.end_child()
        else:
            im.text_disabled(tr("Scan a folder to view detected tables, Info, and parameters."))

        # Measurement files not found: say so, and let the user point at them
        missing = self.model.missing_sources() if self.model.inventory is not None else []
        if missing:
            im.text_colored(
                tr("⚠ No TTTR file found for {n} measurement(s): {stems}").format(
                    n=len(missing),
                    stems=", ".join(missing[:6]) + (" …" if len(missing) > 6 else ""),
                ),
                (0.95, 0.6, 0.1, 1.0),
            )
            im.text_wrapped(
                tr(
                    "Bursts are imported only with their photons. Locate the folder that "
                    "holds the measurement files."
                )
            )
            if im.button(tr("📂  Locate folder…"), role="primary"):
                self.locate_folder()
            im.set_item_tooltip(
                tr(
                    "Choose the folder with the TTTR files; it is searched by the file "
                    "names the .mti recorded and by the measurement names, and remembered."
                )
            )
            self.remember("locate_folder")

        # Source resolution options
        im.separator()
        im.text(tr("Source TTTR Resolution:"))
        self.remember("resolution_mode")

        if im.radio_button(tr("Automatic"), self.model.resolver_mode == "auto"):
            self.model.resolver_mode = "auto"
        im.set_item_tooltip(
            tr(
                "The path the .mti recorded when it exists here, else that path with the prefix "
                "below replaced, else its file name searched near the folder, else <stem>.<ext> "
                "beside the folder."
            )
        )
        if (
            im.get_line_avail()
            >= im.calc_text_size(tr("Resolve via .mti prefix mapping"))[0] + 40.0
        ):
            im.same_line()
        if im.radio_button(
            tr("Resolve via .mti prefix mapping"), self.model.resolver_mode == "mti"
        ):
            self.model.resolver_mode = "mti"
        im.set_item_tooltip(
            tr(
                "Look up each raw TTTR path by re-mapping the original drive prefix recorded in the folder's .mti file."
            )
        )

        if im.get_line_avail() >= im.calc_text_size(tr("Stems beside folder"))[0] + 40.0:
            im.same_line()
        if im.radio_button(tr("Stems beside folder"), self.model.resolver_mode == "beside"):
            self.model.resolver_mode = "beside"
        im.set_item_tooltip(
            tr("Find raw TTTR files with matching stems beside the analysis folder.")
        )

        if self.model.resolver_mode in ("mti", "auto"):
            im.text(tr("Old root prefix in .mti:"))
            changed, self.model.old_prefix = im.input_text("##old_prefix", self.model.old_prefix)
            im.set_item_tooltip(tr("Original prefix recorded in .mti (e.g. N:\\)"))
            self.remember("old_prefix")

            im.text(tr("Local root prefix:"))
            changed, self.model.new_prefix = im.input_text("##new_prefix", self.model.new_prefix)
            im.set_item_tooltip(tr("Local path where raw TTTR files reside"))
            self.remember("new_prefix")

        else:
            beside_path = Path(self.model.folder).parent if self.model.folder else Path(".")
            im.text_wrapped(
                tr("Matches <stem>.ht3/.spc/.ptu next to burstwise folder:\n{path}").format(
                    path=str(beside_path)
                )
            )

        # Options
        im.separator()
        changed, self.model.dry_run = im.checkbox(
            tr("Dry run (scan and validate without writing)"), self.model.dry_run
        )
        im.set_item_tooltip(
            tr("Check table mappings and TTTR source resolution without writing .mmfdb.pto.")
        )
        self.remember("dry_run")

        changed, self.model.report_unmapped = im.checkbox(
            tr("Report unmapped columns"), self.model.report_unmapped
        )
        im.set_item_tooltip(tr("Flag legacy columns not matched in the flrCIF dictionary."))
        self.remember("report_unmapped")

        im.text_wrapped(
            tr(
                "The containers go into the project: each measurement's burst runs become "
                "children of its photon stream in the Datasets workspace."
            )
        )

        # Convert action
        im.separator()
        can_convert = bool(self.model.inventory and not self.running)
        im.begin_disabled(not can_convert)
        if action_button(
            "run",
            id="convert_btn",
            tooltip=tr(
                "Convert the legacy burstwise folder into the project's measurement containers."
            ),
            role="primary",
        ):
            self.convert()
            self.tour.notify_used("convert_button")
        self.remember("convert_button")
        im.end_disabled()

        im.end_disabled()

        if self.running:
            cancel_caption = action_caption("cancel")
            cancel_w = im.calc_text_size(cancel_caption)[0] + pad
            if im.get_line_avail() >= cancel_w:
                im.same_line()
            if action_button("cancel", id="cancel_btn", tooltip=tr("Stop conversion.")):
                self.cancel_conversion()

        im.text_wrapped(self.model.status_text)
        self.remember("status")

    def draw_results(self, box) -> None:
        """Draw results pane: list of written containers and unmapped columns."""
        rep = self.model.report
        self.remember("results_pane")
        if rep is None:
            im.text_disabled(tr("No conversion results yet. Run conversion to inspect output."))
            return

        im.text_colored(
            tr("Containers written: {c} | Measurements: {m}").format(
                c=len(rep.containers), m=len(rep.stems)
            ),
            (0.3, 0.8, 0.3, 1.0) if rep.containers else (0.8, 0.8, 0.3, 1.0),
        )
        im.separator()

        # Written containers
        if rep.containers:
            im.text(tr("Written .mmfdb.pto containers:"))
            if im.begin_table(
                "pto_results_table",
                2,
                im.TableFlags.BORDERS | im.TableFlags.ROW_BG | im.TableFlags.SCROLL_Y,
                (0.0, 160.0),
            ):
                im.table_setup_column(tr("Stem"), im.TableColumnFlags.WIDTH_FIXED, 180.0)
                im.table_setup_column(tr("PTO Container"))
                im.table_headers_row()
                for path_str in rep.containers:
                    im.table_next_row()
                    im.table_next_column()
                    stem = Path(path_str).stem.replace(".mmfdb", "")
                    im.text(stem)
                    im.table_next_column()
                    im.text_wrapped(path_str)
                im.end_table()
        else:
            im.text_disabled(tr("No containers written (dry run or missing source TTTRs)."))

        # Unmapped columns
        if self.model.report_unmapped and rep.unmapped_columns:
            im.spacing()
            im.text_colored(
                tr("⚠️ Flagged unmapped columns ({n} stems):").format(n=len(rep.unmapped_columns)),
                (0.9, 0.6, 0.2, 1.0),
            )
            if im.begin_table(
                "unmapped_cols_table",
                2,
                im.TableFlags.BORDERS | im.TableFlags.ROW_BG | im.TableFlags.SCROLL_Y,
                (0.0, 140.0),
            ):
                im.table_setup_column(tr("Stem"), im.TableColumnFlags.WIDTH_FIXED, 180.0)
                im.table_setup_column(tr("Unmapped Columns"))
                im.table_headers_row()
                for stem, cols in sorted(rep.unmapped_columns.items()):
                    im.table_next_row()
                    im.table_next_column()
                    im.text(stem)
                    im.table_next_column()
                    im.text_wrapped(", ".join(cols))
                im.end_table()

    def draw_log(self, box) -> None:
        """Draw log pane."""
        if im.button(tr("Clear log")):
            self.model.messages.clear()
        im.set_item_tooltip(tr("Clear all log messages."))
        im.separator()
        for msg in self.model.messages:
            im.text_wrapped(msg)

    def locate_folder(self) -> None:
        """Open the folder picker; the chosen folder is searched for the measurement files."""
        from emtk.dialog_window import DialogWindow
        from emtk.file_dialog import FileDialog

        start = (
            self.model.search_dirs[0]
            if self.model.search_dirs
            else (str(Path(self.model.folder).parent) if self.model.folder else None)
        )
        # not-input: finds the photon files a legacy burst folder refers to
        self.folder_dialog = FileDialog(tr("Locate the TTTR files"), mode="folder", directory=start)
        self.folder_window = DialogWindow(
            tr("Locate the folder with the TTTR files"), size=(760, 540), modal=True
        )
        self.folder_window.show()

    def draw_overlays(self, box) -> None:
        """The folder picker over the whole window (drawn last)."""
        if self.folder_dialog is None:
            return
        closed = self.folder_window.begin(box)
        chosen = self.folder_dialog.draw()
        self.folder_window.end()
        if closed or chosen is False:
            self.folder_dialog = self.folder_window = None
        elif chosen:
            self.folder_dialog = self.folder_window = None
            self.model.locate_folder(chosen[0])

    def _draw_ui(self) -> None:
        """Master render callback."""
        self.poll()
        width, height = im.get_main_viewport().size
        im.begin_disabled(self.running)
        self.docks.draw((0.0, 0.0, float(width), float(height)))
        im.end_disabled()

        self.draw_overlays((0.0, 0.0, float(width), float(height)))
        if self.help_window.open:
            self.help_window.draw((0.0, 0.0, float(width), float(height)))
        if self.tour.active:
            self.tour.draw(float(width), float(height))

    def export_settings(self) -> dict:
        """Export current settings."""
        return self.model.export_settings()

    def restore_settings(self, settings: dict) -> None:
        """Restore settings from dictionary."""
        self.model.restore_settings(settings)

    def close(self) -> None:
        """Cleanly terminate background executor."""
        self.cancel.set()
        self.executor.shutdown(wait=False, cancel_futures=True)


def create_app(**kwargs) -> BurstwiseImportApp:
    """Build the Burstwise → PTO converter app (manifest entrypoints.emtk)."""
    from chisurf.emtk.i18n import install

    install()
    return BurstwiseImportApp(**kwargs)


def adopt_into_project(containers) -> int:
    """Put converted containers into the project: each measurement's photon file becomes a photon
    dataset of the workspace, its container that dataset's analysis container
    (:mod:`chisurf.core.project.analysis`), and the container's burst runs its child rows.

    A container whose photon file cannot be found (a folder kept without its raw data) is
    carried by the project all the same, without a photon dataset: its runs are top-level rows.
    Returns the number of runs added.
    """
    import shutil

    from chisurf.core.plugin.workspace_input import register_result
    from chisurf.core.project.analysis import container_dir
    from chisurf.plugins.core.formats.classify import container_entries
    from chisurf.plugins.core.formats.pto import Measurement

    added = 0
    for container in map(Path, containers):
        try:
            with Measurement.open(container, writable=False) as measurement:
                raw = measurement.external_path()
        except Exception:  # noqa: BLE001 - reported, the next container is tried
            logger.warning("cannot open converted container %s", container, exc_info=True)
            continue
        if raw is None or not Path(raw).exists():
            # No photons to hang the runs under: the project keeps the container unowned.
            owner, folder, target = "", container_dir(""), None
        else:
            raw = Path(raw)
            stream = register_result(str(raw), kind="photons", name=raw.name)
            owner = stream.unique_identifier
            folder = container_dir(owner)
            target = folder / f"{raw.stem}.pto"
        if target is None:
            target = folder / container.name
        if target.exists():  # the dataset already has an analysis container (a burst search)
            target = folder / container.name
        shutil.move(str(container), str(target))
        for kind, address in container_entries(target):
            if kind == "bursts":
                register_result(address, kind="bursts", result_of=owner)
                added += 1
    return added


def receive_folder(app: BurstwiseImportApp, payload: dict) -> None:
    """Hand-off receiver (manifest ``accepts`` ``legacy_folder``): a legacy burstwise folder
    dropped on the ChiSurf window, ``payload["folder"]``, is scanned for import."""
    folder = Path(str(payload["folder"])).expanduser()
    if not folder.is_dir():
        raise ValueError(f"{folder} is not a folder")
    if not (folder / "bi4_bur").is_dir() and not (folder / "bur").is_dir():
        try:
            candidates = [
                d
                for d in folder.iterdir()
                if d.is_dir()
                and not d.name.startswith(".")
                and ((d / "bi4_bur").is_dir() or (d / "bur").is_dir())
            ]
            if candidates:
                burstwise = [d for d in candidates if d.name.lower().startswith("burstwise")]
                folder = burstwise[0] if burstwise else candidates[0]
        except OSError:
            pass
    app.model.folder = str(folder.resolve())
    if app.scan() is None:
        raise ValueError(app.status)
