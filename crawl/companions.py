"""Companion system — EXTENSION POINT.

Game already calls these hooks on every Companion in player.companions:
  * on_turn(game)                 -> after time advances
  * on_room_enter(game, room)     -> after the player enters a room
  * on_combat_turn(game, combat)  -> each round, before the mob acts

Subclass Companion and append an instance to game.player.companions to add one.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .combat import Combat
    from .floor import Room
    from .game import Game


class Companion:
    name = "Companion"

    def __init__(self, max_hp: int = 20) -> None:
        self.max_hp = max_hp
        self.hp = max_hp
        self.loyalty = 50

    @property
    def alive(self) -> bool:
        return self.hp > 0

    def on_turn(self, game: "Game") -> None:
        pass

    def on_room_enter(self, game: "Game", room: "Room") -> None:
        pass

    def on_combat_turn(self, game: "Game", combat: "Combat") -> None:
        pass


class ExampleBiteyCompanion(Companion):
    """Reference implementation; not given to the player yet."""

    name = "Gerald the Feral Hamster"

    def on_combat_turn(self, game, combat):
        if self.alive and game.rng.random() < 0.5:
            dmg = game.rng.randint(1, 3)
            combat.mob.hp -= dmg
            game.log.info(f"{self.name} bites the {combat.mob.name} for {dmg}.")
