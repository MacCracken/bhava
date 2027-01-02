#!/usr/bin/env python3
"""Probe P6: what f32 costs bhava, measured on bhava 2.1.0's own formulas (port plan §3, §5 step 9; ADR 012).

    python3 -I -B scripts/p6_drift.py --self-test        # the contexts, the citations, known values, the mutants
    python3 -I -B scripts/p6_drift.py --check            # the quick cases against scripts/p6_drift.expected
    python3 -I -B scripts/p6_drift.py --check --all      # every case (by hand: milestone ends, pin and tool moves)
    python3 -I -B scripts/p6_drift.py --record           # every case, rewriting scripts/p6_drift.expected
    python3 -I -B scripts/p6_drift.py --report           # ADR 012's tables, rendered from scripts/p6_drift.expected

scripts/gates.sh runs `--self-test` and `--check`. `--check --all` and `--record` take minutes; `--record` follows a
reviewed change of this file, mpfr_ref.py, rustsrc.py or spec_facts.txt, and the record is never edited by hand.

**What it measures.** No module of either tier exists at M0, so P6 runs 2.1.0's formulas in a Python model, each
statement transcribed once, in 2.1.0's operation order (rustc fuses nothing), with its `file:line` in rust-old/src, and
runs that one transcription in four arithmetic contexts:
- **B32**, the f32 tier: every f32 operation rounded to binary32 (through binary64, which is innocuous for + − × ÷ √
  of binary32 operands, 53 >= 2·24 + 2), the f64 islands binary64, `as f32` a round-to-nearest narrow, and every
  transcendental correctly rounded at its operand's precision (MPFR through mpfr_ref.py: `expf`, the binary64 `pow`,
  `sin`, `cos`). It models the port's f32 tier (D1, ADR 010); 2.1.0's own glibc bits are class F (1), at M11.
- **B64**, the f64 tier: the same statements in binary64 throughout, `as f32` the identity.
- **X32** and **X64**, exact: MPFR at 256 bits over MPFR's widest exponent range, every cast the identity, each on its
  own tier's inputs. An f32 literal or a session's f32 value is the nearest binary32 of its text in X32 and the nearest
  binary64 in X64; an f64-island literal or input (a half-life, a period) is binary64 in both; integer times and
  calendar fields are exact; `f64::consts::TAU` is its binary64 value (rustsrc's core constant). A few rational-only
  cases run Q32, Q64 (Fraction, exact, on each tier's inputs) and Q0 (Fraction on the decimal texts themselves, the
  value a consumer or the spec writes).
Each tier is held to the exact value on its own inputs (B32 against X32, B64 against X64: arithmetic), the two exact
runs against each other (X32 against X64: the inputs' rounding), and the f32 tier against the f64 tier (B32 against
B64: port plan §3's metric). A discrete result that differs between two of them is a flip, attributed by the pair. The
error of X is at most about n·2^-256 after n operations.

**What it pins.** Each case prints a few lines (`P6-nn.mm[s] quick|all key=value …`): its parameters; each tier's
largest and final errors as binary64 bit tokens (`f:`; a binary32 value is `g:`); every flip's count and first frame
per pair; and a hash of every frame's values per context (each frame's words folded with P2's step,
scripts/probes/p2_midpoints.cyr: m = (h ^ w)·FNV-1a's prime, h = m ^ (m >> 32), from FNV-1a's offset basis; a binary32
value's word is its bits, a binary64's its bits, an exact value's the bits of its binary64 rounding, a label its
number). Where a case has no Track, its lines carry the binary contexts' values or hashes too (P6-01's f64 factor and
each tier's window hash, P6-02's f64 state, P6-05's per-tier plan hash, preference learning's valences), so the
library half (scripts/probes/p6_drift.cyr) can be held to B32 and B64 on every case. The lines depend only on values: they are the same on any host with a correct MPFR 4.x and IEEE binary64
Python floats (gen.py's digest argument). No host libm is read: the self-test refuses math's transcendentals and `**`
in the model.

**The sessions** (ADR 012's candidates, chosen here: a statement whose step can fall below half an ulp of its state, or
that rounds into a threshold test on an accumulated value):
- P6-01, apply_decay's factor (mood/types.rs:338): half-life × Δt in integer µs, each cell with the range over a
  window of Δt around it and the largest Δt whose narrowed factor is 0 ("lost": the decay is dropped while
  `last_updated` moves on, :346).
- P6-02, decay to the stall: one component at a constant Δt until the f32 state stops moving (X in closed form:
  m − b = (m0 − b)·2^(−k·Δt/h) exactly, since m′ − b = (m − b)·2^(−x) and the convex blend never reaches the clamps).
- P6-03, mood sessions: `stimulate_at` / `apply_decay` with six components and `classify` every frame.
- P6-04, `DampedResponse::step` sessions with seeded impulses; errors relative to the impulses' scale.
- P6-05, damping's sub-step plan (the branch at dt = h_max and the ceil) over a decimal grid and seeded ones.
- P6-06, the rhythms (ultradian, seasonal, the default biorhythm, `apply_rhythms` on a fresh copy), and the misuse
  rhythm.rs:296–303 warns of: `apply_rhythms` fed back into a persistent mood, its ticks to ±1 per tier.
- P6-07, circadian `alertness` and its three modifiers, the five chronotypes at UTC offsets on and past the clamp's
  bounds (circadian.rs:140).
- P6-08, energy (`EnergyState::tick`'s Banister fitness and fatigue and its levels); P6-09, stress (its load and
  levels); P6-10, flow's entry tick over build rates, and each threshold test of the modelled statements (preference's
  gain test excepted) with its value at its threshold; P6-11, relationship decay, growth pressure against its threshold,
  preference decay, its cut and its learning, belief conviction.
- P6-12, secureyeoman's `signal_tick` (crates/sy-core/src/ecosystem/personality.rs:160–201 at secureyeoman 34af1d83:
  decay, stress, energy from `exertion_from_mood`, circadian alertness, flow, classify) at irregular Δt, with
  `apply_sentiment_feedback`'s `stimulate` bursts 1 µs apart: the Python half of that consumer call shape (plan §6.2).
Not modelled: the monitor's token streams (text, M4), belief's world model and contagion (record structures, M7, M3),
compose_mood_prompt's text, and the `num_milliseconds` fallback of apply_decay (:330: an elapsed time past i64
microseconds, about 292,000 years). NaN and infinity paths are transcribed, but no session reaches them.

**The spec, through its facts.** Nothing here reads rust-old/ (D17): the transcriptions were written from the Rust text
by hand, and every literal, constant and transcendental they use is held, by the self-test, to rustsrc's recorded
facts (`float_literal_sites`, `const_items`, `float_method_sites`, `core_const_sites`; a clamp bound's sign to
`clamp_call_sites` and `clamp_or_calls`) with rustsrc's text access disabled, so P6 runs unchanged once rust-old/ is
gone. The facts record a literal's text, not its type or a unary minus outside a clamp: those show only where they
change a line a recomputed case prints. The operation order is held by review at M0; from M3 the class T
models gen.py gains for mood and damping, and the library half (scripts/probes/p6_drift.cyr on three targets), are its
second and third implementations (ADR 012, "What f32 costs").

`--self-test`: the B contexts' operations against mpfr_ref._round_exact on seeded binary32 and binary64 pairs; the
exact context's operations rounded to binary64 against mpfr_ref's and exact rationals; the decay closed form against
the exact steps; chrono's microseconds (rfc3339_ref) against the integer times; the citations (each cited line's
literals, each clamp bound's sign); the source scan; known values; the record's check on synthetic records; then each
of MUTANTS (this file with one fault planted) must change its own small session's lines.
scripts/gates.sh holds the counts to floors, as it holds P9's.

Python 3, the standard library and MPFR (libmpfr.so.6) through ctypes, as mpfr_ref.py binds it. Nothing here compiles
or runs Rust (ADR 008).
"""
import collections
import ctypes
import hashlib
import math
import pathlib
import re
import struct
import sys
import time
import types
from fractions import Fraction

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "oracle"))
import mpfr_ref  # noqa: E402
import rfc3339_ref as tm  # noqa: E402
import rustsrc as rs  # noqa: E402
from gen import SEED, Rng, as_int, int_to_float, rceil, rem_euclid  # noqa: E402

EXPECTED = HERE / "p6_drift.expected"
EXPECTED_REL = "scripts/p6_drift.expected"
SELF_TEST_MARK = "# ── the self-test ──"
SEED6 = SEED + 6                       # P6's draws: Rng(SEED6 + 1000·session + case)
M64 = (1 << 64) - 1
FNV_BASIS = 0xCBF29CE484222325         # FNV-1a's 64-bit offset basis and prime, P2's hash step
FNV_PRIME = 0x100000001B3
US = 1_000_000

# ── the model ──
# Everything from here to "end of the model" is the measurement: no host libm (the self-test's source scan).

# ── the binary contexts' rounding ──

_S32 = struct.Struct("<f")
_pk32, _up32 = _S32.pack, _S32.unpack


def r32(x):
    """x rounded to binary32, nearest even (a binary32 value as a Python float); past the binary32 range, ±inf."""
    try:
        return _up32(_pk32(x))[0]
    except OverflowError:
        return math.copysign(math.inf, x)


def tok32(x):
    return f"g:{mpfr_ref.f32_bits(x):08x}"


def tok64(x):
    return f"f:{mpfr_ref.bits(x):016x}"


def fold(h, w):
    """P2's hash step (scripts/probes/p2_midpoints.cyr, `_bhv_p2_scan`): FNV-1a's step over a 64-bit word, then an
    xorshift that carries the high bits down."""
    m = ((h ^ w) * FNV_PRIME) & M64
    return m ^ (m >> 32)


# ── the exact context's numbers: MPFR at 256 bits ──

PREC = 256
_LIB = ctypes.CDLL(mpfr_ref._m._name)           # mpfr_ref's library; its own handle, so no argtypes of mpfr_ref change
_V, _I, _LONG = ctypes.c_void_p, ctypes.c_int, ctypes.c_long


def _bind(name, args, res=_I):
    f = getattr(_LIB, "mpfr_" + name)
    f.argtypes, f.restype = args, res
    return f


_init2 = _bind("init2", [_V, _LONG], None)
_set_d = _bind("set_d", [_V, ctypes.c_double, _I])
_set_si = _bind("set_si", [_V, _LONG, _I])
_get_d = _bind("get_d", [_V, _I], ctypes.c_double)
_get_flt = _bind("get_flt", [_V, _I], ctypes.c_float)
_add, _sub, _mul, _div = (_bind(n, [_V, _V, _V, _I]) for n in ("add", "sub", "mul", "div"))
_pow, _fmod = (_bind(n, [_V, _V, _V, _I]) for n in ("pow", "fmod"))
_neg, _abs, _sqrt, _exp, _sin, _cos = (_bind(n, [_V, _V, _I]) for n in ("neg", "abs", "sqrt", "exp", "sin", "cos"))
_ceil = _bind("ceil", [_V, _V])
_cmp = _bind("cmp", [_V, _V])
_nan_p, _number_p = _bind("nan_p", [_V]), _bind("number_p", [_V])
_set_emin, _set_emax = _bind("set_emin", [_LONG]), _bind("set_emax", [_LONG])
_EMIN, _EMAX = _bind("get_emin_min", [], _LONG)(), _bind("get_emax_max", [], _LONG)()
_get_emin = _bind("get_emin", [], _LONG)
_MPFR_T = ctypes.c_byte * 32                    # mpfr_t on LP64, as mpfr_ref.py lays it out
_POOL = []
# MPFR's exponent range is global and mpfr_ref.py's calls leave binary64's: every call this file makes through
# mpfr_ref marks it, and the next exact operation widens it again (the self-test holds this).
_NARROWED = [True]


def _wide():
    _set_emin(_EMIN)
    _set_emax(_EMAX)
    _NARROWED[0] = False


def _mp(fn, *args):
    """An mpfr_ref call from this file: its result, the exponent range marked as binary64's again."""
    r = fn(*args)
    _NARROWED[0] = True
    return r


class HP:
    """One MPFR number at PREC bits, its storage taken from and given back to a pool (no free in the hot paths)."""
    __slots__ = ("b", "a")

    def __init__(self):
        if _POOL:
            self.b, self.a = _POOL.pop()
        else:
            self.b = _MPFR_T()
            self.a = ctypes.addressof(self.b)
            _init2(self.a, PREC)

    def __del__(self):
        _POOL.append((self.b, self.a))


def hp_of(x):
    """An exact number holding the binary64 value x."""
    r = HP()
    _set_d(r.a, x, 0)
    return r


def hp_int(n):
    r = HP()
    _set_si(r.a, n, 0)
    return r


# ── the contexts ──

def mix_once(x, y, t, width):
    """`x + (y − x)·t` of finite values, t in [0, 1], rounded once (ADR 016): in whole numbers, whose quotient Python
    rounds to the nearest binary64, and for binary32 that quotient made odd where it is not exact, then narrowed."""
    (xn, xd), (yn, yd), (tn, td) = x.as_integer_ratio(), y.as_integer_ratio(), t.as_integer_ratio()
    n, d = xn * yd * td + (yn * xd - xn * yd) * tn, xd * yd * td
    if n == 0:
        return x + (y - x) * t if x == 0 else 0.0
    q = n / d
    if width == 64:
        return q
    qn, qd = q.as_integer_ratio()
    if qn * d != n * qd and not mpfr_ref.bits(q) & 1:
        q = math.nextafter(q, math.inf if qn * d < n * qd else -math.inf)
    return r32(q)


class B32:
    """The f32 tier: f32 operations rounded to binary32, the f64 islands binary64, transcendentals correctly rounded
    (mpfr_ref) and memoized on their arguments."""
    name, width, exact = "B32", 32, False

    def __init__(self):
        self._fmt = mpfr_ref._F32
        self._memo = {}
        self.k = Lits(self)

    # f32 operations (the tier's precision)
    def add(self, a, b): return r32(a + b)
    def sub(self, a, b): return r32(a - b)
    def mul(self, a, b): return r32(a * b)
    def div(self, a, b): return r32(a / b)
    def sqrt(self, a): return r32(math.sqrt(a)) if a >= 0 else math.nan
    def mix(self, x, y, t): return mix_once(x, y, t, 32)   # `x + (y − x)·t`, rounded once (ADR 016)

    def exp(self, a):
        k = ("exp", a)
        if k not in self._memo:
            self._memo[k] = _mp(mpfr_ref.expf, a)
        return self._memo[k]

    def narrow(self, d): return r32(d)                 # `as f32`
    def i2f(self, n): return int_to_float(n, 32)        # `n as f32`
    def word(self, a): return mpfr_ref.f32_bits(a)
    def tok(self, a): return tok32(a)
    def rin(self, v): return r32(v)                     # a session's binary64 draw as this tier's input

    # shared by both binary tiers: the f64 islands, comparisons, exact operations
    def neg(self, a): return -a
    def abs(self, a): return abs(a)
    def dadd(self, a, b): return a + b
    def dsub(self, a, b): return a - b
    def dmul(self, a, b): return a * b
    def ddiv(self, a, b): return a / b
    def dneg(self, a): return -a

    def dpow(self, a, b):
        k = ("pow", a, b)
        if k not in self._memo:
            self._memo[k] = _mp(mpfr_ref.pow, a, b)
        return self._memo[k]

    def dsin(self, a): return _mp(mpfr_ref.sin, a)
    def dcos(self, a): return _mp(mpfr_ref.cos, a)
    def drem(self, a, b): return rem_euclid(a, b)      # `rem_euclid` (core's, gen.py's model)
    def widen(self, a): return a                        # `as f64`: exact
    def i2d(self, n): return int_to_float(n, 64)        # `n as f64`
    def lt(self, a, b): return a < b
    def le(self, a, b): return a <= b
    def gt(self, a, b): return a > b
    def ge(self, a, b): return a >= b
    def isnan(self, a): return a != a
    def isfinite(self, a): return not (a != a or a in (math.inf, -math.inf))
    def same(self, a, b): return a == b
    def ceil(self, a): return rceil(a)
    def as_u32(self, a): return as_int(a, 0, 0xFFFFFFFF)
    def f64(self, a): return a

    def lit(self, text, width):
        """A literal's value: an f32 literal (width 32) the nearest binary32 of its text in this tier, an f64-island
        literal binary64."""
        return _mp(mpfr_ref.from_decimal, text, self._fmt if width == 32 else mpfr_ref._F64)

    def inp(self, v):
        """A session's f32 input: a decimal text or a Fraction rounded to this tier's format, a binary64 draw too."""
        if isinstance(v, str):
            return _mp(mpfr_ref.from_decimal, v, self._fmt)
        if isinstance(v, Fraction):
            return mpfr_ref._round_exact(v, self._fmt)
        return self.rin(v)

    def dinp(self, v):
        """A session's f64-island input (a half-life, a period): binary64."""
        if isinstance(v, str):
            return _mp(mpfr_ref.from_decimal, v, mpfr_ref._F64)
        if isinstance(v, Fraction):
            return mpfr_ref._round_exact(v, mpfr_ref._F64)
        return float(v)


class B64(B32):
    """The f64 tier: every operation binary64, `as f32` the identity."""
    name, width = "B64", 64

    def __init__(self):
        self._fmt = mpfr_ref._F64
        self._memo = {}
        self.k = Lits(self)

    def add(self, a, b): return a + b
    def sub(self, a, b): return a - b
    def mul(self, a, b): return a * b
    def div(self, a, b): return a / b
    def sqrt(self, a): return math.sqrt(a) if a >= 0 else math.nan
    def mix(self, x, y, t): return mix_once(x, y, t, 64)

    def exp(self, a):
        k = ("exp", a)
        if k not in self._memo:
            self._memo[k] = _mp(mpfr_ref.exp, a)
        return self._memo[k]

    def narrow(self, d): return d
    def i2f(self, n): return int_to_float(n, 64)
    def word(self, a): return mpfr_ref.bits(a)
    def tok(self, a): return tok64(a)
    def rin(self, v): return float(v)


class X:
    """Exact (MPFR at PREC bits, MPFR's widest exponent range) on one tier's inputs: X32's f32 inputs and literals are
    binary32, X64's binary64; every cast is the identity."""
    exact = True

    def __init__(self, width):
        self.width = width
        self.name = f"X{width}"
        self._fmt = mpfr_ref._F32 if width == 32 else mpfr_ref._F64
        self.k = Lits(self)

    def _op2(self, f, a, b):
        if _NARROWED[0]:
            _wide()
        r = HP()
        f(r.a, a.a, b.a, 0)
        return r

    def _op1(self, f, a):
        if _NARROWED[0]:
            _wide()
        r = HP()
        f(r.a, a.a, 0)
        return r

    def add(self, a, b): return self._op2(_add, a, b)
    def sub(self, a, b): return self._op2(_sub, a, b)
    def mul(self, a, b): return self._op2(_mul, a, b)
    def div(self, a, b): return self._op2(_div, a, b)
    def neg(self, a): return self._op1(_neg, a)
    def abs(self, a): return self._op1(_abs, a)
    def sqrt(self, a): return self._op1(_sqrt, a)
    def mix(self, x, y, t): return self.add(x, self.mul(self.sub(y, x), t))
    def exp(self, a): return self._op1(_exp, a)
    dadd, dsub, dmul, ddiv, dneg = add, sub, mul, div, neg
    def dpow(self, a, b): return self._op2(_pow, a, b)
    def dsin(self, a): return self._op1(_sin, a)
    def dcos(self, a): return self._op1(_cos, a)

    def drem(self, a, b):
        r = self._op2(_fmod, a, b)
        return self.add(r, self.abs(b)) if _cmp(r.a, _ZERO.a) < 0 else r

    def narrow(self, d): return d
    def widen(self, a): return a
    def i2f(self, n): return hp_int(n)
    def i2d(self, n): return hp_int(n)
    def lt(self, a, b): return _cmp(a.a, b.a) < 0
    def le(self, a, b): return _cmp(a.a, b.a) <= 0
    def gt(self, a, b): return _cmp(a.a, b.a) > 0
    def ge(self, a, b): return _cmp(a.a, b.a) >= 0
    def isnan(self, a): return _nan_p(a.a) != 0
    def isfinite(self, a): return _number_p(a.a) != 0
    def same(self, a, b): return _cmp(a.a, b.a) == 0

    def ceil(self, a):
        r = HP()
        _ceil(r.a, a.a)
        return r

    def as_u32(self, a): return as_int(_get_d(a.a, 0), 0, 0xFFFFFFFF)
    def f64(self, a): return _get_d(a.a, 0)
    def f32(self, a): return _get_flt(a.a, 0)          # correctly rounded to binary32 (mpfr_get_flt)
    def word(self, a): return mpfr_ref.bits(_get_d(a.a, 0))
    def tok(self, a): return tok64(_get_d(a.a, 0))
    def rin(self, v): return r32(v) if self.width == 32 else float(v)
    def lit(self, text, width): return hp_of(B32.lit(self, text, width))
    def inp(self, v): return hp_of(B32.inp(self, v))
    def dinp(self, v): return hp_of(B32.dinp(self, v))

    def err(self, b, x):
        """b − x rounded to binary64: a binary value's error against this exact one."""
        if _NARROWED[0]:
            _wide()
        r = HP()
        _set_d(r.a, b, 0)
        _sub(r.a, r.a, x.a, 0)
        return _get_d(r.a, 0)

    def err2(self, x, y):
        return _get_d(self.sub(x, y).a, 0)


_ZERO = hp_of(0.0)


class Q:
    """Exact rationals (Fraction) for the rational-only statements: Q32 and Q64 on each tier's inputs, Q0 on the decimal
    texts themselves (a literal, an input: the value its text writes)."""
    exact = True

    def __init__(self, width):
        self.width = width
        self.name = f"Q{width}"
        self._fmt = {32: mpfr_ref._F32, 64: mpfr_ref._F64, 0: None}[width]
        self.k = Lits(self)

    def add(self, a, b): return a + b
    def sub(self, a, b): return a - b
    def mul(self, a, b): return a * b
    def div(self, a, b): return a / b
    def neg(self, a): return -a
    def abs(self, a): return abs(a)
    dadd, dsub, dmul, ddiv, dneg = add, sub, mul, div, neg

    def _no(self, *a):
        raise ValueError(f"{self.name}: a transcendental in a rational-only case")
    sqrt = exp = dpow = dsin = dcos = drem = _no

    def narrow(self, d): return d
    def widen(self, a): return a
    def i2f(self, n): return Fraction(n)
    def i2d(self, n): return Fraction(n)
    def lt(self, a, b): return a < b
    def le(self, a, b): return a <= b
    def gt(self, a, b): return a > b
    def ge(self, a, b): return a >= b
    def isnan(self, a): return False
    def isfinite(self, a): return True
    def same(self, a, b): return a == b
    def ceil(self, a): return Fraction(math.ceil(a))
    def as_u32(self, a): return max(0, min(0xFFFFFFFF, int(a)))
    def f64(self, a): return float(a)
    def word(self, a): return mpfr_ref.bits(float(a))
    def tok(self, a): return tok64(float(a))
    def rin(self, v): return Fraction(r32(v)) if self.width == 32 else Fraction(v)

    def lit(self, text, width):
        if self.width == 0:
            return Fraction(text)
        return Fraction(B32.lit(self, text, width))

    def inp(self, v):
        if self.width == 0:
            return Fraction(v)
        return Fraction(B32.inp(self, v))

    def dinp(self, v):
        if self.width == 0:
            return Fraction(v)
        return Fraction(B32.dinp(self, v))

    def err(self, b, x): return float(Fraction(b) - x)
    def err2(self, x, y): return float(x - y)


def contexts():
    """The four contexts every stateful case runs: B32, B64, X32, X64."""
    return [B32(), B64(), X(32), X(64)]


# ── the spec's literals, constants and transcendentals, each cited (held to rustsrc's facts by the self-test) ──

# (name, module, line, the literal as the spec writes it, 32 for an f32 literal or 64 for an f64-island one, negated:
# a literal under a unary minus, which is exact).
LITS = (
    ("MV_LO", "mood/types", 129, "1.0", 32, True), ("MV_HI", "mood/types", 129, "1.0", 32, False),
    ("BL_NAN", "mood/types", 232, "0.0", 32, False), ("BL_LO", "mood/types", 232, "0.0", 32, False),
    ("BL_HI", "mood/types", 232, "1.0", 32, False),
    ("HL_DEFAULT", "mood/types", 288, "300.0", 64, False),
    ("US_PER_S", "mood/types", 331, "1_000_000.0", 64, False),
    ("EL_ZERO", "mood/types", 333, "0.0", 64, False), ("HL_ZERO", "mood/types", 333, "0.0", 64, False),
    ("DF_ONE", "mood/types", 338, "1.0", 32, False), ("DF_TWO", "mood/types", 338, "2.0f64", 64, False),
    ("CL_CALM", "mood/types", 387, "0.15", 32, False), ("CL_ZERO", "mood/types", 391, "0.0", 32, False),
    ("CL_EUPH", "mood/types", 392, "0.6", 32, False),
    ("NV_JOY", "mood/types", 97, "0.0", 32, False), ("NV_ARO", "mood/types", 98, "0.0", 32, False),
    ("NV_DOM", "mood/types", 99, "0.0", 32, False), ("NV_TRU", "mood/types", 100, "0.0", 32, False),
    ("NV_INT", "mood/types", 101, "0.0", 32, False), ("NV_FRU", "mood/types", 102, "0.0", 32, False),
    ("N01_ONE", "types", 48, "1.0", 32, False),
    ("N01_LO", "types", 57, "0.0", 32, False), ("N01_HI", "types", 57, "1.0", 32, False),
    ("N01_NAN", "types", 59, "0.0", 32, False),
    ("B11_LO", "types", 138, "1.0", 32, True), ("B11_HI", "types", 138, "1.0", 32, False),
    ("B11_NAN", "types", 140, "0.0", 32, False), ("B11_ZERO", "types", 126, "0.0", 32, False),
    ("DP_X0", "mood/damping", 30, "0.0", 32, False), ("DP_V0", "mood/damping", 31, "0.0", 32, False),
    ("DN_Z", "mood/damping", 32, "0.01", 32, False), ("DN_O", "mood/damping", 33, "0.01", 32, False),
    ("DS_ZERO", "mood/damping", 53, "0.0", 32, False),
    ("DZ_LO", "mood/damping", 56, "0.01", 32, False), ("DZ_HI", "mood/damping", 56, "100.0", 32, False),
    ("DZ_NAN", "mood/damping", 56, "1.0", 32, False),
    ("DO_LO", "mood/damping", 57, "0.01", 32, False), ("DO_HI", "mood/damping", 57, "1000.0", 32, False),
    ("DO_NAN", "mood/damping", 57, "1.0", 32, False),
    ("DH_HALF", "mood/damping", 58, "0.5", 32, False), ("DH_ONE", "mood/damping", 58, "1.0", 32, False),
    ("DA_TWO1", "mood/damping", 61, "2.0", 32, True), ("DC_ONE", "mood/damping", 66, "1.0", 32, False),
    ("DA_TWO2", "mood/damping", 69, "2.0", 32, True),
    ("EN_FIT0", "energy", 47, "0.0", 32, False), ("EN_FAT0", "energy", 48, "0.0", 32, False),
    ("EN_REC", "energy", 49, "0.03", 32, False), ("EN_DRAIN", "energy", 50, "0.02", 32, False),
    ("EN_FTAU", "energy", 51, "60.0", 32, False), ("EN_TTAU", "energy", 52, "15.0", 32, False),
    ("EN_FGAIN", "energy", 53, "0.01", 32, False), ("EN_TGAIN", "energy", 54, "0.03", 32, False),
    ("EN_XLO", "energy", 77, "0.0", 32, False), ("EN_XHI", "energy", 77, "1.0", 32, False),
    ("EN_XNAN", "energy", 79, "0.0", 32, False),
    ("EN_FRESET", "energy", 82, "0.0", 32, False), ("EN_TRESET", "energy", 85, "0.0", 32, False),
    ("EN_FTAU0", "energy", 91, "0.0", 32, False), ("EN_FM1", "energy", 93, "1.0", 32, True),
    ("EN_TTAU0", "energy", 95, "0.0", 32, False), ("EN_TM1", "energy", 97, "1.0", 32, True),
    ("EN_DR", "energy", 102, "0.1", 32, False), ("EN_R1", "energy", 105, "1.0", 32, False),
    ("EN_C0F", "energy", 111, "0.0", 32, False), ("EN_C5F", "energy", 111, "5.0", 32, False),
    ("EN_CNF", "energy", 111, "0.0", 32, False),
    ("EN_C0T", "energy", 112, "0.0", 32, False), ("EN_C5T", "energy", 112, "5.0", 32, False),
    ("EN_CNT", "energy", 112, "0.0", 32, False),
    ("EN_FULL", "energy", 132, "0.9", 32, False), ("EN_HIGH", "energy", 133, "0.6", 32, False),
    ("EN_MOD", "energy", 134, "0.3", 32, False), ("EN_LOW", "energy", 135, "0.1", 32, False),
    ("EX_LO", "energy", 224, "0.0", 32, False), ("EX_HI", "energy", 224, "1.0", 32, False),
    ("ST_REC", "stress", 32, "0.02", 32, False), ("ST_ACC", "stress", 33, "0.05", 32, False),
    ("ST_FAT", "stress", 34, "0.6", 32, False), ("ST_BURN", "stress", 35, "0.9", 32, False),
    ("ST_A0", "stress", 53, "0.0", 32, False), ("ST_AW", "stress", 53, "0.4", 32, False),
    ("ST_F0", "stress", 54, "0.0", 32, False), ("ST_FW", "stress", 54, "0.4", 32, False),
    ("ST_J0", "stress", 55, "0.0", 32, False), ("ST_JW", "stress", 55, "0.2", 32, False),
    ("ST_LO", "stress", 56, "0.0", 32, False), ("ST_HI", "stress", 56, "1.0", 32, False),
    ("ST_T1", "stress", 59, "0.3", 32, False), ("ST_T2", "stress", 61, "0.3", 32, False),
    ("ST_R1", "stress", 64, "1.0", 32, False), ("ST_ELEV", "stress", 89, "0.3", 32, False),
    ("FL_ACC0", "flow", 87, "0.0", 32, False), ("FL_INT", "flow", 89, "0.4", 32, False),
    ("FL_FRU", "flow", 90, "0.3", 32, False), ("FL_AFL", "flow", 91, "0.1", 32, False),
    ("FL_ACE", "flow", 92, "0.7", 32, False), ("FL_DOM", "flow", 93, "0.1", 32, False),
    ("FL_EN", "flow", 94, "0.3", 32, False), ("FL_AL", "flow", 95, "0.3", 32, False),
    ("FL_BR", "flow", 96, "0.05", 32, False), ("FL_ENTRY", "flow", 97, "1.0", 32, False),
    ("FL_POS0", "flow", 118, "0.0", 32, False),
    ("FT_AFLO", "flow", 134, "1.0", 32, True), ("FT_AFHI", "flow", 134, "1.0", 32, False),
    ("FT_ACLO", "flow", 135, "1.0", 32, True), ("FT_ACHI", "flow", 135, "1.0", 32, False),
    ("FT_INLO", "flow", 137, "1.0", 32, True), ("FT_INHI", "flow", 137, "1.0", 32, False),
    ("FT_FRLO", "flow", 138, "1.0", 32, True), ("FT_FRHI", "flow", 138, "1.0", 32, False),
    ("FT_DOLO", "flow", 141, "1.0", 32, True), ("FT_DOHI", "flow", 141, "1.0", 32, False),
    ("FT_ENLO", "flow", 142, "0.0", 32, False), ("FT_ENHI", "flow", 142, "1.0", 32, False),
    ("FT_ALLO", "flow", 143, "0.0", 32, False), ("FT_ALHI", "flow", 143, "1.0", 32, False),
    ("FL_BRDEF", "flow", 151, "0.05", 32, False), ("FL_ENTRYDEF", "flow", 161, "1.0", 32, False),
    ("FL_ACCRESET", "flow", 198, "0.0", 32, False), ("FL_ACCBREAK", "flow", 217, "0.0", 32, False),
    ("FL_ACCDISR", "flow", 227, "0.0", 32, False),
    ("CI_EARLY", "circadian", 63, "2.0", 32, True), ("CI_MORN", "circadian", 64, "1.0", 32, True),
    ("CI_NEUT", "circadian", 65, "0.0", 32, False), ("CI_EVEN", "circadian", 66, "1.0", 32, False),
    ("CI_NIGHT", "circadian", 67, "2.0", 32, False),
    ("CI_PA", "circadian", 105, "0.3", 32, False), ("CI_SA", "circadian", 106, "0.1", 32, False),
    ("CI_OFF0", "circadian", 107, "0.0", 32, False),
    ("CI_60", "circadian", 138, "60.0", 64, False), ("CI_3600", "circadian", 138, "3600.0", 64, False),
    ("CI_OLO", "circadian", 140, "14.0", 32, True), ("CI_OHI", "circadian", 140, "14.0", 32, False),
    ("CI_ONAN", "circadian", 142, "0.0", 32, False), ("CI_24", "circadian", 145, "24.0", 64, False),
    ("CI_P10", "circadian", 162, "10.0", 64, False), ("CI_P24", "circadian", 162, "24.0", 64, False),
    ("CI_S14", "circadian", 165, "14.0", 64, False), ("CI_S12", "circadian", 165, "12.0", 64, False),
    ("CI_R05", "circadian", 167, "0.5", 32, False), ("CI_C0", "circadian", 168, "0.0", 32, False),
    ("CI_C1", "circadian", 168, "1.0", 32, False), ("CI_CN", "circadian", 168, "0.5", 32, False),
    ("CI_DEV", "circadian", 179, "0.5", 32, False), ("CI_MJ", "circadian", 182, "0.1", 32, False),
    ("CI_MI", "circadian", 183, "0.15", 32, False), ("CI_MA", "circadian", 184, "0.1", 32, False),
    ("CI_DR0", "circadian", 197, "0.7", 32, False), ("CI_DR1", "circadian", 197, "0.6", 32, False),
    ("CI_ER0", "circadian", 209, "0.6", 32, False), ("CI_ER1", "circadian", 209, "0.8", 32, False),
    ("RH_EP0", "rhythm", 26, "0.0", 64, False),
    ("RH_UP", "rhythm", 53, "5400.0", 64, False), ("RH_UA", "rhythm", 54, "0.15", 32, False),
    ("RH_UO", "rhythm", 55, "0.0", 64, False), ("RH_UAR", "rhythm", 100, "0.6", 32, False),
    ("RH_SY", "rhythm", 127, "365.25", 64, False), ("RH_SP", "rhythm", 128, "172.0", 64, False),
    ("RH_SS", "rhythm", 129, "0.3", 32, False),
    ("RH_SC0", "rhythm", 170, "0.0", 32, False), ("RH_SC1", "rhythm", 170, "1.0", 32, False),
    ("RH_SCN", "rhythm", 170, "0.0", 32, False), ("RH_SW", "rhythm", 171, "0.2", 32, False),
    ("RH_SI", "rhythm", 175, "0.5", 32, False), ("RH_MS", "rhythm", 232, "1000.0", 64, False),
    ("RH_B23", "rhythm", 271, "23.0", 64, False), ("RH_BH1", "rhythm", 271, "3600.0", 64, False),
    ("RH_BA1", "rhythm", 272, "0.1", 32, False),
    ("RH_B28", "rhythm", 276, "28.0", 64, False), ("RH_BH2", "rhythm", 276, "3600.0", 64, False),
    ("RH_BA2", "rhythm", 277, "0.1", 32, False),
    ("RH_B33", "rhythm", 281, "33.0", 64, False), ("RH_BH3", "rhythm", 281, "3600.0", 64, False),
    ("RH_BA3", "rhythm", 282, "0.1", 32, False),
    ("RE_AFF0", "relationship", 66, "0.0", 32, False), ("RE_TRUST0", "relationship", 67, "0.5", 32, False),
    ("RE_RATE", "relationship", 69, "0.01", 32, False),
    ("RE_C0", "relationship", 92, "0.0", 32, False), ("RE_C1", "relationship", 92, "1.0", 32, False),
    ("RE_CN", "relationship", 92, "0.0", 32, False), ("RE_Z", "relationship", 93, "0.0", 32, False),
    ("RE_A0", "relationship", 96, "0.0", 32, False), ("RE_T5", "relationship", 97, "0.5", 32, False),
    ("GR_P0", "growth", 39, "0.0", 32, False), ("GR_TH", "growth", 40, "3.0", 32, False),
    ("GR_DR", "growth", 41, "0.05", 32, False),
    ("GR_K1", "growth", 138, "1.0", 32, False), ("GR_C0", "growth", 138, "0.0", 32, False),
    ("GR_C1", "growth", 138, "1.0", 32, False), ("GR_CN", "growth", 138, "0.0", 32, False),
    ("GR_PZ", "growth", 157, "0.0", 32, False),
    ("PR_A1", "preference", 40, "1.0", 32, False), ("PR_A2", "preference", 40, "1.0", 32, False),
    ("PR_O0", "preference", 49, "0.0", 32, False), ("PR_G0", "preference", 54, "0.0", 32, False),
    ("PR_V1", "preference", 56, "1.0", 32, False),
    ("PR_POS", "preference", 76, "1.0", 32, False), ("PR_NEG", "preference", 77, "1.0", 32, False),
    ("PR_R0", "preference", 223, "0.0", 32, False), ("PR_R1", "preference", 223, "1.0", 32, False),
    ("PR_RN", "preference", 223, "0.0", 32, False), ("PR_D1", "preference", 225, "1.0", 32, False),
    ("PR_CUT", "preference", 228, "0.01", 32, False),
    ("BE_1", "belief", 158, "1.0", 32, False), ("BE_C0", "belief", 158, "0.0", 32, False),
    ("BE_C1", "belief", 158, "1.0", 32, False),
)
# (name, module, line, Rust type, initializer text): const items, held to rustsrc.const_items. The f32 and f64 ones join
# each context's literals; the integer one is MAX_SUBSTEPS.
CONSTS = (
    ("MAX_SUBSTEPS", "mood/damping", 6, "u32", "1024"),
    ("MIN_PERIOD", "rhythm", 21, "f64", "1.0"),
    ("MIN_THRESHOLD", "growth", 18, "f32", "0.1"),
    ("REINFORCE_DELTA", "belief", 65, "f32", "0.1"),
    ("CHALLENGE_FACTOR", "belief", 68, "f32", "0.85"),
    ("CONVICTION_FLOOR", "belief", 71, "f32", "0.05"),
    ("INITIAL_CONVICTION", "belief", 74, "f32", "0.1"),
)
MAX_SUBSTEPS = 1024
# The transcendentals and exact methods the transcriptions call, each a rustsrc.float_method_sites row: (method,
# module, line, the context operation that models it). The self-test holds the rows to the facts and the operations'
# call counts in the model to the rows.
METHODS = (
    ("sqrt", "mood/types", 179, "sqrt"), ("powf", "mood/types", 338, "dpow"), ("ceil", "mood/damping", 66, "ceil"),
    ("exp", "energy", 93, "exp"), ("exp", "energy", 97, "exp"), ("sqrt", "energy", 223, "sqrt"),
    ("rem_euclid", "circadian", 145, "drem"), ("cos", "circadian", 162, "dcos"), ("cos", "circadian", 165, "dcos"),
    ("sin", "rhythm", 92, "dsin"), ("cos", "rhythm", 168, "dcos"), ("sin", "rhythm", 240, "dsin"),
)
# Methods 2.1.0 calls in these modules that no session models: `performance`'s exp (energy.rs:124, no state) and
# `deviation`'s sqrt (mood/types.rs:376, read by no session).
METHODS_NOT_MODELLED = (("exp", "energy", 124), ("sqrt", "mood/types", 376))


def _tau():
    """`std::f64::consts::TAU` at its binary64 value (rustsrc's core constant, Rust core's decimal text)."""
    for c in rs.core_constants():
        if c["rust"] == "f64::consts::TAU":
            return c["value"][64]
    raise ValueError("rustsrc has no f64::consts::TAU")


TAU = _tau()


def lit_text(raw):
    """A literal's decimal text: its separators and suffix removed (rustsrc's rule)."""
    t = re.sub(r"_*f(32|64)$", "", raw).replace("_", "")
    return t if re.search(r"[.eE]", t) else t + ".0"


class Lits:
    """One context's literals and float constants, by name (LITS, CONSTS, TAU)."""

    def __init__(self, c):
        for name, _m, _l, raw, width, neg in LITS:
            v = c.lit(lit_text(raw), width)
            setattr(self, name, c.neg(v) if neg else v)
        for name, _m, _l, ty, src in CONSTS:
            if ty in ("f32", "f64"):
                setattr(self, name, c.lit(lit_text(src), 32 if ty == "f32" else 64))
        self.TAU = c.dinp(TAU)


# ── helpers 2.1.0 calls (core's and types.rs's) ──

def clamp(c, x, lo, hi):
    """`x.clamp(lo, hi)` (core: two comparisons, in that order)."""
    if c.lt(x, lo):
        x = lo
    if c.gt(x, hi):
        x = hi
    return x


def clamp_or(c, x, lo, hi, d):
    """`clamp_or` (types.rs:277–283): a NaN x gives d."""
    return d if c.isnan(x) else clamp(c, x, lo, hi)


def rmin(c, a, b):
    """`a.min(b)` (gen.rmin's rule: a NaN b gives a, equal values give b)."""
    if c.isnan(b):
        return a
    return a if c.lt(a, b) else b


def rmax(c, a, b):
    """`a.max(b)` (gen.rmax's rule)."""
    if c.isnan(b):
        return a
    return a if c.gt(a, b) else b


def norm01(c, v):
    """`Normalized01::new` (types.rs:55–61)."""
    return clamp(c, v, c.k.N01_LO, c.k.N01_HI) if c.isfinite(v) else c.k.N01_NAN


def bal11(c, v):
    """`Balanced11::new` (types.rs:136–143)."""
    return clamp(c, v, c.k.B11_LO, c.k.B11_HI) if c.isfinite(v) else c.k.B11_NAN


# ── mood/types.rs: MoodVector and EmotionalState ──

JOY, AROUSAL, DOMINANCE, TRUST, INTEREST, FRUSTRATION = range(6)          # Emotion::ALL's order (:26–33)
MOOD_STATES = ("Calm", "Euphoric", "Content", "Melancholy", "Agitated", "Assertive", "Overwhelmed", "Trusting",
               "Guarded", "Curious", "Disengaged", "Frustrated")
CALM, EUPHORIC, CONTENT, MELANCHOLY, AGITATED, ASSERTIVE, OVERWHELMED, TRUSTING, GUARDED, CURIOUS, DISENGAGED, \
    FRUSTRATED = range(12)
_CLASSIFY = {(JOY, True): CONTENT, (JOY, False): MELANCHOLY, (AROUSAL, True): AGITATED, (AROUSAL, False): CALM,
             (DOMINANCE, True): ASSERTIVE, (DOMINANCE, False): OVERWHELMED, (TRUST, True): TRUSTING,
             (TRUST, False): GUARDED, (INTEREST, True): CURIOUS, (INTEREST, False): DISENGAGED,
             (FRUSTRATION, True): FRUSTRATED, (FRUSTRATION, False): CONTENT}       # :393–404


def mv_neutral(c):
    """`MoodVector::neutral` (:95–103)."""
    k = c.k
    return [k.NV_JOY, k.NV_ARO, k.NV_DOM, k.NV_TRU, k.NV_INT, k.NV_FRU]


def mv_set(c, m, e, v):
    """`MoodVector::set` (:125–137): a NaN value is refused; the value clamped to [−1, 1] (:129)."""
    if c.isnan(v):
        return
    m[e] = clamp(c, v, c.k.MV_LO, c.k.MV_HI)


def mv_nudge(c, m, e, d):
    """`MoodVector::nudge` (:142–144)."""
    mv_set(c, m, e, c.add(m[e], d))


def mv_intensity(c, m):
    """`magnitude` (:178–180): `self.dot(self).sqrt()`, the dot product's terms summed left to right (:165–172)."""
    s = c.mul(m[0], m[0])
    for e in range(1, len(m)):
        s = c.add(s, c.mul(m[e], m[e]))
    return c.sqrt(s)


def mv_dominant(c, m):
    """`dominant_emotion` (:198–206): the first largest |value|."""
    best, bv = JOY, c.abs(m[JOY])
    for e in range(1, len(m)):
        v = c.abs(m[e])
        if c.gt(v, bv):
            best, bv = e, v
    return best


def mv_blend(c, m, o, t):
    """`MoodVector::blend` (:231–241): `self + (other − self)·t`, t clamped to [0, 1] (:232), rounded once (ADR 016)."""
    t = c.k.BL_NAN if c.isnan(t) else clamp(c, t, c.k.BL_LO, c.k.BL_HI)
    return [c.mix(m[e], o[e], t) for e in range(len(m))]


class Mood:
    """An `EmotionalState` (:270–281): the mood, the baseline, the half-life (f64) and `last_updated` in integer µs. No
    session registers an active cause, so `is_cause_active` is false throughout (:342)."""
    __slots__ = ("m", "base", "h", "last")

    def __init__(self, m, base, h, last):
        self.m, self.base, self.h, self.last = m, base, h, last


def mood_new(c, now):
    """`EmotionalState::new` (:283–291) at `now`: neutral mood and baseline, the 300 s half-life (:288)."""
    return Mood(mv_neutral(c), mv_neutral(c), c.k.HL_DEFAULT, now)


def decay_factor(c, s, now):
    """`apply_decay`'s elapsed time and factor (:328–338), or None where :333 returns. The elapsed time is chrono's
    `num_microseconds` of `now − last_updated`: the integer µs (the self-test holds it to rfc3339_ref's TimeDelta)."""
    elapsed = c.ddiv(c.i2d(now - s.last), c.k.US_PER_S)                                      # :331
    if c.le(elapsed, c.k.EL_ZERO) or c.isnan(s.h) or c.le(s.h, c.k.HL_ZERO):                 # :333
        return None
    return c.sub(c.k.DF_ONE, c.narrow(c.dpow(c.k.DF_TWO, c.ddiv(c.dneg(elapsed), s.h))))    # :338


def apply_decay(c, s, now):
    """`EmotionalState::apply_decay` (:327–347)."""
    factor = decay_factor(c, s, now)
    if factor is None:
        return
    blended = mv_blend(c, s.m, s.base, factor)                                               # :340
    for e in range(len(s.m)):                                                                # :341–345
        mv_set(c, s.m, e, blended[e])
    s.last = now                                                                             # :346


def stimulate_at(c, s, e, intensity, now):
    """`EmotionalState::stimulate_at` (:362–365)."""
    apply_decay(c, s, now)
    mv_nudge(c, s.m, e, intensity)


def classify(c, m):
    """`EmotionalState::classify` (:382–406)."""
    intensity = mv_intensity(c, m)
    dominant = mv_dominant(c, m)
    dom_val = m[dominant]
    if c.lt(intensity, c.k.CL_CALM):                                                         # :387
        return CALM
    pos = c.gt(dom_val, c.k.CL_ZERO)                                                         # :391
    if dominant == JOY and pos and c.gt(dom_val, c.k.CL_EUPH):                               # :392
        return EUPHORIC
    return _CLASSIFY[(dominant, pos)]


# ── mood/damping.rs: DampedResponse ──

class Damp:
    __slots__ = ("x", "v", "zeta", "omega")

    def __init__(self, x, v, zeta, omega):
        self.x, self.v, self.zeta, self.omega = x, v, zeta, omega


def damp_new(c, zeta, omega):
    """`DampedResponse::new` (:28–35)."""
    return Damp(c.k.DP_X0, c.k.DP_V0, rmax(c, zeta, c.k.DN_Z), rmax(c, omega, c.k.DN_O))


def damp_impulse(c, d, force):
    """`impulse` (:39–41)."""
    d.v = c.add(d.v, force)


def damp_plan(c, d, dt):
    """`step`'s checks and plan (:53–67): None where :53 returns, else (zeta, omega, steps, h): steps 0 for the one-step
    branch (:59, h = dt), else the sub-step count (:66) and the sub-step (:67)."""
    if not c.isfinite(dt) or c.le(dt, c.k.DS_ZERO):                                          # :53
        return None
    zeta = clamp_or(c, d.zeta, c.k.DZ_LO, c.k.DZ_HI, c.k.DZ_NAN)                            # :56
    omega = clamp_or(c, d.omega, c.k.DO_LO, c.k.DO_HI, c.k.DO_NAN)                          # :57
    h_max = c.div(c.k.DH_HALF, c.mul(omega, rmax(c, zeta, c.k.DH_ONE)))                     # :58
    if c.le(dt, h_max):                                                                      # :59
        return zeta, omega, 0, dt
    steps = c.as_u32(clamp(c, c.ceil(c.div(dt, h_max)), c.k.DC_ONE, c.i2f(MAX_SUBSTEPS)))  # :66
    h = rmin(c, c.div(dt, c.i2f(steps)), h_max)                                              # :67
    return zeta, omega, steps, h


def damp_step(c, d, dt):
    """`DampedResponse::step` (:52–73), semi-implicit Euler: the sub-step count (0 for the one-step branch), or None."""
    plan = damp_plan(c, d, dt)
    if plan is None:
        return None
    zeta, omega, steps, h = plan
    if steps == 0:
        accel = c.sub(c.mul(c.mul(c.mul(c.k.DA_TWO1, zeta), omega), d.v), c.mul(c.mul(omega, omega), d.x))  # :61
        d.v = c.add(d.v, c.mul(accel, dt))                                                   # :62
        d.x = c.add(d.x, c.mul(d.v, dt))                                                     # :63
        return 0
    for _ in range(steps):                                                                   # :68
        accel = c.sub(c.mul(c.mul(c.mul(c.k.DA_TWO2, zeta), omega), d.v), c.mul(c.mul(omega, omega), d.x))  # :69
        d.v = c.add(d.v, c.mul(accel, h))                                                    # :70
        d.x = c.add(d.x, c.mul(d.v, h))                                                      # :71
    return steps


def damp_settled(c, d, th):
    """`is_settled` (:76–79)."""
    return c.lt(c.abs(d.x), th) and c.lt(c.abs(d.v), th)


# ── energy.rs ──

ENERGY_LEVELS = ("Depleted", "Low", "Moderate", "High", "Full")


class Energy:
    __slots__ = ("e", "fit", "fat", "rec", "drain", "ftau", "ttau", "fgain", "tgain")


def energy_new(c):
    """`EnergyState::default` (:42–57)."""
    s, k = Energy(), c.k
    s.e, s.fit, s.fat, s.rec, s.drain = k.N01_ONE, k.EN_FIT0, k.EN_FAT0, k.EN_REC, k.EN_DRAIN
    s.ftau, s.ttau, s.fgain, s.tgain = k.EN_FTAU, k.EN_TTAU, k.EN_FGAIN, k.EN_TGAIN
    return s


def energy_tick(c, s, exertion):
    """`EnergyState::tick` (:75–113)."""
    k = c.k
    exertion = clamp(c, exertion, k.EN_XLO, k.EN_XHI) if c.isfinite(exertion) else k.EN_XNAN       # :76–80
    if not c.isfinite(s.fit):                                                                         # :81
        s.fit = k.EN_FRESET
    if not c.isfinite(s.fat):                                                                         # :84
        s.fat = k.EN_TRESET
    if c.gt(s.ftau, k.EN_FTAU0):                                                                      # :91
        s.fit = c.add(c.mul(s.fit, c.exp(c.div(k.EN_FM1, s.ftau))), c.mul(s.fgain, exertion))        # :92–93
    if c.gt(s.ttau, k.EN_TTAU0):                                                                      # :95
        s.fat = c.add(c.mul(s.fat, c.exp(c.div(k.EN_TM1, s.ttau))), c.mul(s.tgain, exertion))        # :96–97
    e = s.e                                                                                           # :101
    if c.gt(exertion, k.EN_DR):                                                                       # :102
        e = c.sub(e, c.mul(exertion, s.drain))                                                        # :103
    else:
        e = c.add(e, c.mul(s.rec, c.sub(k.EN_R1, exertion)))                                         # :105
    if c.isfinite(e):                                                                                 # :107
        s.e = norm01(c, e)
    s.fit = clamp_or(c, s.fit, k.EN_C0F, k.EN_C5F, k.EN_CNF)                                         # :111
    s.fat = clamp_or(c, s.fat, k.EN_C0T, k.EN_C5T, k.EN_CNT)                                         # :112


def energy_level(c, s):
    """`level` (:129–140): ThresholdClassifier::classify (types.rs:221–228), the first threshold the value reaches."""
    for th, label in ((c.k.EN_FULL, 4), (c.k.EN_HIGH, 3), (c.k.EN_MOD, 2), (c.k.EN_LOW, 1)):
        if c.ge(s.e, th):
            return label
    return 0


def exertion_from_mood(c, m):
    """`exertion_from_mood` (:221–225)."""
    max_intensity = c.sqrt(c.i2f(len(m)))                                                             # :223
    return clamp(c, c.div(mv_intensity(c, m), max_intensity), c.k.EX_LO, c.k.EX_HI)                  # :224


# ── stress.rs ──

STRESS_LEVELS = ("Relaxed", "Elevated", "Fatigued", "Burnout")


class Stress:
    __slots__ = ("load", "rec", "acc", "fat", "burn")


def stress_new(c):
    """`StressState::default` (:28–38)."""
    s, k = Stress(), c.k
    s.load, s.rec, s.acc, s.fat, s.burn = k.N01_LO, k.ST_REC, k.ST_ACC, k.ST_FAT, k.ST_BURN
    return s


def stress_tick(c, s, m):
    """`StressState::tick` (:52–67)."""
    k = c.k
    si = clamp(c, c.add(c.add(c.mul(rmax(c, m[AROUSAL], k.ST_A0), k.ST_AW),                          # :53
                              c.mul(rmax(c, m[FRUSTRATION], k.ST_F0), k.ST_FW)),                      # :54
                        c.mul(rmax(c, c.neg(m[JOY]), k.ST_J0), k.ST_JW)), k.ST_LO, k.ST_HI)           # :55–56
    load = s.load                                                                                     # :58
    if c.gt(si, k.ST_T1):                                                                             # :59
        load = c.add(load, c.mul(c.sub(si, k.ST_T2), s.acc))                                          # :61
    else:
        load = c.sub(load, c.mul(s.rec, c.sub(k.ST_R1, si)))                                          # :64
    s.load = norm01(c, load)                                                                          # :66


def stress_level(c, s):
    """`level` (:83–94)."""
    if c.ge(s.load, s.burn):
        return 3
    if c.ge(s.load, s.fat):
        return 2
    return 1 if c.ge(s.load, c.k.ST_ELEV) else 0


# ── flow.rs ──

FLOW_PHASES = ("Inactive", "Building", "Active", "Disrupted")
INACTIVE, BUILDING, ACTIVE, DISRUPTED = range(4)


class Flow:
    __slots__ = ("phase", "acc", "duration", "interest", "frustration", "afloor", "aceil", "dominance", "energy",
                 "alertness", "build_rate", "entry")


def flow_new(c):
    """`FlowState::default` (:84–100)."""
    s, k = Flow(), c.k
    s.phase, s.acc, s.duration = INACTIVE, k.FL_ACC0, 0
    s.interest, s.frustration, s.afloor, s.aceil = k.FL_INT, k.FL_FRU, k.FL_AFL, k.FL_ACE
    s.dominance, s.energy, s.alertness, s.build_rate, s.entry = k.FL_DOM, k.FL_EN, k.FL_AL, k.FL_BR, k.FL_ENTRY
    return s


def flow_thresholds(c, s):
    """`effective_thresholds` (:128–145; `d` is FlowState::default, whose fields are these defaults' literals): the
    interest, frustration, arousal floor and ceiling, dominance, energy and alertness thresholds."""
    k = c.k
    floor = clamp_or(c, s.afloor, k.FT_AFLO, k.FT_AFHI, k.FL_AFL)                                     # :134
    ceiling = clamp_or(c, s.aceil, k.FT_ACLO, k.FT_ACHI, k.FL_ACE)                                    # :135
    t_int = clamp_or(c, s.interest, k.FT_INLO, k.FT_INHI, k.FL_INT)                                   # :137
    t_fru = clamp_or(c, s.frustration, k.FT_FRLO, k.FT_FRHI, k.FL_FRU)                                # :138
    t_afl, t_ace = rmin(c, floor, ceiling), rmax(c, floor, ceiling)                                   # :139–140
    t_dom = clamp_or(c, s.dominance, k.FT_DOLO, k.FT_DOHI, k.FL_DOM)                                  # :141
    t_en = clamp_or(c, s.energy, k.FT_ENLO, k.FT_ENHI, k.FL_EN)                                       # :142
    t_al = clamp_or(c, s.alertness, k.FT_ALLO, k.FT_ALHI, k.FL_AL)                                    # :143
    return t_int, t_fru, t_afl, t_ace, t_dom, t_en, t_al


def flow_all_met(c, s, m, energy, alertness):
    """`check_conditions` (:168–186) on `effective_thresholds`, then `all_met` (:327–334)."""
    t_int, t_fru, t_afl, t_ace, t_dom, t_en, t_al = flow_thresholds(c, s)
    return (c.ge(m[INTEREST], t_int) and c.le(m[FRUSTRATION], t_fru)                                  # :179–180
            and (c.ge(m[AROUSAL], t_afl) and c.le(m[AROUSAL], t_ace))                                 # :181
            and c.ge(m[DOMINANCE], t_dom) and c.ge(energy, t_en) and c.ge(alertness, t_al))           # :182–184


def flow_tick(c, s, m, energy, alertness):
    """`FlowState::tick` (:189–230)."""
    k = c.k
    all_met = flow_all_met(c, s, m, energy, alertness)                                                # :194
    br = s.build_rate if c.isfinite(s.build_rate) and c.gt(s.build_rate, k.FL_POS0) else k.FL_BRDEF  # :195, :118
    entry = s.entry if c.isfinite(s.entry) else k.FL_ENTRYDEF                                         # :196, :158–162
    if not c.isfinite(s.acc):                                                                         # :197
        s.acc = k.FL_ACCRESET
    if s.phase == INACTIVE:
        if all_met:
            s.phase, s.acc = BUILDING, br                                                             # :203–205
    elif s.phase == BUILDING:
        if all_met:
            s.acc = c.add(s.acc, br)                                                                  # :210
            if c.ge(s.acc, entry):                                                                    # :211
                s.phase, s.duration = ACTIVE, 0
        else:
            s.acc, s.phase = k.FL_ACCBREAK, INACTIVE                                                  # :217–218
    elif s.phase == ACTIVE:
        if all_met:
            s.duration = min(s.duration + 1, 0xFFFFFFFF)
        else:
            s.phase, s.acc = DISRUPTED, k.FL_ACCDISR                                                  # :226–227
    else:
        s.phase, s.duration = INACTIVE, 0                                                             # :232–233


# ── circadian.rs ──

CHRONOTYPES = ("EarlyBird", "MorningLeaning", "Neutral", "EveningLeaning", "NightOwl")


def phase_shift(c, chrono):
    """`Chronotype::phase_shift_hours` (:60–69)."""
    k = c.k
    return (k.CI_EARLY, k.CI_MORN, k.CI_NEUT, k.CI_EVEN, k.CI_NIGHT)[chrono]


class Circ:
    __slots__ = ("chrono", "pa", "sa", "off")


def circ_new(c, chrono=2, off=None):
    """`CircadianRhythm::default` (:101–110), its chronotype and UTC offset set."""
    s, k = Circ(), c.k
    s.chrono, s.pa, s.sa, s.off = chrono, k.CI_PA, k.CI_SA, k.CI_OFF0 if off is None else off
    return s


def _hms(now):
    t = (now // US, now % US * 1000)
    return tm.hour(t), tm.minute(t), tm.second(t)


def local_hour(c, s, now):
    """`local_hour` (:135–146)."""
    k = c.k
    hh, mm, ss = _hms(now)
    utc_hour = c.dadd(c.dadd(c.i2d(hh), c.ddiv(c.i2d(mm), k.CI_60)), c.ddiv(c.i2d(ss), k.CI_3600))   # :137–138
    off = clamp(c, s.off, k.CI_OLO, k.CI_OHI) if c.isfinite(s.off) else k.CI_ONAN                     # :139–143
    shifted = c.dsub(c.dadd(utc_hour, c.widen(off)), c.widen(phase_shift(c, s.chrono)))              # :144
    return c.drem(shifted, k.CI_24)                                                                   # :145


def alertness(c, s, now):
    """`alertness` (:157–169)."""
    k = c.k
    h = local_hour(c, s, now)
    primary = c.narrow(c.dcos(c.ddiv(c.dmul(k.TAU, c.dsub(h, k.CI_P10)), k.CI_P24)))                # :162
    secondary = c.narrow(c.dneg(c.dcos(c.ddiv(c.dmul(k.TAU, c.dsub(h, k.CI_S14)), k.CI_S12))))      # :165
    raw = c.add(c.add(k.CI_R05, c.mul(s.pa, primary)), c.mul(s.sa, secondary))                        # :167
    return clamp_or(c, raw, k.CI_C0, k.CI_C1, k.CI_CN)                                                # :168


def circ_outputs(c, s, now):
    """`alertness`, `mood_modulation`'s three deltas (:176–186), `decay_rate_modifier` (:194–198) and
    `energy_recovery_modifier` (:206–210), each from one alertness as 2.1.0 computes it per call."""
    k = c.k
    a = alertness(c, s, now)
    dev = c.sub(a, k.CI_DEV)                                                                          # :179
    delta = mv_neutral(c)
    mv_set(c, delta, JOY, c.mul(dev, k.CI_MJ))                                                        # :182
    mv_set(c, delta, INTEREST, c.mul(dev, k.CI_MI))                                                   # :183
    mv_set(c, delta, AROUSAL, c.mul(dev, k.CI_MA))                                                    # :184
    return [a, delta[JOY], delta[INTEREST], delta[AROUSAL], c.add(k.CI_DR0, c.mul(a, k.CI_DR1)),      # :197
            c.add(k.CI_ER0, c.mul(a, k.CI_ER1))]                                                      # :209


# ── rhythm.rs ──

def effective_period(c, p):
    """`effective_period` (:24–31)."""
    if c.isnan(p) or c.le(p, c.k.RH_EP0):
        return None
    return rmax(c, p, c.k.MIN_PERIOD)


def ultradian_new(c):
    """`UltradianRhythm::default` (:50–57): (period_secs, amplitude, phase_offset)."""
    return c.k.RH_UP, c.k.RH_UA, c.k.RH_UO


def seasonal_new(c):
    """`SeasonalRhythm::default` (:123–131): (year_length_days, peak_day, sensitivity)."""
    return c.k.RH_SY, c.k.RH_SP, c.k.RH_SS


def ultradian(c, now, period, amp, offset):
    """`UltradianRhythm::modulate` (:86–103)."""
    k = c.k
    period = effective_period(c, period)
    if period is None:
        return mv_neutral(c)
    t = c.i2d(now // US)                                                                              # :90 (timestamp)
    phase = c.dadd(c.ddiv(c.dmul(k.TAU, t), period), offset)                                          # :91
    wave = c.narrow(c.dsin(phase))                                                                    # :92
    interest = c.mul(wave, amp)                                                                       # :93
    if not c.isfinite(interest):
        return mv_neutral(c)
    delta = mv_neutral(c)
    mv_set(c, delta, INTEREST, interest)                                                              # :99
    mv_set(c, delta, AROUSAL, c.mul(interest, k.RH_UAR))                                              # :100
    return delta


def seasonal(c, now, year, peak, sens):
    """`SeasonalRhythm::modulate` (:156–177)."""
    k = c.k
    year = effective_period(c, year)
    if year is None:
        return mv_neutral(c)
    day = c.i2d(tm.ordinal0((now // US, now % US * 1000)))                                           # :163
    phase = c.ddiv(c.dmul(k.TAU, c.dsub(day, peak)), year)                                            # :164
    if not c.isfinite(phase):
        return mv_neutral(c)
    wave = c.narrow(c.dcos(phase))                                                                    # :168
    sens = clamp_or(c, sens, k.RH_SC0, k.RH_SC1, k.RH_SCN)                                            # :170
    strength = c.mul(c.mul(wave, sens), k.RH_SW)                                                      # :171
    delta = mv_neutral(c)
    mv_set(c, delta, JOY, strength)                                                                   # :174
    mv_set(c, delta, INTEREST, c.mul(strength, k.RH_SI))                                              # :175
    return delta


def default_biorhythm(c):
    """`default_biorhythm`'s cycles (:268–288): (period, amplitude, target)."""
    k = c.k
    return [(c.dmul(k.RH_B23, k.RH_BH1), k.RH_BA1, JOY), (c.dmul(k.RH_B28, k.RH_BH2), k.RH_BA2, TRUST),
            (c.dmul(k.RH_B33, k.RH_BH3), k.RH_BA3, INTEREST)]


def biorhythm(c, now, epoch, cycles):
    """`BiorhythmSet::modulate` (:231–249). `num_milliseconds` of `now − epoch` truncates toward zero."""
    k = c.k
    ms = tm.sub((now // US, now % US * 1000), (epoch // US, epoch % US * 1000)).num_milliseconds()
    elapsed = c.ddiv(c.i2d(ms), k.RH_MS)                                                              # :232
    delta = mv_neutral(c)
    for period, amp, target in cycles:
        period = effective_period(c, period)
        if period is None:
            continue
        phase = c.ddiv(c.dmul(k.TAU, elapsed), period)                                                # :239
        contribution = c.mul(c.narrow(c.dsin(phase)), amp)                                            # :240
        if not c.isfinite(contribution):
            continue
        mv_nudge(c, delta, target, contribution)                                                      # :244
    return delta


def apply_rhythms(c, m, deltas):
    """`apply_rhythms` (:316–334): each delta nudged into the mood, in order."""
    for d in deltas:
        for e in range(6):
            mv_nudge(c, m, e, d[e])


# ── relationship.rs, growth.rs, preference.rs, belief.rs ──

def relationship_new(c):
    """`Relationship::new`'s affinity, trust and decay rate (:61–71): [affinity, trust, decay_rate]."""
    return [c.k.RE_AFF0, c.k.RE_TRUST0, c.k.RE_RATE]


def relationship_decay(c, rel, rate):
    """`Relationship::decay` (:90–98): rel = [affinity, trust]."""
    k = c.k
    r = clamp_or(c, rate, k.RE_C0, k.RE_C1, k.RE_CN)                                                  # :92
    if c.le(r, k.RE_Z):                                                                               # :93
        return
    rel[0] = c.add(rel[0], c.mul(c.sub(k.RE_A0, rel[0]), r))                                          # :96
    rel[1] = c.add(rel[1], c.mul(c.sub(k.RE_T5, rel[1]), r))                                          # :97


def growth_new(c):
    """`GrowthLedger::default`'s one trait's pressure, its threshold and decay rate (:36–44)."""
    return [c.k.GR_P0], c.k.GR_TH, c.k.GR_DR


def growth_pressure(c, p, i, amount):
    """`apply_pressure` (:121–127)."""
    if c.isfinite(amount):
        p[i] = c.add(p[i], amount)


def growth_decay(c, p, rate):
    """`GrowthLedger::decay` (:136–142)."""
    k = c.k
    keep = c.sub(k.GR_K1, clamp_or(c, rate, k.GR_C0, k.GR_C1, k.GR_CN))                               # :138
    for i in range(len(p)):
        p[i] = c.mul(p[i], keep)                                                                      # :140


def growth_shifts(c, p, i, threshold):
    """`apply_growth`'s test for one trait (:152–160): whether its pressure reaches the threshold."""
    th = rmax(c, threshold, c.k.MIN_THRESHOLD)                                                        # :152
    if c.same(p[i], c.k.GR_PZ) or c.isnan(p[i]):                                                      # :157
        return False
    return c.ge(c.abs(p[i]), th)                                                                      # :160


def pref_new(c):
    """A new `PreferenceEntry`'s valence and exposure count (preference.rs:182–187): [valence, exposure_count]."""
    return [c.k.B11_ZERO, 0]


def pref_update(c, ent, outcome):
    """`PreferenceEntry::update` (:47–59) with the neutral bias (:73–79): ent = [valence, exposure_count]."""
    k = c.k
    alpha = c.div(k.PR_A1, c.add(k.PR_A2, c.i2f(ent[1])))                                             # :40
    gain = k.PR_POS if c.ge(outcome, k.PR_O0) else k.PR_NEG                                           # :49–53
    gain = gain if c.isfinite(gain) else k.PR_G0                                                      # :54
    biased = c.mul(outcome, gain)                                                                     # :55
    ent[0] = bal11(c, c.add(c.mul(ent[0], c.sub(k.PR_V1, alpha)), c.mul(biased, alpha)))             # :56
    ent[1] = min(ent[1] + 1, 0xFFFFFFFF)                                                              # :57


def pref_decay(c, ent, rate):
    """`PreferenceStore::decay` for one entry (:221–230): whether `retain` keeps it."""
    k = c.k
    rate = clamp_or(c, rate, k.PR_R0, k.PR_R1, k.PR_RN)                                               # :223
    ent[0] = bal11(c, c.mul(ent[0], c.sub(k.PR_D1, rate)))                                            # :225
    return c.ge(c.abs(ent[0]), k.PR_CUT) or ent[1] >= 2                                               # :228


def belief_new(c):
    """A new belief's conviction (`INITIAL_CONVICTION`, belief.rs:74, as `crystallize` sets it at :291)."""
    return c.k.INITIAL_CONVICTION


def belief_reinforce(c, conv):
    """`Belief::reinforce`'s conviction (:158)."""
    k = c.k
    return clamp(c, c.add(conv, c.mul(k.REINFORCE_DELTA, c.sub(k.BE_1, conv))), k.BE_C0, k.BE_C1)


def belief_challenge(c, conv):
    """`Belief::challenge`'s conviction (:169)."""
    return rmax(c, c.mul(conv, c.k.CHALLENGE_FACTOR), c.k.CONVICTION_FLOOR)


# ── end of the model ──

# ── measuring: errors, flips and hashes over a session's frames ──

PAIRS = ("f32", "f64", "in", "v64")     # B32 − X32, B64 − X64, X32 − X64, B32 − B64


class Track:
    """A session's four contexts compared frame by frame: per pair the largest |error| over every value and frame (and
    its frame), the final frame's largest, each label's flips (count, first frame), and each context's hash."""

    def __init__(self, ctxs, nlabels, scales=None):
        self.c = ctxs
        self.scales = scales
        self.max = [0.0] * 4
        self.at = [-1] * 4
        self.fin = [0.0] * 4
        self.flips = [[0] * 4 for _ in range(nlabels)]
        self.first = [[-1] * 4 for _ in range(nlabels)]
        self.hash = [FNV_BASIS] * 4
        self.frames = 0

    def frame(self, k, vals, labels=()):
        _, _, x32, x64 = self.c
        v0, v1, v2, v3 = vals
        errs = [0.0] * 4
        for j in range(len(v0)):
            es = (abs(x32.err(v0[j], v2[j])), abs(x64.err(v1[j], v3[j])), abs(x32.err2(v2[j], v3[j])),
                  abs(v0[j] - v1[j]))
            if self.scales:
                es = [e / self.scales[j] for e in es]
            for p in range(4):
                if es[p] > errs[p]:
                    errs[p] = es[p]
        for p in range(4):
            if errs[p] > self.max[p]:
                self.max[p], self.at[p] = errs[p], k
        self.fin = errs
        for i, labs in enumerate(labels):
            for p, (a, b) in enumerate(((0, 2), (1, 3), (2, 3), (0, 1))):
                if labs[a] != labs[b]:
                    self.flips[i][p] += 1
                    if self.first[i][p] < 0:
                        self.first[i][p] = k
        for ci in range(4):
            h, cx = self.hash[ci], self.c[ci]
            for v in vals[ci]:
                h = fold(h, cx.word(v))
            for labs in labels:
                h = fold(h, labs[ci])
            self.hash[ci] = h
        self.frames += 1

    def lines(self, names):
        e = " ".join(f"{p}={tok64(self.max[i])}@{self.at[i]}" for i, p in enumerate(PAIRS))
        f = " ".join(f"fin.{p}={tok64(self.fin[i])}" for i, p in enumerate(PAIRS))
        out = [("e", f"max {e}"), ("n", f"final {f}")]
        if names:
            fl = " ".join(f"{n}=" + ",".join(f"{self.flips[i][p]}@{self.first[i][p]}" for p in range(4))
                          for i, n in enumerate(names))
            out.append(("f", f"flips(f32,f64,in,v64) {fl}"))
        out.append(("h", f"frames={self.frames} " + " ".join(f"{cx.name}=h:{h:016x}"
                                                            for cx, h in zip(self.c, self.hash))))
        return out


def t_utc(y, mo, d, h=0, mi=0, s=0):
    """A UTC instant in integer µs (rfc3339_ref.utc)."""
    return tm.utc(y, mo, d, h, mi, s)[0] * US


T0 = t_utc(2026, 6, 21, 12)            # 2.1.0's rhythm and circadian test fixture (rhythm.rs:341; circadian.rs tests)


def frames_at(hz, n):
    """n frame times at hz frames a second, in integer µs after T0 (frame k at ⌊k·10⁶ / hz⌋)."""
    return [T0 + k * US // hz for k in range(1, n + 1)]


# ── P6-01: apply_decay's factor ──

H_SECS = ("1.0", "60.0", "300.0", "3600.0", "86400.0", "604800.0")
DT_US = (1, 10, 100, 1000, 4167, 16667, 100_000, 1_000_000, 60_000_000, 3_600_000_000)


def _factors(ctxs, h, us):
    """Each context's factor at Δt = us (mood/types.rs:338), from a state at time 0."""
    out = []
    for c in ctxs:
        out.append(decay_factor(c, Mood([], [], c.dinp(h), 0), us))
    return out


def _rel(ctxs, fs):
    """(B32's, B64's relative error against X, B32 against B64)."""
    _, _, x32, x64 = ctxs
    e32 = x32.err(fs[0], fs[2]) / x32.f64(fs[2])
    e64 = x64.err(fs[1], fs[3]) / x64.f64(fs[3])
    v64 = (fs[0] - fs[1]) / fs[1]
    return e32, e64, v64


def lost_limit(c, h):
    """The largest Δt in µs whose narrowed factor is 0 in context c (0 when 1 µs keeps some)."""
    def lost(us):
        f = decay_factor(c, Mood([], [], c.dinp(h), 0), us)
        return f is not None and c.f64(f) == 0.0
    if not lost(1):
        return 0
    lo, hi = 1, 2
    while lost(hi):
        lo, hi = hi, hi * 2
    while hi - lo > 1:
        mid = (lo + hi) // 2
        lo, hi = (mid, hi) if lost(mid) else (lo, mid)
    return lo


def case_factor(h, us, window):
    ctxs = contexts()
    fs = _factors(ctxs, h, us)
    e32, e64, v64 = _rel(ctxs, fs)
    w = us // 64 if window else 0
    lo32 = hi32 = e32
    m64 = abs(e64)
    hb = [FNV_BASIS, FNV_BASIS]                 # the window's factors per binary tier (the library half's lines)
    for i in range(65 if w else 0):
        u = us - w + (2 * w * i) // 64
        fu = _factors(ctxs, h, u)
        hb = [fold(hb[0], ctxs[0].word(fu[0])), fold(hb[1], ctxs[1].word(fu[1]))]
        a, b, _ = _rel(ctxs, fu)
        lo32, hi32, m64 = min(lo32, a), max(hi32, a), max(m64, abs(b))
    k = int(fs[0] * (1 << 24)) if fs[0] < 0.5 else -1
    return [("", f"h={h}s dt={us}us f32={tok32(fs[0])} k={k} lost={int(fs[0] == 0.0)} e32={tok64(e32)} "
                 f"e64={tok64(e64)} v64={tok64(v64)} f64={tok64(fs[1])}"),
            ("w", f"window=+-{w}us e32min={tok64(lo32)} e32max={tok64(hi32)} e64max={tok64(m64)} "
                  f"B32=h:{hb[0]:016x} B64=h:{hb[1]:016x}")]


def case_lost(h):
    """The largest Δt (µs) each tier loses at half-life h (0: none from 1 µs)."""
    return [("", f"h={h}s lost32={lost_limit(B32(), h)}us lost64={lost_limit(B64(), h)}us")]


# ── P6-02: decay to the stall ──

def _closed(xc, m0, b, h, us, k):
    """The exact state after k ticks of Δt = us: b + (m0 − b)·2^(−k·us/(10⁶·h))."""
    y = xc.ddiv(xc.dneg(xc.dmul(xc.i2d(k), xc.ddiv(xc.i2d(us), xc.k.US_PER_S))), h)
    return xc.add(b, xc.mul(xc.sub(m0, b), xc.dpow(xc.k.DF_TWO, y)))


def stall_run(c, h, us, m0, b, cap, until=None):
    """One component decayed at Δt = us until it stops moving (or the cap); with `until`, exactly `until` ticks, the
    stall still noted: (the ticks run, the first tick that left the state unchanged or 0, the state, the first tick at
    which |m − b| <= |m0 − b| / 2). A tick that leaves the state unchanged leaves every later one so: Δt is constant,
    so each tick repeats the same computation."""
    s = Mood([m0], [b], h, 0)
    d0 = abs(c.f64(m0) - c.f64(b))
    half = -1
    now, k, stop = 0, 0, 0
    limit = cap if until is None else until
    while k < limit:
        prev = s.m[0]
        now += us
        apply_decay(c, s, now)
        k += 1
        if half < 0 and abs(c.f64(s.m[0]) - c.f64(b)) <= d0 / 2:
            half = k
        if not stop and c.same(s.m[0], prev):
            stop = k
            if until is None:
                break
    return k, stop, s.m[0], half


def case_stall(h, us, m0, b, cap):
    b32, b64, x32, x64 = contexts()
    k32, stop32, m32, half32 = stall_run(b32, b32.dinp(h), us, b32.inp(m0), b32.inp(b), cap)
    _, stop64, m64, half64 = stall_run(b64, b64.dinp(h), us, b64.inp(m0), b64.inp(b), cap, until=k32)
    x32m = _closed(x32, x32.inp(m0), x32.inp(b), x32.dinp(h), us, k32)
    x64m = _closed(x64, x64.inp(m0), x64.inp(b), x64.dinp(h), us, k32)
    hx = Fraction(b64.dinp(h)) * US / us                      # the exact first halving: ⌈h / Δt⌉ ticks
    halfx = math.ceil(hx)
    dist32 = abs(m32 - b32.inp(b))
    xdist = abs(x32.f64(x32.sub(x32m, x32.inp(b))))
    return [("", f"h={h}s dt={us}us m0={m0} b={b} cap={cap} stall32={k32 if stop32 else '-'} m32={tok32(m32)} "
                 f"dist32={tok64(dist32)} xdist={tok64(xdist)}"),
            ("e", f"at={k32} e32={tok64(x32.err(m32, x32m))} e64={tok64(x64.err(m64, x64m))} "
                  f"v64={tok64(m32 - m64)} stop64={stop64 or '-'} half32={half32} half64={half64} halfx={halfx} "
                  f"m64={tok64(m64)}")]


# ── P6-03: mood sessions ──

def case_mood(h, hz, n, stim_every, base, seed):
    """`stimulate_at` every `stim_every` frames (a seeded emotion, ±0.5), `apply_decay` at every other frame, and
    `classify` and `dominant_emotion` read every frame."""
    ctxs = contexts()
    rng = Rng(seed)
    times = frames_at(hz, n)
    stims = {}
    for k in range(stim_every - 1, n, stim_every):
        stims[k] = (rng.int(0, 5), "0.5" if rng.int(0, 1) else "-0.5")
    states = []
    for c in ctxs:
        bv = [c.inp(v) for v in base]
        states.append(Mood(list(bv), bv, c.dinp(h), T0))
    tr = Track(ctxs, 2)
    for k, now in enumerate(times):
        vals, labs = [], []
        for c, s in zip(ctxs, states):
            if k in stims:
                e, x = stims[k]
                stimulate_at(c, s, e, c.inp(x), now)
            else:
                apply_decay(c, s, now)
            vals.append(s.m)
            labs.append((classify(c, s.m), mv_dominant(c, s.m)))
        tr.frame(k, vals, list(zip(*labs)))
    head = (f"h={h}s rate={hz}Hz frames={n} stim=every {stim_every} frames base=" + ",".join(base))
    return [("", head)] + tr.lines(("state", "dominant"))


# ── P6-04: damping sessions ──

def case_damp(zeta, omega, dt, span, budget, seed):
    """`step(dt)` for `span` seconds of calls (fewer when the plan's sub-steps would pass `budget`), a seeded impulse
    every 10 s. Errors are relative to the impulses' scale: the position's to F/ω, the velocity's to F, F the largest
    |impulse| (an undamped oscillator's displacement and speed after one impulse)."""
    ctxs = contexts()
    rng = Rng(seed)
    ds = [damp_new(c, c.inp(zeta), c.inp(omega)) for c in ctxs]
    dts = [c.inp(dt) for c in ctxs]
    th = [(c.inp("0.01"), c.inp("0.001")) for c in ctxs]
    plan = damp_plan(ctxs[3], ds[3], dts[3])
    per = max(1, plan[2]) if plan else 1
    calls = min(int(Fraction(span) / Fraction(dt)), max(1, budget // per))
    every = max(1, int(Fraction(10) / Fraction(dt)))
    forces = {}
    for k in range(0, calls, every):
        forces[k] = f"{rng.int(5, 15) / 10:.1f}" if rng.int(0, 1) else f"-{rng.int(5, 15) / 10:.1f}"
    fmax = max(abs(Fraction(f)) for f in forces.values())
    tr = Track(ctxs, 3, [float(fmax / Fraction(omega)), float(fmax)])
    for k in range(calls):
        labs = []
        for i, (c, d) in enumerate(zip(ctxs, ds)):
            if k in forces:
                damp_impulse(c, d, c.inp(forces[k]))
            steps = damp_step(c, d, dts[i])
            settled = (int(damp_settled(c, d, th[i][0])), int(damp_settled(c, d, th[i][1])))
            labs.append((-1 if steps is None else steps,) + settled)
        tr.frame(k, [[d.x, d.v] for d in ds], list(zip(*labs)))
    head = f"zeta={zeta} omega={omega} dt={dt}s calls={calls} substeps={per} impulse={fmax}"
    return [("", head)] + tr.lines(("plan", "settled.01", "settled.001"))


# ── P6-05: the sub-step plans ──

def _plans(ctxs, zeta, omega, dt):
    out = []
    for c in ctxs:
        p = damp_plan(c, damp_new(c, c.inp(zeta), c.inp(omega)), c.inp(dt))
        out.append(p[2])
    return out


def case_plans(zetas, omegas, kmax, kstep, seeded=0, seed=0):
    """The plan (one step, or the sub-step count) for dt = k/240 s over a (ζ, ω) grid: B32, B64, Q32, Q64 and Q0 (the
    decimal texts); flips per pair. `seeded` > 0: that many (ζ, ω) pairs drawn instead (binary64 draws, each tier
    rounding its own; no decimal ties)."""
    ctxs = [B32(), B64(), Q(32), Q(64), Q(0)]
    grid = []
    if seeded:
        rng = Rng(seed)
        for _ in range(seeded):
            grid.append((Fraction(rng.uniform(0.02, 3.0)), Fraction(rng.uniform(0.2, 40.0))))
    else:
        grid = [(Fraction(z), Fraction(o)) for z in zetas for o in omegas]
    pairs = (("f32", 0, 2), ("f64", 1, 3), ("in", 2, 3), ("f32.dec", 0, 4), ("f64.dec", 1, 4), ("v64", 0, 1))
    flips = {p[0]: 0 for p in pairs}
    first = {p[0]: "-" for p in pairs}
    h = FNV_BASIS
    hb = [FNV_BASIS, FNV_BASIS]                 # each binary tier's plans alone (the library half's lines)
    n = 0
    for z, o in grid:
        for k in range(1, kmax + 1, kstep):
            dt = Fraction(k, 240)
            ps = _plans(ctxs, z, o, dt)
            n += 1
            for v in ps:
                h = fold(h, v)
            hb = [fold(hb[0], ps[0]), fold(hb[1], ps[1])]
            for name, a, b in pairs:
                if ps[a] != ps[b]:
                    flips[name] += 1
                    if first[name] == "-":
                        first[name] = f"z{float(z):.6g}/o{float(o):.6g}/k{k}:{ps[a]}v{ps[b]}"
    grid_s = f"seeded pairs={seeded}" if seeded else "zeta=" + ",".join(zetas) + " omega=" + ",".join(omegas)
    return [("", f"{grid_s} k=1..{kmax}/{kstep} cases={n} hash=h:{h:016x} B32=h:{hb[0]:016x} B64=h:{hb[1]:016x}"),
            ("f", "flips " + " ".join(f"{p}={flips[p]}" for p, _, _ in pairs)),
            ("x", "first " + " ".join(f"{p}={first[p]}" for p, _, _ in pairs))]


# ── P6-06: the rhythms ──

def _rhythm_outputs(c, which, now, epoch):
    if which == "ultradian":
        d = ultradian(c, now, *ultradian_new(c))
        return [d[INTEREST], d[AROUSAL]]
    if which == "seasonal":
        d = seasonal(c, now, *seasonal_new(c))
        return [d[JOY], d[INTEREST]]
    if which == "biorhythm":
        d = biorhythm(c, now, epoch, default_biorhythm(c))
        return [d[JOY], d[TRUST], d[INTEREST]]
    m = mv_neutral(c)                                                 # apply_rhythms on a fresh neutral copy
    apply_rhythms(c, m, [ultradian(c, now, *ultradian_new(c)), seasonal(c, now, *seasonal_new(c)),
                         biorhythm(c, now, epoch, default_biorhythm(c))])
    return m


def case_rhythm(which, start, step_us, n, epoch):
    """Each output's errors over n evaluations, and the count of f32 outputs that are not X32's value correctly rounded
    to binary32 (the narrowing followed by an f32 product)."""
    ctxs = contexts()
    tr = Track(ctxs, 0)
    notcr = total = 0
    for i in range(n):
        now = start + i * step_us
        vals = [_rhythm_outputs(c, which, now, epoch) for c in ctxs]
        for b, x in zip(vals[0], vals[2]):
            total += 1
            notcr += int(ctxs[2].f32(x) != b)
        tr.frame(i, vals)
    return [("", f"{which} start={start // US}s step={step_us // US}s n={n} f32-not-cr={notcr}/{total}")] + tr.lines(())


def case_feedback(start, step_us, cap, epoch):
    """The misuse rhythm.rs:296–303 documents: `apply_rhythms` every tick on one persistent mood. Per context, each
    component's first tick at ±1 (or '-')."""
    ctxs = contexts()
    out = []
    for c in ctxs:
        m = mv_neutral(c)
        hit = ["-"] * 6
        for i in range(cap):
            now = start + i * step_us
            apply_rhythms(c, m, [ultradian(c, now, *ultradian_new(c)),
                                 seasonal(c, now, *seasonal_new(c)),
                                 biorhythm(c, now, epoch, default_biorhythm(c))])
            for e in range(6):
                if hit[e] == "-" and abs(c.f64(m[e])) == 1.0:
                    hit[e] = str(i + 1)
        out.append(f"{c.name}=" + ",".join(hit))
    return [("", f"feedback start={start // US}s step={step_us // US}s cap={cap} ticks-to-1 " + " ".join(out))]


# ── P6-07: circadian ──

def case_circadian(chronos, offsets, start, step_us, n):
    ctxs = contexts()
    tr = Track(ctxs, 0)
    notcr = total = 0
    f = 0
    for ch in chronos:
        for off in offsets:
            ss = [circ_new(c, CHRONOTYPES.index(ch), c.inp(off)) for c in ctxs]
            for i in range(n):
                now = start + i * step_us
                vals = [circ_outputs(c, s, now) for c, s in zip(ctxs, ss)]
                for b, x in zip(vals[0], vals[2]):
                    total += 1
                    notcr += int(ctxs[2].f32(x) != b)
                tr.frame(f, vals)
                f += 1
    head = (f"chronotypes={','.join(chronos)} offsets={','.join(offsets)} step={step_us // US}s n={n} "
            f"f32-not-cr={notcr}/{total}")
    return [("", head)] + tr.lines(())


# ── P6-08 to P6-12 ──

def case_energy(schedule, n, seed):
    """`EnergyState::tick` n times: 'ramp' (exertion 0.8 for n/2 ticks, then rest), 'drain' (exertion 1.0 from full:
    the 0.02 drain's level ties) or 'seeded' (exertion uniform in [0, 1])."""
    ctxs = contexts()
    rng = Rng(seed)
    xs = []
    for i in range(n):
        if schedule == "ramp":
            xs.append("0.8" if i < n // 2 else "0.0")
        elif schedule == "drain":
            xs.append("1.0")
        else:
            xs.append(rng.unit())
    ss = [energy_new(c) for c in ctxs]
    tr = Track(ctxs, 1)
    for i in range(n):
        labs = []
        for c, s in zip(ctxs, ss):
            energy_tick(c, s, c.inp(xs[i]))
            labs.append(energy_level(c, s))
        tr.frame(i, [[s.e, s.fit, s.fat] for s in ss], [tuple(labs)])
    return [("", f"energy {schedule} ticks={n}")] + tr.lines(("level",))


def case_stress(n, seed):
    """`StressState::tick` on a seeded mood stream common to the four contexts (binary32 values)."""
    ctxs = contexts()
    rng = Rng(seed)
    ss = [stress_new(c) for c in ctxs]
    tr = Track(ctxs, 1)
    m = [0.0] * 6
    for i in range(n):
        for e in range(6):
            m[e] = r32(max(-1.0, min(1.0, m[e] * 0.9 + rng.uniform(-0.3, 0.3))))
        labs = []
        for c, s in zip(ctxs, ss):
            stress_tick(c, s, [c.inp(v) for v in m])
            labs.append(stress_level(c, s))
        tr.frame(i, [[s.load] for s in ss], [tuple(labs)])
    return [("", f"stress seeded ticks={n}")] + tr.lines(("level",))


FLOW_MOOD = ("0.0", "0.3", "0.3", "0.0", "0.6", "0.1")     # flow.rs's test `flow_mood` (:375–382), ALL's order


def _flow_entry(c, rate, cap):
    s = flow_new(c)
    s.build_rate = c.inp(rate)
    m = [c.inp(v) for v in FLOW_MOOD]
    one = c.inp("1.0")
    for t in range(1, cap + 1):
        flow_tick(c, s, m, one, one)
        if s.phase == ACTIVE:
            return t
    return 0


def case_flow(lo, hi, cap):
    """The tick flow enters for build_rate lo/1000 … hi/1000 (flow.rs:372's range), entry threshold 1.0, every condition
    met: B32, B64, Q32, Q64, Q0."""
    ctxs = [B32(), B64(), Q(32), Q(64), Q(0)]
    hs = [FNV_BASIS] * 5
    diff = {"f32": [], "f64": [], "in": [], "f32.dec": [], "f64.dec": []}
    for r in range(lo, hi + 1):
        rate = f"0.{r:03d}"
        t = [_flow_entry(c, rate, cap) for c in ctxs]
        hs = [fold(h, v) for h, v in zip(hs, t)]
        for name, a, b in (("f32", 0, 2), ("f64", 1, 3), ("in", 2, 3), ("f32.dec", 0, 4), ("f64.dec", 1, 4)):
            if t[a] != t[b]:
                diff[name].append(f"{rate}:{t[a]}v{t[b]}")
    hl = " ".join(f"{c.name}=h:{h:016x}" for c, h in zip(ctxs, hs))
    return [("", f"flow build_rate=0.{lo:03d}..0.{hi:03d} {hl}")] + \
           [("f", "differs " + " ".join(f"{k}={','.join(v) or '-'}" for k, v in diff.items()))]


def case_thresholds():
    """Each level and condition test at its own threshold, where only the comparison's strictness decides: flow's entry
    tick with every condition's value at its threshold (arousal at the floor, then at the ceiling), stress's and
    energy's levels at each threshold and just below the lowest, classify with joy alone at 0.15, 0.6 and 0.61,
    `apply_growth`'s test at ±3.0 against 3.0 and at 0.1 and 0.08 against 0.05 (MIN_THRESHOLD's floor), `decay`'s
    `retain` at valence ±0.01 with one exposure and 0.001 with two and one (rate 0), `is_settled` with the position,
    then the velocity, at 0.01 against 0.01; then `blend`'s t past both ends of its clamp (joy 0.2 toward 0.6 at
    t = −0.5 and 1.5: its values) and flow's accumulator at entry (a build rate of 0 takes the default, :118); then
    stress's branch test (stress.rs:59) with the stimulus at binary32's 0.3 (arousal 0.75) and energy's (energy.rs:102)
    with the exertion at 0.1, each from 0.5, their values."""
    ctxs = contexts()
    out = []
    for c in ctxs:
        r = []
        accs = []
        for aro, rate in (("0.1", None), ("0.7", None), ("0.1", "0.0")):
            s = flow_new(c)
            if rate is not None:
                s.build_rate = c.inp(rate)
            m = [c.inp(v) for v in ("0.0", aro, "0.1", "0.0", "0.4", "0.3")]
            entry, level = 0, c.inp("0.3")
            for t in range(1, 41):
                flow_tick(c, s, m, level, level)
                if s.phase == ACTIVE:
                    entry = t
                    break
            r.append(entry)
            accs.append(c.tok(s.acc))
        st = stress_new(c)
        for v in ("0.9", "0.6", "0.3", "0.29"):
            st.load = c.inp(v)
            r.append(stress_level(c, st))
        st = stress_new(c)                     # the stimulus at 0.3 in B32 (0.4 × 0.75 rounds to binary32's 0.3)
        st.load = c.inp("0.5")
        stress_tick(c, st, [c.inp(v) for v in ("0.0", "0.75", "0.0", "0.0", "0.0", "0.0")])
        en = energy_new(c)                     # the exertion at the drain's 0.1
        en.e = c.inp("0.5")
        energy_tick(c, en, c.inp("0.1"))
        branch = [c.tok(st.load), c.tok(en.e)]
        en = energy_new(c)
        for v in ("0.9", "0.6", "0.3", "0.1", "0.09"):
            en.e = c.inp(v)
            r.append(energy_level(c, en))
        for j in ("0.15", "0.6", "0.61"):
            m = mv_neutral(c)
            m[JOY] = c.inp(j)
            r.append(classify(c, m))
        for pv, th in (("3.0", "3.0"), ("-3.0", "3.0"), ("0.1", "0.05"), ("0.08", "0.05")):
            r.append(int(growth_shifts(c, [c.inp(pv)], 0, c.inp(th))))
        for v, n in (("0.01", 1), ("-0.01", 1), ("0.001", 2), ("0.001", 1)):
            r.append(int(pref_decay(c, [c.inp(v), n], c.inp("0.0"))))
        for x, v in (("0.01", "0.0"), ("0.0", "0.01")):
            r.append(int(damp_settled(c, Damp(c.inp(x), c.inp(v), c.inp("0.3"), c.inp("1.0")), c.inp("0.01"))))
        blends = [c.tok(mv_blend(c, [c.inp("0.2")], [c.inp("0.6")], c.inp(t))[0]) for t in ("-0.5", "1.5")]
        out.append(f"{c.name}=" + ",".join(map(str, r)) + "," + ",".join(blends + accs + branch))
    return [("", "thresholds flow(arousal 0.1,0.7; build rate 0 for its default) stress(0.9,0.6,0.3,0.29) "
                 "energy(0.9,0.6,0.3,0.1,0.09) "
                 "classify(joy 0.15,0.6,0.61) growth(3.0,-3.0 at 3.0; 0.1,0.08 at 0.05) "
                 "retain(0.01x1,-0.01x1,0.001x2,0.001x1) settled(x 0.01; v 0.01 at 0.01) blend(t -0.5,1.5) "
                 "flow's accumulator at entry; stress's load from 0.5 at arousal 0.75, energy from 0.5 at "
                 "exertion 0.1"),
            ("x", " ".join(out))]


def case_bounds():
    """Each clamp, floor or fallback of an argument or a public field that no session drives past a bound, driven past
    both bounds once: damping's `new` at ζ = ω = 0 (:32–33; its fields read: `step` clamps only its own copies, to the
    same 0.01), its fields past both ends of `step`'s clamps (:56–57) and a dt of 0 (:53); `apply_decay` at half-lives
    of 0 and −1 (mood/types.rs:333); stress's load from 0.99 and from 0.5 at joy −1, arousal and frustration 1
    (stress.rs:56, :66; the stimulus passes 1 in an exact run only, and from 0.99 the load's clamp hides it); energy's τ
    of 0 (:91, :95), its exertion past [0, 1] (:76–80; −0.5 also from an energy of 0.5 with fitness and fatigue 1, where
    no later clamp hides the floor) and its fitness and fatigue past [0, 5] (:111–112); flow's seven threshold fields at
    ±1.5 (:134–143) and an arousal floor over its ceiling (:139–140); the decay rates of relationship (:92; its floor is
    equivalent, since :93 returns at any rate of 0 or less), growth (:138) and preference (:223) and the seasonal
    sensitivity (rhythm.rs:170) at 1.5 and −0.5; the ultradian period at 0.5 s, 0 and −1 (`effective_period`,
    rhythm.rs:24–31); the biorhythm 1,999 µs after and before its epoch (`num_milliseconds` truncates toward zero,
    rhythm.rs:232); `alertness` (circadian.rs:168) with both amplitudes 1.0, hourly for a day; a conviction of 1.5 and
    −0.5 reinforced (belief.rs:158). Per context: how many values, their hash (P2's step over each value's word) and the
    integer results (sub-steps or −1, `last_updated`, preference kept)."""
    ctxs = contexts()
    out = []
    for c in ctxs:
        k, vals, r = c.k, [], []
        for zeta, omega, by_new, dt in (("0.0", "0.0", True, "100.0"), ("-1.0", "-1.0", False, "100.0"),
                                        ("150.0", "2000.0", False, "0.001"), ("0.3", "1.0", True, "0.0")):
            d = damp_new(c, c.inp(zeta), c.inp(omega)) if by_new else Damp(k.DP_X0, k.DP_V0, c.inp(zeta), c.inp(omega))
            vals += [d.zeta, d.omega]          # `new`'s floors (:32–33), which `step`'s clamps to the same 0.01 hide
            damp_impulse(c, d, c.inp("1.0"))
            steps = damp_step(c, d, c.inp(dt))
            r.append(-1 if steps is None else steps)
            vals += [d.x, d.v]
        for h in ("0.0", "-1.0"):
            md = Mood([c.inp("0.5")], [c.inp("0.0")], c.dinp(h), 0)
            apply_decay(c, md, US)
            vals.append(md.m[0])
            r.append(md.last)
        for load in ("0.99", "0.5"):           # the load past 1; from 0.5, an exact run's stimulus past 1 shows
            st = stress_new(c)
            st.load = c.inp(load)
            stress_tick(c, st, [c.inp(v) for v in ("-1.0", "1.0", "0.0", "0.0", "0.0", "1.0")])
            vals.append(st.load)
        en = energy_new(c)
        en.fit, en.fat, en.ftau, en.ttau = c.inp("2.0"), c.inp("2.0"), c.inp("0.0"), c.inp("0.0")
        energy_tick(c, en, c.inp("0.5"))
        vals += [en.fit, en.fat]
        for x in ("1.5", "-0.5"):
            en = energy_new(c)
            energy_tick(c, en, c.inp(x))
            vals += [en.e, en.fit, en.fat]
        en = energy_new(c)                     # the exertion floor, with no later clamp to hide it
        en.e, en.fit, en.fat = c.inp("0.5"), c.inp("1.0"), c.inp("1.0")
        energy_tick(c, en, c.inp("-0.5"))
        vals += [en.e, en.fit, en.fat]
        for fit, fat in (("6.0", "-1.0"), ("-1.0", "6.0")):
            en = energy_new(c)
            en.fit, en.fat = c.inp(fit), c.inp(fat)
            energy_tick(c, en, c.inp("0.5"))
            vals += [en.fit, en.fat]
        for v in ("1.5", "-1.5"):
            fl = flow_new(c)
            fl.interest = fl.frustration = fl.afloor = fl.aceil = fl.dominance = fl.energy = fl.alertness = c.inp(v)
            vals += list(flow_thresholds(c, fl))
        fl = flow_new(c)
        fl.afloor, fl.aceil = c.inp("0.8"), c.inp("0.2")
        vals += list(flow_thresholds(c, fl))[2:4]
        for rate in ("1.5", "-0.5"):
            rel = [c.inp("0.8"), c.inp("0.9")]
            relationship_decay(c, rel, c.inp(rate))
            gp = [c.inp("2.0")]
            growth_decay(c, gp, c.inp(rate))
            ent = [c.inp("0.5"), 1]
            r.append(int(pref_decay(c, ent, c.inp(rate))))
            sd = seasonal(c, T0, k.RH_SY, k.RH_SP, c.inp(rate))
            vals += rel + gp + [ent[0], sd[JOY], sd[INTEREST]]
        for period in ("0.5", "0.0", "-1.0"):
            ud = ultradian(c, T0, c.dinp(period), k.RH_UA, k.RH_UO)
            vals += [ud[INTEREST], ud[AROUSAL]]
        for dus in (1999, -1999):
            bd = biorhythm(c, T0 + dus, T0, default_biorhythm(c))
            vals += [bd[JOY], bd[TRUST], bd[INTEREST]]
        ci = circ_new(c)
        ci.pa = ci.sa = c.inp("1.0")
        vals += [alertness(c, ci, T0 + i * 3600 * US) for i in range(24)]
        vals += [belief_reinforce(c, c.inp(v)) for v in ("1.5", "-0.5")]
        h = FNV_BASIS
        for v in vals:
            h = fold(h, c.word(v))
        out.append(f"{c.name}=n{len(vals)}:h:{h:016x}:" + ",".join(map(str, r)))
    return [("", "bounds damping(new 0,0, its fields read; fields -1,-1 and 150,2000; dt 0) half-life(0,-1) "
                 "stress(0.99 and 0.5, all in) energy(tau 0; exertion 1.5,-0.5, and -0.5 from e 0.5, "
                 "fitness,fatigue 1; fitness,fatigue 6,-1 and -1,6) flow(thresholds 1.5,-1.5; floor 0.8 over "
                 "ceiling 0.2) rates(1.5,-0.5: relationship, growth, preference, seasonal sensitivity) "
                 "period(0.5,0,-1) biorhythm(epoch +-1999us) alertness(amplitudes 1.0) conviction(1.5,-0.5)"),
            ("x", " ".join(out))]


def case_relationship(aff, trust, cap):
    """`Relationship::decay` at the default rate (relationship.rs:69) until both values stop (or the cap)."""
    ctxs = contexts()
    rels = [[c.inp(aff), c.inp(trust)] for c in ctxs]
    rates = [relationship_new(c)[2] for c in ctxs]
    stop = [0, 0, 0, 0]
    tr = Track(ctxs, 0)
    for i in range(cap):
        for j, (c, rel) in enumerate(zip(ctxs, rels)):
            prev = list(rel)
            relationship_decay(c, rel, rates[j])
            if not stop[j] and c.same(prev[0], rel[0]) and c.same(prev[1], rel[1]):
                stop[j] = i + 1
        tr.frame(i, rels)
    st = " ".join(f"{c.name}={s or '-'}" for c, s in zip(ctxs, stop))
    return [("", f"relationship affinity={aff} trust={trust} ticks={cap} stopped {st} "
                 f"aff32={tok32(rels[0][0])} trust32={tok32(rels[0][1])}")] + tr.lines(())


def case_growth(amount, cap):
    """`apply_pressure` then `decay` each tick at the default rate (growth.rs:41); the first tick `apply_growth`'s test
    passes at the default threshold 3.0 (:40)."""
    ctxs = contexts()
    gs = [growth_new(c) for c in ctxs]
    ps = [g[0] for g in gs]
    amounts = [c.inp(amount) for c in ctxs]
    hit = [0, 0, 0, 0]
    tr = Track(ctxs, 0)
    for i in range(cap):
        for j, (c, p) in enumerate(zip(ctxs, ps)):
            growth_pressure(c, p, 0, amounts[j])
            growth_decay(c, p, gs[j][2])
            if not hit[j] and growth_shifts(c, p, 0, gs[j][1]):
                hit[j] = i + 1
        tr.frame(i, ps)
    st = " ".join(f"{c.name}={h or '-'}" for c, h in zip(ctxs, hit))
    return [("", f"growth amount={amount} ticks={cap} shift {st} p32={tok32(ps[0][0])}")] + tr.lines(())


def case_pref_decay(v0, rate, cap):
    """`PreferenceStore::decay` on one single-exposure entry: the tick `retain` drops it."""
    ctxs = contexts()
    ents = [[c.inp(v0), 1] for c in ctxs]
    rates = [c.inp(rate) for c in ctxs]
    gone = [0, 0, 0, 0]
    for i in range(cap):
        for j, (c, ent) in enumerate(zip(ctxs, ents)):
            if not gone[j] and not pref_decay(c, ent, rates[j]):
                gone[j] = i + 1
        if all(gone):
            break
    st = " ".join(f"{c.name}={g or '-'}" for c, g in zip(ctxs, gone))
    return [("", f"preference decay valence={v0} rate={rate} removed {st}")]


def case_pref_learn(lo, hi, ns, seed):
    """`record_outcome` for one tag, seeded outcomes uniform in [lo, hi]: the valence against the exact running mean
    of each tier's own outcomes (the update with α = 1/(1 + n) is that mean exactly, and the mean never leaves
    [−1, 1]; Fraction)."""
    rng = Rng(seed)
    b32, b64 = B32(), B64()
    e32, e64 = pref_new(b32), pref_new(b64)
    s32 = s64 = Fraction(0)
    out, n = [], 0
    for target in ns:
        while n < target:
            o = rng.uniform(lo, hi)
            o32, o64 = b32.inp(o), b64.inp(o)
            pref_update(b32, e32, o32)
            pref_update(b64, e64, o64)
            s32 += Fraction(o32)
            s64 += Fraction(o64)
            n += 1
        m32, m64 = s32 / n, s64 / n
        out.append(f"n={n}:e32={tok64(float(Fraction(e32[0]) - m32))},e64={tok64(float(Fraction(e64[0]) - m64))},"
                   f"v32={tok32(e32[0])},v64={tok64(e64[0])}")
    return [("", f"preference learning outcomes=U[{lo},{hi}] " + " ".join(out))]


def case_belief(reinforce, cap):
    """`reinforce` `reinforce` times from a new belief: the first tick the conviction stops ('-': it never does; the
    exact runs never stop) and the value; then `challenge` from there until the conviction is the floor."""
    ctxs = contexts()
    out = []
    for c in ctxs:
        v, stop = belief_new(c), "-"
        for i in range(reinforce):
            w = belief_reinforce(c, v)
            if stop == "-" and c.same(w, v):
                stop = str(i + 1)
            v = w
        top, j = v, 0
        while j < cap and not c.same(v, c.k.CONVICTION_FLOOR):
            v = belief_challenge(c, v)
            j += 1
        out.append(f"{c.name}=stop{stop}:{tok64(c.f64(top))},floor@{j}")
    return [("", f"belief reinforce={reinforce} " + " ".join(out))]


def signal_tick(c, st, now):
    """secureyeoman's `signal_tick` (personality.rs:160–201): decay, stress, energy (from the mood's exertion),
    circadian alertness, flow, classify. Its labels: MoodState, StressLevel, EnergyLevel, FlowPhase."""
    apply_decay(c, st["mood"], now)
    stress_tick(c, st["stress"], st["mood"].m)
    energy_tick(c, st["energy"], exertion_from_mood(c, st["mood"].m))
    a = alertness(c, st["circ"], now)
    flow_tick(c, st["flow"], st["mood"].m, st["energy"].e, a)
    return a


def case_signal(n, seed):
    """`signal_tick` at irregular Δt (uniform 1–119 s), each preceded with probability 1/4 by a sentiment burst: 1 to 3
    `stimulate` calls 1 µs apart (a seeded emotion, intensity uniform in [−0.6, 0.6])."""
    ctxs = contexts()
    rng = Rng(seed)
    plan, now = [], T0
    for _ in range(n):
        now += rng.int(1, 119) * US + rng.int(0, US - 1)
        burst = [(rng.int(0, 5), rng.uniform(-0.6, 0.6)) for _ in range(rng.int(1, 3))] if rng.int(0, 3) == 0 else []
        plan.append((now, burst))
        now += len(burst)
    sts = [{"mood": mood_new(c, T0), "stress": stress_new(c),
            "energy": energy_new(c), "circ": circ_new(c), "flow": flow_new(c)} for c in ctxs]
    tr = Track(ctxs, 4)
    for i, (t, burst) in enumerate(plan):
        vals, labs = [], []
        for c, st in zip(ctxs, sts):
            for j, (e, x) in enumerate(burst):
                stimulate_at(c, st["mood"], e, c.inp(x), t + j)
            a = signal_tick(c, st, t + len(burst))
            m, s, en, fl = st["mood"].m, st["stress"], st["energy"], st["flow"]
            vals.append(list(m) + [s.load, en.e, en.fit, en.fat, a, fl.acc])
            labs.append((classify(c, m), stress_level(c, s), energy_level(c, en), fl.phase))
        tr.frame(i, vals, list(zip(*labs)))
    span = (plan[-1][0] - T0) // US
    return [("", f"signal_tick ticks={n} span={span}s bursts={sum(1 for _, b in plan if b)}")] + \
        tr.lines(("state", "stress", "energy", "flow"))


# ── the cases ──

def case_list():
    """[(id, quick, fn, args)] in record order."""
    cs = []

    def add(fam, quick, fn, *args):
        n = sum(1 for c in cs if c[0].startswith(f"P6-{fam:02d}.")) + 1
        cs.append((f"P6-{fam:02d}.{n:02d}", quick, fn, args))

    for h in H_SECS:
        add(1, True, case_lost, h)
        for us in DT_US:
            add(1, True, case_factor, h, us, True)
    for h, us, quick, zero in (("300.0", 16667, False, True), ("300.0", 1000, False, False),
                               ("60.0", 1000, False, False), ("3600.0", 16667, False, False),
                               ("3600.0", 1_000_000, True, True), ("86400.0", 16667, False, False),
                               ("86400.0", 1_000_000, False, False), ("86400.0", 1000, True, False)):
        for m0, b in (("0.8", "0.3"), ("-0.9", "-0.2")) + ((("0.8", "0.0"),) if zero else ()):
            add(2, quick and b != "0.0", case_stall, h, us, m0, b, 10_000_000)
    base_a = ("0.1", "-0.05", "0.08", "0.02", "-0.06", "0.03")
    base_b = ("0.15", "0.0", "0.0", "0.0", "0.0", "0.0")
    add(3, True, case_mood, "300.0", 60, 1200, 120, base_a, SEED6 + 3001)
    add(3, False, case_mood, "300.0", 60, 216_000, 120, base_a, SEED6 + 3002)
    add(3, False, case_mood, "3600.0", 60, 216_000, 120, base_b, SEED6 + 3003)
    add(3, False, case_mood, "86400.0", 1, 86_400, 120, base_a, SEED6 + 3004)
    add(4, True, case_damp, "0.3", "1.0", Fraction(1, 60), 20, 40_000, SEED6 + 4001)
    add(4, True, case_damp, "0.3", "1000.0", Fraction(1), 4, 40_000, SEED6 + 4002)
    i = 2
    for zeta, omega in (("0.3", "1.0"), ("1.0", "1.0"), ("2.0", "1.0"), ("0.01", "1.0"), ("0.3", "30.0"),
                        ("0.3", "1000.0")):
        for dt in (Fraction(1, 240), Fraction(1, 60), Fraction(1, 30), Fraction(1, 10), Fraction(1), Fraction(10)):
            i += 1
            add(4, False, case_damp, zeta, omega, dt, 600, 40_000, SEED6 + 4000 + i)
    zs = ("0.1", "0.25", "0.3", "0.5", "1.0", "2.0")
    os_ = ("0.5", "1.0", "1.5", "2.0", "3.0", "5.0", "6.0", "10.0", "12.0", "30.0")
    add(5, True, case_plans, ("0.3",), ("1.0", "3.0", "6.0"), 240, 1)
    add(5, False, case_plans, zs, os_, 2400, 1)
    add(5, False, case_plans, (), (), 2400, 1, len(zs) * len(os_), SEED6 + 5003)
    add(5, True, case_plans, (), (), 2400, 10, 6, SEED6 + 5004)
    epoch = t_utc(2026, 1, 1)
    add(6, True, case_rhythm, "ultradian", T0, 60 * US, 360, epoch)
    add(6, True, case_rhythm, "seasonal", t_utc(2028, 1, 1, 12), 86400 * US, 366, epoch)
    add(6, True, case_feedback, T0, 60 * US, 120, epoch)
    add(6, False, case_rhythm, "ultradian", T0, 60 * US, 2880, epoch)
    add(6, False, case_rhythm, "ultradian", t_utc(2100, 6, 21, 12), 60 * US, 2880, epoch)
    add(6, False, case_rhythm, "biorhythm", epoch, 3600 * US, 8760, epoch)
    add(6, False, case_rhythm, "biorhythm", epoch + 3652 * 86400 * US, US, 3600, epoch)
    add(6, False, case_rhythm, "apply", T0, 60 * US, 2880, epoch)
    add(6, False, case_feedback, t_utc(2026, 12, 21, 0), 60 * US, 200, epoch)
    add(6, True, case_rhythm, "biorhythm", epoch, 3600 * US, 240, epoch)
    add(7, True, case_circadian, CHRONOTYPES, ("-20.0", "-14.0", "-5.5", "0.0", "5.75", "14.0", "20.0"), T0, 3661 * US,
        48)
    add(7, False, case_circadian, CHRONOTYPES, ("-14.0", "-5.5", "0.0", "5.75", "14.0"), T0, 60 * US, 2880)
    add(8, True, case_energy, "drain", 60, 0)
    add(8, True, case_energy, "ramp", 1000, 0)
    add(8, False, case_energy, "seeded", 100_000, SEED6 + 8003)
    add(9, True, case_stress, 1000, SEED6 + 9001)
    add(9, False, case_stress, 100_000, SEED6 + 9002)
    add(10, True, case_flow, 20, 100, 200)
    add(10, True, case_thresholds)
    add(10, True, case_bounds)
    add(11, True, case_relationship, "0.8", "0.9", 2000)
    add(11, False, case_relationship, "0.8", "0.9", 12_000)
    add(11, True, case_growth, "0.16", 400)
    add(11, False, case_growth, "0.158", 2000)
    add(11, False, case_growth, "0.1579", 4000)
    add(11, True, case_pref_decay, "0.5", "0.01", 2000)
    add(11, True, case_pref_decay, "0.5", "0.05", 2000)
    add(11, True, case_pref_learn, -0.2, 1.0, (1000, 10_000), SEED6 + 11006)
    add(11, False, case_pref_learn, -0.2, 1.0, (1000, 10_000, 100_000, 1_000_000), SEED6 + 11007)
    add(11, False, case_pref_learn, -1.0, 1.0, (1000, 10_000, 100_000, 1_000_000), SEED6 + 11008)
    add(11, True, case_belief, 400, 200)
    add(12, True, case_signal, 360, SEED6 + 12001)
    add(12, False, case_signal, 10_080, SEED6 + 12002)
    return cs


def run_case(cid, quick, fn, args):
    tag = "quick" if quick else "all"
    return [f"{cid}{suffix} {tag} {text}" for suffix, text in fn(*args)]


def compute(all_cases, ids=None, verbose=False):
    out = []
    for cid, quick, fn, args in case_list():
        if (quick or all_cases) and (ids is None or cid in ids):
            t = time.monotonic()
            out += run_case(cid, quick, fn, args)
            if verbose:
                print(f"p6_drift: {cid} {time.monotonic() - t:.1f} s", file=sys.stderr)
    return out


HEADER = [
    "# Probe P6's record: bhava 2.1.0's formulas in binary32 (B32, the f32 tier), binary64 (B64) and exact (X32, X64;",
    "# Q32, Q64, Q0) arithmetic. GENERATED by `python3 -I -B scripts/p6_drift.py --record`; never edited by hand.",
    "# `--check` holds the quick lines and the digest below (every gate), `--check --all` every line (by hand).",
]
DIGEST = "# sha256 of the case lines: "


def body_digest(body):
    """The sha256 of the record's case lines (each with its LF): --check holds an `all` line it does not recompute to
    it, so a line edited by hand fails every gate."""
    return hashlib.sha256("".join(ln + "\n" for ln in body).encode("utf-8")).hexdigest()


def read_record(path=EXPECTED):
    """(header lines, case lines) of the record."""
    text = path.read_text(encoding="utf-8")
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    head = [ln for ln in lines if ln.startswith("#")]
    body = [ln for ln in lines if not ln.startswith("#")]
    return head, body


def compare(head, body, got, all_cases, cases):
    """The record (its header lines and case lines) against the case list [(id, quick)] and the lines computed now
    (the quick cases', or every case's with all_cases): the problems found, [] when it holds."""
    problems = []
    if head != HEADER + [DIGEST + body_digest(body)]:
        problems.append(f"{EXPECTED_REL}'s header or its case lines' digest is not what --record wrote")
    quick = dict(cases)
    rec_ids, want = [], []
    for ln in body:
        m = re.fullmatch(r"(P6-\d\d\.\d\d)[a-z]? (quick|all) \S.*", ln)
        if not m:
            problems.append(f"a record line of no case's form: {ln[:60]!r}")
            continue
        if m.group(1) in quick and quick[m.group(1)] != (m.group(2) == "quick"):
            problems.append(f"{m.group(1)}: recorded as {m.group(2)}, which the case list does not say")
        if not rec_ids or rec_ids[-1] != m.group(1):
            rec_ids.append(m.group(1))
        if all_cases or m.group(2) == "quick":
            want.append(ln)
    ids = [cid for cid, _ in cases]
    if rec_ids != ids:
        problems.append(f"the record's cases ({len(rec_ids)}) are not the case list's ({len(ids)}), in order")
    if got != want:
        gi = {ln.split(" ", 1)[0]: ln for ln in got}
        wi = {ln.split(" ", 1)[0]: ln for ln in want}
        for key in sorted(set(gi) | set(wi)):
            if gi.get(key) != wi.get(key):
                problems.append(f"{key}: computed {gi.get(key, '(none)')!r}, recorded {wi.get(key, '(none)')!r}")
    return problems


def check(all_cases):
    t0 = time.monotonic()
    mode = "--check --all" if all_cases else "--check"
    try:
        head, body = read_record()
    except (OSError, UnicodeDecodeError) as e:
        print(f"p6_drift {mode}: FAILED: cannot read {EXPECTED_REL}: {e}")
        return 1
    cases = [(cid, quick) for cid, quick, _, _ in case_list()]
    try:
        got = compute(all_cases)
    except Exception as e:          # a case that cannot run (Python's float division by zero raises) fails the check
        print(f"p6_drift {mode}: FAILED: a case raised {type(e).__name__}: {e} ({time.monotonic() - t0:.1f} s)")
        return 1
    problems = compare(head, body, got, all_cases, cases)
    for p in problems:
        print(f"p6_drift {mode}: FAILED: {p}")
    if problems:
        print(f"p6_drift {mode}: FAILED ({len(problems)} problems; {time.monotonic() - t0:.1f} s)")
        return 1
    print(f"p6_drift {mode}: ok ({len(got)} {'' if all_cases else 'quick '}lines of {len(cases)} cases as recorded; "
          f"MPFR {mpfr_ref.VERSION}; {time.monotonic() - t0:.1f} s)")
    return 0


def record():
    t0 = time.monotonic()
    lines = compute(True, verbose=True)
    EXPECTED.write_text("\n".join(HEADER + [DIGEST + body_digest(lines)] + lines) + "\n", encoding="utf-8")
    print(f"p6_drift --record: wrote {EXPECTED_REL} ({len(lines)} lines; {time.monotonic() - t0:.1f} s)")
    return 0


# ── --report: ADR 012's tables from the record ──

def _f(tok):
    return mpfr_ref.from_bits(int(tok[2:], 16)) if tok.startswith("f:") else mpfr_ref.from_bits32(int(tok[2:], 16))


def _kv(line):
    return dict(m.groups() for m in re.finditer(r"(\S+?)=(\S+)", line))


def _e(x):
    return "0" if x == 0 else f"{x:+.1e}".replace("e-0", "e-").replace("e+0", "e")


def _cell(kv, kw):
    """A Table 1 cell: **lost**, the signed error where the window is one Δt, else ± its largest |error|."""
    if kv["lost"] == "1":
        return "**lost**"
    if kw["window"] == "+-0us":
        return _e(_f(kv["e32"]))
    return "±" + _e(max(abs(_f(kw["e32min"])), abs(_f(kw["e32max"])), abs(_f(kv["e32"])))).lstrip("+")


def _errs(rest):
    """A Track case's largest errors, in PAIRS' order (from its `e` line)."""
    kv = _kv(rest)
    return [_f(kv[p].split("@")[0]) for p in PAIRS]


def _flips(rest):
    """A Track case's flips: {label: [counts in PAIRS' order]}."""
    return {name: [int(x.split("@")[0]) for x in val.split(",")] for name, val in _kv(rest).items()}


def report():
    """ADR 012's tables from the record: Table 1 (P6-01) and a row per Track case (largest errors and flips), decimal
    figures rendered from the recorded bits; the other cases' lines follow as recorded."""
    _, body = read_record()
    by = {}
    for ln in body:
        cid, _tag, rest = ln.split(" ", 2)
        by[cid] = rest
    out = ["Table 1: the f32 tier's factor, relative error against exact at Δt; ± the largest |error| over",
           "Δt ± Δt/64 where that window holds more than one Δt.", "",
           "| half-life | lost at Δt ≤ | " + " | ".join(f"{u:,} µs" for u in DT_US) + " |",
           "|" + "---|" * (len(DT_US) + 2)]
    i, worst64 = 1, 0.0
    for h in H_SECS:
        row = [f"{float(h):g} s", _kv(by[f"P6-01.{i:02d}"])["lost32"].replace("us", " µs")]
        i += 1
        for _ in DT_US:
            kv, kw = _kv(by[f"P6-01.{i:02d}"]), _kv(by[f"P6-01.{i:02d}w"])
            worst64 = max(worst64, abs(_f(kw["e64max"])), abs(_f(kv["e64"])))
            row.append(_cell(kv, kw))
            i += 1
        out.append("| " + " | ".join(row) + " |")
    out += ["", f"The f64 tier's largest |relative error| in Table 1 and its windows: {worst64:.1e}.", "",
            "Track cases: the largest |error| (B32 − X32, B64 − X64, B32 − B64, X32 − X64) and the flips "
            "(B32 ≠ X32 / B64 ≠ X64 / X32 ≠ X64 / B32 ≠ B64).", "",
            "| case | setting | f32 tier | f64 tier | f32 − f64 | inputs | flips |", "|---|---|---|---|---|---|---|"]
    for cid in by:
        if cid + "e" in by and cid + "h" in by:
            e = _errs(by[cid + "e"].split(" ", 1)[1])
            fl = _flips(by[cid + "f"].split(" ", 1)[1]) if cid + "f" in by else {}
            fs = "; ".join(f"{k} {'/'.join(map(str, v))}" for k, v in fl.items()) or "—"
            out.append(f"| {cid} | {by[cid]} | {e[0]:.1e} | {e[1]:.1e} | {e[3]:.1e} | {e[2]:.1e} | {fs} |")
    out += ["", "The other cases, as recorded:", ""]
    for cid, rest in by.items():
        base = cid.rstrip("abcdefghijklmnopqrstuvwxyz")
        if not cid.startswith("P6-01") and base + "h" not in by:
            out.append(f"- {cid} {rest}")
    print("\n".join(out))
    return 0


# ── the self-test ──
# (marker above: the mutants replace text before it.)

MUTANTS = (
    ("B32 add unrounded", "    def add(self, a, b): return r32(a + b)\n", "    def add(self, a, b): return a + b\n",
     "P6-T.damp"),
    ("narrow skipped", "    def narrow(self, d): return r32(d)                 # `as f32`",
     "    def narrow(self, d): return d                      # `as f32`", "P6-T.factor"),
    ("blend's operations each rounded", "return [c.mix(m[e], o[e], t) for e in range(len(m))]",
     "return [c.add(m[e], c.mul(c.sub(o[e], m[e]), t)) for e in range(len(m))]", "P6-T.signal"),
    ("X at 53 bits", "PREC = 256\n", "PREC = 53\n", "P6-T.factor"),
    ("accel order changed", "accel = c.sub(c.mul(c.mul(c.mul(c.k.DA_TWO1, zeta), omega), d.v), "
     "c.mul(c.mul(omega, omega), d.x))", "accel = c.sub(c.mul(c.mul(c.k.DA_TWO1, zeta), c.mul(omega, d.v)), "
     "c.mul(c.mul(omega, omega), d.x))", "P6-T.damp"),
    ("the sub-step cap doubled", "c.ceil(c.div(dt, h_max)), c.k.DC_ONE, c.i2f(MAX_SUBSTEPS))",
     "c.ceil(c.div(dt, h_max)), c.k.DC_ONE, c.i2f(2 * MAX_SUBSTEPS))", "P6-T.cap"),
    ("flow enters past the threshold only", "if c.ge(s.acc, entry):", "if c.gt(s.acc, entry):", "P6-T.flow"),
    ("elapsed in whole ms", "elapsed = c.ddiv(c.i2d(now - s.last), c.k.US_PER_S)",
     "elapsed = c.ddiv(c.i2d((now - s.last) // 1000 * 1000), c.k.US_PER_S)", "P6-T.signal"),
    ("f32 exp unrounded", "self._memo[k] = _mp(mpfr_ref.expf, a)", "self._memo[k] = _mp(mpfr_ref.exp, a)",
     "P6-T.energy"),
    ("X32 on binary64 literals and inputs", "self._fmt = mpfr_ref._F32 if width == 32 else mpfr_ref._F64\n        "
     "self.k = Lits(self)\n\n    def _op2", "self._fmt = mpfr_ref._F64\n        self.k = Lits(self)\n\n    def _op2",
     "P6-T.mood"),
    ("X32 on binary64 draws", "    def rin(self, v): return r32(v) if self.width == 32 else float(v)\n",
     "    def rin(self, v): return float(v)\n", "P6-T.signal"),
    ("the closed form a tick late", "y = xc.ddiv(xc.dneg(xc.dmul(xc.i2d(k),",
     "y = xc.ddiv(xc.dneg(xc.dmul(xc.i2d(k + 1),", "P6-T.stall"),
    ("the stall's previous state read late",
     "        prev = s.m[0]\n        now += us\n        apply_decay(c, s, now)\n",
     "        now += us\n        apply_decay(c, s, now)\n        prev = s.m[0]\n", "P6-T.stall"),
    ("the range never widened", "        if _NARROWED[0]:\n            _wide()\n        r = HP()\n        f(r.a, a.a, "
     "b.a, 0)", "        r = HP()\n        f(r.a, a.a, b.a, 0)", "P6-T.range"),
    ("classify's dominant from the last tie", "        if c.gt(v, bv):\n", "        if c.ge(v, bv):\n", "P6-T.tie"),
    ("Track drops the f64 pair", "abs(x64.err(v1[j], v3[j]))", "0.0", "P6-T.mood"),
    ("flow's frustration test strict", "c.le(m[FRUSTRATION], t_fru)", "c.lt(m[FRUSTRATION], t_fru)", "P6-T.thresholds"),
    ("stress's elevated test strict", "return 1 if c.ge(s.load, c.k.ST_ELEV) else 0",
     "return 1 if c.gt(s.load, c.k.ST_ELEV) else 0", "P6-T.thresholds"),
    ("growth's threshold test strict", "    return c.ge(c.abs(p[i]), th)", "    return c.gt(c.abs(p[i]), th)",
     "P6-T.thresholds"),
    ("preference's 0.01 cut strict", "return c.ge(c.abs(ent[0]), k.PR_CUT) or",
     "return c.gt(c.abs(ent[0]), k.PR_CUT) or", "P6-T.thresholds"),
    ("preference's exposure test strict", "or ent[1] >= 2", "or ent[1] > 2", "P6-T.thresholds"),
    ("is_settled's position test non-strict", "c.lt(c.abs(d.x), th)", "c.le(c.abs(d.x), th)", "P6-T.thresholds"),
    ("is_settled's velocity test non-strict", "c.lt(c.abs(d.v), th)", "c.le(c.abs(d.v), th)", "P6-T.thresholds"),
    ("blend's t unclamped", "t = c.k.BL_NAN if c.isnan(t) else clamp(c, t, c.k.BL_LO, c.k.BL_HI)",
     "t = c.k.BL_NAN if c.isnan(t) else t", "P6-T.thresholds"),
    ("the UTC offset unclamped", "off = clamp(c, s.off, k.CI_OLO, k.CI_OHI) if c.isfinite(s.off) else k.CI_ONAN",
     "off = s.off", "P6-T.circ"),
    ("EarlyBird's shift without its minus", '("CI_EARLY", "circadian", 63, "2.0", 32, True)',
     '("CI_EARLY", "circadian", 63, "2.0", 32, False)', "P6-T.circ"),
    ("the seasonal sensitivity unclamped", "sens = clamp_or(c, sens, k.RH_SC0, k.RH_SC1, k.RH_SCN)",
     "sens = k.RH_SCN if c.isnan(sens) else sens", "P6-T.bounds"),
    ("energy's fitness unclamped", "s.fit = clamp_or(c, s.fit, k.EN_C0F, k.EN_C5F, k.EN_CNF)",
     "s.fit = k.EN_CNF if c.isnan(s.fit) else s.fit", "P6-T.bounds"),
    ("flow's arousal floor and ceiling unordered", "t_afl, t_ace = rmin(c, floor, ceiling), rmax(c, floor, ceiling)",
     "t_afl, t_ace = floor, ceiling", "P6-T.bounds"),
    ("stress's branch test non-strict", "if c.gt(si, k.ST_T1):", "if c.ge(si, k.ST_T1):", "P6-T.thresholds"),
    ("energy's drain test non-strict", "if c.gt(exertion, k.EN_DR):", "if c.ge(exertion, k.EN_DR):", "P6-T.thresholds"),
    ("step's dt guard strict", "c.le(dt, c.k.DS_ZERO)", "c.lt(dt, c.k.DS_ZERO)", "P6-T.bounds"),
    ("effective_period's guard strict", "c.le(p, c.k.RH_EP0)", "c.lt(p, c.k.RH_EP0)", "P6-T.bounds"),
    ("the seeded plan grid a pair short", "        for _ in range(seeded):\n", "        for _ in range(seeded - 1):\n",
     "P6-T.plans"),
    ("the record's digest unchecked", "if head != HEADER + [DIGEST + body_digest(body)]:",
     "if head[:len(HEADER)] != HEADER:", "P6-T.record"),
    ("the record's tags unchecked", "if m.group(1) in quick and quick[m.group(1)] != (m.group(2) == \"quick\"):",
     "if False:", "P6-T.record"),
    ("the record's cases unchecked", "    if rec_ids != ids:\n", "    if False:\n", "P6-T.record"),
)


def _tiny_range(ns):
    """An exact result past binary64's exponent range, right after an mpfr_ref call narrowed MPFR's range."""
    x = ns.X(64)
    ns.B32().dpow(2.0, -1.0)
    y = x.mul(x.dpow(ns.hp_of(2.0), ns.hp_of(-1100.0)), ns.hp_of(math.ldexp(1.0, 100)))
    return [("", ns.tok64(x.f64(y)))]


# compare()'s scenarios: (name, the record's case lines and the computed lines from the synthetic ones, whether its
# digest line is the one --record wrote for the original lines (a hand edit) rather than for these (a record written by
# --record from another case list or model), whether the header's text is changed, whether compare must fail).
RECORD_CASES = (
    ("as recorded", lambda b, g: (b, g), False, False, False),
    ("an all line edited by hand", lambda b, g: (b[:2] + [b[2] + "x"] + b[3:], g), True, False, True),
    ("a quick line differs", lambda b, g: (b, g[:-1] + [g[-1] + "x"]), False, False, True),
    ("a case missing", lambda b, g: (b[:-1], g[:-1]), False, False, True),
    ("a case's tag changed", lambda b, g: (b[:3] + [b[3].replace(" all ", " quick ")] + b[4:],
                                           g[:1] + [b[3].replace(" all ", " quick ")] + g[1:]), False, False, True),
    ("the header changed", lambda b, g: (b, g), False, True, True),
    ("a line of no form", lambda b, g: (b + ["P6-99.01 quick"], g), False, False, True),
)


def _tiny_record(ns):
    """compare() on synthetic records: each scenario's outcome, 'ok' when it holds or fails as it must."""
    cases = [("P6-01.01", True), ("P6-01.02", False), ("P6-01.03", False), ("P6-02.01", True)]
    body = ["P6-01.01 quick a=1", "P6-01.02 all b=2", "P6-01.02w all c=3", "P6-01.03 all d=4", "P6-02.01 quick e=5"]
    got = [ln for ln in body if " quick " in ln]
    out = []
    for name, f, old_digest, bad_header, must_fail in ns.RECORD_CASES:
        b, g = f(body, got)
        head = (["# x"] if bad_header else ns.HEADER[:1]) + ns.HEADER[1:]
        head = head + [ns.DIGEST + ns.body_digest(body if old_digest else b)]
        n = len(ns.compare(head, b, g, False, cases))
        out.append(("", f"{name}: {'ok' if (n > 0) == must_fail else 'WRONG'}"))
    return out


def _tiny(ns):
    """The mutants' small sessions, run in module namespace ns: {name: lines}."""
    tiny = {
        "P6-T.mood": lambda: ns.case_mood("300.0", 60, 240, 30, ("0.1", "-0.05", "0.08", "0.02", "-0.06", "0.03"),
                                          ns.SEED6 + 1),
        "P6-T.factor": lambda: ns.case_factor("300.0", 16667, False) + ns.case_factor("86400.0", 1000, False),
        "P6-T.damp": lambda: ns.case_damp("0.3", "3.0", Fraction(1, 60), 2, 1000, ns.SEED6 + 2),
        "P6-T.cap": lambda: ns.case_damp("0.3", "1000.0", Fraction(10), 10, 3000, ns.SEED6 + 3),
        "P6-T.flow": lambda: ns.case_flow(98, 100, 40),
        "P6-T.signal": lambda: ns.case_signal(12, ns.SEED6 + 4),
        "P6-T.energy": lambda: ns.case_energy("ramp", 20, 0),
        "P6-T.stress": lambda: ns.case_stress(40, ns.SEED6 + 5),
        "P6-T.stall": lambda: ns.case_stall("3600.0", 1_000_000, "0.8", "0.3", 100_000),
        "P6-T.range": lambda: _tiny_range(ns),
        "P6-T.tie": lambda: [("", str(ns.mv_dominant(ns.B32(), [0.5, -0.5, 0.25, 0.0, 0.0, 0.0])))],
        "P6-T.record": lambda: _tiny_record(ns),
        "P6-T.thresholds": lambda: ns.case_thresholds(),
        "P6-T.bounds": lambda: ns.case_bounds(),
        "P6-T.circ": lambda: ns.case_circadian(("EarlyBird", "Neutral"), ("-20.0", "20.0"), ns.T0, 3661 * ns.US, 6),
        "P6-T.plans": lambda: ns.case_plans((), (), 240, 40, 2, ns.SEED6 + 6),
    }
    return tiny


def _checks():
    """The self-test's checks of this module (each raises AssertionError): (name, count)."""
    done = []
    rng = Rng(SEED6 + 99)
    b32, b64, x64 = B32(), B64(), X(64)

    # 1. The binary contexts against exact rounding (mpfr_ref._round_exact), binary32 and binary64 pairs, normal,
    # subnormal and far apart; Python's binary64 arithmetic is correctly rounded, so B64 is its own check of the rule.
    n = 0
    for _ in range(3000):
        a = r32(rng.log_uniform(-46, 38) * (1 if rng.int(0, 1) else -1))
        b = r32(rng.log_uniform(-46, 38) * (1 if rng.int(0, 1) else -1))
        if a == 0.0 or b == 0.0:
            continue
        for op, q in ((b32.add, Fraction(a) + Fraction(b)), (b32.sub, Fraction(a) - Fraction(b)),
                      (b32.mul, Fraction(a) * Fraction(b)), (b32.div, Fraction(a) / Fraction(b))):
            want = mpfr_ref._round_exact(q, mpfr_ref._F32)
            got = op(a, b)
            assert got == want or (math.isinf(got) and math.isinf(want) and got == want), (op.__name__, a, b)
            n += 1
        d = rng.log_uniform(-300, 300)
        assert b32.narrow(d) == mpfr_ref._round_exact(Fraction(d), mpfr_ref._F32), d
        assert b64.add(d, a) == mpfr_ref._round_exact(Fraction(d) + Fraction(a), mpfr_ref._F64)
        n += 2
    for x in (2.0, 3.0, 0.5, 1e-30, 6.0, 2.0 ** -140):
        r = b32.sqrt(r32(x))
        lo, hi = Fraction(mpfr_ref.from_bits32(mpfr_ref.f32_bits(r) - 1)), Fraction(mpfr_ref.from_bits32(
            mpfr_ref.f32_bits(r) + 1))
        q = Fraction(r32(x))
        assert ((lo + Fraction(r)) / 2) ** 2 <= q <= ((hi + Fraction(r)) / 2) ** 2, x
        n += 1
    for nn in (0, 1, 6, 16777217, -16777219, 2 ** 53 + 1):
        assert b32.i2f(nn) == mpfr_ref._round_exact(Fraction(nn), mpfr_ref._F32)
        n += 1
    done.append(("binary ops against exact rounding", n))

    # 2. The exact context: + − × ÷ against Fraction, and exp, pow, sin, cos rounded to binary64 against mpfr_ref's
    # correctly rounded binary64 (a 256-bit result rounded once more differs only at a binary64 midpoint).
    n = 0
    for _ in range(1500):
        a, b = rng.log_uniform(-30, 30), -rng.log_uniform(-30, 30)
        ha, hb = hp_of(a), hp_of(b)
        for op, q in ((x64.add, Fraction(a) + Fraction(b)), (x64.sub, Fraction(a) - Fraction(b)),
                      (x64.mul, Fraction(a) * Fraction(b))):
            assert x64.f64(op(ha, hb)) == mpfr_ref._round_exact(q, mpfr_ref._F64)
            n += 1
        assert abs(Fraction(x64.f64(x64.div(ha, hb))) - Fraction(a) / Fraction(b)) <= abs(Fraction(a) / Fraction(
            b)) * Fraction(1, 2 ** 52)
        t = rng.uniform(-700, 700)
        assert x64.f64(x64.exp(hp_of(t))) == _mp(mpfr_ref.exp, t), t
        y = rng.uniform(-60, 60)
        assert x64.f64(x64.dpow(hp_of(2.0), hp_of(y))) == _mp(mpfr_ref.pow, 2.0, y), y
        s = rng.uniform(-3e6, 3e6)
        assert x64.f64(x64.dsin(hp_of(s))) == _mp(mpfr_ref.sin, s), s
        assert x64.f64(x64.dcos(hp_of(s))) == _mp(mpfr_ref.cos, s), s
        n += 5
    # the exponent range: after an mpfr_ref call narrows it to binary64's, an exact result below 2^-1074 survives.
    _mp(mpfr_ref.pow, 2.0, -1.0)
    tiny = x64.dpow(hp_of(2.0), hp_of(-1100.0))
    assert x64.f64(x64.mul(tiny, hp_of(2.0 ** 100))) == 2.0 ** -1000 and _get_emin() == _EMIN
    q32 = Q(0)
    assert q32.k.DH_HALF == Fraction(1, 2) and Q(32).k.CL_CALM == Fraction(r32(0.15)) and Q(64).k.CL_CALM == \
        Fraction(0.15)
    n += 3
    done.append(("exact ops against Fraction and mpfr_ref", n))

    # 3. The closed form against the exact steps: 1,000 ticks of apply_decay, to 2^-240.
    for h, us, m0, bb in (("300.0", 16667, "0.8", "0.3"), ("86400.0", 1_000_000, "-0.9", "-0.2")):
        s = Mood([x64.inp(m0)], [x64.inp(bb)], x64.dinp(h), 0)
        for k in range(1, 1001):
            apply_decay(x64, s, k * us)
        c = _closed(x64, x64.inp(m0), x64.inp(bb), x64.dinp(h), us, 1000)
        assert abs(x64.err2(s.m[0], c)) < 2.0 ** -240, (h, us)
    done.append(("closed form against 1,000 exact steps", 2))

    # 4. chrono's microseconds and milliseconds (rfc3339_ref's TimeDelta) against the integer times the sessions use.
    n = 0
    for _ in range(300):
        a = T0 + rng.int(-10 ** 13, 10 ** 13)
        b = a + rng.int(0, 10 ** 12)
        ta, tb = (a // US, a % US * 1000), (b // US, b % US * 1000)
        assert tm.sub(tb, ta).num_microseconds() == b - a
        assert tm.sub(ta, tb).num_milliseconds() == -((b - a) // 1000)       # toward zero
        assert tm.timestamp(ta) == a // US
        n += 3
    done.append(("chrono's TimeDelta against the integer times", n))

    # 5. The citations, from rustsrc's recorded facts with its text access disabled (rust-old/ unread).
    import spec_facts
    saved = rs._spec_text, rs._spec_rs
    if spec_facts.MODE == "":
        def refuse(*a):
            raise AssertionError("p6_drift read rust-old/ through rustsrc's text access")
        rs._spec_text = rs._spec_rs = refuse
    try:
        n = 0
        # Each cited line's float literals, as many times as the line writes each: LITS holds every one, once a row.
        # The facts record a literal's text, not its sign or its type.
        cited = collections.Counter((mod, line, raw) for _, mod, line, raw, _, _ in LITS)
        lines = {(mod, line) for mod, line, _ in cited}
        recorded = collections.Counter()
        for mod in sorted({mod for mod, _ in lines}):
            for ln, raw, _, _ in rs.float_literal_sites(mod):
                if (mod, ln) in lines:
                    recorded[(mod, ln, raw)] += 1
        for key in sorted(set(cited) | set(recorded)):
            assert cited[key] == recorded[key], \
                f"{key[0]}:{key[1]} writes {key[2]!r} {recorded[key]} times; LITS has {cited[key]} rows"
            n += 1
        names = [r[0] for r in LITS]
        assert len(set(names)) == len(names), "a LITS name twice"
        # A literal bound (or clamp_or default) of a recorded clamp or clamp_or call on a cited line, with its sign:
        # a LITS row of that line with that text and that unary minus.
        signed = collections.Counter((mod, line, raw, neg) for _, mod, line, raw, _, neg in LITS)
        calls = [(mod, c["line"], c["args"]) for mod in sorted({mod for mod, _ in lines})
                 for c in rs.clamp_call_sites(mod)]
        calls += [(c["module"], c["line"], c["args"]) for c in rs.clamp_or_calls()]
        want = collections.Counter()
        for mod, line, args in calls:
            if (mod, line) in lines:
                for a in args:
                    m = re.fullmatch(r"(-?)(\d[\d_]*\.[\d_]*(?:_?f(?:32|64))?|\d[\d_]*_?f(?:32|64))", a)
                    if m:
                        want[(mod, line, m.group(2), m.group(1) == "-")] += 1
        assert want, "no clamp bound on a cited line"
        for key in sorted(want):
            assert signed[key] >= want[key], \
                f"{key[0]}:{key[1]}'s clamp bound {'-' if key[3] else ''}{key[2]} is no LITS row of that sign"
            n += 1
        for name, mod, line, ty, src in CONSTS:
            items = {it["name"]: it for it in rs.const_items(mod)}
            it = items.get(name)
            assert it and (it["line"], it["ty"], it["src"]) == (line, ty, src), f"{name}: {mod}:{line}"
            n += 1
        assert int(dict((c[0], c[4]) for c in CONSTS)["MAX_SUBSTEPS"]) == MAX_SUBSTEPS
        fm = set(rs.float_method_sites())
        for meth, mod, line, _op in METHODS + tuple(m + ("",) for m in METHODS_NOT_MODELLED):
            assert (meth, mod, line) in fm, f"{meth} at {mod}:{line} is no recorded method site"
            n += 1
        mods = {m for _, m, _, _, _, _ in LITS} | {m for _, m, _, _ in METHODS}
        for meth, mod, line in fm:
            if mod in mods and mod != "types":
                assert (meth, mod, line) in {(a, b, c) for a, b, c, _ in METHODS} | set(METHODS_NOT_MODELLED), \
                    f"the recorded {meth} at {mod}:{line} is neither modelled nor listed as not modelled"
                n += 1
        tau = [c for c in rs.core_const_sites() if c[1] == "TAU"]
        assert tau and set(tau[0][3]) == {("circadian", 159), ("rhythm", 91), ("rhythm", 164), ("rhythm", 239)}
        n += 1
    finally:
        rs._spec_text, rs._spec_rs = saved
    done.append(("citations held to rustsrc's facts", n))

    # 6. The source: every LITS and CONSTS name used, the operations' call counts as METHODS lists them, no host
    # transcendental or `**` (the binary contexts' square root is math.sqrt, correctly rounded under IEEE 754).
    src = pathlib.Path(__file__).read_text(encoding="utf-8")
    model = src[src.index("# ── the model ──"):src.index("# ── end of the model ──")]
    trans = model[model.index("# ── helpers 2.1.0 calls"):]
    for name, *_ in LITS:
        assert re.search(rf"\bk\.{name}\b", trans), f"LITS {name} is used by no transcription"
    for name, _m, _l, ty, _s in CONSTS:
        use = rf"\bk\.{name}\b" if ty in ("f32", "f64") else rf"\b{name}\b"
        assert re.search(use, trans), f"CONSTS {name} is used by no transcription"
    for _, _, _, op in METHODS:
        want = sum(1 for m in METHODS if m[3] == op)
        assert len(re.findall(rf"\bc\.{op}\(", trans)) == want, f"c.{op}( calls are not METHODS' {want}"
    bad = re.findall(r"\bmath\.(?:exp|expm1|exp2|log|log1p|log2|log10|pow|sin|cos|tan|asin|acos|atan|atan2|sinh|cosh|"
                     r"tanh|cbrt|hypot|erf|erfc|gamma|lgamma)\b|\*\*|\bpow\(", model)
    assert not bad, f"a host transcendental or ** in the model: {bad}"
    done.append(("the source: literals and constants used, method counts, no host transcendental",
                 len(LITS) + len(CONSTS) + len(METHODS) + 1))

    # 7. Known values, held by name: this script's own figures (review recomputed the decay ones with Decimal at 80
    # digits; flow's are the sums of binary32's, binary64's and the decimal 0.1).
    ctxs = contexts()
    e32, _, _ = _rel(ctxs, _factors(ctxs, "300.0", 16667))
    assert f"{e32:.3e}" == "-9.361e-05", e32
    assert _factors(ctxs, "86400.0", 1000)[0] == 0.0 and _factors(ctxs, "86400.0", 3714)[0] == 0.0
    assert _factors(ctxs, "86400.0", 3715)[0] != 0.0
    fl = [_flow_entry(c, "0.100", 40) for c in (B32(), B64(), Q(32), Q(64), Q(0))]
    assert fl == [10, 11, 10, 10, 10], fl
    assert lost_limit(B32(), "300.0") == 12 and lost_limit(B64(), "300.0") == 0
    # the f64 tier's stall detection in a run of fixed length (P6-02's `until` run): at a 1 s half-life and Δt 1 s,
    # binary64's state stops moving at tick 54 of 200, a stall no P6-02 case reaches within the f32 tier's ticks.
    st = stall_run(b64, b64.dinp("1.0"), 1_000_000, b64.inp("0.8"), b64.inp("0.3"), 1000, until=200)
    assert st[:2] == (200, 54), st
    done.append(("known values", 7))

    # 8. The record's check (compare) on synthetic records: each scenario holds or fails as it must.
    rec = _tiny_record(sys.modules[__name__])
    assert all(t.endswith(": ok") for _, t in rec), rec
    done.append(("record scenarios", len(rec)))
    return done


def self_test():
    t0 = time.monotonic()
    fails = []
    try:
        done = _checks()
    except Exception as e:          # a check that fails, or cannot run, is a failure, never a traceback
        done, fails = [], [f"a check failed: {type(e).__name__}: {e}"]
    src = pathlib.Path(__file__).read_text(encoding="utf-8")
    code, mark, rest = src.partition("\n" + SELF_TEST_MARK)
    if not mark:
        fails.append("the self-test's marker line is missing")
    me = sys.modules[__name__]
    base = _tiny(me)
    try:
        want = {k: f() for k, f in base.items()} if mark else {}
    except Exception as e:          # the unplanted sessions must run before any mutant is judged
        fails.append(f"the mutants' own sessions raised {type(e).__name__}: {e}")
        mark = ""
    caught = 0
    for what, old, new, target in MUTANTS if mark else ():
        k = code.count(old)
        if k != 1:
            fails.append(f"mutant {what!r}: its text occurs {k} times, not once: {old!r}")
            continue
        ns = {"__name__": "p6_drift_mutant", "__file__": __file__}
        try:
            exec(compile(code.replace(old, new) + mark + rest, f"<p6_drift mutant: {what}>", "exec"), ns)
            got = _tiny(types.SimpleNamespace(**ns))[target]()
            hit = got != want[target]
        except (Exception, SystemExit):   # a mutant that cannot load or run is caught
            hit = True
        if hit:
            caught += 1
        else:
            fails.append(f"mutant {what!r}: its session {target} printed the same lines")
    for f in fails:
        print(f"p6_drift --self-test: FAILED: {f}")
    checks = sum(n for _, n in done)
    if fails:
        print(f"p6_drift --self-test: {len(fails)} failure(s); {caught} of {len(MUTANTS)} mutants caught")
        return 1
    print(f"p6_drift --self-test: ok ({checks} checks: " + ", ".join(f"{n} {w}" for w, n in done) +
          f"; {caught} of {len(MUTANTS)} mutants caught; MPFR {mpfr_ref.VERSION}; {time.monotonic() - t0:.1f} s)")
    return 0


USAGE = "usage: python3 -I -B scripts/p6_drift.py --self-test | --check [--all] | --record | --report"


def main(argv):
    if argv in (["-h"], ["--help"]):
        print(__doc__)
        return 0
    if argv == ["--self-test"]:
        return self_test()
    if argv in (["--check"], ["--check", "--all"], ["--all", "--check"]):
        return check("--all" in argv)
    if argv in (["--record"], ["--record", "--all"]):
        return record()
    if argv == ["--report"]:
        return report()
    print(USAGE, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
