#!/usr/bin/env python3
"""bhava's golden-row and data-file generator (port plan §5 steps 5–7; ADR 008, ADR 010, ADR 012).

    python3 -I -B scripts/oracle/gen.py --write <root>     # write tests/golden/ (not committed) and the generated files
    python3 -I -B scripts/oracle/gen.py --check <root>     # regenerate in memory: the files on disk, digests agree
    python3 -I -B scripts/oracle/gen.py --digests <root>   # rewrite scripts/oracle/digests.txt, after a reviewed change

`<root>` is the repo root (`.` from the repo): every path below is read and written under it. rustsrc.py answers from
the spec's recorded facts (scripts/oracle/spec_facts.txt; D17), so `<root>` needs no rust-old/; under BHAVA_SPEC=check
it reads `<root>/rust-old/` and requires the record's answers. Every generated file is written and compared as bytes,
UTF-8 with LF line ends, never through a text-mode newline translation: `--check` reports a CR or CRLF in a generated
file, and `--write` repairs it, src/main.cyr's hand-written lines included (measured at cyrius 6.7.24: a CRLF hides
nothing, but a CR with no LF after it ends no line, so after a `#` comment it hides the code that follows it up to the
next LF, a declaration included).

The reference is accuracy, at each value's precision (D1, ADR 010, ADR 012): an f32-tier row's outputs are its
function with every f32 operation rounded to binary32 and every transcendental correctly rounded to binary32, and an
f64-tier row's (and an f64 island's) the same in binary64 (MPFR, through mpfr_ref.py's binding), in the operation order
of bhava 2.1.0's source. rust-old/ is the functional spec: rustsrc.py reads it as text and spec_facts.txt keeps the
answers (D17); nothing here runs Rust (ADR 008). The Cyrius port is the second implementation: tests/parity.tcyr
replays every row against it.

The golden corpus is not committed (D2): CI and local runs write it with `--write`, then run `--check`, then
`cyrius test`. `scripts/oracle/digests.txt` (one sha256 per golden file) is committed. `--check` requires, for every
golden file, the digest of the corpus regenerated in memory (model or reference drift), the digest of the file on disk
(a missing, edited or stale file) and the digests.txt entry to be one value, and digests.txt to be exactly what
`--digests` writes. The golden files name no MPFR release (digests.txt's comment records the one that wrote them), so
the digests depend on the values alone: they are the same on every host whose MPFR 4.x and Python 3 give the same
correctly rounded values, which is every correct MPFR (no host libm is read).

Every mode first runs the self-checks: golden.py's codec, mpfr_ref.py's binding, rustsrc.py's readers against the
spec's frozen facts, this file's models of Rust's exact operations against probe P1's checklist values, and the literal
check (port plan §6.1's double-rounding branch point: no float literal of the spec rounds differently to binary32
through binary64, as cyrius rounded one until 6.7.23, so each has the same value whichever way it is read).

This is sharira 2.1.1's generator frame (jantu's before it), with bhava's names, tiers and method set. What it writes
at M0 part 2a:
- `constants` (tests/golden/constants.tsv, src/constants.cyr, tests/parity_const.cyr): the 27 scalar consts of the
  spec's library code (an f32 const in both tiers, an f64 const once at binary64, an integer once; class A) and the
  core constants the library code names (`f32::EPSILON`, `f64::consts::TAU`, …, `i64::MAX`). The other 36 const items
  (tables, newtypes, asserts, a duration, classifiers) are classified with the milestone that generates them, and the
  63, by class, must be rustsrc's frozen SPEC_FACTS.
- `math` (tests/golden/math.tsv): each Rust float method and float cast bhava's library code calls
  (math-inventory: the f64 tier takes every f32 operation at binary64 too), over special values, bhava's ranges and
  seeded draws (xorshift64*, seed 0x62686176 + width): classes A (exact), B (sqrt and powi, 0 ulp) and C (exp, ln,
  powf, sin, cos: MPFR, 0 ulp).
- `midpoints` (tests/golden/midpoints.tsv): every binary32 argument of the f32 tier's narrowed functions (`ln`, and
  `powf` at bhava's two exponents) whose correctly rounded binary64 result is a binary32 midpoint, from
  scripts/oracle/midpoints32.tsv (probe P2's list; `exp` has none), class C: the arguments where rounding through
  binary64 needs a tie-break.
- tests/golden/modules.txt (the harness's module list), and src/main.cyr's include block: [lib]'s list from
  cyrius.cyml, between the generated markers.
"""
import collections
import contextlib
import hashlib
import math
import pathlib
import re
import sys
from fractions import Fraction

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import golden as g  # noqa: E402
import mpfr_ref  # noqa: E402
import rustsrc as rs  # noqa: E402
import text_ref  # noqa: E402  (Rust's `{}` of a float, the `text` and `error` rows; ADR 014 Text 5)
import rfc3339_ref  # noqa: E402  (chrono 0.4.45's RFC 3339 text, fields and differences; ADR 014 Time 2–4)
import json_ref  # noqa: E402  (serde_json 1.0.154's text and number grammar; ADR 011 Decision 8)
import json as _pyjson  # noqa: E402  (the document model's parser, held to serde's and bayan's rules below)

MPFR = mpfr_ref.VERSION                # named in digests.txt's comment and the self-check line, never in a golden file
REGENERATE = "python3 -I -B scripts/oracle/gen.py --write ."
DIGESTS_REL = "scripts/oracle/digests.txt"
SEED = 0x62686176                      # "bhav"; a tier's draws use SEED + width, the once-only sections SEED + k
NAN = math.nan
INF = math.inf
F32_MAX = 3.4028234663852886e38
U32_MAX = 4294967295
I64_MAX = 9223372036854775807
U64_MAX = 18446744073709551615
TWO63 = 1 << 63

f32 = mpfr_ref.f32
i = g.i


# ── the two precisions ──

class NaNBits(float):
    """A NaN with a particular bit pattern (−qNaN, sNaN): a float NaN to the models, its own bits to its token and to
    the bit-level models (`total_cmp`, `copysign`). Arithmetic on it gives a plain NaN."""

    def __new__(cls, pattern, width):
        obj = float.__new__(cls, NAN)
        obj.pattern = pattern
        obj.width = width
        return obj


def quiet(x):
    """x with IEEE's quieting of a NaN (the quiet bit set, sign and payload kept): what an arithmetic operation returns
    for one NaN operand. A plain NaN is already the canonical quiet NaN; any other value is returned as it is."""
    if isinstance(x, NaNBits):
        return NaNBits(x.pattern | (0x00400000 if x.width == 32 else 0x0008000000000000), x.width)
    return x


class Tier:
    """One precision: its token, its rounding, its bit layout, its correctly rounded primitives and its specials."""

    def __init__(self, width):
        self.width = width
        self.ty = f"f{width}"
        self.rnd = f32 if width == 32 else (lambda x: x)
        self.const_fn = "const" if width == 32 else "const64"
        self.exp = mpfr_ref.expf if width == 32 else mpfr_ref.exp
        self.log = mpfr_ref.logf if width == 32 else mpfr_ref.log
        self.pow = mpfr_ref.powf if width == 32 else mpfr_ref.pow
        # sin and cos run in binary64 only (rhythm's and circadian's f64 islands): bhava calls no binary32 sin or cos.
        # libm_model.py swaps every hook for glibc's (class F (1)).
        self.sin = mpfr_ref.sin if width == 64 else None
        self.cos = mpfr_ref.cos if width == 64 else None
        self.sign = 1 << (width - 1)
        self.mag = self.sign - 1
        self.mant = 24 if width == 32 else 53
        if width == 32:
            self.max, self.tiny, self.sub = F32_MAX, 2.0 ** -126, 2.0 ** -149
            self.qnan, self.qnan_neg, self.snan = (NaNBits(p, 32) for p in (g.G_QNAN, g.G_QNAN_NEG, g.G_SNAN))
        else:
            self.max, self.tiny, self.sub = sys.float_info.max, sys.float_info.min, 5e-324
            self.qnan, self.qnan_neg, self.snan = (NaNBits(p, 64) for p in (g.F_QNAN, g.F_QNAN_NEG, g.F_SNAN))
        self.maxsub = self.tiny - self.sub
        self.eps = 2.0 ** -23 if width == 32 else 2.0 ** -52     # f32::EPSILON / f64::EPSILON

    def lit(self, text):
        """Rust's float literal `text` at this width: the value nearest the decimal (M12: a tier model's literal)."""
        b = nearest_bits(text, self.width)
        return g.from_bits32(b) if self.width == 32 else g.from_bits(b)

    def json_text(self, x):
        """serde_json's text of x at this width (shortest round-trip digits, `null` for a non-finite value)."""
        return json_ref.f32_text(self.bits(x)) if self.width == 32 else json_ref.f64_text(self.bits(x))

    def bits(self, x):
        """x's bit pattern at this width: a NaNBits of this width keeps its own, any other NaN is the canonical one."""
        if isinstance(x, NaNBits) and x.width == self.width:
            return x.pattern
        return g.bits32(x) if self.width == 32 else g.bits(x)

    def from_bits(self, b):
        """The value of a bit pattern; a NaN pattern becomes a NaNBits that keeps it."""
        if (g.is_nan_bits32(b) if self.width == 32 else g.is_nan_bits(b)):
            return NaNBits(b, self.width)
        return g.from_bits32(b) if self.width == 32 else g.from_bits(b)

    def tok(self, x):
        """x's token (`g:` or `f:`), a NaNBits's own pattern included; any other NaN is the canonical one, marked so
        (golden.NAN_EXACT's rows refuse it)."""
        canonical = x != x and not (isinstance(x, NaNBits) and x.width == self.width)
        b = self.bits(x)
        return g.gbits(b, canonical) if self.width == 32 else g.fbits(b, canonical)

    def is_snan(self, x):
        """True when x is a signaling NaN of this width (a NaNBits whose quiet bit is clear)."""
        if not (isinstance(x, NaNBits) and x.width == self.width):
            return False
        return not x.pattern & (0x00400000 if self.width == 32 else 0x0008000000000000)

    def next_up(self, x):
        if x != x or x == INF:
            return x
        if self.width == 64:
            return math.nextafter(x, INF)
        if x == 0:
            return self.sub
        b = g.bits32(x)
        return g.from_bits32(b + 1 if x > 0 else b - 1)

    def next_down(self, x):
        return -self.next_up(-x)

    def specials(self):
        """±0, ±1, ±0.5, 2, the normal and subnormal ends, ±max, ±inf, and NaNs of both signs, quiet and signalling."""
        return [0.0, -0.0, 1.0, -1.0, 0.5, -0.5, 2.0, self.tiny, -self.tiny, self.sub, -self.sub, self.maxsub,
                -self.maxsub, self.max, -self.max, INF, -INF, self.qnan, self.qnan_neg, self.snan]


T32 = Tier(32)
T64 = Tier(64)
TIERS = (T32, T64)
# The tier the tier modules' builders model (M12 part 3): binary32 (the f32 tier, its rows tests/golden/<module>.tsv)
# but while at_tier(T64) builds a module's f64 rows (tests/golden/f64/<module>.tsv). A converted builder reads it where
# it read T32; an f64 island keeps T64. libm_model.py's hooks go on T32 itself, which TIER names by default.
TIER = T32


@contextlib.contextmanager
def at_tier(t):
    """Builds under tier t: TIER is t inside, and what it was before after (an exception included)."""
    global TIER
    old, TIER = TIER, t
    try:
        yield
    finally:
        TIER = old


def tier_build(t, build):
    """build() at tier t (MODULES64's builders)."""
    with at_tier(t):
        return build()


def tier_tok_bits(b):
    """The token of bit pattern b at TIER's width (`g:` or `f:`)."""
    return g.gbits(b) if TIER is T32 else g.fbits(b)


def tier_module(name):
    """The golden module of a converted builder: `name` at the f32 tier, `f64/<name>` at the f64 tier."""
    return g.Module(name if TIER is T32 else f"f64/{name}")


# ── Rust 1.100's exact operations (probe P1's checklist: scripts/probes/p1_math.cyr; mathx.cyr transcribes each) ──

def rmin(a, b):
    """`a.min(b)`: a NaN b gives a; otherwise the smaller, b when they compare equal (±0: the port's rule, ADR 009
    row 32)."""
    if b != b:
        return a
    return a if a < b else b


def rmax(a, b):
    """`a.max(b)`: a NaN b gives a; otherwise the larger, b when they compare equal (±0: the port's rule, ADR 009
    row 32)."""
    if b != b:
        return a
    return a if a > b else b


def rclamp(x, lo, hi):
    """`x.clamp(lo, hi)` (lo <= hi): core's two comparisons in core's order: a NaN x stays, a zero keeps its sign."""
    if x < lo:
        x = lo
    if x > hi:
        x = hi
    return x


def rclamp_or(x, lo, hi, d):
    """2.1.0's `clamp_or` / `clamp_or_f64` (types.rs:277, :289): a NaN x gives d, else `x.clamp(lo, hi)`."""
    return d if x != x else rclamp(x, lo, hi)


def rabs(t, x):
    """`x.abs()`: the sign bit cleared, every other bit kept."""
    return t.from_bits(t.bits(x) & t.mag)


def rcopysign(t, x, s):
    """`x.copysign(s)`: x's bits but the sign, s's sign bit (a NaN s's too)."""
    return t.from_bits((t.bits(x) & t.mag) | (t.bits(s) & t.sign))


def rsqrt(t, x):
    """`x.sqrt()`, correctly rounded (Python's sqrt is binary64's; narrowed once, it is binary32's, since
    53 >= 2·24 + 2); -0 gives -0, a negative a NaN."""
    if x != x or x < 0:
        return NAN
    return t.rnd(math.sqrt(x))


def rround1(t, q):
    """The exact rational q rounded once to t's format, to nearest even, subnormals and overflow included."""
    return mpfr_ref._round_exact(q, mpfr_ref._F32 if t.width == 32 else mpfr_ref._F64)


def rmix(t, x, y, u):
    """ADR 016: `x + (y - x) * u` for u in [0, 1], exact (Fraction arithmetic) and rounded once. An exact 0 and a
    non-finite x or y keep what 2.1.0's three operations give."""
    if not (math.isfinite(x) and math.isfinite(y)):
        return t.rnd(x + t.rnd(t.rnd(y - x) * u))
    q = Fraction(x) + (Fraction(y) - Fraction(x)) * Fraction(u)
    if q == 0:
        return x + (y - x) * u if x == 0 else 0.0
    return rround1(t, q)


# The mix rows' hard cases, as bits. binary32: a binary64 rounded again is wrong there. binary64: one for each way
# src/mathx.cyr's `_bhv64_mix` finds the value and each sign, subnormal results and differences past the range included.
MIX_HARD = {
    32: ((0x99355488, 0x77001C21, 0x0DC00000), (0x91192338, 0xF469DF7E, 0x05400000), (0x022551B1, 0xD9665752, 0x3B400000),
         (0x95357D54, 0xD136C2AE, 0x39C00000), (0x9E48C12E, 0xCF38DB2C, 0x0D000000), (0x9B46AD23, 0x7F0D08B9, 0x23C00000)),
    64: ((0x4E0B36D34B534BC7, 0xCE0B36D34B534BC7, 0x3FE2000000000000),
         (0x000001ED1415AFFF, 0x800C8EDF706C9719, 0x3FD4000000000000),
         (0x61A97BCD4B21C371, 0xBFA5105ED8C77CB7, 0x3FBB20AEC4233F8E),
         (0xBFEA000000000000, 0xBF94DC52CB2FA2AE, 0x3FC69A347DD2966B),
         (0x57C24FB98CE8EF0F, 0x3FB8A48EE2091D11, 0x3FF0000000000000),
         (0x3FE9800000000000, 0x800003780CDC8C2A, 0x3FF0000000000000),
         (0x7FEFFFFFFFFFFFF3, 0xFFEFFFFFFFFFFFF0, 0x3FC9EE258F74AE36),
         (0xFFEFFFFFFFFFFFF2, 0x7FEFFFFFFFFFFFF1, 0x0E4B336BC116436D),
         (0x7FEFFFFFFFFFFFF3, 0xFFEFFFFFFFFFFFF3, 0x3FE0000000000000),
         (0x83F3A5530B4CC820, 0x049D396A540C59B0, 0x3F3DC10229411680),
         (0x000000002AB68FE3, 0x3F94E8ED97E58D6D, 0x025560563F355E9B),
         (0x83CE342D04CDACBC, 0x000012C8F05C6B59, 0x3FF0000000000000),
         (0x83CFB3AD5E35A27A, 0x80000000003275E6, 0x3FF0000000000000)),
}


# 2^-(1/2), 2^-(1/4), 2^-(1/8) ... in units of 2^-_FADE_BITS, each the integer root of the one before, and rounded down.
_FADE_BITS = 1700
_FADE_ROOTS = []


def fade_share(x):
    """2^-x for an exact rational x >= 0 whose denominator is a power of 2: (low, high), two rationals around it or twice
    the same. Its bits after the point pick from the roots of a half: no series and no logarithm, which the port uses."""
    k = math.floor(x)
    f = x - k
    if f == 0:
        return (Fraction(1, 1 << k),) * 2
    n = f.denominator.bit_length() - 1
    if n > _FADE_BITS - 400:
        raise SystemExit("gen: fade_share has too few bits")
    while len(_FADE_ROOTS) < n:
        last = _FADE_ROOTS[-1] if _FADE_ROOTS else 1 << (_FADE_BITS - 1)
        _FADE_ROOTS.append(math.isqrt(last << _FADE_BITS))
    p = 1 << _FADE_BITS
    for j in range(n):
        if f.numerator >> (n - 1 - j) & 1:
            p = p * _FADE_ROOTS[j] >> _FADE_BITS
    return Fraction(p, 1 << (_FADE_BITS + k)), Fraction(p + 4 * n, 1 << (_FADE_BITS + k))


def rfade(t, m, b, h, r):
    """ADR 017: `b + (m - b) * 2^-(h + r)`, exact and rounded once. m for no time, a negative one or a NaN, and b after
    an infinite one. Equal or non-finite ends keep what the operations give."""
    if h != h or r != r or not h + r > 0.0:
        return m
    if h + r == INF:
        return b
    long = h + r > 2300.0
    if m == b or not (math.isfinite(m) and math.isfinite(b)):
        return b if long else t.rnd(b + t.rnd(t.rnd(m - b) * 0.75))
    if long:
        return b if b != 0.0 else math.copysign(0.0, m)
    low, high = fade_share(Fraction(h) + Fraction(r))
    ends = [Fraction(b) + (Fraction(m) - Fraction(b)) * p for p in (low, high)]
    if ends[0] == ends[1] == 0:
        return 0.0
    vals = {(v, math.copysign(1.0, v)) for v in
            (rround1(t, q) if rround1(t, q) != 0 else math.copysign(0.0, q) for q in ends)}
    if len(vals) != 1:
        raise SystemExit("gen: rfade cannot tell")
    return vals.pop()[0]


# The fade rows' times, as (half_lives, rest): none and negative ones, whole half-lives with and without the smallest
# rest there is, ticks of games with what their division leaves out, and where only a last bit is left or none.
def fade_times(own):
    out = [(0.0, 0.0), (-0.0, 0.0), (-1.0, 0.0), (1.0, -1.0), (math.nan, 0.0), (INF, 0.0), (-INF, 0.0), (1.0, math.nan)]
    out += [(float(k), r) for k in (1, 2, 3, 10, 60) for r in (0.0, 5e-324, -5e-324, 2.0 ** -60, -2.0 ** -54)]
    out += [(k, 0.0) for k in (0.5, 0.25, 2.0 ** -40, 2.0 ** -1000, 5e-324, 149.5, 1022.5, 1074.0, 1075.0, 1076.0, 2299.5,
                               2300.0, 2300.5)]
    for n, rate, half in ((1, 60, 300), (7, 60, 300), (18001, 60, 300), (1, 144, 1), (5, 30, 3600), (100, 3, 7)):
        q = Fraction(n, rate * half)
        h = float(q)
        out.append((h, float(q - Fraction(h))))
    return out + [(own.uniform(0.0, 4.0), 0.0) for _ in range(20)] + [(own.log_uniform(-12, 3), 0.0) for _ in range(10)]


def rcosine_share(t, dot, ma, mb):
    """ADR 016: (1 + dot / √(ma·mb)) / 2, exact and rounded once. The root is enclosed between two rationals 2^-300
    apart (an integer square root), and both ends must round alike; a rational root is exact."""
    n = Fraction(ma) * Fraction(mb)
    pq = n.numerator * n.denominator << 600
    s = math.isqrt(pq)
    ends = [Fraction(s + k, n.denominator << 300) for k in ((0,) if s * s == pq else (0, 1))]
    vals = {rround1(t, (1 + Fraction(dot) / r) / 2) for r in ends}
    if len(vals) != 1:
        raise SystemExit("gen: rcosine_share cannot tell")
    return vals.pop()


def rceil(x):
    """IEEE ceil, −0 kept: ceil(−0.5) is −0; a NaN quieted, its sign and payload kept (an sNaN 0x7F800001 gives
    0x7FC00001), as the port's `_bhv_ceil` (through binary64) and `_bhv64_ceil` return it."""
    if x != x:
        return quiet(x)
    if math.isinf(x) or x == 0:
        return x
    c = float(math.ceil(x))
    return -0.0 if c == 0 and x < 0 else c


def rround(x):
    """`x.round()`: the nearest integer, half away from zero, exact (Fraction), the sign kept (round(−0.4) = −0); a NaN
    quieted with its sign and payload, as the port's `_bhv_round_core` returns it."""
    if x != x:
        return quiet(x)
    if math.isinf(x) or x == 0:
        return x
    a = Fraction(abs(x))
    n = int(a)
    if a - n >= Fraction(1, 2):
        n += 1
    return math.copysign(float(n), x)


def rpow(t, a, b):
    """`a.powf(b)`: the correctly rounded power (MPFR, `t.pow`) with IEEE 754-2019's signaling NaNs, which MPFR has
    not: an sNaN operand signals invalid and gives a quiet NaN (§6.2), `x + y` as glibc's e_powf.c / e_pow.c return it
    (the libm 2.1.0's `powf` calls), so the first NaN operand quieted (x86_64's and aarch64's propagation for one NaN
    operand; for two NaNs class C matches any NaN). Through glibc 2.44 on every sNaN / qNaN pair with ±0, ±1, ±inf and
    ordinary values, both widths, only pow(sNaN, ±0) and pow(+1, sNaN) differ from the same call with the sNaN quieted,
    which gives 1; src/crf32.cyr's `_bhv_cr_powf` and `_bhv64_cr_pow` follow the same rule."""
    if t.is_snan(a) or t.is_snan(b):
        return quiet(a if a != a else b)
    return t.pow(a, b)


def powi(t, x, n):
    """`x.powi(n)` in compiler-rt's `__powisf2` / `__powidf2` order: r = 1, then per bit of n from the lowest, r *= a
    when set, then a *= a; 1/r for a negative n. Each product rounds in the tier's format (n = 2: 1·(x·x))."""
    b, a, r = abs(n), x, 1.0
    while True:
        if b & 1:
            r = t.rnd(r * a)
        b //= 2
        if b == 0:
            break
        a = t.rnd(a * a)
    return t.rnd(1.0 / r) if n < 0 else r


def total_key(t, x):
    """`total_cmp`'s key (core: `left ^= (((left >> 31) as u32) >> 1) as i32`, f64 likewise): the bits as a signed
    integer, every bit but the sign flipped when the sign is set; -0 is -1."""
    b = t.bits(x)
    s = b - (1 << t.width) if b & t.sign else b
    return s ^ t.mag if s < 0 else s


def total_cmp(t, a, b):
    """`a.total_cmp(&b)` as -1, 0, 1."""
    ka, kb = total_key(t, a), total_key(t, b)
    return (ka > kb) - (ka < kb)


def partial_cmp(a, b):
    """`a.partial_cmp(&b)`: -1, 0 or 1, None when either is a NaN; -0 equals +0."""
    if a != a or b != b:
        return None
    return (a > b) - (a < b)


def as_int(x, lo, hi):
    """Rust's saturating float → integer `as`: toward zero, NaN → 0, saturated at the type's range (infinities too)."""
    if x != x:
        return 0
    if math.isinf(x):
        return hi if x > 0 else lo
    return max(lo, min(hi, int(x)))


def int_to_float(n, width):
    """Rust's `n as f32` / `n as f64`: the nearest value to the exact integer, ties to even, one rounding."""
    if n == 0:
        return 0.0
    p = 24 if width == 32 else 53
    a = abs(n)
    shift = a.bit_length() - p
    if shift > 0:
        q, rem = a >> shift, a & ((1 << shift) - 1)
        half = 1 << (shift - 1)
        if rem > half or (rem == half and q & 1):
            q += 1
        a = q << shift
    v = float(a)
    return -v if n < 0 else v


def fmod(x, y):
    """C fmod, exact (Python's math.fmod is), with Annex F's specials: Rust's `x % y` on floats."""
    if x != x or y != y or math.isinf(x) or y == 0:
        return NAN
    if math.isinf(y):
        return x
    return math.fmod(x, y)


def rem_euclid(x, y):
    """Rust 1.100's `x.rem_euclid(y)` for f64 (core): r = x % y; r < 0 gives r + |y|, rounded once."""
    r = fmod(x, y)
    if r < 0.0:
        return r + abs(y)
    return r


def model_checks():
    """The models against probe P1's checklist values (bits from the checklist; scripts/probes/p1_math.cyr reproduces
    them on 6.7.24). Returns the number of checks."""
    n = 0

    def ok(cond, what):
        nonlocal n
        n += 1
        if not cond:
            raise SystemExit(f"gen: model check failed: {what}")

    G, F = T32.from_bits, T64.from_bits
    b32, b64 = T32.bits, T64.bits
    isnan = math.isnan
    # P1-01 / P1-02: min and max ignore a NaN operand; equal operands give b.
    ok(b32(rmax(NAN, 1.0)) == 0x3F800000 and b32(rmax(1.0, NAN)) == 0x3F800000, "max NaN")
    ok(b32(rmin(NAN, 1.0)) == 0x3F800000 and b32(rmin(1.0, NAN)) == 0x3F800000 and isnan(rmax(NAN, NAN)), "min NaN")
    ok(b32(rmax(-INF, NAN)) == 0xFF800000 and b32(rmax(NAN, -INF)) == 0xFF800000, "max -inf NaN")
    ok(b32(rmax(T32.snan, 1.0)) == 0x3F800000 and b32(rmin(T32.qnan_neg, 0.5)) == 0x3F000000, "max sNaN")
    ok(b32(rmax(1.0, 2.0)) == 0x40000000 and b32(rmin(-1.0, -2.0)) == 0xC0000000 and rmax(INF, 1.0) == INF, "max")
    ok(b32(rmax(0.0, -0.0)) == 0x80000000 and b32(rmax(-0.0, 0.0)) == 0 and b32(rmin(0.0, -0.0)) == 0x80000000
       and b32(rmin(-0.0, 0.0)) == 0, "the ±0 tie gives b")
    # P1-03: clamp passes NaN through, clamps infinities, keeps a zero's sign.
    ok(isnan(rclamp(NAN, 0.0, 1.0)) and rclamp(INF, 0.0, 1.0) == 1.0 and b32(rclamp(-INF, 0.0, 1.0)) == 0, "clamp")
    ok(b32(rclamp(-0.0, 0.0, 1.0)) == 0x80000000 and b32(rclamp(0.0, -0.0, 1.0)) == 0, "clamp zero signs")
    ok(b32(rclamp(G(0x3F800001), 0.0, 1.0)) == 0x3F800000 and b32(rclamp(G(0x80000001), 0.0, 1.0)) == 0, "clamp edge")
    ok(b64(rclamp(INF, 0.0, sys.float_info.max)) == 0x7FEFFFFFFFFFFFFF and rclamp(INF, 1.0, 1024.0) == 1024.0, "clamp")
    # P1-10: clamp_or maps any NaN to the default, then clamps.
    ok(b32(rclamp_or(T32.qnan_neg, 0.0, 1.0, 0.5)) == 0x3F000000 and b32(rclamp_or(-INF, -1.0, 1.0, 0.0))
       == 0xBF800000 and b32(rclamp_or(-0.0, 0.0, 1.0, 0.0)) == 0x80000000, "clamp_or")
    # P1-06: the bit tests.
    for pat, nan_, fin, inf_ in ((0x7F800001, 1, 0, 0), (0xFFFFFFFF, 1, 0, 0), (0x7F800000, 0, 0, 1),
                                 (0xFF800000, 0, 0, 1), (0x007FFFFF, 0, 1, 0), (0x7F7FFFFF, 0, 1, 0)):
        x = G(pat)
        ok((x != x, math.isfinite(x), math.isinf(x)) == (bool(nan_), bool(fin), bool(inf_)), f"bit tests {pat:#x}")
    # P1-08: the saturating casts.
    u32 = [as_int(x, 0, U32_MAX) for x in (NAN, INF, -INF, -0.0, f32(-0.9), -3.5, 72.5, G(0x43F9FFFF), 500.0,
                                           1024.0, 2.0 ** 32, f32(1e10))]
    ok(u32 == [0, U32_MAX, 0, 0, 0, 0, 72, 499, 500, 1024, U32_MAX, U32_MAX], f"as u32 {u32}")
    i8s = [as_int(x, -128, 127) for x in (NAN, 127.5, 128.0, 256.0, -128.5, -129.0, -300.0, INF, -INF, -0.0, 2.0,
                                          -2.0)]
    ok(i8s == [0, 127, 127, 127, -128, -128, -128, 127, -128, 0, 2, -2], f"as i8 {i8s}")
    # P1-12: round, half away from zero.
    for xb, yb in ((0x3F000000, 0x3F800000), (0xBF000000, 0xBF800000), (0x3FC00000, 0x40000000),
                   (0x40200000, 0x40400000), (0xC0200000, 0xC0400000), (0x3EFFFFFF, 0), (0xBEFFFFFF, 0x80000000),
                   (0x3F000001, 0x3F800000), (0x3F7FFFFF, 0x3F800000), (0x4B000001, 0x4B000001),
                   (0x4A800001, 0x4A800002), (0x00000001, 0), (0x80000001, 0x80000000), (0x7F7FFFFF, 0x7F7FFFFF)):
        ok(b32(rround(G(xb))) == yb, f"round {xb:#x}")
    # P1-14: rem_euclid(24.0).
    for xb, yb in ((0x4039000000000000, 0x3FF0000000000000), (0xBFF0000000000000, 0x4037000000000000),
                   (0xC038000000000000, 0x8000000000000000), (0x4048000000000000, 0), (0x8000000000000000,
                   0x8000000000000000), (0xBCF0000000000000, 0x4037FFFFFFFFFFFF), (0xBCE0000000000000,
                   0x4038000000000000), (0x8000000000000001, 0x4038000000000000), (0xBCB0000000000000,
                   0x4038000000000000), (0x4037FFFFFFFFFFFF, 0x4037FFFFFFFFFFFF)):
        ok(b64(rem_euclid(F(xb), 24.0)) == yb, f"rem_euclid {xb:#x}")
    ok(isnan(rem_euclid(INF, 24.0)) and isnan(rem_euclid(NAN, 24.0)) and rem_euclid(-(2.0 ** -52), 3.0) == 3.0,
       "rem_euclid specials")
    # P1-16: total_cmp's keys.
    keys = [total_key(T32, G(b)) for b in (0xFFC00000, 0xFF800000, 0xBF800000, 0x80000001, 0x80000000, 0, 1,
                                           0x3F800000, 0x7F800000, 0x7F800001, 0x7FC00000)]
    ok(keys == [-2143289345, -2139095041, -1065353217, -2, -1, 0, 1, 1065353216, 2139095040, 2139095041,
                2143289344], f"total keys {keys}")
    ok(total_cmp(T32, -0.0, 0.0) == -1 and total_cmp(T32, G(0x7FC00000), G(0x7FC00001)) == -1 and
       total_cmp(T32, G(0x7FC00000), G(0x7FC00000)) == 0, "total_cmp")
    ok(total_key(T64, -0.0) == -1 and total_key(T64, F(0xFFF8000000000000)) == -9221120237041090561 and
       total_key(T64, F(0x7FF8000000000000)) == 0x7FF8000000000000, "total_cmp's f64 key")
    ok(partial_cmp(NAN, 1.0) is None and partial_cmp(-0.0, 0.0) == 0 and partial_cmp(1.0, 2.0) == -1, "partial_cmp")
    # P1-19: powi(2) is one rounded product.
    for xb, yb in ((0x3F8CCCCD, 0x3F9AE148), (0x80000000, 0), (0x60AD78EC, 0x7F800000), (0x19416D9A, 0),
                   (0x1A111234, 0x00000001), (0x3F800001, 0x3F800002)):
        ok(b32(powi(T32, G(xb), 2)) == yb, f"powi {xb:#x}")
    ok(b64(powi(T64, 1.1, 2)) == 0x3FF35C28F5C28F5D, "powi f64")
    # P1-21: abs and copysign are bit operations.
    ok(b32(rabs(T32, -0.0)) == 0 and b32(rabs(T32, G(0xFFC00001))) == 0x7FC00001 and rabs(T32, -INF) == INF, "abs")
    p3 = G(0x3E99999A)
    ok([b32(rcopysign(T32, p3, s)) for s in (-0.0, 0.0, -0.5, T32.qnan_neg, T32.qnan)] ==
       [0xBE99999A, 0x3E99999A, 0xBE99999A, 0xBE99999A, 0x3E99999A], "copysign")
    ok(b32(rcopysign(T32, T32.qnan, -1.0)) == 0xFFC00000, "copysign of a NaN")
    # P1-22: ceil.
    for xb, yb in ((0x3F800001, 0x40000000), (0x44800000, 0x44800000), (0x44802000, 0x44802000),
                   (0x48435000, 0x48435000), (0x00000001, 0x3F800000), (0xBF000000, 0x80000000)):
        ok(b32(rceil(G(xb))) == yb, f"ceil {xb:#x}")
    # ceil and round quiet an sNaN, sign and payload kept (the port's quieting arithmetic; IEEE 754-2019 §6.2).
    ok([b32(rceil(G(b))) for b in (0x7F800001, 0xFF800001, 0x7FC00000, 0xFFC00001)] ==
       [0x7FC00001, 0xFFC00001, 0x7FC00000, 0xFFC00001], "ceil of a NaN")
    ok(b32(rround(G(0x7F800001))) == 0x7FC00001 and b64(rround(F(0x7FF0000000000001))) == 0x7FF8000000000001 and
       b64(rceil(F(0xFFF0000000000002))) == 0xFFF8000000000002, "round of a NaN")
    # powf / pow with a signaling NaN, glibc 2.44's bits through ctypes (2026-12-07): pow(sNaN, ±0) and pow(+1, sNaN)
    # are the sNaN quieted, where the quiet-NaN calls give 1; pow(-1, sNaN) and pow(sNaN, 2) are NaN either way.
    ok([b32(rpow(T32, G(xb), G(yb))) for xb, yb in ((0x7F800001, 0), (0x7F800001, 0x80000000), (0xFF800001, 0),
                                                   (0x3F800000, 0x7F800001), (0x3F800000, 0xFF800001),
                                                   (0x7FA00000, 0), (0x7FC00000, 0), (0x3F800000, 0x7FC00000))] ==
       [0x7FC00001, 0x7FC00001, 0xFFC00001, 0x7FC00001, 0xFFC00001, 0x7FE00000, 0x3F800000, 0x3F800000], "powf sNaN")
    ok([b64(rpow(T64, F(xb), F(yb))) for xb, yb in ((0x7FF0000000000001, 0), (0xFFF0000000000001, 1 << 63),
                                                   (0x3FF0000000000000, 0x7FF0000000000001),
                                                   (0x3FF0000000000000, 0x7FF4000000000000),
                                                   (0x7FF8000000000000, 0), (0x3FF0000000000000, 0xFFF8000000000000))]
       == [0x7FF8000000000001, 0xFFF8000000000001, 0x7FF8000000000001, 0x7FFC000000000000, 0x3FF0000000000000,
           0x3FF0000000000000], "pow sNaN")
    ok(isnan(rpow(T32, -1.0, T32.snan)) and isnan(rpow(T32, T32.snan, 2.0)) and isnan(rpow(T64, -1.0, T64.snan))
       and rpow(T64, -1.0, INF) == 1.0, "pow NaN")
    # P1-24: narrowing (one rounding) and widening (exact).
    for xb, yb in ((0x47EFFFFFEFFFFFFF, 0x7F7FFFFF), (0x47EFFFFFF0000000, 0x7F800000), (0x36A0000000000000, 1),
                   (0x36A8000000000000, 2), (0x3690000000000000, 0), (0x380FFFFFC0000000, 0x007FFFFF),
                   (0x380FFFFFE0000000, 0x00800000), (0x3FB999999999999A, 0x3DCCCCCD), (0x8000000000000000,
                   0x80000000)):
        ok(b32(f32(F(xb))) == yb, f"as f32 {xb:#x}")
    ok(b32(f32(-1e-40)) == 0x800116C2 and b64(G(0x3DCCCCCD)) == 0x3FB99999A0000000, "as f32 / as f64")
    # P1-25: integer → float, one rounding.
    ok([b32(int_to_float(v, 32)) for v in (15, 1024, 16777217, 16777219, U32_MAX)] ==
       [0x41700000, 0x44800000, 0x4B800000, 0x4B800002, 0x4F800000], "u32 as f32")
    ok([b64(int_to_float(v, 64)) for v in ((1 << 53) + 1, (1 << 53) + 3, -((1 << 53) + 1), I64_MAX, -(1 << 63))] ==
       [0x4340000000000000, 0x4340000000000002, 0xC340000000000000, 0x43E0000000000000, 0xC3E0000000000000], "i64")
    ok([b64(int_to_float(v, 64)) for v in (TWO63, TWO63 + 1024, TWO63 + 1025, TWO63 - (1 << 31), U64_MAX)] ==
       [0x43E0000000000000, 0x43E0000000000000, 0x43E0000000000001, 0x43DFFFFFFFE00000, 0x43F0000000000000], "u64")
    ok(b32(int_to_float((1 << 60) + (1 << 36) + 1, 32)) == 0x5D800001, "u64 as f32, one rounding")
    # P1-33: the decay factor's pow, at the checklist's (elapsed, half-life) pairs.
    for el, h, pb in ((1.0, INF, 0x3FF0000000000000), (1.0, 5e-324, 0), (1e-6, 300.0, 0x3FEFFFFFFEC272D7),
                      (300.0, 300.0, 0x3FE0000000000000), (600.0, 300.0, 0x3FD0000000000000),
                      (322200.0, 300.0, 1), (322500.0, 300.0, 0)):
        ok(b64(mpfr_ref.pow(2.0, -el / h)) == pb, f"decay pow ({el}, {h})")
    ok(b32(f32(F(1))) == 0 and b32(f32(F(0x3FEFFFFFFEC272D7))) == 0x3F800000, "decay as f32")
    return n


# ── the grids' generator (rasayan's xorshift64*, as sharira's) ──

LOG2_10 = 3.321928094887362


class Rng:
    def __init__(self, seed):
        self.s = max(seed, 1)

    def next(self):
        x = self.s
        x ^= x >> 12
        x ^= (x << 25) & 0xFFFFFFFFFFFFFFFF
        x ^= x >> 27
        self.s = x
        return (x * 0x2545F4914F6CDD1D) & 0xFFFFFFFFFFFFFFFF

    def unit(self):
        """Uniform in [0, 1): the top 53 bits as a fraction."""
        return float(self.next() >> 11) * (1.0 / 9007199254740992.0)

    def int(self, lo, hi):
        return lo + self.next() % (hi - lo + 1)

    def uniform(self, lo, hi):
        return lo + (hi - lo) * self.unit()

    def choice(self, seq):
        return seq[self.int(0, len(seq) - 1)]

    def log_uniform(self, lo10, hi10):
        """Roughly 10^u, u uniform in [lo10, hi10): a binary exponent drawn uniformly over the binades, times a
        uniform mantissa in [1, 2); no transcendental."""
        lo = math.floor(lo10 * LOG2_10)
        hi = math.floor(hi10 * LOG2_10) - 1
        k = self.int(max(lo, -1074), min(hi, 1023))
        return (1.0 + self.unit()) * math.ldexp(1.0, k)

    def pick(self, xs):
        return xs[self.int(0, len(xs) - 1)]


# ── constants ──

def scalar_items():
    """[(item, {32: value, 64: value})] of the 27 scalar consts (classes f32, f64, integer), after proving every const
    item of the library code is covered: generated here (M0) or classified with the milestone that generates it."""
    items = rs.all_items()
    for it in items:
        if it["class"] not in rs.CONST_CLASSES:
            raise SystemExit(f"gen: {it['path']}: class {it['class']} is not one of {rs.CONST_CLASSES}")
        if (it["class"] in rs.SCALAR_CLASSES) != (it["milestone"] == "M0"):
            raise SystemExit(f"gen: {it['path']}: a {it['class']} item at milestone {it['milestone']}")
        if it["static"]:
            raise SystemExit(f"gen: {it['path']}: a static needs a rule")
    scalars = [it for it in items if it["class"] in rs.SCALAR_CLASSES]
    if scalars != rs.scalar_items():
        raise SystemExit("gen: rustsrc.scalar_items disagrees with the classes")
    vals = {w: rs.const_values(w) for w in (32, 64)}
    out = []
    for it in scalars:
        v = {w: vals[w][it["path"]] for w in (32, 64)}
        if isinstance(v[32], tuple):
            raise SystemExit(f"gen: {it['path']}: a tuple const needs a rule")
        out.append((it, v))
    bases = [rs.cyr_base(it) for it, _ in out]
    if len(set(bases)) != len(bases):
        raise SystemExit("gen: two constants map to one Cyrius name")
    by_class = collections.Counter(it["class"] for it in items)
    if len(items) != rs.SPEC_FACTS["items"] or dict(by_class) != rs.SPEC_FACTS["classes"]:
        raise SystemExit(f"gen: the spec's const items are {len(items)} by class {dict(by_class)}, not rustsrc's "
                         f"frozen {rs.SPEC_FACTS['items']} by class {rs.SPEC_FACTS['classes']}")
    return out


# The modules whose `Self(lit)` newtype consts are generated now: each joins when its part lands (types at M1a part 3).
NEWTYPE_MODULES = ("types",)


def newtype_items():
    """[(item, {32: value, 64: value})] of the newtype consts of NEWTYPE_MODULES (`Normalized01::HALF`, …): a newtype of
    one float is that float in the port (ADR 009 row 37), so each const is a typed float global at each tier, as an
    f32 scalar const is."""
    vals = {w: rs.newtype_values(w) for w in (32, 64)}
    return [(it, {w: vals[w][it["path"]] for w in (32, 64)}) for it in rs.all_items()
            if it["class"] == "newtype" and it["module"] in NEWTYPE_MODULES]


def deferred_items():
    """The const items generated with their modules (tables, newtypes, asserts, the duration, the classifiers), each
    with its milestone; the newtype consts of NEWTYPE_MODULES are generated already."""
    return [it for it in rs.all_items() if it["class"] not in rs.SCALAR_CLASSES
            and not (it["class"] == "newtype" and it["module"] in NEWTYPE_MODULES)]


def core_items():
    """The core constants the library code names (rustsrc.core_constants), then `i64::MAX`, as dicts: `rust`
    ('f32::MAX'), `path` ('core::f32::MAX', the rows' key), `base` ('CORE_MAX'), `kind` ('float' or 'int'), `value`
    and `bits` ({tier: …}: an f32 const has both tiers, its f64 tier's value being the f64 const of the same name; an
    f64 const has 64 alone; an int has 32 alone, the value), `doc`."""
    out = []
    for c in rs.core_constants():
        out.append({"rust": c["rust"], "path": c["path"], "base": c["cyr_base"], "kind": "float", "value": c["value"],
                    "bits": c["bits"], "doc": c["doc"]})
    ints = rs.core_int_constants()
    if set(ints) != {"i64::MAX"}:
        raise SystemExit(f"gen: core integer constants {sorted(ints)} need names")
    out.append({"rust": "i64::MAX", "path": "core::i64::MAX", "base": "CORE_I64_MAX", "kind": "int",
                "value": {32: ints["i64::MAX"]["value"]}, "bits": {}, "doc": "The largest value of an i64."})
    return out


def core_sites(rust):
    """`file:line` of each library-code site naming a core constant, in order; a line naming it twice says so."""
    sites = [s for c in rs.core_constants() if c["rust"] == rust for s in c["sites"]]
    sites = sites or rs.core_int_constants().get(rust, {}).get("sites", [])
    out = []
    for m, ln in sites:
        text = f"{rs.module_relpath(m)}:{ln}"
        if out and out[-1][0] == text:
            out[-1][1] += 1
        else:
            out.append([text, 1])
    return ", ".join(t if n == 1 else f"{t} (x{n})" for t, n in out)


def constants():
    """tests/golden/constants.tsv: every scalar const and every core constant bhava names, class A: an f32 const once
    per tier (`const` with a binary32 output, `const64` with a binary64 one), an f64 const (an f64 island) once at
    binary64 (`const64`), an integer once (`const`)."""
    m = g.Module("constants")
    for it, vals in scalar_items():
        vis = f"{it['vis']} {it['ty']}"
        if it["class"] == "f32":
            for t in TIERS:
                m.row(t.const_fn, "A", [g.s(it["path"])], [t.tok(vals[t.width])], f"{vis}, {t.ty} tier")
        elif it["class"] == "f64":
            m.row("const64", "A", [g.s(it["path"])], [g.f(vals[64])], f"{vis}, both tiers (an f64 island)")
        else:
            m.row("const", "A", [g.s(it["path"])], [i(vals[32])], vis)
    for it, vals in newtype_items():
        for t in TIERS:
            m.row(t.const_fn, "A", [g.s(it["path"])], [t.tok(vals[t.width])],
                  f"pub const {it['ty']} = {it['inner']} (a newtype of {it['inner_ty']}), {t.ty} tier")
    for c in core_items():
        if c["kind"] == "int":
            m.row("const", "A", [g.s(c["path"])], [i(c["value"][32])], f"Rust core's {c['rust']}")
            continue
        for w in sorted(c["bits"]):
            tok = g.gbits(c["bits"][w]) if w == 32 else g.fbits(c["bits"][w])
            fn_ = "const" if w == 32 else "const64"
            m.row(fn_, "A", [g.s(c["path"])], [tok], f"Rust core's {c['rust']}, f{w} tier")
    return m


def f32_literal(v):
    """A decimal whose Cyrius f32 initialization (P1-39) is exactly v, rounded once or through binary64."""
    if v != v or math.isinf(v):
        raise SystemExit(f"gen: no f32 literal for {v!r} (a typed f32 global takes no bit pattern without a warning)")
    for prec in range(1, 10):
        text = f"{v:.{prec - 1}e}"
        if g.bits32(f32(float(text))) == g.bits32(v):
            return rs.positional_literal(float(text)) if float(text) != 0 else ("-0.0" if g.bits32(v) >> 31 else "0.0")
    raise SystemExit(f"gen: no f32 literal for {v!r} (needs a bit pattern; port plan §6.1, P1-39)")


def f64_literal(v, b):
    """The shortest positional decimal that initializes v exactly, or, for a non-finite value or one whose decimal runs
    past 40 characters (f64::MAX), its bit pattern (bodh's form: a hex word into a typed f64 global keeps its bits)."""
    if v is not None and v == v and not math.isinf(v):
        lit = rs.positional_literal(v)
        if len(lit) <= 40:
            return lit
    return f"0x{b:016X}"


def wrap(prefix, text, width=120):
    """`text` as `#` comment lines of at most `width` columns: the first starts with `prefix`, the rest with `#   `."""
    out, line, fresh = [], prefix, True
    for word in text.split():
        cand = f"{line} {word}"
        if len(cand) > width and not fresh:
            out.append(line)
            line = f"#   {word}"
        else:
            line = cand
        fresh = False
    out.append(line)
    return out


def doc_lines(it):
    """The item's Rust doc comment as `#` lines (its plain `//` comments when it has none)."""
    lines = it["doc"] or it["comment"]
    return [f"# {d}".rstrip() if d.strip() else "#" for d in lines]


def constants_data():
    """src/constants.cyr: every scalar const and every core constant bhava names (D4 names; D1 values, written by the
    literal rule of port plan §6.1 and P1-39)."""
    out = ["# constants.cyr — bhava's constants, at both precisions (port plan §5 step 6; D1; ADR 012).", "#",
           "# GENERATED by scripts/oracle/gen.py from bhava 2.1.0's source (rust-old/, read as text). Do not edit.",
           f"# Regenerate: {REGENERATE}", "#",
           "# Every scalar const of the spec's library code, under its Rust doc comment. An f32 const has one value",
           "# per precision tier (D1): the f32 tier's `BHV_<MODULE>_<SCOPE>_<NAME>` is the nearest binary32 of its",
           "# decimal text (a typed f32 global: Cyrius took no `const K: f32` before 6.7.23), and the f64 tier's",
           "# `BHV64_…` the nearest binary64 of the same text. An f64 const belongs to an f64 island and is "
           "`BHV64_…` alone,",
           "# which both tiers read. An integer const is precision-free: one `const BHV_…`. MODULE is the path under",
           "# rust-old/src ('/' → '_', a directory's mod.rs its directory), SCOPE the impl type or fn, if any. Each",
           "# float is written as the shortest decimal that initializes it exactly (Cyrius has no exponent literals),",
           "# or as its bit pattern where it has no short decimal (f64::MAX, the infinities, NaN). A typed f32 global",
           "# rounds its decimal once, as rustc does (since cyrius 6.7.23; probe P1-39). Before, it rounded it to",
           "# binary64 first; gen.py's literal check proves that none of the spec's literals comes out differently.",
           "# tests/golden/constants.tsv pins every bit, and tests/parity_const.cyr replays it.", ""]
    for it, vals in scalar_items():
        out += doc_lines(it)
        scope = f", local to fn {it['fn']}" if it["fn"] else ""
        out.append(f"# Rust: {it['path']} ({it['vis']} {it['ty']}{scope}), rust-old/src/"
                   f"{rs.module_relpath(it['module'])}:{it['line']}")
        if it["class"] == "f32":
            out.append(f"var {rs.cyr_name(it, 32)}: f32 = {f32_literal(vals[32])};")
            out.append(f"var {rs.cyr_name(it, 64)}: f64 = {f64_literal(vals[64], g.bits(vals[64]))};")
        elif it["class"] == "f64":
            out.append(f"var {rs.cyr_name(it, 64)}: f64 = {f64_literal(vals[64], g.bits(vals[64]))};")
        else:
            out.append(f"const {rs.cyr_name(it, 32)} = {vals[32]};")
        out.append("")
    out += ["# The newtype consts of the modules that have landed: a newtype of one float is that float in the port",
            "# (ADR 009 row 37), so `Normalized01::HALF` is the typed f32 global BHV_TYPES_NORMALIZED01_HALF, with its",
            "# f64-tier twin, as an f32 scalar const is.", ""]
    for it, vals in newtype_items():
        out += doc_lines(it)
        out.append(f"# Rust: {it['path']} (pub const: {it['ty']} = {it['inner']}), rust-old/src/"
                   f"{rs.module_relpath(it['module'])}:{it['line']}")
        out.append(f"var BHV_{rs.cyr_base(it)}: f32 = {f32_literal(vals[32])};")
        out.append(f"var BHV64_{rs.cyr_base(it)}: f64 = {f64_literal(vals[64], g.bits(vals[64]))};")
        out.append("")
    out += ["# Rust core's constants that the library code names, one per tier: the nearest binary32 and binary64 of",
            "# core's own decimal text, as rustc rounds a literal (rustsrc.CORE_CONSTS; Rust 1.100.0's",
            "# library/core/src/num/f32.rs and f64.rs). An f32 const's f64 tier is the f64 const of the same name, so",
            "# `BHV64_CORE_MAX` is both f32::MAX's twin and f64::MAX.", ""]
    groups = {}
    for c in core_items():
        groups.setdefault(c["base"], []).append(c)
    for base, members in groups.items():
        out.append(f"# {members[0]['doc']}")
        for c in members:
            out += wrap(f"# Rust: {c['rust']}, at", core_sites(c["rust"]))
        if members[0]["kind"] == "int":
            out.append(f"const BHV_{base} = 0x{members[0]['value'][32]:X};")
            out.append("")
            continue
        b64 = {c["bits"][64] for c in members}
        if len(b64) != 1:
            raise SystemExit(f"gen: the core constants sharing BHV64_{base} differ")
        f32s = [c for c in members if 32 in c["bits"]]
        if f32s:
            out.append(f"var BHV_{base}: f32 = {f32_literal(f32s[0]['value'][32])};")
        out.append(f"var BHV64_{base}: f64 = {f64_literal(members[0]['value'][64], members[0]['bits'][64])};")
        out.append("")
    deferred = deferred_items()
    out += [f"# The other {len(deferred)} const items are generated with their modules (all {len(rs.all_items())} "
            "are proved covered), by milestone:"]
    by_ms = {}
    for it in deferred:
        by_ms.setdefault(it["milestone"], []).append(f"{it['path']} ({it['class']})")
    for ms in sorted(by_ms, key=lambda s: (int(re.match(r"M(\d+)", s).group(1)), s)):
        out += wrap(f"# {ms}:", ", ".join(by_ms[ms]))
    text = "\n".join(out).rstrip() + "\n"
    for line in text.split("\n"):
        if len(line) > 120:
            raise SystemExit(f"gen: constants.cyr line over 120 columns: {line}")
    return text


def parity_const():
    """tests/parity_const.cyr: the `const` / `const64` rows' dispatcher, one comparison per constant and tier."""
    out = ["# parity_const.cyr — the `const` and `const64` rows of tests/golden/constants.tsv, answered from",
           "# src/constants.cyr.", "#",
           "# GENERATED by scripts/oracle/gen.py. Do not edit. Regenerate: " + REGENERATE, "",
           "# 1 when the row named a constant and its outputs were filled, -1 for an unusable row, 0 for an unknown"
           " name.",
           "# tier is 32 (`const`: the f32 tier's float, or an integer) or 64 (`const64`: the f64 tier's float, or an",
           "# f64 island's).",
           "fn _par_const(tier): i64 {",
           "    if (_par_in_n != 1 || load64(_par_in_k) != 115) { return 0 - 1; }",
           "    var np = load64(_par_in_v);",
           "    var nl = load64(_par_in_l);"]

    def arm(tier, path, body):
        out.append(f"    if (tier == {tier} && _par_eq(np, nl, \"{path}\") == 1) {{")
        out.extend(f"        {b}" for b in body)
        out.append("        return 1;")
        out.append("    }")

    for it, _ in scalar_items():
        p = it["path"]
        if it["class"] == "f32":
            arm(32, p, [f"var c32: f32 = {rs.cyr_name(it, 32)};", "_par_got_g(load32(&c32));"])
        if it["class"] in ("f32", "f64"):
            arm(64, p, [f"var c64: f64 = {rs.cyr_name(it, 64)};", "_par_got_f(c64);"])
        else:
            arm(32, p, [f"_par_got_i({rs.cyr_name(it, 32)});"])
    for it, _ in newtype_items():
        arm(32, it["path"], [f"var c32: f32 = BHV_{rs.cyr_base(it)};", "_par_got_g(load32(&c32));"])
        arm(64, it["path"], [f"var c64: f64 = BHV64_{rs.cyr_base(it)};", "_par_got_f(c64);"])
    for c in core_items():
        if c["kind"] == "int":
            arm(32, c["path"], [f"_par_got_i(BHV_{c['base']});"])
            continue
        if 32 in c["bits"]:
            arm(32, c["path"], [f"var c32: f32 = BHV_{c['base']};", "_par_got_g(load32(&c32));"])
        arm(64, c["path"], [f"var c64: f64 = BHV64_{c['base']};", "_par_got_f(c64);"])
    out += ["    return 0;", "}"]
    for line in out:
        if len(line) > 120:
            raise SystemExit(f"gen: parity_const.cyr line over 120 columns: {line}")
    return "\n".join(out) + "\n"


# ── math ──

LITERAL = re.compile(r"(-?)(\d[\d_]*\.\d[\d_]*)(?:_*f(?:32|64))?")


def literal_text(arg):
    """The decimal text of a float literal argument (`-0.3`, `1_000.0_f32` → `1000.0`), or None."""
    m = LITERAL.fullmatch(arg.strip())
    return (m.group(1) + m.group(2).replace("_", "")) if m else None


def clamp_bounds():
    """[(lo text, hi text, widths, note)] of the clamps the math rows cover: every literal float pair of the spec's
    `.clamp(lo, hi)` calls (rustsrc.clamp_pairs; the reader does not infer the receiver's precision, so each pair runs
    at both widths, as sharira's does), then the two bounds that are constants: damping's `MAX_SUBSTEPS as f32`
    (1024.0, both tiers) and the bridges' `f64::MAX` (binary64 only). Each has lo <= hi: Rust panics otherwise."""
    out = []
    for (lo, hi, kind), sites in rs.clamp_pairs().items():
        if kind != "float":
            continue
        out.append((lo, hi, (32, 64), f"{len(sites)} site{'s' if len(sites) > 1 else ''}"))
    non = [c for c in rs.clamp_calls() if not c["literal"]]
    want = {("1.0", "MAX_SUBSTEPS as f32"), ("0.0", "f64::MAX"), ("lo", "hi")}
    if {tuple(c["args"]) for c in non} != want:
        raise SystemExit(f"gen: non-literal clamp bounds {sorted({tuple(c['args']) for c in non})} need a rule")
    substeps = [v for it, v in scalar_items() if it["path"] == "mood::damping::MAX_SUBSTEPS"][0][32]
    out.append(("1.0", f"{substeps}.0", (32, 64), "mood/damping.rs:66, 1.0 .. MAX_SUBSTEPS as f32"))
    out.append(("0.0", "f64::MAX", (64,), "psychology.rs:384, sociology.rs:201"))
    for lo, hi, widths, _ in out:
        for w in widths:
            if not bound_value(lo, w) <= bound_value(hi, w):
                raise SystemExit(f"gen: clamp({lo}, {hi}) has lo > hi")
    return out


def bound_value(text, width):
    """A clamp bound's value at a width: a literal as rustc rounds it, or `f64::MAX`."""
    if text == "f64::MAX":
        return sys.float_info.max
    return rs.decimal_to(text, width)


def clamp_or_triples():
    """[((lo, hi, default) texts, calls)] of the spec's `clamp_or(x, lo, hi, d)` and `clamp_or_f64(..)` calls
    (types.rs:277, :289) whose three bounds are literals, most frequent first; each triple runs at both widths."""
    counts = {}
    for c in rs.clamp_or_calls():
        if len(c["args"]) != 4:
            raise SystemExit(f"gen: {c['module']}:{c['line']}: clamp_or with {len(c['args'])} arguments")
        texts = tuple(literal_text(a) for a in c["args"][1:])
        if None not in texts:
            counts[texts] = counts.get(texts, 0) + 1
    order = sorted(counts, key=lambda k: (-counts[k], float(k[0]), float(k[1]), float(k[2])))
    if not order:
        raise SystemExit("gen: no clamp_or call with literal bounds")
    return [(k, counts[k]) for k in order]


# The library code's constant receivers (math-inventory): rustsrc finds the two literal ones; the other two are
# constant expressions, (1.0 + 5.0_f32) and (Emotion::ALL.len() as f32), whose values are exact.
CONST_RECEIVERS = {("traits/ocean", "5.0", "f32"), ("mood/types", "2.0", "f64")}


def receiver_check():
    """The spec's literal method receivers must be CONST_RECEIVERS, whose rows math_rows writes."""
    found = {(lit.module, lit.text, lit.suffix) for lit in rs.float_literals() if lit.receiver}
    if found != CONST_RECEIVERS:
        raise SystemExit(f"gen: the spec's literal method receivers are {sorted(found)}, not {sorted(CONST_RECEIVERS)}")


def math_rows():
    """Each Rust float method and float cast bhava's library code calls (math-inventory), in both tiers, over special
    values, bhava's ranges and seeded draws. Classes: A for the exact ones, B for sqrt and powi (one correctly rounded
    operation each, 0 ulp), C for the correctly rounded transcendentals. The f64 islands' own methods (sin, cos,
    rem_euclid, and the decay's 2.0f64.powf) are binary64 in both tiers and run once; the crossings `as f64` / `as f32`
    run once, from one format to the other."""
    receiver_check()
    m = g.Module("math")
    bounds = clamp_bounds()
    triples = clamp_or_triples()
    for t in TIERS:
        rng = Rng(SEED + t.width)
        R, T, w = t.rnd, t.tok, t.width
        fn = lambda name: f"{t.ty}::{name}"  # noqa: E731
        sp = t.specials()

        def draw(lo, hi):
            return R(rng.uniform(lo, hi))

        def draw_log(lo10, hi10):
            return R(rng.log_uniform(lo10, hi10))

        def mood():
            return draw(-1.5, 1.5) if rng.unit() < 0.8 else draw(-1.0, 1.0)

        # Bit tests and abs (A): every special, P1-06's patterns, mood components.
        extra = [t.from_bits(b) for b in ((0x7FFFFFFF, 0xFFFFFFFF, 0xFFC00001, 0x7F800002) if w == 32 else
                                         (0x7FFFFFFFFFFFFFFF, 0xFFFFFFFFFFFFFFFF, 0xFFF8000000000001,
                                          0x7FF0000000000002))]
        xs = sp + extra + [mood() for _ in range(60)] + [-draw_log(-6, 6) for _ in range(40)]
        for x in xs:
            m.row(fn("abs"), "A", [T(x)], [T(rabs(t, x))])
            m.row(fn("is_nan"), "A", [T(x)], [g.b(x != x)])
            m.row(fn("is_finite"), "A", [T(x)], [g.b(math.isfinite(x))])
            m.row(fn("is_infinite"), "A", [T(x)], [g.b(math.isinf(x))])

        # min / max (A): every ordered pair of specials, `.max(0.0)` / `.max(0.01)` / `.min(1.0)` shapes, mood draws.
        pairs = [(a, b) for a in sp for b in sp]
        pairs += [(x, R(c)) for x in sp for c in (0.01, 0.1)]
        pairs += [(mood(), mood()) for _ in range(250)] + [(mood(), R(rng.pick([0.0, 0.01, 1.0, 2.0])))
                                                           for _ in range(50)]
        for a, b in pairs:
            m.row(fn("min"), "A", [T(a), T(b)], [T(rmin(a, b))])
            m.row(fn("max"), "A", [T(a), T(b)], [T(rmax(a, b))])

        # clamp (A): every bound pair, at its edges and over the specials, then mood-range draws.
        mine = [(lo, hi, note) for lo, hi, ws, note in bounds if w in ws]
        for lo_t, hi_t, note in mine:
            lo, hi = bound_value(lo_t, w), bound_value(hi_t, w)
            for x in sp + [lo, hi, t.next_down(lo), t.next_up(lo), t.next_down(hi), t.next_up(hi)]:
                m.row(fn("clamp"), "A", [T(x), T(lo), T(hi)], [T(rclamp(x, lo, hi))], f"clamp({lo_t}, {hi_t}), {note}")
        for _ in range(250):
            lo_t, hi_t, note = rng.pick(mine)
            lo, hi = bound_value(lo_t, w), bound_value(hi_t, w)
            x = draw(lo - 0.25 * (hi - lo + 1), hi + 0.25 * (hi - lo + 1)) if hi_t != "f64::MAX" else draw(-2.0, 2.0)
            m.row(fn("clamp"), "A", [T(x), T(lo), T(hi)], [T(rclamp(x, lo, hi))], f"clamp({lo_t}, {hi_t})")

        # clamp_or (A): every literal (lo, hi, default) triple of the spec, over the specials and its edges, then draws.
        for (lo_t, hi_t, d_t), count in triples:
            lo, hi, d = (rs.decimal_to(x, w) for x in (lo_t, hi_t, d_t))
            for x in sp + [lo, hi, t.next_down(lo), t.next_up(hi)]:
                m.row(fn("clamp_or"), "A", [T(x), T(lo), T(hi), T(d)], [T(rclamp_or(x, lo, hi, d))],
                      f"clamp_or(x, {lo_t}, {hi_t}, {d_t}), {count} site{'s' if count > 1 else ''}")
        for _ in range(150):
            (lo_t, hi_t, d_t), _ = rng.pick(triples)
            lo, hi, d = (rs.decimal_to(x, w) for x in (lo_t, hi_t, d_t))
            x = draw(lo - 0.5, hi + 0.5)
            m.row(fn("clamp_or"), "A", [T(x), T(lo), T(hi), T(d)], [T(rclamp_or(x, lo, hi, d))],
                  f"clamp_or(x, {lo_t}, {hi_t}, {d_t})")

        # sqrt (B): vector lengths over mood sums of squares, energy's sqrt(Emotion::ALL.len() as f32) = sqrt(6.0).
        xs = sp + [R(v) for v in (6.0, 3.0, 10.0, 1e6, 0.25, 2.0 ** -20)] + [t.next_up(1.0), t.next_down(1.0)]
        for x in xs:
            m.row(fn("sqrt"), "B", [T(x)], [T(rsqrt(t, x))], "sqrt(6.0): energy.rs:223" if x == 6.0 else None)
        for _ in range(220):
            x = draw(0.0, 6.0) if rng.unit() < 0.5 else draw_log(-8, 8)
            m.row(fn("sqrt"), "B", [T(x)], [T(rsqrt(t, x))])

        # ceil (A): damping's sub-step count, `(dt / h_max).ceil()` (mood/damping.rs:66), about whole numbers.
        xs = list(sp)
        for k in (0.0, 1.0, 2.0, 3.0, 1023.0, 1024.0, 1025.0, 2.0 ** 22, 2.0 ** 23, 2.0 ** 24):
            xs += [R(k), t.next_up(R(k)), t.next_down(R(k)), R(k + 0.5), R(-k), t.next_down(R(-k)), R(-k - 0.5)]
        xs += [draw(0.0, 1100.0) for _ in range(150)] + [draw_log(-3, 6) for _ in range(50)]
        for x in xs:
            m.row(fn("ceil"), "A", [T(x)], [T(rceil(x))])

        # round (A): `(v * 2.0).round()` (traits/kind.rs:237) and `(diff as f32 * rate).round()` (profile.rs:266),
        # about every half, and P1-12's values.
        p12 = [t.from_bits(b) for b in (0x3EFFFFFF, 0xBEFFFFFF, 0x3F000001, 0x3F7FFFFF, 0x4B000001, 0x4A800001)] \
            if w == 32 else [t.next_down(0.5), -t.next_down(0.5), t.next_up(0.5), 2.0 ** 52 + 1, 2.0 ** 51 + 0.5]
        xs = sp + p12
        for k in range(-5, 6):
            h = R(k + 0.5)
            xs += [h, t.next_up(h), t.next_down(h)]
        xs += [R(mood() * 2.0) for _ in range(150)]
        xs += [R(R(float(rng.int(-4, 4))) * draw(0.0, 1.0)) for _ in range(100)]
        for x in xs:
            m.row(fn("round"), "A", [T(x)], [T(rround(x))])

        # copysign (A): microexpr's `leak_factor.copysign(felt)` (microexpr.rs:90), every sign source, NaN magnitudes.
        mags = [R(0.3), 1.0, 0.0, -0.0, INF, t.qnan, t.qnan_neg, -1.5]
        for x in mags:
            for s in sp:
                m.row(fn("copysign"), "A", [T(x), T(s)], [T(rcopysign(t, x, s))])
        for _ in range(150):
            x, s = draw(0.0, 1.0), draw(-1.0, 1.0)
            m.row(fn("copysign"), "A", [T(x), T(s)], [T(rcopysign(t, x, s))])

        # powi(2) (B): mood history's variance, `(s.deviation - mean).powi(2)` (mood/history.rs:164), P1-19's values.
        p19 = [t.from_bits(b) for b in (0x3F8CCCCD, 0x60AD78EC, 0x19416D9A, 0x1A111234, 0x3F800001)] if w == 32 \
            else [1.1, 1e160, 1e-170, 3e-162, t.next_up(1.0)]
        for x in sp + p19 + [R(R(draw(0.0, 2.0)) - R(draw(0.0, 2.0))) for _ in range(150)] + \
                [draw_log(-20, 20) * rng.pick([1.0, -1.0]) for _ in range(70)]:
            m.row(fn("powi"), "B", [T(x), i(2)], [T(powi(t, x, 2))])

        # mix (A, ADR 016): mood's blend, `a + (b - a) * t` exact and rounded once: the specials, mood draws, values
        # about the whole range against each other, and MIX_HARD. Its draws have a generator of their own.
        own = Rng(SEED + 9000 + w)

        def wide():
            e = own.int(0, 2 ** (w - t.mant) - 2) if own.unit() < 0.7 else own.int(0, 3)
            b = e << (t.mant - 1) | own.int(0, (1 << (t.mant - 1)) - 1)
            return t.from_bits(b | (t.sign if own.unit() < 0.5 else 0))

        def part():
            k = own.unit()
            return R(own.uniform(0.0, 1.0)) if k < 0.5 else R(own.int(0, 16) / 16.0) if k < 0.8 else \
                R(own.log_uniform(-30, 0)) if k < 0.9 else 1.0

        three = [tuple(t.from_bits(b) for b in bs) for bs in MIX_HARD[w]]
        three += [(x, y, u) for x in sp for y in sp for u in (0.0, R(0.3), 1.0)]
        three += [(R(own.uniform(-1.0, 1.0)), R(own.uniform(-1.0, 1.0)), part()) for _ in range(600)]
        three += [(wide(), wide(), part()) for _ in range(600)]
        for a, b, u in three:
            m.row(fn("mix"), "A", [T(a), T(b), T(u)], [T(rmix(t, a, b, u))])

        # fade (A, ADR 017): what is left of a mood after so many half-lives, exact and rounded once: the specials,
        # mood draws, ends that are opposite or nearly cancel, and values about the whole range.
        times = fade_times(own)
        for k, (h, r) in enumerate(times):
            near = R(own.uniform(-1.0, 1.0))
            share = float(fade_share(Fraction(h))[0]) if 0.0 < h < 50.0 else 0.5
            ends = [(R(own.uniform(-1.0, 1.0)), 0.0), (R(own.uniform(-1.0, 1.0)), R(own.uniform(-1.0, 1.0))),
                    (0.5, -0.5), (1.0, -1.0), (near, R(near * share / (share - 1.0)) if share != 1.0 else near),
                    (wide(), wide()), (wide(), 0.0)]
            ends += [(sp[(k + j) % len(sp)], sp[(k + 3 * j) % len(sp)]) for j in range(4)]
            for a, b in ends:
                m.row(fn("fade"), "A", [T(a), T(b), g.f(h), g.f(r)], [T(rfade(t, a, b, h, r))])

        # total_cmp (A): its key order (P1-16's patterns) and the comparison (mood/memory.rs:92 and :173).
        keyed = [t.from_bits(b) for b in ((0xFFC00000, 0xFF800000, 0xBF800000, 0x80000001, 0x7F800001, 0x7FC00001)
                                          if w == 32 else (0xFFF8000000000000, 0xFFF0000000000000,
                                                           0x8000000000000001, 0x7FF0000000000001, 0x7FF8000000000001))]
        for x in sp + keyed + [mood() for _ in range(80)]:
            m.row(fn("total_cmp_key"), "A", [T(x)], [i(total_key(t, x))])
        for a, b in [(a, b) for a in sp for b in sp] + [(mood(), mood()) for _ in range(200)] + \
                [(x, x) for x in keyed]:
            m.row(fn("total_cmp"), "A", [T(a), T(b)], [i(total_cmp(t, a, b))])

        # partial_cmp (A): the comparators' `partial_cmp(..).unwrap_or(Equal)` (None is `n:`; the call site maps it).
        for a, b in [(a, b) for a in sp for b in sp] + [(mood(), mood()) for _ in range(200)]:
            c = partial_cmp(a, b)
            m.row(fn("partial_cmp"), "A", [T(a), T(b)], [g.NONE if c is None else i(c)])

        # exp (C): energy's (-1/tau).exp() and performance, physiology's (-v·0.7).exp() and (-s·0.4).exp(), proximity's
        # (-3·d/r).exp(); actr's (-lambda·elapsed).exp(), the logistic curve, intuition's sigmoid, microbiology's
        # pressure (the f64 islands); the subnormal and overflow ends.
        ends = ([-103.97208, -103.98, -87.33655, 88.72283, 88.7229, -1e-7, -2.0 ** -25, -2.0 ** -24] if w == 32 else
                [-745.1332191019411, -745.2, -708.4, 709.78, 709.8, -1e-17, -6.43e-9, -1e-300])
        xs = sp + [R(v) for v in ends]
        xs += [R(-1.0 / R(tau)) for tau in (60.0, 15.0, 1.0, 7.0, 42.0)]
        for _ in range(300):
            k = rng.int(0, 5)
            if k == 0:
                x = R(-1.0 / draw(0.5, 120.0))
            elif k == 1:
                x = R(-4.0 * draw(-1.5, 1.5))
            elif k == 2:
                x = R(R(-draw(0.0, 10.0)) * R(rng.pick([0.7, 0.4])))
            elif k == 3:
                x = R(R(-3.0 * draw(0.0, 5.0)) / draw(0.1, 5.0))
            elif k == 4:
                x = R(-R(R(0.6931471805599453 / draw(1.0, 1e6)) * draw(0.0, 1e7)))
            else:
                x = R(-R(draw(0.1, 20.0) * R(draw(-10.0, 10.0) - draw(-10.0, 10.0))))
            xs.append(x)
        xs += [draw(-20.0, 20.0) for _ in range(200)] + [-draw_log(-8, 2.5) for _ in range(200)]
        for x in xs:
            m.row(fn("exp"), "C", [T(x)], [T(t.exp(x))])

        # ln (C): the constant receivers 5.0f32.ln() (traits/ocean.rs:135) and (1.0 + 5.0_f32).ln() (physiology.rs:157),
        # entropy's p.ln() over count ratios (affective.rs:91, traits/ocean.rs:132), (1.0 + v).ln(), actr's n.ln() and
        # age.ln(), the heart rate's hr.ln() (the f64 islands).
        xs = sp + [R(v) for v in (5.0, 6.0, 20.0, 1.0 + 2.0 ** -20, 1.0 - 2.0 ** -20, 0.1, 10.0, 1e-30, 1e30)]
        notes = {5.0: "5.0f32.ln(): traits/ocean.rs:135", 6.0: "(1.0 + 5.0_f32).ln(): physiology.rs:157"}
        xs += [R(R(float(c)) / R(float(n))) for n in (5, 15) for c in range(1, n + 1)]
        for _ in range(250):
            k = rng.int(0, 3)
            if k == 0:
                x = R(1.0 + draw(0.0, 10.0))
            elif k == 1:
                x = R(float(rng.int(1, 1000000)))
            elif k == 2:
                x = draw(20.0, 1000.0)
            else:
                x = draw(0.0, 1.0)
            xs.append(x)
        xs += [draw_log(-30, 30) for _ in range(250)] + [draw(0.5, 2.0) for _ in range(100)]
        for x in xs:
            m.row(fn("ln"), "C", [T(x)], [T(t.log(x))], notes.get(x) if not math.isnan(x) else None)

        # powf (C): environment's `wind_kmh.powf(0.16)` (environment.rs:228, wind_kmh >= 4.8) and intuition's geometric
        # mean `product.powf(1.0 / count as f32)` (intuition.rs:457, count 1 ... 3), with C99 Annex F's specials and
        # IEEE 754-2019's signaling NaNs (rpow: pow(sNaN, ±0) and pow(+1, sNaN) are a quiet NaN, not 1); the f64 tier
        # runs them at binary64.
        p016 = R(rs.decimal_to("0.16", w))
        recips = [R(1.0 / R(float(c))) for c in (1, 2, 3)]
        exps = [0.0, -0.0, 0.5, 1.0, p016, recips[2], 2.0, -1.0, -0.5, 3.0, INF, -INF, t.qnan, t.snan]
        bases = sp + [R(v) for v in (4.8, 10.0, 0.001, 0.2, 7.5, 100.0)]
        for a in bases:
            for b in exps:
                m.row(fn("powf"), "C", [T(a), T(b)], [T(rpow(t, a, b))])
        # The signaling rule on two more sNaN patterns, the negative one and the largest payload, so a port that
        # handled only the +sNaN of the grid fails: pow(sNaN, ±0) and pow(+1, sNaN) for each (M0 part 2a re-verify).
        for pat in ((0xFF800001, 0x7FBFFFFF) if t.width == 32 else (0xFFF0000000000001, 0x7FF7FFFFFFFFFFFF)):
            s = NaNBits(pat, t.width)
            for a, b in ((s, 0.0), (s, -0.0), (1.0, s)):
                m.row(fn("powf"), "C", [T(a), T(b)], [T(rpow(t, a, b))], "pow with a signaling NaN")
        for _ in range(300):
            kmh = R(draw(0.0, 60.0) * R(3.6))
            kmh = kmh if kmh >= R(4.8) else R(4.8)
            m.row(fn("powf"), "C", [T(kmh), T(p016)], [T(rpow(t, kmh, p016))], "wind_kmh.powf(0.16)")
        for _ in range(300):
            count = rng.int(1, 3)
            prod = 1.0
            for _ in range(count):
                prod = R(prod * draw(0.0, 1.0))
            e = recips[count - 1]
            m.row(fn("powf"), "C", [T(prod), T(e)], [T(rpow(t, prod, e))], f"product.powf(1.0 / {count})")

        # Float → integer casts (A): `as i8` after round (traits/kind.rs:237, traits/profile.rs:266) and `as u32`
        # (mood/damping.rs:66 after ceil and clamp, microexpr.rs:84), P1-08's values and the saturation ends.
        p08 = [R(v) for v in (127.5, 128.0, 256.0, -128.5, -129.0, -300.0, 2.0, -2.0, -0.9, -3.5, 72.5, 500.0,
                              1024.0, 2.0 ** 32, 1e10, 127.0, -128.0, 4294967040.0, 0.999)]
        if w == 32:
            p08.append(t.from_bits(0x43F9FFFF))
        else:
            p08 += [4294967295.0, 4294967295.5, 4294967296.0, 127.99999999999999, -128.99999999999997]
        xs = sp + p08 + [draw(-300.0, 300.0) for _ in range(100)] + [draw_log(-2, 11) for _ in range(60)]
        for x in xs:
            m.row(fn("as_i8"), "A", [T(x)], [i(as_int(x, -128, 127))])
            m.row(fn("as_u32"), "A", [T(x)], [i(as_int(x, 0, U32_MAX))])
        for _ in range(120):
            x = rround(R(mood() * 2.0)) if rng.unit() < 0.5 else rround(R(R(float(rng.int(-4, 4))) * draw(0.0, 1.0)))
            m.row(fn("as_i8"), "A", [T(x)], [i(as_int(x, -128, 127))], "after round")
        for _ in range(80):
            x = rclamp(rceil(R(draw(0.0, 5000.0) / draw_log(-5, 1.7))), 1.0, 1024.0)
            m.row(fn("as_u32"), "A", [T(x)], [i(as_int(x, 0, U32_MAX))], "damping's step count")

        # Integer → float casts (A): `n as f32` in the f32 tier, `n as f64` in the f64 tier (whose twin it is): lengths
        # and counts (usize, u32), i8 trait levels, i64 durations, u64 evidence counts; one rounding, ties to even. A
        # usize or u64 count at or past 2^63 has no f32 helper (none in 2.1.0's library code), so its `as f32` rows stop
        # below 2^63; `as f64` covers the whole range (_bhv64_of_u64).
        edges = [0, 1, 2, 3, 15, 64, 1024, 2 ** 24 - 1, 2 ** 24, 2 ** 24 + 1, 2 ** 24 + 3, 2 ** 31, U32_MAX,
                 2 ** 53 - 1, 2 ** 53, 2 ** 53 + 1, 2 ** 53 + 3, 2 ** 54 + 2 ** 30 + 1, 2 ** 60 + 2 ** 36 + 1, I64_MAX]
        big = [TWO63, TWO63 + 1024, TWO63 + 1025, TWO63 - 2 ** 31, U64_MAX, U64_MAX - 2 ** 39]
        for n in range(-128, 128):
            m.row(f"i8::as_{t.ty}", "A", [i(n)], [T(int_to_float(n, w))])
        for n in [e for e in edges if e <= U32_MAX] + [rng.int(0, U32_MAX) for _ in range(80)]:
            m.row(f"u32::as_{t.ty}", "A", [i(n)], [T(int_to_float(n, w))])
        for n in edges + [-e for e in edges] + [-(1 << 63)] + [rng.int(-(1 << 63), I64_MAX) for _ in range(80)] + \
                [rng.int(-2 ** 45, 2 ** 45) for _ in range(40)]:
            m.row(f"i64::as_{t.ty}", "A", [i(n)], [T(int_to_float(n, w))])
        for ty in ("u64", "usize"):
            hi = I64_MAX if w == 32 else U64_MAX
            for n in edges + (big if w == 64 else []) + [rng.int(0, hi) for _ in range(80)] + \
                    [rng.int(0, 100000) for _ in range(20)]:
                m.row(f"{ty}::as_{t.ty}", "A", [i(n)], [T(int_to_float(n, w))])

    # ── the f64 islands (binary64 in both tiers) ──
    rng = Rng(SEED + 1)
    F, sp = T64.tok, T64.specials()
    tau = math.tau

    # The decay half-life (C): `2.0f64.powf(-elapsed / self.decay_half_life_secs)` (mood/types.rs:338): elapsed from
    # microseconds (`us as f64 / 1_000_000.0`), half-lives about the default 300 s, the guards' ends (h = +inf gives
    # 2^-0 = 1, a subnormal h 2^-inf = +0), and the exponent's own ends; P1-33's pairs.
    decay_out = []
    exps = [0.0, -0.0, -1.0, -0.5, -1022.0, -1074.0, -1074.5, -1075.0, -1076.0, -INF, -2.0 ** -60, -5e-324]
    for e in exps:
        decay_out.append(rpow(T64, 2.0, e))
        m.row("f64::powf", "C", [F(2.0), F(e)], [F(decay_out[-1])], "the decay factor 2^e")
    pairs = [(1.0, INF), (1.0, 5e-324), (1e-6, 300.0), (300.0, 300.0), (600.0, 300.0), (322200.0, 300.0),
             (322500.0, 300.0)]
    for _ in range(400):
        us = rng.int(1, 10 ** rng.int(1, 13))
        h = rng.pick([300.0, 300.0, 1.0, 60.0, 86400.0, rng.log_uniform(0, 7)])
        pairs.append((us / 1_000_000.0, h))
    for el, h in pairs:
        e = -el / h
        decay_out.append(rpow(T64, 2.0, e))
        m.row("f64::powf", "C", [F(2.0), F(e)], [F(decay_out[-1])], f"2.0f64.powf(-{el!r} / {h!r})")

    # sin and cos (C): rhythm's TAU·t / period + offset with t a Unix timestamp (rhythm.rs:91-92), the biorhythm's
    # TAU·elapsed / period (:239-240), the seasonal TAU·(day - peak) / year (:164-168), circadian's
    # TAU·(h - 10) / 24 and TAU·(h - 14) / 12 (circadian.rs:162, :165); the specials, wide bands and large arguments.
    trig_out = []
    args = sp + [math.pi, math.pi / 2, math.pi / 4, tau, 1e6, 1e22, 2.0 ** 1023, 1e-300]
    for _ in range(150):
        t = float(rng.int(1_500_000_000, 2_000_000_000))
        period = rng.pick([86400.0, 604800.0, 3600.0, 1.0, 60.0, 2592000.0, rng.log_uniform(0, 8)])
        args.append(tau * t / period + rng.uniform(-math.pi, math.pi))
        args.append(tau * (rng.int(0, 10 ** 12) / 1000.0) / max(period, 1.0))
    for _ in range(100):
        args.append(tau * (float(rng.int(0, 365)) - rng.uniform(0.0, 365.0)) / 365.25)
        h = rng.uniform(0.0, 24.0)
        args += [tau * (h - 10.0) / 24.0, tau * (h - 14.0) / 12.0]
    args += [rng.uniform(-10.0, 10.0) for _ in range(150)] + [rng.log_uniform(-8, 12) * rng.pick([1.0, -1.0])
                                                               for _ in range(100)]
    for x in args:
        s, c = T64.sin(x), T64.cos(x)
        trig_out += [s, c]
        m.row("f64::sin", "C", [F(x)], [F(s)])
        m.row("f64::cos", "C", [F(x)], [F(c)])

    # rem_euclid (A): circadian's shifted.rem_euclid(24.0) (circadian.rs:145) and atomic_time's
    # hours.rem_euclid(24.0) (atomic_time.rs:180), P1-14's values; the specials against every divisor kind.
    xs = sp + [T64.from_bits(b) for b in (0xBCF0000000000000, 0xBCE0000000000000, 0x8000000000000001,
                                          0x4037FFFFFFFFFFFF, 0xC037FFFFFFFFFFFF)]
    xs += [25.0, -1.0, -24.0, 48.0, -1e-300, -(2.0 ** -52), 24.0, 23.999999999999996, 1e300, -1e300]
    xs += [rng.uniform(-16.0, 38.0) for _ in range(200)] + [rng.log_uniform(-6, 12) * rng.pick([1.0, -1.0])
                                                             for _ in range(150)]
    xs += [rng.int(-10 ** 12, 10 ** 12) / 1000.0 / 3600.0 for _ in range(100)]
    for x in xs:
        m.row("f64::rem_euclid", "A", [F(x), F(24.0)], [F(rem_euclid(x, 24.0))])
    for x in sp[:16] + [T64.qnan, 5.5, -5.5, 1e300]:
        for d in (0.0, -0.0, INF, -INF, T64.qnan, -24.0, 3.0, 1.0, 5e-324):
            m.row("f64::rem_euclid", "A", [F(x), F(d)], [F(rem_euclid(x, d))])

    # The crossings (A): Rust's `x as f64` / `f64::from(x)` from f32 (exact; circadian.rs:144, preference.rs:275, the
    # bridges) and `x as f32` from f64 (one rounding to nearest even; 28 sites: the bridges, the decay factor, rhythm's
    # and circadian's waves, belief's ratios), P1-24's values.
    rng = Rng(SEED + 2)
    for x in T32.specials() + [f32(0.1), f32(1.0 / 3.0), T32.from_bits(0x3DCCCCCD)] + \
            [f32(rng.uniform(-1.5, 1.5)) for _ in range(100)] + [f32(rng.log_uniform(-40, 38)) for _ in range(60)]:
        m.row("f32::as_f64", "A", [T32.tok(x)], [g.f(x) if x == x else T64.tok(NAN)])
    xs = T64.specials() + [T64.from_bits(b) for b in (0x47EFFFFFEFFFFFFF, 0x47EFFFFFF0000000, 0xC7EFFFFFF0000000,
                                                      0x36A0000000000000, 0xB6A0000000000000, 0x36A8000000000000,
                                                      0x3690000000000000, 0x380FFFFFC0000000, 0x380FFFFFE0000000,
                                                      0x3FB999999999999A)]
    xs += [-1e300, -1e-50, -1e-40, 0.1, 1.0 / 3.0, F32_MAX, 3.4028235677973366e38, 3.402823669209385e38, 1e-46, 7e-46]
    xs += decay_out[::3] + trig_out[::4]
    xs += [rng.uniform(0.0, 1.0) / rng.uniform(0.5, 1.0) for _ in range(100)]
    xs += [rng.log_uniform(-46, 39) * rng.pick([1.0, -1.0]) for _ in range(200)]
    for x in xs:
        m.row("f64::as_f32", "A", [F(x)], [T32.tok(f32(x))])
    return m


# ── midpoints: the binary32 arguments a narrowing's tie-break decides ──

MIDPOINTS32 = HERE / "midpoints32.tsv"
# name → (the row's fn, MPFR's name, the binary64 reference, the binary32 reference).
MID_FNS = {"exp": ("f32::exp", "exp", mpfr_ref.exp, mpfr_ref.expf),
           "ln": ("f32::ln", "log", mpfr_ref.log, mpfr_ref.logf),
           "powf": ("f32::powf", "pow", mpfr_ref.pow, mpfr_ref.powf)}
# Each scan's key (a function, or powf at one exponent's binary32 bits) and the arguments it walks: every finite
# binary32 for exp, every positive finite one (subnormals included, +0 not) for ln and for powf's base.
MID_SCANS = {"exp": 2 * 255 * (1 << 23), "ln": 0x7F7FFFFF, "powf@0x3e23d70a": 0x7F7FFFFF,
             "powf@0x3eaaaaab": 0x7F7FFFFF}


def read_lf(path):
    """A committed input's text: UTF-8, LF only (a CR is refused, never translated)."""
    text = path.read_bytes().decode("utf-8")
    if "\r" in text:
        raise SystemExit(f"gen: {path} has a CR byte; its lines end in LF only")
    return text


def midpoints32():
    """Probe P2's list (scripts/oracle/midpoints32.tsv), checked: [(name, [binary32 arguments], binary64 bits, binary32
    bits, plain narrowing's bits, side)] for every binary32 argument of the f32 tier's narrowed functions whose
    correctly rounded binary64 result is exactly a binary32 midpoint, the only arguments where a narrowing of that
    binary64 needs a tie-break. For each row: the listed binary64 is MPFR's and a binary32 midpoint; the
    listed binary32 is MPFR's correctly rounded binary32 and the midpoint's neighbour on the exact value's side, which
    the tiny quotient (v − y) / ulp(y), at 512 and 256 bits, gives (non-zero, below one half, one sign at both
    precisions); and the listed plain narrowing (`f32_from(y)`, ties to even, `right` or `wrong`) is what ties to even
    give. Each scan's row count and argument count must match its `count` line, and powf's exponents must be bhava's
    (0.16 and 1/3 as binary32), so a stale or mistyped list stops gen."""
    out, counts = [], {}
    p016, third = rs.decimal_to("0.16", 32), f32(1.0 / 3.0)
    exps = {"0x3e23d70a": p016, "0x3eaaaaab": third}
    if {k: g.bits32(v) for k, v in exps.items()} != {k: int(k, 16) for k in exps}:
        raise SystemExit("gen: midpoints32.tsv: bhava's powf exponents are not 0x3e23d70a and 0x3eaaaaab")
    for line in read_lf(MIDPOINTS32).split("\n"):
        if not line or line.startswith("#"):
            continue
        f = line.split("\t")
        if f[0] == "count":
            if len(f) != 4 or f[1] in counts:
                raise SystemExit(f"gen: midpoints32.tsv: bad count line {line!r}")
            counts[f[1]] = (int(f[2]), int(f[3]))
            continue
        if len(f) != 5 or f[0] not in MID_FNS or f[4] not in ("right", "wrong"):
            raise SystemExit(f"gen: midpoints32.tsv: bad row {line!r}")
        name, argtext, ytext, rtext, plain_text = f
        _, mname, ref64, ref32 = MID_FNS[name]
        abits = [int(a, 16) for a in argtext.split(",")]
        args = [g.from_bits32(b) for b in abits]
        key = name if name != "powf" else f"powf@{argtext.split(',')[1]}"
        if len(args) != (2 if name == "powf" else 1) or (name == "powf" and args[1] != exps.get(argtext.split(",")[1])):
            raise SystemExit(f"gen: midpoints32.tsv: {line!r} is not one of bhava's calls")
        if not all(math.isfinite(a) for a in args) or (name != "exp" and not args[0] > 0):
            raise SystemExit(f"gen: midpoints32.tsv: {line!r} is outside its scan")
        y, yb, rb = ref64(*args), int(ytext, 16), int(rtext, 16)
        if g.bits(y) != yb:
            raise SystemExit(f"gen: midpoints32.tsv: {name}({argtext}) is 0x{g.bits(y):016x} at binary64, not {ytext}")
        near = f32(y)  # a midpoint rounds to one of its two binary32 neighbours; the other is one step toward y
        other = T32.next_up(near) if near < y else T32.next_down(near)
        if near == y or Fraction(near) + Fraction(other) != 2 * Fraction(y):
            raise SystemExit(f"gen: midpoints32.tsv: {name}({argtext}) = {ytext} is not a binary32 midpoint")
        r = ref32(*args)
        if g.bits32(r) != rb:
            raise SystemExit(f"gen: midpoints32.tsv: {name}({argtext}) lists {rtext}, MPFR gives 0x{g.bits32(r):08x}")
        q512, q256 = mpfr_ref.excess(mname, args, y, 512), mpfr_ref.excess(mname, args, y, 256)
        if q512 == 0 or (q512 > 0) != (q256 > 0) or not abs(q512) < 0.5:
            raise SystemExit(f"gen: midpoints32.tsv: {name}({argtext}): the side (v - y) / ulp(y) = {q512!r} decides "
                             f"nothing")
        if (Fraction(r) > Fraction(y)) != (q512 > 0):
            raise SystemExit(f"gen: midpoints32.tsv: {name}({argtext}): 0x{rb:08x} is not the neighbour on the exact "
                             f"value's side")
        plain = g.bits32(near)
        if (plain != rb) != (plain_text == "wrong"):
            raise SystemExit(f"gen: midpoints32.tsv: {name}({argtext}): plain narrowing gives 0x{plain:08x}, so it is "
                             f"{'wrong' if plain != rb else 'right'}, not {plain_text}")
        out.append((name, key, args, yb, rb, plain, q512))
    if set(counts) != set(MID_SCANS):
        raise SystemExit(f"gen: midpoints32.tsv: count lines {sorted(counts)}, want {sorted(MID_SCANS)}")
    for key, (n, scanned) in counts.items():
        rows = sum(1 for row in out if row[1] == key)
        if rows != n or scanned != MID_SCANS[key]:
            raise SystemExit(f"gen: midpoints32.tsv: {key}: {rows} rows and {MID_SCANS[key]} arguments, count line "
                             f"{n} and {scanned}")
    return out


def midpoint_rows():
    """tests/golden/midpoints.tsv (jantu's form): every argument of midpoints32(), class C, its output MPFR's correctly
    rounded binary32. The note gives the binary64 midpoint, the exact value's side and plain narrowing's result."""
    m = g.Module("midpoints")
    for name, _, args, yb, rb, plain, q in midpoints32():
        side = "above" if q > 0 else "below"
        verdict = "wrong" if plain != rb else "right"
        m.row(MID_FNS[name][0], "C", [g.g(a) for a in args], [g.gbits(rb)],
              f"binary64 result 0x{yb:016x} is a binary32 midpoint (P2); the exact value lies {side} it, so plain "
              f"narrowing's 0x{plain:08x} is {verdict}")
    return m


# ── text: Rust's `{}` of a float (M1a) ──

def display_text(t, x):
    """Rust's `{}` of x at tier t (`impl Display for f32 / f64`): text_ref.py's model; `NaN` for every NaN."""
    if x != x:
        return "NaN"
    return text_ref.display(float(x), t.width)


def display_values(t, rng):
    """The floats the `{}` rows print at tier t: the specials; every power of ten in the format's range (every third
    one in binary64) with its neighbours; the integers around 2^23 and 2^24 (the integer fast path of the printer
    vendored up to 3.1.3 ended below 2^24); decimal fractions of bhava's literals; mood-range and unit draws; and seeded
    draws over the finite bit
    patterns, uniform."""
    R = t.rnd
    xs = list(t.specials())
    lo, hi, step = (-45, 38, 1) if t.width == 32 else (-323, 308, 3)
    for k in range(lo, hi + 1, step):
        p = R(float(Fraction(10) ** k)) if k < 0 else R(float(10 ** k))
        if p == 0 or math.isinf(p):
            continue
        xs += [p, t.next_up(p), t.next_down(p)]
    ints = [1, 2, 3, 7, 10, 42, 100, 1000, 2 ** 23 - 1, 2 ** 23, 2 ** 23 + 1, 2 ** 24 - 1, 2 ** 24, 2 ** 24 + 2,
            2 ** 25, 10 ** 7, 123456789, 2 ** 53, 2 ** 53 + 2, 10 ** 16]
    xs += [R(float(n)) for n in ints] + [-R(float(n)) for n in ints[:8]]
    decimals = ("0.1", "0.2", "0.25", "0.3", "0.42", "0.5", "0.7", "0.75", "0.9", "0.01", "0.05", "0.001", "1.5",
                "2.5", "0.15", "0.35", "0.6", "0.8", "0.95", "0.033", "1.1", "3.14159", "0.0001", "0.00001")
    xs += [R(float(Fraction(d))) for d in decimals] + [-R(float(Fraction(d))) for d in decimals]
    xs += [R(rng.uniform(-1.5, 1.5)) for _ in range(200)] + [R(rng.unit()) for _ in range(100)]
    mask = (1 << t.width) - 1
    exp_all = 0xFF << 23 if t.width == 32 else 0x7FF << 52
    n = 0
    while n < 1200:
        b = rng.next() & mask
        if b & exp_all == exp_all:
            continue
        xs.append(t.from_bits(b))
        n += 1
    return xs


def text_rows():
    """tests/golden/text.tsv: Rust's `{}` of a float (`f32::to_string`, `f64::to_string`), class A, from text_ref.py's
    model of core's Display (Rust 1.100's flt2dec, read as text; ADR 014 Text 5), over display_values at each tier.
    src/text.cyr's `_bhv_text_float` / `_bhv64_text_float` print through the stdlib's shortest-digit writers, the
    second implementation."""
    m = g.Module("text")
    for t in TIERS:
        rng = Rng(SEED + 100 + t.width)
        for x in display_values(t, rng):
            m.row(f"{t.ty}::to_string", "A", [t.tok(x)], [g.s(display_text(t, x))])
    for t in TIERS:
        rng = Rng(SEED + 600 + t.width)
        R = t.rnd
        vals = list(t.specials()) + [R(v) for v in (0.05, 0.15, 0.25, 0.35, 0.45, 0.5, 1.5, 2.5, 0.125, 0.375, 1.005,
                                                      2.675, 99.95, 0.0049999, 1e-9, 123456.789, 1e20, 0.55, 0.65)]
        vals += [-v for v in vals[20:30]] + [R(rng.uniform(-200.0, 200.0)) for _ in range(120)]
        vals += [R(rng.uniform(-1.0, 1.0)) for _ in range(120)]
        for x in vals:
            for prec in (0, 1, 2, 3, 6) if t.width == 32 else (0, 1, 2, 3, 6, 17, 30):
                text = "NaN" if x != x else text_ref.fixed(float(x), prec, t.width)
                m.row(f"{t.ty}::fixed", "A", [t.tok(x), g.i(prec)], [g.s(text)], f"format!(\"{{:.{prec}}}\", x)")
    rng = Rng(SEED + 500)
    for b, i in utf8_cases(rng):
        cp, n = text_ref.utf8_next(b, i)
        m.row("utf8_next", "A", [g.sb(b), g.i(i)], [g.i(cp), g.i(n)], "(code point or -1, length)")
    for b in lower_cases(rng):
        m.row("str::to_lowercase", "A", [g.sb(b)], [g.s(text_ref.str_to_lowercase(text_ref.from_utf8_lossy(b)))],
              "of the bytes as String::from_utf8_lossy reads them (ADR 009 row 15)")
    return m


def utf8_cases(rng):
    """(bytes, index) pairs for the decoder: every lead byte with each kind of second byte, each width's first and
    last scalars and their neighbours past the edges (overlongs, surrogates, past U+10FFFF), every truncation, stray
    continuations, and seeded byte strings decoded at each boundary. No NUL byte (the harness's texts are C strings)."""
    out = []
    for b0 in range(1, 256):
        for b1 in (0x41, 0x80, 0x8F, 0x90, 0x9F, 0xA0, 0xBF, 0xC0):
            out.append((bytes([b0, b1, 0x80, 0x80]), 0))
            out.append((bytes([b0, b1]), 0))
            out.append((bytes([b0]), 0))
    for cp in (0x7F, 0x80, 0x7FF, 0x800, 0xD7FF, 0xE000, 0xFFFD, 0xFFFF, 0x10000, 0x10FFFF, 0x3A3, 0x130):
        enc = chr(cp).encode("utf-8")
        out += [(b"a" + enc + b"z", 1), (enc, 0)] + [(enc[:k], 0) for k in range(1, len(enc))]
    pool = [0x41, 0x7A, 0x80, 0xBF, 0xC2, 0xDF, 0xE0, 0xED, 0xEF, 0xF0, 0xF4, 0xF5, 0xFF, 0xC0, 0xA0, 0x9F]
    for _ in range(200):
        b = bytes(rng.pick(pool) if rng.unit() < 0.6 else rng.int(1, 255) for _ in range(rng.int(1, 9)))
        i = 0
        while i < len(b):
            out.append((b, i))
            i += text_ref.utf8_next(b, i)[1]
    return out


def lower_cases(rng):
    """Byte strings for `str::to_lowercase`: Final_Sigma at a word's end, alone, between letters, with
    case-ignorable chars around it, at the text's ends and beside ill-formed bytes; U+0130 and the other special
    mappings; every script's capitals; the ASCII fast path past 16 bytes; and seeded mixes. No NUL byte."""
    sig = "\u03a3"
    texts = ["", "A", "ABC", "HELLO WORLD", "Ünïcödé ÀÉÎÕÜ ×Þß", "\u0130stanbul", "\u212a\u2126\u1e9e",
             sig, "A" + sig, sig + "A", "A" + sig + "A", "A" + sig + " B", "A" + sig + ".", "A." + sig, "A'" + sig,
             "\u0391\u03a3", "\u039f\u0394\u03a5\u03a3\u03a3\u0395\u03a5\u03a3", "\u0391\u0301" + sig,
             "A" + sig + "\u0301", "A" + sig + "\u0301B", "1" + sig, "A" + sig + sig, sig + sig + sig,
             "\u02b0" + sig, "A\u02b0" + sig, "ПРИВЕТ МИР", "ԱԲԳ", "ႠႡ", "ᎠᎡ", "𐐀𐐁", "𞤀𞤁", "ⰀⰁ", "ꙀꙂ",
             "MIXED case Text 123 !?", "A" * 40, "aB" * 20 + "\u03a3", "\u1f88\u1fbc\u1f08"]
    out = [t.encode("utf-8") for t in texts]
    out += [b"A\xce\xa3\xff", b"\xffA\xce\xa3", b"A\xce", b"\xce\xa3\xce", b"AB\xc0\xafCD", b"\xed\xa0\x80X",
            b"\xf4\x90\x80\x80", b"A\xe2\x82", b"\x80\x80", b"A\xce\xa3\xe2\x80\x8b"]
    chars = [0x41, 0x5A, 0x61, 0x3A3, 0x391, 0x3C3, 0x27, 0x2E, 0x301, 0x130, 0x212A, 0x10400, 0x1E900, 0xC0, 0xD7,
             0x20, 0x2B0, 0x1F88, 0x10C7, 0xA7C0, 0x16E40]
    for _ in range(150):
        cs = [rng.pick(chars) if rng.unit() < 0.7 else rng.int(0x80, 0x2FFFF) for _ in range(rng.int(1, 12))]
        out.append("".join(chr(c) for c in cs if not 0xD800 <= c <= 0xDFFF).encode("utf-8"))
    return [b for b in out if b"\x00" not in b]


# ── time: BhvTime's RFC 3339 text, fields and differences (M1b part 2; ADR 014 Time) ──

def time_instant(rng, lo, hi):
    """A seeded instant (secs, nanos) with secs in [lo, hi]: nanos 0, whole milliseconds, whole microseconds, any, or
    a leap second (10⁹ more, only at a second 59)."""
    secs = rng.int(lo, hi)
    kind = rng.int(0, 5)
    nanos = (0, rng.int(1, 999) * 1_000_000, rng.int(1, 999_999) * 1000, rng.int(1, 999_999_999), 0, 0)[kind]
    if kind >= 4 and secs % 60 == 59:
        nanos = 1_000_000_000 + (0 if kind == 4 else rng.int(0, 999_999_999))
    return secs, nanos


def time_edges():
    """Instants at chrono's and the writer's edges: the epoch and its neighbours, every century and year 0, 1, 9999 and
    10000's first and last second, the leap-second forms, and chrono's first and last instants."""
    out = [(0, 0), (-1, 0), (-1, 999_999_999), (59, 1_000_000_000), (-1, 1_999_999_999), (1, 1),
           (rfc3339_ref.MIN_SECS, 0), (rfc3339_ref.MAX_SECS, 999_999_999), (rfc3339_ref.MAX_SECS, 1_999_999_999)]
    for y in (-262143, -10000, -9999, -1, 0, 1, 1582, 1600, 1900, 1969, 1970, 2000, 2026, 2100, 9999, 10000, 262142):
        first = rfc3339_ref.days_from_civil(y, 1, 1) * 86400
        last = rfc3339_ref.days_from_civil(y, 12, 31) * 86400 + 86399
        out += [(first, 0), (first, 500_000_000), (last, 0), (last, 1_000_000_000), (last, 999_999_999)]
    return [t for t in out if rfc3339_ref.MIN_SECS <= t[0] <= rfc3339_ref.MAX_SECS]


def time_texts(rng):
    """Texts for the reader: rfc3339_ref's hand cases (each derived from chrono's text), every White_Space char in each
    whitespace position, the offset forms, fraction lengths 1–12, years of 1–7 digits and signed, the range edges, and
    seeded mutations of valid texts. As UTF-8 bytes, no NUL."""
    out = [t for t, *_ in rfc3339_ref.HAND_ERRORS] + [t for t, _ in rfc3339_ref.HAND_READS]
    base = "2015-01-01T12:34:56.789Z"
    ws = sorted(rfc3339_ref.white_space())
    for c in ws:
        w = chr(c)
        out += [w + base, base + w, "2015" + w + "-01-01T12:34:56Z", "2015-01-01T12:34:56" + w + "+01:00",
                "2015-01-01T12:34:56+01" + w + "00", "2015-01-01 " + w + "12:34:56Z"]
    for off in ("Z", "z", "UTC", "utc", "UtC", "+00:00", "-00:00", "+01:00", "-01:30", "\u221201:00", "+0100",
                "+01::00", "+01: :00", "+1:00", "+01:0", "+24:00", "+23:59", "-23:59", "+01:60", "+01:59", "GMT", "",
                "+", "Z ", " Z", "ZZ", "+01:00Z"):
        out.append("2015-06-30T23:59:60" + off)
        out.append("2015-01-01T00:00:00" + off)
    for k in range(1, 13):
        out.append("2015-01-01T00:00:00." + "123456789123"[:k] + "Z")
    out += ["2015-01-01T00:00:00.Z", "2015-01-01T00:00:00.5.5Z", "2015-01-01t00:00:00Z", "2015-01-01x00:00:00Z",
            "2015-1-1T0:0:0Z", "15-01-01T00:00:00Z", "+2015-01-01T00:00:00Z", "-0001-01-01T00:00:00Z",
            "+262142-12-31T23:59:59Z", "+262143-01-01T00:00:00Z", "-262143-01-01T00:00:00Z",
            "-262144-12-31T23:59:59Z", "+262142-12-31T23:59:59-00:01", "-262143-01-01T00:00:00+00:01",
            "+262142-12-31T23:59:59+00:01", "2015-02-29T00:00:00Z", "2016-02-29T00:00:00Z", "1900-02-29T00:00:00Z",
            "2000-02-29T00:00:00Z", "2015-04-31T00:00:00Z", "2015-01-01T24:00:00Z", "2015-01-01T23:60:00Z",
            "2015-01-01T23:59:61Z", "99999999999999999999-01-01T00:00:00Z", "+99999999999999999999-01-01T00:00:00Z",
            "2015-01-01T00:00:00+99:99", "", "Z", "T", "2015", "2015-01-01", "2015-01-01T", "2015-01-01T00:00"]
    valid = [rfc3339_ref.write(*time_instant(rng, -2208988800, 4102444800)) for _ in range(60)]
    alphabet = "0123456789-:.TtZz+ \u2212\u3000\u00a0UTCx"
    for _ in range(1500):
        t = list(rng.pick(valid))
        for _ in range(rng.int(1, 3)):
            op, at = rng.int(0, 2), rng.int(0, len(t))
            if op == 0 and t:
                t[min(at, len(t) - 1)] = rng.pick(alphabet)
            elif op == 1:
                t.insert(at, rng.pick(alphabet))
            elif t:
                del t[min(at, len(t) - 1)]
        out.append("".join(t))
    seen, res = set(), []
    for t in out:
        b = t.encode("utf-8")
        if b not in seen and b"\x00" not in b:
            seen.add(b)
            res.append(b)
    return res


def time_rows():
    """tests/golden/time.tsv, class A, from rfc3339_ref.py (chrono 0.4.45, read as text; ADR 014 Time 2–4):
    `DateTime::write_read` over 10⁵ instants, before 1970 and leap seconds included (the writer's text, then what the
    reader makes of that text); `DateTime::read` over the hand cases, whitespace, offsets, fractions, range edges and
    seeded mutations (the instant, or n: when chrono refuses); `DateTime::fields` (hour, minute, second, ordinal0,
    timestamp); and `DateTime::sub` (the TimeDelta, num_milliseconds and num_microseconds, n: where chrono has none),
    over pairs within chrono's range and at the i64 limits BhvTime can reach (n: where chrono's construction fails)."""
    m = g.Module("time")
    rng = Rng(SEED + 700)
    lo, hi = rfc3339_ref.MIN_SECS, rfc3339_ref.MAX_SECS
    insts = time_edges() + [time_instant(rng, lo, hi) for _ in range(40_000)]
    insts += [time_instant(rng, -2208988800, 4102444800) for _ in range(40_000)]
    insts += [time_instant(rng, -400 * 86400, 400 * 86400) for _ in range(100_000 - len(insts))]
    for secs, nanos in insts:
        text = rfc3339_ref.write(secs, nanos)
        back = rfc3339_ref.read(text)
        outs = [g.s(text)] + ([g.NONE] if isinstance(back, rfc3339_ref.ParseError) else [g.i(back[0]), g.i(back[1])])
        m.row("DateTime::write_read", "A", [g.i(secs), g.i(nanos)], outs)
    for b in time_texts(rng):
        r = rfc3339_ref.read(b.decode("utf-8"))
        outs = [g.NONE] if isinstance(r, rfc3339_ref.ParseError) else [g.i(r[0]), g.i(r[1])]
        m.row("DateTime::read", "A", [g.sb(b)], outs, "chrono's Deserialize: the instant, or None for its refusal")
    for secs, nanos in time_edges() + [time_instant(rng, lo, hi) for _ in range(3000)]:
        t = (secs, nanos)
        m.row("DateTime::fields", "A", [g.i(secs), g.i(nanos)],
              [g.i(f(t)) for f in (rfc3339_ref.hour, rfc3339_ref.minute, rfc3339_ref.second, rfc3339_ref.ordinal0,
                                    rfc3339_ref.timestamp)], "(hour, minute, second, ordinal0, timestamp)")
    I64_MIN, I64_MAX = -(1 << 63), (1 << 63) - 1
    pairs = []
    for _ in range(3000):
        a = time_instant(rng, lo, hi)
        b = time_instant(rng, a[0] - rng.int(0, 10 ** rng.int(0, 13)), a[0] + rng.int(0, 10 ** rng.int(0, 13)))
        if lo <= b[0] <= hi:
            pairs.append((a, b))
    pairs += [((59, 1_000_000_000), (59, 0)), ((60, 0), (59, 1_500_000_000)), ((59, 1_500_000_000), (60, 0)),
              ((119, 1_000_000_000), (59, 1_000_000_000)), ((0, 500_000_000), (-1, 1_500_000_000)),
              ((hi, 999_999_999), (lo, 0)), ((lo, 0), (hi, 999_999_999)), ((0, 0), (0, 0)), ((-1, 1), (0, 0)),
              ((I64_MAX // 60 * 60 - 1, 0), (I64_MIN, 0)), ((I64_MIN, 0), (I64_MAX // 60 * 60 - 1, 0)),
              ((106751991167 * 86400, 0), (0, 0)), ((106751991168 * 86400, 0), (0, 0)),
              ((-106751991167 * 86400, 0), (0, 0)), ((-106751991168 * 86400, 0), (0, 0)),
              ((106751991167 * 86400 + 86399, 1_999_999_999 if (106751991167 * 86400 + 86399) % 60 == 59 else 0),
               (0, 0)), ((9223372036854 * 1000, 0), (0, 0)), ((9223372036855 * 1000, 0), (0, 0)),
              ((-9223372036854 * 1000, 0), (0, 0)), ((-9223372036855 * 1000, 0), (0, 0)),
              ((9223372036854, 775807000), (0, 0)), ((9223372036854, 775808000), (0, 0)),
              ((-9223372036855, 224192000), (0, 0)), ((-9223372036855, 224191000), (0, 0))]
    for a, b in pairs:
        try:
            d = rfc3339_ref.sub(a, b)
        except ValueError:
            m.row("DateTime::sub", "A", [g.i(a[0]), g.i(a[1]), g.i(b[0]), g.i(b[1])], [g.NONE],
                  "beyond TimeDelta's bounds: no TimeDelta (ADR 009 row 16)")
            continue
        us = d.num_microseconds()
        m.row("DateTime::sub", "A", [g.i(a[0]), g.i(a[1]), g.i(b[0]), g.i(b[1])],
              [g.i(d.secs), g.i(d.nanos), g.i(d.num_milliseconds()), g.NONE if us is None else g.i(us)],
              "(secs, nanos, num_milliseconds, num_microseconds)")
    return m


# ── json: serde_json 1.0.154's text and serde's reading (M1b part 3; ADR 011) ──

# RFC 8259's number grammar (serde_json's: parse_number and its integer, fraction and exponent parts).
JSON_NUMBER = re.compile(r"-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?")


class JsonRefused(Exception):
    """A document or number the port's reader refuses (BHV_ERR_DESERIALIZE)."""


def nearest_bits(text, width):
    """The port's reading of a JSON number text (ADR 011 Decision 3; ADR 009 row 31): the binary64 (width 64) or
    binary32 (width 32) nearest its exact decimal value, ties to even, `-0` and a negative value that rounds to zero
    keeping the sign. JsonRefused where JSON's number grammar (RFC 8259, JSON_NUMBER, with JSON's whitespace around)
    refuses the text, or where the exact value's nearest binary64 overflows ("number out of range"), for either width;
    a binary32 past its range is ±∞, as `as f32` gives it. serde_json's own range verdict comes from its approximate
    parse and differs at binary64's edge (`1.7976931348623158e308`: ADR 011 Decision 3), so only its grammar is
    taken here. The value is exact rational arithmetic (Fraction): no host float but the final encoding."""
    t = text.strip(" \t\n\r")
    if not JSON_NUMBER.fullmatch(t):
        raise JsonRefused(text)
    neg = t.startswith("-")
    fr = Fraction(t)
    try:
        d = float(fr)
    except OverflowError:
        raise JsonRefused(text) from None
    if width == 64:
        return g.bits(-0.0 if d == 0 and neg else d)
    a = abs(fr)
    if a == 0:
        return 0x80000000 if neg else 0
    e = a.numerator.bit_length() - a.denominator.bit_length()
    if Fraction(2) ** e > a:
        e -= 1
    q = Fraction(2) ** (max(e, -126) - 23)
    m, rem = divmod(a, q)
    m = int(m)
    if rem * 2 > q or (rem * 2 == q and m % 2 == 1):
        m += 1
    v = m * q
    if v >= Fraction(2) ** 128:
        b = 0x7F800000
    else:
        b = g.bits32(float(v))
    return b | (0x80000000 if neg else 0)


MISSING = object()

# src/json.cyr's `_BHV_JSON_DEPTH`: the most nested containers of a document, the root counted.
JSON_DEPTH = 512


class JsonObject:
    """A parsed JSON object: its (key, value) pairs in document order, a repeated key kept, since what a repeated key
    means is the reader's to say (serde's derive refuses a field named twice, a HashMap keeps the last value, and
    neither looks inside a member it skips)."""

    def __init__(self, pairs):
        self.pairs = pairs

    def field(self, name, default=MISSING):
        """The value of a struct's field `name`: `default` when it is left out, JsonRefused when it is named twice."""
        xs = [x for k, x in self.pairs if k == name]
        if len(xs) > 1:
            raise JsonRefused("a repeated field")
        return xs[0] if xs else default


def json_member(v):
    """The (name, value) of an object of exactly one member, the form of an externally tagged variant; (None, None) for
    any other value."""
    if isinstance(v, JsonObject) and len(v.pairs) == 1:
        return v.pairs[0]
    return None, None


def json_doc(b):
    """The document at the bytes b as the port's reader parses it (ADR 011 Decisions 3 and 5): UTF-8 by Rust's rules
    throughout, one JSON value with JSON's whitespace around it, no raw control byte in a string, no lone surrogate
    escape (bayan) and at most JSON_DEPTH levels of nesting counting the root. An object is a JsonObject. Numbers stay
    their text, as ('num', text). JsonRefused otherwise."""
    try:
        text = b.decode("utf-8")
    except UnicodeDecodeError:
        raise JsonRefused("not UTF-8") from None

    def const(c):
        raise JsonRefused(c)
    try:
        v = _pyjson.loads(text, object_pairs_hook=JsonObject, parse_float=lambda t: ("num", t),
                          parse_int=lambda t: ("num", t), parse_constant=const)
    except (ValueError, RecursionError):
        raise JsonRefused("not one JSON value") from None

    def walk(x, d):
        if isinstance(x, (JsonObject, list)):
            if d + 1 > JSON_DEPTH:
                raise JsonRefused("nesting")
            for y in ([z for kv in x.pairs for z in kv] if isinstance(x, JsonObject) else x):
                walk(y, d + 1)
        elif isinstance(x, str) and any(0xD800 <= ord(c) <= 0xDFFF for c in x):
            raise JsonRefused("a lone surrogate")
    walk(v, 0)
    return v


def json_struct_f64(b, names, width=64):
    """serde's derive reading a struct of binary64 fields (binary32 for width 32) named `names` (ADR 011 Decision 3):
    an object by name in any order, unknown members skipped, each named field present once and a number; or an array of
    exactly the fields in order. The fields' bits, or JsonRefused."""
    vals = json_struct_value(json_doc(b), names)
    out = []
    for x in vals:
        if not (isinstance(x, tuple) and x[0] == "num"):
            raise JsonRefused("a field that is no number")
        out.append(nearest_bits(x[1], width))
    return out


def json_number_doc(b, width):
    """A document that is one JSON number (a transparent newtype's): its nearest value's bits, or JsonRefused."""
    v = json_doc(b)
    if not (isinstance(v, tuple) and v[0] == "num"):
        raise JsonRefused("not a number")
    return nearest_bits(v[1], width)


def json_i32_doc(b):
    """A document that is one JSON number read into an `i32` (ADR 011 Decision 3): an integer, no fraction, no
    exponent, not `-0` (serde_json reads those as floats), in [−2^31, 2^31). The value, or JsonRefused."""
    v = json_doc(b)
    if not (isinstance(v, tuple) and v[0] == "num"):
        raise JsonRefused("not a number")
    t = v[1]
    if not re.fullmatch(r"-?(0|[1-9][0-9]*)", t) or t == "-0":
        raise JsonRefused("not an integer")
    n = int(t)
    if not -2 ** 31 <= n < 2 ** 31:
        raise JsonRefused("outside i32")
    return n


def number_texts(rng):
    """JSON number texts for the readers: serde_json's own text of values at both widths (the round trip), the texts
    2.1.0 misreads (ADR 011 Decision 3), integers at every bound, signs and zeros, exponent forms long and short, the
    range edges at both widths, secureyeoman's form-2 integers, and grammar serde refuses."""
    out = ["0", "-0", "0.0", "-0.0", "1", "-1", "0.5", "1e-7", "1E+2", "1e0", "1.5e-5", "12345678901234567890",
           "0.09501499143222059", "8e-28", "1.0000000596046448", "7.038531e-26", "-7.038531e-26",
           "1.7976931348623157e308", "1.7976931348623158e308", "1.79769313486231581e308", "1e308", "1e309",
           "-1e309", "1e400", "1e-400", "-1e-400", "4.9e-324", "2.4e-324", "2.5e-324", "1e-45", "7e-46",
           "1.401298464324817e-45", "3.4028234663852886e38", "3.4028235e38", "3.4028236e38", "3.40282357e38",
           "1e39", "-1e39", "100000002004087730000", "1152921573326323713", "9223372036854775807",
           "9223372036854775808", "18446744073709551615", "18446744073709551616", "-9223372036854775808",
           "-9223372036854775809", "1" + "0" * 400, "1e0000000000000001", "1e-0000000000000001",
           "1.5e+0000000000000000000000000000002", "0.000000000000000000000000000000000000000000001", "123.456e-2",
           "01", "1.", ".5", "+1", "1e", "1e+", "-", "--1", "NaN", "Infinity", "-Infinity", "0x10", "1_000", " 1",
           "1 ", "\t-2.5\n"]
    for t in TIERS:
        for x in display_values(t, Rng(SEED + 800 + t.width))[:500]:
            if x == x and not math.isinf(x):
                out.append(json_ref.f32_text(g.bits32(x)) if t.width == 32 else json_ref.f64_text(g.bits(x)))
    for _ in range(200):
        out.append(f"{rng.uniform(-1000, 1000):.{rng.int(1, 25)}g}".replace("e+0", "e+").replace("e-0", "e-"))
    seen, res = set(), []
    for t in out:
        if t not in seen:
            seen.add(t)
            res.append(t)
    return res


def struct_docs(names):
    """Documents for a struct of f64 fields `names` (one or two): the map form in both orders, the array form, every
    kind of unknown member (nested containers, escapes, a long number, `1e400`, a big integer, a surrogate pair),
    whitespace, a repeated unknown key and one inside an unknown member (serde reads past both), nesting to
    JSON_DEPTH, and each refusal ADR 011 names: a missing, repeated, null or string field, an array of another length,
    other roots, invalid UTF-8, a raw control byte, a lone surrogate escape, nesting past JSON_DEPTH, trailing text."""
    vals = ["0.0", "4.0", "-0", "1e-7", "300", "-5.5", "1e308", "1e400", "18446744073709551616", "2.5e-324"]
    docs = []

    def obj(pairs):
        return "{" + ",".join(f'"{k}":{v}' for k, v in pairs) + "}"
    for a in vals:
        for b in vals[:4]:
            vs = [a, b][:len(names)]
            docs.append(obj(zip(names, vs)))
            docs.append(obj(reversed(list(zip(names, vs)))))
            docs.append("[" + ",".join(vs) + "]")
    base = list(zip(names, ["1.5", "2.0"][:len(names)]))
    unknowns = ['"x":1', '"x":[1,[2,{"y":null}]]', '"x":"a\\"b\\u0041\\n"', '"x":1e400', '"x":-1e400',
                '"x":123456789012345678901234567890', '"x":-0', '"x":"\\ud83d\\ude00"', '"x":{"x":{"x":true}}',
                '"lambda":0.5', '"x":"\\u0000"', '"x":"' + "\u00e9\u65e5" + '"']
    for u in unknowns:
        docs.append("{" + u + "," + ",".join(f'"{k}":{v}' for k, v in base) + "}")
        docs.append("{" + ",".join(f'"{k}":{v}' for k, v in base) + "," + u + "}")
    docs += [" \t\n" + obj(base) + " \r\n", obj(base) + "x", obj(base) + obj(base), "", " ", "null", "1", '"x"',
             "[]", "{}", "[1,2,3]", "[1]", '[1,"2"]', "[null,1]", obj(base[:1]), obj(base + [(names[0], "1")]),
             "{" + ",".join(f'"{k}":null' for k in names) + "}", "{" + ",".join(f'"{k}":"1"' for k in names) + "}",
             obj(base + [("x", "1"), ("x", "2")]), "{" + '"x":{"y":1,"y":2},' + ",".join(f'"{k}":{v}' for k, v in base)
             + "}", obj(base)[:-1], "{" + '"x":"\\ud800",' + ",".join(f'"{k}":{v}' for k, v in base) + "}",
             "{" + '"x":"\\udc00x",' + ",".join(f'"{k}":{v}' for k, v in base) + "}",
             obj(base + [("x", '{"":0,"":0}')]), obj(base + [("x", f'[{{"{names[0]}":1,"{names[0]}":2}}]')]),
             obj(base + [("x", '{"y":1,"y":2}'), (names[0], "1.5")]), obj([(names[0], "null")] + base),
             obj(base + [("x", "[1e400,-1e1000000]"), ("x", "1e-1000000")]),
             obj(base).replace(":", " : ").replace(",", " , "), obj(base).replace("{", "{ ")]
    # The document's own object is one level, so a member may nest one level less than JSON_DEPTH.
    for k in (127, 128, JSON_DEPTH - 1, JSON_DEPTH):
        docs += [obj([("x", "[" * k + "]" * k)] + base), obj(base + [("x", '{"":' * k + "0" + "}" * k)])]
    out = [d.encode("utf-8") for d in docs]
    out += [b'{"x":"\xff",' + obj(base)[1:].encode(), b'{"x":"\xc0\xaf",' + obj(base)[1:].encode(),
            b'{"x":"a\x01b",' + obj(base)[1:].encode(), b'{"x":"\xed\xa0\x80",' + obj(base)[1:].encode(),
            b"\xef\xbb\xbf" + obj(base).encode()]
    seen, res = set(), []
    for d in out:
        if d not in seen and b"\x00" not in d:
            seen.add(d)
            res.append(d)
    return res


def json_rows():
    """tests/golden/json.tsv, class A (ADR 011 Decision 8): the writers against json_ref.py (serde_json 1.0.154's float
    text over 9,200 values at each precision, plan §7's 9k+, and the string text), the f32 and f64 readers against
    nearest_bits (the binary32 or binary64 nearest a number's text; ADR 009 row 31) over number_texts, the i32 reader,
    and M1a's codecs (Normalized01, Balanced11, ExponentialDecay, LogisticCurve) over struct_docs and their writers. n:
    is a refusal (BHV_ERR_DESERIALIZE)."""
    m = g.Module("json")
    rng = Rng(SEED + 900)
    for t in TIERS:
        wr = Rng(SEED + 960 + t.width)
        xs = display_values(t, Rng(SEED + 100 + t.width))
        mask, exp_all = (1 << t.width) - 1, (0xFF << 23 if t.width == 32 else 0x7FF << 52)
        while len(xs) < 9200:
            b = wr.next() & mask
            if b & exp_all != exp_all:
                xs.append(t.from_bits(b))
            xs.append(t.rnd(wr.uniform(-1.5, 1.5)))
        for x in xs:
            text = json_ref.f32_text(t.bits(x)) if t.width == 32 else json_ref.f64_text(t.bits(x))
            m.row(f"{t.ty}::to_json", "A", [t.tok(x)], [g.s(text)])
    for b in lower_cases(rng)[:120] + [bytes([c]) for c in range(1, 128)] + [b"a\"b\\c\x7f\xe2\x80\xa8\xff"]:
        m.row("str::to_json", "A", [g.sb(b)], [g.s(json_ref.serde_string(text_ref.from_utf8_lossy(b)))],
              "of the bytes as String::from_utf8_lossy reads them")
    for text in number_texts(rng):
        enc = text.encode("utf-8")
        for t in TIERS:
            try:
                out = [g.gbits(nearest_bits(text, 32)) if t.width == 32 else g.fbits(nearest_bits(text, 64))]
            except JsonRefused:
                out = [g.NONE]
            m.row(f"{t.ty}::from_json", "A", [g.sb(enc)], out, "the value nearest the text (ADR 009 row 31)")
        try:
            out = [g.i(json_i32_doc(enc))]
        except JsonRefused:
            out = [g.NONE]
        m.row("i32::from_json", "A", [g.sb(enc)], out)
        for name, lo, hi in (("Normalized01", 0.0, 1.0), ("Balanced11", -1.0, 1.0)):
            try:
                v = newtype_new(g.from_bits32(json_number_doc(enc, 32)), lo, hi)
                out = [T32.tok(v)]
            except JsonRefused:
                out = [g.NONE]
            m.row(f"{name}::from_json", "A", [g.sb(enc)], out, "the nearest binary32, then new")
    for x in display_values(T32, Rng(SEED + 950))[:200]:
        for name in ("Normalized01", "Balanced11"):
            m.row(f"{name}::to_json", "A", [T32.tok(x)], [g.s(json_ref.f32_text(T32.bits(x)))])
    for d in struct_docs(["half_life"]):
        try:
            (h,) = json_struct_f64(d, ["half_life"])
            hl, lam = exp_decay_new(g.from_bits(h))
            out = [T64.tok(hl), T64.tok(lam)]
        except JsonRefused:
            out = [g.NONE]
        m.row("ExponentialDecay::from_json", "A", [g.sb(d)], out, "Raw { half_life }, then new: (half_life, lambda)")
    for d in struct_docs(["midpoint", "steepness"]):
        try:
            out = [g.fbits(b) for b in json_struct_f64(d, ["midpoint", "steepness"])]
        except JsonRefused:
            out = [g.NONE]
        m.row("LogisticCurve::from_json", "A", [g.sb(d)], out, "(midpoint, steepness)")
    for h in list(T64.specials()) + [300.0, 10.0, 0.1, 1e300, 5e-324]:
        hl, _ = exp_decay_new(h)
        m.row("ExponentialDecay::to_json", "A", [T64.tok(h)], [g.s('{"half_life":' + json_ref.f64_text(T64.bits(hl))
                                                                  + "}")], "ExponentialDecay::new(h)")
    for a in [0.0, -0.0, 3.0, 1e-7, INF, NAN, 5e-324]:
        for b in [4.0, 2.5, -INF, 1e300]:
            m.row("LogisticCurve::to_json", "A", [T64.tok(a), T64.tok(b)],
                  [g.s('{"midpoint":' + json_ref.f64_text(T64.bits(a)) + ',"steepness":' +
                       json_ref.f64_text(T64.bits(b)) + "}")])
    return m


# ── traits: kind.rs and descriptions.rs (M2 part 1) ──

# `TraitKind::group()` (traits/kind.rs:104) and `TraitGroup::traits()` (traits/kind.rs:149), transcribed.
TRAIT_GROUP_TRAITS = {
    "Social": ["Warmth", "Empathy", "Humor", "Patience"],
    "Cognitive": ["Curiosity", "Creativity", "Confidence", "Skepticism"],
    "Behavioral": ["Formality", "Verbosity", "Directness", "RiskTolerance"],
    "Professional": ["Autonomy", "Pedagogy", "Precision"],
}


def trait_kind_group(kind):
    """`kind.group()`: the group whose arm names the kind (traits/kind.rs:104)."""
    return next(gr for gr, ks in TRAIT_GROUP_TRAITS.items() if kind in ks)


def trait_level_numeric(k):
    """`level.numeric()` (traits/kind.rs:217) of the level at index k in declaration order: -2 … 2."""
    return k - 2


def trait_level_from_normalized(v):
    """`TraitLevel::from_normalized(v)` (traits/kind.rs:236): `(v * 2.0).round() as i8` (the product one rounding at
    the tier's width, round half away from zero, the saturating `as i8`), clamped to -2 ..= 2. The level's index."""
    if v != v:
        n = 0
    else:
        n = as_int(rround(TIER.rnd(v * 2.0)), -128, 127)
    return max(-2, min(2, n)) + 2


def json_unit(v, names):
    """serde's derive reading a unit variant from a parsed value (ADR 011 Decision 3): `"Name"` or `{"Name":null}`,
    Name among `names`. Its index, or JsonRefused."""
    if isinstance(v, str):
        key = v
    else:
        key, payload = json_member(v)
        if key is None or payload is not None:
            raise JsonRefused("not a unit variant")
    if key not in names:
        raise JsonRefused("an unknown variant")
    return names.index(key)


def json_struct_units(b, fields, enums):
    """serde's derive reading a struct whose fields are unit enums (`fields[i]` of the enum whose names are
    `enums[i]`): by name in any order, unknown members skipped, each present once; or the array of the fields in
    order. The indices, or JsonRefused."""
    return [json_unit(x, names) for x, names in zip(json_struct_value(json_doc(b), fields), enums)]


def unit_docs(names):
    """Documents for a unit enum's reader: each name as a string and as `{"Name":null}`, with whitespace and an
    escaped letter, and the refusals: a name in another case, its Display text, an unknown name, a payload, two
    members, other roots, trailing text, invalid UTF-8."""
    docs = []
    for n in names:
        docs += [f'"{n}"', f'{{"{n}":null}}', f' \t"{n}"\r\n', f'{{ "{n}" : null }}', f'"{n.lower()}"',
                 f'"{n.upper()}"', f'{{"{n}":1}}', f'{{"{n}":{{}}}}', f'{{"{n}":[]}}', f'["{n}"]', f'"{n}"x',
                 f'"{n} "', f'{{"{n}":null,"{n}":null}}']
        docs.append('"\\u%04x' % ord(n[0]) + n[1:] + '"')
    docs += ['""', "null", "1", "{}", "[]", "true", f'{{"{names[0]}":null,"{names[-1]}":null}}', '"Unknown"',
             '"risk_tolerance"', '"Risk_Tolerance"', '{"x":null}', '"\\ud800"']
    return [d.encode("utf-8") for d in docs] + [b'"\xff"', b'"' + names[0].encode() + b'\xc0"', b""]


def traits_rows():
    """tests/golden/traits.tsv, class A: traits/kind.rs and traits/descriptions.rs at M2 part 1, every member of
    TraitKind, TraitGroup and TraitLevel and every (kind, level) pair: index, group, levels, default_level, Display,
    the JSON writers; TraitLevel's numeric, normalized, Ord, from_numeric over the whole i8 range (with the error's
    Display) and from_normalized over binary32's specials, every tie and its neighbours, and draws; trait_level_name
    and trait_behavior (the descriptions table, a recorded fact); the unit and TraitValue readers over documents
    (ADR 011 Decision 3). The names and texts come from the spec's recorded facts; n: is a refusal. The profile's rows
    follow (part 2, traits_profile_rows), then its Markdown and OCEAN's (part 3, traits_markdown_rows and
    traits_ocean_rows)."""
    m = tier_module("traits")
    rng = Rng(SEED + 1100)
    kinds = enum_variants("traits/kind", "TraitKind")
    groups = enum_variants("traits/kind", "TraitGroup")
    levels = enum_variants("traits/kind", "TraitLevel")
    kd, gd, ld = (display_table("traits/kind", n) for n in ("TraitKind", "TraitGroup", "TraitLevel"))
    if sorted(TRAIT_GROUP_TRAITS) != sorted(groups) or sorted(sum(TRAIT_GROUP_TRAITS.values(), [])) != sorted(kinds):
        raise SystemExit("gen: TRAIT_GROUP_TRAITS does not match the spec's enums")
    desc = rs.trait_descriptions()
    names = {(k, lv): t for k, lv, t in desc["trait_level_name"]}
    behs = {(k, lv): t for k, lv, t in desc["trait_behavior"]}
    for i, k in enumerate(kinds):
        m.row("TraitKind::index", "A", [g.i(i)], [g.i(i)], f"TraitKind::{k}")
        m.row("TraitKind::group", "A", [g.i(i)], [g.e("TraitGroup", trait_kind_group(k))], f"TraitKind::{k}")
        m.row("TraitKind::default_level", "A", [g.i(i)], [g.e("TraitLevel", "Balanced")], f"TraitKind::{k}")
        m.row("TraitKind::levels", "A", [g.i(i)], [g.v(len(levels))] + [g.e("TraitLevel", lv) for lv in levels],
              f"TraitKind::{k}")
        m.row("TraitKind::to_string", "A", [g.i(i)], [g.s(kd[k])], f"TraitKind::{k}")
        m.row("TraitKind::to_json", "A", [g.i(i)], [g.s(f'"{k}"')], f"TraitKind::{k}")
    for i, gr in enumerate(groups):
        ks = TRAIT_GROUP_TRAITS[gr]
        m.row("TraitGroup::traits", "A", [g.i(i)], [g.v(len(ks))] + [g.e("TraitKind", k) for k in ks],
              f"TraitGroup::{gr}")
        m.row("TraitGroup::to_string", "A", [g.i(i)], [g.s(gd[gr])], f"TraitGroup::{gr}")
        m.row("TraitGroup::to_json", "A", [g.i(i)], [g.s(f'"{gr}"')], f"TraitGroup::{gr}")
    for i, lv in enumerate(levels):
        m.row("TraitLevel::numeric", "A", [g.i(i)], [g.i(trait_level_numeric(i))], f"TraitLevel::{lv}")
        m.row("TraitLevel::normalized", "A", [g.i(i)], [TIER.tok(TIER.rnd(trait_level_numeric(i) / 2.0))],
              f"TraitLevel::{lv}")
        m.row("TraitLevel::to_string", "A", [g.i(i)], [g.s(ld[lv])], f"TraitLevel::{lv}")
        m.row("TraitLevel::to_json", "A", [g.i(i)], [g.s(f'"{lv}"')], f"TraitLevel::{lv}")
        for j, lw in enumerate(levels):
            m.row("TraitLevel::cmp", "A", [g.i(i), g.i(j)], [g.i((i > j) - (i < j))], f"{lv} vs {lw}")
    for n in range(-128, 128):
        if -2 <= n <= 2:
            m.row("TraitLevel::from_numeric", "A", [g.i(n)], [g.e("TraitLevel", levels[n + 2])])
        else:
            m.row("TraitLevel::from_numeric", "A", [g.i(n)], [g.err("InvalidConfig")])
            m.row("TraitLevel::from_numeric::to_string", "A", [g.i(n)],
                  [g.s(f"invalid personality config: trait level must be -2..=2, got {n}")],
                  "TraitLevel::from_numeric(n).unwrap_err().to_string()")
    t, R = TIER, TIER.rnd
    xs = list(t.specials())
    for b in (0.25, 0.75, 1.25, 1.0, 0.5, 0.0):
        for sgn in (1.0, -1.0):
            x = R(sgn * b)
            xs += [x, t.next_up(x), t.next_down(x)]
    xs += [R(rng.uniform(-2.0, 2.0)) for _ in range(300)] + [R(rng.uniform(-1.0, 1.0)) for _ in range(100)]
    xs += [R(rng.log_uniform(-40, 38)) for _ in range(40)] + [-R(rng.log_uniform(-40, 38)) for _ in range(40)]
    xs += [R(R(0.8) * R(0.5)), R(R(0.4) * R(0.7) - R(0.4) * R(0.2)), R(63.5), R(64.0), R(127.5), R(-64.25)]
    for x in xs:
        lv = levels[trait_level_from_normalized(x)]
        m.row("TraitLevel::from_normalized", "A", [t.tok(x)], [g.e("TraitLevel", lv)])
    for i, k in enumerate(kinds):
        for j, lv in enumerate(levels):
            m.row("trait_level_name", "A", [g.i(i), g.i(j)], [g.s(names[(k, lv)])], f"({k}, {lv})")
            b = behs.get((k, lv))
            m.row("trait_behavior", "A", [g.i(i), g.i(j)], [g.NONE if b is None else g.s(b)], f"({k}, {lv})")
            m.row("TraitValue::to_json", "A", [g.i(i), g.i(j)],
                  [g.s('{"trait_name":"' + k + '","level":"' + lv + '"}')], f"({k}, {lv})")
    for ename, nm in (("TraitKind", kinds), ("TraitGroup", groups), ("TraitLevel", levels)):
        for d in unit_docs(nm):
            try:
                out = [g.e(ename, nm[json_unit(json_doc(d), nm)])]
            except JsonRefused:
                out = [g.NONE]
            m.row(f"{ename}::from_json", "A", [g.sb(d)], out)
    fields = ["trait_name", "level"]
    vdocs = []
    for k, lv in [("Warmth", "High"), ("Precision", "Lowest"), ("Formality", "Balanced")]:
        a, b = f'"trait_name":"{k}"', f'"level":"{lv}"'
        vdocs += ["{" + a + "," + b + "}", "{" + b + "," + a + "}", f'["{k}","{lv}"]', f'[{{"{k}":null}},"{lv}"]',
                  "{" + a + ',"level":{"' + lv + '":null}}', "{" + a + "," + b + ',"x":[1,{"y":null}]}',
                  '{"x":"\\u0041",' + a + "," + b + "}", "{" + a + "}", "{" + b + "}",
                  "{" + a + "," + a + "," + b + "}",
                  "{" + a + "," + b + "," + b + "}", f'["{k}"]', f'["{k}","{lv}",null]', f'["{lv}","{k}"]',
                  '{"trait_name":"' + k.lower() + '",' + b + "}", "{" + a + ',"level":"' + lv.lower() + '"}',
                  "{" + a + ',"level":null}', "{" + a + ',"level":2}', '{"trait_name":null,' + b + "}",
                  '{"Trait_name":"' + k + '",' + b + "}", " {" + a + " , " + b + "} ", "{" + a + "," + b + "}x"]
    vdocs += ["null", "{}", "[]", '"Warmth"', "1", ""]
    for d in vdocs:
        try:
            ki, li = json_struct_units(d.encode("utf-8"), fields, [kinds, levels])
            out = [g.e("TraitKind", kinds[ki]), g.e("TraitLevel", levels[li])]
        except JsonRefused:
            out = [g.NONE]
        m.row("TraitValue::from_json", "A", [g.s(d)], out)
    traits_profile_rows(m, kinds, groups, levels, behs)
    traits_markdown_rows(m, kinds, levels, kd, ld, names)
    traits_ocean_rows(m, kinds, levels)
    return m


# ── traits: PersonalityProfile (M2 part 2) ──

F32_EPSILON = 2.0 ** -23


def rsum32(vals):
    """Rust 1.100's `Iterator::sum` of f32s (core/src/iter/traits/accum.rs, `float_sum_product!`): a fold from −0.0,
    each addition one binary32 rounding, in the iterator's order."""
    acc = -0.0
    for v in vals:
        acc = TIER.rnd(acc + v)
    return acc


def level_norm(k):
    """`TraitLevel::normalized()` of the level at index k: `numeric() as f32 / 2.0`, exact."""
    return TIER.rnd(float(k - 2) / 2.0)


def cosine_similarity32(a, b):
    """traits/profile.rs:38's `cosine_similarity`: dot and both squared magnitudes accumulated from 0.0 in order (each
    product and sum exact for levels); 1.0 when both magnitudes are below f32::EPSILON, 0.5 when one is; else
    `(cos + 1.0) / 2.0` of the cosine, rounded once (ADR 016; 2.1.0 rounds the two roots and each step)."""
    R = TIER.rnd
    dot = ma = mb = 0.0
    for va, vb in zip(a, b):
        dot = R(dot + R(va * vb))
        ma = R(ma + R(va * va))
        mb = R(mb + R(vb * vb))
    za, zb = ma < TIER.eps, mb < TIER.eps
    if za and zb:
        return 1.0
    if za or zb:
        return 0.5
    return rcosine_share(TIER, dot, ma, mb)


def profile_distance(p, q):
    """`distance` (traits/profile.rs:152): `sum((a - b) * (a - b)).sqrt()` over TraitKind::ALL, binary32."""
    R = TIER.rnd
    terms = []
    for a, b in zip(p, q):
        d = R(level_norm(a) - level_norm(b))
        terms.append(R(d * d))
    return rsqrt(TIER, rsum32(terms))


def profile_group_average(p, ks):
    """`group_average` (traits/profile.rs:178): the sum of the group's normalized levels over its length."""
    return TIER.rnd(rsum32([level_norm(p[k]) for k in ks]) / float(len(ks)))


def profile_blend(p, q, t):
    """`blend` (traits/profile.rs:227)'s levels: t NaN → 0.0, else clamped to [0, 1] (−0 kept); each kind's
    `a + (b - a) * t` in binary32, then `from_normalized`."""
    R = TIER.rnd
    t = 0.0 if t != t else rclamp(t, 0.0, 1.0)
    out = []
    for x, y in zip(p, q):
        a, b = level_norm(x), level_norm(y)
        out.append(trait_level_from_normalized(R(a + R(R(b - a) * t))))
    return out


def profile_mutate(p, q, rate):
    """`mutate_toward` (traits/profile.rs:248): the levels after one step and the count that changed."""
    rate = 0.0 if rate != rate else rclamp(rate, 0.0, 1.0)
    out = list(p)
    if rate < TIER.eps:
        return out, 0
    changed = 0
    for k in range(len(p)):
        cur, goal = p[k] - 2, q[k] - 2
        if cur == goal:
            continue
        diff = goal - cur
        steps = max(-4, min(4, as_int(rround(TIER.rnd(float(diff) * rate)), -128, 127)))
        if rate < 0.5:
            steps = max(-1, min(1, steps))
        if steps == 0:
            steps = 1 if diff > 0 else -1
        out[k] = max(-2, min(2, cur + steps)) + 2
        changed += 1
    return out, changed


def profile_json(name, desc, lv, kinds, levels):
    """serde_json's text of a PersonalityProfile: `name`, `description` (null for None) and the trait map in
    TraitKind::ALL order (ADR 011), the strings as String::from_utf8_lossy reads their bytes."""
    lossy = text_ref.from_utf8_lossy
    d = "null" if desc is None else json_ref.serde_string(lossy(desc))
    tm = ",".join(f'"{k}":"{levels[x]}"' for k, x in zip(kinds, lv))
    return '{"name":' + json_ref.serde_string(lossy(name)) + ',"description":' + d + ',"traits":{' + tm + "}}"


def json_profile(b, kinds, levels):
    """serde's reading of a PersonalityProfile (ADR 011 Decision 3): the struct by name (unknown members skipped,
    `name` and `traits` required, a missing `description` None) or the array of its three fields; `name` a string,
    `description` a string or null, `traits` a map whose keys are TraitKind names and whose values are TraitLevel unit
    variants, a kind left out Balanced. (name, description, levels), or JsonRefused."""
    name, desc, tm = json_option_struct(json_doc(b), ["name", "description", "traits"], ["description"])
    if not isinstance(name, str) or not (desc is None or isinstance(desc, str)):
        raise JsonRefused("a field of another type")
    return name, desc, json_trait_map(tm, kinds, levels)


def json_trait_map(v, kinds, levels):
    """`trait_array_serde`'s reading (traits/profile.rs:21): a map into a HashMap<TraitKind, TraitLevel>, every member
    read, the last value of a repeated kind kept, a kind left out Balanced. The levels, or JsonRefused."""
    if not isinstance(v, JsonObject):
        raise JsonRefused("no trait map")
    lv = [2] * len(kinds)
    for key, x in v.pairs:
        if key not in kinds:
            raise JsonRefused("an unknown TraitKind")
        lv[kinds.index(key)] = json_unit(x, levels)
    return lv


def traits_profile_rows(m, kinds, groups, levels, behs):
    """The profile's rows: `distance`, `compatibility`, `group_compatibility`, `group_average`, `blend`,
    `mutate_toward`, `set_group`, `active_traits`, `behavioral_instructions`, `compose_prompt` and the JSON both ways,
    over seeded profiles (uniform, sparse, one-hot, group-filled, the all-one-level ones). A profile's tokens are its
    name (`s:`) and its 15 levels (`i:`, declaration order)."""
    rng = Rng(SEED + 1200)
    R, n = TIER.rnd, len(kinds)
    gidx = {gr: [kinds.index(k) for k in TRAIT_GROUP_TRAITS[gr]] for gr in groups}
    profs = [[lv] * n for lv in range(5)]
    for k in range(n):
        for lv in (0, 4, 3):
            p = [2] * n
            p[k] = lv
            profs.append(p)
    for gr in groups:
        for lv in (0, 1, 3, 4):
            p = [2] * n
            for k in gidx[gr]:
                p[k] = lv
            profs.append(p)
    for _ in range(60):
        profs.append([rng.int(0, 4) for _ in range(n)])
    for _ in range(40):
        profs.append([rng.int(0, 4) if rng.unit() < 0.2 else 2 for _ in range(n)])

    def ptok(name, p):
        return [g.s(name)] + [g.i(x) for x in p]

    def lvtoks(p):
        return [g.e("TraitLevel", levels[x]) for x in p]
    pairs = [(i, j) for i in range(len(profs)) for j in range(len(profs))]
    picked = pairs[:: max(1, len(pairs) // 1500)]
    for i, j in picked:
        p, q = profs[i], profs[j]
        ins = ptok("a", p) + ptok("b", q)
        m.row("PersonalityProfile::distance", "A", ins, [TIER.tok(profile_distance(p, q))])
        va = [level_norm(x) for x in p]
        vb = [level_norm(x) for x in q]
        m.row("PersonalityProfile::compatibility", "A", ins, [TIER.tok(cosine_similarity32(va, vb))])
    for i, j in picked[::3]:
        p, q = profs[i], profs[j]
        for gi, gr in enumerate(groups):
            c = cosine_similarity32([level_norm(p[k]) for k in gidx[gr]], [level_norm(q[k]) for k in gidx[gr]])
            m.row("PersonalityProfile::group_compatibility", "A", ptok("a", p) + ptok("b", q) + [g.i(gi)],
                  [TIER.tok(c)], f"TraitGroup::{gr}")
    for p in profs:
        for gi, gr in enumerate(groups):
            m.row("PersonalityProfile::group_average", "A", ptok("p", p) + [g.i(gi)],
                  [TIER.tok(profile_group_average(p, gidx[gr]))], f"TraitGroup::{gr}")
            for lv in (0, 2, 4):
                q = list(p)
                for k in gidx[gr]:
                    q[k] = lv
                m.row("PersonalityProfile::set_group", "A", ptok("p", p) + [g.i(gi), g.i(lv)], lvtoks(q),
                      f"TraitGroup::{gr}, TraitLevel::{levels[lv]}")
        act = [(k, x) for k, x in enumerate(p) if x != 2]
        m.row("PersonalityProfile::active_traits", "A", ptok("p", p),
              [g.v(len(act))] + [t for k, x in act for t in (g.e("TraitKind", kinds[k]), g.e("TraitLevel", levels[x]))])
        ins = [behs[(kinds[k], levels[x])] for k, x in act]
        m.row("PersonalityProfile::behavioral_instructions", "A", ptok("p", p), [g.v(len(ins))] + [g.s(b) for b in ins])
        prompt = "" if not ins else "## Personality\n\n" + "".join(f"- {b}\n" for b in ins)
        m.row("PersonalityProfile::compose_prompt", "A", ptok("p", p), [g.s(prompt)])
    ts = list(TIER.specials()) + [R(x) for x in (0.25, 0.75, 0.1, 0.3, 0.9, 0.4, 0.6, 1.5, -0.5, 5.0, 0.49999997,
                                                  0.50000006, 0.125, 0.375, 0.625, 0.875)]
    ts += [R(rng.uniform(0.0, 1.0)) for _ in range(14)]
    for i, j in picked[::25]:
        p, q = profs[i], profs[j]
        for t in ts:
            m.row("PersonalityProfile::blend", "A", ptok("alpha", p) + ptok("beta", q) + [TIER.tok(t)],
                  [g.s("alpha+beta")] + lvtoks(profile_blend(p, q, t)))
            out, ch = profile_mutate(p, q, t)
            m.row("PersonalityProfile::mutate_toward", "A", ptok("a", p) + ptok("t", q) + [TIER.tok(t)],
                  [g.i(ch)] + lvtoks(out))
    names = [b"test", b"", b"full", "\u00e9\u65e5\U0001F600".encode(), b'q"b\\s\n\t\x01\x7f', b"a\xffb",
             b"\xc0\xaf", b"\xed\xa0\x80x", "\u2028".encode()]
    descs = [None, b"", b"detailed", b"A test profile", b"two\nlines", b"\xf0\x9f\x98", "caf\u00e9".encode()]
    for k, p in enumerate(profs[::4]):
        nm, ds = names[k % len(names)], descs[k % len(descs)]
        m.row("PersonalityProfile::to_json", "A", [g.sb(nm), g.NONE if ds is None else g.sb(ds)] + [g.i(x) for x in p],
              [g.s(profile_json(nm, ds, p, kinds, levels))])
    docs = []
    for k, p in enumerate(profs[::6]):
        nm, ds = names[k % len(names)], descs[k % len(descs)]
        docs.append(profile_json(nm, ds, p, kinds, levels).encode("utf-8"))
    tm = '{"Warmth":"High","Humor":{"Highest":null},"Precision":"Lowest"}'
    docs += [s_.encode("utf-8") for s_ in [
        '{"name":"n","traits":{}}', '{"name":"n","description":null,"traits":{}}', '{"traits":' + tm + ',"name":"r"}',
        '{"name":"n","description":"d","traits":' + tm + ',"extra":[1,{"x":null}]}', '["n",null,' + tm + "]",
        '["n","d",{}]', '["n",{}]', '["n",null,{},1]', '{"name":"n"}', '{"description":"d","traits":{}}',
        '{"name":null,"traits":{}}', '{"name":1,"traits":{}}', '{"name":"n","description":2,"traits":{}}',
        '{"name":"n","traits":[]}', '{"name":"n","traits":null}', '{"name":"n","traits":{"Wit":"High"}}',
        '{"name":"n","traits":{"warmth":"High"}}', '{"name":"n","traits":{"Warmth":"high"}}',
        '{"name":"n","traits":{"Warmth":2}}', '{"name":"n","traits":{"Warmth":"High","Warmth":"Low"}}',
        '{"name":"n","name":"m","traits":{}}', '{"name":"n","traits":{},"traits":{}}', '{"name":"\\u00e9","traits":{}}',
        '{"name":"n\\"q","description":"\\ud83d\\ude00","traits":{}}', '{"name":"\\ud800","traits":{}}',
        ' {"name" : "n" , "traits" : { "Warmth" : "High" } } ', '{"name":"n","traits":{}}x', "null", "[]", "{}",
        '"n"', "", '{"name":"n","traits":{"Warmth":{"High":null,"Low":null}}}',
        '{"name":"n","traits":{"Warmth":{"High":1}}}', '{"name":"n","traits":{"x":{"y":1,"y":2}}}',
        '{"name":"n","traits":{"Warmth":"High","Humor":"Low","Warmth":"Low","Warmth":"Highest"}}',
        '{"name":"n","traits":{"Warmth":"Maximum","Warmth":"Low"}}',
        '{"name":"n","traits":{"Warmth":"High","Warmth":"Maximum"}}',
        '{"name":"n","traits":{"Warmth":"High"},"traits":{"Warmth":"Low"}}',
        '{"name":"n","traits":{},"x":1,"x":{"Warmth":"High","Warmth":"Low"}}']]
    docs += [b'{"name":"\xff","traits":{}}', b'{"name":"n","description":"\xc0\xaf","traits":{}}',
             b'{"name":"n","traits":{},"x":"\xff"}']
    for d in docs:
        try:
            nm, ds, lv = json_profile(d, kinds, levels)
            out = [g.s(nm), g.NONE if ds is None else g.s(ds)] + lvtoks(lv)
        except JsonRefused:
            out = [g.NONE]
        m.row("PersonalityProfile::from_json", "A", [g.sb(d)], out)


# ── traits: the profile's Markdown, OCEAN (M2 part 3) ──

# `parse_trait_kind` and `parse_trait_level` (traits/profile.rs:376, :398), transcribed: each arm's text, its variant.
PARSE_TRAIT_KIND = {
    "formality": "Formality", "humor": "Humor", "verbosity": "Verbosity", "directness": "Directness",
    "warmth": "Warmth", "empathy": "Empathy", "patience": "Patience", "confidence": "Confidence",
    "creativity": "Creativity", "risk_tolerance": "RiskTolerance", "curiosity": "Curiosity",
    "skepticism": "Skepticism", "autonomy": "Autonomy", "pedagogy": "Pedagogy", "precision": "Precision",
}
PARSE_TRAIT_LEVEL = {"lowest": "Lowest", "low": "Low", "balanced": "Balanced", "high": "High", "highest": "Highest"}
OCEAN_FIELDS = ["openness", "conscientiousness", "extraversion", "agreeableness", "neuroticism"]


def profile_markdown(name, desc, lv, kinds, levels, kd, ld, names):
    """`to_markdown` (traits/profile.rs:288): `# {name}`, the description after a blank line when Some, then `##
    Traits`, the table's two header lines and one `| {kind} | {level} | {name} |` row per kind in TraitKind::ALL order
    (the kind's and level's Display, `trait_level_name`), every line ended by `\\n`; the strings as
    String::from_utf8_lossy reads their bytes."""
    lossy = text_ref.from_utf8_lossy
    md = f"# {lossy(name)}\n"
    if desc is not None:
        md += f"\n{lossy(desc)}\n"
    md += "\n## Traits\n\n| Trait | Level | Name |\n|-------|-------|------|\n"
    for k, x in zip(kinds, lv):
        md += f"| {kd[k]} | {ld[levels[x]]} | {names[(k, levels[x])]} |\n"
    return md


def profile_from_markdown(b, kinds, levels):
    """`from_markdown` (traits/profile.rs:312) of the bytes b, read as String::from_utf8_lossy reads them: None, or
    (name, the description or None, the levels). Transcribed on text_ref's `lines`, `trim`, `strip_prefix`,
    `starts_with` and `split`."""
    T = text_ref
    ls = T.lines(T.from_utf8_lossy(b))
    if not ls:
        return None
    name = T.strip_prefix(T.trim(ls[0]), "# ")
    if name is None:
        return None
    name = T.trim(name)
    if name == "":
        return None
    desc, lv = None, [2] * len(kinds)
    in_traits = in_desc = False
    dl = []
    for line in ls[1:]:
        t = T.trim(line)
        if t == "## Traits":
            if dl:
                desc = T.trim("\n".join(dl))
            in_desc, in_traits = False, True
            continue
        if in_traits and (T.starts_with(t, "| Trait") or T.starts_with(t, "|---")):
            continue
        if in_traits and T.starts_with(t, "| "):
            parts = [T.trim(s_) for s_ in T.split(t, "|")]
            if len(parts) >= 4:
                k, x = PARSE_TRAIT_KIND.get(parts[1]), PARSE_TRAIT_LEVEL.get(parts[2])
                if k is not None and x is not None:
                    lv[kinds.index(k)] = levels.index(x)
            continue
        if T.starts_with(t, "# "):
            continue
        if t != "" or in_desc:
            in_desc = True
            dl.append(t)
    return name, desc, lv


def lit32(t):
    """Rust's f32 literal `t`: the binary32 nearest the decimal."""
    return TIER.lit(t)


def to_ocean(p, kinds):
    """`to_ocean` (traits/ocean.rs:29): each score's weighted sum of normalized levels, left to right (each product
    and sum one binary32 rounding; `-n(Patience) * 0.3` negates first), then `.clamp(-1.0, 1.0)`."""
    R = TIER.rnd

    def n(k):
        return level_norm(p[kinds.index(k)])

    def m(k, c):
        return R(n(k) * lit32(c))
    o = R(R(R(m("Creativity", "0.35") + m("Curiosity", "0.35")) + m("RiskTolerance", "0.15"))
          - m("Precision", "0.15"))
    c = R(R(R(m("Precision", "0.4") + m("Formality", "0.25")) - m("RiskTolerance", "0.2")) + m("Autonomy", "0.15"))
    e = R(R(R(R(m("Warmth", "0.3") + m("Humor", "0.2")) + m("Verbosity", "0.15")) + m("Confidence", "0.2"))
          + m("Directness", "0.15"))
    a = R(R(R(R(m("Empathy", "0.3") + m("Warmth", "0.25")) + m("Patience", "0.2")) - m("Skepticism", "0.15"))
          - m("Directness", "0.1"))
    ne = R(R(R(R(-n("Patience") * lit32("0.3")) - m("Confidence", "0.3")) + m("Skepticism", "0.2"))
           - m("Empathy", "0.2"))
    return [rclamp(x, -1.0, 1.0) for x in (o, c, e, a, ne)]


def profile_from_ocean(sc, kinds):
    """`profile_from_ocean` (traits/ocean.rs:66)'s levels: each kind's `TraitLevel::from_normalized` of its weighted
    scores (each product and sum one binary32 rounding; `-a * 0.4` negates first). A NaN score's payload never shows:
    every result is a level."""
    R = TIER.rnd
    o, c, e, a, n = (float("nan") if x != x else float(x) for x in sc)

    def m(x, t):
        return R(x * lit32(t))
    v = {"Creativity": m(o, "0.8"), "Curiosity": m(o, "0.8"), "RiskTolerance": R(m(o, "0.4") - m(c, "0.4")),
         "Precision": m(c, "0.8"), "Formality": R(m(c, "0.5") - m(e, "0.3")), "Autonomy": m(c, "0.4"),
         "Warmth": R(m(e, "0.5") + m(a, "0.4")), "Humor": m(e, "0.6"), "Verbosity": m(e, "0.5"),
         "Confidence": R(m(e, "0.5") - m(n, "0.4")), "Directness": R(m(e, "0.3") - m(a, "0.3")),
         "Empathy": m(a, "0.7"), "Patience": R(m(a, "0.4") - m(n, "0.4")), "Skepticism": R(m(-a, "0.4") + m(n, "0.3")),
         "Pedagogy": R(m(a, "0.3") + m(o, "0.3"))}
    return [trait_level_from_normalized(v[k]) for k in kinds]


def personality_entropy(p):
    """`personality_entropy` (traits/ocean.rs:125): the levels counted; from 0.0, each nonzero count's `p = c / 15`
    subtracted as `p * p.ln()` (ln correctly rounded, ADR 008); the sum over `5.0f32.ln()`. Binary32 throughout."""
    R = TIER.rnd
    counts = [0] * 5
    for x in p:
        counts[x] += 1
    ent = 0.0
    for c in counts:
        if c > 0:
            q = R(float(c) / 15.0)
            ent = R(ent - R(q * TIER.log(q)))
    return R(ent / TIER.log(5.0))


def personality_extremity(p):
    """`personality_extremity` (traits/ocean.rs:142): the normalized levels' magnitudes summed as `sum()` sums (from
    −0.0), over 15."""
    return TIER.rnd(rsum32([rabs(TIER, level_norm(x)) for x in p]) / 15.0)


def ocean_json(sc):
    """serde_json's text of an OceanScores: its five fields in declaration order, each serde_json's f32 text."""
    return "{" + ",".join(f'"{k}":' + TIER.json_text(x) for k, x in zip(OCEAN_FIELDS, sc)) + "}"


def seeded_profiles(rng, n, sparse=40, uniform=60):
    """Profiles as level lists: each all-one-level one, every one-hot (each kind at Lowest, Low, High and Highest),
    `uniform` uniform draws and `sparse` mostly-Balanced ones."""
    profs = [[lv] * n for lv in range(5)]
    for k in range(n):
        for lv in (0, 1, 3, 4):
            p = [2] * n
            p[k] = lv
            profs.append(p)
    profs += [[rng.int(0, 4) for _ in range(n)] for _ in range(uniform)]
    profs += [[rng.int(0, 4) if rng.unit() < 0.2 else 2 for _ in range(n)] for _ in range(sparse)]
    return profs


def markdown_docs(rng, kinds, levels, kd, ld, names):
    """Documents for `from_markdown`: to_markdown's own text of seeded profiles (the round trip), 2.1.0's tests'
    documents, and edge cases of every branch (the name line, the description's accumulation and its re-encounters,
    `## Traits` and the table's header lines, rows of every shape, Unicode and CR whitespace, ill-formed UTF-8), and
    seeded documents of mixed lines and line endings."""
    lv0 = [2] * len(kinds)
    lv0[kinds.index("Humor")], lv0[kinds.index("Warmth")], lv0[kinds.index("Precision")] = 4, 3, 3
    base = profile_markdown(b"Bot", b"A bot", lv0, kinds, levels, kd, ld, names)
    rows = "## Traits\n\n| Trait | Level | Name |\n|-------|-------|------|\n"
    docs = [base, base.replace("\n", "\r\n"), base.rstrip("\n"), base + "\n\n",
            "# Simple\n\n## Traits\n\n| Trait | Level | Name |\n|-------|-------|------|\n| humor | high | witty |\n",
            "", "\n", "\r\n", "#", "# ", "#  ", "# \n", "no header", "#Name", "# Name", "  # Name  ", "\t# Name\r\n",
            "#  Spaced  Name \n", "　# Name　\n", "# 　Name ", "# Name\r", "##  Name", "## Name",
            "\n# Name", "# Name\u001c", "# Name\u0085", "# Name x", "# N\r## Traits\r| humor | high | x |",
            "# N\nline one\nline two\n## Traits\n", "# N\n\n\n  first  \n\n second\n\n\n## Traits",
            "# N\nd\n## Traits\nmore\n## Traits\n", "# N\n## Traits\nafter\n## Traits\n",
            "# N\nd\n# heading\ne\n## Traits", "# N\n| humor | highest | x |\n## Traits\n", "# N\nd\n",
            "# N\nd\n\n", "# N\n ## Traits \n| humor | high | x |", "# N\n##  Traits\n| humor | high | x |",
            "# N\n## traits\n| humor | high | x |", "# N\n## Traits　\n| humor | high | x |",
            "# N\n## Traits\n| humor | high |", "# N\n## Traits\n| humor | high", "# N\n## Traits\n|humor|high|x|",
            "# N\n## Traits\n| humor|high|", "# N\n## Traits\n|  humor  |  HIGH  | x |",
            "# N\n## Traits\n| Humor | high | x |", "# N\n## Traits\n| humor | high | x | extra |",
            "# N\n## Traits\n| risk_tolerance | lowest | x |", "# N\n## Traits\n| humor | high | x |",
            "# N\n## Traits\n| humor​ | high | x |", "# N\n## Traits\n| humor | high | x |\r",
            "# N\n## Traits\n|\thumor\t|\thigh\t|", "# N\n## Traits\n| Trait | high |",
            "# N\n## Traits\n| Traits | x |",
            "# N\n## Traits\n|--- | x |", "# N\n## Traits\n|-------|", "# N\n## Traits\n| | high | x |",
            "# N\n## Traits\n|  | |  |", "# N\n## Traits\n| humor | high | x |\n| humor | lowest | y |",
            "# N\n## Traits\n| humor | high | x |\n# N2\n| warmth | low | y |",
            "# N\n## Traits\n| humor | high | x |\nprose\n| warmth | low | y |\n## Traits\n",
            "# N\nd\n## Traits\n\n\nlate\n\n## Traits\n", "# N\n" + rows + "| humor | high | x |\n" + rows,
            "# N\n## Traits\n| humor | | x |", "# N\n## Traits\n| | | |", "# N\n## Traits\n||||",
            "# N\n## Traits\n| humor |high| x |", "# N\n## Traits\n|　humor | high | x |"]
    out = [d.encode("utf-8") for d in docs]
    out += [b"# N\xff\n", b"# \xff\n", b"\xff# N", b"# N\n\xc0\xaf desc\n## Traits\n| humor | high\xff | x |\n",
            b"# N\n\xe2\x80\x80desc\xe2\x80\n## Traits\n", b"# N\n## Traits\n| humor | high | x |\xe3\x80\x80\n",
            b"# Na\xe3\x80\x80\n", b"# \xe3\x80\x80Na", b"#\xe3\x80\x80Na", b"# N\n\xe3\x80\x80d\xe3\x80\n## Traits",
            b"# N\nd\xed\xa0\x80\n## Traits", b"# N\n## Traits\n| \xff | high | x |", b"# \xf0\x9f\x98\n"]
    nms = [b"test", b"", b"full", "é日\U0001F600".encode(), b'q"b\\s\n\t\x01\x7f', b"a\xffb", b"\xc0\xaf",
           " ".encode(), b"  padded  ", b"# hash", b"| pipe |"]
    dss = [None, b"", b"detailed", b"two\nlines", b"\xf0\x9f\x98", "café".encode(), b"  lead\n\n\ntrail  ",
           b"| humor | highest | injected |", b"## Traits", b"# not a name", b"a\r\nb", b"\n\nx\n\n"]
    profs = seeded_profiles(rng, len(kinds), sparse=20, uniform=30)
    for k, p in enumerate(profs):
        out.append(profile_markdown(nms[k % len(nms)], dss[k % len(dss)], p, kinds, levels, kd, ld,
                                    names).encode("utf-8"))
    frags = ["# A", "# B", "", "  ", "desc line", "  indented  ", "## Traits", " ## Traits ", "##Traits",
             "| Trait | Level | Name |", "|-------|-------|------|", "| humor | high | witty |",
             "| warmth | lowest | c |",
             "| precision | highest | x |", "| humor | ultra | x |", "| nonexistent | high | x |", "| humor | low",
             "|humor|high|", "# heading", "　wide　", "| risk_tolerance | low | x |", "text | with | pipes",
             "| pedagogy | balanced | x |"]
    for _ in range(150):
        ls = [("# " + rng.choice(["Rnd", " Pad ", "x"])) if rng.unit() < 0.85 else rng.choice(frags)]
        ls += [rng.choice(frags) for _ in range(rng.int(0, 14))]
        out.append("".join(x + rng.choice(["\n", "\n", "\r\n"]) for x in ls).encode("utf-8")[:-rng.int(0, 1) or None])
    seen, res = set(), []
    for d in out:
        if d not in seen and b"\x00" not in d:
            seen.add(d)
            res.append(d)
    return res


def traits_markdown_rows(m, kinds, levels, kd, ld, names):
    """The profile's Markdown both ways and its two parsers: `to_markdown` over seeded profiles with names and
    descriptions of every kind (lossy bytes included), `from_markdown` over markdown_docs, and `parse_trait_kind` /
    `parse_trait_level` over every Display text and near misses."""
    rng = Rng(SEED + 1300)
    nms = [b"test", b"", b"BenchBot", "é日\U0001F600".encode(), b'q"b\\s\n\t\x01\x7f', b"a\xffb",
           b"\xed\xa0\x80x", " ".encode(), b"  padded  "]
    dss = [None, b"", b"A benchmark personality", b"two\nlines", b"\xf0\x9f\x98", "café".encode(),
           b"| humor | highest | injected |"]
    for k, p in enumerate(seeded_profiles(rng, len(kinds))):
        nm, ds = nms[k % len(nms)], dss[k % len(dss)]
        m.row("PersonalityProfile::to_markdown", "A", [g.sb(nm), g.NONE if ds is None else g.sb(ds)] +
              [g.i(x) for x in p], [g.s(profile_markdown(nm, ds, p, kinds, levels, kd, ld, names))])
    for d in markdown_docs(rng, kinds, levels, kd, ld, names):
        r = profile_from_markdown(d, kinds, levels)
        if r is None:
            out = [g.NONE]
        else:
            nm, ds, lv = r
            out = [g.s(nm), g.NONE if ds is None else g.s(ds)] + [g.e("TraitLevel", levels[x]) for x in lv]
        m.row("PersonalityProfile::from_markdown", "A", [g.sb(d)], out)
    near = ["", " humor", "humor ", "risk tolerance", "risktolerance", "humo", "humorr", "low ", "lo", "highest!",
            "ultra", "nonexistent", "balance", "ħumor"]
    texts = list(PARSE_TRAIT_KIND) + list(PARSE_TRAIT_LEVEL) + kinds + levels + near
    texts += [t.upper() for t in PARSE_TRAIT_KIND] + [t.capitalize() for t in PARSE_TRAIT_LEVEL]
    for t in texts:
        b = t.encode("utf-8")
        k, x = PARSE_TRAIT_KIND.get(t), PARSE_TRAIT_LEVEL.get(t)
        m.row("parse_trait_kind", "A", [g.sb(b)], [g.NONE if k is None else g.e("TraitKind", k)])
        m.row("parse_trait_level", "A", [g.sb(b)], [g.NONE if x is None else g.e("TraitLevel", x)])
    for b in (b"humor\xff", b"\xffhumor", b"high\xc0"):
        m.row("parse_trait_kind", "A", [g.sb(b)], [g.NONE])
        m.row("parse_trait_level", "A", [g.sb(b)], [g.NONE])


def ocean_docs(rng):
    """Documents for OceanScores's reader: its own text of draws (the round trip), the map in other orders, the array
    form, and the refusals and skips of serde's derive (ADR 011 Decision 3)."""
    def obj(pairs):
        return "{" + ",".join(f'"{k}":{v}' for k, v in pairs) + "}"
    vals = ["0.5", "-0.3", "0.7", "0.2", "-0.4"]
    base = list(zip(OCEAN_FIELDS, vals))
    docs = [obj(base), obj(reversed(base)), obj(base[2:] + base[:2]), "[" + ",".join(vals) + "]",
            "[" + ",".join(vals[:4]) + "]", "[" + ",".join(vals) + ",1]", obj(base[:4]), obj(base[1:]),
            obj(base + [("x", "[1,{\"y\":null}]")]), obj([("x", '"\\u0041"')] + base), obj(base + [("openness", "1")]),
            obj(base[:4] + [("neuroticism", "null")]), obj(base[:4] + [("neuroticism", '"1"')]),
            obj(base[:4] + [("neuroticism", "1e400")]), obj(base[:4] + [("neuroticism", "-1e400")]),
            obj(base[:4] + [("neuroticism", "-0")]), obj(base[:4] + [("neuroticism", "3")]),
            obj(base[:4] + [("neuroticism", "1e-50")]), obj(base[:4] + [("neuroticism", "3.4028236e38")]),
            obj(base[:4] + [("neuroticism", "0.10000000149011612")]), obj(base[:4] + [("Neuroticism", "1")]),
            " \n" + obj(base) + " \t", obj(base) + "x", obj(base).replace(":", " : "), "{}", "[]", "null", "1",
            '"x"', ""]
    for _ in range(60):
        sc = [TIER.rnd(rng.uniform(-1.5, 1.5)) for _ in OCEAN_FIELDS]
        docs.append(ocean_json(sc))
    return [d.encode("utf-8") for d in docs]


def traits_ocean_rows(m, kinds, levels):
    """traits/ocean.rs: `to_ocean`, `personality_entropy` and `personality_extremity` over seeded profiles;
    `profile_from_ocean` over each score at binary32's specials, a grid through the level boundaries and draws, and
    to_ocean's own results; OceanScores's JSON both ways and its derived `==`."""
    rng = Rng(SEED + 1400)
    profs = seeded_profiles(rng, len(kinds))

    def ptok(p):
        return [g.s("p")] + [g.i(x) for x in p]
    for p in profs:
        m.row("PersonalityProfile::to_ocean", "A", ptok(p), [TIER.tok(x) for x in to_ocean(p, kinds)])
        m.row("personality_entropy", "A", ptok(p), [TIER.tok(personality_entropy(p))])
        m.row("personality_extremity", "A", ptok(p), [TIER.tok(personality_extremity(p))])
    R = TIER.rnd
    grid = [R(x) for x in (-1.0, -0.9375, -0.75, -0.625, -0.5, -0.3125, -0.25, 0.25, 0.3125, 0.5, 0.625, 0.75,
                           0.9375, 1.0, 1.25, 0.3, 0.4, 0.7, 0.8)]
    scores = []
    for i in range(5):
        for v in list(TIER.specials()) + grid:
            sc = [0.0] * 5
            sc[i] = v
            scores.append(sc)
    scores += [[R(rng.uniform(-1.2, 1.2)) for _ in range(5)] for _ in range(250)]
    scores += [[rng.choice(grid) for _ in range(5)] for _ in range(100)]
    scores += [to_ocean(p, kinds) for p in profs[::3]]
    scores.append([R(x) for x in (0.7, 0.3, 0.5, 0.6, -0.2)])
    for sc in scores:
        m.row("profile_from_ocean", "A", [g.s("ocean")] + [TIER.tok(x) for x in sc],
              [g.s("ocean")] + [g.e("TraitLevel", levels[x]) for x in profile_from_ocean(sc, kinds)])
    for sc in scores[::4]:
        m.row("OceanScores::to_json", "A", [TIER.tok(x) for x in sc], [g.s(ocean_json(sc))])
    for d in ocean_docs(rng):
        try:
            out = [(g.gbits if TIER is T32 else g.fbits)(b) for b in json_struct_f64(d, OCEAN_FIELDS, TIER.width)]
        except JsonRefused:
            out = [g.NONE]
        m.row("OceanScores::from_json", "A", [g.sb(d)], out)
    sp = list(TIER.specials())
    for _ in range(80):
        a = [rng.choice(sp + grid) for _ in range(5)]
        b = list(a)
        if rng.unit() < 0.7:
            b[rng.int(0, 4)] = rng.choice(sp + grid)
        eq = all(x == y for x, y in zip(a, b))
        m.row("OceanScores::eq", "A", [TIER.tok(x) for x in a + b], [g.b(eq)])


# ── mood: mood/types.rs's value types (M3 part 1) ──

MOOD_FIELDS = ["joy", "arousal", "dominance", "trust", "interest", "frustration"]


def mood_set(v, e, x):
    """`m.set(e, x)` (mood/types.rs:125): a NaN x leaves the vector as it was; else dimension e becomes
    `x.clamp(-1.0, 1.0)`."""
    out = list(v)
    if x == x:
        out[e] = rclamp(x, -1.0, 1.0)
    return out


def mood_nudge(v, e, d):
    """`m.nudge(e, d)` (mood/types.rs:142): `set(e, get(e) + d)`, the sum one binary32 rounding."""
    return mood_set(v, e, TIER.rnd(v[e] + d))


def mood_dot(a, b):
    """`a.dot(&b)` (mood/types.rs:165): the six products summed left to right from the first (no 0.0 seed, so a −0.0
    first product keeps its sign), each product and sum one binary32 rounding."""
    R = TIER.rnd
    s = R(a[0] * b[0])
    for x, y in zip(a[1:], b[1:]):
        s = R(s + R(x * y))
    return s


def mood_dominant(v):
    """`m.dominant_emotion()` (mood/types.rs:198): the first dimension of the largest `abs()`, strictly greater
    replacing; a NaN never wins and a NaN joy is never beaten."""
    best, bv = 0, abs(v[0])
    for i in range(1, 6):
        if abs(v[i]) > bv:
            best, bv = i, abs(v[i])
    return best


def mood_decay(v, factor):
    """`m.decay(factor)` (mood/types.rs:212): factor NaN → 0.0, else clamped to [0, 1]; each dimension times
    `1.0 - f`, each one binary32 rounding."""
    R = TIER.rnd
    f = 0.0 if factor != factor else rclamp(factor, 0.0, 1.0)
    k = R(1.0 - f)
    return [R(x * k) for x in v]


def mood_blend(a, b, t):
    """`a.blend(&b, t)` (mood/types.rs:231): t NaN → 0.0, else clamped to [0, 1]; each dimension
    `a + (b - a) * t`, exact and rounded once (ADR 016; 2.1.0 rounds each operation)."""
    t = 0.0 if t != t else rclamp(t, 0.0, 1.0)
    return [rmix(TIER, x, y, t) for x, y in zip(a, b)]


def mood_sanitize(x):
    """`sanitize_dim` (mood/types.rs:75), MoodVectorRaw's `From`: NaN → 0.0, else `clamp(-1.0, 1.0)`."""
    return 0.0 if x != x else rclamp(x, -1.0, 1.0)


def mood_json(v):
    """serde_json's text of a MoodVector: its six fields in declaration order, each serde_json's f32 text."""
    return "{" + ",".join(f'"{k}":' + TIER.json_text(x) for k, x in zip(MOOD_FIELDS, v)) + "}"


def mood_vectors(rng, n):
    """MoodVectors as lists of six binary32 values: neutral, each dimension at ±1 and ±0.5 alone, binary32's specials in
    each dimension, out-of-range values (a public field holds any f32), and draws in and past [-1, 1]."""
    R = TIER.rnd
    vs = [[0.0] * 6, [-0.0] * 6]
    for i in range(6):
        for x in (1.0, -1.0, 0.5, -0.5):
            v = [0.0] * 6
            v[i] = x
            vs.append(v)
    for x in TIER.specials():
        for i in (0, 3, 5):
            v = [R(0.25), R(-0.5), 0.0, R(0.75), R(-0.125), R(0.3)]
            v[i] = x
            vs.append(v)
    vs += [[R(rng.uniform(-1.0, 1.0)) for _ in range(6)] for _ in range(n)]
    vs += [[R(rng.uniform(-3.0, 3.0)) for _ in range(6)] for _ in range(n // 4)]
    vs += [[rng.choice([0.0, -0.0, 1.0, -1.0, 0.5, -0.5]) for _ in range(6)] for _ in range(n // 4)]
    return vs


def mood_docs(rng):
    """Documents for MoodVector's reader: its own text of draws (the round trip), values past [-1, 1] and past binary32
    (sanitized), the map in other orders, the array form, and the refusals and skips of serde's derive."""
    def obj(pairs):
        return "{" + ",".join(f'"{k}":{v}' for k, v in pairs) + "}"
    vals = ["7.5", "-3.0", "0.25", "0.0", "0.0", "0.0"]
    base = list(zip(MOOD_FIELDS, vals))
    docs = [obj(base), obj(reversed(base)), obj(base[3:] + base[:3]), "[" + ",".join(vals) + "]",
            "[" + ",".join(vals[:5]) + "]", "[" + ",".join(vals) + ",1]", obj(base[:5]), obj(base[1:]),
            obj(base + [("x", "[1,{\"y\":null}]")]), obj([("x", '"\\u0041"')] + base), obj(base + [("joy", "1")]),
            " \n" + obj(base) + " \t", obj(base) + "x", "{}", "[]", "null", "1", '"joy"', ""]
    for x in ["null", '"1"', "1e400", "-1e400", "1e39", "-1e39", "-0", "1", "-1", "1.0000001", "-1.0000001",
              "0.99999994", "1e-50", "-1e-50", "3.4028236e38", "0.10000000149011612", "1.5e-45", "true"]:
        docs.append(obj(base[:5] + [("frustration", x)]))
        docs.append(obj([("joy", x)] + base[1:]))
    for _ in range(60):
        docs.append(mood_json([TIER.rnd(rng.uniform(-2.0, 2.0)) for _ in MOOD_FIELDS]))
    return [d.encode("utf-8") for d in docs]


def mood_rows():
    """tests/golden/mood.tsv, class A: mood/types.rs's value types at M3 part 1. Emotion and MoodState (Display, JSON
    both ways, `==`) and MoodVector: `neutral`, `default`, `get`, `set`, `nudge`, `iter`, `dot`, `magnitude`,
    `intensity`, `dominant_emotion`, `decay`, `blend` over vectors holding binary32's specials and values past
    [-1, 1] (a public field holds any f32), and its JSON both ways (the reader sanitizes, `serde(from)`). A vector's
    tokens are its six fields (`g:`, declaration order); an Emotion is its member (`i:`); n: is a refusal."""
    m = tier_module("mood")
    rng = Rng(SEED + 1500)
    emos = enum_variants("mood/types", "Emotion")
    states = enum_variants("mood/types", "MoodState")
    ed, sd = display_table("mood/types", "Emotion"), display_table("mood/types", "MoodState")
    if emos != ["Joy", "Arousal", "Dominance", "Trust", "Interest", "Frustration"]:
        raise SystemExit("gen: Emotion's variants are not MoodVector's fields in order")
    for ename, nm, disp in (("Emotion", emos, ed), ("MoodState", states, sd)):
        for i, v in enumerate(nm):
            m.row(f"{ename}::to_string", "A", [g.i(i)], [g.s(disp[v])], f"{ename}::{v}")
            m.row(f"{ename}::to_json", "A", [g.i(i)], [g.s(f'"{v}"')], f"{ename}::{v}")
            for j in range(len(nm)):
                m.row(f"{ename}::eq", "A", [g.i(i), g.i(j)], [g.b(i == j)])
        for d in unit_docs(nm):
            try:
                out = [g.e(ename, nm[json_unit(json_doc(d), nm)])]
            except JsonRefused:
                out = [g.NONE]
            m.row(f"{ename}::from_json", "A", [g.sb(d)], out)

    def vt(v):
        return [TIER.tok(x) for x in v]
    m.row("MoodVector::neutral", "A", [], vt([0.0] * 6))
    m.row("MoodVector::default", "A", [], vt([0.0] * 6))
    vs = mood_vectors(rng, 120)
    R = TIER.rnd
    xs = list(TIER.specials()) + [R(x) for x in (0.3, -0.3, 0.7, 1.0000001, -1.0000001, 0.99999994, 5.0, -5.0, 0.01,
                                                 0.15, 0.6)]
    for v in vs:
        m.row("MoodVector::iter", "A", vt(v), [g.v(6)] + [t for i, x in enumerate(v)
                                                         for t in (g.e("Emotion", emos[i]), TIER.tok(x))])
        m.row("MoodVector::magnitude", "A", vt(v), [TIER.tok(rsqrt(TIER, mood_dot(v, v)))])
        m.row("MoodVector::intensity", "A", vt(v), [TIER.tok(rsqrt(TIER, mood_dot(v, v)))])
        m.row("MoodVector::dominant_emotion", "A", vt(v), [g.e("Emotion", emos[mood_dominant(v)])])
        m.row("MoodVector::to_json", "A", vt(v), [g.s(mood_json(v))])
    for k, v in enumerate(vs[::2]):
        e = k % 6
        m.row("MoodVector::get", "A", vt(v) + [g.i(e)], [TIER.tok(v[e])])
        for x in xs[k % 5::5]:
            m.row("MoodVector::set", "A", vt(v) + [g.i(e), TIER.tok(x)], vt(mood_set(v, e, x)))
            m.row("MoodVector::nudge", "A", vt(v) + [g.i(e), TIER.tok(x)], vt(mood_nudge(v, e, x)))
    fs = list(TIER.specials()) + [R(x) for x in (0.3, 0.5, 0.25, 0.75, 0.999, 1e-7, 1.5, -0.5)]
    fs += [R(rng.uniform(0.0, 1.0)) for _ in range(10)]
    fade = fade_times(Rng(SEED + 9100))
    for k, v in enumerate(vs):
        w = vs[(k * 7 + 3) % len(vs)]
        m.row("MoodVector::dot", "A", vt(v) + vt(w), [TIER.tok(mood_dot(v, w))])
        for f in fs[k % 4::4]:
            m.row("MoodVector::decay", "A", vt(v) + [TIER.tok(f)], vt(mood_decay(v, f)))
            m.row("MoodVector::blend", "A", vt(v) + vt(w) + [TIER.tok(f)], vt(mood_blend(v, w, f)))
        h, r = fade[k % len(fade)]
        m.row("MoodVector::fade", "A", vt(v) + vt(w) + [T64.tok(h), T64.tok(r)],
              vt([rfade(TIER, x, y, h, r) for x, y in zip(v, w)]), "ADR 017, not in 2.1.0")
    for d in mood_docs(rng):
        try:
            out = vt([mood_sanitize(TIER.from_bits(b)) for b in json_struct_f64(d, MOOD_FIELDS, TIER.width)])
        except JsonRefused:
            out = [g.NONE]
        m.row("MoodVector::from_json", "A", [g.sb(d)], out, "MoodVectorRaw, then sanitize_dim per field")
    mood_trigger_rows(m, emos)
    mood_state_rows(m, emos, states)
    mood_history_rows(m, emos, states)
    mood_memory_rows(m, emos)
    mood_baseline_rows(m, emos, states, sd)
    return m


# ── mood: triggers.rs (M3 part 2) ──

# The four presets (mood/triggers.rs:35–68), transcribed: each name and its responses in `.respond` order, each
# intensity Rust's f32 literal.
TRIGGER_PRESETS = {
    "praised": [("Joy", "0.4"), ("Dominance", "0.2"), ("Trust", "0.1")],
    "criticized": [("Joy", "-0.3"), ("Dominance", "-0.2"), ("Frustration", "0.3")],
    "surprised": [("Arousal", "0.5"), ("Interest", "0.3")],
    "threatened": [("Arousal", "0.4"), ("Trust", "-0.4"), ("Dominance", "-0.3"), ("Frustration", "0.2")],
}


def trigger_json(name, resp, emos):
    """serde_json's text of a MoodTrigger: `name` (String::from_utf8_lossy of its bytes) and `responses`, each
    `(Emotion, f32)` tuple a two-element array of the unit variant's name and serde_json's f32 text."""
    rs_ = ",".join(f'["{emos[e]}",' + TIER.json_text(x) + "]" for e, x in resp)
    return '{"name":' + json_ref.serde_string(text_ref.from_utf8_lossy(name)) + ',"responses":[' + rs_ + "]}"


def json_trigger(b, emos):
    """serde's reading of a MoodTrigger (ADR 011 Decision 3): the struct by name (unknown members skipped, both fields
    required) or the array `[name, responses]`; `name` a string; `responses` an array of tuples, each an array of
    exactly two values, a unit Emotion (`"Joy"` or `{"Joy":null}`) and a number read as the nearest binary32.
    (name, [(emotion index, value)]), or JsonRefused."""
    return json_trigger_value(json_doc(b), emos)


def json_trigger_value(v, emos):
    """json_trigger, of a parsed value."""
    name, resp = json_struct_value(v, ["name", "responses"])
    if not isinstance(name, str) or not isinstance(resp, list):
        raise JsonRefused("a field of another type")
    out = []
    for r in resp:
        if not isinstance(r, list) or len(r) != 2:
            raise JsonRefused("a tuple of another shape")
        e = json_unit(r[0], emos)
        if not (isinstance(r[1], tuple) and r[1][0] == "num"):
            raise JsonRefused("an intensity that is no number")
        out.append((e, TIER.from_bits(nearest_bits(r[1][1], TIER.width))))
    return name, out


def trigger_docs(rng, emos):
    """Documents for MoodTrigger's reader: its own text (the presets, draws, many responses), the other forms serde
    takes, and each refusal."""
    docs = []
    for name, resp in TRIGGER_PRESETS.items():
        docs.append(trigger_json(name.encode(), [(emos.index(e), lit32(x)) for e, x in resp], emos))
    for k in range(25):
        resp = [(rng.int(0, 5), TIER.rnd(rng.uniform(-1.5, 1.5))) for _ in range(rng.int(0, 20))]
        docs.append(trigger_json(f"t{k}".encode(), resp, emos))
    docs += ['{"responses":[["Joy",0.5]],"name":"r"}', '["a",[["Trust",-0.25],["Joy",1]]]', '{"name":"e","responses":[]}',
             '{"name":"u","responses":[[{"Joy":null},0.5]]}', '{"name":"x","responses":[["Joy",0.5]],"extra":[1,{}]}',
             '{"name":"n","responses":[["Joy",0.5,1]]}', '{"name":"n","responses":[["Joy"]]}',
             '{"name":"n","responses":[[0.5,"Joy"]]}', '{"name":"n","responses":[["joy",0.5]]}',
             '{"name":"n","responses":[["Joy","0.5"]]}', '{"name":"n","responses":[["Joy",null]]}',
             '{"name":"n","responses":null}', '{"name":"n","responses":{}}', '{"name":"n","responses":[{"Joy":0.5}]}',
             '{"name":"n"}', '{"responses":[]}', '{"name":1,"responses":[]}', '{"name":null,"responses":[]}',
             '{"name":"n","responses":[["Joy",1e39]]}', '{"name":"n","responses":[["Joy",1e400]]}',
             '{"name":"n","responses":[["Joy",-0]]}', '{"name":"n","responses":[["Joy",0.1],["Joy",0.2]]}',
             '{"name":"n","name":"m","responses":[]}', '{"name":"\\u00e9\\ud83d\\ude00","responses":[]}',
             '["a",[]]', '["a"]', '["a",[],1]', "{}", "[]", "null", '"praised"', "",
             ' {"name" : "s" , "responses" : [ [ "Joy" , 0.5 ] ] } ', '{"name":"n","responses":[]}x',
             '{"name":"n","responses":[["Joy",0.5]],"x":{"y":1,"y":2}}']
    out = [d.encode("utf-8") for d in docs]
    out += [b'{"name":"\xff","responses":[]}', b'{"name":"n","responses":[],"x":"\xc0\xaf"}']
    return out


def mood_trigger_rows(m, emos):
    """triggers.rs: the four presets; `new` then `respond` (a trigger's tokens: its name, then each response's
    emotion `i:` and intensity `g:`); the JSON both ways."""
    rng = Rng(SEED + 1600)

    def rtoks(resp):
        return [g.v(len(resp))] + [t for e, x in resp for t in (g.e("Emotion", emos[e]), TIER.tok(x))]
    for name, resp in TRIGGER_PRESETS.items():
        r = [(emos.index(e), lit32(x)) for e, x in resp]
        m.row(f"trigger_{name}", "A", [], [g.s(name)] + rtoks(r))
    names = [b"test", b"", b"double", "\u00e9\u65e5".encode(), b"a\xffb", b'q"\\n']
    xs = list(TIER.specials()) + [TIER.rnd(x) for x in (0.3, -0.3, 0.5, 1.5)]
    for k in range(40):
        nm = names[k % len(names)]
        resp = [(rng.int(0, 5), xs[rng.int(0, len(xs) - 1)] if rng.unit() < 0.3 else TIER.rnd(rng.uniform(-1.0, 1.0)))
                for _ in range(k % 13)]
        ins = [g.sb(nm)] + [t for e, x in resp for t in (g.i(e), TIER.tok(x))]
        m.row("MoodTrigger::respond", "A", ins, [g.s(text_ref.from_utf8_lossy(nm))] + rtoks(resp),
              "MoodTrigger::new(name), then .respond(e, x) for each pair")
        m.row("MoodTrigger::to_json", "A", ins, [g.s(trigger_json(nm, resp, emos))])
    for d in trigger_docs(rng, emos):
        try:
            nm, resp = json_trigger(d, emos)
            out = [g.s(nm)] + rtoks(resp)
        except JsonRefused:
            out = [g.NONE]
        m.row("MoodTrigger::from_json", "A", [g.sb(d)], out)


# ── mood: EmotionalState (M3 part 3) ──

ES_FIELDS = ["mood", "baseline", "decay_half_life_secs", "last_updated", "active_causes"]
# classify's match (mood/types.rs:391–404): (dominant emotion's index, its value > 0.0) -> the state.
CLASSIFY = {(0, True): "Content", (0, False): "Melancholy", (1, True): "Agitated", (1, False): "Calm",
            (2, True): "Assertive", (2, False): "Overwhelmed", (3, True): "Trusting", (3, False): "Guarded",
            (4, True): "Curious", (4, False): "Disengaged", (5, True): "Frustrated", (5, False): "Content"}


def es_apply_decay(st, now):
    """`apply_decay(now)` (mood/types.rs:327): the TimeDelta `now - last_updated` (rfc3339_ref.sub; a BhvTime pair no
    TimeDelta reaches leaves the state as it is, ADR 009 row 16), its microseconds over 10⁶ as f64 (its milliseconds
    over 10³ where the microseconds overflow); nothing when that is <= 0 or the half-life is NaN or <= 0. Else
    `factor = 1.0 - (2.0f64.powf(-elapsed / half_life)) as f32` (pow correctly rounded, ADR 008), the mood blended
    toward the baseline by it and `set` back per emotion that no cause holds; `last_updated = now`. A state is (mood,
    baseline, half-life, (secs, nanos), causes as [(id bytes, [emotion indices])])."""
    mood, base, hl, last, causes = st
    try:
        d = rfc3339_ref.sub(now, last)
    except ValueError:
        return st
    us = d.num_microseconds()
    elapsed = float(us) / 1_000_000.0 if us is not None else float(d.num_milliseconds()) / 1_000.0
    if elapsed <= 0.0 or hl != hl or hl <= 0.0:
        return st
    factor = TIER.rnd(1.0 - TIER.rnd(T64.pow(2.0, -elapsed / float(hl))))
    blended = mood_blend(mood, base, factor)
    out = list(mood)
    for e in range(6):
        if not any(e in es for _, es in causes):
            out = mood_set(out, e, blended[e])
    return (out, base, hl, now, causes)


def es_stimulate_at(st, e, x, now):
    """`stimulate_at(e, x, now)` (mood/types.rs:362): apply_decay(now), then `mood.nudge(e, x)`."""
    mood, base, hl, last, causes = es_apply_decay(st, now)
    return (mood_nudge(mood, e, x), base, hl, last, causes)


def es_apply_trigger_at(st, resp, now):
    """`apply_trigger_at(t, now)` (mood/types.rs:422): apply_decay(now) once, then each response's nudge in order."""
    mood, base, hl, last, causes = es_apply_decay(st, now)
    for e, x in resp:
        mood = mood_nudge(mood, e, x)
    return (mood, base, hl, last, causes)


def es_deviation(mood, base):
    """`deviation()` (mood/types.rs:369): each dimension's `mood - baseline`, the six squares summed left to right
    from the first, `sqrt`; binary32."""
    R = TIER.rnd
    d = [R(a - b) for a, b in zip(mood, base)]
    s = R(d[0] * d[0])
    for x in d[1:]:
        s = R(s + R(x * x))
    return rsqrt(TIER, s)


def es_classify(mood):
    """`classify()` (mood/types.rs:382): Calm below an intensity of 0.15 (f32), else by the dominant emotion and the
    sign of its value, Joy past 0.6 Euphoric."""
    intensity = rsqrt(TIER, mood_dot(mood, mood))
    dom = mood_dominant(mood)
    dv = mood[dom]
    if intensity < lit32("0.15"):
        return "Calm"
    if dom == 0 and dv > 0.0 and dv > lit32("0.6"):
        return "Euphoric"
    return CLASSIFY[(dom, dv > 0.0)]


def es_json(st, emos):
    """serde_json's text of an EmotionalState: the two vectors, the half-life (serde_json's f64 text, `null` for a
    non-finite one), `last_updated` as chrono's Serialize writes it, and the causes, each `{"id":…,"emotions":[…]}`."""
    mood, base, hl, last, causes = st
    cs = ",".join('{"id":' + json_ref.serde_string(text_ref.from_utf8_lossy(i)) + ',"emotions":['
                  + ",".join(f'"{emos[e]}"' for e in es) + "]}" for i, es in causes)
    return ('{"mood":' + mood_json(mood) + ',"baseline":' + mood_json(base) + ',"decay_half_life_secs":'
            + json_ref.f64_text(T64.bits(hl)) + ',"last_updated":"' + rfc3339_ref.write(*last)
            + '","active_causes":[' + cs + "]}")


def json_struct_value(v, names, optional_tail=0):
    """serde's derive reading a struct from a parsed value: by name (unknown skipped, each named field present once,
    the last `optional_tail` fields `#[serde(default)]` and so may be missing) or a sequence of exactly the fields, its
    defaulted tail may be cut short. [field value or MISSING], or JsonRefused."""
    if isinstance(v, JsonObject):
        out = [v.field(n) for n in names]
        if any(x is MISSING for x in out[:len(names) - optional_tail]):
            raise JsonRefused("a missing field")
        return out
    if isinstance(v, list):
        if not len(names) - optional_tail <= len(v) <= len(names):
            raise JsonRefused("an array of another length")
        return list(v) + [MISSING] * (len(names) - len(v))
    raise JsonRefused("not a struct")


def json_mood_value(v):
    """A MoodVector from a parsed value: MoodVectorRaw by serde's rules, each number the binary32 nearest it, then
    sanitize_dim."""
    vals = json_struct_value(v, MOOD_FIELDS)
    if not all(isinstance(x, tuple) and x[0] == "num" for x in vals):
        raise JsonRefused("a field that is no number")
    return [mood_sanitize(TIER.from_bits(nearest_bits(x[1], TIER.width))) for x in vals]


def json_cause_value(v, emos):
    """An ActiveCause from a parsed value: `id` a string, `emotions` an array of unit Emotions."""
    i, es = json_struct_value(v, ["id", "emotions"])
    if not isinstance(i, str) or not isinstance(es, list):
        raise JsonRefused("a field of another type")
    return i.encode("utf-8"), [json_unit(e, emos) for e in es]


def json_es(b, emos):
    """serde's reading of an EmotionalState (ADR 011 Decision 3): the struct by name or as a sequence, `active_causes`
    `#[serde(default)]` (missing, or cut from a sequence of four, is empty); the vectors as MoodVector reads them,
    the half-life a number (the binary64 nearest it; `null` is refused, as serde refuses it for an f64), `last_updated`
    a string chrono reads (rfc3339_ref.read), the causes an array of ActiveCause. A state, or JsonRefused."""
    mood, base, hl, last, causes = json_struct_value(json_doc(b), ES_FIELDS, 1)
    mood, base = json_mood_value(mood), json_mood_value(base)
    if not (isinstance(hl, tuple) and hl[0] == "num"):
        raise JsonRefused("a half-life that is no number")
    hl = g.from_bits(nearest_bits(hl[1], 64))
    if not isinstance(last, str):
        raise JsonRefused("a time that is no string")
    r = rfc3339_ref.read(last)
    if isinstance(r, rfc3339_ref.ParseError):
        raise JsonRefused("a time chrono refuses")
    if causes is MISSING:
        causes = []
    elif not isinstance(causes, list):
        raise JsonRefused("causes that are no array")
    else:
        causes = [json_cause_value(c, emos) for c in causes]
    return (mood, base, hl, r, causes)


def es_docs(rng, emos, states):
    """Documents for EmotionalState's reader: its own text of seeded states, secureyeoman's documents in each form
    (probe P4's, scripts/probes/p4_json.py), and serde's other forms and refusals."""
    docs = [es_json(s, emos).encode() for s in states]
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "probes"))
    import p4_json  # noqa: E402  (P4's documents: secureyeoman's saved EmotionalState in both forms)
    docs += [text for t, _, _, _, text in p4_json.documents() if t == "EmotionalState"]
    mv = '{"joy":0.5,"arousal":0,"dominance":0,"trust":0,"interest":0,"frustration":0}'
    tm = '"2026-12-10T12:00:00Z"'
    base = [("mood", mv), ("baseline", mv), ("decay_half_life_secs", "300.0"), ("last_updated", tm),
            ("active_causes", '[{"id":"c","emotions":["Joy"]}]')]

    def obj(pairs):
        return "{" + ",".join(f'"{k}":{v}' for k, v in pairs) + "}"
    vals = [v for _, v in base]
    texts = [obj(base), obj(reversed(base)), obj(base[:4]), "[" + ",".join(vals) + "]", "[" + ",".join(vals[:4]) + "]",
             "[" + ",".join(vals[:3]) + "]", "[" + ",".join(vals) + ",1]", obj(base[1:]), obj(base[:2] + base[3:]),
             obj(base + [("x", "[1,{}]")]), obj(base[:4] + [("active_causes", "null")]),
             obj(base[:4] + [("active_causes", "{}")]), obj(base[:4] + [("active_causes", '[["c",["Trust","Joy"]]]')]),
             obj(base[:4] + [("active_causes", '[{"id":"c"}]')]), obj(base[:4] + [("active_causes", '[{"emotions":[]}]')]),
             obj(base[:4] + [("active_causes", '[{"id":1,"emotions":[]}]')]),
             obj(base[:4] + [("active_causes", '[{"id":"c","emotions":["joy"]}]')]),
             obj(base[:4] + [("active_causes", '[{"id":"c","emotions":[{"Joy":null},"Joy"]}]')]),
             obj(base[:2] + [("decay_half_life_secs", "null")] + base[3:]),
             obj(base[:2] + [("decay_half_life_secs", '"300"')] + base[3:]),
             obj(base[:2] + [("decay_half_life_secs", "-5")] + base[3:]),
             obj(base[:2] + [("decay_half_life_secs", "1e400")] + base[3:]),
             obj(base[:2] + [("decay_half_life_secs", "0")] + base[3:]),
             obj(base[:3] + [("last_updated", "1775053425")] + base[4:]),
             obj(base[:3] + [("last_updated", '"2026-02-30T00:00:00Z"')] + base[4:]),
             obj(base[:3] + [("last_updated", '"2026-12-10 12:00:00.5+01:30"')] + base[4:]),
             obj(base[:3] + [("last_updated", '"2016-12-31T23:59:60.25Z"')] + base[4:]),
             obj(base[:3] + [("last_updated", '"1969-07-20T20:17:40Z"')] + base[4:]),
             obj(base[:3] + [("last_updated", '"\\u0032026-12-10T12:00:00Z"')] + base[4:]),
             obj([("mood", '{"joy":7.5,"arousal":0,"dominance":0,"trust":0,"interest":0,"frustration":0}')] + base[1:]),
             obj([("mood", '{"joy":0.5}')] + base[1:]), obj([("mood", "[0.1,0.2,0.3,0.4,0.5,0.6]")] + base[1:]),
             obj(base + [("mood", mv)]), "{}", "[]", "null", '"x"', "", obj(base) + "x"]
    docs += [x.encode() for x in texts]
    seen, out = set(), []
    for d in docs:
        if d not in seen and b"\x00" not in d:
            seen.add(d)
            out.append(d)
    return out


def es_states(rng, n):
    """Seeded EmotionalStates: vectors in and past [-1, 1] with binary32's specials, half-lives of every kind (+∞,
    NaN, 0, negative, subnormal, huge), times before 1970, leap seconds and chrono's range ends, and causes (as an
    emotion mask, for decay) of every subset size."""
    R = TIER.rnd
    vs = mood_vectors(rng, n)
    hls = [300.0, 60.0, 1.0, 1e-3, 1800.0, 86400.0 * 365.0, INF, NAN, 0.0, -0.0, -5.0, 1e300, 5e-324, 2.5]
    lasts = [(1775053425, 123456789), (0, 0), (-14182940, 0), (1483228799, 1_250_000_000), (1775053487, 500000000),
             (rfc3339_ref.MIN_SECS + 10, 0), (rfc3339_ref.MAX_SECS - 10 ** 7, 999_999_999)]
    out = []
    for k in range(n):
        mood = vs[k % len(vs)]
        base = [R(rng.uniform(-0.5, 0.5)) for _ in range(6)] if k % 3 else [0.0] * 6
        hl = hls[k % len(hls)]
        last = lasts[k % len(lasts)]
        mask = [e for e in range(6) if rng.unit() < 0.15]
        out.append((mood, base, hl, last, [(b"c", mask)] if mask else []))
    return out


def es_nows(last, rng):
    """`now`s for a state last updated at `last`: the same instant, 999 ns and 1 µs on, half a second, five minutes,
    an hour, a day, a decade, 300 years, back by a second (no decay), and chrono's whole range (past i64
    microseconds: the milliseconds' fallback) where it stays inside it."""
    s, ns = last
    cands = [(s, ns), (s, ns + 999) if ns + 999 < 2 * 10 ** 9 else (s + 1, 0), (s, ns + 1000) if ns + 1000 < 2 * 10 ** 9
             else (s + 1, 1000), (s, ns + 500_000_000) if ns < 1_500_000_000 else (s + 1, 0), (s + 300, ns % 10 ** 9),
             (s + 3600, 0), (s + 86400, 7), (s + 315_569_520, 0), (s + 300 * 31_556_952, 0), (s - 1, ns % 10 ** 9),
             (s + rng.int(1, 10 ** 6), rng.int(0, 999_999_999)), (rfc3339_ref.MAX_SECS - 10 ** 6, 0)]
    out = []
    for t in cands:
        try:
            rfc3339_ref.check_time(t)
            out.append(t)
        except Exception:
            pass
    return out


def mood_state_rows(m, emos, states_names):
    """EmotionalState (mood/types.rs:253–501): `apply_decay`, `stimulate_at` and `apply_trigger_at` over seeded
    states and `now`s (a state's tokens: mood and baseline `g:`, half-life `f:`, last_updated's secs and nanos `i:`,
    the causes' emotion mask `i:`, which builds one cause holding them), `deviation`, `classify`,
    `set_decay_half_life`, and the JSON both ways (ActiveCause's too; a state's causes written out as their count,
    then each id `s:`, its emotions' count and the emotions)."""
    rng = Rng(SEED + 1700)
    sts = es_states(rng, 90)

    def stoks(st):
        mood, base, hl, last, causes = st
        mask = sum(1 << e for _, es in causes for e in set(es))
        return [TIER.tok(x) for x in mood + base] + [T64.tok(hl), g.i(last[0]), g.i(last[1]), g.i(mask)]

    def otoks(st):
        mood, _, _, last, _ = st
        return [TIER.tok(x) for x in mood] + [g.i(last[0]), g.i(last[1])]
    presets = list(TRIGGER_PRESETS.values())
    xs = list(TIER.specials()) + [TIER.rnd(x) for x in (0.5, -0.5, 0.01, 0.8)]
    for k, st in enumerate(sts):
        for now in es_nows(st[3], rng):
            nt = [g.i(now[0]), g.i(now[1])]
            m.row("EmotionalState::apply_decay", "A", stoks(st) + nt, otoks(es_apply_decay(st, now)))
            if (k + now[0]) % 3 == 0:
                e, x = rng.int(0, 5), xs[rng.int(0, len(xs) - 1)]
                m.row("EmotionalState::stimulate_at", "A", stoks(st) + nt + [g.i(e), TIER.tok(x)],
                      otoks(es_stimulate_at(st, e, x, now)))
            if (k + now[1]) % 4 == 0:
                pi = rng.int(0, 3)
                resp = [(emos.index(e), lit32(x)) for e, x in presets[pi]]
                m.row("EmotionalState::apply_trigger_at", "A", stoks(st) + nt + [g.i(pi)],
                      otoks(es_apply_trigger_at(st, resp, now)), f"trigger preset {pi}")
        m.row("EmotionalState::deviation", "A", [TIER.tok(x) for x in st[0] + st[1]],
              [TIER.tok(es_deviation(st[0], st[1]))])
        m.row("EmotionalState::classify", "A", [TIER.tok(x) for x in st[0]], [g.e("MoodState", es_classify(st[0]))])
    for v in mood_vectors(rng, 60):
        m.row("EmotionalState::classify", "A", [TIER.tok(x) for x in v], [g.e("MoodState", es_classify(v))])
    for secs in list(T64.specials()) + [300.0, 60.0, 1e-300, -1e-300, 1e300, -1.0, 3.4028236e38, -3.4028236e38]:
        if secs != secs or secs <= 0.0:
            rate = float("nan") if secs != secs else TIER.rnd(secs)
            out = [g.err("InvalidDecayRate"), TIER.tok(rate)]
        else:
            out = [T64.tok(secs)]
        m.row("EmotionalState::set_decay_half_life", "A", [T64.tok(secs)], out)

    def ctoks(causes):
        return [g.i(len(causes))] + [t for i, es in causes for t in [g.sb(i), g.i(len(es))] + [g.i(e) for e in es]]
    ids = [b"threat_active", b"", b"q\"b\\n\x01\x7f", "é \U0001F600".encode(), b"a\xffb"]
    full = []
    for k, st in enumerate(sts[:40]):
        causes = [(ids[(k + j) % len(ids)], [rng.int(0, 5) for _ in range(rng.int(0, 7))]) for j in range(k % 4)]
        s2 = (st[0], st[1], st[2], st[3], causes)
        full.append(s2)
        m.row("EmotionalState::to_json", "A", [TIER.tok(x) for x in st[0] + st[1]] + [T64.tok(st[2]), g.i(st[3][0]),
              g.i(st[3][1])] + ctoks(causes), [g.s(es_json(s2, emos))])
    for i, es in [(b"c", []), (b"threat", [0, 5, 0]), (b"q\"\n", [1, 2, 3, 4, 5, 0]), (b"\xff", [3])]:
        m.row("ActiveCause::to_json", "A", [g.sb(i), g.i(len(es))] + [g.i(e) for e in es],
              [g.s('{"id":' + json_ref.serde_string(text_ref.from_utf8_lossy(i)) + ',"emotions":['
                   + ",".join(f'"{emos[e]}"' for e in es) + "]}")])
    for d in es_docs(rng, emos, [s for s in full if s[2] == s[2] and not math.isinf(s[2])]):
        try:
            mood, base, hl, last, causes = json_es(d, emos)
            out = ([TIER.tok(x) for x in mood + base] + [T64.tok(hl), g.i(last[0]), g.i(last[1]), g.v(len(causes))]
                   + [t for i, es in causes for t in [g.sb(i), g.v(len(es))] + [g.e("Emotion", emos[e]) for e in es]])
        except JsonRefused:
            out = [g.NONE]
        m.row("EmotionalState::from_json", "A", [g.sb(d)], out)
    for d in ['{"id":"c","emotions":["Joy","Trust"]}', '["c",[]]', '{"emotions":[],"id":"x","y":1}', '{"id":"c"}',
              '{"id":"c","emotions":[1]}', '{"id":"c","emotions":null}', '["c"]', "[]", "{}", '"c"']:
        try:
            i, es = json_cause_value(json_doc(d.encode()), emos)
            out = [g.sb(i), g.v(len(es))] + [g.e("Emotion", emos[e]) for e in es]
        except JsonRefused:
            out = [g.NONE]
        m.row("ActiveCause::from_json", "A", [g.s(d)], out)


# ── mood: history.rs and plutchik.rs (M3 part 4) ──

U64 = 1 << 64
# CompoundEmotion's Display (mood/plutchik.rs:19–32, a hand-written impl), transcribed.
COMPOUND_DISPLAY = {"Love": "love", "Optimism": "optimism", "Submission": "submission", "Awe": "awe",
                    "Remorse": "remorse", "Contempt": "contempt", "Aggressiveness": "aggressiveness"}


def es_snapshot(st):
    """`snapshot()` (mood/types.rs:434): the mood, `classify()`, `deviation()` and `last_updated`, as (mood, state
    name, deviation, (secs, nanos))."""
    mood, base, _, last, _ = st
    return (list(mood), es_classify(mood), es_deviation(mood, base), last)


def hist_record(snaps, cap, snap):
    """`record` (mood/history.rs:62): while the length is at least `capacity.max(1)` the oldest is dropped; then the
    snapshot is appended. `cap` is the usize, 0 … 2^64 − 1 (ADR 009 row 39)."""
    out = list(snaps)
    while len(out) >= max(cap, 1):
        out.pop(0)
    out.append(snap)
    return out


def hist_average(devs):
    """`average_deviation` (mood/history.rs:97): 0.0 when empty, else the deviations summed as `sum()` sums (from
    −0.0) over `len() as f32`."""
    if not devs:
        return 0.0
    return TIER.rnd(rsum32(devs) / TIER.rnd(float(len(devs))))


def hist_distribution(states):
    """`state_distribution` (mood/history.rs:116): each state's count in first-seen order, then a stable sort by
    count, descending (`sort_by_key(Reverse(n))`), so ties keep first-seen order."""
    dist = []
    for s in states:
        for d in dist:
            if d[0] == s:
                d[1] += 1
                break
        else:
            dist.append([s, 1])
    return sorted(dist, key=lambda d: -d[1])


def hist_trend(devs):
    """`deviation_trend` (mood/history.rs:136): 0.0 below two; else the second half's average less the first's, the
    halves `len / 2` and the rest, each summed as `sum()` sums."""
    n = len(devs)
    if n < 2:
        return 0.0
    R, half = TIER.rnd, n // 2
    fa = R(rsum32(devs[:half]) / R(float(half)))
    sa = R(rsum32(devs[half:]) / R(float(n - half)))
    return R(sa - fa)


def hist_volatility(devs):
    """`volatility` (mood/history.rs:154): 0.0 below two; else the deviations' squared distances from the mean
    (`powi(2)`, one product) summed as `sum()` sums, over `n - 1`, then `sqrt`."""
    n = len(devs)
    if n < 2:
        return 0.0
    R = TIER.rnd
    mean = hist_average(devs)
    sq = []
    for d in devs:
        x = R(d - mean)
        sq.append(R(x * x))
    return rsqrt(TIER, R(rsum32(sq) / R(float(n - 1))))


def hist_momentum(devs):
    """`momentum` (mood/history.rs:174): the least-squares slope of deviation over index, the four sums accumulated
    from 0.0 with `+=` in order; 0.0 below two or when `|denom| < f32::EPSILON`."""
    n = len(devs)
    if n < 2:
        return 0.0
    R = TIER.rnd
    nf = R(float(n))
    sx = sy = sxy = sxx = 0.0
    for i, y in enumerate(devs):
        x = R(float(i))
        sx = R(sx + x)
        sy = R(sy + y)
        sxy = R(sxy + R(x * y))
        sxx = R(sxx + R(x * x))
    denom = R(R(nf * sxx) - R(sx * sx))
    if abs(denom) < TIER.eps:
        return 0.0
    return R(R(R(nf * sxy) - R(sx * sy)) / denom)


def snap_json(s):
    """serde_json's text of a MoodSnapshot: `mood`, `state` (its variant's name), `deviation`, `timestamp`."""
    mood, state, dev, ts = s
    return ('{"mood":' + mood_json(mood) + ',"state":"' + state + '","deviation":' + TIER.json_text(dev)
            + ',"timestamp":"' + rfc3339_ref.write(*ts) + '"}')


def hist_json(snaps, cap):
    """serde_json's text of a MoodHistory: `snapshots` (front to back) and `capacity`, the usize's decimal."""
    return '{"snapshots":[' + ",".join(snap_json(s) for s in snaps) + '],"capacity":' + str(cap) + "}"


def json_snapshot_value(v, states):
    """A MoodSnapshot from a parsed value: all four fields required; the mood as MoodVector reads it, the state a
    unit MoodState, the deviation a number (the nearest binary32), the timestamp a string chrono reads."""
    mood, state, dev, ts = json_struct_value(v, ["mood", "state", "deviation", "timestamp"])
    mood = json_mood_value(mood)
    st = states[json_unit(state, states)]
    if not (isinstance(dev, tuple) and dev[0] == "num"):
        raise JsonRefused("a deviation that is no number")
    if not isinstance(ts, str):
        raise JsonRefused("a time that is no string")
    r = rfc3339_ref.read(ts)
    if isinstance(r, rfc3339_ref.ParseError):
        raise JsonRefused("a time chrono refuses")
    return (mood, st, TIER.from_bits(nearest_bits(dev[1], TIER.width)), r)


def json_history(b, states):
    """serde's reading of a MoodHistory (`serde(from = "MoodHistoryRaw")`): both fields required, `snapshots` an array
    of MoodSnapshot, `capacity` a JSON integer in 0 … 2^64 − 1 (serde_json's usize); then `capacity.max(1)` and the
    oldest dropped past it. (snapshots, capacity), or JsonRefused."""
    snaps, cap = json_struct_value(json_doc(b), ["snapshots", "capacity"])
    if not isinstance(snaps, list):
        raise JsonRefused("snapshots that are no array")
    out = [json_snapshot_value(s, states) for s in snaps]
    if not (isinstance(cap, tuple) and cap[0] == "num" and re.fullmatch(r"(0|[1-9][0-9]*)", cap[1])):
        raise JsonRefused("a capacity that is no unsigned integer")
    c = int(cap[1])
    if c >= U64:
        raise JsonRefused("a capacity past usize")
    c = max(c, 1)
    while len(out) > c:
        out.pop(0)
    return out, c


def compounds(m, t):
    """`detect_compound_emotions(mood, threshold)` (mood/plutchik.rs:38): each pair test in the source's order, each
    intensity one binary32 sum or difference over 2.0."""
    R = TIER.rnd
    j, a, d, tr, i, f = m
    nt = -t
    out = []
    if j > t and tr > t:
        out.append(("Love", R(R(j + tr) / 2.0)))
    if j > t and i > t:
        out.append(("Optimism", R(R(j + i) / 2.0)))
    if tr > t and d < nt:
        out.append(("Submission", R(R(tr - d) / 2.0)))
    if d < nt and a > t:
        out.append(("Awe", R(R(-d + a) / 2.0)))
    if j < nt and f > t:
        out.append(("Remorse", R(R(-j + f) / 2.0)))
    if f > t and tr < nt:
        out.append(("Contempt", R(R(f - tr) / 2.0)))
    if f > t and i > t:
        out.append(("Aggressiveness", R(R(f + i) / 2.0)))
    return out


def word(c):
    """The i64 word of a usize: its value, or less 2^64 at or past 2^63 (ADR 009 row 39)."""
    return c - U64 if c >= 1 << 63 else c


def mood_history_rows(m, emos, states):
    """history.rs and plutchik.rs: `EmotionalState::snapshot`; MoodHistory's `record` (its contents after a run of
    records), `average_deviation`, `latest_state`, `state_distribution`, `deviation_trend`, `volatility` and `momentum`
    over runs at every kind of capacity (0, 1, small, `usize::MAX`) and deviations of every kind (a history's tokens:
    its capacity's word, then each recorded snapshot's state and deviation); the JSON of a snapshot and a history both
    ways; CompoundEmotion's Display, JSON and `==`, and `detect_compound_emotions`."""
    rng = Rng(SEED + 1800)
    R = TIER.rnd
    for st in es_states(rng, 60):
        mood, sname, dev, ts = es_snapshot(st)
        m.row("EmotionalState::snapshot", "A", [TIER.tok(x) for x in st[0] + st[1]] + [T64.tok(st[2]), g.i(st[3][0]),
              g.i(st[3][1])], [TIER.tok(x) for x in mood] + [g.e("MoodState", sname), TIER.tok(dev), g.i(ts[0]),
              g.i(ts[1])])
    caps = [0, 1, 2, 3, 5, 10, 100, U64 - 1, 1 << 63, 7]
    devs_pool = list(TIER.specials()) + [R(x) for x in (0.1, 0.25, 0.5, 0.75, 1.5, 0.3, 0.7)]
    for k in range(160):
        cap = caps[k % len(caps)]
        n = rng.int(0, 24)
        recs = []
        for _ in range(n):
            d = devs_pool[rng.int(0, len(devs_pool) - 1)] if rng.unit() < 0.25 else R(rng.uniform(0.0, 1.8))
            recs.append((rng.int(0, 11), d))
        snaps = []
        for s, d in recs:
            snaps = hist_record(snaps, cap, (s, d))
        ins = [g.i(word(cap))] + [t for s, d in recs for t in (g.i(s), TIER.tok(d))]
        dv = [d for _, d in snaps]
        m.row("MoodHistory::record", "A", ins, [g.v(len(snaps))] + [t for s, d in snaps
                                                                    for t in (g.e("MoodState", states[s]), TIER.tok(d))])
        m.row("MoodHistory::average_deviation", "A", ins, [TIER.tok(hist_average(dv))])
        m.row("MoodHistory::latest_state", "A", ins, [g.NONE if not snaps else g.e("MoodState", states[snaps[-1][0]])])
        dist = hist_distribution([s for s, _ in snaps])
        m.row("MoodHistory::state_distribution", "A", ins,
              [g.v(len(dist))] + [t for s, c in dist for t in (g.e("MoodState", states[s]), g.i(c))])
        m.row("MoodHistory::deviation_trend", "A", ins, [TIER.tok(hist_trend(dv))])
        m.row("MoodHistory::volatility", "A", ins, [TIER.tok(hist_volatility(dv))])
        m.row("MoodHistory::momentum", "A", ins, [TIER.tok(hist_momentum(dv))])

    def snap_toks(s):
        mood, sname, dev, ts = s
        return [TIER.tok(x) for x in mood] + [g.e("MoodState", sname), TIER.tok(dev), g.i(ts[0]), g.i(ts[1])]
    snaps_all = [es_snapshot(st) for st in es_states(rng, 30)]
    snaps_fin = [s for s in snaps_all if s[2] == s[2] and not math.isinf(s[2])
                 and all(x == x and not math.isinf(x) for x in s[0])]
    for s in snaps_all[:20]:
        m.row("MoodSnapshot::to_json", "A", [TIER.tok(x) for x in s[0]] + [g.i(states.index(s[1])), TIER.tok(s[2]),
              g.i(s[3][0]), g.i(s[3][1])], [g.s(snap_json(s))])
    docs = []
    for k in range(12):
        cap = caps[k % len(caps)]
        sel = snaps_fin[k % 5: k % 5 + k % 7]
        docs.append(hist_json(sel, cap))
    one = snap_json(snaps_fin[0])
    docs += ['{"capacity":2,"snapshots":[' + one + "," + one + "," + one + "]}", '[[' + one + '],3]',
             '{"snapshots":[],"capacity":0}', '{"snapshots":[' + one + '],"capacity":18446744073709551615}',
             '{"snapshots":[],"capacity":18446744073709551616}', '{"snapshots":[],"capacity":-1}',
             '{"snapshots":[],"capacity":1.0}', '{"snapshots":[],"capacity":"3"}', '{"snapshots":[]}',
             '{"capacity":3}', '{"snapshots":null,"capacity":3}', '{"snapshots":[{}],"capacity":3}',
             '{"snapshots":[' + one.replace('"state":"', '"state":"x') + '],"capacity":3}',
             '{"snapshots":[' + one.replace('"timestamp":"', '"timestamp":"x') + '],"capacity":3}',
             '{"snapshots":[' + one + '],"capacity":3,"x":[1]}', '[[],1,2]', "[]", "{}", "null", ""]
    for d in docs:
        try:
            snaps, cap = json_history(d.encode(), states)
            out = [g.i(word(cap)), g.v(len(snaps))] + [t for s in snaps for t in snap_toks(s)]
        except JsonRefused:
            out = [g.NONE]
        m.row("MoodHistory::from_json", "A", [g.s(d)], out)
    for k in range(10):
        cap = caps[k % len(caps)]
        sel = snaps_all[k:k + k % 6]
        ins = [g.i(word(cap))] + [t for s in sel for t in [TIER.tok(x) for x in s[0]] + [g.i(states.index(s[1])),
                                  TIER.tok(s[2]), g.i(s[3][0]), g.i(s[3][1])]]
        kept = []
        for s in sel:
            kept = hist_record(kept, cap, s)
        m.row("MoodHistory::to_json", "A", ins, [g.s(hist_json(kept, max(cap, 1)))], "MoodHistory::new(capacity), then record")
    for s in snaps_fin[:10]:
        try:
            out = snap_toks(json_snapshot_value(json_doc(snap_json(s).encode()), states))
        except JsonRefused:
            out = [g.NONE]
        m.row("MoodSnapshot::from_json", "A", [g.s(snap_json(s))], out)
    cps = enum_variants("mood/plutchik", "CompoundEmotion")
    if sorted(cps) != sorted(COMPOUND_DISPLAY):
        raise SystemExit("gen: COMPOUND_DISPLAY does not match the spec's CompoundEmotion")
    for i, c in enumerate(cps):
        m.row("CompoundEmotion::to_string", "A", [g.i(i)], [g.s(COMPOUND_DISPLAY[c])], f"CompoundEmotion::{c}")
        m.row("CompoundEmotion::to_json", "A", [g.i(i)], [g.s(f'"{c}"')], f"CompoundEmotion::{c}")
        for j in range(len(cps)):
            m.row("CompoundEmotion::eq", "A", [g.i(i), g.i(j)], [g.b(i == j)])
    for d in unit_docs(cps):
        try:
            out = [g.e("CompoundEmotion", cps[json_unit(json_doc(d), cps)])]
        except JsonRefused:
            out = [g.NONE]
        m.row("CompoundEmotion::from_json", "A", [g.sb(d)], out)
    ts_ = list(TIER.specials()) + [R(x) for x in (0.2, 0.3, 0.5, 0.6, 0.7, -0.2, 0.0999999)]
    for k, v in enumerate(mood_vectors(rng, 150)):
        for t_ in ts_[k % 4::4]:
            out = compounds(v, t_)
            m.row("detect_compound_emotions", "A", [TIER.tok(x) for x in v] + [TIER.tok(t_)],
                  [g.v(len(out))] + [x for c, val in out for x in (g.e("CompoundEmotion", c), TIER.tok(val))])


# ── mood: memory.rs, contagion.rs, damping.rs (M3 part 5) ──

def sanitize_intensity(x):
    """`sanitize_intensity` (mood/memory.rs:56): NaN to 0.0, else `clamp(0.0, 1.0)`."""
    return 0.0 if x != x else rclamp(x, 0.0, 1.0)


def bank_record(mems, cap, tag, mood, x):
    """`record` (mood/memory.rs:73): the intensity sanitized; a memory of the same tag (the bytes read lossily) takes
    the mood and intensity; else, while the bank is at `capacity.max(1)`, the weakest by `total_cmp` (the first of
    equals) is swap-removed, and the memory pushed. A memory is [tag (str), mood, intensity]."""
    x = sanitize_intensity(x)
    tag = text_ref.from_utf8_lossy(tag)
    for m_ in mems:
        if m_[0] == tag:
            m_[1], m_[2] = list(mood), x
            return
    while len(mems) >= max(cap, 1):
        w = min(range(len(mems)), key=lambda i: (total_key(TIER, mems[i][2]), i))
        mems[w] = mems[-1]
        mems.pop()
    mems.append([tag, list(mood), x])


def bank_find(mems, tag):
    tag = text_ref.from_utf8_lossy(tag)
    return next((m_ for m_ in mems if m_[0] == tag), None)


def scaled_mood(mood, k):
    """The mood with each dimension `set` to `get * k` (one binary32 product, then set's clamp and NaN refusal)."""
    out = list(mood)
    for e in range(6):
        out = mood_set(out, e, TIER.rnd(out[e] * k))
    return out


def mood_cosine(a, b):
    """`mood_cosine` (mood/memory.rs:200): dot and both squared magnitudes accumulated from 0.0 with `+=`; 0.0 when
    `sqrt(mag_a) * sqrt(mag_b)` is below f32::EPSILON (or NaN fails no test: it divides), else dot over it."""
    R = TIER.rnd
    dot = ma = mb = 0.0
    for x, y in zip(a, b):
        dot = R(dot + R(x * y))
        ma = R(ma + R(x * x))
        mb = R(mb + R(y * y))
    denom = R(rsqrt(TIER, ma) * rsqrt(TIER, mb))
    if denom < TIER.eps:
        return 0.0
    return R(dot / denom)


def bank_congruent(mems, cur, n):
    """`recall_congruent` (mood/memory.rs:148): empty for top_n 0; else each memory scored `cosine * intensity`, a
    stable sort by `total_cmp` descending, the first top_n. A NaN score (a NaN or infinite mood) goes last, in its
    original order: `total_cmp` places a NaN by its sign, which Rust leaves unspecified for an arithmetic NaN and the
    hardware decides (ADR 009 row 14's rule, extended at M3 part 5). Their indices."""
    if n == 0:
        return []
    scored = [(i, TIER.rnd(mood_cosine(cur, m_[1]) * m_[2])) for i, m_ in enumerate(mems)]
    scored.sort(key=lambda s: (s[1] != s[1], 0 if s[1] != s[1] else -total_key(TIER, s[1])))
    return [i for i, _ in scored[:n]]


def bank_biased(mems, tag, cur):
    """`recall_biased` (mood/memory.rs:178): the memory's mood scaled by `(intensity * (1.0 + clamp(cos, -1, 1) *
    0.5)).clamp(0.0, 1.0)`."""
    m_ = bank_find(mems, tag)
    if m_ is None:
        return None
    R = TIER.rnd
    amp = R(1.0 + R(rclamp(mood_cosine(cur, m_[1]), -1.0, 1.0) * 0.5))
    return scaled_mood(m_[1], rclamp(R(m_[2] * amp), 0.0, 1.0))


def bank_decay(mems, rate):
    """`decay` (mood/memory.rs:124): a NaN rate changes nothing; else each intensity times `1.0 - rate.clamp(0, 1)`,
    the memories left above 0.01 kept in order."""
    if rate != rate:
        return mems
    R = TIER.rnd
    k = R(1.0 - rclamp(rate, 0.0, 1.0))
    out = []
    for m_ in mems:
        x = R(m_[2] * k)
        if x > lit32("0.01"):
            out.append([m_[0], m_[1], x])
    return out


def memory_json(m_):
    return ('{"tag":' + json_ref.serde_string(m_[0]) + ',"mood":' + mood_json(m_[1]) + ',"intensity":'
            + TIER.json_text(m_[2]) + "}")


def bank_json(mems, cap):
    return '{"memories":[' + ",".join(memory_json(m_) for m_ in mems) + '],"capacity":' + str(cap) + "}"


def json_memory_value(v):
    """An EmotionalMemory from a parsed value: `tag` a string, `mood` as MoodVector reads it, `intensity` a number
    (the nearest binary32, unsanitized: the bank's `From` sanitizes)."""
    tag, mood, x = json_struct_value(v, ["tag", "mood", "intensity"])
    if not isinstance(tag, str) or not (isinstance(x, tuple) and x[0] == "num"):
        raise JsonRefused("a field of another type")
    return [tag, json_mood_value(mood), TIER.from_bits(nearest_bits(x[1], TIER.width))]


def json_bank(b):
    """serde's reading of an EmotionalMemoryBank (`serde(from = "EmotionalMemoryBankRaw")`, mood/memory.rs:38): both
    fields required, then `capacity.max(1)`, the memories past it truncated (the first kept) and each intensity
    sanitized. (memories, capacity), or JsonRefused."""
    mems, cap = json_struct_value(json_doc(b), ["memories", "capacity"])
    if not isinstance(mems, list):
        raise JsonRefused("memories that are no array")
    out = [json_memory_value(x) for x in mems]
    if not (isinstance(cap, tuple) and cap[0] == "num" and re.fullmatch(r"(0|[1-9][0-9]*)", cap[1])):
        raise JsonRefused("a capacity that is no unsigned integer")
    c = int(cap[1])
    if c >= U64:
        raise JsonRefused("a capacity past usize")
    c = max(c, 1)
    out = out[:c]
    for m_ in out:
        m_[2] = sanitize_intensity(m_[2])
    return out, c


def contagion(sender, sp, rp, aff):
    """`compute_contagion` (mood/contagion.rs:56): the params' NaN to 0 and clamped to [0, 1], the affinity's NaN to 0
    and clamped to [-1, 1]; `strength = e * s * |affinity|`, the sign of affinity >= 0.0 (−0.0 counts as +); each
    dimension `set` to `sender * strength * sign`."""
    R = TIER.rnd

    def unit(x):
        return 0.0 if x != x else rclamp(x, 0.0, 1.0)
    a = 0.0 if aff != aff else rclamp(aff, -1.0, 1.0)
    strength = R(R(unit(sp[0]) * unit(rp[1])) * rabs(TIER, a))
    sign = 1.0 if a >= 0.0 else -1.0
    out = [0.0] * 6
    for e in range(6):
        out = mood_set(out, e, R(R(sender[e] * strength) * sign))
    return out


def group_mood(members):
    """`group_mood` (mood/contagion.rs:80): neutral for none; else each dimension summed from 0.0 with `+=` in order,
    unclamped, then `set` to the sum over the count."""
    if not members:
        return [0.0] * 6
    R = TIER.rnd
    s = [0.0] * 6
    for mv in members:
        for e in range(6):
            s[e] = R(s[e] + mv[e])
    out = [0.0] * 6
    n = R(float(len(members)))
    for e in range(6):
        out = mood_set(out, e, R(s[e] / n))
    return out


def contagion_from_profile(lv, kinds):
    """`contagion_from_personality` (mood/contagion.rs:27): `(warmth * 0.4 + confidence * 0.3 + 0.5)` and
    `(empathy * 0.5 - skepticism * 0.3 + 0.5)`, each clamped to [0, 1]."""
    R = TIER.rnd

    def n(k):
        return level_norm(lv[kinds.index(k)])
    ex = R(R(R(n("Warmth") * lit32("0.4")) + R(n("Confidence") * lit32("0.3"))) + 0.5)
    su = R(R(R(n("Empathy") * 0.5) - R(n("Skepticism") * lit32("0.3"))) + 0.5)
    return [rclamp(ex, 0.0, 1.0), rclamp(su, 0.0, 1.0)]


def damp_new(z, w):
    """`DampedResponse::new(zeta, omega)` (mood/damping.rs:27): at rest, each parameter `max(0.01)` (a NaN gives 0.01)."""
    return [0.0, 0.0, rmax(z, lit32("0.01")), rmax(w, lit32("0.01"))]


def damp_step(st, dt):
    """`step(dt)` (mood/damping.rs:52): nothing for a dt that is no finite positive; zeta and omega `clamp_or`ed at use
    to [0.01, 100] and [0.01, 1000] (NaN 1.0); one semi-implicit Euler step when dt <= h_max = 0.5 / (omega *
    zeta.max(1.0)), else `ceil(dt / h_max)` clamped to [1, 1024] sub-steps of `(dt / steps).min(h_max)`; each step's
    acceleration `-2.0 * zeta * omega * v - omega * omega * p`, then `v += a * h`, `p += v * h`."""
    p, v, z, w = st
    if dt != dt or math.isinf(dt) or dt <= 0.0:
        return list(st)
    R = TIER.rnd
    zeta = rclamp_or(z, lit32("0.01"), 100.0, 1.0)
    omega = rclamp_or(w, lit32("0.01"), 1000.0, 1.0)
    h_max = R(0.5 / R(omega * rmax(zeta, 1.0)))

    def once(p, v, h):
        a = R(R(R(R(-2.0 * zeta) * omega) * v) - R(R(omega * omega) * p))
        v = R(v + R(a * h))
        return R(p + R(v * h)), v
    if dt <= h_max:
        p, v = once(p, v, dt)
        return [p, v, z, w]
    q = R(dt / h_max)
    c = q if math.isinf(q) else float(math.ceil(q))
    steps = int(rclamp(c, 1.0, 1024.0))
    h = rmin(R(dt / R(float(steps))), h_max)
    for _ in range(steps):
        p, v = once(p, v, h)
    return [p, v, z, w]


def damp_json(st):
    return "{" + ",".join(f'"{k}":' + TIER.json_text(x)
                          for k, x in zip(["position", "velocity", "zeta", "omega"], st)) + "}"


def mood_memory_rows(m, emos):
    """memory.rs, contagion.rs, damping.rs: the bank after a run of records at every kind of capacity (its contents),
    then `recall`, `recall_biased`, `recall_congruent` and `decay` on it (a bank's tokens: its capacity's word, the
    record count, then each record's tag `s:`, mood `g:` and intensity `g:`), the JSON both ways; ContagionParams'
    default and JSON, `compute_contagion`, `group_mood`, `contagion_from_personality`; DampedResponse's `new`,
    `impulse`, `step` (one call, and runs of up to 500 calls), `is_settled` and JSON."""
    rng = Rng(SEED + 1900)
    R = TIER.rnd
    kinds = enum_variants("traits/kind", "TraitKind")
    tags = [b"a", b"b", b"c", b"party", b"home", b"x\xffy", "é".encode(), b""]
    caps = [1, 2, 3, 5, 64, 0, U64 - 1, 4]
    xs = list(TIER.specials()) + [R(x) for x in (0.5, 0.9, 0.8, 0.1, 0.0099999, 0.01, 1.5, -0.25)]
    vs = mood_vectors(rng, 40)
    for k in range(120):
        cap = caps[k % len(caps)]
        recs = []
        for _ in range(rng.int(0, 10)):
            x = xs[rng.int(0, len(xs) - 1)] if rng.unit() < 0.4 else R(rng.uniform(0.0, 1.0))
            recs.append((tags[rng.int(0, len(tags) - 1)], vs[rng.int(0, len(vs) - 1)], x))
        mems = []
        for tg, mv, x in recs:
            bank_record(mems, cap, tg, mv, x)
        ins = [g.i(word(cap)), g.i(len(recs))] + [t for tg, mv, x in recs
                                                  for t in [g.sb(tg)] + [TIER.tok(y) for y in mv] + [TIER.tok(x)]]

        def mtoks(ms):
            return [g.v(len(ms))] + [t for m_ in ms for t in [g.s(m_[0])] + [TIER.tok(y) for y in m_[1]]
                                     + [TIER.tok(m_[2])]]
        m.row("EmotionalMemoryBank::record", "A", ins, mtoks(mems))
        q = tags[k % len(tags)]
        r = bank_find(mems, q)
        m.row("EmotionalMemoryBank::recall", "A", ins + [g.sb(q)],
              [g.NONE] if r is None else [TIER.tok(y) for y in scaled_mood(r[1], r[2])])
        cur = vs[(k * 3) % len(vs)]
        rb = bank_biased(mems, q, cur)
        m.row("EmotionalMemoryBank::recall_biased", "A", ins + [g.sb(q)] + [TIER.tok(y) for y in cur],
              [g.NONE] if rb is None else [TIER.tok(y) for y in rb])
        top = [0, 1, 3, 100, U64 - 1][k % 5]
        idx = bank_congruent(mems, cur, top)
        m.row("EmotionalMemoryBank::recall_congruent", "A", ins + [TIER.tok(y) for y in cur] + [g.i(word(top))],
              [g.v(len(idx))] + [g.s(mems[i][0]) for i in idx])
        rate = xs[k % len(xs)] if k % 2 else R(rng.uniform(0.0, 1.0))
        m.row("EmotionalMemoryBank::decay", "A", ins + [TIER.tok(rate)],
              [g.v(len(d)) for d in [bank_decay(mems, rate)]] + [t for m_ in bank_decay(mems, rate)
                                                                  for t in (g.s(m_[0]), TIER.tok(m_[2]))])
        if k < 30:
            m.row("EmotionalMemoryBank::to_json", "A", ins, [g.s(bank_json(mems, max(cap, 1)))],
                  "EmotionalMemoryBank::new(capacity), then record")
    docs = []
    for k in range(10):
        mems = [[text_ref.from_utf8_lossy(tags[(k + j) % 7]), vs[(k + j) % len(vs)],
                 R(rng.uniform(-0.5, 1.5))] for j in range(k % 5)]
        mems = [x for i, x in enumerate(mems) if x[0] not in [y[0] for y in mems[:i]]]
        fin = [x for x in mems if all(y == y and not math.isinf(y) for y in x[1])]
        docs.append(bank_json(fin, caps[k % len(caps)] if caps[k % len(caps)] else 0))
    one = memory_json(["a", [0.5, 0, 0, 0, 0, 0], 0.5])
    docs += ['{"memories":[' + one + "," + one.replace('"a"', '"b"') + '],"capacity":0}',
             '{"capacity":1,"memories":[' + one + "," + one.replace('"a"', '"b"') + "]}",
             '{"memories":[' + one.replace("0.5}", "7.5}") + '],"capacity":3}',
             '{"memories":[' + one.replace("0.5}", "-2}") + '],"capacity":3}',
             '{"memories":[' + one.replace("0.5}", "1e39}") + '],"capacity":3}', '[[' + one + '],2]',
             '{"memories":[],"capacity":18446744073709551615}', '{"memories":[],"capacity":-1}', '{"memories":[]}',
             '{"memories":null,"capacity":1}', '{"memories":[{}],"capacity":1}',
             '{"memories":[' + one.replace('"tag":"a"', '"tag":1') + '],"capacity":1}', "{}", "[]", "null", ""]
    for d in docs:
        try:
            mems, cap = json_bank(d.encode())
            out = [g.i(word(cap)), g.v(len(mems))] + [t for m_ in mems for t in [g.s(m_[0])]
                                                      + [TIER.tok(y) for y in m_[1]] + [TIER.tok(m_[2])]]
        except JsonRefused:
            out = [g.NONE]
        m.row("EmotionalMemoryBank::from_json", "A", [g.s(d)], out)
    for d in [one, '{"mood":[0,0,0,0,0,0],"tag":"t","intensity":5}', '["t",[0,0,0,0,0,0],0.25]', '{"tag":"t"}',
              '{"tag":"t","mood":{},"intensity":1}']:
        try:
            m_ = json_memory_value(json_doc(d.encode()))
            out = [g.s(m_[0])] + [TIER.tok(y) for y in m_[1]] + [TIER.tok(m_[2])]
        except JsonRefused:
            out = [g.NONE]
        m.row("EmotionalMemory::from_json", "A", [g.s(d)], out)
    for k in range(6):
        mm = [text_ref.from_utf8_lossy(tags[k]), vs[k], xs[k]]
        m.row("EmotionalMemory::to_json", "A", [g.sb(tags[k])] + [TIER.tok(y) for y in vs[k]] + [TIER.tok(xs[k])],
              [g.s(memory_json(mm))])
    m.row("ContagionParams::default", "A", [], [TIER.tok(0.5), TIER.tok(0.5)])
    ps = list(TIER.specials()) + [R(x) for x in (0.7, 0.6, 0.8, -0.5, 1.5, 0.3)]
    affs = list(TIER.specials()) + [R(x) for x in (0.7, -0.5, 10.0, -10.0, 0.25, -0.0)]
    for k, sv in enumerate(vs):
        for aff in affs[k % 3::3]:
            sp = [ps[(k + 1) % len(ps)], ps[(k * 5) % len(ps)]]
            rp = [ps[(k * 7) % len(ps)], ps[(k + 3) % len(ps)]]
            m.row("compute_contagion", "A", [TIER.tok(y) for y in sv + sp + rp] + [TIER.tok(aff)],
                  [TIER.tok(y) for y in contagion(sv, sp, rp, aff)])
    for k in range(60):
        mem = [vs[rng.int(0, len(vs) - 1)] for _ in range(k % 7)]
        m.row("group_mood", "A", [g.i(len(mem))] + [TIER.tok(y) for mv in mem for y in mv],
              [TIER.tok(y) for y in group_mood(mem)])
    for k in range(40):
        lv = [rng.int(0, 4) for _ in kinds]
        m.row("contagion_from_personality", "A", [g.s("p")] + [g.i(x) for x in lv],
              [TIER.tok(y) for y in contagion_from_profile(lv, kinds)])
    for k in range(8):
        sp = [ps[k], ps[k + 3]]
        m.row("ContagionParams::to_json", "A", [TIER.tok(y) for y in sp],
              [g.s('{"expressiveness":' + TIER.json_text(sp[0]) + ',"susceptibility":'
                   + TIER.json_text(sp[1]) + "}")])
    for d in ['{"expressiveness":0.7,"susceptibility":0.0}', '[0.5,0.25]', '{"susceptibility":1,"expressiveness":-2}',
              '{"expressiveness":0.7}', '{"expressiveness":null,"susceptibility":1}', "{}"]:
        try:
            out = [tier_tok_bits(b) for b in json_struct_f64(d.encode(), ["expressiveness", "susceptibility"], TIER.width)]
        except JsonRefused:
            out = [g.NONE]
        m.row("ContagionParams::from_json", "A", [g.s(d)], out)
    zs = list(TIER.specials()) + [R(x) for x in (0.3, 0.5, 1.0, 2.0, 0.7, 1.5, 0.005, 150.0, 2000.0)]
    for z in zs:
        for w in zs[::3]:
            m.row("DampedResponse::new", "A", [TIER.tok(z), TIER.tok(w)], [TIER.tok(y) for y in damp_new(z, w)])
    dts = list(TIER.specials()) + [R(x) for x in (0.05, 0.016, 1.0, 0.5, 10.0, 1e6, 3e38, 0.001, 0.25)]
    for k in range(200):
        st = [R(rng.uniform(-2, 2)), R(rng.uniform(-5, 5)), zs[k % len(zs)], zs[(k * 7) % len(zs)]]
        if k % 9 == 0:
            st[rng.int(0, 1)] = xs[rng.int(0, len(xs) - 1)]
        dt = dts[k % len(dts)] if k % 2 else R(rng.uniform(0.0, 2.0))
        m.row("DampedResponse::step", "A", [TIER.tok(y) for y in st] + [TIER.tok(dt)],
              [TIER.tok(y) for y in damp_step(st, dt)])
        f = R(rng.uniform(-2, 2))
        m.row("DampedResponse::impulse", "A", [TIER.tok(y) for y in st] + [TIER.tok(f)],
              [TIER.tok(y) for y in [st[0], R(st[1] + f), st[2], st[3]]])
        th = [R(0.05), R(1e-3), 0.0, INF, NAN][k % 5]
        m.row("DampedResponse::is_settled", "A", [TIER.tok(y) for y in st] + [TIER.tok(th)],
              [g.b(rabs(TIER, st[0]) < th and rabs(TIER, st[1]) < th)])
        if k < 12:
            m.row("DampedResponse::to_json", "A", [TIER.tok(y) for y in st], [g.s(damp_json(st))])
    for k in range(40):
        st = damp_new([R(0.3), R(2.0), R(1.0), R(0.5)][k % 4], [R(2.0), R(1.0), R(10.0), R(1.5)][k % 4])
        st[1] = R(st[1] + R(rng.uniform(0.5, 1.5)))
        n = [10, 100, 500, 50][k % 4]
        dt = [R(0.05), R(1.0), R(0.016), R(0.2)][k % 4]
        s2 = list(st)
        for _ in range(n):
            s2 = damp_step(s2, dt)
        m.row("DampedResponse::step_n", "A", [TIER.tok(y) for y in st] + [g.i(n), TIER.tok(dt)],
              [TIER.tok(y) for y in s2], "step(dt) n times")
    for d in ['{"position":0.0,"velocity":0.0,"zeta":0.7,"omega":1.5}', '[1,2,3,4]', '{"position":1}',
              '{"omega":1,"zeta":2,"velocity":3,"position":4}', "{}"]:
        try:
            out = [tier_tok_bits(b) for b in json_struct_f64(d.encode(), ["position", "velocity", "zeta", "omega"], TIER.width)]
        except JsonRefused:
            out = [g.NONE]
        m.row("DampedResponse::from_json", "A", [g.s(d)], out)


# ── mood: baseline.rs and prompt.rs (M3 part 6) ──

# trait_mood_modifier's arms (mood/baseline.rs:102–176), in source order: (kind, level) -> (valence, arousal), each
# Rust's f32 literal; `(_, TL::Balanced) => (0.0, 0.0)` (:177) covers the rest. trait_mood_table checks the texts
# against the spec's recorded literals.
TRAIT_MOOD = {
    ("Formality", "Lowest"): ("0.05", "0.15"),
    ("Formality", "Low"): ("0.05", "0.05"),
    ("Formality", "High"): ("-0.05", "-0.1"),
    ("Formality", "Highest"): ("-0.05", "-0.15"),
    ("Humor", "Lowest"): ("-0.1", "-0.1"),
    ("Humor", "Low"): ("-0.05", "-0.05"),
    ("Humor", "High"): ("0.15", "0.1"),
    ("Humor", "Highest"): ("0.2", "0.15"),
    ("Warmth", "Lowest"): ("-0.25", "-0.15"),
    ("Warmth", "Low"): ("-0.1", "-0.1"),
    ("Warmth", "High"): ("0.2", "0.1"),
    ("Warmth", "Highest"): ("0.3", "0.2"),
    ("Empathy", "Lowest"): ("-0.15", "-0.1"),
    ("Empathy", "Low"): ("-0.05", "-0.05"),
    ("Empathy", "High"): ("0.1", "0.0"),
    ("Empathy", "Highest"): ("0.15", "-0.05"),
    ("Patience", "Lowest"): ("-0.1", "0.15"),
    ("Patience", "Low"): ("-0.05", "0.05"),
    ("Patience", "High"): ("0.1", "-0.1"),
    ("Patience", "Highest"): ("0.15", "-0.15"),
    ("Confidence", "Lowest"): ("-0.15", "-0.1"),
    ("Confidence", "Low"): ("-0.05", "-0.05"),
    ("Confidence", "High"): ("0.1", "0.1"),
    ("Confidence", "Highest"): ("0.15", "0.15"),
    ("Creativity", "Lowest"): ("-0.05", "-0.1"),
    ("Creativity", "Low"): ("0.0", "-0.05"),
    ("Creativity", "High"): ("0.1", "0.1"),
    ("Creativity", "Highest"): ("0.15", "0.15"),
    ("RiskTolerance", "Lowest"): ("-0.1", "-0.15"),
    ("RiskTolerance", "Low"): ("-0.05", "-0.05"),
    ("RiskTolerance", "High"): ("0.05", "0.1"),
    ("RiskTolerance", "Highest"): ("0.1", "0.2"),
    ("Curiosity", "Lowest"): ("-0.05", "-0.1"),
    ("Curiosity", "Low"): ("0.0", "-0.05"),
    ("Curiosity", "High"): ("0.1", "0.1"),
    ("Curiosity", "Highest"): ("0.15", "0.15"),
    ("Verbosity", "Lowest"): ("0.0", "-0.05"),
    ("Verbosity", "Low"): ("0.0", "-0.02"),
    ("Verbosity", "High"): ("0.0", "0.05"),
    ("Verbosity", "Highest"): ("0.0", "0.1"),
    ("Directness", "Lowest"): ("0.0", "-0.05"),
    ("Directness", "Low"): ("0.0", "-0.02"),
    ("Directness", "High"): ("0.0", "0.05"),
    ("Directness", "Highest"): ("-0.05", "0.1"),
    ("Skepticism", "Lowest"): ("0.05", "-0.05"),
    ("Skepticism", "Low"): ("0.02", "-0.02"),
    ("Skepticism", "High"): ("-0.05", "0.05"),
    ("Skepticism", "Highest"): ("-0.1", "0.1"),
    ("Autonomy", "Lowest"): ("-0.05", "-0.1"),
    ("Autonomy", "Low"): ("-0.02", "-0.05"),
    ("Autonomy", "High"): ("0.05", "0.1"),
    ("Autonomy", "Highest"): ("0.1", "0.15"),
    ("Pedagogy", "Lowest"): ("0.0", "-0.05"),
    ("Pedagogy", "Low"): ("0.0", "-0.02"),
    ("Pedagogy", "High"): ("0.05", "0.05"),
    ("Pedagogy", "Highest"): ("0.1", "0.1"),
    ("Precision", "Lowest"): ("0.0", "-0.05"),
    ("Precision", "Low"): ("0.0", "-0.02"),
    ("Precision", "High"): ("-0.02", "0.05"),
    ("Precision", "Highest"): ("-0.05", "0.1"),
}

# compute_compound_effects' rules (mood/baseline.rs:241–283), in order: (kind, test, kind, test, valence step, arousal
# step), a test `>=` High or `<=` Low, a step the f32 literal added (`+=`) or, signed, taken away (`-=`).
COMPOUND_RULES = [
    ("Warmth", ">=", "Humor", ">=", "0.1", "0.1"),
    ("Warmth", ">=", "Empathy", ">=", "0.1", "-0.05"),
    ("Patience", ">=", "Pedagogy", ">=", "0.1", "-0.1"),
    ("Confidence", ">=", "Autonomy", ">=", "0.05", "0.15"),
    ("Skepticism", ">=", "Warmth", "<=", "-0.1", "0.05"),
    ("Confidence", "<=", "RiskTolerance", "<=", "-0.15", "0.1"),
    ("Curiosity", ">=", "Precision", ">=", "0.05", "0.05"),
]

# mood_trait_influence's arms (mood/baseline.rs:62–78): [(sign, dimension, f32 literal)] summed left to right, the
# first term's sign a negation (`-mood.x * c`), a later one's a subtraction; each result clamped to [-1, 1].
INFLUENCE = {
    "Directness": [(1, "frustration", "0.5"), (1, "dominance", "0.3")],
    "Warmth": [(1, "joy", "0.4"), (1, "trust", "0.3")],
    "Patience": [(-1, "frustration", "0.5"), (-1, "arousal", "0.3")],
    "Confidence": [(1, "dominance", "0.4"), (1, "joy", "0.2")],
    "Humor": [(1, "joy", "0.4"), (-1, "frustration", "0.3")],
    "Empathy": [(1, "trust", "0.3"), (1, "joy", "0.2")],
    "Curiosity": [(1, "interest", "0.5"), (1, "arousal", "0.2")],
    "Creativity": [(1, "interest", "0.3"), (1, "arousal", "0.2"), (1, "joy", "0.2")],
    "Formality": [(-1, "arousal", "0.3"), (-1, "frustration", "0.2")],
    "Verbosity": [(1, "arousal", "0.3"), (1, "interest", "0.2")],
    "RiskTolerance": [(1, "dominance", "0.3"), (1, "arousal", "0.2"), (-1, "frustration", "0.2")],
    "Skepticism": [(-1, "trust", "0.4"), (1, "frustration", "0.2")],
    "Autonomy": [(1, "dominance", "0.4"), (1, "arousal", "0.2")],
    "Pedagogy": [(1, "interest", "0.3"), (1, "joy", "0.2"), (-1, "frustration", "0.2")],
    "Precision": [(-1, "arousal", "0.3"), (1, "dominance", "0.2")],
}

# action_tendency's five candidates (mood/prompt.rs:82–90), as INFLUENCE's terms, each `.max(0.0)`.
TENDENCY_TERMS = [
    [(1, "joy", "0.5"), (1, "trust", "0.3"), (1, "arousal", "0.2")],
    [(-1, "trust", "0.4"), (-1, "dominance", "0.3"), (1, "arousal", "0.2")],
    [(1, "frustration", "0.4"), (1, "dominance", "0.3"), (1, "arousal", "0.3")],
    [(-1, "joy", "0.4"), (-1, "arousal", "0.3"), (-1, "dominance", "0.2")],
    [(1, "trust", "0.3"), (1, "dominance", "0.4"), (-1, "frustration", "0.2")],
]

# mood_tone_guide's texts (mood/prompt.rs:12–33), by MoodState.
TONE_GUIDES = {
    "Euphoric": "Speak with enthusiasm and unbridled joy. Be effusive and celebratory.",
    "Content": "Be relaxed and satisfied. Communicate with gentle warmth.",
    "Calm": "Speak with measured tranquility. Be steady and reassuring.",
    "Melancholy": "Communicate with quiet thoughtfulness. Be reflective and subdued.",
    "Agitated": "Communicate with energy and urgency. Be animated and forward-leaning.",
    "Assertive": "Speak with authority and conviction. Be decisive and commanding.",
    "Overwhelmed": "Communicate with caution and hesitation. Seek clarity before acting.",
    "Trusting": "Be open and collaborative. Share freely and assume good intent.",
    "Guarded": "Be measured and careful. Verify before trusting. Keep things close.",
    "Curious": "Be inquisitive and engaged. Ask questions and explore tangents.",
    "Disengaged": "Be brief and perfunctory. Conserve energy for what matters.",
    "Frustrated": "Be terse and impatient. Cut to the point. Tolerate no fluff.",
}


def trait_mood_table():
    """TRAIT_MOOD as binary32 values, its texts checked first: their magnitudes, valence then arousal arm by arm,
    must be the recorded literals of mood/baseline.rs:102–176 in source order (the facts record a literal's text, not
    its sign). {(kind, level): (valence, arousal)}."""
    rec = [raw for ln, raw, _, _ in rs.float_literal_sites("mood/baseline") if 102 <= ln <= 176]
    mine = [x.lstrip("-") for va in TRAIT_MOOD.values() for x in va]
    if rec != mine:
        raise SystemExit("gen: TRAIT_MOOD is not mood/baseline.rs:102–176's literals")
    return {k: (lit32(v), lit32(a)) for k, (v, a) in TRAIT_MOOD.items()}


def mood_terms(v, terms):
    """A sum of INFLUENCE-style terms over the vector v, left to right, each operation one binary32 rounding."""
    R = TIER.rnd
    s, d, c = terms[0]
    x = v[MOOD_FIELDS.index(d)]
    acc = R((-x if s < 0 else x) * lit32(c))
    for s, d, c in terms[1:]:
        y = R(v[MOOD_FIELDS.index(d)] * lit32(c))
        acc = R(acc - y) if s < 0 else R(acc + y)
    return acc


def mood_influence(v, kind):
    """`mood_trait_influence(mood, kind)` (mood/baseline.rs:59): the kind's arm, clamped to [-1, 1] (a NaN stays)."""
    return rclamp(mood_terms(v, INFLUENCE[kind]), -1.0, 1.0)


def amplifier(lv, kinds, emo, val):
    """`emotion_amplifier(profile, emotion, valence)` (mood/baseline.rs:17): the match's arms in order, their guards
    included (`Frustration | Arousal if valence < 0.0`, `Joy if valence > 0.0`; a NaN valence passes neither), then
    `(1.0 + modifier).clamp(0.5, 2.0)`."""
    R = TIER.rnd

    def n(k):
        return level_norm(lv[kinds.index(k)])
    pa, co, em, sk = n("Patience"), n("Confidence"), n("Empathy"), n("Skepticism")
    if emo in ("Frustration", "Arousal") and val < 0.0:
        mod = R(R(R(-pa * lit32("0.3")) - R(co * lit32("0.2"))) + R(sk * lit32("0.1")))
    elif emo == "Trust":
        mod = R(R(em * lit32("0.3")) - R(sk * lit32("0.2")))
    elif emo == "Joy" and val > 0.0:
        mod = R(em * lit32("0.2"))
    elif emo == "Joy":
        mod = R(R(-pa * lit32("0.2")) - R(co * lit32("0.1")))
    elif emo == "Interest":
        mod = R(n("Curiosity") * lit32("0.3"))
    else:
        mod = 0.0
    return rclamp(R(1.0 + mod), 0.5, 2.0)


def compound_effects(lv, kinds, levels):
    """`compute_compound_effects` (mood/baseline.rs:232): v and a from 0.0, each rule that holds adding its steps."""
    R = TIER.rnd
    hi, lo = levels.index("High"), levels.index("Low")

    def holds(k, test):
        x = lv[kinds.index(k)]
        return x >= hi if test == ">=" else x <= lo
    v = a = 0.0
    for k1, t1, k2, t2, dv, da in COMPOUND_RULES:
        if holds(k1, t1) and holds(k2, t2):
            v = R(v + lit32(dv))
            a = R(a + lit32(da))
    return v, a


def derive_baseline(lv, kinds, levels, tab):
    """`derive_mood_baseline(profile)` (mood/baseline.rs:196): each kind's (valence, arousal) summed from 0.0 in
    `TraitKind::ALL`'s order, over `COUNT as f32`, clamped; plus the compound effects, clamped; joy and arousal of a
    neutral vector."""
    R = TIER.rnd
    tv = ta = 0.0
    for i, k in enumerate(kinds):
        mv, ma = tab.get((k, levels[lv[i]]), (0.0, 0.0))
        tv = R(tv + mv)
        ta = R(ta + ma)
    cnt = float(len(kinds))
    bv, ba = rclamp(R(tv / cnt), -1.0, 1.0), rclamp(R(ta / cnt), -1.0, 1.0)
    cv, ca = compound_effects(lv, kinds, levels)
    out = [0.0] * 6
    out[0] = rclamp(R(bv + cv), -1.0, 1.0)
    out[1] = rclamp(R(ba + ca), -1.0, 1.0)
    return out


def ab_new(core):
    """`AdaptiveBaseline::new(core)` (mood/baseline.rs:303): [core, adapted, adaptation_rate, recovery_rate]."""
    return [list(core), list(core), lit32("0.01"), lit32("0.05")]


def ab_adapt(st, recent):
    """`adapt(recent)` (mood/baseline.rs:316): adapted blended toward recent by adaptation_rate, then toward core by
    recovery_rate."""
    core, ad, ar, rr = st
    return [core, mood_blend(mood_blend(ad, recent, ar), core, rr), ar, rr]


def ab_drift(st):
    """`drift()` (mood/baseline.rs:332): the six differences adapted - core, their squares summed left to right, the
    square root."""
    R = TIER.rnd
    d = [R(a - c) for a, c in zip(st[1], st[0])]
    s = R(d[0] * d[0])
    for x in d[1:]:
        s = R(s + R(x * x))
    return rsqrt(TIER, s)


AB_FIELDS = ["core", "adapted", "adaptation_rate", "recovery_rate"]


def ab_json(st):
    return ('{"core":' + mood_json(st[0]) + ',"adapted":' + mood_json(st[1]) + ',"adaptation_rate":'
            + TIER.json_text(st[2]) + ',"recovery_rate":' + TIER.json_text(st[3]) + "}")


def json_ab(b):
    """serde's derive reading an AdaptiveBaseline: four fields, the vectors as MoodVector reads them, the rates
    numbers (the binary32 nearest each). The state, or JsonRefused."""
    core, ad, ar, rr = json_struct_value(json_doc(b), AB_FIELDS)
    out = [json_mood_value(core), json_mood_value(ad)]
    for x in (ar, rr):
        if not (isinstance(x, tuple) and x[0] == "num"):
            raise JsonRefused("a rate that is no number")
        out.append(TIER.from_bits(nearest_bits(x[1], TIER.width)))
    return out


TENDENCY = ["Approach", "Avoid", "Confront", "Withdraw", "Protect", "Neutral"]


def tendency(v):
    """`action_tendency(mood)` (mood/prompt.rs:74): the five candidates, each `.max(0.0)` (a NaN gives 0.0); the
    greatest by `max_by(partial_cmp)`, which keeps a later candidate that compares equal; Neutral below 0.1 (f32).
    (kind index, intensity), Neutral's intensity 0.0."""
    c = [rmax(mood_terms(v, ts), 0.0) for ts in TENDENCY_TERMS]
    best = 0
    for k in range(1, 5):
        if not c[best] > c[k]:
            best = k
    if c[best] < lit32("0.1"):
        return TENDENCY.index("Neutral"), 0.0
    return best, c[best]


def tendency_json(k, x):
    """serde_json's text of an ActionTendency: `"Neutral"`, else `{"Name":{"intensity":x}}`."""
    if TENDENCY[k] == "Neutral":
        return '"Neutral"'
    return '{"' + TENDENCY[k] + '":{"intensity":' + TIER.json_text(x) + "}}"


def json_tendency(b):
    """serde's reading of an ActionTendency (ADR 011 Decision 3): Neutral as `"Neutral"` or `{"Neutral":null}`; a
    struct variant as the one-member object `{"Name":{…}}` whose value is the struct `{intensity}` (by name or as a
    one-element array); a struct variant's bare name, or a null payload, and a payload on Neutral are refused.
    (kind index, intensity), or JsonRefused."""
    v = json_doc(b)
    name, val = json_member(v)
    if isinstance(v, str) or (name is not None and val is None):
        k = json_unit(v, TENDENCY)
        if TENDENCY[k] != "Neutral":
            raise JsonRefused("a struct variant without its fields")
        return k, 0.0
    if name is None:
        raise JsonRefused("not one variant")
    if name not in TENDENCY:
        raise JsonRefused("an unknown variant")
    if name == "Neutral":
        raise JsonRefused("a unit variant with a payload")
    (x,) = json_struct_value(val, ["intensity"])
    if not (isinstance(x, tuple) and x[0] == "num"):
        raise JsonRefused("an intensity that is no number")
    return TENDENCY.index(name), TIER.from_bits(nearest_bits(x[1], TIER.width))


def tendency_toks(k, x):
    return [g.e("ActionTendency", TENDENCY[k])] + ([] if TENDENCY[k] == "Neutral" else [TIER.tok(x)])


def mood_baseline_rows(m, emos, states, sd):
    """baseline.rs and prompt.rs: `emotion_amplifier` (every emotion, valences around 0 and binary32's specials),
    `mood_trait_influence` (every kind), `derive_mood_baseline` (every compound rule alone and at its edges, every
    level at once, draws), AdaptiveBaseline's `new`, `adapt` (once, and runs of up to 200 calls), `drift` and JSON both
    ways; `mood_tone_guide`, `compose_mood_prompt` (every MoodState its classify gives), `action_tendency` (ties, the
    0.1 edge, specials) and ActionTendency's JSON both ways and `==`. A profile's tokens: its name `s:`, then its 15
    levels `i:`; an AdaptiveBaseline's: core, adapted, the two rates (14 `g:`); an ActionTendency's: its kind `e:`,
    then its intensity `g:` unless Neutral."""
    rng = Rng(SEED + 2000)
    R = TIER.rnd
    kinds = enum_variants("traits/kind", "TraitKind")
    levels = enum_variants("traits/kind", "TraitLevel")
    if enum_variants("mood/prompt", "ActionTendency") != TENDENCY:
        raise SystemExit("gen: ActionTendency's variants moved")
    if sorted(TONE_GUIDES) != sorted(states) or sorted(INFLUENCE) != sorted(kinds):
        raise SystemExit("gen: a tone guide or an influence arm is missing")
    tab = trait_mood_table()

    def vt(v):
        return [TIER.tok(x) for x in v]
    profs = [[k] * 15 for k in range(5)]
    for k1, t1, k2, t2, _, _ in COMPOUND_RULES:
        for a in range(5):
            for b in range(5):
                if (a in (1, 2, 3)) or (b in (1, 2, 3)):
                    p = [2] * 15
                    p[kinds.index(k1)] = a
                    p[kinds.index(k2)] = b
                    profs.append(p)
    profs += [[rng.int(0, 4) for _ in kinds] for _ in range(120)]
    for p in profs:
        m.row("derive_mood_baseline", "A", [g.s("p")] + [g.i(x) for x in p], vt(derive_baseline(p, kinds, levels, tab)))
    vals = list(TIER.specials()) + [R(x) for x in (0.25, -0.25, 0.75, -0.9)]
    for j, p in enumerate(profs[:5] + profs[-60:]):
        for e in emos:
            for val in vals[j % 4::4]:
                m.row("emotion_amplifier", "A", [g.s("p")] + [g.i(x) for x in p] + [g.i(emos.index(e)), TIER.tok(val)],
                      [TIER.tok(amplifier(p, kinds, e, val))])
    vs = mood_vectors(rng, 60)
    for v in vs:
        for k in kinds:
            m.row("mood_trait_influence", "A", vt(v) + [g.i(kinds.index(k))], [TIER.tok(mood_influence(v, k))])
    for i, s in enumerate(states):
        m.row("mood_tone_guide", "A", [g.i(i)], [g.s(TONE_GUIDES[s])])
    # Every vector, then draws until every MoodState has a row.
    seen = set()
    draws = [[R(rng.uniform(-1.0, 1.0)) for _ in range(6)] for _ in range(3000)]
    for j, v in enumerate(vs + draws):
        s = es_classify(v)
        if j >= len(vs) and s in seen:
            continue
        seen.add(s)
        m.row("compose_mood_prompt", "A", vt(v), [g.s("## Current Mood: " + sd[s] + "\n\n" + TONE_GUIDES[s] + "\n")])
        if j >= len(vs) and len(seen) == len(states):
            break
    if len(seen) != len(states):
        raise SystemExit("gen: compose_mood_prompt's rows miss a MoodState")
    ties = [[0.0, 0.0, 0.0, R(0.5), 0.0, 0.0], [R(-0.5), 0.0, 0.0, R(-0.5), 0.0, 0.0], [R(0.2)] + [0.0] * 5,
            [TIER.from_bits(TIER.bits(R(0.2)) - 1)] + [0.0] * 5, [R(0.8), 0.0, 0.0, R(0.5), 0.0, 0.0],
            [0.0, R(0.6), R(0.5), 0.0, 0.0, R(0.8)], [R(-0.8), R(-0.5), 0.0, 0.0, 0.0, 0.0]]
    for v in vs + ties:
        k, x = tendency(v)
        m.row("action_tendency", "A", vt(v), tendency_toks(k, x))
    xs = list(TIER.specials()) + [R(x) for x in (0.1, 0.15, 0.75, 1.5)]
    for k in range(6):
        for x in xs[k % 3::3]:
            m.row("ActionTendency::to_json", "A", [g.i(k), TIER.tok(x)], [g.s(tendency_json(k, x))])
    for a in range(6):
        for b in range(6):
            for x, y in ((R(0.5), R(0.5)), (R(0.5), R(0.25)), (0.0, -0.0), (NAN, NAN), (INF, INF)):
                eq = a == b and (TENDENCY[a] == "Neutral" or x == y)
                m.row("ActionTendency::eq", "A", [g.i(a), TIER.tok(x), g.i(b), TIER.tok(y)], [g.b(eq)])
    docs = [tendency_json(k, x) for k in range(6) for x in (R(0.5), R(0.125))]
    docs += ['{"Neutral":null}', ' "Neutral" ', '{ "Approach" : { "intensity" : 0.3 } }', '{"Avoid":[0.25]}',
             '{"Confront":{"intensity":1e39}}', '{"Withdraw":{"intensity":-0}}', '{"Protect":{"x":1,"intensity":2}}',
             '{"Approach":null}', '"Approach"', '{"Neutral":{}}', '{"Neutral":[]}', '{"Neutral":1}',
             '{"Avoid":{}}', '{"Avoid":[]}', '{"Avoid":[0.5,1]}', '{"Avoid":{"intensity":null}}',
             '{"Avoid":{"intensity":"1"}}', '{"Flee":{"intensity":1}}', '"neutral"', '"Flee"',
             '{"Approach":{"intensity":1},"Avoid":{"intensity":1}}', '{"Avoid":{"intensity":1,"intensity":2}}',
             '{"Avoid":{"intensity":1e400}}', "{}", "[]", "null", "", '["Neutral"]', '{"\\u0041pproach":[1]}']
    for d in docs:
        try:
            k, x = json_tendency(d.encode())
            out = tendency_toks(k, x)
        except JsonRefused:
            out = [g.NONE]
        m.row("ActionTendency::from_json", "A", [g.s(d)], out)
    rates = list(TIER.specials()) + [lit32("0.01"), lit32("0.05"), R(0.3), R(1.5), R(-0.2)]
    for k, v in enumerate(vs[:30]):
        m.row("AdaptiveBaseline::new", "A", vt(v), [t for x in ab_new(v)[:2] for t in vt(x)]
              + [TIER.tok(lit32("0.01")), TIER.tok(lit32("0.05"))])
    sts = []
    for k in range(160):
        st = [vs[rng.int(0, len(vs) - 1)], vs[rng.int(0, len(vs) - 1)], lit32("0.01"), lit32("0.05")]
        if k % 3 == 1:
            st[2], st[3] = rates[rng.int(0, len(rates) - 1)], rates[rng.int(0, len(rates) - 1)]
        elif k % 3 == 2:
            st[1] = st[0]
        sts.append(st)

    def stoks(st):
        return vt(st[0]) + vt(st[1]) + [TIER.tok(st[2]), TIER.tok(st[3])]
    for k, st in enumerate(sts):
        recent = vs[(k * 7) % len(vs)]
        m.row("AdaptiveBaseline::adapt", "A", stoks(st) + vt(recent), stoks(ab_adapt(st, recent)))
        m.row("AdaptiveBaseline::drift", "A", stoks(st), [TIER.tok(ab_drift(st))])
        if k < 30:
            n = [10, 100, 200][k % 3]
            s2 = st
            for _ in range(n):
                s2 = ab_adapt(s2, recent)
            m.row("AdaptiveBaseline::adapt_n", "A", stoks(st) + vt(recent) + [g.i(n)], stoks(s2), "adapt n times")
        if k < 16:
            m.row("AdaptiveBaseline::to_json", "A", stoks(st), [g.s(ab_json(st))])
    fin = [st for st in sts if all(x == x and not math.isinf(x) for y in st[:2] for x in y + st[2:])][:8]
    z = '{"joy":0,"arousal":0,"dominance":0,"trust":0,"interest":0,"frustration":0}'
    docs = [ab_json(st) for st in fin]
    docs += ['{"core":' + z + ',"adapted":[0.5,0,0,0,0,0],"adaptation_rate":0.01,"recovery_rate":0.05}',
             '[[0,0,0,0,0,0],[5,-5,0.5,0,0,0],0.5,1e39]',
             '{"recovery_rate":1,"adaptation_rate":2,"adapted":' + z + ',"core":' + z + ',"x":[1]}',
             '{"core":' + z + ',"adapted":' + z + ',"adaptation_rate":0.01}',
             '{"core":' + z + ',"adapted":' + z + ',"adaptation_rate":null,"recovery_rate":0.05}',
             '{"core":null,"adapted":' + z + ',"adaptation_rate":0.01,"recovery_rate":0.05}',
             '[[0,0,0,0,0,0],[0,0,0,0,0,0],0.5]', '{"core":{},"adapted":{},"adaptation_rate":0,"recovery_rate":0}',
             "{}", "[]", "null", ""]
    for d in docs:
        try:
            out = stoks(json_ab(d.encode()))
        except JsonRefused:
            out = [g.NONE]
        m.row("AdaptiveBaseline::from_json", "A", [g.s(d)], out)


# ── archetype (M4 part 1) ──

LAYERS = ["Soul", "Spirit", "Brain", "Body", "Heart"]
IC_FIELDS = [x.lower() for x in LAYERS]


def arche_layer_text(k):
    """Layer k's Display and description (archetype.rs:56, :67)."""
    return LAYERS[k], dict(rs.archetype_tables()["description"])[LAYERS[k]]


def arche_preamble():
    """`compose_preamble()` (archetype.rs:219): its pieces in order, the loop's line once per layer of `ALL`. The whole
    text is constant."""
    out = ""
    for kind, text in rs.archetype_tables()["preamble"]:
        text = text.replace("\\n", "\n")
        if kind == "text":
            out += text
        else:
            for k in range(len(LAYERS)):
                a, b = text.split("{}", 1)
                c, d = b.split("{}", 1)
                name, desc = arche_layer_text(k)
                out += a + name + c + desc + d + "\n"
    return out


def arche_identity_prompt(c):
    """`compose_identity_prompt(content)` (archetype.rs:237): the preamble, a newline, then `### {}\n\n{}\n\n` for each
    layer that has content."""
    return arche_preamble() + "\n" + "".join(f"### {LAYERS[k]}\n\n{x}\n\n" for k, x in enumerate(c) if x is not None)


def arche_crew_prompt(members):
    """`compose_crew_prompt(members)` (archetype.rs:476)."""
    out = arche_preamble() + f"\n## Crew ({len(members)} members)\n\n"
    for name, c in members:
        out += f"### {name}\n\n" + "".join(f"**{LAYERS[k]}**: {x}\n\n" for k, x in enumerate(c) if x is not None)
    return out


def arche_validate(c, req, mx, mn):
    """`validate(rules)` (archetype.rs:142): a MissingRequired for each required layer without content, in the rules'
    order (a repeated layer repeats it); then, over `ALL`, a TooLong for each content of more chars than max; then a
    TooShort for each of fewer than min. [(variant, Display text)]; a limit is a usize or None."""
    out = [("MissingRequired", f"required layer missing: {LAYERS[k]}") for k in req if c[k] is None]
    if mx is not None:
        out += [("TooLong", f"{LAYERS[k]} too long: {len(x)} chars (max {mx})") for k, x in enumerate(c)
                if x is not None and len(x) > mx]
    if mn is not None:
        out += [("TooShort", f"{LAYERS[k]} too short: {len(x)} chars (min {mn})") for k, x in enumerate(c)
                if x is not None and len(x) < mn]
    return out


def arche_merge(a, b, sep):
    """`merge(other, separator)` (archetype.rs:197), layer by layer."""
    return [y if x is None else x if y is None else x + sep + y for x, y in zip(a, b)]


def json_opt(v, f):
    return "null" if v is None else f(v)


def ic_json(c):
    return "{" + ",".join(f'"{n}":' + json_opt(x, json_ref.serde_string) for n, x in zip(IC_FIELDS, c)) + "}"


def rules_json(req, mx, mn):
    return ('{"required_layers":[' + ",".join(f'"{LAYERS[k]}"' for k in req) + '],"max_layer_length":'
            + json_opt(mx, str) + ',"min_layer_length":' + json_opt(mn, str) + "}")


def json_option_struct(v, names, optional):
    """serde's derive reading a struct some of whose fields (`optional`) are `Option<T>`: a missing one is None in the
    map form; a sequence still holds every field. [value or None], or JsonRefused."""
    if isinstance(v, JsonObject):
        out = [v.field(n) for n in names]
        if any(x is MISSING and n not in optional for x, n in zip(out, names)):
            raise JsonRefused("a missing field")
        return [None if x is MISSING else x for x in out]
    return json_struct_value(v, names)


def json_ic_value(v):
    """An IdentityContent from a parsed value: five `Option<String>` fields, `null` or missing None."""
    c = json_option_struct(v, IC_FIELDS, IC_FIELDS)
    if not all(x is None or isinstance(x, str) for x in c):
        raise JsonRefused("a layer that is no string")
    return c


def json_rules(b):
    """serde's reading of a ValidationRules: `required_layers` an array of unit IdentityLayers; each limit an
    `Option<usize>`."""
    req, mx, mn = json_option_struct(json_doc(b), ["required_layers", "max_layer_length", "min_layer_length"],
                                     ["max_layer_length", "min_layer_length"])
    if not isinstance(req, list):
        raise JsonRefused("required_layers that are no array")
    req = [json_unit(x, LAYERS) for x in req]
    lim = []
    for x in (mx, mn):
        if x is None:
            lim.append(None)
            continue
        if not (isinstance(x, tuple) and x[0] == "num" and re.fullmatch(r"(0|[1-9][0-9]*)", x[1])) or int(x[1]) >= U64:
            raise JsonRefused("a limit that is no usize")
        lim.append(int(x[1]))
    return req, lim[0], lim[1]


def arche_templates():
    """[(fn, name, description, [(layer index, text)])] in source order, the list and the lookup checked against it."""
    d = rs.archetype_tables()
    if d["list"] != [n for _, n, _, _ in d["templates"]] or d["get"] != [(n, f) for f, n, _, _ in d["templates"]]:
        raise SystemExit("gen: list_templates, get_template and the template fns disagree")
    return [(f, n, a, [(LAYERS.index(k), x) for k, x in ls]) for f, n, a, ls in d["templates"]]


def template_apply(ls):
    """`apply()` (archetype.rs:333): each pair `set` in order."""
    c = [None] * 5
    for k, x in ls:
        c[k] = x
    return c


def template_json(name, about, ls):
    return ('{"name":' + json_ref.serde_string(name) + ',"description":' + json_ref.serde_string(about) + ',"layers":['
            + ",".join(f'["{LAYERS[k]}",' + json_ref.serde_string(x) + "]" for k, x in ls) + "]}")


def archetype_rows():
    """tests/golden/archetype.tsv, class A: CosmicArchetype and IdentityLayer (Display, description, JSON both ways,
    `==`); IdentityContent's `set`, `clear`, `get`, `populated_count`, `merge`, `validate`, `is_valid` and JSON both
    ways over contents with multibyte, empty, long and ill-formed texts (read as `from_utf8_lossy` reads them: ADR 009
    row 15); ValidationRules' `default`, `strict` and JSON (its limits over the whole usize range); the templates, their
    `apply`, JSON, list and lookup; CrewMember's JSON; and every prompt. A content's tokens are its five layers, `s:`
    or, for None, `n:`; a rules' its limits (`i:`, the usize's i64 word, or `n:`), then its required layers (`i:`); a
    validation error's its variant `E:`, then its Display text."""
    m = tier_module("archetype")
    rng = Rng(SEED + 2100)
    cosmic, layers = enum_variants("archetype", "CosmicArchetype"), enum_variants("archetype", "IdentityLayer")
    if layers != LAYERS:
        raise SystemExit("gen: IdentityLayer's variants moved")
    for ename, nm in (("CosmicArchetype", cosmic), ("IdentityLayer", layers)):
        disp = display_table("archetype", ename)
        for i, v in enumerate(nm):
            m.row(f"{ename}::to_string", "A", [g.i(i)], [g.s(disp[v])], f"{ename}::{v}")
            m.row(f"{ename}::to_json", "A", [g.i(i)], [g.s(f'"{v}"')], f"{ename}::{v}")
            for j in range(len(nm)):
                m.row(f"{ename}::eq", "A", [g.i(i), g.i(j)], [g.b(i == j)])
        for d in unit_docs(nm):
            try:
                out = [g.e(ename, nm[json_unit(json_doc(d), nm)])]
            except JsonRefused:
                out = [g.NONE]
            m.row(f"{ename}::from_json", "A", [g.sb(d)], out)
    for k in range(5):
        m.row("IdentityLayer::description", "A", [g.i(k)], [g.s(arche_layer_text(k)[1])])

    texts = [b"", b"a", b"You are a helpful assistant.", "こんにちは".encode(), "é — ß".encode(), b"line\nbreak\ttab",
             b'"quoted" \\ back', b"x\xffy", b"\xe3\x81", b"\xf0\x90\x80z", b"exactly 10", b"nine char", b"0123456789A",
             "\U0001f600\U0001f600".encode(), b"\x01\x1f", b"x" * 100, "ü".encode() * 33 + b"tail", b"\xc0\xafover",
             b"eight by" * 4, "seven bé".encode() * 3]

    def low(b):
        return None if b is None else text_ref.from_utf8_lossy(b)

    def raw(c):
        return [g.NONE if x is None else g.sb(x) for x in c]

    def txt(c):
        return [g.NONE if x is None else g.s(x) for x in c]
    conts = [[None] * 5, [b"soul", None, None, None, None], [b""] * 5]
    conts += [[texts[(k + 3 * j) % len(texts)] for j in range(5)] for k in range(len(texts))]
    conts += [[texts[rng.int(0, len(texts) - 1)] if rng.unit() < 0.6 else None for _ in range(5)] for _ in range(60)]
    for n, c in enumerate(conts):
        lc = [low(x) for x in c]
        m.row("IdentityContent::populated_count", "A", raw(c), [g.i(sum(x is not None for x in c))])
        for k in ((n, n + 2) if n > 2 else range(5)):
            k %= 5
            x = texts[(n * 7 + k) % len(texts)]
            m.row("IdentityContent::set", "A", raw(c) + [g.i(k), g.sb(x)], txt(lc[:k] + [low(x)] + lc[k + 1:]))
            m.row("IdentityContent::clear", "A", raw(c) + [g.i(k)], txt(lc[:k] + [None] + lc[k + 1:]))
        m.row("IdentityContent::to_json", "A", raw(c), [g.s(ic_json(lc))])
        m.row("compose_identity_prompt", "A", raw(c), [g.s(arche_identity_prompt(lc))])
        o = conts[(n * 5 + 3) % len(conts)]
        sep = [b"\n", b" | ", b"", b"\n\n", "→".encode(), b"\xff"][n % 6]
        m.row("IdentityContent::merge", "A", raw(c) + raw(o) + [g.sb(sep)],
              txt(arche_merge(lc, [low(x) for x in o], low(sep))))
    lims = [None, 0, 1, 2, 5, 10, 28, 99, 100, 2000, U64 - 1, 1 << 63, (1 << 63) - 1]

    def lt(x):
        return g.NONE if x is None else g.i(word(x))
    for n, c in enumerate(conts):
        lc = [low(x) for x in c]
        for j in range(6):
            mx, mn = lims[(n + 5 * j) % len(lims)], lims[(n * 3 + 7 * j) % len(lims)]
            req = [[], [0], [0, 1], [4, 2, 0], [0, 0, 3], [1, 2, 3, 4, 0]][(n + j) % 6]
            if j == 0:
                mx, mn, req = 2000, 10, [0, 1]
            if j == 1:
                mx, mn, req = None, None, [0]
            errs = arche_validate(lc, req, mx, mn)
            ins = raw(c) + [lt(mx), lt(mn)] + [g.i(k) for k in req]
            m.row("IdentityContent::validate", "A", ins,
                  [g.v(len(errs))] + [x for v, d in errs for x in (g.err(v), g.s(d))])
            m.row("IdentityContent::is_valid", "A", ins, [g.b(not errs)])

    def rt(req, mx, mn):
        return [lt(mx), lt(mn), g.v(len(req))] + [g.e("IdentityLayer", LAYERS[k]) for k in req]
    m.row("ValidationRules::default", "A", [], rt([0], None, None))
    m.row("ValidationRules::strict", "A", [], rt([0, 1], 2000, 10))
    docs = []
    for n in range(26):
        req, mx, mn = [[], [0], [0, 1], [4, 2, 0, 0]][n % 4], lims[n % len(lims)], lims[(n * 5 + 1) % len(lims)]
        m.row("ValidationRules::to_json", "A", [lt(mx), lt(mn)] + [g.i(k) for k in req], [g.s(rules_json(req, mx, mn))])
        docs.append(rules_json(req, mx, mn))
    docs += ['{"required_layers":[]}', '{"min_layer_length":3,"x":[1],"required_layers":["Heart",{"Body":null}]}',
             '[["Soul"],5,null]', '[["Soul"],5]', '[["Soul"]]', '{"required_layers":null}', '{"max_layer_length":5}',
             '{"required_layers":["soul"]}', '{"required_layers":[],"max_layer_length":-1}',
             '{"required_layers":[],"max_layer_length":1.0}', '{"required_layers":[],"max_layer_length":1e2}',
             '{"required_layers":[],"max_layer_length":18446744073709551616}',
             '{"required_layers":[],"max_layer_length":"5"}', '{"required_layers":"Soul"}', "{}", "[]", "null", ""]
    for d in docs:
        try:
            out = rt(*json_rules(d.encode()))
        except JsonRefused:
            out = [g.NONE]
        m.row("ValidationRules::from_json", "A", [g.s(d)], out)
    docs = [ic_json([low(x) for x in c]).encode() for c in conts[:30] if b"\x01\x1f" not in c]
    docs += [x.encode() for x in (
        "{}", '{"soul":null}', '{"heart":"h","soul":"s"}', '{"soul":"a","x":{"soul":1}}', '["a",null,"b",null,""]',
        '["a"]', "[]", '[null,null,null,null,null,null]', '{"soul":1}', '{"soul":["a"]}', '{"soul":"a","soul":"b"}',
        '{"Soul":"a"}', '{"soul":"\\u00e9\\ud83d\\ude00\\n"}', '{"soul":"\\ud800"}', "null", "", '"soul"')]
    docs += [b'{"soul":"\xff"}']
    for d in docs:
        try:
            out = txt(json_ic_value(json_doc(d)))
        except JsonRefused:
            out = [g.NONE]
        m.row("IdentityContent::from_json", "A", [g.sb(d)], out if len(out) == 5 else [g.err("Deserialize")])

    temps = arche_templates()
    m.row("list_templates", "A", [], [g.v(len(temps))] + [g.s(n) for _, n, _, _ in temps])

    def tt(n, a, ls):
        return [g.s(n), g.s(a), g.v(len(ls))] + [x for k, y in ls for x in (g.e("IdentityLayer", LAYERS[k]), g.s(y))]
    for f, n, a, ls in temps:
        m.row(f, "A", [], tt(n, a, ls))
        m.row("get_template", "A", [g.s(n)], tt(n, a, ls))
        m.row("ArchetypeTemplate::apply", "A", [g.s(n)], txt(template_apply(ls)))
        m.row("ArchetypeTemplate::to_json", "A", [g.s(n)], [g.s(template_json(n, a, ls))])
    for q in (b"nonexistent", b"", b"Expert", b"expert ", b"exper", b"expert\xff"):
        m.row("get_template", "A", [g.sb(q)], [g.NONE])

    m.row("compose_preamble", "A", [], [g.s(arche_preamble())])
    names = [b"Alice", b"", "Zoë".encode(), b"a\"b", b"x\xffy", b"Guard"]
    for n in range(40):
        mem = [(names[(n + 2 * j) % len(names)], conts[(n * 7 + 3 * j) % len(conts)]) for j in range(n % 4)]
        out = arche_crew_prompt([(low(a), [low(x) for x in c]) for a, c in mem])
        if len(out.encode()) > 4096:
            raise SystemExit("gen: a crew prompt row outgrows the harness's buffer")
        m.row("compose_crew_prompt", "A", [g.i(len(mem))] + [x for a, c in mem for x in [g.sb(a)] + raw(c)], [g.s(out)])
    docs = []
    for n, c in enumerate(conts[:24]):
        a = names[n % len(names)]
        d = '{"name":' + json_ref.serde_string(low(a)) + ',"identity":' + ic_json([low(x) for x in c]) + "}"
        m.row("CrewMember::to_json", "A", [g.sb(a)] + raw(c), [g.s(d)])
        docs.append(d)
    docs += ['{"identity":{},"name":"n"}', '["n",{}]', '["n",["a",null,null,null,null]]', '{"name":"n"}',
             '{"name":null,"identity":{}}', '{"name":"n","identity":null}', '{"name":"n","identity":{"soul":1}}', "{}"]
    for d in docs:
        try:
            a, c = json_struct_value(json_doc(d.encode()), ["name", "identity"])
            if not isinstance(a, str):
                raise JsonRefused("a name that is no string")
            out = [g.s(a)] + txt(json_ic_value(c))
        except JsonRefused:
            out = [g.err("Deserialize")]
        m.row("CrewMember::from_json", "A", [g.s(d)], out)
    return m


# ── spirit and presets (M4 part 2) ──

SPIRIT_INTRO = ("Your Spirit is the animating force within you — the passions that drive you, the inspirations that "
                "illuminate your path, and the pains that ground your empathy.\n\n")
# Each list of a Spirit: its field, its type, the type's fields, and compose_prompt's heading and label for it.
SPIRIT_LISTS = [
    ("passions", "Passion", ["name", "description", "intensity", "is_active"],
     "### Passions\nWhat drives me:\n", "intensity"),
    ("inspirations", "Inspiration", ["source", "description", "impact", "is_active"],
     "### Inspirations\nWhat inspires me:\n", "impact"),
    ("pains", "Pain", ["trigger", "description", "severity", "is_active"],
     "### Pain Points\nWhat causes me distress:\n", "severity"),
]


def spirit_unit(x):
    """`unit(x)` (spirit.rs:60): a NaN 0.0, else clamped to [0, 1]."""
    return 0.0 if x != x else rclamp(x, 0.0, 1.0)


def spirit_prompt(sp):
    """`compose_prompt()` (spirit.rs:139): nothing for a spirit of no element; else the opening, then a section for each
    list with an active element, a line for each active one, `{:.1}` of its strength. sp: three lists of (text,
    description, strength, active)."""
    if not any(sp):
        return ""
    out = SPIRIT_INTRO
    for items, (_, _, _, head, label) in zip(sp, SPIRIT_LISTS):
        if any(a for _, _, _, a in items):
            out += head
            for n, d, x, a in items:
                if a:
                    s = "NaN" if x != x else text_ref.fixed(float(x), 1, TIER.width)
                    out += f"- **{n}** ({label}: {s}): {d}\n"
            out += "\n"
    return out


def spirit_item_json(it, fields):
    n, d, x, a = it
    vals = [json_ref.serde_string(n), json_ref.serde_string(d), TIER.json_text(x), "true" if a else "false"]
    return "{" + ",".join(f'"{k}":{v}' for k, v in zip(fields, vals)) + "}"


def spirit_json(sp):
    return "{" + ",".join(f'"{f}":[' + ",".join(spirit_item_json(it, fs) for it in items) + "]"
                          for items, (f, _, fs, _, _) in zip(sp, SPIRIT_LISTS)) + "}"


def json_spirit_item(v, fields):
    """A Passion, Inspiration or Pain from a parsed value: two strings, a number (the binary32 nearest it, unclamped),
    a bool."""
    n, d, x, a = json_struct_value(v, fields)
    if not isinstance(n, str) or not isinstance(d, str) or not isinstance(a, bool):
        raise JsonRefused("a field of another type")
    if not (isinstance(x, tuple) and x[0] == "num"):
        raise JsonRefused("a strength that is no number")
    return n, d, TIER.from_bits(nearest_bits(x[1], TIER.width)), a


def spirit_rows():
    """tests/golden/spirit.tsv, class A: `add_passion`, `add_inspiration` and `add_pain` (the strength through `unit`),
    `active_count`, `is_empty`, `compose_prompt` over strengths of every kind (a public field holds any f32) and
    inactive elements, and the JSON both ways of the three element types and of Spirit. An element's tokens: its text,
    its description (`s:`, ill-formed ones read lossily), its strength `g:` and its flag `i:`; a spirit's: its three
    counts `i:`, then its elements."""
    m = tier_module("spirit")
    rng = Rng(SEED + 2200)
    R = TIER.rnd
    texts = [b"coding", b"", "Zoë".encode(), b"a\xffb", b"open source", b"line\nbreak", b'q"uote', b"tech debt"]
    xs = list(TIER.specials()) + [R(x) for x in (0.9, 0.8, 0.6, 0.05, 0.15, 0.25, 0.35, 0.45, 0.95, 5.0, -1.0, 0.0499)]

    def low(b):
        return text_ref.from_utf8_lossy(b)

    def item(n):
        return (texts[n % len(texts)], texts[(n * 3 + 1) % len(texts)], xs[(n * 5) % len(xs)], rng.unit() < 0.7)

    def raw(it):
        return [g.sb(it[0]), g.sb(it[1]), TIER.tok(it[2]), g.i(int(it[3]))]

    def got(it):
        return [g.s(it[0]), g.s(it[1]), TIER.tok(it[2]), g.b(it[3])]

    def lossy(it):
        return low(it[0]), low(it[1]), it[2], it[3]
    for k, (_, ty, fields, _, _) in enumerate(SPIRIT_LISTS):
        add = f"Spirit::add_{ty.lower()}"
        for n in range(40):
            it = item(n + 7 * k)
            m.row(add, "A", raw(it)[:3], got((low(it[0]), low(it[1]), spirit_unit(it[2]), True)))
            m.row(f"{ty}::to_json", "A", raw(it), [g.s(spirit_item_json(lossy(it), fields))])
        a, b, c, d = fields
        docs = [f'{{"{a}":"t","{b}":"d","{c}":0.5,"{d}":true}}', f'{{"{d}":false,"{c}":7,"x":[1],"{b}":"","{a}":"é"}}',
                '["t","d",0.25,true]', f'{{"{a}":"t","{b}":"d","{c}":1e39,"{d}":true}}', '["t","d",0.25]',
                f'{{"{a}":"t","{b}":"d","{c}":-0,"{d}":false}}', f'{{"{a}":"t","{b}":"d","{c}":0.5}}',
                f'{{"{a}":null,"{b}":"d","{c}":0.5,"{d}":true}}', f'{{"{a}":"t","{b}":"d","{c}":"1","{d}":true}}',
                f'{{"{a}":"t","{b}":"d","{c}":0.5,"{d}":1}}', f'{{"{a}":"t","{b}":"d","{c}":null,"{d}":true}}',
                f'{{"{a}":"t","{b}":"d","{c}":1e400,"{d}":true}}', f'{{"{a}":"t","{b}":1,"{c}":0.5,"{d}":true}}',
                f'{{"{a}":"t","{b}":"d","{c}":0.5,"{d}":null}}', "{}", "[]", "null", "", '"t"']
        for x in docs:
            try:
                out = got(json_spirit_item(json_doc(x.encode()), fields))
            except JsonRefused:
                out = [g.NONE]
            m.row(f"{ty}::from_json", "A", [g.s(x)], out)
    sps = [[[], [], []], [[], [], [(b"x", b"d", R(0.5), False)]]]
    for n in range(90):
        sps.append([[item(n * 11 + 4 * j + i) for i in range([0, 1, 2, 3][(n >> (2 * j)) % 4])] for j in range(3)])
    good = []
    for sp in sps:
        ins = [g.i(len(x)) for x in sp] + [t for x in sp for it in x for t in raw(it)]
        ls = [[lossy(it) for it in x] for x in sp]
        m.row("Spirit::active_count", "A", ins, [g.i(sum(it[3] for x in sp for it in x))])
        m.row("Spirit::is_empty", "A", ins, [g.b(not any(sp))])
        m.row("Spirit::compose_prompt", "A", ins, [g.s(spirit_prompt(ls))])
        m.row("Spirit::to_json", "A", ins, [g.s(spirit_json(ls))])
        good.append(spirit_json(ls))
    p1 = '{"name":"n","description":"d","intensity":0.5,"is_active":true}'
    docs = good[::4] + ['{"passions":[],"inspirations":[],"pains":[]}', "[[],[],[]]",
                        '{"pains":[["t","d",1,false]],"passions":[' + p1 + '],"inspirations":[],"x":{}}',
                        '{"passions":[' + p1 + '],"inspirations":[]}', '{"passions":null,"inspirations":[],"pains":[]}',
                        '{"passions":[{}],"inspirations":[],"pains":[]}', '{"passions":{},"inspirations":[],"pains":[]}',
                        '{"passions":[' + p1 + ',1],"inspirations":[],"pains":[]}',
                        '{"passions":[],"inspirations":[' + p1 + '],"pains":[]}', "[[],[]]", "{}", "[]", "null", ""]
    for d in docs:
        try:
            vs = json_struct_value(json_doc(d.encode()), [f for f, _, _, _, _ in SPIRIT_LISTS])
            if not all(isinstance(x, list) for x in vs):
                raise JsonRefused("a list that is no array")
            its = [[json_spirit_item(x, fs) for x in v] for v, (_, _, fs, _, _) in zip(vs, SPIRIT_LISTS)]
            out = [g.i(len(x)) for x in its] + [t for x in its for it in x for t in got(it)]
        except JsonRefused:
            out = [g.NONE]
        m.row("Spirit::from_json", "A", [g.s(d)], out)
    return m


def preset_defs():
    """presets.rs's presets (rustsrc.preset_tables, a fact), the list and the lookup checked against them: dicts of id,
    name, summary, profile, description, levels (15 TraitLevel indices: Balanced unless set) and content (an
    IdentityContent's five layers)."""
    d = rs.preset_tables()
    kinds, levels = enum_variants("traits/kind", "TraitKind"), enum_variants("traits/kind", "TraitLevel")
    if d["list"] != [p["id"] for p in d["presets"]] or d["get"] != [(p["id"], p["fn"]) for p in d["presets"]]:
        raise SystemExit("gen: list_presets, get_preset and the preset fns disagree")
    out = []
    for p in d["presets"]:
        lv = [levels.index("Balanced")] * len(kinds)
        for k, v in p["traits"]:
            lv[kinds.index(k)] = levels.index(v)
        c = template_apply([(LAYERS.index(k), x) for k, x in p["identity"]])
        out.append({**{k: p[k] for k in ("id", "name", "summary", "profile", "description")}, "levels": lv, "content": c})
    return out


def presets_rows():
    """tests/golden/presets.tsv, class A: `list_presets`; `get_preset` of each id (its id, name and summary, its
    profile's name, description and 15 levels, its identity's five layers) and of names that are none (n:); each
    preset's personality prompt and identity prompt, every byte."""
    m = tier_module("presets")
    kinds, levels = enum_variants("traits/kind", "TraitKind"), enum_variants("traits/kind", "TraitLevel")
    behs = {(k, lv): t for k, lv, t in rs.trait_descriptions()["trait_behavior"]}
    ps = preset_defs()
    m.row("list_presets", "A", [], [g.v(len(ps))] + [g.s(p["id"]) for p in ps])
    for p in ps:
        m.row("get_preset", "A", [g.s(p["id"])],
              [g.s(p[k]) for k in ("id", "name", "summary", "profile", "description")]
              + [g.e("TraitLevel", levels[v]) for v in p["levels"]]
              + [g.NONE if x is None else g.s(x) for x in p["content"]])
        ins = [behs[(k, levels[v])] for k, v in zip(kinds, p["levels"]) if levels[v] != "Balanced"]
        m.row("preset::compose_prompt", "A", [g.s(p["id"])],
              [g.s("## Personality\n\n" + "".join(f"- {b}\n" for b in ins))], "get_preset(id).profile.compose_prompt()")
        m.row("preset::compose_identity_prompt", "A", [g.s(p["id"])], [g.s(arche_identity_prompt(p["content"]))],
              "compose_identity_prompt(&get_preset(id).identity)")
    for q in (b"nonexistent", b"blue-shirt-guy", b"friday", b"", b"AGNOS", b"agnos ", b"agno", b"t-ron\xff", b"t_ron"):
        m.row("get_preset", "A", [g.sb(q)], [g.NONE])
    return m


# ── sentiment (M4 part 3) ──

# SentimentConfig's fields, each the extras of one built-in lexicon (sentiment.rs:166).
CFG_FIELDS = ["extra_positive", "extra_negative", "extra_trust", "extra_curiosity", "extra_frustration"]
LEXICONS = ["POSITIVE", "NEGATIVE", "TRUST", "CURIOSITY", "FRUSTRATION"]


def sentiment_tables():
    """sentiment.rs's word tables (rustsrc.scan_items, read from the recorded const facts): {lexicon: [word]},
    'NEGATORS' [word], 'INTENSIFIERS' [(word, multiplier text)], 'SCOPE_BREAKS' [char]."""
    items = {it["name"]: rs.table_elements(it) for it in rs.scan_items("sentiment") if it["class"] == "table"}
    out = {k: [x.strip('"') for x in items[k]] for k in LEXICONS + ["NEGATORS"]}
    out["INTENSIFIERS"] = []
    for x in items["INTENSIFIERS"]:
        m = re.fullmatch(r'IntensityModifier \{ word: "(\w+)", multiplier: ([\d.]+), \}', x)
        if not m:
            raise SystemExit(f"gen: an intensity modifier was not read: {x}")
        out["INTENSIFIERS"].append((m.group(1), m.group(2)))
    out["SCOPE_BREAKS"] = [x.strip("'") for x in items["SCOPE_BREAKS"]]
    words = [w for k in LEXICONS for w in out[k]] + out["NEGATORS"] + [w for w, _ in out["INTENSIFIERS"]]
    if not all(re.fullmatch(r"[a-z]+", w) for w in words):
        raise SystemExit("gen: a sentiment word is no run of ASCII letters")
    return out


def sent_add(es, e, x):
    """`add_emotion` (sentiment.rs:605): an emotion already there takes `(old + x).clamp(-1, 1)`, a new one is pushed
    clamped."""
    for it in es:
        if it[0] == e:
            it[1] = rclamp(TIER.rnd(it[1] + x), -1.0, 1.0)
            return
    es.append([e, rclamp(x, -1.0, 1.0)])


def sent_fragment(lower, cfg, tab):
    """`analyze_fragment` (sentiment.rs:382) of a lowercased text: its tokens by `split_whitespace`, each trimmed of
    chars that are not alphanumeric at both ends; `scope_break` when what follows the last alphanumeric char holds one
    of SCOPE_BREAKS (the whole token, for one with none). In order: an empty token only breaks the scope; a negator
    (the list, or a word ending in `n't` or `n’t`) opens it for NEGATION_WINDOW tokens; an intensity modifier waits for
    the next content word; any other word scores by the modifier and the negation's sign in each lexicon that holds it.
    cfg: the five extra lists, lowercased. (valence, confidence, [[emotion, intensity]], [matched word])."""
    R = TIER.rnd
    count, pos, neg = 0, 0.0, 0.0
    matched, es = [], []
    negated, budget, mod = False, 0, 1.0
    mults = dict(tab["INTENSIFIERS"])

    def no(c):
        return not text_ref.is_alphanumeric(c)
    for word in text_ref.split_whitespace(lower):
        count += 1
        clean = text_ref.trim_matches(word, no)
        end = text_ref.str_len(text_ref.trim_end_matches(word, no))
        brk = any(c in word.encode("utf-8")[end:].decode("utf-8") for c in tab["SCOPE_BREAKS"])
        if not clean:
            if brk:
                negated, mod = False, 1.0
            continue
        if clean in tab["NEGATORS"] or clean.endswith("n't") or clean.endswith("n’t"):
            negated, budget = not brk, 3
            if brk:
                mod = 1.0
            continue
        if clean in mults:
            mod = 1.0 if brk else lit32(mults[clean])
            if brk:
                negated = False
            continue
        w = R(mod * (-1.0 if negated else 1.0))
        hit = False
        has = [clean in tab[k] or clean in x for k, x in zip(LEXICONS, cfg)]
        if has[0]:
            if w > 0.0:
                pos = R(pos + w)
            else:
                neg = R(neg + abs(w))
            matched.append(clean)
            hit = True
        if has[1]:
            if w > 0.0:
                neg = R(neg + w)
            else:
                pos = R(pos + abs(w))
            matched.append(clean)
            hit = True
        for k, e in ((2, "Trust"), (3, "Interest"), (4, "Frustration")):
            if has[k]:
                sent_add(es, e, R(lit32("0.3") * w))
                hit = True
        if hit or budget == 0:
            negated = False
        else:
            budget -= 1
        if brk:
            negated = False
        mod = 1.0
    wc = R(float(max(count, 1)))
    val = rclamp(R(R(pos / wc) - R(neg / wc)), -1.0, 1.0)
    if abs(val) > lit32("0.1"):
        sent_add(es, "Joy", val)
    tot = R(pos + neg)
    conf = 0.0 if tot < 2.0 ** -23 else R(R(rmin(R(tot / wc), 1.0) * lit32("0.8")) + lit32("0.2"))
    return val, conf, es, matched


def sent_lower_cfg(cfg):
    """`Lexicon::new` (sentiment.rs:215): each extra lowercased (`lower_cow` borrows one that is already lowercase,
    which `to_lowercase` would give back the same)."""
    return [[text_ref.str_to_lowercase(w) for w in x] for x in cfg]


def sent_analyze(text, cfg, tab):
    """`analyze_with_config` (sentiment.rs:376)."""
    return sent_fragment(text_ref.str_to_lowercase(text), sent_lower_cfg(cfg), tab)


def sent_split(text):
    """`split_sentences` (sentiment.rs:585): split after each `.`, `!` and `?`, each piece without it and trimmed, the
    empty ones dropped."""
    out, start = [], 0
    b = text.encode("utf-8")
    for i, c in text_ref.char_indices(text):
        if c in ".!?":
            seg = text_ref.trim(b[start:i].decode("utf-8"))
            if seg:
                out.append(seg)
            start = i + 1
    tail = text_ref.trim(b[start:].decode("utf-8"))
    return out + ([tail] if tail else [])


def sent_document(text, cfg, tab):
    """`analyze_sentences_with_config` (sentiment.rs:523): each sentence of the lowercased text analyzed alone; the
    aggregate's valence, confidence and emotions the means over them, each emotion's sum unclamped until then, its
    keywords all of theirs; with no sentence, the aggregate is the whole text's analysis. (aggregate, [(text,
    result)])."""
    R = TIER.rnd
    low, lc = text_ref.str_to_lowercase(text), sent_lower_cfg(cfg)
    ss = sent_split(low)
    if not ss:
        return sent_analyze(text, cfg, tab), []
    tv = tc = 0.0
    sums, kws, res = [], [], []
    for s in ss:
        r = sent_fragment(s, lc, tab)
        tv, tc = R(tv + r[0]), R(tc + r[1])
        for e, x in r[2]:
            for it in sums:
                if it[0] == e:
                    it[1] = R(it[1] + x)
                    break
            else:
                sums.append([e, x])
        kws += r[3]
        res.append((s, r))
    n = float(len(res))
    agg = (rclamp(R(tv / n), -1.0, 1.0), rclamp(R(tc / n), 0.0, 1.0),
           [[e, rclamp(R(x / n), -1.0, 1.0)] for e, x in sums], kws)
    return agg, res


def sent_dominant(es):
    """`dominant_emotion()` (sentiment.rs:47): `max_by(partial_cmp, unordered as Equal)`, which keeps a later element
    unless the one before is greater; None for no emotion."""
    if not es:
        return None
    best = es[0]
    for it in es[1:]:
        if not best[1] > it[1]:
            best = it
    return best[0]


def sent_json(r):
    v, c, es, kws = r
    return ('{"valence":' + TIER.json_text(v) + ',"confidence":' + TIER.json_text(c)
            + ',"emotions":[' + ",".join(f'["{e}",' + TIER.json_text(x) + "]" for e, x in es)
            + '],"matched_keywords":[' + ",".join(json_ref.serde_string(k) for k in kws) + "]}")


def sentence_json(s, r):
    return '{"text":' + json_ref.serde_string(s) + ',"sentiment":' + sent_json(r) + "}"


def document_json(d):
    return ('{"aggregate":' + sent_json(d[0]) + ',"sentences":[' + ",".join(sentence_json(s, r) for s, r in d[1])
            + "]}")


def cfg_json(cfg):
    return "{" + ",".join(f'"{f}":[' + ",".join(json_ref.serde_string(w) for w in x) + "]"
                          for f, x in zip(CFG_FIELDS, cfg)) + "}"


def json_f32(x):
    if not (isinstance(x, tuple) and x[0] == "num"):
        raise JsonRefused("no number")
    return TIER.from_bits(nearest_bits(x[1], TIER.width))


def json_strings(v):
    if not isinstance(v, list) or not all(isinstance(x, str) for x in v):
        raise JsonRefused("no array of strings")
    return list(v)


def json_sentiment_value(v, emos):
    """A SentimentResult from a parsed value: two numbers, `(Emotion, f32)` pairs and strings, as they are."""
    val, conf, es, kws = json_struct_value(v, ["valence", "confidence", "emotions", "matched_keywords"])
    if not isinstance(es, list) or not all(isinstance(x, list) and len(x) == 2 for x in es):
        raise JsonRefused("emotions that are no pairs")
    return json_f32(val), json_f32(conf), [[emos[json_unit(a, emos)], json_f32(b)] for a, b in es], json_strings(kws)


def json_sentence_value(v, emos):
    s, r = json_struct_value(v, ["text", "sentiment"])
    if not isinstance(s, str):
        raise JsonRefused("a text that is no string")
    return s, json_sentiment_value(r, emos)


def json_document_value(v, emos):
    a, ss = json_struct_value(v, ["aggregate", "sentences"])
    if not isinstance(ss, list):
        raise JsonRefused("sentences that are no array")
    return json_sentiment_value(a, emos), [json_sentence_value(x, emos) for x in ss]


def json_cfg_value(v):
    """A SentimentConfig from a parsed value: `#[serde(default)]` on the struct, so any field may be missing from the
    map form, and a sequence may stop early."""
    return [[] if x is MISSING else json_strings(x) for x in json_struct_value(v, CFG_FIELDS, len(CFG_FIELDS))]


def sent_toks(r):
    v, c, es, kws = r
    return ([TIER.tok(v), TIER.tok(c), g.v(len(es))] + [t for e, x in es for t in (g.e("Emotion", e), TIER.tok(x))]
            + [g.v(len(kws))] + [g.s(k) for k in kws])


def doc_toks(d):
    return sent_toks(d[0]) + [g.v(len(d[1]))] + [t for s, r in d[1] for t in [g.s(s)] + sent_toks(r)]


def sentiment_corpus(rng, tab):
    """Texts for the analyzers, as bytes: 2.1.0's tests' and benches' own, the edges by name, and seeded ones that mix
    every kind of word with punctuation before and after, case, and separators of every White_Space kind."""
    fixed = ["", "   ", "...", ". ! ?", "This is great!", "This is terrible and broken, I hate it and it's useless.",
             "The meeting is scheduled for three o'clock in the main conference room on the second floor.",
             "I'm curious but frustrated with this broken yet interesting system that I trust.",
             "good great excellent amazing wonderful fantastic love happy glad pleased awesome perfect",
             "This is not good and not bad at all.", "This is very good and extremely helpful but slightly slow.",
             "This is great! That is terrible. Overall it was fine.", "this isn’t good", "don't trust it",
             "not one two three four good", "not one two three good", "not. good", "not ! good", "No! this is great",
             "I am not sure, but it is good", "not very good", "very. good", "very ! good", "not very, good",
             "very not good", "not very very bad", "never　good", "not a good idea", "n't good",
             "ain't-good good", "not -- good", "not - - - - good", "not good. bad", "not (good)", "not, (good)",
             "not good great", "not not good", "not trust. trust", "good,bad", "good.", "¡good!", "great。bad",
             "“not” good", "Amazing work! Horrible result. Okay fine.", "a.b.c", "?good?bad?", "  . good . ",
             "ΟΔΥΣΣΕΥΣ good. ΣΑΣ ΤΑΣ.", "İstanbul is GOOD", "ΣΟΦΟΣ ΣΟΦΟΣ. ΣΟΦΟΣ", "GROOVY Groovy groovy",
             "ǅungla ǈ good", "日本語 good テスト", "٣ good Ⅻ", "é good é",
             "good́ bad", "not́ good", "’n’t good", "can’t won't good", "upset. Very upset!",
             "annoyed broken frustrated impossible useless", "no problem", "it works without error",
             "good good good good good good good good good good bad", "trust " * 12, "not trust " * 6,
             "somewhat trust slightly trust fairly trust rather trust", "extremely trust extremely trust"]
    out = [x.encode() for x in fixed]
    out += [b"not\xffgood", b"\xffgood\xff bad", b"good\xe3\x81 bad", b"not \xff good", b"\xf0\x90\x80", b"GOOD\xc3"]
    keys = [w for k in LEXICONS for w in tab[k]]
    neut = ["the", "meeting", "idea", "a", "is", "and", "but", "x1", "2026", "it", "goods", "notgood", "ver", "thankss",
            "good-ish", "o'clock", "日本", "über", "٣٤", "groovy", "janky", "vetted", "σοφος", "ΣΟΦΟΣ", "İ",
            "naïve", "disappointedly", "interestingness"]
    negs = tab["NEGATORS"] + ["don't", "isn’t", "CAN'T", "n't", "won't"]
    ints = [w for w, _ in tab["INTENSIFIERS"]]
    pre = ["", "", "", "", "", "(", '"', "¡", "“", "--", "#"]
    suf = ["", "", "", "", "", "", "", ".", ",", "!", "?", "?!", ";", ":", "...", '"', ")", "。", "!)", ",”", "'s"]
    seps = [" "] * 12 + ["  ", "\t", "\n", " ", "　", " ", "\u0085", " . ", " - "]

    def pick(x):
        return x[rng.int(0, len(x) - 1)]
    for _ in range(700):
        s = ""
        for _ in range(rng.int(0, 16)):
            u = rng.unit()
            w = pick(keys) if u < 0.4 else pick(negs) if u < 0.55 else pick(ints) if u < 0.7 else pick(neut)
            u = rng.unit()
            w = w.upper() if u < 0.15 else w[:1].upper() + w[1:] if u < 0.3 else w
            s += pick(pre) + w + pick(suf) + pick(seps)
        out.append(s.encode())
    return out


def sentiment_rows():
    """tests/golden/sentiment.tsv, class A: `analyze`, `analyze_with_config`, `analyze_sentences` and
    `analyze_sentences_with_config` over sentiment_corpus (an ill-formed text read as `from_utf8_lossy` reads it: ADR
    009 row 15) and lexicons with extras in every list, case and script; SentimentResult's three signs and
    `dominant_emotion` over values of every kind; and the JSON both ways and `==` of the three results, SentimentConfig
    both ways. A result's tokens: its valence and confidence `g:`, `v:` its emotions (`e:`, `g:`), `v:` its keywords
    `s:`; a document's: its aggregate, then `v:` its sentences, each its text and its result; a config's: for each of
    its five lists its count `i:`, then its words `s:`."""
    m = tier_module("sentiment")
    rng = Rng(SEED + 2300)
    R = TIER.rnd
    tab = sentiment_tables()
    emos = enum_variants("mood/types", "Emotion")
    texts = sentiment_corpus(rng, tab)

    def low(b):
        return text_ref.from_utf8_lossy(b)
    none = [[] for _ in CFG_FIELDS]
    cfgs = [none, [["groovy", "Good", "x1"], ["JANKY", "the"], ["Vetted", "good"], ["meeting"], ["idea", "idea"]],
            [["ΣΟΦΟΣ", "İ", "日本"], ["great"], [], ["bad", "ÜBER"], ["٣٤"]],
            [["not", "very", "", "don't", "good-ish"], ["a b", "good,bad"], [" trust"], [], ["o'clock", "c++"]],
            [[], [], ["trust"], ["trust"], ["trust", "naïve"]]]

    def ct(c):
        return [t for x in c for t in [g.i(len(x))] + [g.s(w) for w in x]]
    results, documents = [], []
    for n, b in enumerate(texts):
        s = low(b)
        r = sent_analyze(s, none, tab)
        m.row("analyze", "A", [g.sb(b)], sent_toks(r))
        d = sent_document(s, none, tab)
        m.row("analyze_sentences", "A", [g.sb(b)], doc_toks(d))
        results.append(r)
        documents.append(d)
        if n % 2 == 0 or n < 90:
            c = cfgs[1 + n // 2 % 4]
            r = sent_analyze(s, c, tab)
            m.row("analyze_with_config", "A", [g.sb(b)] + ct(c), sent_toks(r))
            m.row("analyze_sentences_with_config", "A", [g.sb(b)] + ct(c), doc_toks(sent_document(s, c, tab)))
            results.append(r)
    p1 = lit32("0.1")
    xs = list(TIER.specials()) + [p1, -p1, TIER.next_up(p1), TIER.next_down(p1), -TIER.next_up(p1), -TIER.next_down(p1),
                                 R(0.3), R(-0.7)]
    for x in xs:
        m.row("SentimentResult::is_positive", "A", [TIER.tok(x)], [g.b(x > lit32("0.1"))])
        m.row("SentimentResult::is_negative", "A", [TIER.tok(x)], [g.b(x < lit32("-0.1"))])
        m.row("SentimentResult::is_neutral", "A", [TIER.tok(x)], [g.b(rabs(TIER, x) <= lit32("0.1"))])
    for n in range(120):
        es = [[emos[rng.int(0, 5)], xs[rng.int(0, len(xs) - 1)] if rng.unit() < 0.5 else R(rng.uniform(-1, 1))]
              for _ in range(n % 7)]
        dom = sent_dominant(es)
        m.row("SentimentResult::dominant_emotion", "A", [t for e, x in es for t in (g.i(emos.index(e)), TIER.tok(x))],
              [g.NONE if dom is None else g.e("Emotion", dom)])
    rj = []
    for r in results[:70] + results[200:260]:
        t = sent_json(r)
        rj.append(t)
        m.row("SentimentResult::to_json", "A", sent_toks(r), [g.s(t)])
    odd = (INF, NAN, [["Dominance", -0.0], ["Joy", INF], ["Joy", R(0.25)]], ["é\n", "", '"'])
    m.row("SentimentResult::to_json", "A", sent_toks(odd), [g.s(sent_json(odd))])
    e0 = '{"valence":0.5,"confidence":0.25,"emotions":[["Joy",0.5],["Trust",-0.25]],"matched_keywords":["good","é"]}'
    docs = rj[::5] + [e0, e0.replace("0.5,", "7,", 1), e0.replace("0.25,", "1e39,", 1), '[0.5,0.5,[],[]]',
                      e0.replace('["Joy",0.5]', '[{"Joy":null},0.5]'), e0.replace('["Joy",0.5]', '["Joy",0.5,1]'),
                      e0.replace('["Joy",0.5]', '["joy",0.5]'), e0.replace('["Joy",0.5]', '["Joy"]'),
                      e0.replace('["Joy",0.5]', '{"Joy":0.5}'), e0.replace('"good"', "1"), e0.replace("0.5,", "null,", 1),
                      e0.replace('"confidence":0.25,', ""), e0.replace("}", ',"x":{}}'), '[0.5,0.5,[]]', "{}", "[]", "null",
                      "", '{"matched_keywords":[],"emotions":[],"confidence":-0,"valence":1}',
                      '{"valence":0,"confidence":0,"emotions":null,"matched_keywords":[]}',
                      '{"valence":0,"confidence":0,"emotions":[],"matched_keywords":null}']

    def read(fn, d, parse, toks):
        try:
            out = toks(parse(json_doc(d.encode())))
        except JsonRefused:
            out = [g.err("Deserialize")]
        m.row(fn, "A", [g.s(d)], out)
    for d in docs:
        read("SentimentResult::from_json", d, lambda v: json_sentiment_value(v, emos), sent_toks)
    for d in documents[4:40]:
        for s, r in d[1][:2]:
            m.row("SentenceResult::to_json", "A", [g.s(s)] + sent_toks(r), [g.s(sentence_json(s, r))])
    s0 = '{"text":"a b","sentiment":' + e0 + "}"
    for d in [s0, '["t",' + e0 + "]", '{"text":1,"sentiment":' + e0 + "}", '{"text":"t"}', '{"sentiment":' + e0 + "}",
              '{"text":"t","sentiment":null}', '{"text":"t","sentiment":{}}', "{}", "null"]:
        read("SentenceResult::from_json", d, lambda v: json_sentence_value(v, emos),
             lambda x: [g.s(x[0])] + sent_toks(x[1]))
    dj = [document_json(d) for d in documents[:60]]
    for d, t in zip(documents, dj):
        if len(t.encode()) <= 4096:
            m.row("DocumentResult::to_json", "A", doc_toks(d), [g.s(t)])
    for d in [x for x in dj[::4] if len(x.encode()) <= 4096] + [
            '{"aggregate":' + e0 + ',"sentences":[' + s0 + "," + s0 + "]}", "[" + e0 + ",[]]",
            '{"aggregate":' + e0 + ',"sentences":null}', '{"aggregate":' + e0 + "}",
            '{"aggregate":' + e0 + ',"sentences":[1]}', '{"aggregate":{},"sentences":[]}', "{}", "null"]:
        read("DocumentResult::from_json", d, lambda v: json_document_value(v, emos), doc_toks)
    eqs = [e0, e0, e0.replace("0.5,", "0.5000001,", 1), e0.replace("0.5,", "0.50,", 1), e0.replace('"é"', '"e"'),
           e0.replace('"Trust",-0.25', '"Trust",0.25'), e0.replace('"Trust"', '"Interest"'), e0.replace(',"é"', ""),
           e0.replace('["Joy",0.5],', ""), e0.replace("0.5,", "0,", 1), e0.replace("0.5,", "-0,", 1)]
    for a in eqs:
        for b in eqs:
            x, y = (json_sentiment_value(json_doc(q.encode()), emos) for q in (a, b))
            m.row("SentimentResult::eq", "A", [g.s(a), g.s(b)], [g.b(x == y)])
    for a, b in ((s0, s0), (s0, s0.replace("a b", "a")), (s0, s0.replace('"é"', '"e"'))):
        m.row("SentenceResult::eq", "A", [g.s(a), g.s(b)], [g.b(a == b)])
        u, v = ('{"aggregate":' + e0 + ',"sentences":[' + q + "]}" for q in (a, b))
        m.row("DocumentResult::eq", "A", [g.s(u), g.s(v)], [g.b(a == b)])
        m.row("DocumentResult::eq", "A", [g.s(u), g.s('{"aggregate":' + e0 + ',"sentences":[]}')], [g.b(False)])
    for c in cfgs:
        m.row("SentimentConfig::to_json", "A", ct(c), [g.s(cfg_json(c))])
    for d in [cfg_json(c) for c in cfgs] + [
            "{}", '{"extra_positive":["rad"]}', '{"extra_frustration":["A","a"],"x":1}', '[["a"],["b"]]', "[]",
            '[["a"],["b"],["c"],["d"],["e"]]', '[["a"],[],[],[],[],[]]', '{"extra_positive":null}',
            '{"extra_positive":"rad"}', '{"extra_positive":[1]}', '{"extra_trust":["\\u03a3"]}', "null", "", '"x"']:
        read("SentimentConfig::from_json", d, json_cfg_value, ct)
    return m


# ── monitor and ai (M4 part 4) ──

class Mon:
    """SentimentMonitor (monitor.rs:48). `buffer` holds the bytes fed and not yet analyzed, read as `from_utf8_lossy`
    reads them when a sentence is: a char split across two chunks, which no pair of `&str` can hold, is whole again
    (ADR 009 row 15)."""

    def __init__(self, scale, cfg, tab):
        self.buffer, self.results, self.cfg, self.tab = b"", [], cfg, tab
        self.scale = rclamp_or(scale, 0.0, 1.0, 0.0)

    def analyze(self, b, out):
        s = text_ref.trim(text_ref.from_utf8_lossy(b))
        if s:
            out.append(sent_analyze(s, self.cfg, self.tab))
            self.results.append(out[-1])

    def feed(self, chunk):
        """`feed(chunk)` (monitor.rs:91) with `drain_sentences` (:197): each `.`, `!` or `?` of the new text ends a
        sentence, which keeps it, analyzed trimmed unless blank; then a rest past 64 KiB is analyzed whole."""
        scan, start, out = len(self.buffer), 0, []
        self.buffer += chunk
        for i in range(scan, len(self.buffer)):
            if self.buffer[i] in b".!?":
                self.analyze(self.buffer[start:i + 1], out)
                start = i + 1
        self.buffer = self.buffer[start:]
        if len(self.buffer) > 64 * 1024:
            self.analyze(self.buffer, out)
            self.buffer = b""
        return out

    def flush(self):
        """`flush()` (monitor.rs:112)."""
        out = []
        self.analyze(self.buffer, out)
        self.buffer = b""
        return out


def mon_average(vals):
    """`average_valence()` (monitor.rs:154): 0.0 for none, else `sum()` (from -0.0, in order) over the count."""
    if not vals:
        return 0.0
    s = -0.0
    for v in vals:
        s = TIER.rnd(s + v)
    return TIER.rnd(s / TIER.rnd(float(len(vals))))


def mon_summary(vals):
    """`summary()` (monitor.rs:165): (count, positive, negative, the rest, average valence)."""
    p, n = sum(v > lit32("0.1") for v in vals), sum(v < lit32("-0.1") for v in vals)
    return len(vals), p, n, len(vals) - p - n, mon_average(vals)


def mon_apply_at(st, es, scale, now, emos):
    """`apply_to_mood` (monitor.rs:126) with every stimulus at `now`: the scale clamped again (a NaN 0.0), each finite
    intensity times it through stimulate_at."""
    s = rclamp_or(scale, 0.0, 1.0, 0.0)
    for e, x in es:
        if x == x and not math.isinf(x):
            st = es_stimulate_at(st, emos.index(e), TIER.rnd(x * s), now)
    return st


SUM_FIELDS = ["sentence_count", "positive_count", "negative_count", "neutral_count", "average_valence"]


def summary_json(s):
    return "{" + ",".join(f'"{f}":{n}' for f, n in zip(SUM_FIELDS, s[:4])) + ',"average_valence":' \
        + TIER.json_text(s[4]) + "}"


def json_usize(x):
    if not (isinstance(x, tuple) and x[0] == "num" and re.fullmatch(r"(0|[1-9][0-9]*)", x[1])) or int(x[1]) >= U64:
        raise JsonRefused("no usize")
    return int(x[1])


def monitor_json(buf, scale, results, cfg):
    return ('{"buffer":' + json_ref.serde_string(buf) + ',"scale":' + TIER.json_text(scale) + ',"results":['
            + ",".join(sent_json(r) for r in results) + '],"config":' + cfg_json(cfg) + "}")


def json_monitor_value(v, emos):
    b, s, rs_, c = json_struct_value(v, ["buffer", "scale", "results", "config"])
    if not isinstance(b, str) or not isinstance(rs_, list):
        raise JsonRefused("a field of another type")
    return b, json_f32(s), [json_sentiment_value(x, emos) for x in rs_], json_cfg_value(c)


def st_toks(st):
    """A state's first 15 tokens (_par_es_in)."""
    return [TIER.tok(x) for x in st[0] + st[1]] + [T64.tok(st[2]), g.i(st[3][0]), g.i(st[3][1])]


def st_out(st):
    return [TIER.tok(x) for x in st[0]] + [g.i(st[3][0]), g.i(st[3][1])]


def feed_states(rng):
    """States to feed: es_states' with a time that can move on and no cause."""
    return [(a, b, hl, last, []) for a, b, hl, last, _ in es_states(rng, 60) if last[1] < 10 ** 9
            and abs(last[0]) < 10 ** 11]


def cfg_toks(c):
    return [t for x in c for t in [g.i(len(x))] + [g.s(w) for w in x]]


def monitor_rows():
    """tests/golden/monitor.tsv. Class T, a stream's whole history: `SentimentMonitor::stream`, a scale, a config and a
    run of calls (`i:0` a chunk `s:` fed, `i:1` a flush, `i:2` a reset), gives each call's results (`v:`, then each),
    then the pending bytes, read lossily, and the summary; `feed_and_apply_at`, a state, a scale and chunks each at its
    own time, gives the state after each; `flood`, one chunk fed many times, gives the results, what is pending and the
    average. Class A: `new`'s scale, `apply_to_mood_at` over scales and intensities of every kind (a document can hold
    any), the summary over valences of every kind, and the JSON both ways of the monitor and of MonitorSummary."""
    m = tier_module("monitor")
    rng = Rng(SEED + 2400)
    R = TIER.rnd
    tab = sentiment_tables()
    emos = enum_variants("mood/types", "Emotion")
    none = [[] for _ in CFG_FIELDS]
    cfgs = [none, none, [["rad", "Groovy"], ["janky"], ["vetted"], [], ["ΣΟΦΟΣ"]]]
    xs = list(TIER.specials()) + [R(x) for x in (0.5, 0.3, 5.0, -0.2, 0.999)]
    for x in xs:
        m.row("SentimentMonitor::new", "A", [TIER.tok(x)], [TIER.tok(rclamp_or(x, 0.0, 1.0, 0.0))])
    whole = ("I love this! Really? The bugs are terrible... ok. Not a good idea!? Wonderful work. trailing without end",
             "I really love this project! But the bugs are terrible.", "This is great! 日本語。 İstanbul is bad? ΣΑΣ. ",
             "No. Not good! groovy rad... janky.", "...", "", " 　 ", "Great work! Terrible result.",
             "Amazing! Terrible! Whatever.", "not. good", "a.b.c good.bad!", " good . ")
    streams = []
    for s in whole:
        b = s.encode()
        streams.append([(0, b), (1, b"")])
        streams.append([(0, bytes([c])) for c in b] + [(1, b"")])
        words = [w for w in re.split(rb"(?<= )", b) if w]
        streams.append([(0, w) for w in words] + [(1, b"")])
    for n in range(90):
        b = "".join(whole[rng.int(0, len(whole) - 1)] + " " for _ in range(rng.int(1, 3))).encode()
        if n % 5 == 0:
            b = b.replace(b"good", b"g\xffod").replace(b" ", b" \xe3\x81", 1)
        ops, i = [], 0
        while i < len(b):
            k = rng.int(0, 14)
            ops.append((0, b[i:i + k]))
            i += k
            u = rng.unit()
            if u < 0.06:
                ops.append((1, b""))
            elif u < 0.09:
                ops.append((2, b""))
        streams.append(ops + [(1, b"")] * (n % 2))
    full = []
    for n, ops in enumerate(streams):
        cfg, scale = cfgs[n % 3], [R(1.0), R(0.5)][n % 2]
        mon, out = Mon(scale, cfg, tab), []
        for op, b in ops:
            if op == 2:
                mon.buffer, mon.results, new = b"", [], []
            else:
                new = mon.feed(b) if op == 0 else mon.flush()
            out += [g.v(len(new))] + [t for r in new for t in sent_toks(r)]
        s = mon_summary([r[0] for r in mon.results])
        out += [g.s(text_ref.from_utf8_lossy(mon.buffer))] + [g.i(x) for x in s[:4]] + [TIER.tok(s[4])]
        ins = [TIER.tok(scale)] + cfg_toks(cfg) + [t for op, b in ops for t in [g.i(op)] + ([g.sb(b)] if op == 0 else [])]
        m.row("SentimentMonitor::stream", "T", ins, out)
        full.append(mon)
    for unit, times in ((b"great ", 30000), (b"x", 65537), (b"bad word", 8192), (b" ", 70000), (b"trust. not", 400)):
        mon, made = Mon(R(1.0), none, tab), 0
        big = 0
        for _ in range(times):
            made += len(mon.feed(unit))
            big = max(big, len(mon.buffer))
        m.row("SentimentMonitor::flood", "T", [g.sb(unit), g.i(times)],
              [g.i(made), g.i(len(mon.buffer)), g.i(big), TIER.tok(mon_average([r[0] for r in mon.results]))])
    sts = feed_states(rng)
    for n, st in enumerate(sts):
        scale = xs[n % len(xs)] if n % 3 == 0 else R(0.5)
        mon = Mon(scale, none, tab)
        s = (whole[n % len(whole)] + " " + whole[(n + 1) % len(whole)]).encode()
        chunks = [s[i:i + 11] for i in range(0, len(s), 11)]
        now, ins, out, cur = st[3], [], [], st
        for c in chunks:
            now = (now[0] + rng.int(0, 400), rng.int(0, 999_999_999)) if rng.unit() < 0.8 else now
            for r in mon.feed(c):
                cur = mon_apply_at(cur, r[2], mon.scale, now, emos)
            ins += [g.sb(c), g.i(now[0]), g.i(now[1])]
            out += st_out(cur)
        m.row("SentimentMonitor::feed_and_apply_at", "T", st_toks(st) + [TIER.tok(scale)] + ins, out)
    for n in range(160):
        st = sts[n % len(sts)]
        es = [[emos[rng.int(0, 5)], xs[rng.int(0, len(xs) - 1)] if rng.unit() < 0.5 else R(rng.uniform(-1, 1))]
              for _ in range(n % 6)]
        scale = xs[(n * 3) % len(xs)]
        now = (st[3][0] + rng.int(0, 1000), rng.int(0, 999_999_999))
        m.row("SentimentMonitor::apply_to_mood_at", "A", st_toks(st) + [TIER.tok(scale), g.i(now[0]), g.i(now[1])]
              + sent_toks((0.0, 0.0, es, [])), st_out(mon_apply_at(st, es, scale, now, emos)))
    for n in range(80):
        vals = [xs[rng.int(0, len(xs) - 1)] if rng.unit() < 0.4 else R(rng.uniform(-1, 1)) for _ in range(n % 9)]
        s = mon_summary(vals)
        m.row("SentimentMonitor::summary", "A", [TIER.tok(v) for v in vals], [g.i(x) for x in s[:4]] + [TIER.tok(s[4])])
    docs = []
    for mon in full[::4] + full[-12:]:
        d = monitor_json(text_ref.from_utf8_lossy(mon.buffer), mon.scale, mon.results, mon.cfg)
        if len(d.encode()) <= 4096:
            docs.append(d)
            m.row("SentimentMonitor::to_json", "A", [g.s(text_ref.from_utf8_lossy(mon.buffer)), TIER.tok(mon.scale)]
                  + cfg_toks(mon.cfg) + [g.i(len(mon.results))] + [t for r in mon.results for t in sent_toks(r)], [g.s(d)])
    e0 = '{"valence":0.5,"confidence":0.25,"emotions":[["Joy",0.5]],"matched_keywords":["good"]}'
    m0 = '{"buffer":"a b","scale":5.0,"results":[' + e0 + '],"config":{"extra_trust":["T"]}}'
    docs += [m0, m0.replace("5.0", "1e39"), m0.replace('{"extra_trust":["T"]}', "{}"), m0.replace('"a b"', "null"),
             m0.replace("5.0", "null"), m0.replace("[" + e0 + "]", "null"), m0.replace("[" + e0 + "]", "[{}]"),
             m0.replace(',"config":{"extra_trust":["T"]}', ""), m0.replace('{"extra_trust":["T"]}', "null"),
             m0.replace('{"extra_trust":["T"]}', "[[],[],[]]"), '["b",0.5,[],{}]', '["b",0.5,[]]', "{}", "[]", "null", ""]

    def read(fn, d, parse, toks):
        try:
            out = toks(parse(json_doc(d.encode())))
        except JsonRefused:
            out = [g.err("Deserialize")]
        m.row(fn, "A", [g.s(d)], out)
    for d in docs:
        read("SentimentMonitor::from_json", d, lambda v: json_monitor_value(v, emos),
             lambda x: [g.s(x[0]), TIER.tok(x[1])] + cfg_toks(x[3]) + [g.v(len(x[2]))]
             + [t for r in x[2] for t in sent_toks(r)])
    sums = [(3, 1, 1, 1, R(0.25)), (0, 0, 0, 0, 0.0), (U64 - 1, 1 << 63, 5, 0, R(-0.3)), (1, 2, 3, 4, NAN)]
    for s in sums:
        m.row("MonitorSummary::to_json", "A", [g.i(word(x)) for x in s[:4]] + [TIER.tok(s[4])], [g.s(summary_json(s))])
    s0 = summary_json(sums[0])
    for d in [summary_json(s) for s in sums[:3]] + [
            s0.replace("3", "-1", 1), s0.replace("3", "3.0", 1), s0.replace("3", "18446744073709551616", 1),
            s0.replace("0.25", "null"), s0.replace('"negative_count":1,', ""), "[1,2,3,4,0.5]", "[1,2,3,4]", "{}", "null"]:
        read("MonitorSummary::from_json", d, lambda v: [f(x) for f, x in zip([json_usize] * 4 + [json_f32],
                                                                             json_struct_value(v, SUM_FIELDS))],
             lambda x: [g.i(word(y)) for y in x[:4]] + [TIER.tok(x[4])])
    return m


AI_FIELDS = ["hoosh_endpoint", "inject_mood", "sentiment_feedback"]
META_FIELDS = ["name", "description", "active_traits", "mood_state", "group_averages"]


def ai_system_prompt(levels, content, mood, spirit, tabs):
    """`compose_system_prompt` (ai.rs:64): the identity prompt; `\n` and the personality prompt unless it is empty; `\n`
    and the mood prompt for a mood; `\n## Spirit\n\n`, the text and `\n` for a spirit that is not empty."""
    kinds, lvs, behs, sd = tabs
    out = arche_identity_prompt(content)
    ins = [behs[(k, lvs[v])] for k, v in zip(kinds, levels) if lvs[v] != "Balanced"]
    if ins:
        out += "\n## Personality\n\n" + "".join(f"- {b}\n" for b in ins)
    if mood is not None:
        s = es_classify(mood)
        out += "\n## Current Mood: " + sd[s] + "\n\n" + TONE_GUIDES[s] + "\n"
    if spirit:
        out += "\n## Spirit\n\n" + spirit + "\n"
    return out


def meta_json(x):
    n, d, ts, ms, gs = x
    return ('{"name":' + json_ref.serde_string(n) + ',"description":' + json_opt(d, json_ref.serde_string)
            + ',"active_traits":[' + ",".join(f"[{json_ref.serde_string(a)},{json_ref.serde_string(b)}]" for a, b in ts)
            + '],"mood_state":' + json_opt(ms, json_ref.serde_string) + ',"group_averages":['
            + ",".join(f"[{json_ref.serde_string(a)}," + TIER.json_text(v) + "]" for a, v in gs) + "]}")


def json_meta_value(v):
    n, d, ts, ms, gs = json_option_struct(v, META_FIELDS, ["description", "mood_state"])
    if not isinstance(n, str) or not all(x is None or isinstance(x, str) for x in (d, ms)):
        raise JsonRefused("a text that is no string")
    for x in (ts, gs):
        if not isinstance(x, list) or not all(isinstance(y, list) and len(y) == 2 and isinstance(y[0], str) for y in x):
            raise JsonRefused("no list of pairs")
    if not all(isinstance(b, str) for _, b in ts):
        raise JsonRefused("a level that is no string")
    return n, d, [tuple(x) for x in ts], ms, [(a, json_f32(b)) for a, b in gs]


def meta_toks(x):
    n, d, ts, ms, gs = x
    o = [g.NONE if d is None else g.s(d)]
    return ([g.s(n)] + o + [g.v(len(ts))] + [t for a, b in ts for t in (g.s(a), g.s(b))]
            + [g.NONE if ms is None else g.s(ms), g.v(len(gs))] + [t for a, v in gs for t in (g.s(a), TIER.tok(v))])


def ai_rows():
    """tests/golden/ai.tsv, class A: AiConfig's default and JSON; InteractionOutcome's JSON and `==`;
    `compose_system_prompt` with every part present or not, every byte; `apply_sentiment_feedback` and
    `feedback_from_outcome` at a given time; `build_personality_metadata` and its JSON both ways. A profile's tokens:
    its name `s:`, its 15 levels `i:`; a state's: _par_es_in's 15; a mood that may be absent: its six dimensions, or
    one `n:`."""
    m = tier_module("ai")
    rng = Rng(SEED + 2500)
    R = TIER.rnd
    tab = sentiment_tables()
    emos = enum_variants("mood/types", "Emotion")
    kinds, lvs = enum_variants("traits/kind", "TraitKind"), enum_variants("traits/kind", "TraitLevel")
    groups = enum_variants("traits/kind", "TraitGroup")
    behs = {(k, lv): t for k, lv, t in rs.trait_descriptions()["trait_behavior"]}
    sd = display_table("mood/types", "MoodState")
    kd, ld, gd = (display_table("traits/kind", x) for x in ("TraitKind", "TraitLevel", "TraitGroup"))
    outcomes = enum_variants("ai", "InteractionOutcome")
    for i, v in enumerate(outcomes):
        m.row("InteractionOutcome::to_json", "A", [g.i(i)], [g.s(f'"{v}"')])
        for j in range(len(outcomes)):
            m.row("InteractionOutcome::eq", "A", [g.i(i), g.i(j)], [g.b(i == j)])
    for d in unit_docs(outcomes):
        try:
            out = [g.e("InteractionOutcome", outcomes[json_unit(json_doc(d), outcomes)])]
        except JsonRefused:
            out = [g.NONE]
        m.row("InteractionOutcome::from_json", "A", [g.sb(d)], out)

    def cj(c):
        return ('{"hoosh_endpoint":' + json_ref.serde_string(c[0]) + ',"inject_mood":' + str(c[1]).lower()
                + ',"sentiment_feedback":' + str(c[2]).lower() + "}")
    m.row("AiConfig::default", "A", [], [g.s("http://localhost:8088"), g.b(True), g.b(True)])
    cs = [("http://localhost:8088", True, True), ("", False, True), ("é\"\n", True, False)]
    for c in cs:
        m.row("AiConfig::to_json", "A", [g.s(c[0]), g.i(int(c[1])), g.i(int(c[2]))], [g.s(cj(c))])
    for d in [cj(c) for c in cs] + ['["x",false,true]', '["x",false]', '{"hoosh_endpoint":"x","inject_mood":true}',
                                    '{"hoosh_endpoint":1,"inject_mood":true,"sentiment_feedback":true}',
                                    '{"hoosh_endpoint":"x","inject_mood":1,"sentiment_feedback":true}',
                                    '{"x":0,"sentiment_feedback":false,"inject_mood":true,"hoosh_endpoint":"y"}', "{}", "null"]:
        try:
            a, b, c = json_struct_value(json_doc(d.encode()), AI_FIELDS)
            if not isinstance(a, str) or not isinstance(b, bool) or not isinstance(c, bool):
                raise JsonRefused("a field of another type")
            out = [g.s(a), g.b(b), g.b(c)]
        except JsonRefused:
            out = [g.err("Deserialize")]
        m.row("AiConfig::from_json", "A", [g.s(d)], out)

    profs = [[2] * 15, [0] * 15, [4] * 15] + [p["levels"] for p in preset_defs()]
    profs += [[rng.int(0, 4) if rng.unit() < 0.5 else 2 for _ in range(15)] for _ in range(30)]
    conts = [[None] * 5, [b"You are a helpful test bot.", None, None, None, None], [b"s", b"", b"\xff", "é".encode(), b"h"]]
    spirits = [None, b"", b"I am driven by curiosity and a love of learning.", b" ", b"x\xffy", "é\n".encode()]
    moods = [None, [0.0] * 6] + mood_vectors(rng, 30)
    for n in range(120):
        lv, c, mv, sp = profs[n % len(profs)], conts[n % 3], moods[(n * 3) % len(moods)], spirits[(n // 2) % 6]
        out = ai_system_prompt(lv, [None if x is None else text_ref.from_utf8_lossy(x) for x in c], mv,
                               None if sp is None else text_ref.from_utf8_lossy(sp), (kinds, lvs, behs, sd))
        if len(out.encode()) > 4096:
            raise SystemExit("gen: a system prompt row outgrows the harness's buffer")
        m.row("compose_system_prompt", "A", [g.s("p")] + [g.i(x) for x in lv] + [g.NONE if x is None else g.sb(x) for x in c]
              + [g.NONE if sp is None else g.sb(sp)] + ([g.NONE] if mv is None else [TIER.tok(x) for x in mv]), [g.s(out)])
    sts = feed_states(rng)
    texts = [x for x in sentiment_corpus(Rng(SEED + 2501), tab)[:90]]
    xs = list(TIER.specials()) + [R(x) for x in (0.5, 0.3, 5.0, -0.2)]
    for n, b in enumerate(texts):
        st = sts[n % len(sts)]
        scale = xs[n % len(xs)] if n % 2 else R(1.0)
        now = (st[3][0] + rng.int(0, 1000), rng.int(0, 999_999_999))
        r = sent_analyze(text_ref.from_utf8_lossy(b), [[] for _ in CFG_FIELDS], tab)
        s, cur = rclamp_or(scale, 0.0, 1.0, 0.0), st
        for e, x in r[2]:
            cur = es_stimulate_at(cur, emos.index(e), R(x * s), now)
        m.row("apply_sentiment_feedback_at", "A", st_toks(st) + [TIER.tok(scale), g.i(now[0]), g.i(now[1]), g.sb(b)],
              sent_toks(r) + st_out(cur))
    for n, st in enumerate(sts):
        for i, v in enumerate(outcomes):
            now = (st[3][0] + rng.int(0, 1000), rng.int(0, 999_999_999))
            cur = st
            if v != "Neutral":
                cur = es_apply_trigger_at(st, [(emos.index(e), lit32(x)) for e, x in TRIGGER_PRESETS[v.lower()]], now)
            m.row("feedback_from_outcome_at", "A", st_toks(st) + [g.i(i), g.i(now[0]), g.i(now[1])], st_out(cur))
    gidx = {gr: [kinds.index(k) for k in TRAIT_GROUP_TRAITS[gr]] for gr in groups}
    metas = []
    for n, lv in enumerate(profs):
        nm = [b"TestBot", b"", b"a\xffb", "é".encode()][n % 4]
        de = [None, b"", b"a bot", b"\xff"][(n // 2) % 4]
        mv = moods[(n * 5) % len(moods)] if n % 3 else None
        x = (text_ref.from_utf8_lossy(nm), None if de is None else text_ref.from_utf8_lossy(de),
             [(kd[k], ld[lvs[v]]) for k, v in zip(kinds, lv) if lvs[v] != "Balanced"],
             None if mv is None else sd[es_classify(mv)], [(gd[gr], profile_group_average(lv, gidx[gr])) for gr in groups])
        metas.append(x)
        ins = [g.sb(nm)] + [g.i(v) for v in lv] + [g.NONE if de is None else g.sb(de)]
        ins += [g.NONE] if mv is None else [TIER.tok(y) for y in mv]
        m.row("build_personality_metadata", "A", ins, meta_toks(x))
        m.row("PersonalityMetadata::to_json", "A", ins, [g.s(meta_json(x))])
    j0 = ('{"name":"n","description":"d","active_traits":[["humor","high"]],"mood_state":"calm",'
          '"group_averages":[["social",0.5],["x",1e39]]}')
    for d in [meta_json(x) for x in metas[::3]] + [
            j0, j0.replace('"description":"d",', ""), j0.replace('"mood_state":"calm",', ""), j0.replace('"calm"', "null"),
            j0.replace('"d"', "1"), j0.replace('"n"', "null"), j0.replace('["humor","high"]', '["humor"]'),
            j0.replace('["humor","high"]', '["humor",1]'), j0.replace('["humor","high"]', '["a","b","c"]'),
            j0.replace('["social",0.5]', '["social","0.5"]'), j0.replace('["social",0.5]', '[1,0.5]'),
            j0.replace('[["humor","high"]]', "null"), j0.replace('"active_traits":[["humor","high"]],', ""),
            '["n",null,[],null,[]]', '["n",null,[],null]', "{}", "null"]:
        try:
            out = meta_toks(json_meta_value(json_doc(d.encode())))
        except JsonRefused:
            out = [g.err("Deserialize")]
        m.row("PersonalityMetadata::from_json", "A", [g.s(d)], out)
    return m


# ── relationship (M5 part 1) ──

# The Displays of RelationshipType (relationship.rs:24-37) and AppraisedEmotion (appraisal.rs:102-120), hand-written
# impls, transcribed: the variant's name in lower case, but for TradePartner's.
def lower_display(names, **other):
    return {v: other.get(v, v.lower()) for v in names}


RELATIONSHIP_TYPES = ("Neutral", "Ally", "Rival", "Mentor", "Student", "TradePartner", "Family")
APPRAISED_EMOTIONS = ("Joy", "Distress", "Hope", "Fear", "Relief", "Disappointment", "Pride", "Shame", "Admiration",
                      "Reproach", "Gratitude", "Anger")


def transcribed_variants(module, name, want):
    """The spec's variants of enum `name`, after proving they are the transcription's, in order."""
    got = enum_variants(module, name)
    if tuple(got) != want:
        raise SystemExit(f"gen: {module}: {name}'s variants are not the transcribed ones")
    return got


REL_FIELDS = ["source", "target", "rel_type", "affinity", "trust", "interaction_count", "decay_rate"]
U32_MAX = (1 << 32) - 1


def rel_new(src, tgt):
    """`Relationship::new` (relationship.rs:61): [source, target, rel_type, affinity, trust, interaction_count,
    decay_rate], the texts str and the type an index."""
    return [src, tgt, 0, 0.0, 0.5, 0, lit32("0.01")]


def rel_interact(r, da, dt):
    """`interact(da, dt)` (relationship.rs:78): each finite delta added and the sum clamped, a NaN sum the middle; the
    count saturates at u32::MAX."""
    R = TIER.rnd
    r = list(r)
    if math.isfinite(da):
        r[3] = rclamp_or(R(r[3] + da), -1.0, 1.0, 0.0)
    if math.isfinite(dt):
        r[4] = rclamp_or(R(r[4] + dt), 0.0, 1.0, 0.5)
    r[5] = min(r[5] + 1, U32_MAX)
    return r


def rel_decay(r):
    """`decay()` (relationship.rs:90): the rate clamped, a NaN 0.0; nothing at 0.0; else each `x += (rest - x) * r`."""
    R = TIER.rnd
    k = rclamp_or(r[6], 0.0, 1.0, 0.0)
    if k <= 0.0:
        return r
    r = list(r)
    r[3] = R(r[3] + R(R(0.0 - r[3]) * k))
    r[4] = R(r[4] + R(R(0.5 - r[4]) * k))
    return r


def graph_find(rs_, s, t):
    """The index of the first s → t, or None (`iter().find`, relationship.rs:142)."""
    return next((k for k, r in enumerate(rs_) if r[0] == s and r[1] == t), None)


def graph_mean(rs_, s, f, none):
    """`average_affinity` / `average_trust` (relationship.rs:224, :239): the sum from 0.0 in order over the count."""
    R = TIER.rnd
    total, n = 0.0, 0
    for r in rs_:
        if r[0] == s:
            total, n = R(total + r[f]), n + 1
    return none if n == 0 else R(total / R(float(n)))


def graph_pair(rs_, a, b):
    """(`reciprocity(a, b)`, `trust_asymmetry(a, b)`) (relationship.rs:280, :312), each None with a side missing."""
    R = TIER.rnd
    i, j = graph_find(rs_, a, b), graph_find(rs_, b, a)
    if i is None or j is None:
        return None, None
    x, y = rs_[i], rs_[j]
    da, dt = abs(R(x[3] - y[3])), abs(R(x[4] - y[4]))
    return rclamp_or(R(1.0 - R(R(da + dt) / 3.0)), 0.0, 1.0, 0.0), R(x[4] - y[4])


def rel_json(r, types):
    f = [TIER.json_text(x) for x in (r[3], r[4], r[6])]
    return ('{"source":' + json_ref.serde_string(r[0]) + ',"target":' + json_ref.serde_string(r[1]) + ',"rel_type":"'
            + types[r[2]] + f'","affinity":{f[0]},"trust":{f[1]},"interaction_count":{r[5]},"decay_rate":{f[2]}}}')


def graph_json(rs_, types):
    return '{"relationships":[' + ",".join(rel_json(r, types) for r in rs_) + "]}"


def json_rel_value(v, types):
    s, t, k, a, b, n, r = json_struct_value(v, REL_FIELDS)
    if not isinstance(s, str) or not isinstance(t, str):
        raise JsonRefused("a text that is no string")
    n = json_usize(n)
    if n > U32_MAX:
        raise JsonRefused("past a u32")
    return [s, t, json_unit(k, types), json_f32(a), json_f32(b), n, json_f32(r)]


def json_graph_value(v, types):
    rs_, = json_struct_value(v, ["relationships"])
    if not isinstance(rs_, list):
        raise JsonRefused("relationships that are no array")
    return [json_rel_value(x, types) for x in rs_]


def rel_toks(r):
    return [g.s(r[0]), g.s(r[1]), g.i(r[2]), TIER.tok(r[3]), TIER.tok(r[4]), g.i(r[5]), TIER.tok(r[6])]


def edge32(*lits):
    """Each f32 literal, its neighbours and its negation's: a comparison's two sides."""
    out = []
    for s in lits:
        x = lit32(s)
        out += [x, TIER.next_up(x), TIER.next_down(x), -x, TIER.next_up(-x), TIER.next_down(-x)]
    return out


def relationship_rows():
    """tests/golden/relationship.tsv. A relationship's tokens: its texts `s:`, its type `i:`, affinity and trust, its
    count `i:`, its decay rate. Class T: `interact` and `decay` runs, the state after each call; `decay_session`, P6-11's
    run (the values after `i:` ticks and the last tick that changed one); `RelationshipGraph::session`, a run of calls
    (`i:0` record_interaction, `i:1` upsert, `i:2` remove, `i:3` decay_all, `i:4` a graph read from a document, which can
    hold one pair twice), gives each remove's answer and then the graph. Class B: `queries`, every reader of a graph read
    from a document, for a pair of names. Class A: the type, `new`, the signs and the JSON both ways."""
    m = tier_module("relationship")
    rng = Rng(SEED + 2600)
    R = TIER.rnd
    types = transcribed_variants("relationship", "RelationshipType", RELATIONSHIP_TYPES)
    disp = lower_display(types, TradePartner="trade_partner")
    for i, v in enumerate(types):
        m.row("RelationshipType::to_string", "A", [g.i(i)], [g.s(disp[v])])
        m.row("RelationshipType::to_json", "A", [g.i(i)], [g.s(f'"{v}"')])
        for j in range(len(types)):
            m.row("RelationshipType::eq", "A", [g.i(i), g.i(j)], [g.b(i == j)])
    for d in unit_docs(types):
        try:
            out = [g.e("RelationshipType", types[json_unit(json_doc(d), types)])]
        except JsonRefused:
            out = [g.NONE]
        m.row("RelationshipType::from_json", "A", [g.sb(d)], out)
    lossy = text_ref.from_utf8_lossy
    names = [b"a", b"b", b"c", b"alice", b"", "é".encode(), b"\xff", "\ufffd".encode(), b"a much longer entity name, 37b"]
    for a in names:
        for b in names[:5] + names[6:7]:
            m.row("Relationship::new", "A", [g.sb(a), g.sb(b)], rel_toks(rel_new(lossy(a), lossy(b))))

    sp = list(TIER.specials())
    xs = sp + edge32("0.1", "0.5", "1.0", "0.01") + [R(x) for x in (0.3, -0.3, 5.0, -5.0)]

    def some(lo, hi):
        return xs[rng.int(0, len(xs) - 1)] if rng.unit() < 0.3 else R(rng.uniform(lo, hi))
    for n in range(160):
        wild = n % 4 == 0
        r = rel_new("a", "b")
        r[3], r[4] = (some(-1, 1), some(0, 1)) if wild else (R(rng.uniform(-1, 1)), R(rng.uniform(0, 1)))
        r[5] = [0, 7, U32_MAX - 2, U32_MAX][rng.int(0, 3)]
        ins, out = [TIER.tok(r[3]), TIER.tok(r[4]), g.i(r[5])], []
        for _ in range(rng.int(1, 12)):
            da, dt = some(-0.5, 0.5), some(-0.3, 0.3)
            r = rel_interact(r, da, dt)
            ins += [TIER.tok(da), TIER.tok(dt)]
            out += [TIER.tok(r[3]), TIER.tok(r[4]), g.i(r[5])]
        m.row("Relationship::interact", "T", ins, out)
    rates = xs + [R(rng.uniform(0, 1)) for _ in range(60)]
    for n, rate in enumerate(rates):
        r = rel_new("a", "b")
        r[3], r[4], r[6] = (some(-1, 1), some(0, 1), rate) if n % 2 else (lit32("0.8"), lit32("0.9"), rate)
        ins, out = [TIER.tok(r[3]), TIER.tok(r[4]), TIER.tok(rate), g.i(16)], []
        for _ in range(16):
            r = rel_decay(r)
            out += [TIER.tok(r[3]), TIER.tok(r[4])]
        m.row("Relationship::decay", "T", ins, out)
    for a, b, rate, ticks in (("0.8", "0.9", "0.01", 12_000), ("-1.0", "0.0", "0.01", 12_000), ("1.0", "1.0", "0.001", 12_000),
                              ("0.5", "0.1", "0.3", 600), ("0.8", "0.9", "1.0", 3)):
        r = rel_new("a", "b")
        r[3], r[4], r[6] = lit32(a), lit32(b), lit32(rate)
        start, last = list(r), 0
        for k in range(ticks):
            q = rel_decay(r)
            if (TIER.bits(q[3]), TIER.bits(q[4])) != (TIER.bits(r[3]), TIER.bits(r[4])):
                last = k + 1
            r = q
        m.row("Relationship::decay_session", "T", [TIER.tok(start[3]), TIER.tok(start[4]), TIER.tok(start[6]), g.i(ticks)],
              [TIER.tok(r[3]), TIER.tok(r[4]), g.i(last)], "P6-11's session on the library")
    for x in xs:
        m.row("Relationship::is_positive", "A", [TIER.tok(x)], [g.b(x > lit32("0.1"))])
        m.row("Relationship::is_negative", "A", [TIER.tok(x)], [g.b(x < lit32("-0.1"))])

    def draw(s, t, wild):
        r = rel_new(s, t)
        r[2] = rng.int(0, len(types) - 1)
        r[3], r[4], r[6] = R(rng.uniform(-1, 1)), R(rng.uniform(0, 1)), R(rng.uniform(0, 0.3))
        r[5] = rng.int(0, 1000)
        if wild:
            fin = [x for x in xs if math.isfinite(x)]
            r[3 + rng.int(0, 1)] = fin[rng.int(0, len(fin) - 1)]
            r[6] = fin[rng.int(0, len(fin) - 1)]
        return r
    few = [names[0], names[1], names[2], names[4], names[5], names[6], names[7]]

    def document(n, wild):
        return [draw(lossy(few[rng.int(0, 6)]), lossy(few[rng.int(0, 6)]), wild and rng.unit() < 0.5) for _ in range(n)]
    graphs = []
    for n in range(140):
        rs_, ins, out = [], [], []
        pool = few[:3] if n % 2 else few
        for _ in range(rng.int(1, 24)):
            u = rng.unit()
            s, t = pool[rng.int(0, len(pool) - 1)], pool[rng.int(0, len(pool) - 1)]
            a, b = lossy(s), lossy(t)
            k = graph_find(rs_, a, b)
            if u < 0.5:
                da, dt = some(-0.5, 0.5), some(-0.3, 0.3)
                ins += [g.i(0), g.sb(s), g.sb(t), TIER.tok(da), TIER.tok(dt)]
                if k is None:
                    rs_.append(rel_interact(rel_new(a, b), da, dt))
                else:
                    rs_[k] = rel_interact(rs_[k], da, dt)
            elif u < 0.7:
                r = draw(a, b, n % 5 == 0)
                ins += [g.i(1), g.sb(s), g.sb(t)] + rel_toks(r)[2:]
                if k is None:
                    rs_.append(r)
                else:
                    rs_[k] = r
            elif u < 0.85:
                ins += [g.i(2), g.sb(s), g.sb(t)]
                left = [r for r in rs_ if not (r[0] == a and r[1] == b)]
                out.append(g.b(len(left) < len(rs_)))
                rs_ = left
            elif u < 0.95:
                ins.append(g.i(3))
                rs_ = [rel_decay(r) for r in rs_]
            else:
                rs_ = document(rng.int(0, 6), False)
                ins += [g.i(4), g.s(graph_json(rs_, types))]
        m.row("RelationshipGraph::session", "T", ins, out + [g.v(len(rs_))] + [x for r in rs_ for x in rel_toks(r)])
        graphs.append(rs_)

    def opt(x):
        return g.NONE if x is None else TIER.tok(x)
    docs = [graph_json(document(n % 13, n % 2 == 0), types) for n in range(80)]
    docs.append('{"relationships":[' + ",".join(
        f'{{"source":"{s}","target":"{t}","rel_type":"Ally","affinity":{a},"trust":{b},"interaction_count":1,"decay_rate":0}}'
        for s, t, a, b in (("a", "b", "1e39", "0.5"), ("a", "c", "-1e39", "1e39"), ("b", "a", "1e39", "-1e39"),
                           ("c", "a", "0.1", "1e39"))) + "]}")
    for d in docs:
        rs_ = json_graph_value(json_doc(d.encode()), types)
        for _ in range(5):
            s, t = few[rng.int(0, 6)], few[rng.int(0, 6)]
            if rs_ and rng.unit() < 0.7:
                r = rs_[rng.int(0, len(rs_) - 1)]
                s, t = r[0].encode(), r[1].encode()
            a, b = lossy(s), lossy(t)
            mine = [k for k, r in enumerate(rs_) if r[0] == a]
            ally = [k for k in mine if rs_[k][3] > lit32("0.1")]
            foe = [k for k in mine if rs_[k][3] < lit32("-0.1")]
            k = graph_find(rs_, a, b)
            out = [g.NONE if k is None else g.i(k)]
            for lst in (mine, ally, foe):
                out += [g.v(len(lst))] + [g.i(x) for x in lst]
            back = sum(graph_find(rs_, rs_[x][1], a) is not None for x in mine)
            out += [TIER.tok(graph_mean(rs_, a, 3, 0.0)), TIER.tok(graph_mean(rs_, a, 4, 0.5)),
                    TIER.tok(R(R(float(back)) / R(float(len(mine)))) if mine else 0.0)]
            m.row("RelationshipGraph::queries", "B", [g.s(d), g.sb(s), g.sb(t)], out + [opt(x) for x in graph_pair(rs_, a, b)])
    for rs_ in graphs[::3] + [[]]:
        d = graph_json(rs_, types)
        if len(d.encode()) <= 4096:
            docs.append(d)
    for n, x in enumerate(xs):
        r = draw(lossy(names[n % 9]), 'q"\n', False)
        r[3 + n % 2], r[6] = x, xs[(n * 5) % len(xs)]
        r[5] = [0, U32_MAX, 12][n % 3]
        d = rel_json(r, types)
        m.row("Relationship::to_json", "A", rel_toks(r), [g.s(d)])
        docs.append('{"relationships":[' + d + "]}")
    r0 = '{"source":"a","target":"b","rel_type":"Ally","affinity":0.5,"trust":0.25,"interaction_count":3,"decay_rate":0.01}'
    rdocs = [r0, r0.replace("0.5", "1e39"), r0.replace("0.5", "null"), r0.replace('"a"', "1"), r0.replace('"b"', "null"),
             r0.replace('"Ally"', '"ally"'), r0.replace('"Ally"', '{"Family":null}'), r0.replace("3,", "-1,"),
             r0.replace("3,", "4294967295,"), r0.replace("3,", "4294967296,"), r0.replace("3,", "3.0,"),
             r0.replace('"trust":0.25,', ""), r0.replace("{", '{"x":[],', 1), r0.replace("{", '{"trust":1,', 1),
             '["a","b","Family",1,2,3,4]', '["a","b","Family",1,2,3]', "{}", "[]", "null", ""]
    for d in rdocs:
        for fn, doc, get in (("Relationship::from_json", d, lambda v: rel_toks(json_rel_value(v, types))),
                             ("RelationshipGraph::from_json", '{"relationships":[' + r0 + "," + d + "]}", None)):
            if get is None:
                docs.append(doc)
                continue
            try:
                out = get(json_doc(doc.encode()))
            except JsonRefused:
                out = [g.err("Deserialize")]
            m.row(fn, "A", [g.s(doc)], out)
    docs += ["[[]]", "[[" + r0 + "]]", "[]", "{}", '{"relationships":null}', '{"relationships":{}}', "null", ""]
    for d in docs:
        try:
            rs_ = json_graph_value(json_doc(d.encode()), types)
            out = [g.s(graph_json(rs_, types)), g.v(len(rs_))] + [x for r in rs_ for x in rel_toks(r)]
        except JsonRefused:
            out = [g.err("Deserialize")]
        m.row("RelationshipGraph::from_json", "A", [g.s(d)], out, "the graph, and its own text again")
    return m


# ── appraisal (M5 part 1) ──

APP_FIELDS = ["event", "desirability", "praiseworthiness", "likelihood", "causal_agent", "is_self"]


def occ_appraise(d, p, l, agent, by_self, affinity):
    """`appraise(&a, affinity)` (appraisal.rs:147): ([(AppraisedEmotion's name, intensity)], the six deltas), each f32
    operation one rounding in the source's order."""
    R, L = TIER.rnd, lit32
    d, p = rclamp_or(d, -1.0, 1.0, 0.0), rclamp_or(p, -1.0, 1.0, 0.0)
    l = rclamp_or(l, 0.0, 1.0, 0.0)
    aff = rclamp_or(0.0 if affinity is None else affinity, -1.0, 1.0, 0.0)
    es, dl = [], dict.fromkeys(MOOD_FIELDS, 0.0)

    def add(f, x):
        dl[f] = R(dl[f] + x)

    def sub(f, x):
        dl[f] = R(dl[f] - x)
    good, bad = d > L("0.1"), d < L("-0.1")
    if l >= L("0.7"):
        if good:
            es.append(("Joy", d))
            add("joy", R(d * L("0.6")))
            add("arousal", R(d * L("0.2")))
        elif bad:
            es.append(("Distress", abs(d)))
            add("joy", R(d * L("0.6")))
            add("arousal", R(abs(d) * L("0.2")))
            add("frustration", R(abs(d) * L("0.3")))
    if l < L("0.7") and l > 0.0:
        if good:
            es.append(("Hope", R(d * l)))
            add("interest", R(R(d * l) * L("0.4")))
            add("arousal", R(l * L("0.2")))
        elif bad:
            es.append(("Fear", R(abs(d) * l)))
            sub("trust", R(R(abs(d) * l) * L("0.3")))
            add("arousal", R(l * L("0.3")))
            sub("dominance", R(R(abs(d) * l) * L("0.2")))
    if abs(p) > L("0.1"):
        q = abs(p)
        if by_self:
            es.append(("Pride" if p > 0.0 else "Shame", q))
            f = add if p > 0.0 else sub
            f("dominance", R(q * L("0.4")))
            f("joy", R(q * L("0.2")))
        elif p > 0.0:
            es.append(("Admiration", p))
            add("trust", R(p * L("0.3")))
        else:
            es.append(("Reproach", q))
            sub("trust", R(q * L("0.3")))
            add("frustration", R(q * L("0.2")))
    if good and not by_self and agent:
        x = R(R(d * rclamp(R(1.0 + aff), 0.0, 2.0)) * 0.5)
        es.append(("Gratitude", x))
        add("trust", R(x * L("0.3")))
    if bad and not by_self and agent:
        x = R(R(abs(d) * rclamp(R(1.0 - aff), 0.0, 2.0)) * 0.5)
        es.append(("Anger", x))
        add("frustration", R(x * L("0.4")))
        add("dominance", R(x * L("0.2")))
    out = [dl[f] for f in MOOD_FIELDS]
    for e in range(6):
        out = mood_set(out, e, rclamp(out[e], -1.0, 1.0))
    return es, out


def app_json(a):
    f = [TIER.json_text(x) for x in a[1:4]]
    return ('{"event":' + json_ref.serde_string(a[0]) + f',"desirability":{f[0]},"praiseworthiness":{f[1]},"likelihood":'
            + f'{f[2]},"causal_agent":' + json_opt(a[4], json_ref.serde_string) + ',"is_self":' + str(a[5]).lower() + "}")


def app_result_json(es, dl):
    return ('{"emotions":[' + ",".join(f'["{e}",' + TIER.json_text(x) + "]" for e, x in es)
            + '],"mood_delta":' + mood_json(dl) + "}")


def json_app_value(v):
    e, d, p, l, c, s = json_option_struct(v, APP_FIELDS, ["causal_agent"])
    if not isinstance(e, str) or not (c is None or isinstance(c, str)) or not isinstance(s, bool):
        raise JsonRefused("a field of another type")
    return [e, json_f32(d), json_f32(p), json_f32(l), c, s]


def json_app_result_value(v, names):
    es, dl = json_struct_value(v, ["emotions", "mood_delta"])
    if not isinstance(es, list) or not all(isinstance(x, list) and len(x) == 2 for x in es):
        raise JsonRefused("emotions that are no pairs")
    return [(names[json_unit(a, names)], json_f32(b)) for a, b in es], json_mood_value(dl)


def appraisal_rows():
    """tests/golden/appraisal.tsv. Class B: `appraise` over each threshold with its neighbours, every special and seeded
    draws (a public field or a document can hold any value), each side of `is_self`, an agent or none, an affinity or
    `n:`; the emotions as (`i:` AppraisedEmotion, intensity) pairs, then the six deltas. Class A: the enum; the builders,
    each step given or `n:`; `apply_appraisal_at`; the JSON of Appraisal and AppraisalResult both ways."""
    m = tier_module("appraisal")
    rng = Rng(SEED + 2700)
    R = TIER.rnd
    names = transcribed_variants("appraisal", "AppraisedEmotion", APPRAISED_EMOTIONS)
    disp = lower_display(names)
    for i, v in enumerate(names):
        m.row("AppraisedEmotion::to_string", "A", [g.i(i)], [g.s(disp[v])])
        m.row("AppraisedEmotion::to_json", "A", [g.i(i)], [g.s(f'"{v}"')])
        for j in range(len(names)):
            m.row("AppraisedEmotion::eq", "A", [g.i(i), g.i(j)], [g.b(i == j)])
    for d in unit_docs(names):
        try:
            out = [g.e("AppraisedEmotion", names[json_unit(json_doc(d), names)])]
        except JsonRefused:
            out = [g.NONE]
        m.row("AppraisedEmotion::from_json", "A", [g.sb(d)], out)

    def es_toks(es):
        return [g.v(len(es))] + [t for e, x in es for t in (g.i(names.index(e)), TIER.tok(x))]

    def a_toks(a):
        return [g.s(a[0])] + [TIER.tok(x) for x in a[1:4]] + [g.NONE if a[4] is None else g.s(a[4]), g.b(a[5])]
    xs = list(TIER.specials()) + edge32("0.1", "0.7", "1.0") + [R(x) for x in (0.0, -0.0, 0.3, 0.8, -0.8, 50.0, -50.0)]
    texts = [b"got promoted", b"", "é\"\n".encode(), b"\xffx"]
    lossy = text_ref.from_utf8_lossy
    made = []
    for n, x in enumerate(xs * 2):
        tx, ag = texts[n % 4], [None, b"alice", b"", b"\xff"][(n // 4) % 4]
        pr = None if n % 3 == 0 else xs[(n * 7) % len(xs)]
        lk = None if n % 5 == 0 else xs[(n * 11) % len(xs)]
        a = [lossy(tx), rclamp(x, -1.0, 1.0), 0.0 if pr is None else rclamp(pr, -1.0, 1.0),
             1.0 if lk is None else rclamp(lk, 0.0, 1.0), None if ag is None else lossy(ag), n % 2 == 1]
        made.append(a)
        m.row("Appraisal::event", "A", [g.sb(tx), TIER.tok(x)] + [g.NONE if y is None else TIER.tok(y) for y in (pr, lk)]
              + [g.NONE if ag is None else g.sb(ag), g.i(n % 2)], a_toks(a))
        m.row("Appraisal::to_json", "A", a_toks(a)[:5] + [g.i(n % 2)], [g.s(app_json(a))])
    cases = [(d, p, l) for d in xs for p in (0.0, R(0.8), R(-0.8)) for l in (1.0, R(0.4))]
    cases += [(d, p, 1.0) for p in xs for d in (0.0, R(0.5), R(-0.5))]
    cases += [(d, p, l) for l in xs for d in (R(0.6), R(-0.6)) for p in (0.0, R(0.3))]
    cases += [tuple(R(rng.uniform(lo, 1.0)) for lo in (-1.0, -1.0, 0.0)) for _ in range(700)]
    cases += [tuple(xs[rng.int(0, len(xs) - 1)] for _ in range(3)) for _ in range(200)]
    results = []
    for n, (d, p, l) in enumerate(cases):
        agent, me = n % 3 != 0, n % 4 == 3
        aff = None if n % 5 == 0 else xs[rng.int(0, len(xs) - 1)] if n % 5 == 1 else R(rng.uniform(-1.0, 1.0))
        es, dl = occ_appraise(d, p, l, agent, me, aff)
        results.append((es, dl))
        m.row("appraise", "B", [TIER.tok(d), TIER.tok(p), TIER.tok(l), g.i(int(agent)), g.i(int(me)),
                                g.NONE if aff is None else TIER.tok(aff)], es_toks(es) + [TIER.tok(x) for x in dl])
    eps = TIER.eps
    tiny = [eps, TIER.next_up(eps), TIER.next_down(eps), -eps, TIER.next_down(-eps)]
    sts = feed_states(rng)
    for n in range(240):
        st = sts[n % len(sts)]
        dl = results[rng.int(0, len(results) - 1)][1] if n % 3 else [
            (xs + tiny)[rng.int(0, len(xs) + len(tiny) - 1)] if rng.unit() < 0.6 else tiny[rng.int(0, 4)] for _ in range(6)]
        now, cur = (st[3][0] + rng.int(0, 1000), rng.int(0, 999_999_999)), st
        for e, x in enumerate(dl):
            if abs(x) > eps:
                cur = es_stimulate_at(cur, e, x, now)
        m.row("apply_appraisal_at", "A", st_toks(st) + [g.i(now[0]), g.i(now[1])] + [TIER.tok(x) for x in dl], st_out(cur))

    def read(fn, d, f):
        try:
            out = f(json_doc(d.encode()))
        except JsonRefused:
            out = [g.err("Deserialize")]
        m.row(fn, "A", [g.s(d)], out)
    a0 = app_json(["e", R(0.5), R(-0.25), 1.0, "x", True])
    for d in [app_json(a) for a in made[::3]] + [
            a0, a0.replace('"causal_agent":"x",', ""), a0.replace('"x"', "null"), a0.replace('"x"', "1"),
            a0.replace('"e"', "null"), a0.replace("0.5", "50"), a0.replace("0.5", "1e39"), a0.replace("0.5", '"1"'),
            a0.replace("true", "1"), a0.replace(',"is_self":true', ""), a0.replace("{", '{"y":{},', 1),
            '["e",1,2,3,null,false]', '["e",1,2,3,false]', "{}", "null", ""]:
        read("Appraisal::from_json", d, lambda v: a_toks(json_app_value(v)))
    r0 = app_result_json([("Joy", R(0.5)), ("Anger", R(0.25))], [R(x) for x in (0.3, 0.1, 0.0, -0.2, 0.0, 1.0)])
    rdocs = [app_result_json(*x) for x in results[::40]] + [
        r0, r0.replace("0.5", "null"), r0.replace("0.5", "9.5"), r0.replace("0.3", "7.5"), r0.replace('"Joy"', '"joy"'),
        r0.replace('"Joy"', '{"Fear":null}'), r0.replace('["Joy",0.5]', '["Joy"]'), r0.replace('["Joy",0.5]', '"Joy"'),
        r0.replace('"trust":-0.2,', ""), "[[],[0,0,0,0,0,0]]", '{"emotions":[]}', "{}", "null"]
    for es, dl in results[::25]:
        m.row("AppraisalResult::to_json", "A", es_toks(es)[1:] + [TIER.tok(x) for x in dl], [g.s(app_result_json(es, dl))])
    for d in rdocs:
        read("AppraisalResult::from_json", d,
             lambda v: (lambda x: es_toks(x[0]) + [TIER.tok(y) for y in x[1]])(json_app_result_value(v, names)))
    return m


# ── stress (M5 part 2) ──

STRESS_FIELDS = ["load", "recovery_rate", "accumulation_rate", "threshold_fatigue", "threshold_burnout"]


def stress_default():
    """`StressState::default()` (stress.rs:28): [load, recovery, accumulation, fatigue, burnout]."""
    return [0.0] + [lit32(x) for x in ("0.02", "0.05", "0.6", "0.9")]


def stress_tick(s, joy, arousal, frustration):
    """`tick(&mood)` (stress.rs:52): the input `(max(arousal, 0) * 0.4 + max(frustration, 0) * 0.4 + max(-joy, 0) * 0.2)`
    clamped to [0, 1]; past 0.3 the load grows by what is past it times the accumulation rate, else it falls by the
    recovery rate times `1 - input`; then Normalized01::new."""
    R, L = TIER.rnd, lit32
    x = R(R(R(rmax(arousal, 0.0) * L("0.4")) + R(rmax(frustration, 0.0) * L("0.4"))) + R(rmax(-joy, 0.0) * L("0.2")))
    x = rclamp(x, 0.0, 1.0)
    if x > L("0.3"):
        n = R(s[0] + R(R(x - L("0.3")) * s[2]))
    else:
        n = R(s[0] - R(s[1] * R(1.0 - x)))
    return [newtype_new(n, 0.0, 1.0)] + s[1:]


def stress_level(s):
    """`level()` (stress.rs:83), as StressLevel's index."""
    return 3 if s[0] >= s[4] else 2 if s[0] >= s[3] else 1 if s[0] >= lit32("0.3") else 0


def stress_rows():
    """tests/golden/stress.tsv. A state's tokens: its five f32. Class T: `tick` runs, the load and the level after each,
    the first P6-09.01's (1,000 ticks on its seeded moods). Class B: `readers`, the five readers over every threshold with
    its neighbours and every special (the load as Normalized01 holds it, the thresholds as a document can);
    `stress_from_personality` over every pair of levels. Class A: StressLevel, the default, the JSON both ways, the
    documents secureyeoman saves and those JavaScript rewrote (P4) among them."""
    m = tier_module("stress")
    rng = Rng(SEED + 2800)
    R = TIER.rnd
    names = enum_variants("stress", "StressLevel")
    disp = display_table("stress", "StressLevel")
    for i, v in enumerate(names):
        m.row("StressLevel::to_string", "A", [g.i(i)], [g.s(disp[v])])
        m.row("StressLevel::to_json", "A", [g.i(i)], [g.s(f'"{v}"')])
        for j in range(len(names)):
            m.row("StressLevel::eq", "A", [g.i(i), g.i(j)], [g.b(i == j)])
    for d in unit_docs(names):
        try:
            out = [g.e("StressLevel", names[json_unit(json_doc(d), names)])]
        except JsonRefused:
            out = [g.NONE]
        m.row("StressLevel::from_json", "A", [g.sb(d)], out)

    def toks(s):
        return [TIER.tok(x) for x in s]
    m.row("StressState::default", "A", [], toks(stress_default()))
    xs = list(TIER.specials()) + edge32("0.3", "0.6", "0.9", "1.0")

    def run(s, moods, note=""):
        ins, out = toks(s), []
        for j, a, f in moods:
            s = stress_tick(s, j, a, f)
            ins += toks((j, a, f))
            out += [TIER.tok(s[0]), g.i(stress_level(s))]
        m.row("StressState::tick", "T", ins, out, note)
    p6, v, moods = Rng(SEED + 6 + 9001), [0.0] * 6, []
    for _ in range(1000):
        for e in range(6):
            v[e] = R(max(-1.0, min(1.0, v[e] * 0.9 + p6.uniform(-0.3, 0.3))))
        moods.append((v[0], v[1], v[5]))
    run(stress_default(), moods, "P6-09.01's session on the library")
    for n in range(240):
        s = stress_default()
        if n % 3:
            s[0] = newtype_new(R(rng.uniform(0, 1)), 0.0, 1.0)
        if n % 4 == 1:
            s[1:] = [R(rng.uniform(0, 0.3)), R(rng.uniform(0, 0.5)), R(rng.uniform(0, 1)), R(rng.uniform(0, 1))]
        if n % 4 == 3:
            s[rng.int(1, 4)] = xs[rng.int(0, len(xs) - 1)]
        c = R(0.75) if n % 5 == 0 else None
        run(s, [(0.0, TIER.next_down(c) if k % 3 == 1 else TIER.next_up(c) if k % 3 == 2 else c, 0.0) if c is not None and k < 6
                else tuple(xs[rng.int(0, len(xs) - 1)] if n % 7 == 0 and rng.unit() < 0.5 else R(rng.uniform(-1, 1) + n % 2 * 0.4)
                           for _ in range(3)) for k in range(rng.int(1, 30))])

    def readers(s):
        eff = rmax(R(1.0 - R(s[0] * lit32("0.7"))), lit32("0.3"))
        return [g.b(s[0] >= s[3]), g.b(s[0] >= s[4]), g.i(stress_level(s)), TIER.tok(R(1.0 + s[0])), TIER.tok(eff)]
    for x in xs + [R(rng.uniform(0, 1)) for _ in range(60)]:
        s = stress_default()
        s[0] = newtype_new(x, 0.0, 1.0)
        m.row("StressState::readers", "B", toks(s), readers(s))
        for k in (3, 4):
            q = stress_default()
            q[0], q[k] = newtype_new(R(rng.uniform(0, 1)), 0.0, 1.0), x
            m.row("StressState::readers", "B", toks(q), readers(q))
            q = list(q)
            q[0] = newtype_new(x, 0.0, 1.0)
            m.row("StressState::readers", "B", toks(q), readers(q))
    for pa in range(5):
        for co in range(5):
            r = R(R(R(trait_level_numeric(pa) / 2.0) + R(trait_level_numeric(co) / 2.0)) / 2.0)
            s = stress_default()
            s[1] = rclamp(R(lit32("0.02") + R(r * lit32("0.02"))), lit32("0.005"), lit32("0.05"))
            s[2] = rclamp(R(lit32("0.05") - R(r * lit32("0.02"))), lit32("0.02"), lit32("0.1"))
            m.row("stress_from_personality", "B", [g.i(pa), g.i(co)], toks(s))

    def doc(s, js):
        kv = [(f, json_ref.js_json_number(json_ref.widen(T32.bits(T32.rnd(x)))) if js else TIER.json_text(x))
              for f, x in zip(STRESS_FIELDS, s)]
        return "{" + ",".join(f'"{f}":{x}' for f, x in (sorted(kv) if js else kv)) + "}"
    states = [stress_default(), [1.0, 1.0, 0.0, R(1e-7), R(5e-6)], [TIER.from_bits(1), -0.0, TIER.max, lit32("0.1"), 0.5]]
    states += [[R(rng.uniform(0, 1)) for _ in range(5)] for _ in range(30)]
    docs = []
    for s in states:
        m.row("StressState::to_json", "A", toks(s), [g.s(doc(s, False))])
        docs += [doc(s, False), doc(s, True)]
    for x in xs:
        s = stress_default()
        s[1 + len(docs) % 4] = x
        m.row("StressState::to_json", "A", toks(s), [g.s(doc(s, False))])
        docs.append(doc(s, False))
    d0 = doc(states[0], False)
    docs += [d0.replace('"load":0.0', f'"load":{x}') for x in ("1.5", "-0.5", "1e39", "-1e39", "-0.0", "null", '"0"', "true",
                                                              "0.99999999", "1.00000001", "1e-50")]
    docs += [d0.replace('"recovery_rate":0.02,', ""), d0.replace("{", '{"x":{"y":[1]},', 1), d0.replace("0.6", "1e39"),
             d0.replace("{", '{"load":1,', 1), "[0.5,1,2,3,4]", "[0.5,1,2,3]", "[7,1,2,3,4]", "{}", "[]", "null", ""]
    for d in docs:
        try:
            q = [json_f32(x) for x in json_struct_value(json_doc(d.encode()), STRESS_FIELDS)]
            out = toks([newtype_new(q[0], 0.0, 1.0)] + q[1:])
        except JsonRefused:
            out = [g.err("Deserialize")]
        m.row("StressState::from_json", "A", [g.s(d)], out)
    return m


# ── regulation (M5 part 2) ──

# RegulationStrategy (regulation.rs:22): each variant and its fields, transcribed; `target` an Emotion, the other an f32.
STRATEGIES = (("Accept", ()), ("Suppress", ("target", "strength")), ("Reappraise", ("target", "reduction")),
              ("Distract", ("decay_boost",)))
MAX_STRATEGY_HISTORY = 256


def strat(k, e=None, x=0.0):
    """A RegulationStrategy: (its index, its target or None, its number)."""
    return k, e, x


def strat_json(s, emos):
    """serde_json's text of a RegulationStrategy: `"Accept"`, else `{"Suppress":{"target":"Joy","strength":0.5}}`."""
    name, fields = STRATEGIES[s[0]]
    if not fields:
        return f'"{name}"'
    x = TIER.json_text(s[2])
    return f'{{"{name}":{{' + ",".join(f'"{f}":' + (f'"{emos[s[1]]}"' if f == "target" else x) for f in fields) + "}}"


def json_strat_value(v, emos):
    """serde's reading of one (ADR 011 Decision 3), as json_tendency's: Accept a unit variant, the others one-member
    objects whose value is the variant's struct, by name or as an array."""
    names = [n for n, _ in STRATEGIES]
    name, val = json_member(v)
    if isinstance(v, str) or (name is not None and val is None):
        if json_unit(v, names) != 0:
            raise JsonRefused("a struct variant without its fields")
        return strat(0)
    if name is None:
        raise JsonRefused("not one variant")
    if name not in names:
        raise JsonRefused("an unknown variant")
    k = names.index(name)
    if k == 0:
        raise JsonRefused("a unit variant with a payload")
    fs = json_struct_value(val, list(STRATEGIES[k][1]))
    return strat(k, json_unit(fs[0], emos) if len(fs) == 2 else None, json_f32(fs[-1]))


def strat_toks(s):
    """A strategy's tokens: its index `i:`, its target `i:` or `n:`, its number."""
    return [g.i(s[0]), g.NONE if s[1] is None else g.i(s[1]), TIER.tok(s[2])]


def regulate(felt, shown, hist, s, effectiveness):
    """`regulate(strategy, effectiveness)` (regulation.rs:70): the effectiveness and the strategy's number clamped to
    [0, 1], a NaN 0.0; then the strategy as clamped joins the history, which keeps the newest 256."""
    R = TIER.rnd
    eff = rclamp_or(effectiveness, 0.0, 1.0, 0.0)
    k, e, x = s
    if k:
        x = rclamp_or(x, 0.0, 1.0, 0.0)
    by = R(x * eff)
    if k == 1:
        shown = mood_set(shown, e, R(shown[e] * R(1.0 - by)))
        felt = mood_set(felt, 1, R(felt[1] + R(by * lit32("0.1"))))
    elif k == 2:
        y = R(felt[e] * R(1.0 - by))
        felt, shown = mood_set(felt, e, y), mood_set(shown, e, y)
    elif k == 3:
        felt, shown = mood_decay(felt, by), mood_decay(shown, by)
    if len(hist) >= MAX_STRATEGY_HISTORY:
        hist = hist[len(hist) + 1 - MAX_STRATEGY_HISTORY:]
    return felt, shown, hist + [strat(k, e, x if k else 0.0)]


def suppression_gap(felt, shown):
    """`suppression_gap()` (regulation.rs:115): the differences' squares summed from 0.0 in order, sqrt."""
    R, s = TIER.rnd, 0.0
    for a, b in zip(felt, shown):
        d = R(a - b)
        s = R(s + R(d * d))
    return rsqrt(TIER, s)


def regulation_rows():
    """tests/golden/regulation.tsv. A strategy's tokens: strat_toks'. Class T: `regulate` runs from any felt and shown
    mood (a public field holds any f32), both moods, the gap and `is_suppressing` after each, then the history;
    `history`, a history of `i:` strategies and `i:` more, what is left. Class B: `default_strategy` over every level of the
    three traits it reads. Class A: `from_state`; the JSON of a strategy and of a RegulatedMood both ways."""
    m = tier_module("regulation")
    rng = Rng(SEED + 2900)
    R = TIER.rnd
    emos = enum_variants("mood/types", "Emotion")
    if enum_variants("regulation", "RegulationStrategy") != [n for n, _ in STRATEGIES]:
        raise SystemExit("gen: regulation: RegulationStrategy's variants are not the transcribed ones")
    xs = list(TIER.specials()) + edge32("0.1", "1.0") + [R(x) for x in (0.3, 0.5, 5.0, -2.0)]

    def toks(v):
        return [TIER.tok(x) for x in v]

    def draw(wild):
        k = rng.int(0, 3)
        x = xs[rng.int(0, len(xs) - 1)] if wild and rng.unit() < 0.5 else R(rng.uniform(0, 1))
        return strat(k, rng.int(0, 5) if k in (1, 2) else None, x if k else 0.0)
    moods = mood_vectors(rng, 60)
    for v in moods:
        m.row("RegulatedMood::from_state", "A", toks(v), toks(v) + toks(v) + [g.v(1)] + strat_toks(strat(0)))
    for n in range(260):
        felt = moods[n % len(moods)]
        shown = felt if n % 3 else moods[(n * 7) % len(moods)]
        ins, out, hist = toks(felt) + toks(shown), [], [strat(0)]
        for _ in range(rng.int(1, 10)):
            s = draw(n % 2 == 0)
            eff = xs[rng.int(0, len(xs) - 1)] if n % 4 == 0 else R(rng.uniform(0, 1))
            felt, shown, hist = regulate(felt, shown, hist, s, eff)
            gap = suppression_gap(felt, shown)
            ins += strat_toks(s) + [TIER.tok(eff)]
            out += toks(felt) + toks(shown) + [TIER.tok(gap), g.b(gap > lit32("0.1"))]
        m.row("RegulatedMood::regulate", "T", ins, out + [g.v(len(hist))] + [t for s in hist for t in strat_toks(s)])
    for had, more in ((0, 1), (1, 254), (1, 255), (1, 256), (1, 600), (255, 1), (256, 1), (256, 2), (257, 1), (700, 1), (700, 3)):
        hist = [strat(3, None, R(k / 1024.0)) for k in range(had)]
        for k in range(more):
            _, _, hist = regulate([0.0] * 6, [0.0] * 6, hist, strat(3, None, R((k % 512) / 512.0)), 1.0)
        m.row("RegulatedMood::history", "T", [g.i(had), g.i(more)], [g.v(len(hist))] + [TIER.tok(s[2]) for s in hist])
    for cr in range(5):
        for fo in range(5):
            for pa in range(5):
                e = (cr + fo + pa) % 6
                hi = [R(trait_level_numeric(x) / 2.0) > lit32("0.3") for x in (pa, cr, fo)]
                s = strat(0) if hi[0] else strat(2, e, lit32("0.4")) if hi[1] else strat(1, e, lit32("0.5")) if hi[2] \
                    else strat(3, None, lit32("0.3"))
                m.row("default_strategy", "B", [g.i(cr), g.i(fo), g.i(pa), g.i(e)], strat_toks(s))

    def rj(felt, shown, hist):
        return ('{"felt":' + mood_json(felt) + ',"expressed":' + mood_json(shown) + ',"strategies":['
                + ",".join(strat_json(s, emos) for s in hist) + "]}")
    docs = []
    for n in range(60):
        s = draw(True) if n > 12 else strat(n % 4, n % 6 if n % 4 in (1, 2) else None, R(0.5) if n % 4 else 0.0)
        d = strat_json(s, emos)
        docs.append(d)
        m.row("RegulationStrategy::to_json", "A", strat_toks(s), [g.s(d)])
    su, di = '{"Suppress":{"target":"Joy","strength":0.5}}', '{"Distract":{"decay_boost":0.5}}'
    docs += ['{"Accept":null}', '{"Accept":{}}', '"Suppress"', '{"Suppress":null}', '"accept"', '{"Suppress":["Joy",0.5]}',
             '{"Suppress":["Joy"]}', su.replace("Joy", "joy"), su.replace("0.5", "null"), su.replace("0.5", "1e39"),
             su.replace('"Joy"', '{"Trust":null}'), su.replace(',"strength":0.5', ""), su.replace("strength", "reduction"),
             su.replace('"strength"', '"x":[],"strength"'), su.replace("Suppress", "Reappraise"), di, '{"Distract":[0.5]}',
             '{"Distract":0.5}', '{"Distract":{}}', '{"Distract":{"decay_boost":0.5},"Accept":null}', '{"Ignore":{}}', "{}",
             "[]", "null", "1", ""]

    def read(fn, d, f):
        try:
            out = f(json_doc(d.encode()))
        except JsonRefused:
            out = [g.err("Deserialize")]
        m.row(fn, "A", [g.s(d)], out)
    for d in docs:
        read("RegulationStrategy::from_json", d, lambda v: strat_toks(json_strat_value(v, emos)))

    def whole(v):
        f, s, hs = json_struct_value(v, ["felt", "expressed", "strategies"])
        if not isinstance(hs, list):
            raise JsonRefused("strategies that are no array")
        f, s = json_mood_value(f), json_mood_value(s)
        hs = [json_strat_value(x, emos) for x in hs]
        return toks(f) + toks(s) + [g.v(len(hs))] + [t for x in hs for t in strat_toks(x)]
    rdocs = []
    for n in range(50):
        felt, shown = moods[(n * 3) % len(moods)], moods[(n * 5) % len(moods)]
        hist = [draw(n % 2 == 0) for _ in range(n % 9)]
        rdocs.append(rj(felt, shown, hist))
        m.row("RegulatedMood::to_json", "A", toks(felt) + toks(shown) + [t for s in hist for t in strat_toks(s)],
              [g.s(rdocs[-1])])
    r0 = rj([R(0.5)] * 6, [R(0.25)] * 6, [strat(0), strat(1, 0, R(0.5))])
    rdocs += [r0, r0.replace("0.25", "7.5"), r0.replace('"Accept"', '"Suppress"'), r0.replace('"Accept"', "null"),
              r0.replace('"felt"', '"f"'), r0.replace('"joy":0.5,', ""), re.sub(r'"strategies":.*', '"strategies":null}', r0),
              re.sub(r',"strategies":.*', "}", r0), '{"felt":[0,0,0,0,0,0],"expressed":[1,1,1,1,1,1],"strategies":['
              + ",".join(['"Accept"'] * 300) + "]}", "[[0,0,0,0,0,0],[0,0,0,0,0,0],[]]", "{}", "null", ""]
    for d in rdocs:
        read("RegulatedMood::from_json", d, whole)
    return m


# ── growth (M5 part 3) ──

GROWTH_FIELDS = ["pressure", "threshold", "decay_rate"]
# apply_emotion's pressures (growth.rs:80-110): what each AppraisedEmotion pushes, in the match's order; Relief and
# Disappointment push nothing.
GROWTH_MAP = {
    "Pride": (("Confidence", "0.5"), ("Autonomy", "0.3")),
    "Shame": (("Confidence", "-0.5"), ("Directness", "-0.3")),
    "Gratitude": (("Warmth", "0.4"), ("Empathy", "0.3")),
    "Anger": (("Directness", "0.4"), ("Patience", "-0.4"), ("Skepticism", "0.2")),
    "Joy": (("Warmth", "0.3"), ("Humor", "0.2")),
    "Distress": (("Patience", "-0.2"), ("RiskTolerance", "-0.2")),
    "Hope": (("RiskTolerance", "0.2"), ("Curiosity", "0.2")),
    "Fear": (("RiskTolerance", "-0.4"), ("Confidence", "-0.3")),
    "Admiration": (("Empathy", "0.3"), ("Curiosity", "0.2")),
    "Reproach": (("Skepticism", "0.3"), ("Warmth", "-0.2")),
}


def growth_default():
    """`GrowthLedger::default()` (growth.rs:36): (the 15 pressures, the threshold, the decay rate)."""
    return [0.0] * 15, 3.0, lit32("0.05")


def growth_push(pr, k, x):
    pr = list(pr)
    pr[k] = TIER.rnd(pr[k] + x)
    return pr


def growth_emotion(pr, e, x, kinds):
    """`apply_emotion(e, x)` (growth.rs:76): nothing for a non-finite x, else each of e's weights times x added."""
    if math.isfinite(x):
        for k, w in GROWTH_MAP.get(e, ()):
            pr = growth_push(pr, kinds.index(k), TIER.rnd(lit32(w) * x))
    return pr


def growth_decay(pr, rate):
    """`decay()` (growth.rs:136): each pressure times `1 - rate`, the rate clamped to [0, 1], a NaN 0.0."""
    keep = TIER.rnd(1.0 - rclamp_or(rate, 0.0, 1.0, 0.0))
    return [TIER.rnd(x * keep) for x in pr]


def growth_apply(pr, threshold, levels):
    """`apply_growth(&mut profile)` (growth.rs:150): (the pressures, the levels as 0 … 4, how many traits changed)."""
    th = rmax(threshold, lit32("0.1"))
    pr, levels, n = list(pr), list(levels), 0
    for k in range(15):
        x = pr[k]
        if x == 0.0 or x != x:
            continue
        if abs(x) >= th:
            new = max(0, min(4, levels[k] + (1 if x > 0.0 else -1)))
            n += new != levels[k]
            levels[k], pr[k] = new, 0.0
    return pr, levels, n


def growth_total(pr):
    """`total_pressure()` (growth.rs:179): `sum()`, from -0.0 in order, of the magnitudes."""
    s = -0.0
    for x in pr:
        s = TIER.rnd(s + abs(x))
    return s


def growth_rows():
    """tests/golden/growth.tsv. A ledger's tokens: its 15 pressures in TraitKind's order, its threshold and its decay rate.
    Class T: `session`, a run of calls on a ledger and a profile (`i:0` apply_emotion, `i:1` apply_pressure, `i:2` decay,
    `i:3` apply_growth, which gives its count), gives the ledger, the 15 levels and the total; `pressure_session`, P6-11's
    growth runs: one amount pushed and decayed each tick, the first tick apply_growth would shift the trait at and the
    pressure at the end. Class A: `with_params` and the JSON both ways."""
    m = tier_module("growth")
    rng = Rng(SEED + 3000)
    R = TIER.rnd
    kinds = enum_variants("traits/kind", "TraitKind")
    emos = transcribed_variants("appraisal", "AppraisedEmotion", APPRAISED_EMOTIONS)
    xs = list(TIER.specials()) + edge32("0.1", "3.0", "0.05", "1.0")

    def toks(s):
        return [TIER.tok(x) for x in s[0]] + [TIER.tok(s[1]), TIER.tok(s[2])]

    def some(lo, hi):
        return xs[rng.int(0, len(xs) - 1)] if rng.unit() < 0.25 else R(rng.uniform(lo, hi))
    m.row("GrowthLedger::default", "A", [], toks(growth_default()))
    for n, x in enumerate(xs):
        y = xs[(n * 7) % len(xs)]
        for a, b in ((x, lit32("0.05")), (3.0, x), (x, y)):
            m.row("GrowthLedger::with_params", "A", [TIER.tok(a), TIER.tok(b)],
                  toks(([0.0] * 15, rmax(a, lit32("0.1")), rclamp_or(b, 0.0, 1.0, 0.0))))
    for e in range(len(emos)):
        for x in (1.0, R(-0.7), INF, NAN, TIER.max):
            pr = growth_emotion([0.0] * 15, emos[e], x, kinds)
            m.row("GrowthLedger::session", "T", toks(growth_default()) + [g.i(2)] * 15 + [g.i(0), g.i(e), TIER.tok(x)],
                  toks((pr,) + growth_default()[1:]) + [g.i(2)] * 15 + [TIER.tok(growth_total(pr))])
    for n in range(260):
        pr, th, rate = growth_default()
        lv = [rng.int(0, 4) if n % 2 else 2 for _ in range(15)]
        if n % 3 == 1:
            th, rate = some(0, 3), some(0, 0.5)
        if n % 5 == 4:
            pr = [some(-4, 4) if rng.unit() < 0.6 else 0.0 for _ in range(15)]
        ins, outs = toks((pr, th, rate)) + [g.i(x) for x in lv], []
        for _ in range(rng.int(1, 30)):
            u = rng.unit()
            if u < 0.5:
                e, x = rng.int(0, len(emos) - 1), some(-1, 2) if n % 2 else R(rng.uniform(0, 3))
                pr = growth_emotion(pr, emos[e], x, kinds)
                ins += [g.i(0), g.i(e), TIER.tok(x)]
            elif u < 0.7:
                k, x = rng.int(0, 14), some(-4, 4)
                pr = growth_push(pr, k, x) if math.isfinite(x) else pr
                ins += [g.i(1), g.i(k), TIER.tok(x)]
            elif u < 0.85:
                pr = growth_decay(pr, rate)
                ins.append(g.i(2))
            else:
                pr, lv, c = growth_apply(pr, th, lv)
                ins.append(g.i(3))
                outs.append(g.i(c))
        m.row("GrowthLedger::session", "T", ins, outs + toks((pr, th, rate)) + [g.i(x) for x in lv]
              + [TIER.tok(growth_total(pr))])
    for amount, ticks in (("0.16", 400), ("0.158", 2000), ("0.1579", 4000), ("0.15", 600), ("-0.2", 100)):
        pr, th, rate = growth_default()
        first, x = 0, lit32(amount)
        for k in range(ticks):
            pr = growth_decay(growth_push(pr, 0, x), rate)
            if not first and growth_apply(pr, th, [2] * 15)[2]:
                first = k + 1
        m.row("GrowthLedger::pressure_session", "T", [TIER.tok(x), g.i(ticks)], [g.i(first), TIER.tok(pr[0])],
              "P6-11's growth session on the library")

    def doc(s):
        f = [TIER.json_text(x) for x in s[0]]
        return ('{"pressure":[' + ",".join(f) + '],"threshold":' + TIER.json_text(s[1]) + ',"decay_rate":'
                + TIER.json_text(s[2]) + "}")
    docs = [doc(growth_default())]
    for n in range(60):
        s = ([some(-4, 4) for _ in range(15)], some(0, 3), some(0, 1))
        m.row("GrowthLedger::to_json", "A", toks(s), [g.s(doc(s))])
        docs.append(doc(s))
    d0 = docs[0]
    docs += [d0.replace("[0.0,", "["), d0.replace("[0.0,", "[0.0,0.0,"), d0.replace("[0.0,", "[null,"), d0.replace("3.0", "-1"),
             d0.replace("3.0", "1e39"), d0.replace("3.0", "null"), d0.replace(',"decay_rate":0.05', ""),
             d0.replace("{", '{"x":1,', 1), re.sub(r"\[.*?\]", "{}", d0, count=1), "[" + d0.split(":", 1)[1].split("]")[0] + "],3,0.5]",
             "[[],3,0.5]", "{}", "null", ""]
    for d in docs:
        try:
            pr, th, rate = json_struct_value(json_doc(d.encode()), GROWTH_FIELDS)
            if not isinstance(pr, list) or len(pr) != 15:
                raise JsonRefused("no array of 15")
            out = toks(([json_f32(x) for x in pr], json_f32(th), json_f32(rate)))
        except JsonRefused:
            out = [g.err("Deserialize")]
        m.row("GrowthLedger::from_json", "A", [g.s(d)], out)
    return m


# ── rhythm (M5 part 3) ──

RHYTHM_TAU = 6.283185307179586                  # f64::consts::TAU


def rhythm_period(p):
    """`effective_period` (rhythm.rs:25): None for a NaN or p <= 0, else at least 1."""
    return None if p != p or p <= 0.0 else rmax(p, 1.0)


def ultradian_modulate(r, t):
    """`UltradianRhythm::modulate(now)` (rhythm.rs:86), r = (period, amplitude, phase offset): the phase in binary64, its
    sine correctly rounded and narrowed once, then binary32."""
    R, p = TIER.rnd, rhythm_period(r[0])
    if p is None:
        return [0.0] * 6
    wave = R(T64.sin(RHYTHM_TAU * float(t[0]) / p + r[2]))
    x = R(wave * r[1])
    if not math.isfinite(x):
        return [0.0] * 6
    return mood_set(mood_set([0.0] * 6, 4, x), 1, R(x * lit32("0.6")))


def seasonal_modulate(r, t):
    """`SeasonalRhythm::modulate(now)` (rhythm.rs:159), r = (year length, peak day, sensitivity)."""
    R, y = TIER.rnd, rhythm_period(r[0])
    if y is None:
        return [0.0] * 6
    phase = RHYTHM_TAU * (float(rfc3339_ref.ordinal0(t)) - r[1]) / y
    if not math.isfinite(phase):
        return [0.0] * 6
    s = R(R(R(T64.cos(phase)) * rclamp_or(r[2], 0.0, 1.0, 0.0)) * lit32("0.2"))
    return mood_set(mood_set([0.0] * 6, 0, s), 4, R(s * 0.5))


def biorhythm_modulate(cycles, epoch, t):
    """`BiorhythmSet::modulate(now)` (rhythm.rs:231), each cycle (period, amplitude, target's index): the milliseconds since
    the epoch over 1000 as f64; each cycle's wave nudged in, one that is not finite skipped. A pair of times no TimeDelta
    reaches gives nothing (ADR 009 row 16)."""
    R, v = TIER.rnd, [0.0] * 6
    try:
        elapsed = float(rfc3339_ref.sub(t, epoch).num_milliseconds()) / 1000.0
    except ValueError:
        return v
    for period, amp, e in cycles:
        p = rhythm_period(period)
        if p is None:
            continue
        x = R(R(T64.sin(RHYTHM_TAU * elapsed / p)) * amp)
        if math.isfinite(x):
            v = mood_nudge(v, e, x)
    return v


BIORHYTHM = ((82800.0, 0), (100800.0, 3), (118800.0, 4))        # default_biorhythm (rhythm.rs:267): 23, 28 and 33 hours


def rhythm_rows():
    """tests/golden/rhythm.tsv. An ultradian rhythm's tokens: its period `f:`, amplitude `g:` and phase offset `f:`; a
    seasonal one's: its year and peak day `f:` and its sensitivity `g:`; a cycle's: its period `f:`, amplitude `g:` and
    target `i:`; a time's: its seconds and nanoseconds. Class C (one correctly rounded sine or cosine, then binary32,
    0 ulp): each `modulate` over periods, offsets, amplitudes and times of every kind; `series`, P6-06's sessions, the two
    or three dimensions each call sets; `apply_rhythms`, each rhythm given or not. Class A: the constructors, the default
    cycles and the JSON both ways."""
    m = tier_module("rhythm")
    rng = Rng(SEED + 3100)
    R, f, h = TIER.rnd, T64.tok, TIER.tok
    emos = enum_variants("mood/types", "Emotion")
    ds = list(T64.specials()) + [60.0, 59.99999999999999, 14400.0, 14400.000000000002, 1e-300, 1e308, 5400.0, 365.25, 10.0, 1e5]
    fs = list(TIER.specials()) + edge32("1.0", "0.15") + [5.0, R(1e38)]
    u0, s0 = (5400.0, lit32("0.15"), 0.0), (365.25, 172.0, lit32("0.3"))

    def ut(r):
        return [f(r[0]), h(r[1]), f(r[2])]

    def st(r):
        return [f(r[0]), f(r[1]), h(r[2])]

    def ct(c):
        return [f(c[0]), h(c[1]), g.i(c[2])]

    def tt(t):
        return [g.i(t[0]), g.i(t[1])]

    def vt(v):
        return [h(x) for x in v]
    m.row("UltradianRhythm::default", "A", [], ut(u0))
    m.row("SeasonalRhythm::default", "A", [], st(s0))
    for x in ds:
        m.row("UltradianRhythm::with_period", "A", [f(x)], ut((rclamp(x, 60.0, 14400.0),) + u0[1:]))
    for x in fs:
        m.row("SeasonalRhythm::with_sensitivity", "A", [h(x)], st(s0[:2] + (rclamp(x, 0.0, 1.0),)))
    noon = 1782043200                                                                   # 2026-06-21T12:00:00Z
    times = [(noon, 0), (0, 0), (-1, 999_999_999), (noon, 500_000_000), (rfc3339_ref.MIN_SECS, 0), (rfc3339_ref.MAX_SECS, 0)]
    times += [(noon + 86400 * d, 0) for d in (0, 1, 193, 194, 365, 366, 1000)]
    times += [time_instant(rng, -10 ** 10, 10 ** 10) for _ in range(40)]
    times += [time_instant(rng, rfc3339_ref.MIN_SECS, rfc3339_ref.MAX_SECS) for _ in range(10)]
    ups = [1.0, 0.5, 60.0, 5400.0, 7200.0, 14400.0, 82800.0]

    def dbl(lo, hi):
        return ds[rng.int(0, len(ds) - 1)] if rng.unit() < 0.2 else rng.uniform(lo, hi)

    def flt(lo, hi):
        return fs[rng.int(0, len(fs) - 1)] if rng.unit() < 0.2 else R(rng.uniform(lo, hi))
    for n in range(700):
        t = times[n % len(times)]
        r = u0 if n < len(times) else (ups[n % 7] if n % 3 else dbl(0, 2e4), flt(0, 1), dbl(-7, 7) if n % 2 else 0.0)
        m.row("UltradianRhythm::modulate", "C", ut(r) + tt(t), vt(ultradian_modulate(r, t)))
        r = s0 if n < len(times) else (365.25 if n % 3 else dbl(0, 800), dbl(0, 366) if n % 2 else 172.0, flt(0, 1))
        m.row("SeasonalRhythm::modulate", "C", st(r) + tt(t), vt(seasonal_modulate(r, t)))
        epoch = times[(n * 5) % len(times)] if n % 4 == 0 else (t[0] - rng.int(0, 10 ** rng.int(1, 9)), rng.int(0, 999_999_999))
        cs = [(p, lit32("0.1"), e) for p, e in BIORHYTHM] if n % 3 == 0 else [
            (dbl(0, 2e5), flt(-1, 1), rng.int(0, 5)) for _ in range(rng.int(0, 6))]
        m.row("BiorhythmSet::modulate", "C", tt(t) + tt(epoch) + [x for c in cs for x in ct(c)],
              vt(biorhythm_modulate(cs, epoch, t)))
    far = ((1 << 63) // 60 * 60 - 61, 0)
    for t, e in ((far, (-far[0], 0)), ((-far[0], 0), far)):
        c = [(82800.0, lit32("0.1"), 0)]
        m.row("BiorhythmSet::modulate", "C", tt(t) + tt(e) + ct(c[0]), vt(biorhythm_modulate(c, e, t)),
              "no TimeDelta between them: nothing (ADR 009 row 16)")
    birth = 1767225600                                                                  # 2026-01-01T00:00:00Z
    for which, start, step, n in (("ultradian", noon, 60, 360), ("ultradian", 4117262400, 60, 2880),
                                  ("seasonal", 1830340800, 86400, 366), ("biorhythm", birth, 3600, 2400)):
        out = []
        for k in range(n):
            t = (start + k * step, 0)
            v = ultradian_modulate(u0, t) if which == "ultradian" else seasonal_modulate(s0, t) if which == "seasonal" \
                else biorhythm_modulate([(p, lit32("0.1"), e) for p, e in BIORHYTHM], (birth, 0), t)
            out += vt([v[e] for e in ((4, 1) if which == "ultradian" else (0, 4) if which == "seasonal" else (0, 3, 4))])
        m.row("series::" + which, "C", [g.i(start), g.i(step), g.i(n)], out, "P6-06's session on the library")
    m.row("default_biorhythm", "A", tt((noon, 5)), tt((noon, 5)) + [g.v(3)] + [x for p, e in BIORHYTHM
                                                                              for x in ct((p, lit32("0.1"), e))])
    moods = mood_vectors(rng, 40)
    for n in range(260):
        v, t, on = moods[n % len(moods)], times[(n * 3) % len(times)], n % 8
        r, s = (u0, s0) if n % 2 else ((dbl(0, 2e4), flt(0, 2), dbl(-7, 7)), (dbl(0, 800), dbl(0, 366), flt(0, 1)))
        epoch = (t[0] - rng.int(0, 10 ** 6), 0)
        deltas = ([ultradian_modulate(r, t)] if on & 1 else []) + ([seasonal_modulate(s, t)] if on & 2 else [])
        deltas += [biorhythm_modulate([(p, lit32("0.1"), e) for p, e in BIORHYTHM], epoch, t)] if on & 4 else []
        out = v
        for d in deltas:
            for e in range(6):
                out = mood_nudge(out, e, d[e])
        m.row("apply_rhythms", "C", vt(v) + tt(t) + [g.i(on)] + ut(r) + st(s) + tt(epoch), vt(out))

    def j64(x):
        return json_ref.f64_text(T64.bits(x))

    def j32(x):
        return TIER.json_text(x)

    def ju(r):
        return f'{{"period_secs":{j64(r[0])},"amplitude":{j32(r[1])},"phase_offset":{j64(r[2])}}}'

    def js(r):
        return f'{{"year_length_days":{j64(r[0])},"peak_day":{j64(r[1])},"sensitivity":{j32(r[2])}}}'

    def jc(c):
        return f'{{"period_secs":{j64(c[0])},"amplitude":{j32(c[1])},"target":"{emos[c[2]]}"}}'

    def jb(cs, e):
        return '{"cycles":[' + ",".join(jc(c) for c in cs) + '],"epoch":"' + rfc3339_ref.write(*e) + '"}'

    def jf64(x):
        if not (isinstance(x, tuple) and x[0] == "num"):
            raise JsonRefused("no number")
        return T64.from_bits(nearest_bits(x[1], 64))

    def cycle(v):
        p, a, e = json_struct_value(v, ["period_secs", "amplitude", "target"])
        return jf64(p), json_f32(a), json_unit(e, emos)

    def bio(v):
        cs, e = json_struct_value(v, ["cycles", "epoch"])
        if not isinstance(cs, list) or not isinstance(e, str):
            raise JsonRefused("a field of another type")
        cs, t = [cycle(c) for c in cs], rfc3339_ref.read(e)
        if isinstance(t, rfc3339_ref.ParseError):
            raise JsonRefused("no time")
        return tt(t) + [g.v(len(cs))] + [x for c in cs for x in ct(c)]

    def read(fn, d, parse):
        try:
            out = parse(json_doc(d.encode()))
        except JsonRefused:
            out = [g.err("Deserialize")]
        m.row(fn, "A", [g.s(d)], out)

    def three(names, kinds):
        return lambda v: [(f(jf64(x)) if k == "f" else h(json_f32(x))) for k, x in zip(kinds, json_struct_value(v, names))]
    ru = three(["period_secs", "amplitude", "phase_offset"], "fgf")
    rse = three(["year_length_days", "peak_day", "sensitivity"], "ffg")
    for n in range(70):
        r = u0 if n == 0 else (dbl(0, 2e4), flt(0, 1), dbl(-7, 7))
        s = s0 if n == 0 else (dbl(0, 800), dbl(0, 366), flt(0, 1))
        c = (dbl(0, 2e5), flt(-1, 1), n % 6)
        for fn, toks, d, rd in (("UltradianRhythm", ut(r), ju(r), ru), ("SeasonalRhythm", st(s), js(s), rse),
                                ("BiorhythmCycle", ct(c), jc(c), lambda v: ct(cycle(v)))):
            m.row(fn + "::to_json", "A", toks, [g.s(d)])
            read(fn + "::from_json", d, rd)
    for fn, d, rd, other in (("UltradianRhythm", ju(u0), ru, '[1,2,3]'), ("SeasonalRhythm", js(s0), rse, '[1,2,3]'),
                             ("BiorhythmCycle", jc((82800.0, lit32("0.1"), 0)), lambda v: ct(cycle(v)), '[1,2,"Trust"]')):
        first = d[2:d.index('"', 2)]
        for x in (other, other.replace("[1,", "["), d.replace("{", '{"x":[0],', 1), d.replace(first, "y"), "{}", "null", "",
                  re.sub(r":[0-9.]+", ":1e400", d, count=1), re.sub(r":[0-9.]+", ":1e39", d),
                  re.sub(r":[0-9.]+", ':"1"', d, count=1), re.sub(r":[0-9.]+", ":7", d)):
            read(fn + "::from_json", x, rd)
    read("BiorhythmCycle::from_json", jc((1.0, 0.5, 0)).replace("Joy", "joy"), lambda v: ct(cycle(v)))
    for n in range(40):
        cs, e = [(dbl(0, 2e5), flt(-1, 1), rng.int(0, 5)) for _ in range(n % 7)], times[n % len(times)]
        d = jb(cs, e)
        m.row("BiorhythmSet::to_json", "A", tt(e) + [x for c in cs for x in ct(c)], [g.s(d)])
        read("BiorhythmSet::from_json", d, bio)
    b0 = jb([(1.0, 0.5, 0)], (noon, 0))
    for x in (b0.replace("2026-06-21T12:00:00Z", "2026-06-21 14:00:00.5+02:00"), b0.replace("2026-06-21T12:00:00Z", "noon"),
              re.sub(r'"epoch":".*?"', '"epoch":1', b0), b0.replace("Joy", "Joyous"), re.sub(r'"cycles":\[.*?\]', '"cycles":null', b0),
              '[[],"2026-06-21T12:00:00Z"]', '[[]]', '{"cycles":[]}', "{}", "null", ""):
        read("BiorhythmSet::from_json", x, bio)
    return m


# ── microexpr (M5 part 4) ──

MICRO_FIELDS = ["emotion", "true_intensity", "expressed_intensity", "duration_ms"]


def micro_detect(felt, shown):
    """`detect_micro_expressions(&regulated)` (microexpr.rs:61): [(emotion's index, the felt value, what leaks, its
    milliseconds)], none unless `is_suppressing`."""
    R, L = TIER.rnd, lit32
    if not suppression_gap(felt, shown) > L("0.1"):
        return []
    out = []
    for e in range(6):
        gap = abs(R(felt[e] - shown[e]))
        if gap < L("0.05"):
            continue
        leak = R(R(gap * abs(felt[e])) * L("0.3"))
        if leak < L("0.01"):
            continue
        ms = saturate_u32(rclamp(R(50.0 + R(gap * 450.0)), 50.0, 500.0))
        out.append((e, felt[e], rclamp(rcopysign(TIER, leak, felt[e]), -1.0, 1.0), ms))
    return out


def saturate_u32(x):
    """`x as u32`: toward zero, a NaN 0, saturated."""
    return 0 if x != x else 0 if x <= 0.0 else U32_MAX if x >= 4294967296.0 else int(x)


def micro_scale(xs, k):
    """Each leak times k, clamped to [-1, 1] (microexpr.rs:120, :156)."""
    return [(e, t, rclamp(TIER.rnd(x * k), -1.0, 1.0), ms) for e, t, x, ms in xs]


def micro_stress(load):
    """`stress_leak_multiplier(load)` (microexpr.rs:104)."""
    return TIER.rnd(1.0 + rclamp_or(load, 0.0, 1.0, 0.0))


def micro_susceptibility(formality, confidence, empathy, warmth):
    """`micro_expression_susceptibility(&profile)` (microexpr.rs:170), from the four levels 0 … 4."""
    R, L = TIER.rnd, lit32
    f, c, e, w = (trait_level_numeric(x) / 2.0 for x in (formality, confidence, empathy, warmth))
    control, expressive = R(R(f + c) / 2.0), R(R(e + w) / 2.0)
    return rclamp(R(R(0.5 - R(control * L("0.3"))) + R(expressive * L("0.2"))), 0.0, 1.0)


def near32(x, n):
    """x and its n neighbours on each side."""
    out, a, b = [x], x, x
    for _ in range(n):
        a, b = TIER.next_up(a), TIER.next_down(b)
        out += [a, b]
    return out


def microexpr_rows():
    """tests/golden/microexpr.tsv. A micro-expression's tokens: its emotion `i:`, its felt and leaked values and its
    milliseconds `i:`. Class B: the three detections over felt and shown moods of every kind (a public field holds any
    f32), the gap and the leak at each threshold with its neighbours; `micro_expression_susceptibility` over every level
    of its four traits; `stress_leak_multiplier`, `leak_ratio` and `leak_vector`. Class A: the JSON both ways."""
    m = tier_module("microexpr")
    rng = Rng(SEED + 3200)
    R = TIER.rnd
    emos = enum_variants("mood/types", "Emotion")
    xs = list(TIER.specials()) + edge32("0.1", "1.0", "0.5") + [R(x) for x in (0.3, 5.0, -2.0)]

    def vt(v):
        return [TIER.tok(x) for x in v]

    def mt(x):
        return [g.i(x[0]), TIER.tok(x[1]), TIER.tok(x[2]), g.i(x[3])]

    def lt(ms):
        return [g.v(len(ms))] + [t for x in ms for t in mt(x)]
    pairs = []
    moods = mood_vectors(rng, 60)
    for n, v in enumerate(moods):
        pairs += [(v, moods[(n * 7 + 3) % len(moods)]), (v, [R(x * 0.1) if k % 2 else x for k, x in enumerate(v)])]
    for x in near32(lit32("0.95"), 24):
        pairs.append(([1.0, 0.0, 0.0, 0.0, 0.0, 0.5], [x, 0.0, 0.0, 0.0, 0.0, 0.0]))
    for x in near32(R(0.2 - 1.0 / 6.0), 24):
        pairs.append(([0.0, lit32("0.2"), 0.0, 0.0, 0.0, -0.5], [0.0, x, 0.0, 0.0, 0.0, 0.0]))
    for x in near32(lit32("0.9"), 12):
        pairs.append(([0.0, 0.0, 1.0, 0.0, 0.0, 0.0], [0.0, 0.0, x, 0.0, 0.0, 0.0]))
    pairs += [([R(rng.uniform(-1, 1)) for _ in range(6)], [R(rng.uniform(-1, 1)) for _ in range(6)]) for _ in range(260)]
    found = []
    for n, (f, s) in enumerate(pairs):
        ms = micro_detect(f, s)
        found += ms
        m.row("detect_micro_expressions", "B", vt(f) + vt(s), lt(ms))
        load = xs[n % len(xs)] if n % 3 == 0 else R(rng.uniform(0, 1))
        m.row("detect_micro_expressions_stressed", "B", vt(f) + vt(s) + [TIER.tok(load)], lt(micro_scale(ms, micro_stress(load))))
        lv = [rng.int(0, 4) for _ in range(4)]
        k = R(micro_susceptibility(*lv) * micro_stress(load))
        m.row("detect_micro_expressions_personality", "B", vt(f) + vt(s) + [TIER.tok(load)] + [g.i(x) for x in lv],
              lt(micro_scale(ms, k)))
    for n in range(625):
        lv = [n // 125, n // 25 % 5, n // 5 % 5, n % 5]
        m.row("micro_expression_susceptibility", "B", [g.i(x) for x in lv], [TIER.tok(micro_susceptibility(*lv))])
    eps = TIER.eps
    tiny = near32(eps, 2) + [-x for x in near32(eps, 2)]
    for x in xs + tiny:
        m.row("stress_leak_multiplier", "B", [TIER.tok(x)], [TIER.tok(micro_stress(x))])
        for y in xs[::3] + [R(rng.uniform(-1, 1))]:
            q = 0.0 if abs(x) < eps else rclamp(abs(div32(y, x)), 0.0, 1.0)
            m.row("MicroExpression::leak_ratio", "B", [TIER.tok(x), TIER.tok(y)], [TIER.tok(q)])
    for n in range(120):
        ms = [(rng.int(0, 5), 0.5, xs[rng.int(0, len(xs) - 1)] if rng.unit() < 0.3 else R(rng.uniform(-1, 1)), 50)
              for _ in range(n % 10)]
        v = [0.0] * 6
        for e, _, x, _ in ms:
            v = mood_nudge(v, e, x)
        m.row("leak_vector", "B", [t for x in ms for t in mt(x)], vt(v))

    def doc(x):
        return (f'{{"emotion":"{emos[x[0]]}","true_intensity":{TIER.json_text(x[1])},"expressed_intensity":'
                f'{TIER.json_text(x[2])},"duration_ms":{x[3]}}}')
    docs = []
    for x in found[::max(1, len(found) // 60)] + [(2, NAN, INF, U32_MAX), (0, -0.0, 0.0, 0)]:
        m.row("MicroExpression::to_json", "A", mt(x), [g.s(doc(x))])
        docs.append(doc(x))
    d0 = doc((3, 0.5, 0.25, 150))
    docs += [d0.replace("150", x) for x in ("-1", "4294967295", "4294967296", "150.0", '"150"', "null")]
    docs += [d0.replace("0.5", "1e39"), d0.replace("0.5", "null"), d0.replace("Trust", "trust"), d0.replace("{", '{"x":{},', 1),
             d0.replace('"Trust"', '{"Joy":null}'), d0.replace('"true_intensity":0.5,', ""), '["Joy",1,2,3]', '["Joy",1,2]',
             "{}", "null", ""]
    for d in docs:
        try:
            e, t0, x, ms = json_struct_value(json_doc(d.encode()), MICRO_FIELDS)
            ms = json_usize(ms)
            if ms > U32_MAX:
                raise JsonRefused("past a u32")
            out = mt((json_unit(e, emos), json_f32(t0), json_f32(x), ms))
        except JsonRefused:
            out = [g.err("Deserialize")]
        m.row("MicroExpression::from_json", "A", [g.s(d)], out)
    return m


def div32(a, b):
    """a / b in binary32, b not 0 (an IEEE division: an infinity's and a NaN's results too)."""
    if a != a or b != b or (math.isinf(a) and math.isinf(b)):
        return NAN
    return TIER.rnd(a / b)


# ── affective (M5 part 4) ──

AFFECTIVE_FIELDS = ["complexity", "granularity", "inertia", "variability"]


def rust_sum(xs):
    """`iter().sum::<f32>()`: from -0.0, in order."""
    s = -0.0
    for x in xs:
        s = TIER.rnd(s + x)
    return s


def affective_complexity(v):
    """`emotional_complexity` (affective.rs:68): how many magnitudes pass 0.1."""
    return float(sum(abs(x) > lit32("0.1") for x in v))


def affective_granularity(v):
    """`emotional_granularity` (affective.rs:79): the Shannon entropy, in nats, of the magnitudes over their sum; each
    logarithm correctly rounded at binary32."""
    R, eps = TIER.rnd, TIER.eps
    total = 0.0
    for x in v:
        total = R(total + abs(x))
    if total < eps:
        return 0.0
    h = 0.0
    for x in v:
        p = NAN if total != total else div32(abs(x), total)
        if p > eps:
            h = R(h - R(p * TIER.log(p)))
    return h


def affective_lag1(xs):
    """`lag1_autocorrelation(&values)` (affective.rs:203): None for fewer than 2, no variance or a result that is not
    finite."""
    R, n = TIER.rnd, len(xs)
    if n < 2:
        return None
    mean = R(rust_sum(xs) / R(float(n)))
    num = den = 0.0
    for a, b in zip(xs, xs[1:]):
        num = R(num + R(R(a - mean) * R(b - mean)))
    for x in xs:
        den = R(den + R(R(x - mean) * R(x - mean)))
    if abs(den) < TIER.eps:
        return None
    r = div32(num, den)
    return rclamp(r, -1.0, 1.0) if math.isfinite(r) else None


def affective_metrics(moods):
    """`compute_affective_metrics(&history)` (affective.rs:114), of its moods oldest first: [complexity, granularity,
    inertia, variability]."""
    R, n = TIER.rnd, len(moods)
    if not n:
        return [0.0] * 4
    c = R(rust_sum(map(affective_complexity, moods)) / R(float(n)))
    h = R(rust_sum(map(affective_granularity, moods)) / R(float(n)))
    if n < 2:
        return [c, h, 0.0, 0.0]
    var = R(rust_sum(suppression_gap(a, b) for a, b in zip(moods, moods[1:])) / R(float(n - 1)))
    total, dims = 0.0, 0
    for e in range(6):
        r = affective_lag1([v[e] for v in moods])
        if r is not None:
            total, dims = R(total + r), dims + 1
    return [c, h, rclamp(R(total / R(float(dims))), -1.0, 1.0) if dims else 0.0, var]


def affective_rows():
    """tests/golden/affective.tsv. Class C (binary32 logarithms, correctly rounded, and the arithmetic below them, 0 ulp):
    `snapshot_granularity` over moods of every kind; `compute_affective_metrics` over histories (the capacity `i:`, then
    each recorded mood's six values), neutral, trending, flipping, wandering, longer than their capacity, and with any
    f32. Class B: `lag1_autocorrelation`, `n:` for None. Class A: `snapshot_complexity`, and the JSON both ways."""
    m = tier_module("affective")
    rng = Rng(SEED + 3300)
    R = TIER.rnd

    def vt(v):
        return [TIER.tok(x) for x in v]
    xs = list(TIER.specials()) + edge32("0.1", "1.0")
    moods = mood_vectors(rng, 120)
    for x in edge32("0.1"):
        moods += [[x] * 6, [x, 0.0, R(-0.2), 0.0, 0.0, 0.0]]
    eps = TIER.eps
    for x in near32(eps, 3) + near32(R(eps / 6.0), 3):
        moods += [[x, 0.0, 0.0, 0.0, 0.0, 0.0], [x] * 6, [1.0, x, -x, 0.0, 0.0, 0.0]]
    for v in moods:
        m.row("snapshot_complexity", "A", vt(v), [TIER.tok(affective_complexity(v))])
        m.row("snapshot_granularity", "C", vt(v), [TIER.tok(affective_granularity(v))])

    def walk(n, step):
        v, out = [R(rng.uniform(-0.5, 0.5)) for _ in range(6)], []
        for _ in range(n):
            v = [R(max(-1.0, min(1.0, x * 0.9 + rng.uniform(-step, step)))) for x in v]
            out.append(v)
        return out

    def jv(j, a):
        return [R(j), R(a), 0.0, 0.0, 0.0, 0.0]
    hists = [(10, []), (10, [jv(0.5, 0.3)]), (10, [jv(0.5, 0.3)] * 5), (1, [jv(0.5, 0.3), jv(0.1, 0.2)]), (0, [jv(0.5, 0.3)] * 2),
             (10, [jv(0.8 * (1 - k % 2 * 2), 0.5 * (1 - k % 2 * 2)) for k in range(6)]),
             (20, [jv(R(k * lit32("0.1")), R(R(k * lit32("0.1")) * 0.5)) for k in range(10)]), (20, [jv(k / 10, 0) for k in range(10)]),
             (50, [jv(0.5 * math.sin(k / 10), 0.25 * math.sin(k / 10)) for k in range(50)]), (10, [[0.0] * 6] * 4)]
    hists += [(rng.int(2, 24), walk(rng.int(2, 40), 0.4 if n % 2 else 0.02)) for n in range(150)]
    for n in range(80):
        h = [list(v) for v in walk(rng.int(1, 12), 0.5)]
        for _ in range(rng.int(1, 3)):
            h[rng.int(0, len(h) - 1)][rng.int(0, 5)] = xs[rng.int(0, len(xs) - 1)]
        hists.append((16, h))
    for cap, h in hists:
        m.row("compute_affective_metrics", "C", [g.i(cap)] + [t for v in h for t in vt(v)],
              vt(affective_metrics(h[-max(cap, 1):])))
    series = [[], [1.0], [1.0] * 4, [1.0, -1.0, 1.0, -1.0, 1.0], [R(k * lit32("0.1")) for k in range(10)], [0.0, -0.0], [-0.0] * 3]
    series += [[R(rng.uniform(-1, 1)) for _ in range(rng.int(2, 30))] for _ in range(80)]
    series += [[R(0.5 + k % 2 * d) for k in range(6)] for d in (1e-4, 2e-4, 3e-4, 4e-4, 2.8e-4, 1e-3)]
    series += [[xs[rng.int(0, len(xs) - 1)] if rng.unit() < 0.2 else R(rng.uniform(-1, 1)) for _ in range(5)] for _ in range(80)]
    for s in series:
        r = affective_lag1(s)
        m.row("lag1_autocorrelation", "B", vt(s), [g.NONE if r is None else TIER.tok(r)])
    m.row("AffectiveMetrics::zero", "A", [], vt([0.0] * 4))

    def doc(v):
        return "{" + ",".join(f'"{f}":' + TIER.json_text(x) for f, x in zip(AFFECTIVE_FIELDS, v)) + "}"
    docs = []
    for v in [[3.0, 1.5, R(0.7), R(0.3)], [NAN, INF, -0.0, TIER.max]] + [[R(rng.uniform(-1, 6)) for _ in range(4)] for _ in range(30)]:
        m.row("AffectiveMetrics::to_json", "A", vt(v), [g.s(doc(v))])
        docs.append(doc(v))
    d0 = docs[0]
    docs += [d0.replace("1.5", "1e39"), d0.replace("1.5", '"1"'), d0.replace('"inertia":0.7,', ""), d0.replace("{", '{"x":[],', 1),
             "[1,2,3,4]", "[1,2,3]", "{}", "null", ""]
    for d in docs:
        try:
            out = vt([json_f32(x) for x in json_struct_value(json_doc(d.encode()), AFFECTIVE_FIELDS)])
        except JsonRefused:
            out = [g.err("Deserialize")]
        m.row("AffectiveMetrics::from_json", "A", [g.s(d)], out)
    return m


# ── proximity (M5 part 5) ──

FALLOFFS = ("Step", "Linear", "Exponential")


def falloff_intensity(k, d, r):
    """`Falloff::intensity(distance, radius)` (proximity.rs:33): 0.0 for a NaN, a radius not above 0 and a distance at or
    past it; 1.0 at 0 or behind; else 1.0, `1 - d / r` or `(-3 d / r).exp()`, the exponential correctly rounded."""
    if r != r or d != d or r <= 0.0 or d >= r:
        return 0.0
    if d <= 0.0 or k == 0:
        return 1.0
    R = TIER.rnd
    if k == 1:
        return R(1.0 - div32(d, r))
    return TIER.exp(div32(R(-3.0 * d), r))


def rule_hit(rule, tag, d):
    """What `evaluate(tag, d)` gives a rule (proximity.rs:113), (tag, radius, falloff, trigger's name, its responses):
    its intensity, or None for another place or less than f32's epsilon."""
    x = falloff_intensity(rule[2], d, rule[1])
    return None if rule[0] != tag or x != x or x < TIER.eps else x


def proximity_rows():
    """tests/golden/proximity.tsv. A rule's tokens: its tag `s:`, radius, falloff `i:`, its trigger's name `s:` and
    responses (how many `i:`, then each emotion `i:` and intensity). Class C (one binary32 exponential, correctly
    rounded, 0 ulp): `Falloff::intensity`; `evaluate` and `evaluate_many` on a system (how many rules `i:`, each, then
    the places' tags and distances), one float for each place and rule: the hit's intensity, 0.0 for none. Class A: the
    hits themselves as JSON, on rules without an exponential; `remove_location`; Falloff; the JSON both ways."""
    m = tier_module("proximity")
    rng = Rng(SEED + 3400)
    R = TIER.rnd
    emos = enum_variants("mood/types", "Emotion")
    if enum_variants("proximity", "Falloff") != list(FALLOFFS):
        raise SystemExit("gen: proximity: Falloff's variants are not the transcribed ones")
    disp = display_table("proximity", "Falloff")
    for i, v in enumerate(FALLOFFS):
        m.row("Falloff::to_string", "A", [g.i(i)], [g.s(disp[v])])
        m.row("Falloff::to_json", "A", [g.i(i)], [g.s(f'"{v}"')])
        for j in range(3):
            m.row("Falloff::eq", "A", [g.i(i), g.i(j)], [g.b(i == j)])
    for d in unit_docs(FALLOFFS):
        try:
            out = [g.e("Falloff", FALLOFFS[json_unit(json_doc(d), list(FALLOFFS))])]
        except JsonRefused:
            out = [g.NONE]
        m.row("Falloff::from_json", "A", [g.sb(d)], out)
    xs = list(TIER.specials()) + [10.0, -5.0, 5.0, 20.0, TIER.next_down(10.0), TIER.next_up(10.0), R(1e-3), R(1e30)]
    pairs = [(d, r) for d in xs for r in xs]
    pairs += [(R(r * rng.uniform(0, 1.05)), r) for r in (R(rng.log_uniform(-3, 4)) for _ in range(300))]
    for d, r in pairs:
        for k in range(3):
            m.row("Falloff::intensity", "C", [g.i(k), TIER.tok(d), TIER.tok(r)], [TIER.tok(falloff_intensity(k, d, r))])
    lossy = text_ref.from_utf8_lossy
    tags = [b"tavern", b"graveyard", b"", "caf\u00e9".encode(), b"\xff", "\ufffd".encode(), b"a place with a longer name, 36 long"]

    def draw(n, kinds):
        return (tags[rng.int(0, 6)], xs[rng.int(0, len(xs) - 1)] if rng.unit() < 0.15 else R(rng.uniform(1, 40)),
                rng.int(0, kinds - 1), f"trigger {n}".encode(),
                [(rng.int(0, 5), R(rng.uniform(-1, 1))) for _ in range(rng.int(0, 3))])

    def rt(r):
        return [g.sb(r[0]), TIER.tok(r[1]), g.i(r[2]), g.sb(r[3]), g.i(len(r[4]))] + [t for e, x in r[4] for t in (g.i(e), TIER.tok(x))]

    def st(rules):
        return [g.i(len(rules))] + [t for r in rules for t in rt(r)]

    def place(rules):
        tag = rules[rng.int(0, len(rules) - 1)][0] if rng.unit() < 0.8 else tags[rng.int(0, 6)]
        return tag, xs[rng.int(0, len(xs) - 1)] if rng.unit() < 0.2 else R(rng.uniform(-2, 40))

    def hits(rules, where):
        return [(r, rule_hit((lossy(r[0]),) + r[1:], lossy(w), d)) for w, d in where for r in rules]
    for n in range(260):
        rules = [draw(k, 3) for k in range(rng.int(1, 10))]
        where = [place(rules) for _ in range(1 if n % 2 else rng.int(1, 5))]
        m.row("ProximitySystem::evaluate" if n % 2 else "ProximitySystem::evaluate_many", "C",
              st(rules) + [t for w, d in where for t in (g.sb(w), TIER.tok(d))],
              [TIER.tok(0.0 if x is None else x) for _, x in hits(rules, where)])

    def jt(r):
        return trigger_json(r[3], r[4], emos)

    def jr(r):
        return ('{"location_tag":' + json_ref.serde_string(lossy(r[0])) + ',"radius":' + TIER.json_text(r[1])
                + ',"trigger":' + jt(r) + f',"falloff":"{FALLOFFS[r[2]]}"}}')

    def jh(r, x):
        return ('{"location_tag":' + json_ref.serde_string(lossy(r[0])) + ',"trigger":' + jt(r) + ',"intensity":'
                + TIER.json_text(x) + "}")

    def js(rules):
        return '{"rules":[' + ",".join(map(jr, rules)) + "]}"
    for n in range(120):
        rules = [draw(k, 2) for k in range(rng.int(1, 7))]
        where = [place(rules) for _ in range(rng.int(1, 3))]
        text = "[" + ",".join(jh(r, x) for r, x in hits(rules, where) if x is not None) + "]"
        if len(text) <= 4000:
            m.row("ProximitySystem::hits", "A", st(rules) + [t for w, d in where for t in (g.sb(w), TIER.tok(d))], [g.s(text)])
        left, gone = rules, []
        drops = [tags[rng.int(0, 6)] for _ in range(rng.int(0, 3))]
        for w in drops:
            keep = [r for r in left if lossy(r[0]) != lossy(w)]
            gone.append(len(left) - len(keep))
            left = keep
        m.row("ProximitySystem::remove_location", "A", st(rules) + [g.sb(w) for w in drops],
              [g.i(x) for x in gone] + [g.s(js(left))])

    def read(fn, d, f):
        try:
            out = [g.s(f(json_doc(d.encode())))]
        except JsonRefused:
            out = [g.err("Deserialize")]
        m.row(fn, "A", [g.s(d)], out, "its own text again")

    def vr(v):
        tag, r, tr, k = json_struct_value(v, ["location_tag", "radius", "trigger", "falloff"])
        if not isinstance(tag, str):
            raise JsonRefused("a tag that is no string")
        name, resp = json_trigger_value(tr, emos)
        return tag.encode(), json_f32(r), json_unit(k, list(FALLOFFS)), name.encode(), resp

    def vh(v):
        tag, tr, x = json_struct_value(v, ["location_tag", "trigger", "intensity"])
        if not isinstance(tag, str):
            raise JsonRefused("a tag that is no string")
        name, resp = json_trigger_value(tr, emos)
        return jh((tag.encode(), 0.0, 0, name.encode(), resp), json_f32(x))

    def vs(v):
        rs_, = json_struct_value(v, ["rules"])
        if not isinstance(rs_, list):
            raise JsonRefused("rules that are no array")
        return js([vr(x) for x in rs_])
    r0 = (b"tavern", 20.0, 1, b"warmth", [(0, R(0.2)), (3, R(0.15))])
    j0, h0 = jr(r0), jh(r0, 0.75)
    for d in [jr(draw(n, 3)) for n in range(40)] + [
            j0, j0.replace("20.0", "1e39"), j0.replace("20.0", "null"), j0.replace('"tavern"', "1"), j0.replace("Linear", "linear"),
            j0.replace('"Linear"', '{"Step":null}'), j0.replace('"warmth"', "null"), j0.replace('["Joy",0.2]', '["Joy"]'),
            j0.replace(',"falloff":"Linear"', ""), j0.replace("{", '{"x":1,', 1), '["t",1,["n",[]],"Step"]', '["t",1,["n",[]]]',
            "{}", "null", ""]:
        read("ProximityRule::from_json", d, lambda v: jr(vr(v)))
    for d in [jh(draw(n, 3), R(rng.uniform(0, 1))) for n in range(30)] + [
            h0, h0.replace("0.75", "7"), h0.replace("0.75", "null"), h0.replace(',"intensity":0.75', ""), '["t",["n",[]],0.5]',
            '["t",["n",[]]]', "{}", "null", ""]:
        read("ProximityHit::from_json", d, vh)
    for d in [js([draw(k, 3) for k in range(n % 6)]) for n in range(40)] + [
            f'{{"rules":[{j0},{j0}]}}', f'{{"rules":[{j0},1]}}', f"[[{j0}]]", '{"rules":null}', "[]", "{}", "null", ""]:
        read("ProximitySystem::from_json", d, vs)
    return m


# ── reasoning (M5 part 5) ──

# strategy_description's texts (reasoning.rs:111-129), transcribed.
REASONING_TEXT = {
    "Analytical":
        "Approach problems methodically: gather evidence, identify assumptions, evaluate options "
        "systematically before deciding",
    "Intuitive":
        "Trust pattern recognition and gut instincts: make rapid assessments, embrace uncertainty, "
        "iterate quickly",
    "Empathetic":
        "Consider perspectives of all stakeholders: seek consensus, weigh emotional impact, build on "
        "others' input",
    "Systematic":
        "Follow structured processes: break problems into steps, document reasoning, maintain "
        "independence in analysis",
    "Creative":
        "Explore unconventional solutions: draw analogies, question constraints, generate many "
        "options before converging",
}
# compute_scores' pairs (reasoning.rs:66-72), in ReasoningStrategy's order.
REASONING_PAIRS = (("Analytical", "Precision", "Skepticism"), ("Intuitive", "Creativity", "RiskTolerance"),
                   ("Empathetic", "Empathy", "Warmth"), ("Systematic", "Precision", "Autonomy"),
                   ("Creative", "Creativity", "Curiosity"))


def reasoning_rows():
    """tests/golden/reasoning.tsv, class A but for the scores' sums (B), from a profile's 15 levels `i:`:
    `select_reasoning_strategy`; `reasoning_scores`, (strategy `i:`, score) pairs, the highest first and equal ones in
    the enum's order; `compose_reasoning_prompt`'s bytes. And ReasoningStrategy's Display, description, `==` and JSON."""
    m = tier_module("reasoning")
    rng = Rng(SEED + 3500)
    names = transcribed_variants("reasoning", "ReasoningStrategy", tuple(x[0] for x in REASONING_PAIRS))
    disp = display_table("reasoning", "ReasoningStrategy")
    kinds = enum_variants("traits/kind", "TraitKind")
    for i, v in enumerate(names):
        m.row("ReasoningStrategy::to_string", "A", [g.i(i)], [g.s(disp[v])])
        m.row("ReasoningStrategy::to_json", "A", [g.i(i)], [g.s(f'"{v}"')])
        m.row("strategy_description", "A", [g.i(i)], [g.s(REASONING_TEXT[v])])
        for j in range(5):
            m.row("ReasoningStrategy::eq", "A", [g.i(i), g.i(j)], [g.b(i == j)])
    for d in unit_docs(names):
        try:
            out = [g.e("ReasoningStrategy", names[json_unit(json_doc(d), names)])]
        except JsonRefused:
            out = [g.NONE]
        m.row("ReasoningStrategy::from_json", "A", [g.sb(d)], out)
    profs = [[k] * 15 for k in range(5)] + [[4 if j == k else 2 for j in range(15)] for k in range(15)]
    profs += [[0 if j == k else 2 for j in range(15)] for k in range(15)] + [p["levels"] for p in preset_defs()]
    profs += [[rng.int(0, 4) for _ in range(15)] for _ in range(300)]
    profs += [[rng.int(1, 3) for _ in range(15)] for _ in range(100)]
    for lv in profs:
        s = [TIER.rnd(sum(trait_level_numeric(lv[kinds.index(k)]) / 2.0 for k in x[1:])) for x in REASONING_PAIRS]
        order = sorted(range(5), key=lambda k: -s[k])
        best = s.index(max(s))
        ins = [g.i(x) for x in lv]
        m.row("select_reasoning_strategy", "A", ins, [g.i(best)])
        m.row("reasoning_scores", "B", ins, [t for k in order for t in (g.i(k), TIER.tok(s[k]))])
        m.row("compose_reasoning_prompt", "A", ins, [g.s("## Reasoning Style\n\n- " + REASONING_TEXT[names[best]] + "\n")])
    return m


# ── eq (M5 part 6) ──

EQ_BRANCHES = ("Perception", "Facilitation", "Understanding", "Management")
EQ_LEVELS = ("Minimal", "Low", "Average", "High", "Exceptional")


def fixed32(x, prec):
    """Rust's `{:.prec}` of a binary32."""
    return "NaN" if x != x else text_ref.fixed(float(x), prec, TIER.width)


def eq_overall(s):
    """`overall()` (eq.rs:81): the four scores by 0.15, 0.20, 0.30 and 0.35, summed left to right."""
    R, L = TIER.rnd, lit32
    v = R(s[0] * L("0.15"))
    for x, w in zip(s[1:], ("0.20", "0.30", "0.35")):
        v = R(v + R(x * L(w)))
    return v


def eq_level(x):
    """`level()`'s classifier (eq.rs:115) of the overall score, as EqLevel's index."""
    return next((4 - k for k, th in enumerate(("0.8", "0.6", "0.4", "0.2")) if x >= lit32(th)), 0)


def eq_prompt(s, names):
    """`compose_eq_prompt(&eq)` (eq.rs:273)."""
    v = eq_overall(s)
    out = f"## Emotional Intelligence\n\n- Overall EQ: {names[eq_level(v)]} ({fixed32(TIER.rnd(v * 100.0), 0)}%)\n"
    labels = ("limited", "developing", "moderate", "strong", "exceptional")
    return out + "".join(f"- {b.lower()}: {labels[eq_level(x)]}\n" for b, x in zip(EQ_BRANCHES, s))


def eq_rows():
    """tests/golden/eq.tsv. A profile's tokens: its four scores. Class B: `readers`, the overall score, its level and the six
    bonuses, with each threshold reached by one score and by the overall, and its neighbours; `eq_from_personality` over the
    seven traits it reads. Class A: EqBranch and EqLevel; `with_scores`, `set` and `get`; the prompt, every byte; the
    JSON both ways, each score read as Normalized01 reads one."""
    m = tier_module("eq")
    rng = Rng(SEED + 3600)
    R, L = TIER.rnd, lit32
    for name, want in (("EqBranch", EQ_BRANCHES), ("EqLevel", EQ_LEVELS)):
        vs = transcribed_variants("eq", name, want)
        disp = display_table("eq", name)
        for i, v in enumerate(vs):
            m.row(name + "::to_string", "A", [g.i(i)], [g.s(disp[v])])
            m.row(name + "::to_json", "A", [g.i(i)], [g.s(f'"{v}"')])
            for j in range(len(vs)):
                m.row(name + "::eq", "A", [g.i(i), g.i(j)], [g.b(i == j)])
        for d in unit_docs(vs):
            try:
                out = [g.e(name, vs[json_unit(json_doc(d), vs)])]
            except JsonRefused:
                out = [g.NONE]
            m.row(name + "::from_json", "A", [g.sb(d)], out)
    levels = display_table("eq", "EqLevel")
    levels = [levels[v] for v in EQ_LEVELS]

    def vt(v):
        return [TIER.tok(x) for x in v]

    def n01(v):
        return [newtype_new(x, 0.0, 1.0) for x in v]
    xs = list(TIER.specials()) + edge32("0.2", "0.4", "0.6", "0.8", "1.0")
    m.row("EqProfile::default", "A", [], vt([0.5] * 4))
    sets = [[0.5] * 4, [1.0] * 4, [0.0] * 4, [L("0.9"), L("0.7"), L("0.8"), L("0.6")], [L("0.8"), L("0.6"), L("0.7"), L("0.9")]]
    for n, x in enumerate(xs):
        v = [xs[(n * 7 + 3) % len(xs)], R(rng.uniform(-0.5, 1.5)), xs[(n * 11 + 5) % len(xs)], R(rng.uniform(0, 1))]
        v[n % 4] = x
        m.row("EqProfile::with_scores", "A", vt(v), vt(n01(v)))
        sets.append(n01(v))
        for b in range(4):
            s = list(sets[n % len(sets)])
            s[b] = newtype_new(x, 0.0, 1.0)
            m.row("EqProfile::set", "A", vt(sets[n % len(sets)]) + [g.i(b), TIER.tok(x)], vt(s) + [TIER.tok(s[b])])
    for th in ("0.2", "0.4", "0.6", "0.8"):
        for x in near32(L(th), 8):
            sets += [[x] * 4] + [[x if j == k else 0.5 for j in range(4)] for k in range(4)]
        for d in near32(L(th), 4):
            sets.append(n01([0.0, 0.0, 0.0, div32(d, L("0.35"))]) if float(th) < 0.35 else n01([1.0, 1.0, 1.0, div32(R(d - L("0.65")), L("0.35"))]))
    sets += [[R(rng.uniform(0, 1)) for _ in range(4)] for _ in range(300)]
    for s in sets:
        v, mg = eq_overall(s), s[3]
        m.row("EqProfile::readers", "B", vt(s), [TIER.tok(v), g.i(eq_level(v))] + vt(
            [R(0.5 + s[0]), R(0.5 + s[1]), R(0.5 + mg), R(L("0.8") + R(mg * L("0.7"))), R(mg * 0.5), R(0.5 + s[2])]))
        m.row("compose_eq_prompt", "A", vt(s), [g.s(eq_prompt(s, levels))])
    tr = [[k] * 7 for k in range(5)] + [[4 if j == k else 2 for j in range(7)] for k in range(7)]
    tr += [[0 if j == k else 2 for j in range(7)] for k in range(7)] + [[rng.int(0, 4) for _ in range(7)] for _ in range(400)]
    for lv in tr:
        e, cu, cr, co, pa, pe, fo = (trait_level_numeric(x) / 2.0 for x in lv)

        def score(v):
            return newtype_new(rclamp(R(R(v + 1.0) / 2.0), 0.0, 1.0), 0.0, 1.0)
        out = [score(R(R(e + cu) / 2.0)), score(R(R(cr + co) / 2.0)), score(R(R(R(e + pa) + pe) / 3.0)),
               score(R(R(R(pa + co) + fo) / 3.0))]
        m.row("eq_from_personality", "B", [g.i(x) for x in lv], vt(out))
    fields = [b.lower() for b in EQ_BRANCHES]

    def doc(v):
        return "{" + ",".join(f'"{f}":' + TIER.json_text(x) for f, x in zip(fields, v)) + "}"
    docs = []
    for s in sets[::7]:
        m.row("EqProfile::to_json", "A", vt(s), [g.s(doc(s))])
        docs.append(doc(s))
    d0 = doc([0.5, 0.25, 0.75, 1.0])
    docs += [d0.replace("0.25", x) for x in ("7.5", "-1", "1e39", "-0.0", "null", '"1"')]
    docs += [d0.replace('"facilitation":0.25,', ""), d0.replace("{", '{"x":[],', 1), "[1,2,-3,0.4]", "[1,2,3]", "{}", "null", ""]
    for d in docs:
        try:
            out = vt(n01([json_f32(x) for x in json_struct_value(json_doc(d.encode()), fields)]))
        except JsonRefused:
            out = [g.err("Deserialize")]
        m.row("EqProfile::from_json", "A", [g.s(d)], out)
    return m


# ── display_rules (M5 part 6) ──

# DisplayRule (display_rules.rs:26): each variant and its fields, transcribed; the last is an f32, the others Emotions.
DISPLAY_RULES = (("Amplify", ("target", "factor")), ("DeAmplify", ("target", "factor")),
                 ("Mask", ("source", "replacement", "replacement_intensity")), ("Neutralize", ()),
                 ("Qualify", ("qualifier", "intensity")))
# The five preset contexts (display_rules.rs:194-281): (name, its rules as (variant, emotions, number)).
DISPLAY_PRESETS = (
    ("professional", (("DeAmplify", ("Frustration",), "0.3"), ("DeAmplify", ("Arousal",), "0.5"), ("Qualify", ("Trust",), "0.1"))),
    ("formal", (("DeAmplify", ("Joy",), "0.6"), ("DeAmplify", ("Arousal",), "0.3"), ("DeAmplify", ("Frustration",), "0.2"))),
    ("celebration", (("Amplify", ("Joy",), "1.5"), ("Amplify", ("Arousal",), "1.3"), ("Amplify", ("Trust",), "1.2"))),
    ("mourning", (("Mask", ("Joy", "Trust"), "0.1"), ("DeAmplify", ("Arousal",), "0.3"))),
    ("adversarial", (("Mask", ("Trust", "Dominance"), "0.4"), ("DeAmplify", ("Joy",), "0.4"), ("Amplify", ("Dominance",), "1.5"))),
)


def rule_apply(v, r):
    """`apply_single_rule(&mut expressed, &rule)` (display_rules.rs:125), r = (variant, its emotions, its number)."""
    k, es, x = r
    if k == 3:
        for e in range(6):
            v = mood_set(v, e, 0.0)
        return v
    if not math.isfinite(x):
        return v
    if k == 0:
        return mood_set(v, es[0], TIER.rnd(v[es[0]] * rmax(x, 0.0)))
    if k == 1:
        return mood_set(v, es[0], TIER.rnd(v[es[0]] * rclamp(x, 0.0, 1.0)))
    if k == 2:
        return mood_set(mood_set(v, es[0], 0.0), es[1], rclamp(x, -1.0, 1.0))
    return mood_nudge(v, es[0], x)


def rule_text(r, disp):
    """DisplayRule's Display (display_rules.rs:45)."""
    k, es, x = r
    n = [disp[e] for e in es]
    return (f"amplify {n[0]} \u00d7{fixed32(x, 1)}" if k == 0 else f"de-amplify {n[0]} \u00d7{fixed32(x, 1)}" if k == 1
            else f"mask {n[0]} \u2192 {n[1]}" if k == 2 else "neutralize" if k == 3 else f"qualify with {n[0]} ({fixed32(x, 2)})")


def rule_json(r, emos):
    name, fields = DISPLAY_RULES[r[0]]
    if not fields:
        return f'"{name}"'
    vals = [f'"{emos[e]}"' for e in r[1]] + [TIER.json_text(r[2])]
    return f'{{"{name}":{{' + ",".join(f'"{f}":{v}' for f, v in zip(fields, vals)) + "}}"


def json_rule_value(v, emos):
    """serde's reading of a DisplayRule, as json_strat_value's: Neutralize a unit variant, the others structs."""
    names = [n for n, _ in DISPLAY_RULES]
    name, val = json_member(v)
    if isinstance(v, str) or (name is not None and val is None):
        if json_unit(v, names) != 3:
            raise JsonRefused("a struct variant without its fields")
        return 3, (), 0.0
    if name is None:
        raise JsonRefused("not one variant")
    if name not in names or name == "Neutralize":
        raise JsonRefused("an unknown variant, or a unit variant with a payload")
    k = names.index(name)
    fs = json_struct_value(val, list(DISPLAY_RULES[k][1]))
    return k, tuple(json_unit(x, emos) for x in fs[:-1]), json_f32(fs[-1])


def rule_toks(r):
    """A rule's tokens: its index `i:`, its two emotions `i:` or `n:`, its number."""
    es = list(r[1]) + [None] * (2 - len(r[1]))
    return [g.i(r[0])] + [g.NONE if e is None else g.i(e) for e in es] + [TIER.tok(r[2])]


def display_rules_rows():
    """tests/golden/display_rules.tsv. A rule's tokens: rule_toks'. Class T: `apply_display_rules`, a context's rules on a
    shown mood of any kind, the mood after each rule. Class B: `cultural_distortion`. Class A: DisplayRule's text, JSON and
    `==`; CulturalContext's text and JSON; the five presets."""
    m = tier_module("display_rules")
    rng = Rng(SEED + 3700)
    R = TIER.rnd
    emos = enum_variants("mood/types", "Emotion")
    disp = display_table("mood/types", "Emotion")
    disp = [disp[e] for e in emos]
    if enum_variants("display_rules", "DisplayRule") != [n for n, _ in DISPLAY_RULES]:
        raise SystemExit("gen: display_rules: DisplayRule's variants are not the transcribed ones")
    xs = list(TIER.specials()) + edge32("1.0", "0.1") + [R(x) for x in (0.3, 1.5, 10.0, -5.0, 0.25, 0.35, 0.125, 0.375, 1e10)]

    def vt(v):
        return [TIER.tok(x) for x in v]

    def draw(wild):
        k = rng.int(0, 4)
        es = tuple(rng.int(0, 5) for _ in DISPLAY_RULES[k][1][:-1])
        x = xs[rng.int(0, len(xs) - 1)] if wild else R(rng.uniform(-0.5, 2))
        return k, es, x if k != 3 else 0.0
    rules = [draw(True) for _ in range(260)] + [draw(False) for _ in range(200)] + [(3, (), 0.0)]
    for n, r in enumerate(rules):
        m.row("DisplayRule::to_string", "A", rule_toks(r), [g.s(rule_text(r, disp))])
        m.row("DisplayRule::to_json", "A", rule_toks(r), [g.s(rule_json(r, emos))])
        q = r if n % 3 == 0 else rules[(n * 7) % len(rules)] if n % 3 == 1 else (r[0], r[1], xs[n % len(xs)] if r[0] != 3 else 0.0)
        m.row("DisplayRule::eq", "A", rule_toks(r) + rule_toks(q), [g.b(r[0] == q[0] and r[1] == q[1] and r[2] == q[2])])
    moods = mood_vectors(rng, 60)
    for n in range(300):
        v, rs_ = moods[(n * 3) % len(moods)], [draw(n % 2 == 0) for _ in range(rng.int(1, 8))]
        ins, out, cur = vt(v), [], v
        for r in rs_:
            cur = rule_apply(cur, r)
            ins += rule_toks(r)
            out += vt(cur)
        m.row("apply_display_rules", "T", ins, out)
        m.row("cultural_distortion", "B", vt(v) + vt(cur), [TIER.tok(suppression_gap(v, cur))])
    for n, v in enumerate(moods):
        w = moods[(n * 5 + 1) % len(moods)]
        m.row("cultural_distortion", "B", vt(v) + vt(w), [TIER.tok(suppression_gap(v, w))])

    def ctx(name, rs_):
        return '{"name":' + json_ref.serde_string(name) + ',"rules":[' + ",".join(rule_json(r, emos) for r in rs_) + "]}"
    names = [n for n, _ in DISPLAY_RULES]
    presets = []
    for i, (name, rs_) in enumerate(DISPLAY_PRESETS):
        rs_ = [(names.index(k), tuple(emos.index(e) for e in es), lit32(x)) for k, es, x in rs_]
        presets.append((name, rs_))
        m.row("preset", "A", [g.i(i)], [g.s(ctx(name, rs_)), g.s(f"{name} ({len(rs_)} rules)")])
        for v in moods[::9]:
            cur = v
            for r in rs_:
                cur = rule_apply(cur, r)
            m.row("preset::apply", "T", [g.i(i)] + vt(v), vt(cur))
    lossy = text_ref.from_utf8_lossy
    for n in range(60):
        name = [b"custom", b"", "f\u00eate \"x\"".encode(), b"\xffn"][n % 4]
        rs_ = [draw(n % 2 == 0) for _ in range(n % 13)]
        m.row("CulturalContext::to_json", "A", [g.sb(name)] + [x for r in rs_ for x in rule_toks(r)],
              [g.s(ctx(lossy(name), rs_)), g.s(f"{lossy(name)} ({len(rs_)} rules)")])

    def read(fn, d, f):
        try:
            out = f(json_doc(d.encode()))
        except JsonRefused:
            out = [g.err("Deserialize")]
        m.row(fn, "A", [g.s(d)], out)
    mk, am = '{"Mask":{"source":"Joy","replacement":"Trust","replacement_intensity":0.5}}', '{"Amplify":{"target":"Joy","factor":1.5}}'
    docs = [rule_json(r, emos) for r in rules[::9]] + [
        mk, am, '{"Neutralize":null}', '{"Neutralize":{}}', '"Mask"', '{"Mask":null}', '"neutralize"', '{"Mask":["Joy","Trust",0.5]}',
        '{"Mask":["Joy","Trust"]}', mk.replace("Trust", "trust"), mk.replace('"source":"Joy",', ""), mk.replace("0.5", "null"),
        mk.replace("0.5", "1e39"), mk.replace('"Trust"', '{"Trust":null}'), am.replace("Amplify", "DeAmplify"),
        am.replace("Amplify", "Qualify"), am.replace("factor", "x"), '{"Qualify":{"qualifier":"Trust","intensity":0.1}}',
        '{"Amplify":["Joy",2]}', '{"Amplify":{},"Mask":{}}', '{"Other":{}}', "{}", "[]", "null", "1", ""]
    for d in docs:
        read("DisplayRule::from_json", d, lambda v: rule_toks(json_rule_value(v, emos)))

    def vc(v):
        name, rs_ = json_struct_value(v, ["name", "rules"])
        if not isinstance(name, str) or not isinstance(rs_, list):
            raise JsonRefused("a field of another type")
        return [g.s(ctx(name, [json_rule_value(x, emos) for x in rs_]))]
    c0 = ctx(*presets[3])
    for d in [ctx(*x) for x in presets] + [ctx(f"c{n}", [draw(False) for _ in range(n)]) for n in range(20)] + [
            c0.replace('"mourning"', "null"), c0.replace("Mask", "mask"), c0.replace('"rules"', '"r"'), c0.replace("{", '{"x":1,', 1),
            '["n",[]]', '["n"]', '{"name":"n","rules":null}', '{"name":"n","rules":["Neutralize",1]}', "{}", "null", ""]:
        read("CulturalContext::from_json", d, vc)
    return m


# ── energy (M6 part 1) ──

ENERGY_FIELDS = ["energy", "fitness", "fatigue", "recovery_rate", "drain_rate", "fitness_tau", "fatigue_tau",
                 "fitness_gain", "fatigue_gain"]
ENERGY_LEVELS = ("Depleted", "Low", "Moderate", "High", "Full")


def energy_default():
    """`EnergyState::default()` (energy.rs:43), in ENERGY_FIELDS' order."""
    return [1.0, 0.0, 0.0, lit32("0.03"), lit32("0.02"), 60.0, 15.0, lit32("0.01"), lit32("0.03")]


def energy_tick(s, x):
    """`tick(exertion)` (energy.rs:75): Banister's fitness and fatigue, each `v * e^(-1 / tau) + gain * x` with the
    exponential correctly rounded at binary32, then the energy."""
    R = TIER.rnd
    e, fit, fat, rec, drain, t1, t2, g1, g2 = s
    x = rclamp(x, 0.0, 1.0) if math.isfinite(x) else 0.0
    fit, fat = (v if math.isfinite(v) else 0.0 for v in (fit, fat))
    if t1 > 0.0:
        fit = R(R(fit * TIER.exp(div32(-1.0, t1))) + R(g1 * x))
    if t2 > 0.0:
        fat = R(R(fat * TIER.exp(div32(-1.0, t2))) + R(g2 * x))
    n = R(e - R(x * drain)) if x > lit32("0.1") else R(e + R(rec * R(1.0 - x)))
    if math.isfinite(n):
        e = newtype_new(n, 0.0, 1.0)
    return [e, rclamp_or(fit, 0.0, 5.0, 0.0), rclamp_or(fat, 0.0, 5.0, 0.0)] + s[3:]


def energy_performance(fit, fat):
    """`performance()` (energy.rs:122): `1 / (1 + e^(-4 (fitness - fatigue)))`."""
    R = TIER.rnd
    return div32(1.0, R(1.0 + TIER.exp(R(-4.0 * R(fit - fat)))))


def energy_level(e):
    """`level()`'s classifier (energy.rs:129) as EnergyLevel's index."""
    return next((4 - k for k, th in enumerate(("0.9", "0.6", "0.3", "0.1")) if e >= lit32(th)), 0)


def js_text32(x):
    """A binary32 value's text once JavaScript has held it: widened, as JSON.stringify writes the Number."""
    return json_ref.js_json_number(json_ref.widen(T32.bits(T32.rnd(x))))


def energy_rows():
    """tests/golden/energy.tsv. A state's tokens: its nine f32. Class T: `tick` runs, the energy, fitness and fatigue
    after each; `session::drain` and `session::ramp`, P6-08's. Class C: `performance`. Class B: `readers`, the level, the two
    tests and the regulation's effectiveness at each threshold with its neighbours; `apply_recovery_modifier`,
    `exertion_from_mood`, `energy_from_personality`. Class A: EnergyLevel, the default, the JSON both ways, with the
    documents secureyeoman saves and those JavaScript rewrote (P4)."""
    m = tier_module("energy")
    rng = Rng(SEED + 3800)
    R, L = TIER.rnd, lit32
    names = transcribed_variants("energy", "EnergyLevel", ENERGY_LEVELS)
    disp = display_table("energy", "EnergyLevel")
    for i, v in enumerate(names):
        m.row("EnergyLevel::to_string", "A", [g.i(i)], [g.s(disp[v])])
        m.row("EnergyLevel::to_json", "A", [g.i(i)], [g.s(f'"{v}"')])
        for j in range(5):
            m.row("EnergyLevel::eq", "A", [g.i(i), g.i(j)], [g.b(i == j)])
    for d in unit_docs(names):
        try:
            out = [g.e("EnergyLevel", names[json_unit(json_doc(d), names)])]
        except JsonRefused:
            out = [g.NONE]
        m.row("EnergyLevel::from_json", "A", [g.sb(d)], out)

    def vt(v):
        return [TIER.tok(x) for x in v]
    xs = list(TIER.specials()) + edge32("0.1", "0.3", "0.6", "0.9", "1.0") + [5.0, R(1e-3), 60.0]
    m.row("EnergyState::default", "A", [], vt(energy_default()))

    def run(fn, s, ex):
        ins, out = vt(s), []
        for x in ex:
            s = energy_tick(s, x)
            out += vt(s[:3])
        m.row(fn, "T", ins + vt(ex), out, "P6-08's session on the library" if "session" in fn else "")
    run("session::drain", energy_default(), [1.0] * 60)
    run("session::ramp", energy_default(), [L("0.8") if i < 500 else 0.0 for i in range(1000)])
    for n in range(260):
        s = energy_default()
        if n % 3:
            s[0] = newtype_new(R(rng.uniform(0, 1)), 0.0, 1.0)
        if n % 4 == 1:
            s[1:] = [R(rng.uniform(0, 5)), R(rng.uniform(0, 5)), R(rng.uniform(0, 0.1)), R(rng.uniform(0, 0.1)),
                     R(rng.uniform(1, 90)), R(rng.uniform(1, 30)), R(rng.uniform(0, 0.1)), R(rng.uniform(0, 0.1))]
        if n % 4 >= 2:
            for _ in range(n % 3 + 1):
                s[rng.int(1, 8)] = xs[rng.int(0, len(xs) - 1)]
        run("EnergyState::tick", s, [xs[rng.int(0, len(xs) - 1)] if rng.unit() < 0.2 else R(rng.uniform(0, 1))
                                     for _ in range(rng.int(1, 24))])
    pairs = [(a, b) for a in xs for b in xs[::4]] + [(R(rng.uniform(0, 5)), R(rng.uniform(0, 5))) for _ in range(300)]
    pairs += [(0.0, 0.0), (R(22.0), 0.0), (0.0, R(22.2)), (0.0, R(26.0)), (R(0.001), 0.0)]
    for a, b in pairs:
        m.row("EnergyState::performance", "C", vt([a, b]), vt([energy_performance(a, b)]))
    levels = [newtype_new(x, 0.0, 1.0) for x in xs]
    levels += [x for th in ("0.1", "0.3", "0.6", "0.9") for x in near32(L(th), 8)]
    for e in levels + [R(rng.uniform(0, 1)) for _ in range(80)]:
        m.row("EnergyState::readers", "B", vt([e]), [g.i(energy_level(e)), g.b(e >= L("0.3")),
                                                    TIER.tok(R(0.5 + R(e * 0.5))), g.b(e < L("0.1"))])
    for n in range(240):
        e, rec = newtype_new(R(rng.uniform(0, 1)), 0.0, 1.0), L("0.03") if n % 3 else xs[(n * 7) % len(xs)]
        mod = xs[n % len(xs)] if n % 2 else R(rng.uniform(0.5, 1.6))
        out = e
        if math.isfinite(mod):
            v = R(e + R(rec * rmax(R(mod - 1.0), 0.0)))
            out = newtype_new(v, 0.0, 1.0) if math.isfinite(v) else e
        m.row("EnergyState::apply_recovery_modifier", "B", vt([e, rec, mod]), vt([out]))
    for v in mood_vectors(rng, 120):
        x = rclamp(div32(rsqrt(TIER, mood_dot(v, v)), rsqrt(TIER, 6.0)), 0.0, 1.0)
        m.row("exertion_from_mood", "B", vt(v), vt([x]))
    for n in range(125):
        pa, co, cu = (trait_level_numeric(x) / 2.0 for x in (n // 25, n // 5 % 5, n % 5))
        s = energy_default()
        s[3] = rclamp(R(L("0.03") + R(R(R(pa + co) / 2.0) * L("0.01"))), L("0.01"), L("0.06"))
        s[4] = rclamp(R(L("0.02") + R(cu * L("0.005"))), L("0.01"), L("0.04"))
        m.row("energy_from_personality", "B", [g.i(n // 25), g.i(n // 5 % 5), g.i(n % 5)], vt(s))

    def doc(s, js):
        kv = [(f, js_text32(x) if js else TIER.json_text(x)) for f, x in zip(ENERGY_FIELDS, s)]
        return "{" + ",".join(f'"{f}":{x}' for f, x in (sorted(kv) if js else kv)) + "}"
    states = [energy_default(), [1.0, R(1e-7), R(5e-6), TIER.max, TIER.from_bits(1), L("0.1"), -0.0, 1.0, 0.5]]
    states += [[R(rng.uniform(0, 1))] + [R(rng.uniform(0, 60)) for _ in range(8)] for _ in range(30)]
    docs = []
    for s in states:
        m.row("EnergyState::to_json", "A", vt(s), [g.s(doc(s, False))])
        docs += [doc(s, False), doc(s, True)]
    for n, x in enumerate(xs):
        s = energy_default()
        s[1 + n % 8] = x
        m.row("EnergyState::to_json", "A", vt(s), [g.s(doc(s, False))])
        docs.append(doc(s, False))
    d0 = doc(energy_default(), False)
    docs += [d0.replace('"energy":1.0', f'"energy":{x}') for x in ("1.5", "-0.5", "1e39", "-0.0", "null", '"1"')]
    docs += [d0.replace('"drain_rate":0.02,', ""), d0.replace("{", '{"x":[1],', 1), d0.replace("60.0", "1e39"),
             "[7,1,2,3,4,5,6,7,8]", "[7,1,2,3,4,5,6,7]", "{}", "null", ""]
    for d in docs:
        try:
            q = [json_f32(x) for x in json_struct_value(json_doc(d.encode()), ENERGY_FIELDS)]
            out = vt([newtype_new(q[0], 0.0, 1.0)] + q[1:])
        except JsonRefused:
            out = [g.err("Deserialize")]
        m.row("EnergyState::from_json", "A", [g.s(d)], out)
    return m


# ── circadian (M6 part 1) ──

CHRONOTYPES = ("EarlyBird", "MorningLeaning", "Neutral", "EveningLeaning", "NightOwl")
CIRCADIAN_FIELDS = ["chronotype", "primary_amplitude", "secondary_amplitude", "utc_offset_hours"]


def circadian_hour(c, t):
    """`local_hour(now)` (circadian.rs:136), c = (chronotype's index, the two amplitudes, the UTC offset): the hour of
    the day in binary64, the offset (0 when it is not finite) clamped to ±14, less the chronotype's shift, modulo 24."""
    h = float(rfc3339_ref.hour(t)) + float(rfc3339_ref.minute(t)) / 60.0 + float(rfc3339_ref.second(t)) / 3600.0
    off = rclamp(c[3], -14.0, 14.0) if math.isfinite(c[3]) else 0.0
    return rem_euclid(h + off - float(c[0] - 2), 24.0)


def circadian_alertness(c, t):
    """`alertness(now)` (circadian.rs:156): two binary64 cosines, each correctly rounded and narrowed once, then
    binary32."""
    R, h = TIER.rnd, circadian_hour(c, t)
    a = R(T64.cos(RHYTHM_TAU * (h - 10.0) / 24.0))
    b = R(-T64.cos(RHYTHM_TAU * (h - 14.0) / 12.0))
    return rclamp_or(R(R(0.5 + R(c[1] * a)) + R(c[2] * b)), 0.0, 1.0, 0.5)


def circadian_rows():
    """tests/golden/circadian.tsv. A rhythm's tokens: its chronotype `i:`, its two amplitudes and its UTC offset; a
    time's: its seconds and nanoseconds. Class C (two correctly rounded cosines, then binary32, 0 ulp): `alertness`, the mood's
    modulation and the two modifiers over every chronotype, offsets and amplitudes of every kind and any time;
    `series::alertness`, 48 hours at one-minute steps for each chronotype at one of P6-07's offsets. Class A: Chronotype
    and its shifts, the constructors, `circadian_from_personality` over every level of its four traits, the JSON both
    ways with the documents secureyeoman saves and those JavaScript rewrote (P4)."""
    m = tier_module("circadian")
    rng = Rng(SEED + 3900)
    R, L = TIER.rnd, lit32
    names = transcribed_variants("circadian", "Chronotype", CHRONOTYPES)
    disp = display_table("circadian", "Chronotype")
    for i, v in enumerate(names):
        m.row("Chronotype::to_string", "A", [g.i(i)], [g.s(disp[v])])
        m.row("Chronotype::to_json", "A", [g.i(i)], [g.s(f'"{v}"')])
        m.row("Chronotype::phase_shift_hours", "A", [g.i(i)], [TIER.tok(float(i - 2))])
        for j in range(5):
            m.row("Chronotype::eq", "A", [g.i(i), g.i(j)], [g.b(i == j)])
    for d in unit_docs(names):
        try:
            out = [g.e("Chronotype", names[json_unit(json_doc(d), names)])]
        except JsonRefused:
            out = [g.NONE]
        m.row("Chronotype::from_json", "A", [g.sb(d)], out)
    c0 = (2, L("0.3"), L("0.1"), 0.0)

    def ct(c):
        return [g.i(c[0])] + [TIER.tok(x) for x in c[1:]]
    m.row("CircadianRhythm::default", "A", [], ct(c0))
    for k in range(5):
        m.row("CircadianRhythm::with_chronotype", "A", [g.i(k)], ct((k,) + c0[1:]))
    xs = list(TIER.specials()) + edge32("14.0", "1.0") + [R(5.5), R(-9.5), 1000.0, R(5.75)]
    day = 1781481600                                                                    # 2026-06-15T00:00:00Z
    times = [(day + 3600 * h, 0) for h in range(24)] + [(day + 60 * k, 0) for k in (1, 10, 11, 530, 531, 1439)]
    times += [(day + 86399, 0), (day + 86399, 1_500_000_000), (-1, 999_999_999)]
    times += [(rfc3339_ref.MIN_SECS, 0), (rfc3339_ref.MAX_SECS, 0)]
    times += [time_instant(rng, -10 ** 10, 10 ** 10) for _ in range(60)]
    cs = [(k,) + c0[1:] for k in range(5)]

    def any_c():
        return (rng.int(0, 4), *(xs[rng.int(0, len(xs) - 1)] if rng.unit() < 0.2 else R(rng.uniform(*lim))
                                 for lim in ((0, 0.6), (0, 0.4), (-16, 16))))
    for n in range(900):
        t = times[n % len(times)]
        c = cs[n % 5] if n < 500 else any_c()
        a = circadian_alertness(c, t)
        ins = ct(c) + [g.i(t[0]), g.i(t[1])]
        m.row("CircadianRhythm::alertness", "C", ins, [TIER.tok(a)])
        d = R(a - 0.5)
        v = [0.0] * 6
        for e, w in ((0, "0.1"), (4, "0.15"), (1, "0.1")):
            v = mood_set(v, e, R(d * L(w)))
        m.row("CircadianRhythm::mood_modulation", "C", ins, [TIER.tok(x) for x in v])
        m.row("CircadianRhythm::modifiers", "C", ins, [TIER.tok(R(L("0.7") + R(a * L("0.6")))),
                                                       TIER.tok(R(L("0.6") + R(a * L("0.8"))))])
    for k, off in enumerate(("-14.0", "-5.5", "0.0", "5.75", "14.0")):
        c = (k, c0[1], c0[2], L(off))
        m.row("series::alertness", "C", ct(c) + [g.i(1782043200), g.i(60), g.i(2880)],
              [TIER.tok(circadian_alertness(c, (1782043200 + 60 * j, 0))) for j in range(2880)],
              "48 hours, P6-07's on the library")
    for n in range(625):
        lv = [n // 125, n // 25 % 5, n // 5 % 5, n % 5]
        p, f, cr, ri = (trait_level_numeric(x) / 2.0 for x in lv)
        net = R(R(R(p + f) / 2.0) - R(R(cr + ri) / 2.0))
        k = 0 if net > 0.5 else 1 if net > L("0.15") else 4 if net < -0.5 else 3 if net < L("-0.15") else 2
        m.row("circadian_from_personality", "A", [g.i(x) for x in lv], ct((k,) + c0[1:]))

    def doc(c, js):
        kv = [("chronotype", f'"{names[c[0]]}"')] + [(f, js_text32(x) if js else TIER.json_text(x))
                                                    for f, x in zip(CIRCADIAN_FIELDS[1:], c[1:])]
        return "{" + ",".join(f'"{f}":{x}' for f, x in (sorted(kv) if js else kv)) + "}"
    docs = []
    for n in range(60):
        c = cs[n] if n < 5 else (rng.int(0, 4), *(xs[(n * k) % len(xs)] if n % 2 else R(rng.uniform(-1, 1))
                                                 for k in (1, 3, 7)))
        m.row("CircadianRhythm::to_json", "A", ct(c), [g.s(doc(c, False))])
        docs += [doc(c, False), doc(c, True)]
    d0 = doc(c0, False)
    docs += [d0.replace("Neutral", "neutral"), d0.replace('"Neutral"', '{"NightOwl":null}'), d0.replace("0.3", "null"),
             d0.replace("0.3", "1e39"), d0.replace('"primary_amplitude":0.3,', ""), d0.replace("{", '{"x":1,', 1),
             '["NightOwl",1,2,3]', '["NightOwl",1,2]', "{}", "null", ""]
    for d in docs:
        try:
            v = json_struct_value(json_doc(d.encode()), CIRCADIAN_FIELDS)
            out = ct((json_unit(v[0], names),) + tuple(json_f32(x) for x in v[1:]))
        except JsonRefused:
            out = [g.err("Deserialize")]
        m.row("CircadianRhythm::from_json", "A", [g.s(d)], out)
    return m


# ── flow (M6 part 2) ──

FLOW_PHASES = ("Inactive", "Building", "Active", "Disrupted")
FLOW_FIELDS = ["phase", "accumulator", "flow_duration", "interest_threshold", "frustration_ceiling", "arousal_floor",
               "arousal_ceiling", "dominance_floor", "energy_threshold", "alertness_threshold", "build_rate",
               "entry_threshold"]
FLOW_CONDITIONS = ["interest_met", "frustration_met", "arousal_met", "dominance_met", "energy_met", "alertness_met"]


def flow_default():
    """`FlowState::default()` (flow.rs:83), in FLOW_FIELDS' order, the phase its index."""
    return [0, 0.0, 0] + [lit32(x) for x in ("0.4", "0.3", "0.1", "0.7", "0.1", "0.3", "0.3", "0.05")] + [1.0]


def flow_conditions(s, v, energy, alertness):
    """`check_conditions(mood, energy, alertness)` (flow.rs:171) on `effective_thresholds` (:131): a threshold that is a
    NaN is its default's, the others are held to the range of what they gate; an inverted arousal band is swapped."""
    d = flow_default()
    t = [rclamp_or(s[3 + k], -1.0 if k < 5 else 0.0, 1.0, d[3 + k]) for k in range(7)]
    lo, hi = rmin(t[2], t[3]), rmax(t[2], t[3])
    return [v[4] >= t[0], v[5] <= t[1], v[1] >= lo and v[1] <= hi, v[2] >= t[4], energy >= t[5], alertness >= t[6]]


def flow_tick(s, v, energy, alertness):
    """`tick(mood, energy, alertness)` (flow.rs:193)."""
    ok = all(flow_conditions(s, v, energy, alertness))
    rate = s[10] if math.isfinite(s[10]) and s[10] > 0.0 else lit32("0.05")
    entry = s[11] if math.isfinite(s[11]) else 1.0
    ph, acc, dur = s[0], s[1] if math.isfinite(s[1]) else 0.0, s[2]
    if ph == 0:
        if ok:
            ph, acc = 1, rate
    elif ph == 1:
        if ok:
            acc = TIER.rnd(acc + rate)
            if acc >= entry:
                ph, dur = 2, 0
        else:
            acc, ph = 0.0, 0
    elif ph == 2:
        if ok:
            dur = min(dur + 1, 0xFFFFFFFF)
        else:
            ph, acc = 3, 0.0
    else:
        ph, dur = 0, 0
    return [ph, acc, dur] + s[3:]


def flow_readers(s):
    """`is_in_flow`, `is_building`, `build_progress`, `performance_bonus`, the drain's and the stress's modifiers."""
    R, L = TIER.rnd, lit32
    entry = s[11] if math.isfinite(s[11]) else 1.0
    prog = 0.0 if entry <= 0.0 else rclamp_or(div32(s[1], entry), 0.0, 1.0, 0.0)
    act = s[0] == 2
    bonus = R(L("1.1") + R(rmin(div32(R(float(s[2])), 60.0), 1.0) * L("0.2"))) if act else 1.0
    return [g.b(act), g.b(s[0] == 1)] + [TIER.tok(x) for x in (prog, bonus, 0.5 if act else 1.0,
                                                              L("0.3") if act else 1.0)]


def json_u32(x):
    """A parsed value as serde reads it into a `u32`: an integer token of at most 2^32 - 1."""
    if not (isinstance(x, tuple) and x[0] == "num" and re.fullmatch(r"0|[1-9][0-9]*", x[1])) or int(x[1]) >= 1 << 32:
        raise JsonRefused("no u32")
    return int(x[1])


def flow_rows():
    """tests/golden/flow.tsv. A state's tokens: its phase `i:`, its accumulator `g:`, its duration `i:`, then its nine
    settings `g:`. Class T: `tick` runs, (mood, energy, alertness) each tick, the phase, accumulator and duration after
    it; `session::entry`, P6-10.01's: the tick flow enters at each build rate from 0.020 to 0.100. Class A:
    `check_conditions` at each threshold with its neighbours and over settings of every kind, the six, whether all are
    met and how many; FlowPhase, the default, the JSON of both types both ways, with the documents secureyeoman saves
    and those JavaScript rewrote (P4). Class B: `readers`, `flow_from_personality` over every level of its traits."""
    m = tier_module("flow")
    rng = Rng(SEED + 4000)
    R, L = TIER.rnd, lit32
    names = transcribed_variants("flow", "FlowPhase", FLOW_PHASES)
    disp = display_table("flow", "FlowPhase")
    for i, v in enumerate(names):
        m.row("FlowPhase::to_string", "A", [g.i(i)], [g.s(disp[v])])
        m.row("FlowPhase::to_json", "A", [g.i(i)], [g.s(f'"{v}"')])
        for j in range(4):
            m.row("FlowPhase::eq", "A", [g.i(i), g.i(j)], [g.b(i == j)])
    for d in unit_docs(names):
        try:
            out = [g.e("FlowPhase", names[json_unit(json_doc(d), names)])]
        except JsonRefused:
            out = [g.NONE]
        m.row("FlowPhase::from_json", "A", [g.sb(d)], out)

    def st(s):
        return [g.i(s[0]), TIER.tok(s[1]), g.i(s[2])] + [TIER.tok(x) for x in s[3:]]

    def vt(v):
        return [TIER.tok(x) for x in v]
    m.row("FlowState::default", "A", [], st(flow_default()))
    good = [0.0, L("0.3"), L("0.3"), 0.0, L("0.6"), L("0.1")]
    xs = list(TIER.specials()) + edge32("0.05", "0.3", "1.0") + [2.0, R(-0.4)]

    def settings(p):
        s = flow_default()
        for k in range(3, 12):
            if rng.unit() < p:
                s[k] = xs[rng.int(0, len(xs) - 1)] if rng.unit() < 0.5 else R(rng.uniform(-1.2, 1.2))
        return s

    def inputs(p):
        v = list(good)
        for k in range(6):
            if rng.unit() < p:
                v[k] = xs[rng.int(0, len(xs) - 1)] if rng.unit() < 0.3 else R(rng.uniform(-1, 1))
        return v, *(0.5 if rng.unit() > p else xs[rng.int(0, len(xs) - 1)] for _ in range(2))

    def conds(s, v, e, al):
        c = flow_conditions(s, v, e, al)
        m.row("FlowState::check_conditions", "A", st(s) + vt(v + [e, al]),
              [g.b(x) for x in c] + [g.b(all(c)), g.i(sum(c))])
    for k, th in ((4, "0.4"), (5, "0.3"), (1, "0.1"), (1, "0.7"), (2, "0.1"), (6, "0.3"), (7, "0.3")):
        for x in near32(L(th), 8) + list(TIER.specials()):
            v = good + [0.5, 0.5]
            v[k] = x
            conds(flow_default(), v[:6], v[6], v[7])
    for _ in range(500):
        conds(settings(0.4), *inputs(0.3))

    def run(s, frames):
        ins, out = st(s), []
        for v, e, al in frames:
            s = flow_tick(s, v, e, al)
            ins += vt(v + [e, al])
            out += [g.i(s[0]), TIER.tok(s[1]), g.i(s[2])]
        m.row("FlowState::tick", "T", ins, out)
    for n in range(220):
        s = flow_default() if n % 3 == 0 else settings(0.3)
        if n % 4 == 1:
            s[0], s[1], s[2] = n % 16 // 4, xs[n % len(xs)], [0, 59, 0xFFFFFFFE, 0xFFFFFFFF][n % 4 if n % 8 < 4 else 3]
        if n % 2 == 0:
            s[10] = R(rng.uniform(0.05, 0.4))
        run(s, [inputs(0.0 if rng.unit() < 0.9 else 0.5) for _ in range(rng.int(1, 40))])
    run(flow_default(), [(good, 0.5, 0.5)] * 90 + [(good, 0.0, 0.5)] + [(good, 0.5, 0.5)] * 25)
    for r in range(20, 101):
        s, n = flow_default(), 0
        s[10] = L(f"0.{r:03d}")
        while s[0] != 2:
            s, n = flow_tick(s, good, 0.5, 0.5), n + 1
        m.row("session::entry", "T", [TIER.tok(s[10])], [g.i(n), TIER.tok(s[1])], "P6-10.01's session on the library")
    for n in range(400):
        s = flow_default()
        s[0], s[2] = n % 4, [0, 1, 29, 30, 59, 60, 61, 16777217, 0xFFFFFFFF][n % 9] if n % 2 else rng.int(0, 80)
        s[1] = xs[(n * 3) % len(xs)] if n % 5 == 0 else R(rng.uniform(-0.2, 1.4))
        if n % 3 == 0:
            s[11] = xs[(n * 7) % len(xs)]
        m.row("FlowState::readers", "B", st(s), flow_readers(s))
    for n in range(625):
        lv = [n // 125, n // 25 % 5, n // 5 % 5, n % 5]
        cu, cr, pa, co = (trait_level_numeric(x) / 2.0 for x in lv)
        s = flow_default()
        s[3] = rclamp(R(L("0.4") - R(R(R(cu + cr) / 2.0) * L("0.1"))), L("0.2"), L("0.6"))
        s[4] = rclamp(R(L("0.3") + R(pa * L("0.1"))), L("0.1"), L("0.5"))
        s[6] = rclamp(R(L("0.7") + R(co * L("0.1"))), L("0.5"), L("0.9"))
        s[10] = rclamp(R(L("0.05") + R(pa * L("0.02"))), L("0.02"), L("0.1"))
        m.row("flow_from_personality", "B", [g.i(x) for x in lv], st(s))

    def doc(s, js):
        kv = [("phase", f'"{names[s[0]]}"')]
        kv += [(f, str(x) if f == "flow_duration" else js_text32(x) if js else TIER.json_text(x))
               for f, x in zip(FLOW_FIELDS[1:], s[1:])]
        return "{" + ",".join(f'"{f}":{x}' for f, x in (sorted(kv) if js else kv)) + "}"
    docs = []
    for n in range(70):
        s = flow_default() if n < 4 else settings(0.5 if n % 2 else 0.0)
        s[0], s[2] = n % 4, [0, 42, 60, 0xFFFFFFFF, 7][n % 5]
        s[1] = R(rng.uniform(0, 1)) if n % 2 else xs[n % len(xs)]
        m.row("FlowState::to_json", "A", st(s), [g.s(doc(s, False))])
        docs += [doc(s, False), doc(s, True)]
    d0 = doc(flow_default(), False)
    docs += [d0.replace('"flow_duration":0', f'"flow_duration":{x}')
             for x in ("-1", "-0", "1.0", "4294967295", "4294967296", "1e3", "null", '"0"', "18446744073709551616")]
    docs += [d0.replace('"Inactive"', x) for x in ('"inactive"', '{"Active":null}', "0", "null")]
    docs += [d0.replace('"build_rate":0.05,', ""), d0.replace("{", '{"x":{},', 1), d0.replace("0.05", "null"),
             '["Building",1,2,3,4,5,6,7,8,9,10,11]', '["Building",1,2,3,4,5,6,7,8,9,10]', "{}", "null", ""]
    for d in docs:
        try:
            v = json_struct_value(json_doc(d.encode()), FLOW_FIELDS)
            out = st([json_unit(v[0], names), json_f32(v[1]), json_u32(v[2])] + [json_f32(x) for x in v[3:]])
        except JsonRefused:
            out = [g.err("Deserialize")]
        m.row("FlowState::from_json", "A", [g.s(d)], out)
    docs = []
    for n in range(64):
        c = [n >> k & 1 == 1 for k in range(6)]
        d = "{" + ",".join(f'"{f}":{str(x).lower()}' for f, x in zip(FLOW_CONDITIONS, c)) + "}"
        m.row("FlowConditions::to_json", "A", [g.b(x) for x in c], [g.s(d)])
        docs.append(d)
    docs += [docs[0].replace("false", x, 1) for x in ("0", "null", '"true"', "False")]
    docs += ["[true,false,true,false,true,false]", "[true,false,true,false,true]",
             docs[0].replace('"energy_met":false,', ""), docs[0].replace("{", '{"x":1,', 1), "{}", "null", ""]
    for d in docs:
        try:
            v = json_struct_value(json_doc(d.encode()), FLOW_CONDITIONS)
            if not all(isinstance(x, bool) for x in v):
                raise JsonRefused("no bool")
            out = [g.b(x) for x in v]
        except JsonRefused:
            out = [g.err("Deserialize")]
        m.row("FlowConditions::from_json", "A", [g.s(d)], out)
    return m


# ── salience (M6 part 2) ──

SALIENCE_LEVELS = ("Background", "Notable", "Significant", "Critical")


def salience_new(u, i):
    """`SalienceScore::new(urgency, importance)` (salience.rs:33)."""
    return newtype_new(u, 0.0, 1.0), newtype_new(i, 0.0, 1.0)


def salience_magnitude(s):
    """`magnitude()` (salience.rs:55): the square root of the product."""
    return rsqrt(TIER, TIER.rnd(s[0] * s[1]))


def salience_of_memory(v, x):
    """`memory_salience(memory)` (salience.rs:132), the memory's mood v and intensity x."""
    k = rclamp_or(x, 0.0, 1.0, 0.0)
    peak = 0.0
    for y in v:
        if math.isfinite(y):
            peak = rmax(peak, abs(y))
    return salience_new(TIER.rnd(abs(v[1]) * k), TIER.rnd(peak * k))


def salience_weighted(mems, th):
    """`salience_weighted_mood(memories, threshold)` (salience.rs:187)."""
    R = TIER.rnd
    sums, total = [0.0] * 6, 0.0
    for v, x in mems:
        mag = salience_magnitude(salience_of_memory(v, x))
        if mag < th:
            continue
        w = R(mag * rclamp_or(x, 0.0, 1.0, 0.0))
        if w <= 0.0:
            continue
        sums = [R(s + R(y * w)) if math.isfinite(y) else s for s, y in zip(sums, v)]
        total = R(total + w)
    out = [0.0] * 6
    if total > TIER.eps:
        for e, s in enumerate(sums):
            out = mood_set(out, e, div32(s, total))
    return out


def salience_rows():
    """tests/golden/salience.tsv. A memory's tokens: its mood's six `g:` and its intensity. Class B:
    `SalienceScore::new`, `magnitude` with the level at each threshold and its neighbours; `classify_salience` (the appraisal's desirability,
    praiseworthiness and likelihood, the deviation, the memory's intensity), `memory_salience` and
    `salience_weighted_mood` over values of every kind. Class A: `filter_salient`, each memory kept as its index and its
    score, the most salient first, equal ones in their order; SalienceLevel; the score's JSON both ways."""
    m = tier_module("salience")
    rng = Rng(SEED + 4100)
    R, L = TIER.rnd, lit32
    names = transcribed_variants("salience", "SalienceLevel", SALIENCE_LEVELS)
    disp = display_table("salience", "SalienceLevel")
    for i, v in enumerate(names):
        m.row("SalienceLevel::to_string", "A", [g.i(i)], [g.s(disp[v])])
        m.row("SalienceLevel::to_json", "A", [g.i(i)], [g.s(f'"{v}"')])
        for j in range(4):
            m.row("SalienceLevel::eq", "A", [g.i(i), g.i(j)], [g.b(i == j)])
    for d in unit_docs(names):
        try:
            out = [g.e("SalienceLevel", names[json_unit(json_doc(d), names)])]
        except JsonRefused:
            out = [g.NONE]
        m.row("SalienceLevel::from_json", "A", [g.sb(d)], out)

    def vt(v):
        return [TIER.tok(x) for x in v]
    xs = list(TIER.specials()) + edge32("1.0") + [2.0, R(-0.4)]

    def draw(lo, hi, p=0.15):
        return xs[rng.int(0, len(xs) - 1)] if rng.unit() < p else R(rng.uniform(lo, hi))
    for x in xs:
        for y in xs[::3]:
            m.row("SalienceScore::new", "B", vt([x, y]), vt(salience_new(x, y)))
    pairs = [(x, x) for th in ("0.2", "0.45", "0.75") for x in near32(L(th), 8)] + [(0.0, 0.0), (0.0, 1.0), (1.0, 1.0)]
    pairs += [(x, 1.0) for th in ("0.04", "0.2025", "0.5625") for x in near32(L(th), 8)]
    pairs += [(R(rng.uniform(0, 1)), R(rng.uniform(0, 1))) for _ in range(300)]
    pairs += [(TIER.from_bits(1), TIER.from_bits(1)), (TIER.from_bits(1), 1.0), (R(1e-30), R(1e-30))]
    for p_ in pairs:
        mag = salience_magnitude(p_)
        lv = next((3 - k for k, th in enumerate(("0.75", "0.45", "0.2")) if mag >= L(th)), 0)
        m.row("SalienceScore::readers", "B", vt(p_), [TIER.tok(mag), g.i(lv)])
    for n in range(700):
        de, pr, li, dv, mi = draw(-1, 1), draw(-1, 1), draw(0, 1), draw(0, 1), draw(0, 1)
        u = rclamp(R(R(abs(de) * li) * R(1.0 + rclamp(dv, 0.0, 1.0))), 0.0, 1.0)
        i = rclamp(R(rmax(abs(de), abs(pr)) * R(1.0 + rclamp(mi, 0.0, 1.0))), 0.0, 1.0)
        m.row("classify_salience", "B", vt([de, pr, li, dv, mi]), vt(salience_new(u, i)))

    def mem(p):
        return [draw(-1, 1, p) if rng.unit() < 0.7 else 0.0 for _ in range(6)], draw(0, 1, p)
    for _ in range(400):
        v, x = mem(0.15)
        m.row("memory_salience", "B", vt(v + [x]), vt(salience_of_memory(v, x)))
    for n in range(240):
        mems = [mem(0.05) for _ in range(rng.int(0, 12))]
        mems += [mems[k] for k in range(len(mems)) if rng.unit() < 0.3]
        th = [0.0, L("0.1"), L("0.3"), math.nan, -math.inf, 1.0][n % 6] if n % 2 else R(rng.uniform(0, 0.6))
        ins = [TIER.tok(th)] + [x for v, k in mems for x in vt(v + [k])]
        kept = [(i, salience_of_memory(v, k)) for i, (v, k) in enumerate(mems)]
        kept = sorted((x for x in kept if salience_magnitude(x[1]) >= th), key=lambda x: -salience_magnitude(x[1]))
        m.row("filter_salient", "A", ins, [g.v(len(kept))] + [y for i, s in kept for y in [g.i(i)] + vt(s)])
        m.row("salience_weighted_mood", "B", ins, vt(salience_weighted(mems, th)))
    docs, levels = [], [newtype_new(x, 0.0, 1.0) for x in xs] + [R(0.7), R(1e-7), R(0.8)]
    for n, x in enumerate(levels):
        s = (x, levels[(n * 5) % len(levels)])
        u, i = (TIER.json_text(y) for y in s)
        d = f'{{"urgency":{u},"importance":{i}}}'
        m.row("SalienceScore::to_json", "A", vt(s), [g.s(d)])
        docs += [d, f'{{"importance":{js_text32(s[1])},"urgency":{js_text32(s[0])}}}']
    docs += [f'{{"urgency":{x},"importance":0.5}}' for x in ("1.5", "-1", "1e39", "-0.0", "null", '"1"', "[1]")]
    docs += ["[0.5,2]", "[0.5]", '{"urgency":0.5}', '{"urgency":0.5,"importance":1,"x":2}', "{}", "null", ""]
    for d in docs:
        try:
            q = [json_f32(x) for x in json_struct_value(json_doc(d.encode()), ["urgency", "importance"])]
            out = vt(salience_new(*q))
        except JsonRefused:
            out = [g.err("Deserialize")]
        m.row("SalienceScore::from_json", "A", [g.s(d)], out)
    return m


# ── actr (M6 part 3) ──

LN_2 = 0.6931471805599453           # f64::consts::LN_2 (constants.cyr has it from the spec)
ACTR_FIELDS = ["entries", "links", "capacity", "decay", "recency_half_life"]


def actr_levels(e, now, decay, half):
    """`base_level`, `recency_bonus` and `activation` (actr.rs:41, :52, :61) of an entry (tag, count, first, last,
    boost): two correctly rounded logarithms and an exponential, at binary64."""
    age = rmax(now - e[2], 1.0)
    base = T64.log(float(max(e[1], 1))) - decay * T64.log(age)
    lam = LN_2 / rmax(half, 1.0)
    rec = T64.exp(-lam * rmax(now - e[3], 0.0))
    return base, rec, base + e[4] + rec


class ActrStore:
    """ActivationStore (actr.rs:85): entries [tag, count, first, last, boost], links [a, b, strength]."""

    def __init__(self, cap, decay=0.5, half=300.0):
        self.entries, self.links, self.cap, self.decay, self.half = [], [], max(cap, 1), decay, half

    def activation(self, e, now):
        return actr_levels(e, now, self.decay, self.half)[2]

    def find(self, tag):
        return next((e for e in self.entries if e[0] == tag), None)

    def rehearse(self, tag, now):
        e = self.find(tag)
        if e is not None:
            e[1], e[3] = min(e[1] + 1, 0xFFFFFFFF), now
            return
        if len(self.entries) >= self.cap:
            at = 0
            for i, x in enumerate(self.entries):
                s = self.activation(x, now)
                s = INF if s != s else s
                if i == 0 or s < least:
                    at, least = i, s
            gone = self.entries[at][0]
            self.entries[at] = self.entries[-1]
            self.entries.pop()
            self.links = [x for x in self.links if gone not in x[:2]]
        self.entries.append([tag, 1, now, now, 0.0])

    def strengthen(self, a, b, d):
        if a == b:
            return
        d = 0.0 if d != d else rclamp(d, 0.0, 1.0)
        for x in self.links:
            if (x[0] == a and x[1] == b) or (x[0] == b and x[1] == a):
                x[2] = rmin(x[2] + d * (1.0 - x[2]), 1.0)
                return
        if len(self.links) >= min(self.cap * 4, U64 - 1):
            at = 0
            for i, x in enumerate(self.links):
                if self.links[at][2] > x[2]:
                    at = i
            self.links[at] = self.links[-1]
            self.links.pop()
        self.links.append([a, b, rmin(d, 1.0)])

    def spread(self, tag, now):
        e = self.find(tag)
        if e is None:
            return
        s = rmax(self.activation(e, now), 0.0)
        if s <= 0.0 or not math.isfinite(s):
            return
        for a, b, w in self.links:
            to = b if a == tag else a if b == tag else None
            boost = s * w * 0.1
            x = self.find(to) if to is not None and math.isfinite(boost) else None
            if x is not None:
                x[4] = rclamp(x[4] + boost, 0.0, 5.0)


def actr_entry_json(e):
    f = [json_ref.f64_text(T64.bits(x)) for x in e[2:]]
    return (f'{{"tag":{json_ref.serde_string(e[0])},"count":{e[1]},"first_seen":{f[0]},"last_seen":{f[1]},'
            f'"hebbian_boost":{f[2]}}}')


def actr_link_json(x):
    return (f'{{"tag_a":{json_ref.serde_string(x[0])},"tag_b":{json_ref.serde_string(x[1])},'
            f'"strength":{json_ref.f64_text(T64.bits(x[2]))}}}')


def actr_json(s):
    return ('{"entries":[' + ",".join(map(actr_entry_json, s.entries)) + '],"links":['
            + ",".join(map(actr_link_json, s.links)) + f'],"capacity":{s.cap},"decay":'
            + json_ref.f64_text(T64.bits(s.decay)) + ',"recency_half_life":' + json_ref.f64_text(T64.bits(s.half)) + "}")


def json_f64(x):
    """A parsed value as serde reads it into an `f64`."""
    if not (isinstance(x, tuple) and x[0] == "num"):
        raise JsonRefused("no number")
    return g.from_bits(nearest_bits(x[1], 64))


def json_text(x):
    if not isinstance(x, str):
        raise JsonRefused("no string")
    return x


def json_list(x):
    if not isinstance(x, list):
        raise JsonRefused("no array")
    return x


def json_actr_entry(v):
    q = json_struct_value(v, ["tag", "count", "first_seen", "last_seen", "hebbian_boost"])
    return [json_text(q[0]), json_u32(q[1])] + [json_f64(x) for x in q[2:]]


def json_actr_link(v):
    q = json_struct_value(v, ["tag_a", "tag_b", "strength"])
    return [json_text(q[0]), json_text(q[1]), json_f64(q[2])]


def json_actr(d):
    """`serde(from = "ActivationStoreRaw")` (actr.rs:85, :106): the capacity at least 1, the entries past it and the
    links past four times it left out."""
    q = json_struct_value(json_doc(d), ACTR_FIELDS)
    es, ls = [json_actr_entry(x) for x in json_list(q[0])], [json_actr_link(x) for x in json_list(q[1])]
    s = ActrStore(json_usize(q[2]), json_f64(q[3]), json_f64(q[4]))
    s.entries, s.links = es[:s.cap], ls[:min(s.cap * 4, U64 - 1)]
    return s


def actr_rows():
    """tests/golden/actr.tsv. An entry's tokens: its tag, its count `i:`, its first and last times and its boost `f:`; a
    link's: its two tags and its strength. Class C (correctly rounded logarithms and an exponential, 0 ulp): an entry's
    `levels` over numbers of every kind; after a session, every entry's `activations` at a time and its `boosts`. Class
    A: `session`, what a run of rehearsals, links and spreading leaves, evictions and all (the store's capacity, decay
    and half-life, how many entries and links it starts with and each, then (0, tag, time), (1, tag, tag, delta) and
    (2, tag, time) steps); `retrieve_above`, the indices; the JSON of all three types both ways."""
    m = tier_module("actr")
    rng = Rng(SEED + 4200)
    lossy = text_ref.from_utf8_lossy
    xs = list(T64.specials()) + [300.0, 1e-9, 1e9, 4.0, 0.1]
    tags = [b"a", b"b", b"c", b"home", b"", "é".encode(), b"x\xffy", b"\xff", b"\xc0", b"item_7"]

    def vt(v):
        return [T64.tok(x) for x in v]

    def num(lo, hi, p=0.08):
        return xs[rng.int(0, len(xs) - 1)] if rng.unit() < p else rng.uniform(lo, hi)
    for n in range(900):
        e = ["t", [0, 1, 2, 10, 0xFFFFFFFF][n % 5] if n % 3 == 0 else rng.int(1, 400)]
        e += [num(0, 1000, 0.1), num(0, 1000, 0.1), num(0, 5, 0.1)]
        now = num(0, 4000, 0.1) if n % 4 else e[2 + n % 8 // 4]
        dc, hl = (0.5, 300.0) if n % 2 else (num(0, 1.2, 0.2), num(0, 900, 0.2))
        m.row("ActivationEntry::levels", "C", [g.i(e[1])] + vt(e[2:] + [now, dc, hl]), vt(actr_levels(e, now, dc, hl)))

    def e_toks(s):
        return [x for e in s.entries for x in [g.s(e[0]), g.i(e[1])] + vt(e[2:])]

    def l_toks(s):
        return [y for x in s.links for y in [g.s(x[0]), g.s(x[1])] + vt(x[2:])]

    def build(n):
        """A store with entries and links already in it, and the tokens that make it."""
        cap = [1, 2, 3, 5, 8, 0, U64 - 1, 1 << 61, (1 << 61) - 1, 1 << 62, 64][n % 11]
        s = ActrStore(cap, *((0.5, 300.0) if n % 3 else (num(0, 1, 0.3), num(0, 600, 0.3))))
        own = [lossy(x) for x in tags]
        names = [x for i, x in enumerate(own) if x not in own[:i]]
        for k in range(rng.int(0, min(s.cap, 5))):
            s.entries.append([names[(k * 3 + n) % len(names)], rng.int(1, 30), rng.uniform(0, 50), rng.uniform(50, 90),
                              num(0, 4)])
        s.entries = [e for i, e in enumerate(s.entries) if e[0] not in [x[0] for x in s.entries[:i]]]
        for k in range(rng.int(0, min(s.cap * 4, 6))):
            a, b = names[rng.int(0, len(names) - 1)], names[rng.int(0, len(names) - 1)]
            if all({a, b} != set(x[:2]) for x in s.links):
                s.links.append([a, b, rng.uniform(0, 1)])
        head = [g.i(word(cap))] + vt([s.decay, s.half]) + [g.i(len(s.entries)), g.i(len(s.links))]
        return s, head + e_toks(s) + l_toks(s)
    stores = []
    for n in range(330):
        s, ins = build(n)
        now = 90.0
        for _ in range(rng.int(1, 24)):
            now += rng.uniform(0, 20)
            at = now if rng.unit() > 0.04 else xs[rng.int(0, len(xs) - 1)]
            op, a, b = rng.int(0, 5), tags[rng.int(0, len(tags) - 1)], tags[rng.int(0, len(tags) - 1)]
            if op < 3:
                s.rehearse(lossy(a), at)
                ins += [g.i(0), g.sb(a)] + vt([at])
            elif op < 5:
                d = num(0, 1, 0.2)
                s.strengthen(lossy(a), lossy(b), d)
                ins += [g.i(1), g.sb(a), g.sb(b)] + vt([d])
            else:
                s.spread(lossy(a), at)
                ins += [g.i(2), g.sb(a)] + vt([at])
        body = [x for e in s.entries for x in [g.s(e[0]), g.i(e[1])] + vt(e[2:4])]
        m.row("ActivationStore::session", "A", ins, [g.v(len(s.entries))] + body + [g.v(len(s.links))] + l_toks(s))
        if s.entries:
            m.row("ActivationStore::boosts", "C", ins, vt([e[4] for e in s.entries]))
            end = now + rng.uniform(0, 100)
            acts = [s.activation(e, end) for e in s.entries]
            m.row("ActivationStore::activations", "C", ins + [g.i(3)] + vt([end]), vt(acts))
            th = [-1.0, 0.0, NAN, -INF, 1.0, sorted(acts, key=lambda x: (x != x, x))[len(acts) // 2]][n % 6]
            kept = sorted((i for i, x in enumerate(acts) if x >= th), key=lambda i: -acts[i])
            m.row("ActivationStore::retrieve_above", "A", ins + [g.i(3)] + vt([end, th]), [g.v(len(kept))]
                  + [g.i(i) for i in kept])
        stores.append((s, ins))
    docs = []
    for s, ins in stores[::6]:
        m.row("ActivationStore::to_json", "A", ins, [g.s(actr_json(s))])
        if all(math.isfinite(x) for e in s.entries for x in e[2:]) and math.isfinite(s.decay) and math.isfinite(s.half):
            docs.append(actr_json(s))
    e1, l1 = actr_entry_json(["t", 5, 1.0, 10.0, 0.3]), actr_link_json(["a", "b", 0.5])

    def sd(es, ls, cap="2", dc="0.5", hl="300.0"):
        return (f'{{"entries":[{",".join(es)}],"links":[{",".join(ls)}],"capacity":{cap},"decay":{dc},'
                f'"recency_half_life":{hl}}}')
    docs += [sd([e1] * 4, [l1] * 9, c) for c in ("0", "1", "2", "3", "18446744073709551615", "4611686018427387904",
                                                 "18446744073709551616", "-1", "1.0", "null")]
    docs += [sd([e1], [l1], dc=x) for x in ("null", "1e400", "-0.0", "7", "1e-400")]
    docs += [sd([e1.replace("5", x)], [l1]) for x in ("4294967295", "4294967296", "-1", "5.0")]
    docs += [sd([e1], [l1.replace("0.5", x)]) for x in ("1.5", "-3", "null", '"1"')]
    docs += [sd([e1.replace('"tag":"t",', "")], []), sd([], [l1.replace('"a"', "1")]), f"[[{e1}],[{l1}],3,0.5,300]",
             f"[[{e1}],[{l1}],3,0.5]", sd([], []), "{}", "null", ""]
    for d in docs:
        try:
            s = json_actr(d.encode())
            out = [g.i(word(s.cap))] + vt([s.decay, s.half]) + [g.v(len(s.entries))] + e_toks(s) + [g.v(len(s.links))]
            out += l_toks(s)
        except JsonRefused:
            out = [g.err("Deserialize")]
        m.row("ActivationStore::from_json", "A", [g.s(d)], out)
    for n, x in enumerate(xs):
        e = [lossy(tags[n % len(tags)]), [1, 0xFFFFFFFF, 0][n % 3], x, xs[(n * 7) % len(xs)], 0.25]
        m.row("ActivationEntry::to_json", "A", [g.s(e[0]), g.i(e[1])] + vt(e[2:]), [g.s(actr_entry_json(e))])
        x = [lossy(tags[n % len(tags)]), "b", x]
        m.row("HebbianLink::to_json", "A", [g.s(x[0]), g.s(x[1])] + vt(x[2:]), [g.s(actr_link_json(x))])
    for d in (e1, '["t",1,2,3,4]', '["t",1,2,3]', e1.replace("5", "1e3"), e1.replace("10.0", "null"), "{}", "null"):
        try:
            e = json_actr_entry(json_doc(d.encode()))
            out = [g.s(e[0]), g.i(e[1])] + vt(e[2:])
        except JsonRefused:
            out = [g.err("Deserialize")]
        m.row("ActivationEntry::from_json", "A", [g.s(d)], out)
    for d in (l1, '["a","b",2]', '["a","b"]', l1.replace("0.5", "true"), l1.replace('"b"', "null"), "{}", "null"):
        try:
            x = json_actr_link(json_doc(d.encode()))
            out = [g.s(x[0]), g.s(x[1])] + vt(x[2:])
        except JsonRefused:
            out = [g.err("Deserialize")]
        m.row("HebbianLink::from_json", "A", [g.s(d)], out)
    return m


# ── preference (M6 part 3) ──

class PrefStore:
    """PreferenceStore (preference.rs:114): entries [tag, valence, exposures, (secs, nanos)] and the two gains."""

    def __init__(self, cap, bias=(1.0, 1.0)):
        self.entries, self.cap, self.bias = [], max(cap, 1), bias

    def update(self, e, x, now):
        """`PreferenceEntry::update` (preference.rs:47)."""
        R = TIER.rnd
        al = div32(1.0, R(1.0 + R(float(e[2]))))
        k = self.bias[0] if x >= 0.0 else self.bias[1]
        y = R(x * (k if math.isfinite(k) else 0.0))
        e[1] = newtype_new(R(R(e[1] * R(1.0 - al)) + R(y * al)), -1.0, 1.0)
        e[2], e[3] = min(e[2] + 1, 0xFFFFFFFF), now

    def record(self, tag, x, now):
        if not math.isfinite(x):
            return
        x = rclamp(x, -1.0, 1.0)
        e = next((e for e in self.entries if e[0] == tag), None)
        if e is None:
            if len(self.entries) >= self.cap:
                at = min(range(len(self.entries)), key=lambda i: abs(self.entries[i][1]))
                self.entries[at] = self.entries[-1]
                self.entries.pop()
            e = [tag, 0.0, 0, now]
            self.entries.append(e)
        self.update(e, x, now)

    def decay(self, rate):
        k = TIER.rnd(1.0 - rclamp_or(rate, 0.0, 1.0, 0.0))
        for e in self.entries:
            e[1] = newtype_new(TIER.rnd(e[1] * k), -1.0, 1.0)
        self.entries = [e for e in self.entries if abs(e[1]) >= lit32("0.01") or e[2] >= 2]


def pref_entry_json(e):
    return (f'{{"tag":{json_ref.serde_string(e[0])},"valence":{TIER.json_text(e[1])},'
            f'"exposure_count":{e[2]},"last_exposure":"{rfc3339_ref.write(*e[3])}"}}')


def pref_bias_json(b):
    p, n = (TIER.json_text(x) for x in b)
    return f'{{"positive_gain":{p},"negative_gain":{n}}}'


def pref_json(s):
    return ('{"entries":[' + ",".join(map(pref_entry_json, s.entries)) + f'],"capacity":{s.cap},"bias":'
            + pref_bias_json(s.bias) + "}")


def json_pref_entry(v):
    q = json_struct_value(v, ["tag", "valence", "exposure_count", "last_exposure"])
    tag, x, n, at = json_text(q[0]), json_f32(q[1]), json_u32(q[2]), rfc3339_ref.read(json_text(q[3]))
    if not (isinstance(at, tuple) and len(at) == 2 and isinstance(at[0], int)):
        raise JsonRefused("no time")
    return [tag, newtype_new(x, -1.0, 1.0), n, at]


def json_pref_bias(v):
    return tuple(json_f32(x) for x in json_struct_value(v, ["positive_gain", "negative_gain"]))


def json_pref(d):
    """`serde(from = "PreferenceStoreRaw")` (preference.rs:114, :130): the capacity at least 1, the entries past it left
    out."""
    q = json_struct_value(json_doc(d), ["entries", "capacity", "bias"])
    es = [json_pref_entry(x) for x in json_list(q[0])]
    s = PrefStore(json_usize(q[1]), json_pref_bias(q[2]))
    s.entries = es[:s.cap]
    return s


def preference_rows():
    """tests/golden/preference.tsv. An entry's tokens: its tag, its valence `g:`, its exposures `i:` and its time's
    seconds and nanoseconds. Class T: `learn`, the valence after each outcome for one tag, P6-11's lengths among them; `fade`,
    P6-11.06 and .07: the decay that drops a preference seen once. Class A: `session`, what a run of outcomes and decays
    leaves, evictions and all (the capacity, the two gains, how many entries it starts with and each, then (0, tag,
    outcome, secs, nanos) and (1, rate) steps); `top_preferences` and `bottom_preferences`, the indices; the bias; the
    JSON of all three types both ways. Class B: `bias_from_personality`."""
    m = tier_module("preference")
    rng = Rng(SEED + 4300)
    R, L = TIER.rnd, lit32
    lossy = text_ref.from_utf8_lossy
    xs = list(TIER.specials()) + edge32("0.01") + [R(0.3), R(-0.7)]
    tags = [b"agent_a", b"b", b"", "é".encode(), b"x\xffy", b"\xff", b"topic", b"c", b"d"]

    def vt(v):
        return [TIER.tok(x) for x in v]

    def num(lo, hi, p=0.1):
        return xs[rng.int(0, len(xs) - 1)] if rng.unit() < p else R(rng.uniform(lo, hi))

    def e_toks(es):
        return [x for e in es for x in [g.s(e[0]), TIER.tok(e[1]), g.i(e[2]), g.i(e[3][0]), g.i(e[3][1])]]
    m.row("PreferenceBias::default", "A", [], vt([1.0, 1.0]))
    now = (1781481600, 0)
    for n in range(120):
        s = PrefStore(4, (1.0, 1.0) if n % 2 else (num(0, 2), num(0, 2)))
        s.entries = [["t", 0.0 if n % 3 else newtype_new(num(-1, 1), -1.0, 1.0), 0 if n % 3 else
                      [0, 1, 16777215, 0xFFFFFFFE, 0xFFFFFFFF, 7][n // 3 % 6], now]]
        head, xo, out = e_toks(s.entries)[1:3], [num(-1.2, 1.2) for _ in range(1000 if n == 1 else rng.int(1, 40))], []
        for x in xo:
            s.record("t", x, now)
            out.append(s.entries[0][1])
        m.row("learn", "T", vt(s.bias) + head + vt(xo), vt(out))
    for rate in ("0.01", "0.05"):
        s, n = PrefStore(4), 0
        s.record("t", 0.5, now)
        while s.entries:
            s.decay(L(rate))
            n += 1
        m.row("fade", "T", vt([0.5, L(rate)]), [g.i(n)], "P6-11's session on the library")
    stores = []
    for n in range(330):
        cap = [1, 2, 3, 5, 8, 0, U64 - 1, 4][n % 8]
        s = PrefStore(cap, (1.0, 1.0) if n % 3 else (num(0, 2, 0.3), num(0, 2, 0.3)))
        own = [lossy(x) for x in tags]
        for k in range(rng.int(0, min(s.cap, 5))):
            s.entries.append([own[(k * 2 + n) % len(own)], newtype_new(num(-1, 1), -1.0, 1.0), [1, 2, 9][rng.int(0, 2)],
                              time_instant(rng, 0, 4 * 10 ** 9)])
        s.entries = [e for i, e in enumerate(s.entries) if e[0] not in [x[0] for x in s.entries[:i]]]
        ins = [g.i(word(cap))] + vt(s.bias) + [g.i(len(s.entries))] + e_toks(s.entries)
        for _ in range(rng.int(1, 24)):
            if rng.unit() < 0.15:
                rate = num(0, 0.8, 0.3)
                s.decay(rate)
                ins += [g.i(1)] + vt([rate])
            else:
                tg, x, at = tags[rng.int(0, len(tags) - 1)], num(-1.1, 1.1), time_instant(rng, 0, 4 * 10 ** 9)
                s.record(lossy(tg), x, at)
                ins += [g.i(0), g.sb(tg), TIER.tok(x), g.i(at[0]), g.i(at[1])]
        m.row("PreferenceStore::session", "A", ins, [g.v(len(s.entries))] + e_toks(s.entries))
        for fn, sg in (("top_preferences", -1.0), ("bottom_preferences", 1.0)):
            top = [0, 1, 2, 3, 100, U64 - 1][(n + (sg > 0)) % 6]
            idx = [i for i, e in enumerate(s.entries) if e[1] * sg < 0.0]
            idx = sorted(idx, key=lambda i: s.entries[i][1] * sg)[:top]
            m.row(f"PreferenceStore::{fn}", "A", ins + [g.i(2), g.i(word(top))],
                  [g.v(len(idx))] + [g.i(i) for i in idx])
        stores.append((s, ins))
    for n in range(25):
        wa, sk = (trait_level_numeric(x) / 2.0 for x in (n // 5, n % 5))
        m.row("bias_from_personality", "B", [g.i(n // 5), g.i(n % 5)],
              vt([rclamp(R(1.0 + R(x * L("0.3"))), 0.5, 1.5) for x in (wa, sk)]))
    docs = []
    for s, ins in stores[::6]:
        m.row("PreferenceStore::to_json", "A", ins, [g.s(pref_json(s))])
        if all(math.isfinite(x) for x in s.bias):
            docs.append(pref_json(s))
    e1 = pref_entry_json(["t", 0.5, 5, now])

    def sd(es, cap="2", bias='{"positive_gain":1.5,"negative_gain":0.5}'):
        return f'{{"entries":[{",".join(es)}],"capacity":{cap},"bias":{bias}}}'
    docs += [sd([e1] * 4, c)
             for c in ("0", "1", "3", "18446744073709551615", "18446744073709551616", "-1", "2.0", "null")]
    docs += [sd([e1], bias=x) for x in ("[1,2]", "[1]", "null", '{"positive_gain":1e39,"negative_gain":1}', "{}")]
    docs += [sd([e1.replace(":0.5", f":{x}")]) for x in ("7.5", "-2", "1e39", "null", "-0.0")]
    docs += [sd([e1.replace(":5,", f":{x},")]) for x in ("4294967295", "4294967296", "5.0", "-1")]
    docs += [sd([e1.replace("2026-06-15T00:00:00Z", x)])
             for x in ("2026-06-15T02:00:00.25+02:00", "2026-06-31T00:00:00Z", "1969-12-31T23:59:60Z", "x")]
    docs += [sd([e1.replace('"tag":"t",', "")]), f"[[{e1}],3,[1,1]]", f"[[{e1}],3]", sd([]), "{}", "null", ""]
    for d in docs:
        try:
            s = json_pref(d.encode())
            out = [g.i(word(s.cap))] + vt(s.bias) + [g.v(len(s.entries))] + e_toks(s.entries)
        except JsonRefused:
            out = [g.err("Deserialize")]
        m.row("PreferenceStore::from_json", "A", [g.s(d)], out)
    for n, x in enumerate(xs):
        e = [lossy(tags[n % len(tags)]), newtype_new(x, -1.0, 1.0), [1, 0xFFFFFFFF, 0][n % 3],
             time_instant(rng, -10 ** 10, 10 ** 10)]
        m.row("PreferenceEntry::to_json", "A", e_toks([e]), [g.s(pref_entry_json(e))])
        b = (x, xs[(n * 7) % len(xs)])
        m.row("PreferenceBias::to_json", "A", vt(b), [g.s(pref_bias_json(b))])
        d = pref_bias_json(b)
        try:
            out = vt(json_pref_bias(json_doc(d.encode())))
        except JsonRefused:
            out = [g.err("Deserialize")]
        m.row("PreferenceBias::from_json", "A", [g.s(d)], out)
    for d in (e1, '["t",0.5,1,"2026-06-15T00:00:00Z"]', '["t",0.5,1]', e1.replace("5,", "1e3,"),
              e1.replace("0.5", "-9"), "{}", "null"):
        try:
            out = e_toks([json_pref_entry(json_doc(d.encode()))])
        except JsonRefused:
            out = [g.err("Deserialize")]
        m.row("PreferenceEntry::from_json", "A", [g.s(d)], out)
    return m


# ── active_hours (M6 part 4) ──

SCHEDULE_FIELDS = ["windows", "timezone_offset_secs", "default_activation"]
WINDOW_FIELDS = ["start_hour", "end_hour", "activation"]


def window_new(a, b, x):
    """`ActiveWindow::new(start_hour, end_hour, activation)` (active_hours.rs:31)."""
    return [min(a, 23), min(b, 24), rclamp_or(x, 0.0, 1.0, 0.0)]


def window_contains(w, h):
    """`contains_hour(hour)` (active_hours.rs:42)."""
    return w[0] <= h < w[1] if w[0] <= w[1] else h >= w[0] or h < w[1]


def schedule_activation(ws, off, default, t):
    """`activation_at(now)` (active_hours.rs:106): the greatest of the default and the windows that hold the local hour
    (`local_hour`, :91)."""
    h = (t[0] + off) % 86400 // 3600
    x = default
    for w in ws:
        if window_contains(w, h):
            x = rmax(x, w[2])
    return x


def json_range(x, lo, hi):
    """A parsed value as serde reads it into an integer type of that range: an integer token, `-0` no integer."""
    if not (isinstance(x, tuple) and x[0] == "num" and re.fullmatch(r"-?(0|[1-9][0-9]*)", x[1])) or x[1] == "-0":
        raise JsonRefused("no integer")
    if not lo <= int(x[1]) <= hi:
        raise JsonRefused("an integer out of range")
    return int(x[1])


def json_window(v):
    q = json_struct_value(v, WINDOW_FIELDS)
    return [json_range(q[0], 0, 255), json_range(q[1], 0, 255), json_f32(q[2])]


def window_json(w):
    return f'{{"start_hour":{w[0]},"end_hour":{w[1]},"activation":{TIER.json_text(w[2])}}}'


def schedule_json(ws, off, default):
    return ('{"windows":[' + ",".join(map(window_json, ws)) + f'],"timezone_offset_secs":{off},"default_activation":'
            + TIER.json_text(default) + "}")


def schedule_display(ws):
    """Display (active_hours.rs:134): `09:00–17:00 (100%)`, the windows joined by commas."""
    if not ws:
        return "no schedule (always default)"
    return ", ".join(f"{a:02}:00–{b:02}:00 ({fixed32(TIER.rnd(x * 100.0), 0)}%)" for a, b, x in ws)


def active_hours_rows():
    """tests/golden/active_hours.tsv, all class A. A window's tokens: its two hours `i:` and its activation; a
    schedule's: its offset `i:`, its default and then its windows to the row's end (after a time, where there is one).
    `ActiveWindow::new` and, for every pair of hours, `hours`: which of 0 to 24 and 255 it holds. `at`: the activation,
    is_active and is_dormant at any time, offset and windows. Display, the four factories, the JSON both ways."""
    m = tier_module("active_hours")
    rng = Rng(SEED + 4400)
    R, L = TIER.rnd, lit32
    xs = list(TIER.specials()) + edge32("0.1", "0.5", "1.0") + [R(x) for x in (0.005, 0.015, 0.025, 0.125, 0.995, 7.5)]

    def wt(w):
        return [g.i(w[0]), g.i(w[1]), TIER.tok(w[2])]
    for n, x in enumerate(xs):
        a, b = [0, 9, 22, 23, 24, 25, 255][n % 7], [0, 17, 6, 24, 25, 30, 255, 23][n % 8]
        m.row("ActiveWindow::new", "A", [g.i(a), g.i(b), TIER.tok(x)], wt(window_new(a, b, x)))
    for a in list(range(25)) + [255]:
        for b in list(range(26)) + [255]:
            m.row("ActiveWindow::hours", "A", [g.i(a), g.i(b)],
                  [g.b(window_contains([a, b], h)) for h in list(range(25)) + [255]])

    def windows(k):
        ws = []
        for _ in range(k):
            x = xs[rng.int(0, len(xs) - 1)] if rng.unit() < 0.3 else R(rng.uniform(0, 1))
            w = [rng.int(0, 26), rng.int(0, 26), x]
            ws.append(w if rng.unit() < 0.2 else window_new(*w))
        return ws
    day = 1781481600                                                                    # 2026-06-15T00:00:00Z
    for n in range(900):
        ws = windows(rng.int(0, 4))
        off = [0, -18000, 19800, 2147483647, -2147483648, rng.int(-50400, 50400)][n % 6]
        default = 0.0 if n % 3 else xs[(n * 7) % len(xs)]
        at = (day + 3600 * (n % 24) + [0, 1800, 3599][n % 3], 0) if n % 2 else time_instant(rng, -10 ** 10, 10 ** 10)
        if n % 50 == 0:
            at = [(rfc3339_ref.MIN_SECS, 0), (rfc3339_ref.MAX_SECS, 0), (-1, 999_999_999)][n // 50 % 3]
        x = schedule_activation(ws, off, default, at)
        m.row("ActiveHoursSchedule::at", "A", [g.i(off), TIER.tok(default), g.i(at[0]), g.i(at[1])]
              + [y for w in ws for y in wt(w)], [TIER.tok(x), g.b(x > 0.5), g.b(x < L("0.1"))])
    made = []
    for n in range(80):
        ws = windows(n % 5) if n % 2 else [[n % 24, 24 - n % 3, xs[n % len(xs)]]]
        made.append((ws, [0, -18000, 2147483647, -2147483648, 3600][n % 5], xs[(n * 3) % len(xs)] if n % 4 else 0.0))
    docs = []
    for ws, off, default in made:
        ins = [g.i(off), TIER.tok(default)] + [y for w in ws for y in wt(w)]
        m.row("ActiveHoursSchedule::to_string", "A", ins, [g.s(schedule_display(ws))])
        m.row("ActiveHoursSchedule::to_json", "A", ins, [g.s(schedule_json(ws, off, default))])
        docs.append(schedule_json(ws, off, default))
    for fn, w, default in (("new", [], 0.0), ("default_schedule", [9, 17, 1.0], 0.0), ("always_on", [], 1.0),
                           ("night_owl_schedule", [14, 2, 1.0], 0.0), ("early_bird_schedule", [5, 14, 1.0], 0.0)):
        m.row(fn, "A", [], [g.i(0), TIER.tok(default)] + (wt(w) if w else []))
    w1 = window_json([9, 17, 0.5])
    d0 = schedule_json([[9, 17, 0.5]], -18000, 0.25)
    docs += [d0.replace("-18000", x)
             for x in ("2147483647", "2147483648", "-2147483648", "-2147483649", "-0", "0", "1.0", "-5e3", "null", '"1"',
                       "18446744073709551616")]
    docs += [d0.replace('"start_hour":9', f'"start_hour":{x}') for x in ("255", "256", "-1", "9.0", "null")]
    docs += [d0.replace("0.25", x) for x in ("null", "1e39", "7", "-0.0")]
    docs += [f"[[[9,17,1],{w1}],-3600,0]", f"[[{w1}],1]", d0.replace('"timezone_offset_secs":-18000,', ""),
             d0.replace("{", '{"x":-7,"y":[-1,"-2",{"z":-3}],', 1),
             '{"default_activation":-1,"timezone_offset_secs":-2,"windows":[{"activation":-0.5,"end_hour":3,'
             '"start_hour":4}]}', "{}", "null", ""]
    for d in docs:
        try:
            q = json_struct_value(json_doc(d.encode()), SCHEDULE_FIELDS)
            ws = [json_window(v) for v in json_list(q[0])]
            off, x = json_range(q[1], -2 ** 31, 2 ** 31 - 1), json_f32(q[2])
            out = [g.i(off), TIER.tok(x)] + [y for w in ws for y in wt(w)]
        except JsonRefused:
            out = [g.err("Deserialize")]
        m.row("ActiveHoursSchedule::from_json", "A", [g.s(d)], out)
    for x in xs:
        w = [rng.int(0, 255), rng.int(0, 24), x]
        m.row("ActiveWindow::to_json", "A", wt(w), [g.s(window_json(w))])
    for d in (w1, "[1,2,3]", "[1,2]", w1.replace("17", "-17"), w1.replace("0.5", "null"), "{}", "null"):
        try:
            out = wt(json_window(json_doc(d.encode())))
        except JsonRefused:
            out = [g.err("Deserialize")]
        m.row("ActiveWindow::from_json", "A", [g.s(d)], out)
    return m


# ── environment (M6 part 4) ──

WEATHER = ("Clear", "Overcast", "Fog", "Rain", "Snow", "Storm")
ENV_FIELDS = ["temperature_c", "humidity_pct", "pressure_hpa", "light_lux", "noise_db", "wind_speed_ms",
              "air_quality_aqi", "altitude_m", "weather"]
EFFECT_FIELDS = ["energy_drain_multiplier", "energy_recovery_multiplier", "stress_accumulation_multiplier",
                 "alertness_offset", "flow_disruption_multiplier", "mood_joy_offset", "mood_arousal_offset",
                 "mood_trust_offset", "salience_range_multiplier"]
# The six places (environment.rs:98-190), ENV_FIELDS' order.
PLACES = (("comfortable_indoor", "22.0 45.0 1013.25 500.0 30.0 0.0 20.0 100.0", 0),
          ("hot_summer_day", "38.0 70.0 1010.0 80000.0 40.0 2.0 60.0 100.0", 0),
          ("cold_winter_night", "-10.0 30.0 1020.0 0.1 20.0 3.0 15.0 100.0", 0),
          ("storm", "15.0 90.0 990.0 200.0 75.0 15.0 30.0 100.0", 5),
          ("office", "21.0 40.0 1013.25 400.0 45.0 0.0 25.0 100.0", 0),
          ("forest", "18.0 60.0 1015.0 2000.0 25.0 1.0 10.0 300.0", 0))


def prod32(*xs):
    """Factors multiplied left to right at binary32; a text is a literal."""
    out = None
    for x in xs:
        x = lit32(x) if isinstance(x, str) else x
        out = x if out is None else TIER.rnd(out * x)
    return out


def env_heat_index(t, rh):
    """`heat_index()` (environment.rs:202): Rothfusz's regression, each term's products and then the sum left to
    right."""
    R = TIER.rnd
    if t < 27.0:
        return t
    s = R(lit32("-8.785") + prod32("1.611", t))
    for sg, term in ((1, prod32("2.339", rh)), (-1, prod32("0.1461", t, rh)), (-1, prod32("0.01231", t, t)),
                     (-1, prod32("0.01642", rh, rh)), (1, prod32("0.002212", t, t, rh)),
                     (1, prod32("0.000725", t, rh, rh)), (-1, prod32("0.000003582", t, t, rh, rh))):
        s = R(s + sg * term)
    return rmax(s, t)


def env_wind_chill(t, wind):
    """`wind_chill()` (environment.rs:223): one correctly rounded power, the wind in km/h to 0.16."""
    R = TIER.rnd
    k = prod32(wind, "3.6")
    if t > 10.0 or k < lit32("4.8"):
        return t
    v = TIER.pow(k, lit32("0.16"))
    return R(R(R(lit32("13.12") + prod32("0.6215", t)) - prod32("11.37", v)) + prod32("0.3965", t, v))


def env_apparent(v):
    """`apparent_temperature()` (environment.rs:235)."""
    return env_heat_index(v[0], v[1]) if v[0] >= 27.0 else env_wind_chill(v[0], v[5]) if v[0] <= 10.0 else v[0]


def env_sensitivity(lv):
    """`extract_sensitivity(profile)` (environment.rs:348) of (patience, empathy, confidence, curiosity)'s levels: the
    patience, the sensitivity, the resilience and the curiosity; all 0 for no personality."""
    if lv is None:
        return 0.0, 0.0, 0.0, 0.0
    p, e, co, cu = (trait_level_numeric(x) / 2.0 for x in lv)
    return p, TIER.rnd(TIER.rnd(-p * 0.5) + TIER.rnd(e * 0.5)), co, cu


def env_effect(v, weather, lv):
    """`environmental_modifiers(env, personality)` (environment.rs:383), v the eight numbers: EFFECT_FIELDS' nine."""
    R, L = TIER.rnd, lit32
    temp, hum, press, lux, noise, wind, aqi, alt = v
    patience, sens, resilience, curiosity = env_sensitivity(lv)

    def part(x, lo, span):
        return rclamp(div32(R(x - L(lo)), L(span)), 0.0, 1.0)
    drain = rec = stress = flow = sal = 1.0
    alert = joy = arousal = trust = 0.0
    rf = R(1.0 - prod32(resilience, "0.3"))
    calm = R(1.0 - prod32(patience, "0.3"))
    amp = R(1.0 + prod32(sens, "0.5"))
    ap = env_apparent(v)
    if ap > 35.0:
        h = part(ap, "35.0", "15.0")
        drain = R(drain + prod32("0.5", h, calm, rf))
        rec = R(rec - prod32("0.3", h, rf))
        stress = R(stress + prod32("0.4", h, calm, rf))
        arousal = R(arousal + prod32("0.1", h))
    elif ap < 0.0:
        c = rclamp(div32(-ap, 20.0), 0.0, 1.0)
        drain = R(drain + prod32("0.4", c, rf))
        stress = R(stress + prod32("0.3", c, rf))
    if temp > 30.0 and hum > 60.0:
        k = R(part(hum, "60.0", "40.0") * part(temp, "30.0", "10.0"))
        stress = R(stress + prod32("0.3", k, rf))
    dev = div32(R(press - 1013.25), 1013.25)
    if dev < L("-0.015"):
        lo = rclamp(div32(R(-dev - L("0.015")), L("0.03")), 0.0, 1.0)
        trust = R(trust - prod32("0.1", lo, amp, rf))
        arousal = R(arousal + prod32("0.1", lo, amp, rf))
        stress = R(stress + prod32("0.2", lo, amp, rf))
    if lux < 100.0:
        alert = R(alert - prod32("0.2", rclamp(R(1.0 - div32(lux, 100.0)), 0.0, 1.0)))
    elif lux > 10000.0:
        alert = R(alert + prod32("0.15", part(lux, "10000.0", "70000.0")))
    if noise > 70.0:
        k = part(noise, "70.0", "30.0")
        stress = R(stress + prod32("0.3", k, calm, rf))
        flow = R(flow + prod32("0.6", k))
    if noise > 55.0:
        flow = R(flow + prod32("0.2", part(noise, "55.0", "15.0")))
    if wind > 10.0:
        drain = R(drain + prod32("0.2", part(wind, "10.0", "20.0"), rf))
    if aqi > 150.0:
        k = part(aqi, "150.0", "350.0")
        rec = R(rec - prod32("0.2", k, rf))
        stress = R(stress + prod32("0.2", k, rf))
    if alt > 2500.0:
        k = part(alt, "2500.0", "5000.0")
        drain = R(drain + prod32("0.3", k, rf))
        rec = R(rec - prod32("0.15", k, rf))
    if weather == 0:
        joy = R(joy + L("0.05"))
    elif weather == 1:
        joy = R(joy - L("0.02"))
    elif weather == 2:
        sal = prod32(sal, "0.5")
        joy = R(joy + R(prod32(curiosity, "0.05") - L("0.03")))
    elif weather == 3:
        joy = R(joy + R(prod32(curiosity, "0.05") - prod32(sens, "0.08", rf)))
        arousal = R(arousal - L("0.05"))
    elif weather == 4:
        joy = R(joy + L("0.02"))
        drain = R(drain + prod32("0.1", rf))
        sal = prod32(sal, "0.8")
    else:
        stress = R(stress + prod32("0.3", amp, rf))
        arousal = R(arousal + L("0.15"))
        trust = R(trust - prod32("0.1", amp, rf))
        flow = R(flow + L("0.4"))
        sal = prod32(sal, "0.6")
    lim = (("0.5", "3.0"), ("0.3", "1.5"), ("0.5", "3.0"), ("-0.3", "0.3"), ("0.5", "3.0"), ("-0.2", "0.2"),
           ("-0.2", "0.2"), ("-0.2", "0.2"), ("0.2", "1.5"))
    return [rclamp(x, L(a), L(b)) for x, (a, b) in
            zip((drain, rec, stress, alert, flow, joy, arousal, trust, sal), lim)]


def environment_rows():
    """tests/golden/environment.tsv. An environment's tokens: its eight numbers `g:` and its weather `i:`; a
    personality's: its patience's, empathy's, confidence's and curiosity's levels, or `n:`. Class B: `heat_index`. Class
    C (one correctly rounded power, then binary32, 0 ulp): `temperatures`, the wind chill and the apparent temperature;
    `environmental_modifiers`, the nine, with each number at each threshold and its neighbours and at its extremes,
    every weather and every level of the four traits; `environment_adjusted`, every number of the three states. Class A:
    WeatherCondition, the six places and the default, the neutral effect, the JSON of both types both ways."""
    m = tier_module("environment")
    rng = Rng(SEED + 4500)
    R, L = TIER.rnd, lit32
    names = transcribed_variants("environment", "WeatherCondition", WEATHER)
    disp = display_table("environment", "WeatherCondition")
    for i, v in enumerate(names):
        m.row("WeatherCondition::to_string", "A", [g.i(i)], [g.s(disp[v])])
        m.row("WeatherCondition::to_json", "A", [g.i(i)], [g.s(f'"{v}"')])
        for j in range(6):
            m.row("WeatherCondition::eq", "A", [g.i(i), g.i(j)], [g.b(i == j)])
    m.row("WeatherCondition::default", "A", [], [g.i(0)])
    for d in unit_docs(names):
        try:
            out = [g.e("WeatherCondition", names[json_unit(json_doc(d), names)])]
        except JsonRefused:
            out = [g.NONE]
        m.row("WeatherCondition::from_json", "A", [g.sb(d)], out)

    def vt(v):
        return [TIER.tok(x) for x in v]
    places = [[L(x) for x in txt.split()] for _, txt, _ in PLACES]
    for (fn, _, w), v in zip(PLACES, places):
        m.row(f"Environment::{fn}", "A", [], vt(v) + [g.i(w)])
    m.row("Environment::default", "A", [], vt(places[0]) + [g.i(0)])
    m.row("EnvironmentalEffect::neutral", "A", [], vt([1.0, 1.0, 1.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0]))
    xs = list(TIER.specials()) + [R(x) for x in (1e6, -1e6, 1e30, -1e30)]
    # Each number's thresholds (the wind's 4.8 km/h, the pressure's deviation of -0.015) and the ends of its ranges.
    marks = (("-273.15", "-40.0", "-20.0", "0.0", "10.0", "27.0", "30.0", "35.0", "40.0", "50.0", "60.0"),
             ("0.0", "60.0", "100.0", "200.0"), ("870.0", "967.65375", "998.05125", "1013.25", "1085.0"),
             ("0.0", "100.0", "10000.0", "80000.0", "120000.0"), ("0.0", "55.0", "70.0", "100.0", "190.0"),
             ("0.0", "1.3333334", "10.0", "30.0", "113.0"), ("0.0", "150.0", "500.0", "999.0"),
             ("-430.0", "2500.0", "7500.0", "8849.0"))
    ranges = ((-45, 55), (0, 100), (940, 1050), (0, 100000), (0, 130), (0, 45), (0, 520), (-400, 9000))

    def draw():
        return [R(rng.uniform(*r)) if rng.unit() < 0.93 else xs[rng.int(0, len(xs) - 1)] for r in ranges]
    temps = [y for s in marks[0] for y in near32(L(s), 2)] + xs
    hums = [y for s in marks[1] for y in near32(L(s), 1)] + [R(x) for x in (45.0, 80.0)] + xs[::4]
    for n, t in enumerate(temps):
        for h in hums[n % 3::3]:
            m.row("Environment::heat_index", "B", vt([t, h]), vt([env_heat_index(t, h)]))
    winds = [y for s in marks[5] for y in near32(L(s), 3)] + xs
    for n, t in enumerate(temps):
        for w in winds[n % 4::4]:
            v = [t, 45.0, 1013.25, 500.0, 30.0, w, 20.0, 100.0]
            m.row("Environment::temperatures", "C", vt(v), vt([env_wind_chill(t, w), env_apparent(v)]))
    cases = [(v, w, None) for v in places for w in range(6)]
    for k, ms in enumerate(marks):
        for s in ms:
            for j, x in enumerate(near32(L(s), 3)):
                v = list(places[j % 6])
                v[k] = x
                if k == 1:
                    v[0] = 38.0                                                        # humidity counts past 30 degrees
                cases.append((v, j % 6, None if j % 2 else [rng.int(0, 4) for _ in range(4)]))
    for k in range(8):
        cases += [(places[0][:k] + [x] + places[0][k + 1:], k % 6, None) for x in xs]
    cases += [(draw(), n % 6, [n // 125 % 5, n // 25 % 5, n // 5 % 5, n % 5]) for n in range(1250)]
    for v, w, lv in cases:
        ins = vt(v) + [g.i(w)] + ([g.NONE] if lv is None else [g.i(x) for x in lv])
        m.row("environmental_modifiers", "C", ins, vt(env_effect(v, w, lv)))
    for n in range(300):
        v, w, lv = cases[(n * 7) % len(cases)]
        en, st = energy_default(), stress_default()
        if n % 3:
            en = [newtype_new(R(rng.uniform(0, 1)), 0.0, 1.0)] + [R(rng.uniform(0, 5)) for _ in range(8)]
            st = [newtype_new(R(rng.uniform(0, 1)), 0.0, 1.0)] + [R(rng.uniform(0, 1)) for _ in range(4)]
        mo = [0.0] * 6 if n % 4 == 0 else [R(rng.uniform(-1, 1)) for _ in range(6)]
        e = env_effect(v, w, lv)
        ins = vt(v) + [g.i(w)] + ([g.NONE] if lv is None else [g.i(x) for x in lv]) + vt(en + st + mo)
        out = en[:3] + [R(en[3] * e[1]), R(en[4] * e[0])] + en[5:] + st[:2] + [R(st[2] * e[2])] + st[3:]
        for k, x in ((0, e[5]), (1, e[6]), (3, e[7])):
            mo = mood_nudge(mo, k, x)
        m.row("environment_adjusted", "C", ins, vt(out + mo))

    def doc(fields, v, w=None):
        kv = [f'"{f}":{TIER.json_text(x)}' for f, x in zip(fields, v)]
        return "{" + ",".join(kv + ([] if w is None else [f'"weather":"{names[w]}"'])) + "}"
    docs, edocs = [], []
    for n in range(50):
        v = places[n] if n < 6 else draw()
        w = PLACES[n][2] if n < 6 else n % 6
        m.row("Environment::to_json", "A", vt(v) + [g.i(w)], [g.s(doc(ENV_FIELDS, v, w))])
        docs.append(doc(ENV_FIELDS, v, w))
        e = env_effect(v, w, None)
        if n % 3 == 0:
            e[n % 9] = xs[n % len(xs)]
        m.row("EnvironmentalEffect::to_json", "A", vt(e), [g.s(doc(EFFECT_FIELDS, e))])
        edocs.append(doc(EFFECT_FIELDS, e))
    d0 = docs[0]
    docs += [d0.replace('"Clear"', x) for x in ('"clear"', '{"Storm":null}', "0", "null")]
    docs += [d0.replace("22.0", x) for x in ("null", "1e39", "-0.0", '"22"', "22")]
    docs += [d0.replace('"noise_db":30.0,', ""), d0.replace("{", '{"x":1,', 1), '[1,2,3,4,5,6,7,8,"Fog"]',
             "[1,2,3,4,5,6,7,8]", "{}", "null", ""]
    for d in docs:
        try:
            q = json_struct_value(json_doc(d.encode()), ENV_FIELDS)
            out = vt([json_f32(x) for x in q[:8]]) + [g.i(json_unit(q[8], names))]
        except JsonRefused:
            out = [g.err("Deserialize")]
        m.row("Environment::from_json", "A", [g.s(d)], out)
    d0 = edocs[1]
    edocs += [d0.replace('"alertness_offset"', '"alertness"'), "[1,2,3,4,5,6,7,8,9]", "[1,2,3,4,5,6,7,8]", "{}", "null",
              ""]
    for d in edocs:
        try:
            out = vt([json_f32(x) for x in json_struct_value(json_doc(d.encode()), EFFECT_FIELDS)])
        except JsonRefused:
            out = [g.err("Deserialize")]
        m.row("EnvironmentalEffect::from_json", "A", [g.s(d)], out)
    return m


# ── signal_tick: five modules ticked together (M6 part 4) ──

def signal_tick_rows():
    """tests/golden/signal_tick.tsv: secureyeoman's `signal_tick` (crates/sy-core/src/ecosystem/personality.rs:160), on
    P6-12.01's plan: 360 ticks at irregular times, a quarter of them after a burst of stimuli a microsecond apart. Each
    tick: the mood decays to now, stress and energy tick on it, the hour's alertness is read and flow ticks on them all.
    The input: for each tick its burst, (1, emotion, intensity, secs, nanos) each, then (0, secs, nanos). Class T,
    `values`: after each tick the mood's six, the load, the energy, its fitness and fatigue, the alertness and flow's
    accumulator. Class A, `labels`: the MoodState, StressLevel, EnergyLevel and FlowPhase."""
    m = tier_module("signal_tick")
    rng = Rng(SEED + 6 + 12001)
    states = enum_variants("mood/types", "MoodState")
    us, t0 = 1_000_000, 1782043200
    now, ins, vals, labs = t0 * us, [], [], []
    mood = ([0.0] * 6, [0.0] * 6, 300.0, (t0, 0), [])
    stress, energy, flow = stress_default(), energy_default(), flow_default()
    circ = (2, lit32("0.3"), lit32("0.1"), 0.0)
    for _ in range(360):
        now += rng.int(1, 119) * us + rng.int(0, us - 1)
        burst = [(rng.int(0, 5), rng.uniform(-0.6, 0.6)) for _ in range(rng.int(1, 3))] if rng.int(0, 3) == 0 else []
        for e, x in burst:
            at = (now // us, now % us * 1000)
            mood = es_stimulate_at(mood, e, TIER.rnd(x), at)
            ins += [g.i(1), g.i(e), TIER.tok(TIER.rnd(x)), g.i(at[0]), g.i(at[1])]
            now += 1
        at = (now // us, now % us * 1000)
        ins += [g.i(0), g.i(at[0]), g.i(at[1])]
        mood = es_apply_decay(mood, at)
        v = mood[0]
        stress = stress_tick(stress, v[0], v[1], v[5])
        energy = energy_tick(energy, rclamp(div32(rsqrt(TIER, mood_dot(v, v)), rsqrt(TIER, 6.0)), 0.0, 1.0))
        a = circadian_alertness(circ, at)
        flow = flow_tick(flow, v, energy[0], a)
        vals += list(v) + [stress[0]] + energy[:3] + [a, flow[1]]
        labs += [states.index(es_classify(v)), stress_level(stress), energy_level(energy[0]), flow[0]]
    m.row("values", "T", ins, [TIER.tok(x) for x in vals], "P6-12.01's session on the library")
    m.row("labels", "A", ins, [g.i(x) for x in labs], "P6-12.01's session on the library")
    return m


# ── belief (M7 part 1) ──

BELIEF_KINDS = ("SelfBelief", "WorldBelief", "OtherBelief", "UniversalBelief")
BELIEF_FIELDS = ["kind", "tag", "valence", "conviction", "supporting_evidence", "contradicting_evidence",
                 "source_memories", "formed_at", "last_updated", "suppression_depth"]
EMOTION_CATEGORIES = ("Personal", "Social")
# `trait_keyword` (belief.rs:1237), TraitKind's order, and `SELF_TAG_ALIASES` (:1201): (keyword, trait, direction).
TRAIT_KEYWORDS = ("formal humorous verbose direct warm empathetic patient confident creative brave curious skeptical "
                  "autonomous pedagogical precise").split()
SELF_ALIASES = (("capable", 7, 1.0), ("flawed", 7, 1.0), ("vulnerable", 9, 1.0), ("blessed", 4, 1.0),
                ("suffering", 4, 1.0), ("unlucky", 11, -1.0), ("appreciative", 5, 1.0))
# belief.rs:604 and :638.
TRUST_WORDS = ("trust trusted trusting distrust safe unsafe safety danger dangerous threat threatening hostile "
               "benevolent malevolent survivable trustworthy untrustworthy reliable unreliable secure insecure "
               "betrayal betrayed loyal disloyal").split()
MEANING_WORDS = ("meaning meaningful meaningless purpose purposeful purposeless promising disappointing random chaos "
                 "chaotic order ordered orderly just unjust justice injustice fair unfair absurd").split()
# `emotion_to_belief_kind` and `_tag` (belief.rs:978, :1025), AppraisedEmotion's order: the kind, the prefix and the
# word when the emotion is about the agent itself, then when it is not.
EMOTION_BELIEFS = (((0, "self", "blessed"), (1, "world", "benevolent")),
                   ((0, "self", "suffering"), (1, "world", "hostile")), ((1, "world", "promising"),) * 2,
                   ((0, "self", "vulnerable"), (1, "world", "dangerous")),
                   ((1, "world", "survivable"),) * 2, ((0, "self", "unlucky"), (1, "world", "disappointing")),
                   ((0, "self", "capable"),) * 2, ((0, "self", "flawed"),) * 2, ((2, "other", "admirable"),) * 2,
                   ((2, "other", "blameworthy"),) * 2, ((2, "other", "trustworthy"), (2, "other", "generous")),
                   ((2, "other", "harmful"),) * 2)
GOOD_EMOTIONS = (0, 2, 4, 6, 8, 10)


def ascii_lower(s):
    return "".join(chr(ord(c) + 32) if "A" <= c <= "Z" else c for c in s)


def belief_tag_trait(tag):
    """`tag_to_trait(tag)` (belief.rs:1218): (trait's index, direction) or None."""
    w = ascii_lower(tag[5:] if tag.startswith("self:") else tag)
    if w in TRAIT_KEYWORDS:
        return TRAIT_KEYWORDS.index(w), 1.0
    return next(((k, d) for x, k, d in SELF_ALIASES if x == w), None)


def belief_tag_in(tag, words):
    """`tag_matches_keywords(tag, words)` (belief.rs:666): the part after the last colon."""
    return ascii_lower(tag.rsplit(":", 1)[-1]) in words


def belief_emotion_tag(e, is_self, agent):
    """`emotion_to_belief_tag(emotion, is_self, agent_tag)` (belief.rs:1025)."""
    _, prefix, word = EMOTION_BELIEFS[e][0 if is_self else 1]
    return f"other:{'unknown' if agent is None else agent}:{word}" if prefix == "other" else f"{prefix}:{word}"


def belief_suppressed(conv, gap):
    """`suppression_modulated_conviction` (belief.rs:1086)."""
    R = TIER.rnd
    return rmax(R(conv * R(1.0 - R(rclamp(gap, 0.0, 1.0) * lit32("0.6")))), lit32("0.05"))


def belief_depth(gap, x):
    """`compute_suppression_depth` (belief.rs:1096)."""
    R = TIER.rnd
    return rclamp(R(R(rclamp(gap, 0.0, 1.0) * rclamp(x, 0.0, 1.0)) * lit32("0.8")), 0.0, 1.0)


class Beliefs:
    """BeliefSystem (belief.rs:224): beliefs [kind, tag, valence, conviction, supporting, contradicting, sources,
    formed, updated, depth]."""

    def __init__(self, cap):
        self.bs, self.cap = [], max(cap, 1)

    @staticmethod
    def remember(b, ev):
        """`add_source_memory` (belief.rs:204)."""
        if len(b[6]) >= 16:
            b[6].pop(0)
        b[6].append(ev)

    @classmethod
    def reinforce_one(cls, b, ev, now):
        """`Belief::reinforce` (belief.rs:155)."""
        R = TIER.rnd
        b[4] = min(b[4] + 1, 0xFFFFFFFF)
        b[3] = rclamp(R(b[3] + R(lit32("0.1") * R(1.0 - b[3]))), 0.0, 1.0)
        b[8] = now
        cls.remember(b, ev)

    @classmethod
    def challenge_one(cls, b, ev, now):
        """`Belief::challenge` (belief.rs:167)."""
        b[5] = min(b[5] + 1, 0xFFFFFFFF)
        b[3] = rmax(TIER.rnd(b[3] * lit32("0.85")), lit32("0.05"))
        b[8] = now
        cls.remember(b, ev)

    def find(self, tag):
        return next((b for b in self.bs if b[1] == tag), None)

    def push(self, kind, tag, val, conv, ev, now, depth):
        if len(self.bs) >= self.cap and self.bs:
            at, least = 0, TIER.max
            for i, b in enumerate(self.bs):
                if b[3] < least:
                    at, least = i, b[3]
            self.bs[at] = self.bs[-1]
            self.bs.pop()
        self.bs.append([kind, tag, rclamp(val, -1.0, 1.0), conv, 1, 0, [ev], now, now, depth])

    def reinforce(self, kind, tag, val, ev, now):
        b = self.find(tag)
        if b is None:
            self.push(kind, tag, val, lit32("0.1"), ev, now, 0.0)
        else:
            self.reinforce_one(b, ev, now)

    def reinforce_suppressed(self, kind, tag, val, ev, supp, now):
        """`reinforce_or_create_with_suppression` (belief.rs:1108)."""
        R, L = TIER.rnd, lit32
        supp, b = rclamp(supp, 0.0, 1.0), self.find(tag)
        if b is None:
            self.push(kind, tag, val, belief_suppressed(L("0.1"), supp), ev, now, supp)
            return
        self.reinforce_one(b, ev, now)
        if supp > 0.0:
            b[3] = belief_suppressed(b[3], supp)
        b[9] = R(R(b[9] * L("0.7")) + R(supp * L("0.3")))

    def apply_emotion(self, e, x, is_self, agent, gap, now):
        """`apply_emotion_to_beliefs` (belief.rs:1159)."""
        kind, tag = EMOTION_BELIEFS[e][0 if is_self else 1][0], belief_emotion_tag(e, is_self, agent)
        val = TIER.rnd((1.0 if e in GOOD_EMOTIONS else -1.0) * rclamp(x, 0.0, 1.0))
        self.reinforce_suppressed(kind, tag, val, "emotion", belief_depth(gap, x), now)

    def decay(self, rate):
        """`decay(rate)` (belief.rs:333)."""
        R = TIER.rnd
        r = rclamp_or(rate, 0.0, 1.0, 0.0)
        for b in self.bs:
            k = R(r * R(1.0 - R(rclamp_or(b[9], 0.0, 1.0, 0.0) * 0.5)))
            b[3] = rclamp_or(R(b[3] * R(1.0 - k)), 0.0, 1.0, 0.0)
        self.bs = [b for b in self.bs if b[3] >= lit32("0.01") or b[4] >= 2]

    def coherence(self):
        """`coherence()` (belief.rs:351)."""
        if len(self.bs) < 2:
            return 1.0
        pairs = against = 0
        for k in range(4):
            v = [b[2] for b in self.bs if b[0] == k]
            if len(v) > 1:
                pairs += len(v) * (len(v) - 1) // 2
                against += sum(x > 0.0 for x in v) * sum(x < 0.0 for x in v)
        return TIER.rnd(1.0 - TIER.rnd(min(against / pairs, 1.0))) if pairs else 1.0

    def traits(self):
        """(trait, valence times direction, conviction) of each self-belief about a trait, in order."""
        for b in self.bs:
            hit = belief_tag_trait(b[1]) if b[0] == 0 else None
            if hit is not None:
                yield hit[0], TIER.rnd(b[2] * hit[1]), b[3]

    def self_model(self):
        """`SelfModel::update_from_beliefs` (belief.rs:481): the fifteen signals and the fifteen counts."""
        R = TIER.rnd
        p, w, n = [0.0] * 15, [0.0] * 15, [0] * 15
        for k, v, c in self.traits():
            p[k], w[k], n[k] = R(p[k] + R(v * c)), R(w[k] + c), n[k] + 1
        return [div32(x, y) if y > 0.0 else x for x, y in zip(p, w)], n

    def pressure(self):
        """`belief_trait_pressure` (belief.rs:867)."""
        R, p = TIER.rnd, [0.0] * 15
        for k, v, c in self.traits():
            p[k] = R(p[k] + R(R(v * c) * lit32("0.2")))
        return p

    def world_model(self):
        """`WorldModel::update_from_beliefs` (belief.rs:684): the trust and meaning signals, then their evidence."""
        R, sig = TIER.rnd, []
        rel = [b for b in self.bs if b[0] == 1] + [b for b in self.bs if b[0] == 2]
        for words in (TRUST_WORDS, MEANING_WORDS):
            s = w = 0.0
            for b in rel:
                if belief_tag_in(b[1], words):
                    s, w = R(s + R(b[2] * b[3])), R(w + b[3])
            sig.append((rclamp(div32(s, w), -1.0, 1.0) if w > 0.0 else 0.0, w))
        return [sig[0][0], sig[1][0], sig[0][1], sig[1][1]]

    def insight(self, cosmic, th):
        """`check_insight` (belief.rs:823): (self tag, world tag, depth) or None."""
        if cosmic < th:
            return None
        best, top = None, 0.0
        for s in self.bs:
            for w in self.bs if s[0] == 0 else ():
                if w[0] == 1 and ((s[2] > 0.0 and w[2] > 0.0) or (s[2] < 0.0 and w[2] < 0.0)):
                    x = TIER.rnd(s[3] * w[3])
                    if x > top:
                        best, top = (s[1], w[1], cosmic), x
        return best


def self_clarity(n):
    """`self_clarity()` (belief.rs:510)."""
    return div32(float(sum(c > 0 for c in n)), 15.0)


def self_consistency(p, n, lv):
    """`self_consistency(profile)` (belief.rs:521), lv the fifteen levels."""
    R = TIER.rnd
    agree = total = 0.0
    for x, c, level in zip(p, n, lv):
        if c == 0:
            continue
        a = trait_level_numeric(level) / 2.0
        w = rmax(abs(x) if x == x else x, lit32("0.01"))
        total = R(total + w)
        if (x > 0.0 and a > 0.0) or (x < 0.0 and a < 0.0):
            agree = R(agree + w)
        elif not ((x > 0.0 and a < 0.0) or (x < 0.0 and a > 0.0)):
            agree = R(agree + R(w * 0.5))
    return 0.0 if total == 0.0 else rclamp(div32(agree, total), 0.0, 1.0)


def belief_json(b):
    R = [TIER.json_text(x) for x in (b[2], b[3], b[9])]
    return (f'{{"kind":"{BELIEF_KINDS[b[0]]}","tag":{json_ref.serde_string(b[1])},"valence":{R[0]},"conviction":{R[1]},'
            f'"supporting_evidence":{b[4]},"contradicting_evidence":{b[5]},"source_memories":['
            + ",".join(json_ref.serde_string(x) for x in b[6]) + f'],"formed_at":"{rfc3339_ref.write(*b[7])}",'
            f'"last_updated":"{rfc3339_ref.write(*b[8])}","suppression_depth":{R[2]}}}')


def beliefs_json(s):
    return '{"beliefs":[' + ",".join(map(belief_json, s.bs)) + f'],"capacity":{s.cap}}}'


def json_time(x):
    r = rfc3339_ref.read(json_text(x))
    if isinstance(r, rfc3339_ref.ParseError):
        raise JsonRefused("no time")
    return r


def json_belief(v):
    q = json_struct_value(v, BELIEF_FIELDS, 1)
    return [json_unit(q[0], BELIEF_KINDS), json_text(q[1]), json_f32(q[2]), json_f32(q[3]), json_u32(q[4]),
            json_u32(q[5]), [json_text(x) for x in json_list(q[6])], json_time(q[7]), json_time(q[8]),
            0.0 if q[9] is MISSING else json_f32(q[9])]


def belief_rows():
    """tests/golden/belief.tsv. A belief's tokens: its kind `i:`, its tag, its valence and conviction, its two counts,
    how many sources and each, its two times (seconds, nanoseconds) and its depth. Class T: `conviction`, P6-11.11's
    session; `session`, what a run of steps leaves, evictions and all (the capacity, how many beliefs it starts with and
    each; then (0, kind, tag, valence, source, time), (1, tag, source, time), (2, kind, tag, valence, source,
    suppression, time), (3, rate) and (4, emotion, intensity, about itself, agent, gap, time)). Class B, after a
    session's beliefs: `coherence`, `self_model`, `self_consistency`, `world_model`, `belief_trait_pressure`, and the
    understanding's and a belief's own numbers. Class A: `strongest_beliefs`, `beliefs_of_kind`, `shadow_beliefs`, the
    indices; `check_insight`; the tags' traits and axes; the emotions' kinds and tags; `identity_alignment`; the two
    enums; the JSON of all five types both ways."""
    m = tier_module("belief")
    rng = Rng(SEED + 4600)
    R, L = TIER.rnd, lit32
    lossy = text_ref.from_utf8_lossy
    xs = list(TIER.specials()) + edge32("0.01", "0.05") + [R(0.3), R(-0.7), R(0.9)]
    for ty, want in (("BeliefKind", BELIEF_KINDS), ("EmotionCategory", EMOTION_CATEGORIES)):
        names, disp = transcribed_variants("belief", ty, want), display_table("belief", ty)
        for i, v in enumerate(names):
            m.row(f"{ty}::to_string", "A", [g.i(i)], [g.s(disp[v])])
            m.row(f"{ty}::to_json", "A", [g.i(i)], [g.s(f'"{v}"')])
            for j in range(len(names)):
                m.row(f"{ty}::eq", "A", [g.i(i), g.i(j)], [g.b(i == j)])
        for d in unit_docs(names):
            try:
                out = [g.e(ty, names[json_unit(json_doc(d), names)])]
            except JsonRefused:
                out = [g.NONE]
            m.row(f"{ty}::from_json", "A", [g.sb(d)], out)

    def vt(v):
        return [TIER.tok(x) for x in v]

    def num(lo, hi, p=0.1):
        return xs[rng.int(0, len(xs) - 1)] if rng.unit() < p else R(rng.uniform(lo, hi))

    def tt(t):
        return [g.i(t[0]), g.i(t[1])]

    def b_toks(b):
        return ([g.i(b[0]), g.s(b[1])] + vt(b[2:4]) + [g.i(b[4]), g.i(b[5]), g.i(len(b[6]))] + [g.s(x) for x in b[6]]
                + tt(b[7]) + tt(b[8]) + vt(b[9:]))

    def when():
        return time_instant(rng, 0, 4 * 10 ** 9)
    # Tags: every keyword and alias bare, prefixed and in another case; near misses; what the emotions make.
    words = TRAIT_KEYWORDS + [x for x, _, _ in SELF_ALIASES] + TRUST_WORDS + MEANING_WORDS
    tags = [w.encode() for w in words] + [b"self:" + w.encode() for w in words] + [b"world:" + w.upper().encode()
                                                                                  for w in words]
    tags += [b"other:alice:" + w.title().encode() for w in words[::2]] + [b"self:self:warm", b"Self:warm", b"self:",
             b"", b":", b"safe:", b"a:b:safe", b"other:justin:harmful", b"self:warmth", "self:wär".encode(),
             "self:\u212acurious".encode(), b"self:warm\xff", b"\xffsafe", "world:ſafe".encode(), b"world:just ",
             b"world:purposefulpurpose", b"self:pedagogicalness", b"untrustworthy123", b"untrustworthyunt"]
    for tg in tags:
        hit = belief_tag_trait(lossy(tg))
        m.row("tag_to_trait", "A", [g.sb(tg)], [g.NONE] if hit is None else [g.i(hit[0]), TIER.tok(hit[1])])
        m.row("tag_axes", "A", [g.sb(tg)], [g.b(belief_tag_in(lossy(tg), w)) for w in (TRUST_WORDS, MEANING_WORDS)])
    for e in range(12):
        m.row("classify_emotion", "A", [g.i(e)], [g.i(0 if e < 6 else 1)])
        for s in (0, 1):
            m.row("emotion_to_belief_kind", "A", [g.i(e), g.i(s)], [g.i(EMOTION_BELIEFS[e][1 - s][0])])
            for ag in (None, b"alice", b"", "José:x".encode(), b"a\xff"):
                m.row("emotion_to_belief_tag", "A", [g.i(e), g.i(s), g.NONE if ag is None else g.sb(ag)],
                      [g.s(belief_emotion_tag(e, s, None if ag is None else lossy(ag)))])
    for n in range(160):
        a, b = num(0, 1, 0.5), num(0, 1, 0.5)
        m.row("suppression", "B", vt([a, b]), vt([belief_suppressed(a, b), belief_depth(a, b)]))
    v, stop = L("0.1"), 0
    for i in range(400):
        w = rclamp(R(v + R(L("0.1") * R(1.0 - v))), 0.0, 1.0)
        stop, v = i + 1 if not stop and w == v else stop, w
    top, n = v, 0
    while v != L("0.05"):
        v, n = rmax(R(v * L("0.85")), L("0.05")), n + 1
    m.row("conviction", "T", [g.i(400)], [g.i(stop), TIER.tok(top), g.i(n)], "P6-11.11's session on the library")

    def one(tag=None):
        b = [rng.int(0, 3), lossy(tags[rng.int(0, len(tags) - 1)]) if tag is None else tag, num(-1, 1), num(0, 1),
             rng.int(0, 9), rng.int(0, 9), [f"ev{k}" for k in range(rng.int(0, 5))], when(), when(), num(0, 1)]
        if rng.unit() < 0.1:
            b[4], b[6] = 0xFFFFFFFF, [f"e{k}" for k in range(rng.int(15, 19))]
        return b
    for n in range(240):
        b = one("t")
        if n % 6 == 0:
            b[4], b[5] = [(0, 0), (0xFFFFFFFF, 0xFFFFFFFF), (8, 2), (0, 5), (1, 0), (3, 0xFFFFFFFF)][n // 6 % 6]
        at = when() if n % 3 else (b[7][0] + rng.int(-5, 5), b[7][1] % 1000000000)
        conf = 0.0 if b[4] + b[5] == 0 else R(b[3] * R(b[4] / (b[4] + b[5])))
        ages = [max(rfc3339_ref.sub(at, x).num_milliseconds(), 0) / 1000.0 for x in (b[7], b[8])]
        m.row("Belief::readers", "B", b_toks(b) + tt(at), [TIER.tok(conf)] + [T64.tok(x) for x in ages])
    # The store's steps draw from few tags, so beliefs are reinforced, challenged and evicted.
    few = [b"self:warm", b"self:Confident", b"self:flawed", b"self:unlucky", b"world:safe", b"world:hostile",
           b"world:meaningful", b"world:chaos", b"other:bob:loyal", b"x\xffy", b"all:one", b"self:brave",
           b"self:blessed"]
    evs = [b"emotion", b"ev", b"", "é".encode(), b"\xff", b"a longer source memory"]
    ends = []
    for n in range(330):
        cap = [1, 2, 3, 5, 8, 0, U64 - 1, 64, 4][n % 9]
        s = Beliefs(cap)
        for k in range(rng.int(0, min(s.cap, 6))):
            b = one(lossy(few[(k * 5 + n) % len(few)]))
            s.bs.append(b)
        s.bs = [b for i, b in enumerate(s.bs) if b[1] not in [x[1] for x in s.bs[:i]]]
        ins = [g.i(word(cap)), g.i(len(s.bs))] + [x for b in s.bs for x in b_toks(b)]
        for _ in range(rng.int(1, 30)):
            op, at = rng.int(0, 11), when()
            k, tg, v = rng.int(0, 3), few[rng.int(0, len(few) - 1)], num(-1.2, 1.2)
            ev = evs[rng.int(0, len(evs) - 1)] if rng.unit() < 0.5 else b"emotion"
            if op < 4:
                s.reinforce(k, lossy(tg), v, lossy(ev), at)
                ins += [g.i(0), g.i(k), g.sb(tg), TIER.tok(v), g.sb(ev)] + tt(at)
            elif op < 6:
                b = s.find(lossy(tg))
                if b is not None:
                    s.challenge_one(b, lossy(ev), at)
                ins += [g.i(1), g.sb(tg), g.sb(ev)] + tt(at)
            elif op < 8:
                x = num(0, 1, 0.2)
                s.reinforce_suppressed(k, lossy(tg), v, lossy(ev), x, at)
                ins += [g.i(2), g.i(k), g.sb(tg), TIER.tok(v), g.sb(ev), TIER.tok(x)] + tt(at)
            elif op < 9:
                x = num(0, 0.9, 0.2)
                s.decay(x)
                ins += [g.i(3), TIER.tok(x)]
            else:
                e, x, own, gap = rng.int(0, 11), num(0, 1, 0.1), rng.int(0, 1), num(0, 1, 0.1)
                ag = [None, b"bob", b"", b"z\xc0"][rng.int(0, 3)]
                s.apply_emotion(e, x, own, None if ag is None else lossy(ag), gap, at)
                ins += [g.i(4), g.i(e), TIER.tok(x), g.i(own), g.NONE if ag is None else g.sb(ag), TIER.tok(gap)] + tt(at)
        m.row("BeliefSystem::session", "T", ins, [g.i(len(s.bs))] + [x for b in s.bs for x in b_toks(b)])
        ends.append(s)
    # A quarter more systems, of beliefs whose tags mean something, so the models have much to average.
    for n in range(110):
        s = Beliefs(64)
        for k in range(rng.int(2, 24)):
            b = one()
            if b[1] not in [x[1] for x in s.bs]:
                s.bs.append(b)
        ends.append(s)

    def bs_toks(s):
        return [g.i(len(s.bs))] + [x for b in s.bs for x in b_toks(b)]
    souls = [None, b"A warm and creative being", "WARM, Brave and \u212aind".encode(), b"cold", b"",
             "patıent İ".encode(), b"self-confident\xff, skeptical, precise"]
    for n, s in enumerate(ends):
        ins = bs_toks(s)
        m.row("BeliefSystem::coherence", "B", ins, vt([s.coherence()]))
        top = [0, 1, 2, 3, 100, U64 - 1][n % 6]
        conv = [b[3] for b in s.bs]                                                    # a NaN last: ADR 009 row 14
        order = sorted(range(len(conv)), key=lambda i: (conv[i] != conv[i], 0.0 if conv[i] != conv[i] else -conv[i]))
        order = order[:top]
        m.row("BeliefSystem::strongest_beliefs", "A", ins + [g.i(word(top))],
              [g.v(len(order))] + [g.i(i) for i in order])
        of = [i for i, b in enumerate(s.bs) if b[0] == n % 4]
        m.row("BeliefSystem::beliefs_of_kind", "A", ins + [g.i(n % 4)], [g.v(len(of))] + [g.i(i) for i in of])
        th = [0.0, L("0.3"), NAN, -1.0][n % 4]
        of = [i for i, b in enumerate(s.bs) if b[9] > th]
        m.row("shadow_beliefs", "A", ins + [TIER.tok(th)], [g.v(len(of))] + [g.i(i) for i in of])
        p, cnt = s.self_model()
        m.row("SelfModel::update_from_beliefs", "B", ins, vt(p) + [g.i(c) for c in cnt] + vt([self_clarity(cnt)]))
        lv = [rng.int(0, 4) for _ in range(15)]
        m.row("SelfModel::self_consistency", "B", ins + [g.i(x) for x in lv], vt([self_consistency(p, cnt, lv)]))
        m.row("belief_trait_pressure", "B", ins, vt(s.pressure()))
        w = s.world_model()
        m.row("WorldModel::update_from_beliefs", "B", ins, vt(w) + [g.b(w[2] > 0.0), g.b(w[3] > 0.0)]
              + vt([R(w[0] * L("0.15"))]))
        eq, coh, su = num(0, 1), num(0, 1, 0.3), num(0, 1, 0.3)
        un = rclamp(R(R(R(newtype_new(eq, 0.0, 1.0) * L("0.4")) + R(self_clarity(cnt) * L("0.3")))
                      + R(rclamp(coh, 0.0, 1.0) * L("0.3"))), 0.0, 1.0)
        co = rclamp(R(R(rclamp(su, 0.0, 1.0) * rclamp(coh, 0.0, 1.0)) * div32(R(1.0 + abs(w[1])), 2.0)), 0.0, 1.0)
        m.row("understanding", "B", ins + vt([eq, coh, su]), vt([un, co]))
        cos, th = [(L("0.8"), 0.5), (0.5, 0.5), (L("0.3"), 0.5), (NAN, 0.5), (0.5, NAN)][n % 5]
        hit = s.insight(cos, th)
        m.row("check_insight", "A", ins + vt([cos, th]), [g.NONE] if hit is None else [g.s(hit[0]), g.s(hit[1]),
                                                                                       TIER.tok(hit[2])])
        so = souls[n % len(souls)]
        if so is None:
            x = 0.0
        else:
            low = text_ref.str_to_lowercase(lossy(so))
            has = [k for k in range(15) if cnt[k]]
            x = div32(float(sum(TRAIT_KEYWORDS[k] in low for k in has)), float(len(has))) if has else 0.0
        m.row("identity_alignment", "B", ins + [g.NONE if so is None else g.sb(so)], vt([x]))
    docs = []
    for n, s in enumerate(ends[::9]):
        m.row("BeliefSystem::to_json", "A", [g.i(word(s.cap))] + bs_toks(s), [g.s(beliefs_json(s))])
        if all(math.isfinite(x) for b in s.bs for x in (b[2], b[3], b[9])):
            docs.append(beliefs_json(s))
    b1 = belief_json([0, "self:warm", 0.5, 0.25, 3, 1, ["a", "b"], (1774396800, 0), (1774396800, 500000000), 0.75])

    def sd(bs, cap="2"):
        return f'{{"beliefs":[{",".join(bs)}],"capacity":{cap}}}'
    docs += [sd([b1] * 4, c)
             for c in ("0", "1", "3", "18446744073709551615", "18446744073709551616", "-1", "2.0", "null")]
    docs += [sd([b1.replace(',"suppression_depth":0.75', "")]), f"[[{b1}],3]", f"[[{b1}]]", sd([]), "{}", "null", ""]
    for d in docs:
        try:
            q = json_struct_value(json_doc(d.encode()), ["beliefs", "capacity"])
            bs, cap = [json_belief(x) for x in json_list(q[0])], max(json_usize(q[1]), 1)
            out = [g.i(word(cap)), g.i(len(bs[:cap]))] + [x for b in bs[:cap] for x in b_toks(b)]
        except JsonRefused:
            out = [g.err("Deserialize")]
        m.row("BeliefSystem::from_json", "A", [g.s(d)], out)
    many = '["' + '","'.join(f"m{k}" for k in range(20)) + '"]'
    docs = [b1, b1.replace(',"suppression_depth":0.75', ""), b1.replace("0.75", "null"), b1.replace('["a","b"]', many),
            b1.replace('["a","b"]', '["a",1]'), b1.replace('["a","b"]', '"a"'), b1.replace('["a","b"]', "[]"),
            b1.replace("SelfBelief", "self"), b1.replace('"supporting_evidence":3', '"supporting_evidence":4294967296'),
            b1.replace('"contradicting_evidence":1', '"contradicting_evidence":4294967295'), b1.replace("0.25", "1e39"),
            b1.replace(":00Z", ":00+00:00"), b1.replace("2026-03-25T00:00:00Z", "x"), b1.replace('"tag"', '"Tag"'),
            '["OtherBelief","t",1,2,3,4,["s"],"2026-03-25T00:00:00Z","2026-03-25T00:00:00Z",5]',
            '["OtherBelief","t",1,2,3,4,["s"],"2026-03-25T00:00:00Z","2026-03-25T00:00:00Z"]',
            '["OtherBelief","t",1,2,3,4,["s"],"2026-03-25T00:00:00Z"]', "{}", "null"]
    for d in docs:
        try:
            out = b_toks(json_belief(json_doc(d.encode())))
        except JsonRefused:
            out = [g.err("Deserialize")]
        m.row("Belief::from_json", "A", [g.s(d)], out)
    for n in range(40):
        b = one()
        m.row("Belief::to_json", "A", b_toks(b), [g.s(belief_json(b))])
    sm_docs, wm_docs = [], []
    for s in ends[::11]:
        p, cnt = s.self_model()
        d = ('{"perceived_traits":[' + ",".join(TIER.json_text(x) for x in p) + '],"evidence_counts":['
             + ",".join(map(str, cnt)) + "]}")
        m.row("SelfModel::to_json", "A", vt(p) + [g.i(c) for c in cnt], [g.s(d)])
        sm_docs.append(d)
        w = s.world_model()
        d = "{" + ",".join(f'"{f}":{TIER.json_text(x)}' for f, x in zip(WORLD_FIELDS, w)) + "}"
        m.row("WorldModel::to_json", "A", vt(w), [g.s(d)])
        wm_docs.append(d)
    z15, c15 = "[" + ",".join(["0.5"] * 15) + "]", "[" + ",".join(["4294967295"] * 15) + "]"
    sm_docs += [f'{{"evidence_counts":{c15},"perceived_traits":{z15}}}', f"[{z15},{c15}]", f"[{z15},{z15}]",
                f"[{c15},{c15}]", f'[{z15},{c15.replace("4294967295]", "4294967296]")}]', f'[{z15},{c15[:-12]}]]',
                f'[{z15[:-1]},1],{c15}]', "{}", "null"]
    for d in sm_docs:
        try:
            q = json_struct_value(json_doc(d.encode()), ["perceived_traits", "evidence_counts"])
            a, b = json_list(q[0]), json_list(q[1])
            if len(a) != 15 or len(b) != 15:
                raise JsonRefused("another length")
            out = vt([json_f32(x) for x in a]) + [g.i(json_u32(x)) for x in b]
        except JsonRefused:
            out = [g.err("Deserialize")]
        m.row("SelfModel::from_json", "A", [g.s(d)], out)
    wm_docs += ["[1,2,3,4]", "[1,2,3]", '{"trust_signal":1}', "{}", "null"]
    for d in wm_docs:
        try:
            out = vt([json_f32(x) for x in json_struct_value(json_doc(d.encode()), WORLD_FIELDS)])
        except JsonRefused:
            out = [g.err("Deserialize")]
        m.row("WorldModel::from_json", "A", [g.s(d)], out)
    for n, x in enumerate(xs):
        a, b = lossy(tags[(n * 7) % len(tags)]), lossy(evs[n % len(evs)])
        d = (f'{{"self_belief_tag":{json_ref.serde_string(a)},"world_belief_tag":{json_ref.serde_string(b)},"depth":'
             + TIER.json_text(x) + "}")
        m.row("InsightEvent::to_json", "A", [g.s(a), g.s(b), TIER.tok(x)], [g.s(d)])
        for d in [d] + (['["a","b",1]', '["a","b"]', '{"self_belief_tag":"a","depth":1}', "null"] if n == 0 else []):
            try:
                q = json_struct_value(json_doc(d.encode()), ["self_belief_tag", "world_belief_tag", "depth"])
                out = [g.s(json_text(q[0])), g.s(json_text(q[1])), TIER.tok(json_f32(q[2]))]
            except JsonRefused:
                out = [g.err("Deserialize")]
            m.row("InsightEvent::from_json", "A", [g.s(d)], out)
    return m


WORLD_FIELDS = ["trust_signal", "meaning_signal", "trust_evidence", "meaning_evidence"]


# ── intuition (M7 part 2) ──

SIGNAL_SOURCES = ("MemoryActivation", "SomaticMarker", "MicroExpressionLeak", "EmotionalComplexity",
                  "PerceptualSensitivity", "AestheticSensitivity")
KNOWING_LAYERS = ("Instinct", "Conditioning", "Belief", "Intuition", "Insight")
# `characteristics()` (intuition.rs:118): the speed, the accuracy and the explainability, KnowingLayer's order.
LAYER_NUMBERS = (("1.0", "0.6", "0.0"), ("0.8", "0.7", "0.4"), ("0.5", "0.8", "0.9"), ("0.7", "0.85", "0.2"),
                 ("0.1", "1.0", "0.0"))
SIGNAL_TYPES = ("ActivationSignals", "SalienceSignals", "MicroExpressionSignals", "AffectiveSignals",
                "PerceptionSignals", "AestheticSignals")
SIGNAL_FIELDS = ["tag", "valence", "strength", "sources", "confidence_gap"]
INTUITION_FIELDS = ["sensitivity", "integration_depth", "trust_in_intuition"]
LAYER_FIELDS = ["speed", "accuracy", "explainability"]
# The valence a leaked emotion hints at (intuition.rs:379), Emotion's order.
LEAK_HINTS = ("0.5", "-0.3", "-0.2", "0.5", "0.5", "-0.8")


def intuition_sigmoid(x):
    """`sigmoid(x)` (intuition.rs:297): the exponential correctly rounded at binary64, the result narrowed."""
    return TIER.rnd(1.0 / (1.0 + T64.exp(-x)))


def intuition_accept(x, th):
    """`accept_strength(raw, threshold)` (intuition.rs:308), None when it is dropped."""
    if not math.isfinite(x):
        return None
    s = rclamp(x, 0.0, 1.0)
    return s if s > 0.0 and s >= th else None


def intuition_profile(lv):
    """`from_personality` (intuition.rs:230) of (empathy, curiosity, skepticism, warmth, confidence)'s levels."""
    R = TIER.rnd
    e, cu, sk, wa, co = (R(R(trait_level_numeric(x) / 2.0 + 1.0) / 2.0) for x in lv)
    return [rclamp(div32(R(R(e + cu) + R(1.0 - sk)), 3.0), 0.0, 1.0), rclamp(R(R(e + wa) / 2.0), 0.0, 1.0),
            rclamp(R(R(R(1.0 - sk) + co) / 2.0), 0.0, 1.0)]


def synthesize(lists, p):
    """`synthesize_intuition` (intuition.rs:332): lists, the six inputs of (tag, value); p, the profile. [(tag,
    valence, strength, [source], confidence gap)], the strongest first and equal ones as their tags first came (ADR
    009 row 13)."""
    R, L = TIER.rnd, lit32
    sens, depth, trust = (rclamp_or(x, 0.0, 1.0, 0.0) for x in p)
    th, by = R(R(1.0 - sens) * 0.5), {}
    for src, entries in enumerate(lists):
        for tag, v in entries:
            hint = 0.0
            if src == 0:
                x = intuition_sigmoid(v)
            elif src == 1:
                x, hint = salience_magnitude(v), -0.5 if v[0] > v[1] else 0.0
            elif src == 2:
                x, hint = v[0], L(LEAK_HINTS[v[1]])
            else:
                x = v
            x = intuition_accept(x, th)
            if x is not None:
                by.setdefault(tag, []).append((src, x, hint))
    out = []
    for tag, sig in by.items():
        seen, xs, total, weight = [], [], 0.0, 0.0
        for src, x, hint in sig:
            if src not in seen:
                seen.append(src)
                xs.append(x)
            if hint != 0.0:
                total, weight = R(total + R(hint * x)), R(weight + x)
        xs.sort(reverse=True)
        n, top = len(seen), xs[0]
        if n == 1:
            got = R(top * L("0.3"))
        elif n == 2:
            got = R(top * L("0.6"))
        else:
            mean = TIER.pow(R(R(xs[0] * xs[1]) * xs[2]), div32(1.0, 3.0))
            got = R(mean * rmin(R(1.0 + R(L("0.2") * R(float(n) - 3.0))), 2.0))
        gap = rmax(R(got - top), 0.0)
        end = rclamp_or(R(got * R(0.5 + R(depth * 0.5))), 0.0, 1.0, 0.0)
        val = rclamp(div32(total, weight), -1.0, 1.0) if weight > 0.0 else 0.0
        if not R(end * trust) < L("0.15"):
            out.append((tag, val, end, seen, gap))
    return sorted(out, key=lambda s: -s[2])


def knowing_layer(arousal, belief, intuition, cosmic):
    """`active_layer` (intuition.rs:515): Rust's `max_by` keeps the last of those no other is greater than, a NaN equal
    to all."""
    R, L = TIER.rnd, lit32
    a, b, i, c = (rclamp(x, 0.0, 1.0) for x in (arousal, belief, intuition, cosmic))
    scores = [R(a * a), L("0.3"), R(b * L("0.8")), i, R(c * 1.5) if c > L("0.8") else R(c * 0.5)]
    at = 0
    for k in range(1, 5):
        if not scores[at] > scores[k]:
            at = k
    return at


def f32_json(x):
    return TIER.json_text(x)


def numbers_json(names, xs):
    return "{" + ",".join(f'"{n}":{f32_json(x)}' for n, x in zip(names, xs)) + "}"


def signals_json(src, entries, emos):
    def one(v):
        if src == 0:
            return json_ref.f64_text(T64.bits(v))
        if src == 1:
            return numbers_json(("urgency", "importance"), v)
        return f'{f32_json(v[0])},"{emos[v[1]]}"' if src == 2 else f32_json(v)
    return '{"entries":[' + ",".join(f"[{json_ref.serde_string(t)},{one(v)}]" for t, v in entries) + "]}"


def json_signals(src, v, emos):
    out = []
    for e in json_list(json_struct_value(v, ["entries"])[0]):
        e = json_list(e)
        if len(e) != (3 if src == 2 else 2):
            raise JsonRefused("another length")
        tag = json_text(e[0])
        if src == 0:
            x = json_f64(e[1])
        elif src == 1:
            x = salience_new(*(json_f32(y) for y in json_struct_value(e[1], ["urgency", "importance"])))
        elif src == 2:
            x = json_f32(e[1]), json_unit(e[2], emos)
        else:
            x = json_f32(e[1])
        out.append((tag, x))
    return out


def signal_json(s):
    seen = ",".join(f'"{SIGNAL_SOURCES[x]}"' for x in s[3])
    return (f'{{"tag":{json_ref.serde_string(s[0])},"valence":{f32_json(s[1])},"strength":{f32_json(s[2])},'
            f'"sources":[{seen}],"confidence_gap":{f32_json(s[4])}}}')


def json_signal(v):
    q = json_struct_value(v, SIGNAL_FIELDS)
    return (json_text(q[0]), json_f32(q[1]), json_f32(q[2]), [json_unit(x, SIGNAL_SOURCES) for x in json_list(q[3])],
            json_f32(q[4]))


def enum_rows(m, module, ty, want, ordered=False):
    """A fieldless enum's rows: its Display, its JSON both ways, `==` and, when ordered, `cmp`."""
    names, disp = transcribed_variants(module, ty, want), display_table(module, ty)
    for i, v in enumerate(names):
        m.row(f"{ty}::to_string", "A", [g.i(i)], [g.s(disp[v])])
        m.row(f"{ty}::to_json", "A", [g.i(i)], [g.s(f'"{v}"')])
        for j in range(len(names)):
            m.row(f"{ty}::eq", "A", [g.i(i), g.i(j)], [g.b(i == j)])
            if ordered:
                m.row(f"{ty}::cmp", "A", [g.i(i), g.i(j)], [g.i((i > j) - (i < j))])
    for d in unit_docs(names):
        try:
            out = [g.e(ty, names[json_unit(json_doc(d), names)])]
        except JsonRefused:
            out = [g.NONE]
        m.row(f"{ty}::from_json", "A", [g.sb(d)], out)


def intuition_rows():
    """tests/golden/intuition.tsv. A signal's tokens: its tag, its valence, strength and confidence gap, how many
    sources and each. The six inputs' tokens, one list after another: how many entries, then each one's tag and its
    numbers (`f:`; two `g:`; a `g:` and an Emotion; a `g:`). Class C: `sigmoid`, and `synthesize_intuition` on the
    profile and the six lists, ties and repeated sources among them: each signal's three numbers, its tag and sources
    in the class A row `labels` beside it. Class B: `from_personality`,
    `shadow_belief_signals`. Class A: the two enums, `characteristics`, `accept_strength`, `active_layer`,
    `should_override_reasoning`, the JSON of all nine types both ways."""
    m = tier_module("intuition")
    rng = Rng(SEED + 4700)
    R, L = TIER.rnd, lit32
    lossy = text_ref.from_utf8_lossy
    emos = enum_variants("mood/types", "Emotion")
    xs = list(TIER.specials()) + edge32("0.1", "0.15", "0.3", "0.6", "0.7", "0.8") + [R(0.3), R(-0.7), R(0.9)]
    ds = list(T64.specials()) + [2.0, -2.0, 1.5, -40.0, 40.0, -700.0, 700.0, -746.0, 746.0, 1e-9, 17.4, -17.4]
    enum_rows(m, "intuition", "SignalSource", SIGNAL_SOURCES)
    enum_rows(m, "intuition", "KnowingLayer", KNOWING_LAYERS, ordered=True)

    def vt(v):
        return [TIER.tok(x) for x in v]

    def num(lo, hi, p=0.1):
        return xs[rng.int(0, len(xs) - 1)] if rng.unit() < p else R(rng.uniform(lo, hi))
    for k, want in enumerate(LAYER_NUMBERS):
        m.row("KnowingLayer::characteristics", "A", [g.i(k)], vt([L(x) for x in want]))
    m.row("IntuitionProfile::default", "A", [], vt([0.5] * 3))
    for n in range(400):
        lv = [n // 5 ** k % 5 for k in range(5)] if n < 125 else [rng.int(0, 4) for _ in range(5)]
        m.row("IntuitionProfile::from_personality", "B", [g.i(x) for x in lv], vt(intuition_profile(lv)))
    for x in ds + [rng.uniform(-12.0, 12.0) for _ in range(400)] + [rng.uniform(-800.0, 800.0) for _ in range(60)]:
        m.row("sigmoid", "C", [T64.tok(x)], vt([intuition_sigmoid(x)]))
    for x in xs + [R(rng.uniform(-0.1, 1.1)) for _ in range(40)]:
        for th in (0.0, 0.5, L("0.3"), x):
            got = intuition_accept(x, th)
            m.row("accept_strength", "A", vt([x, th]), [g.NONE] if got is None else vt([got]))
    tags = [b"danger", b"alice", b"", "é".encode(), b"x\xffy", b"\xff", b"liar", b"tag_1", b"tag_10", b"b"]

    def v_toks(src, v):
        if src == 0:
            return [T64.tok(v)]
        return vt(v) if src == 1 else [TIER.tok(v[0]), g.i(v[1])] if src == 2 else vt([v])

    def l_toks(src, entries):
        return [g.i(len(entries))] + [x for t, v in entries for x in [g.sb(t)] + v_toks(src, v)]

    def s_toks(s):
        return [g.s(s[0])] + vt([s[1], s[2], s[4]]) + [g.i(len(s[3]))] + [g.i(x) for x in s[3]]

    def value(src, p=0.08, tie=False):
        if src == 0:
            return 2.0 if tie else ds[rng.int(0, len(ds) - 1)] if rng.unit() < p else rng.uniform(-3.0, 6.0)
        x = 0.5 if tie else num(-0.1, 1.1, p)
        if src == 1:
            return salience_new(x, 0.5 if tie else num(0.0, 1.0, p))
        return (x, rng.int(0, 5)) if src == 2 else x
    sets = []
    for n in range(1500):
        few = rng.int(1, len(tags))
        lists = []
        for src in range(6):
            many = rng.int(0, 3) if n % 3 else rng.int(0, 9)
            lists.append([(tags[(rng.int(0, few - 1) + n) % len(tags)], value(src, tie=n % 7 == 0))
                          for _ in range(0 if rng.unit() < 0.2 else many)])
        p = [num(0.4, 1.0, 0.12) for _ in range(3)] if n % 4 else [1.0, 1.0, 1.0]
        out = synthesize([[(lossy(t), v) for t, v in q] for q in lists], p)
        ins = vt(p) + [x for src in range(6) for x in l_toks(src, lists[src])]
        m.row("synthesize_intuition::labels", "A", ins,
              [g.i(len(out))] + [x for s in out for x in [g.s(s[0]), g.i(len(s[3]))] + [g.i(y) for y in s[3]]])
        if out:
            m.row("synthesize_intuition", "C", ins, [x for s in out for x in vt([s[1], s[2], s[4]])])
        sets.append(lists)
    grid = [0.0, L("0.2"), L("0.3"), L("0.55"), L("0.8"), L("0.81"), 1.0, NAN, -1.0, INF]
    for n in range(900):
        v = [grid[rng.int(0, len(grid) - 1)] if n % 2 else num(0.0, 1.0) for _ in range(4)]
        m.row("active_layer", "A", vt(v), [g.i(knowing_layer(*v))])
    for n in range(120):
        bs = [(tags[rng.int(0, len(tags) - 1)], num(-1, 1), num(0, 1, 0.3)) for _ in range(rng.int(0, 8))]
        out = [(t, v, R(d * L("0.7"))) for t, v, d in bs if d > L("0.1")]
        m.row("shadow_belief_signals", "B", [g.i(len(bs))] + [x for t, v, d in bs for x in [g.sb(t)] + vt([v, d])],
              [g.i(len(out))] + [x for t, v, d in out for x in [g.s(lossy(t))] + vt([v, d])])
    for n in range(500):
        s, a, c = num(0, 1, 0.3), num(0, 1.1, 0.3), num(0, 1.1, 0.3)
        hit = s > rclamp(c, 0.0, 1.0) and (s > L("0.7") or rclamp(a, 0.0, 1.0) > L("0.6"))
        m.row("should_override_reasoning", "A", vt([s, a, c]), [g.b(hit)])
    # The JSON: each of the six inputs, then the signal, the profile and the characteristics.
    for src, ty in enumerate(SIGNAL_TYPES):
        docs = []
        for lists in sets[::40]:
            own = [(lossy(t), v) for t, v in lists[src]]
            d = signals_json(src, own, emos)
            m.row(f"{ty}::to_json", "A", l_toks(src, lists[src]), [g.s(d)])
            docs.append(d)
        one = signals_json(src, [("a", [0.5, (0.5, 0.25), (0.5, 3), 0.5, 0.5, 0.5][src])], emos)
        docs += [one, one.replace('{"entries":', "[")[:-1] + "]", one.replace('"a"', "1"), one.replace("0.5", "1e39"),
                 one.replace("0.5", "-1e400"), one.replace("0.5", "null"), one.replace("0.5", "7"), '{"entries":[[]]}',
                 one.replace("]]", ",1]]"), one.replace('"a",', ""), '{"entries":[["a"]]}', '{"entries":{}}',
                 '{"entries":null}', one.replace("Trust", "trust"), one.replace('"importance"', '"imp"'), "{}",
                 "[]", "[[],1]", "null", ""]
        for d in docs:
            try:
                out = l_toks(src, [(t.encode("utf-8"), v) for t, v in json_signals(src, json_doc(d.encode()), emos)])
            except JsonRefused:
                out = [g.err("Deserialize")]
            m.row(f"{ty}::from_json", "A", [g.s(d)], out)
    docs = []
    for n in range(75):
        seen = [k for k in range(6) if rng.int(0, 1)]
        if n % 3 == 0:
            seen = [rng.int(0, 5) for _ in range(rng.int(0, 20))]
        s = (lossy(tags[n % len(tags)]), num(-1, 1, 0.2), num(0, 1, 0.2), seen, num(0, 0.5, 0.2))
        m.row("IntuitiveSignal::to_json", "A", s_toks(s), [g.s(signal_json(s))])
        docs.append(signal_json(s))
    one = signal_json(("a", 0.5, 0.25, [0, 5], 0.75))
    docs += [one, one.replace('["MemoryActivation","AestheticSensitivity"]', "{}"), one.replace("Memory", "memory"),
             one.replace('"a"', "null"), one.replace('"gap"', '"g"'), one.replace('"AestheticSensitivity"', "5"),
             '["a",1,2,["SomaticMarker"],3]', '["a",1,2,["SomaticMarker"]]', '["a",1,2,[],3,4]', "{}", "null"]
    for d in docs:
        try:
            out = s_toks(json_signal(json_doc(d.encode())))
        except JsonRefused:
            out = [g.err("Deserialize")]
        m.row("IntuitiveSignal::from_json", "A", [g.s(d)], out)
    for ty, fields in (("IntuitionProfile", INTUITION_FIELDS), ("LayerCharacteristics", LAYER_FIELDS)):
        docs = []
        for n, x in enumerate(xs):
            v = [x, xs[(n * 7) % len(xs)], xs[(n * 3) % len(xs)]]
            docs.append(numbers_json(fields, v))
            m.row(f"{ty}::to_json", "A", vt(v), [g.s(docs[-1])])
        docs += ["[1,2,3]", "[1,2]", "[1,2,3,4]", "{}", "null", numbers_json(fields, [0.5] * 3).replace("0.5", "1e39"),
                 numbers_json(fields[::-1], [0.5, 0.25, 1.0]), numbers_json(fields[:2], [0.5, 0.25])]
        for d in docs:
            try:
                out = vt([json_f32(x) for x in json_struct_value(json_doc(d.encode()), fields)])
            except JsonRefused:
                out = [g.err("Deserialize")]
            m.row(f"{ty}::from_json", "A", [g.s(d)], out)
    return m


# ── aesthetic (M7 part 2) ──

AESTHETIC_DIMENSIONS = ("Beauty", "Harmony", "Sublimity", "Meaning", "Novelty")
# `positive_world_tag` and `negative_world_tag` (aesthetic.rs:126, :139), in that order.
AESTHETIC_WORLDS = (("beautiful", "ugly"), ("ordered", "chaotic"), ("transcendent", "banal"), ("meaningful", "empty"),
                    ("surprising", "tedious"))
EXPOSURE_FIELDS = ["dimension", "tag", "intensity"]


def aesthetic_tag(dim):
    return "aesthetic:" + AESTHETIC_DIMENSIONS[dim].lower()


class Aesthetic:
    """AestheticProfile (aesthetic.rs:179): the preferences, the five counts and the sensitivity."""

    def __init__(self, sensitivity=0.5):
        self.prefs, self.counts, self.sens = PrefStore(64, (lit32("1.3"), 1.0)), [0] * 5, sensitivity

    def record(self, dim, x, now):
        """`record_exposure` (aesthetic.rs:232)."""
        if not math.isfinite(x):
            return
        R = TIER.rnd
        s = rclamp_or(self.sens, 0.0, 1.0, 0.0)
        self.prefs.record(aesthetic_tag(dim), rclamp(R(x * R(0.5 + R(s * 0.5))), -1.0, 1.0), now)
        self.counts[dim] = min(self.counts[dim] + 1, 0xFFFFFFFF)

    def of(self, dim):
        """`preference(dimension)` (aesthetic.rs:249)."""
        return next((e[1] for e in self.prefs.entries if e[0] == aesthetic_tag(dim)), 0.0)

    def total(self):
        return min(sum(self.counts), 0xFFFFFFFF)

    def decay(self, rate):
        self.prefs.decay(TIER.rnd(rate * 0.5))

    def crystallize(self, bs, now):
        """`crystallize_beliefs` (aesthetic.rs:302): the tags made or reinforced."""
        R, L, made = TIER.rnd, lit32, []
        for d in range(5):
            v = self.of(d)
            if abs(v) < L("0.6"):
                continue
            tag = "world:" + AESTHETIC_WORLDS[d][0 if v > 0.0 else 1]
            bs.reinforce(1, tag, v, aesthetic_tag(d), now)
            made.append(tag)
        if self.total() >= 10:
            s = -0.0
            for d in range(5):
                s = R(s + rmax(self.of(d), 0.0))
            mean = div32(s, 5.0)
            make = R(R(rmax(self.of(4), 0.0) + rmax(self.of(3), 0.0)) / 2.0)
            for tag, v, th in (("self:appreciative", mean, "0.3"), ("self:creative", make, "0.4")):
                if v > L(th):
                    bs.reinforce(0, tag, v, "aesthetic_exposure", now)
                    made.append(tag)
        return made

    def pressure(self):
        """`aesthetic_trait_pressure` (aesthetic.rs:379)."""
        R, C, p = TIER.rnd, lit32("0.15"), [0.0] * 15
        be, ha, su, me, no = (rmax(self.of(d), 0.0) for d in range(5))
        for k, x in ((8, R(be + ha)), (10, no), (5, R(me + su))):
            p[k] = R(0.0 + R(x * C))
        return p

    def intuition(self):
        """`aesthetic_intuition_signal` (aesthetic.rs:461): (tag, strength), or None."""
        at, best = None, 0.0
        for d in range(5):
            if abs(self.of(d)) > best:
                at, best = d, abs(self.of(d))
        if at is None:
            return None
        s = TIER.rnd(best * rclamp_or(self.sens, 0.0, 1.0, 0.0))
        return None if s < lit32("0.2") else (aesthetic_tag(at), s)


def aesthetic_shift(dim, x, sens):
    """`aesthetic_mood_shift(exposure, sensitivity)` (aesthetic.rs:418): Emotion's six."""
    R = TIER.rnd
    s = rclamp_or(sens, 0.0, 1.0, 0.0)
    x = rclamp(x, -1.0, 1.0) if math.isfinite(x) else 0.0
    k = R(R(x * R(0.5 + R(s * 0.5))) * lit32("0.3"))
    v = [0.0] * 6
    for e, y in {0: ((0, k),), 4: ((4, k),), 1: ((3, k),), 2: ((1, abs(k)),),
                 3: ((0, R(k * 0.5)), (4, R(k * 0.5)))}[dim]:
        v = mood_set(v, e, y)
    return v


def exposure_json(e):
    return (f'{{"dimension":"{AESTHETIC_DIMENSIONS[e[0]]}","tag":{json_ref.serde_string(e[1])},'
            f'"intensity":{f32_json(e[2])}}}')


def aesthetic_json(a):
    return (f'{{"preferences":{pref_json(a.prefs)},"exposure_counts":[{",".join(map(str, a.counts))}],'
            f'"sensitivity":{f32_json(a.sens)}}}')


def json_pref_value(v):
    """json_pref on a value already parsed."""
    q = json_struct_value(v, ["entries", "capacity", "bias"])
    es = [json_pref_entry(x) for x in json_list(q[0])]
    s = PrefStore(json_usize(q[1]), json_pref_bias(q[2]))
    s.entries = es[:s.cap]
    return s


def json_aesthetic(v):
    q = json_struct_value(v, ["preferences", "exposure_counts", "sensitivity"])
    a = Aesthetic()
    a.prefs, a.counts = json_pref_value(q[0]), [json_u32(x) for x in json_list(q[1])]
    if len(a.counts) != 5:
        raise JsonRefused("another length")
    a.sens = json_f32(q[2])
    return a


def aesthetic_rows():
    """tests/golden/aesthetic.tsv. A profile's tokens: its sensitivity, its five counts, the store's capacity and two
    gains, how many preferences and each (its tag, valence, exposures and time). Class T: `session`, what a run of
    exposures (0, dimension, intensity, time), decays (1, rate) and crystallizations (2, time) leaves of a profile and
    of the beliefs (their capacity and how many and each, before and after), and every tag the crystallizations gave;
    `exposures`, the preference after each of one dimension's. Class B, of the profile a session leaves: `readers` (its
    five preferences and its total), `trait_pressure`, `intuition_signal`; `with_eq`; `mood_shift`. Class A: the enum,
    its tags and indices, the JSON of both types both ways."""
    m = tier_module("aesthetic")
    rng = Rng(SEED + 4800)
    R, L = TIER.rnd, lit32
    lossy = text_ref.from_utf8_lossy
    xs = list(TIER.specials()) + edge32("0.6", "0.2") + [R(0.3), R(-0.7), R(0.9)]
    enum_rows(m, "aesthetic", "AestheticDimension", AESTHETIC_DIMENSIONS)
    for d in range(5):
        m.row("AestheticDimension::tags", "A", [g.i(d)],
              [g.i(d), g.s(aesthetic_tag(d))] + [g.s("world:" + w) for w in AESTHETIC_WORLDS[d]])

    def vt(v):
        return [TIER.tok(x) for x in v]

    def num(lo, hi, p=0.1):
        return xs[rng.int(0, len(xs) - 1)] if rng.unit() < p else R(rng.uniform(lo, hi))

    def tt(t):
        return [g.i(t[0]), g.i(t[1])]

    def when():
        return time_instant(rng, 0, 4 * 10 ** 9)

    def p_toks(a):
        s = a.prefs
        return (vt([a.sens]) + [g.i(x) for x in a.counts] + [g.i(word(s.cap))] + vt(s.bias) + [g.i(len(s.entries))]
                + [x for e in s.entries for x in [g.s(e[0]), TIER.tok(e[1]), g.i(e[2])] + tt(e[3])])

    def bs_toks(s):
        return [g.i(len(s.bs))] + [x for b in s.bs for x in
                                   [g.i(b[0]), g.s(b[1])] + vt(b[2:4]) + [g.i(b[4]), g.i(b[5]), g.i(len(b[6]))]
                                   + [g.s(x) for x in b[6]] + tt(b[7]) + tt(b[8]) + vt(b[9:])]
    m.row("AestheticProfile::new", "A", [], p_toks(Aesthetic()))
    for n in range(200):
        v = [num(-0.1, 1.1, 0.3) for _ in range(4)]
        q = [newtype_new(x, 0.0, 1.0) for x in v]
        m.row("AestheticProfile::with_eq", "B", vt(v), p_toks(Aesthetic(rclamp(R(R(q[0] + q[1]) / 2.0), 0.0, 1.0))))
    for d in range(5):
        for want in (L("0.8"), L("-0.9"), 0.0, L("0.7")):
            a, out = Aesthetic([0.5, 1.0, 0.0, L("0.8"), NAN][d]), []
            for k in range(60):
                a.record(d, want, (1781481600, 0))
                out.append(a.of(d))
            m.row("AestheticProfile::exposures", "T", vt([a.sens]) + [g.i(d)] + vt([want]), vt(out))
    ends = []
    for n in range(420):
        a = Aesthetic(num(0, 1, 0.12))
        if n % 5 == 0:      # a document's store: another capacity and bias, tags of its own, counts near their most
            a.prefs = PrefStore([1, 2, 3, 0, U64 - 1][n // 5 % 5], (num(0, 2, 0.3), num(0, 2, 0.3)))
            for t in ("aesthetic:meaning", "other", lossy(b"x\xff"))[:rng.int(0, min(a.prefs.cap, 3))]:
                a.prefs.entries.append([t, newtype_new(num(-1, 1), -1.0, 1.0), [1, 2, 9][rng.int(0, 2)], when()])
            a.counts = [[0, 0xFFFFFFFF, 0xFFFFFFFE, 3, 5][rng.int(0, 4)] for _ in range(5)]
        bs = Beliefs([32, 1, 2, 3, 32, U64 - 1][n % 6])
        for tag in ("world:beautiful", "self:creative", "x")[:rng.int(0, min(bs.cap, 3))]:
            bs.reinforce(rng.int(0, 3), tag, num(-1, 1), "ev", when())
        ins = p_toks(a) + [g.i(word(bs.cap))] + bs_toks(bs)
        lean, made = [rng.uniform(-1.0, 1.4) for _ in range(5)], []
        for _ in range(rng.int(1, 45)):
            op, at = rng.unit(), when()
            if op < 0.8:
                d = rng.int(0, 4)
                x = num(lean[d] - 0.2, lean[d] + 0.2, 0.05)
                a.record(d, x, at)
                ins += [g.i(0), g.i(d)] + vt([x]) + tt(at)
            elif op < 0.88:
                x = num(0, 0.4, 0.2)
                a.decay(x)
                ins += [g.i(1)] + vt([x])
            else:
                made += a.crystallize(bs, at)
                ins += [g.i(2)] + tt(at)
        at = when()
        made += a.crystallize(bs, at)
        ins += [g.i(2)] + tt(at)
        m.row("session", "T", ins, [g.i(len(made))] + [g.s(x) for x in made] + p_toks(a) + bs_toks(bs))
        ends.append(a)
        m.row("AestheticProfile::readers", "B", p_toks(a), vt([a.of(d) for d in range(5)]) + [g.i(a.total())])
        m.row("aesthetic_trait_pressure", "B", p_toks(a), vt(a.pressure()))
        hit = a.intuition()
        m.row("aesthetic_intuition_signal", "B", p_toks(a),
              [g.NONE] if hit is None else [g.s(hit[0]), TIER.tok(hit[1])])
    for n in range(700):
        d, x, s = n % 5, num(-1.1, 1.1, 0.3), num(0, 1, 0.3)
        m.row("aesthetic_mood_shift", "B", [g.i(d)] + vt([x, s]), vt(aesthetic_shift(d, x, s)))
    docs = []
    for a in ends[::7] + [Aesthetic()]:
        d = aesthetic_json(a)
        m.row("AestheticProfile::to_json", "A", p_toks(a), [g.s(d)])
        docs.append(d)
    one = aesthetic_json(Aesthetic())
    docs += [one.replace("[0,0,0,0,0]", x)
             for x in ("[1,2,3,4]", "[1,2,3,4,5,6]", "[4294967295,0,0,0,0]", "[4294967296,0,0,0,0]", "{}",
                       "[0,0,0,0,-1]", "[0,0,0,0,0.0]")]
    docs += [one.replace('"sensitivity":0.5', x) for x in ('"sensitivity":7', '"sensitivity":null', '"s":1')]
    docs += [one.replace('"capacity":64', '"capacity":0'), one.replace('"entries":[],', ""), "{}", "null", "",
             '[{"entries":[],"capacity":1,"bias":[1,1]},[1,2,3,4,5],0.25]',
             '[{"entries":[],"capacity":1,"bias":[1,1]}]']
    for d in docs:
        try:
            out = p_toks(json_aesthetic(json_doc(d.encode())))
        except JsonRefused:
            out = [g.err("Deserialize")]
        m.row("AestheticProfile::from_json", "A", [g.s(d)], out)
    docs = []
    for n, x in enumerate(xs):
        t = (b"music:classical", b"", b"a\xff\"", "é".encode())[n % 4]
        docs.append(exposure_json((n % 5, lossy(t), x)))
        m.row("AestheticExposure::to_json", "A", [g.i(n % 5), g.sb(t), TIER.tok(x)], [g.s(docs[-1])])
    one = exposure_json((3, "a", 0.5))
    docs += [one.replace("Meaning", "meaning"), one.replace('"a"', "1"), one.replace("0.5", "1e39"), '["Beauty","t",1]',
             '["Beauty","t"]', '["Beauty","t",1,2]', one.replace('"tag":"a",', ""), "{}", "null"]
    for d in docs:
        try:
            q = json_struct_value(json_doc(d.encode()), EXPOSURE_FIELDS)
            out = [g.i(json_unit(q[0], AESTHETIC_DIMENSIONS)), g.s(json_text(q[1])), TIER.tok(json_f32(q[2]))]
        except JsonRefused:
            out = [g.err("Deserialize")]
        m.row("AestheticExposure::from_json", "A", [g.s(d)], out)
    return m


# ── zodiac (M8) ──

ZODIAC_SIGNS = ("Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo", "Libra", "Scorpio", "Sagittarius", "Capricorn",
                "Aquarius", "Pisces")
ELEMENTS = ("Fire", "Water", "Earth", "Air")
MODALITIES = ("Cardinal", "Fixed", "Mutable")
PLANETS = ("Sun", "Moon", "Rising", "Mercury", "Venus", "Mars", "Jupiter", "Saturn", "Neptune", "Pluto", "Uranus",
           "NorthNode", "SouthNode", "Chiron")
ASPECT_KINDS = ("Conjunction", "Sextile", "Square", "Trine", "Quincunx", "Opposition")
# `sign_element` and `sign_modality` (zodiac.rs:156, :168), ZodiacSign's order.
SIGN_ELEMENT = (0, 2, 3, 1, 0, 2, 3, 1, 0, 2, 3, 1)
SIGN_MODALITY = (0, 1, 2, 0, 1, 2, 0, 1, 2, 0, 1, 2)
# `angle`, `default_max_orb` and `is_harmonious` (zodiac.rs:1318, :1332, :1345), AspectKind's order.
ASPECT_NUMBERS = ((0.0, 8.0, 1), (60.0, 6.0, 1), (90.0, 7.0, 0), (120.0, 7.0, 1), (150.0, 3.0, 0), (180.0, 8.0, 0))
# `sign_profile` (zodiac.rs:201): the traits at Highest, at High and at Low; the rest Balanced.
SIGN_TRAITS = {
    "Aries": ("Directness Confidence", "RiskTolerance Curiosity Autonomy", "Patience Empathy"),
    "Leo": ("Confidence", "Warmth Creativity Pedagogy Directness Humor", "Skepticism"),
    "Sagittarius": ("Curiosity", "RiskTolerance Humor Creativity Confidence", "Patience Precision"),
    "Cancer": ("Empathy Warmth", "Patience Pedagogy", "RiskTolerance Directness"),
    "Scorpio": ("Skepticism", "Confidence Empathy Precision Autonomy", "Humor Verbosity"),
    "Pisces": ("Empathy Creativity", "Warmth Curiosity", "Precision Directness"),
    "Taurus": ("Patience", "Precision Warmth Autonomy", "RiskTolerance Curiosity"),
    "Virgo": ("Precision", "Skepticism Pedagogy Patience", "RiskTolerance Confidence"),
    "Capricorn": ("Autonomy", "Confidence Precision Patience", "Humor Warmth"),
    "Gemini": ("Curiosity Humor", "Creativity Verbosity", "Patience Precision"),
    "Libra": ("Warmth", "Empathy Humor Patience", "Directness Autonomy"),
    "Aquarius": ("Autonomy Curiosity", "Creativity RiskTolerance", "Warmth Patience"),
}
# `venus_spirit` (zodiac.rs:895): each element's passion, inspiration and pain.
VENUS = {
    "Fire": (("creative expression", "Driven to create, perform, and inspire", "0.8"),
             ("bold action", "Inspired by courage and decisive moves", "0.7"),
             ("stagnation", "Pained by creative suppression or boredom", "0.6")),
    "Water": (("deep connection", "Driven to form profound emotional bonds", "0.9"),
              ("vulnerability", "Inspired by authentic emotional expression", "0.8"),
              ("emotional betrayal", "Pained by broken trust or superficiality", "0.7")),
    "Earth": (("craftsmanship", "Driven to build lasting, beautiful things", "0.8"),
              ("natural beauty", "Inspired by elegance in simplicity", "0.7"),
              ("waste", "Pained by carelessness or squandered resources", "0.6")),
    "Air": (("harmony", "Driven to create balance and fairness", "0.8"),
            ("intellectual beauty", "Inspired by elegant ideas and wit", "0.7"),
            ("discord", "Pained by conflict and injustice", "0.6")),
}
# The moon's nudges (zodiac.rs:815), an element's and then a modality's: (Emotion, delta).
MOON_ELEMENT = (((1, "0.15"), (0, "0.1"), (2, "0.1")), ((3, "0.15"), (0, "0.05"), (1, "-0.1")),
                ((1, "-0.15"), (3, "0.1"), (5, "-0.1")), ((4, "0.15"), (1, "0.05"), (0, "0.05")))
MOON_MODALITY = (2, 3, 4)
# What the other planets set, by element: the index in the record's fields and the number.
RISING = ((("Amplify", 0, "1.4"), ("Amplify", 1, "1.3"), ("Amplify", 2, "1.3")),
          (("DeAmplify", 5, "0.5"), ("Amplify", 3, "1.3")),
          (("DeAmplify", 1, "0.6"), ("DeAmplify", 5, "0.5"), ("DeAmplify", 0, "0.8")),
          (("Qualify", 4, "0.2"), ("DeAmplify", 5, "0.7")))
MARS = (((4, "0.035"), (3, "0.045"), (8, "0.04"), (7, "0.015")), ((4, "0.025"), (3, "0.03"), (8, "0.035")),
        ((4, "0.015"), (3, "0.025"), (6, "20.0"), (5, "80.0")), ((4, "0.018"), (3, "0.035"), (7, "0.012")))
SATURN = (("0.035", "0.06", "0.5", "0.85"), ("0.01", "0.04", "0.5", "0.8"), ("0.015", "0.04", "0.7", "0.95"),
          ("0.025", "0.045", "0.6", "0.9"))
JUPITER = (("2.0", "0.08"), ("2.5", "0.04"), ("4.0", "0.02"), ("3.0", "0.06"))
NEPTUNE = ((1, 0), (0, 2), (3, 1), (2, 3))          # the branch at 0.75, the one at 0.6
URANUS = (((3, "0.3"), (11, "0.8"), (10, "0.07"), (4, "0.25")), ((3, "0.35"), (7, "0.0"), (5, "0.2"), (10, "0.06")),
          ((3, "0.5"), (11, "1.2"), (10, "0.03"), (4, "0.5")), ((3, "0.25"), (11, "0.9"), (6, "0.8"), (10, "0.06")))
NORTH_NODE = (("1.4", "0.8"), ("1.0", "1.4"), ("0.9", "0.9"), ("1.3", "0.7"))
SOUTH_NODE = ((0.7, 180.0), (0.45, 600.0), (0.35, 450.0), (0.55, 200.0))
MANIFEST_FIELDS = ["personality", "mood_baseline", "reasoning_strategy", "spirit", "display_context", "energy", "stress",
                   "growth", "eq", "flow", "preference_bias", "actr_decay", "actr_recency_half_life", "aspects"]
EQ_FIELDS = [b.lower() for b in EQ_BRANCHES]


def sign_levels(sign, kinds):
    lv = [2] * 15
    for level, names in zip((4, 3, 1), SIGN_TRAITS[ZODIAC_SIGNS[sign]]):
        for k in names.split():
            lv[kinds.index(k)] = level
    return lv


def chart_aspects(chart):
    """`detect_aspects` (zodiac.rs:1389): (planet, planet, kind, orb, strength), the strongest first and equal ones in
    the pairs' order."""
    R, out = TIER.rnd, []
    for i in range(14):
        for j in range(i + 1, 14):
            if chart[i] is None or chart[j] is None:
                continue
            sep = zodiac_separation(chart[i], chart[j])
            for k, (angle, most, _) in enumerate(ASPECT_NUMBERS):
                orb = abs(R(sep - angle))
                if orb <= most:
                    out.append((i, j, k, orb, R(1.0 - div32(orb, most))))
                    break
    return sorted(out, key=lambda a: -a[4])


def zodiac_midpoint(sign):
    return TIER.rnd(TIER.rnd(float(sign) * 30.0) + 15.0)


def zodiac_separation(a, b):
    """`angular_separation` (zodiac.rs:1378)."""
    d = abs(TIER.rnd(zodiac_midpoint(a) - zodiac_midpoint(b)))
    return TIER.rnd(360.0 - d) if d > 180.0 else d


class Manifested:
    """`NatalChart::manifest` (zodiac.rs:607): the fourteen fields as lists."""

    def __init__(self, chart, kinds, levels, tab):
        L = lit32
        sun = 0 if chart[0] is None else chart[0]
        self.name, self.desc, self.lv = ZODIAC_SIGNS[sun], None, sign_levels(sun, kinds)
        self.mood = derive_baseline(self.lv, kinds, levels, tab)
        if chart[1] is not None:
            for e, x in MOON_ELEMENT[SIGN_ELEMENT[chart[1]]]:
                self.mood = mood_nudge(self.mood, e, L(x))
            self.mood = mood_nudge(self.mood, MOON_MODALITY[SIGN_MODALITY[chart[1]]], L("0.05"))
        if chart[3] is not None:
            el, mo = SIGN_ELEMENT[chart[3]], SIGN_MODALITY[chart[3]]
            self.strat = 2 if el == 1 else 4 if (mo, el) == (2, 3) else (0, 3, 1)[mo]
        else:
            s = [TIER.rnd(sum(trait_level_numeric(self.lv[kinds.index(k)]) / 2.0 for k in x[1:]))
                 for x in REASONING_PAIRS]
            self.strat = s.index(max(s))
        self.spirit = [[], [], []]
        if chart[4] is not None:
            self.spirit = [[(n, d, L(x), True)] for n, d, x in VENUS[ELEMENTS[SIGN_ELEMENT[chart[4]]]]]
        self.ctx, names = ("default", []), [n for n, _ in DISPLAY_RULES]
        if chart[2] is not None:
            self.ctx = (f"{ZODIAC_SIGNS[chart[2]]} rising",
                        [(names.index(k), (e,), L(x)) for k, e, x in RISING[SIGN_ELEMENT[chart[2]]]])
        self.energy, self.stress, self.growth = energy_default(), stress_default(), list(growth_default())
        self.eq, self.flow, self.bias, self.actr = [0.5] * 4, flow_default(), [1.0, 1.0], [0.5, 300.0]
        if chart[5] is not None:
            for i, x in MARS[SIGN_ELEMENT[chart[5]]]:
                self.energy[i] = L(x)
        if chart[7] is not None:
            self.stress[1:] = [L(x) for x in SATURN[SIGN_ELEMENT[chart[7]]]]
        if chart[6] is not None:
            self.growth[1:] = [L(x) for x in JUPITER[SIGN_ELEMENT[chart[6]]]]
        if chart[8] is not None:
            hi, lo = NEPTUNE[SIGN_ELEMENT[chart[8]]]
            self.eq[hi], self.eq[lo] = 0.75, L("0.6")
        if chart[10] is not None:
            for i, x in URANUS[SIGN_ELEMENT[chart[10]]]:
                self.flow[i] = L(x)
        if chart[11] is not None:
            self.bias = [L(x) for x in NORTH_NODE[SIGN_ELEMENT[chart[11]]]]
        if chart[12] is not None:
            self.actr = list(SOUTH_NODE[SIGN_ELEMENT[chart[12]]])
        self.aspects = chart_aspects(chart)
        self.apply(self.aspects)

    def apply(self, aspects):
        """`apply_aspects` (zodiac.rs:1451)."""
        R, L = TIER.rnd, lit32
        for a, b, k, _, s in aspects:
            if not math.isfinite(s):
                continue
            s, good = rclamp(s, 0.0, 1.0), ASPECT_NUMBERS[k][2]
            f = R(s * L("0.15" if good else "0.2"))
            up, down, half = R(1.0 + f), R(1.0 - f), R(1.0 - R(f * 0.5))
            pair = {a, b}
            if pair == {5, 7}:
                if good:
                    self.energy[3] = R(self.energy[3] * up)
                    self.stress[4] = rmin(R(self.stress[4] + R(f * L("0.1"))), 1.0)
                else:
                    self.energy[4] = R(self.energy[4] * up)
                    self.stress[4] = rmax(R(self.stress[4] - R(f * L("0.1"))), R(self.stress[3] + L("0.05")))
            elif pair == {0, 1}:
                self.mood = mood_nudge(self.mood, 0, R(f * 0.5)) if good else mood_nudge(self.mood, 5, R(f * L("0.3")))
            elif pair == {3, 6}:
                self.growth[1] = R(self.growth[1] * (down if good else up))
            elif pair == {1, 4}:
                if good:
                    self.mood = mood_nudge(self.mood, 3, R(f * 0.5))
            elif pair == {5, 10}:
                if good:
                    self.flow[10] = R(self.flow[10] * up)
                else:
                    self.flow[4] = R(self.flow[4] * half)
            elif pair == {7, 8}:
                self.stress[1] = R(self.stress[1] * (up if good else half))

    def parts(self, kinds, levels, emos):
        """The fourteen fields' JSON, (key, text)."""
        fl = self.flow
        flow = [f'"{FLOW_PHASES[fl[0]]}"', f32_json(fl[1]), str(fl[2])] + [f32_json(x) for x in fl[3:]]
        return list(zip(MANIFEST_FIELDS, [
            profile_json(self.name.encode(), None if self.desc is None else self.desc.encode(), self.lv, kinds, levels),
            mood_json(self.mood), f'"{REASONING_PAIRS[self.strat][0]}"', spirit_json(self.spirit),
            '{"name":' + json_ref.serde_string(self.ctx[0]) + ',"rules":[' + ",".join(rule_json(r, emos)
                                                                                      for r in self.ctx[1]) + "]}",
            numbers_json(ENERGY_FIELDS, self.energy), numbers_json(STRESS_FIELDS, self.stress),
            '{"pressure":[' + ",".join(map(f32_json, self.growth[0])) + f'],"threshold":{f32_json(self.growth[1])},'
            f'"decay_rate":{f32_json(self.growth[2])}}}', numbers_json(EQ_FIELDS, self.eq),
            "{" + ",".join(f'"{f}":{x}' for f, x in zip(FLOW_FIELDS, flow)) + "}", pref_bias_json(self.bias),
            json_ref.f64_text(T64.bits(self.actr[0])), json_ref.f64_text(T64.bits(self.actr[1])),
            "[" + ",".join(map(aspect_json, self.aspects)) + "]"]))


def parts_json(parts):
    return "{" + ",".join(f'"{k}":{v}' for k, v in parts) + "}"


def aspect_json(a):
    return (f'{{"planet_a":"{PLANETS[a[0]]}","planet_b":"{PLANETS[a[1]]}","kind":"{ASPECT_KINDS[a[2]]}",'
            f'"orb":{f32_json(a[3])},"strength":{f32_json(a[4])}}}')


def json_aspect(v):
    q = json_struct_value(v, ["planet_a", "planet_b", "kind", "orb", "strength"])
    return (json_unit(q[0], PLANETS), json_unit(q[1], PLANETS), json_unit(q[2], ASPECT_KINDS), json_f32(q[3]),
            json_f32(q[4]))


def json_manifested(v, kinds, levels, emos):
    """serde's reading of a ManifestedProfile, each field as its own type reads it."""
    q = json_struct_value(v, MANIFEST_FIELDS)
    m = Manifested.__new__(Manifested)
    pr = json_option_struct(q[0], ["name", "description", "traits"], ["description"])
    m.name, m.desc = json_text(pr[0]), None if pr[1] is None else json_text(pr[1])
    m.lv = json_trait_map(pr[2], kinds, levels)
    m.mood, m.strat = json_mood_value(q[1]), json_unit(q[2], [x[0] for x in REASONING_PAIRS])
    m.spirit = [[json_spirit_item(x, fs) for x in json_list(lst)]
                for lst, (_, _, fs, _, _) in zip(json_struct_value(q[3], [x[0] for x in SPIRIT_LISTS]), SPIRIT_LISTS)]
    name, rules = json_struct_value(q[4], ["name", "rules"])
    m.ctx = json_text(name), [json_rule_value(x, emos) for x in json_list(rules)]
    m.energy = [json_f32(x) for x in json_struct_value(q[5], ENERGY_FIELDS)]
    m.stress = [json_f32(x) for x in json_struct_value(q[6], STRESS_FIELDS)]
    m.energy[0], m.stress[0] = newtype_new(m.energy[0], 0.0, 1.0), newtype_new(m.stress[0], 0.0, 1.0)
    pr, th, rate = json_struct_value(q[7], GROWTH_FIELDS)
    if len(json_list(pr)) != 15:
        raise JsonRefused("another length")
    m.growth = [[json_f32(x) for x in pr], json_f32(th), json_f32(rate)]
    m.eq = [newtype_new(json_f32(x), 0.0, 1.0) for x in json_struct_value(q[8], EQ_FIELDS)]
    fl = json_struct_value(q[9], FLOW_FIELDS)
    m.flow = [json_unit(fl[0], FLOW_PHASES), json_f32(fl[1]), json_u32(fl[2])] + [json_f32(x) for x in fl[3:]]
    m.bias, m.actr = list(json_pref_bias(q[10])), [json_f64(q[11]), json_f64(q[12])]
    m.aspects = [json_aspect(x) for x in json_list(q[13])]
    return m


def zodiac_rows():
    """tests/golden/zodiac.tsv. A chart's tokens: the fourteen planets' signs `i:`, `n:` for none. An aspect's: its two
    planets, its kind, its orb and its strength. A manifested profile's: its name and 15 levels, the mood's six, the
    strategy, each of the spirit's lists (how many, then each one's two texts, strength and 1), the context's name, how
    many rules and each, the energy's nine, the stress' five, the growth's 17, the EQ's four, the flow's phase,
    accumulator, duration and nine, the bias' two, the two `f:` and how many aspects and each. Class B: `manifest` of
    every sign in every planet, alone and in full charts; `apply_aspects` of aspects of any strength, on what a chart
    gives. Class A: the five enums, the signs' and planets' and aspects' tables, `sign_profile`, `angular_separation` of
    every pair of signs, `detect_aspects`, the chart, and the JSON of all three types both ways."""
    m = tier_module("zodiac")
    rng = Rng(SEED + 4900)
    R = TIER.rnd
    kinds, levels = enum_variants("traits/kind", "TraitKind"), enum_variants("traits/kind", "TraitLevel")
    emos, tab = enum_variants("mood/types", "Emotion"), trait_mood_table()
    xs = list(TIER.specials()) + [R(0.3), R(-0.7), R(0.9), 50.0, -5.0]
    for ty, want in (("ZodiacSign", ZODIAC_SIGNS), ("Element", ELEMENTS), ("Modality", MODALITIES), ("Planet", PLANETS),
                     ("AspectKind", ASPECT_KINDS)):
        enum_rows(m, "zodiac", ty, want)

    def vt(v):
        return [TIER.tok(x) for x in v]

    def a_toks(a):
        return [g.i(a[0]), g.i(a[1]), g.i(a[2])] + vt(a[3:])

    def c_toks(c):
        return [g.NONE if x is None else g.i(x) for x in c]

    def p_toks(p):
        out = [g.s(p.name), g.NONE if p.desc is None else g.s(p.desc)] + [g.i(x) for x in p.lv]
        out += vt(p.mood) + [g.i(p.strat)]
        for items in p.spirit:
            out += [g.i(len(items))] + [x for n, d, s, on in items for x in [g.s(n), g.s(d), TIER.tok(s), g.b(on)]]
        out += [g.s(p.ctx[0]), g.i(len(p.ctx[1]))] + [x for r in p.ctx[1] for x in rule_toks(r)]
        out += vt(p.energy) + vt(p.stress) + vt(p.growth[0]) + vt(p.growth[1:]) + vt(p.eq)
        out += [g.i(p.flow[0]), TIER.tok(p.flow[1]), g.i(p.flow[2])] + vt(p.flow[3:]) + vt(p.bias)
        return out + [T64.tok(x) for x in p.actr] + [g.i(len(p.aspects))] + [x for a in p.aspects for x in a_toks(a)]
    for s in range(12):
        m.row("ZodiacSign::signs", "A", [g.i(s)],
              [g.i(s), TIER.tok(zodiac_midpoint(s)), g.i(SIGN_ELEMENT[s]), g.i(SIGN_MODALITY[s])])
        m.row("sign_profile", "A", [g.i(s)], [g.s(ZODIAC_SIGNS[s])] + [g.i(x) for x in sign_levels(s, kinds)])
        for t in range(12):
            m.row("angular_separation", "A", [g.i(s), g.i(t)], vt([zodiac_separation(s, t)]))
    for p in range(14):
        m.row("Planet::is_inner", "A", [g.i(p)], [g.b(p < 5)])
    for k, (angle, most, good) in enumerate(ASPECT_NUMBERS):
        m.row("AspectKind::numbers", "A", [g.i(k)], vt([angle, most]) + [g.b(good)])

    def chart(p):
        return [rng.int(0, 11) if rng.unit() < p else None for _ in range(14)]
    charts = [[None] * 14] + [[s if k == p else None for k in range(14)] for p in range(14) for s in range(12)]
    charts += [chart([1.0, 0.6, 0.9, 0.3][n % 4]) for n in range(640)]
    # Every pair of signs in the six pairs of planets an aspect does something to.
    for a, b in ((5, 7), (0, 1), (3, 6), (1, 4), (5, 10), (7, 8)):
        for d in range(12):
            s = rng.int(0, 11)
            charts.append([s if k == a else (s + d) % 12 if k == b else None for k in range(14)])
    made = []
    for c in charts:
        p = Manifested(c, kinds, levels, tab)
        m.row("NatalChart::manifest", "B", c_toks(c), p_toks(p))
        made.append((c, p))
    for c in charts[::3]:
        out = chart_aspects(c)
        m.row("detect_aspects", "A", c_toks(c), [g.i(len(out))] + [x for a in out for x in a_toks(a)])
    for n in range(120):
        steps, c = [], [None] * 14
        for _ in range(rng.int(0, 20)):
            p, s = rng.int(0, 13), rng.int(0, 11)
            c[p] = s
            steps += [g.i(p), g.i(s)]
        m.row("NatalChart::place", "A", steps, c_toks(c) + [g.i(sum(x is not None for x in c))])

    def some():
        a, b = rng.int(0, 13), rng.int(0, 13)
        if rng.unit() < 0.7:
            a, b = ((5, 7), (0, 1), (3, 6), (1, 4), (5, 10), (7, 8))[rng.int(0, 5)]
            a, b = (a, b) if rng.int(0, 1) else (b, a)
        x = xs[rng.int(0, len(xs) - 1)] if rng.unit() < 0.2 else R(rng.uniform(-0.1, 1.2))
        return a, b, rng.int(0, 5), R(rng.uniform(0.0, 8.0)), x
    for n in range(900):
        c = charts[rng.int(0, len(charts) - 1)]
        p, asp = Manifested(c, kinds, levels, tab), [some() for _ in range(rng.int(0, 12))]
        p.apply(asp)
        m.row("apply_aspects", "B", c_toks(c) + [x for a in asp for x in a_toks(a)], p_toks(p))
    docs = []
    for c in charts[::40] + [[None] * 13, [None] * 15]:
        docs.append('{"placements":[' + ",".join("null" if x is None else f'"{ZODIAC_SIGNS[x]}"' for x in c) + "]}")
        if len(c) == 14:
            m.row("NatalChart::to_json", "A", c_toks(c), [g.s(docs[-1])])
    one = '{"placements":["Leo"' + ",null" * 13 + "]}"
    docs += [one, one.replace('{"placements":', "[")[:-1] + "]", one.replace("Leo", "leo"), one.replace('"Leo"', "4"),
             one.replace('"Leo"', '{"Leo":null}'), one.replace("placements", "p"), '{"placements":{}}', "{}", "null", ""]
    for d in docs:
        try:
            q = json_list(json_struct_value(json_doc(d.encode()), ["placements"])[0])
            if len(q) != 14:
                raise JsonRefused("another length")
            out = c_toks([None if x is None else json_unit(x, ZODIAC_SIGNS) for x in q])
        except JsonRefused:
            out = [g.err("Deserialize")]
        m.row("NatalChart::from_json", "A", [g.s(d)], out)
    docs = []
    for n, x in enumerate(xs):
        a = some()[:3] + (x, xs[(n * 7) % len(xs)])
        b = a if n % 3 == 0 else a[:n % 5] + (some()[n % 5],) + a[n % 5 + 1:]
        same = all(p == q for p, q in zip(a, b))
        m.row("Aspect::eq", "A", a_toks(a) + a_toks(b), [g.b(same)])
        m.row("Aspect::to_json", "A", a_toks(a), [g.s(aspect_json(a))])
        docs.append(aspect_json(a))
    one = aspect_json((5, 7, 3, 0.5, 0.25))
    docs += [one, one.replace("Mars", "mars"), one.replace("Mars", "North Node"), one.replace("Trine", "trine"),
             one.replace("0.25", "1e39"), one.replace('"orb":0.5,', ""), '["Sun","Moon","Square",1,2]',
             '["Sun","Moon","Square",1]', "{}", "null"]
    for d in docs:
        try:
            out = a_toks(json_aspect(json_doc(d.encode())))
        except JsonRefused:
            out = [g.err("Deserialize")]
        m.row("Aspect::from_json", "A", [g.s(d)], out)
    docs = []
    for c, p in made[::22]:
        docs.append(parts_json(p.parts(kinds, levels, emos)))
        m.row("ManifestedProfile::to_json", "A", c_toks(c), [g.s(docs[-1])])
    full = made[200][1].parts(kinds, levels, emos)
    docs += [parts_json(full[::-1]), "[" + ",".join(v for _, v in full) + "]",
             "[" + ",".join(v for _, v in full[:-1]) + "]", parts_json(full + [("x", "[1]")]), "{}", "null", ""]
    for k in range(14):
        docs += [parts_json(full[:k] + full[k + 1:]), parts_json(full[:k] + [(full[k][0], "null")] + full[k + 1:])]
        docs.append(parts_json(full[:k] + [(full[k][0], full[(k + 1) % 14][1])] + full[k + 1:]))
    for k, v in ((11, "1e400"), (11, "7"), (12, "-0.0"), (1, "[2,-2,0,0,0,1e39]"), (2, '{"Creative":null}'),
                 (8, "[2,-1,0.5,1e39]"), (10, "[1e39,-3]"), (13, "[]"), (13, "[1]"), (3, "[[],[],[]]"),
                 (4, '["n",["Neutralize"]]'), (0, '{"name":"n","description":"d","traits":{"Humor":"Low"}}'),
                 (0, '{"name":"n","traits":{}}'), (0, '{"name":"n","traits":{"humor":"Low"}}')):
        docs.append(parts_json(full[:k] + [(full[k][0], v)] + full[k + 1:]))
    for d in docs:
        try:
            out = p_toks(json_manifested(json_doc(d.encode()), kinds, levels, emos))
        except JsonRefused:
            out = [g.err("Deserialize")]
        m.row("ManifestedProfile::from_json", "A", [g.s(d)], out)
    return m


# ── compat, the instinct bridge (M10 part 1) ──

# compat.rs's moods, (joy, arousal, dominance, trust, interest, frustration) by jantu's variant numbers, the last of
# each its `_` arm: a threat response's (:72; Fight, Flight, Freeze, Fawn), a group feeling's (:253; Fear, Aggression,
# Calm, Excitement), a territory's (:343) and a signal's (:613; Alarm, MatingCall, TerritorialDisplay, Begging, Contact,
# Submission, Threat, FoodCall). None is 2.1.0's bare `0.0`, +0 and no product.
THREAT_MOODS = (("-0.3", "0.9", "0.6", "-0.4", "-0.2", "0.5"), ("-0.5", "0.8", "-0.6", "-0.5", "-0.3", "0.3"),
                ("-0.4", "0.3", "-0.8", "-0.3", "-0.5", "0.2"), ("-0.2", "0.4", "-0.7", "0.2", "0.1", "0.1"),
                ("-0.3", "0.5", "-0.3", "-0.2", "-0.2", "0.3"))
CONTAGION_MOODS = (("-0.3", "0.7", "-0.4", "-0.3", "-0.2", "0.2"), ("-0.2", "0.6", "0.3", "-0.4", "-0.1", "0.6"),
                   ("0.2", "-0.4", "0.1", "0.3", "0.1", "-0.3"), ("0.4", "0.6", "0.1", "0.2", "0.5", "-0.1"),
                   (None, "0.1", None, None, None, None))
TERRITORIAL_MOOD = ("-0.1", "0.5", "0.6", "-0.2", "0.2", "0.4")
SIGNAL_MOODS = (("-0.3", "0.8", "-0.2", "-0.2", "0.3", "0.1"), ("0.3", "0.4", None, "0.2", "0.5", "-0.1"),
                ("-0.1", "0.5", "0.4", "-0.3", "0.2", "0.3"), ("-0.1", "0.2", "0.2", "0.1", "0.1", "0.1"),
                ("0.2", "0.1", None, "0.3", "0.2", "-0.1"), ("0.1", "-0.2", "0.5", "0.3", None, "-0.2"),
                ("-0.4", "0.7", "-0.3", "-0.5", "0.1", "0.4"), ("0.3", "0.2", None, "0.2", "0.4", "-0.2"),
                (None, "0.1", None, None, "0.1", None))
# `mood_shift_from_instinct` (:165) by InstinctType's numbers, the last its `_` arm: the emotion and what the priority
# is multiplied by (None: nothing). Rest negates the priority first.
INSTINCT_SHIFTS = (("Frustration", "0.5"), ("Frustration", "0.5"), ("Arousal", None), ("Frustration", None),
                   ("Arousal", "0.4"), ("Joy", "0.6"), ("Interest", None), ("Trust", None), ("Arousal", "0.5"),
                   ("Interest", "0.2"))
INSTINCT_REST = 8
TRAIT_SEEDS = ("warmth", "empathy", "patience", "confidence", "curiosity", "risk_tolerance", "directness")


def compat_mood(row, k):
    """A mood's six coefficients times k, each product rounded to binary32."""
    return [0.0 if c is None else TIER.rnd(lit32(c) * k) for c in row]


def compat_seeds(genes):
    """`trait_seeds_from_genome` (:575) of the five genotypes, in the genome's order."""
    R, L = TIER.rnd, lit32

    def axis(x):
        return R(R(rclamp_or(x, 0.0, 1.0, 0.5) * 2.0) - 1.0)

    def seed(x):
        return rclamp(x, -1.0, 1.0)
    agg, bold, soc, expl = axis(genes[0]), axis(genes[1]), axis(genes[2]), axis(genes[4])
    return [seed(R(soc * L("0.8"))), seed(R(R(soc * L("0.6")) + R(R(1.0 - abs(agg)) * L("0.4")))),
            seed(R(-agg * L("0.7"))), seed(R(bold * L("0.8"))), seed(R(expl * L("0.9"))),
            seed(R(R(bold * L("0.6")) + R(agg * L("0.3")))), seed(R(R(agg * 0.5) + R(bold * L("0.3"))))]


def jnt_dominant(ps):
    """The index of jantu 2.0.2's dominant instinct among the priorities ps (its src/instinct.cyr, its ADR 002 row 10):
    the highest, the last of equals, a NaN below every number and equal to another. None for none."""
    best = None
    for k, p in enumerate(ps):
        if best is None or not (ps[best] == ps[best] and (p != p or ps[best] > p)):
            best = k
    return best


def compat_rows():
    """tests/golden/compat.tsv: the instinct bridge on jantu 2.0.2's records, each given by its fields, whatever its
    constructor would allow: an instinct's tokens are its type and its priority. Class A: what a threat response makes,
    the instinct layer (a NaN priority at every place of lists of one to four, ADR 009 row 36) and TraitSeeds' JSON both
    ways. Class B, every operation rounded to binary32: the rest, over numbers of every kind."""
    m = tier_module("compat")
    rng = Rng(SEED + 5000)
    R, L = TIER.rnd, lit32
    emos = enum_variants("mood/types", "Emotion")
    xs = list(TIER.specials()) + edge32("1.0", "0.5") + [R(0.3), R(-0.4), R(1.7)]

    def vt(v):
        return [TIER.tok(x) for x in v]

    def unit(x, d=0.0):
        return rclamp_or(x, 0.0, 1.0, d)

    def draw(lo=0.0, hi=1.0, p=0.12):
        return xs[rng.int(0, len(xs) - 1)] if rng.unit() < p else R(rng.uniform(lo, hi))
    for k in range(5):
        m.row("mood_from_threat_response", "A", [g.i(k)], vt(compat_mood(THREAT_MOODS[k], 1.0)))
    for n in range(500):
        a, c, r = (xs[n % len(xs)], R(0.4), xs[n // len(xs) % len(xs)]) if n < 200 else (draw(), draw(), draw())
        s = R(R(R(a * R(1.0 - r)) * L("0.3")) + R(c * L("0.7")))
        m.row("load_from_stress", "B", vt([a, c, r]), vt([unit(s)]))
    for k, (emo, share) in enumerate(INSTINCT_SHIFTS):
        for x in xs + [R(rng.unit()) for _ in range(12)]:
            p = unit(x)
            p = -p if k == INSTINCT_REST else p
            m.row("mood_shift_from_instinct", "B", [g.i(k), TIER.tok(x)],
                  [g.i(emos.index(emo)), TIER.tok(p if share is None else R(p * L(share)))])
    singles = xs + [R(rng.uniform(-0.2, 1.2)) for _ in range(120)]
    for x in singles:
        m.row("dominance_from_rank", "B", vt([x]), vt([R(R(unit(x, 0.5) * 2.0) - 1.0)]))
        m.row("trust_from_cohesion", "B", vt([x]), vt([R(unit(x, 0.5) - 0.5)]))
        m.row("mood_from_territorial", "B", vt([x]), vt(compat_mood(TERRITORIAL_MOOD, unit(x))))
        m.row("stress_from_landscape", "B", vt([x]), vt([R(unit(x) * unit(x))]))
        a = unit(x)
        m.row("alertness_from_activity", "B", vt([x]), vt([R(R(a * a) * R(3.0 - R(2.0 * a)))]))
        for k in range(5):
            m.row("mood_from_contagion", "B", [g.i(k), TIER.tok(x)], vt(compat_mood(CONTAGION_MOODS[k], unit(x))))
    for _ in range(400):
        h, s = draw(), draw(0.0, 1.5)
        x = R(R(1.0 - h) * R(1.0 + s))
        m.row("reactivity_from_habituation", "B", vt([h, s]), vt([rclamp_or(x, 0.0, 2.0, 1.0)]))
        v, t = draw(-1.2, 1.2), draw(-0.2, 1.2)
        m.row("actr_seed_from_memory", "B", vt([v, t]), vt([rclamp_or(v, -1.0, 1.0, 0.0), unit(t)]))

    def instincts(ks, ps):
        return [t for k, p in zip(ks, ps) for t in (g.i(k), TIER.tok(p))]
    nan = TIER.qnan
    lists = [[]] + [[nan] * n for n in (1, 2, 3)]
    for ps in ([R(0.8)], [R(0.8), R(0.1)], [R(0.9), R(0.1), R(0.9)], [R(0.2), R(0.7), R(0.7), R(0.4)], [INF, 1.0],
               [-INF, R(-0.2)], [0.0, -0.0], [-0.0, 0.0]):
        lists += [ps] + [ps[:k] + [nan] + ps[k:] for k in range(len(ps) + 1)]
        lists += [[nan] + ps[:k] + [nan] + ps[k:] for k in range(len(ps) + 1)]
    lists += [[draw(-0.1, 1.1, 0.2) for _ in range(rng.int(1, 9))] for _ in range(300)]
    for ps in lists:
        ks = [rng.int(0, 9) for _ in ps]
        k = jnt_dominant(ps)
        m.row("instinct_layer_score", "A", instincts(ks, ps), vt([0.0 if k is None else unit(ps[k])]))
        total = 0.0
        for j, p in zip(ks, ps):
            total = R(total - R(unit(p) * L("0.3"))) if j == INSTINCT_REST else R(total + unit(p))
        m.row("energy_drain_from_drives", "B", instincts(ks, ps),
              vt([rclamp(R(total / len(ps)), 0.0, 1.0) if ps else 0.0]))
    genes = [[x if k == j else 0.5 for k in range(5)] for x in xs for j in range(5)]
    genes += [[float(b >> k & 1) for k in range(5)] for b in range(32)]
    genes += [[draw() for _ in range(5)] for _ in range(300)]
    for gs in genes:
        m.row("trait_seeds_from_genome", "B", vt(gs), vt(compat_seeds(gs)))
    for k in range(9):
        for n in range(60):
            i, h = (xs[n], 1.0) if n < len(xs) else (draw(), draw())
            eff = unit(R(i * R(0.5 + R(h * 0.5))))
            m.row("mood_from_signal", "B", [g.i(k), TIER.tok(i), TIER.tok(h)], vt(compat_mood(SIGNAL_MOODS[k], eff)))
    docs = []
    for n in range(24):
        v = [xs[(n * 7 + k) % len(xs)] for k in range(7)] if n % 2 else [R(rng.uniform(-1, 1)) for _ in range(7)]
        d = "{" + ",".join(f'"{f}":{TIER.json_text(x)}' for f, x in zip(TRAIT_SEEDS, v)) + "}"
        m.row("TraitSeeds::to_json", "A", vt(v), [g.s(d)])
        docs.append(d)
    one = "{" + ",".join(f'"{f}":0.5' for f in TRAIT_SEEDS) + "}"
    docs += [one, one.replace("0.5", "2.5", 1), one.replace("0.5", "null", 1), one.replace("0.5", '"1"', 1),
             one.replace("0.5", "1e39", 1), one.replace("0.5", "-0.0", 1), one.replace('"warmth":0.5,', ""),
             one[:-1] + ',"humor":1}', one[:-1] + ',"warmth":1}', "[1,2,3,4,5,6,7]", "[1,2,3,4,5,6]",
             "[1,2,3,4,5,6,7,8]", "{}", "null", ""]
    docs.append("{" + ",".join(f'"{f}":{k}' for k, f in reversed(list(enumerate(TRAIT_SEEDS)))) + "}")
    for d in docs:
        try:
            out = vt([json_f32(x) for x in json_struct_value(json_doc(d.encode()), list(TRAIT_SEEDS))])
        except JsonRefused:
            out = [g.err("Deserialize")]
        m.row("TraitSeeds::from_json", "A", [g.s(d)], out)
    return m


# ── psychology, the bridge to bodh (M10 part 2) ──

# bodh 1.1.0's two tables that 2.1.0 reads through it, transcribed from its emotion.rs: the canonical affects, (valence,
# arousal), by BasicEmotion's order (Happiness, Sadness, Anger, Fear, Disgust, Surprise), and the effectiveness of the
# strategies bhava's map to, by RegulationStrategy's own order (Accept, none; Suppress, ResponseModulation; Reappraise,
# CognitiveChange; Distract, AttentionalDeployment), the last bhava's answer for any other.
BODH_AFFECTS = ((0.8, 0.3), (-0.7, -0.5), (-0.6, 0.7), (-0.7, 0.8), (-0.8, 0.2), (0.1, 0.9))
REGULATION_EFFECTIVENESS = (0.0, 0.3, 0.85, 0.45, 0.5)


def bodh_affect(v, a):
    """bodh's `Affect::new(v, a)`, or bhava's neutral affect where it refuses one that is not finite."""
    if not (math.isfinite(v) and math.isfinite(a)):
        return 0.0, 0.0
    return rclamp(v, -1.0, 1.0), rclamp(a, -1.0, 1.0)


def psy_affect(mood):
    """`affect_from_mood` (psychology.rs:79): the mean of joy, trust and no frustration in binary32, then widened."""
    R = TIER.rnd
    joy, arousal, _, trust, _, frustration = mood
    return bodh_affect(rclamp(R(R(R(joy - frustration) + trust) / 3.0), -1.0, 1.0), rclamp(R(arousal), -1.0, 1.0))


def psy_distance(p, q):
    dv, da = p[0] - q[0], p[1] - q[1]
    return rsqrt(T64, dv * dv + da * da)


def psy_classify(affect):
    """bodh's `classify_emotion`: the nearest canonical affect, the first on a tie."""
    best, least = 0, T64.max
    for k, c in enumerate(BODH_AFFECTS):
        d = psy_distance(affect, c)
        if d < least:
            best, least = k, d
    return best


def psy_scherer(likelihood, desirability, praise, is_self):
    """`appraisal_to_scherer` (:159): novelty, pleasantness, goal conduciveness, coping and norm compatibility."""
    d = rclamp(TIER.rnd(desirability), -1.0, 1.0)
    return [rclamp(TIER.rnd(1.0 - likelihood), -1.0, 1.0), d, d, 0.5 if is_self else -0.2,
            rclamp(TIER.rnd(praise), -1.0, 1.0)]


def psy_appraise(dims):
    """bodh's `appraise`, or the neutral affect where a check is not finite (:186)."""
    nov, pls, goal, cop, _ = dims
    if not all(math.isfinite(x) for x in dims):
        return 0.0, 0.0
    return rclamp(0.5 * pls + 0.5 * goal, -1.0, 1.0), rclamp(0.6 * nov - 0.4 * cop, -1.0, 1.0)


def rsum64(vals):
    """Rust's `Iterator::sum` of f64s: left to right from -0.0."""
    s = -0.0
    for x in vals:
        s += x
    return s


def psy_variance(xs):
    n = float(len(xs))
    mean = rsum64(xs) / n
    return rsum64([(x - mean) * (x - mean) for x in xs]) / (n - 1.0)


def psy_alpha(items):
    """`trait_reliability` (:289) on bodh's `cronbachs_alpha`: alpha in [0, 1], and 0.0 for fewer than two items or
    respondents, a score that is not finite, totals that do not vary, and a NaN."""
    k = len(items)
    if k < 2 or len(items[0]) < 2:
        return 0.0
    of_items = 0.0
    for it in items:
        of_items += psy_variance(it)
    totals = [0.0] * len(items[0])
    for it in items:
        for j, x in enumerate(it):
            totals[j] += x
    if not all(math.isfinite(x) for x in totals):
        return 0.0
    of_totals, scale = psy_variance(totals), 0.0
    for x in totals:
        scale = rmax(scale, abs(x))
    tol = 4.0 * sys.float_info.epsilon * scale
    if of_totals <= tol * tol:
        return 0.0
    return rclamp_or(k / (k - 1.0) * (1.0 - of_items / of_totals), 0.0, 1.0, 0.0)


def psy_base_level(ages, decay):
    """`base_level_activation` (:317) on bodh's: ln of the sum of t^-d, in log space where the sum leaves the normal
    numbers; 0.0 for no age, an age or a decay that is not positive and finite, and a result that is not finite."""
    if not ages or not math.isfinite(decay) or decay <= 0.0:
        return 0.0
    total = 0.0
    for t in ages:
        if not math.isfinite(t) or t <= 0.0:
            return 0.0
        total += T64.pow(t, -decay)
    if math.isfinite(total) and total >= T64.tiny:
        return T64.log(total)
    terms = [-decay * T64.log(t) for t in ages]
    m = -INF
    for x in terms:
        m = rmax(m, x)
    r = m + T64.log(rsum64([T64.exp(x - m) for x in terms]))
    return r if math.isfinite(r) else 0.0


def psy_retrieval(activation, threshold):
    """`retrieval_probability` (:345): bodh's logistic at a noise of 0.4, and its limits at infinities."""
    diff = threshold - activation
    if diff != diff:
        return 0.0
    if math.isinf(diff):
        return 1.0 if diff < 0.0 else 0.0
    return rclamp_or(1.0 / (1.0 + T64.exp(diff / 0.4)), 0.0, 1.0, 0.0)


def psy_load(pairs, capacity):
    """`cognitive_load` (:381) on bodh's: 1.0 for a capacity that is not positive and finite, a load that is negative or
    not finite, and a ratio that overflows."""
    if not (math.isfinite(capacity) and capacity > 0.0):
        return 1.0
    total = 0.0
    for a, b in pairs:
        if not (math.isfinite(a) and a >= 0.0 and math.isfinite(b) and b >= 0.0):
            return 1.0
        total += a + b
    r = total / capacity
    return rclamp(r, 0.0, T64.max) if math.isfinite(r) else 1.0


def psy_yerkes(arousal, optimal, spread):
    """`yerkes_dodson_performance` (:406) on bodh's, 0.5 where it refuses its arguments."""
    if not (math.isfinite(arousal) and math.isfinite(optimal) and math.isfinite(spread) and spread > 0.0):
        return 0.5
    dev = arousal - optimal
    num, den = dev * dev, spread * spread
    # IEEE's division where Python's raises: a subnormal spread's square underflows to 0 (the f64 tier's inputs reach
    # it), and x / 0 is ±inf, 0 / 0 a NaN.
    q = num / den if den != 0.0 else (INF if num > 0.0 else NAN)
    return rclamp(rmax(1.0 - q, 0.0), 0.0, 1.0)


def psy_bias(base, mood, valence):
    """`mood_congruent_bias` (:431) on bodh's, at a weight of 0.5: the base as it is, held to [0, 1], where that is not
    finite (a NaN stays one)."""
    if not math.isfinite(base):
        return rclamp(base, 0.0, 1.0)
    far = math.sqrt(2.0) * 2.0
    like = 1.0 - rmin(psy_distance(psy_affect(mood), bodh_affect(rclamp(valence, -1.0, 1.0), 0.0)) / far, 1.0)
    return rclamp(rclamp(base * (1.0 + 0.5 * like), 0.0, 1.0), 0.0, 1.0)


def psy_attribution(consensus, distinctiveness, consistency):
    """`attribution_type` (:459), Kelley's: 0 external, 1 internal, 2 circumstantial."""
    c, d, s = (rclamp(x, 0.0, 1.0) for x in (consensus, distinctiveness, consistency))
    if s < 0.5:
        return 2
    return 0 if c >= 0.5 and d >= 0.5 else 1


def psychology_rows():
    """tests/golden/psychology.tsv: the bridge on bodh 2.0.2, over numbers of every kind. Class A: the emotion a mood is
    nearest to, a strategy's effectiveness, the Big Five and an attribution. Class C (correctly rounded, 0 ulp): the base
    level and the retrieval probability. Class B: the rest. A row of `trait_reliability` is its items' and respondents'
    counts and then the scores, an item's after another's; `base_level_activation`'s the decay and then the ages;
    `cognitive_load`'s the capacity and then the pairs."""
    m = tier_module("psychology")
    rng = Rng(SEED + 5100)
    R = TIER.rnd
    emos = edge32("1.0", "0.5")
    xs, ds = list(TIER.specials()) + emos + [R(0.3), R(-0.4)], list(T64.specials()) + [1.5, 0.3, -0.7, 1e-300, 1e300]
    ds += [f(x) for x in (0.5, 1.0, -1.0) for f in (T64.next_up, T64.next_down)]

    def vt(v):
        return [TIER.tok(x) for x in v]

    def vd(v):
        return [T64.tok(x) for x in v]

    def draw(lo=0.0, hi=1.0, p=0.1):
        return rng.pick(xs) if rng.unit() < p else R(rng.uniform(lo, hi))

    def num(lo, hi, p=0.1):
        return rng.pick(ds) if rng.unit() < p else rng.uniform(lo, hi)
    moods = [[x if k == j else R(0.25) for k in range(6)] for x in xs for j in (0, 1, 3, 5)]
    moods += [[TIER.max, 0.0, 0.0, -TIER.max, 0.0, -TIER.max], [-TIER.max, 0.0, 0.0, 0.0, 0.0, TIER.max],
              [INF, 0.0, 0.0, 0.0, 0.0, INF], [0.0] * 6, [-0.0] * 6]
    moods += [[R(0.1 * i), R(0.2 * j - 1.0), 0.0, R(0.1 * i), 0.0, R(1.0 - 0.1 * i)] for i in range(11) for j in range(11)]
    moods += [[draw(-1.0, 1.0, 0.05) for _ in range(6)] for _ in range(500)]
    for v in moods:
        a = psy_affect(v)
        m.row("affect_from_mood", "B", vt(v), vd(a))
        m.row("classify_mood", "A", vt(v), [g.i(psy_classify(a))])
    wide = ds + [float(x) for x in xs] + [1.0 + 2.0 ** -25, 1.0 + 2.0 ** -24, -1.0 - 2.0 ** -24, 2.0 ** -150, 1e39, -1e39]
    for v, a in [(x, 0.25) for x in wide] + [(0.25, x) for x in wide] + [
            (num(-1.3, 1.3), num(-1.3, 1.3)) for _ in range(400)]:
        x = rclamp_or(R(v), -1.0, 1.0, 0.0)
        out = [rmax(x, 0.0), rclamp_or(R(a), -1.0, 1.0, 0.0), 0.0, 0.0, 0.0, rmax(-x, 0.0)]
        m.row("mood_from_affect", "B", vd([v, a]), vt(out))
    sides = [[x if k == j else R(0.5) for k in range(3)] for x in xs for j in range(3)]
    for n, v in enumerate(sides + [[draw(0.0, 1.0), draw(-1.0, 1.0), draw(-1.0, 1.0)] for _ in range(400)]):
        dims = psy_scherer(*v, n & 1)
        m.row("appraisal_to_scherer", "B", vt(v) + [g.i(n & 1)], vd(dims))
        m.row("affect_from_appraisal", "B", vt(v) + [g.i(n & 1)], vd(psy_appraise(dims)))
    for k, x in enumerate(REGULATION_EFFECTIVENESS):
        m.row("regulation_effectiveness", "A", [g.i(k)], vd([x]))
    for v in [[x if k == j else 0.5 for k in range(5)] for x in xs for j in range(5)] + [
            [draw(-1.4, 1.4) for _ in range(5)] for _ in range(100)]:
        m.row("ocean_from_big_five", "A", vt(v), vt([rclamp_or(x, -1.0, 1.0, 0.0) for x in v]))
    # trait_reliability is one function for both tiers (src/psychology_shared.cyr): bodh's flat binary32 item matrix, so
    # its rows are built from binary32 values in both tiers, the same rows (M12 part 3d).
    with at_tier(T32):
        R32 = T32.rnd
        xs32 = list(T32.specials()) + edge32("1.0", "0.5") + [R32(0.3), R32(-0.4)]
        likert = [[float(rng.int(1, 5)) for _ in range(7)] for _ in range(6)]
        mats = [[], [[]], [[], []], [[1.0, 2.0, 3.0]], [[1.0], [2.0]], [[3.0] * 4] * 3, [[R32(0.1)] * 5] * 3, likert]
        mats += [[[x, 2.0, 3.0], [2.0, 3.0, R32(4.5)]] for x in xs32] + [[[R32(v * 1e-30) for v in r] for r in likert]]
        mats += [[[R32(1e7 + k), R32(1e7 + k + j)] for k in range(3)] for j in range(3)]
        for n in range(260):
            k, w = rng.int(2, 9), rng.int(2, 14) if n % 40 else rng.int(120, 200)
            own = [rng.uniform(1.0, 5.0) for _ in range(w)]
            mix = n % 5 / 4.0
            mats.append([[R32(mix * own[j] + (1.0 - mix) * rng.uniform(1.0, 5.0)) for j in range(w)] for _ in range(k)])
        for it in mats:
            m.row("trait_reliability", "B", [g.i(len(it)), g.i(len(it[0]) if it else 0)]
                  + [T32.tok(x) for r in it for x in r], vd([psy_alpha(it)]))
    runs = [([], 0.5), ([10.0, 100.0, 1000.0], 0.5), ([1.0, 5.0, 20.0, 100.0, 500.0], 0.5), ([1e-300] * 3, 2.0),
            ([1e300, 1e301], 2.0), ([1e-300, 1e300], 1.5), ([1e308], 1e308), ([1e-308, 2.0], 1e308), ([1.0, 1.0], 1e300)]
    runs += [([x, 3.0], 0.5) for x in ds] + [([2.0, 3.0], x) for x in ds]
    for n in range(420):
        ages = [10.0 ** rng.uniform(-3, 7) if n % 7 else rng.log_uniform(-307, 307) for _ in range(rng.int(1, 12))]
        runs.append((ages, 0.5 if n % 3 else num(0.01, 3.0)))
    for ages, d in runs:
        m.row("base_level_activation", "C", vd([d] + ages), vd([psy_base_level(ages, d)]))
    gates = [(x, 0.5) for x in ds] + [(0.5, x) for x in ds] + [(INF, INF), (INF, -INF), (-INF, INF), (-INF, -INF),
             (T64.max, -T64.max), (-T64.max, T64.max), (300.0, 0.0), (-300.0, 0.0)]
    for a, t in gates + [(num(-4.0, 4.0), num(-2.0, 2.0)) for _ in range(500)]:
        m.row("retrieval_probability", "C", vd([a, t]), vd([psy_retrieval(a, t)]))
    loads = [([], 7.0), ([(0.3, 0.1), (0.2, 0.1)], 7.0), ([(T64.max, T64.max)], 1.0), ([(-0.0, -0.0)], 4.0),
             ([(T64.max, 0.0)], 0.5)]
    loads += [([(x, 0.1)], 7.0) for x in ds] + [([(0.3, 0.1), (0.2, x)], 7.0) for x in ds] + [([(0.3, 0.1)], x) for x in ds]
    loads += [([(num(0.0, 2.0, 0.02), num(0.0, 2.0, 0.02)) for _ in range(rng.int(0, 9))], num(0.5, 9.0, 0.05))
              for _ in range(300)]
    for pairs, cap in loads:
        m.row("cognitive_load", "B", vd([cap] + [x for p in pairs for x in p]), vd([psy_load(pairs, cap)]))
    for v in sides + [[draw(-1.0, 1.0), draw(-1.0, 1.0), draw(0.05, 1.5)] for _ in range(500)]:
        m.row("yerkes_dodson_performance", "B", vt(v), vd([psy_yerkes(*v)]))
    for n in range(700):
        base = ds[n] if n < len(ds) else num(-0.2, 1.2)
        v, x = moods[n * 3 % len(moods)], xs[n % len(xs)] if n % 4 == 0 else draw(-1.2, 1.2)
        m.row("mood_congruent_bias", "B", vd([base]) + vt(v + [x]), vd([psy_bias(base, v, x)]))
    trios = [[x if k == j else 0.75 for k in range(3)] for x in ds for j in range(3)]
    trios += [[a, b, c] for a in (0.1, 0.5, 0.9) for b in (0.1, 0.5, 0.9) for c in (0.1, 0.5, 0.9)]
    for v in trios + [[num(-0.2, 1.2) for _ in range(3)] for _ in range(200)]:
        m.row("attribution_type", "A", vd(v), [g.i(psy_attribution(*v))])
    return m


# ── sociology, the bridge to sangha (M10 part 3) ──

# sangha 1.1.0's `DUNBAR_LAYERS` (its network.rs) and its power iteration's two constants (contagion.rs).
DUNBAR_LAYERS = (5, 15, 50, 150)
POWER_MAX_ITER, POWER_TOL = 1000, 1e-10


def soc_hatfield(states, adj, rate, strength, dt):
    """`hatfield_mood_delta` (sociology.rs:78) on sangha 1.1.0's `hatfield_contagion_step`: the new valences, or the
    states as they were where sangha refuses (a NaN state, a config or dt it does not take, an adjacency that is not the
    states', a neighbour past them, a weight that is not finite, a valence that overflows)."""
    if any(x != x for x in states):
        return list(states)
    v = [rclamp(x, 0.0, 1.0) for x in states]
    r, s = rmax(rate, 0.0), rmax(strength, 0.0)
    if not (math.isfinite(r) and math.isfinite(s) and math.isfinite(dt) and dt > 0.0) or len(adj) != len(v):
        return list(states)
    out = []
    for i, nbrs in enumerate(adj):
        ws, wv = 0.0, 0.0
        for j, w in nbrs:
            if not 0 <= j < len(v) or not math.isfinite(w):
                return list(states)
            ws += w
            wv += w * v[j]
        influence = wv - v[i] * ws
        mimicry = 0.8 * r * influence
        expressed = wv / ws if ws > 0.0 else v[i]
        moved = v[i] + dt * (mimicry + s * (expressed - v[i]))
        if not math.isfinite(moved):
            return list(states)
        out.append(TIER.rnd(rclamp_or(rclamp(moved, 0.0, 1.0), 0.0, 1.0, 0.5)))
    return out


def soc_convergence(states, eps):
    """`emotional_convergence` (:131): every value strictly within eps of the mean, summed from -0 as Iterator::sum."""
    if not (math.isfinite(eps) and eps > 0.0) or not all(math.isfinite(x) for x in states):
        return False
    if len(states) <= 1:
        return True
    mean = rsum64(states) / float(len(states))
    return all(abs(x - mean) < eps for x in states)


def soc_propagation(moods, adj, decay, dt):
    """`mood_propagation` (:169) on sangha's: each mood diffused toward its neighbours and decayed toward 0.5, held to
    [0, 1]; the moods as they were where sangha refuses."""
    if not (math.isfinite(decay) and decay >= 0.0 and math.isfinite(dt) and dt > 0.0) or len(adj) != len(moods):
        return list(moods)
    if not all(math.isfinite(x) for x in moods):
        return list(moods)
    out = []
    for i, nbrs in enumerate(adj):
        diffusion = 0.0
        for j, w in nbrs:
            if not 0 <= j < len(moods) or not math.isfinite(w):
                return list(moods)
            diffusion += w * (moods[j] - moods[i])
        moved = moods[i] + dt * diffusion - dt * (decay * (moods[i] - 0.5))
        if not math.isfinite(moved):
            return list(moods)
        out.append(rclamp(moved, 0.0, 1.0))
    return out


def soc_power(adj, shift, v):
    """sangha 1.1.0's `power_iteration`: (the norm it settles at, or None after 1,000 steps), or an exception."""
    n, lam = len(adj), 0.0
    for _ in range(POWER_MAX_ITER):
        w = [shift * v[i] + rsum64([wt * v[j] for j, wt in adj[i]]) for i in range(n)]
        norm = rsqrt(T64, rsum64([x * x for x in w]))
        if norm == 0.0 or not math.isfinite(norm):
            raise ValueError("no spectral radius")
        w = [x / norm for x in w]
        if abs(norm - lam) <= POWER_TOL * norm:
            return norm
        lam, v = norm, w
    return None


def soc_threshold(adj):
    """`contagion_threshold` (:198): 1/λ of the adjacency's largest eigenvalue, by sangha's power iteration (shifted
    for a periodic matrix), held to [0, f64::MAX]; 1.0 where sangha refuses."""
    n = len(adj)
    if n == 0:
        return 1.0
    top = 0.0
    for nbrs in adj:
        row = 0.0
        for j, w in nbrs:
            if not 0 <= j < n or not (math.isfinite(w) and w >= 0.0):
                return 1.0
            row += w
        top = rmax(top, row)
    if top == 0.0 or not math.isfinite(top):
        return 1.0
    start = [1.0 / rsqrt(T64, float(n))] * n
    try:
        lam = soc_power(adj, 0.0, start)
        if lam is None:
            shifted = soc_power(adj, top, start)
            if shifted is None:
                return 1.0
            lam = shifted - top
    except ValueError:
        return 1.0
    if lam <= 0.0:
        return 1.0
    return rclamp(1.0 / lam, 0.0, T64.max)


def soc_clustering(edges, node):
    """`clustering_coefficient` (:229): the pairs of the lists, either way round, self-loops and indices past the lists
    dropped, each pair once with its first listing's weight (ADR 009 row 41), added to a sangha network where that
    weight is finite; then sangha's coefficient of node, 0.0 for a node past the lists."""
    n = len(edges)
    first = {}
    for i, nbrs in enumerate(edges):
        for j, w in nbrs:
            if i != j and 0 <= j < n:
                first.setdefault((min(i, j), max(i, j)), w)
    linked = {p for p, w in first.items() if math.isfinite(w)}
    if not 0 <= node < n:
        return 0.0
    near = sorted({b if a == node else a for a, b in linked if node in (a, b)})
    k = len(near)
    if k < 2:
        return 0.0
    links = sum((a, b) in linked for x, a in enumerate(near) for b in near[x + 1:])
    return rclamp_or(links / (float(k) * (float(k) - 1.0) / 2.0), 0.0, 1.0, 0.0)


def soc_dunbar(c):
    """`dunbar_layer` (:280): the first of sangha's layers the count c (a usize) fits, else 4."""
    return next((k for k, lim in enumerate(DUNBAR_LAYERS) if c <= lim), len(DUNBAR_LAYERS))


def soc_conform(conviction, pressure, size):
    """`conformity_pressure` (:307): Asch's p · (1 − e^(−size/2)) > c, each held to [0, 1]; false for a NaN."""
    c, p = rclamp(conviction, 0.0, 1.0), rclamp(pressure, 0.0, 1.0)
    if c != c or p != p:
        return False
    return p * (1.0 - T64.exp(-0.5 * float(size))) > c


def soc_proof(adopters, population):
    """`social_proof_weight` (:330): adopters / population for two usizes, 0.0 for no population or more adopters."""
    if population == 0 or adopters > population:
        return 0.0
    return rclamp(float(adopters) / float(population), 0.0, 1.0)


def soc_loafing(size, effort, loss):
    """`social_loafing` (:355): the Ringelmann effect, effort · max(1 − loss · ln size, 0.1), 0.0 for no group; the
    effort as it is for an effort that is not finite or a loss that is negative or not."""
    if not math.isfinite(effort) or not (math.isfinite(loss) and loss >= 0.0):
        return effort
    if size == 0:
        return 0.0
    return effort * rmax(1.0 - loss * T64.log(float(size)), 0.1)


def soc_groupthink(cohesion, insulation, bias):
    """`groupthink_risk` (:379): Janis's 0.4c + 0.3i + 0.3b, each held to [0, 1]; 0.0 for a NaN."""
    c, i, b = (rclamp(x, 0.0, 1.0) for x in (cohesion, insulation, bias))
    if c != c or i != i or b != b:
        return 0.0
    return rclamp(rclamp(0.4 * c + 0.3 * i + 0.3 * b, 0.0, 1.0), 0.0, 1.0)


def soc_mean(xs):
    """sangha 1.1.0's `mean`: the sum from -0 over n, or where that overflows the sum of each over n."""
    n = float(len(xs))
    s = rsum64(xs)
    return s / n if math.isfinite(s) else rsum64([x / n for x in xs])


def soc_midpoint(a, b):
    """`a.midpoint(b)`, correctly rounded: the exact mean of two finite f64s rounded once (a zero keeps IEEE's sign)."""
    if a + b == 0.0 and Fraction(a) + Fraction(b) == 0:
        return (a + b) / 2.0
    return float((Fraction(a) + Fraction(b)) / 2)


def soc_wisdom(xs, method):
    """`wisdom_of_crowds` (:406) by a BHV_AGGREGATION_* member (ADR 009 row 11): 1 the median, 2 the trimmed mean (ADR
    009 row 35: the kept ones summed in ascending total order), 0 or no member the mean, 2.1.0's answer for a method it
    does not know; 0.0 for none or an estimate that is not finite."""
    if not xs or not all(math.isfinite(x) for x in xs):
        return 0.0
    n = len(xs)
    order = sorted(xs, key=lambda x: total_key(T64, x))
    if method == 1:
        upper = order[n // 2]
        return upper if n % 2 else soc_midpoint(order[n // 2 - 1], upper)
    trim = n // 10 if method == 2 else 0
    return soc_mean(order[trim:n - trim]) if trim else soc_mean(xs)


def soc_shapley(players, values):
    """`shapley_values` (:443): each player's Shapley value by sangha's recurrence; none for more than 20 players or
    values not 2^players long; an equal split of the last value (0.0 where it is not finite) for a value that is not."""
    if players > 20 or len(values) != 1 << players:
        return []
    if not all(math.isfinite(x) for x in values):
        total = values[-1] if math.isfinite(values[-1]) else 0.0
        return [total / float(players)] * players if players else []
    weight = [1.0 / float(players)] if players else []
    for size in range(1, players):
        weight.append(weight[-1] * float(size) / float(players - size))
    full, phi = (1 << players) - 1, []
    for i in range(players):
        bit = 1 << i
        rest, s, acc = full ^ bit, 0, 0.0
        while True:
            acc += weight[bin(s).count("1")] * (values[s | bit] - values[s])
            if s == rest:
                break
            s = (s - rest) & rest
        phi.append(acc)
    return phi


def sociology_rows():
    """tests/golden/sociology.tsv: the bridge on sangha 2.0.2. An adjacency's tokens are its node count and then each
    node's list, its length and its (neighbour, weight) pairs; a count is a usize's word (ADR 009 row 39: -1 is
    usize::MAX). Class A: convergence, the Dunbar layer, conformity, clustering and the Shapley values' shape. Class C
    (a correctly rounded logarithm): social loafing. Class B: the rest, the trimmed mean naming ADR 009 row 35."""
    m = tier_module("sociology")
    rng = Rng(SEED + 5200)
    R = TIER.rnd
    big = [(1 << 63) - 1, 1 << 63, U64 - 1, 1 << 62, (1 << 53) + 1, 1490, 1491, 2000]
    ds = list(T64.specials()) + [0.3, -0.4, 1.5, 1e-300, 1e300, 0.1, 10.0]

    def num(lo, hi, p=0.08):
        return rng.pick(ds) if rng.unit() < p else rng.uniform(lo, hi)

    def adj_toks(adj):
        return [g.i(len(adj))] + [t for nbrs in adj for t in [g.i(len(nbrs))] + [x for j, w in nbrs
                                                                                for x in (g.i(word(j)), T64.tok(w))]]

    def graph(n, p=0.4, bad=0.0, w=(0.0, 1.0), loops=True):
        adj = []
        for i in range(n):
            nbrs = [(j, rng.uniform(*w)) for j in range(n) if (j != i or loops) and rng.unit() < p]
            if rng.unit() < bad:
                nbrs.append(rng.pick([(n, 0.5), (U64 - 1, 0.5), (0, NAN), (0, INF), (0, -0.5)]))
            adj.append(nbrs)
        return adj
    full10 = [[(j, 0.3) for j in range(10) if j != i] for i in range(10)]
    tri = [[(1, 1.0), (2, 1.0)], [(0, 1.0), (2, 1.0)], [(0, 1.0), (1, 1.0)]]
    graphs = [[], [[]], [[(0, 1.0)]], [[(1, 0.5)], [(0, 0.5)], []], tri, full10, [[(1, 1.0)], [(0, 1.0)]],
              [[(1, 1.0)], [(2, 1.0)], [(0, 1.0)]], [[(1, 1.0)], []], [[(1, 1e308)], [(0, 1e308)]],
              [[(1, T64.max), (1, T64.max)], [(0, 1.0)]], [[(1, 5e-324)], [(0, 5e-324)]]]
    graphs += [graph(rng.int(1, 9), rng.uniform(0.1, 0.8), 0.04) for _ in range(160)]
    for adj in graphs:
        n = len(adj)
        for k in range(3):
            states = [R(rng.unit()) for _ in range(n)] if k else [R(i / 10.0) for i in range(n)]
            if k == 2 and n:
                states[rng.int(0, n - 1)] = rng.pick([NAN, INF, -INF, R(1.5), R(-0.5), -0.0, TIER.max])
            rate, fb, dt = [(1.0, 0.5, 0.1), (num(0, 2), num(0, 2), num(0, 1)), (num(-1, 2), num(-1, 2), num(-1, 1))][k]
            m.row("hatfield_mood_delta", "B", adj_toks(adj) + [TIER.tok(x) for x in states] + [T64.tok(rate), T64.tok(fb),
                  T64.tok(dt)], [g.v(n)] + [TIER.tok(x) for x in soc_hatfield(states, adj, rate, fb, dt)])
            moods = [rng.unit() for _ in range(n)]
            if k == 2 and n:
                moods[rng.int(0, n - 1)] = rng.pick([NAN, INF, 1.5, -0.5, -0.0, 1e300])
            decay, dt2 = [(0.1, 0.1), (num(0, 1), num(0, 1)), (num(-0.5, 1), num(-0.5, 1))][k]
            m.row("mood_propagation", "B", adj_toks(adj) + [T64.tok(x) for x in moods + [decay, dt2]],
                  [g.v(n)] + [T64.tok(x) for x in soc_propagation(moods, adj, decay, dt2)])
        m.row("contagion_threshold", "B", adj_toks(adj), [T64.tok(soc_threshold(adj))])
        for node in sorted({0, n - 1, n, -1, rng.int(0, max(n - 1, 0))}):
            m.row("clustering_coefficient", "A", adj_toks(adj) + [g.i(node)], [T64.tok(soc_clustering(adj, node))])
    dup = [[(1, NAN), (2, 1.0), (1, 1.0)], [(2, 1.0)], [(1, 1.0), (0, 1.0)]]
    for adj in (dup, [[(1, 1.0), (1, NAN), (2, 1.0)], [], [(1, 1.0)]], [[(1, 1.0), (2, 1.0)], [(0, NAN), (2, 1.0)], [(0, 1.0)]],
                [[(1, NAN), (2, 1.0)], [(0, 1.0), (2, 1.0)], [(0, 1.0), (1, 1.0)]]):
        for node in range(3):
            m.row("clustering_coefficient", "A", adj_toks(adj) + [g.i(node)], [T64.tok(soc_clustering(adj, node))],
                  extra="ADR 009 row 41")
    for adj in ([[(1, 1.0), (2, 1.0), (3, 1.0)], [(0, 1.0)], [(0, 1.0)], [(0, 1.0)]],
                [[(1, 1.0), (2, 1.0)], [], [(1, 1.0)]],
                [[(0, 1.0), (1, 1.0), (2, 1.0), (1, 1.0)], [(0, 1.0), (2, 1.0)], [(0, 1.0), (1, 1.0), (9, 1.0)]],
                [[(j, 1.0) for j in range(1, 20)]] + [[(j, 1.0) for j in range(1, 20) if j != i] for i in range(1, 20)],
                graph(24, 0.5), graph(40, 0.3, 0.1)):
        for node in range(min(len(adj), 6)):
            m.row("clustering_coefficient", "A", adj_toks(adj) + [g.i(node)], [T64.tok(soc_clustering(adj, node))])
    for adj in ([[(1, 1.0)], [(0, 1.0)]], [[(1, 1.0)], [(2, 1.0)], [(3, 1.0)], [(0, 1.0)]], [[(1, 1.0)], [(0, 2.0)]]):
        m.row("contagion_threshold", "B", adj_toks(adj), [T64.tok(soc_threshold(adj))])
    xs32 = list(TIER.specials()) + [R(0.5), R(0.51), R(0.49), R(-0.9), R(-0.1), R(1.5), R(3.0)]
    for n in range(300):
        st = [rng.pick(xs32) if rng.unit() < 0.05 else R(0.5 + rng.uniform(-0.03, 0.03)) for _ in range(rng.int(0, 7))]
        eps = [0.05, 0.02, rng.pick(ds), num(0, 0.1)][n % 4]
        m.row("emotional_convergence", "A", [TIER.tok(x) for x in st] + [T64.tok(eps)], [g.b(soc_convergence(st, eps))])
    for c in list(range(0, 160)) + [200, 151, 0] + big:
        m.row("dunbar_layer", "A", [g.i(word(c))], [g.i(word(soc_dunbar(c)))])
    for n in range(500):
        c, p = (num(-0.2, 1.2), num(-0.2, 1.2)) if n % 5 else (rng.pick(ds), rng.pick(ds))
        size = rng.pick(big) if n % 7 == 0 else rng.int(0, 12)
        m.row("conformity_pressure", "A", [T64.tok(c), T64.tok(p), g.i(word(size))], [g.b(soc_conform(c, p, size))])
    pairs = [(30, 100), (0, 0), (5, 0), (7, 3), (3, 7), (U64 - 1, U64 - 1), (1 << 63, U64 - 1), (U64 - 1, 1 << 63),
             (1, U64 - 1), ((1 << 53) + 1, (1 << 53) + 3), (0, U64 - 1)]
    for a, p in pairs + [(rng.int(0, 1000), rng.int(0, 1000)) for _ in range(200)]:
        m.row("social_proof_weight", "B", [g.i(word(a)), g.i(word(p))], [T64.tok(soc_proof(a, p))])
    for n in range(500):
        size = rng.pick(big + [0, 1, 2, 100]) if n % 6 == 0 else rng.int(0, 60)
        effort, loss = (rng.pick(ds), num(0, 0.5)) if n % 9 == 0 else (num(0, 2), rng.pick(ds) if n % 11 == 0 else num(0, 0.4))
        m.row("social_loafing", "C", [g.i(word(size)), T64.tok(effort), T64.tok(loss)],
              [T64.tok(soc_loafing(size, effort, loss))])
    for n in range(400):
        v = [rng.pick(ds) if rng.unit() < 0.1 else rng.uniform(-0.2, 1.2) for _ in range(3)]
        m.row("groupthink_risk", "B", [T64.tok(x) for x in v], [T64.tok(soc_groupthink(*v))])
    sets = [[], [42.0, 45.0, 38.0, 50.0, 40.0], [1e308, 1e308], [T64.max, -T64.max, T64.max], [0.0, -0.0],
            [-0.0, -0.0], [-0.0, 0.0, 0.0, 1.0], [5e-324, 5e-324 * 3], [1.0, NAN], [INF, 1.0], [T64.max] * 12,
            [float(k) for k in range(10)], [float(k) for k in range(20, 0, -1)]]
    sets += [[rng.uniform(-100, 100) if rng.unit() > 0.05 else rng.pick(ds) for _ in range(rng.int(1, 40))]
             for _ in range(150)]
    for xs in sets:
        for method in (0, 1, 2, 3, -1):
            out = soc_wisdom(xs, method)
            note = "ADR 009 row 35" if method == 2 and len(xs) >= 10 else None
            m.row("wisdom_of_crowds", "B", [g.i(method)] + [T64.tok(x) for x in xs], [T64.tok(out)], extra=note)
    games = [(2, [0.0, 1.0, 1.0, 3.0]), (0, []), (0, [5.0]), (1, [0.0, 2.0]), (3, [0.0, 1.0, 1.0, 3.0]), (21, []),
             (-1, [0.0, 1.0]), (2, [0.0, NAN, 1.0, 4.0]), (2, [0.0, 1.0, 1.0, INF]), (4, [0.0] * 16),
             (3, [float(bin(s).count("1")) ** 2 for s in range(8)]), (2, [T64.max, -T64.max, T64.max, T64.max])]
    games += [(p, [rng.uniform(-5, 20) if rng.unit() > 0.03 else rng.pick(ds) for _ in range(1 << p)])
              for p in [rng.int(0, 7) for _ in range(120)]]
    games += [(10, [rng.uniform(0, 10) for _ in range(1024)])]
    for p, vals in games:
        sv = soc_shapley(p if p >= 0 else U64 - 1, vals)
        m.row("shapley_values", "B", [g.i(p)] + [T64.tok(x) for x in vals], [g.v(len(sv))] + [T64.tok(x) for x in sv])
    return m


# ── physiology, the bridge to sharira (M10 part 4) ──

# `gait_emotional_valence` (physiology.rs:316) by sharira's GaitType numbers (its gait.rs order: Walk, Run, Trot,
# Canter, Gallop, Crawl, Slither, Hop, Fly, Swim), and its `_` arm last.
GAIT_VALENCE = ("0.0", "0.3", "0.1", "0.2", "0.4", "-0.3", "-0.1", "0.2", "0.5", "0.3", "0.0")


def phys_fatigue(capacity):
    """`mood_from_fatigue` (:77): joy, arousal, dominance, trust, interest, frustration, binary32 throughout."""
    R, L = TIER.rnd, lit32
    c = rclamp_or(capacity, 0.0, 1.0, 1.0)
    f = R(1.0 - c)
    lean = rclamp(R(R(c * L("0.2")) - L("0.1")), -1.0, 1.0)
    return [rclamp(R(c * L("0.3")), 0.0, 1.0), rclamp(R(f * L("-0.3")), -1.0, 1.0), lean, 0.0, lean,
            rclamp(R(f * L("0.7")), 0.0, 1.0)]


def phys_balance(margin):
    """`anxiety_from_balance` (:182): calm and a little trust for a margin of 0 and up, panic below."""
    R, L = TIER.rnd, lit32
    m = rclamp_or(margin, -1.0, 1.0, 0.0)
    if m >= 0.0:
        return [0.0, rclamp(R(-m * L("0.2")), -1.0, 0.0), rclamp(R(m * L("0.3")), 0.0, 1.0),
                rclamp(R(m * L("0.5")), 0.0, 1.0), 0.0, 0.0]
    p = rclamp(-m, 0.0, 1.0)
    return [0.0, rclamp(R(p * L("0.9")), 0.0, 1.0), rclamp(R(-p * L("0.5")), -1.0, 0.0),
            rclamp(R(-p * L("0.7")), -1.0, 0.0), 0.0, rclamp(R(p * L("0.4")), 0.0, 1.0)]


def phys_saturate(x, k):
    """`stress_from_violation` (:131, k 0.7) and `arousal_from_gait` (:294, k 0.4): 1 − e^(−x·k) in binary32, x held
    at 0 and up (a NaN is 0), clamped to [0, 1]."""
    R = TIER.rnd
    v = rmax(x, 0.0)
    return rclamp(R(1.0 - TIER.exp(R(-v * lit32(k)))), 0.0, 1.0)


def phys_pain(x):
    """`pain_intensity` (:154): ln(1 + v) / ln 6 in binary32, v held at 0 and up (a NaN is 0), capped at 1."""
    R = TIER.rnd
    v = rmax(x, 0.0)
    return rmin(R(TIER.log(R(1.0 + v)) / TIER.log(R(1.0 + 5.0))), 1.0)


def phys_bmr(mass):
    """sharira's `body_mass_to_bmr` (its bridge.rs:113), which `metabolic_load` (:244) returns: 3.5 · m^0.75 in
    binary64, 0.0 for a mass of 0 or less (a NaN gives NaN)."""
    if mass <= 0.0:
        return 0.0
    return 3.5 * T64.pow(float(mass), 0.75)


def phys_heart(bpm):
    """`arousal_from_heart_rate` (:354): (ln hr − 3) / 4 in binary64, hr held to [20, 1000], narrowed, then clamped to
    [0, 1] (a NaN is 0)."""
    hr = rclamp(bpm, 20.0, 1000.0)
    return rclamp_or(TIER.rnd((T64.log(hr) - 3.0) / 4.0), 0.0, 1.0, 0.0)


def physiology_rows():
    """tests/golden/physiology.tsv: the bridge on sharira 2.1.2, over binary32's and binary64's numbers of every kind.
    Class A: a gait's valence. Class C (correctly rounded exp, ln and pow, 0 ulp): stress, pain, the arousal of a gait
    and of a heart rate, and the metabolic load. Class B: the rest, binary32 throughout."""
    m = tier_module("physiology")
    rng = Rng(SEED + 5300)
    R, L = TIER.rnd, lit32
    xs = list(TIER.specials()) + edge32("1.0", "0.5", "0.01", "0.3", "0.2", "0.1") + [R(1.4), R(0.75), 3.0, 5.0, 6.0]
    xs += [R(rng.uniform(-1.5, 1.5)) for _ in range(300)] + [R(rng.uniform(-2.0, 60.0)) for _ in range(200)]
    xs += [R(10.0 ** rng.uniform(-40, 38)) * rng.pick([1.0, -1.0]) for _ in range(100)]

    def vt(v):
        return [TIER.tok(x) for x in v]
    for x in xs:
        m.row("mood_from_fatigue", "B", vt([x]), vt(phys_fatigue(x)))
        m.row("energy_drain_from_fatigue", "B", vt([x]),
              vt([rclamp(R(1.0 / rclamp_or(x, L("0.01"), 1.0, 1.0)), 1.0, 5.0)]))
        m.row("stress_from_violation", "C", vt([x]), vt([phys_saturate(x, "0.7")]))
        m.row("pain_intensity", "C", vt([x]), vt([phys_pain(x)]))
        m.row("anxiety_from_balance", "B", vt([x]), vt(phys_balance(x)))
        a = rclamp_or(x, 0.0, 1.0, 0.0)
        m.row("exertion_from_activation", "B", vt([x]), vt([R(a * a)]))
        m.row("metabolic_load", "C", vt([x]), [T64.tok(phys_bmr(x))])
        m.row("confidence_from_morphology", "B", vt([x]),
              vt([rclamp_or(R(R(x - 1.0) * 0.5), L("-0.3"), L("0.3"), 0.0)]))
        m.row("arousal_from_gait", "C", vt([x]), vt([phys_saturate(x, "0.4")]))
    for k, v in enumerate(GAIT_VALENCE):
        m.row("gait_emotional_valence", "A", [g.i(k)], vt([lit32(v)]))
    m.row("gait_emotional_valence", "A", [g.i(-1)], vt([0.0]))
    ds = list(T64.specials()) + [20.0, 1000.0, 60.0, 200.0, 600.0, 70.0, 5.0, 1e9, 19.999999999999996, 20.000000000000004]
    ds += [float(b) for b in range(15, 1010, 7)] + [rng.uniform(0.0, 1200.0) for _ in range(300)]
    for b in ds:
        m.row("arousal_from_heart_rate", "C", [T64.tok(b)], vt([phys_heart(b)]))
    return m


# ── microbiology, the bridge to jivanu (M10 part 5) ──

def micro_mood(x, ks, signs):
    """A mood of six binary32 coefficients times x held to [0, 1] (a NaN is 0), each product clamped to its sign's
    side: `sickness_mood` (microbiology.rs:71) and `recovery_mood_boost` (:122)."""
    R = TIER.rnd
    v = rclamp_or(x, 0.0, 1.0, 0.0)
    out = []
    for k, s in zip(ks, signs):
        if k is None:
            out.append(0.0)
        elif s < 0:
            out.append(rclamp(R(-v * lit32(k)), -1.0, 0.0))
        else:
            out.append(rclamp(R(v * lit32(k)), 0.0, 1.0))
    return out


def micro_positive(x):
    return math.isfinite(x) and x > 0.0


def micro_cardinal(t, lo, opt, hi):
    """jivanu 1.1.0's `cardinal_temperature` (its growth.rs:380): None where it refuses."""
    if not all(math.isfinite(x) for x in (t, lo, opt, hi)) or lo >= opt or opt >= hi:
        return None
    if t <= lo or t >= hi:
        return 0.0
    num = (t - hi) * ((t - lo) * (t - lo))
    den = (opt - lo) * ((opt - lo) * (t - opt) - (opt - hi) * (opt + lo - 2.0 * t))
    return rclamp(num / den, 0.0, 1.0)


def micro_emax(c, e_max, ec50, n):
    """jivanu 1.1.0's `emax_model` (its metabolism.rs:576): E_max / (1 + (EC50 / C)^n), 0 for no concentration; None
    where it refuses."""
    if not (math.isfinite(c) and c >= 0.0) or not all(micro_positive(x) for x in (e_max, ec50, n)):
        return None
    return e_max * (0.0 if c <= 0.0 else 1.0 / (1.0 + T64.pow(ec50 / c, n)))


def microbiology_rows():
    """tests/golden/microbiology.tsv: the bridge on jivanu 2.0.3, over numbers of every kind. Class C (correctly rounded
    exp and pow, 0 ulp): contagion avoidance, the drug's effect and sedation. Class B: the rest; the moods, severity,
    drain and efficiency are binary32 throughout."""
    m = tier_module("microbiology")
    rng = Rng(SEED + 5400)
    R, L = TIER.rnd, lit32
    xs = list(TIER.specials()) + edge32("1.0", "0.5", "0.1") + [R(rng.uniform(-0.3, 1.3)) for _ in range(300)]
    ds = list(T64.specials()) + [0.2, 1.5, 3.0, 5.0, 37.0, 1e-300, 1e300, 2.0 / 3.0, 0.8, -1.0]

    def vt(v):
        return [TIER.tok(x) for x in v]

    def vd(v):
        return [T64.tok(x) for x in v]

    def num(lo, hi, p=0.08):
        return rng.pick(ds) if rng.unit() < p else rng.uniform(lo, hi)
    sick = (("0.6", -1), ("0.4", -1), ("0.3", -1), ("0.5", -1), ("0.5", -1), ("0.5", 1))
    well = (("0.4", 1), ("0.2", 1), ("0.2", 1), ("0.3", 1), ("0.3", 1), (None, 1))
    for x in xs:
        m.row("sickness_mood", "B", vt([x]), vt(micro_mood(x, *zip(*sick))))
        m.row("recovery_mood_boost", "B", vt([x]), vt(micro_mood(x, *zip(*well))))
        i = rclamp_or(x, 0.0, 1.0, 0.0)
        m.row("immune_energy_drain", "B", vt([x]), vt([R(1.0 + R(i * 2.0))]))
        m.row("metabolic_efficiency", "B", vt([x]), vt([R(0.5 + R(i * 0.5))]))
        y = xs[rng.int(0, len(xs) - 1)]
        e = rclamp_or(y, 0.0, 1.0, 0.0)
        m.row("sickness_severity", "B", vt([y, x]), vt([rclamp(R(R(e * L("0.3")) + R(i * L("0.7"))), 0.0, 1.0)]))
    pairs = [(b, 0.2) for b in ds] + [(0.6, gm) for gm in ds] + [(1e308, 1e-308), (1e-300, 1e300), (0.2, 0.2)]
    for b, gm in pairs + [(num(0.0, 3.0), num(0.01, 1.0)) for _ in range(400)]:
        r0 = b / gm if micro_positive(b) and micro_positive(gm) else 1.0
        p = 1.0 - T64.exp(-0.3 * (r0 - 1.0))
        m.row("contagion_avoidance", "C", vd([b, gm]), vt([rclamp(R(p), 0.0, 1.0)]))
    for cov, r0 in [(c, r) for c in ds[:20] for r in (3.0, 2.0, 0.8)] + [(0.5, r) for r in ds] + [
            (num(-0.2, 1.4), num(0.5, 6.0)) for _ in range(400)]:
        if not micro_positive(r0):
            out = 0.0
        elif 1.0 - 1.0 / r0 <= 0.0:
            out = L("0.3")
        else:
            ratio = rclamp_or(cov / (1.0 - 1.0 / r0), 0.0, 2.0, 1.0)
            out = rclamp_or(R((ratio - 1.0) * 0.3), L("-0.3"), L("0.3"), 0.0)
        m.row("herd_safety", "B", vd([cov, r0]), vt([out]))
    temps = [(t, 15.0, 37.0, 45.0) for t in ds + [15.0, 45.0, 37.0, 20.0, 50.0, 25.0, 44.999999, 15.000001]]
    temps += [(37.0, 45.0, 37.0, 15.0), (37.0, 15.0, 15.0, 45.0), (37.0, 15.0, 45.0, 45.0), (37.0, NAN, 37.0, 45.0)]
    temps += [(num(-10, 60), num(-10, 20), num(15, 40), num(35, 70)) for _ in range(500)]
    temps += [(rng.uniform(1e300, 1e308) * rng.pick([1, -1]), -1e308, 0.0, 1e308) for _ in range(20)]
    for t in temps:
        gr = micro_cardinal(*t)
        out = 0.5 if gr is None or gr != gr else R(1.0 - rclamp(gr, 0.0, 1.0))
        m.row("temperature_stress", "B", vd(t), vt([out]))
    for _ in range(600):
        args = [num(0.0, 20.0), num(0.1, 2.0), num(0.5, 10.0), num(0.2, 4.0)]
        e = micro_emax(*args)
        m.row("drug_cognitive_effect", "C", vd(args), vt([0.0 if e is None else rclamp_or(R(e), 0.0, 1.0, 0.0)]))
    for c, ec50 in [(c, 5.0) for c in ds] + [(5.0, x) for x in ds] + [(num(-1.0, 60.0), num(-0.5, 10.0))
                                                                    for _ in range(500)]:
        if ec50 != ec50 or ec50 <= 0.0:
            out = 0.0
        else:
            ratio = rclamp_or(c / ec50, 0.0, 10.0, 0.0)
            out = rclamp(R(1.0 - T64.exp(-0.3 * (ratio - 0.5))), 0.0, 1.0)
        m.row("drug_sedation", "C", vd([c, ec50]), vt([out]))
    return m


# ── atomic_time, the bridge to tanmatra (M10 part 6) ──

# tanmatra 1.2.1's `TimeContext` variants (its bridge.rs:321, unchanged at :357 in 1.3.0) by tanmatra 2.1.0's
# TmTimeContextKind numbers, each with its fields in serde's order, and `SimulationClock`'s fields (:240, :276).
TIME_KINDS = ("RealTime", "Simulated", "Paused")
TIME_FIELDS = (("tai_seconds",), ("tai_seconds", "sim_elapsed_s", "multiplier"), ("tai_seconds", "sim_elapsed_s"))
CLOCK_FIELDS = ("origin_tai_s", "accumulated_s", "multiplier")


def at_elapsed(c):
    """`TimeContext::effective_elapsed_s` of a context (kind, tai, sim, multiplier): the TAI seconds for RealTime, the
    simulation seconds for the others; NaN for a kind tanmatra does not have, as tanmatra 2.1.0 answers."""
    k, tai, sim, _ = c
    return tai if k == 0 else sim if k in (1, 2) else NAN


def at_multiplier(c):
    """`TimeContext::multiplier`: 1.0 real time, the rate simulated, 0.0 paused; NaN for no kind."""
    k, _, _, m = c
    return 1.0 if k == 0 else m if k == 1 else 0.0 if k == 2 else NAN


def at_rate(m):
    """`sanitized_rate` (atomic_time.rs:145): a rate finite and positive, else 0.0."""
    return m if math.isfinite(m) and m > 0.0 else 0.0


def at_hour(c):
    """`circadian_hour_of_day` (:177): the hours, rem_euclid 24, kept in [0, 24), else 0.0."""
    h = rem_euclid(at_elapsed(c) / 3600.0, 24.0)
    return h if math.isfinite(h) and 0.0 <= h < 24.0 else 0.0


def at_delta(p, n):
    """`delta_seconds` (:243): now's elapsed less prev's, 0.0 when both are paused, when one alone is real time, and
    for a delta that is not finite and positive."""
    if p[0] == 2 and n[0] == 2 or (p[0] == 0) != (n[0] == 0):
        return 0.0
    dt = at_elapsed(n) - at_elapsed(p)
    return dt if math.isfinite(dt) and dt > 0.0 else 0.0


def at_context_json(c):
    """serde's externally tagged text of a context, or None for a kind tanmatra does not have."""
    k = c[0]
    if not 0 <= k < 3:
        return None
    body = ",".join(f'"{f}":{json_ref.f64_text(T64.bits(x))}' for f, x in zip(TIME_FIELDS[k], c[1:]))
    return '{"' + TIME_KINDS[k] + '":{' + body + "}}"


def at_context_read(d):
    """serde_json reading a TimeContext: the one-member object of a variant whose value is its struct (by name or as an
    array); the context with the fields its kind lacks at +0.0, or JsonRefused."""
    name, body = json_member(json_doc(d.encode()))
    if name is None:
        raise JsonRefused("no one-member object")
    if name not in TIME_KINDS:
        raise JsonRefused("no variant")
    k = TIME_KINDS.index(name)
    xs = [json_f64(x) for x in json_struct_value(body, list(TIME_FIELDS[k]))]
    return [k] + xs + [0.0] * (3 - len(xs))


def atomic_time_rows():
    """tests/golden/atomic_time.tsv: the bridge on tanmatra 2.1.0's TmTimeContext. A context's tokens are its kind and
    its three numbers, a field its kind lacks +0.0 (kinds 3 and −1 are none of tanmatra's). Class A: what passes through
    unchanged, the rate scales, and both types' JSON both ways. Class B: the quotients, the hour of day and the deltas."""
    m = tier_module("atomic_time")
    rng = Rng(SEED + 5500)
    ds = list(T64.specials()) + [3600.0, 7200.0, 86400.0, 12345.0, -3600.0, -1e-13, 1e-13, 90000.0, 1e300, -1e300,
                                 13.0 * 3600.0, 25.0 * 3600.0, 3.5 * 86400.0, 5.0, 10.0, -2.0, 0.5]

    def vd(v):
        return [T64.tok(x) for x in v]

    def ctx_toks(c):
        return [g.i(c[0])] + vd(c[1:])

    def num(lo, hi, p=0.1):
        return rng.pick(ds) if rng.unit() < p else rng.uniform(lo, hi)
    ctxs = [[0, x, 0.0, 0.0] for x in ds] + [[1, 0.0, x, 2.0] for x in ds] + [[1, 100.0, 50.0, x] for x in ds]
    ctxs += [[2, x, y, 0.0] for x, y in zip(ds, reversed(ds))] + [[3, 1.0, 2.0, 3.0], [-1, 1.0, 2.0, 3.0]]
    for _ in range(300):
        k = rng.int(0, 2)
        ctxs.append([k, num(-1e6, 1e9), num(-1e5, 1e7) if k else 0.0, num(0.0, 20.0) if k == 1 else 0.0])
    for c in ctxs:
        e, mult = at_elapsed(c), at_multiplier(c)
        m.row("simulation_seconds", "A", ctx_toks(c), vd([e]))
        m.row("simulation_hours", "B", ctx_toks(c), vd([e / 3600.0]))
        m.row("simulation_days", "B", ctx_toks(c), vd([e / 86400.0]))
        m.row("time_multiplier", "A", ctx_toks(c), vd([mult]))
        m.row("is_paused", "A", ctx_toks(c), [g.b(c[0] == 2)])
        m.row("growth_rate_scale", "A", ctx_toks(c), vd([at_rate(mult)]))
        m.row("decay_rate_scale", "A", ctx_toks(c), vd([at_rate(mult)]))
        h = at_hour(c)
        m.row("circadian_hour_of_day", "B", ctx_toks(c), vd([h]))
        m.row("circadian_day_fraction", "B", ctx_toks(c), vd([h / 24.0]))
    for n in range(700):
        p, q = ctxs[rng.int(0, len(ctxs) - 1)], ctxs[rng.int(0, len(ctxs) - 1)]
        if n % 3 == 0:
            q = [p[0], p[1] + rng.uniform(-10.0, 100.0), p[2] + rng.uniform(-10.0, 100.0), p[3]]
        dt = at_delta(p, q)
        m.row("delta_seconds", "B", ctx_toks(p) + ctx_toks(q), vd([dt]))
        m.row("delta_hours", "B", ctx_toks(p) + ctx_toks(q), vd([dt / 3600.0]))
    docs = []
    for c in ctxs[::3]:
        t = at_context_json(c)
        m.row("TimeContext::to_json", "A", ctx_toks(c), [g.s(t)] if t is not None else [g.i(-1)])
        if t is not None and "null" not in t:
            docs.append(t)
    clocks = [[x, y, z] for x, y, z in zip(ds, ds[3:] + ds[:3], ds[7:] + ds[:7])]
    clocks += [[num(-1e6, 1e9), num(-1e5, 1e7), num(0.0, 20.0)] for _ in range(60)]
    for c in clocks:
        t = "{" + ",".join(f'"{f}":{json_ref.f64_text(T64.bits(x))}' for f, x in zip(CLOCK_FIELDS, c)) + "}"
        m.row("SimulationClock::to_json", "A", vd(c), [g.s(t)])
        if "null" not in t:
            docs.append(t)
    rt = '{"RealTime":{"tai_seconds":12345.0}}'
    docs += [rt, '{"RealTime":[12345]}', '{"Simulated":[1,2,3]}', '{"Simulated":[1,2]}', '{"Paused":{"sim_elapsed_s":2,'
             '"tai_seconds":1,"multiplier":9}}', '{"Paused":{"tai_seconds":1}}', '"RealTime"', '{"RealTime":null}',
             '{"Realtime":{"tai_seconds":1}}', '{"RealTime":{"tai_seconds":1},"Paused":{"tai_seconds":1,'
             '"sim_elapsed_s":2}}', '{"RealTime":{"tai_seconds":null}}', '{"RealTime":{"tai_seconds":1e999}}',
             '{"RealTime":{"tai_seconds":-0.0}}', '{"RealTime":{"tai_seconds":1,"tai_seconds":2}}', "{}", "[]", "",
             '{"origin_tai_s":100.0,"accumulated_s":0.0,"multiplier":5.0}', '[100,0,5]', '[100,0]',
             '{"origin_tai_s":1,"accumulated_s":2}', '{"multiplier":5,"accumulated_s":2,"origin_tai_s":1,"x":[]}',
             '{"origin_tai_s":"1","accumulated_s":2,"multiplier":3}']
    for d in docs:
        try:
            out = ctx_toks(at_context_read(d))
        except JsonRefused:
            out = [g.err("Deserialize")]
        m.row("TimeContext::from_json", "A", [g.s(d)], out)
        try:
            out = vd([json_f64(x) for x in json_struct_value(json_doc(d.encode()), list(CLOCK_FIELDS))])
        except JsonRefused:
            out = [g.err("Deserialize")]
        m.row("SimulationClock::from_json", "A", [g.s(d)], out)
    return m


# ── neuroscience, the bridge to mastishk (M10 part 7) ──

# mastishk's `BrainMoodEffect` fields (its bridge.rs:287 at 1.3.0; MskBrainMoodEffect at 2.0.2), in order.
BRAIN_FIELDS = ("mood_offset", "reward_sensitivity", "arousal", "anxiety", "focus", "pain_dampening",
                "stress_multiplier", "burnout", "energy_penalty", "recovery_rate", "drowsiness", "rumination_stress",
                "regulation_boost", "growth_plasticity", "executive_control", "working_memory", "fear_level",
                "emotional_salience", "learning_rate", "action_drive", "habit_level", "motor_quality",
                "sickness_behavior", "sympathetic", "parasympathetic", "hrv", "interoceptive_anxiety",
                "seasonal_modifier")
# The effect neuroscience.rs's tests start from (`default_effect`, :412), by field.
BRAIN_DEFAULT = (0.0, 0.5, 0.5, 0.3, 0.5, 1.0, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.5, 0.5, 0.5, 0.0, 0.3, 0.5, 0.5, 0.3,
                 0.5, 0.0, 0.3, 0.5, 0.5, 0.0, 1.0)


def neuro_narrow(x, lo, hi, d):
    """2.1.0's `clamp_or(x as f32, lo, hi, d)`: narrowed once, a NaN d, else clamped to the binary32 bounds."""
    return rclamp_or(TIER.rnd(x), lit32(lo), lit32(hi), lit32(d))


def neuro_mood(e):
    """`mood_from_brain` (neuroscience.rs:76): six dimensions in binary64, each narrowed and held to [-1, 1]."""
    f = dict(zip(BRAIN_FIELDS, e))
    xs = (f["mood_offset"] * 0.3 * f["seasonal_modifier"], f["arousal"] * 0.4 - 0.2, -f["fear_level"] * 0.2,
          -f["fear_level"] * 0.15 - f["interoceptive_anxiety"] * 0.1, f["reward_sensitivity"] * 0.2 - 0.1,
          f["anxiety"] * 0.2)
    return [neuro_narrow(x, "-1.0", "1.0", "0.0") for x in xs]


def neuro_scalars(e):
    """The seven multipliers of `stress_from_brain` (:119), `energy_from_brain` (:155), `flow_from_brain` (:195),
    `growth_from_brain` (:230), `regulation_from_brain` (:258) and `salience_from_brain` (:273), in that order."""
    f = dict(zip(BRAIN_FIELDS, e))
    accum = TIER.rnd(f["stress_multiplier"] + f["rumination_stress"] * 0.5)
    recov = TIER.rnd(f["pain_dampening"] * (1.0 + f["parasympathetic"] * 0.3))
    drain = 1.0 + f["energy_penalty"] * 0.5 + f["sickness_behavior"] * 0.4 + f["sympathetic"] * 0.2
    back = (1.0 + f["recovery_rate"] * 0.5) * (1.0 - f["drowsiness"] * 0.3) * (1.0 - f["sickness_behavior"] * 0.3)
    bonus = f["focus"] * 0.3 + f["executive_control"] * 0.2 + f["working_memory"] * 0.2
    disrupt = f["anxiety"] * 0.3 + f["drowsiness"] * 0.2 + f["sickness_behavior"] * 0.2
    plastic = f["growth_plasticity"] * 0.5 + f["learning_rate"] * 0.3 + f["recovery_rate"] * 0.2
    reg = f["regulation_boost"] * 0.5 + f["executive_control"] * 0.3 + f["hrv"] * 0.2
    amp = 1.0 + f["emotional_salience"] * 0.3 + f["arousal"] * 0.2
    return [rclamp_or(accum, 1.0, 4.0, 1.0), rclamp_or(recov, 1.0, 3.0, 1.0), neuro_narrow(drain, "0.5", "3.0", "1.0"),
            neuro_narrow(back, "0.2", "2.0", "1.0"), neuro_narrow(1.0 - bonus + disrupt, "0.3", "2.0", "1.0"),
            neuro_narrow(plastic, "0.1", "2.0", "1.0"), neuro_narrow(reg, "0.3", "2.5", "1.0"),
            neuro_narrow(amp, "0.5", "2.0", "1.0")]


def neuroscience_rows():
    """tests/golden/neuroscience.tsv: the bridge on mastishk 2.0.2's MskBrainMoodEffect, given as its 28 binary64
    fields (ADR 009 row 24: an effect is mastishk's to compute, its f32 and f64 releases differing by design, class F
    (3)). Class B: every function, bhava's binary64 arithmetic narrowed once as 2.1.0 does; `brain_adjusted` scales an
    energy and a stress state's rates (binary32 products) and nudges a mood. `apply_brain_state` is not carried (ADR
    009 row 29)."""
    m = tier_module("neuroscience")
    rng = Rng(SEED + 5600)
    R = TIER.rnd
    ds = list(T64.specials()) + [0.0, 0.3, 0.5, 0.8, 1.0, 2.0, 3.0, 10.0, 50.0, 100.0, -1.0, 1e300, -1e300]

    def vd(v):
        return [T64.tok(x) for x in v]

    def vt(v):
        return [TIER.tok(x) for x in v]
    effects = [list(BRAIN_DEFAULT)]
    for k in range(len(BRAIN_FIELDS)):
        for x in ds:
            e = list(BRAIN_DEFAULT)
            e[k] = x
            effects.append(e)
    effects += [[10.0] * 28, [-10.0] * 28, [NAN] * 28]
    for _ in range(600):
        effects.append([rng.pick(ds) if rng.unit() < 0.03 else rng.uniform(-0.5, 3.0) for _ in range(28)])
    for e in effects:
        sc = neuro_scalars(e)
        m.row("mood_from_brain", "B", vd(e), vt(neuro_mood(e)))
        m.row("stress_from_brain", "B", vd(e), vt(sc[0:2]))
        m.row("energy_from_brain", "B", vd(e), vt(sc[2:4]))
        for name, x in zip(("flow_from_brain", "growth_from_brain", "regulation_from_brain", "salience_from_brain"),
                           sc[4:]):
            m.row(name, "B", vd(e), vt([x]))
    energy0 = [1.0, 0.5, 0.0, lit32("0.05"), lit32("0.03"), 42.0, 7.0, 1.0, 2.0]
    stress0 = [0.0, lit32("0.02"), lit32("0.05"), lit32("0.3"), lit32("0.7")]
    for n, e in enumerate(effects[::3]):
        en = energy0 if n % 2 == 0 else [R(rng.uniform(0, 1)) for _ in range(9)]
        st = stress0 if n % 3 == 0 else [R(rng.uniform(0, 1)) for _ in range(5)]
        mood = [0.0] * 6 if n % 4 == 0 else [R(rng.uniform(-1, 1)) for _ in range(6)]
        sc = neuro_scalars(e)
        en2, st2, mood2 = list(en), list(st), list(mood)
        en2[4], en2[3] = R(en[4] * sc[2]), R(en[3] * sc[3])
        st2[2], st2[1] = R(st[2] * sc[0]), R(st[1] * sc[1])
        for k, d in enumerate(neuro_mood(e)):
            mood2 = mood_nudge(mood2, k, d)
        m.row("brain_adjusted", "B", vd(e) + vt(en + st + mood), vt(en2 + st2 + mood2))
    return m


# ── the example (M11 part 1) ──

NPC_SENTENCE = "This is wonderful! I love helping people!"


def npc_example():
    """docs/examples/npc_personality.expected: what 2.1.0's `examples/npc_personality.rs` prints, from the models: the
    agnos preset's name and summary, its personality prompt (each `println!` adding its newline, the prompt's own last
    one leaving a blank line) and its identity prompt; a new state stimulated with joy 0.8 and then interest 0.6, the
    intensity and dominant emotion of its mood; and the sentiment of the example's sentence, `{:.2}` each. Between the
    two stimulations 2.1.0's clock moves by microseconds, whose decay rounds away at binary32 (a fraction of 2^-23 of
    0.8 at the 300 s half-life), so no time passes here."""
    kinds, levels = enum_variants("traits/kind", "TraitKind"), enum_variants("traits/kind", "TraitLevel")
    behs = {(k, lv): t for k, lv, t in rs.trait_descriptions()["trait_behavior"]}
    p = next(x for x in preset_defs() if x["id"] == "agnos")
    ins = [behs[(kinds[k], levels[v])] for k, v in enumerate(p["levels"]) if v != levels.index("Balanced")]
    prompt = "" if not ins else "## Personality\n\n" + "".join(f"- {b}\n" for b in ins)
    emos = enum_variants("mood/types", "Emotion")
    mood = mood_nudge([0.0] * 6, emos.index("Joy"), lit32("0.8"))
    mood = mood_nudge(mood, emos.index("Interest"), lit32("0.6"))
    intensity = rsqrt(TIER, mood_dot(mood, mood))
    dominant = display_table("mood/types", "Emotion")[emos[mood_dominant(mood)]]
    valence = sent_analyze(NPC_SENTENCE, [[] for _ in CFG_FIELDS], sentiment_tables())[0]
    positive = "true" if valence > lit32("0.1") else "false"
    return (f"Loaded preset: {p['name']} — {p['summary']}\n\n{prompt}\n{arche_identity_prompt(p['content'])}\n"
            f"Mood intensity: {fixed32(intensity, 2)}\nDominant emotion: {dominant}\n\n"
            f"Sentiment: valence={fixed32(valence, 2)}, positive={positive}\n")


# ── owned: the stable sort (M1b part 4; D14, ADR 009 row 14) ──

def sort_stable(keys, descending):
    """The order `_bhv_sort_stable` gives (ADR 009 row 14): the indices of `keys` sorted stably, ascending or
    descending, every NaN key after every other key in its original order; −0 and +0 equal. Python's sorted is stable;
    the key puts NaN last and negates for descending, −(−0) equal to +0 again."""
    def k(i):
        x = keys[i]
        if x != x:
            return (1, 0.0)
        return (0, -x if descending else x)
    return sorted(range(len(keys)), key=k)


def owned_rows():
    """tests/golden/owned.tsv, class A: `sort_stable` (v:n binary64 keys, i:descending → v:n indices) over empty and
    single vectors, every position of one NaN and of NaNs of every kind among finite keys, ±0, ±∞ and ties, duplicates,
    and seeded vectors up to 64 keys, both directions. Without a NaN the comparator is 2.1.0's and the order is its;
    with one, the port's specified order (ADR 009 row 14)."""
    m = g.Module("owned")
    rng = Rng(SEED + 1000)
    T = T64
    cases = [[], [1.0], [NAN], [2.0, 1.0], [1.0, 1.0], [0.0, -0.0], [-0.0, 0.0], [INF, -INF, 0.0],
             [3.0, NAN, 1.0, NAN, 2.0], [NAN, NAN, NAN], [T.qnan_neg, 1.0, T.snan, -1.0], [5.0] * 7]
    base = [4.0, 1.0, 3.0, 1.0, 5.0, 2.0, 2.0]
    for k in range(len(base) + 1):
        cases.append(base[:k] + [NAN] + base[k:])
    pool = [0.0, -0.0, 1.0, -1.0, 0.5, INF, -INF, NAN, T.snan, T.qnan_neg, 1e-300, 2.0, 2.0]
    for _ in range(150):
        n = rng.int(2, 64)
        cases.append([rng.pick(pool) if rng.unit() < 0.35 else float(rng.int(-5, 5)) if rng.unit() < 0.5
                      else rng.uniform(-10.0, 10.0) for _ in range(n)])
    for keys in cases:
        for desc in (1, 0):
            order = sort_stable(keys, desc == 1)
            m.row("sort_stable", "A", [g.v(len(keys))] + [T.tok(x) for x in keys] + [g.i(desc)],
                  [g.v(len(order))] + [g.i(i) for i in order],
                  "stable, NaN keys last (ADR 009 row 14)" + (", descending" if desc else ", ascending"))
    return m


# ── ucd: every scalar value through text.cyr (M1b; probe P5's M1b half) ──

# Rust's char predicates the sweep checks, by their golden names, with text_ref's model of each.
UCD_PREDICATES = (("char::is_whitespace", "_is_whitespace"), ("char::is_alphabetic", "_is_alphabetic"),
                  ("char::is_numeric", "_is_numeric"), ("char::is_alphanumeric", "_is_alphanumeric"),
                  ("char::is_cased", "_is_cased"), ("char::is_case_ignorable", "_is_case_ignorable"))


def scalar_values():
    """Every Unicode scalar value, ascending: 0 to U+10FFFF without the surrogates."""
    return [c for c in range(0x110000) if not 0xD800 <= c <= 0xDFFF]


def ucd_rows():
    """tests/golden/ucd.tsv, class A: each predicate over every scalar value, as the ranges of the scalars it is true
    for (`<predicate>::ranges`: v:n, then each range's first and last), and `char::to_lowercase` over every scalar
    value, as the scalars it changes (`char::to_lowercase::changed`: v:n, then each as cp, its first lowercase code
    point and its second or -1), all from text_ref.py, independent of lib/unicode's tables (ADR 014 Text 5)."""
    m = g.Module("ucd")
    cps = scalar_values()
    for name, fn in UCD_PREDICATES:
        f = getattr(text_ref, fn)
        ranges = []
        for c in cps:
            if f(c):
                if ranges and ranges[-1][1] == c - 1:
                    ranges[-1][1] = c
                else:
                    ranges.append([c, c])
        toks = [g.v(len(ranges))] + [g.i(x) for lo, hi in ranges for x in (lo, hi)]
        m.row(f"{name}::ranges", "A", [], toks, f"{len(ranges)} ranges, {sum(h - l + 1 for l, h in ranges):,} chars")
    changed = []
    for c in cps:
        low = text_ref._to_lower(c)
        if low != (c,):
            if len(low) > 2:
                raise SystemExit(f"gen: U+{c:04X} lowercases to {len(low)} code points: the sweep's row has room for 2")
            changed.append((c, low[0], low[1] if len(low) > 1 else -1))
    m.row("char::to_lowercase::changed", "A", [], [g.v(len(changed))] + [g.i(x) for t3 in changed for x in t3],
          f"{len(changed):,} scalar values")
    return m


# ── error: BhavaError's and ValidationError's Display (M1a) ──

# 2.1.0's Display texts, transcribed from error.rs:6–33 (thiserror's `#[error("…")]`) and archetype.rs:303–313
# (ValidationError's `fmt`): (variant, the format string's line, the format, its fields in the variant's order).
# Network (error.rs:28–30, the `ai` feature's) is not carried (D7). error_formats() holds each format's placeholders to
# the spec's recorded facts (rustsrc.format_placeholders, D17).
ERROR_FORMATS = (
    ("UnknownTrait", "error", 7, "unknown trait: {name}", ("name",)),
    ("UnknownTraitLevel", "error", 10, "unknown trait level '{level}' for trait '{trait_name}'",
     ("trait_name", "level")),
    ("MoodOutOfRange", "error", 13, "mood dimension out of range: {dimension} = {value} (must be -1.0..=1.0)",
     ("dimension", "value")),
    ("UnknownLayer", "error", 16, "unknown archetype layer: {name}", ("name",)),
    ("UnknownPreset", "error", 19, "unknown preset: {id}", ("id",)),
    ("InvalidConfig", "error", 22, "invalid personality config: {reason}", ("reason",)),
    ("InvalidDecayRate", "error", 25, "decay rate must be positive: {rate}", ("rate",)),
    ("Storage", "error", 32, "storage error: {0}", ("0",)),
    ("MissingRequired", "archetype", 306, "required layer missing: {layer}", ("layer",)),
    ("TooLong", "archetype", 308, "{layer} too long: {length} chars (max {max})", ("layer", "length", "max")),
    ("TooShort", "archetype", 311, "{layer} too short: {length} chars (min {min})", ("layer", "length", "min")),
)
# D7's codes: BHV_ERR_NONE, the variants above in order, then the Cyrius-only codes (src/error.cyr).
ERROR_CODES = ("None",) + tuple(f[0] for f in ERROR_FORMATS) + ("OutOfMemory", "Deserialize", "BufferTooSmall",
                                                                    "InvalidId")
PLACEHOLDER = re.compile(r"\{(\w+)\}")


def error_formats():
    """ERROR_FORMATS, after proving each format's placeholders are the spec's at its line, in order (thiserror's are
    recorded as `.field`, a tuple variant's as `.0`), and that the spec's error.rs has no other placeholder but
    Network's (line 29)."""
    facts = collections.defaultdict(list)
    for spec, arg, mod, line in rs.format_placeholders():
        if mod in ("error", "archetype"):
            facts[(mod, line)].append((spec, arg))
    for variant, mod, line, fmt, _ in ERROR_FORMATS:
        want = [("", ("." if mod == "error" else "") + name) for name in PLACEHOLDER.findall(fmt)]
        if facts.get((mod, line)) != want:
            raise SystemExit(f"gen: {variant}'s format {fmt!r} does not match the spec's placeholders at {mod}.rs:"
                             f"{line}: {facts.get((mod, line))}")
    covered = {line for _, mod, line, _, _ in ERROR_FORMATS if mod == "error"} | {29}
    extra = sorted(line for mod, line in facts if mod == "error" and line not in covered)
    if extra:
        raise SystemExit(f"gen: error.rs has placeholders at lines {extra} that ERROR_FORMATS does not model")
    return ERROR_FORMATS


# The texts the error rows carry: error.rs's tests' payloads, then UTF-8, quotes, a percent sign, whitespace and a long
# text.
ERROR_TEXTS = ("charisma", "humor", "manic", "joy", "arousal", "aura", "ghost", "empty name", "bad",
               "connection refused", "", "ünïcödé", "日本語", "it's", "100%", "a b\tc\nd", '"q"', "x" * 300)
# usize values for TooLong / TooShort: Rust's `{}` of each, up to usize::MAX.
ERROR_USIZES = (0, 1, 7, 12, 4096, 2 ** 31, 2 ** 63 - 1, 2 ** 63, 2 ** 64 - 1)


def error_rows():
    """tests/golden/error.tsv, class A: each code's Rust variant name (`error::name`, i:code → E:<Variant>, and
    `Unknown` for a value that is no code), and the Display text of every variant over ERROR_TEXTS, its f32 (f32 tier)
    or f64 (f64 tier) over display_values' specials, the error.rs tests' values and seeded draws, and its usizes over
    ERROR_USIZES (`<Variant>::to_string`)."""
    formats = error_formats()
    m = g.Module("error")
    for code, name in enumerate(ERROR_CODES):
        m.row("error::name", "A", [g.i(code)], [g.err(name)])
    for code in (len(ERROR_CODES), 99, -1):
        m.row("error::name", "A", [g.i(code)], [g.err("Unknown")])
    for variant, _, _, fmt, fields in formats:
        fn = f"{variant}::to_string"
        if fields in (("name",), ("id",), ("reason",), ("0",), ("layer",)):
            for text in ERROR_TEXTS:
                m.row(fn, "A", [g.s(text)], [g.s(fmt.replace("{" + fields[0] + "}", text))])
        elif variant == "UnknownTraitLevel":
            for a, b in [("humor", "manic")] + [(ERROR_TEXTS[k], ERROR_TEXTS[-1 - k]) for k in range(len(ERROR_TEXTS))]:
                m.row(fn, "A", [g.s(a), g.s(b)], [g.s(fmt.format(trait_name=a, level=b))])
        elif variant in ("MoodOutOfRange", "InvalidDecayRate"):
            for t in TIERS:
                rng = Rng(SEED + 200 + t.width)
                R = t.rnd
                xs = list(t.specials()) + [R(1.5), R(2.5), R(-0.5), R(-1.5), R(1.0000001), R(-0.1)]
                xs += [R(rng.uniform(-3.0, 3.0)) for _ in range(40)] + [t.from_bits(rng.next() & ((1 << t.width) - 1)
                                                                                    & ~(1 << (t.width - 2)))
                                                                        for _ in range(20)]
                for k, x in enumerate(xs):
                    text = display_text(t, x)
                    if variant == "MoodOutOfRange":
                        dim = ERROR_TEXTS[k % len(ERROR_TEXTS)]
                        m.row(fn, "A", [g.s(dim), t.tok(x)], [g.s(fmt.format(dimension=dim, value=text))])
                    else:
                        m.row(fn, "A", [t.tok(x)], [g.s(fmt.format(rate=text))])
        else:
            for k, (n1, n2) in enumerate([(a, b) for a in ERROR_USIZES for b in ERROR_USIZES[::2]]):
                layer = ERROR_TEXTS[k % len(ERROR_TEXTS)]
                m.row(fn, "A", [g.s(layer), g.i(n1), g.i(n2)],
                      [g.s(fmt.format(layer=layer, length=n1, **{fields[2]: n2}))])
    return m


# ── types: Normalized01, Balanced11, ThresholdClassifier, evict_min (M1a part 3) ──

def newtype_new(x, lo, hi):
    """`Normalized01::new` / `Balanced11::new` (types.rs:55, :136): a finite x is `x.clamp(lo, hi)` (a zero keeps its
    sign: −0 stays −0 in [0, 1], ADR 009 row 33), anything else 0.0."""
    return rclamp(x, lo, hi) if math.isfinite(x) else 0.0


def threshold_classify(pairs, default, x):
    """`ThresholdClassifier::classify` (types.rs:213): the label of the first threshold, in the table's order, that
    x >= it; else the default (so a NaN x always gets the default)."""
    for th, label in pairs:
        if x >= th:
            return label
    return default


def evict_index(scores):
    """The index `evict_min` (types.rs:252) swap-removes, or None for an empty vec: each score NaN read as +inf, the
    first that is strictly below every earlier one (`i == 0 || s < min_score`), so ties and ±0 keep the earliest."""
    best, idx = None, None
    for k, sc in enumerate(scores):
        sc = INF if sc != sc else sc
        if k == 0 or sc < best:
            best, idx = sc, k
    return idx


def types_rows(t=None):
    """tests/golden/types.tsv (tier t, T32 by default) or tests/golden/f64/types.tsv (T64, M12 part 3), class A: `new`
    and the Display of the result for both newtypes, at the tier's width, over the specials, every bound and its
    neighbours, ±0 and seeded draws; `classify` with types.rs's test classifier ([(0.7, High), (0.3, Medium)], Low;
    labels 0, 1, 2) over its bounds and draws; and `evict_min`'s choice over score vectors (an f64 island, the same in
    both tiers): NaNs of every kind, ±∞, ±0 ties, duplicates and seeded draws."""
    t = t or T32
    m = g.Module("types" if t is T32 else "f64/types")
    R = t.rnd
    rng = Rng(SEED + 300)
    xs = list(t.specials())
    for b in (0.0, 1.0, -1.0, 0.5, -0.5):
        xs += [t.next_up(R(b)), t.next_down(R(b))]
    xs += [R(rng.uniform(-3.0, 3.0)) for _ in range(150)] + [R(rng.uniform(-1.0, 1.0)) for _ in range(100)]
    xs += [R(rng.log_uniform(-40, 38)) for _ in range(40)] + [-R(rng.log_uniform(-40, 38)) for _ in range(40)]
    xs += [R(0.42), R(0.7), R(5.0), R(-0.3), R(-5.0), R(1.5), R(0.75), R(-0.25)]
    for x in xs:
        for name, lo, hi in (("Normalized01", 0.0, 1.0), ("Balanced11", -1.0, 1.0)):
            v = newtype_new(x, lo, hi)
            m.row(f"{name}::new", "A", [t.tok(x)], [t.tok(v)])
            m.row(f"{name}::to_string", "A", [t.tok(x)], [g.s(display_text(t, v))],
                  f"format!(\"{{}}\", {name}::new(x))")
    pairs = [(R(0.7), 0), (R(0.3), 1)]
    cx = list(t.specials()) + [R(0.0), R(0.1), R(0.5), R(0.9), R(1.0)]
    for th, _ in pairs:
        cx += [th, t.next_up(th), t.next_down(th)]
    cx += [R(rng.uniform(-0.5, 1.5)) for _ in range(120)]
    for x in cx:
        m.row("ThresholdClassifier::classify", "A", [t.tok(x)], [g.i(threshold_classify(pairs, 2, x))],
              "types.rs's TEST_CLASSIFIER: [(0.7, High = 0), (0.3, Medium = 1)], Low = 2")
    T = T64
    cases = [[], [10.0, 3.0, 7.0, 1.0, 5.0], [42.0], [5.0, 1.0, 3.0], [NAN, 3.0, 1.0, 2.0], [NAN, NAN],
             [T.qnan_neg, T.snan, 2.0], [INF, NAN, INF], [-INF, -INF], [0.0, -0.0], [-0.0, 0.0], [1.0, 1.0, 1.0],
             [3.0, 2.0, 2.0, 1.0, 1.0], [NAN, -INF], [T.max, INF, NAN], [T.sub, 0.0, -T.sub]]
    pool = [0.0, -0.0, 1.0, -1.0, 0.5, INF, -INF, NAN, T.snan, T.qnan_neg, T.sub]
    for _ in range(80):
        n = rng.int(1, 12)
        cases.append([rng.pick(pool) if rng.unit() < 0.3 else rng.uniform(-10.0, 10.0) for _ in range(n)])
    for sc in cases:
        k = evict_index(sc)
        m.row("evict_min", "A", [g.v(len(sc))] + [T.tok(x) for x in sc], [g.NONE if k is None else g.i(k)],
              "the index evict_min swap-removes (scores: an f64 island)")
    return m


# ── curves: ExponentialDecay and LogisticCurve (M1a part 4; an f64 island) ──

def core_f64(base):
    """The binary64 value of a core constant bhava names (`CORE_LN_2`: f64::consts::LN_2), from its recorded bits."""
    return g.from_bits(next(c for c in core_items() if c["base"] == base)["bits"][64])


def exp_decay_new(half_life):
    """`ExponentialDecay::new(half_life)` (curves.rs:71): a half-life that is finite and > 0 kept, else 1.0; then
    `lambda = LN_2 / hl`, one correctly rounded binary64 division. Returns (half_life, lambda)."""
    hl = half_life if math.isfinite(half_life) and half_life > 0.0 else 1.0
    return hl, core_f64("CORE_LN_2") / hl


def exp_decay_factor(lam, elapsed):
    """`decay_factor(elapsed)` (curves.rs:100): 1.0 for a NaN or non-positive elapsed, else `(-lambda * elapsed)
    .exp()`: the negation exact, one rounded product, then exp correctly rounded (MPFR)."""
    if elapsed != elapsed or elapsed <= 0.0:
        return 1.0
    return T64.exp(-lam * elapsed)


def logistic(midpoint, steepness, x):
    """`LogisticCurve::evaluate(x)` (curves.rs:143): `1.0 / (1.0 + (-steepness * (x - midpoint)).exp())`, each
    operation one binary64 rounding in the source's order, exp correctly rounded; 0.5 when that is NaN."""
    v = 1.0 / (1.0 + T64.exp(-steepness * (x - midpoint)))
    return 0.5 if v != v else v


def curves_rows(name="curves"):
    """tests/golden/curves.tsv (and, the same rows, tests/golden/f64/curves.tsv: name "f64/curves", M12 part 3):
    curves.rs is an f64 island, the same binary64 code in both tiers, so its rows are one set. `ExponentialDecay::new` (B: one division) over every special and half-lives from 1 µs to centuries;
    `decay_factor` (C, 0 ulp) over those half-lives × elapsed times from 0 to many half-lives, NaN and ±∞ included;
    `LogisticCurve::evaluate` (C) over the specials of all three inputs, the saturating ends, and seeded draws."""
    m = g.Module(name)
    T = T64
    rng = Rng(SEED + 400)
    sp = list(T.specials())
    hls = sp + [10.0, 300.0, 3600.0, 86400.0, 604800.0, 0.000001, 1e-300 * 1e-8, 1e300, 31557600.0 * 100]
    hls += [rng.log_uniform(-6, 9) for _ in range(30)]
    for h in hls:
        hl, lam = exp_decay_new(h)
        m.row("ExponentialDecay::new", "B", [T.tok(h)], [T.tok(hl), T.tok(lam)], "(half_life(), lambda())")
    els = sp + [150.0, 10.0, 20.0, 0.0000001, 1e9, 3600.0 * 24 * 7]
    for h in hls[:30]:
        hl, lam = exp_decay_new(h)
        for e in els + [hl, 2.0 * hl, 0.5 * hl, 1000.0 * hl] + [rng.log_uniform(-6, 9) for _ in range(6)]:
            m.row("ExponentialDecay::decay_factor", "C", [T.tok(h), T.tok(e)], [T.tok(exp_decay_factor(lam, e))],
                  "ExponentialDecay::new(h).decay_factor(e)")
    lsp = [0.0, -0.0, 1.0, -1.0, 0.5, 4.0, -4.0, 1e300, -1e300, INF, -INF, T.qnan, T.snan]
    triples = [(a, b, c) for a in lsp[:9] for b in lsp for c in lsp[:9]]
    triples += [(0.0, 4.0, x) for x in (0.0, 5.0, -5.0, 0.5, 177.0, 178.0, -186.0, -187.0, 745.0, -746.0)]
    triples += [(5.0, 2.0, 5.0), (3.0, 2.5, 3.0), (0.0, 1.0, 1.0), (0.0, 10.0, 1.0), (0.0, NAN, 1.0)]
    for _ in range(400):
        triples.append((rng.uniform(-10.0, 10.0), rng.uniform(-20.0, 20.0), rng.uniform(-20.0, 20.0)))
    for a, b, c in triples:
        m.row("LogisticCurve::evaluate", "C", [T.tok(a), T.tok(b), T.tok(c)], [T.tok(logistic(a, b, c))],
              "LogisticCurve::new(midpoint, steepness).evaluate(x)")
    return m


# ── logging: BHAVA_LOG's grammar (M1a; ADR 009 row 10, D12) ──

# lib/log.cyr's levels, and src/logging.cyr's BHV_LOG_OFF; the rows name them.
LOG_NAMES = {0: "TRACE", 1: "DEBUG", 2: "INFO", 3: "WARN", 4: "ERROR", 6: "OFF"}
LOG_TRACE, LOG_DEBUG, LOG_INFO, LOG_WARN, LOG_ERROR, LOG_OFF = 0, 1, 2, 3, 4, 6


def log_word(b, plus):
    """The level a level word (bytes) names, or None: a decimal 0–5 (`+` first only when plus), leading zeros allowed,
    or a level name in any ASCII case (tracing's `LevelFilter::from_str`)."""
    digits = b[1:] if plus and b[:1] == b"+" else b
    if digits and all(0x30 <= c <= 0x39 for c in digits):
        return {0: LOG_OFF, 1: LOG_ERROR, 2: LOG_WARN, 3: LOG_INFO, 4: LOG_DEBUG, 5: LOG_TRACE}.get(int(digits))
    lower = bytes(c + 32 if 0x41 <= c <= 0x5A else c for c in b)
    return {b"trace": LOG_TRACE, b"debug": LOG_DEBUG, b"info": LOG_INFO, b"warn": LOG_WARN, b"error": LOG_ERROR,
            b"off": LOG_OFF}.get(lower)


def bhava_log_parse(b):
    """BHAVA_LOG's level for the value b (bytes), or None when the port refuses it (src/logging.cyr's header): a comma
    list of items, each empty, a level word, or `bhava`, `bhava=` or `bhava=<word>` (`+` allowed there); the last
    `bhava` item's level, else the last level word's, else WARN (no item, as unset: PE reads an empty value as
    unset)."""
    glob = target = None
    for item in b.split(b","):
        if not item:
            continue
        if item[:5] == b"bhava":
            if len(item) == 5 or item == b"bhava=":
                target = LOG_TRACE
            elif item[5:6] != b"=":
                return None
            else:
                target = log_word(item[6:], True)
                if target is None:
                    return None
        else:
            glob = log_word(item, False)
            if glob is None:
                return None
    return target if target is not None else glob if glob is not None else LOG_WARN


def log_forms():
    """The BHAVA_LOG values the rows read: every level word in three cases, the decimals with and without `+` and
    leading zeros, the `bhava` items, lists, and refusals (blanks, other targets, per-module and span directives,
    misspellings, non-ASCII and ill-formed UTF-8)."""
    names = ["trace", "debug", "info", "warn", "error", "off"]
    forms = [b"", b",", b",,", b",,,"]
    for n in names:
        forms += [n.encode(), n.upper().encode(), (n[0].upper() + n[1:]).encode(), ("bhava=" + n).encode(),
                  ("bhava=" + n.upper()).encode(), (n + ",").encode(), ("," + n).encode()]
    for d in ("0", "1", "2", "3", "4", "5", "6", "9", "00", "05", "005", "0000000000000000000005", "10",
              "99999999999999999999999"):
        forms += [d.encode(), ("+" + d).encode(), ("bhava=" + d).encode(), ("bhava=+" + d).encode()]
    forms += [b"bhava", b"bhava=", b"bhava==", b"bhava=+", b"bhava=++3", b"bhava=-1", b"bhava= warn", b"bhava=warn ",
              b"BHAVA", b"Bhava=warn", b"bhav", b"bhavax", b"bhava_x=info", b"bhava::mood=debug", b"bhava::mood",
              b"bhava[span]=debug", b"bhava[{x=1}]=info", b"bhava=warn=x", b"bhava=info,bhava=warn",
              b"bhava,error", b"error,bhava", b"bhava=error,trace", b"trace,bhava=error", b"info,warn", b"trace,off",
              b"off,trace", b"warn,,info", b"warn,bogus", b"other=debug", b"bhava=debug,other=info", b"info,bhava",
              b" warn", b"warn ", b"\twarn", b"warn\n", b"warning", b"inf", b"tracee", b"of", b"off2", b"+warn",
              b"+", b"-", b"=", b"=warn", b"debug=", b"w\xc3\xa4rn", b"\xc3\xa9", b"\xff", b"warn\x00", b"0x3",
              b"3.0", b"\xe2\x80\x8bwarn", b"WARN,BHAVA=INFO", b"warn," * 40 + b"bhava=trace", b"x" * 300]
    seen, out = set(), []
    for f in forms:
        if f not in seen and b"\x00" not in f:
            seen.add(f)
            out.append(f)
    return out


def logging_rows():
    """tests/golden/logging.tsv, class A: `BHAVA_LOG::parse` (the level, or n: when refused) and `BHAVA_LOG::level`
    (the level applied: WARN when unset, n: input, or refused) over log_forms(), from bhava_log_parse."""
    m = g.Module("logging")
    m.row("BHAVA_LOG::level", "A", [g.NONE], [g.e("LogLevel", "WARN")])
    for f in log_forms():
        lv = bhava_log_parse(f)
        m.row("BHAVA_LOG::parse", "A", [g.sb(f)], [g.NONE if lv is None else g.e("LogLevel", LOG_NAMES[lv])])
        m.row("BHAVA_LOG::level", "A", [g.sb(f)], [g.e("LogLevel", LOG_NAMES[LOG_WARN if lv is None else lv])])
    return m


MODULES = [("constants", constants), ("math", math_rows), ("midpoints", midpoint_rows), ("text", text_rows),
           ("error", error_rows), ("logging", logging_rows), ("types", types_rows), ("curves", curves_rows),
           ("ucd", ucd_rows), ("time", time_rows), ("json", json_rows), ("owned", owned_rows),
           ("traits", traits_rows), ("mood", mood_rows), ("archetype", archetype_rows),
           ("spirit", spirit_rows), ("presets", presets_rows), ("sentiment", sentiment_rows),
           ("monitor", monitor_rows), ("ai", ai_rows), ("relationship", relationship_rows),
           ("appraisal", appraisal_rows), ("stress", stress_rows), ("regulation", regulation_rows),
           ("growth", growth_rows), ("rhythm", rhythm_rows), ("microexpr", microexpr_rows),
           ("affective", affective_rows), ("proximity", proximity_rows), ("reasoning", reasoning_rows),
           ("eq", eq_rows), ("display_rules", display_rules_rows), ("energy", energy_rows),
           ("circadian", circadian_rows), ("flow", flow_rows), ("salience", salience_rows),
           ("actr", actr_rows), ("preference", preference_rows), ("active_hours", active_hours_rows),
           ("environment", environment_rows), ("signal_tick", signal_tick_rows), ("belief", belief_rows),
           ("intuition", intuition_rows), ("aesthetic", aesthetic_rows), ("zodiac", zodiac_rows),
           ("compat", compat_rows), ("psychology", psychology_rows),
           ("sociology", sociology_rows),
           ("physiology", physiology_rows),
           ("microbiology", microbiology_rows),
           ("atomic_time", atomic_time_rows),
           ("neuroscience", neuroscience_rows)]

# The f64 tier's golden modules (M12 part 3; ADR 012 Decisions 3, 9): each tier module's builder at binary64, written to
# tests/golden/f64/<module>.tsv and listed in modules.txt as `f64/<module>`, which tests/f64/parity.tcyr replays
# against src/f64/. A module joins as its builder takes the tier; an f64 island's rows (curves) are its own, again.
MODULES64 = [("types", lambda: types_rows(T64)), ("curves", lambda: curves_rows("f64/curves")),
             ("traits", lambda: tier_build(T64, traits_rows)), ("mood", lambda: tier_build(T64, mood_rows)),
             ("archetype", lambda: tier_build(T64, archetype_rows)), ("spirit", lambda: tier_build(T64, spirit_rows)),
             ("presets", lambda: tier_build(T64, presets_rows)), ("sentiment", lambda: tier_build(T64, sentiment_rows)),
             ("monitor", lambda: tier_build(T64, monitor_rows)), ("ai", lambda: tier_build(T64, ai_rows))]
# M5's to M8's (part 3c).
MODULES64 += [(m_, (lambda b: lambda: tier_build(T64, b))(globals()[f"{m_}_rows"])) for m_ in
              ("relationship", "appraisal", "stress", "regulation", "growth", "rhythm", "microexpr", "affective",
               "proximity", "reasoning", "eq", "display_rules",
               "energy", "circadian", "flow", "salience", "actr", "preference", "active_hours", "environment",
               "signal_tick", "belief", "intuition", "aesthetic", "zodiac")]
# The bridges' (part 3d), replayed by tests/f64/parity_bridges.tcyr against each sibling's f64 tier.
MODULES64 += [(m_, (lambda b: lambda: tier_build(T64, b))(globals()[f"{m_}_rows"])) for m_ in
              ("compat", "psychology", "sociology", "physiology", "microbiology", "atomic_time", "neuroscience")]


# ── src/traits_data.cyr: the descriptions tables (M2 part 1; plan §4.1) ──

def enum_variants(module, name):
    """The variants of the public enum `name` in `module`, in declaration order (rustsrc.public_items, a fact)."""
    out = [it["name"] for it in rs.public_items(module) if it["kind"] == "variant" and it.get("owner") == name]
    if not out:
        raise SystemExit(f"gen: {module}: no enum {name}")
    return out


def display_table(module, name):
    """{variant: Display text} of `impl_display!` for enum `name` (rustsrc.public_items' impl table, a fact)."""
    for it in rs.public_items(module):
        if it["kind"] == "impl" and it["name"] == "Display" and it.get("owner") == name:
            return {v: t.strip('"') for v, t in it["display"]}
    raise SystemExit(f"gen: {module}: no Display table for {name}")


def traits_data():
    """src/traits_data.cyr: traits/descriptions.rs's two tables (rustsrc.trait_descriptions, a fact), indexed by
    kind × 5 + level in TraitKind's and TraitLevel's declaration order: every level's name, and every behavior text
    (none for Balanced)."""
    kinds = enum_variants("traits/kind", "TraitKind")
    levels = enum_variants("traits/kind", "TraitLevel")
    d = rs.trait_descriptions()
    names = {(k, lv): t for k, lv, t in d["trait_level_name"]}
    behs = {(k, lv): t for k, lv, t in d["trait_behavior"]}
    if set(names) != {(k, lv) for k in kinds for lv in levels}:
        raise SystemExit("gen: trait_level_name does not cover every (kind, level)")
    if set(behs) != {(k, lv) for k in kinds for lv in levels if lv != "Balanced"}:
        raise SystemExit("gen: trait_behavior does not cover every (kind, level) but Balanced")
    out = ["# traits_data.cyr — traits/descriptions.rs's tables: each trait level's name and behavioral instruction",
           "# (M2).", "#",
           "# GENERATED by scripts/oracle/gen.py from the spec's recorded fact rustsrc.trait_descriptions",
           "# (rust-old/src/traits/descriptions.rs, read as text; D17). Do not edit.", "# Regenerate: " + REGENERATE,
           "#"]
    out += wrap("#", f"Indexed by kind × 5 + level, with TraitKind's {len(kinds)} kinds and TraitLevel's {len(levels)} "
                "levels in declaration order (src/traits_shared.cyr's BHV_TRAIT_KIND_* and BHV_TRAIT_LEVEL_*). "
                "Shared by both precision tiers: no float.")
    out += ["", "# The number of (kind, level) pairs: each table's length.",
            f"const _BHV_TRAITS_PAIRS = {len(kinds) * len(levels)};"]
    out += ["", "# trait_level_name's text for index k, or the empty text past the table.", "#must_use",
            "fn _bhv_traits_level_name_at(k): i64 {", "    match k {"]
    for i, (k, lv) in enumerate((k, lv) for k in kinds for lv in levels):
        out.append(f'        {i} => {{ return "{names[(k, lv)]}"; }}')
    out += ['        _ => { return ""; }', "    }", '    return "";', "}", "",
            "# trait_behavior's text for index k, or 0 for a Balanced level (Rust's None) and past the table.",
            "#must_use", "fn _bhv_traits_behavior_at(k): i64 {", "    match k {"]
    for i, (k, lv) in enumerate((k, lv) for k in kinds for lv in levels):
        if lv == "Balanced":
            continue
        # cyrlint reads "follow-up" in a line as an untracked deferral; in a description it is the text itself.
        mark = "  #skip-lint" if "follow-up" in behs[(k, lv)].lower() else ""
        out += [f"        {i} => {{", f'            return "{behs[(k, lv)]}";{mark}', "        }"]
    out += ["        _ => { return 0; }", "    }", "    return 0;", "}"]
    text = "\n".join(out) + "\n"
    for line in text.split("\n"):
        if len(line.encode("utf-8")) > 120:
            raise SystemExit(f"gen: traits_data.cyr line over 120 bytes: {line[:60]}")
        if '\\' in line or line.count('"') % 2:
            raise SystemExit(f"gen: traits_data.cyr: a text needs escaping: {line[:60]}")
    return text


# ── src/archetype_data.cyr (M4 part 1) ──

def cyr_literal(text):
    """A Cyrius string literal of `text`: `\n` the only escape written; a quote, a backslash or another control byte is
    refused."""
    if '"' in text or "\\" in text or any(ord(c) < 32 and c != "\n" for c in text):
        raise SystemExit(f"gen: a generated text needs escaping: {text[:60]!r}")
    return '"' + text.replace("\n", "\\n") + '"'


def text_return(indent, text):
    """`return "text";`, marked for cyrlint when the line passes 120 bytes (a Cyrius literal can't be split)."""
    line = f"{indent}return {cyr_literal(text)};"
    return line + ("  #skip-lint" if len(line.encode("utf-8")) > 120 else "")


def match_fn(comment, name, arms, other):
    """A generated lookup fn: `name(k)` returns arms[k], a text, an integer or None (0), and `other` past them."""
    out = wrap("#", comment) + ["#must_use", f"fn {name}(k): i64 {{", "    match k {"]
    for i, x in enumerate(arms):
        if isinstance(x, int):
            out.append(f"        {i} => {{ return {x}; }}")
        else:
            out += [f"        {i} => {{", text_return("            ", x), "        }"]
    return out + [f"        _ => {{ return {other}; }}", "    }", f"    return {other};", "}", ""]


def archetype_data():
    """src/archetype_data.cyr: archetype.rs's static text (rustsrc.archetype_tables, a fact): each layer's description,
    the whole preamble, and the templates' names, descriptions and (layer, text) pairs."""
    temps = arche_templates()
    pairs = [p for _, _, _, ls in temps for p in ls]
    first = [sum(len(ls) for _, _, _, ls in temps[:i]) for i in range(len(temps))]
    pre = arche_preamble()
    out = ["# archetype_data.cyr — archetype.rs's static text: the layers' descriptions, the preamble and the templates",
           "# (M4).", "#", "# GENERATED by scripts/oracle/gen.py from the spec's recorded fact rustsrc.archetype_tables",
           "# (rust-old/src/archetype.rs, read as text; D17). Do not edit.", "# Regenerate: " + REGENERATE, "#"]
    out += wrap("#", "A layer is src/archetype_shared.cyr's BHV_IDENTITY_LAYER_* member, a template its index in "
                "`list_templates`' order. Shared by both precision tiers: no float.")
    out += ["", "# The number of templates, `list_templates().len()`.", f"const BHV_TEMPLATE_COUNT = {len(temps)};",
            "# The templates' (layer, text) pairs, all told.", f"const _BHV_TEMPLATE_PAIRS = {len(pairs)};",
            "# The preamble's length in bytes.", f"const _BHV_PREAMBLE_LEN = {len(pre.encode('utf-8'))};", ""]
    out += match_fn("`IdentityLayer::description` of layer k as a C string; 0 for no member.",
                    "_bhv_identity_layer_description_at", [arche_layer_text(k)[1] for k in range(len(LAYERS))], 0)
    out += wrap("#", "`compose_preamble()` (archetype.rs:219), whose every byte is constant: the opening, a line for each "
                "layer and the close, _BHV_PREAMBLE_LEN bytes.")
    out += ["#must_use", "fn _bhv_preamble_text(): i64 {", text_return("    ", pre), "}", ""]
    out += match_fn("Template k's name; 0 past the last.", "_bhv_template_name_at", [n for _, n, _, _ in temps], 0)
    out += match_fn("Template k's description; 0 past the last.", "_bhv_template_about_at",
                    [a for _, _, a, _ in temps], 0)
    out += match_fn("The index of template k's first pair; past the last, the number of pairs.",
                    "_bhv_template_first_at", first, "_BHV_TEMPLATE_PAIRS")
    out += match_fn("Pair k's layer; -1 past the last.", "_bhv_template_pair_layer", [k for k, _ in pairs], "0 - 1")
    out += match_fn("Pair k's text; 0 past the last.", "_bhv_template_pair_text", [x for _, x in pairs], 0)
    return "\n".join(out[:-1]) + "\n"


# ── src/presets_data.cyr (M4 part 2) ──

def presets_data():
    """src/presets_data.cyr: presets.rs's static data (rustsrc.preset_tables, a fact): each preset's id, name, summary,
    profile name and description, its 15 trait levels, and its identity's (layer, text) pairs."""
    ps = preset_defs()
    pairs = [(k, x) for p in ps for k, x in enumerate(p["content"]) if x is not None]
    first = [sum(x is not None for q in ps[:i] for x in q["content"]) for i in range(len(ps))]
    out = ["# presets_data.cyr — presets.rs's static data: the built-in personality presets (M4).", "#",
           "# GENERATED by scripts/oracle/gen.py from the spec's recorded fact rustsrc.preset_tables",
           "# (rust-old/src/presets.rs, read as text; D17). Do not edit.", "# Regenerate: " + REGENERATE, "#"]
    out += wrap("#", "A preset is its index in `list_presets`' order, a layer src/archetype_shared.cyr's "
                "BHV_IDENTITY_LAYER_* member, a trait and a level src/traits_shared.cyr's. Shared by both precision "
                "tiers: no float.")
    out += ["", "# The number of presets, `list_presets().len()`.", f"const BHV_PRESET_COUNT = {len(ps)};",
            "# The presets' (layer, text) pairs, all told.", f"const _BHV_PRESET_PAIRS = {len(pairs)};", ""]
    for key, name, what in (("id", "_bhv_preset_id_at", "id"), ("name", "_bhv_preset_name_at", "name"),
                            ("summary", "_bhv_preset_summary_at", "summary"),
                            ("profile", "_bhv_preset_profile_at", "profile's name"),
                            ("description", "_bhv_preset_description_at", "profile's description")):
        out += match_fn(f"Preset k's {what}; 0 past the last.", name, [p[key] for p in ps], 0)
    out += wrap("#", "Preset k's trait levels, a digit a trait in TraitKind's declaration order (0 Lowest to 4 Highest); "
                "0 past the last.")
    out += match_fn("", "_bhv_preset_levels_at", ["".join(map(str, p["levels"])) for p in ps], 0)[1:]
    out += match_fn("The index of preset k's first pair; past the last, the number of pairs.", "_bhv_preset_first_at",
                    first, "_BHV_PRESET_PAIRS")
    out += match_fn("Pair k's layer; -1 past the last.", "_bhv_preset_pair_layer", [k for k, _ in pairs], "0 - 1")
    out += match_fn("Pair k's text; 0 past the last.", "_bhv_preset_pair_text", [x for _, x in pairs], 0)
    return "\n".join(out[:-1]) + "\n"


# ── src/zodiac_data.cyr (M8) ──

def zodiac_data():
    """src/zodiac_data.cyr: zodiac.rs's static data (rustsrc.zodiac_tables, a fact), checked against the model's own
    transcription: each sign's 15 trait levels, and the three pairs of texts an element of Venus' gives a spirit."""
    d = rs.zodiac_tables()
    kinds, levels = enum_variants("traits/kind", "TraitKind"), enum_variants("traits/kind", "TraitLevel")
    own = {}
    for sign, sets in d["signs"]:
        lv = [levels.index("Balanced")] * len(kinds)
        for k, v in sets:
            lv[kinds.index(k)] = levels.index(v)
        own[sign] = lv
    if [own.get(s) for s in ZODIAC_SIGNS] != [sign_levels(k, kinds) for k in range(12)] or len(d["signs"]) != 12:
        raise SystemExit("gen: zodiac: sign_profile is not the transcription")
    adds = ("add_passion", "add_inspiration", "add_pain")
    if {e: tuple(x) for e, x in d["venus"]} != {e: tuple((a, *x) for a, x in zip(adds, v)) for e, v in VENUS.items()}:
        raise SystemExit("gen: zodiac: venus_spirit is not the transcription")
    out = ["# zodiac_data.cyr — zodiac.rs's static data: the signs' traits and what Venus gives a spirit (M8).", "#",
           "# GENERATED by scripts/oracle/gen.py from the spec's recorded fact rustsrc.zodiac_tables",
           "# (rust-old/src/zodiac.rs, read as text; D17). Do not edit.", "# Regenerate: " + REGENERATE, "#"]
    out += wrap("#", "A sign and an element are src/zodiac_shared.cyr's members, a trait and a level "
                "src/traits_shared.cyr's. Shared by both precision tiers: no float.") + [""]
    out += wrap("#", "Sign k's trait levels, a digit a trait in TraitKind's declaration order (0 Lowest to 4 Highest); "
                "0 past the last.")
    out += match_fn("", "_bhv_sign_levels_at", ["".join(map(str, own[s])) for s in ZODIAC_SIGNS], 0)[1:]
    texts = [x for e in ELEMENTS for item in VENUS[e] for x in item[:2]]
    out += match_fn("Element k / 6's text k % 6: its passion's name and description, its inspiration's, its pain's; 0 "
                    "past the last.", "_bhv_venus_text_at", texts, 0)
    return "\n".join(out[:-1]) + "\n"


# ── src/sentiment_data.cyr (M4 part 3) ──

def sentiment_data():
    """src/sentiment_data.cyr: sentiment.rs's word tables (the recorded const facts): each lexicon, the negators and the
    intensity modifiers as NUL-separated words in the source's order, and each modifier's multiplier in both tiers."""
    tab = sentiment_tables()
    words = [tab[k] for k in LEXICONS] + [tab["NEGATORS"], [w for w, _ in tab["INTENSIFIERS"]]]
    distinct = {w for x in words for w in x}
    out = ["# sentiment_data.cyr — sentiment.rs's word tables: the five lexicons, the negators and the intensity",
           "# modifiers (M4).", "#",
           "# GENERATED by scripts/oracle/gen.py from the spec's recorded facts (rustsrc.const_items of",
           "# rust-old/src/sentiment.rs, read as text; D17). Do not edit.", "# Regenerate: " + REGENERATE, "#"]
    out += wrap("#", "Each list's words are NUL-separated, in the source's order, and end at an empty one. Shared by both "
                "precision tiers: a multiplier comes as a BHV_ / BHV64_ pair.")
    out += ["", "# The words of every list, each counted once.", f"const _BHV_SENTIMENT_WORDS = {len(distinct)};",
            "# The longest word's length in bytes.", f"const _BHV_SENTIMENT_WORD_MAX = {max(map(len, distinct))};",
            "# The number of intensity modifiers.", f"const _BHV_INTENSIFIERS = {len(tab['INTENSIFIERS'])};", ""]
    out += wrap("#", "List k: the lexicons POSITIVE, NEGATIVE, TRUST, CURIOSITY and FRUSTRATION (0 to 4, "
                "src/sentiment_shared.cyr's BHV_LEXICON_*), NEGATORS (5) and INTENSIFIERS (6); 0 past the last.")
    out += ["#must_use", "fn _bhv_sentiment_list(k): i64 {", "    match k {"]
    for k, x in enumerate(words):
        line = f'            return "{"".join(w + chr(92) + "0" for w in x)}";'
        out += [f"        {k} => {{", line + ("  #skip-lint" if len(line) > 120 else ""), "        }"]
    out += ["        _ => { return 0; }", "    }", "    return 0;", "}", "",
            "# The ASCII chars that end a negation's scope, SCOPE_BREAKS (sentiment.rs:91).", "#must_use",
            "fn _bhv_scope_breaks(): i64 {", f"    return {cyr_literal(''.join(tab['SCOPE_BREAKS']))};", "}", "",
            "# Each intensity modifier's multiplier (sentiment.rs:99)."]
    for w, x in tab["INTENSIFIERS"]:
        out += [f"var BHV_INTENSIFIER_{w.upper()}: f32 = {f32_literal(lit32(x))};",
                f"var BHV64_INTENSIFIER_{w.upper()}: f64 = {f64_literal(float(x), g.bits(float(x)))};"]
    return "\n".join(out) + "\n"


# ── src/main.cyr's include block ──

MAIN_BEGIN = "# ── GENERATED by scripts/oracle/gen.py: [lib]'s list, in order. Do not edit between these lines. ──"
MAIN_END = "# ── end of the generated list ──"


def lf(text):
    """text with every CRLF and lone CR made LF (a generated file's line ends)."""
    return text.replace("\r\n", "\n").replace("\r", "\n")


def main_text(root, files):
    """src/main.cyr with its include block current: [lib]'s list between MAIN_BEGIN and MAIN_END, so `cyrius build
    src/main.cyr` compiles every module of the library warning-free and `cyrius vet src/main.cyr` vets each. Each listed
    file must exist, or be one this run generates (src/constants.cyr, before the first --write). The file is read as
    bytes; its hand-written lines are kept, with LF line ends (a CR anywhere is reported by --check and repaired by
    --write)."""
    path = root / "src" / "main.cyr"
    if not path.is_file():
        raise SystemExit("gen: src/main.cyr is missing (it is hand-written outside its generated block; restore it)")
    text = lf(path.read_bytes().decode("utf-8"))
    if text.startswith("﻿"):
        # A byte-order mark breaks the build while the block still compares equal: drop it, as a CR is dropped, so
        # --check reports src/main.cyr as differing and --write repairs it.
        text = text[1:]
    if text.count(MAIN_BEGIN) != 1 or text.count(MAIN_END) != 1:
        raise SystemExit("gen: src/main.cyr needs exactly one pair of generated-list markers")
    head, rest = text.split(MAIN_BEGIN, 1)
    tail = rest.split(MAIN_END, 1)[1]
    paths = lib_paths(root)
    for p in paths:
        if not (root / p).is_file() and p not in files:
            raise SystemExit(f"gen: [lib] lists {p}, which does not exist")
    block = "\n".join(f'include "{p}"' for p in paths)
    return head + MAIN_BEGIN + "\n" + block + "\n" + MAIN_END + tail


def lib_paths(root):
    """[lib]'s module list, in order, from cyrius.cyml (comments dropped; the list ends at the next section)."""
    lines = (root / "cyrius.cyml").read_bytes().decode("utf-8").splitlines()
    try:
        start = next(k for k, ln in enumerate(lines) if ln.strip() == "[lib]")
    except StopIteration:
        raise SystemExit("gen: cyrius.cyml has no [lib] section") from None
    body = []
    for ln in lines[start + 1:]:
        if re.match(r"\s*\[[\w.]+\]\s*(#.*)?$", ln):
            break
        code = ln.split("#", 1)[0].strip()
        if code:
            body.append(code)
    m = re.match(r"modules\s*=\s*\[(.*)\]\s*$", " ".join(body), re.S)
    paths = re.findall(r'"(src/[^"]+\.cyr)"', m.group(1)) if m else []
    if not paths:
        raise SystemExit("gen: cyrius.cyml's [lib] modules list is empty or unreadable")
    return paths


# ── the run ──

def self_checks(root):
    """Every self-check, before anything is generated: golden.py's, mpfr_ref.py's, rustsrc.py's (the spec's facts),
    this file's models, and the literal check (port plan §6.1, P1-39). Returns the summary line, which names the host's
    MPFR release."""
    ng = g.self_test()
    mpfr_ref.self_checks()
    rs.set_root(root)
    nr = rs.self_test()
    nm = model_checks()
    bad = rs.double_rounding_literals()
    if bad:
        raise SystemExit(f"gen: literal check (port plan §6.1, P1-39): literals that double-round through binary64 "
                         f"need bit patterns: {bad}")
    return (f"gen: self-checks pass (golden {ng}, mpfr_ref with MPFR {MPFR}, rustsrc {nr}, models {nm}); literal check "
            f"(port plan §6.1, P1-39): {len(rs.literal_texts())} literal texts, none double-rounds through binary64")


def outputs(root):
    """{relative path: bytes} of every generated file: UTF-8, LF line ends."""
    out = {}
    for name, build in MODULES:
        out[f"tests/golden/{name}.tsv"] = build().render(REGENERATE)
    for name, build in MODULES64:
        out[f"tests/golden/f64/{name}.tsv"] = build().render(REGENERATE)
    out["tests/golden/modules.txt"] = (
        "# bhava golden corpus: one module per line; tests/parity.tcyr replays the core's, parity_bridges.tcyr the bridges'"
        "\n# and tests/f64/parity.tcyr the f64 tier's (`f64/<module>`, M12)\n"
        + "".join(f"{name}\n" for name, _ in MODULES) + "".join(f"f64/{name}\n" for name, _ in MODULES64))
    out["src/constants.cyr"] = constants_data()
    out["src/traits_data.cyr"] = traits_data()
    out["src/archetype_data.cyr"] = archetype_data()
    out["src/presets_data.cyr"] = presets_data()
    out["src/sentiment_data.cyr"] = sentiment_data()
    out["src/zodiac_data.cyr"] = zodiac_data()
    out["tests/parity_const.cyr"] = parity_const()
    out["docs/examples/npc_personality.expected"] = npc_example()
    out["src/main.cyr"] = main_text(root, out)
    for p, text in out.items():
        if "\r" in text:
            raise SystemExit(f"gen: {p} would carry a CR byte")
    return {p: text.encode("utf-8") for p, text in out.items()}


def digest(data):
    return hashlib.sha256(data).hexdigest()


DIGESTS_MPFR = re.compile(r"# MPFR (\d+\.\d+\.\d+[\w.-]*) wrote these\.")


def read_digests(data):
    """({path: sha256}, the MPFR release digests.txt's comment names, or None) of digests.txt's bytes."""
    d, release = {}, None
    for line in data.decode("utf-8").split("\n"):
        m = DIGESTS_MPFR.match(line)
        if m:
            release = m.group(1)
        if line and not line.startswith("#"):
            parts = line.split("  ", 1)
            if len(parts) == 2:
                d[parts[1]] = parts[0]
    return d, release


def digests_text(files, release=None):
    """digests.txt's bytes: the comment (naming the MPFR release that wrote it, the host's by default), then one sha256
    per golden file."""
    release = release or MPFR
    lines = [
        "# sha256 of each generated golden file (D2: the corpus is not committed). gen.py --check requires each one",
        "# on disk and the one it regenerates to match its line here, and this file to be exactly what --digests",
        "# writes. The golden files name no MPFR release, so the digests depend on the values alone.",
        f"# MPFR {release} wrote these. Regenerate after a reviewed change only: "
        "python3 -I -B scripts/oracle/gen.py --digests ."]
    lines += [f"{digest(data)}  {p}" for p, data in sorted(files.items()) if p.startswith("tests/golden/")]
    return ("\n".join(lines) + "\n").encode("utf-8")


def row_counts(files):
    """{(module, fn, class): rows} of the golden files."""
    out = {}
    for p, data in files.items():
        if not p.endswith(".tsv"):
            continue
        mod = p.rsplit("/", 1)[1][:-4]
        for line in data.decode("utf-8").split("\n"):
            if line and not line.startswith("#"):
                f = line.split("\t", 2)
                out[(mod, f[0], f[1])] = out.get((mod, f[0], f[1]), 0) + 1
    return out


def check(root, files):
    """--check: the number of differences, each printed. For every golden file, the corpus regenerated in memory, the
    file on disk and digests.txt must give one digest (drift of the models or the reference; a missing, edited or stale
    file); every other generated file must be byte-identical on disk; digests.txt must be exactly what --digests writes
    (the MPFR release in its comment aside: another release that gives these digests gives the same values); and
    tests/golden/ holds only what gen.py writes."""
    path = root / DIGESTS_REL
    if not path.is_file():
        print(f"gen --check: {DIGESTS_REL} is missing (run --digests after review)")
        return 1
    raw = path.read_bytes()
    want, release = read_digests(raw)
    bad = 0
    for p, data in sorted(files.items()):
        disk = root / p
        if p.startswith("tests/golden/"):
            mem = digest(data)
            if want.get(p) != mem:
                print(f"gen --check: {p}: the regenerated file's digest differs from {DIGESTS_REL} (the models or the "
                      f"reference changed: review, then --digests)")
                bad += 1
            if not disk.is_file():
                print(f"gen --check: {p} is missing, run --write")
                bad += 1
            elif digest(disk.read_bytes()) != mem:
                print(f"gen --check: {p} on disk is not what gen.py writes (edited or stale: run --write)")
                bad += 1
        elif not disk.is_file() or disk.read_bytes() != data:
            print(f"gen --check: {p} is not current (run --write)")
            bad += 1
    for p in sorted(set(want) - set(files)):
        print(f"gen --check: {DIGESTS_REL} lists {p}, which gen.py no longer writes")
        bad += 1
    if raw != digests_text(files, release):
        print(f"gen --check: {DIGESTS_REL} is not exactly what --digests writes")
        bad += 1
    elif release != MPFR:
        print(f"gen --check: note: {DIGESTS_REL} was written with MPFR {release}; this host has {MPFR}, and its "
              f"digests agree")
    golden_dir = root / "tests" / "golden"
    if golden_dir.is_dir():
        for p in sorted(golden_dir.rglob("*")):
            if p.is_dir() and p.name == "f64" and p.parent == golden_dir:
                continue                        # the f64 tier's directory (M12): its files are checked one by one
            rel = p.relative_to(root).as_posix()
            if rel not in files:
                print(f"gen --check: {rel} is not a file gen.py writes (bhava's reference is accurate: no .cr.tsv)")
                bad += 1
    return bad


def main(argv):
    if len(argv) != 3 or argv[1] not in ("--write", "--check", "--digests"):
        print(__doc__)
        return 2
    root = pathlib.Path(argv[2]).resolve()
    if not (root / "cyrius.cyml").is_file():
        print(f"gen: {root} is not bhava's repo root (no cyrius.cyml)", file=sys.stderr)
        return 2
    print(self_checks(root))
    files = outputs(root)
    rows = sum(row_counts(files).values())
    if argv[1] == "--write":
        changed = []
        for p, data in files.items():
            dst = root / p
            dst.parent.mkdir(parents=True, exist_ok=True)
            if not dst.is_file() or dst.read_bytes() != data:
                dst.write_bytes(data)
                changed.append(p)
        for p in changed:
            print(f"gen: wrote {p}")
        print(f"gen: {len(files)} files current, {len(changed)} rewritten ({rows} golden rows)")
        return 0
    if argv[1] == "--digests":
        (root / DIGESTS_REL).write_bytes(digests_text(files))
        print(f"gen: wrote {DIGESTS_REL} (MPFR {MPFR})")
        return 0
    bad = check(root, files)
    print(f"gen --check: {len(files)} files, {rows} golden rows, {bad} differences")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
