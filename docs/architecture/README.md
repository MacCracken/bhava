# Architecture notes

Non-obvious constraints, quirks, and invariants that a reader cannot derive from the code alone.

Not decisions (those live in [`../adr/`](../adr/)) and not guides (those live in [`../guides/`](../guides/)). An item
here describes *how the world is*, not *what we chose* or *how to do something*.

## Items

- [`overview.md`](overview.md) — module map, data flow, consumers, dependency stack. It describes the Rust crate
  2.1.0 until M11 rewrites it for Cyrius.
- [`math.md`](math.md) — the mathematical reference for every algorithm and formula. 3.0 keeps 2.1.0's math (port plan
  D15), so it holds for the port; its citations are the reference scenarios of the plan's §6.2.

Numbered notes (`001-kebab-case-title.md`) are added the first time the port has a non-obvious invariant a reader
can't derive. Never renumber.
