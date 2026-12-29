---
type: Getting Started
title: The first hour
description: Install ChiSurf, fit an example correlation curve whose answer is known, run a first single-molecule burst analysis on a simulated measurement, and save the work; every step names the numbers you should see.
tags: [getting-started, introduction, installation, workflow, fitting, fcs, smfret, bursts]
anchor: intro-first-hour
---

(intro-first-hour)=
# The first hour

**Aim.** Install ChiSurf, fit one curve, analyse one single-molecule
measurement, and save both. You need no data of your own: both examples are
made by the program, and their true values are known.

**Time.** About 15 minutes for the installation and 10 minutes for each of the
three parts.

(first-hour-install)=
## 1. Install and start

Download the installer for your system from the
[release page](https://github.com/Fluorescence-Tools/chisurf/releases).

| System | File | Install |
|---|---|---|
| Windows | `ChiSurf-Windows-Setup-<version>.exe` | run the installer |
| macOS | `ChiSurf-<version>.dmg` | open it and drag `ChiSurf.app` into *Applications* |
| Linux | `ChiSurf-<version>-x86_64.AppImage` | make the file executable (`chmod +x`) and run it |

Start ChiSurf. A splash window shows the version and the stage of the start;
it closes when the main window has been drawn.

To look at ChiSurf without installing it, open it in the browser:
{doc}`browser_version` says what it can do there.

If the program does not start or an example fails, let the installation test
itself: one command in a terminal checks the packages, all examples, a saved
project and two fits with known answers in about a minute
({ref}`getting-started-self-test`).

```{admonition} Working from the source code
:class: note

Developers run ChiSurf from a checkout of the repository with
[pixi](https://pixi.sh): `pixi run chisurf` builds what is needed and starts the
program. Start it with this command or with `python -m chisurf`, never by
running the file `__main__.py` directly.
```

The main window has a column of docks on the left, the **Workspace** in the
middle, and **Log** and **Console** at the bottom. The Workspace opens on the
**Start** page. It names the next step in one line and has the buttons for the
first ones: **Add data…**, **Load example** and **Open Project…**. You will use
three docks: **Read data**, **Datasets** and **Analysis**. {doc}`index`
describes the window in full.

```{figure} figures/start_page.png
:name: fig-first-hour-start-page
:width: 100%

The main window after the start. Left: the docks, with **Tools**, **Read data**
and **Datasets** above and **Analysis** below. Middle: the Workspace with the
**Start** page. Bottom: **Log** and **Console**.
```

(first-hour-example)=
## 2. Load the example curve

1. On the **Start** page press **Load example**. The same button is in the
   **Read data** dock.
2. ChiSurf writes a correlation curve to its settings folder and reads it. The
   curve appears in the **Datasets** dock as `fcs_demo`. In **Read data**,
   *Experiment* is now `FCS` and *File type* `Seidel Kristine`.

The curve is a simulated fluorescence correlation curve of one species that
diffuses freely through a 3D Gaussian focus. It was made with these values:

| Quantity | True value |
|---|---|
| mean number of molecules in the focus, $N$ | 2 |
| diffusion time, $\tau_D$ | 0.5 ms |
| ratio of axial to lateral focus size, $s = w_z/w_{xy}$ | 4 |
| offset, $b$ | 1 |
| noise (standard deviation of each point) | 0.004 |

What a correlation curve is, and why its amplitude counts molecules, is
explained in {ref}`intro-fcs`.

(first-hour-first-fit)=
## 3. The first fit

1. In **Datasets**, select `fcs_demo`. The *Model* box below the tables already
   shows `FCS (general: diffusion + bunching/anticorr)`.
2. Press **Add fit**. A fit window opens in the Workspace. Its first page,
   *Fit*, shows the data with the model curve; further pages are *Data table*
   and *Residuals*. The **Analysis** dock shows the parameters of the model.
   The model curve does not match the data yet: $\chi^2_r$ is above 4000.
3. In **Analysis**, press **Fit**.

After the fit the model curve runs through the data and the residuals scatter
around zero without a pattern.

```{figure} figures/first_fit.png
:name: fig-first-hour-first-fit
:width: 100%

The example curve after **Fit**. In the fit window, from the top: the
autocorrelation of the residuals, the weighted residuals, and data and model
with $\chi^2_r$ in the corner. The **Analysis** dock on the left lists the
fitted parameters with their errors.
```

### Check your result

| Parameter | Fitted | True | |
|---|---|---|---|
| `N` | 2.00 | 2 | number of molecules |
| `D` | 30.2 µm²/s | 31.25 µm²/s | diffusion coefficient, from $\tau_D = w_{xy}^2/(4D)$ with the lateral focus size $w_{xy}$ = 250 nm (`w_r`, fixed) |
| `w_z` | 819 nm | 1000 nm | axial focus size |
| `b` | 1.001 | 1 | offset |
| $\chi^2_r$ | 0.87 | | expected: close to 1 |

Three things to take from this table:

- **$\chi^2_r \approx 1$ means the model describes the data within the noise.**
  It was above 4000 before the fit. A value far above 1 means the model or the
  stated noise is wrong; a value far below 1 means the noise is overestimated
  ({ref}`concept-fitting-objectives`).
- **`N` is found to 0.1 %, `w_z` only to 18 %.** Both fits are "good". The curve
  simply contains little information about the axial size of the focus. This is
  a property of FCS, not of the example, and it is why the focus is calibrated
  with a reference dye ({doc}`/manual/fcs_calibration`).
- **`D` is only as good as `w_r`.** The curve fixes the diffusion *time*
  $\tau_D = w_{xy}^2/(4D) = 0.517$ ms. The diffusion coefficient follows from the
  focus size `w_r`, which is fixed at 250 nm here and must come from a
  calibration for a real measurement.

To see how well a parameter is determined, change it by hand in the parameter
table, tick *Fixed* in its row and fit again: $\chi^2_r$ tells you how
much worse the fit becomes. The tools that do this systematically are described
in {ref}`concept-parameter-uncertainty`.

The same steps fit every other curve. A fluorescence decay needs one more
input, the instrument response function:
{doc}`/guides/10_lifetime_anisotropy_fitting`.

(first-hour-first-bursts)=
## 4. The first burst analysis

In a single-molecule measurement the sample is so dilute that molecules cross
the focus one at a time. Each crossing gives a short burst of photons
({ref}`intro-bursts`). The tool *FRET check* finds the bursts and judges the
quality of the measurement.

1. Open *Spectroscopy → Single-Molecule → FRET check*.
2. Under **Measurement → Try it without a file**, choose the *Example* `PIE 2c`
   and press **Simulate**. ChiSurf simulates 5 s of a two-colour measurement
   with pulsed interleaved excitation (PIE) and analyses it.
3. Read the panel **Quality**, then open the page **E / S**.

### Check your result

The simulation uses fixed random numbers, so every computer shows the same:

| Quantity | Value |
|---|---|
| photons | 65 671 in 5.0 s |
| detected experiment | two colours, PIE |
| bursts | 170 |
| overall grade | `WARN`: 170 bursts are few (a measurement should have more than 500) |
| donor-only / acceptor-only bursts | 22 % / 12 % |
| population 1 | proximity ratio $\approx$ 0.28, stoichiometry $S \approx$ 0.56 |
| population 2 | proximity ratio $\approx$ 0.73, stoichiometry $S \approx$ 0.54 |

In the plot of $E$ against $S$ you see four groups: donor-only molecules at
$S \approx 1$, acceptor-only molecules at $S \approx 0$, and two groups near
$S \approx 0.55$ that carry both dyes. The two groups with both dyes are the two
FRET states of the simulated sample. The values are *uncorrected*: the proximity
ratio becomes a FRET efficiency only after the corrections described in
{ref}`concept-accurate-fret`.

For a real measurement, drop the photon file on the ChiSurf window and click its
row in the **Input** section of the tool instead of pressing **Simulate**. The full analysis, with selections, lifetimes and export, is the
subject of {doc}`/guides/27_alex_smfret_workflow`; the checks of this tool are
explained in {doc}`/guides/112_fret_check`.

(first-hour-saving)=
## 5. Save

| What | How | What is written |
|---|---|---|
| The whole session (data, fits, parameters, links) | **File → Save Project** (`Ctrl+S`) | one project file `.cs.pto` |
| One fit | **File → Fits → Save Current Fit…** (`Ctrl+Alt+S`), then choose a folder | the curves as `.csv`, the results as `_info.txt`, a report as `.docx`, and the fit as `.fit.cs.pto` |
| The burst analysis of *FRET check* | **Report (.pdf)**, **Bursts (.csv)**, **QC report (.json)** in its **Measurement** panel | files named after the measurement, in your download folder |

Reopen the project with **File → Open Project…** and confirm that the dataset,
the fit window and the fitted parameters are back. The project format is still
being tested: keep your raw data and the exported results as well
({doc}`/guides/saving_projects`,
{doc}`/manual/saving__exporting_the_results`).

## Where to go next

- Find the path for your own data: {ref}`intro-choosing-a-path`.
- Read the introduction of your method: {ref}`decays <intro-decays>`,
  {ref}`FCS <intro-fcs>`, {ref}`single-molecule bursts <intro-bursts>`,
  {ref}`PDA <intro-pda>`, {ref}`imaging <intro-imaging>`,
  {ref}`structure and modelling <intro-structure>`,
  {ref}`simulation <intro-simulation>`.
- Open the help inside the program: **❓ Help** in the corner of the ribbon.
  Every tool has its own **Help** and **Guide** buttons.
