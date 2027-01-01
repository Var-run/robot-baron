import os
import subprocess
import sys

import pytest
from catanatron import Color, Game

from robot_baron.players import BOTS
from robot_baron.tournament import report, run, wilson

SCRIPT = "from robot_baron.tournament import run; print(run(('baron', 'random'), 2, seed=7))"


def test_same_seed_gives_same_games_in_any_process():
    outputs = [
        subprocess.run(
            [sys.executable, "-c", SCRIPT],
            env={**os.environ, "PYTHONHASHSEED": hash_seed},
            capture_output=True, text=True, check=True,
        ).stdout
        for hash_seed in ("1", "2")
    ]
    assert outputs[0] == outputs[1]


def test_rotation_swaps_seats_on_the_same_board():
    red, blue = BOTS["random"](Color.RED, 1), BOTS["random"](Color.BLUE, 2)
    a, b = Game([red, blue], seed=5), Game([blue, red], seed=5)
    assert a.state.colors == b.state.colors[::-1]
    assert a.state.board.map.tiles == b.state.board.map.tiles


def test_every_board_is_played_from_every_seat():
    assert len(run(("random", "random", "random"), 1)) == 3


def test_wilson_matches_known_values():
    low, high = wilson(50, 100)
    assert round(low, 3) == 0.404 and round(high, 3) == 0.596
    assert wilson(100, 100)[1] == pytest.approx(1.0)


def test_report_counts_unfinished_games():
    text = report(("baron", "random"), [(0, 50), (0, 60), (1, 70), (None, 1000)])
    assert "50.0%" in text and "25.0%" in text
    assert "1 games hit the turn limit" in text
