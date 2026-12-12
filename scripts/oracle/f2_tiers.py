#!/usr/bin/env python3
"""Class F (2): the f64 tier against the f32 tier, over the golden corpus (port plan §6.1; ADR 012 Decision 10; M12).

    python3 -I -B scripts/oracle/f2_tiers.py --report [ROOT]    # the report (docs/guides/precision.md is written from it)
    python3 -I -B scripts/oracle/f2_tiers.py --self-test        # the pairing and the measures, on rows made here

Measured, never gated (plan §6.1). Both tiers' golden rows are the formula evaluated with every operation correctly
rounded at the tier's precision (ADR 008, ADR 010), and the port matches each at 0 ulp (the gate), so the rows measure
what moving from one tier to the other changes. A row of tests/golden/<module>.tsv is paired with a row of
tests/golden/f64/<module>.tsv when both name the same function and their inputs are the same values: a `g:` input
widened (exact) equals the `f:` input, NaNs matched by sign, and every other token equal. The f64 tier's builders draw
their inputs at binary64, so a pair is a row whose inputs both tiers can hold (the specials of binary32, its integers,
its round fractions, the f32 tier's draws where the f64 tier drew the same values, enums and texts). Paired outputs are
compared token by token:
- a float pair (`g:` against `f:`): the f32 value widened against the f64 one, as an absolute and a relative
  difference and in binary32 ulps of the f64 value's neighbourhood; a NaN against a non-NaN, an infinity against a
  finite value, or one zero against the other is a flip;
- an integer, enum, `None`, error or sequence length that differs is a flip (a discrete result that moved);
- a text (`s:`) that differs is counted apart: a float's text differs between the widths by design (serde_json's
  shortest digits of an f32 and of an f64; `{:.2}` of a value that moved past a rounding boundary is a flip of the
  rendered text, and counted as such only by the report's text column).
A row whose outputs differ in count or kind is reported as unpaired. The f64 islands (curves, the decay half-life,
rhythm, circadian, actr) compute the same in both tiers, so their rows pair at 0.

Exit codes: 0 for the report or a passing self-test; 1 for a missing or malformed corpus (write it with gen.py --write)
or a failed self-test; 2 for a usage error. Nothing here runs Rust (ADR 008); standard library only.
"""
import math
import pathlib
import struct
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
USAGE = "usage: python3 -I -B scripts/oracle/f2_tiers.py --report [ROOT] | --self-test"


def f32_of(h):
    return struct.unpack("<f", struct.pack("<I", int(h, 16)))[0]


def f64_of(h):
    return struct.unpack("<d", struct.pack("<Q", int(h, 16)))[0]


def value_key(tok):
    """A token's pairing key: a float's value (an f32 widened), NaNs by sign; any other token as it is."""
    if tok.startswith(("g:", "f:")):
        x = f32_of(tok[2:]) if tok[0] == "g" else f64_of(tok[2:])
        if x != x:
            return ("nan", math.copysign(1.0, x) < 0)
        return ("num", struct.pack("<d", x))
    return ("tok", tok)


def read_rows(path):
    """[(fn, cls, [input tokens], [output tokens])] of a golden file, in order."""
    out = []
    for line in path.read_text(encoding="utf-8").split("\n"):
        if not line or line.startswith("#"):
            continue
        parts = line.split("\t")
        if len(parts) < 4:
            raise ValueError(f"{path}: a row with {len(parts)} columns")
        ins = [] if parts[2] == "-" else parts[2].split(" ")
        outs = [] if parts[3] == "-" else parts[3].split(" ")
        out.append((parts[0], parts[1], ins, outs))
    return out


def ulps32(a, b):
    """|a - b| in binary32 ulps at b's magnitude (the spacing of binary32 just below |b|, at least the subnormal one)."""
    m = abs(b)
    if m == 0.0:
        return abs(a - b) / 2.0 ** -149
    e = max(math.frexp(m)[1] - 24, -149)
    return abs(a - b) / 2.0 ** e


class Family:
    """One function's paired rows: counts, the worst float differences and the flips."""

    def __init__(self):
        self.rows = self.paired = self.unpaired = self.floats = self.texts = 0
        self.max_abs = self.max_rel = self.max_ulp = 0.0
        self.flips = []

    def float_pair(self, a, b, where):
        self.floats += 1
        if (a != a) != (b != b) or (math.isinf(a) != math.isinf(b)) or (math.isinf(a) and a != b):
            self.flips.append((where, a, b))
            return
        if a != a:
            return
        if a == 0.0 and b == 0.0 and math.copysign(1.0, a) != math.copysign(1.0, b):
            self.flips.append((where, a, b))
            return
        d = abs(a - b)
        self.max_abs = max(self.max_abs, d)
        if b != 0.0:
            self.max_rel = max(self.max_rel, d / abs(b))
        self.max_ulp = max(self.max_ulp, ulps32(a, b))


def compare(rows32, rows64):
    """{fn: Family} of two modules' rows (the f32 tier's and the f64 tier's)."""
    index = {}
    for fn, _, ins, outs in rows64:
        index.setdefault((fn, tuple(value_key(t) for t in ins)), outs)
    fams = {}
    for fn, _, ins, outs in rows32:
        fam = fams.setdefault(fn, Family())
        fam.rows += 1
        o64 = index.get((fn, tuple(value_key(t) for t in ins)))
        if o64 is None:
            continue
        if len(o64) != len(outs):
            fam.unpaired += 1
            continue
        fam.paired += 1
        where = " ".join(ins)
        for a, b in zip(outs, o64):
            if a.startswith("g:") and b.startswith("f:"):
                fam.float_pair(f32_of(a[2:]), f64_of(b[2:]), where)
            elif a.startswith("f:") and b.startswith("f:"):
                fam.float_pair(f64_of(a[2:]), f64_of(b[2:]), where)
            elif a.startswith("s:") and b.startswith("s:"):
                if a != b:
                    fam.texts += 1
            elif a != b:
                fam.flips.append((where, a, b))
    return fams


def modules(root):
    """The modules with both tiers' rows, in tests/golden/modules.txt's order."""
    listed = (root / "tests/golden/modules.txt").read_text(encoding="utf-8").split("\n")
    return [m for m in listed if m.startswith("f64/") and (root / f"tests/golden/{m[4:]}.tsv").is_file()]


def report(root):
    lines, total = [], dict(rows=0, paired=0, floats=0, flips=0, texts=0)
    mods = modules(root)
    if not mods:
        raise ValueError("tests/golden/modules.txt lists no f64/<module>: write the corpus with gen.py --write")
    lines.append("| Module | Function | f32 rows | Paired | Floats | Max abs | Max rel | Max f32 ulp | Flips | Texts |")
    lines.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    flips = []
    for m in mods:
        name = m[4:]
        fams = compare(read_rows(root / f"tests/golden/{name}.tsv"), read_rows(root / f"tests/golden/{m}.tsv"))
        for fn, fa in fams.items():
            total["rows"] += fa.rows
            total["paired"] += fa.paired
            total["floats"] += fa.floats
            total["flips"] += len(fa.flips)
            total["texts"] += fa.texts
            if fa.paired == 0:
                continue
            if fa.max_abs or fa.flips or fa.texts:
                lines.append(f"| {name} | `{fn}` | {fa.rows:,} | {fa.paired:,} | {fa.floats:,} | {fa.max_abs:.3g} | "
                             f"{fa.max_rel:.3g} | {fa.max_ulp:.3g} | {len(fa.flips)} | {fa.texts} |")
            flips += [(name, fn) + f for f in fa.flips]
    head = [f"f2_tiers --report: class F (2), the f64 tier against the f32 tier over {len(mods)} modules' golden rows",
            "",
            f"- f32 rows {total['rows']:,}, paired with an f64 row on the same inputs {total['paired']:,}; float outputs "
            f"compared {total['floats']:,}; discrete flips {total['flips']:,}; texts that differ {total['texts']:,}",
            "- a function is listed below when a paired output differs (every other paired function gives the same "
            "values in both tiers)", ""]
    tail = ["", f"## Flips ({len(flips)})", ""]
    for name, fn, where, a, b in flips[:200]:
        tail.append(f"- {name} `{fn}`({where[:120]}): f32 tier {a}, f64 tier {b}")
    if len(flips) > 200:
        tail.append(f"- … and {len(flips) - 200} more")
    return "\n".join(head + lines + tail)


def self_test():
    g = lambda x: "g:%08x" % struct.unpack("<I", struct.pack("<f", x))[0]   # noqa: E731
    f = lambda x: "f:%016x" % struct.unpack("<Q", struct.pack("<d", x))[0]  # noqa: E731
    r32 = [("h", "A", [g(0.5)], [g(0.1), "e:L.High"]), ("h", "A", [g(0.25)], [g(1.0), "s:a"]),
           ("k", "A", [g(0.3)], [g(0.3)]), ("z", "A", ["i:1"], [g(0.0)])]
    r64 = [("h", "A", [f(0.5)], [f(0.1), "e:L.Low"]), ("h", "A", [f(0.25)], [f(1.0), "s:b"]),
           ("k", "A", [f(0.3)], [f(0.3)]), ("z", "A", ["i:1"], [f(-0.0)])]
    fams = compare(r32, r64)
    h, k, z = fams["h"], fams["k"], fams["z"]
    ok = (h.rows, h.paired, h.floats, len(h.flips), h.texts) == (2, 2, 2, 1, 1)
    ok &= abs(h.max_abs - abs(f32_of(g(0.1)[2:]) - 0.1)) < 1e-18 and h.max_ulp < 1.0
    ok &= k.paired == 0                       # 0.3f32 widened is not 0.3: no pair
    ok &= len(z.flips) == 1                   # +0 against -0
    ok &= value_key(g(float("nan"))) == value_key(f(float("nan"))) and ulps32(1.0 + 2.0 ** -23, 1.0) == 1.0
    if not ok:
        print("f2_tiers --self-test: FAILED")
        return 1
    print("f2_tiers --self-test: ok (pairing by value, float differences, flips, texts)")
    return 0


def main(argv):
    if argv[:1] == ["--self-test"]:
        return self_test()
    if argv[:1] != ["--report"] or len(argv) > 2:
        print(USAGE, file=sys.stderr)
        return 2
    root = pathlib.Path(argv[1]) if len(argv) == 2 else ROOT
    try:
        print(report(root))
    except (OSError, ValueError) as e:
        print(f"f2_tiers: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
