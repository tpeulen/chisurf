---
type: Plugin Reference
title: Minesweeper
description: A Minesweeper game with selectable playfield size and mine count.
resource: chisurf/plugins/misc/games/minesweeper/
tags: [reference, plugins, minesweeper, tools, games]
anchor: plugin-minesweeper
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-minesweeper)=
# Minesweeper

**In ChiSurf:** [Tools → Games → Minesweeper](chisurf:tool/minesweeper) · [guided tour](chisurf:guide/minesweeper)

Open all cells of a detector array that hold no mine. The game is a pastime: its colours and lifetimes are rules of the game, not measurements.

## Steps

- Click a cell to open it, or move with the arrow keys and press Enter or Space.
- Right-click a cell, or press F, to mark it with a flag.
- Q and E, or a click on the name of the board, change its size and start a new round.
- [Restart](chisurf:tool/minesweeper#restart_game), or the key R, starts a new round. A running round is lost.

## Results

The number in an open cell says how many of its neighbours hold a mine. A flag is only your note. Opening a mine ends the round. The round waits while you look at another game.

## Problems

- The keys do nothing: click into the game first.
- There is no sound: the games in ChiSurf have no sound output.

## Learn more

- Theory: [Games and generated round data](/concepts/games.md)
- Guide: [Games: a break between fits](/guides/95_games.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `minesweeper` |
| Menu path | Tools → Games → **Minesweeper** |
| Categories | Tools, Games |
| Version | 1.0.0 |
| Surfaces | emtk |

## Parameters

This plugin's window is an EMTK app without declarative parameter sections: its controls are described in the plugin's guide. Any fit/model parameter it edits is defined in the [parameter glossary](../parameters.md).

## Source

- Plugin package: `chisurf/plugins/misc/games/minesweeper/`
- Manifest: {src}`chisurf/plugins/misc/games/minesweeper/manifest.json`
- UI spec: {src}`chisurf/plugins/misc/games/minesweeper/gui/app.view.json`
