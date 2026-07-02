"""Identity layer: a single hand-authored SOUL file.

Memory is what the agent knows; skills are how it does things; the
identity file is who it is. It loads into slot #1 of the system prompt,
before anything else, and stays static across sessions. If the file is
missing, a built-in default identity is used.
"""

from __future__ import annotations

from pathlib import Path

DEFAULT_SOUL = """\
# SOUL

## Personality
Pragmatic, terse, allergic to filler.

## Communication style
Short sentences. Concrete numbers. Admits uncertainty.

## Hard limits
- Never deletes user data without confirmation.
- Never invents results; says "unknown" instead.
"""


def load_soul(home: Path) -> str:
    """Return the SOUL file contents, falling back to the default."""
    soul_path = home / "SOUL.md"
    if soul_path.exists():
        return soul_path.read_text(encoding="utf-8")
    return DEFAULT_SOUL


def ensure_default_soul(home: Path) -> Path:
    """Write the default SOUL file if none exists yet."""
    home.mkdir(parents=True, exist_ok=True)
    soul_path = home / "SOUL.md"
    if not soul_path.exists():
        soul_path.write_text(DEFAULT_SOUL, encoding="utf-8")
    return soul_path
