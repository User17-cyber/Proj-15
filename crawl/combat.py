"""Turn-based combat between the crawler and a single mob.

Each player action returns the number of turns it consumed (0 = invalid,
nothing happened). After a valid action the mob, and any companions, act.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from .items import random_consumable, random_equipment
from .lootbox import make_lootbox

if TYPE_CHECKING:
    from .floor import Room
    from .game import Game
    from .mobs import Mob

SPELL_NAME = "Arcane Bolt"
SPELL_COST = 6


class Combat:
    def __init__(self, game: "Game", mob: "Mob", room: "Room") -> None:
        self.game = game
        self.mob = mob
        self.room = room
        self.rounds = 0
        self.over = False

    # ---- helpers -------------------------------------------------------
    @property
    def rng(self):
        return self.game.rng

    @property
    def player(self):
        return self.game.player

    def hit_chance(self) -> float:
        return max(0.4, min(0.95, 0.75 + self.player.stat("dexterity") * 0.015 - self.mob.defense * 0.01))

    def crit_chance(self) -> float:
        return min(0.4, 0.05 + self.player.stat("dexterity") * 0.01)

    def dodge_chance(self) -> float:
        return min(0.5, 0.03 + self.player.stat("dexterity") * 0.015)

    def flee_chance(self) -> float:
        base = 0.3 + self.player.stat("dexterity") * 0.03
        return min(0.85, base * (0.4 if self.mob.boss else 1.0))

    # ---- player actions ------------------------------------------------
    def attack(self) -> int:
        g = self.game
        if self.rng.random() > self.hit_chance():
            g.narrator.say("player_miss", mob=self.mob.name)
        else:
            dmg = max(1, self.rng.randint(1, 4) + self.player.attack_power - self.mob.defense // 2)
            if self.rng.random() < self.crit_chance():
                dmg *= 2
                g.narrator.say("crit")
                g.viewers.hype(3, 0.015)
                g.bus.emit("crit", damage=dmg)
            self.mob.hp -= dmg
            g.log.info(f"You hit the {self.mob.name} for {dmg}.")
        return self._end_player_turn()

    def cast(self) -> int:
        g = self.game
        if self.player.mana < SPELL_COST:
            g.log.bad(f"Not enough Mana for {SPELL_NAME} ({SPELL_COST} needed).")
            return 0
        self.player.mana -= SPELL_COST
        dmg = round(self.player.stat("intelligence") * 1.5) + self.rng.randint(2, 6)
        self.mob.hp -= dmg
        g.log.add(f"{SPELL_NAME} sears the {self.mob.name} for {dmg} (ignores armor).", "cyan")
        g.viewers.hype(2, 0.005)
        return self._end_player_turn()

    def flee(self, guaranteed: bool = False) -> int:
        g = self.game
        if guaranteed or self.rng.random() < self.flee_chance():
            g.narrator.say("flee_ok")
            g.viewers.bleed(0.05)
            g.bus.emit("fled", mob=self.mob.name)
            self.over = True
            g.end_combat(fled=True)
            return 1
        g.narrator.say("flee_fail", mob=self.mob.name)
        self._mob_turn()
        return 1

    def after_item(self) -> int:
        """Called after the player used an item in combat."""
        return self._end_player_turn()

    # ---- resolution ----------------------------------------------------
    def _end_player_turn(self) -> int:
        self.rounds += 1
        if not self.mob.alive:
            self._victory()
            return 1
        for c in self.player.companions:
            c.on_combat_turn(self.game, self)
        if not self.mob.alive:
            self._victory()
            return 1
        self._mob_turn()
        return 1

    def _mob_turn(self) -> None:
        g = self.game
        if self.rng.random() < self.dodge_chance():
            g.log.good(f"You dodge the {self.mob.name}'s attack.")
            if self.rng.random() < 0.3:
                g.narrator.say("dodge")
            return
        dmg = max(1, self.mob.attack + self.rng.randint(-1, 2) - self.player.defense)
        was_above = self.player.hp_pct > 0.25
        self.player.take_damage(dmg)
        g.log.bad(f"The {self.mob.name} hits you for {dmg}.")
        if not self.player.alive:
            self.over = True
            g.kill_player(f"a {self.mob.name}")
        elif was_above and self.player.hp_pct <= 0.25:
            g.narrator.say("low_hp")
            g.viewers.hype(15, 0.06)

    def _victory(self) -> None:
        g, mob, p = self.game, self.mob, self.player
        self.over = True
        self.room.cleared = True
        hp_pct = p.hp_pct  # before any level-up heal
        if mob.boss:
            g.narrator.say("boss_kill", mob=mob.name)
            g.viewers.hype(150 * g.floor_num, 0.25)
        else:
            g.narrator.say("kill", mob=mob.name)
            g.viewers.hype(12 * g.floor_num, 0.04)
        p.gold += mob.gold
        g.log.loot(f"+{mob.xp} XP, +{mob.gold} gold.")
        # Drops
        if mob.boss:
            g.give_item(random_equipment(g.rng, g.floor_num, rarity_weights={"Uncommon": 30, "Rare": 50, "Epic": 20}))
            g.give_item(make_lootbox("Silver"))
        else:
            if g.rng.random() < 0.3:
                g.give_item(random_consumable(g.rng))
            if g.rng.random() < 0.12:
                g.give_item(random_equipment(g.rng, g.floor_num))
        levels = p.gain_xp(mob.xp)
        if levels:
            g.narrator.say("level_up", level=p.level, points=p.unspent_points)
            g.viewers.hype(10, 0.02)
        g.bus.emit("mob_killed", mob=mob.name, boss=mob.boss)
        g.bus.emit("combat_won", hp_pct=hp_pct, rounds=self.rounds)
        g.end_combat()
