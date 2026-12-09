# Dependency Watch

Status tracking for all direct dependencies of the Cyrius port. Last reviewed: 2026-12-09 (cyrius 6.7.18, M0 part 3b).

## Toolchain

| Dependency | Pin | Where | Notes |
|---|---|---|---|
| cyrius | 6.7.18 | `cyrius.cyml` `[package].cyrius` | The single source of truth for the toolchain; CI reads it, never hardcodes it |

A move past 6.7.18 is scheduled. A pin move stops `scripts/p12_names.py`: `--check` exits 2 and `--self-test` fails
until three things are done. Its reading rules (top-level declaration forms, attribute words, fn prefixes, directive
words, PP_HASH, `private` and the mode directives) are re-measured on the new release. `scripts/p12_matrix.py`, run
with the new release active (its builds run where no cyrius.cyml picks the release), compiles its measured texts again
and prints `matrix: ok`; it exits 2, measuring nothing, when the release it runs is not the one cyrius.cyml pins.
`p12_names.py`'s `TOOLCHAIN` is set to the new pin. Only review enforces the re-measure (port-parity.md §14.6).

## stdlib, at the pin

bhava uses the stdlib libraries **as 6.7.18 vendors them**, never a newer upstream release (the maintainer,
2026-12-07; ADR 008). A newer release reaches bhava only when the toolchain pin moves; each one below fixes a gap the
port carries a stand-in for (port plan §10), so a pin move is the moment to retire that stand-in.

| Library | At the pin | Upstream, 2026-12-07 | Used for | What the newer release would retire |
|---|---|---|---|---|
| bayan | 1.11.1 | 1.11.2 | JSON (D6), from M1b | L7: `JSON_OPT_KEEP_DUPLICATES`; invalid UTF-8 and raw control bytes refused in strings |
| sakshi | 2.5.10 | 2.6.2 (2.7.0 unreleased) | logging (D12), from M1a | L6: `sakshi_span_enter_at(level, …)`, a level-gated span |
| patra | 1.16.6 | 1.17.0 | `BhvPatraStore` (D8), M9 | L9 (first half): an over-length `STR` literal refused; L18 |
| ganita | 1.2.15 | 1.3.0 | not used | L1: an opt-in correctly rounded tier (kimiya's set is vendored meanwhile) |

patra 1.17.0 also frees in `patra_close` the WAL path each `patra_open` of 1.16.6 keeps on the bump heap (L18; probe
P3, port-parity.md §14.9). patra is an optional dependency too (below).

`[deps] stdlib` today: string, fmt, alloc, str, syscalls, io, math, chrono; `[test] stdlib`: assert, bench, overflow.
The list grows as modules land (result, tagged, freelist, atomic, bayan, sakshi, log). freelist stays out until a
module calls it: listed, it adds 12,864 bytes to the x86_64 ELF build of `src/main.cyr` even uncalled (65,472 →
78,336 bytes, measured at M0 part 3b).

## Optional dependencies (the bridges, M10)

Each is optional under its bridge's Rust feature name (D5); `cyrius deps` resolves one only with `--features <name>`.
patra is the eighth, under `store` (`[deps.patra]` at tag 1.16.6, whose `dist/patra.cyr` is 6.7.18's `lib/patra.cyr`
byte for byte). Since M0 part 3b all eight are vendored into `lib/` with the stdlib leaves they include and locked by
commit in `cyrius.lock`; a plain build takes none of them, and `gates.sh` checks the lock with every feature on. Probe
P12 (`scripts/p12_names.py` and `scripts/probes/p12_bundles.cyr`; `scripts/p12_matrix.py` compiles the name check's
measured texts again) holds their names apart from bhava's, each other's and the stdlib leaves'. It keeps their
`#define`s from switching another source's tests (compared by PP_HASH, the way the preprocessor keys a flag), and links
and runs every sibling item 2.1.0's bridges name, tanmatra's missing TimeContext aside; probe P9
(`scripts/p9_bundles.py`) measures each one's size and the static-data advisory (port-parity.md §14.6, §14.7). Probe P10
reads patra's handle layout: P10-04.06, P10-06.03 and P10-07.01 and .08 compare handles' descriptors through patra's
`DB_FD` (patra.cyr:6066) to show that `patra_close` released them, and P10-06.04 checks that the field differs between
two live handles (port-parity.md §14.8). A pin move re-checks that `DB_FD` still holds the descriptor.

| Library | Tag | Feature | Precision | Used for |
|---|---|---|---|---|
| jantu | 2.0.1 | `instinct` | f32 (f64 tier unreleased) | creature behavior substrate — drives, survival, stress |
| bodh | 2.0.1 | `psychology` | f64 | psychology math — affect, memory, cognition, psychometrics |
| sangha | 2.0.1 | `sociology` | f64 | sociology math — contagion, networks, influence, coalitions |
| sharira | 2.1.1 | `physiology` | f32 + f64 tiers | body/biomechanics — fatigue, muscle, gait, balance |
| jivanu | 2.0.2 | `microbiology` | f64 | microbiology — SIR/SEIR, metabolism, pharmacokinetics, immune |
| mastishk | 2.0.1 | `neuroscience` | f64 | neurotransmitter dynamics (2.1.0 used its f32 1.x state; class F (3)) |
| tanmatra | 2.0.2 | `atomic_time` | f64 | atomic time; `SimulationClock` / `TimeContext` (D11, L8; below) |

Each tag above is the one `cyrius.cyml` and `cyrius.lock` pin. The sibling repairs (below) are released at newer tags,
and the re-pin is pending. tanmatra 2.0.2 has neither `SimulationClock` nor `TimeContext`, so no call of 2.1.0's
atomic_time bridge links yet (P12 calls two other tanmatra functions); tanmatra 2.1.0 adds them as `TmSimulationClock`
and `TmTimeContext` (plan §10, L8).

## Sibling repairs (survey of 2026-12-08; released 2026-12-08 and 2026-12-09)

The maintainer owns the siblings, so what bhava needs from them is fixed at the source and shipped as a release that
bhava re-pins (`[deps.<lib>] tag`, `cyrius deps --features <all>`, then P12 and `p9_bundles.py --all --check`); bhava
carries no workaround for them. Cyrius and the stdlib keep the pin rule and the §10 ledger. Each library below was
surveyed at its locked tag and every item re-checked by an independent verifier (M0 part 3b, bite 2).

**Released; the re-pin is pending.** The maintainer tagged every release in the list below on 2026-12-08 and
2026-12-09, and ushma 2.0.1 besides (bodh copies its tanh from ushma). Across the releases the tables are `const`
string literals (no static data, one stored copy across the vendors), signaling NaNs are quieted, and each library
lists bhava as a Cyrius consumer. Measured on x86_64 ELF in the siblings' release work, not yet in bhava: mastishk's
own static data 67,528 → 6,152 B, jivanu's program 45,960 → 12,424 B and sangha's 67,800 → 9,656 B. Which of the
list's other items each release holds is checked at the re-pin (not pinned). `cyrius.cyml`, `cyrius.lock` and
`scripts/vendor_crmath.py` (kimiya 2.0.1) still pin the surveyed tags, and the re-pin is the next step after bite 2's
commit (below; state.md, Next). Until then P9 holds the core plus physiology and the core plus neuroscience as recorded
L10 exceptions (`L10_CROSSINGS`, `SHAPE`).

**The tables (L10).** At the pinned tags, each of the six siblings that carry kimiya 2.0.1's correctly rounded tables
holds them as writable `i64[N]` globals, 33,512–53,152 B each. The static-data advisory counts every one, and DCE
keeps them all, so core plus physiology (137,480 B) and core plus neuroscience (132,952 B) cross the 131,072 B line.
As `const` string literals the same bytes cost no static data, and cycc stores identical literals once, so the seven
copies (bhava's included) collapse into one. Measured at 6.7.18: three copies of a 48 KB table as arrays print the
advisory (a 225,888 B binary); as `const` strings, none (129,880 B, the size of one copy); `&T` on such a const is
refused, so a stale read cannot compile. kimiya's checker found the math bit-identical and the same speed on the three
targets. The copies set the order: kimiya, then pramana (sangha copies kimiya from pramana's tag), then the six
siblings; bhava's own `scripts/vendor_crmath.py` follows at the re-pin.

Each library's tagged release, then what it needs, as surveyed (bhava's milestone in parentheses):

- **kimiya 2.0.2**: tables as `const` string literals (all six siblings, L10); quiet a signaling NaN argument
  (`x + x`, including `pow(sNaN, ±0)` and `pow(+1, sNaN)`), which retires bhava's wrappers (ADR 010 Decision 5);
  document the vendored surface (the five `_km_` internals `src/crf32.cyr` calls, their out layouts and error bounds)
  as a contract, with a test that calls them by name; bhava as a consumer. Later, at 3.0: prefix its 215 bare public
  fns (`decay_constant` and `q_value` collide with tanmatra's).
- **pramana 2.0.2**: re-vendor kimiya 2.0.2 (sangha's source).
- **sharira 2.1.2**: re-vendor; the Debug escape table (14,560 B, vendored from pravash) as a string literal too; core
  plus physiology falls to about 70 KB (M10). Docs: bhava 3.0 as a consumer; crates.io 1.x stays for bhava 2.x
  (secureyeoman). Keep `body_mass_to_bmr`'s Kleiber 3.5 when 2.2 revisits allometry, or make the change opt-in.
- **mastishk 2.0.2**: re-vendor; the Debug escape table as a string literal; core plus neuroscience falls to about
  71,624 B (M10). ADR 005 promises a `gen.py --f32` class F model of 1.3.0 that does not exist (bhava ADR 009 row 24
  relies on it): correct the ADR or build it. A static-data gate step; the planned `exp` cache not as a static table.
  Docs: consumer; crates.io 1.3.x not yanked.
- **jantu 2.0.2** (2.1.0 to come): re-vendor (5 `&` reads); `tests/bhava_compat.cyr` transcribes bhava 2.0.0, not
  2.1.0: 262 rows give NaN where 2.1.0's `clamp_or` gives a neutral value (re-transcribe, or retire it; plan §6.2
  cites it). The f64 tier (`jnt64_`, M8 → 2.1.0) for bhava 3.1.0's instinct bridge (M12). Docs: consumer.
- **bodh 2.0.2**: re-vendor (2 `&` reads); `base_level_activation` runs about 9× 2.1.0's recorded bench (five
  correctly rounded pows; a d = 0.5 fast path); 33.7 KB of JSON code kept by DCE through addresses taken in dead fns;
  label the memory, cognition and psychometrics rows its port plan promised; flag bhava's 11 called items in the 2.1
  and 2.4 roadmap changes (2.1 moves `base_level_activation` near B = 0; a 2.4 deprecation would make bhava's calls
  warn). Optional: an f64 `cronbachs_alpha` for bhava 3.1.0. Docs: consumer, L1.
- **sangha 2.0.2**: re-vendor through pramana (1 `&` read); three 1,025-entry lookup tables (24,600 B, one unused by
  bhava) cut to what the exact paths need, same bits (sociology has the least room after the two crossings:
  15,912 B). Optional: `sng_adjacency_clear` / `reserve`, borrowed-game Shapley documented, a scratch release,
  `out == input` accepted by the contagion steps. Docs: the migration guide's bhava section is 2.0.0's
  (`emotional_convergence`).
- **jivanu 2.0.3**: re-vendor (1 `&` read). Docs: bhava 3.0 as a Cyrius consumer of its 4 functions; close port-plan
  step 14.
- **tanmatra 2.1.0** (a minor): `SimulationClock` and `TimeContext` (M10's atomic_time bridge; D11, L8): settle the
  struct form first (`TmTimeContext` with an append-only kind enum, not bare `time_context_*` fns), transcribe exactly
  (infallible constructors), and decide whether they are JSON exchange types (bhava's two round-trip tests compare
  values). Its roadmap reserves 2.1.0 for atomic structure: pick the slot. Its internal callers of `decay_constant`
  should call a private name; prefix the 185 bare names at 3.0 with 2.x aliases. Optional: a table-free clock
  profile. Docs: bhava is Cyrius now.

bhava's own side, the re-pin (pending): move each `[deps.<lib>] tag` to its release, re-vendor and re-lock with every
feature (`cyrius deps --features <all>`), bump `KIMIYA_TAG` in `scripts/vendor_crmath.py` (it gathers the `const`
tables; the long literal lines need a lint answer), drop the sNaN wrappers (ADR 010 Decision 5), re-record P9's `SHAPE`
and `L10_CROSSINGS` (P9's `--check` fails until it is), re-run P12 and `p9_bundles.py --all --check`, and correct L10
and CLAUDE.md's advisory note. Found in the survey but bhava's own work: an ADR 009 row for sangha's ascending
trimmed-mean sum, ADR 010's note that 2.1.0's siblings ran on the `libm` crate, and the bridge's staging when an out
pointer aliases a sangha input.

## Reference tooling

Python 3 (standard library only) and MPFR (`libmpfr.so.6`) through ctypes. No Python packages and no Rust.

## The Rust crate (frozen)

2.1.0's crate dependencies (serde, thiserror, chrono, tracing, reqwest, rusqlite, serde_json, criterion) are recorded
in `rust-old/Cargo.toml` and in this file's history. None of them is carried (port plan §4.4); nothing builds the
crate, so nothing about them is watched.
