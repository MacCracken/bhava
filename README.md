# Bhava

> **Bhava** (Sanskrit: भाव — emotion, feeling, state of being) — emotion and personality engine for AGNOS

[![CI](https://github.com/MacCracken/bhava/actions/workflows/ci.yml/badge.svg)](https://github.com/MacCracken/bhava/actions/workflows/ci.yml)
[![License: GPL-3.0](https://img.shields.io/badge/license-GPL--3.0-blue.svg)](LICENSE)

Shared personality and emotional state system for AI agents, game NPCs, and any entity that needs expressive
behavior. Extracted from SecureYeoman's soul/brain architecture.

**15-trait personalities, PAD mood vectors, cosine similarity, sentiment analysis, identity archetypes, relationship
graphs, energy/circadian/flow systems, EQ, cultural display rules, ACT-R activation, preference learning, belief
system, intuition engine, aesthetic attribution, zodiac manifestation, and bridges to seven sibling libraries** — in
Cyrius, with no abort path, no allocation in the hot paths, and every result checked against the accurate value of
its formula.

> **bhava 3 is the Cyrius port of the Rust crate 2.1.0.** It computes what 2.1.0 computes and reads and writes the
> same JSON. Rust programs can stay on 2.1.0, the final Rust release (crates.io, `bhava = "2"`). To move from 2.x,
> read the [migration guide](docs/guides/migration-3.0.md). bhava 3 has two precision tiers from one source: the f32
> tier (3.0.0), with 2.1.0's types, and the f64 tier (3.1.0), the same formulas at binary64. The
> [precision guide](docs/guides/precision.md) says which to take and what changes between them.

## Installation

In your `cyrius.cyml`:

```toml
[deps.bhava]
git = "https://github.com/MacCracken/bhava.git"
tag = "3.2.1"
modules = ["dist/bhava.cyr"]
```

For the f64 tier, take `dist/bhava-f64.cyr` instead (names `bhv64_*`, `Bhv64*`); a program that needs both takes
`dist/bhava-dual.cyr`. Never take two of these together.

The toolchain is Cyrius 6.7.24. The core bundle needs nothing outside the stdlib, and dead-code elimination drops
whatever you never call.

## Bundles

The core bundle is 2.1.0 with `traits`, `mood`, `archetype`, `sentiment`, `presets` and `ai` on. Each optional part
is a bundle of its own, listed after the core and after the sibling library it bridges to:

| Bundle | 2.1.0 feature | Adds | Needs |
|--------|---------------|------|-------|
| `dist/bhava.cyr` | the defaults, `presets`, `ai` | everything below this table's other rows | — |
| `dist/bhava-store.cyr` | `sqlite` | `BhvPatraStore`, the agent store, and the 2.x `.db` import | patra 1.17.3 |
| `dist/bhava-instinct.cyr` | `instinct` | creature behavior bridge (15 functions) | jantu 2.2.0 |
| `dist/bhava-psychology.cyr` | `psychology` | psychology math bridge (14 functions) | bodh 2.1.0 |
| `dist/bhava-sociology.cyr` | `sociology` | sociology math bridge (12 functions) | sangha 2.0.3 |
| `dist/bhava-physiology.cyr` | `physiology` | body and biomechanics bridge (11 functions) | sharira 2.2.0 |
| `dist/bhava-microbiology.cyr` | `microbiology` | microbial and immune bridge (10 functions) | jivanu 2.1.0 |
| `dist/bhava-atomic_time.cyr` | `atomic_time` | simulation clock and time context bridge | tanmatra 2.2.0 |
| `dist/bhava-neuroscience.cyr` | `neuroscience` | brain chemistry → mood, stress, energy | mastishk 2.1.0 |
| `dist/bhava-full.cyr` | `full` | all of it, in order | all of the above |

Each bundle has an f64 twin, the same list with every module's f64 twin: `dist/bhava-f64.cyr` (the core),
`dist/bhava-<feature>64.cyr` for the bridges, `dist/bhava-store64.cyr` and `dist/bhava-full64.cyr`, with
`dist/bhava-dual.cyr` holding both tiers' cores. The f64 bridges to jantu and sharira take those siblings' f64 bundles,
under the features `instinct64` and `physiology64`; the other five siblings compute in binary64 alone, and their f64
bridges take the same feature as the f32 ones.

`tracing` is `-D BHV_TRACING` at build time: zero cost when off, level-gated by `BHAVA_LOG` when on.

## Quick Start

```cyrius
include "dist/bhava.cyr"

var hdr[3];
var buf: u8[8192];

fn main(): i64 {
    alloc_init();
    var sb = bhv_sb_on(&hdr, &buf, 8192);

    # Create a personality and its prompt
    var p: BhvPersonalityProfile;
    bhv_personality_profile_new(&p, "Guy", 3);
    bhv_personality_profile_set_trait(&p, BHV_TRAIT_KIND_WARMTH, BHV_TRAIT_LEVEL_HIGHEST);
    bhv_personality_profile_set_trait(&p, BHV_TRAIT_KIND_HUMOR, BHV_TRAIT_LEVEL_HIGH);
    bhv_personality_profile_compose_prompt(sb, &p);

    # Track emotional state
    var state: BhvEmotionalState;
    bhv_emotional_state_new(&state);
    bhv_emotional_state_stimulate(&state, BHV_EMOTION_JOY, 0.8);
    bhv_emotional_state_stimulate(&state, BHV_EMOTION_TRUST, 0.5);

    # Analyze sentiment
    var text = "This is wonderful work!";
    var r: BhvSentimentResult;
    bhv_analyze(&r, text, strlen(text));
    var positive = bhv_sentiment_result_is_positive(&r);

    # Compose an identity prompt
    var identity: BhvIdentityContent;
    bhv_identity_content_default(&identity);
    var soul = "You are an optimistic helper.";
    bhv_identity_content_set(&identity, BHV_IDENTITY_LAYER_SOUL, soul, strlen(soul));
    bhv_compose_identity_prompt(sb, &identity);

    print(load64(sb), bhv_sb_len(sb));
    bhv_identity_content_drop(&identity);
    bhv_sentiment_result_drop(&r);
    bhv_emotional_state_drop(&state);
    bhv_personality_profile_drop(&p);
    return 1 - positive;
}

var rc = main();
sys_exit_group(rc);
```

Functions fill memory you own and take values by address. A function that returns an f32 returns its bits in an
`i64`, which you bind with `var x: f32 = …`. Text goes in as a pointer and a length, and comes out through a string
builder over your buffer. The [usage guide](docs/guides/usage.md) covers the patterns, and
[`docs/examples/`](docs/examples/) holds whole programs: 2.1.0's NPC example, whose output the gate checks byte for
byte, and an agent kept in the store.

## Modules

| Module | Description |
|--------|-------------|
| `traits` | 15 personality dimensions, 4 groups, cosine similarity, blending, mutation, OCEAN, Markdown profiles |
| `mood` | 6D emotional vectors, decay, triggers, history, 12 named states, baselines, contagion, damping, memory, tone guides |
| `archetype` | "In Our Image" hierarchy, validation, 4 templates, crew composition, identity merging |
| `sentiment` | Negation, intensity modifiers, configurable lexicons, sentence-level analysis |
| `spirit` | Passions, inspirations, pains — the animating force |
| `relationship` | Affinity, trust, interaction tracking, decay, allies/rivals |
| `presets` | AGNOS and T.Ron ecosystem personality templates |
| `monitor` | Live streaming sentiment with mood feedback |
| `ai` | System prompt composition, sentiment feedback loop, agent metadata |
| `zodiac` | Natal charts: twelve signs and fourteen placements manifested across the other modules, with aspects |
| `store` | `trait BhvStore` for pluggable persistence backends |
| `patra_store` | `BhvPatraStore` on patra, and the import of a 2.x `.db` export (bundle `store`) |
| `appraisal` | OCC appraisal model — goal-aware emotion generation |
| `stress` | Allostatic load / burnout modeling (McEwen) |
| `regulation` | Emotion regulation: suppress, reappraise, distract (Gross) |
| `growth` | Experience-driven personality evolution via trait pressure |
| `rhythm` | Biological rhythms: ultradian, seasonal, biorhythm cycles |
| `energy` | Depletable energy with Banister fitness-fatigue model |
| `circadian` | 24-hour alertness cycle with chronotype (Borbely) |
| `flow` | Flow state detection with hysteresis (Csikszentmihalyi) |
| `eq` | Emotional intelligence — Mayer-Salovey four-branch model |
| `display_rules` | Cultural display rules — Matsumoto framework |
| `microexpr` | Micro-expression detection during suppression (Ekman) |
| `affective` | Affective computing metrics: complexity, granularity, inertia |
| `proximity` | Spatial proximity triggers for location-based mood effects |
| `reasoning` | Personality-driven reasoning strategy selection |
| `active_hours` | Time-of-day personality activation scheduling |
| `environment` | Environmental reactivity: temperature, light, noise, weather |
| `salience` | Somatic marker urgency/importance scoring (Damasio) |
| `actr` | ACT-R frequency x recency memory activation with Hebbian boost |
| `preference` | Adaptive preference learning from interaction outcomes |
| `belief` | Belief system — memories crystallize into beliefs, beliefs form self-concept |
| `intuition` | Subconscious pattern integration — gut feelings from converging subsystems |
| `aesthetic` | Aesthetic attribution — repeated exposure crystallizes into beliefs and trait pressure |
| `types`, `curves` | Normalized and balanced values, threshold classifiers, decay and logistic curves |
| `compat` | Jantu creature behavior bridge (bundle `instinct`) |
| `psychology` | Bodh bridge — affect, memory, cognition, psychometrics |
| `sociology` | Sangha bridge — contagion, networks, influence, coalitions |
| `physiology` | Sharira bridge — fatigue, pain, balance, exertion, gait, morphology, heart rate |
| `microbiology` | Jivanu bridge — sickness behavior, immune drain, contagion avoidance, pharmacology |
| `atomic_time` | Tanmatra bridge — simulation clock and time context |
| `neuroscience` | Mastishk bridge — neurotransmitters to mood, stress, energy, flow, growth, salience |

## Accuracy

Every golden value is the formula of 2.1.0's source, in its operation order, evaluated with every operation and
transcendental correctly rounded (MPFR), never any implementation's printed bits
([ADR 008](docs/adr/008-cyrius-port-rust-spec-accuracy-reference.md)). Two implementations must agree on every row: a
Python model written from the Rust text before each module, and the Cyrius port. The gate holds 338,582 rows for
the f32 tier and 165,427 for the f64 tier, the ported Rust tests and the benchmarks on x86_64 Linux, x86_64 Windows
and aarch64 Linux, with the same bits on each. Transcendentals are correctly rounded, so they give the same bits on
every target. What binary32 costs in long sessions (decay that stops short, stalls, tie flips) is measured on the
library itself, both tiers, by probe P6 ([precision guide](docs/guides/precision.md)).

## Dependency Stack

```
                 CONSUMERS: SecureYeoman / joshua / agnosai / hoosh
                                      │
┌─────────────────────────────────────▼───────────────────────────────────────┐
│ BHAVA core (dist/bhava.cyr): traits, mood, archetype, sentiment, belief, …  │
├─────────────────────────────────────────────────────────────────────────────┤
│ optional bundles (dist/bhava-<feature>.cyr), each over its sibling:         │
│   instinct → jantu       psychology → bodh      sociology → sangha          │
│   physiology → sharira   microbiology → jivanu  atomic_time → tanmatra      │
│   neuroscience → mastishk                       store → patra               │
├─────────────────────────────────────────────────────────────────────────────┤
│ Cyrius stdlib 6.7.24: ganita, bayan (JSON), sakshi + log, freelist, …       │
└─────────────────────────────────────────────────────────────────────────────┘
```

## Consumers

- **SecureYeoman** — agent personalities (T.Ron, Friday, etc.); on 2.x until its own port
- **joshua** — NPC emotional states and personality-driven behavior
- **agnosai** — crew members' personalities: their score for a task, their prompt and their model temperature
- **hoosh** — response sentiment analysis

## Documentation

- [Migration from 2.x](docs/guides/migration-3.0.md) — names, bundles, calling conventions, the `.db` migration
- [Usage Guide](docs/guides/usage.md) — patterns, philosophy, code examples
- [Precision Guide](docs/guides/precision.md) — the f32 and f64 tiers: which to take, what changes between them
- [Architecture Overview](docs/architecture/overview.md) — module map, data flows, design principles
- [Mathematical Reference](docs/architecture/math.md) — all algorithms and formulas
- [Examples](docs/examples/) — whole programs, built by the gate
- [Benchmarks: Rust vs Cyrius](docs/benchmarks-rust-v-cyrius.md) — 2.1.0's record and each Cyrius twin
- [Roadmap](docs/development/roadmap.md) — the port (3.0.0, 3.1.0), then 3.x
- [Port Plan](docs/development/bhava-port-plan.md) — the Rust → Cyrius plan of record
- [Port Parity](docs/development/port-parity.md) — the measured baselines and the toolchain probes
- [Threat Model](docs/development/threat-model.md) — attack surface, mitigations, privilege model
- [Dependency Watch](docs/development/dependency-watch.md) — dependency tracking and upgrade notes
- [ADRs](docs/adr/) — architectural decision records
- [Contributing](CONTRIBUTING.md) — workflow, code style, testing requirements
- [Security Policy](SECURITY.md) — reporting, supported versions

## License

GPL-3.0-only
