"""Game state and command handling. No rendering happens here (see ui.py),
which keeps the engine testable headlessly: create Game(seed=...) and feed
strings to Game.handle().
"""
from __future__ import annotations

import random
from collections import defaultdict
from dataclasses import dataclass
from typing import Callable

from .achievements import AchievementTracker
from .classes import class_selection_hook
from .combat import Combat
from .events import EventBus
from .floor import Floor, Room, generate_floor, get_floor_config
from .items import Item, make_consumable, make_equipment, random_consumable
from .log import GameLog
from .lootbox import open_lootbox
from .mobs import Mob
from .narrator import Narrator
from .player import STAT_ABBR, Player
from .viewers import DEAD_AIR_TURNS, ViewerMeter

DIRECTIONS = {
    "n": (0, -1), "north": (0, -1), "s": (0, 1), "south": (0, 1),
    "e": (1, 0), "east": (1, 0), "w": (-1, 0), "west": (-1, 0),
}
TIMER_WARNINGS = (50, 25, 10, 5)
REST_TURNS = 5
# (consumable key, base price) sold in safe rooms
SHOP = [("health_potion", 15), ("mana_potion", 15), ("molotov", 20), ("smoke_bomb", 25), ("time_crystal", 40)]


@dataclass(frozen=True)
class Command:
    names: tuple[str, ...]
    usage: str
    help: str
    modes: tuple[str, ...]   # game states in which the command is allowed
    handler: Callable[["Game", list[str]], int]  # returns turns consumed


class Game:
    def __init__(self, seed: int | None = None, player_name: str = "Crawler") -> None:
        self.seed = seed if seed is not None else random.randrange(1_000_000)
        self.rng = random.Random(self.seed)
        self.bus = EventBus()
        self.log = GameLog()
        self.narrator = Narrator(self.log, self.rng)
        self.player = Player(player_name)
        self.viewers = ViewerMeter(self.bus)
        self.viewers.charisma_fn = lambda: self.player.stat("charisma")
        self.achievements = AchievementTracker(self)

        self.state = "explore"   # explore | combat | dead | quit  (future: class_select)
        self.overlay: str | None = None  # "help" | "achievements" | "shop" — shown in place of the map
        self.combat: Combat | None = None
        self.pending_ambush: Mob | None = None
        self.floor: Floor
        self.floor_num = 0
        self.turns_left = 0
        self.turns_total = 0
        self.total_turns = 0
        self.prev_pos: tuple[int, int] = (0, 0)
        self.death_cause = ""
        self._explored_floors: set[int] = set()
        self._warned: set[int] = set()

        # Per-floor hooks run on arrival: {floor_number: [fn(game), ...]}
        self.floor_hooks: dict[int, list[Callable[[Game], None]]] = defaultdict(list)
        self.floor_hooks[3].append(class_selection_hook)

        self.bus.subscribe("viewer_milestone", self._on_viewer_milestone)

        # Starter kit
        self.player.equipment.equip(make_equipment("weapon", 0))  # Rusty Shiv
        self.player.clamp()
        self.player.hp = self.player.max_hp
        for key in ("health_potion", "health_potion", "smoke_bomb"):
            self.player.inventory.add(make_consumable(key))

        self.narrator.say("intro", name=self.player.name)
        self.start_floor(1)

    # ==================================================================
    # Floors & time
    # ==================================================================
    def start_floor(self, number: int) -> None:
        self.floor_num = number
        config = get_floor_config(number)
        self.floor = generate_floor(config, self.rng)
        self.player.x, self.player.y = self.floor.start
        self.prev_pos = self.floor.start
        self.turns_left = self.turns_total = config.turns
        self._warned = set()
        self.narrator.say("floor_start", floor=number, turns=config.turns)
        self.bus.emit("floor_started", floor=number)
        for hook in self.floor_hooks.get(number, ()):
            hook(self)

    def advance_time(self, turns: int) -> None:
        if turns <= 0 or self.state in ("dead", "quit"):
            return
        self.turns_left -= turns
        self.total_turns += turns
        was_quiet = self.viewers.quiet_turns
        self.viewers.tick(turns)
        if was_quiet < DEAD_AIR_TURNS <= self.viewers.quiet_turns:
            self.narrator.say("dead_air")
        for c in self.player.companions:
            c.on_turn(self)
        for w in TIMER_WARNINGS:
            if self.turns_left <= w and w not in self._warned and self.turns_left > 0:
                self._warned.add(w)
                self.narrator.say("timer_warning", turns=self.turns_left)
        if self.turns_left <= 0:
            self.turns_left = 0
            self.narrator.say("collapse")
            self.kill_player("the floor collapsing")

    def lose_turns(self, n: int) -> None:
        """Penalty time from traps etc. (applied on top of the action's own cost)."""
        self.advance_time(n)

    @property
    def current_room(self) -> Room:
        return self.floor.room_at(self.player.x, self.player.y)

    # ==================================================================
    # Combat glue
    # ==================================================================
    def start_combat(self, mob: Mob, room: Room) -> None:
        if self.state == "dead":
            return
        self.combat = Combat(self, mob, room)
        self.state = "combat"

    def end_combat(self, fled: bool = False) -> None:
        self.combat = None
        if self.state == "dead":
            return
        self.state = "explore"
        if fled and self.prev_pos != (self.player.x, self.player.y):
            self.player.x, self.player.y = self.prev_pos
            self.log.info("You scramble back to the previous room.")

    def kill_player(self, cause: str) -> None:
        if self.state == "dead":
            return
        self.player.hp = 0
        self.state = "dead"
        self.death_cause = cause
        self.combat = None
        self.narrator.say("death", name=self.player.name, floor=self.floor_num, cause=cause)

    @property
    def score(self) -> int:
        return (self.floor_num * 1000 + self.achievements.stats["mob_killed"] * 50
                + self.viewers.peak // 10 + len(self.achievements.unlocked) * 200 + self.player.gold)

    # ==================================================================
    # Items
    # ==================================================================
    def give_item(self, item: Item) -> bool:
        if self.player.inventory.add(item):
            self.log.add(f"Obtained: {item.name}" + (f" ({item.summary()})" if item.bonuses else ""), item.style)
            self.bus.emit("item_gained", item=item)
            return True
        self.narrator.say("inventory_full", item=item.name)
        return False

    def _on_viewer_milestone(self, event: str, data: dict) -> None:
        gift = random_consumable(self.rng)
        self.narrator.say("viewer_milestone", count=f"{data['milestone']:,}", gift=gift.name)
        self.give_item(gift)

    # ==================================================================
    # Command dispatch
    # ==================================================================
    def handle(self, raw: str) -> int:
        """Run one command line. Returns turns consumed."""
        parts = raw.strip().lower().split()
        if not parts or self.state in ("dead", "quit"):
            return 0
        verb, args = parts[0], parts[1:]
        # Movement shortcuts are the most common commands.
        if verb in DIRECTIONS:
            verb, args = "go", [verb]
        cmd = COMMAND_INDEX.get(verb)
        if cmd is None:
            self.log.bad(f"Unknown command '{verb}'. Type 'h' for help.")
            return 0
        if self.state not in cmd.modes:
            self.log.bad(f"You can't '{verb}' right now ({self.state}).")
            return 0
        self.overlay = None
        turns = cmd.handler(self, args)
        self.advance_time(turns)
        if self.player.alive and self.floor_num not in self._explored_floors and self.floor.fully_explored:
            self._explored_floors.add(self.floor_num)
            self.bus.emit("floor_fully_explored", floor=self.floor_num)
        return turns

    def _arg_number(self, args: list[str]) -> int | None:
        if args and args[0].isdigit():
            return int(args[0])
        self.log.bad("That command needs an item number, e.g. 'u 1'.")
        return None

    # ---- exploration -------------------------------------------------
    def cmd_go(self, args: list[str]) -> int:
        dx, dy = DIRECTIONS[args[0]]
        nx, ny = self.player.x + dx, self.player.y + dy
        if not self.floor.in_bounds(nx, ny):
            self.log.info("A solid wall. The dungeon is big, but not infinite.")
            return 0
        self.prev_pos = (self.player.x, self.player.y)
        self.player.x, self.player.y = nx, ny
        room = self.current_room
        first_visit = not room.visited
        room.visited = True
        self.floor.reveal_around(nx, ny)
        if first_visit:
            self.bus.emit("room_explored", kind=room.kind)
            self.log.add(f"You enter: {room.encounter.name}.", "bold white")
        room.encounter.on_enter(self, room)
        for c in self.player.companions:
            c.on_room_enter(self, room)
        return 1

    def cmd_look(self, args: list[str]) -> int:
        room = self.current_room
        self.log.info(room.encounter.describe(self, room))
        return 0

    def cmd_rest(self, args: list[str]) -> int:
        if self.current_room.kind != "safe":
            self.log.bad("You can only rest in a Safe Room. Monsters don't respect nap time.")
            return 0
        self.player.hp = self.player.max_hp
        self.player.mana = self.player.max_mana
        self.narrator.say("rest")
        self.viewers.bleed(0.08)
        return REST_TURNS

    def shop_price(self, base: int) -> int:
        discount = min(0.3, self.player.stat("charisma") * 0.02)
        return max(1, round(base * (1 - discount)))

    def cmd_buy(self, args: list[str]) -> int:
        if self.current_room.kind != "safe":
            self.log.bad("No vending machine here. Find a Safe Room.")
            return 0
        if not args:
            self.overlay = "shop"
            self.narrator.say("shop")
            return 0
        n = self._arg_number(args)
        if n is None or not 1 <= n <= len(SHOP):
            self.log.bad(f"Pick an item from 1 to {len(SHOP)}.")
            return 0
        key, base = SHOP[n - 1]
        price = self.shop_price(base)
        if self.player.gold < price:
            self.log.bad(f"You need {price} gold. You have {self.player.gold}. Poverty is not content.")
            return 0
        if self.player.inventory.full:
            self.log.bad("Your inventory is full.")
            return 0
        self.player.gold -= price
        self.give_item(make_consumable(key))
        self.overlay = "shop"
        return 0

    def cmd_descend(self, args: list[str]) -> int:
        if self.current_room.kind != "stairs":
            self.log.bad("There are no stairs here. Find the '>' on the map.")
            return 0
        self.bus.emit("descended", floor=self.floor_num, turns_left=self.turns_left, turns_total=self.turns_total)
        self.narrator.say("descend", floor=self.floor_num + 1)
        self.viewers.hype(40 * self.floor_num, 0.05)
        self.start_floor(self.floor_num + 1)
        return 0

    # ---- combat ------------------------------------------------------
    def cmd_attack(self, args: list[str]) -> int:
        return self.combat.attack()

    def cmd_cast(self, args: list[str]) -> int:
        return self.combat.cast()

    def cmd_flee(self, args: list[str]) -> int:
        return self.combat.flee()

    # ---- inventory ---------------------------------------------------
    def cmd_use(self, args: list[str]) -> int:
        n = self._arg_number(args)
        if n is None:
            return 0
        item = self.player.inventory.get(n)
        if item is None:
            self.log.bad(f"No item #{n}.")
            return 0
        if item.kind == "lootbox":
            return self.cmd_open(args)
        if item.slot:
            return self.cmd_equip(args)
        return self.use_consumable(item)

    def use_consumable(self, item: Item) -> int:
        p, in_combat = self.player, self.state == "combat"
        if item.effect == "heal":
            self.log.good(f"You drink the {item.name}: +{p.heal(item.power)} HP.")
        elif item.effect == "mana":
            self.log.good(f"You drink the {item.name}: +{p.restore_mana(item.power)} Mana.")
        elif item.effect == "time":
            self.turns_left += item.power
            self.log.good(f"The {item.name} shatters. +{item.power} turns on the floor timer.")
        elif item.effect == "damage":
            if not in_combat:
                self.log.bad("Save that for a fight.")
                return 0
            self.combat.mob.hp -= item.power
            self.log.add(f"You throw {item.name} for {item.power} damage!", "orange1")
            self.viewers.hype(5, 0.02)
        elif item.effect == "escape":
            if not in_combat:
                self.log.bad("Nothing to escape from. Yet.")
                return 0
            if self.combat.mob.boss:
                self.log.bad("Bosses lock the doors. The smoke just makes you cough.")
                return 0
            p.inventory.remove(item)
            return self.combat.flee(guaranteed=True)
        else:
            self.log.bad(f"You can't figure out how to use {item.name}.")
            return 0
        p.inventory.remove(item)
        if in_combat:
            return self.combat.after_item()
        return 1

    def cmd_equip(self, args: list[str]) -> int:
        if self.state == "combat":
            self.log.bad("No outfit changes mid-fight.")
            return 0
        n = self._arg_number(args)
        if n is None:
            return 0
        item = self.player.inventory.get(n)
        if item is None or item.slot is None:
            self.log.bad("That isn't something you can equip.")
            return 0
        self.player.inventory.remove(item)
        previous = self.player.equipment.equip(item)
        if previous:
            self.player.inventory.add(previous)  # always room: we just freed a slot
            self.log.info(f"You unequip {previous.name}.")
        self.player.clamp()
        self.narrator.say("equip", item=item.name)
        self.bus.emit("item_equipped", item=item)
        return 1

    def cmd_unequip(self, args: list[str]) -> int:
        slot = args[0] if args else ""
        if slot not in self.player.equipment.slots or not self.player.equipment.slots[slot]:
            self.log.bad("Usage: 'uneq weapon|armor|trinket' (and something must be in it).")
            return 0
        if self.player.inventory.full:
            self.log.bad("No room in your bag.")
            return 0
        item = self.player.equipment.unequip(slot)
        self.player.inventory.add(item)
        self.player.clamp()
        self.log.info(f"You unequip {item.name}.")
        return 0

    def cmd_open(self, args: list[str]) -> int:
        n = self._arg_number(args)
        if n is None:
            return 0
        item = self.player.inventory.get(n)
        if item is None or item.kind != "lootbox":
            self.log.bad("That's not a loot box.")
            return 0
        self.player.inventory.remove(item)
        items, gold = open_lootbox(item.tier, self.rng, self.floor_num, self.player.stat("charisma"))
        self.player.gold += gold
        contents = ", ".join([i.name for i in items] + [f"{gold} gold"])
        self.narrator.say("lootbox", tier=item.tier, contents=contents)
        for i in items:
            self.give_item(i)
        self.viewers.hype({"Bronze": 4, "Silver": 12, "Gold": 40}.get(item.tier, 4), 0.01)
        self.bus.emit("lootbox_opened", tier=item.tier)
        return 0

    def cmd_drop(self, args: list[str]) -> int:
        n = self._arg_number(args)
        if n is None:
            return 0
        item = self.player.inventory.get(n)
        if item is None:
            self.log.bad(f"No item #{n}.")
            return 0
        self.player.inventory.remove(item)
        self.log.info(f"You drop the {item.name}. Littering is a crime, technically.")
        return 0

    def cmd_level(self, args: list[str]) -> int:
        if not args or STAT_ABBR.get(args[0], args[0]) not in self.player.base_stats:
            self.log.bad("Usage: 'lv str|dex|int|cha'.")
            return 0
        if not self.player.spend_point(args[0]):
            self.log.bad("No unspent stat points.")
            return 0
        stat = STAT_ABBR.get(args[0], args[0])
        self.log.good(f"{stat.title()} is now {self.player.base_stats[stat]}. "
                      f"({self.player.unspent_points} points left)")
        return 0

    # ---- meta --------------------------------------------------------
    def cmd_help(self, args: list[str]) -> int:
        self.overlay = "help"
        return 0

    def cmd_achievements(self, args: list[str]) -> int:
        self.overlay = "achievements"
        return 0

    def cmd_quit(self, args: list[str]) -> int:
        self.state = "quit"
        return 0


EXPLORE, COMBAT = ("explore",), ("combat",)
BOTH = ("explore", "combat")

COMMANDS: list[Command] = [
    Command(("go",), "n/s/e/w", "Move north / south / east / west (1 turn)", EXPLORE, Game.cmd_go),
    Command(("look", "l"), "l", "Describe the current room", BOTH, Game.cmd_look),
    Command(("rest", "r"), "r", f"Rest in a Safe Room: full HP/Mana ({REST_TURNS} turns)", EXPLORE, Game.cmd_rest),
    Command(("buy",), "buy [n]", "Safe Room vending machine", EXPLORE, Game.cmd_buy),
    Command(("descend", "d", ">"), "d", "Take the stairs down", EXPLORE, Game.cmd_descend),
    Command(("attack", "a"), "a", "Attack (STR, DEX for hit/crit)", COMBAT, Game.cmd_attack),
    Command(("cast", "c"), "c", "Arcane Bolt: INT damage, ignores armor (6 Mana)", COMBAT, Game.cmd_cast),
    Command(("flee", "f"), "f", "Try to run back to the previous room (DEX)", COMBAT, Game.cmd_flee),
    Command(("use", "u"), "u N", "Use / equip / open inventory item N", BOTH, Game.cmd_use),
    Command(("equip", "eq"), "eq N", "Equip item N (1 turn)", EXPLORE, Game.cmd_equip),
    Command(("unequip", "uneq"), "uneq SLOT", "Unequip weapon / armor / trinket", EXPLORE, Game.cmd_unequip),
    Command(("open", "o"), "o N", "Open loot box N (free action)", BOTH, Game.cmd_open),
    Command(("drop", "x"), "x N", "Drop item N", BOTH, Game.cmd_drop),
    Command(("lv", "level"), "lv STAT", "Spend a stat point: str / dex / int / cha", BOTH, Game.cmd_level),
    Command(("ach", "achievements"), "ach", "Show achievements", BOTH, Game.cmd_achievements),
    Command(("help", "h", "?"), "h", "Show this help", BOTH, Game.cmd_help),
    Command(("quit", "q"), "q", "Quit", BOTH, Game.cmd_quit),
]
COMMAND_INDEX: dict[str, Command] = {name: c for c in COMMANDS for name in c.names}
