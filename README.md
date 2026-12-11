# DUNGEON LIVE

A turn-based terminal roguelike in the LitRPG dungeon-crawler style, built with [rich](https://github.com/Textualize/rich).
Your planet has been turned into a game show. Every floor collapses when its turn timer runs out. A sarcastic
System AI comments on everything you do, and the Viewer Count goes up when you do something worth watching.

```bash
pip install -r requirements.txt
python -m crawl                      # or: python run.py
python -m crawl --seed 42 --name Rae # reproducible run
python -m pytest -q tests            # 53 tests, incl. a random-play fuzzer
```

Your terminal should be at least **110×32**. 120×36 or larger works best.

## How to play

| Command | Effect |
|---|---|
| `n` `s` `e` `w` | Move (1 turn) |
| `a` / `c` / `f` | Combat: attack · Arcane Bolt (6 MP, ignores armor) · flee to the previous room |
| `u N` | Use item N: drink a potion, equip gear or open a box (consumables cost 1 turn) |
| `eq N` / `uneq SLOT` | Equip / unequip (weapon, armor, trinket) |
| `o N` | Open a loot box (free action) |
| `x N` | Drop item N |
| `r` | Rest in a Safe Room: full HP and Mana for 5 turns, but viewers get bored |
| `buy` / `buy N` | Safe Room vending machine (Charisma gives a discount) |
| `d` | Take the stairs down |
| `lv str\|dex\|int\|cha` | Spend a stat point (you get 2 per level) |
| `ach` / `h` / `q` | Achievements · help · quit |

**Map:** `@` you · `M` mob · `B` boss · `T` trap · `S` safe room · `$` treasure · `>` stairs · `?` unexplored

**Stats:** STR raises HP and melee damage. DEX raises hit, crit, dodge, flee and trap avoidance.
INT raises Mana and spell damage. CHA raises viewer gains, adds bonus loot-box rolls and lowers shop prices.

**Floors:** each floor is a grid of rooms. You start on the bottom edge and the stairs are near the far side.
The optional boss guards a room next to the stairs. When the timer reaches 0, the floor collapses and you die.
Warnings appear at 50, 25, 10 and 5 turns. Time Crystals add turns.

**Viewers:** kills, crits, near-death moments, bosses, achievements and comedy traps bring viewers in.
They grow with your current audience, so popularity snowballs. After 6 quiet turns ("dead air"), viewers
leave faster. Milestones at 100, 1k, 10k, 100k and 1M each bring a sponsor gift.

**Achievements:** 16 to unlock, each paying out a Bronze, Silver or Gold loot box.

## Architecture

```
crawl/
  game.py          Game state + command table (no rendering, fully headless/testable)
  ui.py            rich Layout rendering, a pure function of Game state
  main.py          input loop
  events.py        EventBus: systems talk through events, not direct calls
  player.py        stats, derived values (max HP, attack...), leveling
  items.py         Item / Equipment / Inventory + item tables
  lootbox.py       tier tables (Bronze/Silver/Gold) + opening
  achievements.py  data-driven achievement list + tracker (listens to all events)
  viewers.py       Viewer Count meter, decay and milestones
  narrator.py      System AI line pools
  encounters.py    room types + registry (mob, boss, trap, safe, treasure, stairs, ...)
  floor.py         FloorConfig table + grid generation
  mobs.py          monster/boss templates scaled by floor
  combat.py        turn-based combat resolution
  classes.py       EXTENSION POINT: Floor 3 class selection
  companions.py    EXTENSION POINT: companion system
```

Events emitted on the bus include `mob_killed`, `combat_won`, `crit`, `trap_triggered`, `trap_dodged`, `fled`,
`item_gained`, `item_equipped`, `lootbox_opened`, `room_explored`, `floor_fully_explored`, `floor_started`,
`descended`, `viewers_changed`, `viewer_milestone` and `achievement_unlocked`.

## Extending

- **New room type:** subclass `Encounter` in `encounters.py`, set `key`/`symbol`/`base_weight`, implement `on_enter`,
  and decorate it with `@register`. The floor generator picks it up automatically.
- **New achievement:** append an `Achievement(...)` to `ACHIEVEMENTS`. The predicate gets the tracker, whose
  `stats` counter has a count for every event name, plus the event data.
- **New narrator lines:** append to `LINES[key]` in `narrator.py`.
- **New floor tuning:** add a `FloorConfig` to `FLOOR_CONFIGS` in `floor.py`.
- **New command:** write a `Game.cmd_*` method that returns the turns it used and add a `Command` to `COMMANDS`.
  The help screen updates itself.
- **Per-floor events:** `game.floor_hooks[n].append(fn)` runs `fn(game)` when you arrive on floor `n`.

### Next: Floor 3 class selection (`classes.py`)
Already in place: the `PlayerClass` model, a registry with three sample classes (one gated on peak viewers),
`Player.stat()` applying class bonuses, the stats panel showing the class, and a hook that already runs when you
reach Floor 3. Still to do: set a `class_select` state in the hook, add a `pick N` command, and draw the choices
in `ui.render`. The docstring at the top of the module lists the steps.

### Next: Companions (`companions.py`)
`Game` already calls `on_turn`, `on_room_enter` and `on_combat_turn` on everything in `player.companions`.
`ExampleBiteyCompanion` is a reference implementation. Subclass `Companion`, then decide how players get one
(an encounter type, a loot box drop or a class perk).
