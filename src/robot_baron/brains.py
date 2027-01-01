"""Brains: given a View and the legal moves, pick one. No simulator access."""

from collections import Counter
from dataclasses import dataclass

from catanatron.models.enums import (
    BRICK,
    CITY,
    ORE,
    RESOURCES,
    SETTLEMENT,
    SHEEP,
    WHEAT,
    WOOD,
    ActionPrompt,
    ActionType as AT,
)
from catanatron.models.map import number_probability

ROAD_COST = Counter({WOOD: 1, BRICK: 1})
SETTLEMENT_COST = Counter({WOOD: 1, BRICK: 1, SHEEP: 1, WHEAT: 1})
CITY_COST = Counter({WHEAT: 2, ORE: 3})
DEV_CARD_COST = Counter({SHEEP: 1, WHEAT: 1, ORE: 1})

# How much one card of each resource is worth when choosing where to settle.
RESOURCE_VALUE = {WOOD: 1.0, BRICK: 1.0, SHEEP: 0.8, WHEAT: 1.2, ORE: 1.1}
NEW_RESOURCE_BONUS = 0.06
PORT_BONUS = 0.03
MAX_ROADS_TO_SPOT = 3


class Brain:
    def __init__(self, rng):
        self.rng = rng

    def choose(self, view, legal):
        raise NotImplementedError


class RandomBrain(Brain):
    def choose(self, view, legal):
        return self.rng.choice(legal)


@dataclass(frozen=True)
class Goal:
    kind: str  # "city", "settlement", "expand", "longest_road" or "dev_card"
    cost: Counter  # everything needed to finish it
    value: float  # roughly, victory points
    edge: tuple | None = None  # the next road, for goals that need one


class HeuristicBrain(Brain):
    """Saves for the goal with the best points per turn of waiting."""

    def choose(self, view, legal):
        if len(legal) == 1:
            return legal[0]
        if view.prompt == ActionPrompt.BUILD_INITIAL_SETTLEMENT:
            return max(legal, key=lambda a: self.spot_value(view, a.value))
        if view.prompt == ActionPrompt.BUILD_INITIAL_ROAD:
            return max(legal, key=lambda a: self.opening_road_value(view, a.value))
        if view.prompt == ActionPrompt.MOVE_ROBBER:
            return max(legal, key=lambda a: self.robber_value(view, *a.value))
        if view.prompt == ActionPrompt.DISCARD:
            return self.choose_discard(view, legal)
        if view.prompt == ActionPrompt.PLAY_TURN:
            return self.choose_turn(view, legal)
        return legal[0]  # player trades: always decline for now

    # ----- a normal turn

    def choose_turn(self, view, legal):
        by_type = {}
        for action in legal:
            by_type.setdefault(action.action_type, []).append(action)

        if AT.PLAY_KNIGHT_CARD in by_type:
            return by_type[AT.PLAY_KNIGHT_CARD][0]
        if AT.ROLL in by_type:
            return by_type[AT.ROLL][0]

        # Free roads from a Road Building card: nothing else is legal.
        if set(by_type) == {AT.BUILD_ROAD}:
            return self.choose_free_road(view, legal)

        if AT.BUILD_CITY in by_type:
            return max(
                by_type[AT.BUILD_CITY],
                key=lambda a: sum(view.map.node_production[a.value].values()),
            )
        if AT.BUILD_SETTLEMENT in by_type:
            return max(
                by_type[AT.BUILD_SETTLEMENT],
                key=lambda a: self.spot_value(view, a.value),
            )

        goal = self.best_goal(view)

        if AT.PLAY_ROAD_BUILDING in by_type and goal and goal.edge:
            return by_type[AT.PLAY_ROAD_BUILDING][0]
        if goal:
            lacking = missing(view.hand, goal.cost)
            for action in by_type.get(AT.PLAY_YEAR_OF_PLENTY, []):
                if lacking and not lacking - Counter(action.value):
                    return action
            monopoly = self.choose_monopoly(view, by_type.get(AT.PLAY_MONOPOLY, []))
            if monopoly:
                return monopoly

            if goal.edge:
                for action in by_type.get(AT.BUILD_ROAD, []):
                    if action.value == goal.edge:
                        return action

            trade = self.choose_trade(view, goal, by_type.get(AT.MARITIME_TRADE, []))
            if trade:
                return trade

        if AT.BUY_DEVELOPMENT_CARD in by_type:
            spare = Counter(view.hand) - (goal.cost if goal else Counter())
            too_many_cards = sum(view.hand.values()) > 7
            if (
                goal is None
                or goal.kind == "dev_card"
                or too_many_cards
                or not DEV_CARD_COST - spare
            ):
                return by_type[AT.BUY_DEVELOPMENT_CARD][0]

        return by_type[AT.END_TURN][0]

    def best_goal(self, view):
        income = self.income(view, view.color)
        goals = self.goals(view)
        if not goals:
            return None
        return max(goals, key=lambda g: g.value / (1 + wait(view.hand, g.cost, income)))

    def goals(self, view):
        goals = []
        mine = [n for n, (c, kind) in view.buildings.items() if c == view.color and kind == SETTLEMENT]
        if mine and view.cities_left:
            goals.append(Goal("city", CITY_COST, 1.3))

        if view.settlements_left:
            distance, first_edge = self.reachable(view)
            spots = [n for n in distance if self.is_open(view, n)]
            if any(distance[n] == 0 for n in spots):
                goals.append(Goal("settlement", SETTLEMENT_COST, 1.4))
            else:
                spots = [n for n in spots if distance[n] <= view.roads_left]
                if spots:
                    spot = max(spots, key=lambda n: self.spot_value(view, n) / (1 + distance[n]))
                    cost = SETTLEMENT_COST + times(ROAD_COST, distance[spot])
                    goals.append(Goal("expand", cost, 1.5, first_edge[spot]))

        if not view.has_longest_road:
            to_beat = max([4] + [o.road_length for o in view.opponents if o.has_longest_road])
            needed = to_beat + 1 - view.road_length
            if 0 < needed <= min(2, view.roads_left):
                edge = self.edge_that_lengthens_road(view)
                if edge:
                    goals.append(Goal("longest_road", times(ROAD_COST, needed), 2.0, edge))

        if view.dev_cards_left:
            goals.append(Goal("dev_card", DEV_CARD_COST, 0.5))
        return goals

    def choose_trade(self, view, goal, trades):
        lacking = missing(view.hand, goal.cost)
        best, best_score = None, 0
        for action in trades:
            *given, wanted = action.value
            given = [r for r in given if r is not None]
            spare = view.hand[given[0]] - goal.cost[given[0]]
            if lacking[wanted] and spare >= len(given):
                score = lacking[wanted] + spare / 10 - len(given) / 10
                if best is None or score > best_score:
                    best, best_score = action, score
        return best

    def choose_monopoly(self, view, plays):
        """Opponents' hands are hidden, so guess them from what they produce."""
        best, best_cards = None, 2.5
        for action in plays:
            expected = 0
            for opponent in view.opponents:
                income = self.income(view, opponent.color)
                total = sum(income.values())
                if total:
                    expected += opponent.cards * income[action.value] / total
            if expected > best_cards:
                best, best_cards = action, expected
        return best

    def choose_discard(self, view, legal):
        goal = self.best_goal(view)
        cost = goal.cost if goal else Counter()
        income = self.income(view, view.color)
        return max(
            legal,
            key=lambda a: (view.hand[a.value] - cost[a.value], income[a.value]),
        )

    def choose_free_road(self, view, legal):
        edges = {a.value: a for a in legal}
        with_edges = [g for g in self.goals(view) if g.edge in edges]
        if with_edges:
            return edges[max(with_edges, key=lambda g: g.value).edge]
        edge = self.edge_that_lengthens_road(view)
        return edges.get(edge, legal[0])

    # ----- judging the board

    def spot_value(self, view, node):
        production = view.map.node_production[node]
        have = self.income(view, view.color, ignore_robber=True)
        value = sum(p * RESOURCE_VALUE[r] for r, p in production.items())
        value += NEW_RESOURCE_BONUS * sum(1 for r in production if not have[r])
        if any(node in nodes for nodes in view.map.port_nodes.values()):
            value += PORT_BONUS
        return value

    def opening_road_value(self, view, edge):
        """Point the first road at the best spot two steps from the settlement."""
        settled = edge[0] if view.buildings.get(edge[0], (None,))[0] == view.color else edge[1]
        end = edge[1] if settled == edge[0] else edge[0]
        beyond = [n for n in view.neighbors[end] if n != settled and self.is_open(view, n)]
        return max((self.spot_value(view, n) for n in beyond), default=0)

    def robber_value(self, view, coordinate, victim):
        tile = view.map.land_tiles[coordinate]
        points = {o.color: o.points for o in view.opponents}
        chance = number_probability(tile.number) if tile.number else 0
        value = 0
        for node in tile.nodes.values():
            color, kind = view.buildings.get(node, (None, None))
            if color is None:
                continue
            blocked = chance * (2 if kind == CITY else 1)
            value += -2 * blocked if color == view.color else blocked * (1 + points[color] / 5)
        if victim is not None:
            value += 0.1 + points[victim] / 100
        return value

    def income(self, view, color, ignore_robber=False):
        """Expected cards per roll, by resource."""
        income = Counter()
        for coordinate, tile in view.map.land_tiles.items():
            if tile.resource is None:
                continue
            if coordinate == view.robber and not ignore_robber:
                continue
            for node in tile.nodes.values():
                owner, kind = view.buildings.get(node, (None, None))
                if owner == color:
                    income[tile.resource] += number_probability(tile.number) * (2 if kind == CITY else 1)
        return income

    def is_open(self, view, node):
        return node not in view.buildings and not any(
            n in view.buildings for n in view.neighbors[node]
        )

    def reachable(self, view):
        """Roads needed to reach each nearby node, and the first road to build."""
        mine = {n for n, (c, _) in view.buildings.items() if c == view.color}
        mine |= {n for edge, c in view.roads.items() if c == view.color for n in edge}
        distance = {n: 0 for n in sorted(mine)}
        first_edge = {}
        queue = list(distance)
        for node in queue:
            blocked = view.buildings.get(node, (view.color,))[0] != view.color
            if blocked or distance[node] == MAX_ROADS_TO_SPOT:
                continue
            for other in sorted(view.neighbors[node]):
                if other in distance or (node, other) in view.roads:
                    continue
                distance[other] = distance[node] + 1
                first_edge[other] = first_edge.get(node, tuple(sorted((node, other))))
                queue.append(other)
        return distance, first_edge

    def edge_that_lengthens_road(self, view):
        roads = {tuple(sorted(e)) for e, c in view.roads.items() if c == view.color}
        blocked = {n for n, (c, _) in view.buildings.items() if c != view.color}
        ends = {n for e in roads for n in e} - blocked
        best, best_length = None, longest_path(roads, blocked)
        for node in sorted(ends):
            for other in sorted(view.neighbors[node]):
                edge = tuple(sorted((node, other)))
                if edge in view.roads:
                    continue
                length = longest_path(roads | {edge}, blocked)
                if length > best_length:
                    best, best_length = edge, length
        return best


def times(cost, n):
    return Counter({r: amount * n for r, amount in cost.items()})


def missing(hand, cost):
    return cost - Counter(hand)


def wait(hand, cost, income):
    """Rough number of rolls until `cost` is affordable, trading 4:1 if needed."""
    total = sum(income.values())
    rolls = 0
    for resource, amount in missing(hand, cost).items():
        rate = max(income[resource], total / 4, 0.02)
        rolls = max(rolls, amount / rate)
    return rolls


def longest_path(roads, blocked):
    """Most roads in one unbroken line; lines can't pass through `blocked` nodes."""
    graph = {}
    for a, b in roads:
        graph.setdefault(a, []).append(b)
        graph.setdefault(b, []).append(a)

    def walk(node, used):
        if used and node in blocked:
            return 0
        best = 0
        for other in graph[node]:
            edge = (min(node, other), max(node, other))
            if edge not in used:
                best = max(best, 1 + walk(other, used | {edge}))
        return best

    return max((walk(node, frozenset()) for node in graph), default=0)
