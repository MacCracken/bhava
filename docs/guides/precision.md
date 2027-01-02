# Choosing a precision: the f32 tier or the f64 tier

bhava 3.1.0 ships every module twice, from one source (ADR 012; port plan D1):

| | f32 tier (3.0.0, `dist/bhava.cyr`) | f64 tier (3.1.0, `dist/bhava-f64.cyr`) |
|---|---|---|
| Names | `bhv_*`, `Bhv*`, float constants `BHV_*` | `bhv64_*`, `Bhv64*`, float constants `BHV64_*` |
| Floats | f32, 2.1.0's types; a function returns its f32 as bits in an `i64`, bound with `var r: f32 = …` | f64; a function returns a typed `f64` |
| Results | 2.1.0's formulas in 2.1.0's order, every operation and transcendental correctly rounded to binary32 | the same formulas in the same order, correctly rounded to binary64 |
| JSON | f32 text, byte-compatible with 2.x both ways | f64 text; 2.x documents still read, each number as the binary64 nearest its text (ADR 009 row 28) |
| Bridges | `dist/bhava-<feature>.cyr` | `dist/bhava-<feature>64.cyr`; `instinct64` and `physiology64` take jantu's and sharira's f64 bundles |
| 2.1.0's drift (below) | kept, as 2.1.0 has it | gone, but for a few decimal ties |

Enum members, error codes and integer constants (`BHV_*`) are the same in both tiers. The f64 islands of 2.1.0 (actr,
curves, rhythm, circadian, the decay half-life, the bridges' f64 sides) compute the same binary64 values in both.
Both tiers give the same bits on every target (x86_64 Linux, x86_64 Windows, aarch64 Linux). Each is replayed against
its own golden rows, the formula evaluated with every operation correctly rounded at its precision: 338,607 rows for
the f32 tier and 165,432 for the f64 tier, every one at 0 ulp.

## Which to take

- **The f32 tier** when you exchange data with bhava 2.x or a consumer of 2.1.0's types, when you need 2.x's JSON byte
  for byte, or when you want 2.1.0's results, its drift included.
- **The f64 tier** for long sessions (a mood polled every frame for hours, millions of preference outcomes), small
  rates and small steps, and anything near the stalls below; and to sit beside the f64 science stack (bodh, sangha,
  jivanu, mastishk, tanmatra).
- **Both** (`dist/bhava-dual.cyr`) when one program needs both, for example to compare them. Never include two of
  bhava's tier bundles together (`dist/bhava.cyr` and `dist/bhava-f64.cyr`): each holds the shared files, which would
  then be defined twice. Likewise, a program never takes jantu's or sharira's f32 and f64 bundles together.

## What changes between the tiers: class F (2)

`scripts/oracle/f2_tiers.py --report` pairs each f32-tier golden row with the f64-tier row of the same function on the
same input values, and compares their outputs (measured, never gated: plan §6.1). Measured at M12 (2026-12-12):

- **Rows.** Of the f32 tier's 165,427 rows in the 42 modules both tiers have, 74,823 pair with an f64 row (inputs
  both can hold: binary32's specials, integers, round fractions, enums, texts); 275,755 float outputs are compared.
- **Float outputs.** A single operation's result moves by at most half a binary32 unit, the f32 tier's own rounding:
  the newtypes, the classifiers' inputs, most bridge functions. A result built from many operations moves by more,
  each rounding of the f32 tier adding up: `derive_mood_baseline` up to 28 binary32 units, the environment's
  modifiers 32, sentiment `analyze` 15, the environment's temperatures 361 units (absolute 3.5e3 on values near 1e8).
  Where the exact result is near zero, the f32 tier keeps a residue of its own rounding (up to 1.9e-7 absolute in
  `NatalChart::manifest` and `apply_aspects`, 7e-8 in `to_ocean`) that the f64 tier cancels much further; the relative
  difference is large there and means nothing.
- **Flips: 62.** A discrete result that differs between the tiers:
  - 60 are a value past binary32's range: 50 JSON numbers (`1e39`, or `3.4028236e38`, which rounds up), which the
    f32 tier reads as ∞ and the f64 tier keeps; 2 decay half-lives set beyond the range; and 8 relationship-graph
    queries over such values (±∞ where the f64 tier keeps ±1e39, and two averages where ∞ − ∞ gives the f32 tier a
    NaN and the f64 tier 0).
  - `action_tendency` on the mood (0.25, −0.5, 0, 0.75, −0.125, 1.0): a tie between two tendencies that the f32 tier's
    rounding settles as Approach and the f64 tier as Confront.
  - `conviction` after 400 reinforcements: the f32 tier's belief stops growing after 143 (at 1 − 2⁻²²), the f64
    tier's after 333 (at 1 − 2⁻⁵¹), probe P6's stall (P6-11).
- **Texts.** 53 rendered texts differ: a float's JSON text (serde_json's shortest digits of the f32 value and of the
  f64 value) and `{:.N}` renderings that a moved value carries past a rounding boundary.

## The f32 tier's drift (probe P6)

Binary32 has 24 bits. In a stateful update, a step below a threshold rounds back to the state it started from, so the
update stops, and well before that it runs at the wrong rate. 2.1.0 has these, and the f32 tier keeps them: 3.0 does
not change 2.1.0's arithmetic (ADR 012 Decision 1, plan D15). Probe P6 measured each on 2.1.0's formulas
(`scripts/p6_drift.py`; ADR 012, "What f32 costs", holds the tables), and its library half
(`scripts/probes/p6_drift.cyr`, 3.1.1) runs all 163 of its sessions on both tiers on the three targets: every value of
every frame is the model's, bit for bit, so the figures below are the library's. Among them:

- **Mood decay** (`apply_decay`): the decay factor is narrowed to binary32. Where it rounds to 0 the call's decay is
  lost, not deferred (at a one-minute half-life, every Δt up to 2 µs), and well above that the factor's relative
  error reaches 2⁻²⁵ / factor: 3% at 1 µs and a one-second half-life. A mood with a one-day half-life polled every
  second drifts by up to 2.3e-4.
- **Decay stops short of the baseline** by ulp / (2 · factor): 0.25 at a one-day half-life and 60 Hz.
  `bhv_mood_vector_fade` (3.2.2, ADR 017) has neither: from a mood that is kept, it gives the exact one at any time.
- **Belief conviction** stops at 1 − 2⁻²² after 143 reinforcements (the f64 tier at 1 − 2⁻⁵¹ after 333).
- **Preference learning**: a million outcomes leave a valence 5.6e-4 off, each update's rounding a growing share of
  its shrinking step.
- **Damping**: the sub-step plan can differ from the exact one at a plan tie (1.6e-2 at ζ 0.3, ω 30, dt 0.1 s).

The f64 tier loses no decay from 1 µs at half-lives up to a week, stays within 2e-11 elsewhere (the rhythms within
1.2e-10, their phase limited by binary64 itself), and **flips at a few decimal ties** where the f32 tier and the
decimal texts agree: flow at build rate 0.100 enters a tick late; the damping plan departs from the decimals' in 1,361
of 144,000 tie-grid cases (the f32 tier's in none); the first halving at a one-hour half-life and 1 s steps takes a tick
more. A test that counts ticks at such a tie can need a tier-specific expectation.

The decay at sub-ulp factors is on the 3.2.x model-accuracy backlog (roadmap), with its own ADR then.

## Moving from one tier to the other

Rename functions, types and float constants (`bhv_` → `bhv64_`, `Bhv` → `Bhv64`, a float `BHV_` → `BHV64_`), retype
your float variables (an `# f32` function's bits become a typed `f64`), and take the f64 bundles. The f64 tier writes
f64 text; the stored documents it reads, 2.x's included, become the binary64 nearest their text (a 2.x `0.1` loads as
binary64 0.1, not as binary32 0.1 widened). Your results then move as class F (2) above describes.

## Not measured

- Two pieces of P6's library half are the probe's copies of code the library runs inline: damping's sub-step plan and
  flow's effective thresholds. Damping's and flow's sessions hold each copy to the library's `step` and `tick`;
  P6-05's plan grid and P6-10.03's threshold bounds read the copies alone.
- Inputs only one tier can hold: the 90,604 f32 rows whose inputs the f64 tier's builders drew at binary64 pair with
  no f64 row.
