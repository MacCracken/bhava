"""Probe P7's reference (port plan §5 step 9): the lines scripts/probes/p7_cost.cyr's plain build must print.

    python3 -I -B scripts/probes/p7_cost.py                 # the lines on stdout; exit 1, with the reason on stderr,
                                                            # when a check below fails
    python3 -I -B scripts/probes/p7_cost.py --dump P7-05.03 # one row's 1,024 arguments and result words, one a line,
                                                            # for a hash that differs

It never reads the probe's output. For each of the probe's 52 rows it builds the row's arguments by the probe's own
recipe, one binary64 operation for each of the probe's, in the same order (binary32 values narrowed by mpfr_ref.f32,
round to nearest even, which is `_bhv_narrow`), computes the result the row must fold for each argument, and hashes
the results as the probe does: from FNV-1a's 64-bit offset basis, m = (h ^ w) · 1099511628211 mod 2^64, then
h = m ^ (m >> 32) (p2_midpoints.cyr's step), one word w a call. The results:
- the eight correctly rounded functions, their forced accurate paths and the call-site rows: MPFR's correctly rounded
  value (scripts/oracle/mpfr_ref.py: binary64 exp, log, pow, sin and cos at 53 bits, binary32 expf, logf and powf at
  24 bits), never an implementation's bits (ADR 008);
- the plain-narrowing rows (P7-03.07 to .09): the binary32 nearest MPFR's binary64, which must equal MPFR's binary32
  at every argument (no set S argument is a binary32 midpoint; checked);
- `_bhv_exp_side` (P7-04.06): the sign of e^x − y, y MPFR's exp of x, by `mpfr_ref.excess` at 512 bits;
- the midpoint rows (P7-04.07, .08): P2's arguments, which must be scripts/oracle/midpoints32.tsv's `ln` and `powf`
  rows in order, and MPFR's binary32, which must be that file's binary32 column;
- `unicode_category` (P7-06.03): Python's `unicodedata.category` mapped to lib/unicode/categories.cyr's
  GeneralCategory numbers. The text mix holds code points of ranges assigned whole by Unicode 8.0, and plane 4's,
  never assigned; Python 3.14's unicodedata (Unicode 16.0.0) and the stdlib's 17.0.0 tables agree at every one
  (measured: the hashes are equal on the three targets); another Python's Unicode version is not tried;
- `unicode_to_lower` (P7-06.04): text_ref's simple lowercase, UnicodeData 18.0.0's field 13 (the code point itself
  where it has none); the stdlib's 17.0.0 data agrees at every code point of the mix (measured, as above). The mix's
  code point 4 is U+0130, whose full lowercase (U+0069 U+0307) is not its simple one (U+0069), so a full lowercase
  here fails;
- the JSON row (P7-06.02): the root's tag plus 256 times its member count, 6 + 256 · 5, the text checked as a JSON
  object of 5 members by Python's json; P7-00.01 holds its whole tree, walked in document order from Python's json
  (each value's tag, a container's size, every key's and string's length and UTF-8 bytes, each number's nearest
  binary64 of its text by mpfr_ref.from_decimal; every number here has a point or an exponent, so bayan's tag is
  FLOAT);
- the builder rows: the length and the last 8 bytes appended, as a little-endian word, from the same bytes; strlen: 64.
Rows whose bits no reference holds print `-` and are not hashed here: the six comparators (the 6.7.18 builtins
`f64_exp`, `f64_ln`, `f64_exp2`, `f64_sin`, `f64_cos` and ganita 1.2.15's `ganita_f64_pow`), since an implementation's
results are never a reference (ADR 008), and exp, ln and exp2 also differ between x86_64 and aarch64; and
`clock_epoch_ns()`. Each of the six comparators' lines carries `ulp1 1024`: every result within one ulp of the correctly
rounded value of the function the row's id names (kimiya's, which P7-02 holds to MPFR at the same arguments, but exp2's
pow(2, x)); the sin, cos and pow comparators' lines then `ne 40`, `ne 26` and `ne 97`, the arguments where the result is
not that value. Both are pinned observations (measured on x86_64 ELF, aarch64 under qemu and PE under wine, 2026-12-09):
a row calling another builtin fails `ulp1`, a sin, cos or pow comparator calling kimiya's function fails `ne`. Every row
but the clock and the JSON row also carries the hash of all its arguments' words (`argw` in rows()); a strlen string's
word holds its offset in the top byte.

scripts/p7_cost.py (the recording driver) imports `rows()` to hold the timing build's hashes to the same words.
Python standard library plus mpfr_ref (MPFR through ctypes) and text_ref (the UCD 18.0.0 extracts). Nothing here runs
Rust (ADR 008).
"""
import json
import math
import struct
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "oracle"))
import mpfr_ref as M  # noqa: E402  (after the path: -I leaves scripts/oracle off sys.path)
import text_ref  # noqa: E402

N = 1024
MASK = (1 << 64) - 1
FNV_BASIS = 0xCBF29CE484222325
FNV_PRIME = 1099511628211
JSON_PLAIN = 64
MIDPOINTS = ROOT / "scripts" / "oracle" / "midpoints32.tsv"

# std::f64::consts::TAU and LN_2, as the probe holds them (their bits).
TAU = M.from_bits(0x401921FB54442D18)
LN_2 = M.from_bits(0x3FE62E42FEFA39EF)

# lib/unicode/categories.cyr's GeneralCategory: the category's number is its index here.
GC = ["Lu", "Ll", "Lt", "Lm", "Lo", "Mn", "Mc", "Me", "Nd", "Nl", "No", "Pc", "Pd", "Ps", "Pe", "Pi", "Pf", "Po",
      "Sm", "Sc", "Sk", "So", "Zs", "Zl", "Zp", "Cc", "Cf", "Cs", "Co", "Cn"]

# The text mix's 16 ranges (the probe's _bhv_p7_ulo / _bhv_p7_uhi), inclusive: each assigned whole by Unicode 8.0,
# but plane 4, never assigned.
TEXT_RANGES = [(0x41, 0x5A), (0x61, 0x7A), (0x20, 0x40), (0xC0, 0xFF), (0x100, 0x17F), (0x391, 0x3A1),
               (0x3B1, 0x3C9), (0x410, 0x44F), (0x5D0, 0x5EA), (0x621, 0x63A), (0x3041, 0x3093), (0x4E00, 0x9FA5),
               (0xAC00, 0xD7A3), (0xFF21, 0xFF3A), (0x1F600, 0x1F64F), (0x40000, 0x4FFFF)]

# P7-06.02's text, the probe's _bhv_p7_fill_doc: the form-1 EmotionalState document P4's design step timed.
DOC = ('{"mood":{"joy":0.1,"arousal":-0.0,"dominance":1.0,"trust":1e-7,"interest":0.3,'
       '"frustration":-0.75},"baseline":{"joy":0.2,"arousal":0.0,"dominance":0.5,'
       '"trust":3.4028235e+38,"interest":1e+20,"frustration":0.000005},'
       '"decay_half_life_secs":300.0,"last_updated":"2026-04-01T12:34:56.789Z",'
       '"active_causes":[{"id":"threat\\u0000\\"x","emotions":["Joy","Trust"]}]}').encode()
JTAG_NULL, JTAG_BOOL, JTAG_FLOAT, JTAG_STR, JTAG_ARR, JTAG_OBJ = 0, 1, 3, 4, 5, 6    # lib/bayan.cyr's JTAG_*

# The comparators' `ne` counts (P7-03.04 to .06): f64_sin, f64_cos and ganita_f64_pow differ from kimiya's correctly
# rounded value at 40, 26 and 97 of set S's 1,024 arguments on x86_64 ELF, aarch64 (qemu) and PE (wine), 2026-12-09.
NE = {"P7-03.04": 40, "P7-03.05": 26, "P7-03.06": 97}


class Fail(Exception):
    pass


def fold(h, w):
    m = ((h ^ (w & MASK)) * FNV_PRIME) & MASK
    return m ^ (m >> 32)


def hash_words(words, n):
    """The probe's hash of n calls over the words, cycled (index j & 1023, or j mod len for a shorter list)."""
    h = FNV_BASIS
    k = len(words)
    for j in range(n):
        h = fold(h, words[j % k])
    return h


def b64(x):
    return M.bits(x)


def b32(x):
    return M.f32_bits(x)


# ── the streams: splitmix64 seeds, xorshift64 (13, 7, 17), u = top 53 bits / 2^53 ──

def seed(k):
    z = (k * 0x9E3779B97F4A7C15) & MASK
    z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & MASK
    z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & MASK
    z ^= z >> 31
    return z or 1


class Stream:
    def __init__(self, k):
        self.s = seed(k)

    def next(self):
        s = self.s
        s ^= (s << 13) & MASK
        s ^= s >> 7
        s ^= (s << 17) & MASK
        self.s = s
        return s

    def u(self):
        return float(self.next() >> 11) / 9007199254740992.0


# ── the argument sets (the probe's _bhv_p7_fill_*) ──

def set_s():
    xs, ys = [], []
    for i in range(N):
        t = float(i) / 1024.0
        xs.append(0.01 + t * 2.99)
        ys.append(0.1 + t * 1.9)
    return xs, ys


def read_midpoints():
    """midpoints32.tsv's `ln` arguments and `powf` (base, exponent) pairs, in order, with their binary32 results."""
    ln, pw = [], []
    for line in MIDPOINTS.read_text().splitlines():
        if not line or line.startswith("#") or line.startswith("count"):
            continue
        f = line.split("\t")
        if f[0] == "ln":
            ln.append((int(f[1], 16), int(f[3], 16)))
        elif f[0] == "powf":
            a, b = f[1].split(",")
            pw.append((int(a, 16), int(b, 16), int(f[3], 16)))
    return ln, pw


# The probe's _bhv_p7_mid_ln, _mid_powx and _mid_powy, which must be the file's rows in order.
MID_LN = [0x1F116AB8, 0x3C413D3A, 0x41178FEB, 0x4C5D65A5, 0x4D604EBE, 0x65D890D3, 0x66A8C860, 0x6F31A8EC]
MID_POWX = [0x056A8B5E, 0x1416A3F7, 0x50D630A7, 0x5ADE2315, 0x5D1AB4D7, 0x13874D6D, 0x3FFD702C, 0x46528E00,
            0x5D283B84, 0x76DCF063]
MID_POWY = [0x3E23D70A] * 5 + [0x3EAAAAAB] * 5


def decay_sets():
    st = Stream(501)
    dy = []
    for i in range(N):
        h = (300.0, 60.0, 3600.0)[i % 3]
        us = 1 + (st.next() >> 34)
        el = float(us) / 1000000.0
        dy.append(-el / h)
    return [2.0] * N, dy, [2.0] * N, [-1.0] * N


def rhythm_sets():
    st = Stream(503)
    ult = []
    for _ in range(N):
        t = 1700000000 + (st.next() >> 37)
        ult.append((TAU * float(t)) / 5400.0)
    st = Stream(504)
    bio = []
    for i in range(N):
        p = (82800.0, 100800.0, 118800.0)[i % 3]
        ms = st.next() >> 22
        e = float(ms) / 1000.0
        bio.append((TAU * e) / p)
    st = Stream(505)
    circ, sea = [], []
    for i in range(N):
        hr = 24.0 * st.u()
        if i & 1 == 0:
            circ.append((TAU * (hr - 10.0)) / 24.0)
        else:
            circ.append((TAU * (hr - 14.0)) / 12.0)
        sea.append((TAU * (float(i % 366) - 172.0)) / 365.25)
    return ult, bio, circ, sea


def island_sets():
    st = Stream(507)
    rec = []
    for i in range(N):
        h = (300.0, 3600.0, 86400.0)[i % 3]
        u = st.u()
        el = (4.0 * h) * u
        lam = LN_2 / h
        rec.append(-lam * el)
    st = Stream(508)
    lg = []
    for i in range(N):
        u = st.u()
        if i & 1 == 0:
            s = (4.0, 1.0, 10.0)[(i // 2) % 3]
            d = (60.0 * u - 30.0) / s
            lg.append(-s * d)
        else:
            lg.append(-(100.0 * u - 50.0))
    st = Stream(509)
    mic = []
    for i in range(N):
        u = st.u()
        if i & 1 == 0:
            mic.append(-0.3 * (20.0 * u - 1.0))
        else:
            mic.append(-0.3 * (10.0 * u - 0.5))
    return rec, lg, mic


def f32site_sets():
    st = Stream(510)
    en = []
    for i in range(N):
        if i & 1 == 0:
            tau = 1.0 + 999.0 * st.u()
            x = -1.0 / tau
        else:
            f = 5.0 * st.u()
            g = 5.0 * st.u()
            x = -4.0 * (f - g)
        en.append(M.f32(x))
    st = Stream(511)
    ph = []
    for i in range(N):
        r = i % 3
        if r == 0:
            x = -(30.0 * st.u()) * 0.7
        elif r == 1:
            x = -(40.0 * st.u()) * 0.4
        else:
            rr = 0.1 + 100.0 * st.u()
            d = rr * st.u()
            x = (-3.0 * d) / rr
        ph.append(M.f32(x))
    st = Stream(512)
    lf = []
    for i in range(N):
        r = i % 3
        if r == 0:
            x = 1.0 - st.u()
        elif r == 1:
            x = float(1 + (i // 3) % 15) / 15.0
        else:
            x = 1.0 + 50.0 * st.u()
        lf.append(M.f32(x))
    return en, ph, lf


def ln_sets():
    st = Stream(513)
    actr = []
    for i in range(N):
        if i & 1 == 0:
            actr.append(float(1 + (st.next() >> 50)))
        else:
            actr.append(1.0 + 1000000000.0 * st.u())
    st = Stream(514)
    hr = [20.0 + 980.0 * st.u() for _ in range(N)]
    return actr, hr


def powf_sets():
    y016 = M.f32(0.16)
    y13 = M.f32(1.0 / 3.0)
    st = Stream(515)
    wx = [M.f32(4.8 + 211.2 * st.u()) for _ in range(N)]
    st = Stream(516)
    gx = []
    for _ in range(N):
        a, b, c = st.u(), st.u(), st.u()
        gx.append(M.f32((a * b) * c))
    return wx, [y016] * N, gx, [y13] * N


def text_set():
    st = Stream(603)
    out = []
    for i in range(N):
        lo, hi = TEXT_RANGES[i % 16]
        out.append(lo + (st.next() >> 11) % (hi - lo + 1))
    out[4] = 0x130          # range 4's first: İ, simple lowercase U+0069, full U+0069 U+0307
    return out


def byte_src():
    st = Stream(605)
    return bytes(97 + (st.next() >> 11) % 26 for _ in range(1280))


# ── the rows ──

class Row:
    """One row: its id and label, the arguments' first and last fields, the hash of all its arguments' words (None
    for `-`), the words its calls fold (a list cycled by call index, or None for a row whose bits are no
    reference's), the plain build's calls, the Payne–Hanek count (None but on a sin or cos row) and, on a comparator,
    the arguments within one ulp of the correctly rounded value."""

    def __init__(self, rid, label, args, words, n=N, ph=None, xs=None, argw=None, ulp1=None):
        self.id, self.label, self.args, self.words, self.n, self.ph, self.xs = rid, label, args, words, n, ph, xs
        self.argh = None if argw is None else hash_words(argw, len(argw))
        self.ulp1 = ulp1
        self.ne = None

    def line(self):
        h = "-" if self.words is None else f"0x{hash_words(self.words, self.n):016x}"
        a = "-" if self.argh is None else f"0x{self.argh:016x}"
        tail = ("" if self.ph is None else f" ph {self.ph}") + ("" if self.ulp1 is None else f" ulp1 {self.ulp1}")
        tail += "" if self.ne is None else f" ne {self.ne}"
        return f"{self.id} {self.label} = {self.n} {self.args} {a} {h}{tail}"


def hx8(b):
    return f"0x{b:08x}"


def hx16(b):
    return f"0x{b:016x}"


def a32(xs, ys=None):
    if ys is None:
        return f"{hx8(b32(xs[0]))} {hx8(b32(xs[-1]))}"
    return f"{hx8(b32(xs[0]))},{hx8(b32(ys[0]))} {hx8(b32(xs[-1]))},{hx8(b32(ys[-1]))}"


def a64(xs, ys=None):
    if ys is None:
        return f"{hx16(b64(xs[0]))} {hx16(b64(xs[-1]))}"
    return f"{hx16(b64(xs[0]))},{hx16(b64(ys[0]))} {hx16(b64(xs[-1]))},{hx16(b64(ys[-1]))}"


def ph_count(xs):
    return sum(1 for x in xs if abs(x) >= 1048576.0)


def cr64(name, xs, ys=None):
    f = getattr(M, name)
    if ys is None:
        return [b64(f(x)) for x in xs]
    return [b64(f(x, y)) for x, y in zip(xs, ys)]


def cr32(name, xs, ys=None):
    f = getattr(M, name)
    if ys is None:
        return [b32(f(x)) for x in xs]
    return [b32(f(x, y)) for x, y in zip(xs, ys)]


def narrowed(name, xs, ys=None):
    """f32 of MPFR's binary64 at each binary32 argument, required to be MPFR's binary32 there (no midpoint)."""
    f64f = getattr(M, name)
    f32f = getattr(M, name + "f" if name != "log" else "logf")
    out = []
    for i, x in enumerate(xs):
        args = (x,) if ys is None else (x, ys[i])
        w = b32(M.f32(f64f(*args)))
        if w != b32(f32f(*args)):
            raise Fail(f"{name} at {args}: the binary64 narrows to {w:#010x}, MPFR's binary32 differs (a midpoint)")
        out.append(w)
    return out


def side_word(x, y):
    e = M.excess("exp", (x,), y)
    s = 1 if e > 0.0 else (-1 if e < 0.0 else 0)
    return s & 0xFF


def category(cp):
    c = unicodedata.category(chr(cp))
    if c not in GC:
        raise Fail(f"U+{cp:04X}: unicodedata gives {c!r}, no GeneralCategory")
    return GC.index(c)


def json_word():
    doc = json.loads(DOC.decode())
    if not isinstance(doc, dict) or len(doc) != 5:
        raise Fail("the JSON text is not an object of 5 members")
    return JTAG_OBJ + 256 * len(doc)


def json_tree():
    """P7-00.01's line: the JSON text's tree folded in document order as the probe's _bhv_p7_walk folds it, from
    Python's json: each value's tag; an object's member count, then each key (its UTF-8 length and bytes) and value; an
    array's length and elements; a string's length and bytes; a number's nearest binary64 of its text
    (mpfr_ref.from_decimal); a boolean's value."""
    def num(t):
        if not any(c in t for c in ".eE"):
            raise Fail(f"P7-00.01: the number {t!r} has no point or exponent (bayan would tag it INT)")
        return ("num", t)

    def ints(t):
        raise Fail(f"P7-00.01: the number {t!r} has no point or exponent (bayan would tag it INT)")

    tree = json.loads(DOC.decode(), object_pairs_hook=lambda kv: ("obj", kv), parse_float=num, parse_int=ints)
    count = 0

    def fold_str(h, s):
        b = s.encode()
        h = fold(h, len(b))
        for c in b:
            h = fold(h, c)
        return h

    def walk(h, v):
        nonlocal count
        count += 1
        if isinstance(v, tuple) and v[0] == "obj":
            h = fold(fold(h, JTAG_OBJ), len(v[1]))
            for k, x in v[1]:
                h = walk(fold_str(h, k), x)
        elif isinstance(v, tuple):
            h = fold(fold(h, JTAG_FLOAT), b64(M.from_decimal(v[1], M._F64)))
        elif isinstance(v, list):
            h = fold(fold(h, JTAG_ARR), len(v))
            for x in v:
                h = walk(h, x)
        elif isinstance(v, str):
            h = fold_str(fold(h, JTAG_STR), v)
        elif isinstance(v, bool):
            h = fold(fold(h, JTAG_BOOL), int(v))
        elif v is None:
            h = fold(h, JTAG_NULL)
        else:
            raise Fail(f"P7-00.01: a value {v!r} the walk does not know")
        return h

    h = walk(FNV_BASIS, tree)
    return f"P7-00.01 bayan_json_v_parse_ctx, the form-1 text's tree [tag, size, bytes, binary64] = {count} 0x{h:016x}"


def rows():
    """The 52 rows in the probe's order (Row objects)."""
    sx, sy = set_s()
    sx32 = [M.f32(x) for x in sx]
    sy32 = [M.f32(y) for y in sy]
    ln, pw = read_midpoints()
    if [a for a, _ in ln] != MID_LN or [(a, b) for a, b, _ in pw] != list(zip(MID_POWX, MID_POWY)):
        raise Fail("the probe's midpoint arguments are not midpoints32.tsv's ln and powf rows, in order")
    mln = [M.from_bits32(MID_LN[i % 8]) for i in range(N)]
    mpx = [M.from_bits32(MID_POWX[i % 10]) for i in range(N)]
    mpy = [M.from_bits32(MID_POWY[i % 10]) for i in range(N)]
    for (a, want), got in zip(ln, cr32("logf", [M.from_bits32(a) for a, _ in ln])):
        if got != want:
            raise Fail(f"ln midpoint {a:#010x}: MPFR's binary32 {got:#010x}, midpoints32.tsv's {want:#010x}")
    for (a, b, want) in pw:
        got = b32(M.powf(M.from_bits32(a), M.from_bits32(b)))
        if got != want:
            raise Fail(f"powf midpoint {a:#010x},{b:#010x}: MPFR's {got:#010x}, midpoints32.tsv's {want:#010x}")
    dx, dy, bx, by = decay_sets()
    ult, bio, circ, sea = rhythm_sets()
    rec, lg, mic = island_sets()
    en, phy, lf = f32site_sets()
    actr, hr = ln_sets()
    wx, wy, gx, gy = powf_sets()
    text = text_set()
    src = byte_src()
    se = [M.exp(x) for x in sx]
    exp64, log64, pow64 = cr64("exp", sx), cr64("log", sx), cr64("pow", sx, sy)
    sin64, cos64 = cr64("sin", sx), cr64("cos", sx)
    simple = text_ref.simple_lower()
    r = []
    add = r.append
    add(Row("P7-01.01", "floor, a binary32 loaded and folded, no call, set S", a32(sx32), [b32(x) for x in sx32]))
    add(Row("P7-01.02", "floor, a binary32 pair, set S", a32(sx32, sy32),
            [b32(x) | (b32(y) << 32) for x, y in zip(sx32, sy32)]))
    add(Row("P7-01.03", "floor, a binary64, set S", a64(sx), [b64(x) for x in sx]))
    add(Row("P7-01.04", "floor, a binary64 pair, set S", a64(sx, sy), [b64(x) ^ b64(y) for x, y in zip(sx, sy)]))
    add(Row("P7-02.01", "_bhv_cr_expf, set S", a32(sx32), cr32("expf", sx32)))
    add(Row("P7-02.02", "_bhv_cr_logf, set S", a32(sx32), cr32("logf", sx32)))
    add(Row("P7-02.03", "_bhv_cr_powf, set S", a32(sx32, sy32), cr32("powf", sx32, sy32)))
    add(Row("P7-02.04", "_bhv64_cr_exp, set S", a64(sx), exp64))
    add(Row("P7-02.05", "_bhv64_cr_log, set S", a64(sx), log64))
    add(Row("P7-02.06", "_bhv64_cr_pow, set S", a64(sx, sy), pow64))
    add(Row("P7-02.07", "_bhv64_cr_sin, set S", a64(sx), sin64, ph=ph_count(sx), xs=sx))
    add(Row("P7-02.08", "_bhv64_cr_cos, set S", a64(sx), cos64, ph=ph_count(sx), xs=sx))
    add(Row("P7-03.01", "f64_exp (6.7.18 builtin), set S", a64(sx), None))
    add(Row("P7-03.02", "f64_ln (6.7.18 builtin), set S", a64(sx), None))
    add(Row("P7-03.03", "f64_exp2 (6.7.18 builtin), set S", a64(sx), None))
    add(Row("P7-03.04", "f64_sin (6.7.18 stdlib), set S", a64(sx), None, ph=ph_count(sx), xs=sx))
    add(Row("P7-03.05", "f64_cos (6.7.18 stdlib), set S", a64(sx), None, ph=ph_count(sx), xs=sx))
    add(Row("P7-03.06", "ganita_f64_pow (ganita 1.2.15), set S", a64(sx, sy), None))
    add(Row("P7-03.07", "exp narrowed by f32_from, no midpoint test, set S", a32(sx32), narrowed("exp", sx32)))
    add(Row("P7-03.08", "ln narrowed by f32_from, no midpoint test, set S", a32(sx32), narrowed("log", sx32)))
    add(Row("P7-03.09", "pow narrowed by f32_from, no midpoint test, set S", a32(sx32, sy32),
            narrowed("pow", sx32, sy32)))
    add(Row("P7-04.01", "_bhv_km_cr_exp_acc forced, set S", a64(sx), exp64))
    add(Row("P7-04.02", "_bhv_km_cr_ln_acc forced, set S", a64(sx), log64))
    add(Row("P7-04.03", "_bhv_km_cr_pow_acc forced, set S", a64(sx, sy), pow64))
    add(Row("P7-04.04", "_bhv_km_cr_sin_acc forced, set S", a64(sx), sin64, ph=ph_count(sx), xs=sx))
    add(Row("P7-04.05", "_bhv_km_cr_cos_acc forced, set S", a64(sx), cos64, ph=ph_count(sx), xs=sx))
    add(Row("P7-04.06", "_bhv_exp_side forced (expf's tie-break), set S", a64(sx, se),
            [side_word(x, y) for x, y in zip(sx, se)]))
    add(Row("P7-04.07", "_bhv_cr_logf at P2's 8 ln midpoints (tie-break)", a32(mln), cr32("logf", mln)))
    add(Row("P7-04.08", "_bhv_cr_powf at P2's 10 powf midpoints (tie-break)", a32(mpx, mpy), cr32("powf", mpx, mpy)))
    add(Row("P7-05.01", "decay pow(2, -el/h), mood/types.rs:338", a64(dx, dy), cr64("pow", dx, dy)))
    add(Row("P7-05.02", "decay pow(2, -1), the Rust bench's argument", a64(bx, by), cr64("pow", bx, by)))
    add(Row("P7-05.03", "ultradian sin(tau*t/5400), rhythm.rs:92", a64(ult), cr64("sin", ult), ph=ph_count(ult),
            xs=ult))
    add(Row("P7-05.04", "biorhythm sin(tau*e/p), rhythm.rs:240", a64(bio), cr64("sin", bio), ph=ph_count(bio), xs=bio))
    add(Row("P7-05.05", "circadian cos, circadian.rs:162 and :165", a64(circ), cr64("cos", circ), ph=ph_count(circ),
            xs=circ))
    add(Row("P7-05.06", "seasonal cos, rhythm.rs:168", a64(sea), cr64("cos", sea), ph=ph_count(sea), xs=sea))
    add(Row("P7-05.07", "recency and ExponentialDecay exp(-lambda*el)", a64(rec), cr64("exp", rec)))
    add(Row("P7-05.08", "logistic and sigmoid exp", a64(lg), cr64("exp", lg)))
    add(Row("P7-05.09", "microbiology exp(-0.3*(r - c))", a64(mic), cr64("exp", mic)))
    add(Row("P7-05.10", "energy expf (binary32)", a32(en), cr32("expf", en)))
    add(Row("P7-05.11", "physiology and proximity expf (binary32)", a32(phy), cr32("expf", phy)))
    add(Row("P7-05.12", "affective, ocean and physiology logf (binary32)", a32(lf), cr32("logf", lf)))
    add(Row("P7-05.13", "ACT-R ln n and ln age", a64(actr), cr64("log", actr)))
    add(Row("P7-05.14", "physiology ln hr", a64(hr), cr64("log", hr)))
    add(Row("P7-05.15", "wind_kmh.powf(0.16), environment.rs:228", a32(wx, wy), cr32("powf", wx, wy)))
    add(Row("P7-05.16", "product.powf(1/3), intuition.rs:457", a32(gx, gy), cr32("powf", gx, gy)))
    add(Row("P7-06.01", "clock_epoch_ns()", "- -", None))
    add(Row("P7-06.02", "bayan_json_v_parse_ctx, the 355-byte form-1 text",
            f"{len(DOC)} 0x{hash_words(list(DOC), len(DOC)):016x}", [json_word()], n=JSON_PLAIN))
    add(Row("P7-06.03", "unicode_category, the text mix", f"0x{text[0]:06x} 0x{text[-1]:06x}",
            [category(c) for c in text]))
    add(Row("P7-06.04", "unicode_to_lower, the text mix", f"0x{text[0]:06x} 0x{text[-1]:06x}",
            [simple.get(c, c) for c in text]))
    add(Row("P7-06.05", "str_builder_add_a, 64 bytes, reused builder", "- -",
            [64 ^ int.from_bytes(src[i + 56:i + 64], "little") for i in range(N)]))
    add(Row("P7-06.06", "str_builder_add_a, 256 bytes, reused builder", "- -",
            [256 ^ int.from_bytes(src[i + 248:i + 256], "little") for i in range(N)]))
    add(Row("P7-06.07", "strlen, 64 bytes at offsets 0-7", "- -", [64]))
    w32 = lambda xs, ys=(): [b32(x) for x in xs] + [b32(y) for y in ys]          # noqa: E731
    w64 = lambda xs, ys=(): [b64(x) for x in xs] + [b64(y) for y in ys]          # noqa: E731
    sb = lambda k: [w for i in range(N) for w in (k, int.from_bytes(src[i:i + 8], "little"))]  # noqa: E731
    argw = {"P7-01.01": w32(sx32), "P7-01.02": w32(sx32, sy32), "P7-01.03": w64(sx), "P7-01.04": w64(sx, sy),
            "P7-02.01": w32(sx32), "P7-02.02": w32(sx32), "P7-02.03": w32(sx32, sy32), "P7-02.04": w64(sx),
            "P7-02.05": w64(sx), "P7-02.06": w64(sx, sy), "P7-02.07": w64(sx), "P7-02.08": w64(sx),
            "P7-03.01": w64(sx), "P7-03.02": w64(sx), "P7-03.03": w64(sx), "P7-03.04": w64(sx), "P7-03.05": w64(sx),
            "P7-03.06": w64(sx, sy), "P7-03.07": w32(sx32), "P7-03.08": w32(sx32), "P7-03.09": w32(sx32, sy32),
            "P7-04.01": w64(sx), "P7-04.02": w64(sx), "P7-04.03": w64(sx, sy), "P7-04.04": w64(sx),
            "P7-04.05": w64(sx), "P7-04.06": w64(sx, se), "P7-04.07": w32(mln), "P7-04.08": w32(mpx, mpy),
            "P7-05.01": w64(dx, dy), "P7-05.02": w64(bx, by), "P7-05.03": w64(ult), "P7-05.04": w64(bio),
            "P7-05.05": w64(circ), "P7-05.06": w64(sea), "P7-05.07": w64(rec), "P7-05.08": w64(lg),
            "P7-05.09": w64(mic), "P7-05.10": w32(en), "P7-05.11": w32(phy), "P7-05.12": w32(lf),
            "P7-05.13": w64(actr), "P7-05.14": w64(hr), "P7-05.15": w32(wx, wy), "P7-05.16": w32(gx, gy),
            "P7-06.03": text, "P7-06.04": text, "P7-06.05": sb(64), "P7-06.06": sb(256),
            "P7-06.07": [int.from_bytes(src[0:8], "little") ^ ((i % 8) << 56) for i in range(N)]}
    for row in r:
        if row.id in argw:
            row.argh = hash_words(argw[row.id], len(argw[row.id]))
        if row.id.startswith("P7-03.0") and row.words is None:
            row.ulp1 = N            # a pinned observation: each builtin within one ulp at all 1,024 (three targets)
            row.ne = NE.get(row.id)
    if len(r) != 52 or len({row.id for row in r}) != 52:
        raise Fail(f"{len(r)} rows; the probe has 52, each its own id")
    if ph_count(ult) != N or any(ph_count(xs) for xs in (sx, bio, circ, sea)):
        raise Fail("the ultradian set must lie past 2^20 whole, and the other sin and cos sets below it")
    return r


def main(argv):
    try:
        rs = rows()
        if len(argv) == 3 and argv[1] == "--dump":
            row = [x for x in rs if x.id == argv[2]]
            if not row or row[0].words is None:
                print(f"p7_cost.py: no hashed row {argv[2]}", file=sys.stderr)
                return 2
            for j, w in enumerate(row[0].words):
                print(f"{j} 0x{w:016x}")
            return 0
        if len(argv) != 1:
            print("usage: python3 -I -B scripts/probes/p7_cost.py [--dump <row id>]", file=sys.stderr)
            return 2
        lines = [row.line() for row in rs]
        lines.append(json_tree())
        lines.append(f"P7-00.02 rows = {len(rs)}")
    except Fail as e:
        print(f"p7_cost.py: {e}", file=sys.stderr)
        return 1
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
