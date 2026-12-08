#!/usr/bin/env python3
"""Verify bhava's correctly rounded primitives against MPFR (ADR 010 Decision 5), bit for bit, on every target.

    python3 -I -B scripts/oracle/cr_verify.py --quick                # routine, for the gates: a fixed 1/10 sample
    python3 -I -B scripts/oracle/cr_verify.py                        # the full run, for the record
    python3 -I -B scripts/oracle/cr_verify.py --only ln,powf         # a subset of the eight functions
    python3 -I -B scripts/oracle/cr_verify.py --targets elf,pe       # of elf, aarch64 (qemu-aarch64) and pe (wine);
                                                                     # all three by default, in both modes
    python3 -I -B scripts/oracle/cr_verify.py --work DIR             # driver source, binaries, job and result files
                                                                     # in DIR (default build/cr-verify, gitignored)
    python3 -I -B scripts/oracle/cr_verify.py --quick --tamper ln    # self-test: must report mismatches and exit 1

The functions (ADR 010's table; port plan §5 step 5, and step 9's P2 row for the dense sweep):
- binary64: src/crmath.cyr's `_bhv_km_cr_exp`, `_ln`, `_pow`, `_sin` and `_cos` (kimiya 2.0.1's, vendored by
  scripts/vendor_crmath.py), each with its `_fast` path checked against the full result wherever its rounding test
  passes and its `_acc` path forced; and, on every argument, src/crf32.cyr's f64-tier names `_bhv64_cr_exp`, `_log`,
  `_pow`, `_sin` and `_cos`, which the f64 tier and the f32 tier's f64 islands call;
- binary32: src/crf32.cyr's `_bhv_cr_expf`, `_logf` and `_powf`, which narrow the binary64 result and settle a binary32
  midpoint with the accurate path's side. Each result is compared with MPFR at 24 bits, the binary64 it narrows with
  MPFR at 53, the driver's midpoint test (`_bhv_f32_is_mid`) with this script's (`f32_mid`), and the target's plain
  narrowing of that binary64 (`f32_from`) with round to nearest even.
`--tamper` takes one of the eight names (the result word: the full result, the accurate one where it is forced, the
binary32 bits), `<exp|ln|pow|sin|cos>_fast` (a fast result where its test passed) or `bhv64_<exp|log|pow|sin|cos>` (the
f64 tier's result), and flips its last bit at one argument per driver run. Exit status 1 on any mismatch, signaling
NaN from a gated function (the f64 tier's names and the binary32 functions), fast/full disagreement, midpoint-test or
narrowing disagreement, P2-row disagreement, cross-target difference, listed round-to-nearest worst case that is not
one, or failing self-check (a 'self-check failed' line names it); 2 on a usage error, a missing runner, a missing or
malformed input (MPFR, scripts/oracle/midpoints32.tsv, the golden corpus), a run under `python3 -O` (which would drop
the self-checks' asserts), or a build or run failure; else 0.

sharira 2.1.1's scripts/oracle/cr_verify.py (mastishk's, rasayan 2.0.1's, ushma's and kimiya's before it), cut to
bhava's set, with these changes:
- The functions: exp, ln, pow, sin and cos (binary64; kimiya's ids 0, 3, 5, 6, 7) and expf, logf and powf (binary32;
  20 + kimiya's). bhava calls no sincos, acos or atan2, and no binary32 sin, cos, sincos, acos or atan2, so their
  families, hard cases (HARD_ASIN, HARD_ACOS, HARD_ATAN, the bond and dihedral angles) and jantu's sin / cos midpoint
  arguments are gone.
- The f64 tier's names are new: the driver's result file has a third region, `_bhv64_cr_<f>` at the same arguments,
  compared with MPFR on every argument and target. For pow the reference applies IEEE 754-2019's signaling-NaN rule
  (§6.2: an sNaN operand gives a quiet NaN), as `_bhv64_cr_pow` and `_bhv_cr_powf` do and glibc's pow / powf, which
  2.1.0 calls, do, where MPFR (no sNaN) gives pow(NaN, ±0) = pow(1, NaN) = 1; the vendored `_bhv_km_cr_pow` is
  compared with MPFR as it is. For binary32 the third region is the target's plain narrowing `f32_from(y)`, which also
  counts how many tie-broken midpoints plain narrowing would misround.
- NaN arguments are carried as their bit patterns (`NaNBits`), so a signaling NaN reaches the driver as itself:
  Python's float of a binary32 sNaN, and from_bits of any NaN pattern, are quiet NaNs. Every special section has sNaN,
  −sNaN, the largest-payload sNaN and payload qNaNs, and the golden corpus's NaN rows keep their bits. A NaN result
  matches any NaN in value, as in sharira's and the corpus's class C, but the names the modules call must return a
  quiet one: every result of `_bhv64_cr_*` and of `_bhv_cr_expf`, `_logf` and `_powf` where the reference is a NaN
  is gated on its quiet bit, on every target (IEEE 754-2019 §6.2: an sNaN operand gives a quiet NaN; glibc 2.44,
  which 2.1.0 calls, returns one; src/crf32.cyr's header has the rule). The vendored `_bhv_km_cr_*` and their
  `_fast` and `_acc` paths return a signaling NaN argument as it is (kimiya's code; Rust's "unchanged NaN
  propagation" allows it, and no module calls them directly): their signaling-NaN results, and those of the binary64
  under a binary32 function (the vendored function at the widened argument), are counted and printed, per region, and
  not gated. Across targets a NaN whose payload or sign differs is counted
  and reported, not gated, because an arithmetic NaN's bits are unspecified (x86's default NaN is negative,
  aarch64's positive, and `x + y` of a quiet and a signaling NaN keeps x86's first operand but aarch64's quieted
  signaling one, as in pow's and powf's sNaN branch): every other bit must agree.
- The seeds are bhava's own, 8001 to 8402, a range no sibling's cr_verify.py uses (kimiya's, ganita's, ushma's,
  rasayan's, mastishk's, sangha's, jantu's, sharira's and bijli's, read 2026-12-07: theirs are below 7300 or from
  9000 up). kimiya's families draw afresh with 8001 (exp), 8004 (ln), 8006 (pow), 8007 (sin) and 8008 (cos), so the
  arguments are new evidence for the same vendored code; bhava's call-site families take 8021, 8024, 8026, 8027 and
  8028; the binary32 families 8101 (expf), 8104 (logf) and 8106 (powf); the near-midpoint screens 8201, 8204, 8206
  and 8207 (powf at 0.16 and at 1/3); the self-checks 8400, the --quick sample 8401 and the accurate-path sample 8402.
- The arguments are the same on every host. Where sharira's generators call the host libm (`10.0 ** u`, `2.0 ** u`,
  math.log, math.log2, math.log10), whose last bits differ between libraries, these call `_exp2` and `_ln`: fixed
  polynomials in binary64 arithmetic (Python floats, IEEE operations, so the same bits everywhere), accurate to a few
  ulps, which is all a generator needs (2^t with a negative t included: `_exp2(-u)`, never `2.0 ** -u`). A power of 10
  at an integer exponent is its exact value rounded once. The remaining float `**` are 2.0 to a constant integer
  (`2.0 ** -54`), a representable power of two that a libm with errors under an ulp returns exactly. Only the
  near-midpoint screens (below) still read the host libm (`math.exp`, `math.log`, `x ** e`).
  (Across Python versions the random module promises only random()'s sequence for a seed, so a later Python could
  change what randint, choice and sample draw.)
- Round-to-nearest worst cases are new: a section of each binary64 function (RN_WORST), run whole in --quick and
  through the accurate path too. kimiya's HARD_EXP and HARD_LN, measured here with `mid_dist`, are directed-rounding
  worst cases (the exact value within 2^-58 ulp of a binary64), but for two of HARD_LN's; no other argument of
  sharira's sweep has an exact exp or ln within 2^-40 ulp of a binary64 midpoint, apart from SPECIALS' 2^-53. So a
  fast path whose rounding test always passed would have misrounded almost nowhere, and went unseen. RN_WORST takes
  80 to 128 arguments per function (pairs for pow) from CORE-MATH's worst-case lists, src/binary64/<f>/<f>.wc (MIT
  licence; Lefèvre's hard-to-round cases and BaCSeL runs; fetched 2026-12-07 from gitlab.inria.fr/core-math/core-math):
  of each list's distinct finite entries, in file order, whose exact value lies within 2^-40 ulp of a binary64 midpoint
  and whose result has a magnitude of at least 2^-968 (so that `mid_dist` reads it at full precision), a fixed stride
  through each path of the src/crmath.cyr entry point that ends in a rounding test or a shortcut (RN_WORST's comment
  has the rule). Each run measures every one with `mid_dist` and fails unless all lie within 2^-40 ulp. With the
  fast path's rounding test made to always pass (a scratch copy of src/crmath.cyr; M0 part 2b, 2026-12-07), dozens
  of them misround on exp and on ln, where the rest of the sweep saw one failure (exp, at 2^-53) or none.
- glibc is reached through scripts/oracle/libm_model.py's `call_bits`: the tooling is the standard library and MPFR
  through mpfr_ref.py, and libm_model.py is the one file that binds glibc's libm (through ctypes). Its column is
  reported, never gated: when libm_model.py cannot be loaded (another C library, or the file broken) the run says why
  and leaves the column out.
- A missing or malformed input (MPFR, midpoints32.tsv, the golden corpus) and a --work that is empty or not a
  directory exit 2 with a message before any driver is built, and a driver build times out after BUILD_TIMEOUT.
- bhava's own families replace sharira's: every call of exp, ln, powf, sin or cos in the spec's library code
  (rust-old/src read as text, ADR 010's table: 28 calls on 26 lines; tests and doc examples left out), over its
  range, in the spec's operation order. The f32 tier's sites run at binary32 for expf, logf and powf and again at
  binary64 for exp, ln and pow (the f64 tier of 3.1.0, which takes every f32 operation at binary64); the f64 islands'
  sites are binary64 in both tiers:
  - binary32 exp: energy.rs:93 and :97 (`EnergyState::tick`, exp(−1/τ) for τ > 0: every whole τ to 1,000, τ over
    decades, τ = +inf, and τ small enough that −1/τ overflows to −inf); energy.rs:124 (`performance`, exp(−4·(fitness −
    fatigue)), each in tick's [0, 5]); physiology.rs:134 (`stress_from_violation`, exp(−v·0.7), v ≥ 0 radians);
    physiology.rs:297 (`arousal_from_gait`, exp(−s·0.4), s ≥ 0 m/s); proximity.rs:45 (`Falloff::Exponential`,
    exp(−3·d / r), 0 < d < r: the other cases return first);
  - binary64 exp (islands): actr.rs:55 (`recency_bonus`, exp(−λ·elapsed), λ = LN_2 / half_life.max(1), elapsed =
    (now − last_seen).max(0)); curves.rs:104 (`ExponentialDecay::decay_factor`, exp(−λ·elapsed), λ = LN_2 /
    half_life, elapsed > 0, whole and half multiples of the half-life among them); curves.rs:155
    (`LogisticCurve::evaluate`, exp(−steepness·(x − midpoint))); intuition.rs:298 (`sigmoid`, exp(−x) of an ACT-R
    activation ln n − d·ln L + boost + recency, actr.rs:41-65, and of caller-supplied activations in [−50, 50]);
    microbiology.rs:174 (`contagion_avoidance`, exp(−0.3·(r0 − 1)), r0 = β/γ from jivanu's r_naught, 1 on its
    error); microbiology.rs:313 (`drug_sedation`, exp(−0.3·(ratio − 0.5)), ratio = clamp_or(c/ec50, 0, 10, 0));
  - binary32 ln: affective.rs:91 (`emotional_granularity`, ln p, p = |m_e| / Σ|m| over a mood's six components,
    p > EPSILON); traits/ocean.rs:132 (`personality_entropy`, ln(c/15), every c of 1 … 15) and :135 (`5.0f32.ln()`);
    physiology.rs:157 (`pain_intensity`, ln(1 + v), v ≥ 0, and `(1.0 + 5.0_f32).ln()`, ln 6);
  - binary64 ln (islands): actr.rs:44 (`base_level`, ln n for n = count.max(1) as f64, count a u32: every n to
    20,000, then over decades to u32::MAX; and ln L, L = (now − first_seen).max(1): 1, its neighbours, ages to 10^9 s);
    physiology.rs:358 (`arousal_from_heart_rate`, ln hr, hr = resting_bpm.clamp(20, 1000): every whole bpm, and
    uniform);
  - binary32 powf: environment.rs:228 (`wind_chill`, wind_kmh^0.16, wind_kmh = wind_speed_ms·3.6 ≥ 4.8);
    intuition.rs:457 (`synthesize_intuition`, product^(1/3): `1.0 / count as f32` with count 3 in that arm, product the
    descending top three strengths' Iterator::product, each in (0, 1] and at least (1 − sensitivity)·0.5);
  - binary64 pow (island): mood/types.rs:338 (`apply_decay`, 2.0f64^(−elapsed / h), elapsed = µs / 10^6, or ms / 1000
    past num_microseconds' range, h the half-life > 0: 300 by default; results down to the subnormal end);
  - binary64 sin (islands): rhythm.rs:92 (`UltradianRhythm::modulate`, sin(τ·t/period + phase_offset), t a Unix
    timestamp in whole seconds, period.max(1) with 5,400 by default and with_period's [60, 14,400]: arguments to
    about 10^10, through the large-argument reduction); rhythm.rs:240 (`BiorhythmSet::modulate`, sin(τ·elapsed /
    period), elapsed = ms / 1000, the presets 23 h, 28 h and 33 h of rhythm.rs:271-282 and other periods ≥ 1 s);
  - binary64 cos (islands): circadian.rs:162 and :165 (`CircadianRhythm::alertness`, cos(τ·(h − 10)/24) and
    cos(τ·(h − 14)/12), h = local_hour's (hour + minute/60 + second/3600 + offset − shift).rem_euclid(24),
    circadian.rs:135-146: every second of the day at offset 0 for the neutral chronotype, then f32 offsets in
    [−14, 14] and the five chronotype shifts); rhythm.rs:168 (`SeasonalRhythm::modulate`, cos(τ·(day − peak_day) /
    year), day 0 … 365, year.max(1), with 365.25 and peak 172 by default: every day at the defaults, then others).
  Left out as not transcendental: `.powi(2)` (mood/history.rs:164, a product, class B) and every `.sqrt()` (class B).
- The binary32 midpoints (scripts/oracle/midpoints32.tsv, probe P2's exhaustive scans: ln 8, powf 5 at binary32 0.16
  and 5 at binary32 1/3, exp none) are a forced section of logf and powf, with their neighbours ±2 ulps; each row must
  come back flagged, with the file's binary64 and binary32 bits, and with plain narrowing wrong exactly where the file
  says `wrong`. sharira's near-midpoint screen covers expf and logf and, new here, powf at each of bhava's two exponents
  (bases over every normal binade, screened with the host's `x ** e`).
- The driver's result file ends in a trailer (a magic word, the function id and n) after the result regions, so a run
  counts only if the file has exactly the expected size and trailer. Every target runs in both modes by default
  (bhava's gates run all three); the driver's output goes to a file with a timeout, never a pipe (sharira's 2026-12-04
  fix: a cold `wine` starts wineserver and the prefix's services, which inherit the driver's descriptors and outlive
  it, so a pipe never reached EOF), and wine's exit status and stdout are never trusted alone: wine has cut a
  program's output short and still exited 0.
- A runner missing from the host (qemu-aarch64, wine) stops the run with exit 2, naming it; it is never skipped.
- kimiya's pow family of squares and cubes keeps a cube a³·2^(3e) inside binary64's range: as sharira has it,
  math.ldexp raises OverflowError past 2^1024, which sharira's seed never drew and bhava's 8006 does.
- Self-checks run first, every run: `f32_mid` against an exact rational midpoint test on about 20,000 binary64 values
  (constructed midpoints and their neighbours, every P2 row's binary64, random bits), the NaN carriers' bits, the
  constants, and `_exp2` (its subnormal results included) / `_ln` / `_p10` against MPFR. A failing one prints a
  'self-check failed' line naming it and exits 1.

Everything else is sharira's method, unchanged. For each primitive it generates seeded arguments (random.Random with
the seeds above: the same arguments on every host, but for the screened sections), runs a Cyrius driver that calls
the function on every argument on each target, and compares every result bit for bit with the correctly rounded MPFR
value (scripts/oracle/mpfr_ref.py: MPFR at 53 or 24 bits with the format's exponent range, subnormalized). Each
binary64 primitive gets:
- about 10^6 arguments: kimiya 2.0.1's families (binade-uniform over the domain, the dense regions where the code
  changes path or the rounding is delicate, every special and exact case, Lefèvre–Muller's and Hanrot–Lefèvre–Stehlé–
  Zimmermann's hard-to-round arguments, which are directed-rounding worst cases but for one of HARD_SIN's, one of
  HARD_COS's and two of HARD_LN's, the published hard pow pairs), RN_WORST's round-to-nearest worst cases, then
  bhava's own above;
- the accurate path forced (the `_acc` entry point) on 100,000 of them plus the special/hard, round-to-nearest worst
  case and corpus sections;
- the fast path (`_fast`) checked against the full result wherever its rounding test passes;
- the same bits, and the same fast-path flags, on every target.
Each binary32 function gets about 2·10^5 binary32 arguments: binade-uniform over its domain, the regions where the
binary64 code changes path, the call-site families above in binary32 arithmetic, the screened near-midpoint arguments
(within 2^16 binary64 ulps of a binary32 midpoint, from a seeded pool of 8·10^6 with the host libm, a heuristic for
nearness, not an enumeration; --quick shrinks the pool tenfold instead of sampling the section) and the P2 rows.
Every function also gets the golden corpus's class-C rows of its Rust name (tests/golden/*.tsv: write the corpus first
with `gen.py --write .`). The special values, the published hard cases and the round-to-nearest worst cases are also
compared with glibc's libm (2.1.0's, through libm_model.py), reported and not gated; there the port's result is the
f64 tier's name for binary64, and the line counts where the port returns a signaling NaN and glibc a quiet one, and
on how many NaN arguments, and how many invalid operations (a NaN from non-NaN arguments), the port's result (on the
first target, ELF by default) has glibc's exact bits.

The driver is built into --work with the project's cyrius.cyml (`cyrius build`, `--aarch64`, `--win`; any compiler
warning fails the build) and run there under qemu-aarch64 and wine (`WINEDEBUG=-all`). Job and result files are
written there too, never to /tmp, and deleted after each run. Targets run one at a time, and a run counts only if its
result file is whole (one retry, reported). Every target must give the same bits and flags as the first. The exp
overflow and underflow thresholds of both formats come from mpfr_ref.py. No Rust anywhere (ADR 008).
"""
import array
import importlib.util
import math
import os
import random
import shutil
import subprocess
import sys
import time
import traceback
from decimal import Decimal, localcontext
from fractions import Fraction
from pathlib import Path

sys.dont_write_bytecode = True   # no __pycache__ in scripts/oracle/
_here = Path(__file__).resolve().parent


def _load(name):
    """A sibling script by path (`-I` keeps the script's directory off sys.path)."""
    spec = importlib.util.spec_from_file_location(name, _here / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _die(msg):
    """Exit 2 with a message: a usage error, a missing or malformed input, a missing runner, a failed build or run."""
    print(f"cr_verify: {msg}")
    sys.exit(2)


try:
    mpfr_ref = _load("mpfr_ref")
except (OSError, AttributeError) as _exc:   # no libmpfr, or one without a function the binding sets up
    _die(f"MPFR cannot be loaded through scripts/oracle/mpfr_ref.py ({_exc})")
M = mpfr_ref

# (id, name, vendored entry (binary64) or crf32 entry (binary32), f64-tier name (binary64) or None, MPFR reference,
# glibc name, golden function). Ids are kimiya's for binary64, 20 + kimiya's for binary32.
FUNCS = [
    (0, "exp", "_bhv_km_cr_exp", "_bhv64_cr_exp", M.exp, "exp", "f64::exp"),
    (3, "ln", "_bhv_km_cr_ln", "_bhv64_cr_log", M.log, "log", "f64::ln"),
    (5, "pow", "_bhv_km_cr_pow", "_bhv64_cr_pow", M.pow, "pow", "f64::powf"),
    (6, "sin", "_bhv_km_cr_sin", "_bhv64_cr_sin", M.sin, "sin", "f64::sin"),
    (7, "cos", "_bhv_km_cr_cos", "_bhv64_cr_cos", M.cos, "cos", "f64::cos"),
    (20, "expf", "_bhv_cr_expf", None, M.expf, "expf", "f32::exp"),
    (23, "logf", "_bhv_cr_logf", None, M.logf, "logf", "f32::ln"),
    (25, "powf", "_bhv_cr_powf", None, M.powf, "powf", "f32::powf"),
]
REF64 = {20: M.exp, 23: M.log, 25: M.pow}   # the binary64 result each binary32 function narrows
REF_NAME64 = {20: "_bhv_km_cr_exp", 23: "_bhv_km_cr_ln", 25: "_bhv_km_cr_pow"}   # the function giving it
ARITY = {5: 2, 25: 2}                       # argument words; 1 elsewhere
# --tamper's names: (function id, result region). Region 0 is the result word (the vendored function's full result, its
# accurate one in a forced run, a binary32 function's bits), 1 the fast path's result (only where its test passed),
# 2 the f64 tier's name.
TAMPER = {}
for _f in FUNCS:
    TAMPER[_f[1]] = (_f[0], 0)
    if _f[0] < 20:
        TAMPER[_f[1] + "_fast"] = (_f[0], 1)
        TAMPER[_f[3].lstrip("_").replace("_cr", "")] = (_f[0], 2)   # bhv64_exp, bhv64_log, ...
N_UNIFORM = 700_000
N_ACC = 100_000
QUICK_DIV = 10          # --quick keeps 1 argument in QUICK_DIV of every sampled section
QUICK_ACC = 10_000
P2_SECTION = "P2 midpoints (midpoints32.tsv)"
P2_NEIGHBOURS = "P2 midpoints' neighbours (+-2 ulps)"
# The sections run whole in --quick, and (binary64) all forced through the accurate path too.
RN_SECTION = "round-to-nearest worst cases (CORE-MATH's lists)"   # binary64: RN_WORST's
FORCED = ("special+hard", RN_SECTION, "golden corpus (class C)", P2_SECTION, P2_NEIGHBOURS)
NEAR_MID = "near binary32 midpoints (screened)"                    # run whole: --quick shrinks its pool instead
POOL = 8_000_000        # the screen's pool of binary32 arguments (--quick: POOL / QUICK_DIV)
MID_W = 1 << 16         # the screen's window, in binary64 ulps either side of a binary32 midpoint
RUN_TIMEOUT = 1800      # seconds for one driver run on any target: a backstop for a hung runner, not a speed gate
BUILD_TIMEOUT = 900     # seconds for one driver build (the same backstop for a hung compiler)
MAGIC = 0x435256444F4E4531     # the result trailer's first word (an arbitrary constant; on disk, b"1ENODVRC")

fb = mpfr_ref.from_bits
bits = mpfr_ref.bits
f32 = mpfr_ref.f32
f32_bits = mpfr_ref.f32_bits
fb32 = mpfr_ref.from_bits32
INF = float("inf")
NAN = float("nan")


class NaNBits(float):
    """A NaN argument carried as its exact bit pattern (binary32 bits when `w32`), so a signaling NaN reaches the driver
    as itself. Its float value is a NaN: MPFR, which has no signaling NaN, sees a NaN."""

    def __new__(cls, raw, w32=False):
        v = float.__new__(cls, math.nan)
        v.raw = raw
        v.w32 = w32
        return v

    def __repr__(self):
        return f"NaN[{self.raw:0{8 if self.w32 else 16}x}]"

    def snan(self):
        return mpfr_ref.is_snan_token(f"g:{self.raw:08x}" if self.w32 else f"f:{self.raw:016x}")


def enc64(v):
    return v.raw if type(v) is NaNBits else bits(v)


def enc32(v):
    return v.raw if type(v) is NaNBits else f32_bits(v)


def has_snan(a):
    """True if an argument (or either of a pair) is a signaling NaN carried as NaNBits."""
    vals = a if isinstance(a, tuple) else (a,)
    return any(type(v) is NaNBits and v.snan() for v in vals)


# sNaN, −sNaN, the largest-payload sNaN, a payload qNaN and −qNaN, in each format.
NANS64 = [NaNBits(b) for b in (0x7FF0000000000001, 0xFFF0000000000001, 0x7FF7FFFFFFFFFFFF, 0x7FF8000000000001,
                               0xFFF8000000000000)]
NANS32 = [NaNBits(b, True) for b in (0x7F800001, 0xFF800001, 0x7FBFFFFF, 0x7FC00001, 0xFFC00000)]


def nan_pairs(nans):
    """pow's NaN pairs: each NaN against ±0, 1, 2, 0.5, and 1, −1, 2, 0 against each NaN (pow(sNaN, ±0) and
    pow(1, sNaN) are where IEEE's rule and MPFR's differ), and every NaN against every NaN."""
    return [(s, z) for s in nans for z in (0.0, -0.0, 1.0, 2.0, 0.5)] + \
        [(z, s) for s in nans for z in (1.0, -1.0, 2.0, 0.0)] + [(a, b) for a in nans for b in nans]


def ulps(x, k):
    """x moved k ulps along the ordered bit line (k may be negative), staying finite."""
    b = bits(x)
    o = b if b < (1 << 63) else -(b & ((1 << 63) - 1))
    o += k
    nb = o if o >= 0 else ((-o) | (1 << 63))
    y = fb(nb)
    return y if math.isfinite(y) else x


def binade_uniform(rng, n, emin, emax, signs=(1, -1)):
    """n doubles with a uniformly random binade 2^e (emin <= e <= emax; the subnormal binades too) and a
    uniformly random significand in it."""
    out = []
    for _ in range(n):
        e = rng.randint(emin, emax)
        if e < -1022:   # a subnormal binade: the leading bit at 2^e
            k = e + 1074
            x = fb((1 << k) | rng.randrange(0, 1 << k))
        else:
            x = fb(((e + 1023) << 52) | rng.randrange(0, 1 << 52))
        out.append(rng.choice(signs) * x)
    return out


def around(x, k, rng=None, n=None):
    """x and k ulps either side (all of them), or n random offsets within +-k."""
    if n is None:
        return [ulps(x, d) for d in range(-k, k + 1)]
    return [ulps(x, rng.randint(-k, k)) for _ in range(n)]


SPECIALS = [0.0, -0.0, INF, -INF, NAN, fb(1), -fb(1), fb(0x0010000000000000), -fb(0x0010000000000000),
            fb(0x7FEFFFFFFFFFFFFF), -fb(0x7FEFFFFFFFFFFFFF), 1.0, -1.0, 2.0, 0.5, 10.0, 0.1, -0.1,
            fb(0x000FFFFFFFFFFFFF), 2.0 ** -54, -2.0 ** -54, 2.0 ** -53, -2.0 ** -53, 2.0 ** -30, -2.0 ** -30,
            2.0 ** -6, -2.0 ** -6, 708.0, -708.0, 307.0, -307.0] + NANS64


def _b2f(mant, e, neg=False):
    ip, fp = mant.split(".")
    v = Fraction(int(ip + fp, 2), 2 ** len(fp)) * Fraction(2) ** e
    x = float(v)
    return -x if neg else x


# Lefèvre–Muller 2003 worst-case database (Tables 4 and 5): exp and ln hardest-to-round arguments. They are
# directed-rounding worst cases (the exact value within 2^-58 ulp of a binary64), but for HARD_LN's 2^-384 and 2^-35
# entries, which are round-to-nearest ones: see RN_WORST below for the round-to-nearest worst cases.
HARD_EXP = [
    _b2f("1.1110110100110001100011101111101101100010011111101010", -27, True),
    _b2f("1.0100000000000000000000000000000000000000000000110010", -46, True),
    _b2f("1.0000000000000000000000000000000000000000000000000001", -51, True),
    _b2f("1.1111111111111111111111111111111111111111111111111111", -53),
    _b2f("1.1111111111111111111111111111111111111111111110000000", -46),
    _b2f("1.0001111111111111111111111111111111111111111110101111", -45),
    _b2f("110.00001111010100101111001101111010111011001111110100", 0),
]
HARD_LN = [
    _b2f("1.1110101001110001110110000101110011101110000000100000", -509),
    _b2f("1.1001010001110110111000110000010011001101011111000111", -384),
    _b2f("1.0010011011101001110001001101001100100111100101100000", -232),
    _b2f("1.0110000100111001010101011101110010000000001011111000", -35),
    _b2f("1.0110001010101000100001100001001101100010100110110110", 678),
]
LN2 = 0.6931471805599453      # RN(ln 2) (a self-check holds it to MPFR's)
LOG2_10 = 3.321928094887362   # RN(log2 10) (likewise)


# ── host-independent powers and logarithms for the argument generators ──
#
# sharira's generators draw log-uniform values with `10.0 ** u` and `2.0 ** u` and take math.log, math.log2 and
# math.log10, all of which call the host libm, whose last bits differ between libraries (glibc's, musl's, macOS's):
# the same seed would draw different arguments on different hosts. These evaluate fixed polynomials in binary64
# arithmetic instead (Python floats: IEEE operations, the same bits everywhere). They need not be correctly rounded,
# only the same on every host; a self-check holds them to MPFR within 2^-48 (2^-40 for _p10 over its whole range;
# into the subnormal range, _exp2 over [-1075, -1022], within 2^-48 or one subnormal ulp).

def _exp2(t):
    """2^t for a finite t: the Taylor series of e^(f·ln 2), f = t − floor(t) in [0, 1), to the 20th power by Horner,
    then scaled by 2^floor(t) (math.ldexp: exact, or one rounding into the subnormal range)."""
    n = math.floor(t)
    f = (t - n) * LN2
    p = 1.0
    for k in range(20, 0, -1):
        p = 1.0 + p * f / k
    return math.ldexp(p, n)


def _p10(u):
    """10^u, as _exp2(u·log2 10): a log-uniform draw's power."""
    return _exp2(u * LOG2_10)


def _ln(x):
    """ln x for a positive finite x: x = m·2^e with m in [√½, √2) (math.frexp, exact), s = (m − 1)/(m + 1), and
    ln m = 2·atanh s by its series to s^31 (|s| < 0.172, so the next term is below 2^-80)."""
    m, e = math.frexp(x)
    if m < 0.7071067811865476:
        m *= 2.0
        e -= 1
    s = (m - 1.0) / (m + 1.0)
    z = s * s
    p = 0.0
    for k in range(31, 0, -2):
        p = 1.0 / k + z * p
    return e * LN2 + 2.0 * s * p


def _lg10(x):
    """log10 x for a positive finite x, as _ln(x) / _ln(10)."""
    return _ln(x) / _ln(10.0)


def _pow10(k):
    """10^k for an integer k, its exact value rounded once to binary64 (Fraction's float: correctly rounded)."""
    return float(Fraction(10) ** k)


def args_exp(rng, lim):
    ovf, unf = lim["EXP_OVF"], lim["EXP_UNF"]
    red = []
    for _ in range(30_000):  # reduction boundaries: (K + 1/2)·ln2/512 (K's rounding flips), K·ln2/512 (r ≈ 0)
        k = rng.randint(-550_000, 524_000)
        red.append(ulps((k + 0.5) * LN2 / 512, rng.randint(-3, 3)))
        red.append(ulps(k * LN2 / 512, rng.randint(-3, 3)))
    return [
        ("special+hard", list(SPECIALS) + HARD_EXP + [-h for h in HARD_EXP]),
        ("binade-uniform", binade_uniform(rng, N_UNIFORM, -1074, 9)),
        ("typical [-700,700]", [rng.uniform(-700.0, 700.0) for _ in range(50_000)]),
        ("[-1,1]", [rng.uniform(-1.0, 1.0) for _ in range(50_000)]),
        ("subnormal results", [rng.uniform(unf - 0.01, -708.0) for _ in range(120_000)]),
        ("overflow end", [rng.uniform(700.0, ovf + 0.01) for _ in range(40_000)]),
        ("thresholds+-ulps", around(ovf, 2000) + around(unf, 2000) + around(708.0, 500) + around(-708.0, 500)
         + around(-708.3964185322641, 2000)),                               # the last: results near DBL_MIN
        ("tiny |x|", [math.copysign(_exp2(rng.uniform(-60, -25)), rng.random() - 0.5) for _ in range(60_000)]
         + around(2.0 ** -54, 300) + around(-2.0 ** -54, 300) + around(2.0 ** -30, 300) + around(-2.0 ** -30, 300)),
        ("reduction edges", red),
    ]


# ── sin and cos: kimiya 2.0.1's families (args_sc), with π from Machin's formula ──

def _pi_scaled(bits_):
    """floor(π · 2^bits_), from Machin's formula π = 16·atan(1/5) − 4·atan(1/239) in exact integer arithmetic."""
    def atan_inv(n, scale):
        total, term, k, sign, n2 = 0, scale // n, 1, 1, n * n
        while term:
            total += sign * (term // k)
            term //= n2
            k += 2
            sign = -sign
        return total
    guard = 64
    s = 1 << (bits_ + guard)
    return (16 * atan_inv(5, s) - 4 * atan_inv(239, s)) >> guard


_PI_BITS = 1600
_PI_INT = _pi_scaled(_PI_BITS)


def _kpio2(k):
    """RN(k·π/2) as a double: Python's float(Fraction) rounds correctly."""
    return float(Fraction(k * _PI_INT, 1 << (_PI_BITS + 1)))


def _twopi_int():
    """2/π to 1,344 bits as an integer T (2/π ≈ T/2^1344), kimiya's precision."""
    nb = 1344
    return (1 << (nb + 1 + _PI_BITS)) // _PI_INT, nb


# Lefèvre–Muller 2003 worst cases (kimiya's HARD_SIN, HARD_COS) and the huge-argument cases of Hanrot, Lefèvre, Stehlé
# and Zimmermann (kimiya's HARD_SC_BIG), checked there with 400-bit MPFR.
HARD_SIN = [float.fromhex(h) for h in (
    "0x1.e0000000001c2p-20", "0x1.598bae9e632f6p-7", "0x1.fe767739d0f6dp-2", "0x1.921fb54442d18p+0",
    "0x1.6756745770a51p+1")]
HARD_COS = [float.fromhex(h) for h in (
    "0x1.8000000000009p-23", "0x1.8000000000024p-22", "0x1.2000000000f30p-18", "0x1.06b505550e6b2p-9",
    "0x1.97ccd3d2c438fp-6", "0x1.6b8a6273d7c21p+0")]
HARD_SC_BIG = [4621478864517314 * 2.0 ** 971, 5501214608935005 * 2.0 ** 971, 6381956970095103 * 2.0 ** 797]
PI = math.pi


def closest_to_pio2_multiples(p=53, emax=1023):
    """In every binade [2^e, 2^(e+1)), e = 0 ... emax, the p-bit floats m·2^(e−p+1) closest to a multiple of π/2
    (kimiya's continued-fraction construction)."""
    t, nb = _twopi_int()
    out = []
    for e in range(0, emax + 1):
        if nb - (e - (p - 1)) < 0:
            break
        num, den = t, 1 << (nb - (e - (p - 1)))
        p0, q0, p1, q1 = 0, 1, 1, 0
        a, b = num, den
        conv = []
        while b and q1 < (1 << p):
            c = a // b
            a, b = b, a - c * b
            p0, q0, p1, q1 = p1, q1, c * p1 + p0, c * q1 + q0
            conv.append(q1)
        for q in conv:
            if q < (1 << (p - 13)) or q >= (1 << p):
                continue
            tlo = -(-(1 << (p - 1)) // q)
            for tt in range(tlo, tlo + 4):
                m = tt * q
                if (1 << (p - 1)) <= m < (1 << p):
                    out.append(math.ldexp(float(m), e - (p - 1)))
    return out


def args_sc(rng, lim):
    tiny_edges = [2.0 ** -26, 2.0 ** -27, 2.0 ** -25]
    sp = list(SPECIALS) + [ulps(v, d) for v in tiny_edges for d in range(-3, 4)] + \
        [k * PI / 2 for k in range(-40, 41)] + [ulps(k * PI / 2, d) for k in range(1, 9) for d in (-2, -1, 1, 2)] + \
        [2 * PI, -2 * PI, PI, -PI, 2.0 ** 20, ulps(2.0 ** 20, -1), 2.0 ** 1023, fb(0x7FEFFFFFFFFFFFFF)]
    hard = HARD_SIN + HARD_COS + HARD_SC_BIG + [ulps(h, d) for h in HARD_SC_BIG for d in (-2, -1, 1, 2)]
    hard += [-h for h in hard]
    near = []
    for _ in range(25_000):                        # RN(k π/2) ± ulps, k < 2^40
        k = rng.choice([rng.randint(1, 64), rng.randint(1, 1 << 12), rng.randint(1, 1 << 20), rng.randint(1, 1 << 40)])
        x = _kpio2(k)
        for d in (rng.randint(-40, 40), rng.randint(-3, 3), 0, rng.randint(-2000, 2000)):
            near.append(math.copysign(ulps(x, d), rng.random() - 0.5))
    closest = closest_to_pio2_multiples()
    closest = [ulps(x, d) for x in closest for d in (-1, 0, 1)]
    closest += [-x for x in closest]
    fft = [-(2.0 * PI) / (1 << k) for k in range(1, 21)] + [-(2.0 * PI) / n for n in range(2, 4097)] + \
        [-(2.0 * PI) / rng.randint(2, 1 << 20) for _ in range(40_000)]
    edges = []
    for _ in range(15_000):                        # r near (i + 1/2)/256: the table index's rounding
        i = rng.randint(-201, 201)
        k = rng.choice([0, 0, 1, 2, 3, rng.randint(1, 1 << 19)])
        x0 = k * PI / 2 + (i + 0.5) / 256
        edges += [ulps(x0, rng.randint(-3, 3)), ulps(k * PI / 2 + i / 256, rng.randint(-3, 3))]
    return [
        ("special+hard", sp + hard),
        ("binade-uniform", binade_uniform(rng, 470_000, -1074, 1023)),
        ("PR range [-2.2, 3.2]", [rng.uniform(-2.2, 3.2) for _ in range(100_000)]),
        ("[-8, 8]", [rng.uniform(-8.0, 8.0) for _ in range(40_000)]),
        ("near k*pi/2 (k < 2^40)", near),
        ("closest to k*pi/2 per binade", closest),
        ("FFT angles -2pi/n", fft),
        ("huge [2^20, 2^1024)", binade_uniform(rng, 90_000, 20, 1023)),
        ("[0, 2^20] and the 2^20 edge", [rng.uniform(-2.0 ** 20, 2.0 ** 20) for _ in range(40_000)]
         + around(2.0 ** 20, 2000) + around(-2.0 ** 20, 2000)),
        ("tiny |x|", [math.copysign(_exp2(rng.uniform(-60, -18)), rng.random() - 0.5) for _ in range(40_000)]
         + [ulps(v, d) for v in tiny_edges for d in range(-500, 501)]),
        ("table edges (i + 1/2)/256", edges),
    ]


def args_log(rng, lim):
    edges = []
    for _ in range(40_000):     # interval edges of the 512-entry table, in random binades
        j = rng.randrange(0, 512)
        e = rng.randint(-1021, 1022)
        b = 0x3FE7FC0000000000 + j * (1 << 43) + rng.randint(-4, 4)
        b = (b & 0x000FFFFFFFFFFFFF) | (((b >> 52) + e) << 52)
        if 0 < b < 0x7FF0000000000000:
            edges.append(fb(b))
    return [
        ("special+hard", list(SPECIALS) + HARD_LN + [-1.0, -INF, -2.5]),
        ("powers of 10", [_pow10(k) for k in range(-30, 31)]
         + [ulps(_pow10(k), d) for k in range(-25, 26) for d in range(-50, 51) if d]),
        ("binade-uniform", binade_uniform(rng, N_UNIFORM, -1074, 1023, signs=(1,))),
        ("negative", binade_uniform(rng, 20_000, -1074, 1023, signs=(-1,))),
        ("near 1", [rng.uniform(1 - 2.0 ** -6, 1 + 2.0 ** -6) for _ in range(150_000)] + around(1.0, 3000)),
        ("[0.5,2]", [rng.uniform(0.5, 2.0) for _ in range(50_000)]),
        ("subnormal x", [fb(rng.randrange(1, 1 << 52)) for _ in range(30_000)]),
        ("table edges", edges),
    ]


# Published hard pow cases (Hubrecht, Jeannerod and Zimmermann, "Towards a correctly-rounded and fast power
# function in binary64 arithmetic", ARITH 2023, slides 2, 5 and 6): libraries that misrounded them.
HARD_POW = [
    (float.fromhex("0x1.0fbcd29b56829p-1"), float.fromhex("0x1.57347b643eac2p-1")),
    (float.fromhex("0x1.30b3e414e3d3bp-1"), float.fromhex("0x1.a6c0a38da8066p-1")),
    (float.fromhex("0x1.470574d68e0afp+1"), float.fromhex("0x1.02e0706205c0ep+1")),
    (float.fromhex("0x1.f80b060553772p-1"), float.fromhex("0x1.99cp+13")),      # 49 identical bits
    (float.fromhex("0x1.524ebae943097p+1"), float.fromhex("0x1.ep-2")),         # 64 identical bits
]


def pow_specials():
    """Every C99 Annex F special pair, over the special values of x and y, and pow's NaN pairs."""
    xs = [0.0, -0.0, 1.0, -1.0, INF, -INF, NAN, 0.5, -0.5, 2.0, -2.0, fb(1), -fb(1), 1.5, -1.5,
          fb(0x7FEFFFFFFFFFFFFF), -fb(0x7FEFFFFFFFFFFFFF), 10.0, -10.0]
    ys = [0.0, -0.0, 1.0, -1.0, 2.0, -2.0, 3.0, -3.0, 0.5, -0.5, 2.5, -2.5, INF, -INF, NAN,
          fb(0x7FEFFFFFFFFFFFFF), -fb(0x7FEFFFFFFFFFFFFF), 2.0 ** 53, 2.0 ** 53 + 2, 2.0 ** 53 - 1,
          -(2.0 ** 53 - 1), 2.0 ** 64, 2.0 ** 63 + 2 ** 11, fb(1), -fb(1), 1e-300, 1075.0, -1075.0]
    return [(x, y) for x in xs for y in ys] + nan_pairs(NANS64)


def args_pow(rng, lim):
    """(x, y) pairs over the regions that matter, by section."""
    def t_over(lo, hi, n, xgen):
        out = []
        for _ in range(n):
            x = xgen()
            lx = _ln(x)
            if lx == 0.0:
                continue
            out.append((x, rng.uniform(lo, hi) / lx))
        return out
    pos = lambda: binade_uniform(rng, 1, -1074, 1023, signs=(1,))[0]                  # noqa: E731
    near1 = lambda: 1.0 + math.copysign(_exp2(rng.uniform(-52, -1)), rng.random() - 0.5)   # noqa: E731
    exact = []
    for m in (1, 3, 5, 7, 9, 11, 13, 15, 17, 21, 25, 27, 49, 81, 125, 243, 625, 2187, 3**10, 3**20, 3**33, 5**22,
              7**18):
        for e in range(-1100, 1050, 37):
            x = math.ldexp(float(m), e) if -1200 < e + m.bit_length() < 1024 else 0.0
            if not (0 < x < INF) or x != x:
                continue
            for n in range(1, 41):
                exact.append((x, float(n)))
                exact.append((x, -float(n)))
    for a in (1, 3, 5, 7, 9, 11, 13, 15, 27, 31, 101, 1001, 3**6, 65535, 2**26 - 1):
        for e in range(-540, 520, 23):
            for k, root in ((1, 2), (2, 4), (3, 8), (1, 2)):
                if a ** root >= 2 ** 53 or not (-1074 < root * e + (a ** root).bit_length() < 1024):
                    continue
                x = math.ldexp(float(a ** root), root * e)
                if not (0 < x < INF):
                    continue
                for n in range(1, 36, 2):
                    exact.append((x, n / 2 ** k))
                    exact.append((x, -n / 2 ** k))
    for e in range(-1080, 1024):                       # powers of two: exact, the tie 2^-1075, out of range
        for y in (0.5, 1.5, 2.0, 3.0, -0.5, -1.0, 0.25, 1.25):
            exact.append((math.ldexp(1.0, max(e, -1074)), y))
    exact += [(3 * 2.0 ** -215, 5.0), (9 * 2.0 ** -430, 2.5), (0.5, 1075.0), (0.5, 1074.0), (2.0, -1075.0),
              (4.0, -537.5), (0.25, 537.5), (10.0, 23.0), (10.0, 22.0), (27.0, float.fromhex("0x1.5555555555555p-2"))]
    sq = []                                            # perfect squares and cubes with y = 0.5, 1.5, 2.5, 1/3
    for _ in range(20_000):
        a = rng.randrange(1, 1 << 26)
        e = rng.randint(-330, 330)
        xs = math.ldexp(float(a * a), 2 * e)
        c3 = a ** 3                                # a cube past 2^1024 would raise: kept to the format's range
        xc = math.ldexp(float(c3), 3 * e) if a < (1 << 17) and c3.bit_length() + 3 * e <= 1024 else xs
        for y in (0.5, 1.5, 2.5, -0.5, float.fromhex("0x1.5555555555555p-2")):
            sq.append((xs, y))
            sq.append((xc, y))
    negint = []
    for _ in range(60_000):
        x = -binade_uniform(rng, 1, -60, 60, signs=(1,))[0]
        n = rng.choice([rng.randint(-300, 300), rng.randint(-40, 40), 2 ** 53 + 2 * rng.randint(0, 99),
                        2 ** 53 - 1 - 2 * rng.randint(0, 99), rng.randint(-2000, 2000)])
        negint.append((x, float(n)))
    return [
        ("special+hard", pow_specials() + HARD_POW),
        ("x binade-uniform, y in [-1100,1100]", [(pos(), rng.uniform(-1100.0, 1100.0)) for _ in range(250_000)]),
        ("x binade-uniform, |y ln x| <= 745", t_over(-745.0, 709.0, 200_000, pos)),
        ("typical x in (0,100], y in [-10,10]",
         [(rng.uniform(1e-3, 100.0), rng.uniform(-10.0, 10.0)) for _ in range(50_000)]),
        ("subnormal results", t_over(-745.2, -708.3, 80_000, pos)),
        ("overflow end", t_over(700.0, 709.8, 60_000, pos)),
        ("x near 1, huge y", t_over(-745.0, 709.0, 120_000, near1)),
        ("x subnormal", [(fb(rng.randrange(1, 1 << 52)), rng.uniform(-1.5, 1.5)) for _ in range(30_000)]),
        ("negative x, integer y", negint),
        ("exact and midpoint families", exact),
        ("squares/cubes, y = 1/2, 3/2, 5/2, 1/3", sq),
        ("tiny |y|", [(pos(), math.copysign(_exp2(rng.uniform(-80, -20)), rng.random() - 0.5)) for _ in range(30_000)]),
        ("y = 2.5 (x^2.5)", [(binade_uniform(rng, 1, -500, 409, signs=(1,))[0], 2.5) for _ in range(40_000)]),
    ]


# ── round-to-nearest worst cases: CORE-MATH's lists ──
#
# kimiya's hard cases above are directed-rounding worst cases but for a few. Measured with mid_dist (2026-12-07): the
# exact values of HARD_EXP's seven, three of HARD_LN's five, four of HARD_SIN's five, five of HARD_COS's six and
# HARD_SC_BIG's three (for sin) lie within 2^-43 ulp of a binary64; HARD_LN's 2^-384 and 2^-35 entries, HARD_SIN's
# 0x1.598bae9e632f6p-7 and HARD_COS's 0x1.6b8a6273d7c21p+0 within 2^-54 ulp of a midpoint; nothing else of theirs (the
# negations included) within 0.07 ulp of one. HARD_POW's pairs are round-to-nearest cases, four of five within 2^-50
# ulp. RN_WORST holds round-to-nearest worst cases (pairs for pow) from CORE-MATH's src/binary64/<f>/<f>.wc for f =
# exp, log, pow, sin and cos (MIT licence; Lefèvre's hard-to-round cases and BaCSeL runs; fetched 2026-12-07 from
# gitlab.inria.fr/core-math/core-math). Of each list's distinct finite entries, in file order, whose exact value lies
# within RN_TOL of a binary64 midpoint and whose result has a magnitude of at least 2^-968 (mid_dist's range), it takes
# for each path of the src/crmath.cyr entry point (the comments) k entries at a stride of ⌊n/k⌋, or all n when n ≤ k:
# 64 for exp's inline path, ln's normal x and pow's common case; all of exp's 708 < |x| (11) and ln's subnormal x (26);
# 16 of exp's |x| < 2^-54 and pow's negative x; 32 for each of sin's and cos's two reductions, to which rn_args adds
# their negations (sin is odd and cos even, so −x is exactly as hard). check64 measures every one again on each run.
RN_WORST = {
    "exp": (
        # exp.wc, 2^-54 <= |x| <= 708: the inline path: 64 of 261,450, stride 4,085
        "0x1.0000000000000p-53", "0x1.25fdf401fd0a8p-15", "-0x1.4c5d40000d7c1p-36", "-0x1.752e6f514a5b5p-6",
        "0x1.9aacadeb4c9b7p-25", "-0x1.c13b00000628ap-38", "0x1.e98827c0a4522p-19", "-0x1.44d8a8f9c3523p-27",
        "-0x1.eefde0ef9cff0p-12", "-0x1.84b4fe0b50c24p-12", "-0x1.7df88dbd14d28p+1", "-0x1.3aa90735f1b84p-1",
        "-0x1.f4ba63d46e8d5p-4", "-0x1.a8d05968f4de0p-6", "-0x1.5feb195bf7131p-8", "-0x1.2f80ee929b806p-10",
        "-0x1.d1fca4c291961p-14", "-0x1.911b770306c78p-16", "-0x1.5150973232d47p-18", "-0x1.0c0c2aa20b9dcp-20",
        "-0x1.cb3ecd09da3edp-23", "-0x1.8670b07cdee2bp-25", "-0x1.4721ca3a20757p-27", "-0x1.f3ebe707a0830p-30",
        "-0x1.adecfc0169021p-32", "-0x1.534e500038371p-34", "-0x1.04d94000084e5p-36", "-0x1.bcc600000304cp-39",
        "-0x1.67380000007e0p-41", "-0x1.20a0000000146p-43", "0x1.24fffffffffb4p-45", "0x1.6cbfffffffdf9p-43",
        "0x1.b3cfffffff468p-41", "0x1.feb3fffffc053p-39", "0x1.45977ffff30f3p-36", "0x1.93f25fffb0536p-34",
        "0x1.d35ef7fe555e3p-32", "0x1.217cbefae2947p-29", "0x1.62af1f2149736p-27", "0x1.affc8799c2ed6p-25",
        "0x1.f19232e4e6fe0p-23", "0x1.30a655ce23f93p-20", "0x1.792eac0d47906p-18", "0x1.bd2a3b467b200p-16",
        "0x1.04bd4c8232378p-13", "0x1.5d28b29a3b8c8p-11", "0x1.a06e4de5c3d01p-9", "0x1.ea704eeffe79ep-7",
        "0x1.31ab83b78b299p-4", "0x1.8bb56487a98d8p-2", "0x1.c443b9002bfc5p+0", "0x1.00000000004a0p-53",
        "-0x1.bfffffffffe8cp-52", "-0x1.140000000000fp-48", "0x1.37fffffffffccp-48", "0x1.79fffffffffc3p-46",
        "-0x1.16068cd9e9669p+3", "0x1.305016a1e0b63p+3", "0x1.818b042356ca3p+4", "-0x1.34865092ff091p+5",
        "-0x1.3eefdcaa5d4bcp+9", "0x1.1562a727f7e1cp+9", "0x1.ef6fc8b299b22p+8", "0x1.7fffffffffd80p-52",
        # exp.wc, 708 < |x|: through _bhv_km_cr_exp_fast: all 11
        "0x1.6247c64652117p+9", "0x1.6226951abc4c6p+9", "0x1.6238ba8eda6dbp+9", "0x1.623fd9a5f3d6bp+9",
        "0x1.62432ab15fddfp+9", "0x1.6272f11e471f4p+9", "0x1.627c44d756e24p+9", "0x1.62a180beb45d4p+9",
        "0x1.62a3f7cab59dfp+9", "0x1.62a71379ff4e5p+9", "0x1.62cf0ec71daefp+9",
        # exp.wc, |x| < 2^-54: e^x rounds to 1, through _bhv_km_cr_exp_fast: 16 of 511, stride 31
        "-0x1.ffffffffffe01p-55", "-0x1.ffffffffffe20p-55", "-0x1.ffffffffffe3fp-55", "-0x1.ffffffffffe5ep-55",
        "-0x1.ffffffffffe7dp-55", "-0x1.ffffffffffe9cp-55", "-0x1.ffffffffffebbp-55", "-0x1.ffffffffffedap-55",
        "-0x1.ffffffffffef9p-55", "-0x1.fffffffffff18p-55", "-0x1.fffffffffff37p-55", "-0x1.fffffffffff56p-55",
        "-0x1.fffffffffff75p-55", "-0x1.fffffffffff94p-55", "-0x1.fffffffffffb3p-55", "-0x1.fffffffffffd2p-55",
    ),
    "ln": (
        # log.wc, normal x: the inline path: 64 of 65,737, stride 1,027
        "0x1.bbfff9457d5c3p+0", "0x1.1bda531792265p-48", "0x1.cf1762f8e7dc1p-297", "0x1.6091b95099e0dp-329",
        "0x1.b15ef202be61ep-361", "0x1.c7c9ec52cba1cp-394", "0x1.1f7e761f5a1dfp-426", "0x1.993ceb1828d2dp-458",
        "0x1.5f9278aba203ap-489", "0x1.d0420d8d3b5bfp-522", "0x1.f12d70ee420c2p-555", "0x1.6e212c2df056ep-590",
        "0x1.0434982995bd4p-623", "0x1.1f8ed21f156f5p-655", "0x1.a1d1c7a1260d4p-686", "0x1.afe507fcd4cf0p-719",
        "0x1.367fb34da6976p-753", "0x1.a81c13caa2a09p-785", "0x1.0eea40f7227bdp-817", "0x1.f99cbd1f169f0p-850",
        "0x1.9a9e295fa98ecp-882", "0x1.d6411baf6eb88p-915", "0x1.ca6bbf18d8844p-947", "0x1.748b8eaa1d0ebp-979",
        "0x1.22ea8eb0b54c9p-1010", "0x1.6c94d0b986592p+23", "0x1.9417a3275a9f0p+58", "0x1.2e1d4156f59bep+91",
        "0x1.e3badc6594ca4p+122", "0x1.369d8b50ff2d4p+154", "0x1.427724094c0bbp+187", "0x1.502823f474894p+221",
        "0x1.c94863e7eabeap+254", "0x1.6970f74ed7215p+286", "0x1.02fc7bd7c5f00p+320", "0x1.a50153594652dp+352",
        "0x1.36f96ca5c8213p+385", "0x1.dcb57e0ee2fffp+418", "0x1.0786f1262f6e0p+452", "0x1.70379f3c8e574p+484",
        "0x1.a5660d8b3b68ap+517", "0x1.8cd2c09b977f1p+549", "0x1.32426f6f24715p+581", "0x1.95470d8061057p+615",
        "0x1.16515c3db7a45p+648", "0x1.15c0c9d14f22bp+680", "0x1.489f9f54bea43p+712", "0x1.4c5f63dacabfbp+743",
        "0x1.4eca9c6969cdcp+774", "0x1.53df7e0236d41p+805", "0x1.650af740fd2f6p+839", "0x1.a9069cdab0c4cp+871",
        "0x1.99c41003b6764p+904", "0x1.79b952cceabdbp+936", "0x1.2aea8064f2877p+968", "0x1.0a69337ef82bdp+1000",
        "0x1.b2b3a1c526526p-17", "0x1.7bf40afad9a7fp-51", "0x1.aa4e35730f6c3p-86", "0x1.894c07ee72ebep-119",
        "0x1.8f50aecc91cf6p-150", "0x1.3567ae28fb0fcp-183", "0x1.bf3dc30f5a51dp-216", "0x1.91e886a7554f2p-249",
        # log.wc, subnormal x: scaled by 2^54, through _bhv_km_cr_ln_fast: all 26
        "0x0.8819864d7985dp-1022", "0x0.8e26ace5de305p-1022", "0x0.a39291c8ef4a7p-1022", "0x0.abae673b61d1dp-1022",
        "0x0.b3974779bda24p-1022", "0x0.b3fd99be2faf7p-1022", "0x0.b194cc6373ac4p-1022", "0x0.c24fffdba64fep-1022",
        "0x0.e9fcf1c18a54cp-1022", "0x0.ee0f1d6e3d717p-1022", "0x0.47609196c917bp-1022", "0x0.55a71a1f01e0dp-1022",
        "0x0.57f11408b2353p-1022", "0x0.5f94a9574427bp-1022", "0x0.61dcf2ed723c4p-1022", "0x0.671349642929ep-1022",
        "0x0.72131e05b2645p-1022", "0x0.2483e71c48997p-1022", "0x0.29d204655850ap-1022", "0x0.1104d89f02a00p-1022",
        "0x0.11b74c68c438ep-1022", "0x0.133789cb86cd6p-1022", "0x0.1549018654431p-1022", "0x0.19b99592dfc98p-1022",
        "0x0.087b50e3c0a7fp-1022", "0x0.00b7751dfaafap-1022",
    ),
    "pow": (
        # pow.wc, x positive and normal, 0 < |y| < 2^64: the common case: 64 of 144,863, stride 2,263
        "0x1.c4269c893fd34p+50,0x1.4000000000000p-2", "0x1.c76a4b7ed1ce2p+1,0x1.d000000000000p-1",
        "0x1.ffffffffffffcp+135,0x1.2000000000000p+0", "0x1.5e7f2b9012879p+0,0x1.1800000000000p+5",
        "0x1.18872ff4779c1p+0,0x1.ac00000000000p+6", "0x1.2f757274b193cp+0,-0x1.5000000000000p+4",
        "0x1.1b0052be1e5b0p+0,-0x1.6800000000000p+6", "0x1.53ad1cec120e7p-1,0x1.5800000000000p+5",
        "0x1.7f725317eef30p+0,0x1.6c00000000000p+7", "0x1.50b9284719b3ep-1,0x1.fe00000000000p+7",
        "0x1.37b4314cc86a2p+0,0x1.4600000000000p+8", "0x1.1ad5276d36a3dp-1,0x1.8f00000000000p+8",
        "0x1.aa0fd3e1275b3p-1,0x1.d600000000000p+8", "0x1.55de3248946cep+0,0x1.0e80000000000p+9",
        "0x1.30d29a9f7fccfp-1,0x1.3280000000000p+9", "0x1.4fc8b3abf198ap+0,0x1.5500000000000p+9",
        "0x1.bd1960b44883dp-1,0x1.7700000000000p+9", "0x1.4d10ff8e07113p+0,0x1.9b00000000000p+9",
        "0x1.b8204a7bb9501p+0,0x1.bf00000000000p+9", "0x1.4189c6a0d3eaap+0,0x1.e300000000000p+9",
        "0x1.c90d1dacda8a5p+0,0x1.0240000000000p+10", "0x1.14fbe08dc2b0ep+0,0x1.1600000000000p+10",
        "0x1.601cea564579ep+0,0x1.2a40000000000p+10", "0x1.0317ba7220ae1p+0,0x1.4000000000000p+10",
        "0x1.5ddde7a9ca555p-1,0x1.5680000000000p+10", "0x1.5d943089f9327p-1,0x1.6f00000000000p+10",
        "0x1.829955bf6816ep+0,0x1.89c0000000000p+10", "0x1.6dcc82b955be9p+0,0x1.a740000000000p+10",
        "0x1.71c1f9fbdb6d1p-1,0x1.c5c0000000000p+10", "0x1.d39833e8eead9p-1,0x1.e740000000000p+10",
        "0x1.5e5f5186fcb1bp+0,0x1.0600000000000p+11", "0x1.4855dddebf44ep+0,0x1.1880000000000p+11",
        "0x1.f30ee8abd7a3ep-1,0x1.2d40000000000p+11", "0x1.d7e855ef2dcc1p-1,0x1.42e0000000000p+11",
        "0x1.ffbf1f2d36489p-1,0x1.5a60000000000p+11", "0x1.a4a9287ee7403p-1,0x1.7320000000000p+11",
        "0x1.222fae02c8ae1p+0,0x1.8e80000000000p+11", "0x1.a8cc7431ca95cp-1,0x1.ac40000000000p+11",
        "0x1.fb796f7485b67p-1,0x1.ca00000000000p+11", "0x1.27eaeea97a6d7p+0,0x1.eb80000000000p+11",
        "0x1.c0edfd366b8c5p-1,0x1.0810000000000p+12", "0x1.d8ff91482286fp-1,0x1.1a70000000000p+12",
        "0x1.14803f045a40ep+0,0x1.2fb0000000000p+12", "0x1.d62c21b4a318fp-1,0x1.4650000000000p+12",
        "0x1.0ccdaa3d3f024p+0,0x1.5dd0000000000p+12", "0x1.daa7c067819e9p-1,0x1.7830000000000p+12",
        "0x1.f2266716c0d30p-1,0x1.93a0000000000p+12", "0x1.d8f5cf300b7e1p-1,0x1.b100000000000p+12",
        "0x1.080932f8d61e2p+0,0x1.cf70000000000p+12", "0x1.0f490dbf4225ap+0,0x1.f200000000000p+12",
        "0x1.e07cf0700f161p-1,0x1.0ad8000000000p+13", "0x1.0ef52bc5db12ep+0,0x1.1e68000000000p+13",
        "0x1.0f5b4bb081a36p+0,0x1.32c0000000000p+13", "0x1.f5e97835f9e85p-1,0x1.48a0000000000p+13",
        "0x1.fc5676c4c7a6ep-1,0x1.6078000000000p+13", "0x1.e74d0c775c6adp-1,0x1.7960000000000p+13",
        "0x1.ec84391c3fe22p-1,0x1.93e8000000000p+13", "0x1.1f784abd747b8p-747,-0x1.fa65a134e4e4cp-63",
        "0x1.4e4704fb718b4p-574,-0x1.9c12a046e071cp-60", "0x1.d338303b29349p+1004,0x1.beedf7c1d195cp-59",
        "0x1.f377a6807fbe6p+767,0x1.33ca0da71aaf1p-60", "0x1.7a48d87f1981fp+775,0x1.40031e6456385p-58",
        "0x1.b1a1ace63f391p+1018,-0x1.7ed4940888bd3p-59", "0x1.73b5080000000p+405,0x1.4000000000000p+1",
        # pow.wc, x negative: through _bhv_km_pow_cases: 16 of 2,253, stride 140
        "-0x1.05314db73c549p-1,0x1.2000000000000p+3", "-0x1.ffffffc000000p+347,0x1.0000000000000p+1",
        "-0x1.bd1cdcc000000p+27,0x1.0000000000000p+1", "-0x1.e808ca4000000p+9,0x1.0000000000000p+1",
        "-0x1.a52e4cc000000p-434,0x1.0000000000000p+1", "-0x1.c8cc800000000p+212,0x1.8000000000000p+1",
        "-0x1.a554800000000p+17,0x1.8000000000000p+1", "-0x1.9663800000000p-125,0x1.8000000000000p+1",
        "-0x1.3088000000000p+165,0x1.0000000000000p+2", "-0x1.4788000000000p+12,0x1.0000000000000p+2",
        "-0x1.b8c0000000000p+204,0x1.4000000000000p+2", "-0x1.ba40000000000p+12,0x1.4000000000000p+2",
        "-0x1.85c0000000000p+8,0x1.4000000000000p+2", "-0x1.f700000000000p+112,0x1.8000000000000p+2",
        "-0x1.c900000000000p+7,0x1.8000000000000p+2", "-0x1.8200000000000p+6,0x1.c000000000000p+2",
    ),
    "sin": (
        # sin.wc, |x| < 2^20: Cody-Waite: 32 of 371,444, stride 11,607
        "0x1.005023d32fee5p+1", "0x1.1133d2e9a1c09p-3", "0x1.bc7e21ac0de6bp+19", "0x1.739ce683b1cf9p+14",
        "0x1.a74fd96fca702p+15", "0x1.84b54d6bfa659p+16", "0x1.1ee388ae26929p-9", "0x1.3f4cea5a36f4cp-9",
        "0x1.8ac44ee3e9648p+3", "0x1.28be52598804bp-17", "0x1.f28a4261bf6dap+10", "0x1.210353ce7496fp+11",
        "0x1.2f842d16ce165p-18", "0x1.9573ea7779f0ep-19", "0x1.27356eb86cb4fp+8", "0x1.4f747439b3242p-25",
        "0x1.30562f8501b5bp+2", "0x1.d794deddaf70ap+0", "0x1.012c49e3ae2afp-18", "0x1.cfda5711f8461p+11",
        "0x1.8ef507631650cp-14", "0x1.e83fa11b81d9ep-24", "0x1.bc205b4a43970p-12", "0x1.e7ef4d7829a7dp-19",
        "0x1.b3388f4d990bap-1", "0x1.5df14326856c2p+9", "0x1.38df0f967677cp-17", "0x1.63062ed7bd30cp+4",
        "0x1.703ca4dd7450fp-16", "0x1.f1283e5256663p-22", "0x1.7d1b54df76ca0p-11", "0x1.8db9cb7511c93p-25",
        # sin.wc, |x| >= 2^20: Payne-Hanek: 32 of 598,679, stride 18,708
        "0x1.9a018e4d34159p+1021", "0x1.6fd9d91d4b655p+545", "0x1.16cc406dd4a70p+501", "0x1.8b1d84202ae68p+465",
        "0x1.08db21e1a515bp+429", "0x1.8a6107f2b4a7dp+389", "0x1.e193efa9123e3p+352", "0x1.fe67dc4da45c6p+316",
        "0x1.c7e4d6c09f71cp+279", "0x1.1bf40b0ea4ef6p+241", "0x1.5dc67c9ed0c25p+203", "0x1.14de81d04a09ap+167",
        "0x1.5e0e348ebbea3p+130", "0x1.d25a76880728cp+93", "0x1.781157512cc73p+51", "0x1.a102565193bb0p+510",
        "0x1.6e9e4f9d1776dp+600", "0x1.13734a97d6643p+637", "0x1.e2e7132f00fadp+674", "0x1.f33c7e847d370p+713",
        "0x1.77419481510fcp+750", "0x1.ed4e5c0cb614ap+786", "0x1.a2f1c53345910p+822", "0x1.7bbf0989ddaf5p+859",
        "0x1.6f1827530cc23p+896", "0x1.3ca424c1db447p+933", "0x1.845b05e511abep+969", "0x1.0d2a1a2de5503p+1006",
        "0x1.810cf6616c23dp+26", "0x1.2fa5749f23bcap+22", "0x1.cc562ffc2ec47p+22", "0x1.98e27ac6f6df8p+20",
    ),
    "cos": (
        # cos.wc, |x| < 2^20: Cody-Waite: 32 of 24,046, stride 751
        "0x1.0009effd4bedap-12", "0x1.704714dc9d10ep-13", "0x1.f2702bee665c5p-4", "0x1.6a09e667f3d08p-27",
        "0x1.752e50db3a398p-25", "0x1.20e33499a21acp-23", "0x1.cec1c7d865e3ep-22", "0x1.790d3d8f83665p-20",
        "0x1.256b2c2e53daep-18", "0x1.b93c645ad8471p-17", "0x1.b08f2b3e09c3fp-15", "0x1.661c7eabc9a0dp-13",
        "0x1.309fefd3133a8p-11", "0x1.f6a8ce9786feep-10", "0x1.bc5793c5f7b66p-8", "0x1.54e865c57ab13p-6",
        "0x1.088b5d7955b54p-4", "0x1.a193e610e93d8p-3", "0x1.3bb6bd86c87e9p-1", "0x1.f0b367d0bbb2ap+0",
        "0x1.2038523b5ec2ap+3", "0x1.fbeecf944f9bbp+4", "0x1.f0f4cd69763b5p+4", "0x1.9088d0b50a895p+6",
        "0x1.fc9a82cafcb40p+7", "0x1.83c0592c8265fp+9", "0x1.c2d2d861df282p+19", "0x1.acecebff03b37p+17",
        "0x1.f6806f8f3f32dp+15", "0x1.761e73488b8d4p+13", "0x1.68533a94fcf93p+12", "0x1.bcc0f7b359af0p+14",
        # cos.wc, |x| >= 2^20: Payne-Hanek: 32 of 514,293, stride 16,071
        "0x1.79bdfefaabfb1p+1023", "0x1.8c2e0aeb74384p+992", "0x1.e387149917d60p+961", "0x1.bda0518e2b018p+930",
        "0x1.036490a0a5974p+898", "0x1.f6bb60cabdd9ep+867", "0x1.c19596ea56192p+836", "0x1.29b22b73a7d7dp+804",
        "0x1.a4cecf4180360p+773", "0x1.7bb58d942d520p+742", "0x1.34743c7349761p+710", "0x1.d36fb057007aep+678",
        "0x1.cf1b157a6d6afp+646", "0x1.b870865347b39p+615", "0x1.9c2737ccbf7c8p+584", "0x1.554acdbda5919p+552",
        "0x1.b1de0f55249cap+521", "0x1.b5bad1426dfb0p+490", "0x1.b353d54b31626p+458", "0x1.2ecf0f3eb2988p+419",
        "0x1.4b1a585382ddap+384", "0x1.c5a073ccab0afp+351", "0x1.2c6ee80f19738p+320", "0x1.126ceeda7b137p+289",
        "0x1.ee6a33672b68ep+257", "0x1.146180eac5f25p+226", "0x1.eb26f2bba5065p+195", "0x1.444ef1950d1bcp+164",
        "0x1.7376919b71dbcp+132", "0x1.7cd64ad631018p+101", "0x1.447d7fa9a479ap+68", "0x1.1d4737387cf73p+32",
    ),
}

RN_TOL = 2.0 ** -40     # every RN_WORST argument's exact value must lie this close to a binary64 midpoint
RN_MIN = 64             # and each function must have at least this many
MPFR_NAME = {"exp": "exp", "ln": "log", "pow": "pow", "sin": "sin", "cos": "cos"}
_MPFR64 = {"exp": M.exp, "log": M.log, "pow": M.pow, "sin": M.sin, "cos": M.cos}


def rn_args(name):
    """RN_WORST's arguments for a binary64 function: floats (sin and cos: then their negations), or (x, y) pairs for
    pow."""
    out = []
    for h in RN_WORST[name]:
        a = tuple(float.fromhex(t) for t in h.split(","))
        out.append(a if len(a) == 2 else a[0])
    return out + [-x for x in out] if name in ("sin", "cos") else out


def mid_dist(name, args):
    """How far the exact value v of MPFR's `name` at args ('exp', 'log', 'pow', 'sin' or 'cos': mpfr_ref binds sin
    and cos as it binds the others) lies from the nearest binary64 midpoint, in units of the binary64 spacing on v's
    side: 0 at a midpoint, 1/2 at a binary64. From mpfr_ref.excess at 600 bits, e = (v − y)/ulp(y) with y = RN(v): the
    spacing g on v's side (to y's neighbour, math.nextafter), then 1/2 − |e|·ulp(y)/g, read to about 2^-54. None when
    y is not finite or |y| < 2^-968, where excess's double v − y would lose bits."""
    y = _MPFR64[name](*args)
    if not math.isfinite(y) or abs(y) < 2.0 ** -968:
        return None
    e = M.excess(name, args, y, 600)
    if e == 0.0:
        return 0.5
    g = abs(math.nextafter(y, INF if e > 0.0 else -INF) - y)
    return 0.5 - abs(e) * math.ulp(y) / g


# ── bhava's own families: its call sites over their ranges (rust-old/src read as text; ADR 010's table) ──
#
# The f32 tier's sites take the width w: at w = 32 every operation is rounded to binary32 in the spec's order (the f32
# tier: expf, logf, powf); at w = 64 to binary64 (the f64 tier, which takes every f32 operation at binary64: exp, ln,
# pow). Rounding each binary64 operation of two binary32 values to binary32 is binary32 arithmetic: double rounding is
# innocuous for + − × ÷ when 53 ≥ 2·24 + 2. The f64 islands' sites are binary64 in both tiers. Each takes a count
# scale sc (0.4 for the binary32 functions, as sharira's).

TAU = 2.0 * math.pi     # std::f64::consts::TAU: RN(2π), exactly twice RN(π)
LN_2 = M.log(2.0)       # core::f64::consts::LN_2
EMOTIONS = 6            # Emotion::ALL (mood/types.rs:26)
TRAITS = 15             # TraitKind::COUNT (traits/kind.rs:58)


def _rnd(w):
    return f32 if w == 32 else float


def _tag(w, text):
    return f"bhava{'' if w == 32 else ' (f64 tier)'}: {text}"


def bhv_exp_f32(rng, w=64, sc=1.0):
    """The f32 tier's exp sites at width w: energy.rs:93, :97, :124; physiology.rs:134, :297; proximity.rs:45."""
    R = _rnd(w)
    taus = [float(t) for t in range(1, 1001)] + [R(_p10(rng.uniform(-3.0, 6.0))) for _ in range(int(20_000 * sc))]
    lo = -45.0 if w == 32 else -323.0                  # tiny τ: −1/τ overflows to −inf (exp gives +0)
    taus += [R(_p10(rng.uniform(lo, -2.0))) for _ in range(int(4_000 * sc))]
    ban = [R(-1.0 / t) for t in taus + [INF] if t > 0.0]                # τ = +inf passes `> 0.0`: exp(−0)
    perf = [R(-4.0 * R(R(rng.uniform(0.0, 5.0)) - R(rng.uniform(0.0, 5.0)))) for _ in range(int(30_000 * sc))]
    perf += [R(-4.0 * R(a - b)) for a in (0.0, R(0.01), 5.0) for b in (0.0, R(0.03), 5.0)]
    c07, c04 = R(0.7), R(0.4)
    viol = [R(-R(rng.uniform(0.0, 30.0)) * c07) for _ in range(int(30_000 * sc))] + [R(-0.0 * c07)]
    gait = [R(-R(rng.uniform(0.0, 40.0)) * c04) for _ in range(int(30_000 * sc))] + [R(-0.0 * c04)]
    prox = []
    for _ in range(int(30_000 * sc)):
        r = R(_p10(rng.uniform(-1.0, 3.0)))
        d = R(rng.uniform(0.0, 1.0) * r)
        if 0.0 < d < r:
            prox.append(R(R(-3.0 * d) / r))
    return [
        (_tag(w, "energy exp(-1/tau), tau > 0"), ban),
        (_tag(w, "energy performance exp(-4*(fitness - fatigue))"), perf),
        (_tag(w, "physiology exp(-v*0.7) and exp(-s*0.4)"), viol + gait),
        (_tag(w, "proximity exp(-3*d/r), 0 < d < r"), prox),
    ]


def _activation(rng):
    """An ACT-R activation as actr.rs:41-65 computes it (binary64): (ln n − d·ln L + boost) + recency."""
    n = float(rng.choice((rng.randint(1, 20), rng.randint(1, 10_000))))
    age = max(_p10(rng.uniform(-1.0, 8.0)), 1.0)
    d = rng.choice((0.5, rng.uniform(0.0, 1.0)))
    base = M.log(n) - d * M.log(age)
    boost = rng.choice((0.0, rng.uniform(0.0, 5.0)))
    rec = M.exp(-(LN_2 / max(rng.choice((300.0, rng.uniform(1.0, 3600.0))), 1.0)) * _p10(rng.uniform(-2.0, 6.0)))
    return (base + boost) + rec


def bhv_exp_islands(rng, sc=1.0):
    """The f64 islands' exp: actr.rs:55, curves.rs:104, :155, intuition.rs:298, microbiology.rs:174, :313."""
    rec = []
    for _ in range(int(40_000 * sc)):
        hl = rng.choice((300.0, rng.uniform(0.0, 3600.0), _p10(rng.uniform(-3.0, 7.0))))
        lam = LN_2 / max(hl, 1.0)
        now = rng.uniform(0.0, 1e7) if rng.random() < 0.5 else float(rng.randint(1_600_000_000, 2_000_000_000))
        last = now - rng.choice((0.0, _p10(rng.uniform(-3.0, 7.0))))
        rec.append(-lam * max(now - last, 0.0))
    dec = []
    for _ in range(int(40_000 * sc)):
        hl = _p10(rng.uniform(-6.0, 9.0))
        lam = LN_2 / hl
        el = hl * rng.choice((1.0, 2.0, 3.0, 0.5, 1.5, 10.0, 64.0, 1000.0)) if rng.random() < 0.25 else \
            _p10(rng.uniform(-6.0, 12.0))
        dec.append(-lam * el)
    lg = []
    for _ in range(int(40_000 * sc)):
        st = rng.choice((4.0, 1.0, 10.0, 2.0, 2.5, rng.uniform(0.01, 50.0)))
        mid = rng.choice((0.0, 5.0, 3.0, rng.uniform(-100.0, 100.0)))
        x = mid + rng.uniform(-30.0, 30.0) / st if rng.random() < 0.8 else \
            mid + math.copysign(_exp2(rng.uniform(-60.0, 0.0)), rng.random() - 0.5)
        lg.append(-st * (x - mid))
    sig = [-_activation(rng) for _ in range(int(30_000 * sc))]          # and caller-supplied activations
    sig += [-rng.uniform(-50.0, 50.0) for _ in range(int(10_000 * sc))]
    mic = [-0.3 * (1.0 - 1.0)]                         # r_naught's error: r0 = 1
    for _ in range(int(20_000 * sc)):
        r0 = _p10(rng.uniform(-3.0, 2.0)) / _p10(rng.uniform(-3.0, 1.0))
        mic.append(-0.3 * (r0 - 1.0))
    for _ in range(int(20_000 * sc)):
        q = _p10(rng.uniform(-3.0, 3.0)) / _p10(rng.uniform(-2.0, 2.0))
        ratio = min(max(q, 0.0), 10.0)
        mic.append(-0.3 * (ratio - 0.5))
    mic += [-0.3 * (r - 0.5) for r in (0.0, 0.5, 10.0)]
    return [
        ("bhava: ACT-R recency -lambda*elapsed", rec),
        ("bhava: ExponentialDecay -lambda*elapsed", dec),
        ("bhava: LogisticCurve -steepness*(x - midpoint)", lg),
        ("bhava: intuition sigmoid -activation", sig),
        ("bhava: microbiology -0.3*(r0 - 1), -0.3*(ratio - 0.5)", mic),
    ]


def bhv_ln_f32(rng, w=64, sc=1.0):
    """The f32 tier's ln sites at width w: affective.rs:91; traits/ocean.rs:132, :135; physiology.rs:157 (both)."""
    R = _rnd(w)
    eps = 2.0 ** -23 if w == 32 else 2.0 ** -52        # f32::EPSILON, f64::EPSILON in the f64 tier
    gran = []
    for _ in range(int(25_000 * sc)):
        m = [R(rng.uniform(-1.0, 1.0)) if rng.random() < 0.7 else
             rng.choice((0.0, R(rng.uniform(-1e-3, 1e-3)), 1.0, -1.0, R(_exp2(-rng.uniform(20.0, 60.0)))))
             for _ in range(EMOTIONS)]
        total = 0.0
        for v in m:
            total = R(total + abs(v))
        if total < eps:
            continue
        for v in m:
            p = R(abs(v) / total)
            if p > eps:
                gran.append(p)
    ocean = [R(float(c) / float(TRAITS)) for c in range(1, TRAITS + 1)] + [5.0]
    pain = [R(1.0 + R(rng.uniform(0.0, 50.0))) for _ in range(int(30_000 * sc))]
    pain += [R(1.0 + R(_exp2(-rng.uniform(1.0, 60.0)))) for _ in range(int(5_000 * sc))] + [1.0, 6.0]
    return [
        (_tag(w, "affective emotional_granularity ln p"), gran),
        (_tag(w, "ocean personality_entropy ln(c/15), ln 5"), ocean),
        (_tag(w, "physiology pain_intensity ln(1 + v), ln 6"), pain),
    ]


def bhv_ln_islands(rng, sc=1.0):
    """The f64 islands' ln: actr.rs:44 (ln n and ln L), physiology.rs:358 (ln hr)."""
    umax = 2 ** 32 - 1
    ns = [float(k) for k in range(1, 20_001)]
    ns += [float(min(int(_p10(rng.uniform(4.3, _lg10(float(umax))))), umax)) for _ in range(int(20_000 * sc))]
    ns.append(float(umax))
    ages = [1.0] + [ulps(1.0, k) for k in range(1, 201)]
    for _ in range(int(40_000 * sc)):
        now = rng.uniform(0.0, 1e9) if rng.random() < 0.5 else float(rng.randint(1_600_000_000, 2_000_000_000))
        first = now - rng.choice((0.5, _p10(rng.uniform(-1.0, 9.0))))
        ages.append(max(now - first, 1.0))
    hr = [float(b) for b in range(20, 1001)] + [rng.uniform(20.0, 1000.0) for _ in range(int(20_000 * sc))]
    return [
        ("bhava: ACT-R ln n, n a u32 count", ns),
        ("bhava: ACT-R ln age, age >= 1", ages),
        ("bhava: physiology ln hr, hr in [20, 1000]", hr),
    ]


def bhv_pow_f32(rng, w=64, sc=1.0):
    """The f32 tier's powf sites at width w: environment.rs:228 (x^0.16), intuition.rs:457 (x^(1/3))."""
    R = _rnd(w)
    e16, e13 = R(0.16), R(1.0 / R(3.0))
    lo = R(4.8)
    wind = []
    for _ in range(int(40_000 * sc)):
        kmh = R(R(rng.uniform(4.8 / 3.6, 60.0)) * R(3.6))
        if kmh >= lo:
            wind.append((kmh, e16))
    wind += [(R(_p10(rng.uniform(_lg10(4.8), 4.0))), e16) for _ in range(int(10_000 * sc))]
    geo = []
    for _ in range(int(50_000 * sc)):
        sens = rng.choice((0.5, 1.0, 0.0, rng.uniform(0.0, 1.0)))
        thr = R(R(1.0 - R(sens)) * 0.5)
        ss = []
        for _ in range(rng.randint(3, 6)):
            u = rng.random()
            if u < 0.1:
                s = 1.0                                # a raw strength above 1, clamped
            elif u < 0.2 and thr == 0.0:
                s = R(_exp2(-rng.uniform(0.0, 140.0 if w == 32 else 1070.0)))
            else:
                s = R(rng.uniform(thr, 1.0))
            if s > 0.0 and s >= thr:
                ss.append(s)
        if len(ss) < 3:
            continue
        ss.sort(reverse=True)
        geo.append((R(R(ss[0] * ss[1]) * ss[2]), e13))
    return [
        (_tag(w, "environment wind_chill wind_kmh^0.16"), wind),
        (_tag(w, "intuition geometric mean product^(1/3)"), geo),
    ]


def bhv_pow_islands(rng, sc=1.0):
    """The f64 island's pow: mood/types.rs:338, the decay factor 2^(−elapsed / h)."""
    out = []
    for _ in range(int(100_000 * sc)):
        us = rng.choice((rng.randint(1, 10 ** 6), rng.randint(1, 10 ** 9), rng.randint(1, 10 ** 13),
                         rng.randint(1, 2 ** 62)))
        el = float(us) / 1_000_000.0                   # `us as f64 / 1_000_000.0`: the cast rounds first
        h = rng.choice((300.0, 60.0, _p10(rng.uniform(-3.0, 8.0)), float(rng.randint(1, 86_400))))
        out.append((2.0, -el / h))
    for _ in range(int(2_000 * sc)):                   # past num_microseconds' range: ms / 1000
        ms = rng.randint(2 ** 63 // 1000, 2 ** 62)
        out.append((2.0, -(float(ms) / 1000.0) / rng.choice((300.0, _p10(rng.uniform(-3.0, 8.0))))))
    edge = [(2.0, rng.uniform(-1080.0, -1015.0)) for _ in range(int(20_000 * sc))]
    edge += [(2.0, y) for y in (-1074.0, -1074.5, -1075.0, -1075.5, -1022.0, -1023.0, -1021.5)]
    edge += [(2.0, -_exp2(-rng.uniform(1.0, 60.0))) for _ in range(int(10_000 * sc))]
    return [
        ("bhava: mood decay 2^(-elapsed/h)", out),
        ("bhava: mood decay near the subnormal end and near 1", edge),
    ]


def bhv_sin(rng, sc=1.0):
    """The f64 islands' sin: rhythm.rs:92 (ultradian) and rhythm.rs:240 (biorhythm)."""
    ult = []
    for _ in range(int(150_000 * sc)):
        t = float(rng.choice((rng.randint(1_700_000_000, 1_900_000_000), rng.randint(-2_208_988_800, 4_102_444_800),
                              rng.randint(0, 10 ** 6))))
        p = rng.choice((5400.0, 60.0, 14400.0, rng.uniform(60.0, 14400.0), max(_p10(rng.uniform(-3.0, 8.0)), 1.0)))
        off = rng.choice((0.0, 0.0, rng.uniform(-PI, PI), rng.uniform(-1000.0, 1000.0)))
        ult.append(TAU * t / p + off)
    bio = []
    for _ in range(int(150_000 * sc)):
        ms = rng.choice((rng.randint(0, 10 ** 9), rng.randint(0, 3_200_000_000_000), rng.randint(-10 ** 12, 10 ** 12)))
        p = rng.choice((23.0 * 3600.0, 28.0 * 3600.0, 33.0 * 3600.0, max(_p10(rng.uniform(-1.0, 8.0)), 1.0)))
        bio.append(TAU * (float(ms) / 1000.0) / p)
    return [
        ("bhava: ultradian tau*t/period + phase_offset", ult),
        ("bhava: biorhythm tau*elapsed/period", bio),
    ]


def _local_hour(sec, off, shift):
    """circadian.rs:135-146's local_hour for a second of the UTC day (binary64, in the spec's order)."""
    u = (float(sec // 3600) + float(sec // 60 % 60) / 60.0) + float(sec % 60) / 3600.0
    s = (u + off) - shift
    r = math.fmod(s, 24.0)                             # f64::rem_euclid(24.0): exact %, then + 24 when negative
    return r + 24.0 if r < 0.0 else r


def bhv_cos(rng, sc=1.0):
    """The f64 islands' cos: circadian.rs:162, :165 (alertness) and rhythm.rs:168 (seasonal)."""
    def both(h):
        return [TAU * (h - 10.0) / 24.0, TAU * (h - 14.0) / 12.0]
    day = []
    for sec in range(86_400):
        day += both(_local_hour(sec, 0.0, 0.0))
    circ = []
    for _ in range(int(60_000 * sc)):
        off = rng.choice((float(rng.randint(-14, 14)), rng.randint(-56, 56) / 4.0, f32(rng.uniform(-14.0, 14.0))))
        circ += both(_local_hour(rng.randrange(86_400), off, float(rng.randint(-2, 2))))
    sea = [TAU * (float(d) - 172.0) / 365.25 for d in range(366)]
    for _ in range(int(40_000 * sc)):
        d = float(rng.randint(0, 365))
        peak = rng.choice((172.0, float(rng.randint(0, 365)), rng.uniform(-1000.0, 1000.0)))
        yr = rng.choice((365.25, 365.0, 366.0, max(_p10(rng.uniform(-2.0, 5.0)), 1.0)))
        sea.append(TAU * (d - peak) / yr)
    return [
        ("bhava: circadian every second, offset 0, neutral", day),
        ("bhava: circadian offsets and chronotypes", circ),
        ("bhava: seasonal tau*(day - peak)/year", sea),
    ]


def bhv64_exp(rng):
    return bhv_exp_islands(rng) + bhv_exp_f32(rng, 64)


def bhv64_ln(rng):
    return bhv_ln_islands(rng) + bhv_ln_f32(rng, 64)


def bhv64_pow(rng):
    return bhv_pow_islands(rng) + bhv_pow_f32(rng, 64)


# ── binary32: the arguments of src/crf32.cyr's functions ──

F32_MAX = fb32(0x7F7FFFFF)
F32_MIN = 2.0 ** -126
F32_SUB = fb32(1)
SPECIALS32 = [0.0, -0.0, INF, -INF, NAN, F32_SUB, -F32_SUB, F32_MIN, -F32_MIN, F32_MAX, -F32_MAX, 1.0, -1.0, 2.0,
              0.5, 10.0, f32(0.1), -f32(0.1), fb32(0x007FFFFF), 2.0 ** -24, -2.0 ** -24, 2.0 ** -25, -2.0 ** -25,
              2.0 ** -12, -2.0 ** -12, 2.0 ** -6, -2.0 ** -6, 88.0, -88.0, 100.0, -100.0] + NANS32


def ulps32(x, k):
    """The binary32 x moved k ulps along the ordered bit line, staying finite."""
    b = f32_bits(x)
    o = b if b < 0x80000000 else -(b & 0x7FFFFFFF)
    o += k
    y = fb32(o if o >= 0 else ((-o) | 0x80000000))
    return y if math.isfinite(y) else x


def around32(x, k):
    return [ulps32(x, d) for d in range(-k, k + 1)]


def binade_uniform32(rng, n, emin, emax, signs=(1, -1)):
    """n binary32 values with a uniformly random binade 2^e (emin <= e <= emax, the subnormal binades too) and a
    uniformly random significand in it."""
    out = []
    for _ in range(n):
        e = rng.randint(emin, emax)
        if e < -126:
            k = e + 149
            b = (1 << k) | rng.randrange(0, 1 << k)
        else:
            b = ((e + 127) << 23) | rng.randrange(0, 1 << 23)
        out.append(rng.choice(signs) * fb32(b))
    return out


def f32_mid(b):
    """1 if the binary64 bits b are a binary32 midpoint (halfway between adjacent binary32 values, subnormal ones and
    f32::MAX / 2^128 included), as src/crf32.cyr's `_bhv_f32_is_mid` decides; else 0."""
    eb = (b >> 52) & 0x7FF
    e = eb - 1023
    if eb == 0 or eb == 0x7FF or e >= 128 or e < -150:
        return 0
    m = (b & 0xFFFFFFFFFFFFF) | (1 << 52)
    s = 28 if e >= -126 else -e - 98            # the midpoint grid is 2^(e−24), or 2^-150 below 2^-126
    return int(m & ((2 << s) - 1) == 1 << s)


def _mid_exact(b):
    """f32_mid's definition, independently: y (finite, |y| < 2^128) is a binary32 midpoint when y / (u/2) is an odd
    integer, u the binary32 spacing at |y| (2^(e − 23) for e ≥ −126, 2^-149 below), in exact rational arithmetic."""
    y = fb(b)
    if not math.isfinite(y) or y == 0.0 or abs(y) >= 2.0 ** 128:
        return 0
    e = math.frexp(abs(y))[1] - 1
    q = Fraction(abs(y)) / (Fraction(2) ** (max(e, -126) - 24))
    return int(q.denominator == 1 and q.numerator % 2 == 1)


def near_mid32(rng, fns, emin, emax, signs, quick):
    """Binary32 arguments, binade-uniform with |x| in [2^emin, 2^(emax+1)), whose binary64 result under one of fns
    (the host libm's, within an ulp of the correctly rounded one) lies within MID_W binary64 ulps of a binary32
    midpoint, from a pool of POOL (normal binary32 results; the screen reads the low 29 significand bits)."""
    n = POOL // QUICK_DIV if quick else POOL
    raw = array.array("Q")
    raw.frombytes(rng.randbytes(8 * n))
    nb, e0 = emax - emin + 1, emin + 127
    sg = 0x80000000 if signs else 0
    us = array.array("I", ((((u >> 23) & 0xFFFFF) % nb + e0) << 23 | (u & 0x7FFFFF) | ((u >> 32) & sg) for u in raw))
    del raw
    fl = array.array("f")
    fl.frombytes(us.tobytes())
    xs = fl.tolist()
    del us, fl
    keep = set()
    for fn in fns:
        q = array.array("Q")
        q.frombytes(array.array("d", map(fn, xs)).tobytes())
        keep.update(i for i, b in enumerate(q) if ((b - 0x10000000 + MID_W) & 0x1FFFFFFF) <= 2 * MID_W)
    return [xs[i] for i in sorted(keep)]


def args_expf(rng, lim):
    ovf, unf, sub = lim["EXPF_OVF"], lim["EXPF_UNF"], lim["EXPF_SUB"]
    edges = [2.0 ** -24, 2.0 ** -25, 2.0 ** -26, 2.0 ** -27, 2.0 ** -30]
    return [
        ("special+hard", list(SPECIALS32) + [ovf, unf, sub, -ovf]),
        ("binade-uniform", binade_uniform32(rng, 90_000, -149, 6)),
        ("typical [-104, 89]", [f32(rng.uniform(-104.0, 89.0)) for _ in range(20_000)]),
        ("[-1, 1]", [f32(rng.uniform(-1.0, 1.0)) for _ in range(10_000)]),
        ("subnormal results", [f32(rng.uniform(unf, sub)) for _ in range(10_000)]),
        ("thresholds+-ulps", around32(ovf, 2000) + around32(unf, 2000) + around32(sub, 2000)),
        ("near 1: |x| near 2^-24 ... 2^-30", [ulps32(s * v, d) for v in edges for s in (1.0, -1.0)
                                              for d in range(-300, 301)]),
    ]


def args_logf(rng, lim):
    p10 = [f32(_pow10(k)) for k in range(-45, 39)]
    p10 = [v for v in p10 if 0.0 < v < INF]
    p10 += [ulps32(f32(_pow10(k)), d) for k in range(-30, 31) for d in range(-50, 51) if d]
    return [
        ("special+hard", list(SPECIALS32) + [-1.0, -INF, -2.5]),
        ("powers of 10", p10),
        ("binade-uniform", binade_uniform32(rng, 100_000, -149, 127, signs=(1,))),
        ("negative", binade_uniform32(rng, 2_000, -149, 127, signs=(-1,))),
        ("near 1", [f32(rng.uniform(1 - 2.0 ** -6, 1 + 2.0 ** -6)) for _ in range(20_000)] + around32(1.0, 3000)),
        ("[0.5, 2]", [f32(rng.uniform(0.5, 2.0)) for _ in range(10_000)]),
        ("subnormal x", [fb32(rng.randrange(1, 1 << 23)) for _ in range(5_000)]),
    ]


POW_E16 = f32(0.16)          # environment.rs:228's exponent, 0x3E23D70A
POW_E13 = f32(1.0 / 3.0)     # intuition.rs:457's `1.0 / count as f32` at count 3, 0x3EAAAAAB


def args_powf(rng, lim):
    """binary32 pow: C99's specials over a grid of binary32 values and the NaN pairs; exact cases (`_km_pow_exact`'s:
    small integer powers, powers of two, squares and square roots of exact values); binade-uniform bases with exponents
    across [-8, 8] and integers; negative bases with integer exponents; results near binary32's overflow, underflow and
    subnormal range; and bhava's two exponents over every binade of the base, negative and special bases included."""
    vals = [0.0, -0.0, 1.0, -1.0, 0.5, -0.5, 2.0, -2.0, 3.0, F32_SUB, -F32_SUB, F32_MIN, F32_MAX, INF, -INF, NAN,
            f32(0.33), -f32(0.33), f32(1e-3), f32(1e4), POW_E16, POW_E13]
    spec = [(x, y) for x in vals for y in vals] + nan_pairs(NANS32)
    exact = []
    for _ in range(20_000):
        a = rng.randint(2, 4095)
        p = rng.randint(1, 12)
        exact.append((float(a), float(p)))
        exact.append((float(a * a), 0.5))
        k = rng.randint(-60, 60)
        exact.append((math.ldexp(1.0, k), f32(rng.choice((0.5, 0.25, 1.5, 3.0, -0.5, -2.0)))))
    bu = lambda e0, e1: binade_uniform32(rng, 1, e0, e1, signs=(1,))[0]       # noqa: E731
    wide = [(bu(-149, 127), f32(rng.uniform(-8.0, 8.0))) for _ in range(60_000)]
    wide += [(bu(-149, 127), float(rng.randint(-20, 20))) for _ in range(20_000)]
    neg = [(-bu(-40, 40), float(rng.randint(-9, 9))) for _ in range(20_000)]
    edge = []
    for _ in range(20_000):                       # x^y near 2^128, 2^-126 and 2^-149: y = t / log2 x
        x = bu(-20, 20)
        if x == 1.0:
            continue
        t = rng.choice((128.0, -126.0, -149.0)) + rng.uniform(-1.0, 1.0)
        y = f32(t / (_ln(x) / LN2))
        edge.append((x, y))
    own = [(bu(-149, 127), e) for e in (POW_E16, POW_E13) for _ in range(25_000)]
    own += [(s * x, e) for e in (POW_E16, POW_E13) for s in (1.0, -1.0)
            for x in (0.0, F32_SUB, F32_MIN, 1.0, F32_MAX, INF)]
    own += [(-bu(-149, 127), e) for e in (POW_E16, POW_E13) for _ in range(1_000)]
    return [
        ("special+hard", spec),
        ("exact cases", exact),
        ("binade-uniform bases", wide),
        ("negative bases, integer exponents", neg),
        ("near overflow, underflow, subnormal", edge),
        ("bhava's exponents 0.16 and 1/3, every binade", own),
    ]


def bhv32_exp(rng, w=32, sc=0.4):
    return bhv_exp_f32(rng, w, sc)


def bhv32_ln(rng, w=32, sc=0.4):
    return bhv_ln_f32(rng, w, sc)


def bhv32_pow(rng, w=32, sc=0.4):
    return bhv_pow_f32(rng, w, sc)


# The screens for the binary32 functions: (seed, host functions, |x| binades, signed, the exponent for powf or None).
SCREEN32 = {
    "expf": [(8201, (math.exp,), -24, 6, True, None)],
    "logf": [(8204, (math.log,), -126, 127, False, None)],
    "powf": [(8206, (lambda x: x ** POW_E16,), -126, 127, False, POW_E16),
             (8207, (lambda x: x ** POW_E13,), -126, 127, False, POW_E13)],
}


def p2_rows(root):
    """scripts/oracle/midpoints32.tsv: {'ln': [(x, y64 bits, r32 bits, right?)], 'powf': [((x, e), ...)]} and the
    count lines {scan: (midpoints, arguments)}. A missing or malformed file exits 2, naming the line."""
    path = root / "scripts/oracle/midpoints32.tsv"
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        _die(f"cannot read {path} ({exc})")
    rows, counts = {"ln": [], "powf": []}, {}
    for k, line in enumerate(text.split("\n"), 1):
        if not line or line.startswith("#"):
            continue
        c = line.split("\t")
        try:
            if c[0] == "count":
                counts[c[1]] = (int(c[2]), int(c[3]))
                continue
            if c[4] not in ("right", "wrong"):
                raise ValueError(f"the last column is {c[4]!r}, not right or wrong")
            arg = tuple(fb32(int(t, 16)) for t in c[1].split(","))
            if len(arg) != (1 if c[0] == "ln" else 2):
                raise ValueError(f"{len(arg)} arguments")
            rows[c[0]].append((arg[0] if len(arg) == 1 else arg, int(c[2], 16), int(c[3], 16), c[4] == "right"))
        except (IndexError, KeyError, ValueError) as exc:
            _die(f"{path.name}:{k}: a malformed line ({type(exc).__name__}: {exc}): {line[:72]!r}")
    for fn, keys in (("ln", ("ln",)), ("powf", ("powf@0x3e23d70a", "powf@0x3eaaaaab"))):
        lost = [key for key in keys if key not in counts]
        if lost:
            _die(f"{path.name}: no count line for {', '.join(lost)}")
        n = sum(counts[key][0] for key in keys)
        if len(rows[fn]) != n:
            _die(f"{path.name} has {len(rows[fn])} {fn} rows, its count lines {n}")
    return rows, counts


def golden_args(root, fn, arity, w32):
    """Every class-C argument of `fn` in the golden corpus (tests/golden/*.tsv in name order, rows in file order), a
    NaN pattern kept as its bits (NaNBits). A missing corpus, or a malformed row of `fn`, exits 2."""
    out = []
    tok = "g:" if w32 else "f:"
    write = "write the corpus: python3 -I -B scripts/oracle/gen.py --write ."
    gdir = root / "tests/golden"
    if not (gdir / "math.tsv").exists():
        _die(f"no tests/golden/math.tsv ({write})")
    for path in sorted(gdir.glob("*.tsv")):
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as exc:
            _die(f"cannot read {path} ({exc})")
        for k, line in enumerate(text.split("\n"), 1):
            if not line or line.startswith("#"):
                continue
            cols = line.split("\t")
            if cols[0] != fn or len(cols) < 3 or cols[1] != "C":
                continue
            toks = cols[2].split(" ")
            vals = []
            for t in toks:
                try:
                    if not t.startswith(tok) or len(t) != (10 if w32 else 18):
                        raise ValueError(f"{t!r} is not a {tok} token")
                    b = int(t[2:], 16)
                except ValueError as exc:
                    _die(f"{path.name}:{k}: {fn}: {exc}")
                if w32:
                    vals.append(NaNBits(b, True) if (b >> 23) & 0xFF == 0xFF and b & 0x7FFFFF else fb32(b))
                else:
                    vals.append(NaNBits(b) if (b >> 52) & 0x7FF == 0x7FF and b & 0xFFFFFFFFFFFFF else fb(b))
            if len(vals) != arity:
                _die(f"{path.name}:{k}: {fn} with {len(vals)} inputs")
            out.append(vals[0] if arity == 1 else (vals[0], vals[1]))
    if not out:
        _die(f"no class-C {fn} rows in tests/golden ({write})")
    return out


SEEDS = {"exp": 8001, "ln": 8004, "pow": 8006, "sin": 8007, "cos": 8008}          # kimiya's families, bhava's draws
BHV_SEEDS = {"exp": 8021, "ln": 8024, "pow": 8026, "sin": 8027, "cos": 8028}      # bhava's call-site families
SEEDS32 = {"expf": 8101, "logf": 8104, "powf": 8106}                              # binary32 (screens: SCREEN32)
QUICK_SEED = 8401
ACC_SEED = 8402
ARGS64 = {"exp": args_exp, "ln": args_log, "pow": args_pow, "sin": args_sc, "cos": args_sc}
BHV64 = {"exp": bhv64_exp, "ln": bhv64_ln, "pow": bhv64_pow, "sin": bhv_sin, "cos": bhv_cos}
ARGS32 = {"expf": (args_expf, bhv32_exp), "logf": (args_logf, bhv32_ln), "powf": (args_powf, bhv32_pow)}


def gen_args(f, lim, quick, p2, golden):
    """(arguments, accurate-forced arguments, [(section, start, end)]) for one function; golden is its class-C
    arguments (golden_args)."""
    fid, name = f[0], f[1]
    if fid < 20:
        sections = ARGS64[name](random.Random(SEEDS[name]), lim)
        sections.insert(1, (RN_SECTION, rn_args(name)))
        sections += BHV64[name](random.Random(BHV_SEEDS[name]))
    else:
        rng = random.Random(SEEDS32[name])
        base, own = ARGS32[name]
        sections = base(rng, lim) + own(rng)
        key = {"logf": "ln", "powf": "powf"}.get(name)
        if key and p2[key]:
            sections.append((P2_SECTION, [r[0] for r in p2[key]]))
            if key == "ln":
                nb = [ulps32(x, d) for x, _, _, _ in p2[key] for d in (-2, -1, 1, 2)]
            else:
                nb = [(ulps32(x, d), e) for (x, e), _, _, _ in p2[key] for d in (-2, -1, 1, 2)]
            sections.append((P2_NEIGHBOURS, nb))
        for seed, fns, e0, e1, signed, ex in SCREEN32[name]:
            xs = near_mid32(random.Random(seed), fns, e0, e1, signed, quick)
            sections.append((NEAR_MID if ex is None else f"{NEAR_MID}, exponent {ex!r}",
                             xs if ex is None else [(x, ex) for x in xs]))
    sections.append(("golden corpus (class C)", golden))
    if quick:   # a fixed sample of each section, in order; the forced and screened sections whole
        qr = random.Random(QUICK_SEED)
        sections = [(tag, sec if tag in FORCED or tag.startswith(NEAR_MID) else
                     [sec[i] for i in sorted(qr.sample(range(len(sec)), len(sec) // QUICK_DIV))])
                    for tag, sec in sections]
    xs = []
    spans = []
    for tag, sec in sections:
        spans.append((tag, len(xs), len(xs) + len(sec)))
        xs += sec
    if fid >= 20:
        return xs, [], spans
    head = [a for tag, sec in sections if tag in FORCED for a in sec]
    k = QUICK_ACC if quick else N_ACC
    acc = head + [xs[i] for i in random.Random(ACC_SEED).sample(range(len(xs)), min(k, len(xs)))]
    return xs, acc, spans


# The driver. Its own names carry `crv_`: the stdlib leaves share one namespace with it.
PROBE = r'''# GENERATED by scripts/oracle/cr_verify.py; do not edit (the script rewrites it on every run).
#
# Reads job.bin: u64 words, the function id, the mode and n, then n arguments (two words each for pow and powf; a
# binary32 argument is its bits in the low half). Writes res.bin: three regions of n words, a trailer of three words
# (a magic word, the function id, n), then n flag bytes.
# - binary64 (ids 0, 3, 5, 6, 7), mode 0: region 0 the vendored function's result (`_bhv_km_cr_<f>`), region 1 its
#   fast path's (`_bhv_km_cr_<f>_fast`), region 2 the f64 tier's (`_bhv64_cr_<f>`); the flag 1 if the fast path's
#   rounding test passed. Mode 1: the accurate path's result (`_bhv_km_cr_<f>_acc`) in all three regions, flag 0.
# - binary32 (ids 20, 23, 25; mode 0 only): region 0 the crf32 result's bits (`_bhv_cr_<f>f`), region 1 the binary64
#   result it narrows (the vendored function at the widened arguments), region 2 that result narrowed plainly
#   (`f32_from`, nearest even); the flag 1 if region 1 is a binary32 midpoint (`_bhv_f32_is_mid`).
# Exit status 0, or 2 to 5 on a bad job, a failed allocation, a short read or a failed write.
include "src/crmath_data.cyr"
include "src/crmath.cyr"
include "src/crf32.cyr"

# --tamper's self-test: the function id and region whose word the driver corrupts (its last bit flipped) at one
# argument per run, the first from n/2 on whose word is not a NaN (region 1: and whose fast test passed); id 999:
# none.
var CRV_TAMPER_FID = @TAMPER_FID@;
var CRV_TAMPER_REG = @TAMPER_REG@;

# The arity of function id fid, in argument words; 0 for an unknown id.
#must_use
fn crv_arity(fid): i64 {
    if (fid == 5 || fid == 25) { return 2; }
    if (fid == 0 || fid == 3 || fid == 6 || fid == 7 || fid == 20 || fid == 23) { return 1; }
    return 0;
}

# Stores the three result words at w, w + st and w + 2·st; returns the flag ok.
#must_use
fn crv_put(w, st, v0: f64, v1: f64, v2: f64, ok): i64 {
    store64(w, v0);
    store64(w + st, v1);
    store64(w + st + st, v2);
    return ok;
}

# A binary64 function at a (and b, pow's y): stores its three words (above) and returns the flag.
#must_use
fn crv_f64(fid, mode, a: f64, b: f64, w, st): i64 {
    if (mode == 1) {
        var z: f64 = 0.0;
        if (fid == 0) {
            z = _bhv_km_cr_exp_acc(a);
        } elif (fid == 3) {
            z = _bhv_km_cr_ln_acc(a);
        } elif (fid == 5) {
            z = _bhv_km_cr_pow_acc(a, b);
        } elif (fid == 6) {
            z = _bhv_km_cr_sin_acc(a);
        } else {
            z = _bhv_km_cr_cos_acc(a);
        }
        var zr = crv_put(w, st, z, z, z, 0);
        return zr;
    }
    if (fid == 0) {
        var e0: f64 = _bhv_km_cr_exp(a);
        var e1, e2 = _bhv_km_cr_exp_fast(a);
        var e3: f64 = _bhv64_cr_exp(a);
        var er = crv_put(w, st, e0, e1, e3, e2);
        return er;
    }
    if (fid == 3) {
        var l0: f64 = _bhv_km_cr_ln(a);
        var l1, l2 = _bhv_km_cr_ln_fast(a);
        var l3: f64 = _bhv64_cr_log(a);
        var lr = crv_put(w, st, l0, l1, l3, l2);
        return lr;
    }
    if (fid == 5) {
        var p0: f64 = _bhv_km_cr_pow(a, b);
        var p1, p2 = _bhv_km_cr_pow_fast(a, b);
        var p3: f64 = _bhv64_cr_pow(a, b);
        var pr = crv_put(w, st, p0, p1, p3, p2);
        return pr;
    }
    if (fid == 6) {
        var s0: f64 = _bhv_km_cr_sin(a);
        var s1, s2 = _bhv_km_cr_sin_fast(a);
        var s3: f64 = _bhv64_cr_sin(a);
        var sr = crv_put(w, st, s0, s1, s3, s2);
        return sr;
    }
    var c0: f64 = _bhv_km_cr_cos(a);
    var c1, c2 = _bhv_km_cr_cos_fast(a);
    var c3: f64 = _bhv64_cr_cos(a);
    var cr = crv_put(w, st, c0, c1, c3, c2);
    return cr;
}

# A binary32 function at the bits a (and b, powf's y): stores the crf32 result's bits at w, the binary64 result it
# narrows at w + st and that result's plain narrowing at w + 2·st; returns the midpoint flag.
#must_use
fn crv_f32(fid, a, b, w, st): i64 {
    var xf: f32 = a;
    var xd: f64 = f32_to(a);
    var rb = 0;
    var y: f64 = 0.0;
    if (fid == 20) {
        rb = _bhv_cr_expf(xf);
        y = _bhv_km_cr_exp(xd);
    } elif (fid == 23) {
        rb = _bhv_cr_logf(xf);
        y = _bhv_km_cr_ln(xd);
    } else {
        var yf: f32 = b;
        var yd: f64 = f32_to(b);
        rb = _bhv_cr_powf(xf, yf);
        y = _bhv_km_cr_pow(xd, yd);
    }
    var pn = f32_from(y);
    store64(w, rb);
    store64(w + st, y);
    store64(w + st + st, pn);
    var m = _bhv_f32_is_mid(y);
    return m;
}

# 1 if the result word v of function id fid is not a NaN in its format, else 0.
#must_use
fn crv_not_nan(fid, v): i64 {
    if (fid >= 20) {
        if ((v & 0x7FFFFFFF) > 0x7F800000) { return 0; }
        return 1;
    }
    if ((v & 0x7FFFFFFFFFFFFFFF) > 0x7FF0000000000000) { return 0; }
    return 1;
}

# Reads the job (its header first, for the size), runs every argument, writes the results.
fn main(): i64 {
    alloc_init();
    var hdr = alloc(24);
    if (file_read_all("job.bin", hdr, 24) != 24) { return 2; }
    var fid = load64(hdr);
    var mode = load64(hdr + 8);
    var n = load64(hdr + 16);
    var ar = crv_arity(fid);
    if (ar == 0 || mode < 0 || mode > 1 || (fid >= 20 && mode != 0) || n <= 0 || n > 50000000) { return 2; }
    var size = 8 * (3 + ar * n);
    var rsize = 24 * n + 24 + n;
    var buf = alloc(size + 8);
    var out = alloc(rsize + 8);
    if (buf == 0 || out == 0) { return 3; }
    if (file_read_all("job.bin", buf, size + 8) != size) { return 4; }
    var st = 8 * n;
    var flg = out + 24 * n + 24;
    var done = 0;
    var i = 0;
    while (i < n) {
        var at = buf + 24 + 8 * ar * i;
        var w = out + 8 * i;
        var ok = 0;
        if (fid >= 20) {
            ok = crv_f32(fid, load64(at), load64(at + 8 * (ar - 1)), w, st);
        } else {
            var x: f64 = load64(at);
            var y: f64 = 0.0;
            if (ar == 2) { y = load64(at + 8); }
            ok = crv_f64(fid, mode, x, y, w, st);
        }
        store8(flg + i, ok);
        if (fid == CRV_TAMPER_FID && done == 0 && i >= n / 2) {
            var tw = w + st * CRV_TAMPER_REG;
            var tv = load64(tw);
            var fine = crv_not_nan(fid, tv);
            if (fine == 1 && (CRV_TAMPER_REG != 1 || ok == 1)) {
                store64(tw, tv ^ 1);
                done = 1;
            }
        }
        i = i + 1;
    }
    var tr = out + 24 * n;
    store64(tr, @MAGIC@);
    store64(tr + 8, fid);
    store64(tr + 16, n);
    if (file_write_all("res.bin", out, rsize) != rsize) { return 5; }
    return 0;
}

var crv_status = main();
sys_exit_group(crv_status);
'''

TARGETS = {   # build flags, binary, runner, extra environment
    "elf": ([], "probe", [], {}),
    "aarch64": (["--aarch64"], "probe-aarch64", ["qemu-aarch64"], {}),
    "pe": (["--win"], "probe.exe", ["wine"], {"WINEDEBUG": "-all"}),
}


def build(root, work, targets, tamper):
    """Writes the driver and builds it for each target; exit 2 on a failed, warning or hung build."""
    src = work / "probe.cyr"
    fid, reg = tamper if tamper else (999, 0)
    src.write_text(PROBE.replace("@TAMPER_FID@", str(fid)).replace("@TAMPER_REG@", str(reg))
                   .replace("@MAGIC@", hex(MAGIC)), encoding="utf-8")
    for t in targets:
        flags, out, _, _ = TARGETS[t]
        if (work / out).exists():
            (work / out).unlink()
        try:
            r = subprocess.run(["cyrius", "build", *flags, str(src), str(work / out)], cwd=root,
                               capture_output=True, text=True, timeout=BUILD_TIMEOUT)
        except subprocess.TimeoutExpired:
            _die(f"driver build for {t} timed out after {BUILD_TIMEOUT} s")
        log = r.stdout + r.stderr
        (work / f"build-{t}.log").write_text(log, encoding="utf-8")
        bad = [ln for ln in log.splitlines() if any(w in ln.lower() for w in ("warn", "error", "refus"))]
        if r.returncode != 0 or bad or not (work / out).exists():
            print(log)
            print(f"cr_verify: driver build failed for {t} (exit {r.returncode}; {work / f'build-{t}.log'})")
            sys.exit(2)


def run_probe(work, target, fid, mode, args):
    """(region 0, region 1, region 2, flags) for the arguments (floats, or pairs for pow and powf): one word per
    argument in each region, one flag byte per argument."""
    _, out, runner, extra = TARGETS[target]
    n = len(args)
    enc = enc32 if fid >= 20 else enc64
    job = array.array("Q", (fid, mode, n))
    if isinstance(args[0], tuple):
        job.extend(enc(v) for a in args for v in a)
    else:
        job.extend(enc(a) for a in args)
    (work / "job.bin").write_bytes(job.tobytes())
    del job
    res = work / "res.bin"
    want = 24 * n + 24 + n
    env = dict(os.environ, **extra) if extra else None
    # The driver's output goes to a file, never a pipe: a cold `wine` starts wineserver and the prefix's services,
    # which inherit the driver's descriptors and outlive it, so a pipe would never reach EOF and the wait would hang
    # (sharira's, 2026-12-04). The timeout is the backstop for a runner that hangs itself. Neither the exit status nor
    # the log is trusted alone: the result file must be whole, with its trailer.
    log = work / "run.log"
    rc, why = None, ""
    for attempt in range(2):   # an emulator under load has been seen to exit 0 without its output, once
        if res.exists():
            res.unlink()
        with open(log, "wb") as h:
            try:
                rc = subprocess.run([*runner, str(work / out)], cwd=work, stdout=h, stderr=subprocess.STDOUT,
                                    env=env, timeout=RUN_TIMEOUT).returncode
            except subprocess.TimeoutExpired:
                rc = f"timed out after {RUN_TIMEOUT} s"
        size = res.stat().st_size if res.exists() else None
        why = f"exit {rc}, res.bin {size} bytes, want {want}"
        if rc == 0 and size == want:
            tr = array.array("Q")
            with open(res, "rb") as h:
                h.seek(24 * n)
                tr.frombytes(h.read(24))
            if tuple(tr) == (MAGIC, fid, n):
                break
            why += f", trailer {tuple(hex(v) for v in tr)}"
        if attempt == 0:
            print(f"  (retrying on {target}: {why})")
    else:
        print(log.read_bytes().decode(errors="replace")[-4000:])
        print(f"cr_verify: driver failed on {target} ({why})")
        sys.exit(2)
    log.unlink()
    data = res.read_bytes()
    res.unlink()
    (work / "job.bin").unlink()
    words = array.array("Q")
    words.frombytes(data[:24 * n])
    return words[:n], words[n:2 * n], words[2 * n:], data[24 * n + 24:]


def _last_true(pred, lo, hi):
    """The last bit pattern in [lo, hi] (pred true at lo, false at hi) where pred holds: a binary search."""
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if pred(mid):
            lo = mid
        else:
            hi = mid
    return lo


def limits():
    """exp's overflow threshold (the largest x with a finite result) and underflow threshold (the most negative x with a
    nonzero result) in binary64 and binary32, and binary32's normal-result end (the most negative x with
    e^x ≥ 2^-126), from MPFR. Bit patterns increase with |x| on either side."""
    ovf = _last_true(lambda b: mpfr_ref.exp(fb(b)) < INF, bits(700.0), bits(720.0))
    unf = _last_true(lambda b: mpfr_ref.exp(fb(b)) > 0.0, bits(-740.0), bits(-750.0))
    ovf32 = _last_true(lambda b: mpfr_ref.expf(fb32(b)) < INF, f32_bits(80.0), f32_bits(100.0))
    unf32 = _last_true(lambda b: mpfr_ref.expf(fb32(b)) > 0.0, f32_bits(-100.0), f32_bits(-110.0))
    sub32 = _last_true(lambda b: mpfr_ref.expf(fb32(b)) >= F32_MIN, f32_bits(-80.0), f32_bits(-90.0))
    return {"EXP_OVF": fb(ovf), "EXP_UNF": fb(unf), "EXPF_OVF": fb32(ovf32), "EXPF_UNF": fb32(unf32),
            "EXPF_SUB": fb32(sub32)}


def same(a, b):
    """Bit-identical, or both NaN (the results compared against MPFR, whose NaN has no sign), a signaling NaN included:
    snan64 and snan32 count those apart."""
    if a == b:
        return True
    return math.isnan(fb(a)) and math.isnan(fb(b))


def same32(a, b):
    """The binary32 result word a (its high half must be 0) is b, or both are NaN."""
    if a == b:
        return True
    return a >> 32 == 0 and (a & 0x7FFFFFFF) > 0x7F800000 and (b & 0x7FFFFFFF) > 0x7F800000


def is_nan64(b):
    """True if the binary64 bits b are a NaN."""
    return b & 0x7FFFFFFFFFFFFFFF > 0x7FF0000000000000


def snan64(b):
    """True if the binary64 bits b are a signaling NaN (exponent all ones, quiet bit 51 clear, payload non-zero)."""
    return (b >> 51) & 0xFFF == 0xFFE and b & 0x7FFFFFFFFFFFF != 0


def snan32(b):
    """True if the result word b holds a binary32 signaling NaN (high half 0, quiet bit 22 clear, payload non-zero)."""
    return b >> 32 == 0 and (b >> 22) & 0x1FF == 0x1FE and b & 0x3FFFFF != 0


def snan_report(name, by_target, examples):
    """One line for the signaling-NaN results of a function's vendored regions, which modules never call directly:
    kimiya's `_bhv_km_cr_*`, its `_fast` and `_acc` paths, and the binary64 under a binary32 function. They are not
    gated: kimiya's code returns a signaling NaN argument as it is, which Rust's NaN rules allow and IEEE 754-2019 §6.2
    does not; the names the modules call are gated where they are checked. by_target is {target: [(label, count)]};
    up to three examples from the first target. Returns the first target's total."""
    first = next(iter(by_target.values()))
    if not any(c for counts in by_target.values() for _, c in counts):
        return 0

    def text(counts):
        return ", ".join(f"{label} {c}" for label, c in counts if c)
    if all(v == first for v in by_target.values()):
        where = f"on every target ({', '.join(by_target)}): {text(first)}"
    else:
        where = "; ".join(f"{t}: {text(v) or 'none'}" for t, v in by_target.items())
    print(f"      {name}: the vendored code's signaling-NaN results (IEEE 754 wants a quiet NaN; not gated) {where}; "
          + "e.g. " + "; ".join(examples[:3]))
    return sum(c for _, c in first)


def ref_of(ref, a):
    return ref(*a) if isinstance(a, tuple) else ref(a)


def wants(ref, args, w32, snan_rule=False):
    """The reference bits, one word per argument; with snan_rule, a NaN wherever an operand is a signaling NaN (IEEE
    754-2019 §6.2, which MPFR, having no sNaN, does not apply)."""
    if w32:
        q = f32_bits(NAN)
        return array.array("Q", (q if snan_rule and has_snan(a) else f32_bits(ref_of(ref, a)) for a in args))
    q = bits(NAN)
    return array.array("Q", (q if snan_rule and has_snan(a) else bits(ref_of(ref, a)) for a in args))


def call(name, a, w32=False):
    """`name(x)` or `name(x, y)`, the arguments as Python reads them back (and their binary32 bits)."""
    show = (lambda v: f"{v!r} [{enc32(v):08x}]") if w32 else repr
    return f"{name}({', '.join(show(v) for v in a)})" if isinstance(a, tuple) else f"{name}({show(a)})"


def xdiffs(t, t0, regions, w32args):
    """(differences, NaN-payload differences) between target t's regions and the first target t0's, each region a
    (label, this target's words, t0's words, binary32 words?, arguments) and the flags a region of its own. A pair of
    NaNs whose bits differ is the second kind (an arithmetic NaN's bits are unspecified), anything else the first; up
    to 5 of each kind are printed with their arguments."""
    d = nd = 0
    for label, mine, base, w32, args in regions:
        for j in range(len(mine)):
            x, y = mine[j], base[j]
            if x == y:
                continue
            nan = label != "flags" and ((same32(x, y) and same32(y, x)) if w32 else same(x, y))
            if nan:
                nd += 1
            else:
                d += 1
            if (nd if nan else d) <= 5:
                w = 8 if w32 else 16
                kind = "NaN PAYLOAD DIFFERS (not gated)" if nan else "TARGETS DIFFER"
                print(f"  {kind} {call(label, args[j], w32args)} on {t}: {x:0{w}x}, on {t0} {y:0{w}x}")
    return d, nd


_LM = []   # libm_model.py, once: [(module or None, why not)]


def libm_model():
    """(scripts/oracle/libm_model.py, None) once it loads, the one binding of glibc's libm the tooling has, or (None,
    why not). Any failure to load, an exception or a sys.exit while the file runs, is a notice here, never a failure:
    the glibc column is not gated."""
    if not _LM:
        try:
            lm = _load("libm_model")
            if lm.GLIBC is None:
                raise RuntimeError("the host's C library is not glibc")
            lost = [g for _, _, _, _, _, g, _ in FUNCS if g not in lm.FUNCS]
            if lost or not callable(getattr(lm, "call_bits", None)):
                raise RuntimeError(f"no call_bits for {', '.join(lost) or 'any function'}")
            _LM.append((lm, None))
        except (Exception, SystemExit) as exc:   # noqa: BLE001 (a broken file, or one that exits while it loads)
            _LM.append((None, f"{type(exc).__name__}: {exc}"))   # the column is reported, never gated
    return _LM[0]


def special_checks(work, target, funcs, spec):
    """Each function's special values, published hard cases and (binary64) round-to-nearest worst cases: the port's
    result (the f64 tier's name for binary64, the crf32 bits for binary32), MPFR (with the sNaN rule) and glibc
    (libm_model.call_bits on the exact argument bits, a signaling NaN included, its result's bits as glibc returned
    them). True if the port differs from MPFR anywhere (glibc is reported, not gated)."""
    lm, why = libm_model()
    if lm is None:
        print(f"cr_verify: the glibc column is left out (scripts/oracle/libm_model.py: {why})")
    failed = False
    for f in funcs:
        fid, name, _, wrap, ref, gname, _ = f
        sp = spec[name]
        w32 = fid >= 20
        eq = same32 if w32 else same
        sn = snan32 if w32 else snan64
        enc = enc32 if w32 else enc64
        r0, _, r2, _ = run_probe(work, target, fid, 0, sp)
        ours = r0 if w32 else r2
        m = wants(ref, sp, w32, True)
        n_om = n_og = n_mg = n_sq = n_na = n_nb = n_ia = n_ib = 0
        for i, a in enumerate(sp):
            n_om += not eq(ours[i], m[i])
            if lm is None:
                continue
            ops = a if isinstance(a, tuple) else (a,)
            g = lm.call_bits(gname, *(enc(v) for v in ops))
            if any(math.isnan(v) for v in ops):     # a NaN argument: are the result's bits glibc's?
                n_na += 1
                if ours[i] != g:
                    n_nb += 1
                    if n_nb <= 3:
                        w = 8 if w32 else 16
                        print(f"  special: NaN bits differ from glibc's at {call(gname, a, w32)}: ours "
                              f"{ours[i]:0{w}x}, glibc {g:0{w}x} (not gated)")
            elif (same32(m[i], 0x7FC00000) if w32 else is_nan64(m[i])):   # invalid: a NaN from no NaN
                n_ia += 1
                if ours[i] != g:
                    n_ib += 1
                    if n_ib <= 3:
                        w = 8 if w32 else 16
                        print(f"  special: an invalid operation's NaN differs from glibc's at {call(gname, a, w32)}: "
                              f"ours {ours[i]:0{w}x}, glibc {g:0{w}x} (not gated)")
            if not eq(m[i], g):
                n_mg += 1
                if n_mg <= 5:
                    w = 8 if w32 else 16
                    print(f"  special: MPFR and glibc differ at {call(gname, a, w32)}: MPFR {m[i]:0{w}x}, "
                          f"glibc {g:0{w}x}, ours {ours[i]:0{w}x}")
            n_og += not eq(ours[i], g)
            n_sq += sn(ours[i]) and eq(g, ours[i]) and not sn(g)     # eq: g is a NaN too
        line = f"{name} special values and hard cases ({wrap or f[2]}): {len(sp)}; ours vs MPFR {n_om} differ"
        if lm is not None:
            line += (f", ours vs glibc {n_og}, MPFR vs glibc {n_mg} (glibc {lm.GLIBC}, not gated); ours a signaling "
                     f"NaN where glibc's is quiet: {n_sq}; NaN arguments with glibc's result bits: {n_na - n_nb} "
                     f"of {n_na}; invalid operations (a NaN from non-NaN arguments) with glibc's result bits: "
                     f"{n_ia - n_ib} of {n_ia}")
        print(line)
        failed |= bool(n_om)
    return failed


def check64(work, targets, f, xs, acc, spans, t0):
    """One binary64 function on every target. (failed, summary)."""
    fid, name, full, wrap, ref, _, _ = f
    want = wants(ref, xs, False)
    want_w = wants(ref, xs, False, True) if fid == 5 else want
    want_acc = wants(ref, acc, False)
    nanw = [j for j in range(len(xs)) if is_nan64(want[j]) or is_nan64(want_w[j])]   # where a NaN result is right
    nana = [j for j in range(len(acc)) if is_nan64(want_acc[j])]
    rn = next(((a, b) for tag, a, b in spans if tag == RN_SECTION), None)
    rn_bad, rn_short, rn_far = [], False, None
    if rn is not None:   # every listed round-to-nearest worst case must be one, and there must be RN_MIN of them
        ds = [mid_dist(MPFR_NAME[name], xs[j] if isinstance(xs[j], tuple) else (xs[j],)) for j in range(*rn)]
        rn_bad = [j for j, d in zip(range(*rn), ds) if d is None or d > RN_TOL]
        rn_far = max((d for d in ds if d is not None), default=None)
        rn_short = rn[1] - rn[0] < RN_MIN
        for j in rn_bad[:5]:
            d = ds[j - rn[0]]
            print(f"  NOT A ROUND-TO-NEAREST WORST CASE {call(full, xs[j])}: "
                  + ("no finite result of magnitude 2^-968 or more" if d is None else
                     f"{d:.3g} ulp from a binary64 midpoint, past 2^-40"))
        if rn_short:
            print(f"  TOO FEW ROUND-TO-NEAREST WORST CASES: {rn[1] - rn[0]}, want {RN_MIN}")
    t_ref = time.time() - t0
    failed = bool(rn_bad) or rn_short
    first = None
    summary = {"name": name, "args": len(xs), "acc": len(acc), "targets": [], "bad": len(rn_bad) + rn_short}
    sn_by_t, sn_eg = {}, []
    for t in targets:
        t1 = time.time()
        g0, g1, g2, flags = run_probe(work, t, fid, 0, xs)
        a0, _, _, _ = run_probe(work, t, fid, 1, acc)
        t_run = time.time() - t1
        n = len(xs)
        bad = [j for j in range(n) if g0[j] != want[j] and not same(g0[j], want[j])]
        bad_w = [j for j in range(n) if g2[j] != want_w[j] and not same(g2[j], want_w[j])]
        bad_acc = [j for j in range(len(acc)) if a0[j] != want_acc[j] and not same(a0[j], want_acc[j])]
        bad_fast = [j for j in range(n) if flags[j] == 1 and g1[j] != g0[j]]
        for j in bad[:5]:
            print(f"  MISMATCH {call(full, xs[j])} on {t}: got {g0[j]:016x}, want {want[j]:016x}")
        for j in bad_w[:5]:
            print(f"  MISMATCH {call(wrap, xs[j])} on {t}: got {g2[j]:016x}, want {want_w[j]:016x}")
        for j in bad_acc[:5]:
            print(f"  MISMATCH {call(full + '_acc', acc[j])} on {t}: got {a0[j]:016x}, want {want_acc[j]:016x}")
        for j in bad_fast[:5]:
            print(f"  FAST/FULL DIFFER {call(full + '_fast', xs[j])} on {t}: {g1[j]:016x} vs {g0[j]:016x}")
        sq_w = [j for j in nanw if snan64(g2[j])]   # gated: the f64 tier's name returns a quiet NaN
        for j in sq_w[:5]:
            print(f"  SIGNALING NaN {call(wrap, xs[j])} on {t}: {g2[j]:016x}, want a quiet NaN")
        slow = n - sum(flags)
        sn_by_t[t] = [(full, sum(1 for j in nanw if snan64(g0[j]))),
                      (full + "_fast", sum(1 for j in nanw if flags[j] == 1 and snan64(g1[j]))),
                      (full + "_acc", sum(1 for j in nana if snan64(a0[j])))]
        if first is None:
            sn_eg = [f"{call(full, xs[j])} = {g0[j]:016x}" for j in nanw if snan64(g0[j])]
            first = (g0, g1, g2, a0, flags)
            xd = nd = 0
        else:
            xd, nd = xdiffs(t, targets[0], [(full, g0, first[0], False, xs), (full + "_fast", g1, first[1], False, xs),
                                            (wrap, g2, first[2], False, xs), (full + "_acc", a0, first[3], False, acc),
                                            ("flags", flags, first[4], False, xs)], False)
        print(f"{name:5} {t:8} {n:9,} args: {len(bad)} mismatches; {wrap}: {len(bad_w)} mismatches, "
              f"{len(sq_w)} signaling NaNs; accurate path forced on {len(acc):,}: {len(bad_acc)} mismatches; fast "
              f"path: {len(bad_fast)} differ, fell back {slow:,} ({slow / n:.2e}); bits or flags differing from "
              f"{targets[0]}: {xd}" + (f" (and {nd} NaN payloads, not gated)" if nd else "") + f" [{t_run:.0f} s]")
        failed |= bool(bad or bad_w or sq_w or bad_acc or bad_fast or xd)
        summary["targets"].append(t)
        summary["bad"] += len(bad) + len(bad_w) + len(sq_w) + len(bad_acc) + len(bad_fast) + xd
        summary["nan"] = summary.get("nan", 0) + nd
        if t == targets[0]:
            summary["slow"] = slow
            rates = [f"{tag} {(b - a) - sum(flags[a:b])}/{b - a}" for tag, a, b in spans]
            print("      fallbacks by section: " + "; ".join(rates))
            if rn is not None:
                nrn = rn[1] - rn[0]
                summary["rn"] = (nrn - len(rn_bad), nrn, nrn - sum(flags[rn[0]:rn[1]]))
                print(f"      round-to-nearest worst cases: {nrn - len(rn_bad)} of {nrn} within 2^-40 ulp of a "
                      f"binary64 midpoint" + (f" (the farthest {rn_far:.3g} ulp)" if rn_far is not None else "")
                      + f"; the fast path's test failed on {summary['rn'][2]} of them")
    summary["snan"] = snan_report(name, sn_by_t, sn_eg)
    print(f"      [{name}: {time.time() - t0:.0f} s, of which arguments and MPFR {t_ref:.0f} s]")
    return failed, summary


def plain32(b):
    """The binary32 bits of the binary64 bits b rounded to nearest even (a NaN: the quiet NaN)."""
    return f32_bits(NAN) if math.isnan(fb(b)) else f32_bits(f32(fb(b)))


def check32(work, targets, f, xs, spans, t0, p2):
    """One binary32 function on every target: its bits against MPFR at 24 bits, the binary64 result it narrows
    against MPFR at 53, the driver's midpoint flags against f32_mid's, the target's plain narrowing against round to
    nearest even, and the P2 rows against midpoints32.tsv. (failed, summary)."""
    fid, name, full, _, ref, _, _ = f
    want = wants(ref, xs, True, True)
    want64 = wants(REF64[fid], xs, False)
    pm = bytes(f32_mid(want64[i]) for i in range(len(xs)))
    nanw = [j for j in range(len(xs)) if is_nan64(want64[j]) or (want[j] & 0x7FFFFFFF) > 0x7F800000]
    t_ref = time.time() - t0
    failed = False
    first = None
    p2span = next(((a, b) for tag, a, b in spans if tag == P2_SECTION), None)
    p2rows = p2.get({"logf": "ln", "powf": "powf"}.get(name), [])
    summary = {"name": name, "args": len(xs), "targets": [], "bad": 0}
    sn_by_t, sn_eg = {}, []
    for t in targets:
        t1 = time.time()
        g0, g1, g2, flags = run_probe(work, t, fid, 0, xs)
        t_run = time.time() - t1
        sq = [j for j in nanw if snan32(g0[j])]     # gated: the binary32 function returns a quiet NaN
        sn_by_t[t] = [("binary64 " + REF_NAME64[fid], sum(1 for j in nanw if snan64(g1[j])))]
        if not sn_eg:
            sn_eg = [f"binary64 under {call(full, xs[j], True)} = {g1[j]:016x}" for j in nanw if snan64(g1[j])]
        n = len(xs)
        bad = [j for j in range(n) if g0[j] != want[j] and not same32(g0[j], want[j])]
        bad64 = [j for j in range(n) if g1[j] != want64[j] and not same(g1[j], want64[j])]
        bad_mid = [j for j in range(n) if flags[j] != pm[j]]
        bad_nar = [j for j in range(n) if not same32(g2[j], plain32(g1[j]))]
        for j in bad[:5]:
            print(f"  MISMATCH {call(full, xs[j], True)} on {t}: got {g0[j]:08x}, want {want[j]:08x} "
                  f"(binary64 {g1[j]:016x})")
        for j in bad64[:5]:
            print(f"  MISMATCH (binary64 under {full}) at {call(full, xs[j], True)} on {t}: got {g1[j]:016x}, "
                  f"want {want64[j]:016x}")
        for j in bad_mid[:5]:
            print(f"  MIDPOINT TEST DIFFERS {call(full, xs[j], True)} on {t}: driver {flags[j]}, script {pm[j]}")
        for j in bad_nar[:5]:
            print(f"  NARROWING DIFFERS f32_from({g1[j]:016x}) on {t}: got {g2[j]:08x}, want {plain32(g1[j]):08x}")
        for j in sq[:5]:
            print(f"  SIGNALING NaN {call(full, xs[j], True)} on {t}: {g0[j]:08x}, want a quiet NaN")
        mids = [j for j in range(n) if flags[j]]
        wrong = sum(1 for j in mids if g2[j] != g0[j])
        bad_p2 = []
        if p2span:
            for k, (arg, y64, r32, right) in enumerate(p2rows):
                j = p2span[0] + k
                if flags[j] != 1 or g1[j] != y64 or g0[j] != r32 or (g2[j] == g0[j]) != right:
                    bad_p2.append(j)
                    print(f"  P2 ROW DIFFERS {call(full, arg, True)} on {t}: flag {flags[j]}, binary64 {g1[j]:016x} "
                          f"(file {y64:016x}), result {g0[j]:08x} (file {r32:08x}), plain narrowing "
                          f"{'right' if g2[j] == g0[j] else 'wrong'} (file {'right' if right else 'wrong'})")
        if first is None:
            first = (g0, g1, g2, flags)
            xd = nd = 0
        else:
            regions = [(full, g0, first[0], True, xs), ("binary64", g1, first[1], False, xs),
                       ("f32_from", g2, first[2], True, xs), ("flags", flags, first[3], False, xs)]
            xd, nd = xdiffs(t, targets[0], regions, True)
        p2txt = ""
        if p2span:
            nw = sum(1 for r in p2rows if not r[3])
            p2txt = f"; P2 rows {len(p2rows) - len(bad_p2)} of {len(p2rows)} as the file says (plain narrowing " \
                    f"wrong on {nw})"
        print(f"{name:5} {t:8} {n:9,} args: {len(bad)} mismatches, {len(sq)} signaling NaNs; binary64 results "
              f"narrowed: {len(bad64)} mismatches; plain narrowing: {len(bad_nar)} disagreements; binary32 midpoints "
              f"(tie-break) {len(mids)}, plain narrowing wrong on {wrong}; midpoint-test disagreements "
              f"{len(bad_mid)}{p2txt}; bits or flags differing from {targets[0]}: {xd}"
              + (f" (and {nd} NaN payloads, not gated)" if nd else "") + f" [{t_run:.0f} s]")
        failed |= bool(bad or sq or bad64 or bad_mid or bad_nar or bad_p2 or xd)
        summary["targets"].append(t)
        summary["bad"] += len(bad) + len(sq) + len(bad64) + len(bad_mid) + len(bad_nar) + len(bad_p2) + xd
        summary["nan"] = summary.get("nan", 0) + nd
        if t == targets[0]:
            summary["mids"], summary["wrong"] = len(mids), wrong
            hits = [f"{tag} {sum(flags[a:b])}" for tag, a, b in spans if any(flags[a:b])]
            near = [f"{b - a:,}" for tag, a, b in spans if tag.startswith(NEAR_MID)]
            print("      " + (f"screened near-midpoint arguments: {' + '.join(near)}; " if near else "")
                  + "midpoints by section: " + ("; ".join(hits) if hits else "none"))
    summary["snan"] = snan_report(name, sn_by_t, sn_eg)
    print(f"      [{name}: {time.time() - t0:.0f} s, of which arguments and MPFR {t_ref:.0f} s]")
    return failed, summary


def self_checks(p2):
    """f32_mid against _mid_exact on constructed midpoints, their neighbours, every P2 row's binary64 and random bits;
    the NaN carriers' bits; the constants; RN_WORST's shape; and the generators' _exp2 (over [-1075, 1023]: its
    subnormal results included), _p10 and _ln against MPFR. Raises AssertionError on a failure, which main reports as
    a failed self-check (exit 1)."""
    rng = random.Random(8400)
    vals = [y for _, y, _, _ in p2["ln"] + p2["powf"]]
    for _ in range(3750):                          # midpoints of every binade, normal and subnormal, and neighbours
        e = rng.randint(-150, 127)                 # y = k·2^(e−24), k odd in [2^24, 2^25); below 2^-126, k·2^-150
        k = (1 << 24) | (2 * rng.randrange(0, 1 << 23) + 1) if e >= -126 else \
            (1 << (e + 150)) | (2 * rng.randrange(0, 1 << max(e + 149, 0)) + 1) if e > -150 else 1
        y = Fraction(k) * Fraction(2) ** (e - 24 if e >= -126 else -150)
        b = bits(rng.choice((1.0, -1.0)) * float(y))
        assert _mid_exact(b) == 1, f"constructed midpoint {b:016x}"
        vals += [b, b + 1, b - 1, b ^ (1 << rng.randrange(0, 52))]
    vals += [rng.getrandbits(64) for _ in range(5000)]
    vals += [bits(v) for v in (2.0 ** 128, 2.0 ** 128 - 2.0 ** 103, 2.0 ** -150, 3 * 2.0 ** -151, 2.0 ** -151, 1.0)]
    vals += [0x7FF0000000000000, 0x7FF8000000000000, 0, 1, 0x000FFFFFFFFFFFFF]
    for b in vals:
        assert f32_mid(b) == _mid_exact(b), f"f32_mid({b:016x}) = {f32_mid(b)}, exact {_mid_exact(b)}"
    assert all(f32_mid(y) == 1 for _, y, _, _ in p2["ln"] + p2["powf"])
    assert len(vals) >= 20_000, len(vals)
    for v in NANS64:
        assert math.isnan(v) and enc64(v) == v.raw
    for v in NANS32:
        assert math.isnan(v) and enc32(v) == v.raw
    assert [v.snan() for v in NANS64] == [True, True, True, False, False]
    assert [v.snan() for v in NANS32] == [True, True, True, False, False]
    assert f32_bits(POW_E16) == 0x3E23D70A and f32_bits(POW_E13) == 0x3EAAAAAB
    assert bits(TAU) == 0x401921FB54442D18 and bits(LN_2) == 0x3FE62E42FEFA39EF and LN2 == LN_2
    with localcontext() as ctx:                     # RN(log2 10) from 60-digit logarithms, rounded once more
        ctx.prec = 60
        assert LOG2_10 == float(Decimal(10).ln() / Decimal(2).ln())
    for name in MPFR_NAME:
        a = rn_args(name)
        assert len(a) >= RN_MIN and len(set(a)) == len(a), name
        assert all(isinstance(v, tuple) == (name == "pow") for v in a), name

    def close(a, b, tol):
        return abs(a - b) <= tol * abs(b)

    for _ in range(400):                            # the generators' powers and logarithms, within 2^-48 (2^-40)
        t = rng.uniform(-1022.0, 1023.0)
        assert close(_exp2(t), M.pow(2.0, t), 2.0 ** -48), t
        t = rng.uniform(-60.0, 0.0)
        assert close(_exp2(t), M.pow(2.0, t), 2.0 ** -48), t
        u = rng.uniform(-307.0, 12.0)
        assert close(_p10(u), M.pow(10.0, u), 2.0 ** -40), u
        x = binade_uniform(rng, 1, -1022, 1023, signs=(1,))[0]
        assert close(_ln(x), M.log(x), 2.0 ** -48), x
        x = 1.0 + rng.uniform(-2.0 ** -6, 2.0 ** -6)
        assert close(_ln(x), M.log(x), 2.0 ** -48), x
    sub = [rng.uniform(-1075.0, -1022.0) for _ in range(400)] + [-1022.0, -1022.5, -1023.0, -1074.0, -1074.5, -1075.0]
    for t in sub:                                   # into the subnormal range: within 2^-48, or one subnormal ulp
        a, b = _exp2(t), M.pow(2.0, t)
        assert abs(a - b) <= max(2.0 ** -48 * b, 2.0 ** -1074), (t, a, b)
    assert _exp2(0.0) == 1.0 and _ln(1.0) == 0.0 and _pow10(-1) == 0.1 and _pow10(22) == 1e22
    assert _exp2(-1074.0) == 2.0 ** -1074 and _exp2(-1075.0) == 0.0     # 2^-1075 is a tie: to even, 0
    return len(vals)


USAGE = __doc__.split("\n\n")[1]


def main():
    sys.stdout.reconfigure(line_buffering=True)   # a background run's log shows each line as it comes
    if not __debug__:
        _die("the self-checks are assert statements: run without -O")
    argv = sys.argv[1:]
    opts = {"--only": None, "--targets": None, "--work": None, "--tamper": None}
    quick = False
    i = 0
    while i < len(argv):
        a = argv[i]
        if a in ("-h", "--help"):
            print(USAGE)
            sys.exit(0)
        if a == "--quick":
            quick = True
        elif a in opts and i + 1 < len(argv):
            opts[a] = argv[i + 1]
            i += 1
        else:
            print(USAGE)
            print(f"cr_verify: unknown or incomplete argument {a!r}")
            sys.exit(2)
        i += 1
    root = Path(__file__).resolve().parents[2]
    if opts["--work"] == "":
        print(USAGE)
        print("cr_verify: --work takes a directory, not an empty name")
        sys.exit(2)
    work = Path(opts["--work"]).resolve() if opts["--work"] is not None else root / "build/cr-verify"
    targets = opts["--targets"].split(",") if opts["--targets"] else ["elf", "aarch64", "pe"]
    names = [f[1] for f in FUNCS]
    only = opts["--only"].split(",") if opts["--only"] else names
    tamper = opts["--tamper"]
    if any(t not in TARGETS for t in targets) or len(set(targets)) != len(targets) or \
            any(o not in names for o in only) or (tamper is not None and tamper not in TAMPER):
        print(f"cr_verify: targets are {', '.join(TARGETS)}; functions are {', '.join(names)}; --tamper takes "
              f"{', '.join(TAMPER)}")
        sys.exit(2)
    funcs = [f for f in FUNCS if f[1] in only]
    if tamper is not None and not any(f[0] == TAMPER[tamper][0] for f in funcs):
        print(f"cr_verify: --tamper {tamper}: its function is not among --only's")
        sys.exit(2)
    if sys.byteorder != "little":
        print("cr_verify: the job and result files are read as little-endian words")
        sys.exit(2)
    for t in targets:
        tool = (TARGETS[t][2] or ["cyrius"])[0]
        for need in {"cyrius", tool}:
            if shutil.which(need) is None:
                print(f"cr_verify: target {t} cannot run on this host: {need} is not installed")
                sys.exit(2)
    t_start = time.time()
    if work.exists() and not work.is_dir():
        _die(f"--work {work} is not a directory")
    try:
        work.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        _die(f"cannot make the work directory {work} ({exc})")
    p2, p2counts = p2_rows(root)                    # the inputs first: a missing one exits 2 before any build
    golden = {f[1]: golden_args(root, f[6], ARITY.get(f[0], 1), f[0] >= 20) for f in funcs}
    try:
        nself = self_checks(p2)
    except AssertionError as exc:
        at = traceback.extract_tb(exc.__traceback__)[-1]
        print(f"cr_verify: self-check failed at cr_verify.py:{at.lineno} ({at.line})"
              + (f": {exc}" if str(exc) else ""))
        sys.exit(1)
    lim = limits()
    build(root, work, targets, TAMPER[tamper] if tamper else None)
    mode = "quick (1/%d of each sampled section)" % QUICK_DIV if quick else "full"
    print(f"cr_verify: {mode}; MPFR {mpfr_ref.VERSION}; targets {', '.join(targets)}; driver in {work}"
          + (f"; TAMPERED: {tamper}'s word has its last bit flipped at one argument per run" if tamper else ""))
    print(f"cr_verify: self-checks pass (f32_mid on {nself:,} values; P2 rows: ln {len(p2['ln'])}, "
          f"powf {len(p2['powf'])}); exp thresholds {lim['EXP_OVF']!r}, {lim['EXP_UNF']!r}; expf "
          f"{lim['EXPF_OVF']!r}, {lim['EXPF_UNF']!r}, normal end {lim['EXPF_SUB']!r}")

    failed = False
    spec = {}
    summaries = []
    for f in funcs:
        t0 = time.time()
        xs, acc, spans = gen_args(f, lim, quick, p2, golden.pop(f[1]))
        spec[f[1]] = [x for tag, a, b in spans if tag in ("special+hard", RN_SECTION) for x in xs[a:b]]
        if f[0] >= 20:
            bad, s = check32(work, targets, f, xs, spans, t0, p2)
        else:
            bad, s = check64(work, targets, f, xs, acc, spans, t0)
        failed |= bad
        summaries.append(s)
        del xs, acc

    failed |= special_checks(work, targets[0], funcs, spec)
    import resource
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024
    print(f"cr_verify: summary ({mode}; on {', '.join(targets)}):")
    for s in summaries:
        if "acc" in s:
            rn = s.get("rn", (0, 0, 0))
            print(f"  {s['name']:5} {s['args']:9,} args, accurate path forced on {s['acc']:,}, fast path fell back on "
                  f"{s.get('slow', 0):,} ({rn[2]} of the {rn[1]} round-to-nearest worst cases, {rn[0]} of them within "
                  f"2^-40 ulp of a midpoint): {s['bad']} failures")
        else:
            print(f"  {s['name']:5} {s['args']:9,} args, {s.get('mids', 0)} binary32 midpoints tie-broken (plain "
                  f"narrowing wrong on {s.get('wrong', 0)}): {s['bad']} failures")
    print(f"cr_verify: {time.time() - t_start:.0f} s; this script's peak memory {peak} MB")
    nan = sum(s.get("nan", 0) for s in summaries)
    snan = sum(s.get("snan", 0) for s in summaries)
    notes = ([f"{nan} NaN payloads differ across targets"] if nan else []) + \
        ([f"{snan} signaling-NaN results of the vendored code, counted per result region (on {targets[0]})"]
         if snan else [])
    print("cr_verify: " + ("FAILED" if failed else "all results correctly rounded (and a quiet NaN where gated), "
                           "identical on every target")
          + ("; not gated: " + " and ".join(notes) if notes else ""))
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
