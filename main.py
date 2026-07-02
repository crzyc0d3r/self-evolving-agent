"""Demo timeline for the self-evolving agent.

Day 0    : fresh agent; two complex tasks are solved the hard way and
           distilled into skills; memory records the lessons.
Day 1    : a similar task arrives; the agent loads the proven skill and
           finishes in a fraction of the tool calls.
Day 40   : one skill has gone unused for 40 days -> curator marks it stale.
Day 120  : still unused -> curator archives it (recoverable, never deleted).
           Pinned skills are exempt throughout.

All state lives under ./agent_home/ so you can inspect the files the demo
creates (SOUL.md, MEMORY.md, skills/*.md, snapshots/).
"""

from __future__ import annotations

import datetime as dt
import shutil
from pathlib import Path

from agent import MockAgent
from curator import Curator
from identity import ensure_default_soul

HOME = Path("agent_home")


def banner(title: str) -> None:
    print("\n" + "=" * 70)
    print(title)
    print("=" * 70)


def show(result) -> None:
    if result.used_skill:
        print(
            f"  task '{result.task}': {result.tool_calls} tool calls "
            f"(loaded skill '{result.used_skill}')"
        )
    else:
        note = (
            f" -> distilled into skill '{result.created_skill}'"
            if result.created_skill
            else ""
        )
        print(
            f"  task '{result.task}': {result.tool_calls} tool calls "
            f"(trial and error){note}"
        )


def main() -> None:
    if HOME.exists():
        shutil.rmtree(HOME)  # fresh demo run
    ensure_default_soul(HOME)
    agent = MockAgent(HOME)
    day0 = dt.date(2026, 1, 1)

    banner("Day 0: fresh agent, complex tasks solved the hard way")
    agent.memory.user.append("- prefers concise answers, Python, dark mode")
    show(agent.run_task(
        "deploy the docs site", {"deploy", "docs"}, base_cost=12, today=day0
    ))
    show(agent.run_task(
        "rotate the database credentials", {"rotate", "credentials"},
        base_cost=9, today=day0,
    ))
    show(agent.run_task(
        "rename a file", {"rename"}, base_cost=2, today=day0
    ))  # trivial: below the 5-call threshold, no skill created

    print("\nSkill catalog (level 0 disclosure):")
    print(agent.skills.catalog())

    banner("Day 1: similar task arrives -> proven procedure, fraction of cost")
    day1 = day0 + dt.timedelta(days=1)
    show(agent.run_task(
        "deploy the docs site again", {"deploy", "docs"},
        base_cost=12, today=day1,
    ))

    banner("System prompt assembled for the next session")
    print(agent.system_prompt())

    banner("Day 40: curator pass (stale detection)")
    curator = Curator(agent.skills, HOME)
    agent.skills.pin("credentials-rotate")  # protect from archival
    print("  pinned 'credentials-rotate' to protect it")
    for line in curator.run_pass(day0 + dt.timedelta(days=40)):
        print(f"  {line}")

    banner("Day 120: curator pass (archival, never deletion)")
    for line in curator.run_pass(day0 + dt.timedelta(days=120)):
        print(f"  {line}")

    print("\nFinal library state:")
    print(agent.skills.catalog())
    archived = sorted(p.name for p in agent.skills.archive_dir.glob("*.md"))
    print(f"archived (recoverable): {archived}")
    print(f"\ninspect the state under ./{HOME}/")


if __name__ == "__main__":
    main()
