#!/usr/bin/env python3
"""Surface parity (port plan §6.2, every milestone's gate): every public item of the Rust spec has its Cyrius name.

    python3 -I -B scripts/surface_parity.py .

sharira's scripts/surface_parity.py (jantu's, mastishk's before it), with bhava's names (D4) and modules, reading the
spec only through its recorded facts (D17): rustsrc.public_items answers from scripts/oracle/spec_facts.txt, so this
runs without rust-old/. For each module whose part has landed (PORTED), it checks that src/*.cyr defines the name D4
gives each public item in the f32 tier:

- `pub fn f`                                 -> `fn bhv_f(`
- `impl T { pub fn m }`                      -> `fn bhv_<t>_m(`, with <t> from TYPES
- `pub struct T` / `pub enum T`              -> `struct <TYPES[T]>` / `enum <TYPES[T]>`
- a variant of a public enum                 -> its member, VARIANT's rule for the enum (`BHV_ERR_<SNAKE>` for
                                                BhavaError)
- `#[derive(PartialEq)]`                     -> `fn bhv_<t>_eq(`
- `#[derive(Serialize)]` / `Deserialize`     -> `fn bhv_<t>_to_json(` / `fn bhv_<t>_from_json(` (D6)
- `impl Display for T`, thiserror's Error    -> `fn bhv_<t>_display(`
- `impl Default for T`, `#[derive(Default)]` -> `fn bhv_<t>_default(`
- `impl From<f32> for T`                     -> `fn bhv_<t>_from(`
- `impl T { pub const X }`                   -> `var BHV_<MODULE>_<T>_X` (src/constants.cyr)
- `pub trait T` and each `fn m` of it        -> `trait <TYPES[T]>` and its `fn m(`
- `impl T for U`, T a trait of the spec's    -> `impl <TYPES[T]> for <TYPES[U]>`
- `#[derive(Debug)]`                         -> not carried (D13; ADR 009 row 30)

Where the rules give no single name, MAPPED lists the Cyrius names that carry the item, and they are checked too; an
item the accepted decisions drop is NOT_CARRIED, with its ADR 009 row. There are no other exemptions. A module not yet
PORTED is counted under its milestone. Exits 1 on a missing name (MISSING), an item no rule or entry covers (UNKNOWN),
or a MAPPED or NOT_CARRIED entry that names no Rust item (STALE). The f64 tier's names are checked from M12, when its
twins exist (ADR 012 Decision 3). Nothing here runs Rust (ADR 008).
"""
import re
import sys
from pathlib import Path

root = Path(sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith("-") else ".").resolve()
sys.path.insert(0, str(root / "scripts/oracle"))
import rustsrc as rs  # noqa: E402

rs.set_root(root)

# The modules whose part has landed (plan §7).
PORTED = ["error", "types", "curves", "macros", "traits/kind", "traits/descriptions", "traits/profile", "traits/ocean",
          "traits", "mood/types", "mood/triggers", "mood/history", "mood/plutchik", "mood/memory", "mood/contagion",
          "mood/damping", "mood/baseline", "mood/prompt", "mood", "archetype", "spirit", "presets",
          "sentiment", "monitor", "ai",
          "relationship", "appraisal", "stress", "regulation", "growth", "rhythm",
          "microexpr", "affective", "proximity", "reasoning", "eq", "display_rules", "energy",
          "circadian", "flow", "salience", "actr", "preference", "active_hours",
          "environment", "belief", "intuition", "aesthetic", "zodiac", "store", "storage",
          "compat", "psychology", "sociology", "physiology", "microbiology",
          "atomic_time", "neuroscience"]
# Rust type -> (Cyrius type, the `bhv_<t>_` prefix of its functions). Each module adds its types when it lands. A
# newtype of one float has no Cyrius type: it is its float (ADR 009 row 37), so its entry names none.
TYPES = {
    "BhavaError": ("BhvErrorCode", "error"),
    "Normalized01": (None, "normalized01"),
    "Balanced11": (None, "balanced11"),
    "ThresholdClassifier": ("BhvThresholdClassifier", "threshold_classifier"),
    "ExponentialDecay": ("BhvExponentialDecay", "exponential_decay"),
    "LogisticCurve": ("BhvLogisticCurve", "logistic_curve"),
    "TraitValue": ("BhvTraitValue", "trait_value"),
    "TraitKind": ("BhvTraitKind", "trait_kind"),
    "TraitGroup": ("BhvTraitGroup", "trait_group"),
    "TraitLevel": ("BhvTraitLevel", "trait_level"),
    "PersonalityProfile": ("BhvPersonalityProfile", "personality_profile"),
    "OceanScores": ("BhvOceanScores", "ocean_scores"),
    "Emotion": ("BhvEmotion", "emotion"),
    "MoodState": ("BhvMoodState", "mood_state"),
    "MoodVector": ("BhvMoodVector", "mood_vector"),
    "ActiveCause": ("BhvActiveCause", "active_cause"),
    "EmotionalState": ("BhvEmotionalState", "emotional_state"),
    "MoodTrigger": ("BhvMoodTrigger", "mood_trigger"),
    "MoodSnapshot": ("BhvMoodSnapshot", "mood_snapshot"),
    "MoodHistory": ("BhvMoodHistory", "mood_history"),
    "CompoundEmotion": ("BhvCompoundEmotion", "compound_emotion"),
    "EmotionalMemory": ("BhvEmotionalMemory", "emotional_memory"),
    "EmotionalMemoryBank": ("BhvEmotionalMemoryBank", "emotional_memory_bank"),
    "ContagionParams": ("BhvContagionParams", "contagion_params"),
    "DampedResponse": ("BhvDampedResponse", "damped_response"),
    "AdaptiveBaseline": ("BhvAdaptiveBaseline", "adaptive_baseline"),
    # A data enum is a kind-plus-fields record (ADR 009 row 6): its MAPPED entry names the record and the kinds' enum.
    "ActionTendency": (None, "action_tendency"),
    "TraitMoodModifier": (None, "trait_mood_modifier"),
    "CosmicArchetype": ("BhvCosmicArchetype", "cosmic_archetype"),
    "IdentityLayer": ("BhvIdentityLayer", "identity_layer"),
    "IdentityContent": ("BhvIdentityContent", "identity_content"),
    "ValidationRules": ("BhvValidationRules", "validation_rules"),
    "ValidationError": (None, "error"),
    "ArchetypeTemplate": ("BhvArchetypeTemplate", "archetype_template"),
    "CrewMember": ("BhvCrewMember", "crew_member"),
    "Passion": ("BhvPassion", "passion"),
    "Inspiration": ("BhvInspiration", "inspiration"),
    "Pain": ("BhvPain", "pain"),
    "Spirit": ("BhvSpirit", "spirit"),
    "PersonalityPreset": ("BhvPersonalityPreset", "personality_preset"),
    "SentimentResult": ("BhvSentimentResult", "sentiment_result"),
    "SentenceResult": ("BhvSentenceResult", "sentence_result"),
    "DocumentResult": ("BhvDocumentResult", "document_result"),
    "SentimentConfig": ("BhvSentimentConfig", "sentiment_config"),
    "IntensityModifier": (None, "intensity_modifier"),
    "Lexicon": (None, "lexicon"),
    "SentimentLexicon": (None, "sentiment_lexicon"),
    "SentimentMonitor": ("BhvSentimentMonitor", "sentiment_monitor"),
    "MonitorSummary": ("BhvMonitorSummary", "monitor_summary"),
    "AiConfig": ("BhvAiConfig", "ai_config"),
    "PersonalityMetadata": ("BhvPersonalityMetadata", "personality_metadata"),
    "InteractionOutcome": ("BhvInteractionOutcome", "interaction_outcome"),
    "RelationshipType": ("BhvRelationshipType", "relationship_type"),
    "Relationship": ("BhvRelationship", "relationship"),
    "RelationshipGraph": ("BhvRelationshipGraph", "relationship_graph"),
    "Appraisal": ("BhvAppraisal", "appraisal"),
    "AppraisedEmotion": ("BhvAppraisedEmotion", "appraised_emotion"),
    "AppraisalResult": ("BhvAppraisalResult", "appraisal_result"),
    "StressState": ("BhvStressState", "stress_state"),
    "StressLevel": ("BhvStressLevel", "stress_level"),
    "RegulationStrategy": (None, "regulation_strategy"),
    "RegulatedMood": ("BhvRegulatedMood", "regulated_mood"),
    "GrowthLedger": ("BhvGrowthLedger", "growth_ledger"),
    "UltradianRhythm": ("BhvUltradianRhythm", "ultradian_rhythm"),
    "SeasonalRhythm": ("BhvSeasonalRhythm", "seasonal_rhythm"),
    "BiorhythmCycle": ("BhvBiorhythmCycle", "biorhythm_cycle"),
    "BiorhythmSet": ("BhvBiorhythmSet", "biorhythm_set"),
    "MicroExpression": ("BhvMicroExpression", "micro_expression"),
    "AffectiveMetrics": ("BhvAffectiveMetrics", "affective_metrics"),
    "Falloff": ("BhvFalloff", "falloff"),
    "ProximityRule": ("BhvProximityRule", "proximity_rule"),
    "ProximityHit": ("BhvProximityHit", "proximity_hit"),
    "ProximitySystem": ("BhvProximitySystem", "proximity_system"),
    "ReasoningStrategy": ("BhvReasoningStrategy", "reasoning_strategy"),
    "EqProfile": ("BhvEqProfile", "eq_profile"),
    "EqBranch": ("BhvEqBranch", "eq_branch"),
    "EqLevel": ("BhvEqLevel", "eq_level"),
    "DisplayRule": (None, "display_rule"),
    "CulturalContext": ("BhvCulturalContext", "cultural_context"),
    "EnergyLevel": ("BhvEnergyLevel", "energy_level"),
    "EnergyState": ("BhvEnergyState", "energy_state"),
    "Chronotype": ("BhvChronotype", "chronotype"),
    "CircadianRhythm": ("BhvCircadianRhythm", "circadian_rhythm"),
    "FlowPhase": ("BhvFlowPhase", "flow_phase"),
    "FlowState": ("BhvFlowState", "flow_state"),
    "FlowConditions": ("BhvFlowConditions", "flow_conditions"),
    "EffectiveThresholds": (None, "effective_thresholds"),
    "SalienceScore": ("BhvSalienceScore", "salience_score"),
    "SalienceLevel": ("BhvSalienceLevel", "salience_level"),
    "ActivationEntry": ("BhvActivationEntry", "activation_entry"),
    "HebbianLink": ("BhvHebbianLink", "hebbian_link"),
    "ActivationStore": ("BhvActivationStore", "activation_store"),
    "PreferenceEntry": ("BhvPreferenceEntry", "preference_entry"),
    "PreferenceBias": ("BhvPreferenceBias", "preference_bias"),
    "PreferenceStore": ("BhvPreferenceStore", "preference_store"),
    "ActiveWindow": ("BhvActiveWindow", "active_window"),
    "ActiveHoursSchedule": ("BhvActiveHoursSchedule", "active_hours_schedule"),
    "WeatherCondition": ("BhvWeatherCondition", "weather_condition"),
    "Environment": ("BhvEnvironment", "environment"),
    "EnvironmentalEffect": ("BhvEnvironmentalEffect", "environmental_effect"),
    "PersonalitySensitivity": (None, "personality_sensitivity"),
    "BeliefKind": ("BhvBeliefKind", "belief_kind"),
    "EmotionCategory": ("BhvEmotionCategory", "emotion_category"),
    "Belief": ("BhvBelief", "belief"),
    "BeliefSystem": ("BhvBeliefSystem", "belief_system"),
    "SelfModel": ("BhvSelfModel", "self_model"),
    "WorldModel": ("BhvWorldModel", "world_model"),
    "InsightEvent": ("BhvInsightEvent", "insight_event"),
    "SignalSource": ("BhvSignalSource", "signal_source"),
    "KnowingLayer": ("BhvKnowingLayer", "knowing_layer"),
    "LayerCharacteristics": ("BhvLayerCharacteristics", "layer_characteristics"),
    "IntuitiveSignal": ("BhvIntuitiveSignal", "intuitive_signal"),
    "IntuitionProfile": ("BhvIntuitionProfile", "intuition_profile"),
    "ActivationSignals": ("BhvActivationSignals", "activation_signals"),
    "SalienceSignals": ("BhvSalienceSignals", "salience_signals"),
    "MicroExpressionSignals": ("BhvMicroExpressionSignals", "micro_expression_signals"),
    "AffectiveSignals": ("BhvAffectiveSignals", "affective_signals"),
    "PerceptionSignals": ("BhvPerceptionSignals", "perception_signals"),
    "AestheticSignals": ("BhvAestheticSignals", "aesthetic_signals"),
    "AestheticDimension": ("BhvAestheticDimension", "aesthetic_dimension"),
    "AestheticExposure": ("BhvAestheticExposure", "aesthetic_exposure"),
    "AestheticProfile": ("BhvAestheticProfile", "aesthetic_profile"),
    "ZodiacSign": ("BhvZodiacSign", "zodiac_sign"),
    "Element": ("BhvElement", "element"),
    "Modality": ("BhvModality", "modality"),
    "Planet": ("BhvPlanet", "planet"),
    "AspectKind": ("BhvAspectKind", "aspect_kind"),
    "Aspect": ("BhvAspect", "aspect"),
    "NatalChart": ("BhvNatalChart", "natal_chart"),
    "ManifestedProfile": ("BhvManifestedProfile", "manifested_profile"),
    # The store on SQLite is the store on patra (ADR 013).
    "BhavaStore": ("BhvStore", "store"),
    "SqliteStore": ("BhvPatraStore", "patra_store"),
    "TraitSeeds": ("BhvTraitSeeds", "trait_seeds"),
}
# Enum -> the member name of a variant (its UpperCamel name in upper snake case after the prefix).
VARIANT = {
    "BhavaError": "BHV_ERR_",
    "TraitKind": "BHV_TRAIT_KIND_",
    "TraitGroup": "BHV_TRAIT_GROUP_",
    "TraitLevel": "BHV_TRAIT_LEVEL_",
    "Emotion": "BHV_EMOTION_",
    "MoodState": "BHV_MOOD_STATE_",
    "CompoundEmotion": "BHV_COMPOUND_EMOTION_",
    "ActionTendency": "BHV_ACTION_TENDENCY_",
    "CosmicArchetype": "BHV_COSMIC_ARCHETYPE_",
    "IdentityLayer": "BHV_IDENTITY_LAYER_",
    "ValidationError": "BHV_ERR_",
    "InteractionOutcome": "BHV_INTERACTION_OUTCOME_",
    "RelationshipType": "BHV_RELATIONSHIP_TYPE_",
    "AppraisedEmotion": "BHV_APPRAISED_EMOTION_",
    "StressLevel": "BHV_STRESS_LEVEL_",
    "RegulationStrategy": "BHV_REGULATION_STRATEGY_",
    "Falloff": "BHV_FALLOFF_",
    "ReasoningStrategy": "BHV_REASONING_STRATEGY_",
    "EqBranch": "BHV_EQ_BRANCH_",
    "EqLevel": "BHV_EQ_LEVEL_",
    "EnergyLevel": "BHV_ENERGY_LEVEL_",
    "Chronotype": "BHV_CHRONOTYPE_",
    "FlowPhase": "BHV_FLOW_PHASE_",
    "SalienceLevel": "BHV_SALIENCE_LEVEL_",
    "WeatherCondition": "BHV_WEATHER_CONDITION_",
    "BeliefKind": "BHV_BELIEF_KIND_",
    "EmotionCategory": "BHV_EMOTION_CATEGORY_",
    "SignalSource": "BHV_SIGNAL_SOURCE_",
    "KnowingLayer": "BHV_KNOWING_LAYER_",
    "AestheticDimension": "BHV_AESTHETIC_DIMENSION_",
    "ZodiacSign": "BHV_ZODIAC_SIGN_",
    "Element": "BHV_ELEMENT_",
    "Modality": "BHV_MODALITY_",
    "Planet": "BHV_PLANET_",
    "AspectKind": "BHV_ASPECT_KIND_",
    "DisplayRule": "BHV_DISPLAY_RULE_",
}
# (module, Rust item) -> the Cyrius names that carry it, where D4's rules give no single name.
MAPPED = {
    # A record holds an error's payloads (D7; ADR 009 row 5): the code, texts, float and integers, with constructors.
    ("error", "BhavaError"): ["struct BhvError", "fn bhv_error_new", "fn bhv_error_text",
                              "fn bhv_error_unknown_trait_level", "fn bhv_error_mood_out_of_range",
                              "fn bhv_error_invalid_decay_rate", "fn bhv_error_name"],
    # `Result<T>` is lib/result.cyr's value-form Result whose Err payload is a BHV_ERR_* code (D7).
    ("error", "Result"): ["enum BhvErrorCode", "const BHV_ERR_COUNT"],
    # evict_min returns the index the caller swap-removes (ADR 009 row 38); clamp_or and clamp_or_f64 (pub(crate))
    # are the math layer's helpers.
    ("types", "evict_min"): ["fn bhv_evict_min_index"],
    ("types", "clamp_or"): ["fn _bhv_clamp_or"],
    ("types", "clamp_or_f64"): ["fn _bhv64_clamp_or"],
    # DecayCurve has one implementor and no caller (ADR 009 row 8): the trait, its method and the impl are
    # ExponentialDecay's function.
    ("curves", "DecayCurve"): ["fn bhv_exponential_decay_decay_factor"],
    ("curves", "decay_factor"): ["fn bhv_exponential_decay_decay_factor"],
    # Each enum is its members numbered in `ALL` order (ADR 009 row 7), so `ALL` is 0 .. COUNT - 1: TraitKind's count
    # is gen.py's constant, TraitGroup's is traits_shared.cyr's.
    ("traits/kind", "ALL"): ["const BHV_TRAITS_KIND_TRAIT_KIND_COUNT", "const BHV_TRAIT_GROUP_COUNT"],
    ("traits/kind", "COUNT"): ["const BHV_TRAITS_KIND_TRAIT_KIND_COUNT"],
    # `trait_array_serde` (traits/profile.rs:7, a private module whose two fns serde's `with` calls) is the profile's
    # JSON codec for its traits: the writer's map and _bhv_jr_trait_map (ADR 011).
    ("traits/profile", "trait_array_serde"): ["fn bhv_personality_profile_to_json", "fn _bhv_jr_trait_map"],
    ("traits/profile", "serialize"): ["fn bhv_personality_profile_to_json"],
    ("traits/profile", "deserialize"): ["fn _bhv_jr_trait_map"],
    # pub(super) helpers of from_markdown, read by traits/mod.rs's tests.
    ("traits/profile", "parse_trait_kind"): ["fn _bhv_parse_trait_kind"],
    ("traits/profile", "parse_trait_level"): ["fn _bhv_parse_trait_level"],
    # traits/mod.rs re-exports its submodules' items; Cyrius has one namespace, so each name is the item's own.
    ("traits", "descriptions::{trait_behavior, trait_level_name}"): ["fn bhv_trait_behavior",
                                                                      "fn bhv_trait_level_name"],
    ("traits", "kind::{TraitGroup, TraitKind, TraitLevel, TraitValue}"): ["enum BhvTraitGroup", "enum BhvTraitKind",
                                                                          "enum BhvTraitLevel", "struct BhvTraitValue"],
    ("traits", "ocean::{OceanScores, personality_entropy, personality_extremity, profile_from_ocean}"): [
        "struct BhvOceanScores", "fn bhv_personality_entropy", "fn bhv_personality_extremity",
        "fn bhv_profile_from_ocean"],
    ("traits", "profile::PersonalityProfile"): ["struct BhvPersonalityProfile"],
    # IdentityLayer's `ALL` is 0 .. COUNT - 1. A ValidationError is the BhvError record, with one accessor for the layer
    # its variants carry.
    ("archetype", "ALL"): ["const BHV_IDENTITY_LAYER_COUNT"],
    ("archetype", "ValidationError"): ["struct BhvError", "enum BhvErrorCode", "fn bhv_validation_error_layer"],
    # Private: the modifiers' table, the config's lowercased extras (kept with the config, not made at each analysis) and
    # the holder of the built-in lists, which are one hash table.
    ("sentiment", "IntensityModifier"): ["const _BHV_INTENSIFIERS", "var _bhv_intensity"],
    ("sentiment", "Lexicon"): ["struct BhvExtraWord", "fn _bhv_config_bits"],
    ("sentiment", "SentimentLexicon"): ["enum BhvLexicon", "fn _bhv_sentiment_list", "fn _bhv_word_find"],
    # A slice is a count and an element by index.
    ("monitor", "results"): ["fn bhv_sentiment_monitor_sentence_count", "fn bhv_sentiment_monitor_result"],
    ("relationship", "all"): ["fn bhv_relationship_graph_len", "fn bhv_relationship_graph_relationship"],
    # A record's address reads and writes it.
    ("relationship", "get_mut"): ["fn bhv_relationship_graph_get"],
    ("regulation", "MAX_STRATEGY_HISTORY"): ["const BHV_REGULATION_MAX_STRATEGY_HISTORY"],
    ("regulation", "RegulationStrategy"): ["struct BhvRegulationStrategy", "enum BhvRegulationStrategyKind"],
    # A free fn whose name says nothing in one namespace takes its record's; ReasoningStrategy's `ALL` is 0 .. COUNT - 1.
    ("proximity", "rule"): ["fn bhv_proximity_rule"],
    ("reasoning", "ALL"): ["const BHV_REASONING_STRATEGY_COUNT"],
    ("eq", "ALL"): ["const BHV_EQ_BRANCH_COUNT"],
    ("circadian", "ALL"): ["const BHV_CHRONOTYPE_COUNT"],
    ("belief", "ALL"): ["const BHV_BELIEF_KIND_COUNT"],
    ("intuition", "ALL"): ["const BHV_SIGNAL_SOURCE_COUNT", "const BHV_KNOWING_LAYER_COUNT"],
    ("aesthetic", "ALL"): ["const BHV_AESTHETIC_DIMENSION_COUNT"],
    ("zodiac", "COUNT"): ["const BHV_ZODIAC_ZODIAC_SIGN_COUNT", "const BHV_ZODIAC_PLANET_COUNT"],
    ("zodiac", "ALL"): ["const BHV_ZODIAC_ZODIAC_SIGN_COUNT", "const BHV_ZODIAC_PLANET_COUNT"],
    # environment.rs's three `impl Default`s, the private PersonalitySensitivity's among them: four zeros for no profile.
    ("environment", "Default"): ["fn bhv_environment_default", "fn bhv_environmental_effect_default",
                                 "fn _bhv_env_sensitivity"],
    # Private: the seven thresholds checked for one use, locals of that use.
    ("flow", "EffectiveThresholds"): ["fn bhv_flow_state_check_conditions"],
    ("display_rules", "DisplayRule"): ["struct BhvDisplayRule", "enum BhvDisplayRuleKind"],
    # The builder's step is add_rule on the context itself.
    ("display_rules", "with_rule"): ["fn bhv_cultural_context_add_rule"],
    # mood/mod.rs re-exports its submodules' items, as traits/mod.rs does: each name is the item's own.
    ("mood", "self::baseline::AdaptiveBaseline"): ["struct BhvAdaptiveBaseline"],
    ("mood", "self::baseline::{derive_mood_baseline, emotion_amplifier, mood_trait_influence}"): [
        "fn bhv_derive_mood_baseline", "fn bhv_emotion_amplifier", "fn bhv_mood_trait_influence"],
    ("mood", "self::contagion::contagion_from_personality"): ["fn bhv_contagion_from_personality"],
    ("mood", "self::contagion::{ContagionParams, compute_contagion, group_mood}"): [
        "struct BhvContagionParams", "fn bhv_compute_contagion", "fn bhv_group_mood"],
    ("mood", "self::damping::DampedResponse"): ["struct BhvDampedResponse"],
    ("mood", "self::history::{MoodHistory, MoodSnapshot}"): ["struct BhvMoodHistory", "struct BhvMoodSnapshot"],
    ("mood", "self::memory::{DEFAULT_MEMORY_CAPACITY, EmotionalMemory, EmotionalMemoryBank}"): [
        "const BHV_MOOD_MEMORY_DEFAULT_MEMORY_CAPACITY", "struct BhvEmotionalMemory", "struct BhvEmotionalMemoryBank"],
    ("mood", "self::plutchik::{CompoundEmotion, detect_compound_emotions}"): [
        "enum BhvCompoundEmotion", "fn bhv_detect_compound_emotions"],
    ("mood", "self::prompt::{ActionTendency, action_tendency, compose_mood_prompt, mood_tone_guide}"): [
        "struct BhvActionTendency", "enum BhvActionTendencyKind", "fn bhv_action_tendency",
        "fn bhv_compose_mood_prompt", "fn bhv_mood_tone_guide"],
    ("mood", "self::triggers::{MoodTrigger, trigger_criticized, trigger_praised, trigger_surprised, "
             "trigger_threatened}"): [
        "struct BhvMoodTrigger", "fn bhv_trigger_criticized", "fn bhv_trigger_praised", "fn bhv_trigger_surprised",
        "fn bhv_trigger_threatened"],
    ("mood", "self::types::{ActiveCause, Emotion, EmotionalState, MAX_ACTIVE_CAUSES, MoodState, MoodVector}"): [
        "struct BhvActiveCause", "enum BhvEmotion", "struct BhvEmotionalState",
        "const BHV_MOOD_TYPES_MAX_ACTIVE_CAUSES", "enum BhvMoodState", "struct BhvMoodVector"],
    # Emotion is its members in `ALL` order (ADR 009 row 7): `ALL` is 0 .. BHV_EMOTION_COUNT - 1.
    ("mood/types", "ALL"): ["const BHV_EMOTION_COUNT"],
    # `impl From<MoodVectorRaw> for MoodVector` is serde's `from`: the reader reads the raw fields and sanitizes them.
    ("mood/types", "From"): ["fn bhv_mood_vector_from_json", "fn _bhv_mood_sanitize_dim"],
    ("mood/types", "MAX_ACTIVE_CAUSES"): ["const BHV_MOOD_TYPES_MAX_ACTIVE_CAUSES"],
    # MoodHistoryRaw's `From`: the reader keeps `capacity.max(1)` and the newest that many (ADR 009 row 39).
    ("mood/history", "From"): ["fn bhv_mood_history_from_json"],
    # `iter()` is the oldest-first index into the ring.
    ("mood/history", "iter"): ["fn bhv_mood_history_get"],
    # EmotionalMemoryBankRaw's `From`: the reader's `capacity.max(1)`, truncation and sanitized intensities.
    ("mood/memory", "From"): ["fn bhv_emotional_memory_bank_from_json", "fn _bhv_memory_sanitize"],
    # The stores' `From`s of their raw forms: their readers' `capacity.max(1)` and truncation.
    ("actr", "From"): ["fn bhv_activation_store_from_json", "fn _bhv_actr_max_links"],
    ("preference", "From"): ["fn bhv_preference_store_from_json"],
    ("belief", "From"): ["fn bhv_belief_system_from_json"],
    ("mood/memory", "DEFAULT_MEMORY_CAPACITY"): ["const BHV_MOOD_MEMORY_DEFAULT_MEMORY_CAPACITY"],
    # A private (valence, arousal) pair, trait_mood_modifier's result: the port's two tables hold every arm's.
    ("mood/baseline", "TraitMoodModifier"): ["var _bhv_trait_mood_v", "var _bhv_trait_mood_a"],
    ("mood/prompt", "ActionTendency"): ["struct BhvActionTendency", "enum BhvActionTendencyKind",
                                        "const BHV_ACTION_TENDENCY_COUNT"],
}
# Cyrius names a later part of the item's milestone delivers, with that part: listed, never passed silently, and STALE
# once defined.
LATER = {
}
# (module, Rust item) -> the ADR 009 row (or decision) that drops it.
NOT_CARRIED = {
    ("error", "Network"): "D7; ADR 009 row 5 (the `ai` feature's reqwest error, never produced)",
    ("macros", "impl_display"): ("plan §4.4, Rust mechanics: a crate-internal macro_rules! that writes an enum's "
                                 "Display; each enum's text ports with that enum (M2 on)"),
    # traits/mod.rs's module tree: Cyrius has one namespace and no modules; [lib] lists each submodule's files.
    **{("traits", m): "plan §4.4, Rust mechanics: the module tree (one Cyrius namespace; [lib] lists the files)"
       for m in ("descriptions", "kind", "ocean", "profile")},
    **{("mood", m): "plan §4.4, Rust mechanics: the module tree (one Cyrius namespace; [lib] lists the files)"
       for m in ("baseline", "contagion", "damping", "history", "memory", "plutchik", "prompt", "triggers", "types")},
    # A private struct, serde's `from` source: bhv_mood_vector_from_json reads its fields (MAPPED's `From` above).
    ("mood/types", "MoodVectorRaw"): "serde mechanics (D6): the raw wire form is the reader's, never a type",
    ("mood/history", "MoodHistoryRaw"): "serde mechanics (D6): the raw wire form is the reader's, never a type",
    ("mood/memory", "EmotionalMemoryBankRaw"): "serde mechanics (D6): the raw wire form is the reader's, never a type",
    ("environment", "apply_environment"): "ADR 009 row 29 (D15): deprecated in 2.1.0; environment_adjusted is ported",
    ("neuroscience", "apply_brain_state"): "ADR 009 row 29 (D15): deprecated in 2.1.0; brain_adjusted is ported",
    ("actr", "ActivationStoreRaw"): "serde mechanics (D6): the raw wire form is the reader's, never a type",
    ("belief", "BeliefSystemRaw"): "serde mechanics (D6): the raw wire form is the reader's, never a type",
    ("storage", "open_in_memory"): "ADR 009 row 23 (ADR 013: a test's store is a scratch file)",
    ("preference", "PreferenceStoreRaw"): "serde mechanics (D6): the raw wire form is the reader's, never a type",
}
DROPPED_DERIVES = {"Debug": "D13", "Clone": "a struct copy", "Copy": "a struct copy", "thiserror::Error": "Display",
                   "Eq": "with PartialEq", "Ord": "with PartialOrd", "Hash": "plan §4.4"}
# (module, type, derive) -> the row that drops that one derive.
NOT_DERIVED = {
    ("archetype", "ArchetypeTemplate", "Deserialize"): "ADR 009 row 12 (D15): readable only from 'static text",
}


def snake(name):
    """UpperCamel to upper snake: `UnknownTraitLevel` -> `UNKNOWN_TRAIT_LEVEL`."""
    return re.sub(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])", "_", name).upper()


def defined():
    """The names src/*.cyr defines (src/f64/ left out), as `fn n`, `struct n`, `enum n`, `const n`, `var n` and, for
    an enum's members, `member n`; a trait's `trait n` and `trait n.<member>`, and an impl's `impl n for t`."""
    names = set()
    for path in sorted((root / "src").glob("*.cyr")):
        text = path.read_text(encoding="utf-8")
        for kind in ("fn", "struct", "enum", "const", "var"):
            names |= {f"{kind} {n}" for n in re.findall(rf"^\s*(?:public\s+)?{kind}\s+(\w+)", text, re.M)}
        for body in re.findall(r"^enum\s+\w+\s*\{(.*?)^\}", text, re.M | re.S):
            names |= {f"member {n}" for n in re.findall(r"^\s*(\w+)\s*=", body, re.M)}
        for name, body in re.findall(r"^trait\s+(\w+)\s*\{(.*?)^\}", text, re.M | re.S):
            names |= {f"trait {name}"} | {f"trait {name}.{n}" for n in re.findall(r"^\s*fn\s+(\w+)\(", body, re.M)}
        names |= {f"impl {a} for {b}" for a, b in re.findall(r"^impl\s+(\w+)\s+for\s+(\w+)\s*\{", text, re.M)}
    return names


def wanted(module, it):
    """[Cyrius names] the item must have, None when it is not carried, or raises KeyError when no rule covers it."""
    key = (module, it["name"])
    if key in NOT_CARRIED or (it["kind"] == "variant" and (module, f"{it['owner']}::{it['name']}") in NOT_CARRIED):
        return None
    kind = it["kind"]
    if key in MAPPED and kind not in ("enum", "struct"):
        return list(MAPPED[key])
    need = list(MAPPED.get(key, []))
    if kind in ("enum", "struct"):
        cy, t = TYPES[it["name"]]
        if cy is not None:
            need.append(f"{kind} {cy}")
        for attr in it.get("attrs", []):
            m = re.match(r"derive\((.*)\)$", attr)
            for d in (x.strip().removeprefix("serde::") for x in m.group(1).split(",")) if m else ():
                if (module, it["name"], d) in NOT_DERIVED:
                    continue
                if d == "PartialEq":
                    need.append(f"fn bhv_{t}_eq")
                elif d == "Serialize":
                    need.append(f"fn bhv_{t}_to_json")
                elif d == "Deserialize":
                    need.append(f"fn bhv_{t}_from_json")
                elif d == "PartialOrd":
                    need.append(f"fn bhv_{t}_cmp")
                elif d == "Default":
                    need.append(f"fn bhv_{t}_default")
                elif d == "thiserror::Error":
                    need.append(f"fn bhv_{t}_display")
                elif d not in DROPPED_DERIVES:
                    raise KeyError(f"derive {d}")
    elif kind == "variant":
        need.append(f"member {VARIANT[it['owner']]}{snake(it['name'])}")
    elif kind == "method":
        need.append(f"fn bhv_{TYPES[it['owner']][1]}_{it['name']}")
    elif kind == "const" and it.get("owner"):
        need.append(f"var BHV_{module.upper()}_{snake(it['owner'])}_{it['name']}")
    elif kind == "fn":
        need.append(f"fn bhv_{it['name']}")
    elif kind == "trait":
        need.append(f"trait {TYPES[it['name']][0]}")
    elif kind == "trait_fn":
        need.append(f"trait {TYPES[it['owner']][0]}.{it['name']}")
    elif kind == "impl":
        t = TYPES[it["owner"]][1]
        trait = it["name"]
        if trait == "Display":
            need.append(f"fn bhv_{t}_display")
        elif trait == "Default":
            need.append(f"fn bhv_{t}_default")
        elif trait == "Deserialize":
            need.append(f"fn bhv_{t}_from_json")
        elif trait == "Serialize":
            need.append(f"fn bhv_{t}_to_json")
        elif trait == "From":
            need.append(f"fn bhv_{t}_from")
        elif trait in TYPES:
            need.append(f"impl {TYPES[trait][0]} for {TYPES[it['owner']][0]}")
        elif key not in MAPPED:
            raise KeyError(f"impl {trait}")
    elif kind == "field":
        return []
    elif key not in MAPPED:
        raise KeyError(kind)
    return need


def main():
    have = defined()
    errors, checked, mapped, dropped, seen, later = [], 0, 0, 0, set(), []
    for module in PORTED:
        for it in rs.public_items(module):
            if it.get("in_fn"):
                continue
            seen.add((module, it["name"]))
            if it["kind"] == "variant":
                seen.add((module, f"{it['owner']}::{it['name']}"))
            try:
                need = wanted(module, it)
            except KeyError as e:
                errors.append(f"UNKNOWN: {module}.rs:{it['line']}: {it['kind']} {it['name']} ({e}): add a rule, a "
                              "TYPES entry or a MAPPED or NOT_CARRIED entry")
                continue
            if need is None:
                dropped += 1
                continue
            checked += 1
            mapped += (module, it["name"]) in MAPPED
            errors += [f"MISSING: {module}.rs:{it['line']}: {it['kind']} {it['name']} -> {n}" for n in need
                       if n not in have and n not in LATER]
            later += [n for n in need if n not in have and n in LATER]
    for key in list(MAPPED) + list(NOT_CARRIED):
        if key[0] in PORTED and key not in seen:
            errors.append(f"STALE: {key[0]}: {key[1]} names no public item of the spec")
    for module, name, d in NOT_DERIVED:
        if module in PORTED and not any(it["name"] == name and re.search(rf"derive\(.*\b{d}\b", a)
                                        for it in rs.public_items(module) for a in it.get("attrs") or ()):
            errors.append(f"STALE: {module}: {name} derives no {d} in the spec")
    errors += [f"STALE: LATER names {n}, which src/ defines now: drop it from LATER" for n in LATER if n in have]
    scheduled = {}
    for module in rs.modules():
        if module not in PORTED and module != "lib":
            scheduled[rs.milestone(module)] = scheduled.get(rs.milestone(module), 0) + 1
    for e in errors:
        print(e)
    sched = ", ".join(f"{ms} {n}" for ms, n in sorted(scheduled.items(), key=lambda x: int(re.sub(r"\D", "", x[0]))))
    print(f"surface parity: {'FAILED' if errors else 'ok'}: {checked} items of {len(PORTED)} ported module(s) carried "
          f"({mapped} mapped, {len(later)} names later: {', '.join(sorted(set(LATER[n] for n in later))) or '-'}), "
          f"{dropped} not carried; modules scheduled: {sched}; the f64 tier from M12")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
