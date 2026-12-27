"""Probe P5's reference (port plan §5 step 9, D10; ADR 014 Text 5): what scripts/probes/p5_stdlib.cyr must print.

    python3 -I -B scripts/probes/p5_stdlib.py          # the default build's lines (run.sh's reference)
    python3 -I -B scripts/probes/p5_stdlib.py --all    # the -D P5_ALL build's: the same, then the sweep of every code
                                                       # point (P5-06 to P5-08), compared by hand

The probe prints the stdlib's answers (cyrius 6.7.24's lib/unicode, Unicode 18.0.0) beside Rust 1.100's. This file
prints Rust's side from scripts/oracle/text_ref.py (Unicode 18.0.0, Rust's text transcribed; its docstring), and the
stdlib's side as text_ref's answer wherever no departure is recorded below. Each departure is recorded with the
stdlib's answer and the reason, and this file exits 1 (the reasons on stderr, nothing on stdout) when a recorded
departure is none (text_ref gives the recorded answer), when an unrecorded one appears (a P5-02 line whose two sides
differ with no reason, or agree with one; under --all, a code point Rust lowercases to more than one with no departure
recorded), or when the code point beside an N range is numeric where the record says it is not. The probe's runs then
hold the stdlib to the record at every point it prints: a recorded departure the stdlib no longer makes, or any other
answer of its that changes, changes a line. Under --all every code point's answer is printed, so a departure the record
lacks shows there too.

Up to cyrius 6.7.18 the stdlib departed at 39 of the 50 lines (P5-02.01, .02 and P5-04.01, which stay, and 36 more):
Unicode 17.0.0's tables (P5-04.02 to .21 and P5-05), no SpecialCasing or Final_Sigma in str_lower_unicode (P5-01), a
decoder that took overlong forms, surrogates and values past U+10FFFF and gave a U+FFFD for each byte of a truncated
sequence (P5-03.01 to .07), and an output buffer too short for replacements that outgrow the input (P5-03.10, .11). The
lines stay, so a return to any of those fails.

Python standard library plus text_ref (which never reads Python's unicodedata). It does not import gen_ucd.py, so
the two models of Rust stay apart (`text_ref.py --agree` compares them). Nothing here runs Rust (ADR 008).
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "oracle"))
import text_ref as T  # noqa: E402  (after the path: -I leaves scripts/oracle off sys.path)

SIMPLE = "the simple 1:1 mapping (UnicodeData's field 13): SpecialCasing's unconditional 0069 0307 is not applied"

# P5-01: str_lower_unicode on these UTF-8 texts (hex).
STRINGS = ["C4B0", "CE91CEA3", "CEA3", "CE91CEA320CE91", "CE91CEA3CE91", "CE91CEA32E", "CAB0CEA3", "C8BA", "E284AA",
           "E1BA9E", "C39F", "48654C4C6F2C20574F524C44"]
# P5-02: unicode_fold's answer (CaseFolding 18.0.0, status C and F) and why it departs from char::to_lowercase (None:
# it does not).
FOLD = [(0xDF, (0x73, 0x73), "full folding is not lowercase: ß folds to ss and lowercases to itself"),
        (0x3C2, (0x3C3,), "folding takes ς to σ, which lowercase keeps"), (0x130, (0x69, 0x307), None)]
# P5-03: ill-formed input (hex): overlong forms, a surrogate, a value past U+10FFFF, lead bytes F5 to F7, truncated
# sequences, a lone continuation byte, F8, and "Здравствуйте" in Windows-1251.
ILL = ["C080", "E08080", "EDA080", "F4908080", "F5808080F6808080F7808080", "E282", "E28241", "80", "F8808080",
       "C7E4F0E0E2F1F2E2F3E9F2E5"]
# P5-03.11: `count` bytes b, each read as U+FFFD: 69 bytes from 23, past the 2n + 8 bytes the buffer once held.
OUTGROW = (0x80, 23)
# P5-04: where unicode_to_lower departs from char::to_lowercase: cp -> (its answer, why).
DEPART_LOWER = {0x0130: (0x0069, SIMPLE)}
# P5-04's rows after the departure: code points Unicode 18.0.0 assigned with a lowercase, every one Lu.
NEW_LOWER = (0xA7DD, 0xA7E2, 0xAB6C, 0xAB6D, 0x1DF40, 0x1DF48, 0x1DF4A, 0x1DF4D, 0x1DF51, 0x1DF68, 0x1DF6A, 0x1DF6C,
             0x1DF6E, 0x1DF72, 0x1DF74, 0x1DF76, 0x1DF78, 0x1DF7A, 0x1DF7C, 0x1DF7E)
LU = 0                   # unicode_category's Lu
# P5-05: the ranges of numeric code points Unicode 18.0.0 assigned: (first, last, their unicode_category, its category
# at first - 1 and at last + 1). Category 4 is Lo, 9 Nl, 17 Po, 29 Cn.
NEW_N = [(0x1246F, 0x1246F, 9, (9, 17)), (0x12475, 0x1247F, 9, (17, 4)), (0x12550, 0x12686, 9, (29, 29))]
N_CATS = (8, 9, 10)      # Nd, Nl and No
SURROGATES_CS = 0x800    # the stdlib's answer (no Rust char is a surrogate): unicode_category is Cs at all 2,048
problems = []


def cpx(cp):
    """A code point in Unicode's U+ form without the U+: 4 to 6 hex digits, as the probe's _bhv_p5_cp."""
    return f"{cp:04X}" if cp <= 0xFFFF else (f"{cp:05X}" if cp <= 0xFFFFF else f"{cp:06X}")


def std_lower(cp):
    """unicode_to_lower's answer as recorded: Rust's char::to_lowercase where it is one code point and no departure
    is recorded; the code point itself for a surrogate or a value past U+10FFFF (no Rust char)."""
    if cp in DEPART_LOWER:
        return DEPART_LOWER[cp][0]
    if cp > 0x10FFFF or 0xD800 <= cp <= 0xDFFF:
        return cp
    low = T.char_to_lowercase(chr(cp))
    if len(low) != 1:
        problems.append(f"U+{cp:04X}: Rust's lowercase has {len(low)} code points and no departure is recorded")
    return ord(low[0])


def std_numeric(cp):
    """unicode_category in Nd, Nl or No: Rust's is_numeric; no surrogate."""
    return not 0xD800 <= cp <= 0xDFFF and T.is_numeric(chr(cp))


def hexs(b):
    """b's bytes as uppercase hex, as the probe's _bhv_p5_hexbytes."""
    return b.hex().upper()


def lines(sweep):
    """The probe's lines, in its order: the default build's, then, with sweep, the -D P5_ALL build's sweep."""
    out = []
    for i, h in enumerate(STRINGS, 1):
        low = hexs(T.str_to_lowercase(bytes.fromhex(h).decode("utf-8")).encode("utf-8"))
        out.append(f"P5-01.{i:02d} str_lower_unicode {h} = {low}; rust {low}")
    for i, (cp, fold, why) in enumerate(FOLD, 1):
        rust = tuple(ord(c) for c in T.char_to_lowercase(chr(cp)))
        if (fold != rust) != (why is not None):
            problems.append(f"P5-02.{i:02d} U+{cpx(cp)}: the two sides {'differ' if fold != rust else 'agree'}, and "
                            f"the record says {why or 'they agree'}")
        out.append(f"P5-02.{i:02d} unicode_fold {cpx(cp)} = {' '.join(map(cpx, fold))}; rust "
                   f"{' '.join(map(cpx, rust))}")
    for i, h in enumerate(ILL, 1):
        low = hexs(T.str_to_lowercase(T.from_utf8_lossy(bytes.fromhex(h))).encode("utf-8"))
        out.append(f"P5-03.{i:02d} str_lower_unicode {h} = {low}; rust lossy {low}")
    b, count = OUTGROW
    n = len(T.str_to_lowercase(T.from_utf8_lossy(bytes([b]) * count)).encode("utf-8"))
    out.append(f"P5-03.11 str_lower_unicode {b:02X} x {count} = {n} bytes, first unlike rust's at -1, its Str header "
               f"inside them 0; rust lossy {n} bytes")
    for i, cp in enumerate((*DEPART_LOWER, *NEW_LOWER), 1):
        rust = tuple(ord(c) for c in T.char_to_lowercase(chr(cp)))
        got = std_lower(cp)
        if cp in DEPART_LOWER and rust == (got,):
            problems.append(f"U+{cp:04X}: recorded as a departure ({DEPART_LOWER[cp][1]}) but Rust agrees")
        out.append(f"P5-04.{i:02d} U+{cpx(cp)} unicode_to_lower = {cpx(got)}, category {LU}; rust "
                   f"{' '.join(map(cpx, rust))}")
    for i, (lo, hi, cat, sides) in enumerate(NEW_N, 1):
        if not all(T.is_numeric(chr(cp)) for cp in range(lo, hi + 1)):
            problems.append(f"U+{lo:04X}..U+{hi:04X}: Rust is not numeric throughout")
        rside = [T.is_numeric(chr(cp)) for cp in (lo - 1, hi + 1)]
        for cp, c, r in zip((lo - 1, hi + 1), sides, rside):
            if (c in N_CATS) != r:
                problems.append(f"U+{cp:04X}, beside U+{lo:04X}..U+{hi:04X}: category {c}, Rust's is_numeric {r}")
        out.append(f"P5-05.{i:02d} U+{cpx(lo)}..U+{cpx(hi)} categories = {cat} x {hi - lo + 1}, beside it "
                   f"U+{cpx(lo - 1)} {sides[0]} and U+{cpx(hi + 1)} {sides[1]}; rust is_numeric all, beside it "
                   f"{str(rside[0]).lower()} and {str(rside[1]).lower()}")
    if sweep:
        out += sweep_lines()
    return out


def sweep_lines():
    """P5-06 to P5-08: every code point, 0 to U+10FFFF, as the probe's -D P5_ALL build sweeps them."""
    out, runs, nr = [], [], []
    lowered = sur = 0
    for cp in range(0x110000):
        d = std_lower(cp) - cp
        if d == 0:
            continue
        lowered += 1
        sur += 0xD800 <= cp <= 0xDFFF
        if runs:
            lo, hi, rd, st = runs[-1]
            if d == rd and ((st == 0 and cp - hi in (1, 2)) or (st and cp - hi == st)):
                runs[-1] = (lo, cp, rd, st or cp - hi)
                continue
        runs.append((cp, cp, d, 0))
    for cp in range(0x110000):
        if std_numeric(cp):
            if nr and nr[-1][1] == cp - 1:
                nr[-1][1] = cp
            else:
                nr.append([cp, cp])
    for i, (lo, hi, d, st) in enumerate(runs, 1):
        out.append(f"P5-06.{i:03d} {lo:06X}..{hi:06X} delta {d} step {st or 1}")
    for i, (lo, hi) in enumerate(nr, 1):
        out.append(f"P5-07.{i:03d} {lo:06X}..{hi:06X}")
    out += [f"P5-08.01 code points swept = {0x110000}",
            f"P5-08.02 scalar values among them = {0x110000 - 0x800}",
            f"P5-08.03 unicode_to_lower: code points mapped elsewhere = {lowered}",
            f"P5-08.04 unicode_to_lower: runs = {len(runs)}",
            f"P5-08.05 unicode_category Nd, Nl or No: code points = {sum(hi - lo + 1 for lo, hi in nr)}",
            f"P5-08.06 unicode_category Nd, Nl or No: ranges = {len(nr)}",
            f"P5-08.07 surrogates D800..DFFF: unicode_to_lower maps elsewhere = {sur}",
            f"P5-08.08 surrogates D800..DFFF: unicode_category Cs = {SURROGATES_CS}"]
    return out


def main(argv):
    if argv not in ([], ["--all"]):
        print("usage: python3 -I -B scripts/probes/p5_stdlib.py [--all]", file=sys.stderr)
        return 2
    out = lines(argv == ["--all"])
    if problems:
        for p in problems:
            print(f"p5_stdlib.py: {p}", file=sys.stderr)
        return 1
    print("\n".join(out))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
