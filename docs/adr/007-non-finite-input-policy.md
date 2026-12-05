# 007 — Non-Finite Input Policy

## Status: Accepted

**Date:** 2026-12-04

## Context

`f32::clamp` and `f64::clamp` return NaN for a NaN input. Before the 2026-12 audit, almost every
public entry point guarded its inputs with `clamp`, so a single NaN (from a caller, a bridge crate,
or a deserialized payload) was stored and then spread permanently: once a mood dimension is NaN,
decay, blending, contagion and history averaging all keep producing NaN. Serde made it worse:
types whose constructors clamped could be loaded with out-of-range or NaN values through the derived
`Deserialize`.

## Decision

1. **Persistent state rejects NaN at the choke point.** `MoodVector::set` (and therefore `nudge`)
   ignores a NaN value and leaves the dimension unchanged; ±∞ clamp to ±1. Most mood mutation flows
   through `set`, so this one guard protects the whole mood pipeline.
2. **Boundaries map NaN to a neutral default.** Bridge functions, constructors and per-call
   parameters use the crate-private `types::clamp_or(x, lo, hi, nan_default)` instead of bare
   `clamp`. The default is the value that means "no effect" for that quantity (0.0 for deltas and
   strengths, 1.0 for multipliers, 0.5 for probabilities/compatibility).
3. **Deserialization re-establishes invariants.** Types with constructor invariants use
   `#[serde(from = "...Raw")]` with a private wire struct: mood vectors are sanitized, capacity-bounded
   stores get `capacity.max(1)` and are truncated. Pub-field configs that cannot change shape are
   clamped *at use* instead.
4. **Time never runs backwards.** Elapsed-time computations treat `now < last_updated` and
   non-finite rates or multipliers as "no change".

## Consequences

- No public signatures changed; the policy is enforced internally and is non-breaking.
- A NaN input is silently absorbed rather than reported. Consumers that want to detect bad inputs
  must validate before calling; bhava optimizes for never corrupting long-lived agent state.
- Serialized output is unchanged; previously-invalid payloads now load as normalized values instead
  of carrying invalid state.
- New code must follow the same rule: no bare `clamp` on caller-supplied or deserialized floats.
