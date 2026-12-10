#!/usr/bin/env python3
"""Check bhava's upstream ledger against the code, the target repositories and the issues folder (port plan §10).

    python3 -I -B scripts/upstream_ledger.py --check        # the gate: exit 1 on any failure
    python3 -I -B scripts/upstream_ledger.py --self-test    # planted faults, each must be caught

The ledger is the table in docs/development/bhava-port-plan.md §10: one row `| Ln | upstream | request | existing
issue | stand-in | re-checked |` per gap. A row whose last cell says "resolved, in the pin" is closed. This checks:

1. no row is listed twice;
2. every `UPSTREAM(Ln)` note in src/ and scripts/ names a row, and not a closed one;
3. every backticked `src/…` or `scripts/…` path in an open row's stand-in cell that exists carries a note for that row;
4. every request an open row names exists in its repository, open or archived: `I/<slug>` and `proposals/<file>.md`
   in cyrius, `<repo> <YYYY-MM-DD-slug>` in a stdlib library. A repository that is not checked out beside this one
   (as on CI) leaves its requests unverified, not failed;
5. every file in docs/development/issues/ but README.md is named by the ledger or by the README, so no draft waits
   unfiled and unrecorded.

pramana's and sharira's script, adapted to bhava's table. Stdlib only.
"""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPOS = ROOT.parent
PLAN = ROOT / "docs" / "development" / "bhava-port-plan.md"
ISSUES = ROOT / "docs" / "development" / "issues"
NOTE = re.compile(r"UPSTREAM\((L\d+)\)")
ROW = re.compile(r"^\| (L\d+) \|(.*)\|\s*$")
SUFFIXES = (".cyr", ".tcyr", ".bcyr", ".py", ".sh")
LIBS = ("bayan", "patra", "sakshi", "ganita", "chrono")


def rows(plan_text):
    """[(id, cells)] of §10's table, in order."""
    at = plan_text.find("## 10. Upstream requests")
    end = plan_text.find("\n## 11.", at)
    out = []
    for line in plan_text[at:end].splitlines():
        m = ROW.match(line)
        if m:
            out.append((m.group(1), [c.strip() for c in m.group(2).split(" | ")]))
    return out


def closed(cells):
    return "resolved, in the pin" in cells[-1]


def requests(cell):
    """[(repo, relative candidates)] for each request the existing-issue cell names."""
    out = []
    for slug in re.findall(r"\bI/(\d{4}-\d{2}-\d{2}-[a-z0-9-]+)", cell):
        out.append(("cyrius", [f"docs/development/issues/{slug}.md", f"docs/development/issues/archived/{slug}.md"]))
    for name in re.findall(r"\bproposals/([a-z0-9-]+\.md)", cell):
        out.append(("cyrius", [f"docs/development/proposals/{name}", f"docs/development/proposals/archived/{name}"]))
    for repo, slug in re.findall(r"\b(" + "|".join(LIBS) + r") (\d{4}-\d{2}-\d{2}-[a-z0-9-]+)", cell):
        out.append((repo, [f"docs/development/issues/{slug}.md", f"docs/development/issues/archived/{slug}.md",
                           f"docs/development/issues/archive/{slug}.md"]))
    return out


def check(plan_text, notes, readme_text, drafts, repo_dir, exists):
    """[failures], [unverified]. notes: {path: set of row ids}; drafts: file names in the issues folder; repo_dir(repo)
    gives a Path or None; exists(path) tests a file."""
    fails, unverified, seen = [], [], {}
    table = rows(plan_text)
    for rid, cells in table:
        if rid in seen:
            fails.append(f"{rid} is listed twice")
        seen[rid] = cells
    for path, ids in sorted(notes.items()):
        for rid in sorted(ids):
            if rid not in seen:
                fails.append(f"{path}: UPSTREAM({rid}) names no row of §10")
            elif closed(seen[rid]):
                fails.append(f"{path}: UPSTREAM({rid}) names a closed row")
    for rid, cells in table:
        if closed(cells) or len(cells) < 5:
            continue
        for path in re.findall(r"`((?:src|scripts)/[^`]+?(?:\.cyr|\.py))`", cells[3]):
            if exists(ROOT / path) and rid not in notes.get(path, set()):
                fails.append(f"{rid}: its stand-in {path} carries no UPSTREAM({rid}) note")
        for repo, candidates in requests(cells[2]):
            base = repo_dir(repo)
            if base is None:
                unverified.append(f"{rid}: {repo} is not checked out ({candidates[0]})")
            elif not any(exists(base / c) for c in candidates):
                fails.append(f"{rid}: {repo} has no {candidates[0]} (open or archived)")
    named = plan_text + readme_text
    for name in sorted(drafts):
        if name != "README.md" and name not in named:
            fails.append(f"docs/development/issues/{name} is named by neither the ledger nor the README")
    return fails, unverified


def scan_notes():
    notes = {}
    for top in ("src", "scripts"):
        for f in sorted((ROOT / top).rglob("*")):
            if f.suffix in SUFFIXES and f.is_file() and f.name != "upstream_ledger.py":
                ids = set(NOTE.findall(f.read_text(encoding="utf-8", errors="replace")))
                if ids:
                    notes[str(f.relative_to(ROOT))] = ids
    return notes


def real():
    readme = ISSUES / "README.md"
    drafts = [p.name for p in ISSUES.iterdir() if p.is_file()] if ISSUES.is_dir() else []
    return check(PLAN.read_text(encoding="utf-8"), scan_notes(),
                 readme.read_text(encoding="utf-8") if readme.exists() else "", drafts,
                 lambda r: (REPOS / r) if (REPOS / r / ".git").exists() else None, lambda p: Path(p).is_file())


def self_test():
    plan = ("## 10. Upstream requests\n\n| # | a | b | c | d | e |\n|---|---|---|---|---|---|\n"
            "| L1 | cyrius | x | I/2026-01-01-one | `src/a.cyr` | open |\n"
            "| L2 | patra | y | patra 2026-01-02-two | none | open |\n"
            "| L3 | cyrius | z | its roadmap | none | **resolved, in the pin:** done |\n\n## 11. Risks\n")
    files = {"/c/docs/development/issues/2026-01-01-one.md", "/p/docs/development/issues/archive/2026-01-02-two.md",
             str(ROOT / "src/a.cyr")}
    dirs = {"cyrius": Path("/c"), "patra": Path("/p")}
    def run(plan_text=plan, notes=None, drafts=(), dirs_=dirs, files_=files):
        return check(plan_text, {"src/a.cyr": {"L1"}} if notes is None else notes, "", list(drafts),
                     lambda r: dirs_.get(r), lambda p: str(p) in files_)
    cases = [
        ("clean", run(), 0),
        ("a row twice", run(plan.replace("| L2 |", "| L1 |")), 1),
        ("a note naming no row", run(notes={"src/a.cyr": {"L1"}, "scripts/b.py": {"L9"}}), 1),
        ("a note naming a closed row", run(notes={"src/a.cyr": {"L1", "L3"}}), 1),
        ("a stand-in with no note", run(notes={}), 1),
        ("a cyrius request that does not exist",
         run(files_=files - {"/c/docs/development/issues/2026-01-01-one.md"}), 1),
        ("a library request that does not exist",
         run(files_=files - {"/p/docs/development/issues/archive/2026-01-02-two.md"}), 1),
        ("an unrecorded draft", run(drafts=["README.md", "2026-01-03-draft.md"]), 1),
    ]
    bad = []
    for name, (fails, _), want in cases:
        if (len(fails) > 0) != bool(want):
            bad.append(f"{name}: {fails or 'no failure'}")
    _, unv = run(dirs_={"cyrius": Path("/c")})
    if not any("patra is not checked out" in u for u in unv):
        bad.append("a missing repository is not reported as unverified")
    if bad:
        print(f"upstream_ledger --self-test: FAILED {len(bad)} of {len(cases) + 1} cases:", *bad, sep="\n  ")
        return 1
    print(f"upstream_ledger --self-test: ok ({len(cases) + 1} cases)")
    return 0


def main(argv):
    if argv == ["--self-test"]:
        return self_test()
    fails, unverified = real()
    n = len(rows(PLAN.read_text(encoding="utf-8")))
    for u in unverified:
        print(f"upstream_ledger: unverified: {u}")
    for f in fails:
        print(f"upstream_ledger: FAILED: {f}")
    print(f"upstream_ledger: {'ok' if not fails else 'FAILED'} ({n} rows, {len(fails)} failure(s), "
          f"{len(unverified)} unverified)")
    return 1 if fails and "--check" in argv else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
