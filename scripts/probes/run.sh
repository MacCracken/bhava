#!/usr/bin/env bash
# bhava — the M0 probes (port plan §5 steps 4 and 9; the write-ups go in docs/development/port-parity.md).
#
#   bash scripts/probes/run.sh [probe...]     # `run.sh p1` or `run.sh p1_math`; with no argument, every probe below
#   bash scripts/probes/run.sh --targets elf  # only these targets (a comma list of elf, aarch64, win; default all
#                                             # three): scripts/gates.sh --ci runs ELF only, having no qemu or wine
#
# A probe is scripts/probes/<stem>.cyr (<stem> is p<N>_<name>), listed in PROBES below, with a reference for what it
# prints:
#   <stem>.expected           its output on x86_64 ELF, line for line, recorded on the pinned toolchain;
#   <stem>.expected-aarch64   only where aarch64 legitimately prints something else, and
#   <stem>.expected-win       only where PE does; the probe says why in a comment line;
#   or <stem>.py              when there is no .expected: a Python reference (python3 -I -B, standard library only)
#                             whose output every target must reproduce.
# For each probe asked for, one target at a time (x86_64 ELF, then aarch64 under qemu-aarch64, then x86_64 PE under
# wine), this script
# - builds it into build/probes/ (cyrius build, --aarch64, --win); the build must succeed with no warning line;
# - runs it and compares its stdout (carriage returns dropped) with that target's reference, line by line: a changed,
#   missing or extra line fails, and so does a non-zero exit. Wine can stop writing and still exit 0, so it is the line
#   comparison, not the exit status, that catches a cut-short run;
# - prints one summary line for the probe on that target.
# It exits 0 when every build and comparison passed, 1 when any failed, and 2 on a usage error. Everything it writes is
# under build/probes/ (gitignored). Nothing here compiles or runs Rust (ADR 008).
#
# A probe joins by adding its stem to PROBES. A probe whose facts are compile-time (a variant that must be refused,
# P0's) adds its own step here when it lands.
set -u
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT" || exit 2
DIR=scripts/probes
OUT=build/probes
TIMEOUT=600

# Every probe this script runs, in order.
PROBES=(p1_math)
TARGETS=(elf aarch64 win)

usage() {
    echo "usage: bash scripts/probes/run.sh [--targets elf,aarch64,win] [probe...]    (probes: ${PROBES[*]}; a probe" \
        "is named p<N> or by its stem)" >&2
    exit 2
}

SELECTED=()
args=("$@")
i=0
while [ "$i" -lt "${#args[@]}" ]; do
    a=${args[$i]}
    i=$((i + 1))
    case $a in
        -h | --help) usage ;;
        --targets)
            [ "$i" -lt "${#args[@]}" ] || usage
            tlist=${args[$i]}
            case $tlist in *$'\n'*) echo "run.sh: a newline in the target list" >&2; usage ;; esac
            IFS=, read -r -a TARGETS <<< "$tlist"
            i=$((i + 1))
            [ "${#TARGETS[@]}" -gt 0 ] || usage
            seen=" "
            for t in "${TARGETS[@]}"; do
                case $t in elf | aarch64 | win) ;; *) echo "run.sh: unknown target '$t'" >&2; usage ;; esac
                case $seen in *" $t "*) echo "run.sh: target '$t' given twice" >&2; usage ;; esac
                seen="$seen$t "
            done
            # A trailing or doubled comma leaves an empty field, which read drops: refuse it rather than ignore it.
            case $tlist in ,* | *, | *,,*) echo "run.sh: an empty target in '$tlist'" >&2; usage ;; esac
            continue
            ;;
    esac
    found=""
    for p in "${PROBES[@]}"; do
        if [ "$a" = "$p" ] || [ "$a" = "${p%%_*}" ]; then found=$p; fi
    done
    if [ -z "$found" ]; then
        echo "run.sh: unknown probe '$a'" >&2
        usage
    fi
    SELECTED+=("$found")
done
[ "${#SELECTED[@]}" -gt 0 ] || SELECTED=("${PROBES[@]}")

mkdir -p "$OUT" || exit 2
FAILED=0

# first_diff <out> <ref>: where <out> first departs from <ref> (a changed, extra or missing line); nothing if no line
# differs. <ref> is never empty (checked before), so awk's NR == FNR marks its lines.
first_diff() {
    awk 'NR == FNR { want[FNR] = $0; n = FNR; next }
         { m = FNR
           if (FNR > n) { printf "line %d is extra: \"%s\"", FNR, $0; bad = 1; exit }
           if ($0 != want[FNR]) { printf "line %d: got \"%s\", want \"%s\"", FNR, $0, want[FNR]; bad = 1; exit } }
         END { if (!bad && m < n) printf "line %d is missing: want \"%s\"", m + 1, want[m + 1] }' "$2" "$1"
}

# report <stem> <target> <ok|FAILED> <text>: the summary line for one probe on one target.
report() {
    echo "probe $1 ($2): $3$4"
    [ "$3" = ok ] || FAILED=$((FAILED + 1))
}

for stem in "${SELECTED[@]}"; do
    src=$DIR/$stem.cyr
    genref=""
    if [ ! -f "$src" ]; then
        for t in "${TARGETS[@]}"; do report "$stem" "$t" FAILED ": no $src"; done
        continue
    fi
    if [ ! -f "$DIR/$stem.expected" ] && [ -f "$DIR/$stem.py" ]; then
        genref=$OUT/$stem.ref
        if ! python3 -I -B "$DIR/$stem.py" > "$genref" 2> "$OUT/$stem-ref.err"; then
            for t in "${TARGETS[@]}"; do report "$stem" "$t" FAILED ": its reference $DIR/$stem.py failed"; done
            head -3 "$OUT/$stem-ref.err"
            continue
        fi
    fi
    for t in "${TARGETS[@]}"; do
        case $t in
            elf) flag=() bin=$OUT/$stem runner=() tool=cyrius ;;
            aarch64) flag=(--aarch64) bin=$OUT/$stem-aarch64 runner=(qemu-aarch64) tool=qemu-aarch64 ;;
            win) flag=(--win) bin=$OUT/$stem.exe runner=(env WINEDEBUG=-all wine) tool=wine ;;
        esac
        ref=""
        for r in "$DIR/$stem.expected-$t" "$DIR/$stem.expected" "$genref"; do
            if [ -n "$r" ] && [ -f "$r" ]; then
                ref=$r
                break
            fi
        done
        if [ -z "$ref" ] || [ ! -s "$ref" ]; then
            report "$stem" "$t" FAILED ": no reference ($DIR/$stem.expected or $DIR/$stem.py)"
            continue
        fi
        if ! command -v "$tool" > /dev/null 2>&1; then
            report "$stem" "$t" FAILED ": $tool is not installed"
            continue
        fi
        log=$OUT/$stem-$t.build
        rm -f "$bin"
        if ! cyrius build "${flag[@]}" "$src" "$bin" > "$log" 2>&1; then
            report "$stem" "$t" FAILED ": the build failed ($log)"
            grep -v 'note' "$log" | head -3
            continue
        fi
        w=$(grep -c 'warning' "$log")
        if [ "$w" -ne 0 ]; then
            report "$stem" "$t" FAILED ": the build printed $w warning lines ($log)"
            grep 'warning' "$log" | head -3
            continue
        fi
        raw=$OUT/$stem-$t.raw
        got=$OUT/$stem-$t.out
        timeout "$TIMEOUT" "${runner[@]}" "./$bin" > "$raw" 2> "$OUT/$stem-$t.err"
        rc=$?
        tr -d '\r' < "$raw" > "$got"
        nref=$(wc -l < "$ref")
        ngot=$(wc -l < "$got")
        where=$(first_diff "$got" "$ref")
        if [ "$rc" -eq 0 ] && [ -z "$where" ] && cmp -s "$got" "$ref"; then
            report "$stem" "$t" ok ", $ngot lines identical to $ref"
        elif [ -z "$where" ] && [ "$rc" -eq 0 ]; then
            report "$stem" "$t" FAILED ": every line matches $ref but the bytes differ (the final newline?)"
        else
            [ -n "$where" ] || where="every line matches $ref"
            report "$stem" "$t" FAILED ": exit $rc, $ngot of $nref lines; $where"
        fi
    done
done

if [ "$FAILED" -gt 0 ]; then
    echo "probes: FAILED ($FAILED of $((${#SELECTED[@]} * ${#TARGETS[@]})) probe runs)"
    exit 1
fi
echo "probes: all ok (${#SELECTED[@]} probes on ${#TARGETS[@]} targets)"
exit 0
