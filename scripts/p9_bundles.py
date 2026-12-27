#!/usr/bin/env python3
"""Probe P9: bhava's bundle sizes and the compiler's static-data advisory (port plan §5 step 9, §1.2 row 14, D5, L10).

    python3 -I -B scripts/p9_bundles.py                  # the gate's sets on elf, aarch64 and win: build, run, table
    python3 -I -B scripts/p9_bundles.py --check          # the same, held to CLAUDE.md's rule and the recorded shape
    python3 -I -B scripts/p9_bundles.py --all            # every set, pairs included: the write-up's table
    python3 -I -B scripts/p9_bundles.py --targets elf    # only these targets (a comma list of elf, aarch64, win;
                                                         # all three by default): scripts/gates.sh --ci runs elf
    python3 -I -B scripts/p9_bundles.py --sets core,store   # only these sets, by name (a measurement or a quick check)
    python3 -I -B scripts/p9_bundles.py --no-dce         # CYRIUS_DCE=0: what dead-code elimination removes (no --check)
    python3 -I -B scripts/p9_bundles.py --self-test      # no build: the checks on synthetic input, and their mutants

bhava's bridge-only bundles (dist/bhava-<feature>.cyr) and [lib.store] / [lib.full] land at M9 and M10. Until then the
stand-in for "the core plus a bundle" is src/main.cyr, the core ([lib]) with a smoke `main`, built with
`cyrius build --features <set>`, which prepends each feature's optional dependency (cyrius.cyml) and the stdlib leaves
it includes, from lib/ (vendored and locked since M0 part 3b). The sets, in the table's order:
- `core`: no feature (class core);
- each feature alone: the seven bridges (class one) and `store` (class store);
- every pair of the eight (class pair, 28): two siblings in one program, the composition D5 requires;
- `bridges`: the seven bridges together, and `full`: all eight ([lib.full]'s stand-in).
The gate's sets (GATE) are core, the eight singles, bridges and full; the pairs are --all's (their cost and what they
add are in port-parity.md §14's P9 section). Each set is built for x86_64 ELF, aarch64 and x86_64 PE (cross builds, into
build/p9/, one at a time), and each binary is run on its target (natively, under qemu-aarch64, under wine), where it
must print `bhava ready` to stdout, nothing to stderr, and exit 0: the composed program's top-level code, every bundle's
initializers included, runs. For each build the table records the file's bytes; its code (`.text`), its static data (the
var area the advisory measures: an ELF's `.data` and `.bss` sections, which since cyrius 6.7.20 hold the globals with a
value and those without, and PE's `.rdata` less its string pool) and its string pool (ELF's `.rodata`; on PE, the
`string_data` line CYRIUS_STATS=1 prints, which leaves the binary unchanged, measured on the three targets). Since
cyrius 6.7.21 a build with DCE on also drops the data and strings that only dead code reads, and src/main.cyr calls no
bridge, so a set's static data and strings are what that program keeps, not what its bundles hold: --no-dce shows those.
The table also has the DCE note's unreachable fns and their bytes (NOPed on aarch64 and PE, removed on x86_64 ELF; with
--no-dce, kept); the advisory's byte count when it prints; every other warning line; the run; and the build's wall time
(the dependency resolve included). Every build has the caller's environment less every CYRIUS_* but CYRIUS_HOME (cycc
reads some 50, CYRIUS_DCE among them), plus CYRIUS_STATS=1 (and CYRIUS_DCE=0 with --no-dce); every run has only PATH,
HOME, LANG=C.UTF-8, WINEDEBUG=-all, and WINEPREFIX and USER when set. Whether DCE ran is read from each build's own
notes, never from the flag, and the line before the table says what they report.

The advisory is cycc's `warning: large static data (<N> bytes)`, printed when the var area passes 131,072 bytes
(`_warn_large_static`). CLAUDE.md accepts it only in [lib.full] builds: the core bundle and each bridge-only bundle
must never print it (plan §1.2 row 14, L10). Every run, --check or not, fails (exit 1) when
- a build fails, prints a warning line other than the advisory (a line holding `warning` anywhere, in any case: cycc
  prints its first diagnostic after its `compile <src> -> <out> [<arch>]` banner, on the same line, and a vendored
  lib/ file's warning counts too), or prints the advisory twice; a binary is not the target's (its ELF or PE
  machine) or not the size the compiler reported; or a run does not print exactly `bhava ready` to stdout, with
  nothing on stderr and exit 0 (a run under qemu-aarch64 or wine is retried once, and says so: `ok*`);
- a build's DCE notes are not the ones asked for: without --no-dce, the unreachable-fns note must say `bytes NOPed` on
  every target, and x86_64 ELF, and only it, must add `bytes of dead code eliminated` (cyrius.cyml's [build]
  dce = true reaches cycc, which compacts nowhere else); with --no-dce, the note must say `set CYRIUS_DCE=1` and
  nothing is eliminated;
- cyrius.cyml's [features] are not the eight recorded (FEATURE_DEPS) and the f64 tier's two (F64_FEATURE_DEPS), each
  with its one dependency, or a dependency's [deps.<dep>] block does not give exactly `optional = true` (without it
  every set, the core included, carries the dependency) and exactly `modules = ["dist/<dep>.cyr"]` (its feature's one
  bundle; for an f64 feature, `dist/<sibling>-f64.cyr`, its sibling's f64 bundle);
- a feature alone does not carry its sibling, or the core carries one: on each target where both are built, each
  single's static data and its count of unreachable fns must exceed the core's (the program calls no bridge, so the
  sibling's fns are all unreachable), and the core's binary must differ from the single's; or
- this script's reading of a binary disagrees with the compiler: the advisory must print exactly when the static data
  passes 131,072 bytes, with that count, and an ELF's `.rodata` must equal the compiler's string_data.
`--check` adds CLAUDE.md's rule and the table's shape. It fails when
- the advisory prints for a set of class core, one or store, except a crossing L10_CROSSINGS records (a finding for
  the maintainer, gated as it stands so that a change shows; none is recorded since the sibling re-pin, so any such
  set that prints it fails);
- the table's shape changes: a set's advisory, on any target checked, is not the one SHAPE records (a set that starts
  or stops printing it), or SHAPE does not hold exactly one record of three for every set.
Sizes, counts and times are recorded, not gated, beyond each single's exceeding the core: they move with every module
that lands. `--all --check` holds the pairs to SHAPE too.

A built binary that was never run, or a build that was neither read nor failed, is a problem too (problems_of), so
main no longer calling run(), or build() no longer calling read_build(), fails the run.

main reaches everything outside this file through one seam, Host: the caller's environment, the tools on PATH, cyrius's
version, cyrius.cyml, build/p9/ (locked and cleared), each build's process and each run's. `--self-test` builds and runs
nothing, and reads nothing but this file. It feeds the readers and checks synthetic input, each with its expected
verdict: build logs and exit statuses (cycc's DCE notes on the three targets, on and off; warning lines; a failed
or binary-less build), binaries (ELF and PE section tables), run results and stand-in attempts (the retry), cyrius.cyml
texts, rows for carries(), for SHAPE and L10_CROSSINGS and for problems_of, the environments envs() gives (exactly), and
option lines; it runs main itself against _Host, a stand-in that models cyrius build from its command line and
environment and each runner from its binary (the summary's counts, the DCE line, --check, the exit status, a usage
error, --help, the commands, the runners, a retried run); it holds Host to the tree's cyrius.cyml and the caller's
environment; and it holds the records (GATE, SHAPE, L10_CROSSINGS, FEATURE_DEPS) to each other. Then it runs the same
cases against each of MUTANTS (this file with one check removed or weakened) and requires each mutant to fail at least
one case; a mutant whose text no longer occurs exactly once fails the self-test too. Host's own methods (the processes,
the files, the lock) only real runs reach.

Exit status 0 when every build, run and check passed (with --self-test: every case as expected and every mutant
caught), 1 when one failed, 2 on a usage error (--sets or --targets given twice among them) or a missing tool. A case
that raises or exits (SystemExit) fails that case, and the self-test exits 1.
This script writes only under build/p9/ (gitignored), cleared at the start of each run; one run at a time per
checkout (a lock on build/p9/.lock, whose descriptor no child inherits); --self-test writes nothing. Each
`cyrius build --features` it starts (every set but `core`; the core's plain build rewrites neither file) re-resolves
the dependencies, which rewrites cyrius.lock and re-vendors each feature's dependency bundle in lib/ (lib/jantu.cyr for
instinct) from its locked tag: the same bytes, new mtimes. Every build, the core's plain one included, also rewrites
each lib/ file it includes that a hand edit changed, back to the vendored bytes (measured: the core's build restored
lib/io.cyr, and rewrote nothing else; instinct's lib/bayan.cyr and lib/io.cyr besides lib/jantu.cyr; store's left an
edited lib/bayan.cyr, which it does not include), so a hand edit in lib/ does not survive a build that includes it.
Nothing here compiles or runs Rust (ADR 008).
"""
import contextlib
import fcntl
import hashlib
import io
import itertools
import os
import re
import shutil
import struct
import subprocess
import sys
import time
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "build" / "p9"
ENTRY = "src/main.cyr"
# cyrius.cyml's [features], each with the optional dependency it turns on (D5, D8), in the manifest's order.
FEATURE_DEPS = (("instinct", "jantu"), ("psychology", "bodh"), ("sociology", "sangha"), ("physiology", "sharira"),
                ("microbiology", "jivanu"), ("neuroscience", "mastishk"), ("atomic_time", "tanmatra"),
                ("store", "patra"))
FEATURES = tuple(f for f, _ in FEATURE_DEPS)
# The f64 tier's two features (M12; ADR 012 Decisions 7, 8), each with its own dependency on a two-tier sibling's f64
# bundle: (feature, dependency, the bundle's name in the sibling's dist/). P9's sets are the f32 tier's; the gate's
# consumer builds of the f64 bundles hold them to CLAUDE.md's advisory rule. The manifest check holds these too.
F64_FEATURE_DEPS = (("instinct64", "jantu64", "jantu-f64"), ("physiology64", "sharira64", "sharira-f64"))
BRIDGES = FEATURES[:7]
STORE = "store"
# The classes CLAUDE.md says must never print the advisory: the core bundle, the core plus one bridge-only bundle, and
# the core plus [lib.store].
NEVER = ("core", "one", "store")
TARGETS = {   # build flags, binary suffix, runner
    "elf": ([], "elf", []),
    "aarch64": (["--aarch64"], "aarch64", ["qemu-aarch64"]),
    "win": (["--win"], "exe", ["wine"]),
}
MACHINE = {"elf": 62, "aarch64": 183, "win": 0x8664}   # EM_X86_64, EM_AARCH64, IMAGE_FILE_MACHINE_AMD64
LINE = 131072   # cycc 6.7.24's _warn_large_static: the advisory prints past this many bytes of static data
TIMEOUT = 600
READY = "bhava ready\n"

# The sets the gate runs (scripts/gates.sh): the core, each feature alone, the seven bridges and all eight.
GATE = ("core",) + FEATURES + ("bridges", "full")

# Each set's advisory on elf, aarch64 and win ('A' prints it, '-' does not), measured 2026-12-26 on cyrius 6.7.24 with
# DCE on (cyrius.cyml [build] dce), at 3.2.0's tags (jantu 2.2.0, bodh 2.1.0, sangha 2.0.3, sharira 2.2.0, jivanu
# 2.1.0, mastishk 2.1.0, tanmatra 2.2.0, patra 1.17.3): the table's shape. No set prints it on any target, `full`
# included, whose static data is 51,472 bytes on x86_64 ELF. The shape is the same as measured 2026-12-09 on 6.7.18, at
# the sibling re-pin. (Measured 2026-12-08 at the tags before that, 23 of the 39 sets printed it on all three targets,
# among them physiology and neuroscience alone.) A set that starts or stops printing it on a target fails --check,
# which shows the change; the record is then updated by hand, after review, and with it the self-test's stand-in sizes
# (_CORE, _ADDS: the new table's x86_64 ELF core and each single less it), the cases in _cases that name a crossing or
# a set that does or does not print, and the MUTANTS rows that quote SHAPE or L10_CROSSINGS.
SHAPE = {
    "core": "---",
    "instinct": "---", "psychology": "---", "sociology": "---", "physiology": "---", "microbiology": "---",
    "neuroscience": "---", "atomic_time": "---", "store": "---",
    "instinct+psychology": "---", "instinct+sociology": "---", "instinct+physiology": "---",
    "instinct+microbiology": "---", "instinct+neuroscience": "---", "instinct+atomic_time": "---",
    "instinct+store": "---",
    "psychology+sociology": "---", "psychology+physiology": "---", "psychology+microbiology": "---",
    "psychology+neuroscience": "---", "psychology+atomic_time": "---", "psychology+store": "---",
    "sociology+physiology": "---", "sociology+microbiology": "---", "sociology+neuroscience": "---",
    "sociology+atomic_time": "---", "sociology+store": "---",
    "physiology+microbiology": "---", "physiology+neuroscience": "---", "physiology+atomic_time": "---",
    "physiology+store": "---",
    "microbiology+neuroscience": "---", "microbiology+atomic_time": "---", "microbiology+store": "---",
    "neuroscience+atomic_time": "---", "neuroscience+store": "---",
    "atomic_time+store": "---",
    "bridges": "---", "full": "---",
}

# L10's crossings: the sets of class core, one or store that print the advisory, though CLAUDE.md says the core, a
# bridge-only bundle and [lib.store] never may. Each is a finding for the maintainer (plan §1.2 row 14, L10); until a
# decision, --check holds it exactly as SHAPE records it, and any other such set that prints the advisory fails. None
# since the sibling re-pin (2026-12-09), so every such set that prints it fails --check. At M0 part 3b, bite 2
# (2026-12-08), two were recorded: the core plus physiology (sharira 2.1.1, 137,480 B of static data on x86_64 ELF)
# and the core plus neuroscience (mastishk 2.0.1, 132,952 B), each sibling's writable copy of kimiya 2.0.1's tables
# beside bhava's; port-parity.md §14's P9 section has both tables. A reviewed change here goes with SHAPE's, and
# changes the self-test's stand-in sizes, cases and MUTANTS rows as SHAPE's comment says.
L10_CROSSINGS = ()


def all_sets():
    """[(name, class, features)] for every set, in the table's order."""
    out = [("core", "core", ())]
    out += [(f, "store" if f == STORE else "one", (f,)) for f in FEATURES]
    out += [(f"{a}+{b}", "pair", (a, b)) for a, b in itertools.combinations(FEATURES, 2)]
    out += [("bridges", "bridges", BRIDGES), ("full", "full", FEATURES)]
    return out


class Usage(Exception):
    """A usage error: exit 2 with its message."""


def usage(msg=None):
    """Prints the usage error and the usage line to stderr; returns 2, main's exit status for it."""
    if msg:
        print(f"p9_bundles: {msg}", file=sys.stderr)
    print("usage: python3 -I -B scripts/p9_bundles.py [--check] [--all | --sets a,b] [--targets elf,aarch64,win] "
          "[--no-dce] | --self-test", file=sys.stderr)
    return 2


def uncomment(line):
    """The line up to its first `#` outside a double-quoted string."""
    quoted = False
    for i, c in enumerate(line):
        if c == '"':
            quoted = not quoted
        elif c == "#" and not quoted:
            return line[:i]
    return line


def manifest(text):
    """{section: {key: [value, ...]}} from a cyrius.cyml text: every `key = value` line under its `[section]`, comments
    dropped and an array continued over lines joined into one value; a key given twice keeps both values."""
    out, sec, key, acc = {}, None, None, None
    for line in text.splitlines():
        s = uncomment(line).strip()
        if acc is not None:
            acc += " " + s
            if "]" in s:
                out[sec].setdefault(key, []).append(acc)
                acc = None
            continue
        m = re.fullmatch(r"\[([^\]\"]+)\]", s)
        if m:
            sec = m.group(1).strip()
            out.setdefault(sec, {})
            continue
        m = re.fullmatch(r"([A-Za-z0-9_.-]+)\s*=\s*(.*)", s)
        if m and sec is not None:
            key, val = m.group(1), m.group(2).strip()
            if val.startswith("[") and "]" not in val:
                acc = val
            else:
                out[sec].setdefault(key, []).append(val)
    return out


def array(val):
    """The quoted strings of a `[...]` value, or None for any other value."""
    m = re.fullmatch(r"\[(.*)\]", val)
    return re.findall(r'"([^"]*)"', m.group(1)) if m else None


def manifest_problems(text=None):
    """A cyrius.cyml text (the tree's when None) against FEATURE_DEPS: [features] names the eight with their one
    dependency each, and each dependency's [deps.<dep>] block is optional with its bundle as its one module."""
    if text is None:
        try:
            text = (ROOT / "cyrius.cyml").read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as e:
            return [f"cyrius.cyml could not be read: {e}"]
    man = manifest(text)
    problems = []
    feats = man.get("features", {})
    got = {f: [array(v) for v in vals] for f, vals in feats.items() if f != "default"}
    want = {f: [[d]] for f, d in FEATURE_DEPS} | {f: [[d]] for f, d, _ in F64_FEATURE_DEPS}
    for f in sorted(set(got) | set(want)):
        if got.get(f) != want.get(f):
            g, w = got.get(f), want.get(f)
            problems.append(f"cyrius.cyml's [features] give {f} {g[0] if g and len(g) == 1 else g or 'no entry'}, "
                            f"and FEATURE_DEPS {w[0] if w else 'no entry'} (the sets would change)")
    # Each feature's dependency, and the bundle that is its one module: the f32 tier's own name, the f64 tier's
    # sibling's f64 bundle.
    for f, dep, module in [(f, d, d) for f, d in FEATURE_DEPS] + list(F64_FEATURE_DEPS):
        blk = man.get(f"deps.{dep}")
        if blk is None:
            problems.append(f"cyrius.cyml has no [deps.{dep}] block ({f}'s dependency)")
            continue
        if blk.get("optional") != ["true"]:
            problems.append(f"cyrius.cyml's [deps.{dep}] {said(blk, 'optional')} where P9 needs exactly "
                            f"`optional = true` (without it every set, the core included, carries {dep})")
        if [array(v) for v in blk.get("modules", [])] != [[f"dist/{module}.cyr"]]:
            problems.append(f"cyrius.cyml's [deps.{dep}] {said(blk, 'modules')} where P9 needs exactly "
                            f"`modules = [\"dist/{module}.cyr\"]` ({f} carries {module}'s bundle, and only it)")
    return problems


def said(blk, key):
    """What a manifest block gives for `key`, for a message."""
    vals = blk.get(key, [])
    return f"gives {' and '.join(f'`{key} = {v}`' for v in vals)}" if vals else f"has no `{key}` line"


def elf_sections(data):
    """(machine, {name: size}) of a 64-bit little-endian ELF's section table."""
    if data[:4] != b"\x7fELF" or data[4] != 2 or data[5] != 1:
        raise ValueError("not a 64-bit little-endian ELF")
    machine, = struct.unpack_from("<H", data, 0x12)
    shoff, = struct.unpack_from("<Q", data, 0x28)
    shentsize, shnum, shstrndx = struct.unpack_from("<HHH", data, 0x3A)
    rows = [struct.unpack_from("<IIQQQQ", data, shoff + i * shentsize) for i in range(shnum)]
    names = rows[shstrndx][4]
    secs = {}
    for name, _, _, _, _, size in rows:
        end = data.index(b"\0", names + name)
        secs[data[names + name:end].decode("ascii")] = size
    return machine, secs


def pe_sections(data):
    """(machine, {name: virtual size}) of a PE image's section table."""
    if data[:2] != b"MZ":
        raise ValueError("not a PE image")
    lfanew, = struct.unpack_from("<I", data, 0x3C)
    if data[lfanew:lfanew + 4] != b"PE\0\0":
        raise ValueError("no PE signature")
    machine, nsec = struct.unpack_from("<HH", data, lfanew + 4)
    optsize, = struct.unpack_from("<H", data, lfanew + 20)
    base = lfanew + 24 + optsize
    secs = {}
    for i in range(nsec):
        at = base + 40 * i
        vsize, = struct.unpack_from("<I", data, at + 8)
        secs[data[at:at + 8].rstrip(b"\0").decode("ascii")] = vsize
    return machine, secs


RE_OK = re.compile(r"^OK \((\d+) bytes\)$", re.M)
# cycc 6.7.24's DCE notes (src/backend/common/runtime.cyr, src/backend/x86/fixup.cyr): with DCE on, the unreachable
# fns are `NOPed` on every target and, on x86_64 ELF, compacted (`bytes of dead code eliminated`); with it off, the
# note asks for it (`set CYRIUS_DCE=1 to eliminate` or `to NOP-fill them`). The note follows the banner on its line.
RE_DEAD = re.compile(r"note: (\d+) unreachable fns \((\d+) bytes ([^\n]*)")
RE_ELIM = re.compile(r"note: (\d+) bytes of dead code eliminated")
RE_ADV = re.compile(r"warning: large static data \((\d+) bytes\)")
RE_HINT = re.compile(r"^\s*hint: (\d+) bytes inside (\d+) unreachable fn", re.M)
RE_STRINGS = re.compile(r"^\s*string_data:\s+(\d+) /", re.M)


def dce_state(log, target):
    """('on' | 'off' | what the notes say instead, the unreachable-fns note's tail) from one build's log."""
    notes, elim = RE_DEAD.findall(log), RE_ELIM.findall(log)
    if len(notes) != 1:
        return f"unread ({len(notes)} unreachable-fns notes, {len(elim)} eliminated)", ""
    tail = notes[0][2].strip()
    if tail.startswith("NOPed") and len(elim) == (1 if target == "elf" else 0):
        return "on", tail
    if "set CYRIUS_DCE=1" in tail and not elim:
        return "off", tail
    return f"neither on nor off ({len(elim)} eliminated notes)", tail


def new_row(name, target, binp=None, logp="-"):
    """One table row, before its build is read."""
    return {"set": name, "target": target, "bin": binp, "log": logp, "problems": [], "warnings": [],
            "advisory": None, "hint": None, "size": None, "digest": None, "code": None, "static": None,
            "strings": None, "dead": None, "deadb": None, "dce": None, "run": "-", "secs": 0.0}


def read_log(row, log, nodce):
    """Reads one successful build's log into its row: the advisory (once), every other warning line, the DCE notes
    (which must say what was asked for) and the advisory's hint."""
    bad = row["problems"]
    for ln in log.splitlines():
        if "warning" not in ln.lower():
            continue
        m = RE_ADV.search(ln)
        if m and row["advisory"] is None:
            row["advisory"] = int(m.group(1))
        else:
            row["warnings"].append(ln.strip())
    if row["warnings"]:
        bad.append(f"{len(row['warnings'])} warning line(s) other than the advisory ({row['log']})")
    m = RE_HINT.search(log)
    if m:
        row["hint"] = (int(m.group(1)), int(m.group(2)))
    m = RE_DEAD.search(log)
    if m:
        row["dead"], row["deadb"] = int(m.group(1)), int(m.group(2))
    row["dce"], tail = dce_state(log, row["target"])
    if row["dce"] != ("off" if nodce else "on"):
        asked = "--no-dce (CYRIUS_DCE=0) asks it off" if nodce else "without --no-dce it must be on"
        bad.append(f"DCE is {row['dce']} by its notes ('{tail[:100]}'), and {asked}")


def read_binary(row, data, strings, reported):
    """Reads one binary into its row (`strings`: the log's string_data counts; `reported`: the bytes cycc reported):
    its size, digest, sections and machine, and whether the reading agrees with cycc."""
    target, bad = row["target"], row["problems"]
    row["size"], row["digest"] = len(data), hashlib.sha256(data).hexdigest()
    if reported != len(data):
        bad.append(f"the compiler reported {reported} bytes and wrote {len(data)}")
    try:
        if target == "win":
            machine, secs = pe_sections(data)
            if len(strings) != 1:
                raise ValueError("no string_data line (CYRIUS_STATS=1) to split .rdata")
            row["strings"] = int(strings[0])
            row["static"] = secs[".rdata"] - row["strings"]
        else:
            machine, secs = elf_sections(data)
            row["strings"], row["static"] = secs[".rodata"], secs[".data"] + secs[".bss"]
            if len(strings) != 1:
                raise ValueError("no string_data line (CYRIUS_STATS=1) to hold .rodata to")
            if int(strings[0]) != row["strings"]:
                bad.append(f".rodata is {row['strings']} bytes and the compiler's string_data {strings[0]}")
        row["code"] = secs[".text"]
    except (ValueError, KeyError, struct.error, IndexError) as e:
        bad.append(f"its sections could not be read: {e}")
        return
    if machine != MACHINE[target]:
        bad.append(f"machine {machine:#x}, not {target}'s {MACHINE[target]:#x}")
    if (row["static"] > LINE) != (row["advisory"] is not None) or row["advisory"] not in (None, row["static"]):
        bad.append(f"static data {row['static']} bytes, advisory {row['advisory']}: the reading disagrees with cycc")


def build(host, name, feats, target, env, nodce):
    """Builds one set for one target into build/p9/ through `host`; returns the row (a dict) with its problems."""
    flags, suffix, _ = TARGETS[target]
    binp = OUT / f"{name}.{suffix}"
    logp = OUT / f"{name}.{suffix}.build"
    cmd = ["cyrius", "build", *flags] + (["--features", ",".join(feats)] if feats else [])
    cmd += [ENTRY, str(binp.relative_to(ROOT))]
    row = new_row(name, target, binp, str(logp.relative_to(ROOT)))
    t0 = time.monotonic()
    rc, log, data = host.compile(cmd, env, logp, binp)
    row["secs"] = time.monotonic() - t0
    read_build(row, rc, log, data, nodce)
    return row


def read_build(row, rc, log, data, nodce):
    """Reads one build into its row: its exit status, its log, and its binary (None when it wrote none)."""
    ok = RE_OK.findall(log)
    if rc != 0 or len(ok) != 1 or data is None:
        err = next((ln.strip() for ln in log.splitlines() if re.search(r"(^|\] )error", ln)), "")
        how = f"exit {rc}" if isinstance(rc, int) else rc
        row["problems"].append(f"the build failed ({how}; {row['log']}){': ' + err[:160] if err else ''}")
        return
    read_log(row, log, nodce)
    read_binary(row, data, RE_STRINGS.findall(log), int(ok[0]))


def verdict(rc, out, err, errname=""):
    """'' when a run passed (exit 0, exactly `bhava ready` on stdout with wine's CRs dropped, nothing on stderr), or
    what it did instead."""
    got = out.decode("utf-8", "replace").replace("\r", "")
    if rc == 0 and got == READY and not err:
        return ""
    why = f"{f'exit {rc}' if isinstance(rc, int) else rc}, printed {got[:60]!r}"
    if err:
        why += f" and {len(err)} bytes to stderr ({err.decode('utf-8', 'replace')[:60]!r}; {errname or 'stderr'})"
    return why


def spawn(row, runner, env):
    """One run of a built binary on its target: (its exit status, or what stopped it; stdout; stderr)."""
    outp, errp = Path(f"{row['bin']}.out"), Path(f"{row['bin']}.err")
    # A file, never a pipe: a cold wine starts wineserver, which inherits the descriptors and outlives the run.
    with open(outp, "wb") as h, open(errp, "wb") as e:
        try:
            rc = subprocess.run([*runner, f"./{row['bin'].name}"], cwd=OUT, stdin=subprocess.DEVNULL, stdout=h,
                                stderr=e, env=env, timeout=TIMEOUT).returncode
        except subprocess.TimeoutExpired:
            rc = f"a timeout after {TIMEOUT} s"
        except OSError as err:
            rc = f"not started: {err}"
    return rc, outp.read_bytes(), errp.read_bytes()


def run(row, env, start=spawn):
    """Runs a built binary on its target (start(row, runner, env) -> spawn()'s triple; the self-test stands in for
    it); verdict() must pass it, and a run under qemu or wine gets a second try."""
    _, suffix, runner = TARGETS[row["target"]]
    why = ""
    for attempt in range(2 if runner else 1):
        rc, out, err = start(row, runner, env)
        why = verdict(rc, out, err, f"{row['set']}.{suffix}.err")
        if not why:
            row["run"] = "ok" if attempt == 0 else "ok*"
            return
        if runner and attempt == 0:
            print(f"p9_bundles: {row['set']} on {row['target']}: {why}; running it once more")
    row["run"] = "FAIL"
    row["problems"].append(f"the run: {why}")


def num(v):
    return "-" if v is None else str(v)


def count(n, word):
    return f"{n} {word}{'' if n == 1 else 's'}"


def dce_line(rows):
    """What the builds' own notes say of DCE, for the line before the table."""
    states = [r["dce"] for r in rows if r["dce"] is not None]
    n = len(states)
    if n == 0:
        return "DCE unknown: no build's notes were read"
    if states.count("on") == n:
        return (f"DCE on in all {count(n, 'build')}, by their notes (dead fns NOPed; compacted on x86_64 ELF "
                f"only)")
    if states.count("off") == n:
        return (f"DCE off in all {count(n, 'build')}, by their notes (`set CYRIUS_DCE=1`): the dead fns and their "
                f"bytes stay in the code, neither NOPed nor removed")
    return (f"DCE by the builds' notes: on in {states.count('on')}, off in {states.count('off')}, neither in "
            f"{n - states.count('on') - states.count('off')}, of {n}")


def table(rows):
    print(f"{'set':<26} {'target':<7} {'bytes':>8} {'code':>8} {'static':>7} {'strings':>7} {'dead fns':>8} "
          f"{'dead bytes':>10} {'advisory':>8} {'warn':>4} {'run':>4} {'build s':>7}")
    for r in rows:
        print(f"{r['set']:<26} {r['target']:<7} {num(r['size']):>8} {num(r['code']):>8} {num(r['static']):>7} "
              f"{num(r['strings']):>7} {num(r['dead']):>8} {num(r['deadb']):>10} {num(r['advisory']):>8} "
              f"{len(r['warnings']):>4} {r['run']:>4} {r['secs']:>7.2f}")
    for r in rows:
        for w in r["warnings"]:
            print(f"  {r['set']} {r['target']}: {w}")
        if r["hint"]:
            print(f"  {r['set']} {r['target']}: the advisory's hint: {r['hint'][0]} bytes in {r['hint'][1]} "
                  f"unreachable fns")


def carries(rows, problems):
    """Appends a feature alone that carries no sibling, or a core that carries one, to `problems`: on each target
    where the core and a single are both built and their notes read, the single's static data and its count of
    unreachable fns must exceed the core's, and the core's binary must differ from the single's."""
    by = {(r["set"], r["target"]): r for r in rows if r["code"] is not None and r["dead"] is not None}
    for t in TARGETS:
        core = by.get(("core", t))
        if core is None:
            continue
        for f, dep in FEATURE_DEPS:
            r = by.get((f, t))
            if r is None:
                continue
            if not (r["static"] > core["static"] and r["dead"] > core["dead"]):
                problems.append(f"{f} on {t}: static data {r['static']} bytes and {r['dead']} unreachable fns, the "
                                f"core's {core['static']} and {core['dead']}: {f} adds no {dep}, or the core "
                                f"carries it")
            if r["digest"] == core["digest"]:
                problems.append(f"core on {t}: byte for byte {f}'s binary ({core['size']} bytes): the core carries "
                                f"{dep}, or {f} adds nothing")


def check(rows, problems, shape=None, crossings=None):
    """Appends CLAUDE.md's rule and the shape's failures to `problems` (against SHAPE and L10_CROSSINGS unless
    others are given)."""
    shape = SHAPE if shape is None else shape
    crossings = L10_CROSSINGS if crossings is None else crossings
    cls = {n: c for n, c, _ in all_sets()}
    for r in rows:
        name, t = r["set"], r["target"]
        pat = shape.get(name)
        if pat is None or re.fullmatch(r"[A-]{3}", pat) is None:
            continue
        want = pat[list(TARGETS).index(t)] == "A"
        got = r["advisory"] is not None
        if got and cls[name] in NEVER and name not in crossings:
            problems.append(f"{name} on {t}: the advisory ({r['advisory']} bytes) in a {cls[name]} build, which "
                            f"CLAUDE.md says must never print it")
        if got != want and r["size"] is not None:
            what = f"prints ({r['advisory']} bytes)" if got else "does not print"
            problems.append(f"{name} on {t}: the advisory {what}, and SHAPE records that it "
                            f"{'does' if want else 'does not'} (the table's shape changed)")
    every = list(cls)
    for n in shape:
        if n not in every:
            problems.append(f"SHAPE records {n}, which is no set (the table's shape changed)")
    for n in every:
        if n not in shape or re.fullmatch(r"[A-]{3}", shape[n]) is None:
            problems.append(f"{n}: no SHAPE record of three 'A' or '-' (the table's shape changed)")


def problems_of(rows, do_check, text=None):
    """Every problem of a run: cyrius.cyml's (the tree's when `text` is None), each row's own, a row built and never
    run or neither read nor failed (so main no longer calling run(), or build() no longer calling read_build(), fails
    the run), carries()'s, and with --check, check()'s."""
    problems = manifest_problems(text)
    for r in rows:
        own = list(r["problems"])
        if r["code"] is not None and r["run"] == "-":
            own.append("built, and never run")
        if r["code"] is None and not r["problems"]:
            own.append("neither read nor failed: its build was never read")
        problems += [f"{r['set']} on {r['target']}: {p}" for p in own]
    carries(rows, problems)
    if do_check:
        check(rows, problems)
    return problems


def parse(argv):
    """The options as a dict (check, nodce, self_test, targets, sets), or None for --help; raises Usage."""
    do_check, every, nodce, selftest, targets, only, given = False, False, False, False, list(TARGETS), None, set()
    i = 0
    while i < len(argv):
        a = argv[i]
        i += 1
        if a == "--check":
            do_check = True
        elif a == "--all":
            every = True
        elif a == "--no-dce":
            nodce = True
        elif a == "--self-test":
            selftest = True
        elif a in ("--targets", "--sets"):
            if a in given:
                raise Usage(f"{a} given twice (one comma list names them all)")
            given.add(a)
            if i >= len(argv):
                raise Usage(f"{a} needs a comma list")
            vals = argv[i].split(",")
            i += 1
            if a == "--targets":
                if not vals or len(set(vals)) != len(vals) or any(v not in TARGETS for v in vals):
                    raise Usage(f"--targets takes a comma list of {', '.join(TARGETS)}")
                targets = [t for t in TARGETS if t in vals]
            else:
                only = vals
        elif a in ("-h", "--help"):
            return None
        else:
            raise Usage(f"unknown argument '{a}'")
    if selftest and (len(argv) != 1):
        raise Usage("--self-test takes no other option")
    if do_check and nodce:
        raise Usage("--check holds DCE's shape: it takes no --no-dce")
    if every and only is not None:
        raise Usage("--all and --sets choose the sets two ways")
    sets = all_sets()
    names = [n for n, _, _ in sets]
    if only is not None:
        unknown = [n for n in only if n not in names]
        if unknown or len(set(only)) != len(only):
            what = ", ".join(dict.fromkeys(n or "an empty name" for n in unknown)) or "a name twice"
            raise Usage(f"--sets takes the names of sets ({what}): {' '.join(names)}")
        sets = [s for s in sets if s[0] in only]
    elif not every:
        sets = [s for s in sets if s[0] in GATE]
    return {"check": do_check, "nodce": nodce, "self_test": selftest, "targets": targets, "sets": sets}


def envs(environ, nodce):
    """(the builds' environment, the runs') from the caller's `environ`: a build gets it less every CYRIUS_* but
    CYRIUS_HOME, plus CYRIUS_STATS=1 (and CYRIUS_DCE=0 with --no-dce); a run gets PATH, HOME, LANG=C.UTF-8,
    WINEDEBUG=-all, and WINEPREFIX and USER when set."""
    benv = {k: v for k, v in environ.items() if not k.startswith("CYRIUS_") or k == "CYRIUS_HOME"}
    benv["CYRIUS_STATS"] = "1"
    if nodce:
        benv["CYRIUS_DCE"] = "0"
    renv = {"PATH": environ.get("PATH", "/usr/bin:/bin"), "HOME": environ.get("HOME", "/"), "LANG": "C.UTF-8",
            "WINEDEBUG": "-all"}
    for k in ("WINEPREFIX", "USER"):
        if environ.get(k):
            renv[k] = environ[k]
    return benv, renv


class Host:
    """Everything main reaches outside this file, behind one seam (the self-test runs main against _Host instead):
    the caller's environment, the tools on PATH, cyrius's version, cyrius.cyml, build/p9/ (locked and cleared), each
    build's process and each run's."""

    def __init__(self):
        self.environ, self.lock = os.environ, None

    def which(self, tool):
        return shutil.which(tool)

    def version(self, env):
        return subprocess.run(["cyrius", "--version"], capture_output=True, text=True, env=env,
                              timeout=TIMEOUT).stdout.split("\n")[0]

    def manifest(self):
        """The cyrius.cyml text to check: None, the tree's (manifest_problems reads it)."""
        return None

    def prepare(self):
        """build/p9/, locked for the rest of the process (by a descriptor no child inherits) and cleared."""
        OUT.mkdir(parents=True, exist_ok=True)
        self.lock = open(OUT / ".lock", "w")
        fcntl.flock(self.lock, fcntl.LOCK_EX)
        for p in OUT.iterdir():
            if p.name != ".lock":
                shutil.rmtree(p) if p.is_dir() and not p.is_symlink() else p.unlink()

    def compile(self, cmd, env, logp, binp):
        """One build in the tree's root, its output into `logp`: (its exit status, or what stopped it; its log; the
        binary at `binp`, None when it wrote none)."""
        with open(logp, "wb") as h:
            try:
                rc = subprocess.run(cmd, cwd=ROOT, stdin=subprocess.DEVNULL, stdout=h, stderr=subprocess.STDOUT,
                                    env=env, timeout=TIMEOUT).returncode
            except subprocess.TimeoutExpired:
                rc = f"a timeout after {TIMEOUT} s"
            except OSError as e:
                rc = f"not started: {e}"
        return rc, logp.read_bytes().decode("utf-8", "replace"), binp.read_bytes() if binp.is_file() else None

    def spawn(self, row, runner, env):
        return spawn(row, runner, env)


def main(argv, host=None):
    try:
        opts = parse(argv)
    except Usage as e:
        return usage(str(e))
    if opts is None:
        print(__doc__)
        return 0
    if opts["self_test"]:
        return self_test()
    host = host or Host()
    do_check, nodce, targets, sets = opts["check"], opts["nodce"], opts["targets"], opts["sets"]
    for t in targets:
        for tool in TARGETS[t][2]:
            if host.which(tool) is None:
                print(f"p9_bundles: {tool} is not on PATH, and {t} was asked for (--targets elf runs without it)",
                      file=sys.stderr)
                return 2
    if host.which("cyrius") is None:
        print("p9_bundles: cyrius is not on PATH", file=sys.stderr)
        return 2
    host.prepare()
    benv, renv = envs(host.environ, nodce)
    version = host.version(benv)
    print(f"p9_bundles: {version}; {count(len(sets) * len(targets), 'build')} ({count(len(sets), 'set')} on "
          f"{', '.join(targets)}), one at a time{', with CYRIUS_DCE=0 (--no-dce)' if nodce else ''}")
    rows = []
    t0 = time.monotonic()
    for name, _, feats in sets:
        for t in targets:
            row = build(host, name, feats, t, benv, nodce)
            if row["code"] is not None:
                run(row, renv, host.spawn)
            rows.append(row)
    total = time.monotonic() - t0
    print(f"p9_bundles: {dce_line(rows)}")
    table(rows)
    problems = problems_of(rows, do_check, host.manifest())
    for p in problems:
        print(f"p9_bundles: FAILED: {p}")
    adv = [r for r in rows if r["advisory"] is not None]
    built = sum(r["size"] is not None for r in rows)
    clean = sum(r["run"].startswith("ok") for r in rows)
    print(f"p9_bundles{' --check' if do_check else ''}: {count(len(rows), 'build')} ({count(len(sets), 'set')} on "
          f"{count(len(targets), 'target')}), {built} built and {clean} ran clean; the advisory on {len(adv)}; "
          f"{len(problems)} problem(s); {total:.1f} s")
    return 1 if problems else 0


# ── the self-test: no build; the mutants below edit only the code above this line ──────────────────────────────────
SELF_TEST_MARK = "# ── the self-test: no build"

# Build logs from the real tree's build/p9/*.build of 2026-12-08 (the resolve's lib/ list cut), DCE on and off on
# x86_64 ELF, aarch64 and PE, with the stats line on aarch64 that cycc 6.7.24 prints there too: its lines have these
# shapes on the three targets.
_RESOLVE = ("1 deps resolved\ncyrius.lock: 58 deps locked, 8 commit-pinned (1 re-verified)\n"
            "note: 21 files in lib/ are outside the declared footprint — this resolve did not vendor them, and lib/ "
            "and cyrius.lock keep them:\n  lib/bayan.cyr\n  `rm <file> && cyrius deps --lock` drops one from lib/ "
            "and cyrius.lock\n")
_STATS = ("cyrius stats:\n  fn_table:    642 / 131072\n  identifiers: 18943 / 8388608\n  var_table:   460 / 1048576\n"
          "  fixup_table: 912 / 1048576\n  string_data: 1601 / 2097152\n  code_size:   11424 / 67108864\n"
          "  fn_name_hash: 642 / 4096 slots, maxprobe 2\n")
_AARCH = "aarch64 ELF: aarch64 has no compaction repair model yet"
_PE = "PE: its import table is reached through rip-relative disp32s this pass cannot repair"
_LOG = {
    ("elf", "on"): (_RESOLVE + "compile src/main.cyr -> build/p9/core.elf [x86_64] note: 613 unreachable fns "
                    "(207334 bytes NOPed)\nnote: 207334 bytes of dead code eliminated\n" + _STATS
                    + "OK (65472 bytes)\n"),
    ("aarch64", "on"): (_RESOLVE + "compile src/main.cyr -> build/p9/core.aarch64 [aarch64] note: 613 unreachable fns "
                        f"(237308 bytes NOPed; compaction declined on {_AARCH})\n" + _STATS + "OK (315200 bytes)\n"),
    ("win", "on"): (_RESOLVE + "compile src/main.cyr -> build/p9/core.exe [x86_64] note: 586 unreachable fns "
                    f"(229063 bytes NOPed; compaction declined on {_PE})\n" + _STATS + "OK (315904 bytes)\n"),
    ("elf", "off"): (_RESOLVE + "compile src/main.cyr -> build/p9/store.elf [x86_64] note: 1042 unreachable fns "
                     "(408682 bytes — set CYRIUS_DCE=1 to eliminate, CYRIUS_DCE_VERBOSE=1 to list)\n" + _STATS
                     + "OK (506536 bytes)\n"),
    ("aarch64", "off"): (_RESOLVE + "compile src/main.cyr -> build/p9/store.aarch64 [aarch64] note: 1042 unreachable "
                         f"fns (477116 bytes — set CYRIUS_DCE=1 to NOP-fill them; no compaction on {_AARCH}; "
                         "CYRIUS_DCE_VERBOSE=1 to list)\n" + _STATS + "OK (592336 bytes)\n"),
    ("win", "off"): (_RESOLVE + "compile src/main.cyr -> build/p9/store.exe [x86_64] note: 1016 unreachable fns "
                     f"(458751 bytes — set CYRIUS_DCE=1 to NOP-fill them; no compaction on {_PE}; "
                     "CYRIUS_DCE_VERBOSE=1 to list)\n" + _STATS + "OK (584704 bytes)\n"),
}
_ELIM = "note: 237308 bytes of dead code eliminated\n"
_ADV = "warning: large static data (137480 bytes) — consider alloc() for buffers >4KB\n"
_DUP = ("compile src/main.cyr -> build/p9/instinct.elf [x86_64] warning:src/mathx.cyr:657:1: duplicate fn "
        "'jnt_error_name' (last definition wins; first defined in lib/jantu.cyr)\n")

# cyrius.cyml's sections that P9 reads, as the tree writes them (comments and the other keys cut).
_DEPS = (("jantu", "2.2.0"), ("bodh", "2.1.0"), ("sangha", "2.0.3"), ("sharira", "2.2.0"), ("jivanu", "2.1.0"),
         ("mastishk", "2.1.0"), ("tanmatra", "2.2.0"), ("patra", "1.17.3"))
_MANIFEST = ('[package]\nname = "bhava"\ncyrius = "6.7.24"\n\n[build]\nentry = "src/main.cyr"\ndce = true\n\n'
             '# stdlib leaves\n[deps]\nstdlib = ["string", "fmt", "alloc", "str", "syscalls", "io", "math", '
             '"chrono"]\n\n'
             + "".join(f'[deps.{d}]\ngit = "https://github.com/MacCracken/{d}.git"\ntag = "{t}"\n'
                       f'modules = ["dist/{d}.cyr"]\noptional = true\n\n' for d, t in _DEPS)
             + '[deps.jantu64]\ngit = "https://github.com/MacCracken/jantu.git"\ntag = "2.2.0"\n'
             'modules = ["dist/jantu-f64.cyr"]\noptional = true\n\n'
             '[deps.sharira64]\ngit = "https://github.com/MacCracken/sharira.git"\ntag = "2.2.0"\n'
             'modules = ["dist/sharira-f64.cyr"]\noptional = true\n\n'
             + '[features]\ndefault = []\ninstinct = ["jantu"]\npsychology = ["bodh"]\nsociology = ["sangha"]\n'
             'physiology = ["sharira"]\nmicrobiology = ["jivanu"]\nneuroscience = ["mastishk"]\n'
             'atomic_time = ["tanmatra"]\nstore = ["patra"]\ninstinct64 = ["jantu64"]\n'
             'physiology64 = ["sharira64"]\n\n[test]\nstdlib = ["assert", "bench", "overflow"]\n\n'
             '[lib]\nmodules = [\n    "src/constants.cyr",\n    "src/mathx.cyr",\n]\n')


def _block(dep, key):
    """The `key` line of [deps.<dep>] in _MANIFEST, with its block's modules line before it (a unique anchor)."""
    return f'modules = ["dist/{dep}.cyr"]\noptional = true' if key == "optional" else f'modules = ["dist/{dep}.cyr"]'


# (what, [(old, new), ...] applied to _MANIFEST, the problems manifest_problems must find). Flagged: round 2's faults
# (the fixer's and the verifier's) and more; passed: the forms cyrius reads the same way.
_MANIFESTS = [
    ("the manifest as the tree writes it", [], 0),
    ("default = [\"instinct\"] (carries() catches a default, at build time)",
     [("default = []", 'default = ["instinct"]')], 0),
    ("default = [\"atomic_time\"]", [("default = []", 'default = ["atomic_time"]')], 0),
    ("a header with a trailing comment", [("[deps.jantu]\n", "[deps.jantu]  # D5: instinct's sibling\n")], 0),
    ("a comment holding a quoted '#'", [("[deps.bodh]\n", '# the "#2" sibling, "quoted"\n[deps.bodh]\n')], 0),
    ("modules over three lines, with a comment", [(_block("jantu", "modules"),
                                                   'modules = [\n    "dist/jantu.cyr",   # its one bundle\n]')], 0),
    ("optional = true with a comment", [(_block("tanmatra", "optional"),
                                         _block("tanmatra", "optional") + "  # D5: a plain build takes none")], 0),
    ("optional=true with no spaces", [(_block("sangha", "optional"), 'modules = ["dist/sangha.cyr"]\noptional=true')],
     0),
    ("instinct = [\"jantu\"]  # D5", [('instinct = ["jantu"]', 'instinct = ["jantu"]  # D5')], 0),
    ("optional = false in [deps.jantu]", [(_block("jantu", "optional"),
                                           'modules = ["dist/jantu.cyr"]\noptional = false')], 1),
    ("optional dropped from [deps.jantu]", [(_block("jantu", "optional"), _block("jantu", "modules"))], 1),
    ("optional dropped from [deps.tanmatra]", [(_block("tanmatra", "optional"), _block("tanmatra", "modules"))], 1),
    ("optional dropped from [deps.patra]", [(_block("patra", "optional"), _block("patra", "modules"))], 1),
    ("optional = \"true\" (quoted) in [deps.patra]", [(_block("patra", "optional"),
                                                       'modules = ["dist/patra.cyr"]\noptional = "true"')], 1),
    ("optional = True in [deps.bodh]", [(_block("bodh", "optional"), 'modules = ["dist/bodh.cyr"]\noptional = True')],
     1),
    ("optional = false, then optional = true, in [deps.sangha]",
     [(_block("sangha", "optional"), 'modules = ["dist/sangha.cyr"]\noptional = false\noptional = true')], 1),
    ("a second [deps.jantu] block with optional = false", [("[features]\n",
                                                            "[deps.jantu]\noptional = false\n\n[features]\n")], 1),
    ("modules = [] in [deps.jantu]", [(_block("jantu", "modules"), "modules = []")], 1),
    ("two modules in [deps.jantu]", [(_block("jantu", "modules"),
                                      'modules = ["dist/jantu.cyr", "dist/jantu_extra.cyr"]')], 1),
    ("modules given twice in [deps.jantu]", [(_block("jantu", "modules"),
                                              _block("jantu", "modules") + "\n" + _block("jantu", "modules"))], 1),
    ("single-quoted modules in [deps.bodh]", [(_block("bodh", "modules"), "modules = ['dist/bodh.cyr']")], 1),
    ("an unclosed modules array in [deps.jivanu] (it swallows [deps.mastishk])",
     [(_block("jivanu", "modules"), 'modules = ["dist/jivanu.cyr"')], 2),
    ("[deps.jivanu] renamed [deps.jivanu2]", [("[deps.jivanu]", "[deps.jivanu2]")], 1),
    ("no [deps.sharira] block", [('[deps.sharira]\ngit = "https://github.com/MacCracken/sharira.git"\ntag = "2.2.0"\n'
                                  + _block("sharira", "optional") + "\n\n", "")], 1),
    ("a feature added", [('store = ["patra"]', 'store = ["patra"]\nextra = ["jantu"]')], 1),
    ("instinct dropped from [features]", [('instinct = ["jantu"]\n', "")], 1),
    ("instinct given no dependency", [('instinct = ["jantu"]', "instinct = []")], 1),
    ("instinct given two dependencies", [('instinct = ["jantu"]', 'instinct = ["jantu", "bodh"]')], 1),
    ("instinct given twice in [features]", [('instinct = ["jantu"]', 'instinct = ["jantu"]\ninstinct = ["jantu"]')], 1),
    ("atomic_time spelled atomic-time", [('atomic_time = ["tanmatra"]', 'atomic-time = ["tanmatra"]')], 2),
    ("a '#' inside a dependency's quoted name", [('instinct = ["jantu"]', 'instinct = ["jantu#1"]')], 1),
    ("no [features] header (its lines fall into [deps.sharira64])", [("[features]\n", "")], 10),
    ("physiology64 dropped from [features]", [('physiology64 = ["sharira64"]\n', "")], 1),
    ("[deps.jantu64] given jantu's f32 bundle", [('modules = ["dist/jantu-f64.cyr"]', 'modules = ["dist/jantu.cyr"]')],
     1),
    ("optional dropped from [deps.sharira64]", [('modules = ["dist/sharira-f64.cyr"]\noptional = true',
                                                 'modules = ["dist/sharira-f64.cyr"]')], 1),
]


def _elf(machine, secs, klass=2):
    """A 64-bit little-endian ELF image with these sections ({name: size}) and nothing else."""
    names = b"\0" + b"".join(n.encode() + b"\0" for n in [*secs, ".shstrtab"])
    rows, at = [(0, 0, 0, 0, 0, 0)], 1
    for n, size in secs.items():
        rows.append((at, 1, 0, 0, 0, size))
        at += len(n) + 1
    rows.append((at, 3, 0, 0, 64, len(names)))
    hdr = bytearray(64)
    hdr[:6] = b"\x7fELF" + bytes([klass, 1])
    struct.pack_into("<H", hdr, 0x12, machine)
    struct.pack_into("<Q", hdr, 0x28, 64 + len(names))
    struct.pack_into("<HHH", hdr, 0x3A, 64, len(rows), len(rows) - 1)
    return bytes(hdr) + names + b"".join(struct.pack("<IIQQQQ", *r) + bytes(24) for r in rows)


def _pe(machine, secs, sig=b"PE\0\0"):
    """A PE image with these sections ({name: virtual size}) and nothing else."""
    hdr = bytearray(64 + 24)
    hdr[:2] = b"MZ"
    struct.pack_into("<I", hdr, 0x3C, 64)
    hdr[64:68] = sig
    struct.pack_into("<HH", hdr, 68, machine, len(secs))
    return bytes(hdr) + b"".join(n.encode().ljust(8, b"\0") + struct.pack("<I", v) + bytes(28) for n, v in secs.items())


# _Host's model of what the core's build has (static data, strings and code in bytes, unreachable fns) and of what each
# feature adds to it (static data, unreachable fns): the x86_64 ELF table's core, and each single less the core
# (2026-12-26, cyrius 6.7.24), the same on every target; no single changes the core's strings. Added up, they put each
# of the 39 sets past the line exactly where SHAPE records 'A': nowhere. The largest sum is `full`'s, 51,488 B, 79,584
# under the line; the real build of `full` has 51,472 B.
_CORE = (43104, 23081, 48768, 4124)
_ADDS = {"instinct": (2000, 541), "psychology": (752, 316), "sociology": (176, 391), "physiology": (672, 755),
         "microbiology": (624, 397), "neuroscience": (560, 893), "atomic_time": (624, 326), "store": (2976, 411)}


class _Host:
    """A stand-in for Host: no process and no file. Its compile() models `cyrius build` from its command line and
    environment: the target from --aarch64 or --win (an x86_64 ELF without either), the features from --features (an
    unknown one, or another entry, is refused), a build without the caller's CYRIUS_HOME refused (envs() keeps it, so
    this holds main to the host's environment), DCE off when CYRIUS_DCE=0, the stats when CYRIUS_STATS=1, the
    advisory past the line, the binary kept in memory under the path the command names. Its spawn() models the
    runners: a binary starts only under its own (none for x86_64 ELF, qemu-aarch64, wine); wine prints CRLF, and
    fixme lines to stderr without WINEDEBUG=-all; LD_DEBUG, and QEMU_STRACE under qemu, print to stderr. `extra` adds
    static data to every set (an unused global in the core), `fail` names binaries whose build fails, `warn` binaries
    whose build prints a warning line, `dceoff` targets whose builds' notes say DCE is off, `noisy` targets whose runs
    print to stderr, `flaky` targets where each binary's first run prints to stderr (a cold wine's first start),
    `missing` tools that are not on PATH."""

    def __init__(self, environ=None, missing=(), extra=0, fail=(), noisy=(), flaky=(), dceoff=(), warn=()):
        self.environ = dict(environ or {"PATH": "/usr/bin", "HOME": "/home/p9", "USER": "p9", "CYRIUS_HOME": "/c"})
        self.missing, self.extra, self.fail, self.noisy = set(missing), extra, set(fail), set(noisy)
        self.flaky, self.dceoff, self.warn = set(flaky), set(dceoff), set(warn)
        self.kinds, self.ran, self.compiles, self.spawns, self.prepared = {}, set(), 0, 0, False

    def which(self, tool):
        return None if tool in self.missing else f"/usr/bin/{tool}"

    def version(self, env):
        return "cyrius 6.7.24"

    def manifest(self):
        return _MANIFEST

    def prepare(self):
        self.prepared = True

    def compile(self, cmd, env, logp, binp):
        self.compiles += 1
        args = cmd[2:]
        kind = "aarch64" if "--aarch64" in args else "win" if "--win" in args else "elf"
        feats = args[args.index("--features") + 1].split(",") if "--features" in args else []
        if cmd[:2] != ["cyrius", "build"] or args[-2] != ENTRY or any(f not in _ADDS for f in feats):
            return 1, f"error: cyrius build refuses {' '.join(cmd)}\n", None
        if env.get("CYRIUS_HOME") != self.environ.get("CYRIUS_HOME"):
            return 1, f"error: cyrius build without the caller's CYRIUS_HOME ({env.get('CYRIUS_HOME')})\n", None
        if Path(args[-1]).name in self.fail:
            return 1, f"compile {ENTRY} -> {args[-1]} error:src/main.cyr:1:1: p9 fault\n", None
        static = _CORE[0] + self.extra + sum(_ADDS[f][0] for f in feats)
        strings, code = _CORE[1], _CORE[2] + 1000 * len(feats)
        dead = _CORE[3] + sum(_ADDS[f][1] for f in feats)
        if kind == "win":
            img = _pe(0x8664, {".text": code, ".rdata": static + strings})
        else:
            img = _elf(183 if kind == "aarch64" else 62, {".text": code, ".data": 1000, ".bss": static - 1000,
                                                          ".rodata": strings})
        log = _LOG[kind, "off" if env.get("CYRIUS_DCE") == "0" or kind in self.dceoff else "on"]
        log = _DUP + log if Path(args[-1]).name in self.warn else log
        if env.get("CYRIUS_STATS") != "1":
            log = log.replace(_STATS, "")
        log = re.sub(r"OK \(\d+ bytes\)", f"OK ({len(img)} bytes)", log).replace("string_data: 1601 /",
                                                                                 f"string_data: {strings} /")
        log = re.sub(r"note: \d+ unreachable fns", f"note: {dead} unreachable fns", log)
        if static > 131072:
            log = log.replace("OK (", _ADV.replace("137480", str(static)) + "OK (")
        if ROOT / args[-1] != binp:
            return 0, log, None
        self.kinds[binp] = kind
        return 0, log, img

    def spawn(self, row, runner, env):
        self.spawns += 1
        kind = self.kinds.get(row["bin"])
        if kind is None or list(runner) != {"elf": [], "aarch64": ["qemu-aarch64"], "win": ["wine"]}[kind]:
            return "not started: [Errno 8] Exec format error", b"", b""
        first = row["bin"] not in self.ran
        self.ran.add(row["bin"])
        err = b"p9 fault\n" if kind in self.noisy else b""
        err += b"wine: created the configuration directory\n" if kind in self.flaky and first else b""
        err += b"ld.so: debug\n" if "LD_DEBUG" in env else b""
        err += b"qemu: strace\n" if kind == "aarch64" and "QEMU_STRACE" in env else b""
        err += b"fixme:p9\n" if kind == "win" and env.get("WINEDEBUG") != "-all" else b""
        return 0, b"bhava ready\r\n" if kind == "win" else b"bhava ready\n", err


def _case(fails, what, fn):
    """Runs one case; an exception, or a false result, is that case's failure."""
    try:
        ok = fn()
    except (Exception, SystemExit) as e:   # a weakened check may raise, or exit: that fails the case, never the run
        ok = f"raised {type(e).__name__}: {e}"
    if ok is not True:
        fails.append(f"{what}{': ' + ok if isinstance(ok, str) else ''}")


def _cases(m):
    """Every case against the module `m` (this file, or a mutant of it): (failures, {group: cases})."""
    fails, n = [], {}

    def group(name, k):
        n[name] = n.get(name, 0) + k

    # dce_state: the six shapes, and the notes that are neither.
    want = [(t, s, _LOG[t, s], s) for t in TARGETS for s in ("on", "off")]
    want += [("elf", "on, no eliminated line", _LOG["elf", "on"].replace("note: 207334 bytes of dead code eliminated\n",
                                                                         ""), "neither"),
             ("aarch64", "on, an eliminated line", _LOG["aarch64", "on"] + _ELIM, "neither"),
             ("win", "on, an eliminated line", _LOG["win", "on"] + _ELIM, "neither"),
             ("elf", "on, two eliminated lines", _LOG["elf", "on"] + _ELIM, "neither"),
             ("elf", "off, an eliminated line", _LOG["elf", "off"] + _ELIM, "neither"),
             ("aarch64", "off, an eliminated line", _LOG["aarch64", "off"] + _ELIM, "neither"),
             ("elf", "another tail", "note: 3 unreachable fns (12 bytes kept)\nOK (1 bytes)\n", "neither"),
             ("elf", "two unreachable-fns notes", _LOG["elf", "on"] + _LOG["elf", "on"], "unread"),
             ("aarch64", "no note", "OK (315200 bytes)\n", "unread")]
    for t, what, log, w in want:
        _case(fails, f"dce_state, {t} {what}", lambda: m.dce_state(log, t)[0].split(" ")[0] == w or
              f"gave {m.dce_state(log, t)[0]!r}, not {w!r}")
    group("DCE notes", len(want))

    # read_log: the advisory once, every other warning line (anywhere on a line, in any case), DCE as asked.
    logs = [("elf clean", "elf", _LOG["elf", "on"], False, (None, 0, 0, "on")),
            ("the advisory", "elf", _LOG["elf", "on"] + _ADV, False, (137480, 0, 0, "on")),
            ("the advisory twice", "elf", _LOG["elf", "on"] + _ADV + _ADV, False, (137480, 1, 1, "on")),
            ("a warning after the banner", "elf", _DUP + _LOG["elf", "on"], False, (None, 1, 1, "on")),
            ("two warning lines", "elf", _DUP + _DUP + _LOG["elf", "on"], False, (None, 2, 1, "on")),
            ("the advisory after the banner", "elf", "compile src/main.cyr -> build/p9/x.elf [x86_64] " + _ADV
             + _LOG["elf", "on"], False, (137480, 0, 0, "on")),
            ("a capitalized Warning", "win", _LOG["win", "on"] + "Warning: something\n", False, (None, 1, 1, "on")),
            ("a lib/ warning", "aarch64", "warning:lib/bayan.cyr:12:3: x\n" + _LOG["aarch64", "on"], False,
             (None, 1, 1, "on")),
            ("DCE off, not asked", "elf", _LOG["elf", "off"], False, (None, 0, 1, "off")),
            ("DCE off, asked", "elf", _LOG["elf", "off"], True, (None, 0, 0, "off")),
            ("DCE off, asked, PE", "win", _LOG["win", "off"], True, (None, 0, 0, "off")),
            ("DCE on, off asked", "aarch64", _LOG["aarch64", "on"], True, (None, 0, 1, "on")),
            ("DCE on, aarch64, no eliminated line", "aarch64", _LOG["aarch64", "on"], False, (None, 0, 0, "on")),
            ("ELF without compaction", "elf", _LOG["elf", "on"].replace(
                "note: 207334 bytes of dead code eliminated\n", ""), False, (None, 0, 1, "neither"))]
    for what, t, log, nodce, w in logs:
        def one(t=t, log=log, nodce=nodce, w=w):
            r = m.new_row("core", t)
            m.read_log(r, log, nodce)
            got = (r["advisory"], len(r["warnings"]), len(r["problems"]), r["dce"].split(" ")[0])
            return got == w or f"gave (advisory, warnings, problems, DCE) {got}, not {w}"
        _case(fails, f"read_log, {what}", one)
    _case(fails, "read_log, the dead fns and the hint", lambda: (lambda r: (m.read_log(
        r, _LOG["elf", "on"] + "  hint: 4096 bytes inside 3 unreachable fn(s)\n", False),
        (r["dead"], r["deadb"], r["hint"]) == (613, 207334, (4096, 3)))[1])(m.new_row("core", "elf")))
    group("build logs", len(logs) + 1)

    # read_binary: ELF and PE section tables against cycc's reports.
    elf = {".text": 11424, ".data": 9224, ".bss": 42000, ".rodata": 1601}
    bins = [("elf clean", "elf", _elf(62, elf), ["1601"], None, 0, (51224, 1601, 11424)),
            ("elf at the advisory", "elf", _elf(62, {**elf, ".bss": 128256}), ["1601"], 137480, 0,
             (137480, 1601, None)),
            ("elf over the line, no advisory", "elf", _elf(62, {**elf, ".bss": 128256}), ["1601"], None, 1, None),
            ("elf under the line, an advisory", "elf", _elf(62, elf), ["1601"], 51224, 1, None),
            ("elf, the advisory's count off", "elf", _elf(62, {**elf, ".bss": 128256}), ["1601"], 137400, 1, None),
            ("elf, the advisory's count 8 B over", "elf", _elf(62, {**elf, ".bss": 128256}), ["1601"], 137488, 1,
             None),
            ("elf at the line exactly, no advisory", "elf", _elf(62, {**elf, ".bss": LINE - 9224}), ["1601"], None, 0,
             None),
            ("elf a byte past the line", "elf", _elf(62, {**elf, ".bss": LINE - 9223}), ["1601"], 131073, 0, None),
            ("elf, .rodata against string_data", "elf", _elf(62, elf), ["1600"], None, 1, None),
            ("elf, no string_data", "elf", _elf(62, elf), [], None, 1, None),
            ("aarch64 clean", "aarch64", _elf(183, elf), ["1601"], None, 0, (51224, 1601, 11424)),
            ("aarch64, no string_data", "aarch64", _elf(183, elf), [], None, 1, None),
            ("elf, an aarch64 machine", "elf", _elf(183, elf), ["1601"], None, 1, None),
            ("aarch64, an x86_64 machine", "aarch64", _elf(62, elf), ["1601"], None, 1, None),
            ("elf, a 32-bit class", "elf", _elf(62, elf, klass=1), ["1601"], None, 1, None),
            ("elf, no .bss", "elf", _elf(62, {".text": 1, ".data": 1, ".rodata": 1601}), ["1601"], None, 1, None),
            ("elf, no .data", "elf", _elf(62, {".text": 1, ".bss": 1, ".rodata": 1601}), ["1601"], None, 1, None),
            ("elf, not an image", "elf", b"garbage", ["1601"], None, 1, None),
            ("win clean", "win", _pe(0x8664, {".text": 259672, ".rdata": 49688 + 1601}), ["1601"], None, 0,
             (49688, 1601, 259672)),
            ("win near the line", "win", _pe(0x8664, {".text": 1, ".rdata": 130000 + 2000}), ["2000"], None, 0,
             (130000, 2000, 1)),
            ("win at the advisory", "win", _pe(0x8664, {".text": 1, ".rdata": 135960 + 2000}), ["2000"], 135960, 0,
             None),
            ("win, no string_data", "win", _pe(0x8664, {".text": 1, ".rdata": 1}), [], None, 1, None),
            ("win, an arm64 machine", "win", _pe(0xAA64, {".text": 1, ".rdata": 2}), ["1"], None, 1, None),
            ("win, no PE signature", "win", _pe(0x8664, {".text": 1, ".rdata": 2}, b"PX\0\0"), ["1"], None, 1, None),
            ("win, an ELF image", "win", _elf(62, elf), ["1601"], None, 1, None)]
    for what, t, data, strings, adv, nprob, vals in bins:
        def one(t=t, data=data, strings=strings, adv=adv, nprob=nprob, vals=vals):
            r = m.new_row("core", t)
            r["advisory"] = adv
            m.read_binary(r, data, strings, len(data))
            if len(r["problems"]) != nprob:
                return f"{len(r['problems'])} problem(s), not {nprob}: {r['problems']}"
            if vals and (r["static"], r["strings"], vals[2] and r["code"]) != vals:
                return f"read (static, strings, code) {(r['static'], r['strings'], r['code'])}, not {vals}"
            return True
        _case(fails, f"read_binary, {what}", one)
    _case(fails, "read_binary, a size other than cycc reported", lambda: (lambda r: (m.read_binary(
        r, _elf(62, elf), ["1601"], 8), len(r["problems"]) == 1 and r["size"] == len(_elf(62, elf)))[1])(
        m.new_row("core", "elf")))
    for t, mach in (("elf", 62), ("aarch64", 183)):
        _case(fails, f"read_binary, {t} without string_data, by its message", lambda t=t, mach=mach: (lambda r: (
            m.read_binary(r, _elf(mach, elf), [], len(_elf(mach, elf))),
            "no string_data line" in "".join(r["problems"]))[1])(m.new_row("core", t)))
    group("binaries", len(bins) + 3)

    # verdict: a run passes only on exit 0, exactly `bhava ready`, and an empty stderr.
    runs = [(0, b"bhava ready\n", b"", True), (0, b"bhava ready\r\n", b"", True),
            (0, b"bhava ready\n", b"bhava: sakshi init failed\n", False), (0, b"bhava ready\n", b"\n", False),
            (1, b"bhava ready\n", b"", False), (0, b"bhava ready\nmore\n", b"", False),
            (0, b"p9 fault\nbhava ready\n", b"", False), (0, b"", b"", False), (0, b"bhava ready", b"", False),
            ("a timeout after 600 s", b"bhava ready\n", b"", False)]
    for rc, out, err, w in runs:
        _case(fails, f"verdict, exit {rc}, stdout {out!r}, stderr {err!r}",
              lambda rc=rc, out=out, err=err, w=w: (m.verdict(rc, out, err, "x.err") == "") == w and
              (w or ("stderr" in m.verdict(rc, out, err, "x.err")) == bool(err)))
    # run: a native run once, a run under qemu or wine twice at most (a stand-in for each attempt, no process).
    ready, crlf = b"bhava ready\n", b"bhava ready\r\n"
    tries = [("elf", [(0, ready, b"")], "ok", 0, 1), ("elf", [(1, ready, b""), (0, ready, b"")], "FAIL", 1, 1),
             ("aarch64", [(0, ready, b"x"), (0, ready, b"")], "ok*", 0, 2), ("aarch64", [(0, ready, b"")], "ok", 0, 1),
             ("win", [(1, b"", b""), (1, b"", b"")], "FAIL", 1, 2), ("win", [(0, crlf, b"")], "ok", 0, 1),
             ("aarch64", [(0, ready, b"x"), (0, ready, b"x")], "FAIL", 1, 2)]
    for t, attempts, w, nprob, ncalls in tries:
        def one(t=t, attempts=attempts, w=w, nprob=nprob, ncalls=ncalls):
            r, calls = m.new_row("core", t), []
            with contextlib.redirect_stdout(io.StringIO()):
                m.run(r, {}, lambda row, runner, env: calls.append(runner) or attempts[len(calls) - 1])
            got = (r["run"], len(r["problems"]), len(calls))
            return got == (w, nprob, ncalls) or f"gave (run, problems, attempts) {got}, not {(w, nprob, ncalls)}"
        _case(fails, f"run on {t}, {len(attempts)} attempt(s) offered, {w} wanted", one)
    group("runs", len(runs) + len(tries))

    # read_build: the exit status, one `OK (<N> bytes)`, a binary; then the log's and the binary's readings.
    img = _elf(62, elf)
    img += bytes(65472 - len(img))
    bad_log = "compile src/main.cyr -> build/p9/core.elf [x86_64] error:src/x.cyr:1:1: boom\n"
    reads = [("clean", 0, _LOG["elf", "on"], img, (0, "on", 51224)),
             ("exit 1", 1, _LOG["elf", "on"], img, (1, None, None)),
             ("a timeout", "a timeout after 600 s", _LOG["elf", "on"], img, (1, None, None)),
             ("two OK lines", 0, _LOG["elf", "on"] + "OK (65472 bytes)\n", img, (1, None, None)),
             ("no binary", 0, _LOG["elf", "on"], None, (1, None, None)),
             ("an error line", 1, bad_log, None, (1, None, None)),
             ("a warning line", 0, _DUP + _LOG["elf", "on"], img, (1, "on", 51224))]
    for what, rc, log, data, w in reads:
        def one(what=what, rc=rc, log=log, data=data, w=w):
            r = m.new_row("core", "elf")
            m.read_build(r, rc, log, data, False)
            got = (len(r["problems"]), r["dce"], r["static"])
            if what == "an error line" and "error:src/x.cyr:1:1: boom" not in "".join(r["problems"]):
                return f"the failure does not quote the error line: {r['problems']}"
            return got == w or f"gave (problems, DCE, static) {got}, not {w}: {r['problems']}"
        _case(fails, f"read_build, {what}", one)
    group("build logs", len(reads))

    # manifest_problems: the variants, each with its count.
    for what, edits, w in _MANIFESTS:
        def one(edits=edits, w=w):
            text = _MANIFEST
            for old, new in edits:
                if text.count(old) != 1:
                    return f"the self-test's edit {old!r} occurs {text.count(old)} times in _MANIFEST"
                text = text.replace(old, new)
            got = m.manifest_problems(text)
            return len(got) == w or f"{len(got)} problem(s), not {w}: {got}"
        _case(fails, f"manifest_problems, {what}", one)
    group("manifests", len(_MANIFESTS))

    # carries: each single above the core on its own target, and the core's binary none of theirs.
    def crow(name, t, static, dead, digest, code=1):
        r = m.new_row(name, t)
        r.update(code=code, static=static, strings=1601, dead=dead, digest=digest, size=65472)
        return r

    def singles(t, base, **over):
        out = []
        for i, f in enumerate(FEATURES):
            out.append(crow(f, t, *over.get(f, (base + 100 + i, base + 100 + i, f"{t}-{f}"))))
        return out
    def core():
        return crow("core", "elf", 100, 100, "elf-core")
    carry = [("clean", lambda: [core()] + singles("elf", 100), 0),
             ("the core equals instinct", lambda: [core()] + singles("elf", 100, instinct=(100, 100, "elf-core")), 2),
             ("instinct's static data equals the core's",
              lambda: [core()] + singles("elf", 100, instinct=(100, 300, "i")), 1),
             ("instinct's unreachable fns are the core's",
              lambda: [core()] + singles("elf", 100, instinct=(300, 100, "i")), 1),
             ("instinct's binary is the core's",
              lambda: [core()] + singles("elf", 100, instinct=(300, 300, "elf-core")), 1),
             ("each target against its own core", lambda: [core(), crow("core", "aarch64", 90, 90, "a-core")]
              + singles("elf", 100) + singles("aarch64", 90, instinct=(95, 95, "a-i")), 0),
             ("aarch64's instinct under aarch64's core", lambda: [core(), crow("core", "aarch64", 90, 90, "a-core")]
              + singles("elf", 100) + singles("aarch64", 90, instinct=(85, 95, "a-i")), 1),
             ("no core built", lambda: singles("elf", 100), 0),
             ("instinct not built, store the core's", lambda: [core()] + [r for r in singles(
                 "elf", 100, store=(100, 100, "elf-core")) if r["set"] != "instinct"], 2),
             ("aarch64 alone, instinct the core's", lambda: [crow("core", "aarch64", 90, 90, "a-core")] + singles(
                 "aarch64", 90, instinct=(90, 90, "a-core")), 2),
             ("a single whose sections were not read",
              lambda: [core()] + singles("elf", 100, instinct=(0, 0, "elf-core", None)), 0),
             ("a single whose DCE note was not read",
              lambda: [core()] + singles("elf", 100, instinct=(300, None, "i")), 0)]
    for what, rows, w in carry:
        def one(rows=rows, w=w):
            got = []
            m.carries(rows(), got)
            return len(got) == w or f"{len(got)} problem(s), not {w}: {got}"
        _case(fails, f"carries, {what}", one)
    group("carries", len(carry))

    # check: SHAPE and L10_CROSSINGS against rows that print the advisory where a pattern says. Since the re-pin SHAPE
    # records no set that prints it and L10_CROSSINGS no crossing, so a case that needs a recorded print or crossing
    # gives its own SHAPE or crossings.
    def srows(pats, names=None):
        rows = []
        for name in names or pats:
            for i, t in enumerate(TARGETS):
                r = m.new_row(name, t)
                r.update(size=1, advisory=140000 if pats[name][i] == "A" else None)
                rows.append(r)
        return rows

    def moved(**kw):
        return {**m.SHAPE, **kw}

    def own():
        return srows(m.SHAPE)
    # (what, the rows, the SHAPE to check against (None: the record's), the crossings (None: the record's), problems);
    # each built inside its case, so that a malformed record fails cases rather than the self-test.
    shapes = [("the records' own shape", own, None, None, 0),
              ("instinct prints on elf", lambda: srows(moved(instinct="A--")), None, None, 2),
              ("store prints on win", lambda: srows(moved(store="--A")), None, None, 2),
              ("core prints on aarch64", lambda: srows(moved(core="-A-")), None, None, 2),
              ("physiology prints, as before the re-pin", lambda: srows(moved(physiology="AAA")), None, None, 6),
              ("the core, each single and store print on elf", lambda: srows(moved(
                  **{s: "A--" for s, c, _ in m.all_sets() if c in ("core", "one", "store")})), None, None, 18),
              ("a pair starts on aarch64", lambda: srows(moved(**{"instinct+atomic_time": "-A-"})), None, None, 1),
              ("full prints", lambda: srows(moved(full="AAA")), None, None, 3),
              ("full prints, as recorded", lambda: srows(moved(full="AAA")), lambda: moved(full="AAA"), None, 0),
              ("a pair prints, as recorded", lambda: srows(moved(**{"physiology+neuroscience": "AAA"})),
               lambda: moved(**{"physiology+neuroscience": "AAA"}), None, 0),
              ("a recorded pair stops on elf", lambda: srows(moved(**{"instinct+psychology": "-AA"})),
               lambda: moved(**{"instinct+psychology": "AAA"}), None, 1),
              ("recorded bridges stop", own, lambda: moved(bridges="AAA"), None, 3),
              ("a crossing recorded, and printed", lambda: srows(moved(physiology="AAA")),
               lambda: moved(physiology="AAA"), ("physiology",), 0),
              ("a crossing printed, recorded in SHAPE alone", lambda: srows(moved(physiology="AAA")),
               lambda: moved(physiology="AAA"), None, 3),
              ("a crossing printed, another recorded", lambda: srows(moved(physiology="AAA")),
               lambda: moved(physiology="AAA"), ("neuroscience",), 3),
              ("a recorded crossing stops on win", lambda: srows(moved(physiology="AA-")),
               lambda: moved(physiology="AAA"), ("physiology",), 1),
              ("a crossing moved, SHAPE with it", lambda: srows(moved(physiology="AAA")), lambda: moved(instinct="AAA"),
               ("instinct",), 9),
              ("a set without a record", own, lambda: {k: v for k, v in m.SHAPE.items() if k != "store"}, None, 1),
              ("a record of no set", own, lambda: moved(nosuch="---"), None, 1),
              ("a record of two", own, lambda: moved(core="--"), None, 1),
              ("a record that differs by target", lambda: srows(moved(neuroscience="AA-")),
               lambda: moved(neuroscience="AA-"), ("neuroscience",), 0),
              ("it, the advisory on win too", lambda: srows(moved(neuroscience="AAA")),
               lambda: moved(neuroscience="AA-"), ("neuroscience",), 1),
              ("a failed build", lambda: [dict(r, size=None, advisory=None) for r in srows(moved(full="AAA"))],
               lambda: moved(full="AAA"), None, 0),
              ("the gate's sets on elf only", lambda: [r for r in srows(moved(full="AAA"), [
                  s for s in m.SHAPE if "+" not in s]) if r["target"] == "elf"], lambda: moved(full="AAA"), None, 0)]
    for what, rows, shape, crossings, w in shapes:
        def one(rows=rows, shape=shape, crossings=crossings, w=w):
            got = []
            m.check(rows(), got, shape and shape(), crossings)
            return len(got) == w or f"{len(got)} problem(s), not {w}: {got}"
        _case(fails, f"check, {what}", one)
    group("shapes", len(shapes))

    # problems_of: what a run adds up, so main no longer calling run(), or build() no longer calling read_build(),
    # fails.
    def grows(**over):
        rows = []
        for i, name in enumerate(s for s, c, _ in m.all_sets() if c != "pair"):
            r = m.new_row(name, "elf")
            r.update(code=1, static=100 + 100 * (i > 0) + i, dead=100 + 100 * (i > 0) + i, digest=name, size=1,
                     run="ok", advisory=140000 if m.SHAPE[name][0] == "A" else None)
            r.update(over.get(name, {}))
            rows.append(r)
        return rows
    opt = (_block("jantu", "optional"), _block("jantu", "modules"))
    sums = [("clean, --check", lambda: grows(), True, _MANIFEST, 0), ("clean", lambda: grows(), False, _MANIFEST, 0),
            ("a row's own problem", lambda: grows(core={"problems": ["x"]}), False, _MANIFEST, 1),
            ("a built row never run", lambda: grows(store={"run": "-"}), False, _MANIFEST, 1),
            ("a row neither read nor failed", lambda: grows(store={"code": None, "run": "-"}), False, _MANIFEST, 1),
            ("a failed build", lambda: grows(store={"code": None, "run": "-", "problems": ["x"]}), False, _MANIFEST,
             1),
            ("instinct carries nothing", lambda: grows(instinct={"static": 100, "dead": 100}), False, _MANIFEST, 1),
            ("instinct prints the advisory", lambda: grows(instinct={"advisory": 140000}), False, _MANIFEST, 0),
            ("it, with --check", lambda: grows(instinct={"advisory": 140000}), True, _MANIFEST, 2),
            ("optional dropped from [deps.jantu]", lambda: grows(), False, _MANIFEST.replace(*opt), 1)]
    for what, rows, do_check, text, w in sums:
        def one(rows=rows, do_check=do_check, text=text, w=w):
            got = m.problems_of(rows(), do_check, text)
            return len(got) == w or f"{len(got)} problem(s), not {w}: {got}"
        _case(fails, f"problems_of, {what}", one)
    group("runs added up", len(sums))

    # envs: the two environments, exactly (a build: the caller's less every CYRIUS_* but CYRIUS_HOME, plus
    # CYRIUS_STATS=1, and CYRIUS_DCE=0 with --no-dce; a run: PATH, HOME, LANG=C.UTF-8, WINEDEBUG=-all, and WINEPREFIX
    # and USER when set), and the caller's left as it was.
    caller = {"PATH": "p", "HOME": "h", "USER": "u", "WINEPREFIX": "w", "LANG": "x", "LD_PRELOAD": "l",
              "CYRIUS_HOME": "c", "CYRIUS_DEFINES": "d", "CYRIUS_DCE": "0", "CYRIUS_STATS": "0", "WINEDEBUG": "+all",
              "LD_DEBUG": "all", "QEMU_STRACE": "1"}
    kept = {k: v for k, v in caller.items() if k not in ("CYRIUS_DEFINES", "CYRIUS_DCE", "CYRIUS_STATS")}
    run_env = {"PATH": "p", "HOME": "h", "LANG": "C.UTF-8", "WINEDEBUG": "-all", "WINEPREFIX": "w", "USER": "u"}
    sparse = {"CYRIUS_HOME": "c", "WINEPREFIX": "", "LANG": "x", "CYRIUS_DCE": "1"}
    environs = [("a full caller", caller, False, ({**kept, "CYRIUS_STATS": "1"}, run_env)),
                ("a full caller, --no-dce", caller, True, ({**kept, "CYRIUS_STATS": "1", "CYRIUS_DCE": "0"}, run_env)),
                ("a sparse caller (no PATH, HOME or USER; an empty WINEPREFIX)", sparse, False,
                 ({"CYRIUS_HOME": "c", "WINEPREFIX": "", "LANG": "x", "CYRIUS_STATS": "1"},
                  {"PATH": "/usr/bin:/bin", "HOME": "/", "LANG": "C.UTF-8", "WINEDEBUG": "-all"}))]
    for what, environ, nodce, w in environs:
        def one(environ=environ, nodce=nodce, w=w):
            given = dict(environ)
            got = m.envs(given, nodce)
            if given != environ:
                return f"changed the caller's environment to {given}"
            return got == w or f"gave {got}, not {w}"
        _case(fails, f"envs, {what}", one)
    group("environments", len(environs))

    # main itself, against _Host: (what, the options, _Host's arguments, the exit status, the summary line less its
    # time, the DCE line's start, the retried runs). The summary's counts, --check, the problems, the DCE line, the
    # commands, the runners and a retry; a missing tool and a usage error (exit 2, nothing built, stderr only).
    hostile = {"PATH": "/usr/bin", "HOME": "/home/p9", "USER": "p9", "WINEPREFIX": "/w", "CYRIUS_HOME": "/c",
               "CYRIUS_DCE": "0", "CYRIUS_STATS": "0", "LD_DEBUG": "all", "QEMU_STRACE": "1", "WINEDEBUG": "+all"}
    mains = [("--check, the gate's sets", ["--check"], {}, 0, " --check: 33 builds (11 sets on 3 targets), 33 built "
              "and 33 ran clean; the advisory on 0; 0 problem(s)", "DCE on in all 33 builds", 0),
             ("--check, 86,100 B more static data (instinct and store cross)",
              ["--check", "--targets", "elf"], {"extra": 86100}, 1, " --check: 11 builds (11 sets on 1 target), 11 "
              "built and 11 ran clean; the advisory on 4; 6 problem(s)", "DCE on in all 11 builds", 0),
             ("no --check, 86,100 B more static data", ["--targets", "elf"], {"extra": 86100}, 0,
              ": 11 builds (11 sets on 1 target), 11 built and 11 ran clean; the advisory on 4; 0 problem(s)",
              "DCE on", 0),
             ("--check, 87,600 B more static data (neuroscience crosses on three targets)",
              ["--check", "--sets", "core,neuroscience,full"], {"extra": 87600}, 1, " --check: 9 builds (3 sets on 3 "
              "targets), 9 built and 9 ran clean; the advisory on 6; 9 problem(s)", "DCE on in all 9 builds", 0),
             ("a line on stderr under qemu", ["--targets", "aarch64,win"], {"noisy": {"aarch64"}}, 1,
              ": 22 builds (11 sets on 2 targets), 22 built and 11 ran clean; the advisory on 0; 11 problem(s)",
              "DCE on", 11),
             ("--check, each binary's first run under qemu or wine printing to stderr",
              ["--check", "--sets", "core,physiology"], {"flaky": {"aarch64", "win"}}, 0, " --check: 6 builds (2 sets "
              "on 3 targets), 6 built and 6 ran clean; the advisory on 0; 0 problem(s)", "DCE on in all 6 builds", 4),
             ("store's build fails on win", ["--sets", "core,store", "--targets", "win"], {"fail": {"store.exe"}}, 1,
              ": 2 builds (2 sets on 1 target), 1 built and 1 ran clean; the advisory on 0; 1 problem(s)", "DCE on", 0),
             ("a warning line in the core's ELF build", ["--sets", "core", "--targets", "elf"], {"warn": {"core.elf"}},
              1, ": 1 build (1 set on 1 target), 1 built and 1 ran clean; the advisory on 0; 1 problem(s)",
              "DCE on in all 1 build", 0),
             ("--no-dce", ["--no-dce", "--sets", "core,store"], {}, 0,
              ": 6 builds (2 sets on 3 targets), 6 built and 6 ran clean; the advisory on 0; 0 problem(s)",
              "DCE off in all 6 builds", 0),
             ("DCE off by PE's notes alone", ["--sets", "core,store"], {"dceoff": {"win"}}, 1,
              ": 6 builds (2 sets on 3 targets), 6 built and 6 ran clean; the advisory on 0; 2 problem(s)",
              "DCE by the builds' notes: on in 4, off in 2, neither in 0, of 6", 0),
             ("a hostile caller's environment", ["--check", "--sets", "core,instinct"], {"environ": hostile}, 0,
              " --check: 6 builds (2 sets on 3 targets), 6 built and 6 ran clean; the advisory on 0; 0 problem(s)",
              "DCE on in all 6 builds", 0),
             ("--all --check on elf", ["--all", "--check", "--targets", "elf"], {}, 0, " --check: 39 builds (39 sets "
              "on 1 target), 39 built and 39 ran clean; the advisory on 0; 0 problem(s)", "DCE on in all 39 builds",
              0),
             ("no qemu-aarch64", ["--sets", "core"], {"missing": {"qemu-aarch64"}}, 2, None, None, 0),
             ("no qemu-aarch64, elf and win", ["--sets", "core", "--targets", "elf,win"], {"missing": {"qemu-aarch64"}},
              0, ": 2 builds (1 set on 2 targets), 2 built and 2 ran clean; the advisory on 0; 0 problem(s)", "DCE on",
              0),
             ("no cyrius", ["--targets", "elf"], {"missing": {"cyrius"}}, 2, None, None, 0),
             ("--sets given twice", ["--sets", "core", "--sets", "store"], {}, 2, None, None, 0)]
    for what, argv, kw, status, summary, dce, retries in mains:
        def one(argv=argv, kw=kw, status=status, summary=summary, dce=dce, retries=retries):
            h, out, err = _Host(**kw), io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                got = m.main(argv, h)
            lines = out.getvalue().splitlines()
            if got != status:
                return f"exit {got}, not {status}: {lines[-1:] or 'no output'}"
            if summary is None:
                return ((h.compiles, h.prepared, lines, err.getvalue() != "") == (0, False, [], True)
                        or "built, printed to stdout, or said nothing on stderr, with a tool missing or bad options")
            if not lines or not lines[0].startswith("p9_bundles: cyrius 6.7.24; "):
                return f"the first line is {lines[:1]}, not cyrius's version and the builds"
            last = re.sub(r"; [0-9.]+ s$", "", lines[-1])
            if last != "p9_bundles" + summary:
                return f"summary {last!r}, not {'p9_bundles' + summary!r}"
            nfail = sum(ln.startswith("p9_bundles: FAILED: ") for ln in lines)
            if nfail != int(re.search(r"(\d+) problem", summary).group(1)):
                return f"{nfail} FAILED line(s), not the summary's count"
            nretry = sum(ln.endswith("; running it once more") for ln in lines)
            if nretry != retries:
                return f"{nretry} run(s) retried, not {retries}"
            if not h.prepared or not any(ln.startswith(f"p9_bundles: {dce}") for ln in lines):
                return f"build/p9/ {'prepared' if h.prepared else 'never prepared'}; no line starts {dce!r}"
            return True
        _case(fails, f"main, {what}", one)

    # --help (parse's -h, alone and after an option, is below): the docstring on stdout, exit 0, nothing on stderr,
    # nothing built or prepared.
    def helped():
        h, out, err = _Host(), io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            got = m.main(["--help"], h)
        return ((got, out.getvalue()[:9], err.getvalue(), h.compiles, h.prepared) == (0, "Probe P9:", "", 0, False)
                or f"exit {got}; stdout starts {out.getvalue()[:9]!r}; {len(err.getvalue())} B on stderr; "
                f"{h.compiles} build(s); build/p9/ {'prepared' if h.prepared else 'not prepared'}")
    _case(fails, "main, --help", helped)
    group("main runs", len(mains) + 1)

    # Host, the seam real runs take: it checks the tree's cyrius.cyml (manifest() None) and hands main the caller's
    # environment, compared by value (a copy passes; under python3 -I os.environ is not empty on this host, since
    # Python sets LC_CTYPE in a C locale when a C.UTF-8 locale exists, so an empty one fails). Constructing it touches
    # nothing; its other methods start processes or write files.
    def seam():
        h, env = m.Host(), dict(m.os.environ)
        bad = [] if h.manifest() is None else [f"manifest() gave {type(h.manifest()).__name__}, not None"]
        if h.environ != env:
            diff = {k for k in set(h.environ) | set(env) if h.environ.get(k) != env.get(k)}
            bad.append(f"environ differs from the caller's in {len(diff)} variable(s)")
        return "; ".join(bad) or True
    _case(fails, "Host checks the tree's cyrius.cyml and passes the caller's environment", seam)
    group("host seam", 1)

    # The records against each other.
    def never():
        return [s for s, c, _ in m.all_sets() if c in m.NEVER]
    recs = [("GATE holds every set but the pairs", lambda: tuple(m.GATE) == tuple(s for s, c, _ in m.all_sets()
                                                                                    if c != "pair")
             or f"GATE is {m.GATE}"),
            ("SHAPE holds one record of three for every set", lambda: sorted(m.SHAPE) == sorted(
                s for s, _, _ in m.all_sets()) and all(re.fullmatch(r"[A-]{3}", v) for v in m.SHAPE.values())),
            ("the never-classes hold the core and the eight singles", lambda: set(never()) == {"core", *FEATURES}
             or f"they hold {never()}"),
            ("SHAPE crosses a never-class set exactly where L10_CROSSINGS records it",
             lambda: [s for s in never() if ("A" in m.SHAPE[s]) != (s in m.L10_CROSSINGS)]
             + [s for s in m.L10_CROSSINGS if s not in never()] == []),
            ("FEATURE_DEPS names eight features and eight dependencies",
             lambda: len({f for f, _ in m.FEATURE_DEPS}) == 8 == len({d for _, d in m.FEATURE_DEPS}))]
    for what, fn in recs:
        _case(fails, f"records: {what}", fn)
    group("records", len(recs))

    # parse: the options, and every usage error.
    good = [([], (False, False, False, ["elf", "aarch64", "win"], 11)), (["--check", "--targets", "elf"],
            (True, False, False, ["elf"], 11)), (["--all"], (False, False, False, ["elf", "aarch64", "win"], 39)),
            (["--sets", "store,core", "--targets", "win,elf"], (False, False, False, ["elf", "win"], 2)),
            (["--no-dce"], (False, True, False, ["elf", "aarch64", "win"], 11)),
            (["--check", "--check"], (True, False, False, ["elf", "aarch64", "win"], 11)),
            (["--self-test"], (False, False, True, ["elf", "aarch64", "win"], 11))]
    for argv, w in good:
        def one(argv=argv, w=w):
            o = m.parse(argv)
            got = (o["check"], o["nodce"], o["self_test"], o["targets"], len(o["sets"]))
            return got == w or f"gave {got}, not {w}"
        _case(fails, f"parse {' '.join(argv) or '(none)'}", one)
    bad = [["--sets", "core", "--sets", "store"], ["--targets", "elf", "--targets", "win"], ["--sets", ","],
           ["--sets", "core,"], ["--sets", "core,core"], ["--sets", "nosuch"], ["--targets", "elf,"],
           ["--targets", "elf,elf"], ["--targets", "x86"], ["--sets"], ["--targets"], ["--check", "--no-dce"],
           ["--all", "--sets", "core"], ["--bogus"], ["--self-test", "--check"]]
    for argv in bad:
        def one(argv=argv):
            try:
                m.parse(argv)
            except m.Usage:
                return True
            return "accepted"
        _case(fails, f"parse {' '.join(argv)} (a usage error)", one)
    _case(fails, "parse -h (help)", lambda: m.parse(["-h"]) is None or "gave options, not None")
    _case(fails, "parse --check -h (help after an option)", lambda: m.parse(["--check", "-h"]) is None
          or "gave options, not None")
    group("option lines", len(good) + len(bad) + 2)
    return fails, n


# (the check, what the mutant does, the code's text, its replacement): each must make a case fail.
MUTANTS = [
    ("dce_state", "accepts two notes", "if len(notes) != 1:", "if not notes:"),
    ("dce_state", "drops the compaction rule", 'if tail.startswith("NOPed") and len(elim) == (1 if target == "elf" '
     'else 0):', 'if tail.startswith("NOPed"):'),
    ("dce_state", "wants compaction on PE", '(1 if target == "elf" else 0)', '(1 if target != "aarch64" else 0)'),
    ("dce_state", "accepts off with an eliminated line", 'if "set CYRIUS_DCE=1" in tail and not elim:',
     'if "set CYRIUS_DCE=1" in tail:'),
    ("read_log", "takes either DCE state", 'if row["dce"] != ("off" if nodce else "on"):',
     'if row["dce"] not in ("on", "off"):'),
    ("read_log", "reads warnings at a line's start only", 'if "warning" not in ln.lower():',
     'if not ln.startswith("warning"):'),
    ("read_log", "reads lowercase warnings only", 'if "warning" not in ln.lower():', 'if "warning" not in ln:'),
    ("read_log", "accepts the advisory twice", 'if m and row["advisory"] is None:', "if m:"),
    ("read_log", "never fails a warning line", 'if row["warnings"]:', "if False:"),
    ("read_log", "keeps one warning line", 'row["warnings"].append(ln.strip())', 'row["warnings"][:] = [ln.strip()]'),
    ("read_log", "reads the advisory at a line's start only", 'RE_ADV = re.compile(r"warning: large static data',
     'RE_ADV = re.compile(r"^warning: large static data'),
    ("read_binary", "reads PE's .rdata whole", 'row["static"] = secs[".rdata"] - row["strings"]',
     'row["static"] = secs[".rdata"]'),
    ("read_binary", "reads an ELF's .bss alone", 'secs[".data"] + secs[".bss"]', 'secs[".bss"]'),
    ("read_binary", "drops the line rule", '(row["static"] > LINE) != (row["advisory"] is not None) or ', ""),
    ("read_binary", "drops the advisory's count", ' or row["advisory"] not in (None, row["static"])', ""),
    ("read_binary", "takes the advisory's count 8 B over", 'row["advisory"] not in (None, row["static"])',
     'row["advisory"] not in (None, row["static"], row["static"] + 8)'),
    ("read_binary", "moves the line", "LINE = 131072", "LINE = 131071"),
    ("read_binary", "drops the machine", "if machine != MACHINE[target]:", "if False:"),
    ("read_binary", "drops the reported size", "if reported != len(data):", "if False:"),
    ("read_binary", "drops .rodata against string_data", 'if int(strings[0]) != row["strings"]:',
     "if False:"),
    ("read_binary", "takes aarch64 without string_data", '            if len(strings) != 1:\n                raise '
     'ValueError("no string_data line (CYRIUS_STATS=1) to hold',
     '            if target == "elf" and len(strings) != 1:\n                raise '
     'ValueError("no string_data line (CYRIUS_STATS=1) to hold'),
    ("read_binary", "takes any ELF class", 'if data[:4] != b"\\x7fELF" or data[4] != 2 or data[5] != 1:',
     'if data[:4] != b"\\x7fELF":'),
    ("read_binary", "takes a PE without its signature", 'if data[lfanew:lfanew + 4] != b"PE\\0\\0":', "if False:"),
    ("verdict", "ignores stderr", "if rc == 0 and got == READY and not err:", "if rc == 0 and got == READY:"),
    ("verdict", "ignores the exit status", "if rc == 0 and got == READY and not err:", "if got == READY and not err:"),
    ("verdict", "keeps wine's CRs", '.replace("\\r", "")', ""),
    ("verdict", "takes more after `bhava ready`", "and got == READY and", "and got.startswith(READY) and"),
    ("verdict", "takes output before `bhava ready`", "and got == READY and", "and got.endswith(READY) and"),
    ("manifest", "joins no array over lines", 'if val.startswith("[") and "]" not in val:', "if False:"),
    ("manifest", "keeps a key's last value", "out[sec].setdefault(key, []).append(val)", "out[sec][key] = [val]"),
    ("manifest", "cuts at a quoted '#'", 'elif c == "#" and not quoted:', 'elif c == "#":'),
    ("manifest_problems", "checks `default` too", ' if f != "default"}', "}"),
    ("manifest_problems", "misses a dropped feature", "if got.get(f) != want.get(f):",
     "if f in got and got.get(f) != want.get(f):"),
    ("manifest_problems", "misses a missing block", "problems.append(f\"cyrius.cyml has no [deps.{dep}] block "
     "({f}'s dependency)\")", "pass"),
    ("manifest_problems", "fails only optional = false", 'if blk.get("optional") != ["true"]:',
     'if blk.get("optional") == ["false"]:'),
    ("manifest_problems", "counts modules lines only", 'if [array(v) for v in blk.get("modules", [])] != '
     '[[f"dist/{module}.cyr"]]:', 'if len(blk.get("modules", [])) != 1:'),
    ("carries", "takes either count", 'if not (r["static"] > core["static"] and r["dead"] > core["dead"]):',
     'if not (r["static"] > core["static"] or r["dead"] > core["dead"]):'),
    ("carries", "compares a count that was not read", ' and r["dead"] is not None}', "}"),
    ("carries", "drops the binaries' comparison", 'if r["digest"] == core["digest"]:', "if False:"),
    ("carries", "holds every target to ELF's core", 'core = by.get(("core", t))', 'core = by.get(("core", "elf"))'),
    ("carries", "stops at the first single not built", "            if r is None:\n                continue",
     "            if r is None:\n                break"),
    ("carries", "stops at the first target without a core", "        if core is None:\n            continue",
     "        if core is None:\n            return"),
    ("check", "holds the pairs to the never-rule", "if got and cls[name] in NEVER and name not in crossings:",
     "if got and name not in crossings:"),
    ("check", "drops L10_CROSSINGS", "if got and cls[name] in NEVER and name not in crossings:",
     "if got and cls[name] in NEVER:"),
    ("check", "misses a set that stops printing", 'if got != want and r["size"] is not None:',
     'if got and not want and r["size"] is not None:'),
    ("check", "reads every target as elf", "want = pat[list(TARGETS).index(t)] == \"A\"", 'want = pat[0] == "A"'),
    ("check", "misses a record of no set", "if n not in every:", "if False:"),
    ("check", "misses a malformed record", 'if n not in shape or re.fullmatch(r"[A-]{3}", shape[n]) is None:',
     "if n not in shape:"),
    ("check", "drops the never-rule", "if got and cls[name] in NEVER and name not in crossings:", "if False:"),
    ("check", "skips the never-rule where SHAPE records the advisory",
     "if got and cls[name] in NEVER and name not in crossings:",
     "if got and not want and cls[name] in NEVER and name not in crossings:"),
    ("records", "L10_CROSSINGS gains physiology", "L10_CROSSINGS = ()", 'L10_CROSSINGS = ("physiology",)'),
    ("records", "SHAPE has instinct cross", '"instinct": "---", "psychology": "---"',
     '"instinct": "AAA", "psychology": "---"'),
    ("records", "SHAPE has physiology cross again", '"physiology": "---", "microbiology": "---"',
     '"physiology": "AAA", "microbiology": "---"'),
    ("records", "SHAPE has a pair print", '"physiology+neuroscience": "---"', '"physiology+neuroscience": "AAA"'),
    ("records", "SHAPE has full print", '"bridges": "---", "full": "---"', '"bridges": "---", "full": "AAA"'),
    ("records", "GATE loses store", 'GATE = ("core",) + FEATURES + ("bridges", "full")',
     'GATE = ("core",) + BRIDGES + ("bridges", "full")'),
    ("records", "store leaves the never-classes", 'NEVER = ("core", "one", "store")', 'NEVER = ("core", "one")'),
    ("read_build", "takes any exit status and OK count", "if rc != 0 or len(ok) != 1 or data is None:",
     "if data is None:"),
    ("read_build", "skips the log", "    read_log(row, log, nodce)\n    read_binary(", "    read_binary("),
    ("read_build", "skips the binary", "read_binary(row, data, RE_STRINGS.findall(log), int(ok[0]))", "pass"),
    ("run", "never retries", "for attempt in range(2 if runner else 1):", "for attempt in range(1):"),
    ("run", "retries a native run", "for attempt in range(2 if runner else 1):", "for attempt in range(2):"),
    ("run", "calls a retried pass ok", 'row["run"] = "ok" if attempt == 0 else "ok*"', 'row["run"] = "ok"'),
    ("run", "drops a failed run's problem", 'row["problems"].append(f"the run: {why}")', "pass"),
    ("problems_of", "skips the manifest", "problems = manifest_problems(text)", "problems = []"),
    ("problems_of", "drops the rows' own problems", 'own = list(r["problems"])', "own = []"),
    ("problems_of", "drops the never-run rule", 'if r["code"] is not None and r["run"] == "-":', "if False:"),
    ("problems_of", "drops the never-read rule", 'if r["code"] is None and not r["problems"]:', "if False:"),
    ("problems_of", "skips carries", "    carries(rows, problems)\n    if do_check:", "    if do_check:"),
    ("problems_of", "skips check", "if do_check:", "if False:"),
    ("parse", "takes --sets twice", "if a in given:", "if False:"),
    ("parse", "takes a target twice", "len(set(vals)) != len(vals) or ", ""),
    ("parse", "takes a set twice", "if unknown or len(set(only)) != len(only):", "if unknown:"),
    ("parse", "takes --check with --no-dce", "if do_check and nodce:", "if False:"),
    ("parse", "takes --all with --sets", "if every and only is not None:", "if False:"),
    ("parse", "takes --self-test with others", "if selftest and (len(argv) != 1):", "if False:"),
    ("parse", "drops -h", 'elif a in ("-h", "--help"):', 'elif a == "--help":'),
    ("parse", "takes help only as the first argument", 'elif a in ("-h", "--help"):',
     'elif a in ("-h", "--help") and i == 1:'),
    ("envs", "passes the caller's CYRIUS_* to cyrius", ' if not k.startswith("CYRIUS_") or k == "CYRIUS_HOME"}', "}"),
    ("envs", "drops CYRIUS_STATS=1", 'benv["CYRIUS_STATS"] = "1"', "pass"),
    ("envs", "sets nothing for --no-dce", 'benv["CYRIUS_DCE"] = "0"', "pass"),
    ("envs", "gives a run the caller's environment", 'renv = {"PATH": environ.get',
     'renv = {**environ, "PATH": environ.get'),
    ("envs", "drops WINEDEBUG=-all", ',\n            "WINEDEBUG": "-all"}', "}"),
    ("envs", "drops WINEPREFIX from a run", 'for k in ("WINEPREFIX", "USER"):', 'for k in ("USER",):'),
    ("envs", "drops HOME from a run", '"HOME": environ.get("HOME", "/"), ', ""),
    ("envs", "gives a run the caller's LANG", '"LANG": "C.UTF-8",', '"LANG": environ.get("LANG", "C.UTF-8"),'),
    ("envs", "passes LD_PRELOAD to a run", 'for k in ("WINEPREFIX", "USER"):',
     'for k in ("WINEPREFIX", "USER", "LD_PRELOAD"):'),
    ("envs", "keeps an empty WINEPREFIX", "if environ.get(k):", "if k in environ:"),
    ("envs", "strips CYRIUS_HOME", ' or k == "CYRIUS_HOME"}', "}"),
    ("envs", "passes the caller's CYRIUS_DEFINES to cyrius", 'not k.startswith("CYRIUS_")',
     'k not in ("CYRIUS_DCE", "CYRIUS_STATS")'),
    ("main", "drops --check", "problems = problems_of(rows, do_check, host.manifest())",
     "problems = problems_of(rows, False, host.manifest())"),
    ("main", "counts no problem", "problems = problems_of(rows, do_check, host.manifest())", "problems = []"),
    ("main", "exits 0 on a problem", "return 1 if problems else 0", "return 0"),
    ("main", "keeps only the built rows", "            rows.append(row)",
     '            if row["code"] is not None:\n                rows.append(row)'),
    ("main", "runs on x86_64 ELF only", 'if row["code"] is not None:\n                run(row, renv, host.spawn)',
     'if row["code"] is not None and t == "elf":\n                run(row, renv, host.spawn)'),
    ("main", "skips the runners' check", "if host.which(tool) is None:", "if False:"),
    ("main", "skips cyrius's check", 'if host.which("cyrius") is None:', "if False:"),
    ("main", "skips build/p9/'s lock", "    host.prepare()\n", ""),
    ("main", "counts every row built", 'built = sum(r["size"] is not None for r in rows)', "built = len(rows)"),
    ("main", "counts every row clean", 'clean = sum(r["run"].startswith("ok") for r in rows)', "clean = len(rows)"),
    ("main", "counts a retried pass as not clean", 'clean = sum(r["run"].startswith("ok") for r in rows)',
     'clean = sum(r["run"] == "ok" for r in rows)'),
    ("main", "exits 0 on a usage error", "return usage(str(e))", "return 0"),
    ("main", "--help falls through", "        print(__doc__)\n        return 0\n", "        print(__doc__)\n"),
    ("main", "reads os.environ, not the host's", "envs(host.environ, nodce)", "envs(os.environ, nodce)"),
    ("main", "runs only a build with no problem",
     'if row["code"] is not None:\n                run(row, renv, host.spawn)',
     'if row["code"] is not None and not row["problems"]:\n                run(row, renv, host.spawn)'),
    ("dce_line", "calls a mixed state on", 'if states.count("on") == n:', 'if "on" in states:'),
    ("dce_line", "calls a mixed state off", 'if states.count("off") == n:', 'if "off" in states:'),
    ("build", "drops the target's flags", '["cyrius", "build", *flags]', '["cyrius", "build"]'),
    ("build", "drops the features", '(["--features", ",".join(feats)] if feats else [])', "[]"),
    ("build", "skips read_build", "    read_build(row, rc, log, data, nodce)\n    return row", "    return row"),
    ("records", "aarch64 runs natively", '"aarch64": (["--aarch64"], "aarch64", ["qemu-aarch64"]),',
     '"aarch64": (["--aarch64"], "aarch64", []),'),
    ("records", "win runs natively", '"win": (["--win"], "exe", ["wine"]),', '"win": (["--win"], "exe", []),'),
    ("run", "starts every binary natively", "rc, out, err = start(row, runner, env)",
     "rc, out, err = start(row, [], env)"),
    ("Host", "checks the self-test's manifest", "        return None\n\n    def prepare",
     "        return _MANIFEST\n\n    def prepare"),
    ("Host", "passes main no environment", "self.environ, self.lock = os.environ, None",
     "self.environ, self.lock = {}, None"),
]


def self_test():
    """Every case against this file, then against each mutant; exit 0 when the cases pass and every mutant fails one."""
    t0 = time.monotonic()
    try:
        fails, n = _cases(sys.modules[__name__])
    except (Exception, SystemExit) as e:   # outside any one case (each catches its own): a self-test that cannot
        fails, n = [f"the cases raised outside any case: {type(e).__name__}: {e}"], {}   # run fails, never exits
    src = Path(__file__).read_text(encoding="utf-8")
    code, mark, rest = src.partition("\n" + SELF_TEST_MARK)
    if not mark:
        fails.append("the self-test's marker line is missing: the mutants cannot be placed")
    caught = 0
    for chk, what, old, new in MUTANTS if mark else ():
        k = code.count(old)
        if k != 1:
            fails.append(f"mutant {chk}: {what}: its text occurs {k} times in the code, not once: {old!r}")
            continue
        ns = {"__name__": "p9_bundles_mutant", "__file__": __file__}
        try:
            exec(compile(code.replace(old, new) + mark + rest, f"<p9_bundles mutant: {chk}: {what}>", "exec"), ns)
            mf, _ = _cases(types.SimpleNamespace(**ns))
        except (Exception, SystemExit) as e:   # a mutant that does not even load, or exits, is caught
            mf = [f"raised {type(e).__name__}: {e}"]
        if mf:
            caught += 1
        else:
            fails.append(f"mutant {chk}: {what}: no case failed (the self-test misses it)")
    for f in fails:
        print(f"p9_bundles --self-test: FAILED: {f}")
    cases = ", ".join(f"{k} {g}" for g, k in n.items())
    if fails:
        print(f"p9_bundles --self-test: {len(fails)} failure(s); {caught} of {len(MUTANTS)} mutants caught")
        return 1
    print(f"p9_bundles --self-test: ok ({sum(n.values())} cases: {cases}; each as expected; {caught} of "
          f"{len(MUTANTS)} mutants caught; {time.monotonic() - t0:.1f} s)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
