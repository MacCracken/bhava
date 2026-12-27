# 015 — Generated field-address helpers, symbolic in the f32 tier

## Status: Proposed

**Date:** 2026-12-10

## Context

Cyrius refuses `&p.f` for a struct field, and a typed pointer plus an integer steps by the pointee's size, silently
(probe P0-01; the refusal's own advice, `p + 40`, lands 40 records on; *since cyrius 6.7.21 it advises an untyped copy
plus `offsetof(T, f)`, which is the field's address*). M3 brings bhava's first records that own a growable array as a
field: `MoodTrigger`'s responses, then `EmotionalState`'s causes, the history's ring and the memory bank, each a
`BhvArray` held inline. Every function that grows or reads such an array needs the field's address, and CLAUDE.md allows
that address only from a generated helper, never a byte offset written by hand.

sharira solved this first (`scripts/oracle/layout.py`): it writes `_shar_<type>_<field>_at(p)` for every nested struct
field and `_shar_<type>_at(base, i)` for every struct, with byte offsets, into `src/layout_data.cyr` for the f32 tier and
`src/f64/layout_data.cyr` for the f64 tier, whose offsets it computes from its own model of the f64 layout. sharira's
`gen_f64.py` knows those files by name: it leaves the f32 file out of its shared-file checks and swaps in the f64 file
when it builds the f64 tier and `[lib.dual]`.

bhava's `gen_f64.py` treats every `src/*_data.cyr` as a shared file, and a shared file may not name a struct that holds
binary32 (its twin would keep the f32 layout). Copying sharira's form would mean teaching bhava's transform, a
4,000-line script with its own self-test, the same special cases.

## Decision

**`scripts/oracle/layout.py` writes the f32 tier's helpers as a tier module, `src/layout.cyr`, whose offsets the f64
transform corrects by its own renaming; it writes the shared structs' helpers, with byte offsets, as a generated shared
file, `src/layout_shared_data.cyr`.** `gen_f64.py` is unchanged.

1. **Symbolic offsets in the tier file.** Each nested field's offset is the sum of the preceding fields' sizes, each
   written as the transform reads it: `sizeof(f32)` for a binary32 field, `sizeof(<Struct>)` for a nested struct, and a
   number for an 8-byte (integer, untyped, `f64` or pointer) or narrower integer field. The transform's own renaming
   (`f32` → `f64`, `BhvMoodVector` → `Bhv64MoodVector`, a shared struct kept) then gives the f64 twin's offsets:
   `_bhv_emotional_state_baseline_at(p)` is `p + sizeof(BhvMoodVector)` in the f32 tier and
   `p + sizeof(Bhv64MoodVector)` in the f64 tier. A record helper is `base + i * sizeof(<Struct>)` in both files.
   *(Since 3.2.0, 2026-12-26: cyrius 6.7.21 has `offsetof`, so the helper is `p + offsetof(BhvEmotionalState,
   baseline)`, the compiler's own number, and the renaming of the struct gives the twin's. The sums are left in
   `tests/layout.tcyr`, which checks each struct's size against them.)*
2. **Byte offsets in the shared file.** The shared files' structs hold no binary32 (the script refuses one that does),
   so one layout serves both tiers. *(Since 3.2.0 these are `offsetof` too.)*
3. **Both files come last in `[lib]`**, after every struct they name. A module calls a helper before its definition;
   Cyrius types the call from the definition later in the same compile, as sharira's layout relies on. A suite, bench or
   fuzz harness that reaches a helper includes all of `[lib]`.
4. **The test is the tier module's suite**, `tests/layout.tcyr`, generated with no byte literal for a tier struct: each
   struct's `sizeof` against its fields' sizes summed as in 1 (no padding), and for each nested field, values written
   through the field's path (`p.mood.joy`) and read back through the helper's typed pointer (`q.joy`), every scalar a
   distinct value. Its f64 twin, which `gen_f64.py` writes at M12 like any tier suite's, checks the f64 tier the same
   way.
5. **`layout.py --self-test`** compiles and runs a sample (a nested tier struct, a nested shared struct, and a
   mixed-width struct of `u8`, `i64`, `f32`, `u16` and `f64`) in the f32 tier and in `gen_f64.transform`'s twin of it.
   The gate runs it and `--check`.

## Consequences

- **Positive:** the helpers in both tiers come from one generated file and one transform, so no second layout model
  can drift from the first; `gen_f64.py` needs no special case. Measured at M3 part 2 (2026-12-10): the self-test's
  sample passes in both tiers, and `gen_f64.py`'s twins of every tier module and of `tests/layout.tcyr`, written to a
  scratch tree, pass 32 of 32 checks.
- **Negative:** a generated file is now a tier module, the first; its header says it is generated, and its twin's
  header is `gen_f64.py`'s. The offsets read as sums rather than numbers, until 3.2.0 (the comment above each helper
  gives the f32 size). A suite that reaches a helper includes all of `[lib]`, as sharira's suites do.
- **Neutral:** a bridge bundle's structs (M10) need their own pair of files, as sharira's `[lib.bio]` has; this script
  reads `[lib]` only until then.

## Alternatives considered

- **sharira's form, both tiers' files with byte offsets, `gen_f64.py` swapping them.** Rejected: it duplicates the
  layout model for the f64 tier and adds special cases to bhava's transform and its self-test, for the same result.
- **Hand-written helpers beside each struct.** Rejected by CLAUDE.md: a byte offset written by hand is the mistake
  P0-01 records.
- **Records without nested structs** (a `MoodTrigger` holding `resp_data`, `resp_len`, … and its own growth code).
  Rejected: each record would repeat `owned.cyr`'s array logic, which ADR 009 row 3 gives one home.
