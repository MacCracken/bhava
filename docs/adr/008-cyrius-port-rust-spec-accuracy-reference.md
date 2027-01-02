# 008 — Port to Cyrius: Rust 2.1.0 is the functional spec, accuracy is the reference, f32 first

## Status: Accepted

**Date:** 2026-12-05 (the maintainer accepted D1–D19 as written: "Accept all"). Recorded at M0 on 2026-12-07, when
the start gate was met.

## Context

AGNOS libraries are moving from Rust to Cyrius. bhava 2.1.0 (tag `2.1.0`, `de03300`, on crates.io 2026-12-05) has
just been through a full P(-1) audit, so the code to be ported is the corrected one:
- ADR 007's non-finite input policy (`clamp_or`, NaN-rejecting `set`, NaN-safe decay and blend);
- invariants enforced on deserialization (capacity ≥ 1, oversized collections truncated, values sanitized);
- `_at` simulation-clock variants that apply owed decay first;
- non-compounding `environment_adjusted` / `brain_adjusted`;
- damping sub-steps capped at 1,024 per call; active causes capped at 64.

It is the largest port in the family so far: 11,237 library code lines in 60 files (*corrected 2026-12-07 from 11,239,
which counted mood/mod.rs's two test-wiring lines*), 549 public functions and methods, 121 public serde types (128 with
the private `…Raw` helpers; *clarified 2026-12-07*), 17 features, 1,487 tests and 170 benchmarks. Most of its risk is
text, time and state, not numerics: Unicode tokenization in sentiment, prompt and description text built byte for byte,
RFC 3339 timestamps in stored JSON, and SQLite storage.

Every sibling port (bodh, jantu, jivanu, sangha, mastishk, sharira) began without a Rust oracle, and the maintainer
asked for the same here (2026-12-05): "Rust is Functionality and We are porting away from the language, so don't
force any dependency to it.... Accuracy is the oracle".

Three things set bhava apart:

- **Seven Cyrius dependencies at mixed precisions.** jantu is f32 (its f64 tier is unreleased) and sharira ships an
  f32 and an f64 tier; bodh is f64 except its psychometrics item matrix (f32); jivanu, sangha, mastishk and tanmatra
  are f64. Of the five bridges to f64 siblings, bhava widens its f32 inputs at two (psychology, sociology) and
  narrows results with `as f32` at four (those two, microbiology, neuroscience), as 2.1.0 does; atomic_time is f64
  throughout, and physiology (sharira, f32) narrows only its own f64 `ln` (ADR 012; *clarified 2026-12-07*).
- **Consumers wait on both sides.** agnosai (Cyrius) has a `null` hole shaped like bhava's traits; secureyeoman
  (Rust) persists bhava 2.x JSON, which 3.0 must read back.
- **A wall clock inside the library.** 4 `Utc::now()` call sites in library code, all in mood/types.rs (15
  occurrences in `src/`; *corrected 2026-12-07*). `stimulate` and `apply_trigger` have `_at` twins since
  2.1.0; the constructors and five functions that reach the clock through them do not (ADR 014 tests each path by
  structure).

**The start gate (D18).** The maintainer set it on 2026-12-05: "We will wait until sharira is port complete before
starting the port". sharira's port completed with both tiers released together, as **2.1.0** (2026-12-05) and then
**2.1.1** (2026-12-06); no 2.0.0 tag was cut. Its f32 tier, which the `physiology` bridge calls, is in both, so the
gate is met, and bhava's 3.1.0 f64 bridge has sharira's f64 tier already. On 2026-12-07 the maintainer confirmed every
dependency ported and started the port on cyrius 6.7.18.

## Decision

bhava becomes a Cyrius library, and **everything ports**: every module, feature, serde type, test, benchmark and the
example. A feature leaves 3.0's scope only for a reason written against the language review (plan §1.2). The plan of
record is [`docs/development/bhava-port-plan.md`](../development/bhava-port-plan.md).

- **Rust 2.1.0 is the functional spec.** It moves to `rust-old/` as tagged and is read as text only. It says which
  functions, types, constants, defaults, guards, check orders, events and tests exist. It is never compiled, run,
  linked or edited, and the maintainer deletes it after 3.0.
- **Accuracy is the reference.** A golden value is the spec's formula, in the spec's operation order, evaluated with
  every operation and every transcendental correctly rounded at its precision (MPFR). No golden value is "what Rust
  printed". *(Since 3.2.1, 2027-01-01: a blended mood and the compatibility are their formula's exact value, rounded
  once; [ADR 016](016-two-results-rounded-once.md).)*
- **No Rust in the tooling, from the start.** Generators, models, ledgers and probe references are Python: the
  standard library plus MPFR (`libmpfr.so.6`) through ctypes. No Rust toolchain is pinned, and
  `rust-old/Cargo.lock` stays untracked.
- **The stdlib is used at the toolchain's pin.** The maintainer, 2026-12-07: "many of the stdlibs are being updated
  for future foldin - only use what is currently pinned and insure any filings upstream are not already resolved."
  bhava takes the libraries cyrius 6.7.18 vendors (bayan 1.11.1, sakshi 2.5.10, patra 1.16.6, ganita 1.2.15), never
  a newer upstream release. A gap the pin has but upstream has already resolved keeps its local stand-in and gets a
  ledger note naming the release that fixes it; it is not filed again.
  *(Since 3.2.0, 2026-12-26, the pin is cyrius 6.7.24, which vendors bayan 1.11.7, sakshi 2.7.1, patra 1.17.3 and ganita
  1.5.1. Every gap filed or noted in the ledger is closed at that pin, and the stand-ins went with it; plan §10 says row
  by row what bhava uses now.)*
- **Functional parity is gated four ways**, without running Rust:
  - surface parity: every public item and derive has a counterpart or an ADR 009 row;
  - the Rust test ledger: 1,487 of 1,487 tests (how the tests of items the port does not carry count is a proposal
    awaiting the maintainer's confirmation: ADR 009, plan §6.2; *noted 2026-12-07*);
  - invariants checked in both implementations (plan §6.2): mood components finite and within [−1, 1], capacities
    never exceeded, decay monotone toward baseline, `DampedResponse` finite for any `dt`, JSON round trips to
    identical bytes for every value its reader keeps (ADR 011; *clarified 2026-12-07*);
  - the published reference scenarios (OCC, Plutchik, Big Five, ACT-R, Hatfield, Yerkes–Dodson, Kuppens) and the
    consumers' call shapes.
- **The decisions D1–D19 (plan §0.2) are accepted as written.** In short:
  - **D1:** both precisions, f32 first. 3.0.0 is the f32 tier (`bhv_*`): 2.1.0's types, f64 islands included, every
    operation and transcendental correctly rounded to the precision it runs in. 3.1.0 adds the f64 tier (`bhv64_*`),
    generated by `scripts/gen_f64.py`. ADR 012 records the two tiers.
  - **D2:** the golden corpus is generated, never committed; its digests are.
  - **D3:** two implementations (the Python model and the port) plus the ported tests, the reference scenarios and
    the invariants.
  - **D4:** `bhv_` / `Bhv` / `_bhv_` / `BHV_`, and `bhv64_` / `Bhv64` / `_bhv64_` / `BHV64_`. Enum members, error
    codes and integer constants are shared as `BHV_*`. No identifier under `~/Repos` used any of them (2026-12-05).
  - **D5:** `[lib]` is the core bundle; each bridge is a bridge-only bundle under its Rust feature name; `[lib.store]`
    adds patra; `[lib.full]` takes everything; `tracing` is `-D BHV_TRACING`.
  - **D6:** hand-written JSON codecs on bayan; the f32 tier byte-compatible with 2.x documents both ways, for every
    value its reader keeps (*clarified 2026-12-07*). ADR 011.
  - **D7:** `BHV_ERR_*` codes, append-only, and a `BhvError` record whose Display text matches 2.1.0 byte for byte.
    `Network(reqwest::Error)` is not carried.
  - **D8:** `trait BhvStore` (native `trait` + `dyn`) and `BhvPatraStore` on patra; a one-time `.db` migration through
    Python's stdlib `sqlite3`. ADR 013.
  - **D9:** `BhvTime {secs, nanos}` with chrono 0.4.45's RFC 3339 text (selah's `rfc3339.cyr`). ADR 014.
  - **D10:** generated Unicode tables pinned to Rust 1.100's Unicode version: full lowercase with SpecialCasing and
    Final_Sigma, Alphabetic, Numeric, White_Space, and an ASCII fast path. ADR 014.
  - **D11:** tanmatra is asked for `SimulationClock` and `TimeContext`; bhava carries a `BhvTimeContext` stand-in under
    `UPSTREAM(L8)` if tanmatra has not shipped them by M10.
  - **D12:** sakshi + `lib/log.cyr`, the variable `BHAVA_LOG`, 2.1.0's span names, and a level-gated `_bhv_span`.
  - **D13:** `_eq` for every `PartialEq` derive and `_clone` for every owner; `Debug` is not carried.
  - **D14:** owned record arrays and arenas; insertion order for intuition's scratch map; one stable merge sort with
    NaN keys in a specified order. (The plan's `HashSet<TraitKind>` occurs only in a test module, so no bitmask is
    needed.)
  - **D15:** 2.1.0's breaking "v3.0 deferred" items fold into 3.0; its model-accuracy items wait for 3.2.x.
  - **D16:** consumers first: traits at M2 (agnosai), then mood, identity and sentiment; the bridges last (M10).
  - **D17:** `scripts/oracle/spec_facts.py` freezes every fact the tooling reads from `rust-old/` at M0. *Done at M0
    part 2b (2026-12-07): the record is `scripts/oracle/spec_facts.txt` (373 facts; 380 from 32 readers after M0
    part 2c added the text and time sites), which the tooling reads by default; `BHAVA_SPEC=check` reads `rust-old/` instead and requires the record's answers, and
    `spec_facts.py --check` proves the record current while `rust-old/` exists.*
  - **D18:** M0 begins once sharira is tagged (met; see Context).
  - **D19:** secureyeoman stays on crates.io `bhava = "2"`; 2.1.0 is the final Rust release.
- **Parity classes** (plan §6.1): A exact; B arithmetic at 0 ulp; C transcendental at 0 ulp against MPFR at the
  precision the operation runs in (binary64 in an f64 island, in either tier; ADR 010); D iterative (none planned); T
  trajectory; F measured, not gated. A class is never widened to make a row pass.
- **The spec is frozen.** Where 2.1.0 is wrong, the port does it right, and an ADR 009 row records the divergence.
  There is no Rust 2.2.

## Consequences

- **Positive**
  - The project verifies itself with Cyrius, Python and MPFR only.
  - The reference is the right answer, not one implementation's bits: every transcendental gives the same bits on
    x86_64 ELF, x86_64 PE and aarch64, which 2.1.0 on glibc could not.
  - Consumers keep 2.1.0's types and JSON in 3.0.0, and get an f64 option in 3.1.0.
  - agnosai is unblocked at M2, before most of the library lands.
- **Negative**
  - The Python model and the port are two readings of the same Rust text, so a shared misreading would pass. The ported
    tests, the invariants and the reference scenarios guard against it.
  - An f32 result comes back as bits in an `i64`, because Cyrius refused `: f32` return types; a consumer binds it to a
    `var r: f32`. *(Cyrius accepts them since 6.7.23. The bits stay the form of the public API: changing a return type
    would break every 3.x consumer.)*
  - bhava owns things it did not own in Rust: generated Unicode tables and a UTF-8 decoder, an RFC 3339 reader and
    writer, a stable sort, a vendored correctly rounded math layer, a level-gated span, and an f64-tier generator.
    Each is an `UPSTREAM(Ln)` stand-in that lasts until its upstream ships at the pin (plan §10). *(At 3.2.0,
    2026-12-26, the pin has them all. The tables, the decoder, the sort, the math layer and the span's gate are the
    stdlib's now. The RFC 3339 reader and writer stay, because chrono's are not the stdlib's (ADR 014), and so does the
    generator (ADR 012).)*
  - Old `.db` files need a one-time migration (D8).
  - Correctly rounded transcendentals cost more than the 6.7.18 builtins: 45–154 ns per call in sharira's M0 timing
    (2026-12-02, cyrius 6.7.18), about 2.2–4× the builtins (ADR 010); measured, not gated.
- **Neutral**
  - secureyeoman stays on crates.io bhava 2.x until it ports (D19). The other crates.io dependents are Rust releases
    of crates that have since ported or moved on (plan header; *corrected 2026-12-07: the first text kept kiran on
    2.x as well*).
  - The roadmap's model-accuracy backlog moves to 3.2.x, and its future features to 3.3 onward.
  - ADRs 009–014 are written during M0.

## Alternatives considered

- **f64 only** (mastishk's D1). Rejected: it suits the f64 dependencies and agnosai's f64 scoring, but changes every
  type bhava exchanges and every stored 2.x JSON document (secureyeoman's saved state). The f64 tier gives the same
  accuracy as an option.
- **f32 only.** Rejected: long mood and damping sessions keep f32 drift, with no way out. *Corrected 2026-12-07: D1's
  first text, recorded here, said "mood and rhythm simulations"; 2.1.0's rhythm and circadian code keeps no f32 state
  between calls (ADR 012).*
- **A Rust oracle, retired later** (rasayan and pramana as they began). Rejected: both removed it, it defines correct
  as what Rust printed, and the maintainer ruled out Rust in the tooling.
- **Start before sharira was tagged, everything but `physiology`.** Rejected by the maintainer (D18).
- **A newer stdlib library than the pin** (bayan 1.11.2, sakshi 2.6.x, patra 1.17.0, ganita 1.3.0, released upstream
  on 2026-12-07). Rejected by the maintainer: they are being prepared for a later fold-in, and bhava builds against what
  6.7.18 vendors. *(The fold-in came with the pin: 6.7.24 vendors later releases of all four, and 3.2.0 uses them.)*
