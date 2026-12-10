# Rust-test ledger

> **Generated** by `python3 -I -B scripts/rust_test_ledger.py .`; `--check` gates it (port plan §6.2). Every
> test of the frozen Rust spec (`rust-old/`, bhava 2.1.0; read through its recorded facts, D17) ports to a
> Cyrius test whose doc comment names it (`# rust <file>: <test>`) when its module's part lands: its unit
> and integration tests by fn name, its doc tests as `doc <item>`. A test whose subject the port does not
> carry is attributed to the ADR 009 row that drops it (plan §6.2's proposal, awaiting the maintainer's
> confirmation).
> The golden corpus (`tests/golden/`) checks every ported function on its grid besides.

**1487 Rust tests** (1397 unit and integration, 90 doc): 108 ported, 1 attributed, 62 due in a later part, 1316 not yet due. Ported modules: error, types, curves, macros, traits.

| Milestone | Tests | Ported | Attributed |
|---|---|---|---|
| M1a | 65 | 64 | 1 |
| M2 | 105 | 44 | 0 |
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
| `src/traits/mod.rs` | `test_trait_kind_all` | M2 | ported: `tests/traits.tcyr:88` |
| `src/traits/mod.rs` | `test_trait_kind_index` | M2 | ported: `tests/traits.tcyr:88` |
| `src/traits/mod.rs` | `test_trait_kind_index_unique` | M2 | ported: `tests/traits.tcyr:88` |
| `src/traits/mod.rs` | `test_trait_kind_display` | M2 | ported: `tests/traits.tcyr:113` |
| `src/traits/mod.rs` | `test_trait_level_numeric` | M2 | ported: `tests/traits.tcyr:172` |
| `src/traits/mod.rs` | `test_trait_level_normalized` | M2 | ported: `tests/traits.tcyr:183` |
| `src/traits/mod.rs` | `test_trait_level_from_numeric` | M2 | ported: `tests/traits.tcyr:199` |
| `src/traits/mod.rs` | `test_trait_level_ordering` | M2 | ported: `tests/traits.tcyr:241` |
| `src/traits/mod.rs` | `test_trait_level_name` | M2 | ported: `tests/traits.tcyr:300` |
| `src/traits/mod.rs` | `test_trait_behavior_balanced_returns_none` | M2 | ported: `tests/traits.tcyr:344` |
| `src/traits/mod.rs` | `test_trait_behavior_non_balanced` | M2 | ported: `tests/traits.tcyr:344` |
| `src/traits/mod.rs` | `test_personality_profile_new` | M2 | later: M2 part 2 (PersonalityProfile, its Markdown and JSON) |
| `src/traits/mod.rs` | `test_personality_set_get` | M2 | later: M2 part 2 (PersonalityProfile, its Markdown and JSON) |
| `src/traits/mod.rs` | `test_active_traits` | M2 | later: M2 part 2 (PersonalityProfile, its Markdown and JSON) |
| `src/traits/mod.rs` | `test_behavioral_instructions` | M2 | later: M2 part 2 (PersonalityProfile, its Markdown and JSON) |
| `src/traits/mod.rs` | `test_compose_prompt_empty` | M2 | later: M2 part 2 (PersonalityProfile, its Markdown and JSON) |
| `src/traits/mod.rs` | `test_compose_prompt_with_traits` | M2 | later: M2 part 2 (PersonalityProfile, its Markdown and JSON) |
| `src/traits/mod.rs` | `test_distance_same` | M2 | later: M2 part 2 (PersonalityProfile, its Markdown and JSON) |
| `src/traits/mod.rs` | `test_distance_different` | M2 | later: M2 part 2 (PersonalityProfile, its Markdown and JSON) |
| `src/traits/mod.rs` | `test_serde_roundtrip` | M2 | later: M2 part 2 (PersonalityProfile, its Markdown and JSON) |
| `src/traits/mod.rs` | `test_trait_kind_default_level` | M2 | ported: `tests/traits.tcyr:155` |
| `src/traits/mod.rs` | `test_trait_kind_levels` | M2 | ported: `tests/traits.tcyr:155` |
| `src/traits/mod.rs` | `test_trait_kind_display_all` | M2 | ported: `tests/traits.tcyr:113` |
| `src/traits/mod.rs` | `test_trait_level_display` | M2 | ported: `tests/traits.tcyr:251` |
| `src/traits/mod.rs` | `test_trait_level_numeric_all` | M2 | ported: `tests/traits.tcyr:172` |
| `src/traits/mod.rs` | `test_trait_level_normalized_all` | M2 | ported: `tests/traits.tcyr:183` |
| `src/traits/mod.rs` | `test_trait_level_from_numeric_all_valid` | M2 | ported: `tests/traits.tcyr:199` |
| `src/traits/mod.rs` | `test_trait_level_from_numeric_invalid` | M2 | ported: `tests/traits.tcyr:200` |
| `src/traits/mod.rs` | `test_trait_level_name_all_kinds` | M2 | ported: `tests/traits.tcyr:323` |
| `src/traits/mod.rs` | `test_trait_level_name_balanced_always_balanced` | M2 | ported: `tests/traits.tcyr:323` |
| `src/traits/mod.rs` | `test_trait_behavior_all_non_balanced_return_some` | M2 | ported: `tests/traits.tcyr:367` |
| `src/traits/mod.rs` | `test_trait_behavior_text_nonempty` | M2 | ported: `tests/traits.tcyr:367` |
| `src/traits/mod.rs` | `test_trait_value_struct` | M2 | ported: `tests/traits.tcyr:482` |
| `src/traits/mod.rs` | `test_trait_value_serde` | M2 | ported: `tests/traits.tcyr:482` |
| `src/traits/mod.rs` | `test_personality_profile_description` | M2 | later: M2 part 2 (PersonalityProfile, its Markdown and JSON) |
| `src/traits/mod.rs` | `test_active_traits_returns_correct_values` | M2 | later: M2 part 2 (PersonalityProfile, its Markdown and JSON) |
| `src/traits/mod.rs` | `test_compose_prompt_bullet_count` | M2 | later: M2 part 2 (PersonalityProfile, its Markdown and JSON) |
| `src/traits/mod.rs` | `test_distance_max_extremes` | M2 | later: M2 part 2 (PersonalityProfile, its Markdown and JSON) |
| `src/traits/mod.rs` | `test_serde_roundtrip_with_description` | M2 | later: M2 part 2 (PersonalityProfile, its Markdown and JSON) |
| `src/traits/mod.rs` | `test_trait_kind_serde` | M2 | ported: `tests/traits.tcyr:507` |
| `src/traits/mod.rs` | `test_trait_level_serde` | M2 | ported: `tests/traits.tcyr:526` |
| `src/traits/mod.rs` | `test_trait_group_all` | M2 | ported: `tests/traits.tcyr:411` |
| `src/traits/mod.rs` | `test_trait_group_covers_all_traits` | M2 | ported: `tests/traits.tcyr:411` |
| `src/traits/mod.rs` | `test_trait_group_no_overlap` | M2 | ported: `tests/traits.tcyr:411` |
| `src/traits/mod.rs` | `test_trait_kind_group_roundtrip` | M2 | ported: `tests/traits.tcyr:444` |
| `src/traits/mod.rs` | `test_trait_group_display` | M2 | ported: `tests/traits.tcyr:468` |
| `src/traits/mod.rs` | `test_trait_group_serde` | M2 | ported: `tests/traits.tcyr:526` |
| `src/traits/mod.rs` | `test_set_group` | M2 | later: M2 part 2 (PersonalityProfile, its Markdown and JSON) |
| `src/traits/mod.rs` | `test_group_average_balanced` | M2 | later: M2 part 2 (PersonalityProfile, its Markdown and JSON) |
| `src/traits/mod.rs` | `test_group_average_extreme` | M2 | later: M2 part 2 (PersonalityProfile, its Markdown and JSON) |
| `src/traits/mod.rs` | `test_compatibility_identical` | M2 | later: M2 part 2 (PersonalityProfile, its Markdown and JSON) |
| `src/traits/mod.rs` | `test_compatibility_opposite` | M2 | later: M2 part 2 (PersonalityProfile, its Markdown and JSON) |
| `src/traits/mod.rs` | `test_compatibility_symmetric` | M2 | later: M2 part 2 (PersonalityProfile, its Markdown and JSON) |
| `src/traits/mod.rs` | `test_compatibility_range` | M2 | later: M2 part 2 (PersonalityProfile, its Markdown and JSON) |
| `src/traits/mod.rs` | `test_cosine_same_direction_different_magnitude` | M2 | later: M2 part 2 (PersonalityProfile, its Markdown and JSON) |
| `src/traits/mod.rs` | `test_cosine_orthogonal_traits` | M2 | later: M2 part 2 (PersonalityProfile, its Markdown and JSON) |
| `src/traits/mod.rs` | `test_group_compatibility_identical` | M2 | later: M2 part 2 (PersonalityProfile, its Markdown and JSON) |
| `src/traits/mod.rs` | `test_group_compatibility_partial_match` | M2 | later: M2 part 2 (PersonalityProfile, its Markdown and JSON) |
| `src/traits/mod.rs` | `test_blend_zero` | M2 | later: M2 part 2 (PersonalityProfile, its Markdown and JSON) |
| `src/traits/mod.rs` | `test_blend_one` | M2 | later: M2 part 2 (PersonalityProfile, its Markdown and JSON) |
| `src/traits/mod.rs` | `test_blend_midpoint` | M2 | later: M2 part 2 (PersonalityProfile, its Markdown and JSON) |
| `src/traits/mod.rs` | `test_blend_name` | M2 | later: M2 part 2 (PersonalityProfile, its Markdown and JSON) |
| `src/traits/mod.rs` | `test_blend_clamps_t` | M2 | later: M2 part 2 (PersonalityProfile, its Markdown and JSON) |
| `src/traits/mod.rs` | `test_from_normalized` | M2 | ported: `tests/traits.tcyr:264` |
| `src/traits/mod.rs` | `test_from_normalized_snaps` | M2 | ported: `tests/traits.tcyr:264` |
| `src/traits/mod.rs` | `test_from_normalized_clamps` | M2 | ported: `tests/traits.tcyr:264` |
| `src/traits/mod.rs` | `test_mutate_toward_no_change_when_equal` | M2 | later: M2 part 2 (PersonalityProfile, its Markdown and JSON) |
| `src/traits/mod.rs` | `test_mutate_toward_gradual` | M2 | later: M2 part 2 (PersonalityProfile, its Markdown and JSON) |
| `src/traits/mod.rs` | `test_mutate_toward_full_rate` | M2 | later: M2 part 2 (PersonalityProfile, its Markdown and JSON) |
| `src/traits/mod.rs` | `test_mutate_toward_multiple_traits` | M2 | later: M2 part 2 (PersonalityProfile, its Markdown and JSON) |
| `src/traits/mod.rs` | `test_mutate_toward_converges` | M2 | later: M2 part 2 (PersonalityProfile, its Markdown and JSON) |
| `src/traits/mod.rs` | `test_mutate_toward_downward` | M2 | later: M2 part 2 (PersonalityProfile, its Markdown and JSON) |
| `src/traits/mod.rs` | `test_mutate_toward_zero_rate_is_noop` | M2 | later: M2 part 2 (PersonalityProfile, its Markdown and JSON) |
| `src/traits/mod.rs` | `test_new_trait_level_names` | M2 | ported: `tests/traits.tcyr:300` |
| `src/traits/mod.rs` | `test_new_trait_behaviors` | M2 | ported: `tests/traits.tcyr:345` |
| `src/traits/mod.rs` | `test_new_traits_in_groups` | M2 | ported: `tests/traits.tcyr:444` |
| `src/traits/mod.rs` | `test_professional_group` | M2 | ported: `tests/traits.tcyr:444` |
| `src/traits/mod.rs` | `test_professional_group_display` | M2 | ported: `tests/traits.tcyr:468` |
| `src/traits/mod.rs` | `test_set_professional_group` | M2 | later: M2 part 2 (PersonalityProfile, its Markdown and JSON) |
| `src/traits/mod.rs` | `test_new_trait_display` | M2 | ported: `tests/traits.tcyr:113` |
| `src/traits/mod.rs` | `test_new_trait_serde` | M2 | ported: `tests/traits.tcyr:507` |
| `src/traits/mod.rs` | `test_professional_group_serde` | M2 | ported: `tests/traits.tcyr:526` |
| `src/traits/mod.rs` | `test_to_markdown` | M2 | later: M2 part 2 (PersonalityProfile, its Markdown and JSON) |
| `src/traits/mod.rs` | `test_from_markdown_roundtrip` | M2 | later: M2 part 2 (PersonalityProfile, its Markdown and JSON) |
| `src/traits/mod.rs` | `test_from_markdown_missing_name` | M2 | later: M2 part 2 (PersonalityProfile, its Markdown and JSON) |
| `src/traits/mod.rs` | `test_from_markdown_no_description` | M2 | later: M2 part 2 (PersonalityProfile, its Markdown and JSON) |
| `src/traits/mod.rs` | `test_markdown_all_presets_roundtrip` | M2 | later: M2 part 2 (PersonalityProfile, its Markdown and JSON) |
| `src/traits/mod.rs` | `test_parse_trait_kind_all` | M2 | later: M2 part 2 (PersonalityProfile, its Markdown and JSON) |
| `src/traits/mod.rs` | `test_parse_trait_level_all` | M2 | later: M2 part 2 (PersonalityProfile, its Markdown and JSON) |
| `src/traits/mod.rs` | `test_parse_unknown` | M2 | later: M2 part 2 (PersonalityProfile, its Markdown and JSON) |
| `src/traits/mod.rs` | `test_to_ocean_balanced` | M2 | later: M2 part 3 (OCEAN) |
| `src/traits/mod.rs` | `test_to_ocean_warm_creative` | M2 | later: M2 part 3 (OCEAN) |
| `src/traits/mod.rs` | `test_to_ocean_skeptical_impatient` | M2 | later: M2 part 3 (OCEAN) |
| `src/traits/mod.rs` | `test_profile_from_ocean_roundtrip_direction` | M2 | later: M2 part 3 (OCEAN) |
| `src/traits/mod.rs` | `test_ocean_serde` | M2 | later: M2 part 3 (OCEAN) |
| `src/traits/mod.rs` | `test_entropy_all_balanced` | M2 | later: M2 part 3 (OCEAN) |
| `src/traits/mod.rs` | `test_entropy_mixed` | M2 | later: M2 part 3 (OCEAN) |
| `src/traits/mod.rs` | `test_extremity_all_balanced` | M2 | later: M2 part 3 (OCEAN) |
| `src/traits/mod.rs` | `test_extremity_all_highest` | M2 | later: M2 part 3 (OCEAN) |
| `src/traits/mod.rs` | `test_extremity_range` | M2 | later: M2 part 3 (OCEAN) |
| `src/traits/mod.rs` | `audit_compat_one_balanced_profile_is_neutral` | M2 | later: M2 part 2 (PersonalityProfile, its Markdown and JSON) |
| `src/traits/mod.rs` | `audit_mutate_toward_low_rate_moves_one_level` | M2 | later: M2 part 2 (PersonalityProfile, its Markdown and JSON) |
| `src/traits/mod.rs` | `audit_blend_nan_keeps_self` | M2 | later: M2 part 2 (PersonalityProfile, its Markdown and JSON) |
| `src/traits/mod.rs` | `audit_markdown_description_rows_are_not_traits` | M2 | later: M2 part 2 (PersonalityProfile, its Markdown and JSON) |
| `src/traits/mod.rs` | `audit_profile_serialization_is_byte_stable` | M2 | later: M2 part 2 (PersonalityProfile, its Markdown and JSON) |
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
| `tests/integration.rs` | `test_personality_profile_serde_with_description` | M11 | later: M2 part 2 (PersonalityProfile's JSON) |
