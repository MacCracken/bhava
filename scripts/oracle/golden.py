"""Golden TSV, format 1: the token codec and the file writer. This docstring is the format's spec.

    python3 -I -B scripts/oracle/golden.py               # the self-test (also --self-test)

Vendored from sharira 2.1.1's scripts/oracle/golden.py (jantu's, mastishk's and rasayan 2.0.1's before it, class F
added there): the `g:` token for binary32 values (the f32 tier, port plan D1, ADR 012) and its reference named per
precision. bhava's changes: its header and reference text, `E:` naming `BhavaError`, and every NaN token built from
integer bits (`fbits` / `gbits`; a NaN float maps to the canonical quiet NaN), never through struct's `'f'` packing of a
NaN, whose payload CPython before 3.14 quiets (an sNaN input would change a digest with the host's Python).

One row per call:

    fn <TAB> class <TAB> inputs <TAB> outputs <TAB> note

`inputs` and `outputs` are space-separated typed tokens (`-` when empty). `note` is a human-readable rendering of the
same call (Rust's `{:?}` text, approximately), for review only; the harness ignores it. A file is a five-line `#`
header, then the rows in the order they were made, so `gen.py --check` compares bytes. The format is the one every
port's harness reads (tanmatra's, kimiya's, ushma's, jantu's, sharira's).

Classes (port plan §6.1): A exact, B arithmetic (0 ulp), C transcendental (0 ulp against MPFR), D iterative (relative
1e-12), T trajectory (the full state at chosen frames, bit for bit), F functional (measured, never gated).

The reference values are accurate: each row's outputs are its function evaluated at its precision (binary32 for the
f32 tier, binary64 for the f64 tier and the f32 tier's f64 islands) with every operation and transcendental correctly
rounded (MPFR), never any implementation's printed bits (ADR 008, ADR 010). bhava 2.1.0 (rust-old/) is the functional
spec: it says which functions, cases and tests exist, read as text; nothing here runs it.

Tokens:
    f:<16 hex>   an f64's IEEE-754 bits, lowercase        i:<decimal>  an integer (booleans 0 / 1)
    g:<8 hex>    an f32's IEEE-754 bits, lowercase        s:<pct>      percent-encoded UTF-8 (or raw bytes)
    e:<E>.<V>    an enum variant by name                  E:<Variant>  Err(BhavaError::<Variant>)
    n:           None
    v:<len>      a sequence; its elements' tokens follow

`s:` writes every byte outside 0x21..0x7E, and `%`, as `%XX` (uppercase hex).

Interface (for gen.py and the other oracles):
- `f(x)`, `g(x)`: a binary64 / binary32 value's token (`g` refuses a value that is not binary32). A NaN float becomes
  the canonical quiet NaN (`F_QNAN` / `G_QNAN`), and the token is marked canonical: a Python NaN's sign and payload
  depend on how it was made and on the CPython version, so the canonical pattern keeps digests host-independent, and
  the harness matches any NaN against any NaN in an arithmetic row.
- `fbits(b)`, `gbits(b)`: a token from an integer bit pattern, any NaN payload and sign kept. Every input NaN with a
  particular pattern (−qNaN `F_QNAN_NEG` / `G_QNAN_NEG`, sNaN `F_SNAN` / `G_SNAN`) is written with these, and so is
  every NaN output of a NaN-exact function (`canonical=True` marks a token whose NaN was canonicalized).
- `NAN_EXACT`: the functions whose NaN outputs carry exact bits (sign and payload), which the harness compares bit
  for bit in classes A and T: `abs`, `copysign`, `clamp`, `clamp_or`, `min` and `max` at both widths, and every
  `const` / `const64` row. `Module.row` refuses a canonicalized NaN output in such a row, so its bits are always the
  model's own (the port's documented rule), never the codec's canonical NaN.
- `i(n)`, `b(flag)`, `s(text)`, `sb(raw)`, `e(enum, variant)`, `err(variant)`, `NONE`, `v(n)`: the other tokens.
- `bits(x)`, `bits32(x)`, `from_bits(b)`, `from_bits32(b)`: the codec's conversions (a NaN float has the canonical
  bits; `from_bits32` of a NaN pattern never goes through struct).
- `tok_of_wire(w)`, `wire_list`, `human_list`, `note`: rebuilding and rendering tokens.
- `Module(name)`: `.row(fn, cls, ins, outs, extra=None)` appends a row; `.render(regenerate)` is the file's text,
  which names no library release (the reference is the correctly rounded value, whichever MPFR 4.x computed it, so a
  digest depends on the values alone); `parse_row(line)` splits a row back into (fn, cls, [input wires], [output
  wires], note).
"""

import math
import struct
import sys
import unicodedata
from decimal import Decimal

CLASSES = ("A", "B", "C", "D", "T", "F")

# The NaN patterns the rows use, as integers (never built through a float).
F_QNAN = 0x7FF8000000000000
F_QNAN_NEG = 0xFFF8000000000000
F_SNAN = 0x7FF0000000000001
G_QNAN = 0x7FC00000
G_QNAN_NEG = 0xFFC00000
G_SNAN = 0x7F800001


def is_nan_bits(b):
    """True when a binary64 bit pattern is a NaN (exponent all ones, mantissa nonzero)."""
    return ((b >> 52) & 0x7FF) == 0x7FF and (b & 0xFFFFFFFFFFFFF) != 0


def is_nan_bits32(b):
    """True when a binary32 bit pattern is a NaN."""
    return ((b >> 23) & 0xFF) == 0xFF and (b & 0x7FFFFF) != 0


def bits(x):
    """The binary64 bits of x; a NaN has the canonical quiet NaN's (F_QNAN)."""
    if x != x:
        return F_QNAN
    return struct.unpack("<Q", struct.pack("<d", x))[0]


def from_bits(b):
    """The float of a binary64 bit pattern (a NaN's payload survives only as far as Python keeps it: use the bits)."""
    if is_nan_bits(b):
        return math.copysign(math.nan, -1.0 if b >> 63 else 1.0)
    return struct.unpack("<d", struct.pack("<Q", b))[0]


def bits32(x):
    """The binary32 bits of x, which must already be a binary32 value (the f32 model rounds every value it makes); a
    NaN has the canonical quiet NaN's (G_QNAN), never struct's packing of it."""
    if x != x:
        return G_QNAN
    try:
        b = struct.unpack("<I", struct.pack("<f", x))[0]
    except OverflowError:
        raise ValueError(f"{x!r} is not a binary32 value") from None
    if struct.unpack("<f", struct.pack("<I", b))[0] != x:
        raise ValueError(f"{x!r} is not a binary32 value")
    return b


def from_bits32(b):
    """The float of a binary32 bit pattern; a NaN pattern gives a NaN of its sign without struct (whose `'f'` unpacking
    quiets an sNaN on CPython before 3.14)."""
    if is_nan_bits32(b):
        return math.copysign(math.nan, -1.0 if b >> 31 else 1.0)
    return struct.unpack("<f", struct.pack("<I", b))[0]


def _to_f32(text):
    """The binary32 a decimal text reads back to, through binary64 (notes only: the double rounding can differ only at
    an exact binary32 midpoint, which no shortest candidate is)."""
    try:
        return struct.unpack("<f", struct.pack("<f", float(text)))[0]
    except OverflowError:
        return math.copysign(math.inf, float(text))


def rust_debug_f32(x):
    """`format!("{x:?}")` for an f32: the shortest decimal digits that read back to the same binary32 (each candidate is
    the correctly rounded decimal of that length, so the nearest of its length), positional for 1e-4 <= |x| < 1e16
    (with at least one fractional digit), else `<mantissa>e<exp>`; NaN, inf, -inf. Notes only: the harness ignores
    them."""
    if x != x:
        return "NaN"
    if math.isinf(x):
        return "inf" if x > 0 else "-inf"
    if x == 0:
        return "-0.0" if math.copysign(1.0, x) < 0 else "0.0"
    for prec in range(1, 10):
        cand = f"{x:.{prec - 1}e}"
        if _to_f32(cand) == x:
            break
    m, ex = cand.split("e")
    d = Decimal(m).scaleb(int(ex))
    if Decimal("1e-4") <= abs(d) < Decimal("1e16"):
        s = format(d.normalize(), "f")
        return s if "." in s else s + ".0"
    ms = format(Decimal(m).normalize(), "f")
    return f"{ms}e{int(ex)}"


def rust_debug_f64(x):
    """`format!("{x:?}")` for an f64: the shortest round-trip digits, positional for 1e-4 <= |x| < 1e16 (with at
    least one fractional digit), else `<mantissa>e<exp>` with no `+` and no leading zeros; NaN, inf, -inf."""
    if x != x:
        return "NaN"
    if math.isinf(x):
        return "inf" if x > 0 else "-inf"
    r = _rust_shortest(x)
    if "e" in r:
        m, e = r.split("e")
        return f"{m}e{int(e)}"
    return r


def _rust_shortest(x):
    """Python's shortest round-trip digits, with Rust's tie rule: where the last digit could go either way at the
    same distance from x (both candidates round-trip), Rust's formatter takes the one of larger magnitude, Python's
    the even one."""
    r = repr(x)
    mant, _, exp = r.partition("e")
    neg = mant.startswith("-")
    digits = mant.lstrip("-")
    if "." in digits:
        ip, fp = digits.split(".")
    else:
        ip, fp = digits, ""
    whole = ip + fp
    if len(whole.lstrip("0")) < 2:
        return r
    exact = Decimal(x)
    here = Decimal(r)
    unit = Decimal(1).scaleb(-len(fp) + (int(exp) if exp else 0))
    up = here + unit if not neg else here - unit
    if float(up) == x and abs(up - exact) == abs(here - exact):
        text = format(abs(up), "f") if not exp else None
        if exp:
            m = (Decimal(mant) + (unit.scaleb(-int(exp)) if not neg else -unit.scaleb(-int(exp))))
            ms = format(m, "f")
            if "." in ms:
                ms = ms.rstrip("0").rstrip(".") if "." in mant else ms
            return f"{ms}e{exp}"
        if "." not in text:
            text += ".0"
        return ("-" if neg else "") + text
    return r


def rust_debug_str(t):
    """`format!("{t:?}")` for a str: quoted, with `\\` `"` `\\n` `\\r` `\\t` `\\0` escaped and other control
    characters as `\\u{..}` (notes only)."""
    out = ['"']
    for ch in t:
        o = ord(ch)
        if ch == "\\":
            out.append("\\\\")
        elif ch == '"':
            out.append('\\"')
        elif ch == "\n":
            out.append("\\n")
        elif ch == "\r":
            out.append("\\r")
        elif ch == "\t":
            out.append("\\t")
        elif ch == "\0":
            out.append("\\0")
        elif not ch.isprintable() or unicodedata.category(ch) in ("Mn", "Me"):
            out.append(f"\\u{{{o:x}}}")
        else:
            out.append(ch)
    out.append('"')
    return "".join(out)


def pct_bytes(b):
    """Percent-encode every byte that is not printable ASCII, plus `%`."""
    return "".join(chr(c) if 0x21 <= c <= 0x7E and c != 0x25 else f"%{c:02X}" for c in b)


def unpct(text):
    out = bytearray()
    k = 0
    while k < len(text):
        if text[k] == "%":
            out.append(int(text[k + 1:k + 3], 16))
            k += 3
        else:
            out.append(ord(text[k]))
            k += 1
    return bytes(out)


class Tok:
    """One typed value: its wire text, its human text, and whether a NaN was canonicalized to make it."""

    __slots__ = ("wire", "human", "canonical")

    def __init__(self, wire, human, canonical=False):
        self.wire = wire
        self.human = human
        self.canonical = canonical


def fbits(b, canonical=False):
    """An f64 token from a binary64 bit pattern (a NaN's payload and sign kept); `canonical` marks a NaN pattern that
    stands for a NaN of unknown bits."""
    if not 0 <= b < 1 << 64:
        raise ValueError(f"{b!r} is not a binary64 bit pattern")
    nan = is_nan_bits(b)
    return Tok(f"f:{b:016x}", "NaN" if nan else rust_debug_f64(from_bits(b)), canonical and nan)


def gbits(b, canonical=False):
    """An f32 token from a binary32 bit pattern (a NaN's payload and sign kept); `canonical` as fbits's."""
    if not 0 <= b < 1 << 32:
        raise ValueError(f"{b!r} is not a binary32 bit pattern")
    nan = is_nan_bits32(b)
    return Tok(f"g:{b:08x}", "NaN" if nan else rust_debug_f32(from_bits32(b)), canonical and nan)


def f(x):
    """An f64 token; a NaN is the canonical quiet NaN, marked canonical (write a particular NaN with fbits)."""
    x = float(x)
    return fbits(bits(x), canonical=x != x)


def g(x):
    """An f32 token: x must be a binary32 value; a NaN is the canonical quiet NaN, marked canonical (a particular
    NaN: gbits)."""
    x = float(x)
    return gbits(bits32(x), canonical=x != x)


def i(x):
    return Tok(f"i:{int(x)}", f"{int(x)}")


def b(x):
    return i(1 if x else 0)


def s(text):
    return Tok("s:" + pct_bytes(text.encode("utf-8")), rust_debug_str(text))


def sb(raw):
    return Tok("s:" + pct_bytes(raw), rust_debug_str(raw.decode("utf-8", "replace")))


def e(name, variant):
    return Tok(f"e:{name}.{variant}", f"{name}::{variant}")


NONE = Tok("n:", "None")


def err(variant):
    return Tok(f"E:{variant}", f"Err({variant})")


def v(n):
    return Tok(f"v:{n}", f"[{n}]")


def tok_of_wire(w):
    """A token rebuilt from its wire text (for a note re-rendered from a row's outputs); float bits are kept as they
    are, NaN payloads included."""
    if w.startswith("f:") and len(w) == 18:
        return fbits(int(w[2:], 16))
    if w.startswith("g:") and len(w) == 10:
        return gbits(int(w[2:], 16))
    if w.startswith("i:"):
        return i(int(w[2:]))
    if w.startswith("s:"):
        return sb(unpct(w[2:]))
    if w == "n:":
        return NONE
    if w.startswith("E:"):
        return err(w[2:])
    if w.startswith("v:"):
        return v(int(w[2:]))
    if w.startswith("e:"):
        name, variant = w[2:].split(".", 1)
        return e(name, variant)
    raise ValueError(f"no token {w!r}")


def wire_list(toks):
    return " ".join(t.wire for t in toks) if toks else "-"


def human_list(toks):
    return ", ".join(t.human for t in toks)


def note(func, ins, outs, extra=None):
    text = f"{func}({human_list(ins)}) -> {human_list(outs)}"
    return f"{text} [{extra}]" if extra else text


def parse_row(line):
    """(fn, class, [input wires], [output wires], note) of one row (`-` is an empty list)."""
    fn, cls, ins, outs, nt = line.split("\t", 4)
    return fn, cls, ([] if ins == "-" else ins.split(" ")), ([] if outs == "-" else outs.split(" ")), nt


REFERENCE = ("reference: every operation and transcendental correctly rounded at the row's precision, binary32 (g:) or "
             "binary64 (f:) (MPFR); functional spec: bhava 2.1.0 (rust-old/), read as text")

# The functions whose NaN outputs carry exact bits (port plan §6.1's class A; the port's documented rule in
# src/mathx.cyr): `abs` clears the sign, `copysign` splices the sign in, `min` / `max` return the NaN operand they
# select (two NaNs: the first), `clamp` passes a NaN self through unchanged and `clamp_or` maps it to the default, and a
# constant is its own bits. The harness compares these rows' NaN bits exactly in classes A and T; every other row's NaN
# is an arithmetic NaN, whose bits Rust leaves unspecified, and matches any NaN.
NAN_EXACT = frozenset([f"{t}::{m}" for t in ("f32", "f64") for m in ("abs", "copysign", "clamp", "clamp_or", "min",
                                                                     "max")] + ["const", "const64"])


class Module:
    """The rows of one tests/golden/<name>.tsv."""

    def __init__(self, name):
        self.name = name
        self.rows = []

    def row(self, func, cls, ins, outs, extra=None):
        if cls not in CLASSES:
            raise ValueError(f"class {cls}")
        if "\t" in func or "\n" in func or (extra is not None and ("\t" in extra or "\n" in extra)):
            raise ValueError(f"a tab or newline in row {func!r}")
        if func in NAN_EXACT and any(t.canonical for t in outs):
            raise ValueError(f"{func}: a NaN output was canonicalized; a NaN-exact row carries the NaN's own bits "
                             f"(fbits / gbits)")
        self.rows.append(f"{func}\t{cls}\t{wire_list(ins)}\t{wire_list(outs)}\t{note(func, ins, outs, extra)}")

    def __len__(self):
        return len(self.rows)

    def render(self, regenerate):
        """The file: a fixed header naming no library release, then the rows in emission order (deterministic, so
        --check compares bytes)."""
        head = [
            f"# bhava golden corpus, format 1: {self.name}",
            "# " + REFERENCE + ". Generated by scripts/oracle; do not edit.",
            f"# regenerate: {regenerate}",
            "# columns: fn<TAB>class<TAB>inputs<TAB>outputs<TAB>note (tokens: scripts/oracle/golden.py)",
            f"# rows: {len(self.rows)}",
        ]
        return "\n".join(head + self.rows) + "\n"


# ── the self-test ──

def self_test():
    """The codec's checks; returns the number of checks run (raises AssertionError on a failure)."""
    n = 0

    def ok(cond, what):
        nonlocal n
        n += 1
        if not cond:
            raise AssertionError(what)

    # Plain values, both widths.
    ok(f(1.0).wire == "f:3ff0000000000000" and f(1.0).human == "1.0", "f(1.0)")
    ok(f(-0.0).wire == "f:8000000000000000" and f(-0.0).human == "-0.0", "f(-0.0)")
    ok(g(1.0).wire == "g:3f800000" and g(0.5).human == "0.5", "g(1.0)")
    ok(g(-0.0).wire == "g:80000000", "g(-0.0)")
    ok(g(math.inf).wire == "g:7f800000" and g(-math.inf).human == "-inf", "g(inf)")
    ok(f(5e-324).wire == "f:0000000000000001", "f(min subnormal)")
    ok(g(2.0 ** -149).wire == "g:00000001", "g(min subnormal)")
    ok(g(struct.unpack("<f", struct.pack("<f", 0.1))[0]).wire == "g:3dcccccd", "g(0.1f)")
    for bad in (0.1, 1e39, 2.0 ** -150):
        try:
            g(bad)
            ok(False, f"g accepted {bad!r}")
        except ValueError:
            ok(True, "")
    # NaN tokens: a NaN float is the canonical quiet NaN at either width; bits keep their payload and sign.
    ok(f(math.nan).wire == "f:7ff8000000000000" and g(math.nan).wire == "g:7fc00000", "canonical NaN")
    ok(f(-math.nan).wire == "f:7ff8000000000000" and g(-math.nan).wire == "g:7fc00000", "canonical NaN, any sign")
    ok(f(math.inf - math.inf).wire == "f:7ff8000000000000", "canonical NaN of inf - inf")
    ok(gbits(G_SNAN).wire == "g:7f800001" and gbits(G_SNAN).human == "NaN", "gbits(sNaN)")
    ok(gbits(G_QNAN_NEG).wire == "g:ffc00000", "gbits(-qNaN)")
    ok(fbits(F_SNAN).wire == "f:7ff0000000000001" and fbits(F_QNAN_NEG).wire == "f:fff8000000000000", "fbits")
    ok(gbits(0xFFFFFFFF).wire == "g:ffffffff" and fbits(0xFFFFFFFFFFFFFFFF).human == "NaN", "all-ones NaN")
    ok(is_nan_bits32(G_SNAN) and not is_nan_bits32(0x7F800000), "NaN bits32")
    ok(is_nan_bits(F_SNAN) and not is_nan_bits(0x7FF0000000000000) and not is_nan_bits(0), "NaN bits")
    ok(math.isnan(from_bits32(G_SNAN)) and math.copysign(1.0, from_bits32(G_QNAN_NEG)) < 0, "from_bits32(NaN)")
    ok(math.isnan(from_bits(F_QNAN_NEG)) and math.copysign(1.0, from_bits(F_QNAN_NEG)) < 0, "from_bits(NaN)")
    for w in ("g:7f800001", "g:ffc00000", "f:7ff0000000000001", "f:fff8000000000000", "g:3f800000",
              "f:0000000000000000"):
        ok(tok_of_wire(w).wire == w, f"tok_of_wire({w})")
    for bad in (-1, 1 << 32):
        try:
            gbits(bad)
            ok(False, f"gbits accepted {bad!r}")
        except ValueError:
            ok(True, "")
    # Integers, text, enums, errors, sequences.
    ok(i(-3).wire == "i:-3" and b(True).wire == "i:1" and b(0).wire == "i:0", "i / b")
    ok(s("a b%").wire == "s:a%20b%25", "s pct")
    ok(s("it’s").wire == "s:it%E2%80%99s" and unpct("it%E2%80%99s").decode() == "it’s", "s UTF-8")
    ok(s("").wire == "s:" and tok_of_wire("s:").wire == "s:", "empty s")
    ok(sb(b"\xff\n").wire == "s:%FF%0A", "sb raw bytes")
    ok(e("MoodState", "Calm").wire == "e:MoodState.Calm" and e("MoodState", "Calm").human == "MoodState::Calm", "e")
    ok(err("InvalidDecayRate").wire == "E:InvalidDecayRate" and NONE.wire == "n:" and v(3).wire == "v:3", "E n v")
    ok(tok_of_wire("e:TraitKind.Humor").human == "TraitKind::Humor", "tok_of_wire(e)")
    ok(wire_list([]) == "-" and wire_list([i(1), g(2.0)]) == "i:1 g:40000000", "wire_list")
    # Notes approximate Rust's {:?}.
    ok(rust_debug_f32(struct.unpack("<f", struct.pack("<f", 0.1))[0]) == "0.1", "debug f32 0.1")
    ok(rust_debug_f32(1e-5) != "" and rust_debug_f64(1e16) == "1e16" and rust_debug_f64(0.3) == "0.3", "debug f64")
    ok(rust_debug_str('a"\n') == '"a\\"\\n"', "debug str")
    # A module renders deterministically and its rows parse back.
    m = Module("math")
    m.row("f32::abs", "A", [gbits(G_QNAN_NEG)], [gbits(0x7FC00000)])
    m.row("f64::exp", "C", [f(0.0)], [f(1.0)], "exact")
    m.row("const", "A", [s("mood::types::MAX_ACTIVE_CAUSES")], [i(64)])
    text = m.render("python3 -I -B scripts/oracle/gen.py --write .")
    lines = text.split("\n")
    ok(lines[0] == "# bhava golden corpus, format 1: math" and lines[4] == "# rows: 3", "header")
    ok("bhava 2.1.0 (rust-old/)" in lines[1] and "(MPFR)" in lines[1], "reference text")
    ok(not any(f"MPFR {d}" in text for d in "0123456789"), "the header names no MPFR release")
    ok(text.endswith("\n") and len(lines) == 9, "row count")
    fn, cls, ins, outs, nt = parse_row(lines[6])
    ok((fn, cls, ins, outs) == ("f64::exp", "C", ["f:0000000000000000"], ["f:3ff0000000000000"]), "parse_row")
    ok(nt == "f64::exp(0.0) -> 1.0 [exact]", "note")
    ok(parse_row("x\tA\t-\t-\tx() -> ")[2:4] == ([], []), "parse_row empty lists")
    ok(text == m.render("python3 -I -B scripts/oracle/gen.py --write ."), "deterministic")
    # NaN-exact rows: a canonicalized NaN output is refused, a NaN from its bits is kept; other rows take either.
    ok(f(math.nan).canonical and g(math.nan).canonical and not gbits(G_QNAN).canonical, "canonical marks")
    ok(not f(1.0).canonical and not fbits(F_SNAN).canonical and gbits(G_SNAN, canonical=True).canonical, "marks")
    for fn_ in ("f32::abs", "f64::copysign", "f32::clamp_or", "f64::max", "const64"):
        try:
            m.row(fn_, "A", [], [f(math.nan) if fn_.startswith("f64") or fn_ == "const64" else g(math.nan)])
            ok(False, f"{fn_} accepted a canonicalized NaN output")
        except ValueError:
            ok(True, "")
    m.row("f32::min", "A", [gbits(G_SNAN), gbits(G_QNAN)], [gbits(G_SNAN)])
    m.row("f32::exp", "C", [g(math.nan)], [g(math.nan)])
    ok(m.rows[-2].split("\t")[3] == "g:7f800001" and m.rows[-1].split("\t")[3] == "g:7fc00000", "NaN-exact rows")
    for bad in ("Z", ""):
        try:
            m.row("x", bad, [], [])
            ok(False, f"class {bad!r} accepted")
        except ValueError:
            ok(True, "")
    try:
        m.row("x\ty", "A", [], [])
        ok(False, "a tab in fn accepted")
    except ValueError:
        ok(True, "")
    return n


def main(argv):
    if len(argv) > 1 and argv[1] != "--self-test":
        print("usage: python3 -I -B scripts/oracle/golden.py [--self-test]", file=sys.stderr)
        return 2
    n = self_test()
    print(f"golden: self-test passes ({n} checks)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
