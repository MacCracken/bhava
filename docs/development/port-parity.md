# Port parity: measured baselines and probe results

The port plan's record of what was measured (§5 step 9). Sections 1 to 15 were measured on cyrius 6.7.18, bhava's
toolchain up to 3.1.3, and name the versions of that time; **section 16 has what changed at 6.7.24, the pin since
3.2.0**. Each section names the part that measured it, the date and the host (x86_64 Linux; aarch64 under qemu-aarch64
11.1.4, and P7's costs on a Raspberry Pi 4 too, §14.14; x86_64 PE under wine 11.23). The probes' sources are in
`scripts/probes/`, run by `bash scripts/probes/run.sh`; the reference tooling is in `scripts/oracle/` (its README lists
the commands and the generated files). Nothing here runs Rust.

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

`src/crmath_data.cyr` and `src/crmath.cyr` are kimiya 2.0.2's correctly rounded `exp`, `ln`, `pow`, `sin` and `cos`
with their closure (48 functions, 6 tables, 33 scalars, 1 constant), vendored by `scripts/vendor_crmath.py` from
kimiya's tag (`--check` holds them to it, and each table's `const` line byte for byte but its name). They were kimiya
2.0.1's until M0 part 3b's sibling re-pin (2026-12-09), when the six tables (46,792 B) became `const` string literals,
which count as no static data; the 33 scalars stay 264 B of `var`s. The core's static data fell from 51,224 to 4,408 B
on x86_64 ELF (§14.7). `src/crf32.cyr` narrows `exp`, `ln` and `pow` to binary32 with the accurate path's midpoint
tie-break (sharira 2.1.1's, cut to these three).

The measurements below were made on kimiya 2.0.1's code. 2.0.2 changes only its NaN branches and the form of its table
reads (read in the vendored code's diff; kimiya's CHANGELOG says every non-NaN result is bit-identical to 2.0.1's; not
re-run on every argument). Since the re-pin, `cr_verify.py --quick` (§5) and the parity corpus (§4, 23,849 rows on ELF,
`--bounds`, PE and aarch64) pass.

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
  cost +1.7 % (powf) and +0.6 % (pow) in an interleaved A/B on this shared host. Since the re-pin, `_bhv64_cr_pow`
  leaves the test to kimiya 2.0.2's pow, which makes it itself, with the same bits; `_bhv_cr_powf` keeps its own (§5).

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
  sNaN branch removed 3 `powf` rows per tier (M0 part 2a's measurement; since the re-pin the f64 tier's test is kimiya
  2.0.2's, and `_bhv_cr_powf`'s removed fails 9 `f32::powf` rows, §5), and `abs`, `min` and `clamp` NaN bugs each fail.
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
identical across targets, apart from 14 NaN payloads (below).** Since the sibling re-pin (kimiya 2.0.2, 2026-12-09),
`--quick` passes on the three targets in 34 s, identical across targets apart from 35 NaN payloads (below); the full
run was not re-run, and the tables below are M0 part 2b's.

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
- **NaN payloads.** kimiya's pow (and so `_bhv64_cr_pow`) and `_bhv_cr_powf` return `x + y` for a signaling
  operand, glibc's expression. With one quiet and one signaling NaN the bits are the hardware's: x86 (ELF and PE)
  keeps the first operand, aarch64 the quieted signaling one. `_bhv64_cr_pow(7ff8000000000001, fff0000000000001)`
  gives `7ff8000000000001` on ELF and `fff8000000000001` on aarch64. That is 7 pairs per region. There were 14 a run
  with kimiya 2.0.1, and 35 in `--quick` since the re-pin (2026-12-09), all aarch64 against ELF: kimiya 2.0.2's pow
  takes `x + y` in its full, fast and accurate regions too (pow 28, powf 7). Rust leaves these bits unspecified and the
  corpus accepts any NaN, so the sweep reports them and does not gate them.
- **Signaling NaNs.** kimiya 2.0.1's vendored exp, ln, sin and cos returned a signaling-NaN argument unchanged. So
  until M0 part 3b's re-pin, the f64 tier's `_bhv64_cr_exp`, `_log`, `_sin` and `_cos` quieted a NaN argument before
  calling them (`x + x` sets the quiet bit and keeps the sign and payload), and `_bhv64_cr_pow` returned `x + y` for a
  signaling operand. These are glibc 2.44's bits. kimiya 2.0.2 does both itself (each NaN branch returns `x + x`, and
  pow tests for a signaling operand before its pow(x, ±0) = 1 and pow(+1, y) = 1 rules), so those tests are gone and
  the five f64 names are `#inline` forwarders. A scratch differential probe covered 28 binary64 arguments (12 NaN
  patterns) with their 784 pow pairs, and 24 binary32 arguments (9 NaN patterns) with their 576 powf pairs; an
  independent check's probe covered 40 and 32 arguments (26 NaN patterns) with 1,600 and 1,024 pairs. Every result of
  the f64 names and the binary32 functions keeps the 9bfabfc tree's bits on x86_64 ELF, PE and aarch64. Every run
  gates the quiet bit of every NaN result in every region, on every target. `f32_to` quiets a binary32 sNaN as it
  widens (probe P1-24.27), so `_bhv_cr_expf` and `_logf` need no test. `_bhv_cr_powf` keeps its test on the binary32
  bits, which kimiya cannot make once `f32_to` has quieted them. Without the test, powf(sNaN, ±0) and powf(+1, sNaN)
  give 1 (15 of the first probe's 576 pairs on each target), where glibc 2.44's powf gives a quiet NaN; in a scratch
  copy without it, `cr_verify.py --quick` failed on 18 sweep pairs and the parity corpus on 9 `f32::powf` rows.
  - **Gated since the re-pin.** With kimiya 2.0.1 the vendored code's signaling-NaN results were counted, not gated:
    252 per target, 4 per region for exp, ln, sin and cos, and 67, 67 and 70 for pow's full, fast and accurate
    paths. With 2.0.2 there are none on any target, and the sweep gates them. A scratch copy whose
    `_bhv_km_cr_exp_acc` returned a NaN argument unchanged failed `--quick --only exp` with 4 signaling NaNs. For exp,
    ln, sin and cos the sweep is the only gate on the quiet bit: with kimiya 2.0.1 re-vendored behind the forwarders
    (a scratch copy), it failed with 16 signaling NaNs for each of the four, while the parity corpus, whose class C
    accepts any NaN, failed only on pow (9 `f64::powf` rows).
  - **Against glibc on x86_64.** For every NaN argument of the special sections the port has glibc's exact bits: 6 of
    6 for exp, ln, sin, cos, expf and logf, and the one-argument functions give the same bits on aarch64 and PE. The
    exceptions are 2 of pow's 116 and 2 of powf's 113: pow(−NaN, 1.0), where glibc clears a negative NaN's sign for
    an odd-integer y and the port keeps it. This is reported, not gated, because Rust leaves a NaN's sign unspecified.
    The re-pin's `--quick` gives the same counts (on ELF, the special sections' target).
  - **Invalid operations against glibc.** An invalid operation on non-NaN arguments (the log of a negative or of −∞,
    sin and cos of ±∞, pow of a negative base with a non-integer exponent, and logf and powf likewise) gives the
    positive default NaN (0x7ff8000000000000, 0x7fc00000); glibc 2.44 on x86_64 gives x86's negative one
    (0xfff8000000000000, 0xffc00000). `cr_verify.py`'s special section reports it on every run: on ELF, 0 of the 133
    such arguments have glibc's bits (log 15, pow 49, sin 2, cos 2, logf 15, powf 50), each differing in the sign
    only (0 of 133 again in the re-pin's `--quick`). M0 part 2b's review measured 17 of them on aarch64 and PE too,
    with the same positive NaN. Reported, not gated, for the same reason.
  - **Cost.** Interleaved A/B on finite arguments, x86_64 ELF, this shared host, ten runs of 15 to 31 rounds by three
    runners. The run medians were exp +0.6 to +1.1 ns per call (+1.4 to +2.5%), median +0.76 ns (+1.7%), on calls of
    about 42–46 ns; sin +1.3 to +3.3 ns (+1.4 to +3.6%), median +2.4 ns (+2.6%), on about 90–98 ns. The spread is the
    host's noise: the paired medians held at +0.5 to +0.9 ns and +1.9 to +2.7 ns. Of three forms timed in one 4-way
    run, the `x != x` test before the call was the cheapest (exp +2.0%, sin +1.4%); a bit test before the call cost
    +3.7% / +3.9%, and a test of the result after the call +6.6% / +3.2%.
  - **Cost since the re-pin** (2026-12-09). The tests are gone and the f64 names are `#inline` forwarders. Interleaved
    A/B on x86_64 ELF, this shared host, a scratch bench of 1,024 varied finite arguments × 2,000 a row, in three
    sessions: two of 15 rounds, each round running 9bfabfc, plain forwarders and `#inline` forwarders in rotating
    order, and an independent check's one of 14 rounds, 9bfabfc against the working tree. Paired medians against
    9bfabfc: `_bhv64_cr_exp` about −4 ns (−3.7 to −4.2; 47.3–47.5 → 43.2–43.7 ns, about −8%), `_log` about −2 ns
    (−1.8 to −2.0; 55.7–56.7 → 53.8–54.2 ns, about −3.4%), `_pow` about −3 ns (−3.0 to −3.3; 137.1–137.2 →
    133.4–133.7 ns, about −2.3%), `_sin` about −7 ns (−6.9 to −7.3; 92.4–92.5 → 84.8–85.7 ns, about −7.8%), `_cos`
    about −5 ns (−4.8 to −5.3; 90.4–90.8 → 85.4–85.9 ns, about −5.5%); the before → after medians are the first two
    sessions'. `#inline` alone, against plain forwarders (the first two sessions): −2.7 to −2.9, −0.9 to −1.0, −1.2 to
    −1.5, −4.8 to −5.3 and −4.8 to −5.1 ns. The vendored `_bhv_km_cr_*` called directly moved by less than 1 ns,
    except sin: −4.6 to −4.9 ns (cause not pinned: kimiya 2.0.2 changed only NaN branches and table reads).
    `_bhv_cr_expf`, `_logf` and `_powf` moved by less than 1 ns. The bench checksum is the same in every arm. Only
    x86_64 ELF was timed.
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

Four of those siblings' float math is not glibc's (read, not run; recorded 2026-12-09 from the sibling survey of
2026-12-08; ADR 010's Context, *What the siblings call*, names the items bhava calls). 2.1.0 depends on jantu 1.2.0,
bodh 1.1.0, sangha 1.1.0 and tanmatra 1.2.1 with `default-features = false` and turns on none of their features
(`rust-old/Cargo.toml`: the dependencies at lines 51, 54, 57 and 66, the features at lines 24–26 and 29), and
`rust-old/Cargo.lock` lists libm 0.2.16 as a dependency of each, and of no other package. In those versions' crates.io
sources, bodh's and sangha's `std` feature (a default) is off and jantu's (not a default) is not turned on, so their
`src/math.rs` shims call the libm crate, not std's float methods (bodh's and sangha's binary64 `exp`, `log`, `pow` and
others; jantu's binary32 `expf`, `powf`, `sinf`, `cosf` and `log1pf`); tanmatra 1.2.1 calls `libm::` directly whatever
its features. So the siblings' transcendentals behind the instinct, psychology and sociology bridges are the libm
crate's, which `libm_model.py`'s glibc model does not describe. The atomic_time bridge reaches only tanmatra's
`TimeContext` and `SimulationClock` (`src/bridge.rs` at 1.2.1), which call no libm function. sharira 1.2.0, jivanu 1.1.0
and mastishk 1.3.0 have no libm dependency in the lock (their sources were not read).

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

`scripts/gen_f64.py` (4,729 lines since M0 part 3b bite 2, §14.10; `scripts/oracle/README.md` has its rules in full):
- **Rules and refusals.** ADR 012 Decision 4's line rules (the `# f32` signature, `: f32`, `f32_from(<decimal>)`, the
  `crf32` wrappers, the names, float `BHV_` constants), with strings, the shared files, `src/main.cyr` and every
  `_data.cyr` and `_shared.cyr` left untransformed. Every mode refuses what the transform cannot carry, a CR or
  non-ASCII code, a line whose twin passes 120 characters, vendored and f32-only shared names, the stdlib's
  transcendentals and `f64_min` / `f64_max` / `f64_round`, a `const`, `enum` or `#define` in a tier module, a module
  in no bundle, a closure, Rust's cast `as f32` in a comment's code span, a comment that pairs the precisions, and,
  through the type-aware check, the silent forms of §9, an integer into a float slot and a float stored through an
  address with no pointer type, through an integer pointer or by store64 included, and a chain of float literals into an
  f32 slot; the hand-written shared files get that check too, accepting only their bit idioms, and an f64 passed to
  store32 is refused there (§14.10).
- **`--self-test`** passes, three runs byte-identical: the sample's 160 lines and their fixpoint, 253 refused, 7 suite
  and 33 accepted forms, 62 refused and 20 accepted shared-file forms, strings, includes, `--file`'s header, this
  checkout's 215 shared names, 4 doctored shared files, 27 `--check` and write steps and 9 `--file` steps on a scratch
  tree, 5 compiler outputs, and a 24-deep integer chain within 4,000 calls of `Typer.primary` (127, 4 and 14 forms,
  214 names and 15 steps at part 2b).
- **`--check .`** passes: 0 tier modules, 6 shared files (3 hand-written, their type-aware check held), 0 twins
  (`TWINS_REQUIRED` is empty: ADR 012 Decision 3).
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
refuses each mixed-precision form below in tier code, an integer into a float slot included, and in the hand-written
shared files all but their bit idioms (since M0 part 3b bite 2, §14.10).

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
`_bhv_of_int(n)`. `gen_f64.py` refuses every one of these forms (bite 2, §14.10), 0 and an integer chain included,
whole, in parentheses or led by a parenthesized group, and an untyped parameter by name; its line rules also refuse any
hex literal and `f32_from(n)`. Bite 2 pins fifteen more silent forms that keep their bits: a `*i64`'s element and deref
and a comparison's 0 or 1 into an f64 (P0F-07.73–.75), that 0 or 1 in parentheses, returned from a `: f64` fn and `!`'s,
and an integer chain in parentheses (P0F-07.77–.80), a chain led by a parenthesized difference into an f32, a
parenthesized sum doubled and returned from a `: f64` fn, two comparisons summed, `~n`, a parenthesized difference
halved for an f64 parameter (P0F-07.81–.85), an i64 stored through a `*f32`'s parenthesized address, `*(v + 1) = n`
(P0F-07.86), or through a `: *f32` fn's result plus one, `*(f(p) + 1) = n` (P0F-07.87), and a `: *f32` fn's pointer into
an f64, the address's bits (P0F-07.88).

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
wine registered through binfmt (jivanu's recipe, `WINEDEBUG=-all`), and kimiya 2.0.2, selah 1.0.2 and bijli 2.0.1
fetched beside the checkout, each tag held to its recorded commit. So CI is not the subset plan §11 warns of; `--ci`
remains for a host without qemu or wine. The kimiya pin moved from 2.0.1 to 2.0.2 with the sibling re-pin (2026-12-09),
and a `gates.sh` step fails when it and `vendor_crmath.py`'s `KIMIYA_TAG` differ. The workflow has not yet run on a
GitHub runner: its sibling fetch loop was run under bash against `file://` copies of the three repositories, and the
rest follows jivanu's working CI.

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

**Open.** A silent mixed-precision form in a shared file (`if (x < 0.5)` on an f32 in `src/mathx.cyr`) compiled with no
warning and passed every `gen_f64.py` step until bite 2 of part 3b; in a helper with parity rows the corpus caught it
(`_bhv_clamp_or`: 123 failing rows), in code with no rows nothing did. `gen_f64.py --check` now holds the
hand-written shared files to its type-aware check, accepting only their bit idioms, and refuses it (§14.10). Once
`rust-old/` is gone, `spec_facts.py --tools` checks the record's form and every tool, but a hand edit of an answer
that keeps every tool running passes: the record is then the spec, edited deliberately or not at all.

## 14. The probes: P0 and P2–P12 (M0 part 3b, bites 1 to 3, 2026-12-08 to 2026-12-09)

Bite 1 (2026-12-08) landed four probes, P0, P2, P8 and P11, and the harness that runs them (§14.1–§14.5). Bite 2
(2026-12-08 to 2026-12-09) landed four more, P12, P9, P10 and P3 (§14.6–§14.9), gave the harness `.features` (§14.5),
and closed `gen_f64.py`'s open findings (§14.10). Bite 3 (2026-12-09) landed the data and measurement probes, P4–P7
(§14.11–§14.14; plan §5 step 9). P4 (`p4_json.cyr`, with `scripts/oracle/json_ref.py`) pins bayan 1.11.1's JSON reader
and printer, `f64_parse_n` and chrono.cyr's RFC 3339, each beside the accurate answer, on documents shaped like
secureyeoman's too. P5 (`p5_stdlib.cyr`) holds the stdlib's Unicode at the pin to `text_ref.py`, at every recorded
departure and the sides of each N range in every gate; its sweep of every code point runs by hand (`-D P5_ALL`). P6
(`scripts/p6_drift.py`) measures the f32 drift of 2.1.0's stateful sessions in a Python model, in binary32, binary64 and
exact arithmetic, since no module existed before M3; its library half (`p6_drift.cyr`, 3.1.1) holds both tiers to
that model bit for bit. P7 (`p7_cost.cyr`) holds 45 of its 52 timed rows' results to their
references; its cost record runs by hand (`scripts/p7_cost.py --record`, on this host's x86_64 ELF and a Raspberry Pi
4's aarch64). `bash scripts/probes/run.sh` builds and runs each probe program on x86_64 ELF, aarch64 (qemu-aarch64
11.1.4) and x86_64 PE (wine 11.23), so each is part of the gate (§13): thirteen programs, P0's two, P1's, P2's,
P3's, P4's, P5's, P6's library half (from 3.1.1), P7's, P8's, P10's, P11's and P12's. P9 (`scripts/p9_bundles.py`),
P12's name check (`scripts/p12_names.py`) and P6's model (`scripts/p6_drift.py`) are scripts `gates.sh` runs itself;
`gates.sh` also runs `json_ref.py --xcheck` (§14.11) and the self-test of P7's driver (§14.14). Each
piece was written, then hardened over rounds, seven in bite 1, six to eight in bite 2 and four in bite 3 (built,
independently verified, fixed and closed; §14.6–§14.14 give each count): a fixer injected faults into a scratch copy, an
independent re-verifier tried to refute the fix, and from bite 1's fourth round a verifier did the same to the harness.
Bite 1's six programs ran on the three targets in about 40 s; the nine ran in 71.0 s (`run.sh` in the real tree,
2026-12-09, load average 1.3–1.6: `probes: all ok (9 probes on 3 targets, 33 checks)`, as in an untimed run just
before); bite 3's twelve ran in 79.7 s and 79.9 s (two runs in the real tree, 2026-12-09, load average 0.1–1.2:
`probes: all ok (12 probes on 3 targets, 45 checks)`). Every rule CLAUDE.md states about the language rests on a pinned
line or fact here; what a probe measured only in scratch is named as not pinned. The sibling re-pin after bite 2
(2026-12-09, §15) re-measured P12 and P9 at the new tags: §14.6 and §14.7 give the re-pin's figures, and mark bite 2's
as such.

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

**`p0_forms.cyr`** (3,512 lines) re-measures §9's mixed-precision forms, CLAUDE.md's "Most mixed-precision forms are
silent" and "Call results as operands", and the operator levels, each form in its own fn written as a tier module would
write it. Its warning-free default build prints 252 lines, identical on the three targets: 148 show a wrong value, 70 a
right one, and 34 are operator-level lines (an expression and its two groupings). Its groups: an f32 beside a literal,
an integer, a pointer, a chain of float literals or a float const in a comparison (01), an f64 beside an integer or an
f32 (02), a call's result as an operand (03), an f64 builtin's result as a comparison's whole left operand (04, 18
builtins), arithmetic (05), truth tests (06), a value into a slot of another type, a chain of float literals into an f32
included (07), returns (08), an untyped `var`, local or global (09), derefs through `*f32` and `*f64` and stores through
an address with no pointer type, through an integer pointer, through a `: *f32` fn's result or by store64 or store32
(10), and the operator levels (11). `p0_forms.compile` lists 80 facts: 64 one-name warn facts (each one warning line
with its full text), 3 refuse (a chained comparison; a float parameter's integer default; a local named like a
parameter), 1 clean, and 6 run facts, each paired with a multi-name warn fact, which pin on every target what 28 warned
forms compute (six references, one line per form). What it established is in CLAUDE.md and §9: the integer-slot rule
(§9, "Integers into float slots"), `f32_from` of an integer converting nothing, the operator levels against Rust's, and
the silent forms `gen_f64.py` accepted until bite 2, which it now refuses (§14.10). Bite 2 added 67 ids for its rules:
an untyped parameter (P0F-01.20, P0F-05.20, P0F_05_21, P0F-07.68–.69, P0F_07_76), an untyped global given an integer
chain (P0F-01.21), a typed pointer beside an f32 (P0F-01.22), untyped globals that hold a float's word (P0F-09.14–.16,
.19–.20) or keep a typed global's type (P0F-09.17–.18), a chain of float literals or a const given one, a negative float
literal or a float const's name, negated or not, beside an f32 (P0F-01.23–.28), into an f32 variable, parameter and
element, and written with f32_from (P0F-07.89–.92), and returned as f32 bits (P0F-08.13), a named struct literal's field
(P0F-07.70–.71, P0F_07_72), a `*i64`'s element and deref and a comparison's 0 or 1 (P0F-07.73–.75), that 0 or 1 in
parentheses, returned from a `: f64` fn and `!`'s, and an integer chain in parentheses (P0F-07.77–.80), a chain led by a
parenthesized group and `~n` (P0F-07.81–.85), an i64 through a `*f32`'s parenthesized address or a `: *f32` fn's result
plus one (P0F-07.86–.87), that fn's pointer into an f64 (P0F-07.88), a float stored through an address with no pointer
type (P0F-10.10–.15, .19–.20, .22–.23, .32) and an f64 stored so (P0F-10.16), an f32 stored through a `*i64` by deref,
element and parenthesized address (P0F-10.17–.18, .21), through a `*u32` and a `*u8` (P0F-10.24–.25), by store64
(P0F-10.26), an f64 through a `*i64` (P0F-10.27), a typed pointer right of an integer (P0F-10.28), an f32 through a
`: *f32` fn's result, by deref and stepped by one (P0F-10.29–.30), and an f64 by store32 (P0F-10.31).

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

**Wine before 11.12** (*added 2026-12-12*). CI's runner image moved to Ubuntu 26.04, whose wine is 10.0, and P8 failed
there on P8-07.06: every LOCK_UN answered −13. Until wine 11.12 (wine commit 93939c06, Wine bug 59711) wineserver
answered an unlock of a range the handle does not hold STATUS_FILE_LOCK_CONFLICT, not Windows' STATUS_RANGE_NOT_LOCKED
(read in `server/fd.c` at 9.0, 10.0, 11.0, 11.11 and 11.12), so `_xflock_win` gets ERROR_LOCK_VIOLATION where it reads
ERROR_NOT_LOCKED as "nothing to release", and a handle always lacks one of its two mode bytes. The locks are released
all the same, and patra reads no unlock's result. Measured under that wine 10.0 in a container, on the gate's PE
build: P8-07.06, .08, .09 and .11 differ, nothing else. `p8_targets.wine-before-11.12` holds those four lines, and
`run.sh` puts them in place of `p8_targets.expected-win`'s when the installed wine is older than 11.12 (a
`<stem>.wine-before-<V>` file, each line required to name one fact of the PE reference and change it).

Not pinned: real Windows and CI's wine beyond P8 (Ubuntu 26.04's 10.0 since the image moved; 24.04's 9.0 before):
every PE pin was recorded on wine 11.23, and CI's run decides (kernelbase's GetEnvironmentVariableA and the reparse-tag path were read at 9.0, 10.0 and 11.0); aarch64's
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
second stayed open in `gen_f64.py` at bite 1. Bite 2 refuses two kinds of such comment, Rust's cast `as f32` in a code
span and a comment pairing the precisions (§14.10); prose that means binary32 by the bare word still passes, its twin
saying f64, so a tier module's comments write binary32 there (CLAUDE.md).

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
  probe's reference, `.py`, `.compile`, `.twin` and `.features` are files of their own, neither symlinks nor hard links;
  a per-target one is spelled `-aarch64` or `-win`, and any other spelling is refused; a probe with a `.py` takes no
  `<stem>.expected` and no per-target file, either of which would replace the Python reference.
- **Compile facts** (`<stem>.compile`): `refuse <D> <text>`, `warn <D> <N> <text>`, `clean <D>` and `run <D> <ref>`,
  each a -D variant, and one `facts <N>` line, so a deleted fact fails. Text is matched against the compiler's messages
  only (a line that starts `error:` or `warning:<file>:L:C:`, or `:L:` with no column, as a call through a dyn with the
  wrong argument count gives (P10's `P10_COUNT`), or follows the first line's banner). Every name has a fact of its own;
  every name a probe file tests is a fact's (the compiler's eight target names excepted, by exact spelling); a variant
  whose binary and log equal the plain build's fails (its -D reached no code). Refuse, warn and clean build for ELF (the
  diagnostics are the front end's). A run fact builds and runs on all three targets; it has a pair, the warn or clean
  fact on the same names, whose warnings (count and text) each target's build must print; its reference is
  `<stem>.<x>.expected` (or `-<t>`), not empty; and a name of the form `P0F_07_13` needs a reference line starting
  `P0F-07.13 `, so its form's value is printed. Every `<stem>.<x>.expected[-<t>]` is some run fact's reference.
- **Twins** (`<stem>.twin`): before each probe every `.cyr` under `build/probes/` (a symlink too) is removed and each
  pair regenerated with `gen_f64.py --file` (§8), from an IN that is one of the probe's own files; includes are compared
  as canonical paths, so no spelling or link hides a stale file. `run.sh --twins` writes them alone: `gates.sh` runs it
  before its lint loop, which compiles a probe's includes, so a fresh checkout lints P11's driver.
- **Features** (`<stem>.features`: P3, P10, P12): one line (blank and `#` comment lines aside) of cyrius.cyml
  `[features]` names, comma-separated, passed as `cyrius build --features <list>` to every build of the probe (its
  plain build, each compile fact's, every target's), so the build takes those optional dependencies' bundles from
  `lib/`; a name cyrius.cyml does not list, or a second such line, fails the probe. A probe whose list names every
  `[features]` name but `default` is a `[lib.full]` build (P12): each of its builds may print the compiler's
  `warning: large static data (N bytes)` once, which is not counted as a warning line, and the ok line prints each
  target's N. A second advisory counts, as does one in any other probe's build, so CLAUDE.md's rule (the advisory in
  `[lib.full]` builds only) holds for the probes. Since the sibling re-pin, P12's builds print none, so the allowance
  goes unused, but one coming back would still pass (§14.6).
- **Listed:** a run of every probe (as `gates.sh` runs it) fails on a probe file (a `.features` among them) whose stem
  is not in `PROBES`, a `.cyr` no listed probe is or includes among them, so a probe never sits unchecked; `gates.sh`
  runs `cyrius fmt`, `lint` and `doc --check` on every probe file.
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

### 14.6 P12, the dependency bundles: `p12_bundles.cyr`, `scripts/p12_names.py` and `scripts/p12_matrix.py`

P12 checks the eight bundles bhava vendors against cyrius.lock, holds their names apart from bhava's, each other's and
the stdlib leaves', and links and runs every sibling item 2.1.0's bridges name, tanmatra's TimeContext and
SimulationClock included. `scripts/probes/p12_bundles.cyr` (984 lines, with `p12_bundles.features`, 1 line naming the
eight features, and `p12_bundles.expected`, 127 lines) runs under run.sh on the three targets. gates.sh runs the name
check, `scripts/p12_names.py` (1,655 lines; it runs no compiler), as `--self-test` and `--check .`.
`scripts/p12_matrix.py` (200 lines), a developer tool no gate runs, compiles the name check's measured texts again. Both
are `python3 -I -B`, standard library only. In eight rounds, faults planted in scratch copies of the tree, the probe and
both scripts were each caught or are listed below. The rules were measured by small programs compiled with cyrius 6.7.18
on x86_64 ELF, kept in the rounds' uncommitted records and cited by round and id (`r5 gv2`: round 5's gv2; `r4v`: round
4's verifier).

**The bundles.** Since the sibling re-pin (2026-12-09), cyrius.cyml selects jantu 2.0.2 (feature `instinct`), bodh 2.0.2
(`psychology`), sangha 2.0.2 (`sociology`), sharira 2.1.2 (`physiology`), jivanu 2.0.3 (`microbiology`), mastishk 2.0.2
(`neuroscience`), tanmatra 2.1.0 (`atomic_time`) and patra 1.16.6 (`store`); rounds r1 to r8 ran at jantu 2.0.1, bodh
2.0.1, sangha 2.0.1, sharira 2.1.1, jivanu 2.0.2, mastishk 2.0.1 and tanmatra 2.0.2.
`cyrius deps --features <all eight>` vendors each as `lib/<name>.cyr` with its leaves, and cyrius.lock pins the eight by
commit, with 58 sha256 lines (8 bundles, 50 leaves). A build re-vendors only its own features' footprint (r2, r3v):
after a line was appended to lib/jantu.cyr, `cyrius build --features store` noted that lib/ and cyrius.lock keep the
files outside its footprint, yet rewrote the lock's line for lib/jantu.cyr; the name check then passed, and
`cyrius deps --locked --features <all eight>` exited 1. A build naming all eight restored edited files from the tags
(r1). So P12's build compiles the tags' bundles, a fault planted in one reaches only the name check, which compares lib/
with cyrius.lock as they stand, and gates step 0 (`cyrius deps --locked --features "$ALL_FEATURES"`), run first, proves
that lib/ and cyrius.lock are what the tags resolve.

**What the check reads.** It reads each selected bundle, bhava's `src/*.cyr` (and `src/f64/*.cyr` once it exists) and
the other 50 `.cyr` files under lib/, as cyrius 6.7.18's preprocessor, lexer and top-level parser read them, except
where Not pinned says. A definition is a fn (`const fn`, `async fn` and a fn in a top-level statement's block too), a
`var` (each name), const, struct, union, enum, enum member, trait, impl method (as `T_m` and `T_Tr_m`, a superset of
what 6.7.18 defines) or `#define` at any depth. Two definitions of a name are identical when neither is a `var` and
their token texts are equal; any other pair conflicts. cyrius 6.7.18 takes an identical struct, union, enum or
object-like `#define` silently, warns `duplicate fn` on an identical fn or method, and refuses an identical const, trait
or function-like `#define`, the last in an included file even once (r3, r3v). Two files' `var P12V_STATE = 0;` build
with no warning as one storage: the second file's init saw the first's 41 (exit 155). Its rules, all 6.7.18's:
- Only LF ends a line: an `#else` after a lone CR leaves both arms compiled. A `#` opens a comment unless it starts a
  directive or is one of ten attribute words (`#assert`, `#regalloc`, `#deprecated`, `#must_use`, `#pure`, `#io`,
  `#alloc`, `#naked`, `#inline`, `#pe_import`, ended by a space, tab, CR, LF or the file's end, or `(` for three),
  starting code mid-line too (r4v, r5). A top-level `#assert` is read to its `;` or, lacking one, the next declaration
  keyword or attribute word, and a fn in a block it runs over counts (r4v as3; r5 asb).
- `const fn f` and `async fn f` define fn f, after `pub` too (r4v cf1, cf2, cf4; r5 cfi, afd). A top-level statement
  ending in a block ends at its `}`: a fn, var or const after it is top-level, and a struct, enum, impl or trait after
  the first statement is refused (r5v x1, n14; r6 tr1). A fn in such a block is global (r4v blk; r5 tb3–tb5, bb); a var
  or const there is local (r5 tb1; r5v x3). A `var` after such a statement, named as an included file's global, is a
  second storage with no diagnostic (r5 gv2, exit 15; r5v n2); before any statement the two are one storage, and cyrius
  warns `duplicate symbol` when their values differ (r5 gv3).
- `pub`, `public` and `private` define nothing, `private` taking an optional `;` (r6 pv1, pv5; r7 pv9–pv11); `pub;` is
  refused (r6 pb1). `kernel;`, `shared;` and `object;` define no name but switch the build's output (r6 km1; r6v ob1).
- A directive is `#` and its word unspaced, after only blanks on its line, and counts in fn bodies too (r1, r3v, r5
  tb8). An `#ifdef`, `#ifndef` or `#define` operand runs to the first space, tab, CR or LF, and a flag is keyed by that
  word's PP_HASH (h · 31 + byte, mod 2^64): `#define P12_BB 1` makes `#ifdef P12_Aa` true, silently (r4v hc; r5 hx1).
- The arms of one conditional (its `#elif` and `#else` arms) are alternatives, and so are two arms of which one needs a
  flag defined and the other needs it undefined. No arm after a second `#else`, or after an `#elif` that follows the
  `#else`, is compiled. `#ifplat x86` and `aarch64` test CYRIUS_ARCH_X86 and CYRIUS_ARCH_AARCH64; any other is false. An
  `include` at a line's start expands anywhere, a fn body too (r4v ib).

**Verdicts.** `--check` exits 1 on a conflict between a bundle and bhava, two bundles (`ALLOWED`, empty, may record one
with a measured reason; a stale or reasonless entry fails) or either and a leaf; a bundle's or leaf's name in bhava's
namespace (D4), even identical; a conflicting duplicate inside one bundle or bhava's sources; a `#define` of a name
another source set (bhava's sources, a bundle, the leaves together) tests, or of a word with that name's PP_HASH; a form
it does not read (`mod`, `use`, `#pe_import`, `#derive`, `#ref`, an unknown `#ifplat`, a top-level statement outside
`src/main.cyr`, a conditional line at another brace depth than its opening); and a bundle, or a leaf of a bundle's
include closure, that is not cyrius.lock's. It exits 2 on an input it cannot read; then, the pin aside, the self-test
skips its real-tree plants and lock faults and passes (r7 R7-F1 to R7-F3). In the real tree at the re-pin (2026-12-09;
r8 real-check counted 7,496 at the old tags) the bundles hold 7,527 definitions of 7,527 names (jantu 1,063, bodh 713,
sangha 605, sharira 1,416, jivanu 707, mastishk 1,755, tanmatra 586, patra 682), bhava's src/ 206 and the 50 leaves
3,631 names: none shared, none in bhava's namespace, no conflicting duplicate, nothing unread, no `#define` crossing
sources, and the bundles and the 48 leaves of their closures locked. Only `ALLOWED`'s note changed at the re-pin (its
tags); `--check .` and `--self-test` pass unchanged. The self-test runs the parser's forms, 68 planted cases, 8 plants
in the real tree's texts, 37 lock faults and 13 runs on a small tree it writes and removes. Of 199 mutants of the
script, 187 fail it (r7).

**The toolchain pin.** `TOOLCHAIN = "6.7.18"` names the release the rules were measured on; a pin move can change one
(the check, like 6.7.18, reads `#cold fn g` as a comment). When cyrius.cyml's `[package].cyrius` is another release or
absent, `--check` exits 2 and `--self-test` 1, for 6.8.0 with `cyrius.cyml pins cyrius 6.8.0, and p12_names.py reads
sources as cyrius 6.7.18 does: re-measure its rules (port-parity.md §14.6), then update TOOLCHAIN` (r6). To re-arm: (1)
re-read at the new tag PP_PASS, PP_IFDEF_PASS, PP_LEXST_AT, PP_HASH, ISINCLUDE, ISREF, the ISDERIVE and ISDEFINE …
ISENDPLAT recognisers, PP_IFPLAT_MATCH, PP_MACRO_START, LEXATTRWORD, LEXATTRBOUND, _IS_FN_KW, _TL_VIS, _tl_kmode,
_TOK_IS_KERNEL, _refuse_nested_fn and PARSE_PROG's _tl_scan1 and _tl_scan2 with the keyword table, and the CHANGELOG
between the tags for a new top-level form, attribute word, fn prefix or directive; (2) with the new release active
(`~/.cyrius/current`) or its bin/ first on PATH, run `python3 -I -B scripts/p12_matrix.py`, whose first line must name
that release and last be `matrix: ok`; (3) set TOOLCHAIN. p12_matrix.py builds MEASURED's five texts on ELF under every
flag set the check reads each as testing (84 builds), and ATTRS (4), where no cyrius.cyml picks the release: the fns
warned `duplicate fn`, MEASURED's lists and the check's reading must agree, ATTRS's nine read fns exit 7 and its three
unread ones are refused. cyrius runs the active release there (r7v G1: on a tree pinned to 6.6.20, with 6.7.18 active,
its builds ran 6.7.18), so it exits 2, building nothing, on a release other than the pin (r8 MF9).

**The probe.** It includes `[lib]`'s five shared files; the eight features prepend the bundles and leaves. Its lines
(`P12-gg.nn <sibling> <what> = <value>`) fall in groups P12-01 jantu 22, -02 bodh 15, -03 sangha 20, -04 sharira 4, -05
jivanu 4, -06 mastishk 25, -07 tanmatra 19, -08 patra 16 and -09 bhava 2. It names every sibling item the bridge
bodies of 2.1.0's compat.rs, psychology.rs, sociology.rs, physiology.rs, microbiology.rs, neuroscience.rs and
atomic_time.rs name: 38 calls (jantu 3, bodh 11, sangha 15, sharira 1, jivanu 4, tanmatra 4), 52 struct fields and 43
enum members (two only in doc examples), each call with its doc example's first inputs, f32 arguments widened.
mastishk's bodies call nothing, so it calls `brain_mood_modifiers`; for patra it makes ADR 013's sequence, printing no
handle. atomic_time.rs's doc examples and tests name eight more tanmatra items (the atomic_time benches, in
`benches/benchmarks.rs`, name no other): `TimeContext::real_time`, `from_simulation_clock` and `tai_seconds`, and
`SimulationClock::new`, `set_multiplier`, `pause`, `resume` and `simulation_time`. tanmatra 2.1.0 ports both types as
`TmTimeContext` and `TmSimulationClock` (its `src/clock.cyr`, ADR 0008), and P12-07.03 to .19 call all twelve items:
each constructor, each clock method and `tai_seconds` on the first input the spec gives it (a test's for `resume`,
`simulation_time` and `tai_seconds`, which no doc example calls), and the five accessors on four contexts: the module
doc example's `real_time(3600)`, `growth_rate_scale`'s two (5× and paused, at TAI 10) and the `resume` test's (TAI
210). A context prints as its kind and its three fields, and a clock as its three fields, the forms tanmatra's golden
corpus writes; 07.03 prints the three `TmTimeContextKind` members, which atomic_time.rs names only in its doc prose.
P12-07.01 and .02 keep the two calls the probe made at tanmatra 2.0.2, which had no TimeContext:
`utc_date_to_tai_offset` and `tai_to_utc_seconds`. The 127 lines are identical on the three targets (qemu-aarch64
11.1.4, wine 11.23); 22, in every group but mastishk's and patra's, were recomputed in Python (`struct`,
`mpfr_ref.py`) and match bit for bit. P12-07.04 to .19 were computed in Python, in exact arithmetic, from tanmatra
1.2.1's formulas as tanmatra's ADR 0008 states them; each input is a small integer, so each operation is exact in
binary64, and each also matched the IEEE result in the spec's order, zero signs included. 11 of those 16 lines are
fully covered by tanmatra 2.1.0's golden corpus (`tests/golden/bridge.tsv`: 15 rows matched; the other 18 lookups lie
outside its grid). Of 17 faults, all caught, a renamed call, member or field fails the build, and a dropped widening
prints 0 for 1 at P12-02.13, silently. Of 8 faults planted at the re-pin (ELF), 6 were caught: a renamed TimeContext
method, kind member, context field or clock field fails the build, and a wrong receiver or a changed input fails the
line comparison. The 2 others are equivalent forms: a context passed by value as `self` (`*x`) and a struct-returning
call bound untyped (tanmatra's own style) print the same lines. An independent check's wrong expected value (07.14 to
.16 as if `resume` kept the origin) failed on the three targets.

**Sizes and cost.** At the re-pin (2026-12-09) no build of the probe prints the advisory
`warning: large static data (N bytes)`, on any target, and every build log has 0 warning lines. With the re-pin's math
layer (`src/crmath_data.cyr` and `crmath.cyr` re-vendored from kimiya 2.0.2, `crf32.cyr`'s forwarders) binaries are
1,082,648 B on
ELF, 4,145,400 on aarch64 and 4,155,392 on PE, with 55,424, 54,440 and 53,904 B of static data; with commit 9bfabfc's
math layer (bhava's own copy of kimiya 2.0.1's tables, still writable arrays) they were 1,129,448, 4,192,192 and
4,202,496 B, with 102,224, 101,232 and 100,704 B. Static data is ELF's and aarch64's `.bss`, and PE's `.rdata` less the
`string_data` CYRIUS_STATS=1 prints for it (486,188 B), as P9 reads them. Before the re-pin (round 8) binaries were
1,364,528 B on ELF, 4,406,616 on aarch64 and 4,398,592 on PE, with 409,728, 408,560 and 408,208 B of static data, so
each build printed the advisory. CLAUDE.md accepts it in [lib.full] builds only, and run.sh lets one such line pass per
build in a probe whose `.features` names every feature but `default`, printing its N; since the re-pin that allowance
goes unused. One feature at a time on ELF (a main calling only `alloc_init` and `println`), at the new tags with
9bfabfc's math layer: physiology 69,720 B of static data and neuroscience 71,576 B (22,360 and 24,216 without the math
layer); the seven bridges 672,880 B with 97,528 B of static data (625,520 and 50,168 without); all eight 682,184 and
101,960 (634,832 and 54,608). That math layer adds 47,360 B (47,352 beside all eight); the re-pin's adds 544 B on P9's
programs (§14.7).
In r2, at the old tags, only physiology (137,480 B) and neuroscience (132,952 B) crossed alone, and only with the math
layer; the seven bridges were 920,808 B with 405,016 B of static data (873,456 and 357,664 without the math layer), and
all eight 930,128 and 409,464 (882,776 and 362,112). Round 8, at a load average of 1.4–1.5: `run.sh p12_bundles` 9.9 s
wall, `--check` 1.26 s and `--self-test` 3.16 s user, `p12_matrix.py` 1.42 s wall. At the re-pin (a 1-minute load
average of 1.6 just after): `run.sh p12_bundles` 10.9 s wall, `--check` 1.23 s and `--self-test` 3.17 s wall.

**Not pinned:**
- values against the models (M10), paths other than the doc examples' (errors too), memory (P3, §14.9) and the static
  data's size (no gate holds it; run.sh would pass one advisory in P12's [lib.full] build, and P9 holds only whether
  each bundle set prints the advisory, §14.7): with a 40,000-byte global added to the probe (a check's scratch fault, on
  9bfabfc's math layer), run.sh passed on the three targets, printing each N (142,232 B on ELF); `simulation_time`'s
  operation order (P12-07's inputs are small integers, where every order gives the same bits; tanmatra's golden corpus
  pins the order, and bhava's gates do not run it); a TimeContext's JSON form (tanmatra ships no codec, its ADR 0008,
  decision 3; 2.1.0's two serde tests, atomic_time.rs:361–375, need bhava's own at M10); that lib/ and cyrius.lock are
  the tags' (gates step 0's); the bytes of a lib/ file only bhava's sources include (an unlocked one src/mathx.cyr
  includes passes; src/ includes none today);
- that the probe keeps calling each item: with `tai_seconds` read as its field and `is_paused` and `is_real_time` as
  kind tests (the calls left in an uncalled fn), the probe printed the same 127 lines on the three targets, and fmt,
  lint, doc and the name check passed (a check's scratch fault). Only the build's dead-fn count showed it (5,762
  unreachable fns against 5,758), which no gate reads, so "calls all twelve items" holds by review;
- the re-measure on a pin move: with the pin and TOOLCHAIN moved to 6.7.19, both commands pass (r6v V6-2, V6-2s).
  p12_matrix.py compiles only MEASURED and ATTRS, nothing makes anyone run it, and its exit-2 remedy (`cyriusly use`)
  was not run, nor were the paths it names under a set CYRIUS_HOME measured;
- the compiler's resolution, read conservatively as text: a `private` file's fn beside another file's of its name, which
  cyrius takes (r6 pv6), is a conflict; `kernel;`, `shared;` and `object;` outside the entry are unread; a non-UTF-8
  source, which cyrius builds (r7 nu1), is refused; `#if` tests are not evaluated; equal meaning spelled differently,
  `const fn f` beside `fn f` included, conflicts, and equal texts whose free names resolve differently are caught only
  through those names; `#define NAME(…)` defines NAME, though cyrius takes one only in the main source (r4v lm); `#ref`
  and `#derive` are refused in any spelling and, with an unknown `#ifplat`, in arms never compiled too; an indented
  `include`, which cyrius refuses (r5 ii), and one mid-line at the top level are followed;
- unseen: generic instantiations, a trait default inherited across sets, cbt's `CYRIUS_PKG_VERSION`, an unread statement
  after a `;`-less `#assert` (lib/'s 85 end with `;`), missing names (the probe's build fails if a tag lacks one);
- the 12 surviving mutants, argued equivalent or benign: one drops a non-UTF-8 file's name from a message, and one
  follows a top-level include only as its line's first token, closer to cyrius.

### 14.7 P9, bundle sizes and the static-data advisory: `scripts/p9_bundles.py`

`scripts/p9_bundles.py` (1,634 lines; `python3 -I -B`, standard library only) is P9's tool, not a `run.sh` probe: it
builds, runs and measures, and holds a recorded shape, not a printed reference. gates.sh runs its `--self-test`
(section 1) and `--check` (section 5). Until the bridge-only bundles, `[lib.store]` and `[lib.full]` land (M9–M10), "the
core plus a bundle" is `src/main.cyr` (`[lib]` and a smoke `main`) built with `cyrius build --features <set>`. Of the 39
sets (`core`, each of the eight features alone, the 28 pairs, `bridges` (the seven) and `full` (all eight)), by default
it takes the gate's 11, all but the pairs, and with `--all` all 39; each set is built for x86_64 ELF, aarch64 and PE and
run on its target. Static data is the var area the advisory measures (ELF's `.bss`, PE's `.rdata` less its strings).
Builds get the caller's environment less every `CYRIUS_*` but `CYRIUS_HOME`, plus `CYRIUS_STATS=1`; runs see only PATH,
HOME, `LANG=C.UTF-8`, `WINEDEBUG=-all`, and WINEPREFIX and USER when set. In scratch, a `--features` build rewrote
`cyrius.lock` and re-vendored its dependency's bundle in `lib/`, and a build restored a hand-edited `lib/` file it
includes; the real tree's sha256 over both held across each round's runs (rounds 2 to 7, and the re-pin's). Each fault
that escaped one of seven rounds of fixing and independent verification was caught later, changes no behaviour, or is
under Not pinned.

**L10, resolved at the sibling re-pin (2026-12-09).** cycc 6.7.18 prints `warning: large static data (<N> bytes)`
past 131,072 bytes of static data. At bite 2's tags (2026-12-08) it printed for the core plus `physiology` (sharira
2.1.1: 137,480 B on ELF, 137,200 on aarch64, 135,960 on PE) and the core plus `neuroscience` (mastishk 2.0.1: 132,952 /
132,512 / 131,416), though no bridge-only bundle may (CLAUDE.md). Six of the seven siblings then held a writable copy
of kimiya 2.0.1's tables beside bhava's (declared 33,512–53,152 B each; the seven copies, bhava's 46,792 B included,
were 300,424 B of `full`'s 409,464 on ELF), and DCE drops no global (cyrius issue
2026-12-07-dce-keeps-globals-only-dead-fns-use, open). At the re-pin's tags (jantu 2.0.2, bodh 2.0.2, sangha 2.0.2,
sharira 2.1.2, jivanu 2.0.3, mastishk 2.0.2, tanmatra 2.1.0, patra 1.16.6), with bhava's own tables from kimiya 2.0.2,
no set of the 39 prints the advisory on any target, `full` included. `SHAPE` records `---` for every set and
`L10_CROSSINGS` is empty. The largest static data is `full`'s: 55,152 B on ELF, 54,176 on aarch64 and 53,632 on PE,
75,920 / 76,896 / 77,440 B under the line. The largest single is `neuroscience` (24,760 B on ELF, 106,312 under), and
the largest pair `neuroscience+atomic_time` (37,208 B, 93,864 under). The siblings' copies are now kimiya 2.0.2's
`const` literals, with the same bytes as bhava's (jantu, mastishk and sharira hold all six tables; bodh, jivanu and
sangha four), and the tables are stored once: the seven bridges' string pool is 480,795 B on ELF both in the real tree
(with bhava's math layer) and on P9's empty program (src/main.cyr with no include, in scratch), so bhava's six tables
(46,792 B) add no byte to the string pool when the siblings carry them, and each table's bytes occur exactly once in
every one of the gate's 33 binaries. That is measured at the re-pin, not gated: a sibling that vendored different
table bytes would add up to 46,792 B of strings and fail no gate (string literals are not static data). The stand-in
still lacks bhava's bridge code (M10), whose globals DCE will keep.

| set | ELF bytes | aarch64 bytes | PE bytes | static ELF / aarch64 / PE | strings (ELF) | advisory |
|---|---|---|---|---|---|---|
| core | 65,448 | 315,200 | 315,392 | 4,408 / 4,304 / 2,872 | 48,399 | — |
| instinct | 470,392 | 1,748,128 | 1,704,960 | 21,904 / 21,760 / 20,384 | 415,367 | — |
| psychology | 460,120 | 1,676,504 | 1,633,280 | 10,816 / 10,688 / 9,296 | 420,273 | — |
| sociology | 486,136 | 1,768,056 | 1,714,688 | 10,200 / 10,072 / 8,664 | 446,912 | — |
| physiology | 492,256 | 1,966,536 | 1,895,424 | 22,904 / 22,696 / 21,384 | 436,230 | — |
| microbiology | 474,440 | 1,670,176 | 1,609,728 | 12,952 / 12,656 / 11,416 | 411,983 | — |
| neuroscience | 493,800 | 1,898,264 | 1,845,760 | 24,760 / 24,368 / 23,224 | 431,820 | — |
| atomic_time | 103,416 | 590,416 | 610,304 | 17,176 / 16,752 / 15,640 | 49,023 | — |
| store | 96,920 | 592,344 | 584,704 | 18,240 / 18,120 / 16,720 | 49,656 | — |
| bridges | 626,072 | 3,938,688 | 3,914,240 | 50,712 / 49,744 / 49,192 | 480,795 | — |
| full | 635,384 | 4,140,504 | 4,122,112 | 55,152 / 54,176 / 53,632 | 481,571 | — |

(The real tree's `--all --check` at the re-pin, 2026-12-09, ran twice. Before `SHAPE` was re-recorded it failed on
exactly the 69 rows of the 23 sets that stopped printing; after, it passed. Both printed the same 117 rows, times aside,
and so did an independent check's run. Bite 2's table, at the old tags (the real tree's `--all --check`, 2026-12-08,
round 2), had on ELF: core 65,472 B with 51,224 of static data, physiology 539,112 / 137,480, neuroscience 540,632 /
132,952, bridges 920,816 / 405,016, full 930,136 / 409,464.) **The pairs** print the advisory on no target; at the old
tags 19 of 28 printed it on all three (from psychology+microbiology, 134,888 B on ELF, to physiology+neuroscience,
205,000 B). Static data falls strictly from ELF to aarch64 to PE in all 39 sets (by at most 1,536 B), so the gate checks
each target. **Row 14 (§1.2)**: at the re-pin, the seven bridges on P9's empty program are 625,528 B with 50,168 B of
static data on ELF (873,464 B and 357,664 B at the old tags; row 14: 873 KB, 357,600 B), and with patra 634,840 B and
54,608 B (882,776 and 362,112 at the old tags, on P12's r2 program, §14.6). bhava's math layer adds 544 B of static data
alone (3,864 → 4,408 B), in `bridges` (50,168 → 50,712) and in `full` (54,608 → 55,152). Measured at the old tags and
not re-measured: row 14's "bayan alone is a 403 KB floor" does not reproduce (the empty program with bayan was 390,272 B
on ELF, 364,933 of it strings), and its "1.58 s compile" is near the seven's build less the dependency resolve (2.92 s
less 1.43 s: 1.49 s, in scratch). **Composition and DCE.** At the re-pin all 117 builds print no warning at all (at bite
2's tags, none but the advisory), and their binaries print `bhava ready`, nothing on stderr, and exit 0: no two bundles
clash at their locked tags (a bhava fn named like jantu's, injected, fails instinct, `bridges` and `full`). DCE is read
from each build's notes, never from `dce = true`; only x86_64 ELF compacts (cycc NOP-fills aarch64 and PE, as cyrius's
`docs/platform-status.md` records). The six kimiya carriers include `lib/bayan.cyr`, whose tables are string literals
DCE keeps (cyrius issue 2026-10-29-anuenue-dce-keeps-literals-of-dead-code, open).

**What it pins.** Every run fails (exit 1) on a failed build; a warning line (any line holding `warning`, any case) but
one advisory; a binary of the wrong machine or a size other than cycc reported; a run other than exactly `bhava ready`,
nothing on stderr, exit 0 (a qemu or wine run is retried once, a pass on the retry shown `ok*`: a cold wine prints to
stderr); DCE notes other than those asked for (on, with x86_64 ELF alone compacting; off with `--no-dce`); `[features]`
other than the eight recorded, or a `[deps.<dep>]` block without exactly `optional = true` and
`modules = ["dist/<dep>.cyr"]`; a single whose static data or string pool does not exceed the core's (at the re-pin
sociology adds the least static data, 5,792 B on ELF, and atomic_time the least string pool, 624 B), or a core byte for
byte a single; a reading that disagrees with cycc (the advisory exactly past 131,072 B; ELF's `.rodata` against
`string_data`); a binary built and never run, or a build neither read nor failed. `--check` adds CLAUDE.md's rule (no
core, one-bridge or store set prints the advisory but `L10_CROSSINGS`, empty since the re-pin) and `SHAPE`'s record of
each set's advisory per target. A usage error exits 2 with nothing on stdout; `--help` and `-h` print the docstring
(9,013 B) and exit 0, after other options too, unless `parse` raised a usage error while reading the options before them
(`--bogus -h` exits 2, `--check --no-dce -h` 0).

**The self-test** builds and runs nothing and opens only the script. Its 205 cases (198 at bite 2), each against its
expected verdict: 15 DCE notes, 22 build logs, 24 synthetic binaries, 17 runs, 32 manifests, 11 carries, 24 shapes, 10
runs added up, 3 environments, 17 runs of `main` against `_Host` (a stand-in for `Host`, `main`'s one seam to the
outside), 1 host seam, 5 record checks and 24 option lines. Then it loads the script 113 times (108 at bite 2), each
with one check removed or weakened (`MUTANTS`), and requires each to fail a case: 113 of 113. An emptied `MUTANTS`
passes (`0 of 0`), so gates.sh holds floors on both counts, every mutant caught: at least 205 cases and 113 mutants
since the re-pin (198 and 108 at bite 2). With five of the six new mutants deleted (a check's scratch copy), the
self-test printed `ok (205 cases: …; 108 of 108 mutants caught`, which those floors refuse. A reviewed change to `SHAPE`
or `L10_CROSSINGS` must also change the stand-in's sizes, the cases naming a crossing and the mutants quoting them. At
the re-pin both were re-recorded, and the stand-in's sizes are the new ELF table's (`_CORE` and each single less it;
their sum for `full` is 108,096 B, 22,976 under the line, against a real 55,152). Neither record now holds a print by a
core, single or store set, so a shapes case that needs a recorded print or crossing gives its own. A crossing recorded
and printed passes. One printed and recorded in `SHAPE` alone fails, and so does one printed while another set is
recorded. With 109,000 B more static data in its core, `_Host` puts physiology and neuroscience over the line again, and
`--check --targets elf` fails with 6 problems. New mutants: the never-rule dropped, the never-rule skipped where `SHAPE`
records the advisory, `L10_CROSSINGS` given physiology, and `SHAPE` recording physiology, a pair or `full` as printing;
each is caught (`SHAPE` recording a pair by one case only, `main`'s `--all --check` on elf, since a pair may print the
advisory). The mutant that dropped neuroscience from the old record no longer applies and is gone. In a scratch copy of
the tree with a 110,000-byte global added to the core, the real `--check --targets elf --sets
core,instinct,physiology,neuroscience,store,full` failed with 7 problems: instinct, physiology and neuroscience two each
(the rule and the shape), `full` one (the shape). An independent check's scratch faults were each caught by a gate step:
a core grown by 108,220 B, so that physiology crosses on ELF alone and neuroscience on all three targets (`--check` on
the three, 14 problems), a stale `SHAPE` row (`--check` and the self-test), `L10_CROSSINGS` left at the old two (the
self-test alone, by design), pairs crossing with no single (`--all --check` on ELF, 5 problems, `bridges` and `full`
among them, so the gate's sets catch it too), and a stale pair row (the self-test alone).

**Cost.** The gate's 33 builds and runs: 41.9–56.3 s over fifteen real-tree runs (+39–53 % on §13's 107 s; 112.2 s once,
at a load average of 14.8); ELF alone (`--ci`), 13.7–15.9 s over thirteen (32.5 s once, at 18.5). The self-test:
5.3–5.5 s in nine real-tree runs (round 7's three at a load average of 1.8–3.3), 6.5–11.9 s in twelve at 10.7–18.6.
`--all --check` (by hand, when a dependency's tag, the lock or the pin moves): 163.4 s and 167.8 s at bite 2;
178.9 s, 177.5 s and an independent check's 184.4 s at the re-pin, at load averages of 0.5–1.4. At the re-pin the
gate's 33 builds took 46.9 s and 46.8 s, and the self-test 5.7 s (four runs).

**Not pinned.**
- Sizes, counts and times beyond each single exceeding the core: an unused 4,000-byte global in the core passes.
- The pairs outside `--all --check`, and whether a pair or `bridges` exceeds its parts; a clash between two siblings'
  names (none injected: a build re-vendors `lib/`) or one an `#ifdef` hides; composition in another order; bhava's real
  bundles (M9–M10); what the siblings do when called; a message a binary prints only on a path the smoke `main` never
  takes; the binaries' contents beyond their sections.
- The advisory's hint line; ELF's eliminated count against the NOPed count; aarch64's string pool (cycc prints no stats
  there); real Windows and aarch64 hardware, and CI's wine.
- How row 14 took its figures (357,600 B against 357,664, 403 KB, 1.58 s); why, at bite 2's tags, bhava's core added 8 B
  less static data in `bridges` (47,352 B) than alone (47,360) (at the re-pin it adds 544 B in both); why six
  bayan-using singles failed in one run at round 3 with `cyrius.lock and the pinned stdlib snapshot DISAGREE`
  (concurrent cyrius runs; retries clean).
- `Host`'s methods, which only real runs reach; a weakening no mutant models: 4 of 28 and 3 of 31 further mutants by two
  verifiers survive (three in `Host`, `cyrius --version`'s environment, an untimed build, two with no reachable effect).
- `_Host`'s model (held to real logs by hand), the table (read by no check) and the self-test's own cases (reviewed).
- Why aarch64's string pool (`.rodata`) is 75 B smaller than ELF's in the 28 sets with instinct, physiology,
  neuroscience or store, and PE's `string_data` 9 B smaller than ELF's in the 9 sets with store (measured at the re-pin;
  bite 2's table recorded ELF's strings only).
- `--no-dce` at the re-pin (the self-test's DCE-off logs are 2026-12-08's); that the tables are stored once (measured,
  above, but held by no gate).
- The summary's case count adds each group's declared size: declared one too many, it printed `ok (199 cases` with 198
  run, and the floors passed it. A `MUTANTS` row modelling a stronger fault than its name says passes too.
- A `parse` honouring help only among the first two arguments, only last, anywhere before its loop, or after its later
  checks fails no case (`--sets core -h`, `-h --check`, `--bogus -h`, `--check --no-dce -h` then exit 2, 2, 0, 2).
- `python3 -OO` (`--help` prints `None`; the self-test fails 1 case); a host without a C.UTF-8 locale (here Python sets
  `LC_CTYPE=C.UTF-8` under `env -i python3 -I`, so the environment is not empty; with an empty one the self-test fails).

### 14.8 P10, `dyn BhvStore` through patra: `p10_store.cyr`

`scripts/probes/p10_store.cyr` (1,320 lines), `p10_store.compile` (24 lines, 13 facts), `p10_store.expected` (122 lines,
one reference for all three targets) and `p10_store.features` (2 lines: `store`, so every build takes patra 1.16.6's
bundle from `lib/`) hold a store trait of ADR 013 Decision 1's shape to cyrius 6.7.18 and patra 1.16.6 on x86_64 ELF,
aarch64 (qemu-aarch64 11.1.4) and x86_64 PE (wine 11.23). Six rounds of fixing and independent verification shaped it:
in the last, 14 faults ran through `run.sh`, each caught on all three targets; its verifier re-ran 3 and added 4,
catching all but one. patra's own faults were built directly by `include` of a modified copy of `lib/patra.cyr`, round
1's through a throwaway `CYRIUS_HOME` (cyrius 6.7.18 refuses an edited cached checkout; a build re-vendors `lib/`).

**The trait**, `BhvP10Store`, has six members of ADR 013's shapes and one default: a five-argument `save`; `load` and
`remove`, which write found or existed (and the document) through out-pointers; `list`; `count(): Result`; `raw()`, the
backend's last native code; and `spread(a..h)`, eight arguments, nine words with `self`: 3 on the stack on ELF and
aarch64 and 5 on PE (cyrius passes 6 in registers on x86_64 and aarch64, not AAPCS64's 8, and 4 on PE: its
`docs/ffi/fncall-abi.md`). `BhvP10Mem` keeps 16 records a table and refuses an id over 255 bytes at every member taking
one (Decision 4). `BhvP10Patra` follows ADR 013 (`id STR`, `data TEXT`, values bound, DELETE + INSERT in a transaction
rolled back on any failure) and checks no id length, so the lines show patra's answers; its mode 1, for P10-07, saves by
UPDATE, then INSERT when no row changed. patra's log lives from a `patra_begin` to its rollback (P10-06.01) or commit
(patra.cyr:1624). The probe removes both files first and last; P10-08 shows a decoy log removed and counts the lines.

**What the lines pin** (identical on the three targets):
- **P10-01.** Before `patra_init`, `patra_open` answers 0 and creates no file, and the store's open refuses. A record of
  an i64 and a dyn is 24 bytes and one of two dyns 32: a dyn is two words (`sizeof(dyn T)` is refused, not pinned).
- **P10-02 and P10-03**, the round trip through each store (41 lines each, equal but at .28–.30, .33–.34 and .36's raw
  code), repeat the plan's planning probe (the five-argument save, the `Result` count). Documents of 33, 300 (every byte
  value), 10,000 (three of patra's 4,072-byte chain pages), 0 (found, length 0), 16 (UTF-8), 4,072 and 4,073 bytes
  round-trip, as do the empty id and a 255-byte id. A save replaces (one row per id); "not found" is code 0 with found 0
  (`"A"` beside `"a"` too), a missing table code 1 (Decision 2); a 100-byte buffer gives code 3 and the length needed;
  tables stay apart; `count()?` in a fn returning `Ok(2 × rows)` unwraps `Ok(8)` (.23 prints 16). `list` orders `""` <
  `"B"` < `"a"` < `"ab"` < `"a"`0x7F < `"b"` < 255×`"k"` < `"été"` on both stores: memcmp then length, SQLite's binary
  collation, 2.1.0's `ORDER BY id` (for ids without a NUL). A 256-byte id is code 2 at the memory store's save, load and
  remove, but patra refuses only its save (`PATRA_ERR_ROWSZ`, raw 8, no row), answering a load not found and a remove
  not existed: only bhava's check (Decision 4, L9) makes it an error throughout. patra finds spirit id `"n"` NUL `"x"`
  by `"n"`, not by its 3 bytes (a STR slot is NUL-terminated; .32–.34). `spread(1..8)` gives 12345678 through each dyn.
  A save of length -1 keeps the old document (.36–.37): the memory store refuses it first, patra after its DELETE,
  rolled back.
- **P10-04**, a transaction open at the close. .01 `0 0 1 1 0 0 0 6`: in a `patra_begin`, the store's remove of id 1
  answers existed 1 with the log present; through the dyn on that handle id 1 is not found and `count()` is `Ok(6)`. .02
  `0 1 0`: the close returns 0, clears the handle and leaves no log, so the transaction was resolved on the real handle
  (`patra_close` rolls back an open one, patra.cyr:6511); the dyn then answers `Err(1)` and code 1 (.03–.05), and the
  reopened file's 7 ids and id 1's old document show the rollback (.07, .08). `patra_close(0)` also returns 0, so .06's
  last value checks the close: the descriptor read through `DB_FD` (patra.cyr:6066) before it equals the reopened
  store's, true by POSIX's lowest-free rule only when it was released (wine alike; real Windows not measured).
- **The stop.** P10-04 stops after .02, and P10-06 after .04, when the log is left: the reopen's `patra_open` does not
  wait (`LOCK_NB`, patra.cyr:6393), but its first statement waits with no timeout (`flock`, :265). Without it, a close
  clearing the handle before `patra_close` hung there on all three targets (scratch: a marker after its `patra_open`
  printed, one after its `CREATE TABLE` did not).
- **P10-05**: dyns in records (`struct { id; o: dyn BhvP10Store; }`), called through the field, copied out and assigned.
  **P10-06**: a store closed in a transaction leaves no log and a new raw handle reuses its descriptor (.03 `1 0 1`); a
  second raw handle beside it reads another `DB_FD` value (.04 `1 1`), so the field tells live handles apart.
- **P10-07**, repeated saves of one id (Decision 5). Per mode, on a new file, id 0 is saved once (10,000 bytes, 3 chain
  pages), 16 more times after a reopen (the last another document), and loaded after a second reopen. DELETE + INSERT
  keeps the file at 36,864 bytes (9 pages of 4,096) after the first save, the 17th and the reopen; UPDATE ends at 49,152
  bytes (12 pages), 3 more, as many as the chain. In both, all 16 saves answer 0, one row is left, and the reopened file
  holds the last save's document (.06, .13). .01's and .08's last value, 1: the new store and a raw handle beside it
  reuse P10-06's two descriptors, so a handle left open from P10-06 through the first mode fails .01 or .08 everywhere.

**Measured in scratch, not pinned** (ELF; counts are `HDR_PGCOUNT`, the file one page more). On ADR 013's unindexed
tables, 200 saves of one id held the first save's count by DELETE + INSERT (6 for 33 bytes, 8 for 10,000) or P3's INSERT
then DELETE; UPDATE grew once, at the second save, then held. With `CREATE INDEX ON personality_profiles (id)` (both
tables, 33 bytes), DELETE + INSERT grew from 7 to 9 at the 64th save, then one every 32, 13 at the 192nd; a `VACUUM
personality_profiles` after the 200th returned 0 and gave no page back (it compacts the index's leaves): growth resumed
at save 263, and 400 saves left 77,824 bytes (19 pages) against 81,920 (20) without it. §14.9's growth is this case,
patra indexing a table whose first column is INT (patra.cyr:4841): P3's cycle gave 6 after the 63rd cycle (the first as
1), one every 32, 16 after the 383rd (69,632 bytes after 400); `VACUUM p3` after the 200th returned 0 and left 10,
growth resumed after the 264th, 15 after the 392nd (65,536 bytes). An `(id STR, name TEXT)` table held 5 over 200.

**Compile facts** (13, ELF: 12 refuse, 1 warns). A call through a dyn refuses named arguments (`P10_NAMED`) and a
generic, variadic or multiple-value member or one without an untyped `self` first (`P10_GENERIC`, `P10_VARIADIC`,
`P10_MULTI`, `P10_NOSELF`). Forming refuses an 8-byte struct `self` by value (`P10_SELFVAL`), an untyped parameter where
the trait says `*i64` (`P10_PARAMTYPE`) and an untyped name (`P10_UNTYPED`); also refused: an impl's `: i64` `count` for
a `: Result` member (`P10_RETTYPE`), and `return h.o;` of a dyn field (`P10_RETFIELD`; cyrius issue
2026-12-06-return-of-a-dyn-field-is-refused, open). A wrong argument count (`P10_COUNT`) and a one-name `: Result` bind
(`P10_ONEBIND`) are refused as at every call. A `#deprecated` vtable method warns at each forming (`P10_DEPRECATED`).

**Also measured, not pinned.** The probe, one file holding the trait and both impls, lints clean (0 warnings, exit 0).
In scratch an impl's file alone fails lint (exit 1, no warning line), while the trait's file alone and the impl's file
with an `include` of the trait's lint clean, so L17 bites `[lib]` modules, which never include one another. A save that
drops its rollback leaves its transaction open; the next `patra_begin` returns `PATRA_OK` inside it (patra.cyr:8089),
and its commit commits the dangling DELETE. A 16-byte `self` by value forms a dyn. Not measured: threads, the snapshot
`seq`, crash recovery, real Windows, and the stderr line patra writes before `patra_init` (stderr is not compared).

**Cost** (load average about 13). Builds take 943–1,243 ms, warning-free; binaries are 262,320 (ELF), 552,928 (aarch64)
and 508,928 (PE) bytes. A run's median is 1,313 ms on ELF, 1,557 under qemu and 1,413 under wine (ten each). P10-07's 34
synced saves cost at most 19–22 ms each (rounds 4–5). `run.sh p10_store`: 21.2 s in scratch, 20.8 s in the real tree.

**Not pinned** (each measured as shown):
- `P10_ONEBIND` with a direct call in place of the dyn's passes too: the refusal is the general `Result` rule.
- Equivalent: the page count as bytes / 4,072 or rounded up (still 9 and 12); the first store's mode unset; sizes read
  before each close (synced at commit); a `patra_rollback` before the close; P10-04.01's code and found swapped (both
  0); the `patra_initialized` check or the first file removal dropped; P10-07 making only its 16th save but counting 16;
  the memory store's negative-length check dropped (`alloc(0)` returns 0: still refused).
- Leaks (memory is P3's, §14.9) print the reference: `patra_finalize` or `patra_result_free` dropped in load (round 1),
  a `patra_close` without its free (built directly). A rollback leaking the log's descriptor (built directly) prints the
  122 lines on ELF (wine fails at P10-03.34): P10-04.06 and P10-06.03 read the database's descriptor, and P10-07
  compares with descriptors read after every leak. A leaking commit fails at P10-07.08 on ELF, at P10-03.03 under wine.
- P10-06.04 shows that `_bhv_p10_fd`'s field differs between live handles, not that it is the descriptor. Returning the
  handle pointer, which also differs and recurs after a close, prints the 122 lines on all three (B1 still caught); a
  `patra_close` without `sys_close` (built directly) then passes on ELF, not wine. A pin move re-checks `DB_FD`.
- Saves past 17 a mode, an index, VACUUM and the lock wait (scratch; left to M9); descriptor reuse on real Windows.

### 14.9 P3, the memory soak: `p3_soak.cyr`

`scripts/probes/p3_soak.cyr` (1,381 lines, 66 fns), `p3_soak.compile` (5 lines, 1 fact: `clean P3_LONG`),
`p3_soak.expected` (52 lines, one reference for the three targets) and `p3_soak.features` (1 line: `store`) soak,
through the cyrius 6.7.18 stdlib, what M1a's `src/owned.cyr` will stand on (D14; sharira 2.1.1's ADR 007):
`lib/freelist.cyr` (the probe includes it, vendored as `store`'s leaf, not in `[deps]` stdlib) with `lib/poison.cyr`'s
run-time poison mode, and `lib/alloc.cyr`'s bump heap; and the memory, page slab and descriptors of bhava's store, patra
1.16.6 (D8, ADR 013; P10, §14.8, probes its calls). The builds are 249,304 bytes (ELF), 556,256 (aarch64) and 504,320
(PE). Eight rounds of fixing, seven independently verified, shaped it; the last re-ran the earlier rounds' faults and 3
new ones in a scratch copy (617 target runs). Each is caught, listed under Not pinned, or harmless where it passes: an
edit that writes or hides nothing, or a large block unmapped a page short on PE, where munmap is VirtualFree with
MEM_RELEASE (since 6.6.20), which frees the whole mapping.

**The soaks** run W warm-up cycles, a snapshot, M measured cycles and a snapshot, and print what changed (W = 4, M = 16;
the store 8 and 16). **P3-01** (11 lines): 16-, 40- and 72-byte record arrays pushed to 120, 100 and 37, each growth an
fl_alloc of the doubled capacity, a copy and an fl_free of the old block (sharira's `_shar_arr_reserve`), through the
classes from 128 B to 4 KiB and two large mappings. **P3-02** (11): a name arena of 48 names, most in 1,024-byte chunks,
3 in chunks of their own, 1 in a large one, 5 empty. **P3-03** (14): both under `fl_poison_enable()` (blocks 88 bytes
larger with two redzones, on the live list until freed; a freed class block filled with `fl_poison_byte()`). **P3-04**
(16): the store, poisoned through .13; a cycle runs patra_open, patra_begin, an UPDATE of the one row, patra_commit (a
WAL made and removed), a SELECT reading it back and patra_close. Page buffers come from patra's slab (`pg_alloc`), a
per-thread stack of up to 32 that never frees one; the poisoned setup leaves some there, listed. A hook refuses, each
cycle, the 16-byte array's 16 → 32 growth (P3-01.03), name 21's own chunk (P3-02.03) and the second head chunk
(P3-02.04); each leaves its array or arena as it was and the retry succeeds (20 20 0 each; P3-03.03 = 60 20 20 20 0).

**The snapshot** reads internals, since 6.7.18 has no public freelist or slab accounting (a pin move renaming one fails
the build), and prints counts and differences, never an address: alloc_used(), the nine class lists' lengths
(`_fl_heads`; -1 for a list not ending within 10,000,000 blocks), the arena's chunk and bump, the live list's length and
the slab's depth (`TLS_SLAB_TOP`). Plain, a large block is seen by its address: on the three targets a freed mapping's
address went to the next one of its size in every cycle (16 of 16; 16,000 of 16,000 under P3_LONG). poison_sweep() walks
the live list with no bound (a planted double free hung it), so the probe's sweeps go through `_bhv_p3_sweep`, whose
guard walks at most `_poison_fl_n` blocks with a copy of `_poison_fl_check`'s header test; a list that never ends adds 1
to the damage, unswept. poison's own sweep (from the 1,024th poisoned allocation; a run has 958) is unguarded.

**Writes after free.** fl_alloc fills a block again when it hands it out and never checks the old fill, so poison mode
alone sees no write into a freed block (patra_close writing into its freed handle passed all 52 lines before the count).
After each patra call from the setup's patra_open to the end of the measured cycles (172 counts), `_bhv_p3_unfilled`
counts the class-list blocks whose capacity (16 << c bytes on list c) is not all fill; the most is 16 (P3-04.05's second
value), blocks P3-01 and P3-02 freed plain. The control frees a 96-byte block, checks that its class word is a class and
it heads that list (else -1 -1), writes a 0 word over the last 8 bytes of its 256-byte capacity (by `_fl_capacity`),
counts, restores and counts: 1 0. In scratch, a count stopping short of a capacity's end reads 1 16 0 0.

**What it pins** (each line the same on the three targets; a fault's values were measured in scratch):
- **Steady state** (P3-01 to P3-03): lists same (1), arena 1 0, alloc_used() up 0, no fl_free failing, large blocks at
  fixed addresses (0 16; P3-01.08, P3-03.09), all read back (20), P3-03's live list up 0 (.04, .08), no redzone damage
  (P3-03.10 = 0 0 200). A read after free: the record plain, fill poisoned (P3-01.09 = 16 0, P3-03.11 = 0 16).
- **The store**: P3-04.01 = 0 3; .02 = 8 16 1 0 (the warm-up's live list up 1, the dedup list below, the slab up 0;
  a block kept once there reads 8 16 2 0, a page buffer 8 16 1 -1); .03 = 16 16 16 16 (PATRA_OK and read back, a WAL in
  each transaction and none after, the page count held); .04 = 512 32 0; .05's 1 16 (a word written after every
  patra_close's free reads 17); .06 = 1 0; .07 = 0 0 0 (live list and slab growth, fl_poison_violations(); a byte past
  every WAL before-image reads 0 0 72); .08's 0 (a sweep of the live list, the slab's page buffers on it); .09 = 16 1
  (descriptors); .13 = 0 10 0 (a sweep of 10 after the patra_close control's repair; patra_init run plain reads 7);
  .16 = 0 0 0 (the probe's three files gone).
- **Eight controls** put in a leak, overrun or write, then repair and check it, so a pin move that blinds the accounting
  changes a line: an fl_free dropped in 4 cycles (P3-01.10 = -1 1 3120, 3 × the 1 KiB class's 1,040 bytes; repaired 4 1
  0); an arena never freed (P3-02.10 = -8 1 25856; 24 1 0); a large fl_free dropped (P3-03.12 = 4 1 0 1; 0 2); a byte
  past a live block (P3-03.14 = 1 1); the count's control (P3-04.05's 1 0); a byte past the slab's top page buffer,
  restored (P3-04.08's 1 0); patra_close skipped in 4 cycles (P3-04.10 = 1 0; .11 = 6 -2 -1 816, 4 handles and 2 page
  buffers listed, 3 handles' 272-byte blocks bumped; .12 = 4 1 2 2), run only after clean cycles, since a kept
  transaction's lock (flock; LockFileEx on PE) would stall the next patra_begin; and a descriptor kept above one closed
  again (P3-04.14 = 1 0; .15 = 1). Two sweeps also print poison's report line to stderr, which run.sh ignores.

**What it found.**
- **Steady after one cycle**: with one warm-up cycle only lines counting cycles change. The dedup list (wal_start's 512
  bytes; found in scratch) stays in its WAL slot; lib/patra.cyr says patra_close frees it, but at 1.16.6 it does not.
- **patra 1.16.6 leaks bump heap at every open** (L18): its WAL path, round8(strlen(path) + 5) bytes ("bump-allocated
  and cannot be returned"), 32 for P3's 26-byte path (P3-04.04; 51,200 over P3_LONG). 1.17.0 (2026-12-07) frees it;
  1.16.6 with that change (scratch) reads P3-04.04 = 0 0 0 and P3-04.11 = 10 -2 -2 1248 on the three targets, and no
  other line changes.
- **The slab hides page buffers from fl_free's checks**: with the setup plain, a byte past every page buffer and a
  header buffer kept in a measured cycle passed; poisoned, they read P3-04.08 = 4 4 4 and P3-04.07 = 0 -1 0.
- **One descriptor cannot show a leak**: descriptors and wine's HANDLEs are lowest free first, so a leak above a freed
  one hides: one open missed a dropped WAL close in wal_commit (ELF, aarch64); 8 held opens catch it (P3-04.09, .14).
- **INSERT + DELETE grows the file; VACUUM does not shrink it** (scratch, the three targets alike; not pinned). The
  counts are `HDR_PGCOUNT`, which counts the header as page 0; the file is one page longer (20,480 bytes at 4, 45,056 at
  10). With one INSERT and one DELETE of id 7 a cycle on P3's `(id INT, name STR)` table reopened each cycle, the count
  stayed at 4 for 62 cycles; the 63rd took it to 6, then one every 32 (the 95th, 127th, 159th, 191st): 10 after 200, 16
  after 400. patra indexes the first INT column itself; DELETE leaves a tombstone. `VACUUM p3` after the 200th returned
  PATRA_OK and removed the 200 tombstones from the index leaves but freed no page (count 10, free list empty); growth
  resumed at the 264th cycle, against the 223rd without it. UPDATE in place holds it (P3-04.03; P3_LONG's 1,600 cycles);
  a DELETE + INSERT cycle (5 page buffers, UPDATE's 3) fails first at P3-04.02 (8 16 2 1): P3 pins no such growth.

**P3_LONG and cost.** `-D P3_LONG` (by hand) multiplies the measured cycles by 1,000 (16,000) and the store's by 100
(1,600): the 19 lines printing a cycle count or a total change, the rest match (P3-04.05's 1 16 1 0 over 11,260 counts).
In scratch it ran in 34.7 s (ELF), 81.9 s (aarch64) and 33.4 s (PE), load 2.3 to 2.7. `run.sh p3_soak` took 4.6 s twice
in the real tree (load 1.0); in scratch (rounds 7 and 8, loads 0.9 to 17.4) a run took 0.32 to 0.39 s on ELF, 0.44 to
0.61 s on aarch64 and 0.33 to 11.30 s on PE.

**Not pinned.**
- Real Windows and CI's wine 9.0 (every PE value is wine 11.23's); aarch64's kernel (qemu-user runs on x86_64's); the
  mapping and handle reuse P3 relies on (kernel and wine behaviour, no API promise); threads; patra's BATCH mode,
  several handles; PE's run-time spread.
- A PE run that stops writing: three batch runs stopped in the store after 36 or 37 lines with exit 0, each whole when
  run alone; 52 clean runs (rounds 6 and 7) and the 209 that finished in round 8's batches did not. run.sh reports it
  as a failure (in CI, a false one).
- No line prints alloc_used() after patra_init (53,272 bytes on ELF and aarch64, 50,200 on PE: TLS blocks of 4,096 and
  1,024), descriptor numbers or addresses, or the scratch findings: the setup's 8 page buffers, 4 left on the slab; a
  cycle's 4 large blocks and at most 3 page buffers, none new; which block the first cycle keeps.
- A P3-04.08 sweep that bypasses `_bhv_p3_sweep` passes clean; the guard's copied test (not tried against a changed
  stdlib); a guard that never reports a list that does not end passes clean, and the double free then hangs to a
  timeout; P3-04.02's slab baseline read after the warm-up passes clean, and a kept page buffer then fails at P3-04.11.
- Writes after free P3-04.05 misses: a block freed and taken again within one patra call (a word into the first class
  block patra_begin frees passes); writes outside the counted window (the repair's closes); a count kept as the last, or
  taken before each call (16 clean; each misses a write in one close), or only the close's taken before it (16 clean);
  the control's word at the user pointer (1 0, then a half-capacity or word-short count passes); a count that skips the
  4 KiB list (16, 1 0: patra frees class blocks only into the 128-, 256- and 512-byte lists there); a write of the fill
  byte, or into a block's link or class word (not tried).
- owned.cyr itself (M1a's suites should repeat these checks, the count and its control too); the freelist soaks' write
  after free; a page buffer used after pg_free; RSS and mappings (a mapping leaked by code that never runs poisoned, the
  two compared blocks aside); alloc() past PE's reserve; fd exhaustion.

### 14.10 `gen_f64.py`: the open findings closed

`gen_f64.py --check` now refuses the silent forms bite 1's probes measured (§9, "Integers into float slots"; §13,
"Open") in tier code and, but for their bit idioms, in the hand-written shared files, and two kinds of comment whose
twin may be false; §14.4's bare word in prose stays unseen (below). `scripts/gen_f64.py` grows from 2,860 lines to 4,729
and `scripts/oracle/README.md` from 569 to 664. P0 gains 67 ids, 64 output lines and 3 compile facts (`p0_forms.cyr`
2,670 lines to 3,512, `.compile` 77 facts to 80, `.expected` 188 lines to 252: §14.1). No `src/` file changed. Eight
rounds of fixing and seven independent verifications shaped it; each of their 49 findings is closed or listed below.

**What it refuses now** (x an f32, n an integer, q a `*f32`):
- **`closure`**: a closure literal (`|x| x * k`, `|| 42`), in tier code and a hand-written shared file. No other rule
  reads its body, and a captured f32 left of `*` multiplies the bit patterns (P0-11.01).
- **`int-slot`**: an integer into a float slot keeps its bits (P0F-07, P0F-08). The slots: a variable, a typed global, a
  field, an element (`*(q + 1)`, `*f(p)`), a parameter (`f64_sqrt(4)`), a struct literal's field, positional or named
  (P0F-07.70–.71; given 7 it warns: P0F_07_72), a `: f64` or `# f32` return. The integers: an i64 name, an integer const
  or enum member, negated or not, any integer literal, an integer chain whole, in parentheses, negated or led by a
  parenthesized group, `~n` and `!n` (P0F-07.77–.85), a known fn's integer result or a load's (P0-12.07–.09), a `*i64`'s
  element or deref (P0F-07.73–.74), a comparison's, `&&`'s or `||`'s 0 or 1 (P0F-07.75), a pointer with its deref
  forgotten (P0F-07.88), an untyped field, and an untyped local bound to anything but a typed copy. 0 has its own
  message: it is right only because its bits are +0.0's (P0F-07.45).
- **`untyped-param`**: an untyped parameter, the integer the compiler takes it for (P0F-01.20, P0F-05.20, P0F-07.68–.69;
  `x * n` warns: P0F_05_21), refused by name beside a float or in a float slot; no local takes its name (P0F_07_76).
- **Untyped globals, locals and consts.** A global given an integer literal or an integer chain, and a const given such
  a chain, are integers (`x < G7` on `var G7 = 3 + 4;` is 0 for x = 0.5, Rust's 1: P0F-01.21). A global given a float, a
  float literal chain or a float const's name holds the binary64's word (P0F-09.16, .19–.20); it, one given a float
  global's negation and a tier module's untyped local given a float are refused (`untyped-float`); one given a typed
  float global's name holds its word and keeps its type (P0F-09.15, .17–.18). A const given a float literal chain is an
  f64 (P0F-01.24, .28), one given a negative float literal or a float const's name, negated or not, a float
  (P0F-01.25–.27): beside an f32 each is refused, `mix` or `lit-f32`.
- **Chains of float literals** are f64s (P0F-09.14): beside an f32, in parentheses or as a const, `mix` (P0F-01.23–.24,
  .28). Into an f32 slot one is computed in binary64 and rounded once (`var y: f32 = 0.1 * 0.1` is 0x3C23D70A, Rust's
  0x3C23D70B: P0F-07.89–.91), `narrow`, its message naming the f32_from form (Rust's bits: P0F-07.92). Returned by an
  `# f32` fn it is the binary64's word (`lit-return`: P0F-08.13). Into an f64 it passes.
- **Typed addresses.** A deref of a parenthesized address is a typed pointer q's element when q stands either side of a
  sum (`*(1 + q)`: P0F-10.28) or left of a difference, and a `: *T` fn's result is its typed pointer: `*f(p) = x` and
  `*(f(p) + 1) = x` pass (P0F-10.29–.30), `= n` there or at `*(q + 1)` is `int-slot` (P0F-07.86–.87). `x < q` is
  `int-mix` (q's low 32 bits: P0F-01.22). A tier module's call of a shared fn returning `*f32` with no twin is `banned`.
- **`untyped-ptr`**: a float stored through an address with no typed pointer and an untyped word (an untyped parameter,
  local, field or global, a pointer's untyped copy, an integer, `*(q | 0)`): an f32 writes 8 bytes, zeroing the f32
  after it (P0F-10.10–.15, .19–.20, .22–.23, .32); an f64 its own 8 (P0F-10.16), refused for the convention.
- **`int-ptr`**: a float stored through an integer pointer or array: through a `*i64` an f32 zeroes the f32 after it
  (P0F-10.17–.18, .21), through a `*u8` it writes its low byte (P0F-10.25); and a float passed to store8, store16 or
  store64 (`store64(v, x)` zeroes the next f32: P0F-10.26). In a hand-written shared file an f64 passed to store32 is
  refused too (it writes its low word: P0F-10.31), and an f64 into store64 and an f32 into store32 pass.
- **`rust-cast`**: Rust's `as f32` in a comment's code span (CommonMark's rule, each span tested alone). Kept in the
  twin, it changes 5 comment lines of sharira 2.1.1's twins: right in 3 island crossings, false in 2 suite formulas
  whose twin computes `as f64`.
- **`precisions`**: a comment pairing the precisions in either order by and, or, to, into, vs, versus, `&`, a hyphenated
  -to-, -and-, -or- or -vs-, or an arrow (`-`, `=` or `~` repeated with `<` before, `>` after or both, or a character of
  U+2190–U+21FF or U+27F0–U+27FF; the self-test pins 19 arrows), with an article or none, in a code span or possessive.
  Both comment rules read a paragraph of full-line comments as one text. Elsewhere the bare word f32 becomes f64, except
  in a path or file name.

**The hand-written shared files** are those no script generates or vendors (`GENERATED_SHARED`'s constants.cyr,
crmath_data.cyr, crmath.cyr and, from M1b, fmtf.cyr and ucd.cyr; and every `_data.cyr`): today `src/mathx.cyr`,
`src/crf32.cyr` and `src/main.cyr`. Every mode but `--file` holds them to the type-aware check and the closure rule,
accepting the math helpers' three forms: a value bound untyped in a fn, a float's address into `load*` / `store*`, and a
bit idiom in a float slot or returned as f32 bits. A bit idiom is a hex literal given whole, f32_from's result, a load
of a float's address (`&x`, or one led by a float pointer or array), a word fn's call, a chain whose last top-level
operator is a bit operator or a shift, holding one of those calls or a bit local, or a bit local or parameter; a hex
literal inside a chain is none. Per file, to a fixpoint: each binding of a bit local is a bit idiom, judged once in
source order; a bit parameter's fn gets one at each call in its file, is named in no other file and has no pointer
taken; every return of a word fn is a bit idiom, or one is that is no lone hex literal (today 5 bit parameters of 4 fns,
17 word fns). The three files give 0 refusals. Nine silent forms injected into mathx.cyr helpers compile with no warning
and fail only the parity corpus (`_bhv_clamp_or`'s `x < 0.5`: 123 failing rows); the check refuses each before a build,
and in a helper with no parity rows too (both measured on earlier versions).

**Running time.** `Typer.primary` types each parenthesized group once per fn, in a slot's value and out of one, so its
calls grow linearly with nesting: the self-test's 24-deep chain takes 1,154 (bound: 4,000 calls and 2 s), and an 18-deep
integer polynomial checks in 0.1 s, where typing each group twice at each level took 15.8 s. Time grows faster (on an
earlier version: an i64-slot chain 0.281 s at depth 192 and 3.825 s into an f32, nested derefs 1.192 s at 96).

**Verified** on the real tree: `--self-test` passes, three runs byte-identical (the sample's 160 lines and fixpoint; 253
refused, 7 suite and 33 accepted forms; 62 refused and 20 accepted shared-file forms; strings, includes, the header, 215
shared names, 4 doctored files; 27 `--check` and write steps and 9 `--file` steps; 5 compiler outputs; the 24-deep
chain). `--check .` passes (0 tier modules, 6 shared files, 3 hand-written, 0 twins); `--build` gives both tiers and
`[lib.dual]`, 65,584 bytes each, 0 warnings; `run.sh p0_forms` passes; P11's twin is byte-identical to bite 1's.

**Mutants and faults.** Of 324 mutants (all rounds' and verifications'), each applied alone, 14 mutate code that is gone
and 301 of the 310 that apply make `--self-test` fail. Of the 9 survivors, 7 change no outcome a compiling form reaches
and 2 only forms a hostile author writes (two typed pointers in one address; `*(1 - q)`, `*(q - p)`). Of 48 tree faults,
each in a tree copy with a tier module and its suite, the 37 wrong forms are refused, and the 11 that should pass pass,
10 building with 0 warnings (T8, the 18-deep polynomial, compiled with none at the fourth verification).

**Audits.** On jantu 2.0.1 (24 tier modules, 28 hand-written shared files) and sharira 2.1.1 (18 and 14), prefixes
renamed, read by bhava's file rules (§8's 23 and 16 are the tier modules each sibling twins in `src/f64/`, its
`_data.cyr` twins aside; bhava's rules add both siblings' `debug.cyr` and sharira's `preset.cyr`): 416 and 380
refusals, the same file, line, key and message on the last three versions. On 3,510 other sibling `src/**/*.cyr`
files read as hand-written shared files (1,347 with float code): 28,565 refusals by file, line and key, on 24,944 lines
(int-slot 21,529, untyped-param 4,692, undeclared-f64 1,702, 642 of seven other keys), the same on the previous
version. **Cost** (three interleaved runs, load average 1.9 to 4.4): `--check` 0.139–0.141 s, `--self-test`
3.259–3.305 s, `--build` 0.642–0.660 s.

**Not pinned, and limits:**
- `GENERATED_SHARED`'s choice for M1b's fmtf.cyr and ucd.cyr, which have not landed.
- Passing in a comment, its twin saying f64: the bare word meaning binary32 ("has no f32"); a pairing worded otherwise
  (`f32, not f64`) or joined by no arrow (`f32 + f64`); one run across a blank `#`, into a `#` line with no space after
  it, or on from a comment after code.
- Untyped, so passing (values not measured): `x < bhv_n()`, a known fn's integer result; `x < q + 1`; `x < B` on
  `const B = A * 2.0;`, `= A + C;` or `= -(A);`, A a float const; a global given a `: f64` call (a local's is an f64:
  P0F-09.04) or another global's name the check cannot type.
- An untyped global given a float const's name is refused at its declaration; its uses are untyped (`H > 2` on
  `var H = B;`, B a float const 0.5, is 1, Rust's 0: scratch, x86_64 ELF).
- A store through an untypable address passes: a call with no signature (`*(alloc(16) + 4) = x`), and `= x` or `= n`
  through `*(a + 1)` on a local `f32[N]` (the float store stopped with SIGSEGV: scratch, x86_64 ELF).
- `*(1 - q)`, `*(q - p)` (an element count, P0-01) and `*(q * 2)` are typed as q's element: a float stored there passes;
  what the compiler stores is not measured.
- An `f32[N]` name with its subscript forgotten (`x < a`, `var e: f32 = a`) passes: the compiler reads the word there
  (`var e: f64 = T` on a global `f32[4]` gave 0x000000003f000000: scratch, x86_64 ELF).
- Refused on scratch values alone (x86_64 ELF, no warning): `x < -(0.5 + 0.25)` is 1 for x = −0.5, `x < K` on
  `const K = (0.5);` 0 for x = 0.25, `GG > 2` on `var GG = -GF;` (GF: f64 −1.0) 1, where Rust's are 0, 1 and 0.
- Refused though right: an f64 through an untyped pointer or a `*i64` and an f32 through a `*u32` (P0F-10.16, .27, .24);
  `var y: f32 = 1.0 / 3.0` (Rust's bits) and u read into an f64 after the refused `var u = 1.0 / 3.0;` (int-slot, its
  word right; scratch, x86_64 ELF).
- In a shared file, passing as bit idioms: `store32(p, load64(&d))` (no hand-written file calls store32); an integer
  field of a float's bits (`(load64(&x) >> 52) & 0x7FF`); a word fn's integer key (`_bhv_total_key`) or integer return
  beside its bit return; a bit local's copy made in a loop before the local is given an integer.
- Also there: a load at any offset from a float pointer reads bits (`load64(p + 8 * k)` steps 8·k elements: P0-01); the
  bit analysis is per file and a least fixpoint (another file's word fn is no bit idiom; a parameter given bits only by
  its own recursion is none); a local typed anywhere in its fn is no bit local; `load64(&x) + 1` is refused.
- A long flat chain costs cubic time (`b + b + …` in an i64 slot: 1.8 s at 200 terms, 14.5 s at 400; 1,000 raise
  RecursionError; an earlier version), state.md's open item.

### 14.11 P4, JSON at the pin: `p4_json.cyr`, `p4_json.py` and `json_ref.py`

P4 measures what M1b's `src/json.cyr` will stand on, through the cyrius 6.7.18 stdlib: bayan 1.11.1's tree parser
(`bayan_json_v_parse_ctx`, the path json.cyr takes), the stdlib's `f64_parse_n` behind it, bayan's printer and
chrono.cyr's RFC 3339, each beside the accurate answer: the binary64 and binary32 nearest a number's text (MPFR),
serde_json 1.0.154's and JavaScript's text (`json_ref.py`) and chrono 0.4.45's (`rfc3339_ref.py`). It builds no module:
`json.cyr`, `fmtf.cyr` and `time.cyr` are M1b's. `scripts/probes/p4_json.cyr` (2,118 lines, 537 of them
`p4_json.py --table`'s table) prints the 220 lines its reference `p4_json.py` (1,350 lines) prints, identical on the
three targets (`scripts/probes/run.sh p4_json`, 2026-12-09: `probes: all ok (1 probes on 3 targets, 4 checks)`);
`p4_json.compile` (8 lines) holds 1 fact, `clean P4_DUMP`. The builds: 577,256 bytes (ELF), 1,490,504 (aarch64),
1,410,560 (PE). The probe includes `lib/bayan.cyr` directly (a locked leaf the sibling bundles vendor; it joins
`[deps] stdlib` with json.cyr at M1b). Like every plain build here, it notes that 30 lib/ files, bayan.cyr among them,
are outside the declared footprint: a note, not a warning.

**The reference.** `p4_json.py` models bayan and chrono.cyr from their text, each rule cited by line (bayan's every
message and offset, a FLOAT's value as MPFR's nearest binary64 after `f64_parse_n`'s exponent saturation, I/2026-11-17;
chrono.cyr's truncating `/` and `%`, year loops from 1970, `store8`'s bytes and the NUL end). bayan's printer is the one
recorded table (P4-07, 19 texts, each with its reason). Most lines show the pin's answer beside the accurate one, with a
flag (P4-02's give bayan's verdict alone), so a defect is a canary next to the correct answer. The probe's table is the
reference's output pasted in: the reference exits 1 naming a stale table, and the hashes (P2's step, §14.2) fold every
text, so a drift fails a line too. Each of the 62 hashed lines has a `--dump <id>` in the reference and the same
`D <id> …` items in a `-D P4_DUMP` build (checked: identical). The lines hold bayan and chrono.cyr to the models, not
the models to each other. Of the oracles' texts only json_ref's document layout (again by the probe's `_bhv_p4_build`)
and rfc3339_ref's sweep texts (by `_bhv_p4_rfc`: P4-06.23, .25, .27) are built twice; P4-03's and P4-05's number texts
are json_ref's on both sides, held by its self-test (Not pinned).

**What it pins** (each line the same on the three targets):
- **Numbers** (P4-01, 49 tokens parsed alone): `-0` is INT 0, so a reader takes +0 where the text is −0 (.01: `0 0`);
  `-0.0` is FLOAT −0. 2^63 − 1 and −2^63 read; one past either is refused ("integer is out of range for i64" at 0: .07,
  .09). `1e400` and `-1e400` read as ±∞ FLOAT, no error (.10–.11), `1e-400` as +0. `f64_parse_n` is the nearest binary64
  at both ends (.13–.19: `…158e308` f64::MAX, `…159e308` +∞, `…327e-324` +0, `…328e-324` 2^-1074). Where that binary64
  is a binary32 midpoint, narrowing once misses the nearest binary32: `1.0000000596046448` gives 0x3F800000 (nearest
  0x3F800001), `3.4028235677973366e38` +∞ (f32::MAX), serde_json's `±7.038531e-26` ±0x15AE43FE, not ±0x15AE43FD
  (.20–.21, .23–.24: `1 0`, the binary64 right). An INT must reach an f32 through `_bhv_of_int`: `1152921573326323713`
  gives the nearest, 0x5D800001, and `f64_from` then narrowing 0x5D800000 (.22). JavaScript's spellings read (`300`,
  `99999998430674940` as INT; `0.000004999999873689376` as FLOAT) except `100000002004087730000`, refused past i64
  (.29). `01`, `+1`, `.5`, `1.`, `-`, `1e`, `1e+`, `NaN`, `nan`, `Infinity` and `0x10` are refused with their messages
  and offsets (.37–.47). Two 1 MB tokens (I/2026-11-17): exactly 1e299 reads as +0, 1e-300 as +∞ (.48–.49).
- **Structure** (P4-02, 55 documents): a duplicate key refuses the document at the second key's offset, compared decoded
  (against a `\u` escape of it) and inside a member no type reads (.01–.04); sibling objects may share a key. A lone
  surrogate escape is refused with one of five messages (.06–.09, .46); a pair decodes to F0 9F 98 80; `\u0000` puts a
  NUL in a key or a value. Raw 0x01, TAB and LF (.13–.15) and DEL are accepted in a string, and invalid UTF-8 (FF FE,
  the overlong C0 AF, ED A0 80, F4 90 80 80, a truncated E2 82: .17–.21) is copied as it is. Whitespace is SP, TAB, LF
  and CR only: FF, VT, NBSP and a BOM are "unexpected character" at 0 (.28–.31). Trailing content, `[1,]`, `{"a":1,}`,
  `[1 2]`, `{"a" 1}`, `{1:2}`, `tru`, `nul`, `[fals]`, an empty or blank document and the six unterminated forms tried
  (.43–.45, .47–.49) are refused at their offsets. 128 nested arrays or objects read; 129 are refused ("nesting too
  deep" at 128 and 640: .52–.55).
- **Binary32 text** (P4-03, 185 values in 8 families: edges, bhava's constants, both layouts' switches, selah's 16 exact
  ties, integers −1e20 to 9e20 (2^24, 2^53, 2^63 among them), a value a decade from 10^-45 to 10^37, ±0x15AE43FD; a
  hashed line a family, one for each text not read back): serde_json's text reads back to every value but ±0x15AE43FD
  (.20–.21). JavaScript's (the binary32 widened, Number::toString) reads back but for −0, written `0` (.02), and the 10
  values of magnitude in [2^63, 10^21), written as integers past i64, refused (.06–.09, .12–.15, .17–.18).
- **`f64_parse_n` at large** (P4-04): 12,288 generated tokens (4,096 each of 1–19-digit integers × 10^−345…10^310,
  20–40-digit significands with a point, and values at the subnormal and overflow ends), each the nearest binary64 on
  the three targets, none refused. `mid` counts the binary64s that are binary32 midpoints: 3 in family A (`710391e2`,
  `951741e2`, `3584985e1`, exact decimals on a midpoint, where the tie to even is the nearest), 0 in B and C.
- **secureyeoman's documents** (P4-05, 45 lines): EmotionalState, StressState, EnergyState, FlowState and
  CircadianRhythm (fields hand-read from rust-old/src, cited by line: `p4_json.py`'s SCHEMA) in three forms
  (serde_json's; JavaScript's of the `Value`, members by name or in declaration order as `preserve_order` keeps them)
  and three value sets (Default with a 9-digit fraction in the time; seeded in each field's range; edges: −0, 2^-149,
  1e-7, 5e-6, 0.1, f32::MAX, u32::MAX, an id holding `"`, `\`, LF, NUL, 0x1F, DEL, é, U+2028 and U+1F600, an empty id, a
  time before 1970, a half-life of +∞). The probe's layout (`_bhv_p4_build`) and json_ref's hash alike on all 45, 97 to
  586 bytes. Every document reads; every leaf, found by name, reads back but +∞ (`null` in both forms) and, in
  JavaScript's form, −0: the edge documents read 18 of 19 leaves (serde) and 17 (JavaScript) for EmotionalState, and 4
  of 5, 7 of 9, 10 of 12 and 3 of 4 (JavaScript) for the other four.
- **chrono.cyr** (P4-06): `iso8601` is right at every instant measured from 1970 to 9999 (the canaries and 20,500 swept)
  and writes `1970-01-01T00:00:0/Z` for −1, `1970-01-00T00:00:00Z` for −86400, `1970-01-D/T00:00:00Z` for 0001-01-01 and
  `:000-01-01T00:00:00Z` for 10000-01-01. `iso8601_parse` reads `+01:00` as `Z` (1775046896, chrono 1775043296), drops a
  fraction, and accepts `2026-02-31`, `2026x04-…` and a missing `Z`, which chrono refuses; it takes lowercase `t`/`z`
  and a space separator, as chrono does (.16, .19). It refuses a leap second `:60` and `+10000-…`, which chrono reads,
  and reads `1969-12-31T23:59:59Z` as 31,535,999 and `0001-01-01T00:00:00Z` as 0. Sweeps of whole seconds: 20,000
  instants in 1970–2099 and 500 in 2100–9999 write rfc3339_ref's texts (differ 0) and parse back (wrong 0), checking
  rfc3339_ref's writer there; all 5,000 in 0001–1969 differ and parse wrong, 13 texts ending at a NUL (`store8` of 48
  plus a negative field). The probe's writer (`_bhv_p4_rfc`, Hinnant's civil dates) matches rfc3339_ref at all 25,500.
- **bayan's printer** (P4-07): 7 of 19 texts are not serde_json's: five by layout (`100000000000000000000.0` for 1e20,
  `18014398509481984.0` for 2^54, `0.000001` for 1e-6, …), one not shortest (`9.999999999999999e+22` for 1e23), one a
  tie taken down (`2251799813685247.7`, serde_json's even `…7.8`). ADR 011's choice of `fmtf.cyr` stands.

**`json_ref.py`** (1,073 lines, `scripts/oracle/README.md`'s new section) models serde_json 1.0.154's float text (zmij
1.0.23's shortest digits, exact on Python integers, ties to even; positional for k in −6..=12 (f32) or −5..=15 (f64)),
its escapes and member order, ECMA-262's Number::toString and JSON.stringify for the widened form, and serde_json's
number reader with serde's `as f32` (2.1.0's, transcribed). Its self-test (82,739 checks, 2.3 s) holds the digits to
text_ref's dragon on 26,092 values (differing only on 27 of the 48 exact ties, taken down), to zmij's, serde_json's and
ECMA-262's vectors, MPFR's read-back and `json.dumps`. `--xcheck` (2.6 s, the self-test first) reads selah 1.0.2's
`tests/golden/fmtf.tsv`: all 12,030 `to_json` rows agree (5,418 f32, 6,612 f64), never gating. Its gates.sh step fails
on a failed self-test, a selah row it cannot read and, outside `--ci`, an absent selah ("unverified").

**Measured, not pinned** (scratch). All 2,139,095,039 positive finite nonzero binary32 values' serde_json text (x86_64
ELF, 2026-12-09), printed by sharira 2.1.2's copy of selah's printer (8 processes, about 11 minutes): the nearest
binary64 narrowed once misreads exactly 0x15AE43FD (`7.038531e-26`) and, by symmetry, its negative (P4-01.24 and
P4-03.21 pin the negative's text); 2.1.0's reading (serde_json's parse, in Cyrius) misreads none. The printer agrees
with `json_ref.f32_text` on 521,864 of them (every 4,099th of each process's walk), each read back by json_ref's reader.
serde_json's test_roundtrip_f32 holds this text: 7038531 ÷ 1e32 is 0x3AB5C87FAFFFFFFF, narrowing to 0x15AE43FD, where
the text's nearest binary64 is the midpoint 0x3AB5C87FB0000000. So the port's midpoint step (ADR 011 Decision 5) keeps
its reading of serde_json's own f32 text equal to 2.1.0's; M1b re-runs the sweep through `fmtf.cyr` and json.cyr,
expecting 0. *Run at M1b part 3 (2026-12-10; by hand, measured, not pinned; x86_64 ELF): every positive finite nonzero
binary32, 2,139,095,039 of them, written by bhava's `_bhv_jw_num` and read back by `_bhv_num_from_json`, gives its
own bits: 0 misreads, 0x15AE43FD included.* The design's feasibility scratch (not re-run) read 179,925 texts through bayan, each the nearest binary64
on the three targets, and parsed P7-06.02's 355-byte document in about 22.5 µs (a loaded host).

**secureyeoman, read only.** No migration in its history creates `simulation.composite_states`:
`git log --all -S composite_states` finds only 54f235b9 (2026-04-01 14:23), which added the store code; the migrations
at 2529a258^ (001–003) create ten `simulation` tables, none `composite_states`; the native bridge was removed about five
hours later (2529a258, 19:11). Rows in either form probably never existed. The maintainer kept ADR 011's promise
(2026-12-09), so json.cyr reads form 2's integers past i64, which bayan at the pin refuses, as floats (Decision 5, M1b).
That build pinned bhava 2.0.0 and serde_json "1" with no Cargo.lock; P4 carries both member orders.

**Faults and cost.** Over four stages (built, independently verified, fixed, closed), 52 faults were injected: 16 in the
reference's models, 18 in a probe copy, 13 at verification and 5 at the close (three against gates.sh's
`json_ref.py --xcheck` step, which caught them). P4 caught the rest but six: two first-round gaps since closed (P4-01
reads an INT through `_bhv_p4_rd32`, so INT through `f64_from` fails .22; the edge id holds DEL, so a writer escaping it
fails P4-05.07), two json_ref text errors that still read back (its self-test fails both) and two equivalent mutants
(Not pinned). `run.sh p4_json` takes 5.2–5.6 s (three runs, load 0.1–1.1); the program 0.09 s on ELF, 0.77 s under
qemu-aarch64, 0.13 s under a running wineserver (0.87 s cold); the reference 1.3 s. The gate grows by about 9 s (with
the new file's lint, 0.4 s). Parse cost is P7's (P7-06.02, §14.14).

**Not pinned:**
- The exhaustive round trip above and plan §7's 9k+ floats' writer rows at each precision: M1b, through `fmtf.cyr`.
- json_ref's text where it still reads back: its f32 positional range made −6..=13, or its exact ties taken up, printed
  the same 220 lines in the reference and the rebuilt probe; its self-test fails both. One that does not read back fails
  the reference (binary32 digits cut to six: `edges: 1.17549e-38 reads as 0x7fffe1, written from 0x7fffff`).
- Equivalent: a string leaf's flag forced to 1 (every string reads back, and a misread one would still fail its hashed
  bytes); `f64_parse_n`'s W+1 check removed (6 texts at or just above binary64 midpoints read alike, each the nearest
  binary64: `_f64p_approx` sends them, as 677 of P4-04's tokens, to the exact tier).
- serde derive's verdicts on a whole document (missing, unknown and repeated fields): M3, M5 and M6, each type's codec.
- Which serde_json, zmij, Node and `preserve_order` secureyeoman used: P4's JavaScript is ECMA-262's, ties to even;
  `1e20`, `1E+20`, `1e-07` and `1E-7` read alike (P4-01.32–.35): the same value, not the same bytes.
- The other five `DateTime` fields (ADR 009 row 16), RFC 3339 with fractions and before 1970: M1b's `time.cyr`.
- bayan's streaming parser and flat `bayan_json_parse`, which json.cyr does not take.
- Real Windows, CI's wine 9.0 and real aarch64 (P4 ran under qemu-user). At the pin move bayan 1.11.2 changes P4-01's
  INT range, `-0` and `1e400`, P4-02's raw controls and UTF-8, and P4-07; the re-recorded lines are the move's evidence
  for retiring ADR 011's stand-ins and row L7, and P4-06's for row L2.

### 14.12 P5, the stdlib's Unicode at the pin: `p5_stdlib.cyr` and `p5_stdlib.py`

`scripts/probes/p5_stdlib.cyr` (541 lines, 23 fns), its reference `p5_stdlib.py` (265 lines) and `p5_stdlib.compile`
(6 lines, 1 fact: `clean P5_ALL`) are P5's M0 half. They measure cyrius 6.7.18's `lib/unicode` (Unicode 17.0.0:
`casefold.cyr`, `categories.cyr` and the decoder in `_decode.cyr`, byte-identical to the toolchain's own copy) through
its public names against `scripts/oracle/text_ref.py` (Rust 1.100, Unicode 18.0.0, §11). The stdlib's own generator
built it from its own UCD 17.0.0 files, so P5 checks text_ref against an independent implementation, as ADR 014 Text 5
asks ("P4 and P5 check them"): where the two agree, each confirms the other, and every departure is explained. The
reference imports text_ref, never `gen_ucd.py`. P5's Python half, `text_ref.py --agree`, holds `gen_ucd.py`'s tables to
text_ref (§11), and its M1b half sweeps `src/ucd.cyr` and `text.cyr` (plan §7). `lib/unicode` reaches `lib/` through
`lib/jantu.cyr` and `lib/bayan.cyr`, and `cyrius.lock` pins its files, but it stays outside `[deps] stdlib` until bayan
joins it at M1b, so the probe includes `casefold.cyr` and `categories.cyr` directly (a footprint note, no warning). The
builds are 190,256 bytes (ELF), 423,616 (aarch64) and 372,736 (PE), no static-data advisory.

**The default build** (the gate's) prints 50 lines, identical on the three targets (`run.sh p5_stdlib` in the real tree,
2026-12-09). It holds the stdlib to its recorded departures, to text_ref where the two agree (P5-01.03, .05 and
.07 to .12, P5-02.03, P5-03.08 and .09) and, beside each end of each N range, to `is_numeric` (P5-05); so it holds D10's
two records (U+0130 and ΑΣ) and ADR 014's Context rows for lowercase and the decoder.
- **P5-01** (12 lines): `str_lower_unicode` against `str::to_lowercase`. It departs at U+0130 (`69` against `69 CC 87`)
  and in three Final_Sigma contexts, "ΑΣ", "ΑΣ Α" and "ΑΣ." (σ against ς): P5-01.01, .02, .04 and .06. It agrees on Σ
  alone, a medial Σ ("ΑΣΑ"), "ʰΣ" (U+02B0 is Cased and Case_Ignorable, so Rust skips it: nothing cased precedes Σ),
  U+023A (2 bytes to 3), U+212A (3 bytes to 1), U+1E9E (to ß), ß and ASCII.
- **P5-02** (3): `unicode_fold`, ADR 014's rejected alternative: ß folds to `0073 0073` and ς to `03C3`, where Rust's
  lowercase keeps both; İ gives `0069 0307` in both.
- **P5-03** (11; .10 and .11: the buffer, below): the decoder, through `str_lower_unicode`, on ill-formed bytes, against
  `String::from_utf8_lossy` then `to_lowercase` (`rust lossy`: no `&str` holds such bytes, so Rust's side is the
  reading ADR 009 row 15 leaves open for M1b, not 2.1.0's). Overlong forms decode (.01, .02: `C0 80` and `E0 80 80`
  give `00`); a surrogate (.03, `ED A0 80`), a value past U+10FFFF (.04, `F4 90 80 80`) and lead bytes F5 to F7 (.05:
  0x140000, 0x180000, 0x1C0000) are decoded and written back; a truncated sequence gives one U+FFFD per byte (.06,
  `E2 82`: two; .07, `E2 82 41`: two and `a`), Rust one per maximal subpart. A lone `80` and `F8 80 80 80` agree (.08,
  .09): F8 is the first lead byte refused (`b0 < 248`, `_decode.cyr:121`).
- **P5-04** (21): every code point where `unicode_to_lower` departs: U+0130 (category Lu, the simple mapping), and 20
  code points the stdlib's own `unicode_category` calls Cn (29) and Rust maps: U+A7DD to U+0277, U+A7E2 to U+027C,
  U+AB6C to U+AB4B, U+AB6D to U+AB4C, and 16 in U+1DF40..U+1DF7E, each to the next code point.
- **P5-05** (3): every range where `unicode_category`'s Nd, Nl or No departs from `is_numeric`: U+1246F,
  U+12475..U+1247F and U+12550..U+12686, 323 code points, Cn at every one (`29 x 1`, `29 x 11`, `29 x 311`), all N in
  Rust. Each line also prints the stdlib's category beside each end, read in the same walk, and Rust's `is_numeric`
  there: U+1246E Nl (9), numeric; U+12470 and U+12474 Po (17), U+12480 Lo (4), U+1254F and U+12687 Cn, none numeric.
  A side departing too makes the reference exit 1, so each range is maximal in every gate; the sides of .01 and .02,
  not Cn, catch a walk that reads one category for all.

**The record.** `p5_stdlib.py` prints Rust's side from text_ref, and the stdlib's as text_ref's answer where no
departure is recorded (P5-02's folds and P5-03's decoder steps are recorded for every line). Each departure has the
stdlib's answer and a reason: the simple mapping (U+0130: UnicodeData's field 13, without SpecialCasing's
unconditional row), no Final_Sigma (each code point alone), folding is not lowercase (P5-02), the decoder's
acceptances and truncation, the buffer, or unassigned (Cn) in 17.0.0. The reference exits 1 when a recorded departure
is none, a reason and its evidence disagree, a P5-01 to P5-03 line's sides differ with no reason or agree with one, or
a code point beside an N range departs. The Rust values the probe prints are written into its calls, so the line
comparison holds each to text_ref. By hand (2026-12-09, not gated), DerivedAge-18.0.0.txt gives Age 18.0 for all 343
and 1.1 for U+0130 (unicode.org's file, sha256 `58b04334e3a31f9612694bbc3f6bff4a302b7d424565bca9c47e30aa74f8dbac`).

**`str_lower_unicode`'s buffer.** It allocates 2n + 8 bytes for n input bytes (`casefold.cyr:205`), rounded up to 8 by
`alloc`, then its decoder's 8-byte out-slot (`:209`), then, after its loop, the result's 16-byte `Str` header. The
decoder gives U+FFFD, 3 bytes, for each byte it cannot read, so ill-formed input writes up to 3n bytes. Each step
decodes into the out-slot before writing its own bytes, so once the bytes written before a step pass the buffer's end,
that decode and every later one write their word over them, and the last step's word stays where its own bytes do not
cover it: the output is damaged when the bytes before its last step pass the buffer's end (U+FFFD writes 3, an ASCII
byte 1), and the result's header lies inside it once it passes the out-slot. P5-03.10 is "Здравствуйте" in Windows-1251
(12 lead bytes from 0xC0 up, none continued): 33 bytes before its last step, in a 32-byte buffer, 36 in all, byte 32
`FD` (U+FFFD's low byte) where Rust's has `BD`. P5-03.11 is 23 bytes `80`: 2n + 8 = 54 rounds up to 56, so its 69 bytes
first depart from Rust's at byte 56, not 54, holding `alloc`'s rounding; the result's header lies inside them (1). The
reference replays the buffer (`through_buffer`); the three targets agree (`alloc.cyr` and `alloc_windows.cyr` both round
to 8). cyrius at 82e871d5f (2026-12-06, the local checkout) has the same `casefold.cyr` and `_decode.cyr`; no issue,
open or archived, nor its CHANGELOG reports it (searched 2026-12-09). bhava's lowercase is `text.cyr`'s own (ADR 014
Text 3), so the port never calls the function.

**`-D P5_ALL`** (by hand, as P3_LONG; the `clean` fact builds it for ELF in every gate, never running it) sweeps every
code point, 0 to U+10FFFF (1,114,112, the 2,048 surrogates included): `unicode_to_lower` as 186 runs of one delta
stepping by 1 or 2 (P5-06), Nd, Nl or No as 146 ranges (P5-07), and 8 counts (P5-08): 1,112,064 scalar values; 1,488
code points mapped elsewhere (Rust 1,508, §10, less the 20); 1,924 N code points (Rust 2,247, less the 323); no
surrogate mapped, all 2,048 Cs. `p5_stdlib.py --all` (1.7 s) predicts every line from text_ref and the record, so a
match shows P5-04 and P5-05 list every departure: `unicode_to_lower` and N depart from Rust's only at U+0130 and at code
points the stdlib calls Cn, all new in 18.0 by DerivedAge. Each target printed `--all`'s 390 lines (the real tree,
2026-12-09, from warning-free builds of 194,352, 423,616 and 372,736 bytes): ELF in 1.46 s, aarch64 under qemu 11.4 s,
PE under wine 2.4 s at load 0.4 to 0.7; up to 1.48, 11.5 and 2.5 s at load 1.3 to 1.8, and 3.2, 21.6 and 5.0 s at load 8
to 9, in other rounds. It runs at each milestone's end and every pin move (commands in the probe's header).

**Faults.** Four rounds (built, independently verified, fixed, closed) planted 65 faults one at a time in a scratch
tree, each run with `run.sh p5_stdlib`. The fix round ran 60 (the earlier 42 against the revised files, and 18 new) on
ELF (three on the three targets), and 52 fail the gate: 19 of 19 in the reference, 3 of 4 in `text_ref.py`, 15 of 18
in the probe, 5 of 7 in both files, 9 of 11 in a scratch `lib/unicode`, and 1 of 1, a stale `p5_stdlib.expected`
(run.sh refuses it). Among the `lib/unicode` faults, the buffer made 3n + 8 is one fix upstream could make: .10 then
equals Rust's lossy text and .11 prints `-1` and `0`, on the three targets. Of the 8 that pass, one is equivalent
(.11's scan stopping at byte 1), one is text_ref's (Final_Sigma's following check skipping no Case_Ignorable:
`text_ref.py --self-test`, in `gates.sh`, fails on `AΣʰ`), and six fail only the by-hand run. Of the closing check's
5, three are caught (at P5-05.01, P5-03.11 and P5-05.02); `_bhv_p5_unhex`'s lone-digit guard removed passes (a
lone-digit row still fails on its hex or `bytes.fromhex`), and its bound raised to 128 passes (Not pinned).

**Cost.** `run.sh p5_stdlib` takes 1.6 s in the real tree when no PE run has just ended (1.55 to 1.63 s at load 0.1 to
1.7; 2.8 s at load 8.2): five builds (the plain one, the `P5_ALL` fact's and three targets'), the runs (ELF 1 ms,
aarch64 15 ms, PE 0.78 s, mostly wine's start) and the reference (0.09 s). Right after another `run.sh` it takes 0.87 s
(PE 0.03 s); after `p4_json`, its place in a full run, it adds 0.80 to 0.85 s (scratch, load 1.4 to 1.6). Alone it
reports `probes: all ok (1 probes on 3 targets, 4 checks)`. Lookup costs are P7's (§14.14).

**Not pinned.**
- What `lib/unicode` lacks (by `grep`): no function for Alphabetic, White_Space, Cased or Case_Ignorable, so no
  `is_alphabetic`, `is_whitespace` or Final_Sigma context; bhava's tables will answer them (M1b).
- The sweep, and completeness beyond the printed lines: stopping at U+10FFFE, the last run unflushed, U+1DF7E or U+1246F
  dropped in both files, the stdlib losing U+1E921's mapping or U+0030's N: each fails only `P5_ALL` (scratch, ELF).
- The Age 18.0 check (DerivedAge is not committed); real Windows, CI's wine 9.0 and aarch64's kernel (every PE value is
  wine 11.23's; qemu-user runs on the x86_64 kernel).
- Which ill-formed texts come back whole: in scratch, four Windows-1251 texts of 10 to 13 bytes whose bytes before the
  last step stay inside the buffer did ("Здравствуйте" and a 13th letter: 36 in 40).
- Where the overrun goes past the header (not run); `str_upper_unicode`'s, whose buffer is the same (`:224`, read, not
  run); `unicode_to_upper`, `unicode_to_title` and `normalize.cyr`, unused by bhava; `unicode_fold` past ß, ς and İ.
- `_bhv_p5_unhex`'s bound and `BHV_P5_BYTES`'s size, 64 each, tied by a comment: the bound 128 and a 70-byte row pass
  both runs, 6 bytes past the buffer unseen; only lint's warning on the 321-character line fails `gates.sh`.
- `BHV_P5_BYTES` shrunk to 32 alone, a 40-byte row given through two locals, passes `run.sh`, fmt, lint and doc; the
  by-hand run fails at P5-06.001 (the 8 bytes land in `BHV_P5_RLO`).
- The decoder alone (`_uc_decode_utf8` is private): `_bhv_utf8_next` against `text_ref.utf8_next` over every 1- to
  3-byte sequence and the 4-byte ones is a `text.cyr` suite at M1b.

**What waits.** M1b: P5's M1b half (the sweep of `src/ucd.cyr` and `text.cyr`), the decoder's suite, and `lib/unicode`
in `[deps] stdlib` with bayan. Part 3c: L3's draft (plan §10) takes the overrun with its condition, the decoder's
acceptances and the 21 lowercase and 323 N departures.

**At the pin move.** A `lib/unicode` that changes P5's lines (a newer Unicode, full lowercase, a stricter decoder, the
buffer fixed) fails P5 by design, as the 3n + 8 fault does. Review the diff, record it in L3, then re-record
`p5_stdlib.py`'s departures and run `P5_ALL` on the three targets; never edit the departures only to make P5 pass.

### 14.13 P6, the f32 drift: `scripts/p6_drift.py` and `scripts/probes/p6_drift.cyr`

`scripts/p6_drift.py` (2,669 lines; `python3 -I -B`, the standard library and MPFR through ctypes) is P6's model,
written at M0, before any module of either tier existed: it measures bhava 2.1.0's formulas in Python. Like P9 and
P12's name check it is a script gates.sh runs. Its library half, `scripts/probes/p6_drift.cyr` (a `run.sh` probe from
3.1.1; below), holds both tiers of the library to it bit for bit. Its
record, `scripts/p6_drift.expected` (163 cases in 493 lines, under a header holding their sha256), is written only by
`--record`. gates.sh runs `--self-test` and `--check`, which recomputes the 93 quick cases' 210 lines and holds every
line to the digest; `--check --all` recomputes all 163, by hand at milestone ends and pin moves. ADR 012's "What f32
costs" holds the tables (from `--report`). Four rounds (built, independently verified, fixed, closed) planted 71 faults;
each that passed a round's gate now fails it, is equivalent or is named under Not pinned.

**The model.** Each statement is transcribed once, in 2.1.0's operation order, with its `file:line`: mood/types.rs's
`set`, `nudge`, `blend`, `magnitude`, `dominant_emotion`, `apply_decay` (the factor at :338), `stimulate_at` and
`classify`; damping.rs's `new`, `impulse`, `step` (its plan at :53–67) and `is_settled`; energy.rs's `tick`, `level` and
`exertion_from_mood`; stress.rs's `tick` and `level`; flow.rs's `tick`, `effective_thresholds` and `check_conditions`;
circadian.rs's `local_hour`, `alertness` and modifiers; rhythm.rs's `modulate`s and `apply_rhythms`; the decay,
pressure, learning and conviction statements of relationship.rs, growth.rs, preference.rs and belief.rs; and
secureyeoman's `signal_tick` (`crates/sy-core/src/ecosystem/personality.rs:160–201` at 34af1d83). Four contexts run it:
**B32**, the f32 tier (binary32 operations, binary64 islands, `as f32` a round-to-nearest narrow, transcendentals
correctly rounded); **B64**, binary64; **X32** and **X64**, exact (MPFR at 256 bits over its widest exponent range,
casts the identity) on each tier's own inputs (an f32 literal or input is its text's nearest binary32 in X32, binary64
in X64; island inputs and TAU binary64 in both; times integer µs). P6-05 and P6-10.01 run Fraction for X (Q32, Q64; Q0
on the decimal texts). Every Track case reports B32 − X32 and B64 − X64 (each tier's arithmetic), X32 − X64 (the inputs'
rounding) and B32 − B64 (plan §3's metric); P6-02 reports each tier against exact and B32 − B64, preference learning
each tier against its outcomes' exact mean. A label differing between two contexts is a flip, attributed by its pair; at
a decimal tie a tier can agree with the decimals while its exact run does not (P6-03.01, P6-04.30 and .36, P6-08.02).

**The spec, through its facts.** Nothing reads rust-old/ (D17). The transcriptions' 206 literals (module, line, text,
width, unary minus), 7 constants and 12 method sites are tables, held by the self-test to rustsrc's recorded facts (text
access made to fail): `float_literal_sites` for the 154 cited lines, `const_items`, `clamp_call_sites` and
`clamp_or_calls` for the 26 clamp calls' signed literal bounds and defaults, `float_method_sites`, and
`core_const_sites` for TAU's four sites. The facts record no width, and no unary minus outside a clamp. Each method site
of a modelled module is modelled or listed as not. Without rust-old/, a copy of `scripts/` runs both steps unchanged,
asking 31 recorded facts (12 `float_literal_sites`, 12 `clamp_call_sites`, 4 `const_items`, one each of the others);
under `BHAVA_SPEC=check` the self-test passes. The cases hold the rest (planted singly): each of the 14 minuses dropped
changes a quick line; of 206 widths flipped, 153 are exact in binary32, 42 change a quick line, classify's 0.15 fails
the self-test and 10 change nothing (Not pinned).

**The cases** (`P6-nn.mm`; the quick count first):
- P6-01 (66 of 66): `apply_decay`'s factor at half-lives of 1 s, 60 s, 300 s, 1 h, 1 day and 1 week by Δt of 1 µs to 1 h
  (ten values; from 100 µs, 65 steps of Δt ± ⌊Δt/64⌋ µs), and per half-life the largest Δt whose narrowed factor is 0.
- P6-02 (4 of 18): one component decayed at a constant Δt until the f32 state stops (at most 10⁷ ticks), X in closed
  form (m − b = (m0 − b)·2^(−k·Δt/h)), the f64 tier run to the same tick.
- P6-03 (1 of 4): six-component moods, a seeded ±0.5 stimulus every 120 frames, `classify` and `dominant_emotion` each
  frame; half-lives 300 s at 60 Hz (20 s quick; 1 h), 1 h at 60 Hz for 1 h from joy 0.15 alone, 1 day at 1 Hz for a day.
- P6-04 (2 of 38): (ζ, ω) in {(0.3, 1), (1, 1), (2, 1), (0.01, 1), (0.3, 30), (0.3, 1,000)} by dt in {1/240, 1/60, 1/30,
  0.1, 1, 10} s, a seeded impulse every 10 s (F the largest), for at most 10 min and 40,000 sub-steps; errors over
  F/ω and F.
- P6-05 (2 of 4): the sub-step plan for dt = k/240 s, k = 1 … 2,400, over a decimal (ζ, ω) grid of 6 by 10 and a seeded
  one of 60 pairs (quick: ζ 0.3 with ω 1, 3 and 6 to k = 240; 6 seeded pairs at every tenth k).
- P6-06 (4 of 10): ultradian (by the minute: 6 h; 48 h in 2026 and in 2100), seasonal (2028) and default biorhythm
  (hourly, 10 days or a year; each second for an hour, 10 years on); `apply_rhythms` fresh and fed back (June and
  December: rhythm.rs:296–303's misuse).
- P6-07 (1 of 2): `alertness` and modifiers for five chronotypes: quick, at offsets −20, −14, −5.5, 0, 5.75, 14 and 20
  (±20 past circadian.rs:140's clamp to ±14) over 48 steps of 3,661 s; all, the five within it by the minute for 48 h.
- P6-08 to P6-12 (13 of 21): energy (a 0.02 drain from full, exertion 0.8 then rest, 10⁵ seeded ticks), stress (10⁵
  ticks), flow's entry at build rates 0.020 … 0.100, relationship decay, growth pressure against 3.0, preference decay,
  its 0.01 cut and learning (to 10⁶ outcomes), belief conviction, `signal_tick` over a week (2,493 bursts). P6-10.02
  puts each modelled level, condition and branch test but preference's gain test at its threshold (damping's plan test:
  P6-05's ties); P6-10.03 drives past both bounds each clamp, floor or guard of an argument or public field no session
  reaches.

**Measured over the quick cases** (in scratch): all 61 transcription functions and 20 case functions run. Of a battery's
80 faults (each bound of the 40 calls of `clamp`, `clamp_or`, `norm01`, `bal11`, `min` and `max` dropped), 71 change
a line, 8 are never reached (Not pinned) and relationship.rs:92's floor is equivalent (:93 returns at any rate ≤ 0).
Four bounds that a later clamp hid (stress.rs:56's ceiling, energy.rs:77's floor, damping.rs:32–33) now change
P6-10.03's line. **What it pins.** Per case: parameters; per pair, the largest |error| over all values and frames, its
frame and the last frame's largest (binary64 bits); per label, each pair's flip count and first frame; per context,
a P2-style hash of every frame's values and labels; and its figures (stall, threshold and entry ticks, distances,
threshold and bound results; the f64 stall '-' in P6-02, whose runs end at the f32 tier's tick or the 10⁷ cap; a known
value holds its detection). The lines depend only on values, the same on any host with a correct MPFR 4.x and IEEE
binary64 Python (argued, as for gen.py's digests; measured on one host: MPFR 4.2.2, Python 3.14.10).

**Figures** (the model's, and since 3.1.1 the library's: the library half below; ADR 012's Tables 1 and 2 hold the
rest):
- **Lost decay** (P6-01). The f32 factor is 0, and the call's decay lost (`last_updated` moves on), at every Δt up to
  2 µs at a 60 s half-life, 12 µs at the default 300 s, 154 µs at 1 h, 3,714 µs at 1 day and 26,003 µs at 1 week, where
  60 Hz decays nothing. The f64 tier loses none from 1 µs.
- **Stalls** (P6-02). Toward a baseline the f32 state stops ulp/(2·factor) short: at the default half-life and 60 Hz
  after 183,041 ticks, 3.9e-4 short (exact: 4.3e-4); at 1 day and 60 Hz after 4,194,306 ticks (19.4 h), frozen 0.25
  short at 0.55, halving 19 % fast; from −0.9 toward −0.2 there, no stop in 10⁷ ticks, 13 % slow. Toward 0, a subnormal
  stop (1.8e-41 against 2.0e-41). The f64 tier stalls in none of the 18 runs within the f32 tier's ticks (run on alone
  at the default half-life and 60 Hz, it stops after 705,016 ticks, 7.2e-13 short: scratch, not pinned).
- **Flips in the f32 tier.** From a baseline of joy 0.15 (a 1 h half-life, 60 Hz), `classify` and `dominant_emotion`
  differ from exact on 500 frames (8.3 s) from 15.2 min, the factor 0.3 % large (P6-03.03). At damping's plan ties
  (ζ 0.3, ω 30, dt 1/60 s and 1/30 s) X32 takes the other plan at every call, both tiers the decimals' (P6-04.28–.29).
- **Flips in the f64 tier,** at decimal ties where the f32 tier and the decimals agree, among them: flow at build rate
  0.100 enters at tick 11, not 10 (P6-10.01); the damping plan departs from the decimals' in 1,361 of 144,000 tie-grid
  cases, the f32 tier's in none (P6-05.02); the first halving at 1 h and 1 s takes 3,601 ticks where exact takes 3,600
  (P6-02.10; at 300 s and 1 ms, 300,001 and 300,000, the f32 tier 298,450: P6-02.04). Energy's 0.02 drain is High at
  tick 5 in B64 and X64 alike, from the inputs (binary64's 0.02 and 0.9: P6-08.01).
- **Rhythms** (P6-06). The f32 tier is within 7.9e-9 of exact (ultradian; 2,048 of its 5,760 outputs are not the exact
  value correctly rounded), 5.6e-9 (seasonal; the biorhythm hourly for a year), 6.1e-9 (each second, 10 years on) and
  2.2e-8 (`apply_rhythms`). The f64 tier is phase-limited by binary64's TAU · t: 4.3e-11 in 2026, 1.2e-10 in 2100. Fed
  back, `apply_rhythms` saturates each moving component at ±1 in 20 to 152 one-minute ticks (P6-06.03, .09).

**Self-test** (2.6–2.9 s; 31,080 checks): 17,658 B-context operations against `mpfr_ref._round_exact` on seeded pairs;
12,003 exact operations against Fraction and, rounded, `mpfr_ref.py`'s exp, pow, sin and cos, with the exponent range
after a binary64 call (it computes 2^-1100); the closed form against 1,000 exact steps at two settings, to 2^-240; 900
checks of 300 integer-µs differences against `rfc3339_ref.py`; 277 citation checks; 226 source checks (each literal and
constant used, each method's call count, no host transcendental or `**`); 7 known values, recomputed in review with
Decimal at 80 digits, sums of 0.1 and a plain binary64 loop (among them flow at 0.100 entering at tick 10, 11, 10, 10
and 10 in B32, B64, Q32, Q64 and Q0, and the f64 stall at tick 54 of 200); and 7 record scenarios. Each of 37 MUTANTS
(one planted fault) must change its session's lines: 15 in the contexts and the model, 10 strictness flips, 4 clamps
dropped, 2 guards made strict, flow's floor and ceiling unordered, EarlyBird's minus dropped, the seeded grid a pair
short, and the record's digest, tags and case list unchecked: 37 of 37, none by raising. gates.sh's floors: at least
31,080 checks and 37 mutants, all caught.

**Faults.** Each of the 71 ran in a scratch copy of `scripts/` through `--self-test` and `--check`, the fixing round's
59 and the closing check's 3 escapes through the `all` cases they reach too: 64 fail the gate (of the fixing round's 53,
21 by `--check` alone, 27 by both, 5 by the self-test alone), and 7 pass: 4 equivalent (365.25 marked f32; IEEE
additions commuted; `elapsed <= 0` made `<`; relationship.rs:92's floor dropped), 2 that no case shows (Not pinned) and
an `all` case's parameter edited (P6-11.04), which `--check --all` finds. **Cost** (this host, 16 threads, load
1.0–1.8): `--self-test` 2.6–2.9 s and `--check` 3.4–3.7 s, about 6 s on the gate; `--record` 407.9 s and `--check --all`
406.4 s, single-threaded (P6-03's two hour-long 60 Hz sessions about 50 s each).

**The library half** (3.1.1, 2026-12-13, in three bites; planned for M3 to M7, it came after both tiers had shipped).
`scripts/probes/p6_drift.cyr` (1,125 lines) includes `[lib.dual]`'s 111 files, then the sessions,
`scripts/probes/p6_drift_mod.cyr` (1,319 lines, written as an f32-tier file), and their twin, which `run.sh` writes with
`gen_f64.py . --file` (`p6_drift.twin`): one program runs every case on the f32 tier's `bhv_*` functions and the f64
tier's `bhv64_*`. For each case it prints the tokens of its record line that depend only on the binary contexts and the
case's parameters: each tier's hash of every frame's values and labels (`B32=h:`, `B64=h:`, folded as the model's
Track folds them), values' bits and the counts a tier reaches. `scripts/probes/p6_drift.py` (112 lines), the reference,
prints those tokens from the record, whose digest `p6_drift.py --check` holds; `run.sh` requires the two outputs equal.
Where a case had no such token, the record gained one first (`--record`, 145 of 493 lines; none changed): P6-01's f64
factor and each tier's window hash, P6-02's f64 state, P6-05's per-tier plan hash, the learning valences. The driver
carries the model's seeded generator and maps the model's mood-state numbers to the library's (Euphoric and Content
swap). **Measured:** all 163 cases match on both tiers on the three targets: the 93 quick cases' 170 lines in every
gate, and under `-D P6_ALL` (its `.compile` fact builds it warning-free) all 305 lines by hand, 47 s on x86_64 ELF,
2 min 46 s under wine and 30 min under qemu on a loaded host. The record's error and flip figures are therefore the
library's. **Two copies.** The library computes damping's sub-step plan and flow's effective thresholds inline, with no
function the probe can call; the probe carries copies (`_bhv_p6_plan`, `_bhv_p6_flow_thresholds`), written from the
library's code with its primitives. P6-04's and P6-10.02's sessions hold them to `step` and `tick`; P6-05's plans and
P6-10.03's thresholds read the copies alone. A plan helper inside `step` was measured and dropped: `damped_step` 45–50
ns became 51–56 ns (five interleaved rounds). The library is unchanged. 3.0 keeps the lost and stalled decay,
documented; "decay at sub-ulp factors" is a 3.2.x backlog item with its own ADR then (maintainer, 2026-12-09).

**Not pinned.**
- The operation order: an error shared by the model's transcription, the library and gen.py's models (which the golden
  corpus holds to the library row by row) passes every check.
- A change to `all` lines alone, even by hand with the digest recomputed, passes both steps; `--check --all` finds it.
- A literal's width at 10 thresholds (energy.rs:134–135, stress.rs:34 and :89, flow.rs:89 and :91–95 but frustration's),
  each compared with an f32 where no binary32 lies between its two roundings (only exact values between them show it).
- Operands 0 or 1 in every case: the ultradian phase offset (0: added before the division, it passes) and preference's
  two bias gains (1: its gain test, preference.rs:49, is never seen at an outcome of 0).
- The bounds of five calls no input in range reaches (8 bounds, held by the citation and literal-use checks alone:
  energy.rs:224, preference.rs:56 and :225, stress.rs:56's floor, damping.rs:66's floor of 1).
- The dt, half-life, τ and elapsed-time guards (some held by mutants) and NaN fallbacks (unreached): not in the battery.
- 2.1.0's glibc bits (class F (1), measured at M11 in ADR 012); the library's own damping plan in P6-05 and flow
  thresholds in P6-10.03 (the probe's copies); the `-D P6_ALL` lines outside the gate (by hand).
- Settings, seeds and grids beyond the cases; the monitor's token streams and aggregates, belief's world model,
  contagion, `compose_mood_prompt`'s text, active causes, `record_outcome`'s clamp and eviction, `apply_decay`'s
  millisecond fallback (mood/types.rs:330), and the NaN and infinity paths (transcribed, never reached).
- X's own error (about n·2^-256 after n operations: argued, not bounded per case); another host or MPFR release.
- `performance`'s exp (energy.rs:124) and `deviation`'s sqrt (mood/types.rs:376), not modelled; damping at ζ 1 or 2 with
  ω 1 and dt 1 s or 10 s (every context stays at rest).

### 14.14 P7, cost: `p7_cost.cyr` and `scripts/p7_cost.py`

P7 (plan §5 step 9; ADR 010 Decision 5) has two halves. The gated half is `scripts/probes/p7_cost.cyr` (1,924 lines, 81
fns), its reference `p7_cost.py` (619 lines, MPFR) and `p7_cost.compile` (6 lines, 1 fact: `clean P7_TIME`, the timing
build), which hold 45 of its 52 timed rows' results to their references on x86_64 ELF, aarch64 and PE. The recorded
half, `scripts/p7_cost.py` (1,285 lines), times the rows by hand on this host's x86_64 ELF and a Raspberry Pi 4's
aarch64. Speed is never gated (plan §9); the hashes are no second correctness gate beside `cr_verify.py` (§5) and P2
(§14.2). Built, verified, fixed and closed on 2026-12-09: of the final files' 32 mutants 25 were caught.

**The rows** (52) each loop over 1,024 arguments built first (the clock none, the JSON row one text), folding each
result into P2's hash. P7-01: 4 floors, no call, never subtracted. P7-02: the eight on set S, sharira P9's arguments.
P7-03: 9 comparators: `f64_exp`, `f64_ln` and `f64_exp2`, fdlibm's `f64_sin` and `f64_cos`, ganita 1.2.15's
`ganita_f64_pow`, and kimiya's exp, ln and pow narrowed by `f32_from` (crf32's three, no midpoint test). P7-04: 8
accurate paths, forced. P7-05: 16 call sites over ADR 010's table on seeded arguments in each site's range (the
ultradian sin at Unix seconds 1.7e9 to 1.834e9; the decay at pow(2, −el/h) and pow(2, −1)). P7-06: 7 substrates of the
library paths: `clock_epoch_ns()`, bayan 1.11.1's `bayan_json_v_parse_ctx` on a 355-byte form-1 EmotionalState text, the
stdlib's `unicode_category` and `unicode_to_lower` on 16 Unicode ranges, `str_builder_add_a` of 64 and 256 bytes and
`strlen` of 64 bytes at 8 offsets.

**What the gate pins.** The plain build prints 54 lines, identical on the three targets (`run.sh p7_cost`:
`ok, 54 lines` on each): a line a row, P7-00.01 (the JSON tree) and P7-00.02 (52 rows). The reference rebuilds every
argument by the probe's recipe; the math rows' results (the eight, the accurate paths, the narrowings, the sites) are
MPFR 4.2.2's on every target. The floors are held to the words they load, the categories to Python 3.14's `unicodedata`
(Unicode 16.0.0), `unicode_to_lower` to `text_ref`'s simple lowercase (UCD 18.0.0; U+0130 fails a full-lowercase
reference), the builders and `strlen` to their bytes, and the JSON row and P7-00.01's walk of the parsed tree (23
values, every byte and bit) to Python's `json`; every argument is hashed too (a `strlen` string's address mod 8
included). The first six comparators and the clock print `-` for the hash (ADR 008). Each of the six carries
`ulp1 1024`: on all three targets its loop body is within one ulp of the correctly rounded value of the function its id
names at all 1,024 arguments (a row calling another builtin fails it). The `f64_sin`, `f64_cos` and `ganita_f64_pow`
lines end `ne 40`, `ne 26` and `ne 97`, the arguments where the result is not that value, on all three (a row calling
kimiya's function fails it); `f64_exp`, `f64_ln` and `f64_exp2` differ by target (in scratch at 0, 1 and 1 arguments on
x86_64 and PE, 110, 92 and 87 on aarch64) and print none. Each sin and cos line carries `ph <count>`, its arguments at
or past 2^20, where kimiya reduces by Payne–Hanek: 1,024 on the ultradian row (P7-05.03), 0 on every other.

**The timing build** (`-D P7_TIME`) runs each row's plain pass (its hash, H1), then R rounds (11 by default), round r
starting at row 52·r/R rounded down, each (row, round) one `bench.cyr` window of 2 ms or more, past its resolution bar
(0.22–0.28 ms here). Each row prints its booked calls, minimum, median and maximum ps a call, unresolved windows, H1 and
first-window hash W. **The driver**, `python3 -I -B scripts/p7_cost.py --record`, builds it warning-free for ELF and
aarch64, copies the aarch64 binary to the pi over one ssh connection held for the record, runs a warm-up on each target,
then 3 processes on each, alternating, each pinned with `taskset` after a 10-s cool-down and the quiet check, and holds
each held row's H1 and W to the reference's words in every process. A row's figure is the minimum over processes of its
median over rounds; a spread ((max − min)/min) over 5% or an unresolved window exits 1: re-run. The quiet check (exit 3
on a failure): the 1-minute load below 1.0, on the pi waited for up to 120 s; no Runner.Worker (an Actions job), cyrius,
cycc*, cc5*, qemu-* or wine* process; the pinned CPU and its SMT siblings at least 95% idle over 2 s; this host's Tctl
at most 55 °C, waited for up to 120 s. Ten dry runs and a pi process timed alone showed why: a process at 75.9 °C ran
about 5% slower than two at 42 and 40 °C; an ssh login left the pi's cpu3 36–41% idle; the 75-s pi process lifted the
pi's load from 0.09 to 0.74, still 0.45 when a record's next pi check comes. The pi is cleaned up after any failure,
Ctrl-C, SIGTERM or SIGHUP. `--check` runs both timing builds small (aarch64 under qemu), holding H1 and W (1.9–2.0 s);
`--dry-run` is the record's procedure at 3 rounds, its quiet checks only reported; `--self-test` builds nothing: 56
cases (17 whole records through a fake World) and 40 mutants, every one caught (2.3–2.5 s; gates.sh holds both counts as
floors). Only this host (AMD Ryzen 7 5800H, amd-pstate-epp powersave, hpet) and the pi (Raspberry Pi 4 Model B,
cpufreq-dt ondemand, 1.5 GHz) give costs; PE and qemu carry bits only.

**The record** (2026-12-09, default `--record`, through a wrapper keeping each process's output, the driver's `main`
unchanged) ran twice, 7 min 20 s each, before the driver gained the pi's load wait and its SIGTERM and SIGHUP handlers;
neither changes a timed process, and the pi's load read 0.20–0.69 at its checks, so the wait would not have engaged. All
16 quiet checks passed (here load 0.00–0.04 and Tctl 35.9–37.4 °C), and no Actions job ran. Both verdicts are `re-run`,
on the builder rows alone (†: over 5% in a record): record 1 refused P7-06.06 on the pi (6.4%, bold), record 2 P7-06.05
here (5.7%) and P7-06.06 on the pi (5.8%). Every other row's spread was at most 4.4% here and 2.7% on the pi, and no row
moved more than 1.0% between the records. The table is record 1's. A figure is ns a call, the minimum over three
processes of each one's median over 11 rounds; "sharira P9" is ADR 010's table (sharira's host and day); "against" is
the ratio to the named row on x86_64 ELF; the Rust column is 2.1.0's recorded bench of the whole function a row sits in
(13 benches for 14 rows: 12 of the 16 sites, the clock, the parse; indicative: plan §11), named in the benchmark record.

| id | row | x86_64 ELF ns | spread | aarch64 (pi) ns | spread | sharira P9 | against | Rust 2.1.0 |
|---|---|---|---|---|---|---|---|---|
| P7-01.01 | floor, a binary32 | 2.1 | 0.9% | 45.3 | 0.4% |  |  |  |
| P7-01.02 | floor, a binary32 pair | 3.3 | 2.9% | 57.4 | 1.0% |  |  |  |
| P7-01.03 | floor, a binary64 | 2.2 | 2.7% | 45.1 | 0.3% |  |  |  |
| P7-01.04 | floor, a binary64 pair | 3.1 | 0.9% | 53.8 | 0.2% |  |  |  |
| P7-02.01 | `_bhv_cr_expf` | 54.9 | 0.0% | 599.6 | 0.1% | 72 | 1.35× P7-02.04 |  |
| P7-02.02 | `_bhv_cr_logf` | 62.4 | 0.2% | 728.3 | 1.2% | 88 | 1.27× P7-02.05 |  |
| P7-02.03 | `_bhv_cr_powf` | 137.1 | 0.2% | 1,440 | 0.2% | 154 | 1.05× P7-02.06 |  |
| P7-02.04 | `_bhv64_cr_exp` | 40.7 | 0.4% | 486.8 | 0.3% | 45 | 2.77× P7-03.01 |  |
| P7-02.05 | `_bhv64_cr_log` | 49.3 | 0.2% | 624.1 | 1.2% | 53 | 1.55× P7-03.02 |  |
| P7-02.06 | `_bhv64_cr_pow` | 130.6 | 0.0% | 1,311 | 0.1% | 133 | 0.71× P7-03.06 |  |
| P7-02.07 | `_bhv64_cr_sin` | 75.4 | 0.4% | 822.1 | 0.3% | 83 | 2.29× P7-03.04 |  |
| P7-02.08 | `_bhv64_cr_cos` | 78.1 | 0.1% | 814.4 | 1.1% | 87 | 2.24× P7-03.05 |  |
| P7-03.01 | `f64_exp` (builtin) | 14.7 | 0.2% | 410.8 | 0.1% | 20 |  |  |
| P7-03.02 | `f64_ln` (builtin) | 31.9 | 0.7% | 502.5 | 0.2% | 22 |  |  |
| P7-03.03 | `f64_exp2` (builtin) | 13.9 | 0.1% | 556.3 | 0.1% |  |  |  |
| P7-03.04 | `f64_sin` (stdlib) | 32.9 | 0.3% | 394.7 | 0.1% | 35 |  |  |
| P7-03.05 | `f64_cos` (stdlib) | 34.8 | 0.0% | 400.4 | 0.6% | 37 |  |  |
| P7-03.06 | `ganita_f64_pow` | 183.3 | 0.1% | 1,471 | 0.1% |  |  |  |
| P7-03.07 | exp narrowed, no midpoint test | 42.8 | 0.2% | 518.9 | 0.0% |  | 0.78× P7-02.01 |  |
| P7-03.08 | ln narrowed, no midpoint test | 50.7 | 0.1% | 658.7 | 1.3% |  | 0.81× P7-02.02 |  |
| P7-03.09 | pow narrowed, no midpoint test | 133.0 | 0.1% | 1,349 | 1.5% |  | 0.97× P7-02.03 |  |
| P7-04.01 | kimiya's exp accurate path | 1,643 | 0.2% | 22,074 | 0.1% |  | 40.33× P7-02.04 |  |
| P7-04.02 | kimiya's ln accurate path | 1,573 | 0.0% | 21,164 | 2.5% |  | 31.89× P7-02.05 |  |
| P7-04.03 | kimiya's pow accurate path | 3,285 | 0.4% | 43,794 | 1.3% |  | 25.14× P7-02.06 |  |
| P7-04.04 | kimiya's sin accurate path | 2,151 | 0.3% | 28,600 | 0.0% |  | 28.54× P7-02.07 |  |
| P7-04.05 | kimiya's cos accurate path | 2,148 | 0.4% | 28,604 | 0.1% |  | 27.51× P7-02.08 |  |
| P7-04.06 | `_bhv_exp_side` (expf's tie-break) | 1,621 | 0.3% | 21,764 | 0.3% |  | 29.53× P7-02.01 |  |
| P7-04.07 | logf at P2's 8 midpoints | 1,621 | 0.2% | 21,458 | 1.1% |  | 25.98× P7-02.02 |  |
| P7-04.08 | powf at P2's 10 midpoints | 3,437 | 0.2% | 45,787 | 0.0% |  | 25.08× P7-02.03 |  |
| P7-05.01 | decay pow(2, −el/h) | 130.7 | 0.1% | 1,311 | 0.1% |  | 1.00× P7-02.06 | 50.8 |
| P7-05.02 | decay pow(2, −1) | 130.5 | 0.0% | 1,311 | 0.1% |  | 1.00× P7-02.06 | 50.8 |
| P7-05.03 | ultradian sin | 656.2 | 0.1% | 7,743 | 0.0% |  | 8.71× P7-02.07 | 15.4 |
| P7-05.04 | biorhythm sin | 84.3 | 0.3% | 850.9 | 0.2% |  | 1.12× P7-02.07 | 57.9 |
| P7-05.05 | circadian cos | 80.3 | 0.3% | 834.7 | 1.0% |  | 1.03× P7-02.08 | 40.9 |
| P7-05.06 | seasonal cos | 78.4 | 0.0% | 812.4 | 0.8% |  | 1.00× P7-02.08 | 17.1 |
| P7-05.07 | recency, ExponentialDecay exp | 40.7 | 0.2% | 487.2 | 0.1% |  | 1.00× P7-02.04 | 9.40 |
| P7-05.08 | logistic and sigmoid exp | 40.7 | 0.1% | 486.9 | 0.6% |  | 1.00× P7-02.04 | 10.6 |
| P7-05.09 | microbiology exp | 40.7 | 0.1% | 487.3 | 0.1% |  | 1.00× P7-02.04 | 10.2 |
| P7-05.10 | energy expf | 55.9 | 0.3% | 622.7 | 0.0% |  | 1.02× P7-02.01 | 2.77 |
| P7-05.11 | physiology, proximity expf | 54.3 | 0.3% | 599.6 | 0.1% |  | 0.99× P7-02.01 | 3.61 |
| P7-05.12 | the three logf sites | 62.6 | 0.9% | 728.8 | 1.1% |  | 1.00× P7-02.02 |  |
| P7-05.13 | ACT-R ln n, ln age | 49.4 | 0.1% | 624.1 | 1.4% |  | 1.00× P7-02.05 |  |
| P7-05.14 | physiology ln hr | 49.4 | 0.1% | 624.0 | 1.4% |  | 1.00× P7-02.05 |  |
| P7-05.15 | wind chill powf(0.16) | 137.3 | 0.0% | 1,442 | 0.7% |  | 1.00× P7-02.03 | 6.63 |
| P7-05.16 | intuition powf(1/3) | 137.1 | 0.9% | 1,444 | 0.5% |  | 1.00× P7-02.03 |  |
| P7-06.01 | `clock_epoch_ns()` | 1,334 | 0.7% | 1,118 | 0.3% |  |  | 1,845 |
| P7-06.02 | bayan's parse, 355 B | 10,000 (28.17/B) | 0.0% | 120,728 (340.08/B) | 0.2% |  |  | 628 |
| P7-06.03 | `unicode_category` | 771.6 | 0.1% | 5,175 | 0.2% |  |  |  |
| P7-06.04 | `unicode_to_lower` | 420.2 | 0.1% | 2,898 | 1.5% |  |  |  |
| P7-06.05 | builder append, 64 B † | 118.0 (1.84/B) | 4.5% | 1,506 (23.53/B) | 4.7% |  |  |  |
| P7-06.06 | builder append, 256 B † | 405.3 (1.58/B) | 1.3% | 5,664 (22.13/B) | **6.4%** |  | 3.43× P7-06.05 |  |
| P7-06.07 | `strlen`, 64 B | 34.4 (0.54/B) | 0.9% | 501.2 (7.83/B) | 0.0% |  |  |  |

**What the record shows.** The eight cost 40.7–137.1 ns here and 487–1,440 ns on the pi, each below sharira P9's figure.
The forced accurate paths cost 25.1–40.3 times their fast paths here (29.5–45.3 on the pi). Each call site costs what
its primitive costs on set S (0.99–1.03 times here, 1.00–1.04 on the pi) but biorhythm's sin (1.12 here) and the
ultradian sin (8.71 times here, 9.42 on the pi); the decay's pow takes no shortcut at y = −1 and is 2.57 times Rust's
whole `apply_decay`. bayan's parse is 28.17 ns a byte, above selah's 14–25 (plan §9). The pi costs 10.0–14.6 times this
host on most rows, 17.4–21.6 on the floors, 8.0–40.0 on the six comparators, 6.7 and 6.9 on the Unicode lookups and 0.84
on the clock. P7-04.01 and .06 spread at most 0.4% here in both records (6.6% and 6.1% in one dry run, its first process
slower). The builder rows vary by process, not by round, as in the dry runs (the pi's over 5% in 9 of 10, up to 11.7%):
over both records' six they spread 5.7% (P7-06.05 here) and 7.4% (P7-06.06, pi), the pi's process 2 fastest in both.

**What waits.** The library paths are their bench twins', each against its P7 floor: at M3 `apply_decay` (P7-05.01,
.02), a Cyrius-only `stimulate_at` (plus its nudge) and `stimulate` (plus P7-06.01); at M4 sentiment `analyze` and
`compose_system_prompt` (P7-06.03–.07). At M1b the text rows move to bhava's `ucd.cyr` and `text.cyr`, and `json.cyr`
picks its allocator. The maintainer decides the 5% bar for the builder rows, which both records refused.

**Cost.** The plain build is 621,632 bytes (ELF), 1,543,104 (aarch64) and 1,508,352 (PE) and runs in 0.028–0.031 s (ELF)
and 0.26–0.29 s (qemu); the reference takes 0.43–0.44 s, `run.sh p7_cost` 3.9–4.2 s with wine's server up (7.4–10.4 s in
three runs, wine cold: not pinned). An 11-round process takes 6.4–6.8 s here, 74.2–75 s on the pi; a dry run 137–145 s.

**Not pinned.**
- Every time (two records, one day, one Ryzen 7 5800H, one Pi 4; never real Windows or CI's wine); the frequency during
  a process; that no Actions job ran between checks (a 2-s watch of the runner listener's children, the pi runner's
  logs); the cause of the builders' spread between processes.
- Which of two same-bit paths a row times: an accurate row or its fast path, a narrowing or crf32's, an exp, ln or exp2
  comparator or kimiya's (`ulp1` holds, no `ne`), kimiya's sin by Payne–Hanek (a 2^22 threshold gives the same bits).
- The row order (dropping the rotation passes), W in the gate, the comparators' bits past `ulp1` and `ne`, the clock's.
- The record procedure on the real machines (the self-test drives a fake World); a record waiting on the pi's load.
- A pi process running at a signal runs on (some 20 s); SIGKILL leaves the pi's directory and connection (30 min), and a
  second signal mid-clean-up the connection.
- bayan's trees, never freed (an 11-round process peaked at 15–17 MB resident, ELF); its other paths are P4's (§14.11).
- `unicodedata` 16.0.0 as reference (CI's may differ); the sites' arguments, in range, not in operation order (§5).

### 14.15 Class F (3): mastishk's binary32 effects against its binary64 ones, `scripts/oracle/f3_neuroscience.py`

M10 part 7b, 2026-12-11 (ADR 009 row 24; plan §6, class F (3)). 2.1.0 built mastishk 1.3.0, whose brain keeps its
state in binary32; bhava 3.0 builds mastishk 2.0.2, which keeps it in binary64. bhava's neuroscience bridge reads the
28 binary64 fields of the effect mastishk makes of a state (`brain_mood_modifiers`). Sixteen widen a stored field and
compute in binary64, so a state gives them the same number in both releases. Twelve call a binary32 method of 1.3.0's
first, and eleven of those can differ (`plasticity_rate` returns a field as it is). The script transcribes those
methods twice from mastishk's `rust-old/` (1.3.0), once rounding each operation to binary32 with 1.3.0's binary32
literals and once in binary64. `--xcheck` holds the binary64 versions to mastishk 2.0.2's own rows of nine of them: 252
rows, 0 differ. 20,026 states, every field a binary32 (20,000 drawn, 26 at the methods' edges: the season's ends, the
glutamate guard, a load equal to its capacity, products at the clamps), go through both paths, and both effects
through gen.py's model of bhava's f32 tier (14 outputs).

**The effect's fields** (binary64, as mastishk gives them):

| Field | States that differ | Largest difference |
|---|---:|---:|
| `mood_offset` | 0 | — |
| `reward_sensitivity` | 0 | — |
| `arousal` | 0 | — |
| `anxiety` | 10,031 | 3.97e-08 |
| `focus` | 0 | — |
| `pain_dampening` | 0 | — |
| `stress_multiplier` | 0 | — |
| `burnout` | 0 | — |
| `energy_penalty` | 0 | — |
| `recovery_rate` | 8,049 | 2.38e-08 |
| `drowsiness` | 0 | — |
| `rumination_stress` | 0 | — |
| `regulation_boost` | 0 | — |
| `growth_plasticity` | 0 | — |
| `executive_control` | 20,026 | 5.88e-08 |
| `working_memory` | 3,077 | 4.77e-07 |
| `fear_level` | 20,025 | 6.86e-08 |
| `emotional_salience` | 20,024 | 2.98e-08 |
| `learning_rate` | 20,026 | 7.68e-08 |
| `action_drive` | 3,100 | 2.98e-08 |
| `habit_level` | 0 | — |
| `motor_quality` | 20,025 | 5.88e-08 |
| `sickness_behavior` | 0 | — |
| `sympathetic` | 0 | — |
| `parasympathetic` | 0 | — |
| `hrv` | 0 | — |
| `interoceptive_anxiety` | 8,339 | 2.98e-08 |
| `seasonal_modifier` | 18,061 | 9.54e-08 |

**bhava's outputs** (binary32, bhava's f32 tier):

| Output | States that differ | Largest difference (ulps) | Largest difference |
|---|---:|---:|---:|
| joy | 6,058 | 2 | 2.98e-08 |
| arousal | 0 | — | — |
| dominance | 8,509 | 3 | 1.49e-08 |
| trust | 3,977 | 2 | 1.49e-08 |
| interest | 0 | — | — |
| frustration | 3,626 | 3024 | 1.49e-08 |
| stress accumulation | 0 | — | — |
| stress recovery | 0 | — | — |
| energy drain | 0 | — | — |
| energy recovery | 731 | 1 | 1.19e-07 |
| flow | 1,286 | 2 | 1.19e-07 |
| growth | 1,797 | 2 | 5.96e-08 |
| regulation | 839 | 1 | 1.19e-07 |
| salience | 268 | 1 | 1.19e-07 |

**Flips** (an output one path clamps to a bound and the other does not): none.

So the move costs at most 1.19e-07 in any output, 1 to 3 ulps except where an output is near zero (frustration's
3,024 ulps is 1.49e-08), and no output is clamped by one release and not the other. Out of scope: the state's own
drift, since mastishk's ticks, which make a state over time, also run in binary32 in 1.3.0 and binary64 in 2.0.2; this
compares one state's effect, not a run's. The gate's `--check` holds the report to its record
(`scripts/oracle/f3_neuroscience.expected`, written by `--record` after review): the values are measured, never gated.

## 15. Not yet measured

Probes P4–P7 ran at M0 part 3b, bite 3 (§14.11–§14.14); part 3c's upstream drafts for cyrius and the stdlib, then
M1a, follow it. What they leave waits for the modules they measure:
- **M1b.** P4's exhaustive round trip through bhava's own `fmtf.cyr` and `json.cyr`, plan §7's writer rows (9k+ floats
  at each precision), and `time.cyr`'s RFC 3339 rows (fractions, instants before 1970, the other five `DateTime`
  fields: §14.11). P5's M1b half: the sweep of bhava's generated tables (`src/ucd.cyr`) and `text.cyr` over every scalar
  value, and the decoder's suite. Its Python half, `text_ref.py --agree`, runs from M0 part 2c (§11); its M0 half, the
  stdlib against `text_ref.py` (§14.12), holds D10's strings, the recorded departures and the N ranges' sides in every
  gate, and sweeps every code point by hand. P7's text rows move to bhava's own `ucd.cyr` and `text.cyr` (§14.14).
- **M3 on.** P6's library half (`scripts/probes/p6_drift.cyr`) came at 3.1.1, every case on both tiers at once
  (§14.13). P7's library paths are their bench twins', each read against its P7 floor: `apply_decay`, `stimulate_at`
  and `stimulate` at M3, sentiment `analyze` and `compose_system_prompt` at M4 (§14.14). Each type's codec over P4's
  documents, with serde derive's verdicts on a whole document, comes at M3, M5 and M6 (§14.11).

Class F (1) of each module's rows is measured from M1a, by running its model under `as_2_1_0()`. The CI workflow is
measured on its first run on a GitHub runner (§13), and with it the PE pins on CI's wine (§14.3, §14.7, §14.9, §14.11,
§14.12).

**The sibling re-pin** (M0 part 3b, 2026-12-09) is done and measured, after bite 2's commit (9bfabfc), and committed on
its own (5f6eddb). Every sibling release is pinned where bhava pins it: kimiya 2.0.2 in `vendor_crmath.py`'s
`KIMIYA_TAG`, and jantu 2.0.2, bodh 2.0.2, sangha 2.0.2, sharira 2.1.2, jivanu 2.0.3, mastishk 2.0.2 and tanmatra 2.1.0
in cyrius.cyml and cyrius.lock, with lib/ re-vendored with every feature (patra stays 1.16.6); pramana 2.0.2 and ushma
2.0.1 reach bhava only through the siblings that copy from them. The math part is done (§2, §5): kimiya 2.0.2's tables
are `const` literals, ADR 010 Decision 5's signaling-NaN tests are gone from the five f64 names, and `_bhv_cr_powf`
keeps its binary32 test. P12 calls tanmatra 2.1.0's `TmTimeContext` and `TmSimulationClock` (§14.6). P9's `SHAPE` and
`L10_CROSSINGS` are re-recorded, and no P9 set prints the static-data advisory (§14.7). §14.6's and §14.7's sizes and
P9's records are the re-pin's; the figures they mark as bite 2's are the old tags'. Not re-measured at the re-pin: the
full `cr_verify.py` run (§5; `--quick` passes), P9's `--no-dce` (§14.7) and `p12_matrix.py` (the toolchain pin did not
move). gates.sh holds P9's self-test to the re-pin's counts (§14.7), and CI fetches kimiya 2.0.2, held to `KIMIYA_TAG`
by a gates.sh step (§13).

**The toolchain pin move** past 6.7.18 came at 3.2.0 (§16).

## 16. The move to cyrius 6.7.24 (3.2.0, 2026-12-26)

bhava 3.2.0 pins cyrius 6.7.24, with bayan 1.11.7, sakshi 2.7.1, patra 1.17.3 and ganita 1.5.1 in its stdlib and the
siblings at the tags of `docs/development/dependency-watch.md`. Every probe was run again and its record brought to what
6.7.24 does; this section lists what changed, by the section it changes. A fact of §1 to §14 that this section does not
name was measured again by its probe and holds, unless its text says it is not pinned. Values are the same on x86_64
ELF, aarch64 and PE unless a line says otherwise.

**§1, P1.**
- `f64_max` and `f64_min` ignore a NaN second operand, as Rust's do (P1-01).
- A float literal beside an f32 is an f32: `x < 0.5` compares values (P1-04.40, .41).
- `%` on a float warns; the stdlib has `f64_fmod`, `f64_rem_euclid` and `f32_fmod`, exact (P1-14, P1-23).
- An f32 assigned to an f64 is widened exactly (P1-24.29).
- A decimal literal is rounded once into a typed f32: 1.0000000596046448 gives 0x3F800001 (P1-39.27).

**§2 and §5, the math layer.** bhava's copy of kimiya's kernels is gone. `src/crf32.cyr`'s eight names call ganita's
correctly rounded tier (ADR 010). Every math row of the parity corpus keeps its value, and `cr_verify.py` holds the same
names. Two things differ, and neither shows in a golden row:
- On aarch64, pow and powf of a quiet NaN with a signaling NaN exponent give the base, as on x86_64, where 3.1.3 gave
  the exponent quieted. No NaN payload differs between the targets now (`cr_verify.py --quick` reported 35). A scratch
  probe called 25 functions of `src/crf32.cyr` and `src/mathx.cyr` on 28 special values, the nine that take two on all
  784 pairs. Built with 3.1.3 and with 3.2.0, it printed the same 7,504 lines on x86_64 ELF and on PE; on aarch64 36
  differ, all of this kind. An invalid operation on arguments that are no NaN gives what it gave in 3.1.3, on every
  target: the positive default NaN, and 0xFFF8000000000000 from `_bhv64_rem_euclid`.
- `_bhv_f32_is_mid`, which the library no longer has, lives in `scripts/probes/f32_mid.cyr` for the probes that count
  midpoints.

**§9, compiler facts** (P0F, `scripts/probes/p0_forms.cyr`, whose header has the whole list).
- Of the 18 mixed-precision forms §9 starts with, `x < 0.5`, `x == 0.5`, `0.5 < x` and `x + 0.25` are right and silent,
  `var e: f64 = x` and a `: f64` fn returning an f32 are right (an exact widening), `x < 1`, `x < d`, `d < 1`, `x % x`
  and `if (x)` warn, and an `# f32` fn's result as an operand is still an integer.
- 53 of the forms P0F measures began to warn between 6.7.20 and 6.7.23: a comparison of an f32 with an integer (20
  forms) or an f64 (3), of an f64 with an integer (1), an f32 right of an integer in arithmetic (6), `%` (2), a truth
  test (12), and an integer constant into a float slot (9).
- An untyped local given a name, a field, an element or a deref of a float keeps the float's type; given an expression
  or a builtin's result it is still an integer that holds the bits (group 09).
- A struct redefined with only an 8-byte field's type changed warns; the first definition still wins.
- What still has no warning, for each of which `gen_f64.py --check` is the guard: an integer variable, `(7)`, `3 + 4` or
  `-K` into a float slot; an f64 returned from an `# f32` fn; an f64 into an f32, rounded.

**§14.1, P0** (`p0_lang.cyr`).
- `s.f = g(t.e)` stores the call's result (P0-05); a captured f32 or f64 is a float (P0-11); `fn f(): f32`, `const K:
  f32` and an f32 type argument compile (P0-08); a struct field may be a fixed-size array (P0-03.12 to .14); a struct as
  a `Result` payload is refused at every size (P0-10).
- `#inline` takes 64 body tokens and 6 parameters, `*T` ones, `if`, early returns and locals included (P0-07).
- A stray `#must_use` or `#inline` before a `var`, `const`, `struct` or `enum` is dropped with a warning; `#deprecated`
  marks a `const` (P0-06).

**§14.2, P2.** The scan program calls the library's names over ganita's tier; the default build, the head runs and the
reference agree on every line, hashes included. The four full scans were not run again.

**§14.3, P8.** PE differs from Linux on 7 of the common lines, 14 before. `getenv` reads an empty value and one of 4,096
bytes or more; a file held open can be renamed and unlinked (its name stays until the last descriptor closes, P8-08.05);
`file_exists` of a directory is 1. A rename onto an open file still gives −13 under wine (P8-06.09, .10). Under wine
10.0 the same four lines differ as before (`p8_targets.wine-before-11.12`).

**§14.6, P12.** `scripts/p12_matrix.py`, run on 6.7.24, compiles the measured texts again and prints `matrix: ok`, so
the name check's reading rules hold, with these changes in it: a redefined struct with only an 8-byte field's type
changed warns; a second `#else`, or an `#elif` after one, is an error; an included file's `kernel;`, `shared;` or
`object;` is refused; an attribute before a `var` is dropped with a warning; and `const fn f` beside `fn f` warns as two
fns do. Two flags whose PP_HASH is one are still one flag.

**§14.7, P9.** Dead-code elimination now drops the static data and the string literals that only dead code reads (cyrius
6.7.21), so a binary holds what the program uses, and `p9_bundles.py`'s rule that each bundle adds something reads the
static data and the count of dead fns. An x86_64 or aarch64 ELF's globals sit in `.data` and `.bss` since 6.7.20, and
the static data below is their sum. `--all --check` built and ran all 117 clean, with no advisory. The self-test has 213
cases and 115 mutants, and gates.sh's floors are those. x86_64 ELF, bytes:

| Set | Binary | Static data | Dead fns |
|---|---|---|---|
| core | 89,560 | 43,104 | 4,124 |
| instinct | 97,752 | 45,104 | 4,665 |
| psychology | 93,656 | 43,856 | 4,440 |
| sociology | 93,656 | 43,280 | 4,515 |
| physiology | 93,656 | 43,776 | 4,879 |
| microbiology | 93,656 | 43,728 | 4,521 |
| neuroscience | 93,656 | 43,664 | 5,017 |
| atomic_time | 97,832 | 43,728 | 4,450 |
| store | 97,752 | 46,080 | 4,535 |
| the seven bridges | 106,024 | 48,496 | 7,743 |
| full | 114,216 | 51,472 | 8,154 |

With nothing dropped (`--no-dce`) the core has 95,760 bytes of static data and `full` 131,424, which passes the
advisory's line by 352 on x86_64 ELF alone; no other set of the gate's eleven prints it.

**§14.8, P10** (patra 1.17.3).
- A load or a remove by an id of 256 bytes is an error (it answered not found), and an id holding a NUL is refused by
  every member (it was stored cut at the NUL): P10-03.29, .30, .32 to .34. bhava refuses both ids before a statement, as
  before.
- A dyn held in a record's field can be returned (P10-05.04).

**§14.9, P3.** The global heap does not grow with an open and close of the store (P3-04.04 = 0 0 0, 512 32 0 before),
and patra keeps no block after the first transaction (P3-04.02). `poison_sweep()` stops at its list's own count, so the
probe's copy of its guard is gone; with the live list linked back on itself in a scratch copy, P3 ends on all three
targets and fails. fl_alloc checks a freed block's fill when it takes the block again; `_bhv_p3_unfilled` stays for a
block nothing takes again.

**§14.11, P4** (bayan 1.11.7).
- A tree node of an integer from 2^63 to 2^64 − 1 is UINT, `-0` is a FLOAT with its sign, and raw control bytes and
  invalid UTF-8 in a string are refused. `1e400` is refused unless the caller asks to keep it, as bhava's readers do, to
  judge it only in a member they read. A number keeps its text, which the f32 reader parses once.
- The nesting limit is 128 levels unless the caller asks for more; bhava's readers ask for 512.
- The stdlib's float parse is exact at any exponent length. bayan's own float printer is still Grisu2, whose text is not
  serde_json's everywhere; bhava prints with `lib/float_text.cyr`.

**§14.12, P5** (`lib/unicode`, Unicode 18.0.0). The stdlib's text agrees with Rust 1.100's at 47 of the probe's 50
lines, 11 before. The three that differ: a case fold is no lowercase (P5-02.01, .02), and `unicode_to_lower` gives
U+0130's simple mapping, one code point for Rust's two (P5-04.01); `str_lower_unicode` gives both. The generated tables
§10 describes are only the reference that `src/text.cyr` is held to now.

**§14.14, P7.** The probe has 46 rows (52 before): the six that forced the accurate paths of bhava's own copy of the
kernels (P7-04.03 to .08) are gone with it. Its results are held on the three targets as before; its cost record
(`--record`) was not made again, so §14.14's times are 6.7.18's.

**By hand, at the move.** What no gate runs was run once on 6.7.24: the full `cr_verify.py` (7,859,294 arguments on
x86_64 ELF, aarch64 and PE, every result correctly rounded and the same on the three, 309 s); `p9_bundles.py --all
--check` (117 builds clean) and `--no-dce` (33); `p6_drift.py --check --all` (all 163 cases as recorded); P5's `-D
P5_ALL` sweep of every code point on the three targets (401 lines, 390 before, each as `p5_stdlib.py --all` has it);
`p12_matrix.py`, with the functions §14.6 names read again at the tag; and P3 with its live list linked back on itself.
P7's cost record and P2's four scans were not made again.
