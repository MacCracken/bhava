#!/usr/bin/env python3
"""Class F (1): bhava 2.1.0's own bits on x86_64 Linux, modelled without Rust, against the reference (port plan §3 and
§6.1; ADR 010 Decision 4; ADR 012 Decision 10).

    python3 -I -B scripts/oracle/libm_model.py --report <root>      # every class-C row against glibc (measured)
    python3 -I -B scripts/oracle/libm_model.py --lowerings <root>   # the spec's float-method calls against SITES_TEXT
    python3 -I -B scripts/oracle/libm_model.py --self-test          # the ctypes wiring and the report's arithmetic

`<root>` is the repo root (`.` from the repo). Class F is measured, never gated. Exit codes:
- 0: the report or the site table printed, or the self-test passed;
- 1: a missing, unlisted, stale or malformed corpus (the message names the command that writes or checks it), a
  class-C row the report cannot map to a glibc call, a model that disagrees with the corpus or with itself (the hook
  check below), float-method calls not SITES_TEXT's (the recorded ones; under BHAVA_SPEC=check, rust-old/src's), and
  under BHAVA_SPEC=check a missing spec, a record that differs from it or a source that is not the text SITES_TEXT was
  read from (SPEC_SHA256), or a failed self-test;
- 2: a usage error, a host whose libm does not load or whose C library is not glibc, or a failed child run (one that
  does not start, exits non-zero, times out, answers outside its protocol, or whose glibc stays off its SSE2 variant).
`--report` and `--lowerings` run the self-test first. A refused report prints nothing on stdout. Nothing here runs
Rust (ADR 008): the tooling is the standard library, MPFR through mpfr_ref.py, and (this file only) glibc's libm
through ctypes.

**What 2.1.0 calls.** Its float methods go through core's intrinsics to LLVM's (`llvm.exp.f32`, `llvm.pow.f64`, …),
which x86_64 Linux code generation (target-cpu x86-64: SSE2, no SSE4.1, no FMA, and no contraction, which Rust never
allows) lowers to calls into the host libm, glibc. Every site is in SITES_TEXT (`--lowerings` holds the spec to it):
- f32 `exp` (6 sites): glibc `expf`;
- f32 `ln` (5): glibc `logf`. At opt-level >= 1, LLVM folds `5.0f32.ln()` (traits/ocean.rs:135) and
  `(1.0 + 5.0_f32).ln()` (physiology.rs:157) at compile time: the build host's binary64 `log`, rounded to binary32;
- f32 `powf` (2): glibc `powf`. intuition.rs:457's exponent is a runtime value; environment.rs:228's is the literal
  0.16, for which LLVM has no rewrite without fast-math flags (`opt -O3` keeps `llvm.pow.f32(x, 0.16)`);
- f64 `exp` (6), `ln` (3), `sin` (2), `cos` (3): glibc `exp`, `log`, `sin`, `cos`;
- f64 `powf` (1, the decay's `2.0f64.powf(-elapsed / h)`, mood/types.rs:338): glibc `exp2` at opt-level >= 1 (LLVM
  rewrites `pow(2.0, y)` to `exp2(y)`), glibc `pow` at opt-level 0.

2.1.0's `+ − × ÷` and `sqrt` (14 sites, `sqrtss`) are IEEE, as the reference's. Three more lower to code or calls that
are exact, so on a non-NaN argument they cannot differ from the reference:
- `powi(2)` (mood/history.rs:164): `x·x` inline (`mulss`) at opt-level >= 1. At opt-level 0 std's `#[inline]` powi is
  not inlined, so its n is a runtime value inside it and the intrinsic lowers to a call of compiler-builtins'
  `__powisf2`, whose product for n = 2 is the same `x·x` (gen.powi models it);
- `ceil` (mood/damping.rs:66) and `round` (traits/kind.rs:237, traits/profile.rs:266): `ceilf` / `roundf` libcalls
  (target-cpu x86-64 has no SSE4.1 `roundss`);
- `rem_euclid` (circadian.rs:145, atomic_time.rs:180): a `fmod` libcall, then `|rhs|` added in IEEE.
Those three libcalls probably do not reach glibc. The compiler_builtins rlibs of the Rust 1.89.0, 1.99.1 and 1.100.0
toolchains (2.1.0's rust-version is 1.100) define weak `ceil`, `ceilf`, `round`, `roundf`, `fmod` and `fmaxf` (and
`__powisf2`, `__powidf2`), and none of `expf`, `logf`, `powf`, `exp`, `log`, `pow`, `exp2`, `sin` or `cos` (`nm
--defined-only` on each rlib, measured). A weak definition from an archive scanned before `-lm` wins over libm's
(measured with C objects and GNU ld: `cc main.o weak.a -lm` runs the archive's `ceilf`, `cc main.o -lm weak.a`
glibc's), and rustc's convention puts compiler_builtins before the system libraries; that link line was not observed
(no Rust was run). Being exact, the functions give the same bits from either library; `--report` measures glibc's
against their class-A rows. `min`, `max`, `clamp`, `abs`, `copysign`, `total_cmp`, `is_*` and the
casts are inline code, not libm calls (`max` is `maxss` with a NaN select; their ±0 rule is ADR 009 row 32's). The
library code calls no other float method that lowers to libm (no `exp2`, `exp_m1`, `ln_1p`, `log2`, `log10`, `log`,
`cbrt`, `hypot`, `tan`, `asin`, `acos`, `atan`, `atan2`, `sin_cos`, `sinh`, `cosh`, `tanh`, `asinh`, `acosh`, `atanh`,
`mul_add`, `floor`, `trunc`, `fract`, `div_euclid`, `gamma`, `ln_gamma`) and no float `%` (its two `%` are i64,
active_hours.rs:95). The lowerings were read off LLVM 23.1.5's `opt -O3` and `llc -mcpu=x86-64` (at -O3 and -O0), on
the intrinsic calls rustc emits for each site, written as IR by hand (M0 part 2b, 2026-12-07); no Rust was compiled
or run. Each site's width (its receiver's type, which picks `expf` or `exp`) was read by hand off the source.
`--lowerings` holds the calls to SITES_TEXT as rustsrc's fact float_method_sites() records them (spec_facts.txt, D17),
so it runs once rust-old/ is gone. A scan cannot re-read a type, so under BHAVA_SPEC=check, while rust-old/ exists,
it also scans rust-old/src afresh (the fact read from the spec, its record required to agree) and holds rust-old/src to
SPEC_SHA256, the digest of the text the widths were read from: any edit to the spec (a receiver's declaration
included) stops it until every width is read again. `spec_facts.py --check` runs it both ways (its steps 3, 4).

**What else decides the bits.** The build's opt-level (`BUILDS`: 'release', opt-level >= 1, the default; 'debug',
opt-level 0), glibc's version, and on x86_64 glibc's ifunc variant: glibc builds several math functions more than
once (sysdeps/x86_64/fpu/multiarch) and picks, at load time, an FMA build when FMA and AVX2 are active (Haswell and
later, Zen), an FMA4 build of some on AMD's FMA4 CPUs, and the SSE2 build otherwise. On glibc 2.44 (M0 part 2b,
2026-12-07, 200,000 seeded arguments per function) the FMA and SSE2 variants gave different bits on 143 `exp`, 11
`log`, 143 `pow`, 140 `sin` and 118 `cos` arguments, and identical bits on every `expf`, `logf`, `powf` and `exp2`
argument. `--report` measures the host's variant, then (when the host's is FMA or FMA4) the SSE2 variants in a child
run of this file under `GLIBC_TUNABLES=glibc.cpu.hwcaps=-AVX2,-FMA,-FMA4`. The variant is glibc's own state, not
read off the bits: `variant()` reads the active-feature bits glibc's ifunc selectors test
(`__x86_get_cpuid_feature_leaf`), and a child run that does not report 'sse2' is a failed run (exit 2), never a
report with one variant. Not modelled: the FMA4 variants (no FMA4 host to measure), other glibc versions (the report
names the host's), the `libm` crate (2.1.0 is std-only), a consumer build that inlines a 2.1.0 call with a constant
argument and folds it (the build host's binary64 function, narrowed), and the siblings' own libm calls behind the
bridges (each sibling's class F).

**Interface** (for gen.py's module models, M1a onward):
- `GLIBC`, `MACHINE`, `variant()`: glibc's version (gnu_get_libc_version; None on another C library, or when libm does
  not load: `LOAD_ERROR` says why), the host's machine, and glibc's ifunc variant ('fma', 'fma4', 'sse2', or
  'unknown' off x86_64 or before glibc 2.33);
- `FUNCS`: each glibc function bound through ctypes, argtypes and restype set: name → (width, arity);
- `call_bits(name, *bits)`: one call on exact bit patterns. Each argument reaches glibc as it is (a signaling NaN
  included), and the result's bits come back as glibc returned them (a NaN's sign and payload included): the restypes
  are subclasses of c_float / c_double, which ctypes leaves unconverted;
- `glibc[name](*xs)`: the same on Python floats. A binary32 function refuses a value that is not binary32 (as
  mpfr_ref's do); a gen.NaNBits argument passes its own bits; a NaN result is a NaN of its sign;
- `hooks(width, build, nan)`: gen.Tier's transcendental hooks (`exp`, `log`, `pow`, `sin`, `cos`) as 2.1.0 runs them:
  binary32 `expf` / `logf` / `powf` (no binary32 sin or cos: None, as gen's); binary64 `exp` / `log` / `sin` / `cos`,
  and `pow`, which in the release build is `exp2(y)` when x is exactly 2.0. That rule is per value where LLVM's is per
  site, and they agree on every 2.1.0 site: its one binary64 pow has the literal base 2.0, and its binary32 powf sites
  have runtime bases. The two constant `ln` receivers stay `logf` (their fold equals it on glibc 2.44; `--report`'s
  debug section shows both every run);
- `glibc_tier(width, build)`: a fresh gen.Tier with those hooks, NaN results as gen.NaNBits carrying glibc's bits;
- `as_2_1_0(build)`: a context manager that puts the hooks into gen.T32 and gen.T64 and restores gen's own on exit
  (an exception included), so gen.py's model code runs as 2.1.0 does: `with as_2_1_0(): rows = gen.<module>()`. Its
  `libm` argument (a stand-in for `hooks`) is the self-test's, which holds the hook check's rules on a model libm.

**The report** (`--report`). The corpus is tests/golden/*.tsv, each file's sha256 first held to its line in
scripts/oracle/digests.txt (gen.py's: a file it does not list, a listed file that is missing, and an edited or stale
file stop the report) and each file to its `# rows: N`. Every class-C row is one Rust call (`f32::exp`, `f32::ln`,
`f32::powf`, `f64::exp`, `f64::ln`, `f64::powf`, `f64::sin`, `f64::cos`, as gen.py's math and midpoint rows name
them); each is recomputed with the call as_2_1_0()'s hooks make for it in the build (`lower`), on the row's exact
input bits (`g:` binary32, `f:` binary64; a token of the other width is malformed), and compared with the reference
by the harness's rule (tests/ulp.cyr): identical bits; else a NaN against a NaN differs in its payload or sign only
(Rust leaves an arithmetic NaN's bits unspecified, so the harness matches them: reported apart); else a flip
(NaN-ness, an infinity against anything but itself, or +0 against -0, the sign-of-zero rule); else a misrounding of
so many ulps on the ordered-integer line, where +0 and -0 are one point. A class-C row whose function is not one of
these stops the report (exit 1), unless its golden file is a module's in MODULE_MODELS (curves.tsv from M1a part 4,
rhythm.tsv from M5 part 3, affective.tsv from part 4, proximity.tsv from part 5;
energy.tsv and circadian.tsv from M6 part 1, actr.tsv from part 3, environment.tsv and signal_tick.tsv from part
4, intuition.tsv from M7 part 2, physiology.tsv from M10 part 4, microbiology.tsv from part 5) or a bridge's in OTHER_LIBM (psychology.tsv from M10 part 2, sociology.tsv from
part 3), whose transcendentals never were glibc's: the report counts those rows and measures none. The module's are
downstream of a transcendental, and `module_check` measures them by rerunning the module's gen.py builder under
`as_2_1_0()` (it must write the file exactly with gen's own hooks; the rerun must keep every row's
function, class and inputs, and call MPFR only through the tier's hooks), each class-C output compared with the
reference by the same rule, in its own section. The other rows fall in three parts (`part_of`), each reported apart:
- **2.1.0's calls**, the headline: every binary32 row but the midpoints (the f32 tier keeps 2.1.0's types), and the
  binary64 rows of the f64 islands' functions (`exp`, `ln`, `sin`, `cos`, and the decay's `2.0f64.powf`);
- **the binary32 midpoint arguments** (midpoints.tsv, checked equal to scripts/oracle/midpoints32.tsv, probe P2's
  list): calls 2.1.0's `logf` and `powf` make, but at arguments chosen as the hardest to round, so they have their own
  section, outside the headline;
- **rows with no 2.1.0 counterpart**: the f64 tier's (3.1.0) rows of a site 2.1.0 runs in binary32 (environment.rs:228,
  intuition.rs:457, traits/ocean.rs:135, physiology.rs:157), and every other `f64::powf` row, since 2.1.0's one
  binary64 powf is the decay's (SITES_TEXT; the self-test holds that premise). They are measured with as_2_1_0()'s
  binary64 hooks (`pow`; `exp2` for the base 2.0 in the release build; `log`), for reference only.
Sections:
- 2.1.0's calls by glibc function; every class-C row by row family (its part, the golden file, the row's function,
  and the site its note names, or the grid of specials, bhava's ranges and draws); the first rows of 2.1.0's calls the
  host's variant gets wrong, and those where the SSE2 variant's bits differ from it;
- the debug build: 2.1.0's rows whose call differs from the release build's (`pow` for `exp2`, `logf` for the fold);
- the midpoint arguments: on each, glibc's result against the correctly rounded binary32 and against plain narrowing;
- the rows with no 2.1.0 counterpart, by glibc function, with their first misroundings and variant differences;
- the exact lowerings: glibc's `ceilf`, `ceil`, `roundf`, `round` and `fmod` (with rem_euclid's IEEE add) on every
  class-A row of `ceil`, `round` and `rem_euclid`;
- the hook check: gen.py's math model run twice. With gen's own hooks it must write math.tsv's rows exactly (else the
  model or the corpus changed: exit 1, naming `gen.py --check .`). Rerun under `as_2_1_0()`, row by row: a row it
  changes with its inputs kept must carry the direct recomputation's exact bits; a row whose inputs change must be a
  DOWNSTREAM function's (one that takes a transcendental's result: `f64::as_f32`), its new input one of the results
  the rerun's glibc hooks returned (each hook call is logged) and its output that function of it; a row the rerun
  keeps at the reference where the direct recomputation's bits differ (a NaN's payload included) is bypassed, its
  model code calling MPFR instead of the tier's hook. Every MPFR transcendental the rerun calls outside a hook is
  counted too (mpfr_ref._call is swapped for a tripwire for the rerun), so a bypass is seen where it happens, on a
  path that feeds only a downstream row or where glibc agrees with MPFR. Only KNOWN_BYPASS's functions may bypass
  (none: every model calls the tier's hooks). Anything else exits 1. The self-test makes each of these rules refuse,
  on a model and a model libm of its own.

From sharira 2.1.1's scripts/oracle/libm_model.py (the ctypes binding, the version from gnu_get_libc_version,
`prec(width)` as a model hook, the per-function report on the golden rows) and jantu 2.0.1's (gen.py's model code run
with glibc's functions put into the tier and restored, flips, direct and downstream rows, and a reference the model
regenerates, here the hook check's first run). bhava's changes: exact-bit calls (sharira's and jantu's restypes
convert the result, and their argtypes convert a signaling NaN); bhava's function set; the build lowering (`exp2`, the
constant folds); the ifunc variant and the SSE2 child run; the harness's ulp rule with flips and NaN payloads apart;
the corpus's digest check; row families and the three parts; the refusal of an unmapped class-C row; the midpoint,
exact-lowering and hook sections; `--lowerings` on the recorded facts, with SPEC_SHA256; the self-test. The internal
mode `--calls` (JSON calls on stdin, JSON result bits on stdout) is the child run's protocol.
"""
import collections
import contextlib
import ctypes
import ctypes.util
import hashlib
import json
import math
import os
import pathlib
import platform
import re
import struct
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import mpfr_ref  # noqa: E402

WRITE = "python3 -I -B scripts/oracle/gen.py --write ."
CHECK = "python3 -I -B scripts/oracle/gen.py --check ."
DIGESTS_REL = "scripts/oracle/digests.txt"  # gen.py's: one sha256 per golden file
USAGE = ("usage: python3 -I -B scripts/oracle/libm_model.py --report <root> | --lowerings <root> | --self-test")
SSE2_TUNABLES = "glibc.cpu.hwcaps=-AVX2,-FMA,-FMA4"
CHILD_TIMEOUT = 600                       # seconds: the child run makes a few thousand calls, well under one
BUILDS = ("release", "debug")
HOOKS = ("exp", "log", "pow", "sin", "cos")
TWO = 0x4000000000000000                  # binary64 2.0: the decay's literal base


class Refusal(Exception):
    """A corpus, spec or model the report cannot measure (exit 1)."""


class HostFailure(Exception):
    """A host the model cannot run on, or a child run that failed (exit 2)."""


# ── glibc through ctypes ──

class _Ret32(ctypes.c_float):
    """A binary32 result kept as its bytes. ctypes converts a fundamental restype to a Python float (a C cast to
    double, which would quiet a signaling NaN); a subclass's result stays a ctypes object holding what the call
    returned in xmm0."""


class _Ret64(ctypes.c_double):
    """A binary64 result kept as its bytes (see _Ret32)."""


# name → (width, arity): the transcendentals 2.1.0 calls on x86_64 Linux (binary32 expf, logf, powf; binary64 exp,
# log, pow, exp2, sin, cos) and the exact lowerings the report cross-checks (ceilf, roundf; ceil, round, fmod).
FUNCS = {
    "expf": (32, 1), "logf": (32, 1), "powf": (32, 2), "ceilf": (32, 1), "roundf": (32, 1),
    "exp": (64, 1), "log": (64, 1), "pow": (64, 2), "exp2": (64, 1), "sin": (64, 1), "cos": (64, 1),
    "ceil": (64, 1), "round": (64, 1), "fmod": (64, 2),
}


def _load():
    """(libm, libc, glibc's version, why not): libm with FUNCS's argtypes and restypes set, libc, and the version
    gnu_get_libc_version gives. When libm or libc does not load or lacks a FUNCS function, all three are None; on a C
    library that is not glibc the version is None. `why not` is the reason text, else None."""
    try:
        libm = ctypes.CDLL(ctypes.util.find_library("m") or "libm.so.6")
        for name, (w, n) in FUNCS.items():
            fn = getattr(libm, name)
            fn.argtypes = [ctypes.c_float if w == 32 else ctypes.c_double] * n
            fn.restype = _Ret32 if w == 32 else _Ret64
        libc = ctypes.CDLL(ctypes.util.find_library("c") or "libc.so.6")
    except (OSError, AttributeError) as exc:
        return None, None, None, f"{type(exc).__name__}: {exc}"
    try:
        get = libc.gnu_get_libc_version
    except AttributeError:
        return libm, libc, None, "the C library has no gnu_get_libc_version"
    get.argtypes = []
    get.restype = ctypes.c_char_p
    return libm, libc, get().decode(), None


_LIBM, _LIBC, GLIBC, LOAD_ERROR = _load()
MACHINE = platform.machine()


class _CpuidFeature(ctypes.Structure):
    """glibc's `struct cpuid_feature` (<sys/platform/x86.h>, glibc 2.33 and later): one leaf's CPUID registers, and
    the features glibc treats as active (after GLIBC_TUNABLES), as eax, ebx, ecx, edx."""
    _fields_ = [("cpuid", ctypes.c_uint * 4), ("active", ctypes.c_uint * 4)]


# (leaf index, register, bit) of the features glibc's x86_64 math ifuncs test (<bits/platform/x86.h>): FMA is
# CPUID_INDEX_1's ecx bit 12, AVX2 CPUID_INDEX_7's ebx bit 5, FMA4 CPUID_INDEX_80000001's ecx bit 16.
_FEATURES = {"FMA": (0, 2, 12), "AVX2": (1, 1, 5), "FMA4": (2, 2, 16)}


def active_features():
    """{feature: active?} as glibc sees them, or None off x86_64, before glibc 2.33, or without libc."""
    if MACHINE != "x86_64" or _LIBC is None:
        return None
    leaf = getattr(_LIBC, "__x86_get_cpuid_feature_leaf", None)
    if leaf is None:
        return None
    leaf.argtypes = [ctypes.c_uint]
    leaf.restype = ctypes.POINTER(_CpuidFeature)
    return {k: bool(leaf(i).contents.active[r] >> b & 1) for k, (i, r, b) in _FEATURES.items()}


def variant():
    """glibc's x86_64 ifunc choice for its math functions (sysdeps/x86_64/fpu/multiarch: ifunc-fma.h and
    ifunc-fma4.h), from the same active-feature bits its selectors test: 'fma' when FMA and AVX2 are active, else
    'fma4' when FMA4 is (ifunc-fma4.h's functions only), else 'sse2'; 'unknown' off x86_64 or before glibc 2.33."""
    on = active_features()
    if on is None:
        return "unknown"
    if on["FMA"] and on["AVX2"]:
        return "fma"
    return "fma4" if on["FMA4"] else "sse2"


# ── bits ──

def is_nan(b, w):
    """True when a bit pattern of width w (32 or 64) is a NaN."""
    m = 23 if w == 32 else 52
    e = 0xFF if w == 32 else 0x7FF
    return (b >> m) & e == e and b & ((1 << m) - 1) != 0


def is_inf(b, w):
    """True when a bit pattern of width w is +inf or -inf."""
    return b & ((1 << (w - 1)) - 1) == (0x7F800000 if w == 32 else 0x7FF0000000000000)


def ordered(b, w):
    """tests/ulp.cyr's ordered-integer line: the sign-magnitude bits onto two's complement, +0 and -0 one point."""
    sign = 1 << (w - 1)
    return -(b & (sign - 1)) if b & sign else b


def widen(b):
    """binary32 bits → the binary64 bits of the same value (exact; a NaN keeps its sign and payload and is quieted, as
    cvtss2sd does)."""
    if is_nan(b, 32):
        return (b >> 31) << 63 | 0x7FF8000000000000 | (b & 0x7FFFFF) << 29
    return struct.unpack("<Q", struct.pack("<d", mpfr_ref.from_bits32(b)))[0]


def narrow(b):
    """binary64 bits → binary32 bits, rounded to nearest even, overflow to ±inf (Rust's `as f32`, cvtsd2ss); a NaN
    keeps its sign and the top of its payload and is quieted."""
    if is_nan(b, 64):
        return (b >> 63) << 31 | 0x7FC00000 | (b >> 29) & 0x3FFFFF
    return struct.unpack("<I", struct.pack("<f", mpfr_ref.f32(mpfr_ref.from_bits(b))))[0]


def to_bits(x, w):
    """A Python value's bits at width w, for a call: a NaN that carries its pattern (gen.NaNBits of this width) keeps
    it, any other NaN is the quiet NaN of its sign; a binary32 argument must be a binary32 value."""
    pattern = getattr(x, "pattern", None)
    if pattern is not None and getattr(x, "width", None) == w:
        return pattern
    if x != x:
        neg = math.copysign(1.0, x) < 0
        if w == 32:
            return 0xFFC00000 if neg else 0x7FC00000
        return 0xFFF8000000000000 if neg else 0x7FF8000000000000
    if w == 64:
        return struct.unpack("<Q", struct.pack("<d", x))[0]
    if mpfr_ref.f32(x) != x:
        raise ValueError(f"{x!r} is not a binary32 value")
    return struct.unpack("<I", struct.pack("<f", x))[0]


def from_bits(b, w, nan=None):
    """The value of a result's bits: a NaN is `nan(b, w)` when given (gen.NaNBits keeps the bits), else a NaN of its
    sign."""
    if is_nan(b, w):
        if nan is not None:
            return nan(b, w)
        return math.copysign(math.nan, -1.0 if b >> (w - 1) else 1.0)
    return mpfr_ref.from_bits32(b) if w == 32 else mpfr_ref.from_bits(b)


def call_bits(name, *args):
    """glibc's `name` on exact bit patterns: the arguments reach it as they are (a signaling NaN included), and the
    result's bits come back as it returned them (a NaN's sign and payload included)."""
    if _LIBM is None:
        raise HostFailure(f"libm did not load ({LOAD_ERROR})")
    w, n = FUNCS[name]
    if len(args) != n:
        raise TypeError(f"{name} takes {n} argument{'s' if n > 1 else ''}, not {len(args)}")
    ty, fmt = (ctypes.c_float, "<I") if w == 32 else (ctypes.c_double, "<Q")
    result = getattr(_LIBM, name)(*[ty.from_buffer_copy(struct.pack(fmt, b)) for b in args])
    return struct.unpack(fmt, bytes(result))[0]


def _value(name, nan=None):
    """glibc's `name` on Python values (to_bits in, from_bits out)."""
    w = FUNCS[name][0]

    def call(*xs):
        return from_bits(call_bits(name, *(to_bits(x, w) for x in xs)), w, nan)
    call.__name__ = name
    return call


glibc = {name: _value(name) for name in FUNCS}


# ── 2.1.0's transcendentals as gen.Tier hooks ──

def _check_build(build):
    if build not in BUILDS:
        raise ValueError(f"build {build!r}: one of {BUILDS}")


def hooks(width, build="release", nan=None):
    """{hook: callable} of gen.Tier's transcendental hooks as 2.1.0's `build` runs them on x86_64 Linux (module
    docstring): binary32 expf, logf, powf and no sin or cos; binary64 exp, log, sin, cos, and pow, which the release
    build runs as exp2(y) when x is exactly 2.0. NaN results are `nan(bits, width)` when given."""
    _check_build(build)
    if width == 32:
        return {"exp": _value("expf", nan), "log": _value("logf", nan), "pow": _value("powf", nan),
                "sin": None, "cos": None}
    if width != 64:
        raise ValueError(f"width {width}: 32 or 64")
    pow_ = _value("pow", nan)
    if build == "release":
        exp2 = _value("exp2", nan)

        def pow_(x, y, _pow=pow_):
            return exp2(y) if to_bits(x, 64) == TWO else _pow(x, y)
    return {"exp": _value("exp", nan), "log": _value("log", nan), "pow": pow_, "sin": _value("sin", nan),
            "cos": _value("cos", nan)}


def glibc_tier(width, build="release"):
    """A gen.Tier of this width whose transcendental hooks are glibc's, as 2.1.0's `build` runs them; a NaN result is a
    gen.NaNBits carrying glibc's bits."""
    import gen
    t = gen.Tier(width)
    for k, v in hooks(width, build, gen.NaNBits).items():
        setattr(t, k, v)
    return t


@contextlib.contextmanager
def as_2_1_0(build="release", libm=None):
    """gen.T32's and gen.T64's hooks swapped for glibc's (hooks(width, build)) for the block, and gen's own restored on
    exit, an exception included. Yields the gen module. `libm` replaces `hooks` as the hooks' source (the self-test's
    model libm, on which it holds the hook check's rules)."""
    import gen
    libm = hooks if libm is None else libm
    saved = [(t, {k: getattr(t, k) for k in HOOKS}) for t in gen.TIERS]
    try:
        for t in gen.TIERS:
            for k, v in libm(t.width, build, gen.NaNBits).items():
                setattr(t, k, v)
        yield gen
    finally:
        for t, own in saved:
            for k, v in own.items():
                setattr(t, k, v)


# ── the comparison (tests/ulp.cyr's rule) ──

SAME, PAYLOAD, NAN_FLIP, INF_FLIP, ZERO_SIGN, ULP = "same", "payload", "NaN-ness", "infinity", "zero sign", "ulp"


def compare(got, want, w):
    """(kind, ulps) of a result's bits against the reference's: SAME (identical bits); PAYLOAD (two NaNs that differ
    in sign or payload only); a flip, NAN_FLIP (one NaN), INF_FLIP (an infinity against anything but itself) or
    ZERO_SIGN (+0 against -0); else ULP and the distance on the ordered-integer line."""
    if got == want:
        return SAME, 0
    gn, wn = is_nan(got, w), is_nan(want, w)
    if gn and wn:
        return PAYLOAD, 0
    if gn or wn:
        return NAN_FLIP, 0
    if is_inf(got, w) or is_inf(want, w):
        return INF_FLIP, 0
    d = abs(ordered(got, w) - ordered(want, w))
    return (ZERO_SIGN, 0) if d == 0 else (ULP, d)


def compare_all(got, want, w):
    """compare() over a row's outputs: (kind, ulps, the output's index) of the worst, the first of equals: a flip above
    a misrounding (the more ulps the worse), that above a NaN's payload, that above identical bits."""
    rank = {SAME: 0, PAYLOAD: 1, ULP: 2}
    found = [compare(a, b, w) + (k,) for k, (a, b) in enumerate(zip(got, want))]
    return max(found, key=lambda f: (rank.get(f[0], 3), f[1], -f[2]))


class Tally:
    """One group's counts: rows, misroundings (ulp) and the largest, flips by kind, NaN payload differences, and the
    first few differing rows."""

    def __init__(self):
        self.rows = self.ulp = self.payload = self.max_ulp = 0
        self.flips = collections.Counter()
        self.first = []

    def add(self, kind, ulps, example=None, keep=3):
        self.rows += 1
        if kind == SAME:
            return
        if kind == PAYLOAD:
            self.payload += 1
            return
        if kind == ULP:
            self.ulp += 1
            self.max_ulp = max(self.max_ulp, ulps)
        else:
            self.flips[kind] += 1
        if example is not None and len(self.first) < keep:
            self.first.append(example)

    def merge(self, other):
        """Adds another tally's counts (not its examples)."""
        self.rows += other.rows
        self.ulp += other.ulp
        self.payload += other.payload
        self.max_ulp = max(self.max_ulp, other.max_ulp)
        self.flips.update(other.flips)

    @property
    def nflips(self):
        return sum(self.flips.values())

    @property
    def differ(self):
        return self.ulp + self.nflips


# ── the spec's float-method calls ──

# Every std f32 / f64 method that lowers to a libm call, or could (rustc → LLVM intrinsic → x86_64 code generation).
# rustsrc's fact float_method_sites() scans rustsrc.FLOAT_METHODS (the self-test holds SCANNED to be among them) as
# `.name(` and `f32::name` / `f64::name` in rust-old/src's library code (comments and literals blanked by
# rustsrc.module_code), plus every `%` (a float `%` is fmod); --lowerings holds its answer to SITES_TEXT.
SCANNED = ("exp", "exp2", "exp_m1", "ln", "log", "log2", "log10", "ln_1p", "powf", "powi", "sqrt", "cbrt", "hypot",
           "sin", "cos", "tan", "sin_cos", "asin", "acos", "atan", "atan2", "sinh", "cosh", "tanh", "asinh", "acosh",
           "atanh", "mul_add", "floor", "ceil", "round", "round_ties_even", "trunc", "fract", "rem_euclid",
           "div_euclid", "gamma", "ln_gamma", "erf", "erfc", "recip", "to_degrees", "to_radians", "signum", "abs_sub",
           "midpoint", "lerp")

# The sites 2.1.0's library code has: method, width (the receiver's type, read by hand off the source at each site:
# the text SPEC_SHA256 names), sites.
SITES_TEXT = """
exp 32 energy.rs:93 energy.rs:97 energy.rs:124 physiology.rs:134 physiology.rs:297 proximity.rs:45
exp 64 actr.rs:55 curves.rs:104 curves.rs:155 intuition.rs:298 microbiology.rs:174 microbiology.rs:313
ln 32 affective.rs:91 traits/ocean.rs:132 traits/ocean.rs:135 physiology.rs:157 physiology.rs:157
ln 64 actr.rs:44 actr.rs:44 physiology.rs:358
powf 32 environment.rs:228 intuition.rs:457
powf 64 mood/types.rs:338
sin 64 rhythm.rs:92 rhythm.rs:240
cos 64 circadian.rs:162 circadian.rs:165 rhythm.rs:168
powi 32 mood/history.rs:164
sqrt 32 affective.rs:105 display_rules.rs:186 energy.rs:223 mood/baseline.rs:339 mood/history.rs:167
sqrt 32 mood/memory.rs:210 mood/memory.rs:210 mood/types.rs:179 mood/types.rs:376 regulation.rs:121 salience.rs:56
sqrt 32 traits/profile.rs:58 traits/profile.rs:58 traits/profile.rs:161
ceil 32 mood/damping.rs:66
round 32 traits/kind.rs:237 traits/profile.rs:266
rem_euclid 64 atomic_time.rs:180 circadian.rs:145
% i64 active_hours.rs:95 active_hours.rs:95
"""
# sha256 of rust-old/src's .rs files (spec_digest), the text SITES_TEXT's widths were read from (bhava 2.1.0).
SPEC_SHA256 = "c0654aa91e7c316debb6b59ee501e416dea1c2229fd3c785026daf3e48487ee8"
LOWERING = {
    ("exp", "32"): "glibc `expf`",
    ("exp", "64"): "glibc `exp`",
    ("ln", "32"): "glibc `logf`; the constant receivers (traits/ocean.rs:135, physiology.rs:157's divisor) folded at "
                  "opt-level >= 1",
    ("ln", "64"): "glibc `log`",
    ("powf", "32"): "glibc `powf` (a runtime exponent, and the literal 0.16, which LLVM does not rewrite)",
    ("powf", "64"): "glibc `exp2` at opt-level >= 1 (the literal base 2.0), `pow` at opt-level 0",
    ("sin", "64"): "glibc `sin`",
    ("cos", "64"): "glibc `cos`",
    ("powi", "32"): "`x·x` inline (`mulss`) at opt-level >= 1; at opt-level 0 a call of compiler-builtins' "
                    "`__powisf2`, the same product; exact as one IEEE product",
    ("sqrt", "32"): "`sqrtss` inline; IEEE",
    ("ceil", "32"): "a `ceilf` libcall (probably compiler-builtins' weak one, else glibc's); exact",
    ("round", "32"): "a `roundf` libcall (probably compiler-builtins' weak one, else glibc's); exact",
    ("rem_euclid", "64"): "a `fmod` libcall (probably compiler-builtins' weak one, else glibc's), then an IEEE add; "
                          "exact fmod",
    ("%", "i64"): "integer remainder; no libm",
}


def sites():
    """collections.Counter of (method, width, site) from SITES_TEXT."""
    out = collections.Counter()
    for line in SITES_TEXT.strip().split("\n"):
        method, width, *where = line.split()
        for site in where:
            out[(method, width, site)] += 1
    return out


SITE_KEYS = frozenset(sites())


def spec_digest(spec):
    """sha256 of a spec's source: its .rs files under src, in path order, each as its path, its byte length and its
    bytes."""
    spec = pathlib.Path(spec)
    h = hashlib.sha256()
    for path in sorted(spec.rglob("*.rs"), key=lambda p: p.relative_to(spec).as_posix()):
        data = path.read_bytes()
        h.update(path.relative_to(spec).as_posix().encode() + b"\n" + str(len(data)).encode() + b"\n" + data)
    return h.hexdigest()


# ── the corpus ──

Row = collections.namedtuple("Row", "file line fn cls ins outs note")
Item = collections.namedtuple("Item", "row width family args ref")
CLASSES = ("A", "B", "C", "D", "T", "F")

# A class-C row's function → the glibc function 2.1.0 calls for it and its arity (`lower` adds the build's rules).
ROW_FNS = {"f32::exp": ("expf", 1), "f32::ln": ("logf", 1), "f32::powf": ("powf", 2), "f64::exp": ("exp", 1),
           "f64::ln": ("log", 1), "f64::powf": ("pow", 2), "f64::sin": ("sin", 1), "f64::cos": ("cos", 1)}

# The golden files whose class-C rows are a module's model output downstream of a transcendental (M1a on) → the gen.py
# builder that writes them. module_check measures each by rerunning that builder under as_2_1_0('release').
MODULE_MODELS = {"curves.tsv": "curves_rows", "rhythm.tsv": "rhythm_rows", "affective.tsv": "affective_rows",
                 "proximity.tsv": "proximity_rows", "energy.tsv": "energy_rows", "circadian.tsv": "circadian_rows",
                 "actr.tsv": "actr_rows", "environment.tsv": "environment_rows", "signal_tick.tsv": "signal_tick_rows",
                 "intuition.tsv": "intuition_rows", "physiology.tsv": "physiology_rows",
                 "microbiology.tsv": "microbiology_rows"}

# The golden files of the bridges whose class-C rows glibc never had a part in: 2.1.0 took those transcendentals from the
# sibling it called, which took them from a library this model does not have (ADR 010, Context). Their class-C rows are
# counted and named in the report, and not measured.
OTHER_LIBM = {"psychology.tsv": "bodh 1.1.0's exp, ln and pow, the libm crate 0.2.16's",
              "sociology.tsv": "sangha 1.1.0's ln, the libm crate 0.2.16's"}

# Row families: the note's bracketed text (gen.py's `extra`) → (family, the site it names).
GRID = "grid: specials, ranges, draws"
DECAY_FAMILY = "2.0f64.powf(-elapsed / h)"
FAMILIES = (
    ("wind_kmh.powf(0.16)", "environment.rs:228", r"wind_kmh\.powf\(0\.16\)"),
    ("product.powf(1.0 / count)", "intuition.rs:457", r"product\.powf\(1\.0 / [123]\)"),
    (DECAY_FAMILY, "mood/types.rs:338", r"the decay factor 2\^e|2\.0f64\.powf\(-\S+ / \S+\)"),
    ("5.0f32.ln()", "traits/ocean.rs:135", r"5\.0f32\.ln\(\): traits/ocean\.rs:135"),
    ("(1.0 + 5.0_f32).ln()", "physiology.rs:157", r"\(1\.0 \+ 5\.0_f32\)\.ln\(\): physiology\.rs:157"),
    ("a signaling NaN operand", "", r"pow with a signaling NaN"),
    ("binary32 midpoint (P2)", "", r"binary64 result 0x[0-9a-f]{16} is a binary32 midpoint \(P2\);.*"),
)
_FAMILY_RX = [(label, re.compile(rx)) for label, _, rx in FAMILIES]
SITE_OF = {label: site for label, site, _ in FAMILIES}
CONST_FAMILIES = ("5.0f32.ln()", "(1.0 + 5.0_f32).ln()")
MIDPOINT_FAMILY = "binary32 midpoint (P2)"
_EXTRA = re.compile(r" \[([^\[\]]*)\]$")

# The report's parts (module docstring).
V210, MIDPOINTS, NO_COUNTERPART = "2.1.0", "midpoints", "no counterpart"
PARTS = (V210, MIDPOINTS, NO_COUNTERPART)


def family_of(note):
    """A row's family: the FAMILIES entry its note's bracketed text names, GRID when it has none, else the text with
    its digits masked (a new kind of note is its own family, never merged into a known one)."""
    m = _EXTRA.search(note)
    if not m:
        return GRID
    extra = m.group(1)
    for label, rx in _FAMILY_RX:
        if rx.fullmatch(extra):
            return label
    return "note: " + re.sub(r"\d+", "#", extra)


def part_of(item):
    """The report's part a class-C row counts in: MIDPOINTS for the binary32 midpoint arguments; NO_COUNTERPART for a
    row of a site SITES_TEXT does not have at the row's width (the f64 tier's twin of a binary32 site) and for every
    `f64::powf` row outside the decay's family (2.1.0's one binary64 powf is the decay's: the self-test holds
    SITES_TEXT to it); else V210, a call 2.1.0 makes."""
    if item.family == MIDPOINT_FAMILY:
        return MIDPOINTS
    site = SITE_OF.get(item.family)
    if site and (item.row.fn.split("::", 1)[1], str(item.width), site) not in SITE_KEYS:
        return NO_COUNTERPART
    if item.row.fn == "f64::powf" and item.family != DECAY_FAMILY:
        return NO_COUNTERPART
    return V210


def token_bits(tok, w):
    """The bits of a float token of width w (`g:` and 8 lowercase hex digits, `f:` and 16), or None."""
    kind, digits = ("g:", 8) if w == 32 else ("f:", 16)
    if len(tok) == 2 + digits and tok.startswith(kind) and re.fullmatch(r"[0-9a-f]+", tok[2:]):
        return int(tok[2:], 16)
    return None


def split_line(line):
    """(fn, class, [input tokens], [output tokens], note) of one format-1 row line, or None when it is not one."""
    parts = line.split("\t", 4)
    if len(parts) != 5 or parts[1] not in CLASSES:
        return None
    fn, cls, ins, outs, note = parts
    return fn, cls, [] if ins == "-" else ins.split(" "), [] if outs == "-" else outs.split(" "), note


def parse_golden(name, text):
    """[Row] of one golden file's text, held to its header's `# rows: N` (format 1: scripts/oracle/golden.py)."""
    if "\r" in text:
        raise Refusal(f"{name}: a CR byte (a golden file is LF only): rewrite the corpus with `{WRITE}`")
    rows, declared = [], None
    for k, line in enumerate(text.split("\n"), 1):
        if not line:
            continue
        if line.startswith("#"):
            m = re.fullmatch(r"# rows: (\d+)", line)
            if m:
                declared = int(m.group(1))
            continue
        fields = split_line(line)
        if fields is None:
            raise Refusal(f"{name}:{k}: not a format-1 row ({line[:60]!r}): rewrite the corpus with `{WRITE}`")
        rows.append(Row(name, k, *fields))
    if declared != len(rows):
        raise Refusal(f"{name}: its header says `# rows: {declared}` and it has {len(rows)} rows: rewrite the corpus "
                      f"with `{WRITE}`")
    return rows


def read_digests(text):
    """{golden file name: sha256} of digests.txt's `<sha256>  tests/golden/<name>.tsv` lines (gen.py's format; the
    comment lines and the other generated files' lines aside)."""
    out = {}
    for line in text.split("\n"):
        m = re.fullmatch(r"([0-9a-f]{64})  tests/golden/([^/]+\.tsv)", line)
        if m:
            out[m.group(2)] = m.group(1)
    return out


def load_corpus(root):
    """[Row] of every golden .tsv file under root, in name order. Each file's sha256 is first held to its line in
    root's digests.txt: a .tsv file it does not list (or one that is not a regular file), a listed file that is
    missing, and a file whose digest differs (edited or stale) refuse, naming the command that writes or checks the
    corpus."""
    root = pathlib.Path(root)
    golden = root / "tests" / "golden"
    dpath = root / DIGESTS_REL
    if not dpath.is_file():
        raise Refusal(f"no {DIGESTS_REL} under {root}: the report measures the corpus it pins; give the repo root")
    want = read_digests(dpath.read_bytes().decode("utf-8", "replace"))
    if not want:
        raise Refusal(f"{root / DIGESTS_REL} lists no tests/golden/*.tsv file")
    if not golden.is_dir() or not any(golden.glob("*.tsv")):
        raise Refusal(f"no golden corpus in {golden}: it is generated and never committed; write it with `{WRITE}` "
                      f"from the repo root")
    for path in sorted(golden.glob("*.tsv")):
        if path.name not in want:
            raise Refusal(f"tests/golden/{path.name}: {DIGESTS_REL} does not list it, so gen.py does not write it: "
                          f"remove it, then `{CHECK}`")
        if not path.is_file():
            raise Refusal(f"tests/golden/{path.name} is not a regular file: remove it and rewrite the corpus with "
                          f"`{WRITE}`")
    rows = []
    for name in sorted(want):
        path = golden / name
        if not path.is_file():
            raise Refusal(f"tests/golden/{name} is missing: write the corpus with `{WRITE}`")
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != want[name]:
            raise Refusal(f"tests/golden/{name}: its sha256 is not its line in {DIGESTS_REL} (an edited or stale "
                          f"file): rewrite the corpus with `{WRITE}`, then `{CHECK}`")
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            raise Refusal(f"{name}: not UTF-8: rewrite the corpus with `{WRITE}`") from None
        rows += parse_golden(name, text)
    return rows


def class_c_items(corpus):
    """[Item] of every class-C row: its width, family, input bits and reference bits. Refuses a row whose function
    ROW_FNS does not map (naming each such function and its count) and a row whose tokens are not its width's."""
    unmapped = collections.Counter((r.file, r.fn) for r in corpus
                                   if r.cls == "C" and r.fn not in ROW_FNS and r.file not in MODULE_MODELS
                                   and r.file not in OTHER_LIBM)
    if unmapped:
        names = ", ".join(f"{fn} in {file} ({n} rows)" for (file, fn), n in sorted(unmapped.items()))
        raise Refusal(f"class-C rows with no glibc mapping: {names}. A row that is one call of a libm function gets a "
                      f"ROW_FNS entry; a module's row downstream of one is measured by running its gen.py model under "
                      f"as_2_1_0(), which this report must add for that module")
    items = []
    for r in corpus:
        if r.cls != "C" or r.file in MODULE_MODELS or r.file in OTHER_LIBM:
            continue
        w = 32 if r.fn.startswith("f32::") else 64
        args = [token_bits(t, w) for t in r.ins]
        outs = [token_bits(t, w) for t in r.outs]
        if len(args) != ROW_FNS[r.fn][1] or None in args or len(outs) != 1 or outs[0] is None:
            raise Refusal(f"{r.file}:{r.line}: {r.fn} wants {ROW_FNS[r.fn][1]} input and 1 output token of width {w}, "
                          f"has {r.ins} -> {r.outs}: rewrite the corpus with `{WRITE}`")
        items.append(Item(r, w, family_of(r.note), tuple(args), outs[0]))
    return items


def lower(item, build):
    """2.1.0's call for one class-C row in a build (for a row with no 2.1.0 counterpart, the call the build's hooks
    make): (label, glibc function, argument bits, post). `post` is 'narrow' for a compile-time fold: the binary64
    function at the widened argument, rounded to binary32."""
    fn, args = item.row.fn, item.args
    if fn == "f64::powf" and build == "release" and args[0] == TWO:
        return "exp2", "exp2", (args[1],), None
    if fn == "f32::ln" and build == "release" and item.family in CONST_FAMILIES:
        return "fold", "log", (widen(args[0]),), "narrow"
    name = ROW_FNS[fn][0]
    return name, name, args, None


def lower_hook(item):
    """The call as_2_1_0('release')'s hooks make for one row: lower(.., 'release') but `logf` for the two constant
    receivers, whose fold a value hook cannot see."""
    return lower(item, "debug" if item.family in CONST_FAMILIES else "release")


def result(low, got):
    """A lowered call's result bits from a {(function, argument bits): result bits} map."""
    _, name, args, post = low
    b = got[(name, args)]
    return narrow(b) if post == "narrow" else b


# ── the midpoint list and the exact lowerings ──

Mid = collections.namedtuple("Mid", "name args y64 r32 plain")
MID_FNS = {"exp": ("f32::exp", "expf"), "ln": ("f32::ln", "logf"), "powf": ("f32::powf", "powf")}


def parse_midpoints(text):
    """[Mid] of scripts/oracle/midpoints32.tsv's rows (gen.midpoints32 checks every column against MPFR): the function,
    the binary32 arguments' bits, the binary64 midpoint, the correctly rounded binary32, and plain narrowing's verdict,
    which this checks against narrow(y64)."""
    out = []
    for k, line in enumerate(text.split("\n"), 1):
        if not line or line.startswith("#") or line.startswith("count\t"):
            continue
        f = line.split("\t")
        if len(f) != 5 or f[0] not in MID_FNS or f[4] not in ("right", "wrong"):
            raise Refusal(f"midpoints32.tsv:{k}: not a midpoint row ({line[:60]!r})")
        try:
            args = tuple(int(a, 16) for a in f[1].split(","))
            mid = Mid(f[0], args, int(f[2], 16), int(f[3], 16), f[4])
        except ValueError:
            raise Refusal(f"midpoints32.tsv:{k}: a field is not hex ({line[:60]!r})") from None
        if len(args) != FUNCS[MID_FNS[f[0]][1]][1] or (narrow(mid.y64) == mid.r32) != (mid.plain == "right"):
            raise Refusal(f"midpoints32.tsv:{k}: its arguments or its right / wrong do not fit ({line[:60]!r})")
        out.append(mid)
    return out


EXACT = {"f32::ceil": "ceilf", "f64::ceil": "ceil", "f32::round": "roundf", "f64::round": "round",
         "f64::rem_euclid": "fmod"}


def exact_items(corpus):
    """[(row, width, glibc function, argument bits, reference bits)] of the class-A rows of the exact lowerings."""
    out = []
    for r in corpus:
        if r.cls != "A" or r.fn not in EXACT:
            continue
        w = 32 if r.fn.startswith("f32::") else 64
        args = tuple(token_bits(t, w) for t in r.ins)
        outs = [token_bits(t, w) for t in r.outs]
        if len(args) != FUNCS[EXACT[r.fn]][1] or None in args or len(outs) != 1 or outs[0] is None:
            raise Refusal(f"{r.file}:{r.line}: {r.fn} has tokens {r.ins} -> {r.outs}: rewrite the corpus with "
                          f"`{WRITE}`")
        out.append((r, w, EXACT[r.fn], args, outs[0]))
    return out


def exact_result(fn, name, args, got):
    """2.1.0's bits for an exact-lowering row: glibc's ceil / round, or rem_euclid as std writes it (`let r = self %
    rhs; if r < 0.0 { r + rhs.abs() } else { r }`: glibc's fmod, then one IEEE add, which Python's float add is)."""
    b = got[(name, args)]
    if fn != "f64::rem_euclid" or is_nan(b, 64):
        return b
    r = mpfr_ref.from_bits(b)
    if r < 0.0:
        return struct.unpack("<Q", struct.pack("<d", r + abs(mpfr_ref.from_bits(args[1]))))[0]
    return b


# ── the child run (the SSE2 variant) ──

def parse_child(stdout, n):
    """(glibc version, ifunc variant, [result bits]) of a child run's answer to n calls; HostFailure on anything
    outside the --calls protocol."""
    try:
        out = json.loads(stdout)
        version, var, bits = out["glibc"], out["variant"], out["bits"]
    except (ValueError, KeyError, TypeError) as exc:
        raise HostFailure(f"the child run's answer is not --calls's protocol ({type(exc).__name__}: {exc}): "
                          f"{stdout[:120]!r}") from None
    if not isinstance(bits, list) or len(bits) != n or \
            not all(type(b) is int and 0 <= b < 1 << 64 for b in bits):
        raise HostFailure(f"the child run answered {len(bits) if isinstance(bits, list) else bits!r} results, not "
                          f"{n} bit patterns")
    return version, var, bits


def child_bits(calls):
    """[result bits] of the calls in a child run of this file under SSE2_TUNABLES. HostFailure when the run does not
    start, fails, times out, answers outside the protocol, names another glibc, or reports a variant other than
    'sse2' (the tunable did not take effect)."""
    env = dict(os.environ)
    env["GLIBC_TUNABLES"] = SSE2_TUNABLES
    try:
        p = subprocess.run([sys.executable, "-I", "-B", str(pathlib.Path(__file__).resolve()), "--calls"],
                           input=json.dumps({"calls": [[n, list(a)] for n, a in calls]}), capture_output=True,
                           text=True, env=env, check=False, timeout=CHILD_TIMEOUT)
    except subprocess.TimeoutExpired:
        raise HostFailure(f"the child run under GLIBC_TUNABLES={SSE2_TUNABLES} did not answer within "
                          f"{CHILD_TIMEOUT} s") from None
    except OSError as exc:
        raise HostFailure(f"the child run did not start: {exc}") from None
    if p.returncode != 0:
        raise HostFailure(f"the child run under GLIBC_TUNABLES={SSE2_TUNABLES} failed ({p.returncode}): "
                          f"{p.stderr.strip()[-300:]}")
    version, var, bits = parse_child(p.stdout, len(calls))
    if version != GLIBC:
        raise HostFailure(f"the child run answered for glibc {version}, not this host's glibc {GLIBC}")
    if var != "sse2":
        raise HostFailure(f"the child run under GLIBC_TUNABLES={SSE2_TUNABLES} reports glibc's ifunc variant {var!r}, "
                          f"not 'sse2': the tunable did not take effect (a glibc built without tunables, a "
                          f"secure-execution process, or a tunable this glibc does not know)")
    return bits


def _calls_mode():
    """The child run: {"calls": [[function, [argument bits]], ...]} on stdin → {"glibc", "variant", "bits"} on
    stdout."""
    if GLIBC is None:
        print(f"libm_model --calls: no glibc ({LOAD_ERROR})", file=sys.stderr)
        return 2
    calls = json.loads(sys.stdin.read())["calls"]
    bits = [call_bits(name, *args) for name, args in calls]
    print(json.dumps({"glibc": GLIBC, "variant": variant(), "bits": bits}))
    return 0


# ── the hook check ──

# Rows the rerun under as_2_1_0() may change through their inputs: fn → (input width, output width, the row's
# function of its one input's bits). gen.math_rows feeds `f64::as_f32` with decay and trig results.
DOWNSTREAM = {"f64::as_f32": (64, 32, narrow)}
# Functions whose model code may call MPFR instead of the tier's hook: fn → why. None may: every gen.py model calls
# T32's / T64's hooks (math_rows' sin and cos too, since M0 part 2b), so any bypass stops the hook check, whether a
# class-C row shows it or only the tripwire on mpfr_ref._call does.
KNOWN_BYPASS = {}
# mpfr_ref._call's (function, precision) → the row function a model calling it outside the tier's hooks bypasses.
MPFR_ROW = {("exp", 24): "f32::exp", ("log", 24): "f32::ln", ("pow", 24): "f32::powf", ("exp", 53): "f64::exp",
            ("log", 53): "f64::ln", ("pow", 53): "f64::powf", ("sin", 53): "f64::sin", ("cos", 53): "f64::cos"}


def hook_check(root, corpus, items, hook_lows, host, model=None, libm=None):
    """gen.math_rows() run with gen's own hooks (it must write math.tsv's rows exactly) and under as_2_1_0('release'),
    row by row against the corpus (module docstring). Raises Refusal on any row the rules do not allow. Returns the
    counts. The self-test passes its own `model` (for gen.math_rows; root None leaves gen's root as it is) and `libm`
    (for as_2_1_0's), so that each rule is seen to refuse."""
    want = [r for r in corpus if r.file == "math.tsv"]
    if not want:
        raise Refusal(f"the hook check: the corpus has no math.tsv rows: write the corpus with `{WRITE}`")
    try:
        import gen
        if root is not None:
            gen.rs.set_root(root)
        model = gen.math_rows if model is None else model
    except Exception as exc:  # noqa: BLE001  (a broken generator is the tool failing)
        raise Refusal(f"the hook check cannot import gen.py: {type(exc).__name__}: {exc}") from None
    # Every result the rerun's glibc hooks return, by width: a DOWNSTREAM row's new input must be one of them.
    produced = {32: set(), 64: set()}
    # MPFR transcendentals the rerun calls outside a hook, by the row function they stand for. `depth` is the hooks
    # running, so a model libm that calls MPFR itself (the self-test's) is not counted.
    outside, depth, real_call = collections.Counter(), [0], mpfr_ref._call

    def tripwire(fmt, name, args):
        if not depth[0]:
            outside[MPFR_ROW.get((name, fmt[0]), f"MPFR {name} at {fmt[0]} bits")] += 1
        return real_call(fmt, name, args)

    def logged(hook, w):
        def call(*xs):
            depth[0] += 1
            try:
                r = hook(*xs)
            finally:
                depth[0] -= 1
            produced[w].add(to_bits(r, w))
            return r
        return call
    try:
        own = model().rows
        with as_2_1_0("release", libm):
            for t in gen.TIERS:
                for k in HOOKS:
                    if getattr(t, k) is not None:
                        setattr(t, k, logged(getattr(t, k), t.width))
            mpfr_ref._call = tripwire
            try:
                got = model().rows
            finally:
                mpfr_ref._call = real_call
    except Exception as exc:  # noqa: BLE001  (the model failing is the tool failing)
        raise Refusal(f"the hook check: gen.math_rows() failed: {type(exc).__name__}: {exc}") from None
    if len(own) != len(want):
        raise Refusal(f"the hook check: gen.math_rows() writes {len(own):,} rows, math.tsv has {len(want):,}: the "
                      f"model or the corpus changed; run `{CHECK}`")
    for r, line in zip(want, own):
        if split_line(line) != (r.fn, r.cls, r.ins, r.outs, r.note):
            raise Refusal(f"the hook check: gen.math_rows() does not write math.tsv:{r.line} ({r.fn}): the model or "
                          f"the corpus changed; run `{CHECK}`")
    if len(got) != len(want):
        raise Refusal(f"the hook check: gen.math_rows() under glibc's hooks writes {len(got):,} rows, not "
                      f"{len(want):,}")
    direct = {(it.row.file, it.row.line): (it, low) for it, low in zip(items, hook_lows)}
    out = {"rows": len(want), "unchanged": 0, "direct": 0, "ref_payload": 0,
           "downstream": collections.Counter(), "bypassed": collections.Counter()}
    for r, line in zip(want, got):
        fields = split_line(line)
        if fields is None or (fields[0], fields[1]) != (r.fn, r.cls):
            raise Refusal(f"the hook check: math.tsv:{r.line} is {r.fn} ({r.cls}), the rerun under glibc's hooks wrote "
                          f"{line[:60]!r}")
        fn, _, ins, outs, _ = fields
        hit = direct.get((r.file, r.line))
        where = f"the hook check: math.tsv:{r.line} {_call_text(r)}"
        if ins != r.ins:
            spec = DOWNSTREAM.get(fn)
            if spec is None:
                raise Refusal(f"{where}: the rerun under glibc's hooks changed its inputs, and {fn} is not a function "
                              f"known to take a transcendental's result (DOWNSTREAM)")
            win, wout, f = spec
            bits = [token_bits(t, win) for t in ins]
            ob = token_bits(outs[0], wout) if len(outs) == 1 else None
            if len(bits) != 1 or bits[0] is None or ob is None:
                raise Refusal(f"{where}: the rerun wrote {ins} -> {outs}, not one width-{win} input and one "
                              f"width-{wout} output")
            if bits[0] not in produced[win]:
                raise Refusal(f"{where}: its new input {ins[0]} is no result the rerun's glibc hooks returned")
            if compare(ob, f(bits[0]), wout)[0] not in (SAME, PAYLOAD):
                raise Refusal(f"{where}: the rerun's output {outs[0]} is not {fn} of its new input {ins[0]} "
                              f"({_hex(f(bits[0]), wout)})")
            out["downstream"][fn] += 1
            continue
        if outs == r.outs:
            if hit and result(hit[1], host) != hit[0].ref:
                out["bypassed"][fn] += 1
            else:
                out["unchanged"] += 1
            continue
        if not hit or len(outs) != 1 or token_bits(outs[0], hit[0].width) is None:
            raise Refusal(f"{where} ({r.fn}, class {r.cls}): the rerun changed it with its inputs kept, and no glibc "
                          f"call accounts for it")
        b = token_bits(outs[0], hit[0].width)
        if b != result(hit[1], host):
            raise Refusal(f"{where}: the rerun gives {outs[0]}, the direct recomputation "
                          f"{_hex(result(hit[1], host), hit[0].width)}")
        out["direct"] += 1
        out["ref_payload"] += compare(b, hit[0].ref, hit[0].width)[0] == PAYLOAD
    unknown = sorted(fn for fn in out["bypassed"] if fn not in KNOWN_BYPASS)
    if unknown:
        raise Refusal(f"the hook check: the rerun under glibc's hooks keeps {', '.join(unknown)} rows at the reference "
                      f"where glibc's bits differ: that model code calls MPFR instead of the tier's hook, so class F "
                      f"would under-report it (KNOWN_BYPASS names the bypasses allowed)")
    out["outside"] = outside
    unknown = sorted(fn for fn in outside if fn not in KNOWN_BYPASS)
    if unknown:
        raise Refusal(f"the hook check: the rerun under glibc's hooks calls MPFR outside the tier's hooks "
                      f"({', '.join(f'{fn} {outside[fn]:,} times' for fn in unknown)}): that model code bypasses the "
                      f"tier's hook, so class F would under-report it (KNOWN_BYPASS names the bypasses allowed)")
    return out


# ── the report ──

ORDER = ("expf", "logf", "fold", "powf", "exp", "log", "pow", "exp2", "sin", "cos")
RUST = {"expf": "f32::exp", "logf": "f32::ln", "fold": "f32::ln of a constant", "powf": "f32::powf",
        "exp": "f64::exp", "log": "f64::ln", "pow": "f64::powf", "exp2": "f64::powf, base 2.0", "sin": "f64::sin",
        "cos": "f64::cos"}
GLIBC_OF = {"fold": "log → binary32 (fold)"}
Measure = collections.namedtuple("Measure", "by_fn by_family disagree disagree_first")


def measure(pairs, results):
    """Tallies of (item, lowered call) pairs for each measured variant: by glibc label, by family key (file, fn,
    family, label), and the rows where the first two variants' bits differ."""
    names = [v for v, _ in results]
    by_fn = {v: collections.defaultdict(Tally) for v in names}
    by_family = {v: collections.defaultdict(Tally) for v in names}
    disagree = collections.Counter()
    disagree_first = collections.defaultdict(list)
    for it, low in pairs:
        label = low[0]
        key = (it.row.file, it.row.fn, it.family, label)
        got = []
        for v, res in results:
            b = result(low, res)
            got.append(b)
            kind, ulps = compare(b, it.ref, it.width)
            by_fn[v][label].add(kind, ulps, (it.row, b, kind, ulps))
            by_family[v][key].add(kind, ulps)
        if len(got) > 1 and got[0] != got[1]:
            disagree[label] += 1
            if len(disagree_first[label]) < 3:
                disagree_first[label].append((it, got))
    return Measure(by_fn, by_family, disagree, disagree_first)


def _call_text(row):
    """A row's call as its note renders it (Rust's Debug text), before ` -> `."""
    return row.note.split(" -> ")[0]


def _hex(b, w):
    return f"0x{b:0{w // 4}x}"


def _what(kind, ulps):
    return f"{ulps:,} ulp" if kind == ULP else f"{kind} flip"


def _cells(tallies, attr):
    return " / ".join(f"{getattr(t, attr):,}" for t in tallies)


def _fn_table(p, m, names):
    """Prints a part's table by glibc function; returns its totals per variant."""
    vs = " / ".join(names)
    p(f"| glibc function | Rust | Rows | Misrounded ({vs}) | Max ulp | Flips | NaN payload only | Variants disagree |")
    p("|---|---|---:|---:|---:|---:|---:|---:|")
    totals = [Tally() for _ in names]
    for label in ORDER:
        if label not in m.by_fn[names[0]]:
            continue
        ts = [m.by_fn[v][label] for v in names]
        for k, t in enumerate(ts):
            totals[k].merge(t)
        p(f"| `{GLIBC_OF.get(label, label)}` | `{RUST[label]}` | {ts[0].rows:,} | {_cells(ts, 'ulp')} | "
          f"{_cells(ts, 'max_ulp')} | {_cells(ts, 'nflips')} | {_cells(ts, 'payload')} | "
          f"{m.disagree[label] if len(names) > 1 else '-'} |")
    p(f"| **all** | | **{totals[0].rows:,}** | **{_cells(totals, 'ulp')}** | **{_cells(totals, 'max_ulp')}** | "
      f"**{_cells(totals, 'nflips')}** | **{_cells(totals, 'payload')}** | "
      f"**{sum(m.disagree.values()) if len(names) > 1 else '-'}** |")
    return totals


def _wrong_rows(p, m, names, what):
    """Prints a part's first misrounded or flipped rows in the host's variant, and its rows where the variants'
    bits differ."""
    p()
    p(f"{names[0]} variant, {what} (first three per function):")
    any_ = False
    for label in ORDER:
        t = m.by_fn[names[0]].get(label)
        for row, b, kind, ulps in (t.first if t else []):
            w = 32 if row.fn.startswith("f32::") else 64
            p(f"- `{GLIBC_OF.get(label, label)}`: {_call_text(row)} (golden {row.file}:{row.line}): glibc "
              f"{_hex(b, w)}, reference {_hex(token_bits(row.outs[0], w), w)}, {_what(kind, ulps)}")
            any_ = True
    if not any_:
        p("- none")
    if len(names) > 1:
        p()
        p(f"{what.capitalize()}, where the {names[1]} variant's bits differ from the {names[0]} variant's (first three "
          f"per function):")
        if not m.disagree:
            p("- none")
        for label in ORDER:
            for it, got in m.disagree_first.get(label, []):
                p(f"- `{GLIBC_OF.get(label, label)}`: {_call_text(it.row)} (golden {it.row.file}:{it.row.line}): "
                  f"{names[0]} {_hex(got[0], it.width)}, {names[1]} {_hex(got[1], it.width)}, reference "
                  f"{_hex(it.ref, it.width)}")


def module_check(root, corpus, libm=None):
    """{(file, fn): Tally} of MODULE_MODELS's measured rows: each builder must write its file's rows exactly with gen's
    own hooks (else the model or the corpus changed); rerun under as_2_1_0('release', libm) with MPFR's `_call` swapped
    for a tripwire, every row must keep its function, class and inputs, and the tripwire must see no MPFR transcendental
    outside a hook (a bypass would hide glibc's bits). The measured rows are the class-C ones and the trajectories
    (class T) whose outputs are all floats; any other row must keep its outputs. A measured row's outputs, all binary64
    or all binary32, are compared with the corpus's by tests/ulp.cyr's rule, and the row counted by the worst of them.
    Raises Refusal."""
    try:
        import gen
        if root is not None:
            gen.rs.set_root(root)
    except Exception as exc:  # noqa: BLE001  (a broken generator is the tool failing)
        raise Refusal(f"the module check cannot import gen.py: {type(exc).__name__}: {exc}") from None
    out = {}
    for name, builder in MODULE_MODELS.items():
        want = [r for r in corpus if r.file == name]
        if not want:
            raise Refusal(f"the module check: the corpus has no {name} rows: write the corpus with `{WRITE}`")
        outside, depth, real_call = [0], [0], mpfr_ref._call

        def tripwire(fmt, fname, args):
            if not depth[0]:
                outside[0] += 1
            return real_call(fmt, fname, args)

        def counted(hook):
            def call(*xs):
                depth[0] += 1
                try:
                    return hook(*xs)
                finally:
                    depth[0] -= 1
            return call
        try:
            own = getattr(gen, builder)().rows
            with as_2_1_0("release", libm):
                for t in gen.TIERS:
                    for k in HOOKS:
                        if getattr(t, k) is not None:
                            setattr(t, k, counted(getattr(t, k)))
                mpfr_ref._call = tripwire
                try:
                    got = getattr(gen, builder)().rows
                finally:
                    mpfr_ref._call = real_call
        except Exception as exc:  # noqa: BLE001  (the model failing is the tool failing)
            raise Refusal(f"the module check: gen.{builder}() failed: {type(exc).__name__}: {exc}") from None
        if len(own) != len(want) or any(split_line(line) != (r.fn, r.cls, r.ins, r.outs, r.note)
                                        for r, line in zip(want, own)):
            raise Refusal(f"the module check: gen.{builder}() does not write {name}: the model or the corpus "
                          f"changed; run `{CHECK}`")
        if outside[0]:
            raise Refusal(f"the module check: gen.{builder}() under glibc's hooks called MPFR {outside[0]:,} times "
                          f"outside the tier's hooks: its model code must call the tier's exp / log / pow")
        if len(got) != len(want):
            raise Refusal(f"the module check: gen.{builder}() under glibc's hooks writes {len(got):,} rows, not "
                          f"{len(want):,}")
        for r, line in zip(want, got):
            fields = split_line(line)
            where = f"the module check: {name}:{r.line} ({r.fn})"
            if fields is None or fields[:3] != (r.fn, r.cls, r.ins):
                raise Refusal(f"{where}: the rerun under glibc's hooks changed its function, class or inputs")
            if r.cls != "C" and not (r.cls == "T" and r.outs and all(x[:2] in ("g:", "f:") for x in r.outs)):
                if fields[3] != r.outs:
                    raise Refusal(f"{where}: a class-{r.cls} row's outputs changed under glibc's hooks")
                continue
            w = 32 if r.outs and r.outs[0].startswith("g:") else 64
            ref, b = [token_bits(x, w) for x in r.outs], [token_bits(x, w) for x in fields[3]]
            if not ref or len(ref) != len(b) or None in ref or None in b:
                raise Refusal(f"{where}: a class-C row needs float outputs of one width, has {r.outs[:8]} -> "
                              f"{fields[3][:8]}")
            kind, d, k = compare_all(b, ref, w)
            out.setdefault((name, r.fn), Tally()).add(kind, d, (r.line, _hex(b[k], w), _hex(ref[k], w)))
    return out


def report(root):
    """The class F (1) report (module docstring), printed only once every check has passed. Returns 0; raises Refusal
    or HostFailure."""
    root = pathlib.Path(root)
    corpus = load_corpus(root)
    items = class_c_items(corpus)
    mids = parse_midpoints((HERE / "midpoints32.tsv").read_bytes().decode("utf-8"))
    exact = exact_items(corpus)
    corpus_mids = sorted((it.row.fn, it.args, it.ref) for it in items if it.family == MIDPOINT_FAMILY)
    if corpus_mids != sorted((MID_FNS[m.name][0], m.args, m.r32) for m in mids):
        raise Refusal(f"the corpus's midpoint rows ({len(corpus_mids)}) are not midpoints32.tsv's ({len(mids)}): "
                      f"rewrite the corpus with `{WRITE}`")

    # Every distinct call, computed here (the host's variant) and, when that is FMA or FMA4, in the SSE2 child run.
    lows = {b: [lower(it, b) for it in items] for b in BUILDS}
    hook_lows = [lower_hook(it) for it in items]
    calls = {}
    for low in lows["release"] + lows["debug"] + hook_lows:
        calls.setdefault((low[1], low[2]), None)
    for m in mids:
        calls.setdefault((MID_FNS[m.name][1], m.args), None)
    for _, _, name, args, _ in exact:
        calls.setdefault((name, args), None)
    order = list(calls)
    host_variant = variant()
    host = {c: call_bits(c[0], *c[1]) for c in order}
    results = [(host_variant, host)]
    if host_variant in ("fma", "fma4"):
        results.append(("sse2", dict(zip(order, child_bits(order)))))
    names = [v for v, _ in results]
    vs = " / ".join(names)
    hk = hook_check(root, corpus, items, hook_lows, host)
    mods = module_check(root, corpus)

    part = [part_of(it) for it in items]
    pairs = {P: [(it, low) for it, low, q in zip(items, lows["release"], part) if q == P] for P in PARTS}
    ms = {P: measure(pairs[P], results) for P in PARTS}

    out = []

    def p(s=""):
        out.append(s)

    on = active_features()
    feats = ", ".join(f"{k} {'on' if v else 'off'}" for k, v in on.items()) if on else "not readable"
    files = collections.Counter(it.row.file for it in items)
    n = {P: len(pairs[P]) for P in PARTS}
    p("libm_model --report: class F (1), bhava 2.1.0's bits on x86_64 Linux modelled with glibc's libm, against the "
      "reference")
    p()
    p(f"- host: glibc {GLIBC} on {MACHINE}; glibc's ifunc variant: {host_variant} ({feats})")
    if MACHINE != "x86_64":
        p("- the host is not x86_64: these are its own glibc's bits, not x86_64's (class F (1) models x86_64)")
    if len(results) > 1:
        p(f"- also measured: sse2, in a child run under GLIBC_TUNABLES={SSE2_TUNABLES} (its glibc reports the sse2 "
          f"variant)")
    elif host_variant == "sse2":
        p("- the host's variant is already SSE2: one variant measured")
    else:
        p("- glibc's ifunc variant is not readable (not x86_64, or glibc before 2.33): the host's bits only")
    p(f"- reference: tests/golden's values, each file's sha256 equal to its line in {DIGESTS_REL}; gen.py's math model "
      f"writes math.tsv's {hk['rows']:,} rows exactly (the hook check)")
    p(f"- {len(items):,} class-C rows ({', '.join(f'{f} {k:,}' for f, k in sorted(files.items()))}): "
      f"{n[V210]:,} model a call 2.1.0 makes (the headline); {n[MIDPOINTS]:,} are the binary32 midpoint arguments "
      f"(their own section); {n[NO_COUNTERPART]:,} are f64-tier rows with no 2.1.0 counterpart (their own section); "
      f"{sum(1 for r in corpus if r.cls == 'T'):,} class-T rows")
    p("- build: release (opt-level >= 1) unless a section says otherwise; measured, never gated (plan §6.1)")
    p("- each cell with two values is the host's variant / the other's; ulps are of the result's own precision")

    p()
    p(f"## 2.1.0's calls, by glibc function ({n[V210]:,} rows)")
    p()
    totals = _fn_table(p, ms[V210], names)

    p()
    p("## By row family")
    p()
    p(f"| Part | File | Row | Family | Site | glibc | Rows | Misrounded ({vs}) | Max ulp | Flips | NaN payload only |")
    p("|---|---|---|---|---|---|---:|---:|---:|---:|---:|")
    for P in PARTS:
        m = ms[P]
        for key in sorted(m.by_family[names[0]], key=lambda k: (k[0], k[1], k[2] != GRID, k[2], ORDER.index(k[3]))):
            file, fn, fam, label = key
            ts = [m.by_family[v][key] for v in names]
            site = SITE_OF.get(fam, "") or "-"
            if P == NO_COUNTERPART and site != "-":
                site = f"none ({site} is binary32 in 2.1.0)"
            p(f"| {P} | {file} | `{fn}` | {fam} | {site} | `{GLIBC_OF.get(label, label)}` | {ts[0].rows:,} | "
              f"{_cells(ts, 'ulp')} | {_cells(ts, 'max_ulp')} | {_cells(ts, 'nflips')} | {_cells(ts, 'payload')} |")

    p()
    p("## The first rows of 2.1.0's calls glibc gets wrong")
    _wrong_rows(p, ms[V210], names, "2.1.0's calls")

    # The debug build: only 2.1.0's rows whose call differs from the release build's.
    p()
    p("## The debug build (opt-level 0)")
    p()
    p("2.1.0 built at opt-level 0 calls `pow(2.0, y)` where the release build calls `exp2(y)`, and `logf` at run time "
      "for the two constant receivers the release build folds. Only those rows of 2.1.0's calls differ:")
    p()
    p(f"| Row | Family | Rows | Release call: misrounded ({vs}) | Max ulp | Debug call: misrounded | Max ulp | "
      f"Release ≠ debug |")
    p("|---|---|---:|---|---:|---|---:|---:|")
    groups = collections.defaultdict(list)
    for it, rel, dbg, q in zip(items, lows["release"], lows["debug"], part):
        if q == V210 and rel[0] != dbg[0]:
            groups[(it.row.fn, it.family, rel[0], dbg[0])].append((it, rel, dbg))
    for (fn, fam, rl, dl), members in sorted(groups.items()):
        rt = [Tally() for _ in names]
        dt = [Tally() for _ in names]
        split = 0
        for it, rel, dbg in members:
            for k, (_, res) in enumerate(results):
                rb, db = result(rel, res), result(dbg, res)
                rt[k].add(*compare(rb, it.ref, it.width))
                dt[k].add(*compare(db, it.ref, it.width))
                split += k == 0 and rb != db
        p(f"| `{fn}` | {fam} | {len(members):,} | `{GLIBC_OF.get(rl, rl)}`: {_cells(rt, 'differ')} | "
          f"{_cells(rt, 'max_ulp')} | `{dl}`: {_cells(dt, 'differ')} | {_cells(dt, 'max_ulp')} | {split:,} |")
    p()
    for it, rel, dbg in (m for (_, fam, _, _), mm in sorted(groups.items()) if fam in CONST_FAMILIES for m in mm):
        p(f"- {_call_text(it.row)}: the release fold f32(log(x)) gives {_hex(result(rel, host), 32)}, `logf` "
          f"{_hex(result(dbg, host), 32)}, the reference {_hex(it.ref, 32)}")

    # The midpoint arguments.
    p()
    p("## The binary32 midpoint arguments (scripts/oracle/midpoints32.tsv)")
    p()
    p(f"midpoints.tsv's {n[MIDPOINTS]:,} class-C rows, checked equal to this list, counted here and not in the "
      "headline. Each argument's correctly rounded binary64 result is a binary32 midpoint, so plain narrowing decides "
      "it by ties to even; the correctly rounded binary32 is the neighbour on the exact value's side.")
    p()
    p(f"| Function | Argument(s) | binary64 midpoint | Correctly rounded | Plain narrowing | glibc ({vs}) |")
    p("|---|---|---|---|---|---|")
    right = [0 for _ in names]
    for mid in mids:
        name = MID_FNS[mid.name][1]
        cells = []
        for k, (_, res) in enumerate(results):
            b = res[(name, mid.args)]
            right[k] += b == mid.r32
            cells.append(_hex(b, 32) + ("" if b == mid.r32 else f" ({_what(*compare(b, mid.r32, 32))})"))
        p(f"| `{name}` | {', '.join(_hex(a, 32) for a in mid.args)} | {_hex(mid.y64, 64)} | {_hex(mid.r32, 32)} | "
          f"{_hex(narrow(mid.y64), 32)} ({mid.plain}) | {' / '.join(cells)} |")
    p()
    p(f"glibc returns the correctly rounded binary32 on {' / '.join(f'{r} of {len(mids)}' for r in right)} ({vs}); "
      f"plain narrowing on {sum(mid.plain == 'right' for mid in mids)} of {len(mids)}.")

    # The rows with no 2.1.0 counterpart.
    p()
    p(f"## Rows with no 2.1.0 counterpart ({n[NO_COUNTERPART]:,} rows, the f64 tier's)")
    p()
    p("2.1.0 runs environment.rs:228, intuition.rs:457, traits/ocean.rs:135 and physiology.rs:157 in binary32, and its "
      "one binary64 powf is the decay's (mood/types.rs:338, `exp2` in a release build), so these f64-tier rows "
      "(3.1.0) model no call of 2.1.0's. Each is measured with the call as_2_1_0()'s binary64 hooks make (`pow`; "
      "`exp2` for the base 2.0 in the release build; `log`), for reference only:")
    p()
    other = _fn_table(p, ms[NO_COUNTERPART], names)
    _wrong_rows(p, ms[NO_COUNTERPART], names, "rows with no 2.1.0 counterpart")

    # The exact lowerings.
    p()
    p("## The exact lowerings (class A)")
    p()
    p("2.1.0's `ceil`, `round` and `rem_euclid` are `ceilf` / `ceil`, `roundf` / `round` and `fmod` libcalls, which a "
      "Rust >= 1.89 link probably resolves to compiler-builtins' weak definitions rather than glibc's (module "
      "docstring). The functions are exact, so any correct implementation gives these bits on every non-NaN argument; "
      "measured here with glibc's:")
    p()
    p(f"| Rust | glibc | Rows | Differ ({vs}) | NaN payload only |")
    p("|---|---|---:|---:|---:|")
    ex_t = collections.defaultdict(lambda: [Tally() for _ in names])
    for r, w, name, args, ref in exact:
        for k, (_, res) in enumerate(results):
            ex_t[(r.fn, name)][k].add(*compare(exact_result(r.fn, name, args, res), ref, w))
    exact_differ = [0 for _ in names]
    for (fn, name), ts in sorted(ex_t.items()):
        for k, t in enumerate(ts):
            exact_differ[k] += t.differ
        glibc_text = "fmod, then the IEEE add" if name == "fmod" else name
        p(f"| `{fn}` | `{glibc_text}` | {ts[0].rows:,} | {_cells(ts, 'differ')} | {_cells(ts, 'payload')} |")

    # The hook check (run above, before anything printed).
    p()
    p("## gen.py's math model under as_2_1_0()")
    p()
    p(f"gen.math_rows() with gen's own hooks writes math.tsv's {hk['rows']:,} rows exactly. Rerun with glibc's hooks "
      f"({host_variant} variant, release build), row by row against them:")
    p(f"- {hk['unchanged']:,} unchanged (on each class-C one, the direct recomputation gives the reference's bits);")
    p(f"- {hk['direct']:,} changed with their inputs kept, each to the direct recomputation's exact bits "
      f"({hk['ref_payload']:,} of them differing from the reference in a NaN's payload only);")
    down = ", ".join(f"`{fn}` {k:,}" for fn, k in sorted(hk["downstream"].items())) or "none"
    p(f"- {sum(hk['downstream'].values()):,} changed downstream ({', '.join(f'`{f}`' for f in DOWNSTREAM)}), each new "
      f"input a result the rerun's glibc hooks returned and each output that function of it: {down};")
    byp = "; ".join(f"`{fn}` {k:,} ({KNOWN_BYPASS[fn]})" for fn, k in sorted(hk["bypassed"].items())) or "none"
    p(f"- {sum(hk['bypassed'].values()):,} bypassed, kept at the reference where the direct recomputation's bits "
      f"differ (a NaN's payload included), their model code calling MPFR instead of the tier's hook: {byp};")
    calls = "; ".join(f"`{fn}` {k:,} ({KNOWN_BYPASS[fn]})" for fn, k in sorted(hk["outside"].items())) or "none"
    p(f"- {sum(hk['outside'].values()):,} MPFR calls outside the tier's hooks (the tripwire on `mpfr_ref._call`): "
      f"{calls}.")

    p()
    p("## The modules' models under as_2_1_0() (M1a on)")
    p()
    p(f"Each module's gen.py builder writes its golden file exactly with gen's own hooks, and is rerun with glibc's "
      f"({host_variant} variant, release build; no MPFR call outside the hooks); each class-C row's output, the worst "
      f"of them where it has several, against the reference:")
    p()
    p("| File | Row function | Rows | Differ | Misrounded (max ulp) | Flips | NaN payload only |")
    p("|---|---|---:|---:|---:|---:|---:|")
    for (fname, fn), t in sorted(mods.items()):
        differ = t.ulp + sum(t.flips.values())
        p(f"| {fname} | `{fn}` | {t.rows:,} | {differ:,} | {t.ulp:,} ({t.max_ulp:,}) | {sum(t.flips.values()):,} | "
          f"{t.payload:,} |")
    for (fname, fn), t in sorted(mods.items()):
        for line, got_hex, ref_hex in t.first:
            p(f"- {fname}:{line} `{fn}`: glibc's model gives {got_hex}, the reference {ref_hex}")
    p()
    p("## Class-C rows not measured")
    p()
    unmeasured = 0
    for name, why in sorted(OTHER_LIBM.items()):
        count = sum(r.cls == "C" for r in corpus if r.file == name)
        if not count:
            raise Refusal(f"{name} is in OTHER_LIBM and the corpus has no class-C row of it")
        unmeasured += count
        p(f"- {name}, {count:,} rows: {why}, which this model does not have (ADR 010, Context)")
    mod_rows = sum(t.rows for t in mods.values())
    mod_differ = sum(t.ulp + sum(t.flips.values()) for t in mods.values())

    p()
    t0 = totals[0]
    nb = sum(hk["bypassed"].values())
    others = "".join(f"; {names[k]}: {totals[k].differ:,} differ ({totals[k].ulp:,} misrounded, at most "
                     f"{totals[k].max_ulp:,} ulp; {totals[k].nflips:,} flips)" for k in range(1, len(names)))
    agree = f"; the variants disagree on {sum(ms[V210].disagree.values()):,}" if len(names) > 1 else ""
    p(f"libm_model --report: glibc {GLIBC}; 2.1.0's calls, {n[V210]:,} class-C rows, {names[0]}: {t0.differ:,} differ "
      f"({t0.ulp:,} misrounded, at most {t0.max_ulp:,} ulp; {t0.nflips:,} flips), {t0.payload:,} NaN payload only"
      f"{others}{agree}; midpoints {' / '.join(str(r) for r in right)} of {len(mids)} correctly rounded; no 2.1.0 "
      f"counterpart, {n[NO_COUNTERPART]:,} rows: {_cells(other, 'differ')} differ; exact lowerings "
      f"{' / '.join(str(d) for d in exact_differ)} of {len(exact):,} differ; modules' models, {mod_rows:,} "
      f"class-C rows: {mod_differ:,} differ; not glibc's, {unmeasured:,} rows; the hook check agrees"
      f"{f' ({nb:,} rows bypassed, all KNOWN_BYPASS)' if nb else ''}")
    print("\n".join(out))
    return 0


def _mixed(gen):
    """The self-test's module whose class-C row has an integer among its outputs."""
    m = gen.g.Module("mod")
    m.row("M::x", "C", [gen.T64.tok(1.0)], [gen.T64.tok(gen.T64.sin(1.0)), gen.g.i(1)])
    return m


# ── the spec's float-method calls: --lowerings ──

def lowerings(root):
    """`--lowerings`: the spec's float-method calls (rustsrc.FLOAT_METHODS ⊇ SCANNED) and every `%` against SITES_TEXT,
    then the table. By default the calls are rustsrc's recorded fact float_method_sites() (spec_facts.txt, D17), so it
    runs without rust-old/. Under BHAVA_SPEC=check (rust-old/ present) the fact is read afresh from rust-old/src and
    must equal its record, and the spec's source must be SPEC_SHA256's text. Returns 0 when all agree, else 1; Refusal
    when the facts cannot be read (and, under BHAVA_SPEC=check, when there is no spec)."""
    root = pathlib.Path(root)
    import rustsrc as rs
    import spec_facts
    checking = spec_facts.MODE == "check"
    spec = root / "rust-old" / "src"
    if checking and not spec.is_dir():
        raise Refusal(f"no spec at {spec}: BHAVA_SPEC=check scans 2.1.0's source (rust-old/ goes after 3.0); unset, "
                      f"--lowerings reads the recorded facts ({spec_facts.REL})")
    found = collections.Counter()
    try:
        rs.set_root(root)
        for name, mod, line in rs.float_method_sites():
            found[(name, f"{rs.module_relpath(mod)}:{line}")] += 1
    except (ValueError, OSError, KeyError, spec_facts.SpecTextError) as exc:
        raise Refusal(f"--lowerings cannot read the spec's facts under {root}: {type(exc).__name__}: {exc}") from None
    digest = None
    if checking:
        spec_facts.need_text(spec, "rust-old/src's .rs files (SPEC_SHA256)")
        digest = spec_digest(spec)
    frozen = sites()
    want = collections.Counter()
    for (method, _, site), k in frozen.items():
        want[(method, site)] += k
    source = (f"scanned from rust-old/src under {root} (BHAVA_SPEC=check), its record ({spec_facts.REL}) required to "
              f"agree" if checking else f"as rustsrc's fact float_method_sites() records it ({spec_facts.REL}; D17)")
    print(f"libm_model --lowerings: bhava 2.1.0's library code, every call of {len(rs.FLOAT_METHODS)} float methods "
          f"and every `%`, {source}")
    print()
    print("| Method | Width | Sites | What 2.1.0 runs on x86_64 Linux |")
    print("|---|---|---|---|")
    groups = collections.defaultdict(list)
    for (method, width, site), k in frozen.items():
        groups[(method, width)] += [site] * k
    for (method, width), where in groups.items():
        print(f"| `{method}` | {width} | {len(where)}: {', '.join(where)} | {LOWERING[(method, width)]} |")
    print()
    bad = 0
    if found != want:
        for key in sorted(set(found) | set(want)):
            if found[key] != want[key]:
                print(f"MISMATCH `{key[0]}` at {key[1]}: the spec has {found[key]}, SITES_TEXT {want[key]}")
        print(f"libm_model --lowerings: the spec's calls are not SITES_TEXT's ({sum(found.values())} found, "
              f"{sum(want.values())} frozen)")
        bad = 1
    if digest is not None and digest != SPEC_SHA256:
        print(f"MISMATCH the spec's source: sha256 {digest}, SPEC_SHA256 {SPEC_SHA256}. SITES_TEXT's widths were read "
              f"by hand off SPEC_SHA256's text: read every site's width again, then update both")
        bad = 1
    if bad:
        return 1
    absent = [m for m in rs.FLOAT_METHODS if not any(k[0] == m for k in found)]
    print(f"Not called anywhere in the library code: {', '.join(f'`{m}`' for m in absent)}.")
    print()
    held = ("the spec's source is SPEC_SHA256's text, from which the widths were read" if checking else
            "the widths are SITES_TEXT's, read by hand off SPEC_SHA256's text (BHAVA_SPEC=check holds rust-old/src "
            "to it while rust-old/ exists)")
    print(f"libm_model --lowerings: {sum(found.values())} sites of {len(groups)} method / width pairs, as frozen; "
          f"{held}")
    return 0


# ── the self-test ──

def self_test():
    """The ctypes wiring (exact values, NaN and inf, signed zero, signaling NaNs and payloads, CPython's math as a
    second caller of the same libm), the value layer, the tier hooks, the report's comparison, parts and parsers, the
    child protocol, the hook check's rules (each made to refuse). Returns the number of checks; raises AssertionError
    on a failure."""
    n = 0

    def ok(cond, what):
        nonlocal n
        n += 1
        if not cond:
            raise AssertionError(what)

    G = lambda x: to_bits(x, 32)  # noqa: E731
    F = lambda x: to_bits(x, 64)  # noqa: E731
    ok(GLIBC is not None and re.fullmatch(r"2\.\d+(\.\d+)?", GLIBC), f"glibc version {GLIBC!r}")
    # Exact results C99 Annex F fixes, binary32.
    ok(call_bits("expf", 0) == 0x3F800000 and call_bits("expf", 0x80000000) == 0x3F800000, "expf(±0) = 1")
    ok(call_bits("expf", 0xFF800000) == 0 and call_bits("expf", 0x7F800000) == 0x7F800000, "expf(∓inf)")
    ok(call_bits("logf", 0x3F800000) == 0 and call_bits("logf", 0) == 0xFF800000, "logf(1) = +0, logf(+0) = -inf")
    ok(call_bits("logf", 0x80000000) == 0xFF800000 and call_bits("logf", 0x7F800000) == 0x7F800000, "logf(-0), inf")
    ok(is_nan(call_bits("logf", 0xBF800000), 32) and is_nan(call_bits("expf", 0x7FC00000), 32), "logf(-1), expf(NaN)")
    ok(call_bits("powf", G(2.0), G(10.0)) == 0x44800000 and call_bits("powf", G(4.0), G(0.5)) == 0x40000000, "powf")
    ok(call_bits("powf", 0x80000000, G(3.0)) == 0x80000000, "powf(-0, 3) = -0")
    ok(call_bits("powf", 0x80000000, G(-1.0)) == 0xFF800000, "powf(-0, -1) = -inf")
    ok(call_bits("powf", G(-1.0), 0x7F800000) == 0x3F800000, "powf(-1, inf) = 1")
    # A signaling NaN reaches glibc as it is: pow(qNaN, 0) is 1, pow(sNaN, 0) the sNaN quieted (IEEE 754-2019, glibc's
    # e_powf.c), and pow(1, sNaN) likewise; the result's payload comes back.
    ok(call_bits("powf", 0x7FC00000, 0) == 0x3F800000 and call_bits("powf", 0x3F800000, 0x7FC00000) == 0x3F800000,
       "powf(qNaN, 0), powf(1, qNaN)")
    ok(call_bits("powf", 0x7F800001, 0) == 0x7FC00001, "powf(sNaN, 0) is the sNaN quieted")
    ok(call_bits("powf", 0x3F800000, 0xFFA00001) == 0xFFE00001, "powf(1, -sNaN) is the sNaN quieted")
    ok(call_bits("pow", 0x7FF0000000000001, 0) == 0x7FF8000000000001, "pow(sNaN, 0)")
    ok(call_bits("ceilf", 0x7FC00123) == 0x7FC00123 and call_bits("ceilf", 0xFFC00123) == 0xFFC00123, "NaN payload")
    ok(call_bits("ceilf", 0x7F800001) == 0x7FC00001, "ceilf(sNaN) quiets it, payload kept")
    # binary64.
    ok(call_bits("exp", 0) == F(1.0) and call_bits("exp", F(-math.inf)) == 0, "exp(0), exp(-inf)")
    ok(call_bits("log", F(1.0)) == 0 and call_bits("log", 0) == F(-math.inf), "log(1) = +0, log(+0) = -inf")
    ok(call_bits("pow", F(2.0), F(-1.0)) == F(0.5) and call_bits("pow", F(2.0), F(-1074.0)) == 1, "pow(2, y)")
    ok(call_bits("exp2", F(-1.0)) == F(0.5) and call_bits("exp2", F(10.0)) == F(1024.0), "exp2")
    ok(call_bits("exp2", F(-1074.0)) == 1 and call_bits("exp2", F(-math.inf)) == 0, "exp2's subnormal end, -inf")
    ok(call_bits("sin", 0) == 0 and call_bits("sin", 0x8000000000000000) == 0x8000000000000000, "sin(±0) = ±0")
    ok(call_bits("cos", 0) == F(1.0) and call_bits("cos", 0x8000000000000000) == F(1.0), "cos(±0) = 1")
    ok(is_nan(call_bits("sin", F(math.inf)), 64) and is_nan(call_bits("cos", F(-math.inf)), 64), "sin, cos of ±inf")
    ok(call_bits("ceilf", G(-0.5)) == 0x80000000 and call_bits("ceil", F(-0.25)) == 0x8000000000000000, "ceil -0")
    ok(call_bits("roundf", G(0.5)) == G(1.0) and call_bits("roundf", G(-2.5)) == G(-3.0), "roundf half away")
    ok(call_bits("round", F(-0.5)) == F(-1.0) and call_bits("round", F(-0.25)) == 0x8000000000000000, "round")
    ok(call_bits("fmod", F(-1.0), F(24.0)) == F(-1.0) and call_bits("fmod", F(25.0), F(24.0)) == F(1.0), "fmod")
    # CPython's math calls the same libm for these on ordinary arguments: the binary64 wiring, value for value.
    import random
    rng = random.Random(0x62686176)
    for _ in range(200):
        x = rng.uniform(-40.0, 40.0)
        y = rng.uniform(0.01, 30.0)
        ok(glibc["exp"](x) == math.exp(x) and glibc["sin"](x) == math.sin(x) and glibc["cos"](x) == math.cos(x),
           f"exp, sin, cos({x!r}) against CPython's math")
        ok(glibc["log"](y) == math.log(y) and glibc["pow"](y, x) == math.pow(y, x), f"log, pow at {y!r}")
        ok(glibc["fmod"](x, y) == math.fmod(x, y), f"fmod({x!r}, {y!r})")
    # The value layer.
    try:
        glibc["expf"](0.1)
        ok(False, "expf accepted a binary64 argument")
    except ValueError:
        ok(True, "")
    ok(glibc["logf"](2.0) == mpfr_ref.from_bits32(call_bits("logf", 0x40000000)), "logf(2.0)")
    v = glibc["logf"](-1.0)
    ok(v != v and math.copysign(1.0, v) == (-1.0 if call_bits("logf", 0xBF800000) >> 31 else 1.0), "NaN sign")
    ok(to_bits(math.copysign(math.nan, -1.0), 32) == 0xFFC00000 and to_bits(math.nan, 64) == 0x7FF8000000000000,
       "to_bits of a plain NaN")
    # widen / narrow.
    ok(widen(0x3F800000) == F(1.0) and widen(0x00000001) == F(2.0 ** -149), "widen")
    ok(widen(0x7FC00123) == 0x7FF8002460000000 and narrow(0x7FF8002460000000) == 0x7FC00123, "a NaN's payload")
    ok(widen(0x7F800001) == 0x7FF8000020000000 and narrow(0xFFF0000000000001) == 0xFFC00000, "NaN quieting")
    # binary32's overflow edge: the midpoint between f32::MAX and 2^128 (exactly a binary64) ties to even, 2^128: inf.
    mid = 2.0 ** 128 - 2.0 ** 103
    ok(narrow(F(0.1)) == 0x3DCCCCCD and narrow(F(math.nextafter(mid, 0.0))) == 0x7F7FFFFF, "narrow, nearest even")
    ok(narrow(F(mid)) == 0x7F800000 and narrow(F(-1e-46)) == 0x80000000, "narrow's ends")
    # The tier hooks (gen.py's Tier, as gen's module models call them).
    import gen
    ok(hooks(32)["sin"] is None and hooks(32)["cos"] is None and gen.T32.sin is None, "no binary32 sin or cos")
    ok(F(hooks(64, "release")["pow"](2.0, -0.3)) == call_bits("exp2", F(-0.3)), "release pow(2, y) is exp2(y)")
    ok(F(hooks(64, "debug")["pow"](2.0, -0.3)) == call_bits("pow", F(2.0), F(-0.3)), "debug pow(2, y) is pow")
    ok(F(hooks(64, "release")["pow"](3.0, -0.3)) == call_bits("pow", F(3.0), F(-0.3)), "release pow(3, y) is pow")
    t = glibc_tier(32)
    ok(G(t.exp(0.5)) == call_bits("expf", G(0.5)) and t.width == 32, "glibc_tier(32).exp")
    nb = t.log(-1.0)
    ok(isinstance(nb, gen.NaNBits) and nb.pattern == call_bits("logf", 0xBF800000), "a NaN result keeps its bits")
    ok(t.pow(gen.T32.snan, 0.0).pattern == 0x7FC00001, "an sNaN argument passes its bits")
    t64 = glibc_tier(64, "debug")
    ok(F(t64.sin(1.0)) == call_bits("sin", F(1.0)) and F(t64.cos(1.0)) == call_bits("cos", F(1.0)), "sin, cos hooks")
    own = {k: getattr(gen.T64, k) for k in HOOKS}
    with as_2_1_0():
        ok(F(gen.T64.exp(1.0)) == call_bits("exp", F(1.0)) and gen.T32.log is not mpfr_ref.logf, "as_2_1_0 swaps")
    ok(all(getattr(gen.T64, k) is own[k] for k in HOOKS) and gen.T32.exp is mpfr_ref.expf, "as_2_1_0 restores")
    try:
        with as_2_1_0("debug"):
            raise KeyError("inside")
    except KeyError:
        pass
    ok(gen.T64.pow is mpfr_ref.pow and gen.T32.pow is mpfr_ref.powf, "as_2_1_0 restores after an exception")
    try:
        hooks(64, "fast")
        ok(False, "hooks accepted an unknown build")
    except ValueError:
        ok(True, "")
    # The comparison, on constructed bits (tests/ulp.cyr's rule).
    cases = [((0x3F800000, 0x3F800000, 32), (SAME, 0)), ((0x3F800001, 0x3F800000, 32), (ULP, 1)),
             ((0x3F7FFFFF, 0x3F800001, 32), (ULP, 2)), ((0x00000001, 0x80000001, 32), (ULP, 2)),
             ((0x00000001, 0x80000000, 32), (ULP, 1)), ((0x80000000, 0x00000000, 32), (ZERO_SIGN, 0)),
             ((0x7F800000, 0x7F7FFFFF, 32), (INF_FLIP, 0)), ((0xFF800000, 0x7F800000, 32), (INF_FLIP, 0)),
             ((0x7FC00001, 0x7FC00000, 32), (PAYLOAD, 0)), ((0xFFC00000, 0x7FC00000, 32), (PAYLOAD, 0)),
             ((0x7FC00000, 0x3F800000, 32), (NAN_FLIP, 0)), ((0x3F800000, 0xFF800001, 32), (NAN_FLIP, 0)),
             ((F(1.0) + 1, F(1.0), 64), (ULP, 1)), ((F(2.0), F(1.0), 64), (ULP, 1 << 52)),
             ((0x0010000000000000, 0x000FFFFFFFFFFFFF, 64), (ULP, 1)),
             ((0x8000000000000000, 0, 64), (ZERO_SIGN, 0)),
             ((0x7FF8000000000001, 0xFFF8000000000000, 64), (PAYLOAD, 0))]
    for (a, b, w), want in cases:
        ok(compare(a, b, w) == want, f"compare({a:#x}, {b:#x}, {w}) = {compare(a, b, w)}, want {want}")
    tl = Tally()
    for kind, ulps in ((SAME, 0), (ULP, 3), (ULP, 1), (PAYLOAD, 0), (NAN_FLIP, 0), (ZERO_SIGN, 0)):
        tl.add(kind, ulps, kind)
    ok((tl.rows, tl.ulp, tl.max_ulp, tl.nflips, tl.payload, tl.differ) == (6, 2, 3, 2, 1, 4), "Tally's counts")
    ok(tl.first == [ULP, ULP, NAN_FLIP], "Tally keeps the first three differing rows")
    tm = Tally()
    tm.add(ULP, 5)
    tm.merge(tl)
    ok((tm.rows, tm.ulp, tm.max_ulp, tm.nflips, tm.payload) == (7, 3, 5, 2, 1), "Tally.merge")
    # Row families, tokens, the corpus and midpoint parsers.
    fams = {"f32::exp(0.0) -> 1.0": GRID, "f32::powf(4.8, 0.16) -> 1.285 [wind_kmh.powf(0.16)]": "wind_kmh.powf(0.16)",
            "f64::powf(2.0, -1.0) -> 0.5 [the decay factor 2^e]": DECAY_FAMILY,
            "f64::powf(2.0, -0.1) -> 0.93 [2.0f64.powf(-1e-06 / 300.0)]": DECAY_FAMILY,
            "f32::powf(0.2, 0.33) -> 0.58 [product.powf(1.0 / 3)]": "product.powf(1.0 / count)",
            "f32::ln(5.0) -> 1.609438 [5.0f32.ln(): traits/ocean.rs:135]": "5.0f32.ln()",
            "f32::ln(6.0) -> 1.79 [(1.0 + 5.0_f32).ln(): physiology.rs:157]": "(1.0 + 5.0_f32).ln()",
            "f32::powf(NaN, 0.0) -> NaN [pow with a signaling NaN]": "a signaling NaN operand",
            "f32::exp(1.0) -> 2.7 [a new note 12.5]": "note: a new note #.#"}
    for note, fam in fams.items():
        ok(family_of(note) == fam, f"family_of({note!r}) = {family_of(note)!r}, want {fam!r}")
    # The report's parts, and their premise in SITES_TEXT: 2.1.0's one binary64 powf is the decay's, and every family
    # names a site SITES_TEXT has.
    ok({s for m, w, s in SITE_KEYS if (m, w) == ("powf", "64")} == {SITE_OF[DECAY_FAMILY]}, "the one f64 powf site")
    ok(all(not s or any(k[2] == s for k in SITE_KEYS) for s in SITE_OF.values()), "every family's site is a site")
    parts = {("f32::powf", "wind_kmh.powf(0.16)", 32): V210, ("f64::powf", "wind_kmh.powf(0.16)", 64): NO_COUNTERPART,
             ("f32::powf", "product.powf(1.0 / count)", 32): V210,
             ("f64::powf", "product.powf(1.0 / count)", 64): NO_COUNTERPART, ("f64::powf", DECAY_FAMILY, 64): V210,
             ("f64::powf", GRID, 64): NO_COUNTERPART, ("f64::powf", "a signaling NaN operand", 64): NO_COUNTERPART,
             ("f32::powf", "a signaling NaN operand", 32): V210, ("f32::powf", GRID, 32): V210,
             ("f32::ln", "5.0f32.ln()", 32): V210, ("f64::ln", "5.0f32.ln()", 64): NO_COUNTERPART,
             ("f32::ln", "(1.0 + 5.0_f32).ln()", 32): V210, ("f64::ln", "(1.0 + 5.0_f32).ln()", 64): NO_COUNTERPART,
             ("f64::ln", GRID, 64): V210, ("f64::exp", GRID, 64): V210, ("f64::sin", GRID, 64): V210,
             ("f64::cos", GRID, 64): V210, ("f32::ln", MIDPOINT_FAMILY, 32): MIDPOINTS,
             ("f32::powf", MIDPOINT_FAMILY, 32): MIDPOINTS}
    for (fn, fam, w), want in parts.items():
        got = part_of(Item(Row("m", 1, fn, "C", [], [], ""), w, fam, (), 0))
        ok(got == want, f"part_of({fn}, {fam}) = {got!r}, want {want!r}")
    ok(token_bits("g:3f800000", 32) == 0x3F800000 and token_bits("f:3ff0000000000000", 64) == F(1.0), "tokens")
    ok(token_bits("f:3ff0000000000000", 32) is None and token_bits("g:3F800000", 32) is None, "a token's case, kind")
    ok(token_bits("g:3f80000", 32) is None and token_bits("i:1", 64) is None, "a token's length")
    head = "# bhava golden corpus, format 1: x\n# rows: 2\n"
    rows = parse_golden("x.tsv", head + "f32::exp\tC\tg:00000000\tg:3f800000\tf32::exp(0.0) -> 1.0\n"
                                        "f32::abs\tA\tg:80000000\tg:00000000\tn\tote\n")
    ok(len(rows) == 2 and rows[1].note == "n\tote" and rows[0].ins == ["g:00000000"], "parse_golden")
    ok(split_line("f\tA\t-\t-\tx") == ("f", "A", [], [], "x") and split_line("f\tQ\t-\t-\tx") is None, "split_line")
    for bad in (head + "f32::exp\tC\tg:0\n", "# rows: 3\nf32::exp\tC\t-\t-\tx\n", head.replace("\n", "\r\n"),
                head + "f32::exp\tQ\t-\t-\tx\nf32::exp\tC\t-\t-\tx\n"):
        try:
            parse_golden("bad.tsv", bad)
            ok(False, f"parse_golden accepted {bad!r}")
        except Refusal:
            ok(True, "")
    try:
        class_c_items(parse_golden("y.tsv", "# rows: 1\nenergy::performance\tC\tg:0\tg:0\tx\n"))
        ok(False, "an unmapped class-C row passed")
    except Refusal as exc:
        ok("energy::performance in y.tsv (1 rows)" in str(exc), "the refusal names the row's function")
    try:
        class_c_items(parse_golden("z.tsv", "# rows: 1\nf32::exp\tC\tf:0000000000000000\tg:3f800000\tx\n"))
        ok(False, "a token of the other width passed")
    except Refusal:
        ok(True, "")
    dig = read_digests("# c\n" + "a" * 64 + "  tests/golden/math.tsv\n" + "b" * 64 + "  tests/golden/modules.txt\n"
                       + "c" * 63 + "  tests/golden/x.tsv\n" + "d" * 64 + "  tests/golden/sub/y.tsv\n")
    ok(dig == {"math.tsv": "a" * 64}, f"read_digests: {dig}")
    mids = parse_midpoints("# c\ncount\tln\t1\t2\nln\t0x1f116ab8\t0xc04676a7b0000000\t0xc233b53e\tright\n")
    ok(mids == [Mid("ln", (0x1F116AB8,), 0xC04676A7B0000000, 0xC233B53E, "right")], "parse_midpoints")
    try:
        parse_midpoints("ln\t0x1f116ab8\t0xc04676a7b0000000\t0xc233b53e\twrong\n")
        ok(False, "a wrong verdict passed")
    except Refusal:
        ok(True, "")
    # The child protocol.
    ok(parse_child('{"glibc": "2.44", "variant": "sse2", "bits": [1, 2]}', 2) == ("2.44", "sse2", [1, 2]),
       "parse_child")
    for bad in ('warning\n{"glibc": "2.44", "variant": "sse2", "bits": [1, 2]}', '{"glibc": "2.44"}', "[1, 2]",
                '{"glibc": "2.44", "variant": "sse2", "bits": [1]}', '{"glibc": "2.44", "variant": "sse2", '
                '"bits": [1, -1]}', '{"glibc": "2.44", "variant": "sse2", "bits": [1, true]}', ""):
        try:
            parse_child(bad, 2)
            ok(False, f"parse_child accepted {bad!r}")
        except HostFailure:
            ok(True, "")
    # The lowering of the build-dependent rows, the hook check's downstream function, the exact lowerings.
    it = Item(Row("m", 1, "f64::powf", "C", [], [], "x [the decay factor 2^e]"), 64, DECAY_FAMILY, (TWO, F(-0.5)), 0)
    ok(lower(it, "release")[:3] == ("exp2", "exp2", (F(-0.5),)) and lower(it, "debug")[1] == "pow", "lower: pow")
    it = Item(Row("m", 1, "f32::ln", "C", [], [], ""), 32, "5.0f32.ln()", (G(5.0),), 0)
    ok(lower(it, "release") == ("fold", "log", (F(5.0),), "narrow") and lower_hook(it)[1] == "logf", "lower: fold")
    ok(result(lower(it, "release"), {("log", (F(5.0),)): F(math.log(5.0))}) == narrow(F(math.log(5.0))), "result")
    ok(DOWNSTREAM["f64::as_f32"][2](F(0.1)) == 0x3DCCCCCD and set(KNOWN_BYPASS) <= set(ROW_FNS)
       and set(MPFR_ROW.values()) == set(ROW_FNS), "the hook rules")
    # The hook check's rules, each made to refuse: a model of the self-test's own (f64::sin and f64::exp rows, then a
    # row of each sin result) run under a model libm whose binary64 sin is one ulp above MPFR's and whose other hooks
    # are MPFR's. No corpus, glibc call or spec fact is read.
    up = lambda f: lambda x: math.nextafter(f(x), math.inf)  # noqa: E731
    sin_up = up(mpfr_ref.sin)

    def model_libm(width, build, nan):
        if width == 32:
            return {"exp": mpfr_ref.expf, "log": mpfr_ref.logf, "pow": mpfr_ref.powf, "sin": None, "cos": None}
        return {"exp": mpfr_ref.exp, "log": mpfr_ref.log, "pow": mpfr_ref.pow, "sin": sin_up, "cos": mpfr_ref.cos}
    own_sin, own_exp = gen.T64.sin, gen.T64.exp
    T64, T32, XS, YS = gen.T64, gen.T32, (0.5, 1.0, 2.0, 3.0), (0.25, -1.5)

    def model(sin=None, fn="f64::as_f32", wrong=False, down=None):
        """The model: `sin` is the one it calls when the model libm is in (the tier's hook by default); `fn` names the
        rows of sin's results; `wrong` writes their binary32 output off the input's; `down`, when given, is the sin
        those rows take when the model libm is in, the f64::sin rows keeping `sin`."""
        def run():
            under = T64.sin is not own_sin
            s_of = sin if under and sin else T64.sin
            m = gen.g.Module("math")
            ss = [s_of(x) for x in XS]
            for x, s in zip(XS, ss):
                m.row("f64::sin", "C", [T64.tok(x)], [T64.tok(s)])
            for y in YS:
                m.row("f64::exp", "C", [T64.tok(y)], [T64.tok(T64.exp(y))])
            if under and down:
                ss = [down(x) for x in XS]
            for s in ss:
                out = T32.tok(gen.f32(-s if under and wrong else s)) if fn == "f64::as_f32" else T64.tok(abs(s))
                m.row(fn, "A", [T64.tok(s)], [out])
            return m
        return run

    def hook_run(mdl, ulps=1, corpus_of=None):
        """hook_check on the model's rows (or corpus_of's), the direct recomputation's sin `ulps` above MPFR's: its
        counts, or the Refusal's text."""
        corpus = parse_golden("math.tsv", (corpus_of or mdl)().render("the self-test"))
        items = class_c_items(corpus)
        lows = [lower_hook(it) for it in items]
        host = {}
        for _, name, args, _ in lows:
            b = F({"sin": mpfr_ref.sin, "exp": mpfr_ref.exp}[name](*[from_bits(a, 64) for a in args]))
            host[(name, args)] = b + ulps if name == "sin" else b
        try:
            return hook_check(None, corpus, items, lows, host, mdl, model_libm)
        except Refusal as exc:
            return str(exc)
    hk = hook_run(model())
    ok(isinstance(hk, dict) and (hk["rows"], hk["unchanged"], hk["direct"], dict(hk["downstream"]),
                                 dict(hk["bypassed"]), dict(hk["outside"])) == (10, 2, 4, {"f64::as_f32": 4}, {}, {}),
       f"the hook check: {hk}")
    hk = hook_run(model(down=mpfr_ref.sin))
    ok(isinstance(hk, str) and "calls MPFR outside the tier's hooks (f64::sin 4 times)" in hk and "KNOWN_BYPASS" in hk,
       f"the hook check takes a bypass that feeds only downstream rows: {hk}")
    hk = hook_run(model(sin=mpfr_ref.sin), ulps=0)
    ok(isinstance(hk, str) and "calls MPFR outside the tier's hooks (f64::sin 4 times)" in hk,
       f"the hook check takes a bypass where glibc agrees with MPFR: {hk}")
    hk = hook_run(model(sin=sin_up))
    ok(isinstance(hk, str) and "f64::as_f32(" in hk and "is no result the rerun's glibc hooks returned" in hk,
       f"the hook check takes a downstream input no hook returned: {hk}")
    hk = hook_run(model(sin=mpfr_ref.sin))
    ok(isinstance(hk, str) and "keeps f64::sin rows at the reference" in hk and "KNOWN_BYPASS" in hk,
       f"the hook check takes a bypass KNOWN_BYPASS does not name: {hk}")
    KNOWN_BYPASS["f64::sin"] = "the self-test"
    try:
        hk = hook_run(model(sin=mpfr_ref.sin))
    finally:
        del KNOWN_BYPASS["f64::sin"]
    ok(isinstance(hk, dict) and (hk["unchanged"], hk["direct"], dict(hk["bypassed"]), dict(hk["outside"]))
       == (6, 0, {"f64::sin": 4}, {"f64::sin": 4}), f"the hook check refuses a bypass KNOWN_BYPASS names: {hk}")
    hk = hook_run(model(fn="f64::abs"))
    ok(isinstance(hk, str) and "f64::abs is not a function known to take a transcendental's result" in hk,
       f"the hook check takes a changed input outside DOWNSTREAM: {hk}")
    hk = hook_run(model(wrong=True))
    ok(isinstance(hk, str) and "is not f64::as_f32 of its new input" in hk,
       f"the hook check takes a downstream output off its function: {hk}")
    hk = hook_run(model(), ulps=2)
    ok(isinstance(hk, str) and "the direct recomputation" in hk,
       f"the hook check takes a direct row off the direct recomputation: {hk}")
    hk = hook_run(model(), corpus_of=model(fn="f64::abs"))
    ok(isinstance(hk, str) and "the model or the corpus changed" in hk, f"the hook check takes another corpus: {hk}")
    ok(gen.T64.sin is own_sin and gen.T64.exp is own_exp, "as_2_1_0 restores gen's hooks after a refusal")
    # The module check, on a builder of the self-test's own put into gen for the run: class-C rows of the tier's sin
    # (one ulp up under the model libm) and an A row; then a bypass, and a corpus the builder no longer writes.
    def mod_builder(sin=None):
        def run():
            m = gen.g.Module("mod")
            for x in XS:
                m.row("M::f", "C", [T64.tok(x)], [T64.tok((sin or T64.sin)(x))])
            m.row("M::g", "A", [T64.tok(1.0)], [T64.tok(2.0)])
            return m
        return run

    def mod_run(builder, corpus_of=None):
        corpus = parse_golden("mod.tsv", (corpus_of or builder)().render("the self-test"))
        saved = dict(MODULE_MODELS)
        MODULE_MODELS.clear()
        MODULE_MODELS["mod.tsv"] = "_libm_selftest_rows"
        gen._libm_selftest_rows = builder
        try:
            return module_check(None, corpus, model_libm)
        except Refusal as exc:
            return str(exc)
        finally:
            MODULE_MODELS.clear()
            MODULE_MODELS.update(saved)
            del gen._libm_selftest_rows
    one = parse_golden("zz.tsv", "# rows: 1\nM::f\tC\tf:0000000000000000\tf:0000000000000000\tx\n")
    MODULE_MODELS["zz.tsv"] = "unused"
    try:
        ok(class_c_items(one) == [], "class_c_items leaves a module file's class-C rows to the module check")
    finally:
        del MODULE_MODELS["zz.tsv"]
    try:
        class_c_items(one)
        ok(False, "an unmapped class-C row outside MODULE_MODELS passed")
    except Refusal:
        ok(True, "")
    mc = mod_run(mod_builder())
    t = mc.get(("mod.tsv", "M::f")) if isinstance(mc, dict) else None
    ok(t is not None and (t.rows, t.ulp, t.max_ulp) == (len(XS), len(XS), 1) and ("mod.tsv", "M::g") not in mc,
       f"the module check measures each class-C row's misrounding: {mc}")
    def vec_builder():
        m = gen.g.Module("mod")
        for x in XS:
            m.row("M::v", "C", [T64.tok(x)], [T64.tok(0.0), T64.tok(T64.sin(x)), T64.tok(1.0)])
        return m
    mc = mod_run(vec_builder)
    t = mc.get(("mod.tsv", "M::v")) if isinstance(mc, dict) else None
    ok(t is not None and (t.rows, t.ulp, t.max_ulp) == (len(XS), len(XS), 1),
       f"the module check counts a row of several outputs by its worst: {mc}")
    one64, two64 = F(1.0), F(1.0) + 2
    ok(compare_all([one64, two64, F(-0.0)], [one64, one64, F(0.0)], 64) == (ZERO_SIGN, 0, 2)
       and compare_all([two64, one64 + 1], [one64, one64], 64) == (ULP, 2, 0)
       and compare_all([one64], [one64], 64) == (SAME, 0, 0), "compare_all: a flip, then the most ulps")
    ok(isinstance(mod_run(lambda: _mixed(gen)), str), "the module check refuses a class-C row with no float output")
    mc = mod_run(mod_builder(sin=mpfr_ref.sin))
    ok(isinstance(mc, str) and "called MPFR" in mc and "outside the tier's hooks" in mc,
       f"the module check refuses a bypass: {mc}")
    mc = mod_run(mod_builder(), corpus_of=mod_builder(sin=lambda x: 0.0))
    ok(isinstance(mc, str) and "does not write mod.tsv" in mc, f"the module check refuses a stale corpus: {mc}")
    ok(gen.T64.sin is own_sin, "as_2_1_0 restores gen's hooks after the module check")
    ok(set(SCANNED) <= set(gen.rs.FLOAT_METHODS), "rustsrc's float_method_sites() scans every SCANNED method")
    ok(exact_result("f64::rem_euclid", "fmod", (F(-1.0), F(24.0)), {("fmod", (F(-1.0), F(24.0))): F(-1.0)})
       == F(23.0), "rem_euclid's add")
    ok(exact_result("f64::rem_euclid", "fmod", (F(-0.0), F(24.0)), {("fmod", (F(-0.0), F(24.0))): F(-0.0)})
       == F(-0.0), "rem_euclid keeps -0")
    return n


def main(argv):
    args = argv[1:]
    if args == ["--calls"]:
        return _calls_mode()
    if not args or args[0] not in ("--report", "--lowerings", "--self-test") or \
            len(args) != (1 if args[0] == "--self-test" else 2):
        print(USAGE, file=sys.stderr)
        return 2
    if GLIBC is None:
        print(f"libm_model: the model needs glibc's libm, and this host has none ({LOAD_ERROR})", file=sys.stderr)
        return 2
    try:
        checks = self_test()
    except AssertionError as exc:
        print(f"libm_model: self-test FAILED: {exc}", file=sys.stderr)
        return 1
    if args[0] == "--self-test":
        print(f"libm_model: self-test passes ({checks} checks; glibc {GLIBC} on {MACHINE}, ifunc variant "
              f"{variant()}; MPFR {mpfr_ref.VERSION})")
        return 0
    try:
        if args[0] == "--lowerings":
            return lowerings(args[1])
        return report(args[1])
    except Refusal as exc:
        print(f"libm_model: {exc}", file=sys.stderr)
        return 1
    except HostFailure as exc:
        print(f"libm_model: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
