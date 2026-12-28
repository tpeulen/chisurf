---
type: Plugin Reference
title: Tetris
description: Spectral Tetris with line clearing, score tracking, pause and restart.
resource: chisurf/plugins/misc/games/tetris/
tags: [reference, plugins, tetris, tools, games]
anchor: plugin-tetris
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-tetris)=
# Tetris

**In ChiSurf:** [Tools → Games → Tetris](chisurf:tool/tetris) · [guided tour](chisurf:guide/tetris)

Turn and move falling pieces so that they fill complete rows. The game is a pastime: its colours and lifetimes are rules of the game, not measurements.

## Steps

- Left and Right move the piece, Down lets it fall faster, Space drops it at once.
- Up or Enter turns it.
- P pauses and continues.
- [Restart](chisurf:tool/tetris#restart_game), or the key R, starts a new round. A running round is lost.

## Results

Every complete row disappears and counts for the score and the level. The round ends when a new piece finds no room. The round waits while you look at another game.

## Problems

- The keys do nothing: click into the game first.
- There is no sound: the games in ChiSurf have no sound output.

## Learn more

- Theory: [Games and generated round data](/concepts/games.md)
- Guide: [Games: a break between fits](/guides/95_games.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `tetris` |
| Menu path | Tools → Games → **Tetris** |
| Categories | Tools, Games |
| Version | 2.0.0 |
| Surfaces | cli, emtk, services |
| State namespace | `tetris_game` |

## Parameters

This plugin's window is an EMTK app without declarative parameter sections: its controls are described in the plugin's guide. Any fit/model parameter it edits is defined in the [parameter glossary](../parameters.md).

## Source

- Plugin package: `chisurf/plugins/misc/games/tetris/`
- Manifest: {src}`chisurf/plugins/misc/games/tetris/manifest.json`
- UI spec: {src}`chisurf/plugins/misc/games/tetris/app.view.json`
