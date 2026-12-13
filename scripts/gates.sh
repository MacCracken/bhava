#!/usr/bin/env bash
# bhava — the full gate run (port plan §5 step 8, §7): the lock, the reference side, the build and bundle, the parity
# corpus on three targets, benchmarks, fuzzing, hygiene and the audit, the probes, and the bookkeeping. sharira 2.1.1's
# scripts/gates.sh (mastishk's, rasayan 2.0.1's, ushma's and kimiya's before it), adapted to bhava's tooling and
# hardened by M0 part 3a's fault injection. A step whose tooling does not exist yet is reported as SKIP with the
# milestone that brings it, never silently passed. CI runs this script whole (.github/workflows/ci.yml).
#
#   bash scripts/gates.sh                                                  # everything; logs in build/gates/
#   mkdir -p build/gates && bash scripts/gates.sh > build/gates/gates.log 2>&1   # the whole run in one file
#   bash scripts/gates.sh --ci     # a host without qemu or wine: x86_64 ELF only, the rest SKIPped by name
#
# --ci is a fallback for a host that has no qemu-aarch64 or wine: it runs every step on x86_64 ELF and SKIPs, by name,
# the aarch64 and PE runs of the corpus, of cr_verify.py and of the probes; a cross-check whose sibling checkout
# (../kimiya, ../selah, ../bijli) is missing then reports "unverified" and passes. Without --ci an "unverified" fails:
# the gates verify (sharira's rule). CI installs qemu and wine and clones the three siblings at their tags, so it runs
# without --ci.
#
# Rules (CLAUDE.md, port plan §5 step 8):
# - everything is written under build/ (gitignored), never /tmp or elsewhere in the tree; Python's own temp directories
#   (spec_facts.py's view of the tree, gen_ucd.py's tamper copies) are the tools' business;
# - steps run one at a time: never two wine or qemu processes at once;
# - the lock is checked first, before any build: every resolve re-vendors lib/, so a later check would pass a lib/
#   that a build had already rewritten (fault injection, M0 part 3a);
# - a wine run can be truncated under load and still exit 0, so every test log must carry its summary lines, and each
#   target's output must equal ELF's;
# - every log is read for warning lines: `cyrius test` must be warning-free, not only passing;
# - nothing is staged: the maintainer does all git;
# - no Rust is compiled or run anywhere (ADR 008).
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
GATES_CI=0
for a in "$@"; do
    case $a in
        --ci) GATES_CI=1 ;;
        -h | --help) awk 'NR > 1 && /^#/ { sub(/^# ?/, ""); print; next } NR > 1 { exit }' "$0"; exit 0 ;;
        *) echo "gates.sh: unknown argument '$a' (usage: bash scripts/gates.sh [--ci])"; exit 2 ;;
    esac
done
OUT="${OUT:-$ROOT/build/gates}"
case "$OUT" in
    /*) ;;
    *) OUT="$ROOT/$OUT" ;;
esac
OUT=$(realpath -m -- "$OUT")
case "$OUT" in
    "$ROOT"/build/*) ;;
    *) echo "gates.sh: OUT must be under $ROOT/build (gitignored), not $OUT"; exit 2 ;;
esac
mkdir -p "$OUT/steps"
rm -f "$OUT"/steps/*.out
cd "$ROOT" || exit 2
# wine's own diagnostics (fixme:, err:) would land in the PE test log, which must equal ELF's: quiet them, here and in
# CI alike (cyrius runs a PE through binfmt, with this environment).
export WINEDEBUG="${WINEDEBUG:--all}"
# The compiler's environment knobs would change what every build compiles (CYRIUS_DEFINES reaches each build that
# passes no -D; cycc 6.7.18 reads some 45 CYRIUS_* names, CYRIUS_STACK_ARRAYS among them): the gate builds what the
# manifest says, so every exported CYRIUS_* is cleared, CYRIUS_HOME (where the toolchain lives) excepted. No step leaves
# a core file (a crash under qemu-aarch64 writes one of about 270 MB into the working directory).
for v in $(compgen -e); do
    case $v in CYRIUS_HOME) ;; CYRIUS_*) unset "$v" ;; esac
done
ulimit -c 0

# Diagnostics that come from vendored lib/ (none at the pin so far). Anything else is bhava's and fails the count.
KNOWN='^warning:lib/'
# The compiler's whole-program advisory past 131,072 bytes of static data. It is accepted only in [lib.full] builds
# (plan §1.2 row 14, L10): the consumer build of dist/bhava-full.cyr (section 2) may print it once, and at M10's end
# does not; no other build, suite or bench may print it, so elsewhere it is counted as a warning line like any other. Two stand-ins read it themselves: probe P12 (all eight features, a
# [lib.full] build; run.sh would accept one advisory, and since the sibling re-pin none prints) and P9's --features
# builds (scripts/p9_bundles.py, which holds the advisory to its recorded shape and fails a core, one-bridge or store
# build that prints it outside L10_CROSSINGS).
ADVISORY='^warning: large static data \('
if [ "$GATES_CI" -eq 1 ]; then
    TESTS=('' --bounds)
    CRV_TARGETS=elf
    PROBE_TARGETS=elf
else
    TESTS=('' --bounds --win --aarch64)
    CRV_TARGETS=elf,aarch64,pe
    PROBE_TARGETS=elf,aarch64,win
fi
# The files cyrius discovers (test: each .tcyr under tests/; bench: benches/ and tests/; fuzz: fuzz/ and tests/), so the
# counts and the hygiene loops follow what it runs, subdirectories (tests/f64/) included.
files() { find "$@" -type f 2>/dev/null | LC_ALL=C sort; }
SUITES=$(files tests -name '*.tcyr')
BENCHES=$(files tests benches -name '*.bcyr')
HARNESSES=$(files tests fuzz -name '*.fcyr')
count() { [ -z "$1" ] && echo 0 || echo "$1" | wc -l; }

FAILED=()
TIMES=()
T0=$(date +%s)
N=0
STEP=/dev/null
now() { date +%s.%N; }
elapsed() { awk -v a="$1" -v b="$2" 'BEGIN { printf "%.1f", b - a }'; }
fail() { # fail <what>: record a failure, and show the failing step's own output (its last 20 lines, unfiltered)
    FAILED+=("$1")
    if [ -s "$STEP" ]; then
        echo "--- FAILED: $1; the last lines of $STEP:"
        tail -20 "$STEP" | sed 's/^/    | /'
    else
        echo "--- FAILED: $1"
    fi
}
run() { # PAT=<grep -E> [TAILN=n] [WANT=exit status] run <cmd...>; each step's output kept in $OUT/steps/
    echo "=== $*"
    local s e rc slug
    N=$((N + 1))
    slug=$(printf '%s' "$*" | tr -c 'A-Za-z0-9._-' '_' | cut -c1-60)
    STEP=$(printf '%s/steps/%02d-%s.out' "$OUT" "$N" "$slug")
    s=$(now)
    "$@" > "$STEP" 2>&1
    rc=$?
    e=$(now)
    grep -v '^note:' "$STEP" | grep -iE "${PAT:-.}" | tail -"${TAILN:-4}"
    echo "--- exit $rc ($(elapsed "$s" "$e") s)"
    TIMES+=("$(elapsed "$s" "$e") s  $*")
    [ "$rc" -eq "${WANT:-0}" ] || fail "$* (exit $rc, want ${WANT:-0})"
    if grep -q 'Traceback (most recent call last)' "$STEP"; then
        fail "$* (a Python traceback)"
    fi
    return 0
}
skip() { echo "=== SKIP: $*"; }
# A step that reads a sibling checkout (../kimiya, ../selah, ../bijli) at its pinned tag: run it, and without --ci fail
# on "unverified" too, which the tools print with exit 0 when the sibling or its tag is missing (they stay usable
# alone; the gates verify). With --ci an unverified cross-check is named in the log and passes.
xrun() {
    run "$@"
    if grep -qi 'unverified' "$STEP"; then
        if [ "$GATES_CI" -eq 1 ]; then
            echo "--- unverified: a sibling checkout is missing (--ci: accepted)"
        else
            fail "$* (unverified: a sibling checkout or its tag is missing)"
        fi
    fi
}
# lib/ and the lock as found: a resolve (every cyrius build, test or bench) re-vendors lib/ from the tags, so the gate
# checks the lock before anything resolves, and at the end that nothing it ran changed them.
lib_digest() { { files lib; echo cyrius.lock; } | xargs sha256sum 2>&1 | sha256sum; }

echo "=== bhava gates: $([ "$GATES_CI" -eq 1 ] && echo '--ci (x86_64 ELF only)' || echo 'three targets') at" \
    "$(git rev-parse --short HEAD 2>/dev/null)"
# The tools the pins were measured with: PE's pins were recorded under wine 11.23 and aarch64's under qemu 11.1, so a
# host whose wine or qemu differs says so here, where a differing line can be traced to it. Under a wine older than
# 11.12, P8's four unlock lines are read from scripts/probes/p8_targets.wine-before-11.12 (run.sh says so).
echo "=== tools: $(cyrius --version 2>&1 | head -1); $(python3 --version 2>&1);" \
    "$( [ "$GATES_CI" -eq 1 ] && echo 'no qemu or wine (--ci)' || echo "$(qemu-aarch64 --version 2>&1 | head -1);" \
    "$(wine --version 2>&1 | head -1)")"

# ── 0. The lock, before anything resolves ────────────────────────────────────────────────────────────────────────
# Every optional feature cyrius.cyml declares (the seven bridges, `store`, and the f64 tier's `instinct64` and
# `physiology64`), comma-separated; F32_FEATURES leaves out the f64 tier's (their siblings' f64 bundles would repeat
# the shared files of the f32 bundles), and F64_FEATURES is the f64 tier's set: each bridge's f64 feature where it has
# one (its sibling has two tiers), else the bridge's own.
ALL_FEATURES=$(awk '/^\[/ { on = ($0 == "[features]"); next }
    on && /^[a-z0-9_]+[[:space:]]*=/ { sub(/[[:space:]]*=.*/, ""); if ($0 != "default") print }' cyrius.cyml | paste -sd, -)
F32_FEATURES=$(tr , '\n' <<< "$ALL_FEATURES" | grep -v '64$' | paste -sd, -)
F64_FEATURES=$(for f in ${F32_FEATURES//,/ }; do
    case ",$ALL_FEATURES," in *",${f}64,"*) echo "${f}64" ;; *) echo "$f" ;; esac
done | paste -sd, -)
LIB0=$(lib_digest)
PAT='.' TAILN=3 run cyrius deps --locked
# The seven bridges' siblings and patra (`store`), each optional (D5, D8), are vendored and locked since M0 part 3b:
# resolved at their tags, each held to its locked commit (probe P12; P10 and P3 build against patra).
PAT='.' TAILN=3 run cyrius deps --locked --features "$ALL_FEATURES"
if [ "${#FAILED[@]}" -gt 0 ]; then
    echo "=== stopped: lib/ or cyrius.lock is not what the tags resolve, and a build would re-vendor lib/ over it"
    printf '  %s\n' "${FAILED[@]}"
    exit 1
fi

# ── 1. The reference: the golden corpus against its accurate models (Python + MPFR; ADR 008; no Rust is run) ────────
PAT='self-test|Error|assert' run python3 -I -B scripts/oracle/golden.py
PAT='self-checks|Error|assert' run python3 -I -B scripts/oracle/mpfr_ref.py
# The corpus (tests/golden/) is generated and never committed (D2): --write regenerates it. Any other file it rewrites
# (src/constants.cyr, tests/parity_const.cyr, src/main.cyr's block, digests.txt, the <module>_data.cyr tables as they
# land) was a stale committed file: gen.py names each one it writes.
# A stale file is restored after the run, so the gate verifies and never repairs: every run fails until the developer
# regenerates and commits it.
PREWRITE="$OUT/pre-write.tar"
git ls-files -z -- src tests scripts/oracle/digests.txt | tar --null -cf "$PREWRITE" -T - 2>/dev/null
PAT='gen:|wrote|rewr|Traceback' TAILN=3 run python3 -I -B scripts/oracle/gen.py --write .
stale=$(grep '^gen: wrote ' "$STEP" | grep -v '^gen: wrote tests/golden/' | sed 's/^gen: wrote \([^:]*\).*/\1/')
if [ -n "$stale" ]; then
    fail "gen.py --write rewrote stale committed file(s): $(echo "$stale" | paste -sd' ') (restored as committed)"
    echo "$stale" | tar -xf "$PREWRITE" -T - 2>/dev/null
fi
PAT='differ|not current|gen --check|Traceback' run python3 -I -B scripts/oracle/gen.py --check .
PAT='FAILED|mpfr_ref --check|Traceback' run python3 -I -B scripts/oracle/mpfr_ref.py --check .
PAT='ok|stale|unverified' xrun python3 -I -B scripts/vendor_crmath.py --check
verdict() { # verdict <grep -E> <what>: a cross-check must give its verdict (or, with --ci, say it is unverified)
    grep -qE "$1" "$STEP" || { [ "$GATES_CI" -eq 1 ] && grep -qi 'unverified' "$STEP"; } || fail "$2 (no verdict)"
}
verdict '^vendor_crmath: ok ' "vendor_crmath.py --check"
# CI fetches kimiya at the tag vendor_crmath.py reads (.github/workflows/ci.yml, `kimiya:<tag>:<commit>`); a re-vendor
# that moves KIMIYA_TAG and leaves CI's fetch behind fails --check on CI only, so the two are held together here.
KM_TAG=$(sed -nE 's/^KIMIYA_TAG = "([0-9.]+)"$/\1/p' scripts/vendor_crmath.py)
grep -qE "kimiya:${KM_TAG//./\\.}:[0-9a-f]{40}" .github/workflows/ci.yml ||
    fail "ci.yml's kimiya fetch is not at vendor_crmath.py's KIMIYA_TAG (${KM_TAG:-none})"
# The shortest-digit printer (M1a): src/fmtf.cyr against selah's tag, which CI fetches for the JSON and RFC 3339
# cross-checks too (.github/workflows/ci.yml, `selah:<tag>:<commit>`), so the two tags are held together here.
PAT='ok|stale|unverified' xrun python3 -I -B scripts/vendor_fmtf.py . --check
verdict '^vendor_fmtf: ok ' "vendor_fmtf.py --check"
FF_TAG=$(sed -nE 's/^TAG = "([0-9.]+)"$/\1/p' scripts/vendor_fmtf.py)
grep -qE "selah:${FF_TAG//./\\.}:[0-9a-f]{40}" .github/workflows/ci.yml ||
    fail "ci.yml's selah fetch is not at vendor_fmtf.py's TAG (${FF_TAG:-none})"
[ "$GATES_CI" -eq 1 ] && skip "cr_verify.py on aarch64 and PE (--ci: no qemu or wine)"
PAT='MISMATCH|DIFFER|cr_verify|special values' TAILN=6 run python3 -I -B scripts/oracle/cr_verify.py --quick \
    --targets "$CRV_TARGETS"
# cr_verify.py's own self-test: a tampered primitive must be caught (exit 1), by its own verdict, not a crash.
PAT='cr_verify|MISMATCH|tamper' TAILN=2 WANT=1 run python3 -I -B scripts/oracle/cr_verify.py --quick --only ln \
    --tamper ln --targets elf
grep -q '^cr_verify: FAILED' "$STEP" || fail "cr_verify.py --tamper ln (no 'cr_verify: FAILED' verdict)"
# D17: while rust-old/ exists, the record must be current and every tool must run from it without rust-old/
# (spec_facts.py --check: TOOLS from the record, SPEC_TOOLS under BHAVA_SPEC=check). Once rust-old/ is gone the record
# is the spec, and --tools runs the same TOOLS from it: their refusals gate, glibc's values are measured and never
# gated (a proposal awaiting the maintainer's confirmation: plan header (d), §7).
PAT='self-test' run python3 -I -B scripts/oracle/spec_facts.py --self-test
if [ -d rust-old/src ]; then
    PAT='spec_facts --check|DIFFERS|MISSING|STALE|did not|absent' TAILN=6 run python3 -I -B \
        scripts/oracle/spec_facts.py --check .
else
    PAT='spec_facts --tools|did not|absent' TAILN=6 run python3 -I -B scripts/oracle/spec_facts.py --tools .
fi
PAT='self-test' run python3 -I -B scripts/oracle/libm_model.py --self-test
# Class F (3) (ADR 009 row 24, M10 part 7b): mastishk 1.3.0's binary32 effects against 2.0.2's binary64, through
# bhava's neuroscience bridge. Measured, never gated by its values: --check holds the report to its reviewed record
# (scripts/oracle/f3_neuroscience.expected), so a change in either model is seen and re-recorded on purpose.
PAT='f3_neuroscience|Traceback' run python3 -I -B scripts/oracle/f3_neuroscience.py --check
# Class F (2) (M12): scripts/oracle/f2_tiers.py pairs the two tiers' golden rows and measures what moves between them
# (docs/guides/precision.md is written from its --report, measured and never gated); its self-test runs here.
PAT='f2_tiers|Traceback' run python3 -I -B scripts/oracle/f2_tiers.py --self-test
PAT='gen_f64' run python3 -I -B scripts/gen_f64.py . --self-test
PAT='gen_f64|problem|integrity' TAILN=6 run python3 -I -B scripts/gen_f64.py . --check
# Both tiers and [lib.dual] compile warning-free (port plan §7: the gate from M0 part 3).
PAT='gen_f64|warn|error' run python3 -I -B scripts/gen_f64.py . --build
# The field-address helpers (M3 part 2, ADR 015): the self-test compiles and runs its sample in the f32 tier and in
# gen_f64.py's twin of it; --check holds src/layout.cyr, src/layout_shared_data.cyr and tests/layout.tcyr current.
PAT='layout|passed|FAIL|warn' TAILN=4 run python3 -I -B scripts/oracle/layout.py --self-test .
PAT='layout' run python3 -I -B scripts/oracle/layout.py --check .
# The text and time oracles (M0 part 2c). gen_ucd.py --check cross-checks selah's and bijli's recorded tables, and
# rfc3339_ref.py --xcheck (its self-test first) selah's recorded chrono rows: no difference gates (ADR 008, ADR 014),
# but the gates require them checked.
PAT='gen_ucd' run python3 -I -B scripts/oracle/gen_ucd.py --self-test
PAT='gen_ucd --check|DISAGREES|unverified' TAILN=5 xrun python3 -I -B scripts/oracle/gen_ucd.py --check .
verdict '^- selah src/ai_data\.cyr .*: (agrees|DISAGREES)' "gen_ucd.py --check's selah cross-check"
verdict '^- bijli src/touchstone_data\.cyr .*: (agrees|DISAGREES)' "gen_ucd.py --check's bijli cross-check"
PAT='text_ref' run python3 -I -B scripts/oracle/text_ref.py --self-test
PAT='text_ref --agree' run python3 -I -B scripts/oracle/text_ref.py --agree .
# --xcheck runs the self-test first (a failure exits 1 with its message); a selah row it cannot model is a Refusal
# (exit 1, no summary line).
PAT='rfc3339_ref|differ|unverified' TAILN=3 xrun python3 -I -B scripts/oracle/rfc3339_ref.py --xcheck
grep -qE "^rfc3339_ref --xcheck: (selah's [0-9]+ rows: |unverified)" "$STEP" ||
    fail "rfc3339_ref.py --xcheck (no summary line: a row it cannot model?)"
# json_ref.py --xcheck (its self-test first; M0 part 3b, probe P4's oracle) selah's recorded serde_json float rows: as
# rfc3339_ref's, no difference gates (ADR 008), but the gates require them checked. It is the only guard on json_ref's
# text where that text still reads back to its value (a layout or tie error); one that does not fails P4's reference.
PAT='json_ref|differ|unverified' TAILN=3 xrun python3 -I -B scripts/oracle/json_ref.py --xcheck
grep -qE "^json_ref --xcheck: (selah's [0-9]+ rows: |unverified)" "$STEP" ||
    fail "json_ref.py --xcheck (no summary line: a row it cannot read?)"
# Every literal-plus-length call's length (M0 part 2a: two eprints wrote a NUL).
PAT='litlen' run python3 -I -B scripts/litlen.py src tests scripts/probes
# The 2.x store's export (M9, ADR 013 Decision 10): the script against a database of 2.1.0's tables it makes itself, and
# against tests/fixtures/export_v2.txt, which tests/patra_store.tcyr imports.
PAT='migrate_sqlite_v2|FAILED' run python3 -I -B scripts/migrate_sqlite_v2.py --self-test .
grep -q '^migrate_sqlite_v2 --self-test: ok ' "$STEP" || fail "migrate_sqlite_v2.py --self-test (no 'ok' verdict)"
# P12's name check (M0 part 3b, port-parity.md §14.6): no top-level name (or fn in a top-level block) of a vendored
# bundle (the seven bridges' siblings and patra) is also bhava's, another bundle's or a stdlib leaf's unless the two are
# the same text (a global `var` never: two copies share one storage), no bundle or leaf name is in bhava's namespace,
# no #define in one source set (fn bodies included) switches another's test (names compared by PP_HASH, as the
# preprocessor keys flags), and each bundle and each leaf of its include closure agrees with cyrius.lock (step 0 proves
# the lock agrees with the tags). Its self-test plants collisions first (it writes and removes build/p12_names/). Both
# stop when cyrius.cyml pins another cyrius than the one p12_names.py's rules were measured on (its TOOLCHAIN): --check
# exits 2 and the self-test fails until the rules are re-measured (§14.6; scripts/p12_matrix.py, which no gate runs,
# compiles the measured texts again).
PAT='p12_names' run python3 -I -B scripts/p12_names.py --self-test
PAT='p12_names: (ok|FAILED|CONFLICT|UNLOCKED|LEAF|UNREAD|STALE|cannot)' TAILN=8 run python3 -I -B \
    scripts/p12_names.py --check .
grep -q '^p12_names: ok: ' "$STEP" || fail "p12_names.py --check (no 'ok' verdict)"
# The upstream ledger (plan §10, M0 part 3c): every UPSTREAM(Ln) note names an open row, every open row's stand-in
# file carries its note, every request a row names exists in its repository (unverified where it is not checked out),
# and no draft in docs/development/issues/ waits unrecorded.
PAT='upstream_ledger' run python3 -I -B scripts/upstream_ledger.py --self-test
grep -q '^upstream_ledger --self-test: ok ' "$STEP" || fail "upstream_ledger.py --self-test (no 'ok' verdict)"
PAT='upstream_ledger' run python3 -I -B scripts/upstream_ledger.py --check
grep -q '^upstream_ledger: ok ' "$STEP" || fail "upstream_ledger.py --check (no 'ok' verdict)"
# P9's self-test (no build, about 5 s): p9_bundles.py's readers and checks against synthetic build logs, binaries,
# runs, manifests, rows and environments, and its main against a stand-in for cyrius and the runners; then each of
# its mutants (the script with one check removed or weakened), every one caught. The floors rise with the counts.
PAT='p9_bundles' run python3 -I -B scripts/p9_bundles.py --self-test
P9ST='^p9_bundles --self-test: ok \((20[5-9]|2[1-9][0-9]|[3-9][0-9]{2}|[0-9]{4,}) cases: .*; '   # at least 205 cases
P9ST+='(11[3-9]|1[2-9][0-9]|[2-9][0-9]{2}|[0-9]{4,}) of \2 mutants caught;'         # at least 113, every one caught
grep -qE "$P9ST" "$STEP" || fail "p9_bundles.py --self-test (no 'ok' verdict at its floors)"
# P6, the f32 drift (M0 part 3b, bite 3; port-parity.md §14.13; ADR 012, "What f32 costs"): scripts/p6_drift.py runs
# bhava 2.1.0's formulas in binary32, binary64 and exact arithmetic (Python and MPFR; run.sh's p6_drift, its library
# half, holds both tiers of the library to it). Its self-test (about 3 s) holds its contexts to exact rounding, its
# citations to the spec's recorded facts and each planted fault to a changed line; --check (about 3.5 s) recomputes
# the quick cases against scripts/p6_drift.expected and holds every recorded line to its digest. `--check --all`
# (about 7 min) runs by hand at milestone ends and pin moves. The floors rise with the counts.
PAT='p6_drift' run python3 -I -B scripts/p6_drift.py --self-test
P6ST='^p6_drift --self-test: ok \((310[89][0-9]|31[1-9][0-9]{2}|3[2-9][0-9]{3}|[4-9][0-9]{4}|[0-9]{6,}) checks: .*; '
P6ST+='(3[7-9]|[4-9][0-9]|[0-9]{3,}) of \2 mutants caught;'                        # at least 31,080 checks and 37
grep -qE "$P6ST" "$STEP" || fail "p6_drift.py --self-test (no 'ok' verdict at its floors)"
PAT='p6_drift' run python3 -I -B scripts/p6_drift.py --check
grep -q '^p6_drift --check: ok (' "$STEP" || fail "p6_drift.py --check (no 'ok' verdict)"
# P7's recording driver (no build, about 2 s; port-parity.md §14.14): its parsers, the bits checks, the aggregation,
# the quiet-host readers and the table on canned text, whole records through a fake World (order, pinning, waits,
# the warm-up, the pi's cleanup, the signals), then each of its mutants, every one caught. The record itself
# (--record) runs by hand, never here: speed is never gated.
PAT='p7_cost' run python3 -I -B scripts/p7_cost.py --self-test
P7ST='^p7_cost --self-test: ok \((5[6-9]|[6-9][0-9]|[1-9][0-9]{2,}) cases; (4[0-9]|[5-9][0-9]|[1-9][0-9]{2,}) of \2 '
P7ST+='mutants caught\)$'                                                  # at least 56 cases and 40, every one caught
grep -qE "$P7ST" "$STEP" || fail "p7_cost.py --self-test (no 'ok' verdict at its floors)"

# ── 2. Build and bundle ──────────────────────────────────────────────────────────────────────────────────────────
PAT='OK|error|warn|FAIL' run cyrius build src/main.cyr build/bhava
bw=$(grep -i warning "$STEP" | grep -viE "$KNOWN" | wc -l)
echo "bhava warning lines (build): $bw"
[ "$bw" -eq 0 ] || fail "cyrius build ($bw warning lines)"
# The binary runs (src/main.cyr's smoke line).
PAT='.' TAILN=1 run ./build/bhava
grep -q 'bhava ready' "$STEP" || fail "./build/bhava (no 'bhava ready' line)"
# --check compares every bundle distlib --all writes (the base and each [lib.*] profile) byte for byte; --all would
# rewrite them and hide a stale one, so the gate verifies and the developer repairs.
PAT='current|stale|differ|error|checked' TAILN=6 run cyrius distlib --check
# The bundles beside the core's, as a consumer takes them (D5): the core's, the feature's dependency and then bhava's own,
# warning-free (the static-data advisory included, plan §1.2 row 14) and run on each target. `cyrius distlib --all`
# compiles each bundle alone, and refuses these for the names of the core's they need; this build is what proves them.
consumer() { # consumer <name> <features, or - for none> <entry> <the lines it prints, joined by |> [advisory ok: 1]
    local t flag how ex bw ok=${5:-0} feat=()
    [ "$2" = - ] || feat=(--features "$2")
    for t in ${PROBE_TARGETS//,/ }; do
        case $t in
        elf) flag=() how=() ;;
        aarch64) flag=(--aarch64) how=(qemu-aarch64) ;;
        win) flag=(--win) how=(wine) ;;
        esac
        ex=./build/consumer-$1-$t
        PAT='OK|error|warn|FAIL' run cyrius build "${flag[@]}" "${feat[@]}" "$3" "$ex"
        bw=$(grep -i warning "$STEP" | grep -viE "$KNOWN" | { [ "$ok" -eq 1 ] && grep -vE "$ADVISORY" || cat; } | wc -l)
        [ "$bw" -eq 0 ] || fail "cyrius build --features $2, $t ($bw warning lines)"
        [ "$ok" -eq 1 ] && [ "$(grep -cE "$ADVISORY" "$STEP")" -gt 1 ] && fail "cyrius build of $1, $t (two advisories)"
        PAT='.' TAILN=2 run "${how[@]}" "$ex"
        [ "$(tr -d '\r' < "$STEP" | grep -vE '^[0-9a-f]{4}:fixme:' | paste -sd'|')" = "$4" ] ||
            fail "$3 on $t (it did not print: $4)"
    done
}
# [lib.store] (M9) has an example; each bridge-only bundle (M10) is compiled whole behind a main that only says so.
consumer store store docs/examples/store.cyr 'Scorpio is back|no such agent'
for f in ${F32_FEATURES//,/ }; do
    [ "$f" = store ] && continue
    if [ ! -f "dist/bhava-$f.cyr" ]; then
        skip "dist/bhava-$f.cyr (M10): until then probe P9 (section 5) builds its stand-in"
        continue
    fi
    printf '%s\n' 'include "dist/bhava.cyr"' "include \"dist/bhava-$f.cyr\"" 'alloc_init();' \
        "println(\"bhava-$f ready\");" 'sys_exit_group(0);' > "$OUT/consumer-$f.cyr"
    consumer "$f" "$f" "$OUT/consumer-$f.cyr" "bhava-$f ready"
done
# [lib.full] (M10's last part): every feature, the siblings' bundles and patra's first and then dist/bhava-full.cyr
# alone, the one build that may print the static-data advisory (once; plan §1.2 row 14, L10).
printf '%s\n' 'include "dist/bhava-full.cyr"' 'alloc_init();' 'println("bhava-full ready");' 'sys_exit_group(0);' \
    > "$OUT/consumer-full.cyr"
consumer full "$F32_FEATURES" "$OUT/consumer-full.cyr" "bhava-full ready" 1
# The f64 tier's bundles (M12; ADR 012 Decision 8), as cyrius.cyml's generated sections give them: the f64 core alone,
# both tiers in one program ([lib.dual]), each bridge's f64 bundle after the f64 core (its sibling's f64 bundle, or its
# one bundle, prepended by the feature), [lib.store64] after the f64 core, and [lib.full64] alone with every f64-tier
# feature, the one f64 build that may print the advisory. Each warning-free, and run on each target.
smoke() { # smoke <name> <bundle>...: a program that includes the bundles and says it is ready
    local name=$1 b
    shift
    { for b in "$@"; do echo "include \"$b\""; done
      printf '%s\n' 'alloc_init();' "println(\"bhava-$name ready\");" 'sys_exit_group(0);'; } > "$OUT/consumer-$name.cyr"
}
smoke f64 dist/bhava-f64.cyr
consumer f64 - "$OUT/consumer-f64.cyr" "bhava-f64 ready"
smoke dual dist/bhava-dual.cyr
consumer dual - "$OUT/consumer-dual.cyr" "bhava-dual ready"
for f in ${F64_FEATURES//,/ }; do
    b=${f%64}64
    smoke "$b" dist/bhava-f64.cyr "dist/bhava-$b.cyr"
    consumer "$b" "$f" "$OUT/consumer-$b.cyr" "bhava-$b ready"
done
smoke full64 dist/bhava-full64.cyr
consumer full64 "$F64_FEATURES" "$OUT/consumer-full64.cyr" "bhava-full64 ready" 1
# 2.1.0's example (M11): docs/examples/npc_personality.cyr on the core bundle, warning-free, prints exactly
# docs/examples/npc_personality.expected (gen.py's, from the models) on each target.
for t in ${PROBE_TARGETS//,/ }; do
    case $t in
    elf) flag=() how=() ;;
    aarch64) flag=(--aarch64) how=(qemu-aarch64) ;;
    win) flag=(--win) how=(wine) ;;
    esac
    ex=./build/npc-example-$t
    PAT='OK|error|warn|FAIL' run cyrius build "${flag[@]}" docs/examples/npc_personality.cyr "$ex"
    bw=$(grep -i warning "$STEP" | grep -viE "$KNOWN" | wc -l)
    [ "$bw" -eq 0 ] || fail "cyrius build docs/examples/npc_personality.cyr, $t ($bw warning lines)"
    PAT='.' TAILN=2 run "${how[@]}" "$ex"
    tr -d '\r' < "$STEP" | grep -vE '^[0-9a-f]{4}:fixme:' | cmp -s - docs/examples/npc_personality.expected ||
        fail "docs/examples/npc_personality.cyr on $t (not docs/examples/npc_personality.expected)"
done
# The guides' samples (M11 part 2): README.md's quick start, and the usage and migration guides' samples each as one
# program (scripts/doc_samples.py), built warning-free on ELF with the store bundle and run to exit 0 in a scratch
# directory, where the migration guide's import reads the 2.x export fixture.
run python3 -I -B scripts/doc_samples.py --self-test
DS=$OUT/doc-samples
rm -rf "$DS"
run python3 -I -B scripts/doc_samples.py --write "$DS" .
mkdir -p "$DS/run" && cp tests/fixtures/export_v2.txt "$DS/run/agent.export"
for n in readme usage migration; do
    PAT='OK|error|warn|FAIL' run cyrius build --features store "$DS/$n.cyr" "$DS/$n"
    bw=$(grep -i warning "$STEP" | grep -viE "$KNOWN" | wc -l)
    [ "$bw" -eq 0 ] || fail "cyrius build of $n's samples ($bw warning lines)"
    PAT='.' TAILN=2 run bash -c "cd '$DS/run' && '../$n'"
done

# ── 3. The parity corpus on every target, one at a time: ELF, ELF --bounds, PE (wine), aarch64 (qemu) ─────────────
[ "$GATES_CI" -eq 1 ] && skip "cyrius test --win and --aarch64 (--ci: no wine or qemu)"
nsuites=$(count "$SUITES")
# Each parity harness (tests/parity*.tcyr) prints one summary line.
nharness=$(count "$(files tests -name 'parity*.tcyr')")
# A target's log less the compiler's notes (its unreachable-fn counts differ by target) must equal ELF's. wine's own
# notes of what it has not implemented (`0024:fixme:file:NtLockFile …`, at patra's first lock) are no output of ours.
gated() { grep -vE '^note:|^warning:lib/|^[0-9a-f]{4}:fixme:' "$1"; }
for t in "${TESTS[@]}"; do
    log="$OUT/test${t:-_elf}.log"
    STEP=$log
    echo "=== cyrius test $t"
    s=$(now)
    cyrius test $t > "$log" 2>&1
    rc=$?
    # The --win runner sometimes drops the tail of one test's output while the test exits 0 and is counted passed
    # (cyrius:docs/development/issues/2026-12-03-test-win-drops-the-tail-of-a-test-output.md, sharira's
    # port-parity.md §19), in whichever suite was running: rerun the PE step once, and say so, when every test exited 0
    # but the log differs from ELF's. A second loss fails below; a real failure fails both runs.
    if [ "$t" = "--win" ] && [ "$rc" -eq 0 ] && ! diff -q <(gated "$OUT/test_elf.log") <(gated "$log") > /dev/null; then
        echo "--- the PE output differs from ELF's with every test passing (cut short?): rerunning the PE step once"
        mv "$log" "$OUT/test--win.cut.log"
        cyrius test $t > "$log" 2>&1
        rc=$?
    fi
    e=$(now)
    echo "--- exit $rc ($(elapsed "$s" "$e") s)"
    TIMES+=("$(elapsed "$s" "$e") s  cyrius test $t")
    grep -E 'parity summary' "$log"
    grep -E '^[0-9]+ passed, [0-9]+ failed' "$log" | tail -1
    warns=$(grep -i warning "$log" | grep -viE "$KNOWN" | wc -l)
    adv=$(grep -cE "$ADVISORY" "$log")
    echo "bhava warning lines: $warns (static-data advisories among them: $adv; none is accepted before [lib.full])"
    [ "$rc" -eq 0 ] || fail "cyrius test $t (exit $rc)"
    # One clean summary per parity harness.
    nsum=$(grep -cE 'parity summary' "$log")
    if [ "$nsum" -ne "$nharness" ] || grep -E 'parity summary' "$log" | grep -vq ' 0 failing '; then
        fail "cyrius test $t ($nsum parity summaries for $nharness harnesses, or one not clean)"
    fi
    # Every suite on disk ran: a suite that stopped being picked up would otherwise pass unseen.
    grep -qE "^$nsuites passed, 0 failed\$" "$log" || fail "cyrius test $t (not all $nsuites suites passed)"
    [ "$warns" -eq 0 ] || fail "cyrius test $t ($warns bhava warning lines)"
done
# The same corpus result on every target that ran: each log, less the compiler's notes, equals ELF's.
echo "=== every target against ELF: the parity summaries and the per-function lines"
for t in "${TESTS[@]}"; do
    [ -n "$t" ] || continue
    if diff <(gated "$OUT/test_elf.log") <(gated "$OUT/test$t.log") > "$OUT/diff$t.out"; then
        echo "cyrius test $t: identical to ELF"
    else
        STEP=$OUT/diff$t.out
        fail "cyrius test $t output differs from ELF"
    fi
done

# ── 4. Benchmarks, fuzzing, coverage, hygiene, vet, audit ────────────────────────────────────────────────────────
PAT='passed|failed|ns avg' TAILN=6 run cyrius bench
nbenches=$(count "$BENCHES")
grep -qE "^=== $nbenches passed, 0 failed ===\$" "$STEP" || fail "cyrius bench (not all $nbenches benches)"
bw=$(grep -i warning "$STEP" | grep -viE "$KNOWN" | wc -l)
echo "bench: bhava warning lines: $bw"
[ "$bw" -eq 0 ] || fail "cyrius bench ($bw bhava warning lines)"
# Every reader of untrusted input (JSON, Markdown, sentiment text, BHAVA_LOG, the store) joins a fuzz harness as it
# lands; poison mode =ab runs each harness twice (plan §7). Every harness on disk must run.
PAT='passed|failed|FAIL|fuzz' run cyrius fuzz --poison=ab --bounds
nfuzz=$(count "$HARNESSES")
grep -qE "^=== $nfuzz passed, 0 failed ===\$" "$STEP" || fail "cyrius fuzz (not all $nfuzz harnesses)"
fw=$(grep -i warning "$STEP" | grep -viE "$KNOWN" | wc -l)
[ "$fw" -eq 0 ] || fail "cyrius fuzz ($fw bhava warning lines)"
if grep -qE '^fn bhv_' src/*.cyr; then
    PAT='Functions executed|failed|below' run cyrius coverage --exec --min 80
else
    skip "cyrius coverage --exec --min 80 (no public bhv_ fn in src/ until M1a: nothing to measure)"
fi
# A probe may include its generated twin (build/probes/, gitignored), and lint compiles a file's includes: write the
# twins first, so a fresh checkout lints the probe files as the probe run builds them.
PAT='twins|FAIL' run bash scripts/probes/run.sh --twins
echo "=== fmt/lint/doc per file"
s=$(now)
fails=0
nfiles=0
STEP=$OUT/hygiene.out
: > "$STEP"
for f in $(files src tests benches fuzz scripts/probes docs/examples \( -name '*.cyr' -o -name '*.tcyr' \
    -o -name '*.bcyr' -o -name '*.fcyr' \)); do
    nfiles=$((nfiles + 1))
    cyrius fmt --check "$f" > /dev/null 2>&1 || { echo "fmt FAIL $f" | tee -a "$STEP"; fails=$((fails + 1)); }
    # Lint is read by its exit status as well as its warning lines (L17: a refusal must never be skipped silently). It
    # refuses an impl whose trait another file declares, so src/patra_store.cyr is linted behind src/store.cyr's, and
    # its f64 twin (M12) behind the twin's.
    lf=$f
    if [ "$f" = src/patra_store.cyr ]; then
        lf=$OUT/lint-patra_store.cyr
        { echo 'include "src/store.cyr"'; cat "$f"; } > "$lf"
    elif [ "$f" = src/f64/patra_store.cyr ]; then
        lf=$OUT/lint-patra_store64.cyr
        { echo 'include "src/f64/store.cyr"'; cat "$f"; } > "$lf"
    fi
    lout=$(cyrius lint "$lf" 2>&1)
    lrc=$?
    if [ "$lrc" -ne 0 ] || echo "$lout" | grep -qE '^[1-9][0-9]* warnings?$|: warning|^ *warn '; then
        echo "$lout" | grep -E 'warn|error' | head -3 | tee -a "$STEP"
        echo "  ^ lint $f (exit $lrc)" | tee -a "$STEP"
        fails=$((fails + 1))
    fi
done
# Every file's functions are documented (cyrius audit checks them too, but this loop names the file). doc --check
# exits with the number of undocumented functions, or 1 when it cannot read the file: both are read.
for f in $(files src tests benches fuzz scripts/probes docs/examples \( -name '*.cyr' -o -name '*.tcyr' \
    -o -name '*.bcyr' -o -name '*.fcyr' \)); do
    dout=$(cyrius doc --check "$f" 2>&1)
    drc=$?
    if [ "$drc" -ne 0 ] || echo "$dout" | grep -qE '[1-9][0-9]* undocumented'; then
        echo "$dout" | grep -E 'undocumented|error' | head -3 | tee -a "$STEP"
        echo "  ^ doc $f (exit $drc)" | tee -a "$STEP"
        fails=$((fails + 1))
    fi
done
e=$(now)
echo "--- fmt/lint/doc: $nfiles files, $fails failures ($(elapsed "$s" "$e") s)"
TIMES+=("$(elapsed "$s" "$e") s  fmt/lint/doc per file")
[ "$fails" -eq 0 ] || fail "fmt/lint/doc ($fails)"
PAT='.' run cyrius vet src/main.cyr
# Read by its own exit status: never piped (a pipe would report the last command's status).
PAT='ok:|FAIL|error|passed|failed' TAILN=8 run cyrius audit

# ── 5. The probes (M0 steps 4 and 9): every one builds warning-free and agrees with its reference on each target ────
[ "$GATES_CI" -eq 1 ] && skip "the probes and P9 on aarch64 and PE (--ci: no qemu or wine)"
PAT='probe|FAIL|ok' TAILN=30 run bash scripts/probes/run.sh --targets "$PROBE_TARGETS"
# Probe P9 (plan §5 step 9, §1.2 row 14, D5, L10; port-parity.md §14.7): src/main.cyr built with `cyrius build
# --features` for the core, each feature alone, the seven bridges and all eight, on each target, and each binary run
# there (`bhava ready` on stdout, nothing on stderr, exit 0; a binary built and never run fails too). DCE on by every
# build's own notes; each feature alone carries its sibling and the core none (cyrius.cyml's [deps.<dep>] blocks, and
# each single's static data and string pool above the core's). No warning line but the static-data advisory; the
# advisory exactly where p9_bundles.py's SHAPE records it, and in a core, one-bridge or store build nowhere but a
# crossing L10_CROSSINGS records (none since the sibling re-pin). The 28 pairs are `--all --check`'s, run by hand when a dependency's
# tag, the lock or the pin moves.
PAT='p9_bundles|FAILED' TAILN=12 run python3 -I -B scripts/p9_bundles.py --check --targets "$PROBE_TARGETS"
# Every build built and every binary ran clean (the backreference, GNU grep's extension to ERE), and 0 problems.
P9CK='^p9_bundles --check: ([0-9]+) builds? \(11 sets on [0-9] targets?\), \1 built and \1 ran clean; '
grep -qE "$P9CK"'.* 0 problem\(s\);' "$STEP" ||
    fail "p9_bundles.py --check (no clean summary line for its 11 sets)"

# ── 6. Bookkeeping ───────────────────────────────────────────────────────────────────────────────────────────────
if [ -f scripts/upstream_ledger.py ]; then
    PAT='FAIL|ledger rows|note:' run python3 -I -B scripts/upstream_ledger.py --check
else
    skip "scripts/upstream_ledger.py (M0 part 3c, the upstream drafts: port plan §5 step 10, §10)"
fi
# From M1a's first public bhv_ fn, surface parity and the Rust-test ledger are required: an absent script then fails,
# never SKIPs.
M1A=0
grep -qE '^fn bhv_' src/*.cyr && M1A=1
for tool in "scripts/surface_parity.py .|MISSING|STALE|UNKNOWN|surface parity" \
    "scripts/rust_test_ledger.py . --check|LEDGER|STALE|rust-test ledger"; do
    cmd=${tool%%|*}
    script=${cmd%% *}
    if [ -f "$script" ]; then
        PAT=${tool#*|} run python3 -I -B $cmd
    elif [ "$M1A" -eq 1 ]; then
        fail "$script is absent, and src/ has a public bhv_ fn (M1a): it is required"
    else
        skip "$script (M1a, with the first public fn)"
    fi
done
skip "the milestone's range-edge sweep (from M1a, with each module's golden grid: plan §7)"

STEP=/dev/null
echo "=== lib/ and cyrius.lock unchanged by the run"
[ "$LIB0" = "$(lib_digest)" ] || fail "lib/ or cyrius.lock changed during the run (a resolve re-vendored lib/)"
echo "=== staged (must be empty: the maintainer does all git)"
git diff --cached --name-only
[ -z "$(git diff --cached --name-only)" ] || fail "staged files (the maintainer does all git)"

echo "=== step times"
printf '  %s\n' "${TIMES[@]}"
echo "=== total $(($(date +%s) - T0)) s"
if [ "${#FAILED[@]}" -gt 0 ]; then
    echo "=== FAILED: ${#FAILED[@]} step(s)"
    printf '  %s\n' "${FAILED[@]}"
    exit 1
fi
echo "=== all steps exited 0"
