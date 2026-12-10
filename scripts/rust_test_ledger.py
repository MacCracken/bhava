#!/usr/bin/env python3
"""The Rust-test ledger (port plan §6.2): every test of bhava 2.1.0 is accounted for, with nothing deferred.

    python3 -I -B scripts/rust_test_ledger.py .           # write docs/development/rust-test-ledger.md
    python3 -I -B scripts/rust_test_ledger.py . --check   # exit 1 if the ledger is stale or a due test is unported

sharira's scripts/rust_test_ledger.py (jantu's, mastishk's before it), with bhava's modules and milestones, reading the
spec only through its recorded facts (D17): rustsrc.rust_tests and rustsrc.doc_tests answer from
scripts/oracle/spec_facts.txt, so this runs without rust-old/. It lists:
- each `#[test]` in rust-old/src/**.rs and rust-old/tests/integration.rs, by its fn name;
- each doc test: a fenced block rustdoc runs in a `///` or `//!` comment, named `doc <item>` (rustsrc.doc_tests).

A Cyrius test function names the Rust tests it ports in its doc comment, one or more lines of

    # rust <file under rust-old/>: <test>, <test>, ...

and a Rust test whose assertions are spread over several groups is named by each. A test is due when its module is
PORTED (its part has landed); a test of rust-old/tests/ when every module its body names is PORTED. A due test with no
port is an error unless LATER names the part of its milestone that ports it (the serde tests wait for json.cyr) or
NOT_CARRIED attributes it to the ADR 009 row that drops its subject (plan §6.2's proposal,
awaiting the maintainer's confirmation: such a test counts as attributed, never as ported); a marker naming no Rust
test, or a test NOT_CARRIED also names as ported, is an error too. Tests not yet due are counted under their milestone.
The example (`rust-old/examples/npc_personality.rs`) ports at M11 as docs/examples/npc_personality.cyr, outside this
ledger. Nothing here runs Rust (ADR 008).
"""
import re
import sys
from pathlib import Path

root = Path(sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith("-") else ".").resolve()
check = "--check" in sys.argv[1:]
out_path = root / "docs/development/rust-test-ledger.md"
sys.path.insert(0, str(root / "scripts/oracle"))
import rustsrc as rs  # noqa: E402

rs.set_root(root)

# The modules whose part has landed (plan §7): each module's tests are due when it joins.
PORTED = ["error", "types", "curves", "macros", "traits"]
# Due tests that need a later part (its milestone named): listed, never passed silently, and an error once ported.
# M2 part 1 ported traits/mod.rs's tests on the enums and the descriptions; the profile's, the Markdown parser's
# and OCEAN's wait for their parts.
_M2_PART2 = [
    "test_personality_profile_new", "test_personality_set_get", "test_active_traits",
    "test_behavioral_instructions", "test_compose_prompt_empty", "test_compose_prompt_with_traits",
    "test_distance_same", "test_distance_different", "test_serde_roundtrip", "test_personality_profile_description",
    "test_active_traits_returns_correct_values", "test_compose_prompt_bullet_count", "test_distance_max_extremes",
    "test_serde_roundtrip_with_description", "test_set_group", "test_group_average_balanced",
    "test_group_average_extreme", "test_compatibility_identical", "test_compatibility_opposite",
    "test_compatibility_symmetric", "test_compatibility_range", "test_cosine_same_direction_different_magnitude",
    "test_cosine_orthogonal_traits", "test_group_compatibility_identical", "test_group_compatibility_partial_match",
    "test_blend_zero", "test_blend_one", "test_blend_midpoint", "test_blend_name", "test_blend_clamps_t",
    "test_mutate_toward_no_change_when_equal", "test_mutate_toward_gradual", "test_mutate_toward_full_rate",
    "test_mutate_toward_multiple_traits", "test_mutate_toward_converges", "test_mutate_toward_downward",
    "test_mutate_toward_zero_rate_is_noop", "test_set_professional_group", "test_to_markdown",
    "test_from_markdown_roundtrip", "test_from_markdown_missing_name", "test_from_markdown_no_description",
    "test_markdown_all_presets_roundtrip", "test_parse_trait_kind_all", "test_parse_trait_level_all",
    "test_parse_unknown", "audit_compat_one_balanced_profile_is_neutral",
    "audit_mutate_toward_low_rate_moves_one_level", "audit_blend_nan_keeps_self",
    "audit_markdown_description_rows_are_not_traits", "audit_profile_serialization_is_byte_stable",
]
_M2_PART3 = [
    "test_to_ocean_balanced", "test_to_ocean_warm_creative", "test_to_ocean_skeptical_impatient",
    "test_profile_from_ocean_roundtrip_direction", "test_ocean_serde", "test_entropy_all_balanced",
    "test_entropy_mixed", "test_extremity_all_balanced", "test_extremity_all_highest", "test_extremity_range",
]
LATER = {
    **{("src/traits/mod.rs", t): "M2 part 2 (PersonalityProfile, its Markdown and JSON)" for t in _M2_PART2},
    **{("src/traits/mod.rs", t): "M2 part 3 (OCEAN)" for t in _M2_PART3},
    ("tests/integration.rs", "test_personality_profile_serde_with_description"): "M2 part 2 (PersonalityProfile's JSON)",
}
# Due tests whose subject the port does not carry: (file, test) -> the ADR 009 row that drops it. Plan §6.2's proposal,
# awaiting the maintainer's confirmation; until then the M11 count stays "1,487 of 1,487 ported or folded".
NOT_CARRIED = {
    ("src/error.rs", "test_error_is_send_sync"): "ADR 009 row 30 (Rust's auto traits; plan §4.4)",
}
MARK = re.compile(r"^\s*# rust (\S+): (.+)$")


def module_of(rel):
    """bhava's module of a file under src/ (`mood/types.rs` -> `mood`, `types.rs` -> `types`)."""
    p = rel[len("src/"):-len(".rs")]
    return p.split("/")[0] if "/" in p else p


def rust_tests():
    """[(file, test, milestone, due)] of every unit, integration and doc test, in file order."""
    out = []
    for rel in rs.rust_files():
        if rel.startswith("src/"):
            mod = module_of(rel)
            if mod == "lib":
                continue
            ms, due = rs.milestone(mod), mod in PORTED
            out += [(rel, t["name"], ms, due) for t in rs.rust_tests(rel)]
            out += [(rel, name, ms, due) for name, _, _ in rs.doc_tests(rel)]
        elif rel.startswith("tests/"):
            for t in rs.rust_tests(rel):
                mods = t.get("modules", [])
                out.append((rel, t["name"], "M11", bool(mods) and all(m in PORTED for m in mods)))
    return out


def markers():
    """{(file, test): [suite:line, …]} of every `# rust` marker in tests/ (the f64 tier's generated copies left out:
    they repeat the f32 tier's markers)."""
    found = {}
    for path in sorted((root / "tests").rglob("*")):
        if path.suffix not in (".tcyr", ".bcyr", ".fcyr", ".cyr") or "f64" in path.relative_to(root / "tests").parts:
            continue
        for n, line in enumerate(path.read_text(encoding="utf-8").split("\n"), 1):
            m = MARK.match(line)
            if m:
                for name in (x.strip() for x in m.group(2).split(",")):
                    found.setdefault((m.group(1), name), []).append(f"{path.relative_to(root)}:{n}")
    return found


def main():
    tests = rust_tests()
    known = {(f, t) for f, t, _, _ in tests}
    marks = markers()
    errors = [f"STALE marker: {where[0]} names {f}: {t}, no test of the spec" for (f, t), where in marks.items()
              if (f, t) not in known]
    errors += [f"LEDGER: {f}: {t} is NOT_CARRIED and ported too ({marks[(f, t)][0]})" for f, t in NOT_CARRIED
               if (f, t) in marks]
    errors += [f"LEDGER: NOT_CARRIED names {f}: {t}, no test of the spec" for f, t in NOT_CARRIED
               if (f, t) not in known]
    errors += [f"STALE: LATER names {f}: {t}, which {marks[(f, t)][0]} ports: drop it from LATER" for f, t in LATER
               if (f, t) in marks]
    errors += [f"STALE: LATER names {f}: {t}, no test of the spec" for f, t in LATER if (f, t) not in known]
    per_ms, rows = {}, []
    n_ported = n_attr = n_later = 0
    for f, t, ms, due in tests:
        c = per_ms.setdefault(ms, {"total": 0, "ported": 0, "attributed": 0})
        c["total"] += 1
        if (f, t) in marks:
            c["ported"] += 1
            n_ported += 1
            rows.append(f"| `{f}` | `{t}` | {ms} | ported: `{marks[(f, t)][0]}` |")
        elif (f, t) in NOT_CARRIED:
            c["attributed"] += 1
            n_attr += 1
            rows.append(f"| `{f}` | `{t}` | {ms} | not carried: {NOT_CARRIED[(f, t)]} |")
        elif due and (f, t) in LATER:
            n_later += 1
            rows.append(f"| `{f}` | `{t}` | {ms} | later: {LATER[(f, t)]} |")
        elif due:
            errors.append(f"LEDGER: {f}: {t} is due ({ms}, its module is ported) and no suite ports it")
    total = len(tests)
    n_doc = sum(1 for _, t, _, _ in tests if t.startswith("doc "))
    order = sorted(per_ms, key=lambda m: (int(re.sub(r"\D", "", m)), m))
    md = [
        "# Rust-test ledger",
        "",
        "> **Generated** by `python3 -I -B scripts/rust_test_ledger.py .`; `--check` gates it (port plan §6.2). Every",
        "> test of the frozen Rust spec (`rust-old/`, bhava 2.1.0; read through its recorded facts, D17) ports to a",
        "> Cyrius test whose doc comment names it (`# rust <file>: <test>`) when its module's part lands: its unit",
        "> and integration tests by fn name, its doc tests as `doc <item>`. A test whose subject the port does not",
        "> carry is attributed to the ADR 009 row that drops it (plan §6.2's proposal, awaiting the maintainer's",
        "> confirmation).",
        "> The golden corpus (`tests/golden/`) checks every ported function on its grid besides.",
        "",
        f"**{total} Rust tests** ({total - n_doc} unit and integration, {n_doc} doc): {n_ported} ported, {n_attr} "
        f"attributed, {n_later} due in a later part, {total - n_ported - n_attr - n_later} not yet due. Ported "
        f"modules: {', '.join(PORTED)}.",
        "",
        "| Milestone | Tests | Ported | Attributed |",
        "|---|---|---|---|",
    ] + [f"| {ms} | {per_ms[ms]['total']} | {per_ms[ms]['ported']} | {per_ms[ms]['attributed']} |" for ms in order] + [
        "",
        "## Accounted for",
        "",
        "| File | Test | Milestone | How |",
        "|---|---|---|---|",
    ] + rows
    text = "\n".join(md) + "\n"
    if check:
        current = out_path.read_text(encoding="utf-8") if out_path.is_file() else None
        if current != text:
            errors.append(f"STALE: {out_path.relative_to(root)} "
                          "(regenerate: python3 -I -B scripts/rust_test_ledger.py .)")
    else:
        out_path.write_text(text, encoding="utf-8")
    for e in errors:
        print(e)
    verdict = "FAILED" if errors else "ok"
    print(f"rust-test ledger: {verdict}: {total} tests, {n_ported} ported, {n_attr} attributed, {n_later} later, "
          f"{total - n_ported - n_attr - n_later} not yet due ({len(errors)} error(s))")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
