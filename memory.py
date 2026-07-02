"""Tier-1 memory: two tiny, size-capped Markdown files.

* ``MEMORY.md`` (2,200-char cap) -- notes about the environment, project
  conventions, tool quirks, lessons learned.
* ``USER.md`` (1,375-char cap) -- the user's profile and preferences.

Both are injected into the system prompt as a frozen snapshot at session
start; writes persist to disk immediately but only appear in the prompt
next session. When a file passes ~80% of its cap the agent must
consolidate: merge related entries into denser lines so only useful
information survives. The consolidation here is a deterministic mock
(deduplicate + keep newest first); a real agent would use an LLM pass.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

MEMORY_CAP = 2_200
USER_CAP = 1_375
CONSOLIDATE_AT = 0.80


@dataclass
class MemoryFile:
    path: Path
    cap: int

    def read(self) -> str:
        if self.path.exists():
            return self.path.read_text(encoding="utf-8")
        return ""

    @property
    def usage(self) -> float:
        return len(self.read()) / self.cap

    def header_line(self) -> str:
        """The usage line an agent would show in its system prompt header."""
        return f"{self.path.name}: {self.usage:.0%} of {self.cap} chars"

    def append(self, entry: str) -> None:
        """Append an entry, consolidating first if near capacity."""
        text = self.read()
        if (len(text) + len(entry) + 1) / self.cap > CONSOLIDATE_AT:
            text = self._consolidate(text)
        new_text = (text + "\n" + entry).strip() + "\n"
        if len(new_text) > self.cap:
            # hard cap: drop oldest lines until it fits
            lines = new_text.splitlines()
            while lines and len("\n".join(lines)) + 1 > self.cap:
                lines.pop(0)
            new_text = "\n".join(lines) + "\n"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(new_text, encoding="utf-8")

    @staticmethod
    def _consolidate(text: str) -> str:
        """Mock consolidation: dedupe lines, keep the most recent version.

        A real implementation asks the model to merge related entries
        into denser ones. Deterministic stand-in: iterate newest-first,
        keep the first occurrence of each normalized line, drop the rest.
        """
        seen: set[str] = set()
        kept: list[str] = []
        for line in reversed(text.splitlines()):
            key = line.strip().lower()
            if not key or key in seen:
                continue
            seen.add(key)
            kept.append(line)
        return "\n".join(reversed(kept))


class MemoryStore:
    """The two Tier-1 files plus a snapshot loader."""

    def __init__(self, home: Path) -> None:
        self.memory = MemoryFile(home / "MEMORY.md", MEMORY_CAP)
        self.user = MemoryFile(home / "USER.md", USER_CAP)

    def snapshot(self) -> str:
        """Frozen snapshot for the system prompt at session start."""
        return (
            f"<!-- {self.memory.header_line()} | {self.user.header_line()} -->\n"
            f"## MEMORY\n{self.memory.read()}\n## USER\n{self.user.read()}"
        )
