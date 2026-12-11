"""Floor 3 class selection — EXTENSION POINT (not yet playable).

What exists now:
  * PlayerClass data model + CLASS_REGISTRY with a few example classes.
  * Player.stat() already adds `player_class.stat_bonuses`.
  * `class_selection_hook` is registered on Floor 3 in Game.__init__ and runs
    when the crawler arrives there.

To finish the feature:
  1. In class_selection_hook, set game.state = "class_select" and stash
     game.pending_choices = available_classes(game).
  2. Add a "pick N" command in Game for that state that sets
     game.player.player_class and returns game.state to "explore".
  3. Render the choices in ui.py when game.state == "class_select".
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Callable

if TYPE_CHECKING:
    from .game import Game


@dataclass
class PlayerClass:
    key: str
    name: str
    description: str
    stat_bonuses: dict[str, int] = field(default_factory=dict)
    ability: str = ""
    # Return True if this class should be offered to this crawler.
    requirement: Callable[["Game"], bool] = lambda game: True


CLASS_REGISTRY: dict[str, PlayerClass] = {}


def register_class(cls: PlayerClass) -> PlayerClass:
    CLASS_REGISTRY[cls.key] = cls
    return cls


register_class(PlayerClass(
    "brawler", "Bar Brawler", "Hits things. Is hit by things. Enjoys both.",
    {"strength": 4, "dexterity": 1}, ability="Chair Combo"))
register_class(PlayerClass(
    "hexer", "Discount Hexer", "Learned magic from a correspondence course.",
    {"intelligence": 4, "charisma": 1}, ability="Curse of Mild Inconvenience"))
register_class(PlayerClass(
    "streamer", "Hype Merchant", "Combat is content. Content is combat.",
    {"charisma": 5}, ability="Smash That Like",
    requirement=lambda game: game.viewers.peak >= 1_000))


def available_classes(game: "Game") -> list[PlayerClass]:
    return [c for c in CLASS_REGISTRY.values() if c.requirement(game)]


def class_selection_hook(game: "Game") -> None:
    choices = available_classes(game)
    game.narrator.say("class_booth", count=len(choices))
