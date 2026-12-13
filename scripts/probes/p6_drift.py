"""Probe P6's library half, its reference (port plan §5 step 9; ADR 012, "What f32 costs"; port-parity.md §14.13): what
scripts/probes/p6_drift.cyr must print.

    python3 -I -B scripts/probes/p6_drift.py          # the quick cases' lines (run.sh's reference)
    python3 -I -B scripts/probes/p6_drift.py --all    # every case's: the -D P6_ALL build's, compared by hand

It computes nothing. It reads probe P6's record, scripts/p6_drift.expected (written only by
`scripts/p6_drift.py --record`, its digest held by `scripts/p6_drift.py --check` at every gate and by this file), and
prints, for each case line of the kinds below, the line's id and tag and the tokens that depend only on the binary
contexts B32 (the f32 tier) and B64 (the f64 tier) and the case's parameters, in the record's order: KEYS names them by
family and line suffix, the first set of alternatives the line has (an empty one: the line prints nothing, as P6-10's
descriptions of the threshold and bounds cases); a preference learning line adds each count's binary valences
(LEARNED). A line of a kind not in KEYS prints nothing. A line of a listed kind that has none of its key sets, a header
or digest that is not --record's, or a case line of no case's form exits 1, the reason on stderr and nothing on
stdout.

Python standard library only. Nothing here runs Rust (ADR 008).
"""
import hashlib
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RECORD = ROOT / "scripts" / "p6_drift.expected"
DIGEST = "# sha256 of the case lines: "

# (family, line suffix) -> the keys printed, each that the line has, in the line's order. A key missing from a line is
# an error unless the kind lists alternatives (P6-01's two line forms: the lost line and a Δt's line).
KEYS = {
    ("01", ""): (("h", "lost32", "lost64"), ("h", "dt", "f32", "k", "lost", "f64")),
    ("01", "w"): (("window", "B32", "B64"),),
    ("02", ""): (("h", "dt", "m0", "b", "stall32", "m32", "dist32"),),
    ("02", "e"): (("at", "stop64", "half32", "half64", "m64"),),
    ("03", ""): (("h", "rate", "frames"),),
    ("03", "h"): (("frames", "B32", "B64"),),
    ("04", ""): (("zeta", "omega", "dt", "calls", "substeps"),),
    ("04", "h"): (("frames", "B32", "B64"),),
    ("05", ""): (("k", "cases", "B32", "B64"),),
    ("06", ""): (("start", "step", "n"), ("start", "step", "cap", "B32", "B64")),
    ("06", "h"): (("frames", "B32", "B64"),),
    ("07", ""): (("chronotypes", "offsets", "step", "n"),),
    ("07", "h"): (("frames", "B32", "B64"),),
    ("08", ""): (("ticks",),),
    ("08", "h"): (("frames", "B32", "B64"),),
    ("09", ""): (("ticks",),),
    ("09", "h"): (("frames", "B32", "B64"),),
    ("10", ""): (("build_rate", "B32", "B64"), ()),
    ("10", "x"): (("B32", "B64"),),
    ("11", ""): (("affinity", "trust", "ticks", "B32", "B64", "aff32", "trust32"),
                 ("amount", "ticks", "B32", "B64", "p32"), ("valence", "rate", "B32", "B64"),
                 ("reinforce", "B32", "B64"), ("outcomes",)),
    ("11", "h"): (("frames", "B32", "B64"),),
    ("12", ""): (("ticks", "span", "bursts"),),
    ("12", "h"): (("frames", "B32", "B64"),),
}
# A learning line's counts (`n=<count>:e32=…,e64=…,v32=…,v64=…`): their binary tokens, v32 and v64.
LEARNED = re.compile(r"n=(\d+):e32=\S+?,e64=\S+?,v32=(g:[0-9a-f]{8}),v64=(f:[0-9a-f]{16})")
LINE = re.compile(r"P6-(\d\d)\.(\d\d)([a-z]?) (quick|all) (\S.*)")


def fail(why):
    print(f"p6_drift.py: {why}", file=sys.stderr)
    sys.exit(1)


def lines(every):
    text = RECORD.read_text(encoding="utf-8")
    rows = text.split("\n")
    if rows and rows[-1] == "":
        rows.pop()
    head = [r for r in rows if r.startswith("#")]
    body = [r for r in rows if not r.startswith("#")]
    digest = hashlib.sha256("".join(r + "\n" for r in body).encode("utf-8")).hexdigest()
    if not head or head[-1] != DIGEST + digest:
        fail("scripts/p6_drift.expected's case lines do not match its digest")
    out = []
    for row in body:
        m = LINE.fullmatch(row)
        if not m:
            fail(f"a record line of no case's form: {row[:60]!r}")
        fam, num, suffix, tag, rest = m.groups()
        if (fam, suffix) not in KEYS or not (every or tag == "quick"):
            continue
        kv = dict(re.findall(r"(\S+?)=(\S+)", rest))
        for keys in KEYS[(fam, suffix)]:
            if all(k in kv for k in keys):
                break
        else:
            fail(f"P6-{fam}.{num}{suffix} lacks a key of {KEYS[(fam, suffix)]}")
        if not keys:
            continue
        text = " ".join(f"{k}={kv[k]}" for k in keys)
        if keys == ("outcomes",):
            learned = LEARNED.findall(rest)
            if len(learned) != rest.count(" n="):
                fail(f"P6-{fam}.{num}{suffix}: a count of no form LEARNED reads")
            text += "".join(f" n={n}:v32={v32},v64={v64}" for n, v32, v64 in learned)
        out.append(f"P6-{fam}.{num}{suffix} {tag} {text}")
    return out


def main(argv):
    if argv not in ([], ["--all"]):
        print(__doc__.split("\n\n")[1], file=sys.stderr)
        return 2
    sys.stdout.write("".join(ln + "\n" for ln in lines(argv == ["--all"])))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
