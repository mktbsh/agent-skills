# Loop mode

`/evolve loop [scope] [max rounds]` is the user's authorization to select, implement and commit locally, for at most 3 rounds unless they give a number. It does not cover push, pull requests, merges into shared branches, deploys or anything the project's instructions forbid. Work on a branch, never directly on the default branch. Leave uncommitted work that is not yours untouched; if it overlaps the scope, use a separate worktree.

## One round

1. Follow SKILL.md steps 1 to 3 without `--open` and without asking. Judge earlier landings first.
2. Select the recommended set, minus anything a stop condition covers. Record each with `--delegated`.
3. Design it as in step 4, then implement it by the rules of step 5. Candidates with no shared files and no `requires` between them may run in parallel, one worktree each. Integrate and test them together before the next step.
4. Have a fresh agent that wrote none of it look for a counterexample: the invariant, the failure path, callers left on the old path, a guard that passes on the original defect. Without subagents, do this yourself as a separate pass and say so in the report. Fix what it finds.
5. Record `landed` only when the full test suite, `verify` and the guard pass. If a candidate cannot get there, revert its commits, then record `deferred` with the reason and the condition that would unblock it.

## Stop

Stop before the next round when any of these holds:

- No `strong` candidate remains.
- The round limit is reached.
- A cause that already had a guard came back. The diagnosis is wrong, and another round would repeat it.
- The full test suite was failing before you started, or you cannot run it.

Set a candidate aside, and continue with those that do not depend on it, when it needs a decision about public behavior, stored data, a migration, an irreversible operation or a contradicted ADR. Put these questions to the user together at the end, each with a recommended answer.

## Report

Per round: what landed, with commits, guards and check results; what was set aside, and why. Then the score line from `brief`, the open questions, and which stop condition ended the loop. Open the last HTML report only if it holds undecided candidates.
