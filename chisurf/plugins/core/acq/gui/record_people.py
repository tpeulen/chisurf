"""Who measures and for which project: the names the instrument has seen, offered as a list.

Operator and Project in the Session panel are editable choices: the names used before, most
recent first, or a new one typed in -- which is then kept (``<output>/session_names.json``,
beside the instrument's other records). A user mode with ``requires_operator``
(``user_modes.json``; Standard) measures nothing on a real instrument -- no run, no reference --
until an operator is chosen (the simulator is practice: not gated).
"""

from __future__ import annotations

import json
from pathlib import Path

from emtk.i18n import tr

from chisurf.plugins.core.acq.gui.record_host import RecordHost

NAMES_FILE = "session_names.json"


class SessionNamesMixin(RecordHost):
    """The Record model's operator and project lists (mixed into it)."""

    def _names_path(self) -> Path:
        return Path(self.output_dir) / NAMES_FILE

    def _names(self) -> dict:
        """The names file, read again only when it changed (the Session panel asks every
        frame: a disk read per frame showed in the instrument PC's frame times)."""
        path = self._names_path()
        try:
            stamp = (str(path), path.stat().st_mtime_ns)
        except OSError:
            return {}
        cached = self.__dict__.get("_names_cache")
        if cached is not None and cached[0] == stamp:
            return dict(cached[1])
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        doc = doc if isinstance(doc, dict) else {}
        self.__dict__["_names_cache"] = (stamp, doc)
        return dict(doc)

    def _remember(self, kind: str, value) -> None:
        name = str(value or "").strip()
        if not name:
            return
        doc = self._names()
        known = [n for n in doc.get(kind) or [] if n != name]
        doc[kind] = [name, *known]
        path = self._names_path()
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(doc, indent=1, ensure_ascii=False), encoding="utf-8")
        except OSError:
            pass
        # Two names kept within one tick of the file system's clock leave the same time stamp:
        # the second would start from the list before the first and drop it.
        self.__dict__.pop("_names_cache", None)

    # -- the Session panel's choices ---------------------------------------------------------
    def operator_options(self) -> list:
        return [(n, n) for n in self._names().get("operators") or []]

    def project_options(self) -> list:
        return [(n, n) for n in self._names().get("projects") or []]

    def remember_operator(self, value=None) -> None:
        """A chosen or newly typed operator: kept, first in the list next time."""
        self.operator_name = str(value if value is not None else self.operator_name).strip()
        self._remember("operators", self.operator_name)

    def remember_project(self, value=None) -> None:
        self.project_name = str(value if value is not None else self.project_name).strip()
        self._remember("projects", self.project_name)

    # -- the gate ---------------------------------------------------------------------------------
    @property
    def operator_missing(self) -> bool:
        """A mode that requires an operator (Standard) and none chosen: nothing is measured."""
        real = getattr(self, "source_kind", "") == "device" or getattr(
            self, "references_for_simulator", False
        )
        return (
            bool(getattr(self.ui, "requires_operator", False))
            and real
            and not str(getattr(self, "operator_name", "") or "").strip()
        )

    def operator_block_text(self) -> str:
        return tr("Choose the operator first (Session: Operator).")


__all__ = ["NAMES_FILE", "SessionNamesMixin"]
