"""Entry point: python -m crawl [--seed N] [--name NAME]"""
from __future__ import annotations

import argparse

from rich.console import Console

from .game import Game
from .ui import MIN_H, MIN_W, render


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="DUNGEON LIVE — a terminal LitRPG crawler")
    parser.add_argument("--seed", type=int, default=None, help="RNG seed for a reproducible run")
    parser.add_argument("--name", default="Crawler", help="Your crawler's name")
    args = parser.parse_args(argv)

    console = Console()
    if console.width < MIN_W or console.height < MIN_H:
        console.print(f"[yellow]Heads up: this game is designed for at least {MIN_W}x{MIN_H}. "
                      f"Your terminal is {console.width}x{console.height}. Things may look cramped.[/]")
        console.input("Press Enter to continue anyway...")

    game = Game(seed=args.seed, player_name=args.name)
    while True:
        console.clear()
        h = console.height - 1  # leave a line for the prompt
        console.print(render(game, console, h), height=h)
        try:
            raw = console.input("[bold magenta]›[/] ")
        except (EOFError, KeyboardInterrupt):
            break
        if game.state == "dead":
            if raw.strip().lower() in ("q", "quit"):
                break
            game = Game(player_name=args.name)
            continue
        game.handle(raw)
        if game.state == "quit":
            break
    console.print(f"[magenta]Stream ended. Final score: {game.score:,}[/]")


if __name__ == "__main__":
    main()
