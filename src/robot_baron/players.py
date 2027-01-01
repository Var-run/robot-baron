"""Connects brains to Catanatron, and names every bot the tournament can seat."""

import random

from catanatron import Player
from catanatron.players.value import ValueFunctionPlayer
from catanatron.players.weighted_random import WeightedRandomPlayer

from robot_baron.brains import HeuristicBrain, RandomBrain
from robot_baron.view import view_from_game


class BrainPlayer(Player):
    """Shows a brain its View and the legal moves, never the game itself."""

    def __init__(self, color, brain):
        super().__init__(color)
        self.brain = brain

    def decide(self, game, playable_actions):
        # Catanatron builds some move lists from sets, whose order changes from
        # one Python process to the next. Sorting keeps seeded games repeatable.
        legal = sorted(playable_actions, key=repr)
        return self.brain.choose(view_from_game(game, self.color), legal)


def _brain(brain_class):
    return lambda color, seed: BrainPlayer(color, brain_class(random.Random(seed)))


BOTS = {
    "random": _brain(RandomBrain),
    "baron": _brain(HeuristicBrain),
    # Catanatron's own bots. They are given the full game state.
    "weighted": lambda color, seed: WeightedRandomPlayer(color),
    "value": lambda color, seed: ValueFunctionPlayer(color),
}
