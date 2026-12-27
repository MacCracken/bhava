# Threat Model

bhava 3 (Cyrius). The Rust crate 2.1.0's model is in `rust-old/docs/`.

## Trust Boundaries

- **Trusts**: the calling program, for authorization and for the content it asks bhava to compose into prompts
- **Does not trust**: JSON documents, Markdown profiles, text for sentiment analysis (whole or streamed), the 2.x
  export file the store imports, and the `BHAVA_LOG` environment variable

## Attack Surface

| Area | Risk | Mitigation |
|------|------|------------|
| Prompt composition | Injection via trait, identity or spirit content | Consumer responsibility; bhava composes text, the caller validates before sending it to a model |
| Text output | Overrunning the caller's buffer | Every writer appends to a builder only as far as its capacity allows, never grows it, and returns the length the whole text needs |
| JSON readers | Crafted documents | The JSON layer checks the whole document before a field is read: UTF-8 by Rust's rules (inside unknown members too), raw control bytes, nesting past 512 levels (a level takes up to about 1 KiB of the caller's stack) and lone surrogate escapes are refused, and so is a repeated field of a type (ADR 009 rows 15, 19, 20); numbers are read correctly rounded (row 31); enum members are checked; a refused read leaves its output untouched and keeps no memory. A read holds memory in proportion to its document, all of it released when the read returns: a tree arena that starts at 24 times the text and doubles, never past 128 times it plus 64 KiB. A tree measures at most 40 bytes per byte of text (arrays in arrays; 28 for one-digit numbers), so a large document may be parsed three times: in the reader's own 4 KiB, at 24 times and at 48 times. Unknown members are built like known ones, where serde skips them. A codec called directly reads any document up to 2^31 − 1 bytes, as 2.1.0 does: a caller that reads untrusted documents through one bounds their size. The store bounds its own (below) |
| Markdown profiles | Malformed files | Unknown traits and levels read as Balanced; a missing name is refused |
| Sentiment analysis | Adversarial or ill-formed text | Ill-formed UTF-8 read as `String::from_utf8_lossy` reads it; one scan against static lexicons, no regex, no recursion |
| Sentiment monitor | Unbounded buffer growth | Text with no sentence end past 64 KiB (`BHV_MONITOR_MAX_PENDING_BYTES`) is analyzed as one sentence; the results stay until `reset`, so a long stream resets periodically |
| Sentiment feedback | Mood manipulation via crafted replies | `scale` (0.0–1.0) bounds the feedback; the caller controls it |
| Mood, affinity, trust values | Out-of-range or non-finite values | Clamped on every set and nudge; non-finite inputs never persist (ADR 007). A document is held to the range only where 2.1.0's reader sanitizes it: a mood vector's dimensions (a NaN reads as 0, the rest clamped to [−1, 1]) and the fields of its types `Normalized01` and `Balanced11` (energy, stress load, the EQ scores, salience, a preference's valence). Every other float field reads as written, as in 2.1.0: a relationship's affinity of `1e39` (+∞ in the f32 tier) or trust of `5.0` is kept, and so is what follows from it (`average_affinity` +∞). A caller that loads untrusted documents checks them |
| Growing collections | Memory exhaustion | Memory banks, active causes (64), regulation history (256), the monitor's pending text, and the preference, activation and belief stores are capped as they grow; every growth that fails returns `BHV_ERR_OUT_OF_MEMORY` instead of aborting. A document is held to its cap only where 2.1.0's reader enforces it: the memory bank, the mood history, and the preference, activation (links at four times the capacity) and belief stores. A state's active causes and a regulated mood's strategies read whole, as in 2.1.0: past 64 causes, the next add evicts one and keeps the count; past 256 strategies, the next `regulate` trims them to 256 |
| Relationship graph | Unbounded growth | Owned by the caller, who manages its lifetime |
| Cosine similarity | Division by zero on zero vectors | Returns 1.0 by convention (two zero vectors are identical) |
| Store (`BhvPatraStore`) | Injection through ids | Prepared statements with bound parameters; ids over 255 bytes, holding a NUL or not UTF-8 are refused (ADR 013) |
| Store | Corrupt or foreign documents | Stored documents are read by the same checked JSON readers; a load answers found, not found or an error, separately. A store has a document size limit, 16 MiB when it opens (`bhv_patra_store_set_max_document`; ADR 009 row 42): a save past it is refused, a load refuses one unread, a list of snapshots skips one, and the import leaves one out |
| Store | Concurrent writers | Replaces are DELETE + INSERT in one transaction; patra locks the file; a handle belongs to the thread that opened it |
| 2.x import | A crafted export file | The parser checks the file's framing and the declared count, and the import runs in one transaction, leaving the store as it was on any refusal; a document past the store's size limit is left out unread |
| `BHAVA_LOG` | A crafted value | A bounded parser that returns a level or none; read only by a build with `-D BHV_TRACING` |
| Bridges | A sibling record of any bits | Each bridge maps a non-finite or out-of-range value to 2.1.0's fallback, and absorbs a sibling's error into it; the bridge harness fuzzes them with records of any bits |

Every reader in this table is fuzzed by the gate (`tests/bhava.fcyr`, `tests/bridges.fcyr`, `tests/patra_store.fcyr`),
with freed memory poisoned and bounds checked, and each harness requires every reader to accept some input, so no
reader is fuzzed only on refusals.

## Memory Safety

Cyrius has no borrow checker, so the port keeps its own rules: no allocation in the hot paths, owned data in
freelist-owned record arrays with explicit `_drop`, an out-pointer that may alias an input read only after every
input is read, and no `+?`, `-?`, `*?`, `panic` or `unwrap` in library code. The gate runs the suites under
`--bounds` and the fuzz harnesses under `--poison` and `--bounds` on every run.

## Privilege Model

Bhava requires no elevated privileges and performs no network I/O. The optional store performs local file I/O on the
path its caller gives it, only when the caller opens one.

## Design Principles

- No abort path in library code; every failure is a `BHV_ERR_*` code
- No network I/O anywhere; file I/O only in the optional store
- A store handle belongs to one thread; value types hold no hidden shared state
- Minimal dependency surface: the pinned Cyrius stdlib, and each sibling library only in its optional bundle
- No secrets in logs or error messages; logging is compiled out unless built with `-D BHV_TRACING`
- Enums are append-only, and every switch keeps an `_ =>` arm, so an unknown member is handled, never trusted
- Non-finite inputs never persist (ADR 007); all mood, affinity and trust values are clamped to their ranges
