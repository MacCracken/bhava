# Port parity: measured baselines and probe results

The port plan's record of what was measured (§5 step 9). Each section names the part that measured it, the date, the
toolchain (cyrius 6.7.18 throughout) and the host (x86_64 Linux; aarch64 under qemu-aarch64; x86_64 PE under wine).
The probes' sources are in `scripts/probes/`, run by `bash scripts/probes/run.sh`; the reference tooling is in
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
| an f32 compared with an f64 literal (P1-04.40) | compares against the literal's low 32 bits, **with no warning** (arithmetic warns) | compares values | CLAUDE.md's f32 hygiene: every literal operand of an f32 comparison is `f32_from(…)` or a typed f32 |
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
  misround 9 of the 18, and a build with the tie-break removed fails exactly those 9. The scan program is probe P2's to
  commit (M0 part 3).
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

## 5. Not yet measured

Probes P0 and P2–P12 (M0 part 3): the language facts re-checked, the midpoint scan committed, the memory soak, JSON,
Unicode, the f32 drift (P6, its table into ADR 012), the cost of the library paths and the eight primitives (P7), the
three-target gates (`scripts/gates.sh`), the bundle sizes and the static-data advisory (P9), `dyn BhvStore` (P10),
`gen_f64.py` (P11) and the seven dependency bundles (P12).
