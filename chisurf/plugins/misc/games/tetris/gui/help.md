# Tetris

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

- Theory: [Games and generated round data](docs/concepts/games.md)
- Guide: [Games: a break between fits](docs/guides/95_games.md)
