"""Achievement tracker. Each unlock awards a tiered Loot Box.

Achievements are data: an id, display text, a reward tier, the events that
should trigger a check, and a predicate `check(tracker, data) -> bool`.
The tracker listens to every event on the bus and keeps running counters in
`tracker.stats` (one counter per event name, plus extras), so most
predicates are one-liners. Append to ACHIEVEMENTS to add more.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from typing import TYPE_CHECKING, Callable

from .lootbox import make_lootbox

if TYPE_CHECKING:
    from .game import Game


@dataclass(frozen=True)
class Achievement:
    id: str
    name: str
    desc: str
    tier: str  # Bronze / Silver / Gold
    events: tuple[str, ...]
    check: Callable[["AchievementTracker", dict], bool]


ACHIEVEMENTS: list[Achievement] = [
    Achievement("first_blood", "First Blood", "Kill your first monster.", "Bronze",
                ("mob_killed",), lambda t, d: t.stats["mob_killed"] >= 1),
    Achievement("exterminator", "Pest Control Professional", "Kill 10 monsters.", "Silver",
                ("mob_killed",), lambda t, d: t.stats["mob_killed"] >= 10),
    Achievement("boss_slayer", "Eviction Notice", "Defeat a floor boss.", "Gold",
                ("mob_killed",), lambda t, d: d.get("boss", False)),
    Achievement("clutch", "Clutch Gene", "Win a fight with 15% HP or less.", "Silver",
                ("combat_won",), lambda t, d: d.get("hp_pct", 1) <= 0.15),
    Achievement("crit_enjoyer", "Critical Hit Enjoyer", "Land 5 critical hits.", "Bronze",
                ("crit",), lambda t, d: t.stats["crit"] >= 5),
    Achievement("trap_magnet", "Trap Connoisseur", "Trigger 3 traps. On purpose, surely.", "Bronze",
                ("trap_triggered",), lambda t, d: t.stats["trap_triggered"] >= 3),
    Achievement("nimble", "Didn't Even Look", "Dodge 3 traps.", "Silver",
                ("trap_dodged",), lambda t, d: t.stats["trap_dodged"] >= 3),
    Achievement("retreat", "Tactical Cowardice", "Flee from a fight.", "Bronze",
                ("fled",), lambda t, d: True),
    Achievement("going_live", "Going Live", "Reach 100 viewers.", "Bronze",
                ("viewer_milestone",), lambda t, d: d["milestone"] >= 100),
    Achievement("trending", "Trending", "Reach 1,000 viewers.", "Silver",
                ("viewer_milestone",), lambda t, d: d["milestone"] >= 1_000),
    Achievement("viral", "Gone Viral", "Reach 10,000 viewers.", "Gold",
                ("viewer_milestone",), lambda t, d: d["milestone"] >= 10_000),
    Achievement("drip", "Dungeon Drip", "Fill every equipment slot.", "Bronze",
                ("item_equipped",), lambda t, d: t.game.player.equipment.is_full()),
    Achievement("unboxer", "Unboxing Influencer", "Open 3 loot boxes.", "Bronze",
                ("lootbox_opened",), lambda t, d: t.stats["lootbox_opened"] >= 3),
    Achievement("cartographer", "Cartographer", "Explore every room on a floor.", "Silver",
                ("floor_fully_explored",), lambda t, d: True),
    Achievement("speedrun", "Any% Speedrunner", "Descend with 50%+ of the timer left.", "Gold",
                ("descended",), lambda t, d: d["turns_left"] >= d["turns_total"] * 0.5),
    Achievement("close_call", "Cutting It Close", "Descend with 10 or fewer turns left.", "Silver",
                ("descended",), lambda t, d: d["turns_left"] <= 10),
]


class AchievementTracker:
    def __init__(self, game: "Game") -> None:
        self.game = game
        self.stats: Counter[str] = Counter()
        self.unlocked: list[Achievement] = []
        self._unlocked_ids: set[str] = set()
        self._by_event: dict[str, list[Achievement]] = {}
        for a in ACHIEVEMENTS:
            for ev in a.events:
                self._by_event.setdefault(ev, []).append(a)
        game.bus.subscribe("*", self._on_event)

    @property
    def total(self) -> int:
        return len(ACHIEVEMENTS)

    def is_unlocked(self, achievement_id: str) -> bool:
        return achievement_id in self._unlocked_ids

    def _on_event(self, event: str, data: dict) -> None:
        self.stats[event] += 1
        for a in self._by_event.get(event, ()):
            if a.id not in self._unlocked_ids and a.check(self, data):
                self._unlock(a)

    def _unlock(self, a: Achievement) -> None:
        self._unlocked_ids.add(a.id)
        self.unlocked.append(a)
        game = self.game
        game.narrator.say("achievement", name=a.name, desc=a.desc, tier=a.tier)
        game.give_item(make_lootbox(a.tier))
        game.viewers.hype({"Bronze": 10, "Silver": 40, "Gold": 150}[a.tier], 0.04)
        game.bus.emit("achievement_unlocked", id=a.id, tier=a.tier)
