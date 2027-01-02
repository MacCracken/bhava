# 016 — A blended mood and the compatibility are rounded once

## Status: Accepted

**Date:** 2027-01-01 (the maintainer, as gap G16 of salai's port)

## Context

[ADR 008](008-cyrius-port-rust-spec-accuracy-reference.md) makes accuracy the reference: a golden value is 2.1.0's formula with every
operation correctly rounded, in 2.1.0's order. That leaves the formula's own roundings, one for each operation, and in two places
they show:

- **`MoodVector::blend`**, `a + (b - a) * t`, rounds three times. Blending all the way, `t` = 1, does not always give `b`: `a + (b - a)` is not `b`
  in floats. Blending `a` toward `b` by a quarter and `b` toward `a` by three quarters can differ.
- **`PersonalityProfile::compatibility`** and `group_compatibility` take a root of each magnitude, multiply, divide, add and halve: six
  roundings. A profile and its exact opposite have 0.0 by the formula. 223 of 1,000 such pairs had 1.1e-16 in the f64 tier, which an
  `== 0.0` does not see.

salai, the game editor, holds every value it shows to one unit in the last place of the exact result, and repaired both in its own
code. Measured there, in the f64 tier: 396 of 2,000 blended moods and 788 of 3,000 compatibilities were not within it.

## Decision

**Both are the exact value of 2.1.0's formula, rounded once to the tier's format.** Every other function keeps ADR 008's rule.

1. **`_bhv_mix(x, y, t)` and `_bhv64_mix`** (`src/mathx.cyr`) are `x + (y - x) * t` for `t` in [0, 1].
   - binary32: both products are exact in binary64, so the value is the exact sum of three. It is rounded to odd in binary64 and then
     narrowed, which is one rounding.
   - binary64: one fused multiply-add where `y - x` is exact; else the value in two f64s with a bound on its error, where both ends of the
     bound round alike; else the exact sum, in fixed point of 136 digits of 32 bits on the stack.
   - An exact zero keeps the sign that 2.1.0's operations give it, and so does what they make of an infinite or NaN dimension.
     `t` is clamped, and a NaN `t` is 0.0, as before. A difference that overflowed is finite now.
2. **`_bhv_cosine_share(dot, mag_a, mag_b)` and `_bhv64_cosine_share`** are (1 + dot / √(mag_a · mag_b)) / 2. The folds are quarters up to
   15, so they, their product and dot² are exact, and one root of a product is taken in place of two. A negative dot goes by
   (n − dot²) / (2 (n + √(dot² n))) with n = mag_a · mag_b, which subtracts exact numbers alone. The rules for a profile that is all
   Balanced stay: 1.0 for two, 0.5 for one.
3. **The model computes both another way** (`scripts/oracle/gen.py`): `rmix` in fractions, `rcosine_share` between two rationals 2^-300 apart,
   from an integer root. `f32::mix` and `f64::mix` are new rows of the `math` module, 4,819 of them, with the hard cases by name.
4. **P6's model follows** (`scripts/p6_drift.py`), since the library is held to it. Its exact context is as before.

## Consequences

- **Positive**
  - Against exact values, outside the corpus: 90,000 blends in each tier, out to both ends of the range, and each of the 100,100
    combinations of dot and magnitudes that two profiles can give, in both tiers. None is off.
  - Opposites are 0.0 and the same pattern 1.0. A blend all the way is the other mood, bit for bit.
- **Negative**
  - Values differ from 2.1.0's and 3.2.0's in the last place: `blend`, `compatibility`, `group_compatibility`, and what stands on a blend:
    `apply_decay` and the functions that call it, `AdaptiveBaseline::adapt`. 12 of the corpus's 104 files have new digests.
  - Slower, in nanoseconds on a busy host (the least of three runs in turn with 3.2.0):

    | | 3.2.0, f32 | 3.2.1, f32 | 3.2.0, f64 | 3.2.1, f64 |
    |---|---:|---:|---:|---:|
    | `mood/blend` | 63 | 135 | 59 | 234 |
    | `mood/apply_decay` | 460 | 570 | 459 | 634 |
    | `personality/compatibility` | 172 | 233 | 195 | 234 |
    | `personality/group_compatibility` | 140 | 196 | 165 | 188 |
- **Neutral**
  - The f32 tier still stalls where its steps fall below half a unit of its state (ADR 012, "What f32 costs"). Of P6's 163 sessions, two
    stall one tick earlier or later, and eight others differ in their last digits. One figure of its tables moves: the f64 tier's
    error over a week of `signal_tick`, 1.4e-15 from 1.6e-15.
  - `PersonalityProfile::blend` is unchanged: it snaps to five levels, and its levels are quarters.

## Alternatives considered

- **Every formula rounded once.** What a formula of many operations loses is mostly not visible, and the cost would be paid everywhere. These
  two have results that a caller can know, 0.0, 1.0 and `b`, and missed them.
- **`a * (1 - t) + b * t`.** It gives `b` for `t` = 1, and still rounds four times.
- **A clamp of near-zero compatibilities to 0.0.** salai did that. It hides the opposites' error and leaves the others.
