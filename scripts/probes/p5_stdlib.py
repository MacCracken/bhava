"""Probe P5's reference (port plan §5 step 9, D10; ADR 014 Text 5): what scripts/probes/p5_stdlib.cyr must print.

    python3 -I -B scripts/probes/p5_stdlib.py          # the default build's lines (run.sh's reference)
    python3 -I -B scripts/probes/p5_stdlib.py --all    # the -D P5_ALL build's: the same, then the sweep of every code
                                                       # point (P5-06 to P5-08), compared by hand

The probe prints the stdlib's answers (cyrius 6.7.18's lib/unicode, Unicode 17.0.0) beside Rust 1.100's. This file
prints Rust's side from scripts/oracle/text_ref.py (Unicode 18.0.0, Rust's text transcribed; its docstring), and the
stdlib's side as text_ref's answer wherever no departure is recorded below. Each departure is recorded with the
stdlib's answer and the reason, and this file exits 1 (the reasons on stderr, nothing on stdout) when a recorded
departure is none (text_ref gives the recorded answer), when a reason and its evidence disagree (a departure recorded
as unassigned whose recorded category is not Cn, 29), when an unrecorded one appears (a P5-01, P5-02 or P5-03 line
whose two sides differ with no reason, or agree with one; under --all, a code point Rust lowercases to more than one
with no departure recorded), or when an N range is not maximal (the code point beside it departs too: its recorded
category is N and Rust's is_numeric false, or the reverse). The probe's runs then hold the stdlib to the record at
every point it prints, the code points beside each N range included: a recorded departure the stdlib no longer makes,
or any other answer of its that changes, changes a line. Under --all every code point's answer is printed, so a
departure the record lacks shows there too, and P5-04 and P5-05 are complete when the by-hand run matches.

The stdlib is not modelled, with one exception: str_lower_unicode's buffer (lib/unicode/casefold.cyr:200–219, read
as text). It decodes each step with _uc_decode_utf8, writing the code point into an 8-byte out-slot, lowercases it
with unicode_to_lower and appends its UTF-8 (_uc_emit_utf8: 1 to 4 bytes, a surrogate or a value past U+10FFFF too)
into a buffer of 2n + 8 bytes for n input bytes, rounded up to 8 by alloc (lib/alloc.cyr, lib/alloc_windows.cyr); the
out-slot is the next allocation, and the result's 16-byte Str header the one after. `through_buffer` replays that:
where the output outgrows the buffer, the out-slot's little-endian word stays in it, and where it reaches the header,
the header's bytes (an address) would be printed, so P5-03.11 prints only where its output first departs from Rust's
and whether the header lies inside it; its 23 bytes make the rounding show (2n + 8 = 54, rounded up to 56). The
decoder's steps on each ill-formed input are recorded (DECODE); the stdlib's unicode_to_lower maps a surrogate or a
value past U+10FFFF to itself (casefold.cyr:109–111; the surrogates' under --all, P5-08.07).

Python standard library plus text_ref (which never reads Python's unicodedata). It does not import gen_ucd.py, so
the two models of Rust stay apart (`text_ref.py --agree` compares them). Nothing here runs Rust (ADR 008).
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "oracle"))
import text_ref as T  # noqa: E402  (after the path: -I leaves scripts/oracle off sys.path)

SIMPLE = "the simple 1:1 mapping (UnicodeData's field 13): SpecialCasing's unconditional 0069 0307 is not applied"
UNASSIGNED = "unassigned (Cn) in the stdlib's Unicode 17.0.0, assigned and mapped in Rust 1.100's 18.0.0"
SIGMA = "no Final_Sigma: str_lower_unicode lowercases each code point alone, so a final Σ is σ"
OVERLONG = "an overlong form decoded, to U+0000"
SURROGATE = "a surrogate decoded and its UTF-8 written back"
PAST = "a value past U+10FFFF decoded and written back"
LEAD = "lead bytes F5 to F7 read as 4-byte sequences, to 0x140000, 0x180000 and 0x1C0000, and written back"
TRUNCATED = "a truncated sequence: U+FFFD for each byte, where Rust gives one for its maximal subpart"
OUTGROWN = "the buffer (2n + 8 bytes) outgrown: each decode rewrites the out-slot after it, so 0xFFFD's bytes stay"
HEADER = "as P5-03.10, and the result's own Str header is allocated inside its bytes"

# P5-01: str_lower_unicode on these UTF-8 texts (hex), and why the stdlib departs from str::to_lowercase (None: it
# does not).
STRINGS = [("C4B0", SIMPLE), ("CE91CEA3", SIGMA), ("CEA3", None), ("CE91CEA320CE91", SIGMA), ("CE91CEA3CE91", None),
           ("CE91CEA32E", SIGMA), ("CAB0CEA3", None), ("C8BA", None), ("E284AA", None), ("E1BA9E", None),
           ("C39F", None), ("48654C4C6F2C20574F524C44", None)]
# P5-02: unicode_fold's answer (CaseFolding 17.0.0, status C and F, as casefold.cyr:157 reads it) and why it departs
# from char::to_lowercase (None: it does not).
FOLD = [(0xDF, (0x73, 0x73), "full folding is not lowercase: ß folds to ss and lowercases to itself"),
        (0x3C2, (0x3C3,), "folding takes ς to σ, which lowercase keeps"), (0x130, (0x69, 0x307), None)]
# P5-03: ill-formed input (hex), the code points the stdlib's decoder gives for it, step by step, and why the
# stdlib's answer departs from Rust's from_utf8_lossy then to_lowercase (None: it does not).
FFFD12 = (0xFFFD,) * 12
DECODE = [("C080", (0x0,), OVERLONG), ("E08080", (0x0,), OVERLONG), ("EDA080", (0xD800,), SURROGATE),
          ("F4908080", (0x110000,), PAST), ("F5808080F6808080F7808080", (0x140000, 0x180000, 0x1C0000), LEAD),
          ("E282", (0xFFFD, 0xFFFD), TRUNCATED), ("E28241", (0xFFFD, 0xFFFD, 0x41), TRUNCATED), ("80", (0xFFFD,), None),
          ("F8808080", (0xFFFD,) * 4, None), ("C7E4F0E0E2F1F2E2F3E9F2E5", FFFD12, OUTGROWN)]
# P5-03.11: `count` bytes b, each decoded to U+FFFD, the stdlib's output reaching the result's own header. 23 bytes
# make 2n + 8 = 54, which alloc rounds up to 56: the first departure, at 56, holds the rounding.
OUTGROW = (0x80, 23, HEADER)
# P5-04: where unicode_to_lower departs from char::to_lowercase: cp -> (its answer, its unicode_category, why).
# Category 0 is Lu, 29 Cn (unassigned).
DEPART_LOWER = {0x0130: (0x0069, 0, SIMPLE)}
for _cp in (0xA7DD, 0xA7E2, 0xAB6C, 0xAB6D, 0x1DF40, 0x1DF48, 0x1DF4A, 0x1DF4D, 0x1DF51, 0x1DF68, 0x1DF6A, 0x1DF6C,
            0x1DF6E, 0x1DF72, 0x1DF74, 0x1DF76, 0x1DF78, 0x1DF7A, 0x1DF7C, 0x1DF7E):
    DEPART_LOWER[_cp] = (_cp, 29, UNASSIGNED)
# P5-05: where unicode_category in Nd, Nl or No departs from is_numeric: (first, last, {each category it gives there:
# how many code points}, its category at first - 1 and at last + 1, why). Category 4 is Lo, 9 Nl, 17 Po. Each side
# must agree with Rust (N in both or in neither), so each range is maximal.
DEPART_N = [(0x1246F, 0x1246F, {29: 1}, (9, 17), UNASSIGNED), (0x12475, 0x1247F, {29: 11}, (17, 4), UNASSIGNED),
            (0x12550, 0x12686, {29: 311}, (29, 29), UNASSIGNED)]
N_CATS = (8, 9, 10)      # Nd, Nl and No
SURROGATES_CS = 0x800    # the stdlib's record (no Rust char is a surrogate): unicode_category is Cs at all 2,048
problems = []


def cpx(cp):
    """A code point in Unicode's U+ form without the U+: 4 to 6 hex digits, as the probe's _bhv_p5_cp."""
    return f"{cp:04X}" if cp <= 0xFFFF else (f"{cp:05X}" if cp <= 0xFFFFF else f"{cp:06X}")


def emit(cp):
    """_uc_emit_utf8 (lib/unicode/_decode.cyr): cp's bytes by its size alone, a surrogate or a value past U+10FFFF
    too."""
    if cp < 0x80:
        return bytes([cp])
    if cp < 0x800:
        return bytes([0xC0 | cp >> 6, 0x80 | cp & 63])
    if cp < 0x10000:
        return bytes([0xE0 | cp >> 12, 0x80 | cp >> 6 & 63, 0x80 | cp & 63])
    return bytes([0xF0 | cp >> 18, 0x80 | cp >> 12 & 63, 0x80 | cp >> 6 & 63, 0x80 | cp & 63])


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
    """unicode_category in Nd, Nl or No, as recorded: Rust's is_numeric but in DEPART_N; no surrogate."""
    if 0xD800 <= cp <= 0xDFFF or any(lo <= cp <= hi for lo, hi, _, _, _ in DEPART_N):
        return False
    return T.is_numeric(chr(cp))


def through_buffer(n, steps):
    """str_lower_unicode's result for n input bytes the decoder reads as `steps` (code points, in order): (its
    bytes, the offset of its Str header from them). Each step writes the decoded code point's word into the out-slot,
    then the UTF-8 of its lowercase at the output's end; the out-slot follows the buffer of 2n + 8 bytes, rounded up
    to 8, and the header follows the out-slot. Bytes at or past the header's offset are not known here."""
    slot = (2 * n + 8 + 7) & ~7
    mem = bytearray(slot + 8 + 4 * len(steps))
    end = 0
    for cp in steps:
        mem[slot:slot + 8] = cp.to_bytes(8, "little")
        out = emit(std_lower(cp))
        mem[end:end + len(out)] = out
        end += len(out)
    return bytes(mem[:end]), slot + 8


def hexs(b):
    """b's bytes as uppercase hex, as the probe's _bhv_p5_hexbytes."""
    return b.hex().upper()


def lines(sweep):
    """The probe's lines, in its order: the default build's, then, with sweep, the -D P5_ALL build's sweep."""
    out = []
    for i, (h, why) in enumerate(STRINGS, 1):
        b = bytes.fromhex(h)
        s = b.decode("utf-8")
        std, header = through_buffer(len(b), [ord(c) for c in s])
        if header < len(std):
            problems.append(f"P5-01.{i:02d}: the output reaches its header")
        rust = T.str_to_lowercase(s).encode("utf-8")
        if (std != rust) != (why is not None):
            problems.append(f"P5-01.{i:02d} {h}: the two sides {'differ' if std != rust else 'agree'}, and the "
                            f"record says {why or 'they agree'}")
        out.append(f"P5-01.{i:02d} str_lower_unicode {h} = {hexs(std)}; rust {hexs(rust)}")
    for i, (cp, fold, why) in enumerate(FOLD, 1):
        rust = tuple(ord(c) for c in T.char_to_lowercase(chr(cp)))
        if (fold != rust) != (why is not None):
            problems.append(f"P5-02.{i:02d} U+{cpx(cp)}: the two sides {'differ' if fold != rust else 'agree'}, and "
                            f"the record says {why or 'they agree'}")
        out.append(f"P5-02.{i:02d} unicode_fold {cpx(cp)} = {' '.join(map(cpx, fold))}; rust "
                   f"{' '.join(map(cpx, rust))}")
    for i, (h, steps, why) in enumerate(DECODE, 1):
        b = bytes.fromhex(h)
        std, header = through_buffer(len(b), steps)
        if header < len(std):
            problems.append(f"P5-03.{i:02d}: the output reaches its header (an address): print it as .11 is")
        rust = T.str_to_lowercase(T.from_utf8_lossy(b)).encode("utf-8")
        if (std != rust) != (why is not None):
            problems.append(f"P5-03.{i:02d} {h}: the two sides {'differ' if std != rust else 'agree'}, and the "
                            f"record says {why or 'they agree'}")
        out.append(f"P5-03.{i:02d} str_lower_unicode {h} = {hexs(std)}; rust lossy {hexs(rust)}")
    b, count, why = OUTGROW
    std, header = through_buffer(count, [0xFFFD] * count)
    rust = T.str_to_lowercase(T.from_utf8_lossy(bytes([b]) * count)).encode("utf-8")
    first = next((k for k in range(min(len(std), header)) if std[k] != rust[k]), -1)
    if first < 0 or header >= len(std) or len(std) != len(rust):
        problems.append(f"P5-03.11: no departure before the header at {header} of {len(std)} bytes ({why})")
    out.append(f"P5-03.11 str_lower_unicode {b:02X} x {count} = {len(std)} bytes, first unlike rust's at {first}, its "
               f"Str header inside them {int(header < len(std))}; rust lossy {len(rust)} bytes")
    for i, (cp, (got, cat, why)) in enumerate(DEPART_LOWER.items(), 1):
        rust = tuple(ord(c) for c in T.char_to_lowercase(chr(cp)))
        if why == UNASSIGNED and cat != 29:
            problems.append(f"U+{cp:04X}: recorded as unassigned with category {cat}, not Cn (29)")
        if rust == (got,):
            problems.append(f"U+{cp:04X}: recorded as a departure ({why}) but Rust agrees")
        out.append(f"P5-04.{i:02d} U+{cpx(cp)} unicode_to_lower = {cpx(got)}, category {cat}; rust "
                   f"{' '.join(map(cpx, rust))}")
    for i, (lo, hi, cats, sides, why) in enumerate(DEPART_N, 1):
        if sum(cats.values()) != hi - lo + 1 or any(c in N_CATS for c in cats):
            problems.append(f"U+{lo:04X}..U+{hi:04X}: the categories recorded are not the range's, or one is N")
        if why == UNASSIGNED and list(cats) != [29]:
            problems.append(f"U+{lo:04X}..U+{hi:04X}: recorded as unassigned with categories {cats}, not Cn (29) alone")
        if not all(T.is_numeric(chr(cp)) for cp in range(lo, hi + 1)):
            problems.append(f"U+{lo:04X}..U+{hi:04X}: recorded as a departure ({why}) but Rust is not numeric "
                            f"throughout")
        rside = [T.is_numeric(chr(cp)) for cp in (lo - 1, hi + 1)]
        for cp, c, r in zip((lo - 1, hi + 1), sides, rside):
            if (c in N_CATS) != r:
                problems.append(f"U+{cp:04X}, beside U+{lo:04X}..U+{hi:04X}, departs too (category {c}, Rust's "
                                f"is_numeric {r}): the range is not maximal")
        cat = " ".join(f"{c} x {cats[c]}" for c in sorted(cats))
        out.append(f"P5-05.{i:02d} U+{cpx(lo)}..U+{cpx(hi)} categories = {cat}, beside it U+{cpx(lo - 1)} {sides[0]} "
                   f"and U+{cpx(hi + 1)} {sides[1]}; rust is_numeric all, beside it {str(rside[0]).lower()} and "
                   f"{str(rside[1]).lower()}")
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
