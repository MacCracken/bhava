#!/usr/bin/env python3
"""Probe P11's reference: what scripts/probes/p11_curves.cyr must print, line for line (port plan §5 step 9).

    python3 -I -B scripts/probes/p11_curves.py          # the lines, on stdout
    bash scripts/probes/run.sh p11_curves               # the probe on three targets against them

bhava 2.1.0's curves.rs (rust-old/src/curves.rs, read as text) in the spec's operation order, every value a binary64:
each basic operation (a negation, x - m, a product, 1.0 + e, a quotient) is one Python float operation, which is the
IEEE binary64 operation, correctly rounded; `exp` is MPFR's, correctly rounded at binary64 with its exponent range
and subnormals (scripts/oracle/mpfr_ref.py). LN_2 is Rust's `core::f64::consts::LN_2`: its decimal text as
scripts/oracle/rustsrc.py records it from Rust 1.100.0's library/core, rounded to binary64 by MPFR, which must equal
MPFR's ln 2 (checked below). The reference is the accurate value of the spec's formula (ADR 008), never Rust's
printed bits; nothing here runs Rust.

Every function of curves.rs runs in both of bhava's tiers, and both compute in binary64 (an f64 island), so each line
prints the same value twice, for the f32 tier's `bhv_*` and the f64 tier's `bhv64_*`, then 1: the probe's flag that
its two tiers' bits are identical. A line is

    <id> <function> <arguments> = <f32 tier> <f64 tier> <same>

with each argument and result a binary64 bit pattern, 0x and 16 hex digits (a P11-07 line's results are the 0/1
outcome of one of the spec's #[test]s or doc examples). No computed result is a NaN (row() refuses one): new clamps a
NaN half-life to 1.0, so half_life is never NaN and lambda is ln 2 over a positive half-life; decay_factor's lambda is
positive and its elapsed positive or +inf; and evaluate maps a NaN to 0.5. P11-04/05 print the inputs' NaN bits,
copied (P11-04.07 and .16, P11-05.06 and .16; the two .16 are signaling NaNs), since `LogisticCurve::new` moves its
arguments into the fields and a move keeps a float's bits. Every target keeps them (measured on all three), so no
line depends on a target's generated NaN.

The grids are scripts/probes/p11_curves.cyr's, in its order (the printed arguments check that they agree).
"""
import math
import os
import struct
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "oracle"))
import mpfr_ref as M  # noqa: E402
import rustsrc  # noqa: E402

LN_2 = M.from_decimal(rustsrc.CORE_CONSTS[(64, "LN_2")][0], M._F64)
if LN_2 != M.log(2.0):
    sys.exit("p11_curves.py: Rust's LN_2 text does not round to MPFR's ln 2")

# The half-lives (P11-01, P11-02: every one; P11-03: H3).
H = [
    0x4024000000000000,     # 10, the doc example's and the tests'
    0x4072C00000000000,     # 300, the bench's and the serde test's
    0x3FF0000000000000,     # 1, the clamp's value
    0x3FE0000000000000,     # 0.5
    0x3FB999999999999A,     # 0.1
    0x40AC200000000000,     # 3600
    0x40F5180000000000,     # 86400
    0x3FE62E42FEFA39EF,     # LN_2: lambda 1
    0x7FEFFFFFFFFFFFFF,     # f64::MAX: lambda subnormal
    0x7E37E43C8800759C,     # 1e300
    0x01A56E1FC2F8F359,     # 1e-300
    0x0010000000000000,     # 2^-1022, the least normal
    0x000FFFFFFFFFFFFF,     # the greatest subnormal
    0x0002C5C85FDF473E,     # the least half-life whose lambda is finite (f64::MAX)
    0x0002C5C85FDF473D,     # the next below it: lambda +inf
    0x0000000000000001,     # the least subnormal: lambda +inf
    0x0000000000000000,     # the rest are clamped to 1: +0
    0x8000000000000000,     # -0
    0xC014000000000000,     # -5, the test's
    0xFFEFFFFFFFFFFFFF,     # -f64::MAX
    0x8000000000000001,     # the least negative subnormal
    0x7FF0000000000000,     # +inf
    0xFFF0000000000000,     # -inf
    0x7FF8000000000000,     # NaN, the test's
    0xFFF8000000000000,     # -NaN
    0x7FF0000000000001,     # a signaling NaN
]
H3 = H[:16] + [0x7FF8000000000000]

# The elapsed times (P11-03).
T = [
    0x0000000000000000,     # +0: 1
    0x8000000000000000,     # -0: 1
    0xC014000000000000,     # -5: 1, the test's
    0xFFF0000000000000,     # -inf: 1
    0x7FF8000000000000,     # NaN: 1, the audit test's
    0x7FF0000000000001,     # a signaling NaN: 1
    0x0000000000000001,     # the least subnormal
    0x01A56E1FC2F8F359,     # 1e-300
    0x3FB999999999999A,     # 0.1
    0x3FF0000000000000,     # 1
    0x4014000000000000,     # 5
    0x4024000000000000,     # 10
    0x4034000000000000,     # 20
    0x4062C00000000000,     # 150, the bench's
    0x4043CBDA12FE7AF5,     # 39.592592596300086: the builtin f64_exp misrounds e^-t (lambda 1 at LN_2)
    0x408F400000000000,     # 1000
    0x408FF00000000000,     # 1022: with half-life 1, near 2^-1022
    0x4090C80000000000,     # 1074: near the least subnormal
    0x4090CC0000000000,     # 1075: with half-life 1, just below half the least subnormal: 0
    0x4090D00000000000,     # 1076
    0x40C4FF0000000000,     # 10750: with half-life 10, just above half of it: the least subnormal
    0x7E37E43C8800759C,     # 1e300
    0x7FEFFFFFFFFFFFFF,     # f64::MAX
    0x7FF0000000000000,     # +inf: 0
]

# The (midpoint, steepness) pairs (P11-04 to P11-06).
MS = [
    (0x0000000000000000, 0x4010000000000000),     # (0, 4): the doc example's, the bench's and the tests'
    (0x4014000000000000, 0x4000000000000000),     # (5, 2): the shifted-midpoint test's
    (0x0000000000000000, 0x3FF0000000000000),     # (0, 1): the shallow curve
    (0x0000000000000000, 0x4024000000000000),     # (0, 10): the steep curve
    (0x4008000000000000, 0x4004000000000000),     # (3, 2.5): the serde test's
    (0x0000000000000000, 0x7FF8000000000000),     # (0, NaN): the audit test's
    (0x7FF8000000000000, 0x4010000000000000),     # (NaN, 4)
    (0x0000000000000000, 0x0000000000000000),     # (0, +0): -s is -0
    (0x0000000000000000, 0x8000000000000000),     # (0, -0): -s is +0
    (0x8000000000000000, 0xC000000000000000),     # (-0, -2): falling
    (0x0000000000000000, 0x7FF0000000000000),     # (0, +inf)
    (0x0000000000000000, 0xFFF0000000000000),     # (0, -inf)
    (0x7FF0000000000000, 0x3FF0000000000000),     # (+inf, 1)
    (0xFFF0000000000000, 0x3FF0000000000000),     # (-inf, 1)
    (0x0000000000000000, 0x7E37E43C8800759C),     # (0, 1e300)
    (0x7FF0000000000001, 0xFFF0000000000001),     # (sNaN, -sNaN): copied as they are
]

# The x values (P11-06).
X = [
    0x0000000000000000,     # +0
    0x8000000000000000,     # -0
    0x0000000000000001,     # the least subnormal
    0x3FE0000000000000,     # 0.5, the bench's
    0x3FF0000000000000,     # 1, the steepness test's
    0xBFF0000000000000,     # -1
    0x4008000000000000,     # 3
    0x4014000000000000,     # 5, the tests'
    0xC014000000000000,     # -5, the tests'
    0x4034000000000000,     # 20
    0x4042000000000000,     # 36: 1 + e^-36 rounds to 1 + 2^-52
    0x4044000000000000,     # 40: 1 + e^-40 rounds to 1
    0xC044000000000000,     # -40
    0xC032C587E6B84A27,     # -18.771604938500015: f64_exp misrounds e^-x, and 1 / (1 + e) keeps it
    0xC0862E0000000000,     # -709.75: e^709.75 finite, a subnormal quotient
    0xC0862E6666666666,     # -709.8: e^709.8 overflows, 0
    0xC08749999999999A,     # -745.2
    0x7E37E43C8800759C,     # 1e300
    0xFE37E43C8800759C,     # -1e300
    0x7FEFFFFFFFFFFFFF,     # f64::MAX
    0x7FF0000000000000,     # +inf
    0xFFF0000000000000,     # -inf
    0x7FF8000000000000,     # NaN
]


def val(b):
    """The binary64 value of bit pattern b (a NaN's payload is never printed from a value)."""
    return struct.unpack("<d", struct.pack("<Q", b))[0]


def hx(x):
    return "0x%016x" % struct.unpack("<Q", struct.pack("<d", x))[0]


def new(hb):
    """ExponentialDecay::new: (half_life, lambda)."""
    h = val(hb)
    hl = h if math.isfinite(h) and h > 0.0 else 1.0
    return hl, LN_2 / hl


def decay_factor(lam, t):
    """DecayCurve::decay_factor for ExponentialDecay."""
    if math.isnan(t) or t <= 0.0:
        return 1.0
    a = -lam * t
    return M.exp(a)


def evaluate(m, s, x):
    """LogisticCurve::evaluate."""
    dx = x - m
    a = -s * dx
    e = M.exp(a)
    den = 1.0 + e
    v = 1.0 / den
    return 0.5 if math.isnan(v) else v


def row(ident, what, args, r):
    """One line: r is a binary64 (its bits printed) or an int (a 0/1 outcome), the same in both tiers."""
    text = " ".join(f"{k}=0x{b:016x}" for k, b in args)
    if isinstance(r, float) and math.isnan(r):
        sys.exit(f"p11_curves.py: {ident} computes a NaN, which the docstring says no computed result is")
    out = hx(r) if isinstance(r, float) else str(r)
    sep = " " if text else ""
    print(f"{ident} {what}{sep}{text} = {out} {out} 1")


def decay_at(h, t):
    return decay_factor(new(M.bits(h))[1], t)


def spec_tests():
    """The spec's #[test]s and doc examples (curves.rs; the two serde round trips are JSON's, M1a), each an outcome."""
    d10 = lambda t: decay_at(10.0, t)       # noqa: E731
    ev = lambda m, s, x: evaluate(m, s, x)  # noqa: E731
    tol = 0.0000000001
    return [
        ("doc_exponential_decay", abs(d10(0.0) - 1.0) < tol and abs(d10(10.0) - 0.5) < tol
         and abs(d10(20.0) - 0.25) < tol),
        ("doc_logistic_curve", abs(ev(0.0, 4.0, 0.0) - 0.5) < tol and ev(0.0, 4.0, 5.0) > 0.99
         and ev(0.0, 4.0, -5.0) < 0.01),
        ("exponential_no_elapsed", abs(d10(0.0) - 1.0) < tol),
        ("exponential_half_life", abs(d10(10.0) - 0.5) < tol),
        ("exponential_two_half_lives", abs(d10(20.0) - 0.25) < tol),
        ("exponential_negative_elapsed", abs(d10(-5.0) - 1.0) < tol),
        ("exponential_invalid_half_life_clamped", new(M.bits(0.0))[0] == 1.0 and new(M.bits(-5.0))[0] == 1.0
         and new(0x7FF8000000000000)[0] == 1.0),
        ("exponential_lambda", abs(new(M.bits(10.0))[1] - LN_2 / 10.0) < 0.000000000000001),
        ("logistic_midpoint", abs(ev(0.0, 4.0, 0.0) - 0.5) < tol),
        ("logistic_far_positive", ev(0.0, 4.0, 5.0) > 0.99),
        ("logistic_far_negative", ev(0.0, 4.0, -5.0) < 0.01),
        ("logistic_shifted_midpoint", abs(ev(5.0, 2.0, 5.0) - 0.5) < tol),
        ("logistic_steepness_effect", ev(0.0, 10.0, 1.0) > ev(0.0, 1.0, 1.0)),
        ("audit_decay_factor_nan_elapsed_is_one", d10(math.nan) == 1.0),
        ("audit_logistic_nan_is_midpoint", ev(0.0, math.nan, 1.0) == 0.5),
    ]


def main():
    for i, hb in enumerate(H, 1):
        row(f"P11-01.{i:02d}", "half_life", [("h", hb)], new(hb)[0])
    for i, hb in enumerate(H, 1):
        row(f"P11-02.{i:02d}", "lambda", [("h", hb)], new(hb)[1])
    n = 0
    for hb in H3:
        lam = new(hb)[1]
        for tb in T:
            n += 1
            row(f"P11-03.{n:03d}", "decay_factor", [("h", hb), ("t", tb)], decay_factor(lam, val(tb)))
    # midpoint and steepness are copies: their bits, not a value's (a signaling NaN stays one).
    for i, (mb, sb) in enumerate(MS, 1):
        print(f"P11-04.{i:02d} midpoint m=0x{mb:016x} s=0x{sb:016x} = 0x{mb:016x} 0x{mb:016x} 1")
    for i, (mb, sb) in enumerate(MS, 1):
        print(f"P11-05.{i:02d} steepness m=0x{mb:016x} s=0x{sb:016x} = 0x{sb:016x} 0x{sb:016x} 1")
    n = 0
    for mb, sb in MS:
        for xb in X:
            n += 1
            row(f"P11-06.{n:03d}", "evaluate", [("m", mb), ("s", sb), ("x", xb)], evaluate(val(mb), val(sb), val(xb)))
    for i, (name, ok) in enumerate(spec_tests(), 1):
        row(f"P11-07.{i:02d}", name, [], 1 if ok else 0)


if __name__ == "__main__":
    main()
