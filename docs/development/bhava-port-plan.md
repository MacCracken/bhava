# bhava Rust → Cyrius port plan

> **Plan of record.** The maintainer accepted D1–D19 (§0.2) on 2026-12-05 ("Accept all"). ADR 008 records them.
> **M0 began 2026-12-07** on cyrius 6.7.18. The start gate (D18: "We will wait until sharira is port complete before
> starting the port") is met: sharira's port completed as 2.1.0 (2026-12-05) and 2.1.1 (2026-12-06), both tiers at
> once, with no 2.0.0 tag; every dependency is ported.
>
> **The stdlib at the pin.** The maintainer, 2026-12-07: "many of the stdlibs are being updated for future foldin -
> only use what is currently pinned and insure any filings upstream are not already resolved." bhava uses the
> libraries 6.7.18 vendors (bayan 1.11.1, sakshi 2.5.10, patra 1.16.6, ganita 1.2.15), never a newer upstream
> release, and checks each upstream draft against the target's open and archived issues and CHANGELOG before filing
> (§10).
>
> **Two references, each with its own job.** The maintainer, 2026-12-05: "Rust is Functionality and We are porting
> away from the language, so don't force any dependency to it.... Accuracy is the oracle".
> - **Functionality** comes from Rust **2.1.0**, kept in `rust-old/` and read as text. It is the functional spec: it
>   says which functions, types, constants, defaults, guards, check orders, events and tests exist. Nothing compiles,
>   runs, links or edits it.
> - **Correct values** come from accuracy. Each golden value is the spec's formula, evaluated in the spec's
>   operation order with correctly rounded primitives (MPFR through Python). No golden value is "what Rust printed".
>
> **No Rust anywhere in the tooling, from day one.** Every generator, model, ledger and probe reference is Python:
> the standard library plus MPFR through ctypes. bodh, jantu, jivanu, sangha, mastishk and sharira all started this
> way.
>
> **Two precisions, f32 first (D1).** **3.0.0** is the f32 tier and keeps 2.1.0's types, f64 islands
> included. **3.1.0** adds an f64 tier (`bhv64_*`) generated from the same source.

| Thing | Value | Source |
|---|---|---|
| Rust source (spec) | bhava **2.1.0** (tag `2.1.0`, `de03300`)<br>• **11,239** library code lines (no tests, comments or blanks) in 60 files<br>• **549** public functions and methods; 90 public structs; 36 public enums, 5 of them carrying data (`BhavaError`, `ValidationError`, `DisplayRule`, `ActionTendency`, `RegulationStrategy`); 27 public constants<br>• **121** serde types, six of them with sanitizing `#[serde(from = "…Raw")]` readers<br>• 2 traits (`DecayCurve`, and `BhavaStore` with 14 methods); 11 generic fns, all serde helpers or `evict_min<T>`; no `dyn`, no `Box`<br>• 17 features (default `traits`, `mood`, `archetype`, `sentiment`); 152 in-module `cfg` sites, 94 of them in zodiac.rs | `Cargo.toml`, `src/`, the counts in §4.1 |
| Rust health, 2026-12-04 (rustc 1.100) | **1,487 tests**: 1,362 unit, 35 integration, about 90 doc. `fmt --check`, clippy `-D warnings` (default and all features, and each feature on its own), rustdoc `-D warnings`, `cargo audit` and `cargo deny` all clean | the 2.1.0 release run, `docs/guides/testing.md` |
| Correctness baseline | the **2.1.0** P(-1) audit:<br>• ADR 007's non-finite input policy (`clamp_or`, NaN-rejecting `set`, NaN-safe decay and blend)<br>• invariants enforced on deserialization (capacity ≥ 1, oversized collections truncated, values sanitized)<br>• `_at` simulation-clock variants that apply owed decay first<br>• non-compounding `environment_adjusted` / `brain_adjusted`<br>• damping sub-steps capped at 1,024 per call, with a stable step bound<br>• active causes capped at 64; ties in `dominant_emotion` go to the first emotion | `CHANGELOG.md` 2.1.0, `docs/adr/007-non-finite-input-policy.md` |
| Rust's math | **f32, with f64 islands**: about 600 `f32` against 190 `f64` annotations in library code. The f64 islands are actr, the bridges, rhythm, circadian, curves and the decay half-life.<br>Transcendental call sites:<br>• f32: `exp` 6, `ln` 5 (some on constants, e.g. `5.0f32.ln()`), `powf` 2 (intuition, environment), `sqrt` 14<br>• f64: `exp` 6, `ln` 3, `powf` 1 (`2.0f64.powf`, the decay half-life), `sin` 2, `cos` 3 (rhythm, circadian)<br>• other: `powi(2)` 1, `rem_euclid` 2, `round` 2<br>No `tanh`, `atan2`, `hypot`, `exp_m1` or `mul_add`.<br>NaN-sensitive code: `clamp` / `max` / `min`, the 8 stable `sort_by(partial_cmp…unwrap_or(Equal))` calls, `total_cmp` 1, `max_by` / `min_by` 5 | `grep` of non-test `src/` |
| Rust's text and time | **Text:**<br>• sentiment and monitor tokenize with full Unicode `to_lowercase`, `split_whitespace`, `trim_matches(!is_alphanumeric)` and `char_indices`<br>• archetype validation counts chars<br>• profiles round-trip through Markdown (`lines`, `strip_prefix`, `split('\|')`)<br>• about 30 prompt and description builders use `write!` / `format!` with `{:.0}` / `{:.1}` / `{:.2}` on f32<br>**Time:**<br>• `chrono` 0.4.45 `DateTime<Utc>` in 6 serde structs, written as RFC 3339<br>• 15 `Utc::now()` sites<br>• `num_microseconds` / `num_milliseconds`, hour/minute/second, `timestamp()`, `ordinal0()`<br>• no weekday and no local time | language review (§1.2) |
| Rust benchmark record | **170 criterion benches**, recorded 2026-12-04T19:42:37Z (`bench-history.csv`, label `46e5849-dirty`). The code is identical to the `2.1.0` tag, whose commit changed only version files.<br>• `mood/stimulate` 1,845 ns (mostly the `Utc::now()` syscall), `zodiac/manifest_full` 1,946 ns, `ai/compose_system_prompt` 579 ns, `sentiment/negation` 371 ns, `personality/compose_prompt` 123 ns, `belief/world_model_update` 118 ns, `mood/apply_decay` 51 ns, `mood/classify` 8.5 ns<br>• the host is shared and noisy: unchanged benches drift ±30–50% between full runs | `bench-history.csv`, `BENCHMARKS.md` |
| Cyrius toolchain | **6.7.18** (installed; `~/.cyrius/current`) | `cyrius/VERSION` |
| Cyrius libraries | **stdlib, as 6.7.18 vendors it** (never a newer upstream release):<br>• math, alloc, freelist, atomic, result, tagged, str, fmt, io<br>• **bayan 1.11.1** (JSON)<br>• **sakshi 2.5.10** + log<br>• **patra 1.16.6** (storage, D8)<br>• ganita 1.2.15 (not used: kimiya's correctly rounded set is vendored instead, L1)<br>Upstream has bayan 1.11.2, sakshi 2.6.2 (2.7.0 unreleased), patra 1.17.0 and ganita 1.3.0 (all 2026-12-07), held for a later fold-in.<br>**Vendored from the siblings:**<br>• correctly rounded `exp`, `ln`, `pow`, `sin`, `cos` (kimiya 2.0.1's, via sharira), narrowed to binary32 by `crf32.cyr`<br>• NaN-semantic `min` / `max` / `clamp`<br>• the shortest-digit and fixed-precision f32/f64 printers (`fmtf.cyr`, sharira's `_shar_text_fixed`)<br>• chrono 0.4.45's RFC 3339 reader and writer (selah's `rfc3339.cyr`)<br>• UCD range tables (jantu's `ucd.cyr` method) | sibling `cyrius.cyml` files, §1.2 |
| Optional AGNOS dependencies (all Cyrius now) | bhava's bridges call each sibling as follows:<br>• **bodh 2.0.1** (f64, `bdh_`): `psychology`, 16 items<br>• **jantu 2.0.1** (f32; its f64 tier is unreleased, `jnt_`): `instinct`, through `compat.rs`<br>• **jivanu 2.0.2** (f64, `jvn_`): `microbiology`, 4 fns<br>• **sangha 2.0.1** (f64, `sng_`): `sociology`, 20 items<br>• **sharira 2.1.1** (f32 `shar_` and f64 `shar64_` tiers; tagged 2.1.0 2026-12-05 and 2.1.1 2026-12-06, no 2.0.0 tag): `physiology`, 1 fn + `GaitType`<br>• **mastishk 2.0.1** (f64, `msk_`): `neuroscience`, `brain_mood_modifiers` + `MskBrainMoodEffect`<br>• **tanmatra 2.0.2** (f64, `Tm*`): `atomic_time`. **It has no `TimeContext` or `SimulationClock`**; tanmatra deferred both "until bhava ports" (D11) | sibling `VERSION`, `src/`, ADR 002s |
| Dependents | • **agnosai 2.6.1** (Cyrius) is **waiting**: its `personality` field emits `null`, "DEFER, never DROP", and `agnosai_personality_score` is "the single function to fill" once bhava lands. It needs `PersonalityProfile`, `TraitKind`, `TraitGroup` and the profile's JSON (`agnosai/docs/development/cyrius-port-plan.md:297`, `src/orchestrator/scoring.cyr:13-20`).<br>• **secureyeoman 0.5.5** (Rust) uses `bhava = "2.0.0"` with 7 features and stores bhava state as JSON. It stays on crates.io 2.x until its own Cyrius port (D19).<br>• **hoosh 2.12.3** (Cyrius) is listed as the sentiment consumer. Its tree today carries only svara's dependency-free scalar bridge (arousal / valence → prosody).<br>• **joshua**: no local repo.<br>• **crates.io reverse dependencies** (checked 2026-12-07), each a Rust release of a crate that has since ported or moved on: hoosh 1.3.0 (`^2.0.0`, optional, `sentiment`), dhvani 1.1.0 (`^2`, optional), agnosai 1.1.0 (`^2`), kiran 1.0.0 (`^2.0`, optional).<br>• The zugot recipe (`marketplace/bhava.cyml`) still names 2.0.0 as a `rust-crate`. `cyrius/docs/ecosystem.md` lists bhava as "In progress" | `~/Repos/*/Cargo.toml`, `cyrius.cyml`, port plans |
| Target | bhava **3.0.0** (f32 tier), then **3.1.0** (f64 tier), in Cyrius | this document |

---

## 0. Decisions

### 0.1 Carried from the sibling ports (already the maintainer's rules)

- **bhava ports to Cyrius like the other AGNOS libraries.** Rust 2.1.0 is the last Rust release.
- **Rust is the functional spec, and accuracy is the reference.**
  - `rust-old/` is read as text. It is never compiled, run, linked or edited, and the maintainer deletes it after 3.0.
  - Golden values come from correctly rounded evaluation (MPFR), never from Rust output.
- **No Rust in the tooling.** Oracles and generators are Python: the standard library plus MPFR (`libmpfr.so.6`)
  through ctypes. There are no Python packages and no Rust toolchain to pin.
- **Everything ports.** A Rust feature leaves the 3.0 scope only for a reason written against the language review
  (§1.2): a capability 6.7.18 lacks, a measured cost, or nothing to test against.
- **The spec is frozen.** Where 2.1.0 is wrong, the port does it right, and an ADR 009 row records the divergence.
  There is no Rust 2.2.
- **Correctly rounded primitives** at each tier's precision, so x86_64 ELF, x86_64 PE and aarch64 give the same bits.
- **The range-edge sweep happens inside each milestone**, not as a library-wide audit afterwards.
- **Upstream requests never block the port.** Each gap gets three things: a local stand-in marked `UPSTREAM(Ln)`, a
  row in the ledger (§10), and a drafted issue in `docs/development/issues/`.
- **Performance is measured, not gated.** Every criterion bench gets a Cyrius twin. The Rust column is 2.1.0's
  recorded run, because nothing re-runs Rust.
- **Three targets at every milestone**, run one at a time: x86_64 ELF, x86_64 PE (wine) and aarch64 (qemu).
- **The maintainer does all git.** Each verified milestone part ends with a summary and a request to commit.

### 0.2 Accepted 2026-12-05 (the maintainer: "Accept all"; recorded in ADR 008)

D2–D4 follow jantu's and sharira's accepted decisions. D6, D7, D12 and D17 follow sibling precedents (sharira,
sangha, mastishk, jivanu), and the table names which. D1, D5, D8–D11, D13–D16, D18 and D19 are specific to bhava.

| # | Question | Decision | Not chosen |
|---|---|---|---|
| D1 | **Version and precision.** 2.1.0 is f32 with f64 islands. Five of its seven dependencies are f64-only Cyrius libraries; jantu and sharira are f32 with a generated f64 tier. | **Both precisions, f32 first, as jantu and sharira do.**<br>• **3.0.0, the f32 tier:** 2.1.0's types, f64 islands included. Every operation and transcendental is correctly rounded to the precision it runs in.<br>• **3.1.0, the f64 tier:** generated from the f32 source by `scripts/gen_f64.py` (`bhv64_*`).<br>• The version is 3.0.0 because Rust already used 2.x (the siblings' rule, Rust 1.x → Cyrius 2.0.0, moves up one). | **f64 only** (mastishk's D1). It suits the f64 dependencies and agnosai's f64 scoring, but changes every type bhava exchanges and every stored 2.x JSON document (secureyeoman's saved state). jantu's plan records the maintainer as "lean into matching rust for time being".<br>**f32 only:** long mood and rhythm simulations keep f32 drift, with no way out. |
| D2 | **The golden corpus in git** | **Generated, not committed.** `gen.py` writes `tests/golden/` before `cyrius test`. `scripts/oracle/digests.txt` (one sha256 per file) is committed. | Commit the corpus. bhava's would be the largest of the family. |
| D3 | **How many independent models** | **Two implementations, plus the tests.**<br>• The Python model in `gen.py`, one model with a precision switch, written from the Rust text *before* the Cyrius module.<br>• The Cyrius port.<br>Guards against a misreading both share:<br>• every Rust test, ported<br>• the reference scenarios (§6.2)<br>• `mpfr_ref.py --check`<br>• the invariants of §6.2, checked in both models | A third full model. It roughly doubles the Python work across 549 functions. |
| D4 | **Names.** Cyrius has one global namespace, and the last duplicate definition wins. | **f32 tier:** `bhv_*` functions, `Bhv*` structs, `_bhv_*` private helpers, `BHV_*` float constants. Methods become `bhv_<type>_<method>(p, …)`.<br>**f64 tier:** `bhv64_*`, `Bhv64*`, `_bhv64_*`, `BHV64_*`.<br>**Shared by both tiers:** enum members, error codes and integer constants, as `BHV_*`.<br>No identifier in any `*.cyr`, `*.cyml`, `*.tcyr`, `*.bcyr` or `*.fcyr` under `~/Repos` uses `bhv_`, `Bhv`, `BHV_`, `bhv64_`, `Bhv64`, `BHV64_` or `BHAVA_` (checked 2026-12-05). The seven sibling bundles share no name among their 4,065 fns. | `bh_`: about 40 repos use it (`bh_tex`, `bh_pairs`, `bh_genome`).<br>`bhava_`: long, and appears in sibling test-file names (`jantu/tests/bhava_compat.cyr`). |
| D5 | **Features → bundles.** Cargo features don't exist. `[features]` only selects optional `[deps.X]`, and source is gated by `[lib.<profile>]` bundles or by `-D` / `#ifdef`. | • **`[lib]`, the core bundle:** traits, zodiac, mood, archetype, sentiment, presets, ai, all of the mood-gated modules, and the store trait. Each Rust feature on this list adds no dependency once chrono and reqwest are gone, and DCE drops what a consumer never calls.<br>• **One bridge-only bundle per bridge feature**, each included after the core bundle and its dependency's bundle: `dist/bhava-instinct.cyr`, `-psychology`, `-sociology`, `-physiology`, `-microbiology`, `-atomic_time`, `-neuroscience`. Each declares its dependency `optional` with the **Rust feature name** (`instinct = ["jantu"]`, never `jantu = ["jantu"]`: the open issue where a feature named like its dependency never activates it).<br>• `[lib.full]` covers everything.<br>• **`tracing`** becomes `-D BHV_TRACING` with `#ifdef`: zero cost when off, as in Rust.<br>• **`sqlite`**: see D8.<br>Probe P9 proves that bridge-only bundles compose. | One profile per feature combination: 2⁷ bundles for the bridges alone.<br>A single bundle with every dependency: 873 KB and the static-data advisory before any bhava code (§1.2 row 14). |
| D6 | **JSON** | Hand-written codecs on bayan plus the vendored `fmtf.cyr`.<br>**The f32 tier is byte-compatible with 2.x documents both ways:** shortest f32 text, chrono 0.4.45's RFC 3339 text (D9), serde's enum names, and the TraitKind map's key order.<br>Each 2.1.0 `from = "…Raw"` reader becomes "read the Raw form, then apply the From" (clamp, NaN, capacity), with class A rows.<br>**The f64 tier** reads 2.x documents and writes f64 text. | `#derive` JSON: it has no `default`, `Option` or tagged forms, writes f32 widened, and caps at 512 per compile unit. |
| D7 | **Errors** | `BHV_ERR_*` codes, append-only: 2.1.0's `BhavaError` and `ValidationError` variants in order, then `OUT_OF_MEMORY`, `DESERIALIZE`, `BUFFER_TOO_SMALL`. A `BhvError` record holds the code, the payload texts and the f32. **Its Display text matches 2.1.0 byte for byte** (sangha's P13), because error.rs's 12 tests check the messages. `Network(reqwest::Error)` is not carried: bhava never produces it, and 2.1.0's roadmap already scheduled its removal. | Codes with no text (sharira D7): it loses the messages 2.1.0 tests. |
| D8 | **Storage.** The `sqlite` feature wraps rusqlite, which bundles C SQLite. No Cyrius SQLite binding exists anywhere in `~/Repos`. | **`trait BhvStore`** (Cyrius has native `trait` + `dyn` since 6.7.8; a probe passed 5 arguments and a `Result` through `dyn`). Plus **`BhvPatraStore` on patra 1.16.6**, following libro's `PatraStore`:<br>• ids over 255 bytes are refused (patra silently truncates STR columns at 255)<br>• replace is DELETE+INSERT in a transaction<br>• the snapshot `seq` is computed in code<br>• "not found" is distinct from a storage or decode error (2.1.0's roadmap item)<br>Old `.db` files need a one-time migration: `scripts/migrate_sqlite_v2.py` exports them with Python's stdlib `sqlite3`, and `bhv_patra_store_import` reads the export. The profile is `[lib.store]`, under the feature name `store`. | (b) Ship only the trait plus an in-memory store in 3.0, and storage in 3.x.<br>(c) A JSON-lines `FileStore` (libro's other backend).<br>No Cyrius consumer uses `SqliteStore` today: secureyeoman is Rust and stays on 2.x (D19). If the maintainer prefers a smaller 3.0, (b) is the fallback. |
| D9 | **Time** | **`BhvTime { secs: i64, nanos: i64 }`** (selah's `history.cyr` layout):<br>• chrono 0.4.45's RFC 3339 writer and relaxed reader, from selah's `src/rfc3339.cyr` (a transcription of the same chrono version bhava pins), with civil-date arithmetic valid for any year<br>• hour, minute, second and `ordinal0` by Euclidean split; `TimeDelta`'s truncation in `num_microseconds` / `num_milliseconds`, transcribed<br>• the wall clock from the realtime clock<br>Every `_at` function is the golden-row surface. Each wall-clock wrapper is tested by structure: it must equal its `_at` twin at a time bracketed by two clock reads. | `lib/chrono.cyr`'s i64 epoch-nanoseconds: it overflows in 2262, gets dates before 1970 wrong (open issue), and writes no fractions or offsets (open issue). |
| D10 | **Text and Unicode** | **Generated tables pinned to Rust 1.100's Unicode version:**<br>• full lowercase, with SpecialCasing and Final_Sigma<br>• the Alphabetic, Numeric and White_Space properties<br>• an ASCII fast path<br>The UTF-8 decoder `_bhv_utf8_next` is generated from the UCD text files by `scripts/gen_ucd.py`, by jantu's `ucd.cyr` method. Fixed-precision `{:.N}` and shortest f32 text come from sharira's printers. All of it is `UPSTREAM`, with addenda (§10). | The stdlib's `str_lower_unicode`, a simple 1:1 mapping. A probe gave `69` for U+0130, where Rust gives `69 CC 87`, and left "ΑΣ" with σ, where Rust ends in ς. `categories.cyr` costs about 0.9 µs per lookup and has no White_Space or Alphabetic. |
| D11 | **tanmatra's `TimeContext`** (bhava's `atomic_time` bridge) | **Ask tanmatra to add `SimulationClock` and `TimeContext` in a 2.1 release.** Its roadmap already waits on bhava as the consumer (`tanmatra/docs/development/roadmap.md:75`). File the request at M0. The bridges come last (M10). If tanmatra has not shipped by then, bhava carries a local `BhvTimeContext` stand-in transcribed from tanmatra 1.2's `rust-old/src/bridge.rs:276` and `:357`, under `UPSTREAM(L8)`, and replaces it when tanmatra ships. | Drop `atomic_time` from 3.0.<br>bhava owns `TimeContext` for good: that splits a tanmatra type across two libraries. |
| D12 | **Logging** | sakshi + `lib/log.cyr`, level-gated, with the variable `BHAVA_LOG`. Event names are 2.1.0's span names. Until sakshi checks the level in `span_enter` (an open addendum, +170–210 ns per span even when filtered), spans go through a level-gated `_bhv_span`. The whole layer sits under `#ifdef BHV_TRACING` (D5). | Ungated spans: 268 of them, which would roughly halve hot-path throughput. |
| D13 | **Debug, PartialEq, Clone** | **`_eq`** for every 2.1.0 `PartialEq` derive. **`_clone`** for every owner (jantu's audit S2: a missing clone). `surface_parity.py` counts derives.<br>**`Debug` is not carried:** JSON is the text form, as bodh, sangha and jivanu chose. | Carry `{:?}` writers (jantu, sharira, mastishk): 121 serde types' worth of writers that no consumer reads. The maintainer may choose this instead. |
| D14 | **Collections and determinism** | • `Vec`-of-struct fields become owned record arrays plus name arenas (sharira ADR 007), with fallible growth.<br>• `HashSet<TraitKind>` becomes a bitmask.<br>• intuition's scratch `HashMap` becomes an insertion-ordered array. Its tie order becomes first-seen, where 2.1.0's is random per process (an ADR 009 row).<br>• One stable merge sort over index arrays, with each comparator transcribed. NaN keys get a specified order where Rust's is unspecified (an ADR 009 row). | `hashmap.cyr`: its seeded iteration order changes between runs. |
| D15 | **2.1.0's "v3.0 deferred" list** (roadmap) | **Breaking API items fold into 3.0.** Most dissolve in Cyrius:<br>• chrono → `BhvTime`; reqwest gone<br>• `#[non_exhaustive]` → append-only integer members with the `_ =>` arm<br>• `ArchetypeTemplate` → generated static data, not deserializable<br>• storage not-found vs error → D8<br>• deprecated `apply_environment` / `apply_brain_state` not carried<br>• sociology's `method: &str` → `BHV_AGGREGATION_*`<br>• 144 missing docs → `cyrius doc --check` requires them<br>**Model-accuracy decisions do not fold in:** ACT-R's `ln(1/(1−d))` term, the circadian trough, flow hysteresis, intuition's noisy-OR, the preference α floor, granularity, OCC relief, and the rest. 3.0 matches 2.1.0's behavior, and each model change lands in 3.2.x with its own ADR and golden-row update. | Fold the model changes in: parity with 2.1.0 could then no longer prove the port. |
| D16 | **Milestone order** | **Consumers first.**<br>• `traits` right after the foundation (M2): agnosai is waiting on `PersonalityProfile`.<br>• Then mood, then identity and sentiment (prompts, hoosh), then the rest of the library.<br>• Bridges last (M10), because they wait on sibling releases (sharira, and tanmatra per D11). | Module order as in `lib.rs`. |
| D17 | **Freeze the spec's facts at M0** | `scripts/oracle/spec_facts.py` records every constant, default, signature and test name the tooling reads from `rust-old/`, so `rust-old/` can be deleted after 3.0 without breaking a script (jivanu ADR 008; mastishk `spec_values.py`). | Discover it at deletion time, as jantu's and mastishk's 2.0.1 audits did. |
| D18 | **When to start** | **M0 begins after sharira 2.0.0 is tagged** (the maintainer's instruction). *Met 2026-12-07: sharira shipped as 2.1.0 / 2.1.1 with no 2.0.0 tag.* Only the physiology bridge (M10) actually calls sharira, so its f64 tier (2.1.0) does not gate the start. bhava's 3.1.0 f64 tier would like sharira 2.1.0 and jantu 2.1.0 for its f64 bridges. | Start now on everything except physiology. |
| D19 | **Rust users meanwhile** | secureyeoman stays on crates.io `bhava = "2"`. 2.1.0 is published there as the final Rust release. The zugot recipe moves to 2.1.0 now and to the Cyrius bundle at 3.0.0. A crates.io deprecation notice follows 3.0.0. | — |

---

## 1. References and the language

### 1.1 Porting models (method only)

- **sharira** (plan accepted 2026-12-02; M7 complete 2026-12-05) is the **structural template**: the newest port, f32
  first with a generated f64 tier, owned collections (ADR 007), and bhava as a named consumer. This plan follows its
  sections, classes and gates.
- **jantu** for the f32 tier's conventions (its plan §0.3) and the generated UCD tables (`src/ucd.cyr`).
  `jantu/tests/bhava_compat.cyr` already transcribes bhava's calls into jantu.
- **mastishk** for the level-gated logging layer, and for a bridge whose dependency changed precision.
- **sangha** for Display text byte for byte (P13). Its `docs/guides/migration-2.0.md:144-175` maps all 20 of bhava's
  sociology calls.
- **selah** for `rfc3339.cyr` and the `{secs, nanos}` time layout.
- **libro** for `PatraStore` behind a store trait.
- **jivanu** (ADR 008) and **mastishk** (`spec_values.py`) for working without `rust-old/`.

### 1.2 Language review: Cyrius 6.7.18 against bhava's Rust surface

The f32, f64, struct, enum, memory and correctly rounded math facts settled in sharira §1.2 / §0.3 and jantu §0.3
apply unchanged:
- f32 is a first-class scalar.
- `fn f(): f32` is refused, so f32 results come back as bits in an `i64`, bound with `var r: f32 = …`.
- `const K: f32` is refused, so use typed globals.
- An f64 literal on the right of an f32 operation is misread, and the compiler warns.
- Generics refuse `f32`.
- `>>` is logical and `>>>` arithmetic.

Below is only what bhava needs beyond those. Paths starting `I/` are `cyrius/docs/development/issues/`.

| # | bhava needs | Cyrius 6.7.18 | Gap | Handling |
|---|---|---|---|---|
| 1 | `DateTime<Utc>` in serde structs, RFC 3339 text, µs/ms durations, hour/min/sec, `ordinal0` | `lib/chrono.cyr`: i64 epoch-ns, whole-second `iso8601`, `Z` only; dates before 1970 wrong (I/2026-11-09), no fraction or offset (I/2026-11-14) | yes | D9: `BhvTime` + selah's rfc3339; addendum to I/2026-11-14 |
| 2 | Full Unicode lowercase, `is_alphanumeric`, White_Space, char iteration, `{:.N}` | `str_lower_unicode` is simple 1:1; `categories.cyr` has general categories only; no public UTF-8 decoder; `fmt_float_buf` is not Rust's `{:.N}` (I/2026-12-03: 1.5 at 0 decimals prints "1.0"); `str_builder` does not free the outgrown buffer (I/2026-11-13) | yes | D10: generated tables and decoder; sharira's printers; `_a` builders, reused |
| 3 | Maps: in practice `Vec`s searched linearly; 2 real `HashMap`s (a scratch map, and the profile's serde map); 1 `HashSet<TraitKind>` | `hashmap.cyr` with per-process seeded order; no ordered map | no | D14: record arrays, a bitmask, insertion order |
| 4 | `BhavaStore`, an object-safe trait with 14 methods | native `trait` + `dyn` with a compiler-checked vtable (6.7.8); precedents in pramana (`src/rng.cyr:15`) and sandhi | no | D8: `trait BhvStore` returning codes, with out-pointers |
| 5 | `BhavaError` (9 variants with String/f32 payloads); 4 other data enums | value-pair `Result`s; no tagged unions; a small-struct `Result` payload is read as an address (I/2026-11-08) | yes | D7: codes plus a `BhvError` record; data enums become kind + fields, with externally tagged JSON written by hand |
| 6 | SQLite (rusqlite, bundled) | no binding. patra 1.16.6 has a SQL subset, STR columns truncated at 255, and TEXT columns not allowed in WHERE | yes | D8: `BhvPatraStore`; a patra request about silent truncation |
| 7 | `tracing`, 268 spans plus 5 events, zero cost when off | sakshi events; `SAKSHI_LEVEL` compiles levels out; `span_enter` does not check the level (mastishk addendum) | yes | D12: `_bhv_span`, `#ifdef BHV_TRACING` |
| 8 | 121 serde types: nested structs, `Vec` / `VecDeque`, 19 `Option`s, unit and tagged enums, `default` ×3, `transparent` ×2, `with` ×1, `skip` ×1, `from` ×6 | bayan 1.11.1's tree handles every shape. **Any duplicate key refuses the document**, where serde's map keeps the last. Nesting is capped at 128; 15–25 ns per byte; invalid UTF-8 is accepted | minor | D6: hand codecs; readers validate UTF-8; duplicate keys get an ADR 009 row and a bayan addendum |
| 9 | 17 features | `[features]` selects only optional deps; profiles and `#ifdef` gate source; no count limit. A feature named like its dependency never activates it (I/2026-12-03) | no | D5 |
| 10 | `exp`, `ln`, `pow` (f32 and f64), `sin`, `cos` (f64), `sqrt` | sharira vendors kimiya 2.0.1's correctly rounded set and `crf32.cyr` | no | vendor sharira's set. **No transcendental bhava needs is missing.** |
| 11 | Stable sorts with NaN-tolerant comparators, `total_cmp`, `sort_by_key(Reverse)` | only `vec_sort_by` (introsort, unstable); no-stable-sort is open (I/2026-11-11) | yes | D14: one stable merge sort |
| 12 | `cyrius port` | moves the tree, `target/` included, into `rust-old/`. Overwrites CLAUDE.md, the roadmap and the workflows; writes 0.1.0; omits `bench`; `--dry-run` under-reports (I/2026-11-08) | yes | §5 steps 1–2. bhava's `target/` is **5.8 GB**: `cargo clean` first |
| 13 | 232 closures; about 196 iterator adaptors; `evict_min<T>(…, impl Fn)` | closures capture floats untyped (I/2026-11-15) | no | explicit loops; one copy per type instead of generics |
| 14 | Build size | the 7 sibling bundles plus the stdlib under `--dce`, with nothing called: 1.58 s compile, 873 KB binary, 357,600 B of static data. **The advisory fires.** bayan alone is a 403 KB floor | no blocker | D5's bridge-only bundles; the advisory is accepted only in `full` builds, as sharira's gates accept it |

---

## 2. What is different about bhava

- **The largest port in the family so far.** It is 11,239 lines, against 2,617 for sharira and 4,628 for mastishk.
  It has 1,487 tests (3.5–5.7× theirs), 170 benches (5–10×) and 121 serde types. Every milestone splits into
  module-sized parts (CLAUDE.md task sizing). §7 estimates 125–200 verified parts.
- **Mostly text, time and state, not numerics.** The math is bounded arithmetic on six-component mood vectors and
  five-level traits, plus a handful of transcendentals (§1.2 row 10). Most of the risk is elsewhere:
  - sentiment tokenization under full Unicode rules (D10);
  - prompt and description text built byte for byte;
  - RFC 3339 timestamps in stored JSON (D9);
  - storage (D8).
- **Consumers are waiting on both sides.** agnosai (Cyrius) has a `null` hole shaped like bhava's traits. secureyeoman
  (Rust) persists bhava 2.x JSON, which 3.0 must read back.
- **Seven Cyrius dependencies at mixed precisions.** The f32 tier widens to f64 at five bridge boundaries and narrows
  the results back, as 2.1.0's `as f32` does. mastishk 1.x kept its state in f32 and mastishk 2.0 is f64, so
  `neuroscience` results differ from 2.1.0's bits by design: class F rows and an ADR 009 row.
- **A wall clock inside the library.** Every `Utc::now()` site has an `_at` twin since 2.1.0. The twins carry the
  golden rows; the wall-clock wrappers are checked structurally (D9).
- **2.1.0 already defines non-finite behavior** (ADR 007). NaN and ±inf rows are class A expectations, not open
  questions.
- **Rust took 2.x.** The port is 3.0.0, and 2.1.0's own "v3.0 deferred" list is partly absorbed (D15).

---

## 3. Accuracy

- **Method** (as in the siblings):
  - `gen.py` evaluates the Python model from the Rust text;
  - every `+ − × ÷ √` is rounded to the tier's precision;
  - every transcendental is evaluated in MPFR and rounded once;
  - Rust's operation order is kept, with no regrouping.
- **Where Cyrius beats 2.1.0.** Rust calls glibc's `expf` / `logf` / `powf` / `sin` / `cos`, which misround a small
  fraction of arguments. sharira's `cr_verify.py` found glibc's `cosf` wrong on about 1 argument in 75. The port is
  correctly rounded on all three targets. Class F (1) lists every row where 2.1.0's modelled bits differ.
- **Where accuracy costs.** A correctly rounded transcendental costs 100–200 ns in the siblings' records
  (`muscle_current_force` 134 ns). bhava's hot paths are mostly arithmetic. The decay path pays one `pow` per
  `apply_decay`, and the circadian and rhythm paths pay one `sin` / `cos` each.
- **What f32 costs bhava (probe P6).** It measures the f32 drift of long `stimulate_at` / `apply_decay` sessions,
  damping sessions and rhythm clocks against the f64 tier. That table goes into ADR 012 and motivates 3.1.0.

---

## 4. Scope

### 4.1 Everything, by milestone

Each f32 module gets a generated f64 twin at M12. Doc tests are about 90 in all, attributed by the ledger at M0.

| Milestone | Rust modules | Code lines | Unit tests | Benches | Cyrius module(s) (f32 tier) |
|---|---|---|---|---|---|
| M1a | *(primitives, NaN helpers, constants)*, `types.rs`, `curves.rs`, `error.rs`, `macros.rs` | 268 | 59 | 5 | `crmath*.cyr` (vendored), `crf32.cyr`, `mathx.cyr`, `constants.cyr`, `types.cyr`, `curves.cyr`, `error.cyr`, `logging.cyr` |
| M1b | *(JSON, text, time, collections)* | — | — | — | `fmtf.cyr` (vendored), `json.cyr`, `ucd.cyr` (generated), `text.cyr`, `time.cyr` (`BhvTime`, rfc3339), `owned.cyr` (record arrays, arenas, stable sort) |
| M2 | `traits/{kind, profile, ocean, descriptions, mod}.rs` | 918 | 105 | 17 | `traits.cyr`, `traits_data.cyr` (generated descriptions) |
| M3 | `mood/{types, baseline, memory, history, prompt, contagion, plutchik, damping, triggers, mod}.rs` | 1,286 | 144 | 23 | `mood*.cyr` |
| M4 | `archetype`, `spirit`, `presets`, `sentiment`, `monitor`, `ai` | 1,322 | 169 | 27 | one `.cyr` each; `sentiment_data.cyr` (generated keyword tables) |
| M5 | `relationship`, `appraisal`, `stress`, `regulation`, `growth`, `rhythm`, `microexpr`, `affective`, `proximity`, `reasoning`, `eq`, `display_rules` | 1,768 | 232 | 19 | one `.cyr` each |
| M6 | `energy`, `circadian`, `flow`, `salience`, `actr`, `preference`, `active_hours`, `environment` | 1,629 | 195 | 20 | one `.cyr` each |
| M7 | `belief`, `intuition`, `aesthetic` | 1,463 | 140 | 21 | one `.cyr` each |
| M8 | `zodiac` | 1,055 | 93 | 6 | `zodiac.cyr`, `zodiac_data.cyr` |
| M9 | `store`, `storage` | 367 | 17 | — | `store.cyr` (`trait BhvStore`), `patra_store.cyr` (`[lib.store]`) |
| M10 | `psychology`, `sociology`, `physiology`, `microbiology`, `atomic_time`, `neuroscience`, `compat` | 1,068 | 208 | 26 | one bridge-only bundle each (D5) |
| M11 | `tests/integration.rs`, `examples/npc_personality.rs`, the `serde` bench group | — | 35 integration | 6 | `docs/examples/npc_personality.cyr` + `.expected` |

**Totals:** 11,239 lines, 549 of 549 public functions and methods, 1,362 unit tests, 35 integration tests, about 90
doc tests and 170 of 170 benches. `lib.rs` (95 lines of module wiring) becomes the bundle lists. Each module's JSON
codecs, `_eq` and `_clone` land in that module's part.

### 4.2 Rust features → Cyrius

| Rust feature | Cyrius |
|---|---|
| `traits`, `mood`, `archetype`, `sentiment`, `presets`, `ai` | `[lib]`; DCE drops what a consumer never calls (D5) |
| `instinct`, `psychology`, `sociology`, `physiology`, `microbiology`, `atomic_time`, `neuroscience` | bridge-only bundles `dist/bhava-<feature>.cyr`, each with its optional `[deps.<sibling>]` under the Rust feature name (D5) |
| `sqlite` | `[lib.store]` on patra, under the feature name `store` (D8) |
| `tracing` | `-D BHV_TRACING`; `BHAVA_LOG` (D12) |
| `full` | `[lib.full]` |
| *(new)* f64 precision | `[lib.f64]`, the bridge-only f64 bundles, and `[lib.dual]`, at 3.1.0 (D1) |

### 4.3 API changes in the Cyrius version (seed for ADR 009)

| # | Rust 2.1.0 | Cyrius 3.0.0 (f32 tier) / 3.1.0 (f64 tier) | Golden comparison |
|---|---|---|---|
| 1 | f32 parameters and returns | the same types; an f32 result comes back as bits in an `i64`, bound with `var r: f32 = bhv_…(…)`. The f64 tier is `bhv64_*`, f64 throughout | each tier against its own reference |
| 2 | methods, `new`, `Default`, preset constructors | `bhv_<type>_<method>(p, …)`, `bhv_<type>_new(out, …)`, `bhv_<type>_default(out)` | per function |
| 3 | `Vec` / `VecDeque` / `String` fields | owned record arrays and arenas with fallible growth; `_drop`, `_clone` | element-wise; text as bytes, class A |
| 4 | `Option` fields and returns | presence flag, −1 sentinel, or presence plus out-pointer | class A |
| 5 | `Result<T, BhavaError>`, `BhavaError`, `ValidationError` | value-form `Result` / `BHV_ERR_*` codes, append-only; Display text byte for byte; `Network` not carried (D7) | code and text, class A |
| 6 | `chrono::DateTime<Utc>` | `BhvTime {secs, nanos}`; the same RFC 3339 text (D9) | text and fields, class A |
| 7 | data enums (`DisplayRule`, `RegulationStrategy`, `ActionTendency`, `ValidationError`) | kind + fields; the same externally tagged JSON | class A |
| 8 | `&'static str` tables (descriptions, presets, archetype templates, sentiment keywords) | generated static data; `ArchetypeTemplate` is no longer deserializable (D15) | class A |
| 9 | exhaustive and `#[non_exhaustive]` enums | integer `BHV_*` members, append-only, shared by both tiers | class A |
| 10 | intuition's scratch `HashMap` iteration (random tie order) | insertion order: ties go to the first source seen (D14) | class A |
| 11 | stable sorts with `partial_cmp…unwrap_or(Equal)` on NaN keys | a specified order for NaN keys (D14) | rows with NaN at every position |
| 12 | serde map of TraitKind: the last duplicate key wins | the document is refused (bayan) (D6) | reader rows, class A |
| 13 | deprecated `apply_environment`, `apply_brain_state` | not carried; use `environment_adjusted` / `brain_adjusted` (D15) | — |
| 14 | sociology `method: &str` (a typo silently gives the mean) | `BHV_AGGREGATION_*` members (D15) | class A |
| 15 | `SqliteStore`; `load_*` returns `Option` (not-found and errors conflated) | `BhvPatraStore` behind `trait BhvStore`; not-found distinct from errors; ids over 255 bytes refused; migration from `.db` (D8) | round-trip rows, class A |
| 16 | `tracing` spans and `EnvFilter` | `BHAVA_LOG` level names; `-D BHV_TRACING` (D12) | parsing rows, class A |
| 17 | `neuroscience` on mastishk 1.x (f32 state) | mastishk 2.0 (f64): inputs widened, results narrowed | class F (3), listed |
| 18 | `sociology` slices of `Vec<(usize, f64)>` adjacency | an `SngAdjacency` built and dropped per call, or cached by the caller | class B |
| 19 | `psychology`'s `cronbachs_alpha(&[Vec<f32>])` | a flat row-major matrix; ragged input refused by bhava itself | class A on the refusal |
| 20 | `atomic_time`'s `tanmatra::bridge::TimeContext` | tanmatra 2.1's types, or the `BhvTimeContext` stand-in (D11) | class B |

### 4.4 Not carried

Rust mechanics only:
- `#[inline]` (`#must_use` stays)
- lifetimes; `Clone` / `Copy` derives, which become struct copies or `_clone`
- `Send` / `Sync` assertions (error.rs)
- the generic serde helpers
- `Hash` derives
- `Debug` (D13)

Dependencies: chrono, reqwest, rusqlite, serde, serde_json, thiserror, tracing, criterion.

Nothing observable is dropped except `BhavaError::Network` and the two deprecated functions (D7, D15).

---

## 5. M0: prep, then initialize with `cyrius port`

0. **Freeze the spec.** *Maintainer: git only.*
   - **Start gate:** sharira 2.0.0 is tagged (D18). *Met: sharira 2.1.0 (2026-12-05) and 2.1.1 (2026-12-06), no 2.0.0 tag.*
   - bhava 2.1.0 is tagged (`de03300`). Publish it to crates.io if that has not happened, so secureyeoman keeps
     building (D19). Move the zugot recipe to 2.1.0.
   - Commit the pending `Cargo.lock` untracking.
   - The 2026-12-04T19:42:37Z record (170 benches) becomes the Rust column of `docs/benchmarks-rust-v-cyrius.md`.
     The host was noisy (±30–50% between full runs), so treat that column as indicative.
   - Check crates.io reverse dependencies, and record them in the header table.
1. **Scaffold.**
   - Run `cargo clean`, which removes the 5.8 GB `target/` that `cyrius port` would otherwise move. Then commit.
   - Run `cyrius port --dry-run .`, then `cyrius port .`.
   - Move by hand into `rust-old/`:
     - `deny.toml`, `codecov.yml` and any `rust-toolchain.toml` / `Makefile`;
     - `scripts/bench-history.sh`, `scripts/version-bump.sh`, `bench-history.csv`, `BENCHMARKS.md`;
     - `docs/guides/testing.md`;
     - the Rust workflows.
   - Add `rust-old/LINES_OF_SOURCE.txt`. Do not track `rust-old/Cargo.lock`.
2. **Repair what the scaffold overwrites** (I/2026-11-08). Restore from git.
   - **`CLAUDE.md`.** Keep this repo's process and add the Cyrius rule translations, as sharira's CLAUDE.md does:
     - cleanliness becomes `cyrius fmt --check`, `lint`, `vet`, `doc --check` and `audit`;
     - `#must_use` on pure functions;
     - "no unwrap or panic" becomes "no abort path";
     - "serde everywhere" becomes "JSON codecs and a round-trip test for every type";
     - `#[non_exhaustive]` becomes "append-only members and the `_ =>` arm";
     - "Vec arena over HashMap" becomes "strided record arrays";
     - D1's f32 conventions;
     - "`src/f64/` is generated, never edited";
     - the DON'Ts: never touch `rust-old/`, no Rust in tooling, never widen a parity class, never commit
       `tests/golden/`.
   - **Also restore:** the roadmap (rewritten for 3.x, §12), README, CHANGELOG, `.gitignore` (adding `build/` and
     `tests/golden/`), `docs/architecture/overview.md` and `math.md`.
   - **Keep `VERSION` at 2.1.0** until M11.
   - **The ADRs.** bhava already has 001–007, so the port's ADRs start at **008**:
     - 008: the port and D1–D19, with the maintainer's acceptance;
     - 009: the divergences (§4.3);
     - 010: correct rounding at both precisions;
     - 011: JSON (D6);
     - 012: the two tiers (D1, with P6's table);
     - 013: storage on patra (D8);
     - 014: time and text (D9, D10).
3. **`cyrius.cyml`.**
   - `version = "${file:VERSION}"`, `cyrius = "6.7.18"`, `[build] dce = true`.
   - `[deps] stdlib = […]`: every leaf the code calls (math, alloc, freelist, atomic, result, tagged, str, fmt, io,
     bayan, sakshi, log).
   - Optional deps, `git` + `tag` + `modules = ["dist/<name>.cyr"]`:
     - `[deps.bodh]` 2.0.1, `[deps.jantu]` 2.0.1, `[deps.jivanu]` 2.0.2, `[deps.sangha]` 2.0.1;
     - `[deps.sharira]` 2.1.1 (no 2.0.0 tag exists), `[deps.mastishk]` 2.0.1, `[deps.tanmatra]` 2.0.2;
     - `[deps.patra]`.
   - `[features]` under the Rust names (D5).
   - `[lib]` in dependency order: no `src/` file includes another.
   - `[test] stdlib = ["assert", "bench"]`.
4. **Math check** (P1). Take sharira's list:
   - NaN `min` / `max` / `clamp`;
   - `is_nan` / `is_finite` as bit tests;
   - casts (saturating, NaN → 0);
   - `total_cmp`'s order;
   - the −0.0 seed of float `Sum`;
   - `powi`'s multiplication order;
   - signed zeros.

   Add bhava's own:
   - `f32::clamp` passing NaN through, against 2.1.0's `clamp_or`;
   - `round` (half away from zero);
   - f64 `rem_euclid`;
   - `ln` of constants (`5.0f32.ln()`);
   - `u64` counters (belief);
   - `as usize` from f32 capacities.
5. **The reference tooling** (`scripts/oracle/`, Python only):
   - from the siblings: `golden.py` (TSV format 1, `g:` / `f:` hex tokens), `mpfr_ref.py` (24 and 53 bits),
     `rustsrc.py`, `gen.py` (`--write` / `--check`, `--prec 32|64`), `libm_model.py` (class F), `cr_verify.py`,
     `digests.txt`, and `spec_facts.py` (D17);
   - bhava's own:
     - `gen_ucd.py`: tables from the UCD text files of Rust 1.100's Unicode version;
     - `text_ref.py`: Rust's `to_lowercase`, `is_alphanumeric`, `split_whitespace` and `{:.N}` semantics, as a model;
     - `rfc3339_ref.py`: chrono 0.4.45's writer and relaxed reader, as a model.
6. **Generated code:** constants, the `<module>_data.cyr` tables (descriptions, presets, archetypes, sentiment
   keywords, zodiac), `vendor_crmath.py --check`, `crf32.cyr` and `gen_f64.py`.
7. **The parity harness:** `tests/parity.tcyr`, `parity_core.cyr`, `ulp.cyr`.
8. **`scripts/gates.sh`** on the three targets, one at a time. Wine truncates output and still exits 0, so the gate
   reads the summary lines. CI runs the same script with warnings counted (jantu T1, jivanu T7, mastishk T3).
9. **Probes** (each written up in `port-parity.md`):

   | Probe | Covers |
   |---|---|
   | P0 | language facts |
   | P1 | math (step 4) |
   | P2 | the primitives: sharira's midpoint results for `exp`, `ln`, `pow`, `sin`, `cos`, re-run in this bundle |
   | P3 | memory soak: owned arrays, arenas, the store |
   | P4 | JSON: shortest f32, RFC 3339 round trips, 2.x documents shaped like secureyeoman's saved state |
   | P5 | Unicode: the generated lowercase and properties over all scalar values, against `text_ref.py` |
   | P6 | f32 drift in long mood, damping and rhythm sessions |
   | P7 | cost: `stimulate_at`, `apply_decay`, sentiment `analyze`, `compose_system_prompt` |
   | P8 | the three targets |
   | P9 | bundle sizes and the static-data advisory for the core alone, each bridge-only bundle, and `full`; bridge-only bundles composing (D5) |
   | P10 | `dyn BhvStore` through a patra round trip |
   | P11 | `gen_f64.py` on `curves.cyr` |
   | P12 | the seven dependency bundles locked; no shared names |
10. **Upstream drafts** (§10), each after a duplicate check, recorded in `docs/development/issues/README.md`.

**M0 gate:**
- `cyrius build` and `cyrius bench` run;
- the harness runs on zero modules with no warnings;
- every `--check` and the digests agree;
- `lint`, `fmt` and `audit` are clean;
- ADRs 008–014 are written.

---

## 6. Parity policy

### 6.1 Classes

Each class applies to both tiers, each against its own reference.

| Class | Tolerance | bhava examples |
|---|---|---|
| **A, exact** | bit-identical; equal integers, codes and bytes | constants and generated tables (descriptions, presets, archetypes, keywords, zodiac); enum members; `TraitLevel` steps; `classify` → `MoodState`; `dominant_emotion`; validation outcomes; sentiment tokens, keyword hits and negation windows; **every prompt and description byte**; JSON text; RFC 3339 text; `BHV_ERR_*` codes and Display text; store round trips; ADR 007's NaN and ±inf outcomes |
| **B, arithmetic** | **0 ulp** (bodh narrowed the siblings' ≤ 2 ulp after a regrouped expression passed) | `+ − × ÷ √` only: mood vector nudges, blends and distances; cosine similarity; OCEAN mappings; contagion; damping steps; energy, flow and stress arithmetic; relationship updates; the bridge conversions |
| **C, transcendental** | 0 ulp against MPFR at the tier's precision | the decay factor (`2^(−t/h)`); `LogisticCurve` (`exp`); ACT-R base-level activation and retrieval (`ln`, `pow`, `exp`); entropy and emodiversity (`ln`); circadian and rhythm curves (`sin`, `cos`); intuition's and environment's `powf`; every row downstream of one |
| **D, iterative** | relative ≤ 1e-12 | none planned |
| **T, trajectory** | the full state at chosen frames, bit for bit | `stimulate_at` / `apply_decay` sessions; `DampedResponse` with `dt` from 1/240 to 10 s; energy, flow and circadian ticks; stress accumulation; trait growth pressure; the monitor's streamed tokens; belief and world-model updates; contagion rounds; preference learning |
| **F, functional (measured)** | none gated: the maximum error per row family, plus every discrete flip | (1) the f32 tier against 2.1.0's bits as `libm_model.py` models glibc; (2) the f64 tier against the f32 tier (P6's drift); (3) the `neuroscience` boundary against mastishk 1.x's f32 state |

- **A zero carries the reference's sign** in every class.
- **Never widen a class to make a row pass.** A failure is one of three things:
  - a port defect;
  - an upstream defect: draft the issue;
  - a spec defect: the port does it right, with an ADR 009 row.
- **Test every branch point on both sides.** The bhava-specific ones:
  - mood clamps at ±1;
  - `classify`'s thresholds, ±1 ulp;
  - decay with elapsed ≤ 0, NaN and a half-life of +inf;
  - capacity 0 and 1, and full-capacity eviction (`evict_min`'s NaN → +inf);
  - the 64-cause cap and merging a duplicate id;
  - damping where `dt` equals `h_max`, and where it crosses `MAX_SUBSTEPS`;
  - sentiment negation windows at their edges;
  - empty and whitespace-only text;
  - Final_Sigma positions;
  - RFC 3339 at second, fraction and offset boundaries, and dates before 1970;
  - the Markdown `## Traits` section missing or duplicated;
  - trait mutation rate at 0.5;
  - every literal D1 flags as misread, and every `crf32` midpoint in a function's range.

### 6.2 Functional parity with Rust

This proves "Rust is the functionality" without running Rust.

- **Surface parity.** `scripts/surface_parity.py` reads `rust-old/src` as text. Every `pub fn`, method, const, type,
  enum member **and derive** must have an f32-tier counterpart or an ADR 009 row. It is gated, and at 3.1.0 it also
  checks each f64 twin.
- **The Rust test ledger.** `scripts/rust_test_ledger.py` accounts for every unit, integration and doc test. Each is
  ported into a `.tcyr` suite or folded into named golden rows. It is gated at **1,487 of 1,487** at M11. Pending rows
  fail the gate, not just report (jivanu T1).
- **Invariants, in both models and both tiers:**
  - every mood component stays finite and within [−1, 1] after any input (ADR 007);
  - memory banks, histories and stores never exceed their capacity, and active causes never exceed 64;
  - decay moves each component monotonically toward its baseline, and never past it;
  - `DampedResponse` stays finite for any `dt`;
  - relationship affinity and trust stay within their ranges;
  - every type's JSON round-trips to identical bytes.
- **Reference scenarios** from the literature 2.1.0 implements, as cited in `docs/architecture/math.md`:
  - OCC appraisal examples (Ortony, Clore & Collins 1988);
  - Plutchik's dyads;
  - Big Five ↔ trait mappings;
  - ACT-R activation (Anderson & Lebiere);
  - Hatfield contagion;
  - Yerkes–Dodson;
  - Kuppens inertia;
  - the circadian curve as 2.1.0 defines it, its trough included (D15).
- **Consumer call shapes:**
  - agnosai's `agnosai_personality_score` and `mood_adjusted_temperature` (`PersonalityProfile`, `TraitKind`,
    `TraitGroup`, the profile's JSON) at M2;
  - secureyeoman-shaped 2.x documents read by 3.0 (P4, then each module's JSON part);
  - `jantu/tests/bhava_compat.cyr`;
  - sangha's migration-guide mapping;
  - mastishk's three bhava sessions;
  - sharira's `body_mass_to_bmr` and gait rows;
  - the example's output.

---

## 7. Milestones

**Every milestone ends with the full gate run** (sharira §7):
- `cyrius build` on every bundle;
- `cyrius test` and `test --bounds` with no warnings;
- the full corpus on ELF, PE and aarch64 through `scripts/gates.sh`;
- `cyrius bench` against the Rust record;
- `vet`, `lint`, `fmt --check`, `doc --check` and `audit`;
- `coverage --exec` at 80% or more;
- `fuzz --poison=ab --bounds` on every reader of untrusted input: JSON, Markdown, sentiment text, `BHAVA_LOG`, the
  store;
- `distlib --all` and `--check`; `deps --locked`; the vendor checks; `gen_f64.py --check`;
- surface parity and the test ledger;
- the milestone's range-edge sweep;
- the CHANGELOG and `state.md`.

| Milestone | Key work | Golden grid (minimum) |
|---|---|---|
| **M1a Foundation** | the vendored primitives and `crf32`; `clamp_or` and the NaN-semantic helpers; `BHV_ERR_*` and `BhvError` Display; `_bhv_span` and `BHAVA_LOG`; `types.rs` (`Normalized01`, `Balanced11`, `evict_min`); `curves.rs` | each primitive over bhava's ranges, plus P2's midpoints; the helpers over NaN, ±inf and ±0; every error's text |
| **M1b Text, time, JSON, collections** | `ucd.cyr`, `text.cyr` (decoder, full lowercase, properties, `{:.N}`); `time.cyr` (`BhvTime`, rfc3339, `TimeDelta` truncation); `json.cyr` on bayan; `owned.cyr` (record arrays, arenas, merge sort) | P5's all-scalar-values sweep; RFC 3339 over 10⁵ instants, before 1970 included; 9k+ floats' JSON text at each precision; sort stability with NaN keys |
| **M2 Traits** | `TraitKind` / `TraitLevel` / `TraitGroup`; `PersonalityProfile` (fixed array, ADR 001), cosine compatibility, blend, `mutate_toward`, Markdown both ways, OCEAN, the descriptions table, JSON. **This unblocks agnosai.** | every kind × level; compatibility over random profiles with zero vectors; Markdown round trips; agnosai's call shapes |
| **M3 Mood** | `MoodVector`, `EmotionalState` with `_at` clocks, baselines, memory bank, history, damping, contagion, Plutchik, triggers, the mood prompt | `stimulate_at` / `apply_decay` sessions (T); damping across `dt`; capacity edges; every 2.1.0 audit test |
| **M4 Identity and language** | archetype templates and validation; spirit; presets; sentiment (tokenizer, negation, intensifiers); the streaming monitor; `ai` prompt composition | every preset's prompt bytes; sentiment over a multilingual corpus that includes Final_Sigma and U+0130; monitor streams token by token |
| **M5 Affect dynamics** | relationship, appraisal (OCC), stress, regulation, growth, rhythm, microexpressions, affective metrics, proximity, reasoning, EQ, display rules | OCC scenarios; stress and growth sessions (T); rhythm clocks; display-rule contexts |
| **M6 Energy and cognition** | energy, circadian, flow, salience, ACT-R, preference, active hours, environment (`environment_adjusted`) | circadian over 48 h at 1-minute steps; ACT-R activations (C); preference learning (T); environment extremes |
| **M7 Beliefs and aesthetics** | belief (self-tags, world model, u64 counts), intuition (insertion-order ties, D14), aesthetic | world-model updates; insight checks; crystallization sessions (T) |
| **M8 Zodiac** | the manifestation engine: its 94 `cfg` sites resolved into the core bundle, signs, aspects and generated tables | every sign × modality × element; `manifest_full` |
| **M9 Storage** | `trait BhvStore`; `BhvPatraStore`; the `.db` migration script and importer (D8) | round trips for every stored type; refused ids; a migration from a 2.x `.db` fixture |
| **M10 Bridges** | `instinct` (jantu), `psychology` (bodh), `sociology` (sangha), `physiology` (sharira), `microbiology` (jivanu), `neuroscience` (mastishk), `atomic_time` (tanmatra 2.1 or the stand-in, D11) | each bridge over its inputs' edges; class F (3); the siblings' recorded bhava shapes |
| **M11 Release 3.0.0 (f32 tier)** | the 35 integration tests; the example; the ledger at 1,487 of 1,487; the surface diff at zero; `docs/benchmarks-rust-v-cyrius.md` with 170 twins; `docs/guides/migration-3.0.md` (§4.3, the bits-in-an-`i64` returns, D4 names, bundles, the `.db` migration); README, usage guide and architecture overview rewritten for Cyrius; zugot recipe; `VERSION` 3.0.0 | the full f32 corpus green on three targets; the class F (1) report in ADR 012 |
| **M12 Release 3.1.0 (f64 tier)** | every module's f64 twin, tests and benches from `gen_f64.py`; `[lib.f64]`, f64 bridge bundles, `[lib.dual]`; class F (2); `docs/guides/precision.md`; `VERSION` 3.1.0 | the full f64 corpus green on three targets; both tiers linked through `[lib.dual]` |

**Order:**
- M1a → M1b → M2 → M3.
- M4–M8 in any order after M3; §4.1's order is the default.
- M9 after M3.
- M10 after M3, once each sibling is tagged.
- Then M11, and M12 as an additive release.
- Each milestone splits into verified parts of about one module each. sentiment, belief and zodiac each split
  further (tokenizer / scoring / monitor; self-model / world model / insight; signs / aspects / manifestation).

**Estimate.** The siblings took 22–71 wall-clock hours from plan to the 2.0.0 tag, at 11–32 commits per 1,000 Rust
lines. Six of them ran in parallel on 2026-12-02, which flatters the hours. Scaled to bhava's 11,239 lines and 1,487
tests, that is about **125–200 verified parts**: roughly 6–9 working days for 3.0.0 at the siblings' cadence. Add
about half a day for the 3.0.1 audit, which every sibling needed, and M12.

---

## 8. Rust → Cyrius mapping (types and idioms)

| Rust | Cyrius |
|---|---|
| `struct` by value / `&mut self` | caller-owned struct, passed by pointer; out-pointers for results |
| `f32` return | bits in an `i64`, `# f32` on the signature line, `var r: f32 = …` at the call |
| `Vec<T>`, `VecDeque<T>`, `String` field | owned record array or ring with an arena (`owned.cyr`); `_drop`, `_clone`; growth returns `BHV_ERR_OUT_OF_MEMORY` |
| `Option<T>` | presence flag, −1, or presence + out-pointer |
| `Result<T, BhavaError>` | value-form `Result` with `BHV_ERR_*`; bind both halves |
| enum (unit) | `BHV_<ENUM>_<MEMBER>` integers, append-only; `_ =>` arm |
| enum (data) | kind + fields record |
| `impl Trait for` / `dyn` | `trait BhvStore` + `dyn`; `DecayCurve` as a kind switch |
| closures / iterator chains | explicit loops, with the operation order kept |
| `sort_by` (stable) | `_bhv_sort_stable` (merge sort over indices) |
| `format!` / `write!` / `{:.N}` | `str_builder_add_a` + `_bhv_text_fixed` / shortest printer |
| `to_lowercase`, `is_alphanumeric`, `split_whitespace` | `_bhv_lower`, `_bhv_is_alnum`, `_bhv_is_ws` on generated tables |
| `DateTime<Utc>`, `Utc::now()` | `BhvTime`, `bhv_time_now()` |
| serde derives | `bhv_<type>_to_json(sb, p)` / `bhv_<type>_from_json(node, out)` |
| `#[cfg(feature)]` | bundle membership or `#ifdef` |
| `#[instrument]` | `_bhv_span` under `#ifdef BHV_TRACING` |

---

## 9. Performance expectations

**Measured, not gated.** Each twin reports the minimum of three runs beside 2.1.0's recorded value.

- **Arithmetic paths** (classify, nudge, blend, compatibility, damping): near Rust. The siblings' arithmetic twins
  have landed within a few times of their Rust records.
- **Correctly rounded paths** (decay, logistic, ACT-R, circadian): slower by the primitive's cost, about 100–200 ns
  per transcendental.
- **Text paths** (sentiment, monitor, prompts): depend on the ASCII fast path (D10) and on reusing builders. This is
  the cost to watch, at P7.
- **JSON:** bayan reads 15–25 ns per byte (an open addendum).
- **`stimulate` vs `stimulate_at`:** Rust's 1.8 µs is mostly the clock read, so compare `stimulate_at`.

---

## 10. Upstream requests and the ledger (seed)

Each row gets a local stand-in marked `UPSTREAM(Ln)` and a drafted issue, or an addendum to an open one. None blocks
the port. **Before a draft is filed, the target is checked for the same ask** — its open and archived issues, its
CHANGELOG (unreleased work included) and every sibling's pending drafts. A gap already resolved upstream but not in
6.7.18's pin is not filed: its row names the release that fixes it, and the stand-in stays until the pin moves.

| # | Upstream | Request | Existing issue | Stand-in | Upstream, re-checked 2026-12-07 |
|---|---|---|---|---|---|
| L1 | cyrius (ganita) | a correctly rounded math tier | 5 sibling addenda | vendored crmath + `crf32` | **resolved upstream, not in the pin:** ganita 1.3.0 (2026-12-07) adds an opt-in correctly rounded tier (its ADR 0006; issue 2026-11-09 archived); 6.7.18 vendors ganita 1.2.15. Not filed; kimiya's set stays vendored |
| L2 | cyrius (chrono) | RFC 3339 fractions and offsets; dates before 1970 | I/2026-11-14, I/2026-11-09 | `time.cyr` (selah) | both open at 6.7.18 |
| L3 | cyrius (unicode) | full lowercase (SpecialCasing, Final_Sigma); Alphabetic, Numeric, White_Space; a public UTF-8 decoder | new | `ucd.cyr`, `text.cyr` | no existing issue in cyrius (open or archived); new |
| L4 | cyrius (fmt) | Rust's `{:.N}` | I/2026-12-03 | sharira's fixed printer | open at 6.7.18 |
| L5 | cyrius | a stable sort | I/2026-11-11 | `_bhv_sort_stable` | open at 6.7.18 |
| L6 | sakshi | a level check in `span_enter` | mastishk addendum | `_bhv_span` | **resolved upstream, not in the pin:** sakshi 2.6.0 (2026-12-07) adds `sakshi_span_enter_at(level, …)`; 6.7.18 vendors 2.5.10. Not filed; the stand-in stays until the pin moves |
| L7 | bayan | duplicate-key policy (serde's last-wins for maps) | bayan 2026-11-09 | refusal plus an ADR 009 row | **resolved upstream, not in the pin:** bayan 1.11.2 (2026-12-07) adds `JSON_OPT_KEEP_DUPLICATES` (issue 2026-11-09 archived), and refuses invalid UTF-8 in strings; 6.7.18 vendors 1.11.1. Not filed |
| L8 | tanmatra | `SimulationClock` + `TimeContext` (2.1) | its roadmap row | `BhvTimeContext` (D11) | open: tanmatra 2.0.2 has neither type; its roadmap row (`roadmap.md:75`) waits on bhava. File at step 10 |
| L9 | patra | refuse instead of silently truncating STR columns; TEXT in WHERE | new | refuse ids over 255 bytes | **first half resolved upstream, not in the pin:** patra 1.17.0 (2026-12-07) refuses an over-length `STR` literal (issue 2026-11-05 archived); 6.7.18 vendors 1.16.6. TEXT in WHERE: re-check against 1.17.0 before filing (step 10) |
| L10 | cyrius | the static-data advisory across bundles; crmath tables duplicated per bundle | sharira 2026-12-03 | accepted in `full` builds | sharira's draft is still waiting to be filed (`sharira/docs/development/issues/README.md`); bhava's numbers go with it, not as a second issue |
| L11 | cyrius | generics accepting `f32` | jantu 2026-12-02 | `gen_f64.py` | open at 6.7.18 (I/2026-12-02) |
| L12 | cyrius (str) | free the outgrown builder buffer | I/2026-11-13 | builders reused | open at 6.7.18 |
| L13 | cyrius | `cyrius port` overwrites and `--dry-run` | I/2026-11-08 | §5 step 2 | open at 6.7.18; bhava hit items 1–5 again (state.md) |
| L14 | cyrius | a small-struct `Result` payload read as an address | I/2026-11-08 | records by pointer | open at 6.7.18 |

---

## 11. Risks

| Risk | Mitigation |
|---|---|
| **Sentiment parity under Unicode.** The stdlib already disagrees with Rust on lowercase. | D10's generated tables; P5 sweeps every scalar value; Final_Sigma and U+0130 rows in M4 |
| **Timestamps in stored JSON** (six structs; secureyeoman's saved state) | D9; P4 with 2.x-shaped documents; RFC 3339 rows before 1970 and with fractions |
| **Storage changes file format** | D8's migration script and importer; the maintainer may choose (b) instead |
| **Scale**: about 5× sharira's tests and benches | module-sized parts; the ledger and surface parity gated from M1; pending rows fail |
| **A shared misreading in model and port** | the model is written first, from the Rust text; every Rust test ported; reference scenarios |
| **Tracing overhead** | D12: compiled out by default, level-gated when on |
| **Determinism divergences** (HashMap ties, NaN sorts, duplicate keys) | ADR 009 rows written at M0, before the parity gates |
| **Bundle size and the static-data advisory** | D5's bridge-only bundles; P9 |
| **Dependency drift**: tanmatra's missing types; mastishk's f32 → f64 move; stdlib libraries moving upstream ahead of the pin | D11; class F (3); the stdlib only at 6.7.18's pin (ADR 008) |
| **Tooling breaks when `rust-old/` goes** | D17 from M0 |
| **Gate gaps the siblings found late**: CI running a subset; grep-read lint; `main.cyr` including no module; push reading its argument after reserving; size arithmetic wrapping near 2⁶³ | gates.sh is CI; `main.cyr` includes every bundle; the owned-array tests cover aliasing; checked size arithmetic in `owned.cyr` |
| **Benchmark noise on the shared host** | minimum of three; P7 run on a quiet host; the Rust column is indicative |

---

## 12. After 3.0.0

- **3.0.x** (no API change):
  - the P(-1) audit → 3.0.1;
  - delete `rust-old/` (the maintainer);
  - retire `surface_parity.py` and `rust_test_ledger.py` (their records stay);
  - the zugot recipe to the Cyrius bundle;
  - a crates.io deprecation notice for 2.x;
  - follow the upstream drafts.
- **3.1.0**: the f64 tier (M12). It wants jantu 2.1.0 and sharira 2.1.0 for the f64 bridges.
- **3.2.x**: 2.1.0's model-accuracy backlog (D15), each item with an ADR and golden-row updates, under a benchmark
  regression gate against the Cyrius record:
  - ACT-R's optimized-learning term;
  - the circadian trough and Borbély Process S;
  - flow hysteresis;
  - intuition's noisy-OR;
  - the preference α floor;
  - granularity;
  - OCC relief and disappointment;
  - mood-congruent bias;
  - the seasonal epoch;
  - station pressure;
  - consuming burnout;
  - aesthetic tags.

  Also the hardening follow-ups: fencing `ai`'s spirit text, and the monitor's running aggregates.
- **3.3 onward**: the roadmap's future features, renumbered:
  - the neuroscience biochemistry layer (mastishk + rasayan);
  - the varna multilingual bridge;
  - avatara;
  - consciousness scales;
  - `BhvStore` `delete` / `prune`.

---

## 13. Tracking

| Milestone | Status | Golden rows | Rust tests ported | Bench twins | Notes |
|---|---|---|---|---|---|
| M0 Prep + scaffold + tooling + probes | **in progress**: part 1 (steps 0–3, ADR 008, §10 re-check) done 2026-12-07 | — | — | — | plan accepted 2026-12-05 (D1–D19); start gate met 2026-12-07 |
| M1a Foundation | not started | — | 0 of 59 | 0 of 5 | |
| M1b Text, time, JSON, collections | not started | — | — | — | |
| M2 Traits | not started | — | 0 of 105 | 0 of 17 | unblocks agnosai |
| M3 Mood | not started | — | 0 of 144 | 0 of 23 | |
| M4 Identity and language | not started | — | 0 of 169 | 0 of 27 | |
| M5 Affect dynamics | not started | — | 0 of 232 | 0 of 19 | |
| M6 Energy and cognition | not started | — | 0 of 195 | 0 of 20 | |
| M7 Beliefs and aesthetics | not started | — | 0 of 140 | 0 of 21 | |
| M8 Zodiac | not started | — | 0 of 93 | 0 of 6 | |
| M9 Storage | not started | — | 0 of 17 | — | D8 decision first |
| M10 Bridges | not started | — | 0 of 208 | 0 of 26 | tanmatra L8 |
| M11 Release 3.0.0 (f32 tier) | not started | — | 0 of 35 integration; ~90 doc | 0 of 6 | |
| M12 Release 3.1.0 (f64 tier) | not started | — | — | — | |
