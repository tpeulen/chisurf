# Spectra Downloader

Get spectra of dyes, filters, detectors and light sources from public collections, look at them, and add them to the database of ChiSurf, where the computation of the Förster radius and the [Light Path Simulator](chisurf:tool/lightpath_simulator) use them.

## Steps

1. [Download](chisurf:tool/spectra_downloader#Download): choose a source and press **Run selected script**. The spectra go to a store of their own first.
2. [Browse](chisurf:tool/spectra_downloader#Browse): look at the spectrum and the properties of a component.
3. [Add to MMFDB](chisurf:tool/spectra_downloader#Add%20to%20MMFDB): sign in and add all of them, or press **Push selected** under **Browse** for some.

This tool computes nothing. R₀ from a donor–acceptor pair is computed by the
**calc R0** button of the TCSPC FRET models, from the spectra in the MMFDB.

## Panels

| Panel | What it does |
|---|---|
| **Overview** | number of components, by category and by source |
| **Browse** | filter by name, source, category; properties and spectra of one component; **Push selected** / **Push all** |
| **Download** | get the data of one source and follow the log |
| **Add to MMFDB** | choose the database or server, sign in, add the spectra |

## Sources, and what their data may be used for

| Source | Content | Terms |
|---|---|---|
| FPbase | fluorescent proteins, some dyes, detectors | data free of copyright; attribute the original authors |
| Chroma | filters, dichroics, dye excitation/emission | no data licence published; vendor data |
| Thorlabs | filters, one APD (via the `thor2` R package) | the package is GPL-2; no data licence from the vendor |
| PhotochemCAD | 331 compounds with ε and quantum yield | © Lindsey, Taniguchi, Du; no licence declared |
| ATTO-TEC | ATTO dyes, recovered from the Internet Archive | vendor data |

Only FPbase states an open data policy. Use the others for your own analysis and do not pass the collection on.

## Problems

- Spectra are **peak-normalised**. R₀ needs the acceptor's ε_max and the
  donor's quantum yield as well; the calculator fills them from the database
  when the component carries them (ATTO, PhotochemCAD, FPbase) and leaves the
  previous value otherwise (Chroma).
- Chroma dyes (Alexa Fluor, Cy3, Cy5, …) carry excitation spectra only. The
  calculator offers them as acceptors and takes the excitation spectrum for the
  shape of the absorption; the line under the lists says which one is used.
- Everything downloaded is marked `unverified` until somebody approves it in [MMFDB Admin](chisurf:tool/mmfdb_admin).

## Learn more

- Introduction: [Introduction to structure and modelling](docs/getting_started/intro_structure.md)
- Theory: [Förster resonance energy transfer (FRET)](docs/concepts/fret.md)
- Theory: [Resonance energy transfer](docs/fundamentals/energy_transfer.md)
- Guide: [Spectra, overlap integrals and R₀](docs/guides/83_spectra_and_r0.md)
