# self-evolving-agent

A small, offline, from-scratch implementation of the **self-improving agent
loop** popularized by persistent personal agents such as
[Hermes Agent](https://github.com/NousResearch) (see the
[Hermes Agent docs](https://hermes-agent.nousresearch.com/docs)): an agent
that remembers across sessions, writes its own reusable skills, and prunes
them in the background — so it gets better the longer you use it.

Four mechanisms, each implemented as a separate, readable module:

1. **Identity (`SOUL.md`)** — a hand-authored file loaded into slot #1 of the
   system prompt: personality, style, hard limits. Static; falls back to a
   built-in default when missing. Everything the agent learns is framed by it.
2. **Capped Tier-1 memory** — two tiny Markdown files, `MEMORY.md`
   (2,200-char cap: environment notes, conventions, lessons) and `USER.md`
   (1,375-char cap: your profile). Injected as a frozen snapshot at session
   start; at ~80% capacity the store consolidates entries into denser lines
   before appending more.
3. **Self-evolving skills** — Markdown files with frontmatter serving as
   procedural memory, exposed with progressive disclosure (level 0 = names +
   descriptions; level 1 = full body on demand). Completing a complex task
   (5+ tool calls) with no matching skill distills the run into a new skill;
   the next similar task loads the proven procedure and finishes in a
   fraction of the calls. A `skill_manage` tool supports
   create / patch / edit / delete.
4. **The Curator (garbage collection)** — a maintenance pass with hard safety
   rules: snapshot the whole skills directory to tar.gz first; deterministic
   staleness transitions (30 days unused → stale, 90 days → archived); merge
   heavily-overlapping skills; **never** touch pinned or bundled skills;
   **never** hard-delete (worst case is a recoverable `.archive/`).

The LLM is mocked with a deterministic cost model so the whole loop runs
offline in under a second — the point is the *state machinery*, which is
exactly what transfers to a real agent. (The upstream ecosystem also layers an
offline evolutionary optimizer, GEPA, on top of this loop to validate skills
against execution traces; that lives outside the runtime and is out of scope
here.)

## Code map

| File | Responsibility |
|------|----------------|
| `identity.py` | `SOUL.md` loading + built-in default identity |
| `memory.py` | Size-capped `MEMORY.md` / `USER.md`, usage header, consolidation at 80%, snapshot for the prompt |
| `skills.py` | `Skill` (frontmatter Markdown), `SkillLibrary`, progressive disclosure, `skill_manage` actions, pin/archive |
| `curator.py` | Snapshot, stale/archive transitions, overlap-based consolidation, safety rules |
| `agent.py` | `MockAgent`: system-prompt assembly, task execution, the learn-a-skill trigger (5+ tool calls), 90-turn cap |
| `main.py` | Demo timeline: day 0 learning → day 1 reuse → day 40 stale → day 120 archive |

## Architecture

```mermaid
flowchart TD
    subgraph SystemPrompt[System prompt each session]
        SOUL[SOUL.md - slot 1]
        MEM[MEMORY.md + USER.md snapshot]
        CAT[Skill catalog - level 0]
    end
    SOUL --> A[MockAgent]
    MEM --> A
    CAT --> A
    A -->|complex task, no skill| TE[Trial and error<br/>5+ tool calls]
    TE -->|distill| SL[(SkillLibrary)]
    TE -->|lesson| MEMW[MemoryStore.append<br/>consolidate at 80%]
    A -->|similar task| LOAD[Level 1: load full skill]
    SL --> LOAD
    CUR[Curator pass] -->|snapshot tar.gz| SNAP[(snapshots/)]
    CUR -->|30d stale / 90d archive| SL
    CUR -.->|never touches| PIN[pinned and bundled skills]
```

## Run it

```bash
python main.py
```

Standard library only. All state is written under `./agent_home/`
(`SOUL.md`, `MEMORY.md`, `USER.md`, `skills/*.md`, `skills/.archive/`,
`snapshots/*.tar.gz`) so you can inspect every file the loop produces.

## What the demo shows

- The same task costs 12 simulated tool calls on day 0 and 4 on day 1,
  because the distilled skill replaces rediscovery.
- Trivial tasks (below the 5-call threshold) never pollute the library.
- The curator marks the unused skill stale at day 40 and archives it at day
  120 — while the pinned skill survives untouched and a tar.gz snapshot
  precedes every pass.

## Upstream projects

- Hermes Agent (NousResearch): <https://github.com/NousResearch>
- Hermes Agent documentation: <https://hermes-agent.nousresearch.com/docs>
