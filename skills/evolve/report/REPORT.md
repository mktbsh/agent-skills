# Report JSON

`scripts/evolve.py render` validates this shape and rejects anything else. Run it inside the repository under review, on a report in the history directory that `brief` prints.

```json
{
  "repo": "shop",
  "date": "2026-12-13",
  "commit": "4f1c9e2",
  "scope": "internal/http and internal/ordering: 31 of the last 60 commits touch them",
  "candidates": [
    {
      "id": "collapse-order-intake",
      "title": "Collapse order intake into one module",
      "strength": "strong",
      "cause": "rule-enforced-per-entry-point",
      "evidence": [
        { "at": "internal/http/orders.go:88", "saw": "The handler applies the discount before calling Validate." },
        { "at": "internal/ordering/price.go:41-57", "saw": "The same discount rule, without the member exception." }
      ],
      "invariant": "Every accepted order must use the same pricing rules across all entry points.",
      "tradeoff": "A pricing outage now blocks every intake path. Test that retries cannot duplicate orders.",
      "problem": "Intake is split across three shallow modules, and pricing leaks into the HTTP handler.",
      "solution": "Validation and pricing move inside one Order intake module; the handler only calls it.",
      "verify": "The table test of discount cases passes through both entry points with one expected price.",
      "guard": { "kind": "structure", "what": "Only the Order intake module can construct a priced order." },
      "wins": ["locality: intake bugs land in one module", "delete 2 pass-through modules"],
      "before": "flowchart LR\n  Handler --> Validate --> Price\n  Handler -.leak.-> Price",
      "after": "flowchart LR\n  Handler --> Intake[\"Order intake\"]",
      "adr": "Contradicts ADR 0007, but worth reopening: the split it chose now forces every caller to re-validate."
    }
  ],
  "recommended": { "ids": ["collapse-order-intake"], "why": "Highest churn, and the only candidate whose tests shrink." }
}
```

| Field | Rule |
|---|---|
| `commit` | the revision you examined; `git rev-parse HEAD` |
| `cause` | slug for the root cause, general enough to match the same mistake elsewhere: `rule-enforced-per-entry-point`, not `discount-bug`. Reuse a slug from `brief` when it fits. |
| `guard` | what makes the cause hard to reintroduce. `kind`: `structure` (the mistake cannot be written), `type`, `test`, `lint` or `none`; prefer the earlier ones. With `none`, `what` says why nothing is worth adding. |
| `recurs` | required when an earlier run already landed a fix for this `cause`: why that fix did not end it. `guard` cannot be `none` then. |
| `reopens` | required when an earlier run rejected this `id`: what changed since. |
| `evidence` | the observations that decide the case, not every file touched. `at` is `path:line` or `path:from-to`, relative to the repository root, and must exist at `commit` or in the working tree. Use an absolute path for a file outside the repository. |
| `verify` | the check that will show the improvement was delivered: what is run and what it must show |
| `strength` | `strong`, `worth-exploring`, or `speculative` |
| `id` | lowercase slug, unique |
| `recommended` | the set to adopt together, in adoption order, including candidates that still need an answer from the user. It contains every prerequisite of its members, each before what needs it, and no conflicting pair. |
| `requires`, `conflicts` | optional lists of candidate ids. `requires`: cannot be adopted without them. `conflicts`: mutually exclusive; state it on either side. Mere ordering preference is neither. |
| `problem`, `solution` | one sentence each. `solution` says what moves where; no entry points or signatures, which step 4 designs |
| `invariant`, `tradeoff` | State the requirement behind the design and a concrete downside or failure case with its mitigation. |
| `wins` | short phrases in vocabulary terms ("locality: …", "leverage: …", "interface shrinks to …"); never "cleaner" or "easier to maintain" |
| `before`, `after` | Mermaid source. Show the current problem and how the proposed design resolves it. Mark a leak with a dotted arrow whose only label says what leaks: `A -.pricing rules.-> B`. Never add a second label (`-.leak.->\|text\|`); Mermaid rejects it. |
| `adr` | optional, as are `requires`, `conflicts`, `recurs` and `reopens`; every other field is required. Only when the friction justifies reopening that ADR; say which ADR and why. |

Write the prose fields in the user's language. If a diagram needs a paragraph to be understood, redraw the diagram.
