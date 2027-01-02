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
| [009](009-port-api-divergences.md) | Where the Cyrius port differs from Rust 2.1.0: the divergence register (rows 1–36) | Accepted; its rule on items not carried awaits the maintainer |
| [010](010-correct-rounding-at-both-precisions.md) | Correct rounding at both precisions | Accepted |
| [011](011-json-byte-compatible-with-2x.md) | JSON: hand-written codecs, byte-compatible with 2.x | Accepted |
| [012](012-two-precision-tiers-f32-first.md) | Two precision tiers, f32 first | Accepted; Decision 3's M1a twin timing awaits the maintainer |
| [013](013-storage-on-patra.md) | Storage: `trait BhvStore` and `BhvPatraStore` on patra | Accepted |
| [014](014-time-and-text.md) | Time and text: `BhvTime`, RFC 3339, generated Unicode tables | Accepted |
| [015](015-generated-field-address-helpers.md) | Generated field-address helpers, symbolic in the f32 tier | Proposed (M3 part 2) |
| [016](016-two-results-rounded-once.md) | A blended mood and the compatibility are rounded once | Accepted |
| [017](017-a-mood-at-a-time.md) | A mood at a time: what is left after so many half-lives, rounded once | Accepted |

008–014 were written at M0 (plan §5 step 2) and reconciled with each other and the plan on 2026-12-07.
