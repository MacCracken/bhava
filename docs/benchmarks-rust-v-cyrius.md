# Benchmarks: Rust 2.1.0 against the Cyrius port

The Rust column is bhava 2.1.0's own record: 170 criterion benches, recorded 2026-12-04T19:42:37Z (label
`46e5849-dirty`; the code is identical to the `2.1.0` tag, whose commit changed only version files), copied as text
from `rust-old/bench-history.csv`. No Rust is built or run for this file (ADR 008). Each Cyrius twin lands with its
module (port plan §9) in `tests/<module>.bcyr`, and from 3.1.0 `scripts/gen_f64.py` transforms each into `tests/f64/`,
so the f64 tier is measured by the same code. Speed is measured, never gated; a claim of a speedup carries its numbers
here and in the CHANGELOG.

**The Rust column is indicative.** The host is shared and noisy: unchanged benches drift ±30–50 % between full runs
(the port plan's header table; compare the 2026-12-04 runs in `rust-old/bench-history.csv`). `mood/stimulate`
(1,845 ns) is mostly the `Utc::now()` clock read, so its twin is read against `stimulate_at` (plan §9).

**Method for the twins** (from the first twin, M1a). A figure is the minimum of three runs on one core, read against a
floor (the same loop with no call), and a speedup is an A/B of both forms in one run, alternating. P7's record
(`scripts/p7_cost.py`, `docs/development/port-parity.md` §14.14) applies this method and adds to it: the host checked
quiet before each run, one pinned CPU, each round started at another row, the minimum of the process medians with a
5% spread bar; its table gives the primitives', the call sites' and the substrates' per-call floors each twin is read
against.

Figures are ns per call. "—" is a twin not yet landed.

## P7, the floors (M0 part 3b, bite 3)

P7's record, 2026-12-09 (`scripts/p7_cost.py --record`, run by hand; `docs/development/port-parity.md` §14.14), gives
the per-call floors the twins are read against. Each row loops over 1,024 arguments built first (the clock over none,
the parse over one 355-byte text). A figure is ns a call: the minimum over three processes of each process's median
over 11 rounds. Only two machines give costs: the build host's x86_64 ELF (AMD Ryzen 7 5800H, CPU 10, hpet) and a
Raspberry Pi 4's aarch64 (CPU 3); PE and qemu carry bits only. The record ran twice, and both verdicts were `re-run`,
on the builder rows alone: the first refused P7-06.06 on the pi (6.4%, marked), the second P7-06.06 on the pi again
(5.8%) and P7-06.05 on x86_64 ELF (5.7%). Every other row's spread was within 5% in both, and no figure moved by more
than 1.0% between them. The table is the first record's; whether the 5% bar holds for the builder rows is the
maintainer's decision, open. The twins are read against these rows:
- `apply_decay` against the decay's pow (P7-05.01, .02);
- `stimulate_at` against the same plus its nudge, and `stimulate` against that plus `clock_epoch_ns()` (P7-06.01);
- sentiment `analyze` and `compose_system_prompt` against the text rows (P7-06.03 to .07).

The Rust column is 2.1.0's recorded bench of the whole function the call site sits in (13 benches beside 14 rows). It
is not a twin of the row, and it is indicative only (the note above). §14.14 also gives the forced accurate paths, the
plain narrowings, each row's spread, sharira P9's figures and the ratios.

| P7 row | x86_64 ELF | aarch64 (pi) | Rust 2.1.0, the site's whole function |
|---|---:|---:|---|
| P7-01.01 floor, a binary32 | 2.1 | 45.3 |  |
| P7-01.02 floor, a binary32 pair | 3.3 | 57.4 |  |
| P7-01.03 floor, a binary64 | 2.2 | 45.1 |  |
| P7-01.04 floor, a binary64 pair | 3.1 | 53.8 |  |
| P7-02.01 `_bhv_cr_expf` | 54.9 | 599.6 |  |
| P7-02.02 `_bhv_cr_logf` | 62.4 | 728.3 |  |
| P7-02.03 `_bhv_cr_powf` | 137.1 | 1,440 |  |
| P7-02.04 `_bhv64_cr_exp` | 40.7 | 486.8 |  |
| P7-02.05 `_bhv64_cr_log` | 49.3 | 624.1 |  |
| P7-02.06 `_bhv64_cr_pow` | 130.6 | 1,311 |  |
| P7-02.07 `_bhv64_cr_sin` | 75.4 | 822.1 |  |
| P7-02.08 `_bhv64_cr_cos` | 78.1 | 814.4 |  |
| P7-03.01 `f64_exp` (builtin) | 14.7 | 410.8 |  |
| P7-03.02 `f64_ln` (builtin) | 31.9 | 502.5 |  |
| P7-03.03 `f64_exp2` (builtin) | 13.9 | 556.3 |  |
| P7-03.04 `f64_sin` (stdlib) | 32.9 | 394.7 |  |
| P7-03.05 `f64_cos` (stdlib) | 34.8 | 400.4 |  |
| P7-03.06 `ganita_f64_pow` | 183.3 | 1,471 |  |
| P7-05.01 decay pow(2, −el/h) | 130.7 | 1,311 | 50.8 (`mood/apply_decay`) |
| P7-05.02 decay pow(2, −1) | 130.5 | 1,311 | 50.8 (`mood/apply_decay`) |
| P7-05.03 ultradian sin | 656.2 | 7,743 | 15.4 (`rhythm/ultradian_modulate`) |
| P7-05.04 biorhythm sin | 84.3 | 850.9 | 57.9 (`rhythm/biorhythm_modulate`) |
| P7-05.05 circadian cos | 80.3 | 834.7 | 40.9 (`circadian/alertness`) |
| P7-05.06 seasonal cos | 78.4 | 812.4 | 17.1 (`rhythm/seasonal_modulate`) |
| P7-05.07 recency, ExponentialDecay exp | 40.7 | 487.2 | 9.40 (`curves/exponential_decay`) |
| P7-05.08 logistic and sigmoid exp | 40.7 | 486.9 | 10.6 (`curves/logistic_evaluate`) |
| P7-05.09 microbiology exp | 40.7 | 487.3 | 10.2 (`microbiology/contagion_avoidance`) |
| P7-05.10 energy expf | 55.9 | 622.7 | 2.77 (`energy/performance`) |
| P7-05.11 physiology, proximity expf | 54.3 | 599.6 | 3.61 (`physiology/arousal_from_gait`) |
| P7-05.12 the three logf sites | 62.6 | 728.8 |  |
| P7-05.13 ACT-R ln n, ln age | 49.4 | 624.1 |  |
| P7-05.14 physiology ln hr | 49.4 | 624.0 |  |
| P7-05.15 wind chill powf(0.16) | 137.3 | 1,442 | 6.63 (`environment/wind_chill`) |
| P7-05.16 intuition powf(1/3) | 137.1 | 1,444 |  |
| P7-06.01 `clock_epoch_ns()` | 1,334 | 1,118 | 1,845 (`mood/stimulate`) |
| P7-06.02 bayan's parse, 355 B | 10,000 (28.17/B) | 120,728 (340.08/B) | 628 (`serde/emotional_state_deserialize`) |
| P7-06.03 `unicode_category` | 771.6 | 5,175 |  |
| P7-06.04 `unicode_to_lower` | 420.2 | 2,898 |  |
| P7-06.05 builder append, 64 B | 118.0 (1.84/B) | 1,506 (23.53/B) |  |
| P7-06.06 builder append, 256 B | 405.3 (1.58/B) | 5,664 (22.13/B), spread **6.4%** |  |
| P7-06.07 `strlen`, 64 B | 34.4 (0.54/B) | 501.2 (7.83/B) |  |

## types (3)

| Bench | Rust 2.1.0 | Cyrius f32 | Cyrius f64 |
|---|---:|---:|---:|
| `types/normalized01_new` | 0.54 | 9 | — |
| `types/balanced11_new` | 0.55 | 8 | — |
| `types/normalized01_get` | 0.50 | 3 | — |

*M1a part 3 (2026-12-10), `tests/types.bcyr`: the minimum of three runs, x86_64 ELF, a quiet host, beside the loop's
floor of 2 ns (`noop`). Rust's figures are an inlined call under criterion's `black_box`; each Cyrius call is a real
call, `new` making two more (`_bhv_is_finite`, `_bhv_clamp`). `bench` reports whole nanoseconds.*

## zodiac (6)

| Bench | Rust 2.1.0 | Cyrius f32 | Cyrius f64 |
|---|---:|---:|---:|
| `zodiac/sign_profile` | 22.4 | 215 | — |
| `zodiac/sign_element` | 0.51 | 8 | — |
| `zodiac/sign_modality` | 0.56 | 7 | — |
| `zodiac/detect_aspects` | 1,138 | 1,231 | — |
| `zodiac/manifest_full` | 1,946 | 5,614 | — |
| `zodiac/manifest_sun_only` | 274 | 980 | — |

*M8 (2026-12-11), `tests/zodiac.bcyr`, the minimum of seven runs, x86_64 ELF. `sign_profile` and the two manifestations
give back what they made, as criterion's routines do. Gathering the placed planets first and matching an aspect's two
planets as one number took `detect_aspects` from 1,669 to 1,261 ns (−24%) and `manifest_full` from 7,875 to 5,672 ns
(−28%), interleaved A/B over five rounds.*

## curves (2)

| Bench | Rust 2.1.0 | Cyrius f32 | Cyrius f64 |
|---|---:|---:|---:|
| `curves/exponential_decay` | 9.40 | 46 | — |
| `curves/logistic_evaluate` | 10.6 | 52 | — |

*M1a part 4 (2026-12-10), `tests/curves.bcyr`: the minimum of three runs, x86_64 ELF, a quiet host, loop floor 2 ns.
Each is one correctly rounded `exp` (P7-05.07 and P7-05.08's floor, 40.7 ns, above) plus the call; Rust's is
glibc's `exp`, which is not correctly rounded (ADR 010).*

## traits (3)

| Bench | Rust 2.1.0 | Cyrius f32 | Cyrius f64 |
|---|---:|---:|---:|
| `traits/behavior_lookup` | 2.16 | 6 | — |
| `traits/level_name` | 3.82 | 6 | — |
| `traits/level_from_numeric` | 11.2 | 6 | — |

*M2 part 1 (2026-12-10), `tests/traits.bcyr`: the minimum of three runs, x86_64 ELF, loop floor 2 ns. The two lookups
read tables of C strings filled once at start (10 and 13 ns through the generated 75-arm `match`, a compare chain);
`from_numeric`'s Ok path is one addition (10 ns through a second call). The rest of Rust's gap is the call itself,
which criterion's inlined closure does not pay.*

## personality (9)

| Bench | Rust 2.1.0 | Cyrius f32 | Cyrius f64 |
|---|---:|---:|---:|
| `personality/compose_prompt` | 123 | 208 | — |
| `personality/behavioral_instructions` | 58.9 | 46 | — |
| `personality/active_traits` | 23.0 | 36 | — |
| `personality/distance` | 12.4 | 90 | — |
| `personality/compatibility` | 16.8 | 211 | — |
| `personality/blend` | 107 | 530 | — |
| `personality/group_average` | 9.27 | 27 | — |
| `personality/mutate_toward` | 90.5 | 247 | — |
| `personality/group_compatibility` | 9.36 | 86 | — |

*M2 part 2 (2026-12-10), `tests/traits.bcyr`: the minimum of three runs, x86_64 ELF, loop floor 2 ns. A level's
`normalized()` comes from a five-entry table (`distance` 554 ns through `numeric()` and the integer conversion); text
copies are eight bytes at a time (`compose_prompt` 504 ns through the stdlib's byte-loop `memcpy`, 691 before the
length table). `mutate_toward` resets the profile's levels word each call where criterion clones the profile outside
the timing. The rest of the gap is Cyrius's call cost on short bodies, which criterion's inlined closures do not pay.*

## mood (23)

| Bench | Rust 2.1.0 | Cyrius f32 | Cyrius f64 |
|---|---:|---:|---:|
| `mood/stimulate` | 1,845 | 1,773 | — |
| `mood/intensity` | 6.15 | 30 | — |
| `mood/blend` | 7.21 | 33 | — |
| `mood/decay` | 5.62 | 23 | — |
| `mood/dominant_emotion` | 3.53 | 17 | — |
| `mood/nudge` | 1.66 | 16 | — |
| `mood/deviation` | 2.30 | 35 | — |
| `mood/apply_decay` | 50.8 | 334 | — |
| `mood/classify` | 8.53 | 55 | — |
| `mood/apply_trigger` | 1,446 | 1,827 | — |
| `mood/snapshot` | 16.2 | 112 | — |
| `mood/mood_trait_influence` | 3.83 | 10 | — |
| `mood/history_record` | 81.7 | 149 | — |
| `mood/history_deviation_trend` | 50.9 | 276 | — |
| `mood/derive_baseline` | 67.0 | 127 | — |
| `mood/compose_mood_prompt` | 277 | 189 | — |
| `mood/mood_tone_guide` | 1.08 | 3 | — |
| `mood/action_tendency` | 6.58 | 51 | — |
| `mood/contagion` | 11.0 | 145 | — |
| `mood/compound_emotions` | 26.6 | 24 | — |
| `mood/damped_step` | 8.70 | 48 | — |
| `mood/memory_recall` | 58.9 | 411 | — |
| `mood/adaptive_baseline_adapt` | 19.6 | 88 | — |

*M3 part 6 (2026-12-10), `tests/mood.bcyr`, the minimum of three runs, x86_64 ELF: every mood twin is in.
`compose_mood_prompt` writes into a rewound caller builder where 2.1.0's `format!` allocates a String (189 against
277); `derive_baseline` reads two binary32 tables 15 times and the compound effects' 11 levels; `adaptive_baseline_adapt`
copies a new baseline in each call (criterion builds it outside the timing), then two blends.*

*M3 part 5 (2026-12-10), `tests/mood.bcyr`, the minimum of three runs, x86_64 ELF (another project's suites ran on the
host meanwhile): `contagion` is six `set` calls on the clamped strength; `damped_step` restores the response each call
where criterion rebuilds it outside the timing; `memory_recall` finds "tag_25" among 50 memories by length and raw
bytes (2.29 µs through the lossy decoder per tag), then scales the mood; 411 since M6 part 3's whole-word compare, the
minimum of seven interleaved runs.*

*M3 part 4 (2026-12-10), `tests/mood.bcyr`, the minimum of three runs, x86_64 ELF: `snapshot` is `classify` and
`deviation` (55 and 35 ns) and the copies; `history_record` takes a snapshot and records it into 99 of 100, the newest
dropped again each call where criterion rebuilds the history outside the timing; `history_deviation_trend` walks the
ring with a wrapping index (603 ns through `get` and a division per snapshot); `compound_emotions` is under Rust's.*

*M3 part 3 (2026-12-10), `tests/mood.bcyr`, the minimum of three runs, x86_64 ELF, 10^6 calls: `stimulate` and
`apply_trigger` read the wall clock each call, as Rust's do; `apply_decay` (`now` 5 minutes on, the mood and clock
restored each call where criterion's `iter_batched` rebuilds its state outside the timing) is mostly the correctly
rounded binary64 `pow`, about 133 ns by P7's record, which 2.1.0 does with glibc's; `apply_trigger` restores the mood
each call and decays over the microsecond since the last.*

*M3 part 1 (2026-12-10), `tests/mood.bcyr`: the minimum of three runs, x86_64 ELF, 10^6 calls. `decay` restores the
two set dimensions before each call, where criterion's `iter_batched` builds its input outside the timing. `blend`
is one alias-safe loop (45 ns with a temporary); `nudge` reads the dimension directly (19 ns through `get`). The gap
to Rust is Cyrius's call cost on short bodies: `intensity` is three calls deep (`magnitude`, `dot`, `sqrt`), each
dimension read through a typed pointer.*

## sentiment (8)

| Bench | Rust 2.1.0 | Cyrius f32 | Cyrius f64 |
|---|---:|---:|---:|
| `sentiment/positive_short` | 191 | 646 | — |
| `sentiment/negative_medium` | 499 | 1,305 | — |
| `sentiment/neutral_long` | 664 | 1,092 | — |
| `sentiment/mixed_emotions` | 688 | 1,532 | — |
| `sentiment/keyword_dense` | 1,272 | 2,410 | — |
| `sentiment/negation` | 371 | 916 | — |
| `sentiment/intensifiers` | 959 | 1,224 | — |
| `sentiment/sentences_3` | 857 | 2,477 | — |

*M4 part 3 (2026-12-10), `tests/sentiment.bcyr`, the minimum of four runs, x86_64 ELF: each result is given back inside
the timing. `neutral_long` matches nothing and allocates nothing; the others make a block for their emotions and one for
their keywords, `sentences_3` a set for each sentence and the aggregate. A built-in keyword is its table's own text,
where 2.1.0 makes a String.*

## archetype (7)

| Bench | Rust 2.1.0 | Cyrius f32 | Cyrius f64 |
|---|---:|---:|---:|
| `archetype/compose_preamble` | 261 | 191 | — |
| `archetype/compose_identity_2_layers` | 370 | 418 | — |
| `archetype/compose_identity_5_layers` | 428 | 726 | — |
| `archetype/validate` | 44.6 | 102 | — |
| `archetype/template_apply` | 108 | 835 | — |
| `archetype/crew_prompt_3` | 652 | 1,622 | — |
| `archetype/merge` | 289 | 592 | — |

*M4 part 1 (2026-12-10), `tests/archetype.bcyr`, the minimum of three runs, x86_64 ELF: the preamble is one copied
constant; each prompt writes into a rewound caller builder where 2.1.0 allocates a String; `template_apply` and `merge`
allocate their five texts and give them back inside the timing, as criterion drops each result there.
`template_apply` was 7.33 µs while each text was decoded twice to copy it.*

## presets (3)

| Bench | Rust 2.1.0 | Cyrius f32 | Cyrius f64 |
|---|---:|---:|---:|
| `presets/get_preset` | 62.5 | 1,051 | — |
| `presets/list_presets` | 0.39 | 12 | — |
| `presets/preset_full_prompt` | 599 | 2,211 | — |

*M4 part 2 (2026-12-10), `tests/presets.bcyr`, the minimum of three runs, x86_64 ELF: `get_preset` makes four owned
texts (474 bytes) and gives them back inside the timing, as criterion drops each result there; `list_presets`
writes the ids into the caller's words where 2.1.0 returns a static slice.*

## appraisal (2)

| Bench | Rust 2.1.0 | Cyrius f32 | Cyrius f64 |
|---|---:|---:|---:|
| `appraisal/positive_event` | 21.6 | 176 | — |
| `appraisal/complex_appraisal` | 22.8 | 215 | — |

*M5 part 1 (2026-12-10), `tests/appraisal.bcyr`, the minimum of seven runs, x86_64 ELF: each result's list of emotions
is made and given back inside the timing, as criterion drops its `Vec` there.*

## ocean (3)

| Bench | Rust 2.1.0 | Cyrius f32 | Cyrius f64 |
|---|---:|---:|---:|
| `ocean/to_ocean` | 6.33 | 65 | — |
| `ocean/from_ocean` | 61.8 | 622 | — |
| `ocean/entropy` | 16.9 | 58 | — |

*M2 part 3 (2026-12-10), `tests/traits.bcyr`: the minimum of three runs, x86_64 ELF. `entropy` reads its 15 possible
`q * q.ln()` terms and `ln 5` from a table filled once by the same operations (367 ns with four or five correctly
rounded logarithms per call, 57 ns each). `from_ocean` is 15 `from_normalized` calls at 23 ns (`round` and `as i8`
through the shims) and a name's block (103 ns allocated and dropped); `to_ocean` reads 14 levels from the normalized
table and makes five clamp calls.*

## spirit (1)

| Bench | Rust 2.1.0 | Cyrius f32 | Cyrius f64 |
|---|---:|---:|---:|
| `spirit/compose_prompt` | 239 | 846 | — |

*M4 part 2 (2026-12-10), `tests/spirit.bcyr`, the minimum of three runs, x86_64 ELF: the prompt goes into a rewound
caller builder. It was 1.44 µs while each `{:.1}` built three big numbers.*

## relationship (2)

| Bench | Rust 2.1.0 | Cyrius f32 | Cyrius f64 |
|---|---:|---:|---:|
| `relationship/record_interaction` | 41.2 | 288 | — |
| `relationship/decay_10` | 313 | 501 | — |

*M5 part 1 (2026-12-10), `tests/relationship.bcyr`, the minimum of seven runs, x86_64 ELF: both time dropping the graph,
as criterion's routines, which own theirs, do. In `decay_10` that is most of it: ten ticks alone took 166 ns, the
minimum of three runs of the same loop without the drop.*

## markdown (2)

| Bench | Rust 2.1.0 | Cyrius f32 | Cyrius f64 |
|---|---:|---:|---:|
| `markdown/to_markdown` | 762 | 472 | — |
| `markdown/from_markdown` | 2,353 | 3,720 | — |

*M2 part 3 (2026-12-10), `tests/traits.bcyr`, 10^5 calls, x86_64 ELF, the minimum of three runs. The writer copies one
of 75 table rows built once per kind (1.59 µs writing each row's five pieces); the reader finds `\n` and `|` eight
bytes at a time and steps back over a line's trailing ASCII whitespace (7.45 µs scanning byte by byte and decoding
each whole line). It allocates three blocks per call: the name, the gathered lines and the description.*

## ai (5)

| Bench | Rust 2.1.0 | Cyrius f32 | Cyrius f64 |
|---|---:|---:|---:|
| `ai/compose_system_prompt` | 579 | 859 | — |
| `ai/compose_system_prompt_minimal` | 403 | 577 | — |
| `ai/apply_sentiment_feedback` | 1,900 | 2,827 | — |
| `ai/build_personality_metadata` | 244 | 949 | — |
| `ai/feedback_from_outcome` | 1,494 | 2,221 | — |

*M4 part 4 (2026-12-10), `tests/ai.bcyr`, the minimum of seven runs, x86_64 ELF: the prompts go into a rewound caller
builder where 2.1.0 allocates a String; the two feedbacks read the wall clock (P7-06.01, 1,334 ns here) once each: 47%
of `apply_sentiment_feedback`, whose text has one emotion, and 60% of `feedback_from_outcome`.*

## monitor (3)

| Bench | Rust 2.1.0 | Cyrius f32 | Cyrius f64 |
|---|---:|---:|---:|
| `monitor/feed_sentence` | 360 | 1,056 | — |
| `monitor/feed_and_apply` | 1,885 | 2,767 | — |
| `monitor/streaming_10_tokens` | 4,092 | 6,746 | — |

*M4 part 4 (2026-12-10), `tests/monitor.bcyr`, the minimum of seven runs, x86_64 ELF: each call's results are given back
inside the timing, where criterion makes its monitor outside it. The wall clock (P7-06.01, 1,334 ns here) is read once
for `feed_and_apply`'s one emotion (48%) and twice in `streaming_10_tokens` (40%).*

## serde (6)

| Bench | Rust 2.1.0 | Cyrius f32 | Cyrius f64 |
|---|---:|---:|---:|
| `serde/personality_serialize` | 481 | 1,106 | — |
| `serde/personality_deserialize` | 1,278 | 14,074 | — |
| `serde/mood_serialize` | 123 | 1,457 | — |
| `serde/mood_deserialize` | 180 | 4,726 | — |
| `serde/emotional_state_serialize` | 585 | 2,869 | — |
| `serde/emotional_state_deserialize` | 628 | 13,530 | — |

*M2 part 2 (2026-12-10), `tests/traits.bcyr`, 10^5 calls, x86_64 ELF. The writer reads the names from tables (5.1 µs
through the NUL-separated lists). Of the reader's 14.1 µs, 11.4 are the JSON layer's open and close of the 380-byte
document (src/json.cyr: the UTF-8 check, the number pre-pass, bayan's tree), which every reader pays; a probe of a
7-byte document's open and close took 616 ns.*

*M11 part 1 (2026-12-11), `tests/mood.bcyr`, 10^5 calls, x86_64 ELF, the minimum of three runs: the last four twins,
so all 170 of 2.1.0's benches are twinned or attributed (2, ADR 009 row 29). The mood's and the state's readers pay the
JSON layer's open and close of the document, as the profile's do; the state's also reads its causes and its RFC 3339
time.*

## rhythm (4)

| Bench | Rust 2.1.0 | Cyrius f32 | Cyrius f64 |
|---|---:|---:|---:|
| `rhythm/ultradian_modulate` | 15.4 | 750 | — |
| `rhythm/seasonal_modulate` | 17.1 | 188 | — |
| `rhythm/biorhythm_modulate` | 57.9 | 474 | — |
| `rhythm/apply_all_rhythms` | 111 | 1,830 | — |

*M5 part 3 (2026-12-10), `tests/rhythm.bcyr`, the minimum of seven runs, x86_64 ELF, at a fixed time: one, one, three
and five correctly rounded sines and cosines (ADR 010) where 2.1.0 calls glibc's. P7's floors put them at 87%, 42%, 53%
and 54% of the four: the ultradian sine's argument is a Unix time's phase, whose reduction takes 656 ns (P7-05.03).*

## energy (3)

| Bench | Rust 2.1.0 | Cyrius f32 | Cyrius f64 |
|---|---:|---:|---:|
| `energy/tick_exertion` | 11.2 | 181 | — |
| `energy/performance` | 2.77 | 23 | — |
| `energy/exertion_from_mood` | 4.16 | 51 | — |

*M6 part 1 (2026-12-10), `tests/energy.bcyr`, the minimum of seven runs, x86_64 ELF. A tick's two correctly rounded
exponentials (ADR 010; 54.9 ns each, P7-02.01) are 61% of it. The performance is a new state's, as in 2.1.0's: its
exponential is e^-0, which takes the short way out. One state ticks on where criterion gives each tick a new one.*

## circadian (3)

| Bench | Rust 2.1.0 | Cyrius f32 | Cyrius f64 |
|---|---:|---:|---:|
| `circadian/alertness` | 40.9 | 267 | — |
| `circadian/mood_modulation` | 47.6 | 325 | — |
| `circadian/decay_rate_modifier` | 40.9 | 271 | — |

*M6 part 1 (2026-12-10), `tests/circadian.bcyr`, the minimum of seven runs, x86_64 ELF, at a fixed time. Each takes two
correctly rounded cosines (80.3 ns each, P7-05.05), 49% to 60% of the three, where 2.1.0 calls glibc's.*

## flow (2)

| Bench | Rust 2.1.0 | Cyrius f32 | Cyrius f64 |
|---|---:|---:|---:|
| `flow/tick` | 9.77 | 72 | — |
| `flow/check_conditions` | 2.00 | 54 | — |

*M6 part 2 (2026-12-10), `tests/flow.bcyr`, the minimum of seven runs, x86_64 ELF: the conditions check all seven
thresholds at every use, as 2.1.0's do. One state ticks on, in flow, where criterion gives each tick a new one.*

## eq (2)

| Bench | Rust 2.1.0 | Cyrius f32 | Cyrius f64 |
|---|---:|---:|---:|
| `eq/overall` | 0.63 | 9 | — |
| `eq/compose_prompt` | 246 | 710 | — |

*M5 part 6 (2026-12-10), `tests/eq.bcyr`, the minimum of seven runs, x86_64 ELF: the prompt goes into a rewound caller
builder where 2.1.0 allocates a String.*

## display_rules (2)

| Bench | Rust 2.1.0 | Cyrius f32 | Cyrius f64 |
|---|---:|---:|---:|
| `display_rules/apply_professional` | 19.5 | 145 | — |
| `display_rules/apply_celebration` | 19.9 | 141 | — |

*M5 part 6 (2026-12-10), `tests/display_rules.bcyr`, the minimum of seven runs, x86_64 ELF: both time dropping the
regulated mood, which criterion's routine owns.*

## microexpr (1)

| Bench | Rust 2.1.0 | Cyrius f32 | Cyrius f64 |
|---|---:|---:|---:|
| `microexpr/detect` | 52.8 | 201 | — |

*M5 part 4 (2026-12-10), `tests/microexpr.bcyr`, the minimum of seven runs, x86_64 ELF: both time dropping the regulated
mood, which criterion's routine owns; the detection itself allocates nothing here, where 2.1.0 makes a `Vec`.*

## affective (3)

| Bench | Rust 2.1.0 | Cyrius f32 | Cyrius f64 |
|---|---:|---:|---:|
| `affective/snapshot_complexity` | 2.94 | 24 | — |
| `affective/snapshot_granularity` | 9.91 | 200 | — |
| `affective/compute_metrics_50` | 1,433 | 20,108 | — |

*M5 part 4 (2026-12-10), `tests/affective.bcyr`, the minimum of seven runs, x86_64 ELF. An entropy takes a correctly
rounded logarithm for each emotion (62.4 ns, P7-02.02; ADR 010): two of them are 62% of `snapshot_granularity`, 98 are
30% of `compute_metrics_50`. Walking the history once for all six dimensions' autocorrelations, not once for each as
2.1.0 does, took the last from 25,702 to 19,972 ns (−22%), each the minimum of three runs of the same bench.*

## proximity (1)

| Bench | Rust 2.1.0 | Cyrius f32 | Cyrius f64 |
|---|---:|---:|---:|
| `proximity/evaluate_20_rules` | 226 | 559 | — |

*M5 part 5 (2026-12-10), `tests/proximity.bcyr`, the minimum of seven runs, x86_64 ELF: the four hits borrow their rules'
tags and triggers (ADR 009 row 3) and nothing is allocated, where 2.1.0 copies each and drops it inside the timing.*

## reasoning (2)

| Bench | Rust 2.1.0 | Cyrius f32 | Cyrius f64 |
|---|---:|---:|---:|
| `reasoning/select_strategy` | 6.68 | 69 | — |
| `reasoning/all_scores` | 35.1 | 103 | — |

*M5 part 5 (2026-12-10), `tests/reasoning.bcyr`, the minimum of seven runs, x86_64 ELF: the sorted scores go into the
caller's arrays, where 2.1.0 makes a `Vec`.*

## salience (1)

| Bench | Rust 2.1.0 | Cyrius f32 | Cyrius f64 |
|---|---:|---:|---:|
| `salience/classify` | 3.60 | 55 | — |

*M6 part 2 (2026-12-10), `tests/salience.bcyr`, the minimum of seven runs, x86_64 ELF. The filter on a hundred
memories, which 2.1.0 has no bench of (`salience/filter_100`), takes 14.7 µs.*

## actr (2)

| Bench | Rust 2.1.0 | Cyrius f32 | Cyrius f64 |
|---|---:|---:|---:|
| `actr/rehearse_100` | 9,658 | 61,387 | — |
| `actr/retrieve_above` | 618 | 11,265 | — |

*M6 part 3 (2026-12-10), `tests/actr.bcyr`, the minimum of seven runs, x86_64 ELF. `rehearse_100` makes a store,
formats and rehearses a hundred tags, half of them new, each searched for from the first entry, and drops the store, as
criterion's routine does. `retrieve_above` takes two correctly rounded logarithms and an exponential (ADR 010) for each
of fifty entries, then sorts the rest and fills the caller's array.*

## preference (2)

| Bench | Rust 2.1.0 | Cyrius f32 | Cyrius f64 |
|---|---:|---:|---:|
| `preference/record_100` | 12,073 | 64,711 | — |
| `preference/top_preferences` | 181 | 2,272 | — |

*M6 part 3 (2026-12-10), `tests/preference.bcyr`, the minimum of seven runs, x86_64 ELF. `record_100` is
`rehearse_100`'s shape; `top_preferences` sorts 24 of fifty by binary64 keys through an index array, then writes ten
addresses.*

## belief (8)

| Bench | Rust 2.1.0 | Cyrius f32 | Cyrius f64 |
|---|---:|---:|---:|
| `belief/reinforce_100` | 14,535 | 57,824 | — |
| `belief/coherence_64` | 73.7 | 874 | — |
| `belief/coherence_256` | 178 | 3,596 | — |
| `belief/beliefs_of_kind_iterate` | 22.9 | 650 | — |
| `belief/self_model_update` | 70.7 | 540 | — |
| `belief/world_model_update` | 118 | 617 | — |
| `belief/cosmic_understanding` | 2.06 | 22 | — |
| `belief/decay_64` | 2,602 | 9,306 | — |

*M7 part 1 (2026-12-10), `tests/belief.bcyr`, the minimum of seven runs, x86_64 ELF. `reinforce_100` makes a system,
formats a hundred tags over thirty beliefs and drops the system, as criterion's routine does; `decay_64` drops the
system it decayed. The models match a tag against their keywords in 16-byte cells, two words at a time.*

## belief_emotion (4)

| Bench | Rust 2.1.0 | Cyrius f32 | Cyrius f64 |
|---|---:|---:|---:|
| `belief_emotion/classify_emotion` | 0.51 | 7 | — |
| `belief_emotion/apply_emotion_100` | 16,384 | 102,169 | — |
| `belief_emotion/shadow_beliefs_query` | 515 | 343 | — |
| `belief_emotion/decay_with_shadow` | 2,523 | 9,384 | — |

*M7 part 1 (2026-12-10), `tests/belief.bcyr`, the minimum of seven runs, x86_64 ELF. `shadow_beliefs_query` is under
Rust's: it writes the beliefs' addresses where 2.1.0 clones each tag.*

## intuition (4)

| Bench | Rust 2.1.0 | Cyrius f32 | Cyrius f64 |
|---|---:|---:|---:|
| `intuition/synthesize_5_tags_3_sources` | 1,073 | 3,393 | — |
| `intuition/synthesize_20_tags` | 4,376 | 7,060 | — |
| `intuition/profile_from_personality` | 6.33 | 52 | — |
| `intuition/active_layer` | 4.64 | 35 | — |

*M7 part 2 (2026-12-11), `tests/intuition.bcyr`, the minimum of seven runs, x86_64 ELF. 2.1.0's signals own their tags;
the twin's are lent by the inputs. Of `synthesize_5_tags_3_sources`, about 1,030 ns are its five correctly rounded
exponentials (57 ns each) and five powers (148 ns).*

## aesthetic (5)

| Bench | Rust 2.1.0 | Cyrius f32 | Cyrius f64 |
|---|---:|---:|---:|
| `aesthetic/record_exposure` | 1,442 | 280 | — |
| `aesthetic/record_exposure_50` | 1,838 | 343 | — |
| `aesthetic/crystallize_beliefs` | 653 | 3,594 | — |
| `aesthetic/aesthetic_trait_pressure` | 13.5 | 199 | — |
| `aesthetic/aesthetic_mood_shift` | 9.64 | 41 | — |

*M7 part 2 (2026-12-11), `tests/aesthetic.bcyr`, the minimum of seven runs, x86_64 ELF. The first two meet a profile
made outside the timing and drop it inside, as criterion's routines do, sixteen at a time; both time 2.1.0's
`Utc::now()` too, which the twin, given its time, does not call. Reading a dimension's tag from a fixed cell and
comparing lengths first took `aesthetic_trait_pressure` from 614 to 201 ns (−67%) and `crystallize_beliefs` from 4,352
to 3,632 ns (−17%).*

## environment (7)

| Bench | Rust 2.1.0 | Cyrius f32 | Cyrius f64 |
|---|---:|---:|---:|
| `environment/modifiers_indoor` | 17.4 | 79 | — |
| `environment/modifiers_storm` | 24.1 | 131 | — |
| `environment/modifiers_extreme` | 25.3 | 229 | — |
| `environment/apply_environment` | 19.9 | not carried | — |
| `environment/environment_adjusted` | 22.8 | 245 | — |
| `environment/heat_index` | 2.92 | 25 | — |
| `environment/wind_chill` | 6.63 | 147 | — |

*M6 part 4 (2026-12-10), `tests/environment.bcyr`, the minimum of seven runs, x86_64 ELF. The wind chill is nearly all
one correctly rounded power (ADR 010; 137.3 ns, P7-05.15). `apply_environment`, deprecated in 2.1.0, is not carried: its
bench is attributed to ADR 009 row 29.*

## psychology (4)

| Bench | Rust 2.1.0 | Cyrius f32 | Cyrius f64 |
|---|---:|---:|---:|
| `psychology/affect_from_mood` | 4.18 | 32 | — |
| `psychology/classify_mood` | 18.1 | 67 | — |
| `psychology/base_level_activation` | 211 | 402 | — |
| `psychology/yerkes_dodson_performance` | 5.31 | 31 | — |

*M10 part 2 (2026-12-11), `tests/psychology.bcyr`, the minimum of five runs, x86_64 ELF. Nearly all of each is bodh
2.0.2's: the base level is five correctly rounded inverse square roots and a logarithm (its `_bdh_cr_rsqrt`).*

## sociology (4)

| Bench | Rust 2.1.0 | Cyrius f32 | Cyrius f64 |
|---|---:|---:|---:|
| `sociology/hatfield_contagion_10` | 354 | 1,406 | — |
| `sociology/shapley_4_players` | 164 | 447 | — |
| `sociology/clustering_coefficient` | 406 | 1,761 | — |
| `sociology/groupthink_risk` | 5.62 | 53 | — |

*M10 part 3 (2026-12-11), `tests/sociology.bcyr`, the minimum of five runs, x86_64 ELF; each adjacency is built
before the timed loop, as 2.1.0's is. The Hatfield step copies its ten states into scratch and validates them in
sangha; the clustering coefficient sorts its pairs twice and builds and drops a sangha network, as 2.1.0 builds a
`SocialNetwork`; the Shapley values come back in a block sangha allocates and bhava frees.*

## physiology (4)

| Bench | Rust 2.1.0 | Cyrius f32 | Cyrius f64 |
|---|---:|---:|---:|
| `physiology/mood_from_fatigue` | 3.10 | 36 | — |
| `physiology/anxiety_from_balance` | 3.92 | 35 | — |
| `physiology/arousal_from_gait` | 3.61 | 66 | — |
| `physiology/metabolic_load` | 15.5 | 137 | — |

*M10 part 4 (2026-12-11), `tests/physiology.bcyr`, the minimum of five runs, x86_64 ELF. The gait's arousal is one
correctly rounded binary32 exp (P7-02.01's 54.9 ns), the metabolic load one correctly rounded binary64 pow inside
sharira (P7-02.06's 130.6 ns). The f64 twins, run once on sharira 2.1.2's f64 tier: 41, 42, 67 and 160 ns.*

## microbiology (4)

| Bench | Rust 2.1.0 | Cyrius f32 | Cyrius f64 |
|---|---:|---:|---:|
| `microbiology/sickness_mood` | 2.59 | 45 | — |
| `microbiology/contagion_avoidance` | 10.2 | 86 | — |
| `microbiology/drug_cognitive_effect` | 18.3 | 199 | — |
| `microbiology/temperature_stress` | 7.55 | 69 | — |

*M10 part 5 (2026-12-11), `tests/microbiology.bcyr`, the minimum of five runs, x86_64 ELF. Contagion avoidance is one
correctly rounded binary64 exp (P7-05.09's 40.7 ns), the drug's effect one correctly rounded pow inside jivanu.*

## atomic_time (4)

| Bench | Rust 2.1.0 | Cyrius f32 | Cyrius f64 |
|---|---:|---:|---:|
| `atomic_time/simulation_seconds` | 0.52 | 7 | — |
| `atomic_time/circadian_hour_of_day` | 4.35 | 25 | — |
| `atomic_time/growth_rate_scale_sim` | 2.39 | 12 | — |
| `atomic_time/delta_seconds` | 4.71 | 21 | — |

*M10 part 6 (2026-12-11), `tests/atomic_time.bcyr`, the minimum of five runs, x86_64 ELF; each context made before the
timed loop, as 2.1.0's is. The hour of the day is one exact `rem_euclid` (`_bhv64_rem_euclid`).*

## neuroscience (6)

| Bench | Rust 2.1.0 | Cyrius f32 | Cyrius f64 |
|---|---:|---:|---:|
| `neuroscience/mood_from_brain` | 9.84 | 81 | — |
| `neuroscience/stress_from_brain` | 3.01 | 22 | — |
| `neuroscience/energy_from_brain` | 3.91 | 34 | — |
| `neuroscience/flow_from_brain` | 3.04 | 21 | — |
| `neuroscience/apply_brain_state` | 22.5 | not carried | — |
| `neuroscience/brain_adjusted` | 46.4 | 241 | — |

*M10 part 7 (2026-12-11), `tests/neuroscience.bcyr`, the minimum of five runs, x86_64 ELF, on mastishk 2.0.2's
default brain's effect. `apply_brain_state`, deprecated in 2.1.0, is not carried: its bench is attributed to ADR 009
row 29. `brain_adjusted` copies three states and nudges six dimensions through `bhv_mood_vector_nudge`.*

## Cyrius-only (no Rust twin)

2.1.0 has no bench for these: they time the port's own layers, read beside P7's floors (above). The minimum of three
runs, x86_64 ELF, a quiet host, loop floor 2 ns.

| Bench | Cyrius | Reading |
|---|---:|---|
| `logging/span_filtered` | 8 | a span pair with spans off (`-D BHV_TRACING`, the level above INFO), M1a part 2 |
| `logging/span_sakshi_ungated` | 140 | sakshi 2.5.10's own pair at the same level, which tests no level (L6) |
| `text/is_alphabetic` | 207 | one property lookup off the fast path (U+05D0); P7-06.03, the stdlib's `unicode_category`, is 771.6 |
| `text/char_lowercase` | 215 | one char's lowercase from `src/ucd.cyr`'s runs (U+0410); P7-06.04, `unicode_to_lower`, is 420.2 |
| `text/to_lowercase_64` | 3,306 | `str::to_lowercase` of 64 bytes of Latin, Cyrillic and Latin-1 capitals, no Σ (M1b part 1) |
| `text/to_lowercase_64_sigma` | 8,582 | the same with Greek and its Σ, so Final_Sigma's context is read for every char |
| `time/write` | 253 | chrono's RFC 3339 text of an instant with nanoseconds (M1b part 2) |
| `time/read` | 418 | the same text read back |
| `time/sub_micros` | 34 | `(now - then).num_microseconds()`, `apply_decay`'s step |
| `owned/sort_64` | 4,035 | `_bhv_sort_stable` of 64 keys with ties and a NaN, descending (M1b part 4) |
| `owned/push_1000` | 77,219 | 1,000 pushes of a 16-byte record into a fresh array, then the drop |
| `stress/tick` | 31 | `StressState::tick` on one stressed mood (M5 part 2) |
| `regulation/regulate_at_cap` | 90 | `RegulatedMood::regulate`, a suppression, the history at its cap of 256 |
| `patra_store/save_profile` | 10,261,000 | one profile saved over the last, brought to the disk (M9); ext4 on a SATA drive, the minimum of five runs, as the six below |
| `patra_store/load_profile_10` | 64,200 | loaded, among 10 |
| `patra_store/load_profile_1000` | 662,000 | loaded, among 1,000: no index, so the whole table is read (ADR 013) |
| `patra_store/append_snapshot_100` | 12,237,000 | a snapshot appended, the store holding 100, and brought to the disk |
| `patra_store/append_snapshot_10000` | 19,214,000 | the same, holding 10,000 |
| `patra_store/load_snapshots_100` | 437,200 | an id's ten newest of 100 |
| `patra_store/load_snapshots_10000` | 6,009,000 | the same, of 10,000 |

*M1b part 1 (2026-12-10): reading Final_Sigma's context only in a text that holds a Σ took `text/to_lowercase_64` from
8,540 to 3,306 ns (−61%), interleaved A/B over three rounds; the Σ text stayed at 8,564 → 8,582 ns.*

*M5 part 2 (2026-12-10): a full history that moved the 255 strategies it keeps on every call, as 2.1.0's `drain` does,
took `regulation/regulate_at_cap` 1,160 ns; one that moves them once the gap at its front is half the block takes 90 ns
(−92%), each the minimum of three runs of the same bench. The final figures above are the minimum of seven.*

## The P(-1) audit, bite 3a (2026-12-13)

Two changes that move no bits (every parity row the same): the array layer's copies (record pushes, growth, the arena,
the sort's last pass, the JSON arena's realloc) move eight bytes at a time through `_bhv_copy_bytes` instead of the
stdlib's byte-at-a-time `memcpy`, and the cast shims (`_bhv_widen`, `_bhv_narrow` and the f64 tier's identities) are
`#inline`. Interleaved A/B against 518d5c5, five rounds, each side's median, x86_64 ELF, load average 1–3; "every
round" marks a row whose every new run beat every old one. The module tables above are not re-recorded: their figures
predate this bite.

| Bench | Before | After | Change |
|---|---:|---:|---:|
| `owned/push_1000` | 80,257 | 40,123 | −50% (every round) |
| `relationship/record_interaction` | 292 | 217 | −26% (every round) |
| `sentiment/keyword_dense` | 2,410 | 1,913 | −21% (every round) |
| `ai/build_personality_metadata` | 962 | 783 | −19% (every round) |
| `preference/top_preferences` (f32; f64) | 2,265; 2,264 | 1,949; 1,950 | −14%; −14% (every round) |
| `belief/reinforce_100` (f32; f64) | 56,036; 57,860 | 49,941; 50,707 | −11%; −12% (every round) |
| `mood/classify` | 63 | 57 | −10% (every round) |
| `sentiment/intensifiers`, `sentences_3`, `negative_medium`, `mixed_emotions` | | | −6 to −9% (every round) |
| `actr/rehearse_100` (f32; f64) | 61,186; 60,666 | 57,010; 57,272 | −7%; −6% (mixed) |
| `mood/damped_step` (f64) | 44 | 51 | +16% (every round) |

*f64 `mood/damped_step` and `mood/decay` (24 → 27 ns, mixed) call nothing either change touched, and a build with only
the copies kept them at 44 and 25 ns (the minimum of five): the inlined shims move the code after them, a placement
effect of a few ns on a loop that short. The generated layout helpers were tried `#inline` too and left as they were:
they come after every module that calls them (ADR 015's order), and a one-pass compiler inlines only a call it reaches
after the definition (a probe: `h` defined before its caller is inlined and left unreachable; after it, called).
`tests/belief.bcyr` now times each of `bench_system`'s rows in its own loop, where seven tests per call were timed with
the shortest rows (`cosmic_understanding` 22 ns and `classify_emotion` 7 ns above; 20 and 4 ns here, the medians).*

## The P(-1) audit, bite 3b (2026-12-13)

The belief, activation and preference stores' scans read their record array's address once and step a typed pointer,
where each record cost three calls (the accessor, the field's and the record's address helpers); the finds test a
valid tag's length before the byte compare, and the activation scans read the store's decay and half-life once. No bit
moves (every parity row the same). Interleaved A/B against d9a519c, seven rounds, each side's median, pinned to CPU 10
of a loaded host (load average 13–21): the absolute figures ran about twice the tables' and only the ratios are read.

| Bench | f32 | f64 |
|---|---:|---:|
| `belief/beliefs_of_kind_iterate` | −73% (every round) | −77% (every round) |
| `belief_emotion/shadow_beliefs_query` | −61% (every round) | −69% (every round) |
| `belief/coherence_256` | −54% (every round) | −49% |
| `belief/coherence_64` | −52% | −47% |
| `actr/rehearse_100` | −23% | −36% |
| `belief/reinforce_100` | −12% | −23% |
| `belief/decay_64` | −14% | −19% |
| `preference/top_preferences` | −13% | −20% |
| `actr/retrieve_above` | −11% | −8% |
| `belief/self_model_update`, `world_model_update` | −11%, −16% | −16%, −10% |
| `belief_emotion/apply_emotion_100` | −9% | −8% |
| `preference/record_100` | −4% | −17% |

*No row was slower in its median. The rows without "every round" overlapped in at least one round on that host.*

## The P(-1) audit, bite 3c (2026-12-13)

The stable sort compares in its merge, where each comparison was two calls (`_bhv_sort_key_before`, a 5-parameter
function, then `_bhv_sort_before`); `apply_decay` reads the active causes once for its six emotions, where each emotion
scanned them through `is_cause_active`. No bit moves (every parity row the same; tests/owned.tcyr holds the merge to a
stable insertion sort over 400 arrays). Interleaved A/B against 1353849, seven rounds, pinned to CPU 10 of a loaded host
(load average 10–18): untouched rows moved up to ±16%, so a change is read by round, each round's new run against its
old one.

| Bench | Median change | Rounds faster |
|---|---:|---:|
| `owned/sort_64` | −30% | 7 of 7 |
| `preference/top_preferences` (f32; f64) | −14%; −15% | 7 of 7; 6 of 7 |
| `salience/filter_100` (f32; f64) | −4%; −9% | 7 of 7; 7 of 7 |
| `mood/apply_decay` (f32; f64) | −12%; −8% | 7 of 7; 4 of 7 |
| `actr/retrieve_above` (f32; f64) | +1%; −2% | 2 of 7; 4 of 7 |

*`apply_decay`'s gain is small (most rounds 2–12% in f32) and not established in f64; `retrieve_above` sorts few
entries, and its two logs and an exp per entry are its time (P7).*

## The P(-1) audit, bite 3d (2026-12-13)

No clamp call where none is needed. `MoodVector::set`, the mood's `sanitize_dim`, contagion's parameter clamp and
salience's boost write `_bhv_clamp`'s two comparisons in place, in core's order, with a NaN tested as `x != x`;
`Normalized01::new` and `Balanced11::new`, which also map ±∞ to 0, return a value in range before their finite test and
clamp; flow's seven thresholds and appraisal's four inputs are `clamp_or`'d only when one is out of range or a NaN (a
value in range is its own clamp, ±0 included). `compatibility` folds the two profiles' levels in one loop, where it
staged them in four calls. No bit moves (every parity row the same). Interleaved A/B against 578a368, pinned to CPU 10
of a loaded host (load average 12–30; figures about twice the tables'): seven rounds of every module's bench, then nine
of mood's and salience's once `set` wrote its clamp in place (a first form that tested the range before calling the
clamp left `mood/nudge`, whose bench holds the value at its bound, slower in f64). Untouched rows swung ±10–40%, so only
rows that moved one way in most rounds are read.

| Bench | f32 | f64 |
|---|---:|---:|
| `types/balanced11_new` | −50% (7 of 7) | −39% (7 of 7) |
| `types/normalized01_new` | −33% (7 of 7) | −39% (7 of 7) |
| `personality/compatibility` | −44% (7 of 7) | −45% (7 of 7) |
| `flow/check_conditions` | −14% (6 of 7) | −27% (6 of 7) |
| `flow/tick` | −16% (6 of 7) | −20% (7 of 7) |
| `salience/classify` | −29% (8 of 9) | −26% (8 of 9) |
| `salience/filter_100` | −15% (8 of 9) | −2% (6 of 9) |
| `mood/contagion` | −13% (8 of 9) | −16% (8 of 9) |
| `mood/nudge` | −20% (6 of 9) | −3% (3 of 9) |
| `appraisal/positive_event` | −11% (7 of 7) | −11% (2 of 7) |

*In the same nine rounds some mood rows that call nothing this bite changed ran slower: `mood/deviation` +11% (9 of
9), f64 `intensity` +35% and `blend` +6% (7 of 9 each). As in bite 3a, the edits move the code after them: a placement
effect of a few ns, not a cost they added. `group_compatibility` reaches the cosine's end through one more call
(`_bhv_cosine_of`).*

## The P(-1) audit, bite 3e (2026-12-13)

Text the library already knows and the history ring walked once. `_bhv_name_at` (every enum's name, Display and JSON
variant) steps past each name with a scan in place, where it called `strlen` per name; a preset's identity texts,
generated UTF-8 (tests/presets.tcyr checks each), are copied without the lossy reading's check (`_bhv_own_known`,
`_bhv_identity_content_set_known`); `compute_affective_metrics` and its autocorrelation walk the history ring with a
wrapping slot, where each snapshot was found by `bhv_mood_history_get` (three calls and a division). No bit moves
(every parity row the same). Interleaved A/B against d4169b0, seven rounds, pinned to CPU 10, twice: at load average
2–5 (figures near the tables') and, after the fix below, at 6–7.

| Bench | First run | Second run |
|---|---:|---:|
| `zodiac/sign_profile` (f32; f64) | −33%; −34% (7 of 7 each) | −35% (7 of 7) |
| `presets/get_preset` | −18% (7 of 7) | −15% (7 of 7) |
| `affective/compute_metrics_50` (f32; f64) | −13% (7 of 7); −10% (6 of 7) | −8% (6 of 7) |
| `presets/preset_full_prompt` | −9% (7 of 7) | −7% (6 of 7) |
| `zodiac/manifest_full` (f32; f64) | −7%; −6% (7 of 7 each) | +1% (4 of 7) |
| `archetype/template_apply` | +6% (0 of 7) | +5% (2 of 7) |

*The first run's `template_apply` was slower in every round: the public `bhv_identity_content_set` and `_bhv_own_text`
had become wrappers over the new paths, a call more each. Both have their own bodies again, and `template_apply` runs
the code it ran before; what is left of its +5%, and the zodiac rows that moved the other way between the runs
(`detect_aspects`, `manifest_sun_only`), is placement. A template's text is the caller's to build, so `apply` keeps
the lossy reading.*

