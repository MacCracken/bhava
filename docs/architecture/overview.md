# Architecture

bhava 3 is a flat Cyrius library: source files in `src/`, folded by `cyrius distlib` into the bundles in `dist/` that
consumers include. It is the port of the Rust crate 2.1.0, which stays in `rust-old/` as the functional spec until the
port is done; this page describes the Cyrius library.

## Module Map

```
dist/bhava.cyr — the core bundle ([lib])
├── foundation (shared by both tiers, precision-free or hand-written in pairs)
│   ├── constants      — generated float constants (bit patterns) and their f64 twins
│   ├── crf32          — correctly rounded transcendentals at binary64 and binary32, over ganita's
│   ├── mathx          — Rust's float semantics: min, max, clamp, clamp_or, casts, rem_euclid, narrow and widen
│   ├── text           — lowercasing and character classes over lib/unicode, UTF-8, string builders
│   ├── time           — BhvTime {secs, nanos}, chrono 0.4.45's RFC 3339 text
│   ├── error          — BHV_ERR_* codes, BhvError and its Display text
│   ├── logging        — sakshi spans and events under -D BHV_TRACING
│   ├── owned          — freelist-owned arrays, name arenas, the stable sort
│   └── json           — the JSON layer over bayan: whole-document checks, number reading
├── types         — Normalized01, Balanced11, ThresholdClassifier, evict_min
├── curves        — ExponentialDecay, LogisticCurve
├── traits        — PersonalityProfile, TraitKind (15), TraitLevel (5), 4 groups, cosine similarity, OCEAN, Markdown
├── zodiac        — ZodiacSign (12), Element, Modality, Planet (14), NatalChart, aspects, manifestation
├── mood          — MoodVector (6D), EmotionalState, decay, triggers, history, baselines, contagion, damping, memory
├── archetype     — IdentityLayer (5), IdentityContent, templates, validation, crew composition
├── sentiment     — SentimentResult, negation, intensity modifiers, sentence-level analysis
├── presets       — AGNOS and T.Ron personality templates
├── spirit        — Spirit (passions, inspirations, pains) with prompt composition
├── relationship  — RelationshipGraph, affinity, trust, interaction tracking, decay
├── appraisal     — OCC appraisal model, goal-aware emotion generation
├── stress        — allostatic load / burnout (McEwen), regulation effectiveness gating
├── regulation    — suppress / reappraise / distract, felt vs expressed mood
├── growth        — experience-driven personality evolution via trait pressure
├── monitor       — SentimentMonitor for streaming text with mood feedback
├── rhythm        — ultradian (BRAC), seasonal (SAD), biorhythm
├── energy        — Banister fitness-fatigue, depletable resource, performance sigmoid
├── circadian     — dual-cosine 24 h alertness, chronotype, post-lunch dip
├── flow          — Csikszentmihalyi flow state machine with hysteresis
├── eq            — Mayer-Salovey EQ (perception, facilitation, understanding, management)
├── display_rules — Matsumoto cultural display rules (amplify, mask, neutralize, qualify)
├── microexpr     — Ekman micro-expression detection during suppression
├── affective     — complexity, granularity, inertia, variability
├── salience      — Damasio somatic marker urgency / importance
├── actr          — ACT-R activation with Hebbian associative links
├── proximity     — location-based mood triggers with falloff
├── reasoning     — personality-driven reasoning strategy selection
├── preference    — adaptive preference learning via EMA with personality bias
├── active_hours  — time-of-day activation scheduling with time zones
├── environment   — temperature, light, noise, weather
├── belief        — memories crystallize into beliefs, beliefs form a self-concept
├── intuition     — gut feelings from converging subsystems
├── aesthetic     — repeated exposure crystallizes into beliefs and trait pressure
├── ai            — system prompt composition, sentiment feedback, agent metadata
├── store         — trait BhvStore: the 14 members any backend implements
└── layout        — generated field-address helpers (_bhv_<type>_<field>_at)

dist/bhava-<feature>.cyr — one bundle per optional part, after the core and its sibling's bundle
├── store         — BhvPatraStore on patra 1.17.3, and the 2.x export import
├── instinct      — compat: jantu creature behavior (15 functions)
├── psychology    — bodh: affect, memory, cognition, psychometrics (14)
├── sociology     — sangha: contagion, networks, influence, coalitions (12)
├── physiology    — sharira: fatigue, pain, balance, exertion, gait, morphology, heart rate (11)
├── microbiology  — jivanu: sickness behavior, immune drain, pharmacology (10)
├── atomic_time   — tanmatra: simulation clock and time context
└── neuroscience  — mastishk: brain chemistry → mood, stress, energy, flow, growth, regulation, salience

dist/bhava-full.cyr — everything above, in order
```

## Source layout

Each module is up to three files, and the split is what keeps two precisions maintainable (ADR 012):

| File | Holds | Written by |
|---|---|---|
| `src/<module>.cyr` | the f32 tier: `bhv_*` functions and `Bhv*` structs | hand |
| `src/<module>_shared.cyr` | what has no precision: enums, their codecs, integer constants | hand |
| `src/<module>_data.cyr` | static tables: descriptions, lexicons, templates, zodiac text | `scripts/oracle/gen.py` |
| `src/f64/<module>.cyr` | the f64 tier, `bhv64_*` (3.1.0) | `scripts/gen_f64.py`, from the f32 file |

No `src/` file includes another: the bundle sections of `cyrius.cyml` list them in dependency order. Everything
generated is regenerated, never edited: constants, data tables, the field-address helpers, the f64 tier.

## Bundles

| Section | Bundle | Needs |
|---|---|---|
| `[lib]` | `dist/bhava.cyr` | the stdlib leaves in `dist/bhava.deps` |
| `[lib.store]` | `dist/bhava-store.cyr` | patra 1.17.3 |
| `[lib.instinct]` … `[lib.neuroscience]` | `dist/bhava-<feature>.cyr` | the sibling of that feature |
| `[lib.full]` | `dist/bhava-full.cyr` | all of them |

Each optional dependency is declared under its 2.1.0 feature name (`psychology = ["bodh"]`), and `tracing` is
`-D BHV_TRACING`, compiled out by default.

## Design Principles

- **Accuracy is the reference** (ADR 008): every result is checked against its formula evaluated with every
  operation correctly rounded, at the precision it runs in. Transcendentals are correctly rounded, so every target
  gives the same bits.
- **Transcribed, not rewritten**: stateful and order-sensitive code keeps 2.1.0's operation order, caps and
  tolerances: decay, the damping sub-steps and their 1,024 cap, the 64-cause cap, eviction, float sums' order and
  their −0.0 seed, every stable sort's comparator.
- **Rust's NaN semantics**: `min`, `max` and `clamp` follow Rust's, with one answer fixed where Rust leaves the sign
  of a zero open (ADR 007, ADR 009 rows 32, 33).
- **Deterministic output**: traits in `TraitKind` order through a fixed array; no hashmap is ever iterated; every
  sort is stable.
- **No abort path**: library code never exits the process; a failed allocation is `BHV_ERR_OUT_OF_MEMORY`.
- **No allocation in the hot paths**: stimulate, decay, classify, blend and the damping steps allocate nothing;
  text writers fill the caller's buffer and never grow it.
- **Byte-compatible text**: every prompt, Display text, Markdown profile and JSON document is 2.1.0's, byte for byte.
- **Append-only enums**: members are integers that are never renumbered, and every switch keeps an `_ =>` arm.
- **No network I/O**: bhava opens no connections; only `BhvPatraStore` touches a file.

## Data Flow

### Personality → Prompt

```
kind × level → bhv_trait_behavior() → behavioral instruction text
bhv_personality_profile_compose_prompt(sb, &p) → every trait in order → "## Personality\n- instruction\n..."
```

### Emotion Lifecycle

```
bhv_emotional_state_new(&s) → neutral baseline
  → bhv_emotional_state_stimulate(&s, emotion, intensity) → nudge the mood vector (clamped)
  → bhv_emotional_state_apply_decay(&s, &now)            → exponential decay toward the baseline
  → bhv_emotional_state_deviation(&s)                    → distance from the baseline
```

### Identity Composition

```
bhv_compose_preamble(sb) → the "In Our Image" text and the five layers' descriptions
bhv_compose_identity_prompt(sb, &content) → preamble + each populated layer (### Soul, ### Spirit, ...)
```

### Sentiment Analysis

```
text (bytes, read as String::from_utf8_lossy reads them) → lowercase (Unicode's full mapping) → words
  → negation (not, never, hardly...) → flip the next word
  → intensity modifier (very, extremely, slightly...) → scale the next word
  → match against 5 lexicons (positive, negative, trust, curiosity, frustration)
  → valence (pos_score - neg_score) / word_count, clamped [-1.0, 1.0]
  → BhvSentimentResult { valence, confidence, emotions, matched keywords }
```

### Trait-to-Mood Baseline

```
BhvPersonalityProfile (15 traits)
  → per-trait valence / arousal modifiers (a generated table)
  → average across all traits
  → compound effects (7 emergent combinations: playful, nurturing, mentoring, ...)
  → BhvMoodVector { joy: valence, arousal: arousal }
```

### AI Integration

```
bhv_compose_system_prompt(sb, &profile, &identity, &state, spirit, n)
  → bhv_compose_identity_prompt()                 — archetype preamble + layer content
  → bhv_personality_profile_compose_prompt()      — trait behavioral instructions
  → bhv_compose_mood_prompt()                     — current mood state + tone guide
  → the spirit text                               — passions, inspirations, pains
  → one text for an inference request's system prompt

reply → bhv_apply_sentiment_feedback(&result, text, n, &state, scale)
  → bhv_analyze()                                 — valence + emotions
  → stimulate the emotional state                 — scaled feedback into the mood vector
```

### Live Sentiment Monitoring

```
bhv_sentiment_monitor_new(&m, scale)
  → bhv_sentiment_monitor_feed(&m, chunk, n)               — keep bytes, analyze at sentence ends
  → bhv_sentiment_monitor_feed_and_apply(&m, chunk, n, &s) — feed, then apply the results to the state
  → bhv_sentiment_monitor_flush(&m)                        — analyze what is left
  → bhv_sentiment_monitor_summary(&out, &m)                — positive / negative / neutral counts, mean valence
```

### Zodiac Manifestation

```
bhv_natal_chart_new(&chart), then bhv_natal_chart_sun / _moon / _rising / ... (&chart, sign)
bhv_natal_chart_manifest(&out, &chart) → BhvManifestedProfile, one placement shaping each module:
  sun → personality profile          moon → mood baseline           rising → cultural display context
  mercury → reasoning strategy       venus → spirit                 mars → energy
  jupiter → growth                   saturn → stress                neptune → EQ
  uranus → flow                      north node → preference bias   south node → ACT-R parameters
  → bhv_detect_aspects(&chart, out, cap) → aspects between placements
  → bhv_apply_aspects()  → energy, stress, mood, growth and flow adjusted by each aspect pair
```

### Persistence

```
trait BhvStore (core bundle), every member a BHV_ERR_* code, results through out-pointers
  ├── save_profile / load_profile / delete_profile / list_profile_ids
  ├── save_emotional_state / load_emotional_state
  ├── save_mood_history / load_mood_history
  ├── append_snapshot / load_snapshots
  ├── save_relationships / load_relationships
  └── save_spirit / load_spirit

BhvPatraStore implements BhvStore (bundle `store`), and imports a 2.x SQLite export
Custom backends: implement BhvStore, and call any of them through `dyn BhvStore`
```

A load answers found, not found or an error, separately. Documents are stored as their JSON text, so a 2.x
document and a 3.0 one are the same bytes.

### Bridges

Each bridge converts between bhava's types and its sibling's, and calls the sibling for the math.

```
Psychology (bodh):
  mood → bhv_affect_from_mood() → bodh affect (2D circumplex) → bhv_classify_mood() → basic emotion (Ekman)
  appraisal → bhv_appraisal_to_scherer() → Scherer dimensions → bhv_affect_from_appraisal()
  regulation strategy → bhv_regulation_effectiveness() (Gross coefficient)
  presentation ages → bhv_base_level_activation() (ACT-R B_i) → bhv_retrieval_probability()
  arousal + optimum → bhv_yerkes_dodson_performance() (inverted U)
  mood + memory valence → bhv_mood_congruent_bias()
  consensus / distinctiveness / consistency → bhv_attribution_type()
  item matrix → bhv_trait_reliability() (Cronbach's alpha)

Sociology (sangha):
  valences + network → bhv_hatfield_mood_delta() (Hatfield mimicry), bhv_emotional_convergence()
  moods + network → bhv_mood_propagation() → diffused moods
  network → bhv_contagion_threshold() (critical β), bhv_clustering_coefficient()
  connection count → bhv_dunbar_layer() (intimacy circle 0–4)
  conviction + pressure + size → bhv_conformity_pressure() (Asch), bhv_social_proof_weight()
  group size + effort → bhv_social_loafing() (Ringelmann); cohesion → bhv_groupthink_risk() (Janis)
  estimates + BHV_AGGREGATION_* → bhv_wisdom_of_crowds(); coalition values → bhv_shapley_values()

Physiology (sharira):
  fatigue → bhv_mood_from_fatigue(), bhv_energy_drain_from_fatigue()
  joint violation → bhv_stress_from_violation(), bhv_pain_intensity()
  stability margin → bhv_anxiety_from_balance(); activation → bhv_exertion_from_activation()
  mass → bhv_metabolic_load() (Kleiber), bhv_confidence_from_morphology()
  gait → bhv_arousal_from_gait(), bhv_gait_emotional_valence(); resting HR → bhv_arousal_from_heart_rate()

Microbiology (jivanu):
  infected fraction → bhv_sickness_mood(), bhv_immune_energy_drain(); exposed + infected → bhv_sickness_severity()
  recovered fraction → bhv_recovery_mood_boost(); β + γ → bhv_contagion_avoidance(); coverage → bhv_herd_safety()
  growth rate → bhv_metabolic_efficiency(); temperature → bhv_temperature_stress()
  concentration + EC50 → bhv_drug_cognitive_effect(), bhv_drug_sedation()

Instinct (jantu), atomic time (tanmatra), neuroscience (mastishk): the same shape: creature state → mood, stress,
trust and trait seeds; simulation clock → elapsed time, rates and the hour of day; brain chemistry → mood, stress,
energy, flow, growth, regulation and salience, with bhv_brain_adjusted() applying them to base states.
```

## The reference and the gate

The correctness record lives beside the library, never inside it:

- `scripts/oracle/gen.py` models every module in Python, written from the Rust text before the Cyrius module, and
  evaluates each golden row with MPFR. Its rows (`tests/golden/`, regenerated, their digests committed) are what the
  parity harness holds the Cyrius build to, each within the tolerance class the port plan (§6) assigns.
- The facts the tools read from `rust-old/` are recorded in `scripts/oracle/spec_facts.txt`, so the tooling runs
  without the spec.
- `bash scripts/gates.sh` builds, tests, benchmarks, fuzzes and checks every row on x86_64 Linux, x86_64 Windows and
  aarch64 Linux, and requires each target's results to equal the others'.

## Dependencies

| Library | Version | Purpose |
|---|---|---|
| Cyrius stdlib | 6.7.24 | ganita (correctly rounded math), bayan (JSON), unicode, float_text (float text), sort, sakshi + log (tracing), freelist and atomic (owned data), chrono (the clock), result, string, fmt, io |
| patra | 1.17.3 | the store (bundle `store`) |
| jantu | 2.2.0 | creature behavior (bundle `instinct`; its f64 tier for `instinct64`) |
| bodh | 2.1.0 | psychology math (bundle `psychology`) |
| sangha | 2.0.3 | sociology math (bundle `sociology`) |
| sharira | 2.2.0 | body and biomechanics (bundle `physiology`; its f64 tier for `physiology64`) |
| jivanu | 2.1.0 | microbiology (bundle `microbiology`) |
| tanmatra | 2.2.0 | atomic time and simulation clocks (bundle `atomic_time`) |
| mastishk | 2.1.0 | neurotransmitter dynamics (bundle `neuroscience`) |

The tooling needs Python's standard library and MPFR (through ctypes); no Rust runs anywhere.

## Consumers

- **SecureYeoman** — agent personalities (T.Ron, Friday, etc.); on 2.x until its own port
- **joshua** — NPC emotional states and personality-driven behavior
- **agnosai** — crew members' personalities: their score for a task, their prompt and their model temperature
- **hoosh** — response sentiment analysis
