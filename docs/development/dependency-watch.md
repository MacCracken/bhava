# Dependency Watch

Status tracking for all direct dependencies of the Cyrius port. Last reviewed: 2026-12-09 (cyrius 6.7.18, M0 part 3b,
the sibling re-pin).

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
| bayan | 1.11.1 | 1.11.2 | JSON (D6), from M1b | L7: `JSON_OPT_KEEP_DUPLICATES`; invalid UTF-8 and raw control bytes refused in strings. 1.11.2 also changes what P4 pins at 1.11.1 (port-parity.md §14.11): an integer's range, `-0`, `1e400` |
| sakshi | 2.5.10 | 2.6.2 (2.7.0 unreleased) | logging (D12), from M1a | L6: `sakshi_span_enter_at(level, …)`, a level-gated span |
| patra | 1.16.6 | 1.17.1 (2026-12-11) | `BhvPatraStore` (D8), M9 | L9 (first half): an over-length `STR` literal refused; L18; L32 (an id holding a NUL); **L39** (an INSERT lost after a rollback) |
| ganita | 1.2.15 | 1.3.0 | not used | L1: an opt-in correctly rounded tier (kimiya's set is vendored meanwhile) |

patra 1.17.0 also frees in `patra_close` the WAL path each `patra_open` of 1.16.6 keeps on the bump heap (L18; probe
P3, port-parity.md §14.9). patra is an optional dependency too (below).

patra 1.17.1 (2026-12-11, a deep audit) is the reason to move that pin soon. bhava stands in for what its own calls can
reach (L39). It can't stand in for these, which 1.16.6 has and a store would meet only when something else fails: a
write-ahead log cut short by a full disk restores fewer pages than it should; a page that can't be read is taken for the
one read before it; a lock wait that a signal interrupts goes ahead without the lock; and a commit can be undone by the
next statement when the directory turns read-only during a transaction.

ganita's correctly rounded tier, read at its tag 1.5.0 (not run), vendors kimiya 2.0.1 (its `src/crmath.cyr` names
2.0.1, 9cb3936), whose kernels return a NaN argument unchanged (`src/crmath.cyr:539` for exp, for example). Since ganita
1.3.2 its public binary64 `_cr` names pass each result through `_gcr_api_quiet` (`src/crmath_api.cyr:89`), which quiets
a signaling NaN with its sign and payload kept, so `exp`, `ln`, `sin` and `cos` give kimiya 2.0.2's bits there. Its
`pow` still gives 1 for pow(x, ±0) and pow(+1, y) before any signaling-NaN test (`src/crmath.cyr:1522–1523`), where
kimiya 2.0.2 and glibc 2.44 give a quiet NaN. So L1's swap to ganita's tier needs the signaling-NaN test back in
`_bhv64_cr_pow` (ADR 010 Decision 5 and 6), or a ganita pow that makes it. `cr_verify.py`'s quiet-NaN gate would refuse
the swap otherwise: at the re-pin, a scratch copy with kimiya 2.0.1's code behind the forwarders failed it.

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
and runs every sibling item 2.1.0's bridges name, tanmatra's TimeContext and SimulationClock included; probe P9
(`scripts/p9_bundles.py`) measures each one's size and the static-data advisory (port-parity.md §14.6, §14.7). Probe P10
reads patra's handle layout: P10-04.06, P10-06.03 and P10-07.01 and .08 compare handles' descriptors through patra's
`DB_FD` (patra.cyr:6066) to show that `patra_close` released them, and P10-06.04 checks that the field differs between
two live handles (port-parity.md §14.8). A pin move re-checks that `DB_FD` still holds the descriptor.

| Library | Tag | Commit (`cyrius.lock`) | Feature | Precision | Used for |
|---|---|---|---|---|---|
| jantu | 2.1.0 | `3ce7cd9` | `instinct`; `instinct64` (`[deps.jantu64]`, `dist/jantu-f64.cyr`) | f32 + f64 tiers | creature behavior — drives, survival, stress |
| bodh | 2.0.2 | `0605e74` | `psychology` | f64 | psychology math — affect, memory, cognition, psychometrics |
| sangha | 2.0.2 | `8528dcd` | `sociology` | f64 | sociology math — contagion, networks, influence, coalitions |
| sharira | 2.1.2 | `6a39e0a` | `physiology`; `physiology64` (`[deps.sharira64]`, `dist/sharira-f64.cyr`) | f32 + f64 tiers | body/biomechanics — fatigue, muscle, gait, balance |
| jivanu | 2.0.3 | `5ffbbd2` | `microbiology` | f64 | microbiology — SIR/SEIR, metabolism, pharmacokinetics, immune |
| mastishk | 2.0.2 | `a64482f` | `neuroscience` | f64 | neurotransmitters (2.1.0 used its f32 1.x state; class F (3)) |
| tanmatra | 2.1.0 | `0ffe307` | `atomic_time` | f64 | atomic time; `TmSimulationClock`, `TmTimeContext` (D11, L8) |
| patra | 1.16.6 | `efa2e34` | `store` | — | `BhvPatraStore` (D8, ADR 013), M9; the stdlib's own release |

Each tag above is the one `cyrius.cyml` pins, and each commit the one `cyrius.lock` records. Since the sibling re-pin
(2026-12-09) the seven siblings' tags are their repair releases (below), and each `lib/<sibling>.cyr` has the sha256
of its tag's `dist/<sibling>.cyr` (checked at the re-pin). tanmatra 2.1.0 has `SimulationClock` and `TimeContext` as
`TmSimulationClock` and `TmTimeContext` (its ADR 0008), so every call of 2.1.0's atomic_time bridge links: P12 calls
the twelve items its bodies, doc examples and tests name (plan §10, L8; port-parity.md §14.6). The gate holds their
linking and printed values; that each item is called, not read as the field of the same name, holds by review.

Three more releases reach bhava without a `[deps]` entry. kimiya 2.0.2 (tag `2.0.2`, commit `a4e70e2`) is vendored:
`scripts/vendor_crmath.py` (`KIMIYA_TAG`) copies its correctly rounded exp, ln, pow, sin and cos into
`src/crmath_data.cyr` and `src/crmath.cyr`, and its `--check` re-derives both from the tag (CI fetches kimiya at the
same tag, `.github/workflows/ci.yml`, and a `gates.sh` step fails when the two differ; port-parity.md §13). pramana
2.0.2 (`1b34d37`) and ushma 2.0.1 (`34682f4`) reach bhava only inside the bundles that copy from them: sangha's takes
kimiya's code through pramana; jantu's, bodh's and jivanu's take pramana's `log1p` (bodh's its `log2` too) beside
kimiya's own; and bodh's takes its tanh from ushma (each bundle's header names the tag and commit).

## Sibling repairs (survey of 2026-12-08; released 2026-12-08 and 2026-12-09; re-pinned 2026-12-09)

The maintainer owns the siblings, so what bhava needs from them is fixed at the source and shipped as a release that
bhava re-pins (`[deps.<lib>] tag`, `cyrius deps --features <all>`, then P12 and `p9_bundles.py --all --check`); bhava
carries no workaround for them. Cyrius and the stdlib keep the pin rule and the §10 ledger. Each library below was
surveyed at the tag bhava then locked, and every item re-checked by an independent verifier (M0 part 3b, bite 2).

**Released and re-pinned.** The maintainer tagged every release in the list below on 2026-12-08 and 2026-12-09, and
ushma 2.0.1 besides (bodh copies its tanh from ushma). Across the releases the tables are `const` string literals (no
static data, one stored copy across the vendors), signaling NaNs are quieted, and each library lists bhava as a Cyrius
consumer. Measured on x86_64 ELF in the siblings' release work: mastishk's own static data 67,528 → 6,152 B, jivanu's
program 45,960 → 12,424 B and sangha's 67,800 → 9,656 B. Since the re-pin (2026-12-09), `cyrius.cyml` and
`cyrius.lock` pin the released tags (the table above) and `scripts/vendor_crmath.py` vendors kimiya 2.0.2. No P9 set
prints the static-data advisory any more, and P9's `L10_CROSSINGS` is empty (port-parity.md §14.7). Checked at the
re-pin: kimiya's tables and its signaling-NaN quieting (port-parity.md §5), every sibling's copy of kimiya 2.0.2's
tables (the same bytes as bhava's in all six; bodh, jivanu and sangha hold four of the six) and tanmatra 2.1.0's clock
types (P12, port-parity.md §14.6). The list's other items are not checked at the re-pin (not pinned).

**The tables (L10).** At bite 2's tags, each of the six siblings that carried kimiya 2.0.1's correctly rounded tables
held them as writable `i64[N]` globals, 33,512–53,152 B each. The static-data advisory counted every one, and DCE kept
them all, so core plus physiology (137,480 B) and core plus neuroscience (132,952 B) crossed the 131,072 B line. At
the re-pin's tags they have 22,904 B and 24,760 B of static data on x86_64 ELF, and `full` 55,152 B (P9). As `const`
string literals the same bytes cost no static data, and cycc stores equal literal bytes once, so the seven copies
(bhava's included) collapse into one. (Measured at the re-pin: the seven bridges' string pool is 480,795 B on ELF
with bhava's math layer, in the real tree, and without it, on P9's empty program; each of bhava's six tables occurs
once in every P9 gate binary. Measured, not gated.) Measured at 6.7.18: three copies of a 48 KB table as arrays print
the advisory (a 225,888 B binary); as `const` strings, none (129,880 B, the size of one copy); `&T` on such a const is
refused, so a stale read cannot compile. kimiya's checker found the math bit-identical and the same speed on the three
targets. The copies set the order: kimiya, then pramana (sangha copies kimiya from pramana's tag), then the six
siblings; bhava's own `scripts/vendor_crmath.py` followed at the re-pin.

Each library's tagged release, then what it needs, as surveyed (bhava's milestone in parentheses):

- **kimiya 2.0.2**: tables as `const` string literals (all six siblings, L10); quiet a signaling NaN argument
  (`x + x`, including `pow(sNaN, ±0)` and `pow(+1, sNaN)`), which retires bhava's wrappers (ADR 010 Decision 5);
  document the vendored surface (the five `_km_` internals `src/crf32.cyr` calls, their out layouts and error bounds)
  as a contract, with a test that calls them by name; bhava as a consumer. Later, at 3.0: prefix its 215 bare public
  fns (`decay_constant` and `q_value` collide with tanmatra's). *At the re-pin: bhava vendors 2.0.2, and the five f64
  names' tests are gone with the same bits; `_bhv_cr_powf` keeps its binary32 test, which kimiya cannot make once
  `f32_to` has quieted the sNaN (port-parity.md §5).*
- **pramana 2.0.2**: re-vendor kimiya 2.0.2 (sangha's source).
- **sharira 2.1.2**: re-vendor; the Debug escape table (14,560 B, vendored from pravash) as a string literal too; core
  plus physiology falls to about 70 KB (M10; at the re-pin 69,720 B before bhava re-vendored its own tables from
  kimiya 2.0.2, and 22,904 B after, P9's). Docs: bhava 3.0 as a consumer; crates.io 1.x stays for bhava 2.x
  (secureyeoman). Keep `body_mass_to_bmr`'s Kleiber 3.5 when 2.2 revisits allometry, or make the change opt-in.
- **mastishk 2.0.2**: re-vendor; the Debug escape table as a string literal; core plus neuroscience falls to about
  71,624 B (M10; at the re-pin 71,576 B before bhava re-vendored its own tables, and 24,760 B after, P9's). ADR 005
  promises a `gen.py --f32` class F model of 1.3.0 that does not exist (bhava ADR 009 row 24 relies on it): correct
  the ADR or build it. A static-data gate step; the planned `exp` cache not as a static table.
  Docs: consumer; crates.io 1.3.x not yanked.
- **jantu 2.1.0** (pinned at M12's bundles part, 2026-12-12; its f32 bundle is 2.0.2's but for the version line): re-vendor (5 `&` reads); `tests/bhava_compat.cyr` transcribes bhava 2.0.0, not
  2.1.0: 262 rows give NaN where 2.1.0's `clamp_or` gives a neutral value (re-transcribe, or retire it; plan §6.2
  cites it). The f64 tier (`jnt64_`, jantu's M8, shipped in 2.1.0) serves bhava 3.1.0's instinct bridge. Docs: consumer.
- **bodh 2.0.2**: re-vendor (2 `&` reads); `base_level_activation` runs about 9× 2.1.0's recorded bench (five
  correctly rounded pows; a d = 0.5 fast path); 33.7 KB of JSON code kept by DCE through addresses taken in dead fns;
  label the memory, cognition and psychometrics rows its port plan promised; flag bhava's 11 called items in the 2.1
  and 2.4 roadmap changes (2.1 moves `base_level_activation` near B = 0; a 2.4 deprecation would make bhava's calls
  warn). Optional: an f64 `cronbachs_alpha` for bhava 3.1.0. Docs: consumer, L1.
- **sangha 2.0.2**: re-vendor through pramana (1 `&` read); three 1,025-entry lookup tables (24,600 B, one unused by
  bhava) cut to what the exact paths need, same bits (at bite 2's tags sociology had the least room after the two
  crossings, 15,912 B; at the re-pin it has 10,200 B of static data, 120,872 B under the line). Optional:
  `sng_adjacency_clear` / `reserve`, borrowed-game Shapley documented, a scratch release, `out == input` accepted by
  the contagion steps. Docs: the migration guide's bhava section is 2.0.0's
  (`emotional_convergence`).
- **jivanu 2.0.3**: re-vendor (1 `&` read). Docs: bhava 3.0 as a Cyrius consumer of its 4 functions; close port-plan
  step 14.
- **tanmatra 2.1.0** (a minor; checked at the re-pin, 2026-12-09: it holds the struct form with an append-only
  `TmTimeContextKind`, infallible constructors, no JSON codec (its ADR 0008, decision 3), the 2.1.0 slot with atomic
  structure moved to 2.2.0, a private `_tm_decay_constant` for its own callers, the 3.0 prefixing in its roadmap's
  Names section, a table-free `src/clock.cyr` with no profile of its own, and bhava listed as a Cyrius consumer in
  its roadmap and port plan, per its CHANGELOG's 2.1.0 entry): `SimulationClock` and `TimeContext` (M10's
  atomic_time bridge; D11, L8): settle the struct form first (`TmTimeContext` with an append-only kind enum, not bare
  `time_context_*` fns), transcribe exactly (infallible constructors), and decide whether they are JSON exchange types
  (bhava's two round-trip tests compare values). Its roadmap reserves 2.1.0 for atomic structure: pick the slot. Its
  internal callers of `decay_constant` should call a private name; prefix the 185 bare names at 3.0 with 2.x aliases.
  Optional: a table-free clock profile. Docs: bhava is Cyrius now.

bhava's own side, the re-pin (done 2026-12-09 in the working tree; state.md): each `[deps.<lib>] tag` moved to its
release, re-vendored and re-locked with every feature (`cyrius deps --features <all>`); `KIMIYA_TAG` in
`scripts/vendor_crmath.py` moved to 2.0.2 (it gathers the `const` tables, and each literal line's `#skip-lint` is the
lint answer: cyrlint reports 0 warnings); the sNaN tests dropped from the five f64 names (ADR 010 Decision 5;
`_bhv_cr_powf`'s binary32 test kept); P9's `SHAPE` and `L10_CROSSINGS` re-recorded (no set prints the advisory); P12
re-run (127 lines on three targets) and `p9_bundles.py --all --check` (117 builds, 0 problems). L10 is resolved.
CLAUDE.md's advisory note names no crossing, so its rule stands; it gains one sentence: P9's `--check` fails any core,
one-bridge or store build that prints the advisory, except a crossing `L10_CROSSINGS` records.

Found in the survey, and bhava's own (each re-read at the re-pin in the files named; read, not run):
- **sangha's trimmed mean.** 2.1.0's `sociology::wisdom_of_crowds(…, "trimmed")` (sociology.rs:406–413) calls sangha
  1.1.0's, which for n ≥ 10 keeps the middle values with two `select_nth_unstable_by` calls and sums them in the order
  those leave (sangha `src/collective.rs:293–307` and `src/math.rs`'s `mean`, at tag 1.1.0), an order Rust's
  implementation chooses. sangha 2.x sums the kept values in ascending total order (its ADR-005 row 9, since 2.0.0), so
  the sum's last bit can differ. ADR 009 row 35.
- **jantu's `dominant_instinct`.** 2.1.0's `compat::instinct_layer_score` (compat.rs:229–233) takes jantu 1.2.0's
  `dominant_instinct` (`src/instinct.rs:264–270`), a `max_by` over `partial_cmp(…).unwrap_or(Equal)`: a comparison
  with a NaN counts as equal, and `max_by` then keeps the later element, so a NaN priority wins or loses by its place.
  jantu 2.x ranks a NaN below every number and equal to another NaN (its ADR 002 row 10, since 2.0.0). With
  priorities [0.8, NaN], 2.1.0's score is 0.0 (the NaN, through `clamp_or`), where jantu 2.x picks 0.8. ADR 009 row
  36.
- **the `libm` crate.** 2.1.0 depends on its seven siblings with `default-features = false`
  (`rust-old/Cargo.toml:51–69`). bodh 1.1.0, jantu 1.2.0, sangha 1.1.0 and tanmatra 1.2.1 each depend on `libm`
  (0.2.16 in `rust-old/Cargo.lock`; sharira 1.2.0, jivanu 1.1.0 and mastishk 1.3.0 do not). bodh's, jantu's and
  sangha's `src/math.rs` take std's float methods only under their `std` feature, which 2.1.0 leaves off, and
  tanmatra calls `libm::` directly. So the transcendentals those four computed in 2.1.0's build were the `libm`
  crate's, not glibc's. Class F (1)'s glibc model (`scripts/oracle/libm_model.py`) describes 2.1.0's own calls, not
  those bridges' sibling results, which it lists as not modelled. The tanmatra items 2.1.0's bridge calls compute no
  transcendental (tanmatra `src/bridge.rs` at 1.2.1). ADR 010, Context (*What the siblings call*) and Decision 4.
- **the bridge's staging** when an out pointer aliases a sangha input (M10).

## Reference tooling

Python 3 (standard library only) and MPFR (`libmpfr.so.6`) through ctypes. No Python packages and no Rust.

## The Rust crate (frozen)

2.1.0's crate dependencies (serde, thiserror, chrono, tracing, reqwest, rusqlite, serde_json, criterion) are recorded
in `rust-old/Cargo.toml` and in this file's history. None of them is carried (port plan §4.4); nothing builds the
crate, so nothing about them is watched.
