---
name: deepen
description: Find deepening opportunities in a codebase (shallow modules, leaky seams, code that is hard to test through its interface), show them as a visual report, then design the one the user picks. Use only when the user invokes /deepen or asks for this review by name.
disable-model-invocation: true
---

# Deepen

Turn shallow modules into deep ones: more behaviour behind a smaller interface, so change, bugs, and tests concentrate at one seam.

Read [VOCABULARY.md](VOCABULARY.md) before step 2. Use its architecture terms and the project's `CONTEXT.md` domain terms in everything you write. Say "the Order intake module", not "the OrderService" or "the order component".

## 1. Scope

- The user named a module, subsystem, or pain point: take it and skip the inference.
- Otherwise find the hot spots. Deepening pays back through future changes, so weight recently changed areas:
  `git log --since="6 months ago" --name-only --format= | sort | uniq -c | sort -rn | head -40`
  No clear hot spot: widen the window.
- Read `CONTEXT.md` (or `CONTEXT-MAP.md` and the per-context files) and the ADRs under `docs/adr/` that touch the scope. Check earlier architecture work on this repo: past reports under `.context/deepen/`, design docs under `docs/`, and any task tracker or wiki the user has made available (issues, project notes). Skip sources that do not exist. Do not re-propose what an ADR or earlier decision already rejected.

## 2. Explore

Spawn one `pstack:poteto-agent` with a fresh context, following poteto-mode's kickoff rules. Pass the scope, the absolute paths of VOCABULARY.md and `CONTEXT.md`, and this list. Without subagents, do it inline.

Report friction, not a checklist pass:

- Understanding one concept means bouncing between many small modules.
- An interface nearly as complex as its implementation (shallow).
- Pure functions extracted for testability while the bugs live in how they are called (no locality).
- Coupled modules leaking across their seam.
- Code that is untested, or hard to test through its current interface.

Apply the deletion test to every suspect. Keep a candidate only when deleting the module would concentrate complexity rather than move it. Do not propose interfaces yet.

No candidate survives: skip the report, tell the user what you checked and why nothing qualifies, and offer to widen the scope. Unused code is cleanup, not deepening.

## 3. Report

Write the candidates to `.context/deepen/<YYYYMMDD-HHMM>.json` in the worktree, in the shape [report/REPORT.md](report/REPORT.md) defines. Then run:

```sh
python3 <this skill's dir>/scripts/render.py <json path> --open
```

It validates the JSON, writes a sibling `.html` from [report/viewer.html](report/viewer.html), and opens it. Fix validation errors in the JSON. Never edit the generated HTML.

Give the user the absolute HTML path, the top recommendation in one line, and ask which candidate to explore. Stop until they pick.

## 4. Design the chosen candidate

Run the **grilling** skill over the candidate's design tree: constraints, dependency category ([VOCABULARY.md](VOCABULARY.md#dependency-categories)), what hides behind the seam, and which tests survive. Answer from the code whatever the code can answer.

- Alternative interfaces wanted, or no clear winner: run **pstack:arena** with candidates constrained to (a) 1–3 entry points, (b) the most common caller made trivial, and (c) ports & adapters, only when a cross-seam dependency exists. Compare on depth, locality, and seam placement, then recommend one.
- Sketch the chosen interface with **pstack:architect** before any code.
- The design is contested: **pstack:interrogate**.

Record decisions as they settle, per [DOMAIN.md](DOMAIN.md):

- A deepened module named after a concept missing from `CONTEXT.md`, or a term sharpened in conversation: update `CONTEXT.md` now.
- The user rejects a candidate for a reason a future run would need: offer an ADR so the candidate is not proposed again. Skip ephemeral reasons ("not now").
- A design decision that meets the ADR bar: write the ADR.

## 5. Hand off

End with the chosen design and the `CONTEXT.md` and ADR changes you made. Implementation is separate work. It needs the user's go-ahead and runs through poteto-mode's Refactoring playbook. Offer to record candidates kept for later wherever the user tracks work (an issue, a task list, a note in `docs/`), and create it only when the user agrees and names the place. The JSON and HTML stay in `.context/`.
