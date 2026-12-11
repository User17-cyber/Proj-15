"""The System AI: a sarcastic narrator that comments on everything.

Add lines by appending to LINES[key]. Lines are str.format()'d with the
keyword arguments passed to Narrator.say(), so keep placeholders consistent
per key. Unknown placeholders fall back to the raw line instead of crashing.
"""
from __future__ import annotations

import random

from .log import GameLog

SPEAKER = "SYSTEM AI"

LINES: dict[str, list[str]] = {
    "intro": [
        "Welcome, {name}, to DUNGEON LIVE. Your planet's surface has been 'repurposed'. Your new home is down. Smile, you're on camera.",
    ],
    "floor_start": [
        "Floor {floor}. You have {turns} turns before this level collapses. I'd hurry, but I'm also rooting for drama.",
        "Floor {floor} is open for business. Timer: {turns} turns. The stairs are somewhere. Probably.",
        "Welcome to Floor {floor}. Our sponsors remind you the collapse is non-refundable. {turns} turns.",
    ],
    "enter_mob": [
        "A wild {mob} appears. {flavor}",
        "Ooh, a {mob}! {flavor} Chat is already betting against you.",
        "{mob} detected. {flavor} Please die photogenically.",
    ],
    "enter_boss": [
        "BOSS ROOM. Meet {mob}. {flavor} The audience just doubled. Coincidence? No.",
    ],
    "kill": [
        "{mob} eliminated. Riveting. Truly.",
        "You killed the {mob}. Somewhere, its family is mildly disappointed.",
        "{mob} down. Ratings ticked up. Don't let it go to your head.",
        "The {mob} has been removed from the leaderboard of life.",
    ],
    "boss_kill": [
        "You beat {mob}?! I had money on the other guy. Here's a box. Grudgingly.",
    ],
    "player_miss": [
        "You missed. The {mob} didn't even have to try.",
        "A swing and a miss! The clip is already going around.",
    ],
    "crit": [
        "CRITICAL HIT. Somebody clip that.",
        "Critical! That one had some actual technique. Shocking.",
    ],
    "low_hp": [
        "Your HP is in the red. The viewers LOVE this. Keep doing exactly this.",
        "Health critical. I've pre-written your eulogy. It's short.",
    ],
    "dodge": [
        "You dodged. Lucky. Statistically, very lucky.",
    ],
    "flee_ok": [
        "You ran away. Bold strategy. Cowardly, but bold.",
        "Strategic retreat achieved. Chat is calling it 'running away'.",
    ],
    "flee_fail": [
        "You tried to flee and tripped. The {mob} appreciates the free hit.",
    ],
    "trap": [
        "Trap triggered: {trap}. Did you not see the giant pressure plate?",
        "{trap}! The traps department sends its regards.",
        "You found a {trap}. With your face.",
    ],
    "trap_dodged": [
        "You dodged the {trap}. Boring, but alive.",
        "{trap} avoided. Somewhere, a trap designer weeps.",
    ],
    "safe_room": [
        "Safe room. No monsters. Also no content. Viewers are leaving. 'r' to rest, 'buy' to shop.",
        "A Safe Room! Complimentary stale crackers. 'r' to rest, 'buy' to browse overpriced goods.",
    ],
    "treasure": [
        "A chest! Definitely not a trap. I would never.",
        "Treasure room. Try to look surprised for the camera.",
    ],
    "mimic": [
        "The chest had teeth. I genuinely did not see that coming. (I did.)",
    ],
    "stairs": [
        "You found the stairs. Type 'd' to descend, or stay and explore. The timer doesn't care either way.",
    ],
    "descend": [
        "Descending to Floor {floor}. The floor above you is now a very expensive pancake.",
        "Onward to Floor {floor}! Your previous floor has been demolished for, uh, renovations.",
    ],
    "level_up": [
        "LEVEL UP! You're now level {level}. You have {points} stat points. Spend them with 'lv str|dex|int|cha'.",
        "Level {level}! I'm contractually obligated to say 'congratulations'. {points} points to spend.",
    ],
    "achievement": [
        "ACHIEVEMENT UNLOCKED: {name}! {desc} Reward: {tier} Loot Box.",
    ],
    "lootbox": [
        "Unboxing a {tier} Loot Box live! Contents: {contents}. Gambling is fun!",
        "The {tier} box opens with a sad trumpet noise: {contents}.",
    ],
    "timer_warning": [
        "{turns} turns left on this floor. The ceiling is getting... closer.",
        "Reminder: {turns} turns until collapse. I'd start moving with purpose.",
    ],
    "rest": [
        "You rest. HP and Mana restored. Viewers check their phones.",
        "Nap time. Fully healed. The chat has started a poll on whether you're dead.",
    ],
    "dead_air": [
        "Dead air. Viewers are leaving. Do something interesting. Anything.",
        "Fun fact: viewers hate this. Please fight something.",
    ],
    "viewer_milestone": [
        "{count} viewers! A sponsor has sent you a gift: {gift}. Say thank you on camera.",
    ],
    "equip": [
        "Equipped {item}. Looking almost competent.",
        "{item} equipped. Fashion is a stat now, apparently.",
    ],
    "inventory_full": [
        "Your bag is full. You dropped {item} on the floor like an animal.",
    ],
    "death": [
        "And that's the show. {name} has died on Floor {floor}. Smash that subscribe button for the next one.",
        "{name} is dead. Cause: {cause}. Honestly? Great episode.",
    ],
    "collapse": [
        "Time's up. The floor collapses with you on it. I did warn you. Several times.",
    ],
    "class_booth": [
        "Floor 3! This is where the Class Selection Booth goes. It's under construction. {count} classes are waiting in a box out back.",
    ],
    "shop": [
        "The vending machine hums ominously. Buy with 'buy <n>'.",
    ],
}


class _SafeDict(dict):
    def __missing__(self, key):  # leave unknown placeholders visible
        return "{" + key + "}"


class Narrator:
    def __init__(self, log: GameLog, rng: random.Random) -> None:
        self.log = log
        self.rng = rng
        self._last: dict[str, str] = {}

    def line(self, key: str, **kw) -> str:
        pool = LINES.get(key) or [key]
        # Avoid repeating the exact same line twice in a row.
        options = [l for l in pool if l != self._last.get(key)] or pool
        template = self.rng.choice(options)
        self._last[key] = template
        return template.format_map(_SafeDict(kw))

    def say(self, key: str, **kw) -> None:
        self.log.add(self.line(key, **kw), "bold magenta", SPEAKER)
