# Architecture Decision Records

Decisions about bhava — what we chose, the context, and the consequences we accept. Use these when a future reader
would reasonably ask *"why did we do it this way?"*

## Conventions

- **Filename**: `NNN-kebab-case-title.md`, zero-padded to three digits. Never renumber.
- **One decision per ADR.** If a decision supersedes a prior one, add a new ADR and set the old one's status to
  `Superseded by NNN`.
- **Status lifecycle**: `Proposed` → `Accepted` → (optionally) `Superseded` or `Deprecated`.
- Use [`template.md`](template.md) as the starting point.

## ADR vs. architecture note vs. guide

| Kind | Lives in | Answers |
|---|---|---|
| ADR | `docs/adr/` | *Why did we choose X over Y?* |
| Architecture note | `docs/architecture/` | *What non-obvious constraint is true about the code?* |
| Guide | `docs/guides/` | *How do I do X?* |

## Index

001–007 were written for the Rust crate (1.x–2.1.0). Each still describes behavior the port keeps, since 3.0 matches
2.1.0; their code and API references are Rust's until the port rewrites them.

| # | Decision | Status |
|---|---|---|
| [001](001-fixed-array-over-hashmap.md) | Fixed array over HashMap for trait storage | Accepted |
| [002](002-cosine-over-euclidean.md) | Cosine similarity for compatibility scoring | Accepted |
| [003](003-cause-tagged-decay.md) | Cause-tagged decay for emotional state | Accepted |
| [004](004-occ-appraisal-model.md) | OCC appraisal model for goal-aware emotions | Accepted |
| [005](005-pluggable-storage.md) | Pluggable storage via the `BhavaStore` trait | Accepted |
| [006](006-sentiment-feature-activates-mood.md) | The sentiment feature activates mood | Accepted |
| [007](007-non-finite-input-policy.md) | Non-finite input policy | Accepted |
| [008](008-cyrius-port-rust-spec-accuracy-reference.md) | Port to Cyrius: Rust 2.1.0 is the functional spec, accuracy is the reference, f32 first (D1–D19) | Accepted |

The port's remaining ADRs are written during M0 (plan §5 step 2): 009 the divergences from 2.1.0, 010 correct
rounding at both precisions, 011 JSON, 012 the two tiers, 013 storage on patra, 014 time and text.
