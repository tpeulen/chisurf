---
type: Getting Started
title: ChiSurf in the browser
description: What the browser version of ChiSurf can and cannot do, which browsers run it, where your data and settings are, and how its results compare with the installed program.
tags: [getting-started, browser, web, privacy, files, projects]
---

# ChiSurf in the browser

ChiSurf also runs as a web page: <https://peulen.xyz/chisurf/>. There is
nothing to install. The page loads the program once (about 80 MB) and then
calculates in the browser, on your own computer. No server takes part in the
analysis.

Use it to look at a measurement, to make a fit or a burst analysis on a
computer without ChiSurf, or to teach. For large files, long series and
everything listed under {ref}`browser-missing` use the installed program
({ref}`first-hour-install`).

## Which browsers

The page draws with **WebGPU**. A browser without it shows the line
*this browser has no WebGPU* in place of the program.

| Browser | State |
|---|---|
| Chrome, Edge (desktop) | recommended; the page is tested in Chrome before every release |
| Other browsers with WebGPU | not tested |
| Phones and tablets | not tested; the window is made for a mouse and a large screen |

Opening a folder of your disk directly (**Mount folder…**) needs Chrome or
Edge. Everything else works without it.

## Open and save files

A web page cannot see your disk. You give it files, and it gives files back:

- **Open**: drop files or a folder on the window, or press **Add data…**. The
  page reads a copy; the original is not changed.
- **Save**: every *Save* and *Export* ends in the browser's downloads. Results
  that fill a folder arrive as one `.zip` file.
- **Mount folder…** (Chrome, Edge): the page works in a folder of your disk.
  You find it in the file dialog as `/mnt/local`. What you save there is
  written to the folder and is not downloaded.

```{warning}
Data, fits and results exist only while the tab is open. **Save the project
before you close or reload the page** ({doc}`/guides/saving_projects`). Open the
saved file again with **Open Project…**, here or in the installed program.
```

Open a folder in one place at a time. Two tabs, or a tab and the installed
program, that write to the same container file at the same moment can lose
results.

## Your data stay on your computer

The page loads only its own files: the program, its libraries and the
documentation, all from the address of the page. Your measurements are read by
the browser and are not sent anywhere, and neither are errors or usage data.

ChiSurf contacts another computer only when you use a function that is made
for it:

- a structure is downloaded by its identifier, for example from the PDB;
- a data set is deposited at Zenodo;
- the {doc}`AI assistant </guides/40_ai_assistant>` sends your question, and the
  results it needs, to the service that you set up. The service must accept
  requests from web pages; not every one does.

The theme, the fonts, the window arrangement, your other settings and your
detector setups are kept in the browser for the next visit. The key of an AI
service is not kept. Clearing the browser's data for the page removes all of
it.

## What works

- **Curve fitting**: fluorescence decays, correlation curves and the other
  curve types, with all their models, global fits, parameter links and
  uncertainties.
- **Photon files**: decays, correlation curves and intensity traces from the
  same photon files that the installed program reads.
- **Burst analysis**: search, selection, background, lifetimes of the single
  bursts and the burst table.
- **ndXplorer** for burst tables: in ChiSurf, or alone at
  <https://peulen.xyz/chisurf/?app=ndx>.
- **Projects**, scripts in the **Console**, the **Documentation**, all
  themes and languages.

The results are the same as those of the installed program. This was compared
for one simulated example of each kind:

| Analysis | Agreement | Time in the browser | Time installed |
|---|---|---|---|
| Decay fit, two lifetimes | all digits | 1.0 s | 0.6 s |
| Correlation from photons, and fit | 10 digits | 7.0 s | 5.6 s |
| Burst search, 3857 bursts | all bursts and columns | 0.4 s | 0.2 s |

(browser-missing)=
## What is missing

A web page has no access to instruments, other programs or databases. These
tools are therefore not in its menus:

| Not in the browser version | Reason |
|---|---|
| Acquisition | needs the instruments |
| Terminal, HydroPro | start other programs |
| FRET Docking & Screening | its library does not run in a browser |
| MMFDB (measurement database), Switch User, User Editor, Spectra Downloader, Light Path Simulator | need the database |
| Microtime Shifter | not yet adapted |
| Updates & Packages | the page is always the current version |

In the other tools, a button that needs one of these is grey, and its tooltip
gives the reason.

Two more differences:

- **One calculation at a time.** The window does not answer while a
  calculation runs, so *Stop* cannot be pressed. To end a calculation that
  takes too long, reload the page; unsaved data are lost.
- **Memory.** A page can use 4 GB at most. Photon files of several hundred
  megabytes belong in the installed program.

## If the page does not start

- *this browser has no WebGPU*: use a current Chrome or Edge. In a remote
  desktop or a virtual machine the browser may have switched graphics off.
- The first start takes longest, because the program is downloaded. Later
  starts take it from the browser's cache.
- The page stops answering: reload it. Settings are kept, unsaved data are not.
