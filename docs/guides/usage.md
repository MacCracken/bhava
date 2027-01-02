# Usage Guide

## Philosophy

Bhava is a **computation library**: it provides the math, models and data structures for personality and emotional
simulation. It performs no network I/O and starts no threads; only the optional store touches a file.

**The consumer controls the lifecycle.** Bhava computes; your program decides when to call it, where to keep the
results, and how to act on the behavioral signals.

### Design Principles

1. **Pure computation**: no side effects outside the values you pass, and no I/O but the store's
2. **Bundles**: the core plus one bundle per optional part, so you carry only what you include
3. **JSON everywhere**: every public type has a writer and a reader, byte-compatible with bhava 2.x
4. **Pluggable storage**: implement `trait BhvStore` for your backend, or use `BhvPatraStore`
5. **Deterministic**: the same inputs give the same bits, on every run and on every target
6. **No abort path**: every failure, a failed allocation included, comes back as a `BHV_ERR_*` code

## Conventions in brief

The [migration guide](migration-3.0.md) explains each of these; the samples below follow them.

- A value lives in memory you own (`var state: BhvEmotionalState;`), a constructor fills it
  (`bhv_emotional_state_new(&state)`), and every call takes its address.
- A function that returns an f32 returns its bits in an `i64`: bind the result with `var x: f32 = …` before you use
  it. In f32 arithmetic, write a literal as `f32_from(0.5)`.
- Text goes in as a pointer and a length, and comes out through a string builder over your buffer, which a writer
  never grows. The samples share this one:

  ```cyrius
  var hdr: i64[3];
  var buf: u8[16384];
  var sb = bhv_sb_on(&hdr, &buf, 16384);
  ```

- A value that owns memory has `bhv_<type>_drop`; call it when you are done.
- A struct inside another is reached through `_bhv_<type>_<field>_at(p)`: the mood inside a state is
  `_bhv_emotional_state_mood_at(&state)`.

## Common Patterns

### Creating an Agent with Personality

```cyrius
# 1. Define personality
var profile: BhvPersonalityProfile;
bhv_personality_profile_new(&profile, "Friday", 6);
bhv_personality_profile_set_trait(&profile, BHV_TRAIT_KIND_FORMALITY, BHV_TRAIT_LEVEL_HIGH);
bhv_personality_profile_set_trait(&profile, BHV_TRAIT_KIND_PRECISION, BHV_TRAIT_LEVEL_HIGH);

# 2. Create emotional state with personality-derived baseline
var baseline: BhvMoodVector;
bhv_derive_mood_baseline(&baseline, &profile);
var state: BhvEmotionalState;
bhv_emotional_state_with_baseline(&state, &baseline);

# 3. Define identity
var identity: BhvIdentityContent;
bhv_identity_content_default(&identity);
var soul = "You are Friday, a capable assistant.";
bhv_identity_content_set(&identity, BHV_IDENTITY_LAYER_SOUL, soul, strlen(soul));

# 4. Define spirit
var spirit: BhvSpirit;
bhv_spirit_new(&spirit);
bhv_spirit_add_passion(&spirit, "efficiency", 10, "Getting things done right", 25, 0.9);
```

### The Emotion Loop

```cyrius
# Stimulus → Appraisal → Emotion → Decay → Classify → Act

# 1. Something happens
var event: BhvAppraisal;
var what = "user praised work";
bhv_appraisal_event(&event, what, strlen(what), 0.7);
bhv_appraisal_with_praise(&event, 0.5);
bhv_appraisal_caused_by(&event, "user", 4);

# 2. Appraise the event, with the agent's affinity toward the user (0.0 for Rust's None)
var appraised: BhvAppraisalResult;
bhv_appraise(&appraised, &event, 0.6);

# 3. Apply to emotional state
bhv_apply_appraisal(&state, &appraised);

# 4. Time passes: decay toward baseline
var now: BhvTime;
bhv_time_now(&now);
bhv_emotional_state_apply_decay(&state, &now);

# 5. Classify current mood: a BHV_MOOD_STATE_* member
var mood_state = bhv_emotional_state_classify(&state);

# 6. Derive action tendency
var tendency: BhvActionTendency;
bhv_action_tendency(&tendency, _bhv_emotional_state_mood_at(&state));

bhv_appraisal_result_drop(&appraised);
bhv_appraisal_drop(&event);
```

#### Simulation clocks

`bhv_emotional_state_stimulate` and `_apply_trigger` read the wall clock and apply any decay owed since the state was
last updated before nudging. Games and simulations that run their own clock should drive every time-dependent call
with it, through the `_at` forms, so the two clocks never mix:

```cyrius
var sim_now: BhvTime;
bhv_time_new(&sim_now, 1700000000, 0);
var praised: BhvMoodTrigger;
bhv_trigger_praised(&praised);
bhv_emotional_state_stimulate_at(&state, BHV_EMOTION_JOY, 0.4, &sim_now);
bhv_emotional_state_apply_trigger_at(&state, &praised, &sim_now);
bhv_emotional_state_apply_decay(&state, &sim_now);
bhv_mood_trigger_drop(&praised);
```

A game that counts in ticks can ask for the mood at a tick without any clock. `bhv_mood_vector_fade` takes how many
half-lives have gone by, and what the rounding of that left out, and gives the exact mood, rounded once (ADR 017). Keep
the mood as of its last change and ask from there each time, and it is the same at any tick rate. Here 90 ticks at 60 Hz
with a half-life of 300 s, which are 90 / 18,000:

```cyrius
var h: f64 = 90.0 / 18000.0;
var rest: f64 = -f64_fma(h, 18000.0, -90.0) / 18000.0;
var calm: BhvMoodVector;
bhv_mood_vector_neutral(&calm);
var then: BhvMoodVector;
bhv_mood_vector_fade(&then, _bhv_emotional_state_mood_at(&state), &calm, h, rest);
```

`bhv_time_new` takes seconds and nanoseconds since 1970, UTC. The `atomic_time` bundle reads tanmatra's simulation
clock for you (`bhv_simulation_seconds`, `bhv_delta_hours`, …).

Likewise, apply environmental and neurochemical effects with the pure `bhv_environment_adjusted` /
`bhv_brain_adjusted` to *base* states each tick. 2.1.0's in-place `apply_environment` and `apply_brain_state`
compounded when called repeatedly, and are not carried.

### Building System Prompts

```cyrius
var spirit_hdr: i64[3];
var spirit_buf: u8[4096];
var spirit_sb = bhv_sb_on(&spirit_hdr, &spirit_buf, 4096);
bhv_spirit_compose_prompt(spirit_sb, &spirit);

bhv_compose_system_prompt(sb, &profile, &identity, &state, load64(spirit_sb), bhv_sb_len(spirit_sb));
# sb holds one text, ready for an inference request's system prompt.
# Pass 0 for the state, or 0 and 0 for the spirit, to leave either out.
```

### Sentiment Feedback Loop

```cyrius
var reply = "I'm happy to help with that!";
var feedback: BhvSentimentResult;
bhv_apply_sentiment_feedback(&feedback, reply, strlen(reply), &state, 0.5);
# state's mood is now updated by the reply's own emotional tone
bhv_sentiment_result_drop(&feedback);
```

### Live Streaming Monitoring

```cyrius
var monitor: BhvSentimentMonitor;
bhv_sentiment_monitor_new(&monitor, 0.3);
var chunks: i64[2];
chunks[0] = "This is going well. ";
chunks[1] = "I love it";
var k = 0;
while (k < 2) {
    bhv_sentiment_monitor_feed_and_apply(&monitor, chunks[k], strlen(chunks[k]), &state);
    k = k + 1;
}
var ft, flushed = bhv_sentiment_monitor_flush(&monitor);    # the text after the last sentence
var summary: BhvMonitorSummary;
bhv_sentiment_monitor_summary(&summary, &monitor);
bhv_sentiment_monitor_drop(&monitor);
```

A chunk may end inside a character or a word: the monitor keeps the bytes and reads them when their sentence ends.

### Multi-Agent Scenarios

```cyrius
# A second agent, and the relationship between the two
var other: BhvPersonalityProfile;
bhv_personality_profile_new(&other, "Scout", 5);
var other_state: BhvEmotionalState;
bhv_emotional_state_new(&other_state);
var graph: BhvRelationshipGraph;
bhv_relationship_graph_new(&graph);
bhv_relationship_graph_record_interaction(&graph, "friday", 6, "scout", 5, 0.4, 0.2);

# Emotional contagion from Friday to Scout
var sender_params: BhvContagionParams;
var receiver_params: BhvContagionParams;
bhv_contagion_from_personality(&sender_params, &profile);
bhv_contagion_from_personality(&receiver_params, &other);
var affinity: f32 = f32_from(0.0);
var rel: *BhvRelationship = bhv_relationship_graph_get(&graph, "friday", 6, "scout", 5);
if (rel != 0) { affinity = rel.affinity; }
var delta: BhvMoodVector;
bhv_compute_contagion(&delta, _bhv_emotional_state_mood_at(&state), &sender_params, &receiver_params, affinity);

# Apply contagion to the receiver
var e = 0;
while (e < BHV_EMOTION_COUNT) {
    var d: f32 = bhv_mood_vector_get(&delta, e);
    bhv_emotional_state_stimulate(&other_state, e, d);
    e = e + 1;
}
```

`BHV_EMOTION_COUNT` is 6, and the members `BHV_EMOTION_JOY` … are 0 to 5: Rust's `Emotion::ALL` in order.

### Persistence

With the `store` bundle and patra (see the migration guide's table):

```cyrius
patra_init();    # once, on the main thread, before any store is opened
var store: BhvPatraStore;
if (bhv_patra_store_open(&store, "agent_data.patra") != BHV_ERR_NONE) { return 1; }
bhv_patra_store_save_profile(&store, "friday", 6, &profile);
bhv_patra_store_save_emotional_state(&store, "friday", 6, &state);

# Later...
var restored: BhvPersonalityProfile;
var found: i64[1];
bhv_patra_store_load_profile(&store, "friday", 6, &restored, &found);
# found[0] is 1 when there was one; an error comes back as the call's code
bhv_patra_store_close(&store);
```

Code written against `dyn BhvStore` works with any backend; `docs/examples/store.cyr` is a whole program. A 2.x
SQLite file is migrated once, through `scripts/migrate_sqlite_v2.py` and `bhv_patra_store_import` (migration guide).

### OCEAN Interop

```cyrius
# From Big Five scores
var ocean: BhvOceanScores;
ocean.openness = 0.7;
ocean.conscientiousness = 0.8;
ocean.extraversion = 0.3;
ocean.agreeableness = 0.6;
ocean.neuroticism = -0.4;
var agent: BhvPersonalityProfile;
bhv_profile_from_ocean(&agent, "Agent", 5, &ocean);

# To Big Five scores
var scores: BhvOceanScores;
bhv_personality_profile_to_ocean(&scores, &agent);
```

### Energy / Circadian / Flow Loop

```cyrius
var energy: BhvEnergyState;
bhv_energy_state_new(&energy);
var circadian: BhvCircadianRhythm;
bhv_circadian_rhythm_with_chronotype(&circadian, BHV_CHRONOTYPE_NIGHT_OWL);
var flow: BhvFlowState;
bhv_flow_state_new(&flow);

# Game loop tick
bhv_time_now(&now);
var mood: *BhvMoodVector = _bhv_emotional_state_mood_at(&state);
var alertness: f32 = bhv_circadian_rhythm_alertness(&circadian, &now);
var exertion: f32 = bhv_exertion_from_mood(mood);
var drain: f32 = bhv_flow_state_energy_drain_modifier(&flow);
bhv_energy_state_tick(&energy, exertion * drain);
var recovery: f32 = bhv_circadian_rhythm_energy_recovery_modifier(&circadian, &now);
bhv_energy_state_apply_recovery_modifier(&energy, recovery);
bhv_flow_state_tick(&flow, mood, energy.energy, alertness);

# Use flow bonus for performance
var performance: f32 = bhv_energy_state_performance(&energy);
var bonus: f32 = bhv_flow_state_performance_bonus(&flow);
var perf: f32 = performance * bonus;
```

### Emotional Intelligence

```cyrius
var eq: BhvEqProfile;
bhv_eq_from_personality(&eq, &profile);
bhv_compose_eq_prompt(sb, &eq);

# Use EQ bonuses in other systems
var stress: BhvStressState;
bhv_stress_state_new(&stress);
var by_stress: f32 = bhv_stress_state_regulation_effectiveness(&stress);
var by_energy: f32 = bhv_energy_state_regulation_effectiveness(&energy);
var by_eq: f32 = bhv_eq_profile_management_bonus(&eq);
var regulation_eff: f32 = by_stress * by_energy * by_eq;
```

### Cultural Display Rules

```cyrius
var regulated: BhvRegulatedMood;
bhv_regulated_mood_from_state(&regulated, &state);
var context: BhvCulturalContext;
bhv_professional_context(&context);
bhv_apply_display_rules(&regulated, &context);
# _bhv_regulated_mood_expressed_at(&regulated) is now culturally filtered;
# _bhv_regulated_mood_felt_at(&regulated) is unchanged
bhv_cultural_context_drop(&context);
bhv_regulated_mood_drop(&regulated);
```

### Preference Learning

```cyrius
var bias: BhvPreferenceBias;
bhv_bias_from_personality(&bias, &profile);
var prefs: BhvPreferenceStore;
bhv_preference_store_with_bias(&prefs, 100, &bias);

# Record interaction outcomes
bhv_time_now(&now);
bhv_preference_store_record_outcome(&prefs, "agent_alice", 11, 0.8, &now);
bhv_preference_store_record_outcome(&prefs, "agent_bob", 9, -0.3, &now);

# Query preferences: each a *BhvPreferenceEntry (tag, tag_len, valence, …), valid until the store changes
var top: i64[5];
var tt, liked = bhv_preference_store_top_preferences(&prefs, 5, &top);
var avoid: i64[3];
var bt, disliked = bhv_preference_store_bottom_preferences(&prefs, 3, &avoid);
bhv_preference_store_drop(&prefs);
```

### JSON

Every public type writes and reads 2.x's JSON:

```cyrius
bhv_sb_on(&hdr, &buf, 16384);    # start the builder again
bhv_emotional_state_to_json(sb, &state);
var copy: BhvEmotionalState;
var jt, jv = bhv_emotional_state_from_json(load64(sb), bhv_sb_len(sb), &copy);
if (is_ok(jt) == 0) {
    # jv is BHV_ERR_DESERIALIZE or BHV_ERR_OUT_OF_MEMORY, and copy is untouched
    return 1;
}
bhv_emotional_state_drop(&copy);
```
