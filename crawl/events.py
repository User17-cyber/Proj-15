"""Tiny synchronous event bus.

Systems (achievements, viewers, companions, future class perks) subscribe to
named events instead of being called directly from game logic, which keeps the
modules decoupled. Emit with keyword data; handlers receive (event_name, data).
"""
from collections import defaultdict
from typing import Callable

Handler = Callable[[str, dict], None]


class EventBus:
    def __init__(self) -> None:
        self._handlers: dict[str, list[Handler]] = defaultdict(list)
        self._wildcard: list[Handler] = []

    def subscribe(self, event: str, handler: Handler) -> None:
        """Subscribe to one event, or to every event with event='*'."""
        if event == "*":
            self._wildcard.append(handler)
        else:
            self._handlers[event].append(handler)

    def emit(self, event: str, **data) -> None:
        for handler in list(self._handlers.get(event, ())):
            handler(event, data)
        for handler in list(self._wildcard):
            handler(event, data)
