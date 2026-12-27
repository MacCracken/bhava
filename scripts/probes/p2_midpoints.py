"""Probe P2's reference (port plan §5 step 9): the lines scripts/probes/p2_midpoints.cyr's default build must print.

    python3 -I -B scripts/probes/p2_midpoints.py      # the lines on stdout; exit 1, with the reason on stderr, when a
                                                      # check below fails (scripts/oracle/midpoints32.tsv's among them)

It never reads the probe's output. It prints, tab-separated, in the probe's order:
- `ismid <binary64 bits> <0|1>` for each of IS_MID_CASES (below): whether the binary64 is exactly a binary32
  midpoint, decided from the definition (`is_mid`), for the probe's `_bhv_f32_is_mid` at the same values;
- `domain <key> <first>,<last>[;<first>,<last>] <arguments>` for each full scan: its ranges of binary32 bits (RANGES)
  and its number of arguments (DOMAIN), which the probe's full scans walk;
- for every binary32 argument of the probe's windows (WINDOWS below: the same list as the probe's `_bhv_p2_windows`,
  written out again here; NaN and ±inf skipped, as the probe does), MPFR's correctly rounded binary64 result
  (scripts/oracle/mpfr_ref.py: exp, log, or pow at powf's exponent), and, where `is_mid` flags it, the probe's row in
  midpoints32.tsv's form: the function, the argument (powf: base,exponent), the binary64 bits, MPFR's correctly
  rounded binary32 bits, and `right` or `wrong` for plain narrowing (the binary64 rounded to binary32, ties to even,
  by struct's `f`). After each window, the window's count line, `count <key>[<first>,<last>] <midpoints> <arguments>
  <hash>`, the hash of MPFR's binary64 results there, one 64-bit word an argument in the order walked, as the probe
  hashes the library's (`fold`).

It also requires, and exits 1 without printing if any of it fails:
- powf's exponents are bhava's: binary32 0.16 (0x3E23D70A) and 1/3 (0x3EAAAAAB);
- `is_mid` gives the hand-derived answer on each of IS_MID_CASES;
- RANGES holds DOMAIN's number of arguments once the NaN and ±inf patterns are skipped, and midpoints32.tsv's count
  lines agree with its rows and with DOMAIN;
- every row of midpoints32.tsv lies in a window, and each window's midpoints are exactly the file's rows there,
  column for column. A window with no row is one where the full scans found none;
- the files the probe's `run` facts compare with (scripts/probes/p2_midpoints.compile) hold what MPFR and `is_mid`
  give: p2_midpoints.head-<scan>.expected, a -D P2_HEAD full scan's output (the first HEAD bit patterns of each of
  the scan's ranges, all arguments: its rows there, which must be midpoints32.tsv's, its `walked` line, the first and
  last argument this walk takes in each range and the arguments walked, and its count line with the hash of MPFR's
  results at those arguments, across the ranges);
  p2_midpoints.head-several.expected, the same for the build naming two scans, which must be SEVERAL's; and
  p2_midpoints.hexsub.expected, the -D P2_HEX_SUB build's two ismid lines.
Python standard library plus mpfr_ref (MPFR through ctypes). Nothing here runs Rust (ADR 008).
"""
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "oracle"))
import mpfr_ref as M  # noqa: E402  (after the path: -I leaves scripts/oracle off sys.path)

LIST = ROOT / "scripts" / "oracle" / "midpoints32.tsv"
PROBES = ROOT / "scripts" / "probes"
HALF = 2048
HEAD = 4096
EXP016 = 0x3E23D70A
EXP13 = 0x3EAAAAAB

# FNV-1a's 64-bit offset basis and prime: the probe's BHV_P2_FNV_BASIS and BHV_P2_FNV_PRIME.
FNV_BASIS = 0xCBF29CE484222325
FNV_PRIME = 0x100000001B3


def around(c):
    """The window of 4,096 arguments centred on the binary32 bits c: c − 2048 … c + 2047."""
    return (c - HALF, c + HALF - 1)


# Each scan's windows, in the probe's order: (first, last) binary32 bits, inclusive. Around each of midpoints32.tsv's
# 18 arguments, and where the full scans found none: the domain's edges (+0 or the smallest subnormal, the largest
# finite, exp's most negative finite; the last two windows run on through 4,096 inf and NaN patterns, which a scan
# skips), x = 1.0, and exp's thresholds (results crossing 2^128, 2^-126 and 2^-150).
WINDOWS = [
    ("exp", [(0x00000000, 0x00000FFF), around(0x3F800000), around(0x42B17218), (0x7F7FF000, 0x7F800FFF),
             around(0xC2AEAC50), around(0xC2CFF1B4), (0xFF7FF000, 0xFF800FFF)]),
    ("ln", [(0x00000001, 0x00001000), around(0x1F116AB8), around(0x3C413D3A), around(0x3F800000), around(0x41178FEB),
            around(0x4C5D65A5), around(0x4D604EBE), around(0x65D890D3), around(0x66A8C860), around(0x6F31A8EC),
            (0x7F7FF000, 0x7F800FFF)]),
    (f"powf@0x{EXP016:08x}", [(0x00000001, 0x00001000), around(0x056A8B5E), around(0x1416A3F7), around(0x3F800000),
                              around(0x50D630A7), around(0x5ADE2315), around(0x5D1AB4D7), (0x7F7FF000, 0x7F800FFF)]),
    (f"powf@0x{EXP13:08x}", [(0x00000001, 0x00001000), around(0x13874D6D), around(0x3F800000), around(0x3FFD702C),
                             around(0x46528E00), around(0x5D283B84), around(0x76DCF063), (0x7F7FF000, 0x7F800FFF)]),
]

# Each full scan's domain size, as its count line gives it: every finite binary32 for exp (±0 included), every
# positive finite one for ln and powf's base (subnormals included, +0 not).
DOMAIN = {"exp": 2 * 0x7F800000, "ln": 0x7F7FFFFF, f"powf@0x{EXP016:08x}": 0x7F7FFFFF,
          f"powf@0x{EXP13:08x}": 0x7F7FFFFF}

# The ranges each full scan walks, first to last binary32 bits inclusive: exp's positive patterns +0 … f32::MAX, then
# its negative ones −0 … −f32::MAX; ln's and powf's the smallest subnormal … f32::MAX.
RANGES = {"exp": [(0x00000000, 0x7F7FFFFF), (0x80000000, 0xFF7FFFFF)], "ln": [(0x00000001, 0x7F7FFFFF)],
          f"powf@0x{EXP016:08x}": [(0x00000001, 0x7F7FFFFF)], f"powf@0x{EXP13:08x}": [(0x00000001, 0x7F7FFFFF)]}

# The bit patterns a scan skips: NaN and ±inf.
NANINF = [(0x7F800000, 0x7FFFFFFF), (0xFF800000, 0xFFFFFFFF)]

# Each scan's -D P2_HEAD reference file, scripts/probes/p2_midpoints.head-<name>.expected.
HEADFILE = {"exp": "exp", "ln": "ln", f"powf@0x{EXP016:08x}": "pow016", f"powf@0x{EXP13:08x}": "pow13"}

# The -D P2_FULL_POW13,P2_FULL_EXP,P2_HEAD build's file, scripts/probes/p2_midpoints.head-several.expected, and the scan
# whose head lines it holds: POW13's, since the last `#ifdef` of the probe's `_bhv_p2_mode` that is set wins.
SEVERAL = f"powf@0x{EXP13:08x}"


def fail(why):
    print(f"p2_midpoints.py: {why}", file=sys.stderr)
    sys.exit(1)


def is_mid(y):
    """True when the binary64 y is exactly halfway between two adjacent binary32 values, by the definition: y is
    (j + 1/2)·u for an integer j, with u the binary32 spacing at |y| (2^(E − 23) for 2^E <= |y| < 2^(E+1) and
    E >= −126; 2^−149 below 2^−126). Equivalently, the lowest set bit of |y|'s exact value weighs u/2. That includes
    2^128 − 2^103, halfway from f32::MAX to the overflow threshold 2^128; nothing at or past 2^128 is one."""
    if not math.isfinite(y) or y == 0.0 or abs(y) >= 2.0 ** 128:
        return False
    a = abs(y)
    e = math.frexp(a)[1]  # 2^(e − 1) <= a < 2^e
    k = max(e - 1, -126) - 23  # u = 2^k
    n, d = a.as_integer_ratio()  # lowest terms, d a power of two
    low = (n & -n).bit_length() - 1 - (d.bit_length() - 1)  # a = odd · 2^low
    return low == k - 1


# is_mid's cases, the probe's ismid block in its order, as (value, answer derived by hand from the definition). Spacing
# u: 2^(E − 23) in [2^E, 2^(E+1)) for E >= −126, 2^−149 below 2^−126; a midpoint is an odd multiple of u/2.
NAN64 = 0x7FF8000000000000
IS_MID_CASES = [
    (1.0, False),                           # a binary32
    (1.0 + 2.0 ** -24, True),               # halfway from 1 to 1 + 2^-23
    (1.0 + 2.0 ** -25, False),              # a quarter of the way
    (1.0 + 3 * 2.0 ** -24, True),
    (1.0 - 2.0 ** -25, True),               # below 1 the spacing is 2^-24
    (1.0 - 2.0 ** -24, False),              # a binary32
    (-(1.0 + 2.0 ** -24), True),            # the sign does not matter
    (1.0 + 2.0 ** -24 + 2.0 ** -52, False),  # one more low bit
    (2.0 ** -150, True),                    # halfway from 0 to 2^-149, the smallest midpoint
    (-(2.0 ** -150), True),
    (3 * 2.0 ** -150, True),
    (2.0 ** -151, False),                   # below the smallest midpoint
    (2.0 ** -149, False),                   # the smallest binary32 subnormal
    (5 * 2.0 ** -151, False),               # 2.5 · 2^-150, no odd multiple of 2^-150
    (2.0 ** -127, False),                   # a binary32 subnormal
    (2.0 ** -127 + 2.0 ** -150, True),
    (2.0 ** -126 - 2.0 ** -150, True),      # the largest subnormal midpoint, (2^24 − 1) · 2^-150
    (2.0 ** -126 - 2.0 ** -151, False),
    (2.0 ** -126, False),                   # the smallest normal binary32
    (2.0 ** -126 + 2.0 ** -150, True),      # the spacing is still 2^-149 just above 2^-126
    (2.0 ** -126 + 2.0 ** -151, False),
    (2.0 ** -125 + 2.0 ** -149, True),      # from 2^-125 up the spacing is 2^-148
    (2.0 ** -125 + 2.0 ** -150, False),
    (2.0 ** 127, False),
    (2.0 ** 127 + 2.0 ** 103, True),        # the top binade's spacing is 2^104
    (2.0 ** 128 - 2.0 ** 104, False),       # f32::MAX
    (2.0 ** 128 - 2.0 ** 103, True),        # halfway from f32::MAX to the overflow threshold 2^128
    (-(2.0 ** 128 - 2.0 ** 103), True),
    (2.0 ** 128, False),                    # nothing at or past 2^128 is a midpoint
    (2.0 ** 128 + 2.0 ** 104, False),
    ((1.0 + 2.0 ** -46) * 2.0 ** -1000, False),  # far below 2^-150
    (2.0 ** -1022, False),                  # the smallest normal f64
    (-(2.0 ** -1074), False),               # an f64 subnormal
    (0.0, False), (-0.0, False), (math.inf, False), (-math.inf, False),
    (math.nan, False),                      # NAN64's bits
    ((1.0 + 2.0 ** -52) * 2.0 ** -162, False),  # below 2^-150; the probe's subnormal rule's shifts would wrap there
]

# The -D P2_HEX_SUB build's two values: the ends of the positive f64 subnormals.
HEX_SUB = [(2.0 ** -1074, False), (2.0 ** -1022 - 2.0 ** -1074, False)]


def bits64(y):
    """The binary64 bits of y; a NaN's are NAN64, the quiet NaN the probe holds."""
    return NAN64 if math.isnan(y) else M.bits(y)


def ismid_lines(cases):
    """The probe's ismid line for each case, after holding is_mid to the case's answer by hand."""
    for y, want in cases:
        if is_mid(y) != want:
            fail(f"is_mid({y!r}) is {not want}, by hand {want}")
    return [f"ismid\t0x{bits64(y):016x}\t{int(is_mid(y))}" for y, _ in cases]


def nargs(lo, hi):
    """The arguments a scan walks in the binary32 bits lo … hi: the patterns less the NaN and ±inf ones."""
    return hi - lo + 1 - sum(max(0, min(hi, z) - max(lo, a) + 1) for a, z in NANINF)


def domain_lines():
    """The probe's domain line for each full scan, after holding RANGES to DOMAIN."""
    out = []
    for key, _ in WINDOWS:
        m = sum(nargs(lo, hi) for lo, hi in RANGES[key])
        if m != DOMAIN[key]:
            fail(f"{key}'s ranges hold {m} arguments, its domain {DOMAIN[key]}")
        out.append(f"domain\t{key}\t{';'.join(f'0x{lo:08x},0x{hi:08x}' for lo, hi in RANGES[key])}\t{m}")
    return out


def check_file(name, lines):
    """Requires scripts/probes/<name> to hold exactly these lines."""
    path = PROBES / name
    want = "".join(line + "\n" for line in lines)
    if not path.is_file() or path.read_text(encoding="utf-8") != want:
        fail(f"{path.relative_to(ROOT)} does not hold {want!r}")


def exponents():
    """powf's two exponents as binary32 values: 0.16 as rustc rounds the literal (one rounding, MPFR), and
    `1.0 / 3.0` in f32, the correctly rounded binary32 of 1/3. That is f32(binary64 1/3), since the binary64 1/3 is
    no binary32 midpoint (two roundings differ from one only there)."""
    e016 = M.from_decimal("0.16", M._F32)
    third = 1.0 / 3.0
    if is_mid(third):
        fail("the binary64 1/3 is a binary32 midpoint")
    e13 = M.f32(third)
    if (M.f32_bits(e016), M.f32_bits(e13)) != (EXP016, EXP13):
        fail(f"powf's exponents are 0x{M.f32_bits(e016):08x} and 0x{M.f32_bits(e13):08x}, not 0x{EXP016:08x} and "
             f"0x{EXP13:08x}")
    return {f"powf@0x{EXP016:08x}": e016, f"powf@0x{EXP13:08x}": e13}


def read_list():
    """midpoints32.tsv's rows, as {key: {argument bits: row text}}, checked against its count lines."""
    rows, counts = {key: {} for key, _ in WINDOWS}, {}
    for line in LIST.read_text(encoding="utf-8").split("\n"):
        if not line or line.startswith("#"):
            continue
        f = line.split("\t")
        if f[0] == "count" and len(f) == 4 and f[1] in rows and f[1] not in counts:
            counts[f[1]] = (int(f[2]), int(f[3]))
            continue
        if len(f) != 5 or f[0] not in ("exp", "ln", "powf"):
            fail(f"midpoints32.tsv: a bad line {line!r}")
        arg = f[1].split(",")
        key = f[0] if f[0] != "powf" else f"powf@{arg[1] if len(arg) == 2 else '?'}"
        if key not in rows or len(arg) != (2 if f[0] == "powf" else 1):
            fail(f"midpoints32.tsv: {line!r} is none of the four scans")
        rows[key][int(arg[0], 16)] = line
    for key in rows:
        if key not in counts:
            fail(f"midpoints32.tsv: no count line for {key}")
        if counts[key] != (len(rows[key]), DOMAIN[key]):
            fail(f"midpoints32.tsv: {key}'s count line says {counts[key]}, its rows and domain {len(rows[key])} and "
                 f"{DOMAIN[key]}")
    return rows


def row(key, b, y, e):
    """The probe's row for the midpoint argument b (binary32 bits) whose binary64 result is y."""
    x = M.from_bits32(b)
    if key == "exp":
        r, arg = M.expf(x), f"0x{b:08x}"
    elif key == "ln":
        r, arg = M.logf(x), f"0x{b:08x}"
    else:
        r, arg = M.powf(x, e), f"0x{b:08x},0x{M.f32_bits(e):08x}"
    rb, plain = M.f32_bits(r), M.f32_bits(M.f32(y))
    return f"{key.split('@')[0]}\t{arg}\t0x{M.bits(y):016x}\t0x{rb:08x}\t{'right' if plain == rb else 'wrong'}"


def fold(h, y):
    """The hash h with the binary64 y's bits w folded in, as the probe's `_bhv_p2_scan` does: m = (h ^ w) · FNV's
    prime mod 2^64 (FNV-1a's step over a 64-bit word), then m ^ (m >> 32). Each part is a bijection of h, so a change
    at one argument always changes the hash, and changes at several cancel only by chance. The xorshift carries the
    high bits down: FNV-1a's step alone never moves a change to lower bits (XOR is bitwise, and the low k bits of a
    product mod 2^64 depend only on its factors' low k bits). Without it, negating every result (bit 63) would leave
    every window's hash (an even count) unchanged, and 4,096 1.0s and 4,096 +infs, which differ at bit 62, would
    hash alike (0x4c5a0c83ce3b6325): their low 62 bits agree, and their top two did by chance."""
    m = ((h ^ M.bits(y)) * FNV_PRIME) & 0xFFFFFFFFFFFFFFFF
    return m ^ (m >> 32)


def scan(key, lo, hi, e, h):
    """The rows of the bits lo … hi (NaN and ±inf skipped, as the probe does), the arguments walked, the first and
    last of them (-1 for both when none was walked), and the hash h with each walked argument's result folded in."""
    fn = {"exp": M.exp, "ln": M.log}.get(key)
    out, m, first, last = {}, 0, -1, -1
    for b in range(lo, hi + 1):
        if b & 0x7F800000 == 0x7F800000:
            continue
        if m == 0:
            first = b
        last = b
        x = M.from_bits32(b)
        y = fn(x) if fn else M.pow(x, e)
        h = fold(h, y)
        m += 1
        if is_mid(y):
            out[b] = row(key, b, y, e)
    return out, m, first, last, h


def main():
    lines = ismid_lines(IS_MID_CASES)
    check_file("p2_midpoints.hexsub.expected", ismid_lines(HEX_SUB))
    exps = exponents()
    listed = read_list()
    lines += domain_lines()
    seen = {key: set() for key in listed}
    for key, wins in WINDOWS:
        e = exps.get(key)
        for lo, hi in wins:
            found, m, _, _, h = scan(key, lo, hi, e, FNV_BASIS)
            want = {b: text for b, text in listed[key].items() if lo <= b <= hi}
            if found != want:
                fail(f"{key}[0x{lo:08x},0x{hi:08x}]: MPFR finds {sorted(found.values())}, midpoints32.tsv lists "
                     f"{sorted(want.values())}")
            seen[key] |= set(want)
            lines += [found[b] for b in sorted(found)]
            lines.append(f"count\t{key}[0x{lo:08x},0x{hi:08x}]\t{len(found)}\t{m}\t0x{h:016x}")
    for key in listed:
        if seen[key] != set(listed[key]):
            fail(f"midpoints32.tsv's {key} rows {[f'0x{b:08x}' for b in sorted(set(listed[key]) - seen[key])]} lie "
                 f"in no window")
    heads = {}
    for key, _ in WINDOWS:
        rows, walked, n, m, h = [], [], 0, 0, FNV_BASIS
        for lo, hi in RANGES[key]:
            hi = min(hi, lo + HEAD - 1)
            found, k, first, last, h = scan(key, lo, hi, exps.get(key), h)
            if found != {b: text for b, text in listed[key].items() if lo <= b <= hi}:
                fail(f"{key}'s head [0x{lo:08x},0x{hi:08x}]: MPFR finds {sorted(found.values())}, unlike "
                     f"midpoints32.tsv")
            rows += [found[b] for b in sorted(found)]
            walked.append(f"0x{first & 0xFFFFFFFF:08x},0x{last & 0xFFFFFFFF:08x}")
            n, m = n + len(found), m + k
        heads[key] = rows + [f"walked\t{key}\t{';'.join(walked)}\t{m}", f"count\t{key}\t{n}\t{m}\t0x{h:016x}"]
        check_file(f"p2_midpoints.head-{HEADFILE[key]}.expected", heads[key])
    check_file("p2_midpoints.head-several.expected", heads[SEVERAL])
    sys.stdout.write("".join(line + "\n" for line in lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
