#!/usr/bin/env python3
"""Probe P12's compiler side: scripts/p12_names.py's measured texts, compiled again (port-parity.md §14.6).

    python3 -I -B scripts/p12_matrix.py [--scratch DIR] [ROOT]

ROOT is the checkout whose scripts/p12_names.py is measured, with the release its cyrius.cyml pins (this checkout by
default). The builds run in DIR, which must not hold a cyrius.cyml: cyrius reads its manifest from the working
directory only, and a build there resolves the project's dependencies. Without --scratch they run in a new temporary
directory, removed at the end.

p12_names.py reads sources as the cyrius release its TOOLCHAIN names reads them, and runs no compiler. This tool is the
compiler side of the rules it can test by compiling, on x86_64 ELF, and runs no Rust (ADR 008). scripts/gates.sh does
not run it. A cyrius.cyml in the working directory makes cyrius run the release it pins; DIR has none, so the builds run
the `cyrius` on PATH as it is: the active release (the one ~/.cyrius/current names), unless another release's bin/ comes
first on PATH. The tool therefore compares the release `cyrius --version` names in DIR with ROOT's cyrius.cyml
[package].cyrius, and measures nothing when they differ. Run it after any change to p12_names.py's MEASURED, REFUSED or
ATTRS or to the reading they test, and on a toolchain pin move, with the new release active (or its bin/ first on PATH),
before p12_names.py's TOOLCHAIN moves (§14.6). Every other rule of §14.6 is re-read at the new tag.

What it measures:
- MEASURED: each text is built under every set of the flags p12_names reads it as testing (CYRIUS_ARCH_X86 aside, which
  an x86_64 build defines itself). A set's flags are `#define <flag> 1` lines before the text, the platform flag
  CYRIUS_ARCH_AARCH64 among them, and a main follows the text. Each build must succeed. The fns cyrius warns
  `duplicate fn '<name>'` for (6.7.24's wording; a release that rewords it shows as DIFFERS) are recorded per set.
- REFUSED: each text is built the same way under every set of its flags, and each build must fail with its error.
- ATTRS: the fns p12_names reads in the attribute-word text are called from one main, which must build and exit 7
  (each returns 0). Each other `fn atN` the text spells must be refused, `undefined function 'atN'`, when main calls it.

The output to compare with p12_names.py's rules: per text, a `== <key>` line with the flags and the fns p12_names reads
as conflicting, a line per flag set (built or FAILED, and the fns warned `duplicate fn`), and a verdict line. The
verdict is `exact` when the fns compiled twice under some set, MEASURED's list for the text and the fns p12_names reads
as conflicting are one list; otherwise it is DIFFERS, and the per-set lines show which flags compile which fn twice. For
REFUSED: the sets built and whether each was refused with the error. For ATTRS: the fns called and the exit, then each
fn p12_names does not read and whether cyrius refused it. The last line is `matrix: ok`, or `matrix: <n> problem(s)`.

Exit 0 on `matrix: ok`, 1 on a problem, and 2, with nothing measured, on a usage error, a ROOT whose cyrius.cyml
cannot be read or pins no cyrius, a DIR that holds a cyrius.cyml, no `cyrius` to run, or a `cyrius` whose release is
not the one ROOT's cyrius.cyml pins.
"""
import importlib.util
import itertools
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib

TAIL = "fn main(): i64 { return 0; }\nvar r = main();\nsyscall(60, r);\n"
USAGE = "usage: python3 -I -B scripts/p12_matrix.py [--scratch DIR] [ROOT]"


def load_names(root):
    """ROOT's scripts/p12_names.py as a module (its main does not run)."""
    spec = importlib.util.spec_from_file_location("p12_names", root / "scripts" / "p12_names.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def pinned(root):
    """ROOT's cyrius.cyml [package].cyrius: (the release, None), or (None, why there is none)."""
    try:
        man = tomllib.loads((root / "cyrius.cyml").read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as e:
        return None, f"cannot read {root / 'cyrius.cyml'} ({e})"
    pkg = man.get("package")
    pin = pkg.get("cyrius") if isinstance(pkg, dict) else None
    if not isinstance(pin, str):
        return None, f"{root / 'cyrius.cyml'} pins no cyrius ([package].cyrius)"
    return pin, None


def environment():
    """The caller's environment less every CYRIUS_* but CYRIUS_HOME: cyrius reads its build settings from the
    environment before the manifest (CYRIUS_DCE among them)."""
    return {k: v for k, v in os.environ.items() if not k.startswith("CYRIUS_") or k == "CYRIUS_HOME"}


def build(scratch, env, name, text, run=False):
    """Builds one program in scratch: (built, the build's output, the program's exit status or None)."""
    src = scratch / f"{name}.cyr"
    out = scratch / f"{name}.bin"
    src.write_bytes(text.encode())
    out.unlink(missing_ok=True)
    r = subprocess.run(["cyrius", "build", src.name, out.name], cwd=scratch, env=env, capture_output=True, text=True)
    log = r.stdout + r.stderr
    built = r.returncode == 0 and out.is_file()
    status = None
    if built and run:
        status = subprocess.run([str(out)], cwd=scratch, env=env, capture_output=True).returncode
    out.unlink(missing_ok=True)
    return built, log, status


def measured(m, scratch, env):
    """Each MEASURED text under every set of its flags; the number of problems."""
    bad = 0
    for key, (text, want) in m.MEASURED.items():
        flags = sorted(m.parse(text, f"{key}.cyr").tested - {"CYRIUS_ARCH_X86"})
        reads = m.internal(m._side(text, f"{key}.cyr"))[1]
        print(f"== {key}: flags {flags}; p12_names reads as conflicting {reads}")
        seen = set()
        for bits in itertools.product((0, 1), repeat=len(flags)):
            on = [f for f, b in zip(flags, bits) if b]
            built, log, _ = build(scratch, env, f"m_{key}", "".join(f"#define {f} 1\n" for f in on) + text + TAIL)
            dup = sorted(set(re.findall(r"duplicate fn '(\w+)'", log)))
            seen |= set(dup)
            print(f"  {' '.join(f'{f}={b}' for f, b in zip(flags, bits))}: {'built' if built else 'FAILED'}, "
                  f"duplicate fn {dup or 'none'}")
            bad += not built
        exact = sorted(seen) == sorted(want) == reads
        bad += not exact
        print(f"  compiled twice under some set: {sorted(seen)}; MEASURED lists {sorted(want)}; p12_names reads "
              f"{reads}: {'exact' if exact else 'DIFFERS'}")
    return bad


def refused(m, scratch, env):
    """Each REFUSED text under every set of its flags: refused with its error every time. The problems."""
    bad = 0
    for key, (text, error) in m.REFUSED.items():
        flags = sorted(set(re.findall(r"^#(?:ifdef|elif) (\w+)", text, re.M)))
        sets = list(itertools.product((0, 1), repeat=len(flags)))
        right = 0
        for bits in sets:
            on = [f for f, b in zip(flags, bits) if b]
            built, log, _ = build(scratch, env, f"r_{key}", "".join(f"#define {f} 1\n" for f in on) + text + TAIL)
            right += not built and error in log
        print(f"== {key}: flags {flags}: {right} of {len(sets)} sets refused with `{error}`")
        bad += len(sets) - right
    return bad


def attrs(m, scratch, env):
    """ATTRS: the fns p12_names reads build and run; each other fn the text spells is undefined. The problems."""
    bad = 0
    reads = sorted((d.name for d in m.parse(m.ATTRS, "attrs.cyr").defs if d.kind == "fn"), key=lambda s: int(s[2:]))
    spelled = sorted(set(re.findall(r"\bfn (at[0-9]+)\(", m.ATTRS)), key=lambda s: int(s[2:]))
    print(f"== ATTRS: p12_names reads {reads}; the text also spells {[f for f in spelled if f not in reads]}")
    built, log, status = build(scratch, env, "m_attrs", m.ATTRS + "fn main(): i64 { return "
                               + " + ".join(f"{c}()" for c in reads) + " + 7; }\nvar r = main();\nsyscall(60, r);\n",
                               run=True)
    print(f"  {', '.join(reads)}: {'built' if built else 'FAILED'}, exit {status}")
    bad += not (built and status == 7)
    for c in spelled:
        if c in reads:
            continue
        built, log, _ = build(scratch, env, "m_attrs", m.ATTRS + f"fn main(): i64 {{ return {c}(); }}\n"
                              "var r = main();\nsyscall(60, r);\n")
        refused = not built and f"undefined function '{c}'" in log
        print(f"  {c}: {'undefined function, build refused' if refused else 'DEFINED (or another failure)'}")
        bad += not refused
    return bad


def main(argv):
    args = list(argv)
    scratch = None
    if args[:1] == ["--scratch"] and len(args) >= 2:
        scratch = pathlib.Path(args[1]).resolve()
        args = args[2:]
    if len(args) > 1 or (args and args[0].startswith("-")):
        print(USAGE, file=sys.stderr)
        return 2
    root = pathlib.Path(args[0]).resolve() if args else pathlib.Path(__file__).resolve().parents[1]
    if not (root / "scripts" / "p12_names.py").is_file():
        print(f"p12_matrix: {root} holds no scripts/p12_names.py", file=sys.stderr)
        return 2
    pin, why = pinned(root)
    if pin is None:
        print(f"p12_matrix: {why}", file=sys.stderr)
        return 2
    if scratch is not None and (scratch / "cyrius.cyml").exists():
        print(f"p12_matrix: {scratch} holds a cyrius.cyml; a build there resolves that project's dependencies",
              file=sys.stderr)
        return 2
    if shutil.which("cyrius") is None:
        print("p12_matrix: no `cyrius` on PATH", file=sys.stderr)
        return 2
    m = load_names(root)
    own = scratch is None
    scratch = pathlib.Path(tempfile.mkdtemp(prefix="p12_matrix-")) if own else scratch
    scratch.mkdir(parents=True, exist_ok=True)
    env = environment()
    try:
        ver = subprocess.run(["cyrius", "--version"], cwd=scratch, env=env, capture_output=True, text=True)
        lines = ver.stdout.strip().splitlines()
        words = lines[0].split() if lines else []
        got = words[1] if ver.returncode == 0 and len(words) > 1 and words[0] == "cyrius" else None
        first = lines[0] if lines else "cyrius --version: nothing"
        print(f"p12_matrix: {first} on x86_64 ELF; {root / 'cyrius.cyml'} pins {pin}; p12_names.py's TOOLCHAIN is "
              f"{m.TOOLCHAIN}; builds in {scratch}", flush=True)
        if got is None:
            print(f"p12_matrix: `cyrius --version` in {scratch} printed no `cyrius <release>` line (exit "
                  f"{ver.returncode}), so the release the builds run is unknown; nothing was measured", file=sys.stderr)
            return 2
        if got != pin:
            first = shutil.which("cyrius", path=env.get("PATH")) or "no cyrius on PATH"
            print(f"p12_matrix: the builds run cyrius {got}, but "
                  f"{root / 'cyrius.cyml'} pins {pin}. No cyrius.cyml in {scratch} picks a release, so the first "
                  f"`cyrius` on PATH ({first}) runs the release it is. Activate cyrius {pin} (`cyriusly use {pin} "
                  f"--global`), or put that release's bin/ first on PATH, then run this again; nothing was measured",
                  file=sys.stderr)
            return 2
        bad = measured(m, scratch, env) + refused(m, scratch, env) + attrs(m, scratch, env)
    finally:
        if own:
            shutil.rmtree(scratch, ignore_errors=True)
    print(f"matrix: {'ok' if not bad else f'{bad} problem(s)'}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
