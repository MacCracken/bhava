"""Vendors the correctly rounded f64 primitives bhava needs into src/crmath_data.cyr and src/crmath.cyr (ledger L1).

ADR 008 and ADR 010: every transcendental bhava 2.1.0 computes (the port plan's header row "Rust's math": exp, ln
and powf in f32 and in f64, and sin and cos in f64) goes through a correctly rounded function, at binary64 for the
f64 islands and the f64 tier, and narrowed to binary32 for the f32 tier (src/crf32.cyr). The source is
**kimiya 2.0.2** (tag `2.0.2`): two-phase (Ziv) functions on MPFR-generated tables, from + − × ÷, `f64_sqrt` and
integer bit operations only, so they give the same bits on every target, and a quiet NaN for every NaN argument (a
signaling one quieted, `x + x` or `x + y`). Their `_fast` and `_acc` paths come too, and the accurate-path internals
src/crf32.cyr's midpoint tie-break calls (`_km_exp_acc_core`, `_km_cr_pow2`, `_km_ln_acc_td`, `_km_pow_exact`,
`_km_td_mul_d`). The vendored surface is kimiya's contract (kimiya docs/architecture/001-vendored-mathx.md).

ganita 1.3.0 ships an opt-in correctly rounded tier built from these same functions, but cyrius 6.7.18 vendors ganita
1.2.15, so kimiya's set stays vendored until the pin carries ganita >= 1.3.0 (UPSTREAM(L1):
ganita:docs/development/issues/archived/2026-11-09-correctly-rounded-exp-sin-cos-hypot.md).

This is sharira 2.1.1's scripts/vendor_crmath.py (jantu's, mastishk's, pramana's and soorat's before it), with bhava's
roots and bhava's prefixes: kimiya's `_km_` → `_bhv_km_` and `_KM_` → `_BHV_KM_`. It copies the dependency closure
of the roots (functions with their doc comments, the tables and scalars of kimiya's src/mathx_data.cyr they read, and
kimiya's compile-time constants) from kimiya's git tag, read with `git show`, never its working tree. Since kimiya
2.0.2 the tables are `const` string literals, one line each, read as `load64(T + offset)` with no `&` (kimiya's
Migration (vendors), step 1). Each const line is copied byte for byte with only its name renamed, so its literal is
byte-identical to kimiya's and to every sibling's copy, and the compiler stores the bytes once in a program that links
several copies; the scalars stay `var`s. Usage, from the repo root:

    python3 -I -B scripts/vendor_crmath.py .            # write src/crmath_data.cyr and src/crmath.cyr
    python3 -I -B scripts/vendor_crmath.py . --check    # exit 1 when either differs from what the tag gives

Without ../kimiya, `--check` reports "unverified" and exits 0; scripts/gates.sh fails that outside --ci, and CI fetches
kimiya at KIMIYA_TAG beside the checkout (M0 part 3a). The tag is read as `refs/tags/<tag>`, by a git with no inherited
GIT_* variable and no system or global configuration. Stdlib only.
"""

import os
import re
import subprocess
import sys

ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith("-") else ".")
CHECK = "--check" in sys.argv
KIMIYA = os.path.join(os.path.dirname(ROOT), "kimiya")
KIMIYA_TAG = "2.0.2"
KM_ROOTS = [
    # the primitives bhava's library calls (the port plan's header row "Rust's math" and §1.2 row 10: f32 and f64
    # exp, ln and powf, f64 sin and cos)
    "_km_cr_exp", "_km_cr_ln", "_km_cr_pow", "_km_cr_sin", "_km_cr_cos",
    # their fast and accurate paths, which scripts/oracle/cr_verify.py forces separately
    "_km_cr_exp_fast", "_km_cr_exp_acc", "_km_cr_ln_fast", "_km_cr_ln_acc", "_km_cr_pow_fast", "_km_cr_pow_acc",
    "_km_cr_sin_fast", "_km_cr_sin_acc", "_km_cr_cos_fast", "_km_cr_cos_acc",
    # the accurate-path internals src/crf32.cyr's midpoint tie-break calls (`_bhv_exp_side`, `_bhv_td_side`,
    # `_bhv_ln_side`, `_bhv_pow_side`)
    "_km_exp_acc_core", "_km_cr_pow2", "_km_ln_acc_td", "_km_pow_exact", "_km_td_mul_d",
]
OUT_DATA = os.path.join(ROOT, "src", "crmath_data.cyr")
OUT_FNS = os.path.join(ROOT, "src", "crmath.cyr")


def items(text, kind):
    """{name: (start, end)} of the top-level `fn`, `var` or `const` items of text, each starting at its doc
    comment."""
    out = {}
    lines = text.split("\n")
    offs = [0]
    for ln in lines:
        offs.append(offs[-1] + len(ln) + 1)
    pat = re.compile({"fn": r"^fn (\w+)\(", "var": r"^var (\w+)", "const": r"^const (\w+)"}[kind])
    for i, ln in enumerate(lines):
        m = pat.match(ln)
        if not m:
            continue
        j = i
        while j > 0 and lines[j - 1].startswith("#"):
            j -= 1
        k = i
        if kind == "fn":
            while lines[k] != "}":
                k += 1
        elif "{" in ln and "}" not in ln:
            while not lines[k].startswith("}"):
                k += 1
        out[m.group(1)] = (offs[j], offs[k + 1])
    return out


def git_env():
    """The caller's environment less every GIT_* variable (an inherited GIT_DIR would point git elsewhere), with no
    system or global configuration."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
    return env


def git_show(repo, tag, path):
    return subprocess.run(["git", "-C", repo, "show", f"refs/tags/{tag}:{path}"], capture_output=True, text=True,
                          check=True, env=git_env()).stdout


def git_commit(repo, tag):
    return subprocess.run(["git", "-C", repo, "rev-parse", "--short", f"refs/tags/{tag}^{{commit}}"],
                          capture_output=True, text=True, check=True, env=git_env()).stdout.strip()


def rename(text):
    """kimiya's names to bhava's. A comment line the longer prefix pushes past 120 columns is wrapped at its
    last space before them (lint's limit); nothing else changes."""
    text = re.sub(r"\b_km_", "_bhv_km_", text)
    text = re.sub(r"\b_KM_", "_BHV_KM_", text)
    out = []
    for line in text.split("\n"):
        stripped = line.lstrip()
        if len(line) <= 120 or not stripped.startswith("#"):
            out.append(line)
            continue
        lead = line[: len(line) - len(stripped)] + "# "
        cut = line.rfind(" ", 0, 121)
        out.append(line[:cut])
        out.append(lead + line[cut + 1:])
    return "\n".join(out)


def closure(roots, fns, src, pattern):
    """The functions reachable from roots in src (names matching pattern), and the other names they reference."""
    seen, refs, stack = set(), set(), list(roots)
    while stack:
        name = stack.pop()
        if name in seen:
            continue
        seen.add(name)
        a, b = fns[name]
        body = src[src.index("fn " + name + "(", a):b]
        for ref in re.findall(pattern, body):
            if ref in fns and ref not in seen:
                stack.append(ref)
            elif ref not in fns:
                refs.add(ref)
    return seen, refs


def main():
    for repo in (KIMIYA,):
        if not os.path.isdir(os.path.join(repo, ".git")):
            if CHECK:
                print(f"vendor_crmath: unverified (../{os.path.basename(repo)} is not checked out)")
                return 0
            print(f"vendor_crmath: ../{os.path.basename(repo)} not found", file=sys.stderr)
            return 1
    try:
        km_src = git_show(KIMIYA, KIMIYA_TAG, "src/mathx.cyr")
        km_data = git_show(KIMIYA, KIMIYA_TAG, "src/mathx_data.cyr")
        km_commit = git_commit(KIMIYA, KIMIYA_TAG)
    except (OSError, subprocess.CalledProcessError) as e:
        print(f"vendor_crmath: can't read a tag: {e}", file=sys.stderr)
        return 1
    km_fns = items(km_src, "fn")
    # kimiya 2.0.2's tables are consts, its scalars vars (its CHANGELOG's Migration (vendors), step 1).
    km_vars = {**items(km_data, "var"), **items(km_data, "const")}
    km_tables = set(items(km_data, "const"))
    km_consts = items(km_src, "const")
    missing = [r for r in KM_ROOTS if r not in km_fns]
    if missing:
        print(f"vendor_crmath: the tag has no {', '.join(missing)}", file=sys.stderr)
        return 1
    km_seen, km_refs = closure(KM_ROOTS, km_fns, km_src, r"\b(_[kK][mM]_\w+)\b")
    need_vars = {r for r in km_refs if r in km_vars}
    need_consts = {r for r in km_refs if r in km_consts}
    unknown = sorted(r for r in km_refs if r.lower().startswith("_km_") and r not in km_fns
                     and r not in km_vars and r not in km_consts)
    if unknown:
        print(f"vendor_crmath: unresolved kimiya names {', '.join(unknown)}", file=sys.stderr)
        return 1
    order_km = sorted(km_seen, key=lambda n: km_fns[n][0])
    order_vars = sorted(need_vars, key=lambda n: km_vars[n][0])
    order_consts = sorted(need_consts, key=lambda n: km_consts[n][0])
    n_tables = sum(1 for n in order_vars if n in km_tables)
    km_origin = f"kimiya {KIMIYA_TAG} (tag {KIMIYA_TAG}, {km_commit})"
    upstream = [
        "# UPSTREAM(L1): ganita:docs/development/issues/archived/2026-11-09-correctly-rounded-exp-sin-cos-hypot.md",
        "#   replace with ganita's correctly rounded tier when the pin carries ganita >= 1.3.0 "
        "(6.7.18 vendors 1.2.15);",
        "#   parity: every class C row at 0 ulp",
    ]
    data_head = [
        "# crmath_data.cyr — the tables of bhava's correctly rounded primitives, vendored from",
        f"# {km_origin} src/mathx_data.cyr, where they are generated from MPFR 4.2.2.",
        "# GENERATED by scripts/vendor_crmath.py: do not edit. Regenerate: python3 -I -B scripts/vendor_crmath.py .",
        "# (--check verifies it against ../kimiya)",
        "#",
        f"# The {n_tables} tables and {len(order_vars) - n_tables} scalars src/crmath.cyr reads, renamed `_KM_` → "
        "`_BHV_KM_`. Each table is a",
        "# `const` string literal, copied byte for byte but its name, so it is stored once with kimiya's and the "
        "siblings'",
        "# copies. kimiya is GPL-3.0-only, as bhava is.",
    ] + upstream + ["", ""]
    fns_head = [
        f"# crmath.cyr — bhava's correctly rounded f64 primitives, vendored from {km_origin}",
        "# src/mathx.cyr. GENERATED by scripts/vendor_crmath.py: do not edit.",
        "# Regenerate: python3 -I -B scripts/vendor_crmath.py .   (--check verifies it against the tag)",
        "#",
        "# ADR 010: `_bhv_km_cr_exp`, `_ln`, `_pow`, `_sin` and `_cos` are kimiya's `_km_cr_*` renamed (`_km_` →",
        "# `_bhv_km_`, `_KM_` → `_BHV_KM_`), with their `_fast` and `_acc` paths and the accurate-path internals",
        "# src/crf32.cyr's midpoint tie-break calls. Each is two-phase (Ziv): a fast path with a proven error bound "
        "and a",
        "# rounding test, then a triple-double accurate path. Module code calls them only through src/crf32.cyr.",
        f"# {len(order_km)} kimiya functions in kimiya's source order; the ADR and section numbers in the comments "
        "below",
        "# are kimiya's. The tables are src/crmath_data.cyr. kimiya is GPL-3.0-only, as bhava is.",
    ] + upstream + ["", ""]
    # Only the vendored text is renamed: the headers name the originals.
    data_text = "\n".join(data_head) + rename("".join(km_data[km_vars[n][0]:km_vars[n][1]] + "\n"
                                                      for n in order_vars))
    body = ("".join(km_src[km_consts[n][0]:km_consts[n][1]] + "\n" for n in order_consts)
            + "".join(km_src[km_fns[n][0]:km_fns[n][1]] + "\n" for n in order_km))
    fns_text = "\n".join(fns_head) + rename(body)
    data_text = data_text.rstrip("\n") + "\n"
    fns_text = fns_text.rstrip("\n") + "\n"
    # Each table's const line comes out byte for byte but its name: a literal whose text changed would be stored a
    # second time beside kimiya's and the siblings' copies (kimiya's Migration (vendors), step 1).
    data_lines = set(data_text.split("\n"))
    for n in order_vars:
        if n in km_tables:
            line = km_data[km_vars[n][0]:km_vars[n][1]].rstrip("\n").split("\n")[-1]
            if line.replace(n, "_BHV" + n, 1) not in data_lines:
                print(f"vendor_crmath: {n}'s const line is not copied byte for byte", file=sys.stderr)
                return 1
    summary = (f"{len(order_km)} kimiya functions, {n_tables} tables, {len(order_vars) - n_tables} scalars, "
               f"{len(order_consts)} constants")
    if CHECK:
        stale = []
        for path, text in ((OUT_DATA, data_text), (OUT_FNS, fns_text)):
            try:
                with open(path, encoding="utf-8") as f:
                    if f.read() != text:
                        stale.append(os.path.relpath(path, ROOT))
            except FileNotFoundError:
                stale.append(os.path.relpath(path, ROOT))
        if stale:
            print(f"vendor_crmath: {', '.join(stale)} stale (regenerate: python3 -I -B scripts/vendor_crmath.py .)")
            return 1
        print(f"vendor_crmath: ok ({km_origin}: {summary})")
        return 0
    for path, text in ((OUT_DATA, data_text), (OUT_FNS, fns_text)):
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        print(f"wrote {os.path.relpath(path, ROOT)}: {text.count(chr(10))} lines")
    print(f"{summary} from {km_origin}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
