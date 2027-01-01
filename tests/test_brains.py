from collections import Counter

import pytest

from robot_baron.brains import CITY_COST, longest_path, missing, wait
from robot_baron.tournament import play_game


@pytest.mark.parametrize("seed", range(6))
def test_baron_finishes_games_with_only_legal_moves(seed):
    # Catanatron raises on an illegal move.
    winner, _ = play_game((("baron", "baron", "baron", "baron"), seed, 0))
    assert winner is not None


def test_missing_and_wait():
    assert missing({"WHEAT": 2, "ORE": 1}, CITY_COST) == Counter({"ORE": 2})
    assert wait({"WHEAT": 2, "ORE": 3}, CITY_COST, Counter()) == 0
    assert wait({"WHEAT": 2, "ORE": 1}, CITY_COST, Counter({"ORE": 0.5})) == 4


def test_longest_path():
    line = {(0, 1), (1, 2), (2, 3)}
    assert longest_path(line, set()) == 3
    assert longest_path(line, {1}) == 2  # cut by an opponent's building
    assert longest_path(line | {(1, 4)}, set()) == 3  # branches don't add up
    assert longest_path({(0, 1), (1, 2), (0, 2)}, set()) == 3  # loops do
    assert longest_path(set(), set()) == 0
