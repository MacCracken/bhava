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
PORTED = ["error", "types", "curves", "macros", "traits", "mood"]
# Due tests that need a later part (its milestone named): listed, never passed silently, and an error once ported.
# M2's three parts ported every test of traits/mod.rs. M3 part 1 ported mood/tests.rs's tests on Emotion, MoodState and
# MoodVector, part 2 the triggers' own, part 3 EmotionalState's, part 4 the history's and Plutchik's, part 5 memory's,
# contagion's and damping's (_M3_DONE); the rest wait for part 6 (the baselines and the prompt). Each part adds its
# tests to _M3_DONE.
_M3_DONE = {
    "test_neutral_mood", "test_get_set", "test_clamp", "test_nudge", "test_intensity", "test_dominant_emotion",
    "test_decay", "test_blend", "test_emotion_display", "test_mood_serde", "test_emotion_all",
    "test_emotion_display_all", "test_set_all_dimensions", "test_nudge_clamps", "test_dominant_emotion_neutral",
    "test_dominant_emotion_negative", "test_decay_zero", "test_decay_full", "test_decay_clamps_factor",
    "test_blend_zero", "test_blend_one", "test_blend_clamps_t", "test_intensity_multiple_dimensions",
    "test_emotion_serde", "test_mood_state_display", "test_mood_state_serde", "test_mood_state_display_all",
    "test_mood_state_serde_all", "audit_set_rejects_nan_and_clamps_inf", "audit_decay_and_blend_nan_are_noops",
    "audit_mood_vector_deserialize_sanitizes", "audit_dominant_emotion_ties_resolve_to_first",
    "test_trigger_builder", "test_trigger_serde",
    "test_emotional_state_new", "test_stimulate", "test_invalid_decay_rate", "test_emotional_state_default",
    "test_emotional_state_with_baseline", "test_set_decay_half_life_valid", "test_apply_decay_no_time",
    "test_apply_decay_toward_baseline", "test_apply_decay_negative_elapsed", "test_deviation_with_baseline",
    "test_emotional_state_serde", "test_classify_calm", "test_classify_euphoric", "test_classify_frustrated",
    "test_classify_guarded", "test_classify_curious", "test_classify_agitated", "test_apply_trigger",
    "test_trigger_criticized", "test_trigger_surprised", "test_trigger_threatened", "test_classify_melancholy",
    "test_classify_assertive", "test_classify_overwhelmed", "test_classify_trusting", "test_classify_disengaged",
    "test_classify_content", "test_trigger_empty_responses", "test_trigger_multiple_same_emotion",
    "test_active_cause", "test_resolve_cause", "audit_decay_half_life_rejects_nan",
    "audit_apply_decay_ignores_invalid_deserialized_half_life", "audit_apply_decay_sub_millisecond_precision",
    "audit_stimulate_at_applies_owed_decay_first", "audit_stimulate_at_past_time_does_not_rewind_clock",
    "audit_apply_trigger_at_uses_supplied_clock", "audit_active_causes_dedupe_and_cap",
    "test_history_new", "test_history_record", "test_history_capacity", "test_history_average_deviation",
    "test_history_average_deviation_empty", "test_history_latest_state", "test_history_state_distribution",
    "test_history_deviation_trend_stable", "test_history_deviation_trend_escalating", "test_history_serde",
    "test_snapshot_fields", "test_history_state_distribution_empty", "test_history_deviation_trend_two_snapshots",
    "test_history_deviation_trend_calming", "test_history_iter", "test_history_capacity_zero_becomes_one",
    "test_volatility_stable", "test_volatility_varying", "test_momentum_escalating", "test_momentum_calming",
    "audit_history_deserialize_enforces_capacity", "audit_state_distribution_is_deterministic",
    "test_compound_love", "test_compound_contempt", "test_compound_none_neutral", "test_compound_display",
    "test_contagion_basic", "test_contagion_rival_inverts", "test_contagion_zero_affinity", "test_group_mood_single",
    "test_group_mood_average", "test_group_mood_empty", "test_contagion_from_personality", "test_damped_underdamped",
    "test_damped_overdamped_settles", "test_damped_serde", "test_memory_record_recall", "test_memory_recall_missing",
    "test_memory_overwrite", "test_memory_capacity_eviction", "test_memory_decay", "test_memory_serde",
    "audit_group_mood_does_not_saturate", "audit_contagion_clamps_affinity_and_params",
    "audit_recall_biased_amplifies_congruent_mood", "audit_memory_bank_nan_and_capacity",
    "audit_damped_response_large_dt_is_stable",
}
_M3_LATER = "M3 part 6 (the baselines, the mood prompt)"
LATER = {
    **{("src/mood/tests.rs", t["name"]): _M3_LATER
       for t in rs.rust_tests("src/mood/tests.rs") if t["name"] not in _M3_DONE},
    # integration.rs's tests on mood alone (and mood with traits) that need the history or the baselines.
    **{("tests/integration.rs", t): _M3_LATER for t in (
        "test_mood_influences_trait_expression",)},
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
