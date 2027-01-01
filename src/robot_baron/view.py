"""What a player sitting at the table can see, and nothing else.

Catanatron hands every bot the complete game, including opponents' hands and the
order of the development deck. Brains only ever receive a View, so whatever they
learn in the simulator still works at a real table.
"""

from dataclasses import dataclass
from functools import cached_property

from catanatron.models.enums import DEVELOPMENT_CARDS, RESOURCES
from catanatron.models.map import CatanMap


@dataclass(frozen=True)
class Opponent:
    color: object
    cards: int  # how many, not which
    dev_cards: int  # how many, not which
    points: int  # visible points only
    knights: int
    road_length: int
    has_longest_road: bool


@dataclass(frozen=True)
class View:
    color: object
    hand: dict
    dev_cards: dict
    points: int  # includes my own hidden victory point cards
    knights: int
    road_length: int
    has_longest_road: bool
    roads_left: int
    settlements_left: int
    cities_left: int
    opponents: tuple[Opponent, ...]
    map: CatanMap  # tiles, numbers and ports: fixed and public
    buildings: dict  # node -> (color, "SETTLEMENT" | "CITY")
    roads: dict  # edge, in both directions -> color
    robber: tuple
    bank: dict
    dev_cards_left: int
    prompt: object

    @cached_property
    def neighbors(self):
        """Land graph: node -> set of adjacent nodes."""
        graph = {}
        for tile in self.map.land_tiles.values():
            for a, b in tile.edges.values():
                graph.setdefault(a, set()).add(b)
                graph.setdefault(b, set()).add(a)
        return graph


def view_from_game(game, color):
    """Build the View that `color` is entitled to from a Catanatron game."""
    state = game.state
    ps = state.player_state

    def key(c):
        return f"P{state.color_to_index[c]}"

    me = key(color)
    opponents = []
    for c in state.colors:
        if c == color:
            continue
        k = key(c)
        opponents.append(
            Opponent(
                color=c,
                cards=sum(ps[f"{k}_{r}_IN_HAND"] for r in RESOURCES),
                dev_cards=sum(ps[f"{k}_{d}_IN_HAND"] for d in DEVELOPMENT_CARDS),
                points=ps[f"{k}_VICTORY_POINTS"],
                knights=ps[f"{k}_PLAYED_KNIGHT"],
                road_length=ps[f"{k}_LONGEST_ROAD_LENGTH"],
                has_longest_road=ps[f"{k}_HAS_ROAD"],
            )
        )

    return View(
        color=color,
        hand={r: ps[f"{me}_{r}_IN_HAND"] for r in RESOURCES},
        dev_cards={d: ps[f"{me}_{d}_IN_HAND"] for d in DEVELOPMENT_CARDS},
        points=ps[f"{me}_ACTUAL_VICTORY_POINTS"],
        knights=ps[f"{me}_PLAYED_KNIGHT"],
        road_length=ps[f"{me}_LONGEST_ROAD_LENGTH"],
        has_longest_road=ps[f"{me}_HAS_ROAD"],
        roads_left=ps[f"{me}_ROADS_AVAILABLE"],
        settlements_left=ps[f"{me}_SETTLEMENTS_AVAILABLE"],
        cities_left=ps[f"{me}_CITIES_AVAILABLE"],
        opponents=tuple(opponents),
        map=state.board.map,
        buildings=dict(state.board.buildings),
        roads=dict(state.board.roads),
        robber=state.board.robber_coordinate,
        bank=dict(zip(RESOURCES, state.resource_freqdeck)),
        dev_cards_left=len(state.development_listdeck),
        prompt=state.current_prompt,
    )
