"""Tiered loot boxes (Bronze -> Silver -> Gold).

To add a tier (e.g. Platinum), add it to TIERS, TIER_STYLE and BOX_TABLES.
"""
from __future__ import annotations

import random
from dataclasses import dataclass

from .items import Item, random_consumable, random_equipment

TIERS = ("Bronze", "Silver", "Gold")
TIER_STYLE = {"Bronze": "bold dark_orange3", "Silver": "bold grey85", "Gold": "bold gold1"}


@dataclass(frozen=True)
class BoxTable:
    rolls: tuple[int, int]             # min/max item rolls
    rarity_weights: dict[str, int]     # for equipment rolls
    gold: tuple[int, int]
    consumable_chance: float           # chance each roll is a consumable instead of gear


BOX_TABLES: dict[str, BoxTable] = {
    "Bronze": BoxTable((1, 2), {"Common": 55, "Uncommon": 38, "Rare": 7}, (5, 20), 0.6),
    "Silver": BoxTable((2, 3), {"Uncommon": 50, "Rare": 40, "Epic": 10}, (20, 60), 0.45),
    "Gold": BoxTable((3, 4), {"Rare": 50, "Epic": 40, "Legendary": 10}, (60, 150), 0.3),
}


def make_lootbox(tier: str) -> Item:
    if tier not in BOX_TABLES:
        raise ValueError(f"Unknown loot box tier: {tier}")
    return Item(f"{tier} Loot Box", "lootbox", tier=tier, value=0,
                description=f"A {tier.lower()} box. Shake it. Hear the dopamine.")


def open_lootbox(tier: str, rng: random.Random, floor_num: int, charisma: int) -> tuple[list[Item], int]:
    """Roll the contents of a box. Charisma gives a chance of one bonus roll."""
    table = BOX_TABLES[tier]
    rolls = rng.randint(*table.rolls)
    if rng.random() < min(0.5, charisma * 0.02):
        rolls += 1
    items: list[Item] = []
    for _ in range(rolls):
        if rng.random() < table.consumable_chance:
            items.append(random_consumable(rng))
        else:
            items.append(random_equipment(rng, floor_num, rarity_weights=table.rarity_weights))
    gold = rng.randint(*table.gold) * floor_num
    return items, gold
