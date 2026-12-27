# 014 — Time and text: BhvTime, RFC 3339, generated Unicode tables

## Status: Accepted

**Date:** 2026-12-07. Records D9 and D10, which the maintainer accepted with the port plan on 2026-12-05 ("Accept
all"; [ADR 008](008-cyrius-port-rust-spec-accuracy-reference.md)). The facts below were checked on 2026-12-07 against
`rust-old/src` (library code: without its `#[cfg(test)]` modules and `src/mood/tests.rs`), chrono 0.4.45's source
(`chrono-0.4.45/src/` in the cargo registry), the stdlib cyrius 6.7.18 vendors, and the sibling files named. None of
the probes this ADR relies on (P4, P5 and P9) had run: they run at M0 part 3 (plan §5 step 9), so every timing quoted
here is the named sibling's. *P9 ran at M0 part 3b, bite 2 (`port-parity.md` §14.7), and P4, P5's M0 half and P7 at
bite 3 (§14.11, §14.12 and §14.14). This ADR quotes no timing or size of theirs: P7's times of the stdlib's
`unicode_category` and `unicode_to_lower` and of `clock_epoch_ns()` are in §14.14. Its Context table cites P4's and
P5's line ids, P4's counts of instants and P5's counts of departures.* The host checks (Python's and perl's Unicode
data) were made for this ADR on 2026-12-07.
M0 part 2c (2026-12-07) built the three oracles this ADR names and checked its facts against Rust 1.100.0's own
library text (the `rust-lang/rust` tag `1.100.0`, read as text, never built: `alloc/src/str.rs`,
`core/src/char/methods.rs`, `core/src/unicode/unicode_data.rs`, `core/src/num/imp/flt2dec/`, and the table generator
`src/tools/unicode-table-generator/`); the corrections it made are marked *corrected 2026-12-07 at M0 part 2c*, and
the measurements are in [port-parity.md](../development/port-parity.md) §10–§12.

## Context

Most of bhava's risk is text and time, not numerics ([plan](../development/bhava-port-plan.md) §2). In Rust, chrono
0.4.45 and the compiler's own Unicode tables carried both. Neither exists at the pin (*6.7.18's; what 6.7.24 has is
below, after the table*).

**Time in 2.1.0.** `DateTime<Utc>` is a field of five serde structs, six fields in all: `EmotionalState.last_updated`,
`MoodSnapshot.timestamp`, `Belief.formed_at` and `.last_updated`, `PreferenceEntry.last_exposure` and
`BiorhythmSet.epoch`. chrono's serde writes them as RFC 3339, and secureyeoman stores those documents (D6, D19). Apart
from the derived `Debug`, which the port does not carry (D13; ADR 009 row 30), nothing else turns a `DateTime<Utc>` into
text. The SQLite store keeps a time of its own: every save writes SQLite's `datetime('now')` text into an `updated_at`
or `created_at` column (`storage.rs:178`, `:237`, `:264`, `:294`, `:350`, `:376`), which no method reads back
([ADR 013](013-storage-on-patra.md)). The simulation-clock functions take `now: DateTime<Utc>` and use only this:

| Operation | 2.1.0 sites |
|---|---|
| `now - then`, then `num_microseconds()`, falling back to `num_milliseconds()` | `EmotionalState::apply_decay` (`mood/types.rs:328`, the subtraction; `:329`, `:330` the two calls; *corrected 2026-12-07 at M0 part 2c*) |
| `now - then`, then `num_milliseconds()` | `Belief::age_seconds`, `staleness_seconds` (`belief.rs:192`, `:200`); `BiorhythmSet::modulate` (`rhythm.rs:232`) |
| `hour()`, `minute()`, `second()` | `CircadianRhythm::local_hour` (`circadian.rs:138`) |
| `timestamp()` | `ActiveHoursSchedule::local_hour` (`active_hours.rs:92`); `UltradianRhythm::modulate` (`rhythm.rs:90`) |
| `ordinal0()` | `SeasonalRhythm::modulate` (`rhythm.rs:163`) |

Besides the store's saves, the wall clock is read by `Utc::now()` at four call sites, all in `mood/types.rs`:
`EmotionalState::new` (`:289`), `with_baseline` (`:301`), `stimulate` (`:354`) and `apply_trigger` (`:415`). Only the
last two have `_at` twins (`stimulate_at`, `apply_trigger_at`). `Default` calls `new`. Five more public functions reach
the clock through `stimulate` or `apply_trigger`, one clock read per stimulus, and have no twin:
`ai::apply_sentiment_feedback` (`ai.rs:112`), `ai::feedback_from_outcome` (`ai.rs:173–176`),
`appraisal::apply_appraisal` (`appraisal.rs:240`), `SentimentMonitor::apply_to_mood` (`monitor.rs:133`) and
`SentimentMonitor::feed_and_apply` (`monitor.rs:101`, through `apply_to_mood` at `:104`). ADR 008, plan §2 and plan D9
say so now; their first text gave every site a twin, and D9's accepted test ("equal its `_at` twin") assumed one
(corrected 2026-12-07; Decision, Time 6). The plan's first count, "15 `Utc::now()` sites", counted every occurrence
in `src/` (corrected 2026-12-07 to these 4): the other 11 are in tests (8), doc comments (2) and the `rhythm.rs`
doctest (1).

**Text in 2.1.0.** Sentiment, monitor, identity and Markdown-profile text go through Rust 1.100's Unicode tables:
- full lowercase: `str::to_lowercase` (`sentiment.rs:196`, `:377`, `:524`; `belief.rs:907`) and `char::to_lowercase`
  (`sentiment.rs:190`);
- `split_whitespace` (`sentiment.rs:394`) and `trim` (`sentiment.rs:545`, `:590`, `:598`; `monitor.rs:113`, `:118`,
  `:200`, `:219`; `traits/profile.rs:316`, `:317`, `:328`, `:332`, `:347`), both on White_Space. The last five are
  `PersonalityProfile::from_markdown`'s, so M2's Markdown reader needs M1b's `_bhv_is_ws`;
- `trim_matches(|c| !c.is_alphanumeric())` and `trim_end_matches` likewise (`sentiment.rs:396`, `:399`).

The same text is also decoded by scalar value, which reads no table: `chars()` (`sentiment.rs:189`; `chars().count()`
at `archetype.rs:154`, `:168`) and `char_indices` (`sentiment.rs:588`). `lines` (`traits/profile.rs:313`) and
`eq_ignore_ascii_case` (`belief.rs:668`, `:1224`, `:1229`) are ASCII only.

Eight `format!` / `write!` sites use a fixed precision: `{:.0}` twice (`active_hours.rs:145`, `eq.rs:279`), `{:.1}`
five times (`display_rules.rs:48`, `:49`; `spirit.rs:153`, `:166`, `:179`) and `{:.2}` once (`display_rules.rs:59`).
Every token and every prompt byte is class A (plan §6.1).

**What 6.7.18 offers.** Issue files are in `cyrius/docs/development/issues/`.

| Need | At the pin | Why it falls short |
|---|---|---|
| a time type | `lib/chrono.cyr`: a DateTime is one i64 of epoch nanoseconds | overflows about 2262 (its note, `lib/chrono.cyr:511`); every date before 1970 is wrong, silently (`2026-11-09-chrono-dates-before-1970-silently-wrong.md`) |
| RFC 3339 | `iso8601` / `iso8601_parse` | whole seconds and `Z` only (`2026-11-14-chrono-rfc3339-has-no-fraction-or-offset.md`). Probe P4-06 measures more at the pin (port-parity.md §14.11). The reader takes `+01:00` as `Z`, drops a fraction, accepts `2026-02-31`, `2026x04-01…` and a missing `Z`, refuses `:60` and a signed year, and reads a year before 1970 as 1970 (`1969-12-31T23:59:59Z` is 31,535,999, `0001-01-01T00:00:00Z` 0). The writer is right at every instant measured from 1970 to 9999 (four canaries and 20,500 seeded instants), and wrong at every one before 1970 (three canaries, `1970-01-01T00:00:0/Z` for −1 among them, and 5,000 seeded instants, 13 of whose texts end early at a NUL) and at 10000-01-01 (`:000-01-01T00:00:00Z`) |
| lowercase | `str_lower_unicode` (`lib/unicode/casefold.cyr:200`) | maps each code point through the simple 1:1 `unicode_to_lower`, so U+0130 becomes `69` and Σ is always σ. Rust writes `69 CC 87` (SpecialCasing's unconditional row) and ends "ΑΣ" in ς (Final_Sigma). Both follow from the mapping and `SpecialCasing.txt`; P5 pins them (P5-01, M0 part 3b, bite 3: `port-parity.md` §14.12; plan D10's first text credited them to a probe that never ran; corrected 2026-12-07). On ill-formed input whose U+FFFD replacements carry its output past its buffer of 2n + 8 bytes (rounded up to 8) before the last step, the output comes back damaged, and once the output also passes the decoder's 8-byte out-slot after the buffer, the result's own `Str` header lies inside it (P5-03.10, .11) |
| properties | `unicode_category` (`lib/unicode/categories.cyr:80`) | general category only: no Alphabetic, White_Space, Cased or Case_Ignorable; about 0.9 µs a lookup (jantu's measurement, cyrius 6.7.18, 2026-12-02: `jantu/docs/development/issues/2026-12-02-unicode-has-no-grapheme-extend.addendum.md`) |
| the version | `lib/unicode` is Unicode 17.0.0 (the header of every file but `_decode.cyr`) | Rust 1.100 is 18.0.0 (below). Over every code point the stdlib's `unicode_to_lower` departs from Rust 1.100's lowercase only at U+0130 and at 20 code points, and its general category N (Nd, Nl, No) from Rust's `is_numeric` only at 323; those 343 are Cn in its own data (P5-04, P5-05 and `-D P5_ALL`, `port-parity.md` §14.12) and all new in 18.0 by DerivedAge-18.0.0.txt (checked by hand, not gated) |
| a UTF-8 decoder | `_uc_decode_utf8` (`lib/unicode/_decode.cyr:91`) | private, and accepts overlong forms, surrogates, values past U+10FFFF and lead bytes F5 to F7, and gives one U+FFFD for each byte of a truncated sequence, where Rust gives one for its maximal subpart (P5-03, through `str_lower_unicode`: `port-parity.md` §14.12) |
| `{:.N}` | `fmt_float_buf` | not Rust's text: 2.5 at 0 decimals is `2.0` (Rust `2`), 0/0 is `-nan` (Rust `NaN`), digits past the 18th are zeros (`2026-12-03-fmt-float-buf-is-not-rusts-fixed-precision.md`). Two unfiled addenda to that issue measured wrong values inside its range: jantu's, 1.5 at 0 decimals is `1.0` (Rust `2`; cyrius 6.7.18, 2026-12-03), and mastishk's, 0.15 at 1 decimal is `0.2` (Rust `0.1`) and 0.025 at 2 is `0.02` (Rust `0.03`), about half of the short decimals ending in 5 (cyrius 6.7.18, 2026-12-04) |

Both chrono issues are open at 6.7.18 (ledger L2, re-checked 2026-12-07): each file is in the open directory with
status OPEN, neither is archived, and cyrius has not changed `lib/chrono.cyr` since 6.7.18 (2026-10-23).

*What 6.7.24 offers, the pin since 3.2.0 (2026-12-26).* Every row has changed. Dates before 1970 are right (6.7.21), and
`rfc3339_parse` / `rfc3339_fmt` read and write fractions and offsets (6.7.22). `lib/unicode` is Unicode 18.0.0 and has
the full lowercase with Final_Sigma, the properties, and a strict decoder that gives the maximal subpart (6.7.23).
`lib/float_text.cyr` has Rust's `{:.N}` and the shortest forms (6.7.23). So `src/text.cyr` and the JSON writers call the
stdlib, and `src/ucd.cyr` and `src/fmtf.cyr` are gone. No text row moved. `src/time.cyr` stays: over the 1,823 golden
`DateTime::read` rows the stdlib's reader refuses 295 texts chrono reads (Unicode white space, one-digit fields, U+2212
in an offset) and reads 9 outside chrono's years, and its writer appends to a builder it may grow, where bhava's writers
never touch the global heap.

**Rust 1.100's Unicode version is 18.0.0.** The spec's MSRV is `rust-version = "1.100"` (`rust-old/Cargo.toml:5`),
and its release run used rustc 1.100 (plan header, "Rust health, 2026-12-04"; the toolchain file says `stable`, which
was 1.100 until 1.101). Two
siblings name the version from their Rust oracles: selah (`docs/development/port-parity.md` §4: "rustc 1.100's `char`
methods are **Unicode 18.0.0**"; `src/ai_data.cyr`, `is_alphanumeric` as 858 ranges) and pravash (`port-parity.md`
§31: 1.100.0, 2026-11-09, Unicode 18.0.0; its `src/str_debug_data.cyr:6` records rustc 1.99.1 as 17.0.0). bijli saw
the same move (`port-parity.md` §78: 916 escape ranges on 1.100.0 against 910 on 1.99.1, "a Unicode update"). Each
of these records Rust's output from a sibling's Rust oracle, read from the sibling's checkout as evidence that never
gates; no Rust is built or run (ADR 008). Python's `unicodedata` on the build host is 16.0.0. Rust 1.100.0's own text
states it: `core::char::UNICODE_VERSION` (`char/methods.rs:110`, from `unicode/mod.rs:40`) is `unicode_data.rs:148`'s
`(18, 0, 0)` at the tag `1.100.0`, and the UCD 18.0.0 files, run through that tag's table generator's rules, give
exactly the tables that file ships, for every property and the lowercase map (*added 2026-12-07 at M0 part 2c*;
port-parity.md §10).

**How jantu pinned its version.** jantu's `src/ucd.cyr` is generated by `scripts/oracle/gen.py` from a committed
extract, `scripts/oracle/ucd/GraphemeExtend-17.0.0.txt`, copied byte for byte from mastishk's (mastishk commit
`93715b2`). The extract keeps its source header and names its URL, line range and whole-file sha256
(`jantu/scripts/oracle/ucd/README.md`), and `rustsrc.py:537` refuses a file that is not 419 ranges and 2,232 code
points. The version, 17.0.0, matches `lib/unicode` and pravash's rustc 1.99.1 recording, although jantu's own spec
also has the MSRV `rust-version = "1.100"`. bhava takes jantu's method, not its version.

## Decision

### Time (D9)

1. **`BhvTime { secs: i64, nanos: i64 }`**, selah's layout (`selah/src/history.cyr`, `SlHistoryEntry.secs` and
   `.nanos`): Unix seconds and nanoseconds with chrono's leap-second rule. `nanos` is below 2·10⁹, and 10⁹ or more
   only at second 59 (`naive/time/mod.rs:478–483`). It holds no float. *Noted 2026-12-07 at M0 part 2c:* that is the
   rule of every time 2.1.0 makes itself (the serde reader, whose offsets are whole minutes, and `Utc::now`), but
   chrono's type is wider: `with_nanosecond` (`naive/time/mod.rs:1097–1114`, documented as allowed) can put a leap
   second after any second, and so can `from_local_datetime` at an offset that is not whole minutes. A
   `DateTime<Utc>` a caller built that way and passed to an `_at` function has no `BhvTime`. `rfc3339_ref.py` refuses
   such a time, as `BhvTime` does; whether the divergence gets an ADR 009 row is the maintainer's call at M1b.
2. **RFC 3339 text is chrono 0.4.45's**, the version locked by both `rust-old/Cargo.lock` and selah's. `src/time.cyr`
   transcribes selah's `src/rfc3339.cyr` (identical in selah 1.0.0–1.0.2, and pinned against chrono 0.4.45 by
   selah's 1,169 rows), with bhava's names and two changes (*corrected 2026-12-07 at M0 part 2c: the first text said
   one*):
   - selah's `_sl_ws_len` hard-codes the 25 White_Space code points (`selah/src/rfc3339.cyr:125–146`), where bhava's
     reader decodes with `_bhv_utf8_next` and asks `_bhv_is_ws` (Text 2, 3), so `time.cyr` holds no UCD data of its
     own (D10);
   - selah's range checks (`rfc3339.cyr:295–298`) test the year, the fields and the offset, but not the UTC instant
     the offset gives, so it accepts `+262142-12-31T23:59:59-00:01` and `-262143-01-01T00:00:00+00:01`, which chrono
     refuses as `Impossible` (`from_local_datetime` → `checked_sub_offset`, `offset/mod.rs:587–593`,
     `naive/datetime/mod.rs:593–601`). `time.cyr` adds that check. Everywhere else selah's verdicts are chrono's
     (`rfc3339_ref.py` against a transcription of selah's reader: the 11 such inputs of 2,533 hand-derived ones, and
     none other in 900,000 fuzzed ones; port-parity.md §12). selah reports no error kind; if bhava's error text
     carries chrono's `ParseError` Display, `time.cyr` also needs chrono's kinds and the order it checks them in,
     which `rfc3339_ref.py` models.

   *(As built, M1b part 2: `src/time.cyr` with both changes. The reader returns 1 or 0 and carries no error kind:
   a refused time is `BHV_ERR_DESERIALIZE` to its JSON reader, with no chrono text (ADR 011). `tests/golden/time.tsv`
   holds 10⁵ instants written and read back, the reader's hand cases and mutations, the fields and the differences;
   all equal `rfc3339_ref.py`.)*

   The parts:
   - **writer:** chrono's `Serialize`, `write_rfc3339(…, SecondsFormat::AutoSi, true)` (`datetime/serde.rs:45`):
     `YYYY-MM-DDTHH:MM:SS`, the shortest of 0, 3, 6 or 9 fraction digits, then `Z`; a year outside 0–9999 carries
     its sign;
   - **reader:** chrono's `Deserialize`, which is `DateTime<FixedOffset>::from_str` (`format/parse.rs:585–596`,
     calling `parse_rfc3339_relaxed` at `:607–646`) then `with_timezone(&Utc)` (`datetime/serde.rs:93–100`;
     *citations corrected 2026-12-07 at M0 part 2c*). selah's header lists the
     grammar item by item. Years run from −262,143 to 262,142 (`MIN_YEAR`, `MAX_YEAR`,
     `naive/date/mod.rs:2446–2451`), and second 60 reads as a leap second;
   - **civil dates** by Hinnant's `days_from_civil` and `civil_from_days` (selah's `_sl_days_from_civil`,
     `_sl_civil_from_days`), valid for every year, before 1970 included.
3. **Fields by Euclidean split.** `days = secs` div_euclid 86,400 and `sod = secs` rem_euclid 86,400. `hour` is
   `sod / 3600`, `minute` is `sod / 60 % 60`, `second` is `sod % 60` (59 during a leap second, as in chrono).
   `ordinal0` comes from the civil date of `days`, and `timestamp()` is `secs`.
4. **Differences are chrono's.** `now - then` is `signed_duration_since`, its leap-second rule included
   (`naive/time/mod.rs:741–766`, `naive/datetime/mod.rs:818–825`). `num_microseconds` and `num_milliseconds` truncate
   toward zero, and `num_microseconds` has no value when the whole microseconds fall outside the i64 range, about
   ±292,277 years (`time_delta.rs:311–377`). Both are transcribed, so `apply_decay`'s millisecond fallback exists in the
   port too.
5. **The wall clock** is `bhv_time_now()` (plan §8). It reads the realtime clock, which is what `Utc::now()` reads
   (`SystemTime::now()` since the Unix epoch, `offset/utc.rs:95–99`), through the stdlib's `clock_epoch_ns()`
   (`lib/chrono.cyr:190`), the call selah makes (`selah/src/annotate.cyr:346`). selah splits the result by truncation
   (`ns / 1000000000`, `ns % 1000000000`); bhava splits it by Euclidean division, so a time before 1970 keeps `nanos`
   in [0, 10⁹). That one call is all bhava takes from `lib/chrono.cyr`, so `chrono` joins `[deps] stdlib` (plan §5
   step 3, added 2026-12-07; it joined at M0 part 3b, ahead of `time.cyr` at M1b, so probe P8 measures the clock on the
   three targets, 2026-12-08). Its i64 nanoseconds end about 2262, which bounds the clock read, not `BhvTime`. With
   the system clock before 1970, `Utc::now()` panics ("system time before Unix epoch", `offset/utc.rs:97`) and
   `bhv_time_now()` returns that time: [ADR 009](009-port-api-divergences.md) row 18.
6. **Golden rows never depend on the clock.** Every function that takes a time carries the golden rows. A function that
   reads the clock carries none and is tested by structure, called between two clock reads `t0` and `t1`. D9's first
   test, "equal its `_at` twin", fits only `stimulate` and `apply_trigger`; the constructors and the five indirect
   callers have no twin, so they get the weaker tests below, to which plan D9 and ADR 009 row 17 now point.
   `apply_decay` moves `last_updated` only after a whole elapsed microsecond and with a positive half-life
   (`mood/types.rs:327–346`). A half-life of +∞ counts: it is accepted and disables decay (`set_decay_half_life`,
   `:306–318`), since the factor is 1 − 2⁻⁰ = 0, yet `last_updated` still moves. So each test of a function that takes a
   state builds it with a positive, non-NaN half-life (+∞ included) and a `last_updated` at least 1 µs before `t0`, and
   the first clock read then moves `last_updated`:
   - `bhv_emotional_state_stimulate` and `_apply_trigger` must set `last_updated` to some `t` in [`t0`, `t1`] and
     equal `_stimulate_at` and `_apply_trigger_at` run at that `t` on a second copy. An extra case: with a NaN or
     non-positive half-life, `last_updated` is unchanged and the state equals the `_at` form run at any `t`;
   - `bhv_emotional_state_new`, `_with_baseline` and `_default` must set `last_updated` in [`t0`, `t1`], and every
     other field as `new` / `with_baseline(b)` sets it (`mood/types.rs:284–304`);
   - the five indirect callers, on an input that yields at least one stimulus. After the call only the last clock read
     that moved `last_updated` is visible; the reads before it are not, and at a finite half-life each one changes the
     decay factor. So the exact test runs at a half-life of +∞, where a decay at factor 0 does not depend on the time
     and changes nothing after its first application (`blend` at factor 0, then `set`'s clamp, `mood/types.rs:125–129`,
     `:231–241`), so the comparison holds for any state: `last_updated` must lie in [`t0`, `t1`], and the state must
     equal the sequence of `stimulate_at` calls (`apply_trigger_at` for `feedback_from_outcome`) run at that
     `last_updated` on a second copy. At a finite half-life the test asserts only that `last_updated` lies in [`t0`,
     `t1`]; the decay between stimuli is `stimulate_at`'s, which carries golden rows. That the port reads the clock once
     per stimulus, as 2.1.0 does (`ai.rs:111–113`, `appraisal.rs:237–242`, `monitor.rs:128–134`), is checked in review,
     since a test sees only the last read. An input with no stimulus (`InteractionOutcome::Neutral`, a text with no
     emotion) reads no clock and leaves the state unchanged.

   The five keep 2.1.0's clock read per stimulus, under ADR 009 row 17. Whether Cyrius adds an `_at` form for each,
   to carry golden rows, is decided when its module lands (`ai` and `monitor` at M4, `appraisal` at M5). *Decided at M4
   for `ai`'s two and `monitor`'s two and at M5 for `appraisal`'s: each has one, and the structural tests above hold its
   wall-clock form to it.*

   ADR 013 left to M9 whether `BhvPatraStore` carries `updated_at` / `created_at`. *Decided at M9: it does not, so no
   store member reads the clock.*

### Text (D10)

1. **Unicode 18.0.0**, Rust 1.100's version, for all of 3.x: the spec is frozen. The UCD files are committed under
   `scripts/oracle/ucd/` by jantu's method: each keeps its source header and names its URL
   (`https://www.unicode.org/Public/18.0.0/ucd/…`), the whole file's sha256 and what it keeps.
   - jantu's extract is one section of its file, named by line range. That fits White_Space (`PropList.txt`),
     Alphabetic, Cased and Case_Ignorable (`DerivedCoreProperties.txt`), and Nd, Nl and No
     (`extracted/DerivedGeneralCategory.txt`).
   - `SpecialCasing.txt` is committed whole, since `gen_ucd.py` checks every row of it.
   - The simple lowercase mapping (field 13) is spread over all of `UnicodeData.txt`, so its extract is the rows with
     that field set, unchanged and in order, and its header states the filter.

   `gen_ucd.py` refuses an extract whose counts (ranges and code points, or rows) are not the recorded ones, as
   jantu's `rustsrc.py` does. Python's `unicodedata` is never read: it is 16.0.0 on this host, and it varies by host.
2. **`scripts/oracle/gen_ucd.py`** (plan §5 step 5) writes `src/ucd.cyr`. *(As built, M1b part 1: `gen.py` writes it
   from `gen_ucd.py`'s verified tables, so `gen.py --check` keeps it current with the golden corpus; hex text in string
   literals in bijli's layout, 25 KB; P9 measures no advisory on any core build.)* *(Since 3.2.0 no file is written:
   `lib/unicode` has the tables. `gen_ucd.py` still verifies its own, which the text and property rows of the golden
   corpus are made from, so a stdlib of another Unicode version fails them.)* Its GENERATED header names the files, the
   version and the command, and `--check` in the gates catches a drift. The tables:

   | Table | Source file | Read by |
   |---|---|---|
   | lowercase: the simple mapping, plus SpecialCasing's unconditional rows (the generator's rule below) | `UnicodeData.txt` (field 13), `SpecialCasing.txt` | `_bhv_lower` (`char::to_lowercase`, `str::to_lowercase`) |
   | Cased, Case_Ignorable | `DerivedCoreProperties.txt` | Final_Sigma's context |
   | Alphabetic | `DerivedCoreProperties.txt` | `_bhv_is_alnum` |
   | general category N (Nd, Nl, No) | `extracted/DerivedGeneralCategory.txt` | `_bhv_is_alnum` (Rust's `is_numeric`) |
   | White_Space | `PropList.txt` | `_bhv_is_ws` (`split_whitespace`, `trim`, the RFC 3339 reader) |

   D10 lists Alphabetic, Numeric and White_Space. Cased and Case_Ignorable are added because Final_Sigma cannot be
   decided without them (shabdakosh states Rust's rule: "a cased letter before it and none after it, skipping
   case-ignorable code points", `shabdakosh/src/error.cyr:232`). In Unicode 17.0.0's `SpecialCasing.txt` (perl's
   copy on the build host, `/usr/share/perl5/core_perl/unicore/`), U+0130 → `0069 0307` is the only unconditional
   lowercase longer than one code point, and Final_Sigma is the only condition with no language tag. The `lt`, `tr`
   and `az` rows are not Rust's, which takes U+0130's unconditional row (as shabdakosh records Rust's rule,
   `shabdakosh/src/error.cyr:261–262`). `gen_ucd.py` asserts the same of the 18.0.0 file. Beyond plan §5 step 5, this
   ADR adds a non-gating cross-check of Alphabetic plus N against selah's `src/ai_data.cyr`, rustc 1.100.0's own
   `is_alphanumeric` (Consequences).

   *Added 2026-12-07 at M0 part 2c, from Rust 1.100.0's table generator* (`src/tools/unicode-table-generator/src/
   main.rs`, read as text): the lowercase map takes field 13 where it differs from the code point (`:175–179`), then
   lets an unconditional `SpecialCasing.txt` row replace it only when the row's lowercase is not the code point itself
   (`:211–220`, `to_mapping` at `:120–131`); conditional rows are skipped. That is the rule both models transcribe. On
   18.0.0 it gives the same 1,508 entries as "the special row where there is one", because no unconditional row maps
   a code point to itself over a field-13 mapping; `gen_ucd.py` names that case if a later file has it. Rust's
   `is_cased` is `Lowercase || Uppercase || Lt` (`char/methods.rs:829–835`), not a Cased table; the extract's Cased is
   that union by its own definition (D135, quoted in its header), and on 18.0.0 the three sets are disjoint and their
   union is the extract's 4,797 code points. Rust's N comes from `UnicodeData.txt`'s categories (`main.rs:157–161`);
   the extracts' Nd, Nl and No equal it (2,247 code points).
3. **`src/text.cyr`**, written by hand at M1b:
   - **ASCII fast path:** a byte below 0x80 never reaches a table. A–Z lowercase by +32; alphanumeric is 0–9, A–Z
     and a–z; whitespace is 0x09–0x0D and 0x20. For Final_Sigma's context, Cased is A–Z and a–z, and Case_Ignorable
     is 0x27, 0x2E, 0x3A, 0x5E and 0x60 (`'`, `.`, `:`, `^`, `` ` ``); perl's Unicode 17.0.0 properties on the
     build host agree, and `gen_ucd.py` asserts it of 18.0.0. P5 checks all five answers against the tables for all
     128 values. Rust 1.100's own fast paths reach further (`char/methods.rs`): `is_alphabetic`, `is_alphanumeric`
     and `is_cased` answer false through U+00A9 without a table, `is_numeric` through U+00B1, `is_whitespace` through
     U+0084, and `to_lower` maps U+00C0–U+00DE (not U+00D7) by +0x20 and the rest of Latin-1 to itself
     (`unicode_data.rs:1061–1079`); `gen_ucd.py` asserts the tables agree with each (*added 2026-12-07 at M0 part
     2c*).
   - **`_bhv_utf8_next`** is the siblings' decoder (`sharira/src/error.cyr:175`, `_shar_utf8_next`, after mastishk's
     `_msk_utf8_next`), transcribed by hand: a decoder encodes no UCD data (D10, as clarified 2026-12-07). It decodes
     what `str::from_utf8` accepts. For an ill-formed sequence (an overlong form, a surrogate, a value past
     U+10FFFF, a truncated sequence) it reports −1 and the length of the maximal subpart. A Rust `&str` cannot hold
     such bytes. Whether bhava's text functions refuse them (bijli's ADR 0002 row 38) or read them as
     `String::from_utf8_lossy` does (mastishk's ADR 002 row 16) is decided at M1b, under ADR 009 row 15. bayan
     1.11.1 accepts invalid UTF-8 in strings, so bhava's JSON readers check it themselves (plan §1.2 row 8, [ADR
     011](011-json-byte-compatible-with-2x.md)). *(Since 3.2.0 the function asks `lib/unicode`'s decoder, which follows
     the same rule, and bayan refuses such strings itself.)*
   - **Final_Sigma:** Σ (U+03A3) lowercases to ς (U+03C2) when a Cased code point comes before it and none comes
     after it, skipping Case_Ignorable code points in both directions, over the whole input. Otherwise it becomes σ.
     Exactly (`alloc/src/str.rs:215–228`): in each direction, skip every case-ignorable code point, then ask whether
     the next one is cased. A code point that is both (330 in 18.0.0, all Lm but U+0345) is skipped, never counted as
     cased (*added 2026-12-07 at M0 part 2c*).
     This is `str::to_lowercase`'s rule only: `char::to_lowercase` has no context and maps Σ to σ, and `lower_cow`'s
     already-lowercase test uses that form (`sentiment.rs:189–191`).
4. **Number text comes from sharira's printers.** `{:.N}` is `_shar_text_fixed` and `_shar64_text_fixed`
   (`sharira/src/logging.cyr:459`, `:471`), as `_bhv_text_fixed` and `_bhv64_text_fixed`. They write the exact value
   rounded half to even, with `-` before every negative value (−0 included), `NaN`, `inf` and `-inf`, and no point at 0
   decimals. They stand in for `2026-12-03-fmt-float-buf-is-not-rusts-fixed-precision.md` (`UPSTREAM(L4)`). The shortest
   text (Rust's `{}` and serde_json's float text, f32 and f64) is sharira's vendored `src/fmtf.cyr` (selah 1.0.1's,
   through `scripts/vendor_fmtf.py`), shared with JSON (ADR 011, D6). It stands in for
   `2026-11-13-derive-debug-and-shortest-float-digits.md`, which has no plan §10 row yet: ADR 011 gives it one when
   `json.cyr` lands at M1b. *(Since 3.2.0 both are the stdlib's, `fmt_float_fixed` and the shortest printers of
   `lib/float_text.cyr`, behind the same `_bhv_text_*` names.)*
5. **Two models, not one.** `scripts/oracle/text_ref.py` models `to_lowercase` (Final_Sigma included),
   `is_alphanumeric`, `split_whitespace`, `trim` and `{:.N}` from the same extracts, independently of
   `gen_ucd.py`'s encoding. `rfc3339_ref.py` models chrono's writer and reader (plan §5 step 5). P4 and P5 check them
   at M0 part 3; M1b's grid sweeps every scalar value, and RFC 3339 over 10⁵ instants, dates before 1970 included
   (plan §7). *Landed 2026-12-07 at M0 part 2c* (port-parity.md §10–§12): `text_ref.py` also models every other text
   method 2.1.0's library calls (its site tables hold the spec's facts, `--sites`), `{:0N}` and the `{}` of a float
   (Rust's shortest Display), and the UTF-8 decoder; `rfc3339_ref.py` also models the fields and `TimeDelta`.
   P5's Python half runs now: `text_ref.py --agree` compares the two models over every scalar value; its Cyrius half
   comes with `ucd.cyr` and `text.cyr` at M1b. *P5's M0 half landed at M0 part 3b, bite 3 (`port-parity.md` §14.12):
   `scripts/probes/p5_stdlib.cyr` checks `text_ref.py` against an independent implementation, the stdlib's
   `lib/unicode` (Unicode 17.0.0), at every code point under `-D P5_ALL` (by hand, at each milestone's end and each pin
   move) and, in every gate, at D10's strings, every recorded departure and the code points beside each N departure
   range; every departure is explained. P4 landed at the same bite (§14.11): in every gate its own writer, on
   Hinnant's civil dates, gives `rfc3339_ref.py`'s text at all 25,500 whole-second instants it sweeps from 0001 to
   9999.*
6. **Upstream.** L2 is an addendum to `2026-11-14-chrono-rfc3339-has-no-fraction-or-offset.md` (plan §1.2 row 1).
   L3 is a new draft: cyrius has no open or archived issue for full lowercase, these properties or a public decoder
   (checked 2026-12-07). The nearest sibling ask, mastishk's Grapheme_Extend draft, was withdrawn unfiled
   (`mastishk/docs/development/issues/README.md`) and asks for a different property. jantu's addendum to that draft
   is still listed as not yet filed (`jantu/docs/development/issues/README.md`), with no draft left to attach to; it
   asks for Grapheme_Extend and a faster category lookup. L3's draft cites it, so cyrius gets one request for
   `lib/unicode` properties, not two. L4 is an addendum to `2026-12-03-fmt-float-buf-is-not-rusts-fixed-precision.md`,
   which cites the two sibling addenda still listed as not yet filed, jantu's and mastishk's
   (`jantu/docs/development/issues/README.md`, `mastishk/docs/development/issues/README.md`). All three are drafted
   at M0 step 10.

## Consequences

- **Positive**
  - A 2.x document's timestamps read and write as 2.x reads and writes them, byte for byte (class A): fractions,
    offsets, signed years, leap seconds, and dates before 1970. An input with an offset is written back with `Z`, as
    2.x writes it.
  - Time is integer arithmetic and text is table lookups, so all three targets give the same bytes.
  - Text follows Rust 1.100's tables, which the stdlib's 17.0.0 (18.0.0 since cyrius 6.7.23) and Python's 16.0.0 cannot
    match.
  - Recorded data can cross-check the models without running Rust: selah's `src/ai_data.cyr` (rustc 1.100.0's
    `is_alphanumeric`, 858 ranges) and the 25 White_Space values in bijli's `src/touchstone_data.cyr` for
    `gen_ucd.py`, and selah's `tests/golden/rfc3339.tsv` (1,169 rows from chrono 0.4.45: 1,140 writes, 29 reads) for
    `rfc3339_ref.py`. Each is Rust's output from a sibling's Rust oracle: selah's is still in its tree
    (`selah/scripts/oracle/`), and bijli's generator was retired with its Rust tree. A script in `scripts/oracle/`
    reads them from the sibling's checkout, as sharira's `json_xcheck.py` reads recorded serde_json output, and reports
    a sibling that is not checked out as unverified. They never gate and never become golden values; no Rust is built
    or run, and ADR 008's rule stands.
- **Negative**
  - bhava owns `time.cyr` (`UPSTREAM(L2)`), `ucd.cyr` and `text.cyr`'s decoder, lowercase and properties
    (`UPSTREAM(L3)`), and `text.cyr`'s fixed-precision printers `_bhv_text_fixed` / `_bhv64_text_fixed`
    (`UPSTREAM(L4)`), each a stand-in until the pinned stdlib carries it. The vendored shortest printer's ledger row
    comes with `json.cyr` (ADR 011). *(Of these, `time.cyr` is left since 3.2.0, for the reasons under "What 6.7.24
    offers".)*
  - As i64 arrays the generated tables would be static data and count toward the compiler's advisory (L10). As hex
    string literals, the encoding `lib/unicode` uses (`lib/unicode/_decode.cyr:1–7`), they would not: bijli measured
    that a string literal is not static data and keeps its 916 ranges in one (`bijli/src/touchstone_data.cyr:6–10`;
    `port-parity.md` §78). The encoding is chosen at M1b, when `ucd.cyr` is generated, and measured then by re-running
    P9's bundle measurement on the core with it. No size is claimed here.
  - A function that reads the clock has no golden rows. Its structural test fails if the realtime clock steps between
    the two reads; Rust's `Utc::now()` reads the same clock. A clock behind `last_updated` makes decay a no-op
    ([ADR 007](007-non-finite-input-policy.md), rule 4).
  - Moving past Unicode 18.0.0 is a change in behavior, with its own ADR and regenerated tables. *(Since 3.2.0 the
    tables come with the toolchain, so a pin that carries a later Unicode version brings that change: the golden rows
    then differ, and the ADR is due before they are regenerated.)*
- **Neutral**
  - `BhvTime` can hold instants chrono cannot, outside the years −262,143 to 262,142. The reader refuses them as
    chrono does; the writer prints any year. How subtraction behaves near the i64 limits is part of M1b's range-edge
    sweep, and ADR 009 row 16 records the outcome.
  - `time.cyr`, `ucd.cyr` (until 3.2.0) and `text.cyr` are shared files under [ADR
    012](012-two-precision-tiers-f32-first.md)'s shared-files clause, which extends D4's shared names (enum members,
    error codes, integer constants) as sharira's `SHARED` list does (`sharira/scripts/gen_f64.py:43–44`, `:62`).
    `gen_f64.py` never transforms them, so `BhvTime`, `bhv_time_now`, `_bhv_utf8_next`, `_bhv_is_ws` and every other
    name they define keep one form in both tiers, except their one float pair: `_bhv_text_fixed` and
    `_bhv64_text_fixed`, both written by hand in `text.cyr`, as sharira's `logging.cyr` holds both of its printers.
  - The clock's two divergences are ADR 009 rows 17 (the five callers without twins; Decision, Time 6) and 18 (a
    system clock before 1970; Time 5).

## Alternatives considered

- **`lib/chrono.cyr`'s DateTime.** Rejected: one i64 of nanoseconds overflows about 2262 and cannot hold a leap
  second as chrono does; dates before 1970 are wrong; RFC 3339 is whole seconds with `Z` only. Both issues are open at
  6.7.18. *(Both are closed at 6.7.24. The one i64 and the leap second still decide it.)*
- **One i64 of microseconds or milliseconds.** Rejected: it loses the nanoseconds that chrono's text writes and
  reads, and a leap second.
- **A strict RFC 3339 reader.** Rejected: 2.x reads chrono's relaxed form (`UTC`, `t`, a space separator, an offset
  without its colon, padding-free fields). D6 asks for 2.x's documents both ways.
- **The stdlib's Unicode** (`str_lower_unicode`, `unicode_to_lower`, `unicode_fold`, `categories.cyr`). Rejected:
  `str_lower_unicode` and `unicode_to_lower` are a simple 1:1 lowercase, and `unicode_fold` is full case folding, not
  lowercase: ß becomes "ss" and ς becomes σ (`lib/unicode/casefold.cyr:9–14`, and the fold records in
  `_casefold_data.cyr`). There are no derived properties, the version is Unicode 17.0.0, and a lookup takes about
  0.9 µs (jantu's measurement). *(True at 6.7.18. cyrius 6.7.23 has the full lowercase, the properties and 18.0.0, and
  3.2.0 uses them.)*
- **selah's hand-written whitespace set in `time.cyr`** (`_sl_ws_len`). Rejected: it is a second, hand-written copy
  of the White_Space data, beside the table D10 generates from the UCD files.
- **shabdakosh's text primitives** (`shabdakosh/src/error.cyr`). They follow Rust's lowercase, U+0130 and Final_Sigma
  included, on the stdlib's tables. Rejected: Cased is approximated as Lu, Ll or Lt (`:216`), Case_Ignorable as a
  list plus five categories (`:224`), at Unicode 17.0.0.
- **jantu's version, Unicode 17.0.0.** Rejected: it matches the stdlib, not Rust 1.100.
- **Vendoring selah's `src/ai_data.cyr`.** It is exact for `is_alphanumeric`, but a Rust oracle generated it, and it
  covers one property. Kept as a non-gating cross-check.
- **Python's `unicodedata` as the generator's source.** Rejected: its version is the host's (16.0.0 here), and it has
  no Cased, Case_Ignorable or Alphabetic.
- **`fmt_float_buf` for `{:.N}`.** Rejected: it writes a point at 0 decimals, a signed `nan`, and zeros past the
  18th digit (the issue's measured rows, in Context), and jantu measured 1.5 at 0 decimals as `1.0` and mastishk 0.15 at
  1 decimal as `0.2`. sharira's printer works from the float's exact value.
