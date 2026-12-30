---
type: Index
title: Getting started
description: Where to begin with ChiSurf — what it is for, the path for your data, a first hour with the program, an introduction to each method, the glossary, and a description of the main window.
tags: [getting-started, index]
---

# Getting started

This part is written to be read from the beginning. It says what ChiSurf is
for, helps you find the path for your data, and takes you through a first fit
and a first burst analysis. Then it introduces each method in a few pages: the
question it answers, the principle, what you need to measure, the path through
the program, and the usual mistakes.

After that the documentation goes into depth in three steps. The
{doc}`fundamentals </fundamentals/index>` explain the photophysics and the
instrument. The {doc}`concepts </concepts/index>` give the theory of every
analysis. The {doc}`guides </guides/index>` and the
{doc}`manual </manual/index>` show the work in the program.

## Start here

```{toctree}
:maxdepth: 1

what_chisurf_is
choosing_a_path
first_hour
browser_version
```

## The methods in brief

```{toctree}
:maxdepth: 1

intro_decays
intro_fcs
intro_bursts
intro_pda
intro_imaging
intro_structure
intro_simulation
```

## Look things up

```{toctree}
:maxdepth: 1

glossary
settings
```

The symbols and units of the whole documentation are in one table:
{ref}`symbols-and-units`.

(getting-started-main-window)=
## The main window

The window opens with a tabbed column on the left — the **Tools** tree,
**Read data** and **Datasets** above, **Analysis** and **Plot settings** below —
so the rest of the width belongs to the **Workspace**, where *Start* and the fit
windows open; a tool opens as a tab beside the Workspace tab. **Log** and
**Console** share the bottom edge. See
[Multiple document interface](../manual/multiple_document_interface.md).

The **Start** page is what you see first. Its first line says what to do next,
from what the session holds: add data, add a fit, or press **Fit**. Below are
**Add data…**, **Load example** (a simulated correlation curve whose answer is
known) and **Open Project…**; the buttons **Curve Fitting**, **Burst Analysis**,
**FCS** and **Image Tools**, which lead to the docks and workflows of the four
kinds of analysis; and the projects opened last, which a double-click opens.

Data enters through one place: drop files anywhere on the window, or press **Add data…**
(Start page, **Read data** dock, *File* menu).
ChiSurf sorts each file by kind — photon streams, containers, curves, images, structures, setups —
and adds it to **Datasets**, the workspace every tool picks its input from. **Add as** on the
Read data page decides whether a large file is *linked* (the project records its path, size and
checksum and stays small; the default) or *embedded* in the project file; see
{doc}`../guides/114_project_data`. The **Show** filter above the Datasets table narrows it to one
kind of data. Several files dropped at once stay together as one group, named after their folder
(`sm_dna (11)`; **Ungroup** in its context menu splits it). Dropped on a tool — Burst Analysis'
Data Selection, say — the files also go straight to that tool once they are linked.

(file-dialog)=
### The file dialog

**Add data…**, **Open Project…** and every **Save…** open the same file dialog,
in the main window and in every tool.

- **Places**, at the left: your favourites, the usual folders, the folders used
  last, and the drives. ChiSurf adds the working folder. The star beside the
  path keeps the open folder as a favourite. Favourites and recent folders are
  kept in the file `file_places.json` in the ChiSurf settings folder.
- **Path**, at the top: one button for every folder of the path; a click on a
  button goes there. Ctrl+L lets you type a path instead. Beside it are back,
  forward and up, and a search field for the names in the open folder.
- **List**: the columns *Name*, *Size* and *Modified*; a click on a heading
  sorts by it. A double click opens a folder or takes a file. Shift- or
  Ctrl-click selects several files, Ctrl+A all files of the folder.
- **Keys**: the arrow keys, Page Up/Down, Home and End move in the list; typed
  letters jump to a name; Return opens; Backspace goes to the folder above; F5
  reads the folder again. On a Mac, Cmd stands for Ctrl.

A folder on a slow network drive is read in the background; the dialog shows
what has arrived so far and stays usable.

Docks are yours to rearrange: drag one out of the stack to another edge,
resize it, or close it. The arrangement is saved when ChiSurf exits and
restored on the next start.

To get back to the arrangement above, use **View → Reset layout**
(also on the ribbon's *Main* tab, under *Window*). It forgets the saved
layout as well as re-applying the default, so the reset survives the next start.

### The ribbon

The ribbon has the tabs *File*, *Main*, *Spectroscopy*,
*Structure* and *Tools*, each tool in the group its plugin manifest names and
with the manifest's icon. In a narrow window the rightmost groups fold into one
button each (▾) that lists their tools, and what still does not fit goes behind
**»**, so every tool stays one click away. In the ribbon's corner,
**Search…** lists the matching tools of every tab, ▴ folds the ribbon down to
its tabs (a tab click then shows its buttons until you pick one), and the pin
beside it keeps the ribbon as you left it, also at the next start. **Agent**
opens the AI agent, **❓ Help** the documentation, and 🌍 switches the language.
The menu bar and the **Tools** dock list the same tools under the same groups;
the dock is a tree with a filter. A ⚠ after a name marks a tool that is still
experimental.

### Colours tell the kind of task

Every panel of the window wears the colour of the kind of work it is
for, and the same colour marks that kind everywhere: the panel's tab (strong
while it is in front, muted behind, with a line of the full colour), the stripe
under its tab strip, its group caption and underline in the ribbon, the bar
beside its tool in the **Tools** tree, and — tinted — the headers, tabs and
buttons of the tool inside it. Only the empty **Workspace** and *Start* stay grey.

```{figure} ../images/native_window_task_colors.png
:alt: The main window with Lazy Lifetime Analysis, Hidden Markov model, Image Tools, Documentation and Batch Analysis open; Batch Analysis, a wizard, in front in orange.

Batch Analysis, a wizard (orange), in front; behind it a decay tool (red), Hidden Markov model
(olive), Image Tools (green) and Documentation (blue). On the left, **Tools** is gold, **Read data** blue,
**Datasets** sea green, **Analysis** teal (fitting) and **Plot settings** plum; **Log** and
**Console** are indigo.
```

| Colour | Kind of task | Where |
|---|---|---|
| blue | Documentation | *Main → Help* (Documentation, About) |
| orange | Wizards | *Tools → Wizards* (Anisotropy Wizard, Batch Analysis) |
| green | Imaging | *Spectroscopy → Imaging* (Image Tools) |
| red | Decay | *Spectroscopy → Decay* (IRF, MaxEnt, lifetime fits, G-factor) |
| violet | Correlation | *Spectroscopy → Correlation* (FCS, PCH, 2D-FLCS, fFCS filters, diffusion calculator) |
| magenta | Single-molecule | *Spectroscopy → Single-Molecule* (ALEX, bursts, traces) |
| olive | Kinetics | *Spectroscopy → Kinetics* (Hidden Markov model) |
| brown | Structure | *Structure* (ChiMOL, FRET docking, QuEst, HydroPro, trajectory tools) |
| teal | Fitting | Analysis, fit windows |
| gold | List of tools | the **Tools** dock |
| dark blue | Read data | the **Read data** dock |
| sea green | Datasets | the **Datasets** dock |
| plum | Plot settings | the **Plot settings** dock |
| steel blue | Tools | *Tools* (photon data, calculators, views, system) |
| warm grey | File and setup | *File* (Settings, File tools, projects) |
| indigo | Log and console | Log, Console |

Each colour has a dark- and a light-theme variant; text on every one of them
has a contrast of at least 4.5 : 1, and neighbouring colours differ in
lightness as well as hue, so they stay apart for most colour-vision
deficiencies — the label always names the panel, the colour is the second cue.
The key is declared once in `chisurf/emtk/task_colors.yaml`; a new tool filed
under an existing ribbon group takes that group's colour.

### Moving around a plot

Every plot — fit windows, plugin plots, image views — answers the mouse the
same way: drag to pan, turn the wheel to zoom about the pointer. While the view
is panned or zoomed, a small boxed **A** sits in the plot's lower-left corner;
click it and the view fits all the data again. It goes away
once the plot follows its data, and new data then refits the view on its own —
a zoomed plot keeps your zoom until you press **A**.

## Settings, theme and fonts

**Settings** (*File → Setup* in the **Tools** tree) holds every preference; its **Fonts**
destination sets the interface, editor and documentation fonts and the magnification of the
whole window, applied at once. See [Settings, theme and fonts](settings.md).

## Your first analysis

{ref}`intro-first-hour` takes you through a first fit and a first burst
analysis without your own data. For your own data, start from one of these
guides:

- {doc}`Fitting a fluorescence-lifetime decay </guides/10_lifetime_anisotropy_fitting>`
— load a TCSPC decay, choose a model, and fit it.
- {doc}`A complete µs-ALEX smFRET workflow </guides/27_alex_smfret_workflow>`
— from raw photons to FRET-efficiency populations.
- {doc}`Computing an FCS correlation curve </guides/09_diffusion_fcs>`
— correlate a photon stream and fit a diffusion model.
- {doc}`Confocal scan images </guides/24_scan_images>`
— open a scanned image and make maps of intensity and lifetime.
- {doc}`Accessible volumes </guides/23_accessible_volume>`
— where a dye can be on a structure, and the distances that follow.

Each guide links back to the matching {doc}`concept </concepts/index>` page that
explains the underlying theory.

## Finding help inside ChiSurf

All of this documentation ships with the application: **Help → Documentation**
(or **❓ Help** in the ribbon's corner) opens it in its own window, with the
same structure as this site — getting started, the concepts, the guides, the
fitting manual, the reference, and one entry per plugin.

Worth knowing about that window:

- **Search covers the full text of every page** (`Ctrl+F`). Results are
ranked, each with the passage that matched, and the tree narrows to them.
- **Cross-references are links.** A concept page's pointer to its guide, a
DOI in a *Further reading* list, a manual page's *See also* box — all of them
go somewhere; `Alt+Left` walks back, and every page carries previous /
next along the reading order.
- **Every plugin's** **❓ Help** **button opens its page here**, and its
**📖 Guide** button walks you through the tool's own controls.
- **The text scales** with `Ctrl++` / `Ctrl+-` (`Ctrl+0` resets),
or `Ctrl` and the scroll wheel. Headings, tables and formulas scale with
it, because the page is re-rendered rather than magnified.

Maintainers can tick *Authoring tools* in that window to edit a page in
place, list the developer documentation, and record reviews. Two levels are
tracked: **AI-reviewed** means an agent has read the page and corrected what it
could verify against the source code, and **reviewed** means a human has
confirmed it against the running application. Either clears the release gate
(`csc help review-check`), and either lapses automatically when the page is
edited.


## Starting ChiSurf from a terminal

The installed program starts from its icon ({ref}`first-hour-install`). From a
checkout of the source code, [pixi](https://pixi.sh) builds what is needed and
starts it:

```
pixi run chisurf        # start the program  (the same as python -m chisurf)
pixi run test           # the tests that are neither slow nor need a window
```

| Command | Purpose |
| --- | --- |
| `chisurf` | start the program |
| `csc` | command-line interface to the analyses |
| `python -m chisurf.server` | the analysis server without a window |

```{note}
Start ChiSurf with `python -m chisurf` or `pixi run chisurf`, never by pointing
Python at the file `__main__.py`: that puts the folder `chisurf/` first on the
module search path and hides the standard-library module `math`.
```

(getting-started-self-test)=
## Check an installation

ChiSurf can test itself without opening a window. The test imports the packages
ChiSurf calculates and draws with, reads the dye references, finds the data
folder of IMP.bff with the dye linkers, loads every example of the **Load example**
buttons, saves a project and opens it again, and makes a correlation fit and a
lifetime fit whose answers are known. It takes about one minute and writes only
to a temporary folder. Run it in a terminal:

| Installation | Command |
|---|---|
| Windows, for one user | `"%LOCALAPPDATA%\Programs\ChiSurf\python.exe" -m chisurf --self-test` |
| Windows, other folder | `python.exe -m chisurf --self-test`, with the `python.exe` of the folder chosen in the installer |
| macOS | `/Applications/ChiSurf.app/Contents/MacOS/ChiSurf --self-test` |
| Linux | `./ChiSurf-<version>-x86_64.AppImage --self-test` |
| Source code | `pixi run python -m chisurf --self-test` |

Every check prints one line that begins with `ok` or `FAILED`. The last line is
`ChiSurf works`, or the number of checks that failed and their names. The exit
code is 0 when all checks passed and 1 otherwise. Send this output with every
report of a problem.

## If startup fails

Troubleshooting starts with the self-test above: it says which part of the
installation does not work.

ChiSurf reports the full diagnostic traceback through logging and exits with
the original startup exception. It leaves your settings intact. Run
`pixi run chisurf` in a terminal to inspect the diagnostic. Crash reports are
written in the settings directory; a configured `CHISURF_SETTINGS_DIR` also
applies to those reports. Save the traceback when reporting a startup problem,
and add the output of the self-test ({ref}`getting-started-self-test`).

## If ChiSurf stops responding

When a window waits and never finishes (a progress card that stays, a tool that does
not come up), ChiSurf can write what every thread is doing without being stopped and
without administrator rights. In a terminal:

```bash
kill -USR1 $(pgrep -f "python.*-m chisurf")
```

The Python stack of each thread is appended to the newest `crash_<date>.log` in the
settings directory (`~/.chisurf` unless `CHISURF_SETTINGS_DIR` is set), and ChiSurf
runs on. Attach that file when reporting the problem. macOS and Linux only: Windows
has no `SIGUSR1`.
