"""Spectra Downloader Plugin.

Downloads optical-component spectra (fluorophores, filters, dichroics,
detectors, light sources) from external sources (FPbase, ATTO-TEC, Chroma,
Thorlabs, PhotochemCAD, 3DOptix, Omega, …).

Three-stage pipeline — every ``download/*`` scraper MUST follow it and align:

1. **Download & sort.** Fetch from the source and classify each item into a
   canonical *kind* (e.g. ``bandpass``, ``dichroic``, ``apd``,
   ``fluorescent_protein``) from the shared taxonomy
   ``mmfdb_adapter.COMPONENT_KINDS``.
2. **Save to spectra.db.** Persist through the single canonical entry point
   ``FluorophoreDatabase.register_component(...)`` into the staging reference
   database (``spectra.db``). This guarantees a consistent ``category``,
   provenance (``source``/``source_ref``/``retrieved_at``), the granular
   ``component_kind`` and a uniform spectrum-type vocabulary. The staging DB is
   **not** the live MMFDB.
3. **Integrate into MMFDB.** ``MFDatabase.import_reference_set`` pulls the staging
   DB into the live, dictionary-driven MMFDB (carrying category + provenance
   through) and runs de-duplication (``consolidate_probes``: simple exact-name
   merge within a category, metadata merged, proteins never fuzzy-merged).

Scrapers must never call ``add_probe``/``add_spectrum`` directly — always go
through ``register_component`` so all sources populate the DB identically.

**Status:** experimental — downloaded data is unverified until approved.
"""

from __future__ import annotations

from chisurf.plugins.spectra_downloader.mmfdb_adapter import (
    FluorophoreDatabase,
    default_database_path,
)

name = "Tools:Calculators:Spectra Downloader"
cli_entrypoint = "spectra-download=chisurf.plugins.spectra_downloader.cli:cli"


def get_db() -> FluorophoreDatabase:
    # The reference spectra database + adapter live with the _dev tooling (the
    # same source the download/* scripts write to); mmfdb-admin's
    # `csc fluorophore import-reference-set` pulls it into the live MMFDB.
    return FluorophoreDatabase(default_database_path())


if __name__ == "plugin":
    from emtk.native import NativeHost

    from .gui.app import create_app

    window = NativeHost(create_app(), title="Spectra", size=(1180, 760))
    window.run()
