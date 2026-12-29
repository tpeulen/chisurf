"""The staging database of the Spectra Downloader, stored with the MMFDB schema."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import numpy as np
from mmfdb.repository import MFDatabase
from mmfdb.schema._sqlutil import _utc_now


def default_database_path() -> Path:
    """``spectra.db`` in the user's settings folder: the program's own folder may be read-only."""
    from chisurf.core.user_folder import user_folder

    return user_folder() / "spectra.db"


# ---------------------------------------------------------------------------
# Canonical optical-component taxonomy — the SINGLE source of truth shared by
# every scraper. Each granular ``kind`` maps to:
#   (canonical category, default spectrum_type, human label)
# The canonical ``category`` drives the mmfdb-admin "Spectra" radio tabs; the
# granular ``kind`` is preserved as a ``component_kind`` optical property so the
# finer classification (e.g. "bandpass" vs "longpass") is never lost.
#
# Scrapers MUST register components through ``register_component`` with one of
# these kinds, guaranteeing that filters, dichroics, detectors and light sources
# land in their own category rather than all collapsing into "other"/fluorophore.
# ---------------------------------------------------------------------------
COMPONENT_KINDS: dict[str, tuple[str, str, str]] = {
    # --- fluorophores -------------------------------------------------------
    "fluorescent_protein": ("protein", "absorption", "Fluorescent Protein"),
    "organic_dye": ("organic_dye", "absorption", "Organic Dye"),
    "quantum_dot": ("quantum_dot", "absorption", "Quantum Dot"),
    "nanoparticle": ("nanoparticle", "absorption", "Nanoparticle"),
    "fluorochrome": ("organic_dye", "excitation", "Fluorochrome"),
    # --- filters ------------------------------------------------------------
    "filter": ("filter", "transmission", "Filter"),
    "bandpass": ("filter", "transmission", "Bandpass Filter"),
    "longpass": ("filter", "transmission", "Longpass Filter"),
    "shortpass": ("filter", "transmission", "Shortpass Filter"),
    "notch": ("filter", "transmission", "Notch Filter"),
    "nd": ("filter", "transmission", "Neutral-Density Filter"),
    "laserline": ("filter", "transmission", "Laser-Line Filter"),
    "excitation_filter": ("filter", "transmission", "Excitation Filter"),
    "emission_filter": ("filter", "transmission", "Emission Filter"),
    "colorglass": ("filter", "transmission", "Color-Glass Filter"),
    "astronomy": ("filter", "transmission", "Astronomy Filter"),
    "machine_vision": ("filter", "transmission", "Machine-Vision Filter"),
    "tristimulus": ("filter", "transmission", "Tristimulus Filter"),
    # --- dichroics / beamsplitters / mirrors --------------------------------
    "dichroic": ("dichroic", "transmission", "Dichroic Beamsplitter"),
    "beamsplitter": ("dichroic", "transmission", "Beamsplitter"),
    "mirror": ("dichroic", "reflectance", "Mirror"),
    "hot_cold_mirror": ("dichroic", "reflectance", "Hot/Cold Mirror"),
    # --- detectors ----------------------------------------------------------
    "detector": ("detector", "responsivity", "Detector"),
    "apd": ("detector", "responsivity", "APD Detector"),
    "pmt": ("detector", "quantum_efficiency", "PMT Detector"),
    "camera": ("detector", "quantum_efficiency", "Camera Sensor"),
    # --- light sources ------------------------------------------------------
    "light_source": ("light_source", "emission", "Light Source"),
    "laser": ("light_source", "emission", "Laser"),
    "led": ("light_source", "emission", "LED"),
    "lamp": ("light_source", "emission", "Lamp"),
    # --- misc ---------------------------------------------------------------
    "polarizer": ("other", "transmission", "Polarizer"),
    "other": ("other", "transmission", "Optical Component"),
}


def resolve_component_kind(kind: str | None) -> tuple[str, str, str]:
    """Return ``(category, default_spectrum_type, label)`` for a component kind.

    Falls back to the ``other`` entry for unknown kinds so a scraper can never
    crash the import on an unexpected type — it just lands in the "other" tab.
    """
    return COMPONENT_KINDS.get((kind or "other").lower(), COMPONENT_KINDS["other"])


class FluorophoreDatabase(MFDatabase):
    """The staging database: every scraper registers its components here in one way."""

    _CATEGORY_ALIASES = {
        "organic dyes": "organic_dye",
        "organic_dyes": "organic_dye",
        "organic dye": "organic_dye",
        "organic_dye": "organic_dye",
        "fluorescent proteins": "protein",
        "fluorescent_proteins": "protein",
        "protein": "protein",
        "proteins": "protein",
        "nanoparticle": "nanoparticle",
        "nanoparticles": "nanoparticle",
        "quantum dot": "quantum_dot",
        "quantum dots": "quantum_dot",
        "quantum_dot": "quantum_dot",
        "filters": "filter",
        "filter": "filter",
        "detectors": "detector",
        "detector": "detector",
        "dichroics": "dichroic",
        "dichroic": "dichroic",
        "lenses": "other",
        "lens": "other",
        "light sources": "light_source",
        "lightsources": "light_source",
        "lightsource": "light_source",
        "other": "other",
    }

    def __init__(
        self,
        db_path: str | os.PathLike[str] | None = None,
        readonly: bool = False,
        **kwargs: Any,
    ) -> None:
        """Open a fluorophore database stored with the MMFDB schema.

        Parameters
        ----------
        db_path : str or os.PathLike, optional
            SQLite database path. Defaults to :func:`default_database_path`.
        readonly : bool, default=False
            Open the database in read-only mode when supported by MMFDB.
        **kwargs
            Additional keyword arguments forwarded to :class:`MFDatabase`.

        """
        super().__init__(db_path or default_database_path(), readonly=readonly, **kwargs)

    def __enter__(self) -> FluorophoreDatabase:
        """Open the database for a ``with db`` block; leaving the block does not close it."""
        if self._conn is None:
            self.connect()
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        """Commit the block, or roll it back after an exception; the database stays open."""
        if self._conn is None:
            return
        if exc_type is None:
            self.conn.commit()
        else:
            self.conn.rollback()

    def add_probe(
        self,
        chromophore_name: str,
        type_id: int | None = None,
        *,
        description: str = "",
        category: str = "other",
        probe_origin: str = "extrinsic",
        probe_link_type: str = "covalent",
        fluorophore_type: str = "unspecified",
        reactive_probe_flag: str = "no",
        is_curated: bool = False,
        quality_flag: bool = True,
        source: str | None = None,
        source_ref: str | None = None,
        retrieved_at: str | None = None,
    ) -> int:
        """Add a probe, or update the one with this name and type; returns its id.

        ``source``, ``source_ref`` and ``retrieved_at`` say where the probe came
        from; a stored value stays when a later call leaves them out.
        """
        if not chromophore_name:
            raise ValueError("Probe name is required")
        category = self._normalize_enum("category", category)
        probe_origin = self._normalize_enum("probe_origin", probe_origin)
        probe_link_type = self._normalize_enum("probe_link_type", probe_link_type)
        fluorophore_type = self._normalize_enum("fluorophore_type", fluorophore_type)
        reactive_probe_flag = self._normalize_enum("reactive_probe_flag", reactive_probe_flag)

        row = self.conn.execute(
            """SELECT probe_id FROM probes
               WHERE chromophore_name = ?
                 AND COALESCE(type_id, -1) = COALESCE(?, -1)
                 AND deleted_at IS NULL""",
            (str(chromophore_name), type_id),
        ).fetchone()
        now = _utc_now()
        with self.conn:
            if row is not None:
                # COALESCE keeps an existing provenance value when this call does
                # not provide one (re-runs that only refresh spectra/properties).
                self.conn.execute(
                    """UPDATE probes
                       SET description = ?, category = ?, probe_origin = ?,
                           probe_link_type = ?, fluorophore_type = ?,
                           reactive_probe_flag = ?, is_curated = ?,
                           quality_flag = ?,
                           source = COALESCE(?, source),
                           source_ref = COALESCE(?, source_ref),
                           retrieved_at = COALESCE(?, retrieved_at),
                           updated_at = ?
                       WHERE probe_id = ?""",
                    (
                        description or "",
                        category,
                        probe_origin,
                        probe_link_type,
                        fluorophore_type,
                        reactive_probe_flag,
                        int(bool(is_curated)),
                        int(bool(quality_flag)),
                        source,
                        source_ref,
                        retrieved_at,
                        now,
                        row["probe_id"],
                    ),
                )
                return int(row["probe_id"])

            cursor = self.conn.execute(
                """INSERT INTO probes
                   (chromophore_name, type_id, description, category,
                    probe_origin, probe_link_type, fluorophore_type,
                    reactive_probe_flag, is_curated, quality_flag,
                    source, source_ref, retrieved_at, created_at,
                    updated_at, deleted_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    str(chromophore_name),
                    type_id,
                    description or "",
                    category,
                    probe_origin,
                    probe_link_type,
                    fluorophore_type,
                    reactive_probe_flag,
                    int(bool(is_curated)),
                    int(bool(quality_flag)),
                    source,
                    source_ref,
                    retrieved_at,
                    now,
                    now,
                    None,
                ),
            )
            return int(cursor.lastrowid)

    def register_component(
        self,
        *,
        name: str,
        source: str,
        kind: str = "other",
        source_ref: str | None = None,
        type_name: str | None = None,
        type_display: str | None = None,
        description: str = "",
        properties: dict[str, Any] | None = None,
        spectra: Any = None,
        retrieved_at: str | None = None,
        cas: str | None = None,
    ) -> int:
        """Register one optical component the same way for every scraper.

        This is the canonical ingestion entry point. It guarantees that a
        fluorophore, filter, dichroic, detector or light source is stored with a
        consistent **category** (from the shared :data:`COMPONENT_KINDS`
        taxonomy), **provenance** (``source``/``source_ref``/``retrieved_at``),
        the granular **component_kind**, canonical optical **properties**, and
        spectra recorded under a uniform spectrum-type vocabulary.

        Parameters
        ----------
        name
            Component name / model / part number (``chromophore_name``).
        source
            Provenance source slug, e.g. ``"fpbase"``, ``"chroma"``,
            ``"thorlabs"``, ``"3doptix"``, ``"atto"``, ``"photochemcad"``.
        kind
            Granular component kind — a key of :data:`COMPONENT_KINDS`
            (e.g. ``"bandpass"``, ``"dichroic"``, ``"apd"``,
            ``"fluorescent_protein"``). Resolves to the canonical category.
        source_ref
            Stable per-record reference (slug, accession, URL, part number).
        type_name, type_display
            Probe-type identifiers; default to ``"{source}_{kind}"`` and a
            human label derived from ``source`` + the kind's label.
        description
            Free-text description.
        properties
            Mapping of optical-property name → value. Names are canonicalized
            (so ``"Cut-On Wavelength (nm)"`` and ``"cut_on"`` collapse to the
            same key). ``None``/empty values are skipped.
        spectra
            Either a mapping ``{spectrum_type: (wavelengths, intensities)}`` or a
            single ``(wavelengths, intensities)`` tuple stored under the kind's
            default spectrum type. ``None`` entries are skipped.
        retrieved_at
            Acquisition timestamp; defaults to now.

        Returns
        -------
        int
            The probe id.
        """
        category, default_spectrum, label = resolve_component_kind(kind)
        type_name = type_name or f"{source}_{kind}"
        type_display = type_display or f"{source.replace('_', ' ').title()} {label}"
        retrieved_at = retrieved_at or _utc_now()

        type_id = self.add_probe_type(type_name, type_display)
        probe_id = self.add_probe(
            chromophore_name=name,
            type_id=type_id,
            description=description or "",
            category=category,
            source=source,
            source_ref=source_ref,
            retrieved_at=retrieved_at,
        )

        # Preserve the granular kind and a human-readable origin so neither the
        # fine classification nor the catalogue label is lost on the probe row.
        self.add_optical_property(probe_id, "component_kind", kind)
        self.add_optical_property(probe_id, "Origin", type_display)

        merged_props = dict(properties or {})
        if cas:
            merged_props.setdefault("cas", cas)
        for prop_name, prop_value in merged_props.items():
            if prop_value is None or str(prop_value).strip() == "":
                continue
            self.add_optical_property(probe_id, prop_name, prop_value)

        for spectrum_type, payload in self._iter_spectra(spectra, default_spectrum):
            wavelengths, intensities = payload
            self.add_spectrum(probe_id, spectrum_type, wavelengths, intensities)

        return probe_id

    @staticmethod
    def _iter_spectra(spectra: Any, default_spectrum: str):
        """Normalize the ``spectra`` argument into ``(spectrum_type, (x, y))`` pairs."""
        if spectra is None:
            return
        # Single (wavelengths, intensities) tuple → use the kind's default type.
        if isinstance(spectra, tuple) and len(spectra) == 2:
            x, y = spectra
            if x is not None and y is not None and len(x) and len(y):
                yield default_spectrum, (x, y)
            return
        if isinstance(spectra, dict):
            for stype, payload in spectra.items():
                if payload is None:
                    continue
                x, y = payload
                if x is None or y is None or not len(x) or not len(y):
                    continue
                yield (stype or default_spectrum), (x, y)
            return
        raise TypeError("spectra must be a {type: (x, y)} mapping or a single (x, y) tuple")

    def add_probe_type(
        self,
        name: str,
        description: str | None = None,
    ) -> int:
        """Add or return a probe type from the MMFDB probe-type table."""
        with self.conn:
            self.conn.execute(
                "INSERT OR IGNORE INTO probe_types (type_name, display_name) VALUES (?, ?)",
                (name, description or name),
            )
            if description:
                self.conn.execute(
                    "UPDATE probe_types SET display_name = ? WHERE type_name = ?",
                    (description, name),
                )
            row = self.conn.execute(
                "SELECT type_id FROM probe_types WHERE type_name = ?",
                (name,),
            ).fetchone()
        if row is None:
            raise RuntimeError(f"Failed to add probe type: {name}")
        return int(row["type_id"])

    def add_optical_property(
        self,
        probe_id: int,
        property_type: str,
        value: Any,
        unit: str | None = None,
        method: str | None = None,
        condition_json: str | None = None,
        details: str | None = None,
    ) -> None:
        """Store an optical property, under its canonical name."""
        property_name = self._canonical_property_name(property_type)
        extra = details or ""
        if method:
            extra = f"{extra} method={method}".strip()
        if condition_json:
            extra = f"{extra} condition={condition_json}".strip()
        with self.conn:
            now = _utc_now()
            self.conn.execute(
                """INSERT OR REPLACE INTO optical_properties
                   (probe_id, property_name, property_value, unit, details,
                    created_at, updated_at, deleted_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    probe_id,
                    property_name,
                    None if value is None else str(value),
                    unit,
                    extra or None,
                    now,
                    now,
                    None,
                ),
            )

    def add_spectrum(
        self,
        probe_id: int,
        spectrum_type: str,
        wavelengths: Any,
        intensity_values: Any,
        wavelength_unit: str = "nm",
        intensity_unit: str = "normalized",
        details: str | None = None,
    ) -> None:
        """Store a spectrum as NumPy ``float64`` blobs in MMFDB."""
        x = np.asarray(wavelengths, dtype=np.float64)
        y = np.asarray(intensity_values, dtype=np.float64)
        if x.shape != y.shape:
            raise ValueError("wavelengths and intensity_values must have the same shape")
        with self.conn:
            now = _utc_now()
            self.conn.execute(
                """INSERT OR REPLACE INTO spectra
                   (probe_id, spectrum_type, wavelengths, intensity_values,
                    wavelength_unit, intensity_unit, details, created_at,
                    updated_at, deleted_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    probe_id,
                    spectrum_type,
                    x.tobytes(),
                    y.tobytes(),
                    wavelength_unit,
                    intensity_unit,
                    details,
                    now,
                    now,
                    None,
                ),
            )

    def add_probe_image(
        self,
        probe_id: int,
        data: bytes,
        fmt: str | None = None,
        image_name: str | None = None,
    ) -> None:
        """Store a probe structure image in the MMFDB image table."""
        with self.conn:
            now = _utc_now()
            self.conn.execute(
                """INSERT INTO images
                   (probe_id, image_name, image_data, image_format,
                    created_at, updated_at, deleted_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (probe_id, image_name, data, fmt, now, now, None),
            )

    @classmethod
    def _normalize_enum(cls, field: str, value: Any) -> str:
        """The stored spelling of an enum value; one that is not allowed raises."""
        if value is None:
            return "other" if field == "category" else cls._VALID_ENUMS[field][0]
        text = str(value).strip()
        if field == "category":
            normalized = cls._CATEGORY_ALIASES.get(
                text.lower(),
                text.lower().replace("-", "_").replace(" ", "_"),
            )
        else:
            normalized = text.lower().replace("-", "_").replace(" ", "_")
        valid = cls._VALID_ENUMS[field]
        if normalized not in valid:
            raise ValueError(f"Invalid {field}: {value!r}")
        return normalized

    @classmethod
    def _canonical_property_name(cls, property_name: str) -> str:
        """Map common optical-property aliases to canonical keys."""
        key = str(property_name).strip()
        lower = key.lower()
        for canonical, aliases in cls._PROP_ALIASES.items():
            if lower in {alias.lower() for alias in aliases}:
                return canonical
        return key
