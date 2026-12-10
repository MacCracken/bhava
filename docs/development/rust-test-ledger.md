# Rust-test ledger

> **Generated** by `python3 -I -B scripts/rust_test_ledger.py .`; `--check` gates it (port plan §6.2). Every
> test of the frozen Rust spec (`rust-old/`, bhava 2.1.0; read through its recorded facts, D17) ports to a
> Cyrius test whose doc comment names it (`# rust <file>: <test>`) when its module's part lands: its unit
> and integration tests by fn name, its doc tests as `doc <item>`. A test whose subject the port does not
> carry is attributed to the ADR 009 row that drops it (plan §6.2's proposal, awaiting the maintainer's
> confirmation).
> The golden corpus (`tests/golden/`) checks every ported function on its grid besides.

**1487 Rust tests** (1397 unit and integration, 90 doc): 246 ported, 1 attributed, 74 due in a later part, 1166 not yet due. Ported modules: error, types, curves, macros, traits, mood.

| Milestone | Tests | Ported | Attributed |
|---|---|---|---|
| M1a | 65 | 64 | 1 |
| M2 | 105 | 105 | 0 |
| M3 | 144 | 72 | 0 |
| M4 | 170 | 0 | 0 |
| M5 | 233 | 0 | 0 |
| M6 | 200 | 0 | 0 |
| M7 | 140 | 0 | 0 |
| M8 | 96 | 0 | 0 |
| M9 | 17 | 0 | 0 |
| M10 | 282 | 0 | 0 |
| M11 | 35 | 5 | 0 |

## Accounted for

| File | Test | Milestone | How |
|---|---|---|---|
| `src/curves.rs` | `exponential_no_elapsed` | M1a | ported: `tests/curves.tcyr:37` |
| `src/curves.rs` | `exponential_half_life` | M1a | ported: `tests/curves.tcyr:37` |
| `src/curves.rs` | `exponential_two_half_lives` | M1a | ported: `tests/curves.tcyr:37` |
| `src/curves.rs` | `exponential_negative_elapsed` | M1a | ported: `tests/curves.tcyr:51` |
| `src/curves.rs` | `exponential_invalid_half_life_clamped` | M1a | ported: `tests/curves.tcyr:61` |
| `src/curves.rs` | `exponential_lambda` | M1a | ported: `tests/curves.tcyr:77` |
| `src/curves.rs` | `exponential_serde_roundtrip` | M1a | ported: `tests/curves.tcyr:205` |
| `src/curves.rs` | `logistic_midpoint` | M1a | ported: `tests/curves.tcyr:100` |
| `src/curves.rs` | `logistic_far_positive` | M1a | ported: `tests/curves.tcyr:100` |
| `src/curves.rs` | `logistic_far_negative` | M1a | ported: `tests/curves.tcyr:100` |
| `src/curves.rs` | `logistic_shifted_midpoint` | M1a | ported: `tests/curves.tcyr:114` |
| `src/curves.rs` | `logistic_steepness_effect` | M1a | ported: `tests/curves.tcyr:124` |
| `src/curves.rs` | `logistic_serde_roundtrip` | M1a | ported: `tests/curves.tcyr:222` |
| `src/curves.rs` | `audit_decay_factor_nan_elapsed_is_one` | M1a | ported: `tests/curves.tcyr:88` |
| `src/curves.rs` | `audit_logistic_nan_is_midpoint` | M1a | ported: `tests/curves.tcyr:137` |
| `src/curves.rs` | `doc ExponentialDecay` | M1a | ported: `tests/curves.tcyr:149` |
| `src/curves.rs` | `doc LogisticCurve` | M1a | ported: `tests/curves.tcyr:163` |
| `src/error.rs` | `test_unknown_trait` | M1a | ported: `tests/error.tcyr:58` |
| `src/error.rs` | `test_unknown_level` | M1a | ported: `tests/error.tcyr:69` |
| `src/error.rs` | `test_mood_out_of_range` | M1a | ported: `tests/error.tcyr:81` |
| `src/error.rs` | `test_invalid_config` | M1a | ported: `tests/error.tcyr:93` |
| `src/error.rs` | `test_invalid_decay_rate` | M1a | ported: `tests/error.tcyr:104` |
| `src/error.rs` | `test_result_alias` | M1a | ported: `tests/error.tcyr:115` |
| `src/error.rs` | `test_unknown_layer` | M1a | ported: `tests/error.tcyr:124` |
| `src/error.rs` | `test_unknown_preset` | M1a | ported: `tests/error.tcyr:135` |
| `src/error.rs` | `test_mood_out_of_range_format` | M1a | ported: `tests/error.tcyr:146` |
| `src/error.rs` | `test_result_alias_err` | M1a | ported: `tests/error.tcyr:158` |
| `src/error.rs` | `test_error_is_send_sync` | M1a | not carried: ADR 009 row 30 (Rust's auto traits; plan §4.4) |
| `src/error.rs` | `test_storage_error` | M1a | ported: `tests/error.tcyr:167` |
| `src/mood/tests.rs` | `test_neutral_mood` | M3 | ported: `tests/mood.tcyr:76` |
| `src/mood/tests.rs` | `test_get_set` | M3 | ported: `tests/mood.tcyr:76` |
| `src/mood/tests.rs` | `test_clamp` | M3 | ported: `tests/mood.tcyr:76` |
| `src/mood/tests.rs` | `test_nudge` | M3 | ported: `tests/mood.tcyr:76` |
| `src/mood/tests.rs` | `test_intensity` | M3 | ported: `tests/mood.tcyr:76` |
| `src/mood/tests.rs` | `test_dominant_emotion` | M3 | ported: `tests/mood.tcyr:108` |
| `src/mood/tests.rs` | `test_decay` | M3 | ported: `tests/mood.tcyr:128` |
| `src/mood/tests.rs` | `test_blend` | M3 | ported: `tests/mood.tcyr:155` |
| `src/mood/tests.rs` | `test_emotional_state_new` | M3 | ported: `tests/mood.tcyr:558` |
| `src/mood/tests.rs` | `test_stimulate` | M3 | ported: `tests/mood.tcyr:558` |
| `src/mood/tests.rs` | `test_invalid_decay_rate` | M3 | ported: `tests/mood.tcyr:558` |
| `src/mood/tests.rs` | `test_emotion_display` | M3 | ported: `tests/mood.tcyr:300` |
| `src/mood/tests.rs` | `test_mood_serde` | M3 | ported: `tests/mood.tcyr:262` |
| `src/mood/tests.rs` | `test_emotion_all` | M3 | ported: `tests/mood.tcyr:300` |
| `src/mood/tests.rs` | `test_emotion_display_all` | M3 | ported: `tests/mood.tcyr:300` |
| `src/mood/tests.rs` | `test_set_all_dimensions` | M3 | ported: `tests/mood.tcyr:186` |
| `src/mood/tests.rs` | `test_nudge_clamps` | M3 | ported: `tests/mood.tcyr:186` |
| `src/mood/tests.rs` | `test_dominant_emotion_neutral` | M3 | ported: `tests/mood.tcyr:108` |
| `src/mood/tests.rs` | `test_dominant_emotion_negative` | M3 | ported: `tests/mood.tcyr:108` |
| `src/mood/tests.rs` | `test_decay_zero` | M3 | ported: `tests/mood.tcyr:128` |
| `src/mood/tests.rs` | `test_decay_full` | M3 | ported: `tests/mood.tcyr:128` |
| `src/mood/tests.rs` | `test_decay_clamps_factor` | M3 | ported: `tests/mood.tcyr:128` |
| `src/mood/tests.rs` | `test_blend_zero` | M3 | ported: `tests/mood.tcyr:155` |
| `src/mood/tests.rs` | `test_blend_one` | M3 | ported: `tests/mood.tcyr:155` |
| `src/mood/tests.rs` | `test_blend_clamps_t` | M3 | ported: `tests/mood.tcyr:155` |
| `src/mood/tests.rs` | `test_intensity_multiple_dimensions` | M3 | ported: `tests/mood.tcyr:186` |
| `src/mood/tests.rs` | `test_emotional_state_default` | M3 | ported: `tests/mood.tcyr:559` |
| `src/mood/tests.rs` | `test_emotional_state_with_baseline` | M3 | ported: `tests/mood.tcyr:559` |
| `src/mood/tests.rs` | `test_set_decay_half_life_valid` | M3 | ported: `tests/mood.tcyr:560` |
| `src/mood/tests.rs` | `test_apply_decay_no_time` | M3 | ported: `tests/mood.tcyr:612` |
| `src/mood/tests.rs` | `test_apply_decay_toward_baseline` | M3 | ported: `tests/mood.tcyr:612` |
| `src/mood/tests.rs` | `test_apply_decay_negative_elapsed` | M3 | ported: `tests/mood.tcyr:612` |
| `src/mood/tests.rs` | `test_deviation_with_baseline` | M3 | ported: `tests/mood.tcyr:613` |
| `src/mood/tests.rs` | `test_emotional_state_serde` | M3 | ported: `tests/mood.tcyr:1034` |
| `src/mood/tests.rs` | `test_emotion_serde` | M3 | ported: `tests/mood.tcyr:300` |
| `src/mood/tests.rs` | `test_classify_calm` | M3 | ported: `tests/mood.tcyr:874` |
| `src/mood/tests.rs` | `test_classify_euphoric` | M3 | ported: `tests/mood.tcyr:874` |
| `src/mood/tests.rs` | `test_classify_frustrated` | M3 | ported: `tests/mood.tcyr:874` |
| `src/mood/tests.rs` | `test_classify_guarded` | M3 | ported: `tests/mood.tcyr:874` |
| `src/mood/tests.rs` | `test_classify_curious` | M3 | ported: `tests/mood.tcyr:875` |
| `src/mood/tests.rs` | `test_classify_agitated` | M3 | ported: `tests/mood.tcyr:875` |
| `src/mood/tests.rs` | `test_mood_state_display` | M3 | ported: `tests/mood.tcyr:333` |
| `src/mood/tests.rs` | `test_mood_state_serde` | M3 | ported: `tests/mood.tcyr:333` |
| `src/mood/tests.rs` | `test_trigger_builder` | M3 | ported: `tests/mood.tcyr:409` |
| `src/mood/tests.rs` | `test_apply_trigger` | M3 | ported: `tests/mood.tcyr:933` |
| `src/mood/tests.rs` | `test_trigger_criticized` | M3 | ported: `tests/mood.tcyr:933` |
| `src/mood/tests.rs` | `test_trigger_surprised` | M3 | ported: `tests/mood.tcyr:933` |
| `src/mood/tests.rs` | `test_trigger_threatened` | M3 | ported: `tests/mood.tcyr:933` |
| `src/mood/tests.rs` | `test_trigger_serde` | M3 | ported: `tests/mood.tcyr:409` |
| `src/mood/tests.rs` | `test_history_new` | M3 | later: M3 parts 4–5 (the history, memory, Plutchik; baselines, contagion, damping, the prompt) |
| `src/mood/tests.rs` | `test_history_record` | M3 | later: M3 parts 4–5 (the history, memory, Plutchik; baselines, contagion, damping, the prompt) |
| `src/mood/tests.rs` | `test_history_capacity` | M3 | later: M3 parts 4–5 (the history, memory, Plutchik; baselines, contagion, damping, the prompt) |
| `src/mood/tests.rs` | `test_history_average_deviation` | M3 | later: M3 parts 4–5 (the history, memory, Plutchik; baselines, contagion, damping, the prompt) |
| `src/mood/tests.rs` | `test_history_average_deviation_empty` | M3 | later: M3 parts 4–5 (the history, memory, Plutchik; baselines, contagion, damping, the prompt) |
| `src/mood/tests.rs` | `test_history_latest_state` | M3 | later: M3 parts 4–5 (the history, memory, Plutchik; baselines, contagion, damping, the prompt) |
| `src/mood/tests.rs` | `test_history_state_distribution` | M3 | later: M3 parts 4–5 (the history, memory, Plutchik; baselines, contagion, damping, the prompt) |
| `src/mood/tests.rs` | `test_history_deviation_trend_stable` | M3 | later: M3 parts 4–5 (the history, memory, Plutchik; baselines, contagion, damping, the prompt) |
| `src/mood/tests.rs` | `test_history_deviation_trend_escalating` | M3 | later: M3 parts 4–5 (the history, memory, Plutchik; baselines, contagion, damping, the prompt) |
| `src/mood/tests.rs` | `test_history_serde` | M3 | later: M3 parts 4–5 (the history, memory, Plutchik; baselines, contagion, damping, the prompt) |
| `src/mood/tests.rs` | `test_snapshot_fields` | M3 | later: M3 parts 4–5 (the history, memory, Plutchik; baselines, contagion, damping, the prompt) |
| `src/mood/tests.rs` | `test_mood_trait_influence_neutral` | M3 | later: M3 parts 4–5 (the history, memory, Plutchik; baselines, contagion, damping, the prompt) |
| `src/mood/tests.rs` | `test_mood_trait_influence_frustration_boosts_directness` | M3 | later: M3 parts 4–5 (the history, memory, Plutchik; baselines, contagion, damping, the prompt) |
| `src/mood/tests.rs` | `test_mood_trait_influence_joy_boosts_warmth` | M3 | later: M3 parts 4–5 (the history, memory, Plutchik; baselines, contagion, damping, the prompt) |
| `src/mood/tests.rs` | `test_mood_trait_influence_clamped` | M3 | later: M3 parts 4–5 (the history, memory, Plutchik; baselines, contagion, damping, the prompt) |
| `src/mood/tests.rs` | `test_mood_trait_influence_all_traits_covered` | M3 | later: M3 parts 4–5 (the history, memory, Plutchik; baselines, contagion, damping, the prompt) |
| `src/mood/tests.rs` | `test_mood_trait_influence_frustration_reduces_patience` | M3 | later: M3 parts 4–5 (the history, memory, Plutchik; baselines, contagion, damping, the prompt) |
| `src/mood/tests.rs` | `test_mood_trait_influence_interest_boosts_curiosity` | M3 | later: M3 parts 4–5 (the history, memory, Plutchik; baselines, contagion, damping, the prompt) |
| `src/mood/tests.rs` | `test_mood_trait_influence_dominance_boosts_confidence` | M3 | later: M3 parts 4–5 (the history, memory, Plutchik; baselines, contagion, damping, the prompt) |
| `src/mood/tests.rs` | `test_classify_melancholy` | M3 | ported: `tests/mood.tcyr:875` |
| `src/mood/tests.rs` | `test_classify_assertive` | M3 | ported: `tests/mood.tcyr:876` |
| `src/mood/tests.rs` | `test_classify_overwhelmed` | M3 | ported: `tests/mood.tcyr:876` |
| `src/mood/tests.rs` | `test_classify_trusting` | M3 | ported: `tests/mood.tcyr:876` |
| `src/mood/tests.rs` | `test_classify_disengaged` | M3 | ported: `tests/mood.tcyr:877` |
| `src/mood/tests.rs` | `test_classify_content` | M3 | ported: `tests/mood.tcyr:877` |
| `src/mood/tests.rs` | `test_history_state_distribution_empty` | M3 | later: M3 parts 4–5 (the history, memory, Plutchik; baselines, contagion, damping, the prompt) |
| `src/mood/tests.rs` | `test_history_deviation_trend_two_snapshots` | M3 | later: M3 parts 4–5 (the history, memory, Plutchik; baselines, contagion, damping, the prompt) |
| `src/mood/tests.rs` | `test_history_deviation_trend_calming` | M3 | later: M3 parts 4–5 (the history, memory, Plutchik; baselines, contagion, damping, the prompt) |
| `src/mood/tests.rs` | `test_history_iter` | M3 | later: M3 parts 4–5 (the history, memory, Plutchik; baselines, contagion, damping, the prompt) |
| `src/mood/tests.rs` | `test_history_capacity_zero_becomes_one` | M3 | later: M3 parts 4–5 (the history, memory, Plutchik; baselines, contagion, damping, the prompt) |
| `src/mood/tests.rs` | `test_mood_state_display_all` | M3 | ported: `tests/mood.tcyr:333` |
| `src/mood/tests.rs` | `test_mood_state_serde_all` | M3 | ported: `tests/mood.tcyr:334` |
| `src/mood/tests.rs` | `test_trigger_empty_responses` | M3 | ported: `tests/mood.tcyr:934` |
| `src/mood/tests.rs` | `test_trigger_multiple_same_emotion` | M3 | ported: `tests/mood.tcyr:934` |
| `src/mood/tests.rs` | `test_derive_baseline_balanced_near_zero` | M3 | later: M3 parts 4–5 (the history, memory, Plutchik; baselines, contagion, damping, the prompt) |
| `src/mood/tests.rs` | `test_derive_baseline_warm_positive` | M3 | later: M3 parts 4–5 (the history, memory, Plutchik; baselines, contagion, damping, the prompt) |
| `src/mood/tests.rs` | `test_derive_baseline_cold_negative` | M3 | later: M3 parts 4–5 (the history, memory, Plutchik; baselines, contagion, damping, the prompt) |
| `src/mood/tests.rs` | `test_derive_baseline_with_compound_effects` | M3 | later: M3 parts 4–5 (the history, memory, Plutchik; baselines, contagion, damping, the prompt) |
| `src/mood/tests.rs` | `test_derive_baseline_clamped` | M3 | later: M3 parts 4–5 (the history, memory, Plutchik; baselines, contagion, damping, the prompt) |
| `src/mood/tests.rs` | `test_mood_tone_guide_all_states` | M3 | later: M3 parts 4–5 (the history, memory, Plutchik; baselines, contagion, damping, the prompt) |
| `src/mood/tests.rs` | `test_compose_mood_prompt` | M3 | later: M3 parts 4–5 (the history, memory, Plutchik; baselines, contagion, damping, the prompt) |
| `src/mood/tests.rs` | `test_compose_mood_prompt_calm` | M3 | later: M3 parts 4–5 (the history, memory, Plutchik; baselines, contagion, damping, the prompt) |
| `src/mood/tests.rs` | `test_action_tendency_positive` | M3 | later: M3 parts 4–5 (the history, memory, Plutchik; baselines, contagion, damping, the prompt) |
| `src/mood/tests.rs` | `test_action_tendency_frustrated` | M3 | later: M3 parts 4–5 (the history, memory, Plutchik; baselines, contagion, damping, the prompt) |
| `src/mood/tests.rs` | `test_action_tendency_withdraw` | M3 | later: M3 parts 4–5 (the history, memory, Plutchik; baselines, contagion, damping, the prompt) |
| `src/mood/tests.rs` | `test_action_tendency_neutral` | M3 | later: M3 parts 4–5 (the history, memory, Plutchik; baselines, contagion, damping, the prompt) |
| `src/mood/tests.rs` | `test_contagion_basic` | M3 | later: M3 parts 4–5 (the history, memory, Plutchik; baselines, contagion, damping, the prompt) |
| `src/mood/tests.rs` | `test_contagion_rival_inverts` | M3 | later: M3 parts 4–5 (the history, memory, Plutchik; baselines, contagion, damping, the prompt) |
| `src/mood/tests.rs` | `test_contagion_zero_affinity` | M3 | later: M3 parts 4–5 (the history, memory, Plutchik; baselines, contagion, damping, the prompt) |
| `src/mood/tests.rs` | `test_group_mood_single` | M3 | later: M3 parts 4–5 (the history, memory, Plutchik; baselines, contagion, damping, the prompt) |
| `src/mood/tests.rs` | `test_group_mood_average` | M3 | later: M3 parts 4–5 (the history, memory, Plutchik; baselines, contagion, damping, the prompt) |
| `src/mood/tests.rs` | `test_group_mood_empty` | M3 | later: M3 parts 4–5 (the history, memory, Plutchik; baselines, contagion, damping, the prompt) |
| `src/mood/tests.rs` | `test_contagion_from_personality` | M3 | later: M3 parts 4–5 (the history, memory, Plutchik; baselines, contagion, damping, the prompt) |
| `src/mood/tests.rs` | `test_adaptive_baseline_new` | M3 | later: M3 parts 4–5 (the history, memory, Plutchik; baselines, contagion, damping, the prompt) |
| `src/mood/tests.rs` | `test_adaptive_baseline_adapts` | M3 | later: M3 parts 4–5 (the history, memory, Plutchik; baselines, contagion, damping, the prompt) |
| `src/mood/tests.rs` | `test_adaptive_baseline_recovery` | M3 | later: M3 parts 4–5 (the history, memory, Plutchik; baselines, contagion, damping, the prompt) |
| `src/mood/tests.rs` | `test_adaptive_baseline_serde` | M3 | later: M3 parts 4–5 (the history, memory, Plutchik; baselines, contagion, damping, the prompt) |
| `src/mood/tests.rs` | `test_volatility_stable` | M3 | later: M3 parts 4–5 (the history, memory, Plutchik; baselines, contagion, damping, the prompt) |
| `src/mood/tests.rs` | `test_volatility_varying` | M3 | later: M3 parts 4–5 (the history, memory, Plutchik; baselines, contagion, damping, the prompt) |
| `src/mood/tests.rs` | `test_momentum_escalating` | M3 | later: M3 parts 4–5 (the history, memory, Plutchik; baselines, contagion, damping, the prompt) |
| `src/mood/tests.rs` | `test_momentum_calming` | M3 | later: M3 parts 4–5 (the history, memory, Plutchik; baselines, contagion, damping, the prompt) |
| `src/mood/tests.rs` | `test_active_cause` | M3 | ported: `tests/mood.tcyr:981` |
| `src/mood/tests.rs` | `test_resolve_cause` | M3 | ported: `tests/mood.tcyr:981` |
| `src/mood/tests.rs` | `test_compound_love` | M3 | later: M3 parts 4–5 (the history, memory, Plutchik; baselines, contagion, damping, the prompt) |
| `src/mood/tests.rs` | `test_compound_contempt` | M3 | later: M3 parts 4–5 (the history, memory, Plutchik; baselines, contagion, damping, the prompt) |
| `src/mood/tests.rs` | `test_compound_none_neutral` | M3 | later: M3 parts 4–5 (the history, memory, Plutchik; baselines, contagion, damping, the prompt) |
| `src/mood/tests.rs` | `test_compound_display` | M3 | later: M3 parts 4–5 (the history, memory, Plutchik; baselines, contagion, damping, the prompt) |
| `src/mood/tests.rs` | `test_damped_underdamped` | M3 | later: M3 parts 4–5 (the history, memory, Plutchik; baselines, contagion, damping, the prompt) |
| `src/mood/tests.rs` | `test_damped_overdamped_settles` | M3 | later: M3 parts 4–5 (the history, memory, Plutchik; baselines, contagion, damping, the prompt) |
| `src/mood/tests.rs` | `test_damped_serde` | M3 | later: M3 parts 4–5 (the history, memory, Plutchik; baselines, contagion, damping, the prompt) |
| `src/mood/tests.rs` | `test_memory_record_recall` | M3 | later: M3 parts 4–5 (the history, memory, Plutchik; baselines, contagion, damping, the prompt) |
| `src/mood/tests.rs` | `test_memory_recall_missing` | M3 | later: M3 parts 4–5 (the history, memory, Plutchik; baselines, contagion, damping, the prompt) |
| `src/mood/tests.rs` | `test_memory_overwrite` | M3 | later: M3 parts 4–5 (the history, memory, Plutchik; baselines, contagion, damping, the prompt) |
| `src/mood/tests.rs` | `test_memory_capacity_eviction` | M3 | later: M3 parts 4–5 (the history, memory, Plutchik; baselines, contagion, damping, the prompt) |
| `src/mood/tests.rs` | `test_memory_decay` | M3 | later: M3 parts 4–5 (the history, memory, Plutchik; baselines, contagion, damping, the prompt) |
| `src/mood/tests.rs` | `test_memory_serde` | M3 | later: M3 parts 4–5 (the history, memory, Plutchik; baselines, contagion, damping, the prompt) |
| `src/mood/tests.rs` | `test_amplifier_neurotic_amplifies_negative` | M3 | later: M3 parts 4–5 (the history, memory, Plutchik; baselines, contagion, damping, the prompt) |
| `src/mood/tests.rs` | `audit_set_rejects_nan_and_clamps_inf` | M3 | ported: `tests/mood.tcyr:222` |
| `src/mood/tests.rs` | `audit_decay_and_blend_nan_are_noops` | M3 | ported: `tests/mood.tcyr:222` |
| `src/mood/tests.rs` | `audit_mood_vector_deserialize_sanitizes` | M3 | ported: `tests/mood.tcyr:262` |
| `src/mood/tests.rs` | `audit_dominant_emotion_ties_resolve_to_first` | M3 | ported: `tests/mood.tcyr:109` |
| `src/mood/tests.rs` | `audit_decay_half_life_rejects_nan` | M3 | ported: `tests/mood.tcyr:560` |
| `src/mood/tests.rs` | `audit_apply_decay_ignores_invalid_deserialized_half_life` | M3 | ported: `tests/mood.tcyr:613` |
| `src/mood/tests.rs` | `audit_apply_decay_sub_millisecond_precision` | M3 | ported: `tests/mood.tcyr:614` |
| `src/mood/tests.rs` | `audit_stimulate_at_applies_owed_decay_first` | M3 | ported: `tests/mood.tcyr:711` |
| `src/mood/tests.rs` | `audit_stimulate_at_past_time_does_not_rewind_clock` | M3 | ported: `tests/mood.tcyr:712` |
| `src/mood/tests.rs` | `audit_apply_trigger_at_uses_supplied_clock` | M3 | ported: `tests/mood.tcyr:713` |
| `src/mood/tests.rs` | `audit_active_causes_dedupe_and_cap` | M3 | ported: `tests/mood.tcyr:981` |
| `src/mood/tests.rs` | `audit_group_mood_does_not_saturate` | M3 | later: M3 parts 4–5 (the history, memory, Plutchik; baselines, contagion, damping, the prompt) |
| `src/mood/tests.rs` | `audit_contagion_clamps_affinity_and_params` | M3 | later: M3 parts 4–5 (the history, memory, Plutchik; baselines, contagion, damping, the prompt) |
| `src/mood/tests.rs` | `audit_recall_biased_amplifies_congruent_mood` | M3 | later: M3 parts 4–5 (the history, memory, Plutchik; baselines, contagion, damping, the prompt) |
| `src/mood/tests.rs` | `audit_memory_bank_nan_and_capacity` | M3 | later: M3 parts 4–5 (the history, memory, Plutchik; baselines, contagion, damping, the prompt) |
| `src/mood/tests.rs` | `audit_history_deserialize_enforces_capacity` | M3 | later: M3 parts 4–5 (the history, memory, Plutchik; baselines, contagion, damping, the prompt) |
| `src/mood/tests.rs` | `audit_state_distribution_is_deterministic` | M3 | later: M3 parts 4–5 (the history, memory, Plutchik; baselines, contagion, damping, the prompt) |
| `src/mood/tests.rs` | `audit_damped_response_large_dt_is_stable` | M3 | later: M3 parts 4–5 (the history, memory, Plutchik; baselines, contagion, damping, the prompt) |
| `src/traits/mod.rs` | `test_trait_kind_all` | M2 | ported: `tests/traits.tcyr:96` |
| `src/traits/mod.rs` | `test_trait_kind_index` | M2 | ported: `tests/traits.tcyr:96` |
| `src/traits/mod.rs` | `test_trait_kind_index_unique` | M2 | ported: `tests/traits.tcyr:96` |
| `src/traits/mod.rs` | `test_trait_kind_display` | M2 | ported: `tests/traits.tcyr:121` |
| `src/traits/mod.rs` | `test_trait_level_numeric` | M2 | ported: `tests/traits.tcyr:180` |
| `src/traits/mod.rs` | `test_trait_level_normalized` | M2 | ported: `tests/traits.tcyr:191` |
| `src/traits/mod.rs` | `test_trait_level_from_numeric` | M2 | ported: `tests/traits.tcyr:207` |
| `src/traits/mod.rs` | `test_trait_level_ordering` | M2 | ported: `tests/traits.tcyr:249` |
| `src/traits/mod.rs` | `test_trait_level_name` | M2 | ported: `tests/traits.tcyr:308` |
| `src/traits/mod.rs` | `test_trait_behavior_balanced_returns_none` | M2 | ported: `tests/traits.tcyr:352` |
| `src/traits/mod.rs` | `test_trait_behavior_non_balanced` | M2 | ported: `tests/traits.tcyr:352` |
| `src/traits/mod.rs` | `test_personality_profile_new` | M2 | ported: `tests/traits.tcyr:597` |
| `src/traits/mod.rs` | `test_personality_set_get` | M2 | ported: `tests/traits.tcyr:597` |
| `src/traits/mod.rs` | `test_active_traits` | M2 | ported: `tests/traits.tcyr:614` |
| `src/traits/mod.rs` | `test_behavioral_instructions` | M2 | ported: `tests/traits.tcyr:614` |
| `src/traits/mod.rs` | `test_compose_prompt_empty` | M2 | ported: `tests/traits.tcyr:648` |
| `src/traits/mod.rs` | `test_compose_prompt_with_traits` | M2 | ported: `tests/traits.tcyr:648` |
| `src/traits/mod.rs` | `test_distance_same` | M2 | ported: `tests/traits.tcyr:672` |
| `src/traits/mod.rs` | `test_distance_different` | M2 | ported: `tests/traits.tcyr:672` |
| `src/traits/mod.rs` | `test_serde_roundtrip` | M2 | ported: `tests/traits.tcyr:1004` |
| `src/traits/mod.rs` | `test_trait_kind_default_level` | M2 | ported: `tests/traits.tcyr:163` |
| `src/traits/mod.rs` | `test_trait_kind_levels` | M2 | ported: `tests/traits.tcyr:163` |
| `src/traits/mod.rs` | `test_trait_kind_display_all` | M2 | ported: `tests/traits.tcyr:121` |
| `src/traits/mod.rs` | `test_trait_level_display` | M2 | ported: `tests/traits.tcyr:259` |
| `src/traits/mod.rs` | `test_trait_level_numeric_all` | M2 | ported: `tests/traits.tcyr:180` |
| `src/traits/mod.rs` | `test_trait_level_normalized_all` | M2 | ported: `tests/traits.tcyr:191` |
| `src/traits/mod.rs` | `test_trait_level_from_numeric_all_valid` | M2 | ported: `tests/traits.tcyr:207` |
| `src/traits/mod.rs` | `test_trait_level_from_numeric_invalid` | M2 | ported: `tests/traits.tcyr:208` |
| `src/traits/mod.rs` | `test_trait_level_name_all_kinds` | M2 | ported: `tests/traits.tcyr:331` |
| `src/traits/mod.rs` | `test_trait_level_name_balanced_always_balanced` | M2 | ported: `tests/traits.tcyr:331` |
| `src/traits/mod.rs` | `test_trait_behavior_all_non_balanced_return_some` | M2 | ported: `tests/traits.tcyr:375` |
| `src/traits/mod.rs` | `test_trait_behavior_text_nonempty` | M2 | ported: `tests/traits.tcyr:375` |
| `src/traits/mod.rs` | `test_trait_value_struct` | M2 | ported: `tests/traits.tcyr:490` |
| `src/traits/mod.rs` | `test_trait_value_serde` | M2 | ported: `tests/traits.tcyr:490` |
| `src/traits/mod.rs` | `test_personality_profile_description` | M2 | ported: `tests/traits.tcyr:702` |
| `src/traits/mod.rs` | `test_active_traits_returns_correct_values` | M2 | ported: `tests/traits.tcyr:614` |
| `src/traits/mod.rs` | `test_compose_prompt_bullet_count` | M2 | ported: `tests/traits.tcyr:648` |
| `src/traits/mod.rs` | `test_distance_max_extremes` | M2 | ported: `tests/traits.tcyr:672` |
| `src/traits/mod.rs` | `test_serde_roundtrip_with_description` | M2 | ported: `tests/traits.tcyr:1004` |
| `src/traits/mod.rs` | `test_trait_kind_serde` | M2 | ported: `tests/traits.tcyr:515` |
| `src/traits/mod.rs` | `test_trait_level_serde` | M2 | ported: `tests/traits.tcyr:534` |
| `src/traits/mod.rs` | `test_trait_group_all` | M2 | ported: `tests/traits.tcyr:419` |
| `src/traits/mod.rs` | `test_trait_group_covers_all_traits` | M2 | ported: `tests/traits.tcyr:419` |
| `src/traits/mod.rs` | `test_trait_group_no_overlap` | M2 | ported: `tests/traits.tcyr:419` |
| `src/traits/mod.rs` | `test_trait_kind_group_roundtrip` | M2 | ported: `tests/traits.tcyr:452` |
| `src/traits/mod.rs` | `test_trait_group_display` | M2 | ported: `tests/traits.tcyr:476` |
| `src/traits/mod.rs` | `test_trait_group_serde` | M2 | ported: `tests/traits.tcyr:534` |
| `src/traits/mod.rs` | `test_set_group` | M2 | ported: `tests/traits.tcyr:716` |
| `src/traits/mod.rs` | `test_group_average_balanced` | M2 | ported: `tests/traits.tcyr:737` |
| `src/traits/mod.rs` | `test_group_average_extreme` | M2 | ported: `tests/traits.tcyr:737` |
| `src/traits/mod.rs` | `test_compatibility_identical` | M2 | ported: `tests/traits.tcyr:757` |
| `src/traits/mod.rs` | `test_compatibility_opposite` | M2 | ported: `tests/traits.tcyr:757` |
| `src/traits/mod.rs` | `test_compatibility_symmetric` | M2 | ported: `tests/traits.tcyr:757` |
| `src/traits/mod.rs` | `test_compatibility_range` | M2 | ported: `tests/traits.tcyr:758` |
| `src/traits/mod.rs` | `test_cosine_same_direction_different_magnitude` | M2 | ported: `tests/traits.tcyr:815` |
| `src/traits/mod.rs` | `test_cosine_orthogonal_traits` | M2 | ported: `tests/traits.tcyr:815` |
| `src/traits/mod.rs` | `test_group_compatibility_identical` | M2 | ported: `tests/traits.tcyr:848` |
| `src/traits/mod.rs` | `test_group_compatibility_partial_match` | M2 | ported: `tests/traits.tcyr:848` |
| `src/traits/mod.rs` | `test_blend_zero` | M2 | ported: `tests/traits.tcyr:882` |
| `src/traits/mod.rs` | `test_blend_one` | M2 | ported: `tests/traits.tcyr:882` |
| `src/traits/mod.rs` | `test_blend_midpoint` | M2 | ported: `tests/traits.tcyr:882` |
| `src/traits/mod.rs` | `test_blend_name` | M2 | ported: `tests/traits.tcyr:882` |
| `src/traits/mod.rs` | `test_blend_clamps_t` | M2 | ported: `tests/traits.tcyr:882` |
| `src/traits/mod.rs` | `test_from_normalized` | M2 | ported: `tests/traits.tcyr:272` |
| `src/traits/mod.rs` | `test_from_normalized_snaps` | M2 | ported: `tests/traits.tcyr:272` |
| `src/traits/mod.rs` | `test_from_normalized_clamps` | M2 | ported: `tests/traits.tcyr:272` |
| `src/traits/mod.rs` | `test_mutate_toward_no_change_when_equal` | M2 | ported: `tests/traits.tcyr:932` |
| `src/traits/mod.rs` | `test_mutate_toward_gradual` | M2 | ported: `tests/traits.tcyr:932` |
| `src/traits/mod.rs` | `test_mutate_toward_full_rate` | M2 | ported: `tests/traits.tcyr:933` |
| `src/traits/mod.rs` | `test_mutate_toward_multiple_traits` | M2 | ported: `tests/traits.tcyr:966` |
| `src/traits/mod.rs` | `test_mutate_toward_converges` | M2 | ported: `tests/traits.tcyr:966` |
| `src/traits/mod.rs` | `test_mutate_toward_downward` | M2 | ported: `tests/traits.tcyr:933` |
| `src/traits/mod.rs` | `test_mutate_toward_zero_rate_is_noop` | M2 | ported: `tests/traits.tcyr:934` |
| `src/traits/mod.rs` | `test_new_trait_level_names` | M2 | ported: `tests/traits.tcyr:308` |
| `src/traits/mod.rs` | `test_new_trait_behaviors` | M2 | ported: `tests/traits.tcyr:353` |
| `src/traits/mod.rs` | `test_new_traits_in_groups` | M2 | ported: `tests/traits.tcyr:452` |
| `src/traits/mod.rs` | `test_professional_group` | M2 | ported: `tests/traits.tcyr:452` |
| `src/traits/mod.rs` | `test_professional_group_display` | M2 | ported: `tests/traits.tcyr:476` |
| `src/traits/mod.rs` | `test_set_professional_group` | M2 | ported: `tests/traits.tcyr:716` |
| `src/traits/mod.rs` | `test_new_trait_display` | M2 | ported: `tests/traits.tcyr:121` |
| `src/traits/mod.rs` | `test_new_trait_serde` | M2 | ported: `tests/traits.tcyr:515` |
| `src/traits/mod.rs` | `test_professional_group_serde` | M2 | ported: `tests/traits.tcyr:534` |
| `src/traits/mod.rs` | `test_to_markdown` | M2 | ported: `tests/traits.tcyr:1163` |
| `src/traits/mod.rs` | `test_from_markdown_roundtrip` | M2 | ported: `tests/traits.tcyr:1163` |
| `src/traits/mod.rs` | `test_from_markdown_missing_name` | M2 | ported: `tests/traits.tcyr:1163` |
| `src/traits/mod.rs` | `test_from_markdown_no_description` | M2 | ported: `tests/traits.tcyr:1164` |
| `src/traits/mod.rs` | `test_markdown_all_presets_roundtrip` | M2 | ported: `tests/traits.tcyr:1230` |
| `src/traits/mod.rs` | `test_parse_trait_kind_all` | M2 | ported: `tests/traits.tcyr:1260` |
| `src/traits/mod.rs` | `test_parse_trait_level_all` | M2 | ported: `tests/traits.tcyr:1260` |
| `src/traits/mod.rs` | `test_parse_unknown` | M2 | ported: `tests/traits.tcyr:1260` |
| `src/traits/mod.rs` | `test_to_ocean_balanced` | M2 | ported: `tests/traits.tcyr:1285` |
| `src/traits/mod.rs` | `test_to_ocean_warm_creative` | M2 | ported: `tests/traits.tcyr:1285` |
| `src/traits/mod.rs` | `test_to_ocean_skeptical_impatient` | M2 | ported: `tests/traits.tcyr:1285` |
| `src/traits/mod.rs` | `test_profile_from_ocean_roundtrip_direction` | M2 | ported: `tests/traits.tcyr:1286` |
| `src/traits/mod.rs` | `test_ocean_serde` | M2 | ported: `tests/traits.tcyr:1286` |
| `src/traits/mod.rs` | `test_entropy_all_balanced` | M2 | ported: `tests/traits.tcyr:1358` |
| `src/traits/mod.rs` | `test_entropy_mixed` | M2 | ported: `tests/traits.tcyr:1358` |
| `src/traits/mod.rs` | `test_extremity_all_balanced` | M2 | ported: `tests/traits.tcyr:1358` |
| `src/traits/mod.rs` | `test_extremity_all_highest` | M2 | ported: `tests/traits.tcyr:1359` |
| `src/traits/mod.rs` | `test_extremity_range` | M2 | ported: `tests/traits.tcyr:1359` |
| `src/traits/mod.rs` | `audit_compat_one_balanced_profile_is_neutral` | M2 | ported: `tests/traits.tcyr:758` |
| `src/traits/mod.rs` | `audit_mutate_toward_low_rate_moves_one_level` | M2 | ported: `tests/traits.tcyr:967` |
| `src/traits/mod.rs` | `audit_blend_nan_keeps_self` | M2 | ported: `tests/traits.tcyr:883` |
| `src/traits/mod.rs` | `audit_markdown_description_rows_are_not_traits` | M2 | ported: `tests/traits.tcyr:1164` |
| `src/traits/mod.rs` | `audit_profile_serialization_is_byte_stable` | M2 | ported: `tests/traits.tcyr:1005` |
| `src/types.rs` | `normalized01_clamps_high` | M1a | ported: `tests/types.tcyr:62` |
| `src/types.rs` | `normalized01_clamps_low` | M1a | ported: `tests/types.tcyr:62` |
| `src/types.rs` | `normalized01_passthrough` | M1a | ported: `tests/types.tcyr:62` |
| `src/types.rs` | `normalized01_constants` | M1a | ported: `tests/types.tcyr:75` |
| `src/types.rs` | `normalized01_default` | M1a | ported: `tests/types.tcyr:75` |
| `src/types.rs` | `normalized01_from_f32` | M1a | ported: `tests/types.tcyr:86` |
| `src/types.rs` | `normalized01_serde_roundtrip` | M1a | ported: `tests/types.tcyr:393` |
| `src/types.rs` | `normalized01_deserialize_clamps` | M1a | ported: `tests/types.tcyr:393` |
| `src/types.rs` | `normalized01_nan_becomes_zero` | M1a | ported: `tests/types.tcyr:96` |
| `src/types.rs` | `normalized01_display` | M1a | ported: `tests/types.tcyr:110` |
| `src/types.rs` | `normalized01_partial_ord` | M1a | ported: `tests/types.tcyr:120` |
| `src/types.rs` | `balanced11_clamps_high` | M1a | ported: `tests/types.tcyr:136` |
| `src/types.rs` | `balanced11_clamps_low` | M1a | ported: `tests/types.tcyr:136` |
| `src/types.rs` | `balanced11_passthrough` | M1a | ported: `tests/types.tcyr:136` |
| `src/types.rs` | `balanced11_constants` | M1a | ported: `tests/types.tcyr:149` |
| `src/types.rs` | `balanced11_default` | M1a | ported: `tests/types.tcyr:149` |
| `src/types.rs` | `balanced11_from_f32` | M1a | ported: `tests/types.tcyr:160` |
| `src/types.rs` | `balanced11_nan_becomes_zero` | M1a | ported: `tests/types.tcyr:170` |
| `src/types.rs` | `balanced11_serde_roundtrip` | M1a | ported: `tests/types.tcyr:408` |
| `src/types.rs` | `balanced11_deserialize_clamps` | M1a | ported: `tests/types.tcyr:408` |
| `src/types.rs` | `balanced11_display` | M1a | ported: `tests/types.tcyr:184` |
| `src/types.rs` | `balanced11_partial_ord` | M1a | ported: `tests/types.tcyr:194` |
| `src/types.rs` | `classifier_high` | M1a | ported: `tests/types.tcyr:206` |
| `src/types.rs` | `classifier_medium` | M1a | ported: `tests/types.tcyr:206` |
| `src/types.rs` | `classifier_low` | M1a | ported: `tests/types.tcyr:206` |
| `src/types.rs` | `classifier_boundary` | M1a | ported: `tests/types.tcyr:206` |
| `src/types.rs` | `evict_min_removes_lowest` | M1a | ported: `tests/types.tcyr:224` |
| `src/types.rs` | `evict_min_empty` | M1a | ported: `tests/types.tcyr:254` |
| `src/types.rs` | `evict_min_single` | M1a | ported: `tests/types.tcyr:254` |
| `src/types.rs` | `evict_min_by_field` | M1a | ported: `tests/types.tcyr:266` |
| `src/types.rs` | `audit_evict_min_never_prefers_nan` | M1a | ported: `tests/types.tcyr:278` |
| `src/types.rs` | `audit_clamp_or_maps_nan` | M1a | ported: `tests/types.tcyr:293` |
| `src/types.rs` | `doc Normalized01` | M1a | ported: `tests/types.tcyr:309` |
| `src/types.rs` | `doc Balanced11` | M1a | ported: `tests/types.tcyr:309` |
| `src/types.rs` | `doc ThresholdClassifier` | M1a | ported: `tests/types.tcyr:327` |
| `src/types.rs` | `doc evict_min` | M1a | ported: `tests/types.tcyr:327` |
| `tests/integration.rs` | `test_multiple_stimulations_accumulate` | M11 | ported: `tests/mood.tcyr:714` |
| `tests/integration.rs` | `test_opposing_stimulations_cancel` | M11 | ported: `tests/mood.tcyr:714` |
| `tests/integration.rs` | `test_decay_reduces_deviation` | M11 | ported: `tests/mood.tcyr:615` |
| `tests/integration.rs` | `test_emotional_state_serde_roundtrip` | M11 | ported: `tests/mood.tcyr:1035` |
| `tests/integration.rs` | `test_personality_profile_serde_with_description` | M11 | ported: `tests/traits.tcyr:1006` |
| `tests/integration.rs` | `test_trigger_classify_history_pipeline` | M11 | later: M3 parts 4–5 (the history, memory, Plutchik; baselines, contagion, damping, the prompt) |
| `tests/integration.rs` | `test_mood_influences_trait_expression` | M11 | later: M3 parts 4–5 (the history, memory, Plutchik; baselines, contagion, damping, the prompt) |
