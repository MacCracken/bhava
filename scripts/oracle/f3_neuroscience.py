#!/usr/bin/env python3
"""f3_neuroscience.py — class F (3) (plan §6, ADR 009 row 24): what mastishk's move from binary32 to binary64 does to
bhava's neuroscience bridge. Measured, never gated.

    python3 -I -B scripts/oracle/f3_neuroscience.py --report          # print the report
    python3 -I -B scripts/oracle/f3_neuroscience.py --record          # write it to f3_neuroscience.expected
    python3 -I -B scripts/oracle/f3_neuroscience.py --check           # recompute it; exit 1 unless it is the record
    python3 -I -B scripts/oracle/f3_neuroscience.py --self-test       # the models on known values
    python3 -I -B scripts/oracle/f3_neuroscience.py --xcheck DIR      # the binary64 models against mastishk's rows

2.1.0 built mastishk 1.3.0 (`rust-old/Cargo.lock`), whose brain keeps its state in binary32 and whose
`brain_mood_modifiers` (its `src/bridge.rs:348`) widens each field into the binary64 `BrainMoodEffect` bhava reads.
Sixteen of the 28 fields widen a stored binary32 and then compute in binary64, so a state they read gives the same
number in mastishk 2.0.2, which keeps the state in binary64; twelve call a binary32 method of mastishk 1.3.0 first, and
eleven of those can differ (its
`inhibition_ratio`, `recovery_multiplier`, `impulse_control`, `available_capacity`, `threat_response`,
`emotional_salience`, `memory_formation_rate`, `action_selection`, `motor_output_quality`, `anxiety_contribution`,
`serotonin_photoperiod_modifier`; `plasticity_rate` returns a field as it is), which 2.0.2 computes in binary64 with
binary64 constants. Each is transcribed twice here from 1.3.0's text (`rust-old/` of mastishk at 2.0.2, read as text),
once rounding every operation to binary32 with 1.3.0's binary32 literals and once in binary64; `--xcheck` holds the
binary64 one to mastishk 2.0.2's own golden rows of those methods.

The same states, each field a binary32 (so a state is the same state in both), go through both paths, and both effects
through bhava's bridge as gen.py models its f32 tier (`neuro_mood`, `neuro_scalars`: 14 binary32 outputs). The report
gives, per effect field and per output, how many states differ and by how much, and lists every flip: an output that
one path clamps to a bound and the other does not. The state's own drift is out of scope: the dynamics that make a state
over time (mastishk's ticks) run in binary32 in 1.3.0 and binary64 in 2.0.2, and this compares one state's effect, not a
run's. Every operation is correctly rounded (the binary32 ones each a binary32 rounding of the exact binary64 result,
exact since 53 >= 2·24 + 2); there is no transcendental on either path.
"""

import math
import os
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import gen as G  # noqa: E402

R, L = G.T32.rnd, G.lit32
EXPECTED = HERE / "f3_neuroscience.expected"
STATES = 20000
SEED = 0xF3

# The sleep stages' recovery multipliers (mastishk 1.3.0's `SleepState::recovery_multiplier`, its sleep.rs:76), Wake,
# Nrem1, Nrem2, Nrem3, Rem, as decimal texts.
RECOVERY = ("0.0", "0.3", "0.6", "1.0", "0.5")
# The state's fields this measures, each with the range its draws take (levels in [0, 1]; the rest their own units).
FIELDS = (("serotonin", 0, 1), ("dopamine", 0, 1), ("norepinephrine", 0, 1), ("gaba", 0, 1), ("glutamate", 0, 1),
          ("acetylcholine", 0, 1), ("endorphins", 0, 1), ("cortisol", 0, 1), ("allostatic_load", 0, 6),
          ("sleep_debt", 0, 30), ("stage", 0, 4), ("melatonin", 0, 1), ("rumination", 0, 1),
          ("meditation_depth", 0, 1), ("bdnf", 0, 1.2), ("executive_control", 0, 1), ("pfc_fatigue", 0, 1),
          ("wm_capacity", 0, 9), ("wm_load", 0, 9), ("activation", 0, 1), ("threat_level", 0, 1),
          ("habituation", 0, 1), ("salience", 0, 1), ("encoding_strength", 0, 1), ("consolidation_rate", 0, 1),
          ("neurogenesis", 0, 1), ("go_signal", 0, 1), ("nogo_signal", 0, 1), ("habit_strength", 0, 1),
          ("coordination", 0, 1), ("error_signal", 0, 1), ("sickness_behavior", 0, 1), ("sympathetic", 0, 1),
          ("parasympathetic", 0, 1), ("hrv", 0, 1), ("prediction_error", 0, 1), ("photoperiod_hours", 0, 24))
OUTPUTS = ("joy", "arousal", "dominance", "trust", "interest", "frustration", "stress accumulation",
           "stress recovery", "energy drain", "energy recovery", "flow", "growth", "regulation", "salience")
# Each output's bounds and NaN value, as neuroscience.rs clamps it (`neuro_mood`, `neuro_scalars` in gen.py).
BOUNDS = [("-1.0", "1.0")] * 6 + [("1.0", "4.0"), ("1.0", "3.0"), ("0.5", "3.0"), ("0.2", "2.0"), ("0.3", "2.0"),
                                  ("0.1", "2.0"), ("0.3", "2.5"), ("0.5", "2.0")]


def effect(s, width):
    """`brain_mood_modifiers` of state s (a dict of binary32 values) as mastishk 1.3.0 (width 32) or 2.0.2 (64) gives
    it: the 28 fields in BrainMoodEffect's order, as binary64."""
    r = R if width == 32 else (lambda x: x)
    lit = L if width == 32 else float
    clamp, mn, mx = G.rclamp, G.rmin, G.rmax
    eps = 2.0 ** -23
    glu = s["glutamate"]
    ratio = mn(r(s["gaba"] / glu), 100.0) if glu > eps else 100.0
    impulse = clamp(r(s["executive_control"] * r(1.0 - r(s["pfc_fatigue"] * 0.5))), 0.0, 1.0)
    capacity = mx(r(s["wm_capacity"] - s["wm_load"]), 0.0)
    threat = clamp(r(r(s["activation"] * s["threat_level"]) * r(1.0 - r(s["habituation"] * 0.5))), 0.0, 1.0)
    salience = clamp(r(s["salience"] * s["activation"]), 0.0, 1.0)
    memory = r(r(s["encoding_strength"] * s["consolidation_rate"]) * r(0.5 + r(s["neurogenesis"] * 0.5)))
    action = clamp(r(s["go_signal"] - s["nogo_signal"]), 0.0, 1.0)
    motor = clamp(r(s["coordination"] * r(1.0 - r(s["error_signal"] * 0.5))), 0.0, 1.0)
    intero = clamp(r(s["prediction_error"] * 1.5), 0.0, 1.0)
    season = r(lit("0.7") + r(lit("0.6") * clamp(r(r(s["photoperiod_hours"] - 6.0) / 12.0), 0.0, 1.0)))
    return [clamp((s["serotonin"] - 0.5) * 2.0, -1.0, 1.0), clamp(s["dopamine"], 0.0, 1.0),
            clamp(s["norepinephrine"], 0.0, 1.0), clamp(1.0 - (ratio - 0.5) / 1.5, 0.0, 1.0),
            clamp(s["acetylcholine"], 0.0, 1.0), 1.0 + clamp(s["endorphins"], 0.0, 1.0),
            1.0 + clamp(s["cortisol"], 0.0, 1.0) * 2.0, clamp(s["allostatic_load"] / 5.0, 0.0, 1.0),
            clamp(s["sleep_debt"] / 24.0, 0.0, 1.0), lit(RECOVERY[int(s["stage"])]), clamp(s["melatonin"], 0.0, 1.0),
            clamp(s["rumination"], 0.0, 1.0), 1.0 + clamp(s["meditation_depth"], 0.0, 1.0),
            clamp(s["bdnf"], 0.0, 1.0), impulse, capacity, threat, salience, memory, action, s["habit_strength"],
            motor, s["sickness_behavior"], s["sympathetic"], s["parasympathetic"], s["hrv"], intero, season]


def states():
    """The states measured: draws over FIELDS' ranges, every field a binary32 (the stage an integer), then states set
    at the edges the twelve binary32 methods meet (a photoperiod at the season's ends, a glutamate at the guard, loads
    equal to capacities, products at the clamps)."""
    rng = G.Rng(SEED)
    out = []
    for _ in range(STATES):
        s = {}
        for name, lo, hi in FIELDS:
            s[name] = float(rng.int(lo, hi)) if name == "stage" else R(rng.uniform(lo, hi))
        out.append(s)
    edges = []
    for p in (6.0, 18.0, 12.0, 24.0, 0.0, R(17.999998), R(6.0000005)):
        edges.append({"photoperiod_hours": p})
    for g in (2.0 ** -23, R(2.0 ** -23 * 1.0000001), 0.0, 1.0, R(0.01)):
        edges.append({"glutamate": g, "gaba": 1.0})
    for c in (0.0, R(3.3), 9.0):
        edges.append({"wm_capacity": c, "wm_load": c})
    edges += [{"activation": 1.0, "threat_level": 1.0, "habituation": 0.0}, {"salience": 1.0, "activation": 1.0},
              {"go_signal": 1.0, "nogo_signal": 0.0}, {"coordination": 1.0, "error_signal": 0.0},
              {"prediction_error": L("0.6666667")}, {"prediction_error": L("0.6666666")}]
    for k, e in enumerate(edges):
        s = dict(out[k])
        s.update(e)
        out.append(s)
    for stage in range(5):
        s = dict(out[stage])
        s["stage"] = float(stage)
        out.append(s)
    return out


def ulps(a, b):
    """The distance of two binary32 values in ulps, on the total order's line where +0 and -0 are one point."""
    def key(x):
        k = G.total_key(G.T32, x)
        return k + 1 if k < 0 else k
    return abs(key(a) - key(b))


def report():
    """The report's lines."""
    sts = states()
    names = G.BRAIN_FIELDS
    diff_e = [[0, 0.0] for _ in names]
    diff_o = [[0, 0, 0.0] for _ in OUTPUTS]
    flips = []
    for n, s in enumerate(sts):
        e32, e64 = effect(s, 32), effect(s, 64)
        for k, (x, y) in enumerate(zip(e32, e64)):
            if G.T64.bits(x) != G.T64.bits(y):
                diff_e[k][0] += 1
                diff_e[k][1] = max(diff_e[k][1], abs(x - y))
        o32 = G.neuro_mood(e32) + G.neuro_scalars(e32)
        o64 = G.neuro_mood(e64) + G.neuro_scalars(e64)
        for k, (x, y) in enumerate(zip(o32, o64)):
            if G.T32.bits(x) == G.T32.bits(y):
                continue
            diff_o[k][0] += 1
            diff_o[k][1] = max(diff_o[k][1], ulps(x, y))
            diff_o[k][2] = max(diff_o[k][2], abs(x - y))
            lo, hi = (L(b) for b in BOUNDS[k])
            if (x in (lo, hi)) != (y in (lo, hi)):
                flips.append((n, OUTPUTS[k], x, y))
    lines = [f"f3_neuroscience: {len(sts):,} states (seed {SEED:#x}, {STATES:,} drawn, {len(sts) - STATES} at the "
             f"edges); mastishk 1.3.0's binary32 path against 2.0.2's binary64, both read by bhava's f32 tier", "",
             "## The effect's fields (binary64 as mastishk gives them)", "",
             "| Field | States that differ | Largest difference |", "|---|---:|---:|"]
    for name, (c, d) in zip(names, diff_e):
        lines.append(f"| `{name}` | {c:,} | {d:.3g} |" if c else f"| `{name}` | 0 | — |")
    lines += ["", "## bhava's outputs (binary32, bhava's f32 tier)", "",
              "| Output | States that differ | Largest difference (ulps) | Largest difference |",
              "|---|---:|---:|---:|"]
    for name, (c, u, d) in zip(OUTPUTS, diff_o):
        lines.append(f"| {name} | {c:,} | {u} | {d:.3g} |" if c else f"| {name} | 0 | — | — |")
    lines += ["", "## Flips: an output one path clamps to a bound and the other does not", ""]
    if not flips:
        lines.append("None.")
    for n, name, x, y in flips:
        lines.append(f"- state {n}, {name}: 1.3.0 gives {G.T32.bits(x):#010x}, 2.0.2 {G.T32.bits(y):#010x}")
    fields = sum(1 for c, _ in diff_e if c)
    outs = sum(c for c, _, _ in diff_o)
    worst = max(d for _, _, d in diff_o)
    lines += ["", f"f3_neuroscience --report: {len(sts):,} states; {fields} of 28 effect fields differ somewhere; "
              f"bhava's 14 outputs differ in {outs:,} of {len(sts) * 14:,} (by at most {worst:.3g}), "
              f"{len(flips)} flips"]
    return lines


def self_test():
    """The models on values worked by hand. Returns the number of failures."""
    bad = 0

    def ok(cond, what):
        nonlocal bad
        if not cond:
            print(f"f3_neuroscience --self-test: FAILED: {what}")
            bad += 1
    base = {name: 0.5 for name, _, _ in FIELDS}
    base["stage"] = 1.0
    base["photoperiod_hours"] = 18.0
    e32, e64 = effect(base, 32), effect(base, 64)
    ok(e64[27] == 0.7 + 0.6 and e32[27] == R(L("0.7") + L("0.6")) and e32[27] != e64[27], "the season's end: 0.7 + "
       "0.6 in binary64 (1.2999999999999998) against 0.7f32 + 0.6f32")
    ok(e64[9] == 0.3 and e32[9] == L("0.3"), "Nrem1's recovery: 0.3 against 0.3f32")
    ok(e32[0] == e64[0] == 0.0 and e32[1] == e64[1] == 0.5, "a widened field is the same in both")
    ok(e64[16] == 0.5 * 0.5 * 0.75 and e64[18] == 0.25 * 0.75, "threat and memory formation")
    g = dict(base, glutamate=2.0 ** -23)
    ok(effect(g, 64)[3] == 0.0 and effect(g, 32)[3] == 0.0, "glutamate at the guard: the ratio is 100, no anxiety")
    ok(ulps(1.0, R(1.0 + 2.0 ** -23)) == 1 and ulps(0.0, -0.0) == 0, "ulps")
    ok(len(G.BRAIN_FIELDS) == 28 and len(OUTPUTS) == len(BOUNDS) == 14, "the shapes")
    return bad


def xcheck(root):
    """The binary64 models of the twelve methods against mastishk 2.0.2's golden rows (its tests/golden). Returns the
    number of rows that differ."""
    import struct

    def fl(t):
        return struct.unpack("<d", struct.pack("<Q", int(t[2:], 16)))[0]
    methods = {
        "regions::AmygdalaState::threat_response": (lambda a, t, f, s, h: {"activation": a, "threat_level": t,
                                                                            "habituation": h}, 16),
        "regions::AmygdalaState::emotional_salience": (lambda a, t, f, s, h: {"activation": a, "salience": s}, 17),
        "regions::PfcState::impulse_control": (lambda ec, wl, wc, gm, f: {"executive_control": ec, "pfc_fatigue": f},
                                               14),
        "regions::PfcState::available_capacity": (lambda ec, wl, wc, gm, f: {"wm_capacity": wc, "wm_load": wl}, 15),
        "regions::HippocampusState::memory_formation_rate": (lambda es, cr, cs, rs, n: {
            "encoding_strength": es, "consolidation_rate": cr, "neurogenesis": n}, 18),
        "regions::BasalGangliaState::action_selection": (lambda g, ng, rp, pe, hs: {"go_signal": g, "nogo_signal": ng},
                                                         19),
        "regions::CerebellumState::motor_output_quality": (lambda mp, ta, es, ar, c: {"coordination": c,
                                                                                       "error_signal": es}, 21),
        "brain::InteroceptiveState::anxiety_contribution": (lambda bp, pe, ia: {"prediction_error": pe}, 26),
        "chronobiology::CircadianState::serotonin_photoperiod_modifier": (lambda p: {"photoperiod_hours": p}, 27),
    }
    base = {name: 0.5 for name, _, _ in FIELDS}
    base["stage"] = 0.0
    n = bad = 0
    for name in ("regions", "brain", "chronobiology"):
        for line in (pathlib.Path(root) / "tests" / "golden" / f"{name}.tsv").read_text(encoding="utf-8").splitlines():
            c = line.split("\t")
            if c[0] not in methods or c[3].startswith("E:"):
                continue
            make, k = methods[c[0]]
            ins = [fl(t) for t in c[2].split()]
            s = dict(base)
            s.update(make(*ins))
            want = fl(c[3].split()[0])
            got = effect(s, 64)[k]
            n += 1
            if G.T64.bits(got) != G.T64.bits(want) and not (got != got and want != want):
                bad += 1
                print(f"f3_neuroscience --xcheck: {c[0]} {ins}: {got!r}, mastishk {want!r}")
    print(f"f3_neuroscience --xcheck: {n} of mastishk 2.0.2's rows of nine methods, {bad} differ")
    return bad


def main(argv):
    mode = argv[1] if len(argv) > 1 else "--report"
    if mode == "--self-test":
        bad = self_test()
        if not bad:
            print("f3_neuroscience --self-test: ok")
        return 1 if bad else 0
    if mode == "--xcheck" and len(argv) == 3:
        return 1 if xcheck(argv[2]) else 0
    if self_test():
        return 1
    text = "\n".join(report()) + "\n"
    if mode == "--report":
        sys.stdout.write(text)
        return 0
    if mode == "--record":
        EXPECTED.write_text(text, encoding="utf-8")
        print(f"f3_neuroscience --record: wrote {os.path.relpath(EXPECTED)}")
        return 0
    if mode == "--check":
        want = EXPECTED.read_text(encoding="utf-8") if EXPECTED.exists() else ""
        if text != want:
            print(f"f3_neuroscience --check: the report is not {os.path.relpath(EXPECTED)}'s: rerun --record after "
                  f"reviewing it")
            return 1
        print(text.rstrip().splitlines()[-1].replace("--report", "--check"))
        return 0
    print(__doc__.split("\n\n")[1])
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
