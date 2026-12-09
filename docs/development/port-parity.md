# Port parity: measured baselines and probe results

The port plan's record of what was measured (§5 step 9). Each section names the part that measured it, the date, the
toolchain (cyrius 6.7.18 throughout) and the host (x86_64 Linux; aarch64 under qemu-aarch64 11.1.4; x86_64 PE under wine
11.23). The probes' sources are in `scripts/probes/`, run by `bash scripts/probes/run.sh`; the reference tooling is in
`scripts/oracle/` (its README lists the commands and the generated files). Nothing here runs Rust.

## 1. P1, the math check (M0 part 2a, 2026-12-07)

`scripts/probes/p1_math.cyr` records the 6.7.18 language and stdlib facts the math helpers rest on, with raw operators
and builtins, never bhava's helpers. Its 435 lines (`<id> <description> = <value>`, the id `P1-NN.nn` naming the
checklist entry it supports) are pinned in `p1_math.expected`, and in `p1_math.expected-aarch64` for the 10 lines that
differ there (P1-07.01–.10, the bits of a NaN the hardware generates). ELF and PE are byte-identical. Each line's
comment says whether 6.7.18 matches Rust (`=R`), differs (`!R`, with Rust's value and the helper that corrects it) or
sits where Rust leaves a choice (`~R`, with the port's rule). A Python model of Rust's semantics, written from the
Rust 1.100 documentation, agrees with every `=R` line and with the Rust value stated on every `!R` line.

What 6.7.18 does differently from Rust, and what corrects it:

| Fact (probe ids) | 6.7.18 | Rust | Corrected by |
|---|---|---|---|
| an f32 compared with an f64 literal (P1-04.40) | compares against the literal's low 32 bits, **with no warning** (arithmetic warns) | compares values | CLAUDE.md's f32 hygiene: every literal operand of an f32 comparison is `f32_from(…)` or a typed f32; `gen_f64.py --check` refuses the form, and the other silent ones of §9 (M0 part 2b) |
| `f64_max` / `f64_min` with a NaN second operand (P1-01) | return the NaN | ignore it | `_bhv_max` / `_bhv_min` (L16) |
| `f64_clamp` (P1-03, P1-10) | Rust's `clamp` | `clamp`; 2.1.0's `clamp_or` maps NaN to a default | `_bhv_clamp_or` |
| `f64_round` (P1-12) | ties to even | half away from zero | `_bhv_round` on `f64_trunc` (L16) |
| a narrow integer slot (P1-08) | keeps the low bits | `as i8` / `as u32` saturate, NaN → 0 | `_bhv_to_i8`, `_bhv_to_u32` (L16) |
| `f64_from` of a u64 ≥ 2^63; `f32_from(f64_from(n))` past 2^53 (P1-25) | negative; two roundings | nearest; one rounding | `_bhv64_of_u64`, `_bhv_of_int` (jantu's X1) |
| `%` on float values (P1-14, P1-23) | the integer remainder of the bit patterns, no warning | C `fmod` | `_bhv64_fmod`, `_bhv64_rem_euclid` (L15) |
| i64 `*` on capacities (P1-09) | wraps | `usize::saturating_mul` | saturating at i64::MAX (ADR 009 row 34) |
| a decimal literal at a binary32 midpoint (P1-39) | two roundings (binary64, then binary32) | one | none needed: none of 2.1.0's 123 literal texts is one (`gen.py`'s literal check) |

The ±0 tie of `min` / `max` (P1-02) and the zero sign of a `clamp` among mixed zeros (P1-03) are results Rust 1.100
leaves open; the port pins them (ADR 009 rows 32 and 33). `f64_trunc`, `f64_ceil`, `f64_floor`, `f64_sqrt`, the
i64 `as` casts, `>>` (logical) and `>>>` (arithmetic), and wrapping i64 `+` / `*` match Rust.

## 2. The math layer (M0 part 2a, 2026-12-07)

`src/crmath_data.cyr` and `src/crmath.cyr` are kimiya 2.0.1's correctly rounded `exp`, `ln`, `pow`, `sin` and `cos`
with their closure (48 functions, 39 tables, 1 constant; 47,056 B of tables), vendored by `scripts/vendor_crmath.py`
from kimiya's tag (`--check` holds them to it). `src/crf32.cyr` narrows `exp`, `ln` and `pow` to binary32 with the
accurate path's midpoint tie-break (sharira 2.1.1's, cut to these three).

- **Against MPFR 4.2.2, bit for bit** (the build's own check): 48,708 rows over the eight functions (specials, range
  edges, seeded draws, sin / cos near k·π/2, C99 Annex F's pow specials), 0 failures; the same bits on all three
  targets.
- **An independent sweep** (a fresh MPFR binding and driver): 39,832,275 records per target, 0 mismatches on ELF,
  aarch64 and PE, the raw outputs byte-identical across targets. It includes every binary32 in [0.5, 2) for `logf`
  (16,777,216), the published binary64 worst cases ±2 ulps through the full, accurate and fast paths, and 100 million
  random arguments per binary64 function through the fast paths with every declined argument re-run through the
  accurate path.
- **The midpoint tie-break.** Exhaustive scans through this bundle's kimiya functions: `exp` none among all
  4,278,190,080 finite binary32 arguments; `ln` 8 among all 2,139,095,039 positive ones (sharira's P3 list);
  `powf` 5 at binary32 0.16 (environment.rs:228) and 5 at binary32 1/3 (intuition.rs:457) among all positive bases.
  Each is a class C row (`scripts/oracle/midpoints32.tsv` → `tests/golden/midpoints.tsv`); plain narrowing would
  misround 9 of the 18, and a build with the tie-break removed fails exactly those 9. The scan program is probe P2,
  `scripts/probes/p2_midpoints.cyr`, one -D build per scan. Re-run 2026-12-08 from it, the four at once on a shared
  16-thread host (exp 132.8 s, ln 172.5 s, powf 331.5 s at 0.16 and 331.3 s at 1/3), it printed the same rows and
  count lines, each with the hash of the scan's binary64 results, and each scan's walked range equal to its domain. The
  gate runs P2's windows against an MPFR reference, which holds every window argument's binary64 result to MPFR through
  the windows' hashes, and each full scan's code on the domain cut to 4,096 arguments a row (-D P2_HEAD), on all three
  targets (§14.2).
- **pow with a signaling NaN.** IEEE 754-2019 and glibc (which 2.1.0's `powf` calls on Linux) give a quiet NaN for
  pow(sNaN, ±0) and pow(+1, sNaN), where MPFR, having no sNaN, gives 1. `_bhv_cr_powf` and `_bhv64_cr_pow` follow IEEE:
  on 2,048 NaN / special pairs the port agrees with glibc 2.44 in NaN-ness on all three targets, and in value wherever
  glibc is correctly rounded (three f64 values differ where it is not, and the port equals MPFR). The extra bit test
  cost +1.7 % (powf) and +0.6 % (pow) in an interleaved A/B on this shared host.

## 3. The Rust-semantics helpers (M0 part 2a, 2026-12-07)

`src/mathx.cyr`: 47 helpers at both precisions (sharira 2.1.1's, with jantu 2.0.1's audit fixes and bhava's
additions: `round`, `copysign`, `clamp_or`, `is_infinite`, `to_i8`, `to_u32`, `of_u64`).

- **Against a Python model of Rust 1.100** written independently from the documentation: 47.4 million random and
  special cases plus about 20 million structured-grid cases, 0 mismatches on ELF, aarch64 and PE, outputs
  byte-identical across targets; an exhaustive sweep of all 2^32 binary32 patterns for the one-argument helpers on
  x86_64, 0 mismatches. Seven deliberately broken copies (a max tie returning `a`, a double-rounding `of_int`, an
  `of_u64` without its sticky bit, ties-to-even `round`, a hardware sqrt NaN, an fmod subnormal shift, `to_i8` at 128)
  were each caught.
- NaN bits Rust leaves unspecified are fixed by the port on every target: Rust's `NAN` for the sqrt of a negative,
  glibc's `0xFFF8000000000000` for an invalid fmod, the first operand for `min` / `max` of two NaNs.

## 4. The reference tooling and the parity harness (M0 part 2a, 2026-12-07)

The corpus: 23,849 golden rows in three modules (`constants` 50, `math` 23,781, `midpoints` 18), class A 15,966,
B 986, C 6,897, in both tiers. `tests/parity.tcyr` replays every row at 0 ulp:
`=== parity summary: 3 modules, 0 failing | rows: 23849 ok, 0 failed, 0 measured, 0 pending, 0 accepted ===` on ELF,
`--bounds`, aarch64 and PE.

- **`gen.py --check`** holds the corpus on disk: three equal digests per golden file (in memory, on disk,
  `digests.txt`), every other generated file byte-identical (as bytes, LF), `digests.txt` exactly what `--digests`
  writes. A 128-case tamper suite (one-byte edits to bodies and headers, deleted files, CR and CRLF, digest comments,
  stray files) fails `--check` with a named reason in every case, and `--write` repairs every generated file. The
  digests do not depend on the host's MPFR release.
- **The harness** exits 1 on any failure (never a count that wraps at 256), holds each golden file to its
  `# rows: N` header, refuses class D and F rows and correction files, and compares NaN bits exactly for the bitwise
  and moving functions (`abs`, `copysign`, `clamp`, `clamp_or`, `min`, `max`) and the constants. 194 mutations of the
  corpus and the harness, plus 16 NaN-exact cases and 5 exit-status cases, give their intended outcome; on aarch64 and
  PE a 23-case subset does too. Breaking the port is caught: the tie-break removed fails 9 rows, the wrong side 18, the
  sNaN branch removed 3 `powf` rows per tier, and `abs`, `min` and `clamp` NaN bugs each fail.
- `scripts/litlen.py` checks every literal-plus-length call: the harness fix found two `eprint` lengths that counted
  the literal's NUL; 62 calls in 14 files are now clean.

## 5. The dense sweep: `cr_verify.py` (M0 part 2b, 2026-12-07)

`scripts/oracle/cr_verify.py` checks the correctly rounded primitives bit for bit against MPFR 4.2.2 (ADR 010
Decision 5) on x86_64 ELF, aarch64 and x86_64 PE, one target at a time. It is sharira 2.1.1's sweep, cut to bhava's
eight functions, with round-to-nearest worst cases, the f64 tier's names, bhava's call sites and a quiet-NaN gate added
(`scripts/oracle/README.md` lists what it checks and what fails a run). Its arguments come from kimiya 2.0.1's
families under bhava's own seeds (8001–8402), CORE-MATH's round-to-nearest worst cases (below), every library call
site of the spec (ADR 010's table: 28 calls on 26 lines; the f32 tier's sites at both widths), the golden corpus's
class-C rows and the P2 midpoints with their neighbours. A seed draws the same arguments on every host: the
generators' powers and logarithms are fixed binary64 polynomials, and only the near-midpoint screens read the host
libm.

The full run exits 0. Over six runs on this shared host it took 200–235 s, most of it argument generation and MPFR,
with a peak of 486–488 MB; `--quick` (a fixed tenth of each sampled section, the forced sections whole, all three
targets) took 36–37 s. **Every result is correctly rounded on all three targets, and every bit and fast-path flag is
identical across targets, apart from 14 NaN payloads (below).**

| Function | Arguments | Accurate path forced | Fast path fell back | Round-to-nearest worst cases (fast test failed; farthest from a midpoint) | Mismatches | Fast/full differ |
|---|---|---|---|---|---|---|
| exp | 1,442,299 | 100,874 | 394 (2.73e-4) | 91 (75; 7.23e-13 ulp) | 0 | 0 |
| ln | 1,276,823 | 100,783 | 203 (1.59e-4) | 90 (90; 5.88e-15 ulp) | 0 | 0 |
| pow | 1,539,645 | 102,076 | 356 (2.31e-4) | 80 (80; 1.78e-15 ulp) | 0 | 0 |
| sin | 1,430,816 | 101,236 | 223 (1.56e-4) | 128 (128; 8.47e-13 ulp) | 0 | 0 |
| cos | 1,463,982 | 101,236 | 236 (1.61e-4) | 128 (128; 5.58e-14 ulp) | 0 | 0 |

"Mismatches" counts the vendored function's full result, the f64 tier's `_bhv64_cr_*` name and the forced accurate
path, on each target. No `_bhv64_cr_*` result was a signaling NaN.

| binary32 | Arguments | Mismatches | Narrowed binary64: mismatches | Midpoints tie-broken | Plain narrowing would misround | Screened near-midpoint arguments |
|---|---|---|---|---|---|---|
| expf | 209,408 | 0 | 0 | 0 | 0 | 2,010 |
| logf | 218,741 | 0 | 0 | 16 | 10 | 1,946 |
| powf | 277,580 | 0 | 0 | 133 | 8 | 1,937 at 0.16, 2,035 at 1/3 |

No binary32 result was a signaling NaN, and the driver's midpoint test agreed with the script's everywhere.

- **Round-to-nearest worst cases.** kimiya's HARD_EXP and HARD_LN, which the siblings' sweeps also use, are
  directed-rounding worst cases (the exact value within 2^-58 ulp of a binary64), but for two of HARD_LN's. So without
  them no exp or ln argument but 2^-53 tested whether the fast path's rounding test sends a hard argument to the
  accurate path.
  - The sweep takes 80 to 128 round-to-nearest worst cases per function from CORE-MATH's
    `src/binary64/<f>/<f>.wc` lists (MIT licence; Lefèvre's hard-to-round cases and BaCSeL runs; fetched 2026-12-07
    from gitlab.inria.fr/core-math/core-math), at a fixed stride through each path of the entry point that ends in a
    rounding test or a shortcut. Every run measures each again with MPFR at 600 bits and fails unless all lie within
    2^-40 ulp of a binary64 midpoint.
  - exp's fast test failed on 75 of its 91 because the 16 with |x| < 2^-54 take no rounding test.
  - Three faults made in a scratch copy of `src/crmath.cyr`:
    - ln's rounding test made to always pass: the sweep without these cases passed `--quick` (exit 0); with them, 32
      mismatches each in `_bhv_km_cr_ln` and `_bhv64_cr_log`;
    - exp's rounding test made to always pass: caught before only at 2^-53; now 30 + 30;
    - ln's subnormal branch skipping its fallback: passed the old `--quick` and full run; now 26 + 26.
- **The P2 rows.** All 18 rows of `scripts/oracle/midpoints32.tsv` come back flagged as midpoints, with the file's
  binary64 and binary32 bits, on every target. Plain narrowing is wrong on exactly the 9 rows the file marks `wrong`.
  Their golden-corpus copies make up the rest of logf's 16 midpoints and 10 of powf's 133.
- **powf's other 113 midpoints** are exact cases that land on a true binary32 tie, where nearest even is right and plain
  narrowing agrees.
- **The near-midpoint screens** (arguments within 2^16 binary64 ulps of a binary32 midpoint, from seeded pools of
  8·10^6 screened with the host libm) found no midpoint beyond P2's.
- **NaN payloads.** `_bhv64_cr_pow` and `_bhv_cr_powf` return `x + y` for a signaling operand, glibc's expression. With
  one quiet and one signaling NaN the bits are the hardware's: x86 (ELF and PE) keeps the first operand, aarch64 the
  quieted signaling one. `_bhv64_cr_pow(7ff8000000000001, fff0000000000001)` gives `7ff8000000000001` on ELF and
  `fff8000000000001` on aarch64. That is 7 pairs per function. Rust leaves these bits unspecified and the corpus
  accepts any NaN, so the sweep reports them and does not gate them.
- **Signaling NaNs.** kimiya's vendored exp, ln, sin and cos return a signaling-NaN argument unchanged. The f64 tier's
  `_bhv64_cr_exp`, `_log`, `_sin` and `_cos` quiet a NaN argument before calling them (`x + x` sets the quiet bit and
  keeps the sign and payload), which gives glibc 2.44's bits. Every run gates the quiet bit of every NaN result of
  `_bhv64_cr_*`, `_bhv_cr_expf`, `_logf` and `_powf`, on every target. The binary32 functions needed no change:
  `f32_to` quiets a binary32 sNaN as it widens (probe P1-24.27), and `_bhv_cr_powf` returns the binary32 `x + y` for a
  signaling operand.
  - **Not gated.** The vendored code's signaling-NaN results are counted, not gated: 252 per target, 4 per region for
    exp, ln, sin and cos, and 67, 67 and 70 for pow's full, fast and accurate paths.
  - **Against glibc on x86_64.** For every NaN argument of the special sections the port has glibc's exact bits: 6 of
    6 for exp, ln, sin, cos, expf and logf, and the one-argument functions give the same bits on aarch64 and PE. The
    exceptions are 2 of pow's 116 and 2 of powf's 113: pow(−NaN, 1.0), where glibc clears a negative NaN's sign for
    an odd-integer y and the port keeps it. This is reported, not gated, because Rust leaves a NaN's sign unspecified.
  - **Invalid operations against glibc.** An invalid operation on non-NaN arguments (the log of a negative or of −∞,
    sin and cos of ±∞, pow of a negative base with a non-integer exponent, and logf and powf likewise) gives the
    positive default NaN (0x7ff8000000000000, 0x7fc00000); glibc 2.44 on x86_64 gives x86's negative one
    (0xfff8000000000000, 0xffc00000). `cr_verify.py`'s special section reports it on every run: on ELF, 0 of the 133
    such arguments have glibc's bits (log 15, pow 49, sin 2, cos 2, logf 15, powf 50), each differing in the sign
    only. M0 part 2b's review measured 17 of them on aarch64 and PE too, with the same positive NaN. Reported, not
    gated, for the same reason.
  - **Cost.** Interleaved A/B on finite arguments, x86_64 ELF, this shared host, ten runs of 15 to 31 rounds by three
    runners. The run medians were exp +0.6 to +1.1 ns per call (+1.4 to +2.5%), median +0.76 ns (+1.7%), on calls of
    about 42–46 ns; sin +1.3 to +3.3 ns (+1.4 to +3.6%), median +2.4 ns (+2.6%), on about 90–98 ns. The spread is the
    host's noise: the paired medians held at +0.5 to +0.9 ns and +1.9 to +2.7 ns. Of three forms timed in one 4-way
    run, the `x != x` test before the call was the cheapest (exp +2.0%, sin +1.4%); a bit test before the call cost
    +3.7% / +3.9%, and a test of the result after the call +6.6% / +3.2%.
- **glibc** (2.1.0's libm, reached through `libm_model.py`; reported, not gated) differs from MPFR on the special,
  hard and round-to-nearest worst-case arguments: exp 35, ln 44, pow 47, sin 72, cos 59, and none of the binary32
  ones. On the special values and kimiya's hard cases alone the counts are 1, 0, 2, 2 and 3 (exp's is exp(2^-53),
  where glibc returns 1.0). The port equals MPFR on all of them.
- **The self-test.** `--tamper` flips the last bit of one result per driver run, and the run must exit 1. In M0 part
  2b's runs it did for `ln`, `pow`, `logf`, `expf`, `powf`, `exp_fast`, `pow_fast` and the f64 tier's `bhv64_exp`,
  `_log`, `_pow`, `_sin` and `_cos`, each naming the flipped result on every target it ran on; `logf`, `bhv64_sin`,
  `exp_fast` and `powf` were run again on all three targets for this record. A failing self-check exits 1 with a named
  line, and a run under `python3 -O` exits 2; a `libm_model.py` that fails to load drops the glibc column with a notice.

## 6. Class F (1): 2.1.0's bits, modelled with glibc (M0 part 2b, 2026-12-07)

`scripts/oracle/libm_model.py --report .` models bhava 2.1.0's bits on x86_64 Linux without Rust. On that target
2.1.0's transcendental float methods lower to glibc's libm, and its `+ − × ÷ √` are IEEE, so its bits are the
reference formula with glibc's functions in place of the correctly rounded ones. Measured with glibc 2.44 on this
host (AMD Ryzen 7 5800H: FMA and AVX2 active, so glibc's FMA variant), release build unless a line says otherwise.

What 2.1.0 runs, read off LLVM 23.1.5's `opt -O3` and `llc -mcpu=x86-64` (at -O3 and -O0) on the intrinsic calls rustc
emits for each site, written as IR by hand; no Rust was compiled or run. `--lowerings` holds the spec's calls of 47
float methods and every `%` (50 sites) to that table:
- f32 `exp` / `ln` / `powf` → glibc `expf` / `logf` / `powf`. environment.rs:228's literal exponent 0.16 is not
  rewritten (LLVM has no rewrite of it without fast-math flags).
- f64 `exp` / `ln` / `sin` / `cos` → `exp` / `log` / `sin` / `cos`.
- The decay's `2.0f64.powf(-elapsed / h)` (mood/types.rs:338) → `exp2` at opt-level ≥ 1, because LLVM rewrites
  pow(2.0, y); `pow` at opt-level 0.
- `5.0f32.ln()` and `(1.0 + 5.0_f32).ln()` → folded at compile time at opt-level ≥ 1, to 0x3fce0210 and 0x3fe55860,
  the correctly rounded values; `logf` gives the same bits.
- `powi(2)` → `x·x` inline (`mulss`) at opt-level ≥ 1, and a call of compiler-builtins' `__powisf2` at opt-level 0,
  the same product.
- `sqrt` → `sqrtss`.
- `ceil`, `round` and `rem_euclid` → `ceilf`, `roundf` and `fmod` libcalls, which are exact. The compiler_builtins
  rlibs of the Rust 1.89.0, 1.99.1 and 1.100.0 toolchains define weak `ceil`, `ceilf`, `round`, `roundf` and `fmod` and
  none of the transcendentals (`nm --defined-only`), so a Rust link probably resolves these three to compiler-builtins'
  copies; the link line was not observed. They give the same bits from either library.

No other float method that lowers to libm is called, and the only `%` (active_hours.rs:95) is on i64.

**The ifunc variant.** On 200,000 seeded arguments per function, glibc 2.44's FMA and SSE2 variants differ on 143
`exp`, 11 `log`, 143 `pow`, 140 `sin` and 118 `cos` arguments, and on no `expf`, `logf`, `powf` or `exp2` argument.
The report measures the host's variant, then SSE2 in a child run under
`GLIBC_TUNABLES=glibc.cpu.hwcaps=-AVX2,-FMA,-FMA4`.

The report splits the 6,897 class-C rows into three parts.

**2.1.0's calls: 5,907 rows.** These are the binary32 rows but the midpoints, the f64 islands' `exp`, `ln`, `sin` and
`cos` rows, and the decay. glibc misrounds 9 rows in the FMA variant and 8 in SSE2, each by 1 ulp, with no flip of
NaN-ness, infinity or zero sign. 62 rows differ only in a NaN's sign or payload, which Rust leaves unspecified and the
harness matches. The variants disagree on one row, `cos(7.616945862216596)`: FMA is 1 ulp off and SSE2 is correctly
rounded.

| glibc | Rust | Rows | Misrounded (FMA / SSE2) | NaN payload only |
|---|---|---:|---:|---:|
| `expf` | `f32::exp` | 733 | 1 / 1 | 2 |
| `logf` | `f32::ln` | 647 | 0 / 0 | 9 |
| `log`, folded to binary32 | `f32::ln` of the two constants | 2 | 0 / 0 | 0 |
| `powf` | `f32::powf` | 970 | 1 / 1 (`product.powf(1.0 / count)`, intuition.rs:457) | 32 |
| `exp` | `f64::exp` | 733 | 0 / 0 | 2 |
| `log` | `f64::ln` | 647 | 0 / 0 | 9 |
| `exp2` | the decay's `2.0f64.powf` | 419 | 0 / 0 | 0 |
| `sin` | `f64::sin` | 878 | 4 / 4 | 4 |
| `cos` | `f64::cos` | 878 | 3 / 2 | 4 |
| **all** | | **5,907** | **9 / 8** | **62** |

The decay's 419 rows are correctly rounded under both `exp2` (release) and `pow` (debug), and the two constant `ln`
receivers under both the fold and `logf`.

**The 18 binary32 midpoint arguments** (calls 2.1.0's `logf` and `powf` make, at the hardest arguments to round, so
outside the headline). glibc returns the correctly rounded binary32 on 8 in both variants (`logf` 5 of 8, `powf` 3 of
10), and plain narrowing on 9. glibc and plain narrowing miss different sets. Both miss 5 arguments, and there glibc
returns exactly plain narrowing's wrong value (`logf` 0x41178feb and 0x4c5d65a5; `powf` 0x1416a3f7 at 0.16, 0x13874d6d
and 0x3ffd702c at 1/3). glibc alone misses 5, where narrowing is right, and narrowing alone misses 4.

**972 f64-tier rows with no 2.1.0 counterpart**: the f64 twins of 2.1.0's binary32 sites (environment.rs:228,
intuition.rs:457, traits/ocean.rs:135, physiology.rs:157) and the `f64::powf` rows other than the decay's. They are
measured for reference only: `pow` misrounds 1 (FMA) / 2 (SSE2) of 956, and `exp2` (14 rows) and `log` (2) none. The
pow variant split, `pow(f64::MAX, 0.5)`, belongs here, not to 2.1.0.

**The exact lowerings** (`ceilf`, `ceil`, `roundf`, `round`, and `fmod` with rem_euclid's add) differ on 0 of 1,862
class-A rows; 48 `rem_euclid` rows differ in a NaN's payload only.

**The hook check.** gen.py's math model, rerun under `as_2_1_0()`, against math.tsv's 23,781 rows: 23,673 unchanged; 104
changed with their inputs kept, each to the direct recomputation's exact bits (94 of them differing from the reference
in a NaN's payload only); 4 changed downstream (`f64::as_f32`), each new input a result the rerun's glibc hooks
returned; 0 bypassed; 0 MPFR calls outside the tier's hooks. gen.py's `math_rows` calls `T64.sin` / `T64.cos` since
M0 part 2b, so KNOWN_BYPASS is empty. For the rerun, `mpfr_ref._call` is swapped for a tripwire that counts every MPFR
transcendental called outside a hook, so a bypass is refused where it happens: M0 part 2b's review found that one
feeding only a downstream row passed when the check read bypasses from glibc's bits alone (a scratch gen.py feeding
MPFR's sin and cos into the `f64::as_f32` rows gave 0 differences and "the hook check agrees"); with the tripwire that
copy exits 1 (`f64::sin` and `f64::cos` called 878 times each outside the hooks). The self-test (739 checks) makes each
of the check's rules refuse on a model and a model libm of its own, the tripwire's on a bypass that feeds only
downstream rows and on one where glibc agrees with MPFR.

**For the port.** The port is gated at 0 ulp against MPFR, so on these rows its bits differ from 2.1.0's exactly where
glibc misrounds: 9 (FMA) or 8 (SSE2) of 2.1.0's calls and 10 of the 18 midpoint arguments, besides the 62 rows whose
NaN payloads differ and which the harness matches. Class F is measured, never gated (plan §6.1); its report goes into
ADR 012 at M11. Not modelled: glibc's FMA4 variants (no FMA4 host), other glibc versions, a consumer build that inlines
a 2.1.0 call with a constant argument and folds it, and the siblings' own libm calls behind the bridges.

`--report` takes about 1.4 s and runs without `rust-old/` (§7).

## 7. D17, the spec's facts (M0 part 2b, 2026-12-07)

`scripts/oracle/spec_facts.txt` holds 373 facts from `rustsrc.py`'s 25 readers, 506,511 bytes. The largest readers
are `public_items` (229,661 bytes over 58 facts), `rust_tests` (81,741) and `float_literal_sites` (66,894)
(`spec_facts.py --stats`). By reader: `rust_tests` 61 facts, `doc_fences` 60, `const_items`, `float_literal_sites`,
`clamp_call_sites` and `public_items` 58 each, `bench_run` 2, and one each for the other 18 readers. The facts are:
- the layout, the 63 const items, float literals, clamps, core constants, `clamp_or` calls, float-method sites and
  code lines;
- every public item, with its normalized signature, attributes, cfg chain and owner, plus the private types and fields
  serde needs;
- every unit, integration and doc test, with its cfg and attributes;
- every criterion bench id, with its fn, cfg and modules;
- the example, `Cargo.toml`, and 2.1.0's two bench runs from `bench-history.csv`.

**`spec_facts.py --check .`** recomputes every fact from `rust-old/` and exits 0 in about 5 s: 0 differences, and the
record byte-exact. Its tools, run from the record without `rust-old/`, ask only recorded facts: `gen.py --check` 371,
`rustsrc.py --self-test` 371, `--report` 367, `libm_model.py --report` 177 and `--lowerings` 2; together 372 of the
373. `BHAVA_SPEC=check libm_model.py --lowerings` asks 3. The self-test has 67 checks.

**Without `rust-old/`** (a copy of the tree without `rust-old/`, `build/` and `.git`, with `tests/golden/` removed):
- `gen.py --write .` then `--check .`: 0 differences, and the 4 golden files, `src/constants.cyr`, `src/main.cyr`,
  `tests/parity_const.cyr` and `digests.txt` are byte-identical to the real tree's;
- `rustsrc.py`'s self-test (194 checks) passes, and `libm_model.py --lowerings .` and `--report .` run, the report
  byte-identical to the real tree's;
- `spec_facts.py --check .` refuses (exit 2), and `BHAVA_SPEC=check libm_model.py --lowerings .` refuses (exit 1).

**`--check` catches the tampering tried** on copies with `rust-old/` copied:
- a record line changed, deleted or added (DIFFERS, MISSING, STALE), with the tools that then fail named; a CRLF or a
  byte-order mark in the record;
- a spec edit that changes a fact: `DEFAULT_MEMORY_CAPACITY` 64 → 999 (DIFFERS `const_items('mood/memory')`), a renamed
  zodiac test (DIFFERS `rust_tests('src/zodiac.rs')`), actr.rs:55's `.exp()` → `.exp2()` (DIFFERS
  `float_method_sites()`, and check-mode `--lowerings` fails);
- a spec edit that changes no fact, such as intuition.rs:456's `let product: f32` → `f64` or a comment appended to a
  file: `--check`'s step 4 (`BHAVA_SPEC=check libm_model.py --lowerings`, which holds `rust-old/src` to
  SPEC_SHA256; `scripts/oracle/README.md` lists the four steps) fails on the digest (before step 4 existed, the
  receiver change passed);
- a tool that reads `rust-old/` outside a fact, located to its line; a tool that fails partway; a missing required
  tool.

**The inventory against the plan.** Every count agrees but the code lines: 11,237 library code lines, M3 1,284, two
fewer than the plan's first 11,239 and 1,286, which counted mood/mod.rs's `#[cfg(test)]` and `mod tests;` (test
wiring). The rest: 1,487 tests (1,362 unit, 35 integration, 90 doc: 89 plus 1 `no_run`; macros.rs's `ignore` fence and
8 `text` fences are not tests); 170 benches, the exact ids of the 2026-12-04T19:42:37Z run; 549 public functions and
methods, 90 structs, 36 enums, 25 constants; 128 serde types, 121 public and 7 private. The bench attribution needs
glob imports scoped to their block (`use bhava::intuition::*;` in `bench_intuition`): without that, M2, M6 and M7
read 19 / 22 / 18 instead of the plan's 17 / 20 / 21.

## 8. The f64 tier's generator: `gen_f64.py` (M0 part 2b, 2026-12-07)

`scripts/gen_f64.py` (2,851 lines; `scripts/oracle/README.md` has its rules in full):
- **Rules and refusals.** ADR 012 Decision 4's line rules (the `# f32` signature, `: f32`, `f32_from(<decimal>)`, the
  `crf32` wrappers, the names, float `BHV_` constants), with strings, the shared files, `src/main.cyr` and every
  `_data.cyr` and `_shared.cyr` left untransformed. Every mode refuses what the transform cannot carry, a CR or
  non-ASCII code, a line whose twin passes 120 characters, vendored and f32-only shared names, the stdlib's
  transcendentals and `f64_min` / `f64_max` / `f64_round`, a `const`, `enum` or `#define` in a tier module, a module
  in no bundle, and, through the type-aware check, the silent forms of §9.
- **`--self-test`** passes, two runs byte-identical: the sample's 160 lines and their fixpoint, 127 refused, 4 suite
  and 14 accepted forms, strings, includes, `--file`'s header, this checkout's 214 shared names, 4 doctored shared
  files, 15 `--check` and write steps and 9 `--file` steps on a scratch tree, and 5 compiler outputs.
- **`--check .`** passes: 0 tier modules, 6 shared files, 0 twins (`TWINS_REQUIRED` is empty: ADR 012 Decision 3).
- **`--build`** compiles the f32 tier, the f64 tier and `[lib.dual]` with the sample, 65,584 bytes each, 0 warnings,
  in about 0.6 s (65,552 at part 2b: chrono's joining the stdlib list at part 3b adds the 32, measured without it).
- **`--file IN OUT`** (M0 part 3b, for probe P11, §14.4) transforms one f32-tier file with every rule checked. A
  relative IN or OUT is taken from the root, not the working directory. The twin's header is two lines,
  `# <OUT's basename> — the f64 twin of <IN from the root>, GENERATED by scripts/gen_f64.py --file.` and
  `# Do not edit: change the f32 source or the transform.`: the first is 62 + len(basename(OUT)) + len(IN from the
  root) characters (P11's: 62 + 20 + 33 = 115) and the second 54. A line past 120 is refused (exit 1, nothing
  written), and so is an OUT that is its IN, spelled any way or hard-linked (exit 2). The self-test's 9 `--file`
  steps run it on a scratch tree from another directory: relative, absolute and dotted paths, each twin the header
  then the transform, a first line of 120 accepted and of 121 refused, and a broken source and an OUT that is IN (by
  path or by hard link) writing nothing. Each of 12 mutants of the path and header code fails it, and so does one
  without the hard-link test.
- **Against sharira's twins.** On sharira 2.1.1's 16 tier modules (10,208 lines, prefixes renamed), the transform
  reproduces sharira's committed `src/f64/` twins on every code and string line. 53 comment lines differ, where bhava's
  policy also renames type and helper names (rerun for this record).
- **A probe module** of five 2.1.0 transcriptions (`apply_decay`'s factor and blend, `wind_chill`, circadian
  `alertness`, intuition's geometric mean, an f64 island) and its generated twin compile warning-free and give MPFR's
  bits in both tiers, 14 of 14, identically on ELF, aarch64 and PE; the island gives the same bits in both tiers. In a
  scratch tree with it as a tier module and a suite, write mode, `--check`, `--build` and both suites under
  `cyrius test` pass, and every failure path (a stale, CRLF, orphaned or missing required twin, a P1-04.40 form, a
  broken shared pair) exits 1.
- **The audit.** On jantu 2.0.1's 23 and sharira 2.1.1's 16 tier modules with their suites (prefixes renamed), the
  type-aware check refuses nothing in library code. In sharira's suites it found a latent bug, tests/gait.tcyr:365's
  `assert(f32_from(0.0) < glh && …)`: an integer comparison of bit patterns in the f32 tier, so a negative `glh`
  passes. Stripping `f32_from` from each of 595 literal right operands of an f32 operator, one at a time, the check
  catches 593 (jantu 413 of 413, sharira 180 of 182; both misses follow sharira's unmarked `_shar_to_radians`). On
  1,395 sibling `src/**/*.cyr` files with float code, the truth rule adds no refusal.
- **Mutations.** The self-test fails on each of 40 mutations of the first script and 58 of the second; of 33 more on
  the whole-operand and truth rules, 31 fail it and the 2 that pass are equivalent on valid code. A review's 20 further
  mutants left 5 that change a verdict on valid code (the truth rule's f32-fn, additive-chain, `,` and `;` terminator
  and f64 `!` cases); four self-test forms now pin them (127 refused). Mismatched brackets, which do not compile,
  ended in a Python traceback: `brackets()` now maps every opener a closer skips over to itself, as its docstring
  says, so the check reads past them.

## 9. Compiler facts measured at M0 part 2b (2026-12-07)

Scratch probes on cyrius 6.7.18, x86_64, compiled and run. Probe P0 (§14.1, M0 part 3b) now pins every form here on
x86_64 ELF, aarch64 and PE, and corrected this section where marked (*corrected 2026-12-08*). `gen_f64.py --check`
refuses each mixed-precision form below in tier code, except an integer into a float slot (below), most of whose forms
it accepts (an open finding).

**Mixed precision.** Of 18 mixed-precision forms in one probe (`x`, `y`: f32, `d: f64`, `f` an `# f32` fn), only three
warn: `d < 1` and `0.5 < x` ("comparison mixes f64 and integer operands") and `x + 0.25` ("f32 arithmetic with a
non-f32 right operand"). The other 15 compile with no warning:
- comparisons: `x < 0.5`, `x == 0.5`, `x < 1`, `x < 0`, `d < 0` and `x < d`;
- an `# f32` fn's bits as an operand: `f(x) < f32_from(0.5)`, `f(x) > y`, and `m * x` with `var m = f(x);`;
- `x % x` and `if (x)`;
- slot crossings: `var e: f64 = x` and `var f: f32 = d`;
- returns: a `: i64` fn returning an f64 local, and a `: f64` fn returning an f32 local.

Run on discriminating values, ten of them give a wrong value: `x < 0.5`, `x == 0.5`, `x < 1` and `x < d`;
`f(x) < f32_from(0.5)` and `f(x) > y` (integer comparisons of the bits); `m * x`; `if (x)` at −0.0 (true);
`var e: f64 = x` and the `: f64` fn returning an f32 (the bits copied). `x % x` is the integer remainder of the bits
(P1-14). `x < 0` and `d < 0` happen to be right (an integer 0's bits are +0.0), `var f: f32 = d` rounds correctly, and a
`: i64` fn's f64 bits bound to an f64 read back as the value.

**Duplicates** (*corrected 2026-12-08*, P0-09; this said duplicate enum members, globals and structs compile silently).
They are silent only when they agree, or when a redeclared global's earlier initializer is computed (it still runs,
once and in order; only its result is discarded). A conflicting fn, enum member or constant global warns, and the last
definition wins at every use, uses compiled before it included; a fn of another arity and any second `const` are
refused. A struct redefined with another size, a renamed field or a changed 4-byte field type warns, and the **first**
definition wins; one with only an 8-byte field's type changed (among i64, u64, f64 and `*T`) is silent, and the first
definition's type governs every access.

`gen_f64.py`'s own probes measured more, each silent unless noted:
- `x < n` (n: i64), `x > K` (an integer const), `(a + b) < 0.5` and `*v < 0.5` (v: `*f32`) compare with the wrong
  value; `n * 2 < x` and `n & 1 < x` are wrong integer comparisons;
- `f32_from(0.0) < g`, `(f32_from(0.5)) < x` and `-f32_from(0.5) < x` are integer comparisons, while
  `a * f32_from(2.0) < b`, `a - f32_from(1.0) >= b` and `f32_from(0.5) * a < b` compare floats: inside a chain a
  builtin's result is a float operand;
- each of 19 f64 builtins but `f64_from` compares as its argument is typed: on an untyped `u`, `f64_floor(u) < e`
  compares integers, with a "mixes f64 and integer" warning; `f64_from(n) < e` compares floats;
- a chain tested for truth tests its bits (−0.0 is true): `if (a * b)`, `while (a - b)`, a `for` condition,
  `a * b && n > 0`, `n > 0 && -x`;
- `var w: f64 = a * b` (f32 operands) and a `: f64` fn returning `a * b` copy the bits; an `# f32` fn returning `d * e`
  hands its caller the binary64's bits, of which an f32 reads the low 32 (*corrected 2026-12-08*: P0F-08.04–.06, where
  `return 0.1` gives 0x9999999a);
- `var u = -x;`, `(x)`, `v[i]`, `*v` and `f64_sqrt(d)` make an untyped `u` an integer (a name, a field, a float const
  and a `: f64` call keep their type);
- `*v` of a `*f64` is an integer operand (`*v < h` is wrong, with a warning; `*v < 0.5` warns too), and `*v += a`
  through a `*f64` is integer arithmetic (with a warning); `v[0]`, and loads and stores through `*v`, are exact;
- the operator levels, loosest first: `||`; `&&`; one comparison (a chain is refused, as in Rust); `+ - & | ^`;
  `* / % << >> >>>`; the unary prefixes; left to right within a level (`n & 2 == 2` is `(n & 2) == 2`, `a + b << c` is
  `a + (b << c)`). P0 measures each operator beside `+` and `*` in both orders (P0F group 11). Rust groups a text
  differently wherever shifts or bit operators meet arithmetic or each other: `a & b + c`, `a + b << c`, `a | b ^ c`,
  `a | b + c`, `a << b * c`, `a >> b - c`; so a transcription parenthesizes every such mix (CLAUDE.md). Rust's integer
  `!` is Cyrius `~`; Cyrius `!` is logical (`!5` is 0, `~5` is −6).

At the review (M0 part 2b), more forms, in scratch probes compiled the same way (`n`: i64, `a`: f32, `h`: f64, `v`:
`*f64`):
- arithmetic warns when its right operand's type is not its left's: `x + n`, `x + d`, `x * f(x)` ("f32 arithmetic
  with a non-f32 right operand"), `d + n`, `d * x`, `0.5 * a` ("f64 arithmetic with a non-f64 right operand"),
  `n + d`, `*v + h` ("integer arithmetic with an f64 right operand"); an integer left of an f32 (`n * x`) is silent;
- a comparison warns when an f64 stands left of a non-f64 (`d < x`, `d > n`; `d < 1` and `0.5 < x` above, but not
  `d < 0`) or an integer left of an f64 (`n < d`, `n == d`, `*v < h`, `*v < 0.5` through a `*f64`); `x == d` and
  `n < x` are silent. No comparison with an f32 left operand warned in any of these probes.

**Integers into float slots** (*added 2026-12-08*: P0's p0_forms, groups 07 and 08, the same on x86_64 ELF, aarch64
and PE). An integer keeps its bits in every float slot. An f64 slot keeps all 64 bits. An f32 field or element keeps
the low 32, and a store into one by `=` is 4 bytes wide (P0F-07.16, .18, .26, .28–.30); an f32 variable, parameter or
return value keeps the whole 64-bit word, of which an f32 operand reads the low 32 (n = 0x1122334455667788 stays whole
in `var f: f32 = n`, `f(n)` and an `# f32` fn's `return n`: P0F-07.31–.32, P0F-08.12). The warning "an integer stored
into an f64/f32 slot keeps its integer bits (write a float literal)" judges only a value that is wholly one integer
literal or a literal's negation, or one integer const or enum member, and fires only when that value is nonzero with
magnitude below 2^52 (a hex literal's value is its bits read as a signed i64): for 7 into a variable (declared,
assigned or a typed global's initializer), a fn's parameter, a field (a struct literal's too) and an element written
`v[i]` or through a `*f32`; and into a variable for 2^52 − 1, −7, −(2^52 − 1), 0xFFF8000000000000, 0xFFF0000000000001,
a const, an enum member and the binary32 pattern 0x3F800000 into an f32 (P0F_07_13–15, _21–25, _33, _37, _49–54,
_60, _62–64; five `run` facts pin what they compute). A float parameter's default refuses any such integer value,
`(7)`, `3 + 4`, `K`, `-K`, `E` and `-E` included (P0F_07_67); 0 and a magnitude of 2^52 or more are taken silently.
Silent, each keeping its bits: an integer variable, as a parameter in every slot, assigned, and in a struct literal's
field (P0F-07.10–.12, .16–.19, .26–.27, .31–.32, .65–.66, P0F-08.08–.09, .12), a local or a global into a variable
(.55–.56, .47); a literal returned, or stored through a `*f64`'s `*v` (P0F-07.20, P0F-08.10–.11); `(7)`, `3 + 4` and
`-K` (P0F-07.41–.43), and `(7)` in a struct literal (.61); a value of magnitude 2^52 or more (.34–.36, .44, .46, .48);
0, which is right (.45); a literal passed to a builtin's float parameter, which computes on its bits: `f64_sqrt(4)` is
2^-536 and `f64_floor(7)` is +0 (.57–.58). `f64_from(7)`, whose parameter is an integer, is 7.0 (.59). `f32_from` of an
integer converts nothing, reading its bits as a binary64: `f32_from(7)` is +0 (.38–.40); Rust's `n as f32` is
`_bhv_of_int(n)`. `gen_f64.py --file` accepts most of the silent forms (an open finding): an integer variable in any
slot, `(7)`, `3 + 4`, `-K`, `-E`, a literal of magnitude 2^52 or more, `return 7` from a `: f64` fn, `*v = 7` through
a `*f64`, and a literal passed to an f64 builtin; it refuses any hex literal, a literal returned from an `# f32` fn, a
literal passed to an f32 builtin, and `f32_from(n)`.

**Line ends.** A CRLF after a `#` comment hides nothing, but a CR with no LF after it ends no line, so after a comment
it hides the code that follows it, up to the next LF: `# c\rvv_a = 7;` leaves `vv_a` at 1, and a declaration hidden that
way is an undefined variable. A lone CR outside a comment acts as whitespace. Measured by several independent probes
(this record's gave exit codes 7, 1 and 7). `gen.py`'s docstring and the oracle README said a CR at the end of a comment
line hides the next line; both are corrected.

**Also:** a per-item `private fn` does not compile (`public fn` does), and `cyrius lint` counts a line's characters,
not its bytes.

## 10. The Unicode tables: `gen_ucd.py` and the UCD 18.0.0 extracts (M0 part 2c, 2026-12-07)

**The version.** Rust 1.100.0's library text (the `rust-lang/rust` tag `1.100.0`, fetched and read as text, never built)
sets `core::char::UNICODE_VERSION` to `(18, 0, 0)` (`unicode_data.rs:148`, through `unicode/mod.rs:40` and
`char/methods.rs:110`). The UCD 18.0.0 files (final, `https://www.unicode.org/Public/18.0.0/ucd/`, dated 2026-05-19 to
2026-08-07) are the data that tag was built from: run through its table generator's rules
(`src/tools/unicode-table-generator/src/main.rs:150–225`), they give exactly the tables `unicode_data.rs` ships, for
Alphabetic, Case_Ignorable, Lowercase, Uppercase, Lt, N and White_Space, and the 1,482 non-ASCII entries of its
`to_lower` map (a verifier's decoder of `skip_search`, `bitset_search`, the white_space map and `LOWERCASE_LUT`,
transcribed in Python from the text, reproduces the file's own header counts first).

**The extracts** (`scripts/oracle/ucd/`; jantu's method, ADR 014 Text 1). Each section keeps its source's lines 1–8 and
names its section, line range, URL and the whole source's sha256; an independent check found every body byte-identical
to its named range and every data line of the property anywhere in the source inside it:

| Extract | Source, lines | Data lines | Code points |
|---|---|---|---|
| `WhiteSpace-18.0.0.txt` | `PropList.txt` 10–24 | 11 | 25 |
| `Alphabetic-18.0.0.txt` | `DerivedCoreProperties.txt` 267–1491 | 1,220 | 160,254 |
| `Cased-18.0.0.txt` | `DerivedCoreProperties.txt` 2900–3085 | 180 | 4,797 |
| `CaseIgnorable-18.0.0.txt` | `DerivedCoreProperties.txt` 3089–3620 | 524 | 2,890 |
| `Nd-18.0.0.txt` / `Nl-…` / `No-…` | `extracted/DerivedGeneralCategory.txt` 3371–3446 / 3450–3468 / 3472–3547 | 72 / 15 / 72 | 770 / 562 / 915 |
| `SpecialCasing-18.0.0.txt` | the whole file, byte-identical | 120 rows (104 unconditional) | — |
| `UnicodeDataLower-18.0.0.txt` | `UnicodeData.txt`'s rows with field 13 set | 1,508 rows (of 41,341) | — |

**The tables** (`gen_ucd.py --check`, 0 differences; `--stats`): White_Space 10 merged ranges, Alphabetic 775, N 148
(2,247 code points; equal to `UnicodeData.txt`'s Nd | Nl | No with its First/Last ranges expanded, as Rust's generator
reads N), Cased 163, Case_Ignorable 468: 1,564 ranges in the five tables M1b emits, 25,024 B as i64 pairs; Alphabetic ∪
N is 858 ranges, 161,939 code points. The lowercase map has 1,508 entries (1,482 above ASCII), one of them longer than
one code point (U+0130 → `0069 0307`); as runs of one delta it is 194 runs.

**What the data says** (each an assertion of `gen_ucd.py`, all true on 18.0.0):
- SpecialCasing has 104 unconditional rows; U+0130's is the only one whose lowercase is longer than one code point, and
  every other one equals field 13 (or the code point, where field 13 is empty). Its 16 conditional rows use After_I,
  After_Soft_Dotted, Final_Sigma, More_Above and Not_Before_Dot, tagged `lt` 7, `tr` 4, `az` 4; Final_Sigma (U+03A3,
  line 224) is the only language-free one. So the two readings of the lowercase rule ("the special row where there is
  one", ADR 014's first text, and the generator's "only when it is not the code point itself") give the same map on
  18.0.0.
- Cased is Lowercase (2,740) ∪ Uppercase (2,026) ∪ Lt (31), pairwise disjoint: Rust's `is_cased` computes exactly that
  union. 330 code points are both Cased and Case_Ignorable, in 27 ranges, 329 of them Lm and U+0345: Rust's Final_Sigma
  skips them as case-ignorable, so none counts as cased.
- No lowercase has three code points, so `str::to_lowercase`'s `[a, b, c]` arm (`alloc/src/str.rs:464`) is unreachable
  at 18.0.0. Three lowercases grow from 2 to 3 UTF-8 bytes (U+0130, U+023A, U+023E); 25 shrink from 3 to 2 bytes and
  U+212A from 3 to 1.
- Rust's fast paths below U+0100 agree with the tables for all six predicates and `to_lower`.

**Cross-checks** (all agree; none gates): selah's `src/ai_data.cyr` (rustc 1.100.0's `is_alphanumeric`, 858 ranges,
161,939 code points), bijli's 25 White_Space values, and Rust 1.100's own table header counts (non-ASCII: White_Space 19
in 8 ranges, Alphabetic 160,202 in 773, N 2,237 in 147, Case_Ignorable 2,885 in 463, Lowercase 2,714, Uppercase 2,000,
Lt 31, `to_lower` 1,482). Over every scalar value (1,112,064), `gen_ucd.load()` and `text_ref.py` each give 0
differences from Rust 1.100's decoded tables under its char methods' fast paths, and a third model built from the full
UCD files agrees with both.

**Hardening** (M0 part 2c's review): a byte changed anywhere in an extract or the README, a dropped or moved line, a
wrong total, a CRLF, a BOM, a symlink or an extra file is refused; `--dump` refuses `src/`, `lib/`, `rust-old/`,
`scripts/` and any file that is not an earlier dump; the parsers are ASCII-only (`re.A`), so Python's own Unicode tables
decide nothing. The self-test has 239 checks; 17 single-fix reverts each fail it. `.gitattributes` marks
`scripts/oracle/ucd/**` `-text`, since a CRLF checkout would fail every pinned sha256.

## 11. Rust 1.100's text: `text_ref.py` (M0 part 2c, 2026-12-07)

**Agreement.** `text_ref.py --agree`: `gen_ucd.py` and `text_ref.py`, built independently from the extracts, agree on
every scalar value for the six predicates and the lowercase (0 differences, about 13 s in one process).
`str_to_lowercase` against a transcription of `alloc/src/str.rs:441–473` and `:215–228` on Rust's decoded tables:
3,336,192 strings, 0 differences. 2,692 hand-made edge cases, each decided from Rust's text (several Σ, Σ after ASCII
prefixes of 0–40 bytes across the 16-byte chunks, every one of the 330 Cased ∩ Case_Ignorable code points in six Σ
contexts, U+0130 in strings, the 25 White_Space values and their look-alikes, `[char; N]` and `&str` patterns, the empty
needle, `lines` on bare `\r`): 0 failures. 1.5 million random comparisons against independent char-level models: 0
differences.

**Number text.**
- `{:.N}` (`fixed`): Rust's output is the exact value rounded half to even (dragon's `format_exact`; Grisu's
  `format_exact_opt` gives dragon's answer or none, and none on every exact tie). 101,376,238 calls (10⁶ uniform f64 and
  f32 bit patterns, subnormals, 72,510 constructed ties, the specials, each at precisions 0..40, and the specials up to
  65,535) against an integer exact model, a `decimal.Decimal` model and sharira's `rust_fixed` (Python's `%.*f` with the
  sign kept): 0 mismatches. A negative value that rounds to zero keeps its `-`; every NaN is `NaN`.
- `{}` of a float (`display`): dragon's `format_shortest` over decode's interval (inclusive for an even mantissa); an
  exact tie goes to the larger digits (`dragon.rs:279`), where Python's `repr` goes to even (4,206 such f64 values
  differ from `repr`, all ties). 16.9 million values (all f32 subnormals, every binade × trailing-zero count, 766,394
  values whose interval ends on a short decimal) against an exact interval model: 0 differences; a transcription of
  Grisu's `format_shortest_opt` agrees whenever it answers and gives up on all 2,310 ties tried. `rustsrc.display_float`
  (MPFR read-back, M0 part 2a) agrees on 406,117 values and is compared on every self-test run. Exact ties of `display`
  fall in the binades 2^-12..2^21 (f32) and 2^-25..2^50 (f64). bhava's four `{}` float sites are all f32.
- `{:0N}` (`pad_int`): 1,047,306 checks against a transcription of `pad_integral` and Python's `0Nd`: 0 mismatches.

**UTF-8.** `utf8_next`, `utf8_chunks`, `from_utf8_lossy`, `utf8_error` and `from_utf8` against transcriptions of
`Utf8Chunks::next` (`str/lossy.rs`), `String::from_utf8_lossy` and `run_utf8_validation` (with its word-aligned ASCII
path) and against Python's codec: every sequence of 1–3 bytes (16,843,008), every 4-byte sequence with lead F0–F4
(83,886,080), 2.1 million random 4–8-byte ones and 60,000 longer ones at every alignment: 0 mismatches. Rust's
maximal-subpart replacement is Python's `'replace'` everywhere tested. sharira's `_shar_utf8_next`, transcribed, equals
`utf8_next` on 17,498,368 windows, as ADR 014 Text 3 assumes.

**Sites.** `--sites`: 79 text sites (44 on text: str 35, String 5, char 4; the other 35 are `Iterator::find` 24, slice
`contains` 6, Vec 4, a Range 1) and 74 format placeholders (text 34, a type's own Display 18, `fixed` 8, `int_display`
7, `display` 4, `pad_int` 2, and macros.rs:23's `{:?}`, which no input reaches: all 27 `impl_display!` invocations list
every variant). Every row was re-read by hand by a verifier; one receiver (sentiment.rs:394, `&str`, not `String`) was
corrected.

**Cost.** The default self-test is one process, about 14 s of CPU (806,576 checks); `--full` is 22,433,692 checks, 271 s
of CPU in 39 s on 8 workers. The first version forked one worker per host CPU (16 here), ignoring the affinity mask; the
pool is now min(8, half the CPUs this process may use).

## 12. chrono 0.4.45: `rfc3339_ref.py` (M0 part 2c, 2026-12-07)

**The reader.** 2,533 inputs, each with the result derived by hand from chrono's text (every White_Space code point and
22 look-alikes at 33 positions, separators, 1–4-digit and signed years, year 0 and the range ends ±1, field limits, Feb
29 in century years, leap seconds with offsets, fractions of 0–30 digits, `Z` / `z` / `UTC` in any case, offsets with
and without colons, U+2212, out-of-range offsets, trailing input, non-ASCII digits): 0 differences. Expected: 752
accepted, 1,357 Invalid, 192 OutOfRange, 138 TooLong, 98 TooShort, 11 Impossible. A second transcription of chrono on
`str` slices agrees on 900,000 seeded grammar and mutation inputs and 200,000 raw strings. Only five kinds come out of
`read()`: NotEnough and BadFormat cannot. chrono checks in this order: a setter's OutOfRange at its item, then TooLong,
then the date's OutOfRange, then the offset's, then Impossible.

**selah's reader differs from chrono in one class:** it accepts the 11 Impossible inputs, the instants an offset moves
past chrono's range (`+262142-12-31T23:59:59-00:01`, `-262143-01-01T00:00:00+00:01`), and nothing else in the 2,533 or
the 900,000. ADR 014 Time 2 now has `time.cyr` add that check.

**The writer and civil dates.** An independent writer (from `formatting.rs`, civil dates from Python's ordinals):
300,000 instants in years 1–9999 (also against `datetime.isoformat`), 300,000 leap seconds, 200,000 over chrono's range
and 200,000 over the whole i64, and named years from −10,001 to +2³¹: byte-identical. All 1,140 of selah's recorded
writes re-derived independently match. `civil_from_days` / `days_from_civil`: 7,300,003 days exhaustively near the edges
and 2.2 million sampled, 0 failures. `MIN_SECS` −8,334,601,228,800 is −262143-01-01, `MAX_SECS` 8,210,266,876,799 is
262142-12-31T23:59:59.

**Differences.** `sub` against an independent model: 150,000 pairs over chrono's range (a leap second on either side in
40% each), exact away from leap seconds and antisymmetric; chrono's own leap cases, its 7-row Time − Time table, and
constructed ones hold. One quirk M1b must keep: `00:00:00.5` minus the previous day's `23:59:60.5` is 0 s, since the
leap adjustment does not fire across midnight, so `apply_decay` sees no elapsed time there. Over the whole i64 some
differences inside `TimeDelta`'s bounds are refused, because chrono first requires the days' part alone to fit
`try_days`. `num_microseconds` is None past ±(2⁶³ − 1) µs, about 292,277 years, which is inside chrono's 524,285-year
span: `apply_decay`'s millisecond fallback (mood/types.rs:329–330) is reachable between two valid times (MAX − MIN gives
ms 16,544,868,105,599,000).

**Sites and cross-check.** `--sites`: 33 chrono sites (18 imports, 4 `Utc::now` clock reads, 11 methods), 4 DateTime
subtractions, 6 DateTime fields in 5 structs, each re-read by hand. `--xcheck`: selah 1.0.2's 1,169 recorded rows (1,140
writes, 19 reads, 8 ParseError refusals, 2 non-string refusals) all agree; the file is identical at selah 1.0.0–1.0.2.
The self-test has 1,581,446 checks (about 7 s).

**Open for M1b and the maintainer.** chrono's type can hold a leap second after a second other than :59
(`with_nanosecond`, or `from_local_datetime` at an offset that is not whole minutes); 2.1.0 never makes one, but a
caller could pass one to an `_at` function, and `BhvTime` cannot hold it (ADR 014 Time 1, ADR 009 row 16's open items).

## 13. The gates: `scripts/gates.sh` (M0 part 3a, 2026-12-07)

`scripts/gates.sh` is sharira 2.1.1's gate adapted to bhava's tooling (plan §5 step 8, §7), in seven sections: the
lock; the reference (the corpus written and checked, MPFR, the vendored set, `cr_verify.py --quick` on three targets
and its tamper self-test, D17's record, `libm_model.py`, `gen_f64.py`, the text and time oracles, `litlen.py`); the
build and bundle; the parity corpus on ELF, ELF `--bounds`, PE and aarch64; bench, fuzz, coverage, the per-file
hygiene loops, vet and the audit; the probes on three targets; and the bookkeeping. A step whose tooling has not landed
SKIPs with the milestone that brings it (the optional dependencies' lock, `vendor_fmtf.py`, the bundles past `[lib]`,
the example, coverage, the upstream ledger, surface parity, the Rust-test ledger, the range-edge sweep).

**Cost.** The whole run takes 107 s on this host (the `--ci` fallback, ELF only, 92 s): `cr_verify.py --quick` on
three targets 35.8 s, `spec_facts.py --check` 22.4 s, `text_ref.py --self-test` 14.8 s, `--agree` 12.0 s,
`rfc3339_ref.py --xcheck` 7.4 s; everything else is under 3.1 s a step. Every step's output is kept in
`build/gates/steps/` (29 files), and a failing step prints its own last 20 lines.

**CI is the gate.** `.github/workflows/ci.yml` runs the script whole on ubuntu-latest: Python 3.14, MPFR, qemu-user,
wine registered through binfmt (jivanu's recipe, `WINEDEBUG=-all`), and kimiya 2.0.1, selah 1.0.2 and bijli 2.0.1
fetched beside the checkout, each tag held to its recorded commit. So CI is not the subset plan §11 warns of; `--ci`
remains for a host without qemu or wine. The workflow has not yet run on a GitHub runner: its sibling fetch loop was run
under bash against `file://` copies of the three repositories, and the rest follows jivanu's working CI.

**Fault injection, three rounds**, each fault in a replica of the tree (rsync with `.git`, the siblings linked beside
it), one wine or qemu run at a time:
- *Round 1* (17 faults and extras). Caught: a changed digest, a stale committed generated file, a changed fact, a byte
  of a UCD extract, a mixed-precision warning in a suite (by the warning count: `cyrius test` itself exits 0), a
  failing assertion, an undocumented fn, a lint warning, a staged file, a changed probe reference, a traceback that
  exits 0, a missing sibling, a truncated PE log (rerun once, then pass; every time, fail), a static-data advisory, an
  edited bundle and an f32-convention break. A changed golden row is regenerated by `gen.py --write`, as D2 intends.
  Escaped, then fixed: an edited `lib/` file (the first build re-vendored `lib/` before `cyrius deps --locked` ran: the
  lock is now checked first, and the run stops there); a fuzz step that ran no harness; a PE truncation in a suite other
  than the last; suites, benches and hygiene files outside the flat globs; one shared step log; and `rfc3339_ref.py
  --xcheck` gating on selah's recorded Rust output, against ADR 014 (a differing row is now counted, exit 0).
- *Round 2* (12 faults, round 1's catches again, extras). Caught: the `lib/` edit (stopped at the lock, the edit kept),
  the empty fuzz run, a PE cut in the first suite (rerun, pass; every time, fail), new suites and benches in
  subdirectories (counted), a misformatted suite helper, a `--bounds`-only parity change under `--ci`, a selah row
  changed at its tag (reported, not gated) and one it cannot model (fails), ten ways of pointing `OUT` outside the
  repo, a `doc --check` read error, a UCD byte (each failing step's own lines shown), `rust-old/` removed (the
  `spec_facts.py --tools` branch: 8 tools from the record, 0 problems), a sibling without its tag. Escaped, then
  fixed: a plain directory standing in for `../bijli` was read as verified (a sibling must now be a git checkout, read
  at its tag). The review found, and this part fixed: `gen_ucd.py`'s self-test ran git in the caller's environment (an
  inherited `GIT_DIR` committed into another repository: every git call now runs without `GIT_*` variables, system or
  global configuration, or hooks); tags are names and can move (each sibling file is now pinned by sha256, and CI
  checks each tag's commit); the cross-checks' verdicts were not required; wine's diagnostics could reach the PE log;
  the parity summaries were not counted per harness; `OUT` could land in `src/`; a stale generated file was repaired
  in place, so a second run passed.
- *Round 3* (spot checks of round 2's fixes): a stale `src/constants.cyr` is named, left stale (every later run fails
  too) and caught by `gen.py --check` and `distlib --check`; a parity harness that prints no summary fails; `OUT=src`
  is refused; a plain `../bijli` is unverified.

**Open.** A silent mixed-precision form in a shared file (`if (x < 0.5)` on an f32 in `src/mathx.cyr`) passes every
step: `gen_f64.py --check` applies its operand rules to tier modules only (ADR 012 Decision 5), so the shared files'
f32 helpers rest on their parity rows; it joins part 2b's open `gen_f64.py` findings. Once `rust-old/` is gone,
`spec_facts.py --tools` checks the record's form and every tool, but a hand edit of an answer that keeps every tool
running passes: the record is then the spec, edited deliberately or not at all.

## 14. The toolchain probes: P0, P2, P8 and P11 (M0 part 3b, bite 1, 2026-12-08)

Four probes and the harness that runs them. `bash scripts/probes/run.sh` builds and runs each on x86_64 ELF, aarch64
(qemu-aarch64 11.1.4) and x86_64 PE (wine 11.23), so each is part of the gate (§13). Each was written, then hardened
over seven rounds: a fixer injected faults into a scratch copy, an independent re-verifier tried to refute the fix,
and from the fourth round a verifier did the same to the harness. The six probes (P1's too) run on the three targets
in about 40 s. Every rule CLAUDE.md states about the language rests on a pinned line or fact here; what a probe
measured only in scratch is named as not pinned.

### 14.1 P0, the language facts: `p0_lang.cyr` and `p0_forms.cyr`

**`p0_lang.cyr`** (1,509 lines, with `p0_lang_cr.cyr` for the lone-CR fact) pins the facts behind CLAUDE.md's
"Toolchain facts at the pin" and the f32 conventions, in 15 groups: typed pointer arithmetic (P0-01), array reserves
(02), struct layout (03), `&p.f` refused (04), struct-call field stores (05), attribute placement (06), `#inline` (07),
refused forms (08), duplicates (09), `Result` payloads (10), closures over floats (11), the f32 conventions (12), line
ends (13), by-value copies (14) and `alloc_reset` (15). The default build prints 88 lines, identical on the three
targets (where a stack frame differs by target, the line states a claim that holds on all three).
`p0_lang.compile` lists 64 facts over 47 names: 10 refuse, 29 warn, 8 clean and 17 run. The run facts (17
references, 38 lines) pin at run time which duplicate wins (fn, const fn, enum, global, a struct's size, a struct
field's type), that an earlier computed initializer still runs, the closure forms, `x * 0.5`, binding a `Result`
payload, typed `p - n`, and four accepted `#inline` shapes. What it corrected in CLAUDE.md, each pinned:
- `p + n` and `p - n` on a typed pointer step n · sizeof(T) for any integer n (`typed - base` scales `base`); `*T - *T`
  is an element count; a typed pointer copied by name into an untyped `var` steps bytes (P0-01.08–.15, run P0_PTR_SUB).
- `var buf[N]` is N bytes only inside a fn; a bare top-level `var g[N]` reserves N i64 slots (P0-02.03, .06, .08–.09).
- An attribute before any declaration but a fn (`var`, `const`, `struct`, `enum`) attaches to the next fn
  (`#deprecated` too; three warn facts).
- `#inline` takes a body of at most 32 tokens (two statements, or none returning, are fine) with no control flow,
  loop, `var` or `defer`, in a fn of at most 2 parameters, none `*T` or a by-value struct, with no defaults; otherwise
  it warns, naming the reason (P0-07, 12 facts).
- Duplicates are silent only when they agree, or when a redeclared global's earlier initializer is computed (it still
  runs, once and in order: run P0_DUP_RUNS). A conflicting fn, enum member or constant global warns, and the last wins
  at every use, uses compiled before it included; a fn of another arity and any second `const` are refused. A struct
  redefined with another size, a renamed field or a changed 4-byte field type warns, and the **first** wins; one with
  only an 8-byte field's type changed (among i64, u64, f64 and `*T`) is silent, and the first definition's type governs
  every access: after `{ a; b; }` then `{ a; b: f64; }`, `b + b` is an integer add (P0-09.24–.25).
- No struct value of any size is a `Result` payload: a 16- or 24-byte struct's payload is its first word alone, and a
  struct bound to it reads through that word as an address (P0-10.04–.12, run P0_RES_BIND).
- A closure's captured f32 left of `*` multiplies the bit patterns as integers, silently (P0-11.01: the whole 64-bit
  product lands in the f32's slot); a captured f64 does the same with a warning; copied into a typed local first, both
  are right (run P0_CLO_*).
- An f32 local's 8-byte slot keeps the whole word it was given; arithmetic reads the low 32 bits and writes a clean
  word (P0-12.09–.10). `x * 0.5` on an f32 reads the literal's low 32 bits: 1.5 · 0.5 is 0 (run P0_F32_LITERAL).

Not pinned: the hashmap seed, CR LF, whether an accepted `#inline` inlined (only the build's DCE note shows it, one more
unreachable fn per fn inlined at every call: 498 against 497 on ELF, 471 against 470 on PE), and what an `: i64` fn
with no `return` returns. **Upstream candidate** (part 3c): cyrius's struct-redefinition check compares a field's kind
only for fields narrower than 8 bytes (`_struct_same_layout`), so an 8-byte type change is silent, against cyrius's own
CHANGELOG ("warns on any field type change").

**`p0_forms.cyr`** (2,670 lines) re-measures §9's mixed-precision forms, CLAUDE.md's "Most mixed-precision forms are
silent" and "Call results as operands", and the operator levels, each form in its own fn written as a tier module
would write it. Its warning-free default build prints 188 lines, identical on the three targets: 95 show a wrong value,
59 a right one, and 34 are operator-level lines (an expression and its two groupings). Its groups: an f32 beside a
literal or an integer in a comparison (01), an f64 beside an integer or an f32 (02), a call's result as an operand
(03), an f64 builtin's result as a comparison's whole left operand (04, 18 builtins), arithmetic (05), truth tests
(06), a value into a slot of another type (07), returns (08), an untyped `var` (09), derefs through `*f32` and `*f64`
(10) and the operator levels (11). `p0_forms.compile` lists 77 facts: 62 one-name warn facts (each one warning line
with its full text), 2 refuse (a chained comparison; a float parameter's integer default), 1 clean, and 6 run facts,
each paired with a multi-name warn fact, which pin on every target what 28 warned forms compute (six references, one
line per form). What it established is in CLAUDE.md and §9: the integer-slot rule (§9, "Integers into float slots"),
`f32_from` of an integer converting nothing, the operator levels against Rust's, and the silent forms `gen_f64.py`
still accepts.

Not pinned (measured in scratch on the three targets): other spellings of a typed global's initializer, `f = n` into
an f32, 7 passed in a forward, tail or named-argument call (each warns), a negated enum member (silent, like `-K`),
the 2^52 threshold at a field or an element, and the full text of a multi-name fact (matched on a shared substring;
each form's one-name fact pins it). Of 45 faults in the last round, 42 were caught. Two survivors delete a main-build
line with its reference line (no rule holds the main reference's set of ids: review's, under the harness's threat
model, §14.5), and one drops an operand of an OR that never decides. A form swapped for another of the same value
passes too, as in any probe that pins values.

### 14.2 P2, the binary32 midpoint scan: `p2_midpoints.cyr`

`p2_midpoints.cyr` (770 lines) is the scan program behind `scripts/oracle/midpoints32.tsv` (§2, ADR 010). For each
binary32 argument it takes kimiya's correctly rounded binary64 exp or ln, or pow at binary32 0.16 or 1/3, keeps the
argument when `_bhv_f32_is_mid` flags the result, and prints crf32's tie-broken binary32 and whether plain narrowing
gives the same one. Every walk folds each binary64 result into a 64-bit hash (FNV-1a's step, then an xorshift: each
step is a bijection, so a change at any one argument changes the hash; without the xorshift a change never reaches
the bits below it, and a scan of −exp passed), printed on each count line. Its reference, `p2_midpoints.py` (329
lines, MPFR through ctypes), is the probe's only reference: `run.sh` refuses a `.expected` beside it.
- **The default build** prints 95 lines on each target. 39 `ismid` lines drive both rules, the switch at 2^-126,
  2^-150, the top binade's edges, and values neither rule reads (M39, (1 + 2^-52)·2^-162, holds the low guard against
  −162 … −999; M31 below that). 4 domain lines give the full scans' table, uncut. 18 midpoint rows and 34 count lines
  come from 34 windows of 4,096 arguments (139,264 in all), around the 18 rows and at the domains' edges, x = 1 and
  exp's three thresholds. The reference hashes MPFR's results the same way, so every target's kimiya result is held to
  MPFR at every window argument, exp's 28,672 included. With crf32's tie-break removed, the output departs in exactly
  the 9 `wrong` rows on all three targets.
- **17 compile facts** (10 clean, 1 warn, 6 run). The four head runs (`-D P2_FULL_<scan>,P2_HEAD`) run the full scans'
  own code on the domain table cut to each row's first 4,096 bit patterns, so the gate runs the code a full run runs:
  its walked line, its count and its hash (exp's head results are all 1.0, so its head hash holds the name's choice,
  and exp itself is held by its 7 windows). A several-names run pins that the last `#ifdef` set wins, not the last
  -D; `P2_HEX_SUB` pins that a hex pattern below 2^52 into a typed f64 warns and keeps its bits. Every build checks its
  table's cut first, so a failed cut fails the gate in seconds.
- **The full scans**, re-run 2026-12-08 from this program (the four at once on a shared 16-thread host: exp 132.8 s,
  ln 172.5 s, powf 331.5 s at 0.16 and 331.3 s at 1/3), printed midpoints32.tsv's rows and count lines exactly, each
  walked range equal to its domain. Their hashes are recorded for re-runs: exp 0x6e1647451bfec745, ln
  0x595284198d8d7257, powf 0xa329114e3ba1335e at 0.16 and 0x5d4fdcd39aa546c5 at 1/3.
- **Not pinned** (left to the manual full runs): the arguments past each row's first 4,096 (kimiya's results there
  outside the windows, and which are midpoints); a full count line's midpoint total (no head holds a midpoint); the
  order exp's full scan walks its two rows; `_bhv_cr_expf`'s binary32 result (exp has no row).
- **Fault injection.** 147 faults in the last pass, each on all three targets: 110 caught. Of the 37 survivors, 28 are
  equivalent (12 of `_bhv_f32_is_mid`, compared with the original over 6,127,616 binary64s with 0 differences: the
  `be` test removed whole or in part, the low guard anywhere from −151 to −161, the switch at −125; 10 of the fail-fast
  check while the cut is right; 6 others), 5 change only what a full run shows, and 4 remove a test with its
  reference. A separate battery found two more that only a full run shows: the midpoint total dropped, or printed as 0.
- **Cost.** The default build runs in 15 ms on ELF, 0.13 s under qemu and 0.04 s under a running wineserver (0.8 s on
  its first start); the reference takes 1.6 s, and `run.sh p2_midpoints` 8.5 s. The hash costs 2.0–2.2 ns an argument
  on exp (+3.4 %), 14 ns on ln (+22 %) and 1.7 ns on powf (+1.2 %), interleaved A/B on one pinned CPU.

### 14.3 P8, the three targets: `p8_targets.cyr`

`p8_targets.cyr` (968 lines) checks that the platform services bhava will call behave alike on the three targets,
through the cyrius 6.7.18 stdlib: clocks (P8-01), the environment (02), stderr (03), missing files (04), patra's file
use (05), rename and atomic replace (06), xflock (07), file_exists and xunlink (08), directories (09), alloc (10),
getrandom (11) and the line count (12). It prints 100 lines on ELF and aarch64 (one reference) and 92 on PE
(`p8_targets.expected-win`): 90 ids are common, 14 of them with another value on PE; 2 are PE-only and 10 Linux-only.
Its one fact is `clean BHV_P8_EXIT` (the exit status reaches the caller as its low 8 bits; pinned by hand). What
differs, each for a module that lands later:
- **Clock.** PE's `clock_epoch_ns()` ticks in 100 ns (P8-01.05, PE only); Linux's step follows the host's
  clocksource and is not pinned.
- **Environment.** PE's getenv ignores case and reads an empty value, or one of 4,096 bytes or more, as absent
  (`0 -1`), where Linux reads both whole (P8-02.04–.06, .09–.10). The 4,095- and 4,096-byte values straddle PE's
  limit exactly, and LONG and PAD take every run's environment past `_env_load`'s first two sizes, so a fault in
  either growth fails. BHAVA_LOG's grammar must allow for PE's reading (M1a; ADR 009 row 10, D12).
- **Files.** On PE a rename onto or from an open file, and `file_write_atomic` onto one, fail with −13 (a sharing
  violation) where Linux gives 0 (P8-06.09–.11); `file_exists` on a directory is 0, and the directory sync a no-op
  (P8-09). O_DIRECTORY on a file gives −20 on all three. `file_write_atomic` onto a directory fails with −21 and leaves
  no temp on all three (P8-06.13), and P8-06.14 lists `build/probes` itself (getdents64; FindFirstFileW) and counts
  every stray, two decoys being the listing's control. patra's use of these calls is P10's input (`[lib.store]`).
- **Memory.** `alloc` returns 0 on a size the system refuses and never aborts once initialized (P8-10).
- **Symlinks** (Linux only, P8-05.16–.25): what O_NOFOLLOW and O_DIRECTORY refuse through a link. PE pins none:
  CreateSymbolicLinkW is a stub before wine 10.20, and wine's links are reparse files Linux does not see.

Not pinned: real Windows and CI's wine (Ubuntu 24.04's 9.0): every PE pin was recorded on wine 11.23, and CI's first
run decides (kernelbase's GetEnvironmentVariableA and the reparse-tag path were read at 9.0, 10.0 and 11.0); aarch64's
kernel (qemu-user runs on the x86_64 kernel); Windows' lock-release timing and which Win32 error a sharing violation
gives; a temp named without its file's name or put in another directory; a `file_write_atomic` that writes in place
with no temp (only PE's P8-06.10 catches it); on PE, a stray symlink (wine deletes its target and keeps the link; a
dangling one is not listed) and a stray whose name is not plain ASCII (counted, and left for an ELF run, since Win32
reads such a name as another path); a third `_env_load` growth, which no run reaches. Of 12 stdlib faults in the last
round (a throwaway CYRIUS_HOME with lib/io.cyr edited), 9 were caught; the 3 that pass change only unpinned temp names
or that third growth. `run.sh p8_targets` takes 1.3–2.1 s. Upstream candidates (part 3c): PE's sharing violations, and
patra's directory sync on PE.

### 14.4 P11, `gen_f64.py` on curves (`p11_curves.cyr`)

`scripts/probes/p11_curves_mod.cyr` (105 lines) transcribes 2.1.0's `curves.rs`: 2 structs and 6 fns, an f64 island
throughout (curves.rs has no f32), its comments never using the word the transform rewrites. `p11_curves.twin` names
one pair, so before each build `run.sh` writes its f64 twin, `build/probes/p11_curves_mod64.cyr` (107 lines), with
`gen_f64.py . --file`. The twin adds the two-line header (115 and 54 columns, §8) and differs from the module in its 8
definition lines (`bhv_` / `Bhv` renamed to `bhv64_` / `Bhv64`) and 1 comment line; `cyrius lint` passes it. The driver,
`p11_curves.cyr` (644 lines), includes the shared files in `[lib]`'s order, then the module and its twin, so one program
holds both tiers, warning-free. It prints 875 lines (P11-01 26, -02 26, -03 408, -04 16, -05 16, -06 368, -07 15), each
with the arguments and both tiers' results as binary64 bits and a same-bits flag, 1 on all 875. The reference,
`p11_curves.py` (252 lines), evaluates the spec's formula in its operation order with MPFR's exp; all three targets
match it line for line, and two grid points tell the correctly rounded exp from the builtin `f64_exp`. No computed
result is a NaN (the reference refuses one); P11-04.07, -04.16, -05.06 and -05.16 copy their inputs' NaN bits (the .16
rows signaling), and every target keeps them.

P11 proves the renaming and the island path, not the f32 rules: M1a's first f32 module exercises those first (ADR 012
Decision 3). It found and fixed two transform defects: `--file`'s header was one line of 126 columns, past lint's 120,
and the comment rule rewrote the bare word `f32` in prose, so an island's "curves.rs has no f32" became "no f64". The
second is open in `gen_f64.py`; until it is fixed, a tier module's comments avoid the bare word where the twin's `f64`
would be false (CLAUDE.md).

### 14.5 The harness: `scripts/probes/run.sh`

`run.sh` builds each probe for x86_64 ELF, aarch64 (run under qemu-aarch64 11.1.4) and PE (under wine 11.23), one target
at a time, and holds each run's stdout to the probe's reference line for line: wine can stop writing and still exit 0,
so the comparison, not the exit status, catches a cut run. A reference is `<stem>.expected` (with `-aarch64` or `-win`
where a target legitimately differs, the probe saying why) or a Python `<stem>.py` (MPFR through `scripts/oracle/`).
Seven rounds of adversarial verification (each probe's fixer injecting faults, then an independent re-verifier, and from
the fourth a verifier of the harness itself) shaped its rules. They catch mistakes (a typo, a stale or misnamed file, a
forgotten fact, an edit that drops a pin), not a hostile probe written to forge a diagnostic (a `#define` body or a
`#deprecated` message can), which review guards:
- **The probe's files** (`<stem>.cyr` and every `scripts/probes/` file it includes) are checked before anything is
  built. An include is resolved as cyrius resolves it (from the root, else from `scripts/probes/`), symlinks followed,
  and must land under `src/`, `lib/`, `scripts/probes/` or `build/probes/`; `#ref` is refused; a name is tested only
  with `#ifdef` or `#ifndef` (`#if`, `#elif` and `#ifplat` are refused: a -D cannot turn on `#if NAME`, and `#ifplat`
  hides a target name); a `#deprecated` or `#assert` string holds no escape but `\\` and `\"` and closes on its line,
  since the compiler prints it raw and a newline in it (`\n`, `\x0a`, `\u000a`, a raw one) would forge a diagnostic. A
  probe's reference, `.py`, `.compile` and `.twin` are files of their own, neither symlinks nor hard links; a per-target
  one is spelled `-aarch64` or `-win`, and any other spelling is
  refused; a probe with a `.py` takes no `<stem>.expected` and no per-target file, either of which would replace the
  Python reference.
- **Compile facts** (`<stem>.compile`): `refuse <D> <text>`, `warn <D> <N> <text>`, `clean <D>` and `run <D> <ref>`,
  each a -D variant, and one `facts <N>` line, so a deleted fact fails. Text is matched against the compiler's messages
  only (a line that starts `error:` or `warning:<file>:L:C:`, or follows the first line's banner). Every name has a fact
  of its own; every name a probe file tests is a fact's (the compiler's eight target names excepted, by exact spelling);
  a variant whose binary and log equal the plain build's fails (its -D reached no code). Refuse, warn and clean build
  for ELF (the diagnostics are the front end's). A run fact builds and runs on all three targets; it has a pair, the
  warn or clean fact on the same names, whose warnings (count and text) each target's build must print; its reference is
  `<stem>.<x>.expected` (or `-<t>`), not empty; and a name of the form `P0F_07_13` needs a reference line starting
  `P0F-07.13 `, so its form's value is printed. Every `<stem>.<x>.expected[-<t>]` is some run fact's reference.
- **Twins** (`<stem>.twin`): before each probe every `.cyr` under `build/probes/` (a symlink too) is removed and each
  pair regenerated with `gen_f64.py --file` (§8), from an IN that is one of the probe's own files; includes are compared
  as canonical paths, so no spelling or link hides a stale file. `run.sh --twins` writes them alone: `gates.sh` runs it
  before its lint loop, which compiles a probe's includes, so a fresh checkout lints P11's driver.
- **Listed:** a run of every probe (as `gates.sh` runs it) fails on a probe file whose stem is not in `PROBES`, a
  `.cyr` no listed probe is or includes among them, so a probe never sits unchecked; `gates.sh` runs `cyrius fmt`,
  `lint` and `doc --check` on every probe file.
- **Environment:** every run is under `env -i` with only PATH, HOME, `LANG=C.UTF-8`, `WINEDEBUG=-all` (WINEPREFIX and
  USER when set) and P8's six variables, so what a run reads is the same whoever runs the gate. Builds keep the caller's
  environment less every `CYRIUS_*` but `CYRIUS_HOME` (cycc 6.7.18 reads some 45, and `CYRIUS_STACK_ARRAYS=0` alone
  breaks two probes; `gates.sh` clears them too) and every `BHAVA_PROBE*` name in any letter case. Of P8's six,
  `BHAVA_PROBE_LONG` and `BHAVA_PROBE_PAD` (20,000 bytes each, under Windows' 32,767-character limit) take every
  environment past the stdlib's buffer's first two sizes (16,384 and 32,768 bytes). Every build, run and Python
  reference has a 600 s timeout; core files are off (a qemu crash writes one of about 270 MB into the root); one
  `run.sh` runs per checkout (a lock, whose descriptor no child inherits, so a wineserver a PE run starts never holds
  it).
- **The `-D` flag checks nothing** (measured under bash at the pin). An empty value, a space or a control character
  other than newline builds silently: `-D "AA BB"` defines AA, and `-D "AA,BB"` neither. A newline injects source text
  (a parse error). Only `CYRIUS_DEFINES` refuses a control character, and it skips empty comma items; any `-D` replaces
  it. `run.sh`'s `[A-Za-z0-9_]` name check is the gate's only guard.
- **Not pinned:** whether an accepted `#inline` inlined (only the build's DCE note shows it, and its count differs by
  target, so a fact kind would compare against the plain build on the same target).

## 15. Not yet measured

Probes P3–P7, P9, P10 and P12 (M0 part 3b, bites 2 and 3): the memory soak (P3), JSON (P4), Unicode (P5's Python half
runs from M0 part 2c, §11: `text_ref.py --agree`; its Cyrius half comes with `ucd.cyr` and `text.cyr` at M1b), the f32
drift (P6, its table into ADR 012), the cost of the library paths and the eight primitives (P7; §5 has only the cost
of the NaN test), the bundle sizes and the static-data advisory (P9), `dyn BhvStore` (P10) and the seven dependency
bundles (P12). Class F (1) of each module's rows is measured from M1a, by running its model under `as_2_1_0()`. The CI
workflow is measured on its first run on a GitHub runner (§13), and with it the PE pins on CI's wine (§14.3).
