# Burst folder export

Write the bursts of a container (`.pto`) for other programs: as a burst folder, the format of the Seidel-lab programs, or as the CSV files of ALEX-Suite.

## What goes in

A container with at least one burst search. [Load example](chisurf:example/burst_folder_export) opens one with 12 known bursts and a burst variance analysis.

## Steps

1. Press **Open…** or drop a container on the window.
2. Read the [table](chisurf:tool/burst_folder_export#plan): one row for each analysis, with the ending of the file it becomes. A dash means that the format has no place for it; it is left out.
3. Set the [Output folder](chisurf:tool/burst_folder_export#out_folder).
4. Press [Export burst folder](chisurf:tool/burst_folder_export#export).
5. For ALEX-Suite, choose the [Run](chisurf:tool/burst_folder_export#alex_run) of the burst search, enter sample and buffer, tick the parts and press [Write ALEX-Suite CSVs](chisurf:tool/burst_folder_export#write_alex).

On the command line: `csc export-burst-folder measurement.pto out` (`--plan` only lists) and `csc alex-suite export-csv`.

## Results

`bi4_bur/<name>.bur` holds the bursts; every other analysis is a second table with one row for each burst, for example `bv4/<name>.bv4` for the burst variance. The rows belong together by their position only. `Info/` holds the photon file with its length (`<name>.mti`) and how it was read (`analysis.json`: file type, detectors, windows).

The way back, a burst folder into a container, is the **Burst folder** tab of [Formats](chisurf:tool/formats).

## Problems

- A zero in one of these tables can mean "not computed": the format has no sign for a missing value. The container has it.
- Text columns, the history of the analysis and older runs are not exported. Keep the container; it is the record.
- The ALEX-Suite files carry standard thresholds, no corrections and no fitted curves.

## Learn more

- Introduction: [Introduction to single-molecule burst analysis](docs/getting_started/intro_bursts.md)
- Theory: [Burst folder export: the burst folder and the ALEX-Suite CSVs as views of a container](docs/concepts/burst_folder_export.md)
- Guide: [Exporting burst data](docs/guides/34_exporting_burst_data.md)
