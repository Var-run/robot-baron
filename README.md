# Robot Baron

A Catan player that means business. Software first, a real robot later.

    uv sync
    uv run robot-baron baron value                         # 400 games, 1v1
    uv run robot-baron baron random weighted value --boards 50
    uv run pytest

Each board is played once per seat rotation. Bots:

- `baron`: saves for whichever goal gives the most points per turn of waiting
- `random`: any legal move
- `weighted`, `value`: Catanatron's own bots

## How it fits together

- `view.py`: what a player at the table can see. Hidden cards never get in.
- `brains.py`: takes a `View` and the legal moves, picks one. Knows nothing of the simulator's game object.
- `players.py`: plugs brains into [Catanatron](https://github.com/bcollazo/catanatron), which runs the games. A camera and arm would take its place.
- `tournament.py`: plays the games and reports win rates.

## Limits

- No trading between players; only with the bank and ports.
- Games between `baron` and `random` repeat exactly for a given `--seed`. Games with Catanatron's bots can vary between runs.
- Catanatron is GPL-3.0, which matters if this is ever distributed.
