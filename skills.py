"""Skill library: Markdown files with YAML-ish frontmatter.

Skills are the agent's procedural memory. To keep token costs low they
use progressive disclosure:

* Level 0 -- the agent sees only names + one-line descriptions (catalog);
* Level 1 -- it loads a skill's full body when it actually needs it.

The ``skill_manage`` tool supports create / patch / edit / delete, and the
library tracks ``last_used`` and ``created_by`` so the curator can do its
garbage-collection pass later.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Skill:
    name: str
    description: str
    body: str
    created_by: str = "agent"  # "agent" | "bundled"
    pinned: bool = False
    last_used: dt.date = dt.date.today()
    use_count: int = 0

    def to_markdown(self) -> str:
        return (
            "---\n"
            f"name: {self.name}\n"
            f"description: {self.description}\n"
            f"created_by: {self.created_by}\n"
            f"pinned: {str(self.pinned).lower()}\n"
            f"last_used: {self.last_used.isoformat()}\n"
            f"use_count: {self.use_count}\n"
            "---\n\n"
            f"{self.body}\n"
        )

    @classmethod
    def from_markdown(cls, text: str) -> "Skill":
        lines = text.splitlines()
        assert lines and lines[0] == "---", "missing frontmatter"
        meta: dict[str, str] = {}
        i = 1
        while i < len(lines) and lines[i] != "---":
            key, _, value = lines[i].partition(":")
            meta[key.strip()] = value.strip()
            i += 1
        body = "\n".join(lines[i + 1 :]).strip()
        return cls(
            name=meta["name"],
            description=meta["description"],
            body=body,
            created_by=meta.get("created_by", "agent"),
            pinned=meta.get("pinned", "false") == "true",
            last_used=dt.date.fromisoformat(meta["last_used"]),
            use_count=int(meta.get("use_count", "0")),
        )


class SkillLibrary:
    def __init__(self, home: Path) -> None:
        self.dir = home / "skills"
        self.archive_dir = self.dir / ".archive"
        self.dir.mkdir(parents=True, exist_ok=True)

    # -- storage -----------------------------------------------------
    def _path(self, name: str) -> Path:
        return self.dir / f"{name}.md"

    def save(self, skill: Skill) -> None:
        self._path(skill.name).write_text(skill.to_markdown(), encoding="utf-8")

    def load(self, name: str) -> Skill:
        return Skill.from_markdown(self._path(name).read_text(encoding="utf-8"))

    def all_skills(self) -> list[Skill]:
        return [
            Skill.from_markdown(p.read_text(encoding="utf-8"))
            for p in sorted(self.dir.glob("*.md"))
        ]

    # -- progressive disclosure ---------------------------------------
    def catalog(self) -> str:
        """Level 0: names + descriptions only."""
        lines = [
            f"- {s.name}: {s.description}" + (" [pinned]" if s.pinned else "")
            for s in self.all_skills()
        ]
        return "\n".join(lines) if lines else "(no skills yet)"

    def load_full(self, name: str, today: dt.date | None = None) -> str:
        """Level 1: full skill body; records the use."""
        skill = self.load(name)
        skill.last_used = today or dt.date.today()
        skill.use_count += 1
        self.save(skill)
        return skill.body

    def find_matching(self, task_keywords: set[str]) -> Skill | None:
        for skill in self.all_skills():
            haystack = f"{skill.name} {skill.description}".lower()
            if any(kw in haystack for kw in task_keywords):
                return skill
        return None

    # -- skill_manage tool actions ------------------------------------
    def manage(self, action: str, name: str, **kwargs) -> str:
        if action == "create":
            skill = Skill(
                name=name,
                description=kwargs["description"],
                body=kwargs["body"],
                created_by=kwargs.get("created_by", "agent"),
                last_used=kwargs.get("today", dt.date.today()),
            )
            self.save(skill)
            return f"created skill '{name}'"
        if action == "patch":  # targeted fix, token-efficient
            skill = self.load(name)
            skill.body = skill.body.replace(kwargs["find"], kwargs["replace"])
            self.save(skill)
            return f"patched skill '{name}'"
        if action == "edit":  # full rewrite
            skill = self.load(name)
            skill.body = kwargs["body"]
            self.save(skill)
            return f"rewrote skill '{name}'"
        if action == "delete":
            self._path(name).unlink()
            return f"deleted skill '{name}'"
        raise ValueError(f"unknown skill_manage action: {action}")

    def pin(self, name: str) -> None:
        skill = self.load(name)
        skill.pinned = True
        self.save(skill)

    def archive(self, name: str) -> None:
        self.archive_dir.mkdir(parents=True, exist_ok=True)
        src = self._path(name)
        src.rename(self.archive_dir / src.name)
