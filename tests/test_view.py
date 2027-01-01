import random

from catanatron import Color, Game

from robot_baron.players import BOTS
from robot_baron.view import view_from_game


def midgame():
    players = [BOTS["random"](Color.RED, 1), BOTS["random"](Color.BLUE, 2)]
    game = Game(players, seed=3)
    for _ in range(400):
        game.play_tick()
    return game


def test_view_does_not_change_with_hidden_information():
    game = midgame()
    before = view_from_game(game, Color.RED)
    ps = game.state.player_state
    k = f"P{game.state.color_to_index[Color.BLUE]}"

    # Same number of cards, different cards.
    resources = [f"{k}_{r}_IN_HAND" for r in ("WOOD", "BRICK", "SHEEP", "WHEAT", "ORE")]
    total = sum(ps[r] for r in resources)
    for r in resources:
        ps[r] = 0
    ps[resources[0]] = total
    devs = [f"{k}_{d}_IN_HAND" for d in ("KNIGHT", "MONOPOLY", "YEAR_OF_PLENTY", "ROAD_BUILDING", "VICTORY_POINT")]
    total = sum(ps[d] for d in devs)
    for d in devs:
        ps[d] = 0
    ps[devs[-1]] = total
    ps[f"{k}_ACTUAL_VICTORY_POINTS"] += 1
    random.Random(9).shuffle(game.state.development_listdeck)

    assert view_from_game(game, Color.RED) == before


def test_changing_a_view_cannot_change_the_game():
    game = midgame()
    view = view_from_game(game, Color.RED)
    view.hand["ORE"] += 5
    view.buildings.clear()
    view.roads.clear()
    fresh = view_from_game(game, Color.RED)
    assert fresh.hand != view.hand
    assert fresh.buildings and fresh.roads
