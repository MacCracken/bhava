# 011 — JSON: hand-written codecs, byte-compatible with 2.x

## Status: Accepted

**Date:** 2026-12-07 (records D6, which the maintainer accepted with the rest of the port plan on 2026-12-05: "Accept
all"; [ADR 008](008-cyrius-port-rust-spec-accuracy-reference.md)). Probe P4's findings were added at M0 part 3b,
bite 3, 2026-12-09 (Context, Decisions 3, 5 and 8, Alternatives), with a pointer to P7's parse cost (Consequences).

## Context

bhava 2.1.0 keeps and exchanges its state as serde_json text, and that text outlives the Rust crate:
- `SqliteStore` stores profiles, emotional states, mood histories and snapshots, relationship graphs and spirits as
  serde_json documents (`rust-old/src/storage.rs:173–386`). D8's one-time `.db` migration reads them back (ADR 013).
- secureyeoman's schema keeps five bhava documents per personality, an `EmotionalState`, `StressState`, `EnergyState`,
  `FlowState` and `CircadianRhythm` (`secureyeoman/packages/core/src/simulation/simulation-store.ts`,
  `upsertCompositeState`). It stays on crates.io 2.x (D19). Its native bhava module is a stub today
  (`packages/core/src/native/bhava.ts` returns null), so any rows that exist came through its earlier bridge to bhava
  2.x, in two forms:
  - `initializeCompositeState` stored bhava's own serde_json text (`mood-engine.ts:361–391`);
  - `signalTick` and `processSentimentAndTick` rewrote them (`mood-engine.ts:403–426`, `:461`). The bridge built its
    answer as a `serde_json::Value` (`json!` and `to_value` in `bhava_signal_tick` and
    `bhava_apply_sentiment_feedback`, `crates/sy-napi/src/bhava.rs` before commit `2529a258`), which widens every f32
    to f64, and JavaScript's `JSON.stringify` wrote it back. Such a row holds f64 text for f32 values
    (`0.10000000149011612`) in JavaScript's layout (`1`, not `1.0`; `0` for −0), with members in the order the
    `Value` map keeps (by name, unless that build turned on serde_json's `preserve_order`).
  - *(2026-12-09, probe P4, port-parity.md §14.11.)* No migration in secureyeoman's history creates
    `simulation.composite_states`. `git log --all -S composite_states` finds only 54f235b9 (2026-04-01 14:23), which
    added the store code, and the migrations at 2529a258^ create ten `simulation` tables
    (`003_enterprise.sql:1720–1891`), none of them `composite_states`. The native bridge was removed about five hours
    later (2529a258, 19:11), so rows in either form probably never existed. The maintainer keeps the promise below for
    both forms. That build pinned bhava 2.0.0 (whose five types' shapes equal 2.1.0's) and serde_json "1" with no
    Cargo.lock, so its zmij version and `preserve_order` are unrecorded. P4 measures both member orders, and bayan at
    the pin refuses form 2's integers past i64 (P4-03), so `json.cyr` reads them as floats (Decision 5).
- agnosai waits on `PersonalityProfile`'s JSON (plan header table).

**The serde surface,** counted in library code (`rust-old/src` without its `#[cfg(test)] mod tests` blocks and
`src/mood/tests.rs`):

| Shape | Count | Where |
|---|---|---|
| Public serde types | **121**: 87 structs, 31 unit enums, 3 data enums | plus 7 private wire structs: the six `…Raw`, and `curves.rs`'s local `Raw` |
| Data enums | 3 | `DisplayRule`, `ActionTendency`, `RegulationStrategy`; each mixes struct variants and unit variants |
| `Vec` / `VecDeque` fields | 39 / 2 | 12 of the `Vec`s hold tuples (`Vec<(Emotion, f32)>`, `Vec<(String, String)>`, …), which serde writes as arrays |
| `Option` fields | 12 | 11 `Option<T>`, and `NatalChart.placements: [Option<ZodiacSign>; Planet::COUNT]` (14) |
| Fixed arrays | 6 | five written as arrays; `PersonalityProfile.traits` written through `with` as a map |
| `DateTime<Utc>` fields | 6, in 5 structs | `Belief` (2), `MoodSnapshot`, `EmotionalState`, `PreferenceEntry`, `BiorhythmSet` |
| `#[serde(default)]` | 3 | `SentimentConfig` (the container), `Belief.suppression_depth`, `EmotionalState.active_causes` |
| `#[serde(transparent)]` | 2 | `Normalized01`, `Balanced11` (`types.rs:30`, `:111`) |
| `#[serde(with)]` | 1 | `PersonalityProfile.traits` (`traits/profile.rs:71`, module `trait_array_serde`) |
| `#[serde(skip)]` | 1 | `ExponentialDecay.lambda` (`curves.rs:47`) |
| `#[serde(from = "…Raw")]` | 6 | Decision 4 |
| Hand-written `impl Deserialize` | 3 | `Normalized01`, `Balanced11` (`types.rs:33`, `:114`), `ExponentialDecay` (`curves.rs:51`) |
| Fields gated by a feature | 12 | all in `ManifestedProfile` (`zodiac.rs:764`), on `mood`, `archetype`, or `mood` and `traits` |

No `rename`, `tag`, `untagged`, `flatten` or `deny_unknown_fields` appears. Every enum is therefore externally tagged
under its Rust variant names, and every struct ignores unknown fields. No `u64` field is serialized. The versions that
fixed 2.1.0's text are serde 1.0.229, serde_json 1.0.154 (its float text from zmij 1.0.23) and chrono 0.4.45, as
`rust-old/Cargo.lock` records them. That file stays untracked (ADR 008), so this ADR keeps the versions for when
`rust-old/` is deleted. bhava does not enable serde_json's `float_roundtrip` feature (`rust-old/Cargo.toml`).

The plan's first figures differed: §1.2 row 8 had "19 `Option`s", left out the tuple and fixed-array shapes, the
three hand-written readers and `ManifestedProfile`'s gated fields, and planned a bayan addendum for duplicate keys, and
§11 had "six structs" for the timestamps. Both were corrected on 2026-12-07 to the counts in the table (12 `Option`
fields; six `DateTime` fields in five structs), and nothing is filed to bayan, which 1.11.2 already resolves (plan §10,
L7; Decision 5).

**What Cyrius 6.7.18 offered** (*what 6.7.24, the pin since 3.2.0, changes is at the end of Decision 5*)**:**
- `#derive(Serialize)` / `#derive(Deserialize)`, which cannot express these shapes (see Alternatives).
- **bayan 1.11.1**, the pin (`~/.cyrius/versions/6.7.18/lib/bayan.cyr`):
  - a value tree (`bayan_json_v_parse_buf_a`) that holds every shape above (plan §1.2 row 8);
  - a decimal → f64 parse, `bayan_f64_parse` (`bayan.cyr:4804`), which returns the stdlib's `f64_parse_n` (:4817). It is
    correctly rounded except for a token whose exponent has 7 or more significant digits
    (I/2026-11-17-f64-parse-drops-exponent-digits-past-six, open), which the pre-pass rewrites (Decision 5);
  - an f64 printer, `bayan_f64_to_json`. It is Grisu2: it round-trips and is "shortest-or-near-shortest", in its own
    layout (`bayan.cyr:4373`).

  It differs from serde_json in the ways Decision 5 lists.
- The stdlib has no shortest-digit float printer (I/2026-11-13-derive-debug-and-shortest-float-digits, open) and no
  decimal → f32 parse (I/2026-11-12-no-f32-decimal-parse, open).

## Decision

**bhava's JSON is hand-written codecs on bayan's value tree and the stdlib's shortest-digit printer (up to 3.1.3 the
vendored `fmtf.cyr`). The f32 tier is byte-compatible with 2.x documents in both directions:** a document 2.x writes
from values that 2.1.0's own readers keep, 3.0 reads to the same values and writes back to the same bytes, and what 3.0
writes from finite values that 2.x can hold is the text 2.x would write, so 2.x reads it as it reads its own. The f64
tier reads 2.x documents and writes f64 text.
- A value that 2.1.0's readers change on the way in (a `MoodVector` dimension of 2.0, a capacity of 0; Decision 4) is
  read as 2.1.0 reads it, and written back changed, as 2.x itself writes it back.
- secureyeoman's rewritten rows read back to the f32 values its bridge widened (−0 excepted, which JavaScript wrote as
  `0`), but not to the same bytes: 3.0 writes them in serde_json's form, as 2.x does.
- Three cases fall outside the promise. A non-finite float is written as `null`, which neither version reads back
  (Consequences, Negative). A `BhvTime` outside chrono's years, which only 3.0 can hold, is written with its signed
  year and refused by both readers (ADR 014; ADR 009 row 16). A `usize` above `i64::MAX`, which 2.x writes as it is,
  waits on M1b (Decision 5).

1. **Codecs.**
   - **The functions.** `bhv_<type>_to_json(sb, p)` writes. `bhv_<type>_from_json(text, n, out)` reads the n bytes at
     text and returns a `Result`: `Ok(0)`, `Err(BHV_ERR_DESERIALIZE)` for a document serde refuses, or
     `Err(BHV_ERR_OUT_OF_MEMORY)` when its tree cannot be had, with `*out` untouched on an `Err`. Inside, the text is
     checked and rewritten (Decision 5), parsed once, and read by node readers `_bhv_jr_<type>(doc, v, out)`, which the
     enclosing types' readers call. This is sharira's form (`shar_axis_limit_from_json(text, n, out)`,
     `sharira/src/joint.cyr:260`; `_shar_jr_num(doc, v, out)`, `src/json.cyr:1282`). Plan §8's first text,
     `bhv_<type>_from_json(node, out)`, could not do it: the UTF-8 check and the pre-pass need the text, and the f32
     midpoint step needs a number's source text. §8 has this form since 2026-12-07. *(Since 3.2.0 the text is parsed as
     it is, with no rewriting first: the end of Decision 5.)*
   - A writer for each of the 121 public serde types, and a reader for 120 of them. `ArchetypeTemplate` keeps its
     writer and has no reader. Its fields are `&'static str`, and it becomes generated static data (D15, plan §4.3
     row 8).
   - The shared helpers live in `src/json.cyr` (M1b), after sharira's `src/json.cyr`, with bhava's names. Each
     module's codecs land in that module's part (plan §4.1).
   - **The two tiers.** Each module's codecs are f32-tier module code, and their `bhv64_` twins come from
     `scripts/gen_f64.py` (D1). `json.cyr` is a shared file under ADR 012's shared-files clause: the transform never
     touches it. Its float helpers are hand-written pairs, an f32 helper and its `_bhv64_` twin; every other helper is
     precision-free and keeps one name in both tiers. sharira's file is built this way (its header,
     `src/json.cyr:1–5`, and the pairs `_shar_jw_num` / `_shar64_jw_num` at :66 / :75 and `_shar_jr_num` /
     `_shar64_jr_num` at :1282 / :1309), so the transform of a codec is a rename.
   - A sanitizing reader runs wherever its type nests. Every `MoodVector` inside an `EmotionalState`, a snapshot or a
     memory is sanitized, as in 2.1.0.

2. **Writers produce serde_json 1.0.154's compact text, byte for byte.**
   - **f32:** the shortest digits that round-trip the binary32, in serde_json's layout (`0.1`, `1.0`, `1e-7`). This is
     `fmtf.cyr`'s serde_json form. sharira vendors that file from selah 1.0.1 (`sharira/scripts/vendor_fmtf.py`), and it
     models serde_json 1.0.154's zmij text, the version `rust-old/Cargo.lock` pins. *(Since 3.2.0 it is the stdlib's:
     `fmt_f32_serde_buf` and `fmt_float_serde_buf` of `lib/float_text.cyr`, cyrius 6.7.23 and later, which print the
     same bytes.)*
   - **f64 fields:** the shortest f64 text, in both tiers, as 2.1.0 writes it. These are the f64 islands serde writes:
     `EmotionalState.decay_half_life_secs`; actr's `ActivationEntry`, `HebbianLink` and `ActivationStore` fields
     (`actr.rs:27–31`, `:76`, `:90–92`); `ExponentialDecay.half_life` and `LogisticCurve` (`curves.rs:45`,
     `:132–134`); rhythm's periods, phase offset and seasonal days (`rhythm.rs:43`, `:47`, `:117–119`, `:186`); the
     scores of intuition's `ActivationSignals` (`intuition.rs:253`); and `ManifestedProfile.actr_decay` and
     `actr_recency_half_life` (`zodiac.rs:799`, `:802`). No bridge type has one: `TraitSeeds` (`compat.rs:531`) is f32.
   - **Non-finite values:** `null` for a NaN or ±∞ of either width (serde_json 1.0.154, `src/ser.rs`,
     `serialize_f32`).
   - **`DateTime<Utc>`:** chrono 0.4.45's serde text, by ADR 014's writer rule (Time 2): `YYYY-MM-DDTHH:MM:SS`, the
     shortest of 0, 3, 6 or 9 fraction digits, then `Z`, and a year outside 0–9999 carries its sign (chrono's
     `format/formatting.rs:512–517`). It is transcribed from selah's `src/rfc3339.cyr` (D9).
   - **Enums:** a unit variant as its Rust name (`"Joy"`, `"RiskTolerance"`, `"Neutralize"`). A struct variant is
     externally tagged (`{"Amplify":{"target":"Joy","factor":1.5}}`). The names come from 2.1.0's source, never from the
     `BHV_*` member names.
   - **Structure:**
     - struct fields in declaration order;
     - `None` as `null`;
     - a `Vec`, `VecDeque`, tuple or fixed array as a JSON array;
     - a `transparent` newtype as its bare number;
     - `ExponentialDecay` as `{"half_life":…}`, since `lambda` is skipped.
   - **The `TraitKind` map:** `PersonalityProfile.traits` is an object of all 15 `TraitKind` names, each mapped to its
     `TraitLevel` name, in `TraitKind::ALL` order: Formality, Humor, Verbosity, Directness, Warmth, Empathy, Patience,
     Confidence, Creativity, RiskTolerance, Curiosity, Skepticism, Autonomy, Pedagogy, Precision
     (`traits/profile.rs:14–19`, `traits/kind.rs`).
   - **Strings** are escaped as serde_json escapes them: `"`, `\` and the C0 controls, everything else raw
     (`sharira/src/json.cyr` lists the forms).
   - **`ManifestedProfile`** writes all 14 of its fields. D5 puts every module its gated fields need in the core
     bundle, so 3.0's shape is 2.1.0's with its default features.

3. **Readers read what serde's derive reads from serde_json 1.0.154, and refuse what it refuses,** with
   `BHV_ERR_DESERIALIZE` (D7).
   - **Structs:**
     - the map form: fields by name, in any order. An unknown field is skipped, and a repeated field is refused. A
       missing field is refused, except an `Option`, which reads as `None` as serde's derive reads it (sharira's
       `_shar_jr_struct_opt`, `src/json.cyr:704`), and the three `default`s, which take `Default`'s value (each of
       `SentimentConfig`'s five lists empty, `suppression_depth` 0.0, no active causes);
     - the sequence form: an array of the fields in declaration order, with no element more. Trailing fields that have
       a default may be left out and take it (serde_derive's `expr_is_missing_seq`), so `[]` reads as a
       `SentimentConfig`, and a `Belief` or an `EmotionalState` may stop before its last field. An `Option` may not be
       left out of this form.
   - **Numbers:**
     - a number reads as the binary32 (f32 field) or binary64 (f64 field) nearest its decimal text, sharira's rule
       (its ADR 004 Decision 3). Accuracy, not 2.1.0's parse, is the reference (ADR 008), and ADR 009 row 31 records
       the difference. 2.1.0 reads every number through serde_json 1.0.154's default parse (`float_roundtrip` off):
       `significand as f64`, then one multiplication or division by a power of ten, or more below 10⁻³⁰⁸
       (`f64_from_parts`, `de.rs:639–672`), with the digits past a `u64`'s dropped (`:717–738`, `:837–853`). An f32
       field then narrows that f64 `as f32`. Every text serde_json writes is a shortest round-trip form, so the port
       reads it back to exactly the value it was written from, with the midpoint step (Decision 5) for an f32 field.
       The two readings differ only on texts 2.1.0 misreads, and there the port is right. Two kinds occur, besides the
       verdicts at binary64's edge (below):
       - a long or large-exponent f64 text (a significand past 2⁵³, a power of ten past 10²², or digits past a `u64`),
         2.x's own included: `0.09501499143222059` reads one ulp off in 2.1.0 (`9501499143222059 as f64` is
         9501499143222060, then ÷ 1e17), and so does `8e-28`, the shortest text of its binary64 (8 ÷ 1e28, which is
         inexact), and both read exactly here;
       - a text whose f64 lands exactly on a binary32 midpoint: `1.0000000596046448` reads as 1.0 in 2.1.0 and as the
         binary32 above it here, since the decimal lies above the midpoint 1 + 2⁻²⁴
         (I/2026-11-12-no-f32-decimal-parse, whose table has more).

       serde_json's own f32 text can land on a midpoint too. There 2.1.0 is right, and the step is what keeps the
       port right (probe P4, port-parity.md §14.11). `7.038531e-26`, the shortest text of the binary32 0x15AE43FD, lies
       below the midpoint between 0x15AE43FD and 0x15AE43FE. Its nearest binary64 is that midpoint
       (0x3AB5C87FB0000000), so the nearest binary64 narrowed once gives 0x15AE43FE (P4-01.23, P4-03.20). 2.1.0's
       7038531 ÷ 1e32 is 0x3AB5C87FAFFFFFFF, which narrows to 0x15AE43FD, as serde_json's own test_roundtrip_f32
       holds (`tests/test.rs:1005–1013`). P4's exhaustive scratch run (x86_64 ELF; measured, not pinned) read every
       positive finite nonzero binary32's text as sharira 2.1.2's copy of selah's printer writes it (it agrees with
       json_ref's text on each of 521,864 sampled values). It found this text and, by symmetry, its negative the only
       ones the nearest binary64 narrowed once misreads, and none that 2.1.0 misreads. With the midpoint step, the port
       reads each such text to the binary32 it was written from, as 2.1.0 does; M1b re-runs the sweep through bhava's
       own `fmtf.cyr` and `json.cyr` to pin it.

       The midpoint step that settles the second kind (Decision 5) belongs to the reading of decimal text. It is not
       an f64 island's `as f32`, which ADR 010 Decision 3 rounds twice as 2.1.0 does: there 2.1.0 computes the f64,
       while here the f64 is only serde_json's approximation of the text, which row 31 replaces;
     - an f32 past binary32's range reads as ±∞, as 2.1.0's `as f32` gives it. A text just below the overflow midpoint
       whose f64 is that midpoint is the exception (the second kind above): 2.1.0 gives ±∞ and the port `f32::MAX`
       (row 31);
     - a number whose nearest binary64 overflows is refused, as serde_json refuses one past its range ("number out of
       range"). At the edge the two verdicts can differ, through serde_json's approximate parse (ADR 009 row 31): 2.1.0
       refuses `1.7976931348623158e308`, which reads here as `f64::MAX`, and reads `1.79769313486231581e308` as
       `f64::MAX`, which is refused here. serde_json writes neither text;
     - an integer field reads a JSON integer in its type's range. It refuses one outside that range, a fraction, an
       exponent and `-0`, which serde_json reads as a float (`parse_number`, `de.rs:509–528`). The types are `u32`,
       `usize`, `u8` (`ActiveWindow.start_hour` and `end_hour`, `active_hours.rs:16`, `:19`) and `i32`
       (`ActiveHoursSchedule.timezone_offset_secs`, `:62`).

     `sharira/src/json.cyr` sets out each rule but the `i32` and `u8` cases. sharira has no such field
     (`scripts/oracle/json_xcheck.py:21`), and its pre-pass turns every negative integer into a float (`-1.0`,
     `src/json.cyr:416`), which its integer readers refuse. Copied as it is, it would refuse the `-18000` that serde
     reads into an `i32`. M1b adapts it, in one of two ways. The `i32` reader can judge a negative integer by its
     source text, as the midpoint step reads a number's text. Or the pre-pass can keep a negative integer inside i64
     and encode 2⁶³ … 2⁶⁴ − 1 another way: sharira writes those as negative integers, which relies on no other
     negative integer reaching the tree. Class A rows check both types at each bound, at `-0` and with a fraction.
   - **Enums:** a unit variant as `"Name"` or as `{"Name":null}`, since serde_json reads the variant's `()` from `null`
     (its `src/de.rs:2074`). That holds for every unit enum, the `TraitLevel` values of the trait map included, and
     sharira's `_shar_jr_unit` (`src/json.cyr:745`) reads both. A struct variant is the one-member object
     `{"Name":…}`, whose value follows the struct rules above, in either form. An unknown name is refused.
   - **`PersonalityProfile.traits`** is read as serde reads its `HashMap<TraitKind, TraitLevel>`
     (`traits/profile.rs:21–29`):
     - keys may come in any order;
     - each key must be a `TraitKind` name, and an unknown one is refused;
     - a trait the map leaves out stays `Balanced`.
   - **Fixed arrays** must have exactly their length.

4. **Each sanitizing reader becomes "read the wire form, then apply 2.1.0's conversion".** Every field is read and
   checked as serde reads the wire struct. Then 2.1.0's `From` or constructor runs, transcribed in its order. This keeps
   ADR 007's rule 3: deserialization re-establishes invariants.

   | Type | 2.1.0 | After the wire form is read |
   |---|---|---|
   | `MoodVector` | `from`, `mood/types.rs:52` | each of the six dimensions: NaN → 0.0, otherwise clamped to [−1, 1], so ±∞ → ±1 |
   | `MoodHistory` | `from`, `mood/history.rs:24` | capacity `max(1)`; the oldest snapshots dropped until `len ≤ capacity` |
   | `EmotionalMemoryBank` | `from`, `mood/memory.rs:27` | capacity `max(1)`; the first `capacity` memories kept; each intensity NaN → 0.0, otherwise clamped to [0, 1] |
   | `PreferenceStore` | `from`, `preference.rs:113` | capacity `max(1)`; the first `capacity` entries kept; `bias` as read |
   | `ActivationStore` | `from`, `actr.rs:84` | capacity `max(1)`; the first `capacity` entries and the first `capacity × 4` links kept, the product saturating (at 2⁶⁴ − 1 in 2.1.0, at `i64::MAX` here: ADR 009 row 34); `decay` and `recency_half_life` as read |
   | `BeliefSystem` | `from`, `belief.rs:223` | capacity `max(1)`; the first `capacity` beliefs kept |
   | `Normalized01` | hand-written, `types.rs:33` | `new`: non-finite → 0.0, otherwise clamped to [0, 1] |
   | `Balanced11` | hand-written, `types.rs:114` | `new`: non-finite → 0.0, otherwise clamped to [−1, 1] |
   | `ExponentialDecay` | hand-written, `curves.rs:51`; reads only `half_life` | `new`: a half-life ≤ 0 or non-finite → 1.0; `lambda = LN_2 / half_life` in f64 |

   - **Golden rows:** each step has class A rows at its edges:
     - capacity 0 and 1;
     - a collection one longer than its capacity;
     - values one ulp past each clamp bound;
     - ±∞ and ±0. A −0 clamped to [0, 1] (`Normalized01`, a memory intensity) keeps its sign, as the source's two
       comparisons keep it (ADR 009 row 33), so `-0.0` is written back as it was read.
   - **Overflow:** an f32 past range reads as ±∞ first, so the text `1e39` loads as 1.0 in a `MoodVector` dimension
     and as 0.0 in a `Normalized01`.
   - **The code is the spec, not the doc comment.** Two doc comments say non-finite values become 0.0: `MoodVector`'s
     (`mood/types.rs:48–50`) and `EmotionalMemoryBank`'s (`mood/memory.rs:22–25`). The code maps only NaN to 0.0 and
     clamps ±∞, so +∞ reads as 1.0 in both, and −∞ as −1.0 in a mood and 0.0 as an intensity.
   - **Caps applied only on insertion stay so on read,** as in 2.1.0. `EmotionalState.active_causes` (64,
     `mood/types.rs:469`), `RegulatedMood.strategies` (256, `regulation.rs:104`) and `Belief.source_memories` (16,
     `belief.rs:205`) are read at any length. So the 64-cause bound holds only for states built through
     `add_active_cause`, not for a document read or a direct write to the public field (`mood/types.rs:278`), and
     plan §6.2 states its invariant that way (corrected 2026-12-07).

5. **bayan 1.11.1 at the pin** (*up to 3.1.3; this decision's last point says what 3.2.0 changed*)**.** Where the pin
   differs from serde_json, `json.cyr` corrects the difference before or after bayan, as sharira's does (its pre-pass
   `_shar_json_lift`, `src/json.cyr:429`, and its number reader `_shar_jr_num`). Where it cannot, the document is
   refused and ADR 009 records the row.

   | bayan 1.11.1 | serde_json 1.0.154 (2.1.0's reader) | bhava at the pin | Upstream |
   |---|---|---|---|
   | **Any duplicate key refuses the document** ("duplicate key", at the second key's offset; keys compare decoded; `bayan.cyr:4935`) | refuses a repeated struct field; skips an unknown member whole, so a repeated unknown member, or duplicates inside one, are read; the `TraitKind` map keeps the last | refused: ADR 009 row 19 (plan §4.3 row 12). L7 | bayan 1.11.2 adds `JSON_OPT_KEEP_DUPLICATES` |
   | A **lone surrogate escape** refuses the document, in any string (`_jp_parse_string_a`, `bayan.cyr:6290–6313`) | refuses one in a string it reads; takes `\uXXXX` unchecked in a member it skips (`ignore_escape`, `read.rs:1076`) | refused: ADR 009 row 20 (what bayan refuses inside a member serde skips) | still refused at 1.11.2: "no option skips a member's contents" (bayan's archived issue 2026-11-09) |
   | **Invalid UTF-8** in a string is copied as is (`_jp_parse_string_a`) | 2.1.0 reads from a `&str` (`storage.rs:55`), so no document it accepts holds a byte that is not UTF-8 | the reader checks the whole document first, by Rust's rules: no overlong form, no surrogate, nothing past U+10FFFF (ADR 009 row 15) | 1.11.2 refuses it in strings |
   | A **raw control byte** (U+0000–U+001F) in a string is accepted | refused ("control character … found while parsing a string"), in a member it skips as well (`ignore_str`, `read.rs:641`, on the `SliceRead` path that `from_str` takes) | refused by the pre-pass, as sharira's refuses it | 1.11.2 refuses it |
   | **Nesting is capped at 128 levels** (`_JP_MAX_DEPTH`, `bayan.cyr:6134`, checked at `:6510`), inside a member the reader skips as well | 127 levels for what it reads (`remaining_depth: 128`, `de.rs:63`, refused on reaching 0, `:1376`); no limit in a member it skips (`ignore_value`, `:1102`) | refused past 128 anywhere. No bhava type nests near 127 levels, so in a member the reader takes, a deeper value is the wrong shape for both; in an unknown member, ADR 009 row 20 | 1.11.2 adds a caller-set cap, clamped to 4,096 (`JSON_MAX_DEPTH_CEILING`); past it, still refused |
   | An **integer outside i64** refuses the document ("integer is out of range for i64", `bayan.cyr:6423`) | reads it into a `usize` up to 2⁶⁴ − 1. Into a float field, a `u64` is cast once (`as f32`, `as f64`), a negative below `i64::MIN` becomes `-(u as f64)` (`de.rs:509–528`), and a longer one keeps the digits a `u64` holds and is scaled by a power of ten (`:717–738`, `:639–672`), which is not correctly rounded; an f32 field then narrows the f64 `as f32`. Skips it in an unknown member | the pre-pass rewrites it, as sharira's does: a float field reads the nearest value (ADR 009 row 31), and an unknown member skips it, as serde does. The `usize` fields that 2.x writes as they are, above `i64::MAX` too, are settled at M1b: the five capacities, `MonitorSummary`'s four counts (`monitor.rs:234–237`) and `ValidationRules.max_layer_length` and `min_layer_length` (`archetype.rs:257`, `:259`). Either the reader takes such a value, or ADR 009's candidate row on integers outside i64 records the refusal. secureyeoman's form 2 writes a binary32 of magnitude in [2⁶³, 10²¹) as such an integer (JavaScript's `100000002004087730000` for 1e20), which the pin refuses (P4-03), so the pre-pass reads it as the float it is. An INT reaches an f32 field through `_bhv_of_int`, one rounding (`1152921573326323713` gives 0x5D800001), never through `f64_from` and then narrowing (0x5D800000; P4-01.22) | 1.11.2 reads it (`JTAG_UINT`, `JTAG_FLOAT`) |
   | `-0` reads as the integer 0 | reads it as the float −0.0 | read as serde does | 1.11.2 |
   | `1e400` reads as ±∞, with no error | "number out of range" where it reads the number; skipped unread in an unknown member (`ignore_exponent` checks digits only) | refused where a reader takes it; skipped in an unknown member, as serde_json skips it | 1.11.2 refuses any number past binary64's range anywhere (`1e400`, `-1e400`, a 401-digit integer) |
   | A number node keeps only its f64 | keeps only an f64 too, and narrows it `as f32` for an f32 field (ADR 009 row 31) | where that f64 lands exactly on a binary32 midpoint, the f32 reader compares the number's source text with it and takes the binary32 on the text's side (sharira's `_shar_jr_num`), so it reads the binary32 nearest the text (Decision 3) | 1.11.2 keeps the source span; the stdlib's f32 parse is I/2026-11-12-no-f32-decimal-parse, open |
   | The parse costs **about 14–25 ns per byte** (selah's measurement of 1.11.1, 2026-11-14, bayan's archived issue of that date: a 1 MiB string in 15.0–15.3 ms, about 14 ns a byte; a 191-byte object in 4.71–4.78 µs, about 25 ns) | read the whole 1 MiB answer around that string, an object of four members, into a struct in 0.168 ms (the same issue) | measured, not gated (plan §9) | 1.11.2's string fast path narrows the gap but does not close it |

   - **Pinned.** Probe P4 (port-parity.md §14.11) pins each bayan row above on the three targets: duplicate keys
     (P4-02.01–.04), lone surrogates (P4-02.06–.09, .46), invalid UTF-8 copied (P4-02.17–.21), raw controls
     (P4-02.13–.15), depth (P4-02.52–.55), integers outside i64 (P4-01.07, .09, .29; P4-03), `-0` (P4-01.01), `1e400`
     (P4-01.10–.11), and the midpoint (P4-01.20–.21, .23–.24). The parse cost is P7's (P7-06.02, §14.14).
   - **Upstream status.** Each bayan row above is an archived bayan issue from 2026-11-09 to 2026-11-15, marked
     resolved in bayan 1.11.2 (2026-12-07), with three exceptions. A lone surrogate escape inside an unread member
     stays refused. Nesting stays refused past 1.11.2's ceiling of 4,096. The parse cost is narrowed, not closed. The
     maintainer's rule keeps bhava on 1.11.1 (ADR 008). So each correction is a local stand-in, marked `UPSTREAM`,
     until the pin moves, and nothing is filed to bayan: each gap already has its bayan issue (plan §10's rule).
   - **Ledger.** Every bayan row above has one upstream, bayan, and one release, 1.11.2, that resolves all of them but
     the three exceptions. Plan §10's one bayan row, L7, names the duplicate-key and UTF-8 halves today, and ADR 009
     rows 15 and 19 cite it. The rest join L7 or get rows of their own when `json.cyr` lands at M1b (plan §10), as ADR
     009 row 20 and its candidate on integers outside i64 leave open.
   - **Open cyrius issues the reader also works around:**
     - I/2026-11-12-no-f32-decimal-parse;
     - I/2026-11-17-f64-parse-drops-exponent-digits-past-six (sharira's `_shar_json_big_exp`);
     - I/2026-11-13-derive-debug-and-shortest-float-digits, the printer's own `UPSTREAM`.

     All three are open at 6.7.18, and none has a §10 row yet. Each gets one when `json.cyr` lands at M1b.
   - **At 6.7.24 and bayan 1.11.7** (3.2.0, 2026-12-26). The pin moved, and `json.cyr` asks bayan for what serde does
     (`JSON_OPT_KEEP_DUPLICATES`, `JSON_OPT_KEEP_OUT_OF_RANGE`, a depth cap) and judges the rest in the readers. The
     pre-pass, the whole-document UTF-8 check, the midpoint step and `fmtf.cyr` are gone; the stdlib's `f32_parse_n`,
     `f64_parse` and `lib/float_text.cyr` do their work. No golden value of a writer or of a number moved. What changed
     is what a document may hold, always towards serde_json:
     - a repeated key is read when it sits in or at a member the type does not have. A repeated known field still
       refuses;
     - a repeated `TraitKind` in a personality keeps its last value;
     - a document may nest 512 levels instead of 128.

     A number past binary64's range is treated as before, now through bayan's option: skipped in a member the type does
     not have, refused in a field.

     Two refusals are left where serde_json reads the document, both inside a member the type does not have: a lone
     surrogate escape, and nesting past 512 levels. The cap is bhava's: bayan takes up to 4,096, but its parser
     recurses, and a level takes up to about 1 KiB of the caller's stack. Probe P4 pins each row at the new pin, and
     `json.tsv`, `traits.tsv` and `mood.tsv` have rows for each change.

6. **The f64 tier (3.1.0)** reads any number text as the nearest binary64. It reads 2.x documents and the f32 tier's
   documents this way, so a 2.x `0.1` loads as the binary64 0.1, not as the f32 0.1 widened. ADR 012 Decision 2
   states this rule, and ADR 009 row 28 records it; sharira made the same choice (its ADR 002 row 13).
   - Its writer is the f64 serde_json form of the same printer, with the same shapes and names as the f32 tier.
   - A value whose shortest f64 text is longer than 2.x's text for its binary32 rounding prints with more digits than
     2.x would write. A computed value usually does; a value read from a 2.x document writes back its own text (the
     binary64 0.1 writes `0.1`). 2.x reads the longer text through its own parse, serde_json's f64 narrowed `as f32`
     (ADR 009 row 31).
   - The f64-island fields write the same text in both tiers.
   - Every other rule above applies unchanged.

7. **Errors and text forms.**
   - A refused document gives `BHV_ERR_DESERIALIZE`, never serde_json's message text.
   - 2.1.0's store returns `None` for a failed decode and, with `tracing` on, logs its category, line and column
     (`storage.rs:53–66`). The store's handling is D8's (ADR 013).
   - **`Debug` is not carried (D13).** JSON is bhava's text form for state, as bodh, sangha and jivanu chose.
   - `Display` text is prompt text, not JSON (e.g. `DisplayRule`'s `amplify {target} ×{factor:.1}`,
     `display_rules.rs:48`). It ports byte for byte as plan §6.1's class A prompt bytes, with D10's `{:.N}` printers.

8. **How it is checked.**
   - **Writers:** class A golden rows against a Python model of serde_json 1.0.154's and chrono 0.4.45's text
     (`scripts/oracle/json_ref.py`, landed with P4 at M0 part 3b, and `rfc3339_ref.py`). The model follows sharira's
     `rustsrc.json_float`: exact shortest digits, zmij's ties to even, serde_json's layout. Nothing runs Rust (ADR 008).
   - **Readers:** class A rows for each reader's verdict, whether the document is read or refused. A number reads
     class A against the binary32 or binary64 nearest its text, and a row that 2.1.0 reads differently names ADR 009
     row 31.
   - **Round trips:** the JSON of every type with a reader (all but `ArchetypeTemplate`, whose writer has golden text)
     round-trips to identical bytes, in both models and both tiers (plan §6.2), for every value its reader keeps
     (Decision 4) whose floats are finite (a non-finite float writes `null`; Consequences).
   - **P4:** shortest f32 text, RFC 3339 round trips, and 2.x documents shaped like secureyeoman's five (plan §5
     step 9), in both forms its rows can hold: bhava's serde_json text, and the widened text in JavaScript's layout.
     P4 landed at M0 part 3b (port-parity.md §14.11). It measures the read side at the pin, and chrono.cyr's RFC 3339
     against rfc3339_ref. The writer rows, the exhaustive binary32 round trip through bhava's own `fmtf.cyr` and
     `json.cyr`, and RFC 3339 round trips through `time.cyr` are M1b's.
   - **Cross-checks, not gated:** the models also run over the serde_json output siblings recorded while they still ran
     Rust (selah 1.0.2's `tests/golden/fmtf.tsv`, the same file as at 1.0.1, which `json_ref.py --xcheck` reads;
     pravash's unit-variant rows), read from the sibling's checkout and reported "unverified" when it is absent, as
     sharira's `scripts/oracle/json_xcheck.py` does. No Rust is built or run, and none of it becomes a golden value
     (ADR 008).
   - **Fuzzing:** every reader runs under `fuzz --poison=ab --bounds` (plan §7).
   - **Benchmarks:** the six `serde` bench twins land at M11 and are measured, not gated. They are read against 2.1.0's
     record (`rust-old/bench-history.csv`, 2026-12-04T19:42:37Z):

     | Bench | 2.1.0 |
     |---|---|
     | `personality_serialize` | 480.96 ns |
     | `personality_deserialize` | 1,277.5 ns |
     | `mood_serialize` | 123.32 ns |
     | `mood_deserialize` | 179.57 ns |
     | `emotional_state_serialize` | 585.46 ns |
     | `emotional_state_deserialize` | 628.42 ns |

*As built, M1b part 3 (2026-12-10).* `src/json.cyr` is sharira's file with bhava's names, and four changes:
- **The `i32` reader** (`_bhv_jr_i32`, Decision 3's first way): the pre-pass still turns a negative integer into a
  float, and the reader judges the number by its token in the caller's original text, which the document now keeps
  (+112, +120): an integer in [−2³¹, 2³¹), with no fraction, exponent or `-0`. The `u8` fields read through
  `_bhv_jr_uint` with bound 255.
- **`usize` past `i64::MAX`:** the pre-pass keeps an integer in 2⁶³ … 2⁶⁴ − 1 as its bits, so `_bhv_jr_uint` can read
  the whole u64 range; each codec passes its field's bound, and the rule for a `usize` field at or past 2⁶³ is plan
  §8's, set at M3 with `new(capacity)`.
- **The whole document is UTF-8 by Rust's rules** before the pre-pass runs (ADR 009 row 15), where sharira checks only
  the strings it reads.
- **The writers' and readers' float arrays take typed pointers** (`*f32`, `*f64`), which `gen_f64.py`'s shared-file
  check requires.

M1a's codecs landed with it: `Normalized01` and `Balanced11` as their bare number, read then put through `new`;
`ExponentialDecay` as `{"half_life":…}`, read through `new`; and `LogisticCurve`'s two fields. `tests/golden/json.tsv`
(11,022 rows) holds the writers against `json_ref.py`, the number readers against the binary32 or binary64 nearest each
text (exact arithmetic; only JSON's grammar is taken from serde_json, whose range verdict at binary64's edge is its
approximate parse's), the `i32` reader, and every codec over documents that probe each rule above, all equal.

## Consequences

- **Positive**
  - Stored 2.x state loads into the f32 tier unchanged: `SqliteStore` rows through D8's migration, and secureyeoman's
    composite states in either form. Two kinds wait or stay out: a row whose id exceeds 255 bytes, which the
    migration reports and does not import (ADR 013), and, until M1b settles them, a `usize` above `i64::MAX`
    (Decision 5). 3.0's documents load into 2.x when their floats are finite and their times within chrono's years,
    so a mixed deployment can share them.
  - agnosai gets `PersonalityProfile`'s JSON in 2.x's form at M2.
  - As in 2.1.0 (ADR 007), no document loads a NaN, an out-of-range mood, memory intensity, `Normalized01` or
    `Balanced11`, a capacity of 0, or more entries than a capacity-bounded store holds (`MoodHistory`,
    `EmotionalMemoryBank`, `PreferenceStore`, `ActivationStore`, `BeliefSystem`).
  - Every difference between the pin and serde_json sits in one file, behind named stand-ins. Most go when the pin moves
    to bayan 1.11.2 or later, and these golden rows check the change. *(They went at 3.2.0, on 1.11.7: the end of
    Decision 5.)*
- **Negative**
  - bhava owns 121 writers, 120 readers and their helpers, where Rust derived them.
  - **Documents refused at the pin that 2.x reads**, none of which serde_json writes:
    - a repeated `TraitKind` key, a repeated unknown member, or a repeated key inside one (ADR 009 row 19);
    - nesting past 128 levels, or a lone surrogate escape, inside an unknown member (ADR 009 row 20).

    *(Since 3.2.0, 2026-12-26, a repeated `TraitKind` keeps its last value, a repeated key of or inside an unknown
    member is skipped, and a document may nest 512 levels. Nesting past that and the lone surrogate are still refused.)*

    Whatever the pin, two more are refused that 2.x reads: ill-formed UTF-8 inside an unknown member, which 2.x reads
    through `from_slice` or `from_reader`, though not through its store's `from_str` (ADR 009 row 15); and a number
    at binary64's edge that serde_json's parse keeps in range though its nearest value overflows
    (`1.79769313486231581e308`; the reverse also occurs, Decision 3; ADR 009 row 31). serde_json writes neither. M1b
    settles whether a `usize` above `i64::MAX`, which 2.x does write, joins them (Decision 5): a capacity of the
    five bounded stores, one of `MonitorSummary`'s four counts, or one of `ValidationRules`' two lengths.
  - **A non-finite float makes a document neither version reads back.** It is written as `null`, and neither 2.x nor
    3.x reads `null` into a float. A caller can store one through a public float field, for example
    `EmotionalState.decay_half_life_secs` at +∞, a branch point plan §6.1 tests. The port keeps 2.x's bytes, and the
    case gets a class A row.
  - **`ManifestedProfile` from a reduced 2.x build is refused.** A document from a build without `mood` or
    `archetype` lacks its gated fields, and serde's derive refuses a missing field. 2.1.0 with its default features
    refuses it too. ADR 009 row 9 (Cargo features) records it.
  - **Reading costs more than in Rust.** selah measured bayan 1.11.1 at about 14–25 ns per byte (Decision 5), and bayan
    1.11.2 narrows the gap without closing it. The UTF-8 check and the pre-pass were two more passes over the document,
    until 3.2.0 dropped them.
    P7 times bayan's tree parse of a 355-byte form-1 EmotionalState text (P7-06.02, `docs/development/port-parity.md`
    §14.14; *added 2026-12-09*); M11's bench twins give bhava's numbers.
- **Neutral**
  - tanmatra's `TimeContext` and `SimulationClock` JSON (round-tripped by `atomic_time.rs`'s tests, lines 364–373)
    comes from tanmatra 2.1's codecs or from the `BhvTimeContext` stand-in (D11, L8), not from this ADR. *(2026-12-09,
    the sibling re-pin: bhava pins tanmatra 2.1.0, which ships both types with no JSON codec (its ADR 0008, decision
    3), and no stand-in is written, so the two round-trip tests (lines 361–375; the first text said 364–373) need a
    codec of bhava's own at M10, ADR 009 row 27. How that codec relates to this ADR is decided then.)*
  - Numbers read as the nearest value, so a text 2.1.0 misreads loads differently in 3.0 (Decision 3, ADR 009 row 31).
    Where it does, 3.0 has the value the text names.
  - When the pin moves, `JSON_OPT_KEEP_DUPLICATES` can retire ADR 009 row 19, and 1.11.2's own strings and numbers can
    retire most of the pre-pass. Row 20 keeps the lone surrogate and nesting past 4,096. 1.11.2 also refuses any number
    past binary64's range anywhere in the document (`1e400`, `-1e400`, a 401-digit integer), which serde_json skips
    inside an unknown member, so that move adds a row. *(It moved at 3.2.0, and no row was needed: later bayan releases
    keep such a number on request. The end of Decision 5 has the result.)*
  - If Cyrius's derive gains these shapes and a validation hook, the codecs could move to it, with these golden rows
    as the check.

## Alternatives considered

- **`#derive(Serialize)` / `#derive(Deserialize)`.** Not chosen (plan D6). Its gaps:
  - no form for `#[serde(default)]`, `Option` fields, fixed arrays, `u64` or data-carrying variants
    (`mastishk/docs/development/mastishk-port-plan.md` §1.2;
    I/2026-11-11-derive-json-no-vector-array-or-tagged-variant-shapes);
  - no validation hook for the nine sanitizing readers (pramana's addendum to that issue);
  - f32 written widened (`0.10000000149011612`);
  - member names written with their prefix, where serde writes the bare name (ushma's addendum: `"US_PHASE_SOLID"`
    for `"Solid"`);
  - open decoder bugs (I/2026-11-07-derive-serialize-key-scan-reads-past-nul) and a compile failure in a second
    `private` file (I/2026-11-12-derive-serialize-in-a-second-private-file-fails-to-compile);
  - a cap of 512 registrations per compile unit, shared with every dependency bundle
    (I/2026-12-04-derive-cap-is-per-compile-unit-and-dhvani-fills-it). bhava's 128 serde-deriving types (121 public,
    7 private) would take a quarter of it alone.
- **bayan's own float printer** (`bayan_f64_to_json`). Rejected: it is not always shortest, its layout is its own, and
  it has no f32 form, so it does not write serde_json's text (bayan's archived issue
  2026-11-11-no-serde-compatible-shortest-f64-printer, resolved in 1.11.2). Probe P4 measured it at the pin: 7 of 19
  texts differ from serde_json's (P4-07; `9.999999999999999e+22` for 1e23, `100000000000000000000.0` for 1e20).
- **bayan 1.11.2**, which resolves most of Decision 5's table upstream. Rejected by the maintainer (ADR 008): bhava
  builds against what 6.7.18 vendors. *(3.2.0 builds against 1.11.7, which 6.7.24 vendors.)*
- **A bhava-owned JSON parser with serde's duplicate rules.** Rejected for three reasons:
  - bayan is the family's JSON library ("Own the stack", `CLAUDE.md`);
  - its duplicate-key gap is already resolved upstream;
  - the extra documents such a parser would read are ones serde_json never writes.
- **Comparing JSON by parsed value instead of bytes.** Rejected: the promise is byte compatibility with 2.x, and only
  bytes check it (sharira ADR 004).
- **One f64 writer for both tiers.** Rejected: it changes every float in every stored document. D1 keeps the f32 tier
  for that reason ("Not chosen": f64 only).
- **Carrying `Debug` writers** (`{:?}` and `{:#?}`, as jantu, sharira and mastishk do; sharira ADR 004 item 5). Not
  chosen (D13): "121 serde types' worth of writers that no consumer reads", and in fact 126 `Debug` derives in
  library code, 124 of them on public types (ADR 009 row 30). The maintainer may still choose it.
