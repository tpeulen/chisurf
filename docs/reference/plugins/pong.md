---
type: Plugin Reference
title: Pong
description: Classic Pong game with CPU opponent, score tracking, and particle effects.
resource: chisurf/plugins/misc/games/pong/
tags: [reference, plugins, pong, tools, games]
anchor: plugin-pong
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-pong)=
# Pong

**In ChiSurf:** [Tools → Games → Pong](chisurf:tool/pong) · [guided tour](chisurf:guide/pong)

Return the ball with your paddle; you score when the other side misses it. The game is a pastime: its colours and lifetimes are rules of the game, not measurements.

## Steps

- Up and Down move your paddle while you hold them; you can also drag it.
- M changes between a computer opponent and two players. The second player uses W and S.
- P pauses and continues. Enter or Space starts the next round after a win.
- [Restart](chisurf:tool/pong#restart_game), or the key R, starts a new round. A running round is lost.

## Results

The score is shown above the court. The round waits while you look at another game.

## Problems

- The keys do nothing: click into the game first.
- There is no sound: the games in ChiSurf have no sound output.

## Learn more

- Theory: [Games and generated round data](/concepts/games.md)
- Guide: [Games: a break between fits](/guides/95_games.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `pong` |
| Menu path | Tools → Games → **Pong** |
| Categories | Tools, Games |
| Version | 2.0.0 |
| Surfaces | cli, emtk, services |
| State namespace | `pong_game` |

## Parameters

This plugin's window is an EMTK app without declarative parameter sections: its controls are described in the plugin's guide. Any fit/model parameter it edits is defined in the [parameter glossary](../parameters.md).

## Source

- Plugin package: `chisurf/plugins/misc/games/pong/`
- Manifest: {src}`chisurf/plugins/misc/games/pong/manifest.json`
- UI spec: {src}`chisurf/plugins/misc/games/pong/app.view.json`
