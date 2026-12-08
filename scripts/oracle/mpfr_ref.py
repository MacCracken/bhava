"""Correctly rounded results from the system MPFR library, and the accuracy check of the golden corpus.

    python3 -I -B scripts/oracle/mpfr_ref.py               # the self-checks (also --self-test)
    python3 -I -B scripts/oracle/mpfr_ref.py --check .     # every modelled class-C and -T golden row against MPFR

bhava has two precision tiers (port plan D1, ADR 012), and both are gated at 0 ulp (classes B and C, plan §6.1):
- **binary64** (the f64 tier, and the f32 tier's f64 islands: ACT-R, curves, rhythm, circadian, the decay half-life,
  the bridges): MPFR at 53 bits with binary64's exponent range (emin = -1073, emax = 1024) and `mpfr_subnormalize`, so
  subnormal results, overflow and exact ties round exactly as IEEE round-to-nearest does;
- **binary32** (the f32 tier): the same at 24 bits with binary32's range (emin = -148, emax = 128). A binary32 row's
  reference is the correctly rounded binary32 result, which the port's `src/crf32.cyr` (`_bhv_cr_expf`,
  `_bhv_cr_logf`, `_bhv_cr_powf`) must reach exactly (ADR 010). Rust 2.1.0's glibc `expf` / `logf` / `powf` / `exp` /
  `log` / `sin` / `cos`, and `exp2` (`pow` at opt-level 0) for the decay, are measured against it (class F (1),
  libm_model.py), never gated.

The core is sharira 2.1.1's scripts/oracle/mpfr_ref.py (jantu's, mastishk's, rasayan 2.0.1's, ushma's and kimiya's
before it), cut to the primitives bhava's library calls (ADR 010's table): binary64 exp, log, pow, sin and cos
(`_bhv64_cr_*`), and binary32 expf, logf and powf (sharira 2.1.1's binary32 powf). bhava calls no binary32 sin or
cos, and no acos, atan2 or expm1. No Python package is needed: MPFR (libmpfr.so.6, MPFR 4.x) is called through
ctypes. Nothing here runs Rust (ADR 008).

The accuracy check: for every class-C and -T row whose function has a model here (CR_FN: one call, `f32::exp` /
`f64::exp` is `exp`, `ln` `log`, `powf` `pow`, `sin`, `cos`), this evaluates the call with these primitives,
independently of gen.py's emitters, and the golden output must be exactly that (any NaN matches any NaN). MPFR has no
signaling NaN, so the check applies IEEE 754-2019's rule itself (§6.2: an operation with a signaling NaN operand
signals invalid and delivers a quiet NaN): a row with an sNaN input wants a NaN. That is glibc's too, the libm 2.1.0's
`powf` / `pow` call on Linux: its e_powf.c / e_pow.c return x + y for pow(sNaN, ±0) and pow(+1, sNaN), where MPFR's
NaN gives 1. Every other class-C or -T row (a module function downstream of a transcendental, a trajectory) is counted
and listed, never refused: their models join as their modules land (M1a onward). The exit code is 1 when a modelled
row fails, else 0.

Interface: `exp`, `log`, `pow`, `sin`, `cos` (binary64 in, binary64 out); `expf`, `logf`, `powf` (binary32 values in,
which they check, the binary32 result as a Python float); `excess(name, args, y, prec)` (the exact value's distance
from a binary64 y, in ulps of y, at `prec` bits: the midpoint rows' side); `from_decimal(text, fmt)` (a decimal text's
nearest value of `_F32` or `_F64`, ties to even: rustc's literal rounding, which rustsrc.decimal_to wraps); `f32(x)`
(round to binary32, nearest even); `bits`, `f32_bits`, `from_bits`, `from_bits32`, `is_snan_token`; `VERSION`; `_m`,
`_F32`, `_F64` (the library handle and the formats); `CR_FN`; `check(root)`.
"""
import ctypes
import ctypes.util
import math
import pathlib
import re
import struct
import sys
from decimal import Decimal, localcontext
from fractions import Fraction

_lib = ctypes.util.find_library("mpfr") or "libmpfr.so.6"
_m = ctypes.CDLL(_lib)

# mpfr_t on LP64: _mpfr_prec (long), _mpfr_sign (int, padded), _mpfr_exp (long), _mpfr_d (limb *).
_MPFR_T = ctypes.c_byte * 32
_RNDN = 0
_P = ctypes.c_void_p

_m.mpfr_get_version.restype = ctypes.c_char_p
_m.mpfr_set_emin.argtypes = [ctypes.c_long]
_m.mpfr_set_emax.argtypes = [ctypes.c_long]
_m.mpfr_init2.argtypes = [_P, ctypes.c_long]
_m.mpfr_set_prec.argtypes = [_P, ctypes.c_long]
_m.mpfr_set_d.argtypes = [_P, ctypes.c_double, ctypes.c_int]
_m.mpfr_get_d.argtypes = [_P, ctypes.c_int]
_m.mpfr_get_d.restype = ctypes.c_double
_m.mpfr_subnormalize.argtypes = [_P, ctypes.c_int, ctypes.c_int]
_m.mpfr_subnormalize.restype = ctypes.c_int
# A decimal text → the format (rustc's literal rounding): mpfr_strtofr returns the ternary value mpfr_subnormalize needs
# to round a subnormal text once (mpfr_set_str returns only success, which rounded subnormal texts twice: sharira's M1a
# part 3a fix). The argtypes are jantu 2.0.1's (sharira 2.1.1 calls it with none).
_m.mpfr_strtofr.argtypes = [_P, ctypes.c_char_p, _P, ctypes.c_int, ctypes.c_int]
_m.mpfr_strtofr.restype = ctypes.c_int
# The midpoint rows' side: v − y at high precision, over MPFR's whole exponent range.
_m.mpfr_sub_d.argtypes = [_P, _P, ctypes.c_double, ctypes.c_int]
_m.mpfr_sub_d.restype = ctypes.c_int
_m.mpfr_get_emin_min.restype = ctypes.c_long
_m.mpfr_get_emax_max.restype = ctypes.c_long

_UNARY = ("exp", "log", "sin", "cos")
_BINARY = ("pow",)
for _name in _UNARY:
    getattr(_m, "mpfr_" + _name).argtypes = [_P, _P, ctypes.c_int]
    getattr(_m, "mpfr_" + _name).restype = ctypes.c_int
for _name in _BINARY:
    getattr(_m, "mpfr_" + _name).argtypes = [_P, _P, _P, ctypes.c_int]
    getattr(_m, "mpfr_" + _name).restype = ctypes.c_int

# Inputs are held at 53 bits (a binary32 input is exact there too); the result's precision is the format's.
_a = _MPFR_T()
_b = _MPFR_T()
_r = _MPFR_T()
_d = _MPFR_T()
_hv = _MPFR_T()
_hd = _MPFR_T()
for _v in (_a, _b, _r, _d, _hv, _hd):
    _m.mpfr_init2(ctypes.byref(_v), 53)

# (precision, emin, emax) of each format.
_F64 = (53, -1073, 1024)
_F32 = (24, -148, 128)

VERSION = _m.mpfr_get_version().decode()


def bits(x):
    """The binary64 bits of a non-NaN float (a NaN's bits are not a rounding: compare NaNs with math.isnan)."""
    return struct.unpack("<Q", struct.pack("<d", x))[0]


def from_bits(b):
    if (b >> 52) & 0x7FF == 0x7FF and b & 0xFFFFFFFFFFFFF:
        return math.copysign(math.nan, -1.0 if b >> 63 else 1.0)
    return struct.unpack("<d", struct.pack("<Q", b))[0]


def f32(x):
    """x rounded to binary32, nearest even (the value as a Python float: binary32 values are exact in binary64). A NaN
    is returned as it is, never packed."""
    if x != x:
        return x
    try:
        return struct.unpack("<f", struct.pack("<f", x))[0]
    except OverflowError:
        return math.copysign(math.inf, x)


def f32_bits(x):
    """The binary32 bits of a non-NaN binary32 value."""
    return struct.unpack("<I", struct.pack("<f", x))[0]


def from_bits32(b):
    """The float of a binary32 bit pattern; a NaN pattern gives a NaN of its sign without struct's `'f'` unpacking."""
    if (b >> 23) & 0xFF == 0xFF and b & 0x7FFFFF:
        return math.copysign(math.nan, -1.0 if b >> 31 else 1.0)
    return struct.unpack("<f", struct.pack("<I", b))[0]


def _call(fmt, name, args):
    prec, emin, emax = fmt
    _m.mpfr_set_emin(emin)
    _m.mpfr_set_emax(emax)
    _m.mpfr_set_prec(ctypes.byref(_r), prec)
    _m.mpfr_set_d(ctypes.byref(_a), args[0], _RNDN)
    if len(args) == 2:
        _m.mpfr_set_d(ctypes.byref(_b), args[1], _RNDN)
        t = getattr(_m, "mpfr_" + name)(ctypes.byref(_r), ctypes.byref(_a), ctypes.byref(_b), _RNDN)
    else:
        t = getattr(_m, "mpfr_" + name)(ctypes.byref(_r), ctypes.byref(_a), _RNDN)
    t = _m.mpfr_subnormalize(ctypes.byref(_r), t, _RNDN)
    out = _m.mpfr_get_d(ctypes.byref(_r), _RNDN)
    _m.mpfr_set_emin(_F64[1])
    _m.mpfr_set_emax(_F64[2])
    return out


_DECIMAL = re.compile(r"[+-]?(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?")


def from_decimal(text, fmt):
    """The nearest value of a format (_F32 or _F64) to a decimal text, ties to even, as rustc rounds a float literal
    (subnormals rounded once, overflow to ±inf). The text is digits only: no digit separators, no suffix."""
    if not _DECIMAL.fullmatch(text):
        raise ValueError(f"from_decimal: {text!r} is not a decimal text")
    prec, emin, emax = fmt
    _m.mpfr_set_emin(emin)
    _m.mpfr_set_emax(emax)
    _m.mpfr_set_prec(ctypes.byref(_d), prec)
    t = _m.mpfr_strtofr(ctypes.byref(_d), text.encode(), None, 10, _RNDN)
    _m.mpfr_subnormalize(ctypes.byref(_d), t, _RNDN)
    v = _m.mpfr_get_d(ctypes.byref(_d), _RNDN)
    _m.mpfr_set_emin(_F64[1])
    _m.mpfr_set_emax(_F64[2])
    return v


# binary64 (the f64 tier and the f32 tier's f64 islands).
def exp(x): return _call(_F64, "exp", (x,))
def log(x): return _call(_F64, "log", (x,))
def sin(x): return _call(_F64, "sin", (x,))
def cos(x): return _call(_F64, "cos", (x,))
def pow(x, y): return _call(_F64, "pow", (x, y))


def excess(name, args, y, prec=512):
    """(v − y) / ulp(y) for v = name(*args) ('exp', 'log' or 'pow') evaluated at `prec` bits over MPFR's whole exponent
    range, and y a finite non-zero binary64: the tiny quotient whose sign says on which side of y the exact value lies
    (a binary32 midpoint row's tie-break). Its error is about 2^(53 - prec) ulps, so at 512 bits only a value within
    2^-450 ulps of y could read as the wrong side."""
    _m.mpfr_set_emin(_m.mpfr_get_emin_min())
    _m.mpfr_set_emax(_m.mpfr_get_emax_max())
    for v in (_hv, _hd):
        _m.mpfr_set_prec(ctypes.byref(v), prec)
    _m.mpfr_set_d(ctypes.byref(_a), args[0], _RNDN)
    if len(args) == 2:
        _m.mpfr_set_d(ctypes.byref(_b), args[1], _RNDN)
        getattr(_m, "mpfr_" + name)(ctypes.byref(_hv), ctypes.byref(_a), ctypes.byref(_b), _RNDN)
    else:
        getattr(_m, "mpfr_" + name)(ctypes.byref(_hv), ctypes.byref(_a), _RNDN)
    _m.mpfr_sub_d(ctypes.byref(_hd), ctypes.byref(_hv), y, _RNDN)
    d = _m.mpfr_get_d(ctypes.byref(_hd), _RNDN)
    _m.mpfr_set_emin(_F64[1])
    _m.mpfr_set_emax(_F64[2])
    return d / math.ulp(y)


def is_snan_token(tok):
    """True for an `f:` or `g:` token whose bits are a signaling NaN (exponent all ones, quiet bit clear, payload
    non-zero)."""
    if tok.startswith("f:") and len(tok) == 18:
        b = int(tok[2:], 16)
        return (b >> 51) & 0xFFF == 0xFFE and b & 0x7FFFFFFFFFFFF != 0
    if tok.startswith("g:") and len(tok) == 10:
        b = int(tok[2:], 16)
        return (b >> 22) & 0x1FF == 0x1FE and b & 0x3FFFFF != 0
    return False


def _need32(*xs):
    for x in xs:
        if x == x and f32(x) != x:
            raise ValueError(f"{x!r} is not a binary32 value")


# binary32: the arguments must already be binary32 values (the f32 model rounds every operand it makes).
def expf(x): _need32(x); return _call(_F32, "exp", (x,))
def logf(x): _need32(x); return _call(_F32, "log", (x,))
def powf(x, y): _need32(x, y); return _call(_F32, "pow", (x, y))


# ── an independent reference for the self-checks: Decimal at 90 digits, rounded to the format exactly ──

def _round_exact(q, fmt):
    """The nearest value of a format (precision, emin, emax) to the exact rational q, ties to even, subnormals and
    overflow included (Fraction arithmetic, no float rounding)."""
    prec, emin, emax = fmt
    if q == 0:
        return 0.0
    sign = -1 if q < 0 else 1
    a = abs(q)
    e = a.numerator.bit_length() - a.denominator.bit_length()
    while Fraction(2) ** e > a:
        e -= 1
    while Fraction(2) ** (e + 1) <= a:
        e += 1
    # a = 0.1xxx × 2^(e+1) in MPFR's convention; the unit of the last place, fixed at 2^(emin-1) below the normal range
    # (whose smallest exponent is emin + prec - 1).
    ulp_exp = max(e + 1, emin + prec - 1) - prec
    unit = Fraction(2) ** ulp_exp
    n, rem = divmod(a, unit)
    if rem * 2 > unit or (rem * 2 == unit and n % 2 == 1):
        n += 1
    v = n * unit
    if v >= Fraction(2) ** emax:
        return sign * math.inf
    return sign * float(v)


def _dec_ref(fn, args, fmt, digits=90):
    """fn (exp, ln or pow) of exact binary arguments, at `digits` significant digits in Decimal, then rounded to the
    format; refuses a value that lies within the Decimal error of a rounding boundary (where it cannot decide)."""
    with localcontext() as ctx:
        ctx.prec = digits
        xs = [Decimal(a) for a in args]
        if fn == "exp":
            d = xs[0].exp()
        elif fn == "ln":
            d = xs[0].ln()
        else:
            d = (xs[1] * xs[0].ln()).exp()
    q = Fraction(d)
    slack = abs(q) * Fraction(1, 10 ** (digits - 10))
    lo, hi = _round_exact(q - slack, fmt), _round_exact(q + slack, fmt)
    if lo != hi:
        raise AssertionError(f"_dec_ref: {fn}{tuple(args)} lies too close to a rounding boundary")
    return lo


def self_checks():
    # Exact ties, rounded to even (glibc 2.44's pow returns 121 here: kimiya port-parity.md §8).
    assert bits(pow(3 * 2.0 ** -215, 5)) == 122
    assert pow(0.5, 1075) == 0.0 and bits(pow(0.5, 1074)) == 1
    # Subnormal and overflow ends of exp.
    assert bits(exp(-745.1332191019411)) == 1 and exp(-745.2) == 0.0
    assert exp(709.78) < math.inf and exp(709.8) == math.inf
    # Specials (C99 Annex F, as glibc's).
    assert bits(log(1.0)) == 0 and math.isnan(log(-1.0)) and log(0.0) == -math.inf and log(math.inf) == math.inf
    assert log(-0.0) == -math.inf and math.isnan(log(math.nan))
    assert exp(-math.inf) == 0.0 and bits(exp(-0.0)) == bits(1.0) and math.isnan(exp(math.nan))
    assert exp(math.inf) == math.inf
    assert pow(-1.0, math.inf) == 1.0 and pow(math.nan, 0.0) == 1.0 and pow(1.0, math.nan) == 1.0
    assert bits(pow(-0.0, 3.0)) == bits(-0.0) and pow(-0.0, -1.0) == -math.inf and math.isnan(pow(-1.0, 0.5))
    assert cos(0.0) == 1.0 and bits(cos(-0.0)) == bits(1.0) and math.isnan(cos(math.inf)) and math.isnan(cos(math.nan))
    assert cos(math.pi) == -1.0 and cos(math.pi / 2) == 6.123233995736766e-17
    # sin: odd, exact at 0 with the sign kept, sin(pi) is pi's representation error.
    assert bits(sin(0.0)) == 0 and bits(sin(-0.0)) == bits(-0.0) and math.isnan(sin(math.inf))
    assert sin(math.pi) == 1.2246467991473532e-16 and sin(1e-300) == 1e-300
    # pow(x, 0.5) is sqrt(x) exactly (math.sqrt is correctly rounded).
    for x in (3.0, 10.0, 1e-300, 5e-324, 1.7976931348623157e308):
        assert pow(x, 0.5) == math.sqrt(x), x
    # Agrees with glibc where glibc is correctly rounded.
    assert exp(1.0) == math.e and log(10.0) == math.log(10.0) and log(2.0) == math.log(2.0)
    assert sin(0.5) == math.sin(0.5) and cos(1.0) == math.cos(1.0)
    # bhava's binary64 islands: ln of the constants and ACT-R's ln 20 (P1-16), and the decay factor 2^(-t/h)
    # (mood/types.rs:338): 2^-0 = 1, 2^-inf = +0 exactly, 2^-1 = 0.5.
    assert bits(log(5.0)) == 0x3FF9C041F7ED8D33 and bits(log(6.0)) == 0x3FFCAB0BFA2A2002
    assert bits(log(20.0)) == 0x4007F7427B73E391
    assert pow(2.0, -0.0) == 1.0 and bits(pow(2.0, -math.inf)) == 0 and pow(2.0, -1.0) == 0.5
    assert bits(pow(2.0, -1074.0)) == 1 and pow(2.0, -1075.0) == 0.0 and pow(2.0, -1074.5) == 5e-324
    # binary32: the format's range and rounding.
    assert f32_bits(expf(0.0)) == 0x3F800000 and f32_bits(expf(1.0)) == 0x402DF854
    assert expf(88.75) == math.inf and expf(-104.0) == 0.0 and f32_bits(expf(f32(-103.9))) == 1
    assert f32_bits(logf(2.0)) == 0x3F317218
    assert f32_bits(powf(2.0, 10.0)) == 0x44800000
    assert f32_bits(powf(f32(0.1), 2.0)) == f32_bits(f32(f32(0.1) ** 2))
    # bhava's binary32 constants: 5.0f32.ln() (traits/ocean.rs:135) and (1.0 + 5.0_f32).ln() (physiology.rs:157).
    assert f32_bits(logf(5.0)) == 0x3FCE0210 and f32_bits(logf(6.0)) == 0x3FE55860
    assert logf(1.0) == 0.0 and logf(0.0) == -math.inf and math.isnan(logf(-1.0)) and logf(math.inf) == math.inf
    # binary32's tiny decay: exp(-x) for x below half an ulp of 1 rounds to 1.
    assert expf(f32(-2.0 ** -26)) == 1.0 and expf(f32(-2.0 ** -24)) < 1.0
    # A binary32 argument is required.
    for fn, args in ((expf, (0.1,)), (logf, (0.1,)), (powf, (2.0, 0.1))):
        try:
            fn(*args)
            raise AssertionError(f"{fn.__name__} accepted a binary64 argument")
        except ValueError:
            pass
    # An independent reference (Decimal at 90 digits, rounded exactly): the binary32 functions at bhava's own arguments,
    # powf at its two fixed exponents (environment.rs:228 `wind_kmh.powf(0.16)`, intuition.rs:457 `powf(1.0 / 3)`),
    # and the binary64 functions at a few points, subnormal results included.
    third, p16 = f32(1.0 / 3.0), f32(0.16)
    for x in (0.5, 1.0, 5.0, 6.0, 20.0, f32(0.1), f32(3.7), 2.0 ** -149, f32(3.4e38)):
        assert logf(x) == _dec_ref("ln", (x,), _F32), x
        assert log(x) == _dec_ref("ln", (x,), _F64), x
    for x in (1.0, -1.0, f32(0.3), f32(-2.5), f32(10.0), f32(-87.3), f32(-103.5), f32(88.7)):
        assert expf(x) == _dec_ref("exp", (x,), _F32), x
        assert exp(x) == _dec_ref("exp", (x,), _F64), x
    for x in (f32(0.001), f32(0.2), 2.0, f32(7.5), 10.0, f32(57.3), 100.0, f32(1234.5)):
        assert powf(x, p16) == _dec_ref("pow", (x, p16), _F32), x
        assert powf(x, third) == _dec_ref("pow", (x, third), _F32), x
        assert pow(2.0, -x) == _dec_ref("pow", (2.0, -x), _F64), x
    assert exp(-745.0) == _dec_ref("exp", (-745.0,), _F64) and bits(exp(-745.0)) == 1
    # Decimal texts round once, as rustc's literals: 5·2^-150 is a binary32 subnormal midpoint (between 2 and 3 units
    # of 2^-149); a text just above it must give 3 units, just below 2 (rounding to 24 bits first, then subnormalizing
    # without the ternary value, would give 2 for both); the same at binary64's 5·2^-1075.
    assert from_decimal("3.5032461608120427e-45", _F32) == 3 * 2.0 ** -149
    assert from_decimal("3.5032461608120426e-45", _F32) == 2 * 2.0 ** -149
    assert from_decimal("1.2351641146031164e-323", _F64) == 3 * 5e-324
    assert from_decimal("1.2351641146031163e-323", _F64) == 2 * 5e-324
    assert f32_bits(from_decimal("0.1", _F32)) == 0x3DCCCCCD and bits(from_decimal("0.1", _F64)) == 0x3FB999999999999A
    # binary32's overflow edge: the midpoint between f32::MAX and 2^128 is 340282356779733661637539395458142568448.
    assert from_decimal("3.4028235677973366e38", _F32) == 3.4028234663852886e38
    assert from_decimal("3.4028235677973367e38", _F32) == math.inf and from_decimal("1.8e308", _F64) == math.inf
    assert from_decimal("-0.0", _F32) == 0.0 and math.copysign(1.0, from_decimal("-0.0", _F64)) < 0
    for bad in ("1_000.0", "1.0f32", "", "0x10", "1e"):
        try:
            from_decimal(bad, _F64)
            raise AssertionError(f"from_decimal accepted {bad!r}")
        except ValueError:
            pass
    assert _round_exact(Fraction(3, 2 ** 151), _F32) == 2.0 ** -149 and _round_exact(Fraction(1, 2 ** 150), _F32) == 0.0
    # MPFR has no sNaN: pow(NaN, 0) and pow(1, NaN) are 1, which check() overrides for an sNaN input (IEEE 754-2019).
    assert is_snan_token("g:7f800001") and is_snan_token("g:ff800001") and is_snan_token("g:7fbfffff")
    assert not is_snan_token("g:7fc00000") and not is_snan_token("g:7f800000") and not is_snan_token("g:3f800000")
    assert is_snan_token("f:7ff0000000000001") and is_snan_token("f:fff7ffffffffffff")
    assert not is_snan_token("f:7ff8000000000000") and not is_snan_token("f:7ff0000000000000")
    # The side of a binary64 y, against Decimal at 60 digits: e lies 0.3255 ulp above its binary64, ln 2 0.2089 above,
    # ln 3 0.4085 below, e^10 0.3788 below; 2^-1 is exact.
    assert abs(excess("exp", (1.0,), exp(1.0)) - 0.32553074014505833) < 1e-12
    assert abs(excess("log", (2.0,), log(2.0)) - 0.20888116733385862) < 1e-12
    assert abs(excess("log", (3.0,), log(3.0)) + 0.408534908473199) < 1e-12
    assert abs(excess("exp", (10.0,), exp(10.0)) + 0.37878545838845995) < 1e-12
    assert excess("pow", (2.0, -1.0), 0.5) == 0.0 and bits(pow(2.0, 0.5)) == bits(math.sqrt(2.0))


# ── the accuracy check ──

CR_FN = {
    "f64::exp": exp, "f64::ln": log, "f64::powf": pow, "f64::sin": sin, "f64::cos": cos,
    "f32::exp": expf, "f32::ln": logf, "f32::powf": powf,
}


def _val(tok):
    """A float token's value and kind: `f:` (binary64) or `g:` (binary32); a NaN pattern gives a NaN."""
    if tok.startswith("f:") and len(tok) == 18:
        return from_bits(int(tok[2:], 16)), "f"
    if tok.startswith("g:") and len(tok) == 10:
        return from_bits32(int(tok[2:], 16)), "g"
    raise ValueError(f"expected an f: or g: token, got {tok!r}")


def _same(x, y, kind):
    """Identical bits, or both NaN (a NaN's payload is not a rounding)."""
    if math.isnan(x) or math.isnan(y):
        return math.isnan(x) and math.isnan(y)
    if kind == "g":
        return f32_bits(x) == f32_bits(y)
    return bits(x) == bits(y)


def check(root):
    """Every class-C and -T row whose function has a model: one call, its golden output exactly the correctly rounded
    value at its precision. Rows of other functions are counted per function, never refused. Returns the number of
    failed rows (a malformed modelled row counts as failed)."""
    golden = pathlib.Path(root) / "tests" / "golden"
    if not golden.is_dir():
        raise SystemExit(f"mpfr_ref: no {golden} (write the corpus first: scripts/oracle/gen.py --write .)")
    rows = bad = 0
    unmodelled = {}
    for path in sorted(golden.glob("*.tsv")):
        with open(path, encoding="utf-8") as fh:
            for n, line in enumerate(fh, 1):
                line = line.rstrip("\n")
                if not line or line.startswith("#"):
                    continue
                parts = line.split("\t", 4)
                if len(parts) != 5:
                    bad += 1
                    print(f"FAILED {path.name}:{n}: not five columns")
                    continue
                fn, cls, ins, outs, _ = parts
                if cls not in ("C", "T"):
                    continue
                if fn not in CR_FN:
                    key = (cls, fn)
                    unmodelled[key] = unmodelled.get(key, 0) + 1
                    continue
                rows += 1
                want_kind = "g" if fn.startswith("f32::") else "f"
                try:
                    args = [_val(t) for t in ([] if ins == "-" else ins.split(" "))]
                    gots = [_val(t) for t in ([] if outs == "-" else outs.split(" "))]
                except ValueError as exc:
                    bad += 1
                    print(f"FAILED {path.name}:{n}: {fn}: {exc}")
                    continue
                if any(k != want_kind for _, k in args + gots):
                    bad += 1
                    print(f"FAILED {path.name}:{n}: {fn} has a token of the other width")
                    continue
                in_toks = [] if ins == "-" else ins.split(" ")
                if any(is_snan_token(t) for t in in_toks):
                    want = math.nan                 # IEEE 754-2019 §6.2: an sNaN operand gives a quiet NaN
                else:
                    want = CR_FN[fn](*[a for a, _ in args])
                if len(gots) != 1:
                    bad += 1
                    print(f"FAILED {path.name}:{n}: {fn} has {len(gots)} outputs, its model 1")
                    continue
                if not _same(want, gots[0][0], want_kind):
                    bad += 1
                    print(f"FAILED {path.name}:{n}: {fn}{tuple(a for a, _ in args)} golden {gots[0][0]!r} != "
                          f"MPFR {want!r}")
    for (cls, fn), count in sorted(unmodelled.items()):
        print(f"mpfr_ref --check: no model here for class-{cls} {fn}: {count} row{'s' if count != 1 else ''} "
              f"(not recomputed)")
    print(f"mpfr_ref --check: {rows} modelled class C/T rows, {bad} failed; {sum(unmodelled.values())} class C/T rows "
          f"of {len(unmodelled)} functions without a model (MPFR {VERSION})")
    return bad


def main(argv):
    self_checks()
    if len(argv) >= 2 and argv[1] == "--check":
        return 1 if check(argv[2] if len(argv) > 2 else ".") else 0
    if len(argv) >= 2 and argv[1] != "--self-test":
        print("usage: python3 -I -B scripts/oracle/mpfr_ref.py [--self-test | --check <root>]", file=sys.stderr)
        return 2
    print(f"mpfr_ref: self-checks pass (MPFR {VERSION})")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
