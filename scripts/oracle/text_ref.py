#!/usr/bin/env python3
"""Rust 1.100's text semantics as bhava 2.1.0's library code uses them: the second model beside gen_ucd.py (ADR 014
Text 3–5; port plan §5 step 5).

    python3 -I -B scripts/oracle/text_ref.py                  # the self-test, one process (also --self-test)
    python3 -I -B scripts/oracle/text_ref.py --full           # the self-test with its sweeps exhaustive (a pool)
    python3 -I -B scripts/oracle/text_ref.py --sites [root]   # the spec's text and format sites against the tables
    python3 -I -B scripts/oracle/text_ref.py --agree [root]   # gen_ucd.py's tables against this model's, every scalar

`root` is the repo root (`.` from the repo; the default is this file's tree). Nothing here compiles or runs Rust
(ADR 008): the tooling is the Python standard library. The semantics were transcribed from Rust 1.100.0's library
text (rust-lang/rust tag `1.100.0`, `library/`, read as text), each rule as written, fast paths included, and each
function's docstring cites its source lines (paths below `library/`). The Unicode data is Unicode 18.0.0, Rust 1.100's
version (`core/src/unicode/unicode_data.rs:148`), from the committed extracts in scripts/oracle/ucd/ (its README).
Python's `unicodedata` (16.0.0 on the build host) is never read.

**Two models, not one** (ADR 014 Text 5). gen_ucd.py builds the extracts' tables (src/ucd.cyr held them up to 3.1.3);
this file reads the same extracts with a reader of its own, written differently and never from gen_ucd.py (only
`--agree` imports it, after this model's tables are built): one Python set per property and one dict for the lowercase
mapping, built straight from the data lines. `--agree` compares the two over every scalar value (below), and M1b's
gen.py draws golden rows from this one.

**The UCD reader.** Each section extract (White_Space, Alphabetic, Cased, Case_Ignorable, Nd, Nl, No) is read line by
line: `#` comments, blank lines, and data lines `XXXX[..YYYY] ; <Prop> # …`, nothing else. The reader requires the
source header's first line, the provenance naming the section, the source URL and its sha256 (SOURCES), ascending
ranges that do not overlap, each range's `[n]` comment equal to its size, one `# Total code points: N` line equal to
the set's size, and the frozen counts (SECTIONS: data lines and code points). SpecialCasing-18.0.0.txt is the whole
source file, held to its sha256, 294 lines and 120 data rows (104 unconditional, 16 conditional);
UnicodeDataLower-18.0.0.txt is a 14-line header and 1,508 rows of 15 fields with field 13 set, in ascending order. Any
other shape raises UcdError.
- **The lowercase mapping** is Rust's table generator's rule (src/tools/unicode-table-generator/src/main.rs, read as
  text): UnicodeData's field 13 where it is not the code point itself (main.rs:175–179), then every SpecialCasing row
  without conditions (:211–220) whose lowercase is not the code point itself (`to_mapping`, :120–131: a row mapping a
  code point to itself is skipped, so it never overrides field 13); else the code point. In 18.0.0 the unconditional
  rows differ from field 13 (or, without one, the code point) at U+0130 alone (`0069 0307`; field 13 `0069`), and
  lower_map() refuses other data (UcdError) as gen_ucd.load() does; the self-test holds that too, and that U+0130 is
  the only multi-code-point unconditional lowercase. The conditional rows (Final_Sigma; lt, tr, az) are not Rust's:
  the generator skips them (main.rs:212–215), `char::to_lowercase` takes none, and `str::to_lowercase` hard-codes
  Final_Sigma, the only one with no language tag (alloc/src/str.rs:450–452).
- **Cased.** Rust 1.100's `is_cased` is `Lowercase || Uppercase || Lt` (core/src/char/methods.rs:829–835). The Cased
  section is that union by its own derivation (its header: "D135 … the Lowercase or Uppercase property or … a
  General_Category value of Titlecase_Letter"); the self-test holds its size outside ASCII to the sum of Rust 1.100's
  three table counts, 2,714 + 2,000 + 31 (core/src/unicode/unicode_data.rs:8, :11, :9).

**The models** (Python str in, str / list / bool out; a char is a one-code-point str or an int, a scalar value):
- predicates `is_alphabetic`, `is_numeric` (general category N: Nd, Nl, No), `is_alphanumeric`, `is_whitespace`,
  `is_cased`, `is_case_ignorable`: each with its fast path (`'a'..='z' | 'A'..='Z'`, `'\\0'..='\\u{A9}' => false`, …),
  then the extract's set;
- lowercase: `to_lower(c)` (conversions::to_lower: 1 to 3 code points), `char_to_lowercase(c)` (no context: Σ → σ),
  `str_to_lowercase(s)` (convert_while_ascii's prefix, then each char, with map_uppercase_sigma's Final_Sigma over the
  whole original text: `skip_while(is_case_ignorable)` then `is_cased`, before the Σ reversed and after it);
- decoding: `chars`, `chars_count`, `char_indices` (byte offsets), `len_utf8`, `encode_utf8`, `str_len` (bytes);
- whitespace and lines: `split_whitespace`, `trim`, `trim_start`, `trim_end`, `lines` (split_inclusive('\\n'), then
  strip one '\\n', then one '\\r');
- patterns: `trim_matches`, `trim_start_matches`, `trim_end_matches` (a char pattern), `contains`, `starts_with`,
  `ends_with`, `strip_prefix`, `strip_suffix`, `split`, `split_inclusive`, `rsplit_once`, `match_indices` (any
  pattern); `eq_ignore_ascii_case`;
- number text: `fixed(x, prec)`, Rust's `{:.prec}` of an f32 or f64 (to_exact_fixed_str and dragon's format_exact,
  transcribed with Python integers as the bignums): the exact value rounded to prec decimals, half to even; `-` before
  every negative value, −0.0 and a negative value that rounds to zero included; `NaN` for every NaN, `inf`, `-inf`; no
  point at 0 decimals. `display(x, width)`, Rust's `{}` of an f32 (width 32) or f64 (64) (to_shortest_str and dragon's
  format_shortest, transcribed the same way): the shortest digits that read back to x at its own width, the closest of
  that length, an exact tie to the larger; never an exponent ('1' for 1.0, '0.1', '100000000000000000000' for 1e20,
  '0.0000001' for 1e-7); `-` before every negative value ('-0' for −0.0); `NaN`, `inf`, `-inf`. `pad_int(n, width)`,
  Rust's `{:0width}` of an integer (pad_integral: the sign, then zeros); `int_display(n)`, its `{}` (the sign and the
  digits);
- UTF-8 (ADR 014 Text 3): `utf8_next(b, i)`, one step of Utf8Chunks (the decoder `_bhv_utf8_next` will be: a valid
  sequence's code point and length, or −1 and the length of its maximal subpart, Unicode §3.9's "U+FFFD substitution of
  maximal subparts"); `utf8_chunks`, `from_utf8_lossy` (String::from_utf8_lossy); `utf8_error` (run_utf8_validation's
  Utf8Error: valid_up_to and error_len, None for a sequence cut short by the end) and `from_utf8` (str::from_utf8).

A **pattern** is a one-code-point str (Rust's `char`; its `&str` pattern gives the same answers here), a str of any
other length (`&str`, the empty one included, which matches at every char boundary), a tuple, list or set of
one-code-point strs (`[char; N]`, `&[char]`), or a callable taking a one-code-point str and returning a bool
(`FnMut(char) -> bool`). Char patterns run MultiCharEqSearcher's steps (core/src/str/pattern.rs:669–727) over a shared
double-ended CharIndices; `&str` patterns run StrSearcher's matches, forward (leftmost, non-overlapping) or backward
(rightmost), never both on one searcher (no modelled method mixes them).

**What it refuses** (ValueError, naming what): a str holding a surrogate (a Rust str holds scalar values only); a char
that is not one scalar value; a pattern of another type, a predicate returning a non-bool, a `&str` pattern given to
`trim_matches`, `trim_start_matches` or `trim_end_matches` (Rust's trim_matches takes no `&str`, and 2.1.0 trims with
predicates only); `fixed` and `display` on a non-float, a width other than 32 or 64, or a value that is not a binary32
at width 32, and `fixed` on a precision outside Rust's u16 (0–65535); `pad_int` and `int_display` on a non-integer or
one outside i128..=u128, and `pad_int` on a width outside u16; `utf8_next` past the end; `utf8_error`'s alignment
outside 0..7; `prop` of another property. The UCD reader raises UcdError on any shape above that it does not model.

**Not in the downloaded library text**, so transcribed from what the downloaded text states of it (each noted where
used): `u8::eq_ignore_ascii_case` (core/src/num/mod.rs; core/src/slice/ascii.rs:58–61's doc: `to_ascii_lowercase(a)
== to_ascii_lowercase(b)`, as char's is, methods.rs:1962–1968, :1991–1993) and `classify` (core/src/num/f32.rs,
f64.rs; decoder.rs:72 branches on it: IEEE 754's categories by the exponent field). FloatExt::integer_decode is
core/src/num/imp/traits.rs:175–187, fetched from the same tag beside the files above (its copy of flt2dec/mod.rs is
theirs, byte for byte). Grisu's `format_exact_opt` (grisu.rs:473) is not transcribed: it returns dragon's digits or
None (possibly_round, grisu.rs:650–759, rounds only when every value inside its error bound rounds alike, so an exact
tie always falls back), and dragon's format_exact (dragon.rs:296–423), the fallback, is the model; its scaling
estimate is estimate_scaling_factor (estimator.rs:8–14), whose contract the self-test probes (below). Grisu's
`format_shortest_opt` (grisu.rs:167–451) is not transcribed either: it "returns `None` when it would return an inexact
representation otherwise" (:164–166), and format_shortest (:456–468) then runs dragon's format_shortest (dragon.rs:
136–293), the model. Its answer is dragon's: it takes the length from (minus1, plus1), its approximations widened by
a unit on each side (:207–229), the shortest there by Theorem 6.2 (:245–252), so no shorter text lies in the true
interval; of that length it keeps the candidate closest to v + 1 unit (:370–431) and gives up unless the same one is
closest to v − 1 unit (:433–443), which every exact tie fails (v midway: the two approximations straddle it); and it
gives up unless that candidate lies in the safe region (minus0, plus0), inside the true interval (:445–449), so a text
on a bound, where only dragon reads `inclusive` (dragon.rs:159–160), falls back too.

**The site tables** (the pattern of libm_model.py's SITES_TEXT). TEXT_SITES is every site of the recorded facts
rustsrc.text_method_sites() (31) and rustsrc.str_pattern_sites() (48), each classified by hand from rust-old/src's text
when the table was written: the receiver (`str`, `String` through Deref, `char`; not text: `Iterator`, `slice`, `Vec`,
`Range`), and for a text site the model that covers it. `--sites` holds those facts to TEXT_SITES exactly: a site added,
removed or moved (another line) is a difference, and so is a text site whose model is not a function here, and a
non-text site with a model. FORMAT_SITES is every placeholder of rustsrc.format_placeholders() (74: `{}` ×63, `{:.0}`
×2, `{:.1}` ×5, `{:.2}` ×1, `{:02}` ×2, `{:?}` ×1), in its order, each with the argument the fact resolves, the
argument's Rust type read by hand off rust-old/src and its model: `fixed` (`{:.N}` of an f32 or f64), `pad_int` (`{:0W}`
of an integer), `display` (`{}` of an f32 or f64), `int_display` (`{}` of an integer), `text` (`{}` of a `&str` or
`String`: the bytes pass through), `Display:<Type>` (`{}` of a type with a Display of its own, not modelled here:
DISPLAY_TYPES names its impl and the Cyrius file that ports it), or `-` (the `{:?}` of macros.rs:23, never reached).
`--sites` holds the fact to the table exactly, in order: a placeholder added, removed, moved (another line), reordered
or with another argument is a difference; so is a row whose model does not fit its spec and type, a numeric model that
is not a function here, a `Display:<Type>` without its DISPLAY_TYPES row, format_spec_sites() (11: the placeholders with
a spec) other than the table's rows with a spec, and the f32 and integer `{}` rows (4 and 7) other than rustsrc's
reviewed record SPEC_FACTS['format_numeric_displays']. It reads the spec only through the facts (spec_facts.txt, D17),
so it runs without rust-old/. A scan cannot re-read a receiver's or an argument's type, so under BHAVA_SPEC=check, while
rust-old/ exists, the facts are read afresh (each required to equal its record) and rust-old/src is held to SPEC_SHA256
(libm_model.py's digest: both tables were read off that text, bhava 2.1.0's), behind spec_facts.need_text. Its last line
is `text_ref --sites: <n> text sites (<t> on text), <m> format placeholders (<k> numeric), as frozen; 0 differences` (n
and m the facts' counts, t those the table puts on text, k those it gives a numeric model) and exit 0, or, with any
difference (each printed as a MISMATCH line first), `… not as frozen; <d> differences` and exit 1; rustsrc.py or
spec_facts.py failing to import (any exception, a SyntaxError mid-edit included) is one line and exit 2.

**--agree** (ADR 014 Text 5; P5's Python half) builds this model's own tables first, from <root>'s
scripts/oracle/ucd/ (both models then read the same extracts), and only then imports gen_ucd.py and calls its
`load(root)`; this model's tables never come from it, and nothing else here imports it. At every scalar value
(0..=0x10FFFF but the surrogates: 1,112,064) it compares the six predicates, this model's functions against
gen_ucd's `has` under Rust 1.100's fast paths (FAST_PATHS, the same rules stated a second time, as data), and
`char_to_lowercase` against gen_ucd's `lower_of` (the whole table, ASCII and Latin-1 included, against this model's
fast paths). Any difference is a difference: the first AGREE_SHOWN are printed as MISMATCH lines, then the count of
the rest. It runs in one process (about 12 s of CPU on the build host). Its last line is `text_ref --agree: gen_ucd and
text_ref agree on <n> scalar values (6 predicates and the lowercase); <d> differences` (n the scalar values where all
seven answers agree, every one when d is 0) and exit 0 when d is 0, else 1. Either reader refusing its extracts, or
gen_ucd's spec fact (the MSRV) unreadable, is exit 1; gen_ucd.py failing to import, or gen_ucd's HostFailure
(rustsrc.py does not import, whatever the exception), is one line and exit 2.

**The self-test** (the default mode, also `--self-test`; `--full` the same checks with the sweeps exhaustive):
- the reader's counts and checks above, and what Rust takes of SpecialCasing (U+0130 the only multi-code-point
  unconditional lowercase, Final_Sigma the only language-free condition, the unconditional rows equal to field 13 or
  identity but U+0130's, every mapping in planes 0 and 1); the generator's rule (_lower_rule) on hand-made rows (an
  unconditional row mapping a code point to itself leaves field 13 standing), and lower_map()'s refusal of such a row;
- Rust 1.100's own table facts: the counts and ranges in unicode_data.rs:2–15's header, and white_space::lookup's 19
  non-ASCII code points (unicode_data.rs:921–944, decoded by hand), against the extracts;
- every fast path against the tables over its whole range (0..=0xFF, exhaustively), and ADR 014 Text 3's ASCII facts;
- Rust 1.100's doc examples for each method, read off the library text; ADR 014's lowercase cases (U+0130, "ΑΣ", a
  lone Σ, Σ inside a word, Σ then case-ignorables then the end, U+02B0, which is both Cased and Case_Ignorable, before
  and after Σ, context chars of 1 to 4 bytes); str_to_lowercase against char_to_lowercase on seeded strings;
- flt2dec's decode on hand-picked values (every subnormal decodes as one, whatever its fraction's size, and
  inclusive, whatever its parity; the minimum normal and the powers of two by the minimum normal's branch; an odd
  normal mantissa exclusive) and estimate_max_buf_len on subnormals (827 for f64, 133 for f32); Rust's scaling estimate
  strictly inside its contract at every power of ten an f64 (10^0..10^22) or f32 (10^0..10^10) holds exactly, and an
  estimate at its upper bound refused, the error naming it;
- `fixed` against an independent fractions.Fraction rounding and Python's `%.*f` on 4,810 seeded f32 and f64 values
  (ties, near-ties, subnormals, huge values, decade edges, both signs) at every precision 0..30, at width 64 too for
  the f32 values, and with every other scaling estimate strictly inside dragon.rs:307's contract (its upper bound,
  which Rust's estimator never produces, gives a first digit of 10); `pad_int` against Python's sign-aware `0Nd`, and
  `int_display` against Python's str and pad_int at widths 0 and 1;
- `display` on hand-picked values (ADR 014 Text 4's layouts, the ends of both formats, f32 texts at widths 32 and 64,
  exact ties, 1e23) and against an independent method (_display_by_search): the shortest `'%.{p}e' % |x|` text
  (Python's correctly rounded printf) that reads back to x, through float() at width 64 and struct's '<f' at width 32
  (_read_dec: where the binary64 of a text lands exactly on a binary32 midpoint and the text does not, the double
  rounding is resolved by the text's side, held on hand cases), with the other neighbour of |x| at that length tried
  too (the closer when both read back, an exact tie to the larger), the length found by bisection (a length that
  holds a text that reads back holds one at every longer length). The values: per width, every special (±0, ±∞,
  NaNs), every power of two and of ten in range with its two neighbours, and the subnormal and normal ends, both signs
  of each (16,374 at width 64, 2,156 at width 32), each also with Rust's scaling estimate inside dragon.rs:162's
  contract and every other estimate inside it giving the same text; then 4,000 seeded draws per width (uniform bit
  patterns, short decimals, the binades where exact ties fall, the lowest and highest binades; 169 exact ties), the
  first of --full's 2,000,000 (40 blocks of 50,000; 78,207 exact ties); and the specials, powers, ends and the
  default draws (26,518 finite values) against rustsrc.display_float, a second model sharing no code (MPFR read-back
  of the shortest candidates; it writes src/constants.cyr's decimals);
- UTF-8 against Python's codec ('strict', with its error's start, length and "unexpected end of data", and 'replace'),
  each sequence through Utf8Chunks and through utf8_next's step alone, from_utf8 on every valid one, and from 16 bytes
  on the validator's answer at every alignment; encode_utf8, len_utf8, utf8_next and the reverse decoder against
  Python's encoder over scalar values. The default: every 1- and 2-byte sequence (65,792); of the 3-byte ones, every
  one whose first two bytes open a 3- or 4-byte sequence (1,216 pairs × 256 = 311,296) and two seeded third bytes
  after every other pair (128,640); the first 32,000 of --full's seeded draws (24,000 of 4 to 8 bytes, 8,000 of 16 to
  64 mostly ASCII bytes); 38,228 scalar values (SCALAR_SAMPLE: every one below U+0840, the 64 beside each other edge
  of len_utf8 and of the surrogates, every 31st of the rest). `--full`: every 1-, 2- and 3-byte sequence
  (16,843,008), 256,000 seeded draws (192,000 of 4 to 8 bytes and 64,000 of 16 to 64 mostly ASCII bytes), every
  scalar value (1,112,064);
- the site tables' own consistency (`--sites` holds them to the facts), their receivers' tally, frozen (str 35,
  String 5, char 4; Iterator 24, slice 6, Vec 4, Range 1), and FORMAT_SITES' models' (text 34, Display 18, fixed 8,
  int_display 7, display 4, pad_int 2, `-` 1), and its argument types' (String 20, &str 14, f32 12, usize 6, …: the
  numeric rows f32 fixed 8, f32 display 4, usize int_display 6, i8 int_display 1, u8 pad_int 2), each display row's
  model called at its type's width (FLOAT_WIDTH); `--full`'s pool size.
The default runs in this process alone: about 14 s of CPU on the build host (806,576 checks; 5 s of it the
display_float comparison). `--full` (22,433,692 checks: 271 s of CPU, 39 s on 8 workers of the build host's 16
CPUs) runs in a fork pool of min(POOL_CAP = 8, half the CPUs this process may run on) workers, the CPUs counted by
os.process_cpu_count() (its affinity mask, so `taskset` bounds it; on Python before 3.13 sched_getaffinity, else
cpu_count), or serially below 2 workers or without fork, with the same checks and results. A failure prints the
first mismatch and exits 1; else a line on what the sweeps covered, then `text_ref: self-test passes (N checks)`, or
with --full `text_ref: full self-test passes (N checks)`.

Exit codes: 0 the self-test passed, the sites are as frozen, or the models agree; 1 a failed self-test, a difference,
extracts refused (--agree), or facts that cannot be read (a missing record entry, a spec that differs from its record
under BHAVA_SPEC=check, no spec under BHAVA_SPEC=check); 2 a usage error, rustsrc.py or spec_facts.py not importing
(--sites), or gen_ucd.py not importing or its HostFailure (--agree).

Interface (for the integration check, M1b's gen.py and the RFC 3339 model):

    UNICODE_VERSION                (18, 0, 0)
    UcdError                       the reader's refusal of an extract
    SECTIONS, SOURCES              the extracts: property → (file, section, data token, data lines, code points,
                                   source path); source path → sha256
    prop(name) -> frozenset[int]   the code points of 'White_Space', 'Alphabetic', 'Cased', 'Case_Ignorable', 'Nd',
                                   'Nl' or 'No' (cached)
    lower_map() -> dict            {code point: tuple of 1–3 code points}, every code point whose full lowercase
                                   (context- and language-free) is not itself, by Rust's generator's rule; UcdError
                                   when SpecialCasing's unconditional rows are not those ADR 014 records
    simple_lower() -> dict         {code point: code point}, UnicodeData's field 13
    special_casing() -> list       SpecialCasing's rows: (code, lower, title, upper, condition or None, line)
    is_alphabetic(c), is_numeric(c), is_alphanumeric(c), is_whitespace(c), is_cased(c), is_case_ignorable(c) -> bool
    to_lower(c) -> tuple[int, ...]   conversions::to_lower, its '\\0' padding dropped
    char_to_lowercase(c) -> str    char::to_lowercase, collected
    str_to_lowercase(s) -> str     str::to_lowercase, Final_Sigma included
    len_utf8(c) -> int, encode_utf8(c) -> bytes
    chars(s) -> list[str], chars_count(s) -> int, char_indices(s) -> list[(int, str)], str_len(s) -> int
    split_whitespace(s) -> list[str], trim(s), trim_start(s), trim_end(s) -> str, lines(s) -> list[str]
    trim_matches(s, pat), trim_start_matches(s, pat), trim_end_matches(s, pat) -> str
    contains(s, pat), starts_with(s, pat), ends_with(s, pat) -> bool
    strip_prefix(s, pat), strip_suffix(s, pat) -> str | None
    split(s, pat), split_inclusive(s, pat) -> list[str]
    rsplit_once(s, pat) -> (str, str) | None, match_indices(s, pat) -> list[(int, str)]
    eq_ignore_ascii_case(a, b) -> bool
    fixed(x, prec, width=64) -> str   {:.prec} of a float holding an exact f32 (width 32 or 64) or f64 (64) value
                                      (a fourth argument, k0, is the self-test's alternative scaling estimate)
    display(x, width) -> str          {} of a float holding an exact f64 (width 64) or f32 (width 32) value; width is
                                      required: an f32 at 64 has other digits (a third argument, k0, is the
                                      self-test's alternative scaling estimate)
    pad_int(n, width) -> str          {:0width} of an integer
    int_display(n) -> str             {} of an integer
    utf8_next(b, i) -> (int, int)     (code point, length), or (-1, length of the maximal subpart)
    utf8_chunks(b) -> list[(str, bytes)], from_utf8_lossy(b) -> str
    utf8_error(b, align=0) -> None | (valid_up_to, error_len or None), from_utf8(b) -> str | None
    MODELS                          {name: function}: the model functions TEXT_SITES and FORMAT_SITES may name
    TEXT_SITES, FORMAT_SITES        the hand-read site tables (text); text_sites() parses the first as (method, site,
                                    receiver, model, note), format_sites() the second as (spec, site, argument, type,
                                    model, note), spec '' for `{}`
    DISPLAY_TYPES                   {type: (its Display impl, the Cyrius file that ports it)}: FORMAT_SITES' Display:<T>
    SPEC_SHA256                     the digest of rust-old/src the tables were read off (libm_model.py's)
    sites(root) -> int              `--sites`: prints the tables and the differences; 0, 1 or 2
    FAST_PATHS                      {predicate: Rust 1.100's fast path as data}, --agree's for gen_ucd's tables
    agree(root) -> int              `--agree`: prints the differences and the summary line; 0, 1 or 2
    self_test(say=None, full=False) -> int   the number of checks (say, if given, takes the sweeps' summary line;
                                   full, --full's exhaustive sweeps in a pool); raises AssertionError on a failure

Every function is deterministic; the self-test's draws come from xorshift64* generators with fixed seeds.
"""
import collections
import concurrent.futures
import fractions
import hashlib
import math
import multiprocessing
import os
import pathlib
import re
import struct
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
UCD = HERE / "ucd"
UNICODE_VERSION = (18, 0, 0)
USAGE = ("usage: python3 -I -B scripts/oracle/text_ref.py [--self-test | --full | --sites [<root>] | "
         "--agree [<root>]]")


class UcdError(Exception):
    """An extract in scripts/oracle/ucd/ that is not the shape or the counts this reader models."""


# ── the UCD extracts: a reader of its own (never gen_ucd.py's) ──

UCD_URL = "https://www.unicode.org/Public/18.0.0/ucd/"
# Each source file's sha256, as the extracts' provenance lines and scripts/oracle/ucd/README.md name them.
SOURCES = {
    "PropList.txt": "f438f532e8737bb8a2702126cdf9c4af5e357c58c7acf9d9eb2fc7c1a1d955d6",
    "DerivedCoreProperties.txt": "09c928886a178fcafd93c29e4bd59073a058e5a100b716d425cb563ab50f68c9",
    "extracted/DerivedGeneralCategory.txt": "d6b151d2d40ee9b1876d26f417980f45ffae47b6055ccf7203cb31f07a030f94",
    "SpecialCasing.txt": "8538dea57c184f1ef3783885ea79677b10f6efa06423717157e63712f14d1ad2",
    "UnicodeData.txt": "0736451de439ae7baf1425136617da495e09ee5afbe6e394374db7009ea08950",
}
# property → (file, the section's name in the provenance, the data lines' property token, data lines, code points,
# source). "Data lines" are the file's lines as listed (jantu's count of ranges), not merged.
SECTIONS = {
    "White_Space": ("WhiteSpace-18.0.0.txt", "White_Space", "White_Space", 11, 25, "PropList.txt"),
    "Alphabetic": ("Alphabetic-18.0.0.txt", "Alphabetic", "Alphabetic", 1220, 160254, "DerivedCoreProperties.txt"),
    "Cased": ("Cased-18.0.0.txt", "Cased", "Cased", 180, 4797, "DerivedCoreProperties.txt"),
    "Case_Ignorable": ("CaseIgnorable-18.0.0.txt", "Case_Ignorable", "Case_Ignorable", 524, 2890,
                       "DerivedCoreProperties.txt"),
    "Nd": ("Nd-18.0.0.txt", "General_Category=Decimal_Number", "Nd", 72, 770, "extracted/DerivedGeneralCategory.txt"),
    "Nl": ("Nl-18.0.0.txt", "General_Category=Letter_Number", "Nl", 15, 562, "extracted/DerivedGeneralCategory.txt"),
    "No": ("No-18.0.0.txt", "General_Category=Other_Number", "No", 72, 915, "extracted/DerivedGeneralCategory.txt"),
}
SPECIAL_CASING = ("SpecialCasing-18.0.0.txt", 294, 17422, 120, 104, 16)   # file, lines, bytes, rows, uncond., cond.
LOWER_ROWS = ("UnicodeDataLower-18.0.0.txt", 14, 1508)                    # file, header lines, rows
_DATA_LINE = re.compile(r"([0-9A-F]{4,6})(?:\.\.([0-9A-F]{4,6}))?[ \t]*;[ \t]*(\w+)[ \t]*#(.*)")
_TOTAL = re.compile(r"# Total code points: (\d+)")
_CACHE = {}


def _ucd_text(name):
    """(bytes, text) of an extract: UTF-8 with LF line ends, no byte-order mark, a final newline."""
    try:
        data = (UCD / name).read_bytes()
    except OSError as exc:
        raise UcdError(f"{UCD / name}: {exc}") from None
    if data.startswith(b"\xef\xbb\xbf") or b"\r" in data or not data.endswith(b"\n"):
        raise UcdError(f"{name}: not UTF-8 with LF line ends and a final newline, without a byte-order mark")
    try:
        return data, data.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise UcdError(f"{name}: not UTF-8 ({exc})") from None


def _read_section(prop_name):
    """The code points of a section extract (SECTIONS), every line read and checked (the module docstring)."""
    file, section, token, n_lines, n_cps, source = SECTIONS[prop_name]
    _, text = _ucd_text(file)
    lines = text.split("\n")[:-1]
    first = "# " + source.rsplit("/", 1)[-1][:-len(".txt")] + "-18.0.0.txt"
    if not lines or lines[0] != first:
        raise UcdError(f"{file}:1: expected {first!r}, the source's header")
    prov = " ".join(line[2:] for line in lines[9:12] if line.startswith("# "))
    want = (f"bhava's extract (scripts/oracle/ucd/README.md): the {section} section of the file above, lines ",
            f" unchanged. Source: {UCD_URL}{source} sha256 of the whole source file: {SOURCES[source]}")
    if not (prov.startswith(want[0]) and prov.endswith(want[1])):
        raise UcdError(f"{file}:10–12: the provenance does not name the {section} section of {UCD_URL}{source} and "
                       f"its sha256")
    cps = set()
    ranges = 0
    last = -1
    total = None
    for no, line in enumerate(lines, 1):
        if not line or line == "#" or line.startswith("# "):
            m = _TOTAL.fullmatch(line)
            if m:
                if total is not None or no != len(lines):
                    raise UcdError(f"{file}:{no}: the `# Total code points` line must be the last line, once")
                total = int(m.group(1))
            continue
        m = _DATA_LINE.fullmatch(line)
        if not m or m.group(3) != token:
            raise UcdError(f"{file}:{no}: not a `XXXX[..YYYY] ; {token} # …` data line: {line!r}")
        lo = int(m.group(1), 16)
        hi = int(m.group(2), 16) if m.group(2) else lo
        if not last < lo <= hi <= 0x10FFFF:
            raise UcdError(f"{file}:{no}: the range {lo:04X}..{hi:04X} does not ascend past {last:04X}")
        size = re.search(r"\[(\d+)\]", m.group(4))
        if m.group(2) and (size is None or int(size.group(1)) != hi - lo + 1):
            raise UcdError(f"{file}:{no}: the `[n]` comment is not the range's size {hi - lo + 1}")
        cps.update(range(lo, hi + 1))
        ranges += 1
        last = hi
    if total is None:
        raise UcdError(f"{file}: no `# Total code points` line")
    if (ranges, len(cps), total) != (n_lines, n_cps, n_cps):
        raise UcdError(f"{file}: {ranges} data lines and {len(cps)} code points (Total line {total}); the frozen "
                       f"counts are {n_lines} and {n_cps}")
    return frozenset(cps)


def prop(name):
    """The code points (a frozenset of ints) of one section extract: 'White_Space', 'Alphabetic', 'Cased',
    'Case_Ignorable', 'Nd', 'Nl' or 'No'. Read once, then cached."""
    if name not in SECTIONS:
        raise ValueError(f"text_ref: no extract for the property {name!r} (SECTIONS: {', '.join(SECTIONS)})")
    key = ("prop", name)
    if key not in _CACHE:
        _CACHE[key] = _read_section(name)
    return _CACHE[key]


def _n_set():
    """General category N: Nd ∪ Nl ∪ No (Rust's `unicode::N`, is_numeric's table)."""
    if "N" not in _CACHE:
        _CACHE["N"] = prop("Nd") | prop("Nl") | prop("No")
    return _CACHE["N"]


def _hexes(field, file, no, least=1):
    """The code points of a field: `least` to 3 scalar values (SpecialCasing's conditional rows map some to none)."""
    try:
        out = tuple(int(x, 16) for x in field.split())
    except ValueError:
        raise UcdError(f"{file}:{no}: {field!r} is not code points") from None
    if not least <= len(out) <= 3 or any(not 0 <= c <= 0x10FFFF or 0xD800 <= c <= 0xDFFF for c in out):
        raise UcdError(f"{file}:{no}: {field!r} is not {least} to 3 scalar values")
    return out


def special_casing():
    """SpecialCasing-18.0.0.txt's data rows, in file order: (code, lower, title, upper, condition or None, line), the
    mappings as tuples of code points. The whole file is held to its sha256, line count and byte count, every data
    line to `code; lower; title; upper; [conditions;] # comment`, and the row counts to SPECIAL_CASING."""
    if "special" in _CACHE:
        return _CACHE["special"]
    file, n_lines, n_bytes, n_rows, n_uncond, n_cond = SPECIAL_CASING
    data, text = _ucd_text(file)
    digest = hashlib.sha256(data).hexdigest()
    lines = text.split("\n")[:-1]
    if (digest, len(lines), len(data)) != (SOURCES["SpecialCasing.txt"], n_lines, n_bytes):
        raise UcdError(f"{file}: sha256 {digest}, {len(lines)} lines, {len(data)} bytes; the source's are "
                       f"{SOURCES['SpecialCasing.txt']}, {n_lines} and {n_bytes}")
    rows = []
    for no, line in enumerate(lines, 1):
        body = line.split("#", 1)[0].strip()
        if not body:
            continue
        fields = [f.strip() for f in body.split(";")]
        if fields[-1] != "" or len(fields) not in (5, 6) or "#" not in line:
            raise UcdError(f"{file}:{no}: not `code; lower; title; upper; [conditions;] # …`: {line!r}")
        code = _hexes(fields[0], file, no)
        if len(code) != 1:
            raise UcdError(f"{file}:{no}: the code field is not one code point")
        cond = fields[4] if len(fields) == 6 else None
        if cond is not None and not re.fullmatch(r"[A-Za-z_]+(?: [A-Za-z_]+)*", cond):
            raise UcdError(f"{file}:{no}: the condition list {cond!r}")
        least = 1 if cond is None else 0                     # an unconditional row maps to 1 to 3 code points
        rows.append((code[0], _hexes(fields[1], file, no, least), _hexes(fields[2], file, no, least),
                     _hexes(fields[3], file, no, least), cond, no))
    codes = [r[0] for r in rows if r[4] is None]
    if len(set(codes)) != len(codes):
        raise UcdError(f"{file}: a code point with two unconditional rows")
    uncond = len(codes)
    if (len(rows), uncond, len(rows) - uncond) != (n_rows, n_uncond, n_cond):
        raise UcdError(f"{file}: {len(rows)} rows ({uncond} unconditional); the frozen counts are {n_rows} "
                       f"({n_uncond} unconditional, {n_cond} conditional)")
    _CACHE["special"] = rows
    return rows


def simple_lower():
    """{code point: field 13} of UnicodeDataLower-18.0.0.txt: its 14-line header (the filter sentence with the row
    count, the source URL and sha256 held), then 1,508 rows of 15 fields, field 13 set, codes ascending."""
    if "simple" in _CACHE:
        return _CACHE["simple"]
    file, n_header, n_rows = LOWER_ROWS
    _, text = _ucd_text(file)
    lines = text.split("\n")[:-1]
    header = [f"# every row whose field 13 (Simple_Lowercase_Mapping) is non-empty, unchanged and in source order: "
              f"{n_rows} rows.", f"# Source: {UCD_URL}UnicodeData.txt",
              f"# sha256 of the whole source file: {SOURCES['UnicodeData.txt']}"]
    if lines[:1] != ["# UnicodeDataLower-18.0.0.txt"] or lines[9:12] != header or \
            not all(line.startswith("#") for line in lines[:n_header]):
        raise UcdError(f"{file}: its header is not the filter, URL and sha256 lines this reader holds")
    out = {}
    last = -1
    for no, line in enumerate(lines[n_header:], n_header + 1):
        fields = line.split(";")
        if len(fields) != 15 or not fields[13]:
            raise UcdError(f"{file}:{no}: not a UnicodeData row with field 13 set: {line!r}")
        code = _hexes(fields[0], file, no)
        low = _hexes(fields[13], file, no)
        if len(code) != 1 or len(low) != 1 or code[0] <= last:
            raise UcdError(f"{file}:{no}: one code point each, ascending")
        out[code[0]] = low[0]
        last = code[0]
    if len(out) != n_rows:
        raise UcdError(f"{file}: {len(out)} rows; the frozen count is {n_rows}")
    _CACHE["simple"] = out
    return out


def _lower_rule(simple, rows):
    """Rust's table generator's to_lower (src/tools/unicode-table-generator/src/main.rs, rust-lang/rust 1.100.0, read
    as text): field 13 where it is not the code point itself (main.rs:175–179), then each SpecialCasing row without
    conditions (:211–216) through `to_mapping(&[row.codepoint], &row.lowercase)` (:218–220), which is None when the
    lowercase is the code point itself (:120–131): such a row overrides nothing, so field 13 stands. simple is
    {code: field 13}, rows special_casing()'s; returns {code: (1 to 3 code points)}, no entry mapping to itself."""
    full = {c: (m,) for c, m in simple.items() if m != c}
    for code, low, _, _, cond, _ in rows:
        if cond is None and low != (code,):
            full[code] = low
    return full


def lower_map():
    """{code point: (1 to 3 code points)} for every code point whose full lowercase is not itself, by Rust's rule
    (_lower_rule: field 13, then each unconditional SpecialCasing row that does not map the code point to itself;
    Rust's LOWERCASE_LUT is that data, encoded). Raises UcdError unless the unconditional rows differ from field 13
    (or, without one, the code point) at U+0130 → 0069 0307 alone, ADR 014 Text 2's fact (gen_ucd.load refuses the
    same), so a model on other data is refused when it is built. Cached."""
    if "lower" not in _CACHE:
        simple = simple_lower()
        rows = special_casing()
        differ = {code: low for code, low, _, _, cond, _ in rows
                  if cond is None and low != (simple.get(code, code),)}
        if differ != {0x130: (0x69, 0x307)}:
            shown = ", ".join(f"U+{c:04X} → {' '.join(f'{m:04X}' for m in low)}" for c, low in sorted(differ.items()))
            raise UcdError(f"{SPECIAL_CASING[0]}: the unconditional rows that are not field 13 (or the code point) "
                           f"are {shown or 'none'}; ADR 014 Text 2 records U+0130 → 0069 0307 alone")
        _CACHE["lower"] = _lower_rule(simple, rows)
    return _CACHE["lower"]


# ── chars and their properties (core/src/char/methods.rs, core/src/unicode/unicode_data.rs) ──

def _cp(c):
    """A Rust char: a one-code-point str or an int, a Unicode scalar value (0..=0x10FFFF, no surrogate)."""
    if isinstance(c, str):
        if len(c) != 1:
            raise ValueError(f"text_ref: {c!r} is not one code point (a Rust char)")
        c = ord(c)
    elif not isinstance(c, int) or isinstance(c, bool):
        raise ValueError(f"text_ref: {c!r} is not a char (a one-code-point str or an int)")
    if not 0 <= c <= 0x10FFFF or 0xD800 <= c <= 0xDFFF:
        raise ValueError(f"text_ref: {c:#x} is not a Unicode scalar value (a Rust char)")
    return c


def _is_alphabetic(c):
    if 0x61 <= c <= 0x7A or 0x41 <= c <= 0x5A:
        return True
    if c <= 0xA9:
        return False
    return c in prop("Alphabetic")


def _is_numeric(c):
    if 0x30 <= c <= 0x39:
        return True
    if c <= 0xB1:
        return False
    return c in _n_set()


def _is_alphanumeric(c):
    if 0x61 <= c <= 0x7A or 0x41 <= c <= 0x5A or 0x30 <= c <= 0x39:
        return True
    if c <= 0xA9:
        return False
    return c in prop("Alphabetic") or c in _n_set()


def _is_whitespace(c):
    if c == 0x20 or 0x09 <= c <= 0x0D:
        return True
    if c <= 0x84:
        return False
    return c in prop("White_Space")


def _is_cased(c):
    if 0x61 <= c <= 0x7A or 0x41 <= c <= 0x5A:
        return True
    if c <= 0xA9:
        return False
    return c in prop("Cased")


def _is_case_ignorable(c):
    if c < 0x80:
        return c in (0x27, 0x2E, 0x3A, 0x5E, 0x60)
    return c in prop("Case_Ignorable")


def is_alphabetic(c):
    """char::is_alphabetic (core/src/char/methods.rs:798–804): `'a'..='z' | 'A'..='Z'` true, `'\\0'..='\\u{A9}'`
    false, else Alphabetic (unicode::Alphabetic, unicode_data.rs:243: `c >= 0xaa && lookup_slow(c)`)."""
    return _is_alphabetic(_cp(c))


def is_numeric(c):
    """char::is_numeric (methods.rs:1024–1030): `'0'..='9'` true, `'\\0'..='\\u{B1}'` false, else general category
    N, that is Nd, Nl or No (unicode::N, unicode_data.rs:802: `c >= 0xb2 && lookup_slow(c)`)."""
    return _is_numeric(_cp(c))


def is_alphanumeric(c):
    """char::is_alphanumeric (methods.rs:1054–1060): `'a'..='z' | 'A'..='Z' | '0'..='9'` true, `'\\0'..='\\u{A9}'`
    false, else `unicode::Alphabetic(self) || unicode::N(self)`."""
    return _is_alphanumeric(_cp(c))


def is_whitespace(c):
    """char::is_whitespace (methods.rs:1088–1094): `' ' | '\\x09'..='\\x0d'` true, `'\\0'..='\\u{84}'` false, else
    White_Space (unicode_data.rs:921–944's lookup, which the self-test holds to the extract)."""
    return _is_whitespace(_cp(c))


def is_cased(c):
    """char::is_cased (methods.rs:829–835): `'a'..='z' | 'A'..='Z'` true, `'\\0'..='\\u{A9}'` false, else
    `Lowercase || Uppercase || Lt`: here the Cased extract, which is that union by its derivation (D135; the module
    docstring), its size held to Rust's three table counts by the self-test."""
    return _is_cased(_cp(c))


def is_case_ignorable(c):
    """char::is_case_ignorable (methods.rs:1300–1306): an ASCII char is `'\\'' | '.' | ':' | '^' | '`'`; any other
    is Case_Ignorable (unicode_data.rs:325: `c >= 0xa8 && lookup_slow(c)`)."""
    return _is_case_ignorable(_cp(c))


def _to_lower(c):
    if c < 0xC0:
        return (c + 0x20 if 0x41 <= c <= 0x5A else c,)
    if c <= 0xFF:
        if 0xC0 <= c <= 0xDE and c != 0xD7:
            return (c + 0x20,)
        return (c,)
    return lower_map().get(c, (c,))


def to_lower(c):
    """conversions::to_lower (core/src/unicode/unicode_data.rs:1061–1079) as a tuple of 1 to 3 code points (the
    `[char; 3]` without its '\\0' padding): below U+00C0 `c.to_ascii_lowercase()` (methods.rs:1962: A–Z + 0x20); up
    to U+00FF, À..=Þ except × add 0x20 and the rest map to themselves; else `lookup(c, &LOWERCASE_LUT)` (the
    lowercase mapping, lower_map()), or the char itself."""
    return _to_lower(_cp(c))


def char_to_lowercase(c):
    """char::to_lowercase (methods.rs:1425–1427: `ToLowercase(CaseMappingIter::new(conversions::to_lower(self)))`),
    collected into a str. No context and no language: 'Σ' is 'σ', 'İ' is "i\\u0307"."""
    return "".join(map(chr, _to_lower(_cp(c))))


def len_utf8(c):
    """char::len_utf8 (methods.rs:665–667 → len_utf8, :2473–2480): 1 below U+0080 (MAX_ONE_B), 2 below U+0800, 3
    below U+10000, else 4."""
    c = _cp(c)
    return 1 if c < 0x80 else 2 if c < 0x800 else 3 if c < 0x10000 else 4


def encode_utf8(c):
    """char::encode_utf8's bytes (encode_utf8_raw_unchecked, methods.rs:2541–2574): `last1..last3` are the 6-bit
    groups tagged 0x80 (TAG_CONT), `last4` the top group tagged 0xF0; the first byte is last2 | 0xC0, last3 | 0xE0 or
    last4 by length."""
    code = _cp(c)
    n = len_utf8(code)
    if n == 1:
        return bytes((code,))
    last1 = (code >> 0 & 0x3F) | 0x80
    last2 = (code >> 6 & 0x3F) | 0x80
    last3 = (code >> 12 & 0x3F) | 0x80
    last4 = (code >> 18 & 0x3F) | 0xF0
    if n == 2:
        return bytes((last2 | 0xC0, last1))
    if n == 3:
        return bytes((last3 | 0xE0, last2, last1))
    return bytes((last4, last3, last2, last1))


# ── a str's UTF-8 and its chars (core/src/str/validations.rs, iter.rs) ──

def _utf8(s):
    """A Rust &str's bytes: s's UTF-8. A surrogate is refused: a Rust str holds scalar values only."""
    if not isinstance(s, str):
        raise ValueError(f"text_ref: {s!r} is not a str")
    try:
        return s.encode("utf-8")
    except UnicodeEncodeError:
        raise ValueError(f"text_ref: {s!r} holds a surrogate code point; a Rust str holds scalar values only") \
            from None


def _cont(byte):
    """utf8_is_cont_byte (validations.rs:23–25): `(byte as i8) < -64`."""
    return 0x80 <= byte <= 0xBF


def _next_code_point(b, i):
    """next_code_point (validations.rs:35–69) on valid UTF-8 at b[i]: (code point, index after it)."""
    x = b[i]
    if x < 128:
        return x, i + 1
    init = x & (0x7F >> 2)                      # utf8_first_byte(x, 2)
    y = b[i + 1]
    ch = (init << 6) | (y & 0x3F)               # utf8_acc_cont_byte(init, y)
    if x >= 0xE0:
        z = b[i + 2]
        y_z = ((y & 0x3F) << 6) | (z & 0x3F)
        ch = (init << 12) | y_z
        if x >= 0xF0:
            w = b[i + 3]
            return ((init & 7) << 18) | ((y_z << 6) | (w & 0x3F)), i + 4
        return ch, i + 3
    return ch, i + 2


def _next_code_point_reverse(b, end):
    """next_code_point_reverse (validations.rs:78–112) on valid UTF-8 ending at b[end - 1]: (code point, its start)."""
    w = b[end - 1]
    if w < 128:
        return w, end - 1
    z = b[end - 2]
    ch = z & (0x7F >> 2)
    start = end - 2
    if _cont(z):
        y = b[end - 3]
        ch = y & (0x7F >> 3)
        start = end - 3
        if _cont(y):
            x = b[end - 4]
            ch = x & (0x7F >> 4)
            ch = (ch << 6) | (y & 0x3F)
            start = end - 4
        ch = (ch << 6) | (z & 0x3F)
    return (ch << 6) | (w & 0x3F), start


def _indices(b, lo=0, hi=None):
    """[(offset, code point, length)] of the chars of valid UTF-8 b[lo:hi] (CharIndices, iter.rs:178–193)."""
    hi = len(b) if hi is None else hi
    out = []
    i = lo
    while i < hi:
        c, j = _next_code_point(b, i)
        out.append((i, c, j - i))
        i = j
    return out


def _chars_fwd(b, lo, hi):
    i = lo
    while i < hi:
        c, i = _next_code_point(b, i)
        yield c


def _chars_rev(b, lo, hi):
    j = hi
    while j > lo:
        c, j = _next_code_point_reverse(b, j)
        yield c


def _s(b, lo=0, hi=None):
    """The str of b[lo:hi], a slice of valid UTF-8 at char boundaries."""
    return b[lo:hi].decode("utf-8")


def chars(s):
    """str::chars (core/src/str/mod.rs:1078–1080), collected: next_code_point over the UTF-8."""
    b = _utf8(s)
    return [chr(c) for c in _chars_fwd(b, 0, len(b))]


def chars_count(s):
    """`s.chars().count()`: Chars::count (iter.rs:46–48) is count::count_chars (str/count.rs:27–37), the number of
    bytes that are not continuation bytes: char_count_general_case (:135–137, utf8_is_cont_byte, validations.rs:23)
    below USIZE_SIZE · UNROLL_INNER bytes (32 on a 64-bit target), else do_count_chars (:39–108), the same count a
    word at a time (contains_non_continuation_byte, :115–118)."""
    return sum(1 for x in _utf8(s) if not _cont(x))


def char_indices(s):
    """str::char_indices (mod.rs:1135–1137; CharIndices::next, iter.rs:182–193): [(byte offset, char)]."""
    return [(i, chr(c)) for i, c, _ in _indices(_utf8(s))]


def str_len(s):
    """str::len: the length in bytes."""
    return len(_utf8(s))


# ── patterns (core/src/str/pattern.rs) ──

class _MultiCharEq:
    """MultiCharEqSearcher (pattern.rs:669–727): one SearchStep per char, a Match where char_eq holds and a Reject
    where it does not, from the front (next) and the back (next_back) of one shared CharIndices; with the Searcher and
    ReverseSearcher defaults (pattern.rs:249–339). A char pattern's CharSearcher (pattern.rs:407–431) steps the same
    way."""

    def __init__(self, b, char_eq):
        self.b = b
        self.items = _indices(b)
        self.front = 0
        self.back = len(self.items)
        self.char_eq = char_eq

    def next(self):
        if self.front < self.back:
            i, c, n = self.items[self.front]
            self.front += 1
            return ("Match" if self.char_eq(c) else "Reject", i, i + n)
        return ("Done", 0, 0)

    def next_back(self):
        if self.back > self.front:
            self.back -= 1
            i, c, n = self.items[self.back]
            return ("Match" if self.char_eq(c) else "Reject", i, i + n)
        return ("Done", 0, 0)

    def _until(self, step, kind):
        while True:
            k, a, b = step()
            if k == kind:
                return a, b
            if k == "Done":
                return None

    def next_match(self):
        return self._until(self.next, "Match")

    def next_reject(self):
        return self._until(self.next, "Reject")

    def next_match_back(self):
        return self._until(self.next_back, "Match")

    def next_reject_back(self):
        return self._until(self.next_back, "Reject")


class _StrSearcher:
    """StrSearcher's matches (next, pattern.rs:1138; next_match, :1205; next_back, :1255; next_match_back, :1314): an
    empty needle steps as EmptyNeedle (pattern.rs:1079–1086; :1140–1159 forward, :1257–1275 backward: a Match at each
    char boundary, a Reject over each char); any other needle (the Byte and TwoWay forms) gives the leftmost
    non-overlapping matches forward and the rightmost backward. UTF-8 is self-synchronizing, so a byte match of valid
    UTF-8 starts and ends at char boundaries."""

    def __init__(self, b, needle):
        self.b = b
        self.needle = needle
        self.position = 0
        self.end = len(b)
        self.is_match_fw = True
        self.is_match_bw = True
        self.is_finished = False

    def _empty_next(self):
        if self.is_finished:
            return ("Done", 0, 0)
        is_match = self.is_match_fw
        self.is_match_fw = not self.is_match_fw
        pos = self.position
        if is_match:
            return ("Match", pos, pos)
        if pos >= len(self.b):
            self.is_finished = True
            return ("Done", 0, 0)
        _, j = _next_code_point(self.b, pos)
        self.position = j
        return ("Reject", pos, j)

    def _empty_next_back(self):
        if self.is_finished:
            return ("Done", 0, 0)
        is_match = self.is_match_bw
        self.is_match_bw = not self.is_match_bw
        end = self.end
        if is_match:
            return ("Match", end, end)
        if end <= 0:
            self.is_finished = True
            return ("Done", 0, 0)
        _, i = _next_code_point_reverse(self.b, end)
        self.end = i
        return ("Reject", i, end)

    def next_match(self):
        if not self.needle:
            while True:
                k, a, b = self._empty_next()
                if k == "Match":
                    return a, b
                if k == "Done":
                    return None
        k = self.b.find(self.needle, self.position, self.end)
        if k < 0:
            self.position = self.end
            return None
        self.position = k + len(self.needle)
        return k, k + len(self.needle)

    def next_match_back(self):
        if not self.needle:
            while True:
                k, a, b = self._empty_next_back()
                if k == "Match":
                    return a, b
                if k == "Done":
                    return None
        k = self.b.rfind(self.needle, self.position, self.end)
        if k < 0:
            self.end = self.position
            return None
        self.end = k
        return k, k + len(self.needle)


def _pattern(pat):
    """('char', char_eq on a code point) for a char pattern, ('str', needle bytes) for a `&str` one (module
    docstring)."""
    if isinstance(pat, str):
        if len(pat) == 1:
            c = _cp(pat)
            return "char", lambda x: x == c
        return "str", _utf8(pat)
    if isinstance(pat, (tuple, list, set, frozenset)):
        members = frozenset(_cp(c) for c in pat)
        if any(not isinstance(c, str) for c in pat):
            raise ValueError(f"text_ref: a char-set pattern holds one-code-point strs: {pat!r}")
        return "char", lambda x: x in members
    if callable(pat):
        def char_eq(x):
            r = pat(chr(x))
            if not isinstance(r, bool):
                raise ValueError(f"text_ref: the predicate pattern returned {r!r}, not a bool")
            return r
        return "char", char_eq
    raise ValueError(f"text_ref: {pat!r} is not a pattern (a str, a set of one-code-point strs, or a predicate)")


def _searcher(b, pat):
    kind, p = _pattern(pat)
    return _MultiCharEq(b, p) if kind == "char" else _StrSearcher(b, p)


def _char_pattern(pat, what):
    kind, p = _pattern(pat)
    if kind != "char":
        raise ValueError(f"text_ref: {what} takes a char pattern here (a one-code-point str, a char set or a "
                         f"predicate), not the &str {pat!r}")
    return p


def contains(s, pat):
    """str::contains (mod.rs:1381–1383: `pat.is_contained_in(self)`): a char pattern by the default, a first match
    (pattern.rs:109–111; char's ASCII memchr, :585–592, finds the same); a `&str` by pattern.rs:989–1015 (empty: true;
    shorter than the haystack: a match; else equality)."""
    b = _utf8(s)
    kind, p = _pattern(pat)
    if kind == "char":
        return _MultiCharEq(b, p).next_match() is not None
    if not p:
        return True
    if len(p) < len(b):
        return _StrSearcher(b, p).next_match() is not None
    return p == b


def starts_with(s, pat):
    """str::starts_with (mod.rs:1419–1421: `pat.is_prefix_of(self)`): a char pattern's first step is a Match at 0
    (pattern.rs:115–117); a `&str` is a byte prefix (:983–985)."""
    b = _utf8(s)
    kind, p = _pattern(pat)
    if kind == "char":
        k, a, _ = _MultiCharEq(b, p).next()
        return k == "Match" and a == 0
    return b.startswith(p)


def ends_with(s, pat):
    """str::ends_with (mod.rs:1444–1449: `pat.is_suffix_of(self)`): a char pattern's first step back is a Match
    ending at the end (pattern.rs:121–126); a `&str` is a byte suffix (:1030–1035)."""
    b = _utf8(s)
    kind, p = _pattern(pat)
    if kind == "char":
        k, _, j = _MultiCharEq(b, p).next_back()
        return k == "Match" and j == len(b)
    return b.endswith(p)


def strip_prefix(s, pat):
    """str::strip_prefix (mod.rs:2457–2459: `prefix.strip_prefix_of(self)`): a char pattern's first step, if a
    Match, cut off (pattern.rs:130–142); a `&str` prefix cut off (:1019–1026). None when it does not match."""
    b = _utf8(s)
    kind, p = _pattern(pat)
    if kind == "char":
        k, _, j = _MultiCharEq(b, p).next()
        return _s(b, j) if k == "Match" else None
    return _s(b, len(p)) if b.startswith(p) else None


def strip_suffix(s, pat):
    """str::strip_suffix (mod.rs:2485–2490: `suffix.strip_suffix_of(self)`): a char pattern's first step back, if a
    Match, cut off (pattern.rs:146–162); a `&str` suffix cut off (:1039–1050). None when it does not match."""
    b = _utf8(s)
    kind, p = _pattern(pat)
    if kind == "char":
        k, a, _ = _MultiCharEq(b, p).next_back()
        return _s(b, 0, a) if k == "Match" else None
    return _s(b, 0, len(b) - len(p)) if b.endswith(p) else None


def _split_internal(b, searcher, allow_trailing_empty, inclusive):
    """SplitInternal (iter.rs:617–692): next / next_inclusive until finished, get_end's last piece."""
    start, end, finished = 0, len(b), False
    out = []
    while not finished:
        m = searcher.next_match()
        if m is not None:
            out.append(_s(b, start, m[1] if inclusive else m[0]))
            start = m[1]
            continue
        finished = True                                      # get_end (iter.rs:642–654)
        if allow_trailing_empty or end - start > 0:
            out.append(_s(b, start, end))
    return out


def split(s, pat):
    """str::split (mod.rs:1669; SplitInternal { start: 0, end: len, allow_trailing_empty: true }), collected."""
    b = _utf8(s)
    return _split_internal(b, _searcher(b, pat), True, False)


def split_inclusive(s, pat):
    """str::split_inclusive (mod.rs:1710–1718: allow_trailing_empty false; next_inclusive, iter.rs:675–692),
    collected: each piece keeps its match."""
    b = _utf8(s)
    return _split_internal(b, _searcher(b, pat), False, True)


def rsplit_once(s, pat):
    """str::rsplit_once (mod.rs:2003–2010): the last match from the back (next_match_back), then `(..start, end..)`;
    None without one."""
    b = _utf8(s)
    m = _searcher(b, pat).next_match_back()
    return None if m is None else (_s(b, 0, m[0]), _s(b, m[1]))


def match_indices(s, pat):
    """str::match_indices (mod.rs:2121; MatchIndicesInternal::next: each next_match as (start, the matched text)),
    collected; byte offsets."""
    b = _utf8(s)
    searcher = _searcher(b, pat)
    out = []
    while True:
        m = searcher.next_match()
        if m is None:
            return out
        out.append((m[0], _s(b, m[0], m[1])))


def _trim_matches_b(b, char_eq):
    """str::trim_matches (mod.rs:2376–2393) on bytes: the first reject from the front gives i and j, then the first
    reject from the back (on the same searcher) moves j; the slice i..j."""
    i = j = 0
    matcher = _MultiCharEq(b, char_eq)
    r = matcher.next_reject()
    if r is not None:
        i, j = r
    r = matcher.next_reject_back()
    if r is not None:
        j = r[1]
    return i, j


def _trim_start_matches_b(b, char_eq):
    """str::trim_start_matches (mod.rs:2423–2431): i is the first reject's start, else len."""
    i = len(b)
    r = _MultiCharEq(b, char_eq).next_reject()
    if r is not None:
        i = r[0]
    return i, len(b)


def _trim_end_matches_b(b, char_eq):
    """str::trim_end_matches (mod.rs:2638–2649): j is the first reject from the back's end, else 0."""
    j = 0
    r = _MultiCharEq(b, char_eq).next_reject_back()
    if r is not None:
        j = r[1]
    return 0, j


def trim_matches(s, pat):
    """str::trim_matches (mod.rs:2376–2393) with a char pattern (Rust's DoubleEndedSearcher): every leading and
    trailing char the pattern matches removed."""
    b = _utf8(s)
    return _s(b, *_trim_matches_b(b, _char_pattern(pat, "trim_matches")))


def trim_start_matches(s, pat):
    """str::trim_start_matches (mod.rs:2423–2431) with a char pattern."""
    b = _utf8(s)
    return _s(b, *_trim_start_matches_b(b, _char_pattern(pat, "trim_start_matches")))


def trim_end_matches(s, pat):
    """str::trim_end_matches (mod.rs:2638–2649) with a char pattern."""
    b = _utf8(s)
    return _s(b, *_trim_end_matches_b(b, _char_pattern(pat, "trim_end_matches")))


def trim(s):
    """str::trim (mod.rs:2185–2187): `self.trim_matches(char::is_whitespace)` (White_Space)."""
    b = _utf8(s)
    return _s(b, *_trim_matches_b(b, _is_whitespace))


def trim_start(s):
    """str::trim_start (mod.rs:2224–2226): `self.trim_start_matches(char::is_whitespace)`."""
    b = _utf8(s)
    return _s(b, *_trim_start_matches_b(b, _is_whitespace))


def trim_end(s):
    """str::trim_end (mod.rs:2263–2265): `self.trim_end_matches(char::is_whitespace)`."""
    b = _utf8(s)
    return _s(b, *_trim_end_matches_b(b, _is_whitespace))


def split_whitespace(s):
    """str::split_whitespace (mod.rs:1210–1212): `self.split(IsWhitespace).filter(IsNotEmpty)` (IsWhitespace,
    mod.rs:3328–3330: char::is_whitespace; IsNotEmpty, :3338–3340), collected."""
    b = _utf8(s)
    return [p for p in _split_internal(b, _MultiCharEq(b, _is_whitespace), True, False) if p]


def lines(s):
    """str::lines (mod.rs:1327–1329): `self.split_inclusive('\\n').map(LinesMap)`, collected; LinesMap
    (mod.rs:3307–3311) strips one '\\n', and only then one '\\r'. A bare '\\r' splits nothing."""
    out = []
    for line in split_inclusive(s, "\n"):
        a = strip_suffix(line, "\n")
        if a is None:
            out.append(line)
            continue
        b = strip_suffix(a, "\r")
        out.append(a if b is None else b)
    return out


def _ascii_lower(x):
    return x + 0x20 if 0x41 <= x <= 0x5A else x


def eq_ignore_ascii_case(a, b):
    """str::eq_ignore_ascii_case (mod.rs:2854–2856: `self.as_bytes().eq_ignore_ascii_case(other.as_bytes())`):
    `<[u8]>::eq_ignore_ascii_case` (core/src/slice/ascii.rs:66–87), false on unequal lengths (:67–69), then each byte
    pair by `u8::eq_ignore_ascii_case` (eq_ignore_ascii_case_simple, :92–109; from 16 bytes on x86_64 and aarch64,
    eq_ignore_ascii_case_chunks, :125–170, the same pairs in 16-byte chunks, the tail through an overlapping
    last_chunk, so the same answer). u8's method (core/src/num/mod.rs) is not in the downloaded text; ascii.rs:60's doc
    states it, `to_ascii_lowercase(a) == to_ascii_lowercase(b)`, as does char's (methods.rs:1962–1968, :1991–1993).
    Only A–Z fold; no other byte does."""
    x, y = _utf8(a), _utf8(b)
    return len(x) == len(y) and all(_ascii_lower(p) == _ascii_lower(q) for p, q in zip(x, y))


# ── str::to_lowercase (alloc/src/str.rs) ──

def _convert_while_ascii_lower(b):
    """convert_while_ascii(s, u8::to_ascii_lowercase) (alloc/src/str.rs:950–1021): 16-byte chunks while a whole chunk
    is ASCII, then byte by byte up to the first byte above 127. Returns (the converted prefix, its length)."""
    N = 16
    out = bytearray()
    k = 0
    while len(b) - k >= N:
        chunk = b[k:k + N]
        if sum(1 for x in chunk if x <= 127) != N:
            break
        out += bytes(_ascii_lower(x) for x in chunk)
        k += N
    while k < len(b):
        if b[k] > 127:
            break
        out.append(_ascii_lower(b[k]))
        k += 1
    return out.decode("ascii"), k


def _case_ignorable_then_cased(it):
    """map_uppercase_sigma's case_ignorable_then_cased (alloc/src/str.rs:216–221): `skip_while(is_case_ignorable)`,
    then the next char's is_cased, or false."""
    for c in it:
        if not _is_case_ignorable(c):
            return _is_cased(c)
    return False


def _map_uppercase_sigma(b, i):
    """map_uppercase_sigma (alloc/src/str.rs:215–228) at the Σ at byte i of the whole original text: ς when
    `case_ignorable_then_cased(from[..i].chars().rev()) && !case_ignorable_then_cased(from[i + 2..].chars())`
    ('Σ'.len_utf8() is 2), else σ."""
    final = _case_ignorable_then_cased(_chars_rev(b, 0, i)) and \
        not _case_ignorable_then_cased(_chars_fwd(b, i + 2, len(b)))
    return "\u03c2" if final else "\u03c3"


def str_to_lowercase(s):
    """str::to_lowercase (alloc/src/str.rs:441–473): the ASCII prefix by convert_while_ascii; then for each char of
    the rest (char_indices), Σ (U+03A3) by map_uppercase_sigma at `prefix_len + i` over the whole original text, any
    other through conversions::to_lower, its 1 to 3 chars pushed."""
    b = _utf8(s)
    prefix, k = _convert_while_ascii_lower(b)
    out = [prefix]
    for i, c, _ in _indices(b, k):                           # i is already prefix_len + the offset in rest
        if c == 0x3A3:
            out.append(_map_uppercase_sigma(b, i))
        else:
            out.append("".join(map(chr, _to_lower(c))))
    return "".join(out)


# ── UTF-8 decoding (core/src/str/validations.rs, lossy.rs) ──

# UTF8_CHAR_WIDTH (validations.rs:254–271): 1 for 00–7F, 0 for 80–C1, 2 for C2–DF, 3 for E0–EF, 4 for F0–F4, 0 for
# F5–FF.
UTF8_CHAR_WIDTH = bytes([1] * 0x80 + [0] * 0x42 + [2] * 0x1E + [3] * 0x10 + [4] * 5 + [0] * 0xB)


def _bytes(b):
    if not isinstance(b, (bytes, bytearray)):
        raise ValueError(f"text_ref: {b!r} is not bytes")
    return bytes(b)


def _second_ok(first, second):
    """The second byte's range for a 3- or 4-byte lead (validations.rs:192–196, :204–205; lossy.rs:231–236,
    :245–250; RFC 3629's UTF8-3 and UTF8-4)."""
    if first == 0xE0:
        return 0xA0 <= second <= 0xBF
    if 0xE1 <= first <= 0xEC or 0xEE <= first <= 0xEF:
        return 0x80 <= second <= 0xBF
    if first == 0xED:
        return 0x80 <= second <= 0x9F
    if first == 0xF0:
        return 0x90 <= second <= 0xBF
    if 0xF1 <= first <= 0xF3:
        return 0x80 <= second <= 0xBF
    if first == 0xF4:
        return 0x80 <= second <= 0x8F
    return False


def _chunk_step(src, i):
    """One pass of Utf8Chunks::next's loop body (lossy.rs:213–265) from src[i]: the index after the sequence and
    whether it is valid (the loop's `valid_up_to = i`) or broken (its `break`: the bytes inspected, the maximal
    subpart). safe_get (lossy.rs:207–209) reads past the end as 0, which `& 192 != TAG_CONT_U8` and the second-byte
    ranges both refuse, written inline here."""
    n = len(src)
    byte = src[i]
    i += 1
    if byte < 128:
        return i, True
    w = UTF8_CHAR_WIDTH[byte]
    if w == 2:
        if (src[i] if i < n else 0) & 192 != 128:
            return i, False
        return i + 1, True
    if w == 3 or w == 4:
        if not _second_ok(byte, src[i] if i < n else 0):
            return i, False
        i += 1
        if (src[i] if i < n else 0) & 192 != 128:
            return i, False
        i += 1
        if w == 4:
            if (src[i] if i < n else 0) & 192 != 128:
                return i, False
            i += 1
        return i, True
    return i, False


def _utf8_next(b, i):
    j, valid = _chunk_step(b, i)
    if not valid:
        return -1, j - i
    return _next_code_point(b, i)[0], j - i


def utf8_next(b, i):
    """The UTF-8 sequence at b[i] (the decoder `_bhv_utf8_next` will be, ADR 014 Text 3): (code point, length) for a
    well-formed sequence, decoded by next_code_point (validations.rs:35–69); for an ill-formed one (an overlong form, a
    surrogate, a value past U+10FFFF, a stray continuation or a lead byte C0, C1, F5–FF, a sequence cut short), (-1,
    the length of its maximal subpart), which String::from_utf8_lossy replaces with one U+FFFD. One step of
    Utf8Chunks::next (lossy.rs:213–265)."""
    b = _bytes(b)
    if not isinstance(i, int) or isinstance(i, bool) or not 0 <= i < len(b):
        raise ValueError(f"text_ref: utf8_next at {i!r} of {len(b)} bytes")
    return _utf8_next(b, i)


def _utf8_chunks(src):
    out = []
    while src:
        i = 0
        valid_up_to = 0
        n = len(src)
        while i < n:
            i, valid = _chunk_step(src, i)
            if not valid:
                break
            valid_up_to = i
        out.append(("".join([chr(c) for c in _chars_fwd(src, 0, valid_up_to)]), src[valid_up_to:i]))
        src = src[i:]
    return out


def utf8_chunks(b):
    """`<[u8]>::utf8_chunks()` (lossy.rs:45–47; Utf8Chunks::next, :201–288), collected: [(valid str, invalid
    bytes)], each invalid part a maximal subpart of at most 3 bytes, empty only in the last chunk."""
    return _utf8_chunks(_bytes(b))


def from_utf8_lossy(b):
    """String::from_utf8_lossy (alloc/src/string.rs:628–654): each Utf8Chunk's valid text, then one U+FFFD when its
    invalid part is not empty (:634–651; lossy.rs:97–98: "Lossy decoding would replace this sequence with U+FFFD")."""
    return "".join([v + ("\ufffd" if bad else "") for v, bad in _utf8_chunks(_bytes(b))])


def _utf8_error(v, align):
    length = len(v)
    blocks_end = length - 16 + 1 if length >= 16 else 0     # ascii_block_size = 2 * USIZE_BYTES
    index = 0
    while index < length:
        old = index
        first = v[index]
        if first >= 128:
            w = UTF8_CHAR_WIDTH[first]
            if w == 0 or w == 1:
                return old, 1
            index += 1                                       # next!(): past the end is error_len None
            if index >= length:
                return old, None
            if w == 2:
                if not 0x80 <= v[index] <= 0xBF:             # `next!() as i8 >= -64`
                    return old, 1
            else:
                if not _second_ok(first, v[index]):
                    return old, 1
                for k in range(2, w):
                    index += 1
                    if index >= length:
                        return old, None
                    if not 0x80 <= v[index] <= 0xBF:
                        return old, k
            index += 1
        elif align is not None and (align - index) % 8 == 0:
            while index < blocks_end:                        # two words at a time while both are ASCII
                if max(v[index:index + 16]) >= 128:
                    break
                index += 16
            while index < length and v[index] < 128:
                index += 1
        else:
            index += 1
    return None


def utf8_error(b, align=0):
    """run_utf8_validation (validations.rs:126–251): None for valid UTF-8, else Utf8Error's (valid_up_to, error_len):
    error_len is 1, 2 or 3 (the maximal subpart: `err!(Some(n))`) or None when the input ends inside a sequence
    (`next!()`'s `err!(None)`). The ASCII path skips two 8-byte words at a time while the index is word-aligned,
    `align` being the buffer's `align_offset(8)` (0..7; None is the const-eval `usize::MAX`, a byte at a time); it
    changes no answer, which the self-test holds."""
    if align is not None and (not isinstance(align, int) or not 0 <= align < 8):
        raise ValueError(f"text_ref: align {align!r}: 0..7 or None")
    return _utf8_error(_bytes(b), align)


def from_utf8(b):
    """str::from_utf8: the text when run_utf8_validation accepts it (decoded by next_code_point), else None."""
    v = _bytes(b)
    if _utf8_error(v, 0) is not None:
        return None
    return "".join([chr(c) for c in _chars_fwd(v, 0, len(v))])


# ── number text: {:.N} (core/src/fmt/float.rs, core/src/num/imp/flt2dec) and {:0N} (core/src/fmt/mod.rs) ──

def _fields(x, width):
    """(sign bit, biased exponent field, fraction field) of x as an f64 (width 64) or an f32 (width 32)."""
    if width == 64:
        bits = struct.unpack("<Q", struct.pack("<d", x))[0]
        return bits >> 63, (bits >> 52) & 0x7FF, bits & ((1 << 52) - 1)
    bits = struct.unpack("<I", struct.pack("<f", x))[0]
    return bits >> 31, (bits >> 23) & 0xFF, bits & ((1 << 23) - 1)


def _integer_decode(x, width):
    """FloatExt::integer_decode (core/src/num/imp/traits.rs:175–187): (mantissa, exponent, sign) with mantissa ·
    2^exponent = |x|. When the exponent field is 0 the mantissa is the fraction shifted left once (:179–180), else the
    fraction with its hidden bit (:181–182); the exponent is the field less the bias and the fraction's width (:185),
    so a subnormal's is the minimum normal's less one ("Float::integer_decode always preserves the exponent, so the
    mantissa is scaled for subnormals", decoder.rs:78–79)."""
    sign, e, frac = _fields(x, width)
    sig_bits, bias = (52, 1023) if width == 64 else (23, 127)
    mant = frac << 1 if e == 0 else frac | (1 << sig_bits)
    return mant, e - (bias + sig_bits), -1 if sign else 1


def _classify(x, width):
    """`v.classify()`'s FpCategory (core/src/num/f32.rs, f64.rs, not in the downloaded text), IEEE 754's by the
    fields: an exponent field of all ones is Nan (a fraction) or Infinite, one of 0 is Zero or Subnormal, any other
    Normal."""
    _, e, frac = _fields(x, width)
    if e == (0x7FF if width == 64 else 0xFF):
        return "Nan" if frac else "Infinite"
    if e == 0:
        return "Subnormal" if frac else "Zero"
    return "Normal"


def _decode(x, width):
    """flt2dec::decoder::decode (decoder.rs:69–107): (negative, kind, (mant, minus, plus, exp, inclusive)), branching
    on `v.classify()` (:72): Subnormal is (mant, 1, 1, exp) whatever the fraction's size (:76–81); Normal compares the
    mantissa with the minimum normal's (:83–84, which is the hidden bit alone, so every power of two takes this
    branch): equal is (mant << 2, 1, 2, exp − 2), else (mant << 1, 1, 1, exp − 1). inclusive is `even`, integer_decode's
    mantissa even (:71): a subnormal's is its fraction shifted left once (traits.rs:179–180), so every subnormal is
    inclusive whatever its fraction's parity (no text of 17 digits or fewer lies on a subnormal's bound, an odd
    multiple of 2^-1075 or 2^-150, so it never shows)."""
    mant, exp, sign = _integer_decode(x, width)
    even = (mant & 1) == 0
    kind = _classify(x, width)
    if kind != "Subnormal" and kind != "Normal":
        return sign < 0, kind, None
    if kind == "Subnormal":                                  # neighbours (mant - 2, exp) -- (mant + 2, exp)
        return sign < 0, "Finite", (mant, 1, 1, exp, even)
    minnorm = _integer_decode(2.0 ** (-1022 if width == 64 else -126), width)[0]     # f64 / f32::MIN_POSITIVE
    if mant == minnorm:                                      # min_pos_norm_value().integer_decode().0
        return sign < 0, "Finite", (mant << 2, 1, 2, exp - 2, even)
    return sign < 0, "Finite", (mant << 1, 1, 1, exp - 1, even)


def _estimate_scaling_factor(mant, exp):
    """flt2dec::estimator::estimate_scaling_factor (estimator.rs:8–14): `nbits = 64 - (mant - 1).leading_zeros()`,
    then `((nbits + exp) * 1292913986) >> 32` (1292913986 = floor(2^32 · log10 2), so it underestimates by at most
    one). Its contract (estimator.rs:3; dragon.rs:307) is 10^(k0−1) < v ≤ 10^(k0+1)."""
    nbits = (mant - 1).bit_length()
    return ((nbits + exp) * 1292913986) >> 32


def _estimate_max_buf_len(exp):
    """estimate_max_buf_len (flt2dec/mod.rs:503–505)."""
    return 21 + (((-12 if exp < 0 else 5) * exp) >> 4)


def _round_up(d):
    """flt2dec::round_up (flt2dec/mod.rs:148–167) on a list of digit chars: None, or the digit a carry adds."""
    for i in range(len(d) - 1, -1, -1):
        if d[i] != "9":
            d[i] = chr(ord(d[i]) + 1)
            for k in range(i + 1, len(d)):
                d[k] = "0"
            return None
    if not d:
        return "1"
    d[0] = "1"
    for k in range(1, len(d)):
        d[k] = "0"
    return "0"


def _format_exact(d_mant, d_exp, buflen, limit, k0=None):
    """strategy::dragon::format_exact (dragon.rs:296–423) with Python integers as Big: the digits of v = mant · 2^exp
    down to the position 10^limit (at most buflen of them), rounded half to even, and the exponent k (v ≈ 0.d1d2… ·
    10^k). k0 replaces the scaling estimate (the self-test's alternative). An estimate k0 with v ≥ 10^(k0+1), the
    contract's upper bound included (dragon.rs:307), makes the first digit 10 (Rust fails its debug_assert and in
    release writes b'0' + 10, ':', dragon.rs:390–392): ValueError naming that estimate. Rust's own estimator never
    gives one (the self-test holds it at every power of ten an f32 or f64 holds exactly)."""
    k_initial = _estimate_scaling_factor(d_mant, d_exp) if k0 is None else k0
    k = k_initial
    mant = d_mant
    scale = 1
    if d_exp < 0:
        scale <<= -d_exp
    else:
        mant <<= d_exp
    if k >= 0:
        scale *= 10 ** k                                     # mul_pow10 (dragon.rs:64–94)
    else:
        mant *= 10 ** -k
    half = scale                                             # div_2pow10(&mut scale.clone(), buf.len()) (:96–104)
    n = buflen
    while n > 9:
        half //= 10 ** 9
        n -= 9
    half //= (10 ** n) << 1
    if half + mant >= scale:
        k += 1
    else:
        mant *= 10
    if k < limit:
        length = 0
    elif k - limit < buflen:
        length = k - limit
    else:
        length = buflen
    buf = []
    if length > 0:
        scale2, scale4, scale8 = scale << 1, scale << 2, scale << 3
        for i in range(length):
            if mant == 0:
                buf += ["0"] * (length - i)
                return "".join(buf), k
            d = 0
            if mant >= scale8:
                mant -= scale8
                d += 8
            if mant >= scale4:
                mant -= scale4
                d += 4
            if mant >= scale2:
                mant -= scale2
                d += 2
            if mant >= scale:
                mant -= scale
                d += 1
            if not (mant < scale and d < 10):
                raise ValueError(f"text_ref: format_exact's digit {i + 1} is {d}: the scaling estimate {k_initial} is "
                                 f"at or past its contract's upper bound (v ≥ 10^{k_initial + 1})")
            buf.append(chr(48 + d))
            mant *= 10
    five = scale * 5                                         # scale.mul_small(5)
    if mant > five or (mant == five and length > 0 and (ord(buf[length - 1]) & 1) == 1):
        c = _round_up(buf)
        if c is not None:
            k += 1
            if k > limit and length < buflen:
                buf.append(c)
                length += 1
    return "".join(buf), k


def _format_shortest(d_mant, d_minus, d_plus, d_exp, inclusive, k0=None):
    """strategy::dragon::format_shortest (dragon.rs:136–293) with Python integers as Big: the shortest digits of v =
    mant · 2^exp that read back to v, low = (mant − minus) · 2^exp and high = (mant + plus) · 2^exp excluded unless
    inclusive, and the exponent k (v ≈ 0.d1d2… · 10^k). Every comparison `a.cmp(&b) < rounding` is a ≤ b when
    inclusive, else a < b (:159–160). The estimate is of high (:164; k0 replaces it, the self-test's alternative, its
    contract 10^(k0−1) < high ≤ 10^(k0+1), :162); scale, mant, minus and plus scaled to it (:170–189), then the
    fixup: k + 1 when high reaches 10^k, else the three times 10 (:197–204). Each digit is div_rem_upto_16 (:107–133,
    :226); then `down` (mant ≤ / < minus: the digits so far read back) and `up` (scale ≤ / < mant + plus: they do with
    the last digit raised) end the loop (:262–266), else the three times 10 (:271–273). The last digit is raised when
    only `up` holds, or both do and 2 · mant ≥ scale (:279), so an exact tie goes to the larger, with round_up's carry
    (:280–288). A digit of 10 or more (an estimate past its contract: Rust's debug_assert, :227) or an 18th digit (past
    the MAX_SIG_DIGITS buffer, mod.rs:143, fmt/float.rs:72–73; never for an f32 or f64) is a ValueError."""
    k_initial = _estimate_scaling_factor(d_mant + d_plus, d_exp) if k0 is None else k0
    k = k_initial
    mant, minus, plus, scale = d_mant, d_minus, d_plus, 1

    def below(a, b):                                         # `a.cmp(&b) < rounding`
        return a <= b if inclusive else a < b
    if d_exp < 0:
        scale <<= -d_exp
    else:
        mant <<= d_exp
        minus <<= d_exp
        plus <<= d_exp
    if k >= 0:
        scale *= 10 ** k                                     # mul_pow10 (dragon.rs:64–94)
    else:
        mant *= 10 ** -k
        minus *= 10 ** -k
        plus *= 10 ** -k
    if below(scale, mant + plus):
        k += 1
    else:
        mant *= 10
        minus *= 10
        plus *= 10
    scale2, scale4, scale8 = scale << 1, scale << 2, scale << 3
    buf = []
    while True:
        d = 0
        if mant >= scale8:
            mant -= scale8
            d += 8
        if mant >= scale4:
            mant -= scale4
            d += 4
        if mant >= scale2:
            mant -= scale2
            d += 2
        if mant >= scale:
            mant -= scale
            d += 1
        if d >= 10 or len(buf) == 17:
            raise ValueError(f"text_ref: format_shortest's digit {len(buf) + 1} is {d}: the scaling estimate "
                             f"{k_initial} is off its contract (10^(k0-1) < high <= 10^(k0+1))")
        buf.append(chr(48 + d))
        down = below(mant, minus)
        up = below(scale, mant + plus)
        if down or up:
            break
        mant *= 10
        minus *= 10
        plus *= 10
    if up and (not down or mant << 1 >= scale):
        c = _round_up(buf)
        if c is not None:
            buf.append(c)
            k += 1
    return "".join(buf), k


def _digits_to_dec_str(buf, exp, frac_digits):
    """digits_to_dec_str (flt2dec/mod.rs:177–244): `0.` and zeros, or the point inside or after the digits, then
    zeros up to frac_digits fraction digits."""
    if not buf or buf[0] <= "0":
        raise ValueError(f"text_ref: digits_to_dec_str on {buf!r}")
    if exp <= 0:
        minus_exp = -exp
        out = "0." + "0" * minus_exp + buf
        if frac_digits > len(buf) and frac_digits - len(buf) > minus_exp:
            out += "0" * ((frac_digits - len(buf)) - minus_exp)
        return out
    if exp < len(buf):
        out = buf[:exp] + "." + buf[exp:]
        if frac_digits > len(buf) - exp:
            out += "0" * (frac_digits - (len(buf) - exp))
        return out
    out = buf + "0" * (exp - len(buf))
    if frac_digits > 0:
        out += "." + "0" * frac_digits
    return out


def _check_float(x, width):
    if not isinstance(x, float):
        raise ValueError(f"text_ref: {x!r} is not a float")
    if width not in (32, 64):
        raise ValueError(f"text_ref: width {width!r}: 32 (f32) or 64 (f64)")
    if width == 32 and x == x:
        try:
            if struct.unpack("<f", struct.pack("<f", x))[0] != x:
                raise OverflowError
        except OverflowError:
            raise ValueError(f"text_ref: {x!r} is not a binary32 value") from None


def fixed(x, prec, width=64, k0=None):
    """Rust's `{:.prec}` of a float (`format!("{:.1}", x)`): float_to_decimal_display (core/src/fmt/float.rs:87–103)
    with a precision → float_to_decimal_common_exact (:36–57) → flt2dec::to_exact_fixed_str (flt2dec/mod.rs:603–685)
    with grisu's format_exact, whose fallback dragon's format_exact is the model (the module docstring). x is a float
    holding the exact value of an f64 (width 64) or an f32 (width 32 or 64: the digits do not depend on the width,
    which only sizes the buffer; the self-test holds that). The sign is determine_sign's (flt2dec/mod.rs:318–336, Sign::
    Minus): '-' when the sign bit is set, NaN never. k0 is the self-test's alternative scaling estimate (ValueError at
    or past its contract's upper bound: _format_exact)."""
    _check_float(x, width)
    if not isinstance(prec, int) or isinstance(prec, bool) or not 0 <= prec <= 0xFFFF:
        raise ValueError(f"text_ref: precision {prec!r}: Rust's is a u16 (fmt/float.rs:40)")
    negative, kind, d = _decode(x, width)
    sign = "" if kind == "Nan" else ("-" if negative else "")
    if kind == "Nan":
        return "NaN"
    if kind == "Infinite":
        return sign + "inf"
    zero = sign + ("0." + "0" * prec if prec > 0 else "0")
    if kind == "Zero":
        return zero
    mant, _, _, exp, _ = d
    maxlen = _estimate_max_buf_len(exp)
    if maxlen > 1024:
        raise ValueError(f"text_ref: buffer {maxlen} past fmt/float.rs:45's 1024")
    limit = -prec if prec < 0x8000 else -0x8000
    digits, k = _format_exact(mant, exp, maxlen, limit, k0)
    if k <= limit:
        if digits:
            raise ValueError("text_ref: to_exact_fixed_str: digits past the limit")
        return zero
    return sign + _digits_to_dec_str(digits, k, prec)


def display(x, width, k0=None):
    """Rust's `{}` of a float (`format!("{}", x)`; `impl Display for f32 / f64`, core/src/fmt/float.rs:216–220):
    float_to_decimal_display (:87–103) without a precision → float_to_decimal_common_shortest(fmt, num, Sign::Minus, 0)
    (:62–85) → flt2dec::to_shortest_str (flt2dec/mod.rs:357–409) with grisu::format_shortest, whose fallback dragon's
    format_shortest is the model (the module docstring), then pad_formatted_parts at width 0 (fmt/mod.rs:1981–1985;
    write_formatted_parts, :2031–2075: the sign, then the parts). x is a float holding the exact value of an f64 (width
    64) or an f32 (width 32), decoded at its own width (decoder.rs:69–107), so an f32's interval is the binary32's: the
    digits are the shortest that read back to x as that format, the closest of that length, an exact tie to the larger
    (_format_shortest). digits_to_dec_str with frac_digits 0 (mod.rs:177–244) writes them without an exponent: `0.`
    and zeros before them (:200–213: 0.1 → '0.1', 1e-7 → '0.0000001'), a point inside them (:214–228: '1.5'), or
    zeros after them and no point (:229–242: 1.0 → '1', 1e20 → '100000000000000000000'). The sign is determine_sign's
    (mod.rs:318–336, Sign::Minus): '-' when the sign bit is set, so −0.0 is '-0' (every zero is '0' at frac_digits 0,
    :385–403); NaN is 'NaN' whatever its sign (:375–379, :320); ±∞ 'inf' / '-inf' (:380–384). At the minimum normal
    decode's interval is narrower below than the format's (decoder.rs:85–86 takes the neighbour half an ulp down, as
    for every other power of two, where the largest subnormal is a whole ulp down); the self-test finds the text the
    shortest either way, at both widths. k0 is the self-test's alternative scaling estimate (ValueError off its
    contract: _format_shortest)."""
    _check_float(x, width)
    negative, kind, d = _decode(x, width)
    if kind == "Nan":
        return "NaN"
    sign = "-" if negative else ""
    if kind == "Infinite":
        return sign + "inf"
    if kind == "Zero":
        return sign + "0"
    digits, k = _format_shortest(*d, k0=k0)
    return sign + _digits_to_dec_str(digits, k, 0)


def pad_int(n, width):
    """Rust's `{:0width}` of an integer (core/src/fmt/num.rs:143 and :164 → Formatter::pad_integral, fmt/mod.rs:
    1826–1878, with sign_aware_zero_pad): the digits of |n|; when the sign and digits are shorter than width, the sign
    first, then zeros, then the digits. '{:02}' of 7 is "07", of -5 is "-5", '{:03}' of -5 is "-05"."""
    if not isinstance(n, int) or isinstance(n, bool) or not -2 ** 127 <= n < 2 ** 128:
        raise ValueError(f"text_ref: {n!r} is not an integer of a Rust type (i128 to u128)")
    if not isinstance(width, int) or isinstance(width, bool) or not 0 <= width <= 0xFFFF:
        raise ValueError(f"text_ref: width {width!r}: Rust's is a u16")
    buf = str(abs(n))
    sign = "-" if n < 0 else ""
    size = len(buf) + len(sign)
    if size >= width:
        return sign + buf
    return sign + "0" * (width - size) + buf


def int_display(n):
    """Rust's `{}` of an integer (core/src/fmt/num.rs:134–173: each unsigned type's Display is pad_integral(true, "",
    its digits), each signed type's pad_integral(*self >= 0, "", the digits of unsigned_abs()) → Formatter::
    pad_integral, fmt/mod.rs:1826–1878): the decimal digits of |n| (`_fmt_inner`, num.rs:190–253: '0' for zero), '-'
    first when n is negative (:1830–1832), and at width 0 nothing else (:1855–1859). `{}` of 7u8 is "7", of -128i8
    "-128", of 0usize "0"."""
    if not isinstance(n, int) or isinstance(n, bool) or not -2 ** 127 <= n < 2 ** 128:
        raise ValueError(f"text_ref: {n!r} is not an integer of a Rust type (i128 to u128)")
    return ("-" if n < 0 else "") + str(abs(n))


# ── the spec's text and format sites ──

# Every site of rustsrc.text_method_sites() (the first 31 rows) and rustsrc.str_pattern_sites() (the other 48), in
# the facts' order: method, site, receiver, model, and the Rust read by hand off rust-old/src (SPEC_SHA256's text)
# when the table was written; an indented line continues the row above's note. A receiver is `str` (a &str or a str
# slice), `String` (a String, the method reached through Deref<Target = str>) or `char`, which are text; or `Iterator`
# (Iterator::find), `slice` (<[T]>::contains), `Vec` (a Vec<T>'s <[T]>::contains) or `Range` (Range::contains), which
# are not, and have no model ('-'). A pattern's model takes the pattern the note names.
TEXT_SITES = """
chars                archetype.rs:154      str      chars_count          `t.chars().count()`; t: &str, an
    IdentityLayer's text (`get`: Option<&str>)
chars                archetype.rs:168      str      chars_count          `t.chars().count()`, against min_layer_length
eq_ignore_ascii_case belief.rs:668         str      eq_ignore_ascii_case `last.eq_ignore_ascii_case(kw)`; last: &str
    (rsplit_once at :667), kw: &&str
to_lowercase         belief.rs:907         str      str_to_lowercase     `text.to_lowercase()`; text: &str, the Soul
    layer's text
eq_ignore_ascii_case belief.rs:1224        str      eq_ignore_ascii_case `keyword.eq_ignore_ascii_case(
    trait_keyword(kind))`; both &str
eq_ignore_ascii_case belief.rs:1229        str      eq_ignore_ascii_case `keyword.eq_ignore_ascii_case(kw)`; kw:
    &&str of SELF_TAG_ALIASES
trim                 monitor.rs:113        String   trim                 `self.buffer.trim()`; buffer: String
trim                 monitor.rs:118        String   trim                 `self.buffer.trim()`, the text
    analyze_with_config reads
trim                 monitor.rs:200        str      trim                 `self.buffer[start..end].trim()`, a sentence up
    to an ASCII terminator
trim                 monitor.rs:219        String   trim                 `self.buffer.trim()`, the forced analysis
chars                sentiment.rs:189      str      chars                `word.chars().all(..)`; word: &str (lower_cow)
to_lowercase         sentiment.rs:190      char     char_to_lowercase    `c.to_lowercase()`; c: char; lower_cow asks
    whether it is c alone
to_lowercase         sentiment.rs:196      str      str_to_lowercase     `word.to_lowercase()`, lower_cow's owned case
to_lowercase         sentiment.rs:377      str      str_to_lowercase     `text.to_lowercase()` (analyze_with_config)
split_whitespace     sentiment.rs:394      str      split_whitespace     `lower.split_whitespace()`; lower: &str,
    analyze_fragment's parameter (:382): a &String from analyze_with_config (:378) or a trimmed sentence from
    analyze_sentences_with_config (:549)
trim_matches         sentiment.rs:396      str      trim_matches         `word.trim_matches(|c: char|
    !c.is_alphanumeric())`: the predicate not is_alphanumeric
is_alphanumeric      sentiment.rs:396      char     is_alphanumeric      that predicate's `c.is_alphanumeric()`
trim_end_matches     sentiment.rs:399      str      trim_end_matches     `word.trim_end_matches(|c: char|
    !c.is_alphanumeric()).len()`: that predicate, then str_len
is_alphanumeric      sentiment.rs:399      char     is_alphanumeric      that predicate's `c.is_alphanumeric()`
to_lowercase         sentiment.rs:524      str      str_to_lowercase     `text.to_lowercase()`
    (analyze_sentences_with_config)
trim                 sentiment.rs:545      str      trim                 `sentence.trim()`; sentence: &&str
    (split_sentences)
char_indices         sentiment.rs:588      str      char_indices         `text.char_indices()`; text: &str
    (split_sentences)
trim                 sentiment.rs:590      str      trim                 `text[start..i].trim()`, the text before a
    '.', '!' or '?'
len_utf8             sentiment.rs:594      char     len_utf8             `c.len_utf8()`; c: char of char_indices, the
    terminator
trim                 sentiment.rs:598      str      trim                 `text[start..].trim()`, the text after the last
    terminator
lines                traits/profile.rs:313 str      lines                `md.lines()`; md: &str
    (PersonalityProfile::from_markdown)
trim                 traits/profile.rs:316 str      trim                 `lines.next()?.trim()`, the name line
trim                 traits/profile.rs:317 str      trim                 `name_line.strip_prefix("# ")?.trim()`
trim                 traits/profile.rs:328 str      trim                 `line.trim()`
trim                 traits/profile.rs:332 String   trim                 `description_lines.join("\\n").trim()`; join
    gives a String
trim                 traits/profile.rs:347 str      trim                 `.map(|s| s.trim())` over `trimmed.split('|')`
find                 actr.rs:142           Iterator -                    `self.entries.iter_mut().find(..)`; entries:
    Vec<ActivationEntry>
find                 actr.rs:188           Iterator -                    `self.links.iter_mut().find(..)`; links:
    Vec<HebbianLink>
find                 actr.rs:224           Iterator -                    `self.entries.iter().find(..)`
find                 actr.rs:284           Iterator -                    `self.entries.iter_mut().find(..)`
contains             atomic_time.rs:183    Range    -                    `(0.0..24.0).contains(&h)`: Range<f64>
find                 belief.rs:279         Iterator -                    `self.beliefs.iter_mut().find(..)`
find                 belief.rs:306         Iterator -                    `self.beliefs.iter_mut().find(..)`
find                 belief.rs:315         Iterator -                    `self.beliefs.iter().find(..)`
rsplit_once          belief.rs:667         str      rsplit_once          `tag.rsplit_once(':')`; tag: &str; the char
    pattern ':'
contains             belief.rs:922         String   contains             `soul_text.contains(trait_name)`; soul_text:
    String (:907), trait_name: &'static str
find                 belief.rs:1119        Iterator -                    `self.beliefs.iter_mut().find(..)`
strip_prefix         belief.rs:1220        str      strip_prefix         `tag.strip_prefix("self:")`, a &str pattern
find                 belief.rs:1224        Iterator -                    `TraitKind::ALL.iter().find(..)`
find                 belief.rs:1229        Iterator -                    `SELF_TAG_ALIASES.iter().find(..)`
contains             intuition.rs:434      Vec      -                    `seen_sources.contains(source)`;
    seen_sources: Vec<SignalSource>
match_indices        monitor.rs:198        str      match_indices        `self.buffer[scan_from..].match_indices(['.',
    '!', '?'])`, a [char; 3] pattern
find                 mood/history.rs:125   Iterator -                    `dist.iter_mut().find(..)`; dist:
    Vec<(MoodState, usize)>
find                 mood/memory.rs:81     Iterator -                    `self.memories.iter_mut().find(..)`;
    memories: Vec<EmotionalMemory>
find                 mood/memory.rs:111    Iterator -                    `self.memories.iter().find(..)`
find                 mood/memory.rs:184    Iterator -                    `self.memories.iter().find(..)`
find                 mood/types.rs:455     Iterator -                    `self.active_causes.iter_mut().find(..)`;
    active_causes: Vec<ActiveCause>
contains             mood/types.rs:457     Vec      -                    `existing.emotions.contains(&e)`; emotions:
    Vec<Emotion>
contains             mood/types.rs:465     Vec      -                    `unique.contains(&e)`; unique: Vec<Emotion>
contains             mood/types.rs:492     Vec      -                    `c.emotions.contains(&emotion)`; emotions:
    Vec<Emotion>
find                 preference.rs:181     Iterator -                    `self.entries.iter_mut().find(..)`; entries:
    Vec<PreferenceEntry>
find                 preference.rs:206     Iterator -                    `self.entries.iter().find(..)`
find                 preference.rs:213     Iterator -                    `self.entries.iter().find(..)`
find                 relationship.rs:132   Iterator -                    `self.relationships.iter_mut().find(..)`;
    relationships: Vec<Relationship>
find                 relationship.rs:145   Iterator -                    `self.relationships.iter().find(..)`
find                 relationship.rs:152   Iterator -                    `self.relationships.iter_mut().find(..)`
contains             sentiment.rs:145      slice    -                    `NEGATORS.contains(&word)`; NEGATORS: &[&str],
    each compared by == (bytes)
ends_with            sentiment.rs:145      str      ends_with            `word.ends_with("n't")`; word: &str
ends_with            sentiment.rs:145      str      ends_with            `word.ends_with("n\\u{2019}t")`
find                 sentiment.rs:151      Iterator -                    `INTENSIFIERS.iter().find(..)`
contains             sentiment.rs:232      slice    -                    `SentimentLexicon::POSITIVE.contains(&word)`:
    &'static [&'static str]
contains             sentiment.rs:237      slice    -                    `SentimentLexicon::NEGATIVE.contains(&word)`
contains             sentiment.rs:242      slice    -                    `SentimentLexicon::TRUST.contains(&word)`
contains             sentiment.rs:247      slice    -                    `SentimentLexicon::CURIOSITY.contains(&word)`
contains             sentiment.rs:252      slice    -                    `SentimentLexicon::FRUSTRATION.contains(
    &word)`
contains             sentiment.rs:400      str      contains             `word[content_end..].contains(SCOPE_BREAKS)`;
    SCOPE_BREAKS: [char; 6] = '.', '!', '?', ',', ';', ':'
find                 sentiment.rs:553      Iterator -                    `emotion_sums.iter_mut().find(..)`;
    emotion_sums: Vec<(Emotion, f32)>
find                 sentiment.rs:606      Iterator -                    `emotions.iter_mut().find(..)`; emotions:
    &mut Vec<(Emotion, f32)>
strip_prefix         traits/profile.rs:317 str      strip_prefix         `name_line.strip_prefix("# ")`
starts_with          traits/profile.rs:339 str      starts_with          `trimmed.starts_with("| Trait")`
starts_with          traits/profile.rs:339 str      starts_with          `trimmed.starts_with("|---")`
starts_with          traits/profile.rs:345 str      starts_with          `trimmed.starts_with("| ")`
split                traits/profile.rs:347 str      split                `trimmed.split('|')`, the char pattern '|'
starts_with          traits/profile.rs:360 str      starts_with          `trimmed.starts_with("# ")`
"""

# Every placeholder of rustsrc.format_placeholders(), in its order: the placeholder (`{}`, `{:.N}`, `{:0W}`, `{:?}`),
# site, the argument as the fact resolves it, the argument's Rust type, model, and the Rust read by hand off
# rust-old/src (SPEC_SHA256's text) when the table was written; an indented line continues the note, which holds no
# `|` (--sites prints it in a Markdown table). A reference formats as its referent (`&f32` as f32, `&String` as
# String), so the type is the referent's. The models: `fixed` (`{:.N}` of an f32 or f64), `pad_int` (`{:0W}` of an
# integer), `display` (`{}` of an f32 or f64), `int_display` (`{}` of an integer), `text` (`{}` of a &str or String:
# its bytes), `Display:<Type>` (`{}` of a type with a Display of its own: DISPLAY_TYPES), `-` (not modelled).
FORMAT_SITES = """
{:02}  active_hours.rs:145   `w.start_hour`         u8             pad_int               ActiveHoursSchedule's Display,
    `{:02}:00–{:02}:00 ({:.0}%)`; w: &ActiveWindow, ActiveWindow.start_hour: u8
{:02}  active_hours.rs:145   `w.end_hour`           u8             pad_int               ActiveWindow.end_hour: u8
{:.0}  active_hours.rs:145   `w.activation * 100.0` f32            fixed                 activation: f32, so the product
    is f32
{}     archetype.rs:202      `a`                    &str           text                  IdentityContent::merge's
    `format!("{a}{separator}{b}")`; a: &str of `self.get(layer)` (Option<&str>, :93)
{}     archetype.rs:202      `separator`            &str           text                  merge's `separator: &str`
{}     archetype.rs:202      `b`                    &str           text                  `other.get(layer)`'s &str
{}     archetype.rs:228      `layer`                IdentityLayer  Display:IdentityLayer compose_preamble's
    `- **{}** — {}`; `for &layer in IdentityLayer::ALL`
{}     archetype.rs:228      `layer.description()`  &str           text                  `-> &'static str` (:56)
{}     archetype.rs:243      `layer`                IdentityLayer  Display:IdentityLayer compose_identity_prompt's
    `### {}\\n\\n{}\\n\\n`
{}     archetype.rs:243      `text`                 &str           text                  `content.get(layer)`'s &str
{}     archetype.rs:306      `layer`                IdentityLayer  Display:IdentityLayer ValidationError's Display,
    MissingRequired(layer): a &IdentityLayer
{}     archetype.rs:308      `layer`                IdentityLayer  Display:IdentityLayer TooLong { layer, length, max }
{}     archetype.rs:308      `length`               usize          int_display           TooLong.length: usize
{}     archetype.rs:308      `max`                  usize          int_display           TooLong.max: usize
{}     archetype.rs:311      `layer`                IdentityLayer  Display:IdentityLayer TooShort { layer, length, min }
{}     archetype.rs:311      `length`               usize          int_display           TooShort.length: usize
{}     archetype.rs:311      `min`                  usize          int_display           TooShort.min: usize
{}     archetype.rs:479      `members.len()`        usize          int_display           compose_crew_prompt's
    `\\n## Crew ({} members)\\n\\n`; members: &[CrewMember]
{}     archetype.rs:482      `member.name`          String         text                  CrewMember.name: String
{}     archetype.rs:485      `layer`                IdentityLayer  Display:IdentityLayer `**{}**: {}\\n\\n`
{}     archetype.rs:485      `text`                 &str           text                  `member.identity.get(layer)`
{}     belief.rs:1052        `prefix`               &str           text                  emotion_to_belief_tag's
    `format!("{prefix}:{agent}:{keyword}")`; (prefix, keyword): the match's (&str, &str) (:1030–1048)
{}     belief.rs:1052        `agent`                &str           text                  `agent_tag.unwrap_or(
    "unknown")`; agent_tag: Option<&str> (:1028)
{}     belief.rs:1052        `keyword`              &str           text                  the match's keyword
{}     belief.rs:1054        `prefix`               &str           text                  `format!("{prefix}:{keyword}")`
{}     belief.rs:1054        `keyword`              &str           text                  the match's keyword
{}     display_rules.rs:48   `target`               Emotion        Display:Emotion       DisplayRule's Display,
    `amplify {target} ×{factor:.1}`; Amplify { target: Emotion, factor: f32 }
{:.1}  display_rules.rs:48   `factor`               f32            fixed                 Amplify.factor: f32
{}     display_rules.rs:49   `target`               Emotion        Display:Emotion       DeAmplify.target: Emotion
{:.1}  display_rules.rs:49   `factor`               f32            fixed                 DeAmplify.factor: f32
{}     display_rules.rs:54   `source`               Emotion        Display:Emotion       `mask {source} →
    {replacement}`; Mask.source: Emotion
{}     display_rules.rs:54   `replacement`          Emotion        Display:Emotion       Mask.replacement: Emotion
{}     display_rules.rs:59   `qualifier`            Emotion        Display:Emotion       `qualify with {qualifier}
    ({intensity:.2})`; Qualify.qualifier: Emotion
{:.2}  display_rules.rs:59   `intensity`            f32            fixed                 Qualify.intensity: f32
{}     display_rules.rs:104  `self.name`            String         text                  CulturalContext's Display,
    `{} ({} rules)`; name: String
{}     display_rules.rs:104  `self.rules.len()`     usize          int_display           rules: Vec<DisplayRule>
{}     eq.rs:279             `eq.level()`           EqLevel        Display:EqLevel       compose_eq_prompt's
    `- Overall EQ: {} ({:.0}%)`; EqProfile::level returns EqLevel (:115)
{:.0}  eq.rs:279             `eq.overall() * 100.0` f32            fixed                 EqProfile::overall returns f32
    (:81)
{}     eq.rs:292             `branch`               EqBranch       Display:EqBranch      `- {branch}: {label}`; `for
    &branch in EqBranch::ALL`
{}     eq.rs:292             `label`                &str           text                  the match's &'static str
{}     error.rs:7            `.name`                String         text                  BhavaError's thiserror texts;
    UnknownTrait { name: String }
{}     error.rs:10           `.level`               String         text                  UnknownTraitLevel.level
{}     error.rs:10           `.trait_name`          String         text                  UnknownTraitLevel.trait_name
{}     error.rs:13           `.dimension`           String         text                  MoodOutOfRange.dimension
{}     error.rs:13           `.value`               f32            display               MoodOutOfRange.value: f32
{}     error.rs:16           `.name`                String         text                  UnknownLayer.name
{}     error.rs:19           `.id`                  String         text                  UnknownPreset.id
{}     error.rs:22           `.reason`              String         text                  InvalidConfig.reason
{}     error.rs:25           `.rate`                f32            display               InvalidDecayRate.rate: f32
{}     error.rs:29           `.0`                   reqwest::Error Display:reqwest::Error Network(#[from]
    reqwest::Error) under feature `ai` (:28), not carried (plan D7)
{}     error.rs:32           `.0`                   String         text                  Storage(String)
{:?}   macros.rs:23          `self`                 -              -                     not modelled: impl_display!'s
    `_ => return write!(f, "{:?}", self)`, the Debug text of a variant its invocation does not list. Each of the 27
    invocations in 2.1.0's library code lists every variant of its enum (checked by hand), and #[non_exhaustive] does
    not widen a match inside the defining crate, so the arm is never reached
{}     mood/prompt.rs:45     `mood_state`           MoodState      Display:MoodState     compose_mood_prompt's
    `## Current Mood: {}\\n\\n{}\\n`; EmotionalState::classify returns MoodState (mood/types.rs:382)
{}     mood/prompt.rs:45     `guide`                &str           text                  mood_tone_guide returns
    &'static str (:12)
{}     spirit.rs:153         `p.name`               String         text                  Spirit's compose_prompt,
    `- **{}** (intensity: {:.1}): {}`; Passion.name: String
{:.1}  spirit.rs:153         `p.intensity`          f32            fixed                 Passion.intensity: f32
{}     spirit.rs:153         `p.description`        String         text                  Passion.description: String
{}     spirit.rs:166         `i.source`             String         text                  Inspiration.source: String
{:.1}  spirit.rs:166         `i.impact`             f32            fixed                 Inspiration.impact: f32
{}     spirit.rs:166         `i.description`        String         text                  Inspiration.description:
    String
{}     spirit.rs:179         `p.trigger`            String         text                  Pain.trigger: String
{:.1}  spirit.rs:179         `p.severity`           f32            fixed                 Pain.severity: f32
{}     spirit.rs:179         `p.description`        String         text                  Pain.description: String
{}     traits/kind.rs:259    `n`                    i8             int_display           TraitLevel::from_numeric(n:
    i8)'s `trait level must be -2..=2, got {n}`, n outside -2..=2
{}     traits/profile.rs:229 `self.name`            String         text                  PersonalityProfile::blend's
    `format!("{}+{}", …)`; name: String (:69)
{}     traits/profile.rs:229 `other.name`           String         text                  other: &PersonalityProfile
{}     traits/profile.rs:291 `self.name`            String         text                  to_markdown's `# {}`
{}     traits/profile.rs:293 `desc`                 String         text                  `\\n{desc}`; desc: &String of
    `&self.description` (Option<String>, :70)
{}     traits/profile.rs:301 `kind`                 TraitKind      Display:TraitKind     to_markdown's trait table row;
    `for &kind in TraitKind::ALL`
{}     traits/profile.rs:301 `level`                TraitLevel     Display:TraitLevel    get_trait returns TraitLevel
    (:95)
{}     traits/profile.rs:301 `name`                 &str           text                  trait_level_name returns
    &'static str (traits/descriptions.rs:5)
{}     types.rs:87           `self.0`               f32            display               Normalized01(f32)'s Display,
    `write!(f, "{}", self.0)` (:31)
{}     types.rs:168          `self.0`               f32            display               Balanced11(f32)'s Display
    (:112)
{}     zodiac.rs:972         `rising`               ZodiacSign     Display:ZodiacSign    rising_display_context's
    `{rising} rising`; rising: ZodiacSign (:965)
"""
# The types whose own Display a FORMAT_SITES `{}` takes (`Display:<Type>`): type → (its Display in rust-old/src, the
# Cyrius file that ports it). The enums' is impl_display! (macros.rs:14–29: each variant's literal; the `{:?}` arm,
# FORMAT_SITES' macros.rs:23 row, never reached); an enum's names are its module's precision-free part,
# src/<module>_shared.cyr (plan §7; ADR 012 Decision 5), at the module's milestone.
DISPLAY_TYPES = {
    "IdentityLayer": ("impl_display!, archetype.rs:67", "src/archetype_shared.cyr (M4)"),
    "Emotion": ("impl_display!, mood/types.rs:36", "mood's src/<module>_shared.cyr (M3; plan §7: mood*.cyr)"),
    "MoodState": ("impl_display!, mood/types.rs:534", "mood's src/<module>_shared.cyr (M3; plan §7: mood*.cyr)"),
    "EqBranch": ("impl_display!, eq.rs:207", "src/eq_shared.cyr (M5)"),
    "EqLevel": ("impl_display!, eq.rs:230", "src/eq_shared.cyr (M5)"),
    "TraitKind": ("impl_display!, traits/kind.rs:185", "src/traits_shared.cyr (M2)"),
    "TraitLevel": ("impl_display!, traits/kind.rs:265", "src/traits_shared.cyr (M2)"),
    "ZodiacSign": ("impl_display!, zodiac.rs:97", "src/zodiac_shared.cyr (M8)"),
    "reqwest::Error": ("reqwest's own: BhavaError::Network(#[from] reqwest::Error), feature `ai`, error.rs:28–30",
                       "none: BhavaError::Network is not carried (plan D7)"),
}
# sha256 of rust-old/src's .rs files, each as its path, its byte length and its bytes, in path order (libm_model.py's
# spec_digest): the text both tables were read off (bhava 2.1.0).
SPEC_SHA256 = "c0654aa91e7c316debb6b59ee501e416dea1c2229fd3c785026daf3e48487ee8"
TEXT_RECEIVERS = ("str", "String", "char")
OTHER_RECEIVERS = ("Iterator", "slice", "Vec", "Range")
INT_TYPES = ("u8", "u16", "u32", "u64", "usize", "i8", "i16", "i32", "i64", "isize")
FLOAT_TYPES = ("f32", "f64")
FLOAT_WIDTH = {"f32": 32, "f64": 64}          # the width a float row's model (display, fixed) is called at
TEXT_TYPES = ("&str", "String")
NUMERIC_MODELS = ("fixed", "pad_int", "display", "int_display")
MODELS = {f.__name__: f for f in (
    is_alphabetic, is_numeric, is_alphanumeric, is_whitespace, is_cased, is_case_ignorable, to_lower,
    char_to_lowercase, str_to_lowercase, len_utf8, encode_utf8, chars, chars_count, char_indices, str_len,
    split_whitespace, trim, trim_start, trim_end, lines, trim_matches, trim_start_matches, trim_end_matches, contains,
    starts_with, ends_with, strip_prefix, strip_suffix, split, split_inclusive, rsplit_once, match_indices,
    eq_ignore_ascii_case, fixed, display, pad_int, int_display, utf8_next, utf8_chunks, from_utf8_lossy, utf8_error,
    from_utf8)}
_FORMAT_ROW = re.compile(r"(\{\}|\{:[^}\s]+\})\s+([\w/]+\.rs:\d+)\s+`([^`]+)`\s+(\S+)\s+(\S+)\s+(\S.*)")


def _table(text, what):
    """The rows of a site table: five columns, the last (the note) running on over indented lines."""
    rows = []
    for no, line in enumerate(text.strip("\n").split("\n"), 1):
        if line[:1].isspace():
            if not rows:
                raise ValueError(f"text_ref: {what} line {no} continues no row")
            rows[-1][4] += " " + line.strip()
            continue
        parts = line.split(None, 4)
        if len(parts) != 5 or not re.fullmatch(r"[\w/]+\.rs:\d+", parts[1]):
            raise ValueError(f"text_ref: {what} line {no} is not `name site receiver model note`: {line!r}")
        rows.append(parts)
    return [tuple(r) for r in rows]


def text_sites():
    """[(method, site, receiver, model, note)] of TEXT_SITES, in its order."""
    return _table(TEXT_SITES, "TEXT_SITES")


def format_sites():
    """[(spec, site, argument, Rust type, model, note)] of FORMAT_SITES, in its order, spec as rustsrc records it: ''
    for `{}`, '.1' for `{:.1}`, '02' for `{:02}`, '?' for `{:?}`."""
    rows = []
    for no, line in enumerate(FORMAT_SITES.strip("\n").split("\n"), 1):
        if line[:1].isspace():
            if not rows:
                raise ValueError(f"text_ref: FORMAT_SITES line {no} continues no row")
            rows[-1][5] += " " + line.strip()
            continue
        m = _FORMAT_ROW.fullmatch(line)
        if not m:
            raise ValueError(f"text_ref: FORMAT_SITES line {no} is not `{{placeholder}} site `argument` type model "
                             f"note`: {line!r}")
        rows.append([m[1][2:-1], m[2], m[3], m[4], m[5], m[6]])
    return [tuple(r) for r in rows]


def _placeholder(spec):
    """The placeholder of a recorded spec: '' → `{}`, '.1' → `{:.1}`."""
    return "{" + (":" + spec if spec else "") + "}"


def _format_model(spec, ty):
    """(the model a placeholder of this spec takes for an argument of this type, the types that model takes), or None
    when no model fits the spec."""
    if re.fullmatch(r"\.\d+", spec):
        return "fixed", FLOAT_TYPES
    if re.fullmatch(r"0\d+", spec):
        return "pad_int", INT_TYPES
    if spec == "?":
        return "-", ("-",)
    if spec != "":
        return None
    for model, types in (("display", FLOAT_TYPES), ("int_display", INT_TYPES), ("text", TEXT_TYPES)):
        if ty in types:
            return model, types
    return f"Display:{ty}", tuple(DISPLAY_TYPES)


def _table_problems():
    """The site tables' own consistency, without the facts: each a line naming the row."""
    out = []
    for name, site, recv, model, _ in text_sites():
        if recv in TEXT_RECEIVERS:
            if not callable(MODELS.get(model)):
                out.append(f"TEXT_SITES `{name}` at {site}: the model `{model}` is not a function of text_ref")
        elif recv in OTHER_RECEIVERS:
            if model != "-":
                out.append(f"TEXT_SITES `{name}` at {site}: a {recv} receiver is not text, yet has the model `{model}`")
        else:
            out.append(f"TEXT_SITES `{name}` at {site}: the receiver `{recv}` is none of "
                       f"{', '.join(TEXT_RECEIVERS + OTHER_RECEIVERS)}")
    for spec, site, arg, ty, model, _ in format_sites():
        where = f"FORMAT_SITES `{_placeholder(spec)}` `{arg}` at {site}"
        if model in NUMERIC_MODELS and not callable(MODELS.get(model)):
            out.append(f"{where}: the model `{model}` is not a function of text_ref")
        want = _format_model(spec, ty)
        if want is None:
            out.append(f"{where}: no model for the spec")
        elif ty not in want[1]:
            out.append(f"{where}: `{want[0]}` takes {', '.join(want[1])}, not {ty}" if want[0][:8] != "Display:" else
                       f"{where}: {ty} is none of {', '.join(FLOAT_TYPES + INT_TYPES + TEXT_TYPES)}, and DISPLAY_TYPES "
                       f"has no row for it")
        elif model != want[0]:
            out.append(f"{where}: the model of a `{_placeholder(spec)}` of {ty} is `{want[0]}`, not `{model}`")
    return out


def _spec_digest(spec):
    """libm_model.py's spec_digest: sha256 over rust-old/src's .rs files in path order, each as its path, its byte
    length and its bytes."""
    h = hashlib.sha256()
    for path in sorted(spec.rglob("*.rs"), key=lambda p: p.relative_to(spec).as_posix()):
        data = path.read_bytes()
        h.update(path.relative_to(spec).as_posix().encode() + b"\n" + str(len(data)).encode() + b"\n" + data)
    return h.hexdigest()


def _one_line(exc):
    """An exception as one line: its type and its text, whitespace runs folded."""
    return f"{type(exc).__name__}: {' '.join(str(exc).split())}"


def sites(root=None):
    """`--sites`: the recorded facts rustsrc.text_method_sites() and str_pattern_sites() against TEXT_SITES, and
    format_placeholders() and format_spec_sites() against FORMAT_SITES, its numeric `{}` rows against rustsrc's
    SPEC_FACTS['format_numeric_displays'] (the module docstring); prints the tables, every difference, and the summary
    line. Returns 0 when they agree, 1 on a difference or facts that cannot be read, 2 when rustsrc.py or spec_facts.py
    does not import."""
    root = pathlib.Path(root if root is not None else ROOT)
    if str(HERE) not in sys.path:
        sys.path.insert(0, str(HERE))
    try:
        import rustsrc as rs
        import spec_facts
    except (Exception, SystemExit) as exc:      # any failure, a SyntaxError mid-edit or spec_facts' SystemExit included
        print(f"text_ref --sites: rustsrc.py does not import ({_one_line(exc)})", file=sys.stderr)
        return 2
    checking = spec_facts.MODE == "check"
    spec = root / "rust-old" / "src"
    if checking and not spec.is_dir():
        print(f"text_ref --sites: no spec at {spec}: BHAVA_SPEC=check reads 2.1.0's source (rust-old/ goes after 3.0); "
              f"unset, --sites reads the recorded facts ({spec_facts.REL})", file=sys.stderr)
        return 1
    try:
        rs.set_root(root)
        found_text = collections.Counter((name, f"{rs.module_relpath(mod)}:{line}")
                                         for name, mod, line in rs.text_method_sites() + rs.str_pattern_sites())
        found_ph = [(spec_, arg, f"{rs.module_relpath(mod)}:{line}")
                    for spec_, arg, mod, line in rs.format_placeholders()]
        found_spec = collections.Counter((spec_, f"{rs.module_relpath(mod)}:{line}")
                                         for spec_, mod, line in rs.format_spec_sites())
        numeric_record = collections.Counter((spec_, arg, f"{rs.module_relpath(mod)}:{line}")
                                             for spec_, arg, mod, line in rs.SPEC_FACTS["format_numeric_displays"])
    except (ValueError, OSError, KeyError, TypeError, spec_facts.SpecTextError) as exc:
        print(f"text_ref --sites: cannot read the spec's facts under {root}: {_one_line(exc)}", file=sys.stderr)
        return 1
    digest = None
    if checking:
        spec_facts.need_text(spec, "rust-old/src's .rs files (SPEC_SHA256)")
        digest = _spec_digest(spec)
    trows = text_sites()
    frows = format_sites()
    source = (f"read from rust-old/src under {root} (BHAVA_SPEC=check), each fact's record ({spec_facts.REL}) "
              f"required to agree" if checking else f"as rustsrc's facts record them ({spec_facts.REL}; D17)")
    print(f"text_ref --sites: bhava 2.1.0's library code, every call of {len(rs.TEXT_METHODS)} text methods and "
          f"{len(rs.STR_PATTERN_METHODS)} pattern-taking str methods and every format placeholder, {source}")
    print()
    print("| Method | Site | Receiver | Model | Rust |")
    print("|---|---|---|---|---|")
    for name, site, recv, model, note in trows:
        print(f"| `{name}` | {site} | {recv} | {model if model == '-' else '`' + model + '`'} | {note} |")
    print()
    print("| Placeholder | Site | Argument | Type | Model | Rust |")
    print("|---|---|---|---|---|---|")
    for spec_, site, arg, ty, model, note in frows:
        print(f"| `{_placeholder(spec_)}` | {site} | `{arg}` | {ty} | {model if model == '-' else '`' + model + '`'} "
              f"| {note} |")
    print()
    print("| Type | Its Display | Ported by |")
    print("|---|---|---|")
    for ty, (impl, port) in DISPLAY_TYPES.items():
        print(f"| {ty} | {impl} | {port} |")
    print()
    problems = _table_problems()
    want_text = collections.Counter((name, site) for name, site, _, _, _ in trows)
    want_ph = [(spec_, arg, site) for spec_, site, arg, _, _, _ in frows]
    want_spec = collections.Counter((spec_, site) for spec_, site, _, _, _, _ in frows if spec_)
    numeric_table = collections.Counter((spec_, arg, site) for spec_, site, arg, _, model, _ in frows
                                        if model in ("display", "int_display"))
    for key in sorted(set(found_text) | set(want_text)):
        if found_text[key] != want_text[key]:
            problems.append(f"`{key[0]}` at {key[1]}: the spec has {found_text[key]}, TEXT_SITES {want_text[key]}")
    found_c, want_c = collections.Counter(found_ph), collections.Counter(want_ph)
    for key in sorted(set(found_c) | set(want_c)):
        if found_c[key] != want_c[key]:
            problems.append(f"`{_placeholder(key[0])}` of `{key[1]}` at {key[2]}: the spec has {found_c[key]}, "
                            f"FORMAT_SITES {want_c[key]}")
    if found_c == want_c and found_ph != want_ph:
        i = next(i for i, (a, b) in enumerate(zip(found_ph, want_ph)) if a != b)
        problems.append(f"FORMAT_SITES' row {i + 1} is `{_placeholder(want_ph[i][0])}` of `{want_ph[i][1]}` at "
                        f"{want_ph[i][2]}; the spec's placeholder {i + 1} is `{_placeholder(found_ph[i][0])}` of "
                        f"`{found_ph[i][1]}` at {found_ph[i][2]} (the same placeholders in another order)")
    for key in sorted(set(found_spec) | set(want_spec)):
        if found_spec[key] != want_spec[key]:
            problems.append(f"`{_placeholder(key[0])}` at {key[1]}: format_spec_sites() has {found_spec[key]}, "
                            f"FORMAT_SITES {want_spec[key]}")
    for key in sorted(set(numeric_record) | set(numeric_table)):
        if numeric_record[key] != numeric_table[key]:
            problems.append(f"`{_placeholder(key[0])}` of `{key[1]}` at {key[2]}: rustsrc's SPEC_FACTS"
                            f"['format_numeric_displays'] has {numeric_record[key]}, FORMAT_SITES {numeric_table[key]} "
                            f"`display` or `int_display` rows")
    if digest is not None and digest != SPEC_SHA256:
        problems.append(f"the spec's source: sha256 {digest}, SPEC_SHA256 {SPEC_SHA256}. The tables' receivers and "
                        f"types were read by hand off SPEC_SHA256's text: read every site again, then update both")
    for p in problems:
        print(f"MISMATCH {p}")
    on_text = sum(k for (name, site), k in found_text.items()
                  if any(r[0] == name and r[1] == site and r[2] in TEXT_RECEIVERS for r in trows))
    numeric_keys = {(spec_, arg, site) for spec_, site, arg, _, model, _ in frows if model in NUMERIC_MODELS}
    numeric = sum(1 for key in found_ph if key in numeric_keys)
    if checking:
        if digest == SPEC_SHA256:
            print("The spec's source is SPEC_SHA256's text, from which the receivers and types were read.")
    else:
        print("The receivers and types are the tables', read by hand off SPEC_SHA256's text (BHAVA_SPEC=check holds "
              "rust-old/src to it while rust-old/ exists).")
    print(f"text_ref --sites: {sum(found_text.values())} text sites ({on_text} on text), {len(found_ph)} format "
          f"placeholders ({numeric} numeric), {'not ' if problems else ''}as frozen; {len(problems)} differences")
    return 1 if problems else 0


# ── --agree: gen_ucd.py's tables against this model (ADR 014 Text 5; P5's Python half) ──

# Rust 1.100's fast paths (core/src/char/methods.rs:798–804, :1024–1030, :1054–1060, :1088–1094, :829–835,
# :1300–1306), stated a second time, as data, for --agree's gen_ucd side (this model's predicates write them out as
# code above): {predicate: (the ranges true before any table, the last code point the fast path answers false, the
# gen_ucd tables whose union answers the rest)}.
FAST_PATHS = {
    "is_alphabetic": (((0x41, 0x5A), (0x61, 0x7A)), 0xA9, ("Alphabetic",)),
    "is_numeric": (((0x30, 0x39),), 0xB1, ("N",)),
    "is_alphanumeric": (((0x30, 0x39), (0x41, 0x5A), (0x61, 0x7A)), 0xA9, ("Alphabetic", "N")),
    "is_whitespace": (((0x09, 0x0D), (0x20, 0x20)), 0x84, ("White_Space",)),
    "is_cased": (((0x41, 0x5A), (0x61, 0x7A)), 0xA9, ("Cased",)),
    "is_case_ignorable": (((0x27, 0x27), (0x2E, 0x2E), (0x3A, 0x3A), (0x5E, 0x5E), (0x60, 0x60)), 0x7F,
                          ("Case_Ignorable",)),
}
AGREE_SHOWN = 100                       # --agree prints at most this many MISMATCH lines


def _use_ucd(path):
    """Read the extracts from path from now on (--agree's root), the cache emptied."""
    global UCD
    UCD = pathlib.Path(path)
    _CACHE.clear()


def _fast_path_pred(name, has):
    """FAST_PATHS[name] over has(table, code point): Rust's predicate on another model's tables."""
    true_ranges, false_to, tables = FAST_PATHS[name]

    def pred(c):
        if any(lo <= c <= hi for lo, hi in true_ranges):
            return True
        if c <= false_to:
            return False
        return any(has(t, c) for t in tables)
    return pred


def agree(root=None):
    """`--agree`: this model's six predicates and char_to_lowercase against gen_ucd.load(root)'s tables (has, with
    FAST_PATHS applied, and lower_of) at every scalar value, in this process. This model's tables are built first,
    from root's scripts/oracle/ucd/, before gen_ucd.py is imported (never from it). Prints every difference (the first
    AGREE_SHOWN as MISMATCH lines) and the summary line; returns 0 when they agree, 1 on a difference or extracts
    either refuses, 2 when gen_ucd.py does not import or cannot load rustsrc.py (its HostFailure)."""
    root = pathlib.Path(root if root is not None else ROOT)
    _use_ucd(root / "scripts" / "oracle" / "ucd")
    try:
        for name in SECTIONS:
            prop(name)
        _n_set()
        lower_map()
    except UcdError as exc:
        print(f"text_ref --agree: text_ref's reader refuses the extracts under {root}: {exc}", file=sys.stderr)
        return 1
    if str(HERE) not in sys.path:
        sys.path.insert(0, str(HERE))
    try:
        import gen_ucd
    except (Exception, SystemExit) as exc:      # any failure, a SyntaxError mid-edit included
        print(f"text_ref --agree: gen_ucd.py does not import ({_one_line(exc)})", file=sys.stderr)
        return 2
    try:
        tables = gen_ucd.load(root)
    except gen_ucd.HostFailure as exc:          # rustsrc.py does not import, whatever the exception
        print(f"text_ref --agree: gen_ucd cannot load: {' '.join(str(exc).split())}", file=sys.stderr)
        return 2
    except (gen_ucd.Refusal, gen_ucd.UcdError) as exc:
        print(f"text_ref --agree: gen_ucd refuses the extracts under {root}: {exc}", file=sys.stderr)
        return 1
    ours = [MODELS[name] for name in FAST_PATHS]
    theirs = [_fast_path_pred(name, tables.has) for name in FAST_PATHS]
    print(f"text_ref --agree: text_ref's own tables (read from {UCD} before gen_ucd.py was imported) against "
          f"gen_ucd.load()'s at every scalar value: {', '.join(FAST_PATHS)} (gen_ucd's tables under Rust 1.100's fast "
          f"paths, FAST_PATHS) and char_to_lowercase against lower_of")
    agreeing = differences = 0
    for c in range(0x110000):
        if 0xD800 <= c <= 0xDFFF:
            continue
        bad = [f"{name}: text_ref {a}, gen_ucd {b}" for name, f, g in zip(FAST_PATHS, ours, theirs)
               if (a := f(c)) != (b := g(c))]
        low, glow = char_to_lowercase(c), "".join(map(chr, tables.lower_of(c)))
        if low != glow:
            bad.append(f"char_to_lowercase: text_ref {' '.join(f'{ord(x):04X}' for x in low)}, gen_ucd lower_of "
                       f"{' '.join(f'{ord(x):04X}' for x in glow)}")
        for text in bad:
            differences += 1
            if differences <= AGREE_SHOWN:
                print(f"MISMATCH U+{c:04X} {text}")
        agreeing += not bad
    if differences > AGREE_SHOWN:
        print(f"MISMATCH … and {differences - AGREE_SHOWN} more")
    print(f"text_ref --agree: gen_ucd and text_ref agree on {agreeing} scalar values ({len(FAST_PATHS)} predicates "
          f"and the lowercase); {differences} differences")
    return 1 if differences else 0


# ── the self-test ──

class _Rng:
    """xorshift64* (gen.py's generator): deterministic on every host and Python."""

    def __init__(self, seed):
        self.x = seed & 0xFFFFFFFFFFFFFFFF or 1

    def u64(self):
        x = self.x
        x ^= x >> 12
        x ^= (x << 25) & 0xFFFFFFFFFFFFFFFF
        x ^= x >> 27
        self.x = x
        return (x * 0x2545F4914F6CDD1D) & 0xFFFFFFFFFFFFFFFF

    def below(self, n):
        return self.u64() % n


SEED = 0x62686176                       # "bhav", gen.py's base; each draw below adds its own offset


POOL_CAP = 8                            # --full's most workers


def _cpus():
    """The CPUs this process may run on: os.process_cpu_count() (Python 3.13 on, the affinity mask), else the
    affinity mask's size, else os.cpu_count()."""
    count = getattr(os, "process_cpu_count", None)
    n = count() if count else None
    if n is None and hasattr(os, "sched_getaffinity"):
        n = len(os.sched_getaffinity(0))
    return n or os.cpu_count() or 1


def _pool_workers(tasks):
    """--full's pool size for `tasks` tasks: min(tasks, POOL_CAP, _cpus() // 2), so it takes at most half the CPUs
    this process may use; below 2, serial."""
    return min(tasks, POOL_CAP, _cpus() // 2)


def _pool_map(fn, tasks, pool=False):
    """[fn(*t) for t in tasks]: serially in this process, or with pool (--full) in a fork pool of _pool_workers
    worker processes where the host has fork and two or more workers (the same results, in the same order)."""
    ctx = None
    if pool:
        try:
            ctx = multiprocessing.get_context("fork")
        except ValueError:
            ctx = None
    workers = _pool_workers(len(tasks))
    if ctx is None or workers < 2:
        return [fn(*t) for t in tasks]
    with concurrent.futures.ProcessPoolExecutor(max_workers=workers, mp_context=ctx) as executor:
        return list(executor.map(_star, [(fn, t) for t in tasks]))


def _star(job):
    fn, args = job
    return fn(*args)


def _lossy_by_next(b):
    """from_utf8_lossy built on utf8_next's step alone (the decoder text.cyr will have)."""
    out = []
    i = 0
    n = len(b)
    while i < n:
        cp, k = _utf8_next(b, i)
        out.append(chr(cp) if cp >= 0 else "\ufffd")
        i += k
    return "".join(out)


def _utf8_case(b):
    """None when the models agree with Python's codec on b, else a message: Utf8Chunks' lossy text and utf8_next's
    both equal 'replace'; run_utf8_validation's answer is 'strict''s (valid, or its error's start, its length for an
    invalid sequence, and None for one cut short by the end, Python's "unexpected end of data"); from_utf8 of a valid
    b is 'strict''s text; and from 16 bytes on, the validator's answer does not depend on the alignment."""
    want = b.decode("utf-8", "replace")
    lossy = "".join([v + ("\ufffd" if bad else "") for v, bad in _utf8_chunks(b)])
    if lossy != want:
        return f"{b.hex()}: from_utf8_lossy {lossy!r}, Python's 'replace' {want!r}"
    if _lossy_by_next(b) != want:
        return f"{b.hex()}: utf8_next decodes {_lossy_by_next(b)!r}, Python's 'replace' {want!r}"
    err = _utf8_error(b, 0)
    try:
        strict = b.decode("utf-8")
    except UnicodeDecodeError as exc:
        cut = exc.reason == "unexpected end of data"
        if err is None or err[0] != exc.start or (err[1] is None) != cut or \
                (err[1] is not None and err[1] != exc.end - exc.start):
            return f"{b.hex()}: utf8_error {err}; Python {exc.reason!r} at {exc.start}..{exc.end}"
    else:
        if err is not None or from_utf8(b) != strict:
            return f"{b.hex()}: utf8_error {err}, from_utf8 {from_utf8(b)!r}; Python decodes {strict!r}"
    if len(b) >= 16:
        for align in (1, 3, 5, 7, None):
            if _utf8_error(b, align) != err:
                return f"{b.hex()}: utf8_error at align {align} is {_utf8_error(b, align)}, at 0 {err}"
    return None


def _opens_long(b0, b1):
    """b0 b1 begin a 3- or 4-byte sequence (a lead E0–F4 and a second byte in its range), so a third byte is that
    sequence's own: 1,216 such pairs."""
    return UTF8_CHAR_WIDTH[b0] >= 3 and _second_ok(b0, b1)


def _utf8_lead(b0, seed=None):
    """The sequences that start with b0: b0 alone, b0 and every second byte, and three-byte ones: with seed None every
    third byte; else every third byte after a pair that _opens_long, and after any other pair two drawn from
    _Rng(seed + b0). (count, the first failure or None)."""
    bad = _utf8_case(bytes((b0,)))
    if bad:
        return 1, bad
    n = 1
    rng = None if seed is None else _Rng(seed + b0)
    for b1 in range(256):
        two = bytes((b0, b1))
        bad = _utf8_case(two)
        n += 1
        if bad:
            return n, bad
        thirds = range(256) if rng is None or _opens_long(b0, b1) else (rng.below(256), rng.below(256))
        for b2 in thirds:
            bad = _utf8_case(two + bytes((b2,)))
            n += 1
            if bad:
                return n, bad
    return n, None


# The bytes a 4- to 8-byte draw takes most: the edges of every range UTF-8's grammar names.
_EDGE_BYTES = bytes((0x00, 0x41, 0x7F, 0x80, 0x8F, 0x90, 0x9F, 0xA0, 0xBF, 0xC0, 0xC1, 0xC2, 0xDF, 0xE0, 0xE1, 0xEC,
                     0xED, 0xEE, 0xEF, 0xF0, 0xF1, 0xF3, 0xF4, 0xF5, 0xFF))


def _utf8_sample(seed, count):
    """count seeded draws, in turn: 4 to 8 uniform bytes; 4 to 8 bytes mostly grammar edges; 4 to 8 bytes of valid
    text, cut and sometimes damaged; 16 to 64 bytes, mostly ASCII, damaged (the validator's word-aligned path).
    (count, the first failure or None)."""
    rng = _Rng(seed)
    for k in range(count):
        n = 4 + rng.below(5)
        mode = k % 4
        if mode == 0:
            b = bytes(rng.below(256) for _ in range(n))
        elif mode == 1:
            b = bytes(_EDGE_BYTES[rng.below(len(_EDGE_BYTES))] if rng.below(4) else rng.below(256) for _ in range(n))
        elif mode == 2:
            text = bytearray()
            while len(text) < n:
                c = rng.below(0x110000)
                text += encode_utf8(rng.below(0x80) if 0xD800 <= c <= 0xDFFF else c)
            text = text[:n]
            if rng.below(2):
                text[rng.below(n)] = _EDGE_BYTES[rng.below(len(_EDGE_BYTES))]
            b = bytes(text)
        else:
            n = 16 + rng.below(49)
            text = bytearray(0x20 + rng.below(0x5F) for _ in range(n))
            for _ in range(rng.below(3)):
                text[rng.below(n)] = _EDGE_BYTES[rng.below(len(_EDGE_BYTES))]
            b = bytes(text)
        bad = _utf8_case(b)
        if bad:
            return k + 1, bad
    return count, None


def _scalar_block(lo, hi, step=1):
    """encode_utf8, len_utf8, utf8_next and the reverse decoder (Final_Sigma's) over the scalar values of range(lo,
    hi, step), against Python's encoder: (count, the first failure or None)."""
    n = 0
    for c in range(lo, hi, step):
        if 0xD800 <= c <= 0xDFFF:
            continue
        b = encode_utf8(c)
        cut = utf8_next(b[:-1] + b"A", 0)[0]                  # the last byte replaced: broken unless ASCII
        if b != chr(c).encode("utf-8") or len_utf8(c) != len(b) or utf8_next(b, 0) != (c, len(b)) or \
                utf8_next(b + b"\x80", 0) != (c, len(b)) or cut != (-1 if c > 0x7F else 0x41) or \
                _next_code_point_reverse(b"a" + b, len(b) + 1) != (c, 1):
            return n, f"U+{c:04X}: encode_utf8 {b.hex()}, len_utf8 {len_utf8(c)}, utf8_next {utf8_next(b, 0)}"
        n += 1
    return n, None


def _utf8_task(kind, *args):
    return {"lead": _utf8_lead, "sample": _utf8_sample, "scalar": _scalar_block}[kind](*args)


# The default self-test's 38,228 scalar values: every one below U+0840 (the 1- and 2-byte encodings, and the 64 past
# U+0800), the 64 beside each other edge of len_utf8 or of the surrogates (below U+D800, from U+E000, on each side of
# U+10000, the last 64 below U+110000), and every 31st of the rest. Disjoint (lo, hi, step) blocks; --full takes every
# scalar value.
SCALAR_SAMPLE = ((0, 0x840, 1), (0x840, 0xD7C0, 31), (0xD7C0, 0xD800, 1), (0xE000, 0xE040, 1), (0xE040, 0xFFC0, 31),
                 (0xFFC0, 0x10040, 1), (0x10040, 0x10FFC0, 31), (0x10FFC0, 0x110000, 1))


def _utf8_tasks(full):
    """The UTF-8 sweeps' tasks: with full, every 1-, 2- and 3-byte sequence (256 leads), the 64 seeded samples of 4,000
    draws, and every scalar value in 32 blocks; else every 1- and 2-byte sequence with the sampled third bytes
    (_utf8_lead's seed), the first 8 of those samples, and SCALAR_SAMPLE."""
    if full:
        return ([("lead", b0) for b0 in range(256)]
                + [("sample", SEED + 0x7538 + k, 4000) for k in range(64)]                 # "u8"
                + [("scalar", lo, lo + 0x8800) for lo in range(0, 0x110000, 0x8800)])
    return ([("lead", b0, SEED + 0x6233) for b0 in range(256)]                              # "b3"
            + [("sample", SEED + 0x7538 + k, 4000) for k in range(8)]
            + [("scalar",) + block for block in SCALAR_SAMPLE])


def _fixed_by_fraction(x, prec):
    """An independent {:.prec}: the exact value (fractions.Fraction) times 10^prec, rounded half to even, its digits
    placed; '-' by the sign bit; NaN, inf, -inf."""
    if x != x:
        return "NaN"
    if math.isinf(x):
        return "inf" if x > 0 else "-inf"
    q = fractions.Fraction(abs(x)) * 10 ** prec
    n, r = divmod(q.numerator, q.denominator)
    if 2 * r > q.denominator or (2 * r == q.denominator and n % 2 == 1):
        n += 1
    digits = str(n)
    if prec:
        digits = digits.rjust(prec + 1, "0")
        digits = digits[:-prec] + "." + digits[-prec:]
    return ("-" if math.copysign(1.0, x) < 0 else "") + digits


def _f32(x):
    return struct.unpack("<f", struct.pack("<f", x))[0]


def _from_bits(bits, width):
    if width == 64:
        return struct.unpack("<d", struct.pack("<Q", bits))[0]
    return struct.unpack("<f", struct.pack("<I", bits))[0]


def _bits(x, width):
    if width == 64:
        return struct.unpack("<Q", struct.pack("<d", x))[0]
    return struct.unpack("<I", struct.pack("<f", x))[0]


def _fixed_values(width):
    """The values fixed() is checked on at this width: the specials, exact ties at every precision 0..30 (j / 2^q, j
    odd), decimal near-ties, decade edges, subnormals, huge values, seeded bit patterns, and the neighbours of the
    specials, ties and texts, each with both signs; binary32 values at width 32."""
    rng = _Rng(SEED + 0x6678 + width)          # "fx"
    mbits = 52 if width == 64 else 23
    ebits = 11 if width == 64 else 8
    top = (1 << (mbits + ebits)) - 1           # above the largest finite magnitude's bits: below() excludes it
    rnd = (lambda v: v) if width == 64 else _f32
    vals = [_from_bits(b, width) for b in (0, 1, (1 << mbits) - 1, 1 << mbits, top - (1 << mbits))]
    vals += [1.0, 0.5, 2.0, 10.0, 100.0, float("inf"), float("nan")]
    for q in range(1, 32):                     # exact ties at precision q - 1: j / 2^q, j odd
        for size in (1, 3, 8, 16, 24 if width == 32 else 40, mbits):
            j = (rng.below(1 << size) | 1) if size > 1 else 1
            vals.append(rnd(math.ldexp(j, -q)))
    texts = ["0.125", "2.675", "1.005", "0.045", "99.995", "9.5", "0.95", "9.95", "0.995", "0.0005", "123456.5",
             "8388607.5", "4503599627370495.5", "1.5", "2.5", "0.05", "0.15", "0.25", "0.35", "0.025", "0.0000001",
             "999.9995", "0.000049999", "340282346638528859811704183484516925440", "10000000000000000000000",
             "100000000000000000000000", "9007199254740993", "0.3", "0.7", "9.999999999999998"]
    vals += [rnd(float(t)) for t in texts]
    if width == 64:
        vals += [1e300, 2.0 ** 1000, 1.7976931348623157e308]
    for _ in range(120):                       # decimal near-ties: d.dd…d5 at 0 to 12 decimals
        p = rng.below(13)
        t = f"{rng.below(10 ** rng.below(7))}.{rng.below(10 ** p):0{p}d}5" if p else f"{rng.below(10 ** 6)}.5"
        vals.append(rnd(float(t)))
    for _ in range(80):                        # subnormals
        vals.append(_from_bits(1 + rng.below((1 << mbits) - 1), width))
    for _ in range(80):                        # huge: the top eighth of the exponents
        e = (1 << ebits) - 2 - rng.below(1 << (ebits - 3))
        vals.append(_from_bits((e << mbits) | rng.below(1 << mbits), width))
    for _ in range(260):                       # uniform finite bit patterns
        vals.append(_from_bits(rng.below(top - (1 << mbits) + 1), width))
    near = []
    for v in vals[:220]:
        if math.isfinite(v) and v != 0:
            b = _bits(v, width)
            near += [_from_bits(b + 1, width), _from_bits(b - 1, width)]
    vals += [v for v in near if math.isfinite(v)]
    out = []
    for v in vals:
        out += [v, -v]
    return out


def _fixed_block(width, values):
    """fixed() of each value at every precision 0..30 against _fixed_by_fraction and Python's %.*f (finite values),
    at width 64 too for binary32 values; and, at precisions 0, 1, 3, 17 and 30, with each other scaling estimate
    dragon.rs:307's contract allows (strictly below its upper bound, where the first digit stays below 10). (count, the
    first failure or None)."""
    n = 0
    ten = fractions.Fraction(10)
    for x in values:
        for prec in range(31):
            got = fixed(x, prec, width)
            want = _fixed_by_fraction(x, prec)
            if got != want:
                return n, f"fixed({x!r}, {prec}, {width}) = {got!r}; the Fraction rounding gives {want!r}"
            if math.isfinite(x):
                py = "%.*f" % (prec, x)
                if math.copysign(1.0, x) < 0 and not py.startswith("-"):
                    py = "-" + py
                if got != py:
                    return n, f"fixed({x!r}, {prec}) = {got!r}; Python's %.*f gives {py!r}"
            if width == 32 and fixed(x, prec, 64) != got:
                return n, f"fixed({x!r}, {prec}) differs between widths 32 and 64"
            n += 1
        if math.isfinite(x) and x != 0:
            mant, _, _, exp, _ = _decode(x, width)[2]
            k = _estimate_scaling_factor(mant, exp)
            v = fractions.Fraction(mant) * fractions.Fraction(2) ** exp
            if not ten ** (k - 1) < v < ten ** (k + 1):
                return n, f"the scaling estimate {k} of {x!r} is off dragon.rs:307's contract"
            for k0 in (k - 1, k + 1):
                if ten ** (k0 - 1) < v < ten ** (k0 + 1):
                    for prec in (0, 1, 3, 17, 30):
                        if fixed(x, prec, width, k0=k0) != fixed(x, prec, width):
                            return n, f"fixed({x!r}, {prec}) depends on the scaling estimate ({k} or {k0})"
                    n += 1
    return n, None


def _cmp_dec(m, q, num, den):
    """The sign of m · 10^q − num / den (integers, den > 0), exactly."""
    if q >= 0:
        a, b = m * 10 ** q * den, num
    else:
        a, b = m * den, num * 10 ** -q
    return (a > b) - (a < b)


_F32_MAX = struct.unpack("<f", struct.pack("<I", 0x7F7FFFFF))[0]
_F32_OVER = 2.0 ** 128 - 2.0 ** 103     # halfway from f32::MAX to 2^128: from here on a binary32 read is ∞


def _read_dec(c, q, width):
    """(c · 10^q, c > 0, read at this width, to nearest with ties to even, or None past the largest finite; 1 when the
    binary32 read resolved a double rounding, else 0). Width 64 is float(). Width 32 is float(), then struct's '<f' (C's
    rounding of that binary64), except where the binary64 lands exactly on a binary32 midpoint (or on the overflow
    threshold) and the text does not: there the text's side of it decides, exactly."""
    f = float(f"{c}e{q}")
    if f == math.inf:
        return None, 0
    if width == 64:
        return f, 0
    try:
        r = _f32(f)
    except OverflowError:
        if f == _F32_OVER and _cmp_dec(c, q, *f.as_integer_ratio()) < 0:
            return _F32_MAX, 1
        return None, 0
    if r == f:
        return r, 0
    b = _bits(r, 32)
    beside = _from_bits(b + 1 if f > r else b - 1, 32)        # the binary32 on f's other side
    if (r + beside) / 2 != f:
        return r, 0
    side = _cmp_dec(c, q, *f.as_integer_ratio())
    if side == 0:
        return r, 0
    return (max(r, beside) if side > 0 else min(r, beside)), 1


def _place_dec(c, q):
    """c · 10^q (c > 0) as decimal text without an exponent, by Python's str: c's trailing zeros dropped, then the
    point placed, or zeros appended."""
    t = str(c)
    while len(t) > 1 and t.endswith("0"):
        t, q = t[:-1], q + 1
    if q >= 0:
        return t + "0" * q
    point = len(t) + q
    return t[:point] + "." + t[point:] if point > 0 else "0." + "0" * -point + t


def _display_by_search(x, width):
    """An independent `{}` of x at this width: (text, an exact tie, the double roundings _read_dec resolved). The
    specials as Rust writes them; else the shortest `'%.{p}e' % |x|` (Python's correctly rounded printf: the nearest
    text of p + 1 significant digits) that reads back to |x| (_read_dec), with the other neighbour of |x| at that
    length tried too (an interval narrower below, at a power of two, can hold the farther one alone): the closer when
    both read back, an exact tie (their sum 2|x|) to the larger. A length that holds a text that reads back holds one
    at every longer length (the same value, or a neighbour between it and |x|), so the length is found by bisection
    over p in 0..16 (17 significant digits always read back)."""
    if x != x:
        return "NaN", False, 0
    sign = "-" if math.copysign(1.0, x) < 0 else ""
    if math.isinf(x):
        return sign + "inf", False, 0
    if x == 0:
        return sign + "0", False, 0
    a = abs(x)
    num, den = a.as_integer_ratio()
    found = {}
    resolved = 0

    def reads_back(p):
        nonlocal resolved
        if p not in found:
            head, _, tail = ("%.*e" % (p, a)).partition("e")
            n, s = int(head.replace(".", "")), int(tail) - p      # the nearest text: n · 10^s, n of p + 1 digits
            side = _cmp_dec(n, s, num, den)
            if side == 0:
                found[p] = [(n, s)]
                return found[p]
            if side < 0:
                other = (n + 1, s)
            else:                                                  # below 10^p · 10^s the step is a tenth
                other = (n - 1, s) if n != 10 ** p else (10 ** (p + 1) - 1, s - 1)
            found[p] = []
            for c, q in ((n, s), other):
                v, h = _read_dec(c, q, width)
                resolved += h
                if v == a:
                    found[p].append((c, q))
        return found[p]
    if not reads_back(16):
        raise AssertionError(f"no text of 17 significant digits reads back to {x!r} at width {width}")
    lo, hi = 0, 16
    while lo < hi:
        mid = (lo + hi) // 2
        if reads_back(mid):
            hi = mid
        else:
            lo = mid + 1
    good = found[lo]
    tie = False
    pick = good[0]
    if len(good) == 2:
        q = min(good[0][1], good[1][1])
        small, big = sorted(good, key=lambda t: t[0] * 10 ** (t[1] - q))
        total = small[0] * 10 ** (small[1] - q) + big[0] * 10 ** (big[1] - q)
        above = _cmp_dec(total, q, 2 * num, den)                   # their sum against 2|x|
        tie = above == 0
        pick = big if above <= 0 else small
    return sign + _place_dec(*pick), tie, resolved


def _display_values(width):
    """The values display() is checked on at this width before the seeded draws, each with both signs: the specials
    (0, ∞, a quiet and a signalling NaN), every power of two in range (2^-1074..2^1023, 2^-149..2^127) and the value
    nearest every power of ten in range (10^-323..10^308, 10^-45..10^38), each with its two neighbours, and the ends
    (the 1st, 2nd, 3rd and middle subnormals, the largest two, the minimum normal and the one above it, the largest
    finite and the one below it); each bit pattern once."""
    mbits, ebits = (52, 11) if width == 64 else (23, 8)
    bias = (1 << (ebits - 1)) - 1
    one = 1 << mbits
    inf_bits = ((1 << ebits) - 1) << mbits
    top = inf_bits - 1                                            # the largest finite
    vals = [0.0, math.inf, _from_bits(inf_bits | (one >> 1), width), _from_bits(inf_bits | 1, width)]
    centres = [math.ldexp(1.0, e) for e in range(1 - bias - mbits, bias + 1)]
    for e10 in range(-330, 310):
        v, _ = _read_dec(1, e10, width)
        if v is not None and v != 0:
            centres.append(v)
    for v in centres:
        b = _bits(v, width)
        vals += [_from_bits(b - 1, width), v, _from_bits(b + 1, width)]
    vals += [_from_bits(b, width) for b in (1, 2, 3, one >> 1, one - 2, one - 1, one, one + 1, top - 1, top)]
    out = {}
    for v in vals:
        for s in (v, -v):
            out.setdefault(_bits(s, width), s)
    return list(out.values())


def _display_draws(width, seed, count):
    """count seeded values at this width, each with a drawn sign, in turn: a uniform finite bit pattern; a short
    decimal (1 to 9, or 1 to 17, significant digits, its decimal exponent anywhere in range) read at the width; a
    value of a binade where exact ties fall (2^-12..2^21 at width 32, 2^-25..2^50 at width 64, measured over every
    binade and trailing-zero count at M0 part 2c: 1048576.25f32 lies midway between 1048576.2 and 1048576.3, both of
    which read back), by turns a uniform fraction in the binades where ties are densest (2^14..2^21 at width 32,
    2^44..2^50 at width 64) and, in any of them, an odd number shifted by a drawn count of trailing zeros, since a tie
    needs them; a subnormal, or a value of the lowest two or the highest binade."""
    rng = _Rng(seed)
    mbits, ebits = (52, 11) if width == 64 else (23, 8)
    bias = (1 << (ebits - 1)) - 1
    one = 1 << mbits
    emax = (1 << ebits) - 2                                       # the highest finite exponent field
    digits_max, (e10_lo, e10_hi) = (17, (-323, 308)) if width == 64 else (9, (-45, 38))
    tie_lo, tie_hi = (-25, 51) if width == 64 else (-12, 22)        # the binades 2^tie_lo .. 2^(tie_hi - 1)
    dense_lo, dense_hi = (44, 51) if width == 64 else (14, 22)      # where a uniform fraction meets the most ties
    out = []
    for k in range(count):
        mode = k % 4
        if mode == 0:
            b = rng.below((emax + 1) << mbits)
        elif mode == 1:
            v = None
            while not v:
                digits = 1 + rng.below(digits_max)
                c = 10 ** (digits - 1) + rng.below(9 * 10 ** (digits - 1))
                e10 = e10_lo + rng.below(e10_hi - e10_lo + 1)
                v, _ = _read_dec(c, e10 - digits + 1, width)
            b = _bits(v, width)
        elif mode == 2:
            if (k // 4) % 2:                                      # any tie binade, a fraction with trailing zeros
                tz = rng.below(mbits)                             # 0 .. mbits - 1
                b = ((bias + tie_lo + rng.below(tie_hi - tie_lo)) << mbits) | ((rng.below(one >> tz) | 1) << tz)
            else:                                                 # the densest binades, a uniform fraction
                b = ((bias + dense_lo + rng.below(dense_hi - dense_lo)) << mbits) | rng.below(one)
        else:
            b = ((0, 1, 2, emax)[rng.below(4)] << mbits) | rng.below(one) or 1
        x = _from_bits(b, width)
        out.append(-x if rng.below(2) else x)
    return out


def _display_block(width, values, alt):
    """display() of each value against _display_by_search, and with alt, Rust's scaling estimate inside dragon.rs:
    162's contract (10^(k−1) < high ≤ 10^(k+1)) and every other estimate inside it giving the same text (at 1e23,
    whose interval ends on 10^23, the upper bound gives the digits "10", round_up's carry, and the same text).
    (values, checks, the first failure or None, exact ties, double roundings resolved)."""
    checks = ties = resolved = 0
    ten = fractions.Fraction(10)
    for i, x in enumerate(values):
        got = display(x, width)
        want, tie, h = _display_by_search(x, width)
        ties += tie
        resolved += h
        checks += 1
        if got != want:
            return i, checks, (f"display({x!r}, {width}) = {got!r}; the shortest %.{{p}}e text that reads back is "
                               f"{want!r}"), ties, resolved
        if alt and math.isfinite(x) and x != 0:
            mant, _, plus, exp, _ = _decode(x, width)[2]
            k = _estimate_scaling_factor(mant + plus, exp)
            high = fractions.Fraction(mant + plus) * fractions.Fraction(2) ** exp
            if not ten ** (k - 1) < high <= ten ** (k + 1):
                return i, checks, f"the scaling estimate {k} of {x!r}'s high is off dragon.rs:162's contract", ties, \
                    resolved
            for k0 in (k - 1, k + 1):
                if ten ** (k0 - 1) < high <= ten ** (k0 + 1):
                    checks += 1
                    if display(x, width, k0) != got:
                        return i, checks, f"display({x!r}, {width}) depends on the scaling estimate ({k} or {k0})", \
                            ties, resolved
    return len(values), checks, None, ties, resolved


def _display_task(kind, width, *args):
    """A display sweep task: ('values', width, values) checks those with the alternative estimates; ('draws', width,
    seed, count) checks _display_draws' values."""
    if kind == "values":
        return _display_block(width, args[0], True)
    return _display_block(width, _display_draws(width, *args), False)


def _cases(ok, f, rows, where):
    """ok(f(*args) == want) for each (args, want) of rows, args a tuple or one argument."""
    for args, want in rows:
        args = args if isinstance(args, tuple) else (args,)
        got = f(*args)
        ok(got == want, f"{f.__name__}{args!r} == {want!r} ({where}): {got!r}")


def self_test(say=None, full=False):
    """The checks the module docstring lists. Returns their number; raises AssertionError on the first failure. say,
    when given, takes a line on what the sweeps covered. full (--full) runs the exhaustive UTF-8 sweeps and display's
    2,000,000 draws per width in a process pool (_pool_map); else everything runs in this process, the sweeps
    sampled."""
    n = 0

    def ok(cond, what):
        nonlocal n
        n += 1
        if not cond:
            raise AssertionError(what)

    # The reader: every extract read, its counts frozen (UcdError otherwise).
    try:
        props = {name: prop(name) for name in SECTIONS}
        rows = special_casing()
        simple = simple_lower()
        lmap = lower_map()
    except UcdError as exc:
        raise AssertionError(f"the UCD extracts: {exc}") from None
    for name, (_, _, _, _, n_cps, _) in SECTIONS.items():
        ok(len(props[name]) == n_cps, f"{name}: {n_cps} code points")
    N = _n_set()
    nd, nl, no = prop("Nd"), prop("Nl"), prop("No")
    ok(len(N) == 770 + 562 + 915 and not (nd & nl or nd & no or nl & no), "Nd, Nl, No: disjoint, 2,247 code points")
    # SpecialCasing: what Rust takes of it (ADR 014 Text 2).
    uncond = [r for r in rows if r[4] is None]
    cond = [r for r in rows if r[4] is not None]
    multi = [(r[0], r[1]) for r in uncond if len(r[1]) > 1]
    ok(multi == [(0x130, (0x69, 0x307))], f"the only multi-code-point unconditional lowercase is U+0130's: {multi}")
    tags = collections.Counter(tok for r in cond for tok in r[4].split() if tok in ("lt", "tr", "az"))
    nolang = [(r[0], r[1], r[4]) for r in cond if not set(r[4].split()) & {"lt", "tr", "az"}]
    ok(nolang == [(0x3A3, (0x3C2,), "Final_Sigma")], f"the only language-free condition is Σ's Final_Sigma: {nolang}")
    ok(tags == {"lt": 7, "tr": 4, "az": 4}, f"the other 15 conditional rows are lt, tr and az: {tags}")
    differ = [r[0] for r in uncond if r[1] != (simple.get(r[0], r[0]),)]
    ok(differ == [0x130], f"the unconditional rows equal field 13 (or identity) but U+0130's: {differ}")
    # Rust's generator's rule (main.rs:175–179, :211–220, to_mapping :120–131) on hand-made data: a row mapping its
    # code point to itself overrides nothing, field 13 stands; another unconditional row replaces field 13; a
    # conditional row is skipped; field 13 equal to the code point is no entry.
    ident = (0x1E9E, (0x1E9E,), (0x1E9E,), (0x1E9E,), None, 0)
    _cases(ok, _lower_rule, [
        (({0x1E9E: 0xDF}, [ident]), {0x1E9E: (0xDF,)}), (({}, [ident]), {}),
        (({0x130: 0x69}, [(0x130, (0x69, 0x307), (0x130,), (0x130,), None, 0)]), {0x130: (0x69, 0x307)}),
        (({0x3A3: 0x3C3}, [(0x3A3, (0x3C2,), (0x3A3,), (0x3A3,), "Final_Sigma", 0)]), {0x3A3: (0x3C3,)}),
        (({0x41: 0x41, 0x42: 0x62}, []), {0x42: (0x62,)})], "main.rs:120–131, :175–179, :211–220")
    ok(lmap == _lower_rule(simple, rows), "lower_map() is _lower_rule over the extracts")
    saved = {key: _CACHE.pop(key) for key in ("special", "lower") if key in _CACHE}
    try:
        _CACHE["special"] = list(rows) + [ident]
        try:
            lower_map()
        except UcdError:
            ok(True, "")
        else:
            ok(False, "lower_map() refuses an unconditional row other than U+0130's that is not field 13")
    finally:
        _CACHE.pop("special", None)
        _CACHE.pop("lower", None)
        _CACHE.update(saved)
    ok(lower_map() is lmap, "the cache restored")
    ok(all(c < 0x20000 for c in lmap), "every lowercase mapping is in planes 0 and 1 (LOWERCASE_LUT's two L2Luts, "
       "unicode_data.rs:952–954)")
    # Rust 1.100's own tables: unicode_data.rs:2–15's header (counts without ASCII; property ranges [first, last + 1),
    # to_lower's [first, last]) and white_space::lookup (unicode_data.rs:921–944), decoded by hand.
    for name, s, count, lo, hi in (("Alphabetic", props["Alphabetic"], 160202, 0xAA, 0x3FC40),
                                   ("Case_Ignorable", props["Case_Ignorable"], 2885, 0xA8, 0xE01F0),
                                   ("N", N, 2237, 0xB2, 0x1FBFA),
                                   ("White_Space", props["White_Space"], 19, 0x85, 0x3001)):
        na = sorted(c for c in s if c >= 0x80)
        ok((len(na), na[0], na[-1] + 1) == (count, lo, hi), f"{name}: Rust 1.100's {count} code points in "
           f"[{lo:#x}, {hi:#x}); the extract has {len(na)} in [{na[0]:#x}, {na[-1] + 1:#x})")
    cased_na = [c for c in props["Cased"] if c >= 0x80]
    ok(len(cased_na) == 2714 + 2000 + 31 and min(cased_na) == 0xAA and max(cased_na) + 1 == 0x1F18A,
       "Cased outside ASCII is Lowercase (2,714) + Uppercase (2,000) + Lt (31), from U+00AA to Uppercase's U+1F189")
    lower_na = sorted(c for c in lmap if c >= 0x80)
    ok((len(lower_na), lower_na[0], lower_na[-1]) == (1482, 0xC0, 0x1E921), "to_lower: 1,482 code points, C0..1E921")
    ws_rust = {0x85, 0xA0, 0x1680, 0x2028, 0x2029, 0x202F, 0x205F, 0x3000} | set(range(0x2000, 0x200B))
    ok({c for c in props["White_Space"] if c >= 0x80} == ws_rust, "White_Space outside ASCII is white_space::lookup's")
    # The fast paths against the tables over each one's whole range, and ADR 014 Text 3's ASCII facts.
    alpha, cased, ci, ws = props["Alphabetic"], props["Cased"], props["Case_Ignorable"], props["White_Space"]
    for c in range(0x100):
        ok(_is_alphabetic(c) == (c in alpha), f"is_alphabetic's fast path at {c:#x}")
        ok(_is_numeric(c) == (c in N), f"is_numeric's fast path at {c:#x}")
        ok(_is_alphanumeric(c) == (c in alpha or c in N), f"is_alphanumeric's fast path at {c:#x}")
        ok(_is_whitespace(c) == (c in ws), f"is_whitespace's fast path at {c:#x}")
        ok(_is_cased(c) == (c in cased), f"is_cased's fast path at {c:#x}")
        ok(_is_case_ignorable(c) == (c in ci), f"is_case_ignorable's ASCII path at {c:#x}")
        ok(_to_lower(c) == lmap.get(c, (c,)), f"to_lower's Latin-1 path at {c:#x}")
    asc = range(0x80)
    letters = list(range(0x41, 0x5B)) + list(range(0x61, 0x7B))
    ok([c for c in asc if c in ws] == [9, 10, 11, 12, 13, 32], "ASCII White_Space is 09–0D and 20")
    ok([c for c in asc if c in alpha or c in N] == list(range(0x30, 0x3A)) + letters, "ASCII alnum: 0–9 A–Z a–z")
    ok([c for c in asc if c in cased] == letters, "ASCII Cased is A–Z and a–z")
    ok([c for c in asc if c in ci] == [0x27, 0x2E, 0x3A, 0x5E, 0x60], "ASCII Case_Ignorable is ' . : ^ `")
    ok({c: m for c, m in lmap.items() if c < 0x80} == {c: (c + 32,) for c in range(0x41, 0x5B)}, "ASCII: A–Z + 32")
    ok(0x2B0 in cased and 0x2B0 in ci and len(cased & ci) == 330, "330 code points, U+02B0 among them, are both "
       "Cased and Case_Ignorable")
    # char's predicates: Rust 1.100's doc examples (core/src/char/methods.rs).
    _cases(ok, is_alphabetic, [("a", True), ("京", True), ("💝", False)], "methods.rs:788–793")
    _cases(ok, is_cased, [("A", True), ("a", True), ("京", False)], "methods.rs:822–824")
    _cases(ok, is_numeric, [(c, True) for c in "٣7৬¾①"] + [(c, False) for c in "Kو藏三"], "methods.rs:1011–1019")
    _cases(ok, is_alphanumeric, [(c, True) for c in "٣7৬¾①Kو藏"], "methods.rs:1042–1049")
    _cases(ok, is_whitespace, [(" ", True), ("\n", True), ("\u00a0", True), ("越", False)], "methods.rs:1074–1082")
    _cases(ok, len_utf8, [("A", 1), ("ß", 2), ("ℝ", 3), ("💣", 4), ("東", 3), ("京", 3)], "methods.rs:625–648")
    ok(len_utf8("東") + len_utf8("京") == str_len("東京") == 6, "'東京'.len() (methods.rs:651–659)")
    _cases(ok, char_to_lowercase, [("C", "c"), ("\u0130", "i\u0307"), ("山", "山"), ("Σ", "σ"), ("I", "i")],
           "methods.rs:1357–1415")
    _cases(ok, str_to_lowercase, [("HELLO WORLD", "hello world"), ("Σ", "σ"), ("ὈΔΥΣΣΕΎΣ", "ὀδυσσεύς"),
                                  ("Ο ΟΔΥΣΣΈΑΣ ΒΑΣΙΛΙΆΣ ΤΗΣ ΙΘΆΚΗΣ", "ο οδυσσέας βασιλιάς της ιθάκης"),
                                  ("农历新年", "农历新年")], "alloc/src/str.rs:407–434")
    # ADR 014's lowercase cases: U+0130; Final_Sigma over the whole original text, the ASCII prefix included;
    # case-ignorables skipped both ways; U+02B0, both Cased and Case_Ignorable, skipped as Case_Ignorable first.
    _cases(ok, str_to_lowercase, [
        ("\u0130", "i\u0307"), ("A\u0130B", "ai\u0307b"), ("ΑΣ", "ας"), ("Σ", "σ"), ("ΑΣΑ", "ασα"), ("ΑΣ.'", "ας.'"),
        ("ΑΣ.:^`", "ας.:^`"), ("ΑΣ. Α", "ας. α"), ("ΑΣΣ", "ασς"), ("ΣΑ", "σα"), ("ΣΣ", "σς"), ("AΣ", "aς"),
        ("A.Σ", "a.ς"), (".Σ", ".σ"), ("'ΣA", "'σa"), ("1Σ", "1σ"), ("ABCDEFGHIJKLMNOPQRSTΣ", "abcdefghijklmnopqrstς"),
        ("ABCDEFGHIJKLMNOPΣ QRS", "abcdefghijklmnopς qrs"), ("\u02b0Σ", "\u02b0σ"), ("AΣ\u02b0", "aς\u02b0"),
        ("AΣ\u02b0B", "aσ\u02b0b"), ("A\u02b0Σ", "a\u02b0ς"), ("A\u0301Σ", "a\u0301ς"), ("ἈΣ", "ἀς"), ("ᾼΣ", "ᾳς"),
        ("ǅΣ", "ǆς"), ("Σ\u0301", "σ\u0301"), ("aΣ\u0301", "aς\u0301"), ("\U00010400Σ", "\U00010428ς"),
        ("A\U0001d167Σ", "a\U0001d167ς"), ("ΣA\U0001d167", "σa\U0001d167"), ("Σ\U0001d167", "σ\U0001d167")],
           "ADR 014 Text 3")
    ok(is_cased("ǅ") and not is_case_ignorable("ǅ"), "ǅ (Lt) is cased")
    # str_to_lowercase is char_to_lowercase char by char away from Σ.
    rng = _Rng(SEED + 0x6C77)                  # "lw"
    pool = sorted(lmap)
    for _ in range(400):
        s = "".join(chr(pool[rng.below(len(pool))]) if rng.below(2) else chr(0x41 + rng.below(58))
                    for _ in range(1 + rng.below(12)))
        b = _utf8(s)
        each = "".join(char_to_lowercase(c) if c != "Σ" else _map_uppercase_sigma(b, len(_utf8(s[:i])))
                       for i, c in enumerate(s))
        ok(str_to_lowercase(s) == each, f"str_to_lowercase({s!r}) is char by char")
    # str's methods: Rust 1.100's doc examples (core/src/str/mod.rs).
    ok(chars_count("goodbye") == 7 and chars("goodbye") == list("goodbye"), "'goodbye'.chars() (mod.rs:1045–1058)")
    ok(chars("y\u0306") == ["y", "\u0306"], "'y\u0306'.chars() (mod.rs:1066–1072)")
    ok(char_indices("goodbye") == list(enumerate("goodbye")), "'goodbye'.char_indices() (mod.rs:1099–1112)")
    ok(char_indices("y\u0306es") == [(0, "y"), (1, "\u0306"), (3, "e"), (4, "s")], "char_indices (mod.rs:1120–1131)")
    ok(chars_count("y\u0306es") == 4 and chars_count("") == 0 and chars_count("💣ß") == 2, "chars().count()")
    _cases(ok, split_whitespace, [("A few words", ["A", "few", "words"]),
                                  (" Mary   had\ta\u2009little  \n\t lamb", ["Mary", "had", "a", "little", "lamb"]),
                                  ("", []), ("   ", [])], "mod.rs:1178–1203")
    _cases(ok, lines, [("foo\r\nbar\n\nbaz\r", ["foo", "bar", "", "baz\r"]), ("foo\nbar\n\r\nbaz", ["foo", "bar", "",
                       "baz"]), ("", [])], "mod.rs:1291–1323")
    _cases(ok, lines, [("a\rb", ["a\rb"]), ("\r", ["\r"]), ("\n", [""]), ("a\r\r\n", ["a\r"]), ("\r\n\r\n", ["", ""])],
           "LinesMap: a bare '\\r' splits nothing; one '\\r' goes after the '\\n'")
    _cases(ok, contains, [(("bananas", "nana"), True), (("bananas", "apples"), False)], "mod.rs:1376")
    _cases(ok, starts_with, [(("bananas", "bana"), True), (("bananas", "nana"), False),
                             (("bananas", ("b", "a", "n", "a")), True), (("bananas", ("a", "b", "c", "d")), True)],
           "mod.rs:1406–1415")
    _cases(ok, ends_with, [(("bananas", "anas"), True), (("bananas", "nana"), False)], "mod.rs:1439")
    _cases(ok, split, [
        (("Mary had a little lamb", " "), ["Mary", "had", "a", "little", "lamb"]), (("", "X"), [""]),
        (("lionXXtigerXleopard", "X"), ["lion", "", "tiger", "leopard"]),
        (("lion::tiger::leopard", "::"), ["lion", "tiger", "leopard"]), (("AABBCC", "DD"), ["AABBCC"]),
        (("abc1def2ghi", is_numeric), ["abc", "def", "ghi"]),
        (("lionXtigerXleopard", lambda c: "A" <= c <= "Z"), ["lion", "tiger", "leopard"]),
        (("2020-11-03 23:59", ("-", " ", ":", "@")), ["2020", "11", "03", "23", "59"]),
        (("abc1defXghi", lambda c: c == "1" or c == "X"), ["abc", "def", "ghi"]),
        (("||||a||b|c", "|"), ["", "", "", "", "a", "", "b", "c"]), (("(///)", "/"), ["(", "", "", ")"]),
        (("010", "0"), ["", "1", ""]), (("rust", ""), ["", "r", "u", "s", "t", ""]),
        (("    a  b c", " "), ["", "", "", "", "a", "", "b", "c"])], "mod.rs:1576–1652")
    _cases(ok, split_inclusive, [(("Mary had a little lamb\nlittle lamb\nlittle lamb.\n", "\n"),
                                  ["Mary had a little lamb\n", "little lamb\n", "little lamb.\n"]),
                                 (("", "\n"), []), (("a\nb", "\n"), ["a\n", "b"])], "mod.rs:1694–1696")
    _cases(ok, rsplit_once, [(("cfg", "="), None), (("cfg=", "="), ("cfg", "")), (("cfg=foo", "="), ("cfg", "foo")),
                             (("cfg=foo=bar", "="), ("cfg=foo", "bar"))], "mod.rs:1996–1999")
    _cases(ok, rsplit_once, [(("aaa", "aa"), ("a", "")), (("ab", ""), ("ab", "")), (("a:b:c", ":"), ("a:b", "c"))],
           "next_match_back: the last match, from the back")
    _cases(ok, match_indices, [(("abcXXXabcYYYabc", "abc"), [(0, "abc"), (6, "abc"), (12, "abc")]),
                               (("1abcabc2", "abc"), [(1, "abc"), (4, "abc")]), (("ababa", "aba"), [(0, "aba")])],
           "mod.rs:2110–2116")
    _cases(ok, match_indices, [(("a.b!c?", (".", "!", "?")), [(1, "."), (3, "!"), (5, "?")]),
                               (("é.", "."), [(2, ".")]), (("ab", ""), [(0, ""), (1, ""), (2, "")])],
           "a char set, byte offsets, the empty needle")
    ok(trim("\n Hello\tworld\t\n") == "Hello\tworld", "trim (mod.rs:2176)")
    ok(trim_start("\n Hello\tworld\t\n") == "Hello\tworld\t\n", "trim_start (mod.rs:2206)")
    ok(trim_end("\n Hello\tworld\t\n") == "\n Hello\tworld", "trim_end (mod.rs:2245)")
    ok(trim_start("  English  ")[0] == "E" and trim_start("  עברית  ")[0] == "ע", "trim_start (mod.rs:2213–2216)")
    ok(trim_end("  English  ")[-1] == "h" and trim_end("  עברית  ")[-1] == "ת", "trim_end (mod.rs:2252–2255)")
    ok(trim("\u3000\u0085x\u00a0\u2029") == "x" and trim("\u200bx") == "\u200bx", "trim: White_Space only")
    for f, want in ((trim_matches, ("foo1bar", "foo1bar", "foo1bar")),
                    (trim_start_matches, ("foo1bar11", "foo1bar123", "foo1bar12")),
                    (trim_end_matches, ("11foo1bar", "123foo1bar", "12foo1bar"))):
        _cases(ok, f, [(("11foo1bar11", "1"), want[0]), (("123foo1bar123", is_numeric), want[1]),
                       (("12foo1bar12", ("1", "2")), want[2])], "mod.rs:2361–2633")
    _cases(ok, trim_matches, [(("1foo1barXX", lambda c: c == "1" or c == "X"), "foo1bar")], "mod.rs:2371")
    _cases(ok, trim_end_matches, [(("1fooX", lambda c: c == "1" or c == "X"), "1foo")], "mod.rs:2633")
    _cases(ok, trim_matches, [(("...", "."), ""), (("", "."), ""), ((".a.", "."), "a"), (("a", "."), "a")],
           "all matched, empty, one reject")
    not_alnum = lambda c: not is_alphanumeric(c)                     # noqa: E731 (sentiment.rs:396's predicate)
    _cases(ok, trim_matches, [((s, not_alnum), w) for s, w in (("good.", "good"), ("«ok»", "ok"), ("--", ""),
                              ("n't", "n't"), ("¾!", "¾"), ("x\u0301", "x"), ("ά", "ά"))], "sentiment.rs:396")
    _cases(ok, trim_end_matches, [(("no,", not_alnum), "no"), (("(a)", not_alnum), "(a")], "sentiment.rs:399")
    _cases(ok, strip_prefix, [(("foo:bar", "foo:"), "bar"), (("foo:bar", "bar"), None), (("foofoo", "foo"), "foo")],
           "mod.rs:2450–2452")
    _cases(ok, strip_suffix, [(("bar:foo", ":foo"), "bar"), (("bar:foo", "bar"), None), (("foofoo", "foo"), "foo")],
           "mod.rs:2478–2480")
    _cases(ok, strip_prefix, [(("é!", "é"), "!"), (("", ""), ""), (("ab", ("a", "b")), "b")], "non-ASCII, empty, set")
    _cases(ok, strip_suffix, [(("!é", "é"), "!"), (("ab", ("a", "b")), "a")], "non-ASCII, a char set")
    _cases(ok, eq_ignore_ascii_case, [(("Ferris", "FERRIS"), True), (("Ferrös", "FERRöS"), True),
                                      (("Ferrös", "FERRÖS"), False)], "mod.rs:2846–2848")
    _cases(ok, eq_ignore_ascii_case, [(("K", "\u212a"), False), (("a", "ab"), False), (("@[`{", "@[`{"), True),
                                      (("[", "{"), False)], "only A–Z fold; the lengths")
    _cases(ok, contains, [(("x.", (".", "!", "?", ",", ";", ":")), True), (("x", (".", ",")), False), (("", ""), True),
                          (("abc", "abc"), True), (("ab", "abc"), False), (("\u00e4", "a"), False),
                          (("a\u0308", "a"), True)], "a char set, the empty &str, the whole text, ä precomposed or not")
    # The refusals.
    for f, args in ((trim_matches, ("abc", "ab")), (trim_end_matches, ("abc", "")), (is_cased, ("ab",)),
                    (is_cased, (0xD800,)), (char_to_lowercase, (0x110000,)), (str_to_lowercase, ("\ud800",)),
                    (split, ("a", 5)), (split, ("a", lambda c: 1)), (fixed, (1, 1)), (fixed, (0.1, 1, 32)),
                    (fixed, (1.0, -1)), (fixed, (1.0, 1, 16)), (pad_int, (1.5, 2)), (pad_int, (2 ** 128, 2)),
                    (display, (1, 64)), (display, (0.1, 32)), (display, (1.0, 16)), (int_display, (1.5,)),
                    (int_display, (True,)), (int_display, (-2 ** 127 - 1,)), (utf8_next, (b"a", 1)),
                    (utf8_error, (b"a", 8)), (prop, ("Lowercase",))):
        try:
            f(*args)
        except ValueError:
            ok(True, "")
        else:
            ok(False, f"{f.__name__}{args!r} is refused")
    # {:0width}: against Python's sign-aware 0Nd.
    for v in list(range(-120, 121)) + [2 ** 63 - 1, -2 ** 63, 255, 10 ** 20]:
        for w in range(8):
            ok(pad_int(v, w) == format(v, f"0{w}d"), f"pad_int({v}, {w})")
    _cases(ok, pad_int, [((7, 2), "07"), ((-5, 2), "-5"), ((-5, 3), "-05"), ((24, 2), "24"), ((0, 2), "00")],
           "{:02} of a u8 hour (active_hours.rs:145)")
    # {} of an integer: against Python's str, and pad_int at widths 0 and 1 (pad_integral's own path, no padding).
    for v in list(range(-300, 301)) + [2 ** 127 - 1, -2 ** 127, 2 ** 128 - 1, 2 ** 64 - 1, -2 ** 63, 10 ** 20]:
        ok(int_display(v) == str(v) == pad_int(v, 0) == pad_int(v, 1), f"int_display({v})")
    _cases(ok, int_display, [(0, "0"), (7, "7"), (-128, "-128"), (127, "127"), (255, "255"),
                             (2 ** 64 - 1, "18446744073709551615"), (-2 ** 63, "-9223372036854775808")],
           "{} of a usize length or count (archetype.rs:308–311, :479; display_rules.rs:104), of an i8 (kind.rs:259)")
    # {:.N}: the transcription against an independent rounding, on both widths, and ADR 014 Text 4's cases.
    nan = float("nan")
    _cases(ok, fixed, [((2.5, 0), "2"), ((1.5, 0), "2"), ((0.5, 0), "0"), ((-0.0, 1), "-0.0"), ((-0.04, 1), "-0.0"),
                       ((nan, 2), "NaN"), ((-nan, 0), "NaN"), ((float("-inf"), 3), "-inf"), ((0.0, 0), "0"),
                       ((0.25, 1), "0.2"), ((0.15, 1), "0.1"), ((0.025, 2), "0.03"), ((9.96, 1), "10.0"),
                       ((_f32(0.1), 1, 32), "0.1"), ((_f32(0.15), 1, 32), "0.2"), ((_f32(72.5), 0, 32), "72")],
           "ADR 014 Text 4 and the fmt_float_buf issue's rows")
    # flt2dec's decode (decoder.rs:69–107) by classify, every subnormal its own branch whatever its fraction's size
    # and inclusive whatever its parity (integer_decode's mantissa is the fraction shifted left once), an odd normal
    # mantissa exclusive; and estimate_max_buf_len (flt2dec/mod.rs:503–505) on what it gives.
    m52, m23 = 1 << 52, 1 << 23

    def decode_bits(bits, width):
        return _decode(_from_bits(bits, width), width)
    _cases(ok, decode_bits, [
        ((1, 64), (False, "Finite", (2, 1, 1, -1075, True))),
        ((m52 >> 1, 64), (False, "Finite", (m52, 1, 1, -1075, True))),
        ((m52 - 1, 64), (False, "Finite", ((m52 - 1) << 1, 1, 1, -1075, True))),
        ((m52, 64), (False, "Finite", (m52 << 2, 1, 2, -1076, True))),
        ((0x3FF0000000000000, 64), (False, "Finite", (m52 << 2, 1, 2, -54, True))),
        ((0x3FF8000000000000, 64), (False, "Finite", ((m52 | m52 >> 1) << 1, 1, 1, -53, True))),
        ((0x3FF0000000000001, 64), (False, "Finite", ((m52 + 1) << 1, 1, 1, -53, False))),
        ((1 << 63, 64), (True, "Zero", None)), ((0xFFF0000000000000, 64), (True, "Infinite", None)),
        ((0x7FF8000000000000, 64), (False, "Nan", None)),
        ((1, 32), (False, "Finite", (2, 1, 1, -150, True))),
        ((0x400001, 32), (False, "Finite", (0x800002, 1, 1, -150, True))),
        ((0x400000, 32), (False, "Finite", (m23, 1, 1, -150, True))),
        ((m23, 32), (False, "Finite", (m23 << 2, 1, 2, -151, True))),
        ((0x3F800001, 32), (False, "Finite", ((m23 + 1) << 1, 1, 1, -24, False))),
        ((0x80000000, 32), (True, "Zero", None)), ((0x7FC00000, 32), (False, "Nan", None))],
        "decoder.rs:71–104, traits.rs:175–187")
    ok([_estimate_max_buf_len(_decode(_from_bits(b, w), w)[2][3]) for b, w in ((1, 64), (m52 - 1, 64), (m52 >> 1, 64),
                                                                                (1, 32), (m23 - 1, 32), (0x400001, 32))]
       == [827] * 3 + [133] * 3, "estimate_max_buf_len of every subnormal: 827 (f64), 133 (f32)")
    # The scaling estimate's contract (estimator.rs:3) at every power of ten an f64 (10^0..10^22) or f32 (10^0..10^10)
    # holds exactly, the only values that could reach its upper bound: Rust's estimate stays strictly inside it.
    for width, top in ((64, 22), (32, 10)):
        for e in range(top + 1):
            mant, _, _, exp, _ = _decode(float(10 ** e), width)[2]
            k = _estimate_scaling_factor(mant, exp)
            ok(10 ** (k - 1) < 10 ** e < 10 ** (k + 1) and fixed(float(10 ** e), 0, width) == str(10 ** e),
               f"10^{e} at width {width}: the estimate {k} strictly inside the contract, {{:.0}} its digits")
    for x, k0 in ((1.0, -1), (100.0, 1), (1e22, 21)):
        try:
            fixed(x, 1, 64, k0)
        except ValueError as exc:
            ok(f"the scaling estimate {k0} is at or past its contract's upper bound" in str(exc),
               f"fixed({x!r}, 1, k0={k0}): the error names the estimate {k0}: {exc}")
        else:
            ok(False, f"fixed({x!r}, 1, k0={k0}) is refused: v = 10^({k0} + 1), the first digit 10")
    tasks = []
    for width in (32, 64):
        vals = _fixed_values(width)
        tasks += [(width, vals[k:k + 64]) for k in range(0, len(vals), 64)]
    fixed_values = sum(len(t[1]) for t in tasks)
    for count, bad in _pool_map(_fixed_block, tasks, full):
        ok(bad is None, bad)
        n += count - 1
    # {}: ADR 014 Text 4's layouts, the formats' ends, an f32 at both widths, exact ties (to the larger, dragon.rs:279;
    # Python's repr gives 1125899906842624.2), 1e23 (its interval ends on 10^23, so "1" reads back).
    inf = float("inf")
    _cases(ok, display, [(a if isinstance(a, tuple) else (a, 64), w) for a, w in [
        (1.0, "1"), (0.1, "0.1"), (1e20, "100000000000000000000"), (1e-7, "0.0000001"), (-0.0, "-0"), (0.0, "0"),
        (nan, "NaN"), (-nan, "NaN"), (inf, "inf"), (-inf, "-inf"), (-1.5, "-1.5"), (100.0, "100"), (0.3, "0.3"),
        (1 / 3, "0.3333333333333333"), (2 / 3, "0.6666666666666666"), (1e16, "10000000000000000"),
        (1.5e-5, "0.000015"), (1e23, "1" + "0" * 23), (1.0000000000000002, "1.0000000000000002"),
        (5e-324, "0." + "0" * 323 + "5"), (2.2250738585072014e-308, "0." + "0" * 307 + "22250738585072014"),
        (1.7976931348623157e308, "17976931348623157" + "0" * 292), (1125899906842624.25, "1125899906842624.3"),
        ((_f32(0.1), 32), "0.1"), ((_f32(0.1), 64), "0.10000000149011612"), ((_f32(1 / 3), 32), "0.33333334"),
        ((_f32(0.3), 32), "0.3"), ((-_f32(2.5), 32), "-2.5"), ((16777216.0, 32), "16777216"),
        ((1048576.25, 32), "1048576.3"), ((1048576.75, 32), "1048576.8"), ((_F32_MAX, 32), "34028235" + "0" * 31),
        ((2.0 ** -149, 32), "0." + "0" * 44 + "1"), ((2.0 ** -126, 32), "0." + "0" * 37 + "11754944"),
        ((-0.0, 32), "-0"), ((nan, 32), "NaN")]], "ADR 014 Text 4; to_shortest_str, digits_to_dec_str")
    # _read_dec's binary32 read where text → binary64 → binary32 rounds twice: 1 + 2^-24 is a binary32 midpoint.
    over = 340282356779733661637539395458142568448                # 2^128 - 2^103, the binary32 overflow threshold
    _cases(ok, _read_dec, [
        ((100000005960464478, -17, 32), (1 + 2.0 ** -23, 1)), ((100000005960464477, -17, 32), (1.0, 1)),
        ((1000000059604644775390625, -24, 32), (1.0, 0)), ((over - 1, 0, 32), (_F32_MAX, 1)),
        ((over, 0, 32), (None, 0)), ((1, 39, 32), (None, 0)), ((1, 400, 64), (None, 0))], "double rounding, overflow")
    ok(_f32(float("1.00000005960464478")) == 1.0, "struct's '<f' alone rounds 1.00000005960464478 twice, to 1.0")
    _cases(ok, _display_by_search, [((1048576.25, 32), ("1048576.3", True, 0)), ((-0.0, 64), ("-0", False, 0)),
                                    ((1e23, 64), ("1" + "0" * 23, False, 0)), ((_f32(0.1), 32), ("0.1", False, 0))],
           "the independent search")
    # Then against the independent search (_display_by_search): per width the specials, powers and ends with the other
    # scaling estimates, then 4,000 seeded draws, the first of --full's 40 blocks of 50,000.
    tasks = []
    for width in (32, 64):
        vals = _display_values(width)
        tasks += [("values", width, vals[k:k + 2048]) for k in range(0, len(vals), 2048)]
        tasks += [("draws", width, SEED + 0x6470 + (width << 8) + k, 50000 if full else 4000)      # "dp"
                  for k in range(40 if full else 1)]
    shown = collections.Counter()
    for task, (values, checks, bad, ties, resolved) in zip(tasks, _pool_map(_display_task, tasks, full)):
        ok(bad is None, bad)
        n += checks - 1
        shown[task[0], task[1]] += values
        shown["ties"] += ties
        shown["resolved"] += resolved
    ok(shown["ties"] > 0, "the draws meet exact ties")
    # A second model of `{}`: rustsrc.display_float (M0 part 2a; it writes src/constants.cyr's decimals), which reads
    # each shortest candidate back through MPFR (decimal_to) over Fractions and shares no code with dragon's
    # transcription. Both on the hand values and on the default draws (the first block's), at both widths.
    if str(HERE) not in sys.path:
        sys.path.insert(0, str(HERE))
    try:
        import rustsrc as _rs
    except BaseException as e:                     # noqa: BLE001: a tool's import failure is a failed check here
        ok(False, f"rustsrc.py does not import, so display_float cannot be compared: {type(e).__name__}: {e}")
    else:
        both = 0
        for width in (32, 64):
            for x in _display_values(width) + _display_draws(width, SEED + 0x6470 + (width << 8), 4000):
                if math.isfinite(x):
                    both += 1
                    a, b = display(x, width), _rs.display_float(x, width)
                    ok(a == b, f"display({x!r}, {width}) = {a!r}, rustsrc.display_float gives {b!r}")
        shown["rustsrc"] = both
    ok((shown["draws", 32], shown["draws", 64]) == ((2000000,) * 2 if full else (4000,) * 2), f"the draws: {shown}")
    # UTF-8 (_utf8_tasks): with full, every 1-, 2- and 3-byte sequence, 256,000 seeded draws of 4 to 64 bytes and every
    # scalar value; else every 1- and 2-byte sequence, the sampled 3-byte ones, 32,000 draws and SCALAR_SAMPLE.
    tasks = _utf8_tasks(full)
    totals = collections.Counter()
    for task, (count, bad) in zip(tasks, _pool_map(_utf8_task, tasks, full)):
        ok(bad is None, bad)
        n += count - 1
        totals[task[0]] += count
    ok(totals["lead"] == (16843008 if full else 505728), f"the UTF-8 sequences of 1 to 3 bytes: {totals['lead']}")
    _cases(ok, utf8_next, [((b"\xf0\x9f\x92\xa3", 0), (0x1F4A3, 4)), ((b"\xe0\x80\x80", 0), (-1, 1)),
                           ((b"\xed\xa0\x80", 0), (-1, 1)), ((b"\xf4\x90\x80\x80", 0), (-1, 1)),
                           ((b"\xe1\x80", 0), (-1, 2)), ((b"\xf1\x80\x80A", 0), (-1, 3)), ((b"\x80", 0), (-1, 1)),
                           ((b"\xc1\xbf", 0), (-1, 1)), ((b"a\xc3\xa9", 1), (0xE9, 2))], "maximal subparts")
    _cases(ok, utf8_chunks, [(b"foo\xf1\x80bar", [("foo", b"\xf1\x80"), ("bar", b"")])], "lossy.rs:58–68")
    _cases(ok, utf8_error, [(b"\xe1\x80", (0, None)), (b"ab\xe1\x80A", (2, 2)), (b"", None), (b"\xff", (0, 1))],
           "Utf8Error")
    _cases(ok, from_utf8, [(b"\xe1\x80", None), (b"", ""), (b"\xc3\xa9", "é")], "str::from_utf8")
    _cases(ok, from_utf8_lossy, [(b"\xf0\x9f\x92", "\ufffd"), (b"\xf0\x9f\x92\xa3\xa3", "💣\ufffd")], "lossy")
    _cases(ok, from_utf8_lossy, [(bytes([240, 159, 146, 150]), "💖"),
                                 (b"Hello \xF0\x90\x80World", "Hello \ufffdWorld")], "alloc/src/string.rs:607–624")
    # The site tables' own consistency (--sites holds them to the facts), and the receivers' tally, frozen: a row
    # read again and reclassified moves it, so the tally changes only with a deliberate edit of both.
    t, f = text_sites(), format_sites()
    ok(len(t) == 79 and len(f) == 74, f"TEXT_SITES has 79 rows and FORMAT_SITES 74: {len(t)}, {len(f)}")
    ok(_table_problems() == [], "; ".join(_table_problems()))
    ok(sum(1 for r in t if r[2] in TEXT_RECEIVERS) == 44, "44 text sites are on text")
    tally = collections.Counter(r[2] for r in t)
    ok(tally == {"str": 35, "String": 5, "char": 4, "Iterator": 24, "slice": 6, "Vec": 4, "Range": 1},
       f"TEXT_SITES' receivers: str 35, String 5, char 4; Iterator 24, slice 6, Vec 4, Range 1: {dict(tally)}")
    tally = collections.Counter("Display" if r[4].startswith("Display:") else r[4] for r in f)
    ok(tally == {"text": 34, "Display": 18, "fixed": 8, "int_display": 7, "display": 4, "pad_int": 2, "-": 1},
       f"FORMAT_SITES' models: text 34, Display 18, fixed 8, int_display 7, display 4, pad_int 2, - 1: {dict(tally)}")
    ok(collections.Counter(r[0] for r in f) == {"": 63, ".0": 2, ".1": 5, ".2": 1, "02": 2, "?": 1},
       "FORMAT_SITES' placeholders: {} 63, {:.0} 2, {:.1} 5, {:.2} 1, {:02} 2, {:?} 1")
    ok({r[3] for r in f if r[4] == "display"} == {"f32"} and {r[4][8:] for r in f if r[4][:8] == "Display:"} ==
       set(DISPLAY_TYPES), "every display row is an f32's; every DISPLAY_TYPES row is used")
    # The argument types, frozen as the models are (no fact records a type: each was read by hand off rust-old/src, so
    # a row relabelled f32 → f64 or usize → u8 changes the tally), and the width each float row's model is called at.
    tally = collections.Counter(r[3] for r in f)
    ok(tally == {"String": 20, "&str": 14, "f32": 12, "usize": 6, "IdentityLayer": 6, "Emotion": 5, "u8": 2, "i8": 1,
                 "EqLevel": 1, "EqBranch": 1, "MoodState": 1, "TraitKind": 1, "TraitLevel": 1, "ZodiacSign": 1,
                 "reqwest::Error": 1, "-": 1}, f"FORMAT_SITES' argument types: {dict(tally)}")
    tally = collections.Counter((r[3], r[4]) for r in f if r[4] in ("fixed", "display", "int_display", "pad_int"))
    ok(tally == {("f32", "fixed"): 8, ("f32", "display"): 4, ("usize", "int_display"): 6, ("i8", "int_display"): 1,
                 ("u8", "pad_int"): 2}, f"FORMAT_SITES' numeric rows by type and model: {dict(tally)}")
    ok(all(display(_f32(0.1), FLOAT_WIDTH[r[3]]) == "0.1" for r in f if r[4] == "display"),
       "each display row's model, called at its type's width (FLOAT_WIDTH), writes f32 0.1 as Rust does: '0.1'")
    # --full's pool: at most POOL_CAP workers and half the CPUs this process may run on (its affinity mask).
    ok(_pool_workers(10 ** 6) == min(POOL_CAP, _cpus() // 2) and _pool_workers(1) <= 1, "the pool's size")
    overridden = "cpu_count" in sys._xoptions or os.environ.get("PYTHON_CPU_COUNT")     # Python's own overrides
    if hasattr(os, "sched_getaffinity") and not overridden:
        mask = len(os.sched_getaffinity(0))
        ok(_cpus() == mask, f"_cpus() is the affinity mask's {mask}: {_cpus()}")
    if say:
        if full:
            utf8 = (f"{totals['lead']:,} sequences of 1 to 3 bytes (all), {totals['sample']:,} seeded ones of 4 to 64 "
                    f"bytes, {totals['scalar']:,} scalar values (all)")
        else:
            utf8 = (f"{totals['lead']:,} sequences of 1 to 3 bytes (every one of 1 and 2 bytes; of 3, every one whose "
                    f"first two bytes open a 3- or 4-byte sequence and two seeded after any other pair), "
                    f"{totals['sample']:,} seeded ones of 4 to 64 bytes, {totals['scalar']:,} scalar values (sampled)")
        say(f"text_ref: UTF-8 against Python's codec: {utf8}; {{:.N}}: {fixed_values:,} values at precisions 0..30 "
            f"against fractions.Fraction and %.*f; {{}}: {shown['values', 32] + shown['draws', 32]:,} f32 and "
            f"{shown['values', 64] + shown['draws', 64]:,} f64 values ({shown['draws', 32]:,} and "
            f"{shown['draws', 64]:,} seeded) against the shortest %.{{p}}e text that reads back, "
            f"{shown['ties']:,} of them exact ties, {shown['resolved']} double roundings resolved; "
            f"{shown['rustsrc']:,} finite ones against rustsrc.display_float")
    return n


def main(argv):
    args = argv[1:]
    if args[:1] == ["--sites"] and len(args) <= 2:
        return sites(args[1] if len(args) == 2 else None)
    if args[:1] == ["--agree"] and len(args) <= 2:
        return agree(args[1] if len(args) == 2 else None)
    if args not in ([], ["--self-test"], ["--full"]):
        print(USAGE, file=sys.stderr)
        return 2
    full = args == ["--full"]
    try:
        checks = self_test(print, full)
    except AssertionError as exc:
        print(f"text_ref: {'full ' if full else ''}self-test FAILED: {exc}", file=sys.stderr)
        return 1
    print(f"text_ref: {'full ' if full else ''}self-test passes ({checks} checks)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
