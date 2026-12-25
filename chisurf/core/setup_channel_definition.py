"""Complete toolkit-free detector setup state and persistence."""

import copy
import json
import logging
from pathlib import Path

import numpy as np

from chisurf.core.data_io.detector_setups import DETECTOR_SETUPS_FILE, setup_lut_open_kwargs
from chisurf.plugins.core.formats import setup_store as store

CONFIG = store.SetupTypeConfig(
    "tttr_detector_setup",
    "tttr_detector_setup",
    "tttr_detector_setup_preferences",
    DETECTOR_SETUPS_FILE,
    "TTTR detector and PIE-window setup",
)


#: The order the user gave detectors and windows: the store's JSON sorts keys, the order is meaning
#: (step 0's first detector is the donor everywhere downstream).
ORDER_KEY = "_order"


#: The per-channel micro-time histograms a setup keeps of the file it was last read with
#: (``{"file_path", "channels": {ch: [counts]}}``, ~0.7 MB of JSON each on a 40-channel setup).
#: Display data, replaced whole when a file is read (:meth:`ChannelDefinition.read_tttr`) and
#: never edited in place -- so a copy of a setup shares them: deep-copying their ~160 000 floats
#: cost 0.1-0.5 s a copy, and the burst workflow copies its setup dozens of times.
PREVIEW_KEYS = ("_microtime_per_channel_decay", "_raw_microtime_per_channel_decay")


def copy_setup(data):
    """A deep copy of the setup *data* that shares its read-only :data:`PREVIEW_KEYS`.

    Parameters
    ----------
    data : dict or None
        A detector setup.

    Returns
    -------
    dict
        Every other key deep-copied, as :func:`copy.deepcopy` would.
    """
    return {
        key: value if key in PREVIEW_KEYS else copy.deepcopy(value)
        for key, value in (data or {}).items()
    }


def _preview_fingerprint(preview):
    """What identifies a preview: its file and a digest of each channel's counts (~5 ms for a
    40-channel setup, against ~100 ms to write them out as JSON)."""
    import hashlib

    if not isinstance(preview, dict):
        return preview
    channels = preview.get("channels") or {}
    out = {}
    for ch, counts in channels.items():
        try:
            data = np.asarray(counts, dtype=np.float64).tobytes()
        except (TypeError, ValueError):
            data = repr(counts).encode()
        out[str(ch)] = hashlib.blake2b(data, digest_size=16).hexdigest()
    return {"file_path": preview.get("file_path", ""), "channels": out}


def setup_signature(value) -> str:
    """A JSON signature of *value* (a setup, or anything) that tells two revisions apart.

    The :data:`PREVIEW_KEYS` of a setup enter as their fingerprint (file, a digest per channel)
    instead of 1.3 MB of JSON per call. Arrays enter by value.
    """
    if isinstance(value, dict) and any(key in value for key in PREVIEW_KEYS):
        value = {
            key: _preview_fingerprint(item) if key in PREVIEW_KEYS else item
            for key, item in value.items()
        }
    return json.dumps(
        value,
        sort_keys=True,
        default=lambda item: item.tolist() if hasattr(item, "tolist") else str(item),
    )


def _with_order(data):
    data = dict(data)
    data[ORDER_KEY] = {
        key: list((data.get(key) or {}).keys()) for key in ("detectors", "windows")
    }
    return data


def _restore_order(data):
    order = data.pop(ORDER_KEY, None) or {}
    for key, names in order.items():
        items = data.get(key)
        if isinstance(items, dict):
            ranked = [n for n in names if n in items] + [n for n in items if n not in names]
            data[key] = {n: items[n] for n in ranked}
    return data


def _save_row(db, name, data, user_id=None, is_public=None):
    store.save_setup_row(
        db,
        CONFIG,
        name,
        _with_order(data),
        user_id=user_id,
        is_public=is_public,
        detectors=data.get("detectors") or {},
        windows=data.get("windows") or {},
        timing_resolution=data.get("tttr_reading") or {},
        burst_defaults=data.get("burst_selection") or {},
    )


def _row_data(row, db):
    configuration = store.json_loads(row.get("configuration_json"))
    data = _restore_order(copy_setup(configuration.get("setup_data") or configuration))
    if row.get("is_public") is not None:
        data["_is_public"] = bool(row["is_public"])
    if row.get("created_by_user_id") is not None:
        data["_owner"] = row["created_by_user_id"]
    return data


def with_detector_names(data: dict) -> tuple[dict, bool]:
    """*data* (a setup) with its detectors under their ``emission|excitation`` names (green ->
    G|G, red -> R|G, yellow -> R|R; :mod:`chisurf.core.fluorescence.detector_names`) -- in the
    detector table and the optical configuration -- and whether anything changed."""
    from chisurf.core.fluorescence import detector_names as dn

    out = copy_setup(data)
    detectors = out.get("detectors") or {}
    renamed = dn.canonical_detectors(detectors)
    changed = list(renamed) != list(detectors)
    out["detectors"] = renamed
    for detector in (out.get("optical_config") or {}).get("detectors", []) or []:
        if isinstance(detector, dict) and detector.get("name"):
            new = dn.canonical(detector["name"])
            changed |= new != detector["name"]
            detector["name"] = new
    return out, changed


class ChannelDefinition:
    def __init__(self, settings=None, file_path=None, db=None):
        self.data = with_detector_names(settings or {})[0]
        self.data.setdefault("detectors", {})
        self.data.setdefault("windows", {})
        self.data.setdefault(
            "tttr_reading",
            {
                "file_type": "auto",
                "macro_time_resolution": 0.0,
                "micro_time_resolution": 0.0,
                "micro_time_binning": 1,
            },
        )
        self.data.setdefault("channel_luts", {})
        self.data.setdefault("channel_dnl", {})
        self.data.setdefault("channel_shifts", {})
        self.data.setdefault("apply_lut", False)
        self.data.setdefault("polarization_resolved", True)
        self.file_path, self.db = file_path, db
        self.setups = {}
        #: The setup the store says was used last (read by :meth:`refresh_setups`, written by :meth:`remember_last_used`).
        self.last_used = ""
        self.current_name = self.data.get("setup_name", "")
        self.preview = {
            int(ch): np.asarray(counts, dtype=float)
            for ch, counts in (self.data.get("_microtime_per_channel_decay") or {})
            .get("channels", {})
            .items()
        }
        self.preview_path = (self.data.get("_microtime_per_channel_decay") or {}).get(
            "file_path", ""
        )
        self.raw_preview = {
            int(ch): np.asarray(counts, dtype=float)
            for ch, counts in (self.data.get("_raw_microtime_per_channel_decay") or {})
            .get("channels", {})
            .items()
        }
        self.on_changed = None
        self._last_g = {}

    def changed(self):
        self.publish_lut()
        if callable(self.on_changed):
            self.on_changed(self.get_settings())

    def get_settings(self):
        result = copy_setup(self.data)
        reading = result["tttr_reading"]
        reading["effective_micro_time_resolution"] = float(
            reading.get("micro_time_resolution", 0)
        ) * max(1, int(reading.get("micro_time_binning", 1)))
        reading["excitation_period"] = float(reading.get("macro_time_resolution", 0))
        result["setup_name"] = self.current_name
        from tttrlib import setup_channel_map

        result["channels"] = setup_channel_map(result)
        return result

    def rename_detector(self, old, new):
        new = str(new).strip()
        if not new or new in self.data["detectors"]:
            raise ValueError("Choose an unused detector name.")
        # the renamed detector keeps its place (the tables list detectors in that order)
        self.data["detectors"] = {
            (new if name == old else name): info for name, info in self.data["detectors"].items()
        }
        if old in self._last_g:
            self._last_g[new] = self._last_g.pop(old)
        for detector in (self.data.get("optical_config") or {}).get("detectors", []):
            if detector.get("name") == old:
                detector["name"] = new
        self.changed()

    def rename_window(self, old, new):
        new = str(new).strip()
        if not new or new in self.data["windows"]:
            raise ValueError("Choose an unused PIE window name.")
        self.data["windows"] = {
            (new if name == old else name): bounds for name, bounds in self.data["windows"].items()
        }
        self.changed()

    def export_lut(self, channel, path):
        from chisurf.plugins.tttr.tttr_lut_tools.api.io import save_lut

        values = self.data["channel_luts"].get(str(int(channel)))
        if values is None:
            raise ValueError("Assign or compute a LUT for this channel first.")
        return save_lut(str(path), {"NTAC_fract": np.asarray(values)})

    def publish_lut(self):
        from chisurf.plugins.core.formats.lut_context import set_active_setup_lut

        kwargs = setup_lut_open_kwargs(self.data)
        set_active_setup_lut(**kwargs)

    def read_setups_payload(self):
        """Read the named setups from the store without changing the model (safe on a worker thread
        when :attr:`db` is ``None``: the store then opens and closes its own handle)."""
        if self.db is not None:
            return store.load_mmfdb_setups(self.db, CONFIG, row_to_data=_row_data)
        return store.load_setups(self.file_path, CONFIG, row_to_data=_row_data)

    def apply_setups_payload(self, payload):
        """Adopt a payload of :meth:`read_setups_payload`; bumps :attr:`setups_generation`."""
        self.setups, stale = {}, {}
        for name, data in (payload.get("setups") or {}).items():
            self.setups[name], changed = with_detector_names(data)
            if changed:
                stale[name] = self.setups[name]
        if stale:
            self._store_detector_names(stale)
        self.last_used = str(payload.get("last_used") or "")
        self.setups_generation = getattr(self, "setups_generation", 0) + 1
        return sorted(self.setups)

    def _store_detector_names(self, setups: dict) -> None:
        """Write *setups* -- read with historic detector names -- back under the new names, once
        (the store then holds none to convert). Only the user's own: a public setup of someone else
        saved here would become a copy owned by this user."""
        try:
            user = store.resolve_active_user_id()
        except Exception:  # noqa: BLE001 - no user: nothing is written, the names are converted on read
            return
        own = {
            name: {k: v for k, v in data.items() if k != "_owner"}
            for name, data in setups.items()
            if data.get("_owner") in (None, user)
        }
        if not own:
            return
        try:
            store.save_setups(
                {"setups": own},
                CONFIG,
                self.file_path,
                save_row_fn=_save_row,
                get_db_fn=(lambda: self.db) if self.db is not None else None,
            )
        except Exception:  # noqa: BLE001 - converted on read again next time
            logging.getLogger(__name__).exception("could not store the converted detector names")

    def refresh_setups(self):
        return self.apply_setups_payload(self.read_setups_payload())

    def remember_last_used(self, name):
        """Store *name* as the last used setup, so the next start opens it (the Qt page does this on every choice)."""
        name = str(name or "")
        if not store.save_setups(
            {"last_used": name},
            CONFIG,
            self.file_path,
            get_db_fn=(lambda: self.db) if self.db is not None else None,
        ):
            raise OSError("The last used setup could not be stored.")
        self.last_used = name

    def open_last_used(self):
        """Select the last used setup if the store still has it; return its name, else ''."""
        if self.last_used and self.last_used in self.setups:
            self.select_setup(self.last_used)
            return self.last_used
        return ""

    def select_setup(self, name):
        if name not in self.setups:
            self.refresh_setups()
        if name not in self.setups:
            raise ValueError(f"Unknown setup: {name}")
        self.data = with_detector_names(self.setups[name])[0]
        self.data.setdefault("tttr_reading", {})
        self.data.setdefault("channel_luts", {})
        self.data.setdefault("channel_shifts", {})
        self.data.setdefault("windows", {})
        self.data.setdefault("detectors", {})
        self.current_name = name
        self.preview = {
            int(ch): np.asarray(counts, dtype=float)
            for ch, counts in (self.data.get("_microtime_per_channel_decay") or {})
            .get("channels", {})
            .items()
        }
        self.preview_path = (self.data.get("_microtime_per_channel_decay") or {}).get(
            "file_path", ""
        )
        self.raw_preview = {
            int(ch): np.asarray(counts, dtype=float)
            for ch, counts in (self.data.get("_raw_microtime_per_channel_decay") or {})
            .get("channels", {})
            .items()
        }
        self.changed()

    def _persist(self, replace=False):
        payload = {"setups": self.setups, "last_used": self.current_name}
        if not store.save_setups(
            payload,
            CONFIG,
            self.file_path,
            replace=replace,
            save_row_fn=_save_row,
            get_db_fn=(lambda: self.db) if self.db is not None else None,
        ):
            raise OSError("Detector setups could not be saved.")

    def save_setup(self, name, public=False):
        name = str(name).strip()
        if not name:
            raise ValueError("Provide a setup name.")
        previous, previous_name = copy.deepcopy(self.setups), self.current_name
        current = copy.deepcopy(self.setups.get(name, {}) or {})
        current.update(self.get_settings())
        current["_is_public"] = bool(public)
        current["setup_name"] = name
        self.setups[name] = current
        self.current_name = name
        try:
            self._persist()
        except Exception:
            self.setups, self.current_name = previous, previous_name
            raise
        self.changed()

    def export_definition(self, path, update_named=False):
        """Atomically export complete working JSON and optionally update its owned named setup.

        The requested named update uses the existing portable model/store operation,
        with its hidden metadata merged into a staged definition. A later store failure
        leaves the working model untouched; the complete exported file may already exist.
        """
        import os
        import tempfile

        target = Path(path).expanduser()
        library = Path(self.file_path or CONFIG.canonical_file).expanduser()
        if target.resolve() == library.resolve():
            raise ValueError(
                "Choose a different file for the working definition and named setup library."
            )
        data = self.get_settings()
        named = None
        if update_named:
            if self.current_name not in self.setups:
                raise ValueError("Select a saved setup before requesting its update.")
            previous = self.setups[self.current_name]
            owner = previous.get("_owner")
            if owner is not None and owner != store.resolve_active_user_id():
                raise PermissionError("Only the setup owner can update the named definition.")
            merged = copy.deepcopy(previous)
            merged.update(data)
            merged["detectors"] = {}
            for name, detector in data["detectors"].items():
                existing = copy.deepcopy((previous.get("detectors") or {}).get(name, {}))
                existing.update(copy.deepcopy(detector))
                merged["detectors"][name] = existing
            named = ChannelDefinition(merged, file_path=self.file_path, db=self.db)
            named.setups = copy.deepcopy(self.setups)
            named.current_name = self.current_name
        # Serialize before touching the durable destination, as the existing history writer does.
        content = json.dumps(data, indent=2, allow_nan=False) + "\n"
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=target.parent,
                prefix=f".{target.name}.",
                delete=False,
            ) as stream:
                temporary = Path(stream.name)
                stream.write(content)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, target)
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
        if named is not None:
            named.save_setup(self.current_name, public=bool(named.data.get("_is_public", False)))
            self.setups = named.setups
            self.changed()
        return target

    def rename_setup(self, name):
        name = str(name).strip()
        if not self.current_name or self.current_name not in self.setups:
            raise ValueError("Select a saved setup first.")
        if not name or name in self.setups:
            raise ValueError("Choose an unused setup name.")
        previous, previous_name = copy.deepcopy(self.setups), self.current_name
        self.setups[name] = self.setups.pop(self.current_name)
        self.setups[name]["setup_name"] = name
        self.current_name = name
        try:
            self._persist(replace=True)
        except Exception:
            self.setups, self.current_name = previous, previous_name
            raise
        self.changed()

    def delete_setup(self):
        if not self.current_name or self.current_name not in self.setups:
            raise ValueError("Select a saved setup first.")
        previous, previous_name = copy.deepcopy(self.setups), self.current_name
        self.setups.pop(self.current_name)
        self.current_name = ""
        try:
            self._persist(replace=True)
        except Exception:
            self.setups, self.current_name = previous, previous_name
            raise

    def _database(self):
        return self.db or store.get_db()

    def calibration_dates(self):
        if not self.current_name:
            return []
        db = self._database()
        if db is None:
            return []
        try:
            key = store.setup_id_for_name(
                self.current_name, store.resolve_active_user_id(), CONFIG.id_prefix
            )
            return list(db.list_setup_calibration_dates(key))
        finally:
            if db is not self.db:
                store.close_owned_db(db)

    def apply_calibration(self, date=None):
        if not self.current_name:
            raise ValueError("Select a saved setup first.")
        db = self._database()
        if db is None:
            raise OSError("Calibration database unavailable.")
        try:
            key = store.setup_id_for_name(
                self.current_name, store.resolve_active_user_id(), CONFIG.id_prefix
            )
            rows = db.get_setup_calibration(key, calibrated_at=date)
            for row in rows:
                detector = self.data["detectors"].get(row.get("channel_name"))
                if detector is not None:
                    for key in ("g_factor", "l1", "l2"):
                        if row.get(key) is not None:
                            detector[key] = row[key]
            self.changed()
            return len(rows)
        finally:
            if db is not self.db:
                store.close_owned_db(db)

    def open_tttr(
        self, path, raw=False, cancel_cb=None, header_timing=False, auto=False, shared=False
    ):
        """Open *path* with this setup's reading settings; an object of the caller's own, unless
        *shared*: then the reading every tool shares, for a caller that changes nothing in it."""
        from chisurf.plugins.core.formats.staging import open_tttr

        reading = self.data["tttr_reading"]
        routine = reading.get("file_type")
        routine = None if auto or not routine or routine.lower() == "auto" else routine
        kwargs = setup_lut_open_kwargs(self.data)
        if raw:
            kwargs["apply_lut"] = False
        timing = bool(reading.get("override_timing")) and not header_timing
        tttr = open_tttr(
            path, routine, cache=shared and not timing, cancel_cb=cancel_cb, **kwargs
        )
        if timing:
            header = tttr.get_header()
            if float(reading.get("macro_time_resolution", 0)) > 0:
                header.set_macro_time_resolution(float(reading["macro_time_resolution"]) * 1e-9)
            if float(reading.get("micro_time_resolution", 0)) > 0:
                header.set_micro_time_resolution(float(reading["micro_time_resolution"]) * 1e-12)
        return tttr

    def read_tttr(self, path, cancel_cb=None):
        if str(path).lower().endswith(".set"):
            from chisurf.plugins.core.formats.fluorescence.bhfiles import BeckerHicklSetReader

            resolution = BeckerHicklSetReader(str(path)).micro_time_resolution
            if resolution is None:
                raise ValueError("SET file has no microtime calibration.")
            self.data["tttr_reading"]["micro_time_resolution"] = float(resolution) * 1000
            return
        tttr = self.open_tttr(path, raw=True, cancel_cb=cancel_cb, header_timing=True, auto=True)
        if len(tttr) == 0:
            # The Qt page detects the container from the file whatever File Type is chosen, and refuses an empty one.
            raise ValueError("File is not a supported TTTR file format or contains no events.")
        header = tttr.get_header()
        self.data["tttr_reading"].update(
            macro_time_resolution=float(header.macro_time_resolution) * 1e9,
            micro_time_resolution=float(header.micro_time_resolution) * 1e12,
            override_timing=False,
        )
        from chisurf.plugins.core.formats.micro_time import (
            channels_per_period,
            clip_to_excitation_period,
        )
        from chisurf.plugins.core.formats.staging import apply_setup_lut

        period = channels_per_period(tttr)

        def decay(stream, channel):
            counts = np.asarray(stream.get_microtime_histogram(1, [int(channel)])[0], dtype=float)
            return clip_to_excitation_period(counts, period)

        self.raw_preview = {int(ch): decay(tttr, ch) for ch in tttr.get_used_routing_channels()}
        apply_setup_lut(tttr, **setup_lut_open_kwargs(self.data))
        self.preview = {int(ch): decay(tttr, ch) for ch in tttr.get_used_routing_channels()}
        self.preview_path = str(path)
        if not self.data.get("detectors"):
            self.propose_from_tttr(tttr)
        self.data["_raw_microtime_per_channel_decay"] = {
            "file_path": str(path),
            "channels": {str(ch): counts.tolist() for ch, counts in self.raw_preview.items()},
        }
        self.data["_microtime_per_channel_decay"] = {
            "file_path": str(path),
            "channels": {str(ch): counts.tolist() for ch, counts in self.preview.items()},
        }
        self.changed()

    def propose_from_tttr(self, tttr):
        """Fill an empty definition from a measurement: one detector per used routing channel (two
        channels: G|G and R|G, and R|R gated on the delayed window under PIE) and the excitation windows / detector gates the shared pre-flight finds.

        A proposal, never a silent overwrite: it only runs on a definition without detectors, and
        every field stays editable. Returns the proposed detector names.
        """
        from chisurf.core.fluorescence import detector_names as dn
        from chisurf.core.fluorescence.excitation import apply_check, check_setup, detect_windows

        channels = sorted(int(c) for c in tttr.get_used_routing_channels())
        names = [dn.DONOR, dn.ACCEPTOR] if len(channels) == 2 else [f"ch{c}" for c in channels]
        draft = {
            "detectors": {
                n: {"chs": [c], "micro_time_ranges": [], "g_factor": 1.0, "l1": 0.0, "l2": 0.0}
                for n, c in zip(names, channels)
            },
            "windows": {},
            "tttr_reading": dict(self.data.get("tttr_reading") or {}),
        }
        try:
            detection = detect_windows(tttr, setup=draft)
            draft = apply_check(draft, check_setup(draft, tttr, detection=detection))
        except Exception:  # noqa: BLE001 - detectors alone are still a useful start
            pass
        windows = draft.get("windows") or {}
        if len(names) == 2 and {"prompt", "delayed"} <= set(windows):
            # Two-colour PIE, laid out as the lab's PIE setups are: donor and acceptor gated on the
            # prompt (donor-excited) window, and the acceptor channels again, gated on the delayed
            # window, as the directly excited R|R detector. An ungated acceptor mixes
            # FRET-sensitised and directly excited photons, and every per-detector analysis of it
            # (lifetimes, BVA) is then meaningless.
            prompt, delayed = list(windows["prompt"]), list(windows["delayed"])
            donor, acceptor = draft["detectors"][dn.DONOR], draft["detectors"][dn.ACCEPTOR]
            donor["micro_time_ranges"] = [prompt]
            acceptor["micro_time_ranges"] = [prompt]
            draft["detectors"][dn.ACCEPTOR_DIRECT] = {
                **acceptor, "chs": list(acceptor["chs"]), "micro_time_ranges": [delayed]
            }
        self.data["detectors"] = draft["detectors"]
        for key in ("windows", "alex_windows", "alex_period_s"):
            if draft.get(key):
                self.data[key] = draft[key]
        reading = self.data["tttr_reading"]
        if draft["tttr_reading"].get("micro_time_resolution"):
            reading["micro_time_resolution"] = draft["tttr_reading"]["micro_time_resolution"]
        return list(self.data["detectors"])

    def assign_lut(self, channel, path):
        from chisurf.plugins.tttr.tttr_lut_tools.api.io import load_lut_file

        values = load_lut_file(str(path))
        self.data.setdefault("channel_luts", {})[str(int(channel))] = values.tolist()
        self.data.setdefault("channel_dnl", {}).pop(str(int(channel)), None)
        self.data.setdefault("channel_lut_sources", {})[str(int(channel))] = str(path)
        self.data["apply_lut"] = (
            True  # a LUT that is stored but never applied would be silently useless (the Qt page's rule)
        )
        self.changed()

    def assign_settings(self, path):
        """Take every channel's LUT, linearization table and shift from a LUT-tools settings file.

        A two-stage correction (a LUT from a reference dye) carries both: the LUT re-bins the
        photons, the table (``channel_dnl``) multiplies the decay model. Channels the file has
        no table for lose an old one, so a LUT never meets a table made for another LUT.
        """
        from chisurf.plugins.tttr.tttr_lut_tools.api.settings import load_settings

        data = load_settings(str(path))
        if not data["channel_luts"]:
            raise ValueError("The settings file has no channel LUTs.")
        luts = self.data.setdefault("channel_luts", {})
        dnl = self.data.setdefault("channel_dnl", {})
        for ch, values in data["channel_luts"].items():
            luts[str(int(ch))] = np.asarray(values, dtype=float).tolist()
            self.data.setdefault("channel_lut_sources", {})[str(int(ch))] = str(path)
            table = data.get("channel_dnl", {}).get(ch)
            if table is not None:
                dnl[str(int(ch))] = np.asarray(table, dtype=float).tolist()
            else:
                dnl.pop(str(int(ch)), None)
        for ch, value in data["channel_shifts"].items():
            self.data.setdefault("channel_shifts", {})[str(int(ch))] = int(value)
        self.data["apply_lut"] = True
        self.changed()
        return sorted(data["channel_luts"])

    def compute_lut(self, channel, linear_start=None, linear_stop=None):
        from chisurf.plugins.tttr.tttr_lut_tools.api.compute import compute_lut_from_counts

        counts = self.raw_preview.get(int(channel), self.preview.get(int(channel)))
        if counts is None:
            raise ValueError("Read a uniform-illumination calibration measurement first.")
        table = compute_lut_from_counts(counts, linear_start, linear_stop)
        self.data["channel_luts"][str(int(channel))] = table["NTAC_fract"].tolist()
        self.data.setdefault("channel_dnl", {}).pop(str(int(channel)), None)
        self.data["apply_lut"] = True
        self.changed()
        return table

    def calculate_g(self, name, path=None, bounds=None):
        from chisurf.plugins.vv_vh_g_factor.core.calculations import calculate_g_factor_core

        detector = self.data["detectors"][name]
        channels = detector["chs"]
        if len(channels) < 2:
            raise ValueError("G-factor calculation needs VV and VH channels.")
        if path is not None:
            self.read_tttr(path)
        if not self.preview:
            raise ValueError("Read a calibration measurement first.")
        parallel = sum(
            (self.preview[ch] for ch in channels[::2] if ch in self.preview),
            start=np.zeros_like(next(iter(self.preview.values()))),
        )
        perpendicular = sum(
            (self.preview[ch] for ch in channels[1::2] if ch in self.preview),
            start=np.zeros_like(parallel),
        )
        region = bounds or detector.get("g_factor_channels") or [0, len(parallel) - 1]
        binning = max(1, int(self.data["tttr_reading"].get("micro_time_binning", 1)))
        if binning > 1:
            indices = np.arange(0, len(parallel), binning)
            parallel = np.add.reduceat(parallel, indices)
            perpendicular = np.add.reduceat(perpendicular, indices)
            region = [float(value) / binning for value in region]
        result = calculate_g_factor_core(parallel, perpendicular, region)
        value = result.get("g_factor")
        if value is None or not np.isfinite(value) or value <= 0:
            raise ValueError("No positive finite G factor could be estimated in this range.")
        detector["g_factor"] = float(value)
        detector.pop("g_factor_decay_uuid", None)
        detector.pop("g_factor_calibration_id", None)
        self._last_g[name] = {
            "parallel": parallel,
            "perpendicular": perpendicular,
            "bounds": region,
            "result": result,
            "source": self.preview_path,
        }
        self.changed()
        return result

    def archive_reference_g(
        self,
        name,
        reference,
        *,
        client=None,
        micro_time_resolution=None,
        binning=1,
        source_measurement="",
        save_named=False,
    ):
        """Archive a completed native reference result before updating one detector.

        The reference uses binned histogram coordinates; the working detector keeps raw
        TAC-channel bounds. Unavailable automatic mixing retains the detector's prior values.
        """
        from chisurf.plugins.vv_vh_g_factor.gui.client import VvVhGFactorClient

        detector = self.data["detectors"][name]
        value = reference.g_factor
        if value is None or not np.isfinite(value) or value <= 0:
            raise ValueError("A positive finite reference G-factor is required.")
        parameters = reference.detector_parameters(
            prior_l1=float(detector.get("l1") or 0.0),
            prior_l2=float(detector.get("l2") or 0.0),
            micro_time_resolution=micro_time_resolution,
        )
        parameters["source_measurement"] = str(source_measurement or reference.fast_file)
        bounds = sorted(int(float(bound) * max(1, int(binning))) for bound in reference.region)
        client = client or VvVhGFactorClient()
        archived = client.archive_g_factor(
            file_path=reference.fast_file,
            parameters=parameters,
            active_user=store.resolve_active_user_id(),
        )
        if (
            not isinstance(archived, dict)
            or not archived.get("ok", True)
            or not archived.get("reference_decay_id")
            or not archived.get("calibration_id")
        ):
            error = archived.get("error") if isinstance(archived, dict) else None
            raise OSError(error or "Reference calibration archival returned no identifiers.")
        previous = copy.deepcopy(detector)
        updated = copy.deepcopy(detector)
        updated.update(
            g_factor=float(value),
            l1=parameters["l1"],
            l2=parameters["l2"],
            g_factor_channels=bounds,
            g_factor_decay_uuid=archived["reference_decay_id"],
            g_factor_calibration_id=archived["calibration_id"],
        )
        self.data["detectors"][name] = updated
        try:
            if save_named:
                self.save_setup(self.current_name, public=bool(self.data.get("_is_public", False)))
            else:
                self.changed()
        except Exception:
            self.data["detectors"][name] = previous
            raise
        return archived

    def archive_g(self, name):
        import tempfile

        from chisurf.plugins.vv_vh_g_factor.backend.services import archive_g_factor_handler

        calculation = self._last_g.get(name)
        if calculation is None:
            raise ValueError("Calculate the G factor from a reference decay first.")
        detector = self.data["detectors"][name]
        parameters = dict(calculation["result"])
        parameters.update(
            region_min=calculation["bounds"][0],
            region_max=calculation["bounds"][1],
            decay_shift=0.0,
            flip=False,
            use_bg=False,
            l1=detector.get("l1", 0.0),
            l2=detector.get("l2", 0.0),
            micro_time_resolution=self.get_settings()["tttr_reading"][
                "effective_micro_time_resolution"
            ],
            source_measurement=calculation["source"],
        )
        with tempfile.TemporaryDirectory(prefix="chisurf-g-calibration-") as directory:
            path = Path(directory) / "reference_vv_vh.txt"
            np.savetxt(
                path, np.concatenate([calculation["parallel"], calculation["perpendicular"]])
            )
            result = archive_g_factor_handler(
                str(path), parameters, active_user=store.resolve_active_user_id()
            )
        if not result.get("ok"):
            raise OSError(result.get("error") or "G-factor calibration could not be archived.")
        detector["g_factor_decay_uuid"] = result.get("reference_decay_id")
        detector["g_factor_calibration_id"] = result.get("calibration_id")
        self.changed()
        return result
