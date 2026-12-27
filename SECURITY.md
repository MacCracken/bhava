# Security Policy

## Scope

Bhava is a personality and emotional state library for AI agents and game NPCs, written in Cyrius. It performs no
network I/O. The only file I/O is the optional store (`dist/bhava-store.cyr`, `BhvPatraStore`), which opens the
database file its caller names. Library code has no abort path: every failure, a failed allocation included, comes
back to the caller as a `BHV_ERR_*` code.

## Attack Surface

| Area | Risk | Mitigation |
|------|------|------------|
| Prompt composition | Prompt injection via trait, identity or spirit content | Consumer responsibility; bhava composes text, the caller validates what it sends |
| JSON readers | Crafted documents | The whole document is checked before any field is read: UTF-8, nesting depth (512), syntax; a repeated field, a number past binary64's range in a field and an integer outside its field's type are refused. A float inside binary64's range is held to the field's own range only where 2.1.0's reader did so (a mood vector's dimensions are clamped): a relationship's trust of `5.0` is kept, and `1e39` in an `f32` field reads as +∞, so a caller that loads untrusted documents checks them. A refused read leaves its output untouched and keeps no memory; every reader is fuzzed |
| Markdown profiles | Malformed input | Unknown traits and levels read as Balanced; a missing name is refused; fuzzed |
| Sentiment text | Adversarial or ill-formed input | Bytes read as `String::from_utf8_lossy` reads them; a single scan against static lexicons, no regex, no recursion; fuzzed |
| Streaming monitor | Unbounded buffer growth | Text with no sentence end past 64 KiB is analyzed as one sentence; `reset` clears the results |
| Mood vector values | Out-of-range or non-finite values | Clamped to [-1, 1] on every set; non-finite inputs never persist (ADR 007) |
| Sentiment feedback | Mood manipulation via crafted replies | The `scale` parameter (0.0–1.0) bounds the feedback |
| Store | Injection through ids | Prepared statements with bound parameters; ids over 255 bytes, holding a NUL or not UTF-8 are refused |
| 2.x import | A crafted export file | The parser checks the whole file before the store changes, in one transaction; fuzzed |
| `BHAVA_LOG` | Crafted environment value | Read only by a build with `-D BHV_TRACING`, by a bounded parser that returns a level or none; fuzzed |

[`docs/development/threat-model.md`](docs/development/threat-model.md) holds the full model.

## Supported Versions

| Version | Supported |
|---------|-----------|
| 3.x (Cyrius) | Yes |
| 2.1.x (Rust, crates.io) | No: the final Rust release, frozen; no further releases |
| < 2.1 | No |

## Reporting

- Contact: **security@agnos.dev**
- Do not open public issues for security vulnerabilities
- 48-hour acknowledgement SLA
- 90-day coordinated disclosure

## Design Principles

- No abort path in library code, and no allocation in the hot paths
- No network I/O anywhere; file I/O only in the optional store
- Minimal dependency surface: the pinned Cyrius stdlib, and each sibling library only in its optional bundle
- No secrets in logs or error messages; logging is compiled out unless built with `-D BHV_TRACING`
- Every reader of untrusted input is fuzzed by the gate, with poisoned and bounds-checked memory
