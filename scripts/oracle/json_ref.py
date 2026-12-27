#!/usr/bin/env python3
"""serde_json 1.0.154's text and number reading as bhava 2.1.0 uses them, and JavaScript's text of the same numbers,
modelled in Python integers (ADR 011 Decisions 2, 3 and 8; port plan §5 step 9, probe P4). The stdlib's float writers
(src/fmtf.cyr up to 3.1.3) and src/json.cyr are checked against it.

    python3 -I -B scripts/oracle/json_ref.py                    # the self-test (also --self-test)
    python3 -I -B scripts/oracle/json_ref.py --xcheck [selah]   # selah's recorded serde_json float text (non-gating)

`selah` defaults to the directory `selah` beside this checkout (two above this file), so it does not depend on the
current directory. Nothing here compiles or runs Rust or JavaScript (ADR 008): the tooling is the standard library,
and MPFR through mpfr_ref.py for the self-test's round trips. The versions are the ones `rust-old/Cargo.lock` locks:
serde_json 1.0.154, whose float text is zmij 1.0.23's, and serde_core 1.0.229. Their sources were read as text from the
cargo registry (`serde_json-1.0.154/src/`, `zmij-1.0.23/src/`, `serde_core-1.0.229/src/`; a citation `file:line` is
under one of them); JavaScript's rules are ECMA-262's text (Number::toString, §6.1.6.1.20; QuoteJSONString,
§25.5.2.3). It reads nothing of rust-old/, so it is no spec fact (D17).

**The float text** (`f32_text(bits)`, `f64_text(bits)`; ADR 011 Decision 2). serde_json writes a finite f32 or f64
with `zmij::Buffer::format_finite` (ser.rs:1691–1698, :1716–1723) and a NaN or ±∞ as `null` (`serialize_f32`,
`serialize_f64`, ser.rs:155–181). zmij (lib.rs:1509–1700, `write`) prints the shortest decimal that reads back to the
value at its own width: Schubfach's interval (`to_decimal`, lib.rs:1369), half an ulp either side, closed when the
binary significand is even and a quarter-ulp below at a power of two whose exponent field exceeds 1; among the
shortest candidates the nearest to the value, an exact tie to the even digit. `shortest(bits, width)` computes that
exactly, on Python integers, and says whether a tie was broken. The layout is zmij's on the first digit's decimal
exponent k (`dec_exp`): positional while k is in −6..=12 for an f32 and −5..=15 for an f64 (`FIXED_DEC_EXP`,
lib.rs:270, :320; upstream's are −4..=6 and −4..=15), an integer with `.0` (`1234e7 -> 12340000000.0`), a point inside
the digits (`12.34`), or `0.` and k − 1 zeros before them (`0.001234`); otherwise the first digit, `.` and the rest when
there are more, then `e`, `+` or `-`, and |k| unpadded (`1e-7`, `3.4028235e+38`). Zero is `0.0` or `-0.0`; a negative
value starts with `-`. Rust's `{}` (text_ref.display) takes the same digits but breaks an exact tie upward: 2^-12 is
`0.00024414062` here and `0.00024414063` there.

**Strings** (`serde_string(s)`). `format_escaped_str_contents` (ser.rs:2079) escapes the bytes the ESCAPE table marks
(ser.rs:2135–2165): `"` and `\\` as `\\"`, `\\\\`; 0x08, 0x09, 0x0A, 0x0C, 0x0D as `\\b`, `\\t`, `\\n`, `\\f`, `\\r`;
every other byte below 0x20 as `\\u00` and two lowercase hex digits (`write_char_escape`, ser.rs:1766–1798); every
other byte as it is, DEL and U+2028 included. `js_string(s)` is ECMA-262's QuoteJSONString: the same seven short
escapes, `\\u` and four lowercase hex digits for every other code point below U+0020 and for a lone surrogate, the rest
as it is. For any Rust string (no lone surrogate) the two are the same text; the self-test holds that over every
scalar value, against Python's `json.dumps(..., ensure_ascii=False)` too.

**Members** (`serde_struct(members)`, `value_object(members, preserve_order)`). serde's derive writes a struct's fields
in declaration order, compact (`{"a":1,"b":2}`). A `serde_json::Value` object is a `Map`, a BTreeMap by default and an
IndexMap with the `preserve_order` feature (map.rs:3–41): `value_object` sorts the names by their UTF-8 bytes
(String's Ord) unless `preserve_order`, which keeps them as given. JavaScript's JSON.parse and JSON.stringify keep the
order of a member that is no array index, which no bhava field name is.

**The JavaScript form** (`js_number(bits64)`, `js_json_number(bits64)`, `widen(bits32)`). secureyeoman's bridge
widened each f32 into a `serde_json::Value` (`Number::from_f32`: `f as f64`, and `None`, so `null`, for a NaN or ±∞:
number.rs:323–339; value/from.rs:30–44), serde_json wrote it with the f64 text above, JavaScript's JSON.parse read it
back to the same binary64, and JSON.stringify wrote Number::toString of it: NaN `NaN` and ±∞ `Infinity` (JSON.stringify
writes `null` for both), ±0 `0`, a negative value `-` and the text of its magnitude; otherwise the shortest digits s
of k digits whose value s·10^(n−k) reads back to the number, the nearest such, an exact tie to the even one (the
spec's Note 2, which V8's bignum-dtoa follows), laid out on n: the digits and n − k zeros when k ≤ n ≤ 21, a point
after n digits when 0 < n ≤ 21, `0.`, −n zeros and the digits when −6 < n ≤ 0, else the first digit, `.` and the rest
when k > 1, `e`, `+` or `-`, and |n − 1|. The digits are zmij's f64 digits, so `js_number` lays out `shortest(_, 64)`.

**The reader** (`serde_number(text)`, `serde_f32(text)`, `serde_f64(text)`; ADR 011 Decision 3, ADR 009 row 31).
serde_json 1.0.154 without `float_roundtrip` (bhava 2.1.0 enables none: `rust-old/Cargo.toml`) reads a number as
`deserialize_number` (de.rs:319–343) does, transcribed in its order on Python integers and IEEE binary64 arithmetic
(Python's float `*` and `/`, correctly rounded, gradual underflow):
- `parse_integer` (de.rs:462–507): a `0` takes no digit after it (InvalidNumber), `1`–`9` start a u64 significand;
  when `significand * 10 + digit` would pass `u64::MAX` (`overflow!`, de.rs:101–107) `parse_long_integer`
  (de.rs:714–738) drops every further integer digit and counts it into the exponent;
- `parse_number` (de.rs:509–528): a `.` or `e`/`E` goes on as a float; otherwise U64 (positive), I64 (negative and
  `-n` in i64), or F64 `-(significand as f64)` for `-0` and below `i64::MIN`;
- `parse_decimal` (de.rs:530–565): each fraction digit joins the significand and lowers the exponent; at u64's edge
  `parse_decimal_overflow` (de.rs:834–853) drops the rest; no digit after the point is InvalidNumber (or
  EofWhileParsingValue at the end);
- `parse_exponent` (de.rs:567–621): a sign, at least one digit, accumulated in an i32; past `i32::MAX`
  `parse_exponent_overflow` (de.rs:859–874) gives NumberOutOfRange for a nonzero significand and a positive exponent,
  else ±0.0; the exponent is the decimal one plus or minus it, saturating;
- `f64_from_parts` (de.rs:638–672): `significand as f64` (round to nearest even), then one multiply by POW10[e]
  (NumberOutOfRange when the product is infinite) or one divide by POW10[−e]; below 10^−308 a division by 1e308 first,
  repeated; zero stays zero. POW10 (de.rs:1306–1339) is 1e0 … 1e308, each Rust literal correctly rounded.
`from_str` then requires nothing but whitespace after it (TrailingCharacters). An f32 field takes the ParserNumber
through serde_core's f32 visitor (de/impls.rs:451–456): F64 `as f32` with its sign kept (`num_as_copysign_self`,
:222–240), U64 and I64 `as f32` (`num_as_self`, :188–197), each one round to nearest even (`narrow`, `_of_int`). That
is exact while the significand fits 53 bits and the power of ten is exact (to 10^22); past either it can miss.
serde_json's own test_roundtrip_f32 (tests/test.rs:1005–1013) holds the f32 text `7.038531e-26`, whose nearest binary64
is a binary32 midpoint (so the nearest binary64 narrowed misses it), to its value; its 7038531 / 1e32 does.

**The self-test** (the default; 82,739 checks, about 2.3 s): zmij's own vectors (tests/test.rs, each with its line) and
serde_json's test_write_f64 (tests/test.rs:145–156); the layout's switches at both widths; ECMA-262's layouts and
secureyeoman's JavaScript texts of widened binary32 values; the shortest digits of 26,092 values, 2,147 at the layout
boundaries (the values nearest each power of ten in range and their neighbours, at both widths), 11,942 binary32 and
11,993 binary64 values drawn by splitmix64 and 10 named, against text_ref.display's dragon digits, an independent
algorithm: a row may differ only on an exact tie taken down to the even digit, where dragon takes the upper (27 such
ties among the 48 met), by one unit; each text read back with MPFR to its value at its width (`mpfr_ref.from_decimal`),
the JS text to the widened binary64; serde_string, js_string and Python's json.dumps over every scalar value, in blocks
of 4,096; and the reader: serde_json's number-parse tests (tests/test.rs:755–873, :875–1003, :1005–1013), ADR 011's and
ADR 009 row 31's texts, MPFR's value for 4,000 seeded texts it reads exactly (at most 15 digits, |exponent| ≤ 22), and
the readings of the serde-written binary32 texts P4's exhaustive scratch run found misread (SWEEP_MISREADS). Last line
"json_ref: self-test passes (N checks)".

**The cross-check** (`--xcheck`, non-gating; ADR 008). selah recorded serde_json 1.0.154's own text while it still ran
Rust, in tests/golden/fmtf.tsv: 5,418 `f32::to_json` and 6,612 `f64::to_json` rows (the file's other 12,030 rows are
Rust's Display, text_ref's). They are read from selah's checkout at its tag SELAH_TAG (`git show
refs/tags/<tag>:<file>` by a git with no inherited GIT_* variable, as rfc3339_ref.py's `--xcheck`), the file held to
SELAH_SHA256 (the same at selah 1.0.0–1.0.2), each `g:` / `f:` input recomputed with `f32_text` / `f64_text`. A row
that differs is counted (the first 10 printed) and never gates: the exit status stays 0. A sibling not checked out,
without the tag, or holding another file is "unverified", also 0, which scripts/gates.sh fails outside `--ci`. Last
line "json_ref --xcheck: selah's <n> rows: <a> agree, <d> differ" or "json_ref --xcheck: unverified (…)".

**Interface:**
- `decode(bits, width)` → (negative, kind, c, q) with kind `zero`, `finite`, `inf` or `nan` and value c·2^q;
  `narrow(bits64)` → bits32 and `of_int(n)` → bits32 (each one rounding to nearest even, Rust's `as f32`);
  `widen(bits32)` → bits64 (exact); `f64_of_int(n)` → bits64 (`as f64`);
- `shortest(bits, width)` → (negative, digits, k, tie): the shortest round-trip digits (no trailing zero), the first
  digit's exponent k, and whether an exact tie was broken; ValueError for a zero or a non-finite value;
- `f32_text(bits)`, `f64_text(bits)`: serde_json's text; `js_number(bits64)`, `js_json_number(bits64)`;
- `serde_string(s)`, `js_string(s)`, `serde_struct(members)`, `value_object(members, preserve_order=False)` (members
  a list of (name, JSON text) pairs);
- `serde_number(text)` → ("F64", bits64) | ("U64", n) | ("I64", n), raising `SerdeError(code)` (`.code`: one of
  ERROR_CODES); `serde_f32(text)` → bits32, `serde_f64(text)` → bits64;
- `xcheck(selah)` → 0 (`Refusal` for rows it cannot read), `self_test()` → the number of checks.

Exit codes: 0 the self-test passed, or selah's rows were compared (each differing row counted, never gating) or selah
is unverified; 1 a failed self-test or a selah row it cannot read; 2 a usage error. `--xcheck` runs the self-test
first.
"""
import hashlib
import json
import os
import pathlib
import random
import re
import struct
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

USAGE = "usage: python3 -I -B scripts/oracle/json_ref.py [--self-test] | --xcheck [selah]"

SELAH_TAG = "1.0.2"
SELAH_GOLDEN = "tests/golden/fmtf.tsv"
SELAH_SHA256 = "9a10e19db01f65b77775d4d9f57be3d69a192b9c305a70939405e7b843cebefa"   # at 1.0.0, 1.0.1 and 1.0.2

U64_MAX = (1 << 64) - 1
I64_MIN = -(1 << 63)
I32_MAX = (1 << 31) - 1
ERROR_CODES = ("EofWhileParsingValue", "ExpectedSomeValue", "InvalidNumber", "NumberOutOfRange", "TrailingCharacters")

# Each width: (exponent bits, significand bits, bias). zmij's positional range (FIXED_DEC_EXP) on the first digit's
# exponent: lib.rs:270 (f32), :320 (f64).
_FORMAT = {32: (8, 23, 127), 64: (11, 52, 1023)}
_FIXED = {32: (-6, 12), 64: (-5, 15)}


class Refusal(Exception):
    """A selah row the cross-check cannot read: an input token, a header or a column it does not know."""


class SerdeError(Exception):
    """serde_json's refusal of a number text: `.code` is its ErrorCode's name (ERROR_CODES)."""

    def __init__(self, code):
        super().__init__(code)
        self.code = code


# ── binary formats ──

def decode(bits, width):
    """(negative, kind, c, q) of a binary32 (width 32) or binary64 (64) pattern: kind `zero`, `finite`, `inf` or
    `nan`; a finite value is c·2^q, c the significand with its hidden bit."""
    eb, mb, bias = _FORMAT[width]
    if not isinstance(bits, int) or not 0 <= bits < (1 << width):
        raise ValueError(f"json_ref: {bits!r} is not a {width}-bit pattern")
    neg = bool(bits >> (width - 1))
    e = (bits >> mb) & ((1 << eb) - 1)
    m = bits & ((1 << mb) - 1)
    if e == (1 << eb) - 1:
        return neg, ("nan" if m else "inf"), 0, 0
    if e == 0:
        return neg, ("finite" if m else "zero"), m, 1 - bias - mb
    return neg, "finite", m | (1 << mb), e - bias - mb


def _encode(neg, c, q, width):
    """The pattern of ±c·2^q rounded once to the width, nearest even, subnormals rounded once, overflow to ±∞."""
    eb, mb, bias = _FORMAT[width]
    sign = (1 << (width - 1)) if neg else 0
    if c == 0:
        return sign
    emin_q = 1 - bias - mb                       # the subnormal quantum's exponent
    e = c.bit_length() - 1 + q                   # the value's binary exponent
    qe = max(e - mb, emin_q)
    if q >= qe:
        m = c << (q - qe)
    else:
        sh = qe - q
        m = c >> sh
        rem = c & ((1 << sh) - 1)
        half = 1 << (sh - 1)
        if rem > half or (rem == half and m & 1):
            m += 1
    if m == 1 << (mb + 1):
        m >>= 1
        qe += 1
    if m >= 1 << mb:
        field = qe + mb + bias
        if field >= (1 << eb) - 1:
            return sign | (((1 << eb) - 1) << mb)
        return sign | (field << mb) | (m - (1 << mb))
    return sign | m


def narrow(bits64):
    """Rust's `x as f32` of a binary64: one rounding to nearest even (a NaN keeps its sign, quieted, as serde's
    copysign keeps it; ±∞ stays)."""
    neg, kind, c, q = decode(bits64, 64)
    if kind == "nan":
        return (0x80000000 if neg else 0) | 0x7FC00000
    if kind == "inf":
        return (0x80000000 if neg else 0) | 0x7F800000
    return _encode(neg, c, q, 32)


def of_int(n):
    """Rust's `n as f32` of an integer (u64 or i64): one rounding to nearest even (`_bhv_of_int`)."""
    return _encode(n < 0, abs(n), 0, 32)


def f64_of_int(n):
    """Rust's `n as f64` of an integer: one rounding to nearest even."""
    return _encode(n < 0, abs(n), 0, 64)


def widen(bits32):
    """The binary64 holding a binary32's value exactly (Rust's `x as f64`; a NaN's payload shifted, as the hardware
    does)."""
    neg, kind, c, q = decode(bits32, 32)
    sign = (1 << 63) if neg else 0
    if kind == "nan":
        return sign | 0x7FF0000000000000 | ((bits32 & 0x7FFFFF) << 29)
    if kind == "inf":
        return sign | 0x7FF0000000000000
    return _encode(neg, c, q, 64)


def _f(bits64):
    return struct.unpack("<d", struct.pack("<Q", bits64))[0]


def _b(x):
    return struct.unpack("<Q", struct.pack("<d", x))[0]


# ── shortest digits (Schubfach's interval, exact) ──

def _ratio(num_scale2, num, e10):
    """The integer pair (N, D) with N / D = num · 2^num_scale2 / 10^e10."""
    n, d = num, 1
    if num_scale2 >= 0:
        n <<= num_scale2
    else:
        d <<= -num_scale2
    if e10 >= 0:
        d *= 10 ** e10
    else:
        n *= 10 ** (-e10)
    return n, d


def shortest(bits, width):
    """(negative, digits, k, tie) of a finite nonzero binary32 or binary64: the fewest decimal digits whose value
    reads back to it at its width (the interval of to_decimal, zmij lib.rs:1369: half an ulp either side, a quarter
    below at a power of two whose exponent field exceeds 1, both ends included when the significand c is even), the
    nearest to it among them and an exact tie to the even one; digits has no trailing zero and k is its first digit's
    decimal exponent; tie is None, or "down" or "up" when two candidates were equally near and the even rule took the
    lower or the upper (Rust's dragon takes the upper: they differ on "down" alone)."""
    neg, kind, c, q = decode(bits, width)
    if kind != "finite":
        raise ValueError(f"json_ref: shortest of a {kind} value")
    eb, mb, bias = _FORMAT[width]
    lower_closer = c == 1 << mb and (bits >> mb) & ((1 << eb) - 1) > 1
    # On the scale 2^(q-2): v = 4c, the ends 4c - (1 or 2) and 4c + 2.
    v4, lo4, hi4 = 4 * c, 4 * c - (1 if lower_closer else 2), 4 * c + 2
    closed = c % 2 == 0
    s2 = q - 2
    # k0: the decimal exponent of the value's first digit, estimated from the bit lengths, then made exact.
    n, d = _ratio(s2, v4, 0)
    k0 = ((n.bit_length() - d.bit_length()) * 30103) // 100000
    while True:                                  # 10^k0 <= v < 10^(k0+1)
        n1, d1 = _ratio(s2, v4, k0)
        if n1 < d1:
            k0 -= 1
        elif n1 >= 10 * d1:
            k0 += 1
        else:
            break
    def candidates(p):
        """(dlo, dhi, nv, dv, e10): the digit strings of length p (as integers in units of 10^e10) inside the
        interval, and the value in those units."""
        e10 = k0 - p + 1
        na, da = _ratio(s2, lo4, e10)
        nb, db = _ratio(s2, hi4, e10)
        nv, dv = _ratio(s2, v4, e10)
        dlo = -((-na) // da)                     # ceil(a / unit)
        if dlo * da == na and not closed:
            dlo += 1
        dhi = nb // db                           # floor(b / unit)
        if dhi * db == nb and not closed:
            dhi -= 1
        return dlo, dhi, nv, dv, e10

    # The fewest digits: candidates exist at every length from it on, so a binary search finds it.
    lo_p, hi_p = 1, 9 if width == 32 else 17
    while lo_p < hi_p:
        mid = (lo_p + hi_p) // 2
        dlo, dhi, _, _, _ = candidates(mid)
        if dlo <= dhi:
            hi_p = mid
        else:
            lo_p = mid + 1
    dlo, dhi, nv, dv, e10 = candidates(lo_p)
    if dlo > dhi:
        raise AssertionError(f"json_ref: no shortest digits within {lo_p}")
    fl = nv // dv
    rem2 = 2 * (nv - fl * dv)
    r = fl + 1 if rem2 > dv or (rem2 == dv and fl % 2 == 1) else fl
    tie = None
    if rem2 == dv and dlo <= fl and fl + 1 <= dhi:
        tie = "down" if r == fl else "up"
    r = min(max(r, dlo), dhi)
    ds = str(r)
    return neg, ds.rstrip("0"), e10 + len(ds) - 1, tie


def _serde_layout(neg, digits, k, width):
    lo, hi = _FIXED[width]
    sign = "-" if neg else ""
    n = len(digits)
    if lo <= k <= hi:
        if n - 1 <= k:
            return sign + digits + "0" * (k - n + 1) + ".0"
        if k >= 0:
            return sign + digits[:k + 1] + "." + digits[k + 1:]
        return sign + "0." + "0" * (-k - 1) + digits
    mant = digits[0] + ("." + digits[1:] if n > 1 else "")
    return f"{sign}{mant}e{'+' if k >= 0 else '-'}{abs(k)}"


def _text(bits, width):
    neg, kind, _, _ = decode(bits, width)
    if kind in ("nan", "inf"):
        return "null"
    if kind == "zero":
        return "-0.0" if neg else "0.0"
    neg, digits, k, _ = shortest(bits, width)
    return _serde_layout(neg, digits, k, width)


def f32_text(bits):
    """serde_json 1.0.154's text of an f32 (zmij's, or `null`)."""
    return _text(bits, 32)


def f64_text(bits):
    """serde_json 1.0.154's text of an f64 (zmij's, or `null`)."""
    return _text(bits, 64)


def js_number(bits64):
    """ECMA-262 Number::toString(x) of a binary64, radix 10."""
    neg, kind, _, _ = decode(bits64, 64)
    if kind == "nan":
        return "NaN"
    if kind == "inf":
        return "-Infinity" if neg else "Infinity"
    if kind == "zero":
        return "0"
    _, digits, kd, _ = shortest(bits64, 64)
    sign = "-" if neg else ""
    k, n = len(digits), kd + 1
    if k <= n <= 21:
        return sign + digits + "0" * (n - k)
    if 0 < n <= 21:
        return sign + digits[:n] + "." + digits[n:]
    if -6 < n <= 0:
        return sign + "0." + "0" * (-n) + digits
    e = n - 1
    mant = digits if k == 1 else digits[0] + "." + digits[1:]
    return f"{sign}{mant}e{'+' if e >= 0 else '-'}{abs(e)}"


def js_json_number(bits64):
    """JSON.stringify's text of a Number: `null` for a NaN or ±∞, else Number::toString."""
    neg, kind, _, _ = decode(bits64, 64)
    return "null" if kind in ("nan", "inf") else js_number(bits64)


# ── strings and members ──

_SHORT = {0x22: '\\"', 0x5C: "\\\\", 0x08: "\\b", 0x09: "\\t", 0x0A: "\\n", 0x0C: "\\f", 0x0D: "\\r"}
_SERDE_ESC = {cp: _SHORT.get(cp, f"\\u00{cp >> 4:x}{cp & 15:x}") for cp in list(range(0x20)) + [0x22, 0x5C]}
_JS_ESC = {**_SERDE_ESC, **{cp: f"\\u{cp:04x}" for cp in range(0xD800, 0xE000)}}
_SURROGATE = re.compile("[\ud800-\udfff]")


def serde_string(s):
    """serde_json's quoted text of a Rust string (ESCAPE, ser.rs:2135–2165): the seven short escapes, `\\u00xx`
    (lowercase) for the other bytes below 0x20, every other byte as it is. ValueError for a lone surrogate, which no
    Rust string holds."""
    m = _SURROGATE.search(s)
    if m:
        raise ValueError(f"json_ref: a lone surrogate U+{ord(m.group()):04X} is no Rust string's")
    return '"' + s.translate(_SERDE_ESC) + '"'


def js_string(s):
    """ECMA-262 QuoteJSONString of a string of code points (a lone surrogate allowed): the seven short escapes, `\\u`
    and four lowercase hex digits below U+0020 and for a lone surrogate, every other code point as it is."""
    return '"' + s.translate(_JS_ESC) + '"'


def serde_struct(members):
    """A derived struct's compact text: its (name, JSON text) members in the order given (declaration order)."""
    return "{" + ",".join(serde_string(k) + ":" + v for k, v in members) + "}"


def value_object(members, preserve_order=False):
    """A serde_json::Value object's text: by name's UTF-8 bytes (BTreeMap), or as given with preserve_order."""
    ms = list(members) if preserve_order else sorted(members, key=lambda kv: kv[0].encode("utf-8"))
    return "{" + ",".join(serde_string(k) + ":" + v for k, v in ms) + "}"


# ── serde_json 1.0.154's number reader (float_roundtrip off) ──

_POW10 = [float(f"1e{i}") for i in range(309)]   # de.rs:1306–1339, each literal correctly rounded


def _overflow(a, b, c):
    """`overflow!(a * 10 + b, c)` (de.rs:101–107)."""
    return a >= c // 10 and (a > c // 10 or b > c % 10)


class _Reader:
    """serde_json's Deserializer over a byte string, only the number path (de.rs:319–874)."""

    def __init__(self, data):
        self.b = data
        self.i = 0

    def peek(self):
        return self.b[self.i] if self.i < len(self.b) else None

    def peek_or_null(self):
        return self.b[self.i] if self.i < len(self.b) else 0

    def eat(self):
        self.i += 1

    def next_char(self):
        c = self.peek()
        if c is not None:
            self.i += 1
        return c

    def parse_integer(self, positive):                       # de.rs:462–507
        nxt = self.next_char()
        if nxt is None:
            raise SerdeError("EofWhileParsingValue")
        if nxt == 0x30:
            if 0x30 <= self.peek_or_null() <= 0x39:
                raise SerdeError("InvalidNumber")
            return self.parse_number(positive, 0)
        if 0x31 <= nxt <= 0x39:
            sig = nxt - 0x30
            while True:
                c = self.peek_or_null()
                if 0x30 <= c <= 0x39:
                    digit = c - 0x30
                    if _overflow(sig, digit, U64_MAX):
                        return ("F64", self.parse_long_integer(positive, sig))
                    self.eat()
                    sig = sig * 10 + digit
                else:
                    return self.parse_number(positive, sig)
        raise SerdeError("InvalidNumber")

    def parse_number(self, positive, sig):                   # de.rs:509–528
        c = self.peek_or_null()
        if c == 0x2E:
            return ("F64", self.parse_decimal(positive, sig, 0))
        if c in (0x65, 0x45):
            return ("F64", self.parse_exponent(positive, sig, 0))
        if positive:
            return ("U64", sig)
        neg = -sig
        neg_wrapped = ((neg + (1 << 63)) % (1 << 64)) - (1 << 63)     # (significand as i64).wrapping_neg()
        if neg_wrapped >= 0:
            return ("F64", _b(-float(sig)))                   # -(significand as f64)
        return ("I64", neg_wrapped)

    def parse_decimal(self, positive, sig, exp_before):      # de.rs:530–565
        self.eat()
        exp_after = 0
        while True:
            c = self.peek_or_null()
            if not 0x30 <= c <= 0x39:
                break
            digit = c - 0x30
            if _overflow(sig, digit, U64_MAX):
                return self.parse_decimal_overflow(positive, sig, exp_before + exp_after)
            self.eat()
            sig = sig * 10 + digit
            exp_after -= 1
        if exp_after == 0:
            raise SerdeError("InvalidNumber" if self.peek() is not None else "EofWhileParsingValue")
        exponent = exp_before + exp_after
        if self.peek_or_null() in (0x65, 0x45):
            return self.parse_exponent(positive, sig, exponent)
        return self.f64_from_parts(positive, sig, exponent)

    def parse_exponent(self, positive, sig, starting_exp):   # de.rs:567–621
        self.eat()
        c = self.peek_or_null()
        positive_exp = True
        if c == 0x2B:
            self.eat()
        elif c == 0x2D:
            self.eat()
            positive_exp = False
        nxt = self.next_char()
        if nxt is None:
            raise SerdeError("EofWhileParsingValue")
        if not 0x30 <= nxt <= 0x39:
            raise SerdeError("InvalidNumber")
        exp = nxt - 0x30
        while True:
            c = self.peek_or_null()
            if not 0x30 <= c <= 0x39:
                break
            self.eat()
            digit = c - 0x30
            if _overflow(exp, digit, I32_MAX):
                return self.parse_exponent_overflow(positive, sig == 0, positive_exp)
            exp = exp * 10 + digit
        final = starting_exp + exp if positive_exp else starting_exp - exp
        final = max(-(1 << 31), min(I32_MAX, final))          # saturating_add / saturating_sub
        return self.f64_from_parts(positive, sig, final)

    def f64_from_parts(self, positive, sig, exponent):        # de.rs:638–672
        f = float(sig)                                        # `significand as f64`, nearest even
        while True:
            a = abs(exponent)
            if a < len(_POW10):
                if exponent >= 0:
                    f *= _POW10[a]
                    if f == float("inf"):
                        raise SerdeError("NumberOutOfRange")
                else:
                    f /= _POW10[a]
                break
            if f == 0.0:
                break
            if exponent >= 0:
                raise SerdeError("NumberOutOfRange")
            f /= 1e308
            exponent += 308
        return _b(f if positive else -f)

    def parse_long_integer(self, positive, sig):              # de.rs:714–738
        exponent = 0
        while True:
            c = self.peek_or_null()
            if 0x30 <= c <= 0x39:
                self.eat()
                exponent += 1
            elif c == 0x2E:
                return self.parse_decimal(positive, sig, exponent)
            elif c in (0x65, 0x45):
                return self.parse_exponent(positive, sig, exponent)
            else:
                return self.f64_from_parts(positive, sig, exponent)

    def parse_decimal_overflow(self, positive, sig, exponent):   # de.rs:834–853
        while 0x30 <= self.peek_or_null() <= 0x39:
            self.eat()
        if self.peek_or_null() in (0x65, 0x45):
            return self.parse_exponent(positive, sig, exponent)
        return self.f64_from_parts(positive, sig, exponent)

    def parse_exponent_overflow(self, positive, zero_sig, positive_exp):   # de.rs:859–874
        if not zero_sig and positive_exp:
            raise SerdeError("NumberOutOfRange")
        while 0x30 <= self.peek_or_null() <= 0x39:
            self.eat()
        return _b(0.0 if positive else -0.0)


def serde_number(text):
    """`serde_json::from_str` of a number text, to the ParserNumber deserialize_number gives (de.rs:319–343):
    ("F64", bits64), ("U64", n) or ("I64", n); SerdeError for a refusal, trailing characters included."""
    r = _Reader(text.encode("utf-8") if isinstance(text, str) else bytes(text))
    while r.peek() in (0x20, 0x0A, 0x09, 0x0D):              # parse_whitespace
        r.eat()
    c = r.peek()
    if c is None:
        raise SerdeError("EofWhileParsingValue")
    if c == 0x2D:
        r.eat()
        out = r.parse_integer(False)
    elif 0x30 <= c <= 0x39:
        out = r.parse_integer(True)
    else:
        raise SerdeError("ExpectedSomeValue")
    while r.peek() in (0x20, 0x0A, 0x09, 0x0D):
        r.eat()
    if r.peek() is not None:
        raise SerdeError("TrailingCharacters")
    return out


def serde_f32(text):
    """2.1.0's reading of a number text into an f32 field: serde_number, then `as f32` (de/impls.rs:451–456)."""
    kind, v = serde_number(text)
    return narrow(v) if kind == "F64" else of_int(v)


def serde_f64(text):
    """2.1.0's reading of a number text into an f64 field: serde_number, then `as f64` for an integer."""
    kind, v = serde_number(text)
    return v if kind == "F64" else f64_of_int(v)


# ── the cross-check: --xcheck ──

def _git_env():
    """The caller's environment less every GIT_* variable, with no system or global configuration."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
    return env


def _selah_rows(text):
    """[(line, fn, bits, want)] of fmtf.tsv's `f32::to_json` and `f64::to_json` rows, the header held."""
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    head = [ln for ln in lines if ln.startswith("#")]
    if not head or head[0] != "# format 1 · module fmtf":
        raise Refusal(f"selah's {SELAH_GOLDEN}: the header {head[:1]!r} is not format 1's for module fmtf")
    rows, total = [], 0
    for n, line in enumerate(lines, 1):
        if line.startswith("#"):
            continue
        total += 1
        parts = line.split("\t")
        if len(parts) != 5:
            raise Refusal(f"selah's {SELAH_GOLDEN}:{n}: {len(parts)} columns")
        fn, _, ins, outs, _ = parts
        if fn not in ("f32::to_json", "f64::to_json"):
            continue
        pre, width = ("g:", 8) if fn.startswith("f32") else ("f:", 16)
        if not re.fullmatch(re.escape(pre) + "[0-9a-f]{%d}" % width, ins) or not outs.startswith("s:") or \
                not re.fullmatch(r"s:[-+.e0-9nul]+", outs):
            raise Refusal(f"selah's {SELAH_GOLDEN}:{n}: {fn} {ins} → {outs} is not a bit pattern → text row")
        rows.append((n, fn, int(ins[2:], 16), outs[2:]))
    declared = [ln for ln in head if ln.startswith("# rows: ")]
    if len(declared) != 1 or declared[0] != f"# rows: {total}":
        raise Refusal(f"selah's {SELAH_GOLDEN}: {declared} for {total} rows")
    return rows


def xcheck(selah, sha256=SELAH_SHA256):
    """`--xcheck`: selah's recorded serde_json float text against f32_text / f64_text, counted, never gated."""
    selah = pathlib.Path(selah).resolve()
    if not (selah / ".git").exists():
        print(f"json_ref --xcheck: unverified (selah not checked out at {selah})")
        return 0
    try:
        got = subprocess.run(["git", "-c", "core.hooksPath=" + os.devnull, "-C", str(selah), "show",
                              f"refs/tags/{SELAH_TAG}:{SELAH_GOLDEN}"], capture_output=True, timeout=60,
                             env=_git_env())
    except (OSError, subprocess.SubprocessError) as exc:
        print(f"json_ref --xcheck: unverified (git cannot read selah at {selah}: {type(exc).__name__})")
        return 0
    if got.returncode != 0:
        print(f"json_ref --xcheck: unverified (selah at {selah} has no tag {SELAH_TAG} holding {SELAH_GOLDEN})")
        return 0
    digest = hashlib.sha256(got.stdout).hexdigest()
    if digest != sha256:
        print(f"json_ref --xcheck: unverified (selah's {SELAH_TAG}:{SELAH_GOLDEN} has sha256 {digest}, not the "
              f"recorded {sha256}: the tag moved?)")
        return 0
    try:
        text = got.stdout.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise Refusal(f"selah's {SELAH_GOLDEN} is not UTF-8 ({exc})") from None
    rows = _selah_rows(text)
    print(f"json_ref --xcheck: selah {SELAH_TAG}'s {SELAH_GOLDEN} ({selah}), sha256 {digest}: serde_json 1.0.154's "
          f"output from selah's Rust oracle, read as evidence (non-gating; ADR 008)")
    per, shown = {}, 0
    for n, fn, bits, want in rows:
        ours = f32_text(bits) if fn.startswith("f32") else f64_text(bits)
        a, d = per.get(fn, (0, 0))
        per[fn] = (a + (ours == want), d + (ours != want))
        if ours != want and shown < 10:
            shown += 1
            print(f"DIFFERS  {SELAH_GOLDEN}:{n} {fn} {bits:#x} → selah {want}, the model {ours}")
    for fn in sorted(per):
        a, d = per[fn]
        print(f"  {fn:<14} {a + d:>5} rows: {a} agree, {d} differ")
    ta = sum(a for a, _ in per.values())
    td = sum(d for _, d in per.values())
    print(f"json_ref --xcheck: selah's {len(rows)} rows: {ta} agree, {td} differ")
    return 0


# ── the self-test ──

# zmij 1.0.23's own vectors (tests/test.rs, the line of each assert): (width, value's text, zmij's output). `dtoa`
# and `ftoa` call `format`, which serde's `format_finite` equals on a finite value.
ZMIJ_VECTORS = [
    (64, "6.62607015e-34", "6.62607015e-34", 16), (64, "5.444310685350916e+14", "544431068535091.6", 19),
    (64, "5e-324", "5e-324", 24), (64, "1e-323", "1e-323", 25), (64, "1.2e-322", "1.2e-322", 26),
    (64, "1.24e-322", "1.24e-322", 27), (64, "1.234e-320", "1.234e-320", 28),
    (64, "2.2250738585072004e-308", "2.2250738585072004e-308", 29), (64, "1.0", "1.0", 54), (64, "0.0", "0.0", 59),
    (64, "-0.0", "-0.0", 60), (64, "-4.932096661796888e-226", "-4.932096661796888e-226", 76),
    (64, "3.439070283483335e+35", "3.439070283483335e+35", 79),
    (64, "6.606854224493745e-17", "6.606854224493745e-17", 85),
    (64, "6.079537928711555e+61", "6.079537928711555e+61", 88),
    (64, "1.3588129002659584e-245", "1.3588129002659584e-245", 93),
    (64, "2.9802322387695312e-08", "2.9802322387695312e-8", 94),
    (64, "5.960464477539063e-08", "5.960464477539063e-8", 95),
    (64, "1.3076622631878654e+65", "1.3076622631878654e+65", 96),
    (64, "9.03725590277404e+159", "9.03725590277404e+159", 97),
    (64, "9.03725590277404e+160", "9.03725590277404e+160", 98),
    (64, "9.03725590277404e+161", "9.03725590277404e+161", 99),
    (64, "9.03725590277404e+162", "9.03725590277404e+162", 100),
    (64, "5.960464477539062e-07", "5.960464477539062e-7", 101), (64, "43210.0", "43210.0", 106),
    (64, "43210.1", "43210.1", 107), (64, "10000.0", "10000.0", 108),
    (64, "-5942736479622170.0", "-5942736479622170.0", 109),
    (32, "43210.0", "43210.0", 123), (32, "43210.1", "43210.1", 124), (32, "10000.0", "10000.0", 125),
    (32, "6.62607e-34", "6.62607e-34", 130), (32, "1.342178e+08", "134217800.0", 131),
    (32, "1.3421781e+08", "134217810.0", 132), (32, "1e-45", "1e-45", 137),
]

# serde_json 1.0.154's test_write_f64 (tests/test.rs:145–156).
SERDE_WRITE_F64 = [("3.0", "3.0"), ("3.1", "3.1"), ("-1.5", "-1.5"), ("0.5", "0.5"),
                   ("-1.7976931348623157e308", "-1.7976931348623157e+308"),
                   ("1.7976931348623157e308", "1.7976931348623157e+308"),
                   ("2.220446049250313e-16", "2.220446049250313e-16")]

# ECMA-262 Number::toString's layouts (§6.1.6.1.20 steps 6–12), each derived by hand from the rule: (binary64 text,
# JavaScript's text).
ECMA_VECTORS = [
    ("1e21", "1e+21"), ("1e20", "100000000000000000000"), ("123e-20", "1.23e-18"), ("0.000001", "0.000001"),
    ("1e-7", "1e-7"), ("-0.0", "0"), ("0.0", "0"), ("9007199254740992", "9007199254740992"), ("5e-324", "5e-324"),
    ("1.7976931348623157e308", "1.7976931348623157e+308"), ("0.30000000000000004", "0.30000000000000004"),
    ("100", "100"), ("1.5", "1.5"), ("-1.5e-7", "-1.5e-7"), ("123456789012345680000", "123456789012345680000"),
    ("0.0000012", "0.0000012"), ("1.2e-7", "1.2e-7"), ("1.2e21", "1.2e+21"),
    ("120000000000000000000", "120000000000000000000"), ("12.5", "12.5"), ("0.125", "0.125"),
]

# serde_json 1.0.154's number-parse tests, as 2.1.0 builds them (float_roundtrip off), the line of each: (text, the
# value's literal or None for a refusal, the ErrorCode).
SERDE_PARSE = [
    ("0.0", "0.0", 878), ("3.0", "3.0", 879), ("3.1", "3.1", 880), ("-1.2", "-1.2", 881), ("0.4", "0.4", 882),
    ("2.638344616030823e-256", "2.638344616030823e-256", 885), ("3.00", "3.0", 892), ("0.4e5", "0.4e5", 893),
    ("0.4e+5", "0.4e5", 894), ("0.4e15", "0.4e15", 895), ("0.4e+15", "0.4e15", 896), ("0.4e-01", "0.4e-1", 897),
    (" 0.4e-01 ", "0.4e-1", 898), ("0.4e-001", "0.4e-1", 899), ("0.4e-0", "0.4e0", 900), ("0.00e00", "0.0", 901),
    ("0.00e+00", "0.0", 902), ("0.00e-00", "0.0", 903), ("3.5E-2147483647", "0.0", 904),
    ("0.0100000000000000000001", "0.01", 905), ("-9223372036854775809", "-9223372036854775809", 906),
    ("18446744073709552000", "18446744073709552000", 910), ("2.220446049250313e-16", "2.220446049250313e-16", 914),
    ("0.0000000000000000000000000000000000000000000000000123e50", "1.23", 916),
    ("100e-777777777777777777777777777", "0.0", 919),
    ("1010101010101010101010101010101010101010", "10101010101010101010e20", 921),
    ("0.1010101010101010101010101010101010101010", "0.1010101010101010101", 925),
    ("0e1000000000000000000000000000000000000000000000", "0.0", 928),
    ("1" + "0" * 308, "1e308", 930), ("1" + "0" * 300 + ".0e8", "1e308", 939),
    ("1" + "0" * 300 + "e8", "1e308", 948), ("1" + "0" * 318 + "e-10", "1e308", 957),
    ("+", None, "ExpectedSomeValue", 757), (".", None, "ExpectedSomeValue", 758),
    ("-", None, "EofWhileParsingValue", 759), ("00", None, "InvalidNumber", 760),
    ("0x80", None, "TrailingCharacters", 761), (".0", None, "ExpectedSomeValue", 763),
    ("0.", None, "EofWhileParsingValue", 764), ("1.", None, "EofWhileParsingValue", 765),
    ("1.a", None, "InvalidNumber", 766), ("1.e1", None, "InvalidNumber", 767),
    ("1e", None, "EofWhileParsingValue", 768), ("1e+", None, "EofWhileParsingValue", 769),
    ("1a", None, "TrailingCharacters", 770), ("100e777777777777777777777777777", None, "NumberOutOfRange", 772),
    ("-100e777777777777777777777777777", None, "NumberOutOfRange", 776),
    ("1" + "0" * 309, None, "NumberOutOfRange", 780),
    ("1" + "0" * 300 + ".0e9", None, "NumberOutOfRange", 790), ("1" + "0" * 300 + "e9", None, "NumberOutOfRange", 800),
]
# test_parse_number_errors' line numbers above are the tuples' lines; the three long texts are 1e309 (:780–789,
# :790–799, :800–809). The 10^308 rows are test_parse_f64's (:929–966). (i64::MIN as f64) - 1.0 and (u64::MAX as
# f64) + 1.0 are written with Rust's `{}` (:906–913): -9223372036854775808 and 18446744073709551616's shortest digits
# laid out positionally, the texts above.

# test_parse_negative_zero (tests/test.rs:850–871): every text reads as a negative zero into an f32 and an f64.
SERDE_NEG_ZERO = ["-0", "-0.0", "-0e2", "-0.0e2", "-1e-400", "-1e-4000000000000000000000000000000000000000000000000"]

# The texts ADR 011 Decision 3 and ADR 009 row 31 name, with 2.1.0's reading (by hand from f64_from_parts):
# (text, width, 2.1.0's bits, the nearest value's bits).
ADR_TEXTS = [
    ("0.09501499143222059", 64, 0x3FB852E708D4C379, 0x3FB852E708D4C378),
    ("8e-28", 64, None, None),                                  # one ulp off: checked against MPFR below
    ("1.0000000596046448", 32, 0x3F800000, 0x3F800001),
    ("7.038531e-26", 32, 0x15AE43FD, 0x15AE43FD),
    ("-7.038531e-26", 32, 0x95AE43FD, 0x95AE43FD),
    ("1.79769313486231581e308", 64, 0x7FEFFFFFFFFFFFFF, None),   # nearest overflows; serde reads f64::MAX
]

# P4's exhaustive scratch run (port-parity.md §14.11; measured, not pinned): every positive finite nonzero binary32
# (2,139,095,039), printed by selah's serde_json printer (sharira 2.1.2's copy), read two ways. The nearest binary64
# narrowed once misreads this one value's text alone, and 2.1.0's reading (serde_number's, in Cyrius) none: (bits,
# 2.1.0's reading, the nearest binary64 narrowed). Its negative is misread alike.
SWEEP_MISREADS = [
    (0x15AE43FD, 0x15AE43FD, 0x15AE43FE),
]


class _Rng:
    """splitmix64, seeded: the same draws on every host."""

    def __init__(self, seed):
        self.s = seed & U64_MAX

    def next(self):
        self.s = (self.s + 0x9E3779B97F4A7C15) & U64_MAX
        z = self.s
        z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & U64_MAX
        z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & U64_MAX
        return z ^ (z >> 31)


def _digits_of_display(text):
    """(negative, digits, k) of text_ref.display's positional text."""
    neg = text.startswith("-")
    t = text[1:] if neg else text
    ip, _, fp = t.partition(".")
    allds = (ip + fp).lstrip("0")
    lead = len(ip.lstrip("0"))
    k = lead - 1 if lead else -(len(fp) - len(fp.lstrip("0"))) - 1
    return neg, allds.rstrip("0"), k


def _dec_value(digits, k):
    """(integer, exponent) of the decimal digits·10^(k − len + 1)."""
    return int(digits), k - len(digits) + 1


def _layout_boundaries():
    """(width, bits) at each layout boundary: the nearest values to 10^k and their neighbours, every k each layout
    rule reads, and the values either side of JavaScript's switches."""
    import mpfr_ref as M
    out = []
    for width, fmt, ks in ((32, M._F32, range(-46, 40)), (64, M._F64, range(-325, 309))):
        for k in ks:
            v = M.from_decimal(f"1e{k}", fmt)
            if v == 0.0 or v == float("inf"):
                continue
            b = M.f32_bits(v) if width == 32 else M.bits(v)
            for d in (-1, 0, 1):
                if 0 < b + d < (0x7F800000 if width == 32 else 0x7FF0000000000000):
                    out.append((width, b + d))
    return out


def self_test():
    import mpfr_ref as M
    import text_ref
    checks = 0

    def check(cond, what):
        nonlocal checks
        checks += 1
        if not cond:
            raise AssertionError(what)

    # 1. zmij's vectors and serde_json's test_write_f64.
    for width, val, want, line in ZMIJ_VECTORS:
        x = M.from_decimal(val.lstrip("-"), M._F64 if width == 64 else M._F32)
        if val.startswith("-"):
            x = -x
        bits = M.bits(x) if width == 64 else M.f32_bits(x)
        got = f64_text(bits) if width == 64 else f32_text(bits)
        check(got == want, f"zmij tests/test.rs:{line}: {val} → {got!r}, want {want!r}")
    for val, want in SERDE_WRITE_F64:
        x = M.from_decimal(val.lstrip("-"), M._F64)
        got = f64_text(M.bits(-x if val.startswith("-") else x))
        check(got == want, f"serde_json test_write_f64: {val} → {got!r}, want {want!r}")
    for bits, want in ((0x7F800000, "null"), (0xFF800000, "null"), (0x7FC00000, "null"), (0xFFC00001, "null"),
                       (0x80000000, "-0.0"), (0x00000000, "0.0"), (0x7F7FFFFF, "3.4028235e+38"),
                       (0x00800000, "1.1754944e-38"), (0x00000001, "1e-45"), (0x15AE43FD, "7.038531e-26")):
        check(f32_text(bits) == want, f"f32_text({bits:#x}) = {f32_text(bits)!r}, want {want!r}")
    # The layout's switches (lib.rs:270, :320), by the values' texts: (width, value, serde_json's text).
    for width, val, want in ((32, "0.1", "0.1"), (32, "1e-7", "1e-7"), (32, "0.000001", "0.000001"),
                             (32, "0.0000012", "0.0000012"), (32, "1.2e-7", "1.2e-7"),
                             (32, "1e12", "1000000000000.0"), (32, "5e12", "5000000000000.0"),
                             (32, "1e13", "1e+13"), (32, "1.5e13", "1.5e+13"), (32, "9.223372e18", "9.223372e+18"),
                             (32, "12.5", "12.5"), (32, "300", "300.0"),
                             (64, "0.00001", "0.00001"), (64, "0.000001", "1e-6"), (64, "1.5e-6", "1.5e-6"),
                             (64, "7.62939453125e-6", "7.62939453125e-6"), (64, "1e15", "1000000000000000.0"),
                             (64, "9999999999999998", "9999999999999998.0"), (64, "1e16", "1e+16"),
                             (64, "0.1", "0.1"), (64, "300", "300.0"), (64, "1.7976931348623157e308",
                                                                         "1.7976931348623157e+308")):
        x = M.from_decimal(val, M._F64 if width == 64 else M._F32)
        got = f64_text(M.bits(x)) if width == 64 else f32_text(M.f32_bits(x))
        check(got == want, f"{width}-bit {val}: {got!r}, want {want!r}")
    for bits, want in ((0x7FF0000000000000, "null"), (0x7FF8000000000000, "null"), (0x8000000000000000, "-0.0"),
                       (0x0000000000000001, "5e-324")):
        check(f64_text(bits) == want, f"f64_text({bits:#x}) = {f64_text(bits)!r}, want {want!r}")

    # 2. ECMA-262's layouts.
    for val, want in ECMA_VECTORS:
        x = M.from_decimal(val.lstrip("-"), M._F64)
        got = js_number(M.bits(-x if val.startswith("-") else x))
        check(got == want, f"Number::toString({val}) = {got!r}, want {want!r}")
    for bits, want in ((0x7FF0000000000000, "Infinity"), (0xFFF0000000000000, "-Infinity"),
                       (0x7FF8000000000000, "NaN")):
        check(js_number(bits) == want and js_json_number(bits) == "null", f"js_number({bits:#x})")
    # secureyeoman's form: the JS text of each binary32 widened (P4-01's JS spellings).
    for val, want in (("0.1", "0.10000000149011612"), ("1e20", "100000002004087730000"),
                      ("1e17", "99999998430674940"), ("1e-7", "1.0000000116860974e-7"),
                      ("5e-6", "0.000004999999873689376"), ("1e-45", "1.401298464324817e-45"),
                      ("3.4028235e38", "3.4028234663852886e+38"), ("16777218", "16777218"), ("300", "300"),
                      ("-5", "-5"), ("1", "1"), ("0.5", "0.5")):
        x = M.from_decimal(val.lstrip("-"), M._F32)
        b32 = M.f32_bits(x) | (0x80000000 if val.startswith("-") else 0)
        got = js_json_number(widen(b32))
        check(got == want, f"the JS text of the widened binary32 {val}: {got!r}, want {want!r}")
    check(js_json_number(widen(0x80000000)) == "0", "JS writes −0 as 0")

    # 3. Digits against text_ref's dragon, and every text read back with MPFR.
    rng = _Rng(0x4A534F4E5F524546)
    values = _layout_boundaries()
    for _ in range(12000):
        b = rng.next() & 0x7FFFFFFF
        if b < 0x7F800000:
            values.append((32, b | (0x80000000 if rng.next() & 1 else 0)))
    for _ in range(12000):
        b = rng.next() & 0x7FFFFFFFFFFFFFFF
        if b < 0x7FF0000000000000:
            values.append((64, b))
    values += [(32, 0x39800000), (32, 0x15AE43FD), (32, 1), (32, 0x7F7FFFFF), (32, 0x00800000), (32, 0x007FFFFF),
               (64, 1), (64, 0x000FFFFFFFFFFFFF), (64, 0x0010000000000000), (64, 0x7FEFFFFFFFFFFFFF)]
    ties = {32: 0, 64: 0}
    for width, bits in values:
        neg, kind, _, _ = decode(bits, width)
        if kind != "finite":
            continue
        x = _f(widen(bits)) if width == 32 else _f(bits)
        neg, digits, k, tie = shortest(bits, width)
        dneg, ddigits, dk = _digits_of_display(text_ref.display(x, width))
        ours, theirs = _dec_value(digits, k), _dec_value(ddigits, dk)
        e = min(ours[1], theirs[1])
        diff = theirs[0] * 10 ** (theirs[1] - e) - ours[0] * 10 ** (ours[1] - e)
        if tie == "down":
            ties[width] += 1
            # dragon breaks the tie up: one unit in its last place more, this model's digit the even one
            check(neg == dneg and int(digits[-1]) % 2 == 0 and diff == 10 ** (theirs[1] - e),
                  f"{width}-bit {bits:#x}: a tie, {digits}e{k} against dragon's {ddigits}e{dk}")
        else:
            check((neg, digits, k) == (dneg, ddigits, dk),
                  f"{width}-bit {bits:#x}: {digits}e{k} against dragon's {ddigits}e{dk}")
        text = f32_text(bits) if width == 32 else f64_text(bits)
        back = M.from_decimal(text.lstrip("-"), M._F32 if width == 32 else M._F64)
        check((M.f32_bits(back) if width == 32 else M.bits(back)) == bits & ~(1 << (width - 1)),
              f"{width}-bit {bits:#x}: {text} does not read back")
        wb = widen(bits) if width == 32 else bits
        jt = js_number(wb)
        check(M.bits(M.from_decimal(jt.lstrip("-"), M._F64)) == wb & ~(1 << 63), f"{bits:#x}: JS {jt} does not read "
              "back")
    check(ties[32] > 0 and ties[64] > 0, f"no tie met in the sample: {ties}")

    # 4. Strings: every scalar value, in blocks.
    for base in range(0, 0x110000, 0x1000):
        block = "".join(map(chr, [c for c in range(base, base + 0x1000) if not 0xD800 <= c <= 0xDFFF]))
        if not block:
            continue
        s = serde_string(block)
        check(s == js_string(block) == json.dumps(block, ensure_ascii=False), f"strings U+{base:04X}…: differ")
    check(serde_string("a\"\\/\b\f\n\r\t\x00\x1f\x7f\u2028é😀") ==
          '"a\\"\\\\/\\b\\f\\n\\r\\t\\u0000\\u001f\x7f\u2028é😀"', "serde_string's escapes")
    check(js_string("\ud800x\udfff") == '"\\ud800x\\udfff"', "js_string of lone surrogates")
    try:
        serde_string("\ud800")
        check(False, "serde_string took a lone surrogate")
    except ValueError:
        check(True, "")
    check(value_object([("joy", "1"), ("arousal", "2"), ("Zed", "3"), ("é", "4")]) ==
          '{"Zed":3,"arousal":2,"joy":1,"é":4}', "value_object's BTreeMap order")
    check(value_object([("joy", "1"), ("arousal", "2")], True) == '{"joy":1,"arousal":2}', "preserve_order")
    check(serde_struct([("b", "1"), ("a", "[]")]) == '{"b":1,"a":[]}', "serde_struct")

    # 5. The reader: serde_json's tests, the ADRs' texts, exact readings against MPFR, the sweep's misreads.
    for row in SERDE_PARSE:
        text, want = row[0], row[1]
        if want is not None:
            neg = want.startswith("-")
            wb = M.bits(M.from_decimal(want.lstrip("-"), M._F64)) | ((1 << 63) if neg else 0)
            got = serde_f64(text)
            check(got == wb, f"serde_json tests/test.rs:{row[2]}: {text[:40]} → {got:#x}, want {wb:#x}")
        else:
            try:
                serde_number(text)
                check(False, f"serde_json tests/test.rs:{row[3]}: {text[:40]} was read")
            except SerdeError as exc:
                check(exc.code == row[2], f"serde_json tests/test.rs:{row[3]}: {text[:40]}: {exc.code}, want {row[2]}")
    for text in SERDE_NEG_ZERO:
        check(serde_f64(text) == 0x8000000000000000 and serde_f32(text) == 0x80000000, f"{text}: not −0")
    check(serde_number("-0") == ("F64", 0x8000000000000000), "-0 is F64 −0.0 (de.rs:519–524)")
    check(serde_number("18446744073709551615") == ("U64", U64_MAX), "u64::MAX")
    check(serde_number("-9223372036854775808") == ("I64", I64_MIN), "i64::MIN")
    check(serde_f32("1152921573326323713") == 0x5D800001, "a u64 into an f32 rounds once")
    for text, width, old, near in ADR_TEXTS:
        nb = M.bits(M.from_decimal(text.lstrip("-"), M._F64))
        if width == 32:
            n32 = M.f32_bits(M.from_decimal(text.lstrip("-"), M._F32)) | (0x80000000 if text[0] == "-" else 0)
            check(serde_f32(text) == old and n32 == near, f"{text}: 2.1.0 {serde_f32(text):#x}, nearest {n32:#x}")
        elif near is None and old is None:
            check(serde_f64(text) != nb and abs(serde_f64(text) - nb) == 1, f"{text}: 2.1.0 not one ulp off")
        elif near is None:
            check(serde_f64(text) == old and M.from_decimal(text, M._F64) == float("inf"), f"{text}")
        else:
            check(serde_f64(text) == old and nb == near, f"{text}: 2.1.0 {serde_f64(text):#x}, nearest {nb:#x}")
    try:
        serde_f64("1.7976931348623158e308")
        check(False, "1.7976931348623158e308 was read")
    except SerdeError as exc:
        check(exc.code == "NumberOutOfRange" and M.bits(M.from_decimal("1.7976931348623158e308", M._F64)) ==
              0x7FEFFFFFFFFFFFFF, "1.7976931348623158e308")
    rng = _Rng(0x52454144455221)
    for _ in range(4000):
        nd = 1 + rng.next() % 15
        sig = str(10 ** (nd - 1) + rng.next() % (9 * 10 ** (nd - 1)))
        e = int(rng.next() % 45) - 22
        text = f"{sig}e{e}"
        check(serde_f64(text) == M.bits(M.from_decimal(text, M._F64)), f"{text}: an exact reading missed")
    for bits, old, plain in SWEEP_MISREADS:
        for sgn in (0, 0x80000000):
            text = f32_text(bits | sgn)
            nb = M.bits(M.from_decimal(text.lstrip("-"), M._F64))
            check(serde_f32(text) == old | sgn and narrow(nb) | sgn == plain | sgn,
                  f"{text}: 2.1.0 {serde_f32(text):#x}, narrowed nearest {narrow(nb):#x}")
    return checks


def _args(argv):
    if not argv or argv == ["--self-test"]:
        return "--self-test", None
    if argv[0] == "--xcheck" and len(argv) <= 2:
        return "--xcheck", argv[1] if len(argv) == 2 else str(ROOT.parent / "selah")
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
        print(f"json_ref: self-test FAILED: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    if mode == "--self-test":
        print(f"json_ref: self-test passes ({checks} checks)")
        return 0
    try:
        return xcheck(arg)
    except Refusal as exc:
        print(f"json_ref: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
