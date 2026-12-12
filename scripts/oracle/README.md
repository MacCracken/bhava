# scripts/oracle — bhava's reference: golden rows, generated files, and their checks

The reference is **accuracy** (ADR 008, ADR 010), at each value's own precision (D1, ADR 012). Each golden value is
its function evaluated with every operation and every transcendental correctly rounded (MPFR), in the operation order
of bhava 2.1.0's source:
- in binary32 for the f32 tier (`g:` tokens);
- in binary64 for the f64 tier and for the f32 tier's f64 islands (`f:` tokens): actr, the bridges, rhythm,
  circadian, curves and the decay half-life.

`rust-old/` is the **functional spec**: these tools read it as text and never compile or run Rust. What they read is
kept as data in `spec_facts.txt` (D17, below), so they run once `rust-old/` is gone. The parity harness
(`tests/parity.tcyr`) replays every row against the Cyrius port, which is the second implementation. The tooling needs
Python 3 (standard library only) and MPFR (`libmpfr.so.6`, MPFR 4.x, through ctypes), and, in `libm_model.py` only,
glibc's libm through ctypes. `cr_verify.py` reaches glibc through `libm_model.call_bits`. glibc's results are measured
and reported, never gated.

```sh
python3 -I -B scripts/oracle/gen.py --write .        # write tests/golden/ (never committed) and the generated files
python3 -I -B scripts/oracle/gen.py --check .        # self-checks, then regenerate in memory: the files on disk and digests agree
python3 -I -B scripts/oracle/gen.py --digests .      # rewrite digests.txt, after a reviewed change only
python3 -I -B scripts/oracle/mpfr_ref.py             # the MPFR binding's self-checks
python3 -I -B scripts/oracle/mpfr_ref.py --check .   # every class-C row against MPFR, at its precision (6,897 rows)
python3 -I -B scripts/oracle/rustsrc.py              # the spec readers' self-test (267 checks)
python3 -I -B scripts/oracle/rustsrc.py --report .   # what the readers find in the spec
python3 -I -B scripts/oracle/golden.py               # format 1's codec self-test (61 checks)
python3 -I -B scripts/vendor_crmath.py --check       # src/crmath*.cyr against kimiya's 2.0.2 tag
cyrius test tests/parity.tcyr                        # the replay (also --bounds, --aarch64, --win)
```

M0 part 2b's tools (sections below):

```sh
python3 -I -B scripts/oracle/spec_facts.py --check .      # rust-old/ present: the record is current (D17)
python3 -I -B scripts/oracle/spec_facts.py --freeze .     # rust-old/ present: rewrite it, after a reviewed change
python3 -I -B scripts/oracle/spec_facts.py --tools .      # --check's step 3 alone: TOOLS from the record (any time)
python3 -I -B scripts/oracle/spec_facts.py --stats        # the record's facts and bytes, by reader
python3 -I -B scripts/oracle/spec_facts.py --self-test    # codec, record format, guard and judge (72 checks)
python3 -I -B scripts/oracle/cr_verify.py --quick         # the primitives against MPFR, three targets, 1/10 (~40 s)
python3 -I -B scripts/oracle/cr_verify.py                 # the full sweep, for the record (~3.5 min)
python3 -I -B scripts/oracle/cr_verify.py --quick --only ln --tamper ln   # its self-test: must exit 1
python3 -I -B scripts/oracle/libm_model.py --self-test    # ctypes wiring, report arithmetic, hook rules (739 checks)
python3 -I -B scripts/oracle/libm_model.py --lowerings .  # the recorded float-method calls against SITES_TEXT (50)
python3 -I -B scripts/oracle/libm_model.py --report .     # class F (1): every class-C row against glibc (measured)
python3 -I -B scripts/oracle/f3_neuroscience.py --check   # class F (3): mastishk 1.3.0 against 2.0.2 (its record)
BHAVA_SPEC=check python3 -I -B scripts/oracle/libm_model.py --lowerings .   # rust-old/ present: also SPEC_SHA256
python3 -I -B scripts/gen_f64.py . --self-test            # the transform's sample, 253 refused and 33 accepted forms
python3 -I -B scripts/gen_f64.py . --check                # the conventions (the shared files' check too), the bundles,
                                                         # every existing twin current
python3 -I -B scripts/gen_f64.py . --build                # both tiers and [lib.dual], warning-free (build/gen-f64/)
python3 -I -B scripts/gen_f64.py .                        # write src/f64/ and tests/f64/ (M12, or per ADR 012 D3)
python3 -I -B scripts/gen_f64.py . --file IN OUT          # one f32-tier file to its twin, rules checked (P11)
```

M0 part 2c's tools, the text and time oracles (ADR 014; sections below):

```sh
python3 -I -B scripts/oracle/gen_ucd.py --check .         # the UCD 18.0.0 extracts, the tables, ADR 014's assertions
python3 -I -B scripts/oracle/gen_ucd.py --self-test       # parser, merger, tamper and dump checks (239 checks)
python3 -I -B scripts/oracle/gen_ucd.py --stats .         # table sizes, for M1b's choice of ucd.cyr's encoding
python3 -I -B scripts/oracle/gen_ucd.py --dump PATH .     # the tables as canonical text (never into src/, scripts/)
python3 -I -B scripts/oracle/text_ref.py --self-test      # Rust 1.100's text semantics, one process (~14 s of CPU)
python3 -I -B scripts/oracle/text_ref.py --full           # the exhaustive sweeps, for the record (≤ 8 workers, ~40 s)
python3 -I -B scripts/oracle/text_ref.py --sites .        # the text, pattern and format facts against its tables
python3 -I -B scripts/oracle/text_ref.py --agree .        # P5's Python half: both models over every scalar value
python3 -I -B scripts/oracle/rfc3339_ref.py --self-test   # chrono 0.4.45's writer, reader, fields, TimeDelta (~7 s)
python3 -I -B scripts/oracle/rfc3339_ref.py --sites .     # the chrono, DateTime-operation and field facts
python3 -I -B scripts/oracle/rfc3339_ref.py --xcheck      # selah's 1,169 recorded chrono rows (a difference: exit 0)
```

M0 part 3b's tool, the JSON oracle (ADR 011; probe P4's reference uses it; section below):

```sh
python3 -I -B scripts/oracle/json_ref.py --self-test      # serde_json 1.0.154's and JavaScript's text, 2.1.0's reader
python3 -I -B scripts/oracle/json_ref.py --xcheck         # the self-test, then selah's 12,030 recorded serde_json
                                                         # float rows (a difference: exit 0)
```

`gen.py` takes the repo root as its argument and reads and writes everything under it. Every mode first runs the
self-checks below, so a broken reader or model stops it before anything is written.

The order for CI and for the gates is `gen.py --write .`, then `gen.py --check .`, then `cyrius test`;
`scripts/gates.sh` (M0 part 3a) runs every check here in that order, and CI runs it whole.
`spec_facts.py --check .`, `libm_model.py --report .` and `cr_verify.py` read the corpus, so they too come after
`--write` (`spec_facts.py --check` runs `libm_model.py --report`, which refuses a missing or stale corpus).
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
- At cyrius 6.7.18 a CRLF hides nothing, but a CR with no LF after it ends no line. After a `#` comment it therefore
  hides the code that follows it, up to the next LF, a declaration included (measured, M0 part 2b: `# c\rvv_a = 7;`
  leaves `vv_a` at 1, and a declaration hidden that way is an undefined variable). A lone CR outside a comment acts as
  whitespace. The text-mode comparison this replaced let a CR pass.

**MPFR releases.** The golden files name no MPFR release, so their digests depend on the values alone. `digests.txt`'s
comment records the release that wrote them, and the self-check line names the host's.
- The digests are the same on every host whose MPFR 4.x and Python 3 give the same correctly rounded values, which is
  every correct MPFR (no host libm is read).
- On a host with another release, `--check` passes when the digests agree and prints a note naming both releases.

| File | What it is |
|---|---|
| `golden.py` | Format 1: the token codec and the file writer (sharira 2.1.1's; jantu's, mastishk's and rasayan 2.0.1's before it). bhava's changes: its header and reference text (no library release), `E:` naming `BhavaError`, every NaN token built from integer bits (`fbits` / `gbits`, never through struct's packing of a NaN), and `NAN_EXACT`: a row of a NaN-exact function refuses a NaN output the codec canonicalized. Its self-test has 61 checks |
| `mpfr_ref.py` | The MPFR binding: correctly rounded binary64 `exp`, `log`, `pow`, `sin` and `cos`, and binary32 `expf`, `logf` and `powf`. `from_decimal` gives rustc's literal rounding, subnormals rounded once. `excess` gives a value's distance from a binary64, in its ulps, at 256 to 1024 bits (the midpoint rows' side). The self-checks include an independent Decimal reference at bhava's own arguments. `--check` recomputes every class-C and class-T row whose function has a model, and counts the rest by function. MPFR has no signaling NaN, so `--check` applies IEEE 754-2019's rule itself: a row with an sNaN input wants a NaN |
| `rustsrc.py` | The spec's readers: modules by path, the library part of each file, a comment and literal lexer, and the 63 const items classified with their milestones and evaluated per tier (D1). Also every float literal (the literal check below), every `.clamp(` call and its literal pairs, the core constants with their values per tier, and the generated names (`BHV_` / `BHV64_`). From M0 part 2b also the inventories the surface-parity tool, the Rust-test ledger and the bench record need (every public item with its normalized signature, every unit, integration and doc test, every bench id, 2.1.0's bench runs). From M0 part 2c the text and time sites (below). Each reader of `rust-old/` is a spec fact (D17) that answers from `spec_facts.txt`. `SPEC_FACTS` freezes the spec's counts. Its self-test has 267 checks |
| `spec_facts.py` | The spec's facts (D17, below): the fact machinery (jivanu 2.0.2's `spec.py`, with domains, a codec exact for NaN and signed zero, a whole-record `--freeze`, a guard on every read of `rust-old/`, and a `--check` that runs the tools without `rust-old/`). Its self-test has 72 checks |
| `spec_facts.txt` | The record: 380 facts from 32 readers, one line a call. Written by `--freeze`, never edited. Once `rust-old/` is gone, it is the spec |
| `cr_verify.py` | The dense MPFR sweep of the correctly rounded primitives (ADR 010 Decision 5; below): sharira 2.1.1's, cut to bhava's eight functions. It covers the vendored binary64 `_bhv_km_cr_exp`, `_ln`, `_pow`, `_sin` and `_cos` (full, fast and accurate paths), the f64 tier's `_bhv64_cr_*`, and the binary32 `_bhv_cr_expf`, `_logf` and `_powf` with their narrowing and midpoint tie-break, on x86_64 ELF, aarch64 and PE. Every NaN result must be a quiet one, in every region (gated); NaN payloads that differ between targets are reported, not gated. glibc is compared through `libm_model.py`, reported and not gated. `--tamper <fn>` is its self-test and must exit 1 |
| `libm_model.py` | Class F (1) (below): 2.1.0's bits on x86_64 Linux, modelled with glibc's libm through ctypes on exact bit patterns (sharira 2.1.1's and jantu 2.0.1's). `--report` recomputes every class-C row with the call 2.1.0 makes, for the host's ifunc variant and the SSE2 one, and reports 2.1.0's calls, the midpoint arguments and the f64-tier rows with no 2.1.0 counterpart apart; then the exact lowerings and a hook check of gen.py's math model. `hooks`, `glibc_tier` and `as_2_1_0()` give gen.py's models glibc's transcendentals. `--lowerings` holds the spec's float-method calls to SITES_TEXT. The one file that binds glibc. Its self-test has 739 checks |
| `gen.py` | The generator: each module's input vectors, the accurate outputs in both tiers, and the generated files. It holds the Python models of Rust 1.100's exact operations, which its self-check holds to probe P1's checklist values and glibc's signaling-NaN pow (91 checks) |
| `midpoints32.tsv` | Probe P2's list of the binary32 midpoint arguments, with provenance comments (below). `gen.py` checks every column against MPFR on every run |
| `ucd/` | The Unicode 18.0.0 extracts (Rust 1.100's version; ADR 014 Text 1), jantu's method: 7 sections (White_Space, Alphabetic, Cased, Case_Ignorable, Nd, Nl, No), `SpecialCasing.txt` whole, and `UnicodeData.txt`'s 1,508 rows with a simple lowercase. Each keeps its source header and names its URL, line range and the whole source's sha256; `ucd/README.md` lists them. `.gitattributes` marks them `-text`: they are held byte for byte |
| `gen_ucd.py` | The Unicode table generator (ADR 014 Text 2), at M0 scope: verifies the extracts and builds the tables (below). It writes no `src/ucd.cyr` until M1b chooses the encoding. Its self-test has 239 checks |
| `text_ref.py` | The second, independent model of Rust 1.100's text (ADR 014 Text 3–5; below): the char predicates, `to_lowercase` with Final_Sigma, the trims, splits and patterns, `{:.N}`, `{:0N}`, the `{}` of floats and integers, and the UTF-8 decoder; `--sites` holds the spec's text and format facts to its hand-read tables |
| `rfc3339_ref.py` | chrono 0.4.45's `DateTime<Utc>` as 2.1.0 uses it (ADR 014 Time 1–4; below): the RFC 3339 writer and relaxed reader, the fields, `signed_duration_since` and `TimeDelta`; `--sites` holds the chrono, DateTime-operation and field facts to its tables |
| `json_ref.py` | serde_json 1.0.154's text as bhava 2.1.0 writes it (zmij 1.0.23's shortest float digits and layout, the string escapes, a derived struct's and a `serde_json::Value` map's member order), JavaScript's (Number::toString, JSON.stringify) of secureyeoman's widened binary32 values, and serde_json's approximate number reader with serde's `as f32` (ADR 011 Decisions 2, 3 and 8; ADR 009 row 31; below). `--xcheck` compares selah's recorded serde_json rows, never gating |
| `digests.txt` | One sha256 per golden file (D2), and a comment naming the MPFR release that wrote them. `--check` requires the corpus on disk and the regenerated corpus to match it, and the file to be exactly what `--digests` writes |

## Self-checks (every `gen.py` run)

1. `golden.py`'s codec (61 checks).
2. `mpfr_ref.py`'s binding, against exact ties, Annex F's specials, an independent Decimal reference, the sNaN token
   test and `excess`'s sides.
3. `rustsrc.py`'s readers against the spec's frozen facts (267 checks), answering from `spec_facts.txt` (D17).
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
6.7.18, x86_64, 2026-12-07). The scan program, sharira's P3 with bhava's names and powf added, is probe P2
(`scripts/probes/p2_midpoints.cyr`, one -D build per scan). Re-run from it on 2026-12-08, it printed the same rows. The
gate runs P2's windows around every row against MPFR, each window's hash holding every binary64 result there to
MPFR's, and each scan's own code on its domain cut to 4,096 arguments a row (-D P2_HEAD), on all three targets; the full
scans are not in the gate (port-parity.md §14.2):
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

## The dense sweep (`cr_verify.py`, M0 part 2b)

The golden corpus pins the primitives at a few thousand chosen arguments. `cr_verify.py` checks them bit for bit
against MPFR on 1.28–1.54·10⁶ arguments per binary64 function and 2.1–2.8·10⁵ per binary32 function, on x86_64 ELF,
aarch64 (qemu-aarch64) and x86_64 PE (wine), one target at a time. For each function it generates seeded arguments,
builds a Cyrius driver in `--work` (`build/cr-verify` by default; `cyrius build`, `--aarch64` and `--win`, any warning
failing the build), runs it on each target and compares every result word with MPFR:
- binary64: the vendored `_bhv_km_cr_exp`, `_ln`, `_pow`, `_sin` and `_cos` (the full result; the fast path wherever
  its rounding test passes; the accurate path forced on about 10⁵ arguments), and the f64 tier's `_bhv64_cr_*` names
  on every argument;
- binary32: `_bhv_cr_expf`, `_logf` and `_powf`, the binary64 each one narrows, the driver's midpoint test against the
  script's, and the target's plain narrowing (`f32_from`) against round to nearest even.

The arguments:
- kimiya 2.0.1's families, drawn with bhava's own seeds (8001–8402, a range no sibling's sweep uses);
- round-to-nearest worst cases from CORE-MATH's `src/binary64/<f>/<f>.wc` lists (MIT licence; Lefèvre's hard-to-round
  cases and BaCSeL runs; fetched 2026-12-07 from gitlab.inria.fr/core-math/core-math), 80 to 128 per function, run
  whole in `--quick` and through the accurate path too. Each run measures them again with MPFR (at 600 bits) and fails
  unless all lie within 2^-40 ulp of a binary64 midpoint, so a fast path whose rounding test never fails cannot pass;
- every library call site of the spec (ADR 010's table: 28 calls on 26 lines) over its range, the f32 tier's sites at
  both widths;
- the golden corpus's class-C rows, and `midpoints32.tsv`'s rows with their neighbours.

A seed draws the same arguments on every host: the generators' powers and logarithms are fixed binary64 polynomials
(`_exp2`, `_ln`, `_p10`), held to MPFR by a self-check. Only the near-midpoint screens read the host libm.

What fails the run (exit 1): a result that is not correctly rounded; a fast result that differs from the full one; a
disagreement in the midpoint test or the plain narrowing; a P2 row not as `midpoints32.tsv` says; a bit or a flag that
differs between targets; a listed worst case that is not within 2^-40 ulp; a signaling NaN result in any region (every
NaN result must be quiet: `_bhv64_cr_*`, `_bhv_cr_expf`, `_logf` and `_powf`, and since kimiya 2.0.2 also the
vendored `_bhv_km_cr_*` with their fast and accurate paths and the binary64 each binary32 function narrows; kimiya
2.0.1 returned a signaling argument as it was, so the sweep counted the vendored names' 252 a target and did not gate
them); a failing self-check. Reported, not gated:
- a NaN whose payload or sign differs between targets: `x + y` of a quiet and a signaling NaN, in pow's and powf's
  sNaN branch, keeps x86's first operand and aarch64's quieted second (7 pairs per region in `--quick`: pow's full,
  fast, accurate and f64-tier regions and powf, 35 in all);
- glibc's results on the special values, hard cases and worst cases (through `libm_model.call_bits`).

Results are read from the driver's result file, which ends in a trailer and must have its exact size, never from
wine's exit status or stdout. `--tamper <fn>` flips the last bit of one result per driver run, and the run must exit 1.
Exit 2 is a usage error, a missing runner, a missing or malformed input (MPFR, the golden corpus, `midpoints32.tsv`),
a run under `python3 -O` (which would drop the self-checks' asserts), or a build or run failure. port-parity.md §5 has
the numbers.

## Class F (1): `libm_model.py` (M0 part 2b)

2.1.0 runs on x86_64 Linux with its transcendentals in glibc, so its bits are the reference formula with glibc's
functions in place of the correctly rounded ones. `libm_model.py` calls those functions through ctypes on exact bit
patterns: a signaling NaN reaches glibc unquieted, and a NaN result keeps its sign and payload. Three things beyond
glibc's version decide the bits:
- **The build.** At opt-level ≥ 1, LLVM rewrites the decay's `2.0f64.powf(..)` (mood/types.rs:338) to glibc's `exp2`
  and folds `5.0f32.ln()` and `(1.0 + 5.0_f32).ln()` at compile time; at opt-level 0 they are `pow` and `logf` calls.
  The lowerings were read off LLVM 23.1.5's `opt -O3` and `llc -mcpu=x86-64` (at -O3 and -O0), on the intrinsic calls
  rustc emits for each site, written as IR by hand; no Rust was compiled or run.
- **glibc's ifunc variant.** glibc 2.44 picks FMA builds of its binary64 `exp`, `log`, `pow`, `sin` and `cos` when
  FMA and AVX2 are active, and SSE2 builds otherwise, and the two give different bits on some arguments. `--report`
  measures the host's variant, then SSE2 in a child run under `GLIBC_TUNABLES=glibc.cpu.hwcaps=-AVX2,-FMA,-FMA4`; a
  child whose glibc does not report the SSE2 variant fails the run (exit 2).
- **The call.** gen.py's `Tier` has `exp`, `log`, `pow`, `sin` and `cos` hooks. `as_2_1_0()` puts glibc's in their
  place and restores gen's own on exit, so a model run inside it gives 2.1.0's values. From M1a, a module's class-C
  rows are measured that way.

What it reports and checks:
- `--report` holds the corpus to `digests.txt`, then recomputes every class-C row with the call 2.1.0 makes and
  compares it with the reference by the harness's ulp rule, flips and NaN payloads apart. It reports three parts
  apart: 2.1.0's calls (the headline), the 18 binary32 midpoint arguments, and the f64 tier's rows with no 2.1.0
  counterpart (reference only). Then the exact lowerings (`ceilf`, `ceil`, `roundf`, `round`, and `fmod` with
  rem_euclid's add) on their class-A rows, and the hook check. A class-C row whose function is not one libm call stops
  the report.
- `--lowerings` holds the spec's calls of 47 float methods and every `%` (50 sites) to the frozen table SITES_TEXT,
  reading rustsrc's recorded fact `float_method_sites()`, so it runs without `rust-old/`. Each site's width was read
  by hand. Under `BHAVA_SPEC=check` it also scans `rust-old/src` afresh and holds it to SPEC_SHA256, the digest of the
  text the widths were read from, so any edit to the spec stops it until the widths are read again.
- **The hook check** runs gen.py's math model twice. With gen's own hooks it must write math.tsv exactly. Under
  `as_2_1_0()`, row by row: a row whose inputs are kept must carry the direct recomputation's bits; a row whose input
  changes must be a DOWNSTREAM function's (`f64::as_f32`), its new input one of the results the rerun's glibc hooks
  returned (each hook call is logged) and its output that function of it. A class-C row the rerun leaves at the
  reference where the direct recomputation differs is a bypass, model code calling MPFR instead of the tier's hook;
  KNOWN_BYPASS is empty, so a bypass stops the report. For the rerun `mpfr_ref._call` is also a tripwire: an MPFR
  transcendental called outside a hook is a bypass too, so one that feeds only a downstream row, or meets no row where
  glibc differs from MPFR, stops the report as well (M0 part 2b's review). The self-test makes each rule refuse on a
  model and a model libm of its own.

Exit 0 whatever it measures; 1 for a refusal (a missing, unlisted, stale or malformed corpus, an unmapped row, a model
that disagrees, the spec off SITES_TEXT or SPEC_SHA256, a failed self-test); 2 for a usage error, a host whose C
library is not glibc, or a failed child run. Class F is measured, never gated (plan §6.1). port-parity.md §6 has the
numbers.

## The spec's facts (D17): `spec_facts.py` and `spec_facts.txt` (M0 part 2b)

`rust-old/` goes after 3.0, and the tooling must outlive it. Every reader of `rustsrc.py` that reads `rust-old/` is a
**spec fact** (`@spec_facts.fact`), and its answers are kept in `spec_facts.txt`, one line a call:
`<reader>(<arguments>)<TAB><answer>`.
- An answer is a canonical Python literal: a dict in its order, a set sorted, a float by `repr` or, for a NaN or an
  infinity, `f64(0x<bits>)`. It is data (names, numbers, attributes, normalized signatures, test and bench names,
  2.1.0's bench numbers, a constant's initializer as its exact text), never a file's text.
- Each fact declares its domain, so `--freeze` records every call the tools will ask, those of the surface-parity tool,
  the Rust-test ledger and the bench record included (port plan §6.2, §9).
- The readers that only transform an answer run live on the record: classification, constant values, the literal
  check, clamp pairs, reachability, doc-test names and the inventories.
- **Only a fact reads `rust-old/`.** Every read goes through `spec_facts.need_text`, which without `rust-old/` raises
  `SpecTextError` naming the tool line that asked. The exceptions are `libm_model.py --lowerings`,
  `text_ref.py --sites` and `rfc3339_ref.py --sites` under `BHAVA_SPEC=check`, which digest `rust-old/src` for
  SPEC_SHA256, behind the same guard.

**`BHAVA_SPEC`:** unset (the default), a fact answers from the record, and a call the record does not hold raises;
this is the only mode that runs once `rust-old/` is gone. `check` reads `rust-old/` and requires the record's answer.
Any other value is refused. Only `--freeze` writes the record, whole. `BHAVA_SPEC_TRACE=<file>` logs every call a
process asks.

**`--check`** (while `rust-old/` exists) checks four things:
1. every fact equals a fresh reading of `rust-old/`: DIFFERS, MISSING and STALE are reported;
2. the record's bytes are exactly what `--freeze` writes;
3. each tool runs from the record in a view of the tree without `rust-old/`, to its end, asking only recorded facts:
   `gen.py --check`, `rustsrc.py --self-test`, `rustsrc.py --report`, `libm_model.py --report`,
   `libm_model.py --lowerings` (the libm_model tools need the corpus written and glibc), and from M0 part 2c
   `gen_ucd.py --check`, `text_ref.py --sites` and `rfc3339_ref.py --sites`;
4. `BHAVA_SPEC=check` `libm_model.py --lowerings`, `text_ref.py --sites` and `rfc3339_ref.py --sites` run in the tree
   itself, holding `rust-old/src` to SPEC_SHA256, which no fact records (their tables were read off that text by
   hand).

It exits 0 with no difference, 1 with any, and 2 without `rust-old/` or the record; `--check` and `--freeze` act only
on the tree they are in. A tool written later (the surface-parity tool, the Rust-test ledger) asks only facts and joins
TOOLS. port-parity.md §7 has the numbers.

## The f64 tier's generator (`scripts/gen_f64.py`, M0 part 2b)

`gen_f64.py` writes the f64 tier (3.1.0, `bhv64_*`) from the hand-written f32 tier, mechanically (ADR 012 Decisions
3–6). It is sharira 2.1.1's script (jantu's before it) with bhava's names; its module docstring has the rule table.
- A `# f32`-marked `fn …(…): i64 {` becomes `fn …(…): f64 {`; `: f32`, `*f32`, `f32[N]` and `sizeof(f32)` become the
  f64 forms; `f32_from(<decimal>)` becomes the decimal; `_bhv_cr_expf` / `_logf` / `_powf` become `_bhv64_cr_exp` /
  `_log` / `_pow`; every `bhv_` / `_bhv_` / `Bhv` name becomes its `bhv64_` / `_bhv64_` / `Bhv64` twin, the shims
  `_bhv_widen` / `_bhv_narrow` their identities; a float constant `BHV_<NAME>` becomes `BHV64_<NAME>`.
- Kept as they are: every other `BHV_*`, every `_bhv64_` / `BHV64_` name (the f64 islands'), every name a shared file
  defines with no twin, and every string literal (text is byte for byte).
- Never transformed: the shared files (`crmath_data.cyr`, `crmath.cyr`, `crf32.cyr`, `mathx.cyr` and `constants.cyr`
  today; `time`, `ucd`, `text`, `fmtf`, `error`, `logging`, `json` and `owned` as they land), `src/main.cyr`, every
  `src/<module>_data.cyr`, and every `src/<module>_shared.cyr`, a module's precision-free part (its enums, their codecs
  and names, its integer constants). A tier module, its `_shared.cyr` and its `_data.cyr` must each be listed in some
  `[lib…]` bundle of `cyrius.cyml`.
- A tier module's `tests/<module>.tcyr`, `.bcyr` and `.fcyr` go to `tests/f64/`, their includes of tier modules
  pointed at the twins. The parity harness and `tests/bhava.*` are not transformed.

**Every mode refuses**, as `<file>:<line>: <what>`:
- a closure literal (`|x| x * k`, `|| 42`): a captured float is untyped in its body (probe P0-11.01);
- what the transform cannot carry: `f32_to` and the other `f32_*` builtins, `load32` / `store32`, a hex literal, a
  non-literal `f32_from`, an exponent literal, an f32 const, a stray `# f32` marker, a `#assert`;
- the text: a CR, non-ASCII code (a byte-order mark included), a line whose twin would pass cyrius lint's 120
  characters (each rename adds 2), a comment that pairs the precisions (the twin's would read `f64 and f64`; write
  binary32 and binary64): the two words joined by and, or, to, into, vs, versus, `&` or an arrow (`-`, `=` or `~`
  repeated with `<` before, `>` after or both: `->`, `-->`, `<-`, `<->`, `=>`, `==>`, `<=>`, `~>`; or one character of
  Unicode's Arrows block or its long arrows, U+2190–U+21FF and U+27F0–U+27FF: `→`, `⇒`, `↦`, `⟶`), with an article
  (a, an, the) or none on either side, or by a hyphenated `-to-`, `-and-`, `-or-` or `-vs-` (`f32 and f64`, `an f32
  into an f64`, `f64 to the f32`, `f32-to-f64`),
  in either order, each word in a code span or not and with a possessive or not (`` `f32` and `f64` ``, `the f32's
  bits and the f64's`), and Rust's cast `as f32` inside a comment's code span, each span tested
  alone, a double-backtick span too (a citation of the spec, the same in both tiers, or this tier's arithmetic in
  Rust's notation, the twin's `as f64`: the transform cannot tell them apart, so name the shim, `_bhv_narrow`, or
  write the formula in prose; prose between two spans, "`r` as f32 bits; `x`", is no span). Both comment rules read a
  paragraph of full-line comments (ended by code, a blank `#` or a directive such as `#must_use`) as one text, so a
  span or a pairing wrapped across lines is seen; a comment after code is read alone. In a comment the word `f32`
  becomes `f64` except in a path or a file name;
- vendored and crf32.cyr internals, a shared name the transform keeps that holds or takes f32 (a fn returning `*f32`
  included), and jantu's and sharira's names (their renaming is M10's);
- stdlib transcendentals and `f64_min` / `f64_max` / `f64_round`;
- in a tier module, a `const` (a twin would declare it again, a compile error), an `enum` (D4: defined once), a
  `#define`, or any module-level name both tiers would define; a module that no bundle lists.

**The type-aware check** types each expression as cyrius 6.7.18 does (measured: port-parity.md §8 and §9) and refuses
what the compiler compiles with no warning or the twin would get wrong:
- a bare literal right of an f32 operator, an integer literal right of an f64 one, a float literal left of an f32
  operand, an integer literal left of any float;
- an f32 and an f64, an integer and a float, or a pointer and a float (`x < q`, its deref forgotten: q's low 32 bits
  read as a binary32, P0F-01.22), in one operator; a float deref `*p` as an operand;
- an `# f32` fn's bits as an operand or bound untyped, and a builtin's result as a comparison's whole left operand;
- an f32 expression into an f64 slot or the reverse, and wrong-typed returns; a chain of float literals into an f32
  slot, which the compiler computes in binary64 and rounds once where Rust's f32 arithmetic rounds each operation
  (`var y: f32 = 0.1 * 0.1` is 0x3C23D70A, Rust's 0x3C23D70B: P0F-07.89-.91; write `f32_from(0.1) * f32_from(0.1)`,
  P0F-07.92), or returned as f32 bits (its binary64's word: P0F-08.13); and one beside an f32 in parentheses or as a
  const (`x < (1.0 / 3.0)` is 1 for x = 0.5: P0F-01.23-.24, .28), an f64 to the check; a const given a float const's
  name, negated or not, is that float (`x < B` on `const B = A;`, A = 0.5, is 0 for x = 0.25, where Rust's is 1:
  P0F-01.26-.27);
- an integer into a float slot (a variable, field, element, parameter, struct literal's field or return), which keeps
  its bits (P0F-07, P0F-08): an i64 name, an integer local or global, an integer chain, a chain led by a parenthesized
  integer chain or 0 or 1 (`(n - m) / 2`, `(n > 0) + (m > 0)`: P0F-07.81-.83, .85), `~n` (P0F-07.84), `(7)`, `-K`,
  any literal (0 and a magnitude of 2^52 or more included), `f64_sqrt(4)`, a known fn's integer result or a load's
  (P0-12.07-.09: `var k: f32 = _bhv_to_u32(x);`, `f64_sqrt(bhv_n())`), an element or deref of a `*i64` or an `i64[N]`
  (P0F-07.73-.74), and a comparison's, `&&`'s, `||`'s or `!`'s 0 or 1 (P0F-07.75); each in parentheses or negated
  too (`(n & 1)`, `(n > 0)`, `-(n > 0)`, `(!n)`: P0F-07.77-.80); and a pointer, a `: *T` fn's result or a pointer
  variable, which keeps the address's bits (`var e: f64 = f(p);`: P0F-07.88); an untyped parameter is an integer, as
  the compiler takes it (P0F-01.20, P0F-05.20, P0F-07.68-.69), so one beside a float or into a float slot is refused
  by name (declare its type), and so is an untyped global given an integer literal or an integer chain of literals and
  integer names (`var bhv_g = -7;`, `= 3 + 4;`, `= BHV_K;`: `x < bhv_g` is 0 for x = 0.5 and `3 + 4`, P0F-01.21),
  and a const given such a chain; an untyped global given a typed f32's or f64's bare name keeps that type
  (P0F-09.17-.18). A parenthesized integer chain or 0 or 1, `~n` and `!n` are integers as an operator's operand too
  (`x * (n - 1)`);
- a deref of a parenthesized address is its address's element in every slot rule (`*(q + 1) = n` through a `*f32`
  keeps n's bits: P0F-07.86); a typed pointer stepped by + or −, on either side of a sum or left of a difference,
  stays typed (`*(1 + q)` stores q[1]'s 4 bytes: P0F-10.28); a `: *T` fn's result is its typed pointer, so
  `*f(p) = x` and `*(f(p) + 1) = x` store the element's 4 bytes (P0F-10.29-.30) and `*(f(p) + 1) = n` keeps n's low
  32 bits (P0F-07.87);
- a float stored through an address with no pointer type (`*v = x` or `*v += x`, where no typed pointer stands in the
  address and one of its top-level operands, parentheses stripped, is an untyped parameter, local or global, an
  integer, or an untyped or integer field: `*v`, `*(v)`, `*t.p`, `*(v + 4)`, `*((p) + 4)` and `*(4 + p)` on `var p =
  alloc(16);` or on a pointer's untyped copy (`var p = q;`, `var p = f(p0);` of a `: *f32` fn), `*g` on `var bhv_g =
  alloc(16);`, `*(bhv_base() + 4)` on a known fn's `: i64` result, `*(q | 0)`): the store writes 8 bytes, so an f32
  overwrites the f32 after it (P0F-10.10-.15, .19-.20, .22-.23, .32; declare `v: *f32`); an f64 stored so writes its
  own 8 bytes (P0F-10.16), refused for the convention;
- a float stored through an integer pointer or into an integer array (`*v = x`, `v[i] = x`, `*(v + 1) = x`, v a
  `*i64`, `*u32`, `*u8`, `i64[N]` or `u8[N]`): the store takes the element type, so through a `*i64` an f32 writes 8
  bytes and zeroes the f32 after it (P0F-10.17-.18, .21) and through a `*u8` its low byte (P0F-10.25); the widths that
  write a float's own bytes (an f32 through a `*u32`, P0F-10.24; an f64 through a `*i64`, P0F-10.27) are refused for
  the convention;
- a float passed to store8, store16 or store64, which write their own width: store64 writes an f32's 8-byte word and
  zeroes the f32 after it (P0F-10.26); a shared file may pass an f64 to store64 and an f32 to store32, and an f64
  passed to store32 there is refused (it writes the f64's low 32 bits: P0F-10.31);
- a bit operation or `%` on a float; a float tested for truth (an `if`, `while` or `for` condition, `!x`, an operand
  of `&&` or `||`, chains included); a float bound untyped where the compiler makes the variable an integer that holds
  the float's word (a literal, a chain of float literals, an expression: `var bhv_g = 1.0 / 3.0;` gives an f32 slot
  0x55555555, P0F-09.16; and a global's copy of a float const, a literal's or a chain's, P0F-09.19-.20, where a
  local's copy is an f64).

It cannot see a literal byte size (`n * 4`, `alloc(n * 4)`, a raw `var buf[N]` reached through a `*f32`), an unmarked
fn's float result, a known fn's integer result as an operator's operand (`x < bhv_n()`: only a slot types it), an
operand it cannot type leading a chain, a lib/ fn's float result, a store through an address whose words it cannot type
(`*(alloc(16) + 4) = x`; `*(a + 1) = x` or `= n` on a local `f32[N]`), an address typed as a pointer's element that is
none (`*(1 - q)`, `*(q - p)` on two typed pointers, `*(q * 2)`: unmeasured), a const given a chain that holds a float
const's name (`const B = A * 2.0;`, `= A + C;`, `= -(A);`: unmeasured), a pointer stepped inside an operator's
operand (`x < q + 1`), an `f32[N]` array's name with its subscript forgotten (`x < a`, `var e: f32 = a`, which read
the word at the array), comment prose that means binary32 in both tiers by the word f32, a pairing of the precisions
worded otherwise (`f32, not f64`, `in f64, then rounded to f32`, `into f64 from f32`) or joined by an operator that is
no arrow (`f32 >> f64`, `f32 + f64`), a span or a pairing that runs from a comment after code into the next line's, and
in a shared file an f64's word passed to store32 (`store32(p, load64(&d))`), an integer field of a float's bits
(`(load64(&x) >> 52) & 0x7FF`), a word fn's integer key
(`_bhv_total_key`), a word fn with an integer return beside its bit return, and a copy of a bit local made in a loop
before the local is given an integer (each binding is judged once, in source order), each of which reads as a bit idiom:
review those by hand.

**The hand-written shared files** (`mathx.cyr`, `crf32.cyr`, `main.cyr`, each `_shared.cyr`; not the generated or
vendored `constants.cyr`, `crmath*.cyr`, `_data.cyr` files, nor M1b's `fmtf.cyr` and `ucd.cyr`) are never transformed,
but every mode but `--file` holds them to the type-aware check and the closure rule. Three forms are accepted there: a
value bound untyped in a fn (a module-level global given a float untyped is refused, as in a tier module), a float's
address into `load*` / `store*`, and a bit idiom into a float slot or returned as f32 bits. A bit idiom is a hex literal
given whole; f32_from's result or a load of a float's address (`&x` of an f32 or f64, or an address led by a float
pointer or array: `load64(&x)`, `load32(p)`); a call of a word fn; a chain whose last top-level operator is a bit
operator or a shift and that holds one of these calls or a bit local (`load32(&x) & 0x7FFFFFFF`); or a bit local. A hex
literal inside a chain is no float's bits, as a mask (`n & 0xFFFF_FFFF`) or spliced in by `|` or `^` (`n | 0x1`). Found
per file, to a fixpoint: a bit local is an untyped local every binding of which (`var b = …;`, `b = …;`, `b &= m`) is a
bit idiom, each binding judged once in source order (`b += 1`, the other arithmetic compounds and `&b` end one); a bit
parameter is an untyped parameter every call of its fn in the file gives a bit idiom
(`_bhv_round_core(load64(&x), 52, 11)`'s b), none when the fn's address is taken or another file the check reads (a tier
module, a test file, another shared file) names it; a word fn returns only bit idioms, or at least one that is no lone
hex literal (`_bhv_f32_pick`). Refused there as in a tier module, as a dropped `f64_from` or `_bhv_of_int` reads: a
declared integer, an untyped parameter that is no bit parameter, an integer field, a decimal literal, a call of any fn
but a word fn (a bit count given `load64(&x)`, a count whose only bit return is a hex sentinel), a load of any other
address (`load64(p + 8)` through a `*i64`, `load64(&n)`, an untyped pointer's `load32(q + 4 * k)`), an f64 passed to
store32, a chain on no float's bits (`(n >> 1) | (n & 1)`, `n & 0xFFFF_FFFF`, `n | 0x1`, `1 << sh`), and a bit local
later given an integer (`b = n;`) or whose address is taken (`store64(&b, n)`, a read `load64(&b)` too) (port-parity.md
§14.10).

**The modes:**
- `--check`: the conventions; every twin that exists byte-identical to a fresh transform (a module's twins all or
  none); every file under `src/f64/` and `tests/f64/` with a source; a twin required only for the modules in
  `TWINS_REQUIRED`, empty until ADR 012 Decision 3 is decided; the shared files' pairs (each float constant's
  `BHV64_` twin, mathx.cyr's shims and their identities, each `_bhv_cr_*f`'s `_bhv64_cr_*`).
- `--build`: three programs in `build/gen-f64/`, compiled with `cyrius build`, each with no warning: `[lib]` with the
  self-test's sample module (the f32 tier); `[lib]` with every tier module replaced by a fresh twin, and the sample's
  twin (the f64 tier); and both (`[lib.dual]`). It compiles fresh transforms, never `src/f64/`, so it runs the same
  before and after any twin is committed. A tier module that only a bridge bundle takes is listed, not compiled (M10).
- `--self-test`: the sample module against its expected f64 text and that text's fixpoint, each refused form's exact
  refusals and each accepted form's none (as a module, a suite and a shared file), `--file`'s header, the shared names
  of this checkout, doctored shared files, `--check`, write and `--file` steps on a scratch tree
  (`build/gen-f64/selftest/`, removed afterwards), the last run from another directory, and a 24-deep integer chain
  in a global's initializer and three statements, checked within 4,000 calls of `Typer.primary` and 2 s (each
  parenthesized group is typed once, so the calls grow linearly with the nesting: 1,154 calls).
- Write mode writes only the twins whose bytes differ, with LF line ends, and never deletes.
- `--file IN OUT` (jantu's) transforms one file, for probe P11. A relative IN or OUT is taken from the root, not the
  working directory. The twin's two-line header names OUT's basename and IN's path from the root; a header line past
  cyrius lint's 120 is refused, and so is an OUT that is its IN.

Exit 0 ok; 1 a failed check, a self-test mismatch, a warning or a `--file` header past 120; 2 a usage error (a `--file`
OUT that is its IN among them), an unreadable root, manifest or file, a file that cannot be written, or a compile that
fails or times out. `UPSTREAM(L11)`: the script, `src/f64/` and
`tests/f64/` retire once generics take `f32`, fns return `: f32` and a constant can be chosen by the type argument,
all at the pin. port-parity.md §8 has the numbers.

## The text and time oracles (M0 part 2c)

Most of bhava's risk is text and time (port plan §2). ADR 014 decides the forms; these three tools are the reference
M1b's `ucd.cyr`, `text.cyr` and `time.cyr` are checked against. Each answers from the spec's facts only, runs without
`rust-old/` (`spec_facts.py --check` runs it so), and reads Rust 1.100.0's and chrono 0.4.45's behavior off their source
text, cited line by line in its docstring: nothing is built or run (ADR 008). port-parity.md §10–§12 has the numbers.

**The Unicode version.** Rust 1.100's `char` and `str` methods are Unicode **18.0.0**: `core::char::UNICODE_VERSION`
is `(18, 0, 0)` at the tag `1.100.0`. `gen_ucd.py` ties it to the spec through the fact `rustsrc.cargo_toml()`
(`rust-version = "1.100"`, RUST_UNICODE) and refuses an MSRV it does not name. None of this section's three tools
reads the stdlib's `lib/unicode` (17.0.0); `gen_ucd.py` and `text_ref.py` never read Python's `unicodedata` (16.0.0
here), and `rfc3339_ref.py`'s self-test reads it only to check that its six non-ASCII test digits are Nd. Probe P5
holds `lib/unicode` to `text_ref.py` (`port-parity.md` §14.12), and probe P7's reference takes its category row from
`unicodedata` (§14.14).

**`gen_ucd.py`** reads `ucd/`'s nine extracts and refuses (a difference, exit 1) any whose bytes, provenance lines,
counts or `# Total code points` line are not the recorded ones; every extract's sha256 is pinned, and `ucd/README.md`
is checked against them. It builds, encoding-free:
- White_Space, Alphabetic, N (Nd ∪ Nl ∪ No) and its parts, Cased, Case_Ignorable as merged ranges (1,564 in the five
  tables M1b emits);
- the lowercase map (1,508 entries) by Rust 1.100's table generator's rule (`unicode-table-generator/src/main.rs`):
  field 13 where it differs from the code point, then an unconditional `SpecialCasing.txt` row in its place only when
  the row's lowercase is not the code point itself; conditional rows skipped.

Eight assertions hold the data to what ADR 014 and Rust's code assume: U+0130 → `0069 0307` the only lowercase longer
than one code point; Final_Sigma the only language-free condition; every other unconditional row equal to field 13
(the case where the two readings of the rule would differ is named); the ASCII facts; Rust's fast paths (through
U+00A9, U+00B1, U+0084, and to_lower's Latin-1 rule) consistent with the tables; Cased defined as Lowercase ∪ Uppercase
∪ Lt, as Rust's `is_cased` computes it; no surrogate or value past U+10FFFF; Σ's two lowercases. Reported, never gating
(ADR 008): Rust 1.100's own table header counts, selah's recorded `is_alphanumeric` (858 ranges) and bijli's 25
White_Space values, each read at its pinned tag (`SIBLING_TAGS`: selah 1.0.2, bijli 2.0.1; from M0 part 3a).
`--stats` gives the sizes M1b's encoding choice needs (ADR 014 Consequences: i64 arrays count as static data, string
literals do not). `--write` and `src/ucd.cyr` land at M1b.

**`text_ref.py`** is the second model (ADR 014 Text 5): it parses the same extracts with its own reader into per-code-
point sets, never through `gen_ucd.py`. It transcribes, with their fast paths: the six char predicates;
`char::to_lowercase` and `str::to_lowercase` (convert_while_ascii's chunks, then map_uppercase_sigma: skip every
case-ignorable code point, then ask whether the next is cased, in both directions over the original text);
`split_whitespace`, the trims, `lines`, `char_indices` and the pattern searchers (a char, a `[char; N]`, a `&str`, a
closure); `{:.N}` (`fixed`: to_exact_fixed_str and dragon's format_exact), `{:0N}` (`pad_int`), the `{}` of a float
(`display(x, width)`: to_shortest_str and dragon's format_shortest; the width is required, since an f32's digits differ
at 64) and of an integer (`int_display`); and the UTF-8 decoder (`utf8_next`, one Utf8Chunks step: a code point, or −1
and the maximal subpart's length; `from_utf8`, `from_utf8_lossy`, `utf8_error`).
- `--sites` holds `rustsrc.text_method_sites()` and `str_pattern_sites()` (79 sites, 44 on text) and
  `format_placeholders()` (74 placeholders, 21 numeric) to TEXT_SITES and FORMAT_SITES, each row's receiver or argument
  type read by hand off `rust-old/src`, and requires each text row's model to exist; under `BHAVA_SPEC=check` it holds
  `rust-old/src` to SPEC_SHA256.
- `--agree` is probe P5's Python half: for every scalar value, the six predicates and the lowercase of both models.
  Probe P5's M0 half, `scripts/probes/p5_stdlib.py`, imports this model too (never `gen_ucd.py`) to hold the stdlib's
  `lib/unicode` to it (`port-parity.md` §14.12). `json_ref.py`'s self-test (dragon's digits) and probe P7's reference
  (`scripts/probes/p7_cost.py`, its `unicode_to_lower` row) import it as well.
- The default self-test (806,576 checks, one process) samples the exhaustive sweeps; `--full` (22.4 million checks)
  runs them on at most min(8, half the CPUs this process may use) workers, for the record.

**`rfc3339_ref.py`** models chrono 0.4.45's `DateTime<Utc>` (ADR 014 Time 1–4) on `(secs, nanos)`, nanos in
[0, 2·10⁹) and 10⁹ or more only at a second :59: Hinnant's civil dates; the writer (`write_rfc3339` with AutoSi and
`Z`, any year); the relaxed reader item by item (chrono's scan helpers, Parsed's setters and builders, the offset's
UTC range check selah leaves out), returning chrono's `ParseErrorKind` in chrono's check order with its Display text;
the fields; `sub` (`signed_duration_since` with the leap-second rule, refusing in chrono's order) and `TimeDelta`'s
`num_*`. White_Space comes from `ucd/WhiteSpace-18.0.0.txt`. `--sites` holds `rustsrc.chrono_sites()` (33),
`datetime_ops()` (4) and `datetime_fields()` (6) to CHRONO_SITES, DATETIME_OPS and DATETIME_FIELDS. `--xcheck` compares
selah 1.0.2's 1,169 recorded rows (chrono's own output from selah's Rust oracle), reported, never gating: from M0 part
3a a differing row is printed and the exit status stays 0; only a row it cannot model, or a failed self-test, exits 1.

## The JSON oracle: `json_ref.py` (M0 part 3b)

`json_ref.py` is the reference M1b's `fmtf.cyr` (the shortest-digit writer) and `json.cyr` (the readers) are checked
against, and probe P4's reference (`scripts/probes/p4_json.py`) builds its texts and documents with it. It reads no
spec, so it is no spec fact (D17): the versions are the ones `rust-old/Cargo.lock` locks, serde_json 1.0.154 (its float
text zmij 1.0.23's) and serde_core 1.0.229, read as text from the cargo registry and cited line by line in its
docstring. Nothing is built or run (ADR 008); the standard library, and MPFR for the self-test's read-backs.

- **Float text** (`f32_text`, `f64_text`): the shortest digits that read back at the value's width, the nearest of
  them, an exact tie to the even digit (`shortest`, exact on Python integers), in zmij's layout: positional while the
  first digit's exponent is in −6..=12 (f32) or −5..=15 (f64), `.0` on an integer, otherwise `d[.ddd]e±k` unpadded;
  `null` for a NaN or ±∞. Rust's `{}` (text_ref.display) has the same digits but takes a tie up: 2^-12 is
  `0.00024414062` here, `0.00024414063` there.
- **Strings and members** (`serde_string`, `js_string`, `serde_struct`, `value_object`): serde_json's ESCAPE table and
  ECMA-262's QuoteJSONString, the same text for any Rust string; a struct's fields in declaration order, a `Value`
  map's by name (BTreeMap) or as given (`preserve_order`).
- **JavaScript** (`js_number`, `js_json_number`, `widen`): Number::toString of a binary64 (the same digits, laid out on
  n: positional for −6 < n ≤ 21, `e+` / `e-` otherwise, `0` for ±0) and JSON.stringify's `null`: secureyeoman's form 2.
- **The reader** (`serde_number`, `serde_f32`, `serde_f64`): serde_json's default number parse (`float_roundtrip` off,
  as 2.1.0 builds it), the u64 significand and one multiply or divide by POW10 in IEEE binary64, transcribed with its
  overflow and error paths, then serde's `as f32`. It reads `7.038531e-26` right (serde_json's own test_roundtrip_f32),
  where the nearest binary64 narrowed once does not (port-parity.md §14.11).

The self-test (82,739 checks, about 2.3 s) holds the model to zmij's and serde_json's own test vectors, ECMA-262's
layouts, text_ref's dragon digits on 26,092 values (2,147 at the layout boundaries, 23,935 drawn by splitmix64 and 10
named; a row may differ only on an exact tie taken down to the even digit: 27 of the 48 ties met), MPFR's read-back of
every text, Python's `json.dumps` over every scalar value, serde_json's number-parse tests and the texts ADR 011 and
ADR 009 row 31 name. `--xcheck` reads selah 1.0.2's `tests/golden/fmtf.tsv` at its tag (sha256 `9a10e19d…`, the same at
1.0.0–1.0.2), as `rfc3339_ref.py --xcheck` reads selah's chrono rows, and compares its 5,418 `f32::to_json` and 6,612
`f64::to_json` rows: all 12,030 agree at this writing. A differing row is printed and counted, never gated; selah absent
or at another file is "unverified". Exit codes: 0 passed or compared; 1 a failed self-test or a row it cannot read; 2 a
usage error.
