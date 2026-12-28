# Minesweeper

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

- Theory: [Games and generated round data](docs/concepts/games.md)
- Guide: [Games: a break between fits](docs/guides/95_games.md)
