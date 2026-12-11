"""Floor configuration and grid generation.

A floor is a WxH grid of rooms; every room connects to its orthogonal
neighbours. The start room sits on one edge and the stairs are placed as far
from it as possible. Every other room gets a random encounter type from the
encounter registry (see encounters.py).
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field

from .encounters import REGISTRY, random_encounter_key


@dataclass(frozen=True)
class FloorConfig:
    number: int
    turns: int          # turn timer before collapse
    width: int
    height: int
    has_boss: bool = True


# Hand-tuned early floors; deeper floors fall back to get_floor_config's formula.
FLOOR_CONFIGS: dict[int, FloorConfig] = {
    1: FloorConfig(1, turns=150, width=6, height=5),
    2: FloorConfig(2, turns=140, width=7, height=5),
    3: FloorConfig(3, turns=150, width=7, height=6),
}


def get_floor_config(number: int) -> FloorConfig:
    if number in FLOOR_CONFIGS:
        return FLOOR_CONFIGS[number]
    return FloorConfig(number, turns=140 + number * 5, width=8, height=6)


@dataclass
class Room:
    x: int
    y: int
    kind: str
    visited: bool = False
    seen: bool = False        # adjacent to a visited room -> shown on the map
    cleared: bool = False
    data: dict = field(default_factory=dict)

    @property
    def encounter(self):
        return REGISTRY[self.kind]


@dataclass
class Floor:
    config: FloorConfig
    rooms: list[list[Room]]
    start: tuple[int, int]
    stairs: tuple[int, int]

    @property
    def number(self) -> int:
        return self.config.number

    @property
    def width(self) -> int:
        return self.config.width

    @property
    def height(self) -> int:
        return self.config.height

    def in_bounds(self, x: int, y: int) -> bool:
        return 0 <= x < self.width and 0 <= y < self.height

    def room_at(self, x: int, y: int) -> Room:
        return self.rooms[y][x]

    def all_rooms(self):
        for row in self.rooms:
            yield from row

    def neighbours(self, x: int, y: int):
        for dx, dy in ((0, -1), (0, 1), (-1, 0), (1, 0)):
            if self.in_bounds(x + dx, y + dy):
                yield self.room_at(x + dx, y + dy)

    def reveal_around(self, x: int, y: int) -> None:
        self.room_at(x, y).seen = True
        for r in self.neighbours(x, y):
            r.seen = True

    @property
    def fully_explored(self) -> bool:
        return all(r.visited for r in self.all_rooms())

    @property
    def explored_count(self) -> int:
        return sum(r.visited for r in self.all_rooms())

    @property
    def room_count(self) -> int:
        return self.width * self.height


def generate_floor(config: FloorConfig, rng: random.Random) -> Floor:
    w, h = config.width, config.height
    start = (rng.randrange(w), h - 1)  # enter from the bottom edge
    # Stairs: random pick among the rooms farthest from the start.
    def dist(p):
        return abs(p[0] - start[0]) + abs(p[1] - start[1])
    cells = [(x, y) for y in range(h) for x in range(w)]
    far = max(dist(c) for c in cells)
    stairs = rng.choice([c for c in cells if dist(c) >= far - 1])

    rooms = [[Room(x, y, "empty") for x in range(w)] for y in range(h)]
    for x, y in cells:
        if (x, y) == start:
            rooms[y][x].kind = "start"
        elif (x, y) == stairs:
            rooms[y][x].kind = "stairs"
        else:
            rooms[y][x].kind = random_encounter_key(rng, config.number)

    # Boss: one room adjacent to the stairs, so it's optional but tempting.
    if config.has_boss:
        sx, sy = stairs
        options = [(sx + dx, sy + dy) for dx, dy in ((0, 1), (0, -1), (1, 0), (-1, 0))
                   if 0 <= sx + dx < w and 0 <= sy + dy < h and (sx + dx, sy + dy) != start]
        bx, by = rng.choice(options)
        rooms[by][bx].kind = "boss"

    # Guarantee at least one safe room away from the start.
    if not any(r.kind == "safe" for row in rooms for r in row):
        candidates = [r for row in rooms for r in row if r.kind in ("empty", "mob", "trap", "treasure")
                      and dist((r.x, r.y)) >= 2]
        if candidates:
            rng.choice(candidates).kind = "safe"

    floor = Floor(config, rooms, start, stairs)
    floor.room_at(*start).visited = True
    floor.room_at(*start).cleared = True
    floor.reveal_around(*start)
    return floor
