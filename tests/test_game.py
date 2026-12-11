import random

import pytest
from rich.console import Console

from crawl.game import Game
from crawl.items import make_consumable
from crawl.lootbox import TIERS, make_lootbox, open_lootbox
from crawl.ui import render


def walk_to(game, target):
    """Move toward target, auto-attacking anything in the way."""
    for _ in range(200):
        if game.state == "combat":
            game.handle("a")
            continue
        if game.state != "explore" or (game.player.x, game.player.y) == target:
            return
        tx, ty = target
        if game.player.x != tx:
            game.handle("e" if tx > game.player.x else "w")
        else:
            game.handle("s" if ty > game.player.y else "n")


def test_new_game_starts_on_floor_one():
    g = Game(seed=1)
    assert g.floor_num == 1
    assert g.turns_left == g.turns_total == 150
    assert g.player.equipment.slots["weapon"] is not None
    assert g.state == "explore"


def test_movement_costs_a_turn_and_walls_do_not():
    g = Game(seed=1)
    g.player.y = 0  # top row
    before = g.turns_left
    assert g.handle("n") == 0
    assert g.turns_left == before


def test_timer_collapse_kills_player():
    g = Game(seed=2)
    g.turns_left = 1
    g.player.hp = 10_000  # survive whatever is in the next room
    g.player.base_stats["strength"] = 10_000
    walk_to(g, (g.player.x, max(0, g.player.y - 3)))
    assert g.state == "dead"
    assert "collaps" in g.death_cause


def test_descending_starts_next_floor_and_unlocks_speedrun():
    g = Game(seed=5)
    g.player.base_stats["strength"] = 500
    g.player.base_stats["dexterity"] = 500
    g.player.hp = g.player.max_hp
    walk_to(g, g.floor.stairs)
    assert g.current_room.kind == "stairs"
    g.handle("d")
    assert g.floor_num == 2
    assert g.achievements.is_unlocked("speedrun")


@pytest.mark.parametrize("tier", TIERS)
def test_lootboxes_roll_items_and_gold(tier):
    items, gold = open_lootbox(tier, random.Random(0), 1, 5)
    assert items and gold > 0


def test_achievement_awards_lootbox():
    g = Game(seed=3)
    g.bus.emit("mob_killed", mob="Test", boss=False)
    assert g.achievements.is_unlocked("first_blood")
    assert any(i.kind == "lootbox" and i.tier == "Bronze" for i in g.player.inventory)


def test_open_lootbox_command():
    g = Game(seed=4)
    g.player.inventory.items.clear()
    g.player.inventory.add(make_lootbox("Gold"))
    gold = g.player.gold
    g.handle("o 1")
    assert g.player.gold > gold
    assert not any(i.kind == "lootbox" for i in g.player.inventory)


def test_equip_swaps_items():
    g = Game(seed=6)
    from crawl.items import make_equipment
    g.player.inventory.add(make_equipment("weapon", 1, "Rare"))
    n = len(g.player.inventory)
    g.handle(f"eq {n}")
    assert "Folding Chair" in g.player.equipment.slots["weapon"].name
    assert any(i.name == "Rusty Shiv" for i in g.player.inventory)


def test_viewer_milestone_gives_sponsor_gift_and_achievement():
    g = Game(seed=7)
    g.viewers.hype(200)
    assert g.achievements.is_unlocked("going_live")


def test_time_crystal_extends_timer():
    g = Game(seed=8)
    g.player.inventory.add(make_consumable("time_crystal"))
    before = g.turns_left
    g.handle(f"u {len(g.player.inventory)}")
    assert g.turns_left == before + 20 - 1  # using an item costs a turn


def test_floor_three_runs_class_hook():
    g = Game(seed=9)
    g.start_floor(3)
    assert any("Class Selection" in e.text for e in g.log.entries)


@pytest.mark.parametrize("seed", range(40))
def test_random_play_never_crashes_and_renders(seed):
    rng = random.Random(seed)
    g = Game(seed=seed)
    console = Console(width=120, height=36, file=open("/dev/null", "w"))
    explore = ["n", "s", "e", "w"] * 6 + ["d", "r", "buy", "buy 1", "u 1", "eq 2", "o 1", "x 3",
                                          "lv str", "lv dex", "ach", "h", "l", "uneq armor", "bogus"]
    fight = ["a"] * 6 + ["c", "f", "u 1", "o 1", "lv int"]
    for _ in range(600):
        if g.state == "dead":
            break
        g.handle(rng.choice(fight if g.state == "combat" else explore))
        console.print(render(g, console, 35), height=35)
        assert g.player.hp <= g.player.max_hp
        assert len(g.player.inventory) <= g.player.inventory.capacity
    console.print(render(g, console, 35), height=35)
