"""Probe P7's recording driver (port plan §5 step 9, §9, §11; port-parity.md §14.14): the cost table, by hand.

    python3 -I -B scripts/p7_cost.py --record [options]   # the record: this host's x86_64 ELF and the pi's aarch64
    python3 -I -B scripts/p7_cost.py --dry-run [options]  # the same procedure, 3 rounds a process, the quiet checks
                                                          # reported and never enforced, the table marked a dry run
    python3 -I -B scripts/p7_cost.py --check              # builds the timing variant, runs it small (x86_64 ELF here,
                                                          # aarch64 under qemu, bits only) and holds its hashes
    python3 -I -B scripts/p7_cost.py --self-test          # no build: the readers, checks, aggregation, table and whole
                                                          # records on canned text, then each mutant of this file
  options: --cpu N (this host's CPU, default 10) --pi-cpu N (default 3) --runs N (processes a target, default 3,
           at least 3) --rounds N (a process's rounds, default 11; --dry-run 3) --cool S (idle seconds before each
           process, default 10; --dry-run 2) --temp-max C (this host's Tctl bar, default 55; 0 for none) --noisy
           (record although a quiet check fails, the table marked) --no-pi (this host only; the table marks aarch64
           not recorded) --pi HOST (default pi)

Speed is measured, never gated (CLAUDE.md, plan §9): no gate runs --record or --dry-run, and nothing here compares a
time with a bar but the spread. What the driver does:
- **Builds** scripts/probes/p7_cost.cyr with `-D P7_TIME` for x86_64 ELF and for aarch64 (cyrius build, the
  environment's CYRIUS_* and BHAVA_PROBE* names removed as run.sh removes them, CYRIUS_HOME kept), each warning-free,
  into build/p7/rec/.
- **Costs come from real hardware only:** x86_64 ELF on this host, and aarch64 on the pi (`ssh pi`, user runner),
  through one ssh connection held for the whole record (each new login starts the user's session services there) and
  left 15 s to settle: the aarch64 binary is copied to a fresh `mktemp -d /tmp/bhava-p7.XXXXXX` there and run. The
  directory and the connection are removed after the processes, and after a failure, an exception, Ctrl-C (SIGINT),
  SIGTERM or SIGHUP: for --record and --dry-run main() makes the last two raise SystemExit(128 + the signal's number),
  so the clean-up runs where Python's default would end the process without it (a failed copy, an interrupt during the
  settle and a SIGTERM or SIGHUP during a process included: the self-test drives each). SIGKILL leaves both, the
  connection for its ControlPersist of 30 min. A pi process already running runs on to its end in the removed directory
  (seen after a SIGTERM and a SIGHUP in dry runs). Nothing is installed. PE under wine and aarch64 under qemu-aarch64
  carry P7's bits (run.sh, and --check here), never a cost: no path here times them, and a run whose target line names
  PE is refused.
- **Interleaved processes:** a warm-up process on each target (verified, not aggregated), then --runs processes on
  each, alternating this host and the pi (elf, pi, elf, pi, …), each pinned (`taskset -c`) to one CPU and preceded by
  --cool idle seconds and the quiet check. Each process runs every row --rounds times, round r starting at row
  52·r / R rounded down, so the starts spread over the round (the probe's header).
- **The quiet check** (exit 3 unless --noisy; reported only under --dry-run), on each machine before each process:
  the 1-minute load average below 1.0, on the pi waited for up to 120 s after the cool-down, read every 5 s through
  the held connection (one pi process of 75 s took the pi's load from 0.09 to 0.74, and 29 s later, when the pi's
  next check would come, it still read 0.45); no process whose name (/proc/<pid>/comm, never its argv: `pgrep -f
  Runner.Worker` matches the shell running it) is the Actions runner's job worker, Runner.Worker, or a build or
  emulator (cyrius, cycc*, cc5*, qemu-*, wine*; the editor's idle cyrius-lsp is none); the pinned CPU and its SMT
  siblings (thread_siblings_list) each at least 95% idle over 2 s of /proc/stat; and this host's k10temp Tctl at
  most --temp-max (55 °C), waited for up to 120 s after the cool-down (a dry run measured every row of a process 5%
  slower at 75.9 °C than the next two at 42 and 40 °C). A dry run waits for neither. The load before and after, the
  temperature and the clock of each process are recorded.
- **Every process's bits are checked:** each row's hash of its plain pass (H1) and of its first timed window (W, over
  the calls bench.cyr booked for it, which the row's line prints) must be the reference's (scripts/probes/p7_cost.py's
  words: MPFR's correctly rounded results), every round's W and booked calls the first's; a row whose bits are no
  reference's (the builtins, ganita's pow, the clock) must give the same H1 and W in every process of its target (the
  clock's excepted). So the timed rows computed the right results, and a per-call time divides by the calls the
  hashed loop made. This is not a second correctness gate beside cr_verify.py and P2: it holds only what is timed.
- **Aggregation** (plan §9's minimum of three): a row's figure on a target is the minimum over its processes of the
  process's median over rounds; its spread is (max − min) / min of those medians. A spread above 5% or any window
  that did not resolve (bench.cyr's bar: 100 times one clock read plus one tick) makes the run exit 1: re-run.
- **The table** (Markdown, on stdout and in build/p7/record-<UTC stamp>.md or dry-<stamp>.md): each row's ns a call
  on each target with its spread; sharira's P9 figures for the eight and the builtins (ADR 010's table, cited
  constants: sharira's repository is never read); the ratio to its comparator row; and, where a Rust 2.1.0 bench
  times the call site's whole function, its figure from the recorded run `rustsrc.bench_run('2026-12-04T19:42:37Z')`
  (the spec record, D17: no new reader of rust-old/, which is never compiled or run).
- **The self-test** runs the readers, checks, aggregation and table on canned text, then whole records through a fake
  World (every command answered from canned text: no build, no process, no ssh, no sleep), checking the procedure:
  the order, the pinning, the cool-down and the quiet check before each process, the temperature wait, the pi's load
  wait, the warm-up verified and left out, a wrong hash refused, the pi's directory and connection removed on success,
  on a failed copy, on an interrupt and on a SIGTERM or SIGHUP delivered through main()'s handlers; then each mutant
  of this file (MUTANTS), every one caught.
Exit status: 0 recorded; 1 a check failed (hashes, spread, an unresolved window, a build); 2 usage or setup (no ssh to
the pi, a tool missing); 3 the host or the pi was not quiet; 143 or 129 (128 + the signal's number) when SIGTERM or
SIGHUP ended a --record or --dry-run, after the clean-up. Everything it writes is under build/p7/ (the self-test's
fake records under a temporary directory it removes). Python standard library only (the reference imports mpfr_ref
and text_ref). Nothing here compiles or runs Rust (ADR 008).
"""
import datetime
import importlib.util
import os
import re
import shlex
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROBE = "scripts/probes/p7_cost.cyr"
REFPATH = ROOT / "scripts" / "probes" / "p7_cost.py"
OUT = ROOT / "build" / "p7"
NROWS = 52
SPREAD = 0.05            # the spread bar: (max − min) / min of a row's process medians
LOAD_BAR = 1.0           # the 1-minute load average must be below this
IDLE_BAR = 0.95          # the pinned CPU and its siblings: idle share of 2 s of /proc/stat
TEMP_MAX = 55.0          # this host's Tctl (°C) before a process, waited for up to TEMP_WAIT s (--temp-max)
TEMP_WAIT = 120
LOAD_WAIT = 120          # the pi's 1-minute load before a process: waited for up to LOAD_WAIT s, read every LOAD_POLL s
LOAD_POLL = 5
PI_SETTLE = 15           # seconds after the pi's connection opens (its login's session services settle)
CAUGHT_SIGNALS = (signal.SIGTERM, signal.SIGHUP)   # --record and --dry-run: each raises SystemExit(128 + its number)
BUSY_COMMS = ("Runner.Worker", "cyrius")                          # exact names (not the editor's cyrius-lsp)
BUSY_PREFIXES = ("cycc", "cc5", "qemu-", "wine")                   # prefixes (cycc_aarch64, wineserver, …)
COST_TARGETS = ("x86_64-elf", "aarch64")                           # the only targets a time is read from
RUST_RUN = "2026-12-04T19:42:37Z"
BUILD_TIMEOUT = 300
RUN_TIMEOUT = 900
SSH = ("ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10")
PI_DIR = re.compile(r"^/tmp/bhava-p7\.[A-Za-z0-9]{6}$")

# sharira's P9 (its M0 part 3, 2026-12-02, cyrius 6.7.18, x86_64, one pinned core, 1,024 arguments: ADR 010's
# table, from sharira's docs/development/port-parity.md §6), ns a call.
SHARIRA_P9 = {"P7-02.01": 72, "P7-02.02": 88, "P7-02.03": 154, "P7-02.04": 45, "P7-02.05": 53, "P7-02.06": 133,
              "P7-02.07": 83, "P7-02.08": 87, "P7-03.01": 20, "P7-03.02": 22, "P7-03.04": 35, "P7-03.05": 37}

# Each row's comparator: the row it is read against in the table's ratio column.
AGAINST = {"P7-02.01": "P7-02.04", "P7-02.02": "P7-02.05", "P7-02.03": "P7-02.06", "P7-02.04": "P7-03.01",
           "P7-02.05": "P7-03.02", "P7-02.06": "P7-03.06", "P7-02.07": "P7-03.04", "P7-02.08": "P7-03.05",
           "P7-03.07": "P7-02.01", "P7-03.08": "P7-02.02", "P7-03.09": "P7-02.03", "P7-04.01": "P7-02.04",
           "P7-04.02": "P7-02.05", "P7-04.03": "P7-02.06", "P7-04.04": "P7-02.07", "P7-04.05": "P7-02.08",
           "P7-04.06": "P7-02.01", "P7-04.07": "P7-02.02", "P7-04.08": "P7-02.03", "P7-05.01": "P7-02.06",
           "P7-05.02": "P7-02.06", "P7-05.03": "P7-02.07", "P7-05.04": "P7-02.07", "P7-05.05": "P7-02.08",
           "P7-05.06": "P7-02.08", "P7-05.07": "P7-02.04", "P7-05.08": "P7-02.04", "P7-05.09": "P7-02.04",
           "P7-05.10": "P7-02.01", "P7-05.11": "P7-02.01", "P7-05.12": "P7-02.02", "P7-05.13": "P7-02.05",
           "P7-05.14": "P7-02.05", "P7-05.15": "P7-02.03", "P7-05.16": "P7-02.03", "P7-06.06": "P7-06.05"}

# The Rust 2.1.0 bench that times each call site's whole function (indicative: plan §11).
RUST_BENCH = {"P7-05.01": "mood/apply_decay", "P7-05.02": "mood/apply_decay", "P7-05.03": "rhythm/ultradian_modulate",
              "P7-05.04": "rhythm/biorhythm_modulate", "P7-05.05": "circadian/alertness",
              "P7-05.06": "rhythm/seasonal_modulate", "P7-05.07": "curves/exponential_decay",
              "P7-05.08": "curves/logistic_evaluate", "P7-05.09": "microbiology/contagion_avoidance",
              "P7-05.10": "energy/performance", "P7-05.11": "physiology/arousal_from_gait",
              "P7-05.15": "environment/wind_chill", "P7-06.01": "mood/stimulate",
              "P7-06.02": "serde/emotional_state_deserialize"}

# Rows whose cost the table also gives a byte: the JSON text's 355 bytes, the builders' 64 and 256, strlen's 64.
PER_BYTE = {"P7-06.02": 355, "P7-06.05": 64, "P7-06.06": 256, "P7-06.07": 64}
CLOCK_ROW = "P7-06.01"


class Problem(Exception):
    """A check that failed; code is the exit status it asks for."""

    def __init__(self, msg, code=1):
        super().__init__(msg)
        self.code = code


class World:
    """What the procedure does to the machines: runs a command, sleeps, reads the clock and this host's Tctl, says the
    table; out is the directory it writes under. The self-test hands record() a FakeWorld, which answers from canned
    text."""

    def __init__(self, out=OUT):
        self.out = out

    def run(self, cmd, **kw):
        return subprocess.run(cmd, **kw)

    def sleep(self, s):
        time.sleep(s)

    def now(self):
        return time.time()

    def temp(self):
        return temp_local()

    def say(self, text):
        print(text, end="")


def rel(path):
    """path relative to the repository when it lies under it, else whole."""
    try:
        return str(Path(path).relative_to(ROOT))
    except ValueError:
        return str(path)


# ── the reference ──

def load_reference():
    """scripts/probes/p7_cost.py, imported once by its path (its name is the driver's too)."""
    if "p7_cost_reference" not in sys.modules:
        spec = importlib.util.spec_from_file_location("p7_cost_reference", REFPATH)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        sys.modules["p7_cost_reference"] = mod
    return sys.modules["p7_cost_reference"]


# ── the timing build's output ──

ROW_LINE = re.compile(r"^(P7-0[1-6]\.\d\d) (.+) = (\d+) (\d+) (\d+) (\d+) (\d+) 0x([0-9a-f]{16}) 0x([0-9a-f]{16}) "
                      r"(\d+)$")


def parse_run(text):
    """The timing build's output: {'target', 'read', 'tick', 'rounds', 'scale', 'rows': {id: {...}}, 'order'}.
    Refuses a cut, malformed, repeated or unordered output, a target no cost is read from, and a row count other
    than NROWS."""
    lines = text.replace("\r", "").split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    out = {"rows": {}, "order": []}
    head = {}
    for ln in lines:
        if ln.startswith("P7-T "):
            m = re.fullmatch(r"P7-T (target|clock \[read ns, tick ns\]|rounds \[rounds, scale\]|rows) = (.+)", ln)
            if not m:
                raise Problem(f"a malformed line: {ln!r}")
            key = m.group(1).split()[0]
            if key in head:
                raise Problem(f"`P7-T {key}` twice")
            head[key] = m.group(2)
            continue
        m = ROW_LINE.match(ln)
        if not m:
            raise Problem(f"a malformed line: {ln!r}")
        if "rows" in head:
            raise Problem(f"a row after `P7-T rows`: {ln!r}")
        rid = m.group(1)
        if rid in out["rows"]:
            raise Problem(f"{rid} twice")
        if out["order"] and rid <= out["order"][-1]:
            raise Problem(f"{rid} out of order")
        calls, lo, med, hi, unres = (int(m.group(k)) for k in range(3, 8))
        out["rows"][rid] = {"label": m.group(2), "calls": calls, "min": lo, "med": med, "max": hi, "unres": unres,
                            "h1": int(m.group(8), 16), "w": int(m.group(9), 16), "wdiff": int(m.group(10))}
        out["order"].append(rid)
    for key in ("target", "clock", "rounds", "rows"):
        if key not in head:
            raise Problem(f"no `P7-T {key}` line (a run cut short)")
    if head["target"] not in COST_TARGETS:
        raise Problem(f"target {head['target']}: no cost is read from it (PE and qemu carry bits only)")
    out["target"] = head["target"]
    out["read"], out["tick"] = (int(v) for v in head["clock"].split())
    out["rounds"], out["scale"] = (int(v) for v in head["rounds"].split())
    if head["rows"] != str(NROWS) or len(out["rows"]) != NROWS:
        raise Problem(f"{len(out['rows'])} rows (`P7-T rows = {head['rows']}`); the probe has {NROWS}")
    return out


def verify_run(run, ref, rounds=None, scale=None):
    """Holds one process's rows to the reference: the labels and ids; for each hashed row H1 (its plain pass, the
    probe's n calls) and W (one timed window's calls) the reference's hashes; every round's W the first's (the clock
    excepted). Returns the problems (empty when it holds)."""
    bad = []
    if rounds is not None and run["rounds"] != rounds:
        bad.append(f"{run['rounds']} rounds, {rounds} asked")
    if scale is not None and run["scale"] != scale:
        bad.append(f"scale {run['scale']}, {scale} asked")
    ids = [r.id for r in ref]
    if run["order"] != ids:
        bad.append("the rows are not the reference's, in its order")
        return bad
    for r in ref:
        row = run["rows"][r.id]
        if row["label"] != r.label:
            bad.append(f"{r.id}: label {row['label']!r}, the reference's {r.label!r}")
        if row["unres"] < 0 or row["min"] > row["med"] or row["med"] > row["max"]:
            bad.append(f"{r.id}: min, median and max out of order")
        if r.id != CLOCK_ROW and row["wdiff"] != 0:
            bad.append(f"{r.id}: {row['wdiff']} rounds' window hash differs from the first's")
        if r.words is None:
            continue
        if row["h1"] != ref_hash(r, r.n):
            bad.append(f"{r.id}: H1 0x{row['h1']:016x}, the reference's 0x{ref_hash(r, r.n):016x}")
        if row["w"] != ref_hash(r, row["calls"]):
            bad.append(f"{r.id}: W 0x{row['w']:016x}, the reference's 0x{ref_hash(r, row['calls']):016x}")
    return bad


_HASHES = {}


def ref_hash(r, n):
    """The reference's hash of n calls of row r (cached: a window's is up to 131,072 steps)."""
    key = (r.id, n)
    if key not in _HASHES:
        mod = sys.modules.get("p7_cost_reference")
        _HASHES[key] = mod.hash_words(r.words, n)
    return _HASHES[key]


def consistent(runs, ref):
    """Rows no reference holds (the builtins, ganita's pow, the clock) must give the same H1 and W in every process
    of a target (the clock's W and H1 excepted). Returns the problems."""
    bad = []
    for r in ref:
        if r.words is not None or r.id == CLOCK_ROW:
            continue
        seen = {(p["rows"][r.id]["h1"], p["rows"][r.id]["w"]) for p in runs}
        if len(seen) != 1:
            bad.append(f"{r.id}: {len(seen)} different hashes across the target's processes")
    return bad


def aggregate(runs):
    """{id: (min of the process medians, spread, unresolved windows, the medians)} over one target's processes (ps)."""
    out = {}
    for rid in runs[0]["order"]:
        meds = [p["rows"][rid]["med"] for p in runs]
        lo = min(meds)
        spread = (max(meds) - lo) / lo if lo > 0 else float("inf")
        unres = sum(p["rows"][rid]["unres"] for p in runs)
        out[rid] = (lo, spread, unres, meds)
    return out


def refusals(agg, target):
    """The rows that make a record re-run: a spread above SPREAD, a window that did not resolve."""
    bad = []
    for rid, (_, spread, unres, meds) in agg.items():
        if unres:
            bad.append(f"{target} {rid}: {unres} window(s) did not resolve")
        if spread > SPREAD:
            bad.append(f"{target} {rid}: spread {spread * 100:.1f}% over {SPREAD * 100:.0f}% (medians "
                       f"{', '.join(f'{m / 1000:.1f}' for m in meds)} ns)")
    return bad


# ── the quiet check ──

def parse_loadavg(text):
    f = text.split()
    if len(f) < 3:
        raise Problem(f"/proc/loadavg: {text!r}", 2)
    return float(f[0]), float(f[1]), float(f[2])


def parse_stat(text):
    """{cpu number: (idle + iowait, total)} from /proc/stat's cpuN lines."""
    out = {}
    for ln in text.splitlines():
        m = re.match(r"^cpu(\d+) (.+)$", ln)
        if m:
            v = [int(x) for x in m.group(2).split()]
            out[int(m.group(1))] = (v[3] + (v[4] if len(v) > 4 else 0), sum(v[:8]))
    if not out:
        raise Problem("/proc/stat: no cpuN line", 2)
    return out


def idle_share(a, b, cpu):
    """CPU cpu's idle share between two /proc/stat readings (1.0 when no tick passed)."""
    if cpu not in a or cpu not in b:
        raise Problem(f"/proc/stat has no cpu{cpu}", 2)
    di = b[cpu][0] - a[cpu][0]
    dt = b[cpu][1] - a[cpu][1]
    return 1.0 if dt <= 0 else di / dt


def parse_siblings(text):
    """thread_siblings_list ('10-11', '10,11', '3') as a sorted list of CPU numbers."""
    out = set()
    for part in text.strip().split(","):
        if "-" in part:
            a, b = part.split("-")
            out.update(range(int(a), int(b) + 1))
        elif part:
            out.add(int(part))
    if not out:
        raise Problem(f"thread_siblings_list: {text!r}", 2)
    return sorted(out)


def parse_comms(text):
    """[(pid, comm)] from lines `<pid> <comm>` (a comm may hold spaces)."""
    out = []
    for ln in text.splitlines():
        f = ln.split(" ", 1)
        if len(f) == 2 and f[0].isdigit():
            out.append((int(f[0]), f[1]))
    return out


def busy(procs):
    """The processes that make a machine not quiet, by their names (/proc/<pid>/comm) alone: never an argv, which a
    shell or a pgrep naming Runner.Worker would match itself."""
    out = []
    for pid, comm in procs:
        if comm in BUSY_COMMS or any(comm.startswith(p) for p in BUSY_PREFIXES):
            out.append((pid, comm))
    return out


def quiet_verdict(load, stat_a, stat_b, cpus, procs, temp=None, temp_max=None):
    """(quiet, reasons, idle shares) for one machine; temp_max (°C) is checked when given."""
    reasons = []
    if temp_max is not None and temp is not None and temp > temp_max:
        reasons.append(f"{temp:.1f} °C (bar {temp_max} °C)")
    if load[0] >= LOAD_BAR:
        reasons.append(f"load average {load[0]:.2f} (bar {LOAD_BAR})")
    shares = {c: idle_share(stat_a, stat_b, c) for c in cpus}
    for c, s in shares.items():
        if s < IDLE_BAR:
            reasons.append(f"cpu{c} {s * 100:.1f}% idle (bar {IDLE_BAR * 100:.0f}%)")
    for pid, comm in busy(procs):
        reasons.append(f"process {pid} {comm}")
    return (not reasons), reasons, shares


# The facts read on a machine, local or the pi: one shell text, its sections separated by `==` lines.
PROBE_SH = (
    "cat /proc/loadavg; echo ==; "
    "for p in /proc/[0-9]*; do read -r c < $p/comm 2>/dev/null && echo \"${p#/proc/} $c\"; done; echo ==; "
    "cat /proc/stat; echo ==; cat /sys/devices/system/cpu/cpu{cpu}/topology/thread_siblings_list; echo ==; sleep 2; "
    "cat /proc/stat; echo ==; cat /sys/devices/system/clocksource/clocksource0/current_clocksource; echo ==; "
    "for f in scaling_driver scaling_governor energy_performance_preference scaling_cur_freq; do "
    "printf '%s=%s\\n' $f \"$(cat /sys/devices/system/cpu/cpu{cpu}/cpufreq/$f 2>/dev/null)\"; done; echo ==; "
    "for h in /sys/class/hwmon/hwmon*; do [ \"$(cat $h/name 2>/dev/null)\" = k10temp ] && cat $h/temp1_input; done; "
    "cat /sys/class/thermal/thermal_zone0/temp 2>/dev/null; echo ==; cat /proc/loadavg")


def parse_facts(text, cpu):
    """The PROBE_SH output: load, processes, the two stat readings 2 s apart (the listing before the first, so its
    reads fall outside the idle window), siblings, clocksource, cpufreq, temperature (m°C, the first found), load
    after."""
    sec = text.split("\n==\n")
    if len(sec) != 9:
        raise Problem(f"the machine's facts: {len(sec)} sections, 9 expected", 2)
    freq = dict(ln.split("=", 1) for ln in sec[6].splitlines() if "=" in ln)
    temps = [int(t) for t in sec[7].split() if t.lstrip("-").isdigit()]
    return {"load": parse_loadavg(sec[0]), "procs": parse_comms(sec[1]), "stat_a": parse_stat(sec[2]),
            "cpus": parse_siblings(sec[3]), "stat_b": parse_stat(sec[4]), "clocksource": sec[5].strip(),
            "freq": freq, "temp": temps[0] / 1000.0 if temps else None, "load_after": parse_loadavg(sec[8])}


def temp_local():
    """This host's k10temp Tctl (°C), or None."""
    for h in sorted(Path("/sys/class/hwmon").glob("hwmon*")):
        try:
            if (h / "name").read_text().strip() == "k10temp":
                return int((h / "temp1_input").read_text()) / 1000.0
        except (OSError, ValueError):
            continue
    return None


def facts_local(w, cpu):
    r = w.run(["sh", "-c", PROBE_SH.replace("{cpu}", str(int(cpu)))], capture_output=True, text=True, timeout=60)
    return parse_facts(r.stdout, cpu)


def facts_pi(pi, cpu):
    r = pi.w.run([*pi.ssh, pi.host, PROBE_SH.replace("{cpu}", str(int(cpu)))], capture_output=True, text=True,
                 timeout=60)
    if r.returncode != 0 and not r.stdout:
        raise Problem(f"ssh {pi.host}: {r.stderr.strip()[:200]}", 2)
    return parse_facts(r.stdout, cpu)


# ── builds and processes ──

def build_env():
    """The environment for the builds: this one, less every CYRIUS_* name but CYRIUS_HOME and every BHAVA_PROBE* name
    in any case, as run.sh clears them."""
    return {k: v for k, v in os.environ.items()
            if not ((k.startswith("CYRIUS_") and k != "CYRIUS_HOME") or k.upper().startswith("BHAVA_PROBE"))}


def build(w, target, out):
    flag = ["--aarch64"] if target == "aarch64" else []
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists():
        out.unlink()
    r = w.run(["cyrius", "build", *flag, "-D", "P7_TIME", PROBE, str(out)], cwd=ROOT, env=build_env(),
              capture_output=True, text=True, timeout=BUILD_TIMEOUT)
    log = r.stdout + r.stderr
    (out.parent / (out.name + ".build")).write_text(log)
    warns = [ln for ln in log.splitlines() if "warning" in ln]
    if r.returncode != 0 or not out.exists():
        raise Problem(f"the {target} timing build failed ({out}.build)")
    if warns:
        raise Problem(f"the {target} timing build printed {len(warns)} warning line(s): {warns[0][:160]}")


def run_env(rounds, scale):
    return {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "BHAVA_P7_ROUNDS": str(rounds),
            "BHAVA_P7_SCALE": str(scale)}


def pin_prefix(cpu):
    """The command words before a timed process: `taskset -c <cpu>` (none for --check's untimed runs)."""
    return ["taskset", "-c", str(int(cpu))] if cpu is not None else []


def run_local(w, binary, cpu, rounds, scale, runner=()):
    cmd = pin_prefix(cpu) + list(runner) + [str(binary)]
    r = w.run(cmd, env=run_env(rounds, scale), capture_output=True, text=True, timeout=RUN_TIMEOUT)
    if r.returncode != 0:
        raise Problem(f"{binary} exited {r.returncode}: {r.stdout[-200:]}{r.stderr[-200:]}")
    return r.stdout


class Pi:
    """The pi: one ssh connection held for the whole record (a ControlMaster socket under build/p7/; each new login
    starts the runner user's session services there, which took cpu3 to 36% idle before a dry run's process, where
    through one held connection all four CPUs read 99-100% idle), settled PI_SETTLE s, and the aarch64 binary in a
    fresh temp directory. load() reads the pi's 1-minute load through the connection. close() removes the directory,
    then the connection, and never raises; the constructor calls it on any failure or interrupt after it starts the
    connection, since its caller never holds a half-made Pi."""

    def __init__(self, w, host, binary):
        self.w, self.host, self.dir, self.master = w, host, None, False
        w.out.mkdir(parents=True, exist_ok=True)
        self.cp = str(w.out / "cm-%C")
        self.ssh = (*SSH, "-o", "ControlMaster=no", "-o", f"ControlPath={self.cp}")
        try:
            self.master = True          # from here close() sends `-O exit` (harmless when no master answers)
            r = w.run([*SSH, "-o", "ControlMaster=yes", "-o", f"ControlPath={self.cp}", "-o", "ControlPersist=1800",
                       "-fN", host], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                      timeout=60)
            if r.returncode != 0:
                raise Problem(f"ssh {host}: no connection (ControlMaster)", 2)
            w.sleep(PI_SETTLE)
            r = w.run([*self.ssh, host, "mktemp -d /tmp/bhava-p7.XXXXXX"], capture_output=True, text=True, timeout=60)
            d = r.stdout.strip()
            if r.returncode != 0 or not PI_DIR.match(d):
                raise Problem(f"ssh {host}: mktemp gave {d!r} ({r.stderr.strip()[:200]})", 2)
            self.dir = d
            with open(binary, "rb") as f:
                r = w.run([*self.ssh, host, f"cat > {d}/p7 && chmod 700 {d}/p7"], stdin=f, capture_output=True,
                          timeout=120)
            if r.returncode != 0:
                raise Problem(f"ssh {host}: copying the binary failed", 2)
        except BaseException:
            self.close()
            raise

    def run(self, cpu, rounds, scale):
        pin = " ".join(pin_prefix(cpu))
        cmd = (f"cd {self.dir} && env -i PATH=/usr/bin:/bin BHAVA_P7_ROUNDS={int(rounds)} BHAVA_P7_SCALE={int(scale)} "
               f"{pin} ./p7")
        r = self.w.run([*self.ssh, self.host, cmd], capture_output=True, text=True, timeout=RUN_TIMEOUT)
        if r.returncode != 0:
            raise Problem(f"the pi's process exited {r.returncode}: {r.stdout[-200:]}{r.stderr[-200:]}")
        return r.stdout

    def load(self):
        """The pi's 1-minute load average, read through the held connection."""
        r = self.w.run([*self.ssh, self.host, "cat /proc/loadavg"], capture_output=True, text=True, timeout=60)
        if r.returncode != 0:
            raise Problem(f"ssh {self.host}: reading /proc/loadavg failed ({r.stderr.strip()[:200]})", 2)
        return parse_loadavg(r.stdout)[0]

    def _quietly(self, cmd):
        try:
            self.w.run(cmd, capture_output=True, timeout=60)
        except (OSError, subprocess.SubprocessError):
            pass

    def close(self):
        if self.dir and PI_DIR.match(self.dir):
            self._quietly([*self.ssh, self.host, f"rm -rf -- {shlex.quote(self.dir)}"])
            self.dir = None
        if self.master:
            self._quietly([*self.ssh, "-O", "exit", self.host])
            self.master = False


def host_info(w, pi=None):
    sh = ("grep -m1 'model name' /proc/cpuinfo | cut -d: -f2; cat /proc/device-tree/model 2>/dev/null | tr -d '\\0'; "
          "echo; uname -r")
    cmd = ["sh", "-c", sh] if pi is None else [*pi.ssh, pi.host, sh]
    r = w.run(cmd, capture_output=True, text=True, timeout=60)
    parts = [p.strip() for p in r.stdout.splitlines() if p.strip()]
    return ", ".join(parts)


def git_state(w):
    head = w.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout
    dirty = w.run(["git", "status", "--porcelain"], cwd=ROOT, capture_output=True, text=True).stdout
    return f"{head.strip()} ({'dirty' if dirty.strip() else 'clean'})"


def tool_version(w, cmd):
    r = w.run(cmd, capture_output=True, text=True)
    return (r.stdout or r.stderr).splitlines()[0].strip() if (r.stdout or r.stderr) else "?"


# ── the table ──

def rust_figures():
    """{bench id: ns} of 2.1.0's recorded run, through the spec record (rustsrc.bench_run is a recorded fact)."""
    sys.path.insert(0, str(ROOT / "scripts" / "oracle"))
    import rustsrc
    return {b: float(ns) for b, ns in rustsrc.bench_run(RUST_RUN)}


def fmt_ns(ps):
    ns = ps / 1000.0
    if ns >= 1000.0:
        return f"{ns:,.0f}"
    return f"{ns:.1f}"


def table(ref, aggs, rust):
    """The Markdown table: one line a row. aggs maps a target to its aggregate (or None: not recorded)."""
    elf, a64 = aggs.get("x86_64-elf"), aggs.get("aarch64")
    out = ["| id | row | x86_64 ELF ns | spread | aarch64 (pi) ns | spread | sharira P9 | against | Rust 2.1.0 |",
           "|---|---|---|---|---|---|---|---|---|"]
    for r in ref:
        cells = [r.id, r.label]
        for agg in (elf, a64):
            if agg is None:
                cells += ["—", "—"]
                continue
            ps, spread, _, _ = agg[r.id]
            txt = fmt_ns(ps)
            if r.id in PER_BYTE:
                txt += f" ({ps / 1000.0 / PER_BYTE[r.id]:.2f}/B)"
            cells += [txt, f"{spread * 100:.1f}%"]
        cells.append(str(SHARIRA_P9.get(r.id, "")))
        vs = AGAINST.get(r.id)
        if vs and elf is not None:
            cells.append(f"{elf[r.id][0] / elf[vs][0]:.2f}× {vs}")
        else:
            cells.append("")
        b = RUST_BENCH.get(r.id)
        cells.append(f"{rust[b]:g} ({b})" if b and b in rust else "")
        out.append("| " + " | ".join(cells) + " |")
    return out


# ── the procedure ──

def stamp():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def record(opts, w=None):
    """The record (or the dry run): builds, the pi's directory, the processes, the checks, the table. w is the World
    (a FakeWorld in the self-test)."""
    w = w or World()
    dry = opts["dry"]
    ref = ref_rows()
    rec = w.out / "rec"
    elf_bin, a64_bin = rec / "p7-elf", rec / "p7-aarch64"
    when = stamp()
    log = [f"# P7 {'dry run (not a record)' if dry else 'record'} {when}", ""]
    log.append(f"- tree: {git_state(w)}; {tool_version(w, ['cyrius', '--version'])}; driver "
               f"{' '.join(opts['argv'])}")
    build(w, "x86_64-elf", elf_bin)
    pi = None
    if opts["pi"]:
        build(w, "aarch64", a64_bin)
    log.append(f"- x86_64 ELF: {host_info(w)}, CPU {opts['cpu']}")
    if not opts["pi"]:
        log.append("- aarch64: not recorded (--no-pi)")
    runs = {"x86_64-elf": [], "aarch64": []}
    procs = []
    noisy = []
    try:
        if opts["pi"]:
            pi = Pi(w, opts["pi"], a64_bin)
            log.append(f"- aarch64: {opts['pi']} ({host_info(w, pi)}), CPU {opts['pi_cpu']}")
        order = [("x86_64-elf", 0)] + ([("aarch64", 0)] if pi else [])
        for k in range(1, opts["runs"] + 1):
            order += [("x86_64-elf", k)] + ([("aarch64", k)] if pi else [])
        for target, k in order:
            w.sleep(opts["cool"])
            tmax = opts["temp_max"] if target == "x86_64-elf" else None
            if tmax is not None and not dry:      # a dry run reports the temperature, never waits for it
                waited = 0
                while waited < TEMP_WAIT and (w.temp() or 0.0) > tmax:
                    w.sleep(2)
                    waited += 2
            if target == "aarch64" and not dry:   # the pi's previous process of about 75 s keeps its load up
                waited = 0
                while waited < LOAD_WAIT and pi.load() >= LOAD_BAR:
                    w.sleep(LOAD_POLL)
                    waited += LOAD_POLL
            f = facts_local(w, opts["cpu"]) if target == "x86_64-elf" else facts_pi(pi, opts["pi_cpu"])
            q, why, shares = quiet_verdict(f["load"], f["stat_a"], f["stat_b"], f["cpus"], f["procs"], f["temp"],
                                           tmax)
            if not q:
                noisy.append(f"{target} #{k}: " + "; ".join(why))
                if not dry and not opts["noisy"]:
                    raise Problem(f"not quiet: {noisy[-1]}", 3)
            t0 = w.now()
            if target == "x86_64-elf":
                text = run_local(w, elf_bin, opts["cpu"], opts["rounds"], 1)
            else:
                text = pi.run(opts["pi_cpu"], opts["rounds"], 1)
            secs = w.now() - t0
            run = parse_run(text)
            if run["target"] != target:
                raise Problem(f"a {target} process printed target {run['target']}")
            bad = verify_run(run, ref, opts["rounds"], 1)
            if bad:
                raise Problem(f"{target} #{k}: " + "; ".join(bad[:5]))
            if k > 0:
                runs[target].append(run)
            fq = f["freq"].get("scaling_cur_freq", "")
            temp = "" if f["temp"] is None else f"{f['temp']:.1f}"
            idle = " ".join(f"cpu{c} {s * 100:.0f}%" for c, s in shares.items())
            procs.append(f"| {target} | {'warm-up' if k == 0 else k} | {f['load'][0]:.2f} | {f['load_after'][0]:.2f} | "
                         f"{idle} | {temp} | {fq} | {f['clocksource']} | {run['read']} / {run['tick']} | {secs:.1f} | "
                         f"{'yes' if q else 'no'} |")
            if k == 0:
                gov = f["freq"]
                epp = gov.get("energy_performance_preference", "")
                log.append(f"  - {target}: clocksource {f['clocksource']}, cpufreq {gov.get('scaling_driver', '?')} "
                           f"{gov.get('scaling_governor', '?')}{' ' + epp if epp else ''}, "
                           f"CPU {opts['cpu'] if target == 'x86_64-elf' else opts['pi_cpu']} with siblings "
                           f"{f['cpus']}")
    finally:
        if pi is not None:
            pi.close()
    problems = []
    aggs = {}
    for target, rs in runs.items():
        if not rs:
            continue
        problems += [f"{target} {p}" for p in consistent(rs, ref)]
        aggs[target] = aggregate(rs)
        problems += refusals(aggs[target], target)
    log += ["", "| target | process | load before | load after | idle (2 s) | °C | kHz | clocksource | clock read / "
            "tick ns | s | quiet |", "|---|---|---|---|---|---|---|---|---|---|---|", *procs, ""]
    log += table(ref, aggs, rust_figures())
    log.append("")
    if noisy:
        log.append(f"- not quiet ({'reported only: a dry run' if dry else '--noisy: recorded anyway'}): "
                   + " / ".join(noisy))
    verdict = "re-run: " + "; ".join(problems) if problems else "every hash held; every spread within 5%"
    log.append(f"- verdict: {verdict}")
    text = "\n".join(log) + "\n"
    w.out.mkdir(parents=True, exist_ok=True)
    path = w.out / f"{'dry' if dry else 'record'}-{when}.md"
    path.write_text(text)
    w.say(text)
    w.say(f"p7_cost {'--dry-run' if dry else '--record'}: {'re-run' if problems else 'ok'}; written to {rel(path)}\n")
    return 1 if problems else 0


def check():
    """The timing build for x86_64 ELF and aarch64, warning-free; one small run of each (aarch64 under qemu: bits
    only), every row's hashes held to the reference."""
    w = World()
    ref = ref_rows()
    rec = OUT / "check"
    elf_bin, a64_bin = rec / "p7-elf", rec / "p7-aarch64"
    build(w, "x86_64-elf", elf_bin)
    build(w, "aarch64", a64_bin)
    done = []
    for target, binary, runner, scale in (("x86_64-elf", elf_bin, (), 16), ("aarch64", a64_bin, ("qemu-aarch64",), 64)):
        run = parse_run(run_local(w, binary, None, 1, scale, runner))
        bad = verify_run(run, ref, 1, scale)
        if run["target"] != target:
            bad.append(f"target {run['target']}")
        if bad:
            raise Problem(f"{target}: " + "; ".join(bad[:5]))
        done.append(target)
    held = sum(1 for r in ref if r.words is not None)
    print(f"p7_cost --check: ok ({NROWS} rows, {held} held to the reference: H1 and W on {' and '.join(done)}; "
          f"aarch64 under qemu, bits only)")
    return 0


# ── the command line ──

def parse_args(argv):
    opts = {"mode": None, "cpu": 10, "pi_cpu": 3, "runs": 3, "rounds": None, "cool": None, "noisy": False,
            "pi": "pi", "argv": argv, "temp_max": TEMP_MAX}
    it = iter(argv)
    for a in it:
        if a in ("--record", "--dry-run", "--check", "--self-test"):
            if opts["mode"]:
                raise Problem("one of --record, --dry-run, --check and --self-test", 2)
            opts["mode"] = a[2:]
        elif a in ("--cpu", "--pi-cpu", "--runs", "--rounds", "--cool"):
            v = next(it, None)
            if v is None or not v.isdigit():
                raise Problem(f"{a} takes a number", 2)
            opts[a[2:].replace("-", "_")] = int(v)
        elif a == "--pi":
            v = next(it, None)
            if not v or not re.fullmatch(r"[A-Za-z0-9._-]+", v):
                raise Problem("--pi takes a host name", 2)
            opts["pi"] = v
        elif a == "--temp-max":
            v = next(it, None)
            if v is None or not v.isdigit():
                raise Problem("--temp-max takes whole degrees, or 0 for none", 2)
            opts["temp_max"] = float(v) if int(v) > 0 else None
        elif a == "--no-pi":
            opts["pi"] = None
        elif a == "--noisy":
            opts["noisy"] = True
        else:
            raise Problem(f"unknown argument {a!r}", 2)
    if not opts["mode"]:
        raise Problem("usage: p7_cost.py --record | --dry-run | --check | --self-test [options] (its docstring)", 2)
    opts["dry"] = opts["mode"] == "dry-run"
    if opts["rounds"] is None:
        opts["rounds"] = 3 if opts["dry"] else 11
    if opts["cool"] is None:
        opts["cool"] = 2 if opts["dry"] else 10
    if opts["runs"] < 3 or not 1 <= opts["rounds"] <= 99:
        raise Problem("--runs is at least 3 (the minimum of three) and --rounds 1 to 99", 2)
    return opts


def on_signal(signum, frame):
    """SIGTERM's and SIGHUP's handler: an exit that unwinds, so record()'s `finally` and Pi's `except BaseException`
    remove the pi's directory and connection (Python's default ends the process without running either)."""
    raise SystemExit(128 + signum)


def catch_signals():
    for s in CAUGHT_SIGNALS:
        signal.signal(s, on_signal)


def main(argv, w=None):
    """The command line; w is the World record() is handed (a FakeWorld in the self-test, else the real one)."""
    try:
        opts = parse_args(argv)
        if opts["mode"] == "self-test":
            return self_test()
        if opts["mode"] == "check":
            return check()
        if opts["mode"] in ("record", "dry-run"):
            catch_signals()
        return record(opts, w)
    except Problem as e:
        print(f"p7_cost: {e}", file=sys.stderr)
        return e.code
    except subprocess.TimeoutExpired as e:
        print(f"p7_cost: timed out: {e.cmd}", file=sys.stderr)
        return 1


# ── the self-test ──

def _fake_run(ref, target="x86_64-elf", rounds=3, scale=64, med=1000, spread=None, cut=False):
    """A timing output built from the reference: every hash right, every time med ps (one row spread if asked)."""
    lines = [f"P7-T target = {target}", "P7-T clock [read ns, tick ns] = 1300 1400",
             f"P7-T rounds [rounds, scale] = {rounds} {scale}"]
    for r in ref:
        calls = 64
        h1 = ref_hash(r, r.n) if r.words is not None else 0x1234
        w = ref_hash(r, calls) if r.words is not None else 0x5678
        m = med if spread is None or spread[0] != r.id else spread[1]
        lines.append(f"{r.id} {r.label} = {calls} {m} {m} {m} 0 0x{h1:016x} 0x{w:016x} 0")
    if not cut:
        lines.append(f"P7-T rows = {len(ref)}")
    return "\n".join(lines) + "\n"


STAT_A = "cpu  1 2 3 4\ncpu10 100 0 0 1000 0 0 0 0 0 0\ncpu11 100 0 0 1000 0 0 0 0 0 0\n"
STAT_B = "cpu  1 2 3 4\ncpu10 101 0 0 1199 0 0 0 0 0 0\ncpu11 140 0 0 1160 0 0 0 0 0 0\n"
COMMS = "1 systemd\n1758 Runner.Listener\n2001 bash\n2002 python3\n2003 Web Content\n2004 cyrius-lsp\n"
# Two /proc/stat readings 2 s apart with cpu3, cpu10 and cpu11 wholly idle between them.
QUIET_A = "cpu  1 2 3 4\ncpu3 5 0 0 1000 0 0 0 0\ncpu10 5 0 0 1000 0 0 0 0\ncpu11 5 0 0 1000 0 0 0 0\n"
QUIET_B = "cpu  1 2 3 4\ncpu3 5 0 0 1200 0 0 0 0\ncpu10 5 0 0 1200 0 0 0 0\ncpu11 5 0 0 1200 0 0 0 0\n"
FAKE_DIR = "/tmp/bhava-p7.AbC123"


class FakeWorld(World):
    """The self-test's World: every command record() runs answered from canned text, every step logged in order as
    (kind, detail): ("build", target), ("facts", target), ("run", target, argv or remote command), ("sleep", s),
    ("temp", °C), ("pi-load", load), ("master",), ("copy",), ("rm", remote command), ("exit",). Nothing is built,
    run, slept or reached. temps: this host's Tctl readings in turn (then hot when hot is set, else 42 °C); load: the
    1-minute load this host reports, and the pi too unless pi_loads is given; pi_loads: the pi's 1-minute loads, one
    a read (its load wait's or its quiet check's), the last repeated; bad_h1: the (target, process) whose output
    carries one wrong H1; warm_med: the warm-ups' medians (ps; the others 1,000); copy_fails, interrupt: the pi's
    binary copy fails, an interrupt arrives in its settle; signal_in: a signal raised (signal.raise_signal) in the
    pi's warm-up process."""

    def __init__(self, ref, out, rounds, temps=(), hot=None, load=0.1, pi_loads=None, bad_h1=None, warm_med=1000,
                 copy_fails=False, interrupt=False, signal_in=None):
        super().__init__(out)
        self.ref, self.rounds, self.temps, self.hot, self.load = ref, rounds, list(temps), hot, load
        self.pi_loads = list(pi_loads) if pi_loads else [load]
        self.bad_h1, self.warm_med, self.copy_fails, self.interrupt = bad_h1, warm_med, copy_fails, interrupt
        self.signal_in = signal_in
        self.log, self.said, self.n = [], [], {"x86_64-elf": 0, "aarch64": 0}

    def pi_load(self):
        return self.pi_loads.pop(0) if len(self.pi_loads) > 1 else self.pi_loads[0]

    def sleep(self, s):
        self.log.append(("sleep", s))
        if self.interrupt and s == PI_SETTLE:
            raise KeyboardInterrupt

    def now(self):
        return 0.0

    def temp(self):
        t = self.temps.pop(0) if self.temps else (self.hot or 42.0)
        self.log.append(("temp", t))
        return t

    def say(self, text):
        self.said.append(text)

    def facts(self, target, cpu):
        self.log.append(("facts", target))
        sib = "10-11" if cpu == 10 else str(cpu)
        temp = str(int((self.hot or 42.0) * 1000)) if target == "x86_64-elf" else "50000"
        load = f"{self.load if target == 'x86_64-elf' else self.pi_load():.2f} 0.10 0.10 1/400 99"
        return "\n==\n".join([load, COMMS.rstrip("\n"), QUIET_A.rstrip("\n"), sib, QUIET_B.rstrip("\n"), "hpet",
                              "scaling_governor=powersave\nscaling_cur_freq=3200000", temp, load]) + "\n"

    def process(self, target, cmd):
        k = self.n[target]
        self.n[target] = k + 1
        self.log.append(("run", target, cmd))
        if self.signal_in is not None and target == "aarch64":
            sig, self.signal_in = self.signal_in, None
            signal.raise_signal(sig)              # its handler runs here, as a real one runs in subprocess.run
        text = _fake_run(self.ref, target, self.rounds, 1, self.warm_med if k == 0 else 1000)
        if self.bad_h1 == (target, k):
            held = next(r for r in self.ref if r.words is not None)
            text = text.replace(f"0x{ref_hash(held, held.n):016x}", "0x" + "0" * 16, 1)
        return text

    def run(self, cmd, **kw):
        cmd = list(cmd)

        def done(rc=0, out=""):
            return subprocess.CompletedProcess(cmd, rc, out, "")
        if cmd[:2] == ["cyrius", "build"]:
            self.log.append(("build", "aarch64" if "--aarch64" in cmd else "x86_64-elf"))
            Path(cmd[-1]).write_bytes(b"")
            return done(0, "OK\n")
        if cmd[:2] == ["cyrius", "--version"]:
            return done(0, "cyrius 6.7.18\n")
        if cmd[0] == "git":
            return done(0, "abc1234\n")
        if cmd[-1] == str(self.out / "rec" / "p7-elf"):
            return done(0, self.process("x86_64-elf", cmd))
        if cmd[:2] == ["sh", "-c"]:
            if cmd[2].startswith("cat /proc/loadavg"):
                return done(0, self.facts("x86_64-elf", int(re.search(r"cpu(\d+)/topology", cmd[2]).group(1))))
            return done(0, "AMD Fake 8-Core\n7.0.0\n")
        if cmd[0] == "ssh":
            remote = cmd[-1]
            if "-fN" in cmd:
                self.log.append(("master",))
                return done()
            if "-O" in cmd:
                self.log.append(("exit",))
                return done()
            if remote.startswith("mktemp -d /tmp/bhava-p7."):
                return done(0, FAKE_DIR + "\n")
            if remote.startswith(f"cat > {FAKE_DIR}/p7"):
                self.log.append(("copy",))
                return done(1 if self.copy_fails else 0)
            if remote.startswith("rm -rf -- "):
                self.log.append(("rm", remote))
                return done()
            if remote == "cat /proc/loadavg":
                v = self.pi_load()
                self.log.append(("pi-load", v))
                return done(0, f"{v:.2f} 0.10 0.10 1/400 99\n")
            if remote.startswith("cat /proc/loadavg"):
                return done(0, self.facts("aarch64", int(re.search(r"cpu(\d+)/topology", remote).group(1))))
            if remote.startswith(f"cd {FAKE_DIR} && "):
                return done(0, self.process("aarch64", remote))
            if remote.startswith("grep -m1"):
                return done(0, "Raspberry Pi 4 Model B Rev 1.5\n7.0.0-raspi\n")
        raise AssertionError(f"the fake World was asked {cmd}")


def fake_record(ref, dry=False, noisy=False, pi="pi", **world):
    """A whole --record (or --dry-run) through a FakeWorld in a temporary directory: (exit status, the world)."""
    opts = {"mode": "dry-run" if dry else "record", "dry": dry, "cpu": 10, "pi_cpu": 3, "runs": 3, "rounds": 3,
            "cool": 7, "noisy": noisy, "pi": pi, "argv": ["--self-test"], "temp_max": TEMP_MAX}
    with tempfile.TemporaryDirectory(prefix="p7-selftest-") as d:
        w = FakeWorld(ref, Path(d), opts["rounds"], **world)
        try:
            code = record(opts, w)
        except Problem as e:
            code = e.code
        except KeyboardInterrupt:
            code = "interrupted"
    return code, w


def signalled(ref, sig, mode):
    """A --record or --dry-run (mode) through main() and a FakeWorld that raises sig in the pi's warm-up: (exit status,
    the world).
    SIGTERM and SIGHUP are first given a stand-in that raises RuntimeError, so a main() that installs no handler fails
    the case instead of ending the self-test; the self-test's own handlers are restored after."""
    both = (signal.SIGTERM, signal.SIGHUP)
    saved = {s: signal.getsignal(s) for s in both}

    def stand_in(signum, frame):
        raise RuntimeError(f"signal {signum} reached no handler of main()'s")
    with tempfile.TemporaryDirectory(prefix="p7-selftest-") as d:
        w = FakeWorld(ref, Path(d), 3, signal_in=sig)
        try:
            for s in both:
                signal.signal(s, stand_in)
            code = main([f"--{mode}", "--cool", "7", "--rounds", "3"], w)   # the FakeWorld answers 3 rounds
        except SystemExit as e:
            code = e.code
        except RuntimeError:
            code = "no handler"
        finally:
            for s, h in saved.items():
                signal.signal(s, h)
    return code, w


def procedure(w):
    """The fake world's log as the steps a process takes: [(target, the steps since the previous run, argv)]."""
    out, since = [], []
    for e in w.log:
        if e[0] == "run":
            out.append((e[1], since, e[2]))
            since = []
        else:
            since.append(e)
    return out


def ref_rows():
    """The reference's rows, computed once (MPFR at every argument: about 0.4 s)."""
    mod = load_reference()
    if not hasattr(mod, "_rows_once"):
        mod._rows_once = mod.rows()
    return mod._rows_once


def cases():
    """The self-test's cases: (name, thunk returning True when the behaviour holds)."""
    ref = ref_rows()
    good = _fake_run(ref)
    c = []

    def refused(f):
        try:
            f()
        except Problem:
            return True
        return False

    c.append(("parse a whole run", lambda: parse_run(good)["rounds"] == 3 and len(parse_run(good)["rows"]) == NROWS))
    c.append(("refuse a run cut short", lambda: refused(lambda: parse_run(_fake_run(ref, cut=True)))))
    c.append(("refuse a PE target", lambda: refused(lambda: parse_run(_fake_run(ref, target="x86_64-pe")))))
    c.append(("refuse a malformed line", lambda: refused(lambda: parse_run(good.replace(" 0x", " 0X", 1)))))
    lines = good.splitlines()
    c.append(("refuse a repeated row", lambda: refused(lambda: parse_run("\n".join(lines[:4] + lines[3:]) + "\n"))))
    c.append(("refuse rows out of order",
              lambda: refused(lambda: parse_run("\n".join(lines[:3] + [lines[4], lines[3]] + lines[5:]) + "\n"))))
    c.append(("refuse a dropped row", lambda: refused(lambda: parse_run("\n".join(lines[:3] + lines[4:]) + "\n"))))
    c.append(("a right run verifies", lambda: verify_run(parse_run(good), ref, 3, 64) == []))
    held = next(r for r in ref if r.words is not None)
    bad_h1 = good.replace(f"0x{ref_hash(held, held.n):016x}", "0x" + "0" * 16, 1)
    c.append(("a wrong H1 fails", lambda: any("H1" in p for p in verify_run(parse_run(bad_h1), ref))))
    bad_w = good.replace(f"0x{ref_hash(held, 64):016x}", "0x" + "1" * 16, 1)
    c.append(("a wrong W fails", lambda: any(" W " in p for p in verify_run(parse_run(bad_w), ref))))
    bad_wd = good.replace(f"0x{ref_hash(held, 64):016x} 0\n", f"0x{ref_hash(held, 64):016x} 2\n", 1)
    c.append(("a round's W differing fails", lambda: any("rounds'" in p for p in verify_run(parse_run(bad_wd), ref))))
    clock_wd = re.sub(r"^(P7-06\.01 .* )0$", r"\g<1>10", good, flags=re.M)
    c.append(("the clock's W may differ", lambda: verify_run(parse_run(clock_wd), ref) == []))
    c.append(("the asked rounds are checked", lambda: verify_run(parse_run(good), ref, 11, 64) != []))
    bad_label = good.replace("_bhv_cr_expf, set S", "_bhv_cr_expf, set T", 1)
    c.append(("a changed label fails", lambda: any("label" in p for p in verify_run(parse_run(bad_label), ref))))
    a = parse_run(_fake_run(ref, med=1000))
    b = parse_run(_fake_run(ref, med=1040))
    d = parse_run(_fake_run(ref, med=1000, spread=("P7-02.04", 1200)))
    agg = aggregate([a, b, d])
    c.append(("the figure is the minimum of the medians", lambda: agg["P7-02.01"][0] == 1000))
    c.append(("the spread is (max - min) / min", lambda: abs(agg["P7-02.04"][1] - 0.2) < 1e-9))
    c.append(("4% spread passes, 20% is refused",
              lambda: refusals(aggregate([a, b]), "t") == [] and any("P7-02.04" in p for p in refusals(agg, "t"))))
    med_run = parse_run(good.replace(" = 64 1000 1000 1000 0 ", " = 64 500 1000 1500 0 ", 1))
    c.append(("the median, not the minimum, of a process", lambda: aggregate([med_run])[ref[0].id][0] == 1000))
    un = parse_run(good.replace(" = 64 1000 1000 1000 0 ", " = 64 1000 1000 1000 2 ", 1))
    c.append(("an unresolved window is refused", lambda: any("resolve" in p for p in refusals(aggregate([un]), "t"))))
    other = good.replace("0x0000000000005678", "0x0000000000005679", 1)
    c.append(("an unheld row differing across processes fails",
              lambda: consistent([parse_run(good), parse_run(other)], ref) != []))
    c.append(("the load average reads", lambda: parse_loadavg("0.52 0.40 0.30 1/400 99\n") == (0.52, 0.40, 0.30)))
    c.append(("siblings read three ways", lambda: parse_siblings("10-11\n") == [10, 11] and
              parse_siblings("10,11") == [10, 11] and parse_siblings("3\n") == [3]))
    sa, sb = parse_stat(STAT_A), parse_stat(STAT_B)
    c.append(("idle share", lambda: abs(idle_share(sa, sb, 10) - 199 / 200) < 1e-9 and
              abs(idle_share(sa, sb, 11) - 160 / 200) < 1e-9))
    procs = parse_comms(COMMS)
    c.append(("the listener, a shell, python, cyrius-lsp and a name with a space are not busy",
              lambda: busy(procs) == [] and (2003, "Web Content") in procs))
    c.append(("Runner.Worker, cyrius, cc5, cycc, qemu-aarch64 and wineserver are busy",
              lambda: len(busy(parse_comms("5 Runner.Worker\n6 cyrius\n7 cc5\n8 qemu-aarch64\n9 wineserver\n"
                                           "10 Runner.Listener\n11 cycc_aarch64\n12 cyrius-lsp\n"))) == 6))
    c.append(("quiet: low load, idle CPUs, no busy process",
              lambda: quiet_verdict((0.3, 0, 0), sa, parse_stat(STAT_A.replace("1000", "1000")), [10], procs)[0]))
    c.append(("not quiet: load at the bar", lambda: not quiet_verdict((1.0, 0, 0), sa, sb, [10], procs)[0]))
    c.append(("not quiet: a sibling 80% idle", lambda: not quiet_verdict((0.3, 0, 0), sa, sb, [10, 11], procs)[0]))
    c.append(("quiet: the pinned CPU alone 99.5% idle", lambda: quiet_verdict((0.3, 0, 0), sa, sb, [10], procs)[0]))
    c.append(("not quiet: above the temperature bar", lambda: not quiet_verdict((0.3, 0, 0), sa, sa, [10], procs,
                                                                               75.9, 55.0)[0] and
              quiet_verdict((0.3, 0, 0), sa, sa, [10], procs, 42.0, 55.0)[0] and
              quiet_verdict((0.3, 0, 0), sa, sa, [10], procs, 75.9, None)[0]))
    c.append(("not quiet: a busy process",
              lambda: not quiet_verdict((0.3, 0, 0), sa, sa, [10], parse_comms("5 Runner.Worker\n"))[0]))
    facts = "\n==\n".join(["0.10 0.1 0.1 1/1 1", COMMS.rstrip("\n"), STAT_A.rstrip("\n"), "10-11",
                           STAT_B.rstrip("\n"), "hpet", "scaling_governor=powersave\nscaling_cur_freq=3200000", "42625",
                           "0.12 0.1 0.1 1/1 1"])
    pf = parse_facts(facts + "\n", 10)
    c.append(("the machine's facts read", lambda: pf["cpus"] == [10, 11] and pf["temp"] == 42.625 and
              pf["clocksource"] == "hpet" and pf["load_after"][0] == 0.12 and len(pf["procs"]) == 6 and
              abs(idle_share(pf["stat_a"], pf["stat_b"], 11) - 0.8) < 1e-9))
    c.append(("the pi's temp dir is the only one removed",
              lambda: PI_DIR.match("/tmp/bhava-p7.Ab12Cd") and not PI_DIR.match("/tmp") and
              not PI_DIR.match("/tmp/bhava-p7.Ab12Cd/..") and not PI_DIR.match("/home/runner")))
    rust = rust_figures()
    c.append(("the Rust column comes from the spec record", lambda: rust.get("mood/apply_decay") == 50.841 and
              all(b in rust for b in RUST_BENCH.values())))
    tab = table(ref, {"x86_64-elf": agg}, rust)
    c.append(("the table has a line a row", lambda: len(tab) == NROWS + 2 and tab[2].startswith("| P7-01.01 |")))
    c.append(("the table's ratio and Rust columns", lambda: any("× P7-03.01" in t for t in tab) and
              any("50.841 (mood/apply_decay)" in t for t in tab)))
    c.append(("aarch64 not recorded shows as such", lambda: "| — | — |" in tab[3]))
    c.append(("the only cost targets", lambda: COST_TARGETS == ("x86_64-elf", "aarch64")))
    c.append(("a timed process is pinned", lambda: pin_prefix(3) == ["taskset", "-c", "3"] and pin_prefix(None) == []))
    # The procedure: whole records through a FakeWorld.
    code, w = fake_record(ref)
    steps = procedure(w)
    c.append(("a record exits 0 and says every hash held", lambda: code == 0 and
              any("- verdict: every hash held" in t for t in w.said)))
    c.append(("a record alternates the targets, warm-ups first", lambda: [t for t, _, _ in steps] ==
              ["x86_64-elf", "aarch64"] * 4))
    c.append(("every timed process is pinned", lambda: all(
        a[:4] == ["taskset", "-c", "10", str(w.out / "rec" / "p7-elf")] if t == "x86_64-elf"
        else a.endswith(" taskset -c 3 ./p7") for t, _, a in steps)))
    c.append(("each process follows its cool-down and its machine's quiet check", lambda: all(
        ("sleep", 7) in st and ("facts", t) in st and st.index(("sleep", 7)) < st.index(("facts", t))
        for t, st, _ in steps)))
    c.append(("the pi's directory, then its connection, are removed after the processes", lambda:
              w.log[-2:] == [("rm", f"rm -rf -- {FAKE_DIR}"), ("exit",)]))
    code_w, _ = fake_record(ref, warm_med=3000)
    c.append(("the warm-ups are left out of the figures", lambda: code_w == 0))
    code_wb, _ = fake_record(ref, bad_h1=("x86_64-elf", 0))
    c.append(("a warm-up's wrong H1 exits 1", lambda: code_wb == 1))
    code_b, w_b = fake_record(ref, bad_h1=("aarch64", 2))
    c.append(("a process's wrong H1 exits 1, the pi cleaned", lambda: code_b == 1 and
              w_b.log[-2:] == [("rm", f"rm -rf -- {FAKE_DIR}"), ("exit",)]))
    code_h, w_h = fake_record(ref, hot=70.0)
    c.append(("a hot host waits 120 s, then exits 3", lambda: code_h == 3 and
              sum(e[1] for e in w_h.log if e == ("sleep", 2)) == TEMP_WAIT))
    code_c, w_c = fake_record(ref, temps=[70.0, 70.0])
    c.append(("a host that cools in the wait is recorded", lambda: code_c == 0 and w_c.log.count(("sleep", 2)) == 2))
    code_q, _ = fake_record(ref, load=1.5)
    code_qd, w_qd = fake_record(ref, load=1.5, dry=True)
    code_qn, w_qn = fake_record(ref, load=1.5, noisy=True)
    c.append(("not quiet: a record exits 3, a dry run and --noisy report it", lambda: code_q == 3 and code_qd == 0 and
              any("not quiet (reported only" in t for t in w_qd.said) and code_qn == 0 and
              any("--noisy: recorded anyway" in t for t in w_qn.said)))
    code_f, w_f = fake_record(ref, copy_fails=True)
    c.append(("a failed copy removes the pi's directory and connection", lambda: code_f == 2 and
              w_f.log[-2:] == [("rm", f"rm -rf -- {FAKE_DIR}"), ("exit",)]))
    code_i, w_i = fake_record(ref, interrupt=True)
    c.append(("an interrupt in the pi's settle closes its connection", lambda: code_i == "interrupted" and
              w_i.log[-1] == ("exit",) and ("copy",) not in w_i.log))
    code_l, w_l = fake_record(ref, pi_loads=[1.3, 1.0, 0.4])           # 1.0: at the bar is loaded
    steps_l = procedure(w_l)
    c.append(("a loaded pi is waited for, read every 5 s, then recorded", lambda: code_l == 0 and
              steps_l[1][1][-6:] == [("pi-load", 1.3), ("sleep", LOAD_POLL), ("pi-load", 1.0), ("sleep", LOAD_POLL),
                                     ("pi-load", 0.4), ("facts", "aarch64")] and steps_l[1][1][0] == ("sleep", 7) and
              all(st.count(("pi-load", 0.4)) == 1 and ("sleep", LOAD_POLL) not in st
                  for t, st, _ in steps_l[2:] if t == "aarch64")))
    code_s, w_s = fake_record(ref, pi_loads=[1.2])
    c.append(("a pi that stays loaded waits 120 s, then exits 3, cleaned", lambda: code_s == 3 and
              sum(e[1] for e in w_s.log if e == ("sleep", LOAD_POLL)) == LOAD_WAIT and
              w_s.log[-2:] == [("rm", f"rm -rf -- {FAKE_DIR}"), ("exit",)]))
    code_t, w_t = signalled(ref, signal.SIGTERM, "record")
    code_u, w_u = signalled(ref, signal.SIGHUP, "dry-run")
    c.append(("SIGTERM in a --record or SIGHUP in a --dry-run exits 128 + its number, the pi cleaned",
              lambda: code_t == 143 and
              code_u == 129 and all(x.log[-2:] == [("rm", f"rm -rf -- {FAKE_DIR}"), ("exit",)] for x in (w_t, w_u))))
    code_n, w_n = fake_record(ref, pi=None)
    c.append(("--no-pi reaches no ssh and marks aarch64", lambda: code_n == 0 and
              not any(e[0] in ("master", "exit", "rm") for e in w_n.log) and
              any("aarch64: not recorded (--no-pi)" in t for t in w_n.said)))
    return c


# Each mutant: (name, text in this file, its replacement); the self-test must fail with each applied alone.
MUTANTS = [
    ("median taken as the minimum", 'meds = [p["rows"][rid]["med"] for p in runs]',
     'meds = [p["rows"][rid]["min"] for p in runs]'),
    ("minimum of medians taken as the maximum", "lo = min(meds)\n", "lo = max(meds)\n"),
    ("spread bar disabled", "if spread > SPREAD:", "if spread > 1e9:"),
    ("unresolved windows ignored", "        if unres:\n", "        if False:\n"),
    ("H1 unchecked", 'if row["h1"] != ref_hash(r, r.n):', 'if False:'),
    ("W unchecked", 'if row["w"] != ref_hash(r, row["calls"]):', 'if False:'),
    ("rounds' W unchecked", 'if r.id != CLOCK_ROW and row["wdiff"] != 0:', 'if False:'),
    ("the runner's job worker dropped", 'BUSY_COMMS = ("Runner.Worker", "cyrius")', 'BUSY_COMMS = ("cyrius",)'),
    ("the cyrius command dropped", 'BUSY_COMMS = ("Runner.Worker", "cyrius")', 'BUSY_COMMS = ("Runner.Worker",)'),
    ("a substring of a name matched", "if comm in BUSY_COMMS or any(comm.startswith(p) for p in BUSY_PREFIXES):",
     "if any(n in comm for n in BUSY_COMMS + ('Runner', 'python')) or any(comm.startswith(p) for p in BUSY_PREFIXES):"),
    ("idle bar bypassed", "if s < IDLE_BAR:", "if s < 0.0:"),
    ("temperature bar bypassed", "if temp_max is not None and temp is not None and temp > temp_max:", "if False:"),
    ("load bar bypassed", "if load[0] >= LOAD_BAR:", "if load[0] >= 99.0:"),
    ("siblings ignored", "shares = {c: idle_share(stat_a, stat_b, c) for c in cpus}",
     "shares = {c: idle_share(stat_a, stat_b, c) for c in cpus[:1]}"),
    ("a cut run accepted", 'for key in ("target", "clock", "rounds", "rows"):',
     'for key in ("target", "clock", "rounds"):'),
    ("the row count unchecked", 'if head["rows"] != str(NROWS) or len(out["rows"]) != NROWS:', "if False:"),
    ("PE accepted as a cost", 'COST_TARGETS = ("x86_64-elf", "aarch64")',
     'COST_TARGETS = ("x86_64-elf", "aarch64", "x86_64-pe")'),
    ("unheld rows unchecked across processes", "        if len(seen) != 1:", "        if len(seen) > 99:"),
    ("labels unchecked", 'if row["label"] != r.label:', "if False:"),
    ("busy prefixes dropped", 'BUSY_PREFIXES = ("cycc", "cc5", "qemu-", "wine")', 'BUSY_PREFIXES = ()'),
    ("cyrius matched as a prefix", 'BUSY_PREFIXES = ("cycc", "cc5", "qemu-", "wine")',
     'BUSY_PREFIXES = ("cycc", "cc5", "qemu-", "wine", "cyrius")'),
    ("the pi's process not pinned", 'pin = " ".join(pin_prefix(cpu))', 'pin = ""'),
    ("this host's process not pinned", 'text = run_local(w, elf_bin, opts["cpu"], opts["rounds"], 1)',
     'text = run_local(w, elf_bin, None, opts["rounds"], 1)'),
    ("the warm-up aggregated", "            if k > 0:\n                runs[target].append(run)",
     "            if True:\n                runs[target].append(run)"),
    ("the record's bits never checked", 'bad = verify_run(run, ref, opts["rounds"], 1)', "bad = []"),
    ("the temperature wait skipped", "while waited < TEMP_WAIT and (w.temp() or 0.0) > tmax:", "while False:"),
    ("the cool-down skipped", '            w.sleep(opts["cool"])\n', "            pass\n"),
    ("the processes not interleaved", "        for target, k in order:", "        for target, k in sorted(order):"),
    ("the pi left after a failure", "        except BaseException:\n            self.close()\n            raise",
     "        except BaseException:\n            raise"),
    ("the pi left after the processes", "        if pi is not None:\n            pi.close()",
     "        if False:\n            pi.close()"),
    ("the pi's directory never removed",
     'self._quietly([*self.ssh, self.host, f"rm -rf -- {shlex.quote(self.dir)}"])', "pass"),
    ("the pi's connection left open", 'self._quietly([*self.ssh, "-O", "exit", self.host])', "pass"),
    ("a process not quiet recorded anyway", 'if not dry and not opts["noisy"]:', "if False:"),
    ("the pi's quiet check read on this host",
     'f = facts_local(w, opts["cpu"]) if target == "x86_64-elf" else facts_pi(pi, opts["pi_cpu"])',
     'f = facts_local(w, opts["cpu"])'),
    ("the pi's load wait skipped", "while waited < LOAD_WAIT and pi.load() >= LOAD_BAR:", "while False:"),
    ("the pi's load wait cut to one read", "waited += LOAD_POLL", "waited += LOAD_WAIT"),
    ("SIGTERM and SIGHUP left to Python's default",
     'if opts["mode"] in ("record", "dry-run"):\n            catch_signals()',
     'if False:\n            catch_signals()'),
    ("the handlers for --dry-run only",
     'if opts["mode"] in ("record", "dry-run"):\n            catch_signals()',
     'if opts["dry"]:\n            catch_signals()'),
    ("SIGHUP not caught", "CAUGHT_SIGNALS = (signal.SIGTERM, signal.SIGHUP)", "CAUGHT_SIGNALS = (signal.SIGTERM,)"),
    ("the signals' handler returns", "    raise SystemExit(128 + signum)\n", "    return\n"),
]


def run_cases(ns):
    try:
        cs = ns["cases"]()                        # it drives the fake records: a mutant may break it outright
    except Exception as e:
        return [f"the cases ({type(e).__name__}: {e})"]
    failed = []
    for name, f in cs:
        try:
            ok = f()
        except Exception as e:                    # a mutant may break a case outright: that counts as caught
            ok = False
            name += f" ({type(e).__name__}: {e})"
        if not ok:
            failed.append(name)
    return failed


def self_test():
    sys.modules.setdefault("p7_cost_reference", load_reference())
    failed = run_cases(globals())
    n = len(cases())
    if failed:
        print(f"p7_cost --self-test: FAILED {len(failed)} of {n} cases: {'; '.join(failed)}")
        return 1
    src = Path(__file__).read_text()
    cut = src.index("\nMUTANTS = [")            # a mutant applies to the code above its own list
    code, rest = src[:cut], src[cut:]
    survived = []
    for name, old, new in MUTANTS:
        if code.count(old) != 1:
            print(f"p7_cost --self-test: FAILED: mutant {name!r} does not apply once")
            return 1
        ns = {"__name__": "p7_cost_mutant", "__file__": __file__}
        exec(compile(code.replace(old, new) + rest, "p7_cost_mutant", "exec"), ns)
        ns["_HASHES"] = _HASHES
        if not run_cases(ns):
            survived.append(name)
    if survived:
        print(f"p7_cost --self-test: FAILED: {len(survived)} mutant(s) survived: {'; '.join(survived)}")
        return 1
    print(f"p7_cost --self-test: ok ({n} cases; {len(MUTANTS)} of {len(MUTANTS)} mutants caught)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
