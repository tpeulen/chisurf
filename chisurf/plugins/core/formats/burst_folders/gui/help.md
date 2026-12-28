# Burst folder

Read the results of an older burst-analysis program into the project, together with the photons they were computed from.

## What goes in

A folder of a burst analysis with these files:

- `bi4_bur/*.bur` or `bur/*.bur`: the tables of the bursts,
- `bg4/*.bg4`, `br4/*.br4`: lifetimes, `bv4/*.bv4`: burst variance, `2c4/*.2c4`: 2CDE,
- `BIDs/*.bst`: first and last photon of each burst,
- `Info/*info.txt`: settings of the measurement and the analysis,
- `*.mti`: paths and durations of the photon files.

The photon files must still exist, because each measurement is stored together with its photons.

## Steps

1. Drop the folder on the ChiSurf window.
2. If the photon files have moved since, enter under **Local root prefix** the folder that replaces the old drive, for example `N:\Data`. Photon files with the same name beside the folder are found without it.
3. Tick **Dry run** and press **Run** to see what would be made. Nothing is written.
4. Untick it and press **Run** again.

## Results

Each measurement is a photon stream in the Datasets, with its burst runs below it. They are stored in the project (`.cs.pto`); the old folder is not changed. **Report unmapped columns** lists the columns of the old tables that have no counterpart in ChiSurf.

## Problems

- A measurement is missing: its photon file was not found. The log names it.

On the command line: `csc chisurf-formats burst-folders convert <folder> -o <output folder>`.

## Learn more

- Guide: [Photon burst identification](docs/guides/13_burst_identification.md)
