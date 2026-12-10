# Bhava — Claude Code Instructions

> **Core rule**: this file is **preferences, process, and procedures** — durable rules that change rarely. Volatile
> state (current version, module counts, port progress, test counts, consumers) lives in
> [`docs/development/state.md`](docs/development/state.md). Do not inline state here.

## Project Identity

**Bhava** (भाव — Sanskrit: emotion/feeling/state of being) — Emotion and personality engine — traits, mood,
archetypes, sentiment, relationships, appraisal

- **Type**: Flat library (Cyrius), ported from the Rust crate 2.1.0; the port ships as 3.0.0 (f32 tier) and 3.1.0
  (f64 tier)
- **License**: GPL-3.0-only
- **Language**: Cyrius. The toolchain is pinned in `cyrius.cyml` `[package].cyrius`
- **Version**: `VERSION` at the project root is the source of truth. Don't inline the number here
- **Functional spec**: bhava 2.1.0 (tag `2.1.0`), frozen at `rust-old/`. It says *what* to port. It is read as text:
  never compiled or run, never edited, never re-released. The maintainer deletes it after 3.0
- **Reference**: accuracy (ADR 008). Every golden value is the spec's formula, in the spec's operation order,
  evaluated with every operation and transcendental correctly rounded at its precision (MPFR). It is never any
  implementation's printed bits, and no Rust is run anywhere
- **Precision**: two tiers, f32 first (D1). The **f32 tier** (`bhv_*`) is hand-written and keeps 2.1.0's types, its
  f64 islands (actr, the bridges, rhythm, circadian, curves, the decay half-life, belief's evidence ratios and ages,
  intuition's activation signals, `evict_min`'s scores) included. The **f64 tier**
  (`bhv64_*`, 3.1.0) is generated from it by `scripts/gen_f64.py` and never edited by hand
- **Plan of record**: [`docs/development/bhava-port-plan.md`](docs/development/bhava-port-plan.md), with the ADRs in
  [`docs/adr/`](docs/adr/)
- **Standards**: [First-Party Standards](https://github.com/MacCracken/agnosticos/blob/main/docs/development/applications/first-party-standards.md) · [First-Party Documentation](https://github.com/MacCracken/agnosticos/blob/main/docs/development/applications/first-party-documentation.md)

## Consumers

SecureYeoman (agent personalities), joshua (NPC emotions), agnosai (crew personality), hoosh (response sentiment
analysis). agnosai (Cyrius) waits on the port's traits (M2); secureyeoman (Rust) stays on crates.io 2.x until its own
port (D19). The current list is in `state.md`.

**Depends on**: the Cyrius stdlib as 6.7.18 pins it (bayan, sakshi + log, patra for `[lib.store]`); the seven sibling
libraries, each optional behind its bridge's Rust feature name (D5): jantu, bodh, sangha, sharira, jivanu, mastishk,
tanmatra.

## Quick Start

```sh
cyrius deps                                   # resolve dependencies (vendors lib/)
cyrius build src/main.cyr build/bhava         # compile
cyrius test                                   # run tests/*.tcyr
cyrius bench                                  # run benchmarks
cyrius audit                                  # fmt, lint, docs, tests, bench
```

The reference tooling lands in M0 (`scripts/oracle/`; Python only: the standard library plus MPFR through ctypes, and
glibc through ctypes in `libm_model.py` alone, measured and never gated; plan §5 step 5). It reads `rust-old/` only
through the spec's facts (D17): every reader of the spec is a recorded fact in `scripts/oracle/spec_facts.txt`, and the
tools answer from that record by default. `BHAVA_SPEC=check` reads `rust-old/` instead and requires the record's
answers; `spec_facts.py --check` proves the record current while `rust-old/` exists. A new reader of the spec is a
fact, recorded by `spec_facts.py --freeze` after review, never a direct read. Generated files are never edited by hand:
constants, the `<module>_data.cyr` tables, the golden corpus (`tests/golden/`, never committed; its digests are),
`spec_facts.txt`, P6's record (`scripts/p6_drift.expected`, written by `p6_drift.py --record`), the vendored primitives
and printers, and everything under `src/f64/` and `tests/f64/`.

## Development Process

### P(-1): Scaffold Hardening (before any new features)

0. Read the roadmap, the port plan, the CHANGELOG and the open issues — know what was intended before auditing what
   was built
1. Test + benchmark sweep of existing code
2. Cleanliness check (below)
3. Get baseline benchmarks
4. Internal deep review — gaps, optimizations, security, logging/errors, docs
5. External research — domain completeness, missing capabilities, best practices, world-class accuracy
6. Cleanliness check — must be clean after review
7. Additional tests/benchmarks from findings
8. Post-review benchmarks — prove the wins
9. Repeat if heavy

### Cleanliness check

```sh
cyrius fmt --check <files>
cyrius lint <files>
cyrius vet src/main.cyr
cyrius doc --check <files>      # every public fn documented
cyrius build src/main.cyr build/bhava
cyrius test                     # must be warning-free, not just passing
cyrius test --bounds
cyrius bench
cyrius coverage --exec          # target ≥ 80 % (it counts functions)
cyrius distlib --all && cyrius distlib --check
cyrius deps --locked
cyrius audit                    # never pipe it through tail: you would read tail's exit status
```

From M0 step 8, `bash scripts/gates.sh` runs all of the above, the reference-side checks and the parity corpus on
three targets (x86_64 ELF, PE, aarch64), one at a time. Wine truncates output and still exits 0, so the gate reads
the summary lines, and each target's test log must equal ELF's. It checks the lock before anything resolves (a build
re-vendors `lib/`), verifies the bundles with `distlib --check` (`--all` is the developer's repair, never the gate's),
and keeps every step's log in `build/gates/steps/`. CI runs it whole, qemu and wine and the sibling checkouts
included: CI is the gate. `bash scripts/gates.sh --ci` is only for a host without qemu or wine.

`cyrius test` must be **warning-free**. The float type diagnostics are warnings, not errors, and each one is a bug:
- *f32 arithmetic with a non-f32 right operand* (an f64 literal or value, or an integer read as f32 bits)
- *f64 arithmetic with a non-f64 right operand*
- *integer arithmetic with an f64 right operand*
- *an integer stored into an f64/f32 slot* (only for a value that is wholly one integer literal or a literal's
  negation, or one integer const or enum member, whose value is nonzero with magnitude below 2^52, stored into a
  variable (declared, assigned or a typed global's initializer), a fn's parameter, a field (a struct literal's too) or
  an element; a float parameter's default refuses any such integer value, `(7)`, `3 + 4` and `-K` included; anything
  else keeps its bits silently: an integer variable, `(7)`, `3 + 4`, `-K`, a value of 0 or of magnitude 2^52 or
  more, a literal returned or stored through a `*f64`'s `*v`, a literal passed to a builtin's float parameter
  (`f64_sqrt(4)` is 2^-536; `f64_from(7)`, whose parameter is an integer, converts); P0F-07, P0F-08)
- *comparison mixes f64 and integer* (an f32 right of an f64 too: `d < x`)
- *assigning non-pointer to typed pointer* (often a byte offset about to be scaled)

The compiler's *large static data* advisory is accepted only in `[lib.full]` builds (plan §1.2 row 14, L10); the core
bundle and each bridge-only bundle must never print it. Probe P9 (`scripts/p9_bundles.py`, port-parity.md §14.7)
holds the rule on the three targets, for `[lib.store]` too: its `--check` fails any core, one-bridge or store build
that prints the advisory, except a crossing `L10_CROSSINGS` records. A bundle that prints it anyway goes to the
maintainer (L10); until it is resolved, P9 records the crossing exactly (`L10_CROSSINGS`, `SHAPE`), and §14.7 names
each one.

### Work Loop / Working Loop (continuous)

1. Work phase — one module-sized part at a time, in the plan's milestone order (§7: M1a → M1b → M2 → M3, then M4–M10)
2. Cleanliness check
3. Test + benchmark additions: golden parity rows, trajectories (class T), the invariants (§6.2), reference
   scenarios, JSON round trips, the Rust tests ported, consumer call shapes, bench twins
4. Run benchmarks, recorded against the Rust record (`docs/benchmarks-rust-v-cyrius.md`)
5. Internal review — performance, memory (no allocation in the hot paths), security, throughput, correctness, and a
   surface-parity diff against `rust-old/src/`
6. Cleanliness check — must be clean after audit
7. Deeper tests/benchmarks from audit observations
8. Run benchmarks again — prove the wins
9. If audit heavy → return to step 5
10. Documentation — CHANGELOG, `state.md`, roadmap, the port plan's tracking table (§13)
11. Version check — `VERSION`, `cyrius.cyml` (`${file:VERSION}`) and the zugot recipe in sync
12. Return to step 1

### Task Sizing

- **Low/Medium effort**: Batch freely — multiple items per work loop cycle
- **Large effort**: Small bites only — break into sub-tasks, verify each before moving to the next. Never batch large items together
- **If unsure**: Treat it as large. Smaller bites are always safer than overcommitting
- Each verified milestone part ends with a summary and a request to commit before the next part starts

### Refactoring

- Refactor when the code tells you to — duplication, unclear boundaries, performance bottlenecks
- Never refactor speculatively. Wait for the third instance before extracting an abstraction
- Refactoring is part of the work loop, not a separate phase. If a review (step 5) reveals structural issues, refactor before moving to step 6
- Every refactor must pass the same cleanliness + benchmark gates as new code

## Key Principles

### Porting and reference

- **Everything ports.** Every Rust module, feature, test, doc example, benchmark and example gets a Cyrius
  counterpart. A feature leaves 3.0's scope only for a reason written against the language review (plan §1.2): a
  capability 6.7.18 lacks, a measured cost, or nothing to test against. Before calling something a language limit,
  grep `lib/`, the Cyrius docs and the sibling ports' `src/`, and **compile a probe on the installed toolchain**; then
  show the evidence and ask.
- **Cyrius-native, not Rust-shaped.** Rust is the functional spec, not the design. Port each capability the way a
  Cyrius library builds it, using stdlib and sibling idioms, and record the Cyrius form in an ADR.
- **The Rust code is frozen.** `rust-old/` is never edited and never re-released; there is no Rust 2.2. Where 2.1.0 is
  wrong, the port does it right, and an ADR 009 row records the divergence.
- **Accuracy is the reference** (ADR 008).
  - The correctness bar is the accurate value of the source's algorithm at its precision, within the tolerance class
    the port plan (§6) assigns.
  - Two implementations must agree on every row: the Python model (`scripts/oracle/gen.py`, written from the Rust
    text *before* the Cyrius module) and the Cyrius port.
  - **No Rust in the tooling**: no cargo step, no Rust crate, no Rust binary.
- **2.1.0's behavior, not its model backlog.** 3.0 matches 2.1.0, including the model-accuracy items its roadmap
  deferred; each of those lands in 3.2.x with its own ADR (D15).
- **Transcribe stateful, iterative and order-sensitive code exactly**: the same operation order, caps, tolerances and
  tests as the source — decay, damping sub-steps and their 1,024 cap, the 64-cause cap, eviction, float sums' order
  and `−0.0` seed, comparator order in every stable sort. An algebraically equal rewrite is not a transcription.
- **Rust NaN semantics are load-bearing** (ADR 007's policy). Use the port's NaN-semantic `min` / `max` / `clamp` and
  `clamp_or`, never the stdlib's `f64_min` / `f64_max`, which differ on NaN.
- **Text is byte for byte.** Every prompt, description, Display text, Markdown profile and JSON document matches
  2.1.0's bytes (class A). Unicode case and properties come from the generated tables (D10), never the stdlib's
  simple 1:1 lowercase.
- **Stdlib-first, at the pin.** Use what the pinned 6.7.18 stdlib provides (math, sakshi, log, bayan, freelist, …),
  never a newer upstream release of a stdlib library. Where the pin falls short, use a local stand-in marked
  `UPSTREAM(Ln)` with a ledger row (plan §10). Before drafting an upstream issue, check that the target repository has
  not already resolved it (its open and archived issues, its CHANGELOG, unreleased work included); a gap resolved
  upstream but not yet in the pin gets a ledger note, not a filing.
- **Accuracy over glibc parity.** Transcendentals are correctly rounded and give the same bits on every target.

### The two tiers

- **Only the f32 tier's module files are written by hand for one tier.** `src/f64/` and the transformed tests and
  benches come from `scripts/gen_f64.py`; fix the f32 source or the transform, never the output. The **shared files**
  (ADR 012 Decision 5: `crmath_data.cyr`, `crmath.cyr`, `crf32.cyr`, `mathx.cyr`, `constants.cyr`, and `fmtf.cyr`,
  `error.cyr`, `logging.cyr`, `json.cyr`, `owned.cyr`, `time.cyr`, `ucd.cyr`, `text.cyr` as they land, and every
  `src/<module>_shared.cyr` and `_data.cyr`) are never transformed: they hold precision-free code or hand-written
  `_bhv_` / `_bhv64_` pairs, or are generated by their own script. A module's precision-free part (its enums, their
  codecs, its integer constants) is its `_shared.cyr`: a tier module declares no `const`, `enum` or `#define`. A shared
  name that holds or takes f32 comes with its `_bhv64_` twin. Every tier module, `_shared.cyr` and `_data.cyr` is in a
  `[lib…]` bundle.
- **f32 conventions** (they keep the transform mechanical):
  - every float literal is `f32_from(<decimal>)` (a decimal with its point: `f32_from(7.0)`, never `f32_from(7)`,
    which is 0), a typed `f32` local or global, or a generated bit pattern. A bare decimal may initialize, be assigned
    to or be passed for a typed f32 (the compiler rounds it through binary64, as `f32_from` does); right of an operator,
    or returned by an `# f32` fn, it is `f32_from(<decimal>)`. A chain of decimals is no bare decimal: the compiler
    computes `0.1 * 0.1` in binary64 and rounds it once into an f32 variable, parameter or element (0x3C23D70A, where
    Rust's f32 arithmetic gives 0x3C23D70B: P0F-07.89–.91), so write `f32_from(0.1) * f32_from(0.1)` (P0F-07.92);
    `gen_f64.py` refuses the chain. Bit patterns are generated
    (`src/constants.cyr`), never a hex literal in a tier module or its suite;
  - every f32 result is returned as its bits in an `i64` (Cyrius refuses `: f32` return types), and every caller binds
    it with `var r: f32 = …`. The `# f32` marker ends a one-line signature (`fn …(…): i64 {  # f32`), in suites,
    benches and fuzz harnesses too: an unmarked helper's f32 result is beyond `gen_f64.py`'s sight;
  - a float's byte size is `sizeof(f32)`, never 4, and floats live in element-typed arrays (`f32[N]`, `*f32`), never a
    raw `var buf[N]`: the transform cannot see a literal size, so the f64 twin would get half the buffer;
  - a suite compares two floats bit for bit with `_bhv_total_key(a) == _bhv_total_key(b)`, which reads the same in
    both tiers; exact bit patterns belong in the golden corpus (`load32`, hex and a float's address in `load*` are
    refused);
  - every transcendental goes through the vendored correctly rounded set (`crf32.cyr` at binary32);
  - widen only with the math shims: an f32 assigned or passed to an f64 copies the bits silently;
  - the f64 islands are written in f64 from the start and call the f64 tier's own names, which the transform never
    renames. Rust's `as f64` / `as f32` between an island and f32 code are an exact widen and a round-to-nearest
    narrow, the only crossings an f32-tier module may write;
  - names are `bhv_` / `Bhv` / float `BHV_`; enum members, error codes and integer constants are shared `BHV_*` (D4);
  - in a tier module's comments the bare word `f32` is the tier's precision: `gen_f64.py` writes `f64` for it in the
    twin, except in a path or a file name (`-f32-`, `/f32`, `f32/`). It refuses Rust's cast `as f32` inside a code span
    (`` `as f32` ``, a double-backtick span too; each span tested alone), which may cite the spec (the same in both
    tiers) or write this tier's arithmetic in Rust's notation, and a comment that pairs the precisions in either order
    (`f32 and f64`, `an f32 into an f64`, `f32-to-f64`, `f32 => f64`, `` `f64` and `f32` ``, `the f32's bits and the
    f64's`: joined by and, or, to, into, vs, versus, `&`, an arrow (`-`, `=` or `~` repeated with `<` before, `>`
    after or both, as `->`, `-->`, `<=>`, `~>`, or one character of Unicode's Arrows block or its long arrows, as `→`,
    `⇒`, `⟶`), or a hyphenated -to-, -and-, -or- or -vs-, an article or none on either side). Both rules read a
    paragraph of full-line comments as one text, so a span or a pairing wrapped across lines is refused too. Name a
    crossing by its shim (`_bhv_narrow`) and the formats binary32 and binary64. Prose that means binary32 in both tiers
    by the bare word ("has no f32"), a pairing worded otherwise (`f32, not f64`) or joined by an operator that is no
    arrow (`f32 + f64`), and a span or a pairing that runs from a comment after code into the next line still pass,
    and their twins say f64: write binary32;
  - an f32 local's 8-byte slot keeps the whole word it was given (a boxed word's upper bits, an integer product);
    arithmetic reads its low 32 bits and writes a clean word (P0-12.09, P0-11.01).
- **f32 hygiene.** An f32 left operand reads its right operand's low 32 bits: `x * 0.5` is 0 and only warns. Write
  `x * f32_from(0.5)` or use a typed f32. Never `const K: f32` (refused); use a typed global `var`.
- **Comparisons too, and silently.** `x < 0.5` on an f32 `x` compares against the f64 literal's low 32 bits (+0), with
  **no warning** (probe P1-04.40; an f32 compared with an f64 literal does not warn). Every literal operand of an f32
  comparison is `f32_from(<decimal>)` or a typed f32, including the right side of `==`, `<`, `>=` and friends.
- **Most mixed-precision forms are silent.** Measured at 6.7.18 (port-parity.md §9), these compile with no warning,
  most with a wrong value, and `gen_f64.py --check` refuses each in tier code and, but for their bit idioms, in the
  hand-written shared files (`x`: f32, `d`: f64, `n`: i64):
  - an integer beside a float: `x < 1`, `x < n`, `x > K` (an integer const), `n * 2 < x`, `n & 1 < x`, `n * x`;
  - an f32 beside an f64 (`x < d`), and a bare literal in a parenthesized or chained operand (`(a + b) < 0.5`) or
    beside a `*f32`'s deref (`*v < 0.5`);
  - a slot crossing: `var e: f64 = x` and `var w: f64 = a * b` copy the bits; `var f: f32 = d` narrows (write
    `_bhv_widen` / `_bhv_narrow`, so every crossing is explicit);
  - a wrong-typed return: a `: f64` fn returning an f32, an `# f32` fn returning an f64, a `: i64` fn returning an
    f64;
  - an untyped `var u = …;` of anything but a name, a field, a float const or a `: f64` call (`-x`, `(x)`, `v[i]`, `*v`,
    `a * b`, `1.0 / 3.0`, a builtin's result): `u` is an integer, holding a float's word (`var y: f32 = u` keeps its low
    32 bits: P0F-09.16); a module-level global given a typed float global's name keeps that type (P0F-09.17–.18), and
    one given a float const's name is an integer (P0F-09.19–.20), where a local's copy is an f64 (P0F-09.03);
  - `%` on a float, and a truth test of one (below);
  - a float stored through an address with no pointer type (`*v = x`, `*(v) = x`, `*t.p = x` through an untyped field
    `p`, `*(v + 4) = x`, `*(p + 4) = x`, `*(4 + p) = x` or `*((p) + 4) = x` on `var p = alloc(16);` or a pointer's
    untyped copy (`var p = q;`, `var p = f(r);` of a `: *f32` fn), `*g = x` on an untyped global
    `var bhv_g = alloc(16);`; `v` an untyped parameter or local), through an integer pointer (`*v = x`, `v[0] = x`,
    `*(v + 1) = x`, v a `*i64`) or by store64 (`store64(p, x)`): the store writes 8 bytes, so an f32 overwrites the f32
    after it (P0F-10.10–.15, .17–.23, .26, .32); declare `v: *f32`. A deref of a parenthesized address on a typed
    pointer, or of a `: *T` fn's result, is its element: `*(q + 1) = x`, `*(1 + q) = x`, `*f(r) = x` and
    `*(f(r) + 1) = x` store the element's 4 bytes (P0F-10.28–.30). In a hand-written shared file, store32 of an f64
    writes its low 32 bits (P0F-10.31);
  - a typed pointer beside a float, its deref forgotten (`x < q` reads q's low 32 bits as a binary32: P0F-01.22);
  - a chain of float literals beside an f32, in parentheses or as a const (`x < (1.0 / 3.0)` and `x < K` on
    `const K = 1.0 / 3.0;` or `= 1.0 - 0.25;` read the binary64's low 32 bits: P0F-01.23–.24, .28), and a const
    given a negative float literal or a float const's name, negated or not (`x < K` on `const K = -0.5;`, `x < B` on
    `const B = A;` or `= -A;`, A = 0.5: P0F-01.25–.27);
  - an integer into a float slot keeps the integer's bits: an integer variable (`var e: f64 = n`, `e = n`, `g(n)`
    for an f64 or f32 parameter, `p.s = n`, `S { .., n, .. }`, `v[0] = n`, `*v = n`, `return n` from a `: f64` or
    `# f32` fn); a value the diagnostic does not judge (`(7)`, `3 + 4`, `-K`, a literal, its negation or a const of
    magnitude 2^52 or more); a literal returned from a `: f64` fn or stored through a `*f64`'s `*v`; a literal passed
    to a builtin's float parameter (`f64_sqrt(4)` is 2^-536, `f64_floor(7)` is +0; `f64_from(7)`, whose parameter is
    an integer, is 7.0) (P0F-07, P0F-08); and a `: i64` call's result (`var f: f32 = _bhv_to_u32(x);`,
    P0-12.07–.09), a `*i64`'s element or deref, a comparison's or `!`'s 0 or 1, in parentheses or not, an integer
    chain in parentheses or led by a parenthesized group (`(n & 1)`, `(n - m) / 2`, `(n > 0) + (m > 0)`), `~n`, an
    i64 stored through a `*f32`'s parenthesized address or a `: *f32` fn's result (`*(q + 1) = n`,
    `*(f(r) + 1) = n`), and a pointer whose deref is forgotten (`var e: f64 = f(r);` keeps the address's bits)
    (P0F-07.73–.75, .77–.88). `gen_f64.py --check` refuses each, 0 and a struct literal's field included: convert at
    every crossing, with `f64_from(n)` for an f64 and `_bhv_of_int(n)` (Rust's `n as f32`) for an f32. Never
    `f32_from(n)`: it reads the integer's bits as a binary64, so `f32_from(7)` is 0 (P0F-07.38–.40); `gen_f64.py`
    refuses it.

  `gen_f64.py --check` types an untyped parameter, an untyped struct field, and an untyped global given an integer
  literal or an integer chain of literals and integer names (`= -7;`, `= 3 + 4;`, `= BHV_K;`: P0F-01.21), as the
  integers the compiler takes them for (P0F-01.20, P0F-05.20, P0F-07.68–.69); an untyped global given a typed f32's or
  f64's bare name as that type (P0F-09.17–.18), one given anything else as no typed pointer (a float stored through it
  is refused, P0F-10.23; one given a float, a chain of float literals or a float const's name is refused, untyped-float:
  P0F-09.16, .19–.20); a const given a chain of float literals as an f64 (P0F-01.24, .28), and one given a float const's
  name, negated or not, as that float (P0F-01.26–.27); a `: *T` fn's result as its typed pointer (P0F-10.29–.30); and an
  untyped local as the compiler does: a typed float's or integer's copy, a float const and a `: f64` fn's call keep
  their type (a pointer's copy is untyped: P0-01, P0F-10.15, .32), a struct literal gives its struct, a call it has no
  signature for leaves it unknown, and any other value makes it an integer. In a slot's value a known fn's integer
  result is an integer too; as an operator's operand (`x < bhv_n()`) it is not seen. An untyped parameter beside a float
  (`x < n`, `n * x`) or into a float slot is refused by name: declare its type (`n: i64`, then convert). The
  hand-written shared files (every shared file no script generates or vendors, `main.cyr` and each `_shared.cyr`
  included) get the same check but accept three forms there: a value bound untyped in a fn (a module-level global given
  a float untyped is refused), a float's address into `load*` / `store*`, and a bit idiom into a float slot. A bit idiom
  is a hex literal given whole; f32_from's result or a load of a float's address (`load64(&x)` of an f32 or f64,
  `load32(p)` through a `*f32`); a word fn's call; a bit chain that holds one of these calls or a bit local; or a bit
  local or bit parameter. A hex literal inside a chain is no float's bits (`n & 0xFFFF_FFFF`, `n | 0x1`). Refused there:
  a declared integer, an untyped parameter that is no bit parameter (every parameter of a fn another file names
  included), a decimal literal, any other fn's result, a load of any other address (`load64(p + 8)` through a `*i64`, an
  untyped pointer's `load32(q + 4 * k)`), a chain on no float's bits, a bit local later given an integer or whose
  address is taken, an f32 passed to store64 and an f64 passed to store32. An integer field of a float's bits
  (`(load64(&x) >> 52) & 0x7FF`), a word fn's integer key or integer return beside its bit return, and a copy of a bit
  local made in a loop before the local is given an integer read as bit idioms and pass (port-parity.md §14.10).

  Some forms do warn (port-parity.md §9), and `gen_f64.py --check` refuses them too. Arithmetic warns when its right
  operand's type is not its left's, literal or not (`x + 0.25`, `x + n`, `d + n`, `x < 0.5 * a`); an integer left of
  an f32 (`n * x`) is the silent exception. A comparison warns when an f64 stands left of a non-f64 (`d < 1`,
  `0.5 < x`, `d < x`; `d < 0` is silent) or an integer left of an f64 (`n < d`). A `*f64`'s deref is an integer
  operand, so `*v < h`, `*v < 0.5` and `*v += a` through one warn and compute on the bits: bind `var y: f64 = *v;`
  or use `v[0]`. No measured comparison with an f32 left operand warns. Duplicates: below, under the toolchain facts.

### Benchmarks and tests

- **Never skip benchmarks.** Numbers don't lie, and the benchmark record is the proof. Speed is measured, not gated:
  every criterion bench gets a Cyrius twin, read against 2.1.0's recorded run (nothing re-runs Rust).
- **Tests + benchmarks are the way.** The coverage target is 80%+ (`cyrius coverage --exec`).
- **Own the stack.** If an AGNOS library wraps an external capability, depend on the AGNOS library.
- **No magic.** Every operation is measurable, auditable, traceable.
- **A descriptor leak check holds several opens at once** and compares them all, never one open's number: descriptors
  (and wine's HANDLE values) are handed out lowest free first, so a leak above a number that is freed again hides from
  a single open (P3-04.14, port-parity.md §14.9).

### Cyrius forms of the Rust rules

- **Enums are append-only**, with explicit values that are never renumbered; this is the Cyrius form of
  `#[non_exhaustive]`. Member names are global, so they carry the `BHV_` prefix. Property functions `match` with an
  `_ =>` arm.
- **`#must_use` on all pure functions**, plus `#pure` where it applies.
- **`#inline` on hot paths** where a benchmark shows it helps.
- **Every public type has JSON codecs and a round-trip test** (the Cyrius form of "serde everywhere"): hand-written,
  byte-compatible with 2.x documents (D6).
- **`str_builder` into caller buffers over temporaries** (Rust's "`write!` over `format!`"); builders are reused,
  since an outgrown buffer is never freed (I/2026-11-13).
- **Borrow pointers over copies** (Rust's "Cow over clone"). State is passed as `p: *T` and called with `&x`, because
  a by-value struct over 8 B is a copy. Results go through out-pointers; an out pointer may alias an input, so every
  input is read before any output is written.
- **Strided record arrays and direct indexing over `hashmap`** (Rust's "Vec arena over HashMap"). Never iterate a
  `hashmap`: its seed is random per process (D14).
- **Bundles for optional stacks** (Rust's feature gates, D5). `[lib]` is the core; each bridge is a bridge-only bundle
  included after the core and its sibling's bundle; `[lib.store]` adds patra; `[lib.full]` takes everything.
- **`tracing` is `-D BHV_TRACING`**: spans and events sit under `#ifdef`, zero cost when off; level-gated by
  `BHAVA_LOG` when on (D12).

### Logging, errors and memory

- **No abort path in library code.** `src/` never uses `+?`, `-?` or `*?` (they exit the process), `assert_fatal`,
  `panic`, `unwrap` or `result_unwrap`. Errors return a value-form `Result` with a `BHV_ERR_*` code, and a `BhvError`
  record carries the payload text whose Display matches 2.1.0 byte for byte (D7).
- **Owned data** lives in freelist-owned record arrays with `bhv_<type>_drop` and `_clone`, names in the owner's
  arena, and growth that returns `BHV_ERR_OUT_OF_MEMORY` instead of aborting. No `vec_push` in `src/`: it aborts the
  process when an allocation fails.
- **No allocation in the hot paths** — `stimulate_at`, `apply_decay`, classify, blend, damping steps.
- **Poison mode does not see a write after free** at the pin: fl_free fills a freed class block with
  `fl_poison_byte()`, but fl_alloc fills it again when it hands it out and never checks the old fill. A suite that must
  see one counts, after each call under test, the class-list blocks whose capacity is not all `fl_poison_byte()`, and
  runs a control that writes one word into the end of a freed block's capacity (found with the stdlib's
  `_fl_capacity`, the block checked to head its class list) to show that the count reads the whole capacity
  (P3-04.05, port-parity.md §14.9). A block freed and taken again within one call is still not seen (not pinned).
- **Wall-clock functions are thin wrappers.** Every `Utc::now()` site has an `_at` twin that takes a `BhvTime`; the
  twin carries the golden rows, and the wrapper is tested by structure (D9).

### Float hygiene (both tiers)

- **Call results as operands** (the rule `gen_f64.py --check` enforces). Bind an `# f32` fn's result to a typed local
  (`var r: f32 = f(x);`) before an operator or comparison uses it: as an operand it is an integer (`f(x) < y` compares
  bit patterns), and bound untyped it stays one. A `: f64` fn's result is typed and may be an operand. A builtin's
  result is a float operand inside arithmetic (`x * f32_from(2.0)`, `d * f64_sqrt(e)`), but never a comparison's whole
  left operand: `f32_from(0.5) < x`, `(f32_from(0.5)) < x` and `-f32_from(0.5) < x` compare integers, and
  `f64_floor(u) < e` takes its argument's type. Bind it to a typed local first.
- The left operand decides the operator's type. Write `0.0 - x` / `x * 2.0` (f64) or `x * f32_from(2.0)` (f32),
  never `0 - x` / `2 * x`.
- Wherever Rust writes a negation `-x`, write unary minus on a typed float, never `0.0 - x`. For x = +0, Rust's `-x`
  is −0 but `0.0 - x` is +0, and a zero's sign shows in class A rows and in JSON.
- Never put hex in a `const`: it is an integer. Write float bit patterns as a typed `var`. A typed float given an
  integer literal, hex or decimal, keeps its bits, and warns *an integer stored into an f64/f32 slot* when the literal
  is nonzero and its value read as a signed i64 has magnitude below 2^52: a positive subnormal's pattern, a negative
  NaN's from 0xFFF0000000000001 up (0xFFF8000000000000 among them), and into a typed f32 every nonzero binary32
  pattern. 0 and a magnitude of 2^52 or more (0xFFF0000000000000, −inf's) are silent (P2's `P2_HEX_SUB` facts,
  P0F-07; an f32's: P0F_07_64). Generated patterns that would warn go through the word idiom (`var y: f64 = _w(bits);`).
- No exponent notation in literals; it is a compile error at the pin. Generated files write decimals positionally.
- **Never test a float for truth** (`if (x)`, `!x`, a chain such as `if (a * b)`, a `while` or `for` condition, an
  operand of `&&` / `||` such as `n > 0 && -x`): it tests the raw bits, so −0.0 is true. Compare explicitly.
- **Never use `%` on float values.** It takes the integer remainder of the bit patterns, silently. Use the port's
  `rem_euclid` (rhythm, circadian).

### Toolchain facts at the pin (plan §1.2; pinned by probe P0, `scripts/probes/p0_lang.cyr` and `p0_forms.cyr`)

A fact that cites another probe (P10, P12) is that probe's. A fact labelled *not pinned* was measured in the runs its
port-parity.md section cites, and no gate re-measures it.

- **`&p.f` is refused** for a field, so a pointer to a nested struct field comes only from a generated address helper,
  never a byte offset written by hand (the refusal's own advice, `p + 40`, lands 40 records on:
  I/2026-12-02-field-offset-advice-is-wrong-for-a-typed-pointer). **`p + n` and `p - n` on a typed pointer step
  `n · sizeof(T)`, not n bytes**, for any integer n (`typed - base` scales `base`); `*T - *T` is an element count; a
  typed pointer copied into an untyped `var u = p;` steps bytes (P0-01).
- **`>>` is the logical shift and `>>>` the arithmetic one.** Rust's `u64 >>` is Cyrius `>>`; Rust's `i64 >>` is
  `>>>`. Wrapping `+` / `*` are the low 64 bits, and `/` truncates toward zero, as in Rust.
- Bind a struct-returning call to a local before storing it into a field (`s.f = g(t.e)` miscompiles).
- Never put an attribute (`#must_use`, `#inline`, `#deprecated`) directly before a `var`, `const`, `struct` or
  `enum`; it attaches to the next fn (P0's `P0_ATTR_*` facts).
- `#inline` takes a body of at most 32 tokens (`return` + a 30-token expression + `;`, or several statements, returning
  or not) with no control flow, loop, `var` or `defer`, in a fn of at most 2 parameters with no `*T` or by-value struct
  parameter and no parameter defaults; otherwise it is ignored with a warning naming the reason, which fails the
  warning-free rule (P0-07). Whether a taken `#inline` inlined shows only in the build's dead-code note.
- Never `alloc_reset`.
- No struct value of any size as a `Result` payload: an 8-byte one's bytes are read back as an address
  (I/2026-11-08), and a 16- or 24-byte one keeps only its first word (P0-10). Return a record's pointer.
- No closures in `src/`: a captured float is untyped (I/2026-11-15), and a captured f32 left of `*` multiplies the bit
  patterns as integers with no warning (P0-11.01). `gen_f64.py` refuses a closure literal (`|x| …`, `|| …`) in a tier
  file and in a hand-written shared file.
- Struct fields cannot be arrays. Use consecutive named fields.
- Generics refuse `f32` as a type argument (I/2026-12-02); that is why the f64 tier is generated, and why `evict_min`
  is one copy per type.
- Cyrius has one global namespace (I/2026-11-11): every name carries bhava's prefix. Two fns of one name warn, and the
  last wins at every call; a fn of another arity and a duplicate `const` (one value or two) are refused. Two enum
  members or constant globals warn when their values differ, and the last wins at every use; equal values are silent.
  A computed global's earlier initializer still runs. Of two structs the **first** wins: a different layout warns, but
  the same size with a field's type changed is silent, and so is an identical struct (P0-09). P12's, not pinned
  (port-parity.md §14.6): two fns warn even when identical, and a duplicate trait is refused; two declarations of one
  global are one storage (two bundles that each declare `var X` share it); identical enums and object-like `#define`s
  are silent, a repeated function-like `#define` is refused, and one in an included file is refused even once; a `var`
  written in the build's entry after a top-level `while` or `for` loop, named as an included file's global, is a second
  storage, with no diagnostic; and a fn in a file marked `private` belongs to that file, so another file's fn of its
  name does not warn.
- **`const fn`, `async fn` and a fn in a top-level block are global fns.** A copy of `const fn f` warns `duplicate fn`
  (P0-09), and an `async fn f` beside a `fn f` is refused. A fn written inside a top-level `if`, `while` or bare `{ }`
  block is a global fn. A top-level statement that ends with a block ends at its `}`, so a fn, var or const after it
  is a top-level one; a struct, enum, impl or trait after any top-level statement is refused (`must come before the
  first top-level statement`) (P12, port-parity.md §14.6, not pinned).
- **A call through a `dyn` passes arguments by position only** (named arguments are refused). A generic or variadic
  member, a member returning multiple values and a member with no untyped `self` first cannot be called through one,
  and an impl taking an 8-byte struct `self` by value cannot form one. `return h.o;` of a dyn field is refused: copy it
  into a local first. A `#deprecated` member warns once at each forming of a dyn from its type, which fails the
  warning-free rule (P10's compile facts, port-parity.md §14.8).
- **Operator levels are not Rust's.** Loosest first: `||`; `&&`; one comparison (a chain is refused); `+ - & | ^`;
  `* / % << >> >>>`; then the prefixes. So `a & b + c` is `(a & b) + c` and `a + b << c` is `a + (b << c)`, where
  Rust groups both the other way, and `!` on an integer is logical (Rust's `!n` is Cyrius `~n`). Parenthesize every
  mix of shift, bit and arithmetic operators when transcribing (P0F-11).
- **A directive's operand is its whole word, and a flag is its hash.** `#ifdef`, `#ifndef` and `#define` read their
  operand to the first space, tab, CR or LF. The preprocessor keys a flag by that word's 64-bit PP_HASH (h · 31 +
  byte), not by the word. So `#ifdef BHV_TRACING;` or `#ifdef BHV_TRACING#x` tests another name and is silently false,
  and two names with one hash are one flag (`#define P12_BB 1` makes `#ifdef P12_Aa` true). Directives count inside fn
  bodies (the preprocessor reads lines, not braces). Only LF ends a line (a `#` after a lone CR starts no directive).
  No arm after a second `#else`, or after an `#elif` that follows the `#else`, is ever compiled (P12, port-parity.md
  §14.6, not pinned).
- Build with `cyrius build`, not raw `cat file | cc5`; the manifest auto-resolves deps. Source files only need project
  includes; no `src/` file includes another (`[lib]` lists them in dependency order).
- `var buf[N]` = N **bytes** inside a fn, not N entries; at top level a bare `var g[N]` reserves N i64 slots (8N
  bytes), so a top-level byte buffer is `var g: u8[N]` (P0-02).

## DO NOT

- **Do not commit or push** — the user handles all git operations (commit, push, tag); this includes `git add`,
  `git mv` and anything else that stages
- **NEVER use `gh` CLI** — use `curl` to GitHub API only
- **Do not modify or delete `rust-old/`** — it is the functional spec, read as text, until the port is done; the
  maintainer deletes it then. No Rust fixes, no Rust releases, and never compile or run it
- **Do not add Rust to the tooling** — no cargo step, crate or binary in `scripts/` or the gates (ADR 008)
- **Do not edit `src/f64/`** or the transformed tests and benches — regenerate them with `gen_f64.py`
- **Do not drop or defer Rust functionality** — everything ports
- **Do not use a stdlib library newer than the toolchain pin** — only what 6.7.18 vendors into `lib/`
- Do not modify `lib/` files (vendored stdlib / dep snapshots)
- Do not hardcode toolchain versions in CI YAML — `cyrius = "X.Y.Z"` in `cyrius.cyml` is the source of truth
- Do not widen a parity tolerance class to make a row pass
- Do not add unnecessary dependencies — keep it lean
- Do not abort or panic in library code
- Do not break backward compatibility without a major version bump
- Do not skip benchmarks before claiming performance improvements
- Do not skip tests before claiming changes work
- Do not commit `build/`, `tests/golden/` (generated; its digests are committed), `rust-old/target/` or
  `rust-old/Cargo.lock`

## Documentation Structure

```
Root files (required):
  README.md          — quick start, features, dependency stack, consumers, license
  CHANGELOG.md       — per-version changes (Added/Changed/Fixed/Removed)
  CLAUDE.md          — this file (development process, principles, DO NOTs)
  CONTRIBUTING.md    — fork, branch, cleanliness check, PR workflow
  SECURITY.md        — supported versions, scope, reporting
  CODE_OF_CONDUCT.md — Contributor Covenant
  LICENSE            — GPL-3.0

docs/:
  development/bhava-port-plan.md   — the port plan of record
  development/state.md             — live state
  development/roadmap.md           — the port, then the post-port releases
  development/port-parity.md       — measured parity baselines and probe results (M0 step 9)
  development/issues/              — upstream drafts and where each was filed (plan §10)
  development/threat-model.md      — attack surface, mitigations
  development/dependency-watch.md  — deps to monitor for updates/CVEs
  benchmarks-rust-v-cyrius.md      — Rust vs Cyrius benchmark record
  adr/NNN-title.md                 — architectural decision records (template.md)
  architecture/                    — module map, data flow, math reference, non-obvious constraints
  guides/                          — task-oriented how-tos
  examples/                        — runnable Cyrius examples (M11)
rust-old/                          — the frozen Rust 2.1.0 crate, its docs, benchmarks, scripts and CI
```

ADR format:
```
# NNN — Title
## Status: Accepted/Superseded
## Context: Why this decision was needed
## Decision: What we chose
## Consequences: Trade-offs, what changes
```

## CHANGELOG Format

Follow [Keep a Changelog](https://keepachangelog.com/):

```markdown
# Changelog

## [Unreleased]
### Added — new features
### Changed — changes to existing features
### Fixed — bug fixes
### Removed — removed features
### Security — vulnerability fixes
### Performance — benchmark-proven improvements (include numbers)

## [X.Y.Z] - YYYY-MM-DD
### Added
- **module_name** — what was added and why
### Changed
- item: old behavior → new behavior
### Fixed
- issue description (root cause → fix)
### Performance
- benchmark_name: before → after (−XX%)
```

Rules:
- Every PR/commit that changes behavior gets a CHANGELOG entry
- Performance claims MUST include benchmark numbers
- Breaking changes get a **Breaking** section with migration guide
- Group by module when multiple changes in one release
- Link to ADR if a change was driven by an architectural decision
