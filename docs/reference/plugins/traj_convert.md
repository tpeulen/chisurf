---
type: Plugin Reference
title: Convert
description: Convert molecular dynamics trajectory files between supported formats.
resource: chisurf/plugins/traj/traj_convert/
tags: [reference, plugins, traj-convert, structure, trajectory]
anchor: plugin-traj_convert
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-traj_convert)=
# Convert

**In ChiSurf:** [Structure → Trajectory → Convert](chisurf:tool/traj_convert) · [load the example](chisurf:example/traj_convert) · [guided tour](chisurf:guide/traj_convert)

Write a range of frames of a trajectory as one DCD or PDB file, or as one file for each frame.

## What goes in

- **Topology** — the PDB that names the atoms; a DCD stores coordinates only.
- **Trajectory** — the DCD to read. With **Input is a folder of PDBs** the
  row takes a folder instead, and every `*.pdb` in it is read in name order as
  consecutive frames (they must have the same atoms).
- **Target folder** — where the output goes. It must exist.
- **First frame**, **Last frame**, **Stride** — the frames first, first + stride,
  … up to and including the last frame. Last frame −1 means the end.

## Steps

1. Choose [Topology](chisurf:tool/traj_convert#topology) and [Trajectory](chisurf:tool/traj_convert#trajectory), or press [Load example](chisurf:example/traj_convert).
2. Choose the [target folder](chisurf:tool/traj_convert#target) and the [frames](chisurf:tool/traj_convert#first_frame).
3. Set **Filename** and **Format**, or tick [Split into one file per frame](chisurf:tool/traj_convert#split).
4. Press [Convert](chisurf:tool/traj_convert#convert).

## Results

- **Filename** + **Format** — one file `{filename}.dcd` or `.pdb` (a PDB holds
  one MODEL per frame).
- **Split into one file per frame** — `{filename}_{frame:08d}{format}` per
  selected frame, numbered by the frame it came from.
- **▶ Convert** — the log says how many frames (or files) were written.

## The other trajectory tools

A trajectory is usually prepared in this order: [Align](chisurf:tool/traj_align) to the first frame, [Remove Clashed](chisurf:tool/traj_remove_clashes) for frames that cannot exist, then [FRET](chisurf:tool/traj_fret) for the distance, the orientation factor and the transfer rate of each frame.

## Learn more

- Introduction: [Introduction to structure and modelling](/getting_started/intro_structure.md)
- Theory: [Structure trajectories: superposition, RMSD, clashes and FRET along a trajectory](/concepts/structure_trajectories.md)
- Guide: [Trajectory tools: align, convert, filter, score and FRET a structure ensemble](/guides/81_trajectory_tools.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `traj_convert` |
| Menu path | Structure → Trajectory → **Convert** |
| Categories | Structure, Trajectory |
| Version | 1.0.0 |
| Surfaces | emtk |
| State namespace | `traj_convert` |

## Parameters

Editable parameters exposed by the plugin's declarative (AutoForm) interface, grouped by panel.

### Input

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Input is a folder of PDBs | `use_folder` | bool |  |  | When on, every *.pdb file in the chosen folder is processed instead of a single trajectory file. |
| First frame | `first_frame` | int |  | 0 … 99999999 | First frame of the processed range. |
| Last frame | `last_frame` | int |  | -1 … 9999999 | Last frame of the processed range (-1 = all frames). |
| Stride | `stride` | int |  | 1 … 99999 | Write only every Nth frame to the output. |

### Output

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Filename | `filename` | str |  |  | Output base name; the extension below is appended. |
| Format | `ending` | choice |  | choices: `output_formats` | Output file extension / format. |
| Split into one file per frame | `split` | bool |  |  | Write each frame to its own {filename}_%08d{ending} file instead of one combined file. |

## Source

- Plugin package: `chisurf/plugins/traj/traj_convert/`
- Manifest: {src}`chisurf/plugins/traj/traj_convert/manifest.json`
- UI spec: {src}`chisurf/plugins/traj/traj_convert/convert_structures.view.json`
