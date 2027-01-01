# Robot Baron

A bot that plays Catan using only what a player at the table could see. The long-term goal is to put the same brain in a physical robot that sits down and plays.

The name is a robber baron, the ruthless business tycoon, crossed with Catan's robber.

## Results

The current bot, `baron`, follows hand-written rules. It wins about two thirds of its one-on-one games against the value-function bot that ships with [Catanatron](https://github.com/bcollazo/catanatron), the open-source Catan engine it runs on.

| Matchup | Games | Baron wins | 95% confidence interval |
|---|---|---|---|
| vs random moves | 200 | 100% | 98–100% |
| vs Catanatron's weighted-random bot | 200 | 100% | 98–100% |
| vs Catanatron's value-function bot | 400 | 67% | 62–71% |
| All four at one table | 200 | 77.5% | 71–83% |

It hasn't yet played Catanatron's strongest bot, which searches several moves ahead.

## Design decisions

**No peeking.** Catanatron gives bots the full game state, including opponents' cards and the order of the development deck. A bot that relied on that would fall apart at a real table. Here, every bot of mine gets a `View` with only public information and its own hand. A test rewrites the hidden cards and checks that the view doesn't change.

**The brain doesn't know about the simulator.** A brain takes a `View` and the legal moves, and returns one move. Replacing the simulator with a camera and an arm shouldn't mean rewriting how the bot thinks.

**Fair, honest measurements.** Dice make single games very noisy. Each board is replayed with the seats rotated, so going first or getting a lucky board doesn't favour anyone, and win rates come with Wilson confidence intervals.

## How Baron decides

On its turn, Baron lists what it could save for: a city, a settlement, roads towards a new spot, the longest road, or a development card. It estimates how many dice rolls each would take from what its settlements produce, then goes for the best value for the wait. Bank trades, discards and card plays all serve that goal.

Opponents' hands are hidden, so when it plays a Monopoly card it estimates them from what each opponent's buildings produce.

## Try it

You need [uv](https://docs.astral.sh/uv/).

```
git clone https://github.com/Var-run/robot-baron
cd robot-baron
uv run robot-baron baron value --boards 20
uv run pytest
```

Seat two to four of `baron`, `random`, `weighted` and `value`. Each board is played once per seat.

## Code

| File | What it does |
|---|---|
| [`view.py`](src/robot_baron/view.py) | What a player can see |
| [`brains.py`](src/robot_baron/brains.py) | The random and rule-based bots |
| [`players.py`](src/robot_baron/players.py) | Connects brains to Catanatron |
| [`tournament.py`](src/robot_baron/tournament.py) | Plays the games and reports win rates |

## Roadmap

- [x] Rule-based bot that beats Catanatron's simple bots
- [ ] Measure it against Catanatron's search bot
- [ ] A bot that learns by playing itself, with Baron as the one to beat
- [ ] Trading between players
- [ ] Table assistant: type in what happens on a real board, get a move back
- [ ] Camera to read the board, then an arm to move the pieces

## License

GPL-3.0-or-later, like Catanatron, which provides the game engine and the opponents.
