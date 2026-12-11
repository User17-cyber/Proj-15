"""Rich rendering. Pure function of Game state -> renderable; no game logic."""
from __future__ import annotations

import math

from rich import box
from rich.console import Console, Group
from rich.layout import Layout
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from .achievements import ACHIEVEMENTS
from .combat import SPELL_COST
from .game import COMMANDS, SHOP, Game
from .items import CONSUMABLES, SLOTS
from .lootbox import TIER_STYLE
from .player import STAT_NAMES

LEFT_W = 34
CENTER_W = 46
MIN_W, MIN_H = 110, 32


def bar(cur: float, maxv: float, width: int, color: str, empty: str = "grey23") -> Text:
    frac = 0.0 if maxv <= 0 else max(0.0, min(1.0, cur / maxv))
    filled = round(width * frac)
    t = Text("█" * filled, style=color)
    t.append("░" * (width - filled), style=empty)
    return t


def _hp_color(frac: float) -> str:
    return "green" if frac > 0.5 else "yellow" if frac > 0.25 else "bold red"


# ---------------------------------------------------------------------------
# Panels
# ---------------------------------------------------------------------------

def header(game: Game) -> Panel:
    frac = game.turns_left / game.turns_total if game.turns_total else 0
    color = "green" if frac > 0.5 else "yellow" if frac > 0.2 else "bold red"
    grid = Table.grid(expand=True)
    grid.add_column(justify="left", ratio=2, no_wrap=True)
    grid.add_column(justify="center", ratio=2, no_wrap=True)
    grid.add_column(justify="right", ratio=3, no_wrap=True)
    title = Text.assemble(("● REC ", "bold red blink"), ("DUNGEON LIVE", "bold magenta"))
    floor = Text(f"FLOOR {game.floor_num}", style="bold white")
    floor.append(f"   explored {game.floor.explored_count}/{game.floor.room_count}", style="grey62")
    timer = Text.assemble(("COLLAPSE IN ", "bold"), (f"{game.turns_left:>3} ", color), ("turns ", "grey62"))
    timer.append_text(bar(game.turns_left, game.turns_total, 16, color))
    grid.add_row(title, floor, timer)
    return Panel(grid, box=box.HEAVY, border_style="magenta")


def stats_panel(game: Game) -> Panel:
    p = game.player
    t = Table.grid(padding=(0, 1))
    t.add_column(width=5)
    t.add_column()
    t.add_row(Text("LVL", "bold"), Text.assemble((f"{p.level}  ", "bold white"),
              bar(p.xp, p.xp_to_next, 14, "orange1"), (f" {p.xp}/{p.xp_to_next}", "grey62")))
    t.add_row(Text("HP", "bold red"), Text.assemble(bar(p.hp, p.max_hp, 16, _hp_color(p.hp_pct)),
              (f" {p.hp}/{p.max_hp}", "white")))
    t.add_row(Text("MANA", "bold blue"), Text.assemble(bar(p.mana, p.max_mana, 16, "dodger_blue1"),
              (f" {p.mana}/{p.max_mana}", "white")))
    t.add_row("", "")
    for name in STAT_NAMES:
        base, total = p.base_stats[name], p.stat(name)
        diff = total - base
        line = Text(f"{total:>3}", style="bold white")
        if diff:
            line.append(f" ({base}{diff:+d})", style="green" if diff > 0 else "red")
        t.add_row(Text(name[:3].upper(), "cyan"), line)
    t.add_row(Text("ATK", "grey62"), Text(f"{p.attack_power:>3}   DEF {p.defense}", "grey85"))
    t.add_row(Text("GOLD", "gold1"), Text(f"{p.gold:>3}", "gold1"))
    cls = p.player_class.name if p.player_class else "— unlocks on Floor 3"
    t.add_row(Text("CLASS", "grey62"), Text(cls, "grey62" if not p.player_class else "bold white"))
    if p.unspent_points:
        t.add_row(Text("PTS", "bold yellow"), Text(f"{p.unspent_points} unspent! 'lv str'", "bold yellow"))
    return Panel(t, title=f"[bold]{p.name}[/]", border_style="cyan")


def viewers_panel(game: Game) -> Panel:
    v = game.viewers
    trend, tstyle = v.trend
    count = Text(f"{v.count:,}", style="bold white")
    count.append("  " + trend, style=tstyle)
    nxt = v.next_milestone
    if nxt:
        lo = max(1, v.prev_milestone)
        frac = (math.log10(max(v.count, 1)) - math.log10(lo)) / (math.log10(nxt) - math.log10(lo))
        prog = Text.assemble(bar(frac, 1, 18, "magenta"), (f" → {nxt:,}", "grey62"))
    else:
        prog = Text("ALL MILESTONES SMASHED", style="bold magenta")
    delta = v.last_delta
    sub = Text(f"peak {v.peak:,}", style="grey62")
    if delta:
        sub.append(f"   last {delta:+,}", style="green" if delta > 0 else "red")
    return Panel(Group(count, prog, sub), title="[bold]👁 VIEWERS[/]", border_style="magenta")


def equipment_panel(game: Game) -> Panel:
    t = Table.grid(padding=(0, 1))
    t.add_column(width=7, style="grey62")
    t.add_column()
    for slot in SLOTS:
        item = game.player.equipment.slots[slot]
        if item:
            t.add_row(slot.title(), Text.assemble((item.name, item.style), (f"\n{item.summary()}", "grey62")))
        else:
            t.add_row(slot.title(), Text("— empty —", "grey37"))
    return Panel(t, title="[bold]EQUIPPED[/]", border_style="cyan")


def map_panel(game: Game) -> Panel:
    f, p = game.floor, game.player
    lines = []
    for y in range(f.height):
        row = Text()
        for x in range(f.width):
            room = f.room_at(x, y)
            if (x, y) == (p.x, p.y):
                row.append("[@]", style="bold black on bright_white")
            elif room.visited:
                sym, style = room.encounter.map_symbol(room)
                row.append(f" {sym} ", style=style)
            elif room.seen:
                row.append(" ? ", style="grey50")
            else:
                row.append("░░░", style="grey19")
            row.append(" ")
        lines.append(row)
    legend = Text.assemble(("@", "bold"), " you  ", ("M", "bold red"), " mob  ", ("B", "bold bright_red"), " boss  ",
                           ("T", "bold yellow"), " trap\n", ("S", "bold green"), " safe  ", ("$", "bold gold1"),
                           " loot  ", (">", "bold bright_cyan"), " stairs  ", ("?", "grey50"), " unexplored",
                           style="grey62")
    return Panel(Group(*lines, Text(""), legend), title=f"[bold]MAP — FLOOR {game.floor_num}[/]",
                 border_style="blue")


def room_panel(game: Game) -> Panel:
    if game.combat:
        c, m = game.combat, game.combat.mob
        t = Table.grid(padding=(0, 1))
        t.add_column()
        t.add_row(Text.assemble(("⚔ ", "bold red"), (m.name, "bold red" if not m.boss else "bold bright_red reverse"),
                                (f"   ATK {m.attack}  DEF {m.defense}", "grey62")))
        t.add_row(Text.assemble(bar(m.hp, m.max_hp, 24, "red"), (f" {max(m.hp, 0)}/{m.max_hp}", "white")))
        t.add_row(Text(m.flavor, style="italic grey62"))
        t.add_row(Text(f"hit {c.hit_chance():.0%} · crit {c.crit_chance():.0%} · dodge {c.dodge_chance():.0%}"
                       f" · flee {c.flee_chance():.0%}", style="grey70"))
        return Panel(t, title="[bold red]COMBAT[/]", border_style="red")
    room = game.current_room
    enc = room.encounter
    return Panel(Text(enc.describe(game, room), style="white"),
                 title=f"[bold]{enc.name.upper()}[/]", border_style=enc.style.split()[-1])


def inventory_panel(game: Game) -> Panel:
    inv = game.player.inventory
    t = Table.grid(padding=(0, 1), expand=True)
    t.add_column(justify="right", style="grey62", min_width=3, no_wrap=True)
    t.add_column(no_wrap=True, overflow="ellipsis", ratio=1)
    if not inv.items:
        t.add_row("", Text("Empty. Like your future.", "grey50"))
    for i, item in enumerate(inv.items, 1):
        label = Text(item.name, style=item.style)
        summary = item.summary()
        if item.kind != "lootbox" and summary:
            label.append(f"  {summary}", style="grey50")
        t.add_row(f"{i}.", label)
    return Panel(t, title=f"[bold]INVENTORY {len(inv)}/{inv.capacity}[/]", border_style="yellow")


def log_panel(game: Game, width: int, height: int) -> Panel:
    usable_w = max(20, width - 4)
    usable_h = max(3, height - 2)
    picked: list[Text] = []
    used = 0
    for entry in reversed(game.log.entries):
        t = Text()
        if entry.speaker:
            t.append(f"[{entry.speaker}] ", style="bold bright_magenta")
        t.append(entry.text, style=entry.style)
        lines = max(1, math.ceil(len(t.plain) / usable_w))
        if used + lines > usable_h:
            break
        picked.append(t)
        used += lines
    picked.reverse()
    return Panel(Group(*picked), title="[bold]SYSTEM FEED[/]", border_style="magenta")


# ---- overlays (replace the map/room area) --------------------------------

def help_overlay(game: Game) -> Panel:
    t = Table(box=box.SIMPLE_HEAD, expand=True, pad_edge=False)
    t.add_column("Command", style="bold cyan", no_wrap=True)
    t.add_column("What it does")
    for c in COMMANDS:
        active = game.state in c.modes
        t.add_row(c.usage, Text(c.help, style="white" if active else "grey42"))
    return Panel(t, title="[bold]HELP[/] (grey = not available right now)", border_style="cyan")


def achievements_overlay(game: Game) -> Panel:
    tr = game.achievements
    t = Table(box=box.SIMPLE_HEAD, expand=True, pad_edge=False)
    t.add_column("", width=1)
    t.add_column("Achievement", no_wrap=True)
    t.add_column("How", style="grey62")
    t.add_column("Reward", no_wrap=True)
    for a in ACHIEVEMENTS:
        done = tr.is_unlocked(a.id)
        t.add_row(Text("✓" if done else "·", style="bold green" if done else "grey50"),
                  Text(a.name, style="bold green" if done else "white"), a.desc,
                  Text(f"{a.tier} box", style=TIER_STYLE[a.tier]))
    return Panel(t, title=f"[bold]ACHIEVEMENTS {len(tr.unlocked)}/{tr.total}[/]", border_style="gold1")


def shop_overlay(game: Game) -> Panel:
    t = Table(box=box.SIMPLE_HEAD, expand=True, pad_edge=False)
    t.add_column("#", style="grey62", width=2)
    t.add_column("Item", no_wrap=True)
    t.add_column("Price", style="gold1", justify="right")
    t.add_column("Effect", style="grey62")
    for i, (key, base) in enumerate(SHOP, 1):
        it = CONSUMABLES[key]
        t.add_row(str(i), it.name, f"{game.shop_price(base)}g", it.description)
    return Panel(t, title=f"[bold]VENDING MACHINE[/] — you have {game.player.gold}g · 'buy N'",
                 border_style="green")


def death_overlay(game: Game) -> Panel:
    tr = game.achievements
    t = Table.grid(padding=(0, 2))
    t.add_column(style="grey62")
    t.add_column(style="bold white")
    t.add_row("Cause of death", game.death_cause)
    t.add_row("Reached floor", str(game.floor_num))
    t.add_row("Level", str(game.player.level))
    t.add_row("Kills", str(tr.stats["mob_killed"]))
    t.add_row("Peak viewers", f"{game.viewers.peak:,}")
    t.add_row("Achievements", f"{len(tr.unlocked)}/{tr.total}")
    t.add_row("Turns survived", str(game.total_turns))
    t.add_row("FINAL SCORE", Text(f"{game.score:,}", style="bold gold1"))
    t.add_row("Seed", str(game.seed))
    title = Text("YOU DIED", style="bold red")
    return Panel(Group(title, Text("The stream has ended. Thanks for watching!\n", "italic grey62"), t),
                 title="[bold red]☠ GAME OVER ☠[/]", border_style="red")


def footer(game: Game) -> Panel:
    if game.state == "dead":
        hint = "[bold]Enter[/] new run · [bold]q[/] quit"
    elif game.state == "combat":
        hint = (f"[bold red]a[/] attack · [bold cyan]c[/] cast ({SPELL_COST} MP) · [bold]f[/] flee · "
                "[bold]u N[/] use item · [bold]o N[/] open box · [bold]h[/] help")
    else:
        hint = ("[bold]n/s/e/w[/] move · [bold]u N[/] use · [bold]eq N[/] equip · [bold]o N[/] open box · "
                "[bold]r[/] rest · [bold]buy[/] · [bold]d[/] descend · [bold]ach[/] · [bold]h[/] help · [bold]q[/] quit")
    return Panel(Text.from_markup(hint, justify="center"), box=box.ROUNDED, border_style="grey37")


# ---------------------------------------------------------------------------

def render(game: Game, console: Console, height: int | None = None) -> Layout:
    height = height or console.height
    width = console.width
    root = Layout()
    root.split_column(Layout(header(game), name="header", size=3),
                      Layout(name="body"),
                      Layout(footer(game), name="footer", size=3))
    body_h = height - 6

    left = Layout(name="left", size=LEFT_W)
    left.split_column(Layout(stats_panel(game), size=15),
                      Layout(viewers_panel(game), size=5),
                      Layout(equipment_panel(game)))

    # Wide overlays take over the centre and log columns.
    wide = {"help": help_overlay, "achievements": achievements_overlay}
    if game.state == "dead" or game.overlay in wide:
        overlay = Layout(name="overlay")
        root["body"].split_row(left, overlay)
        if game.state == "dead":
            overlay.split_column(Layout(death_overlay(game), size=15),
                                 Layout(log_panel(game, width - LEFT_W, body_h - 15)))
        else:
            overlay.update(wide[game.overlay](game))
        return root

    center = Layout(name="center", size=CENTER_W)
    right_w = width - LEFT_W - CENTER_W
    right = Layout(log_panel(game, right_w, body_h), name="right")
    root["body"].split_row(left, center, right)

    top_size = game.floor.height + 5 + 7  # map rows + legend/borders + room panel
    if game.overlay == "shop":
        top = Layout(shop_overlay(game), size=top_size)
    else:
        top = Layout(size=top_size)
        top.split_column(Layout(map_panel(game), size=game.floor.height + 5), Layout(room_panel(game)))
    center.split_column(top, Layout(inventory_panel(game)))
    return root
