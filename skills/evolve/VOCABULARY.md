# Vocabulary

Use these terms exactly. Do not substitute component, service, or unit for module; API or signature for interface; boundary for seam; layer or wrapper for module.

## Terms

**Module**: anything with an interface and an implementation, at any scale: a function, type, package, or a slice across tiers.

**Interface**: everything a caller must know to use the module correctly: types, invariants, ordering constraints, error modes, required configuration, performance characteristics. Wider than a type signature or an `interface` keyword.

**Implementation**: the code inside a module.

**Depth**: behaviour a caller or test can exercise per unit of interface it must learn. **Deep**: much behaviour behind a small interface. **Shallow**: an interface nearly as complex as the implementation. Not a ratio of lines, which rewards padding.

**Seam** (Feathers): a place where behaviour can change without editing that place; where a module's interface lives. Placing the seam is its own decision, separate from what goes behind it.

**Adapter**: a concrete thing that satisfies an interface at a seam. Names a role, not a size.

**Leverage**: what callers get from depth. One implementation pays back across N call sites and M tests.

**Locality**: what maintainers get from depth. Change, bugs, knowledge, and verification concentrate in one module.

## Principles

- **Depth belongs to the interface.** A deep module may be built from small parts with internal seams for its own tests. Do not expose internal seams through the interface.
- **Deletion test.** Imagine deleting the module. Complexity vanishes: it was a pass-through. Complexity reappears across callers: it earns its keep.
- **The interface is the test surface.** Callers and tests cross the same seam. Needing to test past the interface means the module has the wrong shape.
- **One adapter is a hypothetical seam; two make it real.** Add a seam only when something varies across it, typically production and test.
- When shrinking an interface, ask: fewer entry points? Simpler parameters? More hidden inside?

## Dependency categories

When designing a selected candidate, classify its dependencies. The category decides how you test across the proposed seam.

| Category | Examples | Deepening |
|---|---|---|
| `in-process` | pure computation, in-memory state | Merge and test through the new interface. No adapter. |
| `local-substitutable` | PGLite for Postgres, in-memory filesystem | Test with the stand-in in the suite. The seam stays internal. |
| `ports-and-adapters` | your own services over the network | Define a port at the seam. Production uses an HTTP, gRPC, or queue adapter; tests use an in-memory adapter. |
| `mock` | third-party services (Stripe, Twilio) | Inject the external dependency as a port; tests use a mock adapter. |

## Tests when deepening a module

Replace, don't layer. Write tests at the deepened module's interface and delete the old tests on the shallow modules it absorbed. Assert observable behavior, not implementation:

- Assert what a caller can see: return values, errors, persisted state, messages sent to external systems.
- Do not assert which internal function ran, in what order, or the shape of private state.
- Replace a dependency only at a real seam. Do not mock modules you own that sit behind the interface.
- Check: a refactor that preserves behavior must leave the test passing, and breaking the behavior must fail it.
