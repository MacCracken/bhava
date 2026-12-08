#!/usr/bin/env python3
"""chrono 0.4.45's `DateTime<Utc>` text and arithmetic as bhava 2.1.0 uses them, modelled in Python integers (ADR 014
"Time (D9)", items 1–4; port plan §5 step 5). M1b's src/time.cyr is checked against it.

    python3 -I -B scripts/oracle/rfc3339_ref.py                    # the self-test (also --self-test)
    python3 -I -B scripts/oracle/rfc3339_ref.py --sites [root]     # the recorded chrono sites, DateTime ops, fields
    python3 -I -B scripts/oracle/rfc3339_ref.py --xcheck [selah]   # selah's recorded chrono rows (non-gating)

`root` defaults to this checkout (the directory two above this file, as text_ref.py's `--sites`), `selah` to the
directory `selah` beside it: neither depends on the current directory.

Nothing here compiles or runs Rust (ADR 008): the tooling is the standard library. chrono 0.4.45 (the version
rust-old/Cargo.lock locks; `chrono-0.4.45/src/` in the cargo registry) and Rust 1.100.0's library
(`library/core/src/`, tag 1.100.0) were read as text; a citation `file:line` below is under one of those two
directories. Each rule is transcribed in chrono's operation order on Python integers. chrono's own types are
range-checked where chrono checks them (an i32 year or offset, the u32 fields, i64 seconds), and anything outside the
domain modelled is refused with ValueError, never answered.

**The time** (ADR 014 Time 1). A time is `(secs, nanos)`: Unix seconds (an i64: BhvTime's `secs`) and nanoseconds in
[0, 2·10⁹), 10⁹ or more only during a leap second, at a second whose `secs` rem_euclid 60 is 59. That is chrono's
NaiveTime `{secs, frac}` as `NaiveTime::from_num_seconds_from_midnight_opt` (naive/time/mod.rs:478–483) and
`from_hms_nano_opt` (:428–437) admit it, and as the reader and `DateTime::from_timestamp` (datetime/mod.rs:803–812)
make it; `check_time` refuses anything else. chrono's own `with_nanosecond` (naive/time/mod.rs:1109–1114), and
`from_local_datetime` at an offset that is not whole minutes (`overflowing_sub_offset` keeps the fraction,
naive/time/mod.rs:787–792), can put a leap second after any second, which no path of bhava 2.1.0 takes (the reader's
offsets are whole minutes; `Utc::now` goes through `from_timestamp`); the model, like BhvTime, does not represent it,
and `utc` refuses it. chrono's DateTime<Utc> spans the dates -262143-01-01 to 262142-12-31 (`MIN_YEAR`, `MAX_YEAR`,
naive/date/mod.rs:2443–2451; `NaiveDate::MIN` / `MAX`, :1505–1509), any valid time of day on them; a BhvTime spans
the i64 seconds. `in_chrono(t)` says which. Civil dates are Howard Hinnant's `days_from_civil` / `civil_from_days`
("chrono-Compatible Low-Level Date Algorithms"; selah's `_sl_days_from_civil`, `_sl_civil_from_days`), valid for every
year, proleptic Gregorian as chrono's.

**The writer** (ADR 014 Time 2). `write(t)` is chrono's Serialize for DateTime<Utc> (datetime/serde.rs:32–51):
`write_rfc3339(f, naive_local, offset.fix(), SecondsFormat::AutoSi, true)`, transcribed whole as
`write_rfc3339(secs, nanos, offset, secform, use_z)` (format/formatting.rs:504–564):
- the year: 0..=9999 as two `write_hundreds` (:614–623), four digits; otherwise `{year:+05}`, a sign and at least four
  digits (`f"{year:+05d}"` is the same format spec); then `-MM-DD`, `T`;
- `hms()` of the local time (naive/time/mod.rs:874–880); a leap second (nanos >= 10⁹) prints as second + 1, i.e. 60,
  with 10⁹ taken off the nanoseconds;
- the fraction by `secform` (:479–499; :539–555): Secs none, Millis `.{:03}` of nanos / 10⁶, Micros `.{:06}` of
  nanos / 10³, Nanos `.{:09}`; AutoSi none for 0, else 3 digits when nanos % 10⁶ == 0, 6 when nanos % 10³ == 0,
  else 9;
- the offset by `OffsetFormat { precision: Minutes, colons: Colon, allow_zulu: use_z, padding: Zero }.format`
  (:395–469): `Z` when allowed and the offset is 0, else a sign, the seconds rounded to whole minutes half up
  (`(off + 30) / 60`), and `HH:MM`.
The local time is the UTC time plus the offset, the fraction kept (`checked_add_offset`, naive/datetime/mod.rs:578–586).
Serialize's is `naive_local()` (datetime/mod.rs:576–580), which for Utc never fails. `to_rfc3339` (:634–642) and
`to_rfc3339_opts` (:677–683) are the same function with `use_z` false or given; the self-test uses them for chrono's
own vectors. `to_rfc3339` and Debug write `overflowing_naive_local()` (:589–591; naive/datetime/mod.rs:609–617), whose
date may be one day past NaiveDate's range (BEFORE_MIN, AFTER_MAX, naive/date/mod.rs:1511–1516): the model's local
date is the same day arithmetic, and chrono's test_min_max_getters (datetime/tests.rs:1581–1610) is in the self-test.
NaiveDateTime's Serialize (naive/datetime/serde.rs:9–25) writes its Debug (naive/datetime/mod.rs:2066–2072: NaiveDate's
Debug, naive/date/mod.rs:2303–2322, `T`, NaiveTime's, naive/time/mod.rs:1504–1530), `write`'s text without the `Z`;
NaiveDate's Debug is the text before the `T`. **The port's choice** (ADR 014 Neutral): for a time outside chrono's
years, which chrono cannot hold, the writer keeps the same layout (a sign and at least four digits), as src/time.cyr
will.

**The reader** (ADR 014 Time 2). `read(text)` is chrono's Deserialize for DateTime<Utc> (datetime/serde.rs:93–100):
`DateTimeVisitor::visit_str` (:53–68; :62–67) is `value.parse::<DateTime<FixedOffset>>()`, the FromStr of
format/parse.rs:585–596, then `.with_timezone(&Utc)`, which keeps the instant (datetime/mod.rs:412–414; offset/mod.rs:
613–615). `DateTime<Utc>::from_str` (datetime/mod.rs:1889–1895) is the same. The text is a Rust &str: a Python str
holding a lone surrogate is refused. Whitespace below is `char::is_whitespace` (library/core/src/char/methods.rs:
1088–1094: ' ' and U+0009–U+000D, nothing else up to U+0084, and above that the White_Space property), with the
property read from the committed extract scripts/oracle/ucd/WhiteSpace-18.0.0.txt by this file's own reader (never a
hard-coded set; the counts, 11 data lines and 25 code points, are held). `trim_start` is
`trim_start_matches(char::is_whitespace)` (library/core/src/str/mod.rs:2224–2226). Item by item
(`parse_rfc3339_relaxed`, format/parse.rs:607–646; `parse_internal`, :323–571):
1. Year (`Numeric::Year`, width 4, signed; :376–421): skip whitespace; `-` or `+` then 1 or more digits, any number
   (`scan::number(s, 1, usize::MAX)`), negated for `-`; else 1 to 4 digits (a fifth digit is left for the next item).
   No U+2212 here. `set_year`: OutOfRange outside i32 (format/parsed.rs:208–210).
2. `Space("")` (skip whitespace, :367–369), `Literal("-")` (:346–354: TooShort when the input is shorter than the
   literal, Invalid when it does not start with it).
3. Month, `Space`, `-`, Day: skip whitespace, 1 or 2 digits each (`Numeric::Month` / `Day`, width 2, unsigned: a sign
   is Invalid); `set_month` 1..=12, `set_day` 1..=31, else OutOfRange (:335–340, :427–432).
4. The separator (:631–635): the next byte is `T`, `t` or a space (U+0020 only), consumed; any other byte is Invalid,
   a tab included; end of input is TooShort. No whitespace is skipped before it, so in "2012-12-12 T…" the space is
   the separator and `T` fails the hour: Invalid.
5. Hour, `Space`, `:`, Minute, `Space`, `:`, Second, as in 1–3, 1 or 2 digits each: `set_hour` 0..=23 (stored as
   hour_div_12 and hour_mod_12), `set_minute` 0..=59, `set_second` 0..=60 (:478–518).
6. The fraction (`Fixed::Nanosecond`, :461–466): only when the very next byte is `.` (no whitespace before it):
   `scan::nanosecond` (format/scan.rs:50–66), 1 to 9 digits scaled to nanoseconds (none is TooShort at the end of
   input, Invalid otherwise), every further ASCII digit skipped; `set_nanosecond`.
7. `Space`, then `trim_start` again (:637–638); then `UTC` in any ASCII case (`eq_ignore_ascii_case` on the next 3
   bytes, :639–640) is offset 0; otherwise `scan::timezone_offset(s, colon_or_space, true, false, true)`
   (format/scan.rs:189–280): `Z` or `z` is 0; else a sign, `+`, `-` or U+2212 (MINUS SIGN; any other is Invalid, none
   TooShort); two ASCII digits of hours (fewer than 2 bytes TooShort, a non-digit Invalid); any run of `:` and
   whitespace (`colon_or_space`, :183–187); two bytes of minutes, `0`–`5` then a digit, `6`–`9` then a digit
   OutOfRange, other bytes Invalid, fewer than 2 bytes TooShort (missing minutes are not allowed). Offsets run to
   ±99:59 here; `set_offset` keeps any i32 (:560–562).
8. FromStr (format/parse.rs:585–596): anything but whitespace left is TooLong; then `Parsed::to_datetime`
   (format/parsed.rs:903–918): `to_naive_datetime_with_offset` (:803–871): the date (`to_naive_date`, :587–731, the
   year-month-day branch: `NaiveDate::from_ymd_opt`, naive/date/mod.rs:196–204, OutOfRange for a day the month lacks
   or a year outside MIN_YEAR..=MAX_YEAR) and the time (`to_naive_time`, :749–782: second 60 is second 59 plus 10⁹
   nanoseconds, the leap second; `from_hms_nano_opt`), the date's error first; then `FixedOffset::east_opt`
   (offset/fixed.rs:62–68): an offset outside (-86400, 86400) is OutOfRange; then `from_local_datetime`
   (offset/mod.rs:587–593), whose `checked_sub_offset` (naive/datetime/mod.rs:593–601) is None, so Impossible, when
   the UTC date leaves MIN..=MAX (`pred_opt` / `succ_opt` at the ends, naive/date/mod.rs:1000–1045).
Errors come in that order: a setter's OutOfRange as its item is read, before anything after it.

**The error.** `ParseError` is chrono's `ParseError(ParseErrorKind)` (format/mod.rs:421–469): its `kind` is one of
OutOfRange, Impossible, NotEnough, Invalid, TooShort, TooLong, BadFormat, and str() is its Display (:474–486), exactly:
"input is out of range", "no possible date and time matching input", "input is not enough for unique date and time",
"input contains invalid characters", "premature end of input", "trailing input", "bad or unsupported format string".
`read` returns the error as a value (Rust's Result). Through `read`, five kinds occur: NotEnough cannot (the relaxed
reader sets every field `to_datetime` needs, and a FixedOffset is never ambiguous) and BadFormat cannot (it comes only
from `Item::Error`, which the reader's items do not hold). The self-test reaches NotEnough through `Parsed` itself, as
chrono's own tests do. serde_json wraps the Display text (`E::custom`, datetime/serde.rs:66) with its position; a
non-string JSON value is refused by serde's visitor with EXPECTING, "an RFC 3339 formatted date and time string"
(:58–60). The JSON layer is ADR 011's, not modelled here, apart from that text in --xcheck.

**The fields** (ADR 014 Time 3): `hour`, `minute`, `second`, `ordinal0`, `timestamp`, of the UTC time
(Timelike for DateTime, datetime/mod.rs:1381–1397, and Datelike, :1224–1252, through the naive local time, which is the
UTC one for Utc): `hms()` of the second of the day (secs rem_euclid 86400), so 59 during a leap second;
`ordinal() - 1` (naive/date/mod.rs:1678–1680); `timestamp()` is `secs` (datetime/mod.rs:200–204: days from CE less
UNIX_EPOCH_DAY 719163, times 86400, plus the second of the day).

**Differences** (ADR 014 Time 4). `sub(a, b)` is `a - b`, `a.signed_duration_since(b)` (datetime/mod.rs:553–558;
the Sub impl, :1767–1774), which is NaiveDateTime's (naive/datetime/mod.rs:818–825): the dates' difference in whole
days (`NaiveDate::signed_duration_since`, naive/date/mod.rs:1151–1162, computed there from 400-year cycles; the
difference of day counts) `checked_add` the times' (`NaiveTime::signed_duration_since`, naive/time/mod.rs:741–766):
`secs` the seconds of the day subtracted, plus 1 when a's is later and b is in a leap second, minus 1 when a's is
earlier and a is in a leap second; the fraction's difference split by div_euclid / rem_euclid 10⁹. The result is a
`TimeDelta` as chrono stores it (time_delta.rs:63–66: `secs` an i64 and `nanos` in [0, 10⁹)), bounded by MIN and MAX,
±i64::MAX milliseconds (:69–79), with chrono's constructors (`new` :86–97, `try_days` :150–152, `try_seconds`
:227–229, `try_milliseconds` :250–259, `microseconds` :268–272, `nanoseconds` :281–284), `checked_add` /
`checked_sub` (:381–405), negation (:519–531) and readers: `num_seconds` (:311–314, toward zero), `subsec_nanos`
(:375–377), `num_milliseconds` (:327–334, toward zero), `num_microseconds` and `num_nanoseconds` (:347–351, :364–368,
toward zero, None when the result leaves the i64). Two chrono times always give a TimeDelta (chrono's `expect(…,
"always in range")`). **Refused** (ValueError), in chrono's order, which takes the whole days first: (a) the days'
part alone, when `TimeDelta::try_days(days)` is None, that is when `days·86400` overflows the i64 or its magnitude
passes TD_MAX.secs, 9,223,372,036,854,775 (`try_seconds` is `new(secs, 0)`, and MIN's 0.193 s keeps -TD_MAX.secs - 1
out), even when the exact difference lies within the bounds (`sub((9223372036915200, 0), (86399, 0))`: 106,751,991,168
days are refused, the exact 9,223,372,036,828,801 s would fit); then (b) the sum, when `checked_add` leaves [TD_MIN,
TD_MAX]. The error names which. No two chrono times reach either; two BhvTimes far outside chrono's years can, and
what the port does there is ADR 009 row 16's question: M1b's range-edge sweep takes this rule, (a) then (b). Every other
pair of times gets chrono's rule.

**The coverage** (`--sites`, the pattern of libm_model.py's `--lowerings`). CHRONO_SITES is a hand-read table of every
site of rustsrc's recorded fact `chrono_sites()` (read off rust-old/src as text while writing it; this tool never
reads rust-old/): each site's meaning, an `import` (a `use chrono::…` leaf; the type becomes BhvTime), a `clock` read
(`Utc::now()`, the wall clock: not modelled, ADR 014 Time 5–6), a `method` of DateTime<Utc> or of the TimeDelta of
`now - then` (with the model functions that cover it), or `other`, not chrono at all (none in 2.1.0: storage.rs's
std::time::Duration is not a site, since the fact leaves out a `Duration::` path that the module's `use` binds to
std). DATETIME_OPS is a hand-read table, read the same way, of every row of rustsrc's recorded fact `datetime_ops()`,
what the library code does to a DateTime operand beyond chrono's API. In 2.1.0 those are ADR 014's four Subs (Time 4),
`now - then`: the left operand the by-value parameter `now: DateTime<Utc>`, the right a DATETIME_FIELDS field of the
fn's own struct, read through `self` and copied (DateTime<Utc> is Copy, datetime/mod.rs:1465–1469), so the operator
is chrono's `impl Sub<DateTime<Tz>> for DateTime<Tz>` (datetime/mod.rs:1767–1774: `signed_duration_since`, a
TimeDelta), which `sub` models. Each row names the chrono sites that read the TimeDelta (each a CHRONO_SITES row that
`sub` models, and every such row is read off exactly one operation) and what bhava does with the number:
`Belief::age_seconds` and `staleness_seconds` (belief.rs:192, :200) take the whole milliseconds, a negative count
clamped to 0, as f64 seconds; `EmotionalState::apply_decay` (mood/types.rs:327–346) takes the whole microseconds, or
the whole milliseconds when those leave the i64 (`map_or_else`), which two chrono times more than about 292,277 years
apart reach, so the fallback is live within chrono's range (the self-test holds it); `BiorhythmSet::modulate`
(rhythm.rs:232) takes the whole milliseconds, unclamped. DATETIME_FIELDS is rustsrc's recorded `datetime_fields()`,
ADR 014's six DateTime<Utc> fields in five serde structs, which serde writes and reads through `write` and `read`.
`--sites` holds the three facts to the tables exactly (as spec_facts.txt records them: D17, so it runs without
rust-old/) and requires every `model` the tables name to be a function of this file; under BHAVA_SPEC=check
(rust-old/ present) the facts are read afresh and must equal their record, and rust-old/src must be SPEC_SHA256's
text, the text the meanings were read from (libm_model.py's digest and value), so any edit to the spec stops it until
the tables are read again. Its last line: "rfc3339_ref --sites: <n> chrono sites (<m> modelled, <c> clock reads), <o>
DateTime operations, <f> DateTime fields, as frozen; <d> differences". It imports rustsrc.py, which loads MPFR through
mpfr_ref.py: when rustsrc.py does not import, for any reason (a SyntaxError while it is being edited, MPFR missing,
spec_facts.py ending the process for a BHAVA_SPEC other than unset or `check`), `--sites` prints one line and exits 2
(HostFailure, as gen_ucd.py's). The rest of this file needs nothing beyond the standard library.

**The cross-check** (`--xcheck`, non-gating; ADR 008, ADR 014 Consequences). selah recorded chrono 0.4.45's own output
from its Rust oracle in tests/golden/rfc3339.tsv: 1,169 rows, 1,140 `DateTime::to_json` (serde_json's text of a
`DateTime::from_timestamp(secs, nanos)`) and 29 `DateTime::from_json` (serde_json reading a JSON document). The rows
are read from selah's checkout at its tag SELAH_TAG (`git show`, as sharira's json_xcheck.py reads selah's rows), in
format 1 as selah writes it: a `s:` token escapes `\\\\`, `\\t`, `\\n`, `\\r`, `\\s` (a space) and `\\xNN`
(selah/scripts/oracle/src/main.rs:52–70, its README's "Tokens"), not golden.py's `%XX`. Each row is recomputed: a write
is `write`, quoted; a read of a JSON string is `read` (the time, or the Display text before serde_json's
" at line L column C"); a non-string document must be refused with EXPECTING. It reports agree / differ per kind and
never becomes a golden value, and a row that differs never gates: it is counted (the first 10 printed), and the exit
status stays 0 (ADR 014: recorded Rust output never gates; M0 part 3a). The file must be the one checked (SELAH_SHA256,
since a tag can move), read at `refs/tags/` by a git with no inherited GIT_* variable. A sibling not checked out,
without the tag, or holding another file is "unverified". Last line: "rfc3339_ref --xcheck: selah's <n> rows: <a>
agree, <d> differ" or "rfc3339_ref --xcheck: unverified (…)".

**The self-test** (the default). (1) chrono 0.4.45's own test vectors and doc examples for the items the reader uses
(format/parse.rs's tests: whitespace and literals, the year, the fraction, `TimezoneOffsetZ`, which is the reader's
offset scan), for `Parsed` (format/parsed.rs's tests: the setters, `to_naive_time`, `to_datetime`), for FromStr and
Deserialize (datetime/tests.rs, datetime/serde.rs, format/strftime.rs's `%+`, the docs, and chrono-0.4.45/tests/
wasm.rs:79, the one vector of chrono's tests/ directory, whose dateutils.rs and win_bindings.rs test the local time
zone and Windows bindings), for the writer (Serialize,
`to_rfc3339`, `to_rfc3339_opts` with every SecondsFormat, Debug of DateTime<Utc>, which writes the same text:
datetime/mod.rs:1823–1828, naive/date/mod.rs:2303–2322, naive/time/mod.rs:1504–1530, offset/utc.rs:142–146; Debug and
`to_rfc3339` of a DateTime<FixedOffset> whose local date lies past NaiveDate's range, datetime/tests.rs:1581–1610,
whose whole-minute offsets FixedOffset's Debug, offset/fixed.rs:155–169, writes as the writer does; NaiveDateTime's
serde text, naive/datetime/serde.rs:1156–1185, with signed years and leap seconds; NaiveDate's Debug docs,
naive/date/mod.rs:2291–2301), for the fields, and for `signed_duration_since` and TimeDelta's constructors and
`num_*` (time_delta.rs's tests, naive/{time,datetime,date}/tests.rs, the docs, NaiveTime's `Time - Time` table with its
leap seconds, naive/time/mod.rs:131–142), each with its file:line. (2) Python's datetime module, an independent
writer, reader (`fromisoformat`, on whole microseconds) and civil-date model for years 1..9999, over 10⁵ seeded
instants (no leap seconds), its arithmetic for `sub` and the truncations, and Python's calendar for every month's
length of years 1..9999. (3) Properties: `read(write(t)) == t` over that sample, a sample over chrono's whole
range and a sample of leap seconds; `sub(a, b) == -sub(b, a)`; `sub` against exact nanosecond arithmetic off leap
seconds; `sub`'s refusals, (a) then (b), at both ends of TimeDelta's bounds against the rule stated under
**Differences**. (4) Reader cases by hand, each derived from chrono's text: HAND_ERRORS, every error kind read() can
give, error precedence (a setter's OutOfRange at its item, east_opt's OutOfRange and FromStr's TooLong before
Impossible at the range's ends), the year and offset bounds, the offset's minutes and signs; HAND_READS, accepted
texts, leap seconds whose offset crosses midnight, and times at chrono's ends; READ_SLOTS, every White_Space code point
of the extract (all 25, looped from it) and the 19 LOOKALIKES (controls, format characters, a filler and a 4-byte
character, none White_Space) at each of the reader's 43 slots (between and inside every item, as the separator, after
the offset, alone); DIGIT_SLOTS, 6 non-ASCII decimal digits (2-, 3- and 4-byte) at each of 23 digit slots; times
outside chrono's range. (5) The White_Space reader, the site tables' own consistency (DATETIME_OPS' reads against
CHRONO_SITES; apply_decay's fallback at its i64 edge and within chrono's range), `--sites`' import guard (a
rustsrc.py that raises or ends the process at import is HostFailure, its message one line), `utc`'s refusals and the
command line's defaults. Last line "rfc3339_ref: self-test passes (N checks)".

**selah's src/rfc3339.cyr, read as a second transcription** (selah 1.0.0–1.0.2; its header lists the grammar item by
item). It agrees with chrono's text above on what is accepted and what each accepted text means, with one exception:
its range checks (rfc3339.cyr:295–298) hold the year, the fields and the offset, not the UTC time the offset makes,
so it accepts "+262142-12-31T23:59:59-00:01" and "-262143-01-01T00:00:00+00:01", which chrono refuses as Impossible
(the UTC date leaves NaiveDate's range). It returns no error kind, and runs every range check after the whole text is
scanned, where chrono stops at the first failing setter; its digit scan (:167) refuses a number above
922,337,203,685,477,589, where chrono's overflows above i64::MAX (both refuse: every such year is out of range). Its
writer and its 25 White_Space code points (rfc3339.cyr:125–146) equal chrono's and the extract's. This model follows
chrono's text.

**Interface:**
- constants: `MIN_YEAR`, `MAX_YEAR`, `MIN_SECS`, `MAX_SECS` (chrono's first and last second of its range), `KINDS`,
  `DISPLAY`, `EXPECTING`, `SECONDS_FORMATS`, `TD_MIN`, `TD_MAX`;
- `read_white_space(path)`, `parse_white_space(text, where)` (frozenset of code points; ValueError otherwise),
  `white_space()` (the extract's, cached), `is_whitespace(cp)`;
- `days_from_civil(y, m, d)`, `civil_from_days(z)`, `is_leap(y)`, `days_in_month(y, m)`, `from_ymd_opt(y, m, d)`
  (days or None), `from_hms_nano_opt(h, m, s, nano)` ((second of the day, nanos) or None), `num_days_from_ce(y,
  ordinal)`;
- `check_time(t)` → (secs, nanos), `in_chrono(t)`, `utc(y, mo, d, h=0, mi=0, s=0, nano=0, off=0)` (a FixedOffset
  local time's instant, as `from_local_datetime`; ValueError for a time chrono cannot build or the model does not
  represent);
- `write(secs, nanos)` → str; `write_rfc3339(secs, nanos, offset=0, secform="AutoSi", use_z=True)` → str;
- `read(text)` → (secs, nanos) or ParseError; `read_fixed(text)` → (secs, nanos, offset) or ParseError (DateTime<
  FixedOffset>'s FromStr); `ParseError(kind)` (`.kind`, str() the Display; equal by kind);
- `Parsed(**fields)` with chrono's setters `set_year`, `set_month`, `set_day`, `set_hour`, `set_minute`,
  `set_second`, `set_nanosecond`, `set_offset` and `to_naive_date`, `to_naive_time`, `to_naive_datetime_with_offset`,
  `to_datetime` (raising ParseError); `parse(parsed, text, items)` and `parse_internal(parsed, b, i, items)` over the
  items `("Literal", text)`, `("Space", text)`, `("Numeric", "Year"|"Month"|"Day"|"Hour"|"Minute"|"Second")`,
  `("Fixed", "Nanosecond"|"TimezoneOffsetZ")`; `DATE_ITEMS`, `TIME_ITEMS`; `parse_rfc3339_relaxed(parsed, b, i)`;
  the scans `scan_number(b, i, lo, hi)`, `scan_nanosecond(b, i)`, `colon_or_space(b, i)`,
  `scan_timezone_offset(b, i, allow_zulu, allow_missing_minutes, allow_tz_minus_sign)` (on a text's UTF-8 bytes `b`
  from byte `i`: the next index, and the value);
- `hour(t)`, `minute(t)`, `second(t)`, `ordinal0(t)`, `timestamp(t)`;
- `TimeDelta` (`.secs`, `.nanos`; `new`, `try_seconds`, `try_days`, `try_milliseconds`, `microseconds`,
  `nanoseconds`, `checked_add`, `checked_sub`, unary minus, `+` / `-` (which must not overflow), `num_seconds`,
  `subsec_nanos`, `num_milliseconds`, `num_microseconds`, `num_nanoseconds`, `total_nanos`), `sub(a, b)` → TimeDelta;
- `CHRONO_SITES`, `DATETIME_OPS` (`DATETIME_OP_IMPLS`: chrono's operator impls a row may name, each with its model),
  `DATETIME_FIELDS`, `SPEC_SHA256`, `sites(root)` → 0 / 1 (`HostFailure` when rustsrc.py does not import),
  `xcheck(selah)` → 0 (`Refusal` for what neither can read), `selah_unescape(payload)`, `self_test()` → the number
  of checks.

Exit codes: 0 the self-test passed, the facts are the tables', or selah's rows were compared (each differing row
counted, never gating) or selah is unverified; 1 a failed self-test, facts that differ from the tables (or the spec from
SPEC_SHA256), a fact that cannot be read, or a selah row it cannot model; 2 a usage error, or rustsrc.py that does not
import (`--sites`).
`--sites` and `--xcheck` run the self-test first.
"""
import calendar
import collections
import datetime
import fractions
import hashlib
import json
import math
import os
import pathlib
import re
import subprocess
import sys
import unicodedata

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

USAGE = "usage: python3 -I -B scripts/oracle/rfc3339_ref.py [--self-test] | --sites [root] | --xcheck [selah]"
WHITE_SPACE_FILE = HERE / "ucd" / "WhiteSpace-18.0.0.txt"
WHITE_SPACE_COUNTS = (11, 25)             # data lines, code points (scripts/oracle/ucd/README.md)

I64_MIN, I64_MAX = -(1 << 63), (1 << 63) - 1
I32_MIN, I32_MAX = -(1 << 31), (1 << 31) - 1
U32_MAX = (1 << 32) - 1
USIZE_MAX = (1 << 64) - 1
NANOS_PER_SEC = 1_000_000_000
SECS_PER_DAY = 86_400
MAX_YEAR = (I32_MAX >> 13) - 1            # naive/date/mod.rs:2446: 262142
MIN_YEAR = (I32_MIN >> 13) + 1            # naive/date/mod.rs:2451: -262143
UNIX_EPOCH_DAY = 719_163                  # datetime/mod.rs:2016

SELAH_TAG = "1.0.2"
SELAH_GOLDEN = "tests/golden/rfc3339.tsv"
SELAH_SHA256 = "f0d188d63ee78e774b2b07868eb7b6f24ff7dec258871515f13461bf4662cfb6"   # at 1.0.0, 1.0.1 and 1.0.2

# sha256 of rust-old/src's .rs files (libm_model.py's spec_digest and SPEC_SHA256): the text CHRONO_SITES and
# DATETIME_OPS were read from.
SPEC_SHA256 = "c0654aa91e7c316debb6b59ee501e416dea1c2229fd3c785026daf3e48487ee8"


class Refusal(Exception):
    """Facts or rows the tool cannot hold to its tables (exit 1)."""


class HostFailure(Exception):
    """rustsrc.py does not import, so `--sites` cannot read the spec's facts (exit 2; gen_ucd.py's HostFailure)."""


# ── Rust's whitespace: char::is_whitespace on the committed White_Space extract ──

_WS_DATA = re.compile(r"([0-9A-F]{4,6})(?:\.\.([0-9A-F]{4,6}))? *; White_Space # .*")
_WS_TOTAL = re.compile(r"# Total code points: (\d+)")
_white_space = None


def parse_white_space(text, where):
    """The White_Space code points of an extract's text (scripts/oracle/ucd/README.md), as a frozenset: every line is
    blank, a `#` comment, or a data line `XXXX[..YYYY] ; White_Space # …`, ascending and disjoint; the one
    `# Total code points: N` line equals the sum, and the counts are WHITE_SPACE_COUNTS. Anything else raises
    ValueError naming `where`."""
    if "\r" in text or text.startswith("\ufeff"):
        raise ValueError(f"{where}: a CR or a byte-order mark")
    ranges, total = [], None
    for n, line in enumerate(text.split("\n"), 1):
        if not line:
            continue
        if line.startswith("#"):
            m = _WS_TOTAL.fullmatch(line)
            if m:
                if total is not None:
                    raise ValueError(f"{where}:{n}: a second `# Total code points` line")
                total = int(m.group(1))
            continue
        m = _WS_DATA.fullmatch(line)
        if not m:
            raise ValueError(f"{where}:{n}: not a White_Space data line: {line!r}")
        lo = int(m.group(1), 16)
        hi = int(m.group(2), 16) if m.group(2) else lo
        if hi < lo or hi > 0x10FFFF or (ranges and lo <= ranges[-1][1]):
            raise ValueError(f"{where}:{n}: a range out of order or overlapping: {line!r}")
        ranges.append((lo, hi))
    points = sum(hi - lo + 1 for lo, hi in ranges)
    if total != points:
        raise ValueError(f"{where}: the Total line says {total}, the ranges hold {points}")
    if (len(ranges), points) != WHITE_SPACE_COUNTS:
        raise ValueError(f"{where}: {len(ranges)} ranges and {points} code points, not the recorded "
                         f"{WHITE_SPACE_COUNTS[0]} and {WHITE_SPACE_COUNTS[1]}")
    return frozenset(cp for lo, hi in ranges for cp in range(lo, hi + 1))


def read_white_space(path=WHITE_SPACE_FILE):
    """parse_white_space of a file, read as UTF-8 bytes (strict)."""
    path = pathlib.Path(path)
    try:
        text = path.read_bytes().decode("utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise ValueError(f"{path}: {type(exc).__name__}: {exc}") from None
    return parse_white_space(text, str(path))


def white_space():
    """The extract's White_Space set, read once."""
    global _white_space
    if _white_space is None:
        _white_space = read_white_space()
    return _white_space


def is_whitespace(cp):
    """`char::is_whitespace` (library/core/src/char/methods.rs:1088–1094): ' ' and U+0009–U+000D; false for the rest
    of U+0000–U+0084; above, the White_Space property (the extract)."""
    if cp == 0x20 or 0x09 <= cp <= 0x0D:
        return True
    if cp <= 0x84:
        return False
    return cp in white_space()


def _rust_str(text):
    """A Python str as a Rust &str's bytes (well-formed UTF-8); ValueError for anything else."""
    if not isinstance(text, str):
        raise ValueError(f"{text!r}: a Rust &str is text (a Python str)")
    try:
        return text.encode("utf-8")
    except UnicodeEncodeError:
        raise ValueError(f"{text!r}: a lone surrogate is no Rust char (a &str is well-formed UTF-8)") from None


def _char_at(b, i):
    """(code point, length in bytes) of the scalar value at byte i of well-formed UTF-8 b (`s.chars().next()`)."""
    c = b[i]
    if c < 0x80:
        return c, 1
    w = 2 if c < 0xE0 else 3 if c < 0xF0 else 4
    return ord(b[i:i + w].decode("utf-8")), w


def _trim_start(b, i):
    """`str::trim_start` (library/core/src/str/mod.rs:2224–2226) on b[i:]: the index past the leading whitespace."""
    n = len(b)
    while i < n:
        c = b[i]
        if c < 0x80:                                     # is_whitespace's ASCII arm, without the decode
            if c == 0x20 or 0x09 <= c <= 0x0D:
                i += 1
                continue
            break
        cp, w = _char_at(b, i)
        if not is_whitespace(cp):
            break
        i += w
    return i


# ── civil dates: Howard Hinnant's algorithms (selah's _sl_days_from_civil, _sl_civil_from_days) ──

def is_leap(y):
    """The proleptic Gregorian leap-year rule (chrono's YearFlags, any year: -4 and 0 are leap years)."""
    return y % 4 == 0 and (y % 100 != 0 or y % 400 == 0)


def days_in_month(y, m):
    if not 1 <= m <= 12:
        raise ValueError(f"month {m}")
    return (31, 29 if is_leap(y) else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)[m - 1]


def days_from_civil(y, m, d):
    """Days from 1970-01-01 to the proleptic Gregorian date (y, m, d), which must exist (ValueError otherwise):
    Hinnant's days_from_civil, Python's floor division standing for its `(y >= 0 ? y : y - 399) / 400`."""
    if not all(type(v) is int for v in (y, m, d)) or not 1 <= m <= 12 or not 1 <= d <= days_in_month(y, m):
        raise ValueError(f"no date ({y!r}, {m!r}, {d!r})")
    y -= 1 if m <= 2 else 0
    era = y // 400
    yoe = y - era * 400
    doy = (153 * (m - 3 if m > 2 else m + 9) + 2) // 5 + d - 1
    doe = yoe * 365 + yoe // 4 - yoe // 100 + doy
    return era * 146097 + doe - 719468


def civil_from_days(z):
    """The date (y, m, d) of day z from 1970-01-01: Hinnant's civil_from_days, any integer."""
    if type(z) is not int:
        raise ValueError(f"day {z!r}")
    z += 719468
    era = z // 146097
    doe = z - era * 146097
    yoe = (doe - doe // 1460 + doe // 36524 - doe // 146096) // 365
    doy = doe - (365 * yoe + yoe // 4 - yoe // 100)
    mp = (5 * doy + 2) // 153
    d = doy - (153 * mp + 2) // 5 + 1
    m = mp + 3 if mp < 10 else mp - 9
    return yoe + era * 400 + (1 if m <= 2 else 0), m, d


def from_ymd_opt(y, m, d):
    """`NaiveDate::from_ymd_opt` (naive/date/mod.rs:196–204; `from_mdf`, :151–156): the date's day from 1970-01-01,
    or None for a month or day that does not exist or a year outside MIN_YEAR..=MAX_YEAR. y is an i32, m and d u32."""
    if not (I32_MIN <= y <= I32_MAX and 0 <= m <= U32_MAX and 0 <= d <= U32_MAX):
        raise ValueError(f"from_ymd_opt({y}, {m}, {d}): outside i32 / u32")
    if not MIN_YEAR <= y <= MAX_YEAR or not 1 <= m <= 12 or not 1 <= d <= days_in_month(y, m):
        return None
    return days_from_civil(y, m, d)


def from_hms_nano_opt(hour, minute, sec, nano):
    """`NaiveTime::from_hms_nano_opt` (naive/time/mod.rs:428–437): (second of the day, nanos), or None. Its arguments
    are u32s (ValueError otherwise)."""
    if not all(type(v) is int and 0 <= v <= U32_MAX for v in (hour, minute, sec, nano)):
        raise ValueError(f"from_hms_nano_opt({hour!r}, {minute!r}, {sec!r}, {nano!r}): outside u32")
    if hour >= 24 or minute >= 60 or sec >= 60 or (nano >= NANOS_PER_SEC and sec != 59) or nano >= 2 * NANOS_PER_SEC:
        return None
    return hour * 3600 + minute * 60 + sec, nano


# ── the time ──

MIN_SECS = days_from_civil(MIN_YEAR, 1, 1) * SECS_PER_DAY                    # -262143-01-01T00:00:00
MAX_SECS = days_from_civil(MAX_YEAR, 12, 31) * SECS_PER_DAY + SECS_PER_DAY - 1  # 262142-12-31T23:59:59


def check_time(t):
    """t as (secs, nanos), checked: secs an i64, nanos in [0, 2·10⁹), 10⁹ or more only at a second whose secs
    rem_euclid 60 is 59 (the module docstring's time). ValueError otherwise."""
    if not (isinstance(t, tuple) and len(t) == 2 and all(type(v) is int for v in t)):
        raise ValueError(f"{t!r}: a time is (secs, nanos), two integers")
    secs, nanos = t
    if not I64_MIN <= secs <= I64_MAX:
        raise ValueError(f"{t!r}: secs outside the i64")
    if not 0 <= nanos < 2 * NANOS_PER_SEC:
        raise ValueError(f"{t!r}: nanos outside [0, 2·10⁹)")
    if nanos >= NANOS_PER_SEC and secs % 60 != 59:
        raise ValueError(f"{t!r}: a leap second (nanos >= 10⁹) away from second 59")
    return secs, nanos


def in_chrono(t):
    """True when chrono's DateTime<Utc> can hold t: its date lies in MIN_YEAR-01-01..=MAX_YEAR-12-31."""
    secs, _ = check_time(t)
    return MIN_SECS <= secs <= MAX_SECS


def utc(y, mo, d, h=0, mi=0, s=0, nano=0, off=0):
    """The instant of a local date and time at a fixed offset (east, in seconds), as chrono's
    `FixedOffset::east_opt(off).from_local_datetime(&NaiveDate::from_ymd_opt(y, mo, d).and_hms_nano_opt(h, mi, s,
    nano))` builds it (`with_ymd_and_hms` for nano 0; `Utc` is offset 0). ValueError for anything chrono would refuse
    (a date, time or offset that does not exist, a UTC date outside chrono's range), and for a leap second whose UTC
    second is not 59 (at an offset that is not whole minutes), which chrono builds (`overflowing_sub_offset` keeps the
    fraction, naive/time/mod.rs:787–792) but the model does not represent (check_time; the module docstring's time)."""
    days = from_ymd_opt(y, mo, d)
    tod = from_hms_nano_opt(h, mi, s, nano)
    if days is None or tod is None or not -SECS_PER_DAY < off < SECS_PER_DAY:
        raise ValueError(f"utc({y}, {mo}, {d}, {h}, {mi}, {s}, {nano}, {off}): chrono builds no such time")
    secs = days * SECS_PER_DAY + tod[0] - off
    if tod[1] >= NANOS_PER_SEC and secs % 60 != 59:
        raise ValueError(f"utc({y}, {mo}, {d}, {h}, {mi}, {s}, {nano}, {off}): a leap second whose UTC second is not "
                         f"59 (an offset that is not whole minutes): chrono builds it, the model does not represent it")
    t = check_time((secs, tod[1]))
    if not in_chrono(t):
        raise ValueError(f"utc({y}, {mo}, {d}, {h}, {mi}, {s}, {nano}, {off}): outside chrono's range")
    return t


# ── the writer: chrono's Serialize, write_rfc3339 ──

SECONDS_FORMATS = ("Secs", "Millis", "Micros", "Nanos", "AutoSi")   # format/formatting.rs:479–499


def _hundreds(n):
    """`write_hundreds` (format/formatting.rs:614–623): 0 <= n < 100 as two digits (fmt::Error otherwise)."""
    if not 0 <= n < 100:
        raise ValueError(f"write_hundreds({n}): fmt::Error")
    return chr(0x30 + n // 10) + chr(0x30 + n % 10)


def _offset_text(off, use_z):
    """`OffsetFormat { precision: Minutes, colons: Colon, allow_zulu: use_z, padding: Pad::Zero }.format(off)`
    (format/formatting.rs:395–469, as write_rfc3339 builds it, :557–563)."""
    if use_z and off == 0:
        return "Z"
    sign, off = ("-", -off) if off < 0 else ("+", off)
    minutes = (off + 30) // 60                     # Minutes: round the seconds to the nearest minute
    mins, hours = minutes % 60, minutes // 60
    head = sign + "0" + chr(0x30 + hours) if hours < 10 else sign + _hundreds(hours)
    return head + ":" + _hundreds(mins)


def write_rfc3339(secs, nanos, offset=0, secform="AutoSi", use_z=True):
    """`write_rfc3339(w, naive_local, offset, secform, use_z)` (format/formatting.rs:504–564) of the instant (secs,
    nanos) at a fixed offset (east, in seconds): the local date and time, then the offset."""
    check_time((secs, nanos))
    if type(offset) is not int or not -SECS_PER_DAY < offset < SECS_PER_DAY:
        raise ValueError(f"offset {offset!r}: FixedOffset::east_opt takes (-86400, 86400)")
    if secform not in SECONDS_FORMATS:
        raise ValueError(f"SecondsFormat {secform!r}")
    days, sod = divmod(secs + offset, SECS_PER_DAY)          # naive_local: the UTC time plus the offset, frac kept
    year, month, day = civil_from_days(days)
    if 0 <= year <= 9999:
        out = _hundreds(year // 100) + _hundreds(year % 100)
    else:
        out = f"{year:+05d}"                                 # `{year:+05}`: ISO 8601's explicit sign (:517)
    out += "-" + _hundreds(month) + "-" + _hundreds(day) + "T"
    hour, minute, sec = sod // 3600, sod // 60 % 60, sod % 60     # hms (naive/time/mod.rs:874–880)
    nano = nanos
    if nano >= NANOS_PER_SEC:                                # a leap second prints as second 60 (:528–531)
        sec += 1
        nano -= NANOS_PER_SEC
    out += _hundreds(hour) + ":" + _hundreds(minute) + ":" + _hundreds(sec)
    if secform == "Millis":
        out += f".{nano // 1_000_000:03d}"
    elif secform == "Micros":
        out += f".{nano // 1000:06d}"
    elif secform == "Nanos":
        out += f".{nano:09d}"
    elif secform == "AutoSi" and nano != 0:
        if nano % 1_000_000 == 0:
            out += f".{nano // 1_000_000:03d}"
        elif nano % 1000 == 0:
            out += f".{nano // 1000:06d}"
        else:
            out += f".{nano:09d}"
    return out + _offset_text(offset, use_z)


def write(secs, nanos):
    """chrono's Serialize for DateTime<Utc> (datetime/serde.rs:32–51): `write_rfc3339(…, SecondsFormat::AutoSi, true)`
    at offset 0. For a time outside chrono's years (which chrono cannot hold) the layout is kept: the port's choice
    (ADR 014 Neutral)."""
    return write_rfc3339(secs, nanos, 0, "AutoSi", True)


# ── the reader: chrono's Deserialize, parse_rfc3339_relaxed ──

KINDS = ("OutOfRange", "Impossible", "NotEnough", "Invalid", "TooShort", "TooLong", "BadFormat")
OUT_OF_RANGE, IMPOSSIBLE, NOT_ENOUGH, INVALID, TOO_SHORT, TOO_LONG, BAD_FORMAT = KINDS   # format/mod.rs:498–504
DISPLAY = {                                                                              # format/mod.rs:474–486
    OUT_OF_RANGE: "input is out of range",
    IMPOSSIBLE: "no possible date and time matching input",
    NOT_ENOUGH: "input is not enough for unique date and time",
    INVALID: "input contains invalid characters",
    TOO_SHORT: "premature end of input",
    TOO_LONG: "trailing input",
    BAD_FORMAT: "bad or unsupported format string",
}
EXPECTING = "an RFC 3339 formatted date and time string"     # DateTimeVisitor::expecting, datetime/serde.rs:58–60


class ParseError(Exception):
    """chrono's `ParseError(ParseErrorKind)` (format/mod.rs:421–469): `kind`, one of KINDS; str() is its Display
    (format/mod.rs:474–486). Two are equal when their kinds are."""

    def __init__(self, kind):
        if kind not in KINDS:
            raise ValueError(f"ParseErrorKind {kind!r}")
        super().__init__(kind)
        self.kind = kind

    def __str__(self):
        return DISPLAY[self.kind]

    def __repr__(self):
        return f"ParseError({self.kind})"

    def __eq__(self, other):
        return isinstance(other, ParseError) and other.kind == self.kind

    def __hash__(self):
        return hash(("ParseError", self.kind))


def _digit(c):
    return 0x30 <= c <= 0x39


def scan_number(b, i, lo, hi):
    """`scan::number(s, min, max)` (format/scan.rs:17–46) on b[i:]: (next index, value). TooShort when fewer than
    `lo` bytes remain, Invalid when a non-digit comes before `lo` digits, OutOfRange past i64::MAX; at most `hi`
    digits are taken."""
    if len(b) - i < lo:
        raise ParseError(TOO_SHORT)
    n = 0
    end = min(hi, len(b) - i)
    for k in range(end):
        c = b[i + k]
        if not _digit(c):
            if k < lo:
                raise ParseError(INVALID)
            return i + k, n
        n = n * 10 + (c - 0x30)                      # checked_mul then checked_add
        if n > I64_MAX:
            raise ParseError(OUT_OF_RANGE)
    return i + end, n


_SCALE = (0, 100_000_000, 10_000_000, 1_000_000, 100_000, 10_000, 1_000, 100, 10, 1)


def scan_nanosecond(b, i):
    """`scan::nanosecond` (format/scan.rs:50–66) on b[i:]: 1 to 9 digits scaled to nanoseconds, every further ASCII
    digit skipped (`trim_start_matches(|c| c.is_ascii_digit())`)."""
    j, v = scan_number(b, i, 1, 9)
    v *= _SCALE[j - i]
    if v > 999_999_999:
        raise AssertionError("scan_nanosecond: chrono's checked_mul cannot overflow")
    while j < len(b) and _digit(b[j]):
        j += 1
    return j, v


def colon_or_space(b, i):
    """`scan::colon_or_space` (format/scan.rs:183–187): `trim_start_matches(|c| c == ':' || c.is_whitespace())`."""
    n = len(b)
    while i < n:
        cp, w = _char_at(b, i)
        if cp != 0x3A and not is_whitespace(cp):
            break
        i += w
    return i


def scan_timezone_offset(b, i, allow_zulu, allow_missing_minutes, allow_tz_minus_sign):
    """`scan::timezone_offset(s, colon_or_space, allow_zulu, allow_missing_minutes, allow_tz_minus_sign)`
    (format/scan.rs:189–280) on b[i:]: (next index, offset in seconds east). Only `colon_or_space` is modelled for
    `consume_colon` (the relaxed reader's and TimezoneOffsetZ's)."""
    n = len(b)
    if allow_zulu and i < n and b[i] in (0x5A, 0x7A):
        return i + 1, 0
    if i >= n:
        raise ParseError(TOO_SHORT)
    cp, w = _char_at(b, i)
    if cp == 0x2B:
        negative = False
    elif cp == 0x2D:
        negative = True
    elif cp == 0x2212:                                       # MINUS SIGN
        if not allow_tz_minus_sign:
            raise ParseError(INVALID)
        negative = True
    else:
        raise ParseError(INVALID)
    i += w
    if n - i < 2:                                            # digits(s): TooShort
        raise ParseError(TOO_SHORT)
    h1, h2 = b[i], b[i + 1]
    if not (_digit(h1) and _digit(h2)):
        raise ParseError(INVALID)
    hours = (h1 - 0x30) * 10 + (h2 - 0x30)
    i = colon_or_space(b, i + 2)
    if n - i >= 2:
        m1, m2 = b[i], b[i + 1]
        if 0x30 <= m1 <= 0x35 and _digit(m2):
            minutes = (m1 - 0x30) * 10 + (m2 - 0x30)
        elif 0x36 <= m1 <= 0x39 and _digit(m2):
            raise ParseError(OUT_OF_RANGE)
        else:
            raise ParseError(INVALID)
    elif allow_missing_minutes:
        minutes = 0
    else:
        raise ParseError(TOO_SHORT)
    rest = n - i
    if rest >= 2:
        i += 2
    elif rest != 0:
        raise ParseError(TOO_SHORT)
    seconds = hours * 3600 + minutes * 60
    return i, -seconds if negative else seconds


class Parsed:
    """chrono's `Parsed` (format/parsed.rs:130–175): the fields the reader sets, each None until set. A field holds
    what its Rust type holds (year and offset an i32; the rest u32): any other value is a struct literal Rust would not
    compile (ValueError). Setters and builders raise ParseError, as chrono's return it."""
    I32_FIELDS = ("year", "offset")
    U32_FIELDS = ("month", "day", "hour_div_12", "hour_mod_12", "minute", "second", "nanosecond")
    FIELDS = ("year", "month", "day", "hour_div_12", "hour_mod_12", "minute", "second", "nanosecond", "offset")

    def __init__(self, **fields):
        for name in self.FIELDS:
            setattr(self, name, None)
        for name, value in fields.items():
            if name not in self.FIELDS:
                raise ValueError(f"Parsed field {name!r} is not modelled")
            self._store(name, value)

    def _store(self, name, value):
        lo, hi = (I32_MIN, I32_MAX) if name in self.I32_FIELDS else (0, U32_MAX)
        if type(value) is not int or not lo <= value <= hi:
            raise ValueError(f"Parsed.{name} = {value!r}: outside its Rust type")
        setattr(self, name, value)

    def fields(self):
        """{name: value} of the fields set (chrono's `parsed!` macro in its tests)."""
        return {k: getattr(self, k) for k in self.FIELDS if getattr(self, k) is not None}

    def _set(self, name, value):
        """`set_if_consistent` (format/parsed.rs:180–188): Impossible when already set to another value."""
        old = getattr(self, name)
        if old is not None and old != value:
            raise ParseError(IMPOSSIBLE)
        self._store(name, value)

    @staticmethod
    def _i64(value):
        if type(value) is not int or not I64_MIN <= value <= I64_MAX:
            raise ValueError(f"{value!r}: a setter takes an i64")
        return value

    def set_year(self, value):
        """format/parsed.rs:208–210: OutOfRange outside i32."""
        if not I32_MIN <= self._i64(value) <= I32_MAX:
            raise ParseError(OUT_OF_RANGE)
        self._set("year", value)

    def set_month(self, value):
        """:335–340: 1..=12."""
        if not 1 <= self._i64(value) <= 12:
            raise ParseError(OUT_OF_RANGE)
        self._set("month", value)

    def set_day(self, value):
        """:427–432: 1..=31."""
        if not 1 <= self._i64(value) <= 31:
            raise ParseError(OUT_OF_RANGE)
        self._set("day", value)

    def set_hour(self, value):
        """:478–486: 0..=11 as (0, h), 12..=23 as (1, h - 12)."""
        value = self._i64(value)
        if 0 <= value <= 11:
            div, mod = 0, value
        elif 12 <= value <= 23:
            div, mod = 1, value - 12
        else:
            raise ParseError(OUT_OF_RANGE)
        self._set("hour_div_12", div)
        self._set("hour_mod_12", mod)

    def set_minute(self, value):
        """:496–501: 0..=59."""
        if not 0 <= self._i64(value) <= 59:
            raise ParseError(OUT_OF_RANGE)
        self._set("minute", value)

    def set_second(self, value):
        """:513–518: 0..=60 (60 a leap second)."""
        if not 0 <= self._i64(value) <= 60:
            raise ParseError(OUT_OF_RANGE)
        self._set("second", value)

    def set_nanosecond(self, value):
        """:530–535: 0..=999,999,999."""
        if not 0 <= self._i64(value) <= 999_999_999:
            raise ParseError(OUT_OF_RANGE)
        self._set("nanosecond", value)

    def set_offset(self, value):
        """:560–562: OutOfRange outside i32."""
        if not I32_MIN <= self._i64(value) <= I32_MAX:
            raise ParseError(OUT_OF_RANGE)
        self._set("offset", value)

    def to_naive_date(self):
        """format/parsed.rs:587–731, for the fields modelled: with year, month and day, `NaiveDate::from_ymd_opt`
        (OutOfRange when it is None; the ISO-week, ordinal and quarter checks hold with none of their fields set);
        without all three, no branch matches: NotEnough. The day from 1970-01-01."""
        if self.year is not None and self.month is not None and self.day is not None:
            days = from_ymd_opt(self.year, self.month, self.day)
            if days is None:
                raise ParseError(OUT_OF_RANGE)
            return days
        raise ParseError(NOT_ENOUGH)

    def to_naive_time(self):
        """format/parsed.rs:749–782: (second of the day, nanos); second 60 is second 59 plus 10⁹ nanoseconds."""
        if self.hour_div_12 is None:
            raise ParseError(NOT_ENOUGH)
        if self.hour_div_12 > 1:
            raise ParseError(OUT_OF_RANGE)
        if self.hour_mod_12 is None:
            raise ParseError(NOT_ENOUGH)
        if self.hour_mod_12 > 11:
            raise ParseError(OUT_OF_RANGE)
        hour = self.hour_div_12 * 12 + self.hour_mod_12
        if self.minute is None:
            raise ParseError(NOT_ENOUGH)
        if self.minute > 59:
            raise ParseError(OUT_OF_RANGE)
        sec = 0 if self.second is None else self.second
        if sec <= 59:
            second, nano = sec, 0
        elif sec == 60:
            second, nano = 59, NANOS_PER_SEC
        else:
            raise ParseError(OUT_OF_RANGE)
        if self.nanosecond is not None:
            if self.nanosecond <= 999_999_999 and self.second is not None:
                nano += self.nanosecond
            elif self.nanosecond <= 999_999_999:
                raise ParseError(NOT_ENOUGH)                 # second is missing
            else:
                raise ParseError(OUT_OF_RANGE)
        tod = from_hms_nano_opt(hour, self.minute, second, nano)
        if tod is None:
            raise ParseError(OUT_OF_RANGE)
        return tod

    def to_naive_datetime_with_offset(self, offset):
        """format/parsed.rs:803–871 without a timestamp field: (day, second of the day, nanos) when the date and the
        time both build; else the date's error, then the time's ("reproduce the previous error(s)")."""
        date = time = None
        date_error = time_error = None
        try:
            date = self.to_naive_date()
        except ParseError as exc:
            date_error = exc
        try:
            time = self.to_naive_time()
        except ParseError as exc:
            time_error = exc
        if date_error is None and time_error is None:
            return date, time[0], time[1]
        raise date_error if date_error is not None else time_error

    def to_datetime(self):
        """format/parsed.rs:903–918: (secs, nanos, offset) of the UTC instant. NotEnough without an offset (and no
        timestamp, which is not modelled); the naive datetime's error; OutOfRange for an offset FixedOffset::east_opt
        refuses (offset/fixed.rs:62–68); Impossible when `from_local_datetime` (offset/mod.rs:587–593) finds the UTC
        time off NaiveDateTime's range (checked_sub_offset, naive/datetime/mod.rs:593–601)."""
        if self.offset is None:
            raise ParseError(NOT_ENOUGH)
        offset = self.offset
        days, sod, frac = self.to_naive_datetime_with_offset(offset)
        if not -SECS_PER_DAY < offset < SECS_PER_DAY:
            raise ParseError(OUT_OF_RANGE)
        # NaiveTime::overflowing_sub_offset (naive/time/mod.rs:787–792): the fraction is kept, the day moves by -1, 0
        # or 1; then pred_opt / succ_opt, None past NaiveDate::MIN / MAX.
        shift, sod = divmod(sod - offset, SECS_PER_DAY)
        days += shift
        if not days_from_civil(MIN_YEAR, 1, 1) <= days <= days_from_civil(MAX_YEAR, 12, 31):
            raise ParseError(IMPOSSIBLE)
        return days * SECS_PER_DAY + sod, frac, offset


# parse_internal's numeric items (format/parse.rs:381–402): (width, signed, setter).
NUMERIC = {
    "Year": (4, True, "set_year"), "Month": (2, False, "set_month"), "Day": (2, False, "set_day"),
    "Hour": (2, False, "set_hour"), "Minute": (2, False, "set_minute"), "Second": (2, False, "set_second"),
}
# parse_rfc3339_relaxed's items (format/parse.rs:607–627).
DATE_ITEMS = (("Numeric", "Year"), ("Space", ""), ("Literal", "-"), ("Numeric", "Month"), ("Space", ""),
              ("Literal", "-"), ("Numeric", "Day"))
TIME_ITEMS = (("Numeric", "Hour"), ("Space", ""), ("Literal", ":"), ("Numeric", "Minute"), ("Space", ""),
              ("Literal", ":"), ("Numeric", "Second"), ("Fixed", "Nanosecond"), ("Space", ""))


def parse_internal(parsed, b, i, items):
    """`parse_internal` (format/parse.rs:323–571) for the items modelled, on b[i:]: the index after them.
    `Literal` (:346–354), `Space` (:367–369), `Numeric` (:376–421: skip whitespace; a signed item takes `-` or `+` and
    any number of digits, else at most its width), `Fixed::Nanosecond` (:461–466), and `Fixed::TimezoneOffsetZ`
    (:531–540; the self-test's: the offset scan the reader also makes). Any other item raises ValueError."""
    for item in items:
        kind, arg = item
        if kind == "Literal":
            p = arg.encode("utf-8")
            if len(b) - i < len(p):
                raise ParseError(TOO_SHORT)
            if not b.startswith(p, i):
                raise ParseError(INVALID)
            i += len(p)
        elif kind == "Space":
            i = _trim_start(b, i)
        elif kind == "Numeric" and arg in NUMERIC:
            width, signed, setter = NUMERIC[arg]
            i = _trim_start(b, i)
            if signed and b.startswith(b"-", i):
                i, v = scan_number(b, i + 1, 1, USIZE_MAX)
                v = 0 - v                                    # 0i64.checked_sub(v): v <= i64::MAX, never fails
            elif signed and b.startswith(b"+", i):
                i, v = scan_number(b, i + 1, 1, USIZE_MAX)
            else:
                i, v = scan_number(b, i, 1, width)
            getattr(parsed, setter)(v)
        elif kind == "Fixed" and arg == "Nanosecond":
            if b.startswith(b".", i):
                i, nano = scan_nanosecond(b, i + 1)
                parsed.set_nanosecond(nano)
        elif kind == "Fixed" and arg == "TimezoneOffsetZ":
            i, off = scan_timezone_offset(b, _trim_start(b, i), True, False, True)
            parsed.set_offset(off)
        else:
            raise ValueError(f"item {item!r} is not modelled")
    return i


def parse(parsed, text, items):
    """`format::parse` (format/parse.rs:285–295): parse_internal over the whole text; anything left is TooLong."""
    b = _rust_str(text)
    if parse_internal(parsed, b, 0, items) != len(b):
        raise ParseError(TOO_LONG)


def parse_rfc3339_relaxed(parsed, b, i):
    """`parse_rfc3339_relaxed` (format/parse.rs:607–646) on b[i:]: the index after the offset."""
    i = parse_internal(parsed, b, i, DATE_ITEMS)
    if i >= len(b):
        raise ParseError(TOO_SHORT)
    if b[i] not in (0x74, 0x54, 0x20):                       # 't', 'T', ' '
        raise ParseError(INVALID)
    i = parse_internal(parsed, b, i + 1, TIME_ITEMS)
    i = _trim_start(b, i)
    if len(b) - i >= 3 and b[i:i + 3].lower() == b"utc":    # eq_ignore_ascii_case: ASCII letters only
        i, offset = i + 3, 0
    else:
        i, offset = scan_timezone_offset(b, i, True, False, True)
    parsed.set_offset(offset)
    return i


def read_fixed(text):
    """`DateTime<FixedOffset>::from_str` (format/parse.rs:585–596): (secs, nanos, offset) of the instant, or the
    ParseError."""
    b = _rust_str(text)
    parsed = Parsed()
    try:
        i = parse_rfc3339_relaxed(parsed, b, 0)
        if _trim_start(b, i) != len(b):
            raise ParseError(TOO_LONG)
        return parsed.to_datetime()
    except ParseError as exc:
        return ParseError(exc.kind)


def read(text):
    """chrono's Deserialize for DateTime<Utc> (datetime/serde.rs:93–100): the FromStr of DateTime<FixedOffset>, then
    `with_timezone(&Utc)`. (secs, nanos), or the ParseError."""
    r = read_fixed(text)
    return r if isinstance(r, ParseError) else (r[0], r[1])


# ── the fields ──

def hour(t):
    """`Timelike::hour` of a DateTime<Utc> (datetime/mod.rs:1383–1385; NaiveTime's hms, naive/time/mod.rs:874–880)."""
    return check_time(t)[0] % SECS_PER_DAY // 3600


def minute(t):
    """`Timelike::minute` (datetime/mod.rs:1387–1389)."""
    return check_time(t)[0] % SECS_PER_DAY // 60 % 60


def second(t):
    """`Timelike::second` (datetime/mod.rs:1391–1393): 59 during a leap second."""
    return check_time(t)[0] % SECS_PER_DAY % 60


def ordinal0(t):
    """`Datelike::ordinal0` (datetime/mod.rs:1250–1252; naive/date/mod.rs:1678–1680): the day of the year from 0."""
    days = check_time(t)[0] // SECS_PER_DAY
    y, _, _ = civil_from_days(days)
    return days - days_from_civil(y, 1, 1)


def timestamp(t):
    """`DateTime::timestamp` (datetime/mod.rs:200–204): the Unix seconds."""
    return check_time(t)[0]


def num_days_from_ce(y, ordinal):
    """`NaiveDate::num_days_from_ce` (naive/date/mod.rs:1454–1466), transcribed (the self-test's second reading of
    timestamp()): Rust's i32 `/` truncates and `>>` floors, on values that are never negative here."""
    year, ndays = y - 1, 0
    if year < 0:
        excess = 1 + (-year) // 400
        year += excess * 400
        ndays -= excess * 146_097
    div_100 = year // 100
    ndays += ((year * 1461) >> 2) - div_100 + (div_100 >> 2)
    return ndays + ordinal


# ── TimeDelta and differences ──

def _tdiv(a, b):
    """Rust's integer `/` (toward zero)."""
    q = abs(a) // abs(b)
    return q if (a < 0) == (b < 0) else -q


def _i64(v):
    """Some(v) when v fits the i64 (Rust's checked arithmetic), else None."""
    return v if I64_MIN <= v <= I64_MAX else None


class TimeDelta:
    """chrono's TimeDelta (time_delta.rs:63–66): `secs` an i64, `nanos` in [0, 10⁹). The constructor is the struct
    literal (chrono's own `TimeDelta { secs, nanos }`); the named constructors are chrono's."""
    __slots__ = ("secs", "nanos")

    def __init__(self, secs, nanos):
        if type(secs) is not int or type(nanos) is not int or not I64_MIN <= secs <= I64_MAX \
                or not 0 <= nanos < NANOS_PER_SEC:
            raise ValueError(f"TimeDelta {{ secs: {secs!r}, nanos: {nanos!r} }}")
        self.secs, self.nanos = secs, nanos

    def __eq__(self, other):
        return isinstance(other, TimeDelta) and (self.secs, self.nanos) == (other.secs, other.nanos)

    def __hash__(self):
        return hash((self.secs, self.nanos))

    def __repr__(self):
        return f"TimeDelta {{ secs: {self.secs}, nanos: {self.nanos} }}"

    def total_nanos(self):
        """secs·10⁹ + nanos (exact; the tests' `secs as i128 * 1_000_000_000 + nanos as i128`)."""
        return self.secs * NANOS_PER_SEC + self.nanos

    @staticmethod
    def new(secs, nanos):
        """time_delta.rs:86–97: None outside [MIN, MAX] or for nanos >= 10⁹ (nanos a u32)."""
        if not I64_MIN <= secs <= I64_MAX or not 0 <= nanos <= U32_MAX:
            raise ValueError(f"TimeDelta::new({secs}, {nanos}): outside i64 / u32")
        if secs < TD_MIN.secs or secs > TD_MAX.secs or nanos >= NANOS_PER_SEC \
                or (secs == TD_MAX.secs and nanos > TD_MAX.nanos) or (secs == TD_MIN.secs and nanos < TD_MIN.nanos):
            return None
        return TimeDelta(secs, nanos)

    @staticmethod
    def try_seconds(seconds):
        """time_delta.rs:227–229."""
        return TimeDelta.new(seconds, 0)

    @staticmethod
    def try_days(days):
        """time_delta.rs:150–152: days.checked_mul(86_400), then try_seconds."""
        secs = _i64(days * SECS_PER_DAY)
        return None if secs is None else TimeDelta.try_seconds(secs)

    @staticmethod
    def try_milliseconds(ms):
        """time_delta.rs:250–259: None below -i64::MAX; MAX is i64::MAX milliseconds."""
        if not I64_MIN <= ms <= I64_MAX:
            raise ValueError(f"try_milliseconds({ms}): outside i64")
        if ms < -I64_MAX:
            return None
        secs, millis = divmod(ms, 1000)                      # div_mod_floor_64 (:658–661)
        return TimeDelta(secs, millis * 1_000_000)

    @staticmethod
    def microseconds(us):
        """time_delta.rs:268–272 (always in range)."""
        if not I64_MIN <= us <= I64_MAX:
            raise ValueError(f"microseconds({us}): outside i64")
        secs, micros = divmod(us, 1_000_000)
        return TimeDelta(secs, micros * 1000)

    @staticmethod
    def nanoseconds(ns):
        """time_delta.rs:281–284 (always in range)."""
        if not I64_MIN <= ns <= I64_MAX:
            raise ValueError(f"nanoseconds({ns}): outside i64")
        secs, nanos = divmod(ns, NANOS_PER_SEC)
        return TimeDelta(secs, nanos)

    def checked_add(self, rhs):
        """time_delta.rs:381–391."""
        secs, nanos = self.secs + rhs.secs, self.nanos + rhs.nanos
        if nanos >= NANOS_PER_SEC:
            nanos -= NANOS_PER_SEC
            secs += 1
        return TimeDelta.new(secs, nanos) if I64_MIN <= secs <= I64_MAX else None

    def checked_sub(self, rhs):
        """time_delta.rs:395–405."""
        secs, nanos = self.secs - rhs.secs, self.nanos - rhs.nanos
        if nanos < 0:
            nanos += NANOS_PER_SEC
            secs -= 1
        return TimeDelta.new(secs, nanos) if I64_MIN <= secs <= I64_MAX else None

    def __neg__(self):
        """time_delta.rs:519–531."""
        if self.nanos == 0:
            return TimeDelta(-self.secs, 0)
        return TimeDelta(-self.secs - 1, NANOS_PER_SEC - self.nanos)

    def __add__(self, rhs):
        """`TimeDelta + TimeDelta` (time_delta.rs:533–540): checked_add, which must succeed."""
        out = self.checked_add(rhs)
        if out is None:
            raise ValueError("`TimeDelta + TimeDelta` overflowed")
        return out

    def __sub__(self, rhs):
        """time_delta.rs:542–549."""
        out = self.checked_sub(rhs)
        if out is None:
            raise ValueError("`TimeDelta - TimeDelta` overflowed")
        return out

    def num_seconds(self):
        """time_delta.rs:311–314: toward zero."""
        return self.secs + 1 if self.secs < 0 and self.nanos > 0 else self.secs

    def subsec_nanos(self):
        """time_delta.rs:375–377: negative for a negative TimeDelta."""
        return self.nanos - NANOS_PER_SEC if self.secs < 0 and self.nanos > 0 else self.nanos

    def num_milliseconds(self):
        """time_delta.rs:327–334: num_seconds·1000 + subsec_nanos / 10⁶ (toward zero); never overflows."""
        out = self.num_seconds() * 1000 + _tdiv(self.subsec_nanos(), 1_000_000)
        if _i64(out) is None:
            raise AssertionError("num_milliseconds overflowed: TimeDelta's bounds prevent it")
        return out

    def num_microseconds(self):
        """time_delta.rs:347–351: None when num_seconds·10⁶ or the sum leaves the i64."""
        secs_part = _i64(self.num_seconds() * 1_000_000)
        return None if secs_part is None else _i64(secs_part + _tdiv(self.subsec_nanos(), 1000))

    def num_nanoseconds(self):
        """time_delta.rs:364–368: None when num_seconds·10⁹ or the sum leaves the i64."""
        secs_part = _i64(self.num_seconds() * NANOS_PER_SEC)
        return None if secs_part is None else _i64(secs_part + self.subsec_nanos())


# time_delta.rs:69–79: MIN is -i64::MAX milliseconds, MAX i64::MAX milliseconds (Rust's `/` and `%` truncate).
TD_MIN = TimeDelta(_tdiv(-I64_MAX, 1000) - 1, NANOS_PER_SEC + (-I64_MAX - 1000 * _tdiv(-I64_MAX, 1000)) * 1_000_000)
TD_MAX = TimeDelta(_tdiv(I64_MAX, 1000), (I64_MAX - 1000 * _tdiv(I64_MAX, 1000)) * 1_000_000)


def sub(a, b):
    """`a - b` = `a.signed_duration_since(b)` (datetime/mod.rs:553–558, :1767–1774; naive/datetime/mod.rs:818–825):
    the dates' difference in days, `checked_add` the times' (naive/time/mod.rs:741–766, the leap-second rule). A
    TimeDelta. ValueError, in chrono's order, (a) when the days' part alone fails `TimeDelta::try_days` (days·86400
    overflows the i64 or its magnitude passes TD_MAX.secs), even if the exact difference would fit, then (b) when
    `checked_add` leaves [TD_MIN, TD_MAX]; the error names which. No two chrono times reach either (ADR 009 row 16)."""
    (sa, na), (sb, nb) = check_time(a), check_time(b)
    da, ta = divmod(sa, SECS_PER_DAY)
    db, tb = divmod(sb, SECS_PER_DAY)
    date_part = TimeDelta.try_days(da - db)              # naive/date/mod.rs:1151–1162: expect "always in range"
    if date_part is None:
        raise ValueError(f"sub({a!r}, {b!r}): (a) the days' part, TimeDelta::try_days({da - db}), is beyond "
                         f"TimeDelta's bounds, which no two chrono times reach; the port's answer is ADR 009 row 16's "
                         f"(M1b)")
    secs, frac = ta - tb, na - nb
    if ta > tb and nb >= NANOS_PER_SEC:                  # `secs` may contain a leap second yet to be counted
        secs += 1
    elif ta < tb and na >= NANOS_PER_SEC:
        secs -= 1
    secs_from_frac, frac = divmod(frac, NANOS_PER_SEC)   # div_euclid, rem_euclid
    time_part = TimeDelta.new(secs + secs_from_frac, frac)   # expect "must be in range"
    out = date_part.checked_add(time_part)
    if out is None:
        raise ValueError(f"sub({a!r}, {b!r}): (b) the sum, checked_add of the days' part and the times', is beyond "
                         f"TimeDelta's bounds, which no two chrono times reach; the port's answer is ADR 009 row 16's "
                         f"(M1b)")
    return out


# ── the coverage: --sites ──

# Every site of rustsrc's fact chrono_sites() (spec_facts.txt), in its order, read by hand off rust-old/src (the text
# SPEC_SHA256 names): (name, module, line, meaning, model, the code). `model` names the functions of this file that
# cover a `method` site; `sub` stands for `now - then`, chrono's Sub, an operator whose row is DATETIME_OPS' (this
# fact records the num_* call that reads its TimeDelta).
CHRONO_SITES = (
    ("use:DateTime", "active_hours", 8, "import", None, "use chrono::{DateTime, Utc};"),
    ("use:Utc", "active_hours", 8, "import", None, "use chrono::{DateTime, Utc};"),
    ("timestamp", "active_hours", 92, "method", "timestamp",
     "ActiveHoursSchedule::local_hour: now.timestamp()"),
    ("use:DateTime", "aesthetic", 39, "import", None, "use chrono::{DateTime, Utc};"),
    ("use:Utc", "aesthetic", 39, "import", None, "use chrono::{DateTime, Utc};"),
    ("use:DateTime", "belief", 54, "import", None, "use chrono::{DateTime, Utc};"),
    ("use:Utc", "belief", 54, "import", None, "use chrono::{DateTime, Utc};"),
    ("num_milliseconds", "belief", 192, "method", "sub, TimeDelta.num_milliseconds",
     "Belief::age_seconds: (now - self.formed_at).num_milliseconds()"),
    ("num_milliseconds", "belief", 200, "method", "sub, TimeDelta.num_milliseconds",
     "Belief::staleness_seconds: (now - self.last_updated).num_milliseconds()"),
    ("use:DateTime", "circadian", 22, "import", None, "use chrono::{DateTime, Timelike, Utc};"),
    ("use:Timelike", "circadian", 22, "import", None, "use chrono::{DateTime, Timelike, Utc};"),
    ("use:Utc", "circadian", 22, "import", None, "use chrono::{DateTime, Timelike, Utc};"),
    ("hour", "circadian", 138, "method", "hour", "CircadianRhythm::local_hour: now.hour()"),
    ("minute", "circadian", 138, "method", "minute", "CircadianRhythm::local_hour: now.minute()"),
    ("second", "circadian", 138, "method", "second", "CircadianRhythm::local_hour: now.second()"),
    ("use:DateTime", "mood/history", 1, "import", None, "use chrono::{DateTime, Utc};"),
    ("use:Utc", "mood/history", 1, "import", None, "use chrono::{DateTime, Utc};"),
    ("use:DateTime", "mood/types", 1, "import", None, "use chrono::{DateTime, Utc};"),
    ("use:Utc", "mood/types", 1, "import", None, "use chrono::{DateTime, Utc};"),
    ("Utc::now", "mood/types", 289, "clock", None, "EmotionalState::new: last_updated: Utc::now()"),
    ("Utc::now", "mood/types", 301, "clock", None, "EmotionalState::with_baseline: last_updated: Utc::now()"),
    ("num_microseconds", "mood/types", 329, "method", "sub, TimeDelta.num_microseconds",
     "EmotionalState::apply_decay: delta.num_microseconds(), delta = now - self.last_updated (:328)"),
    ("num_milliseconds", "mood/types", 330, "method", "sub, TimeDelta.num_milliseconds",
     "EmotionalState::apply_decay: delta.num_milliseconds(), when num_microseconds is None"),
    ("Utc::now", "mood/types", 354, "clock", None, "EmotionalState::stimulate: self.stimulate_at(…, Utc::now())"),
    ("Utc::now", "mood/types", 415, "clock", None,
     "EmotionalState::apply_trigger: self.apply_trigger_at(…, Utc::now())"),
    ("use:DateTime", "preference", 13, "import", None, "use chrono::{DateTime, Utc};"),
    ("use:Utc", "preference", 13, "import", None, "use chrono::{DateTime, Utc};"),
    ("use:DateTime", "rhythm", 12, "import", None, "use chrono::{DateTime, Datelike, Utc};"),
    ("use:Datelike", "rhythm", 12, "import", None, "use chrono::{DateTime, Datelike, Utc};"),
    ("use:Utc", "rhythm", 12, "import", None, "use chrono::{DateTime, Datelike, Utc};"),
    ("timestamp", "rhythm", 90, "method", "timestamp", "UltradianRhythm::modulate: now.timestamp()"),
    ("ordinal0", "rhythm", 163, "method", "ordinal0", "SeasonalRhythm::modulate: now.ordinal0()"),
    ("num_milliseconds", "rhythm", 232, "method", "sub, TimeDelta.num_milliseconds",
     "BiorhythmSet::modulate: (now - self.epoch).num_milliseconds()"),
)
SITE_MEANINGS = ("import", "clock", "method", "other")

# chrono's operator impls a DATETIME_OPS row may name: {impl: (the operator, its chrono citation, the model function
# of this file that transcribes it)}. Both Subs are `self.signed_duration_since(rhs)` (datetime/mod.rs:553–558).
DATETIME_OP_IMPLS = {
    "Sub<DateTime<Tz>> for DateTime<Tz>": ("-", "datetime/mod.rs:1767–1774", "sub"),
    "Sub<&DateTime<Tz>> for DateTime<Tz>": ("-", "datetime/mod.rs:1776–1783", "sub"),
}
_SUB = "Sub<DateTime<Tz>> for DateTime<Tz>"

# Every row of rustsrc's fact datetime_ops() (spec_facts.txt), in its order, read by hand off rust-old/src (the text
# SPEC_SHA256 names): (op, module, line, the fn, the left operand, the right operand, the chrono impl, model, the
# chrono sites that read the result as ((name, line), …) in the same module, what bhava does with it). All four are
# ADR 014's Subs (Time 4): `now` is the fn's by-value parameter `now: DateTime<Utc>`; the right operand is a
# DATETIME_FIELDS field of the fn's own struct, read through `&self` (`&mut self` for apply_decay) and copied, since
# DateTime<Utc> is Copy (datetime/mod.rs:1465–1469: Utc's Offset is Utc, offset/utc.rs:115, Copy at :43), so the
# operator resolves to the by-value impl; its output is a TimeDelta, which `sub` models. The cells hold no `|`
# (--sites prints them as a Markdown table).
DATETIME_OPS = (
    ("-", "belief", 192, "Belief::age_seconds", "now", "self.formed_at", _SUB, "sub", (("num_milliseconds", 192),),
     "`.num_milliseconds().max(0) as f64 / 1000.0`: the whole milliseconds (toward zero), a negative count (now "
     "before formed_at) clamped to 0, as f64 seconds"),
    ("-", "belief", 200, "Belief::staleness_seconds", "now", "self.last_updated", _SUB, "sub",
     (("num_milliseconds", 200),),
     "`.num_milliseconds().max(0) as f64 / 1000.0`: as age_seconds, from last_updated"),
    ("-", "mood/types", 328, "EmotionalState::apply_decay", "now", "self.last_updated", _SUB, "sub",
     (("num_microseconds", 329), ("num_milliseconds", 330)),
     "`let delta = now - self.last_updated;` then `delta.num_microseconds().map_or_else(…)` (:329–332): the whole "
     "microseconds as f64 / 1_000_000.0, or, when they leave the i64 (None: more than about 292,277 years apart, "
     "which two chrono times reach), the whole milliseconds as f64 / 1_000.0; a non-positive elapsed, or a NaN or "
     "non-positive decay_half_life_secs, returns with nothing changed (:333–336); else factor = 1.0 - "
     "(2.0f64.powf(-elapsed / decay_half_life_secs)) as f32, the mood blended toward the baseline but for the "
     "emotions with an active cause, and last_updated = now (:337–346)"),
    ("-", "rhythm", 232, "BiorhythmSet::modulate", "now", "self.epoch", _SUB, "sub", (("num_milliseconds", 232),),
     "`.num_milliseconds() as f64 / 1000.0`, unclamped (negative before the epoch): each cycle's phase = TAU * "
     "elapsed / period, its contribution phase.sin() as f32 * amplitude (:235–245)"),
)

# rustsrc's fact datetime_fields(): ADR 014's six DateTime<Utc> fields in five serde structs (lines read by hand:
# mood/types.rs:275, mood/history.rs:15, belief.rs:140 and :142, preference.rs:28, rhythm.rs:203). chrono's serde
# writes each through `write` and reads it through `read`.
DATETIME_FIELDS = (
    ("belief", "Belief", "formed_at", "DateTime<Utc>", "", "Debug, Clone, Serialize, Deserialize"),
    ("belief", "Belief", "last_updated", "DateTime<Utc>", "", "Debug, Clone, Serialize, Deserialize"),
    ("mood/history", "MoodSnapshot", "timestamp", "DateTime<Utc>", "", "Debug, Clone, Serialize, Deserialize"),
    ("mood/types", "EmotionalState", "last_updated", "DateTime<Utc>", "", "Debug, Clone, Serialize, Deserialize"),
    ("preference", "PreferenceEntry", "last_exposure", "DateTime<Utc>", "", "Debug, Clone, Serialize, Deserialize"),
    ("rhythm", "BiorhythmSet", "epoch", "DateTime<Utc>", "", "Debug, Clone, Serialize, Deserialize"),
)


def spec_digest(spec):
    """sha256 of a spec's source: its .rs files under src, in path order, each as its path, its byte length and its
    bytes (libm_model.py's spec_digest, the same digest)."""
    spec = pathlib.Path(spec)
    h = hashlib.sha256()
    for path in sorted(spec.rglob("*.rs"), key=lambda p: p.relative_to(spec).as_posix()):
        data = path.read_bytes()
        h.update(path.relative_to(spec).as_posix().encode() + b"\n" + str(len(data)).encode() + b"\n" + data)
    return h.hexdigest()


def _missing_models(model):
    """The parts of a table's `model` ("sub, TimeDelta.num_milliseconds": names in this file, a dotted one an
    attribute of a class) that name no function here."""
    out = []
    for part in model.split(", "):
        head, *attrs = part.split(".")
        obj = globals().get(head)
        for attr in attrs:
            obj = getattr(obj, attr, None)
        if not callable(obj):
            out.append(part)
    return out


def _table_problems(sites=CHRONO_SITES, ops=DATETIME_OPS, fields=DATETIME_FIELDS):
    """What is wrong with CHRONO_SITES, DATETIME_OPS and DATETIME_FIELDS in themselves, a model that names no function
    of this file included (the self-test and --sites hold them; the self-test passes mutated tables)."""
    out = []
    model_names = {"timestamp", "hour", "minute", "second", "ordinal0", "sub, TimeDelta.num_milliseconds",
                   "sub, TimeDelta.num_microseconds"}
    for row in sites:
        name, module, line, meaning, model, code = row
        if meaning not in SITE_MEANINGS:
            out.append(f"{row}: meaning {meaning!r}")
        if (meaning == "method") != (model is not None) or (model is not None and model not in model_names):
            out.append(f"{row}: model {model!r} for a {meaning} site")
        if model is not None and _missing_models(model):
            out.append(f"{row}: model {model!r}: no function {', '.join(_missing_models(model))} in this file")
        if meaning == "import" and not name.startswith("use:"):
            out.append(f"{row}: an import that is not a `use`")
        if meaning == "clock" and name != "Utc::now":
            out.append(f"{row}: a clock read that is not Utc::now")
        if "|" in code:
            out.append(f"{row}: a `|` in a Markdown cell")
    # DATETIME_OPS: chrono's impl and its model, the right operand a DateTime field of the fn's struct, and the reads
    # each a CHRONO_SITES row that `sub` models; every such row is read off exactly one operation.
    site_model = {(name, module, line): model for name, module, line, _, model, _ in sites}
    read_by = {}
    for row in ops:
        op, module, line, fn, lhs, rhs, impl, model, reads, use = row
        want = DATETIME_OP_IMPLS.get(impl)
        if want is None or want[0] != op or want[2] != model:
            out.append(f"DATETIME_OPS {row[:3]}: `{op}` by {impl!r}, model {model!r}: not DATETIME_OP_IMPLS'")
        if _missing_models(model):
            out.append(f"DATETIME_OPS {row[:3]}: model {model!r}: no function {', '.join(_missing_models(model))} in "
                       f"this file")
        m = re.fullmatch(r"self\.(\w+)", rhs)
        if not re.fullmatch(r"[a-z_]\w*", lhs) or m is None or \
                (module, fn.split("::")[0], m.group(1)) not in {r[:3] for r in fields}:
            out.append(f"DATETIME_OPS {row[:3]}: `{lhs} {op} {rhs}` in {fn}: not a parameter and a DATETIME_FIELDS "
                       f"field of the fn's struct")
        if not reads:
            out.append(f"DATETIME_OPS {row[:3]}: nothing reads the result")
        for name, ln in reads:
            read_by.setdefault((name, module, ln), []).append(row[:3])
            if site_model.get((name, module, ln)) != f"{model}, TimeDelta.{name}":
                out.append(f"DATETIME_OPS {row[:3]}: read by {(name, module, ln)}, which is no CHRONO_SITES row "
                           f"modelled by `{model}, TimeDelta.{name}`")
        if any("|" in cell for cell in (fn, lhs, rhs, impl, model, use)):
            out.append(f"DATETIME_OPS {row[:3]}: a `|` in a Markdown cell")
    for key, model in site_model.items():
        if model is not None and model.split(", ")[0] == "sub" and len(read_by.get(key, [])) != 1:
            out.append(f"CHRONO_SITES {key}: reads a `sub` result, so exactly one DATETIME_OPS row names it, not "
                       f"{read_by.get(key, [])}")
    if len(fields) != 6 or len({(m, s) for m, s, *_ in fields}) != 5:
        out.append(f"DATETIME_FIELDS: {len(fields)} fields in {len({(m, s) for m, s, *_ in fields})} structs, not ADR "
                   f"014's six in five")
    for m, s, f, ty, serde, derives in fields:
        if ty != "DateTime<Utc>" or serde != "" or not {"Serialize", "Deserialize"} <= set(derives.split(", ")):
            out.append(f"DATETIME_FIELDS: {m} {s}.{f}: {ty!r}, serde {serde!r}, derives {derives!r}")
    return out


def _import_spec_readers():
    """(rustsrc, spec_facts), imported for --sites. HostFailure, its message one line, when they do not import, for any
    reason: any exception (a SyntaxError while rustsrc.py is being edited, an OSError when mpfr_ref.py finds no MPFR)
    or spec_facts.py ending the process at import (SystemExit, for a BHAVA_SPEC other than unset or `check`)."""
    try:
        import rustsrc
        import spec_facts
    except (Exception, SystemExit) as exc:      # any import failure, as gen_ucd.py's spec_rust_version
        why = " ".join(f"{type(exc).__name__}: {exc}".split())
        raise HostFailure(f"--sites cannot import rustsrc.py ({why}); it loads MPFR through mpfr_ref.py, and "
                          f"spec_facts.py takes BHAVA_SPEC unset or `check`") from None
    return rustsrc, spec_facts


def _counted_mismatches(found, want, what, table):
    """The MISMATCH lines of a fact's (name, module, line) rows against a table's: each row whose count differs, or,
    when none does but the lists differ, one line for the same rows in another order."""
    out = []
    for key in sorted(set(found) | set(want), key=lambda k: (k[1], k[2], k[0])):
        k_found, k_want = found.count(key), want.count(key)
        if k_found != k_want:
            out.append(f"MISMATCH {what} {key}: the fact has {k_found}, {table} {k_want}")
    if found != want and not out:
        out.append(f"MISMATCH {what}s: the same {what.split()[-1]}s in another order")
    return out


def sites(root):
    """`--sites`: rustsrc's recorded facts chrono_sites(), datetime_ops() and datetime_fields() against CHRONO_SITES,
    DATETIME_OPS and DATETIME_FIELDS, every table's model a function of this file (under BHAVA_SPEC=check, the facts
    read afresh from rust-old/src, the record required to agree, and rust-old/src held to SPEC_SHA256). Returns 0 when
    all agree, else 1; Refusal when the facts cannot be read, HostFailure when rustsrc.py does not import."""
    root = pathlib.Path(root)
    rs, spec_facts = _import_spec_readers()
    checking = spec_facts.MODE == "check"
    spec = root / "rust-old" / "src"
    if checking and not spec.is_dir():
        raise Refusal(f"no spec at {spec}: BHAVA_SPEC=check reads 2.1.0's source (rust-old/ goes after 3.0); unset, "
                      f"--sites reads the recorded facts ({spec_facts.REL})")
    try:
        rs.set_root(root)
        found_sites = [tuple(x) for x in rs.chrono_sites()]
        found_ops = [tuple(x) for x in rs.datetime_ops()]
        found_fields = [tuple(x) for x in rs.datetime_fields()]
        relpath = {m: rs.module_relpath(m) for m in {mod for _, mod, _ in found_sites + found_ops}}
    except (ValueError, OSError, KeyError, spec_facts.SpecTextError) as exc:
        raise Refusal(f"--sites cannot read the spec's facts under {root}: {type(exc).__name__}: {exc}") from None
    digest = None
    if checking:
        spec_facts.need_text(spec, "rust-old/src's .rs files (SPEC_SHA256)")
        digest = spec_digest(spec)
    source = (f"read from rust-old/src under {root} (BHAVA_SPEC=check), its record ({spec_facts.REL}) required to agree"
              if checking else f"as rustsrc's facts record them ({spec_facts.REL}; D17)")
    print(f"rfc3339_ref --sites: bhava 2.1.0's library code, every use of chrono's API (chrono_sites), every operation "
          f"on a DateTime (datetime_ops) and every DateTime field (datetime_fields), {source}")
    print()
    print("| Site | Name | Meaning | Model | Code |")
    print("|---|---|---|---|---|")
    for name, module, line, meaning, model, code in CHRONO_SITES:
        where = f"{relpath.get(module, module + '.rs')}:{line}"
        print(f"| {where} | `{name}` | {meaning} | {f'`{model}`' if model else '—'} | `{code}` |")
    print()
    print("| Operation | Fn | Operands | chrono impl | Model | Read by | Use of the result |")
    print("|---|---|---|---|---|---|---|")
    for op, module, line, fn, lhs, rhs, impl, model, reads, use in DATETIME_OPS:
        where = f"{relpath.get(module, module + '.rs')}:{line}"
        cite = DATETIME_OP_IMPLS.get(impl, ("", "not in DATETIME_OP_IMPLS"))[1]
        read_by = ", ".join(f"`{name}` (:{ln})" for name, ln in reads)
        print(f"| {where} `{op}` | `{fn}` | `{lhs} {op} {rhs}` | `impl {impl}` ({cite}) | `{model}` | {read_by} | "
              f"{use} |")
    print()
    print("| Struct | Field | Type | serde | Model |")
    print("|---|---|---|---|---|")
    for m, s, f, ty, serde, derives in DATETIME_FIELDS:
        print(f"| {m}: `{s}` (derives {derives}) | `{f}` | `{ty}` | {serde or 'none'} | `write` / `read` |")
    print()
    differences = 0
    for mismatch in (_counted_mismatches(found_sites, [(n, m, ln) for n, m, ln, *_ in CHRONO_SITES], "chrono site",
                                         "CHRONO_SITES")
                     + _counted_mismatches(found_ops, [(o, m, ln) for o, m, ln, *_ in DATETIME_OPS],
                                           "DateTime operation", "DATETIME_OPS")):
        print(mismatch)
        differences += 1
    if found_fields != list(DATETIME_FIELDS):
        for key in sorted(set(found_fields) | set(DATETIME_FIELDS)):
            if (key in found_fields) != (key in DATETIME_FIELDS):
                print(f"MISMATCH DateTime field {key}: {'in the fact only' if key in found_fields else 'frozen only'}")
                differences += 1
        if found_fields != list(DATETIME_FIELDS) and set(found_fields) == set(DATETIME_FIELDS):
            print("MISMATCH DateTime fields: the same fields in another order")
            differences += 1
    for problem in _table_problems():
        print(f"MISMATCH {problem}")
        differences += 1
    if digest is not None and digest != SPEC_SHA256:
        print(f"MISMATCH the spec's source: sha256 {digest}, SPEC_SHA256 {SPEC_SHA256}. CHRONO_SITES' and "
              f"DATETIME_OPS' meanings were read by hand off SPEC_SHA256's text: read every site and operation again, "
              f"then update the tables and SPEC_SHA256")
        differences += 1
    count = _meaning_counts(meaning for _, _, _, meaning, _, _ in CHRONO_SITES)
    held = ("the spec's source is SPEC_SHA256's text, from which the meanings were read" if checking else
            "the meanings are CHRONO_SITES' and DATETIME_OPS', read by hand off SPEC_SHA256's text (BHAVA_SPEC=check "
            "holds rust-old/src to it while rust-old/ exists)")
    if differences == 0:
        ops = ", ".join(f"`{op}` {k} (`impl {impl}`, modelled by `{model}`)" for (op, impl, model), k in
                        sorted(collections.Counter((r[0], r[6], r[7]) for r in DATETIME_OPS).items()))
        print(f"Imports {count['import']}, clock reads {count['clock']} (Utc::now: the wall clock, ADR 014 Time 5–6, "
              f"not modelled), methods {count['method']}, other {count['other']}; DateTime operations "
              f"{len(DATETIME_OPS)}: {ops}, each read by the methods above; {held}.")
        print()
    state = "as frozen" if differences == 0 else "NOT as frozen"
    print(f"rfc3339_ref --sites: {len(found_sites)} chrono sites ({count['method']} modelled, {count['clock']} clock "
          f"reads), {len(found_ops)} DateTime operations, {len(found_fields)} DateTime fields, {state}; {differences} "
          f"differences")
    return 0 if differences == 0 else 1


def _meaning_counts(items):
    """A dict of counts with every SITE_MEANINGS key present (0 when absent)."""
    out = {k: 0 for k in SITE_MEANINGS}
    for x in items:
        out[x] = out.get(x, 0) + 1
    return out


# ── the cross-check: --xcheck ──

def selah_unescape(payload):
    """A selah format-1 `s:` payload's text: `\\\\`, `\\t`, `\\n`, `\\r`, `\\s` (space), `\\xNN`, every other byte as
    it is (selah/scripts/oracle/src/main.rs:52–70). ValueError for another escape or a byte that should be escaped."""
    out = bytearray()
    raw = payload.encode("utf-8")
    i = 0
    simple = {ord("\\"): b"\\", ord("t"): b"\t", ord("n"): b"\n", ord("r"): b"\r", ord("s"): b" "}
    while i < len(raw):
        c = raw[i]
        if c == 0x5C:
            if i + 1 >= len(raw):
                raise ValueError(f"{payload!r}: a trailing backslash")
            e = raw[i + 1]
            if e in simple:
                out += simple[e]
                i += 2
            elif e == ord("x") and re.fullmatch(rb"[0-9A-F]{2}", raw[i + 2:i + 4]):
                out.append(int(raw[i + 2:i + 4], 16))
                i += 4
            else:
                raise ValueError(f"{payload!r}: escape \\{chr(e)}")
        elif c < 0x21 or c == 0x7F:
            raise ValueError(f"{payload!r}: a raw byte {c:#04x}")
        else:
            out.append(c)
            i += 1
    return out.decode("utf-8")


def _selah_rows(text):
    """[(line, fn, ins, outs)] of selah's rfc3339.tsv text, its header held: `# format 1 · module rfc3339` and `# rows:
    N` equal to the rows."""
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    head = [ln for ln in lines if ln.startswith("#")]
    if not head or head[0] != "# format 1 · module rfc3339":
        raise Refusal(f"selah's {SELAH_GOLDEN}: the header {head[:1]!r} is not format 1's for module rfc3339")
    rows = []
    for n, line in enumerate(lines, 1):
        if line.startswith("#"):
            continue
        parts = line.split("\t")
        if len(parts) != 5:
            raise Refusal(f"selah's {SELAH_GOLDEN}:{n}: {len(parts)} columns")
        fn, cls, ins, outs, _ = parts
        rows.append((n, fn, [] if ins == "-" else ins.split(" "), [] if outs == "-" else outs.split(" ")))
    declared = [ln for ln in head if ln.startswith("# rows: ")]
    if len(declared) != 1 or not re.fullmatch(r"\d+", declared[0][len("# rows: "):], re.A) or \
            int(declared[0][len("# rows: "):]) != len(rows):
        raise Refusal(f"selah's {SELAH_GOLDEN}: {declared} for {len(rows)} rows")
    return rows


def _int_tok(tok):
    if not re.fullmatch(r"i:-?\d+", tok):
        raise ValueError(f"{tok!r}: not an i: token")
    return int(tok[2:])


def _xcheck_row(fn, ins, outs):
    """(kind, agrees, ours) of one selah row; ValueError for a row the cross-check does not model."""
    if fn == "DateTime::to_json":
        if len(ins) != 2 or len(outs) != 1 or not outs[0].startswith("s:"):
            raise ValueError(f"{fn} {ins} → {outs}: not (i:secs, i:nanos) → s:json")
        ours = '"' + write(_int_tok(ins[0]), _int_tok(ins[1])) + '"'
        return "DateTime::to_json", selah_unescape(outs[0][2:]) == ours, ours
    if fn == "DateTime::from_json":
        if len(ins) != 1 or not ins[0].startswith("s:"):
            raise ValueError(f"{fn} {ins}: not one s: document")
        doc = selah_unescape(ins[0][2:])
        if outs and outs[0] == "E:serde":
            if len(outs) != 2 or not outs[1].startswith("s:"):
                raise ValueError(f"{fn} → {outs}: E:serde without its message")
            message = selah_unescape(outs[1][2:])
        elif len(outs) == 2:
            message = None
            want = (_int_tok(outs[0]), _int_tok(outs[1]))
        else:
            raise ValueError(f"{fn} → {outs}: neither (i:secs, i:nanos) nor E:serde")
        if len(doc) >= 2 and doc[0] == '"' and doc[-1] == '"' and '"' not in doc[1:-1] and "\\" not in doc[1:-1]:
            r = read(doc[1:-1])
            if isinstance(r, ParseError):
                agrees = message is not None and re.fullmatch(re.escape(str(r)) + r" at line \d+ column \d+",
                                                              message) is not None
                return "DateTime::from_json, refused (ParseError)", agrees, f"Err({r})"
            return "DateTime::from_json, read", message is None and r == want, f"Ok({r[0]}, {r[1]})"
        try:
            value = json.loads(doc)
        except ValueError:
            raise ValueError(f"{fn} {doc!r}: a document the cross-check does not model") from None
        if isinstance(value, str):
            raise ValueError(f"{fn} {doc!r}: a JSON string with escapes, which the cross-check does not decode")
        agrees = message is not None and re.fullmatch(rf"invalid type: .+, expected {re.escape(EXPECTING)} at line \d+ "
                                                      rf"column \d+", message) is not None
        return "DateTime::from_json, refused (not a string)", agrees, f"Err(invalid type, expected {EXPECTING})"
    raise ValueError(f"{fn}: a function the cross-check does not model")


def _git_env():
    """The environment the cross-check's git runs in: the caller's, less every GIT_* variable (an inherited GIT_DIR
    would point git at another repository), with no system or global configuration."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
    return env


def xcheck(selah, sha256=SELAH_SHA256):
    """`--xcheck`: selah's recorded rows (SELAH_TAG's tests/golden/rfc3339.tsv, read through `git show
    refs/tags/<tag>:<file>`) against the model. Returns 0: a row that differs is counted (the first 10 printed), never
    gated (ADR 008, ADR 014: Rust's recorded output never gates). "unverified", also 0, when selah is not a git
    checkout, lacks the tag or the file, or holds another file than the one checked (`sha256`, SELAH_SHA256: a tag can
    move), so scripts/gates.sh fails it outside --ci; Refusal for rows it cannot model or read."""
    selah = pathlib.Path(selah).resolve()
    if not (selah / ".git").exists():
        print(f"rfc3339_ref --xcheck: unverified (selah not checked out at {selah})")
        return 0
    try:
        got = subprocess.run(["git", "-c", "core.hooksPath=" + os.devnull, "-C", str(selah), "show",
                              f"refs/tags/{SELAH_TAG}:{SELAH_GOLDEN}"], capture_output=True, timeout=60,
                             env=_git_env())
    except (OSError, subprocess.SubprocessError) as exc:
        print(f"rfc3339_ref --xcheck: unverified (git cannot read selah at {selah}: {type(exc).__name__})")
        return 0
    if got.returncode != 0:
        print(f"rfc3339_ref --xcheck: unverified (selah at {selah} has no tag {SELAH_TAG} holding {SELAH_GOLDEN})")
        return 0
    data = got.stdout
    digest = hashlib.sha256(data).hexdigest()
    if digest != sha256:
        print(f"rfc3339_ref --xcheck: unverified (selah's {SELAH_TAG}:{SELAH_GOLDEN} has sha256 {digest}, not the "
              f"recorded {sha256}: the tag moved?)")
        return 0
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise Refusal(f"selah's {SELAH_GOLDEN} is not UTF-8 ({exc})") from None
    rows = _selah_rows(text)
    print(f"rfc3339_ref --xcheck: selah {SELAH_TAG}'s {SELAH_GOLDEN} ({selah}), sha256 {digest}: chrono 0.4.45's "
          f"output from selah's Rust oracle, read as evidence (non-gating; ADR 008, ADR 014)")
    per, shown = {}, 0
    for n, fn, ins, outs in rows:
        try:
            kind, agrees, ours = _xcheck_row(fn, ins, outs)
        except ValueError as exc:
            raise Refusal(f"selah's {SELAH_GOLDEN}:{n}: {exc}") from None
        a, d = per.get(kind, (0, 0))
        per[kind] = (a + agrees, d + (not agrees))
        if not agrees and shown < 10:
            shown += 1
            print(f"DIFFERS  {SELAH_GOLDEN}:{n} {fn} {' '.join(ins)} → selah {' '.join(outs)}, the model {ours}")
    for kind in sorted(per):
        a, d = per[kind]
        print(f"  {kind:<44} {a + d:>5} rows: {a} agree, {d} differ")
    total_a = sum(a for a, _ in per.values())
    total_d = sum(d for _, d in per.values())
    print(f"rfc3339_ref --xcheck: selah's {len(rows)} rows: {total_a} agree, {total_d} differ")
    return 0


# ── the self-test ──

class _Rng:
    """xorshift64* (rasayan's, as gen.py's Rng), seeded: the same draws on every host."""

    def __init__(self, seed):
        self.s = max(seed, 1)

    def next(self):
        x = self.s
        x ^= x >> 12
        x ^= (x << 25) & 0xFFFFFFFFFFFFFFFF
        x ^= x >> 27
        self.s = x
        return (x * 0x2545F4914F6CDD1D) & 0xFFFFFFFFFFFFFFFF

    def int(self, lo, hi):
        return lo + self.next() % (hi - lo + 1)


SEED = 0x62686176 + 3339              # "bhav" + RFC 3339
SAMPLE = 100_000                      # the Python datetime sample (ADR 014 Text 5: RFC 3339 over 10⁵ instants)


def _draw_nanos(rng):
    """Nanoseconds below 10⁹ in four families, each AutoSi branch: 0, whole milliseconds, whole microseconds, any."""
    k = rng.int(0, 3)
    if k == 0:
        return 0
    if k == 1:
        return rng.int(0, 999) * 1_000_000
    if k == 2:
        return rng.int(0, 999_999) * 1000
    return rng.int(0, 999_999_999)


# Item shorthands for chrono's parse.rs tests.
def _L(text):
    return ("Literal", text)


def _S(text):
    return ("Space", text)


def _N(name):
    return ("Numeric", name)


def _F(name):
    return ("Fixed", name)


OK = "ok"                             # chrono's `parses(…)`: any fields, no error
TZ = [_F("TimezoneOffsetZ")]
MINUS = "\u2212"                      # MINUS SIGN
COWBOY = "\U0001F920"
UPSIDE = "\U0001F643"
COMB_A = "\u0363"                     # COMBINING LATIN SMALL LETTER A
UNI_WS = "\u00A0\u1680\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u3000"

# format/parse.rs's tests of the items the reader uses: (line, text, items, expected: OK, {fields} or a kind).
PARSE_VECTORS = [
    (666, "", [], OK), (667, " ", [], TOO_LONG), (668, "a", [], TOO_LONG), (669, "abc", [], TOO_LONG),
    (670, COWBOY, [], TOO_LONG),
    (673, "", [_S("")], OK), (674, " ", [_S(" ")], OK), (675, "  ", [_S("  ")], OK), (676, "   ", [_S("   ")], OK),
    (677, " ", [_S("")], OK), (678, "  ", [_S(" ")], OK), (679, "   ", [_S("  ")], OK), (680, "    ", [_S("  ")], OK),
    (681, "", [_S(" ")], OK), (682, " ", [_S("  ")], OK), (683, "  ", [_S("   ")], OK),
    (684, "  ", [_S("  "), _S("  ")], OK), (685, "   ", [_S("  "), _S("  ")], OK), (686, "  ", [_S(" "), _S(" ")], OK),
    (687, "   ", [_S("  "), _S(" ")], OK), (688, "   ", [_S(" "), _S("  ")], OK),
    (689, "   ", [_S(" "), _S(" "), _S(" ")], OK), (690, "\t", [_S("")], OK), (691, " \n\r  \n", [_S("")], OK),
    (692, "\t", [_S("\t")], OK), (693, "\t", [_S(" ")], OK), (694, " ", [_S("\t")], OK),
    (695, "\t\r", [_S("\t\r")], OK), (696, "\t\r ", [_S("\t\r ")], OK), (697, "\t \r", [_S("\t \r")], OK),
    (698, " \t\r", [_S(" \t\r")], OK), (699, " \n\r  \n", [_S(" \n\r  \n")], OK), (700, " \t\n", [_S(" \t")], OK),
    (701, " \n\t", [_S(" \t\n")], OK), (702, "\u2002", [_S("\u2002")], OK), (704, UNI_WS, [_S(UNI_WS)], OK),
    (711, UNI_WS, [_S(UNI_WS[:7]), _S(UNI_WS[7:])], OK),
    (718, "a", [_S("")], TOO_LONG), (719, "a", [_S(" ")], TOO_LONG), (721, "a", [_S("a")], TOO_LONG),
    (722, "abc", [_S("")], TOO_LONG), (723, "abc", [_S(" ")], TOO_LONG), (724, " abc", [_S("")], TOO_LONG),
    (725, " abc", [_S(" ")], TOO_LONG),
    (730, "", [_L("")], OK), (731, "", [_L("a")], TOO_SHORT), (732, " ", [_L("a")], INVALID),
    (733, "a", [_L("a")], OK), (734, "+", [_L("+")], OK), (735, "-", [_L("-")], OK), (736, MINUS, [_L(MINUS)], OK),
    (737, " ", [_L(" ")], OK), (738, "aa", [_L("a")], TOO_LONG), (739, COWBOY, [_L("a")], INVALID),
    (740, "A", [_L("a")], INVALID), (741, "a", [_L("z")], INVALID), (742, "a", [_L(COWBOY)], TOO_SHORT),
    (743, "a", [_L(COMB_A + "a")], TOO_SHORT), (744, COMB_A + "a", [_L("a")], INVALID),
    (745, COMB_A + "a", [_L(COMB_A + "a")], OK), (746, "a", [_L("ab")], TOO_SHORT), (747, "xy", [_L("xy")], OK),
    (748, "xy", [_L("x"), _L("y")], OK), (749, "1", [_L("1")], OK), (750, "1234", [_L("1234")], OK),
    (751, "+1234", [_L("+1234")], OK), (752, "-1234", [_L("-1234")], OK),
    (753, MINUS + "1234", [_L(MINUS + "1234")], OK), (754, "PST", [_L("PST")], OK), (755, COWBOY, [_L(COWBOY)], OK),
    (756, COWBOY + "a", [_L(COWBOY), _L("a")], OK), (757, COWBOY + "a" + COWBOY, [_L(COWBOY), _L("a" + COWBOY)], OK),
    (758, "a" + COWBOY + "b", [_L("a"), _L(COWBOY), _L("b")], OK), (760, "xy", [_L("xy")], OK),
    (761, "xyz", [_L("xyz")], OK), (763, "xy", [_L("x"), _L("y")], OK), (764, "xyz", [_L("x"), _L("yz")], OK),
    (765, "xyz", [_L("xy"), _L("z")], OK), (766, "xyz", [_L("x"), _L("y"), _L("z")], OK),
    (768, "x y", [_L("x"), _L("y")], INVALID), (769, "xy", [_L("x"), _S(""), _L("y")], OK),
    (770, "x y", [_L("x"), _S(""), _L("y")], OK), (771, "x y", [_L("x"), _S(" "), _L("y")], OK),
    (774, "a\n", [_L("a"), _S("\n")], OK), (775, "\tab\n", [_S("\t"), _L("ab"), _S("\n")], OK),
    (776, "ab\tcd\ne", [_L("ab"), _S("\t"), _L("cd"), _S("\n"), _L("e")], OK),
    (780, "+1ab\tcd\r\n+,.", [_L("+1ab"), _S("\t"), _L("cd"), _S("\r\n"), _L("+,.")], OK),
    (785, "a\tb", [_L("a\tb")], OK), (786, "a\tb", [_L("a"), _S("\t"), _L("b")], OK),
    # the year (Numeric::Year; `nums` and `num0` differ only in their Pad, which parsing ignores)
    (795, "1987", [_N("Year")], {"year": 1987}), (796, "1987 ", [_N("Year")], TOO_LONG),
    (797, "0x12", [_N("Year")], TOO_LONG), (798, "x123", [_N("Year")], INVALID),
    (799, "o123", [_N("Year")], INVALID), (800, "2015", [_N("Year")], {"year": 2015}),
    (801, "0000", [_N("Year")], {"year": 0}), (802, "9999", [_N("Year")], {"year": 9999}),
    (803, " \t987", [_N("Year")], {"year": 987}), (804, " \t987", [_S(" \t"), _N("Year")], {"year": 987}),
    (805, " \t987" + COWBOY, [_S(" \t"), _N("Year"), _L(COWBOY)], {"year": 987}),
    (806, "987" + COWBOY, [_N("Year"), _L(COWBOY)], {"year": 987}), (807, "5", [_N("Year")], {"year": 5}),
    (808, "5\0", [_N("Year")], TOO_LONG), (809, "\x005", [_N("Year")], INVALID), (810, "", [_N("Year")], TOO_SHORT),
    (811, "12345", [_N("Year"), _L("5")], {"year": 1234}), (812, "12345", [_N("Year"), _L("5")], {"year": 1234}),
    (813, "12345", [_N("Year"), _L("5")], {"year": 1234}),
    (814, "12341234", [_N("Year"), _N("Year")], {"year": 1234}),
    (815, "1234 1234", [_N("Year"), _N("Year")], {"year": 1234}),
    (816, "1234 1234", [_N("Year"), _S(" "), _N("Year")], {"year": 1234}),
    (817, "1234 1235", [_N("Year"), _N("Year")], IMPOSSIBLE),
    (818, "1234 1234", [_N("Year"), _L("x"), _N("Year")], INVALID),
    (819, "1234x1234", [_N("Year"), _L("x"), _N("Year")], {"year": 1234}),
    (820, "1234 x 1234", [_N("Year"), _L("x"), _N("Year")], INVALID),
    (821, "1234xx1234", [_N("Year"), _L("x"), _N("Year")], INVALID),
    (822, "1234xx1234", [_N("Year"), _L("xx"), _N("Year")], {"year": 1234}),
    (823, "1234 x 1234", [_N("Year"), _S(" "), _L("x"), _S(" "), _N("Year")], {"year": 1234}),
    (828, "1234 x 1235", [_N("Year"), _S(" "), _L("x"), _S(" "), _L("1235")], {"year": 1234}),
    (835, "-42", [_N("Year")], {"year": -42}), (836, "+42", [_N("Year")], {"year": 42}),
    (837, "-0042", [_N("Year")], {"year": -42}), (838, "+0042", [_N("Year")], {"year": 42}),
    (839, "-42195", [_N("Year")], {"year": -42195}), (840, MINUS + "42195", [_N("Year")], INVALID),
    (841, "+42195", [_N("Year")], {"year": 42195}), (842, "  -42195", [_N("Year")], {"year": -42195}),
    (843, " +42195", [_N("Year")], {"year": 42195}), (844, "  -42195", [_N("Year")], {"year": -42195}),
    (845, "  +42195", [_N("Year")], {"year": 42195}), (846, "-42195 ", [_N("Year")], TOO_LONG),
    (847, "+42195 ", [_N("Year")], TOO_LONG), (848, "  -   42", [_N("Year")], INVALID),
    (849, "  +   42", [_N("Year")], INVALID), (850, "  -42195", [_S("  "), _N("Year")], {"year": -42195}),
    (851, "  " + MINUS + "42195", [_S("  "), _N("Year")], INVALID),
    (852, "  +42195", [_S("  "), _N("Year")], {"year": 42195}), (853, "  -   42", [_S("  "), _N("Year")], INVALID),
    (854, "  +   42", [_S("  "), _N("Year")], INVALID), (855, "-", [_N("Year")], TOO_SHORT),
    (856, "+", [_N("Year")], TOO_SHORT),
    # the fraction (Fixed::Nanosecond)
    (981, "", [_F("Nanosecond")], {}), (982, ".", [_F("Nanosecond")], TOO_SHORT),
    (983, "4", [_F("Nanosecond")], TOO_LONG), (984, "4", [_F("Nanosecond"), _N("Second")], {"second": 4}),
    (985, ".0", [_F("Nanosecond")], {"nanosecond": 0}), (986, ".4", [_F("Nanosecond")], {"nanosecond": 400_000_000}),
    (987, ".42", [_F("Nanosecond")], {"nanosecond": 420_000_000}),
    (988, ".421", [_F("Nanosecond")], {"nanosecond": 421_000_000}),
    (989, ".42195", [_F("Nanosecond")], {"nanosecond": 421_950_000}),
    (990, ".421951", [_F("Nanosecond")], {"nanosecond": 421_951_000}),
    (991, ".4219512", [_F("Nanosecond")], {"nanosecond": 421_951_200}),
    (992, ".42195123", [_F("Nanosecond")], {"nanosecond": 421_951_230}),
    (993, ".421950803", [_F("Nanosecond")], {"nanosecond": 421_950_803}),
    (994, ".4219508035", [_F("Nanosecond")], {"nanosecond": 421_950_803}),
    (995, ".42195080354", [_F("Nanosecond")], {"nanosecond": 421_950_803}),
    (996, ".421950803547", [_F("Nanosecond")], {"nanosecond": 421_950_803}),
    (997, ".000000003", [_F("Nanosecond")], {"nanosecond": 3}),
    (998, ".0000000031", [_F("Nanosecond")], {"nanosecond": 3}),
    (999, ".0000000035", [_F("Nanosecond")], {"nanosecond": 3}),
    (1000, ".000000003547", [_F("Nanosecond")], {"nanosecond": 3}),
    (1001, ".0000000009", [_F("Nanosecond")], {"nanosecond": 0}),
    (1002, ".000000000547", [_F("Nanosecond")], {"nanosecond": 0}),
    (1003, ".0000000009999999999999999999999999", [_F("Nanosecond")], {"nanosecond": 0}),
    (1004, ".4" + COWBOY, [_F("Nanosecond"), _L(COWBOY)], {"nanosecond": 400_000_000}),
    (1005, ".4x", [_F("Nanosecond")], TOO_LONG), (1006, ".  4", [_F("Nanosecond")], INVALID),
    (1007, "  .4", [_F("Nanosecond")], TOO_LONG),
    # the offset (Fixed::TimezoneOffsetZ: scan::timezone_offset(s.trim_start(), colon_or_space, true, false, true),
    # the reader's own call)
    (1307, "1", TZ, INVALID), (1308, "12", TZ, INVALID), (1309, "123", TZ, INVALID), (1310, "1234", TZ, INVALID),
    (1311, "12345", TZ, INVALID), (1312, "123456", TZ, INVALID), (1313, "1234567", TZ, INVALID),
    (1314, "12345678", TZ, INVALID), (1315, "+1", TZ, TOO_SHORT), (1316, "+12", TZ, TOO_SHORT),
    (1317, "+123", TZ, TOO_SHORT), (1318, "+1234", TZ, {"offset": 45_240}), (1319, "-1234", TZ, {"offset": -45_240}),
    (1320, MINUS + "1234", TZ, {"offset": -45_240}), (1321, "+12345", TZ, TOO_LONG), (1322, "+123456", TZ, TOO_LONG),
    (1323, "+1234567", TZ, TOO_LONG), (1324, "+12345678", TZ, TOO_LONG), (1325, "1:", TZ, INVALID),
    (1326, "12:", TZ, INVALID), (1327, "12:3", TZ, INVALID), (1328, "12:34", TZ, INVALID),
    (1329, "12:34:", TZ, INVALID), (1330, "12:34:5", TZ, INVALID), (1331, "12:34:56", TZ, INVALID),
    (1332, "+1:", TZ, INVALID), (1333, "+12:", TZ, TOO_SHORT), (1334, "+12:3", TZ, TOO_SHORT),
    (1335, "+12:34", TZ, {"offset": 45_240}), (1336, "-12:34", TZ, {"offset": -45_240}),
    (1337, MINUS + "12:34", TZ, {"offset": -45_240}), (1338, "+12:34:", TZ, TOO_LONG),
    (1339, "+12:34:5", TZ, TOO_LONG), (1340, "+12:34:56", TZ, TOO_LONG), (1341, "+12:34:56:", TZ, TOO_LONG),
    (1342, "+12:34:56:7", TZ, TOO_LONG), (1343, "+12:34:56:78", TZ, TOO_LONG),
    (1344, "+12::34", TZ, {"offset": 45_240}), (1345, "+12:3456", TZ, TOO_LONG), (1346, "+1234:56", TZ, TOO_LONG),
    (1347, "+12 34", TZ, {"offset": 45_240}), (1348, "+12  34", TZ, {"offset": 45_240}),
    (1349, "+12: 34", TZ, {"offset": 45_240}), (1350, "+12 :34", TZ, {"offset": 45_240}),
    (1351, "+12 : 34", TZ, {"offset": 45_240}), (1352, "+12  : 34", TZ, {"offset": 45_240}),
    (1353, "+12 :  34", TZ, {"offset": 45_240}), (1354, "+12  :  34", TZ, {"offset": 45_240}),
    (1355, "12:34 ", TZ, INVALID), (1356, " 12:34", TZ, INVALID), (1357, "+12:34 ", TZ, TOO_LONG),
    (1358, "+12 34 ", TZ, TOO_LONG), (1359, " +12:34", TZ, {"offset": 45_240}),
    (1360, "+12345", TZ + [_N("Day")], {"offset": 45_240, "day": 5}),
    (1365, "+12:345", TZ + [_N("Day")], {"offset": 45_240, "day": 5}),
    (1370, "+12:34:", TZ + [_L(":")], {"offset": 45_240}), (1371, "Z12:34", TZ, TOO_LONG),
    (1372, "X12:34", TZ, INVALID), (1373, "Z", TZ, {"offset": 0}), (1374, "z", TZ, {"offset": 0}),
    (1375, " Z", TZ, {"offset": 0}), (1376, " z", TZ, {"offset": 0}), (1377, COMB_A + "Z", TZ, INVALID),
    (1378, "Z ", TZ, TOO_LONG), (1379, "A", TZ, INVALID), (1380, "PST", TZ, INVALID), (1381, "#Z", TZ, INVALID),
    (1382, ":Z", TZ, INVALID), (1383, ":z", TZ, INVALID), (1384, "+Z", TZ, TOO_SHORT), (1385, "-Z", TZ, TOO_SHORT),
    (1386, "+A", TZ, TOO_SHORT), (1387, "+" + UPSIDE, TZ, INVALID), (1388, "+Z:", TZ, INVALID),
    (1389, " :Z", TZ, INVALID), (1390, " +Z", TZ, TOO_SHORT), (1391, " -Z", TZ, TOO_SHORT),
    (1392, "+:Z", TZ, INVALID), (1393, "Y", TZ, INVALID),
    (1394, "Zulu", TZ + [_L("ulu")], {"offset": 0}), (1395, "zulu", TZ + [_L("ulu")], {"offset": 0}),
    (1396, "+1234ulu", TZ + [_L("ulu")], {"offset": 45_240}), (1397, "+12:34ulu", TZ + [_L("ulu")], {"offset": 45_240}),
]

# format/parsed.rs's tests of the setters (test_parsed_set_range, :1275–1373; test_parsed_set_fields, :1204–1272):
# (line, [(setter, value), …] on one Parsed, the last call's expected result: None for Ok, else its kind).
SETTER_VECTORS = [
    (1276, [("set_year", I32_MIN - 1)], OUT_OF_RANGE), (1277, [("set_year", I32_MIN)], None),
    (1278, [("set_year", I32_MAX)], None), (1279, [("set_year", I32_MAX + 1)], OUT_OF_RANGE),
    (1311, [("set_month", 0)], OUT_OF_RANGE), (1312, [("set_month", 1)], None), (1313, [("set_month", 12)], None),
    (1314, [("set_month", 13)], OUT_OF_RANGE),
    (1336, [("set_day", 0)], OUT_OF_RANGE), (1337, [("set_day", 1)], None), (1338, [("set_day", 31)], None),
    (1339, [("set_day", 32)], OUT_OF_RANGE),
    (1346, [("set_hour", -1)], OUT_OF_RANGE), (1347, [("set_hour", 0)], None), (1348, [("set_hour", 23)], None),
    (1349, [("set_hour", 24)], OUT_OF_RANGE),
    (1351, [("set_minute", -1)], OUT_OF_RANGE), (1352, [("set_minute", 0)], None), (1353, [("set_minute", 59)], None),
    (1354, [("set_minute", 60)], OUT_OF_RANGE),
    (1356, [("set_second", -1)], OUT_OF_RANGE), (1357, [("set_second", 0)], None), (1358, [("set_second", 60)], None),
    (1359, [("set_second", 61)], OUT_OF_RANGE),
    (1361, [("set_nanosecond", -1)], OUT_OF_RANGE), (1362, [("set_nanosecond", 0)], None),
    (1363, [("set_nanosecond", 999_999_999)], None), (1364, [("set_nanosecond", 1_000_000_000)], OUT_OF_RANGE),
    (1369, [("set_offset", I32_MIN - 1)], OUT_OF_RANGE), (1370, [("set_offset", I32_MIN)], None),
    (1371, [("set_offset", I32_MAX)], None), (1372, [("set_offset", I32_MAX + 1)], OUT_OF_RANGE),
    (1207, [("set_year", 1987)], None), (1208, [("set_year", 1987), ("set_year", 1986)], IMPOSSIBLE),
    (1209, [("set_year", 1987), ("set_year", 1988)], IMPOSSIBLE),
    (1210, [("set_year", 1987), ("set_year", 1987)], None),
    (1219, [("set_year", 0)], None), (1226, [("set_year", -1)], None),
    (1227, [("set_year", -1), ("set_year", -2)], IMPOSSIBLE), (1228, [("set_year", -1), ("set_year", 0)], IMPOSSIBLE),
    (1237, [("set_month", 7)], None), (1238, [("set_month", 7), ("set_month", 1)], IMPOSSIBLE),
    (1239, [("set_month", 7), ("set_month", 6)], IMPOSSIBLE), (1240, [("set_month", 7), ("set_month", 8)], IMPOSSIBLE),
    (1241, [("set_month", 7), ("set_month", 12)], IMPOSSIBLE), (1244, [("set_month", 8)], None),
    (1245, [("set_month", 8), ("set_month", 0x1_0000_0008)], OUT_OF_RANGE),
    (1249, [("set_hour", 12)], None), (1250, [("set_hour", 12), ("set_hour", 11)], IMPOSSIBLE),
    (1251, [("set_hour", 12), ("set_hour", 13)], IMPOSSIBLE), (1252, [("set_hour", 12), ("set_hour", 12)], None),
]

# format/parsed.rs's test_parsed_to_naive_time (:1574–1626), test_parsed_to_naive_datetime_with_offset (:1645–1655)
# and test_parsed_to_datetime (:1802): (line, builder, fields, expected: a kind, or the (day, second of day, nanos) /
# (second of day, nanos) result).
BUILD_VECTORS = [
    (1585, "to_naive_time", {}, NOT_ENOUGH), (1586, "to_naive_time", {"hour_div_12": 0}, NOT_ENOUGH),
    (1587, "to_naive_time", {"hour_div_12": 0, "hour_mod_12": 1}, NOT_ENOUGH),
    (1588, "to_naive_time", {"hour_div_12": 0, "hour_mod_12": 1, "minute": 23}, (1 * 3600 + 23 * 60, 0)),
    (1589, "to_naive_time", {"hour_div_12": 0, "hour_mod_12": 1, "minute": 23, "second": 45},
     (1 * 3600 + 23 * 60 + 45, 0)),
    (1590, "to_naive_time", {"hour_div_12": 0, "hour_mod_12": 1, "minute": 23, "second": 45,
                             "nanosecond": 678_901_234}, (1 * 3600 + 23 * 60 + 45, 678_901_234)),
    (1595, "to_naive_time", {"hour_div_12": 1, "hour_mod_12": 11, "minute": 45, "second": 6},
     (23 * 3600 + 45 * 60 + 6, 0)),
    (1596, "to_naive_time", {"hour_mod_12": 1, "minute": 23}, NOT_ENOUGH),
    (1597, "to_naive_time", {"hour_div_12": 0, "hour_mod_12": 1, "minute": 23, "nanosecond": 456_789_012},
     NOT_ENOUGH),
    (1603, "to_naive_time", {"hour_div_12": 2, "hour_mod_12": 0, "minute": 0}, OUT_OF_RANGE),
    (1604, "to_naive_time", {"hour_div_12": 1, "hour_mod_12": 12, "minute": 0}, OUT_OF_RANGE),
    (1605, "to_naive_time", {"hour_div_12": 0, "hour_mod_12": 1, "minute": 60}, OUT_OF_RANGE),
    (1606, "to_naive_time", {"hour_div_12": 0, "hour_mod_12": 1, "minute": 23, "second": 61}, OUT_OF_RANGE),
    (1610, "to_naive_time", {"hour_div_12": 0, "hour_mod_12": 1, "minute": 23, "second": 34,
                             "nanosecond": 1_000_000_000}, OUT_OF_RANGE),
    (1617, "to_naive_time", {"hour_div_12": 0, "hour_mod_12": 1, "minute": 23, "second": 60},
     (1 * 3600 + 23 * 60 + 59, 1_000_000_000)),
    (1621, "to_naive_time", {"hour_div_12": 0, "hour_mod_12": 1, "minute": 23, "second": 60,
                             "nanosecond": 999_999_999}, (1 * 3600 + 23 * 60 + 59, 1_999_999_999)),
    (1645, "to_naive_datetime_with_offset", {}, NOT_ENOUGH),
    (1646, "to_naive_datetime_with_offset", {"year": 2015, "month": 1, "day": 30, "hour_div_12": 1, "hour_mod_12": 2,
                                             "minute": 38}, ("ymd", 2015, 1, 30, 14 * 3600 + 38 * 60, 0)),
    (1651, "to_naive_datetime_with_offset", {"year": 1997, "month": 1, "day": 30, "hour_div_12": 1, "hour_mod_12": 2,
                                             "minute": 38, "second": 5},
     ("ymd", 1997, 1, 30, 14 * 3600 + 38 * 60 + 5, 0)),
    (1802, "to_datetime", {"offset": 0}, NOT_ENOUGH),
]

# FromStr / Deserialize of DateTime<FixedOffset> and DateTime<Utc>: (file:line, text, expected). The expected value
# is chrono's: `utc(…)` builds the instant the test names (offset 0 for Utc), with the offset for a FixedOffset row;
# ERR is chrono's `.is_err()` (any kind), OK its `.is_ok()` / `.unwrap()` (any value).
ERR = "err"
STRFTIME_LEAP = (utc(2001, 7, 8, 0, 34, 59, 1_026_490_708, 34200), 34200)   # format/strftime.rs:908–916's dt
READ_VECTORS = [
    ("datetime/tests.rs:905", "2015-02-18T23:16:9.15Z", (utc(2015, 2, 18, 23, 16, 9, 150_000_000), 0)),
    ("datetime/tests.rs:917", "2015-02-18T23:16:9.15Z", utc(2015, 2, 18, 23, 16, 9, 150_000_000)),
    ("datetime/tests.rs:928", "2015-02-18T23:16:9.15 UTC", utc(2015, 2, 18, 23, 16, 9, 150_000_000)),
    ("datetime/tests.rs:939", "2015-02-18T23:16:9.15UTC", utc(2015, 2, 18, 23, 16, 9, 150_000_000)),
    ("datetime/tests.rs:950", "2015-02-18T23:16:9.15Utc", utc(2015, 2, 18, 23, 16, 9, 150_000_000)),
    ("datetime/tests.rs:962", "2015-2-18T23:16:9.15Z", (utc(2015, 2, 18, 23, 16, 9, 150_000_000), 0)),
    ("datetime/tests.rs:974", "2015-2-18T13:16:9.15-10:00",
     (utc(2015, 2, 18, 13, 16, 9, 150_000_000, -36000), -36000)),
    ("datetime/tests.rs:985", "2015-2-18T23:16:9.15", ERR),
    ("datetime/tests.rs:988", "2015-2-18T23:16:9.15Z", utc(2015, 2, 18, 23, 16, 9, 150_000_000)),
    ("datetime/tests.rs:999", "2015-2-18T13:16:9.15-10:00", utc(2015, 2, 18, 23, 16, 9, 150_000_000)),
    ("datetime/tests.rs:1009", "2015-2-18T23:16:9.15", ERR),
    ("datetime/tests.rs:1010", "2015-02-18T23:16:9.15\u00f8\u00f8\u00f8", ERR),
    ("datetime/tests.rs:298", "2262-04-11T23:47:16.854775804UTC", OK),
    ("datetime/tests.rs:306", "1677-09-21T00:12:44.000000000UTC", OK),
    ("datetime/serde.rs:1245", "2014-07-24T12:34:06Z", utc(2014, 7, 24, 12, 34, 6)),
    ("datetime/serde.rs:1247", "2014-07-24T13:57:06+01:23", utc(2014, 7, 24, 12, 34, 6)),
    ("datetime/serde.rs:1251", "2014-07-24T12:34:06Z", (utc(2014, 7, 24, 12, 34, 6), 0)),
    ("datetime/serde.rs:1259", "2014-07-24T13:57:06+01:23", (utc(2014, 7, 24, 12, 34, 6), 4980)),
    ("datetime/serde.rs:1283", "2014-07-32T12:34:06Z", ERR),
    ("datetime/serde.rs:1285", "2014-07-32T12:34:06Z", ERR),
    ("format/strftime.rs:987", "2001-07-07T15:04:60.026490708Z", STRFTIME_LEAP[0]),
    ("format/strftime.rs:991", "2001-07-07T15:04:60.026490708UTC", STRFTIME_LEAP[0]),
    ("format/strftime.rs:995", "2001-07-07t15:04:60.026490708utc", STRFTIME_LEAP[0]),
    ("chrono-0.4.45/tests/wasm.rs:79", "2020-12-01T03:01:55.974Z", utc(2020, 12, 1, 3, 1, 55, 974_000_000)),
    ("lib.rs:340", "2014-11-28T12:00:09Z", utc(2014, 11, 28, 12, 0, 9)),
    ("lib.rs:341", "2014-11-28T21:00:09+09:00", utc(2014, 11, 28, 12, 0, 9)),
    ("lib.rs:342", "2014-11-28T21:00:09+09:00", (utc(2014, 11, 28, 12, 0, 9), 32400)),
    ("datetime/mod.rs:1883", "2012-12-12T12:12:12Z", utc(2012, 12, 12, 12, 12, 12)),
    ("datetime/mod.rs:1884", "2012-12-12 12:12:12Z", utc(2012, 12, 12, 12, 12, 12)),
    ("datetime/mod.rs:1885", "2012-12-12 12:12:12+0000", utc(2012, 12, 12, 12, 12, 12)),
    ("datetime/mod.rs:1886", "2012-12-12 12:12:12+00:00", utc(2012, 12, 12, 12, 12, 12)),
    ("format/parse.rs:580", "2012-12-12T12:12:12Z", (utc(2012, 12, 12, 12, 12, 12), 0)),
    ("format/parse.rs:581", "2012-12-12 12:12:12Z", (utc(2012, 12, 12, 12, 12, 12), 0)),
    ("format/parse.rs:582", "2012-  12-12T12:  12:12Z", (utc(2012, 12, 12, 12, 12, 12), 0)),
]
# datetime/tests.rs:1016–1097, test_parse_datetime_utc: each valid text parses, and so does its Debug text, to the same
# time (Debug of DateTime<Utc> is the serde writer's text); each invalid text is an error.
UTC_VALID = [
    (1019, "2001-02-03T04:05:06Z"), (1020, "2001-02-03T04:05:06+0000"), (1021, "2001-02-03T04:05:06-00:00"),
    (1022, "2001-02-03T04:05:06-01:00"), (1023, "2012-12-12 12:12:12Z"), (1024, "2012-12-12t12:12:12Z"),
    (1025, "2012-12-12T12:12:12Z"), (1026, "2012 -12-12T12:12:12Z"), (1027, "2012  -12-12T12:12:12Z"),
    (1028, "2012- 12-12T12:12:12Z"), (1029, "2012-  12-12T12:12:12Z"), (1030, "2012-12-12T 12:12:12Z"),
    (1031, "2012-12-12T12 :12:12Z"), (1032, "2012-12-12T12  :12:12Z"), (1033, "2012-12-12T12: 12:12Z"),
    (1034, "2012-12-12T12:  12:12Z"), (1035, "2012-12-12T12 : 12:12Z"), (1036, "2012-12-12T12:12:12Z "),
    (1037, " 2012-12-12T12:12:12Z"), (1038, "2015-02-18T23:16:09.153Z"), (1039, "2015-2-18T23:16:09.153Z"),
    (1040, "+2015-2-18T23:16:09.153Z"), (1041, "-77-02-18T23:16:09Z"), (1042, "+82701-05-6T15:9:60.898989898989Z"),
]
UTC_INVALID = [
    (1067, ""), (1068, "Z"), (1069, "15Z"), (1070, "15:8:9Z"), (1071, "15-8-9Z"),
    (1072, "Fri, 09 Aug 2013 23:54:35 GMT"), (1073, "Sat Jun 30 23:59:60 2012"), (1074, "1441497364.649"),
    (1075, "+1441497364.649"), (1076, "+1441497364"), (1077, "+1441497364Z"), (1078, "2014/02/03 04:05:06Z"),
    (1079, "2001-02-03T04:05:0600:00"), (1080, "2015-15-15T15:15:15Z"), (1081, "2012-12-12T12:12:12x"),
    (1082, "2012-123-12T12:12:12Z"), (1083, "2012-12-77T12:12:12Z"), (1084, "2012-12-12T26:12:12Z"),
    (1085, "2012-12-12T12:61:12Z"), (1086, "2012-12-12T12:12:62Z"), (1087, "2012-12-12 T12:12:12Z"),
    (1088, "2012-12-12T12:12:12ZZ"), (1089, "+802701-12-12T12:12:12Z"), (1090, "+ 2012-12-12T12:12:12Z"),
    (1091, "  +82701  -  05  -  6  T  15  :  9  : 60.898989898989   Z"),
]

# The writer: (file:line, instant, offset, secform, use_z, text). Serialize is (0, "AutoSi", True); `to_rfc3339()`
# is (its offset, "AutoSi", False); Debug of DateTime<Utc> writes the serde text; `%+` formats with write_rfc3339(…,
# AutoSi, false) (format/formatting.rs:326–332).
_PST = utc(2018, 1, 11, 10, 5, 13, 84_660_000, 28800)       # datetime/tests.rs:866–874's dt
WRITE_VECTORS = [
    ("datetime/serde.rs:1211", utc(2014, 7, 24, 12, 34, 6), 0, "AutoSi", True, "2014-07-24T12:34:06Z"),
    ("datetime/serde.rs:1215", utc(2014, 7, 24, 12, 34, 6, 0, 3660), 3660, "AutoSi", True,
     "2014-07-24T12:34:06+01:01"),
    ("datetime/serde.rs:1225", utc(2014, 7, 24, 12, 34, 6, 0, 3650), 3650, "AutoSi", True,
     "2014-07-24T12:34:06+01:01"),
    ("datetime/tests.rs:785", utc(2015, 2, 18, 23, 16, 9), 0, "AutoSi", False, "2015-02-18T23:16:09+00:00"),
    ("datetime/tests.rs:790", utc(2015, 2, 18, 23, 16, 9, 150_000_000, 18000), 18000, "AutoSi", False,
     "2015-02-18T23:16:09.150+05:00"),
    ("datetime/tests.rs:801", utc(2015, 2, 18, 23, 16, 9), 0, "AutoSi", False, "2015-02-18T23:16:09+00:00"),
    ("datetime/tests.rs:803", utc(2015, 2, 18, 23, 16, 9, 150_000_000, 18000), 18000, "AutoSi", False,
     "2015-02-18T23:16:09.150+05:00"),
    ("datetime/tests.rs:807", utc(2015, 2, 18, 23, 59, 59, 1_234_567_000, 18000), 18000, "AutoSi", False,
     "2015-02-18T23:59:60.234567+05:00"),
    ("datetime/tests.rs:828", utc(2015, 2, 18, 23, 59, 59, 1_234_567_000, 18000), 18000, "AutoSi", False,
     "2015-02-18T23:59:60.234567+05:00"),
    ("datetime/tests.rs:847", utc(2015, 2, 18, 23, 16, 9), 0, "AutoSi", False, "2015-02-18T23:16:09+00:00"),
    ("datetime/tests.rs:876", _PST, 28800, "Secs", False, "2018-01-11T10:05:13+08:00"),
    ("datetime/tests.rs:877", _PST, 28800, "Secs", True, "2018-01-11T10:05:13+08:00"),
    ("datetime/tests.rs:878", _PST, 28800, "Millis", False, "2018-01-11T10:05:13.084+08:00"),
    ("datetime/tests.rs:879", _PST, 28800, "Micros", False, "2018-01-11T10:05:13.084660+08:00"),
    ("datetime/tests.rs:880", _PST, 28800, "Nanos", False, "2018-01-11T10:05:13.084660000+08:00"),
    ("datetime/tests.rs:881", _PST, 28800, "AutoSi", False, "2018-01-11T10:05:13.084660+08:00"),
    ("datetime/tests.rs:884", _PST, 0, "Secs", False, "2018-01-11T02:05:13+00:00"),
    ("datetime/tests.rs:885", _PST, 0, "Secs", True, "2018-01-11T02:05:13Z"),
    ("datetime/tests.rs:886", _PST, 0, "Millis", False, "2018-01-11T02:05:13.084+00:00"),
    ("datetime/tests.rs:887", _PST, 0, "Millis", True, "2018-01-11T02:05:13.084Z"),
    ("datetime/tests.rs:888", _PST, 0, "Micros", True, "2018-01-11T02:05:13.084660Z"),
    ("datetime/tests.rs:889", _PST, 0, "Nanos", True, "2018-01-11T02:05:13.084660000Z"),
    ("datetime/tests.rs:890", _PST, 0, "AutoSi", True, "2018-01-11T02:05:13.084660Z"),
    ("datetime/mod.rs:660", utc(2018, 1, 26, 18, 30, 9, 453_829_000), 0, "Millis", False,
     "2018-01-26T18:30:09.453+00:00"),
    ("datetime/mod.rs:661", utc(2018, 1, 26, 18, 30, 9, 453_829_000), 0, "Millis", True, "2018-01-26T18:30:09.453Z"),
    ("datetime/mod.rs:662", utc(2018, 1, 26, 18, 30, 9, 453_829_000), 0, "Secs", True, "2018-01-26T18:30:09Z"),
    ("datetime/mod.rs:673", utc(2018, 1, 26, 10, 30, 9, 453_829_000, 28800), 28800, "Secs", True,
     "2018-01-26T10:30:09+08:00"),
    ("datetime/tests.rs:555", utc(2014, 5, 6, 7, 8, 9), 0, "AutoSi", True, "2014-05-06T07:08:09Z"),
    ("datetime/tests.rs:569", utc(2014, 5, 6, 0, 0, 0), 0, "AutoSi", True, "2014-05-06T00:00:00Z"),
    ("datetime/tests.rs:581", utc(2014, 5, 6, 23, 59, 59), 0, "AutoSi", True, "2014-05-06T23:59:59Z"),
    ("format/strftime.rs:979", STRFTIME_LEAP[0], 34200, "AutoSi", False, "2001-07-08T00:34:60.026490708+09:30"),
    ("format/strftime.rs:982", STRFTIME_LEAP[0], 0, "AutoSi", False, "2001-07-07T15:04:60.026490708+00:00"),
    ("format/strftime.rs:999", utc(2001, 7, 8, 0, 34, 59, 1_026_490_000, 34200), 34200, "AutoSi", False,
     "2001-07-08T00:34:60.026490+09:30"),
    # test_min_max_getters (datetime/tests.rs:1573–1630): NaiveDateTime::MIN at -02:00 and ::MAX (NaiveTime::MAX is
    # 23:59:59.999999999) at +02:00, whose local dates are BEFORE_MIN and AFTER_MAX; Debug (:1581, :1606) and
    # `to_rfc3339` (:1585, :1610) write the same text
    ("datetime/tests.rs:1581", (MIN_SECS, 0), -7200, "AutoSi", False, "-262144-12-31T22:00:00-02:00"),
    ("datetime/tests.rs:1585", (MIN_SECS, 0), -7200, "AutoSi", False, "-262144-12-31T22:00:00-02:00"),
    ("datetime/tests.rs:1606", (MAX_SECS, 999_999_999), 7200, "AutoSi", False,
     "+262143-01-01T01:59:59.999999999+02:00"),
    ("datetime/tests.rs:1610", (MAX_SECS, 999_999_999), 7200, "AutoSi", False,
     "+262143-01-01T01:59:59.999999999+02:00"),
]
# NaiveDateTime's serde text (its Debug) is `write`'s without the `Z`, and NaiveDate's Debug is the text before the `T`
# (the module docstring's writer): (file:line, instant, "datetime" or "date", text).
LOCAL_WRITE_VECTORS = [
    ("naive/datetime/serde.rs:1164", utc(0, 1, 1, 0, 0, 59, 1_000_000_000), "datetime", "0000-01-01T00:00:60"),
    ("naive/datetime/serde.rs:1174", utc(-1, 12, 31, 23, 59, 59, 7), "datetime", "-0001-12-31T23:59:59.000000007"),
    ("naive/datetime/serde.rs:1178", (MIN_SECS, 0), "datetime", "-262143-01-01T00:00:00"),
    ("naive/datetime/serde.rs:1185", (MAX_SECS, 1_999_999_999), "datetime", "+262142-12-31T23:59:60.999999999"),
    ("naive/date/mod.rs:2291", utc(2015, 9, 5), "date", "2015-09-05"),
    ("naive/date/mod.rs:2292", utc(0, 1, 1), "date", "0000-01-01"),
    ("naive/date/mod.rs:2293", utc(9999, 12, 31), "date", "9999-12-31"),
    ("naive/date/mod.rs:2300", utc(-1, 1, 1), "date", "-0001-01-01"),
    ("naive/date/mod.rs:2301", utc(10000, 12, 31), "date", "+10000-12-31"),
]


def _vectors_sub():
    """chrono's signed_duration_since vectors: (file:line, a, b, TimeDelta). NaiveTime's are on one day (2014-01-01:
    any day gives the same time part and a zero date part); `hmsm(h, m, s, ms)` is `from_hms_milli_opt`."""
    def hmsm(h, m, s, ms):
        return utc(2014, 1, 1, h, m, s, ms * 1_000_000)

    ms = TimeDelta.try_milliseconds
    sec = TimeDelta.try_seconds
    leap = utc(2015, 6, 30, 23, 59, 59, 1_500_000_000)
    out = [
        ("naive/time/tests.rs:179", hmsm(3, 5, 7, 900), hmsm(3, 5, 7, 900), TimeDelta(0, 0)),
        ("naive/time/tests.rs:180", hmsm(3, 5, 7, 900), hmsm(3, 5, 7, 600), ms(300)),
        ("naive/time/tests.rs:181", hmsm(3, 5, 7, 200), hmsm(2, 4, 6, 200), sec(3600 + 60 + 1)),
        ("naive/time/tests.rs:182", hmsm(3, 5, 7, 200), hmsm(2, 4, 6, 300), sec(3600 + 60) + ms(900)),
        ("naive/time/tests.rs:190", hmsm(3, 6, 0, 200), hmsm(3, 5, 59, 1_800), ms(400)),
        ("naive/time/mod.rs:691", hmsm(3, 5, 7, 900), hmsm(3, 5, 7, 900), TimeDelta(0, 0)),
        ("naive/time/mod.rs:692", hmsm(3, 5, 7, 900), hmsm(3, 5, 7, 875), ms(25)),
        ("naive/time/mod.rs:696", hmsm(3, 5, 7, 900), hmsm(3, 5, 6, 925), ms(975)),
        ("naive/time/mod.rs:700", hmsm(3, 5, 7, 900), hmsm(3, 5, 0, 900), sec(7)),
        ("naive/time/mod.rs:704", hmsm(3, 5, 7, 900), hmsm(3, 0, 7, 900), sec(5 * 60)),
        ("naive/time/mod.rs:708", hmsm(3, 5, 7, 900), hmsm(0, 5, 7, 900), sec(3 * 3600)),
        ("naive/time/mod.rs:712", hmsm(3, 5, 7, 900), hmsm(4, 5, 7, 900), sec(-3600)),
        ("naive/time/mod.rs:716", hmsm(3, 5, 7, 900), hmsm(2, 4, 6, 800), sec(3600 + 60 + 1) + ms(100)),
        ("naive/time/mod.rs:729", hmsm(3, 0, 59, 1_000), hmsm(3, 0, 59, 0), sec(1)),
        ("naive/time/mod.rs:731", hmsm(3, 0, 59, 1_500), hmsm(3, 0, 59, 0), ms(1500)),
        ("naive/time/mod.rs:733", hmsm(3, 0, 59, 1_000), hmsm(3, 0, 0, 0), sec(60)),
        ("naive/time/mod.rs:735", hmsm(3, 0, 0, 0), hmsm(2, 59, 59, 1_000), sec(1)),
        ("naive/time/mod.rs:737", hmsm(3, 0, 59, 1_000), hmsm(2, 59, 59, 1_000), sec(61)),
        # NaiveTime's `Time - Time` table (naive/time/mod.rs:128–142; hh:mm:60.f is hmsm(hh, mm, 59, 1000 + f))
        ("naive/time/mod.rs:131", hmsm(4, 0, 0, 0), hmsm(3, 0, 0, 0), sec(3600)),
        ("naive/time/mod.rs:132", hmsm(3, 1, 0, 0), hmsm(3, 0, 0, 0), sec(60)),
        ("naive/time/mod.rs:133", hmsm(3, 0, 59, 1_000), hmsm(3, 0, 0, 0), sec(60)),
        ("naive/time/mod.rs:135", hmsm(3, 0, 59, 1_600), hmsm(3, 0, 59, 400), ms(1200)),
        ("naive/time/mod.rs:136", hmsm(3, 1, 0, 0), hmsm(3, 0, 59, 800), ms(200)),
        ("naive/time/mod.rs:137", hmsm(3, 1, 0, 0), hmsm(3, 0, 59, 1_500), ms(500)),
        ("naive/time/mod.rs:140–142", hmsm(4, 0, 59, 1_900), hmsm(3, 0, 59, 1_100), sec(3601) + ms(800)),
        ("naive/datetime/tests.rs:53", utc(2014, 5, 6, 7, 8, 9), utc(2014, 5, 6, 7, 8, 9), TimeDelta(0, 0)),
        ("naive/datetime/tests.rs:54", utc(2014, 5, 6, 7, 8, 10), utc(2014, 5, 6, 7, 8, 9), sec(1)),
        ("naive/datetime/tests.rs:58", utc(2014, 5, 6, 7, 8, 9), utc(2014, 5, 6, 7, 8, 10), sec(-1)),
        ("naive/datetime/tests.rs:62", utc(2014, 5, 7, 7, 8, 9), utc(2014, 5, 6, 7, 8, 10), sec(86399)),
        ("naive/datetime/tests.rs:66", utc(2001, 9, 9, 1, 46, 39), utc(1970, 1, 1, 0, 0, 0), sec(999_999_999)),
        ("naive/datetime/mod.rs:785", utc(2016, 7, 8, 3, 5, 7), utc(2016, 7, 8, 2, 4, 6), sec(3600 + 60 + 1)),
        ("naive/datetime/mod.rs:792", utc(2016, 7, 8, 0, 7, 6, 500_000_000), utc(2016, 1, 1),
         sec(189 * 86_400 + 7 * 60 + 6) + ms(500)),
        ("naive/datetime/mod.rs:808", leap, utc(2015, 6, 30, 23, 0, 0), sec(3600) + ms(500)),
        ("naive/datetime/mod.rs:812", utc(2015, 7, 1, 1, 0, 0), leap, sec(3600) - ms(500)),
        ("datetime/tests.rs:599", utc(2014, 5, 6, 7, 8, 9), utc(2014, 5, 6, 10, 11, 12, 0, -14400),
         sec(-7 * 3600 - 3 * 60 - 3)),
    ]
    # naive/date/tests.rs:529–553 (test_date_signed_duration_since): whole days, MAX_DAYS_FROM_YEAR_0 and
    # MIN_DAYS_FROM_YEAR_0 as :912–917 define them (Rust's i32 `/` truncates).
    max_days = (MAX_YEAR + 1) * 365 + _tdiv(MAX_YEAR, 4) - _tdiv(MAX_YEAR, 100) + _tdiv(MAX_YEAR, 400)
    min_days = MIN_YEAR * 365 + _tdiv(MIN_YEAR, 4) - _tdiv(MIN_YEAR, 100) + _tdiv(MIN_YEAR, 400)
    days = TimeDelta.try_days
    for line, a, b, n in ((536, (2014, 1, 1), (2014, 1, 1), 0), (537, (2014, 1, 2), (2014, 1, 1), 1),
                          (538, (2014, 12, 31), (2014, 1, 1), 364), (539, (2015, 1, 3), (2014, 1, 1), 365 + 2),
                          (540, (2018, 1, 1), (2014, 1, 1), 365 * 4 + 1),
                          (541, (2414, 1, 1), (2014, 1, 1), 365 * 400 + 97),
                          (543, (MAX_YEAR, 12, 31), (0, 1, 1), max_days), (548, (MIN_YEAR, 1, 1), (0, 1, 1), min_days)):
        out.append((f"naive/date/tests.rs:{line}", utc(*a), utc(*b), days(n)))
    return out


# ADR 014's reachable error kinds, by hand (part 4), each with the rule that fires; NotEnough and BadFormat cannot come
# from read() (the module docstring), so they are checked on Parsed and by their Display.
HAND_ERRORS = [
    ("2015-13-01T00:00:00Z", OUT_OF_RANGE, "set_month"), ("2015-00-01T00:00:00Z", OUT_OF_RANGE, "set_month"),
    ("2015-01-32T00:00:00Z", OUT_OF_RANGE, "set_day"), ("2015-02-29T00:00:00Z", OUT_OF_RANGE, "from_ymd_opt"),
    ("2015-04-31T00:00:00Z", OUT_OF_RANGE, "from_ymd_opt"), ("2100-02-29T00:00:00Z", OUT_OF_RANGE, "from_ymd_opt"),
    ("1900-02-29T00:00:00Z", OUT_OF_RANGE, "from_ymd_opt"), ("-0100-02-29T00:00:00Z", OUT_OF_RANGE, "from_ymd_opt"),
    ("2015-01-01T24:00:00Z", OUT_OF_RANGE, "set_hour"),
    ("2015-01-01T23:60:00Z", OUT_OF_RANGE, "set_minute"), ("2015-01-01T23:59:61Z", OUT_OF_RANGE, "set_second"),
    ("2015-01-01T00:00:00+24:00", OUT_OF_RANGE, "east_opt"), ("2015-01-01T00:00:00-24:00", OUT_OF_RANGE, "east_opt"),
    ("2015-01-01T00:00:00+99:59", OUT_OF_RANGE, "east_opt"), ("2015-01-01T00:00:00+05:60", OUT_OF_RANGE, "minutes"),
    ("2015-01-01T00:00:00+05:99", OUT_OF_RANGE, "minutes"),
    ("+262143-01-01T00:00:00Z", OUT_OF_RANGE, "MAX_YEAR"), ("-262144-12-31T23:59:59Z", OUT_OF_RANGE, "MIN_YEAR"),
    ("+2147483648-01-01T00:00:00Z", OUT_OF_RANGE, "set_year: i32"),
    ("-2147483649-01-01T00:00:00Z", OUT_OF_RANGE, "set_year: i32"),
    ("+9223372036854775808-01-01T00:00:00Z", OUT_OF_RANGE, "scan::number: i64"),
    ("+262143-13-01X", OUT_OF_RANGE, "set_month before the separator"),
    ("+262143-01-01X", INVALID, "the separator before the year's range"),
    ("+262142-12-31T23:59:59-00:01", IMPOSSIBLE, "the UTC date passes NaiveDate::MAX"),
    ("+262142-12-31T23:30:00-23:59", IMPOSSIBLE, "the UTC date passes NaiveDate::MAX"),
    ("-262143-01-01T00:00:00+00:01", IMPOSSIBLE, "the UTC date passes NaiveDate::MIN"),
    ("2015/01/01T00:00:00Z", INVALID, "Literal('-')"), ("2015-01-01X00:00:00Z", INVALID, "the separator"),
    ("2015-01-01\t00:00:00Z", INVALID, "the separator: not whitespace"),
    ("2015-01-01 T00:00:00Z", INVALID, "the separator, then the hour"),
    ("2015-01-01T00:00:00Q", INVALID, "the offset's sign"), ("2015-01-01T00:00:00.Z", INVALID, "the fraction"),
    ("2015-01-01T00:00:00 .5Z", INVALID, "the fraction: no whitespace before '.'"),
    ("+ 2015-01-01T00:00:00Z", INVALID, "the signed year"), (MINUS + "2015-01-01T00:00:00Z", INVALID, "the year"),
    ("2015-+1-01T00:00:00Z", INVALID, "an unsigned item"), ("2015-01-01T00:00:00+0a:00", INVALID, "hours"),
    ("2015-01-01T00:00:00" + MINUS + MINUS + "08:00", INVALID, "hours"), ("2015-01-01T00:00:00+08-00", INVALID,
                                                                          "minutes"),
    ("2015-01-01T00:00:00\u200bZ", INVALID, "U+200B is no White_Space"),
    (COWBOY + "2015-01-01T00:00:00Z", INVALID, "the year, after a 4-byte character"),
    ("2015-01-01T00:00:00" + COWBOY, INVALID, "the offset's sign, a 4-byte character"),
    ("2015-01-01T00:00:00Z" + COWBOY, TOO_LONG, "FromStr, a 4-byte character"),
    ("2015-01-01T00:00:00\u180eZ", INVALID, "U+180E is no White_Space"),
    ("", TOO_SHORT, "the year"), ("2015", TOO_SHORT, "Literal('-')"), ("2015-", TOO_SHORT, "the month"),
    ("2015-01-01", TOO_SHORT, "the separator"), ("2015-01-01T", TOO_SHORT, "the hour"),
    ("2015-01-01T00:00:00", TOO_SHORT, "the offset"), ("2015-01-01T00:00:00.", TOO_SHORT, "the fraction"),
    ("2015-01-01T00:00:00+08", TOO_SHORT, "minutes"), ("2015-01-01T00:00:00+08:", TOO_SHORT, "minutes"),
    ("2015-01-01T00:00:00+0", TOO_SHORT, "hours"), ("2015-01-01T00:00:00+", TOO_SHORT, "hours"),
    ("2015-01-01T00:00:00Zulu", TOO_LONG, "FromStr"), ("2015-01-01T00:00:00ZZ", TOO_LONG, "FromStr"),
    ("2015-01-01T00:00:00+08:00:00", TOO_LONG, "FromStr"), ("2015-01-01T00:00:00Z x", TOO_LONG, "FromStr"),
    ("2015-01-01T00:00:00UTC+01:00", TOO_LONG, "FromStr"), ("12345-01-01T00:00:00Z", INVALID, "a fifth year digit"),
    # a field's first digit, then a non-digit: the field is 0, set at its item (format/parse.rs:421)
    ("2015-0 3-04T05:06:07Z", OUT_OF_RANGE, "set_month(0), before the space"),
    ("2015-0١-01T00:00:00Z", OUT_OF_RANGE, "set_month(0), before U+0661 (scan::number takes ASCII digits)"),
    ("2015-03-0　4T05:06:07Z", OUT_OF_RANGE, "set_day(0), before U+3000"),
    # precedence at the range's ends: FromStr's TooLong and east_opt's OutOfRange come before from_local_datetime's
    # Impossible (format/parse.rs:590–594, format/parsed.rs:910–916)
    ("+262142-12-31T23:59:59-24:00", OUT_OF_RANGE, "east_opt before Impossible"),
    ("-262143-01-01T00:00:00+24:00", OUT_OF_RANGE, "east_opt before Impossible"),
    ("+262142-12-31T23:59:59-99:59", OUT_OF_RANGE, "east_opt before Impossible"),
    ("+262142-12-31T23:59:59-00:01x", TOO_LONG, "FromStr before to_datetime's Impossible"),
    ("-262143-01-01T00:00:00+00:01 x", TOO_LONG, "FromStr before to_datetime's Impossible"),
    ("+262143-01-01T00:00:00Zx", TOO_LONG, "FromStr before to_naive_date's OutOfRange"),
    ("-262143-01-01T00:00:60+00:01", IMPOSSIBLE, "a leap second whose UTC date passes NaiveDate::MIN"),
    ("+262142-12-31T23:59:60-00:01", IMPOSSIBLE, "a leap second whose UTC date passes NaiveDate::MAX"),
    # the offset's minutes, signs and a short `UTC` (format/scan.rs:189–280; format/parse.rs:639–640)
    ("2015-01-01T00:00:00+05:6x", INVALID, "minutes: 6–9 then a non-digit is `_ => INVALID`"),
    ("2015-01-01T00:00:00+05:6", TOO_SHORT, "minutes: one byte"), ("2015-01-01T00:00:00+05:5", TOO_SHORT, "minutes"),
    ("2015-01-01T00:00:00+00:69", OUT_OF_RANGE, "minutes 6–9 then a digit"),
    ("2015-01-01T00:00:00" + MINUS, TOO_SHORT, "a lone U+2212: hours"),
    ("2015-01-01T00:00:00" + MINUS + "0", TOO_SHORT, "U+2212, one byte of hours"),
    ("2015-01-01T00:00:00–" + "05:00", INVALID, "U+2013 is no sign"),
    ("2015-01-01T00:00:00＋" + "05:00", INVALID, "U+FF0B is no sign"),
    ("2015-01-01T00:00:00UT", INVALID, "'UT': fewer than 3 bytes, and 'U' is no sign"),
    ("2015-01-01T00:00:00U", INVALID, "'U' is no sign"), ("2015-01-01T00:00:00GMT", INVALID, "'G' is no sign"),
    ("2015-01-01T00:00:00İTC", INVALID, "eq_ignore_ascii_case is ASCII only"),
    (" ", TOO_SHORT, "whitespace only: the year"), ("　 ", TOO_SHORT, "whitespace only: the year"),
    ("2015-03-04　05:06:07Z", INVALID, "the separator: U+3000 is White_Space, not ' '"),
    ("2015-03-04 05:06:07Z", INVALID, "the separator: U+00A0 is White_Space, not ' '"),
]
# Hand cases the reader accepts: (text, instant or (instant, offset)).
HAND_READS = [
    ("\u30002015-01-01T00:00:00Z", utc(2015, 1, 1)), ("2015-01-01T00:00:00Z\u2028\u3000", utc(2015, 1, 1)),
    ("2015-01-01T00:00:00\u00a0Z", utc(2015, 1, 1)), ("2015-01-01T00:00:00\u0085+01\u200a:\u2009 00",
                                                      utc(2015, 1, 1, 0, 0, 0, 0, 3600)),
    ("2015-01-01T00:00:00" + MINUS + "08:00", utc(2015, 1, 1, 0, 0, 0, 0, -28800)),
    ("2015-06-30T23:59:60Z", (utc(2015, 6, 30, 23, 59, 59)[0], NANOS_PER_SEC)),
    ("2015-06-30T23:59:60.999999999Z", (utc(2015, 6, 30, 23, 59, 59)[0], 1_999_999_999)),
    ("2015-06-30T12:34:60.5+05:30", (utc(2015, 6, 30, 12, 34, 59, 0, 19800)[0], 1_500_000_000)),
    ("+262142-12-31T23:59:60Z", (MAX_SECS, NANOS_PER_SEC)), ("-262143-01-01T00:00:00Z", (MIN_SECS, 0)),
    ("+262142-12-31T23:59:59.999999999Z", (MAX_SECS, 999_999_999)),
    ("+262142-12-31T23:59:59+00:01", (MAX_SECS - 60, 0)), ("-262143-01-01T00:00:00-00:01", (MIN_SECS + 60, 0)),
    ("-0000-01-01T00:00:00Z", utc(0, 1, 1)), ("+000000000000000000002015-01-01T00:00:00Z", utc(2015, 1, 1)),
    ("1-1-1T1:2:3z", utc(1, 1, 1, 1, 2, 3)), ("2000-02-29T00:00:00Z", utc(2000, 2, 29)),
    ("-0400-02-29T00:00:00Z", utc(-400, 2, 29)), ("-0004-02-29T00:00:00Z", utc(-4, 2, 29)),
    ("2015-01-01T00:00:00uTc", utc(2015, 1, 1)),
    ("2015-01-01T00:00:00+23:59", utc(2015, 1, 1, 0, 0, 0, 0, 86340)),
    ("2015-01-01T00:00:00.1234567891234Z", utc(2015, 1, 1, 0, 0, 0, 123_456_789)),
    # leap seconds whose offset crosses midnight (overflowing_sub_offset keeps the fraction, naive/time/mod.rs:787–792)
    ("2015-07-01T00:00:60+00:01", (utc(2015, 6, 30, 23, 59, 59)[0], NANOS_PER_SEC)),
    ("2015-06-30T23:59:60-00:01", (utc(2015, 7, 1, 0, 0, 59)[0], NANOS_PER_SEC)),
    ("2015-07-01T00:00:60.25+23:59", (utc(2015, 6, 30, 0, 1, 59)[0], 1_250_000_000)),
    ("-262143-01-01T00:01:60+00:01", (MIN_SECS + 59, NANOS_PER_SEC)),
    ("+262142-12-31T23:58:60-00:01", (MAX_SECS, NANOS_PER_SEC)),
    # at the range's ends, an offset that keeps the UTC date in range
    ("-262143-01-01T23:59:00+23:59", (MIN_SECS, 0)), ("+262142-12-31T00:00:59-23:59", (MAX_SECS, 0)),
]

# The reader's slots (part 4): one code point c put at `§`, for c each White_Space code point of the extract and each
# of LOOKALIKES. (template, the result for White_Space, for a look-alike, the rule), each derived by hand from
# parse_internal (format/parse.rs:323–571: Space and Numeric trim, Literal, Fixed::Nanosecond does not),
# parse_rfc3339_relaxed (:607–646: the separator byte, trim_start, `UTC`), FromStr (:585–596) and format/scan.rs. A
# result is an instant, a kind, or SEP: the instant for U+0020 alone (the separator), Invalid for any other.
SEP = "sep"
_SLOT_T = utc(2015, 3, 4, 5, 6, 7, 500_000_000, 5400)      # "2015-03-04T05:06:07.5+01:30"
_SLOT_Z = utc(2015, 3, 4, 5, 6, 7)                         # "2015-03-04T05:06:07Z"
# Not White_Space: controls (U+0000, U+0008, U+000E, the separators U+001C–U+001F, U+007F, U+0084, U+0086), format
# characters (U+00AD, U+180E, U+200B–U+200D, U+2060, U+FEFF), a filler (U+3164) and a 4-byte character.
LOOKALIKES = (0x00, 0x08, 0x0E, 0x1C, 0x1D, 0x1E, 0x1F, 0x7F, 0x84, 0x86, 0xAD, 0x180E, 0x200B, 0x200C, 0x200D,
              0x2060, 0x3164, 0xFEFF, 0x1F920)
READ_SLOTS = [
    ("§2015-03-04T05:06:07.5+01:30", _SLOT_T, INVALID, "Numeric(Year) trims; else scan::number's first byte"),
    ("§+2015-03-04T05:06:07.5+01:30", _SLOT_T, INVALID, "Numeric(Year) trims before the sign"),
    ("+§2015-03-04T05:06:07.5+01:30", INVALID, INVALID, "a signed year's digits follow the sign at once"),
    ("-§0044-03-04T05:06:07Z", INVALID, INVALID, "a signed year's digits follow the sign at once"),
    ("20§15-03-04T05:06:07.5+01:30", INVALID, INVALID, "year 20, then Literal('-') sees '1' or c"),
    ("2015§-03-04T05:06:07.5+01:30", _SLOT_T, INVALID, "Space; else Literal('-')"),
    ("2015-§03-04T05:06:07.5+01:30", _SLOT_T, INVALID, "Numeric(Month) trims"),
    ("2015-0§3-04T05:06:07.5+01:30", OUT_OF_RANGE, OUT_OF_RANGE, "month 0: set_month at its item"),
    ("2015-03§-04T05:06:07.5+01:30", _SLOT_T, INVALID, "Space; else Literal('-')"),
    ("2015-03-§04T05:06:07.5+01:30", _SLOT_T, INVALID, "Numeric(Day) trims"),
    ("2015-03-0§4T05:06:07.5+01:30", OUT_OF_RANGE, OUT_OF_RANGE, "day 0: set_day at its item"),
    ("2015-03-04§T05:06:07.5+01:30", INVALID, INVALID, "no Space after the day: the separator byte (' ', then 'T' "
                                                        "fails the hour)"),
    ("2015-03-04§05:06:07.5+01:30", SEP, INVALID, "the separator: 'T', 't' or U+0020 only"),
    ("2015-03-04 §05:06:07Z", _SLOT_Z, INVALID, "the space separator, then Numeric(Hour) trims"),
    ("2015-03-04T§05:06:07.5+01:30", _SLOT_T, INVALID, "Numeric(Hour) trims"),
    ("2015-03-04T0§5:06:07.5+01:30", INVALID, INVALID, "hour 0, then Literal(':') sees '5' or c"),
    ("2015-03-04T05§:06:07.5+01:30", _SLOT_T, INVALID, "Space; else Literal(':')"),
    ("2015-03-04T05:§06:07.5+01:30", _SLOT_T, INVALID, "Numeric(Minute) trims"),
    ("2015-03-04T05:0§6:07.5+01:30", INVALID, INVALID, "minute 0, then Literal(':') sees '6' or c"),
    ("2015-03-04T05:06§:07.5+01:30", _SLOT_T, INVALID, "Space; else Literal(':')"),
    ("2015-03-04T05:06:§07.5+01:30", _SLOT_T, INVALID, "Numeric(Second) trims"),
    ("2015-03-04T05:06:0§7.5+01:30", INVALID, INVALID, "second 0, no '.', then the offset's sign sees '7' or c"),
    ("2015-03-04T05:06:07§.5+01:30", INVALID, INVALID, "no whitespace before '.': the offset's sign sees '.' or c"),
    ("2015-03-04T05:06:07.§5+01:30", INVALID, INVALID, "scan::nanosecond's first byte"),
    ("2015-03-04T05:06:07.5§5+01:30", INVALID, INVALID, "nanoseconds .5, then the offset's sign sees '5' or c"),
    ("2015-03-04T05:06:07.5§+01:30", _SLOT_T, INVALID, "Space and trim_start; else the offset's sign"),
    ("2015-03-04T05:06:07.5+§01:30", INVALID, INVALID, "the offset's hours follow the sign at once"),
    ("2015-03-04T05:06:07.5" + MINUS + "§01:30", INVALID, INVALID, "the hours follow U+2212 at once"),
    ("2015-03-04T05:06:07.5+0§1:30", INVALID, INVALID, "two bytes of hours"),
    ("2015-03-04T05:06:07.5+01§:30", _SLOT_T, INVALID, "colon_or_space; else the minutes' first byte"),
    ("2015-03-04T05:06:07.5+01:§30", _SLOT_T, INVALID, "colon_or_space"),
    ("2015-03-04T05:06:07.5+01§30", _SLOT_T, INVALID, "colon_or_space with no colon"),
    ("2015-03-04T05:06:07.5+01:3§0", INVALID, INVALID, "two bytes of minutes: '3' then c is `_ => INVALID`"),
    ("2015-03-04T05:06:07.5+01:30§", _SLOT_T, TOO_LONG, "FromStr: only whitespace may trail"),
    ("2015-03-04T05:06:07.5+01:30§x", TOO_LONG, TOO_LONG, "FromStr: 'x' trails"),
    ("2015-03-04T05:06:07§Z", _SLOT_Z, INVALID, "Space and trim_start before `Z`; else the offset's sign"),
    ("2015-03-04T05:06:07Z§", _SLOT_Z, TOO_LONG, "FromStr"),
    ("2015-03-04T05:06:07§UTC", _SLOT_Z, INVALID, "trim_start before `UTC`; else the offset's sign"),
    ("2015-03-04T05:06:07U§TC", INVALID, INVALID, "no `UTC`, and 'U' is no sign"),
    ("2015-03-04T05:06:07UT§C", INVALID, INVALID, "no `UTC`, and 'U' is no sign"),
    ("2015-03-04T05:06:07UTC§", _SLOT_Z, TOO_LONG, "FromStr"),
    ("2015-03-04T05:06:07§", TOO_SHORT, INVALID, "trim_start, then no offset; else the offset's sign"),
    ("§", TOO_SHORT, INVALID, "Numeric(Year) trims to the end; else scan::number's first byte"),
]
# Non-ASCII decimal digits (general category Nd): chrono's scans take ASCII digits only (`is_ascii_digit`,
# format/scan.rs:31, :63; the offset's b'0'..=b'9', :251, :263–264). ARABIC-INDIC DIGIT ONE, EXTENDED ARABIC-INDIC
# DIGIT FIVE, DEVANAGARI DIGIT ONE, THAI DIGIT THREE, FULLWIDTH DIGIT THREE, MATHEMATICAL BOLD DIGIT TWO.
NON_ASCII_DIGITS = (0x0661, 0x06F5, 0x0967, 0x0E53, 0xFF13, 0x1D7D0)
# (template, result, the rule): a digit at `§`, which is no White_Space either. A field whose first digit is followed by
# one is 0, set at its item: month and day 0 are OutOfRange there.
DIGIT_SLOTS = [
    ("§015-03-04T05:06:07.5+01:30", INVALID, "the year's first digit"),
    ("2§15-03-04T05:06:07.5+01:30", INVALID, "year 2, then Literal('-')"),
    ("201§-03-04T05:06:07.5+01:30", INVALID, "year 201, then Literal('-')"),
    ("+§015-03-04T05:06:07.5+01:30", INVALID, "a signed year's first digit"),
    ("2015-§3-04T05:06:07.5+01:30", INVALID, "the month's first digit"),
    ("2015-0§-04T05:06:07.5+01:30", OUT_OF_RANGE, "month 0: set_month at its item"),
    ("2015-1§-04T05:06:07.5+01:30", INVALID, "month 1, then Literal('-')"),
    ("2015-03-§4T05:06:07.5+01:30", INVALID, "the day's first digit"),
    ("2015-03-0§T05:06:07.5+01:30", OUT_OF_RANGE, "day 0: set_day at its item"),
    ("2015-03-2§T05:06:07.5+01:30", INVALID, "day 2, then the separator"),
    ("2015-03-04T§5:06:07.5+01:30", INVALID, "the hour's first digit"),
    ("2015-03-04T0§:06:07.5+01:30", INVALID, "hour 0, then Literal(':')"),
    ("2015-03-04T05:§6:07.5+01:30", INVALID, "the minute's first digit"),
    ("2015-03-04T05:0§:07.5+01:30", INVALID, "minute 0, then Literal(':')"),
    ("2015-03-04T05:06:§7.5+01:30", INVALID, "the second's first digit"),
    ("2015-03-04T05:06:0§.5+01:30", INVALID, "second 0, no '.', then the offset's sign"),
    ("2015-03-04T05:06:07.§+01:30", INVALID, "scan::nanosecond's first digit"),
    ("2015-03-04T05:06:07.5§+01:30", INVALID, "nanoseconds .5, then the offset's sign"),
    ("2015-03-04T05:06:07.5+§1:30", INVALID, "the offset's hours"),
    ("2015-03-04T05:06:07.5+0§:30", INVALID, "the offset's hours"),
    ("2015-03-04T05:06:07.5+01:§0", INVALID, "the offset's minutes"),
    ("2015-03-04T05:06:07.5+01:3§", INVALID, "the offset's minutes: '3' then a non-ASCII byte"),
    ("2015-03-04T05:06:07.5+01:30§", TOO_LONG, "FromStr: a digit is no whitespace"),
]


def self_test():
    """The checks of the module docstring's self-test; returns their number (AssertionError on a failure)."""
    n = 0

    def ok(cond, what):
        """One check; `what` is the failure's text, or a function that makes it (formatted only on a failure)."""
        nonlocal n
        n += 1
        if not cond:
            raise AssertionError(what() if callable(what) else what)

    def raises(exc, f, *args, **kw):
        try:
            f(*args, **kw)
        except exc:
            return True
        return False

    def refusal(f, *args):
        """The text of the ValueError f(*args) raises, or None when it returns."""
        try:
            f(*args)
        except ValueError as exc:
            return str(exc)
        return None

    # ── (5) the White_Space reader, the extract and Rust's fast path ──
    ws = white_space()
    ok(len(ws) == 25, f"White_Space: {len(ws)} code points")
    ok(sorted(c for c in ws if c < 0x80) == [0x09, 0x0A, 0x0B, 0x0C, 0x0D, 0x20], "White_Space's ASCII rows")
    for cp in range(0x85):
        ok(is_whitespace(cp) == (cp in ws), f"is_whitespace({cp:#x}): Rust's fast path is the table's answer")
    for cp in (0x85, 0xA0, 0x1680, 0x2000, 0x200A, 0x2028, 0x2029, 0x202F, 0x205F, 0x3000):
        ok(is_whitespace(cp), f"is_whitespace({cp:#x})")
    for cp in (0x200B, 0x180E, 0xFEFF, 0x2060, 0x1F, 0x7F, 0x84):
        ok(not is_whitespace(cp), f"not is_whitespace({cp:#x})")
    text = WHITE_SPACE_FILE.read_bytes().decode("utf-8")
    ok(parse_white_space(text, "extract") == ws, "parse_white_space of the extract's text")
    for doctored, what in ((text.replace("3000          ; White_Space # Zs       IDEOGRAPHIC SPACE\n", ""), "a line "
                            "dropped"),
                           (text.replace("# Total code points: 25", "# Total code points: 26"), "a Total off by one"),
                           (text.replace("\n", "\r\n"), "CRLF"), ("\ufeff" + text, "a byte-order mark"),
                           (text.replace("SPACE\n", "SPACE\r\n", 1), "a CR in one data line"),
                           (text.replace("; White_Space #", ";White_Space #", 1), "a malformed line"),
                           (text + "0020          ; White_Space # Zs       SPACE\n", "a line too many"),
                           (text.replace("0020          ; White_Space", "000D          ; White_Space"),
                            "an overlap, the counts kept")):
        ok(doctored != text and raises(ValueError, parse_white_space, doctored, "doctored"),
           f"parse_white_space refuses {what}")

    # ── civil dates and the time ──
    ok((MIN_YEAR, MAX_YEAR) == (-262143, 262142), "MIN_YEAR, MAX_YEAR (naive/date/mod.rs:2446–2451)")
    ok(days_from_civil(1970, 1, 1) == 0 and civil_from_days(0) == (1970, 1, 1), "the epoch")
    ok(days_from_civil(2000, 3, 1) == 11017 and civil_from_days(-1) == (1969, 12, 31), "Hinnant's examples")
    for z in (MIN_SECS // SECS_PER_DAY, MAX_SECS // SECS_PER_DAY, -719468, -719469, -146097, 146096, 10 ** 12,
              -10 ** 12, I64_MAX // SECS_PER_DAY, I64_MIN // SECS_PER_DAY):
        ok(days_from_civil(*civil_from_days(z)) == z, f"civil_from_days({z}) round trip")
    ok(civil_from_days(MIN_SECS // SECS_PER_DAY) == (MIN_YEAR, 1, 1), "NaiveDate::MIN")
    ok(civil_from_days(MAX_SECS // SECS_PER_DAY) == (MAX_YEAR, 12, 31), "NaiveDate::MAX")
    ok(is_leap(0) and is_leap(-4) and not is_leap(-100) and is_leap(-400) and not is_leap(1900), "leap years")
    ok(from_ymd_opt(-4, 2, 29) is not None and from_ymd_opt(2015, 2, 29) is None, "naive/date/mod.rs:190–191's docs")
    ok(from_ymd_opt(400000, 1, 1) is None and from_ymd_opt(-400000, 1, 1) is None, "naive/date/mod.rs:192–193's docs")
    ok(raises(ValueError, days_from_civil, 2015, 2, 29), "days_from_civil refuses a date that does not exist")
    for line, args, some in ((418, (0, 0, 0, 0), True), (419, (23, 59, 59, 999_999_999), True),
                             (420, (23, 59, 59, 1_999_999_999), True), (421, (24, 0, 0, 0), False),
                             (422, (23, 60, 0, 0), False), (423, (23, 59, 60, 0), False),
                             (424, (23, 59, 59, 2_000_000_000), False)):
        ok((from_hms_nano_opt(*args) is not None) == some, f"naive/time/mod.rs:{line}: from_hms_nano_opt{args}")
    ok(from_hms_nano_opt(12, 0, 0, 1_000_000_000) is None and from_hms_nano_opt(12, 0, 58, 1_500_000_000) is None
       and from_hms_nano_opt(12, 0, 59, 1_500_000_000) == (43259, 1_500_000_000),
       "naive/time/mod.rs:430: 10⁹ nanoseconds or more only at second 59")
    for line, t, some in ((470, (0, 0), True), (471, (86399, 999_999_999), True), (472, (86399, 1_999_999_999), True),
                          (474, (86399, 2_000_000_000), False)):
        ok((not raises(ValueError, check_time, t)) == some, f"naive/time/mod.rs:{line}: check_time{t}")
    for ch in ("a", "\u00e9", "\u2212", COWBOY):
        ok(_char_at(ch.encode("utf-8") + b"x", 0) == (ord(ch), len(ch.encode("utf-8"))), f"_char_at({ch!r})")
    for y in range(1, 10000):                            # the month lengths against Python's calendar
        for m in range(1, 13):
            ok(days_in_month(y, m) == calendar.monthrange(y, m)[1], lambda: f"days_in_month({y}, {m})")
    for bad in ((0, 1_000_000_000), (1, 1_500_000_000), (0, -1), (0, 2_000_000_000), (I64_MAX + 1, 0), (0.0, 0),
                [0, 0], (0,)):
        ok(raises(ValueError, check_time, bad), f"check_time refuses {bad!r}")
    ok(check_time((59, 1_999_999_999)) == (59, 1_999_999_999) and check_time((-1, 1_000_000_000)), "leap seconds")
    ok(in_chrono((MIN_SECS, 0)) and in_chrono((MAX_SECS, 1_999_999_999)) and not in_chrono((MAX_SECS + 1, 0))
       and not in_chrono((MIN_SECS - 1, 0)), "in_chrono's ends")

    # ── (1) chrono's own vectors: the items (format/parse.rs's tests) ──
    for line, text, items, want in PARSE_VECTORS:
        p = Parsed()
        try:
            parse(p, text, items)
            got = p.fields()
        except ParseError as exc:
            got = exc.kind
        if want == OK:
            ok(isinstance(got, dict), f"format/parse.rs:{line}: {text!r} {items}: {got}, chrono parses it")
        else:
            ok(got == want, f"format/parse.rs:{line}: {text!r} {items}: {got}, chrono {want}")
    # the setters and builders (format/parsed.rs's tests)
    for line, calls, want in SETTER_VECTORS:
        p = Parsed()
        got = None
        for k, (setter, value) in enumerate(calls):
            try:
                getattr(p, setter)(value)
                got = None
            except ParseError as exc:
                got = exc.kind
            if k < len(calls) - 1:
                ok(got is None, f"format/parsed.rs:{line}: {calls[:k + 1]} before the last call")
        ok(got == want, f"format/parsed.rs:{line}: {calls}: {got}, chrono {want}")
    for line, builder, fields, want in BUILD_VECTORS:
        try:
            built = getattr(Parsed(**fields), builder)
            got = built(0) if builder == "to_naive_datetime_with_offset" else built()   # chrono's `offset = 0`
        except ParseError as exc:
            got = exc.kind
        if isinstance(want, tuple) and want[0] == "ymd":
            want = (days_from_civil(*want[1:4]), want[4], want[5])
        ok(got == want, f"format/parsed.rs:{line}: {builder}({fields}): {got}, chrono {want}")
    # FromStr and Deserialize
    for where, text, want in READ_VECTORS:
        fixed = isinstance(want, tuple) and len(want) == 2 and isinstance(want[0], tuple)
        got = read_fixed(text) if fixed else read(text)
        if want == ERR:
            ok(isinstance(got, ParseError), f"{where}: {text!r}: {got}, chrono an error")
        elif want == OK:
            ok(not isinstance(got, ParseError), f"{where}: {text!r}: {got}, chrono parses it")
        elif fixed:
            ok(got == (want[0][0], want[0][1], want[1]), f"{where}: {text!r}: {got}, chrono {want}")
        else:
            ok(got == want, f"{where}: {text!r}: {got}, chrono {want}")
    # test_nanosecond_range (datetime/tests.rs:296–326): the two texts are i64 nanoseconds' last and first whole
    # nanosecond (timestamp_nanos_opt is Some for both)
    hi_t, lo_t = read("2262-04-11T23:47:16.854775804UTC"), read("1677-09-21T00:12:44.000000000UTC")
    ok(hi_t[0] * NANOS_PER_SEC + hi_t[1] == I64_MAX - 3, f"datetime/tests.rs:298: {hi_t}")
    ok(I64_MIN <= lo_t[0] * NANOS_PER_SEC + lo_t[1] < I64_MIN + NANOS_PER_SEC, f"datetime/tests.rs:306: {lo_t}")
    for line, text in UTC_VALID:
        t = read(text)
        ok(not isinstance(t, ParseError), f"datetime/tests.rs:{line}: {text!r}: {t}, chrono parses it")
        ok(read(write(*t)) == t, f"datetime/tests.rs:{line}: {text!r}'s Debug text {write(*t)!r} reads back")
    for line, text in UTC_INVALID:
        ok(isinstance(read(text), ParseError), f"datetime/tests.rs:{line}: {text!r}: chrono refuses it")
    # the writer
    for where, t, off, secform, use_z, want in WRITE_VECTORS:
        got = write_rfc3339(t[0], t[1], off, secform, use_z)
        ok(got == want, f"{where}: {got!r}, chrono {want!r}")
    for where, t, kind, want in LOCAL_WRITE_VECTORS:
        text = write(*t)
        got = text[:-1] if kind == "datetime" and text.endswith("Z") else text.partition("T")[0] if kind == "date" \
            else None
        ok(got == want, f"{where}: NaiveDate{'Time' if kind == 'datetime' else ''}'s text {got!r}, chrono {want!r}")
    # the fields: test_datetime_timestamp (datetime/tests.rs:288–292) and the docs
    for line, args, want in ((288, (1969, 12, 31, 23, 59, 59), -1), (289, (1970, 1, 1, 0, 0, 0), 0),
                             (290, (1970, 1, 1, 0, 0, 1), 1), (291, (2001, 9, 9, 1, 46, 40), 1_000_000_000),
                             (292, (2038, 1, 19, 3, 14, 7), 0x7FFFFFFF)):
        ok(timestamp(utc(*args)) == want, f"datetime/tests.rs:{line}: timestamp {args}")
    ok(ordinal0(utc(2015, 9, 8)) == 250, "naive/date/mod.rs:1674")
    ok(ordinal0(utc(-308, 3, 14)) == 73, "naive/date/mod.rs:1675")
    ok(ordinal0(utc(2015, 9, 25, 12, 34, 56)) == 267, "naive/datetime/mod.rs:1104")
    ok(hour(utc(2014, 1, 1)) == 0 and minute(utc(2014, 1, 1)) == 0 and second(utc(2014, 1, 1)) == 0,
       "naive/time/mod.rs:910, :925, :940")
    t = utc(2014, 1, 1, 23, 56, 4, 12_345_678)
    ok((hour(t), minute(t), second(t)) == (23, 56, 4), "naive/time/mod.rs:911, :926, :941")
    t = utc(2014, 1, 1, 23, 59, 59, 1_000_000_000)
    ok(second(t) == 59, "naive/time/mod.rs:951–952: a leap second's second() is 59")
    ok(write_rfc3339(*t, 0, "Secs", False).endswith("T23:59:60+00:00"), "naive/time/mod.rs:953: it prints as 60")
    # TimeDelta (time_delta.rs's tests)
    secs_, ms_, us_, ns_ = TimeDelta.try_seconds, TimeDelta.try_milliseconds, TimeDelta.microseconds, \
        TimeDelta.nanoseconds
    days_ = TimeDelta.try_days
    ok(TD_MAX.total_nanos() == I64_MAX * 1_000_000 and TD_MIN.total_nanos() == -I64_MAX * 1_000_000,
       "time_delta.rs:1167, :1179")
    ok(TD_MAX == ms_(I64_MAX) and TD_MIN == ms_(-I64_MAX), "time_delta.rs:1170, :1182")
    ok(TD_MAX.num_milliseconds() == I64_MAX and TD_MIN.num_milliseconds() == -I64_MAX, "time_delta.rs:1171, :1183")
    ok(TD_MAX.num_microseconds() is None and TD_MAX.num_nanoseconds() is None, "time_delta.rs:1172–1173")
    ok(TD_MIN.num_microseconds() is None and TD_MIN.num_nanoseconds() is None, "time_delta.rs:1184–1185")
    ok(-TD_MIN == TD_MAX and -TD_MAX == TD_MIN, "negation is exact at the bounds")
    ok(secs_(1) + secs_(2) == secs_(3), "time_delta.rs:735")
    ok(secs_(86_399) + secs_(4) == days_(1) + secs_(3), "time_delta.rs:736")
    ok(days_(10) - secs_(1000) == secs_(863_000) and days_(10) - secs_(1_000_000) == secs_(-136_000),
       "time_delta.rs:737–738")
    ok(days_(2) + secs_(86_399) + ns_(1_234_567_890) == days_(3) + ns_(234_567_890), "time_delta.rs:739–742")
    ok(-days_(3) == days_(-3) and -(days_(3) + secs_(70)) == days_(-4) + secs_(86_400 - 70), "time_delta.rs:743–744")
    for line, d, want in ((767, TimeDelta(0, 0), 0), (768, secs_(1), 1), (769, secs_(-1), -1), (770, ms_(999), 0),
                          (771, ms_(1001), 1), (772, ms_(-999), 0), (773, ms_(-1001), -1)):
        ok(d.num_seconds() == want, f"time_delta.rs:{line}: num_seconds")
    ok(secs_(I64_MAX // 1000).num_seconds() == I64_MAX // 1000, "time_delta.rs:779")
    ok(secs_(I64_MAX // 1000).total_nanos() == I64_MAX // 1000 * NANOS_PER_SEC, "time_delta.rs:780–783")
    ok(secs_(I64_MAX // 1000 + 1) is None, "time_delta.rs:788")
    ok(secs_(_tdiv(I64_MIN, 1000)).num_seconds() == _tdiv(I64_MIN, 1000), "time_delta.rs:800")
    ok(secs_(_tdiv(I64_MIN, 1000)).total_nanos() == _tdiv(-I64_MAX, 1000) * NANOS_PER_SEC, "time_delta.rs:801–804")
    ok(secs_(_tdiv(-I64_MAX, 1000) - 1) is None, "time_delta.rs:809")
    for line, d, want in ((846, TimeDelta(0, 0), 0), (847, ns_(1), 1), (848, ns_(-1), -1), (849, secs_(1), 0),
                          (850, ns_(1_000_000_001), 1)):
        ok(d.subsec_nanos() == want, f"time_delta.rs:{line}: subsec_nanos")
    for line, d, want in ((875, TimeDelta(0, 0), 0), (876, ms_(1), 1), (877, ms_(-1), -1), (878, us_(999), 0),
                          (879, us_(1001), 1), (880, us_(-999), 0), (881, us_(-1001), -1)):
        ok(d.num_milliseconds() == want, f"time_delta.rs:{line}: num_milliseconds")
    ok(ms_(I64_MAX).num_milliseconds() == I64_MAX and ms_(I64_MAX).total_nanos() == I64_MAX * 1_000_000,
       "time_delta.rs:888–893")
    ok(ms_(I64_MAX).checked_add(ms_(1)) is None, "time_delta.rs:899–905")
    ok(ms_(-I64_MAX).num_milliseconds() == -I64_MAX and ms_(-I64_MAX).total_nanos() == -I64_MAX * 1_000_000,
       "time_delta.rs:912–917")
    ok(ms_(-I64_MAX).checked_sub(ms_(1)) is None, "time_delta.rs:924–930")
    ok(ms_(I64_MIN) is None, "time_delta.rs:940: milliseconds(i64::MIN) is out of bounds")
    for line, d, want in ((945, TimeDelta(0, 0), 0), (946, us_(1), 1), (947, us_(-1), -1), (948, ns_(999), 0),
                          (949, ns_(1001), 1), (950, ns_(-999), 0), (951, ns_(-1001), -1)):
        ok(d.num_microseconds() == want, f"time_delta.rs:{line}: num_microseconds")
    mpd = 86_400_000_000
    ok(days_(I64_MAX // mpd).num_microseconds() == I64_MAX // mpd * mpd, "time_delta.rs:955–958")
    ok(days_(_tdiv(-I64_MAX, mpd)).num_microseconds() == _tdiv(-I64_MAX, mpd) * mpd, "time_delta.rs:959–962")
    ok(days_(I64_MAX // mpd + 1).num_microseconds() is None, "time_delta.rs:963–966")
    ok(days_(_tdiv(-I64_MAX, mpd) - 1).num_microseconds() is None, "time_delta.rs:967–970")
    ok(us_(I64_MAX).num_microseconds() == I64_MAX and us_(I64_MAX).total_nanos() == I64_MAX * 1000,
       "time_delta.rs:977–982")
    ok(ms_(I64_MAX).num_microseconds() is None, "time_delta.rs:987–988")
    d = us_(I64_MAX) + us_(1)
    ok(d.num_microseconds() is None and d.total_nanos() == (I64_MAX + 1) * 1000, "time_delta.rs:998–1003")
    ok(ms_(I64_MAX).checked_add(us_(1)) is None, "time_delta.rs:1006–1011")
    ok(us_(I64_MIN).num_microseconds() == I64_MIN and us_(I64_MIN).total_nanos() == I64_MIN * 1000,
       "time_delta.rs:1018–1023")
    ok(ms_(-I64_MAX).num_microseconds() is None, "time_delta.rs:1028–1029")
    d = us_(I64_MIN) - us_(1)
    ok(d.num_microseconds() is None and d.total_nanos() == (I64_MIN - 1) * 1000, "time_delta.rs:1039–1044")
    ok(ms_(-I64_MAX).checked_sub(us_(1)) is None, "time_delta.rs:1047–1052")
    ok(TimeDelta(0, 0).num_nanoseconds() == 0 and ns_(1).num_nanoseconds() == 1 and ns_(-1).num_nanoseconds() == -1,
       "time_delta.rs:1057–1059")
    npd = 86_400_000_000_000
    ok(days_(I64_MAX // npd).num_nanoseconds() == I64_MAX // npd * npd, "time_delta.rs:1063–1066")
    ok(days_(_tdiv(-I64_MAX, npd)).num_nanoseconds() == _tdiv(-I64_MAX, npd) * npd, "time_delta.rs:1067–1070")
    ok(days_(I64_MAX // npd + 1).num_nanoseconds() is None, "time_delta.rs:1071–1074")
    ok(days_(_tdiv(-I64_MAX, npd) - 1).num_nanoseconds() is None, "time_delta.rs:1075–1078")
    ok(ns_(I64_MAX).num_nanoseconds() == I64_MAX and ns_(I64_MAX).total_nanos() == I64_MAX, "time_delta.rs:1085–1090")
    ok(ms_(I64_MAX).num_nanoseconds() is None, "time_delta.rs:1094–1095")
    d = ns_(I64_MAX) + ns_(1)
    ok(d.num_nanoseconds() is None and d.total_nanos() == I64_MAX + 1, "time_delta.rs:1106–1111")
    ok(ms_(I64_MAX).checked_add(ns_(1)) is None, "time_delta.rs:1114–1119")
    ok(ns_(I64_MIN).num_nanoseconds() == I64_MIN and ns_(I64_MIN).total_nanos() == I64_MIN, "time_delta.rs:1127–1132")
    ok(ms_(-I64_MAX).num_nanoseconds() is None, "time_delta.rs:1136–1137")
    d = ns_(I64_MIN) - ns_(1)
    ok(d.num_nanoseconds() is None and d.total_nanos() == I64_MIN - 1, "time_delta.rs:1148–1153")
    ok(ms_(-I64_MAX).checked_sub(ns_(1)) is None, "time_delta.rs:1156–1161")
    for line, d, want in ((757, secs_(86_399), 0), (758, secs_(86_401), 1), (759, secs_(-86_399), 0),
                          (760, secs_(-86_401), -1), (761, days_(I32_MAX), I32_MAX), (762, days_(I32_MIN), I32_MIN)):
        ok(_tdiv(d.num_seconds(), SECS_PER_DAY) == want, f"time_delta.rs:{line}: num_days, num_seconds / 86400")
    # signed_duration_since (naive/{time,datetime,date}/tests.rs and the docs); chrono's tests check the reverse too
    for where, a, b, want in _vectors_sub():
        ok(sub(a, b) == want, f"{where}: sub({a}, {b}) = {sub(a, b)}, chrono {want}")
        ok(sub(b, a) == -want, f"{where}: sub({b}, {a}) = -({want})")
    base = utc(2000, 1, 1)                               # naive/datetime/tests.rs:264–268 (issue #37)
    tt = base[0] * 1_000_000 + -946684799990000
    ok(sub((tt // 1_000_000, tt % 1_000_000 * 1000), base).num_microseconds() == -946684799990000,
       "naive/datetime/tests.rs:267")

    # ── (2) Python's datetime: an independent writer, reader, civil-date and difference model, years 1..9999 ──
    rng = _Rng(SEED)
    epoch = datetime.datetime(1970, 1, 1)
    one_second = datetime.timedelta(seconds=1)
    lo, hi = utc(1, 1, 1)[0], utc(9999, 12, 31, 23, 59, 59)[0]
    utc_tz = datetime.timezone.utc
    prev = prev_dt = None
    sample = []
    for _ in range(SAMPLE):
        t = (rng.int(lo, hi), _draw_nanos(rng))
        sample.append(t)
        dt = epoch + datetime.timedelta(seconds=t[0])
        nano = t[1]
        if nano == 0:
            frac = ""
        elif nano % 1000 == 0:
            spec = "milliseconds" if nano % 1_000_000 == 0 else "microseconds"
            frac = dt.replace(microsecond=nano // 1000).isoformat(timespec=spec)[19:]
        else:
            frac = f".{nano:09d}"
        theirs = dt.isoformat(timespec="seconds") + frac + "Z"
        ours = write(*t)
        ok(ours == theirs, lambda: f"write{t} = {ours!r}, Python's datetime {theirs!r}")
        back = read(ours)
        ok(back == t, lambda: f"read(write{t}) = read({ours!r}) = {back}")
        if nano % 1000 == 0:
            iso = datetime.datetime.fromisoformat(ours)
            ok(iso == dt.replace(microsecond=nano // 1000, tzinfo=utc_tz), lambda: f"fromisoformat({ours!r}) = {iso}")
        days = t[0] // SECS_PER_DAY
        ymd = (dt.year, dt.month, dt.day)
        yday = dt.timetuple().tm_yday
        ok(civil_from_days(days) == ymd, lambda: f"civil_from_days({days}) = {civil_from_days(days)}, datetime {ymd}")
        ok(days_from_civil(*ymd) == dt.date().toordinal() - UNIX_EPOCH_DAY, lambda: f"days_from_civil{ymd}")
        ok((hour(t), minute(t), second(t)) == (dt.hour, dt.minute, dt.second), lambda: f"hour, minute, second of {t}")
        ok(ordinal0(t) == yday - 1, lambda: f"ordinal0{t} = {ordinal0(t)}, datetime's tm_yday {yday}")
        ok(timestamp(t) == (dt - epoch) // one_second, lambda: f"timestamp{t}")
        ok(timestamp(t) == (num_days_from_ce(dt.year, yday) - UNIX_EPOCH_DAY) * SECS_PER_DAY + t[0] % SECS_PER_DAY,
           lambda: f"timestamp{t} as datetime/mod.rs:200–204 computes it")
        if prev is not None:
            total = (dt - prev_dt) // one_second * NANOS_PER_SEC + (t[1] - prev[1])
            d = sub(t, prev)
            ok(d.total_nanos() == total, lambda: f"sub({t}, {prev}) = {d}, datetime {total} ns")
            ok(d.num_seconds() == math.trunc(fractions.Fraction(total, NANOS_PER_SEC)), lambda: f"num_seconds of {d}")
            ok(d.num_milliseconds() == math.trunc(fractions.Fraction(total, 1_000_000)),
               lambda: f"num_milliseconds of {d}")
            ok(d.num_microseconds() == math.trunc(fractions.Fraction(total, 1000)), lambda: f"num_microseconds of {d}")
            ok(d.num_nanoseconds() == (total if I64_MIN <= total <= I64_MAX else None),
               lambda: f"num_nanoseconds of {d}")
        prev, prev_dt = t, dt

    # ── (3) properties: chrono's whole range and leap seconds; sub ──
    rng = _Rng(SEED + 1)
    extra = []
    for _ in range(SAMPLE // 10):
        extra.append((rng.int(MIN_SECS, MAX_SECS), _draw_nanos(rng)))
        s = rng.int(MIN_SECS // 60, MAX_SECS // 60) * 60 + 59
        extra.append((s, NANOS_PER_SEC + _draw_nanos(rng)))
    extra += [(MIN_SECS, 0), (MAX_SECS, 1_999_999_999), (MAX_SECS, 999_999_999), (utc(10000, 1, 1)[0], 0),
              (utc(-1, 12, 31, 23, 59, 59)[0], 1_999_999_999), (utc(9999, 12, 31, 23, 59, 59)[0], 1_000_000_000)]
    for t in extra:
        text = write(*t)
        back = read(text)
        ok(back == t, lambda: f"read(write{t}) = read({text!r}) = {back}")
        y = civil_from_days(t[0] // SECS_PER_DAY)[0]
        ok(re.fullmatch(r"\d{4}" if 0 <= y <= 9999 else r"[+-]\d{4,}", text[:text.index("-", 1)]) is not None,
           lambda: f"the year of {text!r}")
        ok(second(t) == 59 if t[1] >= NANOS_PER_SEC else True, lambda: f"second{t}")
    for k in range(0, len(extra) - 1, 2):
        a, b = extra[k], extra[k + 1]
        d = sub(a, b)
        ok(sub(b, a) == -d, lambda: f"sub({b}, {a}) = -sub({a}, {b})")
        ok(sub(a, a) == TimeDelta(0, 0), lambda: f"sub({a}, {a})")
        if a[1] < NANOS_PER_SEC and b[1] < NANOS_PER_SEC:
            ok(d.total_nanos() == (a[0] - b[0]) * NANOS_PER_SEC + a[1] - b[1],
               lambda: f"sub({a}, {b}) off leap seconds")
    for t in sample[:2000]:
        ok(sub(t, prev) == -sub(prev, t), "sub's antisymmetry over the datetime sample")
        prev = t
    far = sub((MAX_SECS, 0), (MIN_SECS, 0))              # chrono's widest difference: µs overflow, ms do not
    ok(far.num_microseconds() is None and far.num_milliseconds() == (MAX_SECS - MIN_SECS) * 1000,
       "apply_decay's millisecond fallback (mood/types.rs:329–330) is reachable within chrono's range")
    ok(raises(ValueError, sub, (I64_MAX, 0), (I64_MIN, 0)), "sub refuses a difference beyond TimeDelta's bounds")
    ok(sub((I64_MAX - 59, 0), (I64_MAX - 120, 0)) == TimeDelta(61, 0), "sub near the i64 end, within the bounds")
    # sub's refusals in chrono's order (the module docstring's Differences): (a) the days' part alone fails try_days,
    # even when the exact difference lies within the bounds; then (b) the sum leaves [TD_MIN, TD_MAX]
    lo_ns, hi_ns = TD_MIN.total_nanos(), TD_MAX.total_nanos()
    for a, b in (((9_223_372_036_915_200, 0), (86_399, 0)), ((-9_223_372_036_828_801, 0), (0, 0))):
        exact = (a[0] - b[0]) * NANOS_PER_SEC + a[1] - b[1]
        why = refusal(sub, a, b)
        ok(lo_ns <= exact <= hi_ns and why is not None and "(a) the days' part" in why,
           f"sub({a}, {b}): the exact {exact} ns lies within the bounds, and chrono refuses the days first: {why}")
    max_days = TD_MAX.secs // SECS_PER_DAY               # 106,751,991,167, the last whole day try_days takes
    why = refusal(sub, (max_days * SECS_PER_DAY + 86_399, 0), (0, 0))
    ok(why is not None and "(b) the sum" in why, f"sub: the days pass try_days, the sum with 86,399 s does not: {why}")
    # times of day: 25,975.807 s is how far TD_MAX lies past max_days; 60,424.193 s is a day less that
    tods = ((0, 0), (1, 0), (25_975, 807_000_000), (25_975, 807_000_001), (25_976, 0), (60_424, 192_999_999),
            (60_424, 193_000_000), (86_399, 999_999_999))
    for days in (max_days - 1, max_days, max_days + 1, -max_days + 1, -max_days, -max_days - 1):
        refused_a = abs(days * SECS_PER_DAY) > TD_MAX.secs
        for base in (0, -3, 11):                         # b's day; a's is base + days
            for ta in tods:
                for tb in tods:
                    a, b = ((base + days) * SECS_PER_DAY + ta[0], ta[1]), (base * SECS_PER_DAY + tb[0], tb[1])
                    exact = (a[0] - b[0]) * NANOS_PER_SEC + a[1] - b[1]
                    want = "(a)" if refused_a else exact if lo_ns <= exact <= hi_ns else "(b)"
                    why = refusal(sub, a, b)
                    got = sub(a, b).total_nanos() if why is None else "(a)" if "(a) the days' part" in why else \
                        "(b)" if "(b) the sum" in why else why
                    ok(got == want, lambda: f"sub({a}, {b}): {got}, the stated rule {want}")

    # ── (4) hand cases: every error kind, whitespace, bounds, times outside chrono ──
    for text, kind, rule in HAND_ERRORS:
        got = read(text)
        ok(got == ParseError(kind), f"read({text!r}): {got}, by {rule} {kind}")
    for text, want in HAND_READS:
        ok(read(text) == want, f"read({text!r}): {read(text)}, by hand {want}")
    # READ_SLOTS: every White_Space code point of the extract, and every look-alike, at each of the reader's slots
    ok((len(READ_SLOTS), len(LOOKALIKES)) == (43, 19), f"READ_SLOTS: {len(READ_SLOTS)} slots, {len(LOOKALIKES)} "
                                                        f"look-alikes, not the module docstring's 43 and 19")
    for cp in LOOKALIKES:
        ok(not is_whitespace(cp), f"LOOKALIKES: U+{cp:04X} is White_Space")
    for template, want_ws, want_other, rule in READ_SLOTS:
        ok(template.count("§") == 1, f"READ_SLOTS: {template!r} has not one slot")
        for cp in sorted(ws) + list(LOOKALIKES):
            text = template.replace("§", chr(cp))
            want = want_ws if cp in ws else want_other
            if want == SEP:
                want = _SLOT_T if cp == 0x20 else INVALID
            want = ParseError(want) if want in KINDS else want
            got = read(text)
            ok(got == want, lambda: f"read({text!r}): U+{cp:04X} in {template!r} ({rule}): {got}, chrono {want}")
    # DIGIT_SLOTS: non-ASCII decimal digits at each digit slot
    ok((len(DIGIT_SLOTS), len(NON_ASCII_DIGITS)) == (23, 6) and
       sorted({len(chr(cp).encode("utf-8")) for cp in NON_ASCII_DIGITS}) == [2, 3, 4],
       "DIGIT_SLOTS: the module docstring's 23 slots and 6 digits of 2, 3 and 4 bytes")
    for cp in NON_ASCII_DIGITS:
        ok(unicodedata.category(chr(cp)) == "Nd" and not is_whitespace(cp), f"NON_ASCII_DIGITS: U+{cp:04X}")
    for template, kind, rule in DIGIT_SLOTS:
        ok(template.count("§") == 1, f"DIGIT_SLOTS: {template!r} has not one slot")
        for cp in NON_ASCII_DIGITS:
            text = template.replace("§", chr(cp))
            got = read(text)
            ok(got == ParseError(kind), lambda: f"read({text!r}): U+{cp:04X} in {template!r} ({rule}): {got}, chrono "
                                                f"{kind}")
    for kind in KINDS:
        ok(str(ParseError(kind)) == DISPLAY[kind], f"ParseError({kind})'s Display")
    ok([str(ParseError(k)) for k in KINDS] == ["input is out of range", "no possible date and time matching input",
                                               "input is not enough for unique date and time",
                                               "input contains invalid characters", "premature end of input",
                                               "trailing input", "bad or unsupported format string"],
       "format/mod.rs:477–483, exactly")
    ok(ParseError(INVALID) == ParseError(INVALID) and ParseError(INVALID) != ParseError(TOO_SHORT), "error equality")
    ok(raises(ValueError, ParseError, "__Nonexhaustive"), "an unknown kind is refused")
    p = Parsed(year=2015, month=1, day=1, hour_div_12=0, hour_mod_12=0, minute=0, second=0)
    ok(raises(ParseError, p.to_datetime) and _kind(p.to_datetime) == NOT_ENOUGH, "NotEnough: no offset")
    p = Parsed(year=2015, month=1, hour_div_12=0, hour_mod_12=0, minute=0, offset=0)
    ok(_kind(p.to_datetime) == NOT_ENOUGH, "NotEnough: no day")
    p = Parsed(year=2015, month=1, day=1, hour_div_12=0, hour_mod_12=0, minute=0, second=0, offset=86400)
    ok(_kind(p.to_datetime) == OUT_OF_RANGE, "to_datetime: east_opt refuses 86400")
    p = Parsed(year=2015, month=2, day=29, hour_div_12=0, offset=0)
    ok(_kind(p.to_datetime) == OUT_OF_RANGE, "to_naive_datetime_with_offset: the date's error comes first")
    for bad in ("\ud800", b"2015-01-01T00:00:00Z", None):
        ok(raises(ValueError, read, bad), f"read refuses {bad!r}: not a Rust &str")
    ok(raises(ValueError, parse, Parsed(), "1", [("Numeric", "Ordinal")]), "an unmodelled item is refused")
    ok(raises(ValueError, Parsed, ordinal=1) and raises(ValueError, Parsed, month=-1), "an unmodelled field")
    for t in ((I64_MAX, 0), (I64_MIN, 0), (I64_MAX - I64_MAX % 60 - 1, 1_999_999_999), (utc(9999, 12, 31)[0] +
                                                                                        SECS_PER_DAY, 0)):
        text = write(*t)
        ok(re.fullmatch(r"[+-]\d{4,}-\d\d-\d\dT\d\d:\d\d:\d\d(\.\d{3}|\.\d{6}|\.\d{9})?Z", text) is not None,
           f"write{t} = {text!r}: the layout, a signed year")
        y = civil_from_days(t[0] // SECS_PER_DAY)[0]
        ok(read(text) == (ParseError(OUT_OF_RANGE) if not MIN_YEAR <= y <= MAX_YEAR else t),
           f"read({text!r}): the reader refuses a year chrono cannot hold")
    ok(write(I64_MAX, 0) == "+292277026596-12-04T15:30:07Z", f"write(i64::MAX, 0) = {write(I64_MAX, 0)!r}")
    ok(write(I64_MIN, 0) == "-292277022657-01-27T08:29:52Z", f"write(i64::MIN, 0) = {write(I64_MIN, 0)!r}")
    ok(write(-62_167_219_200, 0) == "0000-01-01T00:00:00Z" and write(-62_167_219_201, 0) == "-0001-12-31T23:59:59Z",
       "the year 0 and the sign from -1")
    ok(write(253_402_300_800, 0) == "+10000-01-01T00:00:00Z", "the sign from 10000")
    ok(f"{12345:+05d}" == "+12345" and f"{-1:+05d}" == "-0001" and f"{10000:+05d}" == "+10000",
       "Python's `+05d` is Rust's `{:+05}`")
    for off, want in ((0, "+00:00"), (29, "+00:00"), (30, "+00:01"), (-30, "-00:01"), (-29, "-00:00"),
                      (86399, "+24:00"), (-86399, "-24:00"), (36000, "+10:00"), (-36000, "-10:00"), (5400, "+01:30")):
        ok(_offset_text(off, False) == want, f"OffsetFormat({off}) = {_offset_text(off, False)!r}, {want!r}")
    ok(_offset_text(0, True) == "Z" and _offset_text(29, True) == "+00:00", "allow_zulu only for exactly 0")
    ok(raises(ValueError, write_rfc3339, 0, 0, 86400) and raises(ValueError, write_rfc3339, 0, 0, 0, "Auto"),
       "write_rfc3339 refuses an offset east_opt refuses and an unknown SecondsFormat")

    # ── (5) the site tables, in themselves ──
    problems = _table_problems()
    ok(not problems, f"the site tables: {problems}")
    counts = _meaning_counts(m for _, _, _, m, _, _ in CHRONO_SITES)
    ok(len(CHRONO_SITES) == 33 and counts == {"import": 18, "clock": 4, "method": 11, "other": 0},
       f"CHRONO_SITES: {len(CHRONO_SITES)} sites, {counts}")
    ok([(m, ln) for n_, m, ln, mean, *_ in CHRONO_SITES if mean == "clock"] ==
       [("mood/types", 289), ("mood/types", 301), ("mood/types", 354), ("mood/types", 415)],
       "ADR 014's four Utc::now() sites")
    ok([r[:3] for r in DATETIME_OPS] == [("-", "belief", 192), ("-", "belief", 200), ("-", "mood/types", 328),
                                         ("-", "rhythm", 232)]
       and {(r[6], r[7]) for r in DATETIME_OPS} == {(_SUB, "sub")},
       "ADR 014's four Subs (Time 4): chrono's by-value Sub, modelled by sub")
    ok(_missing_models("sub, TimeDelta.num_microseconds") == [] and
       _missing_models("sub, TimeDelta.num_weeks, subtract, SPEC_SHA256") == ["TimeDelta.num_weeks", "subtract",
                                                                              "SPEC_SHA256"],
       "_missing_models: a model names functions of this file")
    # the table checks catch what they are for, on mutated tables
    op0, rhythm_ms = DATETIME_OPS[0], ("num_milliseconds", "rhythm", 232)
    for want, sites_, ops_ in (
            ("no function subtract", CHRONO_SITES, ((op0[:7] + ("subtract",) + op0[8:]),) + DATETIME_OPS[1:]),
            ("not DATETIME_OP_IMPLS'", CHRONO_SITES, ((("+",) + op0[1:]),) + DATETIME_OPS[1:]),
            ("no function TimeDelta.num_weeks", tuple(r[:4] + ("sub, TimeDelta.num_weeks",) + r[5:]
                                                      if r[:3] == rhythm_ms else r for r in CHRONO_SITES), ()),
            ("exactly one DATETIME_OPS row names it, not []", CHRONO_SITES, DATETIME_OPS[:3]),
            ("exactly one DATETIME_OPS row names it, not [('-', 'belief', 192), ('-', 'belief', 192)]", CHRONO_SITES,
             (op0,) + DATETIME_OPS),
            ("which is no CHRONO_SITES row", CHRONO_SITES, ((op0[:8] + ((("num_milliseconds", 193),),) + op0[9:]),)
             + DATETIME_OPS[1:]),
            ("nothing reads the result", CHRONO_SITES, ((op0[:8] + ((),) + op0[9:]),) + DATETIME_OPS[1:]),
            ("field of the fn's struct", CHRONO_SITES, ((op0[:5] + ("self.epoch",) + op0[6:]),) + DATETIME_OPS[1:]),
            ("a `|` in a Markdown cell", CHRONO_SITES, ((op0[:9] + ("a || b",)),) + DATETIME_OPS[1:])):
        got = _table_problems(sites_, ops_)
        ok(any(want in p for p in got), f"_table_problems on a mutated table: {want!r} not in {got}")
    # apply_decay's fallback (mood/types.rs:329–332): num_microseconds is None past ±i64::MAX microseconds (about
    # 292,277 years), which two chrono times reach; num_milliseconds always answers
    base = (MIN_SECS, 0)
    edge = sub((MIN_SECS + 9_223_372_036_854, 775_807_000), base)
    past = sub((MIN_SECS + 9_223_372_036_854, 775_808_000), base)
    ok(edge.num_microseconds() == I64_MAX and past.num_microseconds() is None
       and past.num_milliseconds() == 9_223_372_036_854_775, "apply_decay's fallback at i64::MAX microseconds")
    last = (MAX_SECS, 999_999_999)
    whole = sub(last, base)
    ok(in_chrono(last) and whole.num_microseconds() is None and -whole == sub(base, last)
       and whole.num_milliseconds() == (MAX_SECS - MIN_SECS) * 1000 + 999,
       "apply_decay's fallback is live within chrono's range")
    ok(_tdiv(I64_MAX, 1_000_000 * 31_556_952) == 292_277, "about 292,277 years (Gregorian years of 365.2425 days)")
    # --sites' import guard: any failure to import rustsrc.py is HostFailure, its message one line
    for how, kind in (("broken", "SyntaxError"), ("exits", "SystemExit"), ("lines", "ImportError")):
        got, text = _import_probe(how)
        ok(got is HostFailure and f"({kind}: " in text and "\n" not in text,
           f"--sites' import guard, a rustsrc.py that {how} at import: {got}, {text!r}")
    ok(_import_probe("answer") == ("imported", "rustsrc, spec_facts"), "--sites' import guard passes modules through")
    ok(selah_unescape(r"\s\t\n\r\\\x7F\x00a") == " \t\n\r\\\x7f\x00a", "selah's token escapes")
    ok(raises(ValueError, selah_unescape, r"\q") and raises(ValueError, selah_unescape, "a b"),
       "selah_unescape refuses an unknown escape and a raw space")
    # utc refuses a leap second the model does not represent (chrono builds it), and builds the whole-minute one
    why = refusal(utc, 2014, 7, 24, 12, 34, 59, 1_500_000_000, 3650)
    ok(why is not None and "a leap second whose UTC second is not 59" in why,
       f"utc: a leap second at an offset that is not whole minutes is refused by its own rule: {why}")
    ok(utc(2014, 7, 24, 12, 34, 59, 1_500_000_000, 3600) == (utc(2014, 7, 24, 11, 34, 59)[0], 1_500_000_000),
       "utc: a leap second at a whole-minute offset")
    # the command line's defaults: this checkout and selah beside it, never the current directory
    ok(_args([]) == _args(["--self-test"]) == ("--self-test", None), "the self-test is the default")
    ok(_args(["--sites"]) == ("--sites", str(ROOT)) and _args(["--xcheck"]) == ("--xcheck", str(ROOT.parent / "selah")),
       f"--sites defaults to {_args(['--sites'])}, --xcheck to {_args(['--xcheck'])}")
    ok(_args(["--sites", "r"]) == ("--sites", "r") and _args(["--xcheck", "s"]) == ("--xcheck", "s"), "given roots")
    ok(_args(["--sites", "a", "b"]) is None and _args(["--self-test", "x"]) is None and _args(["-x"]) is None,
       "usage errors")
    # --xcheck's contract (M0 part 3a), on a synthetic selah: a differing row returns 0 and is counted, a row it cannot
    # model is a Refusal, and no git checkout, no tag, a branch named as the tag, or another file than the pinned one
    # is "unverified" (0). Its git runs in _git_env(), whatever the caller's environment holds.
    import contextlib
    import io
    import tempfile
    head = "# format 1 · module rfc3339\n# rows: 2\n"
    good = (head + 'DateTime::to_json\tA\ti:0 i:0\ts:"1970-01-01T00:00:00Z"\t\n'
            'DateTime::to_json\tA\ti:1 i:0\ts:"1970-01-01T00:00:01Z"\t\n')
    with tempfile.TemporaryDirectory(prefix="rfc3339_ref-") as tmp:
        sel = pathlib.Path(tmp) / "selah"
        gold = sel / SELAH_GOLDEN
        gold.parent.mkdir(parents=True)

        def git(*cmd):
            subprocess.run(["git", "-C", str(sel), "-c", "user.name=t", "-c", "user.email=t@localhost", "-c",
                            "commit.gpgsign=false", "-c", "tag.gpgsign=false", "-c", "core.hooksPath=" + os.devnull]
                           + list(cmd), check=True, capture_output=True, timeout=60, env=_git_env())

        def run(text, pin=None):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                rc = xcheck(sel, hashlib.sha256(text.encode("utf-8")).hexdigest() if pin is None else pin)
            return rc, out.getvalue()

        rc, out = run(good)
        ok(rc == 0 and "unverified (selah not checked out" in out, f"--xcheck: no git checkout: {out!r}")
        try:
            gold.write_text(good, encoding="utf-8")
            git("init", "-q")
            git("add", "-A")
            git("commit", "-q", "--no-verify", "-m", "x")
            rc, out = run(good)
            ok(rc == 0 and "unverified (selah at" in out, f"--xcheck: no tag: {out!r}")
            git("branch", SELAH_TAG)
            rc, out = run(good)
            ok(rc == 0 and "unverified (selah at" in out, f"--xcheck: a branch named as the tag: {out!r}")
            git("tag", SELAH_TAG)
            rc, out = run(good)
            ok(rc == 0 and "selah's 2 rows: 2 agree, 0 differ" in out, f"--xcheck: agreeing rows: {out!r}")
            rc, out = run(good, pin="0" * 64)
            ok(rc == 0 and "unverified (selah's" in out and "the tag moved?" in out, f"--xcheck: another file: {out!r}")
            differ = good.replace('00:00:01Z"', '00:00:02Z"')
            gold.write_text(differ, encoding="utf-8")
            git("commit", "-q", "--no-verify", "-am", "y")
            git("tag", "-f", SELAH_TAG)
            rc, out = run(differ)
            ok(rc == 0 and "DIFFERS" in out and "selah's 2 rows: 1 agree, 1 differ" in out,
               f"--xcheck: a differing row is counted, not gated: {out!r}")
            odd = good.replace("DateTime::to_json\tA\ti:1", "DateTime::to_rfc2822\tA\ti:1")
            gold.write_text(odd, encoding="utf-8")
            git("commit", "-q", "--no-verify", "-am", "z")
            git("tag", "-f", SELAH_TAG)
            try:
                run(odd)
                ok(False, "--xcheck: a row it cannot model is refused")
            except Refusal:
                ok(True, "")
            bad_rows = good.replace("# rows: 2", "# rows: x")
            gold.write_text(bad_rows, encoding="utf-8")
            git("commit", "-q", "--no-verify", "-am", "w")
            git("tag", "-f", SELAH_TAG)
            try:
                run(bad_rows)
                ok(False, "--xcheck: a malformed '# rows:' is refused")
            except Refusal:
                ok(True, "")
        except (OSError, subprocess.SubprocessError) as exc:
            ok(False, f"--xcheck's self-test needs git: {type(exc).__name__}: {exc}")
    return n


def _kind(f):
    """The kind of the ParseError f() raises (None when it returns)."""
    try:
        f()
    except ParseError as exc:
        return exc.kind
    return None


def _import_probe(how):
    """_import_spec_readers() with rustsrc and spec_facts replaced by stand-ins: a SyntaxError at import ('broken', as
    while rustsrc.py is being edited), spec_facts.py ending the process at import ('exits'), an ImportError whose text
    spans lines ('lines'), or modules that import ('answer'). Returns (the class of what was raised, its text), or
    ('imported', the modules' names); sys.modules and sys.meta_path are restored (gen_ucd.py's _spec_probe)."""
    import types
    names = ("rustsrc", "spec_facts")
    saved = {k: sys.modules.pop(k, None) for k in names}

    class Fails:
        @staticmethod
        def find_spec(name, path=None, target=None):
            if name not in names:
                return None
            if how == "broken":
                raise SyntaxError("unterminated string literal (detected at line 1) (rustsrc.py, line 1) (the "
                                  "self-test's stand-in)")
            if how == "exits":
                raise SystemExit("BHAVA_SPEC='x': expected unset or 'check' (the self-test's stand-in)")
            raise ImportError("the self-test's stand-in:\n  its text\n  spans lines")

    if how == "answer":
        sys.modules.update(rustsrc=types.ModuleType("rustsrc"), spec_facts=types.ModuleType("spec_facts"))
    else:
        sys.meta_path.insert(0, Fails)
    try:
        return "imported", ", ".join(m.__name__ for m in _import_spec_readers())
    except (HostFailure, SystemExit, SyntaxError, ImportError) as exc:
        return type(exc), str(exc)
    finally:
        if Fails in sys.meta_path:
            sys.meta_path.remove(Fails)
        for k in names:
            sys.modules.pop(k, None)
            if saved[k] is not None:
                sys.modules[k] = saved[k]


def _args(args):
    """(mode, argument) of the command line's arguments, or None for a usage error. `--sites` defaults to this
    checkout (ROOT, as text_ref.py's `--sites`), `--xcheck` to selah beside it: never the current directory."""
    if not args or args == ["--self-test"]:
        return "--self-test", None
    if args[0] in ("--sites", "--xcheck") and len(args) <= 2:
        default = ROOT if args[0] == "--sites" else ROOT.parent / "selah"
        return args[0], args[1] if len(args) == 2 else str(default)
    return None


def main(argv):
    parsed = _args(argv[1:])
    if parsed is None:
        print(USAGE, file=sys.stderr)
        return 2
    mode, arg = parsed
    try:
        checks = self_test()
    except (AssertionError, ValueError) as exc:
        print(f"rfc3339_ref: self-test FAILED: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    if mode == "--self-test":
        print(f"rfc3339_ref: self-test passes ({checks} checks)")
        return 0
    try:
        if mode == "--sites":
            return sites(arg)
        return xcheck(arg)
    except Refusal as exc:
        print(f"rfc3339_ref: {exc}", file=sys.stderr)
        return 1
    except HostFailure as exc:
        print(f"rfc3339_ref: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
