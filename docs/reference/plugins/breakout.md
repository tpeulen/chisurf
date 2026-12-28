---
type: Plugin Reference
title: Breakout
description: Classic Breakout game with progressive difficulty, multiple brick types, mouse/keyboard control, and particle effects.
resource: chisurf/plugins/misc/games/breakout/
tags: [reference, plugins, breakout, tools, games]
anchor: plugin-breakout
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-breakout)=
# Breakout

**In ChiSurf:** [Tools → Games → Breakout](chisurf:tool/breakout) · [guided tour](chisurf:guide/breakout)

Clear the coloured bricks with a ball that you keep in play with a paddle. The game is a pastime: its colours and lifetimes are rules of the game, not measurements.

## Steps

- Left and Right move the paddle while you hold them; you can also drag it with the mouse.
- Space or Enter starts the ball that lies on the paddle.
- P pauses and continues.
- [Restart](chisurf:tool/breakout#restart_game), or the key R, starts a new round. A running round is lost.

## Results

Score, level and lives are shown above the field. A lost ball costs one life. The round waits while you look at another game.

## Problems

- The keys do nothing: click into the game first.
- There is no sound: the games in ChiSurf have no sound output.

## Learn more

- Theory: [Games and generated round data](/concepts/games.md)
- Guide: [Games: a break between fits](/guides/95_games.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `breakout` |
| Menu path | Tools → Games → **Breakout** |
| Categories | Tools, Games |
| Version | 2.0.0 |
| Surfaces | cli, emtk, services |
| State namespace | `breakout_game` |

## Parameters

This plugin's window is an EMTK app without declarative parameter sections: its controls are described in the plugin's guide. Any fit/model parameter it edits is defined in the [parameter glossary](../parameters.md).

## Source

- Plugin package: `chisurf/plugins/misc/games/breakout/`
- Manifest: {src}`chisurf/plugins/misc/games/breakout/manifest.json`
- UI spec: {src}`chisurf/plugins/misc/games/breakout/app.view.json`
