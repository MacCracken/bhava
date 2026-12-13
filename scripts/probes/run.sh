#!/usr/bin/env bash
# bhava — the M0 probes (port plan §5 steps 4 and 9; the write-ups go in docs/development/port-parity.md).
#
#   bash scripts/probes/run.sh [probe...]     # `run.sh p1` (every p1_* stem) or `run.sh p1_math`; with no argument,
#                                             # every probe below
#   bash scripts/probes/run.sh --targets elf  # only these targets (a comma list of elf, aarch64, win; default all
#                                             # three): scripts/gates.sh --ci runs ELF only, having no qemu or wine
#   bash scripts/probes/run.sh --twins        # only write the probes' twins and exit: scripts/gates.sh does this
#                                             # before it lints the probe files, which include them
#
# A probe is scripts/probes/<stem>.cyr (<stem> is p<N>_<name>), listed in PROBES below, with a reference for what it
# prints:
#   <stem>.expected           its output on x86_64 ELF, line for line, recorded on the pinned toolchain;
#   <stem>.expected-aarch64   only where aarch64 legitimately prints something else, and
#   <stem>.expected-win       only where PE does; the probe says why in a comment line;
#   <stem>.wine-before-<V>    PE's answers under a wine older than <V>, where wine itself has changed since (its
#                             comment lines say how): each of its lines takes the place of the PE reference's line with
#                             its fact id (its first word) when the installed wine is older than <V>. Every line must
#                             name one fact of that reference and differ from it, whichever wine the host has;
#   or <stem>.py              when there is no .expected: a Python reference (python3 -I -B, standard library only)
#                             whose output every target must reproduce.
# For each probe asked for, one target at a time (x86_64 ELF, then aarch64 under qemu-aarch64, then x86_64 PE under
# wine), this script
# - builds it into build/probes/ (cyrius build, --aarch64, --win); the build must succeed with no warning line;
# - runs it and compares its stdout (carriage returns dropped) with that target's reference, line by line: a changed,
#   missing or extra line fails, and so does a non-zero exit. Wine can stop writing and still exit 0, so it is the line
#   comparison, not the exit status, that catches a cut-short run;
# - prints one summary line for the probe on that target.
# A probe may also have
#   <stem>.compile   its compile-time facts, one per line (a blank line or one starting with `#` is a comment), and
#                    one line `facts <N>`, the number of facts, so that deleting one fails. Each fact is a -D variant
#                    of <stem>.cyr. <text> is matched against the compiler's messages only (what follows
#                    `error:<file>:L:C: ` or `warning:<file>:L:C: `, or `:L: ` for a message with no column (a call
#                    through a dyn with the wrong count), at the start of a line or after the compiler's
#                    `compile <src> -> <out> [<arch>] ` banner), never a source line it echoes or a note:
#                      refuse <D>[,<D>...] <text>      the build must fail with an error message containing <text>;
#                      warn <D>[,<D>...] <N> <text>    the build must succeed with exactly N warning lines, each a
#                                                      warning message containing <text>;
#                      clean <D>[,<D>...]              the build must succeed with no warning line;
#                      run <D>[,<D>...] <file>         on each target, the variant must build, printing the warning
#                                                      lines its pair (below) wants, and, run, exit 0 printing exactly
#                                                      scripts/probes/<file>-<target> if that exists, or else
#                                                      scripts/probes/<file>, named <stem>.<x>.expected; neither may
#                                                      be empty.
#                    refuse, warn and clean build for x86_64 ELF only, since the diagnostics come from the front end.
#                    A run fact's pair is the warn or clean fact on the same set of names, which it must have; its
#                    builds on every target must print the pair's warnings, as many, each with the pair's text. A run
#                    fact's name of the form <P>_<NN>_<nn> (P0F_07_13) needs a line in each reference it is held to
#                    that starts with the id <P>-<NN>.<nn> and a space, so its form's value is printed. Every name in
#                    a run fact or in a fact with several names must also be the only name of a refuse, warn or clean
#                    fact, so each name is pinned by itself. Every name must be tested with `#ifdef` or `#ifndef` in
#                    <stem>.cyr or a scripts/probes/ file it includes, and every name tested there must be a fact's,
#                    the compiler's own target names excepted (CYRIUS_TARGET_LINUX, _WIN, _MACOS, _AGNOS, _EFI, _CX,
#                    CYRIUS_ARCH_X86, _AARCH64; any other CYRIUS_ name, a misspelling, is an orphan); a probe that
#                    tests a name needs its .compile. A warn, clean or run variant must change the build: a binary
#                    and a build log identical to the plain build's mean the -D reached no code. Every
#                    scripts/probes/<stem>.<x>.expected[-<t>] must be a run fact's reference, and not empty.
#   <stem>.twin      generated inputs, one `<in> <out>` pair per line (comments as above). Before each probe this
#                    script removes every .cyr under build/probes/, subdirectories and symlinks included (only twins
#                    are written there), then writes each <out>, a .cyr under build/probes/, from the f32-tier file
#                    <in> with `scripts/gen_f64.py . --file <in> <out>`, so the probe can include both tiers (P11).
#                    <in> must be one of the probe's files (it includes the source too); every build/probes/ file the
#                    probe includes must be an <out>, and every <out> must be included. Paths are compared canonical
#                    and from the root (`./`, `//`, `..`, an absolute path and every symlink resolved).
#   <stem>.features  the cyrius.cyml features the probe builds with: one line (comments as above), a comma list of
#                    `[features]` names, passed as `cyrius build --features <list>` to every build of the probe (its
#                    plain build, each compile fact's, every target's), so the build takes those optional deps'
#                    bundles from lib/ (`cyrius deps --features` vendors them; P10, P12). A probe whose list names
#                    every `[features]` name but `default` is a [lib.full] build: each of its builds (its plain
#                    build, each compile fact's, every target's) may print the compiler's static-data advisory,
#                    `warning: large static data (<N> bytes) — consider alloc() for buffers >4KB`, once, as a line of
#                    its own or after the banner, and it is not counted as a warning line; CLAUDE.md accepts the
#                    advisory in [lib.full] builds only (port plan §1.2 row 14, L10). A second one counts, as does
#                    the advisory in any other probe's build.
# Every probe's files (<stem>.cyr and the scripts/probes/ files it includes, directly or not) keep these rules, checked
# before anything is built:
# - an include is resolved as cyrius resolves it, from the root, else from the entry's directory (scripts/probes/), and
#   must land under src/, lib/, scripts/probes/ or build/probes/ (an <out>); `#ref`, which reads a file too, is refused;
# - a name is tested only with `#ifdef` or `#ifndef`: `#if`, `#elif` and `#ifplat` are refused (a -D cannot turn an
#   `#if NAME` on, and `#ifplat` hides a target name from the orphan check);
# - a `#deprecated` or `#assert` string, on its line or the next, holds no backslash escape but `\\` and `\"`, and
#   closes on its line: the compiler prints the string raw, so a newline in it (`\n`, `\x0a`, `\u000a`, a raw one)
#   could forge a diagnostic;
# - a reference is a file, not a symlink; a per-target one is <stem>.expected-aarch64 or -win (a run reference's
#   too), not empty, and any other spelling after <stem>.expected or <stem>.<x>.expected is refused; a probe with a
#   .py takes no <stem>.expected and no per-target file (either would replace the Python reference); a run reference
#   needs a .compile.
# These rules catch mistakes (a typo, a stale or misnamed file, a forgotten fact), not a hostile probe: one written to
# forge a diagnostic or pass a fact by other means can (a `#define` body, a `#deprecated` message carrying a fact's
# text, a value printed by another variant's block). Review guards that.
# A Python reference may import scripts/oracle's modules (MPFR through ctypes) by putting that directory on sys.path.
# Every run has six variables in its environment, so a probe can read values it knows (P8): BHAVA_PROBE_ENV is
# `bhava-probe`, BHAVA_PROBE_EMPTY is set and empty, BHAVA_PROBE_4095 is 4095 `x`s and BHAVA_PROBE_4096 4096, the two
# sides of PE's getenv limit (it reads a value of 4096 bytes or more as absent), and BHAVA_PROBE_LONG and
# BHAVA_PROBE_PAD 20000 each (under Windows' 32767-character limit), so every run's environment passes the stdlib's
# environment buffer's first two sizes (16384 and 32768 bytes). A run sees nothing else of the caller's environment
# but PATH, HOME, WINEPREFIX and USER (env -i; LANG=C.UTF-8 and WINEDEBUG=-all set), so what it reads is the same
# whoever runs it (on PE, wine builds a Windows environment from these and adds names of its own). Every exported
# CYRIUS_* (cycc reads some 45 of them), CYRIUS_HOME excepted, and every BHAVA_PROBE* name in any case (PE's getenv
# ignores case) is removed from the builds' environment too, so none can change what a probe builds. Every build, run
# and Python reference is under a timeout, and no run leaves a core file (a crash under qemu-aarch64 writes one of
# about 270 MB into the working directory, the repository's root). One run.sh runs at a time per checkout (a lock on
# build/probes/.lock, whose descriptor no child inherits; a second run.sh waits): each probe clears build/probes/ of
# twins, so two at once would break each other.
# It exits 0 when every build and comparison passed, 1 when any failed, and 2 on a usage error. Everything it writes is
# under build/probes/ (gitignored). Nothing here compiles or runs Rust (ADR 008).
#
# A probe joins by adding its stem to PROBES; a run of every probe fails on a probe file whose stem is not there.
set -u
for v in $(compgen -e); do
    case $v in CYRIUS_HOME) ;; CYRIUS_* | [Bb][Hh][Aa][Vv][Aa]_[Pp][Rr][Oo][Bb][Ee]*) unset "$v" ;; esac
done
ulimit -c 0
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT" || exit 2
DIR=scripts/probes
OUT=build/probes
TIMEOUT=600
PROBE_ENV=(BHAVA_PROBE_ENV=bhava-probe BHAVA_PROBE_EMPTY= "BHAVA_PROBE_4095=$(printf '%4095s' '' | tr ' ' x)"
    "BHAVA_PROBE_4096=$(printf '%4096s' '' | tr ' ' x)" "BHAVA_PROBE_LONG=$(printf '%20000s' '' | tr ' ' x)"
    "BHAVA_PROBE_PAD=$(printf '%20000s' '' | tr ' ' x)")
# A run sees only these and PROBE_ENV (env -i), so what it reads of its environment is the same for every caller.
RUN_ENV=(PATH="$PATH" HOME="${HOME:-/}" LANG=C.UTF-8 WINEDEBUG=-all)
[ -z "${WINEPREFIX:-}" ] || RUN_ENV+=(WINEPREFIX="$WINEPREFIX")
[ -z "${USER:-}" ] || RUN_ENV+=(USER="$USER")

# The installed wine's version (`wine-10.0 (Ubuntu …)` gives 10.0), for the <stem>.wine-before-<V> files; empty
# without a wine.
WINE_VERSION=$(wine --version 2>/dev/null | sed -n 's/^wine-\([0-9][0-9.]*[0-9]\).*/\1/p' | head -1)

# wine_older <V>: true when the installed wine is older than version V.
wine_older() {
    [ -n "$WINE_VERSION" ] && [ "$WINE_VERSION" != "$1" ] &&
        [ "$(printf '%s\n%s\n' "$WINE_VERSION" "$1" | sort -V | head -1)" = "$WINE_VERSION" ]
}

# wine_ref <stem> <ref> <out>: writes into <out> the PE reference <ref> with each line of every <stem>.wine-before-<V>
# whose <V> is above the installed wine in place of the line with its fact id, the oldest <V> applied last; prints the
# files it applied. Returns 1, saying why, when a line names no fact of <ref> or names one twice.
wine_ref() {
    local stem=$1 ref=$2 out=$3 f v applied=""
    cp -- "$ref" "$out" || return 1
    for f in $(ls -- "$DIR/$stem".wine-before-* 2>/dev/null | sort -rV); do
        v=${f##*.wine-before-}
        wine_older "$v" || continue
        if ! awk 'NR == FNR { if ($0 !~ /^#/ && NF > 0) { line[$1] = $0; ids[++n] = $1 } next }
                  ($1 in line) { if (seen[$1]++) { bad = $1; exit 1 } print line[$1]; next }
                  { print }
                  END { if (bad != "") exit 1; for (i = 1; i <= n; i++) if (!(ids[i] in seen)) exit 1 }' \
            "$f" "$out" > "$out.tmp"; then
            echo "$f names a fact $ref does not have, or one it has twice"
            return 1
        fi
        mv -- "$out.tmp" "$out"
        applied="$applied ${f#"$DIR"/}"
    done
    echo "$applied"
}

# Every probe this script runs, in order.
PROBES=(p0_lang p0_forms p1_math p2_midpoints p3_soak p4_json p5_stdlib p6_drift p7_cost p8_targets p10_store
    p11_curves p12_bundles)
TARGETS=(elf aarch64 win)

usage() {
    echo "usage: bash scripts/probes/run.sh [--targets elf,aarch64,win | --twins] [probe...]    (probes:" \
        "${PROBES[*]}; a probe is named p<N> or by its stem)" >&2
    exit 2
}

SELECTED=()
TWINS_ONLY=0
args=("$@")
i=0
while [ "$i" -lt "${#args[@]}" ]; do
    a=${args[$i]}
    i=$((i + 1))
    case $a in
        -h | --help) usage ;;
        --twins) TWINS_ONLY=1; continue ;;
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
            # read drops a trailing comma's empty field: refuse it (a leading or doubled one is refused above as an
            # unknown target ''; the pattern keeps them too, defensively).
            case $tlist in ,* | *, | *,,*) echo "run.sh: an empty target in '$tlist'" >&2; usage ;; esac
            continue
            ;;
    esac
    # `p0` names every stem p0_*; a stem names itself.
    found=0
    for p in "${PROBES[@]}"; do
        if [ "$a" = "$p" ] || [ "$a" = "${p%%_*}" ]; then
            SELECTED+=("$p")
            found=1
        fi
    done
    if [ "$found" -eq 0 ]; then
        echo "run.sh: unknown probe '$a'" >&2
        usage
    fi
done
ALL=0
if [ "${#SELECTED[@]}" -eq 0 ]; then
    SELECTED=("${PROBES[@]}")
    ALL=1
fi

mkdir -p "$OUT" || exit 2
# The lock's descriptor is closed for every build and run (`9>&-`), so a wineserver a PE run starts never holds it.
[ ! -L "$OUT/.lock" ] || { echo "run.sh: $OUT/.lock is a symlink" >&2; exit 2; }
exec 9> "$OUT/.lock" || exit 2
if ! flock -w 3600 9; then
    echo "run.sh: another run.sh has held $OUT/.lock for an hour" >&2
    exit 2
fi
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

# report <stem> <target> <ok|FAILED> <text>: the summary line for one probe on one target (or its compile facts).
RUNS=0
report() {
    echo "probe $1 ($2): $3$4"
    RUNS=$((RUNS + 1))
    [ "$3" = ok ] || FAILED=$((FAILED + 1))
}

# msgs <error|warning> <log>: the messages of that kind in a build log, one a line, each without its
# `<kind>:<file>:L:C: ` (or `:L: `) prefix. A message starts its line, or follows the compiler's banner on the first
# line; an echoed source line starts with spaces, so it never matches.
msgs() {
    sed -nE "s/^(compile [^ ]+ -> [^ ]+ \[[a-z0-9_]+\] )?$1:<[^>]*>:[0-9]+(:[0-9]+)?: //p" "$2"
}

# incs <file>: the paths the file includes, one a line, resolved as cyrius resolves them (from the root, else from the
# entry's directory, scripts/probes/), each canonical and from the root (realpath -m: `./`, `//`, `..`, an absolute
# path and every symlink resolved), so no spelling or link hides a file.
incs() {
    local p q
    sed -nE 's#^[[:space:]]*include[[:space:]]+"([^"]+)".*#\1#p' "$1" | while IFS= read -r p; do
        q=$p
        case $p in /*) ;; *) [ -e "$p" ] || [ ! -e "$DIR/$p" ] || q=$DIR/$p ;; esac
        realpath -m --relative-to=. -- "$q"
    done
}

# probe_files <stem>: <stem>.cyr and every scripts/probes/ file it includes, directly or through another such file.
probe_files() {
    local f g todo=("$DIR/$1.cyr") seen=" "
    while [ "${#todo[@]}" -gt 0 ]; do
        f=${todo[0]}
        todo=("${todo[@]:1}")
        case $seen in *" $f "*) continue ;; esac
        seen="$seen$f "
        echo "$f"
        [ -f "$f" ] || continue
        for g in $(incs "$f"); do
            case $g in "$DIR"/*) todo+=("$g") ;; esac
        done
    done
}

# ifdefs <stem>: every name its probe files test with `#ifdef` or `#ifndef`, one a line, sorted and unique; the
# compiler's own target names (the target a build is for) are not variants and are left out, by their exact spelling.
ifdefs() {
    local f
    for f in $(probe_files "$1"); do
        [ -f "$f" ] && sed -nE 's/^[[:space:]]*#ifn?def[[:space:]]+([A-Za-z0-9_]+).*/\1/p' "$f"
    done | grep -vxE 'CYRIUS_(TARGET_(LINUX|WIN|MACOS|AGNOS|EFI|CX)|ARCH_(X86|AARCH64))' | sort -u
}

# probe_lint <stem>: the rules every probe's files keep (the header's list), checked before anything is built; prints
# the first problem and returns 1.
probe_lint() {
    local stem=$1 f g bad
    for f in $(probe_files "$stem"); do
        [ -f "$f" ] || { echo "no $f"; return 1; }
        for g in $(incs "$f"); do
            case $g in
                src/* | lib/* | "$DIR"/* | "$OUT"/*) ;;
                *) echo "$f includes $g, outside src/, lib/, $DIR/ and $OUT/"; return 1 ;;
            esac
        done
        bad=$(grep -nE '^[[:space:]]*#(if|elif|ifplat)([^A-Za-z0-9_]|$)' "$f" | head -1)
        if [ -n "$bad" ]; then
            echo "$f:${bad%%:*}: a name tested with #if, #elif or #ifplat (a probe uses #ifdef or #ifndef)"
            return 1
        fi
        bad=$(grep -nE '^[[:space:]]*#ref([^A-Za-z0-9_]|$)' "$f" | head -1)
        if [ -n "$bad" ]; then
            echo "$f:${bad%%:*}: #ref reads a file outside the include rule (a probe takes no #ref)"
            return 1
        fi
        # A #deprecated or #assert anywhere on a line, and the next line when its string starts there; a comment line
        # (`#` and a space) is prose, and a '"' char literal is no string.
        bad=$(awk 'function odd(s,   n) { gsub(/\\\\/, "", s); gsub(/\\"/, "", s); gsub(/'"'"'"'"'"'/, "", s)
                       n = gsub(/"/, "", s); return index(s, "\\") > 0 || n % 2 == 1 }
            /^[[:space:]]*#([[:space:]]|$)/ { next }
            next_too { next_too = 0; if (odd($0)) { print FNR; exit } }
            /#(deprecated|assert)([^A-Za-z0-9_]|$)/ { if (odd($0)) { print FNR; exit }
                                                       if (index($0, "\"") == 0) next_too = 1 }' "$f")
        if [ -n "$bad" ]; then
            echo "$f:$bad: a #deprecated or #assert string with an escape other than" '\\ and \" or running past its' \
                "line (the compiler prints it raw, so it could forge a diagnostic)"
            return 1
        fi
    done
    # Every reference spelling: a per-target one is -aarch64 or -win, not empty; a probe whose reference is its .py
    # takes none (it would replace the Python reference on that target); a run reference needs a .compile.
    for f in "$DIR/$stem".expected?* "$DIR/$stem".?*.expected?*; do
        [ -e "$f" ] || continue
        case $f in
            *.expected-aarch64 | *.expected-win) ;;
            *) echo "$f names no target (a per-target reference ends -aarch64 or -win)"; return 1 ;;
        esac
        [ -s "$f" ] || { echo "$f is empty"; return 1; }
    done
    for f in "$DIR/$stem".expected "$DIR/$stem".expected?* "$DIR/$stem".?*.expected "$DIR/$stem".?*.expected?* \
        "$DIR/$stem".py "$DIR/$stem".compile "$DIR/$stem".twin "$DIR/$stem".features; do
        [ -e "$f" ] || [ -L "$f" ] || continue
        [ ! -L "$f" ] || { echo "$f is a symlink (a probe's file is a file of its own)"; return 1; }
        [ "$(stat -c %h -- "$f")" -eq 1 ] || { echo "$f has another hard link (a probe's file is its own)"; return 1; }
    done
    if [ -f "$DIR/$stem.py" ]; then
        # A .py is the probe's reference on every target: a <stem>.expected would replace it everywhere, and a
        # per-target file (the probe's or a run reference's) on its target.
        for f in "$DIR/$stem".expected "$DIR/$stem".expected-* "$DIR/$stem".?*.expected-*; do
            [ -e "$f" ] || continue
            echo "$f would replace $DIR/$stem.py's reference"
            return 1
        done
    fi
    for f in "$DIR/$stem".?*.expected*; do
        [ -e "$f" ] || continue
        [ -f "$DIR/$stem.compile" ] || { echo "$f is a run reference and there is no $DIR/$stem.compile"; return 1; }
    done
    # A <stem>.wine-before-<V>: a file of its own, <V> a version, every line a fact of the PE reference that it changes.
    local w wref
    for f in "$DIR/$stem".wine-before*; do
        [ -e "$f" ] || [ -L "$f" ] || continue
        [ ! -L "$f" ] || { echo "$f is a symlink (a probe's file is a file of its own)"; return 1; }
        [ "$(stat -c %h -- "$f")" -eq 1 ] || { echo "$f has another hard link (a probe's file is its own)"; return 1; }
        w=${f#"$DIR/$stem".wine-before-}
        [[ "$w" =~ ^[0-9]+(\.[0-9]+)*$ ]] || { echo "$f does not end -<wine version>"; return 1; }
        wref="$DIR/$stem.expected-win"
        [ -f "$wref" ] || wref="$DIR/$stem.expected"
        [ -f "$wref" ] || { echo "$f changes no PE reference ($DIR/$stem.expected-win or .expected)"; return 1; }
        if ! awk 'NR == FNR { n[$1]++; text[$1] = $0; next }
                  $0 ~ /^#/ || NF == 0 { next }
                  { lines++; if (n[$1] != 1 || text[$1] == $0) exit 1 }
                  END { if (lines == 0) exit 1 }' "$wref" "$f"; then
            echo "$f: a line names no fact of $wref, one it has twice, or one it leaves as it is (or it has no line)"
            return 1
        fi
    done
    return 0
}

# features <stem>: sets FEATURES to `--features <list>` from <stem>.features (empty without one); prints why and
# returns 1 when the file is not one line of known `[features]` names (cyrius.cyml's), comma-separated.
FEATURES=()
FULL=0
features() {
    local f=$DIR/$1.features line n=0 list="" known name
    FEATURES=()
    FULL=0
    [ -f "$f" ] || return 0
    while IFS= read -r line || [ -n "$line" ]; do
        case $line in '' | '#'*) continue ;; esac
        n=$((n + 1))
        list=$line
    done < "$f"
    [ "$n" -eq 1 ] || { echo "$f holds $n feature lines; it needs one"; return 1; }
    case $list in
        *[!a-z0-9_,]* | ,* | *, | *,,*) echo "$f: '$list' is not a comma list of feature names"; return 1 ;;
    esac
    known=$(awk '/^\[/ { on = ($0 == "[features]"); next }
                 on && /^[a-z0-9_]+[[:space:]]*=/ { sub(/[[:space:]]*=.*/, ""); print }' cyrius.cyml)
    for name in $(echo "$list" | tr , ' '); do
        echo "$known" | grep -qxF -- "$name" || { echo "$f: '$name' is no [features] name in cyrius.cyml"; return 1; }
    done
    FEATURES=(--features "$list")
    # [lib.full]: the list, as a set, is every [features] name but `default`.
    if [ "$(echo "$list" | tr , '\n' | sort -u)" = "$(echo "$known" | grep -vx default | sort -u)" ]; then
        FULL=1
    fi
}

# warn_count <log>: the build log's warning lines, as run.sh counts them: every line holding `warning`, less one line
# that is wholly the compiler's static-data advisory (after the banner or not) when the probe is a [lib.full] build
# (FULL, set by features) and the log holds exactly one such line.
ADVISORY='^(compile [^ ]+ -> [^ ]+ \[[a-z0-9_]+\] )?'
ADVISORY+='warning: large static data \([0-9]+ bytes\) — consider alloc\(\) for buffers >4KB$'
warn_count() {
    local w
    w=$(grep -c 'warning' "$1")
    if [ "$FULL" -eq 1 ] && [ "$(grep -cE "$ADVISORY" "$1")" -eq 1 ]; then w=$((w - 1)); fi
    echo "$w"
}

# target_build <target> <src> <bin> <log> [-D name...]: builds <src> for <target> (with the probe's FEATURES);
# returns the build's status.
target_build() {
    local t=$1 src=$2 bin=$3 log=$4
    shift 4
    local -a flag=()
    case $t in aarch64) flag=(--aarch64) ;; win) flag=(--win) ;; esac
    rm -f "$bin"
    timeout "$TIMEOUT" cyrius build "${flag[@]}" "${FEATURES[@]}" "$@" "$src" "$bin" > "$log" 2>&1 9>&-
}

# target_run <target> <bin> <out>: runs <bin> on <target> (qemu-aarch64, wine), its stdout with carriage returns
# dropped into <out>; returns its exit status.
target_run() {
    local t=$1 bin=$2 out=$3 rc
    local -a runner=()
    case $t in aarch64) runner=(qemu-aarch64) ;; win) runner=(wine) ;; esac
    timeout "$TIMEOUT" env -i "${RUN_ENV[@]}" "${PROBE_ENV[@]}" "${runner[@]}" "./$bin" > "$out.raw" 2> "$out.err" 9>&-
    rc=$?
    tr -d '\r' < "$out.raw" > "$out"
    return "$rc"
}

# compile_facts <stem>: builds each variant <stem>.compile lists and checks what the build says; one summary line.
compile_facts() {
    local stem=$1 n=0 bad=0 line kind defs rest want text log w wl hit d built first="" why base bin key t ref f
    local declared="" ndecl=0 orphan refs pair pk pw ptext rk rt rlog idre
    local -a ds dflags
    base=$OUT/$stem-compile-base
    if ! target_build elf "$DIR/$stem.cyr" "$base" "$base.build"; then
        report "$stem" compile FAILED ": the plain build failed ($base.build)"
        return
    fi
    sed "s#$base##g" "$base.build" > "$base.norm"
    : > "$OUT/$stem-compile-facts"
    : > "$OUT/$stem-compile-runw"
    while IFS= read -r line || [ -n "$line" ]; do
        case $line in '' | '#'*) continue ;; esac
        read -r kind defs rest <<< "$line"
        if [ "$kind" = facts ]; then
            ndecl=$((ndecl + 1))
            declared=$defs
            case $declared in
                '' | *[!0-9]*) bad=$((bad + 1)); [ -n "$first" ] || first="'$line': 'facts' wants a count" ;;
            esac
            [ -z "$rest" ] || { bad=$((bad + 1)); [ -n "$first" ] || first="'$line' is not 'facts <N>'"; }
            continue
        fi
        n=$((n + 1))
        bin=$OUT/$stem-compile-$n
        log=$bin.build
        why=""
        dflags=()
        case $defs in ,* | *, | *,,*) why="an empty -D name in '$defs'" ;; esac
        IFS=, read -r -a ds <<< "$defs"
        [ "${#ds[@]}" -gt 0 ] || [ -n "$why" ] || why="no -D name"
        for d in "${ds[@]}"; do
            case $d in '' | *[!A-Za-z0-9_]*) [ -n "$why" ] || why="a bad -D name '$d'" ;; esac
            ifdefs "$stem" | grep -qxF -- "$d" || [ -n "$why" ] || why="no '#ifdef $d' in $stem's probe files"
            dflags+=(-D "$d")
        done
        key=$(printf '%s\n' "${ds[@]}" | sort -u | tr '\n' ,)
        printf '%s %s %s %s\n' "$kind" "${#ds[@]}" "$key" "$rest" >> "$OUT/$stem-compile-facts"
        want=""
        text=$rest
        case $kind in
            refuse) [ -n "$text" ] || [ -n "$why" ] || why="refuse needs the text the refusal prints" ;;
            warn)
                read -r want text <<< "$rest"
                case $want in '' | *[!0-9]*) [ -n "$why" ] || why="warn needs a count" ;; esac
                [ -n "$text" ] || [ -n "$why" ] || why="warn needs the warning's text"
                ;;
            clean) [ -z "$rest" ] || [ -n "$why" ] || why="clean takes no text" ;;
            run)
                case $rest in
                    *' '* | */*) [ -n "$why" ] || why="run needs one reference named $stem.<x>.expected, not '$rest'" ;;
                    "$stem".?*.expected) [ -s "$DIR/$rest" ] || [ -n "$why" ] || why="no $DIR/$rest, or it is empty" ;;
                    *) [ -n "$why" ] || why="run needs a reference named $stem.<x>.expected, not '$rest'" ;;
                esac
                ;;
            *) [ -n "$why" ] || why="unknown kind '$kind'" ;;
        esac
        if [ -z "$why" ] && [ "$kind" != run ]; then
            if target_build elf "$DIR/$stem.cyr" "$bin" "$log" "${dflags[@]}"; then built=1; else built=0; fi
            w=$(warn_count "$log")
            wl=$(msgs warning "$log" | wc -l)
            case $kind in
                refuse)
                    if [ "$built" -eq 1 ]; then
                        why="$defs compiled; it must be refused"
                    elif ! msgs error "$log" | grep -qF -- "$text"; then
                        why="$defs was refused without an error message containing '$text' ($log)"
                    fi
                    ;;
                warn)
                    hit=$(msgs warning "$log" | grep -cF -- "$text")
                    if [ "$built" -eq 0 ]; then
                        why="$defs did not build ($log)"
                    elif [ "$w" -ne "$want" ] || [ "$wl" -ne "$want" ] || [ "$hit" -ne "$want" ]; then
                        why="$defs printed $w warning lines ($wl messages, $hit with '$text'); want $want ($log)"
                    fi
                    ;;
                clean)
                    if [ "$built" -eq 0 ]; then
                        why="$defs did not build ($log)"
                    elif [ "$w" -ne 0 ]; then
                        why="$defs printed $w warning lines ($log)"
                    fi
                    ;;
            esac
            if [ -z "$why" ] && [ "$kind" != refuse ] && cmp -s "$bin" "$base" &&
                sed "s#$bin##g" "$log" | cmp -s - "$base.norm"; then
                why="-D $defs changed nothing: its binary and build log are the plain build's"
            fi
        elif [ -z "$why" ]; then
            for t in "${TARGETS[@]}"; do
                case $t in aarch64) tool=qemu-aarch64 ;; win) tool=wine ;; *) tool=cyrius ;; esac
                if ! command -v "$tool" > /dev/null 2>&1; then
                    why="$tool is not installed"
                    break
                fi
                ref=$DIR/$rest
                [ -f "$DIR/$rest-$t" ] && ref=$DIR/$rest-$t
                if [ ! -s "$ref" ]; then
                    why="$ref is empty"
                    break
                fi
                for d in "${ds[@]}"; do
                    if [[ $d =~ ^([A-Z][A-Z0-9]*)_([0-9]+)_([0-9]+)$ ]]; then
                        idre="^${BASH_REMATCH[1]}-${BASH_REMATCH[2]}\.${BASH_REMATCH[3]} "
                        grep -qE "$idre" "$ref" || { why="$ref has no line for $d (${idre#^})"; break 2; }
                    fi
                done
                f=$bin-$t
                [ "$t" = win ] && f=$f.exe
                if ! target_build "$t" "$DIR/$stem.cyr" "$f" "$f.build" "${dflags[@]}"; then
                    why="$defs did not build for $t ($f.build)"
                    break
                fi
                if [ "$t" = elf ] && cmp -s "$f" "$base" && sed "s#$f##g" "$f.build" | cmp -s - "$base.norm"; then
                    why="-D $defs changed nothing: its binary and build log are the plain build's"
                    break
                fi
                # Its build log on this target, checked against its pair's warnings once every fact is read.
                printf '%s %s %s\n' "$key" "$t" "$f.build" >> "$OUT/$stem-compile-runw"
                target_run "$t" "$f" "$f.out"
                rc=$?
                if [ "$rc" -ne 0 ]; then
                    why="$defs exited $rc on $t ($f.out)"
                    break
                elif ! cmp -s "$f.out" "$ref"; then
                    why="$defs printed something else than $ref on $t ($f.out)"
                    break
                fi
            done
        fi
        if [ -n "$why" ]; then
            bad=$((bad + 1))
            [ -n "$first" ] || first="fact $n: $why"
        fi
    done < "$DIR/$stem.compile"
    # The cross-checks: the declared count, each name pinned by itself, each run paired, no orphan name or reference.
    why=""
    if [ "$ndecl" -ne 1 ]; then
        why="$DIR/$stem.compile has $ndecl 'facts <N>' lines; it needs one"
    elif [ "$declared" != "$n" ]; then
        why="$DIR/$stem.compile declares $declared facts and lists $n"
    fi
    while read -r kind cnt key rest; do
        if [ "$kind" = run ] || [ "$cnt" -gt 1 ]; then
            for d in $(echo "$key" | tr , ' '); do
                grep -qE "^(refuse|warn|clean) 1 $d, " "$OUT/$stem-compile-facts" ||
                    [ -n "$why" ] || why="-D $d has no refuse, warn or clean fact of its own"
            done
        fi
        if [ "$kind" = run ]; then
            pair=$(grep -E "^(warn|clean) $cnt $key " "$OUT/$stem-compile-facts" | head -1)
            if [ -z "$pair" ]; then
                [ -n "$why" ] || why="run ${key%,} has no warn or clean fact on the same names"
            else
                read -r pk _ _ pw ptext <<< "$pair"
                [ "$pk" = clean ] && { pw=0; ptext=""; }
                while read -r rk rt rlog; do
                    [ "$rk" = "$key" ] || continue
                    w=$(warn_count "$rlog")
                    wl=$(msgs warning "$rlog" | wc -l)
                    hit=0
                    [ -z "$ptext" ] || hit=$(msgs warning "$rlog" | grep -cF -- "$ptext")
                    if [ -z "$why" ] && { [ "$w" -ne "$pw" ] || [ "$wl" -ne "$pw" ] || [ "$hit" -ne "$pw" ]; }; then
                        why="run ${key%,} printed $w warning lines on $rt ($wl messages, $hit with its $pk fact's"
                        why="$why text); the fact wants $pw ($rlog)"
                    fi
                done < "$OUT/$stem-compile-runw"
            fi
        fi
    done < "$OUT/$stem-compile-facts"
    orphan=$(ifdefs "$stem" | while read -r d; do
        grep -qE "^[a-z]+ [0-9]+ ([A-Za-z0-9_]+,)*$d," "$OUT/$stem-compile-facts" || printf '%s ' "$d"
    done)
    [ -z "$orphan" ] || [ -n "$why" ] || why="tested with #ifdef or #ifndef and named by no fact: $orphan"
    refs=$(awk '$1 == "run" { print $4 }' "$OUT/$stem-compile-facts")
    for f in "$DIR/$stem".*.expected "$DIR/$stem".*.expected-*; do
        [ -f "$f" ] || continue
        [ -s "$f" ] || [ -n "$why" ] || why="$f is empty"
        f=${f#"$DIR"/}
        case " $(echo $refs) " in *" ${f%-elf} "* | *" ${f%-aarch64} "* | *" ${f%-win} "*) ;; *)
            [ -n "$why" ] || why="$DIR/$f is no run fact's reference" ;; esac
    done
    if [ -n "$why" ]; then
        bad=$((bad + 1))
        [ -n "$first" ] || first="$why"
    fi
    if [ "$n" -eq 0 ]; then
        report "$stem" compile FAILED ": $DIR/$stem.compile lists no fact"
    elif [ "$bad" -eq 0 ]; then
        report "$stem" compile ok ", $n facts as listed in $DIR/$stem.compile (run facts on ${TARGETS[*]})"
    else
        report "$stem" compile FAILED ": $bad problems in $n facts; first, $first"
    fi
}

# twins <stem>: writes the generated inputs <stem>.twin lists (the caller removed every .cyr under build/probes/); every
# build/probes/ include of the probe must be one of them, and each must be included, compared as canonical paths.
# Prints why on failure and returns 1.
twins() {
    local stem=$1 line in out rest n=0 inc outs=" " incl=" " f
    for f in $(probe_files "$stem"); do
        [ -f "$f" ] && for inc in $(incs "$f"); do incl="$incl$inc "; done
    done
    while IFS= read -r line || [ -n "$line" ]; do
        case $line in '' | '#'*) continue ;; esac
        read -r in out rest <<< "$line"
        n=$((n + 1))
        if [ -z "$out" ] || [ -n "$rest" ]; then
            echo "line $n of $DIR/$stem.twin is not '<in> <out>'"
            return 1
        fi
        out=$(realpath -m --relative-to=. -- "$out")
        case $out in "$OUT"/*.cyr) ;; *) echo "$out is not a .cyr under $OUT/"; return 1 ;; esac
        [ -f "$in" ] || { echo "no $in"; return 1; }
        in=$(realpath -m --relative-to=. -- "$in")
        case " $(probe_files "$stem" | tr '\n' ' ') " in
            *" $in "*) ;;
            *) echo "$in is no file of the probe's (it must include its twin's source too)"; return 1 ;;
        esac
        case $incl in *" $out "*) ;; *) echo "$out is written and never included"; return 1 ;; esac
        if ! timeout "$TIMEOUT" python3 -I -B scripts/gen_f64.py . --file "$in" "$out" > "$OUT/$stem-twin-$n.log" 2>&1 \
            9>&-; then
            echo "gen_f64.py --file $in failed ($OUT/$stem-twin-$n.log)"
            return 1
        fi
        [ -s "$out" ] || { echo "gen_f64.py wrote no $out"; return 1; }
        outs="$outs$out "
    done < "$DIR/$stem.twin"
    [ "$n" -gt 0 ] || { echo "$DIR/$stem.twin lists no pair"; return 1; }
    for inc in $incl; do
        case $inc in "$OUT"/*) case $outs in *" $inc "*) ;; *) echo "the probe includes $inc, which" \
            "$DIR/$stem.twin does not write"; return 1 ;; esac ;; esac
    done
    return 0
}

if [ "$TWINS_ONLY" -eq 1 ]; then
    find "$OUT" -name '*.cyr' \( -type f -o -type l \) -delete
    n=0
    for stem in "${SELECTED[@]}"; do
        [ -f "$DIR/$stem.twin" ] || continue
        n=$((n + 1))
        if why=$(twins "$stem"); then
            echo "probe $stem (twins): ok"
        else
            echo "probe $stem (twins): FAILED: $why"
            FAILED=$((FAILED + 1))
        fi
    done
    if [ "$FAILED" -gt 0 ]; then
        echo "probes: twins FAILED ($FAILED of $n probes)"
        exit 1
    fi
    echo "probes: twins written ($n probes have a .twin)"
    exit 0
fi

# A run of every probe (no probe named, as scripts/gates.sh runs it) also fails on a file of a probe not in PROBES:
# a <s>.expected*, .py, .compile or .twin whose stem is no listed probe's, or a .cyr no listed probe is or includes.
if [ "$ALL" -eq 1 ]; then
    incl=" "
    for p in "${PROBES[@]}"; do for f in $(probe_files "$p"); do incl="$incl$f "; done; done
    for f in "$DIR"/*.expected* "$DIR"/*.py "$DIR"/*.compile "$DIR"/*.twin "$DIR"/*.features "$DIR"/*.cyr; do
        [ -e "$f" ] || continue
        s=${f#"$DIR"/}
        s=${s%%.*}
        case " ${PROBES[*]} " in *" $s "*) continue ;; esac
        case $f in *.cyr) case $incl in *" $f "*) continue ;; esac ;; esac
        report "$s" files FAILED ": $f belongs to no probe in PROBES (a probe joins by adding its stem)"
    done
fi

for stem in "${SELECTED[@]}"; do
    src=$DIR/$stem.cyr
    genref=""
    if [ ! -f "$src" ]; then
        for t in "${TARGETS[@]}"; do report "$stem" "$t" FAILED ": no $src"; done
        continue
    fi
    find "$OUT" -name '*.cyr' \( -type f -o -type l \) -delete
    if ! why=$(probe_lint "$stem") || ! why=$(features "$stem"); then
        [ -f "$DIR/$stem.compile" ] && report "$stem" compile FAILED ": $why"
        for t in "${TARGETS[@]}"; do report "$stem" "$t" FAILED ": $why"; done
        continue
    fi
    features "$stem"
    if [ -f "$DIR/$stem.twin" ]; then
        if ! why=$(twins "$stem"); then
            [ -f "$DIR/$stem.compile" ] && report "$stem" compile FAILED ": its twin: $why"
            for t in "${TARGETS[@]}"; do report "$stem" "$t" FAILED ": its twin: $why"; done
            continue
        fi
    else
        gen=""
        for f in $(probe_files "$stem"); do
            [ -f "$f" ] && for inc in $(incs "$f"); do case $inc in "$OUT"/*) gen="$gen $inc" ;; esac; done
        done
        if [ -n "$gen" ]; then
            for t in "${TARGETS[@]}"; do report "$stem" "$t" FAILED ": it includes$gen and has no $stem.twin"; done
            continue
        fi
    fi
    if [ -f "$DIR/$stem.compile" ]; then
        compile_facts "$stem"
    elif [ -n "$(ifdefs "$stem")" ]; then
        why="its probe files test a name with #ifdef or #ifndef and there is no $DIR/$stem.compile"
        report "$stem" compile FAILED ": $why"
    fi
    if [ ! -f "$DIR/$stem.expected" ] && [ -f "$DIR/$stem.py" ]; then
        genref=$OUT/$stem.ref
        if ! timeout "$TIMEOUT" python3 -I -B "$DIR/$stem.py" > "$genref" 2> "$OUT/$stem-ref.err" 9>&-; then
            for t in "${TARGETS[@]}"; do report "$stem" "$t" FAILED ": its reference $DIR/$stem.py failed"; done
            head -3 "$OUT/$stem-ref.err"
            continue
        fi
    fi
    for t in "${TARGETS[@]}"; do
        case $t in
            elf) bin=$OUT/$stem tool=cyrius ;;
            aarch64) bin=$OUT/$stem-aarch64 tool=qemu-aarch64 ;;
            win) bin=$OUT/$stem.exe tool=wine ;;
        esac
        ref=""
        for r in "$DIR/$stem.expected-$t" "$DIR/$stem.expected" "$genref"; do
            if [ -n "$r" ] && [ -f "$r" ]; then
                ref=$r
                break
            fi
        done
        if [ -z "$ref" ] || [ ! -s "$ref" ]; then
            report "$stem" "$t" FAILED ": no reference, or it is empty ($DIR/$stem.expected or $DIR/$stem.py)"
            continue
        fi
        oldwine=""
        if [ "$t" = win ]; then
            if ! oldwine=$(wine_ref "$stem" "$ref" "$OUT/$stem-win.ref"); then
                report "$stem" "$t" FAILED ": $oldwine"
                continue
            fi
            if [ -n "$oldwine" ]; then
                ref=$OUT/$stem-win.ref
                oldwine=" (wine $WINE_VERSION:$oldwine applied)"
            fi
        fi
        if ! command -v "$tool" > /dev/null 2>&1; then
            report "$stem" "$t" FAILED ": $tool is not installed"
            continue
        fi
        log=$OUT/$stem-$t.build
        if ! target_build "$t" "$src" "$bin" "$log"; then
            report "$stem" "$t" FAILED ": the build failed ($log)"
            grep -v 'note' "$log" | head -3
            continue
        fi
        w=$(warn_count "$log")
        if [ "$w" -ne 0 ]; then
            report "$stem" "$t" FAILED ": the build printed $w warning lines ($log)"
            grep 'warning' "$log" | head -3
            continue
        fi
        got=$OUT/$stem-$t.out
        target_run "$t" "$bin" "$got"
        rc=$?
        nref=$(wc -l < "$ref")
        ngot=$(wc -l < "$got")
        where=$(first_diff "$got" "$ref")
        if [ "$rc" -eq 0 ] && [ -z "$where" ] && cmp -s "$got" "$ref"; then
            adv=""
            [ "$FULL" -eq 0 ] || adv=$(grep -oE 'large static data \([0-9]+ bytes\)' "$log" | grep -oE '[0-9]+')
            [ -z "$adv" ] || adv=" ([lib.full]: the static-data advisory, $adv bytes)"
            report "$stem" "$t" ok ", $ngot lines identical to $ref$adv$oldwine"
        elif [ -z "$where" ] && [ "$rc" -eq 0 ]; then
            report "$stem" "$t" FAILED ": every line matches $ref but the bytes differ (the final newline?)"
        else
            [ -n "$where" ] || where="every line matches $ref"
            report "$stem" "$t" FAILED ": exit $rc, $ngot of $nref lines; $where"
        fi
    done
done

if [ "$FAILED" -gt 0 ]; then
    echo "probes: FAILED ($FAILED of $RUNS checks)"
    exit 1
fi
echo "probes: all ok (${#SELECTED[@]} probes on ${#TARGETS[@]} targets, $RUNS checks)"
exit 0
