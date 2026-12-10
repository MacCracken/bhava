#!/usr/bin/env python3
"""Probe P4's reference (port plan §5 step 9): the lines scripts/probes/p4_json.cyr must print, line for line.

    python3 -I -B scripts/probes/p4_json.py            # the lines on stdout; exit 1, with the reason on stderr, when
                                                       # a check below fails or the probe's table is stale
    python3 -I -B scripts/probes/p4_json.py --table    # the probe's table block, for a reviewed regeneration
    python3 -I -B scripts/probes/p4_json.py --dump ID  # a hashed line's items (P4-03.01, P4-04.02, P4-05.07, …), as
                                                       # the probe's -D P4_DUMP build prints them, to diff by hand

P4 measures JSON at the pin (cyrius 6.7.18): bayan 1.11.1's tree parser (`bayan_json_v_parse_ctx`, the path
src/json.cyr will take at M1b), the stdlib's `f64_parse_n` behind it, bayan's printer and chrono.cyr's RFC 3339,
against the accurate answers: the binary64 and binary32 nearest a number's text (scripts/oracle/mpfr_ref.py's
`from_decimal`), serde_json 1.0.154's and JavaScript's text (scripts/oracle/json_ref.py) and chrono 0.4.45's
(scripts/oracle/rfc3339_ref.py). It builds no module: json.cyr, fmtf.cyr and time.cyr are M1b's. Python standard
library plus those three oracles (MPFR through ctypes). Nothing here runs Rust (ADR 008).

**What bayan does** is modelled here from lib/bayan.cyr 1.11.1's text, each rule with its line (`Bayan` below): the
grammar, every error message and its byte offset, INT against FLOAT (a token with `.`, `e` or `E` is a FLOAT), the
i64 range (`_jp_int_fits`), `-0` as INT 0 (`_jp_atoi`), duplicate keys compared decoded (`_jk_add`), surrogate escapes,
raw bytes copied, the 128-level cap, whitespace (SP, TAB, LF, CR) and trailing content. A FLOAT's value is
`f64_parse_n`'s (lib/math.cyr:1304–1396, through `bayan_f64_parse`, bayan.cyr:4804–4818): the nearest binary64 of the
token, except that its exponent accumulator stops taking digits once it reaches 100,000 (lib/math.cyr:1363–1366,
I/2026-11-17-f64-parse-drops-exponent-digits-past-six), which `f64_parse_model` applies before MPFR rounds. The
probe's lines show where bayan departs from the accurate value; this model says what bayan prints, so the lines hold
it on the three targets. chrono.cyr's `iso8601` and `iso8601_parse` (lib/chrono.cyr:370–505) are transcribed too
(`chrono_iso8601`, `chrono_parse`: truncating `/` and `%`, the year loops from 1970, the bytes `store8` keeps, the C
string's end at a NUL). One table is recorded rather than modelled, each row with its reason: bayan's printer's text
(GRISU2, P4-07), recorded at 6.7.18 on the three targets.

**The lines** (P4-NN.nn, tab-free, one write each in the probe):
- P4-01, number tokens, each parsed alone as a document:
  `P4-01.nn <token> = int <n> of_int 0x<b32> via_f64 0x<b32> | near …`, `… = float 0x<b64> narrow 0x<b32> | near …`
  or `… = refused "<message>" at <offset> | near …`; `near 0x<b64> 0x<b32> <s64> <s32>` gives MPFR's nearest binary64
  and binary32 of the token's decimal value and whether bayan's binary64 (an INT's by `f64_from`, as
  `bayan_json_v_float` coerces it) and the binary32 a reader takes (an INT through `_bhv_of_int`, a FLOAT narrowed
  once) are those (`- - - -` for a token that is no decimal text; `-` for a refused token's flags). `via_f64` is the
  INT's binary32 by `f64_from` then narrowing, the coercion an f32 reader must not take (1152921573326323713).
- P4-02, documents: `P4-02.nn <name> <input> = read <dump>` or `= refused "<message>" at <offset>`; a dump writes
  null, true, false, `int N`, `float 0x<b64>`, `str "<bytes>"`, `[…]`, `{"key":…}`.
- P4-03, binary32 values written by serde_json and by JavaScript (secureyeoman's form: widened, Number::toString),
  parsed by bayan and read as an f32 reader at the pin would (FLOAT narrowed, INT through `_bhv_of_int`): one line a
  family, `P4-03.nn <family> <n> values: serde 0x<hash> same <k> | js 0x<hash> same <k>`, then a line for each value a
  form does not read back, `P4-03.nn <family> 0x<b32> <form> "<text>" = <node> read 0x<b32> same 0`.
- P4-04, `f64_parse_n` at large through bayan: `P4-04.nn <family> <n> tokens: refused <r> f64 0x<hash> f32 0x<hash>
  mid <m>`, the hash of each token's text and binary64, the hash of the binary64 narrowed once, and the binary64s that
  are binary32 midpoints (where narrowing alone can miss the nearest binary32).
- P4-05, secureyeoman's five documents: `P4-05.nn <type> <set> <form> <len> bytes hash 0x<hash> leaves <n> same <s>`
  (or `refused "<message>" at <offset>`): the document's bytes, and for each leaf in declaration order its node and the
  value a reader takes, against the value it was written from.
- P4-06, chrono.cyr: `P4-06.nn iso8601 <secs> = "<text>" | rfc3339 "<text>" same <0|1>`, `P4-06.nn parse "<text>" =
  <secs> | rfc3339 <secs> s <nanos> ns|refused <kind> same <0|1>`, then the sweeps: `P4-06.nn write <family> <n>
  instants: chrono 0x<hash> rfc3339 0x<hash> differ <d>` and `P4-06.nn parse <family> <n> instants: chrono 0x<hash>
  wrong <w>`.
- P4-07, bayan's printer: `P4-07.nn 0x<b64> bayan "<text>" | serde "<text>" same <0|1>`.
A quoted text writes `"` and `\\` as `\\"` and `\\\\`, and every byte outside 0x20–0x7E as `\\xNN`; a token
longer than 64 bytes is written `"<first 16>..<last 16>" (<n> bytes)`. Every hash is probe P2's step
(scripts/probes/p2_midpoints.cyr): from FNV-1a's offset basis, each 64-bit word w makes m = (h ^ w) · 1099511628211
mod 2^64 and h = m ^ (m >> 32); a text folds its length, then each byte as a word.

**What the reference holds** (exit 1 if any fails): every serde_json and JavaScript text in the table is json_ref's;
MPFR's nearest binary32 of each is the value it was written from; each document's time reads back from rfc3339_ref's
text to itself; chrono_iso8601 equals rfc3339_ref's writer on every post-1970 sweep instant; each recorded Grisu2 text
reads back to its value; and the probe's table block (between its `table` markers) is exactly what `--table` writes.
The table is this file's output pasted into the probe; the probe prints every text through its hashes, so a table
that drifts from these models fails a line, and the block check names the cause first. The lines check the pin's
behaviour against the models, not the models against each other. The number texts of P4-03 and P4-05 are json_ref's on
both sides, so an error in json_ref's text that still reads back to its value passes here with the table re-pasted (its
f32 positional range made −6..=13, or its exact ties taken up, printed the same 220 lines on both sides); one that does
not fails the read-back check above for P4-03's values. json_ref is held to dragon, ECMA-262's examples and selah's
recorded rows by its own self-test and --xcheck, which fail both. Of json_ref's text only the document layout is built
twice, here by json_ref and in the probe by its own Cyrius code (`_bhv_p4_build`), whose hashes must agree;
rfc3339_ref's sweep texts are built twice too (the probe's `_bhv_p4_rfc`).
"""
import bisect
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "oracle"))
import json_ref as J  # noqa: E402
import mpfr_ref as M  # noqa: E402
import rfc3339_ref as R  # noqa: E402

PROBE = ROOT / "scripts" / "probes" / "p4_json.cyr"
TABLE_BEGIN = "# ── table: written by `python3 -I -B scripts/probes/p4_json.py --table`; never edited by hand ──"
TABLE_END = "# ── end of table ──"

M64 = (1 << 64) - 1
FNV_BASIS = 0xCBF29CE484222325
FNV_PRIME = 0x100000001B3


class Failed(Exception):
    """A check of the reference failed: the reason, for stderr."""


def fold(h, w):
    """Probe P2's hash step: m = (h ^ w) · FNV's prime mod 2^64, then h = m ^ (m >> 32)."""
    m = ((h ^ (w & M64)) * FNV_PRIME) & M64
    return m ^ (m >> 32)


def fold_bytes(h, bs):
    h = fold(h, len(bs))
    for b in bs:
        h = fold(h, b)
    return h


def esc(bs):
    """The probe's quoted text: bytes 0x20–0x7E as they are, `"` and `\\` escaped by a backslash, every other byte
    `\\xNN`."""
    return "".join('\\"' if b == 0x22 else "\\\\" if b == 0x5C else chr(b) if 0x20 <= b <= 0x7E else f"\\x{b:02x}"
                   for b in bs)


def shown(bs):
    """A token or input as a line shows it: quoted, or its ends and length past 64 bytes."""
    if len(bs) <= 64:
        return '"' + esc(bs) + '"'
    return f'"{esc(bs[:16])}..{esc(bs[-16:])}" ({len(bs)} bytes)'


def h16(w):
    return f"0x{w & M64:016x}"


def h8(w):
    return f"0x{w & 0xFFFFFFFF:08x}"


# ── bayan 1.11.1's tree parser (lib/bayan.cyr) ──

NULL, BOOL, INT, FLOAT, STR, ARR, OBJ = range(7)        # JTAG_* (bayan.cyr:5650–5656)
TAGS = ("null", "bool", "int", "float", "str", "arr", "obj")
MAX_DEPTH = 128                                          # _JP_MAX_DEPTH (bayan.cyr:6134)


class Refused(Exception):
    def __init__(self, msg, off):
        super().__init__(msg)
        self.msg, self.off = msg, off


def f64_parse_model(span):
    """`f64_parse_n` (lib/math.cyr:1304–1396) of a JSON number span: the nearest binary64 (MPFR), after the exponent's
    digits are taken as its loop takes them, `if (ev < 100000) { ev = ev * 10 + d; }` (:1363–1366)."""
    m = re.fullmatch(r"(-?[0-9]+(?:\.[0-9]+)?)(?:[eE]([+-]?)([0-9]+))?", span.decode("ascii"))
    if not m:
        raise Failed(f"f64_parse_model: {span[:40]!r} is no JSON number")
    mant, sign, ex = m.group(1), m.group(2) or "", m.group(3)
    if ex is not None:
        ev = 0
        for c in ex:
            if ev < 100000:
                ev = ev * 10 + (ord(c) - 48)
        mant = f"{mant}e{'-' if sign == '-' else ''}{ev}"
    return M.bits(M.from_decimal(mant, M._F64))


class Bayan:
    """bayan_json_v_parse_ctx (bayan.cyr:6669–6688) over a byte string: `parse()` gives a node or raises Refused with
    the message and offset the probe's `bayan_json_state_error` / `_pos` give. A node is (tag, value): null None, bool
    0/1, int n, float bits64, str bytes, arr [node], obj [(key bytes, node)]."""

    def __init__(self, data):
        self.b = bytes(data)
        self.n = len(self.b)
        self.pos = 0
        self.depth = 0

    def err(self, msg, pos):
        raise Refused(msg, pos)

    def skip_ws(self):                                   # _jp_skip_ws, :6157–6170
        while self.pos < self.n and self.b[self.pos] in (32, 9, 10, 13):
            self.pos += 1

    def parse(self):                                     # bayan_json_v_parse_ctx_a, :6669–6679
        v = self.value()
        self.skip_ws()
        if self.pos != self.n:
            self.err("trailing content after JSON value", self.pos)
        return v

    def value(self):                                     # _jp_parse_value_a, :6491–6550
        self.skip_ws()
        pos, b, n = self.pos, self.b, self.n
        if pos >= n:
            self.err("unexpected EOF", pos)
        c = b[pos]
        if c in (123, 91):
            if self.depth >= MAX_DEPTH:
                self.err("nesting too deep", pos)
            self.depth += 1
            v = self.obj() if c == 123 else self.arr()
            self.depth -= 1
            return v
        if c == 34:
            return (STR, self.string())
        for ch, rest, val, msg in ((116, b"rue", (BOOL, 1), "expected 'true'"),
                                   (102, b"alse", (BOOL, 0), "expected 'false'"),
                                   (110, b"ull", (NULL, None), "expected 'null'")):
            if c == ch:
                if pos + len(rest) < n and b[pos + 1:pos + 1 + len(rest)] == rest:
                    self.pos = pos + 1 + len(rest)
                    return val
                self.err(msg, pos)
        if c == 45 or 48 <= c <= 57:
            return self.number()
        self.err("unexpected character", pos)

    def number(self):                                    # _jp_scan_number :6355, _jp_parse_number_a :6405
        b, n = self.b, self.n
        start = pos = self.pos
        frac = False
        if pos < n and b[pos] == 45:
            pos += 1
        int_start = pos
        while pos < n and 48 <= b[pos] <= 57:
            pos += 1
        if pos == int_start:
            self.err("expected number", start)
        if pos - int_start > 1 and b[int_start] == 48:
            self.err("a number may not have a leading zero", start)
        int_end = pos
        if pos < n and b[pos] == 46:
            frac = True
            pos += 1
            fs = pos
            while pos < n and 48 <= b[pos] <= 57:
                pos += 1
            if pos == fs:
                self.err("expected digits after the decimal point", pos)
        if pos < n and b[pos] in (101, 69):
            frac = True
            pos += 1
            if pos < n and b[pos] in (43, 45):
                pos += 1
            es = pos
            while pos < n and 48 <= b[pos] <= 57:
                pos += 1
            if pos == es:
                self.err("expected digits in the exponent", pos)
        self.pos = pos
        if frac:
            return (FLOAT, f64_parse_model(b[start:pos]))
        digits = b[start:int_end].decode("ascii")
        v = int(digits)
        if not -(1 << 63) <= v <= (1 << 63) - 1:      # _jp_int_fits, :6446–6469
            self.err("integer is out of range for i64", start)
        return (INT, v)                                  # _jp_atoi: "-0" is 0

    def string(self):                                    # _jp_parse_string_a, :6218–6330
        b, n = self.b, self.n
        pos = self.pos
        if pos >= n:
            self.err("unexpected EOF in string", pos)
        if b[pos] != 34:
            self.err("expected string", pos)
        pos += 1
        scan = pos
        while scan < n:
            if b[scan] == 34:
                break
            if b[scan] == 92:
                scan += 1
            scan += 1
        if scan >= n:
            self.err("unterminated string", pos)
        out = bytearray()
        hexv = lambda c: c - 48 if 48 <= c <= 57 else c - 87 if 97 <= c <= 102 else c - 55 if 65 <= c <= 70 else -1
        while True:
            if pos >= n:
                self.err("unterminated string", pos)
            c = b[pos]
            if c == 34:
                self.pos = pos + 1
                return bytes(out)
            if c != 92:
                out.append(c)
                pos += 1
                continue
            pos += 1
            if pos >= n:
                self.err("unterminated escape", pos)
            e = b[pos]
            pos += 1
            simple = {34: 34, 92: 92, 47: 47, 98: 8, 102: 12, 110: 10, 114: 13, 116: 9}
            if e in simple:
                out.append(simple[e])
                continue
            if e != 117:
                self.err("unknown escape sequence", pos)
            if pos + 3 >= n:
                self.err("\\u needs 4 hex digits", pos)
            d = [hexv(x) for x in b[pos:pos + 4]]
            if min(d) < 0:
                self.err("\\u: bad hex digit", pos)
            pos += 4
            cp = (d[0] << 12) | (d[1] << 8) | (d[2] << 4) | d[3]
            if 0xD800 <= cp <= 0xDBFF:
                if pos + 5 >= n:
                    self.err("incomplete surrogate pair", pos)
                if b[pos] != 92 or b[pos + 1] != 117:
                    self.err("expected low surrogate after high", pos)
                pos += 2
                lo4 = [hexv(x) for x in b[pos:pos + 4]]
                if min(lo4) < 0:
                    self.err("low surrogate: bad hex", pos)
                pos += 4
                lo = (lo4[0] << 12) | (lo4[1] << 8) | (lo4[2] << 4) | lo4[3]
                if not 0xDC00 <= lo <= 0xDFFF:
                    self.err("invalid low surrogate", pos)
                cp = 0x10000 + ((cp - 0xD800) << 10) + (lo - 0xDC00)
            elif 0xDC00 <= cp <= 0xDFFF:
                self.err("unexpected low surrogate", pos)
            out += chr(cp).encode("utf-8", "surrogatepass")      # _jp_emit_utf8, :6196–6214

    def arr(self):                                       # _jp_parse_array_a, :6558–6585
        self.pos += 1
        items = []
        self.skip_ws()
        if self.pos < self.n and self.b[self.pos] == 93:
            self.pos += 1
            return (ARR, items)
        while True:
            items.append(self.value())
            self.skip_ws()
            if self.pos >= self.n:
                self.err("unterminated array", self.pos)
            c = self.b[self.pos]
            if c == 44:
                self.pos += 1
                self.skip_ws()
            elif c == 93:
                self.pos += 1
                return (ARR, items)
            else:
                self.err("expected ',' or ']'", self.pos)

    def obj(self):                                       # _jp_parse_object_a, :6593–6634
        self.pos += 1
        members, keys = [], set()
        self.skip_ws()
        if self.pos < self.n and self.b[self.pos] == 125:
            self.pos += 1
            return (OBJ, members)
        while True:
            self.skip_ws()
            kpos = self.pos
            k = self.string()
            if k in keys:                                # _jk_add: decoded bytes
                self.err("duplicate key", kpos)
            keys.add(k)
            self.skip_ws()
            if self.pos >= self.n:
                self.err("unterminated object", self.pos)
            if self.b[self.pos] != 58:
                self.err("expected ':' after key", self.pos)
            self.pos += 1
            self.skip_ws()
            members.append((k, self.value()))
            self.skip_ws()
            if self.pos >= self.n:
                self.err("unterminated object", self.pos)
            c = self.b[self.pos]
            if c == 44:
                self.pos += 1
            elif c == 125:
                self.pos += 1
                return (OBJ, members)
            else:
                self.err("expected ',' or '}'", self.pos)


def bayan_parse(data):
    """A node, or a Refused."""
    try:
        return Bayan(data).parse()
    except Refused as r:
        return r


def dump(node):
    tag, v = node
    if tag == NULL:
        return "null"
    if tag == BOOL:
        return "true" if v else "false"
    if tag == INT:
        return f"int {v}"
    if tag == FLOAT:
        return f"float {h16(v)}"
    if tag == STR:
        return f'str "{esc(v)}"'
    if tag == ARR:
        return "[" + ",".join(dump(x) for x in v) + "]"
    return "{" + ",".join(f'"{esc(k)}":{dump(x)}' for k, x in v) + "}"


def node_word(node):
    """(tag, word) a hash folds: INT's value, FLOAT's bits, else 0; a refusal is tag 7 and its offset."""
    if isinstance(node, Refused):
        return 7, node.off
    tag, v = node
    if tag in (INT, FLOAT):
        return tag, v
    return tag, 0


def read_f32(node):
    """The binary32 an f32 reader at the pin takes: a FLOAT narrowed once, an INT through `_bhv_of_int`; None else."""
    if isinstance(node, Refused):
        return None
    tag, v = node
    if tag == FLOAT:
        return J.narrow(v)
    if tag == INT:
        return J.of_int(v)
    return None


def read_f64(node):
    """An f64 reader's binary64: a FLOAT's bits, an INT by `f64_from`; None else."""
    if isinstance(node, Refused):
        return None
    tag, v = node
    if tag == FLOAT:
        return v
    if tag == INT:
        return J.f64_of_int(v)
    return None


def node_text(node):
    if isinstance(node, Refused):
        return f'refused "{esc(node.msg.encode())}" at {node.off}'
    tag, v = node
    if tag == INT:
        return f"int {v}"
    if tag == FLOAT:
        return f"float {h16(v)}"
    return TAGS[tag]


# ── chrono.cyr (lib/chrono.cyr), transcribed ──

MDAYS = (31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)


def tdiv(a, b):
    q = abs(a) // abs(b)
    return q if (a >= 0) == (b > 0) else -q


def tmod(a, b):
    return a - b * tdiv(a, b)


def is_leap_year(y):                                     # :370–375
    if tmod(y, 4) != 0:
        return 0
    if tmod(y, 100) != 0:
        return 1
    return 1 if tmod(y, 400) == 0 else 0


# _YEAR_START[i]: the days from 1970-01-01 to the first day of year 1970 + i, each year's length by is_leap_year: the
# sums chrono.cyr's two year loops take one year at a time (bisected here, which ends where each loop ends).
_YEAR_START = [0]
for _y in range(1970, 12001):
    _YEAR_START.append(_YEAR_START[-1] + 365 + is_leap_year(_y))


def chrono_iso8601(epoch):
    """`iso8601(epoch)` (:442–461) over `_epoch_to_date_into` (:381–412): Cyrius's truncating `/` and `%`; the year
    loop from 1970, which subtracts each year's length while the days left are at least that long (so a negative day
    count stays in 1970); and the bytes `store8` keeps (`_chrono_w2`, `_chrono_w4`, :420–437), up to the first NUL, as
    a caller reading the C string sees it."""
    days, rem = tdiv(epoch, 86400), tmod(epoch, 86400)
    hour = tdiv(rem, 3600)
    rem = tmod(rem, 3600)
    mi, sec = tdiv(rem, 60), tmod(rem, 60)
    y = 1970
    if days >= _YEAR_START[-1]:
        raise Failed(f"chrono_iso8601: {epoch} is past the model's table")
    if days >= 365:
        i = bisect.bisect_right(_YEAR_START, days) - 1
        y, days = 1970 + i, days - _YEAR_START[i]
    m = 0
    while m < 12:
        md = 29 if m == 1 and is_leap_year(y) else MDAYS[m]
        if days < md:
            break
        days -= md
        m += 1
    w2 = lambda v: bytes([(48 + tdiv(v, 10)) & 0xFF, (48 + tmod(v, 10)) & 0xFF])
    w4 = lambda v: bytes([(48 + tdiv(v, 1000)) & 0xFF, (48 + tmod(tdiv(v, 100), 10)) & 0xFF,
                          (48 + tmod(tdiv(v, 10), 10)) & 0xFF, (48 + tmod(v, 10)) & 0xFF])
    text = w4(y) + b"-" + w2(m + 1) + b"-" + w2(days + 1) + b"T" + w2(hour) + b":" + w2(mi) + b":" + w2(sec) + b"Z"
    return text.split(b"\0")[0]          # a C string: a NUL byte (`48 + v / 10` at 0 mod 256) ends it


def chrono_parse(text):
    """`iso8601_parse(s)` (:470–505): -1 for a text under 19 bytes or a field out of its range, else the seconds its
    year loop (from 1970 up to the year, so none for a year before 1971) and month table give; the bytes at fixed
    offsets, less 48."""
    s = text.split(b"\0")[0]
    if len(s) < 19:
        return -1
    d = lambda i: s[i] - 48
    yr = d(0) * 1000 + d(1) * 100 + d(2) * 10 + d(3)
    mo, dy = d(5) * 10 + d(6), d(8) * 10 + d(9)
    hr, mn, sc = d(11) * 10 + d(12), d(14) * 10 + d(15), d(17) * 10 + d(18)
    if mo < 1 or mo > 12 or dy < 1 or hr > 23 or mn > 59 or sc > 59:
        return -1
    if yr - 1970 >= len(_YEAR_START):
        raise Failed(f"chrono_parse: year {yr} is past the model's table")
    days = _YEAR_START[yr - 1970] if yr > 1970 else 0
    for m in range(1, mo):
        days += MDAYS[m - 1] + (1 if m == 2 and is_leap_year(yr) else 0)
    days += dy - 1
    return days * 86400 + hr * 3600 + mn * 60 + sc


def rfc_text(secs):
    """rfc3339_ref's text of a whole second (the probe's `_bhv_p4_rfc` writes the same for years 1–9999)."""
    return R.write(secs, 0).encode()


# ── P4-01: number tokens ──

BIG_1E299 = b"0." + b"0" * 999700 + b"1e1000000"         # I/2026-11-17's two tokens: exactly 1e299 and 1e-300
BIG_1EM300 = b"1" + b"0" * 999700 + b"e-1000000"

TOKENS = [
    "-0", "-0.0", "0", "1", "1.0", "9223372036854775807", "9223372036854775808", "-9223372036854775808",
    "-9223372036854775809", "1e400", "-1e400", "1e-400", "1.7976931348623157e308", "1.7976931348623158e308",
    "1.7976931348623159e308", "2.2250738585072011e-308", "2.4703282292062327e-324", "2.4703282292062328e-324",
    "5e-324", "1.0000000596046448", "3.4028235677973366e38", "1152921573326323713", "7.038531e-26",
    "-7.038531e-26", "300", "-5", "99999998430674940", "9007199254740993", "100000002004087730000",
    "0.000004999999873689376", "1.0000000116860974e-7", "1e20", "1E+20", "1e-07", "1E-7", "0.1e1", "01", "+1",
    ".5", "1.", "-", "1e", "1e+", "NaN", "nan", "Infinity", "0x10", "BIG1", "BIG2",
]


def token_bytes(t):
    return {"BIG1": BIG_1E299, "BIG2": BIG_1EM300}.get(t, t.encode() if isinstance(t, str) else t)


def near_of(tb):
    """MPFR's nearest binary64 and binary32 of a decimal text, or None."""
    t = tb.decode("ascii")
    if not M._DECIMAL.fullmatch(t):
        return None
    n64 = M.bits(M.from_decimal(t, M._F64))
    x32 = M.from_decimal(t, M._F32)
    n32 = 0x7F800000 if x32 == float("inf") else 0xFF800000 if x32 == float("-inf") else M.f32_bits(x32)
    return n64, n32


def p401():
    out = []
    for i, t in enumerate(TOKENS, 1):
        tb = token_bytes(t)
        node = bayan_parse(tb)
        near = near_of(tb)
        b64 = b32 = None
        if isinstance(node, Refused):
            v = f'refused "{esc(node.msg.encode())}" at {node.off}'
        elif node[0] == INT:
            n = node[1]
            b64, b32 = J.f64_of_int(n), J.of_int(n)
            v = f"int {n} of_int {h8(b32)} via_f64 {h8(J.narrow(J.f64_of_int(n)))}"
        else:
            b64, b32 = node[1], J.narrow(node[1])
            v = f"float {h16(b64)} narrow {h8(b32)}"
        if near is None:
            nr = "- - - -"
        elif b64 is None:
            nr = f"{h16(near[0])} {h8(near[1])} - -"
        else:
            nr = f"{h16(near[0])} {h8(near[1])} {int(b64 == near[0])} {int(b32 == near[1])}"
        out.append(f"P4-01.{i:02d} {shown(tb)} = {v} | near {nr}")
    return out


# ── P4-02: structure ──

def _nest(n, obj):
    return (b'{"a":' * n + b"1" + b"}" * n) if obj else (b"[" * n + b"]" * n)


CASES = [
    ("dup-top", b'{"a":1,"a":2}'), ("dup-nested", b'{"x":{"a":1,"a":2}}'),
    ("dup-decoded", b'{"a":1,"\\u0061":2}'), ("dup-unread", b'{"id":"x","extra":{"k":1,"k":2}}'),
    ("same-key-apart", b'[{"a":1},{"a":2}]'), ("lone-high-end", b'"\\ud800"'),
    ("lone-high-text", b'"\\ud800abcdef"'), ("high-then-not-low", b'"\\ud800\\u0041"'),
    ("lone-low", b'"\\udc00"'), ("pair", b'"\\ud83d\\ude00"'), ("nul-key", b'{"\\u0000":1}'),
    ("nul-value", b'"a\\u0000b"'), ("raw-01", b'"a\x01b"'), ("raw-tab", b'"a\tb"'), ("raw-lf", b'"a\nb"'),
    ("raw-del", b'"a\x7fb"'), ("utf8-fffe", b'"\xff\xfe"'), ("utf8-overlong", b'"\xc0\xaf"'),
    ("utf8-surrogate", b'"\xed\xa0\x80"'), ("utf8-past-10ffff", b'"\xf4\x90\x80\x80"'),
    ("utf8-truncated", b'"\xe2\x82"'), ("short-escapes", b'"\\"\\\\\\/\\b\\f\\n\\r\\t"'),
    ("e-acute", b'"\xc3\xa9"'), ("bad-escape", b'"\\x"'), ("bad-hex", b'"\\u12g4"'),
    ("short-hex", b'"\\u12"'), ("ws", b" \t\n\r1\r\n\t "), ("ws-ff", b"\x0c1"), ("ws-vt", b"\x0b1"),
    ("ws-nbsp", b"\xc2\xa01"), ("bom", b"\xef\xbb\xbf1"), ("trailing", b"1 x"), ("empty", b""),
    ("blank", b"   "), ("array-comma", b"[1,]"), ("object-comma", b'{"a":1,}'), ("array-space", b"[1 2]"),
    ("no-colon", b'{"a" 1}'), ("number-key", b"{1:2}"), ("tru", b"tru"), ("nul", b"nul"),
    ("empties", b'{"a":[],"b":{}}'), ("unterminated-string", b'"abc'), ("unterminated-array", b"[1"),
    ("lone-backslash", b'"\\'), ("low-bad-hex", b'"\\ud800\\u00g0"'), ("key-eof", b'{"a":1,'),
    ("colon-eof", b'{"a"'), ("value-eof", b'{"a":'), ("literals", b"[true,false,null]"), ("fals", b"[fals]"),
    ("depth-128-arrays", _nest(128, False)), ("depth-129-arrays", _nest(129, False)),
    ("depth-128-objects", _nest(128, True)), ("depth-129-objects", _nest(129, True)),
]


def p402():
    out = []
    for i, (name, data) in enumerate(CASES, 1):
        node = bayan_parse(data)
        if isinstance(node, Refused):
            v = f'refused "{esc(node.msg.encode())}" at {node.off}'
        else:
            v = "read " + dump(node)
        out.append(f"P4-02.{i:02d} {name} {shown(data)} = {v}")
    return out


# ── P4-03: binary32 values, serde_json's and JavaScript's text ──

def f32b(text):
    x = M.from_decimal(text.lstrip("-"), M._F32)
    return M.f32_bits(x) | (0x80000000 if text.startswith("-") else 0)


def _neighbours(text):
    b = f32b(text)
    return [b - 1, b, b + 1]


def _ties():
    """The 16 binary32 values among selah's recorded serde_json rows (tests/golden/fmtf.tsv, `f32::to_json`) whose
    shortest digits are an exact tie, 11 taken down to the even digit (where Rust's `{}` takes the upper) and 5 up;
    checks() re-derives each with json_ref's `shortest`."""
    return [0x39800000, 0x49800002, 0x4A000001, 0x4A7FFFFF, 0xC9FB2FEA, 0x4A063AE7, 0x49DBD63E, 0x4A7A0845,
            0xCA0EBD25, 0xCA141D1D, 0xC9F1620A, 0xCA2F51AD, 0xCA6E66F1, 0x49F23B36, 0x49D715F6, 0xC8C04214]


def _decades():
    rng = J._Rng(0x50345F4445434144)
    out = []
    for d in range(-45, 39):
        u = 1 + (rng.next() >> 11) / float(1 << 53) * 8.999
        x = M.from_decimal(f"{u!r}e{d}", M._F32)
        if 0 < x < float("inf"):
            out.append(M.f32_bits(x))
    return out


FAMILIES = [
    ("edges", [0x00000000, 0x80000000, 0x00000001, 0x80000001, 0x007FFFFF, 0x00800000, 0x00800001, 0x7F7FFFFF,
               0xFF7FFFFF, 0x3F800000, 0xBF800000, 0x3F7FFFFF, 0x3F800001]),
    ("constants", [f32b(t) for t in ("0.02", "0.05", "0.6", "0.9", "0.03", "60", "15", "0.01", "0.4", "0.3", "0.1",
                                     "0.7", "1", "0.5", "0.2", "300", "-2", "-1", "2", "14", "-14", "0.25", "0.75",
                                     "0.8", "0.85", "0.95", "0.15", "0.35", "-0.5", "0.0001")]),
    ("serde-layout", [b for t in ("1e-7", "1e-6", "1e-5", "1e12", "1e13") for b in _neighbours(t)]),
    ("js-layout", [b for t in ("1e-7", "1e-6", "1e20", "1e21", "1e22") for b in _neighbours(t)]),
    ("ties", None),                                      # filled by _ties(), checked
    ("integers", [0x4B800000, 0x4B800001, 0x5A000000, 0x5EFFFFFF, 0x5F000000, f32b("1e17"), f32b("1e19"),
                  f32b("9e20"), f32b("123456789"), f32b("-1e20"), f32b("-300")]),
    ("decades", None),
    ("midpoint", [0x15AE43FD, 0x95AE43FD]),
]


def families():
    fams = []
    for name, vals in FAMILIES:
        if name == "ties":
            vals = _ties()
        elif name == "decades":
            vals = _decades()
        fams.append((name, vals))
    return fams


def js_text32(bits):
    return J.js_json_number(J.widen(bits)).encode()


def serde_text32(bits):
    return J.f32_text(bits).encode()


def item32(bits, text):
    """(fold words, node, reader, same) of one text of a binary32 value through bayan."""
    node = bayan_parse(text)
    tag, word = node_word(node)
    rd = read_f32(node)
    same = rd == bits
    return node, tag, word, rd, same


def p403(dump_id=None):
    out = []
    i = 0
    for name, vals in families():
        hs = {"serde": FNV_BASIS, "js": FNV_BASIS}
        nsame = {"serde": 0, "js": 0}
        exc = []
        dumps = []
        for bits in vals:
            parts = []
            for form, text in (("serde", serde_text32(bits)), ("js", js_text32(bits))):
                node, tag, word, rd, same = item32(bits, text)
                h = fold(hs[form], bits)
                h = fold_bytes(h, text)
                h = fold(h, tag)
                h = fold(h, word)
                h = fold(fold(h, M64 if rd is None else rd), int(same))
                hs[form] = h
                nsame[form] += same
                parts.append(f'{form} "{esc(text)}" {TAGS[tag] if tag < 7 else "refused"} {h16(word)} '
                             f'{"-" if rd is None else h8(rd)}')
                if not same:
                    exc.append((bits, form, text, node, rd))
            dumps.append(f"{h8(bits)} " + " | ".join(parts))
        i += 1
        fid = f"P4-03.{i:02d}"
        out.append(f"{fid} {name} {len(vals)} values: serde {h16(hs['serde'])} same {nsame['serde']} | "
                   f"js {h16(hs['js'])} same {nsame['js']}")
        if dump_id == fid:
            return [f"D {fid} {d}" for d in dumps]
        for bits, form, text, node, rd in exc:
            i += 1
            out.append(f'P4-03.{i:02d} {name} {h8(bits)} {form} "{esc(text)}" = {node_text(node)} read '
                       f'{"-" if rd is None else h8(rd)} same 0')
    return out


# ── P4-04: f64_parse_n at large ──

def _digits(rng, nd):
    s = [chr(49 + (rng.next() >> 1) % 9)]
    for _ in range(nd - 1):
        s.append(chr(48 + (rng.next() >> 1) % 10))
    return "".join(s)


def tokens04():
    """The three families, from one splitmix64 stream seeded as the probe's `_bhv_p4_rng`: A, 4,096 integers of 1–19
    digits × 10^e, e in −345 … 310; B, 4,096 significands of 20–40 digits with a point inside, × 10^e, e in
    −300 … 290; C, 4,096 of 1–17 digits whose value's exponent is in −345 … −300 or 295 … 310."""
    rng = J._Rng(0x5034_4A53_4F4E_3034)
    fams = []
    a = []
    for _ in range(4096):
        nd = 1 + (rng.next() >> 1) % 19
        d = _digits(rng, nd)
        e = -345 + (rng.next() >> 1) % 656
        a.append(f"{d}e{e}")
    b = []
    for _ in range(4096):
        nd = 20 + (rng.next() >> 1) % 21
        d = _digits(rng, nd)
        p = 1 + (rng.next() >> 1) % (nd - 1)
        e = -300 + (rng.next() >> 1) % 591
        b.append(f"{d[:p]}.{d[p:]}e{e}")
    c = []
    for _ in range(4096):
        nd = 1 + (rng.next() >> 1) % 17
        d = _digits(rng, nd)
        if (rng.next() >> 1) % 2 == 0:
            t = -345 + (rng.next() >> 1) % 46
        else:
            t = 295 + (rng.next() >> 1) % 16
        c.append(f"{d}e{t - (nd - 1)}")
    fams = [("A", a), ("B", b), ("C", c)]
    return fams


def is_mid32(bits64):
    """Whether a binary64 is exactly a binary32 midpoint (crf32's `_bhv_f32_is_mid`, from the definition)."""
    neg, kind, c, q = J.decode(bits64, 64)
    if kind != "finite":
        return False
    e = c.bit_length() - 1 + q
    if e >= 128 or e < -150:
        return False
    qe = max(e - 23, -149)
    if q > qe - 1:
        return False
    sh = qe - q
    return c & ((1 << sh) - 1) == 1 << (sh - 1)


def p404(dump_id=None):
    out = []
    for i, (name, toks) in enumerate(tokens04(), 1):
        h64 = h32 = FNV_BASIS
        refused = mid = 0
        dumps = []
        for t in toks:
            tb = t.encode()
            node = bayan_parse(tb)
            tag, word = node_word(node)
            h64 = fold(fold(fold_bytes(h64, tb), tag), word)
            if isinstance(node, Refused) or tag != FLOAT:
                refused += isinstance(node, Refused)
                h32 = fold(h32, M64)
                dumps.append(f'"{t}" {TAGS[tag] if tag < 7 else "refused"} {h16(word)} -')
                continue
            n32 = J.narrow(word)
            h32 = fold(h32, n32)
            mid += is_mid32(word)
            dumps.append(f'"{t}" float {h16(word)} {h8(n32)}')
        fid = f"P4-04.{i:02d}"
        if dump_id == fid:
            return [f"D {fid} {d}" for d in dumps]
        out.append(f"{fid} {name} {len(toks)} tokens: refused {refused} f64 {h16(h64)} f32 {h16(h32)} mid {mid}")
    return out


# ── P4-05: secureyeoman's five documents ──

# The shapes, hand-read from rust-old/src (bhava 2.1.0; the same fields and variants at bhava 2.0.0, which
# secureyeoman's bridge pinned): a field's name and kind, in declaration order.
MOOD = ["joy", "arousal", "dominance", "trust", "interest", "frustration"]      # mood/types.rs:53–60
EMOTIONS = MOOD                                                                  # Emotion's variants, capitalized
SCHEMA = {
    # mood/types.rs:267–279 (ActiveCause :246–251)
    "EmotionalState": [("mood", "mood"), ("baseline", "mood"), ("decay_half_life_secs", "f64"),
                       ("last_updated", "time"), ("active_causes", "causes")],
    # stress.rs:15–26 (Normalized01, types.rs:31, transparent)
    "StressState": [(n, "f32") for n in ("load", "recovery_rate", "accumulation_rate", "threshold_fatigue",
                                         "threshold_burnout")],
    # energy.rs:22–41
    "EnergyState": [(n, "f32") for n in ("energy", "fitness", "fatigue", "recovery_rate", "drain_rate",
                                         "fitness_tau", "fatigue_tau", "fitness_gain", "fatigue_gain")],
    # flow.rs:52–81 (FlowPhase :24–33)
    "FlowState": [("phase", "enum"), ("accumulator", "f32"), ("flow_duration", "u32")] +
                 [(n, "f32") for n in ("interest_threshold", "frustration_ceiling", "arousal_floor",
                                       "arousal_ceiling", "dominance_floor", "energy_threshold",
                                       "alertness_threshold", "build_rate", "entry_threshold")],
    # circadian.rs:87–99 (Chronotype :32–43)
    "CircadianRhythm": [("chronotype", "enum"), ("primary_amplitude", "f32"), ("secondary_amplitude", "f32"),
                        ("utc_offset_hours", "f32")],
}
TYPE_ORDER = ["EmotionalState", "StressState", "EnergyState", "FlowState", "CircadianRhythm"]
FORMS = ["serde", "js-sorted", "js-declared"]
SETS = ["fresh", "ticked", "edge"]
EDGE_ID = "q\"b\\n\nz\x00\x1f\x7f é \u2028 😀"
F32_MAX = 0x7F7FFFFF
POS_INF64 = 0x7FF0000000000000


def _f32v(text):
    return ("f32", f32b(text))


def value_sets():
    """{(type, set): {field: value}}: fresh is each type's Default (EmotionalState's `new`, its clock read fixed);
    ticked holds seeded values inside each field's range; edge holds −0, the smallest subnormal, 1e-7, 5e-6, 0.1,
    f32::MAX, u32::MAX, an id with every escape kind and the bytes written raw (DEL, é, U+2028, a 4-byte character),
    an empty id, a time before 1970 and a half-life of +∞ (`null`)."""
    rng = J._Rng(0x5034_5345_5453_3035)

    def unit(lo, hi):
        u = (rng.next() >> 11) / float(1 << 53)
        return ("f32", J.narrow(M.bits(lo + (hi - lo) * u)))

    sets = {}
    zero = ("f32", 0)
    sets[("EmotionalState", "fresh")] = {
        "mood": {k: zero for k in MOOD}, "baseline": {k: zero for k in MOOD},
        "decay_half_life_secs": ("f64", M.bits(300.0)), "last_updated": ("time", (1775053425, 123456789)),
        "active_causes": []}
    sets[("EmotionalState", "ticked")] = {
        "mood": {k: unit(-1, 1) for k in MOOD}, "baseline": {k: unit(-0.5, 0.5) for k in MOOD},
        "decay_half_life_secs": ("f64", M.bits(1800.0)), "last_updated": ("time", (1775053487, 500000000)),
        "active_causes": [("threat_active", ["Frustration", "Arousal"]), ("deadline_pressure", ["Interest"])]}
    sets[("EmotionalState", "edge")] = {
        "mood": {"joy": ("f32", 0x80000000), "arousal": ("f32", 1), "dominance": _f32v("1e-7"),
                 "trust": _f32v("5e-6"), "interest": _f32v("0.1"), "frustration": _f32v("-1")},
        "baseline": {"joy": _f32v("0.3"), "arousal": _f32v("-0.3"), "dominance": ("f32", 0x007FFFFF),
                     "trust": _f32v("1"), "interest": _f32v("-0.0001"), "frustration": _f32v("0.999")},
        "decay_half_life_secs": ("f64", POS_INF64), "last_updated": ("time", (-14182940, 0)),
        "active_causes": [(EDGE_ID, ["Joy", "Trust", "Dominance"]), ("", [])]}
    defaults = {
        "StressState": ["0", "0.02", "0.05", "0.6", "0.9"],
        "EnergyState": ["1", "0", "0", "0.03", "0.02", "60", "15", "0.01", "0.03"],
        "FlowState": [None, "0", None, "0.4", "0.3", "0.1", "0.7", "0.1", "0.3", "0.3", "0.05", "1"],
        "CircadianRhythm": [None, "0.3", "0.1", "0"],
    }
    for t in TYPE_ORDER[1:]:
        fields = SCHEMA[t]
        fresh, ticked, edge = {}, {}, {}
        edge_cycle = [("f32", 0x80000000), ("f32", 1), _f32v("1e-7"), _f32v("5e-6"), _f32v("0.1"), ("f32", F32_MAX)]
        ec = 0
        for (name, kind), dv in zip(fields, defaults[t]):
            if kind == "f32":
                fresh[name] = _f32v(dv)
                ticked[name] = unit(0, 1) if name not in ("fitness_tau", "fatigue_tau", "utc_offset_hours") else \
                    unit(-14, 14) if name == "utc_offset_hours" else unit(5, 90)
                edge[name] = edge_cycle[ec % len(edge_cycle)]
                ec += 1
            elif kind == "u32":
                fresh[name], ticked[name], edge[name] = ("u32", 0), ("u32", 37), ("u32", 4294967295)
            else:
                variants = {"phase": ("Inactive", "Active", "Disrupted"),
                            "chronotype": ("Neutral", "NightOwl", "EarlyBird")}[name]
                fresh[name], ticked[name], edge[name] = (("enum", v) for v in variants)
        sets[(t, "fresh")], sets[(t, "ticked")], sets[(t, "edge")] = fresh, ticked, edge
    return sets


def leaf_text(val, form):
    """A leaf's JSON text in a form."""
    kind, v = val
    js = form != "serde"
    if kind == "f32":
        return js_text32(v).decode() if js else J.f32_text(v)
    if kind == "f64":
        return J.js_json_number(v) if js else J.f64_text(v)
    if kind == "u32":
        return str(v)
    if kind == "enum":
        return (J.js_string if js else J.serde_string)(v)
    if kind == "time":
        return (J.js_string if js else J.serde_string)(R.write(*v))
    raise Failed(f"leaf_text: {kind}")


def build_doc(t, vals, form):
    """The document's text: serde_struct in declaration order (serde), or a Value object sorted by name (js-sorted)
    or in declaration order (js-declared, preserve_order), at every level."""
    js = form != "serde"

    def obj(members):
        if form == "serde":
            return J.serde_struct(members)
        return J.value_object(members, preserve_order=form == "js-declared")

    def strtext(s):
        return (J.js_string if js else J.serde_string)(s)

    members = []
    for name, kind in SCHEMA[t]:
        v = vals[name]
        if kind == "mood":
            members.append((name, obj([(k, leaf_text(v[k], form)) for k in MOOD])))
        elif kind == "causes":
            items = [obj([("id", strtext(cid)), ("emotions", "[" + ",".join(strtext(e) for e in ems) + "]")])
                     for cid, ems in v]
            members.append((name, "[" + ",".join(items) + "]"))
        else:
            members.append((name, leaf_text(v, form)))
    return obj(members).encode("utf-8")


def leaves(t, vals):
    """[(kind, source)] in declaration order, flattened: a mood's six f32s, each cause's id then its emotions."""
    out = []
    for name, kind in SCHEMA[t]:
        v = vals[name]
        if kind == "mood":
            out += [("f32", v[k][1]) for k in MOOD]
        elif kind == "causes":
            for cid, ems in v:
                out.append(("str", cid.encode("utf-8")))
                out += [("str", e.encode()) for e in ems]
        elif kind == "time":
            out.append(("str", R.write(*v[1]).encode()))
        elif kind == "enum":
            out.append(("str", v[1].encode()))
        else:
            out.append((v[0], v[1]))
    return out


def leaf_nodes(t, vals, node):
    """The nodes the probe's walk finds, by name, in leaves()'s order (None where a member is absent)."""
    def member(o, k):
        if o is None or o[0] != OBJ:
            return None
        for kk, x in o[1]:
            if kk == k.encode():
                return x
        return None

    out = []
    for name, kind in SCHEMA[t]:
        m = member(node, name)
        v = vals[name]
        if kind == "mood":
            out += [member(m, k) for k in MOOD]
        elif kind == "causes":
            for ci, (cid, ems) in enumerate(v):
                el = m[1][ci] if m is not None and m[0] == ARR and ci < len(m[1]) else None
                out.append(member(el, "id"))
                arr = member(el, "emotions")
                out += [arr[1][j] if arr is not None and arr[0] == ARR and j < len(arr[1]) else None
                        for j in range(len(ems))]
        else:
            out.append(m)
    return out


def leaf_fold(h, i, kind, src, node):
    """Fold one leaf: index, tag, node word or string bytes, the reader's value and whether it is the source."""
    if node is None:
        tag, word = 7, 0
    else:
        tag, word = node[0], (node[1] if node[0] in (INT, FLOAT) else 0)
    h = fold(fold(h, i), tag)
    if kind == "str":
        got = node[1] if node is not None and node[0] == STR else None
        h = fold_bytes(h, got if got is not None else b"")
        rd, same = 0, got == src
    else:
        h = fold(h, word)
        if kind == "f32":
            rd = read_f32(node) if node is not None else None
        elif kind == "f64":
            rd = read_f64(node) if node is not None else None
        else:
            rd = node[1] if node is not None and node[0] == INT else None
        same = rd == src
    h = fold(fold(h, M64 if rd is None else rd), int(same))
    return h, same, tag, word, rd


def documents():
    sets = value_sets()
    docs = []
    for t in TYPE_ORDER:
        for s in SETS:
            for f in FORMS:
                docs.append((t, s, f, sets[(t, s)], build_doc(t, sets[(t, s)], f)))
    return docs


def p405(dump_id=None):
    out = []
    for i, (t, s, f, vals, text) in enumerate(documents(), 1):
        fid = f"P4-05.{i:02d}"
        h = fold_bytes(FNV_BASIS, text)
        node = bayan_parse(text)
        dumps = [f'"{esc(text)}"']
        if isinstance(node, Refused):
            out.append(f'{fid} {t} {s} {f} {len(text)} bytes hash {h16(h)} refused "{esc(node.msg.encode())}" at '
                       f'{node.off}')
            if dump_id == fid:
                return [f"D {fid} {d}" for d in dumps]
            continue
        lv = leaves(t, vals)
        nodes = leaf_nodes(t, vals, node)
        nsame = 0
        for j, ((kind, src), nd) in enumerate(zip(lv, nodes)):
            h, same, tag, word, rd = leaf_fold(h, j, kind, src, nd)
            nsame += same
            dumps.append(f"leaf {j} {TAGS[tag] if tag < 7 else 'absent'} {h16(word)} "
                         f"{'-' if rd is None else h16(rd)} same {int(same)}")
        if dump_id == fid:
            return [f"D {fid} {d}" for d in dumps]
        out.append(f"{fid} {t} {s} {f} {len(text)} bytes hash {h16(h)} leaves {len(lv)} same {nsame}")
    return out


# ── P4-06: chrono.cyr ──

ISO_SECS = [0, 1775046896, -1, -86400, 253402300799, 253402300800, -62135596800, 9223372036]
PARSE_TEXTS = ["2026-04-01T12:34:56.789Z", "2026-04-01T12:34:56Z", "2026-04-01T12:34:56+01:00",
               "1969-12-31T23:59:59Z", "2016-12-31T23:59:60Z", "2026-02-31T00:00:00Z", "2026x04-01T12:34:56Z",
               "2026-04-01t12:34:56z", "+10000-01-01T00:00:00Z", "2026-04-01T12:34:56", "2026-04-01 12:34:56Z",
               "2026-04-01T14:23:45.123456789Z", "0001-01-01T00:00:00Z", "9999-12-31T23:59:59Z"]


def sweeps06():
    """The probe's sweep instants, from `_bhv_p4_rng` seeded as here: 20,000 in 1970–2099, 500 in 2100–9999 and 5,000
    in 0001–1969, whole seconds."""
    rng = J._Rng(0x5034_4348_524F_4E4F)
    post = [(rng.next() >> 1) % 4102444800 for _ in range(20000)]
    far = [4102444800 + (rng.next() >> 1) % (253402300800 - 4102444800) for _ in range(500)]
    pre = [-62135596800 + (rng.next() >> 1) % 62135596800 for _ in range(5000)]
    return [("1970-2099", post), ("2100-9999", far), ("0001-1969", pre)]


def p406(dump_id=None):
    out = []
    i = 0
    for secs in ISO_SECS:
        i += 1
        c, r = chrono_iso8601(secs), rfc_text(secs)
        out.append(f'P4-06.{i:02d} iso8601 {secs} = "{esc(c)}" | rfc3339 "{esc(r)}" same {int(c == r)}')
    for text in PARSE_TEXTS:
        i += 1
        c = chrono_parse(text.encode())
        r = R.read(text)
        if isinstance(r, R.ParseError):
            rt, same = f"refused {r.kind}", c == -1
        else:
            rt, same = f"{r[0]} s {r[1]} ns", c == r[0] and r[1] == 0
        out.append(f'P4-06.{i:02d} parse "{esc(text.encode())}" = {c} | rfc3339 {rt} same {int(same)}')
    for name, insts in sweeps06():
        i += 1
        hc = hr = FNV_BASIS
        differ = 0
        dumps = []
        for s in insts:
            c, r = chrono_iso8601(s), rfc_text(s)
            if name == "1970-2099" and c != r:
                raise Failed(f"chrono_iso8601({s}) = {c!r}, rfc3339_ref {r!r}: chrono.cyr is right after 1970")
            hc, hr = fold_bytes(hc, c), fold_bytes(hr, r)
            differ += c != r
            dumps.append(f'{s} "{esc(c)}" "{esc(r)}"')
        fid = f"P4-06.{i:02d}"
        if dump_id == fid:
            return [f"D {fid} {d}" for d in dumps]
        out.append(f"{fid} write {name} {len(insts)} instants: chrono {h16(hc)} rfc3339 {h16(hr)} differ {differ}")
        i += 1
        hp = FNV_BASIS
        wrong = 0
        dumps = []
        for s in insts:
            got = chrono_parse(rfc_text(s))
            hp = fold(hp, got)
            wrong += got != s
            dumps.append(f"{s} {got}")
        fid = f"P4-06.{i:02d}"
        if dump_id == fid:
            return [f"D {fid} {d}" for d in dumps]
        out.append(f"{fid} parse {name} {len(insts)} instants: chrono {h16(hp)} wrong {wrong}")
    return out


# ── P4-07: bayan's printer ──

# bayan_f64_to_json (bayan.cyr:4760–4781): Grisu2 (`_d_grisu2`), then rapidjson's Prettify (`_d_prettify`, :4722–4757):
# positional while the decimal point falls within 21 digits (`kk <= 21`) or after up to 5 leading zeros
# (`-6 < kk <= 0`), else `d[.ddd]e±k`. Recorded at 6.7.18 on x86_64 ELF, aarch64 and PE; each with why it is, or is
# not, serde_json's text.
GRISU2 = [
    (0x0000000000000000, "0.0", "zero"),
    (0x8000000000000000, "-0.0", "negative zero"),
    (0x3FB999999999999A, "0.1", "shortest"),
    (0x3FF0000000000000, "1.0", "an integer: `.0`"),
    (0x4072C00000000000, "300.0", "an integer: `.0`"),
    (0x7FF8000000000000, "null", "a NaN"),
    (0xFFF0000000000000, "null", "−∞"),
    (0x0000000000000001, "5e-324", "the smallest subnormal"),
    (0x444B1AE4D6E2EF50, "1e+21", "kk = 22: past 21 digits, the exponent form"),
    (0x4415AF1D78B58C40, "100000000000000000000.0", "kk = 21: positional, where serde_json writes 1e+20 (k > 15)"),
    (0x44B52D02C7E14AF6, "9.999999999999999e+22", "Grisu2 is not shortest here; serde_json writes 1e+23"),
    (0x4350000000000000, "18014398509481984.0", "2^54, positional to 21 digits; serde_json's exponent form"),
    (0x431FFFFFFFFFFFFF, "2251799813685247.7", "an exact tie of shortest digits taken down; serde_json's even 8"),
    (0x3EB0C6F7A0B5ED8D, "0.000001", "kk = -5: positional; serde_json writes 1e-6 (k < -5)"),
    (0x3E7AD7F29ABCAF48, "1e-7", "kk = -6: the exponent form, as serde_json's"),
    (0x3ED0000000000000, "0.000003814697265625", "2^-18, positional; serde_json writes 3.814697265625e-6"),
    (0x3ECFFFFFFFFFFFFF, "0.0000038146972656249996", "positional; serde_json writes 3.8146972656249996e-6"),
    (0x3FB99999A0000000, "0.10000000149011612", "binary32 0.1 widened: the same text"),
    (0x7FEFFFFFFFFFFFFF, "1.7976931348623157e+308", "f64::MAX"),
]


def p407():
    out = []
    for i, (bits, text, _) in enumerate(GRISU2, 1):
        s = J.f64_text(bits)
        out.append(f'P4-07.{i:02d} {h16(bits)} bayan "{esc(text.encode())}" | serde "{esc(s.encode())}" '
                   f'same {int(text == s)}')
    return out


# ── the table the probe carries ──

def lit(bs):
    """A Cyrius string literal of the bytes and its length: printable ASCII as it is but `"` and `\\`, which are
    escaped, every other byte `\\xNN`."""
    if isinstance(bs, str):
        bs = bs.encode("utf-8")
    body = "".join(chr(b) if 0x20 <= b <= 0x7E and b not in (0x22, 0x5C) else
                   ("\\\\" if b == 0x5C else '\\"' if b == 0x22 else f"\\x{b:02x}") for b in bs)
    return f'"{body}", {len(bs)}'


def cint(n):
    return f"0 - {-n}" if n < 0 else str(n)


def table():
    """The probe's table block: the tokens and their MPFR values, the structure cases, the binary32 values and their
    two texts, each document's leaves with their texts, chrono's expected answers, and serde_json's f64 text."""
    L = [TABLE_BEGIN, "", "# P4-01: each token, then MPFR's nearest binary64 and binary32 (has 0: no decimal text).",
         "fn _bhv_p4_tab01(): i64 {"]
    for t in TOKENS:
        if t in ("BIG1", "BIG2"):
            L.append(f"    _bhv_p4_tok_big({1 if t == 'BIG1' else 2});")
            continue
        near = near_of(t.encode())
        n64, n32, has = (near[0], near[1], 1) if near else (0, 0, 0)
        L.append(f"    _bhv_p4_tok({lit(t)}, {h16(n64)}, {h8(n32)}, {has});")
    L += ["    return 0;", "}", "", "# P4-02: each case's name and input.", "fn _bhv_p4_tab02(): i64 {"]
    for name, data in CASES:
        if name.startswith("depth-"):
            L.append(f"    _bhv_p4_case_nest({lit(name)}, {name.split('-')[1]}, {1 if 'objects' in name else 0});")
        else:
            L.append(f"    _bhv_p4_case({lit(name)}, {lit(data)});")
    L += ["    return 0;", "}", "", "# P4-03: each family, then each value's binary32 bits, serde_json's text and "
          "JavaScript's.", "fn _bhv_p4_tab03(): i64 {"]
    for name, vals in families():
        L.append(f"    _bhv_p4_fam({lit(name)});")
        for b in vals:
            L.append(f"    _bhv_p4_val({h8(b)}, {lit(serde_text32(b))}, {lit(js_text32(b))});")
    L += ["    return 0;", "}", "",
          "# P4-05: each document's type and set, then its leaves in declaration order (an f32 or f64 with",
          "# its serde_json and JavaScript texts, a u32, a string's bytes, and an array's length).",
          "fn _bhv_p4_tab05(): i64 {"]
    sets = value_sets()
    for t in TYPE_ORDER:
        for s in SETS:
            vals = sets[(t, s)]
            L.append(f"    _bhv_p4_doc({TYPE_ORDER.index(t)}, {lit(s)});")
            for name, kind in SCHEMA[t]:
                v = vals[name]
                if kind == "mood":
                    for k in MOOD:
                        b = v[k][1]
                        L.append(f"    _bhv_p4_lf32({h8(b)}, {lit(serde_text32(b))}, {lit(js_text32(b))});")
                elif kind == "causes":
                    L.append(f"    _bhv_p4_lcount({len(v)});")
                    for cid, ems in v:
                        L.append(f"    _bhv_p4_lstr({lit(cid)});")
                        L.append(f"    _bhv_p4_lcount({len(ems)});")
                        for e in ems:
                            L.append(f"    _bhv_p4_lstr({lit(e)});")
                elif kind == "time":
                    L.append(f"    _bhv_p4_lstr({lit(R.write(*v[1]))});")
                elif kind == "enum":
                    L.append(f"    _bhv_p4_lstr({lit(v[1])});")
                elif kind == "f32":
                    b = v[1]
                    L.append(f"    _bhv_p4_lf32({h8(b)}, {lit(serde_text32(b))}, {lit(js_text32(b))});")
                elif kind == "f64":
                    b = v[1]
                    L.append(f"    _bhv_p4_lf64({h16(b)}, {lit(J.f64_text(b))}, {lit(J.js_json_number(b))});")
                else:
                    L.append(f"    _bhv_p4_lu32({v[1]});")
    L += ["    return 0;", "}", "",
          "# P4-06: rfc3339_ref's text of each iso8601 instant, then each parse text with rfc3339_ref's",
          "# reading (ok 1: secs and nanos; ok 0: the error kind's name).", "fn _bhv_p4_tab06(): i64 {"]
    for secs in ISO_SECS:
        L.append(f"    _bhv_p4_iso({cint(secs)}, {lit(rfc_text(secs))});")
    for text in PARSE_TEXTS:
        r = R.read(text)
        if isinstance(r, R.ParseError):
            L.append(f"    _bhv_p4_ptext({lit(text)}, 0, 0, 0, {lit(r.kind)});")
        else:
            L.append(f'    _bhv_p4_ptext({lit(text)}, 1, {cint(r[0])}, {r[1]}, "", 0);')
    L += ["    return 0;", "}", "", "# P4-07: each binary64 and serde_json's text of it.", "fn _bhv_p4_tab07(): i64 {"]
    for bits, _, _ in GRISU2:
        L.append(f"    _bhv_p4_grisu({h16(bits)}, {lit(J.f64_text(bits))});")
    L += ["    return 0;", "}", "", TABLE_END]
    for ln in L:
        if len(ln) > 120:
            raise Failed(f"--table: a line of {len(ln)} columns: {ln[:60]}…")
    return L


def probe_table():
    """The table block of scripts/probes/p4_json.cyr as it stands, or None."""
    try:
        lines = PROBE.read_text(encoding="utf-8").split("\n")
    except OSError:
        return None
    try:
        a, b = lines.index(TABLE_BEGIN), lines.index(TABLE_END)
    except ValueError:
        return None
    return lines[a:b + 1]


# ── the checks ──

def checks():
    """The reference's own checks (Failed on the first that fails)."""
    for name, vals in families():
        if name == "ties":
            for b in vals:
                if J.shortest(b, 32)[3] is None:
                    raise Failed(f"ties: {b:#x} is no tie")
        for b in vals:
            for form, text in (("serde", serde_text32(b)), ("js", js_text32(b))):
                t = text.decode()
                got = M.f32_bits(M.from_decimal(t, M._F32))
                want = 0 if form == "js" and b == 0x80000000 else b       # JavaScript writes −0 as 0
                if got != want:
                    raise Failed(f"{name}: {t} reads as {got:#x}, written from {b:#x}")
    for (t, s), vals in value_sets().items():
        if t == "EmotionalState":
            tm = vals["last_updated"][1]
            if R.read(R.write(*tm)) != tm:
                raise Failed(f"{t} {s}: the time {tm} does not read back")
    for bits, text, _ in GRISU2:
        if text != "null" and M.bits(M.from_decimal(text.lstrip("-"), M._F64)) != bits & ~(1 << 63):
            raise Failed(f"GRISU2: {text} does not read back to {bits:#x}")
    tab = probe_table()
    if tab is None:
        raise Failed(f"{PROBE} has no table block (run --table)")
    if tab != table():
        raise Failed(f"{PROBE}'s table block is stale: paste `p4_json.py --table` over it, after review")


def lines(dump_id=None):
    if dump_id is not None:
        g = dump_id[:5]
        f = {"P4-03": p403, "P4-04": p404, "P4-05": p405, "P4-06": p406}.get(g)
        if f is None:
            raise Failed(f"--dump {dump_id}: P4-03, P4-04, P4-05 and P4-06 have hashed lines")
        got = f(dump_id)
        if not got or not got[0].startswith("D "):
            raise Failed(f"--dump {dump_id}: no hashed line of that id")
        return got
    return p401() + p402() + p403() + p404() + p405() + p406() + p407()


def main(argv):
    try:
        if argv[1:] == ["--table"]:
            print("\n".join(table()))
            return 0
        if len(argv) == 3 and argv[1] == "--dump":
            print("\n".join(lines(argv[2])))
            return 0
        if argv[1:]:
            print("usage: python3 -I -B scripts/probes/p4_json.py [--table | --dump ID]", file=sys.stderr)
            return 2
        out = lines()
        checks()
    except Failed as exc:
        print(f"p4_json.py: {exc}", file=sys.stderr)
        return 1
    print("\n".join(out))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
