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
| M0 part 2c: the text and time oracles (`gen_ucd.py`, `text_ref.py`, `rfc3339_ref.py`) | next |
| M0 part 3: steps 8–10 (three-target gates, probes P0 and P2–P12, upstream drafts) | — |
| M1a–M11 (3.0.0, f32 tier), M12 (3.1.0, f64 tier) | — |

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
      pins only one of `MPFR_ROW`'s eight entries. The README's tool table still says 737 checks (739);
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
  here) through ctypes in `libm_model.py` only, measured and never gated. No Rust.

## Source

- **Rust spec:** 33,903 lines in `rust-old/src/`, of which 11,237 are library code; frozen and read as text, with what
  the tooling reads recorded in `scripts/oracle/spec_facts.txt` (373 facts, D17).
- **Cyrius port:** the shared math layer and constants ([lib]: `constants`, `crmath_data`, `crmath`, `crf32`,
  `mathx`); no library module yet (M1a is the first).

## Tests

The parity corpus has 23,849 golden rows in three modules, all passing at 0 ulp on three targets; the smoke suite has
2 assertions. The Rust test ledger stands at 0 of 1,487 (1,362 unit, 35 integration, 90 doc).

## Dependencies

- **stdlib** (`[deps]`): string, fmt, alloc, str, syscalls, io, math.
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

M0 part 2c, the text and time oracles (`scripts/oracle/`, Python only; plan §5 step 5):
- `gen_ucd.py`: the case and property tables from the UCD text files of Rust 1.100's Unicode version (D10, ADR 014);
- `text_ref.py`: Rust's `to_lowercase`, `is_alphanumeric`, `split_whitespace` and `{:.N}` semantics, as a model;
- `rfc3339_ref.py`: chrono 0.4.45's RFC 3339 writer and relaxed reader, as a model (D9).

Any of them that reads the spec reads it through `spec_facts.txt` (a new fact is frozen while `rust-old/` exists)
and joins `spec_facts.py`'s TOOLS (D17).

Then M0 part 3: steps 8–10 (`scripts/gates.sh` on three targets, probes P0 and P2–P12, the upstream drafts: among them
a cyrius request for the arithmetic warning on f32 comparisons, P1-04.40, and the silent forms of port-parity.md §9,
after a duplicate check).
