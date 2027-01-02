# Contributing to Bhava

bhava is being ported from Rust to Cyrius (see the [port plan](docs/development/bhava-port-plan.md)). The Rust crate
2.1.0 is frozen in `rust-old/` as the functional spec: it is read as text, never edited, compiled or run.

## Development Workflow

1. Fork and clone the repository
2. Create a feature branch from `main`
3. Run the cleanliness check (below) — it must be clean and warning-free
4. Open a pull request

## Prerequisites

- The Cyrius toolchain at the version pinned in `cyrius.cyml` (`[package].cyrius`)
- For the reference tooling (from M0): Python 3 (standard library only) and MPFR (`libmpfr.so.6`). No Rust.
- For the three-target gates: `qemu-aarch64` and `wine`

## Cleanliness check

```sh
cyrius deps                                   # resolve dependencies (vendors lib/)
cyrius fmt --check <files>
cyrius lint <files>
cyrius vet src/main.cyr
cyrius doc --check <files>                    # every public fn documented
cyrius build src/main.cyr build/bhava
cyrius test                                   # warning-free, not just passing
cyrius test --bounds
cyrius bench
cyrius coverage --exec                        # target ≥ 80 %
cyrius deps --locked
cyrius audit                                  # don't pipe it through tail
```

From M0, `bash scripts/gates.sh` runs all of this plus the reference checks and the parity corpus on x86_64 ELF, PE
and aarch64 (it needs `qemu-aarch64`, `wine`, Python 3 with MPFR, and the sibling checkouts `../selah` and
`../bijli`). It has parts, one for each platform (`elf`, `aarch64`, `pe`) and for what depends on none (`--help` lists
them), and CI runs each in a job of its own, so a job that fails is repaired with the same command at home: `bash
scripts/gates.sh pe`. `bash scripts/gates.sh --ci` leaves out aarch64 and Windows, for a host without qemu or wine.

## Adding a Module

Modules land one at a time in the port plan's order (§7), each as a verified part:

1. Write the Python model in `scripts/oracle/gen.py` from the Rust text, *before* the Cyrius module
2. Write `src/<module>.cyr` in the f32 tier (`bhv_*` names, D4) and add it to `[lib]` in `cyrius.cyml`, in dependency
   order (no `src/` file includes another)
3. Port the module's Rust tests into `tests/<module>.tcyr`, and its criterion benches into `tests/<module>.bcyr`
4. Add golden rows, invariants and JSON round trips; regenerate the corpus and its digests
5. Update the surface-parity and test-ledger records, `state.md` and the CHANGELOG

## Code Style

- `cyrius fmt` is mandatory; `cyrius lint` and `cyrius vet` must be clean
- A `#` doc comment on every public fn (`cyrius doc --check`)
- Enums are append-only `BHV_*` integers with an `_ =>` arm (the Cyrius form of `#[non_exhaustive]`)
- `#must_use` on pure functions that return computed values
- No abort path in library code: no `+?` / `-?` / `*?`, `assert_fatal`, `panic`, `unwrap` or `vec_push` in `src/`
- No printing in library code; events go through the level-gated logging layer (`BHAVA_LOG`)
- Float hygiene and the f32 conventions in [CLAUDE.md](CLAUDE.md)

## Testing

- Suites are `tests/*.tcyr`, auto-discovered by `cyrius test`; benches are `tests/*.bcyr`; fuzz harnesses
  `tests/*.fcyr`
- Golden rows are generated into `tests/golden/` (never committed; `scripts/oracle/digests.txt` is)
- Every Rust test is accounted for in the test ledger
- Target: 80%+ coverage (`cyrius coverage --exec`)

## License

By contributing, you agree that your contributions will be licensed under GPL-3.0.
