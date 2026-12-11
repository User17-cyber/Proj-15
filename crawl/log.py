"""Scrolling message log shared by the narrator and game systems."""
from collections import deque
from dataclasses import dataclass


@dataclass
class LogEntry:
    text: str
    style: str = ""
    speaker: str | None = None  # e.g. "SYSTEM AI"; rendered as a prefix


class GameLog:
    def __init__(self, maxlen: int = 300) -> None:
        self.entries: deque[LogEntry] = deque(maxlen=maxlen)

    def add(self, text: str, style: str = "", speaker: str | None = None) -> None:
        self.entries.append(LogEntry(text, style, speaker))

    def info(self, text: str) -> None:
        self.add(text, "white")

    def good(self, text: str) -> None:
        self.add(text, "green")

    def bad(self, text: str) -> None:
        self.add(text, "red")

    def loot(self, text: str) -> None:
        self.add(text, "yellow")
