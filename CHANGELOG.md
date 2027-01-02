# Changelog

## [3.2.3] — 2027-01-01

CI and the release have a job for each platform. Nothing of the library changes: no name, no value and no pin, and the
bundles are those of 3.2.2 but for the version in their heads.

### Changed
- **CI has a job for each platform**: Linux x86_64, Linux aarch64 (qemu) and Windows x86_64 (wine), and one each for the
  reference, the checks of the source, fuzzing with coverage, the benchmarks and the audit. They run at the same time.
  Before, one job did everything, one step after the other, and the first thing wrong hid the rest.
- **The release** first compares the tag with `VERSION`, every bundle and this file, which takes seconds. It waits for
  every job of CI, and builds and runs the program for each platform by itself:
  `bhava-<version>-linux-x86_64`, `-linux-aarch64` and `-windows-x86_64.exe` take the place of one `bhava`.
- **`scripts/gates.sh` has parts**, such as `bash scripts/gates.sh pe`. Without one it does all it did.

### Added
- The gate looks at `VERSION` first, and at the version in the head of each bundle. An empty `VERSION` had passed, for
  `cyrius distlib --check` finds bundles that say "unknown" current then.

## [3.2.2] — 2027-01-01

A mood can be asked for at a time, exactly. joshua's port asked for it. One public name is new in each tier; none was
removed or changed, no value moved, and no pin.

### Added
- **mood: `bhv_mood_vector_fade(out, m, baseline, half_lives, rest)`**, and `bhv64_mood_vector_fade`
  ([ADR 017](docs/adr/017-a-mood-at-a-time.md)) — what is left of a mood after so many half-lives: `b + (m - b) *
  2^-(half_lives + rest)`, the exact value, rounded once. `rest` is what the rounding of `half_lives` left out. It is for
  who counts in ticks: `apply_decay` cuts the time between two calls to whole microseconds, and a tick at 60 Hz is none.
  Asked for from a mood that is kept, it doesn't drift at any rate. `apply_decay` is as it was.

### Tests
- The corpus has 2,336 rows more (511,194), `f32::fade`, `f64::fade` and `MoodVector::fade`, each at 0 ulp on three
  targets. The model finds them by integer roots, where the library takes a series. Outside the corpus 32,000 values were
  held against the exact ones in both tiers.

### Performance
- `mood/fade` takes 0.68 µs (f32) and 0.71 µs (f64) for the six feelings, on a busy host.

## [3.2.1] — 2027-01-01

A blended mood and the compatibility of two personalities are exact, rounded once. salai's port asked for it. No public
name was added, removed or changed, and no pin moved. Values of these move in their last digits, in both tiers; whoever
holds their bits in a test has to renew them.

### Changed
- **mood: `blend` is the exact `a + (b - a) * t`, rounded once** ([ADR 016](docs/adr/016-two-results-rounded-once.md), ADR
  009 row 43) — it rounded three times. Blending all the way is the other mood bit for bit now, and a share `t` toward `b`
  is a share `1 - t` toward `a`. What stands on a blend moves with it: `apply_decay`, each function that decays first, and
  the adaptive baseline.
- **traits: `compatibility` and `group_compatibility` are rounded once** (the same) — exact opposites are 0.0 and the same
  pattern 1.0. 223 of 1,000 pairs of opposites had 1.1e-16 in the f64 tier.
- **They cost more** — on a busy host, 3.2.0 against this release: a blend takes 63 ns against 135 in the f32 tier and 59
  against 234 in the f64 tier, a compatibility 172 against 233 and 195 against 234.

### Tests
- The corpus has 4,819 rows more (508,858), `f32::mix` and `f64::mix`, with the hard cases by name; 12 of its files have
  new values. Outside it, 90,000 blends in each tier and every combination that two profiles can give were held against the
  exact value.

## [3.2.0] — 2026-12-26

The toolchain moves from cyrius 6.7.18 to 6.7.24. Every fault bhava had reported upstream (the port plan's §10, rows
L1–L39) is resolved there or closed, so the code bhava carried in the stdlib's place is gone, and the core's bundle is
28,309 lines (1,130,500 bytes), 32,468 before (1,494,559). No public name was added, removed or changed. No golden row
of a computed value moved: the eight that did (six in the f32 tier's files, two in the f64 tier's) are JSON reads bhava
refused and 2.1.0 takes, and they now read as in 2.1.0. The six rows at the old nesting cap gave way to rows at the new
one, and the corpus is 30 rows longer (504,039).

A consumer builds with cyrius 6.7.24, the release this one is tested on. `dist/bhava.deps` names five more stdlib
leaves (`ganita`, `math`, `float_text`, `unicode`, `sort`) and no longer `vec`; `cyrius deps` takes them from it. The
exp, ln and sine tables are now ganita's arrays, static data where bhava's copy was text in read-only data: the example
`docs/examples/npc_personality.cyr` holds 77,968 bytes of it, 58,632 before, so a program near the compiler's advisory
line of 131,072 bytes may see the warning.

### Added
- **json: a repeated key is read as 2.1.0 reads it** (ADR 009 row 19) — a trait a personality document names twice keeps
  its last level, and a repeated key in a member the type does not have is skipped. Both refused the document before. A
  field of a type named twice still refuses it, as in 2.1.0.
- **json: how deep a skipped member may nest** (row 20) — a document is read up to 512 levels deep, 128 before. A level
  takes up to about 1 KiB of the caller's stack while the document is read. A lone surrogate escape still refuses the
  document, where 2.1.0 skips one.

### Fixed
- **logging: a span sakshi refuses** — with 16 spans open, sakshi opens no more; the exit of the one it refused closed
  the span around it. It closes nothing now (tests/logging.tcyr).
- **logging, on Windows: a long `BHAVA_LOG`** — a value of 4,096 bytes or more read as unset; it is parsed now, by the
  stdlib's `getenv` (cyrius 6.7.19).

### Changed
- **The math is ganita's** (ADR 010) — `exp`, `ln`, `pow`, `sin` and `cos`, correctly rounded, in place of the copy of
  kimiya's kernels (`src/crmath.cyr`, `src/crmath_data.cyr`). Every math row of both tiers keeps its value. On aarch64
  `pow` of a quiet NaN with a signaling NaN exponent is now the base, as on x86_64; it was the exponent, quieted.
- **The float printer, the Unicode tables, the stable sort and the exact remainder are the stdlib's** — `src/fmtf.cyr`
  and `src/ucd.cyr` are gone, with `scripts/vendor_crmath.py` and `scripts/vendor_fmtf.py`. The JSON layer reads a
  document through bayan once, where it rewrote the text first, so a read holds the tree's block alone: 24 times
  the text plus 4 KiB, or 48 times plus 8 KiB for a tree that needs more (one measures at most 40 bytes per byte of
  text). A small document's tree sits on the caller's stack.
- **bhava stays its own** where the stdlib does less than 2.1.0: the RFC 3339 reader and writer (the stdlib's reader
  refuses 295 of the 1,823 texts of chrono's rows that chrono reads, and reads 9 it refuses), and the allocation hook
  the out-of-memory tests use.
- **The siblings' tags** — jantu 2.2.0, bodh 2.1.0, sangha 2.0.3, sharira 2.2.0, jivanu 2.1.0, mastishk 2.1.0,
  tanmatra 2.2.0 and patra 1.17.3.
- **The probes, run again on 6.7.24** (docs/development/port-parity.md §16 lists what the toolchain changed, section by
  section). The name check's rules were measured again (`scripts/p12_matrix.py`). `scripts/p9_bundles.py` reads a
  binary's static data as `.data` and `.bss` together, where an ELF keeps its globals since cyrius 6.7.20.
- **CLAUDE.md, the ADRs, the port plan and the guides** say what holds at 6.7.24; an ADR's text of its time is kept,
  with a dated note.
- **CI and the release job download the toolchain's installer, then run it**: a pipe into `sh` could run half a script
  and pass when the download failed. CI no longer clones kimiya.
- **The bridges' parity harness and the core's fuzz harness keep their large buffers on the heap**: with ganita's tables
  in the program too, they took it past the compiler's advisory line, which the gates count as a warning.
- **Tests hold the bounds of the JSON integer fields** — an integer from 2^63 to 2^64 − 1 in a `u8` or `u32` field is
  refused (tests/json.tcyr), and so is one past the type in an active window's `end_hour` and in a belief's
  `contradicting_evidence`, the two fields whose bound no golden row held (both tiers).
- **A test holds the exit of a span the level kept shut**: it closes no other span (tests/logging.tcyr). The check ran
  with no span open, where an exit has nothing to close, so it passed whatever the exit did.
- `LICENSE`'s notice says "version 3 of the License only", as the manifest does (GPL-3.0-only).

### Performance
- 3.1.3 on cyrius 6.7.18 against 3.2.0 on 6.7.24, interleaved, each side's best of five rounds or more on a loaded host
  (docs/benchmarks-rust-v-cyrius.md, the last section): the median of 182 rows takes 34% less, and none is slower by
  more than 2%. `text/is_alphabetic` 447 → 52 ns, `text/char_lowercase` 407 → 70 ns, `serde/personality_deserialize`
  31.6 → 12.6 µs, `serde/mood_deserialize` 12.2 → 5.4 µs, `belief/decay_64` 10.9 → 3.8 µs, `owned/push_1000`
  50.7 → 23.3 µs, `time/read` 1.13 → 0.79 µs, `owned/sort_64` 5.2 → 4.5 µs.
- The example a consumer starts from is a binary of 214,392 bytes, 665,720 before (x86_64 ELF).

## [3.1.3] — 2026-12-13

The store's document size limit, the first of the P(-1) audit's three decisions for the maintainer, and the audit's
research step. Every golden row is unchanged; the codecs called directly keep 2.1.0's behavior.

### Added
- **patra_store: a document size limit** (ADR 009 row 42; the maintainer, 2026-12-13) — a `BhvPatraStore` opens with
  `BHV_PATRA_MAX_DOCUMENT_DEFAULT` (16 MiB), set by `bhv_patra_store_set_max_document(s, bytes)` (0 or less: none)
  and read by `bhv_patra_store_max_document(s)`. A save whose document is longer is refused, `BHV_ERR_STORAGE` ("a
  document past the store's size limit"), unsaved; a load refuses one unread; `load_snapshots` skips one as it skips
  a row that fails to decode; the import leaves one out, counted unreadable. A JSON read takes 20 to 80 bytes of memory
  per input byte, so one oversized row could take gigabytes before a load answered. Tests: tests/patra_store.tcyr,
  both tiers.

### Changed
- The roadmap's 3.2.x section lists the P(-1) research step's findings: ACT-R's fan effect and sentiment's VADER
  heuristics (behavior changes, each to its ADR); ACT-R's retrieval probability and latency and OCC's ten missing
  emotion types (append-only additions); Gross's antecedent regulation left to the consumer.
- The threat model's JSON, store and import rows and the migration guide's storage section name the limit.

## [3.1.2] — 2026-12-13

The P(-1) audit: four read-only reviews (input surfaces, owned data, performance, module logic against 2.1.0), each
finding checked against the code before any fix. The logic review found no deviation from 2.1.0. The fixes below are
memory-safety and robustness fixes for calls 2.1.0's borrow rules or types rule out, each with a regression test that
fails on 3.1.1; the performance work moves no bit (every golden row of both tiers, at 0 ulp on x86_64 Linux, x86_64
Windows and aarch64 Linux, is the same). No public function's signature changed.

### Fixed
- **relationship, mood, proximity: a removal named by a record's own text** — `bhv_relationship_graph_remove`,
  `bhv_emotional_state_resolve_cause` and `bhv_proximity_system_remove_location` gave back each match inside the scan,
  so a name taken from the first match (`r.source`, `c.id`, `r.location_tag`, the natural call) was freed while later
  records were still compared against it: under poison mode or another thread's allocation a second match stayed.
  The matches are now swapped behind the rest and given back after the scan.
- **mood, preference: an input that lies in the container a call changes** — `bhv_emotional_memory_bank_record` read
  its mood, and `bhv_preference_store_record_outcome` its time, after evicting or growing, so a memory's own mood or an
  entry's own `last_exposure` read a moved or freed record. Both are copied first.
- **traits: `bhv_personality_profile_blend` over one of its inputs** — `blend(&a, &a, &b, t)`, which its comment
  allows, leaked a's old name and description; they are given back now.
- **mood: a history whose capacity is 0** — `bhv_mood_history_record` divided by the ring's size 0 (SIGFPE); it now
  keeps one, as 2.1.0's `capacity.max(1)`.
- **store: a value with an enum field past its enum** — such a field writes nothing and counts -1 (the port's
  convention for no member), so `_bhv_ps_save` stored a document one byte short per field and reported success. The
  save now judges the document whole by the builder and refuses it, `BHV_ERR_STORAGE` ("a field holds no variant of
  its enum"), unsaved.
- Each fix has a regression test that fails on 3.1.1's code (relationship, mood, proximity, preference, traits and
  patra_store suites, both tiers).
- **json: the arena's ceiling** — a document whose tree outgrew a try at 96 times its text got a try at 192 times,
  past the stated ceiling of 128 times plus 64 KiB; the last try is now clamped to it (`_bhv_json_arena_next`). No
  tree measured needs more than 88 times, so no read changes.

### Changed
- Documented contracts Rust's borrow rules enforce: a hit `bhv_proximity_system_evaluate` lends is read only (ADR 009
  row 3: clone it to change or keep it); `bhv_proximity_system_add_rule`'s rule, `add_active_cause`'s emotions and
  `bhv_sentiment_monitor_feed`'s bytes may not lie in what the call grows.
- `state.md`'s Source, Tests, Dependencies and Consumers sections describe 3.1.1, not M0; the architecture overview
  names jantu 2.1.0.
- The threat model says what is enforced: a JSON read's memory (the rewritten text and an arena of up to 128 times
  it, released at return; no size bound below 2^29 − 1 bytes), values and caps held on read only where 2.1.0's
  readers sanitize (mood vector, memory bank, history, preference, activation and belief stores), and a document's
  relationship values, causes and strategies read as written, as in 2.1.0.
- Tests pin three invariants that golden rows do not hold: `compose_system_prompt`'s all-Balanced test, intuition's
  source order, actr's inline spreading (ai, intuition and actr suites, both tiers).
- `tests/belief.bcyr` times each of `bench_system`'s rows in its own loop: seven tests per call were timed with the
  shortest rows (`belief/cosmic_understanding`, `belief_emotion/classify_emotion`).
- **The bench record re-recorded after the audit, its f64 column filled** (docs/benchmarks-rust-v-cyrius.md): every
  Cyrius figure, both tiers, the minimum of three runs pinned to one CPU of a quiet host (load 1.6–2.1); 181 rows
  changed, patra_store's disk-bound rows kept. Shared modules (archetype, presets) have one figure, marked "shared" in
  the f64 column.

### Performance
- **owned, json: copies a word at a time** — record pushes, array growth, the arena, the stable sort's last pass and the
  JSON arena's realloc used the stdlib's byte-at-a-time `memcpy`; they use `_bhv_copy_bytes` / `_bhv_copy_words`.
- **mathx: the cast shims `#inline`** — `_bhv_widen` (now one `return`), `_bhv_narrow` and the f64 tier's identity
  twins.
- Interleaved A/B against 518d5c5, five rounds, medians (x86_64 ELF): `owned/push_1000` 80.3 → 40.1 µs (−50%),
  `relationship/record_interaction` 292 → 217 ns (−26%), `sentiment/keyword_dense` 2,410 → 1,913 ns (−21%),
  `ai/build_personality_metadata` 962 → 783 ns (−19%), `preference/top_preferences` 2,265 → 1,949 ns (−14%, both
  tiers), `belief/reinforce_100` 56.0 → 49.9 µs (−11%; f64 −12%), other sentiment rows −6 to −9%; each faster in every
  round. f64 `mood/damped_step` 44 → 51 ns (+16%), which calls neither: a code-placement effect
  (docs/benchmarks-rust-v-cyrius.md). Every parity row is unchanged.
- **belief, actr, preference: scans read the array once** — each record of a scan cost three calls (the accessor and
  two address helpers); the scans now step a typed pointer from the array's address, the finds test a valid tag's
  length first, and the activation scans read the decay and half-life once. Interleaved A/B against d9a519c, seven
  rounds, medians, a loaded host (ratios only): `belief/beliefs_of_kind_iterate` −73% (f64 −77%),
  `belief_emotion/shadow_beliefs_query` −61% (−69%), `belief/coherence_256` −54% (−49%), `actr/rehearse_100` −23%
  (−36%), `belief/reinforce_100` −12% (−23%), `preference/top_preferences` −13% (−20%); no row slower. Every parity
  row is unchanged.
- **owned: the stable sort compares in its merge** — each comparison was two calls; the same rule is written inline
  (tests/owned.tcyr holds it to a stable insertion sort over 400 arrays of NaN, ±0, ±∞ and ties). **mood:
  `apply_decay` reads the causes once** for its six emotions. Interleaved A/B against 1353849, seven rounds, a loaded
  host: `owned/sort_64` −30% (faster in 7 of 7 rounds), `preference/top_preferences` −14% (7 of 7; f64 −15%, 6 of 7),
  `salience/filter_100` −4% (f64 −9%; 7 of 7 each), `mood/apply_decay` −12% (7 of 7; f64 −8%, 4 of 7, not
  established). Every parity row is unchanged.
- **types, mood, salience, flow, appraisal: no clamp call where none is needed** — `bhv_mood_vector_set`,
  `sanitize_dim`, contagion's and salience's clamps write `_bhv_clamp`'s two comparisons in place;
  `bhv_normalized01_new` and `bhv_balanced11_new` return a value in range first; flow's and appraisal's `clamp_or`
  sites call only for a value out of range or a NaN. **traits: `compatibility` in one loop.** Interleaved A/B against
  578a368 on a loaded host, the rows that moved one way in most rounds: `types/balanced11_new` −50% (f64 −39%),
  `types/normalized01_new` −33% (−39%), `personality/compatibility` −44% (−45%), `salience/classify` −29% (−26%),
  `flow/check_conditions` −14% (−27%), `mood/contagion` −13% (−16%), `mood/nudge` −20% (−3%). Some untouched mood rows
  ran a few ns slower (`mood/deviation` +11%), a code-placement effect (docs/benchmarks-rust-v-cyrius.md). Every parity
  row is unchanged.
- **json, presets, affective: known text and the ring walked once** — `_bhv_name_at` scans past each name in place
  (a `strlen` call per name before); a preset's identity texts, generated UTF-8, are copied without the lossy
  reading's check (tests/presets.tcyr checks each); `compute_affective_metrics` walks the history ring with a wrapping
  slot. Interleaved A/B against d4169b0, two runs of seven rounds: `zodiac/sign_profile` −33 to −35% (both tiers),
  `presets/get_preset` −15 to −18%, `affective/compute_metrics_50` −8 to −13% (f64 −10%), `preset_full_prompt` −7 to
  −9%; each faster in six or seven rounds of each run. Every parity row is unchanged.

## [3.1.1] — 2026-12-13

Probe P6 on the library: all 163 of P6's long sessions (mood decay and its stalls, damping, the rhythms, circadian,
energy, stress, flow, relationship, growth, preference, belief and secureyeoman's `signal_tick`) run on both tiers on
x86_64 Linux, x86_64 Windows and aarch64 Linux, and every value at every frame is the model's binary32 and binary64
value, bit for bit. ADR 012's "What f32 costs" and `docs/guides/precision.md` therefore give the library's figures, no
longer a model's. No library code changed: 3.1.1 computes the same bits as 3.1.0.

### Added
- **release: 3.1.1** (2026-12-13) — `VERSION` 3.1.1; `docs/guides/precision.md`, ADR 012, port-parity.md §14.13, the
  roadmap and the plan give P6's figures as measured on the library, and name the probe's two copies of code the
  library runs inline (damping's sub-step plan, flow's effective thresholds), which P6-05 and P6-10.03 read alone.
- **probe P6's library half, bite 1** (2026-12-13) — `scripts/probes/p6_drift.cyr` (its tier part
  `p6_drift_mod.cyr`, twinned by `gen_f64.py --file`) runs P6-01 to P6-05 (`apply_decay`'s factor and lost limits,
  decay to the stall, the mood and damping sessions, the sub-step plans) on the library's f32 and f64 tiers, and its
  reference `scripts/probes/p6_drift.py` prints the B32 and B64 tokens of P6's record: every value at every frame is
  the model's, bit for bit, in 142 quick lines on x86_64 ELF, aarch64 and PE (the gate) and 250 under `-D P6_ALL` (by
  hand, on the three). P6's model prints B-only tokens where its lines held only error figures (P6-01's f64 factor and window
  hashes, P6-02's f64 state, P6-05's per-tier plan hashes, P6-11's learned valences); the re-record added tokens to
  145 of 493 lines and changed none. Damping's sub-step plan stays inline in `step` (a helper cost `mood/damped_step`
  6 ns of about 50, measured in interleaved A/B rounds); the probe reads a copy built from the library's primitives,
  and P6-04's sessions hold it to `step`.
- **probe P6's library half, bite 2** (2026-12-13) — P6-06 to P6-09 and P6-10.01 on the library: the rhythms and
  `apply_rhythms` fed back, circadian alertness and its modifiers over every chronotype and UTC offset, energy and stress
  ticks, flow's entry tick per build rate. 158 quick lines on the three targets, 283 under `-D P6_ALL`, every one the
  model's B32 and B64. No library change.
- **probe P6's library half, bite 3** (2026-12-13) — the rest: P6-10.02 and .03 (each threshold test at its threshold,
  each clamp and fallback past its bounds), P6-11 (relationship decay, growth against its threshold, preference decay
  and learning, belief conviction) and P6-12 (secureyeoman's `signal_tick` with sentiment bursts). All 163 of P6's
  cases now run on the library: 170 quick lines on the three targets, 305 under `-D P6_ALL`, every one the model's B32
  and B64. Flow's effective thresholds, inline in `check_conditions`, are a probe copy beside damping's plan. No
  library change.

### Fixed
- **CI**: the gate job's limit was 30 minutes, and the f64 tier (3.1.0) made the gate take about 45 on the runner, so
  CI cancelled it in `cyrius audit` with every step until then passing. The limit is 90 minutes (in the 3.1.0 tag's
  commit, `d493892`, after its section was written).

## [3.1.0] — 2026-12-12

The f64 tier (M12; ADR 012): every module again at binary64, generated from the f32 source by `scripts/gen_f64.py`,
the same formulas in the same order with every operation and transcendental correctly rounded at binary64. Names are
`bhv64_*`, `Bhv64*` and `BHV64_*`; enum members, error codes and integer constants are shared, and an f64 function
returns a typed `f64`. The f32 tier is unchanged: every f32 golden file is 3.0.0's, byte for byte. Take
`dist/bhava-f64.cyr` for the f64 tier, `dist/bhava-dual.cyr` for both in one program; each bundle has its f64 twin
(`dist/bhava-<feature>64.cyr`, `-store64`, `-full64`). `docs/guides/precision.md` says which tier to take.

At release: 165,427 f64 golden rows (35 core modules and 7 bridges) beside the f32 tier's 338,582, every one at 0 ulp on
x86_64 Linux, x86_64 Windows and aarch64 Linux; coverage 1,982 of 1,982 functions. Open for 3.1.x: probe P6's library
half, whose long-session figures are still its model's.

### Added
- **release: M12 part 4** (2026-12-12) — `VERSION` 3.1.0; `scripts/oracle/f2_tiers.py`, class F (2): the two tiers'
  golden rows paired on the same input values (74,823) and compared, measured and never gated (its self-test in the
  gate); `docs/guides/precision.md`, written from it and from probe P6's model figures (which tier to take, what moves,
  the f32 tier's drift and the f64 tier's decimal-tie flips); the README's and the migration guide's 3.1.0 sections.
- **port: M12 part 3d, the f64 bridges; the f64 corpus complete** (2026-12-12) — the bridge harness is split as the
  core one was (`tests/parity_bridges_shared.cyr`, `tests/parity_bridges_tier.cyr`, the f32 driver, its output
  unchanged), and `gen_f64.py` writes its f64 twin (`tests/f64/parity_bridges_tier.cyr`, `tests/f64/parity_bridges.tcyr`,
  which takes jantu's and sharira's f64 bundles). The seven bridge builders read `TIER`: 45,129 f64 bridge rows at 0
  ulp, compat on jantu 2.1.0's f64 tier and physiology on sharira's. `trait_reliability`, one function for both tiers
  on bodh's binary32 item matrix, keeps binary32 items in its f64 rows, and its dispatcher arm is in the shared file.
  The model of bodh's Yerkes–Dodson divides as IEEE does where a subnormal spread's square underflows. The f64 corpus
  is complete: 165,427 rows, every f32 golden file and the class F (1) report unchanged.
- **port: M12 part 3c, the f64 rows of every core tier module** (2026-12-12) — the builders of M4 (archetype, spirit,
  presets, sentiment, monitor, ai), M5 (relationship to display_rules), M6 (energy to signal_tick), M7 and M8 (belief,
  intuition, aesthetic, zodiac) read `TIER`: all 35 tier modules of `[lib]` have `tests/golden/f64/` rows, 120,298 at
  0 ulp. Two conversions beyond the mechanical: f32's epsilon, written as its bit pattern in five models, is
  `TIER.eps`, and secureyeoman's JavaScript-rewritten documents (P4) are built from binary32 values in every tier,
  since 2.x wrote them, while each tier reads them at its own width. Every f32 golden file is unchanged, and so is the
  class F (1) report.
- **port: M12 part 3b, the f64 rows of traits and mood** (2026-12-12) — gen.py's tier switch: a module-level `TIER`
  (binary32 by default, so the f32 rows and libm_model's hooks are unchanged) that `at_tier(T64)` sets while a module's
  f64 rows are built, and `Tier.eps`, `Tier.lit` and `Tier.json_text` for the f32/f64 epsilon, a literal at the tier's
  width and serde_json's text. The traits and mood builders read `TIER` where they read binary32 (the f64 islands keep
  binary64), their JSON readers take numbers at the tier's width, and the memory bank orders by the tier's
  `total_cmp`. `tests/golden/f64/traits.tsv` (18,522 rows) and `mood.tsv` (24,193) replay at 0 ulp: 47,041 f64 rows in
  all. The dispatchers' direct tests of a `g` input go through `_par_kind_g` (the twin's `_par_kind_f`). Every f32
  golden file is unchanged, byte for byte.
- **port: M12 part 3a, the f64 tier's golden rows begin** (2026-12-12) — the parity harness is split (jantu 2.1.0's
  form): `tests/parity_shared.cyr` holds the shared files' dispatchers and the hooks, `tests/parity_tier.cyr` the tier
  modules' dispatchers under the f32 conventions, and `tests/parity.tcyr` is the f32 driver, its output unchanged line
  for line. `gen_f64.py` transforms the dispatchers into `tests/f64/parity_tier.cyr` (`_par_got_g` → `_par_got_f`,
  `_par_sig` → `_par_sig64`, which reads each `g` kind as `f`) and writes the f64 driver `tests/f64/parity.tcyr`, which
  replays `f64/<module>` rows. gen.py's `MODULES64` writes `tests/golden/f64/<module>.tsv`, listed in `modules.txt` as
  `f64/<module>`: types at binary64 and curves (an f64 island: the same rows), 4,326 rows at 0 ulp. The ucd sweep's
  64 KiB scratch is allocated on first use, so the f64 harness stays under the static-data advisory. The other tier
  modules' builders take the tier in M12's next bites.
- **port: M12 part 2, the f64 tier's bundles** (2026-12-12) — `gen_f64.py` writes the f64 bundles into `cyrius.cyml`
  after a GENERATED line, and `--check` (and a new self-test case) requires them current: `[lib.f64]`, `[lib.dual]`,
  and an `<name>64` twin of every other bundle (the seven bridges, `[lib.store64]`, `[lib.full64]`; ADR 012 Decision
  8, the store and full twins pending the maintainer's confirmation). `dist/bhava-f64.cyr`, `-dual`, `-instinct64` …
  `-full64`: the gate builds and runs each on the three targets, warning-free, with no static-data advisory. jantu's
  and sharira's f64 bundles are vendored as dependencies of their own, `[deps.jantu64]` and `[deps.sharira64]`, under
  the features `instinct64` and `physiology64` (one sibling's two bundles may never meet in a build), and the gate's
  f32 builds leave those out. compat's and physiology's twins, deferred at part 1, are generated: all 42 tier modules
  have theirs. `gen_f64.py --build` compiles all seven f64 bridges; probe P9's manifest check holds the f64 features.
  `scripts/p12_names.py` finds a bundle vendored as `lib/<dependency>_<file>`, and checks the names of each tier's
  program apart (a sibling's two bundles never meet in one): 0 conflicts in either, 28 bundle pairs each.
- **port: M12 part 1, the f64 tier's twins** (2026-12-12) — `scripts/gen_f64.py .` writes the f64 tier: 40 module
  twins in `src/f64/` and their 40 suites, 35 benches and 1 fuzz harness in `tests/f64/`, all generated, never edited.
  Every transformed suite passes warning-free, as do the benches and the fuzz harness, which `cyrius test`, `bench` and
  `fuzz` now run beside the f32 tier's (78 benches, 4 fuzz harnesses; coverage 1,918 of 1,954 functions). `--check`
  requires every tier module's twin but `TWINS_DEFERRED`'s: compat (jantu's f64 tier ships from jantu 2.1.0) and
  physiology (sharira's f64 bundle is vendored with the f64 bridge bundles, since an optional dependency's every module
  enters every build of its feature). A twin suite's include of a two-tier sibling is rewritten to its f64 bundle. The
  gate lints `src/f64/patra_store.cyr` behind `src/f64/store.cyr`, as it lints the f32 store behind its trait. The
  f64 tier's golden rows, its bundles and the release are M12's later parts.

### Fixed
- **CI**: the gate failed on GitHub's runner since its `ubuntu-latest` image moved to Ubuntu 26.04, whose wine is 10.0:
  probe P8's PE pins, recorded under wine 11.23, expect a `LOCK_UN` to answer 0, and every wine before 11.12 answers
  -13 (wineserver gave STATUS_FILE_LOCK_CONFLICT for an unlock of a range not held until wine commit 93939c06, Wine bug
  59711). The locks are released all the same, and patra reads no unlock's result, so the store is unaffected.
  `scripts/probes/p8_targets.wine-before-11.12` holds P8-07.06, .08, .09 and .11 as that wine prints them, measured
  under Ubuntu 26.04's wine 10.0 in a container, and `scripts/probes/run.sh` uses those lines in place of the PE
  reference's when the installed wine is older than 11.12, checking every line against that reference on every host.

### Changed
- **jantu** 2.0.2 → 2.1.0 (its f64 tier; the f32 bundle differs only in its version line).

## [3.0.0] — 2026-12-11

bhava ported to Cyrius: the f32 tier, with 2.1.0's types. It computes what 2.1.0 computes, from the same formulas in
the same order, every result checked against its accurate value (ADR 008), and reads and writes 2.1.0's JSON byte for
byte. 2.1.0 stays on crates.io as the final Rust release (`bhava = "2"`). 3.1.0 adds the f64 tier.

At release: 338,582 golden rows exact on x86_64 Linux, x86_64 Windows and aarch64 Linux; the Rust test ledger at
1,487 (1,479 ported, 8 attributed); surface parity with no unexplained gap; 170 benchmarks (168 twinned, 2
attributed); every function run by the suites; every reader of untrusted input fuzzed. Class F (1), 2.1.0's bits
against the reference, is in ADR 012: where 3.0.0 differs from 2.1.0, it is by one unit in the last place of a
transcendental's result, 3.0.0's correctly rounded, and the same on every target.

### Breaking

The language changed, so every call changed. [`docs/guides/migration-3.0.md`](docs/guides/migration-3.0.md) maps
them:
- **Depending on bhava**: a `[deps.bhava]` entry in `cyrius.cyml` with `dist/bhava.cyr`; each Cargo feature
  beyond the defaults, `presets` and `ai` is a bundle (`dist/bhava-<feature>.cyr`), `tracing` is `-D BHV_TRACING`.
- **Names**: `bhv_<type>_<method>(&value, …)`, `Bhv*` types, `BHV_*` enum members and `BHV_ERR_*` codes (D4).
- **Values**: written into memory the caller owns; an f32 result returned as its bits in an `i64`; text in as a pointer
  and a length, out through a string builder; owned values freed with `_drop`.
- **Storage**: `SqliteStore` is `BhvPatraStore` on patra, behind `trait BhvStore`. A 2.x `.db` is migrated once with
  `scripts/migrate_sqlite_v2.py` and `bhv_patra_store_import`. `open_in_memory` and the busy timeout are not carried.
- **Not carried**: the deprecated `apply_environment` and `apply_brain_state` (use `environment_adjusted` /
  `brain_adjusted`), `BhavaError::Network`, `trait DecayCurve`, and the `Debug`, `Hash`, `Send` and `Sync` derives.
- **Behavior**: ADR 009 lists every divergence; the observable ones are in the migration guide's table (the
  aggregation method's members, the zero-sign rules of `min`, `max` and `clamp`, the stricter JSON reader).

### Added
- **release: M11's last part** (2026-12-11) — `VERSION` 3.0.0; the class F (1) report in ADR 012; SECURITY.md and
  `docs/development/threat-model.md` for the Cyrius library; the roadmap's 3.0.0 criteria checked against the gate.
  The fuzz harnesses gain the six readers they did not name: TraitGroup, TraitLevel, Balanced11 and ExponentialDecay
  in `tests/bhava.fcyr` (120 readers, each required to accept some input), TimeContext and SimulationClock in
  `tests/bridges.fcyr` (on raw bytes, where TimeContext was only read back from its own text).
- **docs: M11 part 2, the documentation for Cyrius** (2026-12-11) — `docs/guides/migration-3.0.md`, from 2.x to
  3.0: depending on bhava, the features as bundles, the names (D4), the calling conventions (out-pointers, f32 results
  as bits in an `i64`, text through builders, `Result` pairs), errors, ownership, time, JSON, the store and the `.db`
  migration, the behavior ADR 009 changes, and what is not carried. README.md, `docs/guides/usage.md` and
  `docs/architecture/overview.md` rewritten for the Cyrius library. `scripts/doc_samples.py` turns the README's quick
  start and the two guides' samples into three programs, which the gate builds warning-free with the store bundle and
  runs to exit 0 (the migration guide's import on the 2.x export fixture).
- **port: M11 part 1, the example and the last bench twins** (2026-12-11) — `docs/examples/npc_personality.cyr`,
  2.1.0's `examples/npc_personality.rs` on the core bundle, and `docs/examples/npc_personality.expected`, what it
  prints, which gen.py writes from its models (the agnos preset's prompts, a stimulated mood, a sentence's sentiment).
  The gate builds the example on the three targets and holds each run's output to the file, byte for byte. The
  `serde` group's last four twins (`tests/mood.bcyr`): 1,457, 4,726, 2,869 and 13,530 ns, against 2.1.0's 123, 180,
  585 and 628, so all 170 benches are twinned (168) or attributed (2).
- **port: M10's last part, `[lib.full]`; M10 done** (2026-12-11) — `[lib.full]` (`dist/bhava-full.cyr`, the Rust
  feature `full`): [lib]'s files, then `[lib.store]`'s and the seven bridges', in one bundle a program includes after
  the siblings' and patra's. `gen_f64.py --check` holds its list to the other bundles' in order. The gate builds and
  runs it with every feature on the three targets, the one build allowed the static-data advisory, which it does not
  print (751,568 bytes on x86_64 ELF). The milestone's sweeps pass: `-D P5_ALL` equal to its 390-line reference on
  three targets, and `p6_drift.py --check --all` (493 lines of 163 cases as recorded). Every one of 2.1.0's 1,487 tests
  is ported (1,479) or attributed (8).
- **port: M10 part 7b, class F (3)** (2026-12-11) — `scripts/oracle/f3_neuroscience.py` measures what mastishk's move
  from binary32 (1.3.0, which 2.1.0 built) to binary64 (2.0.2) does to the neuroscience bridge (ADR 009 row 24). Over
  20,026 states, 11 of the effect's 28 fields can differ, and bhava's 14 outputs differ in 27,091 of 280,364 by at most
  1.19e-07, with no output clamped by one release and not the other. Its binary64 model agrees with mastishk 2.0.2's
  own 252 rows of the methods it transcribes. The gate holds the report to its record
  (`scripts/oracle/f3_neuroscience.expected`); the values are measured, never gated (`port-parity.md` §14.15).
- **port: M10 part 7, the neuroscience bridge** (2026-12-11) — `src/neuroscience.cyr`, the bundle
  `[lib.neuroscience]` (`dist/bhava-neuroscience.cyr`, feature `neuroscience`): 2.1.0's eight functions from mastishk
  2.0.2's `MskBrainMoodEffect` to bhava's mood, stress, energy, flow, growth, regulation and salience,
  `bhv_mood_from_brain` to `bhv_brain_adjusted`, bhava's binary64 arithmetic narrowed once as 2.1.0 narrows it. The
  deprecated `apply_brain_state` is not carried (ADR 009 row 29): its two tests, its doc example and its bench are
  attributed there. 11,206 rows (338,582 in all). 20 unit tests and 7 doc examples (1,479 ported, 8 attributed), and
  five bench twins: 81, 22, 34, 21 and 241 ns, against 2.1.0's 9.84, 3.01, 3.91, 3.04 and 46.4. Its f64 twin compiles
  in `gen_f64.py --build` and its suite's passes. The class F (3) measurement of mastishk 1.3.0's binary32 effects
  against 2.0.2's (ADR 009 row 24) is part 7b's.
- **port: M10 part 6, the atomic_time bridge** (2026-12-11) — `src/atomic_time.cyr`, the bundle `[lib.atomic_time]`
  (`dist/bhava-atomic_time.cyr`, feature `atomic_time`): 2.1.0's eleven functions from tanmatra 2.1.0's time contexts
  to bhava's time-dependent modules, `bhv_simulation_seconds` to `bhv_delta_hours`, binary64 throughout, and JSON both
  ways for tanmatra's `TmTimeContext` and `TmSimulationClock`, which tanmatra does not ship (ADR 009 row 27). 6,189
  rows (327,376 in all). 21 unit tests and 4 doc examples (1,452 ported), and the four bench twins: 7, 25, 12 and
  21 ns, against 2.1.0's 0.52, 4.35, 2.39 and 4.71. Its f64 twin compiles in `gen_f64.py --build` and its suite's
  passes.
- **port: M10 part 5, the microbiology bridge** (2026-12-11) — `src/microbiology.cyr`, the bundle
  `[lib.microbiology]` (`dist/bhava-microbiology.cyr`, feature `microbiology`): 2.1.0's ten functions from jivanu
  2.0.3's microbes and immunity to bhava's moods, energy and cognition, `bhv_sickness_mood` to `bhv_drug_sedation`,
  each with 2.1.0's fallback where jivanu refuses. 4,365 rows (321,187 in all); jivanu's own 1,033 recorded rows of
  the four formulas it is called for agree with the model, and its class-C rows are measured against glibc by
  `libm_model.py --report` (jivanu 1.1.0 took its `pow` from std). 23 unit tests and 10 doc examples (1,427 ported),
  and the four bench twins: 45, 86, 199 and 69 ns, against 2.1.0's 2.59, 10.2, 18.3 and 7.55. Its f64 twin compiles in
  `gen_f64.py --build` and its suite's passes.
- **port: M10 part 4, the physiology bridge** (2026-12-11) — `src/physiology.cyr`, the bundle `[lib.physiology]`
  (`dist/bhava-physiology.cyr`, feature `physiology`): 2.1.0's eleven functions from sharira 2.1.2's body to bhava's
  moods, stress and energy, `bhv_mood_from_fatigue` to `bhv_arousal_from_heart_rate`. Most of it is bhava's own
  binary32 arithmetic on correctly rounded `exp` and `ln`; the metabolic load is sharira's `shar_body_mass_to_bmr`.
  6,434 rows (316,822 in all); its class-C rows are measured against glibc by `libm_model.py --report`, as energy's
  and environment's are. 31 unit tests and 11 doc examples (1,394 ported), and the four bench twins: 36, 35, 66 and
  137 ns, against 2.1.0's 3.10, 3.92, 3.61 and 15.5. The generated f64 twin and its suite pass on sharira 2.1.2's own
  f64 tier.
- **port: M10 part 3, the sociology bridge** (2026-12-11) — `src/sociology.cyr` and `src/sociology_shared.cyr`, the
  bundle `[lib.sociology]` (`dist/bhava-sociology.cyr`, feature `sociology`): 2.1.0's fourteen functions on sangha
  2.0.2, `bhv_hatfield_mood_delta` to `bhv_shapley_values`, each with 2.1.0's fallback where sangha refuses. An
  adjacency is sangha's `SngAdjacency`, built once by the caller (ADR 009 row 25); `bhv_wisdom_of_crowds` takes a
  `BHV_AGGREGATION_*` member, and an integer that is no member gives the mean (row 11). Two new rows: counts of 2^63 or
  more keep 2.1.0's answers, which sangha 2.0.2 refuses (ADR 009 row 40), and a pair listed twice is a link by its
  first listing's weight (row 41). 5,039 rows (310,388 in all); of sangha's own recorded rows for these formulas,
  2,553 agree with the model and 6 differ only where 2.1.0 clamps an infinity before calling sangha. 31 unit tests
  and 12 doc examples (1,352 ported), and the four bench twins: 1,406, 447, 1,761 and 53 ns against 2.1.0's 354, 164,
  406 and 5.62.
- **port: M10 part 2, the psychology bridge** (2026-12-11) — `src/psychology.cyr` and `src/psychology_shared.cyr`, the
  bundle `[lib.psychology]` (`dist/bhava-psychology.cyr`, feature `psychology`): 2.1.0's fourteen functions on bodh
  2.0.2, `bhv_affect_from_mood` to `bhv_attribution_type`, each with 2.1.0's answer where bodh refuses its arguments.
  `bhv_trait_reliability` takes bodh's flat matrix of binary32 scores, one form for both tiers (ADR 009 row 26, ADR 012
  Decision 7). 6,732 rows (305,349 in all); 18,642 of bodh's own recorded rows of these formulas agree with the model.
  32 unit tests and 14 doc examples (1,309 ported), and the four bench twins: 32, 67, 402 and 31 ns, against 2.1.0's
  4.18, 18.1, 211 and 5.31. `gen_f64.py --build` now compiles the f64 twin of each bridge whose sibling is binary64
  alone, with that sibling's bundle.
- **port: M10 part 1, the instinct bridge** (2026-12-11) — `src/compat.cyr`, the first bridge-only bundle
  `[lib.instinct]` (`dist/bhava-instinct.cyr`, feature `instinct`): 2.1.0's fifteen functions from jantu 2.0.2's
  animal instincts to bhava's moods, stress, energy and traits, `bhv_mood_from_threat_response` to
  `bhv_mood_from_signal`, and `BhvTraitSeeds` with its JSON both ways. 5,164 rows (298,617 in all), a NaN priority at
  every place among them (ADR 009 row 36); jantu's own 1,859 recorded rows of these functions agree with the model. 48
  unit tests and 15 doc examples (1,263 ported). What every later bridge uses lands with it: `tests/parity_bridges.tcyr`,
  a second parity harness with the siblings' bundles; `tests/bridges.fcyr`, a fuzz harness that hands each bridge
  records of any bits; the gate builds and runs each shipped bundle as a consumer takes it, on the three targets; and
  `gen_f64.py` reads the siblings' signatures and renames jantu's and sharira's names for the f64 tier, settling ADR 012
  Decision 7 (the generated twin passes the suite on jantu's unreleased f64 sources).
- **port: M9, storage; M9 done** (2026-12-11) — `src/store.cyr`: `trait BhvStore`, 2.1.0's 14 members, each returning a
  code, so that nothing found is never taken for a failure, and any backend can implement it. `src/store_shared.cyr`:
  what an id is (at most 255 bytes of UTF-8 without a NUL; `BHV_ERR_INVALID_ID`, new) and the list of ids.
  `src/patra_store_shared.cyr` and `src/patra_store.cyr`, the new bundle `[lib.store]` (`dist/bhava-store.cyr`, feature
  `store`): `BhvPatraStore` on patra 1.16.6, in place of 2.1.0's SQLite store, every write one transaction, each thread
  with its own store on the file. `scripts/migrate_sqlite_v2.py` exports a 2.x `.db`, read-only, and
  `bhv_patra_store_import` takes the export whole or not at all. `docs/examples/store.cyr` is a consumer of the shipped
  bundles, and the gate builds and runs it on the three targets. 16 of storage.rs's 17 unit tests and integration.rs's
  trait test (1,200 ported); `test_busy_timeout_set` is attributed to ADR 009 row 22. The export's reader has a fuzz
  harness; 7 Cyrius-only benches, since 2.1.0 has none of its storage. ADR 013's decision 9 (no busy timeout, no
  in-memory store) is accepted, and its "As built" settles what it left open. Found on the way: at patra 1.16.6 an
  append after a refused import could answer success and be lost; bhava stands in for patra 1.17.1's fix (L39).
  Fixed after the commit: the suite let patra log two refused opens with their times, which no two targets' logs share,
  so the gate could not pass; it quiets patra there, and the gate leaves wine's own notes out of its comparison.
- **port: M8, zodiac; M8 done** (2026-12-11) — `src/zodiac_shared.cyr`: `BHV_ZODIAC_SIGN_*`, `BHV_ELEMENT_*`,
  `BHV_MODALITY_*`, `BHV_PLANET_*`, `BHV_ASPECT_KIND_*`, `bhv_sign_element`, `bhv_sign_modality`, `bhv_sign_profile` and
  `BhvNatalChart`, its fourteen placements packed in one word. `src/zodiac_data.cyr`, generated from the new recorded
  fact `rustsrc.zodiac_tables`: each sign's traits and what Venus gives a spirit. `src/zodiac.cyr`: `BhvAspect`,
  `bhv_detect_aspects`, `bhv_apply_aspects`, `BhvManifestedProfile` and `bhv_natal_chart_manifest`, which sets twelve
  modules' parts of an agent from a chart. Display and JSON both ways for every type; a manifested profile has a clone
  and a drop, and nothing is kept when an allocation fails. 3,771 rows (293,452 in all), among them 881 charts
  manifested, every sign in every planet alone, and 900 lists of aspects applied. 93 unit tests and 3 doc examples
  (1,183 ported); the fuzz harness guards 116 readers and takes one manifested profile in eight through its JSON and
  back; 6 bench twins. `PersonalityProfile`, `Spirit`, `EnergyState`, `StressState`, `EqProfile` and `FlowState` now
  read themselves from a node, so that a profile holds them, and `layout.py` writes a long offset in steps.
- **port: M7 part 2, intuition and aesthetic; M7 done** (2026-12-11) — `src/intuition_shared.cyr`:
  `BHV_SIGNAL_SOURCE_*`, `BHV_KNOWING_LAYER_*`. `src/intuition.cyr`: the six inputs (`BhvActivationSignals` to
  `BhvAestheticSignals`, a push for each and `bhv_signals_*` for what they share), `BhvIntuitionProfile`,
  `BhvIntuitiveSignal`, `bhv_synthesize_intuition`, which fills the caller's records with signals whose tags the inputs
  lend, and takes a tag's place from a table of the tags met, so equal strengths come out in the order the tags first
  came (ADR 009 row 13); `bhv_active_layer`, `bhv_shadow_belief_signals` and `bhv_should_override_reasoning`.
  `src/aesthetic_shared.cyr`: `BHV_AESTHETIC_DIMENSION_*` and the tags. `src/aesthetic.cyr`: `BhvAestheticExposure`,
  `BhvAestheticProfile` (`record_exposure`, `decay`, `preference`), `bhv_crystallize_beliefs`, the trait pressure, the
  mood shift and the intuition signal. Display and JSON both ways for every type. 9,783 rows (289,681 in all): 1,500
  syntheses with ties and repeated sources, 420 sessions of exposures, decays and crystallizations. 64 unit tests (1,087
  ported); the fuzz harness guards 108 readers; 9 bench twins. M7's three modules, 140 tests and 21 benches are all
  ported. Fixed in the tests: `tests/display_rules.tcyr` (M5 part 6) compared two moods made apart on the real clock and
  so failed now and then on a slow target; it compares a mood with its copy.
- **port: M7 part 1, belief** (2026-12-10) — `src/belief_shared.cyr`: `BHV_BELIEF_KIND_*`, `BHV_EMOTION_CATEGORY_*`,
  the keywords and what an emotion makes of a tag. `src/belief.cyr`: `BhvBelief`, `BhvBeliefSystem`
  (`reinforce_or_create`, with suppression or not, `challenge`, `decay`, `coherence`, `strongest_beliefs`,
  `beliefs_of_kind`), `BhvSelfModel`, `BhvWorldModel` and `BhvInsightEvent`; `bhv_apply_emotion_to_beliefs`,
  `bhv_shadow_beliefs`, the two understandings, `bhv_check_insight`, `bhv_belief_trait_pressure`, `bhv_appraisal_bias`
  and `bhv_identity_alignment`. Every record that owns text has a clone and a drop, and leaves itself unchanged when an
  allocation fails. Display and JSON both ways. 6,802 rows (279,898 in all), P6-11.11's conviction on the library among
  them; 76 unit tests (1,023 ported); the fuzz harness runs each input as feelings and guards 94 readers; 12 bench
  twins. The parity harness keeps a row's texts in one buffer that each row starts again: on PE the stdlib's bump heap
  is 16 MiB, and past it each small `alloc` is a mapping of its own, so belief's rows never finished there.
- **port: M6 part 4, active_hours and environment; M6 done** (2026-12-10) — `src/active_hours.cyr`:
  `BhvActiveWindow`, `BhvActiveHoursSchedule` (`activation_at`, `is_active`, `is_dormant`, Display) and the four
  schedules. `src/environment_shared.cyr`: `BHV_WEATHER_CONDITION_*`. `src/environment.cyr`: `BhvEnvironment` (its six
  places, `heat_index`, `wind_chill`, `apparent_temperature`), `BhvEnvironmentalEffect`,
  `bhv_environmental_modifiers` and `bhv_environment_adjusted`. JSON both ways for every type. The deprecated
  `apply_environment` is not carried (ADR 009 row 29), so its two unit tests, its doc example and its bench are
  attributed to that row. 6,122 rows (273,096 in all), among them `signal_tick`: the mood, stress, energy, circadian and
  flow modules ticked together 360 times as secureyeoman ticks them, on P6-12.01's plan and equal to its binary32
  session in every value. 48 tests (947 ported); the fuzz harness guards 87 readers; 6 bench twins. M6's eight modules,
  195 unit tests, 5 doc examples and 20 benches are all ported or attributed.
- **port: M6 part 3, actr and preference** (2026-12-10) — `src/actr.cyr`: `BhvActivationEntry` (`base_level`,
  `recency_bonus`, `activation`), `BhvHebbianLink` and `BhvActivationStore` (`rehearse`, `strengthen_link`, `retrieve`,
  `retrieve_above`, `spread_activation`), all binary64 in both tiers. `src/preference.cyr`: `BhvPreferenceEntry`,
  `BhvPreferenceBias` and `BhvPreferenceStore` (`record_outcome`, `preference_for`, `get`, `decay`, `top_preferences`,
  `bottom_preferences`) and `bhv_bias_from_personality`. Both stores own their tags, leave themselves unchanged when an
  allocation fails, and have a clone, a drop and JSON both ways, as their entries do. 3,782 rows (266,974 in all),
  P6-11.06 and .07's fades on the library among them; 47 unit tests (899 ported); the fuzz harness steps a store read
  from each input and guards 82 readers; 4 bench twins. ADR 009 row 34's link bound is now 2.1.0's at every capacity.
- **port: M6 part 2, flow and salience** (2026-12-10) — `src/flow_shared.cyr`: `BHV_FLOW_PHASE_*` and
  `BhvFlowConditions`. `src/flow.cyr`: `BhvFlowState` (`check_conditions`, `tick`, `build_progress` and the modifiers),
  its settings checked where they are used, and `bhv_flow_from_personality`. `src/salience_shared.cyr`:
  `BHV_SALIENCE_LEVEL_*`. `src/salience.cyr`: `BhvSalienceScore`, `bhv_classify_salience`, `bhv_memory_salience`,
  `bhv_filter_salient`, which fills the caller's `BhvSalientMemory` records from the addresses a bank's
  `recall_congruent` writes, and `bhv_salience_weighted_mood`. Display and JSON both ways for every type. 5,022 rows
  (263,192 in all), P6-10.01's flow entries on the library among them; 54 unit tests (852 ported); the fuzz harness
  guards 76 readers; 3 bench twins.
- **port: M6 part 1, energy and circadian** (2026-12-10) — `src/energy_shared.cyr`: `BHV_ENERGY_LEVEL_*`.
  `src/energy.cyr`: `BhvEnergyState` (`tick`, `performance`, `level`, the readers, `apply_recovery_modifier`),
  `bhv_exertion_from_mood` and `bhv_energy_from_personality`. `src/circadian_shared.cyr`: `BHV_CHRONOTYPE_*`.
  `src/circadian.cyr`: `BhvCircadianRhythm` (`alertness`, `mood_modulation` and the two modifiers at a given time), the
  chronotypes' shifts and `bhv_circadian_from_personality`. Display and JSON both ways for every type. 6,130 rows
  (258,170 in all), among them every chronotype's alertness over 48 hours by the minute and P6-08's two sessions ticked
  on the library; 48 unit tests (798 ported); the fuzz harness guards 71 readers and ticks an energy state by each
  input's bytes; 6 bench twins. `libm_model.py` now measures a trajectory whose outputs are all floats as it does a
  class-C row: under glibc's model one row of these two files moves, by 1 ulp.
- **port: M5 part 6, eq and display_rules; M5 done** (2026-12-10) — `src/eq_shared.cyr`: `BHV_EQ_BRANCH_*`,
  `BHV_EQ_LEVEL_*`. `src/eq.cyr`: `BhvEqProfile` (`with_scores`, `get`, `set`, `overall`, `level`, the six bonuses),
  `bhv_eq_from_personality` and `bhv_compose_eq_prompt`. `src/display_rules_shared.cyr`: `BHV_DISPLAY_RULE_*`.
  `src/display_rules.cyr`: `BhvDisplayRule`, a kind plus fields with a constructor for each variant (ADR 009 row 6),
  `BhvCulturalContext`, `bhv_apply_display_rules`, `bhv_cultural_distortion` and the five preset contexts. Display and
  JSON both ways for every type. 5,008 rows (252,040 in all); 46 unit tests (750 ported); the fuzz harness runs each
  input as scores and as display rules and guards 67 readers; 4 bench twins. The distance between two moods, which
  2.1.0 writes three times, is one helper, `_bhv_mood_distance`. M5's 232 tests, 19 benches and twelve modules are all
  ported. Fixed in the tests: `tests/appraisal.tcyr` (M5 part 1) gave a builder's 24-byte header a local of 3 bytes,
  which wrote over its stack and passed by luck; the same slip in the parity harness crashed it on aarch64.
- **port: M5 part 5, proximity and reasoning** (2026-12-10) — `src/proximity_shared.cyr`: `BHV_FALLOFF_*`.
  `src/proximity.cyr`: `bhv_falloff_intensity`, `BhvProximityRule`, `BhvProximityHit` and `BhvProximitySystem`
  (`add_rule`, which takes the rule over, `evaluate`, `evaluate_many`, `remove_location`); the hits borrow their rules'
  tags and triggers, and a clone owns its own (ADR 009 row 3). `src/reasoning_shared.cyr`: `BHV_REASONING_STRATEGY_*`
  and `bhv_strategy_description`. `src/reasoning.cyr`: `bhv_select_reasoning_strategy`, `bhv_reasoning_scores` and
  `bhv_compose_reasoning_prompt`. JSON both ways for every type. 5,402 rows (247,032 in all); 36 unit tests (704
  ported); the fuzz harness runs each input as places and rules and guards 62 readers; 3 bench twins.
- **port: M5 part 4, microexpr and affective** (2026-12-10) — `src/microexpr.cyr`: `BhvMicroExpression`, the three
  detections (`bhv_detect_micro_expressions`, `_stressed`, `_personality`), which fill the caller's array of six records
  and return how many (ADR 009 row 3), `bhv_leak_vector`, `bhv_stress_leak_multiplier` and
  `bhv_micro_expression_susceptibility`. `src/affective.cyr`: `BhvAffectiveMetrics`, `bhv_compute_affective_metrics`
  over a `BhvMoodHistory` in place, `bhv_snapshot_complexity` and `bhv_snapshot_granularity`. JSON both ways for both
  types; nothing allocates. 5,036 rows (241,630 in all); 33 unit tests (668 ported), and the inertia of Kuppens et al.
  (2010) and Shannon's entropy in closed form; the fuzz harness runs each input as moods felt, shown and remembered and
  guards 57 readers; 4 bench twins. `affective/compute_metrics_50` 25,702 → 19,972 ns (−22%) since the history is
  walked once for all six dimensions' autocorrelations.
- **port: M5 part 3, growth and rhythm** (2026-12-10) — `src/growth.cyr`: `BhvGrowthLedger` (`with_params`,
  `apply_emotion`, `apply_pressure`, `get_pressure`, `decay`, `apply_growth`, `total_pressure`). `src/rhythm.cyr`:
  `BhvUltradianRhythm`, `BhvSeasonalRhythm`, `BhvBiorhythmCycle` and `BhvBiorhythmSet`, each with its `modulate` at a
  given time, `bhv_default_biorhythm` and `bhv_apply_rhythms` (0 for a rhythm left out). The clocks are binary64 in
  both tiers, each wave one correctly rounded sine or cosine (ADR 010, 012). JSON both ways for all five. 3,571 rows
  (236,594 in all), the drift study's growth and rhythm sessions (P6-06, P6-11) among them; 44 unit tests and 1 doc
  example (635 ported); the fuzz harness runs each input as a ledger's events and takes every rhythm it reads to a time
  of the input's, and guards 55 readers; 4 bench twins. `scripts/oracle/libm_model.py` measures the module's rows
  against glibc's (`MODULE_MODELS`), and takes class-C rows of several outputs; none of the 2,366 differs.
- **port: M5 part 2, stress and regulation** (2026-12-10) — `src/stress_shared.cyr`: `BHV_STRESS_LEVEL_*`.
  `src/stress.cyr`: `BhvStressState` (`tick`, the thresholds' tests, `level`, `negative_amplifier`,
  `regulation_effectiveness`, JSON both ways, the load read as `Normalized01` reads one) and
  `bhv_stress_from_personality`. `src/regulation_shared.cyr`: `BHV_REGULATION_STRATEGY_*`. `src/regulation.cyr`:
  `BhvRegulationStrategy`, a kind plus fields with a constructor for each variant (ADR 009 row 6), `BhvRegulatedMood`
  (`from_state`, `regulate`, the strategies by index, `suppression_gap`, `is_suppressing`, `clone`, `drop`) and
  `bhv_default_strategy`, JSON both ways. 1,922 rows (233,023 in all), P6-09.01's thousand ticks and the documents
  secureyeoman saves among them; 23 unit tests (590 ported); the fuzz harness runs each input as strategies and as
  ticks and guards 50 readers. 2.1.0 has no bench for either module; two Cyrius-only ones time them: `stress/tick`
  31 ns, and `regulation/regulate_at_cap` 1,160 → 90 ns (−92%) since a full history moves the strategies it keeps only
  when its block is half empty, where 2.1.0 moves them on every call.
- **port: M5 part 1, relationship and appraisal** (2026-12-10) — `src/relationship_shared.cyr`:
  `BHV_RELATIONSHIP_TYPE_*`. `src/relationship.cyr`: `BhvRelationship` (`interact`, `decay`, the signs) and
  `BhvRelationshipGraph` (`upsert`, which takes the relationship over, `get`, `record_interaction`, `remove`,
  `decay_all`, the averages, `reciprocity`, `reciprocity_ratio`, `trust_asymmetry`; `relationships_for`, `allies` and
  `rivals` write addresses into the caller's array and return the count: ADR 009 row 3). `src/appraisal_shared.cyr`:
  `BHV_APPRAISED_EMOTION_*`. `src/appraisal.cyr`: `BhvAppraisal` and its builders, `bhv_appraise` (the OCC model),
  `BhvAppraisalResult`, `bhv_apply_appraisal` and its `_at` form (ADR 009 row 17, closed). JSON both ways, `clone` and
  `drop` for each. 3,830 rows (231,101 in all), runs of calls on a graph and P6-11's decay to rest among them; 50 unit
  tests and 2 integration tests (567 ported); ten scenarios after Ortony, Clore & Collins (1988); the fuzz harness runs
  each input as calls on a graph and guards 46 readers; 4 bench twins.
- **port: M4 part 4, monitor and ai; M4 done** (2026-12-10) — `src/monitor.cyr`: `BhvSentimentMonitor` (`new`,
  `with_config`, `feed`, `flush`, `feed_and_apply`, `apply_to_mood`, `sentence_count`, results by index,
  `average_valence`, `summary`, `reset`, `clone`, `drop`, JSON both ways) and `BhvMonitorSummary`. `feed` and `flush`
  return how many results they added, the last of the monitor's own, where 2.1.0 returns copies; a call that runs out
  of memory leaves the monitor as it was; a chunk may end inside a char (ADR 009 row 15). `src/ai_shared.cyr`:
  `BhvAiConfig`, `BHV_INTERACTION_OUTCOME_*`. `src/ai.cyr`: `bhv_compose_system_prompt`,
  `bhv_apply_sentiment_feedback`, `bhv_feedback_from_outcome`, `BhvPersonalityMetadata`. The four functions that read
  the wall clock each gain an `_at` form, which carries their golden rows (ADR 009 row 17, decided). 1,165 rows (227,271
  in all), the monitor's streams the first trajectories (class T); 36 unit tests, 1 integration test and 1 doc example
  (515 ported); the fuzz harness cuts each input into streams and guards 40 readers; 8 bench twins. M4's 169 tests, 27
  benches and six modules are all ported.
- **port: M4 part 3, sentiment** (2026-12-10) — `src/sentiment.cyr`, a tier module: `BhvSentimentResult`,
  `BhvSentenceResult` and `BhvDocumentResult` (the three signs, `dominant_emotion`, `==`, `clone`, `drop`, JSON both
  ways) and `bhv_analyze`, `_with_config`, `bhv_analyze_sentences`, `_with_config`. `src/sentiment_shared.cyr`, which
  holds no float: the word table, the tokenizer, the sentence splitter and `BhvSentimentConfig` (a word is added with
  `bhv_sentiment_config_push` and a `BHV_LEXICON_*` member). `src/sentiment_data.cyr`: the lists, the scope breaks and
  each multiplier in both tiers, generated from the recorded const facts. Every built-in word sits once in a hash table,
  where 2.1.0 searches each list for each token; a config's words are lowercased when they are added, not at each
  analysis. mood's `(Emotion, f32)` pair JSON is one pair of functions now, shared with sentiment. 3,084 rows over 774
  texts in many scripts (226,106 in all); 63 unit tests and 7 integration tests (477 ported); the fuzz harness analyzes
  each input as a text and guards 35 readers; 8 bench twins.
- **port: M4 part 2, spirit and presets** (2026-12-10) — `src/spirit.cyr`, a tier module: `BhvPassion`,
  `BhvInspiration` and `BhvPain`, one layout under three names, and `BhvSpirit` (`new`, `add_passion`,
  `add_inspiration`, `add_pain`, `active_count`, `is_empty`, `compose_prompt`, `clone`, `drop`, counts and elements by
  index, JSON both ways for all four). `src/presets_shared.cyr`, which holds no float: `BhvPersonalityPreset` owning a
  profile and an identity, `bhv_get_preset` (Ok(1), Ok(0) for None, or out of memory), `bhv_list_presets`; its data,
  `src/presets_data.cyr`, generated from a new recorded fact, `rustsrc.preset_tables`. 718 rows (223,022 in all); 27
  unit tests and 15 integration tests (407 ported); the fuzz harness guards 31 readers; 4 bench twins.
- **port: M4 part 1, archetype** (2026-12-10) — `src/archetype_shared.cyr`: all of archetype.rs, which holds no float, so
  one shared file serves both tiers: `BHV_COSMIC_ARCHETYPE_*`, `BHV_IDENTITY_LAYER_*`; `BhvIdentityContent` (`get`,
  `set`, `clear`, `populated_count`, `validate`, `is_valid`, `merge`, `clone`, `drop`, JSON both ways);
  `BhvValidationRules` (`default`, `strict`, and `_new` / `_require` for Rust's struct literal; each `Option<usize>`
  limit a flag and its word, since every word is a usize); `BhvArchetypeTemplate`, its four templates, list and lookup;
  `BhvCrewMember`; the preamble, identity and crew prompts. `validate` allocates nothing: it fills the caller's
  `BhvError` records up to a cap and returns the whole count; `bhv_validation_error_layer` gives an error's layer.
  `src/archetype_data.cyr` is generated from a new recorded fact, `rustsrc.archetype_tables`; the preamble is one
  816-byte constant. `src/text.cyr`: `_bhv_char_count`. 2,109 rows (222,304 in all); 43 unit tests and 2 integration
  tests (365 ported); 7 bench twins.
- **port: M3 part 6, the baselines and the mood prompt; M3 done** (2026-12-10) — `src/mood.cyr`:
  `bhv_emotion_amplifier`, `bhv_mood_trait_influence`, `bhv_derive_mood_baseline` (trait_mood_modifier's 60 arms as two
  binary32 tables, the compound effects in the source's order); `BhvAdaptiveBaseline` (`new`, `adapt`, `current`,
  `drift`, JSON both ways); `bhv_compose_mood_prompt`; `BhvActionTendency`, the port's first data enum, a kind and its
  intensity (ADR 009 row 6), with `bhv_action_tendency` (Rust's `max_by` keeps a later candidate that compares equal),
  `==` and its externally tagged JSON both ways (`"Neutral"`, `{"Approach":{"intensity":0.5}}`; ADR 011 Decision 3).
  `src/mood_shared.cyr`: `bhv_mood_tone_guide`, the `BHV_ACTION_TENDENCY_*` kinds. 6,308 rows (220,195 in all); the
  last 26 mood tests (320 ported, none waiting); the fuzz harness reads both new types; the last 6 bench twins (23 of
  23). surface_parity maps a data enum and mood/mod.rs's re-exports. M3's 144 tests, 23 benches and ten modules are all
  ported.
- **port: M3 part 5, the memory bank, contagion and damping** (2026-12-10) — `src/mood.cyr`: `BhvEmotionalMemory` and
  `BhvEmotionalMemoryBank` (`new`, `default`, `record` with its overwrite and its eviction of the weakest by
  `total_cmp`, `recall`, `recall_biased`, `recall_congruent`, `decay`, `len`, `is_empty`, `clone`, `drop`, the JSON both
  ways with the bank's capacity, truncation and sanitized intensities); `BhvContagionParams` (`default`, JSON),
  `compute_contagion`, `group_mood`, `contagion_from_personality`; `BhvDampedResponse` (`new`, `impulse`, `step` with
  its sub-steps, `is_settled`, JSON). `src/owned.cyr`: `_bhv_sort_stable_words`, the stable sort on integer keys
  (`_bhv_total_key`, exact in both tiers), one merge loop with the float sort; `_bhv_alloc_words`; `_bhv_bytes_eq` and
  `_bhv_own_match`. **ADR 009 row 14, as-built note:** `recall_congruent`'s `sort_by(total_cmp)` puts a NaN score
  last, since `total_cmp` would place it by a sign bit the hardware picks. 2,995 rows (213,887 in all); 21 more mood
  tests (294 ported); the fuzz harness reads the bank, a memory, the params and the damped response; 3 more bench
  twins (17 of mood's 23).
- **port: M3 part 4, the history and Plutchik's compounds** (2026-12-10) — `src/mood.cyr`: `BhvMoodSnapshot` and
  `bhv_emotional_state_snapshot`; `BhvMoodHistory`, a ring that grows by doubling up to its capacity, with `new`,
  `record`, `clone`, `drop`, `len`, `is_empty`, `get` (`iter`), `snapshots` (the ring's two runs), `average_deviation`,
  `latest_state`, `state_distribution` (a stable sort by count), `deviation_trend`, `volatility`, `momentum` and the
  JSON both ways (`capacity.max(1)` and the newest kept on reading); `detect_compound_emotions`.
  `src/mood_shared.cyr`: `CompoundEmotion` and its codecs; `_bhv_usize_reached`. **ADR 009 row 39 (proposed):** a
  `usize` is its i64 word read unsigned, so −1 is `usize::MAX` and every value round-trips, the rule plan §8 left for
  M3. 3,521 rows (210,892 in all); 26 more mood tests and integration.rs's history pipeline (273 ported); the ring
  after it wraps, a `usize::MAX` capacity and failed allocations checked; the fuzz harness reads histories, snapshots
  and compounds; 4 more bench twins (14 of mood's 23).
- **port: M3 part 3, EmotionalState** (2026-12-10) — `src/mood.cyr`: `BhvEmotionalState` (mood and baseline inline,
  the half-life an f64 island, `last_updated` a `BhvTime`, the causes a record array) with `new`, `with_baseline` and
  `default` (the wall clock), `drop`, `clone`, `set_decay_half_life` (InvalidDecayRate in a caller's record),
  `apply_decay` (chrono's TimeDelta in microseconds, the milliseconds past i64; `2.0f64.powf` correctly rounded,
  ADR 008), `stimulate` / `stimulate_at`, `deviation`, `classify`, `apply_trigger` / `apply_trigger_at`, the causes
  (`add_active_cause` with its merge, dedupe and 64-cause eviction, `resolve_cause`, `is_cause_active`, accessors) and
  the JSON both ways (`active_causes` `serde(default)`, in the map and cut from the array). `src/mood_shared.cyr`:
  `BhvActiveCause` and its JSON; `src/owned.cyr`: `_bhv_own_eq`, a lossy compare without a copy. 2,169 rows, P4's
  secureyeoman documents among them (207,371 in all); 37 more mood tests and 4 integration tests (246 ported); the
  wall-clock forms tested by structure (ADR 014 Time 6), at finite, infinite, NaN, zero and negative half-lives;
  out-of-memory checks; the fuzz harness reads states and causes; 5 more bench twins (10 of mood's 23).
- **port: M3 part 2, field-address helpers and MoodTrigger** (2026-12-10) — `scripts/oracle/layout.py`, sharira's
  generator with one change of form (ADR 015, proposed): it writes the f32 tier's helpers as a tier module,
  `src/layout.cyr`, each nested field's offset a sum of `sizeof(f32)`, a nested struct's `sizeof` and 8-byte fields, so
  `gen_f64.py`'s own renaming gives the f64 twin's offsets with no change to the transform; the shared structs' helpers,
  with byte offsets, are `src/layout_shared_data.cyr`; both close `[lib]`. `tests/layout.tcyr` checks every size and
  nested field through typed pointers, with no byte literal for a tier struct, so its f64 twin checks the f64 tier: the
  twins of every tier module and of the test, written to a scratch tree, pass 32 of 32. `--self-test` runs a sample in
  both tiers; the gate runs it and `--check`. `src/mood.cyr` gains `BhvMoodTrigger` (an owned name and a
  `BhvMoodResponse` record array): `new`, `respond`, `clone`, `drop`, the response accessors, the four presets and the
  JSON both ways (each response a two-element array, as serde writes a tuple). 150 trigger rows (205,202 in all),
  2 more Rust tests (204 ported), out-of-memory checks on every allocation; the fuzz harness reads triggers, each
  accepted one read back from its own text. `EmotionalState` is part 3.
- **port: M3 part 1, the mood value types** (2026-12-10) — `src/mood_shared.cyr`: `Emotion` and `MoodState` as
  `BHV_EMOTION_*` / `BHV_MOOD_STATE_*` members, their Display, `==` and JSON both ways. `src/mood.cyr`, the f32 tier:
  `BhvMoodVector` (six f32 fields in Emotion's order, so an Emotion indexes a dimension) with `neutral`, `default`,
  `get`, `set` (NaN rejected, ±∞ clamped), `nudge`, `iter`, `dot` (summed from the first product, as Rust's expression
  is), `magnitude`, `intensity`, `dominant_emotion`, `decay`, `blend` (alias-safe) and JSON both ways, the reader
  sanitizing every field (`serde(from = "MoodVectorRaw")`). gen.py's new `mood` module: 9,050 rows over vectors
  holding binary32's specials and values past ±1, all bit-exact (205,052 in all); `tests/mood.tcyr` ports 32 of
  mood/tests.rs's 144 tests; the fuzz harness reads the three types; `tests/mood.bcyr` adds 5 of mood's 23 bench twins.
  Surface parity takes `mood/types` (EmotionalState's 21 names later) and gains the rule for a derived `Default`.
- **port: M2 part 3, the profile's Markdown and OCEAN** (2026-12-10) — `src/traits_shared.cyr`: `to_markdown` into a
  caller builder and `from_markdown` (`Ok(1)` Some, `Ok(0)` None, `Err(OutOfMemory)`), transcribed line by line with
  Rust's `lines()`, Unicode `trim()` (`_bhv_trim`, `src/text.cyr`), `strip_prefix`, `starts_with` and `split('|')`,
  the input read as `from_utf8_lossy` reads it (ADR 009 row 15); `parse_trait_kind` / `parse_trait_level`.
  `src/traits.cyr`: `BhvOceanScores` with `eq` and JSON both ways, `to_ocean`, `profile_from_ocean`,
  `personality_entropy` (both logarithms correctly rounded, ADR 008) and `personality_extremity`. 2,080 rows pass
  (196,002 in all); `tests/traits.tcyr` ports the last 19 of traits/mod.rs's tests (170 ported in all) with
  out-of-memory and edge checks; the fuzz harness reads Markdown, every profile it accepts reading back the same from
  its own text, and OceanScores; 5 more bench twins (19 of the traits benches). Surface parity takes `traits/ocean`
  and `traits/mod.rs`, whose re-exports are the items' own names. M2 is done.
- **port: M2 part 2, PersonalityProfile** (2026-12-10) — `BhvPersonalityProfile` (`src/traits_shared.cyr`): its 15
  levels packed in one word (ADR 001's Cyrius form), its name and description owned as lossy UTF-8 blocks
  (`_bhv_own_text`, `src/owned.cyr`; ADR 009 row 3), `new`, `drop`, `clone`, the setters, `set_trait` / `get_trait`,
  `active_traits`, `behavioral_instructions`, `compose_prompt`, `set_group` and the JSON both ways (the trait map of
  ADR 011); `src/traits.cyr`: `distance`, `group_average`, `compatibility`, `group_compatibility` (cosine similarity,
  binary32 in the source's order, Rust's `sum()` from −0.0), `blend` and `mutate_toward`. 14,568 profile rows pass
  (193,922 in all); `tests/traits.tcyr` ports 42 more of traits/mod.rs's tests and integration.rs's profile serde test
  (151 ported in all), with out-of-memory checks on every allocating call; the fuzz harness reads profiles; 11 more
  bench twins. The tracing spans of the instrumented methods build under `-D BHV_TRACING`. Markdown moves to part 3,
  with OCEAN.
- **port: M2 part 1, the traits enums and descriptions** (2026-12-10) — `src/traits_shared.cyr`: `TraitKind`,
  `TraitGroup` and `TraitLevel` as `BHV_TRAIT_*` members in `ALL` order, their methods (`index`, `group`, `levels`,
  `traits`, `numeric`, `from_numeric` with its InvalidConfig text in a caller builder, `cmp`), Display and JSON both
  ways, and `TraitValue` with its codecs; `src/traits.cyr`: `normalized` and `from_normalized`, the f32 tier;
  `src/traits_data.cyr`, generated from the new recorded fact `rustsrc.trait_descriptions` (75 names, 60 behaviors).
  1,874 `traits` rows pass (from_numeric over the whole i8 range, from_normalized over binary32's ties and specials, the
  readers over 453 documents); `tests/traits.tcyr` ports 44 of traits/mod.rs's 105 tests; the fuzz harness takes the
  TraitValue and TraitKind readers. `text.cyr` gains `_bhv_sb_int` (Rust's `{}` of a signed integer).
- **port: M1b part 4, owned collections** (2026-12-10) — `src/owned.cyr` gains sharira's record arrays
  (`BhvArray`), name arenas (`BhvArena`) and scratch pool, and `_bhv_sort_stable`: a stable merge sort of record
  indices by binary64 keys for 2.1.0's nine `sort_by` sites, with NaN keys after every other key in either direction
  (ADR 009 row 14, closed; `UPSTREAM(L5)`). gen.py's `owned` module (340 sort rows, NaN at every position) passes;
  `tests/owned.tcyr` checks failed growth, arenas, the pool and the sort's out-of-memory path; `tests/owned.bcyr` adds
  two benches. The JSON writer rows reach 9,200 values at each precision (plan §7). M1b is done.
- **port: M1b part 3, JSON** (2026-12-10) — `src/json.cyr`, sharira's JSON layer on bayan 1.11.1 with bhava's names
  and ADR 011's changes: the `i32` reader judges a negative integer by its original text (the document keeps it),
  the whole document is checked as UTF-8 first (ADR 009 row 15), and the float helpers take typed pointers.
  `src/owned.cyr` starts with the freelist allocator and its failure hook. M1a's codecs land: `Normalized01` and
  `Balanced11` (`_to_json`, `_from_json` through `new`), `ExponentialDecay` (`{"half_life":…}`, read through `new`)
  and `LogisticCurve`; the 6 serde tests of types.rs and curves.rs are ported, so M1a's ledger is complete (64 ported,
  1 attributed). gen.py's `json` module (11,022 rows: the writers against `json_ref.py`, the readers against the value
  nearest each text by exact arithmetic, the `i32` reader, every codec over documents probing serde's struct rules
  and bayan's refusals) passes; `tests/json.tcyr` checks that a read keeps no block and the out-of-memory path; the
  fuzz harness runs the readers. Ledger rows L35–L38. `freelist`, `atomic` and `bayan` join the stdlib list; bayan
  brings `lib/unicode`'s tables, about 380 KB in every binary (kept literals, the open DCE issue).
- **port: M1b part 2, `{:.N}` and time** (2026-12-10) — `src/text.cyr` gains `_bhv_text_fixed` /
  `_bhv64_text_fixed`, Rust's `{:.N}` (exact value, half to even; sharira's printer on `fmtf.cyr`'s bignum, L4):
  3,468 `fixed` rows from `text_ref.py`. `src/time.cyr`: `BhvTime`, `BhvTimeDelta`, `bhv_time_now`, chrono 0.4.45's
  RFC 3339 writer and relaxed reader (selah's, with ADR 014's two changes: whitespace through `_bhv_is_ws`, and the
  UTC range check after the offset), the fields (`hour`, `minute`, `second`, `ordinal0`, `timestamp`), `sub` with the
  leap-second rule, `num_milliseconds` and `num_microseconds` (L2). gen.py's `time` module: 10⁵ instants written and
  read back, 1,823 reader inputs, 3,094 field rows and 2,947 differences, all equal to `rfc3339_ref.py` (ADR 009 row
  16, closed: no TimeDelta where chrono's construction fails). `tests/time.tcyr` tests the clock by structure; the
  fuzz harness reads arbitrary bytes as RFC 3339; `tests/time.bcyr` adds three benches.
- **port: M1b part 1, text** (2026-12-10) — `src/ucd.cyr`, written by gen.py from `gen_ucd.py`'s verified Unicode
  18.0.0 tables as hex text in string literals (not static data; ADR 014): 5 range tables (1,564 ranges) and the
  lowercase map as 194 delta runs. `src/text.cyr` gains `_bhv_utf8_next`, the six char properties with Rust's fast
  paths (`_bhv_is_ws`, `_is_alpha`, `_is_numeric`, `_is_alnum`, `_is_cased`, `_is_case_ignorable`), `_bhv_char_lower`
  and `_bhv_lower` (`str::to_lowercase` with Final_Sigma). Ill-formed bytes read as `from_utf8_lossy` reads them (ADR
  009 row 15, closed). gen.py's new `ucd` module sweeps every scalar value through the properties and the lowercase
  map against `text_ref.py` (probe P5's M1b half, all equal), and `text` gains 7,100 decoder and 197 lowercase rows;
  `tests/text.tcyr`, the fuzz harness and `tests/text.bcyr` cover the rest. Every binary grows by about 23 KB of
  table text.
- **port: M1a part 4, curves** (2026-12-10) — `src/curves.cyr`, an f64 island in both tiers:
  `BhvExponentialDecay` (`new` keeps a finite positive half-life, else 1.0; `lambda = LN_2 / half_life`;
  `decay_factor`) and `BhvLogisticCurve` (`new`, `evaluate`, 0.5 for NaN), each with `_eq`. `DecayCurve`, with one
  implementor and no caller, is `bhv_exponential_decay_decay_factor` and no kind switch (ADR 009 row 8, closed).
  gen.py's `curves` module (2,607 rows; `decay_factor` and `evaluate` class C at 0 ulp, `exp` correctly rounded)
  passes; `tests/curves.tcyr` ports curves.rs's 13 tests and 2 doc examples (its 2 serde tests at M1b);
  `tests/curves.bcyr` twins the 2 `curves` benches. macros.rs's `impl_display` is recorded as Rust mechanics. M1a's
  code is complete: its JSON codecs and 6 serde tests wait for `json.cyr` (M1b).
- **`scripts/oracle/libm_model.py`: the modules' models** (class F (1), measured, never gated). The first module rows
  downstream of a transcendental (curves) are measured by rerunning gen.py's builder under `as_2_1_0()`
  (`MODULE_MODELS`, `module_check`, 6 new self-test checks): glibc 2.44's `exp` gives the reference's bits on all
  2,548 class-C `curves` rows.
- **port: M1a part 3, types** (2026-12-10) — `src/types.cyr`, the first tier module (its f64 twin compiles under
  `gen_f64.py --build`): `Normalized01` and `Balanced11` as their f32 (`new`, `get`, `default`, `from`, Display,
  `_eq`, `_cmp`; ADR 009 row 37), their consts generated into `src/constants.cyr` as
  `BHV_TYPES_NORMALIZED01_ZERO` … with `BHV64_` twins; `BhvThresholdClassifier` over two borrowed arrays and
  `bhv_evict_min_index`, the index Rust's `evict_min` swap-removes (ADR 009 row 38). gen.py's `types` module (1,619
  rows) passes; `tests/types.tcyr` ports types.rs's 28 tests and 4 doc examples (the 4 serde tests wait for
  `json.cyr` at M1b, listed as LATER by the ledger); `tests/types.bcyr` twins the 3 `types` benches.
- **port: M1a part 2, logging** (2026-12-10) — `src/logging.cyr` (D12; ADR 009 row 10, closed): `BHAVA_LOG` takes
  sharira's `SHARIRA_LOG` grammar with `bhava` as the target, except that an empty value or a list with no item gives
  WARN, as unset does, since PE reads an empty variable as unset (P8-02); `bhv_log_init`, `bhv_log_set_level`,
  `bhv_log_parse`, `bhv_log_level_of`. Spans go through `_bhv_span_enter` / `_bhv_span_exit`, gated at INFO
  (`UPSTREAM(L6)`), and events through `_bhv_event`. gen.py's `logging` module (315 rows) passes; `tests/logging.tcyr`
  reads back what sakshi records; `tests/bhava.fcyr` fuzzes `BHAVA_LOG` and the text writers (50,000 inputs);
  `sakshi` and `log` join the stdlib list. ADR 009 rows 5 and 10 gain their As-built notes.
- **port: M1a part 1, errors** (2026-12-10) — `src/error.cyr`: the `BHV_ERR_*` codes (D7: `BhavaError`'s variants in
  order with `Network` not carried, then `ValidationError`'s, then `OUT_OF_MEMORY`, `DESERIALIZE`,
  `BUFFER_TOO_SMALL`), the `BhvError` record with `bhv_`/`bhv64_` constructor pairs for the two float payloads, and
  `bhv_error_display`, 2.1.0's Display text byte for byte. `src/text.cyr` (writers into caller buffers that never grow,
  and `_bhv_text_float` / `_bhv64_text_float`, Rust's `{}` of a float) and `src/fmtf.cyr`, selah 1.0.2's shortest-digit
  printer vendored by `scripts/vendor_fmtf.py` (pulled forward from M1b; ledger row L34; gated). gen.py's `text`
  (4,077 rows, from `text_ref.py`) and `error` (579 rows, whose formats it checks against the spec's recorded
  placeholders) modules pass on the harness; `tests/error.tcyr` ports error.rs's 11 tests (`test_error_is_send_sync`
  is not carried, §4.4) and tests the Cyrius surface. `result` joins the stdlib list. The gate's two M1a tools land:
  `scripts/surface_parity.py` and `scripts/rust_test_ledger.py` (writing `docs/development/rust-test-ledger.md`),
  both on the spec's recorded facts (D17); the ledger counts 1,487 tests, 11 ported and 1 attributed.
- **port: M0 part 3c** (2026-12-09/10) — upstream requests for cyrius and its stdlib, filed in the target
  repositories after a duplicate check (open and archived issues, uncommitted files, CHANGELOGs, every sibling's
  drafts, and the folded libraries' own latest releases): 14 new issues (11 in cyrius, one each in bayan, patra and
  ganita) and 17 sections in open cyrius issues; a heap overrun in `str_lower_unicode` went to cyrius's private
  security channel. `docs/development/issues/README.md` records each filing and every candidate not filed, with its
  reason; plan §10 gains rows L19–L33. `scripts/upstream_ledger.py` (`--check`, `--self-test`) holds the ledger to
  the code and the target repositories, and `scripts/gates.sh` runs both.

### Performance
- Two equal-length texts of four bytes or more are compared whole words at a time, the last word overlapping
  (`_bhv_bytes_eq`), where the last one to seven bytes went one by one: `mood/memory_recall` 531 → 411 ns (−23%),
  `preference/record_100` 77.5 → 67.1 µs (−13%), `actr/rehearse_100` 69.4 → 61.2 µs (−12%), the minimum of seven
  interleaved runs.
- `sentiment/neutral_long` 1,457 → 1,092 ns and `sentiment/negation` 996 → 916 ns (Rust 2.1.0: 664, 371): runs of ASCII
  letters are scanned by a byte-class table, and a bit per word length under each first letter stops most words that are
  no keyword before they are hashed. `str::to_lowercase` takes ASCII eight bytes at a time in a text with no Σ.
- `spirit/compose_prompt` 1.44 µs → 846 ns (Rust 2.1.0: 239): `{:.N}` at 0 to 3 decimals is an exact integer division
  with the same half-to-even rounding, where it built three 320-byte big numbers; the big-number path keeps the rest,
  and `tests/text.tcyr` holds the two together over seeded values, every tie and the exponents' edges.
- `archetype/template_apply` 7.33 µs → 835 ns (Rust 2.1.0: 108): an owned copy of a text that is UTF-8 already is one
  validity scan, ASCII eight bytes at a time, and a straight copy, where it was decoded twice. `mood/memory_recall`
  561 → 508 ns with it. `archetype/compose_identity_5_layers` 888 → 726 ns: a layer's name is one lookup.
- `mood/memory_recall` 2.29 µs → 561 ns (Rust 2.1.0: 58.9): a query that is UTF-8 is compared by its raw bytes,
  eight at a time (`_bhv_own_match`), where every tag went through the lossy decoder a call per byte; the cause
  lookups take the same path.
- `mood/history_deviation_trend` 603 → 276 ns (Rust 2.1.0: 50.9): the history's sums walk the ring with a wrapping
  index instead of a bounds-checked `get` and a division per snapshot.
- `mood/blend` 45 → 33 ns: one alias-safe loop (dimension k of the result reads only dimension k of each input)
  instead of a temporary; `mood/nudge` 19 → 16 ns reading the dimension directly (Rust 2.1.0: 7.21, 1.66).
- The profile's Markdown writer copies 75 table rows built once: `markdown/to_markdown` 1.59 µs → 477 ns (Rust 2.1.0:
  762). Its reader finds `\n` and `|` eight bytes at a time and steps back over a line's trailing ASCII whitespace
  instead of decoding the whole line: `markdown/from_markdown` 7.45 → 3.74 µs (Rust: 2.35). `personality_entropy`
  reads its 15 possible `q * q.ln()` terms and `ln 5`, computed once by the same operations: `ocean/entropy` 367 → 58 ns
  (Rust: 16.9). `ocean/to_ocean` 65 ns, `ocean/from_ocean` 634 ns (Rust: 6.33, 61.8): `from_normalized` costs 23 ns
  of each of its 15 calls, and a name's block 103 ns. Minimum of three runs, x86_64 ELF.
- Text writers copy eight bytes at a time (`_bhv_copy_bytes` in `_bhv_sb_fit`; the pinned stdlib's `memcpy` moves one,
  cyrius I/2026-11-02): `personality/compose_prompt` 504 → 208 ns (Rust 2.1.0: 123), with the behavior texts' lengths
  kept in a table (691 → 504 first). The profile's float methods read a level's `normalized()` from a five-entry table:
  `personality/distance` 554 → 90 ns, `compatibility` 589 → 211, `blend` 922 → 530, `group_average` 79 → 27,
  `group_compatibility` 183 → 86 (Rust: 12.4, 16.8, 107, 9.27, 9.36). The profile's JSON writer reads the names from
  tables: `serde/personality_serialize` 5.1 → 1.11 µs (Rust: 481 ns); its reader matches keys by length first:
  `serde/personality_deserialize` 17.3 → 14.1 µs (Rust: 1.28 µs), of which 11.4 µs is the JSON layer's open.
- traits/behavior_lookup 10 → 6 ns and traits/level_name 13 → 6 ns (Rust 2.1.0: 2.16 and 3.82): the descriptions
  are read from tables filled once instead of a 75-arm `match`, which compiles to a compare chain;
  traits/level_from_numeric 10 → 6 ns (Rust: 11.2), the Ok path one addition. Minimum of three runs, x86_64 ELF.
- `text/to_lowercase_64`: 8,540 → 3,306 ns (−61%) by reading Final_Sigma's context only in a text that holds a Σ
  (interleaved A/B, three rounds); with a Σ, 8,564 → 8,582 ns.
- `curves/exponential_decay` 46 ns, `curves/logistic_evaluate` 52 ns (Rust 2.1.0: 9.40, 10.6 with glibc's `exp`):
  one correctly rounded `exp` (P7's 40.7 ns floor) plus the call.
- `types/normalized01_new` 9 ns, `types/balanced11_new` 8 ns, `types/normalized01_get` 3 ns (Rust 2.1.0: 0.54,
  0.55, 0.50, inlined under criterion; loop floor 2 ns): `docs/benchmarks-rust-v-cyrius.md`.
- `logging/span_filtered` (a span pair with spans off): 8 ns, against 148 ns for sakshi's ungated pair
  (`tests/logging.bcyr`, x86_64, quiet host).

The Rust → Cyrius port toward **3.0.0** (the f32 tier) and **3.1.0** (the f64 tier), under the
[port plan](docs/development/bhava-port-plan.md) and [ADR 008](docs/adr/008-cyrius-port-rust-spec-accuracy-reference.md).
`VERSION` stayed at 2.1.0 until M11, which set 3.0.0.

### Added

- **port: M0 part 1** (2026-12-07, cyrius 6.7.18) — the start gate (D18) is met: sharira's port shipped as 2.1.0 /
  2.1.1. The Rust crate 2.1.0 moved to `rust-old/` by `cyrius port` (after `cargo clean`), with its workflows, bench
  script, `BENCHMARKS.md` and testing guide moved by hand. `cyrius.cyml`: `version = "${file:VERSION}"`, `dce = true`,
  the stdlib leaves, the seven sibling libraries as optional deps under their Rust feature names (D5), and `bench` in
  `[test] stdlib`. The scaffold's `src/main.cyr` and test, bench and fuzz stubs are documented, so `cyrius audit`
  passes.
- **ADR 008** — the port: Rust 2.1.0 is the functional spec, accuracy is the reference, f32 first; D1–D19 as
  accepted on 2026-12-05; the stdlib only at the toolchain's pin.
- **`docs/benchmarks-rust-v-cyrius.md`** — the Rust column: 2.1.0's 170 benches as recorded 2026-12-04T19:42:37Z.

- **port: M0 part 2a** (2026-12-07) — the reference core, the math layer and the parity harness
  ([port-parity.md](docs/development/port-parity.md)):
  - **probe P1** (`scripts/probes/p1_math.cyr`, `run.sh`): 435 language and stdlib facts pinned on ELF, aarch64 and
    PE; the nine places 6.7.18 differs from Rust and what covers each.
  - **scripts/oracle/** — `golden.py` (format 1), `mpfr_ref.py` (MPFR at binary32 and binary64), `rustsrc.py` (the
    spec's readers: modules by path, all 63 const items classified, every float literal and clamp pair), `gen.py`
    (`--write` / `--check` / `--digests`; the Python models of Rust 1.100's exact operations), `midpoints32.tsv`.
  - **src/crmath_data.cyr, src/crmath.cyr** — kimiya 2.0.1's correctly rounded exp, ln, pow, sin and cos, vendored by
    `scripts/vendor_crmath.py` from kimiya's tag (48 functions, 47,056 B of tables; `UPSTREAM(L1)`); kimiya 2.0.2's
    since the sibling re-pin (under Changed).
  - **src/crf32.cyr** — binary32 `expf`, `logf`, `powf` with the midpoint tie-break, and the binary64 wrappers; pow
    with a signaling NaN gives a quiet NaN, as IEEE 754-2019 and glibc do.
  - **src/mathx.cyr** — 47 Rust-semantics helpers at both precisions (NaN-ignoring min / max, `clamp`, `clamp_or`,
    `round` half away from zero, saturating casts, `copysign`, `total_cmp`'s key, exact `fmod` / `rem_euclid`, …;
    `UPSTREAM(L15)`, `UPSTREAM(L16)`).
  - **src/constants.cyr** (generated) — the 27 scalar consts and 8 core constants, both tiers.
  - **tests/parity.tcyr, parity_core.cyr, parity_const.cyr, ulp.cyr** — the harness: 23,849 golden rows at 0 ulp on
    ELF, `--bounds`, aarch64 and PE; class B at 0 ulp; exit 1 on any failure; row-count headers; class D / F and
    correction files refused; exact NaN bits for the bitwise and moving functions.
  - **scripts/litlen.py** — every literal-plus-length call's length checked (found two `eprint`s writing a NUL).
  - `[lib]` declared (constants, crmath_data, crmath, crf32, mathx); `math` in `[deps]`, `overflow` in `[test]`;
    `dist/bhava.cyr`.
- **ADRs 009–014** — the divergence register (34 rows), correct rounding at both precisions, JSON, the two tiers,
  storage on patra, time and text; reviewed by skeptics and reconciled with each other and the plan. Three proposals
  in them await the maintainer: items not carried (ADR 009), no in-memory store and no busy timeout (ADR 013
  decision 9), f64 twins from M1a (ADR 012 Decision 3).
- **docs/development/port-parity.md** — the measured record: P1, the math layer's MPFR sweeps (39.8 million records
  per target, 0 mismatches), the helpers against an independent Rust-semantics model (47.4 million cases, 0
  mismatches), the midpoint scans, the tamper and mutation suites.

- **port: M0 part 2b** (2026-12-07) — the rest of the reference tooling
  ([port-parity.md](docs/development/port-parity.md) §5–§9; [scripts/oracle/README.md](scripts/oracle/README.md)):
  - **scripts/oracle/cr_verify.py** — the dense MPFR sweep of the eight correctly rounded primitives on ELF, aarch64 and
    PE (ADR 010 Decision 5; sharira 2.1.1's, cut to bhava's set): 1.28–1.54 million arguments per binary64 function and
    0.21–0.28 million per binary32 function, every result correctly rounded and the same on every target but for 14 NaN
    payloads (not gated). New: CORE-MATH's round-to-nearest worst cases, re-measured every run; the f64 tier's names;
    every call site of the spec; a gate on the quiet bit of NaN results; glibc's NaN bits on NaN arguments and on
    invalid operations, reported; `--tamper` as its self-test.
  - **scripts/oracle/libm_model.py** — class F (1): 2.1.0's bits on x86_64 Linux, modelled with glibc's libm through
    ctypes (the one file that binds glibc). glibc 2.44 misrounds 9 (FMA variant) / 8 (SSE2) of the 5,907 class-C rows
    of 2.1.0's calls and 10 of the 18 binary32 midpoint arguments, each by 1 ulp. `as_2_1_0()` gives gen.py's models
    glibc's transcendentals, and its hook check refuses any MPFR transcendental they call outside the tier's hooks;
    `--lowerings` holds the spec's float-method calls to a frozen table.
  - **scripts/oracle/spec_facts.py**, **spec_facts.txt** — D17: every reader of `rust-old/` is a recorded fact (373
    facts from 25 readers), so the tooling runs once `rust-old/` is gone. `BHAVA_SPEC=check` reads the spec and
    requires the record's answers; `--check` proves the record current and runs the tools without `rust-old/`.
  - **scripts/gen_f64.py** — the f64 tier's generator (ADR 012 Decisions 3–6; sharira 2.1.1's, jantu's before it). It
    rewrites the f32 tier's modules, suites, benches and fuzz harnesses into `src/f64/` and `tests/f64/`, leaving
    strings and the shared files (`src/*_data.cyr` and `src/*_shared.cyr` included) untouched, and refuses, with the
    file and line, code outside CLAUDE.md's f32 conventions. A type-aware check, typing expressions as cyrius 6.7.18
    does, catches the mixed-precision forms the compiler compiles with no warning. `--check` holds every existing twin
    current and every module in a bundle; `--build` compiles both tiers and `[lib.dual]` warning-free in
    `build/gen-f64/`. `UPSTREAM(L11)`.
  - **docs/development/port-parity.md** §5–§9 — the sweep, class F (1), D17, the generator, and the compiler facts
    measured at part 2b (of 18 mixed-precision forms in one probe only 3 warn; a CR with no LF after it hides code
    after a comment); §10 (§5 before; §13 since part 2c) lists what is not yet measured.

- **port: M0 part 2c** (2026-12-07) — the text and time oracles (plan §5 step 5; ADR 014;
  [port-parity.md](docs/development/port-parity.md) §10–§12; [scripts/oracle/README.md](scripts/oracle/README.md)):
  - **scripts/oracle/ucd/** — Unicode **18.0.0**, Rust 1.100's version (confirmed from Rust 1.100.0's own library text:
    `UNICODE_VERSION = (18, 0, 0)`, and its table generator's rules on these files give exactly the tables it ships):
    nine extracts by jantu's method (White_Space, Alphabetic, Cased, Case_Ignorable, Nd, Nl, No; `SpecialCasing.txt`
    whole; `UnicodeData.txt`'s 1,508 simple-lowercase rows), each naming its source's URL, line range and sha256.
    `UPSTREAM(L3)`.
  - **scripts/oracle/gen_ucd.py** — the Unicode table generator at M0 scope: verifies every extract byte for byte,
    builds the White_Space, Alphabetic, N, Cased and Case_Ignorable ranges (1,564) and the lowercase map (1,508
    entries) by Rust's generator's rule, and asserts the facts ADR 014 and Rust's fast paths rely on. `src/ucd.cyr`
    comes at M1b, when its encoding is chosen from `--stats`.
  - **scripts/oracle/text_ref.py** — the second, independent model of Rust 1.100's text: the char predicates,
    `to_lowercase` with Final_Sigma, `split_whitespace`, the trims, `lines` and the pattern searchers, `{:.N}` and the
    `{}` of floats (dragon's exact and shortest modes, transcribed), `{:0N}`, the integer `{}`, and the UTF-8 decoder.
    `--sites` holds the spec's 79 text sites and 74 format placeholders to hand-read tables; `--agree` (P5's Python
    half) compares both models over every scalar value.
  - **scripts/oracle/rfc3339_ref.py** — chrono 0.4.45's `DateTime<Utc>` as 2.1.0 uses it: the RFC 3339 writer, the
    relaxed reader with chrono's error kinds and check order, the fields, `signed_duration_since` with its leap-second
    rule, and `TimeDelta`; `--sites` holds the spec's chrono sites, DateTime subtractions and fields; `--xcheck`
    compares selah's 1,169 recorded chrono rows (all agree; never gating).
  - **scripts/oracle/rustsrc.py** — seven new spec facts (text methods, text patterns, format specs, every format
    placeholder with its argument, chrono sites, DateTime operations, DateTime fields); `spec_facts.txt` is 380 facts
    from 32 readers, and `spec_facts.py --check` runs the three new tools without `rust-old/`.
  - Verified adversarially against Rust 1.100.0's decoded tables (every scalar value, 0 differences), Rust's `flt2dec`
    (`{:.N}`: 101 million calls; `{}`: 16.9 million values), its UTF-8 validator (every sequence up to 4 bytes), and
    chrono's source (2,533 hand-derived reader inputs, 1.1 million fuzzed, the writer over the whole i64).

- **port: M0 part 3a** (2026-12-07) — the gates (plan §5 step 8, §7;
  [port-parity.md](docs/development/port-parity.md) §13):
  - **scripts/gates.sh** — sharira's gate adapted to bhava: the lock first, then the reference, the build and bundle,
    the parity corpus on ELF, `--bounds`, PE and aarch64 (each log equal to ELF's), bench, fuzz, coverage, per-file
    fmt / lint / doc (lint and doc read by exit status), vet, audit, the probes on three targets and the bookkeeping;
    what has not landed SKIPs with its milestone. 107 s on the build host; every step's log kept.
  - **.github/workflows/ci.yml** — runs the gate whole: Python 3.14, MPFR, qemu-user, wine through binfmt, and the
    sibling checkouts its cross-checks read, fetched at their tags and held to their commits; logs uploaded on failure.
    CI is the gate, not a subset.
  - **scripts/oracle/spec_facts.py `--tools`** — the record's form and every tool from the record, with or without
    `rust-old/`: the gate's branch once `rust-old/` is gone (proposal (d), awaiting the maintainer).
  - **scripts/probes/run.sh `--targets`** — a subset of elf, aarch64, win.

- **port: M0 part 3b, bite 1** (2026-12-08) — the toolchain probes (plan §5 step 9;
  [port-parity.md](docs/development/port-parity.md) §14), each run by `scripts/probes/run.sh` on x86_64 ELF, aarch64
  and PE, so the gate holds them, and each hardened over seven rounds of adversarial verification:
  - **probe P0** — `scripts/probes/p0_lang.cyr` (64 compile facts, 88 lines) pins the language facts CLAUDE.md states
    (typed pointer steps, array reserves, attribute placement, `#inline`, duplicates, `Result` payloads, closures over
    floats, the f32 slot's word); `p0_forms.cyr` (77 facts, 188 lines) re-measures port-parity §9's mixed-precision
    forms, the operator levels and every way an integer reaches a float slot.
  - **probe P2** — `scripts/probes/p2_midpoints.cyr`, the midpoint scan behind `scripts/oracle/midpoints32.tsv`, with
    its MPFR reference: 34 windows held to MPFR at every argument through hashes, and the full scans' own code run on
    a cut table; the full scans, re-run, reproduce the file.
  - **probe P8** — `scripts/probes/p8_targets.cyr`: clocks, the environment, files, rename and atomic replace, locks,
    directories, alloc and getrandom on the three targets (PE's 100 ns clock, case-insensitive getenv and its
    4,096-byte limit, sharing violations, no directory sync).
  - **probe P11** — `scripts/probes/p11_curves.cyr`: `gen_f64.py --file` on a curves.rs transcription, both tiers in
    one program, 875 lines held to MPFR.
  - **scripts/probes/run.sh** — compile facts (`refuse`, `warn`, `clean`, `run`, and a `facts` count, run facts on
    every target with their pair's warnings), generated twins (`.twin`; `--twins`), rules on a probe's files, every
    probe in `PROBES`, every run under `env -i` with six fixed variables, one run per checkout.

- **port: M0 part 3b, bite 2** (2026-12-09) — dependencies and storage (plan §5 step 9;
  [port-parity.md](docs/development/port-parity.md) §14.6–§14.10), each piece hardened over six to eight rounds of
  fixing and independent verification:
  - **probe P12** — `scripts/probes/p12_bundles.cyr` links and runs every sibling function, field and enum member
    2.1.0's bridges name on three targets (tanmatra 2.0.2 had no TimeContext; the re-pin, under Changed, adds it), and
    `scripts/p12_names.py` (gated) holds the eight vendored bundles' names apart from bhava's, each other's and the
    stdlib leaves', checked against cyrius.lock (port-parity.md §14.6).
  - **scripts/p12_matrix.py** — P12's compiler side, a developer tool the gates do not run: it compiles p12_names.py's
    measured texts under every flag set and compares the result with the check's reading; run it on a toolchain pin
    move, with the new release active, before p12_names.py's TOOLCHAIN moves. It measures nothing (exit 2) when the
    cyrius it runs is not the release cyrius.cyml pins.
  - **scripts/p9_bundles.py** — probe P9 (bundle sizes and the static-data advisory, D5, L10), with a no-build
    `--self-test` (198 cases, among them `envs` checked exactly and `main` run against a stand-in for cyrius and the
    runners; 108 mutants); at bite 2's tags the core plus physiology and the core plus neuroscience printed the
    advisory, held as recorded L10 exceptions until the sibling re-pin (under Changed) removed both (port-parity.md
    §14.7).
  - **probe P10** — `scripts/probes/p10_store.cyr`: a store trait shaped like ADR 013's, called through `dyn` on a
    memory store and on patra 1.16.6 (feature `store`; `[lib.store]` lands at M9). 122 lines are identical on x86_64
    ELF, aarch64 and PE, and 13 compile facts pin what a `dyn` and a call refuse (12) and the warning a `#deprecated`
    member gives at each forming of a dyn (1). P10-04 and P10-06 pin that a transaction left open at the store's close
    is resolved on the store's real handle and its log removed, and that the close releases the handle's descriptor
    (P10-04.06 and P10-06.03, read through patra's handle layout; P10-06.04 checks that the field read differs between
    two live handles). P10-04 shows the transaction rolled back: a profile removed inside it is gone on that handle
    before the close, with one row fewer, and back after a reopen. P10-07.01 and .08 show that P10-06's raw handles
    and P10-07's first mode left no handle open. P10-07 pins the file over 17 saves of one id, and how many of them
    answered 0. DELETE + INSERT keeps 36,864 bytes (9 pages), UPDATE ends at 49,152 bytes (12 pages), and the
    reopened file holds the last save's document (port-parity.md §14.8).
  - **probe P3** — `scripts/probes/p3_soak.cyr` soaks the substrate of owned.cyr (freelist record arrays grown by
    doubling and a name arena, plain and under the freelist's poison mode) and patra 1.16.6's open, transaction, read
    and close cycles under poison mode, from patra_init through the sweep after its patra_close control, the setup and
    the page slab included. It prints 52 lines, identical on the three targets, and reaches steady state after one
    cycle. It checks the store's warm-up (live list and page slab growth), the patra_close control's redzones, and
    writes after free in patra's class blocks that are still on their class list after each patra call (poison mode
    alone does not see one), and has eight built-in controls (a dropped fl_free, a kept arena, a kept large block, a
    redzone overrun, a word written into a freed block, a byte past a slab page buffer's end, a skipped patra_close, a
    kept descriptor). `-D P3_LONG` runs by hand (16,000 cycles; 1,600 for the store). It found that patra 1.16.6
    keeps each open's WAL path on the bump heap (L18; patra 1.17.0 frees it; port-parity.md §14.9).

- **port: M0 part 3b, bite 3** (2026-12-09) — data and measurement (plan §5 step 9;
  [port-parity.md](docs/development/port-parity.md) §14.11–§14.14), each piece built, independently verified, fixed and
  closed:
  - **probe P4** — `scripts/probes/p4_json.cyr`, with its reference `p4_json.py` and `p4_json.compile`: JSON at the pin.
    bayan 1.11.1's parse of numbers, documents and secureyeoman's two forms, `f64_parse_n` at large, chrono.cyr's
    RFC 3339 against chrono's, and bayan's printer against serde_json's; 220 lines, identical on x86_64 ELF, aarch64 and
    PE. The nearest binary64 narrowed once misreads serde_json's own text for ±0x15AE43FD (`±7.038531e-26`), so the
    port's midpoint step is needed for serde_json's f32 output, not only for long texts (ADR 011 Decision 3);
    chrono.cyr's writer is wrong at every instant measured before 1970 and at 10000-01-01 (L2; port-parity.md §14.11).
  - **scripts/oracle/json_ref.py** — serde_json 1.0.154's and JavaScript's text and serde_json's number reader, with a
    self-test (82,739 checks) and a cross-check of selah 1.0.2's 12,030 recorded rows, which the gate requires run and
    never fails on a difference (ADR 008, ADR 011).
  - **probe P5** — `scripts/probes/p5_stdlib.cyr` holds cyrius 6.7.18's `lib/unicode` (Unicode 17.0.0) to `text_ref.py`
    (Rust 1.100, Unicode 18.0.0) on three targets: D10's two records (U+0130, Final_Sigma), `unicode_fold`, the
    decoder's acceptances, and the 21 lowercase and 323 N departures (all but U+0130 new in Unicode 18.0), each N range
    shown maximal; `-D P5_ALL`, run by hand, sweeps every code point and finds no other. It found that
    `str_lower_unicode`'s buffer of 2n + 8 bytes is overrun by ill-formed input whose U+FFFD replacements outgrow it (a
    12-letter Windows-1251 word does), damaging its output (P5-03.10, .11; evidence for L3; port-parity.md §14.12).
  - **probe P6** (`scripts/p6_drift.py`, `scripts/p6_drift.expected`) — the f32 drift of 2.1.0's stateful sessions (mood
    decay and stimuli, damping, energy, stress, flow, rhythms, circadian, relationship, growth, preference, belief,
    secureyeoman's `signal_tick`) in binary32, binary64 and exact arithmetic (Python and MPFR at 256 bits), with the
    modelled statements' threshold tests at their thresholds and their reachable bounds driven past (port-parity.md
    §14.13 names the exceptions); gated by `--self-test` and `--check`; ADR 012's "What f32 costs" tables. The f32 tier
    loses a whole call's decay where the narrowed factor is 0 (every Δt ≤ 12 µs at the default half-life, ≤ 26 ms at a
    week) and stalls short of the baseline; 3.0 keeps it, documented, and "decay at sub-ulp factors" joins the 3.2.x
    backlog (the maintainer, 2026-12-09; [roadmap](docs/development/roadmap.md)).
  - **probe P7** (`scripts/probes/p7_cost.cyr`, `p7_cost.py`, `p7_cost.compile`) — the eight correctly rounded
    primitives and their accurate paths, the 6.7.18 builtins and ganita's pow, bhava's 16 call-site rows, and the
    substrates of the four library paths (`clock_epoch_ns()`, bayan's tree parse, the stdlib's Unicode lookups, a
    builder append, `strlen`), 45 of the 52 rows' results held to MPFR or their own references on x86_64 ELF, aarch64
    and PE (the builtins and ganita's pow only within one ulp, the sin, cos and pow comparators also by a count of the
    arguments that differ, the clock's not at all); and `scripts/p7_cost.py`, the by-hand recording driver (costs on the
    build host's x86_64 ELF and a Raspberry Pi 4's aarch64 only, PE and qemu carrying bits; a quiet check of load, the
    Actions runner's job, builds and emulators, CPU idle and temperature, the pi's load and the host's temperature
    waited for up to 120 s; interleaved processes; the minimum over three processes; a 5% spread bar; the pi's directory
    and connection removed after any failure, Ctrl-C, SIGTERM or SIGHUP; a self-test that drives whole records through a
    fake World). The record (2026-12-09): the eight primitives 40.7–137.1 ns on x86_64 ELF and 487–1,440 ns on the pi,
    the decay's pow 130.7 ns (2.57 times Rust's whole `apply_decay`), the ultradian sin 656.2 ns (8.71 times sin on
    set S), bayan's parse 28.2 ns a byte; both records' verdicts were `re-run`, on the builder rows alone, whose 5% bar
    awaits the maintainer (`docs/development/port-parity.md` §14.14;
    [benchmarks-rust-v-cyrius.md](docs/benchmarks-rust-v-cyrius.md)).

### Changed

- **scripts/probes/run.sh** (M0 part 3b, bite 3) — P4, P5 and P7 join `PROBES` (12 probes). P6 has no `.cyr` until its
  library half (M3), so `gates.sh` runs its script, as it runs P9's and P12's name check.
- **scripts/gates.sh** (M0 part 3b, bite 3) — section 1 runs `json_ref.py --xcheck` (its self-test first) beside
  `rfc3339_ref.py --xcheck`: selah 1.0.2's recorded serde_json rows are checked, a summary line is required and no
  difference gates (ADR 008). After P9's self-test it runs `p6_drift.py --self-test`, held to its floors (at least
  31,080 checks and 37 mutants, every one caught), and `--check` (the 93 quick cases), and
  `scripts/p7_cost.py --self-test` (no build), held to its floors (at least 56 cases and 40 mutants, every one caught).
  Section 5 runs P4, P5 and P7 through `run.sh`. It is the lean gate (the maintainer, 2026-12-09): the steps' measured
  times add about 20 s, and `-D P5_ALL`, `p6_drift.py --check --all` and P7's `--record` run by hand. CI's
  sibling-checkout comment names `json_ref.py --xcheck` among selah 1.0.2's readers.
- **docs** (M0 part 3b, bite 3) — `port-parity.md`: its header (P7's costs on a Raspberry Pi 4), §14.11–§14.14 (P4–P7,
  P7's record included), §14's heading and intro, and §15. ADR 011: the form-2 finding in Context (no secureyeoman
  migration creates the table its rows would be in; the maintainer kept form 2, 2026-12-09), the midpoint fact in
  Decision 3, P4's pinned rows in Decision 5, Decision 8's writers, P4 and cross-check bullets, the Alternatives (P4's
  printer rows) and Consequences (P7's parse cost). ADR 012: its date and Consequences, and "What f32 costs", P6's
  tables (model figures until the library half from M3) and the maintainer's decision that 3.0 keeps the lost and
  stalled decay; `PreferenceStore::decay`, not `PreferenceBank::decay`. ADR 009 rows 15 and 31; ADR 010's pointer to
  P7's figures; ADR 014's header, its Context rows for lowercase, the decoder, the Unicode version and RFC 3339, and
  Text 5. The port plan: D10, §3, §5 step 9's P4–P7 rows, the re-pin's commit and bite 3's note, §6.1's class F row,
  §6.2's decay and two-forms items, §7, §9, §10's note on P4 and its L2, L3 and L7 rows, §11, §12's 3.2.x list and §13.
  CLAUDE.md: P6's record among the generated files. The roadmap: 3.1.0's P6 sentence, and "decay at sub-ulp factors" on
  the 3.2.x backlog. `state.md`: bite 3's block, the re-pin's commit, and Next (part 3c with bite 3's candidates, then
  M1a). The benchmark record: P7's place in the method, and its floors' table with 2.1.0's figures beside the rows that
  have one (indicative). `scripts/oracle/README.md`: json_ref's commands, file row and section, P5's M0 half and
  text_ref's other importers beside `--agree`, and who reads `lib/unicode` and `unicodedata` (the Unicode version).
- **the sibling re-pin** (M0 part 3b, 2026-12-09) — `cyrius.cyml`'s optional dependencies move to the siblings' repair
  releases: jantu 2.0.2, bodh 2.0.2, sangha 2.0.2, sharira 2.1.2, jivanu 2.0.3, mastishk 2.0.2 and tanmatra 2.1.0
  (patra stays 1.16.6, the stdlib's). `cyrius.lock` pins each by commit, with the same 50 leaves, and `lib/` is
  re-vendored with every feature, each bundle byte-identical to its tag's `dist/` file. The six siblings that carry
  kimiya's correctly rounded code carry 2.0.2's, which holds its tables as `const` string literals and quiets signaling
  NaNs; pramana 2.0.2 reaches bhava only inside sangha's, jantu's, bodh's and jivanu's bundles, and ushma 2.0.1 only
  inside bodh's. No P9 set (the core, each feature, each pair, the seven bridges, all eight) prints the static-data
  advisory on any target any more (L10 resolved; P9 below) ([dependency-watch.md](docs/development/dependency-watch.md),
  "Sibling repairs").
- **scripts/vendor_crmath.py**, **src/crmath_data.cyr**, **src/crmath.cyr** (the re-pin) — vendors kimiya 2.0.2 (tag
  `2.0.2`, a4e70e2). It gathers the `const` tables of kimiya's `src/mathx_data.cyr` with its `var` scalars, and
  `--check` verifies that each table's const line is copied byte for byte but its name. The six tables (46,792 B) are
  `const` string literals read without `&`; the 33 scalars stay 264 B of `var`s. Their bytes equal the copies in all six
  siblings' bundles (bodh's, jivanu's and sangha's hold four of the six), and cycc stores equal literal bytes once: each
  table's bytes occur once in every P9 gate binary (measured, not gated). The core's static data falls from 51,224 to
  4,408 B on x86_64 ELF (aarch64 51,096 → 4,304, PE 49,688 → 2,872).
- **src/crf32.cyr** (the re-pin) — ADR 010 Decision 5's signaling-NaN tests are gone from `_bhv64_cr_exp`, `_log`,
  `_pow`, `_sin` and `_cos`, because kimiya 2.0.2 quiets a signaling NaN itself. The five are `#inline` forwarders,
  and every result keeps its bits on x86_64 ELF, PE and aarch64 (two independent scratch probes, NaN patterns
  included). `_bhv_cr_powf` keeps its binary32 test, since `f32_to` would quiet the sNaN before kimiya sees it: without
  the test, `cr_verify.py --quick` fails on 18 sweep pairs and the parity corpus on 9 `f32::powf` rows (in scratch).
- **scripts/oracle/cr_verify.py** (the re-pin) — every region is gated on the quiet bit, the vendored `_bhv_km_cr_*`
  with their fast and accurate paths and the binary64 under each binary32 function included; before, 252
  signaling-NaN results a target were counted, not gated. pow's reference applies IEEE's sNaN rule in every region.
  NaN payloads that differ between targets are still reported, not gated: 35 in `--quick`, 14 before.
  `scripts/oracle/README.md` matches.
- **probe P12** (the re-pin) — P12-07 links and runs tanmatra 2.1.0's `TmTimeContext` and `TmSimulationClock` (its
  ADR 0008): the twelve items 2.1.0's atomic_time.rs names, four in its bridge bodies and eight more in its doc
  examples and tests (`TimeContext::real_time`, `from_simulation_clock`, `tai_seconds`, `effective_elapsed_s`,
  `multiplier`, `is_paused`, `is_real_time`; `SimulationClock::new`, `set_multiplier`, `pause`, `resume`,
  `simulation_time`), each on the first input the spec gives it, and the five accessors on four contexts: the module
  doc example's `real_time(3600)`, `growth_rate_scale`'s two (5x and paused, at TAI 10) and the `resume` test's (TAI
  210). 17 lines are new (127 in all, identical on x86_64 ELF, aarch64 and PE): 07.03 prints the kind members, and the
  other 16 were computed exactly from tanmatra's formulas in Python, 11 of them also matching rows of tanmatra's
  golden corpus (15 rows). The TimeContext exception is gone, and no `BhvTimeContext` stand-in is needed (D11, L8).
  The build prints no static-data advisory on any target. `scripts/p12_names.py` finds no shared name at the new tags
  (7,527 bundle names); only its `ALLOWED` note's tags changed (port-parity.md §14.6).
- **scripts/p9_bundles.py** (the re-pin) — `SHAPE` re-recorded from the real tree's `--all --check` on x86_64 ELF,
  aarch64 and PE: no set of the 39 prints the static-data advisory on any target, `full` included. `L10_CROSSINGS`,
  which held physiology and neuroscience, is empty, so `--check` fails any core, one-bridge or store build that prints
  it (L10, resolved). Static data on x86_64 ELF: core 51,224 → 4,408 B, physiology 137,480 → 22,904, neuroscience
  132,952 → 24,760, bridges 405,016 → 50,712, full 409,464 → 55,152. The self-test's stand-in sizes are the new
  table's. Its cases and mutants cover a crossing that appears, one recorded in `SHAPE` alone, and `SHAPE` recording a
  single, a pair or `full` as printing: 205 cases (198 before) and 113 of 113 mutants (108) (port-parity.md §14.7).
- **docs** (the re-pin) — three facts from the sibling survey of 2026-12-08 are now bhava's own: ADR 009 rows 35 and
  36 (sangha 2.x sums a trimmed mean's kept values in ascending total order; jantu 2.x ranks a NaN priority below
  every number in `dominant_instinct`), and ADR 010's *What the siblings call* (2.1.0 built bodh, jantu, sangha and
  tanmatra with `default-features = false`, so their transcendentals were the `libm` crate's, not glibc's, which
  class F (1)'s model does not describe). ADR 009 also notes row 27's tanmatra 2.1.0 and the sibling tags its rows
  name; ADR 010 names kimiya 2.0.2 and the retired signaling-NaN tests; ADR 011 and ADR 012 are re-read at the new
  tags. The port plan, `port-parity.md` (§2, §5, §14.6, §14.7, §15) and CLAUDE.md's advisory rule follow the re-pin.
  `state.md`: the re-pin's block, the dependencies and Next (bite 3, then part 3c, then M1a). `dependency-watch.md`:
  the pins held, each with its commit; "Sibling repairs" re-pinned, with what was checked at the re-pin; ganita
  1.5.0's tier quieting a signaling NaN except in pow's two rules (L1); the survey's three facts with their sources.
- **scripts/gen_f64.py** (M0 part 3b, bite 2) — closes M0 part 2b's open findings. It now refuses: a closure literal; an
  integer into a float slot in every slot whose address it can type (a variable, field, element, parameter, struct
  literal field or return, a deref of a parenthesized address `*(q + 1)` or of a `: *T` fn's result `*(f(p) + 1)`
  included) and in every form P0 measured, whole, in parentheses, negated or led by a parenthesized group (any literal,
  0 included, an integer chain, `(7)`, `-K`, `~n`, `f64_sqrt(4)`, a known fn's integer result, a `*i64` element or
  deref, a comparison's or `!`'s 0 or 1, a pointer whose deref is forgotten); an untyped parameter, an untyped global
  given an integer chain (`= 3 + 4;`) and a typed pointer (`x < q`), beside a float or into a float slot; a chain of
  float literals into an f32 slot (computed in binary64 and rounded once: `var y: f32 = 0.1 * 0.1` is 0x3C23D70A where
  Rust's is 0x3C23D70B), returned as f32 bits, or beside an f32 in parentheses or as a const; a const given a float
  const's name, negated or not, beside an f32; an untyped global or local given a float (a literal, a chain of float
  literals, a float const's name), a module-level one in a hand-written shared file too; a float stored through an
  address with no pointer type (`*v`, `*(v)`, `*t.p` through an untyped field, `*(v + 4)`, `*(p + 4)`, `*(4 + p)` and
  `*((p) + 4)` on an allocated untyped local or a pointer's untyped copy, `*g` on an untyped global), through an integer
  pointer (`*v`, `v[i]`, `*(v + 1)`, v a `*i64`, `*u32` or `*u8`) or by store64 (`store64(p, x)` of an f32); Rust's cast
  `as f32` inside a comment's code span; and a comment that pairs the precisions (joined by and, or, to, into, vs,
  versus, `&`, an arrow (`->`, `-->`, `<-`, `=>`, `<=>`, `~>` and the like, or one character of Unicode's Arrows block
  or its long arrows: `→`, `⇒`, `⟶`) or a hyphen, in code spans, possessive, and wrapped across a paragraph of comment
  lines). A `: *T` fn's result is its typed pointer (`*f(p) = x` is accepted), an untyped global copy of a typed float
  global keeps its type, and a shared fn returning `*f32` with no twin is refused in a tier module. It holds the
  hand-written shared files (`mathx.cyr`, `crf32.cyr`, `main.cyr`, each `_shared.cyr`) to its type-aware check,
  accepting only their bit idioms (found per file: bit locals, bit parameters whose fn no other file names, word fns; a
  load only of a float's address; no hex literal inside a chain) and refusing an f64 passed to store32 there. It types
  each parenthesized group once, so its calls of `Typer.primary` grow linearly with an expression's nesting and its time
  no longer doubles per level: an 18-deep integer chain that took 15.8 s to check takes 0.1 s. `--self-test`: 253
  refused, 7 suite and 33 accepted forms, 62 refused and 20 accepted shared-file forms, 27 scratch-tree steps, a 24-deep
  chain within 4,000 typings. The mutants of rounds 1–8 and of the seven verifications: 301 of the 310 that apply make
  it fail; of the 9 survivors, 7 change no outcome a compiling form reaches and 2 change only forms a hostile author
  writes (port-parity.md §14.10).
- **scripts/probes/p0_forms** (M0 part 3b, bite 2) — 67 ids for gen_f64.py's rules: an untyped parameter (P0F-01.20,
  P0F-05.20, P0F_05_21, P0F-07.68–.69, P0F_07_76), an untyped global given an integer chain (P0F-01.21), a typed pointer
  beside an f32 (P0F-01.22), untyped globals that hold a float's word or keep a typed global's type (P0F-09.14–.20), a
  chain of float literals or a const given one, a negative float literal or a float const's name beside an f32
  (P0F-01.23–.28), into an f32 slot, with f32_from, and returned (P0F-07.89–.92, P0F-08.13), a named struct literal's
  field (P0F-07.70–.71, P0F_07_72), a `*i64`'s element and deref and a comparison's 0 or 1 (P0F-07.73–.75), the 0 or 1
  in parentheses, returned and `!`'s and an integer chain in parentheses (P0F-07.77–.80), a chain led by a parenthesized
  group and `~n` (P0F-07.81–.85), an i64 through a parenthesized address or a `: *f32` fn's result (P0F-07.86–.87), that
  fn's pointer into an f64 (P0F-07.88), and a float stored through an address with no pointer type, an integer pointer
  of each width, store64 or store32, a typed pointer right of an integer, and a `: *f32` fn's result (P0F-10.10–.32). 80
  facts and 252 lines, the same on the three targets.
- **cyrius.cyml**, **cyrius.lock** (M0 part 3b, bite 2) — patra 1.16.6 joined as the eighth optional dependency, under
  the feature `store` (`[deps.patra]`; D8, ADR 013), for probes P10 and P3. The seven bridges' siblings and patra are
  vendored into `lib/` with the stdlib leaves they include and locked by commit (58 sha256 lines: 8 bundles, 50
  leaves; P12); a plain build takes none of them. The siblings' repair releases are pinned by the re-pin (above;
  [dependency-watch.md](docs/development/dependency-watch.md), "Sibling repairs").
- **scripts/probes/run.sh** (M0 part 3b, bite 2) — P3, P10 and P12 join `PROBES` (9 probes). A probe's
  `<stem>.features` names the `cyrius.cyml` features every build of it takes; one naming every feature but `default`
  (P12) is a `[lib.full]` build, whose static-data advisory, at most one a build, is not counted as a warning, and its
  ok line prints the advisory's size (P12's builds print none since the sibling re-pin). A compiler message with no
  column (`:L: `, as for a call through a dyn with the wrong argument count) is read.
- **scripts/gates.sh** (M0 part 3b, bite 2) — step 0 also checks the lock with every optional feature on, before
  anything resolves; section 1 runs `p12_names.py --self-test` and `--check .`, and `p9_bundles.py --self-test` held to
  its floors (at least 198 cases and 108 mutants, every one caught); section 5 runs `p9_bundles.py --check` on the
  probe targets.
- **docs** (M0 part 3b, bite 2) — CLAUDE.md: P9 holds the static-data rule on the three targets, and a bundle that
  prints the advisory anyway is the maintainer's decision under L10; the forms `gen_f64.py --check` now refuses, and
  how it types untyped names. ADR 012: the hand-written shared files held to the type-aware check. ADR 013: P10's
  measurements (the `dyn` refusals, decision 5's saves on disk, a store closed with a transaction open, an id holding
  a NUL, an index on `id`). ADR 014: P9 has run. The port plan: §5 step 9's P9 and P12 rows and bite 2's note, row
  14 re-measured, L8 resolved upstream (tanmatra 2.1.0, not in the pin until the re-pin), L10 measured, L18 added.
  port-parity.md: §14.6–§14.10, §14's title widened to bite 2, and §8, §9, §13, §14.1, §14.4, §14.5 and §15 corrected.
  dependency-watch.md: patra as the eighth optional dependency, the toolchain pin move's stop of P12, and the sibling
  repairs, released, their re-pin then pending (done since: under Changed, above).
- **CLAUDE.md** (M0 part 3b, from probe P0's measurements) — the language rules corrected: an integer into a float
  slot warns only for a bare nonzero literal of magnitude below 2^52, its negation or an integer const, stored into a
  variable, parameter, field or element, and keeps its bits silently everywhere else; `f32_from(n)` reads an integer's
  bits as a binary64 (`f32_from(7)` is 0), so an integer converts with `_bhv_of_int(n)` or `f64_from(n)`; the hex
  threshold is the magnitude read as a signed i64; operator levels differ from Rust's (`a & b + c`); duplicates (the
  first struct wins, and an 8-byte field's type change is silent); `#inline`'s limits; no struct `Result` payload of
  any size; `p - n` scales; top-level `var g[N]` reserves N i64 slots; a captured f32 left of `*` multiplies bits.
- **scripts/gates.sh** (M0 part 3b) — clears every exported `CYRIUS_*` but `CYRIUS_HOME` (cycc reads some 45), writes
  the probes' twins before its lint loop (a fresh checkout linted P11's driver without its twin), runs `doc --check`
  on the probe files, and prints the tool versions it ran with.
- **scripts/gen_f64.py `--file`** (M0 part 3b) — takes IN and OUT from the root, writes a two-line header within
  lint's 120 columns (refused past it), refuses an OUT that is its IN (a link too), and is in the self-test (9 steps).
- **cyrius.cyml** — chrono joined `[deps] stdlib` for `clock_epoch_ns()` (ADR 014, Time 5), ahead of `time.cyr`, for
  probe P8; `gen_f64.py --build` grows by 32 bytes with it.
- **gate hardening** (M0 part 3a; three rounds of fault injection) — `rfc3339_ref.py --xcheck` no longer gates on
  selah's recorded Rust output (a differing row is counted, exit 0; ADR 014); `gen_ucd.py`, `rfc3339_ref.py` and
  `vendor_crmath.py` read their sibling checkouts at `refs/tags/` with every inherited `GIT_*` variable and the
  system and global git configuration removed, and `gen_ucd.py` and `rfc3339_ref.py` hold each file to a recorded
  sha256 (a tag can move), so a plain directory or a moved tag is "unverified", which the gate fails.
- **ADR 014** (M0 part 2c) — `time.cyr` takes two changes from selah's RFC 3339 reader, not one: selah accepts an
  instant that an offset moves past chrono's range (`+262142-12-31T23:59:59-00:01`), which chrono refuses as
  `Impossible`. Also the exact lowercase rule (Rust's table generator), `is_cased` as Lowercase ∪ Uppercase ∪ Lt, the
  Final_Sigma skip rule, Rust's other fast paths, an open question on leap seconds after a second other than :59, and
  corrected citations; ADR 009 row 16 to match.
- **src/crf32.cyr** — `_bhv64_cr_exp`, `_log`, `_sin` and `_cos` now quiet a signaling-NaN argument (`x + x`: sign and
  payload kept), as glibc 2.44, which 2.1.0 calls, does; they returned it unchanged, as the vendored kimiya 2.0.1 code
  did. A quiet NaN is returned unchanged. Cost on finite arguments, interleaved A/B on x86_64 over ten runs on a shared
  host: exp +0.76 ns per call (median, +1.7%), sin +2.4 ns (+2.6%); the run medians spread from +0.6 to +1.1 ns and
  from +1.3 to +3.3 ns. `scripts/oracle/cr_verify.py` gates the quiet bit on every target. (Retired at the sibling
  re-pin, above, when kimiya 2.0.2 took the quieting over, with the same bits.)
- **scripts/oracle/rustsrc.py** — every reader of `rust-old/` is a spec fact that answers from `spec_facts.txt` (D17).
  New readers: the public surface, the tests, the benches, the example, `Cargo.toml` and 2.1.0's bench runs. Its
  self-test has 194 checks (was 161).
- **scripts/oracle/gen.py** — reads the spec only through rustsrc's facts (`clamp_or_triples` asks `clamp_or_calls()`),
  and its root check needs only `cyrius.cyml`, so `--write` and `--check` run without `rust-old/`, with byte-identical
  output. `Tier` gains binary64 `sin` / `cos` hooks. The corpus and its digests are unchanged.
- **port plan** (M0 part 2b) — corrected in place, each marked *corrected* or *added 2026-12-07*: §3's "Where
  Cyrius beats 2.1.0" (2.1.0's binary64 calls, the decay's `exp2` in a release build, bhava's own class F figures);
  the library code lines (11,237; M3 1,284) wherever they appear; `src/<module>_shared.cyr` and the bundle listing
  as shared-file rules (§4.1); §7's open question settled (`gen_f64.py --build` in the gates from M0 part 3), and
  what `gen_f64.py --check` checks before M12, from M0 part 3 (§4.1, §7); the libm_model gates once `rust-old/` is
  gone, left to the maintainer (§7); §13's M0 row.
- **ADRs 008, 010 and 012** — D17's record and `BHAVA_SPEC`; what 2.1.0 calls (`exp2` and the constant folds at
  opt-level ≥ 1, `__powisf2` at opt-level 0, the exact libcalls) and class F (1)'s dependence on the build and glibc's
  ifunc variant; Decision 5's measurements, the signaling-NaN quieting and the NaN bits that differ from glibc's
  (pow(−NaN, odd y)'s sign, and the default NaN of an invalid operation); ADR 012 Decision 3's `--build` question
  settled (its M1a proposal still awaits the maintainer) and Decision 5 (`_shared.cyr`, the bundle listing).
- **CLAUDE.md** — the measured silent mixed-precision forms, which `gen_f64.py --check` refuses; the rule on builtin
  and `# f32` call results as operands; `# f32` on suite helpers too; sizes as `sizeof(…)` and floats in element-typed
  arrays; bitwise float equality in suites through `_bhv_total_key`; `BHAVA_SPEC` and the spec's facts.
- **scripts/oracle/README.md** — the four new tools: their commands, sections and file-table rows; glibc in
  `libm_model.py` only.
- **port plan** (M0 part 2a) — facts corrected in place from the survey and the ADR reviews, each marked *corrected
  2026-12-07*: 25 public constants (not 27), 128 serde types (121 public), the float-operation counts, patra 1.16.6's
  real 255-byte behaviour, the clock's `_at` twins, the bridge crossings, class C at the precision the operation runs
  in, the primitives' cost, no `as usize` from an f32; ledger rows L15–L17 added; the three proposals listed in its
  header.
- **CLAUDE.md** — an f32 compared with an f64 literal is silently misread (P1-04.40): every literal operand of an f32
  comparison is `f32_from(…)` or a typed f32; the shared files gen_f64.py never transforms (ADR 012).
- **CLAUDE.md** — rewritten for the port: this repo's process kept, the Rust rules in their Cyrius forms (plan §5
  step 2), the f32 conventions, the toolchain facts at the pin, and two rules from the maintainer (2026-12-07): the
  stdlib only as 6.7.18 vendors it, and every upstream draft checked against the target before it is filed.
- **roadmap** — rewritten for 3.x (plan §12): the port's milestones and 3.0.0 criteria; 2.1.0's breaking deferrals
  folded into 3.0.0; its model-accuracy backlog at 3.2.x; its future features kept under 3.3 onward.
- **port plan** — the start gate met; sharira at 2.1.1; the stdlib's pinned versions; crates.io's reverse
  dependencies; the §10 ledger re-checked against upstream: L1 (ganita 1.3.0), L6 (sakshi 2.6.0), L7 (bayan 1.11.2)
  and the first half of L9 (patra 1.17.0) are resolved upstream but not in 6.7.18's pin, so they keep their
  stand-ins and are not filed; every cyrius issue the ledger cites is still open.
- **README**, **CONTRIBUTING**, `state.md`, `dependency-watch.md`, the ADR and architecture indexes and `.gitignore`
  — for the Cyrius workflow.

### Fixed
- **README**: it listed four presets 2.1.0 does not have (BlueShirtGuy, Friday, Oracle, Scout; 2.1.0's are AGNOS and
  T.Ron) and twelve physiology functions (2.1.0 has eleven).
- **fuzz**: the readers of M3 parts 2 to 6 (the trigger, the state and its causes, the history, the memory bank,
  contagion, damping, the adaptive baseline, the action tendency) ran only on an input the MoodVector reader had
  accepted: 14 of 50,000, and they accepted none, so the entries above that say the harness reads them overstated it.
  They run on every input now, each has a seed, one seed in five goes in unedited, and the harness fails when any of
  its 27 readers accepts nothing. Every reader now accepts some input (19 to 5,913 of 50,000); no reader had a bug.

- **scripts/gen_f64.py `--self-test`** exited 2 and dropped its failures when the sample was refused on its scratch
  tree. A failed write step is now reported, the tree's later steps are skipped, and the exit is 1 (M0 part 3b, bite 2).
- **gen_ucd.py's self-test** ran git with the caller's environment: under an inherited `GIT_DIR` or `GIT_INDEX_FILE`
  (a git hook's, a linked worktree's) it committed and tagged into another repository. Every git call now runs without
  `GIT_*` variables, system or global configuration, or hooks (M0 part 3a).
- **scripts/oracle/gen.py**, **scripts/oracle/README.md** — they said a CR at the end of a `.cyr` comment line hides
  the next line from Cyrius. Measured at 6.7.18: a CRLF hides nothing, and a CR with no LF after it hides the code that
  follows it up to the next LF. Both now say so; `--check` already reported any CR in a generated file.
- **scripts/oracle/gen.py** — `math_rows` called MPFR's `sin` and `cos` directly instead of the tier's hooks, so
  `libm_model.py` could not put glibc's in their place (its hook check had to allow them as a known bypass). It calls
  `T64.sin` / `T64.cos`, and KNOWN_BYPASS is empty. The hook check also swaps `mpfr_ref._call` for a tripwire during
  its rerun, so any MPFR transcendental the model calls outside a hook stops it, one that feeds only a downstream row
  included (port-parity.md §6).
- **port plan**, **ADR 008**, `state.md` — 2.1.0's library code is 11,237 lines (M3 1,284), not 11,239 (1,286): the
  first count took mood/mod.rs's `#[cfg(test)]` and `mod tests;` for library code (D17's inventory).

### Removed

- The scaffold's getting-started guide and `docs/examples/.gitkeep` (not scaffolded empty: the migration guide and
  the example land at M11).

### Performance

- **_bhv64_cr_exp / _log / _pow / _sin / _cos** (the sibling re-pin) — with the signaling-NaN tests gone and the five
  `#inline` forwarders, interleaved against 9bfabfc on x86_64 ELF (the medians of two sessions of 15 rounds; a third
  session of 14 rounds gave the same direction and size): exp 47.3–47.5 → 43.2–43.7 ns (about −8%), log
  55.7–56.7 → 53.8–54.2 ns (about −3.5%), pow 137.1–137.2 → 133.4–133.7 ns (about −2.3%), sin 92.4–92.5 → 84.8–85.7 ns
  (about −7.8%), cos 90.4–90.8 → 85.4–85.9 ns (about −5.5%). `#inline` alone, against plain forwarders, accounts for
  about 1–5 ns of it. `_bhv_cr_expf`, `_logf` and `_powf` moved by less than 1 ns. aarch64 and PE are not measured.

## [2.1.0] — 2026-12-04

P(-1) hardening pass: Rust 1.100 / dependency refresh, a full audit of all 44 modules, and repair of
every non-breaking finding. Breaking follow-ups are tracked in the roadmap under "v3.0 — Deferred from
the 2026-12 Audit". Non-finite input handling follows [ADR-007](docs/adr/007-non-finite-input-policy.md).

### Security

- **deps** — `cargo audit`: 21 vulnerabilities → 0. The `ai` feature no longer pulls `tokio` or reqwest's
  default TLS/HTTP2/QUIC stack (h2, rustls, rustls-webpki, quinn-proto, quinn-udp, url, webpki-root-certs
  advisories). bhava never performed network I/O; `reqwest` is kept with `default-features = false` only so
  `BhavaError::Network` keeps its type.
- **sqlite** — `rusqlite` 0.39 → 0.43 (libsqlite3-sys 0.37 → 0.40) fixes RUSTSEC-2026-0459 (bundled SQLite CVE).
- **monitor** — `SentimentMonitor::feed` was quadratic (each sentence drained and re-scanned the whole
  buffer; a 1 MB burst effectively hung). Now linear, and an unterminated buffer is force-analyzed at 64 KiB.
- **storage** — `append_snapshot` allocated `seq` with a separate `SELECT MAX` + `INSERT` (two writers could
  collide); now a single `INSERT … SELECT`. `load_snapshots` limit no longer wraps `usize::MAX` to `-1`.
- **lints** — `unsafe_code = "forbid"` enforced via `[lints.rust]`.

### Changed

- **MSRV** 1.89 → **1.100** (edition 2024 unchanged). Required by the current AGNOS sibling crates.
- **deps** — bodh 1.0 → 1.1, jantu 1.1 → 1.2, jivanu 1.0 → 1.1, sangha 1.0 → 1.1, sharira 1.0 → 1.2,
  mastishk 1.0 → 1.3, tanmatra 1.2.0 → 1.2.1, chrono 0.4.45, serde 1.0.229, thiserror 2.0.21, reqwest 0.13.5.
- **features** — `chrono` is now only pulled in by `mood` (it was unused without it); `ai` no longer enables
  `serde_json` (unused outside tests).
- **mood** — `EmotionalState::stimulate` / `apply_trigger` now apply decay owed since `last_updated` before
  nudging (previously they reset the clock and silently discarded pending decay). Elapsed time is measured
  in microseconds (was truncated to whole milliseconds, slowing decay under high tick rates).
- **mood** — `MoodVector::dominant_emotion` ties resolve to the first emotion (`Joy` for a neutral mood;
  was `Frustration`). `reasoning` strategy ties likewise keep declaration order (Analytical).
- **mood** — `EmotionalState::add_active_cause` merges duplicate cause ids and caps at `MAX_ACTIVE_CAUSES` (64).
- **mood** — `EmotionalMemoryBank::default()` now has capacity `DEFAULT_MEMORY_CAPACITY` (64); it was 0.
- **mood** — `MoodHistory::state_distribution` is deterministic (ties keep first-seen order).
- **traits** — profile JSON is serialized in fixed `TraitKind::ALL` order (byte-stable; was HashMap order).
- **circadian** — chronotype phase shift sign fixed: EarlyBird now peaks ~2 h *before* Neutral and NightOwl
  ~2 h after (they were swapped). Docs now describe the actual curve (trough ~00:10, peak ~08:50).
- **sentiment** — negation is a 3-token window (was: cleared by any non-keyword word, so "not a good idea"
  scored positive), recognizes `n't`/`n’t` contractions and cannot/nothing/nobody/none/nowhere/without, and
  ends at `.,;:!?`. Custom lexicon words match case-insensitively. Sentence-level aggregate emotions are
  averaged (were summed while valence was averaged). `SentimentConfig` accepts partial JSON (`#[serde(default)]`).
- **microexpr** — leaked emotion keeps the felt sign (suppressed sadness leaked as joy).
- **relationship** — reciprocity normalizes by 3 (was 4, so the minimum was 0.25 instead of 0.0).
- **appraisal** — likelihood exactly 0.7 now produces Joy/Distress (fell between branches).
- **affective** — inertia is lag-1 autocorrelation per emotion dimension, averaged (Kuppens et al. 2010);
  it was computed on mood magnitude and lost the sign.
- **salience** — `salience_weighted_mood` is a true weighted average (clamped accumulation halved results);
  memory importance considers all six emotions (was joy/dominance only).
- **belief** — emotion-generated self tags (capable, flawed, vulnerable, blessed, suffering, unlucky,
  appreciative) now map to traits, so the memory → belief → self-model chain produces a non-zero
  `self_clarity`. World tags match the last `:` segment exactly (`other:justin:harmful` no longer matches
  "just"); benevolent/survivable/promising/disappointing now count.
- **actr** — negative-activation sources no longer drain their neighbours' boost; self-links are rejected.
- **psychology** — `RegulationStrategy::Accept` effectiveness 1.0 → 0.0 (bodh defines effectiveness as
  reduction of negative affect). `retrieval_probability` returns the formula's limits for ±∞ (was 0.5).
- **microbiology** — `herd_safety` now honors its documented [-0.3, 0.3] range and returns 0.0 on error;
  `temperature_stress` returns its documented 0.5 on error (was 1.0).
- **atomic_time** — `delta_seconds` counts time across a one-sided pause and returns 0 when mixing RealTime
  with Simulated timebases.
- **sociology** — `emotional_convergence` no longer clamps inputs to [0,1]; `clustering_coefficient` counts
  edges listed on either side and ignores self-loops; `shapley_values` returns empty on malformed input.
- **regulation** — `RegulatedMood.strategies` capped at `MAX_STRATEGY_HISTORY` (256).
- **growth** — `threshold` below 0.1 acts as 0.1 at use; zero-pressure traits never shift.
- **active_hours** — `end_hour` may be 24 (hour 23 was silently dropped).
- **storage** — SQLite connections wait up to 5 s on a locked database (`busy_timeout`); decode and DB
  errors in `load_*` are logged via `tracing::warn!` (no row data).
- **bench-history.sh** — runs on uncommitted trees are labeled `<sha>-dirty`.
- **CI** — actions bumped (checkout v7, upload-artifact v7, download-artifact v8, codecov v7,
  action-gh-release v3); per-feature isolation check with `-D warnings`; cargo-audit/llvm-cov via
  `taiki-e/install-action`; MSRV job on 1.100.

### Added

- **mood** — `EmotionalState::stimulate_at` / `apply_trigger_at` for simulation clocks; consts
  `MAX_ACTIVE_CAUSES`, `DEFAULT_MEMORY_CAPACITY`.
- **environment** — `environment_adjusted(...)` — pure, non-compounding replacement for `apply_environment`.
- **neuroscience** — `brain_adjusted(...)` — pure, non-compounding replacement for `apply_brain_state`.
- **regulation** — `MAX_STRATEGY_HISTORY`.
- **docs** — [ADR-007](docs/adr/007-non-finite-input-policy.md) non-finite input policy; testing guide
  robustness-regression pattern; refreshed dependency watch.
- 156 regression tests (1331 → 1487).

### Deprecated

- **environment** — `apply_environment`: multiplies persistent rates in place and nudges the baseline, so
  calling it every tick (as previously documented) compounds geometrically. Use `environment_adjusted` on
  base states.
- **neuroscience** — `apply_brain_state`: same compounding defect; use `brain_adjusted`.

### Fixed

- **non-finite inputs** (ADR-007) — `MoodVector::set` rejects NaN (a single NaN previously poisoned the mood
  permanently); `decay`/`blend` treat NaN factors as no-ops; `set_decay_half_life` rejects NaN;
  `apply_decay` ignores invalid deserialized half-lives. NaN-safe clamping (`clamp_or`) at every bridge
  boundary and public parameter in compat, psychology, sociology, physiology, microbiology, neuroscience,
  atomic_time, zodiac, energy, circadian, flow, intuition, preference, aesthetic, display_rules, contagion,
  regulation, relationship, proximity, rhythm, growth, appraisal, monitor, ai, spirit, curves.
- **serde invariants** — `MoodVector` deserialization clamps and sanitizes; `EmotionalMemoryBank`,
  `MoodHistory`, `ActivationStore`, `PreferenceStore` and `BeliefSystem` enforce `capacity ≥ 1` and truncate
  oversized payloads; pub-field configs (growth, monitor, intuition, flow, contagion, damping, zodiac aspects)
  are clamped at use.
- **mood** — `group_mood` clamped its running sum (3 × 0.9 averaged to 0.33); `recall_biased` amplifier was
  [0, 1] instead of the documented [0.5, 1.5]; `recall_congruent` sort could panic on NaN scores;
  `EmotionalMemoryBank::decay(NaN)` wiped the bank; `DampedResponse::step` diverged to ∞ for large `dt`
  (now sub-stepped within the integrator's stability region).
- **traits** — compatibility returned 1.0 ("identical") when only one profile was all-Balanced (now 0.5);
  `mutate_toward` could jump two levels at rate < 0.5 despite its docs; NaN rate/blend factor reset traits;
  `from_markdown` parsed description lines starting with `| ` as trait rows; `unreachable!()` removed.
- **archetype** — validation lengths count characters, not UTF-8 bytes.
- **types** — `evict_min` always evicted index 0 when its score was NaN.
- **regulation** — strength/reduction > 1 inverted emotions.
- **environment / neuroscience** — `mood_from_brain` bypassed clamping (struct literal).
- **physiology** — `pain_intensity` exceeded 1.0; `arousal_from_heart_rate` could go negative; doc examples
  corrected.
- **psychology** — `mood_from_affect` unbounded for |valence| > 1.
- **zodiac** — `apply_aspects` trusted `strength` (10.0 made growth thresholds negative); compile-time
  `ALL.len() == COUNT` assertions.
- **overflow** — u32 sums/counts in belief, aesthetic, relationship, sentiment and actr now saturate or
  widen (debug-build panics on large deserialized counts).
- **features** — `instinct` or `psychology` without `archetype` failed to compile (`identity_alignment` is
  now gated on `archetype`); unused-import/macro/dependency warnings in single-feature builds removed.
- **clippy 1.100** — `unnecessary_sort_by` in `MoodHistory::state_distribution`.
- **docs** — circadian trough/peak, display-rule presets, energy recovery modifier, appraisal
  Relief/Disappointment (reserved), zodiac Pluto/Chiron (reserved), neuroscience burnout/endorphins,
  environment pressure (MSLP) and heat-index citation (Rothfusz), `AiConfig` (consumer-side), `apply_rhythms`
  (not idempotent), `MoodState::Calm`, `trait_count`.

### Performance

Full suite recorded in `bench-history.csv` (before `46e5849`, after `46e5849-dirty`, Rust 1.100). The host
was shared with other workloads, so unchanged benchmarks drifted ±30–50% between runs; the figures below
come from an interleaved A/B (before, after, before, after) and only list changes consistent across rounds.

- belief/world_model_update: ~1.44 µs → ~139 ns (−90%) — exact last-segment tag match instead of per-belief `to_lowercase` + substring scans
- serde/personality_serialize: ~1.06 µs → ~551 ns (−48%) — `collect_map` in fixed order instead of building a `HashMap`
- zodiac/manifest_full: ~1.83 µs → ~1.03 µs (−43%) — `write!` into a pre-sized buffer, inlined chart setters
- monitor/feed: quadratic → linear in buffered bytes (asymptotic; short-sentence bench within noise)
- Costs of correctness fixes (accepted): sociology/clustering_coefficient ~105 → ~350 ns (edge dedup);
  mood/damped_step ~3.0 → ~5.3 ns (stability sub-stepping, with a single-step fast path);
  neuroscience/mood_from_brain ~3.6 → ~12 ns and mood/contagion ~4.3 → ~12 ns (per-field NaN-safe clamps);
  archetype/validate counts characters instead of bytes (O(n)); atomic_time/delta_seconds ~1.0 → ~2.4 ns
- psychology/base_level_activation ~95 → ~290 ns — bhava code unchanged; delegates to bodh (1.0 → 1.1)
- New: environment/environment_adjusted ~23 ns, neuroscience/brain_adjusted ~46 ns

## [2.0.0] — 2026-04-01

Zodiac manifestation engine, type safety, and infrastructure hardening for v2.0.

### Breaking

- **energy** — `EnergyState.energy` field type changed from `f32` to `Normalized01`. Migration: use `.get()` to extract f32, `Normalized01::new(v)` to construct.
- **stress** — `StressState.load` field type changed from `f32` to `Normalized01`. Same migration.
- **salience** — `SalienceScore.urgency` and `SalienceScore.importance` field types changed from `f32` to `Normalized01`. Same migration.
- **eq** — `EqProfile` branch fields (`perception`, `facilitation`, `understanding`, `management`) changed from `f32` to `Normalized01`. Same migration. Return types of `overall()`, `get()`, and bonus methods unchanged (still `f32`).
- **preference** — `PreferenceEntry.valence` field type changed from `f32` to `Balanced11`. Migration: use `.get()` to extract f32, `Balanced11::new(v)` to construct.
- **presets** — BlueShirtGuy, Friday, Oracle, Scout removed in v1.8; AGNOS + T.Ron remain

### Added

- **`zodiac` module** — zodiac manifestation engine (feature: `traits`)
  - `ZodiacSign` enum (12 signs) with `ALL`, `COUNT`, `index()`, `midpoint_degrees()`
  - `Element` enum (Fire/Water/Earth/Air) with `sign_element()` mapping
  - `Modality` enum (Cardinal/Fixed/Mutable) with `sign_modality()` mapping
  - `sign_profile()` — produce a `PersonalityProfile` from any zodiac sign (12 presets)
  - `Planet` enum (14 planets) with `ALL`, `COUNT`, `is_inner()`
  - `NatalChart` — builder with fluent API (`.sun()`, `.moon()`, ..., `.chiron()`) + generic `.place()`
  - `ManifestedProfile` — full output struct from chart manifestation:
    - Sun → `PersonalityProfile` (core traits)
    - Moon → `MoodVector` baseline (element-based emotional reactivity)
    - Rising → `CulturalContext` display rules (element-based expression style)
    - Mercury → `ReasoningStrategy` (modality/element-based cognition)
    - Venus → `Spirit` (element-based passions/inspirations/pains)
    - Mars → `EnergyState` (element-based drive/drain/recovery)
    - Jupiter → `GrowthLedger` (element-based adaptation speed)
    - Saturn → `StressState` (element-based endurance/thresholds)
    - Neptune → `EqProfile` (element-based EQ branch emphasis)
    - Uranus → `FlowState` (element-based flow entry/disruption)
    - North Node → `PreferenceBias` (element-based preference formation)
    - South Node → ACT-R memory params (element-based decay/recency)
  - `AspectKind` enum (Conjunction/Sextile/Square/Trine/Quincunx/Opposition)
  - `Aspect` struct with planet pair, kind, orb, and strength
  - `detect_aspects()` — whole-sign aspect detection between all placed planets
  - `apply_aspects()` — cross-module effects (Mars-Saturn energy/stress tension, Sun-Moon harmony, Mercury-Jupiter learning, Venus-Moon trust, Mars-Uranus flow, Saturn-Neptune recovery)
  - 8 criterion benchmarks: sign_profile (~21 ns), sign_element (~0.5 ns), sign_modality (~0.5 ns), detect_aspects (~577 ns), manifest_full (~923 ns), manifest_sun_only (~119 ns)
- **types** — new `types` module with type-safety primitives (always available, no feature gate)
  - `Normalized01(f32)` — value clamped to [0.0, 1.0] with `new()`, `get()`, serde-transparent, constants `ZERO`/`HALF`/`ONE`
  - `Balanced11(f32)` — value clamped to [-1.0, 1.0] with `new()`, `get()`, serde-transparent, constants `MIN`/`ZERO`/`MAX`
  - `ThresholdClassifier<L>` — classify f32 values into discrete levels via static thresholds
  - `evict_min()` — remove element with minimum score from a Vec (swap_remove, O(n))
- **curves** — new `curves` module with decay/recovery abstractions
  - `DecayCurve` trait — `decay_factor(elapsed) -> f64`
  - `ExponentialDecay` — half-life parameterized exponential decay
  - `LogisticCurve` — sigmoid with configurable midpoint and steepness
- **macros** — `impl_display!` macro for enum Display impls with explicit string mapping
- **mood** — `MoodVector::iter()` — zero-alloc iterator over `(Emotion, f32)` pairs
- **mood** — `MoodVector::dot()` — dot product between two mood vectors
- **mood** — `MoodVector::magnitude()` — Euclidean norm (alias for `intensity()`)

### Changed

- **energy** — `EnergyState::level()` now uses `ThresholdClassifier` internally
- **salience** — `SalienceScore::level()` now uses `ThresholdClassifier` internally
- **eq** — `EqProfile::level()` now uses `ThresholdClassifier` internally
- **actr** — `ActivationStore::evict_lowest()` now delegates to `evict_min()`
- **preference** — `PreferenceStore::evict_weakest()` now delegates to `evict_min()`
- **mood** — `MoodVector::dominant_emotion()` refactored to use `iter()`
- 22 enum `Display` impls replaced with `impl_display!` macro calls (identical output)
- 12 unused `use std::fmt` imports removed (macro uses `::core::fmt` internally)

### Fixed

- **types** — `Normalized01::new()` and `Balanced11::new()` now handle NaN and infinite inputs (mapped to 0.0 instead of propagating)
- **types** — `Normalized01` and `Balanced11` deserialization now clamps out-of-range values (previously raw f32 could bypass invariant via `#[serde(transparent)]`)
- **curves** — `ExponentialDecay` deserialization now recomputes `lambda` from `half_life` (previously could deserialize inconsistent state)

### Performance

- types/normalized01_new: ~1.7 ns
- types/balanced11_new: ~0.7 ns
- zodiac/sign_profile: ~21 ns
- zodiac/detect_aspects (13 planets): ~577 ns
- zodiac/manifest_full (13 planets + aspects): ~923 ns
- curves/exponential_decay: ~4.5 ns
- curves/logistic_evaluate: ~4.5 ns

### Infrastructure

- **release workflow** — benchmark job runs `bench-history.sh` and attaches `bench-history.csv` + `BENCHMARKS.md` as release assets
- **bench-history.sh** — supports `BENCH_SAMPLES` env var (default 100, CI uses 10), shows sample count in output

## [1.8.0] — 2026-04-01

Neuroscience bridge — brain chemistry pressing on emotion and personality.

### Added

- **`neuroscience` feature** — optional mastishk neuroscience integration via `neuroscience` module
  - `mood_from_brain()` — serotonin→joy baseline, NE→arousal, amygdala fear→trust/dominance, anxiety→frustration, seasonal modifier (SAD)
  - `stress_from_brain()` — cortisol amplifier (1.0–3.0×) + rumination chronic input + endorphin recovery boost (1.0–2.0×)
  - `energy_from_brain()` — sleep debt→drain, sickness→fatigue, sympathetic→short-term boost, sleep stage→recovery rate
  - `flow_from_brain()` — ACh + PFC executive control + working memory lower flow threshold; anxiety/drowsiness/sickness raise it
  - `growth_from_brain()` — BDNF neuroplasticity + hippocampus learning rate + sleep consolidation → trait pressure multiplier
  - `regulation_from_brain()` — meditation boost (1.0–2.0×) + PFC executive control + HRV vagal tone → regulation effectiveness
  - `salience_from_brain()` — amygdala emotional salience + NE arousal → salience sensitivity amplifier
  - `apply_brain_state()` — convenience function applying all brain effects to EnergyState, StressState, MoodVector in one call
  - Consumes mastishk's `BrainMoodEffect` (27 neural outputs) via pure mapping functions
  - 18 unit tests + 7 doc tests covering all bridge functions, clamping, edge cases, serde roundtrips
  - 5 criterion benchmarks: mood (~2.3 ns), stress (~2 ns), energy (~2.3 ns), flow (~1.7 ns), apply_all (~11 ns)
  - New dependency: `mastishk = "1"` (feature-gated, optional)

### Changed

- **presets** — removed BlueShirtGuy, Friday, Oracle, Scout consumer presets; added AGNOS system voice preset. Presets now: AGNOS + T.Ron (ecosystem personalities only, consumers define their own)

## [1.7.0] — 2026-03-31

Atomic time awareness — physical time grounding for simulation-aware modules.

### Added

- **`atomic_time` feature** — optional tanmatra atomic time integration via `atomic_time` module
  - `simulation_seconds()` / `simulation_hours()` / `simulation_days()` — elapsed simulation time extraction from `TimeContext`
  - `time_multiplier()` — current simulation speed (1.0 = real-time, 0.0 = paused, >1.0 = fast-forward)
  - `is_paused()` — pause detection for freezing all time-dependent state
  - `growth_rate_scale()` / `decay_rate_scale()` — multipliers for trait pressure, belief erosion, memory decay that scale with simulation speed
  - `circadian_hour_of_day()` — simulation-time hour wrapped to 0.0–24.0 for circadian phase
  - `circadian_day_fraction()` — normalized day phase (0.0 = midnight, 0.5 = noon)
  - `delta_seconds()` / `delta_hours()` — elapsed simulation time between two `TimeContext` snapshots, returns 0.0 if either is paused
  - Re-exports tanmatra's `TimeContext` and `SimulationClock` for consumer convenience
  - 15 unit tests + 4 doc tests + 2 serde roundtrip tests
  - 4 criterion benchmarks: simulation_seconds (~1.3 ns), circadian_hour (~1.9 ns), growth_rate_scale (~0.5 ns), delta_seconds (~0.9 ns)
  - New dependency: `tanmatra = "1.2"` (feature-gated, optional)

## [1.6.0] — 2026-03-31

Environmental reactivity — the physical world pressing on emotion.

### Added

- **`environment` module** — environmental reactivity system (feature: `mood`)
  - `Environment` struct — 8 physical parameters (temperature, humidity, pressure, light, noise, wind, air quality, altitude) + `WeatherCondition` enum
  - `WeatherCondition` enum — Clear, Overcast, Fog, Rain, Snow, Storm (`#[non_exhaustive]`, serde, Display)
  - `EnvironmentalEffect` struct — 9 multipliers/offsets for energy drain/recovery, stress accumulation, alertness, flow disruption, mood baselines (joy, arousal, trust), salience range
  - `environmental_modifiers()` — pure function mapping Environment + optional PersonalityProfile → EnvironmentalEffect
    - Temperature: heat stress (>35°C apparent) increases energy drain/stress, cold (<0°C) increases drain
    - Humidity × heat compound: accelerated stress above 30°C/60% RH
    - Barometric pressure: low pressure → anxiety nudge (arousal↑, trust↓), sensitivity-amplified
    - Light: <100 lux → drowsiness (alertness↓), >10k lux → alertness boost
    - Noise: >70 dB → stress + flow disruption, >55 dB sustained → flow impairment
    - Wind: >10 m/s → energy drain from exposure
    - Air quality: AQI >150 → reduced recovery, elevated stress
    - Altitude: >2500m → energy drain, reduced recovery (O₂)
    - Weather conditions: Clear → joy nudge, Fog → salience reduction, Rain → personality-dependent calm/anxiety, Storm → stress + arousal + flow disruption
  - `apply_environment()` — convenience function mutating EnergyState, StressState, MoodVector directly
  - Personality modulation via 4 trait axes:
    - High Patience → heat/noise tolerance (dampens stress accumulation)
    - High Sensitivity (inverse Patience + Empathy) → weather-reactive, barometric anxiety
    - High Resilience (Confidence) → all environmental stress dampened (0.7–1.3× factor)
    - High Curiosity → rain/fog as interesting not stressful
  - `Environment::heat_index()` — Rothfusz/NWS regression for apparent temperature above 27°C
  - `Environment::wind_chill()` — Environment Canada/NWS formula below 10°C
  - `Environment::apparent_temperature()` — unified heat index / wind chill
  - 6 factory presets: `comfortable_indoor`, `hot_summer_day`, `cold_winter_night`, `storm`, `office`, `forest`
  - All multipliers clamped to sane ranges (energy drain 0.5–3.0×, recovery 0.3–1.5×, etc.)
  - 26 unit tests + 4 doc tests covering all environmental factors, edge cases, serde roundtrips
  - 6 criterion benchmarks: modifiers_indoor (~14 ns), modifiers_storm (~28 ns), apply_environment (~22 ns), heat_index (~3 ns), wind_chill (~6 ns)
  - Zero new dependencies — uses existing mood, energy, stress, traits modules

## [1.4.0] - 2026-03-30

Sharira physiology + Jivanu microbiology bridge modules — the body presses on emotion.

### Added

- **`physiology` feature** — optional sharira body/biomechanics integration via `physiology` module
  - 12 bridge functions connecting sharira's body state to bhava's emotion/personality systems
  - Fatigue capacity → mood (irritability, reduced joy, despondency)
  - Fatigue capacity → energy drain multiplier
  - Joint constraint violation → stress input (sigmoid), pain intensity (logarithmic saturation)
  - Stability margin → anxiety mood shift (balance confidence / falling panic)
  - Muscle activation level → energy exertion rate (quadratic)
  - Body mass → basal metabolic rate via Kleiber's law (sharira::bridge)
  - Morphology mass factor → dominance/confidence bias
  - Gait speed → physiological arousal (sigmoid), gait type → emotional valence
  - Allometric heart rate → baseline arousal (log scale)
- **`microbiology` feature** — optional jivanu microbial/immune system integration via `microbiology` module
  - 10 bridge functions connecting jivanu's biological state to bhava's emotion systems
  - Infected fraction → sickness behavior mood (cytokine-driven: fatigue, anhedonia, withdrawal)
  - SEIR exposed + infected → normalized severity
  - Recovered fraction → mood restoration boost
  - Infected fraction → immune energy drain multiplier (1.0–3.0)
  - R0 (beta, gamma) → social withdrawal pressure via jivanu::epidemiology
  - Vaccination coverage + R0 → trust/safety feeling via herd immunity threshold
  - Growth rate fraction → metabolic energy efficiency
  - Cardinal temperature model → thermal discomfort/stress via jivanu::growth
  - Emax pharmacological model → cognitive effect via jivanu::metabolism
  - Drug concentration / EC50 → sedation level

### Changed

- `full` feature flag now includes `physiology` and `microbiology`

### Stats

- 1117 tests (1019 unit + 35 integration + 63 doc) — up from 1051
- 37 modules (up from 35)
- Zero `unwrap()`/`panic!()`/`unsafe` in library code
- Zero clippy warnings

## [1.3.0] - 2026-03-30

Bodh psychology math + Sangha sociology math bridge modules — backing existing bhava systems with validated computational models from sibling AGNOS crates.

### Added

- **`psychology` feature** — optional bodh psychology math integration via `psychology` module
  - 14 bridge functions connecting bodh's validated psychology formulas to bhava's emotion/personality systems
  - Affect ↔ MoodVector conversion, circumplex emotion classification (Ekman's 6 basic emotions)
  - Scherer stimulus evaluation check (SEC) appraisal enrichment — OCC → Scherer → Affect pipeline
  - Gross regulation meta-analytic effectiveness coefficients (Suppress: 0.30, Reappraise: 0.85, Distract: 0.45)
  - Big Five → OceanScores mapping, Cronbach's alpha trait reliability measurement
  - ACT-R base-level activation and softmax retrieval probability (Anderson's equations)
  - Yerkes-Dodson arousal-performance inverted-U curve
  - Mood-congruent memory retrieval bias, Kelley covariation attribution model
- **`sociology` feature** — optional sangha sociology math integration via `sociology` module
  - 12 bridge functions connecting sangha's computational sociology to bhava's social/group systems
  - Hatfield emotional contagion model — network-based emotional mimicry propagation
  - Linear mood diffusion with neutral-decay, epidemic threshold computation (largest eigenvalue)
  - Network clustering coefficient, Dunbar intimacy layers (5/15/50/150)
  - Asch conformity pressure model, social proof adoption weight
  - Ringelmann social loafing (effort loss in groups), Janis groupthink risk assessment
  - Wisdom of crowds aggregation (mean/median/trimmed), Shapley value fair allocation
- **benchmarks** — 4 new benchmark groups: psychology (affect conversion, ACT-R, Yerkes-Dodson), sociology (Hatfield contagion, Shapley, clustering, groupthink)

### Changed

- `full` feature flag now includes `psychology` and `sociology`

### Stats

- 1051 tests (974 unit + 35 integration + 42 doc) — up from 972
- 134 criterion benchmarks across 34 groups (up from 126 across 32)
- 35 modules (up from 33)
- Zero `unwrap()`/`panic!()`/`unsafe` in library code
- Zero clippy warnings

## [1.2.0] - 2026-03-27

Aesthetic attribution, crate-wide tracing, and performance hardening.

### Breaking

- **belief** — `beliefs_of_kind()` now returns `impl Iterator<Item = &Belief>` instead of `Vec<&Belief>`. Migration: callers using `.len()` should use `.count()`; callers that need random access should `.collect::<Vec<_>>()` at the call site.
- **belief** — `Belief.source_memories` field type changed from `Vec<String>` to `VecDeque<String>`. Migration: replace `.as_slice()` with `.make_contiguous()`, or iterate instead of indexing.
- **intuition** — `synthesize_intuition()` now takes an additional `&AestheticSignals` parameter before `&IntuitionProfile`. Migration: pass `&AestheticSignals::default()` to preserve existing behavior.

### Added

- **aesthetic** — new module: aesthetic attribution via repeated exposure to art, music, beauty
  - `AestheticDimension` enum: Beauty, Harmony, Sublimity, Meaning, Novelty
  - `AestheticProfile` — per-dimension preference learning with mere-exposure effect (Zajonc)
  - `crystallize_beliefs()` — aesthetic preferences above threshold become world/self beliefs
  - `aesthetic_trait_pressure()` — sustained exposure creates Creativity, Curiosity, Empathy pressure
  - `aesthetic_mood_shift()` — maps aesthetic dimensions to Joy, Interest, Trust, Arousal
  - `aesthetic_intuition_signal()` — feeds aesthetic sensitivity into intuition synthesis
- **intuition** — `SignalSource::AestheticSensitivity` variant for aesthetic-driven intuition signals
- **tracing** — new `tracing` feature flag with `tracing` 0.1 optional dependency
  - ~160 public functions instrumented with `#[cfg_attr(feature = "tracing", tracing::instrument(skip_all))]`
  - Zero overhead when feature is disabled (compile-time elimination)
  - Spans auto-named from function signatures for structured observability

### Performance

- **belief** — `coherence()`: O(n^2) pairwise scan replaced with O(n) single-pass grouping by kind
- **belief** — `beliefs_of_kind()`: returns lazy iterator instead of collecting into Vec (zero allocation)
- **belief** — `add_source_memory()`: `Vec::remove(0)` O(n) shift replaced with `VecDeque::pop_front()` O(1)

### Changed

- `tracing` added to `full` feature flag

### Stats

- 972 tests (921 unit + 35 integration + 16 doc)
- 126 criterion benchmarks across 32 groups
- 33 modules
- Zero `unwrap()`/`panic!()`/`unsafe` in library code
- Zero clippy warnings

## [1.1.1] - 2026-03-26

Jantu 1.0.0 creature behavior integration — 15 bridge functions connecting animal instincts to human personality.

### Added

- **`instinct` feature** — optional jantu creature behavior integration via `compat` module
  - Jantu dependency on crates.io (`version = "1"`, `default-features = false`, no_std compatible)

#### Core Bridges
- **compat** — `mood_from_threat_response()` — maps fight/flight/freeze/fawn to PAD mood dimensions
- **compat** — `load_from_stress()` — converts jantu's two-tier stress model to bhava allostatic load input
- **compat** — `mood_shift_from_instinct()` — maps jantu instinct urgency to emotion dimensions
- **compat** — `dominance_from_rank()` — feeds jantu hierarchy position into bhava dominance
- **compat** — `instinct_layer_score()` — provides Layer 1 (Instinct) score for the intuition system

#### Contagion & Social
- **compat** — `mood_from_contagion()` — maps jantu emotional contagion pressure (Fear/Aggression/Calm/Excitement) to bhava mood shift
- **compat** — `trust_from_cohesion()` — converts jantu group cohesion to bhava trust delta for relationship system
- **compat** — `mood_from_territorial()` — maps territorial aggression response to dominance/frustration mood shift

#### Learning & Memory
- **compat** — `reactivity_from_habituation()` — converts jantu habituation response multiplier to emotional reactivity scalar (0.0–2.0)
- **compat** — `actr_seed_from_memory()` — extracts valence/strength from jantu memory traces for bhava ACT-R activation system

#### Environment & Body
- **compat** — `stress_from_landscape()` — converts jantu perceived risk (landscape of fear) to bhava stress input with quadratic nonlinearity
- **compat** — `energy_drain_from_drives()` — maps active jantu instinct drives to bhava energy exertion (rest drive reduces drain)
- **compat** — `alertness_from_activity()` — bridges jantu circadian activity level to bhava alertness via smoothstep

#### Genetics → Personality
- **compat** — `TraitSeeds` struct — 7 personality trait seed values derived from animal behavioral genome
- **compat** — `trait_seeds_from_genome()` — maps jantu's 5-axis behavioral genome (aggression, boldness, sociability, activity, exploration) to 7 bhava personality dimensions (warmth, empathy, patience, confidence, curiosity, risk_tolerance, directness)

#### Signals
- **compat** — `mood_from_signal()` — converts received jantu signals (Alarm, MatingCall, Submission, Threat, Contact, FoodCall, etc.) to mood shifts with honesty-modulated intensity

### Stats

- 936 tests (885 unit + 35 integration + 16 doc) — up from 875
- 46 tests in `compat` module, 16 doc-tests
- 15 bridge functions
- Zero clippy warnings
- No breaking changes — patch release

## [1.1.0] - 2026-03-25

Belief system, intuition engine, personal/social emotion classification, and shadow beliefs.

### Added

#### Belief Module (`belief`)
- **belief** — Schema theory (Beck, Piaget) for belief formation from emotional patterns
  - `BeliefKind` — four categories: SelfBelief ("I am..."), WorldBelief ("The world is..."), OtherBelief ("X is..."), UniversalBelief ("Everything is...")
  - `Belief` — individual belief with conviction (asymptotic growth), evidence tracking, source memory provenance, suppression depth
  - `BeliefSystem` — capacity-bounded belief store with reinforcement, challenge, decay, and coherence scoring
  - `SelfModel` — emergent bottom-up self-concept derived from self-beliefs, mapped to trait dimensions
  - `WorldModel` — emergent worldview tracking trust (safe vs hostile) and meaning (purposeful vs random) axes
  - `InsightEvent` — detects moments when self-knowledge and world-knowledge resonate ("as above, so below")
  - Understanding chain: `self_understanding()` -> `cosmic_understanding()` -> `check_insight()`
  - Integration: `belief_trait_pressure()`, `appraisal_bias()`, `identity_alignment()`

#### Personal vs Social Emotions & Shadow Beliefs (`belief`)
- `EmotionCategory` — classifies OCC emotions as Personal (about events) or Social (about standards/relationships)
- `classify_emotion()`, `emotion_to_belief_kind()`, `emotion_to_belief_tag()` — maps emotions to belief formation
- `apply_emotion_to_beliefs()` — main integration: emotion + suppression -> belief with appropriate kind/tag/conviction
- `Belief.suppression_depth` — tracks how deeply suppressed a belief is (0.0 conscious to 1.0 fully shadow)
- `reinforce_or_create_with_suppression()` — creates beliefs with suppression tracking, blends on reinforcement
- `shadow_beliefs()` — extracts shadow beliefs for intuition synthesis
- Shadow beliefs decay at half rate — what you deny persists longer

#### Intuition Module (`intuition`)
- **intuition** — Subconscious pattern integration: gut feelings from converging subsystems
  - `SignalSource` — which subsystem contributed (MemoryActivation, SomaticMarker, MicroExpressionLeak, EmotionalComplexity, PerceptualSensitivity)
  - `KnowingLayer` — five layers of knowing: Instinct (scaffold), Conditioning, Belief, Intuition, Insight
  - `LayerCharacteristics` — speed, accuracy, explainability per layer
  - `IntuitiveSignal` — a gut feeling with tag, valence, strength, sources, and confidence gap
  - `IntuitionProfile` — entity's intuitive capacity (sensitivity, integration_depth, trust_in_intuition), derivable from personality
  - Composable input types: `ActivationSignals`, `SalienceSignals`, `MicroExpressionSignals`, `AffectiveSignals`, `PerceptionSignals`
  - `synthesize_intuition()` — core algorithm: 1 source = noise, 2 = coincidence, 3+ = intuition (geometric mean convergence)
  - `active_layer()` — determines which knowing layer is currently dominant
  - `shadow_belief_signals()` — converts shadow beliefs into intuition inputs
  - `should_override_reasoning()` — when gut feelings should override conscious analysis

### Quality
- 875 tests (839 unit + 35 integration + 1 doc) — up from 785
- 119 criterion benchmarks across 30 groups — up from 105 across 27
- Zero `unwrap()`/`panic!()` in library code
- Zero `unsafe` code
- Full cleanliness pass: fmt, clippy, audit, deny, doc all clean

## [1.0.0] - 2026-03-24

First stable release. API surface locked under semver. 30 modules, 785 tests, 105 benchmarks across 27 groups.

### API Stability
- All public types committed to semver compatibility
- `#[non_exhaustive]` on all public enums for forward-compatible extension
- `#[must_use]` on all pure functions

### Fixed (from v1.0 audit)
- Eliminated `unwrap()` in `EmotionalMemoryBank::record()` eviction — now handles NaN gracefully via `unwrap_or(Ordering::Equal)`
- Eliminated `unwrap()` in `action_tendency()` — now returns `ActionTendency::Neutral` on empty candidates
- Added `PartialEq` to `OceanScores` and `DisplayRule` for comparison support
- Added `Serialize`/`Deserialize` to `SentimentMonitor` for streaming state persistence
- Added `#[inline]` + `#[must_use]` to `TraitLevel::numeric()` and `TraitLevel::normalized()` (cascading 30-60% speedup on OCEAN/personality paths)
- Added `#[must_use]` to `MoodHistory::state_distribution()`, `deviation_trend()`, `average_deviation()`, `len()`, `is_empty()`
- Completed truncated test `test_amplifier_neurotic_amplifies_negative`

### Quality
- 785 tests (749 unit + 35 integration + 1 doc)
- 105 criterion benchmarks across 27 groups
- Zero `unwrap()`/`panic!()` in library code
- Zero `unsafe` code
- Full P(-1) scaffold hardening pass: fmt, clippy, audit, deny all clean

## [0.24.3] - 2026-03-24

14 new modules completing the v1.0 roadmap. Mood test suite extracted to dedicated file. P(-1) scaffold hardening pass.

### New Modules

#### Rhythms & Cycles
- **rhythm**: Ultradian (90-120 min BRAC), seasonal (SAD sensitivity), and biorhythm (incommensurate sine waves for NPC individuation) cycles. `apply_rhythms()` convenience composer. Division-by-zero guards on all periods.
- **energy**: Depletable energy resource with Banister fitness-fatigue impulse-response model. Cognitive performance sigmoid. Gates flow state entry and regulation effectiveness. Personality-derived recovery/drain rates.
- **circadian**: Dual-cosine 24-hour alertness cycle (Borbely two-process) with post-lunch dip. 5 chronotypes (EarlyBird to NightOwl). Modulates baseline mood, decay rate, and energy recovery. Personality-derived chronotype.
- **flow**: Csikszentmihalyi flow state detector with 4-phase state machine (Inactive → Building → Active → Disrupted). 6 threshold conditions (interest, frustration, arousal band, dominance, energy, alertness). Builds slowly, breaks instantly. Performance bonus (1.1-1.3×), energy drain reduction (0.5×), stress shielding (0.3×).

#### Behavioral Depth
- **eq**: Mayer-Salovey four-branch emotional intelligence (Perception, Facilitation, Understanding, Management). Hierarchically weighted overall score. Bonus multipliers for micro-expression detection, regulation effectiveness, stress recovery, contagion resistance, appraisal accuracy. Personality-derived baseline.
- **display_rules**: Matsumoto cultural display rules framework. 5 rule types (Amplify, DeAmplify, Mask, Neutralize, Qualify). Applies to regulation's felt/expressed split. `cultural_distortion()` metric. 5 preset contexts (professional, formal, celebration, mourning, adversarial).
- **microexpr**: Ekman micro-expression detection during emotional suppression. Leak intensity scales with suppression gap × felt intensity. Stress-modulated and personality-modulated variants. Summary leak vector for NPC renderers.
- **affective**: Affective computing metrics from mood history: emotional complexity (active emotion count), granularity (Shannon entropy), inertia (lag-1 autocorrelation), variability (mood-to-mood distance). Stack-allocated computation.

#### SY Feature Parity
- **salience**: Damasio somatic marker urgency/importance scoring. Geometric mean magnitude. 4-level classification (Background/Notable/Significant/Critical). Salience-weighted memory recall.
- **actr**: ACT-R base-level activation (ln(n) - d×ln(L)), recency bonus, Hebbian associative links with asymptotic strengthening. Capacity-bounded store with lowest-activation eviction and orphan link cleanup.
- **proximity**: Location-based mood triggers with 3 falloff functions (Step, Linear, Exponential). ProximitySystem evaluates rules against entity positions. Multi-location batch evaluation.
- **reasoning**: Personality-driven reasoning strategy selection (Analytical, Intuitive, Empathetic, Systematic, Creative). Trait-scored with prompt injection.
- **preference**: Adaptive preference learning via exponential moving average with decreasing learning rate. Personality-biased (Warmth → positive gain, Skepticism → negative gain). Capacity-bounded with weakest-valence eviction.
- **active_hours**: Time-of-day activation scheduling with timezone offset. Midnight-wrapping windows. Factory presets (default 9-5, night owl, early bird, always-on).

### Changed
- Extracted mood test suite from `mood/mod.rs` into dedicated `mood/tests.rs` (1288 lines)

### Fixed
- Truncated test function `test_amplifier_neurotic_amplifies_negative` — completed with full neurotic vs calm profile assertions

### Quality
- 785 tests (749 unit + 35 integration + 1 doc)
- 105 criterion benchmarks across 27 groups
- 3 audit rounds: division-by-zero guards, unbounded growth fixes, orphan cleanup, hardcoded constant elimination, missing `#[inline]`/Serde/edge-case tests
- P(-1) scaffold hardening: all cleanliness checks pass (fmt, clippy, audit, deny)

## [0.23.3] - 2026-03-23

Initial release. Extracted from SecureYeoman's soul/brain architecture.

### Core Modules
- **traits**: 15-dimension personality system across 4 groups (Social, Cognitive, Behavioral, Professional) with 5 graduated levels each. Behavioral instruction mapping for LLM system prompts. Cosine similarity compatibility scoring, profile blending, gradual mutation, markdown serialization. Fixed-size `[TraitLevel; 15]` array for O(1) access.
- **mood**: PAD-extended 6D emotional state vectors (Joy, Arousal, Dominance, Trust, Interest, Frustration) with time-based exponential decay toward configurable baselines. Mood triggers (praised, criticized, surprised, threatened), ring-buffer history with trend analysis, 12 named mood states, trait-to-mood baseline derivation with 7 compound effects, mood tone guides for prompt injection.
- **archetype**: "In Our Image" identity hierarchy (Soul → Spirit → Brain → Body → Heart) with cosmological preamble. Layer validation with required fields and length bounds. 4 archetype templates (assistant, expert, creative, guardian). Multi-agent crew composition. Identity merging.
- **sentiment**: Keyword-based sentiment analysis with negation handling, intensity modifiers, configurable lexicons, and sentence-level analysis. Valence scoring, confidence estimation, emotion detection.
- **spirit**: Passions, inspirations, and pains — the animating force within an agent. Prompt-injectable markdown composition for the Spirit identity layer.
- **relationship**: Inter-entity relationship graph with affinity (-1.0 to 1.0), trust (0.0 to 1.0), interaction tracking, time-based decay toward neutral, allies/rivals queries.
- **presets**: 5 built-in personality templates matching SecureYeoman configurations (BlueShirtGuy, T.Ron, Friday, Oracle, Scout).
- **monitor**: Live sentiment monitoring for streaming text. Buffers chunks, analyzes at sentence boundaries, feeds back into emotional state. Running summaries with positive/negative/neutral counts.
- **ai**: System prompt composition from personality + identity + mood + spirit. Sentiment feedback loop with configurable scale. Personality metadata export for agent registration. Interaction outcome mapping to mood triggers.
- **store**: `BhavaStore` trait — abstract persistence interface for pluggable backends (SQLite, Postgres, Redis, etc.).
- **storage**: `SqliteStore` — SQLite implementation of `BhavaStore` with tables for profiles, emotional states, mood history, snapshots, relationships, and spirit data.
- **error**: `BhavaError` with 9 `#[non_exhaustive]` variants including feature-gated `Network` and `Storage`.

### Quality
- 417 tests (381 unit + 35 integration + 1 doc)
- 66 criterion benchmarks across 13 groups with CSV history tracking
- `#[must_use]` on 37 pure functions
- `# Errors` doc sections on Result-returning functions
- Zero `unsafe` code
- 3 core dependencies (serde, thiserror, chrono)

### Infrastructure
- CI pipeline: 8-job GitHub Actions (check, security, deny, test, msrv, coverage, benchmarks, doc)
- Release pipeline: version verification, crates.io publish, GitHub Release
- Supply-chain security: cargo-deny with license allowlist, wildcard ban, unknown registry denial
- Documentation: architecture overview, threat model, testing guide, roadmap
- CONTRIBUTING.md, CODE_OF_CONDUCT.md, SECURITY.md, codecov.yml
