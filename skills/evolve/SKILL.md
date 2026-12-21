---
name: evolve
description: Derive an ideal architecture from first principles, compare it with the current system, and report meaningful architectural improvements. Use only when the user invokes /evolve or asks for this review by name.
disable-model-invocation: true
---

# Evolve

Ask how you would design the system today and which changes would bring it closer to that design. Consider deep modules alongside simpler data flows, clearer ownership and eliminating unnecessary work.

Read [VOCABULARY.md](VOCABULARY.md) before step 2. Use its architecture terms and the project's `CONTEXT.md` domain terms in everything you write. Say "the Order intake module", not "the OrderService" or "the order component".

## 1. Scope

- The user named a module, subsystem, or pain point: take it and skip the inference.
- Otherwise find the hot spots. Weight recently changed areas:
  `git log --since="6 months ago" --name-only --format= | sort | uniq -c | sort -rn | head -40`
  No clear hot spot: widen the window.
- Read `CONTEXT.md` (or `CONTEXT-MAP.md` and the per-context files) and the ADRs under `docs/adr/` that touch the scope. Check earlier architecture work on this repo: past reports under `.context/evolve/`, design docs under `docs/`, and any task tracker or wiki the user has made available (issues, project notes). Skip sources that do not exist. Do not re-propose what an ADR or earlier decision already rejected.

## 2. Explore

Spawn one `pstack:poteto-agent` with a fresh context, following poteto-mode's kickoff rules. Pass the scope, the absolute paths of VOCABULARY.md and `CONTEXT.md`, and this list. Without subagents, do it inline.

Trace real callers, state ownership, side effects and failure paths. Collect evidence of friction:

- Conflicting sources of truth, repeated work or failure recovery split across owners.
- Understanding one concept means bouncing between many small modules.
- An interface nearly as complex as its implementation (shallow).
- Pure functions extracted for testability while the bugs live in how they are called (no locality).
- Coupled modules leaking across their seam.
- Code that is untested, or hard to test through its current interface.

### Derive the ideal design

1. **First principles.** State the user outcome, invariants and observable contracts. Separate required constraints from historical choices. Check each against code, tests and decisions. Preserve active commitments.
2. **Start from scratch.** Given those requirements, design the simplest system you would build today. Ignore development effort, migration cost and sunk work during design and ranking. Try removing a responsibility, dependency or abstraction before adding one.
3. **Think across the system.** Trace a common operation and a failure through callers, storage and downstream consumers. Identify who owns each decision and how recovery works. Account for runtime cost, reliability, performance, security, cognitive load and long-term maintenance.
4. **Challenge the design.** Find a concrete counterexample. Compare with keeping the current design and a simpler alternative. Apply the deletion test to existing and proposed modules. Reject changes that merely shift complexity to callers, create speculative layers or make failures harder to isolate.
5. **Derive candidates from the gap.** Connect each proposed change to an observed problem and a verifiable improvement in behavior, ownership or complexity. Rank by system-wide benefit and evidence. Identify compatible recommendations, prerequisites and mutually exclusive alternatives. Keep signatures for step 4.

If the current design wins or no meaningful gap survives, skip the report and explain what you checked and why no change is warranted. Stop here.

## 3. Report

Write the candidates to `.context/evolve/<YYYYMMDD-HHMM>.json` in the worktree, in the shape [report/REPORT.md](report/REPORT.md) defines. Then run:

```sh
python3 <this skill's dir>/scripts/render.py <json path> --open
```

It validates the JSON, writes a sibling `.html` from [report/viewer.html](report/viewer.html), and opens it. Fix validation errors in the JSON. Never edit the generated HTML.

Give the absolute HTML path and summarize the recommended set, including dependencies and conflicts. Recommend at most one option per conflict. Accept one, several or all recommendations. Honor prior selections or delegation immediately. Otherwise ask once which to take forward.

## 4. Design and plan the selected changes

Work through the selected set together. Resolve constraints, dependency categories, hidden decisions and surviving tests from evidence. Compare plausible interfaces for locality and depth. Sketch the preferred interface, its common caller and a regression test for the failure case. Check interactions across selections.

Use **grilling** only on explicit request. Ask only about unresolved requirements, public behavior or consequential trade-offs with no clear winner. Batch independent questions with recommended answers and continue unaffected work. State assumptions for routine choices.

Only now consider delivery effort. Plan a safe implementation order, migration steps where needed, verification and rollback. Explain any temporary divergence from the ideal and how to remove it.

Record decisions as they settle, per [DOMAIN.md](DOMAIN.md):

- A redesigned module named after a concept missing from `CONTEXT.md`, or a term sharpened in conversation: update `CONTEXT.md` now.
- The user rejects a candidate for a reason a future run would need: offer an ADR so the candidate is not proposed again. Skip ephemeral reasons ("not now").
- A design decision that meets the ADR bar: write the ADR.

## 5. Hand off

End with the chosen design, implementation plan and the `CONTEXT.md` and ADR changes you made. Implementation is separate work. It needs the user's go-ahead and runs through poteto-mode's Refactoring playbook. Offer to record candidates kept for later wherever the user tracks work (an issue, a task list, a note in `docs/`), and create it only when the user agrees and names the place. The JSON and HTML stay in `.context/`.
