# scripts/oracle — bhava's reference: golden rows, generated files, and their checks

The reference is **accuracy** (ADR 008, ADR 010), at each value's own precision (D1, ADR 012). Each golden value is
its function evaluated with every operation and every transcendental correctly rounded (MPFR), in the operation order
of bhava 2.1.0's source:
- in binary32 for the f32 tier (`g:` tokens);
- in binary64 for the f64 tier and for the f32 tier's f64 islands (`f:` tokens): actr, the bridges, rhythm,
  circadian, curves and the decay half-life.

`rust-old/` is the **functional spec**: these tools read it as text and never compile or run Rust. The parity harness
(`tests/parity.tcyr`) replays every row against the Cyrius port, which is the second implementation. The tooling needs
Python 3 (standard library only) and MPFR (`libmpfr.so.6`, MPFR 4.x, through ctypes).

```sh
python3 -I -B scripts/oracle/gen.py --write .        # write tests/golden/ (never committed) and the generated files
python3 -I -B scripts/oracle/gen.py --check .        # self-checks, then regenerate in memory: the files on disk and digests agree
python3 -I -B scripts/oracle/gen.py --digests .      # rewrite digests.txt, after a reviewed change only
python3 -I -B scripts/oracle/mpfr_ref.py             # the MPFR binding's self-checks
python3 -I -B scripts/oracle/mpfr_ref.py --check .   # every class-C row against MPFR, at its precision (6,897 rows)
python3 -I -B scripts/oracle/rustsrc.py              # the spec readers' self-test (161 checks)
python3 -I -B scripts/oracle/rustsrc.py --report .   # what the readers find in the spec
python3 -I -B scripts/oracle/golden.py               # format 1's codec self-test (61 checks)
python3 -I -B scripts/vendor_crmath.py --check       # src/crmath*.cyr against kimiya's 2.0.1 tag
cyrius test tests/parity.tcyr                        # the replay (also --bounds, --aarch64, --win)
```

`gen.py` takes the repo root as its argument and reads and writes everything under it. Every mode first runs the
self-checks below, so a broken reader or model stops it before anything is written.

The order for CI and for the gates is `gen.py --write .`, then `gen.py --check .`, then `cyrius test`.
- `--write` writes only the files whose bytes differ, and names each one it rewrites. In CI, where the committed
  generated files (`src/constants.cyr`, `tests/parity_const.cyr`, src/main.cyr's block) must already be current, a
  rewritten committed file shows in `git status`.
- `--check` holds the corpus on disk. For every golden file it requires three digests to be one value: the digest of
  the file regenerated in memory (a change in a model or the reference), the digest of the file on disk (a missing,
  edited or stale file: "missing, run --write"), and its line in `digests.txt`.
- `--check` requires every other generated file to be byte-identical on disk. It also requires `digests.txt` to be
  exactly what `--digests` writes, and `tests/golden/` to hold only files `gen.py` writes.
- The harness holds each golden file to its header's `# rows: N`: a truncated, emptied or partly commented-out file
  fails, and so does a module with no rows or a run with no module. Only `--check` holds the values to `digests.txt`,
  so a row replaced by another passing row at the same count passes the harness and fails `--check`.

**Bytes.** Every generated file is written and compared as bytes, UTF-8 with LF line ends, never through text-mode
newline translation: `tests/golden/*`, `src/constants.cyr`, `tests/parity_const.cyr`, src/main.cyr's include block and
`digests.txt`.
- `--check` reports a CR or CRLF in any of them.
- `--write` repairs it, including in src/main.cyr's hand-written lines, which `gen.py` reads as bytes and writes back
  with LF line ends.
- A CR at the end of a `.cyr` comment line hides the next line from Cyrius, a declaration included. The text-mode
  comparison this replaced let that pass.

**MPFR releases.** The golden files name no MPFR release, so their digests depend on the values alone. `digests.txt`'s
comment records the release that wrote them, and the self-check line names the host's.
- The digests are the same on every host whose MPFR 4.x and Python 3 give the same correctly rounded values, which is
  every correct MPFR (no host libm is read).
- On a host with another release, `--check` passes when the digests agree and prints a note naming both releases.

| File | What it is |
|---|---|
| `golden.py` | Format 1: the token codec and the file writer (sharira 2.1.1's; jantu's, mastishk's and rasayan 2.0.1's before it). bhava's changes: its header and reference text (no library release), `E:` naming `BhavaError`, every NaN token built from integer bits (`fbits` / `gbits`, never through struct's packing of a NaN), and `NAN_EXACT`: a row of a NaN-exact function refuses a NaN output the codec canonicalized. Its self-test has 61 checks |
| `mpfr_ref.py` | The MPFR binding: correctly rounded binary64 `exp`, `log`, `pow`, `sin` and `cos`, and binary32 `expf`, `logf` and `powf`. `from_decimal` gives rustc's literal rounding, subnormals rounded once. `excess` gives a value's distance from a binary64, in its ulps, at 256 to 1024 bits (the midpoint rows' side). The self-checks include an independent Decimal reference at bhava's own arguments. `--check` recomputes every class-C and class-T row whose function has a model, and counts the rest by function. MPFR has no signaling NaN, so `--check` applies IEEE 754-2019's rule itself: a row with an sNaN input wants a NaN |
| `rustsrc.py` | The spec's readers: modules by path, the library part of each file, a comment and literal lexer, and the 63 const items classified with their milestones and evaluated per tier (D1). Also every float literal (the literal check below), every `.clamp(` call and its literal pairs, the core constants with their values per tier, and the generated names (`BHV_` / `BHV64_`). `SPEC_FACTS` freezes the spec's counts |
| `gen.py` | The generator: each module's input vectors, the accurate outputs in both tiers, and the generated files. It holds the Python models of Rust 1.100's exact operations, which its self-check holds to probe P1's checklist values and glibc's signaling-NaN pow (91 checks) |
| `midpoints32.tsv` | Probe P2's list of the binary32 midpoint arguments, with provenance comments (below). `gen.py` checks every column against MPFR on every run |
| `digests.txt` | One sha256 per golden file (D2), and a comment naming the MPFR release that wrote them. `--check` requires the corpus on disk and the regenerated corpus to match it, and the file to be exactly what `--digests` writes |

## Self-checks (every `gen.py` run)

1. `golden.py`'s codec (61 checks).
2. `mpfr_ref.py`'s binding, against exact ties, Annex F's specials, an independent Decimal reference, the sNaN token
   test and `excess`'s sides.
3. `rustsrc.py`'s readers against the spec's frozen facts (161 checks).
4. `gen.py`'s models of Rust's exact operations (91 checks). Against probe P1's values: `min` and `max` with NaN and ±0,
   `clamp`, `clamp_or`, the bit tests, the saturating casts, `round` half away from zero, `rem_euclid(24.0)`,
   `total_cmp`'s keys, `powi(2)`, `abs`, `copysign`, `ceil`, narrowing, integer → float, and the decay factor's pow.
   Also the quieting of an sNaN by `ceil` and `round`, and pow with a signaling NaN, against glibc 2.44's bits.
5. **The literal check** (port plan §6.1's double-rounding branch point; probe P1-39;
   I/2026-11-12-no-f32-decimal-parse). Cyrius has no f32 decimal parse, so a typed f32 global or `f32_from(<literal>)`
   rounds the text to binary64 and then to binary32. That differs from rustc's one rounding only where the binary64 is
   a binary32 midpoint, and none of the spec's 123 distinct float literal texts is one. So none needs a bit pattern.

## Format 1

One row per call: `fn <TAB> class <TAB> inputs <TAB> outputs <TAB> note`. A file is a five-line `#` header, then the
rows in the order they were made, so `--check` compares bytes.
- **Inputs and outputs** are space-separated typed tokens, or `-` when empty:
  - `g:<8 hex>` is an f32's bits (the f32 tier);
  - `f:<16 hex>` is an f64's bits (the f64 tier, and the f64 islands);
  - `i:<decimal>` is an integer (booleans are 0 and 1; a u64 is written unsigned);
  - `s:<pct>` is text, with each byte outside 0x21–0x7E, and `%`, written as `%XX`;
  - `e:<Enum>.<Variant>` is an enum value;
  - `n:` is None (`partial_cmp` of a NaN);
  - `E:<Variant>` is an error;
  - `v:<len>` is a sequence, followed by its elements' tokens.
- **The note** is for people (Rust's `{:?}` text, approximately). The harness ignores it.
- **Classes** follow port plan §6.1, in ulps of the output's own precision. A zero must carry the reference's sign in
  every class.

  | Class | Rule |
  |---|---|
  | A, exact | identical bits, equal integers and bytes; a NaN matches any NaN except in a NaN-exact row (below) |
  | B, arithmetic | 0 ulp (`+ − × ÷ √`, powi's products) |
  | C, transcendental | 0 ulp against MPFR (`_par_c_bound` is 0 for every class-C function) |
  | D, iterative | relative error at most 1e-12. None is planned: the harness refuses a class D row, which would widen a row from 0 ulp to about 4,500, until an ADR introduces one |
  | T, trajectory | the full state at chosen frames, bit for bit; NaN as in class A |
  | F, functional | measured, never gated; the parity harness refuses a class F row |

- **NaN bits.** In classes A and T, the rows of the bitwise and moving functions compare a NaN output's bits exactly,
  sign and payload. Rust defines those bits for `abs` and `copysign` (bitwise) and `clamp` / `clamp_or` (a move); for
  `min` / `max` of two NaNs Rust says only that the result is NaN, so those rows pin the port's documented rule. These are `golden.NAN_EXACT` and the harness's `_par_nan_exact`: `f32::` / `f64::` `abs`,
  `copysign`, `clamp`, `clamp_or`, `min` and `max`, and every `const` / `const64` row. Each such row carries the bits
  the port produces by its documented rule (src/mathx.cyr):
  - `abs` clears the sign bit;
  - `copysign` splices in the sign source's sign bit (a NaN sign source's too);
  - `min` / `max` return the NaN operand they select, the first when both are NaN;
  - `clamp` passes a NaN self through unchanged, and `clamp_or` maps it to the default;
  - a constant is its own bits.

  `gen.py` carries these NaNs as bit patterns, and `golden.py` refuses a canonicalized one in such a row. Every other
  NaN is an arithmetic NaN, whose bits Rust leaves unspecified (x86_64's default NaN is negative, aarch64's positive),
  and matches any NaN.
  - The golden token is canonical (`7fc00000` / `7ff8000000000000`) or the IEEE quieting of an input NaN.
  - `ceil` and `round` of an sNaN give the sNaN quieted, sign and payload kept, as the port's helpers do: `ceil`
    of `7f800001` is `7fc00001`.

A run passes only when every row is ok; then the harness exits 0, and on any failure it exits 1. The status is never
a count, which would wrap to 0 at 256: the counts are in the summary line. Each of these fails the run:
- a failing row;
- a pending row (a function with no dispatcher arm) or a measured one (class C with no bound), as a failing module does
  (jivanu's rule);
- a module whose replayed row count differs from its header's `# rows: N`, whose header has no such line, or which
  replays no rows;
- a run that replays no module;
- a class D or class F row;
- a `tests/golden/<module>.cr.tsv` that exists.

After one line per function per module, the summary line is jivanu's:
`=== parity summary: M modules, F failing | rows: R ok, X failed, Y measured, Z pending, W accepted ===`. The harness
core (`tests/parity_core.cyr`) is sharira 2.1.1's, with these changes:
- class B is gated at 0 ulp;
- pending and measured rows fail the run;
- every `_par_got_*` checks the got list's capacity;
- one file buffer is reused across modules;
- class F and class D rows are refused;
- classes A and T compare a NaN's bits exactly for the functions `_par_nan_exact` names;
- the corrected-oracle path (`<module>.cr.tsv`) is removed, and a module with such a file fails;
- each golden file is held to its `# rows: N` header;
- the exit status is 0 or 1.

`tests/parity.tcyr` dispatches `const` / `const64` rows to `_par_const`, and the `math` and `midpoints` modules to the
binary32 and binary64 math dispatchers. `tests/ulp.cyr` is sharira's, plus the exact-bits test the NaN-exact rows use.
bhava has no correction file: its reference is accurate, and `gen.py --check` refuses one.

## What's generated (M0 part 2a)

| Output | Rows / lines | What it is |
|---|---|---|
| `tests/golden/constants.tsv` | 50 | Class A, keyed `s:<rust path>`. The 27 scalar consts of the spec's library code: each of the 13 f32 consts once per tier (`const`: binary32, `const64`: binary64), rhythm's f64 `MIN_PERIOD` once (`const64`), and the 13 integers once (`const`). Then the core constants the library code names: `f32::EPSILON` and `f32::MAX` in both tiers; `f64::MAX`, `INFINITY`, `NAN`, `consts::LN_2` and `consts::TAU` once; and `i64::MAX`. That is 29 `const` and 21 `const64` rows. The other 36 const items (tables, newtypes, the asserts, the duration, the classifiers) are listed with the milestone that generates them, M1a to M9; rustsrc's `SPEC_FACTS` fixes the 63 items and their classes |
| `tests/golden/math.tsv` | 23,781 | Each Rust float method and float cast bhava's library code calls (below), in both tiers: A 15,916, B 986, C 6,879 |
| `tests/golden/midpoints.tsv` | 18 | Class C: every binary32 midpoint argument of the f32 tier's narrowed functions, from `midpoints32.tsv` (below): `f32::ln` 8, `f32::powf` 10 |
| `tests/golden/modules.txt` | 3 modules | The module list the harness reads: `constants`, `math`, `midpoints` |
| `src/constants.cyr` | 27 items + 8 core | Each item under its Rust doc comment. An f32 const is a typed f32 global `BHV_<MODULE>_<SCOPE>_<NAME>`, plus an f64 global `BHV64_…`. An f64 const is `BHV64_…` alone. An integer is a shared `const BHV_…`. The core constants are `BHV_CORE_<NAME>` / `BHV64_CORE_<NAME>`, with f32::MAX's twin and f64::MAX sharing `BHV64_CORE_MAX`. Floats are the shortest positional decimal that initializes them exactly (the literal check), or the bit pattern where there is none short: f64::MAX, the infinity and NaN |
| `tests/parity_const.cyr` | 50 arms | The harness's `const` / `const64` dispatcher |
| `src/main.cyr` (include block) | 5 includes | [lib]'s list from `cyrius.cyml`, between the generated markers. `--check` keeps it current |

In all: 23,849 golden rows, A 15,966, B 986, C 6,897.

The math rows draw on three kinds of input:
- the special values: ±0, ±1, ±0.5, 2, the normal and subnormal ends, ±max, ±inf, qNaN, −qNaN and sNaN;
- bhava's own ranges:
  - mood components in [−1, 1], probabilities in [0, 1], wind speeds;
  - half-lives and elapsed microseconds for the decay's `2^(−elapsed / h)`;
  - rhythm, biorhythm, seasonal and circadian phases;
  - damping's sub-step counts, and the halves `round` meets;
- seeded draws: xorshift64\*, seeded with 0x62686176 + width per tier, and 0x62686176 + 1 and + 2 for the once-only
  sections.

Every constant receiver gets its rows: `5.0f32.ln()`, `(1.0 + 5.0_f32).ln()` (ln 6), `2.0f64.powf(..)` and the
constant-valued `sqrt(6.0)`. Every literal float `.clamp` bound pair (24 distinct pairs) runs at both widths, because
the reader does not infer the receiver's precision. So do damping's `clamp(1.0, MAX_SUBSTEPS as f32)` and every literal
`clamp_or(x, lo, hi, d)` triple (19 triples). The bridges' `clamp(0.0, f64::MAX)` runs at binary64 only.

| Method (row `<type>::<method>`) | Class | Rows |
|---|---|---|
| `abs`, `is_nan`, `is_finite`, `is_infinite` | A | 124 each, per tier |
| `min`, `max` | A | 740 each, per tier |
| `clamp` | A | f32 900, f64 926 |
| `clamp_or` | A | 606 per tier |
| `sqrt` | B | 248 per tier |
| `ceil` | A | 290 per tier |
| `round` | A | f32 309, f64 308 |
| `copysign` | A | 310 per tier |
| `powi` (n = 2) | B | 245 per tier |
| `total_cmp_key` (the key order), `total_cmp` (the comparison) | A | f32 106 and 606, f64 105 and 605 |
| `partial_cmp` (`n:` for None) | A | 600 per tier |
| `exp`, `ln` | C | 733 and 649 per tier |
| `powf` | C | f32 970, f64 1,389 (with 419 rows of the decay's `2.0f64.powf`, and 6 per tier of the signaling rule on −sNaN and the largest-payload sNaN) |
| `sin`, `cos` | C | f64 878 each |
| `rem_euclid` | A | f64 665 |
| `as_i8`, `as_u32` (saturating; `as_i8` also after `round`) | A | f32 320 and 280, f64 324 and 284 |
| `i8` / `u32` / `i64` / `u64` / `usize` `::as_f32` | A | 256, 93, 161, 120, 120 |
| `i8` / `u32` / `i64` / `u64` / `usize` `::as_f64` | A | 256, 93, 161, 126, 126 |
| `f32::as_f64` (exact), `f64::as_f32` (one rounding) | A | 183, 919 |

The f64 tier takes every f32 operation at binary64 too, so `n as f32` becomes `n as f64`. The f64 islands' own
methods run once, at binary64, which both tiers share: `sin`, `cos`, `rem_euclid` and the decay's `2.0f64.powf`. So do
the two crossings, which go from one format to the other.

**`u64` and `usize` `::as_f32` stop below 2^63, by design.** A `usize` or `u64` count at or past 2^63 has no f32
helper, and 2.1.0's library code never converts one to f32. `::as_f64` covers the whole range (`_bhv64_of_u64`).

**powf with a signaling NaN.** MPFR has no sNaN: its pow(NaN, ±0) and pow(1, NaN) are 1. IEEE 754-2019 (§6.2) says an
sNaN operand signals invalid and gives a quiet NaN. So do glibc's `powf` / `pow`, which 2.1.0 calls on Linux: e_powf.c
and e_pow.c return `x + y`, the sNaN quieted.
- glibc 2.44, read through ctypes on every pair of sNaN / qNaN (both signs, two payloads) with ±0, ±1, ±inf and
  ordinary values (176 sNaN pairs per width), differs from the quiet-NaN call in exactly 12 pairs per width:
  pow(sNaN, ±0) and pow(+1, sNaN).
- `gen.py`'s `rpow` models the rule, and the grid has both cases at each width: the sNaN base against ±0 and +1
  against an sNaN exponent.
- `_bhv_cr_powf` and `_bhv64_cr_pow` return `x + y` for an sNaN operand before calling kimiya. Their common path pays
  one bit test.
- Against glibc on all 1,152 pairs of that value set, the port agrees in NaN-ness everywhere and in value wherever
  glibc is correctly rounded (three f64 values differ where glibc is not and the port equals MPFR), on ELF, aarch64
  and PE.
  Its bits equal glibc's on all 24 special pairs on each target.

**Integer operations get their rows with their modules.** These exact integer operations are not math rows. P1
records the Cyrius integer facts they rest on (wrapping and overflow P1-09 and P1-26, shifts P1-27, `/` and `%`
P1-36). Each gets class-A rows in its own module's golden file when that module lands:
- `i8` `clamp(-2, 2)` (growth.rs:163, traits/kind.rs:238, traits/profile.rs:274), `clamp(-4, 4)` and `clamp(-1, 1)`
  (traits/profile.rs:266, :268);
- integer `min` / `max`;
- `saturating_add` and `saturating_mul` (flow, preference, relationship, aesthetic, sentiment, actr, belief);
- integer `%` and `/`;
- the `as u8` casts (active_hours.rs:96, flow.rs:347).

## The midpoint rows (`midpoints32.tsv` → `tests/golden/midpoints.tsv`)

`src/crf32.cyr` narrows the correctly rounded binary64 result to binary32. That narrowing is correct unless the
binary64 is itself a binary32 midpoint, and there the accurate path's tie-break picks the side. The midpoint arguments
depend on the function alone. They were found by an exhaustive scan over this bundle's kimiya functions (Cyrius
6.7.18, x86_64, 2026-12-07; the scan program, sharira's P3 with bhava's names and powf added, is probe P2's to commit):
- `exp`: none among all 4,278,190,080 finite binary32 arguments;
- `ln`: 8 among all 2,139,095,039 positive finite arguments, sharira's P3 list re-derived;
- `powf`: 5 at binary32 0.16 (0x3E23D70A) and 5 at binary32 1/3 (0x3EAAAAAB), among all 2,139,095,039 positive finite
  bases. intuition's other exponents, 1 and 1/2, have none, because x^1 is x and a square root never rounds onto a
  binary32 midpoint in binary64.

Every run, `gen.py` checks each row with MPFR:
- the binary64 is MPFR's correctly rounded value and a binary32 midpoint;
- the binary32 is MPFR's correctly rounded binary32, the midpoint's neighbour on the exact value's side;
- that side, the tiny quotient (v − y) / ulp(y), is non-zero, below one half, and of one sign at 256 and 512 bits;
- the row's `right` / `wrong` is what plain narrowing (`f32_from(y)`, ties to even) gives;
- each scan's `count` line matches its rows and its number of arguments, and powf's exponents are bhava's.

**Plain narrowing misrounds 9 of the 18:** `ln` 5 of 8, `powf` 1 of 5 at 0.16 and 3 of 5 at 1/3. A scratch run with
crf32's tie-break removed fails exactly those 9 rows, all in the `midpoints` module: the math module's grid has no
midpoint argument.

Rust 1.100's semantics for these operations are probe P1's (`scripts/probes/p1_math.cyr`, with its checklist). The
port's helpers in `src/mathx.cyr` and `src/crf32.cyr` transcribe them, and `gen.py`'s models reproduce the checklist's
values.
