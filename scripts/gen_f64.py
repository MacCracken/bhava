#!/usr/bin/env python3
"""Generates bhava's f64 tier from its hand-written f32 tier (port plan D1, §4.1, §7; ADR 012 Decisions 3–6).

    python3 -I -B scripts/gen_f64.py .                 # write src/f64/<module>.cyr and tests/f64/<module>.<ext>
    python3 -I -B scripts/gen_f64.py . --check         # exit 1 when a source breaks the conventions or a twin is stale
    python3 -I -B scripts/gen_f64.py . --self-test     # the transform on a sample f32 module, against its f64 text
    python3 -I -B scripts/gen_f64.py . --build         # compile the f64 tier as [lib.f64] will take it, warning-free
    python3 -I -B scripts/gen_f64.py . --file IN OUT   # one f32-tier file to its f64 twin, rules checked (probe P11)

`.` is the repo root (the flags and the root may come in either order). --file takes a relative IN or OUT from the
root, not from the working directory (an absolute one as it is), and the twin's two-line header names IN by its path
from the root; its first line is 62 + len(basename(OUT)) + len(IN's path from the root) characters, and a header line
past cyrius lint's 120 is refused. Exit codes: 0 ok; 1 a check failed (a broken convention, a stale, missing or orphaned
twin, a module in no bundle, a self-test mismatch, a build with a warning, a --file header past 120); 2 a usage error
(a --file OUT that is its IN among them), an unreadable root, manifest or file, a file that cannot be written, or a
compile that fails or runs past COMPILE_TIMEOUT (always 2, whatever the compiler's own exit status). Output is
deterministic: files, lines and messages in sorted order. Stdlib only, plus `cyrius build` in --build; nothing here
runs Rust (ADR 008).

Why it exists. Cyrius 6.7.18's generics refuse `f32` as a type argument, a fn cannot return `: f32` and a const cannot
be `: f32` (ADR 012, Context), so one source cannot serve both precisions, and two hand-written tiers would drift
(ADR 012, Alternatives). Instead every f32-tier file follows CLAUDE.md's f32 conventions ("The two tiers"), and this
script rewrites it mechanically into the f64 tier (3.1.0, `bhv64_*`), refusing code outside the conventions instead of
guessing. It is sharira 2.1.1's scripts/gen_f64.py (jantu's before it; sharira's has the f64 islands bhava has too),
with bhava's names and these changes:
- string literals are data and are never rewritten (CLAUDE.md: text is byte for byte); a literal may run across lines;
- the checks are made on the code with every string blanked, so text inside a string is never refused;
- comments: every bhava name (`_bhv_`, `bhv_`, `Bhv`, a float `BHV_`) is renamed as in code, and the word `f32` is
  `f64` except in a file name or a path (`-f32-`, `/f32`, `f32/`), as sharira's;
- a type-aware check of each function (below), which neither sibling has: Cyrius 6.7.18 is silent on most of what it
  catches;
- module-level definitions must carry a name the transform renames, so `[lib.dual]` never meets a name twice;
- a line whose twin is wider than cyrius lint's 120 columns is refused (each rename adds 2), as is non-ASCII code;
- `--check` checks the conventions always, the freshness of every twin that exists (a module's twins all or none), and
  that each tier module and src/*_shared.cyr / *_data.cyr is in some `[lib…]` bundle; it requires a twin only for the
  modules in TWINS_REQUIRED (empty: ADR 012 Decision 3), and never writes the main.cyr block (gen.py's) or a bundle;
- `--build` compiles fresh transforms in build/gen-f64/, with the self-test sample, so it proves the island path and
  the shims before any module exists;
- each module's fuzz harness (`.fcyr`) is transformed with its suite and bench, and a `--file` mode (jantu's) serves
  probe P11.

The transform (ADR 012 Decision 4's table; each rule is a regular expression on a line's code, strings excepted):

| f32 tier (hand-written)                                  | f64 tier (generated)                                 |
|----------------------------------------------------------|------------------------------------------------------|
| `fn …(…): i64 {  # f32` (a one-line signature)           | `fn …(…): f64 {` (the marker dropped)                |
| `: f32`, `*f32`, `f32[N]`, `sizeof(f32)`                 | `: f64`, `*f64`, `f64[N]`, `sizeof(f64)`             |
| `f32_from(<decimal literal>)`, `f32_from(-<decimal>)`    | `<decimal literal>`, `-<decimal>`                    |
| `_bhv_cr_expf(` / `_bhv_cr_logf(` / `_bhv_cr_powf(`      | `_bhv64_cr_exp(` / `_bhv64_cr_log(` / `_bhv64_cr_pow(` |
| `_bhv_<name>`, `bhv_<name>`, `Bhv<Name>`                 | `_bhv64_<name>`, `bhv64_<name>`, `Bhv64<Name>`       |
| `_bhv_widen` / `_bhv_narrow` (Rust's `as f64` / `as f32`) | `_bhv64_widen` / `_bhv64_narrow` (the identities)   |
| `BHV_<NAME>`, a float constant (`var BHV_<NAME>: f32` in src/constants.cyr or a src/*_data.cyr) | `BHV64_<NAME>` |
| every other `BHV_*` (enum members, `BHV_ERR_*`, integer constants, `BHV_CMP_UNORDERED`) | kept      |
| a name a shared file defines with no f64 twin there (`_bhv_round_core`, a `_shared.cyr` enum and its helpers) | kept |
| `_bhv64_*`, `bhv64_*`, `Bhv64*`, `BHV64_*` (the f64 islands' primitives and constants) | kept       |
| a test's `include "src/<module>.cyr"` of a tier module   | `include "src/f64/<module>.cyr"`                     |

**The f64 islands.** 2.1.0 computes actr, curves, rhythm, circadian, the decay half-life, the bridges and a few smaller
sites in f64 (ADR 012, Context), so the f32 tier has f64 code. An island is written in f64 from the start and calls the
f64 tier's own names (`_bhv64_cr_pow`, `_bhv64_*` helpers, `BHV64_*` constants), which no rule renames, so it computes
the same binary64 values in both tiers. It meets f32 code only through `_bhv_widen` (`as f64`, `f64::from`) and
`_bhv_narrow` (`as f32`), which become the identities `_bhv64_widen` / `_bhv64_narrow` (ADR 012 Decision 6).

**The files.** A tier module is a `src/<name>.cyr` that is not shared. Shared, never transformed (ADR 012 Decision 5):
SHARED below (src/crmath_data.cyr, crmath.cyr, crf32.cyr, mathx.cyr and constants.cyr today; time, ucd, text, fmtf,
error, logging, json and owned as they land; src/main.cyr, whose include block is gen.py's), every generated
`src/<module>_data.cyr`, and every `src/<module>_shared.cyr`, a module's precision-free part (its enums, their codecs,
its field-name lists), which jantu and sharira keep the same way. Each tier module's `tests/<module>.tcyr`,
`.bcyr` and `.fcyr` are transformed into tests/f64/ (cyrius test, bench and fuzz descend into it). Never transformed:
the parity harness (tests/parity.tcyr, parity_core.cyr, parity_const.cyr, ulp.cyr: they replay both tiers' rows
themselves) and the scaffold's tests/bhava.tcyr, .bcyr and .fcyr (precision-free smoke, bench floor and fuzz entry).

**What it refuses** (each as `<file>:<line>: <what>`), in a tier module and in its suite, bench and fuzz harness:
- what the transform cannot carry: `f32_to` and every other `f32_*` builtin but `f32_from(<decimal>)`; an `f32v*`
  vector; `load32` / `store32`; a hex literal (float bit patterns are gen.py's, in src/constants.cyr); an `f32_from`
  of anything but a decimal literal (a narrowing is `_bhv_narrow`); a `_bhv_cr_*f` not called directly; an `# f32`
  marker off a one-line `fn …(…): i64 {` or `public fn …` signature; an exponent literal (none at the pin); an f32
  const (refused by the compiler too: a float constant is gen.py's typed global); a `#assert` (a size or value differs
  by tier); a tier module named like a shared test file (`bhava`, `parity`, `parity_core`, `parity_const`, `ulp`) or
  the self-test's `sample`;
- the text: a CR (a twin is written with LF, and a CR with no LF after it ends no line for Cyrius, so after a comment
  it hides the code that follows: measured); a non-ASCII character in code (a compile error outside strings and
  comments, a UTF-8 BOM included); a line whose twin would be wider than cyrius lint's 120 characters;
- names: a vendored internal (`_bhv_km_`, `_BHV_KM_`); a crf32.cyr internal (its fns but the `_bhv_cr_*f` /
  `_bhv64_cr_*` wrappers); a shared name the transform keeps as it is that holds or takes f32: a global of f32, *f32
  or an f32 array (a `BHV_` one outside src/constants.cyr and the _data.cyr files included), a struct with an f32
  field (or a field of such a struct), a fn whose parameter or return is either; a name of jantu's or sharira's tiers
  (their renaming is the bridges', M10: ADR 012 Decision 7);
- the conventions' accuracy rules: a stdlib transcendental (`f64_exp`, `f64_ln`, `f64_pow`, `f64_sin`, …: not correctly
  rounded, ADR 010) and `f64_min` / `f64_max` / `f64_round` (NaN and ties differ from Rust: the port's helpers);
- in a tier module only, a module-level definition both tiers would make: a `const` (declared twice is a compile
  error), an `enum` (defined once, D4), a `#define`, a `BHV_` / `_BHV_` global (a float constant is gen.py's), a name
  without `bhv_` / `_bhv_` / `Bhv`, an f64-tier name, a shared file's name, or a name whose twin a shared file defines;
- the type-aware check, per function, from the declared types of parameters, locals, globals, consts, enum members,
  struct fields and signatures. An expression has the type the compiler gives it: one operand's own, or, for a chain
  of + - * / at its top level, its first operand's (parentheses looked through, a deref `*p` and `p[i]` the element's).
  An operator's operands are its whole operands at the compiler's levels (`||`; `&&`; one comparison; + - & | ^;
  * / % << >> >>>; the unary prefixes), so the left operand of `<` in `a * f32_from(2.0) < b` is `a * f32_from(2.0)`
  and that of `+` in `a * 0.5 + c` is `a * 0.5`. A chain is typed by its last top-level operator: an integer after a
  bit operator, `%` or a shift; else its left operand's type when that is a float (a builtin's result an f32 or f64, a
  float literal an f64), an integer when both are. An untyped `var u = <init>;` is typed only as the compiler types
  it: a bare name's or a field's, f64 for a float const's or a `: f64` fn's call; anything else makes u an integer.
  It flags only what it can type:
  - a bare literal right of an f32 `+ - * / < > <= >= == != += -= *= /=`, an integer literal right of an f64 one
    (probe P1-04.40: the operator reads the literal's low 32 bits or its integer bits, and a comparison does not warn),
    and a float literal left of an f32 operand or an integer literal left of any float (the left operand types it);
  - an f32 and an f64 in one such operator; an integer (an i64 name, an integer const or enum member, an untyped local
    holding an integer literal, an integer chain such as `n * 2` or `n & 1`) and a float in one; a float deref `*p` as
    an operand (in the f64 tier `*p` of a `*f64` is an integer operand); the bits an `# f32` fn returns as any
    operator's operand, or bound untyped; f32_from's result as a comparison's whole left operand, alone, in
    parentheses or negated (compared as an integer: inside a chain it is a float operand), and any other builtin's
    (CLAUDE.md: bind it to a typed local first);
  - an f32 expression into an f64 variable, field, parameter or return (its bits are copied), an f64 into an f32 one (an
    implicit narrowing), a literal or an f64 returned by an `# f32` fn, an f32 returned by an unmarked fn, an f64 by a
    fn not declared `: f64`;
  - a bit operation or `%` on a float, a float's address into `load*` / `store*`, a float tested for truth (`!x`, an
    `if`, `while` or `for` condition, an operand of `&&` or `||`, each typed whole: `if (a * b)`, `n > 0 && -x`), and a
    float bound untyped where the compiler makes it an integer (`var u = -x;`, `var u = v[i];`, `var u = a * b;`, a
    literal, `f32_from` or a builtin's result).

**Measured at 6.7.18** (the forms the check relies on; each compiled and run, x86_64): `x < 0.5`, `x == 0.5`, `x < 1`,
`x < n` (n: i64), `x > K` (K an integer const), `(a + b) < 0.5` and `*v < 0.5` on f32 compile with no warning and
compare with the wrong value (the right operand's low 32 bits read as an f32); `f32_from(0.0) < g` is an integer
comparison (true for g = −1.0), and so are `(f32_from(0.5)) < x`, `-f32_from(0.5) < x`, `f(x) < y` for an `# f32` fn f,
and, silently, `n * 2 < x` and `n & 1 < x` (n: i64), while `a * f32_from(2.0) < b`, `a + f32_from(1.0) < b`,
`a - f32_from(1.0) >= b`, `f32_from(0.5) * a < b`, `(a * f32_from(2.0)) < b` and `d * f64_sqrt(e) < 1.0` compare floats;
every f64 builtin's result but f64_from's compares as its argument is typed: `f64_floor(d) < e`, `f64_floor(-1.5) < e`
and `-f64_sqrt(d) < e` compare floats, and on an untyped u `f64_floor(u) < e` compares integers, with a "mixes f64 and
integer" warning, as does each of the others, while f64_from's result is an f64 (`f64_from(n) < e` and `f64_from(u) < e`
compare floats); a float tested for truth tests its bits, a chain's too (−0.0 is true, with no warning): `if (a * b)`,
`while (a - b)`, a `for` condition `a * b`, `a * b && n > 0`, `n > 0 && a * b`, `n > 0 && -x`, `-x && n > 0` and
`return d * e || n`, while `n > 0 && a * b == f32_from(0.0)` compares floats; `*v += a` is integer arithmetic through a
`*f64` (with a warning) and exact through a `*f32`; the levels: `n & 2 == 2` is `(n & 2) == 2`, `a & b + c` is
`(a & b) + c`, `a + b << c` is `a + (b << c)`, `a % b * c` is `(a % b) * c` and `!a + b` is `(!a) + b`;
`var w: f64 = a * b;` (a, b: f32), a `: f64` fn returning `a * b` and an `# f32` fn returning `d * e` (f64) copy the
bits with no warning; `var u = x;` and `var u = p.joy;` keep the f32 type, `var u = K;` (a float const) is f64, and
`var u = -x;`, `(x)`, `v[i]`, `*v` and `f64_sqrt(d)` give an integer u; `*v` of a `*f32` is an f32 operand but `*v` of a
`*f64` an integer one (`*v < h` compares wrong, with a "mixes f64 and integer" warning), while `v[0]` is an f64; loads
(`var x: f64 = *v;`) and stores (`*v = y;`) through either are exact; a per-item `private fn` does not compile
(`public fn` does); a CRLF after a comment hides nothing, a lone CR does; cyrius lint counts characters.

**Not seen** (the check cannot type these; review them by hand): a literal byte size (`n * 4` for an f32, an
`alloc(n * 4)`, a raw `var buf[16]` reached through a `*f32`), which the twin keeps, so its buffers are half the size
an f64 needs (write `sizeof(f32)` and element-typed arrays); an untyped parameter or a call to an unmarked fn used as
a float, or one leading a chain (`u * n < x` is not typed); a lib/ fn's float result (lib/math.cyr's
`f64_lerp` and friends return `: i64`); a bridge bundle's modules, which --build lists but does not compile.

Integrity of the shared files (every mode but `--file`): each float constant `BHV_<NAME>: f32` has its
`BHV64_<NAME>: f64`; mathx.cyr defines the shims `_bhv_widen(x: f32): f64` and `_bhv_narrow(x: f64)` (`# f32`) and
their identities `_bhv64_widen` / `_bhv64_narrow`; each `_bhv_cr_<fn>f` of crf32.cyr has its `_bhv64_cr_<fn>`.

`--self-test` runs the transform on an embedded sample module (SAMPLE_F32, with its shared part SAMPLE_SHARED) that uses
every rule and accepted form, against its expected f64 text (SAMPLE_F64); the f64 text must be a fixpoint of the
transform; each refused form (REFUSED, as a module; SUITE_FORMS, as a suite) must give exactly its refusals, line by
line (and builtin-cmp's two f64 reasons as measured), and each accepted form (ACCEPTED) none; this checkout's shared
files must classify the sample's names as the expected text assumes; --file's header must be its text, within its width
rule; each DOCTORED shared file must give exactly its integrity problem; TREE_STEPS run --check and write mode on a
scratch tree under build/gen-f64/selftest/ (stale, CRLF, missing, orphaned and required twins, a module in no bundle, a
reserved name, a refused write), then FILE_STEPS run --file there from another directory (relative, absolute and dotted
paths, each twin file_header's text, then transform()'s, the width boundary, a refusal writing nothing, an OUT that is
its IN refused); and
build_status must read BUILD_OUTPUTS' canned compiler output. `--build` writes the sample, its twin and a fresh twin of
every tier module under build/gen-f64/ and compiles, through `cyrius build`, three programs: [lib] with the sample (the
f32 tier), [lib] with each of its tier modules replaced by its twin and the sample's twin ([lib.f64]), and both
([lib.dual]); each must compile with no warning (the core never prints the large static data advisory, CLAUDE.md). A
tier module that only another bundle takes (a bridge's, M10) is listed as not compiled there; one that no bundle takes
is refused.

UPSTREAM(L11): cyrius:docs/development/issues/2026-12-02-generics-refuse-f32-type-argument.md (jantu's, with sharira's
  section; open at 6.7.18)
  this script, src/f64/ and tests/f64/: retire them once generics take `f32`, fns return `: f32`
  (I/2026-11-15-f32-returns-consts-and-f16) and a constant or function can be chosen by the type argument, all at the
  pin (ADR 012, Alternatives); parity: both tiers' rows unchanged
"""
import os
import re
import subprocess
import sys

# ── the files ──

# Hand-written (or generated by their own script) for both tiers: never transformed (ADR 012 Decision 5; plan §4.1).
# Every src/<module>_data.cyr (gen.py's) and src/<module>_shared.cyr is shared too (shared_paths).
SHARED = ("constants", "crmath_data", "crmath", "crf32", "mathx",
          "time", "ucd", "text", "fmtf", "error", "logging", "json", "owned", "main")
# tests/ files that serve both tiers or neither: the parity harness and the scaffold's smoke test, bench and fuzz.
SHARED_TESTS = ("bhava", "parity", "parity_core", "parity_const", "ulp")
# A tier module may not take one of these names: its suite would be a shared file, or the self-test sample's name.
RESERVED_STEMS = SHARED_TESTS + ("sample",)
TEST_EXTS = (".tcyr", ".bcyr", ".fcyr")

# The tier modules whose twins `--check` requires to exist. ADR 012 Decision 3: as accepted, every twin is generated
# at M12 (plan §7), and a proposal awaiting the maintainer's confirmation generates each twin with its module from
# M1a. Until it is confirmed this stays empty, and `--check` holds the conventions and every twin that exists; list a
# module here when its twin is committed with it (at M12, every tier module).
TWINS_REQUIRED = frozenset()

# The siblings with a tiered f32 surface (ADR 012 Decision 7): how a bridge's twin renames their names is settled at
# M10, so until then any of their names in a tier file is refused rather than kept in the f64 tier.
SIBLING_TIERED = {"jantu": ("jnt", "Jnt", "JNT"), "sharira": ("shar", "Shar", "SHAR")}

BUILD_DIR = os.path.join("build", "gen-f64")
REGENERATE = "python3 -I -B scripts/gen_f64.py ."
HEADER = ("# {name}.cyr — bhava's f64 tier, GENERATED by scripts/gen_f64.py from src/{name}.cyr (the f32 tier).\n"
          "# Do not edit: change the f32 source or the transform. Regenerate: " + REGENERATE + "\n")
TEST_HEADER = ("# {name}{ext} — the f64 tier's {what}, GENERATED by scripts/gen_f64.py from tests/{name}{ext}.\n"
               "# Do not edit: change the f32 {what} or the transform. Regenerate: " + REGENERATE + "\n")
FILE_HEADER = ("# {name} — the f64 twin of {src}, GENERATED by scripts/gen_f64.py --file.\n"
               "# Do not edit: change the f32 source or the transform.\n")
WHAT = {".tcyr": "suite", ".bcyr": "bench", ".fcyr": "fuzz harness"}


class Refusal(Exception):
    """A root, manifest or file the script cannot read (exit 2)."""


def read_text(root, rel):
    """A file's text, read as bytes and decoded as UTF-8 (CRs kept, so the checks report them)."""
    try:
        with open(os.path.join(root, rel), "rb") as f:
            return f.read().decode("utf-8")
    except (OSError, UnicodeDecodeError) as err:
        raise Refusal(f"{rel}: {err}") from None


def write_bytes(path, text):
    """Writes text as UTF-8 bytes with LF line ends (never through a text-mode newline translation); a path with no
    directory part is written in the working directory, and a failed write is a Refusal (exit 2), never a traceback."""
    d = os.path.dirname(path)
    try:
        if d:
            os.makedirs(d, exist_ok=True)
        with open(path, "wb") as f:
            f.write(text.encode("utf-8"))
    except OSError as err:
        raise Refusal(f"cannot write {path}: {err}") from None


def read_bytes(path):
    """A file's bytes, or a Refusal (exit 2) when it cannot be read."""
    try:
        with open(path, "rb") as f:
            return f.read()
    except OSError as err:
        raise Refusal(f"cannot read {path}: {err}") from None


# ── lexing: code, strings and comments ──

CHAR_LIT = re.compile(r"'(?:\\.|[^'\\])'")
MASK = "\x02"   # stands for one string literal in a line's masked code (no regex here matches it)


def lex(text):
    """Per line, (segments, comment): segments are ("code", text) and ("str", text) pieces in order, a string with its
    quotes; comment is the text after the line's comment `#` outside a string, or None. A string literal may run past
    the end of a line (`\\` + LF keeps the LF), so the string state carries from line to line; a char literal such as
    '#' is code."""
    out = []
    in_str = False
    for line in text.split("\n"):
        segs, buf, comment = [], [], None
        kind = "str" if in_str else "code"
        i = 0
        while i < len(line):
            c = line[i]
            if kind == "str":
                if c == "\\":
                    buf.append(line[i:i + 2])
                    i += 2
                    continue
                buf.append(c)
                i += 1
                if c == '"':
                    segs.append(("str", "".join(buf)))
                    buf, kind = [], "code"
                continue
            m = CHAR_LIT.match(line, i) if c == "'" else None
            if m:
                buf.append(m.group(0))
                i = m.end()
                continue
            if c == '"':
                if buf:
                    segs.append(("code", "".join(buf)))
                buf, kind = [c], "str"
                i += 1
                continue
            if c == "#":
                comment = line[i + 1:]
                break
            buf.append(c)
            i += 1
        if buf:
            segs.append((kind, "".join(buf)))
        in_str = kind == "str"
        out.append((segs, comment))
    return out


def masked(segs):
    """(the line's code with each string replaced by MASK, the strings in order)."""
    return ("".join(t if k == "code" else MASK for k, t in segs), [t for k, t in segs if k == "str"])


def unmask(code, strings):
    """The inverse of masked: each MASK replaced by its string, in order."""
    parts = code.split(MASK)
    out = [parts[0]]
    for s, p in zip(strings, parts[1:]):
        out += [s, p]
    return "".join(out)


TOKEN = re.compile(r"""
    (?P<num>0[xX][0-9A-Fa-f_]+|0o[0-7_]+|\d[\d_]*(?:\.\d[\d_]*)?(?:[eE][+-]?\d+)?)
  | (?P<id>[A-Za-z_]\w*)
  | (?P<str>\x02|'(?:\\.|[^'\\])')
  | (?P<op>>>>=|>>>|<<=|>>=|==|!=|<=|>=|&&|\|\||<<|>>|\+=|-=|\*=|/=|%=|&=|\|=|\^=|->|=>|::|\.\.
           |\+\||-\||\*\||\+\?|-\?|\*\?|[-+*/%&|^~!<>=(){}\[\],;.:?@$])
""", re.X)


class Tok:
    __slots__ = ("line", "kind", "text")

    def __init__(self, line, kind, text):
        self.line, self.kind, self.text = line, kind, text


def tokens(lines):
    """The token stream of lex()'s lines (strings and char literals as one "str" token each, comments dropped), and
    the comment of each line by number (1-based)."""
    toks, comments = [], {}
    for n, (segs, comment) in enumerate(lines, 1):
        code, _ = masked(segs)
        comments[n] = comment
        for m in TOKEN.finditer(code):
            toks.append(Tok(n, m.lastgroup, m.group(0)))
    return toks, comments


def brackets(toks):
    """{index: matching index} for every (), [] and {} pair (an unmatched one maps to itself)."""
    pairs, stack = {}, []
    opener = {")": "(", "]": "[", "}": "{"}
    for i, t in enumerate(toks):
        if t.kind != "op":
            continue
        if t.text in "([{":
            stack.append(i)
        elif t.text in ")]}":
            j = len(stack) - 1
            while j >= 0 and toks[stack[j]].text != opener[t.text]:
                j -= 1
            if j < 0:
                pairs[i] = i
                continue
            o = stack[j]
            for u in stack[j + 1:]:  # openers this closer skips over are unmatched
                pairs[u] = u
            del stack[j:]
            pairs[o], pairs[i] = i, o
    for o in stack:
        pairs[o] = o
    return pairs


# ── names ──

BHAVA_NAME = re.compile(r"\b_?bhv_\w+|\bBhv[A-Z]\w*")
CR_CALL = re.compile(r"\b_bhv_cr_(\w+?)f\(")
FLOAT_CONST = re.compile(r"^var BHV_(\w+): f32(?:\[\d+\])? =", re.M)


def twin(name):
    """The f64 tier's name for an f32-tier or shared `_bhv_` / `bhv_` / `Bhv` name."""
    if name.startswith("_bhv_"):
        return "_bhv64_" + name[len("_bhv_"):]
    if name.startswith("Bhv"):
        return "Bhv64" + name[len("Bhv"):]
    return "bhv64_" + name[len("bhv_"):]


def is_f64_name(name):
    return name.startswith(("_bhv64_", "bhv64_", "Bhv64", "BHV64_", "_BHV64_"))


def shared_paths(root):
    """The shared files that exist, as repo-relative paths: SHARED, then every src/*_data.cyr and src/*_shared.cyr."""
    src = os.path.join(root, "src")
    names = [f"{n}.cyr" for n in SHARED]
    if os.path.isdir(src):
        names += sorted(f for f in os.listdir(src) if f.endswith(("_data.cyr", "_shared.cyr")) and f not in names)
    return [f"src/{n}" for n in names if os.path.isfile(os.path.join(src, n))]


def tier_modules(root):
    """The f32-tier modules (the files the transform rewrites), by name, sorted."""
    src = os.path.join(root, "src")
    shared = {os.path.basename(p)[:-4] for p in shared_paths(root)} | set(SHARED)
    return sorted(f[:-4] for f in os.listdir(src)
                  if f.endswith(".cyr") and os.path.isfile(os.path.join(src, f)) and f[:-4] not in shared)


# ── types: signatures, structs and globals ──

FLOAT_TYPES = ("f32", "f64")
INT_TYPES = {"i8", "i16", "i32", "i64", "u8", "u16", "u32", "u64", "bool", "usize", "isize"}
# Keywords: a name among them starts or ends no operand.
KEYWORDS = {"return", "if", "else", "while", "for", "var", "const", "fn", "loop", "do", "break", "continue", "match",
            "switch", "case", "default", "struct", "enum", "union", "impl", "trait", "dyn", "defer", "in", "include",
            "private", "public", "self"}
# The compiler's float builtins with an f64 result (cyrius 6.7.18's src/frontend: every "f64_*" name it knows, less
# f64_to and the f64_lt … f64_eq comparisons, which return integers). Measured at 6.7.18: the result is typed f64 as
# an operand of + - * /, and as a comparison's whole left operand it is typed as its argument is (`f64_floor(d) < e`
# compares floats, `f64_floor(u) < e` on an untyped u integers), but f64_from's, which is an f64 there too
# (`f64_from(u) < e` compares floats); an untyped `var u = f64_sqrt(d);` makes u an integer.
# f32_from's result is typed f32 in arithmetic and compared as an integer as a comparison's whole left operand:
# `f32_from(0.0) < g` is true for g = −1.0 (the module docstring, "Measured at 6.7.18").
F64_RESULT_BUILTINS = {"f64_from", "f64_sqrt", "f64_abs", "f64_ceil", "f64_floor", "f64_trunc", "f64_neg", "f64_add",
                       "f64_sub", "f64_mul", "f64_div", "f64_round", "f64_exp", "f64_exp2", "f64_ln", "f64_log2",
                       "f64_sin", "f64_cos", "f64_atan"}
# lib/math.cyr's fns on f64 bits (not builtins: untyped parameters, a `: i64` return, so their result is an untyped
# integer to the compiler, and the check does not type it); an f32 passed to one is still refused as a widening.
F64_ARG_LIBFNS = {"f64_min", "f64_max", "f64_clamp", "f64_lerp", "f64_sign", "f64_fract"}
F64_ARG_BUILTINS = (F64_RESULT_BUILTINS - {"f64_from"}) | {"f64_to", "f64_lt", "f64_gt", "f64_le", "f64_ge",
                                                         "f64_eq"} | F64_ARG_LIBFNS
BITS_BUILTINS = {"load8", "load16", "load64", "store8", "store16", "store64"}   # load32 / store32: refused outright


def parse_type(toks, i, stop):
    """(type, index after it) of the type at toks[i]: "f32", "f64", "*f32", "*f64", "A:f32" / "A:f64" (an element-typed
    array), "S:<Name>" / "*S:<Name>" (a struct or a pointer to one), "int", or "other"."""
    ptr = 0
    while i < stop and toks[i].text == "*":
        ptr += 1
        i += 1
    if i >= stop or toks[i].kind != "id":
        return "other", i
    base = toks[i].text
    i += 1
    if i < stop and toks[i].text == "<":
        depth = 0
        while i < stop:
            depth += {"<": 1, ">": -1}.get(toks[i].text, 0)
            i += 1
            if depth == 0:
                break
        base = "?generic"
    arr = False
    if i < stop and toks[i].text == "[":
        while i < stop and toks[i].text != "]":
            i += 1
        i += 1
        arr = True
    b = base if base in FLOAT_TYPES else "int" if base in INT_TYPES else "S:" + base if base[:1].isupper() else "other"
    if arr:
        return ("A:" + b if b in FLOAT_TYPES else "other"), i
    if ptr == 1:
        return "*" + b, i
    return (b if ptr == 0 else "other"), i


class Fn:
    """One fn: its name, parameters [(name, type)], return ("f32" for an `# f32` marker on its `{` line, "f64",
    "other"), the index of its body's `{` and `}`, and the line of its name."""
    __slots__ = ("name", "params", "ret", "body", "end", "line")


def scan(text):
    """(fns, structs, globals, defs, toks, comments, pairs) of one file's text: its fns (Fn), its structs
    {name: {field: type}}, its typed module-level globals {name: type}, and its module-level definitions
    [(line, kind, name, type or None)]."""
    lines = lex(text)
    toks, comments = tokens(lines)
    pairs = brackets(toks)
    fns, structs, globals_, defs = [], {}, {}, []
    depth = 0
    i = 0
    n = len(toks)
    while i < n:
        t = toks[i]
        if t.text == "{":
            depth += 1
        elif t.text == "}":
            depth -= 1
        if t.kind == "id" and t.text == "fn" and i + 2 < n and toks[i + 1].kind == "id" and toks[i + 2].text == "(":
            f = Fn()
            f.name, f.line = toks[i + 1].text, toks[i + 1].line
            close = pairs[i + 2]
            f.params = []
            for a, b in split_args(toks, i + 3, close):
                if b - a >= 1 and toks[a].kind == "id":
                    ty = "other"
                    if b - a >= 3 and toks[a + 1].text == ":":
                        ty, _ = parse_type(toks, a + 2, b)
                    f.params.append((toks[a].text, ty))
            # The return type runs to the body's `{`: a tuple `(i64, i64)`, a slice or a generic type included.
            j = close + 1
            while j < n and toks[j].text not in ("{", ";"):
                j = pairs[j] + 1 if toks[j].text in ("(", "[") else j + 1
            ret = "other"
            if j < n and toks[close + 1].text == ":":
                ty, e = parse_type(toks, close + 2, j)
                if e == j:
                    ret = "f64" if ty == "f64" else "i64" if ty == "int" and toks[e - 1].text == "i64" else "other"
            if j < n and toks[j].text == "{":
                marker = (comments.get(toks[j].line) or "").strip() == "f32"
                f.ret = "f32" if ret == "i64" and marker else "f64" if ret == "f64" else "other"
                f.body, f.end = j, pairs[j]
                fns.append(f)
                if depth == 0:
                    defs.append((f.line, "fn", f.name, None))
                depth += 1
                i = j + 1
                continue
        if depth == 0 and t.kind == "id" and t.text in ("var", "const", "struct", "enum", "union", "trait") \
                and i + 1 < n and toks[i + 1].kind == "id":
            name = toks[i + 1].text
            ty = None
            if i + 2 < n and toks[i + 2].text == ":":
                ty, _ = parse_type(toks, i + 3, n)
                if t.text == "var":
                    globals_[name] = ty
            elif t.text == "const" and i + 3 < n and toks[i + 2].text == "=":
                # `const K = <literal>;` or `-<literal>`: an integer constant is an integer operand to the compiler.
                k = i + 3 + (toks[i + 3].text == "-")
                if k + 1 < n and toks[k].kind == "num" and toks[k + 1].text == ";":
                    globals_[name] = "flit" if is_float_literal(toks[k].text) else "int"
            defs.append((toks[i + 1].line, t.text, name, ty))
            if t.text in ("struct", "union") and i + 2 < n and toks[i + 2].text == "{":
                structs[name] = struct_fields(toks, i + 3, pairs[i + 2])
            if t.text == "enum" and i + 2 < n and toks[i + 2].text == "{":
                close = pairs[i + 2]
                for k in range(i + 3, close):           # each member: a name after `{`, `;` or `,`
                    if toks[k].kind == "id" and toks[k - 1].text in ("{", ";", ","):
                        globals_[toks[k].text] = "int"
        i += 1
    return fns, structs, globals_, defs, toks, comments, pairs


def is_float_literal(text):
    """A numeric token is a float literal (a decimal point or an exponent, not hex)."""
    return bool(re.search(r"\.\d|[eE]", text)) and not text.lower().startswith("0x")


def struct_fields(toks, a, b):
    """{field: type} of a struct body toks[a:b] (fields `name: type;`, separated by `;` or `,`)."""
    fields, k = {}, a
    while k < b:
        if toks[k].kind == "id" and k + 1 < b and toks[k + 1].text == ":":
            name = toks[k].text
            fty, k = parse_type(toks, k + 2, b)
            fields[name] = fty
            continue
        k += 1
    return fields


def split_args(toks, a, b):
    """[(start, end)] of the comma-separated parts of toks[a:b] at depth 0 (an empty list for no tokens)."""
    out, depth, start = [], 0, a
    for k in range(a, b):
        x = toks[k].text
        if x in ("(", "[", "{"):
            depth += 1
        elif x in (")", "]", "}"):
            depth -= 1
        elif x == "," and depth == 0:
            out.append((start, k))
            start = k + 1
    if b > a:
        out.append((start, b))
    return out


class Context:
    """What every check and the transform need from the shared files and the tier modules: the float constants, the
    shared files' definitions and which of their names the transform keeps or a module may not use, and the
    signatures, structs and globals the type-aware check reads."""

    def __init__(self, root, extra_shared=(), extra_tier=(), overrides=None):
        """overrides ({path: text}) stands in for a shared file's text (the self-test's doctored copies)."""
        self.root = root
        overrides = overrides or {}
        shared = [(rel, overrides[rel] if rel in overrides else read_text(root, rel)) for rel in shared_paths(root)]
        shared += list(extra_shared)
        tier = [(f"src/{m}.cyr", read_text(root, f"src/{m}.cyr")) for m in tier_modules(root)] + list(extra_tier)
        self.consts, self.const_twins = set(), set()
        for rel, text in shared:
            if rel.endswith(("constants.cyr", "_data.cyr")):
                self.consts |= set(FLOAT_CONST.findall(text))
                self.const_twins |= set(re.findall(r"^var BHV64_(\w+): f64(?:\[\d+\])? =", text, re.M))
        self.shared_defs = {}            # name -> the shared file defining it
        self.sigs, self.structs, self.globals = {}, {}, {}
        self.crf32_internal = set()
        shared_scans = []
        for rel, text in shared + tier:
            fns, structs, globals_, defs, _, _, _ = scan(text)
            for f in fns:
                self.sigs.setdefault(f.name, f)
            self.structs.update(structs)
            self.globals.update(globals_)
            if (rel, text) in shared:
                shared_scans.append((rel, fns, structs, defs))
        # The shared names that hold or take f32: a struct with an f32 field (or a field of such a struct), a global,
        # a fn's parameter or return of f32, *f32, an f32 array or such a struct.
        f32_structs = set()
        while True:
            more = {s for _, _, structs, _ in shared_scans for s, fields in structs.items()
                    if s not in f32_structs and any(self.holds_f32(ty, f32_structs) for ty in fields.values())}
            if not more:
                break
            f32_structs |= more
        precision = set(f32_structs)
        for rel, fns, _, defs in shared_scans:
            for _, kind, name, ty in defs:
                self.shared_defs.setdefault(name, rel)
                if kind == "var" and self.holds_f32(ty, f32_structs):
                    precision.add(name)
            for f in fns:
                if f.ret == "f32" or any(self.holds_f32(ty, f32_structs) for _, ty in f.params):
                    precision.add(f.name)
                if rel.endswith("crf32.cyr") and not re.match(r"_bhv(64)?_cr_", f.name):
                    self.crf32_internal.add(f.name)
        names = set(self.shared_defs)
        self.keep = {n for n in names if BHAVA_NAME.fullmatch(n) and twin(n) not in names}
        # Refused in a tier file: a kept name that says f32, and every precision name the transform keeps as it is (a
        # kept bhava name, a BHV_ global that is no float constant of src/constants.cyr or a _data.cyr, a _BHV_ or
        # any other name): the f64 tier would read its f32 bits. The cr rule renames _bhv_cr_*f.
        self.banned = {n for n in self.keep if "f32" in n}
        self.banned |= {n for n in precision if self.kept(n)}
        self.banned -= {n for n in self.banned if re.match(r"_bhv_cr_\w+f$", n)}

    @staticmethod
    def holds_f32(ty, f32_structs):
        base = (ty or "").lstrip("*")
        return ty in ("f32", "*f32", "A:f32") or (base.startswith("S:") and base[2:] in f32_structs)

    def kept(self, name):
        """The transform keeps this shared name as it is in the f64 tier."""
        if BHAVA_NAME.fullmatch(name):
            return name in self.keep
        m = re.fullmatch(r"BHV_(\w+)", name)
        return not (m and m.group(1) in self.consts)

    def integrity(self):
        """The shared files' pairs the transform relies on, as problems (an empty list when they hold)."""
        bad = []
        for name in sorted(self.consts - self.const_twins):
            bad.append(f"BHV_{name} (a float constant) has no BHV64_{name}: f64 beside it")
        shims = {"_bhv_widen": (["f32"], "f64"), "_bhv_narrow": (["f64"], "f32"),
                 "_bhv64_widen": (["f64"], "f64"), "_bhv64_narrow": (["f64"], "f64")}
        for name, (params, ret) in sorted(shims.items()):
            f = self.sigs.get(name)
            if f is None or self.shared_defs.get(name) != "src/mathx.cyr":
                bad.append(f"src/mathx.cyr does not define the shim {name}")
            elif [ty for _, ty in f.params] != params or f.ret != ret:
                bad.append(f"src/mathx.cyr's {name} is not ({', '.join(params)}) -> {ret}")
        for name in sorted(n for n in self.shared_defs if re.match(r"_bhv_cr_\w+f$", n)):
            want = "_bhv64_cr_" + name[len("_bhv_cr_"):-1]
            if want not in self.shared_defs:
                bad.append(f"{name} has no {want} (the transform renames each call to it)")
        return bad


# ── the transform ──

# A one-line signature (`public fn` compiles at 6.7.18; a per-item `private fn` does not: `private` is a file's).
RETURN_MARKED = re.compile(r"^\s*(?:public\s+)?fn \w+\(.*\): i64 \{\s*$")
F32_LITERAL = re.compile(r"\bf32_from\((-?\d[\d_]*\.\d[\d_]*)\)")
INCLUDE = re.compile(r'^include "src/(\w+)\.cyr"', re.M)


def transform(text, consts, keep, tiers=None):
    """The f64 twin of one f32-tier file's text (the module docstring's table): consts are the float constants' base
    names, keep the shared names kept as they are. A suite's text (tiers given: the tier modules' names) also has its
    includes of tier modules pointed at their twins."""

    def rename(m):
        return m.group(0) if m.group(0) in keep else twin(m.group(0))

    def const(m):
        return f"BHV64_{m.group(1)}" if m.group(1) in consts else m.group(0)

    if tiers is not None:
        text = INCLUDE.sub(lambda m: f'include "src/f64/{m.group(1)}.cyr"' if m.group(1) in tiers else m.group(0), text)
    out = []
    lines = lex(text)
    for segs, comment in lines:
        code, strings = masked(segs)
        if comment is not None and comment.strip() == "f32" and RETURN_MARKED.match(code):
            code, comment = re.sub(r": i64 \{\s*$", ": f64 {", code), None
        code = F32_LITERAL.sub(r"\1", code)
        code = CR_CALL.sub(r"_bhv64_cr_\1(", code)
        code = BHAVA_NAME.sub(rename, code)
        code = re.sub(r"\bBHV_(\w+)", const, code)
        code = re.sub(r"\bf32\b", "f64", code)
        line = unmask(code, strings)
        if comment is not None:
            comment = re.sub(r"\b_bhv_cr_(\w+?)f\b", r"_bhv64_cr_\1", comment)
            comment = BHAVA_NAME.sub(rename, comment)
            comment = re.sub(r"\bBHV_(\w+)", const, comment)
            # The word after a `-` or `/`, or before a `/`, is part of a file name or a path (a filed issue's name),
            # which the f64 tier cites unchanged; "f32-tier" is prose and changes.
            comment = re.sub(r"(?<![-/])\bf32\b(?!/)", "f64", comment)
            line = line + "#" + comment
        ends_in_string = bool(segs) and segs[-1][0] == "str" and comment is None and not segs[-1][1].endswith('"')
        out.append(line if ends_in_string else line.rstrip())
    return "\n".join(out)


# ── the conventions ──

LINE_RULES = [
    # (key, pattern on the masked code, message)
    ("f32-builtin", re.compile(r"\bf32_(?!from\b)\w+|\bf32v\w*"),
     "{m}: an f32 builtin or vector the transform has no f64 form for (an f32 crossing to f64 is _bhv_widen)"),
    ("load32", re.compile(r"\b(?:load|store)32\("),
     "a 32-bit load or store: a float's bits are the math helpers' (src/mathx.cyr)"),
    ("hex", re.compile(r"\b0[xX][0-9A-Fa-f_]*"),
     "a hex literal: float bit patterns are gen.py's (src/constants.cyr) or a generated _data.cyr's"),
    ("f32_from", re.compile(r"\bf32_from\((?!-?\d[\d_]*\.\d[\d_]*\))"),
     "an f32_from of anything but a decimal literal: the transform rewrites only that; a narrowing is _bhv_narrow"),
    ("exponent", re.compile(r"(?<![\w.])\d[\d_]*(?:\.\d[\d_]*)?[eE][+-]?\d+\b"),
     "an exponent literal ({m}): Cyrius 6.7.18 has none; write the decimal positionally"),
    ("uncalled-cr", re.compile(r"\b_bhv_cr_\w+?f\b(?!\()"),
     "{m} not called directly: the transform rewrites only a call `_bhv_cr_<fn>f(`"),
    ("km", re.compile(r"\b_?(?:bhv|BHV)_(?:km|KM)_\w*"),
     "{m}, a vendored internal: a module reaches crmath only through _bhv_cr_*f and _bhv64_cr_* (src/crf32.cyr)"),
    ("sibling", re.compile("|".join(rf"\b_?{a}(?:64)?_\w+|\b{b}(?:64)?[A-Z]\w*|\b_?{c}(?:64)?_\w+"
                                    for a, b, c in SIBLING_TIERED.values())),
     "{m}, a name of jantu's or sharira's tiers: how the f64 tier renames a sibling's names is settled with the "
     "bridges at M10 (ADR 012 Decision 7)"),
    ("stdlib-cr", re.compile(r"\bf64_(?:exp2?|ln|log2|log10|pow|sin|cos|tan|asin|acos|atan2?|sinh|cosh|tanh|asinh"
                             r"|acosh|atanh|hypot|log_exp_polyfill|expm1|log1p|cbrt)\b"),
     "{m}, the stdlib's transcendental, is not correctly rounded: call _bhv_cr_*f or _bhv64_cr_* (ADR 010)"),
    ("stdlib-nan", re.compile(r"\bf64_(?:min|max|round)\b"),
     "{m} differs from Rust (a NaN operand, or ties to even): call the port's helper in src/mathx.cyr"),
]


class Problems:
    """The refusals of one file: (line, key, message), reported in line order."""

    def __init__(self):
        self.items = []

    def add(self, line, key, msg):
        self.items.append((line, key, msg))

    def sorted(self):
        return sorted(set(self.items))


def line_violations(lines, raw_lines, ctx, module, out):
    for n, ((segs, comment), raw) in enumerate(zip(lines, raw_lines), 1):
        code, _ = masked(segs)
        if "\r" in raw:
            out.add(n, "cr", "a CR: write LF line ends (a twin is written with LF, and a CR with no LF after it ends "
                             "no line for Cyrius 6.7.18, so after a comment it hides the code that follows)")
        for key, pat, msg in LINE_RULES:
            for m in pat.finditer(code):
                out.add(n, key, msg.format(m=m.group(0)))
        for m in re.finditer(r"(?<![\w.])[A-Za-z_]\w*", code):      # every name but a field's
            name = m.group(0)
            if name in ctx.crf32_internal:
                out.add(n, "crf32-internal", f"{name}, a crf32.cyr internal: call _bhv_cr_expf / _logf / _powf or "
                                             "_bhv64_cr_*")
            elif name in ctx.banned:
                hint = (" (a float constant is gen.py's: src/constants.cyr or a _data.cyr, with its BHV64_ twin)"
                        if name.startswith("BHV_") else "")
                out.add(n, "banned", f"{name}, a shared name that holds or takes f32 and has no f64 twin: the "
                                     f"transform would keep it, and the f64 tier would read its f32 bits{hint}")
        m = re.search(r"[^\x00-\x7f]", code)
        if m:
            out.add(n, "non-ascii", f"a non-ASCII character (U+{ord(m.group(0)):04X}) in code: Cyrius 6.7.18 takes "
                                    "only ASCII outside strings and comments (a UTF-8 BOM included)")
        if comment is not None and comment.strip() == "f32" and not RETURN_MARKED.match(code.lstrip("﻿")):
            out.add(n, "marker", "an `# f32` return marker off a one-line `fn …(…): i64 {` signature (the transform "
                                 "would keep `: i64`)")
        if comment is not None and not code.strip():
            if re.match(r"assert\b", comment):
                out.add(n, "assert", "a `#assert`: the transform cannot carry a size or a value into the f64 tier")
            if module and re.match(r"define\b", comment):
                out.add(n, "define", "a `#define` in a tier module: both tiers would define its name")


def module_definitions(defs, ctx, out):
    """A tier module's module-level definitions: each must carry a name the transform renames and no shared file
    defines, and be no const or enum (precision-free, defined once: the module's src/<module>_shared.cyr)."""
    for line, kind, name, ty in defs:
        if kind == "const":
            if ty != "f32":
                out.add(line, "const", f"{name}: a const in a tier module; its twin would declare it again, which a "
                                       "build of both tiers refuses. It is precision-free: src/<module>_shared.cyr, or "
                                       "src/constants.cyr when 2.1.0 declares it (gen.py)")
        elif kind == "enum":
            out.add(line, "enum", f"{name}: an enum in a tier module; its members are precision-free and defined once "
                                  "(D4, ADR 012 Decision 5): src/<module>_shared.cyr")
        elif name in ctx.shared_defs:
            out.add(line, "redef", f"{name} is defined by {ctx.shared_defs[name]}, a shared file")
        elif is_f64_name(name):
            out.add(line, "f64-def", f"{name}: an f64-tier name in a tier module; the transform keeps it, so both "
                                     "tiers would define it (a hand-written pair belongs in a shared file)")
        elif name.startswith(("BHV_", "_BHV_")):
            out.add(line, "bhv-global", f"{name}: a BHV_ global in a tier module; a float constant is gen.py's "
                                        "(src/constants.cyr or a _data.cyr, with its BHV64_ twin), any other is shared")
        elif not BHAVA_NAME.fullmatch(name):
            out.add(line, "kept-def", f"{name}: a module-level name the transform keeps, so both tiers would define "
                                      "it; a module's names carry bhv_, _bhv_ or Bhv")
        elif twin(name) in ctx.shared_defs:
            out.add(line, "twin-clash", f"{name}: its twin {twin(name)} is {ctx.shared_defs[twin(name)]}'s")


# The type-aware check. A value type is "f32" / "f64" (a typed value), "f32b" (f32_from's result), "f64b" (a float
# builtin's result: typed for + - * /, as its argument when compared, f64_from's excepted), "f32ret" (the bits an
# `# f32` fn returns in an i64), "flit" / "ilit" (a float or integer literal), or another type string or None (not a
# float, or not known).
CMP = {"<", ">", "<=", ">=", "==", "!="}
ARITH = {"+", "-", "*", "/", "+=", "-=", "*=", "/="}
BITOPS = {"&", "|", "^", "<<", ">>", ">>>", "%", "&=", "|=", "^=", "<<=", ">>=", ">>>=", "%="}
F32V = ("f32", "f32b")
F64V = ("f64", "f64b")
FLOATV = F32V + F64V + ("f32ret",)
# Cyrius 6.7.18's binary operators by level, loosest first (the module docstring, "Measured at 6.7.18"): `||`,
# `&&`, one comparison, the additive level (+ - & | ^, left-associative), the multiplicative level (* / % << >> >>>,
# left-associative), then the unary prefixes (- ! ~ * &).
ADD_OPS = {"+", "-", "&", "|", "^", "+|", "-|", "+?", "-?"}
MUL_OPS = {"*", "/", "%", "<<", ">>", ">>>", "*|", "*?"}
INT_RESULT_OPS = (ADD_OPS | MUL_OPS) - {"+", "-", "*", "/"}       # an integer whatever their operands are
PREFIX = {"-", "!", "~", "*", "&"}
# A chain's operand as the compiler's float arms read it: a builtin's result is an f32 or f64 operand of + - * /, a
# float literal an f64 and an integer literal an integer.
CHAIN_TYPE = {"f32": "f32", "f32b": "f32", "f64": "f64", "f64b": "f64", "flit": "f64", "int": "int", "ilit": "int"}


class Env:
    """The types a fn body sees: its locals, then its parameters, then the file's and the shared globals."""

    def __init__(self, ctx, file_globals, params=(), locals_=None):
        self.ctx, self.file_globals = ctx, file_globals
        self.params = dict(params)
        self.locals = locals_ or {}

    def lookup(self, name):
        for scope in (self.locals, self.params, self.file_globals, self.ctx.globals):
            if name in scope:
                return scope[name]
        return None


class Typer:
    """The type-aware check of one file's tokens (see the module docstring)."""

    def __init__(self, ctx, fns, structs, globals_, toks, pairs, out):
        self.ctx, self.toks, self.pairs, self.out = ctx, toks, pairs, out
        self.structs = dict(ctx.structs)
        self.structs.update(structs)
        self.sigs = dict(ctx.sigs)
        self.sigs.update({f.name: f for f in fns})
        self.globals = globals_
        self.fns = fns

    # ── operands ──

    def call_type(self, name):
        if name == "f32_from":
            return "f32b"
        if name in F64_RESULT_BUILTINS:
            return "f64b"
        if name == "sizeof":
            return "int"
        f = self.sigs.get(name)
        if f is None:
            return None
        return {"f32": "f32ret", "f64": "f64"}.get(f.ret)

    def member(self, ty, field):
        if ty and ty.startswith(("S:", "*S:")):
            return self.structs.get(ty.split(":", 1)[1], {}).get(field)
        return None

    @staticmethod
    def element(ty):
        if ty in ("*f32", "A:f32"):
            return "f32"
        if ty in ("*f64", "A:f64"):
            return "f64"
        if ty and ty.startswith("*S:"):
            return ty[1:]
        return None

    def primary(self, i, stop, env):
        """(value type, index after, text) of the operand at toks[i]: an optional unary minus, then a literal, a
        string, a deref, a name or field chain with its calls and subscripts, or a parenthesized expression (type
        None); (None, i, "") when none starts there."""
        toks = self.toks
        j = i
        if j < stop and toks[j].text == "-":
            j += 1
        if j >= stop:
            return None, i, ""
        t = toks[j]
        if t.kind == "num":
            v = "flit" if is_float_literal(t.text) else "ilit"
            return v, j + 1, ("-" if j > i else "") + t.text
        if t.kind == "str":
            return "str", j + 1, ""
        if t.text == "*" and j + 1 < stop and toks[j + 1].kind == "id":
            v, k, what = self.chain(j + 1, stop, env)
            return self.element(v), k, "*" + what
        if t.kind == "id" and t.text not in KEYWORDS:
            return self.chain(j, stop, env)
        if t.text == "(":
            # A parenthesized expression has its expression's type: `(a + b) < 0.5` compares an f32 (measured).
            close = self.pairs[j]
            if close == j:                                  # unmatched
                return None, i, ""
            if close >= stop:
                return None, stop, ""
            v, what = self.expr(j + 1, close, env)
            return v, close + 1, f"({what})" if what else ""
        return None, i, ""

    def chain(self, j, stop, env):
        toks = self.toks
        name = toks[j].text
        k = j + 1
        if k < stop and toks[k].text == "(":
            v = self.call_type(name)
            k = self.pairs[k] + 1
            if k < stop and toks[k].text in (".", "["):
                v = None
        else:
            v = env.lookup(name)
        while k < stop:
            x = toks[k].text
            if x == "." and k + 1 < stop and toks[k + 1].kind == "id":
                if k + 2 < stop and toks[k + 2].text == "(":
                    v, k = None, self.pairs[k + 2] + 1
                    continue
                v, k = self.member(v, toks[k + 1].text), k + 2
                continue
            if x == "." and k + 1 < stop and toks[k + 1].kind == "num":
                v, k = None, k + 2
                continue
            if x == "[":
                v, k = self.element(v), self.pairs[k] + 1
                continue
            break
        return v, k, name

    def start_before(self, end):
        """The index where the operand ending at toks[end] starts, or None when toks[end] ends none."""
        toks = self.toks
        j = end
        while j >= 0:
            t = toks[j]
            if t.text in (")", "]"):
                o = self.pairs[j]
                if o == j:
                    return None
                if o > 0 and ((toks[o - 1].kind == "id" and toks[o - 1].text not in KEYWORDS)
                              or toks[o - 1].text in (")", "]")):
                    j = o - 1
                    continue
                return o if t.text == ")" else None
            if t.kind in ("id", "num", "str"):
                if t.kind == "id" and t.text in KEYWORDS:
                    return None
                if j >= 2 and toks[j - 1].text == "." and (toks[j - 2].kind == "id"
                                                           or toks[j - 2].text in (")", "]")):
                    j -= 2
                    continue
                return j
            return None
        return None

    def left(self, k, env):
        """(value type, text, start) of the operand ending just before toks[k] (a unary minus before it not counted:
        it keeps the operand's type; a unary `*` before it is a deref, whose type is the pointer's element)."""
        s = self.start_before(k - 1)
        if s is None:
            return None, "", None
        if s > 0 and self.toks[s - 1].text == "*" and (s == 1 or not self.ends_operand(s - 2)):
            s -= 1                                          # `*p < 0.5`: the operand is *p
        v, e, what = self.primary(s, k, env)
        return (v, what, s) if e == k else (None, "", s)

    def left_start(self, k):
        """The index where the left operand of the binary operator toks[k] starts, as the compiler parses it (ADD_OPS,
        MUL_OPS): a comparison's and an additive operator's take in every additive and multiplicative operator before
        them at the same depth (left-associative), back to the nearest `(`, `,`, `=`, `&&`, `||`, keyword or other
        comparison; a multiplicative operator's only the multiplicative ones. None when one of its operands is not
        known."""
        toks = self.toks
        joins = MUL_OPS if toks[k].text in MUL_OPS else ADD_OPS | MUL_OPS
        end = k - 1
        while True:
            s = self.start_before(end)
            if s is None:
                return None
            while s > 0 and toks[s - 1].text in PREFIX and (s == 1 or not self.ends_operand(s - 2)):
                s -= 1
            if s >= 2 and toks[s - 1].text in joins and self.ends_operand(s - 2):
                end = s - 2
                continue
            return s

    def operand_end(self, i, stop):
        """The index after the operand that starts at toks[i]: its unary prefixes, then a literal, a string, a name or
        a parenthesized expression with its calls, fields and subscripts; None when none starts there."""
        toks, pairs = self.toks, self.pairs
        j = i
        while j < stop and toks[j].text in PREFIX:
            j += 1
        if j >= stop:
            return None
        t = toks[j]
        if t.kind in ("num", "str"):
            return j + 1
        if t.kind == "id" and t.text not in KEYWORDS:
            j += 1
        elif t.text != "(":
            return None
        while j < stop:
            x = toks[j].text
            if x in ("(", "["):
                if not j < pairs[j] < stop:
                    return None
                j = pairs[j] + 1
            elif x == "." and j + 1 < stop and toks[j + 1].kind in ("id", "num"):
                j += 2
            else:
                break
        return j

    def right_end(self, i, stop, op):
        """The index after the right operand of the binary operator op, which starts at toks[i]: a comparison's (and a
        compound assignment's) takes in every additive and multiplicative operator after it at the same depth, an
        additive operator's the multiplicative ones, a multiplicative one's none; None when it is not known."""
        joins = set() if op in MUL_OPS else MUL_OPS if op in ADD_OPS else ADD_OPS | MUL_OPS
        j = i
        while True:
            e = self.operand_end(j, stop)
            if e is None:
                return None
            if e < stop and self.toks[e].text in joins:
                j = e + 1
                continue
            return e

    def operand_type(self, a, b, env):
        """(value type, text, single) of toks[a:b], an operand of a binary operator, as the compiler types it: one
        operand's own type (single); for a chain, what its last top-level operator leaves (measured at 6.7.18): an
        integer after a bit operator, %, a shift or an overflow operator; else its left operand's CHAIN_TYPE when that
        is a float (the f32 or f64 arm: `a * f32_from(2.0)` and `f32_from(0.5) * a` are f32), an integer when both its
        operands are integers, and None (not known) otherwise."""
        toks = self.toks
        ops = []
        k = a
        while k < b:
            t = toks[k]
            if t.text in ("(", "["):
                if not k < self.pairs[k] < b:
                    return None, self.text_of(a, b), False
                k = self.pairs[k] + 1
                continue
            if t.kind == "op" and t.text != "." and k > a and self.ends_operand(k - 1):
                if t.text not in ADD_OPS | MUL_OPS:
                    return None, self.text_of(a, b), False
                ops.append(k)
            k += 1
        if not ops:
            v, e, what = self.primary(a, b, env)
            return (v, what, True) if e == b else (None, self.text_of(a, b), True)
        adds = [k for k in ops if toks[k].text in ADD_OPS]
        root = (adds or ops)[-1]
        text = self.text_of(a, b)
        if toks[root].text in INT_RESULT_OPS:
            return "int", text, False
        lv = CHAIN_TYPE.get(self.operand_type(a, root, env)[0])
        if lv in ("f32", "f64"):
            return lv, text, False
        rv = CHAIN_TYPE.get(self.operand_type(root + 1, b, env)[0])
        return ("int" if lv == rv == "int" else None), text, False

    def is_deref(self, i):
        """toks[i] starts a deref operand (`*p`, `-*p`)."""
        toks = self.toks
        return toks[i].text == "*" or (toks[i].text == "-" and i + 1 < len(toks) and toks[i + 1].text == "*")

    def single(self, a, b, env):
        """(value type, text) of toks[a:b] when it is one operand, else (None, "")."""
        if a >= b:
            return None, ""
        v, e, what = self.primary(a, b, env)
        return (v, what) if e == b else (None, "")

    def expr(self, a, b, env):
        """(value type, text) of the expression toks[a:b] as the compiler types it: one operand's own type; for a chain
        of + - * / at its top level, its first operand's (the left operand sets each operator's type, measured), with
        f32_from's or a builtin's result as f32 or f64; (None, text) for a literal or an untyped first operand, or
        when a comparison, a logical, bit or other operator sits at the top level (no float, or not known)."""
        if a >= b:
            return None, ""
        v, e, what = self.primary(a, b, env)
        if e == b:
            return v, what
        if e == a:
            return None, ""
        toks = self.toks
        k = e
        while k < b:
            x = toks[k]
            if x.text in ("(", "["):
                k = self.pairs[k] + 1 if self.pairs[k] > k else k + 1
                continue
            if x.kind == "op" and x.text not in ("+", "-", "*", "/", "."):
                return None, ""
            k += 1
        text = self.text_of(a, b)
        if v in F32V:
            return "f32", text
        if v in F64V:
            return "f64", text
        return None, text

    def text_of(self, a, b):
        """toks[a:b] as compact source text for a message (a string as "…", cut at 40 columns)."""
        out, prev = "", None
        for k in range(a, b):
            tok = self.toks[k]
            t = tok.text if tok.kind != "str" else '"…"'
            glue = (prev is None or t in (")", "]", ",", ".", ";") or prev.text in ("(", "[", ".")
                    or (t in ("(", "[") and (prev.kind == "id" or prev.text in (")", "]")))
                    or (prev.text in ("-", "*", "!", "~", "&") and (k - 1 == a or not self.ends_operand(k - 2))))
            out += ("" if glue else " ") + t
            prev = tok
        return out if len(out) <= 40 else out[:39] + "…"

    def copy_type(self, a, b, env):
        """The type the compiler gives an untyped `var u = <toks[a:b]>;`, measured at 6.7.18: a bare float or integer
        name's or a field chain's (`x`, `p.joy`), f64 for a float const's (`const K = 0.5;`), and a `: f64` fn's
        call's; None for anything else (`-x`, `(x)`, `v[i]`, `*p`, a builtin's result and every expression make u an
        integer, and a pointer's copy is untyped: `q[0]` and `q.f` do not compile)."""
        toks = self.toks
        if a >= b or toks[a].kind != "id" or toks[a].text in KEYWORDS:
            return None
        if a + 1 < b and toks[a + 1].text == "(":
            if self.pairs[a + 1] + 1 == b and self.call_type(toks[a].text) == "f64":
                return "f64"
            return None
        k = a + 1
        while k < b:
            if toks[k].text == "." and k + 1 < b and toks[k + 1].kind == "id":
                k += 2
                continue
            return None
        v, _ = self.single(a, b, env)
        if v == "flit":
            return "f64"
        return v if v in ("f32", "f64", "int") else None

    def statement_end(self, a, stop):
        """The index of the `;` (or the closing bracket) that ends the expression starting at toks[a]."""
        depth = 0
        k = a
        while k < stop:
            x = self.toks[k].text
            if x in ("(", "[", "{"):
                depth += 1
            elif x in (")", "]", "}"):
                if depth == 0:
                    return k
                depth -= 1
            elif x in (";", ",") and depth == 0:
                return k
            k += 1
        return stop

    # ── the checks ──

    def ends_operand(self, k):
        t = self.toks[k]
        return t.kind in ("num", "str") or (t.kind == "id" and t.text not in KEYWORDS) or t.text in (")", "]")

    def slot(self, line, slot, target, v, what):
        """A value of type v stored into a slot of type target (a variable, field, parameter or return)."""
        if target == "f64" and v in F32V + ("f32ret",):
            self.out.add(line, "widen", f"an f32 ({what}) into an f64 {slot} keeps its bits: widen with _bhv_widen")
        elif target == "f32" and v in F64V:
            self.out.add(line, "narrow", f"an f64 ({what}) into an f32 {slot}, an implicit narrowing: narrow with "
                                         "_bhv_narrow")

    def truth(self, line, a, b, env, shape):
        """toks[a:b], a condition or an operand of `&&` / `||`, tested for truth: refused when the compiler types it as
        a float, a chain included (measured at 6.7.18: `if (a * b)`, `while (a - b)`, a `for` condition `a * b`,
        `a * b && n > 0`, `n > 0 && a * b` and `n > 0 && -x` test the bits, so −0.0 is true)."""
        v, _, _ = self.operand_type(a, b, env)
        if v in FLOATV:
            self.out.add(line, "truth", f"a float tested for truth (`{shape.format(self.text_of(a, b))}`): it tests "
                                        "the bits, so −0.0 is true; compare explicitly")

    def untyped(self, line, name, v, what):
        if v == "f32ret":
            self.out.add(line, "f32ret-untyped", f"{what}'s f32 bits bound untyped: bind them with `var {name}: f32`")
        elif v in ("flit",) + F32V + F64V:
            self.out.add(line, "untyped-float", f"a float ({what}) bound untyped makes `{name}` an integer to the "
                                                f"compiler: declare it `: f32` or `: f64`")

    def locals_of(self, f, env):
        """{name: type} of a fn's locals: `var x: T` declared, `var u = <init>;` as copy_type gives it (a bare name, a
        field chain, a `: f64` fn's call) or "int" for an integer literal; a name declared with two types is not
        known."""
        toks = self.toks
        declared, copies = {}, []
        for k in range(f.body + 1, f.end):
            if toks[k].text != "var" or k + 2 >= f.end or toks[k + 1].kind != "id":
                continue
            name, nxt = toks[k + 1].text, toks[k + 2].text
            if nxt == ":":
                ty, _ = parse_type(toks, k + 3, f.end)
                declared.setdefault(name, set()).add(ty)
            elif nxt == "=":
                copies.append((name, k + 3, self.statement_end(k + 3, f.end)))
            else:
                declared.setdefault(name, set()).add(None)
        local = {n: (tys.pop() if len(tys) == 1 else None) for n, tys in declared.items()}
        env.locals = local
        for name, a, b in copies:
            ty = self.copy_type(a, b, env)
            if ty is None and self.single(a, b, env)[0] == "ilit":
                ty = "int"
            if name in local and local[name] != ty:
                local[name] = None
            else:
                local[name] = ty
        return local

    def run(self):
        toks = self.toks
        ranges = sorted((f.body, f.end, f) for f in self.fns)
        envs = []
        for a, b, f in ranges:
            env = Env(self.ctx, self.globals, f.params)
            self.locals_of(f, env)
            envs.append((a, b, f, env))
        top = Env(self.ctx, self.globals)
        scope = [(None, top)] * len(toks)          # each token's fn and its env (fns do not nest: no closures)
        for a, b, f, env in envs:
            for k in range(a + 1, b):
                scope[k] = (f, env)
        for k, t in enumerate(toks):
            f, env = scope[k]
            stop = f.end if f else len(toks)
            if t.kind == "id" and t.text == "const" and k + 3 < len(toks) and toks[k + 2].text == ":" \
                    and toks[k + 3].text == "f32":
                self.out.add(t.line, "const-f32", "an f32 const (Cyrius refuses `const K: f32`): a float constant is a "
                                                  "typed global in src/constants.cyr (gen.py's)")
            if t.kind == "id" and t.text == "var" and k + 2 < len(toks) and toks[k + 1].kind == "id":
                self.var_decl(k, env, stop)
            elif t.kind == "id" and t.text == "return" and f is not None:
                self.ret(k, f, env, stop)
            elif t.kind == "id" and t.text in ("if", "while", "for") and k + 1 < len(toks) and toks[k + 1].text == "(":
                close = self.pairs[k + 1]
                a, b = k + 2, close
                if t.text == "for":                         # `for (init; cond; step)`: its condition
                    semis = [j for j in range(k + 2, close) if toks[j].text == ";"]
                    if len(semis) != 2:
                        continue
                    a, b = semis[0] + 1, semis[1]
                self.truth(t.line, a, b, env, t.text + " ({})" if t.text != "for" else "for (…; {}; …)")
            elif t.kind == "id" and k + 1 < len(toks) and toks[k + 1].text == "(" and t.text not in KEYWORDS \
                    and not (k > 0 and toks[k - 1].text in ("fn", ".")):
                self.call(k, env)
            elif t.kind == "op":
                self.operator(k, env, stop)

    def var_decl(self, k, env, stop):
        toks = self.toks
        name, line = toks[k + 1].text, toks[k + 1].line
        if toks[k + 2].text == ":":
            ty, j = parse_type(toks, k + 3, stop)
            if j < stop and toks[j].text == "=":
                v, what = self.expr(j + 1, self.statement_end(j + 1, stop), env)
                self.slot(line, "variable", ty, v, what)
        elif toks[k + 2].text == "=":
            a, b = k + 3, self.statement_end(k + 3, stop)
            if self.copy_type(a, b, env) is None:          # a typed copy keeps its type; anything else is an integer
                v, what = self.expr(a, b, env)
                self.untyped(line, name, v, what)

    def ret(self, k, f, env, stop):
        line = self.toks[k].line
        v, what = self.expr(k + 1, self.statement_end(k + 1, stop), env)
        if f.ret == "f32":
            if v in ("flit", "ilit"):
                self.out.add(line, "lit-return", f"a literal ({what}) returned by an `# f32` fn comes back as its "
                                                 "binary64 or integer bits: return f32_from(<decimal>) or a typed f32")
            else:
                self.slot(line, "return", "f32", v, what)
        elif f.ret == "f64":
            self.slot(line, "return", "f64", v, what)
        elif v in F32V + ("f32ret",):
            self.out.add(line, "unmarked", f"{f.name} returns an f32 ({what}) but is not marked: end its signature "
                                           "`fn …(…): i64 {  # f32`")
        elif v in F64V:
            self.out.add(line, "undeclared-f64", f"{f.name} returns an f64 ({what}) but is not declared `: f64`")

    def call(self, k, env):
        toks = self.toks
        name = toks[k].text
        close = self.pairs[k + 1]
        args = split_args(toks, k + 2, close)
        line = toks[k].line
        if name in BITS_BUILTINS and args:
            a, b = args[0]
            if toks[a].text == "&":
                v, what = self.single(a + 1, b, env)
                if v in FLOATV:
                    self.out.add(line, "bitop", f"{name}(&{what}): a float's bits are the math helpers' "
                                                "(src/mathx.cyr)")
            return
        if name in F64_ARG_BUILTINS:
            params = [("x", "f64")] * len(args)
        elif name in self.sigs:
            params = self.sigs[name].params
        else:
            return
        for (a, b), (_, ty) in zip(args, params):
            v, what = self.expr(a, b, env)
            self.slot(line, "parameter", ty, v, what)

    def operator(self, k, env, stop):
        toks = self.toks
        t = toks[k]
        op = t.text
        binary = k > 0 and self.ends_operand(k - 1)
        line = t.line
        if op in ("!", "~") or (op in ("-",) and not binary):
            if op in ("!", "~"):
                v, e, what = self.primary(k + 1, stop, env)
                if v in FLOATV and not (e < stop and toks[e].text in (".", "[")):
                    key, msg = (("truth", f"a float tested for truth (`!{what}`): it tests the bits, so −0.0 is true; "
                                          "compare explicitly") if op == "!" else
                                ("bitop", f"a bit operation (`~{what}`) on a float: its bits are the math helpers'"))
                    self.out.add(line, key, msg)
            return
        if not binary:
            return
        if op == "=":
            lv, lwhat, s = self.left(k, env)                # `*p = …`: left() gives p's element
            if s is not None and not (s > 0 and toks[s - 1].text in ("var", ":")):
                v, what = self.expr(k + 1, self.statement_end(k + 1, stop), env)
                self.slot(line, "variable or field", lv, v, what)
            return
        if op in ("&&", "||"):
            # Each whole operand, by the levels: `a * b && n > 0` tests a * b, `n > 0 && a * b` too, and `x < a * b
            # && n` a comparison (an operand that ends at, or starts after, a comparison is part of it). One between
            # two logical operators is the next one's left operand, so it is reported once.
            s = self.left_start(k)
            if s is not None and (s == 0 or toks[s - 1].text not in CMP):
                self.truth(line, s, k, env, "{} " + op)
            e = self.right_end(k + 1, stop, op)
            if e is not None and e < len(toks) and toks[e].text in (")", "]", ",", ";"):
                self.truth(line, k + 1, e, env, op + " {}")
            return
        if op not in CMP and op not in ARITH and op not in BITOPS:
            return
        if op in CMP or op in ADD_OPS or op in MUL_OPS:
            # The whole operands, as the compiler parses and types them: `a * f32_from(2.0) < b` compares
            # `a * f32_from(2.0)`, an f32 (measured), and `a * 0.5 + c` adds `a * 0.5`, no literal.
            s = self.left_start(k)
            lv, lwhat, lone = self.operand_type(s, k, env) if s is not None else (None, "", False)
        else:                                               # a compound assignment: its target
            lv, lwhat, s = self.left(k, env)
            lone = s is not None
        e = self.right_end(k + 1, stop, op)
        rv, rwhat, rone = self.operand_type(k + 1, e, env) if e is not None else (None, "", False)
        lderef = lone and lv in FLOATV and self.is_deref(s)
        rderef = rone and rv in FLOATV and self.is_deref(k + 1)
        if (lderef or rderef) and op not in BITOPS:
            self.out.add(line, "deref-operand", f"a float deref ({lwhat if lderef else rwhat}) as an operand of "
                                                f"`{op}`: in the f64 tier `*p` of a `*f64` is an integer operand "
                                                "(measured: compared and multiplied as bits), so the twin would be "
                                                "wrong; load it into a typed local first, or index p[0]")
            return
        if op in BITOPS:
            if lv in FLOATV or rv in FLOATV:
                self.out.add(line, "bitop", f"a bit operation or % (`{op}`) on a float: its bits are the math helpers' "
                                            "(src/mathx.cyr), and `%` is _bhv64_rem_euclid's")
            return
        if lv == "f32ret" or rv == "f32ret":
            name = lwhat if lv == "f32ret" else rwhat
            self.out.add(line, "f32ret-operand", f"the bits {name} returns (an `# f32` fn) as an operand of `{op}`: "
                                                 "bind them to `var r: f32` first")
            return
        # Only a builtin's result that is the comparison's whole left operand (alone, in parentheses or negated):
        # inside a chain it is a float operand, and the chain sets the comparison's type.
        if op in CMP and lv == "f32b":
            self.out.add(line, "builtin-cmp", f"{lwhat.strip('()')}'s result as the whole left operand of `{op}` is "
                                              "compared as an integer, its bits (measured: f32_from(0.0) < −1.0 is "
                                              "true, and so in parentheses or negated): bind it to a typed local "
                                              "first")
            return
        if op in CMP and lv == "f64b" and lwhat.strip("()") == "f64_from":
            self.out.add(line, "builtin-cmp", f"f64_from's result as the whole left operand of `{op}`: it compares as "
                                              "an f64 whatever its argument (measured), but bind it to a typed local "
                                              "first (CLAUDE.md, float hygiene)")
            return
        if op in CMP and lv == "f64b":
            self.out.add(line, "builtin-cmp", f"{lwhat.strip('()')}'s result as the whole left operand of `{op}`: "
                                              "the comparison takes its type from the builtin's argument (measured: "
                                              "f64_floor(u) < e on an untyped u compares integers, with a warning); "
                                              "bind it to a typed local first (CLAUDE.md, float hygiene)")
            return
        if (lv == "flit" and rv in F32V) or (lv == "ilit" and rv in F32V + F64V):
            self.out.add(line, "lit-left", f"a literal ({lwhat}) left of a float `{op}`: the left operand sets the "
                                           "operator's type; write the float operand first, or a typed local")
        elif lv in F32V and rv in ("flit", "ilit"):
            self.out.add(line, "lit-f32", f"a bare literal ({rwhat}) right of an f32 `{op}`: the operator reads its "
                                          f"low 32 bits (P1-04.40); write f32_from(<decimal>)")
        elif lv in F64V and rv == "ilit":
            self.out.add(line, "int-f64", f"an integer literal ({rwhat}) right of an f64 `{op}`: it is read as bits, "
                                          "not converted; write it as a decimal")
        elif (lv in F32V and rv in F64V) or (lv in F64V and rv in F32V):
            self.out.add(line, "mix", f"an f32 and an f64 in one `{op}` ({lwhat}, {rwhat}): cross with _bhv_widen or "
                                      "_bhv_narrow first")
        elif (lv in F32V + F64V and rv == "int") or (lv == "int" and rv in F32V + F64V):
            iwhat, fwhat = (rwhat, lwhat) if rv == "int" else (lwhat, rwhat)
            self.out.add(line, "int-mix", f"an integer ({iwhat}) and a float ({fwhat}) in one `{op}`: the operator "
                                          "reads the integer's bits (an f32 comparison does not warn); convert it with "
                                          "_bhv_of_int or f64_from into a typed local first")


LINT_WIDTH = 120     # cyrius lint's limit, in characters (measured at 6.7.18: 121 characters warn, whatever the bytes)


def violations(text, ctx, module=True, tiers=None):
    """[(line, key, message)] of every convention break in one f32-tier file (module: a src/ tier module, whose
    module-level definitions are checked too; else a suite, bench or fuzz harness, whose includes of the tier modules
    in tiers the transform repoints). A line whose twin would be wider than cyrius lint allows is refused too: the
    renames widen a line by 2 columns each."""
    out = Problems()
    lines = lex(text)
    line_violations(lines, text.split("\n"), ctx, module, out)
    fns, structs, globals_, defs, toks, _, pairs = scan(text)
    if module:
        module_definitions(defs, ctx, out)
    Typer(ctx, fns, structs, globals_, toks, pairs, out).run()
    for n, line in enumerate(transform(text, ctx.consts, ctx.keep, tiers).split("\n"), 1):
        if len(line) > LINT_WIDTH:
            out.add(n, "width", f"its twin's line is {len(line)} columns, past cyrius lint's {LINT_WIDTH} (each "
                                "rename adds 2): wrap this line")
    return out.sorted()


# ── generate, check and write ──

def generate(root, ctx):
    """({path: text} of every twin a fresh transform gives, [refusals as "<file>:<line>: <what>"])."""
    files, bad = {}, []
    tiers = tier_modules(root)
    for name in tiers:
        rel = f"src/{name}.cyr"
        if name in RESERVED_STEMS:
            bad.append(f"{rel}:1: a tier module named {name}: tests/{name}.* or the self-test sample has that name")
        text = read_text(root, rel)
        bad += [f"{rel}:{n}: {msg}" for n, _, msg in violations(text, ctx)]
        files[f"src/f64/{name}.cyr"] = HEADER.format(name=name) + transform(text, ctx.consts, ctx.keep)
        for ext in TEST_EXTS:
            trel = f"tests/{name}{ext}"
            if not os.path.isfile(os.path.join(root, trel)):
                continue
            ttext = read_text(root, trel)
            bad += [f"{trel}:{n}: {msg}" for n, _, msg in violations(ttext, ctx, False, set(tiers))]
            files[f"tests/f64/{name}{ext}"] = (TEST_HEADER.format(name=name, ext=ext, what=WHAT[ext])
                                               + transform(ttext, ctx.consts, ctx.keep, set(tiers)))
    for path, text in sorted(files.items()):
        for n, line in enumerate(text.split("\n")[:2], 1):  # the header: violations() checks the rest
            if len(line) > LINT_WIDTH:
                bad.append(f"{path}:{n}: the generated header is {len(line)} columns, past cyrius lint's "
                           f"{LINT_WIDTH}: the module's name is too long for it")
    return files, bad


def bundles(root):
    """{section: [src paths]} of every `[lib]` and `[lib.<name>]` modules list in cyrius.cyml, in file order (gen.py's
    reader: comments dropped, a list ends at the next section)."""
    out, section, body = {}, None, []

    def close():
        if section is not None:
            m = re.match(r"modules\s*=\s*\[(.*)\]\s*$", " ".join(body), re.S)
            out[section] = re.findall(r'"(src/[^"]+\.cyr)"', m.group(1)) if m else []

    for ln in read_text(root, "cyrius.cyml").splitlines():
        head = re.match(r"\s*\[([\w.]+)\]\s*(#.*)?$", ln)
        if head:
            close()
            section, body = (head.group(1), []) if re.fullmatch(r"lib(\.[\w]+)?", head.group(1)) else (None, [])
            continue
        code = ln.split("#", 1)[0].strip()
        if section is not None and code:
            body.append(code)
    close()
    return out


def unbundled(root):
    """The tier modules and src/*_shared.cyr / *_data.cyr files no bundle of cyrius.cyml lists: no build compiles
    them, so neither does --build."""
    listed = {p for paths in bundles(root).values() for p in paths}
    want = [f"src/{m}.cyr" for m in tier_modules(root)]
    want += [p for p in shared_paths(root) if p.endswith(("_shared.cyr", "_data.cyr"))]
    return [p for p in sorted(want) if p not in listed]


def on_disk(root):
    """Every file under src/f64/ and tests/f64/, repo-relative, sorted."""
    out = []
    for d in ("src/f64", "tests/f64"):
        full = os.path.join(root, d)
        if os.path.isdir(full):
            for dirpath, _, names in os.walk(full):
                for f in names:
                    out.append(os.path.relpath(os.path.join(dirpath, f), root).replace(os.sep, "/"))
    return sorted(out)


def check_problems(root, required=TWINS_REQUIRED):
    """(problems, the summary line) of --check on the tree at root, required standing for TWINS_REQUIRED."""
    ctx = Context(root)
    files, bad = generate(root, ctx)
    bad += [f"integrity: {p}" for p in ctx.integrity()]
    bad += [f"{p}: in no [lib] or [lib.*] bundle of cyrius.cyml, so no build compiles it" for p in unbundled(root)]
    tiers = tier_modules(root)
    for m in sorted(required - set(tiers)):
        bad.append(f"TWINS_REQUIRED names {m}, which is no tier module")
    by_module = {}
    for path in files:
        by_module.setdefault(os.path.basename(path).split(".")[0], []).append(path)
    current, waiting = 0, 0
    for path, text in sorted(files.items()):
        full = os.path.join(root, path)
        stem = os.path.basename(path).split(".")[0]
        if os.path.isfile(full):
            if read_bytes(full) != text.encode("utf-8"):
                bad.append(f"{path}: stale, differs from a fresh transform (regenerate: {REGENERATE})")
            else:
                current += 1
        elif stem in required:
            bad.append(f"{path}: missing (TWINS_REQUIRED lists {stem}; generate: {REGENERATE})")
        elif any(os.path.isfile(os.path.join(root, p)) for p in by_module[stem]):
            bad.append(f"{path}: missing, though another twin of {stem} exists (a module's twins come together; "
                       f"generate: {REGENERATE})")
        else:
            waiting += 1
    for path in on_disk(root):
        if path not in files:
            bad.append(f"{path}: no f32 source (a twin of no tier module, suite, bench or fuzz harness)")
    summary = (f"{len(tiers)} tier modules, {len(shared_paths(root))} shared files; {current} twins current, "
               f"{waiting} not generated (ADR 012 Decision 3: TWINS_REQUIRED lists {len(required)})")
    return bad, summary


def check(root):
    bad, summary = check_problems(root)
    if bad:
        print("gen_f64 --check:\n  " + "\n  ".join(bad))
        print(f"gen_f64 --check: {len(bad)} problem{'s' if len(bad) != 1 else ''}")
        return 1
    print(f"gen_f64 --check: ok ({summary})")
    return 0


def write(root, quiet=False):
    """Write mode: every twin whose bytes differ, or nothing when a source breaks the rules; 1 for a refusal or an
    orphan (reported, never deleted)."""
    say = (lambda s: None) if quiet else print
    ctx = Context(root)
    files, bad = generate(root, ctx)
    bad += [f"integrity: {p}" for p in ctx.integrity()]
    if bad:
        say("gen_f64: nothing written; the f32 tier breaks the conventions:\n  " + "\n  ".join(bad))
        return 1
    changed = 0
    for path, text in sorted(files.items()):
        full = os.path.join(root, path)
        if os.path.isfile(full) and read_bytes(full) == text.encode("utf-8"):
            continue
        write_bytes(full, text)
        changed += 1
        say(f"gen_f64: wrote {path}")
    orphans = [p for p in on_disk(root) if p not in files]
    for p in orphans:
        say(f"gen_f64: {p} has no f32 source; remove it (nothing is deleted here)")
    say(f"gen_f64: {len(files)} twins current, {changed} rewritten")
    return 1 if orphans else 0


def file_header(src, dst):
    """--file's header for the twin dst of src (named after dst, the file it heads), and a problem for each of its
    lines wider than cyrius lint allows (violations() checks the rest). Its first line is 62 + len(basename(dst)) +
    len(src) characters and its second 54, so it is refused when basename(dst) and src together pass 58."""
    head = FILE_HEADER.format(name=os.path.basename(dst), src=src)
    return head, [f"{dst}:{n}: the generated header is {len(line)} columns, past cyrius lint's {LINT_WIDTH}: the "
                  "paths are too long for it" for n, line in enumerate(head.split("\n")[:2], 1)
                  if len(line) > LINT_WIDTH]


def one_file(root, src, dst, quiet=False):
    """--file: one f32-tier file (a module) to its f64 twin, with the rules checked and nothing written on a refusal.
    A relative src or dst is taken from the root, not from the working directory (an absolute one as it is), and the
    header names src by its path from the root, so the twin's text does not depend on where the script runs."""
    say = (lambda s: None) if quiet else print
    src, dst = (os.path.relpath(os.path.join(root, p), root) for p in (src, dst))
    full_src, full_dst = os.path.join(root, src), os.path.join(root, dst)
    if os.path.realpath(full_src) == os.path.realpath(full_dst) or (
            os.path.exists(full_src) and os.path.exists(full_dst) and os.path.samefile(full_src, full_dst)):
        say(f"gen_f64 --file: OUT {dst} is IN {src} (one file, a link included): the twin would replace its source")
        return 2
    ctx = Context(root)
    text = read_text(root, src)
    bad = violations(text, ctx)
    if bad:
        say(f"gen_f64 --file: {src} breaks the conventions:\n  " + "\n  ".join(f"{src}:{n}: {m}" for n, _, m in bad))
        return 1
    head, wide = file_header(src, dst)
    if wide:
        say(f"gen_f64 --file: {dst}'s header is too wide:\n  " + "\n  ".join(wide))
        return 1
    write_bytes(os.path.join(root, dst), head + transform(text, ctx.consts, ctx.keep))
    say(f"gen_f64 --file: wrote {dst}")
    return 0


# ── the self-test ──

SAMPLE_SHARED = """\
# sample_shared.cyr — the sample module's precision-free part (scripts/gen_f64.py --self-test and --build): shared by
# both tiers, never transformed, as a module's `src/<module>_shared.cyr` is.

# The sample's kinds: append-only members with explicit values, never renumbered.
enum BhvSampleKind {
    BHV_SAMPLE_KIND_CALM = 0;
    BHV_SAMPLE_KIND_ALERT = 1;
}

# The number of BhvSampleKind members.
const BHV_SAMPLE_KIND_COUNT = 2;

# A kind's name, or "?" for a value that is no member.
#must_use
#pure
fn _bhv_sample_kind_name(k): i64 {
    if (k == BHV_SAMPLE_KIND_CALM) { return "calm"; }
    if (k == BHV_SAMPLE_KIND_ALERT) { return "alert"; }
    return "?";
}

# A precision-free helper with a tuple return: (k, its name's length).
#must_use
fn _bhv_sample_kind_len(k): (i64, i64) {
    var name = _bhv_sample_kind_name(k);
    return (k, strlen(name));
}

# An f32-only helper with no f64 twin (as a shared printer of f32 text may be): a tier module may not call it, since
# the transform would keep it in the f64 tier. So with an f32 global.
var _BHV_SAMPLE_SCALE: f32 = 0.5;

# x scaled by _BHV_SAMPLE_SCALE, as bits (f32).
#must_use
fn _bhv_sample_scaled(x: f32): i64 {  # f32
    var k: f32 = _BHV_SAMPLE_SCALE;
    var r: f32 = x * k;
    return r;
}

# A public f32 global and a struct of f32 fields, neither with an f64 twin: kept by the transform, so refused in a tier
# module (a float constant is gen.py's, with its BHV64_ twin; a module's float struct is its own, renamed).
var BHV_SAMPLE_GAIN: f32 = 0.25;

struct BhvSamplePair {
    a: f32;
    b: f32;
}
"""

SAMPLE_F32 = """\
# sample.cyr — a sample f32-tier module: each of CLAUDE.md's f32 conventions once (scripts/gen_f64.py --self-test).
#
# A bhv_sample_* name, a BhvSampleMood and an `f32` here (as bits (f32)) become the f64 tier's; a file name such as
# I/2026-11-15-f32-returns-consts-and-f16 or a path such as glam's f32/vec3.rs does not, nor _bhv_sample_kind_name,
# the shared part's. _bhv_cr_expf and BHV_BELIEF_REINFORCE_DELTA are renamed here as in the code.

struct BhvSampleMood {
    joy: f32;
    arousal: f32;
    half_life_secs: f64;
}

# The decay factor 1 − 2^(−elapsed / half-life), as bits (f32): the power in f64, narrowed once (`as f32`), and the
# subtraction in f32, as `apply_decay` computes it (rust-old/src/mood/types.rs:338).
#must_use
fn bhv_sample_decay_factor(p: *BhvSampleMood, elapsed_secs: f64): i64 {  # f32
    var e: f64 = -elapsed_secs;
    var q: f64 = e / p.half_life_secs;
    var w: f64 = _bhv64_cr_pow(2.0, q);
    var n: f32 = _bhv_narrow(w);
    var r: f32 = f32_from(1.0) - n;
    return r;
}

# Adds `amount` to joy, mapped into [−1, 1] with NaN to 0 (_bhv_clamp_or), stores it and returns it as bits (f32).
fn bhv_sample_stimulate(p: *BhvSampleMood, amount: f32): i64 {  # f32
    var j: f32 = p.joy + amount;
    var c: f32 = _bhv_clamp_or(j, f32_from(-1.0), f32_from(1.0), f32_from(0.0));
    p.joy = c;
    return c;
}

# e^(−k·x) with k the belief reinforcement delta (a float constant), as bits (f32).
#must_use
#pure
fn bhv_sample_falloff(x: f32): i64 {  # f32
    var k: f32 = BHV_BELIEF_REINFORCE_DELTA;
    var a: f32 = -k * x;
    var e: f32 = _bhv_cr_expf(a);
    return e;
}

# ln of the geometric mean of three, product^(1 / 3) (intuition.rs:457's form), as bits (f32).
#must_use
fn bhv_sample_geo_log(a: f32, b: f32, c: f32): i64 {  # f32
    var p: f32 = a * b * c;
    var n: f32 = _bhv_of_int(3);
    var one: f32 = f32_from(1.0);
    var t: f32 = one / n;
    var g: f32 = _bhv_cr_powf(p, t);
    var l: f32 = _bhv_cr_logf(g);
    return l;
}

# 1 when joy is above the active threshold and above 0.1, else 0; a NaN compares as unordered.
#must_use
fn bhv_sample_is_active(p: *BhvSampleMood): i64 {
    var t: f32 = BHV_AFFECTIVE_ACTIVE_THRESHOLD;
    var j: f32 = p.joy;
    var o = _bhv_partial_cmp(j, t);
    if (o == BHV_CMP_UNORDERED) { return 0; }
    if (j > f32_from(0.1) && o > 0) { return 1; }
    return 0;
}

# ceil(dt / max_dt) as u32, capped at the damping sub-step limit (an integer constant, shared by both tiers).
#must_use
fn bhv_sample_substeps(dt: f32, max_dt: f32): i64 {
    var q: f32 = dt / max_dt;
    var c: f32 = _bhv_ceil(q);
    var n = _bhv_to_u32(c);
    if (n > BHV_MOOD_DAMPING_MAX_SUBSTEPS) { n = BHV_MOOD_DAMPING_MAX_SUBSTEPS; }
    return n;
}

# The mean of v[0 .. 3), summed in order from −0.0 (Rust's `Sum` for floats starts there), as bits (f32).
#must_use
fn bhv_sample_mean3(v: *f32): i64 {  # f32
    var s: f32 = f32_from(-0.0);
    var i = 0;
    while (i < 3) {
        var x: f32 = v[i];
        s = s + x;
        i = i + 1;
    }
    var three: f32 = 3.0;
    var m: f32 = s / three;
    return m;
}

# x − (−1) and x · (−1), each one f32 operation, as bits (f32): a negative literal right of an operator.
#must_use
fn bhv_sample_negatives(x: f32): i64 {  # f32
    var a: f32 = x - f32_from(-1.0);
    var b: f32 = a * f32_from(-1.0);
    return b;
}

# The mean of a and b through a local f32[2], as bits (f32): a parenthesized sum has the sum's type.
public fn bhv_sample_pair_mean(a: f32, b: f32): i64 {  # f32
    var w: f32[2];
    w[0] = a;
    w[1] = b;
    var x: f32 = w[0];
    var y: f32 = w[1];
    var m: f32 = (x + y) * f32_from(0.5);
    return m;
}

# 1 when *v is below one half: the float behind a pointer is loaded into a typed local, then compared.
#must_use
fn bhv_sample_below_half(v: *f32): i64 {
    var x: f32 = *v;
    if (x < f32_from(0.5)) { return 1; }
    return 0;
}

# The bytes of n floats: sizeof follows the tier.
#must_use
fn bhv_sample_floats_bytes(n): i64 {
    return n * sizeof(f32);
}

# An f64 island: joy widened (Rust's `as f64`), times cos(phase) / τ, the same binary64 value in both tiers.
#must_use
fn bhv_sample_island(p: *BhvSampleMood, phase: f64): f64 {
    var j: f64 = _bhv_widen(p.joy);
    var c: f64 = _bhv64_cr_cos(phase);
    var tau: f64 = BHV64_CORE_TAU;
    var r: f64 = j * c / tau;
    return r;
}

# The kind: alert when arousal is past one half. The kind and its name are the shared part's, in both tiers.
#must_use
fn bhv_sample_kind(p: *BhvSampleMood): i64 {
    var a: f32 = p.arousal;
    var h: f32 = f32_from(0.5);
    if (a > h) { return BHV_SAMPLE_KIND_ALERT; }
    return BHV_SAMPLE_KIND_CALM;
}

# Prints two lines and returns the length of the kind's name: a string is data and stays as it is.
fn bhv_sample_describe(p: *BhvSampleMood): i64 {
    var k = bhv_sample_kind(p);
    println("bhv_sample: f32 # 0x7F 1e5 f32_from(x) _bhv_km_ shar_ BHV_BELIEF_REINFORCE_DELTA");
    var kk, len = _bhv_sample_kind_len(k);
    println(_bhv_sample_kind_name(kk));
    return len;
}

# A new mood: joy and arousal at rest, a one-hour half-life, then joy stimulated by −1.
fn bhv_sample_new(out: *BhvSampleMood) {
    out.joy = f32_from(0.0);
    out.arousal = f32_from(0.0);
    out.half_life_secs = 3600.0;
    var neg: f32 = f32_from(-1.0);
    var r: f32 = bhv_sample_stimulate(out, neg);
    return 0;
}
"""

SAMPLE_F64 = """\
# sample.cyr — a sample f64-tier module: each of CLAUDE.md's f64 conventions once (scripts/gen_f64.py --self-test).
#
# A bhv64_sample_* name, a Bhv64SampleMood and an `f64` here (as bits (f64)) become the f64 tier's; a file name such as
# I/2026-11-15-f32-returns-consts-and-f16 or a path such as glam's f32/vec3.rs does not, nor _bhv_sample_kind_name,
# the shared part's. _bhv64_cr_exp and BHV64_BELIEF_REINFORCE_DELTA are renamed here as in the code.

struct Bhv64SampleMood {
    joy: f64;
    arousal: f64;
    half_life_secs: f64;
}

# The decay factor 1 − 2^(−elapsed / half-life), as bits (f64): the power in f64, narrowed once (`as f64`), and the
# subtraction in f64, as `apply_decay` computes it (rust-old/src/mood/types.rs:338).
#must_use
fn bhv64_sample_decay_factor(p: *Bhv64SampleMood, elapsed_secs: f64): f64 {
    var e: f64 = -elapsed_secs;
    var q: f64 = e / p.half_life_secs;
    var w: f64 = _bhv64_cr_pow(2.0, q);
    var n: f64 = _bhv64_narrow(w);
    var r: f64 = 1.0 - n;
    return r;
}

# Adds `amount` to joy, mapped into [−1, 1] with NaN to 0 (_bhv64_clamp_or), stores it and returns it as bits (f64).
fn bhv64_sample_stimulate(p: *Bhv64SampleMood, amount: f64): f64 {
    var j: f64 = p.joy + amount;
    var c: f64 = _bhv64_clamp_or(j, -1.0, 1.0, 0.0);
    p.joy = c;
    return c;
}

# e^(−k·x) with k the belief reinforcement delta (a float constant), as bits (f64).
#must_use
#pure
fn bhv64_sample_falloff(x: f64): f64 {
    var k: f64 = BHV64_BELIEF_REINFORCE_DELTA;
    var a: f64 = -k * x;
    var e: f64 = _bhv64_cr_exp(a);
    return e;
}

# ln of the geometric mean of three, product^(1 / 3) (intuition.rs:457's form), as bits (f64).
#must_use
fn bhv64_sample_geo_log(a: f64, b: f64, c: f64): f64 {
    var p: f64 = a * b * c;
    var n: f64 = _bhv64_of_int(3);
    var one: f64 = 1.0;
    var t: f64 = one / n;
    var g: f64 = _bhv64_cr_pow(p, t);
    var l: f64 = _bhv64_cr_log(g);
    return l;
}

# 1 when joy is above the active threshold and above 0.1, else 0; a NaN compares as unordered.
#must_use
fn bhv64_sample_is_active(p: *Bhv64SampleMood): i64 {
    var t: f64 = BHV64_AFFECTIVE_ACTIVE_THRESHOLD;
    var j: f64 = p.joy;
    var o = _bhv64_partial_cmp(j, t);
    if (o == BHV_CMP_UNORDERED) { return 0; }
    if (j > 0.1 && o > 0) { return 1; }
    return 0;
}

# ceil(dt / max_dt) as u32, capped at the damping sub-step limit (an integer constant, shared by both tiers).
#must_use
fn bhv64_sample_substeps(dt: f64, max_dt: f64): i64 {
    var q: f64 = dt / max_dt;
    var c: f64 = _bhv64_ceil(q);
    var n = _bhv64_to_u32(c);
    if (n > BHV_MOOD_DAMPING_MAX_SUBSTEPS) { n = BHV_MOOD_DAMPING_MAX_SUBSTEPS; }
    return n;
}

# The mean of v[0 .. 3), summed in order from −0.0 (Rust's `Sum` for floats starts there), as bits (f64).
#must_use
fn bhv64_sample_mean3(v: *f64): f64 {
    var s: f64 = -0.0;
    var i = 0;
    while (i < 3) {
        var x: f64 = v[i];
        s = s + x;
        i = i + 1;
    }
    var three: f64 = 3.0;
    var m: f64 = s / three;
    return m;
}

# x − (−1) and x · (−1), each one f64 operation, as bits (f64): a negative literal right of an operator.
#must_use
fn bhv64_sample_negatives(x: f64): f64 {
    var a: f64 = x - -1.0;
    var b: f64 = a * -1.0;
    return b;
}

# The mean of a and b through a local f64[2], as bits (f64): a parenthesized sum has the sum's type.
public fn bhv64_sample_pair_mean(a: f64, b: f64): f64 {
    var w: f64[2];
    w[0] = a;
    w[1] = b;
    var x: f64 = w[0];
    var y: f64 = w[1];
    var m: f64 = (x + y) * 0.5;
    return m;
}

# 1 when *v is below one half: the float behind a pointer is loaded into a typed local, then compared.
#must_use
fn bhv64_sample_below_half(v: *f64): i64 {
    var x: f64 = *v;
    if (x < 0.5) { return 1; }
    return 0;
}

# The bytes of n floats: sizeof follows the tier.
#must_use
fn bhv64_sample_floats_bytes(n): i64 {
    return n * sizeof(f64);
}

# An f64 island: joy widened (Rust's `as f64`), times cos(phase) / τ, the same binary64 value in both tiers.
#must_use
fn bhv64_sample_island(p: *Bhv64SampleMood, phase: f64): f64 {
    var j: f64 = _bhv64_widen(p.joy);
    var c: f64 = _bhv64_cr_cos(phase);
    var tau: f64 = BHV64_CORE_TAU;
    var r: f64 = j * c / tau;
    return r;
}

# The kind: alert when arousal is past one half. The kind and its name are the shared part's, in both tiers.
#must_use
fn bhv64_sample_kind(p: *Bhv64SampleMood): i64 {
    var a: f64 = p.arousal;
    var h: f64 = 0.5;
    if (a > h) { return BHV_SAMPLE_KIND_ALERT; }
    return BHV_SAMPLE_KIND_CALM;
}

# Prints two lines and returns the length of the kind's name: a string is data and stays as it is.
fn bhv64_sample_describe(p: *Bhv64SampleMood): i64 {
    var k = bhv64_sample_kind(p);
    println("bhv_sample: f32 # 0x7F 1e5 f32_from(x) _bhv_km_ shar_ BHV_BELIEF_REINFORCE_DELTA");
    var kk, len = _bhv_sample_kind_len(k);
    println(_bhv_sample_kind_name(kk));
    return len;
}

# A new mood: joy and arousal at rest, a one-hour half-life, then joy stimulated by −1.
fn bhv64_sample_new(out: *Bhv64SampleMood) {
    out.joy = 0.0;
    out.arousal = 0.0;
    out.half_life_secs = 3600.0;
    var neg: f64 = -1.0;
    var r: f64 = bhv64_sample_stimulate(out, neg);
    return 0;
}
"""

# The names the expected text assumes: kept (the shared part's, no twin) and the float constants. --self-test checks
# that this checkout's shared files classify every name of the sample the same way.
SAMPLE_KEEP = frozenset({"_bhv_sample_kind_name", "_bhv_sample_kind_len", "BhvSampleKind"})
SAMPLE_CONSTS = frozenset({"BELIEF_REINFORCE_DELTA", "AFFECTIVE_ACTIVE_THRESHOLD"})

# Each form the conventions refuse: (what, a tier module's text, its refusals as [(line, key)]).
REFUSED = [
    ("a vendored internal", "fn bhv_t(x: f64): f64 {\n    var y: f64 = _bhv_km_cr_exp(x);\n    return y;\n}",
     [(2, "km")]),
    ("a vendored table", "fn bhv_t(): i64 {\n    return _BHV_KM_CR_EXP_L1;\n}", [(2, "km")]),
    ("a crf32.cyr internal", "fn bhv_t(d: f64): i64 {\n    return _bhv_sign(d);\n}", [(2, "crf32-internal")]),
    ("f32_to", "fn bhv_t(x: f32): f64 {\n    var d: f64 = f32_to(x);\n    return d;\n}", [(2, "f32-builtin")]),
    ("an f32 vector", "fn bhv_t(): i64 {\n    var v: f32v4;\n    return 0;\n}", [(2, "f32-builtin")]),
    ("load32 and a mask", "fn bhv_t(x: f32): i64 {\n    var b = load32(&x);\n    return b & 0x7FFFFFFF;\n}",
     [(2, "load32"), (3, "hex")]),
    ("a non-literal f32_from", "fn bhv_t(d: f64): i64 {  # f32\n    var y: f32 = f32_from(d);\n    return y;\n}",
     [(2, "f32_from")]),
    ("an expression in f32_from",
     "fn bhv_t(): i64 {  # f32\n    var y: f32 = f32_from(0.0 - 1.0);\n    return y;\n}", [(2, "f32_from")]),
    ("an exponent literal", "fn bhv_t(): f64 {\n    var e: f64 = 1.5e3;\n    return e;\n}", [(2, "exponent")]),
    ("an uncalled _bhv_cr_*f", "fn bhv_t(x: f32): i64 {  # f32\n    var e: f32 = _bhv_cr_expf (x);\n    return e;\n}",
     [(2, "uncalled-cr")]),
    ("a marker on a wrapped signature", "fn bhv_t(a: f32,\n        b: f32): i64 {  # f32\n    return a;\n}",
     [(2, "marker")]),
    ("a marker on an f64 fn", "fn bhv_t(x: f64): f64 {  # f32\n    return x;\n}", [(1, "marker")]),
    ("a kept name that takes f32", "fn bhv_t(x: f32): i64 {  # f32\n    var y: f32 = _bhv_sample_scaled(x);\n"
                                   "    return y;\n}", [(2, "banned")]),
    ("a shared f32 global", "fn bhv_t(): i64 {  # f32\n    var k: f32 = _BHV_SAMPLE_SCALE;\n    return k;\n}",
     [(2, "banned")]),
    ("a crf32.cyr internal that takes bits", "fn bhv_t(y: f64): i64 {\n    return _bhv_f32_is_mid(y);\n}",
     [(2, "crf32-internal")]),
    ("a sibling's name", "fn bhv_t(x: f32): i64 {  # f32\n    var r: f32 = shar_muscle_x(x);\n    return r;\n}",
     [(2, "sibling")]),
    ("a stdlib transcendental", "fn bhv_t(d: f64): f64 {\n    var e: f64 = f64_exp(d);\n    return e;\n}",
     [(2, "stdlib-cr")]),
    ("the stdlib's max", "fn bhv_t(a: f64, b: f64): f64 {\n    var m: f64 = f64_max(a, b);\n    return m;\n}",
     [(2, "stdlib-nan")]),
    ("a size assertion", "struct BhvT { x: f32; }\n#assert sizeof(BhvT) == 4\n", [(2, "assert")]),
    ("a #define", "#define BHV_T_LEVEL 2\n", [(1, "define")]),
    ("a CR", "fn bhv_t(): i64 {\r\n    return 0;\r\n}", [(1, "cr"), (2, "cr")]),
    ("an f32 const", "const BHV_T_K: f32 = 0.5;\n", [(1, "const-f32")]),
    ("a const", "const BHV_T_N = 3;\n", [(1, "const")]),
    ("an enum", "enum BhvT {\n    BHV_T_A = 0;\n}\n", [(1, "enum")]),
    ("a BHV_ global", "var BHV_T_K: f32 = 0.5;\n", [(1, "bhv-global")]),
    ("an unprefixed name", "fn helper(): i64 {\n    return 0;\n}\n", [(1, "kept-def")]),
    ("an f64-tier name", "fn _bhv64_t(x: f64): f64 {\n    return x;\n}\n", [(1, "f64-def")]),
    ("a shared file's name", "fn _bhv_clamp(x: f32, lo: f32, hi: f32): i64 {  # f32\n    return x;\n}\n",
     [(1, "redef")]),
    ("a twin a shared file defines", "fn _bhv_fmod(x: f32, y: f32): i64 {  # f32\n    return x;\n}\n",
     [(1, "twin-clash")]),
    ("P1-04.40: a comparison", "fn bhv_t(x: f32): i64 {\n    if (x < 0.5) { return 1; }\n    return 0;\n}",
     [(2, "lit-f32")]),
    ("P1-04.40: an equality", "fn bhv_t(x: f32): i64 {\n    if (x == 1) { return 1; }\n    return 0;\n}",
     [(2, "lit-f32")]),
    ("P1-04.40: arithmetic", "fn bhv_t(x: f32): i64 {  # f32\n    var y: f32 = x * 2.0;\n    return y;\n}",
     [(2, "lit-f32")]),
    ("P1-04.40: a compound assignment",
     "fn bhv_t(x: f32): i64 {  # f32\n    var y: f32 = x;\n    y += 0.5;\n    return y;\n}", [(3, "lit-f32")]),
    ("P1-04.40: a field", "struct BhvT { a: f32; }\nfn bhv_t(p: *BhvT): i64 {\n    if (p.a >= -1.0) { return 1; }\n"
                          "    return 0;\n}", [(3, "lit-f32")]),
    ("P1-04.40: a constant", "fn bhv_t(): i64 {\n    var g: f32 = BHV_GROWTH_MIN_THRESHOLD;\n"
                             "    if (g != 0.1) { return 1; }\n    return 0;\n}", [(3, "lit-f32")]),
    ("an integer right of an f64", "fn bhv_t(d: f64): i64 {\n    if (d < 1) { return 1; }\n    return 0;\n}",
     [(2, "int-f64")]),
    ("f32 and f64 in one comparison", "fn bhv_t(x: f32, d: f64): i64 {\n    if (x < d) { return 1; }\n    return 0;\n}",
     [(2, "mix")]),
    ("an f32 fn's bits as an operand", "fn bhv_t(x: f32, y: f32): i64 {\n    if (_bhv_abs(x) < y) { return 1; }\n"
                                       "    return 0;\n}", [(2, "f32ret-operand")]),
    ("a builtin left of a comparison", "fn bhv_t(d: f64): i64 {\n    if (f64_sqrt(d) < d) { return 1; }\n"
                                       "    return 0;\n}", [(2, "builtin-cmp")]),
    ("an f32 fn's bits bound untyped", "fn bhv_t(x: f32): i64 {\n    var r = _bhv_abs(x);\n    return r;\n}",
     [(2, "f32ret-untyped")]),
    ("an f32 into an f64 variable", "fn bhv_t(x: f32): f64 {\n    var d: f64 = x;\n    return d;\n}", [(2, "widen")]),
    ("an f64 into an f32 variable", "fn bhv_t(d: f64): i64 {  # f32\n    var y: f32 = d;\n    return y;\n}",
     [(2, "narrow")]),
    ("an f32 for an f64 parameter", "fn bhv_t(x: f32): f64 {\n    var e: f64 = _bhv64_cr_exp(x);\n    return e;\n}",
     [(2, "widen")]),
    ("an f32 into an f64 field", "struct BhvT { h: f64; }\nfn bhv_t(p: *BhvT, x: f32) {\n    p.h = x;\n"
                                 "    return 0;\n}", [(3, "widen")]),
    ("an f32 stored through an *f64", "fn bhv_t(p: *f64, x: f32) {\n    *p = x;\n    return 0;\n}", [(2, "widen")]),
    ("a literal left of an f32", "fn bhv_t(x: f32): i64 {  # f32\n    var y: f32 = 1.0 - x;\n    return y;\n}",
     [(2, "lit-left")]),
    ("0 - x on an f64", "fn bhv_t(d: f64): f64 {\n    var y: f64 = 0 - d;\n    return y;\n}", [(2, "lit-left")]),
    ("an f32 returned as an f64", "fn bhv_t(x: f32): f64 {\n    return x;\n}", [(2, "widen")]),
    ("an f32 returned unmarked", "fn bhv_t(x: f32): i64 {\n    return x;\n}", [(2, "unmarked")]),
    ("an f64 returned undeclared", "fn bhv_t(d: f64) {\n    return d;\n}", [(2, "undeclared-f64")]),
    ("a literal returned as f32 bits", "fn bhv_t(): i64 {  # f32\n    return 0.5;\n}", [(2, "lit-return")]),
    ("an f64 returned as f32 bits", "fn bhv_t(d: f64): i64 {  # f32\n    return d;\n}", [(2, "narrow")]),
    ("a % on floats", "fn bhv_t(x: f32, y: f32): i64 {  # f32\n    var r: f32 = x % y;\n    return r;\n}",
     [(2, "bitop")]),
    ("a bit and on a float", "fn bhv_t(d: f64): i64 {\n    var b = d & 1;\n    return b;\n}", [(2, "bitop")]),
    ("a float's bits through load64", "fn bhv_t(d: f64): i64 {\n    return load64(&d);\n}", [(2, "bitop")]),
    ("a float tested by if", "fn bhv_t(x: f32): i64 {\n    if (x) { return 1; }\n    return 0;\n}", [(2, "truth")]),
    ("a float tested by !", "fn bhv_t(x: f32): i64 {\n    var b = !x;\n    return b;\n}", [(2, "truth")]),
    ("a float tested by &&", "fn bhv_t(x: f32, n): i64 {\n    if (n > 0 && x) { return 1; }\n    return 0;\n}",
     [(2, "truth")]),
    # A whole operand tested for truth, a chain included (measured at 6.7.18: each tests the bits, −0.0 true).
    ("a float chain tested by if", "fn bhv_t(a: f32, b: f32): i64 {\n    if (a * b) { return 1; }\n    return 0;\n}",
     [(2, "truth")]),
    ("a float chain tested by while", "fn bhv_t(a: f32, b: f32): i64 {\n    while (a - b) { return 1; }\n"
                                      "    return 0;\n}", [(2, "truth")]),
    ("a float chain tested by for", "fn bhv_t(a: f32, b: f32): i64 {\n    var i = 0;\n"
                                    "    for (i = 0; a * b; i = i + 1) { return 1; }\n    return 0;\n}",
     [(3, "truth")]),
    ("a float chain left of &&", "fn bhv_t(a: f32, b: f32, n: i64): i64 {\n    if (a * b && n > 0) { return 1; }\n"
                                 "    return 0;\n}", [(2, "truth")]),
    ("a float chain right of &&", "fn bhv_t(a: f32, b: f32, n: i64): i64 {\n    if (n > 0 && a * b) { return 1; }\n"
                                  "    return 0;\n}", [(2, "truth")]),
    ("a float chain between && and ||", "fn bhv_t(a: f32, b: f32, n: i64): i64 {\n"
                                        "    if (n > 0 && a + b || n < 0) { return 1; }\n    return 0;\n}",
     [(2, "truth")]),
    ("an f32 fn's bits tested by if", "fn bhv_g(x: f32): i64 {  # f32\n    return x;\n}\nfn bhv_t(x: f32): i64 {\n"
                                      "    if (bhv_g(x)) { return 1; }\n    return 0;\n}", [(5, "truth")]),
    ("an additive chain right of &&", "fn bhv_t(a: f32, b: f32, n: i64): i64 {\n    if (n > 0 && a + b) { return 1; }\n"
                                      "    return 0;\n}", [(2, "truth")]),
    ("a float right of && before , and ;", "fn bhv_t(y: f32, m: i64, n: i64, x: f32): i64 {\n    var r = n > 0 && x;\n"
                                           "    return bhv_t(y, n > 0 && x, n, x);\n}", [(2, "truth"), (3, "truth")]),
    ("an f64 tested by !", "fn bhv_t(d: f64): i64 {\n    if (!d) { return 0; }\n    return 1;\n}", [(2, "truth")]),
    ("a negated float right of &&", "fn bhv_t(x: f32, n: i64): i64 {\n    if (n > 0 && -x) { return 1; }\n"
                                    "    return 0;\n}", [(2, "truth")]),
    ("a negated float left of &&", "fn bhv_t(x: f32, n: i64): i64 {\n    if (-x && n > 0) { return 1; }\n"
                                   "    return 0;\n}", [(2, "truth")]),
    ("an f64 chain returned through ||", "fn bhv_t(d: f64, e: f64, n: i64): i64 {\n    return d * e || n;\n}",
     [(2, "truth")]),
    ("a float masked left of &&", "fn bhv_t(x: f32, n: i64): i64 {\n    if (n & x && n > 0) { return 1; }\n"
                                  "    return 0;\n}", [(2, "bitop")]),
    ("an untyped float literal", "fn bhv_t(): i64 {\n    var c = 0.5;\n    return 0;\n}", [(2, "untyped-float")]),
    ("an untyped f32_from", "fn bhv_t(): i64 {\n    var c = f32_from(0.5);\n    return 0;\n}", [(2, "untyped-float")]),
    # Expressions in a slot: typed by their first operand, as the compiler types them.
    ("an f32 expression into an f64 variable", "fn bhv_t(a: f32, b: f32): f64 {\n    var w: f64 = a * b;\n"
                                               "    return w;\n}", [(2, "widen")]),
    ("an f64 expression returned as f32 bits", "fn bhv_t(d: f64, e: f64): i64 {  # f32\n    return d * e;\n}",
     [(2, "narrow")]),
    ("an f32 expression returned as an f64", "fn bhv_t(a: f32, b: f32): f64 {\n    return a * b;\n}", [(2, "widen")]),
    ("an f32 expression for an f64 parameter", "fn bhv_t(a: f32, b: f32): f64 {\n"
                                               "    var e: f64 = _bhv64_cr_exp(-a * b);\n    return e;\n}",
     [(2, "widen")]),
    ("an f32 expression into an f64 field", "struct BhvT { h: f64; }\nfn bhv_t(p: *BhvT, x: f32) {\n"
                                            "    p.h = (x + x);\n    return 0;\n}", [(3, "widen")]),
    # P1-04.40 through parentheses and a deref.
    ("a parenthesized left operand", "fn bhv_t(a: f32, b: f32): i64 {\n    if ((a + b) < 0.5) { return 1; }\n"
                                     "    return 0;\n}", [(2, "lit-f32")]),
    ("a deref left operand", "fn bhv_t(v: *f32): i64 {\n    if (*v < 0.5) { return 1; }\n    return 0;\n}",
     [(2, "deref-operand")]),
    ("a deref right operand", "fn bhv_t(x: f32, v: *f32): i64 {  # f32\n    var y: f32 = x * -*v;\n    return y;\n}",
     [(2, "deref-operand")]),
    ("an f64 deref compared", "fn bhv_t(v: *f64, h: f64): i64 {\n    if (*v < h) { return 1; }\n    return 0;\n}",
     [(2, "deref-operand")]),
    ("a parenthesized literal", "fn bhv_t(a: f32): i64 {\n    if (a < (0.5)) { return 1; }\n    return 0;\n}",
     [(2, "lit-f32")]),
    # Integers against floats: an integer constant, an enum member, an i64, an integer local.
    ("an integer constant right of an f32", "fn bhv_t(x: f32): i64 {\n    if (x > BHV_CMP_UNORDERED) { return 1; }\n"
                                            "    return 0;\n}", [(2, "int-mix")]),
    ("an enum member right of an f32", "fn bhv_t(x: f32): i64 {\n    if (x == BHV_SAMPLE_KIND_ALERT) { return 1; }\n"
                                       "    return 0;\n}", [(2, "int-mix")]),
    ("an i64 right of an f32", "fn bhv_t(x: f32, n: i64): i64 {\n    if (x < n) { return 1; }\n    return 0;\n}",
     [(2, "int-mix")]),
    ("an integer local times an f32", "fn bhv_t(x: f32): i64 {  # f32\n    var n = 3;\n    var y: f32 = n * x;\n"
                                      "    return y;\n}", [(3, "int-mix")]),
    ("an i64 right of an f64", "fn bhv_t(d: f64, n: i64): i64 {\n    if (d < n) { return 1; }\n    return 0;\n}",
     [(2, "int-mix")]),
    # Untyped bindings the compiler makes integers (measured): only a bare name, a field or a `: f64` call is typed.
    ("a negated f32 bound untyped", "fn bhv_t(x: f32): i64 {\n    var u = -x;\n    return 0;\n}",
     [(2, "untyped-float")]),
    ("an f32 element bound untyped", "fn bhv_t(v: *f32): i64 {\n    var u = v[1];\n    return 0;\n}",
     [(2, "untyped-float")]),
    ("a deref bound untyped", "fn bhv_t(v: *f32): i64 {\n    var u = *v;\n    return 0;\n}", [(2, "untyped-float")]),
    ("an f32 expression bound untyped", "fn bhv_t(a: f32, b: f32): i64 {\n    var u = a * b;\n    return 0;\n}",
     [(2, "untyped-float")]),
    ("a builtin's result bound untyped", "fn bhv_t(d: f64): i64 {\n    var u = f64_sqrt(d);\n    return 0;\n}",
     [(2, "untyped-float")]),
    ("f32_from left of a comparison", "fn bhv_t(x: f32): i64 {\n    if (f32_from(0.0) < x) { return 1; }\n"
                                      "    return 0;\n}", [(2, "builtin-cmp")]),
    ("f64_from left of a comparison", "fn bhv_t(n: i64, e: f64): i64 {\n    if (f64_from(n) < e) { return 1; }\n"
                                      "    return 0;\n}", [(2, "builtin-cmp")]),
    # An operator's whole operands, by Cyrius's levels (measured: the integer comparisons here; ACCEPTED's chains).
    ("f32_from in parentheses left of a comparison", "fn bhv_t(x: f32): i64 {\n    if ((f32_from(0.5)) < x) {\n"
                                                     "        return 1;\n    }\n    return 0;\n}",
     [(2, "builtin-cmp")]),
    ("a negated f32_from left of a comparison", "fn bhv_t(x: f32): i64 {\n    if (-f32_from(0.5) < x) { return 1; }\n"
                                                "    return 0;\n}", [(2, "builtin-cmp")]),
    ("f32_from left of a comparison after &&", "fn bhv_t(x: f32, n: i64): i64 {\n"
                                               "    if (n > 0 && f32_from(0.0) < x) { return 1; }\n    return 0;\n}",
     [(2, "builtin-cmp")]),
    ("an `# f32` fn's bits left of a comparison", "fn bhv_t_f(x: f32): i64 {  # f32\n    return x;\n}\n"
                                                  "fn bhv_t(x: f32, y: f32): i64 {\n"
                                                  "    if (bhv_t_f(x) < y) { return 1; }\n    return 0;\n}",
     [(5, "f32ret-operand")]),
    ("a chain left of a literal", "fn bhv_t(a: f32, b: f32): i64 {\n    if (a * b < 0.5) { return 1; }\n"
                                  "    return 0;\n}", [(2, "lit-f32")]),
    ("a chain led by f32_from left of a literal", "fn bhv_t(a: f32): i64 {\n"
                                                  "    if (f32_from(0.5) * a < 0.5) { return 1; }\n    return 0;\n}",
     [(2, "lit-f32")]),
    ("an integer chain left of an f32", "fn bhv_t(x: f32, n: i64): i64 {\n    if (n * 2 < x) { return 1; }\n"
                                        "    return 0;\n}", [(2, "int-mix")]),
    ("a bit operation left of an f32", "fn bhv_t(x: f32, n: i64): i64 {\n    if (n & 1 < x) { return 1; }\n"
                                       "    return 0;\n}", [(2, "int-mix")]),
    ("a float's bits masked and compared", "fn bhv_t(x: f32, y: f32): i64 {\n    if (x & 1 < y) { return 1; }\n"
                                           "    return 0;\n}", [(2, "bitop"), (2, "int-mix")]),
    ("an f64 chain left of an f32", "fn bhv_t(x: f32, d: f64): i64 {\n    if (d * 2.0 < x) { return 1; }\n"
                                    "    return 0;\n}", [(2, "mix")]),
    ("a literal-led chain right of an f32", "fn bhv_t(x: f32, a: f32): i64 {\n    if (x < 0.5 * a) { return 1; }\n"
                                            "    return 0;\n}", [(2, "mix"), (2, "lit-left")]),
    ("a literal right of a tighter operator", "fn bhv_t(a: f32): i64 {  # f32\n"
                                              "    var r: f32 = a * 0.5 + f32_from(1.0);\n    return r;\n}",
     [(2, "lit-f32")]),
    ("a literal left of a tighter operator", "fn bhv_t(a: f32, b: f32): i64 {  # f32\n    var r: f32 = b + 2.0 * a;\n"
                                             "    return r;\n}", [(2, "mix"), (2, "lit-left")]),
    ("a deref inside a chain", "fn bhv_t(a: f32, v: *f32, b: f32): i64 {\n    if (a * *v < b) { return 1; }\n"
                               "    return 0;\n}", [(2, "deref-operand")]),
    ("an integer term in an f32 chain", "fn bhv_t(x: f32, n: i64): i64 {\n    if (x + n % 2 < 0.5) { return 1; }\n"
                                        "    return 0;\n}", [(2, "int-mix"), (2, "lit-f32")]),
    ("an f64 field right of an f32", "struct BhvT { h: f64; }\nfn bhv_t(p: *BhvT, x: f32): i64 {\n"
                                     "    if (x < p.h) { return 1; }\n    return 0;\n}", [(3, "mix")]),
    ("a float chain masked and compared", "fn bhv_t(a: f32, b: f32, x: f32): i64 {\n"
                                          "    if (a + b & 1 < x) { return 1; }\n    return 0;\n}",
     [(2, "bitop"), (2, "int-mix")]),
    ("an f64 builtin's chain left of an f32", "fn bhv_t(d: f64, e: f64, x: f32): i64 {\n"
                                              "    if (f64_sqrt(d) * e < x) { return 1; }\n    return 0;\n}",
     [(2, "mix")]),
    ("a compound assignment through a deref", "fn bhv_t(v: *f32, a: f32) {\n    *v += a;\n    return 0;\n}",
     [(2, "deref-operand")]),
    ("an f32 fn's bits right of a comparison", "fn bhv_t(x: f32, y: f32): i64 {\n"
                                               "    if (x < _bhv_abs(y)) { return 1; }\n    return 0;\n}",
     [(2, "f32ret-operand")]),
    ("an integer masked with a float", "fn bhv_t(n: i64, d: f64): i64 {\n    var q = n & d;\n    return q;\n}",
     [(2, "bitop")]),
    ("a float remainder compared", "fn bhv_t(a: f32, b: f32): i64 {\n    if (a % b < 0.5) { return 1; }\n"
                                   "    return 0;\n}", [(2, "bitop")]),
    ("an integer inside an f32 sum", "fn bhv_t(x: f32, n: i64, y: f32): i64 {  # f32\n    var r: f32 = x + n - y;\n"
                                     "    return r;\n}", [(2, "int-mix")]),
    ("an f32 for a lib/math.cyr f64 fn", "fn bhv_t(x: f32, d: f64): i64 {\n    var s = f64_sign(x);\n    return s;\n}",
     [(2, "widen")]),
    # Shared names that hold f32 and the transform keeps.
    ("a shared BHV_ f32 global", "fn bhv_t(x: f32): i64 {  # f32\n    var k: f32 = BHV_SAMPLE_GAIN;\n"
                                 "    var r: f32 = x * k;\n    return r;\n}", [(2, "banned")]),
    ("a shared struct of f32 fields", "fn bhv_t(p: *BhvSamplePair): i64 {  # f32\n    var a: f32 = p.a;\n"
                                      "    return a;\n}", [(1, "banned")]),
    # The text itself.
    ("a line its twin widens past 120", "# " + " ".join(["bhv_t"] * 19) + "\nfn bhv_t(): i64 {\n    return 0;\n}",
     [(1, "width")]),
    ("a UTF-8 BOM", "﻿# a module\nfn bhv_t(): i64 {\n    return 0;\n}", [(1, "non-ascii")]),
    ("a BOM before a marked signature", "﻿fn bhv_t(x: f32): i64 {  # f32\n    return x;\n}", [(1, "non-ascii")]),
    ("a non-ASCII name", "fn bhv_t(): i64 {\n    var τ = 0;\n    return 0;\n}", [(2, "non-ascii")]),
    ("a lone CR after a comment", "# a comment\rvar bhv_t_hidden = 1;\nfn bhv_t(): i64 {\n    return 0;\n}",
     [(1, "cr")]),
]

# Forms in a suite, bench or fuzz harness (violations(module=False)): its own consts and unprefixed helpers are
# allowed (only a module's definitions are checked), the type-aware check is not.
SUITE_FORMS = [
    ("a suite's const and helper", "const N = 3;\nfn t_below(x: f32): i64 {\n    if (x < 0.5) { return 1; }\n"
                                   "    return 0;\n}", [(3, "lit-f32")]),
    ("a suite's unmarked f32 helper", "fn t_mid(a: f32, b: f32): i64 {\n    var m: f32 = a + b;\n    return m;\n}",
     [(3, "unmarked")]),
    ("a suite's expression into an f64", "fn t_w(a: f32): f64 {\n    return a * a;\n}", [(2, "widen")]),
    ("a suite's float const", "const K = 0.5;\nfn t_k(x: f32): i64 {\n    var u = K;\n    if (u < x) { return 1; }\n"
                              "    if (x < K) { return 1; }\n    return 0;\n}", [(4, "mix"), (5, "lit-f32")]),
]

# Forms the conventions accept: each tier module text must give no refusal.
ACCEPTED = [
    ("code inside a string", 'fn bhv_t(): i64 {\n    println("0x7F 1e5 f32_to( load32 _bhv_km_ # x < 0.5");\n'
                             '    return 0;\n}'),
    ("a string across lines", 'fn bhv_t(): i64 {\n    println("a \\\n0x7F # f32_to(");\n    return 0;\n}'),
    ("code inside a comment", "# 0x7F 1e5 f32_to( load32 _bhv_km_x shar_x f64_exp( #assert\nfn bhv_t(): i64 {\n"
                              "    return 0;\n}"),
    ("a char literal", "fn bhv_t(c): i64 {\n    if (c == '#') { return 1; }\n    return 0;\n}"),
    ("the literal and crossing forms",
     "fn bhv_t(x: f32, d: f64): i64 {  # f32\n"
     "    var a: f32 = f32_from(-1.5);\n"
     "    var b: f32 = 0.5;\n"
     "    var c: f32 = _bhv_clamp(x, 0.0, 1.0);\n"
     "    var e: f64 = d * 2.0;\n"
     "    var w: f64 = _bhv_widen(x);\n"
     "    var n: f32 = _bhv_narrow(d);\n"
     "    var u = x;\n"
     "    if (u < f32_from(1.0) && -x < a) { return b; }\n"
     "    if (e > w && c != n) { return c; }\n"
     "    var i = 3;\n"
     "    if ((i & 1) == 1 && i % 2 == 1) { return a; }\n"
     "    return n;\n"
     "}"),
    ("an island", "fn bhv_t(h: f64, t: f64): f64 {\n    var e: f64 = -t / h;\n    var p: f64 = _bhv64_cr_pow(2.0, e);\n"
                  "    if (p < 0.5 || t != t || 0.25 > p) { return 0.0; }\n    var k: f64 = BHV64_CORE_LN_2;\n"
                  "    var q: f64 = 1.0 / h;\n    var r: f64 = 2.0 * p * k + q;\n    return r;\n}"),
    ("typed copies", "struct BhvT { a: f32; }\nfn bhv_t(p: *BhvT, x: f32, d: f64): i64 {\n    var j = p.a;\n"
                     "    var u = x;\n    var e = d;\n    if (j < f32_from(0.5) && u > j && e > 0.5) { return 1; }\n"
                     "    return 0;\n}"),
    ("integers stay integers", "fn bhv_t(n: i64): i64 {\n    var i = 3;\n"
                               "    if (i < n && n < BHV_MOOD_DAMPING_MAX_SUBSTEPS && i != BHV_CMP_UNORDERED) {\n"
                               "        return 1;\n    }\n    return 0;\n}"),
    ("f64 expressions", "fn bhv_t(d: f64, e: f64): f64 {\n    var w: f64 = (d + e) * 0.5;\n"
                        "    var q: f64 = _bhv64_cr_exp(-d * e);\n    return w * q;\n}"),
    ("f32 expressions where an f32 goes", "fn bhv_t(a: f32, b: f32): i64 {  # f32\n"
                                          "    var m: f32 = (a + b) * f32_from(0.5);\n"
                                          "    var c: f32 = _bhv_clamp(a * b, m, f32_from(1.0));\n"
                                          "    return a * c;\n}"),
    ("a line of 120 whose twin stays 120", "# " + "x" * 118 + "\nfn bhv_t(): i64 {\n    return 0;\n}"),
    # A builtin's result inside a chain is a float operand, and the chain sets the comparison's type (each measured
    # at 6.7.18 to compare floats, with the right answer).
    ("builtins inside a chain left of a comparison", "fn bhv_t(a: f32, b: f32, d: f64, e: f64): i64 {\n"
                                                     "    if (a * f32_from(2.0) < b) { return 1; }\n"
                                                     "    if (a + f32_from(1.0) < b || a - f32_from(1.0) >= b) {\n"
                                                     "        return 2;\n    }\n"
                                                     "    if (f32_from(0.5) * a < b && (a * f32_from(2.0)) < b) {\n"
                                                     "        return 3;\n    }\n"
                                                     "    if (f32_from(0.5) + a < b) { return 4; }\n"
                                                     "    if (d * f64_sqrt(e) < 1.0 || b > f32_from(0.5)) {\n"
                                                     "        return 5;\n    }\n"
                                                     "    var r: f32 = a * f32_from(0.5) + f32_from(1.0);\n"
                                                     "    if (r < b * f32_from(2.0)) { return 6; }\n"
                                                     "    return 0;\n}"),
    ("integer operators by level", "fn bhv_t(n: i64, m: i64): i64 {\n"
                                   "    if (n & 2 == 2 && n + m & 1 != 0) { return 1; }\n"
                                   "    if (n << 1 + m < m * 2 % 3 || -n * m > !n + m) { return 2; }\n"
                                   "    return 0;\n}"),
    # A float chain compared beside a logical operator or as a condition is no truth test (each measured at 6.7.18
    # to compare floats, with the right answer).
    ("float chains compared in conditions", "fn bhv_t(a: f32, b: f32, x: f32, n: i64): i64 {\n"
                                            "    if (a * b != f32_from(0.0)) { return 1; }\n"
                                            "    if (n > 0 && a * b == f32_from(0.0) || a * b < x && n < 0) {\n"
                                            "        return 2;\n    }\n"
                                            "    for (n = 0; a - b < x && n < 3; n = n + 1) { return 3; }\n"
                                            "    while (x < a * b) { return 4; }\n"
                                            "    return 0;\n}"),
]


def self_test(root):
    fails = []
    got = transform(SAMPLE_F32, SAMPLE_CONSTS, SAMPLE_KEEP)
    if got != SAMPLE_F64:
        for n, (a, b) in enumerate(zip(got.split("\n"), SAMPLE_F64.split("\n")), 1):
            if a != b:
                fails.append(f"the sample's line {n}:\n    got  {a}\n    want {b}")
        if got.count("\n") != SAMPLE_F64.count("\n"):
            fails.append("the sample's twin has the wrong number of lines")
    again = transform(SAMPLE_F64, SAMPLE_CONSTS, SAMPLE_KEEP)
    if again != SAMPLE_F64:
        fails.append("the sample's f64 text is not a fixpoint of the transform: an f64-tier name was renamed")
    ctx = Context(root, extra_shared=[("src/sample_shared.cyr", SAMPLE_SHARED)])
    bad = violations(SAMPLE_F32, ctx)
    if bad:
        fails.append("the sample breaks the conventions:\n    " + "\n    ".join(f"{n}: {m}" for n, _, m in bad))
    for what, text, want in REFUSED:
        have = [(n, key) for n, key, _ in violations(text, ctx)]
        if sorted(set(have)) != sorted(set(want)):
            fails.append(f"{what}: refused as {have}, not {want}")
    # builtin-cmp's two f64 reasons (measured): f64_from's result is an f64 whatever its argument, the others' result
    # is typed as their argument is.
    forms = {what: text for what, text, _ in REFUSED}
    for what, words in (("f64_from left of a comparison", "an f64 whatever its argument"),
                        ("a builtin left of a comparison", "its type from the builtin's argument")):
        if not any(words in m for _, _, m in violations(forms[what], ctx)):
            fails.append(f"{what}: its reason does not say '{words}'")
    for what, text, want in SUITE_FORMS:
        have = [(n, key) for n, key, _ in violations(text, ctx, module=False)]
        if sorted(set(have)) != sorted(set(want)):
            fails.append(f"{what}: refused as {have}, not {want}")
    for what, text in ACCEPTED:
        have = violations(text, ctx)
        if have:
            fails.append(f"{what}: refused ({'; '.join(f'{n}: {m}' for n, _, m in have)})")
    # Strings are data: a `#` in a string ends no code, and the rest of the line is transformed.
    got = transform('    _bhv_sb_cstr(sb, "#"); var v: f32 = f32_from(1.0);  # an f32', set(), set())
    if got != '    _bhv64_sb_cstr(sb, "#"); var v: f64 = 1.0;  # an f64':
        fails.append(f"a # in a string ended the code: {got}")
    got = transform('    println("a \\\nbhv_x f32 # y");\n    var v: f32 = f32_from(2.5);', set(), set())
    if got != '    println("a \\\nbhv_x f32 # y");\n    var v: f64 = 2.5;':
        fails.append(f"a string across lines was rewritten: {got!r}")
    # A suite's includes of tier modules point at their twins; the shared files' stay.
    got = transform('include "src/mathx.cyr"\ninclude "src/sample.cyr"\n', set(), set(), {"sample"})
    if got != 'include "src/mathx.cyr"\ninclude "src/f64/sample.cyr"\n':
        fails.append(f"a suite's includes: {got!r}")
    # --file's header names the twin it heads, in two lines within cyrius lint's width; paths that widen a line past it
    # are refused. The first line is 62 + len(basename(OUT)) + len(IN) characters, so the boundary is in the two
    # together: with OUT's basename w64.cyr (7 characters), an IN of 51 characters gives 120 and one of 52 gives 121
    # (FILE_STEPS move it with OUT's basename instead).
    head, wide = file_header("scripts/probes/p11_curves_mod.cyr", "build/probes/p11_curves_mod64.cyr")
    if wide or head != ("# p11_curves_mod64.cyr — the f64 twin of scripts/probes/p11_curves_mod.cyr, GENERATED by "
                        "scripts/gen_f64.py --file.\n# Do not edit: change the f32 source or the transform.\n"):
        fails.append(f"--file's header: {head!r}, refused as {wide}")
    for k, want in ((32, []), (33, ["build/probes/w64.cyr:1: the generated header is 121 columns"])):
        _, wide = file_header("scripts/probes/" + "w" * k + ".cyr", "build/probes/w64.cyr")
        if len(wide) != len(want) or not all(w.startswith(s) for w, s in zip(wide, want)):
            fails.append(f"--file's header for a source path of {19 + k} characters: refused as {wide}, not {want}")
    # This checkout's shared files classify the sample's names as the expected text assumes.
    for segs, comment in lex(SAMPLE_F32):
        code, _ = masked(segs)
        for text in (code, comment or ""):
            for name in BHAVA_NAME.findall(text):
                if re.fullmatch(r"_bhv_cr_\w+f", name):
                    continue                                        # the cr rule renames these before the names
                if (name in ctx.keep) != (name in SAMPLE_KEEP):
                    fails.append(f"{name}: {'kept' if name in ctx.keep else 'renamed'} by this checkout")
            for name in re.findall(r"\bBHV_(\w+)", text):
                if (name in ctx.consts) != (name in SAMPLE_CONSTS):
                    fails.append(f"BHV_{name}: {'a' if name in ctx.consts else 'no'} float constant in this checkout")
    # The shared names, as this checkout defines them: twinned names renamed, precision-free ones kept, the f32-only
    # and internal ones refused.
    renamed = ["_bhv_widen", "_bhv_narrow", "_bhv_clamp", "_bhv_clamp_or", "_bhv_abs", "_bhv_of_int", "_bhv_nan"]
    wrong = [n for n in renamed if n in ctx.keep or n not in ctx.shared_defs]
    wrong += [n for n in ("_bhv_round_core", "_bhv_fmod_core") if n not in ctx.keep]
    wrong += [n for n in ("BHV_CMP_UNORDERED",) if n not in ctx.shared_defs]
    wrong += [n for n in ("_bhv_f32_ord", "_bhv_f32_pick", "_BHV_SAMPLE_SCALE", "BHV_SAMPLE_GAIN", "BhvSamplePair")
              if n not in ctx.banned]
    wrong += [n for n in ("_bhv_sign", "_bhv_exp_side", "_bhv_td_side") if n not in ctx.crf32_internal]
    wrong += [n for n in ("_bhv_cr_expf", "_bhv64_cr_exp", "_bhv64_rem_euclid", "BHV_BELIEF_REINFORCE_DELTA",
                          "BhvSampleKind") if n in ctx.crf32_internal | ctx.banned]
    if "CMP_UNORDERED" in ctx.consts or "BELIEF_REINFORCE_DELTA" not in ctx.consts:
        wrong.append("the float constants")
    if wrong:
        fails.append(f"the shared names are misread: {wrong}")
    fails += [f"integrity: {p}" for p in ctx.integrity()]
    fails += self_test_integrity(root)
    fails += self_test_tree(root)
    fails += self_test_build_status()
    if fails:
        print("gen_f64 --self-test: FAILED\n  " + "\n  ".join(fails))
        return 1
    print(f"gen_f64 --self-test: ok (the sample's {SAMPLE_F32.count(chr(10))} lines and its fixpoint, {len(REFUSED)} "
          f"refused, {len(SUITE_FORMS)} suite and {len(ACCEPTED)} accepted forms, strings, includes, --file's header, "
          f"this checkout's "
          f"{len(ctx.shared_defs)} shared names, {len(DOCTORED)} doctored shared files, {len(TREE_STEPS)} --check and "
          f"write steps and {len(FILE_STEPS)} --file steps on a scratch tree, {len(BUILD_OUTPUTS)} compiler outputs)")
    return 0


# The shared files' integrity, doctored one break at a time: (path, old text, new text, the problem it must give).
DOCTORED = [
    ("src/mathx.cyr", "fn _bhv64_narrow(x: f64): f64 {", "fn _bhv64_narrow_gone(x: f64): f64 {",
     "src/mathx.cyr does not define the shim _bhv64_narrow"),
    ("src/mathx.cyr", "fn _bhv_widen(x: f32): f64 {", "fn _bhv_widen(x: f64): f64 {",
     "src/mathx.cyr's _bhv_widen is not (f32) -> f64"),
    ("src/constants.cyr", "var BHV64_BELIEF_REINFORCE_DELTA: f64 =", "var BHV64_BELIEF_REINFORCE_GONE: f64 =",
     "BHV_BELIEF_REINFORCE_DELTA (a float constant) has no BHV64_BELIEF_REINFORCE_DELTA: f64 beside it"),
    ("src/crf32.cyr", "fn _bhv64_cr_log(x: f64): f64 {", "fn _bhv64_cr_log_gone(x: f64): f64 {",
     "_bhv_cr_logf has no _bhv64_cr_log (the transform renames each call to it)"),
]


def self_test_integrity(root):
    """Each DOCTORED break gives exactly its integrity problem."""
    fails = []
    for rel, old, new, want in DOCTORED:
        text = read_text(root, rel)
        if text.count(old) != 1:
            fails.append(f"doctoring {rel}: `{old}` is not in it exactly once (update DOCTORED)")
            continue
        have = Context(root, overrides={rel: text.replace(old, new)}).integrity()
        if have != [want]:
            fails.append(f"doctored {rel} ({new}): integrity gave {have}, not [{want!r}]")
    return fails


SUITE_F32 = """\
# smp.tcyr — the scratch tree's suite (scripts/gen_f64.py --self-test).
include "src/smp.cyr"

fn test_smp(): i64 {
    var x: f32 = f32_from(0.25);
    var r: f32 = bhv_sample_negatives(x);
    var want: f32 = f32_from(-1.25);
    if (r != want) { return 1; }
    return 0;
}
"""

# --check and write on a scratch tree (build/gen-f64/selftest/: the shared files of this checkout, the sample as
# src/smp.cyr with its shared part and suite): (what, the changes before the step, the step, the problems it must
# give, each a substring of exactly one problem). A change is ("gen",) (write mode, which must succeed), ("write",
# path, text), ("append", path, text), ("crlf", path), ("rm", path), ("lib", path) or ("unlib", path) (a [lib] entry
# added or removed); a step is ("check", the TWINS_REQUIRED stand-in), ("write", its exit status) or ("absent", path).
TREE_STEPS = [
    ("nothing generated", [], ("check", frozenset()), []),
    ("all twins current", [("gen",)], ("check", frozenset()), []),
    ("a stale module twin", [("append", "src/f64/smp.cyr", "# edited\n")], ("check", frozenset()),
     ["src/f64/smp.cyr: stale"]),
    ("a CRLF suite twin", [("gen",), ("crlf", "tests/f64/smp.tcyr")], ("check", frozenset()),
     ["tests/f64/smp.tcyr: stale"]),
    ("a suite twin without its module twin", [("gen",), ("rm", "src/f64/smp.cyr")], ("check", frozenset()),
     ["src/f64/smp.cyr: missing, though another twin of smp exists"]),
    ("an orphan", [("gen",), ("write", "tests/f64/orphan.tcyr", "# x\n")], ("check", frozenset()),
     ["tests/f64/orphan.tcyr: no f32 source"]),
    ("write mode reports an orphan", [], ("write", 1), []),
    ("a required module without twins", [("rm", "tests/f64/orphan.tcyr"), ("rm", "src/f64/smp.cyr"),
                                         ("rm", "tests/f64/smp.tcyr")], ("check", frozenset({"smp"})),
     ["src/f64/smp.cyr: missing (TWINS_REQUIRED", "tests/f64/smp.tcyr: missing (TWINS_REQUIRED"]),
    ("a required name that is no module", [], ("check", frozenset({"nosuch"})),
     ["TWINS_REQUIRED names nosuch"]),
    ("a module in no bundle", [("write", "src/extra.cyr", "fn bhv_extra(): i64 {\n    return 0;\n}\n")],
     ("check", frozenset()), ["src/extra.cyr: in no [lib]"]),
    ("a module name too long for the header", [("write", "src/" + "w" * 24 + ".cyr",
                                                "fn bhv_w(): i64 {\n    return 0;\n}\n"),
                                               ("lib", "src/" + "w" * 24 + ".cyr")], ("check", frozenset()),
     ["src/extra.cyr: in no [lib]", "src/f64/" + "w" * 24 + ".cyr:1: the generated header is"]),
    ("the long name gone", [("unlib", "src/" + "w" * 24 + ".cyr"), ("rm", "src/" + "w" * 24 + ".cyr")],
     ("check", frozenset()), ["src/extra.cyr: in no [lib]"]),
    ("a reserved module name", [("rm", "src/extra.cyr"),
                                ("write", "src/ulp.cyr", "fn bhv_u(): i64 {\n    return 0;\n}\n"),
                                ("lib", "src/ulp.cyr")], ("check", frozenset()),
     ["src/ulp.cyr:1: a tier module named ulp"]),
    ("write refuses a broken source", [("unlib", "src/ulp.cyr"), ("rm", "src/ulp.cyr"),
                                       ("append", "src/smp.cyr", "fn bhv_t(x: f32): i64 {\n    if (x < 0.5) "
                                                                 "{ return 1; }\n    return 0;\n}\n")],
     ("write", 1), []),
    ("nothing was written", [], ("absent", "src/f64/smp.cyr"), []),
]


def self_test_tree(root):
    """Runs TREE_STEPS, then FILE_STEPS, on a scratch tree under build/gen-f64/selftest/ (removed first, and again
    when they pass)."""
    import shutil
    base = os.path.join(root, BUILD_DIR, "selftest")
    if os.path.isdir(base):
        shutil.rmtree(base)
    lib = [p for p in shared_paths(root) if p != "src/main.cyr"] + ["src/smp_shared.cyr", "src/smp.cyr"]
    for rel in shared_paths(root):
        write_bytes(os.path.join(base, rel), read_text(root, rel))
    write_bytes(os.path.join(base, "src", "smp_shared.cyr"), SAMPLE_SHARED)
    write_bytes(os.path.join(base, "src", "smp.cyr"), SAMPLE_F32)
    write_bytes(os.path.join(base, "tests", "smp.tcyr"), SUITE_F32)

    def manifest():
        return "[lib]\nmodules = [\n" + "".join(f'    "{p}",\n' for p in lib) + "]\n"

    write_bytes(os.path.join(base, "cyrius.cyml"), manifest())
    fails = []
    for what, changes, step, want in TREE_STEPS:
        for c in changes:
            full = os.path.join(base, c[1]) if len(c) > 1 else None
            if c[0] == "gen":
                if write(base, quiet=True) != 0:
                    fails.append(f"{what}: write mode failed on the scratch tree")
            elif c[0] == "write":
                write_bytes(full, c[2])
            elif c[0] == "append":
                write_bytes(full, read_bytes(full).decode("utf-8") + c[2])
            elif c[0] == "crlf":
                write_bytes(full, read_bytes(full).decode("utf-8").replace("\n", "\r\n"))
            elif c[0] == "rm":
                os.remove(full)
            elif c[0] in ("lib", "unlib"):
                if c[0] == "lib":
                    lib.append(c[1])
                else:
                    lib.remove(c[1])
                write_bytes(os.path.join(base, "cyrius.cyml"), manifest())
        if step[0] == "check":
            have, _ = check_problems(base, step[1])
            miss = [w for w in want if sum(w in p for p in have) != 1]
            if miss or len(have) != len(want):
                fails.append(f"{what}: --check gave {have}, not one problem for each of {want}")
        elif step[0] == "write":
            status = write(base, quiet=True)
            if status != step[1]:
                fails.append(f"{what}: write mode exited {status}, not {step[1]}")
        elif step[0] == "absent" and os.path.exists(os.path.join(base, step[1])):
            fails.append(f"{what}: {step[1]} exists")
    fails += self_test_file(base)
    if not fails:
        shutil.rmtree(base)
    return fails


# --file's small module and a source it refuses, written into the scratch tree. FILE_F32 uses a float constant (renamed)
# and the tree's shared helper (kept), so its twin shows which context one_file read.
FILE_ONE = "scripts/probes/one.cyr"
FILE_F32 = """\
# one.cyr — a small f32-tier module for --file (scripts/gen_f64.py --self-test).

# e^(-k x) with k the belief reinforcement delta (a float constant), as bits (f32).
#must_use
fn bhv_one_falloff(x: f32): i64 {  # f32
    var k: f32 = BHV_BELIEF_REINFORCE_DELTA;
    var a: f32 = -k * x;
    var e: f32 = _bhv_cr_expf(a);
    return e;
}

# Kind k's name, by the shared part's helper.
#must_use
fn bhv_one_kind_name(k): i64 {
    return _bhv_sample_kind_name(k);
}
"""
FILE_BAD = "fn bhv_bad(x: f32): i64 {\n    if (x < 0.5) { return 1; }\n    return 0;\n}\n"

# one_file on the scratch tree, run from the tree's src/ so that a path taken from the working directory fails (and
# lands inside the tree): (what, IN, OUT, its exit status, the IN its header names, or None for a source or an OUT
# refused before the header). Exit 0 writes OUT; exit 1 or 2 writes nothing (an OUT that is IN leaves IN as it was).
# "{hardlink}" makes OUT a hard link to IN before the step.
# "{base}" makes a path absolute. The first line is 62 + len(basename(OUT)) + len(IN's path from the root) characters:
# with IN FILE_ONE (22 characters), an OUT basename of 36 characters gives 120, accepted, and one of 37 gives 121,
# refused.
FILE_STEPS = [
    ("relative paths, from the root", FILE_ONE, "build/probes/one64.cyr", 0, FILE_ONE),
    ("an absolute IN, named from the root", "{base}/" + FILE_ONE, "build/probes/abs_in64.cyr", 0, FILE_ONE),
    ("an absolute OUT", FILE_ONE, "{base}/build/probes/abs_out64.cyr", 0, FILE_ONE),
    ("an IN through ./ and ..", "./scripts/../" + FILE_ONE, "build/probes/dots64.cyr", 0, FILE_ONE),
    ("a first line of 120", FILE_ONE, "build/probes/" + "w" * 32 + ".cyr", 0, FILE_ONE),
    ("a first line of 121", FILE_ONE, "build/probes/" + "w" * 33 + ".cyr", 1, FILE_ONE),
    ("a source that breaks the conventions", "scripts/probes/bad.cyr", "build/probes/bad64.cyr", 1, None),
    ("an OUT that is its IN", FILE_ONE, "./scripts/../" + FILE_ONE, 2, None),
    ("an OUT hard-linked to its IN", FILE_ONE, "{hardlink}build/probes/hl64.cyr", 2, None),
]


def self_test_file(base):
    """Runs FILE_STEPS on the scratch tree at base: each twin one_file writes is file_header's text, then
    transform()'s; each header's first line is as long as file_header's docstring says, and refused past 120 columns;
    a refusal writes nothing."""
    write_bytes(os.path.join(base, FILE_ONE), FILE_F32)
    write_bytes(os.path.join(base, "scripts", "probes", "bad.cyr"), FILE_BAD)
    ctx = Context(base)
    body = transform(FILE_F32, ctx.consts, ctx.keep)
    fails = []
    if "BHV64_BELIEF_REINFORCE_DELTA;" not in body or "return _bhv_sample_kind_name(k);" not in body:
        fails.append(f"--file's module: the tree's float constant or kept name misread: {body!r}")
    widths = {}                                         # a header's first-line width: the exit status it gave
    cwd = os.getcwd()
    os.chdir(os.path.join(base, "src"))
    try:
        for what, src, dst, status, named in FILE_STEPS:
            src, dst = src.replace("{base}", base), dst.replace("{base}", base)
            if dst.startswith("{hardlink}"):
                dst = dst[len("{hardlink}"):]
                os.makedirs(os.path.dirname(os.path.join(base, dst)), exist_ok=True)
                os.link(os.path.join(base, src), os.path.join(base, dst))
            full = os.path.join(base, dst)
            try:
                got = one_file(base, src, dst, quiet=True)
            except Refusal as err:
                fails.append(f"--file, {what}: {err}")
                continue
            if got != status:
                fails.append(f"--file, {what}: exited {got}, not {status}")
            if named is not None:
                head, wide = file_header(named, dst)
                first, width = head.split("\n", 1)[0], 62 + len(os.path.basename(dst)) + len(named)
                if len(first) != width or bool(wide) != (width > LINT_WIDTH):
                    fails.append(f"--file, {what}: a first line of {len(first)} characters, not {width}, refused as "
                                 f"{wide}")
                widths[width] = got
            if status != 0:
                if os.path.realpath(full) == os.path.realpath(os.path.join(base, FILE_ONE)) or (
                        os.path.exists(full) and os.path.samefile(full, os.path.join(base, FILE_ONE))):
                    if read_bytes(full).decode("utf-8") != FILE_F32:
                        fails.append(f"--file, {what}: replaced its IN")
                elif os.path.exists(full):
                    fails.append(f"--file, {what}: wrote {dst}")
                continue
            if not os.path.isfile(full):
                fails.append(f"--file, {what}: no {dst} in the tree")
                continue
            text = read_bytes(full).decode("utf-8")
            if wide or not text.startswith(head) or text[len(head):] != body:
                fails.append(f"--file, {what}: {dst} is not file_header's text, then transform()'s: {text[:200]!r}")
    finally:
        os.chdir(cwd)
    if widths.get(LINT_WIDTH) != 0 or widths.get(LINT_WIDTH + 1) != 1:
        fails.append(f"--file's boundary: first lines of {LINT_WIDTH} and {LINT_WIDTH + 1} characters gave "
                     f"{widths.get(LINT_WIDTH)} and {widths.get(LINT_WIDTH + 1)}, not 0 and 1")
    for stray in ("src/build", "src/scripts"):
        if os.path.exists(os.path.join(base, stray)):
            fails.append(f"--file took a path from the working directory: the tree has {stray}")
    return fails


# Canned `cyrius build` results (exit status, output) and what build_status must make of them.
BUILD_OUTPUTS = [
    (0, "compile a.cyr -> a [x86_64] note: 556 unreachable fns (191704 bytes NOPed)\nOK (69616 bytes)\n", (0, 0)),
    (0, "compile a.cyr -> a [x86_64] warning:<source>:7:31: f32 arithmetic with a non-f32 right operand\n"
        "OK (65480 bytes)\n", (1, 1)),
    (0, "warning: large static data (300000 bytes) — consider alloc() for buffers >4KB\nOK (18064 bytes)\n", (1, 1)),
    (1, "compile a.cyr -> a [x86_64] error:<source>:1:1: non-ASCII byte (0xef) -- only ASCII allowed in source\n",
     (2, 0)),
    (0, "", (2, 0)),
]


def self_test_build_status():
    fails = []
    for rc, text, (status, n) in BUILD_OUTPUTS:
        got, warnings, _ = build_status(rc, text)
        if (got, len(warnings)) != (status, n):
            fails.append(f"build_status({rc}, {text[:40]!r}…) gave {got} with {len(warnings)} warnings, not {status} "
                         f"with {n}")
    return fails


# ── the build ──

def lib_paths(root):
    """[lib]'s module list, in order, from cyrius.cyml."""
    paths = bundles(root).get("lib")
    if paths is None:
        raise Refusal("cyrius.cyml has no [lib] section")
    if not paths:
        raise Refusal("cyrius.cyml's [lib] modules list is empty or unreadable")
    return paths


COMPILE_TIMEOUT = 600   # seconds for one `cyrius build` (the three take about half a second today)


def build_status(returncode, text):
    """(status, warning lines, size) of one `cyrius build`'s exit status and output: 0 compiled with no warning, 1
    compiled with one (a line saying "warning", the large static data advisory included), 2 did not compile."""
    warnings = [ln for ln in text.splitlines() if "warning" in ln.lower()]
    size = re.search(r"OK \((\d+) bytes\)", text)
    if returncode != 0 or size is None:
        return 2, warnings, None
    return (1 if warnings else 0), warnings, size.group(1)


def compile_one(root, name, includes):
    """Compiles one include list through `cyrius build` (cwd: the root, so the manifest's stdlib is prepended), as
    build_status reads it."""
    out_dir = os.path.join(root, BUILD_DIR)
    src = os.path.join(out_dir, f"{name}.cyr")
    lines = [f"# {name}.cyr — GENERATED by scripts/gen_f64.py --build (build/, not committed): a compile check.", ""]
    lines += [f'include "{p}"' for p in includes]
    lines += ["", "# Nothing runs: each file is type-checked, and its warnings printed, before DCE drops it.",
              "fn main(): i64 { return 0; }", "var r = main();", "sys_exit_group(r);", ""]
    write_bytes(src, "\n".join(lines))
    rel = os.path.relpath(src, root)
    try:
        res = subprocess.run(["cyrius", "build", rel, os.path.join(BUILD_DIR, name)], cwd=root, capture_output=True,
                             text=True, timeout=COMPILE_TIMEOUT)
    except OSError as err:
        print(f"gen_f64 --build: cannot run cyrius: {err}")
        return 2
    except subprocess.TimeoutExpired:
        print(f"gen_f64 --build: {name}: cyrius build ran past {COMPILE_TIMEOUT} s; stopped")
        return 2
    text = res.stdout + res.stderr
    status, warnings, size = build_status(res.returncode, text)
    if status == 2:
        print(f"gen_f64 --build: {name} does not compile (cyrius exit {res.returncode}):")
        for ln in [ln for ln in text.splitlines() if not ln.startswith("note:")][:16]:
            print("  " + ln)
        return 2
    print(f"gen_f64 --build: {name}: {len(includes)} files, {size} bytes, {len(warnings)} warnings")
    for ln in warnings[:16]:
        print("  " + ln)
    return status


def build(root):
    ctx = Context(root, extra_shared=[("src/sample_shared.cyr", SAMPLE_SHARED)])
    bad = violations(SAMPLE_F32, ctx)
    base = Context(root)
    files, refused = generate(root, base)
    refused += [f"integrity: {p}" for p in base.integrity()]
    refused += [f"{p}: in no [lib] or [lib.*] bundle of cyrius.cyml, so no build compiles it" for p in unbundled(root)]
    if bad or refused:
        print("gen_f64 --build: nothing built; refused:\n  " + "\n  ".join(refused + [f"sample:{n}: {m}"
                                                                                    for n, _, m in bad]))
        return 1
    tiers = set(tier_modules(root))
    lib = lib_paths(root)
    in_lib = sorted(t for t in tiers if f"src/{t}.cyr" in lib)
    # A tier module in another bundle only (a bridge-only bundle, M10) needs its sibling's bundle: not compiled here.
    for t in sorted(tiers - set(in_lib)):
        where = ", ".join(f"[{s}]" for s, paths in bundles(root).items() if f"src/{t}.cyr" in paths)
        print(f"gen_f64 --build: src/{t}.cyr is outside [lib] (in {where}): not compiled here")
    for p in lib:
        if not os.path.isfile(os.path.join(root, p)):
            raise Refusal(f"[lib] lists {p}, which does not exist")
    b = BUILD_DIR.replace(os.sep, "/")
    write_bytes(os.path.join(root, BUILD_DIR, "sample_shared.cyr"), SAMPLE_SHARED)
    write_bytes(os.path.join(root, BUILD_DIR, "sample.cyr"), SAMPLE_F32)
    write_bytes(os.path.join(root, BUILD_DIR, "f64", "sample.cyr"),
                "# sample.cyr's twin (scripts/gen_f64.py --build).\n" + transform(SAMPLE_F32, ctx.consts, ctx.keep))
    for path, text in files.items():
        if path.startswith("src/f64/"):
            write_bytes(os.path.join(root, BUILD_DIR, "f64", os.path.basename(path)), text)

    def f64_of(path):
        stem = os.path.basename(path)[:-4]
        return f"{b}/f64/{stem}.cyr" if stem in tiers else path

    f32_list = lib + [f"{b}/sample_shared.cyr", f"{b}/sample.cyr"]
    f64_list = [f64_of(p) for p in lib] + [f"{b}/sample_shared.cyr", f"{b}/f64/sample.cyr"]
    dual = lib + [f"{b}/sample_shared.cyr", f"{b}/sample.cyr"] + [f64_of(p) for p in lib if f64_of(p) != p] \
        + [f"{b}/f64/sample.cyr"]
    status = 0
    for name, includes in (("f32_tier", f32_list), ("f64_tier", f64_list), ("dual", dual)):
        status = max(status, compile_one(root, name, includes))
    if status:
        return status
    print(f"gen_f64 --build: ok, both tiers and [lib.dual] compile warning-free ([lib]'s {len(in_lib)} of "
          f"{len(tiers)} tier modules and the sample, {len(lib)} files in [lib])")
    return 0


# ── the run ──

USAGE = __doc__.split("\n\n")[1]


def main(argv):
    mode, root, files = "write", None, None
    i = 1
    while i < len(argv):
        a = argv[i]
        if a in ("--check", "--self-test", "--build") and mode == "write":
            mode = a[2:]
        elif a == "--file" and mode == "write" and i + 2 < len(argv):
            mode, files = "file", argv[i + 1:i + 3]
            i += 2
        elif not a.startswith("-") and root is None:
            root = a
        else:
            print(f"gen_f64: usage:\n{USAGE}")
            return 2
        i += 1
    root = os.path.abspath(root or ".")
    if not os.path.isfile(os.path.join(root, "cyrius.cyml")) or not os.path.isdir(os.path.join(root, "src")):
        print(f"gen_f64: {root} is not bhava's repo root (no cyrius.cyml or src/)")
        return 2
    try:
        if mode == "self-test":
            return self_test(root)
        if mode == "check":
            return check(root)
        if mode == "build":
            return build(root)
        if mode == "file":
            return one_file(root, *files)
        return write(root)
    except Refusal as err:
        print(f"gen_f64: {err}")
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
