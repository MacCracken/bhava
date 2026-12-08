#!/usr/bin/env python3
"""Rust 1.100's Unicode tables, built from the committed UCD extracts (ADR 014, Text 1–3; port plan §5 step 5; D10).

    python3 -I -B scripts/oracle/gen_ucd.py [--check] [<root>]      # the default: verify the extracts, build the
                                                                    # tables, assert ADR 014's facts, cross-check
    python3 -I -B scripts/oracle/gen_ucd.py --stats [<root>]        # the sizes M1b's encoding decision needs
    python3 -I -B scripts/oracle/gen_ucd.py --dump <path> [<root>]  # the tables as canonical text, one entry a line
    python3 -I -B scripts/oracle/gen_ucd.py --self-test             # parsers, merger, assertions, tampered copies

`--dump` writes only outside src/, lib/, rust-old/ and scripts/ (of the root and of this tree), into a directory that
exists, and over no file but an earlier dump (its first line starts `# gen_ucd --dump:`): dump_refused.

`<root>` is the repo root (`.` from the repo; by default the tree this file is in). The extracts are its
scripts/oracle/ucd/, whose README.md gives their provenance. `--check`, `--stats` and `--dump` run the self-test first.
The self-test's checks of this tree's own extracts (the tables, the assertions on mutated tables, the tampered copies)
need them to read clean; when they do not, those checks do not run, `--self-test` fails and lists every difference
(stderr), and the other modes still print their whole report, each difference and their summary line, with one
difference more: `self-test: this tree's scripts/oracle/ucd/ does not read clean (N differences…)`.
Exit codes:
- 0: no difference (`--check`), the sizes printed (`--stats`), the dump written (`--dump`), the self-test passed;
- 1: any difference (an extract or README.md refused, an assertion false), a failed or incomplete self-test, or a spec
  fact that cannot be read (spec_facts.py's own refusals, a missing record or BHAVA_SPEC=check without rust-old/,
  included);
- 2: a usage error (a root that is not a directory; a `--dump` path dump_refused refuses, or one that cannot be
  written), or a host where rustsrc.py does not import, whatever the failure (it loads MPFR through mpfr_ref.py;
  spec_facts.py refuses a BHAVA_SPEC other than unset or `check` as it is imported).
`--stats` and `--dump` print the differences and exit 1, writing nothing, when there is any. The last line on stdout is
the summary: `gen_ucd --check: Unicode V (rust-version R); 9 extracts; L lowercase entries, N ranges; D differences`
(`--stats` and `--dump` print the same line, under their own name, when there is a difference), else
`gen_ucd --stats: Unicode V (rust-version R); N ranges in 5 tables, B B as i64 pairs; L lowercase entries, K delta
runs`, `gen_ucd --dump: wrote <path>: …` and `gen_ucd: self-test passes (N checks)`. The tables, the dump and the
reports are the same on every run and host (no clock, no hash order, no host Unicode data: every pattern is ASCII-only,
and SpecialCasing's fields are split on spaces alone); only the paths a line names (a root given, `--dump`'s path,
rust-old/ under BHAVA_SPEC=check) are the run's own.

**What it models.** 2.1.0's text goes through Rust 1.100's Unicode tables (ADR 014, Context). Their rules, read as
text at the rust-lang/rust tag 1.100.0 (library/, M0 part 2c), never compiled or run (ADR 008):
- `char::to_lowercase` (core/src/char/methods.rs:1425–1427) is `conversions::to_lower`
  (core/src/unicode/unicode_data.rs:1061–1079): below U+00C0, ASCII's lowercase; U+00C0..=U+00DE but U+00D7, plus
  0x20; the rest of Latin-1, itself; above, the generated LOWERCASE_LUT (:1195), at most three code points (`[char;
  3]`, padded with '\\0'). Its table generator (src/tools/unicode-table-generator/src/main.rs at the same tag, read
  as text) builds the map so: UnicodeData.txt's field 13 (Simple_Lowercase_Mapping) where it is not the code point
  itself (:175–179); then each SpecialCasing.txt row with no condition (:211–215 skip the others) whose lowercase is
  not the code point itself replaces it (`to_mapping`, :120–131, called at :217–220), so a row that maps a code point
  to itself leaves field 13 standing; last, ASCII is dropped (:302), the fast path answering for it. Here that map is
  `lower` (build_lower), by the same rule, but holding ASCII and Latin-1 too, so the fast paths are checked against
  it ((5) below), not assumed. ADR 014 (Text 2) records the rule after shabdakosh (src/error.cyr:261–262) as
  SpecialCasing's unconditional row where there is one, else field 13; the two readings differ only on an
  unconditional row that is the code point itself where field 13 maps it elsewhere, which assertion (3) names and
  refuses (18.0.0 has none). The to_lower count of Rust's header agrees (reported below).
- `str::to_lowercase` (alloc/src/str.rs:441–473) maps each char so, except Σ U+03A3, which becomes σ, or ς at a
  word's end: `map_uppercase_sigma` (:215–228), Final_Sigma, hard-coded because it is "the only conditional
  (contextual) but language-independent mapping in `SpecialCasing.txt`" (:450–453). Its context skips Case_Ignorable
  code points and then asks Cased (:216–219), so a code point in both (reported below) never counts as cased, and
  text.cyr tests Case_Ignorable first. This file builds the tables the rule reads; text_ref.py models the rule.
- `is_whitespace` (methods.rs:1088–1094) is White_Space; `is_alphabetic` (:798–804) Alphabetic; `is_numeric`
  (:1024–1030) general category N (Nd, Nl or No); `is_alphanumeric` (:1054–1060) Alphabetic or N; `is_cased`
  (:829–835, unstable) Lowercase or Uppercase or Lt, which is DerivedCoreProperties' Cased (D135, (6) below);
  `is_case_ignorable` (:1300–1306, unstable) Case_Ignorable. Each has a fast path that answers without its table:
  below U+00AA for the Alphabetic, alphanumeric and Cased ones, below U+00B2 for N, below U+0085 for White_Space, and
  ASCII for Case_Ignorable. (4) and (5) hold the tables to those answers.

**The version.** The spec's MSRV is rustsrc's spec fact `cargo_toml()` (package.rust-version, rust-old/Cargo.toml:5,
"1.100"), read from the record (scripts/oracle/spec_facts.txt) by default and from rust-old/ under BHAVA_SPEC=check
(D17); this file never opens rust-old/ itself. RUST_UNICODE maps it to the Unicode version of that Rust's char
methods, with its provenance; an MSRV it does not name is refused, and so is a version that is not the extracts'
(UNICODE). Moving past 18.0.0 is a change in behavior with its own ADR (ADR 014, Consequences).

**The extracts** (EXTRACTS: SECTIONS, SPECIAL, SIMPLE; their provenance is scripts/oracle/ucd/README.md). Every file
must be UTF-8 with no byte-order mark, no CR and a final LF, and its sha256 must be the one recorded here, so any
byte changed is refused. Beyond the digest, each is read for what it says and refused on any other shape, each
reason a difference of its own (jantu's rustsrc.py:527–537 refuses its Grapheme_Extend extract on its counts alone):
- a section extract (SECTIONS: White_Space, Alphabetic, Cased, Case_Ignorable, Nd, Nl, No): lines 1–8 its source's
  header (its name and version, a date, the copyright and terms-of-use lines), then `#`; lines 10–11, joined, exactly
  "bhava's extract (scripts/oracle/ucd/README.md): the <section> section of the file above, lines A–B, unchanged.
  Source: https://www.unicode.org/Public/18.0.0/ucd/<source>"; line 12 the source's sha256 (SOURCES); then `#`. Then
  the section, exactly B − A + 1 lines: its recorded opening line, comments, blank lines and data lines, and last its
  `# Total code points: N`. A data line is `XXXX[..YYYY] ; <property> # <gc> [n] <name>` (4–6 uppercase hex
  digits; the `[n]` count present exactly on a range, and equal to its size); the data lines ascend without overlap;
  N equals their sum and the recorded count, and the data lines are the recorded number (jantu's "ranges");
- SpecialCasing-18.0.0.txt (SPECIAL): the source byte for byte, so its sha256 is the source's; its line and byte
  counts; every data row `<code>; <lower>; <title>; <upper>; (<condition_list>;)? # <comment>` with one code point,
  and each condition a casing context this file knows (CONTEXTS, `Not_` allowed) or a language ID; 120 rows, 104
  unconditional and 16 conditional, and one unconditional row a code point at most;
- UnicodeDataLower-18.0.0.txt (SIMPLE): its 14-line header (the copyright lines, the filter sentence with the row
  count, the source URL and sha256), then rows of 15 `;`-separated fields, field 0 and field 13 each one code point,
  field 0 strictly ascending; the count the header states and the recorded one;
- README.md (README): a regular file, UTF-8 with no byte-order mark, no CR and a final LF, the one record of
  SpecialCasing-18.0.0.txt's provenance. Its two tables are held to this file's record (readme_rows, SOURCES): the
  extracts table's header names the source URL, and it has one row an extract, whose source, lines and counts cells are
  exactly the recorded ones (the fifth cell, which tools read the file, is free text); the sources table has one row
  a source, its sha256 the recorded one; no other row names a file;
- the directory holds README.md and the extracts, nothing else.

**The tables** (`load()`), each a list of sorted, merged, inclusive (lo, hi) ranges: White_Space, Alphabetic, N
(Nd ∪ Nl ∪ No), Nd, Nl, No, Cased and Case_Ignorable (PROPS); TABLES, the five src/ucd.cyr carries (ADR 014, Text 2:
White_Space, Alphabetic, N, Cased, Case_Ignorable), are the ranges the summary counts. And `lower`, above.

**The assertions**, each a difference when false (ADR 014, Text 2–3; the Rust lines above):
1. U+0130 → 0069 0307 is the only unconditional lowercase longer than one code point, and the table's only one; none
   is longer than Rust's three.
2. Final_Sigma is the only condition without a language ID, on U+03A3 → U+03C2 alone; the language IDs are lt, tr
   and az, and the table takes none of their rows (U+0049, U+004A, U+00CC, U+0130, U+0307 checked by value).
3. Every other unconditional row's lowercase is the simple mapping where field 13 has one, else the code point; in
   particular, none is the code point itself where field 13 maps it elsewhere, the one case where reading "the
   unconditional row where there is one" would differ from Rust's generator, which keeps field 13 there (main.rs:218).
4. ASCII (text.cyr's fast path): the lowercase changes only A–Z, by +0x20; Alphabetic ∪ N is 0–9, A–Z, a–z;
   White_Space is 0x09–0x0D and 0x20; Cased is A–Z, a–z; Case_Ignorable is 0x27, 0x2E, 0x3A, 0x5E, 0x60.
5. Rust 1.100's fast paths agree with the tables: below U+00AA, Alphabetic and Cased are A–Z, a–z, and
   Alphabetic ∪ N adds 0–9; below U+00B2, N is 0–9; below U+0085, White_Space is ASCII's; below U+00C0, the
   lowercase changes only A–Z; U+00C0..=U+00DE but U+00D7 lowercase to +0x20, and the rest of U+00C0..=U+00FF to
   themselves.
6. The Cased extract states its derivation, Lowercase or Uppercase or Titlecase_Letter (CASED_DERIVATION, D135):
   Rust 1.100's is_cased is `Lowercase || Uppercase || Lt`.
7. No table holds a surrogate (U+D800..U+DFFF) or a value past U+10FFFF, and no lowercase maps to one or to U+0000
   (Rust's padding).
8. Σ U+03A3 lowercases to σ U+03C3 by its simple mapping; ς U+03C2 is Final_Sigma's target, a Cased, Alphabetic code
   point that is not Case_Ignorable, lowercases to itself, and is no simple mapping's target (the extracts carry no
   general category for it, so "Ll" itself is not checked).

**Reported, never gating** (ADR 008: Rust's recorded output never gates; ADR 014, Consequences): how many code points
are both Cased and Case_Ignorable; Rust 1.100's own table header (unicode_data.rs:2–15, read as text: RUST_HEADER)
against the tables less ASCII; selah's src/ai_data.cyr (rustc 1.100.0's `char::is_alphanumeric`, 858 ranges as two
`u32` arrays) against Alphabetic ∪ N; bijli's src/touchstone_data.cyr (rustc 1.100.0's 25 `char::is_whitespace` code
points as an `i64` array) against White_Space. A sibling is read at ROOT.parent/<name> (ROOT: this file's tree), at
its pinned tag (SIBLING_TAGS: selah 1.0.2, bijli 2.0.1, through `git show refs/tags/<tag>:<file>`, as vendor_crmath.py
and rfc3339_ref.py read theirs, so a branch or an uncommitted edit there decides nothing), and the file must be the one
checked (SIBLING_SHA256: a tag can move). git runs with no inherited GIT_* variable and no system or global
configuration (git_env). A sibling that is not checked out, is no git checkout, lacks the tag, holds another file, or
whose file is not in the shape modelled, is "unverified", never an error (`spec_facts.py --check` runs the tools in a
view of the tree without siblings); scripts/gates.sh fails an unverified cross-check outside --ci. Only the self-test's
synthetic siblings are read from a plain directory. The self-test checks the
cross-checks' logic on synthetic tables and siblings only: it never compares Rust's numbers, or the intersection's
size, with this tree's tables, so none of these gates through it either.

**Scope at M0.** This file reads and verifies the extracts and builds the tables, independent of any encoding. It
does not write src/ucd.cyr: ADR 014 (Consequences) chooses the Cyrius encoding (i64 arrays, which count as static data
toward the compiler's advisory, or hex string literals, which do not) at M1b, measured by re-running P9's bundle
measurement; `--stats` gives the sizes that choice needs. M1b adds `--write`, an emitter over `load()`'s tables
whose GENERATED header names the extracts, the version and the command, and `--check`'s comparison of src/ucd.cyr with
a fresh emission (the gates' drift check).

**Interface** (text_ref.py's all-scalar-values comparison at P5, M1b's emitter):
- `load(root=None)` → `Tables`, the tables of the extracts under root (this tree by default), at the Unicode version
  of the spec's MSRV. Raises UcdError (a ValueError; `.problems` lists them) on any difference, Refusal when the spec
  fact cannot be read (spec_facts.py's SystemExit for a missing record or BHAVA_SPEC=check without rust-old/
  included), HostFailure when rustsrc.py does not import (any failure, spec_facts.py's SystemExit at import
  included). A `Tables` has:
  - `.ranges`: {prop: [(lo, hi)]} for each of PROPS, sorted, merged, inclusive;
  - `.lower`: {cp: (cp, …)} for every code point whose lowercase is not itself;
  - `.has(prop, cp)`, `.lower_of(cp)` (the tuple; (cp,) when not in `.lower`): cp must be a Unicode scalar value,
    and prop one of PROPS (ValueError otherwise);
  - `.PROPS`, `.version` ("18.0.0"), `.rust_version` ("1.100"), and what the assertions read: `.data_lines`
    {prop: data lines}, `.special` (SpecialRow per SpecialCasing row), `.simple` {cp: field 13}, `.comments`
    {prop: the section's comment lines}.
- `PROPS`, `TABLES`, `UNICODE`, `RUST_UNICODE`, `EXTRACTS`, `unicode_of(rust_version)`, `collect(root,
  rust_version)` (every extract and README.md read, the tables and assertions: a Run, nothing raised for a
  difference), `readme_rows()`, `merge`, `intersect`, `points`, `dump_text(tables)`, `stats_lines(tables)`,
  `dump_refused(path, root)`, and `self_test()` → (the number of checks, this tree's differences: [] when its
  extracts read clean and every check of them ran).

**Never read:** Python's `unicodedata` (16.0.0 on the build host, and it varies by host: ADR 014, Text 1), the
stdlib's lib/unicode (17.0.0), rust-old/ but through the fact, text_ref.py (the second, independent model: ADR 014,
Text 5), the network. Standard library only; nothing here compiles or runs Rust (ADR 008).
"""
import bisect
import collections
import hashlib
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
UCD_REL = "scripts/oracle/ucd"
USAGE = ("usage: python3 -I -B scripts/oracle/gen_ucd.py [--check] [<root>] | --stats [<root>] | "
         "--dump <path> [<root>] | --self-test")


class Refusal(Exception):
    """The spec's MSRV cannot be read or is not one RUST_UNICODE names (exit 1)."""


class HostFailure(Exception):
    """rustsrc.py does not import on this host (exit 2)."""


class UcdError(ValueError):
    """load(): the extracts or the tables are not what this file records; `.problems` lists every difference."""

    def __init__(self, problems):
        self.problems = list(problems)
        more = " …" if len(self.problems) > 3 else ""
        super().__init__(f"gen_ucd: {len(self.problems)} differences: {'; '.join(self.problems[:3])}{more}")


# ── the version ──

# The spec's MSRV (rustsrc.cargo_toml()'s package.rust-version; rust-old/Cargo.toml:5) → the Unicode version of that
# Rust's char and str methods. "1.100": core::char::UNICODE_VERSION (library/core/src/char/methods.rs:110) is
# crate::unicode::UNICODE_VERSION (library/core/src/unicode/mod.rs:40), which library/core/src/unicode/unicode_data.rs
# line 148 sets to (18, 0, 0), at the rust-lang/rust tag 1.100.0, read as text (M0 part 2c, 2026-12-07). Two siblings
# record the same from their Rust oracles: selah (docs/development/port-parity.md §4: "rustc 1.100's `char` methods
# are **Unicode 18.0.0**") and pravash (port-parity.md §31: 1.100.0, 2026-11-09, Unicode 18.0.0).
RUST_UNICODE = {"1.100": "18.0.0"}
UNICODE = "18.0.0"          # the version of the extracts EXTRACTS describes
URL = f"https://www.unicode.org/Public/{UNICODE}/ucd/"

# The five source files' sha256s (whole files, as downloaded on 2026-12-07; scripts/oracle/ucd/README.md).
SOURCES = {
    "PropList.txt": "f438f532e8737bb8a2702126cdf9c4af5e357c58c7acf9d9eb2fc7c1a1d955d6",
    "DerivedCoreProperties.txt": "09c928886a178fcafd93c29e4bd59073a058e5a100b716d425cb563ab50f68c9",
    "extracted/DerivedGeneralCategory.txt": "d6b151d2d40ee9b1876d26f417980f45ffae47b6055ccf7203cb31f07a030f94",
    "SpecialCasing.txt": "8538dea57c184f1ef3783885ea79677b10f6efa06423717157e63712f14d1ad2",
    "UnicodeData.txt": "0736451de439ae7baf1425136617da495e09ee5afbe6e394374db7009ea08950",
}

# Lines 3–8 of every 18.0.0 source this directory extracts (lines 2–7 of UnicodeDataLower's header).
COMMON = (
    "# © 2026 Unicode®, Inc.",
    "# Unicode and the Unicode Logo are registered trademarks of Unicode, Inc. in the U.S. and other countries.",
    "# For terms of use and license, see https://www.unicode.org/terms_of_use.html",
    "#",
    "# Unicode Character Database",
    "#   For documentation, see https://www.unicode.org/reports/tr44/",
)
DATE = re.compile(r"# Date: \d{4}-\d\d-\d\d, \d\d:\d\d:\d\d GMT", re.A)

# A section extract: its file; its source (below URL); the property its data lines name (the table's key); the
# section's name in the provenance; the source lines it keeps (first, last); the section's opening line; the recorded
# counts (data lines, code points); the extract file's own sha256.
Section = collections.namedtuple("Section", "file source prop name first last opens data_lines points sha256")
SECTIONS = (
    Section("WhiteSpace-18.0.0.txt", "PropList.txt", "White_Space", "White_Space", 10, 24,
            "# ================================================", 11, 25,
            "03244fef4953d19b4751480368808859def82ae3a0c123ca26bedded71b8710b"),
    Section("Alphabetic-18.0.0.txt", "DerivedCoreProperties.txt", "Alphabetic", "Alphabetic", 267, 1491,
            "# Derived Property: Alphabetic", 1220, 160254,
            "d3a120a81ba1bd3e0f13ab534c7f281ea9c0df416ae0e0f1ffff7df6908994a7"),
    Section("Cased-18.0.0.txt", "DerivedCoreProperties.txt", "Cased", "Cased", 2900, 3085,
            "# Derived Property:   Cased (Cased)", 180, 4797,
            "95066da806ea5d72a19b3d60e377143798659a4bc399f70b0e9291046de979f3"),
    Section("CaseIgnorable-18.0.0.txt", "DerivedCoreProperties.txt", "Case_Ignorable", "Case_Ignorable", 3089, 3620,
            "# Derived Property:   Case_Ignorable (CI)", 524, 2890,
            "1037f639091fd16d75d83723e8797eed6a70cd17307c4f5ee6be53b8ab8e1eeb"),
    Section("Nd-18.0.0.txt", "extracted/DerivedGeneralCategory.txt", "Nd", "General_Category=Decimal_Number",
            3371, 3446, "# General_Category=Decimal_Number", 72, 770,
            "7e969523c7b9331874dbd7f9fcfa4c4cbaeea6e5cf6fbdc94be9d4981e22e515"),
    Section("Nl-18.0.0.txt", "extracted/DerivedGeneralCategory.txt", "Nl", "General_Category=Letter_Number",
            3450, 3468, "# General_Category=Letter_Number", 15, 562,
            "60c8647dd9623c21db6544676d16e31217b655cb01832cf5c2a446d05c270c97"),
    Section("No-18.0.0.txt", "extracted/DerivedGeneralCategory.txt", "No", "General_Category=Other_Number",
            3472, 3547, "# General_Category=Other_Number", 72, 915,
            "e2e962967b0ea2a607af6292a04d2c4c46521074a26b3de76f1e4ad8cae480eb"),
)
# SpecialCasing.txt whole: its lines, bytes, data rows (unconditional, conditional) and sha256 (the source's).
Whole = collections.namedtuple("Whole", "file source lines size rows unconditional conditional sha256")
SPECIAL = Whole("SpecialCasing-18.0.0.txt", "SpecialCasing.txt", 294, 17422, 120, 104, 16,
                SOURCES["SpecialCasing.txt"])
# UnicodeData.txt's field-13 rows: the header's lines, the rows, the source's lines (README.md's "1–41341,
# filtered"), the extract file's own sha256.
Rows = collections.namedtuple("Rows", "file source header rows source_lines sha256")
SIMPLE = Rows("UnicodeDataLower-18.0.0.txt", "UnicodeData.txt", 14, 1508, 41341,
              "c9ed54f0c04f71e95cc0527f26f1803126f14740b9758b34b46479940b954402")
EXTRACTS = SECTIONS + (SPECIAL, SIMPLE)
README = "README.md"
# README.md's two table headers (read_readme).
README_HEAD = f"| File | Source (`{URL}…`) | Lines | Counts | Read by |"
SOURCES_HEAD = "| Source | sha256 |"

# UnicodeDataLower's header after its first line and COMMON (lines 8–14), the count written in.
SIMPLE_COUNT = re.compile(r"# every row whose field 13 \(Simple_Lowercase_Mapping\) is non-empty, unchanged and in "
                          r"source order: (\d+) rows\.", re.A)


def _simple_head(count):
    return ("#",
            "# bhava's extract (scripts/oracle/ucd/README.md) of UnicodeData.txt, which has no header of its own:",
            f"# every row whose field 13 (Simple_Lowercase_Mapping) is non-empty, unchanged and in source order: "
            f"{count} rows.",
            f"# Source: {URL}{SIMPLE.source}",
            f"# sha256 of the whole source file: {SOURCES[SIMPLE.source]}",
            f"# The copyright and terms-of-use lines above are those the {UNICODE} ReadMe.txt and the other sources "
            f"here carry.",
            "#")


# Cased's derivation, as its section states it (DerivedCoreProperties-18.0.0.txt; assertion 6).
CASED_DERIVATION = (
    "#  As defined by Unicode Standard Definition D135",
    "#  C has the Lowercase or Uppercase property or has a General_Category value of Titlecase_Letter.",
)
# SpecialCasing's casing contexts (its header: Final_Sigma, After_Soft_Dotted, More_Above, After_I, Before_Dot;
# "Not_" negates one; case is not significant). A condition that is neither one of these nor a language ID is refused.
CONTEXTS = frozenset(("final_sigma", "after_soft_dotted", "more_above", "after_i", "before_dot"))
LANG = re.compile(r"[a-z]{2,3}(?:[-_][A-Za-z0-9]{2,8})*", re.A)    # a BCP 47 language ID ('-' and '_' alike)

PROPS = ("White_Space", "Alphabetic", "N", "Nd", "Nl", "No", "Cased", "Case_Ignorable")
TABLES = ("White_Space", "Alphabetic", "N", "Cased", "Case_Ignorable")

# Rust 1.100.0's library/core/src/unicode/unicode_data.rs, lines 2–15 (its generator's header, read as text): each
# table's code points and ranges, ASCII left to the fast paths. Reported against the tables less ASCII, never gating.
# is_cased reads three of them: Lowercase 2714, Uppercase 2000, Lt 31.
RUST_HEADER = {"White_Space": (19, 8), "Alphabetic": (160202, 773), "N": (2237, 147), "Case_Ignorable": (2885, 463)}
RUST_CASED = {"Lowercase": 2714, "Uppercase": 2000, "Lt": 31}
RUST_TO_LOWER = 1482        # to_lower: 1482 code points, from U+00C0

SpecialRow = collections.namedtuple("SpecialRow", "line cp lower title upper langs contexts")
Run = collections.namedtuple("Run", "version rust_version extracts tables asserts problems")


# ── code points and ranges ──

def _hex(cp):
    return f"{cp:04X}"


def _u(cp):
    return f"U+{cp:04X}"


def _rng(lo, hi):
    return _hex(lo) if lo == hi else f"{_hex(lo)}..{_hex(hi)}"


def _scalar(cp):
    """cp, when it is a Unicode scalar value (an int in 0..=0x10FFFF, not a surrogate); ValueError otherwise."""
    if not isinstance(cp, int) or isinstance(cp, bool) or not 0 <= cp <= 0x10FFFF or 0xD800 <= cp <= 0xDFFF:
        raise ValueError(f"gen_ucd: {cp!r} is not a Unicode scalar value")
    return cp


def merge(ranges):
    """The union of `ranges` ((lo, hi) inclusive pairs, any order, overlaps allowed) as sorted, merged ranges:
    adjacent and overlapping ranges become one. A pair with lo > hi raises ValueError."""
    out = []
    for lo, hi in sorted(ranges):
        if lo > hi:
            raise ValueError(f"gen_ucd: the range {lo:X}..{hi:X} does not ascend")
        if out and lo <= out[-1][1] + 1:
            if hi > out[-1][1]:
                out[-1] = (out[-1][0], hi)
        else:
            out.append((lo, hi))
    return out


def intersect(a, b):
    """The intersection of two sorted, merged range lists, sorted and merged."""
    out, i, j = [], 0, 0
    while i < len(a) and j < len(b):
        lo, hi = max(a[i][0], b[j][0]), min(a[i][1], b[j][1])
        if lo <= hi:
            out.append((lo, hi))
        if a[i][1] < b[j][1]:
            i += 1
        else:
            j += 1
    return merge(out)


def points(ranges):
    return sum(hi - lo + 1 for lo, hi in ranges)


def _clip(ranges, lo, hi):
    """The ranges' part within [lo, hi]."""
    return [(max(a, lo), min(b, hi)) for a, b in ranges if b >= lo and a <= hi]


def _expand(ranges):
    return [cp for lo, hi in ranges for cp in range(lo, hi + 1)]


# ── the extracts ──

# Every pattern is ASCII-only (re.A): `\d` is 0–9 and `\S` anything but ASCII whitespace, whatever the host's
# Unicode data (Python 3.14's str and re are Unicode 16.0.0: "[２６]" or "٢٥" would read as 26 and 25).
DATA_LINE = re.compile(r"(?P<lo>[0-9A-F]{4,6})(?:\.\.(?P<hi>[0-9A-F]{4,6}))? *; (?P<prop>[A-Za-z_]+) # (?P<c>.*)",
                       re.A)
COMMENT = re.compile(r"(?:[A-Z][a-z&])? *(?:\[(?P<n>\d+)\] )?(?P<name>\S.*)", re.A)
TOTAL = re.compile(r"# Total code points: (\d+)", re.A)
HEX = re.compile(r"[0-9A-F]{4,6}", re.A)


def parse_data_line(line, prop):
    """(lo, hi) of one data line of `prop`: `XXXX[..YYYY] ; <prop> # <gc> [n] <name>`, 4–6 uppercase hex digits, a
    range ascending and carrying its size as `[n]`, one code point carrying none. ValueError on anything else."""
    m = DATA_LINE.fullmatch(line)
    if not m:
        raise ValueError(f"not of the form `XXXX[..YYYY] ; {prop} # …`")
    if m["prop"] != prop:
        raise ValueError(f"it names {m['prop']}, not {prop}")
    lo = int(m["lo"], 16)
    hi = int(m["hi"], 16) if m["hi"] else lo
    if m["hi"] and lo >= hi:
        raise ValueError(f"the range {m['lo']}..{m['hi']} does not ascend")
    c = COMMENT.fullmatch(m["c"])
    if not c:
        raise ValueError("its comment is not `<gc> [n] <name>`")
    if c["n"] is None and c["name"].startswith("["):
        raise ValueError("its comment's `[n]` is not ASCII digits")
    if m["hi"] and c["n"] is None:
        raise ValueError("a range with no [n] in its comment")
    if not m["hi"] and c["n"] is not None:
        raise ValueError("one code point with an [n] in its comment")
    if c["n"] is not None and int(c["n"]) != hi - lo + 1:
        raise ValueError(f"its comment's [{c['n']}] is not the range's {hi - lo + 1} code points")
    return lo, hi


def _words(field):
    """The space-separated words of a field: split on U+0020 alone (str.split() would also split on U+3000, NBSP and
    U+001C..U+001F, by the host's Unicode data)."""
    return [w for w in field.split(" ") if w]


def _seq(field):
    """The code points of a SpecialCasing mapping field: space-separated hex, () when empty."""
    out = []
    for tok in _words(field):
        if not HEX.fullmatch(tok):
            raise ValueError(f"{tok!r} is not a code point")
        out.append(int(tok, 16))
    return tuple(out)


def parse_special_row(line, number):
    """A SpecialRow of one data line of SpecialCasing.txt: `<code>; <lower>; <title>; <upper>; (<condition_list>;)?
    # <comment>`. Conditions are split into language IDs (lowercased) and casing contexts (CONTEXTS, `Not_` allowed,
    kept as written). Everything before the comment is ASCII, its fields padded and split with U+0020 alone (so no
    answer depends on the host's Unicode data). ValueError on any other shape."""
    body, sep, _ = line.partition("#")
    if not sep:
        raise ValueError("no `# <comment>`")
    if not body.isascii():
        raise ValueError("a character outside ASCII before its comment")
    fields = body.split(";")
    if fields[-1].strip(" "):
        raise ValueError("it does not end in `;` before its comment")
    fields = [f.strip(" ") for f in fields[:-1]]
    if len(fields) not in (4, 5):
        raise ValueError(f"{len(fields)} fields, not 4 or 5")
    code = _seq(fields[0])
    if len(code) != 1:
        raise ValueError("its code field is not one code point")
    lower, title, upper = (_seq(f) for f in fields[1:4])
    langs, contexts = [], []
    if len(fields) == 5:
        toks = _words(fields[4])
        if not toks:
            raise ValueError("an empty condition list")
        for tok in toks:
            negated = tok.lower().startswith("not_")
            base = tok[4:] if negated else tok
            if base.lower() in CONTEXTS:
                contexts.append(tok)
            elif not negated and LANG.fullmatch(tok):
                langs.append(tok.lower())
            else:
                raise ValueError(f"the condition {tok!r} is neither a language ID nor a casing context modelled")
    return SpecialRow(number, code[0], lower, title, upper, tuple(langs), tuple(contexts))


def _read(path, label, problems):
    """(bytes, text) of an extract or README.md, or None in place of what cannot be had (a problem recorded for each):
    a regular file (a directory or a FIFO in its place cannot be read), UTF-8 with no byte-order mark, no CR and a
    final LF."""
    if path.exists() and not path.is_file():
        problems.append(f"{label}: cannot be read (not a regular file)")
        return None, None
    try:
        raw = path.read_bytes()
    except OSError as exc:
        problems.append(f"{label}: cannot be read ({type(exc).__name__}: {exc.strerror or exc})")
        return None, None
    if raw.startswith(b"\xef\xbb\xbf"):
        problems.append(f"{label}: starts with a byte-order mark")
    if b"\r" in raw:
        line = raw[:raw.index(b"\r")].count(b"\n") + 1
        problems.append(f"{label}: has a CR (line {line}): LF line ends only")
    if not raw.endswith(b"\n"):
        problems.append(f"{label}: does not end in a line feed")
    try:
        return raw, raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        problems.append(f"{label}: is not UTF-8 ({exc})")
        return raw, None


def _lines(text):
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    return lines


def _digest(raw, want, label, problems, whose="the recorded"):
    got = hashlib.sha256(raw).hexdigest()
    if got != want:
        problems.append(f"{label}: sha256 of the file is {got}, not {whose} {want}")


def read_section(sec, ucd, problems):
    """{'ranges': [(lo, hi)] of the data lines in file order, 'comments': the section's comment and blank lines} of a
    section extract, or None when it cannot be read; every difference appended to problems."""
    label = sec.file
    raw, text = _read(ucd / sec.file, label, problems)
    if text is None:
        return None
    _digest(raw, sec.sha256, label, problems)

    def bad(what):
        problems.append(f"{label}: {what}")

    lines = _lines(text)
    if len(lines) < 14:
        bad(f"has {len(lines)} lines, fewer than its 13-line header and a section")
        return None
    stem = sec.source.rsplit("/", 1)[-1].removesuffix(".txt")
    if lines[0] != f"# {stem}-{UNICODE}.txt":
        bad(f"line 1 is {lines[0]!r}, not its source's `# {stem}-{UNICODE}.txt`")
    if not DATE.fullmatch(lines[1]):
        bad(f"line 2 is {lines[1]!r}, not its source's `# Date: …`")
    if tuple(lines[2:8]) != COMMON:
        bad("lines 3–8 are not the source's copyright and terms-of-use lines")
    if lines[8] != "#" or lines[12] != "#":
        bad("line 9 or 13 is not `#`")
    prov = " ".join(x[2:] if x.startswith("# ") else "\0" for x in lines[9:11])
    want = (f"bhava's extract (scripts/oracle/ucd/README.md): the {sec.name} section of the file above, lines "
            f"{sec.first}–{sec.last}, unchanged. Source: {URL}{sec.source}")
    if prov != want:
        why = []
        if ", unchanged. " not in prov:
            why.append("do not say the section is unchanged")
        if not prov.endswith(f"Source: {URL}{sec.source}"):
            why.append(f"do not name the source {URL}{sec.source}")
        if f", lines {sec.first}–{sec.last}, " not in prov:
            why.append(f"do not name the lines {sec.first}–{sec.last}")
        if f": the {sec.name} section of the file above" not in prov:
            why.append(f"do not name the {sec.name} section")
        bad(f"lines 10–11 (the provenance) {', '.join(why) or 'are not in the recorded form'}: {prov!r}")
    if lines[11] != f"# sha256 of the whole source file: {SOURCES[sec.source]}":
        bad(f"line 12 does not name the source's sha256 {SOURCES[sec.source]}: {lines[11]!r}")
    body = lines[13:]
    n = sec.last - sec.first + 1
    if len(body) != n:
        bad(f"its section has {len(body)} lines; source lines {sec.first}–{sec.last} are {n}")
    if body[0] != sec.opens:
        bad(f"line 14 opens the section with {body[0]!r}, not {sec.opens!r}")
    ranges, comments, total = [], [], None
    for number, line in enumerate(body, 14):
        if line.startswith("# Total code points"):
            m = TOTAL.fullmatch(line)
            if not m or number != len(lines) or total is not None:
                bad(f"line {number}: {line!r} is not the section's one last line `# Total code points: N`")
            else:
                total = int(m[1])
            continue
        if line == "" or line.startswith("#"):
            comments.append(line)
            continue
        try:
            lo, hi = parse_data_line(line, sec.prop)
        except ValueError as exc:
            bad(f"line {number} does not parse ({exc}): {line!r}")
            continue
        if ranges and lo <= ranges[-1][1]:
            bad(f"line {number}: {_rng(lo, hi)} does not ascend past {_rng(*ranges[-1])}")
        ranges.append((lo, hi))
    got = points(ranges)
    if total is None:
        bad("its section does not end in `# Total code points: N`")
    else:
        if total != got:
            bad(f"`# Total code points: {total}` is not its data lines' sum, {got}")
        if total != sec.points:
            bad(f"`# Total code points: {total}` is not the recorded {sec.points}")
    if len(ranges) != sec.data_lines or got != sec.points:
        bad(f"{len(ranges)} data lines and {got} code points, not the recorded {sec.data_lines} and {sec.points}")
    return {"ranges": ranges, "comments": comments}


def read_special(ucd, problems):
    """[SpecialRow] of SpecialCasing-18.0.0.txt in file order, or None when it cannot be read; differences appended."""
    w, label = SPECIAL, SPECIAL.file
    raw, text = _read(ucd / w.file, label, problems)
    if text is None:
        return None
    _digest(raw, w.sha256, label, problems, f"the source's ({w.source}, byte for byte)")

    def bad(what):
        problems.append(f"{label}: {what}")

    lines = _lines(text)
    if len(raw) != w.size or len(lines) != w.lines:
        bad(f"{len(raw)} bytes in {len(lines)} lines, not the source's {w.size} in {w.lines}")
    if not lines or lines[0] != f"# SpecialCasing-{UNICODE}.txt":
        bad(f"line 1 is not `# SpecialCasing-{UNICODE}.txt`")
    rows = []
    for number, line in enumerate(lines, 1):
        if not line.partition("#")[0].strip(" "):
            continue
        try:
            rows.append(parse_special_row(line, number))
        except ValueError as exc:
            bad(f"line {number} does not parse ({exc}): {line!r}")
    unc = [r for r in rows if not r.langs and not r.contexts]
    if (len(rows), len(unc)) != (w.rows, w.unconditional):
        bad(f"{len(rows)} data rows, {len(unc)} unconditional and {len(rows) - len(unc)} conditional, not the "
            f"recorded {w.rows}, {w.unconditional} and {w.conditional}")
    for cp, k in sorted(collections.Counter(r.cp for r in unc).items()):
        if k > 1:
            bad(f"{k} unconditional rows for {_u(cp)}")
    return rows


def read_simple(ucd, problems):
    """{cp: field 13} of UnicodeDataLower-18.0.0.txt, or None when it cannot be read; differences appended."""
    w, label = SIMPLE, SIMPLE.file
    raw, text = _read(ucd / w.file, label, problems)
    if text is None:
        return None
    _digest(raw, w.sha256, label, problems)

    def bad(what):
        problems.append(f"{label}: {what}")

    lines = _lines(text)
    head = lines[:w.header]
    stated = None
    if len(head) == w.header:
        m = SIMPLE_COUNT.fullmatch(head[9])
        stated = int(m[1]) if m else None
        want = (f"# UnicodeDataLower-{UNICODE}.txt",) + COMMON + _simple_head(stated if m else w.rows)
        for number, (got, exp) in enumerate(zip(head, want), 1):
            if got != exp:
                bad(f"header line {number} is {got!r}, not {exp!r}")
    else:
        bad(f"has {len(lines)} lines, fewer than its {w.header}-line header")
    rows, prev = {}, -1
    for number, line in enumerate(lines[w.header:], w.header + 1):
        f = line.split(";")
        if len(f) != 15 or not HEX.fullmatch(f[0]) or not HEX.fullmatch(f[13]):
            bad(f"line {number} is not a UnicodeData row with one code point in fields 0 and 13: {line!r}")
            continue
        cp = int(f[0], 16)
        if cp <= prev:
            bad(f"line {number}: {_u(cp)} does not ascend past {_u(prev)}")
        rows[cp], prev = int(f[13], 16), cp
    if len(rows) != w.rows or stated != len(rows):
        bad(f"{len(rows)} rows; its header states {stated}, and the recorded count is {w.rows}")
    return rows


def readme_rows():
    """{extract file: (source, lines, counts)}: the cells README.md's extracts table must carry after each file's name,
    from this file's record (SECTIONS, SPECIAL, SIMPLE); its fifth cell, which tools read the file, is free text."""
    rows = {s.file: (f"the {s.name} section of `{s.source}`", f"{s.first}–{s.last}",
                     f"{s.data_lines:,} ranges, {s.points:,} code points") for s in SECTIONS}
    w = SPECIAL
    rows[w.file] = (f"`{w.source}`, the whole file, byte for byte", f"1–{w.lines}",
                    f"{w.lines} lines ({w.rows} data rows), {w.size:,} bytes; sha256 `{w.sha256}`, the source's")
    r = SIMPLE
    rows[r.file] = (f"every row of `{r.source}` whose field 13 (Simple_Lowercase_Mapping) is non-empty, unchanged and "
                    f"in source order", f"1–{r.source_lines}, filtered", f"{r.rows:,} rows")
    return rows


def read_readme(ucd, problems):
    """(extract rows, source rows) of README.md's two tables, or None when it cannot be read; differences appended:
    each table's header (README_HEAD, which names the source URL, and SOURCES_HEAD); one row an extract, its cells
    readme_rows()'s; one row a source, its sha256 SOURCES'; no other row naming a file."""
    label = README
    _, text = _read(ucd / README, label, problems)
    if text is None:
        return None

    def bad(what):
        problems.append(f"{label}: {what}")

    lines = _lines(text)
    want = readme_rows()
    for head in (README_HEAD, SOURCES_HEAD):
        if head not in lines:
            bad(f"has no table header {head!r}")
    files, sources = collections.Counter(), collections.Counter()
    for number, line in enumerate(lines, 1):
        if not line.startswith("| `"):
            continue
        cells = line[2:-2].split(" | ") if line.endswith(" |") else []
        name = cells[0][1:-1] if cells and len(cells[0]) > 2 and cells[0].endswith("`") else None
        if len(cells) == 5 and name in want:
            files[name] += 1
            for what, got, exp in zip(("source", "lines", "counts"), cells[1:4], want[name]):
                if got != exp:
                    bad(f"line {number}: {name}'s {what} cell is {got!r}, not the recorded {exp!r}")
        elif len(cells) == 2 and name in SOURCES:
            sources[name] += 1
            if cells[1] != f"`{SOURCES[name]}`":
                bad(f"line {number}: {name}'s sha256 cell is {cells[1]!r}, not the recorded `{SOURCES[name]}`")
        else:
            bad(f"line {number} is a table row naming neither an extract nor a source this file records: {line!r}")
    for name, k in [(f, files[f]) for f in want] + [(s, sources[s]) for s in SOURCES]:
        if k != 1:
            bad(f"{k} table rows for {name}, not one")
    return sum(files.values()), sum(sources.values())


# ── the tables ──

def unicode_of(rust_version):
    """The Unicode version of Rust `rust_version`'s char methods (RUST_UNICODE); ValueError for one it does not name,
    or for one whose version is not the extracts' (UNICODE)."""
    if rust_version not in RUST_UNICODE:
        raise ValueError(f"the spec's rust-version {rust_version!r} is not in RUST_UNICODE "
                         f"({', '.join(sorted(RUST_UNICODE))}): a new MSRV is a change in behavior with its own ADR, "
                         f"its Unicode version read off that Rust's library text, and that version's extracts")
    version = RUST_UNICODE[rust_version]
    if version != UNICODE:
        raise ValueError(f"Rust {rust_version} is Unicode {version}, and the extracts are {UNICODE}'s")
    return version


def build_lower(simple, special):
    """{cp: lowercase} of Rust's conversions::to_lower, by its table generator's rule (rust-lang/rust 1.100.0,
    src/tools/unicode-table-generator/src/main.rs, read as text): field 13 where it is not the code point itself
    (:175–179); then each SpecialCasing row with no condition (:211–215 skip rows with a language ID or a context)
    replaces it where `to_mapping(&[row.codepoint], &row.lowercase)` (:120–131) is Some, that is, where the row's
    lowercase is not [the code point] (:217–220): a row that is the code point itself leaves field 13 standing. Only
    code points whose lowercase is not themselves, in code point order; ASCII is kept (the generator drops it at :302,
    for the fast path; assertions (4) and (5) read it here). ValueError for two unconditional rows of one code point
    (the generator would keep the last) or an empty one (it would map to U+0000)."""
    out = {cp: (low,) for cp, low in simple.items() if low != cp}
    seen = set()
    for r in special:
        if r.langs or r.contexts:
            continue
        if r.cp in seen:
            raise ValueError(f"two unconditional SpecialCasing rows for {_u(r.cp)}")
        seen.add(r.cp)
        if not r.lower:
            raise ValueError(f"SpecialCasing line {r.line}: an unconditional row with an empty lowercase")
        if r.lower != (r.cp,):
            out[r.cp] = r.lower
    return dict(sorted(out.items()))


class Tables:
    """The tables of one set of extracts (see the module docstring's interface)."""
    PROPS = PROPS

    def __init__(self, ranges, lower, version, rust_version, data_lines, special, simple, comments):
        if tuple(ranges) != PROPS:
            raise ValueError(f"gen_ucd: tables {tuple(ranges)}, not {PROPS}")
        self.ranges = ranges
        self.lower = lower
        self.version = version
        self.rust_version = rust_version
        self.data_lines = data_lines
        self.special = special
        self.simple = simple
        self.comments = comments
        self._starts = {p: [lo for lo, _ in r] for p, r in ranges.items()}

    def has(self, prop, cp):
        if prop not in self.ranges:
            raise ValueError(f"gen_ucd: no property {prop!r} (PROPS: {', '.join(PROPS)})")
        _scalar(cp)
        i = bisect.bisect_right(self._starts[prop], cp) - 1
        return i >= 0 and cp <= self.ranges[prop][i][1]

    def lower_of(self, cp):
        return self.lower.get(_scalar(cp), (cp,))

    def replace(self, **kw):
        """A copy with some fields replaced (the self-test's mutations)."""
        fields = dict(ranges=self.ranges, lower=self.lower, version=self.version, rust_version=self.rust_version,
                      data_lines=self.data_lines, special=self.special, simple=self.simple, comments=self.comments)
        fields.update(kw)
        return Tables(**fields)


def build(sections, special, simple, version, rust_version):
    """Tables from the parsed extracts (read_section's, read_special's and read_simple's answers)."""
    ranges, lines, comments = {}, {}, {}
    for sec in SECTIONS:
        ranges[sec.prop] = merge(sections[sec.prop]["ranges"])
        lines[sec.prop] = len(sections[sec.prop]["ranges"])
        comments[sec.prop] = list(sections[sec.prop]["comments"])
    ranges["N"] = merge(ranges["Nd"] + ranges["Nl"] + ranges["No"])
    lines["N"] = lines["Nd"] + lines["Nl"] + lines["No"]
    return Tables({p: ranges[p] for p in PROPS}, build_lower(simple, special), version, rust_version,
                  {p: lines[p] for p in PROPS}, list(special), dict(simple), comments)


# ── the assertions ──

def _in(t, prop, lo, hi):
    """The code points of `prop` in [lo, hi]."""
    return _expand(_clip(t.ranges[prop], lo, hi))


def _alnum(t, lo, hi):
    return _expand(_clip(merge(t.ranges["Alphabetic"] + t.ranges["N"]), lo, hi))


def _changed(t, lo, hi):
    """{cp: lowercase} of the code points in [lo, hi] whose lowercase is not themselves."""
    return {cp: t.lower[cp] for cp in sorted(t.lower) if lo <= cp <= hi}


def _cps(*spans):
    return [cp for lo, hi in spans for cp in range(lo, hi + 1)]


def assertions(t):
    """[(n, ok, text)] of the assertions (1)–(8) of the module docstring on tables `t`; each false one is a
    difference."""
    out = []
    uncond = [r for r in t.special if not r.langs and not r.contexts]
    cond = [r for r in t.special if r.langs or r.contexts]

    # (1) U+0130 is the only unconditional lowercase longer than one code point.
    multi = [(r.cp, r.lower) for r in uncond if len(r.lower) > 1]
    table_multi = [(cp, low) for cp, low in sorted(t.lower.items()) if len(low) > 1]
    longest = max((len(low) for low in t.lower.values()), default=0)
    line = next((r.line for r in uncond if r.cp == 0x130), None)
    ok = multi == [(0x130, (0x69, 0x307))] and table_multi == multi and longest <= 3
    out.append((1, ok, f"U+0130 → 0069 0307 (SpecialCasing line {line}) is the only unconditional lowercase longer "
                       f"than one code point, and the table's only one; the longest is {longest} (Rust's [char; 3])"
                if ok else f"multi-code-point unconditional rows {_fmt_map(multi)}, in the table "
                           f"{_fmt_map(table_multi)}, the longest {longest}: Rust 1.100's own is U+0130 → 0069 0307 "
                           f"alone, three at most"))

    # (2) Final_Sigma is the only condition without a language ID; the language rows are not Rust's.
    bare = [r for r in cond if not r.langs]
    sigma = [r for r in t.special if any(c.lower() == "final_sigma" for c in r.contexts)]
    langs = collections.Counter(lang for r in cond for lang in r.langs)
    want_low = {0x49: (0x69,), 0x4A: (0x6A,), 0xCC: (0xEC,), 0x130: (0x69, 0x307), 0x307: (0x307,)}
    got_low = {cp: t.lower_of(cp) for cp in want_low}
    differ = sum(1 for r in cond if r.lower != t.lower_of(r.cp))
    ok = (len(bare) == 1 and bare[0].cp == 0x3A3 and bare[0].contexts == ("Final_Sigma",)
          and bare[0].lower == (0x3C2,) and sigma == bare and set(langs) == {"lt", "tr", "az"}
          and all(len(r.langs) == 1 for r in cond if r.langs) and got_low == want_low)
    out.append((2, ok, f"Final_Sigma (line {bare[0].line}: U+03A3 → 03C2) is the only condition without a language "
                       f"ID; {sum(langs.values())} rows carry lt, tr or az ({_fmt_counts(langs)}) and the table "
                       f"takes none ({differ} of the {len(cond)} conditional rows' lowercases differ from it; "
                       f"U+0049, U+004A, U+00CC, U+0130, U+0307 checked by value)"
                if ok else f"language-free conditional rows {[(_u(r.cp), r.contexts) for r in bare]}, Final_Sigma "
                           f"rows {[r.line for r in sigma]}, languages {_fmt_counts(langs)}, the table's lowercases "
                           f"{_fmt_map(got_low.items())} (want {_fmt_map(want_low.items())})"))

    # (3) Every other unconditional row equals the simple mapping, or the code point. `kept` are the rows where the
    # reading "the unconditional row where there is one" differs from Rust's generator (main.rs:218, to_mapping):
    # the row is the code point itself, field 13 maps it elsewhere, and the generator keeps field 13.
    others = [r for r in uncond if r.cp != 0x130]
    bad = [r for r in others if r.lower != ((t.simple[r.cp],) if r.cp in t.simple else (r.cp,))]
    kept = [r for r in bad if r.lower == (r.cp,)]
    rest = [r for r in bad if r not in kept]
    mapped = sum(1 for r in others if r.cp in t.simple and t.simple[r.cp] != r.cp)
    same = sum(1 for r in others if r.lower == (r.cp,))
    why = []
    if kept:
        why.append(f"unconditional rows that are the code point itself where field 13 maps it elsewhere, the case "
                   f"where reading the row first differs from Rust's generator, which keeps field 13 (main.rs:218): "
                   f"{[(r.line, _u(r.cp), t.simple.get(r.cp)) for r in kept]}")
    if rest:
        why.append(f"unconditional rows unlike the simple mapping: "
                   f"{[(r.line, _u(r.cp), r.lower, t.simple.get(r.cp)) for r in rest]}")
    out.append((3, not bad, f"the other {len(others)} unconditional rows' lowercases are the simple mapping ({mapped} "
                            f"of them not the code point itself) or the code point ({same} of them the code point "
                            f"itself, none where field 13 maps it elsewhere: the one case where reading the row first "
                            f"would differ from Rust's generator, which keeps field 13, main.rs:218)"
                if not bad else "; ".join(why)))

    # (4) ASCII: text.cyr's fast path.
    upper = range(0x41, 0x5B)
    letters = _cps((0x41, 0x5A), (0x61, 0x7A))
    checks = [
        ("the lowercase changes", list(_changed(t, 0, 0x7F).items()), [(cp, (cp + 0x20,)) for cp in upper]),
        ("Alphabetic ∪ N is", _alnum(t, 0, 0x7F), _cps((0x30, 0x39), (0x41, 0x5A), (0x61, 0x7A))),
        ("White_Space is", _in(t, "White_Space", 0, 0x7F), _cps((0x09, 0x0D), (0x20, 0x20))),
        ("Cased is", _in(t, "Cased", 0, 0x7F), letters),
        ("Case_Ignorable is", _in(t, "Case_Ignorable", 0, 0x7F), [0x27, 0x2E, 0x3A, 0x5E, 0x60]),
    ]
    bad = [f"{what} {_fmt_list(got)}, not {_fmt_list(want)}" for what, got, want in checks if got != want]
    out.append((4, not bad, "ASCII: the lowercase changes only A–Z (+0x20); Alphabetic ∪ N is 0–9 A–Z a–z; "
                            "White_Space 09–0D 20; Cased A–Z a–z; Case_Ignorable 27 2E 3A 5E 60"
                if not bad else "ASCII: " + "; ".join(bad)))

    # (5) Rust 1.100's fast paths.
    plus = {cp: (cp + 0x20,) for cp in range(0xC0, 0xDF) if cp != 0xD7}
    checks = [
        ("Alphabetic below U+00AA is", _in(t, "Alphabetic", 0, 0xA9), letters),
        ("Cased below U+00AA is", _in(t, "Cased", 0, 0xA9), letters),
        ("Alphabetic ∪ N below U+00AA is", _alnum(t, 0, 0xA9), _cps((0x30, 0x39), (0x41, 0x5A), (0x61, 0x7A))),
        ("N below U+00B2 is", _in(t, "N", 0, 0xB1), _cps((0x30, 0x39))),
        ("White_Space below U+0085 is", _in(t, "White_Space", 0, 0x84), _cps((0x09, 0x0D), (0x20, 0x20))),
        ("the lowercase below U+00C0 changes", list(_changed(t, 0, 0xBF).items()),
         [(cp, (cp + 0x20,)) for cp in upper]),
        ("the lowercase of U+00C0..=U+00FF changes", list(_changed(t, 0xC0, 0xFF).items()), list(plus.items())),
    ]
    bad = [f"{what} {_fmt_list(got)}, not {_fmt_list(want)}" for what, got, want in checks if got != want]
    out.append((5, not bad, "Rust 1.100's fast paths agree: Alphabetic, Cased below U+00AA are A–Z a–z, and "
                            "Alphabetic ∪ N adds 0–9; N below U+00B2 is 0–9; White_Space below U+0085 is ASCII's; "
                            "the lowercase changes only A–Z below U+00C0, and U+00C0..=U+00DE but U+00D7 by +0x20 "
                            "up to U+00FF"
                if not bad else "; ".join(bad)))

    # (6) Cased states its derivation.
    ok = all(line in t.comments.get("Cased", ()) for line in CASED_DERIVATION)
    out.append((6, ok, "Cased-18.0.0.txt states its derivation (D135): \"C has the Lowercase or Uppercase property "
                       "or has a General_Category value of Titlecase_Letter\", Rust 1.100's is_cased "
                       "(Lowercase || Uppercase || Lt)"
                if ok else f"Cased-18.0.0.txt's section does not state {CASED_DERIVATION}"))

    # (7) No surrogate, nothing past U+10FFFF, no lowercase to one or to U+0000.
    def scalar(cp):
        return 0 <= cp <= 0x10FFFF and not 0xD800 <= cp <= 0xDFFF

    bad = [f"{p} {_rng(lo, hi)}" for p in PROPS for lo, hi in t.ranges[p]
           if hi > 0x10FFFF or lo < 0 or (lo <= 0xDFFF and hi >= 0xD800)]
    bad += [f"lower {_u(cp)} → {' '.join(_hex(x) for x in low)}" for cp, low in sorted(t.lower.items())
            if not scalar(cp) or not low or not all(scalar(x) and x != 0 for x in low)]
    out.append((7, not bad, "no table holds a surrogate or a value past U+10FFFF, and no lowercase maps to one or to "
                            "U+0000" if not bad else "not scalar values (or U+0000): " + ", ".join(bad[:8])))

    # (8) Σ and ς.
    final = [r for r in t.special if r.cp == 0x3A3 and r.contexts == ("Final_Sigma",)]
    ok = (t.simple.get(0x3A3) == 0x3C3 and t.lower_of(0x3A3) == (0x3C3,) and len(final) == 1
          and final[0].lower == (0x3C2,) and t.has("Cased", 0x3C2) and t.has("Alphabetic", 0x3C2)
          and not t.has("Case_Ignorable", 0x3C2) and t.lower_of(0x3C2) == (0x3C2,)
          and 0x3C2 not in t.simple.values())
    out.append((8, ok, "Σ U+03A3 lowercases to σ U+03C3 by its simple mapping; ς U+03C2 is Final_Sigma's target, "
                       "Cased and Alphabetic, not Case_Ignorable, its own lowercase, and no simple mapping's target"
                if ok else f"Σ's simple mapping {t.simple.get(0x3A3)}, lowercase {t.lower_of(0x3A3)}; Final_Sigma "
                           f"rows {final}; ς Cased {t.has('Cased', 0x3C2)}, Alphabetic {t.has('Alphabetic', 0x3C2)},"
                           f" Case_Ignorable {t.has('Case_Ignorable', 0x3C2)}, lowercase {t.lower_of(0x3C2)}"))
    return out


def _fmt_list(xs):
    if xs and isinstance(xs[0], tuple):
        return "[" + ", ".join(f"{_hex(cp)}→{' '.join(_hex(x) for x in low)}" for cp, low in xs) + "]"
    return "[" + " ".join(_hex(cp) for cp in xs) + "]"


def _fmt_map(pairs):
    return "{" + ", ".join(f"{_u(cp)}: {' '.join(_hex(x) for x in low)}" for cp, low in pairs) + "}"


def _fmt_counts(counter):
    return ", ".join(f"{k} {v}" for k, v in sorted(counter.items()))


# ── reading the extracts ──

def collect(root, rust_version):
    """A Run: every extract and README.md under root read and verified (`.extracts`: (file, what, differences) each,
    README.md last), the tables built and the assertions run (when every extract could be read), and every difference
    in `.problems`. Raises ValueError (unicode_of) for an MSRV it does not model; nothing else is raised for a
    difference."""
    version = unicode_of(rust_version)
    ucd = pathlib.Path(root) / UCD_REL
    problems, extracts = [], []
    sections = {}
    for sec in SECTIONS:
        before = len(problems)
        got = read_section(sec, ucd, problems)
        sections[sec.prop] = got
        what = (f"{sec.prop}, {sec.source} lines {sec.first}–{sec.last}: {len(got['ranges'])} data lines, "
                f"{points(got['ranges'])} code points" if got else f"{sec.prop}: not read")
        extracts.append((sec.file, what, len(problems) - before))
    before = len(problems)
    special = read_special(ucd, problems)
    unc = sum(1 for r in special if not r.langs and not r.contexts) if special is not None else 0
    extracts.append((SPECIAL.file, f"{SPECIAL.source} whole: {len(special)} data rows, {unc} unconditional and "
                                   f"{len(special) - unc} conditional" if special is not None else "not read",
                     len(problems) - before))
    before = len(problems)
    simple = read_simple(ucd, problems)
    extracts.append((SIMPLE.file, f"{SIMPLE.source}'s field-13 rows: {len(simple)}" if simple is not None
                     else "not read", len(problems) - before))
    before = len(problems)
    readme = read_readme(ucd, problems)
    extracts.append((README, f"the provenance: {readme[0]} extract rows, {readme[1]} source sha256s" if readme
                     else "not read", len(problems) - before))
    expected = {README} | {e.file for e in EXTRACTS}
    if ucd.is_dir():
        for p in sorted(ucd.iterdir()):
            if p.name not in expected:
                problems.append(f"{UCD_REL}/{p.name}: not an extract this file records, nor README.md")
    else:
        problems.append(f"{UCD_REL}/ is not a directory under {root}")
    tables, asserts = None, []
    if special is not None and simple is not None and all(sections.values()):
        try:
            tables = build(sections, special, simple, version, rust_version)
        except ValueError as exc:
            problems.append(f"the lowercase table: {exc}")
    if tables is not None:
        asserts = assertions(tables)
        problems += [f"assertion ({n}): {text}" for n, ok, text in asserts if not ok]
    return Run(version, rust_version, extracts, tables, asserts, problems)


def spec_rust_version(root):
    """(the spec's MSRV, where the answer came from): package.rust-version of rustsrc's spec fact cargo_toml()
    (rust-old/Cargo.toml:5), from the record by default and from rust-old/ under BHAVA_SPEC=check (D17). spec_facts.py
    ends the process (SystemExit) where it refuses: at import for a BHAVA_SPEC other than unset or `check` (raised
    here as HostFailure), and at the read for a missing record or BHAVA_SPEC=check without rust-old/ (Refusal), so a
    caller of load() catching those two never sees the process end."""
    try:
        import rustsrc
        import spec_facts
    except (Exception, SystemExit) as exc:      # any import failure (ImportError, OSError, SyntaxError, …)
        raise HostFailure(f"rustsrc.py does not import ({type(exc).__name__}: {exc}); it loads MPFR through "
                          f"mpfr_ref.py, and spec_facts.py takes BHAVA_SPEC unset or `check`") from None
    try:
        rustsrc.set_root(root)
        toml = rustsrc.cargo_toml()
    except (KeyError, ValueError, OSError, SystemExit, spec_facts.SpecTextError) as exc:
        raise Refusal(f"the spec fact rustsrc.cargo_toml() cannot be read under {root}: {type(exc).__name__}: "
                      f"{exc}") from None
    rv = toml.get("package", {}).get("rust-version") if isinstance(toml, dict) else None
    if not isinstance(rv, str):
        raise Refusal(f"rustsrc.cargo_toml() has no package.rust-version: {rv!r}")
    return rv, spec_facts.source()


def load(root=None):
    """The verified Tables of the extracts under root (this tree by default) at the spec's Unicode version; UcdError
    on any difference (see the module docstring's interface)."""
    root = pathlib.Path(root) if root is not None else ROOT
    rust_version, _ = spec_rust_version(root)
    try:
        run = collect(root, rust_version)
    except ValueError as exc:
        raise Refusal(str(exc)) from None
    if run.problems:
        raise UcdError(run.problems)
    return run.tables


# ── the cross-checks (reported, never gating) ──

def _cyr_array(text, name, elem):
    """The values of `var <name>: <elem>[N] = { 0x…, … };` in Cyrius text, N of them; ValueError on another shape."""
    m = re.search(rf"^var {re.escape(name)}: {elem}\[(\d+)\] = \{{\n(.*?)\n\}};$", text, re.M | re.S | re.A)
    if not m:
        raise ValueError(f"no `var {name}: {elem}[N] = {{ … }};`")
    toks = [x.strip(" \n") for x in m[2].split(",")]
    if toks and toks[-1] == "":
        toks.pop()
    if not all(re.fullmatch(r"0x[0-9A-F]+", x, re.A) for x in toks):
        raise ValueError(f"{name} holds a value that is not uppercase hex")
    if len(toks) != int(m[1]):
        raise ValueError(f"{name} holds {len(toks)} values, not its {m[1]}")
    return [int(x, 16) for x in toks]


# The tags the cross-checks read (M0 part 3a): the releases whose files were checked at M0 part 2c.
SIBLING_TAGS = {"selah": "1.0.2", "bijli": "2.0.1"}
# Each file's sha256 at its tag (M0 part 3a): a tag is a name, and a name can move, so a file that is not the one
# checked is unverified, never compared (selah 1.0.2 = 56097404, bijli 2.0.1 = d34fec16).
SIBLING_SHA256 = {
    ("selah", "src/ai_data.cyr"): "f3f19b83d5e4d070c9041b37945c8b7276913b4de6b30c62e8cc571756c4722f",
    ("bijli", "src/touchstone_data.cyr"): "1606236d04ac9cf8291dd9b4543b50128924e0ec6d81d76b7233f5fdd4e6eb26",
}
# The self-test's synthetic siblings: plain directories read as they are, and its own pins. Never set elsewhere.
_SYNTHETIC = {"plain": False, "pins": None}


def git_env():
    """The environment every git call here runs in: the caller's, less every GIT_* variable (an inherited GIT_DIR or
    GIT_INDEX_FILE would point git at another repository), with no system or global configuration."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
    return env


def _sibling(siblings, name, rel):
    """(text, None) of a sibling's file at its SIBLING_TAGS tag (`git show refs/tags/<tag>:<file>`), held to its
    SIBLING_SHA256; or (None, why it is unverified): not checked out, not a git checkout, no such tag or file, or not
    the file that was checked. Only the self-test's synthetic siblings (_SYNTHETIC) are read from a plain directory."""
    base = pathlib.Path(siblings) / name
    if not base.is_dir():
        return None, f"unverified: {name} is not checked out beside this tree"
    if not (base / ".git").exists():
        if not _SYNTHETIC["plain"]:
            return None, f"unverified: {name} at {base} is not a git checkout (it is read at its tag only)"
        try:
            return (base / rel).read_text(encoding="utf-8"), None
        except (OSError, UnicodeDecodeError) as exc:
            return None, f"unverified: {name}'s {rel} cannot be read ({type(exc).__name__})"
    tag = SIBLING_TAGS[name]
    try:
        r = subprocess.run(["git", "-c", "core.hooksPath=" + os.devnull, "-C", str(base), "show",
                            f"refs/tags/{tag}:{rel}"], capture_output=True, timeout=60, env=git_env())
    except (OSError, subprocess.SubprocessError) as exc:
        return None, f"unverified: git cannot read {name}'s {tag}:{rel} ({type(exc).__name__})"
    if r.returncode != 0:
        why = r.stderr.decode("utf-8", "replace").strip().split("\n")[0][:120]
        return None, f"unverified: {name} has no tag {tag} holding {rel} ({why})"
    pins = SIBLING_SHA256 if _SYNTHETIC["pins"] is None else _SYNTHETIC["pins"]
    got = hashlib.sha256(r.stdout).hexdigest()
    if got != pins.get((name, rel)):
        return None, (f"unverified: {name}'s {tag}:{rel} is not the file that was checked (sha256 {got[:16]}…, "
                      f"recorded {str(pins.get((name, rel)))[:16]}…: the tag moved?)")
    try:
        return r.stdout.decode("utf-8"), None
    except UnicodeDecodeError:
        return None, f"unverified: {name}'s {tag}:{rel} is not UTF-8"


def _diff(mine, theirs):
    """(only in theirs, only in mine) of two range lists, as code point counts and their first few."""
    a, b = set(_expand(mine)), set(_expand(theirs))
    extra, missing = sorted(b - a), sorted(a - b)
    return (f"{len(extra)} code points only in theirs ({_fmt_list(extra[:6])}), {len(missing)} only in the "
            f"tables ({_fmt_list(missing[:6])})")


def xcheck_selah(t, siblings):
    """(status, text): selah's src/ai_data.cyr (rustc 1.100.0's char::is_alphanumeric) against Alphabetic ∪ N."""
    rel = "src/ai_data.cyr"
    text, why = _sibling(siblings, "selah", rel)
    if text is None:
        return "unverified", f"selah {rel}: {why}"
    try:
        head = re.search(r"^# Rust's char::is_alphanumeric \(Unicode (\S+), rustc (\S+)\) as (\d+) inclusive "
                         r"code-point ranges,$", text, re.M | re.A)
        n = re.search(r"^var _SL_ALNUM_N = (\d+);$", text, re.M | re.A)
        if not head or not n:
            raise ValueError("no header naming the Unicode version and rustc, or no _SL_ALNUM_N")
        lo, hi = _cyr_array(text, "_SL_ALNUM_LO", "u32"), _cyr_array(text, "_SL_ALNUM_HI", "u32")
        if not len(lo) == len(hi) == int(n[1]) == int(head[3]):
            raise ValueError("its counts disagree with one another")
        theirs = list(zip(lo, hi))
        if any(a > b for a, b in theirs) or merge(theirs) != theirs:
            raise ValueError("its ranges are not sorted, disjoint and merged")
    except ValueError as exc:
        return "unverified", f"selah {rel}: unverified, its shape is not the one modelled ({exc})"
    if head[1] != t.version or not head[2].startswith(t.rust_version + "."):
        return "unverified", f"selah {rel}: unverified, it records Unicode {head[1]}, rustc {head[2]}"
    mine = merge(t.ranges["Alphabetic"] + t.ranges["N"])
    what = f"selah {rel} (rustc {head[2]}'s char::is_alphanumeric, Unicode {head[1]}, {len(theirs)} ranges)"
    if mine == theirs:
        return "agrees", f"{what}: agrees with Alphabetic ∪ N, {len(mine)} ranges, {points(mine)} code points"
    return "DISAGREES", f"{what}: DISAGREES with Alphabetic ∪ N (not gating): {_diff(mine, theirs)}"


def xcheck_bijli(t, siblings):
    """(status, text): bijli's src/touchstone_data.cyr (rustc 1.100.0's char::is_whitespace) against White_Space."""
    rel = "src/touchstone_data.cyr"
    text, why = _sibling(siblings, "bijli", rel)
    if text is None:
        return "unverified", f"bijli {rel}: {why}"
    try:
        rustc = re.search(r"^# Computed by rustc (\S+) ", text, re.M | re.A)
        if not rustc or not re.search(r"^# _bj_ts_ws: char::is_whitespace, Unicode's White_Space, ascending\.$",
                                      text, re.M | re.A):
            raise ValueError("no header naming rustc and _bj_ts_ws")
        n = re.search(r"^const _BJ_TS_WS_N = (\d+);$", text, re.M | re.A)
        values = _cyr_array(text, "_bj_ts_ws", "i64")
        if not n or len(values) != int(n[1]) or values != sorted(set(values)):
            raise ValueError("_BJ_TS_WS_N or the order of _bj_ts_ws is not as modelled")
    except ValueError as exc:
        return "unverified", f"bijli {rel}: unverified, its shape is not the one modelled ({exc})"
    if not rustc[1].startswith(t.rust_version + "."):
        return "unverified", f"bijli {rel}: unverified, it records rustc {rustc[1]}"
    mine, theirs = t.ranges["White_Space"], merge((v, v) for v in values)
    what = f"bijli {rel} (rustc {rustc[1]}'s char::is_whitespace, {len(values)} code points)"
    if mine == theirs:
        return "agrees", f"{what}: agrees with White_Space"
    return "DISAGREES", f"{what}: DISAGREES with White_Space (not gating): {_diff(mine, theirs)}"


def xcheck_rust_header(t):
    """(status, text): RUST_HEADER, RUST_CASED and RUST_TO_LOWER against the tables less ASCII."""
    parts, bad = [], []
    for p, (cps, n) in RUST_HEADER.items():
        r = _clip(t.ranges[p], 0x80, 0x10FFFF)
        parts.append(f"{p} {points(r)} in {len(r)}")
        if (points(r), len(r)) != (cps, n):
            bad.append(f"{p}: {points(r)} code points in {len(r)} ranges, Rust's {cps} in {n}")
    cased = points(_clip(t.ranges["Cased"], 0x80, 0x10FFFF))
    parts.append(f"Cased {cased} = Lowercase + Uppercase + Lt")
    if cased != sum(RUST_CASED.values()):
        bad.append(f"Cased: {cased} code points, Rust's Lowercase + Uppercase + Lt {sum(RUST_CASED.values())}")
    low = sum(1 for cp in t.lower if cp >= 0x80)
    parts.append(f"to_lower {low}")
    if low != RUST_TO_LOWER:
        bad.append(f"to_lower: {low} code points, Rust's {RUST_TO_LOWER}")
    if bad:
        return "DISAGREES", "Rust 1.100's unicode_data.rs header DISAGREES (not gating): " + "; ".join(bad)
    return "agrees", "Rust 1.100's unicode_data.rs header (lines 2–15), less ASCII: agrees (" + ", ".join(parts) + ")"


# ── the modes ──

def _where(root):
    return "this tree" if pathlib.Path(root).resolve() == ROOT else str(root)


def _run(root, extra=()):
    """(Run, where the MSRV came from) for a mode, `extra` (the self-test's note, when it was incomplete) appended to
    its differences: Refusal for an unmodelled MSRV."""
    rust_version, source = spec_rust_version(root)
    try:
        run = collect(root, rust_version)
    except ValueError as exc:
        raise Refusal(str(exc)) from None
    return run._replace(problems=run.problems + list(extra)), source


def _summary(run, mode):
    """The summary line of a run with differences (and of every `--check`), under the mode's own name."""
    t = run.tables
    n = len(t.lower) if t else 0
    r = sum(len(t.ranges[p]) for p in TABLES) if t else 0
    return (f"gen_ucd {mode}: Unicode {run.version} (rust-version {run.rust_version}); {len(EXTRACTS)} extracts; "
            f"{n} lowercase entries, {r} ranges; {len(run.problems)} differences")


def check(root, extra=()):
    """`--check`: the extracts, the tables, the assertions and the cross-checks; 0 with no difference, else 1."""
    run, source = _run(root, extra)
    t = run.tables
    print(f"gen_ucd --check: Rust {run.rust_version}'s Unicode tables (Unicode {run.version}, RUST_UNICODE), from "
          f"{UCD_REL}/ in {_where(root)}; the spec's rust-version is rustsrc.cargo_toml()'s, from {source}")
    print()
    print("Extracts:")
    for label, what, k in run.extracts:
        print(f"- {label}: {what}; {'ok' if not k else f'REFUSED ({k} differences)'}")
    if t is None:
        print()
        print("The tables are not built: an extract could not be read.")
    else:
        print()
        print("Tables (sorted, merged, inclusive ranges; TABLES are src/ucd.cyr's at M1b):")
        for p in PROPS:
            r = t.ranges[p]
            mark = "" if p in TABLES else " (a part of N)"
            print(f"- {p}{mark}: {len(r)} ranges, {points(r)} code points, {t.data_lines[p]} data lines, up to "
                  f"{_u(r[-1][1]) if r else '-'}")
        multi = [cp for cp, low in t.lower.items() if len(low) > 1]
        print(f"- lower: {len(t.lower)} code points whose lowercase is not themselves, {len(multi)} of more than one "
              f"code point ({', '.join(f'{_u(cp)} → {_fmt_seq(t.lower[cp])}' for cp in multi)})")
        print()
        print("Assertions (each a difference when false):")
        for n, ok, text in run.asserts:
            print(f"- ({n}) {'ok' if ok else 'FALSE'}: {text}")
        print()
        print("Reported, never gating:")
        both = intersect(t.ranges["Cased"], t.ranges["Case_Ignorable"])
        print(f"- Cased ∩ Case_Ignorable: {points(both)} code points in {len(both)} ranges; Final_Sigma's context "
              f"skips Case_Ignorable first (alloc/src/str.rs:216–219), so none of them counts as cased")
        for status, text in (xcheck_rust_header(t), xcheck_selah(t, ROOT.parent), xcheck_bijli(t, ROOT.parent)):
            print(f"- {text}")
    if run.problems:
        print()
        for p in run.problems:
            print(f"DIFFERENCE {p}")
    print()
    print(_summary(run, "--check"))
    return 0 if not run.problems else 1


def _fmt_seq(low):
    return " ".join(_hex(x) for x in low)


def _runs(lower):
    """[(lo, hi, delta, step)]: the single-code-point entries of `lower` as runs of one delta (target − cp), each
    stepping by 1 or 2 (Rust's table generator's two strides), taken greedily in code point order."""
    out = []
    for cp, low in sorted(lower.items()):
        if len(low) != 1:
            continue
        d = low[0] - cp
        if out:
            lo, hi, rd, step = out[-1]
            if d == rd and ((step == 0 and cp - hi in (1, 2)) or (step and cp - hi == step)):
                out[-1] = (lo, cp, rd, step or cp - hi)
                continue
        out.append((cp, cp, d, 0))
    return out


def _bijli_bytes(n):
    """The bytes of n ranges in bijli's string-literal layout (bijli src/touchstone_data.cyr's _bj_ts_esc, its header
    lines 6–9): a newline, then each range as 12 uppercase hex digits (six a value), nine ranges to a line, the lines
    joined by newlines (none after the last), so range r starts at byte 1 + 109·(r / 9) + 12·(r % 9). For n ≥ 1 that
    is 1 + 12·n + ⌊(n − 1)/9⌋ (_bj_ts_esc itself: 916 ranges, 11,094 B); 1 for none."""
    return 1 + 12 * n + (n - 1) // 9 if n else 1


def stats_lines(t):
    """`--stats`' lines for tables t: each property's ranges and code points, the lowercase entries, and the bytes of
    each as i64 pairs (static data) and as hex text in a string literal (not static data; ADR 014, Consequences):
    8-hex text with no line breaks, 6-hex text in bijli's layout (_bijli_bytes)."""
    out = [f"gen_ucd --stats: Rust {t.rust_version}'s Unicode tables (Unicode {t.version}), the sizes M1b's encoding "
           f"decision needs (ADR 014, Consequences; P9 measures the bundle)", "",
           "| Table | Data lines | Ranges | Code points | Largest | i64 pairs (B) | 8-hex text (B) | 6-hex text (B) |",
           "|---|---|---|---|---|---|---|---|"]
    rows = [(p, t.data_lines[p], t.ranges[p]) for p in PROPS]
    rows.append(("Alphabetic ∪ N (is_alphanumeric in one table)", t.data_lines["Alphabetic"] + t.data_lines["N"],
                 merge(t.ranges["Alphabetic"] + t.ranges["N"])))
    for name, lines, r in rows:
        out.append(f"| {name}{'' if name not in PROPS or name in TABLES else ' (a part of N)'} | {lines} | {len(r)} "
                   f"| {points(r)} | {_u(r[-1][1])} | {16 * len(r)} | {16 * len(r)} | {_bijli_bytes(len(r))} |")
    total = sum(len(t.ranges[p]) for p in TABLES)
    six = sum(_bijli_bytes(len(t.ranges[p])) for p in TABLES)
    out.append(f"| TABLES ({', '.join(TABLES)}), each its own literal | | {total} | | | {16 * total} | {16 * total} "
               f"| {six} |")
    single = {cp: low for cp, low in t.lower.items() if len(low) == 1}
    multi = {cp: low for cp, low in t.lower.items() if len(low) > 1}
    mbytes = sum(8 * (1 + len(low)) for low in multi.values())
    runs = _runs(t.lower)
    top = max(max(low) for low in t.lower.values())
    out += ["", f"lower: {len(t.lower)} entries, keys {_u(min(t.lower))}..{_u(max(t.lower))}, the largest target "
                f"{_u(top)}; {len(single)} of one code point, {len(multi)} of more "
                f"({', '.join(f'{_u(cp)} → {_fmt_seq(low)}' for cp, low in sorted(multi.items()))}); "
                f"{sum(1 for cp in t.lower if cp >= 0x80)} at or above U+0080",
            f"- as (cp, lowercase) i64 pairs: {16 * len(single)} B, and {mbytes} B for the longer ones as "
            f"(cp, lowercase…) i64s; as 8-hex text the same, {16 * len(single)} + {mbytes} B; as 6-hex text in "
            f"bijli's layout, a pair where it has a range, {_bijli_bytes(len(single))} B, and "
            f"{6 * sum(1 + len(low) for low in multi.values())} B for the longer ones (six digits a value)",
            f"- as runs of one delta stepping by 1 or 2 (lo, hi, delta, step): {len(runs)} runs, {32 * len(runs)} B "
            f"as i64s, {32 * len(runs)} B as 8-hex text; {sum(1 for r in runs if r[0] >= 0x80)} runs at or above "
            f"U+0080",
            "",
            "8-hex text writes each value as eight hex digits (16 B a range, as an i64 pair), with no line breaks; "
            "6-hex text is bijli's layout (src/touchstone_data.cyr's _bj_ts_esc: a newline, then each range as 12 "
            "hex digits, six a value, nine ranges to a line: 1 + 12·n + ⌊(n − 1)/9⌋ B for n ranges; every value "
            "here is at most U+10FFFF). An i64 array is static data, counted toward the compiler's advisory; a "
            "string literal is not (ADR 014, Consequences).",
            f"gen_ucd --stats: Unicode {t.version} (rust-version {t.rust_version}); {total} ranges in "
            f"{len(TABLES)} tables, {16 * total} B as i64 pairs; {len(t.lower)} lowercase entries, {len(runs)} delta "
            f"runs"]
    return out


def stats(root, extra=()):
    run, _ = _run(root, extra)
    if run.problems:
        for p in run.problems:
            print(f"DIFFERENCE {p}")
        print(_summary(run, "--stats"))
        return 1
    print("\n".join(stats_lines(run.tables)))
    return 0


def dump_text(t):
    """The tables as canonical text: a header, then each of PROPS's ranges, then `lower`, one entry a line."""
    out = [f"# gen_ucd --dump: Rust {t.rust_version}'s Unicode tables (Unicode {t.version}), from {UCD_REL}/ "
           f"(ADR 014).",
           "# One entry a line: `<property> <first>..<last>` (a code point alone when first = last), each property's",
           "# sorted, merged, inclusive ranges; then `lower <cp> <lowercase…>` for every code point whose lowercase",
           "# (Rust's conversions::to_lower) is not itself. Code points in uppercase hex, at least four digits."]
    for p in PROPS:
        r = t.ranges[p]
        out.append(f"# {p}: {len(r)} ranges, {points(r)} code points")
        out += [f"{p} {_rng(lo, hi)}" for lo, hi in r]
    out.append(f"# lower: {len(t.lower)} entries")
    out += [f"lower {_hex(cp)} {_fmt_seq(t.lower[cp])}" for cp in sorted(t.lower)]
    return "\n".join(out) + "\n"


# Where `--dump` never writes, under the root and under this tree: src/ (src/ucd.cyr is M1b's `--write`), lib/ (the
# vendored stdlib), rust-old/ (the frozen spec) and scripts/ (the tools, the record, the extracts).
DUMP_NEVER = ("src", "lib", "rust-old", "scripts")
DUMP_MARK = b"# gen_ucd --dump:"     # the first bytes of every dump (dump_text)


def dump_refused(path, root):
    """Why `--dump` must not write `path`, or None: never inside DUMP_NEVER's directories of the root or of this tree
    (the path resolved, symbolic links followed), never a directory or another file that is not a regular one, never
    a path whose directory does not exist, and never over an existing file that is not an earlier dump (DUMP_MARK)."""
    p = pathlib.Path(path).resolve()
    for base in sorted({(pathlib.Path(r) / d).resolve() for r in (root, ROOT) for d in DUMP_NEVER}):
        if p == base or base in p.parents:
            return (f"{path} is inside {base}: --dump writes review text, never into "
                    f"{', '.join(d + '/' for d in DUMP_NEVER)}")
    if p.is_dir():
        return f"{path} is a directory"
    if not p.parent.is_dir():
        return f"{path}: its directory {p.parent} does not exist"
    if p.exists() and not p.is_file():
        return f"{path} is not a regular file"
    if p.is_file():
        try:
            with open(p, "rb") as f:
                head = f.read(len(DUMP_MARK))
        except OSError as exc:
            return f"{path} exists and cannot be read ({type(exc).__name__}): --dump overwrites only an earlier dump"
        if head != DUMP_MARK:
            return (f"{path} exists and is not an earlier dump (its first line does not start "
                    f"`{DUMP_MARK.decode()}`): --dump overwrites only an earlier dump")
    return None


def _write_dump(path, text):
    """Write the dump; None, or why it could not be written (an OSError's text)."""
    try:
        pathlib.Path(path).write_bytes(text.encode("utf-8"))
    except OSError as exc:
        return f"cannot write {path}: {type(exc).__name__}: {exc.strerror or exc}"
    return None


def dump(path, root, extra=()):
    why = dump_refused(path, root)
    if why:
        print(f"gen_ucd --dump: {why}", file=sys.stderr)
        return 2
    run, _ = _run(root, extra)
    if run.problems:
        for p in run.problems:
            print(f"DIFFERENCE {p}")
        print(_summary(run, "--dump"))
        return 1
    text = dump_text(run.tables)
    why = _write_dump(path, text)
    if why:
        print(f"gen_ucd --dump: {why}", file=sys.stderr)
        return 2
    t = run.tables
    print(f"gen_ucd --dump: wrote {path}: {text.count(chr(10))} lines, {sum(len(r) for r in t.ranges.values())} "
          f"ranges in {len(PROPS)} properties and {len(t.lower)} lowercase entries (Unicode {t.version})")
    return 0


# ── the self-test ──

def _sub(ucd, name, old, new):
    """Replace the first `old` in an extract copy by `new` (the self-test's tampering); the text must be there."""
    p = ucd / name
    raw = p.read_bytes()
    if old not in raw:
        raise AssertionError(f"self-test: the tamper text {old!r} is not in {name}")
    p.write_bytes(raw.replace(old, new, 1))


def _drop_line(ucd, name, start):
    """Remove the first line of an extract copy that starts with `start`."""
    p = ucd / name
    raw = p.read_bytes()
    lines = raw.split(b"\n")
    for i, line in enumerate(lines):
        if line.startswith(start):
            del lines[i]
            p.write_bytes(b"\n".join(lines))
            return
    raise AssertionError(f"self-test: no line of {name} starts with {start!r}")


def _dup_line(ucd, name, start):
    """Repeat the first line of an extract copy that starts with `start`, right after it."""
    p = ucd / name
    lines = p.read_bytes().split(b"\n")
    i = next(k for k, x in enumerate(lines) if x.startswith(start))
    p.write_bytes(b"\n".join(lines[:i + 1] + lines[i:]))


def _swap_lines(ucd, name, a, b):
    p = ucd / name
    lines = p.read_bytes().split(b"\n")
    i = next(k for k, x in enumerate(lines) if x.startswith(a))
    j = next(k for k, x in enumerate(lines) if x.startswith(b))
    lines[i], lines[j] = lines[j], lines[i]
    p.write_bytes(b"\n".join(lines))


# (what, edit(ucd), the substrings the problems must hold): each tampered copy must be refused for its own reason.
TAMPERS = (
    ("a code point moved, its counts unchanged", lambda u: _sub(u, "Cased-18.0.0.txt", b"\n00AA          ; Cased",
                                                                b"\n00AB          ; Cased"),
     ("Cased-18.0.0.txt: sha256 of the file is",)),
    ("a name changed", lambda u: _sub(u, "Cased-18.0.0.txt", b"FEMININE ORDINAL INDICATOR",
                                      b"FEMININE ORDINAL INDICATOX"),
     ("Cased-18.0.0.txt: sha256 of the file is",)),
    ("a range widened", lambda u: _sub(u, "Alphabetic-18.0.0.txt", b"0041..005A    ; Alphabetic",
                                       b"0041..005B    ; Alphabetic"),
     ("sha256 of the file", "does not parse (its comment's [26] is not the range's 27 code points)",
      "1219 data lines and 160228 code points")),
    ("a data line dropped", lambda u: _drop_line(u, "Nl-18.0.0.txt", b"3007 "),
     ("its section has 18 lines; source lines 3450–3468 are 19", "is not its data lines' sum, 561",
      "14 data lines and 561 code points")),
    ("a wrong total", lambda u: _sub(u, "No-18.0.0.txt", b"# Total code points: 915", b"# Total code points: 916"),
     ("`# Total code points: 916` is not its data lines' sum, 915", "is not the recorded 915")),
    ("a wrong source sha256", lambda u: _sub(u, "Nd-18.0.0.txt", b"file: d6b151d2", b"file: d6b151d3"),
     ("Nd-18.0.0.txt: line 12 does not name the source's sha256",)),
    ("CRLF line ends", lambda u: (u / "WhiteSpace-18.0.0.txt").write_bytes(
        (u / "WhiteSpace-18.0.0.txt").read_bytes().replace(b"\n", b"\r\n")),
     ("WhiteSpace-18.0.0.txt: has a CR (line 1)",)),
    ("'unchanged' dropped", lambda u: _sub(u, "Alphabetic-18.0.0.txt", b"# unchanged. Source:", b"# edited. Source:"),
     ("do not say the section is unchanged",)),
    ("another source URL", lambda u: _sub(u, "CaseIgnorable-18.0.0.txt", b"/Public/18.0.0/ucd/",
                                          b"/Public/17.0.0/ucd/"),
     ("do not name the source https://www.unicode.org/Public/18.0.0/ucd/DerivedCoreProperties.txt",)),
    ("other lines named", lambda u: _sub(u, "Cased-18.0.0.txt", "lines 2900–3085".encode(), "lines 2900–3086".encode()),
     ("do not name the lines 2900–3085",)),
    ("a byte-order mark", lambda u: (u / "Nl-18.0.0.txt").write_bytes(b"\xef\xbb\xbf" + (u / "Nl-18.0.0.txt")
                                                                      .read_bytes()),
     ("Nl-18.0.0.txt: starts with a byte-order mark",)),
    ("a missing extract", lambda u: (u / "No-18.0.0.txt").unlink(), ("No-18.0.0.txt: cannot be read",)),
    ("an extra file", lambda u: (u / "Extra-18.0.0.txt").write_bytes(b"#\n"),
     ("Extra-18.0.0.txt: not an extract this file records",)),
    ("lowercase hex", lambda u: _sub(u, "Cased-18.0.0.txt", b"0041..005A    ; Cased", b"0041..005a    ; Cased"),
     ("does not parse (not of the form",)),
    ("lines out of order", lambda u: _swap_lines(u, "WhiteSpace-18.0.0.txt", b"0020 ", b"0085 "),
     ("does not ascend past",)),
    ("the copyright lines", lambda u: _sub(u, "Nd-18.0.0.txt", "# © 2026".encode(), "# © 2025".encode()),
     ("lines 3–8 are not the source's copyright",)),
    ("SpecialCasing's U+0130 row", lambda u: _sub(u, "SpecialCasing-18.0.0.txt", b"0130; 0069 0307;",
                                                  b"0130; 0069 0308;"),
     ("SpecialCasing-18.0.0.txt: sha256 of the file is", "assertion (1)")),
    ("SpecialCasing's Final_Sigma row dropped", lambda u: _drop_line(u, "SpecialCasing-18.0.0.txt", b"03A3; 03C2;"),
     ("119 data rows", "assertion (2)", "assertion (8)")),
    ("an unknown condition", lambda u: _sub(u, "SpecialCasing-18.0.0.txt", b"; Final_Sigma;", b"; Final_Sigmax;"),
     ("neither a language ID nor a casing context", "assertion (2)")),
    ("a UnicodeData row dropped", lambda u: _drop_line(u, "UnicodeDataLower-18.0.0.txt", b"0041;"),
     ("1507 rows; its header states 1508", "assertion (4)")),
    ("a simple mapping changed", lambda u: _sub(u, "UnicodeDataLower-18.0.0.txt", b";;;;0061;", b";;;;0062;"),
     ("UnicodeDataLower-18.0.0.txt: sha256 of the file is", "assertion (4)", "assertion (5)")),
    ("README.md's counts and SpecialCasing's sha256", lambda u: (
        _sub(u, README, b"| 11 ranges, 25 code points |", b"| 12 ranges, 26 code points |"),
        _sub(u, README, b"sha256 `8538dea5", b"sha256 `f538dea5"),
        _sub(u, README, b"| `SpecialCasing.txt` | `8538dea5", b"| `SpecialCasing.txt` | `f538dea5")),
     ("WhiteSpace-18.0.0.txt's counts cell is '12 ranges, 26 code points', not the recorded "
      "'11 ranges, 25 code points'",
      "SpecialCasing-18.0.0.txt's counts cell is", "SpecialCasing.txt's sha256 cell is '`f538dea5")),
    ("README.md's line range", lambda u: _sub(u, README, "| 3089–3620 |".encode(), "| 3089–3621 |".encode()),
     ("CaseIgnorable-18.0.0.txt's lines cell is '3089–3621'",)),
    ("README.md's source URL", lambda u: _sub(u, README, "Public/18.0.0/ucd/…".encode(),
                                              "Public/17.0.0/ucd/…".encode()),
     ("README.md: has no table header '| File | Source (`https://www.unicode.org/Public/18.0.0/ucd/",)),
    ("README.md's row duplicated", lambda u: _dup_line(u, README, b"| `Nl-18.0.0.txt` |"),
     ("README.md: 2 table rows for Nl-18.0.0.txt, not one",)),
    ("README.md's row of another file", lambda u: _sub(u, README, b"\n| `PropList.txt` |",
                                                       b"\n| `Extra.txt` | x |\n| `PropList.txt` |"),
     ("is a table row naming neither an extract nor a source this file records: '| `Extra.txt` | x |'",)),
    ("README.md's row dropped", lambda u: _drop_line(u, README, b"| `PropList.txt` |"),
     ("README.md: 0 table rows for PropList.txt, not one",)),
    ("README.md missing", lambda u: (u / README).unlink(), ("README.md: cannot be read (FileNotFoundError",)),
    ("README.md emptied", lambda u: (u / README).write_bytes(b""),
     ("README.md: does not end in a line feed", "README.md: has no table header",
      "README.md: 0 table rows for WhiteSpace-18.0.0.txt, not one")),
    ("README.md a directory", lambda u: ((u / README).unlink(), (u / README).mkdir()),
     ("README.md: cannot be read (not a regular file)",)),
)


def _selah_text(ranges, rustc="1.100.0", unicode="18.0.0"):
    """A file in selah's src/ai_data.cyr form, for the cross-check's self-test."""
    def arr(name, xs):
        return f"var {name}: u32[{len(xs)}] = {{\n    " + ", ".join(f"0x{x:X}" for x in xs) + ",\n};\n"
    return (f"# ai_data.cyr — GENERATED\n# Rust's char::is_alphanumeric (Unicode {unicode}, rustc {rustc}) as "
            f"{len(ranges)} inclusive code-point ranges,\n# sorted.\n\nvar _SL_ALNUM_N = {len(ranges)};\n\n"
            + arr("_SL_ALNUM_LO", [a for a, _ in ranges]) + "\n" + arr("_SL_ALNUM_HI", [b for _, b in ranges]))


def _bijli_text(values, rustc="1.100.0"):
    return (f"# bijli\n#\n# _bj_ts_ws: char::is_whitespace, Unicode's White_Space, ascending.\n#\n"
            f"# Computed by rustc {rustc} (0ef1bc386 2026-11-09).\n\nconst _BJ_TS_WS_N = {len(values)};\n"
            f"var _bj_ts_ws: i64[{len(values)}] = {{\n    " + ", ".join(f"0x{v:X}" for v in values) + ",\n};\n")


def _header_tables():
    """Synthetic tables of exactly the sizes Rust's header states (RUST_HEADER, RUST_CASED's sum, RUST_TO_LOWER) less
    ASCII, each with an ASCII part too: xcheck_rust_header's logic, checked without this tree's data, since that
    comparison never gates."""
    ranges = {p: [] for p in PROPS}
    for p, (cps, n) in RUST_HEADER.items():
        last = 0x80 + 2 * (n - 1)
        ranges[p] = [(0x30, 0x39)] + [(0x80 + 2 * i, 0x80 + 2 * i) for i in range(n - 1)] + [(last, last + cps - n)]
    ranges["Cased"] = [(0x41, 0x5A), (0x100, 0x100 + sum(RUST_CASED.values()) - 1)]
    lower = {0x41: (0x61,)} | {0x80 + i: (0x61,) for i in range(RUST_TO_LOWER)}
    return Tables(ranges, lower, UNICODE, "1.100", {p: len(r) for p, r in ranges.items()}, [], {}, {})


def _spec_probe(how):
    """spec_rust_version(ROOT) with rustsrc and spec_facts replaced by stand-ins that end the process (SystemExit), as
    spec_facts.py does, at import (`how` 'import') or at the fact's read ('fact'), that fail to import otherwise
    ('broken': a SyntaxError), or that answer the fact ('answer').
    Returns the answer, or the class of what was raised (SystemExit when it escaped); sys.modules and sys.meta_path
    are restored."""
    import types
    names = ("rustsrc", "spec_facts")
    saved = {k: sys.modules.pop(k, None) for k in names}

    class Exits:
        @staticmethod
        def find_spec(name, path=None, target=None):
            if name in names and how == "broken":
                raise SyntaxError("unterminated string literal (the self-test's stand-in)")
            if name in names:
                raise SystemExit("BHAVA_SPEC='x': expected unset or 'check' (the self-test's stand-in)")
            return None

    if how in ("import", "broken"):
        sys.meta_path.insert(0, Exits)
    else:
        sf = types.ModuleType("spec_facts")
        sf.SpecTextError = type("SpecTextError", (RuntimeError,), {})
        sf.source = lambda: "the stand-in"
        rs = types.ModuleType("rustsrc")
        rs.set_root = lambda root: None

        def cargo_toml():
            if how == "fact":
                raise SystemExit("spec_facts: no record at x (the self-test's stand-in)")
            return {"package": {"rust-version": "1.100"}}

        rs.cargo_toml = cargo_toml
        sys.modules.update(rustsrc=rs, spec_facts=sf)
    try:
        return spec_rust_version(ROOT)
    except (Refusal, HostFailure, SystemExit, SyntaxError) as exc:
        return type(exc)
    finally:
        if Exits in sys.meta_path:
            sys.meta_path.remove(Exits)
        for k in names:
            sys.modules.pop(k, None)
            if saved[k] is not None:
                sys.modules[k] = saved[k]


def _tree_checks(root, ok, raises):
    """The self-test's checks of a tree's extracts (root/scripts/oracle/ucd, read in place, never copied first): when
    they read clean, the tables, the assertions on mutated tables, the dump and stats text, the cross-checks on
    synthetic siblings and the tampered copies, and [] is returned. When they do not, none of those runs and their
    differences are returned (main() then lets the mode report them); nothing is raised for them."""
    clean = collect(root, "1.100")
    if clean.problems:
        return clean.problems
    t = clean.tables
    ok(t is not None and [a[1] for a in clean.asserts] == [True] * 8, "eight assertions, all true")
    ok([t.data_lines[s.prop] for s in SECTIONS] == [s.data_lines for s in SECTIONS], "the data lines")
    ok(len(t.lower) == SIMPLE.rows, "every field-13 row is a lowercase entry, and no other code point is")
    ok(t.has("White_Space", 0x3000) and not t.has("White_Space", 0x3001) and t.has("White_Space", 0x9)
       and not t.has("White_Space", 0x8), "has(): the edges of White_Space")
    ok(t.has("N", 0x30) and t.has("N", 0x16EE) and t.has("N", 0xB2) and not t.has("N", 0x41), "has(): N")
    ok(t.has("Alphabetic", 0x3FC3F) and not t.has("Alphabetic", 0x3FC40) and not t.has("Alphabetic", 0),
       "has(): Alphabetic's last range")
    ok(t.lower_of(0x130) == (0x69, 0x307) and t.lower_of(0x41) == (0x61,) and t.lower_of(0x61) == (0x61,)
       and t.lower_of(0x10FFFF) == (0x10FFFF,), "lower_of()")
    for bad in (-1, 0xD800, 0xDFFF, 0x110000, "A", 1.0, True):
        raises(lambda bad=bad: t.lower_of(bad), f"lower_of() refuses {bad!r}")
        raises(lambda bad=bad: t.has("Cased", bad), f"has() refuses {bad!r}")
    raises(lambda: t.has("Lowercase", 0x41), "has() refuses a property not in PROPS")
    ok(t.ranges["N"] == merge(t.ranges["Nd"] + t.ranges["Nl"] + t.ranges["No"]), "N is Nd ∪ Nl ∪ No")
    ok(all(t.ranges[p] == merge(t.ranges[p]) for p in PROPS), "every table is sorted and merged")
    ok([e[0] for e in clean.extracts] == [e.file for e in EXTRACTS] + [README] and clean.extracts[-1][1]
       == f"the provenance: {len(EXTRACTS)} extract rows, {len(SOURCES)} source sha256s", "README.md is read last")

    # Each assertion refuses a table that breaks it, and only that one (or the ones it implies).
    def false_of(tables):
        return {k for k, good, _ in assertions(tables) if not good}

    def unconditional(r):
        return not r.langs and not r.contexts

    rng = dict(t.ranges)
    kept = t.replace(special=[r._replace(lower=(r.cp,)) if r.cp == 0x1F88 and unconditional(r) else r
                              for r in t.special])
    mutations = (
        ("a surrogate in White_Space", t.replace(ranges={**rng, "White_Space": merge(rng["White_Space"]
                                                                                   + [(0xD800, 0xD800)])}), {7}),
        ("a value past U+10FFFF", t.replace(ranges={**rng, "Nd": rng["Nd"] + [(0x110000, 0x110000)]}), {7}),
        ("a lowercase to U+0000", t.replace(lower={**t.lower, 0x2C00: (0,)}), {7}),
        ("a lowercase to a surrogate", t.replace(lower={**t.lower, 0x2C00: (0xDC00,)}), {7}),
        ("'a' lowercased", t.replace(lower={**t.lower, 0x61: (0x41,)}), {4, 5}),
        ("U+00D7 lowercased", t.replace(lower={**t.lower, 0xD7: (0xF7,)}), {5}),
        ("U+00B5 lowercased", t.replace(lower={**t.lower, 0xB5: (0x3BC,)}), {5}),
        ("U+00AA not Alphabetic is fine, U+0080 Alphabetic is not",
         t.replace(ranges={**rng, "Alphabetic": merge(rng["Alphabetic"] + [(0x80, 0x80)])}), {5}),
        ("U+00B1 in N", t.replace(ranges={**rng, "N": merge(rng["N"] + [(0xB1, 0xB1)])}), {5}),
        ("U+001F White_Space", t.replace(ranges={**rng, "White_Space": merge(rng["White_Space"]
                                                                             + [(0x1F, 0x1F)])}), {4, 5}),
        ("U+0084 White_Space", t.replace(ranges={**rng, "White_Space": merge(rng["White_Space"]
                                                                             + [(0x84, 0x84)])}), {5}),
        ("U+0022 Case_Ignorable", t.replace(ranges={**rng, "Case_Ignorable": merge(rng["Case_Ignorable"]
                                                                                   + [(0x22, 0x22)])}), {4}),
        ("a second long lowercase", t.replace(special=t.special + [parse_special_row(
            "1E9E; 0073 0073; 1E9E; 1E9E; # X", 999)], lower={**t.lower, 0x1E9E: (0x73, 0x73)}), {1, 3}),
        ("a lowercase of four", t.replace(lower={**t.lower, 0x130: (0x69, 0x307, 0x300, 0x301)}), {1, 2}),
        ("a language-free context row", t.replace(special=t.special + [parse_special_row(
            "0049; 0131; 0049; 0049; More_Above; # X", 999)]), {2}),
        ("a fourth language", t.replace(special=t.special + [parse_special_row(
            "0049; 0131; 0049; 0049; de; # X", 999)]), {2}),
        ("a second Final_Sigma row", t.replace(special=t.special + [parse_special_row(
            "1E9E; 00DF; 1E9E; 1E9E; Final_Sigma; # X", 999)]), {2}),
        ("a Final_Sigma row with a language", t.replace(special=t.special + [parse_special_row(
            "03A3; 03C2; 03A3; 03A3; el Final_Sigma; # X", 999)]), {2, 8}),
        ("an unconditional row off its simple mapping", t.replace(special=[
            r._replace(lower=(0x1F81,)) if r.cp == 0x1F88 and unconditional(r) else r for r in t.special]), {3}),
        ("an unconditional row that is the code point itself over field 13", kept, {3}),
        ("Cased's derivation removed", t.replace(comments={**t.comments, "Cased": [
            x for x in t.comments["Cased"] if x != CASED_DERIVATION[1]]}), {6}),
        ("Σ to ς", t.replace(lower={**t.lower, 0x3A3: (0x3C2,)}), {8}),
        ("ς Case_Ignorable", t.replace(ranges={**rng, "Case_Ignorable": merge(rng["Case_Ignorable"]
                                                                              + [(0x3C2, 0x3C2)])}), {8}),
    )
    for what, mutated, want in mutations:
        got = false_of(mutated)
        ok(got == want, f"the assertions on {what}: {sorted(got)} false, want {sorted(want)}")
    three = assertions(kept)[2][2]
    ok("the code point itself where field 13 maps it elsewhere" in three and "U+1F88" in three
       and "keeps field 13 (main.rs:218)" in three and "unlike the simple mapping" not in three,
       f"assertion (3) names the row where the two readings of the rule differ: {three}")
    ok(build_lower(t.simple, kept.special).get(0x1F88) == (t.simple[0x1F88],),
       "and the table keeps that row's field 13, as Rust's generator does")
    text = dump_text(t)
    ok(text == dump_text(t) and text.endswith("\n") and "\r" not in text, "dump_text is canonical")
    ok(text.encode("utf-8").startswith(DUMP_MARK), "a dump starts with DUMP_MARK, which --dump may overwrite")
    body = [x for x in text.split("\n")[:-1] if not x.startswith("#")]
    ok(len(body) == sum(len(r) for r in t.ranges.values()) + len(t.lower), "dump_text: one entry a line")
    ok("lower 0130 0069 0307" in body and "White_Space 0009..000D" in body and "Alphabetic 00AA" in body,
       "dump_text's entries")
    lines = stats_lines(t)
    ok(lines[-1].startswith("gen_ucd --stats: Unicode 18.0.0 (rust-version 1.100); 1564 ranges in 5 tables"),
       f"stats_lines' summary: {lines[-1]}")
    ws = len(t.ranges["White_Space"])
    ok(f"| White_Space | 11 | {ws} | 25 | U+3000 | {16 * ws} | {16 * ws} | {_bijli_bytes(ws)} |" in lines,
       "stats_lines: the 6-hex column is bijli's layout, line breaks included")

    # The cross-checks, on synthetic siblings: never a difference.
    with tempfile.TemporaryDirectory(prefix="gen_ucd-") as tmp:
        sib = pathlib.Path(tmp) / "siblings"
        alnum = merge(t.ranges["Alphabetic"] + t.ranges["N"])
        ok(xcheck_selah(t, sib)[0] == "unverified" and xcheck_bijli(t, sib)[0] == "unverified", "absent siblings")
        (sib / "selah" / "src").mkdir(parents=True)
        (sib / "bijli" / "src").mkdir(parents=True)
        (sib / "selah" / "src" / "ai_data.cyr").write_text(_selah_text(alnum), encoding="utf-8")
        ok(xcheck_selah(t, sib)[0] == "unverified", "a plain directory, no git checkout, is unverified")
        (sib / "selah" / "src" / "ai_data.cyr").unlink()
        _SYNTHETIC["plain"] = True
        try:
            ok(xcheck_selah(t, sib)[0] == "unverified", "a checkout without the file")
            selah, bijli = sib / "selah" / "src" / "ai_data.cyr", sib / "bijli" / "src" / "touchstone_data.cyr"
            wsp = _expand(t.ranges["White_Space"])
            for text, want in ((_selah_text(alnum), "agrees"),
                               (_selah_text(alnum[:-1] + [(alnum[-1][0], alnum[-1][1] + 1)]), "DISAGREES"),
                               (_selah_text(alnum, rustc="1.99.1"), "unverified"),
                               (_selah_text(alnum, unicode="17.0.0"), "unverified"),
                               (_selah_text(alnum).replace("_SL_ALNUM_N = 858", "_SL_ALNUM_N = 857"), "unverified"),
                               (_selah_text(alnum).replace("_SL_ALNUM_N = 858", "_SL_ALNUM_N = \u0668\u0665\u0668"),
                                "unverified"),
                               (_selah_text(alnum).replace("0x30,", "0x3g,", 1), "unverified")):
                selah.write_text(text, encoding="utf-8")
                got = xcheck_selah(t, sib)
                ok(got[0] == want, f"selah's cross-check: {want}: {got[1]}")
            for text, want in ((_bijli_text(wsp), "agrees"), (_bijli_text(wsp[:-1]), "DISAGREES"),
                               (_bijli_text(wsp, rustc="1.99.1"), "unverified"),
                               (_bijli_text(wsp).replace("_BJ_TS_WS_N = 25", "_BJ_TS_WS_N = 24"), "unverified"),
                               (_bijli_text(list(reversed(wsp))), "unverified")):
                bijli.write_text(text, encoding="utf-8")
                got = xcheck_bijli(t, sib)
                ok(got[0] == want, f"bijli's cross-check: {want}: {got[1]}")
            # A git checkout is read at its SIBLING_TAGS tag (refs/tags/ only), held to its pin, never its working
            # tree. Its git runs in git_env(), with no hooks and no signing, whatever the caller's environment holds.
            _SYNTHETIC["plain"] = False
            rel = "src/touchstone_data.cyr"
            g = ["git", "-C", str(sib / "bijli"), "-c", "user.name=gen_ucd", "-c", "user.email=gen_ucd@localhost",
                 "-c", "commit.gpgsign=false", "-c", "tag.gpgsign=false", "-c", "core.hooksPath=" + os.devnull]
            good, bad = _bijli_text(wsp), _bijli_text(wsp[:-1])
            _SYNTHETIC["pins"] = {("bijli", rel): hashlib.sha256(good.encode("utf-8")).hexdigest()}
            try:
                def git(*cmd):
                    subprocess.run(g + list(cmd), check=True, capture_output=True, timeout=60, env=git_env())
                bijli.write_text(good, encoding="utf-8")          # agrees: a fall-back to the working tree would show
                git("init", "-q")
                git("add", "-A")
                git("commit", "-q", "--no-verify", "-m", "x")
                got = xcheck_bijli(t, sib)
                ok(got[0] == "unverified", f"no tag: unverified, not the working tree: {got}")
                git("branch", SIBLING_TAGS["bijli"])                 # a branch with the tag's name is not the tag
                got = xcheck_bijli(t, sib)
                ok(got[0] == "unverified", f"a branch named as the tag: {got}")
                git("tag", SIBLING_TAGS["bijli"])
                bijli.write_text(bad, encoding="utf-8")           # the working tree disagrees; the tag agrees
                got = xcheck_bijli(t, sib)
                ok(got[0] == "agrees", f"read at the tag, not the working tree: {got}")
                _SYNTHETIC["pins"] = {("bijli", rel): "0" * 64}
                got = xcheck_bijli(t, sib)
                ok(got[0] == "unverified", f"a tag whose file is not the pinned one: {got}")
            except (OSError, subprocess.SubprocessError) as exc:
                ok(False, f"the pinned-tag check needs git: {type(exc).__name__}: {exc}")
        finally:
            _SYNTHETIC.update(plain=False, pins=None)

    # Tampered copies: each refused, for its own reason.
    for what, edit, want in TAMPERS:
        with tempfile.TemporaryDirectory(prefix="gen_ucd-") as tmp:
            ucd = pathlib.Path(tmp) / UCD_REL
            try:
                shutil.copytree(pathlib.Path(root) / UCD_REL, ucd)
            except OSError as exc:
                return [f"{UCD_REL}/ cannot be copied for the tampered copies ({type(exc).__name__}: {exc})"]
            edit(ucd)
            problems = collect(tmp, "1.100").problems
        ok(problems, f"tampered ({what}): refused")
        for w in want:
            ok(any(w in p for p in problems), f"tampered ({what}): no difference says {w!r}: {problems}")
    return []


def self_test():
    """The unit checks (parsers, merger, the lowercase rule, the version, the modes' guards and summary lines, the
    cross-checks' logic on synthetic tables, the spec fact's refusals), then this tree's extracts (_tree_checks).
    Returns (the number of checks, this tree's differences: [] when its extracts read clean and every check of them
    ran); AssertionError on the first check that fails."""
    n = 0

    def ok(cond, what):
        nonlocal n
        n += 1
        if not cond:
            raise AssertionError(what)

    def raises(fn, what, exc=ValueError):
        try:
            fn()
        except exc:
            ok(True, what)
            return
        ok(False, what + " did not raise")

    # The data-line parser.
    ok(parse_data_line("0041..005A    ; Alphabetic # L&  [26] LATIN CAPITAL LETTER A..LATIN CAPITAL LETTER Z",
                       "Alphabetic") == (0x41, 0x5A), "a range")
    ok(parse_data_line("00AA          ; Alphabetic # Lo       FEMININE ORDINAL INDICATOR", "Alphabetic")
       == (0xAA, 0xAA), "one code point")
    ok(parse_data_line("0030..0039    ; Nd #  [10] DIGIT ZERO..DIGIT NINE", "Nd") == (0x30, 0x39), "a range, no gc")
    ok(parse_data_line("3007          ; Nl #       IDEOGRAPHIC NUMBER ZERO", "Nl") == (0x3007, 0x3007), "no gc, one")
    ok(parse_data_line("3D000..3FC3F  ; Alphabetic # Lo [11328] SMALL SEAL CHARACTER-3D000..SMALL SEAL "
                       "CHARACTER-3FC3F", "Alphabetic") == (0x3D000, 0x3FC3F), "five hex digits")
    ok(parse_data_line("E0100..E01EF  ; Case_Ignorable # Mn [240] VARIATION SELECTOR-17..VARIATION SELECTOR-256",
                       "Case_Ignorable") == (0xE0100, 0xE01EF), "Case_Ignorable")
    for line, why in (
            ("0041..005a    ; Alphabetic # L&  [26] X", "lowercase hex"),
            ("041           ; Alphabetic # L&       X", "three hex digits"),
            ("1000000       ; Alphabetic # Lo       X", "seven hex digits"),
            ("0041..005A    ; Cased # L&  [26] X", "another property"),
            ("0041..005A    ; Alphabetic # L&       X", "a range without [n]"),
            ("0041          ; Alphabetic # L&   [1] X", "one code point with [n]"),
            ("0041..005A    ; Alphabetic # L&  [25] X", "a wrong [n]"),
            ("005A..0041    ; Alphabetic # L&  [26] X", "a descending range"),
            ("0041..0041    ; Alphabetic # L&   [1] X", "a one-point range"),
            ("0041..005A    ; Alphabetic", "no comment"),
            ("0041..005A    ; Alphabetic # ", "an empty comment"),
            ("0041..005A    ; Alphabetic # L&  [\uff12\uff16] X", "fullwidth digits in [n]"),
            ("0041..005A    ; Alphabetic # L&  [\u0662\u0666] X", "Arabic-Indic digits in [n]"),
            ("0041          ; Alphabetic # L&  [\u0661] X", "one code point with an [n] of Arabic-Indic digits")):
        raises(lambda line=line: parse_data_line(line, "Alphabetic"), f"the data-line parser refuses {why}")
    ok(TOTAL.fullmatch("# Total code points: 25")[1] == "25" and TOTAL.fullmatch("# Total code points: \u0662\u0665")
       is None and DATE.fullmatch("# Date: \u0662025-01-01, 00:00:00 GMT") is None
       and SIMPLE_COUNT.fullmatch(_simple_head(SIMPLE.rows)[2].replace(str(SIMPLE.rows), "\u0661\u0665")) is None,
       "the totals, dates and counts are ASCII digits, whatever the host's Unicode data")

    # The merger and its kin.
    ok(merge([(5, 7), (1, 3), (4, 4)]) == [(1, 7)], "merge joins adjacent ranges")
    ok(merge([(1, 2), (4, 5)]) == [(1, 2), (4, 5)], "merge keeps a gap")
    ok(merge([(1, 5), (3, 8), (2, 2)]) == [(1, 8)], "merge joins overlaps")
    ok(merge([]) == [], "merge of nothing")
    raises(lambda: merge([(3, 2)]), "merge refuses a descending range")
    ok(intersect([(1, 10), (20, 30)], [(5, 25)]) == [(5, 10), (20, 25)], "intersect")
    ok(intersect([(1, 2)], [(3, 4)]) == [], "intersect of disjoint ranges")
    ok(points([(1, 1), (3, 5)]) == 4, "points")
    ok(_clip([(0, 0x7F), (0x80, 0x90)], 0x41, 0x85) == [(0x41, 0x7F), (0x80, 0x85)], "clip")
    ok(_runs({0x41: (0x61,), 0x42: (0x62,), 0x100: (0x101,), 0x102: (0x103,), 0x104: (0x106,)})
       == [(0x41, 0x42, 0x20, 1), (0x100, 0x102, 1, 2), (0x104, 0x104, 2, 0)], "delta runs")
    ok((_bijli_bytes(0), _bijli_bytes(1), _bijli_bytes(9), _bijli_bytes(10), _bijli_bytes(916))
       == (1, 13, 109, 122, 11094), "bijli's layout: a newline, nine ranges to a line (_bj_ts_esc: 916 in 11,094 B)")

    # SpecialCasing rows.
    r = parse_special_row("00DF; 00DF; 0053 0073; 0053 0053; # LATIN SMALL LETTER SHARP S", 7)
    ok(r == SpecialRow(7, 0xDF, (0xDF,), (0x53, 0x73), (0x53, 0x53), (), ()), "an unconditional row")
    r = parse_special_row("03A3; 03C2; 03A3; 03A3; Final_Sigma; # GREEK CAPITAL LETTER SIGMA", 1)
    ok(r.contexts == ("Final_Sigma",) and not r.langs and r.lower == (0x3C2,), "Final_Sigma")
    r = parse_special_row("0307; ; 0307; 0307; tr After_I; # COMBINING DOT ABOVE", 1)
    ok(r.lower == () and r.langs == ("tr",) and r.contexts == ("After_I",), "an empty lowercase, a language")
    r = parse_special_row("0049; 0131; 0049; 0049; az Not_Before_Dot; # LATIN CAPITAL LETTER I", 1)
    ok(r.langs == ("az",) and r.contexts == ("Not_Before_Dot",), "a negated context")
    ok(parse_special_row("00DF; 00DF; 0053 0073; 0053 0053; # ß \u3000 «x»", 1).lower == (0xDF,),
       "anything at all in the comment")
    for line, why in (
            ("03A3; 03C2; 03A3; 03A3; Before_Space; # X", "an unknown context"),
            ("03A3; 03C2; 03A3; 03A3; Not_Foo; # X", "an unknown negated context"),
            ("03A3; 03C2; 03A3; # X", "three fields"),
            ("03A3; 03C2; 03A3; 03A3; tr; x; # X", "six fields"),
            ("03A3 0300; 03C2; 03A3; 03A3; # X", "two code points in its code field"),
            ("03A3; 03C2; 03A3; 03A3 # X", "no `;` before its comment"),
            ("03A3; 03C2; 03A3; 03A3;", "no comment"),
            ("03A3; 03c2; 03A3; 03A3; # X", "lowercase hex"),
            ("03A3; 03C2; 03A3; 03A3;  ; # X", "an empty condition list"),
            ("03A3; 03C2; 03A3; 03A3;\u3000Final_Sigma; # X", "U+3000 for a space"),
            ("03A3;\u00a003C2; 03A3; 03A3; # X", "a no-break space for a space"),
            ("0041;\x1f0061; 0041; 0041; # X", "U+001F for a space"),
            ("0041; 0061; 0041; 0041;\tFinal_Sigma; # X", "a tab for a space")):
        raises(lambda line=line: parse_special_row(line, 1), f"the SpecialCasing parser refuses {why}")

    # The lowercase table (Rust's generator's rule, main.rs:175–179, :211–220) and the version.
    rows = [parse_special_row("0130; 0069 0307; 0130; 0130; # I DOT", 1),
            parse_special_row("00DF; 00DF; 0053 0073; 0053 0053; # SHARP S", 2),
            parse_special_row("0049; 0131; 0049; 0049; tr Not_Before_Dot; # I", 3),
            parse_special_row("03A3; 03C2; 03A3; 03A3; Final_Sigma; # SIGMA", 4)]
    low = build_lower({0x41: 0x61, 0x49: 0x69, 0x130: 0x69, 0x3A3: 0x3C3, 0x1F88: 0x1F80}, rows)
    ok(low == {0x41: (0x61,), 0x49: (0x69,), 0x130: (0x69, 0x307), 0x3A3: (0x3C3,), 0x1F88: (0x1F80,)},
       "the lowercase: the unconditional row over field 13, the conditional rows ignored, identities dropped")
    same = [parse_special_row("1E9E; 1E9E; 1E9E; 1E9E; # X", 1)]
    ok(build_lower({0x1E9E: 0xDF}, same) == {0x1E9E: (0xDF,)},
       "an unconditional row that is the code point itself leaves field 13 standing (to_mapping, main.rs:218)")
    ok(build_lower({}, same) == {} and build_lower({0x1E9E: 0x1E9E}, []) == {},
       "nor is either the code point itself an entry (main.rs:176, :218)")
    raises(lambda: build_lower({}, rows[:1] + rows[:1]), "two unconditional rows of one code point")
    raises(lambda: build_lower({}, [parse_special_row("0041; ; 0041; 0041; # A", 1)]), "an empty unconditional row")
    ok(unicode_of("1.100") == "18.0.0", "1.100 is Unicode 18.0.0")
    for rv in ("1.101", "1.99", "1.100.0", ""):
        raises(lambda rv=rv: unicode_of(rv), f"an MSRV RUST_UNICODE does not name ({rv!r})")
    try:
        unicode_of("1.101")
        msg = ""
    except ValueError as exc:
        msg = str(exc)
    ok(msg.startswith("the spec's rust-version '1.101' is not in RUST_UNICODE"),
       f"unicode_of's refusal carries no `gen_ucd: ` of its own (main adds it): {msg!r}")

    # The spec fact: spec_facts.py's SystemExit becomes HostFailure at import, Refusal at the read.
    probes = {how: _spec_probe(how) for how in ("answer", "import", "fact", "broken")}
    ok(probes["answer"] == ("1.100", "the stand-in"), f"spec_rust_version reads package.rust-version: {probes}")
    ok(probes["import"] is HostFailure, f"spec_facts.py ending the process at import is HostFailure: {probes}")
    ok(probes["fact"] is Refusal, f"spec_facts.py ending the process at the fact's read is Refusal: {probes}")
    ok(probes["broken"] is HostFailure, f"any other import failure is HostFailure, never a traceback: {probes}")

    # Rust's header cross-check: its logic on synthetic tables, never this tree's (it never gates).
    h = _header_tables()
    ok(xcheck_rust_header(h)[0] == "agrees", f"tables of the header's sizes agree: {xcheck_rust_header(h)[1]}")
    ok(xcheck_rust_header(h.replace(ranges={**h.ranges, "White_Space": [(0x20, 0x20)] + h.ranges["White_Space"]},
                                    lower={**h.lower, 0x42: (0x62,)}))[0] == "agrees", "ASCII is left out")
    for what, mutated in (
            ("White_Space:", h.replace(ranges={**h.ranges, "White_Space": h.ranges["White_Space"]
                                               + [(0x10FFFF, 0x10FFFF)]})),
            ("Cased:", h.replace(ranges={**h.ranges, "Cased": h.ranges["Cased"][:-1]
                                         + [(h.ranges["Cased"][-1][0], h.ranges["Cased"][-1][1] - 1)]})),
            ("to_lower:", h.replace(lower={**h.lower, 0x10FFFF: (0x61,)}))):
        status, text = xcheck_rust_header(mutated)
        ok(status == "DISAGREES" and what in text and "(not gating)" in text, f"the header cross-check: {text}")

    # The modes' guards and summary lines.
    run = Run(UNICODE, "1.100", [], None, [], ["x"])
    ok(_summary(run, "--stats").startswith("gen_ucd --stats: Unicode 18.0.0 (rust-version 1.100); 9 extracts; ")
       and _summary(run, "--dump").startswith("gen_ucd --dump: ") and _summary(run, "--check").endswith(
           "; 1 differences"), "the summary line names its own mode")
    with tempfile.TemporaryDirectory(prefix="gen_ucd-") as tmp:
        base = pathlib.Path(tmp)
        other = base / "other.txt"
        other.write_bytes(b"keep\n")
        earlier = base / "earlier.txt"
        earlier.write_bytes(DUMP_MARK + b" an earlier dump\n")
        link = base / "link.txt"
        link.symlink_to(ROOT / "rust-old" / "Cargo.toml")
        for path, why in ((ROOT / "src" / "ucd.txt", "this tree's src/"), (base / "src" / "x", "the root's src/"),
                          (base / UCD_REL / "x.txt", "the root's extracts"),
                          (HERE / "ucd" / "x.txt", "this tree's extracts"),
                          (ROOT / "rust-old" / "Cargo.toml", "this tree's rust-old/"), (link, "a link into it"),
                          (base / "rust-old" / "new.txt", "the root's rust-old/"),
                          (HERE / "spec_facts.txt", "the record"),
                          (pathlib.Path(__file__), "this file"), (base / "scripts" / "x.txt", "the root's scripts/"),
                          (ROOT / "lib" / "x.cyr", "lib/"), (base, "a directory"), (other, "a file that is not a dump"),
                          (base / "absent" / "out.txt", "a directory that does not exist"),
                          (other / "out.txt", "a file for a directory")):
            ok(dump_refused(path, base), f"dump_refused refuses {why}")
        ok(dump_refused(earlier, base) is None and dump_refused(base / "new.txt", base) is None,
           "dump_refused takes a new file, or an earlier dump")
        ok(_write_dump(other / "out.txt", "x\n") and other.read_bytes() == b"keep\n", "a failed write is an answer")
        ok(_write_dump(base / "new.txt", "x\n") is None and (base / "new.txt").read_bytes() == b"x\n", "_write_dump")
    raises(lambda: _cyr_array("var _X: u32[2] = {\n    0x1,\n};\n", "_X", "u32"), "_cyr_array's count")
    ok(_cyr_array("var _X: u32[3] = {\n    0x1, 0x2,\n    0x3,\n};\n", "_X", "u32") == [1, 2, 3], "_cyr_array")

    # A tree whose extracts cannot be read: their differences, never a crash (main() lets the mode report them).
    with tempfile.TemporaryDirectory(prefix="gen_ucd-") as tmp:
        base = pathlib.Path(tmp)
        got = _tree_checks(base, ok, raises)
        ok(f"{UCD_REL}/ is not a directory under {base}" in got, f"a tree without {UCD_REL}/: {got[-2:]}")
        ucd = base / UCD_REL
        ucd.mkdir(parents=True)
        (ucd / "Nl-18.0.0.txt").symlink_to(base / "absent.txt")
        (ucd / README).mkdir()
        got = _tree_checks(base, ok, raises)
        ok(any(p.startswith("Nl-18.0.0.txt: cannot be read (FileNotFoundError") for p in got)
           and "README.md: cannot be read (not a regular file)" in got, f"an unreadable extract and README: {got}")

    tree = _tree_checks(ROOT, ok, raises)
    return n, tree


def main(argv):
    args = list(argv[1:])
    mode = "--check"
    if args and args[0] in ("--check", "--stats", "--dump", "--self-test"):
        mode = args.pop(0)
    path = args.pop(0) if mode == "--dump" and args else None
    if (mode == "--dump" and path is None) or (mode == "--self-test" and args) or len(args) > 1 \
            or any(a.startswith("--") for a in args):
        print(USAGE, file=sys.stderr)
        return 2
    try:
        checks, tree = self_test()
    except AssertionError as exc:
        print(f"gen_ucd: self-test FAILED: {exc}", file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"gen_ucd: self-test FAILED: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    if mode == "--self-test":
        if tree:
            print(f"gen_ucd: self-test FAILED: this tree's {UCD_REL}/ does not read clean ({len(tree)} differences), "
                  f"so the checks of its extracts did not run ({checks} checks ran):", file=sys.stderr)
            for p in tree:
                print(f"- {p}", file=sys.stderr)
            return 1
        print(f"gen_ucd: self-test passes ({checks} checks)")
        return 0
    root = pathlib.Path(args[0]) if args else ROOT
    if not root.is_dir():
        print(f"gen_ucd: {root} is not a directory\n{USAGE}", file=sys.stderr)
        return 2
    extra = []
    if tree:
        listed = ", each listed above" if root.resolve() == ROOT else ": " + "; ".join(tree)
        extra.append(f"self-test: this tree's {UCD_REL}/ does not read clean ({len(tree)} differences{listed}), so "
                     f"the self-test's checks of its extracts did not run")
    try:
        if mode == "--stats":
            return stats(root, extra)
        if mode == "--dump":
            return dump(path, root, extra)
        return check(root, extra)
    except Refusal as exc:
        print(f"gen_ucd: {exc}", file=sys.stderr)
        return 1
    except HostFailure as exc:
        print(f"gen_ucd: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
