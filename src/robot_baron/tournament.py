"""Play many games between bots and report win rates.

Every board is replayed with the seats rotated, so no bot gains from going first
or from a lucky board.
"""

import argparse
import os
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from math import sqrt

from catanatron import Color, Game

from robot_baron.players import BOTS

COLORS = (Color.RED, Color.BLUE, Color.ORANGE, Color.WHITE)


def play_game(job):
    """Returns (index of the winning bot or None, turns played)."""
    bots, board_seed, rotation = job
    players = [BOTS[name](COLORS[i], f"{board_seed}-{rotation}-{i}") for i, name in enumerate(bots)]
    # Catanatron shuffles seats from the board seed, so rotating the list
    # rotates the seats on an identical board.
    game = Game(players[rotation:] + players[:rotation], seed=board_seed)
    winner = game.play()
    return (None if winner is None else COLORS.index(winner)), game.state.num_turns


def wilson(wins, games, z=1.96):
    """95% confidence interval for a win rate."""
    if games == 0:
        return 0.0, 1.0
    p = wins / games
    scale = 1 + z * z / games
    middle = (p + z * z / (2 * games)) / scale
    margin = z * sqrt(p * (1 - p) / games + z * z / (4 * games * games)) / scale
    return max(0.0, middle - margin), min(1.0, middle + margin)


def run(bots, boards, seed=0, workers=1):
    jobs = [(tuple(bots), seed + b, r) for b in range(boards) for r in range(len(bots))]
    if workers == 1:
        return [play_game(job) for job in jobs]
    with ProcessPoolExecutor(workers) as pool:
        return list(pool.map(play_game, jobs, chunksize=max(1, len(jobs) // (workers * 8))))


def report(bots, results):
    wins = Counter(winner for winner, _ in results)
    games = len(results)
    lines = []
    for i, name in enumerate(bots):
        low, high = wilson(wins[i], games)
        lines.append(f"{name:<10} {wins[i]:>5} wins  {wins[i] / games:6.1%}  (95% CI {low:.1%} to {high:.1%})")
    if wins[None]:
        lines.append(f"{'unfinished':<10} {wins[None]:>5} games hit the turn limit")
    lines.append(f"{games} games, {sum(t for _, t in results) / games:.0f} turns on average")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("bots", nargs="+", choices=sorted(BOTS), help="2 to 4 bots to seat")
    parser.add_argument("--boards", type=int, default=200, help="boards to play; each is played once per seat rotation")
    parser.add_argument("--seed", type=int, default=0, help="seed of the first board")
    parser.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) // 2))
    args = parser.parse_args()
    if not 2 <= len(args.bots) <= 4:
        parser.error("seat 2 to 4 bots")
    if args.boards < 1 or args.workers < 1:
        parser.error("--boards and --workers must be at least 1")

    start = time.perf_counter()
    results = run(args.bots, args.boards, args.seed, args.workers)
    print(report(args.bots, results))
    print(f"took {time.perf_counter() - start:.1f}s")


if __name__ == "__main__":
    main()
