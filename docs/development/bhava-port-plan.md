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
> *Since 3.2.0 (2026-12-26) the pin is cyrius 6.7.24, which vendors bayan 1.11.7, sakshi 2.7.1, patra 1.17.3 and ganita
> 1.5.1. What the stdlib now has replaced the code this plan vendored or wrote in its place (kimiya's correctly rounded
> set, selah's float printer, the UCD tables, the JSON pre-pass, the merge sort), and §10's ledger rows are closed. The
> rest of this document is the plan as it was made and carried out on 6.7.18: where it names 6.7.18 or a sibling's
> version, it records what was measured then. `docs/development/port-parity.md` has the measurements at 6.7.24, and
> `docs/development/state.md` the current state.*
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
>
> **Awaiting the maintainer's confirmation (2026-12-07).** Four proposals made at M0 parts 2 and 3 change no accepted
> decision until the maintainer confirms them, and each section they touch says so:
> - **(a)** a Rust test or bench whose subject is an item the port does not carry is accounted for by the ADR 009 row
>   that drops it, never counted as ported (§6.2; ADR 009, "Items not carried"); `test_busy_timeout_set` falls under
>   it since (b) was accepted;
> - **(b)** ADR 013 decision 9, beyond D8's text: no `SqliteStore::open_in_memory` (a caller opens a scratch file) and
>   no busy timeout (patra 1.16.6 has no lock timeout) (D8's note, §1.2 row 6, §4.3 row 15, §4.4; ADR 009 rows 22, 23)
>   — *accepted by the maintainer 2026-12-11*;
> - **(c)** ADR 012 Decision 3: each module's f64 twin generated and committed with the module from M1a. As accepted,
>   the twins are generated at M12 (§4.1, §7).
> - **(d)** (M0 part 3a) once `rust-old/` is gone, `scripts/gates.sh` runs `spec_facts.py --tools`: the same TOOLS
>   `--check` runs (gen.py, rustsrc.py, libm_model.py's `--report` and `--lowerings`, gen_ucd.py, text_ref.py and
>   rfc3339_ref.py), from the record, their refusals gating and glibc's values measured, never gated (§7).

| Thing | Value | Source |
|---|---|---|
| Rust source (spec) | bhava **2.1.0** (tag `2.1.0`, `de03300`)<br>• **11,237** library code lines (no tests, comments or blanks) in 60 files (*corrected 2026-12-07 at M0 part 2b: the first figure, 11,239, counted mood/mod.rs's `#[cfg(test)]` and `mod tests;`, which belong to the test part; `rustsrc.py --report`*)<br>• **549** public functions and methods; 90 public structs; 36 public enums, 5 of them carrying data (`BhavaError`, `ValidationError`, `DisplayRule`, `ActionTendency`, `RegulationStrategy`); **25** public constants (63 `const` items in all, no `static`)<br>• **128** serde types: 121 public plus 7 private `…Raw` helpers; six with sanitizing `#[serde(from = "…Raw")]` readers, and 3 hand-written `Deserialize` impls<br>• 2 traits (`DecayCurve`, and `BhavaStore` with 14 methods); 8 type-generic fns (serde helpers and `evict_min<T>`) plus the lifetime-only `filter_salient<'a>`; no `dyn`, no `Box`<br>• 17 features (default `traits`, `mood`, `archetype`, `sentiment`); in library code 128 `#[cfg]` sites (42 in lib.rs, 86 in modules, 50 of those in zodiac.rs) and 268 `#[cfg_attr(feature = "tracing", …)]`<br>*Counts corrected 2026-12-07 by the M0 part 2a survey (the plan's first figures counted 2 `pub const fn`s as constants, only the public serde types, and test-code `cfg` sites).* | `Cargo.toml`, `src/`, the counts in §4.1 |
| Rust health, 2026-12-04 (rustc 1.100) | **1,487 tests**: 1,362 unit, 35 integration, 90 doc (89 plus 1 `no_run`; *the first text said about 90, corrected 2026-12-07*). `fmt --check`, clippy `-D warnings` (default and all features, and each feature on its own), rustdoc `-D warnings`, `cargo audit` and `cargo deny` all clean | the 2.1.0 release run, `docs/guides/testing.md` |
| Correctness baseline | the **2.1.0** P(-1) audit:<br>• ADR 007's non-finite input policy (`clamp_or`, NaN-rejecting `set`, NaN-safe decay and blend)<br>• invariants enforced on deserialization (capacity ≥ 1, oversized collections truncated, values sanitized)<br>• `_at` simulation-clock variants that apply owed decay first<br>• non-compounding `environment_adjusted` / `brain_adjusted`<br>• damping sub-steps capped at 1,024 per call, with a stable step bound<br>• active causes capped at 64; ties in `dominant_emotion` go to the first emotion | `CHANGELOG.md` 2.1.0, `docs/adr/007-non-finite-input-policy.md` |
| Rust's math | **f32, with f64 islands**: about 600 `f32` against 190 `f64` annotations in library code. The f64 islands are actr, the bridges, rhythm, circadian, curves and the decay half-life, and also belief's evidence ratios and `age_seconds` / `staleness_seconds` (belief.rs:184, :191–200, :394), intuition's `ActivationSignals` entries and `sigmoid` (intuition.rs:253, :297), types.rs's `evict_min` score and `clamp_or_f64` (:251–260, :289), and zodiac's `actr_decay` / `actr_recency_half_life` (zodiac.rs:799–802, :1273) (*corrected 2026-12-07: the first list stopped at the decay half-life*).<br>Transcendental call sites:<br>• f32: `exp` 6, `ln` 5 (some on constants, e.g. `5.0f32.ln()`), `powf` 2 (intuition, environment), `sqrt` 14<br>• f64: `exp` 6, `ln` 3, `powf` 1 (`2.0f64.powf`, the decay half-life), `sin` 2, `cos` 3 (rhythm, circadian)<br>• other: `powi(2)` 1 (f32), `rem_euclid` 2 (f64), `round` 2 (f32, each then `as i8`), `ceil` 1 (f32, damping), `copysign` 1 (f32), `is_infinite` 1 (f64), float `sum` 15 (one f64, sociology.rs:141) and `product` 1 (intuition.rs:456), whose −0.0 seed and iterator order §5 step 4 checks (*sum and product added 2026-12-07*)<br>No `tanh`, `atan2`, `hypot`, `exp_m1`, `mul_add`, `floor` or `trunc`.<br>NaN-sensitive code: `clamp` 193 (165 f32 + 28 f64; 188 with literal bounds) / `max` 44 / `min` 10, 2 `fold(…, f32::max)`, the 9 stable `sort_by(partial_cmp…unwrap_or(Equal))` calls (8 f32 + 1 f64) and 1 `sort_by(total_cmp)`, `total_cmp` 2, `max_by` 3 / `min_by` 2 (one on `total_cmp`)<br>Float `as` casts: 93; no float-to-`usize` cast<br>*Counts corrected 2026-12-07: the first text had 8 sorts, 1 `total_cmp` and 5 `max_by` / `min_by`, and listed no `ceil`, `copysign`, `is_infinite` or casts.* | `grep` of non-test `src/` |
| Rust's text and time | **Text:**<br>• sentiment and monitor tokenize with full Unicode `to_lowercase`, `split_whitespace`, `trim_matches(!is_alphanumeric)` and `char_indices`<br>• archetype validation counts chars<br>• profiles round-trip through Markdown (`lines`, `strip_prefix`, `split('\|')`)<br>• about 30 library `write!` / `format!` sites build prompts, descriptions, Display text and ids; 8 of them format an f32 with a precision, `{:.0}` / `{:.1}` / `{:.2}` (active_hours.rs:145, eq.rs:279, display_rules.rs:48, :49, :59, spirit.rs:153, :166, :179) (*corrected 2026-12-07: the first text said about 30 used a precision*)<br>**Time:**<br>• `chrono` 0.4.45 `DateTime<Utc>` in 6 fields of 5 serde structs (*the first text said 6 serde structs*), written as RFC 3339<br>• 4 `Utc::now()` call sites in library code, all in mood/types.rs (`new`, `with_baseline`, `stimulate`, `apply_trigger`); the other 11 of `src/`'s 15 occurrences are in tests and doc comments (ADR 014; *corrected 2026-12-07: the first text said 15 sites*)<br>• `num_microseconds` / `num_milliseconds`, hour/minute/second, `timestamp()`, `ordinal0()`<br>• no weekday and no local time<br>**JSON:** serde 1.0.229, serde_json 1.0.154 (`float_roundtrip` off) and zmij 1.0.23 fix 2.1.0's JSON text, as the untracked `rust-old/Cargo.lock` records them; this row and ADR 011 keep the versions for after `rust-old/` is deleted (*added 2026-12-07*) | language review (§1.2), `rust-old/Cargo.lock` |
| Rust benchmark record | **170 criterion benches**, recorded 2026-12-04T19:42:37Z (`bench-history.csv`, label `46e5849-dirty`). The code is identical to the `2.1.0` tag, whose commit changed only version files.<br>• `mood/stimulate` 1,845 ns (mostly the `Utc::now()` syscall), `zodiac/manifest_full` 1,946 ns, `ai/compose_system_prompt` 579 ns, `sentiment/negation` 371 ns, `personality/compose_prompt` 123 ns, `belief/world_model_update` 118 ns, `mood/apply_decay` 51 ns, `mood/classify` 8.5 ns<br>• the host is shared and noisy: unchanged benches drift ±30–50% between full runs | `bench-history.csv`, `BENCHMARKS.md` |
| Cyrius toolchain | **6.7.18** (installed; `~/.cyrius/current`) | `cyrius/VERSION` |
| Cyrius libraries | **stdlib, as 6.7.18 vendors it** (never a newer upstream release):<br>• math, alloc, freelist, atomic, result, tagged, str, fmt, io<br>• chrono, for `clock_epoch_ns()` only (§5 step 3; ADR 014, Time 5; *added 2026-12-07*; vendored at M0 part 3b for probe P8, *2026-12-08*)<br>• **bayan 1.11.1** (JSON)<br>• **sakshi 2.5.10** + log<br>• **patra 1.16.6** (storage, D8)<br>• ganita 1.2.15 (not used: kimiya's correctly rounded set is vendored instead, L1)<br>Upstream has bayan 1.11.2, sakshi 2.7.0 (2.6.0–2.6.2 before it), patra 1.17.0 and ganita 1.3.0 (all 2026-12-07), held for a later fold-in.<br>**Vendored from the siblings:**<br>• correctly rounded `exp`, `ln`, `pow`, `sin`, `cos` (kimiya 2.0.2's since M0 part 3b's re-pin, 2.0.1's before, copied from kimiya's tag by bhava's copy of sharira 2.1.1's `vendor_crmath.py`; since the re-pin the six tables are `const` string literals); `crf32.cyr` narrows `exp`, `ln` and `pow` to binary32, and `sin` and `cos` stay binary64 (ADR 010; *corrected 2026-12-07: the first text had all five narrowed, via sharira*)<br>• NaN-semantic `min` / `max` / `clamp`<br>• the shortest-digit and fixed-precision f32/f64 printers (`fmtf.cyr`, sharira's `_shar_text_fixed`)<br>• chrono 0.4.45's RFC 3339 reader and writer (selah's `rfc3339.cyr`)<br>• UCD range tables (jantu's `ucd.cyr` method) | sibling `cyrius.cyml` files, §1.2 |
| Optional AGNOS dependencies (all Cyrius now) | bhava's bridges call each sibling as follows:<br>• **bodh 2.0.2** (f64 except its psychometrics item matrix, f32; `bdh_`; *the first text said f64*): `psychology`, 16 items<br>• **jantu 2.0.2** (f32; its f64 tier is unreleased, `jnt_`): `instinct`, through `compat.rs`<br>• **jivanu 2.0.3** (f64, `jvn_`): `microbiology`, 4 fns<br>• **sangha 2.0.2** (f64, `sng_`): `sociology`, 20 items<br>• **sharira 2.1.2** (f32 `shar_` and f64 `shar64_` tiers; tagged 2.1.0 2026-12-05, 2.1.1 2026-12-06 and 2.1.2 2026-12-08, no 2.0.0 tag; *the first text named 2.0.0, not yet tagged*): `physiology`, 1 fn + `GaitType`<br>• **mastishk 2.0.2** (f64, `msk_`): `neuroscience`, `brain_mood_modifiers` + `MskBrainMoodEffect`<br>• **tanmatra 2.1.0** (f64, `Tm*`): `atomic_time`, through `TmTimeContext` and `TmSimulationClock` (its ADR 0008); *2.0.2 had neither, deferred "until bhava ports" (D11); the sibling re-pin (2026-12-09) pins 2.1.0*<br>*Re-pinned 2026-12-09 (M0 part 3b) from bodh 2.0.1, jantu 2.0.1, jivanu 2.0.2, sangha 2.0.1, sharira 2.1.1, mastishk 2.0.1 and tanmatra 2.0.2. Each of the six table carriers re-vendors kimiya 2.0.2's tables as `const` string literals (L10), and no release changes a public item the bridges name (the siblings' CHANGELOGs; P12's 110 lines from before the re-pin are unchanged). pramana 2.0.2 and ushma 2.0.1 reach bhava only through the siblings that copy their code: bodh copies both, and jantu, jivanu and sangha copy pramana's.* | sibling `VERSION`, `src/`, ADR 002s |
| Dependents | • **agnosai 2.6.1** (Cyrius) is **waiting**: its `personality` field emits `null`, "DEFER, never DROP", and `agnosai_personality_score` is "the single function to fill" once bhava lands. It needs `PersonalityProfile`, `TraitKind`, `TraitGroup` and the profile's JSON (`agnosai/docs/development/cyrius-port-plan.md:297`, `src/orchestrator/scoring.cyr:13-20`). *2026-12-19: agnosai 2.7.0 fills it from bhava 3.1.3.*<br>• **secureyeoman 0.5.5** (Rust) uses `bhava = "2.0.0"` with 7 features and stores bhava state as JSON. It stays on crates.io 2.x until its own Cyrius port (D19).<br>• **hoosh 2.12.3** (Cyrius) is listed as the sentiment consumer. Its tree today carries only svara's dependency-free scalar bridge (arousal / valence → prosody).<br>• **joshua**: no local repo.<br>• **crates.io reverse dependencies** (checked 2026-12-07), each a Rust release of a crate that has since ported or moved on: hoosh 1.3.0 (`^2.0.0`, optional, `sentiment`), dhvani 1.1.0 (`^2`, optional), agnosai 1.1.0 (`^2`), kiran 1.0.0 (`^2.0`, optional).<br>• The zugot recipe (`marketplace/bhava.cyml`) still names 2.0.0 as a `rust-crate`. `cyrius/docs/ecosystem.md` lists bhava as "In progress" | `~/Repos/*/Cargo.toml`, `cyrius.cyml`, port plans |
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
- **Correctly rounded primitives** at the precision each operation runs in (D1): binary64 in an f64 island, in either
  tier. So x86_64 ELF, x86_64 PE and aarch64 give the same bits. *(Corrected 2026-12-07: the first text said "each
  tier's precision"; ADR 010.)*
- **The range-edge sweep happens inside each milestone**, not as a library-wide audit afterwards.
- **Upstream requests never block the port.** Each gap gets three things: a local stand-in marked `UPSTREAM(Ln)`, a
  row in the ledger (§10), and a drafted issue in `docs/development/issues/`, unless upstream has already resolved it:
  then the ledger row names the release that fixes it and nothing is filed (the maintainer, 2026-12-07; §10;
  *clarified 2026-12-07*).
- **Performance is measured, not gated.** Every criterion bench gets a Cyrius twin. The Rust column is 2.1.0's
  recorded run, because nothing re-runs Rust. *(Two benches time items the port does not carry; how they are
  counted is a proposal awaiting the maintainer's confirmation, §6.2.)*
- **Three targets at every milestone**, run one at a time: x86_64 ELF, x86_64 PE (wine) and aarch64 (qemu).
- **The maintainer does all git.** Each verified milestone part ends with a summary and a request to commit.

### 0.2 Accepted 2026-12-05 (the maintainer: "Accept all"; recorded in ADR 008)

D2–D4 follow jantu's and sharira's accepted decisions. D6, D7, D12 and D17 follow sibling precedents (sharira,
sangha, mastishk, jivanu), and the table names which. D1, D5, D8–D11, D13–D16, D18 and D19 are specific to bhava.

| # | Question | Decision | Not chosen |
|---|---|---|---|
| D1 | **Version and precision.** 2.1.0 is f32 with f64 islands. Five of its seven dependencies are f64-only Cyrius libraries; jantu and sharira are f32 with a generated f64 tier. *Clarified 2026-12-07: bodh 2.0.1 is f64 except its psychometrics item matrix, the one f32 surface bhava's bridge meets (ADR 012 names bodh's other f32 fields), and jantu 2.0.1's f64 tier is unreleased (§2).* | **Both precisions, f32 first, as jantu and sharira do.**<br>• **3.0.0, the f32 tier:** 2.1.0's types, f64 islands included. Every operation and transcendental is correctly rounded to the precision it runs in.<br>• **3.1.0, the f64 tier:** generated from the f32 source by `scripts/gen_f64.py` (`bhv64_*`).<br>• The version is 3.0.0 because Rust already used 2.x (the siblings' rule, Rust 1.x → Cyrius 2.0.0, moves up one). | **f64 only** (mastishk's D1). It suits the f64 dependencies and agnosai's f64 scoring, but changes every type bhava exchanges and every stored 2.x JSON document (secureyeoman's saved state). jantu's plan records the maintainer as "lean into matching rust for time being".<br>**f32 only:** long mood and damping sessions keep f32 drift, with no way out. *Corrected 2026-12-07: the first text said "mood and rhythm simulations"; 2.1.0's rhythm and circadian code keeps no f32 state between calls, recomputing each phase in f64 and narrowing once (rhythm.rs:90–92, :163–168, :232–240; circadian.rs:136–165).* |
| D2 | **The golden corpus in git** | **Generated, not committed.** `gen.py` writes `tests/golden/` before `cyrius test`. `scripts/oracle/digests.txt` (one sha256 per file) is committed. | Commit the corpus. bhava's would be the largest of the family. |
| D3 | **How many independent models** | **Two implementations, plus the tests.**<br>• The Python model in `gen.py`, one model with a precision switch, written from the Rust text *before* the Cyrius module.<br>• The Cyrius port.<br>Guards against a misreading both share:<br>• every Rust test, ported *(7 tests have as their subject an item the port does not carry, and `test_busy_timeout_set` an 8th if ADR 013's busy-timeout proposal is accepted; how they are counted is a proposal awaiting the maintainer's confirmation, §6.2)*<br>• the reference scenarios (§6.2)<br>• `mpfr_ref.py --check`<br>• the invariants of §6.2, checked in both models | A third full model. It roughly doubles the Python work across 549 functions. |
| D4 | **Names.** Cyrius has one global namespace, and the last duplicate definition wins. | **f32 tier:** `bhv_*` functions, `Bhv*` structs, `_bhv_*` private helpers, `BHV_*` float constants. Methods become `bhv_<type>_<method>(p, …)`.<br>**f64 tier:** `bhv64_*`, `Bhv64*`, `_bhv64_*`, `BHV64_*`.<br>**Shared by both tiers:** enum members, error codes and integer constants, as `BHV_*`.<br>No identifier in any `*.cyr`, `*.cyml`, `*.tcyr`, `*.bcyr` or `*.fcyr` under `~/Repos` uses `bhv_`, `Bhv`, `BHV_`, `bhv64_`, `Bhv64`, `BHV64_` or `BHAVA_` (checked 2026-12-05). The seven sibling bundles share no name among their 4,065 fns. | `bh_`: about 40 repos use it (`bh_tex`, `bh_pairs`, `bh_genome`).<br>`bhava_`: long, and appears in sibling test-file names (`jantu/tests/bhava_compat.cyr`). |
| D5 | **Features → bundles.** Cargo features don't exist. `[features]` only selects optional `[deps.X]`, and source is gated by `[lib.<profile>]` bundles or by `-D` / `#ifdef`. | • **`[lib]`, the core bundle:** traits, zodiac, mood, archetype, sentiment, presets, ai, all of the mood-gated modules, and the store trait. Each Rust feature on this list adds no dependency once chrono and reqwest are gone, and DCE drops what a consumer never calls.<br>• **One bridge-only bundle per bridge feature**, each included after the core bundle and its dependency's bundle: `dist/bhava-instinct.cyr`, `-psychology`, `-sociology`, `-physiology`, `-microbiology`, `-atomic_time`, `-neuroscience`. Each declares its dependency `optional` with the **Rust feature name** (`instinct = ["jantu"]`, never `jantu = ["jantu"]`: the open issue where a feature named like its dependency never activates it). *Clarified 2026-12-07: the issue (I/2026-12-03-feature-naming-its-own-optional-dep-never-activates-it) is an explicit `[features]` entry that names its own optional dependency; the dependency's implicit feature does activate it (soorat's workaround). Closed in cyrius 6.7.20; the names stay.*<br>• `[lib.full]` covers everything.<br>• **`tracing`** becomes `-D BHV_TRACING` with `#ifdef`: zero cost when off, as in Rust.<br>• **`sqlite`**: see D8.<br>Probe P9 composes the bridges' stand-in builds (each feature set over `src/main.cyr`; port-parity.md §14.7); bhava's own bundles are measured as they land (M9, M10). | One profile per feature combination: 2⁷ bundles for the bridges alone.<br>A single bundle with every dependency: 873 KB and the static-data advisory before any bhava code (§1.2 row 14; *that was at bite 2's tags; since the sibling re-pin, 2026-12-09, it is 625,528 B with no advisory*). |
| D6 | **JSON** | Hand-written codecs on bayan plus the vendored `fmtf.cyr`.<br>**The f32 tier is byte-compatible with 2.x documents both ways:** shortest f32 text, chrono 0.4.45's RFC 3339 text (D9), serde's enum names, and the TraitKind map's key order. *Clarified 2026-12-07: for every value its reader keeps (ADR 011 Decision 4). In 2.1.0 too, a pub field set out of range (a `MoodVector` dimension of 2.0) writes text its reader changes (1.0), and a non-finite float writes `null`, which no reader takes.*<br>Each 2.1.0 `from = "…Raw"` reader becomes "read the Raw form, then apply the From" (clamp, NaN, capacity), with class A rows.<br>**The f64 tier** reads 2.x documents and writes f64 text. | `#derive` JSON: it has no `default`, `Option` or tagged forms, writes f32 widened, and caps at 512 per compile unit. |
| D7 | **Errors** | `BHV_ERR_*` codes, append-only: 2.1.0's `BhavaError` and `ValidationError` variants in order, then `OUT_OF_MEMORY`, `DESERIALIZE`, `BUFFER_TOO_SMALL`. A `BhvError` record holds the code, the payload texts and the f32. **Its Display text matches 2.1.0 byte for byte** (sangha's P13), because error.rs's 12 tests check the messages. `Network(reqwest::Error)` is not carried: bhava never produces it, and 2.1.0's roadmap already scheduled its removal. | Codes with no text (sharira D7): it loses the messages 2.1.0 tests. |
| D8 | **Storage.** The `sqlite` feature wraps rusqlite, which bundles C SQLite. No Cyrius SQLite binding exists anywhere in `~/Repos`. | **`trait BhvStore`** (Cyrius has native `trait` + `dyn` since 6.7.8; a probe passed 5 arguments and a `Result` through `dyn`). *Clarified 2026-12-07: `trait` with checked impls arrived in cyrius 6.7.0 and checked `dyn` in 6.7.8 (cyrius CHANGELOG); the five-argument probe has no code on file, and P10 repeats it at M0 part 3.* *Repeated 2026-12-08 by P10 (`port-parity.md` §14.8).* Plus **`BhvPatraStore` on patra 1.16.6**, following libro's `PatraStore`:<br>• ids over 255 bytes are refused (patra 1.16.6 refuses a longer `STR` value on every write; it hashes and probes an over-length query literal by its 255-byte prefix, and while a `WHERE` lookup still compares the whole literal and matches nothing, `patra_insert_row_or_ignore`'s probe can match a different stored id and answer "duplicate"; *corrected 2026-12-07, the first text said it truncates columns, which patra stopped doing at 1.13.6, and then that any query could match a different id; patra's archived issue 2026-11-05-agnostic-over-length-query-literal-clamped*)<br>• replace is DELETE+INSERT in a transaction<br>• the snapshot `seq` is computed in code<br>• "not found" is distinct from a storage or decode error (2.1.0's roadmap item)<br>Old `.db` files need a one-time migration: `scripts/migrate_sqlite_v2.py` exports them with Python's stdlib `sqlite3`, and `bhv_patra_store_import` reads the export. The profile is `[lib.store]`, under the feature name `store`.<br>*2026-12-07: ADR 013 goes beyond this decision's text on two points, each a proposal until the maintainer accepted it on 2026-12-11: `open_in_memory` is not carried (a caller opens a scratch file), and there is no busy timeout (patra 1.16.6 has none; a statement waits for the lock). ADR 009 rows 22 and 23 record them.* | (b) Ship only the trait plus an in-memory store in 3.0, and storage in 3.x.<br>(c) A JSON-lines `FileStore` (libro's other backend).<br>No consumer uses `SqliteStore` at all: secureyeoman is Rust, stays on 2.x (D19) and does not enable `sqlite` (`secureyeoman/crates/sy-core/Cargo.toml:56`); agnosai's and dhvani's Rust trees take only the four default features (*corrected 2026-12-07: the first text said only that no Cyrius consumer uses it*). If the maintainer prefers a smaller 3.0, (b) is the fallback. |
| D9 | **Time** | **`BhvTime { secs: i64, nanos: i64 }`** (selah's `history.cyr` layout):<br>• chrono 0.4.45's RFC 3339 writer and relaxed reader, from selah's `src/rfc3339.cyr` (a transcription of the same chrono version bhava pins), with civil-date arithmetic valid for any year<br>• hour, minute, second and `ordinal0` by Euclidean split; `TimeDelta`'s truncation in `num_microseconds` / `num_milliseconds`, transcribed<br>• the wall clock from the realtime clock<br>Every `_at` function is the golden-row surface. Each wall-clock function is tested by structure, between two clock reads t0 and t1, as ADR 014 Time 6 sets out: `stimulate` / `apply_trigger`, on a state with a positive, non-NaN half-life (+∞ included) and `last_updated` at least 1 µs before t0, set `last_updated` in [t0, t1] and equal their `_at` twins run at it; the constructors (`new`, `with_baseline`, `Default`) set `last_updated` in the bracket; the five indirect callers are checked exactly only at a half-life of +∞, where they equal their sequence of `stimulate_at` (or `apply_trigger_at`) calls run at the resulting `last_updated`, and at a finite half-life by the bracket alone. *Corrected 2026-12-07: the first text said every wall-clock wrapper equals an `_at` twin; only `stimulate` and `apply_trigger` have one. For the maintainer: an `_at` form for each of the five (ADR 009 row 17, decided at M4 and M5) would give them the first text's test.* | `lib/chrono.cyr`'s i64 epoch-nanoseconds: it overflows in 2262, gets dates before 1970 wrong (open issue), and writes no fractions or offsets (open issue). |
| D10 | **Text and Unicode** | **Generated tables pinned to Rust 1.100's Unicode version:**<br>• full lowercase, with SpecialCasing and Final_Sigma<br>• the Alphabetic, Numeric and White_Space properties<br>• an ASCII fast path<br>*Clarified 2026-12-07 (ADR 014, Text 2): Final_Sigma also needs the Cased and Case_Ignorable properties, and "Numeric" is Rust's `is_numeric`, general category N (Nd, Nl, No), not Unicode's Numeric_Type.*<br>The tables are generated from the UCD text files by `scripts/oracle/gen_ucd.py`, by jantu's `ucd.cyr` method; the UTF-8 decoder `_bhv_utf8_next`, which encodes no UCD data, is transcribed from sharira's and mastishk's (*clarified 2026-12-07*). Fixed-precision `{:.N}` and shortest f32 text come from sharira's printers. All of it is `UPSTREAM`, with addenda (§10). | The stdlib's `str_lower_unicode`, a simple 1:1 mapping (`lib/unicode/casefold.cyr:200`). By that mapping and SpecialCasing it gives `69` for U+0130, where Rust gives `69 CC 87`, and leaves "ΑΣ" with σ, where Rust ends in ς; P5 pins both (P5-01; M0 part 3b, bite 3, `port-parity.md` §14.12). `categories.cyr` costs about 0.9 µs per lookup (jantu's measurement, cyrius 6.7.18, 2026-12-02) and has no White_Space or Alphabetic. *Corrected 2026-12-07: the first text credited these to a probe, but P5 has not run and no sibling records one.* |
| D11 | **tanmatra's `TimeContext`** (bhava's `atomic_time` bridge) | **Ask tanmatra to add `SimulationClock` and `TimeContext` in a 2.1 release.** Its roadmap already waits on bhava as the consumer (`tanmatra/docs/development/roadmap.md:75`). File the request at M0. The bridges come last (M10). If tanmatra has not shipped by then, bhava carries a local `BhvTimeContext` stand-in transcribed from tanmatra 1.2.1's `src/bridge.rs:240` (`SimulationClock`) and `:321` (`TimeContext`) at tag `1.2.1` (textually unchanged at `rust-old/src/bridge.rs:276` and `:357` of tanmatra's 1.3.0 tree), under `UPSTREAM(L8)`, and replaces it when tanmatra ships. *Corrected 2026-12-07: the first text cited tanmatra 1.3.0's `rust-old/` lines as 1.2's.* *2026-12-09: tanmatra 2.1.0 (2026-12-08) adds both, as `TmSimulationClock` and `TmTimeContext` (its ADR 0008), so no request is filed (L8). The sibling re-pin (2026-12-09) pins tanmatra 2.1.0, so no `BhvTimeContext` stand-in is needed: the `atomic_time` bridge lands at M10 on tanmatra's types, and P12 links and calls every item of them atomic_time.rs names (`port-parity.md` §14.6; L8 says what P12's gate holds).* | Drop `atomic_time` from 3.0.<br>bhava owns `TimeContext` for good: that splits a tanmatra type across two libraries. |
| D12 | **Logging** | sakshi + `lib/log.cyr`, level-gated, with the variable `BHAVA_LOG`. Event names are 2.1.0's span names. Until sakshi checks the level in `span_enter` (an open addendum, +170–210 ns per span even when filtered), spans go through a level-gated `_bhv_span`. The whole layer sits under `#ifdef BHV_TRACING` (D5). *2026-12-07: resolved upstream in sakshi 2.6.0 (`sakshi_span_enter_at`), not in the pin (2.5.10); the stand-in stays (L6).* | Ungated spans: 268 of them, which would roughly halve hot-path throughput. |
| D13 | **Debug, PartialEq, Clone** | **`_eq`** for every 2.1.0 `PartialEq` derive. **`_clone`** for every owner (jantu's audit S2: a missing clone). `surface_parity.py` counts derives.<br>**`Debug` is not carried:** JSON is the text form, as bodh, sangha and jivanu chose. | Carry `{:?}` writers (jantu, sharira, mastishk): 121 serde types' worth of writers that no consumer reads. The maintainer may choose this instead. *Clarified 2026-12-07: library code has 126 `Debug` derives, 124 of them on public types (ADR 009 row 30); 121 is the count of public serde types.* |
| D14 | **Collections and determinism** | • `Vec`-of-struct fields become owned record arrays plus name arenas (sharira ADR 007), with fallible growth.<br>• `HashSet<TraitKind>` becomes a bitmask. *2026-12-07, for the maintainer: library code has no `HashSet`; the only two are in traits/mod.rs's `#[cfg(test)]` module (:423, :436), so there is nothing to turn into a bitmask (ADR 008 notes the same). The decision stands as accepted.*<br>• intuition's scratch `HashMap` becomes an insertion-ordered array. Its tie order becomes first-seen, where 2.1.0's is random per process (an ADR 009 row).<br>• One stable merge sort over index arrays, with each comparator transcribed. NaN keys get a specified order where Rust's is unspecified (an ADR 009 row). | `hashmap.cyr`: its seeded iteration order changes between runs. |
| D15 | **2.1.0's "v3.0 deferred" list** (roadmap) | **Breaking API items fold into 3.0.** Most dissolve in Cyrius:<br>• chrono → `BhvTime`; reqwest gone<br>• `#[non_exhaustive]` → append-only integer members with the `_ =>` arm<br>• `ArchetypeTemplate` → generated static data, not deserializable<br>• storage not-found vs error → D8 *(clarified 2026-12-07: 2.1.0's roadmap item has four parts; D8 covers not-found vs error, `delete_*` / `prune_snapshots` go to 3.3+ (§12; in Cyrius a trait member with a default body is not a breaking addition, ADR 013), `PRAGMA user_version` becomes a schema version left to M9, and "document `SqliteStore: !Sync`" becomes the one-thread handle rule; ADR 013)*<br>• deprecated `apply_environment` / `apply_brain_state` not carried<br>• sociology's `method: &str` → `BHV_AGGREGATION_*`<br>• 144 missing docs → `cyrius doc --check` requires them<br>**Model-accuracy decisions do not fold in:** ACT-R's `ln(1/(1−d))` term, the circadian trough, flow hysteresis, intuition's noisy-OR, the preference α floor, granularity, OCC relief, and the rest. 3.0 matches 2.1.0's behavior, and each model change lands in 3.2.x with its own ADR and golden-row update. | Fold the model changes in: parity with 2.1.0 could then no longer prove the port. |
| D16 | **Milestone order** | **Consumers first.**<br>• `traits` right after the foundation (M2): agnosai is waiting on `PersonalityProfile`.<br>• Then mood, then identity and sentiment (prompts, hoosh), then the rest of the library.<br>• Bridges last (M10), because they wait on sibling releases (sharira, and tanmatra per D11). *2026-12-09: both are released and pinned (sharira 2.1.2, tanmatra 2.1.0); the accepted order stands.* | Module order as in `lib.rs`. |
| D17 | **Freeze the spec's facts at M0** | `scripts/oracle/spec_facts.py` records every constant, default, signature and test name the tooling reads from `rust-old/`, so `rust-old/` can be deleted after 3.0 without breaking a script (jivanu ADR 008; mastishk `spec_values.py`). *Done at M0 part 2b (2026-12-07): the record, `scripts/oracle/spec_facts.txt`, holds 373 facts from `rustsrc.py`'s 25 readers (380 from 32 after M0 part 2c), and the tooling reads the spec only through it; `BHAVA_SPEC=check` reads `rust-old/` and requires the record's answers, and `spec_facts.py --check` runs the tools without `rust-old/` (`port-parity.md` §7).* | Discover it at deletion time, as jantu's and mastishk's 2.0.1 audits did. |
| D18 | **When to start** | **M0 begins after sharira 2.0.0 is tagged** (the maintainer's instruction). *Met 2026-12-07: sharira shipped as 2.1.0 / 2.1.1 with no 2.0.0 tag.* Only the physiology bridge (M10) actually calls sharira, so its f64 tier (2.1.0) does not gate the start. bhava's 3.1.0 f64 tier would like sharira 2.1.0 and jantu 2.1.0 for its f64 bridges. *2026-12-07: sharira 2.1.0 has shipped its f64 tier, so only jantu 2.1.0 is still wanted (§12).* | Start now on everything except physiology. |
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
- **libro** for its `PatraStore` practice on patra. libro has no trait (`libro/src/store.cyr:3`: "Cyrius has no
  traits"); its stores share only a naming pattern, so `trait BhvStore` is bhava's own (*corrected 2026-12-07*).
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
| 1 | `DateTime<Utc>` in serde structs, RFC 3339 text, µs/ms durations, hour/min/sec, `ordinal0` | `lib/chrono.cyr`: i64 epoch-ns, whole-second `iso8601`, `Z` only; dates before 1970 wrong (I/2026-11-09-chrono-dates-before-1970-silently-wrong), no fraction or offset (I/2026-11-14-chrono-rfc3339-has-no-fraction-or-offset) | yes | D9: `BhvTime` + selah's rfc3339; addendum to I/2026-11-14-chrono-rfc3339-has-no-fraction-or-offset |
| 2 | Full Unicode lowercase, `is_alphanumeric`, White_Space, char iteration, `{:.N}` | `str_lower_unicode` is simple 1:1; `categories.cyr` has general categories only; no public UTF-8 decoder; `fmt_float_buf` is not Rust's `{:.N}` (I/2026-12-03-fmt-float-buf-is-not-rusts-fixed-precision: ties go to even, 2.5 at 0 decimals prints "2.0"; jantu's unfiled addendum measured 1.5 → "1.0", cyrius 6.7.18, 2026-12-03; *citation corrected 2026-12-07*); `str_builder` does not free the outgrown buffer (I/2026-11-13-str-builder-grow-never-frees-the-outgrown-buffer) | yes | D10: generated tables; a decoder transcribed by hand, `_bhv_utf8_next` (*corrected 2026-12-07: the first text had it generated*); sharira's printers; `_a` builders, reused |
| 3 | Maps: in practice `Vec`s searched linearly; 2 real `HashMap`s (a scratch map, and the profile's serde map); no `HashSet` in library code (the two in traits/mod.rs are in its test module; *corrected 2026-12-07, the first text counted 1 `HashSet<TraitKind>`*) | `hashmap.cyr` with per-process seeded order; no ordered map | no | D14: record arrays, insertion order (no bitmask is needed) |
| 4 | `BhavaStore`, an object-safe trait with 14 methods | native `trait` with checked impls (6.7.0) and checked `dyn` with a compiler-checked vtable (6.7.8; *corrected 2026-12-07*); precedents in pramana (`src/rng.cyr:15`) and sandhi | no | D8: `trait BhvStore` returning codes, with out-pointers |
| 5 | `BhavaError` (9 variants with String/f32 payloads); 4 other data enums | compiler sum types (`enum …: stack`; `lib/tagged.cyr`'s `Option`, `lib/result.cyr`'s `Result`), but a variant carries one word, returned as a register pair or boxed: it cannot hold several fields or an f32 or struct payload, and cannot be a struct field (*corrected 2026-12-07, the first text said "no tagged unions"*); a small-struct `Result` payload is read as an address (I/2026-11-08-small-struct-result-payload-read-as-address) | yes | D7: codes plus a `BhvError` record; data enums become kind + fields, with externally tagged JSON written by hand (`ValidationError` derives no serde, so it has none) |
| 6 | SQLite (rusqlite, bundled) | no binding. patra 1.16.6 has a SQL subset; `STR` values over 255 bytes are refused on write, but an over-length query literal is hashed and probed by its 255-byte prefix (a `WHERE` lookup still compares it whole and matches nothing; `patra_insert_row_or_ignore`'s probe can match a different stored id); a `WHERE` on a TEXT column is accepted and never matches (patra's documented contract since 1.10.2), and TEXT cannot be indexed (*corrected 2026-12-07*). There is no in-memory database (`patra_open(path)` opens or creates a file, the pinned `lib/patra.cyr:6312`) and no lock timeout (statements `flock` without `LOCK_NB` and nothing retries, :265–267, :8238); both unchanged at patra 1.17.0 (*added 2026-12-07*) | yes | D8: `BhvPatraStore`; ids over 255 bytes refused (L9). No `open_in_memory` and no busy timeout: ADR 013 decision 9's proposals, awaiting the maintainer's confirmation (ADR 009 rows 22, 23; *added 2026-12-07*) |
| 7 | `tracing`, 268 spans plus 5 events, zero cost when off | sakshi events; `SAKSHI_LEVEL` compiles levels out; `span_enter` does not check the level (mastishk addendum) | yes | D12: `_bhv_span`, `#ifdef BHV_TRACING` |
| 8 | 121 public serde types: nested structs, `Vec` / `VecDeque` (12 of the `Vec`s hold tuples), 6 fixed arrays, 12 `Option` fields (11 `Option<T>`, plus `NatalChart.placements`, 14 `Option<ZodiacSign>`), unit and tagged enums, `default` ×3, `transparent` ×2, `with` ×1, `skip` ×1, `from` ×6, 3 hand-written `Deserialize` impls, and `ManifestedProfile`'s 12 feature-gated fields (*corrected 2026-12-07: the first text counted 19 `Option`s and left out the tuples, arrays, hand-written readers and gated fields*) | bayan 1.11.1's tree handles every shape. **Any duplicate key refuses the document**, where serde's map keeps the last. It also refuses a lone surrogate escape anywhere and any integer outside i64, reads `-0` as the integer 0 and `1e400` as ±inf, and accepts raw control bytes and invalid UTF-8 in strings. Nesting is capped at 128 (serde_json refuses past 127 levels in what it reads); about 14–25 ns per byte (selah's measurement; *corrected 2026-12-07, the first text said 15–25*) | minor | D6: hand codecs; the reader checks UTF-8 and corrects the rest before or after bayan (ADR 011 Decision 5); numbers read as the nearest binary32 / binary64 of their text (ADR 009 row 31); duplicate keys and what bayan refuses inside a member serde skips get ADR 009 rows (19, 20). Nothing is filed: bayan 1.11.2 resolves most of these upstream, not in the pin (L7; *corrected 2026-12-07, the first text planned a bayan addendum*) |
| 9 | 17 features | `[features]` selects only optional deps; profiles and `#ifdef` gate source; no count limit. An explicit `[features]` entry that names its own optional dependency never activates it; the dependency's implicit feature does (I/2026-12-03-feature-naming-its-own-optional-dep-never-activates-it; *clarified 2026-12-07*) | no | D5 |
| 10 | `exp`, `ln`, `pow` (f32 and f64), `sin`, `cos` (f64), `sqrt` | sharira vendors kimiya 2.0.1's correctly rounded set and `crf32.cyr` | no | vendor sharira's set. **No transcendental bhava needs is missing.** *(Re-pinned 2026-12-09: sharira 2.1.2 and bhava both vendor kimiya 2.0.2's set, which quiets a signaling NaN, with byte-identical tables.)* |
| 11 | Stable sorts with NaN-tolerant comparators, `total_cmp`, `sort_by_key(Reverse)` | only `vec_sort_by` (introsort, unstable); no-stable-sort is open (I/2026-11-11-no-stable-sort) | yes | D14: one stable merge sort |
| 12 | `cyrius port` | moves the tree, `target/` included, into `rust-old/`. Overwrites CLAUDE.md, the roadmap and the workflows; writes 0.1.0; omits `bench`; `--dry-run` under-reports (I/2026-11-08-cyrius-port-clobbers-project-docs-and-omits-bench) | yes | §5 steps 1–2. bhava's `target/` is **5.8 GB**: `cargo clean` first |
| 13 | 232 closures; about 196 iterator adaptors; `evict_min<T>(…, impl Fn)` | closures capture floats untyped (I/2026-11-15-closure-captured-f64-is-untyped-in-arithmetic) | no | explicit loops; one copy per type instead of generics |
| 14 | Build size | the 7 sibling bundles plus the stdlib under `--dce`, with nothing called: 1.58 s compile, 873 KB binary, 357,600 B of static data. **The advisory fires.** bayan alone is a 403 KB floor *(re-measured at the pin at M0 part 3b, on x86_64 ELF, under a `main` that calls `alloc_init` and `println` and nothing of the bundles: the seven bridges' bundles are 873,464 B with 357,664 B of static data in P9's empty program (2026-12-08, `port-parity.md` §14.7) and 873,456 B with 357,664 B in P12's (§14.6); with patra, 882,776 B and 362,112 B; bhava's math layer adds 47,352 B of static data, giving 405,016 B and 409,464 B (P12). bayan on P9's empty program is 390,272 B, 364,933 of it string pool, so 403 KB does not reproduce. The 1.58 s is close to the seven's build less the dependency resolve (2.92 s less 1.43 s: 1.49 s, in scratch). How this row's figures were taken is not pinned)* *At the sibling re-pin (2026-12-09) the advisory does not fire. On P9's empty program the seven bridges' bundles are 625,528 B with 50,168 B of static data, and with patra 634,840 B and 54,608 B (`port-parity.md` §14.7); on P12's, 625,520 B and 634,832 B with the same static data (§14.6). bhava's math layer from kimiya 2.0.2 adds 544 B of static data (P9); with commit 9bfabfc's, kimiya 2.0.1's tables as writable arrays, it added 47,360 B (47,352 B beside all eight bundles; P12).* | no blocker | D5's bridge-only bundles; the advisory is accepted only in `full` builds, as sharira's gates accept it. *M0 part 2a: six of the seven bridges' siblings vendor kimiya's tables under their own prefix (declared 33,512–53,152 B each: jantu 46,792, bodh 39,872, sangha 33,512, sharira 53,152, jivanu 33,512, mastishk 46,792; bhava's own copy 46,792), so core plus one bridge may cross the line too; P9 measures each combination, and a crossing outside `full` goes to the maintainer (L10). Measured at M0 part 3b (P9, `port-parity.md` §14.7; P12, §14.6): the core plus `physiology` (137,480 B of static data on x86_64 ELF) and the core plus `neuroscience` (132,952 B) crossed on all three targets, and no other single bridge did. The siblings' fix (their tables as `const` string literals) is released and re-pinned (2026-12-09, L10).* *Re-measured at the re-pin (P9 `--all --check` on the three targets, `port-parity.md` §14.7): no set of the 39 prints the advisory on any target, `full` included. Static data on x86_64 ELF: core 51,224 → 4,408 B, core plus physiology 137,480 → 22,904, core plus neuroscience 132,952 → 24,760, the seven bridges 405,016 → 50,712, `full` 409,464 → 55,152 (75,920 B under the line). Each of bhava's six tables occurs once in each of the 33 binaries of P9's gate sets, the siblings' copies included (measured at the re-pin, not gated).* |

---

## 2. What is different about bhava

- **The largest port in the family so far.** It is 11,237 lines (*corrected 2026-12-07 from 11,239*), against 2,617 for
  sharira and 4,628 for mastishk. It has 1,487 tests (3.5–5.7× theirs), 170 benches (5–10×) and 121 public serde types
  (128 with the private `…Raw` helpers). Every milestone splits into module-sized parts (CLAUDE.md task sizing). §7
  estimates 125–200 verified parts.
- **Mostly text, time and state, not numerics.** The math is bounded arithmetic on six-component mood vectors and
  five-level traits, plus a handful of transcendentals (§1.2 row 10). Most of the risk is elsewhere:
  - sentiment tokenization under full Unicode rules (D10);
  - prompt and description text built byte for byte;
  - RFC 3339 timestamps in stored JSON (D9);
  - storage (D8).
- **Consumers are waiting on both sides.** agnosai (Cyrius) has a `null` hole shaped like bhava's traits. secureyeoman
  (Rust) persists bhava 2.x JSON, which 3.0 must read back.
- **Seven Cyrius dependencies at mixed precisions.** jantu is f32 (its f64 tier is unreleased) and sharira ships an
  f32 and an f64 tier; bodh is f64 except its psychometrics item matrix (f32); jivanu, sangha, mastishk and tanmatra
  are f64. Of the five bridges to f64 siblings, bhava widens its f32 inputs at two (psychology, sociology) and
  narrows results with `as f32` at four (those two, microbiology, neuroscience), as 2.1.0's `f64::from` / `as f32` do;
  atomic_time is f64 throughout. physiology (sharira, f32) narrows only its own f64 `ln` in `arousal_from_heart_rate`
  and passes `body_mass_to_bmr`'s f64 through (ADR 012 Decision 7; *clarified 2026-12-07*). *Corrected 2026-12-07:
  the first text said the f32 tier widens at five bridge boundaries.* mastishk 1.x kept its state in f32 and mastishk
  2.0 is f64, so `neuroscience` results differ from 2.1.0's bits by design: class F rows and an ADR 009 row.
- **A wall clock inside the library.** 4 `Utc::now()` call sites in library code (15 occurrences in `src/`; *corrected
  2026-12-07*). `stimulate` and `apply_trigger` have `_at` twins since 2.1.0, which carry the golden rows. The
  constructors (`EmotionalState::new`, `with_baseline`, `Default`) and five functions that reach the clock through
  `stimulate` / `apply_trigger` have none; every wall-clock path is checked structurally (D9, ADR 014). *Corrected
  2026-12-07: the first text said every site had a twin.*
- **2.1.0 already defines non-finite behavior** (ADR 007). NaN and ±inf rows are class A expectations, not open
  questions.
- **Rust took 2.x.** The port is 3.0.0, and 2.1.0's own "v3.0 deferred" list is partly absorbed (D15).

---

## 3. Accuracy

- **Method** (as in the siblings):
  - `gen.py` evaluates the Python model from the Rust text;
  - every `+ − × ÷ √` is rounded to the precision it runs in (D1): binary64 in an f64 island, in either tier
    (*corrected 2026-12-07: the first text said "the tier's precision"*);
  - every transcendental is evaluated in MPFR and rounded once;
  - Rust's operation order is kept, with no regrouping.
- **Where Cyrius beats 2.1.0.** On x86_64 Linux, 2.1.0 calls glibc's binary32 `expf` / `logf` / `powf` and binary64
  `exp` / `log` / `sin` / `cos`, which misround a small fraction of arguments. The decay's `2.0f64.powf` is glibc's
  `exp2` in a release build, where LLVM rewrites pow(2.0, y), and `pow` at opt-level 0; 2.1.0 makes no other binary64
  `pow` call (*corrected 2026-12-07 at M0 part 2b: the first text listed `expf` / `logf` / `powf` / `sin` / `cos`;
  ADR 010, "What 2.1.0 calls" and "How those calls lower"*).
  - **bhava's figures** (`libm_model.py --report`, M0 part 2b, glibc 2.44; `port-parity.md` §6; *added 2026-12-07*):
    glibc misrounds 9 of the 5,907 class C rows that model 2.1.0's calls in its FMA variant and 8 in its SSE2
    variant, each by 1 ulp, and 10 of the 18 binary32 midpoint arguments.
  - **sharira's** (its `libm_model.py`, 2026-12-02): glibc 2.44 misrounded `logf` on 5 of 532 class C rows and none
    of the `expf` (825), `powf` (765) or binary64 `pow` (982) rows; bhava calls no binary32 `cos` (*corrected
    2026-12-07: the first text quoted soorat's `cosf` figure, 1 in 75, as sharira's `cr_verify.py`*).

  The port is correctly rounded on all three targets (`cr_verify.py`, `port-parity.md` §5). Class F (1) lists every
  row where 2.1.0's modelled bits differ.
- **Where accuracy costs.** A correctly rounded primitive costs 45–154 ns per call in sharira's M0 timing (its P9,
  2026-12-02, cyrius 6.7.18), about 2.2–4× the 6.7.18 builtins (x87 `exp` and `ln`; fdlibm polyfills for `sin` and
  `cos`); bhava's P7 measures its own (*corrected 2026-12-07: the first text gave 100–200 ns from
  `muscle_current_force`, which is two transcendentals*): 40.7–137.1 ns on this host's x86_64 ELF and 487–1,440 ns on
  a Raspberry Pi 4 (`port-parity.md` §14.14, P7's record, *added 2026-12-09*). bhava's hot paths are mostly
  arithmetic. The decay path pays one binary64 `pow` per `apply_decay`; `CircadianRhythm::alertness` pays two `cos`,
  `BiorhythmSet::modulate` one `sin` per cycle, and the ultradian and seasonal rhythms one `sin` / `cos` each
  (*corrected 2026-12-07*). Two call sites stand out in P7's record. The decay's `pow(2, y)` costs what `pow` costs on
  sharira's arguments, at y = −1 too, where it takes no shortcut (P7-05.01, .02: 130.7 ns on x86_64 ELF, 2.57 times
  Rust's whole `apply_decay`). The ultradian `sin`, whose argument τ·t/5400 at a Unix time t lies past 2^20, where
  kimiya reduces by Payne–Hanek, costs 8.71 times `sin` on sharira's arguments (P7-05.03: 656.2 ns; *added
  2026-12-09*).
- **What f32 costs bhava (probe P6).** It measures the f32 drift of long `stimulate_at` / `apply_decay` sessions and
  damping sessions, and the rhythm clocks' one narrowing per call (they keep no f32 state between calls), against
  binary64: the reference model at M0, the f64 tier once M12 builds it (*corrected 2026-12-07*). That table goes into
  ADR 012 and motivates 3.1.0. *Measured 2026-12-09 (M0 part 3b, bite 3; `port-parity.md` §14.13; ADR 012, "What f32
  costs"): model figures from `scripts/p6_drift.py`, which reports the f32 tier against binary64 and, beside it, each
  tier against exact arithmetic on its own inputs (MPFR at 256 bits; clarified 2026-12-09). The decay factor's
  narrowing drops a call's decay at Δt ≤ 12 µs with the default half-life (300 s) and ≤ 3,714 µs with a 1-day one,
  and stops the state short of its baseline (0.25 short at 1 day and 60 Hz). The f64 tier loses no decay from 1 µs at
  half-lives up to a week and stalls only far later and closer (7.2e-13 short after 705,016 ticks at the default
  half-life and 60 Hz, a scratch measurement), and flips at decimal ties where the f32 tier does not (§11). 3.0 keeps
  the lost and stalled decay, documented, and "decay at sub-ulp factors" joins the 3.2.x backlog with its own ADR then
  (§12; the maintainer, 2026-12-09).*

---

## 4. Scope

### 4.1 Everything, by milestone

Each f32 module gets a generated f64 twin at M12, as accepted (§7). Until then `gen_f64.py --check`, which runs in every
gate from M0 part 3 (§7), requires no twin: it checks the conventions, the bundle listing, the shared files' pairs and
the freshness of any twin that exists (*corrected 2026-12-07 at M0 part 2b's review: the first text said from M1a, and
the conventions only*). **Proposed, awaiting the maintainer's confirmation (ADR 012, Decision 3):** each twin is
generated and committed with its module from M1a, as jantu's and sharira's were from their M1, so `--check` also fails
on a missing or stale twin; the twins' golden rows, bundles and release still wait for M12. The gates compile fresh
twins before M12 either way: `gen_f64.py --build` compiles the f32 tier, a fresh twin of every tier module and
`[lib.dual]` in `build/gen-f64/`, warning-free, from M0 part 3, as sharira's `--build` did from its M1 (*corrected
2026-12-07 at M0 part 2b: the first text left this open, to be settled with `gen_f64.py`; §7*). *(2026-12-07: this
paragraph's first edit gave the M1a timing as a correction; it is ADR 012's proposal, and the accepted M12 stands until
the maintainer confirms it.)*

**Shared files are never transformed** (ADR 012, Decision 5; *added 2026-12-07*). They hold precision-free code or
both tiers' pairs, written by hand or by their own generator (`vendor_crmath.py`, `gen.py`): `crmath_data.cyr`,
`crmath.cyr`, `crf32.cyr`, `mathx.cyr` and `constants.cyr` today, and `time.cyr`, `ucd.cyr`, `text.cyr`, `fmtf.cyr`
(both tiers' shortest printers, as in sharira), `error.cyr`, `logging.cyr`, `json.cyr` and `owned.cyr` as they land.
So `BhvTime`, `bhv_time_now`, `_bhv_utf8_next`, `_bhv64_cr_*` and the `_bhv_km_` names are shared, never produced by
`gen_f64.py`.

**A module's precision-free part is `src/<module>_shared.cyr`**, a shared file beside its generated
`src/<module>_data.cyr`: its enums, their codecs and names, and its integer constants, as in jantu and sharira
(*added 2026-12-07 at M0 part 2b*; ADR 012 Decision 5). A tier module declares no `const`, `enum` or `#define`:
its twin would declare a `const` again, which cyrius 6.7.18 refuses (`const … is declared twice`), and enum members
are defined once (D4). Every tier module, its `_shared.cyr` and its `_data.cyr` must be listed in some `[lib…]`
bundle of `cyrius.cyml`; `gen_f64.py --check` refuses one that no bundle lists, and `--build` compiles `[lib]`'s
(a module that only a bridge bundle takes is compiled there too when its sibling is binary64 alone, with the
sibling's bundle, from M10 part 2; another's is listed, and its suite compiles it).

Doc tests are 90 in all, attributed by the ledger at M0 (M1a 6, M4 1, M5 1, M6 5, M8 3, M10 74).

| Milestone | Rust modules | Code lines | Unit tests | Benches | Cyrius module(s) (f32 tier) |
|---|---|---|---|---|---|
| M1a | *(primitives, NaN helpers, constants)*, `types.rs`, `curves.rs`, `error.rs`, `macros.rs` | 268 | 59 | 5 | `crmath*.cyr` (vendored), `crf32.cyr`, `mathx.cyr`, `constants.cyr`, `types.cyr`, `curves.cyr`, `error.cyr`, `logging.cyr` |
| M1b | *(JSON, text, time, collections)* | — | — | — | `fmtf.cyr` (vendored), `json.cyr`, `ucd.cyr` (generated), `text.cyr`, `time.cyr` (`BhvTime`, rfc3339), `owned.cyr` (record arrays, arenas, stable sort) |
| M2 | `traits/{kind, profile, ocean, descriptions, mod}.rs` | 918 | 105 | 17 | `traits.cyr`, `traits_data.cyr` (generated descriptions) |
| M3 | `mood/{types, baseline, memory, history, prompt, contagion, plutchik, damping, triggers, mod}.rs` | 1,284 (*corrected 2026-12-07 from 1,286: mood/mod.rs's `#[cfg(test)]` / `mod tests;` are test wiring*) | 144 | 23 | `mood*.cyr` |
| M4 | `archetype`, `spirit`, `presets`, `sentiment`, `monitor`, `ai` | 1,322 | 169 | 27 | one `.cyr` each; `sentiment_data.cyr` (generated keyword tables) |
| M5 | `relationship`, `appraisal`, `stress`, `regulation`, `growth`, `rhythm`, `microexpr`, `affective`, `proximity`, `reasoning`, `eq`, `display_rules` | 1,768 | 232 | 19 | one `.cyr` each |
| M6 | `energy`, `circadian`, `flow`, `salience`, `actr`, `preference`, `active_hours`, `environment` | 1,629 | 195 | 20 | one `.cyr` each |
| M7 | `belief`, `intuition`, `aesthetic` | 1,463 | 140 | 21 | one `.cyr` each |
| M8 | `zodiac` | 1,055 | 93 | 6 | `zodiac.cyr`, `zodiac_data.cyr` |
| M9 | `store`, `storage` | 367 | 17 | — | `store.cyr` (`trait BhvStore`), `patra_store.cyr` (`[lib.store]`) |
| M10 | `psychology`, `sociology`, `physiology`, `microbiology`, `atomic_time`, `neuroscience`, `compat` | 1,068 | 208 | 26 | one bridge-only bundle each (D5) |
| M11 | `tests/integration.rs`, `examples/npc_personality.rs`, the `serde` bench group | — | 35 integration | 6 | `docs/examples/npc_personality.cyr` + `.expected` |

**Totals:** 11,237 lines (*corrected 2026-12-07 from 11,239*), 549 of 549 public functions and methods accounted for
(ported, or mapped to an ADR 009 row: 29 for the two deprecated functions, and 23 for `open_in_memory` if ADR 013's
proposal is confirmed), 1,362 unit tests, 35 integration tests, 90 doc tests and 170 of 170 benches (*how the 7 tests
and 2 benches of items not carried, and `test_busy_timeout_set` as an 8th test, count is a proposal awaiting the
maintainer's confirmation, §6.2*). `lib.rs` (95 lines of module wiring) becomes the bundle lists. Each module's JSON
codecs, `_eq` and `_clone` land in that module's part.

### 4.2 Rust features → Cyrius

| Rust feature | Cyrius |
|---|---|
| `traits`, `mood`, `archetype`, `sentiment`, `presets`, `ai` | `[lib]`; DCE drops what a consumer never calls (D5) |
| `instinct`, `psychology`, `sociology`, `physiology`, `microbiology`, `atomic_time`, `neuroscience` | bridge-only bundles `dist/bhava-<feature>.cyr`, each with its optional `[deps.<sibling>]` under the Rust feature name (D5) |
| `sqlite` | `[lib.store]` on patra, under the feature name `store` (D8) |
| `tracing` | `-D BHV_TRACING`; `BHAVA_LOG` (D12) |
| `full` | `[lib.full]` |
| *(new)* f64 precision | `[lib.f64]`, the bridge-only f64 bundles, and `[lib.dual]`, at 3.1.0 (D1); whether `[lib.store]` and `[lib.full]` get f64 counterparts is open (§12) |

### 4.3 API changes in the Cyrius version (seed for ADR 009)

*Clarified 2026-12-07:* this table's row numbers are not ADR 009's. ADR 009's register numbers its rows by section
and maps rows 1–20 here to its rows 1, 2, 3, 4, 5, 16, 6, 12, 7, 13, 14, 19, 29, 11, 21, 10, 24, 25, 26 and 27, so
"§4.3 row N" never names an ADR 009 row. The register (rows 1–36 at M0; 35 and 36, two sibling divergences the
bridges inherit, added at the sibling re-pin, 2026-12-09; 37 and 38, the newtypes, the classifier and `evict_min`,
added at M1a part 3, 2026-12-10) is the source of record.

| # | Rust 2.1.0 | Cyrius 3.0.0 (f32 tier) / 3.1.0 (f64 tier) | Golden comparison |
|---|---|---|---|
| 1 | f32 parameters and returns | the same types; an f32 result comes back as bits in an `i64`, bound with `var r: f32 = bhv_…(…)`. The f64 tier is `bhv64_*`, f64 throughout | each tier against its own reference |
| 2 | methods, `new`, `Default`, preset constructors | `bhv_<type>_<method>(p, …)`, `bhv_<type>_new(out, …)`, `bhv_<type>_default(out)` | per function |
| 3 | `Vec` / `VecDeque` / `String` fields | owned record arrays and arenas with fallible growth; `_drop`, `_clone` | element-wise; text as bytes, class A |
| 4 | `Option` fields and returns | presence flag, −1 sentinel, or presence plus out-pointer | class A |
| 5 | `Result<T, BhavaError>`, `BhavaError`, `ValidationError` | value-form `Result` / `BHV_ERR_*` codes, append-only; Display text byte for byte; `Network` not carried (D7) | code and text, class A |
| 6 | `chrono::DateTime<Utc>` | `BhvTime {secs, nanos}`; the same RFC 3339 text (D9) | text and fields, class A |
| 7 | data enums (`DisplayRule`, `RegulationStrategy`, `ActionTendency`, `ValidationError`) | kind + fields; the first three keep the same externally tagged JSON, and `ValidationError`, which derives no serde (archetype.rs:285), has no JSON (*corrected 2026-12-07*) | class A |
| 8 | `&'static str` tables (descriptions, presets, archetype templates, sentiment keywords) | generated static data; `ArchetypeTemplate` is no longer deserializable (D15) | class A |
| 9 | exhaustive and `#[non_exhaustive]` enums | integer `BHV_*` members, append-only, shared by both tiers | class A |
| 10 | intuition's scratch `HashMap` iteration (random tie order) | insertion order: ties go to the first source seen (D14) | class A |
| 11 | stable sorts with `partial_cmp…unwrap_or(Equal)` on NaN keys | a specified order for NaN keys (D14) | rows with NaN at every position |
| 12 | serde map of TraitKind: the last duplicate key wins | the document is refused (bayan) (D6); *since 3.2.0 the last wins here too (ADR 009 row 19)* | reader rows, class A |
| 13 | deprecated `apply_environment`, `apply_brain_state` | not carried; use `environment_adjusted` / `brain_adjusted` (D15) | — |
| 14 | sociology `method: &str` (a typo silently gives the mean) | `BHV_AGGREGATION_*` members (D15) | class A |
| 15 | `SqliteStore`; `load_*` returns `Option` (not-found and errors conflated); a 5 s busy timeout; `open_in_memory`; `SqliteStore: !Sync` (2.1.0's roadmap: document it) | `BhvPatraStore` behind `trait BhvStore`; not-found distinct from errors; ids over 255 bytes refused; migration from `.db` (D8); a handle belongs to one thread, which is how "document `!Sync`" lands (ADR 013). *Added 2026-12-07, accepted 2026-12-11 (ADR 013; ADR 009 rows 22, 23):* no busy timeout (patra 1.16.6 has none; a statement waits for the lock), and no `open_in_memory` (a caller opens a scratch file; 15 of the 16 tests that open through it port onto scratch files, and the 16th is `test_busy_timeout_set`) | round-trip rows, class A |
| 16 | `tracing` spans; 2.1.0 uses no `EnvFilter` and installs no subscriber, so the consumer's subscriber filters (*corrected 2026-12-07*) | `BHAVA_LOG` level names; `-D BHV_TRACING` (D12) | parsing rows, class A |
| 17 | `neuroscience` on mastishk 1.x (f32 state) | mastishk 2.0.2's `MskBrainMoodEffect` (2.0.1's until the sibling re-pin, 2026-12-09, which changes no public item), the same 28 f64 fields (already f64 in mastishk 1.3.0's `BrainMoodEffect`), computed from an f64 state; nothing is widened, and results are narrowed as 2.1.0 does (*corrected 2026-12-07: the first text said inputs are widened*) | class F (3), listed |
| 18 | `sociology` slices of `Vec<(usize, f64)>` adjacency | an `SngAdjacency` built and dropped per call, or cached by the caller | class B |
| 19 | `psychology::trait_reliability(&[Vec<f32>])` (psychology.rs:289), which calls bodh's `cronbachs_alpha` (*corrected 2026-12-07*) | bodh 2.0.2's flat row-major matrix (2.0.1's until the sibling re-pin, 2026-12-09, which changes no public item); whether bhava's form takes rows (refusing ragged ones with 2.1.0's 0.0) or the flat matrix is settled at M10 (ADR 009 row 26; *corrected 2026-12-07: the first text had a flat matrix refuse ragged input*; *settled at M10 part 2, 2026-12-11: the flat matrix*) | class A on the refusal |
| 20 | `atomic_time`'s `tanmatra::bridge::TimeContext` | tanmatra 2.1.0's `TmTimeContext` and `TmSimulationClock` (its ADR 0008; D11; ADR 009 row 27) | class B |

### 4.4 Not carried

Rust mechanics only:
- `#[inline]` (`#must_use` stays)
- lifetimes; `Clone` / `Copy` derives, which become struct copies or `_clone`
- `Send` / `Sync` assertions (error.rs)
- the generic serde helpers
- `Hash` derives
- `Debug` (D13)

Dependencies: chrono, reqwest, rusqlite, serde, serde_json, thiserror, tracing, criterion.

Nothing observable is dropped except `BhavaError::Network` and the two deprecated functions (D7, D15),
`ArchetypeTemplate`'s reader (D15; ADR 009 row 12) and the `Debug` text (D13; row 30). ADR 013's decision 9
(accepted 2026-12-11) also drops `SqliteStore::open_in_memory` and the 5 s busy timeout (rows 23 and 22). *Corrected 2026-12-07: the first text named only `Network` and the deprecated functions.*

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
2. **Repair what the scaffold overwrites** (I/2026-11-08-cyrius-port-clobbers-project-docs-and-omits-bench). Restore
   from git.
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
   - **Keep `VERSION` at 2.1.0** until M11 (*set to 3.0.0 at M11, 2026-12-11*).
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
     bayan, sakshi, log), and `chrono`: `bhv_time_now()` calls `clock_epoch_ns()` (`lib/chrono.cyr:190`; ADR 014,
     Time 5; *added 2026-12-07*). *2026-12-08: chrono joined at M0 part 3b, ahead of `time.cyr` (M1b), so probe P8
     measures the clock on the three targets.*
   - Optional deps, `git` + `tag` + `modules = ["dist/<name>.cyr"]`:
     - `[deps.bodh]` 2.0.2, `[deps.jantu]` 2.0.2, `[deps.jivanu]` 2.0.3, `[deps.sangha]` 2.0.2;
     - `[deps.sharira]` 2.1.2 (no 2.0.0 tag exists; *the first text said 2.0.0*), `[deps.mastishk]` 2.0.2,
       `[deps.tanmatra]` 2.1.0;
     - *re-pinned 2026-12-09 (M0 part 3b) from bodh 2.0.1, jantu 2.0.1, jivanu 2.0.2, sangha 2.0.1, sharira 2.1.1,
       mastishk 2.0.1 and tanmatra 2.0.2: `cyrius.lock` is re-pinned, `lib/` is re-vendored with every feature, each
       `lib/<sibling>.cyr` equals its tag's dist file, and `cyrius deps --locked` with every feature agrees (L8, L10)*;
     - `[deps.patra]` at git tag 1.16.6, optional, selected by the `store` feature: that tag's `dist/patra.cyr` is
       byte-identical to 6.7.18's `lib/patra.cyr`, and libro pins the same tag (`libro/cyrius.cyml:128-130`; ADR 013;
       *tag added 2026-12-07*).
   - The stdlib list grows as modules land; today's `cyrius.cyml` names only what M0's code calls (*noted
     2026-12-07*).
   - `[features]` under the Rust names (D5).
   - `[lib]` in dependency order: no `src/` file includes another.
   - `[test] stdlib = ["assert", "bench"]`.
4. **Math check** (P1). Take sharira's list:
   - NaN `min` / `max` / `clamp`;
   - `is_nan` as `x != x`, and `is_finite` / `is_infinite` as bit tests (*corrected 2026-12-07: the first text made
     `is_nan` a bit test too; ADR 010*);
   - casts (saturating, NaN → 0);
   - `total_cmp`'s order;
   - the −0.0 seed of float `Sum`;
   - `powi`'s multiplication order;
   - signed zeros, including the two cases Rust 1.100 leaves unspecified: the +0 / −0 tie of `min` / `max` (the port
     returns the second operand, ADR 009 row 32) and the sign of a zero `clamp` result when the bounds and the value
     mix zero signs (the port keeps the value, as core's two comparisons, which 2.1.0's `clamp_or` calls, do, row
     33) (*added 2026-12-07*).

   Add bhava's own:
   - `f32::clamp` passing NaN through, against 2.1.0's `clamp_or`;
   - `round` (half away from zero);
   - `ceil` (damping's sub-step count, mood/damping.rs:66) and `copysign` (microexpr.rs:90) (*added 2026-12-07*);
   - f64 `rem_euclid`;
   - `ln` of constants (`5.0f32.ln()`);
   - `u64` counters (belief);
   - the saturating float-to-integer casts it does use (`as i8` after `round` in traits, `as u32` in damping's
     sub-step count and microexpr); *2.1.0 has no `as usize` from an f32 (corrected 2026-12-07)*; and
     `capacity.saturating_mul(4)` (actr.rs:111, :196): Rust's `usize` saturates at 2⁶⁴ − 1, and the port's i64
     capacities saturate at `i64::MAX` (ADR 009 row 34; *corrected 2026-12-07, the first text said it wraps*).
5. **The reference tooling** (`scripts/oracle/`, Python only):
   - from the siblings: `golden.py` (TSV format 1, `g:` / `f:` hex tokens), `mpfr_ref.py` (24 and 53 bits),
     `rustsrc.py`, `gen.py` (`--write` / `--check` / `--digests`, both tiers in one run, as the siblings'; *corrected
     2026-12-07: the first text gave it a `--prec 32|64` switch, which no sibling's `gen.py` takes, ADR 012 Decision
     9*), `libm_model.py` (class F), `cr_verify.py`, `digests.txt`, and `spec_facts.py` (D17); *M0 part 2b
     (2026-12-07): `cr_verify.py`, `libm_model.py`, and `spec_facts.py` with its record `spec_facts.txt`, landed
     (`port-parity.md` §5–§7)*;
   - bhava's own:
     - `gen_ucd.py`: tables from the UCD text files of Rust 1.100's Unicode version;
     - `text_ref.py`: Rust's `to_lowercase`, `is_alphanumeric`, `split_whitespace` and `{:.N}` semantics, as a model;
     - `rfc3339_ref.py`: chrono 0.4.45's writer and relaxed reader, as a model.

     *Landed at M0 part 2c (2026-12-07): the Unicode 18.0.0 extracts (`scripts/oracle/ucd/`), `gen_ucd.py` at M0
     scope (it writes `src/ucd.cyr` from M1b, when the encoding is chosen), `text_ref.py` (also every other text method
     and format placeholder of the spec, the `{}` of floats and the UTF-8 decoder; `--agree`, P5's Python half) and
     `rfc3339_ref.py` (also the fields and `TimeDelta`), with five new spec facts for the text, format, chrono and
     DateTime sites (`port-parity.md` §10–§12; ADR 014 corrected).*
6. **Generated code:** constants, the `<module>_data.cyr` tables (descriptions, presets, archetypes, sentiment
   keywords, zodiac), `vendor_crmath.py --check` and `gen_f64.py` (*landed at M0 part 2b, 2026-12-07:
   `port-parity.md` §8*). `crf32.cyr` is not generated: it is transcribed by hand from sharira 2.1.1's (ADR 010;
   *corrected 2026-12-07*).
7. **The parity harness:** `tests/parity.tcyr`, `parity_core.cyr`, `ulp.cyr`.
8. **`scripts/gates.sh`** on the three targets, one at a time. Wine truncates output and still exits 0, so the gate
   reads the summary lines. CI runs the same script with warnings counted (jantu T1, jivanu T7, mastishk T3).
   *Landed at M0 part 3a (2026-12-07; `port-parity.md` §13): sharira's gate adapted and hardened by two rounds of
   fault injection. The lock is checked first, before a build can re-vendor `lib/`; every step keeps its log; the
   suite, bench and fuzz counts follow cyrius's discovery; each target's test log must equal ELF's; lint and doc are
   read by exit status. CI runs all of it (qemu-user and wine installed, the sibling checkouts its cross-checks read
   fetched at their tags), so CI is the gate, not a subset (§11); after 3.2.2 in parts, each in a job of its own, one
   for each platform. `--ci` is a fallback for a host without qemu or wine.*
9. **Probes** (each written up in `port-parity.md`):

   | Probe | Covers |
   |---|---|
   | P0 | language facts |
   | P1 | math (step 4) |
   | P2 | the primitives: bhava's exhaustive midpoint scans (run 2026-12-07 in scratch: `exp` none, `ln` sharira's 8, `powf` 5 at 0.16 (environment.rs:228) and 5 at 1/3 (intuition.rs:457), all positive binary32 bases), already class C rows through `scripts/oracle/midpoints32.tsv`; the scan program is `scripts/probes/p2_midpoints.cyr` (M0 part 3b, 2026-12-08; port-parity.md §14.2), gated on its windows (every window argument's binary64 result held to MPFR through a hash) and on its head runs, on all three targets; `cr_verify.py`'s dense MPFR sweep covers the other argument pairs (ADR 010, Decision 5). `sin` and `cos` run only in binary64, where nothing is narrowed (*corrected 2026-12-07: the first text listed midpoints for all five*) |
   | P3 | memory soak: owned arrays, arenas, the store |
   | P4 | JSON: shortest f32, RFC 3339 round trips, and 2.x documents shaped like secureyeoman's saved state in both its forms: bhava 2.x's serde_json text (`initializeCompositeState`), and text that `signalTick` / `processSentimentAndTick` rewrote through `serde_json::Value` and JavaScript's `JSON.stringify` (f32 widened to f64 text, JS number layout such as `1` and `0` for −0, `Value`-map member order; `mood-engine.ts:403–426`, `:461`, the bridge before secureyeoman commit 2529a258), which reads back to the same f32 values but not the same bytes (*added 2026-12-07*) *Measured at M0 part 3b, bite 3 (2026-12-09; `port-parity.md` §14.11): `scripts/probes/p4_json.cyr` (220 lines, identical on the three targets) measures at the pin, beside the accurate answers (MPFR; `scripts/oracle/json_ref.py`'s serde_json 1.0.154 and JavaScript text; `rfc3339_ref.py`), bayan 1.11.1's parse of numbers, of documents and of secureyeoman's five types (EmotionalState, StressState, EnergyState, FlowState, CircadianRhythm) in both forms, `f64_parse_n`, bayan's printer and chrono.cyr's RFC 3339. gates.sh also runs `json_ref.py --xcheck` over selah 1.0.2's 12,030 recorded rows, no difference gating (ADR 008). No migration in secureyeoman's history creates `simulation.composite_states` (read only, 2026-12-09), so rows in either form probably never existed; the maintainer keeps both forms (ADR 011, Context). The writer rows, the exhaustive binary32 round trip through bhava's own `fmtf.cyr` and `json.cyr` and RFC 3339 through `time.cyr` are M1b's, and each type's codec over P4's documents comes with its module at M3, M5 and M6 (§7).* |
   | P5 | Unicode: the generated lowercase and properties over all scalar values, against `text_ref.py` *M0 half measured at M0 part 3b, bite 3 (2026-12-09; `port-parity.md` §14.12): `scripts/probes/p5_stdlib.cyr` holds the stdlib's `lib/unicode` (Unicode 17.0.0) to `text_ref.py` and to its recorded departures from it (D10's two among them): in every gate on 50 lines (the lowercase, fold and decoder cases, the departing code points and N ranges, and the code points beside each N range's ends), and at every code point under `-D P5_ALL`, run by hand at each milestone's end and each pin move; the generated tables' sweep is M1b's (§7).* |
   | P6 | f32 drift in long mood and damping sessions, and the rhythm clocks' one narrowing per call, against binary64 (the reference model at M0); §6.1's other class T sessions are candidates, chosen when P6 runs (ADR 012) (*corrected 2026-12-07*) *Measured at M0 part 3b, bite 3 (2026-12-09; `port-parity.md` §14.13): `scripts/p6_drift.py`, a script gates.sh runs (`--self-test`; `--check` on 93 of 163 cases; `--check --all` by hand), reports the f32 tier against binary64 and each tier against exact arithmetic on its own inputs (§3); candidates chosen: energy, stress, flow, relationship, growth, preference, belief's conviction, `apply_rhythms` fed back and secureyeoman's `signal_tick`, not the monitor's token streams, belief's world model or contagion rounds; the library half from M3 (§7).* *Library half done at 3.1.1 (2026-12-13; `port-parity.md` §14.13):
`scripts/probes/p6_drift.cyr`, a `run.sh` probe, runs all 163 cases on both tiers on the three targets and matches the
model's B32 and B64 contexts bit for bit.* |
   | P7 | cost: the eight correctly rounded primitives per call (`_bhv_cr_expf` / `_logf` / `_powf`, `_bhv64_cr_exp` / `_log` / `_pow` / `_sin` / `_cos`), bhava's successor to sharira's P9 table (ADR 010, Decision 5; *added 2026-12-07*), with their accurate paths, the 6.7.18 builtins, bhava's call sites and the substrates of the library paths (`clock_epoch_ns()`, bayan's parse, the stdlib's Unicode lookups, a builder append, `strlen`): `scripts/probes/p7_cost.cyr`, its rows' results held to their references on three targets in the gate (MPFR for the primitives and the call sites; the bits of six comparators, the 6.7.18 builtins and ganita's pow, are pinned only within one ulp, and the clock's not at all), its times recorded by hand by `scripts/p7_cost.py` on this host's x86_64 ELF and a Raspberry Pi 4's aarch64 (`port-parity.md` §14.14). `stimulate_at`, `apply_decay`, sentiment `analyze` and `compose_system_prompt` are measured by their bench twins at M3 and M4, each read against its P7 floor (*clarified 2026-12-09, M0 part 3b, bite 3*) |
   | P8 | the three targets |
   | P9 | bundle sizes and the static-data advisory for the core alone, the core plus each bridge-only bundle, `[lib.store]`, and `full`; bridge-only bundles composing (D5) (*corrected 2026-12-07: six of the seven bridges link a sibling that vendors kimiya's tables, §1.2 row 14*) *Measured at M0 part 3b, bite 2 (2026-12-08; `port-parity.md` §14.7): `scripts/p9_bundles.py`, with a no-build `--self-test` that holds its readers, checks, `envs` and `main` to 198 cases and 108 mutants (205 and 113 since the re-pin). At bite 2's tags the core plus physiology and the core plus neuroscience printed the advisory on all three targets, held as recorded L10 exceptions; at the sibling re-pin (2026-12-09) no set prints it, `SHAPE` records `---` for all 39 sets and `L10_CROSSINGS` is empty, so `--check` fails any core, one-bridge or store set that prints it (L10). `--all --check` (all 39 sets, the 28 pairs included) is run by hand whenever a dependency's tag, `cyrius.lock` or the pin moves, and at the end of each milestone.* |
   | P10 | `dyn BhvStore` through a patra round trip |
   | P11 | `gen_f64.py` on `curves.cyr`, a probe transcription at M0 part 3 (curves.cyr lands at M1a). curves.rs has no `f32`, so P11 proves the renaming and the island path; M1a's first f32 module exercises the f32 rules first (ADR 012, Decision 3; *clarified 2026-12-07*) |
   | P12 | the eight optional bundles (the seven bridges' siblings and patra) locked against `cyrius.lock`; no shared names; every sibling function, field and enum member 2.1.0's bridges name links and runs on the three targets, tanmatra 2.1.0's `TmTimeContext` and `TmSimulationClock` included (L8) |

   *Bite 1 landed at M0 part 3b (2026-12-08; `port-parity.md` §14): P0 (`p0_lang.cyr`, 64 facts and 88 lines;
   `p0_forms.cyr`, 77 facts and 188 lines), P2 (the midpoint scan, its windows held to MPFR through hashes), P8 (100
   lines on ELF and aarch64, 92 on PE) and P11, each run on the three targets by `scripts/probes/run.sh`, which holds
   compile facts (refuse, warn, clean, and run on every target), writes twins, and runs every probe in a fixed
   environment. Seven rounds of adversarial verification; what they measured corrected CLAUDE.md's language rules
   (integers into float slots, `f32_from` of an integer, operator levels, duplicates, `#inline`, `Result` payloads).*

   *Bite 2 landed at M0 part 3b (2026-12-08/09; `port-parity.md` §14.6–§14.10), each piece shaped by six to eight rounds
   of fixing and independent verification. **P12** (§14.6): `scripts/probes/p12_bundles.cyr` (110 lines, identical on
   the three targets; 127 since the sibling re-pin) links and runs every sibling item 2.1.0's bridges name, tanmatra's
   TimeContext aside until the re-pin brought tanmatra 2.1.0; `scripts/p12_names.py`, run by gates.sh (`--self-test`,
   `--check .`), holds the eight optional bundles to `cyrius.lock` and their names apart from bhava's, each other's and
   the stdlib leaves'; `scripts/p12_matrix.py`, run by hand, compiles the name check's measured texts again. At the old
   tags P12's build printed `[lib.full]`'s static-data advisory, which run.sh's `[lib.full]` rule let pass once per
   build; since the sibling re-pin it prints no warning at all on the three targets, though run.sh's rule would still
   let one advisory pass (a crossing that a bundle or the math layer brings back fails P9's `full` set, §14.7). A move
   of the toolchain pin stops P12's gate step by design (`--check` exits 2, the self-test 1) until `p12_names.py`'s
   `TOOLCHAIN` is moved; §14.6's re-arm moves it only after the rules are re-read at the new tag and `p12_matrix.py`
   passes under the new release, an order only review enforces. **P9** (§14.7): `scripts/p9_bundles.py`, run by gates.sh
   (`--self-test`, `--check`) rather than run.sh, builds and runs the core, each feature alone, the seven bridges and
   `full` on the three targets; at bite 2's tags the core plus physiology and the core plus neuroscience printed the
   static-data advisory (L10), and since the sibling re-pin no set does. **P10** (§14.8): `scripts/probes/p10_store.cyr`
   (122 lines, identical on the three targets; 13 compile facts) calls a store trait of ADR 013's shape through a `dyn`,
   on a memory store and on patra 1.16.6, and repeats D8's planning probe. **P3** (§14.9): `scripts/probes/p3_soak.cyr`
   soaks the substrate of `owned.cyr` (freelist record arrays grown by doubling and a name arena, plain and under the
   freelist's poison mode) and patra 1.16.6 open/transaction/read/close cycles under poison mode, from `patra_init`
   through the sweep after its `patra_close` control, the setup and the page slab included. It prints 52 lines,
   identical on the three targets, and reaches steady state after one cycle. It checks the store's warm-up (live list
   and page slab growth), the `patra_close` control's redzones, and writes after free in patra's class blocks that are
   still on their class list after each patra call (poison mode alone does not see one), and has eight built-in controls
   (a dropped `fl_free`, a kept arena, a kept large block, a redzone overrun, a word written into a freed block, a byte
   past a slab page buffer's end, a skipped `patra_close`, a kept descriptor). `P3_LONG` is run by hand (16,000 cycles;
   1,600 for the store). It pins patra 1.16.6's bump-heap growth at each open (L18). **`gen_f64.py`** (§14.10): its open
   findings are closed. `--check` refuses the silent forms bite 1 measured (a closure, an integer into a float slot, an
   untyped parameter, a float stored through an untyped or integer pointer, among others) in tier code and, but for
   their bit idioms, in the hand-written shared files; `p0_forms.cyr` grows to 80 compile facts and 252 lines (§14.1).
   The sibling re-pin came next (below).*

   *The sibling re-pin is done and measured (M0 part 3b, 2026-12-09), in the working tree after bite 2's commit
   (9bfabfc), and committed as its own change, 5f6eddb (`port-parity.md` §2, §5, §14.6, §14.7,
   §15). The ten sibling releases it waited on (2026-12-08/09) are pinned where bhava pins them: `cyrius.cyml` and
   `cyrius.lock` name jantu 2.0.2, bodh 2.0.2, sangha 2.0.2, sharira 2.1.2, jivanu 2.0.3, mastishk 2.0.2 and tanmatra
   2.1.0 (patra stays 1.16.6, the stdlib's), with `lib/` re-vendored with every feature (step 3);
   `scripts/vendor_crmath.py` copies kimiya 2.0.2, whose six tables are `const` string literals, and `--check` holds
   each table's line byte for byte but its name; pramana 2.0.2 and ushma 2.0.1 reach bhava only through the siblings
   that copy their code. CI fetches kimiya at the same tag (`.github/workflows/ci.yml`), and a `gates.sh` step fails
   when the two differ. The core's static data falls from 51,224 to 4,408 B on
   x86_64 ELF. ADR 010 Decision 5's signaling-NaN tests are gone from the five f64 names, which are `#inline`
   forwarders, since kimiya 2.0.2 quiets a signaling NaN itself; `_bhv_cr_powf` keeps its binary32 test, because
   `f32_to` quiets a binary32 signaling NaN before kimiya sees it. Two differential probes (28 and 40 binary64 arguments
   with every pow pair, 24 and 32 binary32 ones with every powf pair) found every result of the five f64 names and the
   three binary32 functions with the 9bfabfc tree's bits on the three targets. `cr_verify.py` gates the quiet bit of
   every NaN result in every region, the vendored `_bhv_km_` paths included. P9's records are re-recorded: no set prints
   the static-data advisory (L10). P12 calls tanmatra 2.1.0's `TmTimeContext` and `TmSimulationClock` (127 lines; L8).
   The parity rows are unchanged: 23,849 ok on ELF, `--bounds`, PE and aarch64. Next: bite 3 (P4–P7), then part 3c (step
   10's upstream drafts, for cyrius and the stdlib), then M1a. The toolchain move past 6.7.18 is scheduled; it stops
   P12's gate step by design until `p12_names.py`'s `TOOLCHAIN` is re-armed (§14.6).*

   *Bite 3 landed at M0 part 3b (2026-12-09; `port-parity.md` §14.11–§14.14), each piece built, independently verified,
   fixed and closed. **P4** (§14.11): `scripts/probes/p4_json.cyr` (220 lines, identical on the three targets) measures
   bayan 1.11.1's read side, `f64_parse_n`, bayan's printer and chrono.cyr's RFC 3339 at the pin beside the accurate
   answers, and `scripts/oracle/json_ref.py` models serde_json 1.0.154's and JavaScript's text; gates.sh runs its
   `--xcheck` over selah 1.0.2's 12,030 recorded rows, no difference gating. P4-01.23–.24 pin that serde_json's own text
   of ±7.038531e-26, read through its nearest binary64 and narrowed once, misses the nearest binary32 (a scratch sweep
   of every positive binary32 found no other), so ADR 011's midpoint step is needed for serde_json's own output, not
   only for long texts. bayan refuses form 2's integers past i64, and chrono.cyr writes and reads back wrong all 5,000
   instants swept before 1970 (L2). **P5** (§14.12): `scripts/probes/p5_stdlib.cyr` holds the stdlib's `lib/unicode`
   (Unicode 17.0.0) to `text_ref.py` and its recorded departures, in 50 lines in every gate and at every code point
   under `-D P5_ALL` by hand (390 lines): 21 lowercase and 323 N departures, all but U+0130 at code points the stdlib
   calls Cn, the decoder's acceptances, and `str_lower_unicode`'s overrun of its buffer on ill-formed input
   (P5-03.10, .11; L3). **P6** (§14.13): `scripts/p6_drift.py`, with its record `scripts/p6_drift.expected` (163 cases),
   is a script gates.sh runs, like P9 and P12's name check (its library half, `scripts/probes/p6_drift.cyr`, joined
`run.sh` at 3.1.1 instead of M3): `--self-test`
   (31,080 checks, 37 mutants) and `--check` (the 93 quick cases), with `--check --all` (406 s) by hand; ADR 012's "What
   f32 costs" holds its tables (§3). **P7** (§14.14): `scripts/probes/p7_cost.cyr` (52 rows, 54 lines identical on the
   three targets) holds 45 rows' results to their references in the gate, and `scripts/p7_cost.py --record`, by hand,
   times all 52 on this host's x86_64 ELF and a Raspberry Pi 4's aarch64 (PE and qemu carry bits only); gates.sh runs
   the driver's `--self-test` (56 cases, 40 mutants). The record ran twice (2026-12-09, 7 min 20 s each); both verdicts
   are `re-run`, on the builder rows' spread alone (P7-06.05, .06), and the 5% bar for them is the maintainer's
   decision. P4, P5 and P7 joined `scripts/probes/run.sh`, and the gate grows by about 20 s (the pieces' timings summed,
   not one timed gate run); `P5_ALL` and P6's `--check --all` stay by hand. The maintainer decided (2026-12-09) that
   ADR 011 keeps form 2 (its Context records the finding) and that 3.0 keeps 2.1.0's lost and stalled f32 decay,
   documented, with "decay at sub-ulp factors" on the 3.2.x backlog (§12). Next: part 3c (step 10's upstream drafts, for
   cyrius and the stdlib only, with `scripts/upstream_ledger.py` and bite 3's candidates: chrono's RFC 3339 before 1970,
   `f64_parse_n`'s long exponent, bayan's form-2 integers, the stdlib's Unicode departures and the substrate costs),
   then M1a. The toolchain pin move is scheduled.*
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
| **C, transcendental** | 0 ulp against MPFR at the precision the operation runs in: binary64 in an f64 island, in either tier (D1; ADR 010; *corrected 2026-12-07, the first text said "the tier's precision"*) | the decay factor (`2^(−t/h)`); `LogisticCurve` (`exp`); ACT-R base-level activation and retrieval (`ln`, `exp`; *corrected 2026-12-07, actr.rs has no `pow`*); entropy and emodiversity (`ln`); circadian and rhythm curves (`sin`, `cos`); intuition's and environment's `powf`; every row downstream of one |
| **D, iterative** | relative ≤ 1e-12 | none planned |
| **T, trajectory** | the full state at chosen frames, bit for bit | `stimulate_at` / `apply_decay` sessions; `DampedResponse` with `dt` from 1/240 to 10 s; energy, flow and circadian ticks; stress accumulation; trait growth pressure; the monitor's streamed tokens; belief and world-model updates; contagion rounds; preference learning |
| **F, functional (measured)** | none gated: the maximum error per row family, plus every discrete flip | (1) the f32 tier against 2.1.0's bits as `libm_model.py` models glibc (*2026-12-09: 2.1.0 built jantu 1.2.0, bodh 1.1.0, sangha 1.1.0 and tanmatra 1.2.1 with `default-features = false`, so the transcendentals inside the siblings' functions that `instinct`, `psychology` and `sociology` call came from the libm crate 0.2.16, which `libm_model.py` does not model (read, not run; ADR 010, Context)*); (2) the f64 tier against the f32 tier over the corpus, measured at M12 (P6, M0's drift probe of long sessions, is a separate report, `port-parity.md` §14.13; *corrected 2026-12-07*; *2026-12-09: P6's model has the f64 tier flipping at decimal ties where the f32 tier and the decimal texts agree, and class F (2) lists each such flip at M12, §11*); (3) the `neuroscience` boundary against mastishk 1.x's f32 state |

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
  - every float literal whose `f32_from` double-rounds (its binary64 is an f32 midpoint;
    I/2026-11-12-no-f32-decimal-parse), counted with the generated constants at §5 step 6, and every `crf32` midpoint
    in a function's range (*corrected 2026-12-07: the first text pointed at literals D1 flags, and D1 flags none*).

### 6.2 Functional parity with Rust

This proves "Rust is the functionality" without running Rust.

- **Surface parity.** `scripts/surface_parity.py` reads `rust-old/src` as text. Every `pub fn`, method, const, type,
  enum member **and derive** must have an f32-tier counterpart or an ADR 009 row. It is gated, and at 3.1.0 it also
  checks each f64 twin.
- **The Rust test ledger.** `scripts/rust_test_ledger.py` accounts for every unit, integration and doc test. Each is
  ported into a `.tcyr` suite or folded into named golden rows. It is gated at **1,487 of 1,487** at M11. Pending rows
  fail the gate, not just report (jivanu T1).
- **Items not carried: a proposed amendment, awaiting the maintainer's confirmation** (2026-12-07; ADR 009, "Items not
  carried"). Some tests and benches have as their subject an item the accepted decisions do not carry, so they cannot
  be ported or twinned. The proposal: such a test or bench is accounted for in the test ledger and the bench record by
  the ADR 009 row that drops the item, and counted as attributed, never as ported. As read at M0 it covers 7 tests
  and 2 benches, and an 8th test if ADR 013's busy-timeout proposal is accepted too:
  - the deprecated `apply_environment` / `apply_brain_state` (row 29): four unit tests (environment.rs:882, :933;
    neuroscience.rs:586, :632), two doc examples (environment.rs:641, neuroscience.rs:379), and two benches
    (`benches/benchmarks.rs:1690`, `:1801`);
  - `test_error_is_send_sync` (error.rs:125; row 30);
  - `test_busy_timeout_set` (storage.rs:632; row 22), only if the maintainer also accepts ADR 013's busy-timeout
    proposal, which goes beyond D8's text.

  With both confirmed, the gates would read 1,479 ported or folded + 8 attributed = 1,487; with this rule alone,
  1,480 + 7, and `test_busy_timeout_set` is accounted for under the maintainer's decision on the timeout (ADR 009
  row 22). The benches would read 168 twins + 2 attributed = 170 (§0.1, D3, §4.1, §7 M11). **Not accepted:** until
  the maintainer confirms it, the gates stand as worded above and cannot pass at 1,487 of 1,487 or 170 of 170.
- **Invariants, in both models and both tiers:**
  - every mood component stays finite and within [−1, 1] after any input (ADR 007);
  - memory banks, histories and stores never exceed their capacity; `add_active_cause` keeps active causes at 64 or
    fewer (2.1.0 reads a document's `active_causes` at any length, and so does the port, ADR 011 Decision 4;
    `RegulatedMood.strategies` (256) and `Belief.source_memories` (16) are likewise capped only on insertion;
    *corrected 2026-12-07*);
  - decay moves each component monotonically toward its baseline, and never past it (not strictly: in the f32 tier a
    call whose narrowed factor is 0 leaves the component where it is, and a stalled state stops short of its
    baseline, as P6 measured and 3.0 keeps, §3; *clarified 2026-12-09*);
  - `DampedResponse` stays finite for any `dt`;
  - relationship affinity and trust stay within their ranges;
  - every type's JSON round-trips to identical bytes, for every value its reader keeps (ADR 011 Decision 4: a pub
    field set out of range, or a non-finite float, writes text its reader changes or refuses; *clarified
    2026-12-07*).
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
  - secureyeoman-shaped 2.x documents read by 3.0, in both of its forms: bhava 2.x's serde_json text, and text its
    TypeScript bridge rewrote through `serde_json::Value` and `JSON.stringify`, which reads back to the same values
    but not the same bytes (P4, then each module's JSON part; *clarified 2026-12-07*; *2026-12-09: P4 measured
    bayan's reading of both forms at the pin, `port-parity.md` §14.11; no migration in secureyeoman's history
    creates `simulation.composite_states`, so rows in either form probably never existed, and the maintainer keeps
    both forms, ADR 011, Context*);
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
- `distlib --all` and `--check`; `deps --locked`; the vendor checks;
- `gen_f64.py --self-test`, `--check` and `--build` from M0 part 3. `--check` checks the conventions, the bundle
  listing, the shared files' pairs and the freshness of any twin that exists, and, as accepted (§4.1), requires no
  twin until M12; under ADR 012 Decision 3's proposal, awaiting the maintainer's confirmation, it also requires each
  twin generated with its module (*clarified 2026-12-07; corrected 2026-12-07 at M0 part 2b's review: the first
  text ran `--check` from M1a and said it checks the conventions only*). `--build` compiles fresh twins of every
  `[lib]` tier module, with the shared files, in `build/gen-f64/`: the f32 tier, the f64 tier and `[lib.dual]`,
  warning-free, whether or not twins are committed, so the gates compile the twins before M12 whichever way ADR 012
  Decision 3 is decided, as sharira's did from its M1 (*corrected 2026-12-07 at M0 part 2b: the first text left this
  open*);
- while `rust-old/` exists, `spec_facts.py --check` (D17), after `gen.py --write`; and `cr_verify.py --quick` on the
  three targets (*added 2026-12-07 at M0 part 2b*). `spec_facts.py --check` is what runs `libm_model.py --report`
  and `--lowerings` today; whether those two run in the default mode once `rust-old/` is gone (their refusals would
  gate; glibc's values are measured, never gated) is open, the maintainer's call with `scripts/gates.sh` at M0
  part 3 (*added 2026-12-07 at M0 part 2b's review*). *M0 part 3a proposes (d), header: the gate runs
  `spec_facts.py --tools`, the same TOOLS from the record; implemented, awaiting the maintainer's confirmation*;
- surface parity and the test ledger;
- the milestone's range-edge sweep;
- the CHANGELOG and `state.md`.

| Milestone | Key work | Golden grid (minimum) |
|---|---|---|
| **M1a Foundation** | the vendored primitives and `crf32`; `clamp_or` and the NaN-semantic helpers; `BHV_ERR_*` and `BhvError` Display; `_bhv_span` and `BHAVA_LOG`; `types.rs` (`Normalized01`, `Balanced11`, `evict_min`); `curves.rs` | each primitive over bhava's ranges, plus P2's midpoints; the helpers over NaN, ±inf and ±0; every error's text |
| **M1b Text, time, JSON, collections** | `ucd.cyr`, `text.cyr` (decoder, full lowercase, properties, `{:.N}`); `time.cyr` (`BhvTime`, rfc3339, `TimeDelta` truncation); `json.cyr` on bayan; `owned.cyr` (record arrays, arenas, merge sort) | P5's all-scalar-values sweep of the generated tables and `text.cyr` (its M1b half; the stdlib's, `p5_stdlib`, is M0's); P4's exhaustive binary32 round trip through `fmtf.cyr` and `json.cyr` (0 misreads expected, `port-parity.md` §14.11); P7's text rows on `ucd.cyr` and `text.cyr` (§14.14); RFC 3339 over 10⁵ instants, before 1970 included; 9k+ floats' JSON text at each precision; sort stability with NaN keys |
| **M2 Traits** | `TraitKind` / `TraitLevel` / `TraitGroup`; `PersonalityProfile` (fixed array, ADR 001), cosine compatibility, blend, `mutate_toward`, Markdown both ways, OCEAN, the descriptions table, JSON. **This unblocks agnosai.** | every kind × level; compatibility over random profiles with zero vectors; Markdown round trips; agnosai's call shapes |
| **M3 Mood** | `MoodVector`, `EmotionalState` with `_at` clocks, baselines, memory bank, history, damping, contagion, Plutchik, triggers, the mood prompt | `stimulate_at` / `apply_decay` sessions (T); damping across `dt`; P6's library half for mood and damping, its model cross-checked with gen.py's class T models (`port-parity.md` §14.13); EmotionalState's codec over P4's documents; the `apply_decay`, `stimulate_at` and `stimulate` twins read against P7's floors (§9); capacity edges; every 2.1.0 audit test |
| **M4 Identity and language** | archetype templates and validation; spirit; presets; sentiment (tokenizer, negation, intensifiers); the streaming monitor; `ai` prompt composition | every preset's prompt bytes; sentiment over a multilingual corpus that includes Final_Sigma and U+0130; monitor streams token by token; the sentiment `analyze` and `compose_system_prompt` twins read against P7's text floors (P7-06.03–.07, §9) |
| **M5 Affect dynamics** | relationship, appraisal (OCC), stress, regulation, growth, rhythm, microexpressions, affective metrics, proximity, reasoning, EQ, display rules | OCC scenarios; stress and growth sessions (T); rhythm clocks; P6's rhythm, stress, growth and relationship rows on the library; StressState's codec over P4's documents; display-rule contexts |
| **M6 Energy and cognition** | energy, circadian, flow, salience, ACT-R, preference, active hours, environment (`environment_adjusted`) | circadian over 48 h at 1-minute steps; ACT-R activations (C); preference learning (T); P6's energy, circadian, flow and preference rows and `signal_tick`'s; the codecs of EnergyState, FlowState and CircadianRhythm over P4's documents; environment extremes |
| **M7 Beliefs and aesthetics** | belief (self-tags, world model, u64 counts), intuition (insertion-order ties, D14), aesthetic | world-model updates; insight checks; crystallization sessions (T); P6's conviction rows |
| **M8 Zodiac** | the manifestation engine: its 50 library `cfg` sites resolved into the core bundle (*corrected 2026-12-07: 94 counted its test module's*), signs, aspects and generated tables | every sign × modality × element; `manifest_full` |
| **M9 Storage** | `trait BhvStore`; `BhvPatraStore`; the `.db` migration script and importer (D8; ADR 013, whose decision 9, no busy timeout and no `open_in_memory`, was accepted 2026-12-11) | round trips for every stored type; refused ids; a migration from a 2.x `.db` fixture |
| **M10 Bridges** | `instinct` (jantu), `psychology` (bodh), `sociology` (sangha), `physiology` (sharira), `microbiology` (jivanu), `neuroscience` (mastishk), `atomic_time` (tanmatra 2.1.0's `TmTimeContext`, D11) | each bridge over its inputs' edges; class F (3); the siblings' recorded bhava shapes |
| **M11 Release 3.0.0 (f32 tier)** | the 35 integration tests; the example; the ledger at 1,487 of 1,487; the surface diff at zero; `docs/benchmarks-rust-v-cyrius.md` with 170 twins (*how the 7 tests and 2 benches of items not carried, and `test_busy_timeout_set` as an 8th test, count is a proposal awaiting the maintainer's confirmation, §6.2*); `docs/guides/migration-3.0.md` (ADR 009's register, the bits-in-an-`i64` returns, D4 names, bundles, the `.db` migration); README, usage guide and architecture overview rewritten for Cyrius; zugot recipe; `VERSION` 3.0.0 | the full f32 corpus green on three targets; the class F (1) report in ADR 012 |
| **M12 Release 3.1.0 (f64 tier)** | every module's f64 twin, tests and benches from `gen_f64.py` (as accepted; ADR 012 Decision 3 proposes generating each twin with its module from M1a, awaiting the maintainer's confirmation, §4.1); `[lib.f64]`, f64 bridge bundles, `[lib.dual]`; class F (2), citing P6's f64 tie flips; P6's f64 column from the library; `docs/guides/precision.md`; `VERSION` 3.1.0 | the full f64 corpus green on three targets; both tiers linked through `[lib.dual]` |

**Order:**
- M1a → M1b → M2 → M3.
- M4–M8 in any order after M3; §4.1's order is the default.
- M9 after M3.
- M10 after M3, once each sibling is tagged.
- Then M11, and M12 as an additive release.
- Each milestone splits into verified parts of about one module each. sentiment, belief and zodiac each split
  further (tokenizer / scoring / monitor; self-model / world model / insight; signs / aspects / manifestation).

**Estimate.** The siblings took 22–71 wall-clock hours from plan to the 2.0.0 tag, at 11–32 commits per 1,000 Rust
lines. Six of them ran in parallel on 2026-12-02, which flatters the hours. Scaled to bhava's 11,237 lines (*corrected
2026-12-07 from 11,239*) and 1,487 tests, that is about **125–200 verified parts**: roughly 6–9 working days for 3.0.0
at the siblings' cadence. Add about half a day for the 3.0.1 audit, which every sibling needed, and M12.

---

## 8. Rust → Cyrius mapping (types and idioms)

| Rust | Cyrius |
|---|---|
| `struct` by value / `&mut self` | caller-owned struct, passed by pointer; out-pointers for results |
| `f32` return | bits in an `i64`, `# f32` on the signature line, `var r: f32 = …` at the call |
| `Vec<T>`, `VecDeque<T>`, `String` field | owned record array or ring with an arena (`owned.cyr`); `_drop`, `_clone`; growth returns `BHV_ERR_OUT_OF_MEMORY` |
| `Option<T>` | presence flag, −1, or presence + out-pointer |
| `usize`, `u8`, `u32` parameters and fields | `i64`, as the siblings carry them; a value outside the Rust type (negative, or a `usize` at or past 2⁶³) follows one rule, chosen at M3 with `new(capacity)` (ADR 009's candidate row on integer parameters; *added 2026-12-07*) |
| `Result<T, BhavaError>` | value-form `Result` with `BHV_ERR_*`; bind both halves |
| enum (unit) | `BHV_<ENUM>_<MEMBER>` integers, append-only; `_ =>` arm |
| enum (data) | kind + fields record (a sum-type variant carries one word, §1.2 row 5) |
| `impl Trait for` / `dyn` | `trait BhvStore` + `dyn`; `DecayCurve` as a kind switch |
| closures / iterator chains | explicit loops, with the operation order kept |
| `sort_by` (stable) | `_bhv_sort_stable` (merge sort over indices) |
| `format!` / `write!` / `{:.N}` | `str_builder_add_a` + `_bhv_text_fixed` / shortest printer |
| `to_lowercase`, `is_alphanumeric`, `split_whitespace` | `_bhv_lower`, `_bhv_is_alnum`, `_bhv_is_ws` on generated tables |
| `DateTime<Utc>`, `Utc::now()` | `BhvTime`, `bhv_time_now()` |
| serde derives | `bhv_<type>_to_json(sb, p)` / `bhv_<type>_from_json(text, n, out)`, returning a `Result` (`Ok(0)`, `Err(BHV_ERR_DESERIALIZE)`, `Err(BHV_ERR_OUT_OF_MEMORY)`); nesting goes through internal node readers `_bhv_jr_<type>(doc, v, out)`, as sharira's do (ADR 011 Decision 1; *corrected 2026-12-07: a reader from a node cannot run the whole-document UTF-8 check, the pre-pass or the f32 midpoint step*) |
| `#[cfg(feature)]` | bundle membership or `#ifdef` |
| `#[instrument]` | `_bhv_span` under `#ifdef BHV_TRACING` |

---

## 9. Performance expectations

**Measured, not gated.** Each twin reports the minimum of three runs beside 2.1.0's recorded value.

- **Arithmetic paths** (classify, nudge, blend, compatibility, damping): near Rust. The siblings' arithmetic twins
  have landed within a few times of their Rust records.
- **Correctly rounded paths** (decay, logistic, ACT-R, circadian): slower by the primitive's cost, 45–154 ns per call
  in sharira's M0 timing (2026-12-02, cyrius 6.7.18), about 2.2–4× the 6.7.18 builtins; P7 measures bhava's own
  (*corrected 2026-12-07: the first text said 100–200 ns*): `port-parity.md` §14.14 (40.7–137.1 ns on this host's
  x86_64 ELF, §3), each call site's row beside the Rust bench of its whole function where 2.1.0 has one (12 of the 16
  rows; *added 2026-12-09*).
- **Text paths** (sentiment, monitor, prompts): depend on the ASCII fast path (D10) and on reusing builders. This is
  the cost to watch, at P7: its substrate rows (the Unicode lookups, the stdlib's until M1b moves them to `ucd.cyr`
  and `text.cyr`, §7; a builder append and `strlen` a byte; P7-06.03 to .07) are the floors the M4 twins are read
  against (*added 2026-12-09*).
- **JSON:** bayan 1.11.1 reads about 14–25 ns per byte (selah's measurement; bayan's issue 2026-11-14, archived and
  resolved upstream in 1.11.2, not in the pin); bhava's own figure, `bayan_json_v_parse_ctx` on a 355-byte form-1
  EmotionalState text, is P7-06.02: 28.17 ns a byte on this host's x86_64 ELF (`port-parity.md` §14.14; *added
  2026-12-09*). 1.11.2's string fast path narrows the gap without closing it (a 191-byte object 12.4 → 9.7 µs).
  *Corrected 2026-12-07: the first text called it an open addendum, and gave the issue title's 15–25 ns, where its
  table measures about 14 on a long string.*
- **`stimulate` vs `stimulate_at`:** Rust's 1.8 µs is mostly the clock read, so compare `stimulate_at`. P7's
  `clock_epoch_ns()` row, which the `stimulate` twin's floor adds to `stimulate_at`'s, is 1,334 ns on this host's
  x86_64 ELF (hpet) and 1,118 ns on the Raspberry Pi 4 (P7-06.01, `port-parity.md` §14.14; *added 2026-12-09*).

---

## 10. Upstream requests and the ledger (seed)

Each row gets a local stand-in marked `UPSTREAM(Ln)` and a drafted issue, or an addendum to an open one. None blocks
the port. **Before a draft is filed, the target is checked for the same ask** — its open and archived issues, its
CHANGELOG (unreleased work included) and every sibling's pending drafts. A gap already resolved upstream but not in the
pin is not filed: its row names the release that fixes it, and the stand-in stays until the pin moves.

*At the move to cyrius 6.7.24 (3.2.0, 2026-12-26) every row was checked again, and all of them are closed. A row's
stand-in cell says what bhava used until then; its last cell says what closed the row, and what bhava does now.*

| # | Upstream | Request | Existing issue | Stand-in | Upstream, re-checked 2026-12-26 |
|---|---|---|---|---|---|
| L1 | cyrius (ganita) | a correctly rounded math tier | 5 sibling addenda | vendored crmath (kimiya 2.0.2 since M0 part 3b's re-pin) + `crf32` | **resolved, in the pin:** ganita 1.5.1, which 6.7.24 vendors, has the tier (`ganita_f64_*_cr`, `ganita_f32_*_cr`; its ADR 0006, 1.3.0 and later). `src/crf32.cyr`'s eight names call it since 3.2.0, and kimiya's copy (`src/crmath.cyr`, `src/crmath_data.cyr`, `scripts/vendor_crmath.py`) is gone. Every golden row keeps its value (ADR 010) |
| L2 | cyrius (chrono) | RFC 3339 fractions and offsets; dates before 1970 | I/2026-11-14-chrono-rfc3339-has-no-fraction-or-offset, I/2026-11-09-chrono-dates-before-1970-silently-wrong | `src/time.cyr` (selah's reader and writer, M1b part 2) | **resolved, in the pin:** cyrius 6.7.22 reads and writes RFC 3339 with fractions and offsets (`rfc3339_parse`, `rfc3339_fmt`), and 6.7.21 dates before 1970 are right. `src/time.cyr` stays, for reasons that are not gaps in the stdlib: chrono's reader takes more forms and has a narrower range (over the 1,823 golden `DateTime::read` rows, 295 texts chrono reads and the stdlib refuses, and 9 the other way), and the stdlib's writer grows its builder on the global heap (ADR 014) |
| L3 | cyrius (unicode) | full lowercase (SpecialCasing, Final_Sigma); Alphabetic, Cased, Case_Ignorable, White_Space and general category N (Rust's `is_numeric`); a public UTF-8 decoder (*clarified 2026-12-07: Final_Sigma needs Cased and Case_Ignorable*) | new | `src/ucd.cyr` (gen.py's, from `gen_ucd.py`'s tables), `src/text.cyr`'s decoder, properties and lowercase (M1b part 1) | **resolved, in the pin:** cyrius 6.7.23's `lib/unicode` has the full lowercase, the properties and a strict UTF-8 decoder, on Unicode 18.0.0's tables, Rust 1.100's version. `src/text.cyr` reads them since 3.2.0 and `src/ucd.cyr` is gone; `gen_ucd.py`'s tables stay as the reference that the parity rows check it against |
| L4 | cyrius (fmt) | Rust's `{:.N}` | I/2026-12-03-fmt-float-buf-is-not-rusts-fixed-precision | sharira's fixed printer, as `_bhv_text_fixed` / `_bhv64_text_fixed` in `src/text.cyr` (M1b part 2) | **resolved, in the pin:** cyrius 6.7.23's `lib/float_text.cyr` prints Rust's `{:.N}` (`fmt_float_fixed`); `_bhv_text_fixed` and `_bhv64_text_fixed` call it since 3.2.0 |
| L5 | cyrius | a stable sort | I/2026-11-11-no-stable-sort | `_bhv_sort_stable` in `src/owned.cyr` (M1b part 4) | **resolved, in the pin:** cyrius 6.7.21's `lib/sort.cyr` has a stable sort whose order stays defined for any comparator (`sort_stable_words`); `_bhv_sort_stable` and `_bhv_sort_stable_words` call it since 3.2.0, on the scratch pool's room |
| L6 | sakshi | a level check in `span_enter` | mastishk addendum | `_bhv_span_enter` / `_bhv_span_exit` in `src/logging.cyr` (M1a part 2) | **resolved, in the pin:** sakshi 2.7.1, which 6.7.24 vendors, has `sakshi_span_enter_at` and `sakshi_span_exit_at` (2.6.0 and later). `_bhv_span_enter` and `_bhv_span_exit` call them since 3.2.0, and still test the level first: the pair hands the answer from the enter to the exit, where sakshi would count a closed span in a global that two threads could race on |
| L7 | bayan | duplicate-key policy (serde's last-wins for maps); invalid UTF-8 refused in strings (*added 2026-12-07; the row already covered it*) | bayan 2026-11-09 and 2026-11-11 (both archived) | refusal plus an ADR 009 row (19); the reader's whole-document UTF-8 check (row 15) | **resolved, in the pin:** bayan 1.11.7, which 6.7.24 vendors, keeps repeated keys on request (`JSON_OPT_KEEP_DUPLICATES`) and refuses invalid UTF-8 in strings. bhava's readers judge a repeated key themselves since 3.2.0, as serde does: a repeated field refuses, a repeated key of a member the type does not have is skipped, and a repeated kind in a trait map keeps its last value (ADR 009 row 19) |
| L8 | tanmatra | `SimulationClock` + `TimeContext` (2.1) | its roadmap row | none: `BhvTimeContext` (D11) is not needed | **resolved, in the pin:** tanmatra 2.1.0 (2026-12-08) adds `TmSimulationClock` and `TmTimeContext` (its CHANGELOG's 2.1.0 entry and its ADR 0008), and the sibling re-pin (2026-12-09) pins it; the bridge lands at M10 on them. P12 calls every item of both types atomic_time.rs names on the three targets, and its 16 values match an exact Python computation (`port-parity.md` §14.6). The gate holds the printed lines, so that each item stays a call, not a field read or a kind test, is held by review. Not filed (*re-checked 2026-12-09*) |
| L9 | patra | refuse an over-length `STR` query literal instead of hashing and probing its 255-byte prefix (a `WHERE` lookup compares it whole and matches nothing, but `patra_insert_row_or_ignore`'s probe can match a different stored id; writes are already refused since 1.13.6); a `WHERE` on TEXT that can match (today it is accepted and never matches, patra's documented contract since 1.10.2) (*corrected 2026-12-07*) | new | refuse ids over 255 bytes | **resolved, in the pin:** patra 1.17.3, which 6.7.24 vendors, refuses an over-length `STR` literal (1.17.0 and later). bhava's own check stays: it gives a bad id one code in every store, before a statement is made (ADR 013). A `WHERE` on TEXT that can match is a feature patra's contract leaves out; the maintainer chose not to ask for it (`docs/development/issues/README.md`) |
| L10 | cyrius | the static-data advisory across bundles; crmath tables duplicated per bundle | sharira 2026-12-03 | accepted in `full` builds. Up to the sibling re-pin every bridge but `atomic_time` linked a sibling that vendored kimiya 2.0.1's tables as writable arrays, so the core plus one bridge carried them twice and `[lib.full]` up to seven times: P9 measures each combination, and a crossing outside `full` goes to the maintainer (§1.2 row 14; *noted 2026-12-07*) *Measured at M0 part 3b, bite 2 (P9, `port-parity.md` §14.7): two crossed alone, the core plus `physiology` (137,480 B on x86_64 ELF, 6,408 over) and the core plus `neuroscience` (132,952 B, 1,880 over), on all three targets; so did 19 of the 28 pairs, the seven bridges and `full`, where the seven copies (declared bytes, bhava's 46,792 included) were 300,424 of `full`'s 409,464 B on ELF.* *At the re-pin (2026-12-09) neither crosses: no set of the 39 prints the advisory on any target, `full` included (P9 `--all --check`; static data on x86_64 ELF: physiology 22,904 B, neuroscience 24,760, `full` 55,152). `L10_CROSSINGS` is empty, so P9's `--check` fails any core, one-bridge or store set that prints it.* | sharira's draft is still waiting to be filed (`sharira/docs/development/issues/README.md`; *re-checked 2026-12-09 at sharira 2.1.2*); bhava's numbers would go with it, not as a second issue. The two cyrius DCE issues P9 cites, 2026-12-07-dce-keeps-globals-only-dead-fns-use and 2026-10-29-anuenue-dce-keeps-literals-of-dead-code, are open; part 3c adds bhava's measured cost to them. **Resolved by the siblings' releases and bhava's re-pin** (*2026-12-09*): kimiya 2.0.2 (2026-12-08) writes its tables as `const` string literals, which the advisory does not count and a program stores once, and the six carriers re-vendor them (jantu 2.0.2, bodh 2.0.2, sangha 2.0.2 through pramana 2.0.2, sharira 2.1.2, jivanu 2.0.3, mastishk 2.0.2). Their CHANGELOGs measure the drop on x86_64 ELF: mastishk's own static data 67,528 → 6,152 B; a program of sharira alone 90,120 → 22,376 B, of jivanu alone 45,960 → 12,424 B, of sangha alone 67,800 → 9,656 B. bhava measured them at the re-pin (P9, `port-parity.md` §14.7): the core's static data 51,224 → 4,408 B on x86_64 ELF, core plus physiology 137,480 → 22,904, core plus neuroscience 132,952 → 24,760, `full` 409,464 → 55,152. bhava's six tables add no byte to the string pool when the siblings carry them: the seven bridges' pool is 480,795 B on ELF both in the real tree and on P9's empty program, which has no bhava code (measured at the re-pin, not gated). The re-pin bumped the tags, re-vendored with every feature, moved `vendor_crmath.py`'s `KIMIYA_TAG` to 2.0.2 (bhava's own copy), dropped ADR 010 Decision 5's signaling-NaN tests from the five f64 names (`_bhv_cr_powf` keeps its binary32 test), re-recorded P9's `SHAPE` (no set prints the advisory), emptied `L10_CROSSINGS`, and ran P12 and P9's `--all --check` (117 builds, 0 problems). *At 3.2.0 (2026-12-26):* six siblings and bhava call ganita's correctly rounded tier, so its tables (arrays, which count as static data) are in a program once, and both cyrius DCE issues are closed: since 6.7.21 a global or a literal that only dead code reads is dropped. No set of the 39 prints the advisory on any target (`full` 51,472 B of static data on x86_64 ELF, P9's `--all --check`); with nothing dropped (`--no-dce`) only `full` does, on x86_64 ELF alone (131,424 B, 352 past the line). There is nothing left to file |
| L11 | cyrius | generics accepting `f32` | I/2026-12-02-generics-refuse-f32-type-argument (jantu's) | `gen_f64.py` | **resolved, in the pin:** generics take `f32` since cyrius 6.7.21, and a function may return `: f32` since 6.7.23. `gen_f64.py` stays: one generic body cannot carry both tiers' public names, constants and literals, nor choose a library function by its type argument (ADR 012) |
| L12 | cyrius (str) | free the outgrown builder buffer | I/2026-11-13-str-builder-grow-never-frees-the-outgrown-buffer | builders reused | **resolved, in the pin:** cyrius 6.7.21's builders free the buffer they outgrow. bhava's writers never grow one |
| L13 | cyrius | `cyrius port` overwrites and `--dry-run` | I/2026-11-08-cyrius-port-clobbers-project-docs-and-omits-bench | §5 step 2 | **resolved, in the pin:** `cyrius port` keeps the files that are there and has `--dry-run` since 6.7.20 |
| L14 | cyrius | a small-struct `Result` payload read as an address | I/2026-11-08-small-struct-result-payload-read-as-address | records by pointer | **resolved, in the pin:** a struct payload in a variant is refused at every size since 6.7.21, so the form fails the build. bhava keeps records by pointer |
| L15 | cyrius | an exact f64 `fmod` / `rem_euclid` (circadian.rs:145, atomic_time.rs:180) | `proposals/2026-12-02-exact-f64-fmod-and-rem-euclid.md` (filed from mastishk, with sharira's section; *attribution corrected 2026-12-07*) | `_bhv64_fmod`, `_bhv64_rem_euclid` in `src/mathx.cyr` | **resolved, in the pin:** cyrius 6.7.21's `lib/math.cyr` has `f64_fmod` and `f64_rem_euclid`, exact. `_bhv64_rem_euclid` calls it since 3.2.0 and `_bhv64_fmod` is gone; the callers keep that name, which takes and gives typed floats. A NaN made from no NaN (an infinite x, a zero divisor) is 0xFFF8000000000000 on every target, as it was (ADR 010 Decision 6) |
| L16 | cyrius | NaN-correct f64 `min` / `max` and the Rust-semantics surface. The issue already asks for `is_nan`, `is_finite`, `copysign` and saturating float-to-int casts, and its addenda for u64 → f64 (pramana) and the f32 forms with `total_cmp` (sharira); bhava's addendum adds `round` half away from zero and `is_infinite` (ADR 010, Decision 6; *corrected 2026-12-07*) | I/2026-11-11 (`f64-min-max-drop-nan-only-as-first-operand`); bhava's part an addendum | the helpers `src/mathx.cyr` marks `UPSTREAM(L16)`, at both precisions: `min`, `max`, `clamp`, `clamp_or`, `is_nan`, `is_finite`, `is_infinite`, `abs`, `round`, `copysign`, `total_key`, `partial_cmp`, `to_i8`, `to_u32`, `of_int`, `of_u64`, `nan` | **resolved, in the pin:** cyrius 6.7.21's `lib/math.cyr` and its f32 forms have the surface. `src/mathx.cyr` calls it for `round`, `copysign` and the casts since 3.2.0. The class tests, `min`, `max`, `clamp` and `abs` stay beside it: they give the same values on typed floats, which stay in registers |
| L17 | cyrius (lint) | lint an `impl` of a trait declared in a sibling module, as the build accepts it (bhava's per-file lint would refuse `src/patra_store.cyr`, D8) | I/2026-12-06-lint-refuses-impl-of-a-sibling-module-trait | `gates.sh` lints `src/patra_store.cyr` behind an `include` of the trait's file (M9), and fails on lint's exit status, not only on warning lines, so the refusal is never skipped silently (ADR 013; §11's grep-read lint) | **resolved, in the pin:** cyrlint takes an `impl` of a sibling module's trait since 6.7.20, so `gates.sh` lints `src/patra_store.cyr` like every other file |
| L18 | patra | `patra_open` keeps each open's WAL path (`strlen(path) + 5` bytes, rounded up to 8) on the global bump heap for the life of the process | patra 2026-10-20 (sit 1.12.2; archived) | `BhvPatraStore` opens once per store (M9); P3-04.04 pins the growth, 32 bytes an open for P3's 26-byte path | **resolved, in the pin:** patra 1.17.3, which 6.7.24 vendors, frees the path at close and at every failed open (1.17.0 and later). P3-04.04 reads 0 0 0: an open keeps nothing |
| L19 | cyrius (compiler) | warn on an f32 comparison's non-f32 right operand, an integer left of an f32, an f32 into an f64 slot, an integer into a builtin's float parameter and `%` on a float | I/2026-12-09-f32-comparison-and-other-float-mixes-are-not-diagnosed (new); bhava sections on I/2026-11-15-closure-captured-f64-is-untyped-in-arithmetic, I/2026-11-16-f64-truth-test-is-not-diagnosed, I/2026-11-16-guide-builtin-result-compare-note-is-stale | `gen_f64.py --check`; CLAUDE.md's f32 hygiene | **resolved, in the pin:** a float's truth test warns since 6.7.20; an f32 beside an integer or an f64 and `%` on a float warn since 6.7.23, where a decimal beside an f32 is an f32. `gen_f64.py --check` still refuses the forms that would mean something else in the other tier |
| L20 | cyrius (compiler) | warn on a struct redefinition that changes only an 8-byte field's type | I/2026-12-09-struct-redefinition-ignores-an-8-byte-fields-type (new) | `p12_names.py`'s conflict check | **resolved, in the pin:** such a redefinition warns since 6.7.20 |
| L21 | cyrius (compiler) | print `#deprecated` and `#assert` messages with control bytes escaped | I/2026-12-09-deprecated-and-assert-messages-print-control-bytes-raw (new) | `run.sh`'s message check | **resolved, in the pin:** the messages are printed with control bytes escaped since 6.7.20 |
| L22 | cyrius (preprocessor) | report a second `#else` or an `#elif` after `#else` | I/2026-12-09-a-second-else-or-an-elif-after-else-is-accepted-silently (new) | none (`p12_names.py` reads arms as 6.7.18 does) | **resolved, in the pin:** both are errors since 6.7.20 |
| L23 | cyrius (cbt) | validate `-D`'s text before it reaches the preprocessor | bhava section on I/2026-12-07-cli-define-name-equals-value-is-silent | `run.sh`'s `[A-Za-z0-9_]` name check | **resolved, in the pin:** `-D NAME=VALUE` warns since 6.7.22; `run.sh` keeps its name check |
| L24 | cyrius (deps, lock) | a resolve re-hashes an edited out-of-footprint `lib/` file into `cyrius.lock`, and the check passes | I/2026-12-09-deps-relocks-an-edited-lib-file-outside-the-footprint (new) | gates step 0's `cyrius deps --locked` with every feature, before any build | **resolved, in the pin:** a resolve keeps such a file's lock row since 6.7.20, so the check names the edit |
| L25 | cyrius (front end) | an included file's `kernel;`, `shared;` or `object;` switches the build output silently | I/2026-12-09-an-included-files-kernel-shared-or-object-switches-the-build-output (new) | P9 runs every set's binary | **resolved, in the pin:** such a line in an included file is refused since 6.7.22 |
| L26 | cyrius (PE) | open files lack FILE_SHARE_DELETE (rename or unlink of an open file fails); `file_exists` of a directory is 0 | I/2026-12-09-pe-a-file-another-descriptor-holds-open-cannot-be-renamed-or-unlinked (new) | none needed (bhava renames and unlinks no open file, M9) | **resolved, in the pin:** opens share delete, and `file_exists` of a directory is 1, since 6.7.21 |
| L27 | cyrius (io, PE) | `getenv` reads an empty value as unset | I/2026-12-09-pe-getenv-reads-an-empty-value-as-unset (new; ai-hwaccel's draft has the 4,096-byte cap) | `BHAVA_LOG`'s grammar allows PE's reading (M1a) | **resolved, in the pin:** `getenv` on PE tells an empty value from an unset one, and has no length limit, since 6.7.19. An empty `BHAVA_LOG` still means WARN, so no value changes its meaning |
| L28 | cyrius (PE runs) | a PE run's stdout can stop early with exit 0 | bhava section on I/2026-12-03-test-win-drops-the-tail-of-a-test-output | `gates.sh`'s summary lines; `run.sh`'s line comparison | **resolved, in the pin:** `cyrius test --win` keeps the whole output since 6.7.21. The summary lines and the line comparison stay |
| L29 | cyrius (poison) | bound `poison_sweep()`'s walk; report a re-linked block | I/2026-12-09-poison-sweep-walks-its-lists-without-a-bound (new) | `_bhv_p3_sweep` (P3), repeated in M1a's owned-data suites | **resolved, in the pin:** `poison_sweep()` is bounded and reports a re-linked block since 6.7.19; P3's sweep calls it |
| L30 | cyrius (freelist, poison) | check a quarantined block's fill when `fl_alloc` hands it out again | I/2026-12-09-fl-alloc-refills-a-quarantined-block-without-checking-it (new) | `_bhv_p3_unfilled` with its control (P3), repeated in M1a's suites | **resolved, in the pin:** a quarantined block's fill is checked when it is handed out again since 6.7.22 |
| L31 | cyrius (freelist) | public freelist accounting beside the failure hook | bhava section on I/2026-12-08-fl-alloc-and-vec-growth-have-no-failure-injection | P3's hook and snapshot over private names | **resolved, in the pin:** cyrius 6.7.21 has `fl_live_count`, `fl_class_free_count` and `fl_fail_after`. `src/owned.cyr`'s hook stays for the paths that recover from one refusal, which `fl_fail_after` cannot reach: once it refuses, it refuses every later call |
| L32 | patra | refuse, or compare by length, a `STR` value holding a NUL; free the WAL slot's dedup list at close | patra 2026-12-09-str-value-holding-a-nul-matches-its-prefix (new) | `bhv_store_id_check` refuses such an id (M9, ADR 013) | **resolved, in the pin:** patra 1.17.3, which 6.7.24 vendors, refuses such a value and frees the slot's list (1.17.1 and later). bhava's own check stays, for the reason in L9 |
| L33 | ganita | `ganita_f64_pow_cr` and `_f32_pow_cr` give 1 for pow(sNaN, ±0) and pow(+1, sNaN) | ganita 2026-12-09-pow-cr-gives-1-for-a-signaling-nan (new) | bhava's `_bhv_cr_powf` test (L1's swap waits on it) | **resolved, in the pin:** ganita 1.5.1, which 6.7.24 vendors, gives a quiet NaN for a signaling operand in both; bhava's test in `_bhv_cr_powf` is gone since 3.2.0 |
| L34 | cyrius (stdlib) | a shortest round-trip float printer (Rust's `{}`, `{:?}` and serde_json's text, binary32 and binary64), which D10's "All of it is `UPSTREAM`" relies on | I/2026-11-13-derive-debug-and-shortest-float-digits | `src/fmtf.cyr`, vendored from selah 1.0.2 by `scripts/vendor_fmtf.py` (byte for byte selah 1.0.1's, sharira's source); a module prints through `src/text.cyr`'s `_bhv_text_float` / `_bhv64_text_float` | **resolved, in the pin:** cyrius 6.7.23's `lib/float_text.cyr` prints the shortest digits in Rust's and serde_json's forms, for both precisions; `src/text.cyr` and `src/json.cyr` call it since 3.2.0, and `src/fmtf.cyr` and `scripts/vendor_fmtf.py` are gone |
| L35 | cyrius (stdlib) | a decimal parse to binary32 (and a number's source span in bayan's tree) | I/2026-11-12-no-f32-decimal-parse; bayan 2026-11-12-json-tree-number-keeps-no-source-text | `_bhv_jr_num`'s midpoint step in `src/json.cyr` (M1b part 3) | **resolved, in the pin:** cyrius 6.7.23 has `f32_parse_n`, and bayan 1.11.7 keeps a number's text; `_bhv_jr_num` reads an f32 from the text with one rounding since 3.2.0 |
| L36 | cyrius (stdlib) | an f64 parse that takes an exponent of any length | I/2026-11-17-f64-parse-drops-exponent-digits-past-six | `_bhv_json_big_exp` in `src/json.cyr` (M1b part 3) | **resolved, in the pin:** cyrius 6.7.20's `f64_parse` takes an exponent of any length; `_bhv_json_big_exp` is gone since 3.2.0 |
| L37 | bayan | a u64 node for integers past i64, `-0`'s sign, strict strings (raw control bytes refused), a range error past binary64 | bayan 2026-11-09-json-integer-above-i64-max-refuses-the-document, bayan 2026-11-11-json-integer-negative-zero-loses-its-sign, bayan 2026-11-11-json-strings-accept-raw-control-bytes-and-invalid-utf8, bayan 2026-11-12-json-number-past-f64-range-reads-as-infinity-with-no-error | the pre-pass `_bhv_json_lift` in `src/json.cyr` (M1b part 3) | **resolved, in the pin:** bayan 1.11.7, which 6.7.24 vendors, has all four (1.11.2 and later); the pre-pass `_bhv_json_lift` is gone since 3.2.0 |
| L38 | cyrius (vec) | vec growth that returns −1 past `VEC_CAP_MAX` instead of aborting | I/2026-11-11-vec-keeps-outgrown-buffer-and-aborts | the document-size guard in `_bhv_json_open` (`src/json.cyr`, M1b part 3) | **resolved, in the pin:** `vec_push_a`, which bayan's parser uses, returns −1 past `VEC_CAP_MAX` since 6.7.21, and the readers answer `BHV_ERR_OUT_OF_MEMORY` |
| L39 | patra | `patra_rollback` forgets the handle's remembered last page (an INSERT after a rollback could be lost, or written into another table's page, and answer `PATRA_OK`) | patra CHANGELOG [1.17.1] (found there, not by bhava) | `_bhv_ps_end` (`src/patra_store_shared.cyr`) clears it after a rollback or a failed commit (M9) | **resolved, in the pin:** patra 1.17.3, which 6.7.24 vendors, forgets the page (1.17.1 and later); `_bhv_ps_end` leaves it to patra since 3.2.0, and `tests/patra_store.tcyr` still holds the sequence that lost a row |

*M0 part 3c (2026-12-09/10): rows L19–L33 were filed, and bhava's sections were added to the open issues behind L2, L3
(a new issue too), L4, L5, L14, L16 and the M1b rows' f32 parse; bayan's skipped-member `1e400` is filed for the M1b
block. `docs/development/issues/README.md` lists every filing and every candidate not filed, with its reason; a heap
overrun in `str_lower_unicode` went to cyrius's private security channel.*

**Rows to add when `json.cyr` lands at M1b** (ADR 011 Decision 5; *added 2026-12-07*; *added at M1b part 3,
2026-12-10, as L34 (the printer, at M1a) and L35–L38*), each numbered after the last row then:
- three open cyrius issues the JSON and text layer stands in for: I/2026-11-12-no-f32-decimal-parse (the f32
  reader's midpoint step), I/2026-11-17-f64-parse-drops-exponent-digits-past-six (sharira's `_shar_json_big_exp`),
  and I/2026-11-13-derive-debug-and-shortest-float-digits (`fmtf.cyr`'s shortest-digit printer, which D10's "All of
  it is `UPSTREAM`" relies on; *row L34 since M1a, 2026-12-10, when `fmtf.cyr` landed with the errors' Display*);
- bayan 1.11.1's other gaps, joining L7 or as rows of their own: raw control bytes, integers outside i64, `-0`,
  `1e400`, no number source span, the 128-level nesting cap and the parse cost. All are resolved upstream in bayan
  1.11.2 (2026-12-07), not in the pin, except that a lone surrogate escape inside an unread member stays refused ("no
  option skips a member's contents"), nesting past 4,096 stays refused, and the parse cost is narrowed, not closed
  (ADR 011 Decision 5). 1.11.2 also refuses `1e400` inside an
  unknown member, which serde_json skips.

*2026-12-09 (M0 part 3b, bite 3): probe P4 measures at the pin most of what these rows record (`port-parity.md` §14.11;
ADR 011 Decision 5 cites its lines): the f32 reader's midpoint (P4-01.20–.21, .23–.24), `f64_parse_n`'s long exponent
(P4-01.48–.49), and bayan's raw control bytes, integers outside i64, `-0`, `1e400` and nesting cap; the parse cost is
P7-06.02 (§14.14).*

---

## 11. Risks

| Risk | Mitigation |
|---|---|
| **Sentiment parity under Unicode.** The stdlib already disagrees with Rust on lowercase. | D10's generated tables; P5 sweeps every scalar value (the stdlib's at M0, by hand, `p5_stdlib`; the generated tables' at M1b); Final_Sigma and U+0130 rows in M4 |
| **Timestamps in stored JSON** (six fields in five structs; secureyeoman's saved state) | D9; P4 with 2.x-shaped documents (landed, `port-parity.md` §14.11: EmotionalState's `last_updated`, the one secureyeoman stores, in both forms, and chrono.cyr's RFC 3339 measured; the other five fields land with their modules, ADR 009 row 16); RFC 3339 rows before 1970 and with fractions (M1b's `time.cyr`) |
| **Storage changes file format** | D8's migration script and importer; the maintainer may choose (b) instead |
| **Scale**: about 5× sharira's tests and benches | module-sized parts; the ledger and surface parity gated from M1; pending rows fail |
| **A shared misreading in model and port** | the model is written first, from the Rust text; every Rust test ported; reference scenarios |
| **Tracing overhead** | D12: compiled out by default, level-gated when on |
| **Determinism divergences** (HashMap ties, NaN sorts, duplicate keys) | ADR 009 rows written at M0, before the parity gates |
| **The f64 tier flips at decimal ties** (P6: flow at build rate 0.100 enters a tick late; damping's sub-step plan departs from the decimal texts' in 1,361 of 144,000 tie-grid cases, the f32 tier's in none; `port-parity.md` §14.13) | class F (2) lists each at M12; a transformed 2.1.0 test that counts ticks gets a tier-specific expectation or an ADR 009 row |
| **Bundle size and the static-data advisory** | D5's bridge-only bundles; P9 |
| **Dependency drift**: tanmatra's types (resolved: 2.1.0, pinned 2026-12-09, L8); mastishk's f32 → f64 move; stdlib libraries moving upstream ahead of the pin | D11; class F (3); the stdlib only at 6.7.18's pin (ADR 008) |
| **Tooling breaks when `rust-old/` goes** | D17 from M0 |
| **Gate gaps the siblings found late**: CI running a subset; grep-read lint; `main.cyr` including no module; push reading its argument after reserving; size arithmetic wrapping near 2⁶³ | gates.sh is CI, and fails on lint's exit status, not only on warning lines (L17); `main.cyr` includes every bundle; the owned-array tests cover aliasing; checked size arithmetic in `owned.cyr` |
| **Benchmark noise on the shared host** | minimum of three; P7's record (`scripts/p7_cost.py --record`) checks this host and the pi quiet before each process (1-minute load below 1.0, no Actions job, build or emulator running, the pinned CPU and its siblings at least 95% idle, this host's Tctl at most 55 °C; the pi's load and this host's Tctl waited for up to 120 s), alternates them, and refuses a row whose process medians spread over 5% (`port-parity.md` §14.14; *updated 2026-12-09*): both records of 2026-12-09 were refused on the builder rows alone (P7-06.05, .06), and the bar for those rows is the maintainer's decision; the Rust column is indicative |

---

## 12. After 3.0.0

- **3.0.x** (no API change):
  - the P(-1) audit → 3.0.1;
  - delete `rust-old/` (the maintainer);
  - retire `surface_parity.py` and `rust_test_ledger.py` (their records stay);
  - the zugot recipe to the Cyrius bundle;
  - a crates.io deprecation notice for 2.x;
  - follow the upstream drafts.
- **3.1.0**: the f64 tier (M12). Its f64 `instinct` bridge wants jantu 2.1.0's f64 tier; sharira's f64 tier already
  shipped in 2.1.0, and bhava pins 2.1.2 (2.1.1 until the sibling re-pin, 2026-12-09). What 3.1.0 ships for `instinct`
  if jantu 2.1.0 is not tagged by M12 is open, and is settled at M12 (ADR 012). *Corrected 2026-12-07: the first text
  also wanted sharira 2.1.0.* Whether 3.1.0 adds f64 counterparts of `[lib.store]` and `[lib.full]`, and whether one
  store file may hold both tiers' documents, is open too and settled at M12 (ADR 012 Decision 8; ADR 013; *added
  2026-12-07*).
- **3.2.x**: 2.1.0's model-accuracy backlog (D15), each item with an ADR and golden-row updates, under a benchmark
  regression gate against the Cyrius record:
  - ACT-R's optimized-learning term;
  - the circadian trough and Borbély Process S;
  - flow hysteresis;
  - intuition's noisy-OR;
  - the preference α floor;
  - mood decay at sub-ulp factors (P6's lost and stalled f32 decay, §3; its own ADR then; the maintainer,
    2026-12-09);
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
| M0 Prep + scaffold + tooling + probes | **in progress**: part 1 (steps 0–3, ADR 008, §10 re-check), part 2a (step 4's P1, step 5's oracle core, step 6's math layer and constants, step 7's harness, ADRs 009–014) and part 2b (step 5's `cr_verify.py`, `libm_model.py` and `spec_facts.py` with its record, D17; step 6's `gen_f64.py`; `port-parity.md` §5–§9) and part 2c (step 5's text and time oracles: the UCD 18.0.0 extracts, `gen_ucd.py`, `text_ref.py`, `rfc3339_ref.py`; `port-parity.md` §10–§12) done 2026-12-07; part 3a (step 8: `scripts/gates.sh`, CI running it whole; `port-parity.md` §13) done 2026-12-07; part 3b bite 1 (step 9's P0, P2, P8, P11 and the probe harness; `port-parity.md` §14) done 2026-12-08; part 3b bite 2 (step 9's P3, P9, P10 and P12, and `gen_f64.py`'s open findings closed; `port-parity.md` §14.6–§14.10) done 2026-12-09; part 3b's sibling re-pin (every sibling release pinned, the math layer on kimiya 2.0.2 with its signaling-NaN tests retired, P9's records re-recorded, P12 on tanmatra 2.1.0's types; `port-parity.md` §2, §5, §14.6, §14.7) done 2026-12-09 and committed as its own change (5f6eddb); part 3b bite 3 (step 9's P4, P5, P6 and P7: `p4_json` with `json_ref.py`, `p5_stdlib`, `p6_drift.py` with its record, `p7_cost` with its recording driver; `port-parity.md` §14.11–§14.14; ADR 012's "What f32 costs" tables) done 2026-12-09; next 3c (step 10's upstream drafts, for cyrius and the stdlib only, with `scripts/upstream_ledger.py` and bite 3's candidates), then M1a; the toolchain move past 6.7.18 is scheduled (P12's `TOOLCHAIN` stop) | 23,849 (constants 50, math 23,781, midpoints 18) | — | — | plan accepted 2026-12-05 (D1–D19); start gate met 2026-12-07; proposals (a)–(d) await the maintainer; since the sibling re-pin no P9 set prints the static-data advisory (L10); 3.0 keeps the lost and stalled f32 decay P6 measured (3.2.x, §12); the 5% spread bar for P7's builder rows awaits the maintainer |
| M1a Foundation | **done** 2026-12-10 (parts 1–4: errors, text writers, the vendored printer; logging; types; curves; its JSON codecs and serde tests with M1b part 3) | text 4,077, error 579, logging 315, types 1,619, curves 2,607 | 58 of 59 (`test_error_is_send_sync` not carried); 6 of 6 doc | 5 of 5 | `fmtf.cyr` pulled forward from M1b (L34) |
| M1b Text, time, JSON, collections | **done** 2026-12-10 (parts 1–4: `ucd.cyr`, `text.cyr`; `time.cyr`; `json.cyr` with M1a's codecs; `owned.cyr`) | ucd 7 (every scalar value), text +10,765, time 107,864 (10⁵ instants), json 25,346, owned 340 | — | — | P5's M1b half in `ucd.tsv`; P4's exhaustive round trip by hand (0 misreads); P7's text rows wait for its by-hand record |
| M2 Traits | **done** 2026-12-10 (parts 1–3: the enums, their codecs and the descriptions: `traits_shared.cyr`, `traits_data.cyr`, `traits.cyr`; `PersonalityProfile` and its JSON; the profile's Markdown and OCEAN) | traits 18,522 | 105 of 105, and integration.rs's profile serde test | 17 of 17, and the 2 `serde/personality` twins | unblocks agnosai; `from_normalized`'s 23 ns a call is open (state.md) |
| M3 Mood | **done 2026-12-10**: part 1 (the value types: `Emotion`, `MoodState`, `MoodVector`; `mood_shared.cyr`, `mood.cyr`) part 2 (the field-address helpers, `layout.py` and `layout.cyr`, ADR 015; `MoodTrigger`) part 3 (`EmotionalState`, `ActiveCause`) part 4 (the history, Plutchik; ADR 009 row 39) part 5 (memory, contagion, damping) and part 6 (the baselines, the mood prompt, `ActionTendency`) | mood 24,193 | 144 of 144, and 6 of integration.rs's | 23 of 23 | ADR 009 row 39 and ADR 015 await the maintainer |
| M4 Identity and language | **done 2026-12-10**: part 1 (`archetype`: `archetype_shared.cyr`, the generated `archetype_data.cyr`), part 2 (`spirit`; `presets`: `presets_shared.cyr`, the generated `presets_data.cyr`), part 3 (`sentiment`: `sentiment_shared.cyr`, `sentiment.cyr`, the generated `sentiment_data.cyr`) and part 4 (`monitor`; `ai`: `ai_shared.cyr`, `ai.cyr`) | archetype 2,109; spirit 702; presets 16; sentiment 3,084; monitor 551; ai 614 | 169 of 169; 1 of 1 doc; 25 of integration.rs's | 27 of 27 | |
| M5 Affect dynamics | **done 2026-12-10**: part 1 (`relationship`: `relationship_shared.cyr`, `relationship.cyr`; `appraisal`: `appraisal_shared.cyr`, `appraisal.cyr`) 2026-12-10; part 2 (`stress`: `stress_shared.cyr`, `stress.cyr`; `regulation`: `regulation_shared.cyr`, `regulation.cyr`) 2026-12-10; part 3 (`growth`, `rhythm`) 2026-12-10; part 4 (`microexpr`, `affective`) 2026-12-10; part 5 (`proximity`: `proximity_shared.cyr`, `proximity.cyr`; `reasoning`: `reasoning_shared.cyr`, `reasoning.cyr`) 2026-12-10; part 6 (`eq`: `eq_shared.cyr`, `eq.cyr`; `display_rules`: `display_rules_shared.cyr`, `display_rules.cyr`) 2026-12-10 | relationship 1,417; appraisal 2,413; stress 1,091; regulation 831; growth 593; rhythm 2,978; microexpr 3,909; affective 1,127; proximity 3,966; reasoning 1,436; eq 2,570; display_rules 2,438 | 232 of 232; 1 of 1 doc; 2 of integration.rs's | 19 of 19 | |
| M6 Energy and cognition | **done 2026-12-10**: part 1 (`energy`: `energy_shared.cyr`, `energy.cyr`; `circadian`: `circadian_shared.cyr`, `circadian.cyr`) 2026-12-10; part 2 (`flow`: `flow_shared.cyr`, `flow.cyr`; `salience`: `salience_shared.cyr`, `salience.cyr`) 2026-12-10; part 3 (`actr`, `preference`) 2026-12-10; part 4 (`active_hours`; `environment`: `environment_shared.cyr`, `environment.cyr`; the `signal_tick` session) 2026-12-10 | energy 2,478; circadian 3,652; flow 2,552; salience 2,470; actr 2,411; preference 1,371; active_hours 1,970; environment 4,150; signal_tick 2 | 193 of 195 and 2 attributed (row 29); 4 of 5 doc and 1 attributed | 19 of 20 and 1 attributed | |
| M7 Beliefs and aesthetics | **done 2026-12-11**: part 1 (`belief`: `belief_shared.cyr`, `belief.cyr`) 2026-12-10; part 2 (`intuition`: `intuition_shared.cyr`, `intuition.cyr`; `aesthetic`: `aesthetic_shared.cyr`, `aesthetic.cyr`) 2026-12-11 | belief 6,802; intuition 6,839; aesthetic 2,944 | 140 of 140 | 21 of 21 | |
| M8 Zodiac | **done 2026-12-11**, in one part: `zodiac_shared.cyr`, the generated `zodiac_data.cyr`, `zodiac.cyr` | zodiac 3,771 | 93 of 93; 3 of 3 doc | 6 of 6 | |
| M9 Storage | **done 2026-12-11**, in one part: `store_shared.cyr`, `store.cyr` (`[lib]`); `patra_store_shared.cyr`, `patra_store.cyr` (`[lib.store]`); `scripts/migrate_sqlite_v2.py`; `docs/examples/store.cyr` | — (no formulas; error +1) | 16 of 17 and 1 attributed (row 22); 1 of integration.rs's | — (2.1.0 has none; 7 Cyrius-only) | ADR 013 decision 9 accepted 2026-12-11; its "As built" settles what it left to M9 |
| M10 Bridges | **done 2026-12-11**: part 1 (`instinct`: `compat.cyr`, `[lib.instinct]`; the bridges' parity and fuzz harnesses, the gate's consumer builds, `gen_f64.py`'s sibling names) 2026-12-11; part 2 (`psychology`: `psychology_shared.cyr`, `psychology.cyr`, `[lib.psychology]`) 2026-12-11; part 3 (`sociology`: `sociology_shared.cyr`, `sociology.cyr`, `[lib.sociology]`) 2026-12-11; part 4 (`physiology`: `physiology.cyr`, `[lib.physiology]`) 2026-12-11; part 5 (`microbiology`: `microbiology.cyr`, `[lib.microbiology]`) 2026-12-11; part 6 (`atomic_time`: `atomic_time.cyr`, `[lib.atomic_time]`) 2026-12-11; part 7 (`neuroscience`: `neuroscience.cyr`, `[lib.neuroscience]`) 2026-12-11; part 7b (class F (3), `scripts/oracle/f3_neuroscience.py`) 2026-12-11; the last part (`[lib.full]`, the sweeps) 2026-12-11 | compat 5,164; psychology 6,732; sociology 5,039; physiology 6,434; microbiology 4,365; atomic_time 6,189; neuroscience 11,206 | 206 of 208 and 2 attributed (row 29); 73 of 74 doc and 1 attributed | 25 of 26 and 1 attributed | tanmatra L8 resolved (2.1.0, pinned 2026-12-09) |
| M11 Release 3.0.0 (f32 tier) | **done 2026-12-11** (`VERSION` 3.0.0; agnosai's score, outside this repository, still to fill then; agnosai 2.7.0 filled it, 2026-12-19): part 1 (`docs/examples/npc_personality.cyr` + `.expected`, the `serde` group's last four twins) 2026-12-11; part 2 (`docs/guides/migration-3.0.md`; README, usage guide and architecture overview for Cyrius; their samples built and run by the gate) 2026-12-11; the last part (class F (1) in ADR 012, SECURITY.md and the threat model, the six unfuzzed readers, `VERSION` 3.0.0) 2026-12-11 | — | 35 of 35 integration (ported with their modules) | 6 of 6 | |
| M12 Release 3.1.0 (f64 tier) | **done 2026-12-12** (`VERSION` 3.1.0; P6's library half followed at 3.1.1): part 1 (the twins: 40 modules, their suites, benches and fuzz harness, generated; compat and physiology deferred, `TWINS_DEFERRED`) 2026-12-12; part 2 (the f64 bundles generated into `cyrius.cyml`, `[deps.jantu64]` / `[deps.sharira64]`, jantu 2.1.0, compat's and physiology's twins) 2026-12-12; part 3a (the harness split, the generated f64 harness, `tests/golden/f64/`: types, curves) 2026-12-12; part 3b (gen.py's `TIER`; traits, mood) 2026-12-12; part 3c (every core tier module's f64 rows: 120,298) 2026-12-12; part 3d (the bridges' f64 rows and harness: 45,129; the f64 corpus complete, 165,427 rows) 2026-12-12; part 4 (class F (2), `docs/guides/precision.md`, `VERSION` 3.1.0) 2026-12-12 | — | 42 suites transformed | 36 benches transformed | jantu 2.1.0 pinned |
| 3.1.1 P6 on the library | **done 2026-12-13** (`VERSION` 3.1.1): bites 1–3 (`scripts/probes/p6_drift.cyr`, its sessions `p6_drift_mod.cyr` and their generated twin, the reference `scripts/probes/p6_drift.py`; P6-01 to P6-05, P6-06 to P6-10.01, P6-10.02 to P6-12) 2026-12-13; part 4 (the docs, `VERSION` 3.1.1) 2026-12-13 | — | — | — | all 163 cases bit for bit on both tiers; no library change |
| 3.1.2 The P(-1) audit | **done 2026-12-13** (`VERSION` 3.1.2): bite 1 (four read-only reviews; the memory-safety fixes and their regression tests); bite 2 (the JSON arena's ceiling; three invariant tests; the threat model's rows); bites 3a–3e (performance that moves no bit: word copies, cast shims `#inline`, scans that read their array once, the sort's comparison, clamps in place, known text, the ring walked once); the bench record re-recorded with its f64 column | — | — | — | every golden row unchanged; the full gate passed at d4169b0 |
| 3.1.3 The store's size limit | **done 2026-12-13** (`VERSION` 3.1.3): `BhvPatraStore`'s document size limit (16 MiB by default, `bhv_patra_store_set_max_document`; ADR 009 row 42) on saves, loads, snapshot lists and the import; the P(-1) research list in the roadmap | — | — | — | every golden row unchanged; tests/patra_store.tcyr holds the limit |
| 3.2.0 cyrius 6.7.24 | **done 2026-12-26** (`VERSION` 3.2.0): the pin and the siblings' tags; the code the stdlib now carries retired (§10: every row resolved or closed); the JSON readers' repeated keys as 2.1.0's, and 512 levels of nesting where they read 128 (ADR 009 rows 19 and 20); every probe re-recorded (`port-parity.md` §16) | +30 (f32 25, f64 5) | — | — | no golden row of a computed value moved; eight JSON rows moved from a refusal to 2.1.0's reading (six in the f32 tier's files, two in the f64 tier's) |
