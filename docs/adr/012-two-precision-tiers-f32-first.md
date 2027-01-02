# 012 — Two precision tiers, f32 first

## Status: Accepted

**Date:** 2026-12-07 (records D1 and D4, which the maintainer accepted with the port plan on 2026-12-05: "Accept
all"). Probe P6's tables were added at M0 part 3b, bite 3 (2026-12-09: model figures, measured on the library by its
library half at 3.1.1, 2026-12-13), and the class F (1) report at M11 (2026-12-11). One proposal in Decision 3 awaits the maintainer's confirmation: each
module's f64 twin generated and committed with the module from M1a. As accepted, the twins are generated at M12.

## Context

D-numbers below are the decisions of the [port plan](../development/bhava-port-plan.md) (§0.2), L-numbers its
upstream ledger (§10), and `I/<date>-<slug>` names an issue file in cyrius's `docs/development/issues/` (plan §1.2).

bhava 2.1.0 is f32 with f64 islands: about 600 `f32` against 190 `f64` annotations in library code (plan, header
table). Its state, parameters and results are f32, as in `MoodVector`'s six components, `DampedResponse`, energy and
stress. The 2.x JSON documents consumers have stored, secureyeoman's saved state among them, hold f32 text. Some of
its code computes in f64 and narrows the result with `as f32` (`rust-old/src`, library code):

| Island | What 2.1.0 computes in f64 | Where it meets f32 code |
|---|---|---|
| `actr.rs` | all of it: base-level activation, recency, retrieval | nowhere: its API is f64, and no module calls it |
| `curves.rs` | all of it: `ExponentialDecay`, `LogisticCurve` | nowhere: its API is f64, and no module calls it |
| `mood/types.rs` | the decay half-life, elapsed seconds, `2.0f64.powf(-elapsed / self.decay_half_life_secs)` (:338) | `as f32` on the power; `1.0 − …` is f32; `secs as f32` in `InvalidDecayRate`'s payload |
| `rhythm.rs` | periods, phase offsets, phases from the timestamp, the day of year or the time since an epoch, `sin` / `cos` | `as f32` on each wave (one per rhythm, one per `BiorhythmSet` cycle), then f32 products with amplitudes, sensitivity and factors |
| `circadian.rs` | the local hour, the phase, `cos` | `as f64` on the UTC offset and the chronotype's shift; `as f32` on each of `alertness`'s two waves |
| the seven bridges | see Decision 7 | see Decision 7 |
| smaller sites | belief's evidence ratios and ages; intuition's ACT-R activation signals and its `sigmoid`; `evict_min`'s score and `clamp_or_f64` (`types.rs`); zodiac's ACT-R parameters | `as f32` where a result returns to f32 |

**The seven Cyrius dependencies are at mixed precisions** (plan header table and §2; each sibling's `src/` at its
tag):
- jantu 2.0.1 is f32. Its tree holds generated `src/f64/` twins, but its bundle defines no `jnt64_*` function: its
  f64 tier (`jnt64_*`, `[lib.f64]`) ships in jantu 2.1.0, unreleased (jantu's `cyrius.cyml` at tag 2.0.1).
- sharira 2.1.1 ships an f32 tier (`shar_*`) and a generated f64 tier (`shar64_*`).
- bodh 2.0.1 is f64 except where bodh 1.1.0 was f32: its psychometrics (the item matrix `bdh_cronbachs_alpha` takes,
  a flat row-major f32 k × n array, and `BdhItemResponse`'s two fields; bodh ADR 0001, D8; `src/psychometrics.cyr`)
  and `BdhWorkingMemory`'s load (`src/cognition.cyr`). bhava's `psychology` bridge meets only the item matrix
  (Decision 7).
- sangha 2.0.1, jivanu 2.0.2, mastishk 2.0.1 and tanmatra 2.0.2 are f64: none declares an `f32` in its `src/` at
  that tag.
- mastishk changed precision: 1.3.0 kept its state, parameters and `dt` in f32 and gave bhava f64 bridge outputs;
  2.0 is f64 throughout (`mastishk/docs/adr/005-f64-everywhere.md`).

*(2026-12-09, M0 part 3b's sibling re-pin: bhava now pins jantu 2.0.2, sharira 2.1.2, bodh 2.0.2, sangha 2.0.2,
jivanu 2.0.3, mastishk 2.0.2 and tanmatra 2.1.0. Read at those tags, the precisions above hold: sangha's, jivanu's
and tanmatra's `src/` declare no `f32`, and mastishk's names it only in comments; bodh's `f32` declarations sit in
the same files, as many in each, as at 2.0.1; jantu's bundle defines no `jnt64_` function, and jantu 2.1.0 is still
unreleased; sharira 2.1.2 still carries `src/f64/`, and its two `body_mass_to_bmr` lines Decision 7 cites are where
it cites them. Decision 7's table names the tags of 2026-12-07; its crossings are those at the new tags too.)*

Among the consumers, agnosai scores in f64 (`agnosai/src/orchestrator/scoring.cyr`), and secureyeoman stays on
crates.io 2.x (D19).

**What Cyrius 6.7.18's f32 can and cannot do** (plan §1.2: sharira's and jantu's probes on 6.7.18; bhava's P0
re-checks them at M0 part 3):
- **f32 is a first-class scalar:** locals, parameters, globals and packed struct fields, with binary32 arithmetic.
- **No f32 returns or constants:** `fn f(): f32` and `const K: f32` were refused until cyrius 6.7.23
  (I/2026-11-15-f32-returns-consts-and-f16). An f32 result comes back as its bits in an `i64`, and an f32 constant is
  a typed global.
- **Silent conversions:** an f64 literal on the right of an f32 operand is read as its low 32 bits, and the compiler
  only warns (`x * 0.5` is 0). An f32 assigned or passed to an f64 copies its bits silently (`CLAUDE.md`, "The two
  tiers").
- **No generics over the precision:** generics refuse `f32` as a type argument
  (I/2026-12-02-generics-refuse-f32-type-argument, ledger L11), so one generic source cannot serve both precisions.
  The issue is open at 6.7.18.

*At 6.7.24, the pin since 3.2.0 (2026-12-26), all three have changed.* A function may return `: f32` and a constant may
be one (6.7.23), generics take `f32` (6.7.21), and a bare decimal beside an f32 is an f32, rounded once (6.7.23). An f32
beside an integer or an f64, and `%` on a float, warn (6.7.23). The conventions of Decision 4 stay, because they are the
public API and the generated tier's source; Alternatives says why the transform stays.

**Where f32 may cost accuracy** (plan §3). State that 2.1.0 keeps in f32 takes a binary32 rounding at every step of a
session:
- long `stimulate_at` / `apply_decay` sessions and `DampedResponse` sessions, which plan §3 names. 2.1.0 already
  computes the decay factor's power in f64 and narrows only the result;
- the other stateful f32 updates that plan §6.1 lists as class T: `EnergyState::tick`'s Banister fitness and fatigue,
  each with an f32 `exp(−1/τ)` every tick (energy.rs:75–97), stress load accumulation (stress.rs:52), flow's
  accumulator (flow.rs:193), growth pressure's decay (growth.rs:136), `PreferenceStore::decay`'s
  `valence × (1 − rate)` (preference.rs:225) and belief's conviction, which every `reinforce` and `challenge` updates
  (belief.rs:155–170), among others.

Rhythm and circadian keep no f32 state. Each call recomputes its phases in f64 from the time, narrows each wave once
(rhythm.rs:92, :168 and :240; circadian.rs:162 and :165) and combines the waves in f32 with its amplitudes,
sensitivity and factors (`wave × sensitivity × 0.2`, `interest × 0.6`). Those few binary32 roundings do not carry
over to the next call. A rhythm session drifts only where a caller feeds `apply_rhythms`'s result back into a
persistent mood, which 2.1.0's documentation warns against (rhythm.rs:296–303). Probe P6 measures the sessions plan
§3 names and the rhythm clocks (below).

The maintainer's direction for jantu, which sharira followed and D1 follows: "support both but lean into matching rust
for time being" (2026-12-02; `jantu/docs/adr/005-two-precision-tiers-f32-first.md`).

## Decision

**bhava ships two precision tiers from one hand-written source: 3.0.0 is the f32 tier, with 2.1.0's types, f64
islands and JSON, and 3.1.0 adds an f64 tier that `scripts/gen_f64.py` generates from it. Enum members, error codes
and integer constants are shared by both, and so is every file that holds no single tier's code.**

1. **3.0.0 is the f32 tier** (D1). Its names are `bhv_*` functions, `Bhv*` structs, `_bhv_*` private helpers and
   `BHV_*` float constants (D4). It keeps 2.1.0's types, its f64 islands included.
   - Every operation is correctly rounded to the precision it runs in (D1): every f32 one to binary32 and every f64
     one to binary64, in 2.1.0's operation order (plan §3's method).
   - Every transcendental is correctly rounded at its operand's precision (ADR 010). The binary64 set is kimiya 2.0.2's
     (2.0.1's until M0 part 3b's re-pin) `exp`, `ln`, `pow`, `sin` and `cos`, copied from kimiya's tag by bhava's copy
     of sharira 2.1.1's `vendor_crmath.py` (ADR 010 Decision 2). `crf32.cyr`, sharira 2.1.1's narrowing layer, narrows
     `exp`, `ln` and `pow` to binary32; `sin` and `cos`, which 2.1.0 calls only in f64, stay binary64 (ADR 010 Decision
     3). The pinned ganita 1.2.15 has no correctly rounded tier; ganita 1.3.0's opt-in tier is the release that would
     retire the vendored set once the pin moves (L1). *(It did at 3.2.0: `crf32.cyr` calls ganita 1.5.1's correctly
     rounded functions, and the vendored files are gone.)*
   - Its JSON is byte-compatible with 2.x documents both ways, for every value its reader keeps (D6; ADR 011,
     Decision 4). A number reads as the nearest binary32 of its text (binary64 for an f64-island field), which differs
     from 2.1.0 only on texts serde_json 1.0.154's default parse misreads (ADR 009 row 31). For an f32 field every text
     2.x or serde_json writes reads back to the same value both ways. For an f64-island field serde_json's parse is
     sometimes one ulp off on a long text (ADR 011's `0.09501499143222059`), so there the port reads the nearest
     binary64, and 2.1.0 differs.
   - Its contract is 2.1.0's, so **it keeps whatever f32 drift P6 finds**.
2. **3.1.0 adds the f64 tier** (`bhv64_*`, `Bhv64*`, `_bhv64_*`, `BHV64_*`; D4). It runs the same formulas in the
   same order in binary64, with correctly rounded primitives. Its float functions return a typed `: f64`.
   - **Its JSON** (D6, ADR 011) reads 2.x documents and the f32 tier's, taking each number's text as the nearest
     binary64 of that text, not as the binary32 widened: a 2.x `0.1` loads as the binary64 0.1, not as the f32 0.1
     widened (0.100000001490116…). It writes f64 text. sharira's f64 tier reads 1.x documents the same way
     (`sharira/docs/adr/002-port-api-divergences.md`, row 13). ADR 009 row 28 records the divergence.
3. **The f64 tier is generated, never edited.** `scripts/gen_f64.py` (M0 part 2, plan §5 step 6) transforms the
   hand-written f32-tier module files, their tests and their benches into `src/f64/` and `tests/f64/`, and nothing
   else: the shared files of Decision 5 are never transformed. A wrong twin is fixed in the f32 source or in the
   transform, never in the output (`CLAUDE.md`, "The two tiers").
   - The transform relies on the conventions of Decision 4. It refuses code outside them instead of guessing, as
     sharira's does (`sharira/scripts/gen_f64.py`).
   - Every gate runs `gen_f64.py --check` from M0 part 3 (plan §7). As accepted, it requires no twin until the twins are
     generated at M12: it checks the conventions, the bundle listing, the shared files' pairs and the freshness of any
     twin that exists (corrected 2026-12-07, M0 part 2b's review: the first text said from M1a, and the conventions
     only). sharira's (`sharira/scripts/gen_f64.py`, `main`) also fails when a generated file is missing or differs from
     a fresh transform. **Proposed, awaiting the maintainer's confirmation:** each module's twin is therefore generated
     and committed with the module from M1a, as jantu's and sharira's were from their M1 (each one's ADR 005, Decision
     3: "From M1, every gate run checks `gen_f64.py --check` and that the generated files compile"). Plan §4.1, §7's M12
     row and the roadmap's 3.1.0 entry date the twins to M12, as accepted, and name this proposal; they are amended if
     it is confirmed. Until then, or if the maintainer keeps M12, `--check` requires no twin (`TWINS_REQUIRED` is empty)
     and checks the rest. *(As built, M12 part 2, 2026-12-12: no module is deferred any more; jantu 2.1.0 (re-pinned)
     and sharira 2.1.2 ship their f64 bundles, vendored under `[deps.jantu64]` and `[deps.sharira64]`, so compat's and
     physiology's twins are generated too, and their suites include those bundles.)* *(As built, M12 part 1, 2026-12-12: the twins are generated and committed, `src/f64/` and
     `tests/f64/`, and `--check` requires every tier module's twin but those `TWINS_DEFERRED` names: compat, whose twin
     calls jantu's f64 tier, which ships from jantu 2.1.0 (bhava pins 2.0.2), and physiology, whose twin calls
     sharira's f64 tier, vendored with the f64 bridge bundles. A deferred module's source is still held to the
     conventions. A twin suite's include of a two-tier sibling's bundle is rewritten to its f64 bundle
     (`lib/sharira-f64.cyr`).)*
   - **The gates compile the twins before M12 either way** (corrected 2026-12-07, M0 part 2b: the first text left
     this open, to be settled with `gen_f64.py`). `gen_f64.py --build`, in the gates from M0 part 3 with `--self-test`
     and `--check` (plan §7), compiles three programs in `build/gen-f64/` with no warning: `[lib]` with its sample
     module (the f32 tier), `[lib]` with a fresh twin of every tier module and of the sample (the f64 tier), and both
     (`[lib.dual]`). It compiles fresh transforms, never `src/f64/`, so it runs the same before and after twins are
     committed, as the siblings' `--build` did from their M1 (the same Decision 3).
   - The shared files' f64 rows are gated from M0 part 2a: `tests/parity.tcyr` replays `constants.cyr`'s `BHV64_*`
     and the binary64 functions of `mathx.cyr` and `crf32.cyr`. The module twins' golden rows are gated at M12
     (plan §7: "the full f64 corpus green on three targets"), as jantu's and sharira's were at their f64 milestone
     (each one's ADR 005, Decision 3). The f64 bundles and the release are M12's.
   - Probe P11 runs the transform on a probe transcription of curves.rs at M0 part 3 (plan §5 step 9; `curves.cyr`
     itself lands at M1a). curves.rs has no `f32`: it is an island, so P11 proves the renaming and the island path,
     not the f32 rules (`# f32` returns, `f32_from` literals, the `crf32` wrappers, the shims), which M1a's first f32
     module exercises first. jantu's P11 ran on an f32 module, stress.rs's numeric surface, and gave 0 differences in
     both tiers against its models on three targets (jantu's port, 2026-12-02, cyrius 6.7.18;
     I/2026-12-02-generics-refuse-f32-type-argument).
4. **The f32 conventions** (`CLAUDE.md`, "The two tiers"; plan §8). The transform maps each one:

   | Construct | f32 tier (hand-written) | f64 tier (generated) | Why |
   |---|---|---|---|
   | a float result | its bits in an `i64`: `fn …(…): i64 {  # f32`; the caller binds `var r: f32 = …` | `fn …(…): f64 {` | `: f32` returns were refused until 6.7.23 (I/2026-11-15-f32-returns-consts-and-f16); the bits in an `i64` are the public API |
   | a float literal | `f32_from(<decimal>)`, a typed `f32` local or global, or a generated bit pattern | `<decimal>` | an f64 literal on the right of an f32 was read as its low 32 bits until 6.7.23, and is an f32 since |
   | a float constant | a typed global `var BHV_<NAME>: f32` in `src/constants.cyr` or a generated `<module>_data.cyr` | `BHV64_<NAME>`, f64 | `const K: f32` was refused until 6.7.23 |
   | a transcendental | the correctly rounded binary32 wrapper (`crf32.cyr`) | its binary64 twin | ADR 010 |
   | a name | `bhv_`, `Bhv`, `_bhv_`, float `BHV_` | `bhv64_`, `Bhv64`, `_bhv64_`, `BHV64_` | one global namespace; the last definition wins (D4) |
   | a crossing to f64 code | only through the math shims `_bhv_widen` / `_bhv_narrow`: Rust's `as f64` and `f64::from` are an exact widen, `as f32` a round-to-nearest narrow | the identities `_bhv64_widen` / `_bhv64_narrow` | an f32 copied into an f64 kept its bits silently until 6.7.23, and is widened exactly since |

   A float literal, as `gen_f64.py` holds it (clarified 2026-12-07, M0 part 2b): a bare decimal may initialize, be
   assigned to or be passed for a typed f32, which the compiler rounds once (since cyrius 6.7.23; through binary64
   before, as `f32_from` still does); right of an operator, or returned by an `# f32` fn, it is `f32_from(<decimal>)`; a
   bit pattern is generated (`src/constants.cyr`), never a hex literal in a tier module or its suite.

   The transform tells a float constant from a shared integer `BHV_*` name by its declaration: a `var BHV_<NAME>: f32`
   in `src/constants.cyr` or a generated `_data.cyr` file is renamed, and every other `BHV_*` name is kept, as
   sharira's does for `SHAR_*` (`sharira/scripts/gen_f64.py`, `float_constants`). It keeps, too, every name a shared
   file defines without an f64 twin (Decision 5), as sharira's `shared_names` does. The shims are sharira's
   `_shar_widen` / `_shar_narrow` and their `_shar64_` identities, renamed to D4's private prefix.
5. **Shared names and shared files.** Enum members, error codes (`BHV_ERR_*`) and integer constants are
   precision-free. They are `BHV_*` in both tiers, defined once (D4). A consumer's `match` on a member or an error code
   reads the same against either tier, and `[lib.dual]` links both tiers without a clash.
   - **Shared files** hold precision-free code or both tiers' pairs, and `gen_f64.py` never transforms them. Each is
     written by hand or by its own generator (`vendor_crmath.py` writes `crmath.cyr` and `crmath_data.cyr`, `gen.py`
     writes `constants.cyr`). They are `crmath_data.cyr`, `crmath.cyr`, `crf32.cyr`, `mathx.cyr`, `constants.cyr` and
     `main.cyr` today, and `time.cyr`, `ucd.cyr`, `text.cyr`, `fmtf.cyr`, `error.cyr`, `logging.cyr`, `json.cyr` and
     `owned.cyr` as they land (plan §4.1, M1a and M1b; *3.2.0 dropped `crmath_data.cyr`, `crmath.cyr`, `ucd.cyr` and
     `fmtf.cyr`, whose work the stdlib does*). This extends D4's shared list from names to files, as sharira's
     `SHARED` list does (`sharira/scripts/gen_f64.py:62`).
   - *(Added 2026-12-08, M0 part 3b bite 2.)* `gen_f64.py` never transforms a shared file, but every mode but `--file`
     holds the hand-written ones to its type-aware check and its closure rule, since the compiler types their code as it
     types a tier module's. The hand-written ones are every shared file except those a script generates or vendors:
     `constants.cyr`, `crmath_data.cyr`, `crmath.cyr` and, from M1b, `fmtf.cyr` and `ucd.cyr` (`GENERATED_SHARED`;
     *`constants.cyr` alone since 3.2.0*), and every `_data.cyr`. Three forms are accepted there, the math helpers' own:
     a value bound untyped in a fn (a module-level global given a float untyped is refused), a float's address into
     `load*` / `store*`, and a bit idiom into a float slot or returned as f32 bits. A bit idiom is a hex literal given
     whole; f32_from's result or a load of a float's address (`&x` of an f32 or f64, or an address led by a float
     pointer or array); a word fn's call; a chain whose last top-level operator is a bit operator or a shift and that
     holds one of these calls or a bit local; or a bit local or bit parameter. A hex literal inside a chain is none, as
     a mask or spliced in by `|` or `^`. The check finds these per file, to a fixpoint: a bit local is an untyped local
     every binding of which is a bit idiom, each judged once in source order; a bit parameter is an untyped parameter
     that every call of its fn in the file gives one, when no other file the check reads names the fn and no pointer to
     it is taken; a word fn returns only bit idioms, or at least one that is no lone hex literal. A declared integer, an
     untyped parameter that is no bit parameter, a decimal literal, any other fn's result, a load of any other address,
     a chain on no float's bits, a bit local later given an integer or whose address is taken, an f32 passed to store64
     and an f64 passed to store32 are refused there; port-parity.md §14.10 lists the integers that still read as bit
     idioms.
   - A shared file's precision-free types and functions keep one name in both tiers (`BhvTime`, `bhv_time_now`,
     `_bhv_utf8_next`; ADR 014). Its f64-tier names are written by hand, not generated: `crf32.cyr`'s `_bhv64_cr_*`
     (ADR 010 Decision 2), `mathx.cyr`'s `_bhv64_*` helpers and `text.cyr`'s `_bhv64_text_fixed` (ADR 014).
   - `crmath.cyr`'s vendored `_bhv_km_*` internals are shared. A module reaches them only through `crf32.cyr`, and the
     transform refuses a `_bhv_km_` name in a module, as sharira's refuses `_shar_km_` (`sharira/scripts/gen_f64.py`,
     `FORBIDDEN`). *(Gone at 3.2.0 with the file.)*
   - Generated data (`src/<module>_data.cyr`) is not transformed either, as in sharira (its `gen_f64.py` docstring):
     its generator writes what both tiers read, as `gen.py` writes `constants.cyr`'s `BHV_` / `BHV64_` pairs.
   - **A module's precision-free part is `src/<module>_shared.cyr`**, a shared file beside its `_data.cyr`: its
     enums, their codecs and names, and its integer constants, as jantu and sharira keep them (added 2026-12-07, M0
     part 2b). A tier module declares no `const`, `enum` or `#define`, and `gen_f64.py` refuses one: its twin would
     declare the `const` again, which cyrius refuses (`const … is declared twice`), and enum members are
     defined once (D4).
   - **Every tier module, its `_shared.cyr` and its `_data.cyr` is listed in some `[lib…]` bundle** of `cyrius.cyml`
     (added 2026-12-07, M0 part 2b). `gen_f64.py --check` refuses one that no bundle lists, and `--build` compiles
     `[lib]`'s tier modules; one that only a bridge bundle takes is listed and not compiled until M10.
   - **A shared name that holds or takes f32 comes with its `_bhv64_` twin** (added 2026-12-07, M0 part 2b). The
     transform keeps a shared name that has no twin as it is, so in the f64 tier it would still hold or take f32;
     `gen_f64.py` refuses such a name in tier code (a global, a struct with an f32 field, a fn whose parameter or return
     is f32). M1b's `fmtf.cyr` (gone at 3.2.0), `json.cyr` and `text.cyr` give each f32 printer or reader a module calls
     as a `_bhv_` / `_bhv64_` pair, as ADR 014's `_bhv_text_fixed` / `_bhv64_text_fixed` already does.
6. **The f64 islands stay f64 in both tiers.**
   - An island is written in f64 from the start. For its primitives and constants it calls the f64 tier's own names
     (`BHV64_*` among them), which the transform never renames (`CLAUDE.md`), so it computes the same binary64 values
     in both tiers.
   - Its own functions and structs carry each tier's names like any other code (`bhv_` in the f32 tier, `bhv64_` in
     its twin), as sharira's first island, `AllometricParams`, does
     (`sharira/docs/adr/005-two-precision-tiers-f32-first.md`, Decision 3).
   - In the f32 tier, f64 code meets f32 code only where 2.1.0 writes `as f64`, `f64::from` or `as f32`, and at a
     sibling's own signature that mixes the precisions, which bhava passes through as 2.1.0 does (Decision 7). In
     the f64 tier those crossings are identities, except where the sibling has no f64 form (Decision 7).
   - Example: `apply_decay` computes `1.0 - (2.0f64.powf(-elapsed / self.decay_half_life_secs)) as f32`
     (`rust-old/src/mood/types.rs:338`). The power is binary64 and correctly rounded, it is narrowed once, and the
     subtraction is binary32. In the f64 tier the whole expression is binary64.
7. **Each bridge crosses at its sibling's precision** (`rust-old/src`, library code; plan header table and §4.3):

   | Feature (module) | Sibling | Its precision | 2.1.0's crossing | 3.0.0 (f32 tier) | 3.1.0 (f64 tier) |
   |---|---|---|---|---|---|
   | `instinct` (`compat.rs`) | jantu 2.0.1 | f32; its f64 tier unreleased | none: f32 on both sides | jantu's f32 tier | jantu 2.1.0's f64 tier, unreleased (Consequences) |
   | `physiology` | sharira 2.1.1 | f32 tier with f64 islands, and an f64 tier | f32 on both sides, except `metabolic_load` (sharira's `body_mass_to_bmr`, f32 in, f64 out) and `arousal_from_heart_rate` (f64 in, narrowed) | `shar_*` (`shar_body_mass_to_bmr(mass_kg: f32): f64`, `sharira/src/bridge.cyr:172`) | `shar64_*` (`sharira/src/f64/bridge.cyr:174`), f64 throughout |
   | `psychology` | bodh 2.0.1 | f64, except its psychometrics item matrix (f32) | `f64::from` in, `as f32` out; `trait_reliability` (psychology.rs:289) passes its f32 items through to bodh's f32 `cronbachs_alpha` and returns its f64 | widen, narrow; the item matrix f32 on both sides | no crossing, except the item matrix (below) |
   | `sociology` | sangha 2.0.1 | f64 | `f64::from` in, `as f32` out | widen, narrow | no crossing |
   | `microbiology` | jivanu 2.0.2 | f64 | f64 parameters, `as f32` out | narrow | no crossing |
   | `neuroscience` | mastishk 2.0.1 | f64 | reads `BrainMoodEffect`'s f64 fields, `as f32` out | narrow; class F (3) | no crossing |
   | `atomic_time` | tanmatra 2.0.2 | f64 | none: f64 throughout | an f64 island | an f64 island |

   Of the five bridges to f64 siblings, two widen bhava's f32 values (`f64::from`: psychology, sociology), four narrow
   results (`as f32`: those two, microbiology and neuroscience), and atomic_time crosses neither way, as ADR 008
   counts them. Plan §2's first text ("widens to f64 at five bridge boundaries") counted the siblings; it now counts
   the crossings as ADR 008 does (corrected 2026-12-07).

   Two crossings go through a sibling's own mixed signature: sharira's `body_mass_to_bmr` (`metabolic_load`) and
   bodh's `bdh_cronbachs_alpha`, which takes a flat f32 item matrix and returns an f64 (`trait_reliability`; ADR 009
   row 26). In the f64 tier the first is sharira's f64 twin, f64 throughout. bodh has no f64 item matrix, so the
   second is the f64 tier's one remaining crossing: `bhv64_trait_reliability` either takes bodh's f32 matrix as it is
   or narrows an f64 one. That is settled with the bridges (M10), as is how `gen_f64.py` renames a sibling's f32-tier
   names in a bridge (`jnt_` → `jnt64_`, `shar_` → `shar64_`).

   *As built, M10 part 1 (2026-12-11):* the script reads each sibling's vendored bundle. A name of jantu's or sharira's
   that one of their tier modules defines takes the 64, and so does a shared one whose f64 twin the bundle defines
   (`_jnt_clamp`, a float constant); a precision-free one (an enum member) stays; any other is refused. The bundle's own
   file marks (`# --- instinct.cyr ---`) say which is which. Checked by compiling `compat.cyr`'s generated twin and its
   suite's on jantu's unreleased f64 sources, warning-free, all 51 checks passing. What a twin's suite includes for a
   tiered sibling is M12's, with the f64 bridge bundles; jantu's f64 tier must be released first.

   *As built, M10 part 2 (2026-12-11):* `trait_reliability` is one function for both tiers, `bhv_trait_reliability` in
   `src/psychology_shared.cyr`, on bodh's binary32 matrix as it is: an f64 twin would narrow every score into a copy, so
   it would answer no more accurately and could run out of memory. The rest of the bridge is a tier module, and
   `gen_f64.py --build` compiles the twin of every bridge whose sibling is binary64 alone, with that sibling's bundle.

   *As built, M10 part 3 (2026-12-11):* `src/sociology_shared.cyr` holds what is one for both tiers: the integer-only
   `bhv_dunbar_layer`, `BhvAggregation`, and the reader of a sangha adjacency's entries, whose binary64 weights it
   reads by their bits (a tier module may not). The rest is a tier module; its twin and its suite's compile and pass on
   sangha's bundle.

   *As built, M10 part 4 (2026-12-11):* `physiology` is a tier module on sharira's two tiers: its twin calls
   `shar64_body_mass_to_bmr` and keeps the `SHAR_GAIT_TYPE_*` members. bhava vendors sharira's f32 bundle alone, so
   `--build` does not compile the twin; it was compiled with its suite and bench on sharira 2.1.2's own
   `dist/sharira-f64.cyr`, warning-free, all 30 checks passing. Vendoring that bundle is M12's, with the f64 bridge
   bundles.
8. **Bundles** (D5). 3.0.0's `[lib]`, the bridge-only bundles, `[lib.store]` and `[lib.full]` are the f32 tier. 3.1.0
   adds `[lib.f64]`, the f64 bridge-only bundles and `[lib.dual]`, which links both tiers in one program (plan §4.2;
   §7, M12).
   - The plan names no f64 counterpart of `[lib.store]` or `[lib.full]`, and ADR 013's `BhvStore` saves and loads
     typed values (a profile, an emotional state, …), which in `[lib.store]` are the f32 tier's. So 3.1.0 as planned
     gives an f64-tier consumer no store bundle and no full bundle. Whether it adds them, as sharira added
     `[lib.bio64]` beside `[lib.f64]` (sharira ADR 005, Decision 6), is open, and is settled at M12.
   - *As built, M12 part 2 (2026-12-12), pending the maintainer's confirmation of the store and full twins:*
     `gen_f64.py` writes the f64 tier's bundles into `cyrius.cyml`, after a GENERATED line, as jantu's and sharira's
     do, and `--check` requires them current: `[lib.f64]` (`dist/bhava-f64.cyr`, [lib] with each tier module's twin),
     `[lib.dual]` (`dist/bhava-dual.cyr`, both tiers, the shared files once) and an `<name>64` twin of every other
     bundle: the seven bridges' (`dist/bhava-instinct64.cyr` …), `[lib.store64]` and `[lib.full64]`. So an f64
     consumer has a store and a full bundle, as an f32 one does. A two-tier sibling's f64 bundle is a dependency of its
     own under a feature of its own (`instinct64` = `[deps.jantu64]`, `physiology64` = `[deps.sharira64]`), since
     every module an optional dependency lists enters every build of its feature, and a sibling's two bundles each
     hold its shared files; the other five bridges' f64 bundles take the f32 bridges' features. The gate builds and
     runs each f64 bundle on the three targets, warning-free, the advisory accepted only in `[lib.full64]`'s build
     (none prints it); probe P9's size table stays the f32 tier's, and its manifest check holds the two features.
9. **One reference model, two precisions.** `gen.py` is one model with a precision switch, and each run (`--write`,
   `--check` or `--digests`) covers both tiers (D3; plan §5 step 5; `scripts/oracle/gen.py`). jantu's and sharira's
   ADR 005, Decision 4, name a `gen.py --prec 32` / `--prec 64`, but their `gen.py` take only those three arguments
   too. Each tier is gated against its own reference in classes A, B, C, D and T (plan §6.1). Class C is 0 ulp
   against MPFR at the precision the operation runs in: binary64 in an f64 island, in either tier (D1; ADR 010
   Decision 4). Class F is measured, not gated (Decision 10).
10. **Class F is measured, not gated** (plan §6.1):
    - **(1)** the f32 tier against 2.1.0's bits as `libm_model.py` models glibc: its report is added here at M11
      (plan §7);
    - **(2)** the f64 tier against the f32 tier: measured at M12 and reported in `docs/guides/precision.md`
      ([roadmap](../development/roadmap.md), 3.1.0). *As built (2026-12-12): `scripts/oracle/f2_tiers.py --report`
      pairs each f32-tier golden row with the f64-tier row of the same function on the same input values (74,823 of
      165,427) and compares the outputs: a single operation within half a binary32 unit, a long computation up to a
      few hundred, 62 discrete flips (60 of them values past binary32's range, one `action_tendency` tie, P6-11's
      conviction stall). P6's long sessions were its model's figures at 3.1.0 (the maintainer, 2026-12-12); its
      library half (3.1.1) runs them on both tiers and gets the model's bits.*
    - **(3)** `neuroscience` on mastishk 2.0's f64 state against mastishk 1.x's f32 state: measured at M10, with
      ADR 009 row 24 (plan §2; §4.3 row 17).

## Consequences

- **Positive**
  - Consumers keep 2.1.0's types and JSON in 3.0.0. 2.x documents read back, and jantu's and sharira's f32 tiers
    exchange f32 with bhava without a conversion.
  - Long-running consumers get an f64 tier in 3.1.0 from the same source and the same proof: one hand-written source
    and one review. In the f64 tier the bridges to the f64 siblings have no crossing left except psychology's item
    matrix (Decision 7).
  - Every operation is correctly rounded at the precision it runs in, in both tiers, so each tier gives the same bits
    on x86_64 ELF, x86_64 PE and aarch64 ([ADR 008](008-cyrius-port-rust-spec-accuracy-reference.md)).
  - Enum members, error codes and integer constants are the same in both tiers (Decision 5), so a consumer's `match`
    on them does not change between tiers.
- **Negative**
  - **The f32 tier returns float results as bits in an `i64`.** A consumer that binds one to an untyped variable reads
    an integer, silently: with `half(x)` returning the bits of x / 2, `var r = half(x);` then `r * x` is an integer
    multiplication with no warning (I/2026-11-15-f32-returns-consts-and-f16, sharira's section). The migration guide
    (`docs/guides/migration-3.0.md`, M11) and every example bind `var r: f32`.
  - The two tiers' signatures differ: an f32-tier function returns an `i64`, and its f64 twin a `: f64`.
  - The compiler does not check the conventions. `gen_f64.py --check` refuses code outside them, in tier files and,
    but for their bit idioms, in the hand-written shared files, and the gates' warning-free builds (plan §7) catch the
    misread f64 literal the compiler warns about. Most mixed-precision forms compile with no warning at all (of 18
    measured at M0 part 2b, only 3 warn; `docs/development/port-parity.md` §9), so `gen_f64.py`'s type-aware check,
    which types each expression as the compiler does, is what catches them (added 2026-12-07; the shared files' check
    added 2026-12-08, M0 part 3b bite 2). *(At 6.7.24, since 3.2.0, 53 of the forms probe P0 holds warn that were silent
    at 6.7.18, every comparison of an f32 with an integer or an f64 but `x < 0` among them. Slots still convert or keep
    bits without a word: an f32 result bound to an untyped variable, or an f64 narrowed into an f32.)*
  - `f32_from(<decimal>)` rounds twice, decimal to f64 to f32. It misses the nearest f32 only when the decimal's f64
    is exactly an f32 midpoint (I/2026-11-12-no-f32-decimal-parse). None of the 123 distinct float literal texts in
    2.1.0's library code (2,289 literals) is such a decimal: `gen.py`'s self-check counts them on every run and stops
    if one appears (`rustsrc.double_rounding_literals`, M0 part 2a). sharira found none among the 406 float literals
    of its 1.2.0, counted as occurrences, not distinct texts (sharira's D9, 2026-12-02;
    I/2026-11-15-f32-returns-consts-and-f16, sharira's section).
  - bhava owns a source transform, a generated source tree and twice the bundles until generics take `f32` (L11; they
    do since 6.7.21, which is not enough by itself: Alternatives).
    Retiring the transform also needs `: f32` returns (I/2026-11-15-f32-returns-consts-and-f16) and a constant or
    function chosen by the type argument (sharira's section of I/2026-12-02-generics-refuse-f32-type-argument).
  - Shared files are outside the transform, so their f64-tier pairs are written and reviewed by hand (Decision 5);
    their f64 rows, gated from M0 part 2a (Decision 3), check them.
  - The f32 tier keeps 2.1.0's f32 drift in its stateful sessions (mood, damping, energy, stress, flow, growth,
    preference and belief, among others), whatever P6 finds. P6 found a call's decay lost where the narrowed factor
    is 0, decay that stops ulp / (2·factor) short of the baseline (0.25 short at a 1-day half-life and 60 Hz, where
    the factor is a few units of 2⁻²⁴), and, outside those decay sessions and damping's plan ties, errors up to
    5.6e-4 ("What f32 costs", below).
  - agnosai scores in f64 and takes the f32 tier at M2: it widens what it reads from bhava (exactly) until it can
    move to the f64 tier.
  - 3.1.0's f64 `instinct` bridge wants jantu 2.1.0's f64 tier (D18; plan §12), which jantu 2.0.1 does not ship
    ([roadmap](../development/roadmap.md), 3.1.0). What 3.1.0 ships for `instinct` if jantu 2.1.0 is not tagged by
    M12 is open, and is settled at M12.
- **Neutral**
  - The model-accuracy backlog (D15) lands at 3.2.x, after the f64 tier (plan §12).
  - `neuroscience` differs from 2.1.0's bits by design, because mastishk 2.0 keeps its state in f64: class F (3) and
    ADR 009 row 24.
  - Moving between tiers is more than a rename. A consumer renames functions, types and float constants, retypes its
    float variables and links the f64 bundles (Decision 8). It then writes f64 text, the stored floats it reads
    become the binary64 nearest their text (Decision 2), and its results move by what class F (2) measures.
  - This ADR grows twice: P6's tables at M0 part 3b, bite 3 (model figures, which the library half matched bit for bit
    at 3.1.1) and the class F (1) report at M11 (below, "What 3.0.0 changes from 2.1.0's bits").

## Alternatives considered

- **f64 only** (mastishk's D1, `mastishk/docs/adr/005-f64-everywhere.md`). Rejected (D1). It suits the f64
  dependencies and agnosai's f64 scoring, but it changes every type bhava exchanges and every stored 2.x JSON
  document, and its `instinct` bridge would widen jantu 2.0.1's f32 results. The f64 tier gives the same accuracy as an
  option.
- **f32 only.** Rejected (D1): the f32 states of Context (mood, damping, energy and the other class T sessions) take a
  binary32 rounding at every step of a long session, with no way out. D1's first text, which ADR 008 records, also named
  rhythm simulations; both now name mood and damping sessions (corrected 2026-12-07), because 2.1.0's rhythm and
  circadian code keeps no f32 state between calls; a rhythm session drifts only where a caller feeds
  `apply_rhythms`'s result back into a persistent mood (Context). P6 measures both.
- **Evaluating each f32 formula in f64 and rounding once** (soorat's method, as
  `sharira/docs/adr/005-two-precision-tiers-f32-first.md` records it). Rejected: it skips the binary32 rounding of
  every intermediate that 2.1.0 performs (D1: each operation rounds to the precision it runs in; plan §3), so it
  departs from 2.1.0's bits wherever an f32 intermediate rounds. The f64 tier gives the extra accuracy.
- **Two hand-written tiers.** Rejected: every review doubles, and the copies would drift.
- **Generic functions over the precision.** Not possible at 6.7.18, where the port was made: generics refuse `f32`
  (I/2026-12-02-generics-refuse-f32-type-argument, open; L11). Revisit when generics take `f32`, `: f32` returns
  (I/2026-11-15-f32-returns-consts-and-f16) and a constant or function chosen by the type argument (sharira's section
  of I/2026-12-02-generics-refuse-f32-type-argument; bhava's float constants and transcendentals differ by tier) have
  all shipped at the pin. `gen_f64.py`, `src/f64/` and `tests/f64/` would then retire, with both tiers' rows unchanged.
  *(Looked at again at 3.2.0, on 6.7.24. Generics take `f32` and functions return it, but a generic body still cannot
  choose a constant or a library function by its type argument, and one instance per type does not give the two tiers'
  public names, `bhv_*` and `bhv64_*`, or their struct names. The transform stays.)*
- **Both tiers in one release** (sharira shipped both at once, as its 2.1.0). Not chosen: 3.0.0 would wait on M12,
  and its f64 `instinct` bridge on jantu 2.1.0 (D18), while the f32 tier alone carries 2.1.0's contract, which the
  consumers waiting first need (D16).

## What f32 costs: probe P6 (measured at M0 part 3b, bite 3)

*Measured 2026-12-09 by `scripts/p6_drift.py` (port-parity.md §14.13) on a model, and on the library at 3.1.1
(2026-12-13): the library half runs all 163 cases on both tiers on three targets and matches the model's f32-tier and
f64-tier contexts bit for bit, so these are the library's figures.* No module of either tier exists at M0, so P6 runs 2.1.0's formulas in Python, each
statement transcribed once in 2.1.0's operation order, in four arithmetic contexts: the f32 tier (every f32 operation
rounded to binary32, the f64 islands binary64, every transcendental correctly rounded), the f64 tier, and exact
arithmetic (MPFR at 256 bits) on each tier's own inputs, every f32 literal and input rounded as that tier rounds it.
Each tier is held to the exact value on its own inputs, and the f32 tier to the f64 tier, plan §3's metric (*clarified
2026-12-09*: the exact columns stand beside plan §3's "against binary64", which is the f32 − f64 column below). A
discrete result that differs between two runs is a flip, attributed to a tier's arithmetic (it against its exact run) or
to the inputs' rounding (the two exact runs). At a decimal tie a tier can agree with the decimal texts while its exact
run, on rounded inputs, does not: the f64 tier's `classify` at joy 0.1 + 0.5 against 0.6 (P6-03.01), both tiers'
sub-step counts at ζ 0.3 and dt 0.1 s with ω 30 and 1,000 (P6-04.30, .36), and the f64 tier's energy level when its ramp
reaches 0.9 (P6-08.02). The library half (`scripts/probes/p6_drift.cyr`, a `run.sh` probe from 3.1.1) runs each case
on both tiers' own functions and prints what depends on a tier's arithmetic alone (a hash of every frame's values,
each count and final value); the gate
holds the quick cases' lines to the record's on three targets, and `-D P6_ALL` all 163 by hand, so the f32 and f64
columns are the library's, as sharira's P6 made its own
(`sharira/docs/adr/005-two-precision-tiers-f32-first.md`). It replaces the cross-check against gen.py's class T models
planned for M3. `p6_drift.py --report` renders the record's figures, from which these tables were written.

**The decay factor** (`1.0 - (2.0f64.powf(-elapsed / self.decay_half_life_secs)) as f32`, mood/types.rs:338). The power
is binary64 and correctly rounded. Narrowed, the power (in [0.5, 1] whenever the factor is at most 0.5) moves by at most
2⁻²⁵, half a unit of 2⁻²⁴, so the f32 factor 1 − p is exact, a whole number of units of 2⁻²⁴, and its relative error
reaches 2⁻²⁵ / factor. Where the narrowed power is 1 the factor is 0, and `apply_decay` still sets `last_updated = now`
(:346): that call's decay is lost, not deferred. Table 1 gives the f32 factor's relative error against exact: signed
where the cell is one Δt (1 µs and 10 µs), otherwise ± the largest |error| over 65 steps of Δt ± ⌊Δt/64⌋ µs, since the
sign follows the exact µs (at the default half-life 16,665 µs gives +2.6e-5, 16,666 µs −3.4e-5 and 16,667 µs −9.4e-5).

*Table 1. The f32 tier's decay factor, by half-life and Δt.*

| Half-life | Lost at Δt ≤ | 1 µs | 10 µs | 100 µs | 1 ms | 4,167 µs (240 Hz) | 16,667 µs (60 Hz) | 0.1 s | 1 s | 1 min | 1 h |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 s | — | +3.2e-2 | −2.5e-3 | ±4.2e-4 | ±4.2e-5 | ±1.0e-5 | ±2.6e-6 | ±4.5e-7 | ±8.8e-8 | ±1.7e-18 | 0 |
| 1 min | 2 µs | **lost** | +3.2e-2 | ±2.2e-2 | ±2.6e-3 | ±6.1e-4 | ±1.5e-4 | ±2.6e-5 | ±2.6e-6 | ±8.9e-8 | ±1.7e-18 |
| 5 min (default) | 12 µs | **lost** | **lost** | ±4.2e-2 | ±1.3e-2 | ±3.0e-3 | ±7.8e-4 | ±1.3e-4 | ±1.3e-5 | ±2.2e-7 | ±2.9e-8 |
| 1 h | 154 µs | **lost** | **lost** | **lost** | ±8.5e-2 | ±3.7e-2 | ±9.3e-3 | ±1.5e-3 | ±1.5e-4 | ±2.6e-6 | ±8.3e-8 |
| 1 day | 3,714 µs | **lost** | **lost** | **lost** | **lost** | ±8.1e-1 | ±1.2e-1 | ±3.7e-2 | ±3.7e-3 | ±6.2e-5 | ±1.1e-6 |
| 1 week | 26,003 µs | **lost** | **lost** | **lost** | **lost** | **lost** | **lost** | ±5.7e-2 | ±2.6e-2 | ±4.4e-4 | ±7.1e-6 |

The f64 tier loses no decay at any of these settings. Its factor's relative error, its own `1 − p` cancellation (about
2⁻⁵⁴ / factor), is 5.7e-6 at 1 µs with a half-life of a day or a week, 4.0e-6 at a week and 10 µs, 1.7e-7 at a day
and 10 µs, 1.6e-7 at a week and 100 µs, 4.1e-10 at a day and 60 Hz, 4.9e-10 at a week and 0.1 s (the last three over
their windows), and below 5e-11 from 1 s.

*Table 2. Sessions: the largest |error| over every frame and value, and the flips (B32 ≠ exact / B64 ≠ exact / the
exact runs on each tier's inputs / B32 ≠ B64).*

| Session | Setting | f32 tier | f64 tier | f32 − f64 | Flips | Reading |
|---|---|---|---|---|---|---|
| Decay to the stall (P6-02) | 5 min, 60 Hz, 0.8 → 0.3 | stops after 183,041 ticks (51 min), 3.9e-4 short of the baseline (exact: 4.3e-4) | 4.6e-15 | 4.7e-5 | — | f32 stops ulp / (2·factor) short |
| | 5 min, 1 kHz | stops after 1,824,785 ticks (30 min), 6.4e-3 short (exact: 7.4e-3); halves 0.5 % fast | 5.5e-13 | 9.7e-4 | first halving: f64 300,001 ticks, exact 300,000 (a tie) | |
| | 1 h, 1 Hz | stops after 44,965 ticks (12.5 h), 7.7e-5 short (exact: 8.7e-5) | 1.3e-16 | 9.5e-6 | first halving: f64 3,601 ticks, exact 3,600 (a tie) | |
| | 1 day, 60 Hz, 0.8 → 0.3 | frozen at 0.55 after 4,194,306 ticks (19.4 h), 0.25 short (exact: 0.285); halves 19 % fast | 1.1e-11 | 3.5e-2 | — | one ulp a tick, then nothing |
| | 1 day, 60 Hz, −0.9 → −0.2 | no stop in 10⁷ ticks (46 h); halves 13 % slow | 1.7e-11 | 1.8e-2 | — | the finer binade below 0.5 keeps it moving |
| | 1 day, 1 kHz | never moves (Table 1: lost) | 3.9e-17 | 1.6e-8 | — | |
| | toward 0 (5 min, 60 Hz) | a subnormal stop, 1.8e-41 (exact: 2.0e-41) | 1.6e-51 | 2.1e-42 | — | harmless |
| | every run | | no stall within the f32 tier's ticks | | | |
| Mood (P6-03) | 5 min, 60 Hz, 1 h, a ±0.5 stimulus every 2 s | 1.6e-5 | 2.1e-13 | 1.6e-5 | 0 / 0 / 0 / 0 | |
| | 1 h, 60 Hz, 1 h, baseline joy 0.15 | 1.3e-4 | 1.7e-13 | 1.3e-4 | `classify` and `dominant_emotion`: 500 / 0 / 0 / 500, from 15.2 min | the factor is 0.3 % large at this Δt; the labels differ for 8.3 s around a slow crossing of two components |
| | 1 day, 1 Hz, 1 day | 2.3e-4 | 3.5e-13 | 2.3e-4 | 0 / 0 / 0 / 0 | |
| Damping (P6-04), relative to the impulse | the 34 settings with no plan flip | ≤ 6.3e-6 (ζ 0.01) | ≤ 1.1e-14 | ≤ 1.3e-5 | 0 | at ζ 0.01 with dt 1/60 s and 1/30 s the inputs' rounding (up to 1.1e-5) exceeds either tier's arithmetic; with dt 1/240 s, 0.1 s, 1 s and 10 s the f32 tier's is the larger; at ζ 1 and 2 with ω 1 and dt 1 s or 10 s (4 of the 34) the sub-step zeroes the velocity and every run stays at rest |
| | at plan ties: ζ 0.3, ω 30, dt 1/60 s and 1/30 s | 9.2e-2, 6.2e-2 | 9.4e-17, 7.6e-17 | 6.2e-8 | plan at every call: all / 0 / all / 0 | exact arithmetic on binary32's dt takes the other plan; both tiers take the decimals' |
| | ζ 0.3, dt 0.1 s: ω 30 and ω 1,000 | 1.6e-2, 2.3e-17 | the same | ≤ 5.8e-8 | all / all / 0 / 0 | both tiers take the decimals' 6 and 200 sub-steps, both exact runs one more |
| Sub-step plans (P6-05) | dt = k/240 s, k ≤ 2,400, decimal (ζ, ω) grid, 144,000 cases | 3,856 | 2,389 | 1,361 | inputs: 5,074 | against the decimal texts: f32 0, f64 1,361 |
| | the same, a seeded grid of 60 pairs | 1 | 0 | 0 | inputs: 1 | |
| Rhythms (P6-06) | ultradian, 48 h by the minute, 2026 / 2100 | 7.9e-9 | 4.3e-11 / 1.2e-10 | 1.3e-8 | — | 2,048 of 5,760 f32 outputs not exact correctly rounded; the f64 tier is phase-limited (binary64's TAU · t) |
| | seasonal, 2028; biorhythm, hourly for a year | 5.6e-9; 5.6e-9 | 1.7e-17; 3.7e-14 | 8.7e-9; 6.9e-9 | — | |
| | `apply_rhythms` on a fresh copy | 2.2e-8 | 4.3e-11 | 3.1e-8 | — | |
| | fed back into one mood | ticks to ±1: joy 61 / 62 / 62 / 62 (June), 151 / 152 (December); interest 91 in both tiers, 92 exact (December) | | | | saturates in 20–152 ticks in every tier |
| Circadian (P6-07) | 5 chronotypes × 5 offsets, 48 h | 1.3e-7 | 6.2e-16 | 1.5e-7 | — | 204,400 of 432,000 f32 outputs not exact correctly rounded |
| Energy (P6-08) | 0.02 drain from full | 4.7e-7 | 6.4e-16 | 4.8e-7 | level 1 / 1 / 4 / 4 | tick 5: High in f64 and its exact run (binary64's 0.02 and 0.9), Full in f32 and the decimals; tick 20: at 0.6, each tier against its exact run |
| | exertion 0.8 for 500 ticks, then rest | 9.3e-7 | 7.0e-16 | 9.3e-7 | level 2 / 1 / 3 / 4 | tick 530 reaches 0.9: Full in the decimals, the f64 tier and the exact run on binary32's inputs; High in the f32 tier and the exact run on binary64's |
| | 10⁵ seeded ticks | 2.8e-7 | 5.0e-16 | 2.8e-7 | 0 | |
| Stress (P6-09) | 10⁵ seeded ticks | 1.6e-7 | 1.9e-16 | 1.6e-7 | 0 | |
| Flow (P6-10) | entry tick, build rate 0.020 … 0.100 | differs from its exact run at 0.025, 0.040 | at 0.100 (11 against 10) | | inputs: 0.020, 0.040 | against the decimals: f32 at 0.020, 0.025; f64 at 0.100 |
| | each threshold test at its threshold (P6-10.02) | 1.0e-7 | 2.2e-16 | 1.4e-2 | 0 | the integer results agree in all four contexts; the 1.4e-2 is stress's branch at a stimulus of binary32's 0.3, which the f32 tier and its exact run take as recovery and the f64 tier and its exact run as accumulation (the inputs) |
| Relationship (P6-11) | default rate, 12,000 ticks | stops after 9,855: trust 3.0e-6 above 0.5 | 5.6e-15 | 3.0e-6 | — | |
| Growth | 0.16, 0.158, 0.1579 a tick | ≤ 3.3e-6 | ≤ 8.5e-15 | ≤ 3.2e-6 | shift tick 85, 143, 201 in all four | |
| Preference | decay at 0.01 and 0.05 | | | | removal tick 390, 77 in all four | |
| | learning, outcomes in [−0.2, 1] | 2.6e-7 at 10⁴, 2.0e-5 at 10⁵, 5.6e-4 at 10⁶ | ≤ 8.7e-15 | | — | each update's rounding is a growing share of its shrinking step α·(o − v), α = 1/(1 + n) |
| Belief | `reinforce`, then `challenge` | stops at 1 − 2⁻²² after 143 | stops at 1 − 2⁻⁵¹ after 333 | | floor after 19 in all four | exact never stops |
| `signal_tick` (P6-12) | a week, Δt 1–119 s, 2,493 bursts | 1.1e-6 | 1.4e-15 (1.6e-15 before 3.2.1, ADR 016) | 1.1e-6 | 0 in all four labels | |

**What the f32 tier does with this: nothing.** 3.0 keeps 2.1.0's arithmetic (Decision 1, D15), the lost and stalled
decay included. The maintainer decided (2026-12-09) that 3.0 documents it and that "decay at sub-ulp factors" joins the
3.2.x model-accuracy backlog ([roadmap](../development/roadmap.md)) with its own ADR then. Away from those settings and
damping's plan ties, the f32 tier's largest errors in these sessions run up to 2.3e-4 (a mood with a one-day half-life
polled each second) and 5.6e-4 (a million preference outcomes), about 1e-8 in the rhythms, and less where a damped
response dies out within a call (6.4e-10 at ω 1,000 and dt 1/60 s); it flips a discrete result only at a tie or a slow
crossing.

**What 3.1.0 changes.** The f64 tier loses no decay from 1 µs at half-lives up to a week, and does not stall within the
f32 tier's ticks in any P6-02 run (which runs it only that far, or to 10⁷ ticks; run on alone at the default half-life
and 60 Hz, it stops after 705,016 ticks, 7.2e-13 short: a scratch measurement, not in P6's record); its conviction stops
at 1 − 2⁻⁵¹ after 333 reinforcements (P6-11.11). Its errors stay below 2e-11, except the rhythms' (phase-limited at
4.3e-11 in 2026 and 1.2e-10 in 2100, since binary64's TAU · t caps both tiers), its decay factor's relative error
(above: 5.7e-6 at 1 µs, 4.9e-10 at a week and 0.1 s, 4.8e-11 at a week and 1 s), and where a damping plan tie gives it
another plan than its exact run's (1.6e-2 at ζ 0.3, ω 30, dt 0.1 s). It flips at decimal ties where the f32 tier and the
decimal texts agree, among them: flow at build rate 0.100 enters a tick late, the damping plan departs from the
decimals' in 1,361 of 144,000 tie-grid cases, and the first halving at 1 h and 1 s takes a tick more (at 300 s and 1 ms
too, 300,001 ticks against 300,000, where the f32 tier, 0.5 % fast, takes 298,450). A 2.1.0 test or golden row that
counts ticks can therefore fail in the f64 tier; class F (2) lists each at M12.

**Not measured.** The library's own damping plan and flow thresholds in P6-05 and P6-10.03, which read the library
half's copies of code the library runs inline (P6-04's and P6-10.02's sessions hold each copy to `step` and `tick`),
2.1.0's glibc bits (class F (1), below), the monitor's token streams and aggregates, belief's world model, contagion rounds, and settings beyond those
listed.

## What 3.0.0 changes from 2.1.0's bits: class F (1) (measured at M11, 2026-12-11)

The f32 tier keeps 2.1.0's types and operation order, and the gate holds it to the reference bit for bit, within each
row's tolerance class (plan §6). 2.1.0 is not the reference: on x86_64 Linux its transcendentals are glibc's, which
are not correctly rounded. Class F (1) measures that gap. `scripts/oracle/libm_model.py --report .` reruns gen.py's
models with glibc's functions in place of the correctly rounded ones, as 2.1.0's release build lowers each call
(module docstring), on every class-C row's inputs, and compares each result with the reference by the parity
harness's rule. Nothing of 2.1.0 is run (ADR 008). Measured, never gated (plan §6.1). Host: glibc 2.44, its FMA
variant, with the SSE2 variant measured in a child run.

**2.1.0's calls** (the 5,907 class-C rows that model a call 2.1.0 makes):

| glibc | Rust | Rows | Misrounded (FMA / SSE2) | Max ulp | Flips |
|---|---|---:|---:|---:|---:|
| `expf` | `f32::exp` | 733 | 1 / 1 | 1 | 0 |
| `logf`, and the two folded constants | `f32::ln` | 649 | 0 / 0 | 0 | 0 |
| `powf` | `f32::powf` | 970 | 1 / 1 | 1 | 0 |
| `exp` | `f64::exp` | 733 | 0 / 0 | 0 | 0 |
| `log` | `f64::ln` | 647 | 0 / 0 | 0 | 0 |
| `exp2` | the decay's `2.0f64.powf` | 419 | 0 / 0 | 0 | 0 |
| `sin` | `f64::sin` | 878 | 4 / 4 | 1 | 0 |
| `cos` | `f64::cos` | 878 | 3 / 2 | 1 | 0 |
| **all** | | **5,907** | **9 / 8** | **1** | **0** |

A further 62 rows differ only in a NaN's payload, which Rust leaves unspecified and the harness matches. The two
variants disagree on one row (`cos(7.616945862216596)`, where SSE2 is right). A debug build of 2.1.0 calls `pow` for
the decay and `logf` for the two constants, and gives the same bits on all 421 of those rows.

**Downstream, in the modules.** Each module's model rerun with glibc's functions: 24,276 class-C rows, 7 of them
differing by 1 ulp (actr's activation levels, 2; affective's snapshot granularity, energy's performance, physiology's
pain intensity, 1 each; physiology's stress from a joint violation, 2), none by a flip. The exact lowerings (`ceil`,
`round`, `rem_euclid`'s `fmod`) give the reference's bits on all 1,862 of their rows.

**The midpoints.** At probe P2's 18 binary32 midpoint arguments, the hardest to round, glibc's `logf` and `powf` are
right on 8; plain narrowing of a correctly rounded binary64 is right on 9. These rows are reported apart: they are
chosen to be hard, so they are no measure of how often a session meets an error.

**Not measured.** The bridges whose transcendentals were the libm crate 0.2.16's in 2.1.0, not glibc's (psychology,
1,061 rows; sociology, 500; ADR 010, Context); the class-T trajectories (3,274 rows of math.tsv, and every module's),
where a 1-ulp difference at one step can grow over a session as P6 measures for the f32 tier itself; and targets
other than x86_64 Linux, where 2.1.0's libm was another one.

**What it means for a 2.x user.** Where 3.0.0's result differs from 2.1.0's, the difference is one unit in the last
place of a transcendental's result: on 9 of the 5,907 direct calls (about 1 in 650) and 7 of the 24,276 module results
modelled (about 1 in 3,500), and 3.0.0's is the correctly rounded one. It is the same on every target, where 2.1.0's
depended on the host's libm and, on one row in 5,907, on the CPU.
No modelled row flips: no NaN, infinity or sign of zero appears or disappears. A threshold that a 1-ulp difference
crosses, or a long session that carries one forward, can still differ; the rows do not measure how often.
