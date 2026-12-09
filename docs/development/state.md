# bhava — Current State

> Refreshed every milestone part. `CLAUDE.md` is preferences/process/procedures (durable); this file is **state**
> (volatile).

## Version

**2.1.0** in `VERSION`, which stays at 2.1.0 until the port's release milestone (M11) sets 3.0.0. The Rust crate
2.1.0 (tag `2.1.0`, `de03300`) is the last Rust release, and the functional spec for the port.

## Port progress

The plan of record is [`bhava-port-plan.md`](bhava-port-plan.md), with decisions D1–D19 accepted 2026-12-05
([ADR 008](../adr/008-cyrius-port-rust-spec-accuracy-reference.md)): two precision tiers, f32 first; consumers first
(traits at M2 for agnosai); the bridges last.

| Milestone | Status |
|---|---|
| M0 part 1: steps 0–3 (freeze checks, scaffold, repairs, ADR 008, manifest), the §10 ledger re-checked | done 2026-12-07 |
| M0 part 2a: P1, the oracle core (golden, mpfr_ref, rustsrc, gen), the math layer, constants, the parity harness, ADRs 009–014 | done 2026-12-07 |
| M0 part 2b: `cr_verify.py`, `libm_model.py` (class F), `spec_facts.py` (D17), `gen_f64.py` | done 2026-12-07 |
| M0 part 2c: the text and time oracles (the UCD 18.0.0 extracts, `gen_ucd.py`, `text_ref.py`, `rfc3339_ref.py`) | done 2026-12-07 |
| M0 part 3a: step 8 (`scripts/gates.sh`, CI running it whole) | done 2026-12-07 |
| M0 part 3b: step 9 (probes P0 and P2–P12) | bite 1 (P0, P2, P8, P11, the probe harness) done 2026-12-08; bites 2–3 next |
| M0 part 3c: step 10 (the upstream drafts and their ledger) | — |
| M1a–M11 (3.0.0, f32 tier), M12 (3.1.0, f64 tier) | — |

**M0 part 3b, bite 1, 2026-12-08** (every measurement: [`port-parity.md`](port-parity.md) §14):
- **P0, the language facts.** `scripts/probes/p0_lang.cyr` (64 compile facts, 88 lines) pins CLAUDE.md's toolchain
  facts: typed pointer steps, array reserves, attribute placement, `#inline`'s limits, duplicates (the first struct
  wins), `Result` payloads, closures over floats, the f32 slot's whole word. `p0_forms.cyr` (77 facts, 188 lines)
  re-measures port-parity §9's mixed-precision forms and the operator levels, and every way an integer reaches a float
  slot. Run facts run their variants on all three targets.
- **P2**, `p2_midpoints.cyr`: the midpoint scan behind `midpoints32.tsv`, its 34 windows held to MPFR at every argument
  through hashes, the full scans' own code run on a cut table; the full scans, re-run, reproduce the file.
- **P8**, `p8_targets.cyr` (100 lines on ELF and aarch64, 92 on PE): PE's 100 ns clock, case-insensitive getenv with
  its 4,096-byte limit, sharing violations (−13) on an open file's rename, no directory sync; alloc never aborts.
- **P11**, `p11_curves.cyr`: `gen_f64.py --file` on a curves.rs transcription; both tiers in one program, 875 lines
  held to MPFR on all three targets.
- **The harness**, `scripts/probes/run.sh`: compile facts (`refuse`, `warn`, `clean`, `run`, and a `facts` count),
  their pairing and per-target warnings, twins, probe-file rules (includes, directives, forged diagnostics, reference
  spellings), every probe in `PROBES`, every run under `env -i` with six fixed variables, one run per checkout.
  `gates.sh` writes the twins before its lint loop and clears every `CYRIUS_*` knob. `gen_f64.py --file` takes paths
  from the root, writes a two-line header within lint's width, and refuses an OUT that is its IN.
- **Seven rounds of adversarial verification** (a fixer per probe, an independent re-verifier, and from the fourth a
  verifier of the harness): what they measured corrected CLAUDE.md — integers into float slots (only a bare nonzero
  literal under 2^52 in magnitude, or a const, warns; everything else keeps its bits silently), `f32_from(n)` reads an
  integer's bits (`_bhv_of_int(n)` converts), the operator levels against Rust's, duplicates, `#inline`, `Result`
  payloads of any size, the hex threshold.
- **Toolchain:** chrono joined `[deps] stdlib` for `clock_epoch_ns()` (ADR 014, Time 5), ahead of `time.cyr`.
- **Open:**
  - `gen_f64.py` accepts closures, an integer into a float slot in most forms, and untyped integer parameters, and its
    comment rule rewrites the bare word `f32` in prose (CLAUDE.md names each; port-parity §9);
  - the PE pins were recorded on wine 11.23; CI's apt wine has run none (its first run decides);
  - upstream candidates for part 3c: cyrius's struct-redefinition check ignores an 8-byte field's kind; PE's sharing
    violations and patra's directory sync on PE; `#deprecated` / `#assert` print their string raw.
- **Checks:** `bash scripts/gates.sh` exit 0 (145 s; the probes on three targets 41 s) and `--ci` exit 0 (118 s);
  `bash scripts/probes/run.sh`: 6 probes on 3 targets, 22 checks, all ok; `gen_f64.py --self-test` (9 `--file` steps).

**M0 part 3a, 2026-12-07** (every measurement: [`port-parity.md`](port-parity.md) §13):
- **`scripts/gates.sh`**, sharira's gate adapted to bhava's tooling, in seven sections: the lock, the reference, the
  build and bundle, the corpus on ELF, `--bounds`, PE and aarch64 (each log equal to ELF's), bench, fuzz, coverage,
  the per-file fmt / lint / doc loops (lint and doc read by exit status, L17), vet and audit, the probes on three
  targets, the bookkeeping. 107 s on this host. What has not landed SKIPs with its milestone; surface parity and the
  Rust-test ledger become required at M1a's first public fn. Every step's log is kept in `build/gates/steps/`.
- **CI runs it whole** (`.github/workflows/ci.yml`): Python 3.14, MPFR, qemu-user, wine through binfmt, and kimiya
  2.0.1, selah 1.0.2 and bijli 2.0.1 fetched at their tags, each held to its recorded commit; the logs are uploaded
  on failure. CI is the gate, not a subset (plan §11). `--ci` is a fallback for a host without qemu or wine.
- **Three rounds of fault injection** (port-parity.md §13) found and fixed: a `lib/` edit passed (the first build
  re-vendored `lib/`: the lock is now checked first and the run stops there); an empty fuzz run passed; the PE rerun
  missed a truncation in an earlier suite; suites and hygiene files outside flat globs; one shared step log;
  `rfc3339_ref.py --xcheck` gated on Rust's recorded output against ADR 014 (now counted, never gating); a plain
  directory passed as a verified sibling; `gen_ucd.py`'s self-test ran git in the caller's environment (an inherited
  `GIT_DIR` committed into another repository); a moved sibling tag would pass (every sibling file is now pinned by
  sha256, CI checks each tag's commit); a stale generated file was repaired in place, so a second run passed (it is now
  named and left stale).
- **Tools:** `spec_facts.py --tools` (the record's form and TOOLS from the record, `rust-old/` present or not: the
  gate's branch once `rust-old/` is gone, proposal (d)); `gen_ucd.py`, `rfc3339_ref.py` and `vendor_crmath.py` read
  their siblings at `refs/tags/` with a scrubbed git environment and pinned files; `scripts/probes/run.sh --targets`.
- **Docs:** the plan (step 8 landed, proposal (d), §13), CLAUDE.md's and CONTRIBUTING.md's gate paragraphs, the
  oracle README.
- **Open:**
  - **proposal (d)** awaits the maintainer: once `rust-old/` is gone the gate runs `spec_facts.py --tools`, the same
    TOOLS from the record, their refusals gating;
  - the CI workflow has not yet run on a GitHub runner; its first push is its measurement;
  - a silent mixed-precision form in a shared file (`src/mathx.cyr`) passes every gate step, since `gen_f64.py
    --check` applies its operand rules to tier modules only: joins part 2b's open `gen_f64.py` findings;
  - the upstream ledger checker (`scripts/upstream_ledger.py`) lands with part 3c.
- **Checks:** `bash scripts/gates.sh` exit 0 (107 s) and `--ci` exit 0 (92 s); `gen_ucd.py --self-test` (244),
  `rfc3339_ref.py --self-test` (1,581,454), `spec_facts.py --self-test` (72) and `--tools` (0 problems); the fetch loop
  under bash against `file://` copies of the three siblings.

**M0 part 2c, 2026-12-07** (every measurement: [`port-parity.md`](port-parity.md) §10–§12; the commands and rules:
`scripts/oracle/README.md`; ADR 014 corrected):
- **Unicode 18.0.0, confirmed from Rust's own text.** Rust 1.100.0's library (the `rust-lang/rust` tag `1.100.0`,
  fetched and read as text, never built) has `UNICODE_VERSION = (18, 0, 0)`, and the UCD 18.0.0 files, through that
  tag's table generator's rules, give exactly the tables it ships. Over every scalar value both new models agree with
  Rust's decoded tables (0 differences).
- **`scripts/oracle/ucd/`**: nine extracts by jantu's method (White_Space, Alphabetic, Cased, Case_Ignorable, Nd, Nl,
  No; `SpecialCasing.txt` whole; `UnicodeData.txt`'s 1,508 simple-lowercase rows), each with its source header, line
  range, URL and the source's sha256; `ucd/README.md`. `.gitattributes` marks them `-text`.
- **`scripts/oracle/gen_ucd.py`** (M0 scope, ADR 014 Text 2): verifies the extracts (every sha256 pinned, the README
  checked), builds the tables (1,564 ranges in five tables, 1,508 lowercase entries) by Rust's generator's rule, and
  asserts ADR 014's facts (U+0130 the only multi-code-point lowercase, Final_Sigma the only language-free condition,
  Rust's fast paths consistent, Cased = Lowercase ∪ Uppercase ∪ Lt). `--stats` has the sizes M1b's encoding choice
  needs. No `src/ucd.cyr` until M1b. Self-test 239 checks.
- **`scripts/oracle/text_ref.py`**, the independent second model: the six char predicates, `to_lowercase` with
  Final_Sigma, the trims, splits, `lines` and pattern searchers, `{:.N}` and `{}` of floats (dragon transcribed),
  `{:0N}`, the integer `{}`, and the UTF-8 decoder. `--sites` holds all 79 text and pattern sites and all 74 format
  placeholders of the spec to hand-read tables; `--agree` is P5's Python half (both models over every scalar value).
  The default self-test is one process (806,576 checks, ~14 s of CPU); `--full` (22.4 million) uses at most 8 workers.
- **`scripts/oracle/rfc3339_ref.py`**: chrono 0.4.45's writer, relaxed reader (its error kinds in its check order),
  fields, `signed_duration_since` and `TimeDelta`; `--sites` holds the 33 chrono sites, 4 DateTime subtractions and 6
  fields; `--xcheck`: selah's 1,169 recorded rows all agree (never gating).
- **Spec facts** (D17): five readers for the text, pattern, format, chrono and DateTime-field sites, then two from the
  review (`format_placeholders`, every `{}` with its argument; `datetime_ops`); the record is 380 facts from 32 readers,
  513,891 bytes. `spec_facts.py` runs `gen_ucd.py --check`, `text_ref.py --sites` and `rfc3339_ref.py --sites` from the
  record without `rust-old/`, and the latter two under `BHAVA_SPEC=check` too.
- **Verification**: seven adversarial verifiers (Rust's decoded tables; the extracts and tamper resistance; string
  semantics with 2,692 hand cases; `{:.N}` over 101 million calls and the decoder over every sequence of up to 4 bytes;
  the reader over 2,533 hand-derived inputs and 1.1 million fuzzed; the writer, civil dates and `sub`; the facts by an
  independent tokenizer), then one fixer per file and a second round for the `{}` model (16.9 million values, 0
  differences). Found and fixed: both models built the lowercase map by a rule that matched Rust's generator only on
  18.0.0's data; the gen_ucd README was never checked, a bad extract hid the report, `--dump` could overwrite the
  spec; a chrono path through `chrono::prelude` was skipped silently; no fact recorded the `{}` placeholders;
  text_ref's self-test forked one worker per host CPU; `display`'s width defaulted to 64 (an f32 at 64 prints other
  digits); a receiver misread; stale citations.
- **ADR 014 corrected** (and ADR 009 row 16): `time.cyr` takes **two** changes from selah's reader, not one: selah
  misses the UTC range check after the offset and accepts `+262142-12-31T23:59:59-00:01`, which chrono refuses; the
  exact lowercase rule, `is_cased`, the Final_Sigma skip rule and Rust's other fast paths; citations
  (`format/parse.rs:585–596` / `:607–646`, `datetime/serde.rs:93–100`, `mood/types.rs:328–330`).
- **Open:**
  - chrono's type can hold a leap second after a second other than :59 (`with_nanosecond`, or `from_local_datetime`
    at an offset that is not whole minutes); 2.1.0 never makes one, but a caller could pass one to an `_at` function,
    and `BhvTime` cannot hold it. Whether it gets an ADR 009 row is the maintainer's call at M1b (ADR 014 Time 1);
  - two models of `{}` exist and agree (`text_ref.display`, dragon; `rustsrc.display_float`, MPFR read-back, which
    writes `src/constants.cyr`'s decimals); M1b's gen.py draws its `{}` rows from `text_ref.display`;
  - M1b inherits from chrono: `00:00:00.5` minus the previous day's `23:59:60.5` is 0 s, and `apply_decay`'s
    millisecond fallback is reachable inside chrono's range;
  - `--agree` (~13 s) and `text_ref.py --self-test` (~14 s of CPU) join `scripts/gates.sh` at part 3; `--full` is for
    the record.
- **Checks:** `gen_ucd.py --self-test` (239), `--check`, `--stats`; `text_ref.py --self-test` (806,576), `--full`
  (22,433,692), `--sites`, `--agree`; `rfc3339_ref.py --self-test` (1,581,446), `--sites`, `--xcheck`; `rustsrc.py`
  (267, both modes); `spec_facts.py --self-test` (72) and `--check` (380 facts, 0 differences, 8 tools and 3 check-mode
  tools); `gen.py --check`; `mpfr_ref.py --check`; `libm_model.py --self-test` (739); `gen_f64.py --check`;
  `vendor_crmath.py --check`; `cyrius build`, `test` and `test --bounds` warning-free, `distlib --check`,
  `deps --locked`, `vet`, `audit` exit 0.

**M0 part 2b, 2026-12-07** (every measurement: [`port-parity.md`](port-parity.md) §5–§9; the commands and rules:
`scripts/oracle/README.md`):
- **`scripts/oracle/cr_verify.py`**, the dense MPFR sweep (ADR 010 Decision 5): 1.28–1.54 million arguments per
  binary64 function and 0.21–0.28 million per binary32 function, on ELF, aarch64 and PE. Every result is correctly
  rounded, with the same bits on every target but 14 NaN payloads (not gated). Beyond sharira's sweep: CORE-MATH's
  round-to-nearest worst cases (80–128 per function, re-measured every run), which catch three fast-path faults the
  old families missed or caught only at 2^-53; the f64 tier's names; bhava's 28 call sites; a quiet-NaN gate. The full
  run takes 200–235 s, `--quick` 36–37 s.
- **`src/crf32.cyr`**: `_bhv64_cr_exp`, `_log`, `_sin` and `_cos` quiet a signaling-NaN argument (`x + x`), which gives
  glibc 2.44's bits on all three targets. Cost: about +0.8 ns (exp) and +2.4 ns (sin) per call, the medians of ten
  interleaved A/B runs on this shared host.
- **`scripts/oracle/libm_model.py`**, class F (1) on glibc 2.44: glibc misrounds 9 (FMA variant) / 8 (SSE2) of the
  5,907 class-C rows that model 2.1.0's calls, each by 1 ulp, with no flips, and 10 of the 18 binary32 midpoint
  arguments. The f64-tier rows with no 2.1.0 counterpart: 1 / 2 of 972. The exact lowerings: 0 of 1,862. 2.1.0's decay
  runs glibc `exp2` in a release build (LLVM rewrites `2.0f64.powf`) and `pow` at opt-level 0.
- **`scripts/oracle/spec_facts.py`** and its record **`spec_facts.txt`** (D17): 373 facts from `rustsrc.py`'s 25
  readers, 506,511 bytes. `gen.py`, `rustsrc.py` and `libm_model.py` read the spec through the record: on a copy without
  `rust-old/`, `gen.py --write` and `--check` give byte-identical files and digests, and the class F report is the same.
  `spec_facts.py --check` exits 0. `rustsrc.py` gained the inventories (the public surface, the tests, the benches,
  2.1.0's bench runs); its self-test has 194 checks.
- **`scripts/gen_f64.py`**, the f64 tier's generator (ADR 012 Decisions 3–6), with a type-aware check of the
  mixed-precision forms cyrius 6.7.18 compiles silently. `--self-test` (127 refused and 14 accepted forms), `--check`
  (no tier module yet) and `--build` (both tiers and `[lib.dual]`, 0 warnings) pass. Its transform reproduces sharira's
  committed twins on every code and string line of 16 modules, and its check found a latent bug in sharira's suites
  (tests/gait.tcyr:365).
- **Compiler facts** (port-parity.md §9): of 18 mixed-precision forms in one probe only 3 warn, and no comparison
  with an f32 left operand warned in any probe; a CR with no LF after it hides the code after a `#` comment, a CRLF
  does not (`gen.py`'s docstring and the oracle README had said otherwise).
- **The docs:** the plan corrected in place (*corrected 2026-12-07*: §3's glibc calls and bhava's figures, the code
  lines 11,237 and M3 1,284, `src/<module>_shared.cyr`, §7's `--build` question settled); ADRs 008, 010 and 012;
  CLAUDE.md's float rules.
- **Open:**
  - the third review's findings, not yet fixed (a fix pass was stopped unverified; its partial scripts are in
    `build/round4-partial/`, uncommitted):
    - `libm_model.py`'s tripwire misses an MPFR value cached across the two runs, one computed at import, and a
      `_call` bound before the swap (or `mpfr_ref.excess`), so "a bypass is refused where it happens" overclaims. The
      proposed fixes are a nudged rerun (every hook one ulp up) and counting at `mpfr_ref._m`. Its labels name the
      function MPFR computed, not always the bypassed row. Its self-test never checks that `_call` is restored, and
      pins only one of `MPFR_ROW`'s eight entries. (The README's count, 737, was corrected to 739 at part 2c.);
    - `gen_f64.py`: a 1,000-term chain, which cyrius compiles, ends in a RecursionError after minutes (cubic typing).
      `--self-test` exits 2 and drops its failures when the sample is refused on the scratch tree. A raw control byte
      is silently dropped by the transform. No self-test form pins the brackets fix, and three truth-rule mutants
      survive (`!` on a field, call or parenthesis; a builtin's result tested; `]` after `&&`). port-parity §8's line
      count is stale (2,714 lines);
    - `cr_verify.py`: the special section runs on the first target only, so the per-target claim for invalid
      operations rests on the review's measurement (all 133 identical on all three targets). A gated MPFR mismatch on
      an invalid-operation argument is printed as a non-gated NaN difference. 133 counts rows; there are 129 distinct
      arguments. ADR 010's "the one NaN-argument difference" holds on x86_64 only (aarch64 adds the quiet/signaling
      pow pairs);
  - pow and powf keep a negative NaN's sign for an odd-integer y, where glibc 2.44 clears it (2 of 116 and 2 of 113
    special cases), and an invalid operation on non-NaN arguments (log of a negative, sin or cos of ±∞, pow of a
    negative base with a non-integer exponent, and the binary32 forms) gives the positive default NaN where glibc on
    x86_64 gives the negative one (all 133 such special arguments, which `cr_verify.py` now reports on every run);
    reported, not gated (port-parity.md §5); an ADR 009 note if the maintainer wants one;
  - for `scripts/gates.sh` (part 3): `gen.py --write .` before `spec_facts.py --check .`, which runs
    `libm_model.py --report` (it needs the corpus and glibc); then `cr_verify.py --quick`, and `gen_f64.py`'s
    `--self-test`, `--check` and `--build`. Once `rust-old/` is gone `spec_facts.py --check` no longer runs, so
    nothing runs `libm_model.py --lowerings .` and `--report .`; whether they then run in the default mode (their
    refusals gating, glibc's values never gated) is the maintainer's call (plan §7).
- **Checks:** `gen.py --check` (7 files, 23,849 rows, 0 differences); `mpfr_ref.py --check` (6,897 rows, 0 failed);
  `rustsrc.py` (194 checks); `spec_facts.py --check` (0 differences); `libm_model.py --self-test` (739 checks),
  `--lowerings` and `--report`; `cr_verify.py` and `--quick` on three targets; `gen_f64.py --self-test`, `--check` and
  `--build`; `cyrius test tests/parity.tcyr` on ELF, `--bounds`, aarch64 and PE; `cyrius distlib --check`;
  `cyrius audit`.

**M0 part 2a, 2026-12-07** (the details and every measurement: [`port-parity.md`](port-parity.md)):
- **Survey first.** Independent inventories of 2.1.0's library code, kept as cross-checks of the generator: every float
  operation, typed, with its sites (clamp 193, abs 55, max 44, `is_finite` 43, …; 93 float casts; no float-to-`usize`
  cast); all 63 `const` items (25 public, not the plan's 27; no `static`); the spec reader's needs; and a 39-entry P1
  checklist of Rust 1.100's float semantics with exact expected bits. They corrected the plan's counts (now marked
  *corrected 2026-12-07* in the plan).
- **Step 4, P1** (`scripts/probes/p1_math.cyr`, `run.sh`): 435 facts pinned on ELF, aarch64 and PE. 6.7.18 differs
  from Rust in nine places (port-parity.md §1), each covered by a helper or a rule; one is a trap with no warning (an f32 compared with an f64
  literal reads its low 32 bits), now a CLAUDE.md rule.
- **Steps 5–6, the oracle core and the math layer:** `scripts/oracle/{golden,mpfr_ref,rustsrc,gen}.py`;
  `scripts/vendor_crmath.py` → `src/crmath_data.cyr` and `src/crmath.cyr` (kimiya 2.0.1's exp, ln, pow, sin, cos;
  47,056 B of tables); `src/crf32.cyr` (binary32 expf, logf, powf with the midpoint tie-break; IEEE's signaling-NaN
  pow); `src/mathx.cyr` (47 Rust-semantics helpers at both precisions); `src/constants.cyr` (the 27 scalar consts and
  8 core constants, generated). `[lib]` holds these five files; `dist/bhava.cyr` is written by `cyrius distlib`.
- **Step 7, the harness:** `tests/parity.tcyr`, `parity_core.cyr`, `parity_const.cyr` (generated), `ulp.cyr`. 23,849
  golden rows (constants 50, math 23,781, midpoints 18; class A 15,966, B 986, C 6,897), all at 0 ulp on ELF,
  `--bounds`, aarch64 and PE.
- **Adversarial verification** (five independent verifiers, then a second round after the fixes): a fresh MPFR sweep
  of 39.8 million records per target, 0 mismatches; 47.4 million cases against an independent Rust-semantics model,
  0 mismatches, plus an exhaustive 2^32 sweep; a 128-case tamper suite on `gen.py --check`; 194 harness mutations.
  What they found and what was fixed: `--check` did not read the corpus on disk, compared generated files in text
  mode and depended on the host's MPFR release; the harness's exit code wrapped at 256, accepted class D rows,
  correction files and empty files, and never checked NaN bits; two `eprint` lengths wrote a NUL; `powf(sNaN, ±0)`
  gave 1 where IEEE and glibc give a quiet NaN. All fixed and re-verified.
- **ADRs 009–014** written, then reviewed by skeptics in three rounds and reconciled with each other and the plan in
  one sequential pass; the plan's facts corrected in place (marked *corrected 2026-12-07*). ADR 009 is a 34-row
  divergence register.
- **Three proposals await the maintainer** (plan header; ADRs 009, 012, 013): (a) a Rust test or bench of an item not
  carried is accounted for by its ADR 009 row (7 tests and 2 benches); (b) ADR 013 decision 9, no in-memory store and
  no busy timeout on patra 1.16.6; (c) ADR 012 Decision 3, generating each f64 twin with its module from M1a instead
  of at M12.
- **Checks:** `gen.py --check` (7 files, 23,849 rows, 0 differences); `mpfr_ref.py --check` (6,897 rows, 0 failed);
  `vendor_crmath.py --check`; `cyrius test` on ELF, `--bounds`, aarch64 and PE; `bash scripts/probes/run.sh`;
  `cyrius build src/main.cyr` warning-free; `cyrius distlib --check`; `cyrius deps --locked`; `cyrius audit` exit 0;
  `scripts/litlen.py` clean.

**M0 part 1, 2026-12-07:**
- **Step 0:**
  - **The start gate (D18) is met.** sharira's port completed as 2.1.0 (2026-12-05) and 2.1.1 (2026-12-06), both
    tiers at once; no 2.0.0 tag exists. Every dependency's Cyrius release is tagged: jantu 2.0.1, bodh 2.0.1,
    sangha 2.0.1, sharira 2.1.1, jivanu 2.0.2, mastishk 2.0.1, tanmatra 2.0.2.
  - 2.1.0 is tagged (`de03300`) and is crates.io's newest bhava (published 2026-12-05).
  - crates.io lists four reverse dependencies, each on a Rust release of a crate that has since ported or moved on:
    **hoosh** 1.3.0 (`^2.0.0`, optional, `sentiment`), **dhvani** 1.1.0 (`^2`, optional), **agnosai** 1.1.0 (`^2`),
    **kiran** 1.0.0 (`^2.0`, optional).
  - The `Cargo.lock` untracking was committed in `41d283e`.
  - The benchmark record (170 benches, 2026-12-04T19:42:37Z, `46e5849-dirty`, code identical to the `2.1.0` tag) is
    the Rust column of [`docs/benchmarks-rust-v-cyrius.md`](../benchmarks-rust-v-cyrius.md).
  - The zugot recipe (`marketplace/bhava.cyml`) still names 2.0.0 as a `rust-crate`. Moving it to 2.1.0 is the
    maintainer's (D19).
- **Step 1:**
  - `cargo clean` removed the 5.8 GB `target/` first, so the scaffold did not move it.
  - `cyrius port .` moved the crate into `rust-old/`: sources, tests, benches, the example, `Cargo.toml` and
    `Cargo.lock`, `Makefile`, `deny.toml`, `codecov.yml`, `rust-toolchain.toml` and `bench-history.csv`. It wrote
    `rust-old/LINES_OF_SOURCE.txt` (33,903: every `.rs` line under `src/`, unit tests and comments included). It
    moves with a plain rename, so nothing was staged.
  - Moved by hand into `rust-old/`: the Rust CI and release workflows (`rust-old/.github/workflows/`, restored from
    `HEAD`, since the scaffold overwrote them in place), `scripts/bench-history.sh`, `scripts/version-bump.sh`,
    `BENCHMARKS.md` and `docs/guides/testing.md`.
  - `rust-old/Cargo.lock` stays ignored: nothing builds the crate.
- **Step 2:** the scaffold overwrote what cyrius issue `2026-11-08-cyrius-port-clobbers-project-docs-and-omits-bench`
  describes (`CLAUDE.md`, the roadmap, both workflows), and wrote its own ADR index, template, architecture index,
  `state.md` and getting-started guide. The repairs:
  - `CLAUDE.md` rewritten as this repo's process with the Cyrius rule translations (plan §5 step 2), the f32
    conventions, the generated f64 tier, the toolchain facts at the pin, and the stdlib-at-the-pin rule;
  - the roadmap rewritten for 3.x (plan §12): the port's milestones and 3.0.0 criteria, 2.1.0's breaking deferrals
    folded into 3.0.0, its model backlog at 3.2.x, its future features kept as written under 3.3 onward;
  - the ADR index lists 001–008 under bhava's three-digit names; the template follows CLAUDE.md's ADR format;
  - the architecture index names `overview.md` and `math.md` (2.1.0's, rewritten at M11);
  - the scaffold's Cyrius CI and release workflows kept. They gain `test --bounds`, `deps --locked`, `audit` and the
    reference checks with `scripts/gates.sh` at M0 part 3;
  - the scaffold stubs documented, so `cyrius audit` passes (the issue's item 4);
  - the getting-started guide and `docs/examples/.gitkeep` removed (not scaffolded empty: the migration guide and
    the example land at M11); a port notice added to the README; `CONTRIBUTING.md` rewritten for the Cyrius workflow;
  - `.gitignore` rewritten for Cyrius: `/build/`, `/tests/golden/` (D2), `__pycache__`, `rust-old/target/` and
    `Cargo.lock`;
  - README, CHANGELOG, `overview.md` and `math.md` were not touched by the scaffold.
  - ADR 008 written.
- **Step 3:** `cyrius.cyml` has:
  - `version = "${file:VERSION}"`, the repository, and `dce = true`;
  - `[deps] stdlib` string, fmt, alloc, str, syscalls, io (the scaffold's `vec` and `args` dropped; the list grows as
    modules land);
  - the seven siblings as optional `[deps.<name>]` by tag, each behind its Rust feature name (D5), none resolved
    without its feature;
  - `bench` in `[test] stdlib` (the issue's item 3).

  `[lib]` is added when the first module lands (M1a); `[lib.store]` at M9; the bridge-only bundles and `[lib.full]`
  at M10; `[lib.f64]` and `[lib.dual]` at M12.
- **The §10 ledger, re-checked against upstream (the maintainer's rule of 2026-12-07):** every cyrius issue the
  ledger cites is still open at 6.7.18. Four gaps are resolved upstream but not in the pin, so they keep their
  stand-ins and are not filed:
  - **L1** ganita 1.3.0 (2026-12-07) adds an opt-in correctly rounded tier; 6.7.18 vendors ganita 1.2.15, so
    kimiya's set stays vendored.
  - **L6** sakshi 2.6.0 (2026-12-07) adds `sakshi_span_enter_at(level, …)`; 6.7.18 vendors sakshi 2.5.10.
  - **L7** bayan 1.11.2 (2026-12-07) adds `JSON_OPT_KEEP_DUPLICATES` and refuses invalid UTF-8 and raw control bytes
    in strings; 6.7.18 vendors bayan 1.11.1.
  - **L9** (first half) patra 1.17.0 (2026-12-07) refuses an over-length `STR` literal instead of comparing its
    255-byte prefix; 6.7.18 vendors patra 1.16.6.
- **Checks:**
  - `cyrius deps` locks 25 stdlib files; `cyrius deps --locked` agrees.
  - `cyrius build` produces 16,384 bytes after DCE, and the binary prints `bhava ready`.
  - `cyrius test` (2 of 2), `cyrius test --bounds` and `cyrius bench` run.
  - `cyrius vet` and `cyrius doc --check` are clean.
  - `cyrius audit` exits 0: fmt, lint, docs, tests and bench.

## Toolchain

- **Cyrius pin**: `6.7.18` (in `cyrius.cyml [package].cyrius`). Its vendored stdlib libraries: bayan 1.11.1, sakshi
  2.5.10, patra 1.16.6, ganita 1.2.15. Newer upstream releases (bayan 1.11.2, sakshi 2.6.x and 2.7.0, patra 1.17.0,
  ganita 1.3.0, all 2026-12-07) are not used until the pin moves.
- **Reference tooling**: Python 3 (stdlib) plus MPFR 4.2.2 (`libmpfr.so.6`) through ctypes, and glibc's libm (2.44
  here) through ctypes in `libm_model.py` only, measured and never gated. No Rust. The Unicode data is UCD 18.0.0
  (Rust 1.100's), committed as extracts in `scripts/oracle/ucd/`.

## Source

- **Rust spec:** 33,903 lines in `rust-old/src/`, of which 11,237 are library code; frozen and read as text, with what
  the tooling reads recorded in `scripts/oracle/spec_facts.txt` (380 facts from 32 readers, D17).
- **Cyrius port:** the shared math layer and constants ([lib]: `constants`, `crmath_data`, `crmath`, `crf32`,
  `mathx`); no library module yet (M1a is the first).

## Tests

The parity corpus has 23,849 golden rows in three modules, all passing at 0 ulp on three targets; the smoke suite has
2 assertions. The Rust test ledger stands at 0 of 1,487 (1,362 unit, 35 integration, 90 doc). The text and time
oracles (M0 part 2c) have no golden rows yet: M1b's gen.py draws them from `text_ref.py` and `rfc3339_ref.py`.

## Dependencies

- **stdlib** (`[deps]`): string, fmt, alloc, str, syscalls, io, math, chrono (`clock_epoch_ns()` only, since part 3b).
- **optional** (D5): jantu 2.0.1 (`instinct`), bodh 2.0.1 (`psychology`), sangha 2.0.1 (`sociology`), sharira 2.1.1
  (`physiology`), jivanu 2.0.2 (`microbiology`), mastishk 2.0.1 (`neuroscience`), tanmatra 2.0.2 (`atomic_time`).
- **test stdlib**: assert, bench, overflow.

## Consumers

- **agnosai** 2.6.1 (Cyrius) waits on M2: its `personality` field emits `null`, and `agnosai_personality_score` is the
  function to fill.
- **secureyeoman** 0.5.5 (Rust) uses crates.io `bhava = "2.0.0"` and stays on 2.x until its own port (D19).
- **hoosh** 2.12.3 (Cyrius) is the named sentiment consumer; its tree carries only svara's scalar bridge today.
- **joshua**: no local repo.

## Next

**M0 part 3b, bites 2 and 3**, step 9's remaining probes (plan §5 step 9; each written up in port-parity.md and joining
`scripts/probes/run.sh`): bite 2, dependencies and storage: P12 (the seven dependency bundles locked; no shared names),
P9 (bundle sizes and the static-data advisory), P10 (`dyn BhvStore` through patra) and P3 (memory soak); bite 3, data
and measurement: P4 (JSON, RFC 3339 and secureyeoman-shaped 2.x documents), P5 (Unicode), P6 (f32 drift) and P7
(cost).

Then **M0 part 3c**, step 10: the upstream drafts and `scripts/upstream_ledger.py` (among them a cyrius request for the
arithmetic warning on f32 comparisons, P1-04.40, and the silent forms of port-parity.md §9, and L2, L3 and L4 with part
2c's numbers, and part 3b's candidates: the struct-redefinition check that ignores an 8-byte field's kind, PE's sharing
violations and patra's directory sync on PE, and `#deprecated` / `#assert` printing their string raw; each after a
duplicate check).

Still open from part 2b (above): `libm_model.py`'s tripwire, `gen_f64.py`'s deep chains and self-test gaps (and part
3a's shared-file finding, and part 3b's: closures, integers into float slots, untyped integer parameters, the comment
rule), `cr_verify.py`'s per-target special section; partly started in `build/round4-partial/`.
