---
date: 2026-12-30T21:30:00+09:00
status: accepted
agent: claude-opus-5-6
---

# evolve remembers outcomes, not findings

Runs of evolve accumulate in a repository, and later runs should profit from them. In 14 past reports from 7 repositories, 149 of the 196 files cited had changed by the next run (or, for the latest reports, by the day of the count), while reaching a report took only 2 to 5 minutes. One repository had met the same root cause in three runs. So evolve records what was chosen, what landed and whether it held, and does not cache what it read in the code.

## Considered options

- Cache findings and explore only the diff: mostly stale by the next run, and saves minutes at best.
- Keep a persistent ideal design: anchors later runs and gives up deriving it afresh, which is the point of the skill.
- Commit the ledger: a second source of truth. What must last is committed as guards, ADRs and `CONTEXT.md`.
- Store standing user preferences in the ledger: agent instruction files already do this.

## Consequences

- The history is local to one machine. Losing it costs speed, not correctness.
- If the recurrence rate does not fall in repositories with three or more runs, remove `cause`, `guard` and the checks built on them.
