# Loop mode

`/evolve loop [scope] [max rounds]` is the user's authorization to select, implement and commit locally, for at most 3 rounds unless they give a number. It does not cover push, pull requests, merges into shared branches, deploys or anything the project's instructions forbid. Leave uncommitted work that is not yours untouched; if it overlaps the scope, use a separate worktree.

## Before the first round

Run the full test suite. If it fails or cannot run, stop and say so. Having no tests is a weak verification loop, not a reason to stop. On the default branch, create a branch such as `evolve/<scope>`; otherwise stay on the current one.

A passing suite is not enough to implement unattended. When the check in SKILL.md step 1 finds the verification loop weak, the round selects only its repair and records the rest as `deferred --delegated --until <the loop passes the check>`. Design changes start in the round whose check passes. If the repair needs the user's decision or cannot land, stop.

## One round

1. Follow SKILL.md steps 1 to 3 without `--open` and without asking. Examine the code as it is now, including what the previous round changed; do not reuse the previous report. Landings from this loop have seen no use yet, so leave their verdict to a later run, unless the cause is still there: that is `recurred`.
2. Set aside each candidate that needs the user's decision (below) and everything that requires it. Record those as `deferred --delegated --note <why it needs the user> --until <the answer needed>`. Record the rest of the recommended set as `selected --delegated`. If nothing was selected, stop.
3. Design it as in step 4, then implement it by the rules of step 5. Candidates with no shared files and no `requires` between them may run in parallel, one worktree each. Integrate and test them together before the next step.
4. Have a fresh agent that wrote none of it look for a counterexample: the invariant, the failure path, callers left on the old path, a guard that passes on the original defect. Without subagents, do this yourself as a separate pass and say so in the report. Fix what it finds in separate commits.
5. Record `landed` only when the full test suite, `verify` and the guard pass and you know of no regression, tested or not. If a candidate cannot get there, revert its commits, then record `deferred` with the reason as `--note` and the condition that would unblock it as `--until`.

## Stop

Stop when any of these holds:

- The round found no `strong` candidate apart from those set aside. When it found none at all, it writes no report, as in SKILL.md step 2.
- The round limit is reached.
- The verification loop is still weak after a round spent repairing it, or its repair is set aside.
- A cause that already had a guard came back. The diagnosis is wrong, and another round would repeat it.

## What needs the user's decision

A new or changed public contract, a change of stored data format, a migration, an irreversible operation, or contradicting an ADR. Making the code follow a contract the project already documents does not, but list the visible change in the report. Put the questions to the user together at the end, each with a recommended answer.

## Report

Per round: what landed, with commits, guards and check results; what was set aside, and why. Then the score line from `brief`, the open questions, and which stop condition ended the loop. If candidates are deferred or undecided, rerun `render <last report> --open`.
