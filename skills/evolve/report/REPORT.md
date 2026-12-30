# Report JSON

`scripts/render.py` validates this shape and rejects anything else.

```json
{
  "repo": "shop",
  "date": "2026-12-13",
  "scope": "internal/http and internal/ordering: 31 of the last 60 commits touch them",
  "candidates": [
    {
      "id": "collapse-order-intake",
      "title": "Collapse order intake into one module",
      "strength": "strong",
      "dependency": "local-substitutable",
      "files": ["internal/http/orders.go", "internal/ordering/validate.go", "internal/ordering/price.go"],
      "invariant": "Every accepted order must use the same pricing rules across all entry points.",
      "tradeoff": "A pricing outage now blocks every intake path. Test that retries cannot duplicate orders.",
      "problem": "Intake is split across three shallow modules, and pricing leaks into the HTTP handler.",
      "solution": "Validation and pricing move inside one Order intake module; the handler only calls it.",
      "wins": ["locality: intake bugs land in one module", "delete 2 pass-through modules"],
      "before": "flowchart LR\n  Handler --> Validate --> Price\n  Handler -.leak.-> Price",
      "after": "flowchart LR\n  Handler --> Intake[\"Order intake\"]",
      "adr": "Contradicts ADR 0007, but worth reopening: the split it chose now forces every caller to re-validate."
    }
  ],
  "top": { "id": "collapse-order-intake", "why": "Highest churn, and the only candidate whose tests shrink." }
}
```

| Field | Rule |
|---|---|
| `strength` | `strong`, `worth-exploring`, or `speculative` |
| `dependency` | `in-process`, `local-substitutable`, `ports-and-adapters`, or `mock` (see VOCABULARY.md) |
| `id` | lowercase slug, unique; `top.id` must name one |
| `problem`, `solution` | one sentence each. `solution` says what moves where; no entry points or signatures, which step 4 designs |
| `invariant`, `tradeoff` | State the requirement behind the design and a concrete downside or failure case with its mitigation. |
| `wins` | short phrases in vocabulary terms ("locality: …", "leverage: …", "interface shrinks to …"); never "cleaner" or "easier to maintain" |
| `before`, `after` | Mermaid source. Show the current problem and how the proposed design resolves it. Mark a leak with a dotted arrow whose only label says what leaks: `A -.pricing rules.-> B`. Never add a second label (`-.leak.->\|text\|`); Mermaid rejects it. |
| `adr` | optional; every other field is required. Only when the friction justifies reopening that ADR; say which ADR and why. |

Write the prose fields in the user's language. If a diagram needs a paragraph to be understood, redraw the diagram.
