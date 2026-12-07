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
| M0 part 2b: `cr_verify.py`, `libm_model.py` (class F), `spec_facts.py` (D17), `gen_f64.py` | next |
| M0 part 2c: the text and time oracles (`gen_ucd.py`, `text_ref.py`, `rfc3339_ref.py`) | — |
| M0 part 3: steps 8–10 (three-target gates, probes P0 and P2–P12, upstream drafts) | — |
| M1a–M11 (3.0.0, f32 tier), M12 (3.1.0, f64 tier) | — |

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
    `rust-old/LINES_OF_SOURCE.txt` (33,903: every `.rs` line, tests and comments included). It moves with a plain
    rename, so nothing was staged.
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
- **Reference tooling**: Python 3 (stdlib) plus MPFR 4.2.2 (`libmpfr.so.6`) through ctypes. No Rust.

## Source

- **Rust spec:** 33,903 lines at `rust-old/`, of which 11,239 are library code; frozen and read as text.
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

M0 part 2b:
- `scripts/oracle/cr_verify.py`: the dense MPFR sweep of the vendored primitives on three targets (the part 2a
  verifiers' scratch drivers are its base).
- `scripts/oracle/libm_model.py`: 2.1.0's glibc bits for class F (1).
- `scripts/oracle/spec_facts.py` (D17): the facts the tooling reads from `rust-old/`, frozen, so `gen.py --check`
  survives the deletion of `rust-old/` after 3.0.
- `scripts/gen_f64.py` (P11 runs it at part 3), excluding `src/main.cyr` and the shared files.

Then M0 part 2c (the text and time oracles) and part 3 (gates, probes, upstream drafts: among them a cyrius request for
the arithmetic warning on f32 comparisons, P1-04.40, after a duplicate check).
