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
| M0 part 2: steps 4–7 (math check, reference tooling, generated code, parity harness), ADRs 009–014 | next |
| M0 part 3: steps 8–10 (three-target gates, probes P0–P12, upstream drafts) | — |
| M1a–M11 (3.0.0, f32 tier), M12 (3.1.0, f64 tier) | — |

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
  2.5.10, patra 1.16.6, ganita 1.2.15. Newer upstream releases (bayan 1.11.2, sakshi 2.6.x, patra 1.17.0, ganita
  1.3.0, all 2026-12-07) are not used until the pin moves.
- **Reference tooling**: Python 3 (stdlib) plus MPFR (`libmpfr.so.6`) through ctypes, from M0 part 2. No Rust.

## Source

- **Rust spec:** 33,903 lines at `rust-old/`, of which 11,239 are library code; frozen and read as text.
- **Cyrius port:** the scaffold only (`src/main.cyr` and the test, bench and fuzz stubs).

## Tests

The smoke suite has 2 assertions. The Rust test ledger stands at 0 of 1,487 (1,362 unit, 35 integration, about 90
doc).

## Dependencies

- **stdlib** (`[deps]`): string, fmt, alloc, str, syscalls, io.
- **optional** (D5): jantu 2.0.1 (`instinct`), bodh 2.0.1 (`psychology`), sangha 2.0.1 (`sociology`), sharira 2.1.1
  (`physiology`), jivanu 2.0.2 (`microbiology`), mastishk 2.0.1 (`neuroscience`), tanmatra 2.0.2 (`atomic_time`).
- **test stdlib**: assert, bench.

## Consumers

- **agnosai** 2.6.1 (Cyrius) waits on M2: its `personality` field emits `null`, and `agnosai_personality_score` is the
  function to fill.
- **secureyeoman** 0.5.5 (Rust) uses crates.io `bhava = "2.0.0"` and stays on 2.x until its own port (D19).
- **hoosh** 2.12.3 (Cyrius) is the named sentiment consumer; its tree carries only svara's scalar bridge today.
- **joshua**: no local repo.

## Next

M0 part 2:
- **Step 4:** the math check (P1).
- **Step 5:** the Python reference tooling in `scripts/oracle/`: `golden.py`, `mpfr_ref.py`, `rustsrc.py`, `gen.py`,
  `libm_model.py`, `cr_verify.py`, `spec_facts.py` (D17), and bhava's own `gen_ucd.py`, `text_ref.py`,
  `rfc3339_ref.py`.
- **Step 6:** generated code: constants, `vendor_crmath.py --check`, `crf32.cyr`, `gen_f64.py`.
- **Step 7:** the parity harness.
- ADRs 009–014.
