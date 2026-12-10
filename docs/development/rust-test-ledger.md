# Rust-test ledger

> **Generated** by `python3 -I -B scripts/rust_test_ledger.py .`; `--check` gates it (port plan §6.2). Every
> test of the frozen Rust spec (`rust-old/`, bhava 2.1.0; read through its recorded facts, D17) ports to a
> Cyrius test whose doc comment names it (`# rust <file>: <test>`) when its module's part lands: its unit
> and integration tests by fn name, its doc tests as `doc <item>`. A test whose subject the port does not
> carry is attributed to the ADR 009 row that drops it (plan §6.2's proposal, awaiting the maintainer's
> confirmation).
> The golden corpus (`tests/golden/`) checks every ported function on its grid besides.

**1487 Rust tests** (1397 unit and integration, 90 doc): 11 ported, 1 attributed, 1475 not yet due. Ported modules: error.

| Milestone | Tests | Ported | Attributed |
|---|---|---|---|
| M1a | 65 | 11 | 1 |
| M2 | 105 | 0 | 0 |
| M3 | 144 | 0 | 0 |
| M4 | 170 | 0 | 0 |
| M5 | 233 | 0 | 0 |
| M6 | 200 | 0 | 0 |
| M7 | 140 | 0 | 0 |
| M8 | 96 | 0 | 0 |
| M9 | 17 | 0 | 0 |
| M10 | 282 | 0 | 0 |
| M11 | 35 | 0 | 0 |

## Accounted for

| File | Test | Milestone | How |
|---|---|---|---|
| `src/error.rs` | `test_unknown_trait` | M1a | ported: `tests/error.tcyr:57` |
| `src/error.rs` | `test_unknown_level` | M1a | ported: `tests/error.tcyr:68` |
| `src/error.rs` | `test_mood_out_of_range` | M1a | ported: `tests/error.tcyr:80` |
| `src/error.rs` | `test_invalid_config` | M1a | ported: `tests/error.tcyr:92` |
| `src/error.rs` | `test_invalid_decay_rate` | M1a | ported: `tests/error.tcyr:103` |
| `src/error.rs` | `test_result_alias` | M1a | ported: `tests/error.tcyr:114` |
| `src/error.rs` | `test_unknown_layer` | M1a | ported: `tests/error.tcyr:123` |
| `src/error.rs` | `test_unknown_preset` | M1a | ported: `tests/error.tcyr:134` |
| `src/error.rs` | `test_mood_out_of_range_format` | M1a | ported: `tests/error.tcyr:145` |
| `src/error.rs` | `test_result_alias_err` | M1a | ported: `tests/error.tcyr:157` |
| `src/error.rs` | `test_error_is_send_sync` | M1a | not carried: ADR 009 row 30 (Rust's auto traits; plan §4.4) |
| `src/error.rs` | `test_storage_error` | M1a | ported: `tests/error.tcyr:166` |
