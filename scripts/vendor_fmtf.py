"""Vendors selah's shortest-digit float printer as bhava's src/fmtf.cyr (D6, D10; ADR 011, ADR 014 Text 4).

The source is selah 1.0.2's src/fmtf.cyr (tag `1.0.2`, from a sibling checkout at ../selah), byte for byte the file
selah 1.0.1 tagged, which sharira vendors (`sharira/scripts/vendor_fmtf.py`): impetus's Burger & Dybvig printer
generalised over the format as pravash's is, so it prints binary32 in its own shortest digits too, in Rust's Display
and Debug forms and serde_json 1.0.154's (zmij) form. bhava reads 1.0.2 because CI already fetches that tag for
json_ref.py's and rfc3339_ref.py's cross-checks (.github/workflows/ci.yml). The copy is mechanical: selah's header is
replaced by bhava's and `_sl_` / `_SL_` become `_bhv_ff_` / `_BHV_FF_`, an internal prefix that gen_f64.py refuses in a
tier module, as it refuses crmath's `_bhv_km_` (a module prints a float through src/text.cyr's `_bhv_` / `_bhv64_`
pairs). Nothing else changes. Usage, from the repo root:

    python3 -I -B scripts/vendor_fmtf.py .            # write src/fmtf.cyr from ../selah's tag 1.0.2
    python3 -I -B scripts/vendor_fmtf.py . --check    # exit 1 when src/fmtf.cyr differs from what the tag gives

Without ../selah, `--check` reports "unverified" and exits 0 (CI checks selah out). Stdlib only.
"""
import os
import re
import subprocess
import sys

ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith("-") else ".")
CHECK = "--check" in sys.argv
SELAH = os.path.join(os.path.dirname(ROOT), "selah")
TAG = "1.0.2"
TARGET = os.path.join(ROOT, "src", "fmtf.cyr")

HEADER = """\
# fmtf.cyr — float text as Rust prints it: the shortest round-trip digits, in Rust's Display and Debug forms and
# serde_json's, for binary32 and binary64 (D6, D10; ADR 011, ADR 014 Text 4). Shared by both precision tiers.
#
# VENDORED mechanically from selah {tag}'s src/fmtf.cyr (tag {tag}, {commit}; byte for byte selah 1.0.1's, which
# sharira vendors) by scripts/vendor_fmtf.py; regenerate it there, never edit it here. The only changes from selah's:
# this header, and `_sl_` / `_SL_` read as `_bhv_ff_` / `_BHV_FF_`. A tier module never calls these names (gen_f64.py
# refuses them there): it prints through src/text.cyr's `_bhv_` / `_bhv64_` pairs.
# selah's file is impetus's printer (its ADR 0010: Burger & Dybvig's free-format algorithm, "Printing Floating-Point
# Numbers Quickly and Accurately", 1996, on a small exact bignum), generalised over the format as pravash's is.
# UPSTREAM(L34): cyrius:docs/development/issues/2026-11-13-derive-debug-and-shortest-float-digits.md
#   replace with the stdlib's printer once it ships; parity: every text and JSON row unchanged.
#
# Forms (each appends to a str_builder, which it grows when it is full: src/text.cyr hands it a scratch builder whose
# capacity the longest text fits), as selah documents them:
# - `_bhv_ff_fmt_f32_display`, `_bhv_ff_fmt_f64_display`: Rust's `{{}}` — always positional, no ".0", `NaN`, `inf`,
#   `-inf`.
# - `_bhv_ff_fmt_f32_json`, `_bhv_ff_fmt_f64_json`: serde_json — positional while the decimal exponent is in −5..=15
#   (f64) or −6..=12 (f32), with ".0" on an integer; otherwise `d.ddde±x`; `null` for NaN and ±∞.
# - `_bhv_ff_fmt_f32_debug`: Rust's `{{:?}}` for an f32.
# tests/golden/text.tsv checks the Display forms on every target against scripts/oracle/text_ref.py (M1a); the JSON
# forms are checked at M1b.
"""


def main():
    if not os.path.isdir(os.path.join(SELAH, ".git")):
        if CHECK:
            print("vendor_fmtf: unverified (../selah is not checked out)")
            return 0
        print("vendor_fmtf: ../selah not found", file=sys.stderr)
        return 1
    try:
        src = subprocess.run(["git", "-C", SELAH, "show", f"refs/tags/{TAG}:src/fmtf.cyr"], capture_output=True,
                             text=True, check=True).stdout
        commit = subprocess.run(["git", "-C", SELAH, "rev-parse", "--short", f"refs/tags/{TAG}^{{commit}}"],
                                capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError) as e:
        print(f"vendor_fmtf: can't read selah's tag {TAG}: {e}", file=sys.stderr)
        return 1
    # selah's header is every leading comment line.
    lines = src.split("\n")
    k = 0
    while k < len(lines) and lines[k].startswith("#"):
        k += 1
    body = "\n".join(lines[k:])
    body = re.sub(r"\b_sl_", "_bhv_ff_", body)
    body = re.sub(r"\b_SL_", "_BHV_FF_", body)
    text = HEADER.format(tag=TAG, commit=commit) + body
    if CHECK:
        try:
            with open(TARGET, encoding="utf-8", newline="") as f:
                current = f.read()
        except FileNotFoundError:
            current = None
        if current != text:
            print("vendor_fmtf: src/fmtf.cyr stale (regenerate: python3 -I -B scripts/vendor_fmtf.py .)")
            return 1
        print(f"vendor_fmtf: ok (selah {TAG}, {commit})")
        return 0
    with open(TARGET, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    print(f"wrote src/fmtf.cyr: {text.count(chr(10))} lines from selah {TAG} ({commit})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
