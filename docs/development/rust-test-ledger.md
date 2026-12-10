# Rust-test ledger

> **Generated** by `python3 -I -B scripts/rust_test_ledger.py .`; `--check` gates it (port plan §6.2). Every
> test of the frozen Rust spec (`rust-old/`, bhava 2.1.0; read through its recorded facts, D17) ports to a
> Cyrius test whose doc comment names it (`# rust <file>: <test>`) when its module's part lands: its unit
> and integration tests by fn name, its doc tests as `doc <item>`. A test whose subject the port does not
> carry is attributed to the ADR 009 row that drops it (plan §6.2's proposal, awaiting the maintainer's
> confirmation).
> The golden corpus (`tests/golden/`) checks every ported function on its grid besides.

**1487 Rust tests** (1397 unit and integration, 90 doc): 58 ported, 1 attributed, 6 due in a later part, 1422 not yet due. Ported modules: error, types, curves, macros.

| Milestone | Tests | Ported | Attributed |
|---|---|---|---|
| M1a | 65 | 58 | 1 |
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
| `src/curves.rs` | `exponential_no_elapsed` | M1a | ported: `tests/curves.tcyr:31` |
| `src/curves.rs` | `exponential_half_life` | M1a | ported: `tests/curves.tcyr:31` |
| `src/curves.rs` | `exponential_two_half_lives` | M1a | ported: `tests/curves.tcyr:31` |
| `src/curves.rs` | `exponential_negative_elapsed` | M1a | ported: `tests/curves.tcyr:45` |
| `src/curves.rs` | `exponential_invalid_half_life_clamped` | M1a | ported: `tests/curves.tcyr:55` |
| `src/curves.rs` | `exponential_lambda` | M1a | ported: `tests/curves.tcyr:71` |
| `src/curves.rs` | `exponential_serde_roundtrip` | M1a | later: M1b (src/json.cyr) |
| `src/curves.rs` | `logistic_midpoint` | M1a | ported: `tests/curves.tcyr:94` |
| `src/curves.rs` | `logistic_far_positive` | M1a | ported: `tests/curves.tcyr:94` |
| `src/curves.rs` | `logistic_far_negative` | M1a | ported: `tests/curves.tcyr:94` |
| `src/curves.rs` | `logistic_shifted_midpoint` | M1a | ported: `tests/curves.tcyr:108` |
| `src/curves.rs` | `logistic_steepness_effect` | M1a | ported: `tests/curves.tcyr:118` |
| `src/curves.rs` | `logistic_serde_roundtrip` | M1a | later: M1b (src/json.cyr) |
| `src/curves.rs` | `audit_decay_factor_nan_elapsed_is_one` | M1a | ported: `tests/curves.tcyr:82` |
| `src/curves.rs` | `audit_logistic_nan_is_midpoint` | M1a | ported: `tests/curves.tcyr:131` |
| `src/curves.rs` | `doc ExponentialDecay` | M1a | ported: `tests/curves.tcyr:143` |
| `src/curves.rs` | `doc LogisticCurve` | M1a | ported: `tests/curves.tcyr:157` |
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
| `src/types.rs` | `normalized01_clamps_high` | M1a | ported: `tests/types.tcyr:59` |
| `src/types.rs` | `normalized01_clamps_low` | M1a | ported: `tests/types.tcyr:59` |
| `src/types.rs` | `normalized01_passthrough` | M1a | ported: `tests/types.tcyr:59` |
| `src/types.rs` | `normalized01_constants` | M1a | ported: `tests/types.tcyr:72` |
| `src/types.rs` | `normalized01_default` | M1a | ported: `tests/types.tcyr:72` |
| `src/types.rs` | `normalized01_from_f32` | M1a | ported: `tests/types.tcyr:83` |
| `src/types.rs` | `normalized01_serde_roundtrip` | M1a | later: M1b (src/json.cyr) |
| `src/types.rs` | `normalized01_deserialize_clamps` | M1a | later: M1b (src/json.cyr) |
| `src/types.rs` | `normalized01_nan_becomes_zero` | M1a | ported: `tests/types.tcyr:93` |
| `src/types.rs` | `normalized01_display` | M1a | ported: `tests/types.tcyr:107` |
| `src/types.rs` | `normalized01_partial_ord` | M1a | ported: `tests/types.tcyr:117` |
| `src/types.rs` | `balanced11_clamps_high` | M1a | ported: `tests/types.tcyr:133` |
| `src/types.rs` | `balanced11_clamps_low` | M1a | ported: `tests/types.tcyr:133` |
| `src/types.rs` | `balanced11_passthrough` | M1a | ported: `tests/types.tcyr:133` |
| `src/types.rs` | `balanced11_constants` | M1a | ported: `tests/types.tcyr:146` |
| `src/types.rs` | `balanced11_default` | M1a | ported: `tests/types.tcyr:146` |
| `src/types.rs` | `balanced11_from_f32` | M1a | ported: `tests/types.tcyr:157` |
| `src/types.rs` | `balanced11_nan_becomes_zero` | M1a | ported: `tests/types.tcyr:167` |
| `src/types.rs` | `balanced11_serde_roundtrip` | M1a | later: M1b (src/json.cyr) |
| `src/types.rs` | `balanced11_deserialize_clamps` | M1a | later: M1b (src/json.cyr) |
| `src/types.rs` | `balanced11_display` | M1a | ported: `tests/types.tcyr:181` |
| `src/types.rs` | `balanced11_partial_ord` | M1a | ported: `tests/types.tcyr:191` |
| `src/types.rs` | `classifier_high` | M1a | ported: `tests/types.tcyr:203` |
| `src/types.rs` | `classifier_medium` | M1a | ported: `tests/types.tcyr:203` |
| `src/types.rs` | `classifier_low` | M1a | ported: `tests/types.tcyr:203` |
| `src/types.rs` | `classifier_boundary` | M1a | ported: `tests/types.tcyr:203` |
| `src/types.rs` | `evict_min_removes_lowest` | M1a | ported: `tests/types.tcyr:221` |
| `src/types.rs` | `evict_min_empty` | M1a | ported: `tests/types.tcyr:251` |
| `src/types.rs` | `evict_min_single` | M1a | ported: `tests/types.tcyr:251` |
| `src/types.rs` | `evict_min_by_field` | M1a | ported: `tests/types.tcyr:263` |
| `src/types.rs` | `audit_evict_min_never_prefers_nan` | M1a | ported: `tests/types.tcyr:275` |
| `src/types.rs` | `audit_clamp_or_maps_nan` | M1a | ported: `tests/types.tcyr:290` |
| `src/types.rs` | `doc Normalized01` | M1a | ported: `tests/types.tcyr:306` |
| `src/types.rs` | `doc Balanced11` | M1a | ported: `tests/types.tcyr:306` |
| `src/types.rs` | `doc ThresholdClassifier` | M1a | ported: `tests/types.tcyr:324` |
| `src/types.rs` | `doc evict_min` | M1a | ported: `tests/types.tcyr:324` |
