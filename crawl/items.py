"""Items, equipment slots and inventory.

Item kinds:
  weapon / armor / trinket  -> equippable, see SLOTS
  consumable                -> has an `effect` key handled by Game.use_item
  lootbox                   -> has a `tier`; opened via crawl.lootbox
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field, replace

SLOTS = ("weapon", "armor", "trinket")

RARITIES = ("Common", "Uncommon", "Rare", "Epic", "Legendary")
RARITY_STYLE = {
    "Common": "white",
    "Uncommon": "green",
    "Rare": "dodger_blue1",
    "Epic": "magenta",
    "Legendary": "bold orange1",
}
RARITY_MULT = {"Common": 1.0, "Uncommon": 1.5, "Rare": 2.0, "Epic": 3.0, "Legendary": 4.0}
RARITY_PREFIX = {"Common": "", "Uncommon": "Sturdy", "Rare": "Gleaming", "Epic": "Ominous", "Legendary": "Mythic"}

# Short labels used in summaries; anything not here is shown as-is.
BONUS_LABELS = {
    "strength": "STR", "dexterity": "DEX", "intelligence": "INT", "charisma": "CHA",
    "attack": "ATK", "defense": "DEF", "max_hp": "HP", "max_mana": "MP",
}


@dataclass
class Item:
    name: str
    kind: str
    rarity: str = "Common"
    bonuses: dict[str, int] = field(default_factory=dict)
    effect: str | None = None   # consumables: heal / mana / escape / time / damage
    power: int = 0
    value: int = 1
    description: str = ""
    tier: str | None = None     # loot boxes: Bronze / Silver / Gold

    @property
    def slot(self) -> str | None:
        return self.kind if self.kind in SLOTS else None

    @property
    def style(self) -> str:
        if self.kind == "lootbox":
            from .lootbox import TIER_STYLE
            return TIER_STYLE.get(self.tier or "", "yellow")
        return RARITY_STYLE.get(self.rarity, "white")

    def summary(self) -> str:
        if self.kind == "consumable":
            return {"heal": f"+{self.power} HP", "mana": f"+{self.power} Mana", "time": f"+{self.power} turns",
                    "damage": f"{self.power} dmg (combat)", "escape": "escape a fight"}.get(self.effect or "", "")
        if self.bonuses:
            return ", ".join(f"{v:+d} {BONUS_LABELS.get(k, k)}" for k, v in self.bonuses.items())
        return self.description

    def copy(self) -> "Item":
        return replace(self, bonuses=dict(self.bonuses))


class Equipment:
    def __init__(self) -> None:
        self.slots: dict[str, Item | None] = {slot: None for slot in SLOTS}

    def equip(self, item: Item) -> Item | None:
        """Equip into the item's slot and return whatever was there before."""
        if item.slot is None:
            raise ValueError(f"{item.name} is not equippable")
        previous = self.slots[item.slot]
        self.slots[item.slot] = item
        return previous

    def unequip(self, slot: str) -> Item | None:
        item = self.slots.get(slot)
        self.slots[slot] = None
        return item

    def bonus(self, stat: str) -> int:
        return sum(i.bonuses.get(stat, 0) for i in self.slots.values() if i)

    def is_full(self) -> bool:
        return all(self.slots.values())


class Inventory:
    def __init__(self, capacity: int = 12) -> None:
        self.capacity = capacity
        self.items: list[Item] = []

    def __len__(self) -> int:
        return len(self.items)

    def __iter__(self):
        return iter(self.items)

    @property
    def full(self) -> bool:
        return len(self.items) >= self.capacity

    def add(self, item: Item) -> bool:
        if self.full:
            return False
        self.items.append(item)
        return True

    def get(self, number: int) -> Item | None:
        """1-based lookup, matching the numbers shown in the UI."""
        if 1 <= number <= len(self.items):
            return self.items[number - 1]
        return None

    def remove(self, item: Item) -> None:
        self.items.remove(item)


# --------------------------------------------------------------------------
# Item tables
# --------------------------------------------------------------------------

WEAPON_BASES = [
    ("Rusty Shiv", {"attack": 2, "dexterity": 1}),
    ("Folding Chair", {"attack": 3}),
    ("Plumbing Wrench", {"attack": 3, "strength": 1}),
    ("Haunted Spatula", {"attack": 2, "intelligence": 2}),
    ("Selfie Stick of Smiting", {"attack": 2, "charisma": 2}),
    ("Sharpened Parking Meter", {"attack": 4, "dexterity": -1}),
]
ARMOR_BASES = [
    ("Cardboard Vest", {"defense": 1, "max_hp": 5}),
    ("Bathrobe of Resilience", {"defense": 2, "max_hp": 3}),
    ("Hockey Pads", {"defense": 3}),
    ("Tinfoil Poncho", {"defense": 1, "intelligence": 2}),
    ("Mall Cop Windbreaker", {"defense": 2, "charisma": 1}),
]
TRINKET_BASES = [
    ("Lucky Bottle Cap", {"dexterity": 2}),
    ("Ring Light Pendant", {"charisma": 3}),
    ("Mood Ring", {"intelligence": 2, "max_mana": 4}),
    ("Protein Shaker", {"strength": 2, "max_hp": 4}),
    ("Expired Gym Membership", {"strength": 1, "dexterity": 1}),
]
BASES_BY_SLOT = {"weapon": WEAPON_BASES, "armor": ARMOR_BASES, "trinket": TRINKET_BASES}

CONSUMABLES: dict[str, Item] = {
    "health_potion": Item("Health Potion", "consumable", effect="heal", power=25, value=15,
                          description="Restores 25 HP. Tastes like cherry cough syrup."),
    "mana_potion": Item("Mana Potion", "consumable", effect="mana", power=15, value=15,
                        description="Restores 15 Mana. Fizzy."),
    "smoke_bomb": Item("Smoke Bomb", "consumable", effect="escape", power=0, value=25,
                       description="Guaranteed escape from a non-boss fight."),
    "time_crystal": Item("Time Crystal", "consumable", effect="time", power=20, value=40,
                         description="Adds 20 turns to the floor timer."),
    "molotov": Item("Bottled Regret", "consumable", effect="damage", power=18, value=20,
                    description="Thrown in combat for 18 damage."),
}
CONSUMABLE_WEIGHTS = {"health_potion": 40, "mana_potion": 25, "molotov": 15, "smoke_bomb": 10, "time_crystal": 10}


def make_consumable(key: str) -> Item:
    return CONSUMABLES[key].copy()


def random_consumable(rng: random.Random) -> Item:
    keys = list(CONSUMABLE_WEIGHTS)
    return make_consumable(rng.choices(keys, weights=[CONSUMABLE_WEIGHTS[k] for k in keys])[0])


def roll_rarity(rng: random.Random, weights: dict[str, int]) -> str:
    names = list(weights)
    return rng.choices(names, weights=[weights[n] for n in names])[0]


def make_equipment(slot: str, base_index: int, rarity: str = "Common", floor_num: int = 1) -> Item:
    name, bonuses = BASES_BY_SLOT[slot][base_index]
    mult = RARITY_MULT[rarity]
    scaled = {}
    for stat, v in bonuses.items():
        if v > 0:
            scaled[stat] = max(1, round(v * mult + (floor_num - 1) * 0.5))
        else:
            scaled[stat] = v  # drawbacks don't scale
    prefix = RARITY_PREFIX[rarity]
    full_name = f"{prefix} {name}".strip()
    value = int(10 * mult * floor_num)
    return Item(full_name, slot, rarity, scaled, value=value)


def random_equipment(rng: random.Random, floor_num: int, rarity: str | None = None,
                     rarity_weights: dict[str, int] | None = None) -> Item:
    if rarity is None:
        rarity = roll_rarity(rng, rarity_weights or {"Common": 60, "Uncommon": 30, "Rare": 9, "Epic": 1})
    slot = rng.choice(SLOTS)
    return make_equipment(slot, rng.randrange(len(BASES_BY_SLOT[slot])), rarity, floor_num)
