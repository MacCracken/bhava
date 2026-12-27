# ADR-001: Fixed Array Over HashMap for Trait Storage

**Status:** Accepted
**Date:** 2026-03-23

## Context

`PersonalityProfile` stores 15 trait levels. The original implementation used `HashMap<TraitKind, TraitLevel>`, which incurs heap allocation, hashing overhead on every get/set, and non-deterministic iteration order.

## Decision

Replace `HashMap` with `[TraitLevel; TraitKind::COUNT]` — a fixed-size array indexed by `TraitKind::index()`.

Custom serde (via `trait_array_serde` module) converts to/from HashMap format in JSON for human readability.

## Consequences

- **Performance**: 4–30x faster across all profile operations (distance: 269→9ns, blend: 849→82ns)
- **Memory**: ~200+ bytes heap → 15 bytes stack
- **Determinism**: Iteration follows `TraitKind::ALL` order, not hash order
- **Trade-off**: `personality_serialize` is ~1.7x slower due to array→HashMap conversion, but serialization is a cold path

## The Cyrius form (3.0, M2 part 2, 2026-12-10)

The port keeps the decision and packs the array further: a `BhvPersonalityProfile`'s 15 levels are one word, `TraitKind`
k's level in bits 4k .. 4k + 3 (`_bhv_profile_level`, `_bhv_profile_with` in `src/traits_shared.cyr`). Cyrius struct
fields cannot be arrays, and a field's address cannot be taken (`&p.f` is refused), so a word of nibbles is the form
with no address arithmetic: a get or set is a shift and a mask, a profile copies its levels in one store, and the
profile owns no array. *(Since cyrius 6.7.22, in the pin since 3.2.0, a struct field may be a fixed-size array. The word
stays.)* Iteration stays `TraitKind::ALL`'s order, and the JSON is still the map of every kind (ADR 011). The float
methods read a level's `normalized()` from a five-entry table filled once from `bhv_trait_level_normalized` itself, so
the bits are the same.
