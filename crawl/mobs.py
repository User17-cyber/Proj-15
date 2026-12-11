"""Monster templates and spawning, scaled by floor."""
from __future__ import annotations

import random
from dataclasses import dataclass


@dataclass(frozen=True)
class MobTemplate:
    name: str
    hp: int
    attack: int
    defense: int
    xp: int
    gold: int
    min_floor: int = 1
    flavor: str = ""
    boss: bool = False


@dataclass
class Mob:
    name: str
    max_hp: int
    hp: int
    attack: int
    defense: int
    xp: int
    gold: int
    flavor: str = ""
    boss: bool = False

    @property
    def alive(self) -> bool:
        return self.hp > 0


MOBS = [
    MobTemplate("Sewer Possum", 10, 3, 0, 6, 3, 1, "It's playing dead. Badly."),
    MobTemplate("Feral Roomba", 12, 4, 2, 8, 5, 1, "It has mapped the room. It has mapped YOU."),
    MobTemplate("Tax Goblin", 14, 4, 1, 9, 9, 1, "Wants 30% of everything you're carrying."),
    MobTemplate("Gelatinous Intern", 18, 3, 0, 9, 2, 1, "Unpaid. Furious about it."),
    MobTemplate("Rat Swarm", 9, 5, 0, 7, 2, 1, "Individually cute. Collectively a lawsuit."),
    MobTemplate("Disgruntled Mannequin", 16, 5, 3, 12, 6, 2, "Stares in business casual."),
    MobTemplate("Unionized Skeleton", 20, 6, 2, 14, 8, 2, "On its legally mandated fight break."),
    MobTemplate("Karaoke Banshee", 18, 7, 1, 16, 10, 3, "Only knows one song. It's the worst one."),
    MobTemplate("Parking Enforcement Golem", 30, 7, 4, 22, 14, 4, "Has already written you a ticket."),
]

MIMIC = MobTemplate("Vending Machine Mimic", 16, 6, 2, 15, 20, 1, "Exact change only. Teeth optional.")

BOSSES = [
    MobTemplate("The Landlord", 45, 7, 2, 60, 50, 1, "Security deposit: your soul.", boss=True),
    MobTemplate("Middle Manager Hydra", 60, 8, 3, 90, 80, 2, "Cut one head off, two meetings grow back.", boss=True),
    MobTemplate("Influencer Lich", 95, 11, 4, 130, 120, 3, "Its phylactery is a ring light.", boss=True),
]


def floor_scale(floor_num: int) -> float:
    return 1.0 + 0.35 * (floor_num - 1)


def _instantiate(t: MobTemplate, floor_num: int, rng: random.Random) -> Mob:
    s = floor_scale(floor_num)
    hp = max(1, round(t.hp * s * rng.uniform(0.9, 1.15)))
    return Mob(
        name=t.name, max_hp=hp, hp=hp,
        attack=round(t.attack * s), defense=round(t.defense * s),
        xp=round(t.xp * s), gold=round(t.gold * s),
        flavor=t.flavor, boss=t.boss,
    )


def spawn_mob(floor_num: int, rng: random.Random) -> Mob:
    pool = [m for m in MOBS if m.min_floor <= floor_num]
    # Favour mobs native to this depth.
    weights = [1 + (m.min_floor == floor_num) * 2 for m in pool]
    return _instantiate(rng.choices(pool, weights=weights)[0], floor_num, rng)


def spawn_boss(floor_num: int, rng: random.Random) -> Mob:
    pool = [b for b in BOSSES if b.min_floor <= floor_num]
    return _instantiate(pool[-1], floor_num, rng)


def spawn_mimic(floor_num: int, rng: random.Random) -> Mob:
    return _instantiate(MIMIC, floor_num, rng)
