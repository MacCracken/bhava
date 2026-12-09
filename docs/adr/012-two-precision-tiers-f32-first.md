# 012 — Two precision tiers, f32 first

## Status: Accepted

**Date:** 2026-12-07 (records D1 and D4, which the maintainer accepted with the port plan on 2026-12-05: "Accept
all"). Probe P6's table is added at M0 part 3, and the class F (1) report at M11. One proposal in Decision 3 awaits the
maintainer's confirmation: each module's f64 twin generated and committed with the module from M1a. As accepted, the
twins are generated at M12.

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
- **No f32 returns or constants:** `fn f(): f32` and `const K: f32` are refused
  (I/2026-11-15-f32-returns-consts-and-f16). An f32 result comes back as its bits in an `i64`, and an f32 constant is
  a typed global.
- **Silent conversions:** an f64 literal on the right of an f32 operand is read as its low 32 bits, and the compiler
  only warns (`x * 0.5` is 0). An f32 assigned or passed to an f64 copies its bits silently (`CLAUDE.md`, "The two
  tiers").
- **No generics over the precision:** generics refuse `f32` as a type argument
  (I/2026-12-02-generics-refuse-f32-type-argument, ledger L11), so one generic source cannot serve both precisions.
  The issue is open at 6.7.18.

**Where f32 may cost accuracy** (plan §3). State that 2.1.0 keeps in f32 takes a binary32 rounding at every step of a
session:
- long `stimulate_at` / `apply_decay` sessions and `DampedResponse` sessions, which plan §3 names. 2.1.0 already
  computes the decay factor's power in f64 and narrows only the result;
- the other stateful f32 updates that plan §6.1 lists as class T: `EnergyState::tick`'s Banister fitness and fatigue,
  each with an f32 `exp(−1/τ)` every tick (energy.rs:75–97), stress load accumulation (stress.rs:52), flow's
  accumulator (flow.rs:193), growth pressure's decay (growth.rs:136), `PreferenceBank::decay`'s
  `valence × (1 − rate)` (preference.rs:221) and belief's conviction, which every `reinforce` and `challenge` updates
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
     retire the vendored set once the pin moves (L1).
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
     and checks the rest.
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
   | a float result | its bits in an `i64`: `fn …(…): i64 {  # f32`; the caller binds `var r: f32 = …` | `fn …(…): f64 {` | `: f32` returns are refused (I/2026-11-15-f32-returns-consts-and-f16) |
   | a float literal | `f32_from(<decimal>)`, a typed `f32` local or global, or a generated bit pattern | `<decimal>` | an f64 literal on the right of an f32 is read as its low 32 bits |
   | a float constant | a typed global `var BHV_<NAME>: f32` in `src/constants.cyr` or a generated `<module>_data.cyr` | `BHV64_<NAME>`, f64 | `const K: f32` is refused |
   | a transcendental | the correctly rounded binary32 wrapper (`crf32.cyr`) | its binary64 twin | ADR 010 |
   | a name | `bhv_`, `Bhv`, `_bhv_`, float `BHV_` | `bhv64_`, `Bhv64`, `_bhv64_`, `BHV64_` | one global namespace; the last definition wins (D4) |
   | a crossing to f64 code | only through the math shims `_bhv_widen` / `_bhv_narrow`: Rust's `as f64` and `f64::from` are an exact widen, `as f32` a round-to-nearest narrow | the identities `_bhv64_widen` / `_bhv64_narrow` | an f32 copied into an f64 keeps its bits silently |

   A float literal, as `gen_f64.py` holds it (clarified 2026-12-07, M0 part 2b): a bare decimal may initialize, be
   assigned to or be passed for a typed f32, which the compiler rounds through binary64 as `f32_from` does; right of
   an operator, or returned by an `# f32` fn, it is `f32_from(<decimal>)`; a bit pattern is generated
   (`src/constants.cyr`), never a hex literal in a tier module or its suite.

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
     `owned.cyr` as they land (plan §4.1, M1a and M1b). This extends D4's shared list from names to files, as sharira's
     `SHARED` list does (`sharira/scripts/gen_f64.py:62`).
   - *(Added 2026-12-08, M0 part 3b bite 2.)* `gen_f64.py` never transforms a shared file, but every mode but `--file`
     holds the hand-written ones to its type-aware check and its closure rule, since the compiler types their code as it
     types a tier module's. The hand-written ones are every shared file except those a script generates or vendors:
     `constants.cyr`, `crmath_data.cyr`, `crmath.cyr` and, from M1b, `fmtf.cyr` and `ucd.cyr` (`GENERATED_SHARED`),
     and every `_data.cyr`. Three forms are accepted there, the math helpers' own: a value bound untyped in a fn (a
     module-level global given a float untyped is refused), a float's address into `load*` / `store*`, and a bit idiom
     into a float slot or returned as f32 bits. A bit idiom is a hex literal given whole; f32_from's result or a load of
     a float's address (`&x` of an f32 or f64, or an address led by a float pointer or array); a word fn's call; a chain
     whose last top-level operator is a bit operator or a shift and that holds one of these calls or a bit local; or a
     bit local or bit parameter. A hex literal inside a chain is none, as a mask or spliced in by `|` or `^`. The check
     finds these per file, to a fixpoint: a bit local is an untyped local every binding of which is a bit idiom, each
     judged once in source order; a bit parameter is an untyped parameter that every call of its fn in the file gives
     one, when no other file the check reads names the fn and no pointer to it is taken; a word fn returns only bit
     idioms, or at least one that is no lone hex literal. A declared integer, an untyped parameter that is no bit
     parameter, a decimal literal, any other fn's result, a load of any other address, a chain on no float's bits, a bit
     local later given an integer or whose address is taken, an f32 passed to store64 and an f64 passed to store32 are
     refused there; port-parity.md §14.10 lists the integers that still read as bit idioms.
   - A shared file's precision-free types and functions keep one name in both tiers (`BhvTime`, `bhv_time_now`,
     `_bhv_utf8_next`; ADR 014). Its f64-tier names are written by hand, not generated: `crf32.cyr`'s `_bhv64_cr_*`
     (ADR 010 Decision 2), `mathx.cyr`'s `_bhv64_*` helpers and `text.cyr`'s `_bhv64_text_fixed` (ADR 014).
   - `crmath.cyr`'s vendored `_bhv_km_*` internals are shared. A module reaches them only through `crf32.cyr`, and the
     transform refuses a `_bhv_km_` name in a module, as sharira's refuses `_shar_km_` (`sharira/scripts/gen_f64.py`,
     `FORBIDDEN`).
   - Generated data (`src/<module>_data.cyr`) is not transformed either, as in sharira (its `gen_f64.py` docstring):
     its generator writes what both tiers read, as `gen.py` writes `constants.cyr`'s `BHV_` / `BHV64_` pairs.
   - **A module's precision-free part is `src/<module>_shared.cyr`**, a shared file beside its `_data.cyr`: its
     enums, their codecs and names, and its integer constants, as jantu and sharira keep them (added 2026-12-07, M0
     part 2b). A tier module declares no `const`, `enum` or `#define`, and `gen_f64.py` refuses one: its twin would
     declare the `const` again, which cyrius 6.7.18 refuses (`const … is declared twice`), and enum members are
     defined once (D4).
   - **Every tier module, its `_shared.cyr` and its `_data.cyr` is listed in some `[lib…]` bundle** of `cyrius.cyml`
     (added 2026-12-07, M0 part 2b). `gen_f64.py --check` refuses one that no bundle lists, and `--build` compiles
     `[lib]`'s tier modules; one that only a bridge bundle takes is listed and not compiled until M10.
   - **A shared name that holds or takes f32 comes with its `_bhv64_` twin** (added 2026-12-07, M0 part 2b). The
     transform keeps a shared name that has no twin as it is, so in the f64 tier it would still hold or take f32;
     `gen_f64.py` refuses such a name in tier code (a global, a struct with an f32 field, a fn whose parameter or
     return is f32). M1b's `fmtf.cyr`, `json.cyr` and `text.cyr` give each f32 printer or reader a module calls as a
     `_bhv_` / `_bhv64_` pair, as ADR 014's `_bhv_text_fixed` / `_bhv64_text_fixed` already does.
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
8. **Bundles** (D5). 3.0.0's `[lib]`, the bridge-only bundles, `[lib.store]` and `[lib.full]` are the f32 tier. 3.1.0
   adds `[lib.f64]`, the f64 bridge-only bundles and `[lib.dual]`, which links both tiers in one program (plan §4.2;
   §7, M12).
   - The plan names no f64 counterpart of `[lib.store]` or `[lib.full]`, and ADR 013's `BhvStore` saves and loads
     typed values (a profile, an emotional state, …), which in `[lib.store]` are the f32 tier's. So 3.1.0 as planned
     gives an f64-tier consumer no store bundle and no full bundle. Whether it adds them, as sharira added
     `[lib.bio64]` beside `[lib.f64]` (sharira ADR 005, Decision 6), is open, and is settled at M12.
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
      ([roadmap](../development/roadmap.md), 3.1.0);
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
    which types each expression as 6.7.18 does, is what catches them (added 2026-12-07; the shared files' check added
    2026-12-08, M0 part 3b bite 2).
  - `f32_from(<decimal>)` rounds twice, decimal to f64 to f32. It misses the nearest f32 only when the decimal's f64
    is exactly an f32 midpoint (I/2026-11-12-no-f32-decimal-parse). None of the 123 distinct float literal texts in
    2.1.0's library code (2,289 literals) is such a decimal: `gen.py`'s self-check counts them on every run and stops
    if one appears (`rustsrc.double_rounding_literals`, M0 part 2a). sharira found none among the 406 float literals
    of its 1.2.0, counted as occurrences, not distinct texts (sharira's D9, 2026-12-02;
    I/2026-11-15-f32-returns-consts-and-f16, sharira's section).
  - bhava owns a source transform, a generated source tree and twice the bundles until generics take `f32` (L11).
    Retiring the transform also needs `: f32` returns (I/2026-11-15-f32-returns-consts-and-f16) and a constant or
    function chosen by the type argument (sharira's section of I/2026-12-02-generics-refuse-f32-type-argument).
  - Shared files are outside the transform, so their f64-tier pairs are written and reviewed by hand (Decision 5);
    their f64 rows, gated from M0 part 2a (Decision 3), check them.
  - The f32 tier keeps 2.1.0's f32 drift in its stateful sessions (mood, damping, energy, stress, flow, growth,
    preference and belief, among others), whatever P6 finds.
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
  - This ADR grows twice: P6's table at M0 part 3 and the class F (1) report at M11.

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
- **Generic functions over the precision.** Not possible at 6.7.18: generics refuse `f32`
  (I/2026-12-02-generics-refuse-f32-type-argument, open; L11). Revisit when generics take `f32`, `: f32` returns
  (I/2026-11-15-f32-returns-consts-and-f16) and a constant or function chosen by the type argument (sharira's section
  of I/2026-12-02-generics-refuse-f32-type-argument; bhava's float constants and transcendentals differ by tier) have
  all shipped at the pin. `gen_f64.py`, `src/f64/` and `tests/f64/` would then retire, with both tiers' rows
  unchanged.
- **Both tiers in one release** (sharira shipped both at once, as its 2.1.0). Not chosen: 3.0.0 would wait on M12,
  and its f64 `instinct` bridge on jantu 2.1.0 (D18), while the f32 tier alone carries 2.1.0's contract, which the
  consumers waiting first need (D16).

## What f32 costs: probe P6 (to be measured at M0 part 3)

P6 measures the f32 drift of long `stimulate_at` / `apply_decay` sessions and `DampedResponse` sessions against
binary64 (the reference model at M0 part 3, the f64 tier once M12 builds it), and the rhythm clocks, which narrow each
wave once per call and keep no f32 state between calls (plan §3; §5 step 9). The other stateful f32 updates of Context
(energy, stress, flow, growth, preference, belief and the rest of plan §6.1's class T) are candidates beyond plan §3's
three, chosen when P6 runs. It runs at M0 part 3, and its table is added here then. **No figure is recorded yet**, and
none of the decisions above depends on one: Decision 1 keeps 2.1.0's behavior whatever P6 finds.

At M0 part 3 no module of either tier exists, so P6 runs 2.1.0's formulas in the reference model at both precisions.
sharira's P6 worked that way at its M0 (Python and MPFR only, 2026-12-02) and was run again on the library once both
tiers existed (2026-12-05; `sharira/docs/adr/005-two-precision-tiers-f32-first.md`, "What f32 costs").
