# ChiMOL

Look at molecular structures: load them, select and colour parts, measure distances and
save pictures and coordinates. Its command language, selection grammar and object menus
follow PyMOL, so PyMOL scripts and habits largely carry over.

## Steps

1. [Load example](chisurf:example/chimol) (T4 lysozyme, 148L; the protein is chain E), or open a structure of your own.
2. [Turn it](chisurf:tool/chimol#viewport) with the mouse.
3. Type a command at the [prompt](chisurf:tool/chimol#command_line), or use the menus of the object list.
4. **File** saves a picture, the coordinates or the session.

## The window

The molecule owns the window. The **menus** and the **toolbar row** (Open,
Plane, Surf, Cfg, AA, SS, Seq, Info, Density, Tree) sit at the top, the
**sequence strip** below them, the **object list** at the top right, the
**list of the mouse buttons** at the bottom right and the **command prompt** along the
bottom edge. All of them are part of the viewer's frame; the line under it
counts the open objects and holds **Load example**, **Help** and **Guide**.

## Opening a structure

* **File → Open** or the **Open** button: PDB, mmCIF, trajectories, MRC maps, RMF.
* **Demo** menu: shipped example scenes.
* At the prompt: `load path/to/file.pdb` or `fetch 148l`.

## The mouse

Left drag rotates, middle drag moves, right drag zooms, the wheel moves the
slab. The list at the bottom right shows every button and modifier combination.

## The command line

Press **Return** to focus the prompt, type a command, Return again to run it:
`show sticks, sele`, `color red, sele`, `select resi 54`, `png`.

## Objects

Each row of the object list has **A**ction, **S**how, **H**ide, **L**abel and
**C**olour menus; the eye toggles visibility. `all` (everything) and `sele` (the current selection) are always there.

## Problems

- `fetch` needs a connection to the internet; `load` does not.
- A selection that matches nothing selects nothing and is not an error. `count_atoms sele` says how many atoms it holds.

## Learn more

- Introduction: [Introduction to structure and modelling](docs/getting_started/intro_structure.md)
- Theory: [ChiMOL: why the analysis session has its own molecular viewer](docs/concepts/molecular_viewer.md)
- Theory: [Molecular surfaces and solvent accessibility](docs/concepts/molecular_surfaces.md)
- Theory: [Structure trajectories: superposition, RMSD, clashes and FRET along a trajectory](docs/concepts/structure_trajectories.md)
- Guide: [The molecular viewer (ChiMOL)](docs/guides/44_molecular_viewer.md)
- Guide: [Accessible-volume (AV) calculations](docs/guides/23_accessible_volume.md)
