# Dependency Watch

Status tracking for all direct dependencies of the Cyrius port. Last reviewed: 2026-12-07 (cyrius 6.7.18, M0).

## Toolchain

| Dependency | Pin | Where | Notes |
|---|---|---|---|
| cyrius | 6.7.18 | `cyrius.cyml` `[package].cyrius` | The single source of truth for the toolchain; CI reads it, never hardcodes it |

## stdlib, at the pin

bhava uses the stdlib libraries **as 6.7.18 vendors them**, never a newer upstream release (the maintainer,
2026-12-07; ADR 008). A newer release reaches bhava only when the toolchain pin moves; each one below fixes a gap the
port carries a stand-in for (port plan §10), so a pin move is the moment to retire that stand-in.

| Library | At the pin | Upstream, 2026-12-07 | Used for | What the newer release would retire |
|---|---|---|---|---|
| bayan | 1.11.1 | 1.11.2 | JSON (D6), from M1b | L7: `JSON_OPT_KEEP_DUPLICATES`; invalid UTF-8 and raw control bytes refused in strings |
| sakshi | 2.5.10 | 2.6.2 (2.7.0 unreleased) | logging (D12), from M1a | L6: `sakshi_span_enter_at(level, …)`, a level-gated span |
| patra | 1.16.6 | 1.17.0 | `BhvPatraStore` (D8), M9 | L9 (first half): an over-length `STR` literal refused |
| ganita | 1.2.15 | 1.3.0 | not used | L1: an opt-in correctly rounded tier (kimiya's set is vendored meanwhile) |

`[deps] stdlib` today: string, fmt, alloc, str, syscalls, io; `[test] stdlib`: assert, bench. The list grows as
modules land (math, result, tagged, freelist, atomic, bayan, sakshi, log).

## Optional dependencies (the bridges, M10)

Each is optional under its bridge's Rust feature name (D5); `cyrius deps` resolves one only with
`--features <name>`.

| Library | Tag | Feature | Precision | Used for |
|---|---|---|---|---|
| jantu | 2.0.1 | `instinct` | f32 (f64 tier unreleased) | creature behavior substrate — drives, survival, stress |
| bodh | 2.0.1 | `psychology` | f64 | psychology math — affect, memory, cognition, psychometrics |
| sangha | 2.0.1 | `sociology` | f64 | sociology math — contagion, networks, influence, coalitions |
| sharira | 2.1.1 | `physiology` | f32 + f64 tiers | body/biomechanics — fatigue, muscle, gait, balance |
| jivanu | 2.0.2 | `microbiology` | f64 | microbiology — SIR/SEIR, metabolism, pharmacokinetics, immune |
| mastishk | 2.0.1 | `neuroscience` | f64 | neurotransmitter dynamics (2.1.0 used its f32 1.x state; class F (3)) |
| tanmatra | 2.0.2 | `atomic_time` | f64 | atomic time; `SimulationClock` / `TimeContext` requested (D11, L8) |

## Reference tooling

Python 3 (standard library only) and MPFR (`libmpfr.so.6`) through ctypes. No Python packages and no Rust.

## The Rust crate (frozen)

2.1.0's crate dependencies (serde, thiserror, chrono, tracing, reqwest, rusqlite, serde_json, criterion) are recorded
in `rust-old/Cargo.toml` and in this file's history. None of them is carried (port plan §4.4); nothing builds the
crate, so nothing about them is watched.
