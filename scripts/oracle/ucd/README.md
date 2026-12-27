# scripts/oracle/ucd — Unicode data the generators read

Extracts of the Unicode Character Database, version 18.0.0, committed so that `gen_ucd.py --check` needs no network
and gives the same result on every host ([ADR 014](../../../docs/adr/014-time-and-text.md), Text 1). Each section
extract keeps its source file's header (the copyright and the terms-of-use link,
https://www.unicode.org/terms_of_use.html) and names the source URL, the line range and the whole file's sha256.
`SpecialCasing-18.0.0.txt` is the whole file, byte for byte, so its provenance is here: a line added to it would change
its sha256. `UnicodeData.txt` has no header, so its extract opens with one of bhava's, which states the filter, the row
count, the URL, the sha256, and the copyright and terms-of-use lines the other 18.0.0 files carry.

A section runs from the line that names it (`# Derived Property: …` in `DerivedCoreProperties.txt`,
`# General_Category=…` in `extracted/DerivedGeneralCategory.txt`) through its `# Total code points: N` line,
unchanged. `PropList.txt` names no section, so White_Space's opens at its `# ====…` separator. A range is one data line
as the file lists it, a code point or a range; adjacent lines are not merged (jantu's count).

| File | Source (`https://www.unicode.org/Public/18.0.0/ucd/…`) | Lines | Counts | Read by |
|---|---|---|---|---|
| `WhiteSpace-18.0.0.txt` | the White_Space section of `PropList.txt` | 10–24 | 11 ranges, 25 code points | `gen_ucd.py` (`_bhv_is_ws`); `text_ref.py` (`split_whitespace`, `trim`); `rfc3339_ref.py` (the reader's whitespace) |
| `Alphabetic-18.0.0.txt` | the Alphabetic section of `DerivedCoreProperties.txt` | 267–1491 | 1,220 ranges, 160,254 code points | `gen_ucd.py` (`_bhv_is_alnum`); `text_ref.py` (`is_alphanumeric`) |
| `Cased-18.0.0.txt` | the Cased section of `DerivedCoreProperties.txt` | 2900–3085 | 180 ranges, 4,797 code points | `gen_ucd.py` and `text_ref.py` (Final_Sigma's context) |
| `CaseIgnorable-18.0.0.txt` | the Case_Ignorable section of `DerivedCoreProperties.txt` | 3089–3620 | 524 ranges, 2,890 code points | `gen_ucd.py` and `text_ref.py` (Final_Sigma's context) |
| `Nd-18.0.0.txt` | the General_Category=Decimal_Number section of `extracted/DerivedGeneralCategory.txt` | 3371–3446 | 72 ranges, 770 code points | `gen_ucd.py` (`_bhv_is_alnum`: Rust's `is_numeric` is general category N); `text_ref.py` (`is_alphanumeric`) |
| `Nl-18.0.0.txt` | the General_Category=Letter_Number section of `extracted/DerivedGeneralCategory.txt` | 3450–3468 | 15 ranges, 562 code points | as `Nd` |
| `No-18.0.0.txt` | the General_Category=Other_Number section of `extracted/DerivedGeneralCategory.txt` | 3472–3547 | 72 ranges, 915 code points | as `Nd` |
| `SpecialCasing-18.0.0.txt` | `SpecialCasing.txt`, the whole file, byte for byte | 1–294 | 294 lines (120 data rows), 17,422 bytes; sha256 `8538dea57c184f1ef3783885ea79677b10f6efa06423717157e63712f14d1ad2`, the source's | `gen_ucd.py` (the lowercase table's unconditional rows, and its checks of every row); `text_ref.py` (`to_lowercase`) |
| `UnicodeDataLower-18.0.0.txt` | every row of `UnicodeData.txt` whose field 13 (Simple_Lowercase_Mapping) is non-empty, unchanged and in source order | 1–41341, filtered | 1,508 rows | `gen_ucd.py` (the lowercase table's simple mapping); `text_ref.py` (`to_lowercase`) |

The sources' sha256s (whole files, as downloaded on 2026-12-07; the extracts name them too):

| Source | sha256 |
|---|---|
| `PropList.txt` | `f438f532e8737bb8a2702126cdf9c4af5e357c58c7acf9d9eb2fc7c1a1d955d6` |
| `DerivedCoreProperties.txt` | `09c928886a178fcafd93c29e4bd59073a058e5a100b716d425cb563ab50f68c9` |
| `extracted/DerivedGeneralCategory.txt` | `d6b151d2d40ee9b1876d26f417980f45ffae47b6055ccf7203cb31f07a030f94` |
| `SpecialCasing.txt` | `8538dea57c184f1ef3783885ea79677b10f6efa06423717157e63712f14d1ad2` |
| `UnicodeData.txt` | `0736451de439ae7baf1425136617da495e09ee5afbe6e394374db7009ea08950` |

Each extract was checked against its source on 2026-12-07: the section's lines byte-identical to the named range,
every data line of the property anywhere in the file present and no other, the `# Total code points` line equal to
the sum over the ranges, the field-13 rows every and only those of `UnicodeData.txt` in source order, and
`SpecialCasing-18.0.0.txt` byte-identical to its source. Every file is UTF-8 with LF line ends.

`gen_ucd.py --check` reads this file too: it must be here, a regular file, and its two tables must state exactly what
`gen_ucd.py` records (`readme_rows()`, `SOURCES`): the first table's header with the source URL, one row an extract
with its source, lines and counts (the last column, which tools read the file, is free text), and one row a source
with its sha256. Any other row naming a file, or a cell changed, is a difference.

Why it is here: 2.1.0's text goes through Rust 1.100's Unicode tables (`to_lowercase` with SpecialCasing and
Final_Sigma, `is_alphanumeric`, `split_whitespace`, `trim`), and Rust 1.100's Unicode version is 18.0.0:
`char::UNICODE_VERSION` (`library/core/src/char/methods.rs:110`) is `crate::unicode::UNICODE_VERSION`
(`library/core/src/unicode/mod.rs:40`), which `library/core/src/unicode/unicode_data.rs:148` sets to `(18, 0, 0)` at the
rust-lang/rust tag `1.100.0`, read as text. The spec's MSRV is 1.100 (`rust-old/Cargo.toml:5`). `src/text.cyr` reads the
stdlib's `lib/unicode`, which is Unicode 18.0.0 and has these properties and the full lowercase since cyrius 6.7.23; up
to 3.1.3 `src/ucd.cyr` held tables written from these extracts. The extracts stay as what the models here are built
from, so the golden rows and probe P5 hold `lib/unicode` to the Unicode files themselves. Python's `unicodedata` on the
build host is 16.0.0 and is never read.

To refresh for a new Unicode version: that is a change in behavior, with its own ADR and regenerated tables (ADR 014,
Consequences); 3.x stays on 18.0.0, the version of the frozen spec's Rust, so a refresh comes with a new MSRV whose
Unicode version is read off that Rust's `library/core/src/unicode/unicode_data.rs`. Every value below is recorded for
18.0.0 and changes with it; each tool refuses the new files until its own record is updated, after review:

1. The extracts: download the new version's five files and record their sha256s; replace each section extract (its
   name, its header, its section, the line range, URL and sha256 lines), the field-13 rows with their header's count,
   and `SpecialCasing` whole, each file named for the new version.
2. This file: both tables (`gen_ucd.py --check` holds them to its record), the version and URL in the prose, and the
   line count of `UnicodeData.txt` in the last row.
3. `gen_ucd.py`: `UNICODE`, `RUST_UNICODE` (the new MSRV and its Unicode version, with their provenance), `SOURCES`,
   `COMMON` (the copyright year), `SECTIONS` (files, line ranges, opening lines, counts, sha256s), `SPECIAL` (file,
   lines, bytes, rows, sha256), `SIMPLE` (file, rows, the source's line count, sha256), `CONTEXTS` if a casing context
   is new, and Rust's own header, `RUST_HEADER`, `RUST_CASED` and `RUST_TO_LOWER` (reported, never gating). Its
   assertions (1)–(8) are facts of 18.0.0 and may need the new version's own ADR. Its self-test's literals of
   18.0.0's data change too: `TAMPERS`' texts (such as `lines 2900–3085`, `1219 data lines and 160228 code points`,
   `1507 rows; its header states 1508`, `'11 ranges, 25 code points'`, `3089–3620`), the stats summary's
   `1564 ranges in 5 tables` and its White_Space row, the code points `has()` and `lower_of()` are checked at, and the
   mutated rows (U+1F88's unconditional row).
4. `text_ref.py`, the second model, with a reader of its own: `UNICODE_VERSION`, `UCD_URL`, `SOURCES`, `SECTIONS`,
   `SPECIAL_CASING`, `LOWER_ROWS`, the file names it reads, and its self-test's facts of Rust's tables
   (`unicode_data.rs`'s header counts and `white_space::lookup`, to_lower's 1,482 code points from U+00C0 to
   U+1E921, and the 330 code points both Cased and Case_Ignorable).
5. `rfc3339_ref.py`: `WHITE_SPACE_FILE` and `WHITE_SPACE_COUNTS`.
6. Run `gen_ucd.py --check`, `text_ref.py --self-test` and `rfc3339_ref.py --self-test`, then the parity rows and probe
   P5, which hold `lib/unicode`: the cyrius pin must vendor the same Unicode version.
