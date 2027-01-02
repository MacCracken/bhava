# 017 — A mood at a time: what is left after so many half-lives, rounded once

## Status: Accepted

**Date:** 2027-01-01 (the maintainer, as gap K11 of joshua's port)

## Context

`EmotionalState::apply_decay(now)` is how a mood fades in 2.1.0, and [ADR 014](014-time-and-text.md) keeps its time as chrono has it. For a
game that counts in ticks, three things get lost on the way:

- **The time.** The difference of two times is cut to whole microseconds. A tick at 60 Hz is 16,666.67 of them. What is cut off in one call
  is gone, for `last_updated` becomes `now`. A joy of 0.8 with a half-life of 300 s is 11 million ulp off after the first tick.
- **The share.** What has gone, `1 - 2^-x`, is rounded and then blended. After a long time nothing of what is *left* is right that way.
- **The steps.** 18,000 ticks are 18,000 roundings. Times that are whole microseconds end 5,000 ulp off after five minutes.

joshua holds every number that it gives to one unit in the last place of the exact one. kiran works its moods out by itself for the same
reason, by what is left and not by what is gone.

## Decision

**`bhv_mood_vector_fade(out, m, baseline, half_lives, rest)`**, and its f64 twin: each dimension is `b + (m - b) * 2^-(half_lives + rest)`,
the exact value, rounded once to the tier's format.

1. **The caller says how many half-lives**, as a binary64 and what its rounding left out. So no clock and no unit of time is in it, and a
   quotient such as ticks / (rate · half-life) goes in exactly enough. One who doesn't care gives 0.0 for the rest.
2. **It fades from a mood that is kept to any time**, and not from step to step. Who asks in each tick gets the value of that tick.
3. **`_bhv64_share_after`, `_bhv64_fade` and `_bhv_fade`** (`src/mathx.cyr`) do it in two ways. In pairs of binary64s the share is right to
   2^-96 of itself (2^-104 was the worst of 20,000), and the sum is taken where both ends of a bound of 2^-94 round alike. Elsewhere
   whole numbers of 270 bits decide, and of 1,260 where the baseline and the rest nearly cancel. `2^-x` is irrational but for whole `x`, so
   no result but those of whole half-lives can be half-way between two numbers, and these are exact in the second way.
4. **No time, a negative one and a NaN** leave the mood as it is. An infinite one gives the baseline. Equal or non-finite ends keep what the
   three operations make of them.
5. **Causes are up to the caller.** An emotion with an active cause does not fade in `apply_decay`; who has causes asks
   `bhv_emotional_state_is_cause_active` and keeps that dimension.
6. **`apply_decay` stays as it is**: its rows are 2.1.0's.
7. **The model takes another way** (`scripts/oracle/gen.py`, `rfade`): the bits of the time pick from the integer roots of a half, without a
   series or a logarithm, between two rationals that must round alike.

## Consequences

- **Positive**
  - Every one of 32,000 values outside the corpus was the exact one's nearest, in both tiers: games' ticks, whole half-lives with the
    smallest rest there is, ends that nearly cancel, and numbers about the whole range. The corpus has 2,336 rows of it.
  - A mood can be asked for at any time and rate, and doesn't drift.
- **Negative**
  - About 0.7 µs for a mood of six, where `apply_decay` takes 0.4 on the same busy host. Nothing has to be called while nobody asks.
  - Two ways to fade in the library. The guide says which is for whom.
- **Neutral**
  - 2.1.0 has no such call, so it is no row of ADR 009.

## Alternatives considered

- **`apply_decay` that goes on by the microseconds it has counted.** Nothing would be lost over time, but each value would still be off by what
  a part of a microsecond makes, and 2.1.0's `last_updated` would change.
- **The elapsed time in nanoseconds.** A tick at 60 Hz is no whole number of these either.
- **A call that takes seconds and the half-life.** Their quotient would be rounded inside, which shows from one half-life on.
