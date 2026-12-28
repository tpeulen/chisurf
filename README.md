[![DOI](https://zenodo.org/badge/149296509.svg)](https://zenodo.org/badge/latestdoi/149296509)
[![Pixi CI](https://github.com/Fluorescence-Tools/chisurf/actions/workflows/pixi-ci.yml/badge.svg?branch=development)](https://github.com/Fluorescence-Tools/chisurf/actions/workflows/pixi-ci.yml)
[![Release](https://github.com/Fluorescence-Tools/chisurf/actions/workflows/pixi-ci.yml/badge.svg)](https://github.com/Fluorescence-Tools/chisurf/releases)

# ChiSurf

ChiSurf analyses fluorescence measurements in which single photons are counted: decays, correlation
curves, single-molecule bursts and scanned images. It fits models with physical parameters
(lifetimes, rotation times, FRET efficiencies and distances, numbers of molecules, diffusion
coefficients, rate constants) and reports how well each parameter is determined. Several data sets
can be fitted together, with shared parameters.

[Start here](docs/getting_started/index.md) · [First hour](docs/getting_started/first_hour.md) ·
[Guides](docs/guides/index.md) · [Theory](docs/concepts/index.md) ·
[Architecture](docs/development/architecture.md) · [Changes](CHANGELOG.md)

<p align="center">
  <img src="docs/images/ChiSurf_Overview.png" alt="The main window of ChiSurf with a global fit" width="50%">
  <img src="docs/images/ChiSurf_ParameterGraph.png" alt="Parameters linked across several fits, drawn as a graph" width="40%">
</p>

## Citation

If you use ChiSurf in your research, please cite:

> Peulen, T.-O. (2025). Exploring Time-Resolved Fluorescence Data: A Software Solution for Model
> Generation and Analysis. *Spectroscopy Journal*, 3(2), 16.
> <https://doi.org/10.3390/spectroscj3020016>

## What it does

- **Fluorescence decays (TCSPC).** Lifetimes, anisotropy, FRET with distance distributions, maximum
  entropy; the instrument response, scatter, background and pile-up are part of the model.
- **Correlation spectroscopy.** Correlation of photon streams, filtered and gated FCS, 2D-FLCS, a
  catalogue of model functions, and your own equations.
- **Single-molecule bursts.** From the photon file to accurate FRET efficiencies: burst search,
  background, E–S, lifetimes of single bursts, variance analysis, hidden Markov models and photon
  distribution analysis.
- **Images.** Confocal images from photon streams, lifetime and phasor maps, image correlation,
  number and brightness, tracking.
- **Structures.** Accessible volumes of dyes, docking and screening with FRET distances.
- **Simulation** of photon streams, decays and images with known truth, to test an analysis.
- **Global analysis.** One model for several measurements, uncertainties from error estimates,
  parameter scans and sampling.
- **Scripts.** The functions of the windows are available from Python, on the command line (`csc`)
  and from a server.

## Download

The installers are on [GitHub Releases](https://github.com/Fluorescence-Tools/chisurf/releases):

| Platform | File |
|----------|------|
| Windows  | `ChiSurf-Windows-Setup-<version>.exe` |
| macOS    | `ChiSurf-<version>.dmg` |
| Linux    | `ChiSurf-<version>-x86_64.AppImage` |

Earlier versions are at [peulen.xyz/downloads](https://www.peulen.xyz/downloads/).

- **Windows:** run the installer.
- **macOS:** open the disk image and drag `ChiSurf.app` into `Applications`.
- **Linux:** make the file executable and start it:

  ```bash
  chmod +x ChiSurf-*-x86_64.AppImage
  ./ChiSurf-*-x86_64.AppImage
  ```

ChiSurf comes without warranty of any kind; see [LICENSE](LICENSE).

## From source

ChiSurf is installed and developed with [pixi](https://pixi.sh/):

```bash
git clone https://github.com/Fluorescence-Tools/chisurf.git
cd chisurf
pixi run chisurf
```

`pixi run -e build build-installer` builds the installer of the system it runs on (Windows: with the
Inno Setup compiler `ISCC.exe` on the path).

### Docker (Linux)

1. **Build the Docker image**:
   ```bash
   docker build -t chisurf-linux -f Dockerfile.linux .
   ```

2. **Run import verification**:
   ```bash
   docker run --rm chisurf-linux
   ```

3. **Run unittests**:
   ```bash
   docker run --rm chisurf-linux pixi run test
   ```

## Local CI & Smoke Tests

- Follow [docs/development/ci-act.md](docs/development/ci-act.md) to reproduce the Pixi-based GitHub Actions Linux job locally with [`act`](https://github.com/nektos/act).
- Performance of the compute cores ChiSurf owns (Gaussian HMM, ensemble samplers) is
  tracked in [docs/development/benchmarks.md](docs/development/benchmarks.md); the scripts
  behind every table live in `test/benchmarks/` and are re-run whenever the component changes.

---

## Tutorials

These videos show an earlier version; the windows look different today.

### General Introduction  
[![General Introduction](https://img.youtube.com/vi/qa4UQnhO-8M/0.jpg)](https://www.youtube.com/watch?v=qa4UQnhO-8M)

### Fluorescence Decay Analysis  
[![Fluorescence Decay Analysis](https://img.youtube.com/vi/rtllur-jUag/0.jpg)](https://www.youtube.com/watch?v=rtllur-jUag)

### Fluorescence Correlation Spectroscopy (FCS)  
[![FCS](https://img.youtube.com/vi/k9NgYbyLyXk/0.jpg)](https://www.youtube.com/watch?v=k9NgYbyLyXk)

---

## Support

Please submit feature requests, questions, and bugs as GitHub issues. General questions are addressed and discussed in the Discord [group](https://discord.gg/mFEDHURSnJ).

---

## License

ChiSurf is distributed under two licences:

- **Source code** — MIT (`LICENSE`).
- **Documentation** — everything under `docs/` is Creative Commons
  Attribution-ShareAlike 4.0 International (`docs/LICENSE`).

`SPDX-License-Identifier: MIT`

The documentation is installed into the package and read by the built-in help
browser, so an install carries both licences. Reuse the pages freely, including
commercially, provided you credit ChiSurf, note any changes, and release
adaptations under CC BY-SA 4.0. See `docs/licensing.md` for what may be brought
*into* the documentation from elsewhere.

## References

1. Peulen T, Opanasyuk O, Seidel C. Combining Graphical and Analytical Methods with Molecular Simulations To Analyze Time-Resolved FRET Measurements of Labeled Macromolecules Accurately. *J Phys Chem B*. 2017;121(35):8211-8241.

2. Wahl M, Gregor I, Patting M, Enderlein J. Fast calculation of fluorescence correlation data with asynchronous time-correlated single-photon counting. *Opt Express*. 2003;11(26):3583-3591.

3. Sindbert S, Kalinin S, Nguyen H, et al. Accurate distance determination of nucleic acids via Förster resonance energy transfer: implications of dye linker length and rigidity. *J Am Chem Soc*. 2011;133(8):2463-2480.

4. Kalinin S, Peulen T, Sindbert S, et al. A toolkit and benchmark study for FRET-restrained high-precision structural modeling. *Nat Methods*. 2012;9(12):1218-1225.

5. Dimura M, Peulen T-O, Sanabria H, Rodnin D, Hemmen K, Hanke CA, Seidel CAM, Gohlke H. Automated and optimally FRET-assisted structural modeling. *Nat Commun*. 2020;11:5394. https://doi.org/10.1038/s41467-020-19023-1
