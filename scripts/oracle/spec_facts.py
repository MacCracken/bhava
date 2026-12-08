#!/usr/bin/env python3
"""The functional spec's facts (D17): what the tooling reads from bhava 2.1.0's text, kept as data.

    python3 -I -B scripts/oracle/spec_facts.py --check [.]     # rust-old/ present: the record is current, and the
                                                               # tools run from it without rust-old/
    python3 -I -B scripts/oracle/spec_facts.py --freeze [.]    # rust-old/ present: rewrite the record
    python3 -I -B scripts/oracle/spec_facts.py --tools [.]     # --check's step 3 alone, rust-old/ present or not: every
                                                               # tool of TOOLS runs from the record without rust-old/
    python3 -I -B scripts/oracle/spec_facts.py --stats         # the record's facts and bytes, by reader
    python3 -I -B scripts/oracle/spec_facts.py --self-test     # the codec, the record format, the guard, the judge

bhava 2.1.0, frozen in rust-old/, is the port's functional spec: read as text, never compiled or run (ADR 008). The
maintainer deletes rust-old/ after 3.0 (CLAUDE.md), and the tooling must outlive it (port plan §0, D17). So each
reader of rust-old/ is a **spec fact**: decorated `@spec_facts.fact(name, over=…)`, its answers recorded in
scripts/oracle/spec_facts.txt, one line a call:

    <reader>(<arguments>)<TAB><answer>

- **The answer is a Python literal**, written canonically (`lit`): a dict in its insertion order (readers return
  tables in the spec's order), a set's members sorted, a float as its `repr` (which round-trips exactly, `-0.0`
  included) or, for a NaN or an infinity, `f64(0x<bits>)`, its binary64 bit pattern. `parse` reads it back; it takes
  only those forms. Two answers are equal when their canonical texts are, so a NaN equals itself and `-0.0` differs
  from `0.0`.
- **Arguments are strings and integers**, so a key names one call everywhere.
- **The answers are data**: numbers, names, tables, small strings (an attribute, a signature normalized, a constant's
  initializer, kept exact where a live reader splits it), never a file's text.
- **Each fact declares its domain** (`over`: the argument tuples it is asked with, computed from other facts; a reader
  without arguments has the one call `()`). `--freeze` records every fact over its whole domain, so the record holds
  what the tools not yet written will ask too (the surface-parity tool, the Rust-test ledger and the bench record,
  port plan §6.2 and §9), and `--check` finds a stale or a missing fact without running any tool.
- **Readers that only transform their inputs are not facts**: they run live on the recorded answers (rustsrc.py's
  classification, constant evaluation, literal check, clamp grouping, the core constants' values), so a change in
  them is seen at once and the readings stay the readers' own.
- **Only a fact reads rust-old/**, apart from a SPEC_TOOLS tool under BHAVA_SPEC=check (libm_model.py --lowerings,
  text_ref.py --sites and rfc3339_ref.py --sites, each of which digests rust-old/src to hold it to SPEC_SHA256:
  --check's step 4). rustsrc.py's text accessors (module_file,
  rust_text, module_src, module_code, doc_comment) serve the facts' bodies; a tool asks a fact and never calls them,
  nor, in the default mode, opens rust-old/ itself. Every read of rust-old/ goes through `need_text`: without
  rust-old/ it raises SpecTextError, naming the tool's line that asked; while rust-old/ exists it passes, so `--check`
  runs the tools without rust-old/ to find such a read.

BHAVA_SPEC chooses where a fact's answer comes from:
- unset (the default): the record. A call it does not hold raises KeyError, naming the call. This is the only mode
  that runs once rust-old/ is gone.
- `check`: rust-old/, and each answer must equal the record (ValueError otherwise; KeyError for an unrecorded call).
  It refuses to run without rust-old/.
Any other value is refused: jivanu's `freeze` mode, which merges one run's calls into the record, is `--freeze` here,
which writes the whole record (every call is in a domain, so nothing is left for a merge to add). BHAVA_SPEC_TRACE=
<file> appends every call a process asks, one key a line, at its exit. `--check`, `--freeze` and `--tools` set their
own modes and ignore BHAVA_SPEC.

`--check` (rust-old/ present; the gates run it while rust-old/ exists):
1. every registered fact over its domain is computed from rust-old/ and must equal its line in the record: a
   **differing** fact (the spec, a reader or the record changed), a **missing** one (in a domain, not recorded) and a
   **stale** one (recorded, in no domain) each count as a difference;
2. the record's bytes must be exactly what `--freeze` writes (sorted, canonical, its header, UTF-8 with LF line ends):
   a CR, a byte-order mark, an unreadable or duplicated line is a difference;
3. each tool in TOOLS runs from the record in a view of the tree **without rust-old/** (scripts/ copied, since a tool
   finds its root from its own path; every other top-level entry but .git linked), with BHAVA_SPEC_TRACE set. Every
   call it asks must be recorded, and it must run to its end: an exit status of its own list, its last line of output
   in its summary's form where one is given, and no traceback. A required tool that is absent is a difference; an
   optional one (a tool not yet committed) is skipped with a note;
4. each tool in SPEC_TOOLS runs in the tree itself under BHAVA_SPEC=check, judged the same way: it holds rust-old/ to
   what it froze of the spec by hand beyond the facts (libm_model.py --lowerings: SITES_TEXT's widths; text_ref.py
   --sites: the receivers and argument types of its site tables; rfc3339_ref.py --sites: its chrono sites' meanings;
   each read off the text its SPEC_SHA256 names).
It exits 0 with no difference, 1 with any, and 2 when rust-old/ or the record is absent.

`--freeze` (rust-old/ present) rewrites the record from scratch, every fact over its whole domain, then runs --check's
steps 3 and 4. It refuses (exit 2) without rust-old/. Freeze after a reviewed change of the spec readers only: the
record is the spec once rust-old/ is gone.

`--tools` (M0 part 3a) runs --check's steps 2 and 3, which need no rust-old/: the record's form, then every tool of
TOOLS from the record in a view without rust-old/, judged the same way. scripts/gates.sh runs it once rust-old/ is
gone, so the gate's tools are TOOLS, never a second list (plan header, proposal (d)). It exits 0 with no problem, 1
with any (an unreadable record counts as one), and 2 without the record.

All three take `.`, the tree this script is in (the default): the record, the readers and the tools are one tree's, so
another root is refused (exit 2); run that tree's own spec_facts.py.

This is jivanu 2.0.2's scripts/oracle/spec.py (its ADR 008), with these changes: the mode variable is BHAVA_SPEC, and
its `freeze` merge is `--freeze`'s whole rewrite; each fact declares its domain, so the record is written whole and
checked for stale and missing facts, not only merged from the calls of a run; floats are written so a NaN, an infinity
and a signed zero round-trip, and answers are compared by their canonical text; the CLI has `--check`, `--freeze`,
`--tools`, `--stats` and `--self-test`; every read of rust-old/ is guarded; and the tools are run without rust-old/,
their calls traced and checked against the record, and the spec tools under BHAVA_SPEC=check. mastishk 2.0.1's
spec_values.py (its gen.py's values frozen as a Python table) is the other precedent: there the record replaced the
readers, here the readers stay and the record replays them. Stdlib only. Nothing here compiles or runs Rust (ADR 008).
"""
import ast
import atexit
import copy
import functools
import os
import pathlib
import re
import shutil
import struct
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RUST = ROOT / "rust-old"
RECORD = HERE / "spec_facts.txt"
REL = "scripts/oracle/spec_facts.txt"
MODES = ("", "check")
MODE = os.environ.get("BHAVA_SPEC", "")
if MODE not in MODES:
    raise SystemExit(f"BHAVA_SPEC={MODE!r}: expected unset or 'check' (the record is rewritten whole by "
                     f"`spec_facts.py --freeze`, not by a mode)")
TRACE = os.environ.get("BHAVA_SPEC_TRACE", "")

# The modules whose readers are facts (imported by --check and --freeze, so every fact is registered).
READERS = ("rustsrc",)
# The tools --check and --freeze run from the record without rust-old/: (argv after `python3 -I -B`, `{root}` the
# root of the tree's view; required; the exit statuses of a run that reached its end; the form of its last line of
# output then, or None). gen.py --check exits 1 for its own differences with the files on disk (a golden file absent
# or stale), which are not this check's business, but only after its summary line. libm_model.py's --report reaches
# the facts through gen.math_rows (its hook check) and measures the golden corpus, so the corpus must be written first
# (gen.py --write .); its --lowerings holds the recorded float_method_sites() to SITES_TEXT. Both need glibc's libm
# (x86_64 Linux). M0 part 2c's text and time oracles join it: gen_ucd.py --check asks the spec's rust-version
# (cargo_toml), and text_ref.py --sites and rfc3339_ref.py --sites hold the text, format, chrono and DateTime facts to
# their hand-read tables (rfc3339_ref.py runs its self-test first). A tool that reads the spec joins this list when it
# lands (scripts/surface_parity.py, scripts/rust_test_ledger.py, a bench-record script: port plan §6.2, §9), optional
# until it is committed.
TOOLS = (
    (("scripts/oracle/gen.py", "--check", "{root}"), True, (0, 1),
     r"gen --check: \d+ files, \d+ golden rows, \d+ differences"),
    (("scripts/oracle/rustsrc.py", "--self-test"), True, (0,), r"rustsrc: self-test passes \(\d+ checks\)"),
    (("scripts/oracle/rustsrc.py", "--report", "{root}"), True, (0,), None),
    (("scripts/oracle/libm_model.py", "--report", "{root}"), True, (0,),
     r"libm_model --report: glibc \S+; .*; the hook check agrees( \(.*\))?"),
    (("scripts/oracle/libm_model.py", "--lowerings", "{root}"), True, (0,),
     r"libm_model --lowerings: \d+ sites of \d+ method / width pairs, as frozen; .*"),
    (("scripts/oracle/gen_ucd.py", "--check", "{root}"), True, (0,),
     r"gen_ucd --check: Unicode \S+ \(rust-version \S+\); \d+ extracts; \d+ lowercase entries, \d+ ranges; "
     r"0 differences"),
    (("scripts/oracle/text_ref.py", "--sites", "{root}"), True, (0,),
     r"text_ref --sites: \d+ text sites \(\d+ on text\), .*, as frozen; 0 differences"),
    (("scripts/oracle/rfc3339_ref.py", "--sites", "{root}"), True, (0,),
     r"rfc3339_ref --sites: \d+ chrono sites \(.*\), .*, as frozen; 0 differences"),
)
# The tools --check and --freeze also run in the tree itself, rust-old/ present, under BHAVA_SPEC=check (same form):
# each holds rust-old/ to what it froze of the spec by hand, beyond the facts. libm_model.py's SITES_TEXT widths were
# read off the text SPEC_SHA256 names, which no fact records, so only its check mode sees a receiver's type change.
# text_ref.py's receivers and argument types and rfc3339_ref.py's site meanings were read by hand the same way, and
# under BHAVA_SPEC=check each holds rust-old/src to the same SPEC_SHA256.
SPEC_TOOLS = (
    (("scripts/oracle/libm_model.py", "--lowerings", "{root}"), True, (0,),
     r"libm_model --lowerings: \d+ sites of \d+ method / width pairs, as frozen; the spec's source is SPEC_SHA256's "
     r"text, .*"),
    (("scripts/oracle/text_ref.py", "--sites", "{root}"), True, (0,),
     r"text_ref --sites: \d+ text sites \(\d+ on text\), .*, as frozen; 0 differences"),
    (("scripts/oracle/rfc3339_ref.py", "--sites", "{root}"), True, (0,),
     r"rfc3339_ref --sites: \d+ chrono sites \(.*\), .*, as frozen; 0 differences"),
)

HEADER = [
    "# bhava 2.1.0's facts as the tooling reads them from rust-old/ (the functional spec, read as text; D17, ADR 008).",
    "# GENERATED by `python3 -I -B scripts/oracle/spec_facts.py --freeze .` while rust-old/ exists. Do not edit.",
    "# One line a call: <reader>(<arguments>)<TAB><answer as a Python literal; f64(0x…) is a float by its bits>.",
    "# `spec_facts.py --check .` recomputes every one from rust-old/; once rust-old/ is gone, this file is the spec.",
]

_REGISTRY = {}      # name -> (reader, domain)
_record = None      # key -> canonical text, as read
_values = {}        # key -> parsed value (record mode), parsed once
_live = {}          # key -> canonical text computed from rust-old/ in this process
_asked = set()      # keys asked in this process (BHAVA_SPEC_TRACE)


def set_root(root):
    """Read the spec under another repo root (its rust-old/); the record stays beside this file."""
    global ROOT, RUST
    ROOT = pathlib.Path(root).resolve()
    RUST = ROOT / "rust-old"


def set_mode(mode):
    """The mode for this process: one of MODES, or 'live' (rust-old/'s answers, compared with nothing: --check and
    --freeze compute every fact so, and compare or write in bulk)."""
    if mode not in MODES + ("live",):
        raise ValueError(f"spec_facts: mode {mode!r}")
    global MODE
    MODE = mode


def source():
    """Where answers come from, for a report's header."""
    return f"the record ({REL})" if MODE == "" else f"{RUST} (BHAVA_SPEC={MODE})"


# ── the literal codec ──

def lit(v):
    """v as a canonical Python literal: the same text on every run and host (see the module docstring)."""
    if v is None or isinstance(v, (bool, int, str)):
        return repr(v)
    if isinstance(v, float):
        if v != v or v in (float("inf"), float("-inf")):
            return f"f64(0x{struct.unpack('<Q', struct.pack('<d', v))[0]:016X})"
        return repr(v)
    if isinstance(v, tuple):
        if len(v) == 1:
            return f"({lit(v[0])},)"
        return "(" + ", ".join(lit(x) for x in v) + ")"
    if isinstance(v, list):
        return "[" + ", ".join(lit(x) for x in v) + "]"
    if isinstance(v, dict):
        return "{" + ", ".join(f"{lit(k)}: {lit(x)}" for k, x in v.items()) + "}"
    if isinstance(v, (set, frozenset)):
        return "set()" if not v else "{" + ", ".join(sorted(lit(x) for x in v)) + "}"
    raise TypeError(f"spec_facts: no literal for {type(v).__name__}: {v!r}")


def parse(text):
    """The value of a canonical literal: constants, `-` before a number, tuples, lists, dicts, sets, `set()` and
    `f64(0x…)`. Anything else raises ValueError."""
    def ev(node):
        if isinstance(node, ast.Constant) and isinstance(node.value, (str, int, float, bool, type(None))):
            return node.value
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub) and isinstance(node.operand, ast.Constant) \
                and type(node.operand.value) in (int, float):
            return -node.operand.value
        if isinstance(node, ast.Tuple):
            return tuple(ev(e) for e in node.elts)
        if isinstance(node, ast.List):
            return [ev(e) for e in node.elts]
        if isinstance(node, ast.Dict):
            if any(k is None for k in node.keys):
                raise ValueError("spec_facts: not a canonical literal: a `**` in a dict")
            return {ev(k): ev(x) for k, x in zip(node.keys, node.values)}
        if isinstance(node, ast.Set):
            return {ev(e) for e in node.elts}
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and not node.keywords:
            if node.func.id == "set" and not node.args:
                return set()
            if node.func.id == "f64" and len(node.args) == 1 and isinstance(node.args[0], ast.Constant) and \
                    type(node.args[0].value) is int and 0 <= node.args[0].value < 1 << 64:
                return struct.unpack("<d", struct.pack("<Q", node.args[0].value))[0]
        raise ValueError(f"spec_facts: not a canonical literal: {ast.dump(node)[:80]}")
    try:
        tree = ast.parse(text, mode="eval")
    except SyntaxError as e:
        raise ValueError(f"spec_facts: unreadable literal ({e.msg})") from None
    return ev(tree.body)


def key(name, args):
    for a in args:
        if isinstance(a, bool) or not isinstance(a, (str, int)):
            raise TypeError(f"spec fact {name}: argument {a!r} is no str or int (a key names one call everywhere)")
    return f"{name}({', '.join(repr(a) for a in args)})"


# ── the record ──

def read_record(path=None):
    """{key: canonical text} of a record file, read as bytes (UTF-8; lines end at LF only, so a CR stays in its answer
    and fails the canonical form). A malformed line raises ValueError (UnicodeDecodeError is one)."""
    path = path or RECORD
    text = path.read_bytes().decode("utf-8")
    if text.startswith("\ufeff"):
        raise ValueError(f"{path.name}: a byte-order mark")
    out = {}
    for n, line in enumerate(text.split("\n"), 1):
        if not line or line.startswith("#"):
            continue
        if "\t" not in line:
            raise ValueError(f"{path.name}:{n}: no TAB between key and answer")
        k, v = line.split("\t", 1)
        if k in out:
            raise ValueError(f"{path.name}:{n}: {k} recorded twice")
        out[k] = v
    return out


def record_text(facts):
    """The record's text for {key: canonical text}: the header, then one line a fact, by key."""
    return "\n".join(HEADER + [f"{k}\t{facts[k]}" for k in sorted(facts)]) + "\n"


def _load():
    global _record
    if _record is None:
        if not RECORD.is_file():
            raise SystemExit(f"spec_facts: no record at {RECORD}: freeze it with rust-old/ present (--freeze)")
        _record = read_record()
    return _record


def _need_spec():
    if not RUST.is_dir():
        raise SystemExit(f"BHAVA_SPEC={MODE}: no rust-old/ at {RUST}: the spec can only be read while it exists "
                         f"(the default mode answers from {REL})")


class SpecTextError(RuntimeError):
    """A read of rust-old/ once it is gone: only a fact answers then (need_text)."""


def _shown(path):
    p = pathlib.Path(path)
    try:
        return p.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return str(p)


def _asker():
    """Where a read of rust-old/ was asked: the first caller outside rustsrc.py and this file, as `<path>:<line>
    (<fn>) via rustsrc.<the function it called>`; else (rustsrc asking itself) rustsrc's call chain."""
    f, inner, chain = sys._getframe(1), None, []
    while f is not None:
        base = os.path.basename(f.f_code.co_filename)
        if base not in ("rustsrc.py", "spec_facts.py"):
            via = f" via rustsrc.{inner}" if inner else ""
            return f"{_shown(f.f_code.co_filename)}:{f.f_lineno} ({f.f_code.co_name}){via}"
        if base == "rustsrc.py" and f.f_code.co_name not in ("<lambda>", "_cached"):
            inner = f.f_code.co_name
            chain.append(inner)
        f = f.f_back
    return "rustsrc.py: " + " → ".join(reversed(chain))


def need_text(path, what=None):
    """The guard on every read of rust-old/ (a file's text, a directory's listing): rustsrc calls it before each read,
    and the SPEC_TOOLS (libm_model.py --lowerings, text_ref.py --sites, rfc3339_ref.py --sites) under BHAVA_SPEC=check
    before their digest of rust-old/src, with the path (and `what`,
    the caller's own words for it, where the path alone would mislead). While rust-old/ exists it passes: a fact's
    body reads so, and so would a tool reading the spec itself, which `--check` finds by running the tools without
    rust-old/. Without rust-old/ it raises SpecTextError naming the read and the line that asked (_asker): only a fact
    answers then."""
    if RUST.is_dir():
        return
    raise SpecTextError(f"{what or _shown(path)} is read at {_asker()}, and rust-old/ is gone: the tooling reads the "
                        f"spec only through a fact, answered from {REL} (D17)")


def _write_trace():
    if TRACE and _asked:
        with open(TRACE, "a", encoding="utf-8") as f:
            f.write("".join(k + "\n" for k in sorted(_asked)))


atexit.register(_write_trace)


def _compute(name, args):
    """The canonical text of a fresh answer from rust-old/ (once per process)."""
    k = key(name, args)
    if k not in _live:
        _need_spec()
        v = _REGISTRY[name][0](*args)
        text = lit(v)
        if lit(parse(text)) != text:
            raise TypeError(f"spec fact {k}: its answer does not round-trip as a literal: {v!r}")
        _live[k] = text
    return _live[k]


def fact(name, over=None):
    """Records the decorated reader's answers under `name`; `over` returns the argument tuples it is asked with
    (default: the one call with no arguments). See the module docstring."""
    def wrap(fn):
        if name in _REGISTRY:
            raise ValueError(f"spec fact {name} registered twice")
        _REGISTRY[name] = (fn, over or (lambda: [()]))

        @functools.wraps(fn)
        def call(*args):
            k = key(name, args)
            if TRACE:
                _asked.add(k)
            if MODE == "":
                if k not in _values:
                    rec = _load()
                    if k not in rec:
                        raise KeyError(f"spec fact {k} is not in {REL}: add it to the reader's domain (`over`) and "
                                       f"freeze it while rust-old/ exists (spec_facts.py --freeze; D17)")
                    _values[k] = parse(rec[k])
                return copy.deepcopy(_values[k])
            text = _compute(name, args)
            if MODE == "check":
                rec = _load()
                if k not in rec:
                    raise KeyError(f"spec fact {k} is not recorded in {REL}")
                if rec[k] != text:
                    raise ValueError(f"spec fact {k}: the record says {rec[k][:200]}, rust-old/ says {text[:200]}")
            return parse(text)
        call.spec_fact = name
        return call
    return wrap


def domain_keys():
    """[(name, args, key)] of every registered fact over its domain (the domains read rust-old/: live modes only)."""
    out = []
    for name in sorted(_REGISTRY):
        for args in _REGISTRY[name][1]():
            out.append((name, tuple(args), key(name, args)))
    return out


# ── the CLI ──

def _import_readers(root):
    sys.path.insert(0, str(HERE))
    import importlib
    for m in READERS:
        mod = importlib.import_module(m)
        if hasattr(mod, "set_root"):
            mod.set_root(root)
    set_root(root)


def _mirror(root, into):
    """A view of the tree at `root` without rust-old/, made in the directory `into`: scripts/ copied (a tool finds its
    root, and its record, from its own path), every other top-level entry but .git and rust-old/ a symlink to the
    real one. Returns the view's root."""
    view = into / "root"
    view.mkdir()
    for p in sorted(root.iterdir()):
        if p.name in ("rust-old", ".git"):
            continue
        if p.name == "scripts":
            shutil.copytree(p, view / "scripts", symlinks=True, ignore=shutil.ignore_patterns("__pycache__"))
        else:
            (view / p.name).symlink_to(p)
    return view


def _judge(argv, codes, done, code, out, err, keys, facts, how="from the record without rust-old/"):
    """(problems, status line) of one tool's traced run (`how` it ran): every key it asked must be in `facts`, and it
    must have reached its end (an exit status in `codes`, no traceback, its last line of output of the form `done`
    when one is given)."""
    name = " ".join(argv)
    bad = sorted(keys - set(facts))
    last = next((ln for ln in reversed(out.split("\n")) if ln.strip()), "")
    elast = next((ln for ln in reversed(err.split("\n")) if ln.strip()), "")
    ended = code in codes and "Traceback (most recent call last)" not in err and \
        (done is None or re.fullmatch(done, last) is not None)
    line = f"  {name:<48} exit {code}, {len(keys)} facts asked, {len(bad)} unrecorded" + \
        (f"  ({last[:100]})" if last else "")
    problems = [f"spec_facts: {name} asks {k}, which the record does not hold" for k in bad]
    if not ended:
        problems.append(f"spec_facts: {name} did not run to its end {how} (exit {code}): {(elast or last)[:400]}")
    return problems, line


def _run_tools(root, tools, base, mode, how, trace, facts):
    """Runs each tool of `tools` (TOOLS' form) found in `root`, from the tree `base` (`{root}` in its argv) with
    BHAVA_SPEC=`mode` and BHAVA_SPEC_TRACE=`trace`, each judged (_judge); returns (problems, lines, keys asked)."""
    problems, lines, asked = [], [], set()
    for argv, required, codes, done in tools:
        name = " ".join(argv)
        if not (root / argv[0]).is_file():
            if required:
                problems.append(f"spec_facts: {name}: the required tool {argv[0]} is absent")
                lines.append(f"  {name:<48} absent (required)")
            else:
                lines.append(f"  {name:<48} absent: optional, skipped")
            continue
        args = [a.replace("{root}", str(base)) for a in argv]
        trace.write_bytes(b"")
        env = dict(os.environ, BHAVA_SPEC=mode, BHAVA_SPEC_TRACE=str(trace))
        r = subprocess.run([sys.executable, "-I", "-B", str(base / args[0])] + args[1:], env=env, cwd=base,
                           capture_output=True, encoding="utf-8", errors="replace", timeout=600)
        keys = {k for k in trace.read_text(encoding="utf-8").split("\n") if k}
        out, err = r.stdout.replace(str(base), "{root}"), r.stderr.replace(str(base), "{root}")
        p, line = _judge(argv, codes, done, r.returncode, out, err, keys, facts, how)
        asked |= keys
        lines.append(line)
        lines += p
        problems += p
    return problems, lines, asked


def _trace_tools(root, facts):
    """Runs each tool of TOOLS from the record in a view of `root` without rust-old/, then each of SPEC_TOOLS in `root`
    itself under BHAVA_SPEC=check, all with BHAVA_SPEC_TRACE; returns (problems, lines): see the module docstring
    (--check's steps 3 and 4)."""
    with tempfile.TemporaryDirectory(prefix="spec_facts-") as tmp:
        view = _mirror(root, pathlib.Path(tmp))
        trace = pathlib.Path(tmp) / "trace"
        problems, lines, asked = _run_tools(root, TOOLS, view, "", "from the record without rust-old/", trace, facts)
        lines.append(f"  the tools asked {len(asked)} distinct facts of {len(facts)} recorded")
        p, ls, _ = _run_tools(root, SPEC_TOOLS, root, "check", "in the tree under BHAVA_SPEC=check", trace, facts)
    lines += [ln.replace("  scripts/", "  BHAVA_SPEC=check scripts/", 1) for ln in ls]
    return problems + p, lines


def _excerpts(a, b, width=110):
    """The two texts around their first difference (the common prefix elided), for a DIFFERS line."""
    k = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
    lo = max(0, k - width // 3)
    return tuple(("…" if lo else "") + s[lo:lo + width] + ("…" if len(s) > lo + width else "") for s in (a, b))


def _summary(facts):
    """{reader: (facts, bytes)}: the bytes of its lines in the record (UTF-8, each line's LF included)."""
    by = {}
    for k, v in facts.items():
        n = k.split("(", 1)[0]
        c, b = by.get(n, (0, 0))
        by[n] = (c + 1, b + len(f"{k}\t{v}\n".encode("utf-8")))
    return by


def check(root):
    """--check: the number of differences, each printed (see the module docstring); None when there is nothing to
    check (no record, no rust-old/)."""
    if not RECORD.is_file():
        print(f"spec_facts --check: no record at {REL} (--freeze with rust-old/ present)")
        return None
    if not (root / "rust-old").is_dir():
        print(f"spec_facts --check: no rust-old/ under {root}: nothing to check the record against (the default mode "
              f"answers from {REL})")
        return None
    try:
        rec = read_record()
    except ValueError as e:
        print(f"spec_facts --check: {REL} is unreadable: {e}\nspec_facts --check: 1 differences")
        return 1
    set_mode("live")
    _import_readers(root)
    want = {}
    for name, args, k in domain_keys():
        want[k] = _compute(name, args)
    bad = 0
    for k in sorted(want):
        if k not in rec:
            print(f"spec_facts --check: MISSING {k} (in its reader's domain, not recorded)")
            bad += 1
        elif rec[k] != want[k]:
            a, b = _excerpts(rec[k], want[k])
            print(f"spec_facts --check: DIFFERS {k}\n  record:   {a}\n  rust-old: {b}")
            bad += 1
    for k in sorted(set(rec) - set(want)):
        print(f"spec_facts --check: STALE {k} (recorded, in no reader's domain)")
        bad += 1
    bad += _record_form(rec, "--check")
    set_mode("")
    p, lines = _trace_tools(root, rec)
    print("\n".join(lines))
    bad += len(p)
    by = _summary(rec)
    print(f"spec_facts --check: {len(rec)} facts from {len(by)} readers, {RECORD.stat().st_size} bytes; "
          f"{bad} differences")
    return bad


def _record_form(rec, mode):
    """--check's step 2, which needs no rust-old/: the record's bytes are exactly what --freeze writes, and every
    answer is in canonical form. The number of problems, each printed."""
    bad = 0
    if RECORD.read_bytes() != record_text(rec).encode("utf-8"):
        print(f"spec_facts {mode}: {REL} is not exactly what --freeze writes (order, header, a line's form or its "
              f"line ends)")
        bad += 1
    for k, text in rec.items():
        try:
            canon = lit(parse(text))
        except ValueError as e:
            print(f"spec_facts {mode}: {k}: {e}")
            bad += 1
            continue
        if canon != text:
            print(f"spec_facts {mode}: {k}: its answer is not in canonical form")
            bad += 1
    return bad


def tools(root):
    """--tools: --check's steps 2 and 3, whether or not rust-old/ exists: the record's form (_record_form), then each
    tool of TOOLS from the record in a view of the tree without rust-old/, judged as --check judges it (it ran to its
    end, asked only recorded facts, its summary line in form). scripts/gates.sh runs it once rust-old/ is gone, so the
    gates and --check share TOOLS and the two lists cannot drift; step 1 and SPEC_TOOLS need rust-old/ and are not run.
    The number of problems; None without a record."""
    if not RECORD.is_file():
        print(f"spec_facts --tools: no record at {REL}")
        return None
    try:
        rec = read_record()
    except ValueError as e:
        print(f"spec_facts --tools: {REL} is unreadable: {e}\nspec_facts --tools: 1 problems")
        return 1
    set_mode("")
    form = _record_form(rec, "--tools")
    with tempfile.TemporaryDirectory(prefix="spec_facts-") as tmp:
        view = _mirror(root, pathlib.Path(tmp))
        trace = pathlib.Path(tmp) / "trace"
        problems, lines, asked = _run_tools(root, TOOLS, view, "", "from the record without rust-old/", trace, rec)
    print("\n".join(lines))
    print(f"  the tools asked {len(asked)} distinct facts of {len(rec)} recorded")
    print(f"spec_facts --tools: the record's form, then {len(TOOLS)} tools from the record without rust-old/; "
          f"{form + len(problems)} problems")
    return form + len(problems)


def freeze(root):
    """--freeze: rewrite the record from rust-old/, every fact over its domain; then trace the tools."""
    if not (root / "rust-old").is_dir():
        print(f"spec_facts --freeze: no rust-old/ under {root}: the record cannot be re-read (refused)",
              file=sys.stderr)
        return None
    set_mode("live")
    _import_readers(root)
    facts = {}
    for name, args, k in domain_keys():
        facts[k] = _compute(name, args)
    try:
        old = read_record() if RECORD.is_file() else {}
    except ValueError:
        old = {}
    RECORD.write_bytes(record_text(facts).encode("utf-8"))
    changed = sum(1 for k in facts if old.get(k) != facts[k])
    gone = len(set(old) - set(facts))
    print(f"spec_facts --freeze: wrote {REL}: {len(facts)} facts ({changed} new or changed, {gone} removed), "
          f"{RECORD.stat().st_size} bytes")
    set_mode("")
    global _record, _values
    _record, _values = None, {}
    p, lines = _trace_tools(root, facts)
    print("\n".join(lines))
    return len(p)


def stats():
    """--stats: the record's facts and bytes by reader; 2 without a record, 1 when it is unreadable."""
    if not RECORD.is_file():
        print(f"spec_facts --stats: no record at {REL} (--freeze with rust-old/ present)", file=sys.stderr)
        return 2
    try:
        rec = read_record()
    except ValueError as e:
        print(f"spec_facts --stats: {REL} is unreadable: {e}", file=sys.stderr)
        return 1
    by = _summary(rec)
    size = RECORD.stat().st_size
    for name in sorted(by):
        c, b = by[name]
        print(f"  {name:<36} {c:>5} facts {b:>9} bytes")
    print(f"  {'(the header)':<36} {'':>11} {size - sum(b for _, b in by.values()):>9} bytes")
    print(f"spec facts: {len(rec)} in {REL}, from {len(by)} readers, {size} bytes")
    return 0


def self_test():
    """The codec's, the record format's, the guard's, the view's and the judge's checks; returns their number."""
    n = 0

    def ok(cond, what):
        nonlocal n
        n += 1
        if not cond:
            raise AssertionError(what)

    def raises(fn, exc, what):
        try:
            fn()
        except exc as e:
            ok(True, what)
            return e
        ok(False, f"{what} did not raise")

    nan, inf = float("nan"), float("inf")
    neg_nan = struct.unpack("<d", struct.pack("<Q", 0xFFF8000000000001))[0]
    for v in (None, True, False, 0, -1, 1 << 70, "", "a\tb\n'\"\\é", 0.1, -0.0, 0.0, 5e-324, 1.7976931348623157e308,
              (), (1,), (1, "x"), [], [1, [2, (3,)]], {}, {"b": 1, "a": [2]}, {(32, "MAX"): [("m", 3)]}, set(),
              {"b", "a"}, {1: None}):
        t = lit(v)
        ok(lit(parse(t)) == t and parse(t) == v, f"round trip {v!r} -> {t}")
    ok(lit(-0.0) == "-0.0" and lit(0.0) == "0.0" and lit(-0.0) != lit(0.0), "signed zeros differ")
    ok(lit(nan) == "f64(0x7FF8000000000000)" and lit(parse(lit(nan))) == lit(nan), "NaN round trip")
    ok(lit(parse(lit(neg_nan))) == "f64(0xFFF8000000000001)", "a NaN keeps its sign and payload")
    ok(parse(lit(inf)) == inf and parse(lit(-inf)) == -inf and lit(-inf) == "f64(0xFFF0000000000000)", "infinities")
    ok(lit([nan]) == lit([nan]) and lit({"b": 1, "a": 2}) != lit({"a": 2, "b": 1}), "equality is textual")
    ok(lit({"b", "a"}) == "{'a', 'b'}" and lit((1,)) == "(1,)", "sets sorted, 1-tuples")
    for bad in ("__import__('os')", "f64(1.5)", "x", "1 + 2", "{**a}", "f64(-1)", "set([1])", "[1,"):
        raises(lambda: parse(bad), ValueError, f"parse refuses {bad!r}")
    raises(lambda: lit(object()), TypeError, "lit refuses an object")
    ok(key("rustsrc.scan_items", ("mood/types",)) == "rustsrc.scan_items('mood/types')" and
       key("r.x", ()) == "r.x()" and key("r.y", ("a", 2)) == "r.y('a', 2)", "keys")
    for a in ((True,), (1.5,), (None,)):
        raises(lambda: key("r", a), TypeError, f"key refuses {a!r}")
    text = record_text({"b()": "1", "a('x')": "[2]"})
    ok(text.split("\n")[len(HEADER)] == "a('x')\t[2]" and text.endswith("b()\t1\n"), "record order")
    ok(MODES == ("", "check"), "BHAVA_SPEC takes unset or check (no merge mode)")
    with tempfile.TemporaryDirectory(prefix="spec_facts-self-test-") as tmp:
        tmp = pathlib.Path(tmp)
        # The record is read as bytes: a CR stays in its answer (no longer canonical); a BOM, a missing TAB, a
        # duplicate or bad UTF-8 is refused.
        rec = tmp / "rec.txt"
        rec.write_bytes(record_text({"a()": "1", "b()": "[2]"}).replace("\n", "\r\n").encode("utf-8"))
        got = read_record(rec)
        ok(got == {"a()": "1\r", "b()": "[2]\r"} and lit(parse(got["a()"])) != got["a()"], "a CR stays in the answer")
        for raw, what in ((b"\xef\xbb\xbfa()\t1\n", "a BOM"), (b"a() 1\n", "no TAB"),
                          (b"a()\t1\na()\t1\n", "a duplicate"), (b"a()\t'\xff'\n", "bad UTF-8")):
            rec.write_bytes(raw)
            raises(lambda: read_record(rec), ValueError, f"read_record refuses {what}")
        # The guard: without rust-old/ a read raises, naming the tool's line; with it, it passes.
        global RUST
        saved = RUST
        try:
            RUST = tmp / "no-rust-old"
            probe = compile("need_text(path)", "/x/tool.py", "exec")
            e = raises(lambda: exec(probe, {"need_text": need_text, "path": RUST / "src" / "a.rs"}), SpecTextError,
                       "need_text without rust-old/")
            ok("/x/tool.py:1 (<module>)" in str(e) and "a.rs" in str(e), f"need_text names the asker: {e}")
            RUST = tmp
            need_text(tmp / "x.rs")
            ok(True, "need_text with rust-old/")
        finally:
            RUST = saved
        # The view: scripts/ copied, the rest linked, rust-old/ and .git left out.
        tree = tmp / "tree"
        for d in ("scripts/oracle", "rust-old/src", ".git", "src"):
            (tree / d).mkdir(parents=True)
        (tree / "scripts/oracle/t.py").write_text("x\n", encoding="utf-8")
        (tree / "cyrius.cyml").write_text("", encoding="utf-8")
        (tmp / "v").mkdir()
        view = _mirror(tree, tmp / "v")
        ok(sorted(p.name for p in view.iterdir()) == ["cyrius.cyml", "scripts", "src"] and
           not (view / "scripts").is_symlink() and (view / "scripts/oracle/t.py").is_file() and
           (view / "src").is_symlink() and (view / "src").resolve() == (tree / "src").resolve(), "the view")
    # The judge: a run counts when it reached its end and asked only recorded facts.
    facts = {"r.a()": "1"}
    gen = (("g.py", "--check"), (0, 1), r"g --check: \d+ differences")
    ok(_judge(*gen, 0, "x\ng --check: 0 differences\n", "", {"r.a()"}, facts)[0] == [], "a complete run")
    ok(_judge(*gen, 1, "g --check: 2 differences\n", "", {"r.a()"}, facts)[0] == [], "its own differences")
    ok(len(_judge(*gen, 1, "half\n", "Traceback (most recent call last):\nE: x\n", {"r.a()"}, facts)[0]) == 1,
       "a crash after some facts")
    ok(len(_judge(*gen, 2, "", "g: no rust-old/\n", set(), facts)[0]) == 1, "a refusal")
    ok(len(_judge(("t.py",), (0,), None, 0, "done\n", "", {"r.a()", "r.b()"}, facts)[0]) == 1, "an unrecorded fact")
    ok(len(_judge(("t.py",), (0,), None, 1, "", "", set(), facts)[0]) == 1, "a failing exit status")
    how = "in the tree under BHAVA_SPEC=check"
    ok(how in _judge(("t.py",), (0,), None, 1, "", "", set(), facts, how)[0][0], "the judge says how the tool ran")
    for argv, required, codes, done in TOOLS + SPEC_TOOLS:
        ok(argv[0].startswith("scripts/") and argv[0].endswith(".py") and isinstance(required, bool) and codes and
           all(isinstance(c, int) for c in codes) and (done is None or re.compile(done)), f"the tool entry {argv}")
    return n


def main(argv):
    args = argv[1:]
    if args[:1] == ["--self-test"] and len(args) == 1:
        print(f"spec_facts: self-test passes ({self_test()} checks)")
        return 0
    if args[:1] == ["--stats"] and len(args) == 1:
        return stats()
    if args[:1] in (["--check"], ["--freeze"], ["--tools"]) and len(args) <= 2:
        root = pathlib.Path(args[1]).resolve() if len(args) == 2 else ROOT
        if root != ROOT:
            print(f"spec_facts: {root} is not this script's tree ({ROOT}): the record, the readers and the tools are "
                  f"one tree's; run {root}/scripts/oracle/spec_facts.py there", file=sys.stderr)
            return 2
        if not (root / "cyrius.cyml").is_file():
            print(f"spec_facts: {root} is not bhava's repo root (no cyrius.cyml)", file=sys.stderr)
            return 2
        print(f"spec_facts: self-test passes ({self_test()} checks)", flush=True)
        bad = {"--check": check, "--freeze": freeze, "--tools": tools}[args[0]](root)
        if bad is None:
            return 2
        return 1 if bad else 0
    print(__doc__.split("\n\n")[1], file=sys.stderr)
    return 2


if __name__ == "__main__":
    # Run as the imported module, so the readers' `import spec_facts` and this CLI share one registry and one mode.
    sys.path.insert(0, str(HERE))
    import spec_facts as _sf
    sys.exit(_sf.main(sys.argv))
