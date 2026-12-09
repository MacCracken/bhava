# 010 — Correct rounding at both precisions

## Status: Accepted

**Date:** 2026-12-07, at M0 part 2. It records D1's accuracy rule and the primitives behind it, which the maintainer
accepted with the port plan on 2026-12-05 ("Accept all"; [ADR 008](008-cyrius-port-rust-spec-accuracy-reference.md)).

## Context

[ADR 008](008-cyrius-port-rust-spec-accuracy-reference.md) makes accuracy the reference: a golden value is the spec's
formula, in the spec's operation order, evaluated with every operation and every transcendental correctly rounded at
its precision (MPFR). D1 ([plan](../development/bhava-port-plan.md) §0.2) carries that into both tiers: "Every
operation and transcendental is correctly rounded to the precision it runs in." Parity classes B (arithmetic) and C
(transcendental) compare at 0 ulp (plan §6.1). The port's primitives must therefore return exactly those bits, on
x86_64 ELF, x86_64 PE and aarch64 alike.

**What 2.1.0 calls.** Its library code calls std's float methods, which go to the host's libm: glibc on Linux (plan
§3). Re-counted in `rust-old/src` without the test modules, its transcendentals agree with the plan's header row
"Rust's math":

| Runs in | Function | Sites | Where (`rust-old/src/`) |
|---|---|---|---|
| f32 | `exp` | 6 | `energy.rs:93`, `:97` (`EnergyState::tick`), `:124` (`performance`); `physiology.rs:134`, `:297`; `proximity.rs:45` |
| f32 | `ln` | 5 | `affective.rs:91`; `traits/ocean.rs:132`, `:135` (`5.0f32.ln()`); `physiology.rs:157` twice (one is `(1.0 + 5.0_f32).ln()`) |
| f32 | `powf` | 2 | `environment.rs:228` (`wind_kmh.powf(0.16)`); `intuition.rs:457` (`product.powf(1.0 / count as f32)`, `count` 3 in that arm) |
| f64 | `exp` | 6 | `actr.rs:55`; `curves.rs:104`, `:155`; `intuition.rs:298`; `microbiology.rs:174`, `:313` |
| f64 | `ln` | 3 | `actr.rs:44` twice; `physiology.rs:358` |
| f64 | `powf` | 1 | `mood/types.rs:338`, the decay factor `2.0f64.powf(-elapsed / self.decay_half_life_secs)` |
| f64 | `sin` | 2 | `rhythm.rs:92`; `rhythm.rs:240`, once per cycle |
| f64 | `cos` | 3 | `circadian.rs:162`, `:165` (both in `alertness`); `rhythm.rs:168` |

Every f64 site outside `actr.rs` and `curves.rs` ends in an `as f32`, straight after the transcendental or after a
little more f64 arithmetic. The spec rounds in binary64 and then narrows, and that order is part of the formula.

The rest of 2.1.0's float math is `sqrt` (14 sites, all f32), `powi(2)` (1), `round` (2), `ceil` (1,
`mood/damping.rs:66`), f64 `rem_euclid` (2), f32 `copysign` (1, `microexpr.rs:90`), float `sum` (15 sites, one of
them f64, `sociology.rs:141`) and `product` (1, `intuition.rs:456`), `total_cmp` (2, `mood/memory.rs:92`, `:173`) and
f64 `is_infinite` (1, `psychology.rs:351`), with `abs`, `min`, `max`, `clamp`, `is_nan` and `is_finite` throughout
and float → integer casts (`as u32` at `mood/damping.rs:66` and `microexpr.rs:84`, `as i8` at `traits/kind.rs:237`
and `traits/profile.rs:266`). There is no `tanh`, `atan2`, `hypot`, `exp_m1`, `mul_add`, `sin_cos` or `acos`, and no
binary32 `sin` or `cos`.

**How those calls lower** (added 2026-12-07, M0 part 2b: `scripts/oracle/libm_model.py`, from LLVM 23.1.5's
`opt -O3` and `llc -mcpu=x86-64`, at -O3 and -O0, on the intrinsic calls rustc emits for each site, written as IR by
hand; no Rust was compiled or run). On x86_64 Linux each row of the table is a glibc call: `expf`, `logf` and `powf`
for f32; `exp`, `log`, `sin` and `cos` for f64. Three sites differ by the build:
- the f64 `powf` row (`mood/types.rs:338`) has the literal base 2.0, so at opt-level ≥ 1 LLVM rewrites it to
  glibc's `exp2`; at opt-level 0 it is `pow`. 2.1.0 makes no other binary64 `pow` call;
- at opt-level ≥ 1 LLVM folds `5.0f32.ln()` and `(1.0 + 5.0_f32).ln()` at compile time (the build host's binary64
  `log`, narrowed: 0x3fce0210 and 0x3fe55860, the correctly rounded values); at opt-level 0 they are `logf` calls,
  which give the same bits on glibc 2.44.

`environment.rs:228`'s literal exponent 0.16 is not rewritten in any build: it stays a `powf` call.

Of the rest, `powi(2)` is an inline `x·x` at opt-level ≥ 1 and, at opt-level 0, a call of compiler-builtins'
`__powisf2`, the same product; `sqrt` is `sqrtss`; `ceil`, `round` and `rem_euclid` are `ceilf`, `roundf` and `fmod`
libcalls (`rem_euclid` then adds `|rhs|` in IEEE arithmetic). Those three are exact, so they give the reference's bits
whether the link takes glibc's or the weak copies in Rust's compiler_builtins, which it probably does (the link line
was not observed). `libm_model.py --lowerings` holds the spec's 50 sites to this reading.

**What the pin offers is not correctly rounded.**
- cyrius 6.7.18's `f64_exp` and `f64_ln` are x87 instructions on x86 and fdlibm ports on aarch64. Their contract is
  "within 1 ulp of the correctly rounded value", and their results "are NOT promised bit-identical across targets"
  (`~/.cyrius/versions/6.7.18/lib/math.cyr`, the exp / ln family). `f64_sin` and `f64_cos` are fdlibm ports on
  every target, since x86 stopped emitting the x87 `fsin` / `fcos` (the same file, the sin / cos section), so they
  give the same bits everywhere, but they too are only within 1 ulp. The open issue
  I/2026-11-09-exp-polyfill-double-rounds-subnormal-results measured the aarch64 polyfill misrounding 481 of 5,000
  normal `exp` results and the x87 builtin 263, and infers that the two targets disagree on roughly one call in ten.
- ganita 1.2.15, as 6.7.18 vendors it, has no correctly rounded `exp`, `ln`, `pow`, `sin` or `cos`. What it has
  correctly rounded is `cbrt` at both precisions, binary32 `tan` (by exhaustive check) and binary32 `sqrt`
  (`~/.cyrius/versions/6.7.18/lib/ganita.cyr:4055`, `:4931`, `:4901`, `:4851`); bhava calls no `cbrt` or `tan`, and
  its `sqrt` is the same widening (Decision 1). ganita's binary32 `exp`, `ln`, `sin` and `cos` narrow the builtins
  (`ganita_f32_ln` is `f32_from(f64_ln(f32_to(x)))`, `:4874`), and `ganita_f32_pow` narrows `ganita_f64_pow`
  (`:4908`). ganita's issue
  `2026-11-09-correctly-rounded-exp-sin-cos-hypot` (found by impetus's port on 2026-11-09, on ganita 1.2.15 and
  cyrius 6.7.18; 100,000 seeded arguments per function against MPFR 4.2.2; restated in ganita's ADR 0006) measured
  `ganita_f64_pow` misrounding 9.62% of them, and the stdlib's `exp`, `sin` and `cos` polyfills 9.73%, 3.13% and
  2.96%.

**glibc is not the answer either.** 2.1.0's bits are glibc's, and glibc is not correctly rounded everywhere. On
sharira's class C rows (its M0, 2026-12-02), glibc 2.44 misrounded `logf` on 5 of 532 rows, and none of the
`expf` (825), `powf` (765) or binary64 `pow` (982) rows (sharira `docs/development/port-parity.md` §5). On ganita's
issue's arguments, glibc 2.44 misrounded 0.067–0.14% of `exp`, `sin`, `cos` and `pow`, 22–145 times less often than
the pin's functions (the stdlib polyfills for `exp`, `sin` and `cos`, and `ganita_f64_pow`): rare, not never. glibc's
bits also belong to the host's C library, where ADR 008 asks for the same bits on all three targets.

**The family already has the functions.** kimiya 2.0.1 (tag `2.0.1`, `src/mathx.cyr`) has correctly rounded binary64
`_km_cr_exp`, `_km_cr_ln`, `_km_cr_pow`, `_km_cr_sin` and `_km_cr_cos`. Each is two-phase (Ziv): a fast path with a
proven error bound and a rounding test, then a triple-double accurate path, on MPFR-generated tables. They use only
`+ − × ÷`, `f64_sqrt` and integer bit operations, so they give the same bits on every target (sharira
`scripts/vendor_crmath.py`). sharira 2.1.1 vendors them with that script and narrows them to binary32 in
`src/crf32.cyr` (sharira ADR 003); jantu 2.0.1 does the same for its own set (jantu ADR 003). sharira's binary32 layer
already has the three functions bhava's f32 code needs, `expf`, `logf` and `powf`, so no transcendental bhava calls
is missing (plan §1.2 row 10).

**Upstream has a correctly rounded tier; the pin does not.** ganita 1.3.0 (2026-12-07) adds an opt-in tier,
`ganita_f64_<f>_cr` and `ganita_f32_<f>_cr`, vendored from kimiya 2.0.1 with sharira 2.1.1's and jantu 2.0.1's binary32
narrowing, and closes ganita's issue `2026-11-09-correctly-rounded-exp-sin-cos-hypot` (ganita's `CHANGELOG.md`
[1.3.0] and its ADR 0006). cyrius 6.7.18 vendors ganita 1.2.15 (`~/.cyrius/versions/6.7.18/lib/ganita.cyr`:
"Version: 1.2.15"), and the maintainer's rule (ADR 008) is the pin, never a newer upstream release.

## Decision

**Every `+ − × ÷ √` is rounded once to the precision it runs in, in the spec's operation order, and every
transcendental is correctly rounded (the round-to-nearest-even of the exact value) at that precision, in both tiers
and on every target. bhava vendors kimiya 2.0.1's binary64 functions and narrows them to binary32 with sharira's
midpoint tie-break, until a pinned ganita has its correctly rounded tier (L1).**

1. **Arithmetic (class B).**
   - f32 code runs in binary32 and the f64 islands in binary64. Each operation is rounded once, in the spec's order:
     no regrouping, no fused multiply-add, no wider intermediate. (Cyrius 6.7.18 contracts nothing into an FMA:
     sharira's probe P8, 2026-12-02; bhava's P1-37 checks the same at both precisions. bhava's P0 re-checks the
     siblings' other float facts at M0 part 3.) `as f64` is an exact widen and `as f32` a round-to-nearest narrow,
     only where the spec writes them.
   - binary32 `sqrt` is `f64_sqrt` of the widened argument, narrowed. That is the correctly rounded binary32 square
     root, because 53 ≥ 2·24 + 2 (sharira's `_shar_sqrt` in `src/mathx.cyr`). binary32 `ceil` takes the same road
     through `f64_ceil` and is exact, since every binary32 value and its ceiling are binary64 values (sharira's and
     jantu's ADR 003, Decision 1).
   - Rust's semantics where 2.1.0's results depend on them, at both precisions, in `src/mathx.cyr`, as sharira's and
     jantu's ADR 003 (Decision 2) have them, with bhava's additions:
     - `min`, `max` and `clamp` follow Rust's NaN rules, and `clamp_or` 2.1.0's
       ([ADR 007](007-non-finite-input-policy.md)). Where Rust 1.100 leaves a choice, the port fixes one: a +0 / −0 tie
       in `min` or `max` returns the second operand (ADR 009 row 32), and a zero `self` that neither of `clamp`'s two
       comparisons replaces keeps its sign, as core's source does (row 33);
     - `is_nan` is `x != x`, true for every NaN pattern, and `is_finite` and `is_infinite` are bit tests;
     - float → integer casts saturate as Rust's do, with NaN → 0, and an integer converts to float with one rounding,
       a `u64` read as unsigned (belief's counters);
     - `round` rounds half away from zero, `copysign` takes the sign bit, and `powi(2)` keeps `powi`'s multiplication
       order;
     - float `sum` starts from −0.0, as core's `Sum` does, and `sum` and `product` take their terms in iterator order;
     - `total_cmp` orders by core's key, the bits as a signed integer with every bit but the sign flipped when the
       sign is set, so −0 sorts before +0 and the NaNs at the two ends;
     - f64 `rem_euclid` is Rust's: the exact remainder, plus `|rhs|` when it is negative.

     The math check (P1, plan §5 step 4) pins each helper and `sum`'s seed. The exact remainder is `UPSTREAM(L15)`.
     The rest of the surface the stdlib lacks is `UPSTREAM(L16)` (Decision 6): `src/mathx.cyr` marks `min`, `max`,
     `clamp`, `is_nan`, `is_finite`, `is_infinite`, `abs`, `round`, `copysign`, `total_key`, `partial_cmp`, the casts
     (`to_i8`, `to_u32`, `of_int`, `of_u64`) and `nan`, each to be replaced by the stdlib's Rust-shaped surface once it
     ships, and with them 2.1.0's own `clamp_or`, which is then rebuilt on the stdlib's `clamp`. `sqrt` and `ceil`
     (exact on the builtins) and `powi` (plain arithmetic in a fixed order) are not marked.

2. **binary64: kimiya 2.0.1's functions, vendored.**
   - `scripts/vendor_crmath.py` (sharira's; jantu's, mastishk's, pramana's and soorat's before it) copies, from
     kimiya's git tag `2.0.1` and never its working tree, the dependency closure of `_km_cr_exp`, `_km_cr_ln`,
     `_km_cr_pow`, `_km_cr_sin` and `_km_cr_cos`: their fast and accurate paths, the accurate-path internals the
     binary32 tie-break reads, and the tables they use. It writes `src/crmath.cyr` and `src/crmath_data.cyr`, renaming
     `_km_` → `_bhv_km_` and `_KM_` → `_BHV_KM_` (D4). `--check` re-derives both files from the tag.
   - Module code calls them only through `src/crf32.cyr`'s `_bhv64_cr_exp`, `_bhv64_cr_log`, `_bhv64_cr_pow`,
     `_bhv64_cr_sin` and `_bhv64_cr_cos`. The f32 tier's f64 islands call these names too. `scripts/gen_f64.py` never
     renames a `_bhv64_` name, so an island reads the same in both tiers.
   - `src/crmath.cyr`, `src/crmath_data.cyr` and `src/crf32.cyr` are shared files
     ([ADR 012](012-two-precision-tiers-f32-first.md)'s shared-files clause): `gen_f64.py` never transforms them. The
     `_bhv_km_` names keep one form in both tiers, and the five `_bhv64_cr_*` wrappers are written by hand in
     `crf32.cyr`, beside the binary32 functions, not generated.

3. **binary32: narrowed, with the midpoint tie-break.** `src/crf32.cyr` is sharira 2.1.1's narrowing layer, cut to
   the three functions bhava's f32 code calls: `_bhv_cr_expf`, `_bhv_cr_logf` and `_bhv_cr_powf`, each returning its
   bits in an `i64`.
   - Each widens its arguments (exactly), calls the correctly rounded binary64 function, and narrows with `f32_from`
     (round to nearest even). The binary64 result is within half a binary64 ulp of the exact value, and every binary32
     midpoint is a binary64 value. So the narrowing is the correctly rounded binary32 unless the binary64 result is
     itself exactly a binary32 midpoint.
   - In that case the function's triple-double accurate path, stopped before its rounding, gives the sign of the exact
     value minus the binary64 result, and the narrowing takes the binary32 neighbour on that side. For `exp` and `ln`
     the exact value is never itself a midpoint (Lindemann–Weierstrass); `pow`'s exact cases come from kimiya's
     `_km_pow_exact`, as in sharira's `_shar_pow_side`.
   - An f64 island's `as f32` is not one of these. The spec rounds to binary64 and then to binary32; the port does the
     same, and so does the reference (MPFR to 53 bits, then to 24). The tie-break belongs only to the three binary32
     functions.
   - Nor is reading a JSON number into an f32 field. 2.1.0 parses through serde_json to f64 and narrows `as f32`; the
     port reads the binary32 nearest the text ([ADR 011](011-json-byte-compatible-with-2x.md); ADR 009 row 31).
   - The constant-argument calls `5.0f32.ln()` and `(1.0 + 5.0_f32).ln()` take the same correctly rounded `logf`; they
     are in P1's math check.
   - When `gen_f64.py` transforms the f32-tier module files (at M12 as accepted, or with each module if ADR 012
     Decision 3's proposal is confirmed), it maps each call of a binary32 function to the binary64 twin
     (`_bhv_cr_logf` → `_bhv64_cr_log`), as sharira's transform does. ADR 012 records the two tiers.

4. **The reference and the classes** (plan §6.1).
   - Class B compares arithmetic at 0 ulp. Class C compares every row with a transcendental upstream of it at 0 ulp
     against MPFR at the precision the operation runs in: binary32 for the three binary32 functions, binary64 in an
     f64 island, in either tier. This is D1's "the precision it runs in", and ADR 008's parity classes say the same.
     Plan §3 (its method) and §6.1 (class C) first wrote "the tier's precision", and §0.1 "each tier's precision";
     all three were corrected on 2026-12-07 to this rule, and an f64 island in the f32 tier compares in binary64. A
     zero carries the reference's sign.
   - There is no "accepted where glibc misrounds" category. A port value that matches glibc's misrounding on a row is a
     failure.
   - Class F (1) measures the f32 tier against 2.1.0's bits as `scripts/oracle/libm_model.py` models glibc: the
     largest error per row family and every discrete flip, never gated. Its report goes into ADR 012 at M11. Those
     bits depend on more than glibc's version (added 2026-12-07, M0 part 2b): on the build's opt-level (the decay's
     `exp2` and the constant folds, Context) and on glibc's ifunc variant, which picks FMA or SSE2 builds of `exp`,
     `log`, `pow`, `sin` and `cos` by CPU, with different bits on some arguments. The report measures both
     variants, with the release build as its headline and the debug build's differences beside it.
   - Functional parity is unchanged: results, error codes, check order and branches follow the spec. If a correctly
     rounded value takes another branch than glibc's would (a clamp edge, a `classify` threshold), the reference takes
     it, and so must the port.

5. **Verification, and what is measured later.**
   - `scripts/oracle/cr_verify.py` (plan §5 step 5) compares the vendored binary64 functions, with their fast and
     accurate paths forced separately, and the three binary32 functions with MPFR, bit for bit, on x86_64 ELF, x86_64
     PE and aarch64. `vendor_crmath.py --check` runs in every gate.
   - Which binary32 arguments put a correctly rounded binary64 result exactly on a binary32 midpoint depends on the
     function, not on the code. sharira's P3 (its M0 part 3b, 2026-12-02) walked all 2³² binary32 arguments and found
     none for `exp` and 8 for `ln` (sharira `docs/development/port-parity.md` §6). bhava's own scans (2026-12-07;
     `scripts/oracle/midpoints32.tsv`) walked every binary32 `exp` and `ln` argument through bhava's bundle and found
     sharira's 8 for `ln` and none for `exp`; `gen.py` makes each a class C golden row. The scan program is probe P2
     (`scripts/probes/p2_midpoints.cyr`, plan §5 step 9, M0 part 3b).
   - `powf` takes two arguments, so no scan covers all of it, but both of bhava's sites fix the exponent (binary32 0.16
     and 1/3). bhava's scan walked every binary32 base at those two exponents (5 midpoints at each), as jantu's P14
     scanned every base at each exponent jantu calls `powf` with (jantu `docs/development/port-parity.md` §4.10, its M4,
     2026-12-03, for its fast path), and each midpoint became a class C golden row. `cr_verify.py`'s dense MPFR sweep,
     as sharira's, covers the other pairs. `src/crf32.cyr`'s header says the same.
   - Plan §5 step 9's P2 row first named sharira's midpoint results for `exp`, `ln`, `pow`, `sin` and `cos`. sharira
     has none for `pow`, and bhava narrows no `sin` or `cos`, so P2 is the `ln` and `powf` scans; the row
     was corrected on 2026-12-07 to say so.
   - bhava's own numbers (the scans' write-up, `cr_verify.py`'s argument counts and results, and the eight primitives'
     per-call costs) go into `docs/development/port-parity.md` when they are measured. `cr_verify.py`'s were measured at
     M0 part 2b (`port-parity.md` §5), with class F (1)'s (§6); the scans' write-up (P2) and the per-call costs (P7)
     follow at M0 part 3 (corrected 2026-12-07: the first text dated them all to M0 part 3). This ADR quotes none of
     them. It adds the per-call costs to P7, beside its library paths, as plan §5 step 9's P7 row now lists them (added
     2026-12-07).
   - **Signaling NaNs** (added 2026-12-07, M0 part 2b). kimiya's `exp`, `ln`, `sin` and `cos` return a signaling-NaN
     argument unchanged, where IEEE 754-2019 (§6.2) and glibc 2.44, which 2.1.0 calls, give it quieted. So
     `_bhv64_cr_exp`, `_log`, `_sin` and `_cos` return `x + x` for a NaN x before calling kimiya: a signaling NaN
     quieted with its sign and payload kept, which are glibc's bits, and a quiet NaN unchanged. The pow wrappers
     return `x + y` for a signaling operand (M0 part 2a), and the binary32 functions already return quiet NaNs,
     because `f32_to` quiets a binary32 signaling NaN as it widens (probe P1-24.27). `cr_verify.py` gates the quiet
     bit of every NaN result of the f64 tier's names and the three binary32 functions, on every target; the vendored
     `_bhv_km_` names, which no module calls, are counted and not gated, and so are NaN payloads that differ between
     targets. For a NaN argument, the one NaN the port gives differently from glibc 2.44 is the sign of pow(−NaN, y)
     for an odd-integer y, which glibc clears and the port keeps. An invalid operation on non-NaN arguments (log of a
     negative or of −∞, sin or cos of ±∞, pow of a negative base with a non-integer exponent, and their binary32
     forms) gives the positive default NaN on every target (0x7ff8000000000000 / 0x7fc00000), where glibc on x86_64
     gives x86's negative one (0xfff8000000000000 / 0xffc00000), on all 133 such arguments of `cr_verify.py`'s
     special section, which reports them on every run (corrected 2026-12-07, M0 part 2b's review: the first text
     called pow(−NaN, y) the only difference). Rust leaves a NaN's sign unspecified and the harness accepts any NaN,
     so both are reported, not gated. `src/crf32.cyr`'s header has the rule, and `port-parity.md` §5 the
     measurements and the test's cost.

6. **Upstream (L1, L15, L16).**
   - The vendored files and `src/crf32.cyr` carry `UPSTREAM(L1)`. ganita 1.3.0's tier is the replacement, but 6.7.18
     vendors ganita 1.2.15, so kimiya's set stays vendored and nothing is filed (plan §10: resolved upstream, not in
     the pin). When bhava's pin moves to a cyrius release that vendors ganita 1.3.0 or later, the eight wrappers call
     `ganita_f32_exp_cr`, `ganita_f32_ln_cr`, `ganita_f32_pow_cr`, `ganita_f64_exp_cr`, `ganita_f64_ln_cr`,
     `ganita_f64_pow_cr`, `ganita_f64_sin_cr` and `ganita_f64_cos_cr`, and the vendored files go. Every class C row,
     at 0 ulp, decides the swap.
   - L15 is the exact f64 remainder under `rem_euclid`: cyrius
     `docs/development/proposals/2026-12-02-exact-f64-fmod-and-rem-euclid.md`, open at 6.7.18. ganita 1.3.0's exact
     `ganita_f64_fmod` (2026-12-07; it closes ganita's `2026-11-11-no-fmod`, for which that proposal is the concrete
     design) would also retire the stand-in once a pin vendors it. Plan §10's L15 row names ganita 1.3.0 as
     well (noted 2026-12-07). `src/mathx.cyr`'s `UPSTREAM(L15)` note names only the proposal; under §10's rule (a row
     names the release that fixes it) it should name ganita 1.3.0 too.
   - L16 is NaN-correct `min` / `max` and the rest of Decision 1's Rust surface, at both precisions: an addendum to
     I/2026-11-11-f64-min-max-drop-nan-only-as-first-operand, open at 6.7.18. That issue already asks for
     `f64_is_nan`, `f64_is_finite`, `f64_copysign` and saturating casts, and its addenda for `u64` → f64 (pramana) and
     the f32 forms with `total_cmp` (sharira). bhava's addendum (plan §5 step 10) adds `round` half away from zero and
     `is_infinite`, which it does not ask for yet.

## Consequences

- **Positive**
  - Every operation and transcendental returns the best its precision can hold, and every transcendental gives the
    same bits on x86_64 ELF, x86_64 PE and aarch64, which 2.1.0 on a host libm could not promise.
  - Golden values come from the formula and MPFR alone, so classes B and C gate at 0 ulp with no tolerance to tune. A
    regrouped expression or a misplaced `as f32` fails a row instead of hiding inside a tolerance.
  - One set of functions serves both tiers: the f32 tier's f64 islands now, and the f64 tier at 3.1.0.
  - Moving to ganita's tier later is a rename: ganita 1.3.0 vendors the same kimiya 2.0.1 code and sharira 2.1.1's
    narrowing.
- **Negative**
  - bhava carries one more private copy of kimiya's functions, and a binary32 layer, until a pinned ganita has the
    tier. Every bridge except `atomic_time` links a sibling that vendors kimiya 2.0.1's tables under its own prefix
    (sharira for `physiology`, jantu `instinct`, mastishk `neuroscience`, bodh `psychology`, jivanu `microbiology`,
    sangha `sociology`), so the core bundle plus one bridge carries them twice, and `[lib.full]` up to seven times
    (L10). Plan §1.2 row 14 accepts the static-data advisory only in `full` builds; as its M0 part 2a note says, the
    core plus one bridge may cross the line too. P9 measures the core with each bridge.
  - Correct rounding costs more than the builtins. sharira's P9 timed the primitives one at a time (its M0 part 3,
    2026-12-02, cyrius 6.7.18: x86_64, one pinned core, 1,024 varied arguments; sharira
    `docs/development/port-parity.md` §6). The eight bhava vendors cost 45–154 ns there, the figures ADR 008 quotes.
    binary64 costs about 2.2–2.4× the 6.7.18 builtins (x87 for `exp` and `ln`, fdlibm ports for `sin` and `cos`),
    and binary32 `expf` and `logf` 3.6–4×. bhava's three binary32 functions cost 21–35 ns more than their binary64
    calls: the widening, the midpoint test and the narrowing around the same binary64 call.

    | binary32, sharira's M0 layer | ns | binary64 | ns | 6.7.18 builtin (not correctly rounded) | ns |
    |---|---|---|---|---|---|
    | `expf` | 72 | `exp` | 45 | `f64_exp` (x87) | 20 |
    | `logf` | 88 | `ln` | 53 | `f64_ln` (x87) | 22 |
    | `powf` | 154 | `pow` | 133 | — | — |
    | — | — | `sin` / `cos` | 83 / 87 | `f64_sin` / `f64_cos` (fdlibm) | 35 / 37 |

    Plan §3 and §9 first gave 100–200 ns per transcendental, from sharira's `muscle_current_force` (134 ns in
    sharira's f32 tier at its M4, 2026-12-03, cyrius 6.7.18), which is a whole function: two correctly rounded
    transcendentals, `exp` and `cos`, and its arithmetic (sharira's port plan, M4 row). Both were corrected on
    2026-12-07 to quote this per-call table.

    The binary32 column predates sharira 2.1.1, whose `_shar_f32_is_mid` reads a midpoint off the binary64's
    exponent and mantissa. That change alone took 10.6% off sharira's `muscle_current_force` and 13.0% off its
    `fatigue_time_to_exhaustion` (sharira port-parity §49, 2026-12-05); sharira's records hold no later per-primitive
    figures. bhava vendors 2.1.1's layer, so the column overstates it; P7's own figures replace the table from M0
    part 3.

    bhava pays one binary64 `pow` per `apply_decay` (2.1.0's recorded `mood/apply_decay` is 51 ns, 2026-12-04), two
    `cos` per `CircadianRhythm::alertness`, one `sin` per cycle in `BiorhythmSet::modulate`, two `ln` and one `exp`
    per ACT-R `activation`, and up to two `expf` per `EnergyState::tick`. This is measured (P7 and the bench twins),
    not gated.
  - The f32 tier differs from 2.1.0 in the last bit wherever glibc misrounds, and downstream wherever a row carries
    that difference. Class F (1) counts these; a consumer comparing 3.0's bits with 2.x's will see them.
- **Neutral**
  - Bit-identical speedups stay in scope, each checked by the class C rows: a correctly rounded 2^y for the decay
    factor (the same value as a correctly rounded `pow(2, y)`); generated binary32 constants for `ln 5` and `ln 6`;
    jantu's proven binary32 fast paths for `expf` and `powf` (jantu ADR 003, "As built" at its M2 and M4, 2026-12-02
    and 2026-12-03, cyrius 6.7.18: `expf` 52 → 26 ns, `powf` 145 → 89 ns), each with its own exhaustive or dense
    check.
  - ADR 009 gives the last-bit differences no row of their own: the spec's formula is unchanged, only glibc's rounding
    of it differs, and class F (1) measures that. ADR 009 row 1 (f32 parameters, fields and returns) names class F (1)
    in its golden comparison. The choices this ADR makes where Rust leaves one are rows 32 (the ±0 tie of `min` and
    `max`) and 33 (the sign of a zero `clamp` result); row 31 records JSON number reading (ADR 011).

## Alternatives considered

- **The 6.7.18 builtins (within 1 ulp), or ganita 1.2.15's `exp`, `ln`, `pow`, `sin` and `cos`.** Rejected: not
  correctly rounded, `exp` and `ln` not the same bits on every target, and ganita's binary32 forms narrow the builtins
  or its own `pow`.
- **ganita 1.3.0's correctly rounded tier now.** Rejected by the maintainer's rule (ADR 008): bhava builds against
  what 6.7.18 vendors. It is L1's replacement once the pin moves.
- **Matching glibc's bits.** Rejected: it defines correct as one implementation's output, which ADR 008 rules out, and
  Cyrius could reach those bits only through a model of glibc or the host's libm. Class F (1) measures the difference
  instead.
- **Narrowing the binary64 result without the midpoint test.** Rejected: where the binary64 result is exactly a
  binary32 midpoint, round to nearest even picks the even neighbour without asking which side the exact value lies on,
  so it is wrong whenever that is the odd one. sharira's P3 found 8 `ln` arguments whose binary64 result is a
  midpoint, and narrowing alone gets 5 of them wrong.
- **A tolerance for class B or C** (≤ 1 or 2 ulp). Rejected (plan §6.1): bodh narrowed the siblings' ≤ 2 ulp to 0
  after a regrouped expression passed. A tolerance hides operation-order mistakes.
- **Keeping the f32 tier's transcendentals in binary64.** Rejected: 2.1.0 rounds each f32 transcendental to binary32
  before the next operation, and that precision is part of the spec's formula (D1, ADR 008), so carrying the binary64
  value on would change 2.1.0's f32 results. The f64 tier (3.1.0, D1) is the binary64 option.
