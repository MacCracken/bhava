# Dependency Watch

Status tracking for all direct dependencies. Last reviewed: 2026-12-04 (Rust 1.100).

## Runtime Dependencies

| Crate | Req | Locked | Purpose | Notes |
|-------|-----|--------|---------|-------|
| `serde` | 1 | 1.0.229 | Serialization | Derive feature; used on all public types |
| `thiserror` | 2 | 2.0.21 | Error derive | `BhavaError` |
| `chrono` | 0.4 | 0.4.45 | Date/time | **Unmaintained** (RUSTSEC-2026-0543, informational). `DateTime<Utc>` is public API → migration to `jiff` is a v3.0 breaking change. Ignored in `deny.toml` with reason. |

## Optional Dependencies

| Crate | Req | Locked | Feature | Purpose |
|-------|-----|--------|---------|---------|
| `jantu` | 1 | 1.2.0 | `instinct` | Creature behavior substrate — drives, survival, stress |
| `bodh` | 1 | 1.1.0 | `psychology` | Psychology math — affect, memory, cognition, psychometrics |
| `sangha` | 1 | 1.1.0 | `sociology` | Sociology math — contagion, networks, influence, coalitions |
| `sharira` | 1 | 1.2.0 | `physiology` | Body/biomechanics — fatigue, muscle, gait, balance |
| `jivanu` | 1 | 1.1.0 | `microbiology` | Microbiology — SIR/SEIR, metabolism, pharmacokinetics, immune |
| `tanmatra` | 1.2 | 1.2.1 | `atomic_time` | Atomic time / simulation clock |
| `mastishk` | 1 | 1.3.0 | `neuroscience` | Neurotransmitter dynamics |
| `tracing` | 0.1 | 0.1.44 | `tracing` | Structured spans via `tracing::instrument` |
| `reqwest` | 0.13 | 0.13.5 | `ai` | **Error type only** (`BhavaError::Network`), `default-features = false`. bhava performs no I/O; removal planned for v3.0. |
| `serde_json` | 1 | 1.0.154 | `sqlite` | JSON column encoding |
| `rusqlite` | 0.43 | 0.43.0 | `sqlite` | SQLite with `bundled` feature (libsqlite3-sys 0.40) |

## Dev Dependencies

| Crate | Req | Purpose |
|-------|-----|---------|
| `serde_json` | 1 | Serde roundtrip tests |
| `criterion` | 0.8 | Benchmark suite (`benches/benchmarks.rs`) |

## MSRV

- **Minimum Supported Rust Version**: 1.100 (edition 2024)
- Raised from 1.89 in the 2026-12 hardening pass: the current AGNOS sibling crates (`bodh` 1.1, `jantu` 1.2, `jivanu` 1.1, `sangha` 1.1, `sharira` 1.2, `mastishk` 1.3) declare `rust-version = 1.100`, and the edition-2024 resolver will not select them for an older MSRV
- Tested in CI via the dedicated `msrv` job

## Upgrade Notes

- 2026-12: `ai` feature no longer pulls `tokio` or reqwest's default TLS/HTTP2/QUIC stack (they were never used). This removed 18 of the 21 advisories that `cargo audit` reported against the old lockfile.
- 2026-12: `rusqlite` 0.39 → 0.43 fixes RUSTSEC-2026-0459 (bundled SQLite CVE) via libsqlite3-sys ≥ 0.39.
- `rusqlite` uses the `bundled` feature — compiles SQLite from source, no system dependency
- Core library (default features) has 3 runtime dependencies: serde, thiserror, chrono
- `serde_json` appears in both optional and dev-dependencies — dev version used for tests, optional for `sqlite`
- `Cargo.lock` is not tracked (library crate; it is in `.gitignore`). CI resolves fresh each run, so `cargo audit` / `cargo deny` always check the latest semver-compatible versions; reproduce a local run with `cargo update` first
