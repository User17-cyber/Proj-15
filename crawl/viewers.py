"""The Viewer Count meter.

Viewers grow multiplicatively with exciting events (kills, crits, near-death,
achievements) and decay during "dead air" (turns with nothing happening).
Charisma boosts every gain. Crossing a milestone emits 'viewer_milestone'.
"""
from __future__ import annotations

from typing import Callable

from .events import EventBus

MILESTONES = (100, 1_000, 10_000, 100_000, 1_000_000)
DEAD_AIR_TURNS = 6


class ViewerMeter:
    def __init__(self, bus: EventBus, start: int = 12) -> None:
        self.bus = bus
        self.count = start
        self.peak = start
        self.last_delta = 0
        self.last_gain = 0
        self.quiet_turns = 0
        self._fresh = False  # a hype happened during the current action
        self._next_milestone = 0
        self.charisma_fn: Callable[[], int] = lambda: 5  # Game points this at the player

    @property
    def trend(self) -> tuple[str, str]:
        if self.quiet_turns == 0 and self.last_gain > 0:
            return ("TRENDING ▲", "bold green")
        if self.quiet_turns >= DEAD_AIR_TURNS:
            return ("DEAD AIR ▼", "bold red")
        return ("steady ─", "yellow")

    @property
    def next_milestone(self) -> int | None:
        return MILESTONES[self._next_milestone] if self._next_milestone < len(MILESTONES) else None

    @property
    def prev_milestone(self) -> int:
        return MILESTONES[self._next_milestone - 1] if self._next_milestone > 0 else 0

    def hype(self, base: int, mult: float = 0.0, reason: str = "") -> int:
        """Add viewers: a flat amount plus a fraction of the current audience."""
        cha_factor = 1.0 + self.charisma_fn() * 0.04
        gain = max(1, round((base + self.count * mult) * cha_factor))
        self.quiet_turns = 0
        self._fresh = True
        self.last_gain = gain
        self._apply(gain)
        return gain

    def tick(self, turns: int = 1) -> None:
        """Called as time passes; audiences drift away without action."""
        for _ in range(turns):
            if self._fresh:  # the turn something exciting happened doesn't decay
                self._fresh = False
                continue
            self.quiet_turns += 1
            rate = 0.04 if self.quiet_turns >= DEAD_AIR_TURNS else 0.01
            loss = round(self.count * rate)
            if loss:
                self._apply(-loss)

    def bleed(self, fraction: float) -> None:
        loss = round(self.count * fraction)
        if loss:
            self._apply(-loss)

    def _apply(self, delta: int) -> None:
        self.count = max(1, self.count + delta)
        self.last_delta = delta
        self.peak = max(self.peak, self.count)
        self.bus.emit("viewers_changed", count=self.count, delta=delta)
        while self.next_milestone is not None and self.count >= self.next_milestone:
            milestone = self.next_milestone
            self._next_milestone += 1
            self.bus.emit("viewer_milestone", milestone=milestone)
