"""The settings window of a dropped file that cannot be loaded on its own.

One modal window per file, one after the other, over the blurred shell: the experiment and the
reader (file type) to read it with, and that reader's own settings form (the form the Read data
panel showed, :class:`chisurf.emtk.reader_settings.ReaderSettingsApp`). It opens with what was
used last for a file of the same ending -- experiment, reader and every setting of its form -- so
the second file of a kind is one *Load*. A curve recorded on setup channels can instead go to the
curve import (*Setup channels…*).
"""

from __future__ import annotations

import copy
import json
import pathlib
from collections.abc import Callable
from typing import Any

from emtk.i18n import tr

MEMORY_FILE = "formats_reader_memory.json"
_VALUE_TYPES = {"value", "choice", "toggle", "slider", "combo", "radio", "spin"}


def _memory_path() -> pathlib.Path:
    from chisurf.core.settings import get_path

    return pathlib.Path(get_path("settings")) / MEMORY_FILE


def load_memory() -> dict:
    try:
        return json.loads(_memory_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save_memory(memory: dict) -> None:
    path = _memory_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(memory, indent=1, sort_keys=True), encoding="utf-8")


def setting_attrs(spec: Any) -> list[str]:
    """The reader attributes a form edits (file and folder fields excluded: a path is the file's)."""
    out: list[str] = []

    def walk(sections):
        for section in sections or ():
            if not isinstance(section, dict):
                continue
            attr = section.get("attr")
            if (
                attr
                and section.get("type") in _VALUE_TYPES
                and section.get("kind") not in ("file", "directory")
            ):
                out.append(str(attr))
            walk(section.get("sections"))

    walk(spec.get("sections") if isinstance(spec, dict) else spec)
    return list(dict.fromkeys(out))


def snapshot(reader: Any, attrs: list[str]) -> dict:
    """The values of *attrs* on *reader* that can be written as JSON."""
    values = {}
    for attr in attrs:
        try:
            value = getattr(reader, attr)
            json.dumps(value)
        except (AttributeError, TypeError, ValueError):
            continue
        values[attr] = value
    return values


def restore(reader: Any, values: dict) -> None:
    for attr, value in (values or {}).items():
        try:
            setattr(reader, attr, value)
        except (AttributeError, TypeError, ValueError):
            continue


class DropSettings:
    """The queue of dropped files waiting for their settings, and the window of the first.

    Parameters
    ----------
    experiments : callable
        ``() -> {name: experiment}``; an experiment has ``readers`` (each with ``name``).
    load : callable
        ``load(reader, path) -> bool``: reads *path* with *reader* into the workspace.
    on_loaded : callable, optional
        ``on_loaded(path)`` after a load was started (the shell feeds the tool it was dropped on).
    map_channels : callable, optional
        ``map_channels([path])``: the curve import, for curves recorded on setup channels.
    """

    def __init__(
        self,
        experiments: Callable[[], dict],
        load: Callable[[Any, str], bool],
        on_loaded: Callable[[str], Any] | None = None,
        map_channels: Callable[[list[str]], Any] | None = None,
    ) -> None:
        self._experiments = experiments
        self._load = load
        self.on_loaded = on_loaded
        self.map_channels = map_channels
        self.queue: list[str] = []
        self.path = ""
        self._experiment = ""
        self._reader_name = ""
        self._reader: Any = None
        self.app: Any = None
        self.window: Any = None
        self.chooser_form: Any = None
        self.status = ""
        self.rects: dict[str, tuple] = {}
        #: ``(experiment, reader)`` pairs offered (``None``: every reader), the pair to start with,
        #: and the memory key (default: the file's ending) -- *Read as…* of workspace data.
        self.choices: list[tuple[str, str]] | None = None
        self.preset: tuple[str, str] | None = None
        self.memory_key = ""

    # -- queue -------------------------------------------------------------------------
    def open(
        self,
        paths,
        *,
        choices: list[tuple[str, str]] | None = None,
        preset: tuple[str, str] | None = None,
        memory_key: str = "",
    ) -> None:
        """Queue *paths*; the first opens now when no file is waiting. *choices* restricts the
        readers offered, *preset* is the one to start with, *memory_key* names what is remembered
        (default: the file's ending)."""
        if not self.path:
            self.choices, self.preset, self.memory_key = choices, preset, memory_key
        self.queue += [str(p) for p in paths if str(p) not in self.queue and str(p) != self.path]
        if not self.path:
            self._next()

    @property
    def modal(self) -> bool:
        return bool(self.path)

    def contains(self, x: float, y: float) -> bool:
        return self.window is not None and self.window.contains(x, y)

    def _next(self) -> None:
        self.path, self.app, self.status, self._reader = "", None, "", None
        if not self.queue:
            self.choices, self.preset, self.memory_key = None, None, ""
            return
        self.path = self.queue.pop(0)
        remembered = load_memory().get(self._key()) or {}
        names = self.experiment_names()
        if self.preset and self.preset[0] in names:
            remembered = (
                remembered
                if (remembered.get("experiment"), remembered.get("reader")) == self.preset
                else {"experiment": self.preset[0], "reader": self.preset[1]}
            )
        self._experiment = (
            str(remembered.get("experiment")) if remembered.get("experiment") in names else ""
        )
        if not self._experiment:
            from chisurf.plugins.core.formats.classify import curve_reader

            found = curve_reader(self.path)
            self._experiment = (
                found[0] if found and found[0] in names else (names[0] if names else "")
            )
        readers = self.reader_names()
        self._reader_name = (
            str(remembered.get("reader"))
            if remembered.get("reader") in readers
            else (readers[0] if readers else "")
        )
        self._build(
            remembered.get("values") if remembered.get("reader") == self._reader_name else None
        )

    @staticmethod
    def _suffix(path: str) -> str:
        return pathlib.Path(path).suffix.lower() or pathlib.Path(path).name

    def _key(self) -> str:
        if self.memory_key:
            return self.memory_key + (f":{self.preset[0]}/{self.preset[1]}" if self.preset else "")
        return self._suffix(self.path)

    # -- the chooser (experiment, reader) ---------------------------------------------------
    def experiment_names(self) -> list[str]:
        names = [n for n, e in self._experiments().items() if not getattr(e, "hidden", False)]
        if self.choices is not None:
            names = [n for n in names if any(c[0] == n for c in self.choices)]
        return names

    def reader_names(self) -> list[str]:
        experiment = self._experiments().get(self._experiment)
        names = [str(r.name) for r in getattr(experiment, "readers", ())] if experiment else []
        if self.choices is not None:
            names = [n for n in names if (self._experiment, n) in self.choices]
        return names

    @property
    def experiment(self) -> str:
        return self._experiment

    @experiment.setter
    def experiment(self, value: str) -> None:
        if value == self._experiment:
            return
        self._experiment = value
        readers = self.reader_names()
        self._reader_name = readers[0] if readers else ""
        self._build(None)

    @property
    def reader_name(self) -> str:
        return self._reader_name

    @reader_name.setter
    def reader_name(self, value: str) -> None:
        if value != self._reader_name:
            self._reader_name = value
            self._build(None)

    def reader(self) -> Any:
        """The reader of this file: a copy, whose settings are this window's alone.

        The session has one reader of each kind. Set here, it would read the next file from
        *Read data* or a plain drop the same way, also after *Skip*, and the next file of the queue
        would change it while this one is still being read.
        """
        return self._reader

    def _copy_of_the_reader(self) -> Any:
        from chisurf.core.base import Base

        experiment = self._experiments().get(self._experiment)
        for r in getattr(experiment, "readers", ()) if experiment else ():
            if str(r.name) == self._reader_name:
                own = copy.copy(r)
                if isinstance(r, Base):
                    # The copy took its place in the index of objects.
                    r.unique_identifier = r.unique_identifier
                return own
        return None

    def _build(self, values: dict | None) -> None:
        """The form of the chosen reader, with *values* (remembered) applied."""
        reader = self._reader = self._copy_of_the_reader()
        self.app = None
        if reader is None:
            self.status = "Choose how to read this file."
            return
        restore(reader, values or {})
        if hasattr(reader, "filename"):
            try:
                reader.filename = self.path
            except (AttributeError, TypeError):
                pass
        try:
            from chisurf.emtk.reader_settings import ReaderSettingsApp

            self.app = ReaderSettingsApp(reader)
        except Exception as e:  # noqa: BLE001 - a reader without a form still loads
            self.app = None
            self.status = f"{self._reader_name} has no settings form ({e})."

    # -- actions --------------------------------------------------------------------------
    def load(self) -> bool:
        """Read the file with the chosen reader and settings; remember them for its ending."""
        reader = self.reader()
        if reader is None:
            self.status = "Choose how to read this file."
            return False
        attrs = setting_attrs(self.app.spec) if self.app is not None else []
        memory = load_memory()
        memory[self._key()] = {
            "experiment": self._experiment,
            "reader": self._reader_name,
            "values": snapshot(reader, attrs),
        }
        try:
            save_memory(memory)
        except OSError:
            pass
        path = self.path
        if not self._load(reader, path):
            self.status = "Not loaded: the session is busy or not up."
            return False
        if callable(self.on_loaded):
            self.on_loaded(path)
        self._next()
        return True

    def skip(self) -> None:
        self._next()

    def skip_all(self) -> None:
        self.queue = []
        self._next()

    def channels(self) -> None:
        """Hand the file to the curve import (setup channels) instead of a reader."""
        path = self.path
        if callable(self.map_channels):
            self.map_channels([path])
        self._next()

    # -- drawing --------------------------------------------------------------------------
    CHOOSER = {
        "sections": [
            {
                "type": "choice",
                "attr": "experiment",
                "label": "Experiment",
                "options_source": "experiment_names",
                "description": "What the file was measured as; it decides the models a fit can use.",
            },
            {
                "type": "choice",
                "attr": "reader_name",
                "label": "File type",
                "options_source": "reader_names",
                "description": "How the file is read; its settings are below.",
            },
        ]
    }

    def draw(self, box) -> None:
        """The window of the file in front (call last in the frame: it is drawn over the shell)."""
        if not self.path:
            return
        from emtk import im, im_core
        from emtk.dialog_window import DialogWindow
        from emtk.keys import KEY_ENTER, KEY_RETURN
        from emtk.view_form import FormState, draw_form

        from chisurf.plugins.emtk_layout import path_line

        waiting = f" (+{len(self.queue)} waiting)" if self.queue else ""
        title = f"Read {pathlib.Path(self.path).name}{waiting}"
        if self.window is None or self.window.title != title:
            self.window = DialogWindow(title, size=(640.0, 560.0), modal=True)
            self.window.show()
        if self.chooser_form is None:
            self.chooser_form = FormState()
        pressed = self.window.begin(box)
        path_line(self.path, tr("File: {name}"))
        draw_form(self.CHOOSER, self, self.chooser_form)
        if self.app is not None:
            im.separator()
            draw_form(self.app.spec, self.app.model, self.app.form)
        if self.status:
            im.text(self.status)
        im.separator()
        chosen = None
        for key, label, tip in (
            ("load", tr("Load"), tr("Read the file with these settings (Enter).")),
            ("skip", tr("Skip"), tr("Leave this file out and go to the next one.")),
            ("skip_all", tr("Skip all"), tr("Leave out this file and all that are waiting.")),
            (
                "channels",
                tr("Setup channels…"),
                tr("Import the curves by the setup channel each was recorded on."),
            ),
        ):
            if key == "channels" and not callable(self.map_channels):
                continue
            if key != "load":
                im.same_line()
            if im.button(f"{label}##drop.{key}", role="primary" if key == "load" else None):
                chosen = key
            im.set_item_tooltip(tip)
            self.rects[key] = im.get_item_rect()
        self.window.end()
        if im_core.get_io().key in (KEY_ENTER, KEY_RETURN) and chosen is None:
            chosen = "load"
        if pressed == "close":
            chosen = "skip"
        if chosen:
            getattr(self, chosen)()
