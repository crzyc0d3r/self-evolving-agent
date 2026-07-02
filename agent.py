"""A mock agent with the self-improvement loop.

The loop: encounter a problem -> solve it through (simulated) trial and
error -> save the successful approach as a skill -> next time a similar
problem appears, load the skill and follow the proven procedure instead
of rediscovering it.

Skill creation triggers when the agent completes a complex task (5+ tool
calls) without a matching skill. Task execution is simulated with a fixed
tool-call cost model so the demo is deterministic and offline; swap
``simulate_solving`` for real LLM-driven execution to make it live.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass

from identity import load_soul
from memory import MemoryStore
from skills import SkillLibrary

SKILL_CREATION_THRESHOLD = 5  # tool calls
MAX_TURNS = 90  # hard cap per task; a stuck loop can't burn credits forever


@dataclass
class TaskResult:
    task: str
    tool_calls: int
    used_skill: str | None
    created_skill: str | None


class MockAgent:
    def __init__(self, home) -> None:
        self.soul = load_soul(home)
        self.memory = MemoryStore(home)
        self.skills = SkillLibrary(home)

    def system_prompt(self) -> str:
        """Slot 1: SOUL. Slot 2: memory snapshot. Slot 3: skill catalog."""
        return (
            f"{self.soul}\n\n{self.memory.snapshot()}\n\n"
            f"## SKILLS (level 0 catalog)\n{self.skills.catalog()}"
        )

    def run_task(
        self, task: str, keywords: set[str], base_cost: int, today: dt.date
    ) -> TaskResult:
        """Execute one task; learn a skill if it was complex and novel."""
        matching = self.skills.find_matching(keywords)
        if matching is not None:
            # Level 1 disclosure: load the proven procedure, skip rediscovery.
            self.skills.load_full(matching.name, today=today)
            tool_calls = max(2, base_cost // 3)
            return TaskResult(task, tool_calls, matching.name, None)

        # No skill: trial and error at full cost (capped).
        tool_calls = min(base_cost, MAX_TURNS)
        created = None
        if tool_calls >= SKILL_CREATION_THRESHOLD:
            name = "-".join(sorted(keywords))[:40]
            self.skills.manage(
                "create",
                name,
                description=f"Proven procedure for: {task}",
                body=(
                    f"Steps distilled from a successful {tool_calls}-call "
                    f"run of: {task}"
                ),
                today=today,
            )
            created = name
            self.memory.memory.append(
                f"- {today.isoformat()}: learned skill '{name}' from task '{task}'"
            )
        return TaskResult(task, tool_calls, None, created)
