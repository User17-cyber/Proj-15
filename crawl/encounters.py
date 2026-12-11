"""Room encounter types and a registry for adding new ones.

To add a room type, subclass Encounter, give it a unique `key`, a map
`symbol`, a spawn `weight(floor)` (0 = never placed randomly) and implement
`on_enter`. Decorate the class with @register. The floor generator picks
random rooms from every registered type with a positive weight.
"""
from __future__ import annotations

import random
from dataclasses import dataclass
from typing import TYPE_CHECKING, Callable

from .items import random_consumable, random_equipment
from .mobs import floor_scale, spawn_boss, spawn_mimic, spawn_mob

if TYPE_CHECKING:
    from .floor import Room
    from .game import Game


class Encounter:
    key = "empty"
    name = "Empty Room"
    symbol = "·"
    style = "grey50"
    cleared_symbol: str | None = "·"  # symbol once cleared (None = keep symbol)
    base_weight = 0

    def weight(self, floor_num: int) -> int:
        return self.base_weight

    def on_enter(self, game: "Game", room: "Room") -> None:
        pass

    def describe(self, game: "Game", room: "Room") -> str:
        return "Nothing here but dust and the faint smell of a previous crawler."

    def map_symbol(self, room: "Room") -> tuple[str, str]:
        if room.cleared and self.cleared_symbol is not None:
            return self.cleared_symbol, "grey50"
        return self.symbol, self.style


REGISTRY: dict[str, Encounter] = {}


def register(cls: type[Encounter]) -> type[Encounter]:
    REGISTRY[cls.key] = cls()
    return cls


def random_encounter_key(rng: random.Random, floor_num: int) -> str:
    pool = [(k, e.weight(floor_num)) for k, e in REGISTRY.items() if e.weight(floor_num) > 0]
    return rng.choices([k for k, _ in pool], weights=[w for _, w in pool])[0]


# --------------------------------------------------------------------------

@register
class EmptyRoom(Encounter):
    key = "empty"
    base_weight = 22


@register
class StartRoom(Encounter):
    key = "start"
    name = "Entry Point"
    symbol = "E"
    style = "cyan"
    cleared_symbol = None

    def describe(self, game, room):
        return "Where you arrived. The hole you fell through has helpfully sealed itself."


@register
class MobRoom(Encounter):
    key = "mob"
    name = "Monster Room"
    symbol = "M"
    style = "bold red"
    base_weight = 34

    def weight(self, floor_num):
        return self.base_weight + 2 * (floor_num - 1)

    def on_enter(self, game, room):
        if room.cleared:
            return
        mob = room.data.get("mob") or spawn_mob(game.floor_num, game.rng)
        room.data["mob"] = mob  # persists if you flee
        game.narrator.say("enter_mob", mob=mob.name, flavor=mob.flavor)
        game.start_combat(mob, room)

    def describe(self, game, room):
        if room.cleared:
            return "Bits of a former monster. The cleaning crew is not coming."
        return "Something hostile lives here."


@register
class BossRoom(MobRoom):
    key = "boss"
    name = "Boss Room"
    symbol = "B"
    style = "bold bright_red"
    base_weight = 0

    def weight(self, floor_num):
        return 0  # placed explicitly by the floor generator

    def on_enter(self, game, room):
        if room.cleared:
            return
        mob = room.data.get("mob") or spawn_boss(game.floor_num, game.rng)
        room.data["mob"] = mob
        game.narrator.say("enter_boss", mob=mob.name, flavor=mob.flavor)
        game.viewers.hype(30, 0.08)
        game.start_combat(mob, room)

    def describe(self, game, room):
        if room.cleared:
            return "The boss's throne room. You could sit in the chair. You won't."
        return "A big door with a bigger skull on it. Subtle."


@dataclass(frozen=True)
class Trap:
    name: str
    difficulty: float                      # subtracted from dodge chance
    effect: Callable[["Game", float], str]  # (game, scale) -> log message


def _spikes(game, scale):
    dmg = game.player.take_damage(round(game.rng.randint(4, 8) * scale))
    return f"Spikes punch through your feet for {dmg} damage."


def _gas(game, scale):
    drain = min(game.player.mana, round(6 * scale))
    game.player.mana -= drain
    dmg = game.player.take_damage(round(2 * scale))
    return f"Confusion gas! You lose {drain} Mana and {dmg} HP."


def _pit(game, scale):
    game.lose_turns(6)
    dmg = game.player.take_damage(round(3 * scale))
    return f"You fall into a pit and spend 6 turns climbing out. {dmg} damage."


def _banana(game, scale):
    dmg = game.player.take_damage(2)
    gain = game.viewers.hype(20, 0.08)
    return f"A banana peel. You eat it in a full slapstick spin for {dmg} damage. +{gain} viewers."


def _alarm(game, scale):
    mob = spawn_mob(game.floor_num, game.rng)
    game.pending_ambush = mob
    return f"An alarm blares. A {mob.name} arrives to investigate."


TRAPS = [
    Trap("Spike Plate", 0.0, _spikes),
    Trap("Confusion Gas Vent", 0.05, _gas),
    Trap("Concealed Pit", 0.1, _pit),
    Trap("Comedic Banana Peel", 0.15, _banana),
    Trap("Silent Alarm", 0.0, _alarm),
]


@register
class TrapRoom(Encounter):
    key = "trap"
    name = "Trapped Room"
    symbol = "T"
    style = "bold yellow"
    base_weight = 16

    def on_enter(self, game, room):
        if room.cleared:
            return
        room.cleared = True
        trap = game.rng.choice(TRAPS)
        dodge = min(0.85, 0.2 + game.player.stat("dexterity") * 0.03 - trap.difficulty)
        if game.rng.random() < dodge:
            game.narrator.say("trap_dodged", trap=trap.name)
            game.bus.emit("trap_dodged", trap=trap.name)
            return
        msg = trap.effect(game, floor_scale(game.floor_num))
        game.narrator.say("trap", trap=trap.name)
        game.log.bad(msg)
        game.viewers.hype(5, 0.02)
        game.bus.emit("trap_triggered", trap=trap.name)
        if not game.player.alive:
            game.kill_player(f"a {trap.name}")
        elif getattr(game, "pending_ambush", None):
            mob, game.pending_ambush = game.pending_ambush, None
            game.start_combat(mob, room)

    def describe(self, game, room):
        return "Suspicious floor tiles. Already sprung." if room.cleared else "This room feels... clicky."


@register
class SafeRoom(Encounter):
    key = "safe"
    name = "Safe Room"
    symbol = "S"
    style = "bold green"
    cleared_symbol = None
    base_weight = 7

    def on_enter(self, game, room):
        game.narrator.say("safe_room")

    def describe(self, game, room):
        return ("A Safe Room: a dented vending machine, a couch with a suspicious stain, and "
                "no monsters. 'r' rest (5 turns) · 'buy' to shop.")


@register
class TreasureRoom(Encounter):
    key = "treasure"
    name = "Treasure Room"
    symbol = "$"
    style = "bold gold1"
    base_weight = 12
    MIMIC_CHANCE = 0.15

    def on_enter(self, game, room):
        if room.cleared:
            return
        lurking = room.data.get("mob")
        if lurking and lurking.alive:  # you fled from the mimic earlier
            game.log.bad(f"The {lurking.name} is still here. It remembers you.")
            game.start_combat(lurking, room)
            return
        if not room.data.get("mimic_checked") and game.rng.random() < self.MIMIC_CHANCE:
            room.data["mimic_checked"] = True
            mob = spawn_mimic(game.floor_num, game.rng)
            room.data["mob"] = mob
            game.narrator.say("mimic")
            game.start_combat(mob, room)
            return
        room.data["mimic_checked"] = True
        room.cleared = True
        game.narrator.say("treasure")
        gold = game.rng.randint(5, 15) * game.floor_num
        game.player.gold += gold
        game.log.loot(f"You find {gold} gold.")
        item = (random_equipment(game.rng, game.floor_num) if game.rng.random() < 0.5
                else random_consumable(game.rng))
        game.give_item(item)

    def describe(self, game, room):
        return "An emptied chest. You checked under it twice." if room.cleared else "There's a chest!"


@register
class StairsRoom(Encounter):
    key = "stairs"
    name = "Stairwell"
    symbol = ">"
    style = "bold bright_cyan"
    cleared_symbol = None

    def on_enter(self, game, room):
        game.narrator.say("stairs")

    def describe(self, game, room):
        return "Stairs leading down. 'd' to descend to the next floor."
