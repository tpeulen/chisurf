---
type: Plugin Reference
title: Number Quest
description: A small number-guessing game.
resource: chisurf/plugins/misc/games/number_quest/
tags: [reference, plugins, number-quest, tools, games]
anchor: plugin-number_quest
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-number_quest)=
# Number Quest

**In ChiSurf:** [Tools → Games → Number Quest](chisurf:tool/number_quest) · [guided tour](chisurf:guide/number_quest)

Find a hidden number from 1 to 100 in at most seven guesses. The number is shown as a lifetime in steps of 0.1 ns, with the decay that belongs to it. The game is a pastime: its colours and lifetimes are rules of the game, not measurements.

## Steps

- The arrow keys change your guess by one, Q and E by ten. A click on the decay sets it as well.
- Enter or Space submits the guess.
- [Restart](chisurf:tool/number_quest#restart_game), or the key R, starts a new round. A running round is lost.

## Results

After each guess the game says whether the hidden lifetime is longer or shorter. The curves of your earlier guesses stay visible: halve the remaining range each time and seven guesses are always enough. The round waits while you look at another game.

## Problems

- The keys do nothing: click into the game first.
- There is no sound: the games in ChiSurf have no sound output.

## Learn more

- Theory: [Games and generated round data](/concepts/games.md)
- Guide: [Games: a break between fits](/guides/95_games.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `number_quest` |
| Menu path | Tools → Games → **Number Quest** |
| Categories | Tools, Games |
| Version | 1.0.0 |
| Surfaces | emtk |

## Parameters

This plugin's window is an EMTK app without declarative parameter sections: its controls are described in the plugin's guide. Any fit/model parameter it edits is defined in the [parameter glossary](../parameters.md).

## Source

- Plugin package: `chisurf/plugins/misc/games/number_quest/`
- Manifest: {src}`chisurf/plugins/misc/games/number_quest/manifest.json`
- UI spec: {src}`chisurf/plugins/misc/games/number_quest/app.view.json`
