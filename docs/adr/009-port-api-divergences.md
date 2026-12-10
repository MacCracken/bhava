# 009 — Where the Cyrius port differs from Rust 2.1.0

## Status: Accepted

**Date:** 2026-12-07, at M0 part 2; rows 31–34 added at M0 part 2a, the same day; rows 35 and 36, row 27's new text
and note, and the note on sibling tags added at M0 part 3b's sibling re-pin, 2026-12-09; probe P4's and P5's findings
added to rows 15 and 31 at M0 part 3b, bite 3, the same day. It records decisions the maintainer accepted with the port
plan on 2026-12-05 ("Accept all"; [ADR 008](008-cyrius-port-rust-spec-accuracy-reference.md)) and the rows ADRs
010–014 add. Three things await the maintainer's confirmation: the rule on tests and benches of items not carried
(Decision), and [ADR 013](013-storage-on-patra.md)'s two proposals beyond D8's text, no busy timeout and no in-memory
database, which rows 22 and 23 record.

## Context

[ADR 008](008-cyrius-port-rust-spec-accuracy-reference.md) freezes bhava 2.1.0 (tag `2.1.0`, `de03300`) as the
functional spec. It sits in `rust-old/`, it is read as text only, and there is no Rust 2.2. The port still cannot match
2.1.0 everywhere, for five reasons:

- **Shapes Cyrius 6.7.18 does not have** ([plan](../development/bhava-port-plan.md) §1.2). `fn f(): f32` and
  `const K: f32` are refused. Its sum types (`enum …: stack`: `lib/tagged.cyr`'s `Option`, `lib/result.cyr`'s
  `Result`) carry one word per variant, returned as a register pair or boxed, so a variant cannot hold several fields
  or an f32 or struct payload, and cannot be a struct field. There are no owned generic containers and no
  destructors. One global namespace lets the last duplicate definition win. Cargo features do not exist. Rust's
  integer parameters and fields are carried in i64, as the siblings carry them (sharira's ADR 002 row 8), so a
  `usize` at or past 2^63 has no value.
- **Spec behaviour that is unspecified or not reproducible.** intuition's tie order follows a `HashMap`'s random hash
  seed; nine `sort_by` calls compare a NaN key as `Equal` to everything, which is no order at all; `min`, `max` and
  `clamp` may return either zero where zeros of both signs meet; and `Utc::now()` panics on a clock before 1970.
- **2.1.0's own deferred fixes.** Its roadmap at tag `2.1.0` ("v3.0 — Deferred from the 2026-12 Audit") lists breaking
  changes a minor release could not make. D15 folds them into 3.0.
- **What bhava stands on has moved.** Each sibling it bridges to is now a Cyrius 2.x release, some with new types or a
  new precision. The stdlib is used at 6.7.18's pin (ADR 008): its bayan 1.11.1 reads JSON differently from
  serde_json 1.0.154, the version `rust-old/Cargo.lock` records, and its patra 1.16.6 is not SQLite.
- **A second precision.** 3.1.0's f64 tier (D1) has no 2.1.0 counterpart, so where it meets 2.x data it needs a rule
  of its own ([ADR 012](012-two-precision-tiers-f32-first.md)).

The plan's gates need each such difference written down before they run:
- surface parity passes an item only with an f32-tier counterpart or a row here, and it counts derives (plan §6.2);
- the Rust test ledger must account for all 1,487 tests (§6.2), and the bench record for all 170 benches (§0.1,
  §4.1);
- a failing golden row is a port defect, an upstream defect, or a spec defect that the port fixes "with an ADR 009
  row" (§6.1), and no class is ever widened to make a row pass;
- the determinism rows must exist before the parity gates run (§11).

sharira and jantu keep the same register (`sharira/docs/adr/002-port-api-divergences.md`,
`jantu/docs/adr/002-port-api-divergences.md`). This ADR follows their form.

## Decision

**Every intended difference from 2.1.0 is a numbered row in the register below; everything else matches 2.1.0.** Each
row says what 2.1.0 does, what the port does, why, and how the golden corpus still compares the function. Nothing is
exempted silently: a row that is not compared is not checked.

- The register has nine sections: API and types (rows 1–11 and 34), data and order (12–14, 32 and 33), text (15),
  time (16–18), JSON (19, 20 and 31), storage (21–23), bridges (24–27, 35 and 36), the f64 tier (28) and items not
  carried (29–30).
- Twenty rows are the plan's §4.3 list. Each was checked against `rust-old/src` at M0 and is given its sources. In
  §4.3's order they are rows 1, 2, 3, 4, 5, 16, 6, 12, 7, 13, 14, 19, 29, 11, 21, 10, 24, 25, 26 and 27. Most say
  more than §4.3 does where the source required it, and four corrected §4.3's first text (its rows 7, 16, 17 and 19
  have carried these corrections since 2026-12-07): `ValidationError` derives no serde, so it has
  no JSON (row 6); 2.1.0 uses no `EnvFilter` and installs no subscriber (row 10); mastishk 1.3.0's effect is already
  f64, so nothing is widened (row 24); and bhava's function is `trait_reliability`, which calls bodh's
  `cronbachs_alpha` (row 26). Plan §4.4's first closing sentence named only `BhavaError::Network` and the two
  deprecated functions (D7, D15) as dropped; it was corrected on 2026-12-07 to name `ArchetypeTemplate`'s reader
  (row 12, D15) and the `Debug` text (row 30, D13) too, and ADR 013's proposals, awaiting the maintainer's
  confirmation, to drop `open_in_memory` (row 23) and the 5 s busy timeout (row 22).
- Ten rows record what the plan and ADRs 010–014 decide elsewhere:
  - 8, `DecayCurve`, which §8 maps to a kind switch;
  - 9, D5's feature set, which fixes the shape of feature-gated types;
  - 15, the UTF-8 half of §1.2 row 8 (D6, D10; ADRs 011 and 014);
  - 17 and 18, the wall clock: the functions with no `_at` twin, and a clock before 1970 (ADR 014);
  - 20, the rest of §1.2 row 8's JSON gap: what bayan 1.11.1 refuses inside a member serde skips (ADR 011);
  - 22 and 23, the busy timeout and the in-memory database: ADR 013's proposals, which go beyond D8's text and await
    the maintainer's confirmation;
  - 28, the f64 tier's reading of 2.x float text (ADRs 011 and 012);
  - 30, the derives that D13 and §4.4 leave out, which surface parity counts.
- Four rows were added at M0 part 2a, each at the end of its section:
  - 31, how a number's text reads: the nearest value, not serde_json's default parse (ADR 011 Decisions 3 and 5,
    sharira's rule);
  - 32 and 33, the zero signs Rust leaves open in `min`, `max` and `clamp`, which `src/mathx.cyr` and probe P1 pin;
  - 34, the capacity product `saturating_mul(4)` in i64 (probe P1).
- At M0 part 3b's sibling re-pin (2026-12-09), when bhava moved to jantu 2.0.2, bodh 2.0.2, sangha 2.0.2, sharira
  2.1.2, jivanu 2.0.3, mastishk 2.0.2 and tanmatra 2.1.0:
  - two rows were added at the end of the bridges, each a sibling's own divergence that bhava's bridge inherits, both
    found by the sibling survey of 2026-12-08: 35, the order sangha sums its trimmed mean in (sangha's ADR-005 row
    9), and 36, jantu's `dominant_instinct` with a NaN priority (jantu's ADR 002 row 10);
  - row 27 now takes tanmatra 2.1.0's types, and a dated note keeps its first text: tanmatra 2.1.0 ships both, so no
    stand-in is written;
  - rows 11, 24, 25, 26 and 32 name the sibling tags of 2026-12-07 (sangha 2.0.1, mastishk 2.0.1, bodh 2.0.1, jantu
    2.0.1). Each item they cite is the same at the new tags, read there: `SNG_AGGREGATION_METHOD_*` (sangha's
    `src/collective.cyr:41–43`), `SngAdjacency` (`src/adjacency.cyr:25`) and its migration guide's bhava section;
    `MskBrainMoodEffect` (mastishk's `src/bridge.cyr:306`); `bdh_cronbachs_alpha` (bodh's
    `src/psychometrics.cyr:265`) and its guide's "Item matrices"; jantu's ADR 002 row 19. The rows keep their text.
- The determinism rows §11 asks for at M0 are 13, 14 and 19; rows 32 and 33 pin two more answers Rust leaves to the
  target. D7's `Network` is in row 5. D15's deprecated functions and aggregation method are rows 29 and 11. The
  `neuroscience` class F (3) boundary is row 24.

Rust paths in the register are under `rust-old/src/` unless they name another directory. `I/` is
`cyrius/docs/development/issues/`, and `Ln` is a row of the plan's upstream ledger (§10).

### Adding a row

- **A row is added when the port must differ from 2.1.0**, for one of these reasons:
  - a 2.1.0 shape that Cyrius cannot express;
  - **a spec defect found during the port**: a panic or an abort, a result that is unspecified or changes between
    runs, or a value that 2.1.0's own documentation or invariants (plan §6.2) rule out. The port does it right, and
    the row records what 2.1.0 does and what the port does instead (plan §0.1, §6.1);
  - a dependency that changed under bhava;
  - a stdlib behaviour at the pin that the Rust dependency did not have. If upstream has since fixed it, the row names
    that release and keeps the pin's behaviour until the pin moves (ADR 008).
- **What is not a row:**
  - a model-accuracy change (D15). 3.0 keeps 2.1.0's behaviour, and each change lands in 3.2.x with its own ADR and
    its own golden-row update;
  - [ADR 007](007-non-finite-input-policy.md)'s non-finite policy. Its NaN and ±inf outcomes are class A parity rows
    (plan §2);
  - Rust mechanics with no observable effect (plan §4.4), unless surface parity counts them (row 30).
- **Numbers are permanent.** This revision (2026-12-07, M0 part 2) numbered rows 1–30 by section, and rows 31–34
  took the next numbers at M0 part 2a. Code written the same day already cites this ADR: the comment on
  `_bhv_partial_cmp` in `src/mathx.cyr` names the NaN sorts "ADR 009 row 11", their number in plan §4.3, which is
  row 14 here; and probe P1 and the oracle cite "ADR 009" with no row for what are rows 32–34
  (`scripts/probes/p1_math.cyr`'s P1-02, P1-03 and P1-09; `scripts/oracle/gen.py`'s `rmin` and `rmax`). Those
  citations are brought to these numbers once the register is final. No golden row or ledger entry cites a row yet.
  From here a new row takes the next unused number and goes at the end of its section, so a section's numbers need
  not stay consecutive. Rows are never renumbered, reused or deleted. A row that events overtake (the pin moves,
  tanmatra ships) gets a dated note and keeps its number.
- **As-built notes.** When a module lands, its row's Cyrius cell gains *(As built, M<n> part <k>: …)* with the names,
  the signatures and the answers at the edges.
- **The maintainer first.** A row that moves results noticeably goes to the maintainer before it lands, and the
  decision is quoted in the row with its date.
- **Both tiers.** A row applies to the f32 tier (3.0.0) and the f64 tier (3.1.0) alike unless it says otherwise. A
  difference that only the f64 tier has gets its own row, in the f64-tier section.

### Citing a row

- **Cyrius source:** a comment at the divergent site, such as `# ADR 009 row 14: …`, as sharira's code and tests cite
  its ADR 002 rows.
- **Golden rows:** a row whose expected answer is not the spec's carries a note naming `ADR 009 row N`. The harness
  accepts a divergent answer only where a note names a row, as bodh's harness does
  (`bodh/docs/adr/0002-port-api-divergences.md` row 16).
- **Tooling:** `scripts/surface_parity.py` maps a Rust item with no counterpart to its row, and
  `scripts/rust_test_ledger.py` attributes to its row a Rust test that cannot port as written. Both are gated from M1
  (plan §6.2, §11).
- **`UPSTREAM(Ln)`** stays a separate marker: it names a stand-in and its ledger row (plan §10). A row here names the
  ledger row it waits on.
- **Consumers:** `docs/guides/migration-3.0.md` (M11) is drawn from this table.

### Items not carried: how the ledger and the bench record count them *(awaits the maintainer's confirmation)*

The plan says every Rust test is ported or folded into named golden rows, gated at 1,487 of 1,487 (D3, §6.2, M11),
and that every criterion bench gets a Cyrius twin, 170 of 170 (§0.1, §4.1, M11). Some tests and benches have as their
subject an item the port does not carry. The accepted decisions drop D7's `Network`, D15's deprecated
`apply_environment` and `apply_brain_state`, and §4.4's `Send` / `Sync` assertions; ADR 013 proposes to drop the 5 s
busy timeout as well, which D8's text does not decide. Such a test cannot be ported, and such a bench has nothing to
twin.

**This ADR proposes, as an application of D7, D13, D15 and §4.4, that a test or bench whose subject is an item the
port does not carry is accounted for in the test ledger and the bench record by the row that drops the item.** The
ledger and the bench table name the row, and the gate counts the entry as accounted for, never as ported. The rows
that drop an item are 5 (`Network`), 12 (`ArchetypeTemplate`'s reader), 29 (the deprecated functions) and 30
(`Debug`, `Hash`, `Send` / `Sync`), and, if the maintainer confirms ADR 013's proposals, 22 (the busy timeout) and 23
(`open_in_memory`). No test has `open_in_memory` as its subject: 15 of the 16 tests that open through it port onto
scratch files (row 23), and the 16th, `test_busy_timeout_set`, tests the timeout (row 22). As read at M0, the rule
covers seven tests and two benches: the four unit tests, two doc tests and two benches of row 29, and
`test_error_is_send_sync` (row 30). `test_busy_timeout_set` (row 22) falls under it only if
the maintainer also accepts ADR 013's decision to carry no timeout, so the two go to the maintainer together. With
both confirmed, the gates read 1,479 ported or folded + 8 attributed = 1,487, and 168 twins + 2 attributed = 170.
If the timeout decision is not accepted, row 22 changes with the maintainer's decision and the test is accounted for
under it.

**The maintainer has not accepted this rule.** Plan §6.2 states it as a proposed amendment beside the gates, and D3,
§4.1 and §7's M11 row point to it; until it is confirmed, those gates cannot pass as the plan words them, and nothing
here counts as an acceptance.

### Left to a milestone

The rows leave these choices to the part that builds them. Each closes with an As-built note in its row.
- **Row 5:** whether `Storage` takes `Network`'s place in the code order, or `Network`'s number stays unused (M1a,
  `error.cyr`).
- **Row 7:** what a function does with an integer that is no member, which Rust cannot pass (M2, the first functions
  that take an enum).
- **Row 8:** the form of the `DecayCurve` kind switch (M1a, `curves.cyr`).
- **Row 10:** `BHAVA_LOG`'s grammar (M1a, `logging.cyr`).
- **Row 11:** what an integer that is no `BHV_AGGREGATION_*` member gives (M10).
- **Row 14:** where NaN keys go, one rule for every site (M1b, `owned.cyr`, before the first module that sorts).
- **Row 15:** whether ill-formed bytes in a text parameter are refused or read as `String::from_utf8_lossy` reads them
  (M1b, ADR 014). The readers' side is settled: the whole document is checked, and a raw control byte is refused
  (ADR 011 Decision 5).
- **Row 16:** how subtraction behaves near the i64 limits, which `BhvTime` can reach and chrono cannot (M1b's
  range-edge sweep, ADR 014). The sweep starts from chrono's own refusal order, which `rfc3339_ref.py`'s `sub`
  models: the days' part alone must fit `TimeDelta::try_days`, then the sum must fit `TimeDelta`'s bounds, so some
  differences inside the bounds are refused (*added 2026-12-07 at M0 part 2c*). Also whether a leap second after a
  second other than :59, which chrono's type can hold and `BhvTime` cannot (ADR 014, Time 1), gets a row.
- **Row 17:** whether each of the five functions gets an `_at` form (M4 for `ai` and `monitor`, M5 for `appraisal`).
- **Row 21:** the code an over-length id returns, ids holding a NUL byte, and whether a list skips or reports a row it
  cannot read or decode (M9, ADR 013).
- **Row 26:** whether `trait_reliability`'s Cyrius form takes rows or the flat matrix (M10).
- **Row 27:** the JSON codec of tanmatra's `TmTimeContext` and `TmSimulationClock`, which tanmatra 2.1.0 does not
  ship and the two serde round-trip tests need (M10; *added 2026-12-09*).
- **Candidate rows found at M0**, each decided when its module lands:
  - **Integer parameters outside their Rust type.** 2.1.0's `usize`, `u8` and `u32` parameters arrive in the port as
    i64, which can be negative and cannot hold a `usize` at or past 2^63: the stores' `new(capacity)`,
    `top_preferences(n)` and `bottom_preferences(n)`, `strongest_beliefs(n)`, `recall_congruent(…, top_n)`,
    `load_snapshots(id, limit)`, sociology's counts (`dunbar_layer`, `social_proof_weight`, `shapley_values`, …) and
    `ActiveWindow::new(start_hour: u8, end_hour: u8, …)`. sharira and jantu saturate such a value into the Rust
    type's range (sharira's ADR 002 row 8, jantu's row 7); bodh refuses it with an error code (bodh's ADR 0002 row
    8). One rule for every site is chosen with the first function that takes a count, M3's `new(capacity)`
    (mood/history.rs:54, mood/memory.rs:67), and recorded as a row. `test_load_snapshots_huge_limit`
    (storage.rs:642–650) passes `usize::MAX`, which 2.1.0 itself saturates to `i64::MAX` before SQLite sees it
    (storage.rs:309); it ports under that rule at M9. Row 34 is the capacity product, and the next candidate is the
    JSON side.
  - **Integers outside i64.** The pin's bayan refuses the whole document for any integer outside i64, wherever it
    appears ("integer is out of range for i64", `lib/bayan.cyr:6423`). serde_json 1.0.154 reads one into a `usize` up
    to 2^64 − 1 and skips it in an unknown member. For a float field it casts a `u64` once, the nearest value, but a
    negative below `i64::MIN` becomes `-(u as f64)`, which an f32 field narrows again, and an integer past a `u64`
    keeps the digits a `u64` holds and is scaled by a power of ten, which is not correctly rounded (`de.rs:509–528`,
    `:714–738`; ADR 011 Decision 5). bhava's pre-pass rewrites such an integer as sharira's `_shar_json_lift` does
    (`sharira/src/json.cyr:414–429`), so a float field reads the nearest value (row 31) and an unknown member skips
    it, as serde does. What stays open is a `usize` field above
    `i64::MAX`, which 2.x writes as it is. The serde types' `usize` fields are the five capacity-bounded stores'
    capacities, which `max(1)` leaves unbounded above (e.g. mood/history.rs:55, belief.rs:260); `MonitorSummary`'s
    four counts (monitor.rs:234–237, public fields); and `ValidationRules`' `max_layer_length` and `min_layer_length`
    (archetype.rs:257, :259, public `Option<usize>`, which a caller can set to `usize::MAX`). M1b decides whether the
    reader takes such a value, with the writer writing it back unsigned, or a row records the refusal with
    `BHV_ERR_DESERIALIZE`. bayan 1.11.2 reads such integers (`JTAG_UINT` for 2^63 to 2^64 − 1, `JTAG_FLOAT` beyond),
    unused until the pin moves; plan §10 lists it among the gaps that join L7 or get ledger rows of their own when
    `json.cyr` lands at M1b (ADR 011 Decision 5). Any other number that the pin reads differently from
    serde_json and ADR 011 does not close gets a row the same way.
  - **`sociology::clustering_coefficient`** (sociology.rs:243–244) sorts its edge pairs with `sort_unstable_by_key`
    and keeps one of each pair's duplicate listings. Which listing's weight survives is unspecified. sangha's
    `add_edge` refuses a non-finite weight (`sangha/rust-old/src/network.rs:141`) and bhava ignores the error, so
    whether the edge exists can depend on that choice (M10).

### The register

#### API and types

| # | Rust 2.1.0 | Cyrius 3.0.0 (f32 tier; 3.1.0's f64 tier alike unless stated) | Why | Golden comparison |
|---|---|---|---|---|
| 1 | f32 parameters, fields and returns, with f64 islands (actr, curves, rhythm, circadian, the decay half-life, the f64 sides of the bridges to f64 siblings, and smaller sites in belief, intuition, types.rs and zodiac; ADR 012, Context). The transcendentals are std float methods on the host's libm, glibc on Linux: 13 f32 calls (`exp`, `ln`, `powf`) and 15 f64 calls (`exp`, `ln`, `powf`, `sin`, `cos`), which [ADR 010](010-correct-rounding-at-both-precisions.md)'s Context lists by site. Every f64 site outside actr.rs and curves.rs ends in `as f32` | the same types. A function returns an f32 as its bits in an `i64` (`# f32` on the signature line), and the caller binds it with `var r: f32 = bhv_…(…)`. f32 constants are typed globals. The f64 islands stay f64. Every transcendental is correctly rounded at the precision it runs in: kimiya 2.0.2's binary64 set (2.0.1's until M0 part 3b's sibling re-pin, 2026-12-09), copied from kimiya's tag by `scripts/vendor_crmath.py` (bhava's copy of sharira 2.1.1's) as `_bhv_km_cr_exp` / `_ln` / `_pow` / `_sin` / `_cos` (`src/crmath.cyr`) and called only through `src/crf32.cyr`'s `_bhv64_cr_exp` / `_log` / `_pow` / `_sin` / `_cos`, and sharira 2.1.1's narrowing to `_bhv_cr_expf` / `_logf` / `_powf` with the midpoint tie-break (ADR 010 Decisions 2 and 3, `UPSTREAM(L1)`; ganita 1.3.0 ships such a tier upstream, unused until the pin moves, L1). So results equal 2.1.0's except where glibc misrounds, in the last bit and downstream of it. **3.1.0:** `bhv64_*`, f64 throughout. `scripts/gen_f64.py` generates its module files from the f32 tier's; the shared files of ADR 012 Decision 5 (plan §4.1) hold precision-free code or both tiers' pairs and are never transformed (D1; ADR 012 Decisions 3 and 5) | Cyrius refuses `fn f(): f32` and `const K: f32` (plan §1.2; I/2026-11-15-f32-returns-consts-and-f16, open at 6.7.18). Accuracy is the reference (ADR 008, D1), so the port takes the correctly rounded value, not one libm's bits; glibc 2.44 misrounded `f32::ln` on 5 of sharira's 532 class C rows (sharira's `docs/development/port-parity.md` §5, 2026-12-02). The last-bit differences get no row of their own: the formula and operation order are 2.1.0's, and only glibc's rounding of them differs (ADR 010) | each tier against its own reference, classes A–T; classes B and C at 0 ulp against MPFR at the precision the operation runs in, binary64 for an f64 island in either tier. 2.1.0's bits as `libm_model.py` models glibc are class F (1): the largest error per row family and every discrete flip, never gated, reported into ADR 012 at M11 |
| 2 | methods, `new`, `impl Default`, preset constructors | free functions `bhv_<type>_<method>(p, …)` taking a pointer; `bhv_<type>_new(out, …)`; `bhv_<type>_default(out)` (D4, plan §8) | one global namespace, where the last duplicate definition wins (D4); structs are caller-owned and passed by pointer (plan §8) | per function, by its class |
| 3 | `Vec`, `VecDeque` and `String` fields | owned record arrays and rings with name arenas (`owned.cyr`), with fallible growth (`BHV_ERR_OUT_OF_MEMORY`); `bhv_<type>_drop` and `bhv_<type>_clone` (D13, D14; sharira ADR 007) | no owned generic containers and no destructors; a failed allocation must return a code, not abort | element-wise; text as bytes, class A |
| 4 | `Option` fields and returns | a presence flag, a −1 sentinel, or presence plus an out-pointer (plan §8) | Cyrius 6.7.18's `Option` (`lib/tagged.cyr`, `enum Option: stack`) carries one word per variant, returned as a register pair or boxed: it cannot be a struct field, and cannot hold an f32 or a struct (the pinned `lib/tagged.cyr:88` and `lib/result.cyr:56`; plan §1.2 row 5) | presence, class A; the value by its class |
| 5 | `Result<T, BhavaError>`. `BhavaError` (error.rs) has 9 variants, `UnknownTrait` to `Storage`, with thiserror's text. One of them, `Network(#[from] reqwest::Error)`, exists only with the `ai` feature (error.rs:28–30). `ValidationError` (archetype.rs:285) has its own `Display` (:302) | a value-form `Result` carrying `BHV_ERR_*` codes, append-only: `BhavaError`'s variants in order, then `ValidationError`'s, then `OUT_OF_MEMORY`, `DESERIALIZE` and `BUFFER_TOO_SMALL`. A `BhvError` record holds the code, the payload texts and the f32, and its Display text is 2.1.0's byte for byte. **`Network` is not carried** (D7) | `lib/result.cyr`'s `Result` carries one word per variant, so the payload texts and the f32 go in a record; a small-struct `Result` payload is read as an address (I/2026-11-08-small-struct-result-payload-read-as-address, L14). `Network` is never produced: reqwest appears nowhere in `src/` except error.rs:30, and 2.1.0's roadmap scheduled the variant's removal together with reqwest | the code per variant, class A; the Display text, class A, which error.rs's tests check |
| 6 | data enums: `DisplayRule` (display_rules.rs:26), `RegulationStrategy` (regulation.rs:22), `ActionTendency` (mood/prompt.rs:56) and `ValidationError` | a kind plus fields. The first three keep serde's externally tagged JSON. `ValidationError` derives no serde, so it has no JSON in 2.1.0 or here; its Display text is kept | a sum type's variant carries one word (row 4), so a variant with several fields becomes a kind-plus-fields record (plan §1.2 row 5). Inline data-carrying variants are a cyrius proposal, not a feature (`cyrius/docs/development/proposals/2026-12-02-data-carrying-enum-variants.md`, proposed) | class A |
| 7 | 36 public enums. 32 are `#[non_exhaustive]`; `TraitLevel`, `CosmicArchetype`, `IdentityLayer` and `ValidationError` are exhaustive | integer `BHV_*` members, append-only and never renumbered, shared by both tiers; every `switch` keeps a `_ =>` arm (D4, D15, plan §8) | unit enums map to integer members (plan §8). 2.1.0's roadmap wanted `#[non_exhaustive]` on those four, and append-only members give it | class A |
| 8 | `pub trait DecayCurve` (curves.rs:13) with one method, `decay_factor(&self, elapsed: f64) -> f64`, implemented by `ExponentialDecay` alone (:98). No bhava function takes a `DecayCurve` | not a Cyrius `trait`: the decay factor is `ExponentialDecay`'s function, behind the kind switch that plan §8 names | a vtable for one implementor, which bhava never calls through, buys nothing. `BhvStore` (row 21) is the trait bhava dispatches through | the decay factor, class C |
| 9 | 17 Cargo features (`rust-old/Cargo.toml`) select the items that exist and the fields of feature-gated types. `zodiac::ManifestedProfile` (zodiac.rs:764) carries 12 of its 14 fields only under `mood`, `traits` and `archetype` (:768–802), so a build without them writes and reads a smaller document | Cargo features do not exist. `[lib]` is 2.1.0 with `traits`, `mood`, `archetype`, `sentiment`, `presets` and `ai` all on, and each bridge feature is its own bridge-only bundle (D5). Every gated type has its full shape, so a document from a 2.x build without `mood` or `archetype` is refused for its missing fields (`BHV_ERR_DESERIALIZE`), as 2.1.0 with its default features refuses it | `[features]` selects only optional dependencies (plan §1.2 row 9); with chrono and reqwest gone, the core features add no dependency, and DCE drops what a consumer never calls (D5) | the gated types' JSON in their full shape, class A; reader rows with a reduced 2.x document, class A on the refusal |
| 10 | the `tracing` feature: 268 `#[instrument]` spans and 5 events (aesthetic.rs:235, monitor.rs:215, preference.rs:175, storage.rs:43 and :58). bhava installs no subscriber and reads no filter: the consumer's subscriber decides what is recorded | sakshi 2.5.10 + `lib/log.cyr` under `#ifdef BHV_TRACING` (`-D BHV_TRACING`), compiled out by default. The level comes from `BHAVA_LOG`'s level names, spans go through a level-gated `_bhv_span`, and event names are 2.1.0's span names (D12) | the `tracing` crate has no Cyrius counterpart, and sakshi 2.5.10's `span_enter` checks no level. sakshi 2.6.0 adds `sakshi_span_enter_at` upstream, unused until the pin moves (L6) | `BHAVA_LOG` parsing rows, class A |
| 11 | `sociology::wisdom_of_crowds(estimates, method: &str)` (sociology.rs:406) takes `"median"` and `"trimmed"`, and the mean for anything else, so a misspelt method silently gives the mean | a `BHV_AGGREGATION_*` member (D15), passed to sangha 2.0.1 as its `SNG_AGGREGATION_METHOD_*` | 2.1.0's roadmap: "typos silently compute the mean" | class A |
| 34 | `ActivationStore`'s link bound is `capacity.saturating_mul(4)` on a `usize` capacity, when a document is read (actr.rs:111) and when `strengthen_link` adds a link (:196). It saturates at 2^64 − 1 | the capacity is an i64, and the product saturates at `i64::MAX`, as the stdlib's saturating multiply does (the pinned `lib/overflow.cyr`, `_sat_mul_i64`). The two bounds are equal for every capacity below 2^61 | an i64 holds no 2^64 − 1, and a plain `*` wraps to the low 64 bits (probe P1-09: 2^62 · 4 gives 0) | class A rows at capacities whose product stays below `i64::MAX`, 1 and 2^61 − 1 among them. From 2^61 the bounds differ, but both are at least 2^63 − 1 links, which no link array reaches (each link holds an f64 at least, so that many would not fit in a 64-bit address space), so truncation and eviction answer alike. A capacity above `i64::MAX` is the candidate on integers outside i64 |

#### Data and order

| # | Rust 2.1.0 | Cyrius 3.0.0 (f32 tier; 3.1.0's f64 tier alike unless stated) | Why | Golden comparison |
|---|---|---|---|---|
| 12 | `&'static str` tables: trait descriptions, presets, archetype templates, sentiment keywords, zodiac. `ArchetypeTemplate` (archetype.rs:320–328) derives `Deserialize` over `&'static str` fields, so it can be read only from `'static` input | generated static data in `<module>_data.cyr` (plan §5 step 6). `ArchetypeTemplate` keeps its JSON writer and has no reader (D15) | 2.1.0's roadmap listed the `'static` reader as a breaking fix for 3.0; a template is library data, not a document | the tables and the template's JSON text, class A. 2.1.0 tests only the writer (archetype.rs:881) |
| 13 | `synthesize_intuition` (intuition.rs:332) gathers signals by tag in a `HashMap` (:342) and builds its results in the map's iteration order (:426). Its stable sort by strength (:493) keeps that order among equal strengths, so the order of tied signals follows the map's random hash seed and changes between runs | an insertion-ordered array. A tag keeps the place where it was first inserted (activation, then salience, micro-expression, affective, perception and aesthetic signals, each in entry order), so tied signals come out in that order (D14) | an order that changes between runs cannot be a golden row; `hashmap.cyr`'s seeded order changes between runs too (D14) | class A, with ties built into the rows |
| 14 | nine stable `sort_by` calls compare with `partial_cmp(…).unwrap_or(Equal)`: actr.rs:239, belief.rs:416, intuition.rs:445 and :493, preference.rs:241 and :256, reasoning.rs:102, salience.rs:170, zodiac.rs:1433. A NaN key then compares `Equal` to everything, which is no total order, so the result is unspecified, and since Rust 1.81 `sort_by` may panic on it (mood/memory.rs:171) | one stable merge sort over index arrays (`_bhv_sort_stable` in `owned.cyr`, `UPSTREAM(L5)`), with each comparator transcribed and one specified place for NaN keys at every site (D14). At five of the sites a guard keeps NaN out before the sort: actr's `a >= threshold` filter (actr.rs:236), preference's `> 0.0` and `< 0.0` filters (preference.rs:238, :253), and intuition's `accept_strength` (intuition.rs:308) and `clamp_or` (:468). Each module's part records whether NaN can reach the other four | the stdlib has only an unstable sort (I/2026-11-11-no-stable-sort), and an unspecified order cannot be a golden row | without a NaN key the comparator is consistent, and a stable sort then has exactly one answer, so those rows are 2.1.0's order, class A; rows with NaN at every position, class A against the specified order |
| 32 | `max` and `min`, f32 and f64, when the operands are +0 and −0. Rust 1.100 leaves the answer open: "If the inputs compare equal (such as for the case of +0.0 and -0.0), either input may be returned non-deterministically" (std's `f32::max`, quoted with the rest of its contract at `_bhv_max` in `src/mathx.cyr`). rustc's lowering differs by target and by whether an operand is a constant (jantu's ADR 002 row 19) | the second operand, on every target and in both tiers: `_bhv_max` / `_bhv_min` and their `_bhv64_` twins (`src/mathx.cyr`, `UPSTREAM(L16)`), jantu 2.0.1's rule (its ADR 002 row 19, audit X5), which sharira's `_shar_max` answers too. The pinned stdlib's `f64_max` / `f64_min` give the same answer today (probe P1-02); whatever L16 brings must pass this row's class A math rows | an answer Rust leaves open, and that differs by target, cannot be a golden row, so the port fixes one: the family's | the math rows, class A, at both precisions: `max(+0, −0)` and `min(+0, −0)` give −0, and `max(−0, +0)` and `min(−0, +0)` give +0 (probe P1-02; the oracle's `rmin` / `rmax`). A module row that meets such a tie follows the rule |
| 33 | `clamp`, f32 and f64, and 2.1.0's `clamp_or` / `clamp_or_f64` (types.rs:277, :289), which call it, when self and the bounds mix zeros of both signs. Rust's documentation leaves the sign of a zero result open when the three inputs hold zeros of both signs (`_bhv_clamp` in `src/mathx.cyr` carries the contract). core's source makes two comparisons, `if self < min { self = min }; if self > max { self = max }` | core's two comparisons in core's order, on every target and in both tiers: `_bhv_clamp`, `_bhv_clamp_or` and their `_bhv64_` twins (`src/mathx.cyr`, `UPSTREAM(L16)`). A zero self that neither comparison replaces comes back as it is, its sign kept: `clamp(−0, +0, 1)` is −0. The pinned stdlib's `f64_clamp` gives the same answer (probe P1-03) | as row 32: an answer Rust leaves open cannot be a golden row, and the source's own comparisons give one | the math rows, class A, at both precisions: `clamp(−0, +0, 1)` gives −0 and `clamp(+0, −0, 1)` gives +0 (probe P1-03), and `clamp_or` the same. A module row that meets such a zero follows the rule |

#### Text

| # | Rust 2.1.0 | Cyrius 3.0.0 (f32 tier; 3.1.0's f64 tier alike unless stated) | Why | Golden comparison |
|---|---|---|---|---|
| 15 | text is UTF-8 by type: `&str` and `String` parameters and fields (sentiment text, names, tags, Markdown profiles) cannot hold ill-formed bytes, and `chars()` / `char_indices` (sentiment.rs:189, :588; archetype.rs:154, :168) decode only well-formed text. The store decodes with `serde_json::from_str` over a `&str` (storage.rs:54–55), so no document it reads holds an ill-formed byte. A consumer that drives the derives through `serde_json::from_slice` or `from_reader` hands serde_json raw bytes: a string it reads must be UTF-8, but one inside a member it skips is not checked (`SliceRead::ignore_str`, `read.rs:625–645`; `IoRead::ignore_str`, :352–370), so such a document is read. serde_json 1.0.154 refuses a raw control byte (U+0000–U+001F) in any string, read or skipped (on `from_str`'s path, `StrRead` delegates to `SliceRead`: `read.rs:561` read, :641 skipped) | a text is bytes and a length, so ill-formed bytes can arrive. `_bhv_utf8_next` (`src/text.cyr`, transcribed from sharira's `_shar_utf8_next`, `sharira/src/error.cyr:175`) decodes what `str::from_utf8` accepts, and reports −1 and the maximal subpart's length for an overlong form, a surrogate, a value past U+10FFFF or a truncated sequence. bayan 1.11.1 copies a string's bytes unchecked except `"` and `\` (`_jp_parse_string_a`, the pinned `lib/bayan.cyr:6221`; probe P4-02.13–.15 and .17–.21, port-parity.md §14.11), so every reader first checks the whole document by Rust's rules and refuses with `BHV_ERR_DESERIALIZE`, inside an unknown member too, where `from_slice` would read it. Its pre-pass refuses a raw control byte in any string, as serde_json does, so that byte is no divergence (ADR 011 Decision 5). Whether a text parameter's ill-formed bytes are refused (bijli's ADR 0002 row 38) or read as `String::from_utf8_lossy` reads them (mastishk's ADR 002 row 16) is decided at M1b and recorded here (D10; ADR 014, Text 3) | for a text parameter, Rust's types rule this input out, so 2.1.0 defines no answer. For a document, the readers take the reading of 2.1.0's own reader, the store's `from_str`, under which no ill-formed byte arrives anywhere (ADR 011 Decision 5). The stdlib's `_uc_decode_utf8` (`lib/unicode/_decode.cyr:91`) is private and accepts overlong forms, surrogates, values past U+10FFFF and lead bytes F5 to F7, and gives one U+FFFD for each byte of a truncated sequence (L3; P5-03, `port-parity.md` §14.12). bayan 1.11.2 refuses invalid UTF-8 and raw control bytes in strings upstream (`bayan/CHANGELOG.md`, 1.11.2), unused until the pin moves: L7 names the UTF-8 half, and the control bytes join it or get a ledger row of their own when `json.cyr` lands at M1b (ADR 011 Decision 5) | reader rows over ill-formed UTF-8 (in a string the reader takes, in a key, inside an unknown member) and over raw control bytes (read and skipped), class A on the refusal; text-parameter rows as ADR 014 sets them at M1b, each naming this row |

#### Time

| # | Rust 2.1.0 | Cyrius 3.0.0 (f32 tier; 3.1.0's f64 tier alike unless stated) | Why | Golden comparison |
|---|---|---|---|---|
| 16 | `chrono::DateTime<Utc>` (chrono 0.4.45, locked by `rust-old/Cargo.lock`) in six fields of five serde structs: `EmotionalState.last_updated` (mood/types.rs:275), `MoodSnapshot.timestamp` (mood/history.rs:15), `Belief.formed_at` and `.last_updated` (belief.rs:140, :142), `PreferenceEntry.last_exposure` (preference.rs:28), `BiorhythmSet.epoch` (rhythm.rs:203). chrono's serde writes RFC 3339 (`write_rfc3339(…, SecondsFormat::AutoSi, true)`, `chrono-0.4.45/src/datetime/serde.rs:45`) and reads it relaxed (`DateTime<FixedOffset>::from_str`, `format/parse.rs:585–596`, calling `parse_rfc3339_relaxed` at `:607–646`, then `with_timezone(&Utc)`; *citation corrected 2026-12-07 at M0 part 2c*), for years −262,143 to 262,142 (`naive/date/mod.rs:2446–2451`). `now - then` keeps chrono's leap-second rule (`naive/time/mod.rs:741–766`), and `num_microseconds` / `num_milliseconds` truncate toward zero (`time_delta.rs:311–377`). `Utc::now()` is the wall clock | `BhvTime { secs: i64, nanos: i64 }` (the layout of selah's `src/history.cyr`), with chrono 0.4.45's RFC 3339 writer and relaxed reader transcribed from selah's `src/rfc3339.cyr`, plus the UTC range check after the offset that selah leaves out (ADR 014, Time 2; *added 2026-12-07 at M0 part 2c*). Civil dates use Hinnant's algorithms, valid for every year; hour, minute, second and `ordinal0` come from a Euclidean split; `TimeDelta`'s truncation is transcribed; the wall clock is `bhv_time_now()` (row 18) (D9; ADR 014, Time 1–5). `BhvTime` can hold instants outside chrono's years: the reader refuses them as chrono does, and the writer prints any year with its sign | the pinned `lib/chrono.cyr` keeps one i64 of epoch nanoseconds, which overflows about 2262 (`lib/chrono.cyr:511`), gets dates before 1970 wrong (I/2026-11-09-chrono-dates-before-1970-silently-wrong) and writes no fraction or offset (I/2026-11-14-chrono-rfc3339-has-no-fraction-or-offset); both are open at 6.7.18 (L2). 2.1.0's roadmap listed replacing chrono as a breaking 3.0 change. 2.1.0 cannot represent a time outside chrono's range, so it defines no answer for one | RFC 3339 text both ways and the fields (hour, minute, second, `ordinal0`, `timestamp`, the µs and ms differences), class A, with dates before 1970, fractions, offsets and leap seconds. Every `_at` function carries golden rows; a function that reads the wall clock carries none and is tested by structure (ADR 014, Time 6; row 17). selah's `tests/golden/rfc3339.tsv`, chrono 0.4.45's output recorded while selah still ran Rust, is only a non-gating cross-check of `rfc3339_ref.py`, read from selah's checkout and reported unverified when absent; no Rust is built or run (ADR 008) |
| 17 | five public functions read `Utc::now()` once per stimulus, through `EmotionalState::stimulate` (mood/types.rs:353–354) or `apply_trigger` (:414–415), and have no `_at` twin: `ai::apply_sentiment_feedback` (ai.rs:103; `stimulate` at :112), `ai::feedback_from_outcome` (ai.rs:171; `apply_trigger` at :173–176), `appraisal::apply_appraisal` (appraisal.rs:236; `stimulate` at :240), `SentimentMonitor::apply_to_mood` (monitor.rs:126; `stimulate` at :133) and `SentimentMonitor::feed_and_apply` (monitor.rs:101; `apply_to_mood` at :104). Their results depend on the wall clock | the same five read `bhv_time_now()` through `bhv_emotional_state_stimulate` / `_apply_trigger`, once per stimulus, as 2.1.0 does. Whether an `_at` form is added for each, a new function recorded here, is decided when its module lands: `ai` and `monitor` at M4, `appraisal` at M5 (ADR 014, Time 6). The constructors `new`, `with_baseline` and `Default` (mood/types.rs:289, :301, :496) read the clock too and have no twin; they keep 2.1.0's behaviour, and ADR 014 tests them by structure | a golden row needs a fixed time, and 2.1.0 gives these functions no time parameter. The first text of D9 ("equal its `_at` twin"), of ADR 008 and of plan §2 assumed every wall-clock path had a twin; only `stimulate` and `apply_trigger` have one (ADR 014, Context) | none for the forms that read the clock; ADR 014 Time 6's structural test instead, which plan D9 points to. Each is called between clock reads `t0` and `t1`, on a state with a positive, non-NaN half-life (+∞ included: `set_decay_half_life` accepts it, mood/types.rs:308 and :312–318, and `apply_decay` still sets `last_updated`, :333–346) whose `last_updated` is at least 1 µs before `t0`. Only the last clock read is visible afterwards. So at a half-life of +∞ the test checks that `last_updated` lies in [`t0`, `t1`] and that the state equals the sequence of `stimulate_at` calls (`apply_trigger_at` for `feedback_from_outcome`) run at that `last_updated` on a second copy; at a finite half-life it checks the bracket alone; and the one clock read per stimulus is checked in review. Their arithmetic is covered by the golden rows of `stimulate_at` and `apply_trigger_at`, and by any `_at` form added |
| 18 | `Utc::now()` is `SystemTime::now().duration_since(UNIX_EPOCH).expect("system time before Unix epoch")` (`chrono-0.4.45/src/offset/utc.rs:97`). With the realtime clock before 1970, every wall-clock function panics: `EmotionalState::new`, `with_baseline` and `Default` (mood/types.rs:289, :301, :496), `stimulate` (:354), `apply_trigger` (:415), and the five functions of row 17 whenever they stimulate (`feedback_from_outcome` with `Neutral` never does, ai.rs:177; the other four stimulate once per emotion they keep, so not at all when the analysis finds none or the filters of `apply_appraisal` and `apply_to_mood` drop every one, appraisal.rs:239, monitor.rs:130–132) | `bhv_time_now()` reads the stdlib's `clock_epoch_ns()` (the pinned `lib/chrono.cyr:190`; on Linux, CLOCK_REALTIME's `tv_sec` · 10⁹ + `tv_nsec`, :209–210) and splits it by Euclidean division, so a clock before 1970 gives a valid `BhvTime` (`nanos` in [0, 10⁹)), and the function goes on at that time (ADR 014, Time 5). selah calls the same function but splits by truncation (`ns / 1000000000`, `ns % 1000000000`, `selah/src/annotate.cyr:346–348`), which before 1970 gives a negative `nanos`; bhava does not copy it | 2.1.0 aborts instead of defining a result, and bhava's library code has no abort path (plan §5 step 2). A pre-1970 instant is valid for `BhvTime`, for chrono's RFC 3339 text and for Hinnant's civil dates, all of which the port carries | none for the clock read itself: a test cannot set the system clock. The split from epoch nanoseconds to `BhvTime` gets class A rows over negative counts. The panic has no counterpart |

#### JSON

| # | Rust 2.1.0 | Cyrius 3.0.0 (f32 tier; 3.1.0's f64 tier alike unless stated) | Why | Golden comparison |
|---|---|---|---|---|
| 19 | `PersonalityProfile` reads its traits as a `HashMap<TraitKind, TraitLevel>` (`trait_array_serde`, traits/profile.rs:21–29), so a repeated key keeps its last value. serde's derive skips an unknown member unread (serde_json 1.0.154's `ignore_value`, `de.rs:1102`), so a repeated unknown member, or a repeated key anywhere inside one, is read; a repeated known field is refused ("duplicate field"). sangha ADR 005 row 14 and bodh ADR 0002 row 16 read serde and serde_json 1.0.154 this way | bayan 1.11.1 refuses a repeated key in any object, comparing keys decoded (the pinned `lib/bayan.cyr`, "Duplicate object keys (1.11.1)", :4935; the refusal at :6629), so such a document is refused with `BHV_ERR_DESERIALIZE` (D6; ADR 011 Decision 5) | the pin's bayan has no other mode. bayan 1.11.2 adds `JSON_OPT_KEEP_DUPLICATES` upstream, unused until the pin moves (L7, ADR 008). Keeping the last of a repeated key before bayan reads the text would mean tracking every object's keys at every depth: a second JSON parser, not a byte rewrite like ADR 011's pre-pass, and ADR 011 rejects a bhava-owned parser. No document 2.1.0 writes has a repeated key: it writes each kind once, in `TraitKind::ALL` order (traits/profile.rs:14–19) | reader rows with a repeated `TraitKind` key, a repeated unknown member and a repeated key inside one: class A on the refusal, each naming this row. A repeated known field refuses in both, class A |
| 20 | inside a member that serde's derive skips, serde_json 1.0.154 walks nesting with no depth limit (`ignore_value`, `de.rs:1102`) and takes a `\uXXXX` escape unchecked (`ignore_escape`, `read.rs:1076–1099`), so a document nested past 128 levels, or holding a lone surrogate escape there, is read. In a member it reads, it refuses past 127 levels (`remaining_depth: 128`, `de.rs:63`; refused on reaching 0, `:1372–1387`) and refuses a lone surrogate (`read.rs:964`, `:1010`). sangha ADR 005 row 14 and bodh ADR 0002 row 16 read it this way | bayan 1.11.1 parses the whole document. It refuses nesting past 128 levels anywhere (`_JP_MAX_DEPTH`, `lib/bayan.cyr:6134`, checked at :6510) and a lone surrogate escape in any string (`_jp_parse_string_a`, :6290–6313), so the document is refused with `BHV_ERR_DESERIALIZE` (D6). In a member the reader takes, the 127 / 128 difference cannot show: no bhava type nests near that depth, so a deeper value is the wrong shape and refuses in both, as row 19's repeated field does | the pin's bayan has no other mode. bayan 1.11.2 adds a caller-set depth cap, clamped to `JSON_MAX_DEPTH_CEILING` (4,096), unused until the pin moves; plan §10 lists it among the gaps that join L7 or get ledger rows of their own when `json.cyr` lands at M1b (ADR 011 Decision 5). Even then nesting past 4,096 stays refused, and so does a lone surrogate escape in an unread member ("no option skips a member's contents", bayan's archived issue 2026-11-09), so this row outlives the pin move in part. No document 2.1.0 writes is nested that deep or holds a lone surrogate | reader rows with each case inside an unknown member: class A on the refusal, each naming this row. The same cases in a member the reader takes refuse in both, class A |
| 31 | every number is read through serde_json 1.0.154's default parse, since `float_roundtrip` is off (`rust-old/Cargo.toml`). A decimal's digits are gathered into a `u64` significand, converted `as f64` and scaled by a power of ten: one multiply or divide by the `POW10` entry for its exponent, or below 10^−308 a division by 1e308 first (`f64_from_parts`, serde_json's `de.rs:638–672`; the table, :1306–1339). Digits past the `u64` are dropped, in the fraction (`parse_decimal_overflow`, :834–853) or, in the integer part, by raising the exponent (`parse_long_integer`, :714–738). That is the nearest binary64 while the significand fits 53 bits and the power of ten is exact (to 10^22); past either it can round twice and miss. An f32 field narrows that f64 `as f32` (serde_core 1.0.229's `visit_f64`, `de/impls.rs:451–453`). An integer's text that fits a `u64` or `i64` reaches a float field by one `as`, which is already the nearest value; a negative one below `i64::MIN` becomes `-(u as f64)` (`de.rs:509–528`), which an f32 field narrows again. At binary64's edge the verdicts differ too: 2.1.0 refuses `1.7976931348623158e308` ("number out of range"), whose nearest binary64 is `f64::MAX`, and reads `1.79769313486231581e308` as `f64::MAX`, though its nearest value overflows | the nearest binary32 of the text for an f32 field and the nearest binary64 for an f64 field: sharira's rule (`sharira/docs/adr/004-serde-compatible-json-and-debug.md`, Decision 3), on bayan 1.11.1's `bayan_f64_parse`, correctly rounded once the pre-pass has rewritten a long exponent (sharira's `_shar_json_big_exp`; ADR 011, Context), with the binary32 midpoint correction of sharira's `_shar_jr_num` (ADR 011 Decisions 3 and 5). The f64 tier reads every float field as binary64 (row 28). Every text 2.x or serde_json writes for an f32 field, its shortest binary32 digits or the widened f64 text of secureyeoman's rewritten rows, reads to the same binary32 both ways, the port's through its midpoint step. serde_json's own `7.038531e-26` (binary32 0x15AE43FD) has a binary32 midpoint as its nearest binary64, so the nearest binary64 narrowed once reads 0x15AE43FE, where 2.1.0's 7038531 ÷ 1e32 reads 0x15AE43FD (serde_json's test_roundtrip_f32; probe P4-01.23). P4's exhaustive scratch run read every positive finite nonzero binary32's text as sharira 2.1.2's copy of selah's serde_json printer writes it, the negatives following by symmetry (port-parity.md §14.11; measured, not pinned). It found this text and its negative the only ones narrowing misreads, and none that 2.1.0 misreads. For an f64 field (the f64 islands, in both tiers) the two differ wherever serde_json's parse misses, and that includes some of its own long output: ADR 011's `0.09501499143222059`, the shortest text of the binary64 `0x3FB852E708D4C378`, reads in 2.1.0 one ulp off, as `0x3FB852E708D4C379`. The port reads the nearest binary64, so every text serde_json writes reads back to the value it was written from. Only texts serde_json misreads differ, and there the port is right and 2.1.0 differs. A number whose nearest value overflows is refused, and one that does not is read, whatever serde_json's parse gives (ADR 011 Decision 3) | accuracy is the reference (ADR 008): the port takes the value a text denotes, not one parser's approximation of it, as it takes the correctly rounded transcendental over glibc's (row 1). sharira reads its 1.x documents the same way | reader rows, class A against the nearest value of each text (`mpfr_ref.py`'s `from_decimal`, at 24 bits for an f32 field and 53 for an f64 one): 2.x's own texts and secureyeoman's widened ones, and texts serde_json misreads (a significand past 2^53, a power of ten past 10^22, digits past a `u64`, a negative integer below `i64::MIN` in an f32 field, an f64 field's 17-digit shortest text, and the two texts at binary64's edge above), each of the last naming this row; and serde_json's `±7.038531e-26`, which 2.1.0 reads to ±0x15AE43FD and the nearest binary64 narrowed once to ±0x15AE43FE (P4-01.23–.24), so the port's midpoint step must read ±0x15AE43FD. The writer rows are ADR 011's, unchanged |

#### Storage

| # | Rust 2.1.0 | Cyrius 3.0.0 (f32 tier; 3.1.0's f64 tier alike unless stated) | Why | Golden comparison |
|---|---|---|---|---|
| 21 | `SqliteStore` (storage.rs:70–72) on rusqlite 0.43 with bundled C SQLite (`rust-old/Cargo.toml:72`), behind `BhavaStore` (store.rs:19, 14 methods). `load_*` return `Option<T>`: a missing row, a database error and an undecodable row are all `None` (`load_json`, storage.rs:107–128). `list_profile_ids` and `load_snapshots` return a `Vec`, empty on a database error, and skip a row whose read fails (:225 silently, :335 logged); `load_snapshots` also skips a row that fails to decode. Ids of any length are stored (`id TEXT PRIMARY KEY`, :130–167). A save is `INSERT OR REPLACE`, and `append_snapshot` allocates `seq` in one `INSERT … SELECT` (:288–305). The store holds one rusqlite `Connection`, which is `Send` and not `Sync` (rusqlite 0.43.0, the version `rust-old/Cargo.lock` records: `src/lib.rs:367–373`, :1289–1291). A failure is `BhavaError::Storage` carrying rusqlite's or serde_json's message | `trait BhvStore` (`src/store.cyr`, `[lib]`) with the 14 members, each returning a `BHV_ERR_*` code, writing through out-pointers and callable through `dyn BhvStore`; `BhvPatraStore` on patra 1.16.6 (`src/patra_store.cyr`, `[lib.store]`, feature `store`, `[deps.patra]` at tag 1.16.6). A load answers found, not found (success with the presence flag clear), `BHV_ERR_STORAGE` or `BHV_ERR_DESERIALIZE`, and the two lists return a code. Every member that takes an id refuses one over 255 bytes before any patra call (`UPSTREAM(L9)`). A save is DELETE + INSERT in one transaction, and the snapshot `seq` is computed in code inside the append's transaction. A handle belongs to one thread, and each thread opens its own: this is how 2.1.0's "document `SqliteStore: !Sync`" lands. The text after `storage error: ` describes the patra failure. Old `.db` files migrate once through `scripts/migrate_sqlite_v2.py` and `bhv_patra_store_import`; an id over 255 bytes is reported, not imported (D8, ADR 013) | no Cyrius SQLite binding exists (D8). patra 1.16.6 stores a `STR` in a 256-byte slot, 255 bytes and a NUL (the pinned `lib/patra.cyr:60`), and since patra 1.13.6 refuses a longer value on every write path with `PATRA_ERR_ROWSZ` (`_exec_insert` :6907–6916, `tbl_update` :5280–5286, `_patra_insert_row_impl` :9987). An over-length query literal is not refused: a `WHERE` probe hashes its 255-byte prefix and `where_eval` compares the whole literal, so `=` matches nothing, and `patra_insert_row_or_ignore` probes with the prefix (:9884), so a long id can match a different stored id. patra 1.17.0 refuses such a literal upstream, unused until the pin moves (L9). A `WHERE` on `TEXT` never matches (:3736–3738), so ids are `STR`. patra has no `PRIMARY KEY`, `REPLACE`, `INSERT … SELECT` or `COALESCE` (:2683–2725, :3137). Inside its own transaction a handle skips the statement mutex (`_stmt_lock`, :8254–8259), and the transaction's `flock` belongs to its own descriptor, so a handle shared between threads is unprotected; patra's connection-per-thread model rules out sharing one even between readers (:8608–8614). 2.1.0's roadmap asked for `Result<Option<T>>` and for `!Sync` to be documented | class A throughout: round trips for every stored type; found, not-found, `BHV_ERR_STORAGE` and `BHV_ERR_DESERIALIZE` rows; refused ids over 255 bytes for every member that takes an id; a migration from a 2.x `.db` fixture. The concurrent-append test, which opens a file already, ports with one store per thread. If the maintainer confirms ADR 013's decision 9 (rows 22 and 23, both proposals), 15 of the 16 tests that open through `open_in_memory` port onto scratch files (row 23), and the 16th, `test_busy_timeout_set`, is row 22's; otherwise they follow the maintainer's decision |
| 22 | `SqliteStore::open` and `open_in_memory` set `busy_timeout` to 5 s (`BUSY_TIMEOUT`, storage.rs:23; `from_connection`, :99–105). A statement that finds the database locked retries for up to 5 s; then a save, delete or append fails with `BhavaError::Storage`, and a load answers `None` and a list an empty `Vec` or one without the row it could not read, as row 21 describes (storage.rs:117–127, :213–221, :310–335). `test_busy_timeout_set` (:632) reads `PRAGMA busy_timeout` and expects 5000 | *Proposed by ADR 013 (decision 9), beyond D8's text, awaiting the maintainer's confirmation.* No timeout. A `BhvPatraStore` statement on a locked file waits as long as the lock is held. Its loads and lists (`SELECT`s) and its saves and appends (inside `patra_begin`) wait for the `flock` alone, without patra's process-wide statement mutex. A write statement outside a transaction (`delete_profile`'s, the table creation on open and the importer's writes, unless M9 runs them in one) waits holding the mutex, so every other call in the process that takes it, on any patra file, `patra_prepare` included, waits with it (ADR 013). bhava adds no timeout of its own (ADR 013 decision 9 and Alternatives) | patra 1.16.6's statements lock with `flock` and no `LOCK_NB` (`patra_lock_ex` / `patra_lock_sh`, the pinned `lib/patra.cyr:265–267`; `_db_lock_ex` :8006; `_db_lock_sh` :8061; `patra_begin` :8087). A write statement outside a transaction takes the statement mutex first, and `SELECT`s and `patra_begin` take none (the lock-order comment, :8227–8247; `patra_query`, :8615–8617); nothing retries or times out. Only `patra_open` tries a non-blocking lock (:6393), and when it is held skips recovery instead of failing. patra 1.17.0 is the same: its `src/lib.cyr:392` is its only `LOCK_NB`. A bhava-side timeout cannot bound patra's blocking call safely: a `LOCK_NB` probe on a second descriptor leaves a window before patra's own lock, and a lock bhava kept would block patra's descriptor, since a `flock` belongs to the open file description; a probe on patra's own descriptor has no window for a save, but relies on a private helper and undocumented lock internals and can deadlock against the statement mutex (ADR 013, Alternatives) | none: there is nothing to compare. If the maintainer accepts this proposal and the rule on items not carried, the test ledger attributes `test_busy_timeout_set` (storage.rs:632) to this row; both await confirmation. The concurrent-append test still ports, and it shows that contended writers wait rather than fail |
| 23 | `SqliteStore::open_in_memory()` (storage.rs:94), public and documented as "useful for testing", opens a database that lives only in memory, through rusqlite's `Connection::open_in_memory`. 16 of the 17 storage tests open their store through it (`test_store`, :442) | *Proposed by ADR 013 (decision 9), beyond D8's text, awaiting the maintainer's confirmation.* Not carried. Opening a `BhvPatraStore` takes a path; a caller that wants a throwaway store opens a scratch file and removes it afterwards, and the ported tests do the same (ADR 013 decision 9) | patra 1.16.6 opens a database only through `patra_open(path)`, which opens or creates a file (the pinned `lib/patra.cyr:6312`). It has no in-memory database, and patra 1.17.0 adds none: its `src/lib.cyr:306` is still its only open | none for the function: surface parity maps `open_in_memory` to this row. 15 of the 16 tests that use it port onto scratch files and compare as row 21 sets out; the 16th, `test_busy_timeout_set`, is row 22's |

#### Bridges

| # | Rust 2.1.0 | Cyrius 3.0.0 (f32 tier; 3.1.0's f64 tier alike unless stated) | Why | Golden comparison |
|---|---|---|---|---|
| 24 | `neuroscience` on mastishk 1.3.0 (`rust-old/Cargo.lock`). `mood_from_brain` (:76), `stress_from_brain` (:119), `energy_from_brain` (:155), `flow_from_brain` (:195), `growth_from_brain` (:230), `regulation_from_brain` (:258), `salience_from_brain` (:273) and `brain_adjusted` (:348) read `mastishk::bridge::BrainMoodEffect`: 28 f64 fields (mastishk's `rust-old/src/bridge.rs:287`) that 1.3.0 computes from its f32 state, parameters and `dt` (mastishk ADR 005). bhava computes in f64 and narrows `as f32` (neuroscience.rs:78, :121–123, :168–169, :205, :233, :260, :275). It widens nothing: the effect is f64 already | mastishk 2.0.1's `MskBrainMoodEffect` (mastishk's `src/bridge.cyr:306` at tag 2.0.1): the same 28 f64 fields, computed from an f64 state. bhava's own arithmetic is 2.1.0's, unchanged; the f32 tier narrows where 2.1.0 does, and the f64 tier has no crossing. The effect's values change, so the results differ from 2.1.0's by design | mastishk 2.0 keeps its state in f64 (mastishk ADR 005, "f64 everywhere"), bhava builds on the Cyrius release, and no f32 mastishk 2.x exists to call | given an effect, bhava's arithmetic in each tier, class B. Class F (3) runs the same brain states through a Python model of mastishk 1.3.0's f32 path, which bhava writes from mastishk's `rust-old/` (1.3.0), and compares 2.0.1's results: measured at M10, every discrete flip listed, nothing gated. mastishk ADR 005 describes a `gen.py --f32` model, but mastishk's `scripts/oracle/gen.py` takes only `--write`, `--check` and `--digests` (:9027–9028) |
| 25 | `sociology`'s `hatfield_mood_delta`, `mood_propagation` and `contagion_threshold` (sociology.rs:78, :169, :198) pass a `&[Vec<(usize, f64)>]` adjacency to sangha 1.1.0; `clustering_coefficient` (:229) builds a `SocialNetwork` from one | sangha 2.0.1's `SngAdjacency`, built and dropped per call or kept by the caller (sangha `docs/guides/migration-2.0.md`, "bhava: the sociology feature, call by call") | sangha 2.0.1 takes an `SngAdjacency`, not nested slices | class B |
| 26 | `psychology::trait_reliability(items: &[Vec<f32>])` (psychology.rs:289) passes its items to bodh 1.1.0's `cronbachs_alpha`, which refuses items of different lengths; 2.1.0 then answers 0.0 | bodh 2.0.1's `bdh_cronbachs_alpha(items, k, n)` takes one flat row-major f32 matrix (bodh `src/psychometrics.cyr:265`), which cannot hold ragged items. Where bhava's input can hold them, bhava refuses them itself and answers 2.1.0's 0.0 | bodh's 2.0 shape (bodh `docs/guides/migration-2.0.md`, "Item matrices") | class A on the refusal; alpha by its class |
| 27 | `atomic_time` takes tanmatra 1.2.1's `tanmatra::bridge::TimeContext` (tanmatra at tag `1.2.1`, `src/bridge.rs:321`), built from a `SimulationClock` (:240). Both are textually unchanged in tanmatra's `rust-old/` (1.3.0), at `src/bridge.rs:357` and :276 | tanmatra 2.1.0's `TmTimeContext` and `TmSimulationClock` (tanmatra's `src/clock.cyr` at tag 2.1.0, its ADR 0008), transcribed from its 1.3.0 oracle's text, which tanmatra diffed as identical to tag 1.2.1's: a struct whose `kind` is an append-only `TmTimeContextKind` member, with the union of the variants' fields (a field its kind lacks is +0.0), and Rust's method names under the `Tm` prefix (`TmTimeContext_effective_elapsed_s`, `TmSimulationClock_set_multiplier`, …). No stand-in (D11, L8). tanmatra ships no JSON codec for them, so the two serde round-trip tests (atomic_time.rs:361–375) need bhava's own (M10). *(2026-12-09, the sibling re-pin: the first text planned tanmatra 2.1's types once released and, until then, a local `BhvTimeContext` stand-in transcribed from tag 1.2.1's lines under `UPSTREAM(L8)`. tanmatra 2.1.0 (2026-12-08) ships both and bhava pins it, so no stand-in is written. Probe P12 calls each of the twelve items of the two types that atomic_time.rs names, `port-parity.md` §14.6; its gate holds the printed values, and that each item stays called holds by review.)* | a Cyrius enum cannot carry its variants' fields, so tanmatra 2.1.0 ports the Rust enum as a struct plus a kind (its ADR 0008, decision 1), and ships the two types as no exchange type (decision 3). tanmatra 2.0.2 had neither type, and its roadmap then waited on bhava (`tanmatra/docs/development/roadmap.md:75` at 2.0.2) | class B |
| 35 | `sociology::wisdom_of_crowds(estimates, "trimmed")` (sociology.rs:406–413) calls sangha 1.1.0's `wisdom_of_crowds` with `AggregationMethod::TrimmedMean` (sangha's `rust-old/src/collective.rs:293–307`, the same text at tag 1.1.0). For n ≥ 10 two `select_nth_unstable_by(…, f64::total_cmp)` calls move the ⌊n/10⌋ least values to the front and the ⌊n/10⌋ greatest of the rest to the back, and `mean` (`src/math.rs:98`) sums what lies between with `iter().sum()` and divides by its count (where that sum overflows, it sums each value divided by the count instead). The terms are added in the order the selection leaves them, which core's implementation chooses and the selection's contract does not fix. For n < 10 it is the plain mean, summed in index order | sangha 2.0.2's `sng_wisdom_of_crowds` with `SNG_AGGREGATION_METHOD_TRIMMED_MEAN` (sangha's `src/collective.cyr:672`) keeps the same values and sums them in ascending total order (sangha's ADR-005 row 9). bhava's bridge takes its answer as it is (M10). For n < 10 both give the plain mean in index order | a dependency that changed under bhava: sangha's port fixes an order its Rust left to core's selection algorithm. Float addition is not associative, so the two sums, and the mean, can differ in their last bits; the kept values are the same. Found by the sibling survey of 2026-12-08 | class B against the reference's mean of the kept values summed in ascending total order, each such row naming this row. The reference does not model core's selection, so 2.1.0's own bits are not compared; where every order gives the same sum (small integers, for example), they are the same |
| 36 | `compat::instinct_layer_score` (compat.rs:229–233) takes jantu 1.2.0's `dominant_instinct` (jantu's `src/instinct.rs:264–270` at tag 1.2.0) and returns its priority through `clamp_or(…, 0.0, 1.0, 0.0)`. `dominant_instinct` is `max_by` over `partial_cmp(…).unwrap_or(Equal)`, and `max_by` keeps the later element unless the earlier compares greater, so on a NaN comparison it keeps the later one. A NaN priority therefore wins or loses by its place: it replaces the running pick it follows, and the next element replaces it. `priority` is a public field, and a NaN weight in a custom `PriorityWeights` gives a NaN priority. So `[0.8, NaN]` scores 0.0 (the NaN, through `clamp_or`) and `[0.9, NaN, 0.1]` scores 0.1 | jantu 2.0.2's `jnt_dominant_instinct` (jantu's `src/instinct.cyr:310`) ranks a NaN priority below every number and equal to another NaN, and keeps `max_by`'s later-wins rule otherwise (jantu's ADR 002 row 10, its D11). bhava's bridge takes its answer (M10): `[0.8, NaN]` scores 0.8 and `[0.9, NaN, 0.1]` 0.9; an all-NaN slice gives the last, which `clamp_or` maps to 0.0, as in 2.1.0. jantu returns the instinct's index, not the instinct (its ADR 002 row 5) | a dependency that changed under bhava: jantu's port fixes a result that depended on a NaN's place in the input. Found by the sibling survey of 2026-12-08 | class A rows with a NaN priority at each position, against jantu's rule, each naming this row. Without a NaN priority the two agree (the last of the highest), class A as 2.1.0 |

#### f64 tier (3.1.0)

| # | Rust 2.1.0 | Cyrius 3.1.0 (f64 tier only) | Why | Golden comparison |
|---|---|---|---|---|
| 28 | 2.1.0 has no f64 tier. Outside its f64 islands every float field is f32, for example `MoodVector`'s six (mood/types.rs:53–60). serde_json 1.0.154 writes each as the shortest digits that round-trip the binary32 (`serialize_f32`, through zmij 1.0.23) and reads it back by parsing to f64 and narrowing `as f32`, since `float_roundtrip` is off (`rust-old/Cargo.toml`). The only f64 view 2.1.0 gives of such a value is the f32 widened (`f64::from`, as psychology.rs:80–81 does), so a stored `0.1` stands for 0.100000001490116119384765625 | `bhv64_<type>_from_json` reads every number's text, from 2.x and f32-tier documents alike, as the binary64 nearest that text, not as the binary32 widened: a 2.x `0.1` loads as binary64 0.1 (`0x3FB999999999999A`). It writes f64 text in `fmtf.cyr`'s f64 serde_json form, with the f32 tier's shapes and names; a value whose shortest f64 text is longer than 2.x's text for its binary32 rounding (most computed values) prints with more digits than 2.x writes, and 2.x reads that text through its own parse, serde_json's f64 narrowed `as f32` (row 31); a value read from 2.x writes its own text back (the binary64 0.1 writes `0.1`). The f64-island fields, such as `decay_half_life_secs` (mood/types.rs:273), read and write the same text in both tiers (ADR 011 Decision 6; ADR 012 Decision 2). The f32 tier writes 2.x text as 2.x does and reads numbers as row 31 sets out (ADR 011) | accuracy is the reference (ADR 008). The f64 tier evaluates each formula at binary64 with the document's decimal as its input, and the text keeps no record of having come from an f32, so widening the binary32 would carry its rounding error into the tier. sharira's f64 tier reads 1.x documents the same way (sharira ADR 002 row 13; D6) | f64-tier reader rows over 2.x and f32-tier documents, class A against the binary64 nearest each text (`mpfr_ref.py` at 53 bits); f64-tier writer rows, class A against the f64 serde_json model. The f32 tier's rows are unchanged (ADR 011) |

#### Not carried

| # | Rust 2.1.0 | Cyrius 3.0.0 (f32 tier; 3.1.0's f64 tier alike unless stated) | Why | Golden comparison |
|---|---|---|---|---|
| 29 | `environment::apply_environment` (environment.rs:660) and `neuroscience::apply_brain_state` (neuroscience.rs:398), both `#[deprecated]`. They multiply the stored rates in place, so repeated calls compound | not carried. `environment_adjusted` (environment.rs:607) and `brain_adjusted` (neuroscience.rs:348) are ported (D15) | 2.1.0 deprecated both, and its roadmap scheduled their removal | none. Under the rule on items not carried (awaiting the maintainer's confirmation), the ledger and the bench record attribute to this row the four unit tests that call them (environment.rs:882 and :933, neuroscience.rs:586 and :632), their two doc examples (environment.rs:641, neuroscience.rs:379) and two benches (`rust-old/benches/benchmarks.rs:1690` and `:1801`). What the two `…_matches_adjusted_once` tests check of the `_adjusted` functions ports with those functions |
| 30 | derives with no function counterpart: `Debug` (126 `#[derive]` attributes in library code: 124 on public types and two on private ones, `PersonalitySensitivity` and `EffectiveThresholds`; none of the seven private wire structs derives it) and `Hash` (29). error.rs's `test_error_is_send_sync` (:125) asserts `Send` and `Sync` | not carried. JSON is the text form (D13); nothing in the port hashes, since intuition's map becomes an insertion-ordered array (D14) and the profile's map is read by a hand-written codec into its fixed array (D6, ADR 001); Cyrius has no `Send` or `Sync`. `Clone` and `Copy` become `_clone` or a struct copy, and `PartialEq` becomes `_eq` (D13, plan §4.4) | no consumer reads `{:?}` text (D13); hash and thread-safety markers are Rust mechanics (plan §4.4) | none. Surface parity maps each such derive to this row, and the ledger attributes `test_error_is_send_sync` here, under the rule on items not carried (awaiting the maintainer's confirmation) |

## Consequences

- **Positive**
  - Every difference is named together with how it is still compared, so no row is exempted silently, and surface
    parity and the test ledger can close with nothing unaccounted for once the rule on items not carried is confirmed.
  - 2.1.0's own deferred breaking fixes land in 3.0 (rows 5, 7, 11, 12, 16, 21 and 29), as D15 planned.
  - intuition's tie order and the NaN sorts become the same on every run and on all three targets (rows 13 and 14),
    and so do the zero signs of `min`, `max` and `clamp` (rows 32 and 33). A clock before 1970 gives a time instead of
    a panic (row 18).
  - Every number text reads as the value it denotes (row 31), so the f64 islands' text, which 2.1.0 does not always
    read back to the value it wrote, round-trips exactly.
  - Consumers get one migration list: `docs/guides/migration-3.0.md` (M11) is drawn from this table.
- **Negative**
  - The 3.0 API differs from 2.x in shape: free functions, codes, out-pointers, owned arrays with `_drop`, and
    bits-in-an-`i64` returns (rows 1–5). agnosai meets it at M2, and secureyeoman when it ports (D19).
  - At the pin, a few documents that serde_json reads are refused: a repeated `TraitKind` key or a repeated key in or
    as an unknown member (row 19), and nesting past 128 levels or a lone surrogate escape inside an unknown member
    (row 20). No document 2.1.0 writes contains one. A document from a 2.x build without `mood` or `archetype` is
    refused as well (row 9), as 2.1.0's default build refuses it. M1b settles whether a `usize` above `i64::MAX`,
    which 2.x does write, joins them (the candidate on integers outside i64). Whatever the pin, a document with
    ill-formed UTF-8 inside an unknown member is refused too (row 15): serde_json reads one through `from_slice` or
    `from_reader`, though no `&str`, and so not 2.1.0's store, can hold it.
  - A number text that serde_json's default parse misreads loads as its nearest value, not as 2.1.0 loads it (row
    31). For an f32 field no text 2.x writes is among them; for an f64-island field some 17-digit texts are, so a
    2.x value re-read by 3.0 can differ in its last bit from the same text re-read by 2.x. At binary64's edge a text
    2.1.0 refuses can read here, and the reverse; serde_json writes neither.
  - `neuroscience` results differ from 2.1.0's by design (row 24). Class F (3) measures by how much; nothing gates it.
  - Two bridges inherit a sibling's 2.x answer (*added 2026-12-09*): `wisdom_of_crowds(…, "trimmed")` can differ from
    2.1.0 in its last bits (row 35), and `instinct_layer_score` can differ where a NaN priority comes after the last
    of the highest priorities (row 36).
  - Besides `Network` and the two deprecated functions, 3.0 drops `ArchetypeTemplate`'s reader (row 12) and the
    `Debug` text (row 30). If the maintainer confirms ADR 013's proposals, it drops `open_in_memory` (row 23) and the
    5 s busy timeout as well, and a contended store waits instead of failing (row 22).
  - The five functions of row 17 have no golden rows, only ADR 014's structural test, unless an `_at` form is added.
  - The "1,487 of 1,487" ledger and the "170 of 170" bench twins (plan §4.1, §7) include tests and benches of items
    the port drops. They count as accounted for only if the maintainer confirms the rule on items not carried, and
    `test_busy_timeout_set` only if ADR 013's timeout proposal is confirmed as well; until then those gates cannot pass
    as the plan words them.
- **Neutral**
  - Rows gain As-built notes as modules land, and new rows through M12, each at the end of its section with the next
    unused number. The f64 tier shares the register and has its own section.
  - Rows 1, 10, 15, 19 and 20, and the candidate on integers outside i64, carry stand-ins or refusals that wait on the
    pin. ganita 1.3.0 (an opt-in correctly rounded tier, which would replace row 1's vendored set), bayan 1.11.2
    (`JSON_OPT_KEEP_DUPLICATES`, strict strings, a caller-set depth cap, integers past i64) and sakshi 2.6.0
    (`sakshi_span_enter_at`) are released upstream but not vendored by 6.7.18 (plan §10: L1, L6, and L7 for the
    duplicate keys and invalid UTF-8; the other bayan items join L7 or get ledger rows of their own at M1b, ADR 011
    Decision 5). When the pin moves, each row gets a dated note, and the JSON rows may then answer as serde does; row
    20 keeps nesting past 4,096 and a lone surrogate inside an unread member. patra 1.17.0 refuses a long query
    literal itself (L9), so row 21's length check would then duplicate it; the 255-byte limit stays. The row numbers
    stay.
  - Rows 32–34 change no answer 2.1.0 specifies: they fix answers Rust leaves open, and a bound no array reaches. Rows
    32 and 33 stay when L16's stand-ins go: their class A math rows check whatever replaces them, and the pinned
    stdlib's f64 functions already answer the same way.
  - Row 1's `i64` return becomes a typed return if Cyrius accepts `: f32` returns
    (I/2026-11-15-f32-returns-consts-and-f16, open at 6.7.18). Typed forms would then be added beside the `i64` ones.
  - Row 27 moves from the stand-in to tanmatra's own types when tanmatra 2.1 ships (L8). *(2026-12-09: done at the
    sibling re-pin, which pins tanmatra 2.1.0; no stand-in is written, and the types' JSON is bhava's to write at
    M10.)*

## Alternatives considered

- **Mirror Rust's shapes literally**: a `Vec` of pointers to allocated structs, `String` errors, an `Option` record.
  Rejected: each fights the language (plan §1.2), as sharira's and jantu's ADR 002 found.
- **Leave differences undocumented and exempt their rows.** Rejected: a row that is not compared is not checked, and
  surface parity would fail.
- **Reproduce 2.1.0's orders.** intuition through `hashmap.cyr`: rejected (D14), because its seeded order changes
  between runs, so no golden row could pin it. The NaN sorts as Rust's sort happens to leave them: rejected (D14),
  because Rust specifies no order there and may panic instead.
- **Give serde's answers for repeated keys now.** Through bayan 1.11.2's `JSON_OPT_KEEP_DUPLICATES`: rejected by the
  maintainer's pin rule (ADR 008). By bhava's own handling before bayan reads the text: rejected, because keeping the
  last of a repeated key means tracking every object's keys at every depth, which is a second JSON parser rather than
  a byte rewrite like ADR 011's pre-pass, and ADR 011 rejects a bhava-owned parser.
- **Read numbers as serde_json's default parse does** (one `as f64`, one scaling by a power of ten). Rejected: it is
  not correctly rounded and misreads some of serde_json's own f64 text (row 31), and accuracy is the reference (ADR
  008), as for the transcendentals (row 1).
- **Carry `Network` and the deprecated functions for source compatibility.** Rejected (D7, D15): `Network` is never
  produced, the two functions compound, and 2.1.0 scheduled all three for removal at the next major release.
- **Treat model-accuracy fixes as spec defects and fold them in** (ACT-R's `ln(1/(1−d))` term, the circadian trough).
  Rejected (D15): 3.0 must match 2.1.0 for parity to prove the port, so each fix lands in 3.2.x with its own ADR.
