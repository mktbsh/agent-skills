# Domain records

## While designing

- The user uses a term that conflicts with `CONTEXT.md`: say so at once. "`CONTEXT.md` defines Order as X; you seem to mean Y. Which?"
- A vague or overloaded term: propose one canonical term.
- Stress-test relationships with concrete edge-case scenarios that force a precise line between concepts.
- The user states how something works: check the code. Surface contradictions.

## CONTEXT.md

The project's domain vocabulary. Create it lazily, when the first term settles. Write in the language the file, or the project's docs, already use. Update it the moment a term settles; do not batch.

```md
# 用語

- **Order**: a **Customer**'s request to buy one or more products, from checkout until delivery. `internal/ordering`.
  _Avoid_: purchase, transaction
```

- One or two sentences per term. Say what it is, not how it is built.
- Bold other terms inside a definition.
- A trailing pointer to the owning module is allowed. Specs, implementation decisions, and scratch notes are not; they go to `docs/specs/`, ADRs, or `.context/`.
- Only concepts specific to this project. General programming concepts stay out.
- Pick one word per concept and list the rejected ones under `_Avoid_`.

Several bounded contexts: a root `CONTEXT-MAP.md` lists each context's file and how the contexts relate. Infer which context the topic belongs to, and ask when unclear.

## ADRs

Offer an ADR only when all three hold:

1. Hard to reverse.
2. Surprising without context: a reader would wonder why.
3. A real trade-off: genuine alternatives existed.

Typical subjects: architectural shape, integration between contexts, technology with lock-in, ownership and scope decisions (the explicit no's too), deliberate deviations from the obvious path, constraints invisible in the code, and non-obvious rejected alternatives, including an architecture change rejected for a load-bearing reason.

File: `docs/adr/NNNN-slug.md`, numbered one past the highest existing. Create `docs/adr/` lazily.

```md
---
date: 2026-12-13T16:30:00+09:00
status: accepted
agent: <the actual model you run as; never invent one>
---

# <Short decision title>

<1–3 sentences: context, decision, why.>
```

- Match the repo's existing front-matter keys and language when they differ (some repos use `agent_model`).
- Add `## Considered options` or `## Consequences` only when they carry information a reader needs.
- A later decision replaces an ADR: write the new ADR, name the old approach in its considered options, and set the old one's status to `superseded by NNNN`.
