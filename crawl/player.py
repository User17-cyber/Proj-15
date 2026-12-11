"""The crawler: stats, derived values, leveling."""
from __future__ import annotations

from typing import TYPE_CHECKING

from .items import Equipment, Inventory

if TYPE_CHECKING:
    from .classes import PlayerClass
    from .companions import Companion

STAT_NAMES = ("strength", "dexterity", "intelligence", "charisma")
STAT_ABBR = {"str": "strength", "dex": "dexterity", "int": "intelligence", "cha": "charisma"}
POINTS_PER_LEVEL = 2


class Player:
    def __init__(self, name: str = "Crawler") -> None:
        self.name = name
        self.base_stats: dict[str, int] = {s: 5 for s in STAT_NAMES}
        self.level = 1
        self.xp = 0
        self.gold = 0
        self.unspent_points = 0
        self.inventory = Inventory(capacity=12)
        self.equipment = Equipment()
        # Extension points for the next milestones:
        self.player_class: PlayerClass | None = None  # chosen on Floor 3
        self.companions: list[Companion] = []
        self.x = 0
        self.y = 0
        self.hp = self.max_hp
        self.mana = self.max_mana

    # ---- stats ---------------------------------------------------------
    def stat(self, name: str) -> int:
        value = self.base_stats[name] + self.equipment.bonus(name)
        if self.player_class:
            value += self.player_class.stat_bonuses.get(name, 0)
        return max(0, value)

    @property
    def max_hp(self) -> int:
        return 20 + 3 * self.stat("strength") + 5 * (self.level - 1) + self.equipment.bonus("max_hp")

    @property
    def max_mana(self) -> int:
        return 5 + 2 * self.stat("intelligence") + self.equipment.bonus("max_mana")

    @property
    def attack_power(self) -> int:
        return self.stat("strength") // 2 + self.equipment.bonus("attack")

    @property
    def defense(self) -> int:
        return self.equipment.bonus("defense") + self.stat("dexterity") // 5

    @property
    def xp_to_next(self) -> int:
        return 20 * self.level

    @property
    def alive(self) -> bool:
        return self.hp > 0

    @property
    def hp_pct(self) -> float:
        return self.hp / self.max_hp if self.max_hp else 0.0

    # ---- mutation ------------------------------------------------------
    def clamp(self) -> None:
        """Keep HP/Mana within maxima (call after equipment changes)."""
        self.hp = min(self.hp, self.max_hp)
        self.mana = min(self.mana, self.max_mana)

    def heal(self, amount: int) -> int:
        before = self.hp
        self.hp = min(self.max_hp, self.hp + amount)
        return self.hp - before

    def restore_mana(self, amount: int) -> int:
        before = self.mana
        self.mana = min(self.max_mana, self.mana + amount)
        return self.mana - before

    def take_damage(self, amount: int) -> int:
        amount = max(0, amount)
        self.hp = max(0, self.hp - amount)
        return amount

    def gain_xp(self, amount: int) -> int:
        """Add XP; returns the number of levels gained (each fully heals)."""
        self.xp += amount
        levels = 0
        while self.xp >= self.xp_to_next:
            self.xp -= self.xp_to_next
            self.level += 1
            self.unspent_points += POINTS_PER_LEVEL
            levels += 1
        if levels:
            self.hp = self.max_hp
            self.mana = self.max_mana
        return levels

    def spend_point(self, stat: str) -> bool:
        stat = STAT_ABBR.get(stat, stat)
        if stat not in self.base_stats or self.unspent_points <= 0:
            return False
        old_max_hp, old_max_mana = self.max_hp, self.max_mana
        self.base_stats[stat] += 1
        self.unspent_points -= 1
        # Raising a max also raises the current value by the same amount.
        self.hp += self.max_hp - old_max_hp
        self.mana += self.max_mana - old_max_mana
        return True
