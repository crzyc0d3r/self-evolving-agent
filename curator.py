"""The Curator: garbage collection for agent-created skills.

Without maintenance, self-created skills pile up into dozens of narrow,
overlapping playbooks that waste tokens. The Curator keeps the library
clean with strict safety rules:

* Deterministic transitions first (no LLM): skills unused for 30 days are
  marked stale; unused for 90 days they are archived.
* It never touches bundled/pinned skills, and it never hard-deletes --
  the worst outcome is archival to ``skills/.archive/``, which is
  reversible.
* Before every pass, it snapshots the whole skills directory to a
  tar.gz so any pass can be rolled back with one call.

A real system adds an LLM review phase (keep / patch / consolidate /
archive per skill); here a heuristic merges skills whose descriptions
overlap heavily, standing in for that phase deterministically.
"""

from __future__ import annotations

import datetime as dt
import tarfile
from pathlib import Path

from skills import Skill, SkillLibrary

STALE_DAYS = 30
ARCHIVE_DAYS = 90


class Curator:
    def __init__(self, library: SkillLibrary, home: Path) -> None:
        self.library = library
        self.snapshot_dir = home / "snapshots"

    def snapshot(self, today: dt.date) -> Path:
        """tar.gz the skills directory before any pass (rollback point)."""
        self.snapshot_dir.mkdir(parents=True, exist_ok=True)
        out = self.snapshot_dir / f"skills-{today.isoformat()}.tar.gz"
        with tarfile.open(out, "w:gz") as tar:
            tar.add(self.library.dir, arcname="skills")
        return out

    def run_pass(self, today: dt.date) -> list[str]:
        """One curator pass. Returns a log of actions taken."""
        log: list[str] = [f"snapshot: {self.snapshot(today).name}"]

        # Phase 1: deterministic staleness transitions.
        for skill in self.library.all_skills():
            if skill.pinned or skill.created_by == "bundled":
                continue
            idle = (today - skill.last_used).days
            if idle >= ARCHIVE_DAYS:
                self.library.archive(skill.name)
                log.append(
                    f"archived '{skill.name}' (unused {idle} days) -> .archive/"
                )
            elif idle >= STALE_DAYS:
                log.append(f"marked '{skill.name}' stale (unused {idle} days)")

        # Phase 2: consolidation review (mock heuristic for the LLM phase).
        remaining = [
            s
            for s in self.library.all_skills()
            if s.created_by == "agent" and not s.pinned
        ]
        merged: set[str] = set()
        for i, a in enumerate(remaining):
            for b in remaining[i + 1 :]:
                if a.name in merged or b.name in merged:
                    continue
                if self._overlap(a, b) >= 0.6:
                    keeper, loser = (a, b) if a.use_count >= b.use_count else (b, a)
                    keeper.body += f"\n\n## Merged from {loser.name}\n{loser.body}"
                    keeper.description = (
                        f"{keeper.description} (consolidated with {loser.name})"
                    )
                    self.library.save(keeper)
                    self.library.archive(loser.name)
                    merged.add(loser.name)
                    log.append(
                        f"consolidated '{loser.name}' into '{keeper.name}'"
                    )
        if len(log) == 1:
            log.append("nothing to do; library is clean")
        return log

    @staticmethod
    def _overlap(a: Skill, b: Skill) -> float:
        """Jaccard overlap of description word sets."""
        wa = set(a.description.lower().split())
        wb = set(b.description.lower().split())
        if not wa or not wb:
            return 0.0
        return len(wa & wb) / len(wa | wb)
