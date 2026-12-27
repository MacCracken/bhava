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

Why it exists. One source cannot serve both precisions: a Cyrius generic takes `f32` as a type argument (since 6.7.21),
but one generic body cannot carry both tiers' public names, constants and `f32_from` literals, and two hand-written
tiers would drift (ADR 012, Alternatives). Instead every f32-tier file follows CLAUDE.md's f32 conventions ("The two
tiers"), and this script rewrites it mechanically into the f64 tier (3.1.0, `bhv64_*`), refusing code outside the
conventions instead of guessing. It is sharira 2.1.1's scripts/gen_f64.py (jantu's before it; sharira's has the f64
islands bhava has too), with bhava's names and these changes:
- string literals are data and are never rewritten (CLAUDE.md: text is byte for byte); a literal may run across lines;
- the checks are made on the code with every string blanked, so text inside a string is never refused;
- comments: every bhava name (`_bhv_`, `bhv_`, `Bhv`, a float `BHV_`) is renamed as in code, and the word `f32` is
  `f64` except in a file name or a path (`-f32-`, `/f32`, `f32/`), as sharira's; two kinds of comment it cannot carry
  are refused: Rust's cast `as f32` inside a code span, each span tested alone (`` `as f32` ``, `` `k as f32 / n as
  f32` ``, a double-backtick span ``` ``as f32`` ```; prose between two spans is no span), which may cite the spec's
  text (the same in both tiers: an island's narrowing) or write this tier's arithmetic in Rust's notation (the twin's
  is `as f64`), and a comment that pairs the precisions, whose twin would pair f64 with itself: the two words joined
  by and, or, to, into, vs, versus, `&` or an arrow (`-`, `=` or `~` repeated, with `<` before, `>` after or both:
  `->`, `-->`, `<-`, `<->`, `=>`, `==>`, `<=>`, `~>`; or one character of Unicode's Arrows block or its long arrows,
  U+2190-U+21FF and U+27F0-U+27FF: `→`, `⇒`, `↦`, `⟶`), an article (a, an, the) or none on either side (`f32 and
  f64`, `an f32 into an f64`, `f64 to the f32`), or by a hyphenated -to-, -and-, -or- or -vs- (`f32-to-f64`), each
  word in a code span or not and with a possessive or not (`` `f32` and `f64` ``, `the f32's bits and the f64's`), in
  either order. Both rules read a paragraph of full-line comments as one text (a run of `#` lines with prose, ended by
  code, a blank `#` or a directive such as `#must_use`), so a span or a pairing wrapped from one line to the next is
  seen; a comment after code is a paragraph of its own;
- a type-aware check of each function (below), which neither sibling has: Cyrius 6.7.24 warns for part of what it
  catches and is silent on the rest;
- module-level definitions must carry a name the transform renames, so `[lib.dual]` never meets a name twice;
- a line whose twin is wider than cyrius lint's 120 columns is refused (each rename adds 2), as is non-ASCII code;
- `--check` checks the conventions always, the freshness of every twin that exists (a module's twins all or none), and
  that each tier module and src/*_shared.cyr / *_data.cyr is in some `[lib…]` bundle; from M12 it requires every tier
  module's twin but those TWINS_DEFERRED names (each waiting on a sibling's f64 tier; their twins are written nowhere
  and checked for the conventions only), and that cyrius.cyml's f64 bundle sections, after its GENERATED line, are
  what write mode writes there ([lib.f64], [lib.dual] and an `<name>64` twin of each other bundle, from the
  hand-written ones above the line); it never writes the main.cyr block (gen.py's);
- every mode but `--file` (and `--self-test`, on its scratch tree) holds the hand-written shared files to the type-aware
  check (below), which accepts there only their bit idioms, and neither sibling does;
- `--build` compiles fresh transforms in build/gen-f64/, with the self-test sample, so it proves the island path and
  the shims before any module exists, and each bridge bundle whose sibling is binary64 alone, its tier modules' twins
  on the f64 tier and the sibling's bundle (M10);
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
| a name a shared file defines with no f64 twin there (`_bhv_arr_push`, a `_shared.cyr` enum and its helpers) | kept |
| `_bhv64_*`, `bhv64_*`, `Bhv64*`, `BHV64_*` (the f64 islands' primitives and constants) | kept       |
| a test's `include "src/<module>.cyr"` of a tier module   | `include "src/f64/<module>.cyr"`                     |

**The f64 islands.** 2.1.0 computes actr, curves, rhythm, circadian, the decay half-life, the bridges and a few smaller
sites in f64 (ADR 012, Context), so the f32 tier has f64 code. An island is written in f64 from the start and calls the
f64 tier's own names (`_bhv64_cr_pow`, `_bhv64_*` helpers, `BHV64_*` constants), which no rule renames, so it computes
the same binary64 values in both tiers. It meets f32 code only through `_bhv_widen` (`as f64`, `f64::from`) and
`_bhv_narrow` (`as f32`), which become the identities `_bhv64_widen` / `_bhv64_narrow` (ADR 012 Decision 6).

**The files.** A tier module is a `src/<name>.cyr` that is not shared. Shared, never transformed (ADR 012 Decision 5):
SHARED below (src/crf32.cyr, mathx.cyr, constants.cyr, time.cyr, text.cyr, error.cyr, logging.cyr, json.cyr and
owned.cyr; src/main.cyr, whose include block is gen.py's), every generated
`src/<module>_data.cyr`, and every `src/<module>_shared.cyr`, a module's precision-free part (its enums, their codecs,
its field-name lists), which jantu and sharira keep the same way. Each tier module's `tests/<module>.tcyr`,
`.bcyr` and `.fcyr` are transformed into tests/f64/ (cyrius test, bench and fuzz descend into it), and so is
tests/parity_tier.cyr, the parity harness's module dispatchers, into tests/f64/parity_tier.cyr with the f64 tier's
driver tests/f64/parity.tcyr (PARITY_TIER, M12 part 3). Never transformed: the rest of the parity harnesses
(tests/parity.tcyr, parity_shared.cyr, parity_bridges.tcyr, parity_core.cyr, parity_const.cyr, ulp.cyr) and the
scaffold's tests/bhava.tcyr, .bcyr and .fcyr (precision-free smoke, bench floor and fuzz entry).

**The siblings** (M10, the bridges; ADR 012 Decision 7). The check reads the vendored bundle of each sibling a bridge
calls (SIBLINGS, lib/<name>.cyr), so a sibling's field or call has its type as bhava's own does. jantu and sharira have
the two tiers bhava has, by the same rule of names, so a bridge's twin calls their f64 tier: a name one of their tier
modules defines, and a shared one whose twin the bundle defines too (`_jnt_clamp`, a float constant), takes the 64
(`jnt_dominant_instinct` -> `jnt64_dominant_instinct`, `JntInstinct` -> `Jnt64Instinct`); a precision-free one (an enum
member, a codec of one) stays. The bundle names each file it holds (`# --- instinct.cyr ---`), which says which is
which (sibling_map). A name the bundle does not define, one of its f64 tier's, and a shared one that holds f32 and has
no twin are refused. The other five compute in binary64 in both of bhava's tiers, so their names stay. What the twin's
suite includes for a tiered sibling (its f64 bundle) is M12's, with the f64 bridge bundles.

**What it refuses** (each as `<file>:<line>: <what>`), in a tier module and in its suite, bench and fuzz harness:
- a closure literal (`|x| x * k`, `|| 42`, `|a, b| { … }`: a `|` or `||` where an operand starts), whose body no other
  rule reads: a captured float is untyped in its body, so a captured f32 left of `*` multiplies the bit patterns as
  integers with no warning (probe P0-11.01; CLAUDE.md: no closures in src/);
- what the transform cannot carry: `f32_to` and every other `f32_*` builtin but `f32_from(<decimal>)`; an `f32v*`
  vector; `load32` / `store32`; a hex literal (float bit patterns are gen.py's, in src/constants.cyr); an `f32_from`
  of anything but a decimal literal (a narrowing is `_bhv_narrow`); a `_bhv_cr_*f` not called directly; an `# f32`
  marker off a one-line `fn …(…): i64 {` or `public fn …` signature; an exponent literal (none at the pin); an f32
  const (refused by the compiler too: a float constant is gen.py's typed global); a `#assert` (a size or value differs
  by tier); a tier module named like a shared test file (`bhava`, `parity`, `parity_core`, `parity_const`, `ulp`) or
  the self-test's `sample`;
- the text: a CR (a twin is written with LF, and a CR with no LF after it ends no line for Cyrius, so after a comment
  it hides the code that follows: measured); a non-ASCII character in code (a compile error outside strings and
  comments, a UTF-8 BOM included); a line whose twin would be wider than cyrius lint's 120 characters; in a comment,
  Rust's cast `as f32` inside a code span and a pairing of the precisions (above);
- names: ganita's (`ganita_`, `_ganita_`), which no rule renames (`ganita_f32_exp_cr` would stay binary32's in the
  twin): a module calls src/crf32.cyr's wrappers; a crf32.cyr fn other than those wrappers, if it gains one; a shared
  name the transform keeps as it is that holds or takes f32: a global of f32, *f32 or an f32 array (a `BHV_` one
  outside src/constants.cyr and the _data.cyr files included), a struct with an f32 field (or a field of such a
  struct), a fn whose parameter or return is either; a name of jantu's or sharira's that no twin can use (below);
- the conventions' accuracy rules: a stdlib transcendental (`f64_exp`, `f64_ln`, `f64_pow`, `f64_sin`, …: not correctly
  rounded, ADR 010) and `f64_min` / `f64_max` / `f64_round` (NaN and ties differ from Rust: the port's helpers);
- a `match` arm of two patterns (`A | B => {`): Cyrius 6.7.24 reads the bitwise or of the two, silently, so on the
  members 0 and 1 it is the arm of 1 alone (measured at M10 part 1, not pinned); each gets an arm. In a hand-written
  shared file too;
- in a tier module only, a module-level definition both tiers would make: a `const` (declared twice is a compile
  error), an `enum` (defined once, D4), a `#define`, a `BHV_` / `_BHV_` global (a float constant is gen.py's), a name
  without `bhv_` / `_bhv_` / `Bhv`, an f64-tier name, a shared file's name, or a name whose twin a shared file defines;
- the type-aware check, per function, from the declared types of parameters, locals, globals, consts, enum members,
  struct fields and signatures. An expression has the type the compiler gives it: one operand's own, or, for a chain
  of + - * / at its top level, its first operand's (a float literal's an f64: a chain of float literals is computed in
  binary64, P0F-09.14; parentheses looked through; a `: *T` fn's result its typed
  pointer; a deref `*p`, `p[i]` and a deref of a parenthesized address, `*(q + 1)` or `*(1 + q)` on a typed pointer
  q, the element's, `*f(p)` and `*(f(p) + 1)` on a `: *f32` fn f too; each parenthesized group is typed once, so
  Typer.primary's calls grow linearly with an expression's nesting, and its time no longer doubles per level).
  An operator's operands are its whole operands at the compiler's levels (`||`; `&&`; one comparison; + - & | ^; * / %
  << >> >>>; the unary prefixes), so the left operand of `<` in `a * f32_from(2.0) < b` is `a * f32_from(2.0)` and that
  of `+` in `a * 0.5 + c` is `a * 0.5`. A chain is typed by its last top-level operator: an integer after a bit
  operator, `%` or a shift; else its left operand's type when that is a float (a builtin's result an f32 or f64, a float
  literal an f64), an integer when both are. An untyped `var u = <init>;` is typed only as the compiler types it: a bare
  name's or a field's, f64 for a float const's or a `: f64` fn's call, a struct literal's struct; any other value makes
  u an integer (a literal, an expression, a builtin's or a known fn's result), and a name, field or call the check
  cannot type leaves u not known. An untyped parameter (`fn _bhv_powi(x: f32, n)`), an untyped field (`struct S { k; }`)
  and an untyped global given an integer literal or an integer chain of literals and integer names (`var bhv_g = -7;`,
  `= 3 + 4;`, `= BHV_K;`; a const given such a chain too) are integers too, as the compiler takes them; an untyped
  global given a typed f32's or f64's bare name keeps that type (P0F-09.17-.18), a const given a chain of float literals
  is a float (an f32 beside an f32, P0F-01.24, .28; the check types it f64), and a const given a float const's name,
  negated or not, is that float (P0F-01.26-.27).
  It flags only what it can type:
  - a bare literal right of an f32 `+ - * / < > <= >= == != += -= *= /=`, an integer literal right of an f64 one,
    and a float literal left of an f32 operand or an integer literal left of any float. The compiler reads an integer
    literal's bits there, with a warning (P0F-01.03-.06), and since 6.7.23 a float literal beside an f32 as an f32
    (P0F-01.01, probe P1-04.40); the tier writes both with f32_from, which the transform rewrites;
  - an f32 and an f64 in one such operator; an integer (an i64 name, an integer const or enum member, an untyped local
    holding an integer literal, an integer chain such as `n * 2` or `n & 1`) and a float in one, and a pointer (its
    deref forgotten: `x < q` on a `*f32` q compares with q's low 32 bits, P0F-01.22) and a float in one; a float
    deref `*p` as an operand (in the f64 tier `*p` of a `*f64` is an integer operand); the bits an `# f32` fn returns
    as any operator's operand, or bound untyped; f32_from's result as a comparison's whole left operand, alone, in
    parentheses or negated (compared as an integer: inside a chain it is a float operand), and any other builtin's
    (CLAUDE.md: bind it to a typed local first);
  - an f32 expression into an f64 variable, field, element, parameter, struct literal's field or return (an implicit
    widening, exact since 6.7.23; the tier writes it _bhv_widen), an f64 into an f32 one (an implicit narrowing; a chain
    of float literals too, which the compiler computes in binary64 and rounds once where Rust's f32 arithmetic rounds
    each operation, so `var y: f32 = 0.1 * 0.1` is 0x3C23D70A where Rust's is 0x3C23D70B, P0F-07.89-.91: write its
    literals with f32_from, P0F-07.92), a literal or an f64 returned by an `# f32` fn (a chain of float literals hands
    its caller the binary64's word, P0F-08.13), an f32 returned by an unmarked fn, an f64 by a fn not declared `: f64`;
  - an integer into any of those float slots (P0F-07, P0F-08: its bits are kept, not its value): an i64 name, an
    integer local or global, an untyped parameter or field, an integer chain (`3 + 4`, `n & 1`, `bhv_n() + 1`), a
    chain led by a parenthesized integer chain or 0 or 1 (`(n - m) / 2`, `(n > 0) + (m > 0)`), `~n`, `(7)`, `-K`,
    `-E`, any literal (those the compiler takes silently included: 0, and in an f64 slot a magnitude of 2^52 or more),
    a literal for a
    builtin's float parameter (`f64_sqrt(4)`), `return 7` from a `: f64` fn, `*v = 7` through a `*f64` (and
    `*(q + 1) = n` through a `*f32`'s parenthesized address, and `*(f(p) + 1) = n` through a `: *f32` fn's result: its
    low 32 bits, P0F-07.86-.87), a pointer (a `: *T` fn's result, a pointer variable: the address's bits,
    P0F-07.88), a known fn's
    result that is no float and a load's (typed so in a slot's value only: `var k: f32 = _bhv_to_u32(x);`,
    `f64_sqrt(bhv_n())`), an element or deref of a `*i64` or an `i64[N]`, and a comparison's, `&&`'s, `||`'s or `!`'s
    0 or 1 (`var e: f64 = n > 0;`); each in parentheses or negated too (`(n & 1)`, `(n > 0)`, `-(n > 0)`, `(!n)`); a
    positional struct literal's elements fill its leaves in declaration order (or its fields, a nested struct given
    whole), in parentheses or not, a named one's its fields; an untyped parameter here and beside a float is named as
    one (declare its type). A parenthesized integer chain or 0 or 1, `~n` and `!n` are integers as operators'
    operands too (`x * (n - 1)` is an integer beside a float);
  - a float stored through an address with no pointer type (`*v = x`, `*v += x`): an address in which no typed
    pointer stands (Typer.address) and one of whose top-level operands, parentheses stripped, is an untyped parameter,
    local or global (`var bhv_g = alloc(16);`), an integer, or an untyped or integer field: `*v`, `*(v)`, `*t.p`,
    `*(v + 4)`, `*(8 + v)`, `*((p) + 4)` and `*(4 + p)` on `var p = alloc(16);` or on a pointer's untyped copy, `*g`,
    `*(bhv_base() + 4)` on a known fn's `: i64` result (a `: *T` fn's result is its typed pointer: `*f(p) = x` and
    `*(f(p) + 1) = x` store the element's 4 bytes, P0F-10.29-.30), `*u` on `var u = f(p);` (a pointer's untyped copy,
    P0F-10.32), and an integer expression (`*(q | 0)`): no `*T` tells the store its
    width, so it writes 8 bytes and an f32 overwrites the f32 after it (P0F-10.10-.15, .19-.20, .22-.23); declare
    `v: *f32` (`v[0]` on such a v does not compile). An f64 stored so writes its own 8 bytes (P0F-10.16): refused for
    the convention, not for a wrong value;
  - a float stored through an integer pointer or into an integer array (`*v = x`, `v[i] = x`, `*(v + 1) = x`, v a
    `*i64`, `*u32`, `*u8`, `i64[N]` or `u8[N]`): the store takes the element type, so through a `*i64` it writes 8
    bytes and an f32 zeroes the f32 after it (P0F-10.17-.18, .21), and through a `*u8` it writes the low byte
    (P0F-10.25); refused at every width, those that write the float's own bytes too (an f32 through a `*u32`,
    P0F-10.24; an f64 through a `*i64`, P0F-10.27), since a float lives in an element-typed array;
  - a float passed as the value of store8, store16 or store64: each writes its own width, so store64 writes an f32 as
    its 8-byte word and zeroes the f32 after it (P0F-10.26); in a shared file an f64 into store64 is accepted, and an
    f64 into store32 refused (it writes the f64's low 32 bits, P0F-10.31; an f32 there is accepted);
  - a bit operation or `%` on a float (and its integer result into a float slot), a float's address into `load*` /
    `store*`, a float tested for truth (`!x`, an
    `if`, `while` or `for` condition, an operand of `&&` or `||`, each typed whole: `if (a * b)`, `n > 0 && -x`), and a
    float bound untyped where the compiler makes it an integer (`var u = -x;`, `var u = v[i];`, `var u = a * b;`, a
    literal, a chain of float literals, `f32_from` or a builtin's result), an untyped global given a float const's
    bare name too (`var bhv_g = BHV_K;` on `const BHV_K = -1.0;` or `= 1.0 / 3.0;`: an f64 since 6.7.23,
    P0F-09.19-.20, and refused all the same: declare its type); a module-level one in a hand-written shared file too.

**Measured at 6.7.24** (the forms the check relies on; probe P0, scripts/probes/p0_forms.cyr, pins those given an id on
the three targets, and the rest were compiled and run on x86_64 ELF). A form said to warn builds, with a warning; the
others are silent. The check refuses both kinds.
- Comparisons: a float literal beside an f32 is an f32 (`x < 0.5`, `x == 0.5`, `(a + b) < 0.5`, `*v < 0.5`: right since
  6.7.23). An integer right of an f32 (`x < 1`, `x < n`, `x > K` with K an integer const) has its low 32 bits read as an
  f32, and left of one (`n * 2 < x`, `n & 1 < x`, `f32_from(0.0) < g`, `(f32_from(0.5)) < x`, `-f32_from(0.5) < x`,
  `f(x) < y` for an `# f32` fn f) the two compare as integers, so `f32_from(0.0) < g` is true for g = −1.0; each warns
  but `x < 0`, which is right. `a * f32_from(2.0) < b`, `a + f32_from(1.0) < b`, `a - f32_from(1.0) >= b`,
  `f32_from(0.5) * a < b`, `(a * f32_from(2.0)) < b` and `d * f64_sqrt(e) < 1.0` compare floats. Every f64 builtin's
  result but f64_from's compares as its argument is typed: `f64_floor(d) < e`, `f64_floor(-1.5) < e` and
  `-f64_sqrt(d) < e` compare floats, and on an untyped u `f64_floor(u) < e` compares integers, with a warning, as does
  each of the others, while f64_from's result is an f64 (`f64_from(n) < e` and `f64_from(u) < e` compare floats).
- A float tested for truth tests its bits, a chain's too, so −0.0 is true, with a warning: `if (a * b)`,
  `while (a - b)`, a `for` condition `a * b`, `a * b && n > 0`, `n > 0 && a * b`, `n > 0 && -x`, `-x && n > 0` and
  `return d * e || n`; `n > 0 && a * b == f32_from(0.0)` compares floats.
- `*v += a` is integer arithmetic through a `*f64` (with a warning) and exact through a `*f32`; `*v` of a `*f32` is an
  f32 operand but `*v` of a `*f64` an integer one (`*v < h` compares wrong, with a warning), while `v[0]` is an f64;
  loads (`var x: f64 = *v;`) and stores (`*v = y;`) through either are exact.
- The levels: `n & 2 == 2` is `(n & 2) == 2`, `a & b + c` is `(a & b) + c`, `a + b << c` is `a + (b << c)`,
  `a % b * c` is `(a % b) * c` and `!a + b` is `(!a) + b`.
- An f32 into an f64 slot is widened exactly (`var w: f64 = a * b;` and a `: f64` fn returning `a * b`, a and b f32:
  since 6.7.23) and an f64 into an f32 variable, parameter or field is rounded, but an `# f32` fn, an i64 one to the
  compiler, that returns an f64 hands its caller the binary64's bits (P0F-08.04-.06).
- An untyped local given a name, a field, an element or a deref of a float (`x`, `(x)`, `p.joy`, `v[i]`, `*v`), a float
  const or a `: f64` call keeps its type (P0F-09.01-.04, .06-.08), and `var u = -x;`, an expression's, a builtin's
  result's and a negated literal's are integers (P0F-09.05, .09-.12). The check types only the bare name, the field, the
  const and the call as floats, and refuses the others: declare the local's type.
- A per-item `private fn` does not compile (`public fn` does); a CRLF after a comment hides nothing, a lone CR hides the
  code after it; cyrius lint counts characters.

An integer keeps its bits in every float slot, silently but for a nonzero literal, const or enum member below 2^52, or
any nonzero one in an f32 slot that is no infinity's or NaN's pattern (probe P0, groups P0F-07 and P0F-08), and so do a
`: i64` call's result (p0_lang's P0-12.07-.09), an element or deref of a `*i64` (P0F-07.73-.74), a comparison's 0 or 1
(P0F-07.75), in parentheses too, returned from a `: f64` fn and `!`'s (P0F-07.77-.79), an integer chain in parentheses
(P0F-07.80), a chain led by one or by a parenthesized 0 or 1 into an f32, returned from a `: f64` fn and to an f64
parameter (P0F-07.81-.83, .85), `~n` (P0F-07.84), and an i64 stored through a `*f32`'s parenthesized address, `*(v + 1)
= n`, keeps its low 32 bits there (P0F-07.86). An untyped parameter is an integer: `x < n` (x: f32, n = 1) is 0
(P0F-01.20), `var e: f64 = n` and `g(n)` for an f64 parameter keep 7's bits (P0F-07.68-.69), and `n * x` is an integer
product of the bits (P0F-05.20), with a warning, as `x * n` has (P0F_05_21); a local named like a parameter is refused,
"duplicate variable" (P0F_07_76), so a parameter's name means the parameter throughout its fn. A named struct literal's
field given an i64 keeps its bits silently (P0F-07.70-.71), and given 7 warns (P0F_07_72). A float stored through an
untyped parameter (`*v = x`) writes its whole 8-byte word: the f32 after it gets x's high half, zeros (P0F-10.10), and
`v[0]` on an untyped v does not compile; so does a store through `*(v)`, an untyped field `*t.p`, `*(v + 4)`, an untyped
local given an array's address and a typed pointer's untyped copy (P0F-10.11-.15), an offset from an untyped local given
alloc's result or a typed pointer's untyped copy (P0F-10.19-.20), the untyped local second (`*(4 + p)`, P0F-10.22), an
untyped global given a call's result (P0F-10.23), a `*i64`, by deref, by element and through a parenthesized address
(P0F-10.17-.18, .21), and store64 of an f32 (P0F-10.26); through a `*u8` an f32 writes its low byte (P0F-10.25) and
through a `*u32` its own 4 bytes (P0F-10.24), while an f64 stored through an untyped v or a `*i64` leaves the f64 after
it intact (P0F-10.16, .27). A typed pointer stepped by an integer stays typed, on either side of a sum: `*(q + 1) = x`
and `*(1 + q) = x` each store q[1]'s 4 bytes, the f32 after it intact (P0F-10.28), and an i64 stored through `*(q + 1)`
keeps its bits (P0F-07.86). A `: *f32` fn's result is a typed pointer: `*f(p) = x` and `*(f(p) + 1) = x` store the
element's 4 bytes, the f32 after it intact (P0F-10.29-.30); an i64 stored through `*(f(p) + 1)` keeps its low 32 bits
(P0F-07.87), the pointer into an f64 keeps the address's bits (P0F-07.88), and `var u = f(p); *u = x` writes 8 bytes
(P0F-10.32). An untyped global given `3 + 4` is an integer: `x < g` is 0 for x = 0.5 (P0F-01.21); one given a float
chain or a typed f64 global's copy holds the float's word (P0F-09.14-.15), and an f32 slot given the first reads its low
32 bits (P0F-09.16); a typed f64's or f32's copy and a float const's keep the type (P0F-09.17-.20). A chain of float
literals in place is an f64 beside an f32 (`x < (1.0 / 3.0)` is 1 for x = 0.5, with a warning: P0F-01.23), and a const
given one is an f32 there, as a const given one literal is (P0F-01.24, .28); into an f32 slot a chain is rounded once
from binary64 (P0F-07.89-.91), and with f32_from it is binary32 arithmetic (P0F-07.92). A const given a negative float
literal is a float literal (P0F-01.25), and a const given a float const's name, negated or not, is that const
(P0F-01.26-.27). A typed pointer beside an f32 compares as its low 32 bits read as a binary32: q holding 0x3F800000, `x
< q` is 1 for x = 0.5 and 0 for 1.5, with a warning (P0F-01.22). In a shared file, store32 of an f64 0.5 writes
0x00000000, its low 32 bits (P0F-10.31).

**Not seen** (the check cannot type these; review them by hand): a literal byte size (`n * 4` for an f32, an
`alloc(n * 4)`, a raw `var buf[16]` reached through a `*f32`), which the twin keeps, so its buffers are half the size an
f64 needs (write `sizeof(f32)` and element-typed arrays); a call to an unmarked fn used as a float, or a name the check
cannot type leading a chain; a known fn's integer result as an operator's operand (`x < bhv_n()`: only a slot's value
types it); a lib/ fn's float result (lib/math.cyr's `f64_lerp` and friends return `: i64`); a store through an address
whose words the check cannot type (a lib/ fn's result: `*(alloc(16) + 4) = x`; a local array plus an offset, `*(a + 1) =
x` or `= n` on an `f32[N]`, which is no typed pointer to the check); an address that is no element of its typed pointer
but is typed as one: a typed pointer right of `-` (`*(1 - q)`), a difference of two typed pointers (`*(q - p)`, an
element count: P0-01) and a product (`*(q * 2)`), each typed as q's element (unmeasured; no realistic code writes them);
a const given a chain that holds a float const's name (`const B = A * 2.0;`, `= A + C;`, `= -(A);`: unmeasured); a typed
pointer stepped inside an operator's operand (`x < q + 1`: a pointer's chain has no type here); an `f32[N]` array's name
with its subscript forgotten (`x < a`, `var e: f32 = a`: the compiler reads the word at the array; a scratch probe); the
modules of a bridge to a sibling of two tiers and of [lib.store], which --build lists but does not compile; and in a
comment, prose that means binary32 in both tiers by the bare word f32 ("a masked f32 word is 4 bytes"), whose twin says
f64 (write binary32), a pairing of the precisions worded otherwise (`f32, not f64`, `in f64, then rounded to f32`, `into
f64 from f32`) or joined by an operator that is no arrow (`f32 >> f64`, `f32 && f64`, `f32 | f64`, `f32 + f64`), whose
twin pairs f64 with itself, and a code span or a pairing that runs from a comment after code into the next line's
comment. In a hand-written shared file (below), each of which reads as a bit idiom: an f64's word passed to store32
(`store32(p, load64(&d))`; not measured: store32 of an f64 writes its low 32 bits, P0F-10.31); an integer field of a
float's bits (`(load64(&x) >> 52) & 0x7FF`, a biased exponent) or a word fn's integer key (`_bhv_total_key`) into a
float slot; a word fn's integer return beside its bit return (`return load64(&x); … return 3;`); and a copy of a bit
local made in a loop before the local is given an integer (`c = b; b = n;` in a loop body: Typer.bit_words judges each
binding once, in source order, and follows no loop).

**The shared files' check.** The hand-written shared files (every shared file but GENERATED_SHARED's and the _data.cyr
files: src/mathx.cyr, src/crf32.cyr, src/main.cyr and each _shared.cyr today) are never transformed, so no line rule,
rename, definition rule or width applies to them, but the compiler types their code as it types a tier module's: every
mode but --file refuses there what the type-aware check refuses in a tier module (every operator's and truth test's
rule, a slot's, an unmarked f32 or undeclared f64 return, a float through an untyped or integer pointer, an f32 passed
to store64, an f64 to store32 and a float to store8 or store16) and a closure, but for three forms that are the math
helpers' own
(SHARED_ACCEPTED): a value bound untyped in a fn (`var c = f32_from(y);`; a module-level global bound so is refused), a
float's address into load* / store* (`load64(&x)`), and a bit idiom (Typer.bit_idiom) into a float slot or returned as
f32 bits: a hex literal given whole (`return 0x7FC00000;`); f32_from's result or a load of a float's address (`&x` of an
f32 or f64, or an address led by a float pointer or array: `load64(&x)`, `load32(p)`, p a `*f32`); a call of a word fn;
a chain whose last top-level operator is a bit operator or a shift and that holds one of these calls or a bit local
(`load32(&x) & 0x7FFFFFFF`, `b & m`); a bit local (`var r: f64 = b;`). A hex literal inside a chain is no float's bits,
as a mask (`n & 0xFFFF_FFFF`) or spliced in by `|` or `^` (`n | 0x1`, `(m & 0xF_FFFF_FFFF_FFFF) | 0x3FF0_0000_0000_0000`
on an untyped m, `(0 - o) | 0x80000000`). Typer.bit_words finds these per file, to a fixpoint: a bit local is an untyped
local every binding of which (`var b = …;`, `b = …;`, `b &= m`) is a bit idiom (`b += 1`, the other arithmetic compounds
and `&b` end one), each binding judged once in source order; a bit parameter an untyped parameter that every call of its
fn in the file gives a bit idiom (`_bhv_t_core(load64(&x), 52)`'s b), none for a fn whose address is taken or
that another file the check reads names (a tier module, a test file, a shared file: Context.named_outside), whose
callers it does not judge; and a word fn one whose returns are all bit idioms, or one of whose returns is a bit idiom
other than a lone hex literal (f32_from's bits beside a call of a fn whose own returns are none). Refused there as in a
tier module, being how a dropped f64_from or _bhv_of_int reads: a declared
integer, an untyped parameter that is no bit parameter, an integer field, a decimal literal, a known fn's integer result
(a call given a float's bits included, as a bit count `_bhv_t_len(load64(&x))` is, and a count whose only bit return is
a hex sentinel), a load of any other address (an integer word: `load64(p + 8)` through a `*i64`, `load64(&n)`,
`load64(&x + 8)`, and an untyped pointer's or table's, `load32(q + 4 * k)`, whose type nothing states), a chain on no
float's bits (`(n >> 1) | (n & 1)`, `n & 0xFFFF_FFFF`, `n | 0x1`, `1 << sh`), and a bit local later given an integer (`b
= n;`) or whose address is taken (`store64(&b, n)`, and a read through it, `load64(&b)`, too). What reads as a bit
idiom but is none is under "Not seen".

Integrity of the shared files (every mode but `--file`): each float constant `BHV_<NAME>: f32` has its
`BHV64_<NAME>: f64`; mathx.cyr defines the shims `_bhv_widen(x: f32): f64` and `_bhv_narrow(x: f64)` (`# f32`) and
their identities `_bhv64_widen` / `_bhv64_narrow`; each `_bhv_cr_<fn>f` of crf32.cyr has its `_bhv64_cr_<fn>`.

`--self-test` runs the transform on an embedded sample module (SAMPLE_F32, with its shared part SAMPLE_SHARED) that uses
every rule and accepted form, against its expected f64 text (SAMPLE_F64); the f64 text must be a fixpoint of the
transform; each refused form (REFUSED, as a module; SUITE_FORMS, as a suite; SHARED_FORMS, as a hand-written shared
file) must give exactly its refusals, line by line (builtin-cmp's two f64 reasons as measured, and each new rule's
reason naming its form), and each accepted form (ACCEPTED; SHARED_ACCEPTED, as a shared file) none; a comment's f32
must be the twin's f64 but in a path or a file name; this checkout's shared files must classify the sample's
names as the expected text assumes; --file's header must be its text, within its width rule; each DOCTORED shared file
must give exactly its integrity problem; TREE_STEPS run --check and write mode on a scratch tree under
build/gen-f64/selftest/ (stale, CRLF, missing, orphaned and required twins, a module in no bundle, a reserved name, a
refused write, a shared file's silent form, a bit parameter given an integer by a tier module, a shared suite, bench
and fuzz harness, a test helper and a second shared file), then FILE_STEPS run --file there from another directory
(relative, absolute and dotted paths, each twin file_header's text, then transform()'s, the width boundary, a refusal
writing nothing, an OUT that is its IN refused); build_status must read BUILD_OUTPUTS' canned compiler output; and a
NEST_DEPTH-deep integer chain must be checked within NEST_CALLS calls of Typer.primary and NEST_SECONDS. `--build`
writes the sample, its twin and a fresh twin of every tier module under build/gen-f64/ and compiles, through
`cyrius build`, three programs: [lib] with the sample (the f32 tier), [lib] with each of its tier modules replaced by
its twin and the sample's twin ([lib.f64]), and both ([lib.dual]); each must compile with no warning (the core never
prints the large static data advisory, CLAUDE.md). A tier module that only another bundle takes (a bridge's, M10) is
listed as not compiled there; one that no bundle takes is refused.
"""
import os
import re
import subprocess
import sys
import time

# ── the files ──

# Hand-written (or generated by their own script) for both tiers: never transformed (ADR 012 Decision 5; plan §4.1).
# Every src/<module>_data.cyr (gen.py's) and src/<module>_shared.cyr is shared too (shared_paths).
SHARED = ("constants", "crf32", "mathx", "time", "text", "error", "logging", "json", "owned", "main")
# The shared files a script generates (gen.py: constants.cyr and every _data.cyr): the type-aware check reads the
# hand-written ones only (hand_written_shared), whose fix is here.
GENERATED_SHARED = ("src/constants.cyr",)
# tests/ files that serve both tiers or neither: the parity harness and the scaffold's smoke test, bench and fuzz.
SHARED_TESTS = ("bhava", "parity", "parity_bridges", "parity_core", "parity_const", "ulp")
# A tier module may not take one of these names: its suite would be a shared file, or the self-test sample's name.
RESERVED_STEMS = SHARED_TESTS + ("sample",)
TEST_EXTS = (".tcyr", ".bcyr", ".fcyr")

# The tier modules whose twins `--check` requires to exist. ADR 012 Decision 3: as accepted, every twin is generated
# at M12 (plan §7). None stands for every tier module but those TWINS_DEFERRED names (M12 part 1); the self-test passes
# its own sets.
TWINS_REQUIRED = None
# Tier modules whose twins wait, and why ({module: reason}): their sources are held to the conventions, and no twin is
# written or required (one on disk is reported). Empty since M12's bundles part: compat and physiology waited there for
# jantu 2.1.0's and sharira's f64 bundles, now vendored as [deps.jantu64] and [deps.sharira64].
TWINS_DEFERRED = {}

# The parity harness's module dispatchers (M12 part 3; jantu 2.1.0's form): tests/parity_tier.cyr, held to the
# conventions as a suite is (its `_par_*` helpers live in one program per tier, so the module naming rule does not apply)
# and transformed into tests/f64/parity_tier.cyr; and the f64 tier's driver, tests/f64/parity.tcyr, written from
# tests/parity.tcyr's include list. Three harness helpers carry the precision in their name or in a string: a result's
# binary32 bits (`_par_got_g`) become a binary64's (`_par_got_f`), an input's kind test (`_par_kind_g`) the binary64's
# (`_par_kind_f`), and `_par_sig`'s kind string, which no rule rewrites, is read by `_par_sig64` with each 'g' as 'f'
# (tests/parity_shared.cyr).
PARITY_TIER = "tests/parity_tier.cyr"
TEST_TWINS = {"_par_got_g": "_par_got_f", "_par_sig": "_par_sig64", "_par_kind_g": "_par_kind_f"}
TEST_TWIN = re.compile(r"\b(" + "|".join(TEST_TWINS) + r")(?=\()")
PARITY_TIER_HEADER = ("# {name} — the f64 tier's parity dispatchers, GENERATED by scripts/gen_f64.py.\n"
                      "# From tests/{name}; do not edit: change it or the transform.\n"
                      "# Regenerate: python3 -I -B scripts/gen_f64.py .\n")
DRIVER_HEADER = """# parity.tcyr — the f64 tier's parity harness, GENERATED by scripts/gen_f64.py from tests/parity.tcyr's includes.
# Do not edit: change tests/parity.tcyr, tests/parity_tier.cyr or the transform. Regenerate:
# python3 -I -B scripts/gen_f64.py .
#
# Replays the f64 tier's golden rows (tests/golden/f64/<module>.tsv, listed in tests/golden/modules.txt as
# `f64/<module>`; gen.py's builders at binary64) against the twins in src/f64/, through tests/f64/parity_tier.cyr
# (tests/parity_tier.cyr transformed) and the shared dispatchers' helpers (tests/parity_shared.cyr). Every other module
# is tests/parity.tcyr's or tests/parity_bridges.tcyr's. A row's outputs are compared in binary64 ulps, in the classes
# tests/parity.tcyr gives them.
"""
DRIVER_TAIL = """
# Routes an `f64/<module>` row to its dispatcher, the module's name without `f64/`: 1 handled, 0 pending, -1 unusable.
fn _par_dispatch(mp, ml, fp, fl): i64 {
    _par_got_n = 0;
    if (ml <= 4 || _par_eq(mp, 4, "f64/") != 1) { return 0; }
    return _par_tier_dispatch(mp + 4, ml - 4, fp, fl);
}

# The f32 tier's modules, the shared files' and the bridges' are tests/parity.tcyr's and tests/parity_bridges.tcyr's,
# and the f64 bridges' tests/f64/parity_bridges.tcyr's: this harness replays the f64 tier's core modules.
#must_use
fn _par_skip(mp, ml): i64 {
    if (ml > 4 && _par_eq(mp, 4, "f64/") == 1) { return _par_is_bridge(mp + 4, ml - 4); }
    return 1;
}

# 0 when every row of every f64 module is ok, else 1 (_par_main).
var exit_code = _par_main();
sys_exit_group(exit_code);
"""


BRIDGE_DRIVER_HEADER = """# parity_bridges.tcyr — the f64 tier's bridge harness, GENERATED by scripts/gen_f64.py from tests/parity_bridges.tcyr's
# includes. Do not edit: change tests/parity_bridges.tcyr, tests/parity_bridges_tier.cyr or the transform. Regenerate:
# python3 -I -B scripts/gen_f64.py .
#
# Replays the f64 bridges' golden rows (tests/golden/f64/<bridge>.tsv, `f64/<bridge>` in tests/golden/modules.txt)
# against the twins in src/f64/ and each sibling's f64 tier (jantu's and sharira's f64 bundles; the five binary64-only
# siblings' one bundle), through tests/f64/parity_bridges_tier.cyr (tests/parity_bridges_tier.cyr transformed).
"""
BRIDGE_DRIVER_TAIL = """
# Routes an `f64/<bridge>` row to its dispatcher, the bridge's name without `f64/`: 1 handled, 0 pending, -1 unusable.
fn _par_dispatch(mp, ml, fp, fl): i64 {
    _par_got_n = 0;
    if (ml <= 4 || _par_eq(mp, 4, "f64/") != 1) { return 0; }
    return _pb_tier_dispatch(mp + 4, ml - 4, fp, fl);
}

# Every module but the f64 bridges', `f64/<bridge>`, is another harness's.
#must_use
fn _par_skip(mp, ml): i64 {
    if (ml > 4 && _par_eq(mp, 4, "f64/") == 1) { return _par_is_bridge(mp + 4, ml - 4) == 0; }
    return 1;
}

# 0 when every row of every f64 bridge is ok, else 1 (_par_main).
var exit_code = 1;
if (_pb_alloc() == 1) { exit_code = _par_main(); }
sys_exit_group(exit_code);
"""
# The two harnesses with generated f64 twins (M12 part 3): (the dispatchers, their twin, the driver, its twin, the twin
# driver's header and routing, the includes the twin driver leaves out).
PARITY_SETS = [
    (PARITY_TIER, "tests/f64/parity_tier.cyr", "tests/parity.tcyr", "tests/f64/parity.tcyr", DRIVER_HEADER,
     DRIVER_TAIL, ("tests/parity_const.cyr",)),
    ("tests/parity_bridges_tier.cyr", "tests/f64/parity_bridges_tier.cyr", "tests/parity_bridges.tcyr",
     "tests/f64/parity_bridges.tcyr", BRIDGE_DRIVER_HEADER, BRIDGE_DRIVER_TAIL, ()),
]


def parity_driver(root, tiers, src="tests/parity.tcyr", tier_file=PARITY_TIER, twin="tests/f64/parity_tier.cyr",
                  header=DRIVER_HEADER, tail=DRIVER_TAIL, leave=("tests/parity_const.cyr",)):
    """A twin driver: src's includes, each tier module pointed at its twin, each two-tier sibling's bundle at its f64
    bundle (SIBLING_F64_LIB), tier_file at twin, and those in `leave` (the constants' replay, shared rows) left out;
    then alloc_init() and the routing (tail)."""
    out = [header]
    for line in read_text(root, src).split("\n"):
        m = re.match(r'include "(.+)"$', line)
        if not m:
            continue
        path = m.group(1)
        name = os.path.basename(path)[:-4]
        if path in leave:
            continue
        if path.startswith("src/") and name in tiers:
            path = f"src/f64/{name}.cyr"
        elif path.startswith("lib/") and name in SIBLING_F64_LIB:
            path = SIBLING_F64_LIB[name]
        elif path == tier_file:
            path = twin
        out.append(f'include "{path}"')
    return "\n".join(out) + "\n\nalloc_init();\n" + tail


# The siblings a bridge calls (plan §4.1, M10): the check reads each one's vendored bundle, lib/<name>.cyr.
SIBLINGS = ("bodh", "jantu", "jivanu", "mastishk", "sangha", "sharira", "tanmatra")
# Those with bhava's two tiers (ADR 012 Decision 7): the prefixes of their names, and the files of theirs that both
# tiers share besides every _shared and _data one (SHARED in their own scripts/gen_f64.py at the pinned tags).
SIBLING_TIERED = {
    "jantu": (("jnt", "Jnt", "JNT"), {"constants", "crf32", "mathx", "ucd", "error", "logging", "json", "debug"}),
    "sharira": (("shar", "Shar", "SHAR"), {"constants", "crf32", "mathx", "error", "logging", "json", "debug",
                                           "owned", "preset"}),
}
SIBLING_TIER_DATA = {"layout_data"}         # sharira's address helpers, which each of its tiers has its own of
SIBLING_NAME = re.compile("|".join(rf"\b_?{a}(?:64)?_\w+|\b{b}(?:64)?[A-Z]\w*|\b_?{c}(?:64)?_\w+"
                                   for (a, b, c), _ in SIBLING_TIERED.values()))
MATCH_OR = re.compile(r"\b\w+\s*\|\s*\w+\s*=>")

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


class Budget(Exception):
    """The self-test's bound on Typer.primary's calls for one text was passed (self_test's nested chains)."""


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


def sibling_twin(name):
    """The f64 tier's name for a name of a tiered sibling's, or None when it carries none of their prefixes."""
    for (low, camel, up), _ in SIBLING_TIERED.values():
        for pre in (f"_{low}", low, f"_{up}", up):
            if name.startswith(pre + "_"):
                return f"{pre}64_{name[len(pre) + 1:]}"
        if re.match(rf"{camel}[A-Z]", name):
            return f"{camel}64{name[len(camel):]}"
    return None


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
# The compiler's float builtins with an f64 result (cyrius 6.7.24's src/frontend: every "f64_*" name it knows, less
# f64_to and the f64_lt … f64_eq comparisons, which return integers). Measured at 6.7.24: the result is typed f64 as
# an operand of + - * /, and as a comparison's whole left operand it is typed as its argument is (`f64_floor(d) < e`
# compares floats, `f64_floor(u) < e` on an untyped u integers), but f64_from's, which is an f64 there too
# (`f64_from(u) < e` compares floats); an untyped `var u = f64_sqrt(d);` makes u an integer.
# f32_from's result is typed f32 in arithmetic and compared as an integer as a comparison's whole left operand:
# `f32_from(0.0) < g` is true for g = −1.0 (the module docstring, "Measured at 6.7.24").
F64_RESULT_BUILTINS = {"f64_from", "f64_sqrt", "f64_abs", "f64_ceil", "f64_floor", "f64_trunc", "f64_neg", "f64_add",
                       "f64_sub", "f64_mul", "f64_div", "f64_round", "f64_exp", "f64_exp2", "f64_ln", "f64_log2",
                       "f64_sin", "f64_cos", "f64_atan"}
# lib/math.cyr's fns on f64 bits (not builtins: untyped parameters, a `: i64` return, so their result is an untyped
# integer to the compiler, and the check does not type it); an f32 passed to one is still refused as a widening.
F64_ARG_LIBFNS = {"f64_min", "f64_max", "f64_clamp", "f64_lerp", "f64_sign", "f64_fract"}
F64_ARG_BUILTINS = (F64_RESULT_BUILTINS - {"f64_from"}) | {"f64_to", "f64_lt", "f64_gt", "f64_le", "f64_ge",
                                                         "f64_eq"} | F64_ARG_LIBFNS
BITS_BUILTINS = {"load8", "load16", "load64", "store8", "store16", "store64"}   # load32 / store32: refused outright
LOADS = {"load8", "load16", "load32", "load64"}       # an integer read from memory: a float's bits, in a shared file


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
        return ("A:" + b if b in FLOAT_TYPES + ("int",) else "other"), i
    if ptr == 1:
        return "*" + b, i
    return (b if ptr == 0 else "other"), i


class Fn:
    """One fn: its name, parameters [(name, type)], return ("f32" for an `# f32` marker on its `{` line, "f64",
    "other"), its pointer return type or None (ptr: "*f32", "*f64", "*int", "*S:<Name>" for `: *T`), the index of its
    body's `{` and `}`, and the line of its name."""
    __slots__ = ("name", "params", "ret", "ptr", "body", "end", "line")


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
                    # A parameter with no type (`n`, `n = 2`) is "untyped": an integer to the compiler (Env).
                    ty = "untyped" if b - a == 1 or toks[a + 1].text == "=" else "other"
                    if b - a >= 3 and toks[a + 1].text == ":":
                        ty, _ = parse_type(toks, a + 2, b)
                    f.params.append((toks[a].text, ty))
            # The return type runs to the body's `{`: a tuple `(i64, i64)`, a slice or a generic type included.
            j = close + 1
            while j < n and toks[j].text not in ("{", ";"):
                j = pairs[j] + 1 if toks[j].text in ("(", "[") else j + 1
            ret, f.ptr = "other", None
            if j < n and toks[close + 1].text == ":":
                ty, e = parse_type(toks, close + 2, j)
                if e == j:
                    ret = "f64" if ty == "f64" else "i64" if ty == "int" and toks[e - 1].text == "i64" else "other"
                    # A `: *T` fn's result is its typed pointer (P0-04: the warning-free way to one): `*f(p) = x` and
                    # `*(f(p) + 1) = x` store its element (measured, P0F-10.29-.30; Typer.call_type).
                    f.ptr = ty if ty.startswith("*") else None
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
            elif t.text in ("const", "var") and i + 3 < n and toks[i + 2].text == "=":
                # `const K = <literal>;` or `-<literal>`: an integer constant is an integer operand to the compiler,
                # and so is an untyped global given an integer literal (`var bhv_n = 7;`, `= -7;`) or an integer
                # chain of literals and names (`= 3 + 4;`, `= BHV_K;`, `= -(1 << 4);`: P0F-01.21), the chain's names
                # resolved by Env.lookup (INT_INIT: an integer when each is). An untyped global given anything else
                # (`var bhv_g = alloc(16);`; a float chain or a float global's copy, which holds the float's word,
                # P0F-09.14-.15, and whose declaration Typer.var_decl refuses when it is a float, untyped-float) is
                # "untyped": no rule types its value, but it is no typed pointer (Typer.untyped_store; measured:
                # `*bhv_g = x` writes 8 bytes, P0F-10.23). A const given a chain of float literals is an f64 to the
                # check (beside an f32 the compiler reads it as an f32 since 6.7.23, P0F-01.24), and a global given
                # a bare name is a copy, which keeps a typed global's type (COPY_INIT: `var GC = GF;` on GF: f64
                # compares as an f64, P0F-09.17-.18), as a const given a const's bare name, negated or not, does
                # (`const B = -A;`, P0F-01.27). A const's entry carries CONST_INIT, so Env.lookup tells a float
                # const's copy in a global (refused where it is declared) from one in a const (that float, P0F-01.26).
                k = i + 3 + (toks[i + 3].text == "-")
                names = int_chain(toks, i + 3, n)
                semi = k
                while semi < n and toks[semi].text != ";":
                    semi += 1
                const = CONST_INIT if t.text == "const" else ""
                if k + 1 < n and toks[k].kind == "num" and toks[k + 1].text == ";":
                    if t.text == "const":
                        globals_[name] = const + ("flit" if is_float_literal(toks[k].text) else "int")
                    elif not is_float_literal(toks[k].text):
                        globals_[name] = "int"
                elif names is not None and semi == k + 1 and toks[k].kind == "id" and (k == i + 3 or const):
                    globals_[name] = const + COPY_INIT + toks[k].text
                elif names is not None:
                    globals_[name] = const + INT_INIT + " ".join(names)
                elif t.text == "const" and literal_chain(toks, i + 3, semi):
                    globals_[name] = const + "f64"
                elif t.text == "var":
                    globals_[name] = "untyped"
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


# An untyped global's or a const's integer chain: "?int|<names>", an integer when each name is one (Env.lookup), else
# "untyped", a word no rule types but no typed pointer.
INT_INIT = "?int|"
# An untyped global's or a const's bare name (`var GC = GF;`), or a const's negated one (`const B = -A;`, of A's type):
# "?copy|<name>", that name's type when it is an integer, a typed f32 or a typed f64 (P0F-09.17-.18), else "untyped"
# (Env.lookup). A float const's copy (a float literal's or a chain's) is that float in a const (the compiler reads
# `const B = A;` as A, and `= -A;` as A negated: P0F-01.26-.27); in a global it is "untyped" here, though the compiler
# types it f64 (P0F-09.19-.20), and Typer.var_decl refuses the declaration.
COPY_INIT = "?copy|"
# Leads a const's entry (`?const|flit`, `?const|?copy|A`), so Env.lookup and Env.float_const tell a const from a global.
CONST_INIT = "?const|"
INT_CHAIN_OPS = {"+", "-", "*", "/", "%", "&", "|", "^", "<<", ">>", ">>>", "~", "!", "(", ")"}


LITERAL_CHAIN_TOKENS = {"+", "-", "*", "/", "(", ")"}


def literal_chain(toks, a, b):
    """toks[a:b] is number literals, + - * /, parentheses and unary minus only, its first literal a float literal: a
    chain of float literals (`0.1 * 0.1`, `1.0 / 3.0`, `-(0.5 + 0.25)`), which the compiler computes in binary64
    (P0F-09.14), so into an f32 slot it rounds that result once (P0F-07.89-.91), where Rust's f32 arithmetic rounds
    each operation to binary32; or a parenthesized one (`(0.5)`: a const given it is a float operand, `x < K` reading
    its binary64's low 32 bits, a scratch probe). A lone literal (`0.5`, `-0.5`) matches too: where this is asked
    (scan's const, Typer.slot, Typer.ret) its own rule is asked first."""
    nums = [k for k in range(a, b) if toks[k].kind == "num"]
    if not nums or not is_float_literal(toks[nums[0]].text):
        return False
    return all(toks[k].kind == "num" or toks[k].text in LITERAL_CHAIN_TOKENS for k in range(a, b))


def int_chain(toks, a, n):
    """The names of the integer chain toks[a:<;>] (integer literals, names and INT_CHAIN_OPS, no call, field or
    element), or None when it is no such chain."""
    names, operand, k = [], False, a
    while k < n and toks[k].text != ";":
        t = toks[k]
        if t.kind == "num" and not is_float_literal(t.text):
            operand = True
        elif t.kind == "id" and t.text not in KEYWORDS and not (k + 1 < n and toks[k + 1].text in ("(", ".", "[")):
            names.append(t.text)
            operand = True
        elif t.kind != "op" or t.text not in INT_CHAIN_OPS:
            return None
        k += 1
    return names if operand and k < n else None


def is_float_literal(text):
    """A numeric token is a float literal (a decimal point or an exponent, not hex)."""
    return bool(re.search(r"\.\d|[eE]", text)) and not text.lower().startswith("0x")


def struct_fields(toks, a, b):
    """{field: type} of a struct body toks[a:b] in declaration order (fields `name: type;`, separated by `;` or `,`),
    an untyped field (`k;`) as None, so a positional struct literal's elements line up with them."""
    fields, k = {}, a
    while k < b:
        if toks[k].kind == "id" and k + 1 < b and toks[k + 1].text == ":":
            name = toks[k].text
            fty, k = parse_type(toks, k + 2, b)
            fields[name] = fty
            continue
        if toks[k].kind == "id" and (k == a or toks[k - 1].text in (";", ",")) \
                and (k + 1 == b or toks[k + 1].text in (";", ",")):
            fields[toks[k].text] = None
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


_CODE_NAMES = {}


def code_names(text):
    """The names in a file's code, strings and comments excepted (cached by text: the self-test reads the same files
    for each scratch-tree step)."""
    if text not in _CODE_NAMES:
        _CODE_NAMES[text] = frozenset(m.group(0) for segs, _ in lex(text)
                                      for m in re.finditer(r"[A-Za-z_]\w*", masked(segs)[0]))
    return _CODE_NAMES[text]


_SIBLING_SCANS = {}


def sibling_scan(text):
    """(fns, structs, globals, {name: what both tiers may call it}) of a sibling's bundle, cached by text: the self-test
    makes a Context for each scratch step."""
    if text not in _SIBLING_SCANS:
        fns, structs, globals_, _, _, _, _ = scan(text)
        _SIBLING_SCANS[text] = fns, structs, globals_, sibling_map(text, structs)
    return _SIBLING_SCANS[text]


def sibling_map(text, structs):
    """{name: its twin's, or itself} of a tiered sibling's bundle: every name a bridge may use in both tiers (the module
    docstring, "The siblings"). {} for a sibling of one precision, whose names stay without it."""
    shared_stems = next((stems for (low, _, _), stems in SIBLING_TIERED.values()
                         if re.search(rf"^fn _?{low}_", text, re.M)), None)
    if shared_stems is None:
        return {}
    parts = re.split(r"^# --- (\w+)\.cyr ---$", text, flags=re.M)
    f32_structs = set()
    while True:
        more = {s for s, fields in structs.items() if s not in f32_structs
                and any(Context.holds_f32(ty, f32_structs) for ty in fields.values())}
        if not more:
            break
        f32_structs |= more
    tier, shared, holds = set(), set(), set()
    for stem, body in zip(parts[1::2], parts[2::2]):
        fns, _, globals_, defs, _, _, _ = scan(body)
        names = {name for _, _, name, _ in defs} | set(globals_)
        is_shared = stem not in SIBLING_TIER_DATA and (stem in shared_stems or stem.endswith(("_shared", "_data")))
        (shared if is_shared else tier).update(names)
        holds |= {f.name for f in fns if f.ret == "f32" or Context.holds_f32(f.ptr, f32_structs)
                  or any(Context.holds_f32(ty, f32_structs) for _, ty in f.params)}
        holds |= {name for name, ty in globals_.items() if Context.holds_f32(ty, f32_structs)}
    holds |= f32_structs
    out = {}
    for name in tier | shared:
        new = sibling_twin(name)
        if new is None or sibling_twin(name.replace("64", "", 1)) == name:     # not theirs, or their f64 tier's
            continue
        if name in tier or new in shared:
            out[name] = new
        elif name not in holds:
            out[name] = name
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
        self.texts = shared + tier
        self.tests = None                # [(path, text)] of tests/'s files (named_outside), read on first use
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
        # The siblings' own, after bhava's (P12: no bundle shares a name with bhava or another).
        self.siblings = {}
        for name in SIBLINGS:
            if os.path.isfile(os.path.join(root, "lib", f"{name}.cyr")):
                fns, structs, globals_, names = sibling_scan(read_text(root, f"lib/{name}.cyr"))
                for f in fns:
                    self.sigs.setdefault(f.name, f)
                for mine, theirs in ((self.structs, structs), (self.globals, globals_)):
                    for k, v in theirs.items():
                        mine.setdefault(k, v)
                self.siblings.update(names)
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
                if f.ret == "f32" or self.holds_f32(f.ptr, f32_structs) \
                        or any(self.holds_f32(ty, f32_structs) for _, ty in f.params):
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

    def named_outside(self, name, rel):
        """name occurs in the code of a file the check reads other than rel (None: in any): a shared file, a tier
        module, or a file of tests/ (a tier module's suite, bench or fuzz harness, a shared test file). A shared fn
        named so has callers the shared-file check does not judge (Typer.bit_words)."""
        if self.tests is None:
            tests = os.path.join(self.root, "tests")
            self.tests = [(f"tests/{f}", read_text(self.root, f"tests/{f}")) for f in sorted(os.listdir(tests))
                          if f.endswith(TEST_EXTS + (".cyr",)) and os.path.isfile(os.path.join(tests, f))] \
                if os.path.isdir(tests) else []
        return any(path != rel and name in text and name in code_names(text) for path, text in self.texts + self.tests)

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

# A one-line signature (`public fn` compiles at 6.7.24; a per-item `private fn` does not: `private` is a file's).
RETURN_MARKED = re.compile(r"^\s*(?:public\s+)?fn \w+\(.*\): i64 \{\s*$")
F32_LITERAL = re.compile(r"\bf32_from\((-?\d[\d_]*\.\d[\d_]*)\)")
INCLUDE = re.compile(r'^include "src/(\w+)\.cyr"', re.M)
SIBLING_INCLUDE = re.compile(r'^include "lib/(' + "|".join(sorted(SIBLING_TIERED)) + r')\.cyr"', re.M)
# Where `cyrius deps` vendors each two-tier sibling's f64 bundle: cyrius.cyml's [deps.jantu64] and [deps.sharira64] list
# dist/<name>-f64.cyr, and a module whose stem is not its dependency's name lands as lib/<dependency>_<file>.
SIBLING_F64_LIB = {"jantu": "lib/jantu64_jantu-f64.cyr", "sharira": "lib/sharira64_sharira-f64.cyr"}


PROSE_F32 = re.compile(r"(?<![-/])\bf32\b(?!/)")
# Rust's cast to f32 quoted in a comment's code span: refused, since the twin cannot tell a citation of the spec (the
# same in both tiers) from this tier's arithmetic in Rust's notation (measured on sharira 2.1.1's tier files: three
# island crossings of the first kind, two suite formulas of the second).
# Each code span is tested alone, so prose between two spans ("`r` as f32 bits; `x`") is no span. A span is a run of
# backticks, its text, and a run of as many (CommonMark's rule: ``as f32`` is one span), and the comment rules read a
# paragraph of full-line comments as one text (comment_paragraphs), so a span may wrap from one line to the next.
CODE_SPAN = re.compile(r"(?<!`)(`+)(?!`)(.*?)(?<!`)\1(?!`)", re.S)
RUST_CAST = re.compile(r"\bas\s+f32\b")
# A comment that pairs the two precisions: its twin would pair f64 with itself. They are joined by and, or, to, into,
# vs, versus, `&` or an arrow (_ARROW: `-`, `=` or `~` repeated with `<` before it, `>` after it or both, as `->`,
# `-->`, `<-`, `<->`, `=>`, `==>`, `<=>` and `~>`, or one character of Unicode's Arrows block or of its long arrows,
# U+2190-U+21FF and U+27F0-U+27FF, as `→`, `⇒`, `↦` and `⟶`), with an article (a, an, the) or none on either side of
# the word (`f32 and f64`, `an f32 into an f64`, `f64 to the f32`, `f32 ↔ f64`), or by a hyphenated `-to-`, `-and-`,
# `-or-` or `-vs-` (`f32-to-f64`; in `f64-to-f32` the f32 is a name's, kept); each word may sit in a code span
# (`` `f32` and `f64` ``) and take a possessive, with or without one word after it (`f32's and f64's`, `the f32's bits
# and the f64's`). NAMED stands for a bare f32 the transform rewrites.
NAMED = "\x01"
_ARROW = r"<?[-=~]+>|<[-=~]+|[\u2190-\u21ff\u27f0-\u27ff]"
_JOIN = (rf"(?:\s*(?:and|or|to|into|vs\.?|versus|&|{_ARROW})\s*(?:(?:an?|the)\s+)?"
         r"|-(?:to|and|or|vs)-)")
_OWN = r"(?:'s(?:\s+\w+)?)?"
PAIRED = re.compile(rf"`?\x01`?{_OWN}{_JOIN}`?f64\b|\bf64`?{_OWN}{_JOIN}`?\x01")


def comment_f32(comment, to="f64"):
    """A comment with the word f32 made the twin's f64, except where it names a file or a path (after a `-` or `/`,
    or before a `/`: a filed issue's name, which the f64 tier cites unchanged; "f32-tier" is prose and changes)."""
    return PROSE_F32.sub(to, comment)


def transform(text, consts, keep, tiers=None, siblings=None):
    """The f64 twin of one f32-tier file's text (the module docstring's table): consts are the float constants' base
    names, keep the shared names kept as they are, siblings the tiered siblings' names and their twins'. A suite's text (tiers given: the tier modules' names) also has its
    includes of tier modules pointed at their twins."""

    def rename(m):
        return m.group(0) if m.group(0) in keep else twin(m.group(0))

    def const(m):
        return f"BHV64_{m.group(1)}" if m.group(1) in consts else m.group(0)

    def sibling(m):
        return (siblings or {}).get(m.group(0), m.group(0))

    if tiers is not None:
        text = INCLUDE.sub(lambda m: f'include "src/f64/{m.group(1)}.cyr"' if m.group(1) in tiers else m.group(0), text)
        # A two-tier sibling's f32 bundle becomes its f64 one: the suite's twin calls its f64 tier (ADR 012 Decision 7).
        text = SIBLING_INCLUDE.sub(lambda m: f'include "{SIBLING_F64_LIB[m.group(1)]}"', text)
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
        code = SIBLING_NAME.sub(sibling, code)
        code = re.sub(r"\bf32\b", "f64", code)
        line = unmask(code, strings)
        if comment is not None:
            comment = re.sub(r"\b_bhv_cr_(\w+?)f\b", r"_bhv64_cr_\1", comment)
            comment = BHAVA_NAME.sub(rename, comment)
            comment = re.sub(r"\bBHV_(\w+)", const, comment)
            comment = SIBLING_NAME.sub(sibling, comment)
            line = line + "#" + comment_f32(comment)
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
     "an exponent literal ({m}): Cyrius 6.7.24 refuses it; write the decimal positionally"),
    ("uncalled-cr", re.compile(r"\b_bhv_cr_\w+?f\b(?!\()"),
     "{m} not called directly: the transform rewrites only a call `_bhv_cr_<fn>f(`"),
    ("ganita", re.compile(r"\b_?ganita_\w*"),
     "{m}: a direct call into ganita, whose names the transform does not rename: call _bhv_cr_*f or _bhv64_cr_* "
     "(src/crf32.cyr)"),
    ("match-or", MATCH_OR,
     "{m}: a match arm of two patterns is the arm of their bitwise or at 6.7.24 (`0 | 1 =>` is 1's alone), silently: "
     "write an arm for each"),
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
                             "no line for Cyrius 6.7.24, so after a comment it hides the code that follows)")
        for key, pat, msg in LINE_RULES:
            for m in pat.finditer(code):
                out.add(n, key, msg.format(m=m.group(0)))
        for m in SIBLING_NAME.finditer(code):
            if m.group(0) not in ctx.siblings:
                out.add(n, "sibling", f"{m.group(0)}, no name of jantu's or sharira's bundle that both tiers can use: "
                                      "one it does not define, one of its f64 tier, or a shared one that holds f32 "
                                      "and has no twin (ADR 012 Decision 7)")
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
            out.add(n, "non-ascii", f"a non-ASCII character (U+{ord(m.group(0)):04X}) in code: Cyrius 6.7.24 takes "
                                    "only ASCII outside strings and comments (a UTF-8 BOM included)")
        if comment is not None and comment.strip() == "f32" and not RETURN_MARKED.match(code.lstrip("﻿")):
            out.add(n, "marker", "an `# f32` return marker off a one-line `fn …(…): i64 {` signature (the transform "
                                 "would keep `: i64`)")
        if comment is not None and not code.strip():
            if re.match(r"assert\b", comment):
                out.add(n, "assert", "a `#assert`: the transform cannot carry a size or a value into the f64 tier")
            if module and re.match(r"define\b", comment):
                out.add(n, "define", "a `#define` in a tier module: both tiers would define its name")
    comment_violations(lines, out)


def comment_paragraphs(lines):
    """[(first line, text, [the offset where each of its lines starts])] of a file's comments, each with its bare f32
    words made NAMED (comment_f32): a run of full-line prose comments (no code on the line, text after the `#` that
    starts with a space: a directive such as `#must_use` ends a run, and so does a blank `#`) is one paragraph, its
    lines joined by a newline, so a code span or a pairing that wraps from one line to the next is read whole; a
    comment after code is a paragraph of its own."""
    out, run = [], []

    def close():
        if run:
            text, starts = "", []
            for _, t in run:
                starts.append(len(text))
                text += t + "\n"
            out.append((run[0][0], text, starts))
            run.clear()

    for n, (segs, comment) in enumerate(lines, 1):
        if comment is None:
            close()
            continue
        prose = not masked(segs)[0].strip() and comment[:1].isspace() and comment.strip()
        if not prose:
            close()
            out.append((n, comment_f32(comment, NAMED) + "\n", [0]))
            continue
        run.append((n, comment_f32(comment, NAMED)))
    close()
    return out


def comment_violations(lines, out):
    """The comment rules, on each paragraph (comment_paragraphs): Rust's cast `as f32` inside a code span, and a
    pairing of the precisions; each refused once, at the line where its first match starts."""
    for first, text, starts in comment_paragraphs(lines):
        def line_of(pos):
            return first + sum(1 for s in starts[1:] if s <= pos)
        seen = set()
        for m in PAIRED.finditer(text):
            n = line_of(m.start())
            if (n, "precisions") in seen:
                continue
            seen.add((n, "precisions"))
            pair = " ".join(m.group(0).replace(NAMED, "f32").replace("`", "").split())
            out.add(n, "precisions", f"a comment that pairs the precisions (`{pair}`): the twin would read "
                                     f"`{pair.replace('f32', 'f64')}`; name the formats binary32 and binary64")
        for m in CODE_SPAN.finditer(text):
            n = line_of(m.start())
            if not RUST_CAST.search(m.group(2).replace(NAMED, "f32")) or (n, "rust-cast") in seen:
                continue
            seen.add((n, "rust-cast"))
            span = " ".join(m.group(0).replace(NAMED, "f32").split())
            out.add(n, "rust-cast", f"Rust's cast to f32 quoted in a comment ({span}): the twin would say "
                                    "`as f64`, false where it cites the spec (an island's narrowing) and true where it "
                                    "writes this tier's arithmetic, which the transform cannot tell apart; name the "
                                    "crossing by its shim (_bhv_narrow) or the format (binary32), or write the formula "
                                    "in prose")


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
# Cyrius 6.7.24's binary operators by level, loosest first (the module docstring, "Measured at 6.7.24"): `||`,
# `&&`, one comparison, the additive level (+ - & | ^, left-associative), the multiplicative level (* / % << >> >>>,
# left-associative), then the unary prefixes (- ! ~ * &).
ADD_OPS = {"+", "-", "&", "|", "^", "+|", "-|", "+?", "-?"}
MUL_OPS = {"*", "/", "%", "<<", ">>", ">>>", "*|", "*?"}
BIT_CHAIN_OPS = {"&", "|", "^", "<<", ">>", ">>>"}                  # a shared file's bit idiom's last operator
INT_RESULT_OPS = (ADD_OPS | MUL_OPS) - {"+", "-", "*", "/"}       # an integer whatever their operands are
PREFIX = {"-", "!", "~", "*", "&"}
# A chain's operand as the compiler's float arms read it: a builtin's result is an f32 or f64 operand of + - * /, a
# float literal an f64 and an integer literal an integer.
CHAIN_TYPE = {"f32": "f32", "f32b": "f32", "f64": "f64", "f64b": "f64", "flit": "f64", "int": "int", "ilit": "int"}


class Env:
    """The types a fn body sees: its locals, then its parameters, then the file's and the shared globals."""

    def __init__(self, ctx, file_globals, params=(), locals_=None):
        self.ctx, self.file_globals = ctx, file_globals
        # An untyped parameter is an integer to the compiler (measured at 6.7.24 on the three targets: `x < n` on an
        # f32 x compares n's low 32 bits and `n * x` multiplies its bits, with a warning; `var e: f64 = n` and `g(n)`
        # keep its bits, silently).
        self.untyped = {n for n, ty in params if ty == "untyped"}
        self.params = {n: ("int" if ty == "untyped" else ty) for n, ty in params}
        self.locals = locals_ or {}
        self.copies = []                # [(name, start, end)] of each `var u = <init>;`, in order (locals_of)
        self.declared = set()           # the locals declared with a type
        self.untyped_locals = set()     # the locals only ever declared `var u = …;`
        self.bit_locals = set()         # a shared file's untyped locals bound to bit idioms (Typer.bit_words)
        self.groups = None              # {(open, in_slot): (type, text)} of each parenthesized group once the
                                        # locals are typed (Typer.primary, locals_of, run); None before

    def lookup(self, name, seen=frozenset()):
        for scope in (self.locals, self.params, self.file_globals, self.ctx.globals):
            if name in scope:
                ty = scope[name]
                const = ty is not None and ty.startswith(CONST_INIT)
                if const:                                           # a const's entry (scan, CONST_INIT)
                    ty = ty[len(CONST_INIT):]
                if ty is not None and ty.startswith(INT_INIT):     # a global's integer chain (scan, INT_INIT)
                    names = ty[len(INT_INIT):].split()
                    if name not in seen and all(self.global_type(m, seen | {name}) == "int" for m in names):
                        return "int"
                    return "untyped"
                if ty is not None and ty.startswith(COPY_INIT):    # a copy of a name (scan, COPY_INIT)
                    src_name = ty[len(COPY_INIT):]
                    src = self.global_type(src_name, seen | {name}) if name not in seen else None
                    if src in ("flit", "f64") and self.is_const(src_name):    # src is its type: no second walk
                        return src if const else "untyped"          # a const's is that float; a global's an integer
                    return src if src in ("int", "f32", "f64") else "untyped"
                return ty
        return None

    def is_const(self, name):
        """name is a const (scan, CONST_INIT), not a global, a local or an enum member."""
        for scope in (self.file_globals, self.ctx.globals):
            if name in scope:
                ty = scope[name]
                return ty is not None and ty.startswith(CONST_INIT)
        return False

    def float_const(self, name):
        """name is a const given a float (a float literal, a chain of float literals, a float const's name, negated or
        not), not a global, a local or an enum member."""
        return self.is_const(name) and self.global_type(name, frozenset()) in ("flit", "f64")

    def global_type(self, name, seen):
        """A global's or a const's type, its chain resolved (a global's initializer names no local)."""
        for scope in (self.file_globals, self.ctx.globals):
            if name in scope:
                return Env(self.ctx, self.file_globals).lookup(name, seen)
        return None

    def untyped_param(self, text):
        """text is the name of an untyped parameter (a local of that name is a "duplicate variable" at 6.7.24)."""
        return text in self.untyped


class Typer:
    """The type-aware check of one file's tokens (see the module docstring). shared: a hand-written shared file, which
    gets every rule, but accepts three forms that are the math helpers' own there (SHARED_ACCEPTED): a value bound
    untyped, a float's address into load* / store*, and a bit idiom (bit_idiom) into a float slot or returned as f32
    bits."""

    def __init__(self, ctx, fns, structs, globals_, toks, pairs, out, shared=False, rel=None):
        self.ctx, self.toks, self.pairs, self.out = ctx, toks, pairs, out
        self.rel = rel              # the file's repo-relative path (None: a text in no file, a self-test form)
        self.structs = dict(ctx.structs)
        self.structs.update(structs)
        self.sigs = dict(ctx.sigs)
        self.sigs.update({f.name: f for f in fns})
        self.globals = globals_
        self.fns = fns
        self.shared = shared
        self.in_slot = False        # value() is typing a value stored into a slot (call_type)
        self.word_fns = set()       # a shared file's fns that return a bit idiom (run, bit_idiom)
        self.calls = 0              # primary()'s calls so far, which the self-test bounds (budget: Budget past it)
        self.budget = None

    # ── operands ──

    def call_type(self, name):
        """A call's result type. A `: *T` fn's is its typed pointer (Fn.ptr), in a slot's value and out of one: `*f(p)`
        is its element and `f(p) + 1` a typed pointer (measured: `*f(p) = x` and `*(f(p) + 1) = x` store the element's
        4 bytes, P0F-10.29-.30). Inside a slot's value (value(), in_slot) a known fn's other result that is no float and
        a load's are integers too ("int"), as the compiler takes them (P0-12.07-.09: a `: i64` call's word kept in a
        float slot); as an operator's operand they stay not known (None)."""
        if name == "f32_from":
            return "f32b"
        if name in F64_RESULT_BUILTINS:
            return "f64b"
        if name == "sizeof":
            return "int"
        f = self.sigs.get(name)
        if f is None:
            return "int" if self.in_slot and name in LOADS else None
        if f.ptr is not None:
            return f.ptr
        t = {"f32": "f32ret", "f64": "f64"}.get(f.ret)
        return "int" if t is None and self.in_slot else t

    def member(self, ty, field):
        """A field's type: an untyped field (`k;`) is an integer to the compiler, as an untyped variable is."""
        if ty and ty.startswith(("S:", "*S:")):
            fields = self.structs.get(ty.split(":", 1)[1], {})
            return ("int" if fields[field] is None else fields[field]) if field in fields else None
        return None

    @staticmethod
    def element(ty):
        if ty in ("*f32", "A:f32"):
            return "f32"
        if ty in ("*f64", "A:f64"):
            return "f64"
        if ty in ("*int", "A:int"):                 # an integer pointer's or array's element (`v[0]`, `*v`)
            return "int"
        if ty and ty.startswith("*S:"):
            return ty[1:]
        return None

    def primary(self, i, stop, env):
        """(value type, index after, text) of the operand at toks[i]: an optional unary minus, then a literal, a
        string, a deref, a name or field chain with its calls and subscripts, `~` or `!` and an operand (an integer
        whatever it takes: `~n`, `!n`), or a parenthesized expression (its expression's type: a float chain's, an
        integer for an integer chain or a 0 or 1, `(n - m)`, `(n > 0)`, else None); (None, i, "") when none starts
        there."""
        self.calls += 1
        if self.budget is not None and self.calls > self.budget:
            raise Budget(f"Typer.primary called more than {self.budget} times")
        toks = self.toks
        j = i
        if j < stop and toks[j].text == "-":
            j += 1
        if j >= stop:
            return None, i, ""
        t = toks[j]
        if t.text in ("~", "!"):                            # a bit not or a logical not: an integer
            _, e, what = self.primary(j + 1, stop, env)
            if e == j + 1:
                return None, i, ""
            return "int", e, ("-" if j > i else "") + t.text + what
        if t.kind == "num":
            v = "flit" if is_float_literal(t.text) else "ilit"
            return v, j + 1, ("-" if j > i else "") + t.text
        if t.kind == "str":
            return "str", j + 1, ""
        if t.text == "*" and j + 1 < stop and toks[j + 1].kind == "id":
            v, k, what = self.chain(j + 1, stop, env)
            return self.element(v), k, "*" + what
        if t.text == "*" and j + 1 < stop and toks[j + 1].text == "(":
            # A deref of a parenthesized address has its address's element type: `*(q + 1)` and `*(1 + q)` on a `*f32`
            # are its f32 q[1] (measured: each stores q[1]'s 4 bytes, P0F-10.28, and an i64 stored so keeps its low 32
            # bits there, P0F-07.86).
            close = self.pairs[j + 1]
            if close == j + 1 or close >= stop:
                return None, i, ""
            return self.element(self.address(j + 2, close, env)), close + 1, "*" + self.text_of(j + 1, close + 1)
        if t.kind == "id" and t.text not in KEYWORDS:
            return self.chain(j, stop, env)
        if t.text == "(":
            # A parenthesized expression has its expression's type: `(a + b) < 0.5` compares an f32 (measured).
            close = self.pairs[j]
            if close == j:                                  # unmatched
                return None, i, ""
            if close >= stop:
                return None, stop, ""
            # Each group is typed once per fn and mode (env.groups), once its locals are typed: expr() and
            # operand_type() both reach a nested group, so typing it afresh each time costs time exponential in its
            # depth (NEST_DEPTH).
            key = (j, self.in_slot)
            if env.groups is None or key not in env.groups:
                v, what = self.expr(j + 1, close, env)
                if v is None and (self.operand_type(j + 1, close, env)[0] == "int" or self.logical(j + 1, close)):
                    v, what = "int", self.text_of(j + 1, close)     # an integer chain or a 0 or 1 (P0F-07.81)
                if env.groups is None:
                    return v, close + 1, f"({what})" if what else ""
                env.groups[key] = (v, what)
            v, what = env.groups[key]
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
        operand's own type (single); for a chain, what its last top-level operator leaves (measured at 6.7.24): an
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

    def strip(self, a, b):
        """(a, b) of toks[a:b] with the parentheses around the whole of it removed (`((p))` is p)."""
        toks, pairs = self.toks, self.pairs
        while a < b and toks[a].text == "(" and pairs[a] == b - 1:
            a, b = a + 1, b - 1
        return a, b

    def operands(self, a, b):
        """[(start, end, operator before it or None)] of the top-level operands of toks[a:b], split at each binary
        operator outside brackets (`p + 4 * k` gives p, 4 and k)."""
        toks, pairs = self.toks, self.pairs
        out, start, before, k = [], a, None, a
        while k < b:
            t = toks[k]
            if t.text in ("(", "[") and k < pairs[k] < b:
                k = pairs[k] + 1
                continue
            if t.kind == "op" and t.text != "." and k > start and self.ends_operand(k - 1):
                out.append((start, k, before))
                start, before = k + 1, t.text
            k += 1
        out.append((start, b, before))
        return out

    def address(self, a, b, env):
        """The type of the address toks[a:b] that a deref `*(…)` stores through or reads, as the compiler types it
        (measured at 6.7.24): parentheses looked through; one operand's own type (a `: *T` fn's result its typed
        pointer: `*(f(p) + 1)`, P0F-10.30); for a sum or difference (no additive operator but + and -), the type of a
        typed pointer among its operands (a typed pointer steps by elements, P0-01: `*(q + 1)`, `*(1 + q)`, `*(q + k)`
        and `*((q) + 1)` each store q[1]'s 4 bytes, P0F-10.28, `*(q - 1)` the element before q's); else None (`p + 4`
        on an untyped p, an integer chain, an unknown call). Not seen: a typed pointer right of `-` (`*(1 - q)`), a
        difference of two (`*(q - p)`, an element count) and a product (`*(q * 2)`) are typed as q's element too."""
        a, b = self.strip(a, b)
        if a >= b:
            return None
        parts = self.operands(a, b)
        if len(parts) == 1:
            v, e, _ = self.primary(a, b, env)
            return v if e == b else None
        if any(op in ADD_OPS - {"+", "-"} or op in CMP or op in ("&&", "||") for _, _, op in parts):
            return None
        ptrs = [t for t in (self.address(s, e, env) for s, e, _ in parts) if t and t.startswith("*")]
        return ptrs[0] if ptrs else None

    def untyped_word(self, a, b, env):
        """toks[a:b], an operand of an address, is a word with no pointer type: an untyped parameter, local or global,
        or an integer (an i64 name, an integer field or const, `~n`, a known fn's `: i64` result; a `: *T` fn's result
        is its typed pointer, call_type)."""
        a, b = self.strip(a, b)
        if b - a == 1 and self.toks[a].kind == "id":
            name = self.toks[a].text
            if name in env.untyped_locals or env.lookup(name) == "untyped":     # an integer name: primary's
                return True
        in_slot, self.in_slot = self.in_slot, True          # a known fn's integer result is an integer here
        try:
            v, e, _ = self.primary(a, b, env)
        finally:
            self.in_slot = in_slot
        return e == b and v == "int"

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
        f32_from's or a builtin's result as f32 or f64 and a float literal as f64 (a chain of float literals is
        computed in binary64: `var e: f64 = GH` on `var GH = 0.5 + 0.25;` reads 0x3FE8000000000000, P0F-09.14, and
        `var y: f32 = 0.1 * 0.1` rounds that binary64 once, P0F-07.89); (None, text) for an integer literal or an
        untyped first operand, or when a comparison, a logical, bit or other operator sits at the top level (no float,
        or not known)."""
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
        if v in F64V or v == "flit":
            return "f64", text
        return None, text

    def float_chain(self, a, b):
        """toks[a:b] is a chain of float literals (literal_chain)."""
        return literal_chain(self.toks, a, b)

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
        """The type the check gives an untyped `var u = <toks[a:b]>;`, measured at 6.7.24: a bare float or integer
        name's or a field chain's (`x`, `p.joy`), f64 for a float const's (`const K = 0.5;`), and a `: f64` fn's
        call's; None for anything else (`-x`, a builtin's result and every expression make u an integer; `(x)`, `v[i]`
        and `*p` have made u a float since 6.7.23, and are refused all the same: declare its type; a pointer's copy is
        untyped: `u[0]` does not compile)."""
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

    def local_type(self, a, b, env):
        """The type of an untyped local `var u = <toks[a:b]>;`, as the compiler gives it (measured at 6.7.24): a typed
        copy's (copy_type); a struct literal's struct; not known (None) for a name or field chain of no known scalar
        type or a call of a fn the check has no signature for (a lib/ fn's result may be typed); else an integer: a
        literal, an expression, a known fn's or a builtin's result."""
        ty = self.copy_type(a, b, env)
        if ty is not None:
            return ty
        lit = self.literal_struct(a, b)
        if lit is not None:
            return "S:" + self.toks[lit].text
        toks = self.toks
        if a < b and toks[a].kind == "id" and toks[a].text not in KEYWORDS:
            if a + 1 < b and toks[a + 1].text == "(" and self.pairs[a + 1] + 1 == b:
                name = toks[a].text
                known = name in self.sigs or name in F64_RESULT_BUILTINS or name in BITS_BUILTINS \
                    or name in ("f32_from", "load32", "sizeof")
                return "int" if known else None
            k = a + 1
            while k + 1 < b and toks[k].text == "." and toks[k + 1].kind == "id":
                k += 2
            if k == b:
                return None
        return "int" if a < b else None

    def literal_struct(self, a, b):
        """The index of the struct's name when toks[a:b] is a struct literal `S { … }` of a known struct, in
        parentheses or not; else None."""
        toks, pairs = self.toks, self.pairs
        while a < b and toks[a].text == "(" and pairs[a] == b - 1:
            a, b = a + 1, b - 1
        if b - a >= 3 and toks[a].kind == "id" and toks[a + 1].text == "{" and pairs[a + 1] == b - 1 \
                and toks[a].text in self.structs:
            return a
        return None

    def leaves(self, name, seen):
        """The types of a struct's leaves in declaration order, each nested struct field's own leaves in its place (a
        positional struct literal fills them so)."""
        out = []
        for ty in self.structs.get(name, {}).values():
            inner = ty[2:] if ty and ty.startswith("S:") else None
            if inner in self.structs and inner not in seen:
                out += self.leaves(inner, seen | {name})
            else:
                out.append(ty)
        return out

    def struct_literal(self, line, a, b, env):
        """A declaration's initializer toks[a:b] that is a struct literal: each element into its field, named
        (`S { k: 0, s: n }`) or positional (`S { 0, n }`: the leaves in declaration order, or the fields when a nested
        struct is given whole; neither count, not known)."""
        s0 = self.literal_struct(a, b)
        if s0 is None:
            return
        toks = self.toks
        fields = self.structs[toks[s0].text]
        elems = [(s, e) for s, e in split_args(toks, s0 + 2, self.pairs[s0 + 1]) if e > s]
        if elems and all(e - s >= 3 and toks[s].kind == "id" and toks[s + 1].text == ":" for s, e in elems):
            for s, e in elems:
                v, what = self.value(s + 2, e, env)
                self.slot(toks[s].line, "struct literal's field", fields.get(toks[s].text), v, what, env, (s + 2, e))
            return
        leaves = self.leaves(toks[s0].text, set())
        targets = leaves if len(elems) == len(leaves) else list(fields.values()) if len(elems) == len(fields) else []
        for (s, e), ty in zip(elems, targets):
            v, what = self.value(s, e, env)
            self.slot(toks[s].line, "struct literal's field", ty, v, what, env, (s, e))

    def value(self, a, b, env):
        """(value type, text) of toks[a:b] stored into a slot: expr()'s, with a known fn's result that is no float
        and a load's typed as the integers they are (call_type); "int" for an integer chain (`3 + 4`, `n & 1`,
        `bhv_n() + 1`, `(n - m) / 2`), which expr() leaves untyped, and for a comparison's, `&&`'s or `||`'s 0 or 1 at
        the top level (`n > 0`: measured, P0F-07.75). primary() types the rest: a parenthesized group or a negated one
        has its inner expression's type (`(n & 1)`, `-(n > 0)`, P0F-07.77-.80), and `!n` and `~n` are integers."""
        self.in_slot = True
        try:
            v, what = self.expr(a, b, env)
            if v is None and a < b and (self.operand_type(a, b, env)[0] == "int" or self.logical(a, b)):
                return "int", self.text_of(a, b)
            return v, what
        finally:
            self.in_slot = False

    def logical(self, a, b):
        """toks[a:b] is a comparison, `&&` or `||` at its top level: a 0 or 1."""
        toks = self.toks
        if a >= b:
            return False
        k = a
        while k < b:
            t = toks[k]
            if t.text in ("(", "[") and k < self.pairs[k] < b:
                k = self.pairs[k] + 1
                continue
            if t.kind == "op" and (t.text in CMP or t.text in ("&&", "||")) and k > a and self.ends_operand(k - 1):
                return True
            k += 1
        return False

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

    def slot(self, line, slot, target, v, what, env=None, rng=None):
        """A value of type v, toks[rng[0]:rng[1]], stored into a slot of type target (a variable, field, element,
        parameter, struct literal's field or return)."""
        if target == "f64" and v == "f32ret":
            self.out.add(line, "widen", f"the f32 bits {what} returns into an f64 {slot} are kept as an integer's: "
                                        "bind them to `var r: f32`, then widen with _bhv_widen")
        elif target == "f64" and v in F32V:
            self.out.add(line, "widen", f"an f32 ({what}) into an f64 {slot}, an implicit widening: widen with "
                                        "_bhv_widen")
        elif target == "f32" and v in F64V and rng is not None and self.float_chain(*rng):
            # No bare decimal: Rust computes `0.1 * 0.1` in binary32 for an f32, the compiler in binary64, rounded
            # once into the slot (P0F-07.89-.91).
            self.out.add(line, "narrow", f"a chain of float literals ({what}) into an f32 {slot}: the compiler "
                                         "computes it in binary64 and rounds the result once (P0F-07.89: `0.1 * 0.1` "
                                         "gives 0x3C23D70A, Rust's f32 arithmetic 0x3C23D70B), silently; write each "
                                         "literal as f32_from(<decimal>), or one decimal")
        elif target == "f32" and v in F64V:
            self.out.add(line, "narrow", f"an f64 ({what}) into an f32 {slot}, an implicit narrowing: narrow with "
                                         "_bhv_narrow")
        elif target in FLOAT_TYPES and v and v.startswith("*"):
            # A typed pointer is an integer word: a `: *T` fn's result or a pointer variable, its deref forgotten.
            ptr = self.text_of(*rng) if rng is not None else what
            self.out.add(line, "int-slot", f"a pointer ({ptr}) into an {target} {slot} keeps the address's bits "
                                           f"(P0F-07.88), silently: dereference it (`*{ptr}`) or index it")
        elif target in FLOAT_TYPES and v in ("int", "ilit") and not (
                self.shared and rng is not None and self.bit_idiom(rng[0], rng[1], env)):  # a shared file's bits
            if env is not None and env.untyped_param(what):
                self.out.add(line, "untyped-param", f"{what}, an untyped parameter, into an {target} {slot}: the "
                                                    "compiler takes an untyped parameter as an integer, so its bits "
                                                    f"are kept, silently; declare its type (`{what}: i64`, then "
                                                    "convert)")
            elif v == "ilit" and what.strip("()-") == "0":
                self.out.add(line, "int-slot", f"an integer ({what}) into an {target} {slot}: right only because 0's "
                                               "bits are +0.0's (P0F-07.45; `-0` is +0.0 too), as no other integer's "
                                               "are; write the decimal (0.0, or -0.0)")
            else:
                self.out.add(line, "int-slot", f"an integer ({what}) into an {target} {slot} keeps its bits, not its "
                                               "value (P0F-07, P0F-08): convert it with "
                                               f"{'_bhv_of_int' if target == 'f32' else 'f64_from'} into a typed "
                                               "local, or write a decimal")

    def bit_idiom(self, a, b, env):
        """toks[a:b] is one of a hand-written shared file's bit idioms, the only integers it may store into a float slot
        or return as f32 bits: a hex literal given whole (`0x7FC00000`); f32_from's result or a load of a float's
        address (`load64(&x)`, bits_call); a call of a word fn (bit_words: one that returns f32_from's bits, or a
        parameter that every call gives a float's bits); a chain whose last top-level operator is a bit operator or
        a shift and that holds one of these calls or a bit local (takes_bits: `load32(&x) & 0x7FFFFFFF`); a bit local
        (env.bit_locals: an untyped local every binding of which is one of these, or a bit parameter). Never a
        declared integer, an untyped parameter that is no bit parameter, an integer field, a decimal literal, a call of
        any other fn (one given a float's bits included), a load of any other address (`load64(p + 8)`), or a chain on
        none of these (`(n >> 1) | (n & 1)`, `n & 0xFFFF_FFFF`, `n | 0x1`, `1 << sh`: an integer that lost its
        f64_from, a hex literal masked or spliced in)."""
        toks, pairs = self.toks, self.pairs
        while a < b and toks[a].text == "(" and pairs[a] == b - 1:
            a, b = a + 1, b - 1
        if a >= b:
            return False
        t = toks[a]
        if b - a == 1:
            if t.kind == "num":
                return t.text.lower().startswith("0x")
            return t.kind == "id" and t.text in env.bit_locals
        if t.kind == "id" and toks[a + 1].text == "(" and pairs[a + 1] == b - 1:
            return self.bits_call(a, env)
        ops, k = [], a
        while k < b:
            x = toks[k]
            if x.text in ("(", "["):
                if not k < pairs[k] < b:
                    return False
                k = pairs[k] + 1
                continue
            if x.kind == "op" and x.text != "." and k > a and self.ends_operand(k - 1):
                if x.text not in ADD_OPS | MUL_OPS:
                    return False
                ops.append(k)
            k += 1
        adds = [k for k in ops if toks[k].text in ADD_OPS]
        return bool(ops) and toks[(adds or ops)[-1]].text in BIT_CHAIN_OPS and self.takes_bits(a, b, env)

    def takes_bits(self, a, b, env):
        """toks[a:b] holds a float's bits: a load of a float's address, an f32_from call, a word fn's call or a bit
        local anywhere in it (not a field of that name). A hex literal is none, as a mask (`n & 0xFFFF_FFFF`) or
        spliced in (`n | 0x1`, `(0 - o) | 0x80000000`): an integer with a pattern or'd in is an integer."""
        toks = self.toks
        for k in range(a, b):
            t = toks[k]
            call = k + 1 < b and toks[k + 1].text == "("
            if t.kind == "id" and call and self.bits_call(k, env):
                return True
            if t.kind == "id" and not call and t.text in env.bit_locals and not (k > 0 and toks[k - 1].text == "."):
                return True
        return False

    def bits_call(self, k, env):
        """toks[k] calls a fn whose result is a float's bits: f32_from, a word fn (bit_words), or a load whose address
        is a float's: `&x` of an f32 or f64 (a local, a parameter, a global, an element), or an address led by a float
        pointer or array (`load32(p)`, `load64(p + k)`, p a `*f32`, `*f64`, `f32[N]` or `f64[N]`). A load of any
        other address reads an integer word: a stored count or exponent (`load64(p + 8)` through a `*i64`), and an
        untyped pointer's or table's word (`load32(q + 4 * k)`, `load64(&T + ti)`), whose type nothing states."""
        toks, name = self.toks, self.toks[k].text
        if name == "f32_from" or name in self.word_fns:
            return True
        if name not in LOADS:
            return False
        a, b = k + 2, self.pairs[k + 1]
        if a < b and toks[a].text == "&":
            return self.single(a + 1, b, env)[0] in FLOAT_TYPES
        e = self.operand_end(a, b)                          # the address's leading operand
        return e is not None and self.single(a, e, env)[0] in ("*f32", "*f64", "A:f32", "A:f64")

    def bindings_of(self, f, env):
        """[(name, start, end, how)] of each binding of an untyped local or parameter in fn f, in source order: `var u =
        …;` and `u = …;` ("set": a bit idiom or not), a compound bit operator (`u &= m`, `u <<= 1`: "keep", its bits
        stay bits), any other compound operator (`u += 1`: "other"), and its address taken (`&u`: "other", since a
        store through it, `store64(&u, n)`, is not read)."""
        toks = self.toks
        names = ({n for n, _, _ in env.copies} | env.untyped) - env.declared     # a declared local is never one
        out = []
        for k in range(f.body + 1, f.end - 1):
            t, nxt = toks[k], toks[k + 1]
            if toks[k - 1].text == "var" and nxt.text == "=":
                continue                                    # env.copies has it
            if t.kind == "id" and t.text in names and toks[k - 1].text == "&" and not self.ends_operand(k - 2):
                out.append((t.text, k, k, "other"))         # its address taken: a store through it is unseen
                continue
            if t.kind != "id" or t.text not in names or nxt.kind != "op" or toks[k - 1].text in (".", "*", "&", "var"):
                continue
            if nxt.text == "=":
                out.append((t.text, k + 2, self.statement_end(k + 2, f.end), "set"))
            elif nxt.text in ("&=", "|=", "^=", "<<=", ">>=", ">>>="):
                out.append((t.text, k + 2, k + 2, "keep"))
            elif nxt.text in ("+=", "-=", "*=", "/=", "%="):
                out.append((t.text, k + 2, k + 2, "other"))
        out += [(n, s, e, "set") for n, s, e in env.copies if n in names]
        return sorted(out, key=lambda x: x[1])

    def lone_hex(self, a, b):
        """toks[a:b] is one hex literal, in parentheses or not."""
        toks, pairs = self.toks, self.pairs
        while a < b and toks[a].text == "(" and pairs[a] == b - 1:
            a, b = a + 1, b - 1
        return b - a == 1 and toks[a].kind == "num" and toks[a].text.lower().startswith("0x")

    def bit_words(self, envs):
        """A shared file's bit locals, bit parameters and word fns, to a fixpoint (each grows only as the others do).
        A bit local is an untyped local every binding of which (`var u = …;`, `u = …;`) is a bit idiom, each binding
        judged once, in source order, against the bit locals bound before it: a loop is not followed, so a copy made
        before its source is given an integer stays one (`c = b; b = n;` in a loop body), while the straight-line
        copy after it is none. A bit parameter is an untyped parameter that every call of its fn in the file gives a
        bit idiom, and that every binding in its fn keeps one (`_bhv_t_core(load64(&x), 52)`'s b): none for
        a fn named outside a call, outside any fn, or in another file the check reads (a tier module, a suite, a
        shared test file or another shared file: Context.named_outside), whose callers it does not judge. A declared
        local is neither. A word fn returns bit idioms: every one of its returns is a bit idiom, or one is a bit idiom
        other than a lone hex literal (`var c = f32_from(y); … return c;` beside `return _bhv_t_unord(…);` makes
        `_bhv_t_pick` one, whose call another fn may return as f32 bits); a count with one hex sentinel (`return
        0xFFFF; … return 3;`) is none, and so is `_bhv_t_unord`, whose `(0 - o) | 0x80000000` holds no float's
        bits."""
        toks = self.toks
        by_name = {f.name: (a, b, f, env) for a, b, f, env in envs}
        binds = {f.name: self.bindings_of(f, env) for _, _, f, env in envs}
        calls, escapes = [], set()                          # (callee, args, the caller's env); fns named, not called
        scope = {k: env for a, b, _, env in envs for k in range(a + 1, b)}
        for k, t in enumerate(toks):
            if t.kind != "id" or t.text not in by_name or (k > 0 and toks[k - 1].text in ("fn", ".")):
                continue
            if k + 1 < len(toks) and toks[k + 1].text == "(" and k in scope:
                calls.append((t.text, split_args(toks, k + 2, self.pairs[k + 1]), scope[k]))
            else:                                           # a fn pointer, or a call outside any fn: callers unseen
                escapes.add(t.text)
        params = {}                                         # fn name -> its bit parameters
        while True:
            for _, _, f, env in envs:
                bit, other = set(params.get(f.name, ())), set()
                for name, s, e, how in binds[f.name]:
                    env.bit_locals = bit - other
                    if how == "other" or (how == "set" and not self.bit_idiom(s, e, env)):
                        other.add(name)
                    elif how == "set":
                        bit.add(name)
                env.bit_locals = bit - other
            words = set()
            for a, b, f, env in envs:
                rets = []
                for k in range(a + 1, b):
                    if toks[k].kind == "id" and toks[k].text == "return":
                        e = self.statement_end(k + 1, b)
                        if e > k + 1:
                            rets.append((k + 1, e))
                bits = [(s, e) for s, e in rets if self.bit_idiom(s, e, env)]
                if bits and (len(bits) == len(rets) or not all(self.lone_hex(s, e) for s, e in bits)):
                    words.add(f.name)
            new = {}
            for name, (_, _, f, env) in by_name.items():
                mine = [(args, cenv) for callee, args, cenv in calls if callee == name]
                if not mine or name in escapes or self.ctx.named_outside(name, self.rel):
                    continue
                for i, (p, ty) in enumerate(f.params):
                    if ty == "untyped" and p in env.untyped and all(
                            i < len(args) and self.bit_idiom(args[i][0], args[i][1], cenv) for args, cenv in mine):
                        new.setdefault(name, set()).add(p)
            if words == self.word_fns and new == params:
                return
            self.word_fns, params = words, new

    def untyped_store(self, line, s, k, env, v, what):
        """`*p = <float>` (or `*p += <float>`, …) at toks[s:k], the address p with no pointer type (address() finds
        no typed pointer in it) and one of its top-level operands, parentheses stripped, a word with no pointer type
        (untyped_word): an untyped parameter, local or global (`var bhv_g = alloc(16);`), an integer, an untyped or
        integer field (`*t.p`); so `*v`, `*(v)`, `*(v + 4)`, `*(8 + v)`, `*((p) + 4)` and `*(4 + p)` on `var p =
        alloc(16);` or on a pointer's untyped copy `var p = q;` or `var p = f(p0);` of a `: *f32` fn (arithmetic on an
        untyped word gives no typed pointer), and an integer expression (`*(4 + 8)`). No `*T` tells the store its width,
        so it writes 8 bytes (measured: an f32 stored so zeroes the f32 after it, P0F-10.10-.15, .19-.20, .22-.23, .32);
        declare p's pointer type. A `: *T` fn's result is a typed pointer (call_type): `*f(p) = x`. (`p[0]` on
        such a p does not compile.) Not seen: an address whose words the check cannot type (a lib/ fn's result:
        `*(alloc(16) + 4)`)."""
        toks = self.toks
        if s is None or toks[s].text != "*" or not (v in FLOATV or v == "flit"):
            return
        a, b = self.strip(s + 1, k)
        if a >= b:
            return
        ty = self.address(a, b, env)
        if ty is not None and ty.startswith("*"):           # a typed pointer: its element's store (int_store, slot)
            return
        bad = self.operand_type(a, b, env)[0] == "int" or any(
            self.untyped_word(p, q, env) for p, q, _ in self.operands(a, b))
        if b - a == 1 and toks[a].kind == "id":
            name = toks[a].text
            fix = f"declare `{name}: *f32` (or `*f64`)"
        else:
            name = self.text_of(a, b)
            fix = "give the field or the pointer the type `*f32` (or `*f64`)"
        if bad:
            self.out.add(line, "untyped-ptr", f"a float ({what}) stored through {name}, an address with no pointer "
                                              "type: with no `*T` the store writes 8 bytes, so an f32 zeroes the f32 "
                                              f"after it (P0F-10.10), silently; {fix}")

    def int_store(self, line, s, k, env, lv, v, what):
        """`*p = <float>` or `p[i] = <float>` at toks[s:k] where p is an integer pointer or array (`*i64`, `*u32`,
        `*u8`, `i64[N]`, `u8[N]`; a deref of a parenthesized address on one, `*(v + 1)`): the store takes the element's
        type, not the float's, so through a `*i64` an f32 writes 8 bytes and zeroes the f32 after it (P0F-10.17-.18,
        .21), and through a `*u8` it writes the float's low byte (P0F-10.25), silently. Every width is refused, those
        that write the float's own bytes too (an f32 through a 32-bit pointer, P0F-10.24; an f64 through a `*i64`,
        P0F-10.27): a float lives in an element-typed array (CLAUDE.md), and the check reads every integer width as
        one type."""
        toks = self.toks
        if s is None or lv != "int" or not (v in FLOATV or v == "flit"):
            return
        if toks[s].text == "*" or toks[k - 1].text == "]":
            self.out.add(line, "int-ptr", f"a float ({what}) stored through {self.text_of(s, k)}, an integer pointer "
                                          "or array: the store takes its element type, not the float's (through a "
                                          "`*i64` an f32 writes 8 bytes and zeroes the f32 after it, P0F-10.17; "
                                          "through a `*u8`, its low byte, P0F-10.25), silently; declare it `*f32` or "
                                          "`f32[N]` (or the f64 forms)")

    def store_word(self, line, name, arg, env):
        """A float passed as the value of store8, store16, store32 or store64 (toks[arg]): the store writes its own
        width, so store64 writes an f32 as its 8-byte word and zeroes the f32 after it (measured, P0F-10.26), store32
        writes an f64's low 32 bits (P0F-10.31), and store8 or store16 keeps a float's low bytes. In a tier module every
        float is refused (a float's bits are the math helpers'; store32 is refused there outright); in a shared file a
        float of the store's own width is a bit idiom and accepted: an f64 into store64, an f32 into store32."""
        v, what, _ = self.operand_type(arg[0], arg[1], env)
        if v not in FLOATV or (self.shared and name == "store64" and v in F64V) \
                or (self.shared and name == "store32" and v not in F64V):
            return
        if name == "store32":
            self.out.add(line, "int-ptr", f"an f64 ({what}) passed to store32: it writes the f64's low 32 bits "
                                          "(P0F-10.31), silently; store an f64's bits with store64, or narrow it "
                                          "with _bhv_narrow first")
            return
        fix = "store an f32's bits with store32" if self.shared else "store a float through a `*f32` or `*f64`"
        self.out.add(line, "int-ptr", f"a float ({what}) passed to {name}, an integer store: it writes its own width, "
                                      "so store64 writes an f32's 8-byte word and zeroes the f32 after it "
                                      f"(P0F-10.26), silently; {fix}")

    def bits_hint(self):
        """Where a float's bits come from: in a tier file the math helpers, in a shared file (the math helpers' own) an
        explicit load of the float's address."""
        if self.shared:
            return "take its bits explicitly first (load32(&x), load64(&x))"
        return "its bits are the math helpers' (src/mathx.cyr)"

    def truth(self, line, a, b, env, shape):
        """toks[a:b], a condition or an operand of `&&` / `||`, tested for truth: refused when the compiler types it as
        a float, a chain included (measured at 6.7.24: `if (a * b)`, `while (a - b)`, a `for` condition `a * b`,
        `a * b && n > 0`, `n > 0 && a * b` and `n > 0 && -x` test the bits, with a warning, so −0.0 is true)."""
        v, _, _ = self.operand_type(a, b, env)
        if v in FLOATV:
            self.out.add(line, "truth", f"a float tested for truth (`{shape.format(self.text_of(a, b))}`): it tests "
                                        "the bits, so −0.0 is true; compare explicitly")

    def untyped(self, line, name, v, what):
        if v == "f32ret":
            self.out.add(line, "f32ret-untyped", f"{what}'s f32 bits bound untyped: bind them with `var {name}: f32`")
        elif v in ("flit",) + F32V + F64V:
            self.out.add(line, "untyped-float", f"a float ({what}) bound untyped: declare `{name}` `: f32` or `: f64` "
                                                "(given an expression's, a builtin's or a literal's value, an untyped "
                                                "variable is an integer to the compiler)")

    def locals_of(self, f, env):
        """{name: type} of a fn's locals: `var x: T` declared, `var u = <init>;` as local_type gives it (a typed copy,
        a struct literal, an integer, or not known); a name declared with two types is not known."""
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
        env.copies, env.declared = copies, set(declared)
        env.untyped_locals = {name for name, _, _ in copies} - env.declared
        for name, a, b in copies:
            ty = self.local_type(a, b, env)
            if name in local and local[name] != ty:
                local[name] = None
            else:
                local[name] = ty
        env.groups = {}                 # the locals typed: each group's type is kept from here (primary)
        return local

    def run(self):
        toks = self.toks
        ranges = sorted((f.body, f.end, f) for f in self.fns)
        envs = []
        for a, b, f in ranges:
            env = Env(self.ctx, self.globals, f.params)
            self.locals_of(f, env)
            envs.append((a, b, f, env))
        if self.shared:
            self.bit_words(envs)
        top = Env(self.ctx, self.globals)
        top.groups = {}                             # the globals' initializers: no locals to type first
        scope = [(None, top)] * len(toks)          # each token's fn and its env (fns do not nest: no closures)
        for a, b, f, env in envs:
            for k in range(a + 1, b):
                scope[k] = (f, env)
        inside = self.closures()
        for k, t in enumerate(toks):
            if k in inside:                             # refused whole: its captures are untyped
                continue
            f, env = scope[k]
            stop = f.end if f else len(toks)
            if t.kind == "id" and t.text == "const" and k + 3 < len(toks) and toks[k + 2].text == ":" \
                    and toks[k + 3].text == "f32":
                self.out.add(t.line, "const-f32", "an f32 const: a float constant is a typed global in "
                                                  "src/constants.cyr (gen.py's), which has each tier's")
            if t.kind == "id" and t.text == "var" and k + 2 < len(toks) and toks[k + 1].kind == "id":
                self.var_decl(k, env, stop, f is None)
            elif t.kind == "id" and t.text == "return" and f is not None:
                self.ret(k, f, env, stop)
            elif t.kind == "id" and t.text in ("if", "while", "for") and k + 1 < len(toks) and toks[k + 1].text == "(":
                self.condition(k, env)
            elif t.kind == "id" and k + 1 < len(toks) and toks[k + 1].text == "(" and t.text not in KEYWORDS \
                    and not (k > 0 and toks[k - 1].text in ("fn", ".")):
                self.call(k, env)
            elif t.kind == "op":
                self.operator(k, env, stop)

    def condition(self, k, env):
        """The condition of the `if`, `while` or `for` at toks[k], tested for truth."""
        toks = self.toks
        t = toks[k]
        close = self.pairs[k + 1]
        a, b = k + 2, close
        if t.text == "for":                                 # `for (init; cond; step)`: its condition
            semis = [j for j in range(k + 2, close) if toks[j].text == ";"]
            if len(semis) != 2:
                return
            a, b = semis[0] + 1, semis[1]
        self.truth(t.line, a, b, env, t.text + " ({})" if t.text != "for" else "for (…; {}; …)")

    def closures(self):
        """Refuses each closure literal (a `|` or `||` where an operand starts: `|x| x * k`, `|| 42`, `|a, b| { … }`)
        and returns the indices of its tokens, which no other rule reads: a captured float is untyped in its body, so
        a captured f32 left of `*` multiplies the bit patterns as integers, silently (P0-11.01)."""
        toks = self.toks
        inside = set()
        k = 0
        while k < len(toks):
            t = toks[k]
            if t.kind != "op" or t.text not in ("|", "||") or (k > 0 and self.ends_operand(k - 1)):
                k += 1
                continue
            j = k + 1
            if t.text == "|":                               # past the parameters' closing `|`
                while j < len(toks) and toks[j].text != "|":
                    j += 1
                j += 1
            end = self.pairs[j] if j < len(toks) and toks[j].text == "{" else self.statement_end(j, len(toks)) - 1
            self.out.add(t.line, "closure", f"a closure literal (`{self.text_of(k, min(end + 1, k + 6))}`): a captured "
                                            "float is untyped in its body, so a captured f32 left of `*` multiplies "
                                            "the bit patterns, silently (P0-11.01); no closures in src/ or a tier "
                                            "file: write a named fn")
            inside.update(range(k, end + 1))
            k = end + 1
        return inside

    def var_decl(self, k, env, stop, top=False):
        """A `var` at toks[k]: a typed one's value into its slot; an untyped one given a float, refused (untyped-float:
        the compiler makes it an integer that holds the float's word, P0F-09.12, .14, .16), but for a hand-written
        shared file's local, which may hold a float's bits (`var c = f32_from(y);`, SHARED_ACCEPTED). A typed copy keeps
        its type (copy_type), but a global's copy of a float const, a literal's or a chain's, is refused (the compiler
        types it f64 since 6.7.23, P0F-09.19-.20; before, an integer holding its word). top: a module-level global,
        which is no bit idiom in a shared file either (`var _bhv_k = 1.0 / 3.0;`)."""
        toks = self.toks
        name, line = toks[k + 1].text, toks[k + 1].line
        if toks[k + 2].text == ":":
            ty, j = parse_type(toks, k + 3, stop)
            if j < stop and toks[j].text == "=":
                e = self.statement_end(j + 1, stop)
                v, what = self.value(j + 1, e, env)
                self.slot(line, "variable", ty, v, what, env, (j + 1, e))
                self.struct_literal(line, j + 1, e, env)
        elif toks[k + 2].text == "=":
            a, b = k + 3, self.statement_end(k + 3, stop)
            copy = self.copy_type(a, b, env)
            if top and b - a == 1 and env.float_const(toks[a].text):    # a global's copy of a float const is
                copy = None                                             # refused: it declares its type
            if copy is None and (top or not self.shared):       # a typed copy keeps its type; else an integer (a
                v, what = self.expr(a, b, env)                  # shared file's local bits, bound so, excepted)
                self.untyped(line, name, v, what)
            self.struct_literal(line, a, b, env)

    def ret(self, k, f, env, stop):
        line = self.toks[k].line
        e = self.statement_end(k + 1, stop)
        v, what = self.value(k + 1, e, env)
        if f.ret == "f32":
            if v in ("flit", "ilit") and self.shared and self.bit_idiom(k + 1, e, env):
                pass                                        # a hex bit pattern returned as f32 bits: a shared idiom
            elif v in ("flit", "ilit"):
                self.out.add(line, "lit-return", f"a literal ({what}) returned by an `# f32` fn comes back as its "
                                                 "binary64 or integer bits: return f32_from(<decimal>) or a typed f32")
            elif self.float_chain(k + 1, e):
                self.out.add(line, "lit-return", f"a chain of float literals ({what}) returned by an `# f32` fn comes "
                                                 "back as its binary64's bits, whose low 32 its caller's f32 reads "
                                                 "(P0F-08.13): bind it to a typed f32, its literals as "
                                                 "f32_from(<decimal>)")
            else:
                self.slot(line, "return", "f32", v, what, env, (k + 1, e))
        elif f.ret == "f64":
            self.slot(line, "return", "f64", v, what, env, (k + 1, e))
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
        if name == "store32" and self.shared:            # a tier module's store32 is refused outright (LINE_RULES)
            if len(args) == 2:
                self.store_word(line, name, args[1], env)
            return
        if name in BITS_BUILTINS and args:
            if name.startswith("store") and len(args) == 2:
                self.store_word(line, name, args[1], env)
            if self.shared:                                 # a shared file's own way to a float's bits
                return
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
            v, what = self.value(a, b, env)
            self.slot(line, "parameter", ty, v, what, env, (a, b))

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
                                ("bitop", f"a bit operation (`~{what}`) on a float: {self.bits_hint()}"))
                    self.out.add(line, key, msg)
            return
        if not binary:
            return
        if op == "=":
            lv, lwhat, s = self.left(k, env)                # `*p = …`: left() gives p's element
            if s is not None and not (s > 0 and toks[s - 1].text in ("var", ":")):
                e = self.statement_end(k + 1, stop)
                v, what = self.value(k + 1, e, env)
                self.slot(line, "variable, field or element", lv, v, what, env, (k + 1, e))
                self.untyped_store(line, s, k, env, v, what)
                self.int_store(line, s, k, env, lv, v, what)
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
        if op in ARITH and op.endswith("="):                # `*p += x` through an untyped p
            self.untyped_store(line, s, k, env, rv, rwhat)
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
                self.out.add(line, "bitop", f"a bit operation or % (`{op}`) on a float: {self.bits_hint()}, and `%` "
                                            "is _bhv64_rem_euclid's")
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
            self.out.add(line, "lit-f32", f"a bare literal ({rwhat}) right of an f32 `{op}`: write "
                                          "f32_from(<decimal>), which the transform rewrites (an integer literal's "
                                          "bits are read as an f32, P0F-01.03)")
        elif lv in F64V and rv == "ilit":
            self.out.add(line, "int-f64", f"an integer literal ({rwhat}) right of an f64 `{op}`: it is read as bits, "
                                          "not converted; write it as a decimal")
        elif (lv in F32V and rv in F64V) or (lv in F64V and rv in F32V):
            self.out.add(line, "mix", f"an f32 and an f64 in one `{op}` ({lwhat}, {rwhat}): cross with _bhv_widen or "
                                      "_bhv_narrow first")
        elif (lv in F32V + F64V and (rv == "int" or is_ptr(rv))) or ((lv == "int" or is_ptr(lv)) and rv in F32V + F64V):
            iwhat, fwhat = (rwhat, lwhat) if rv == "int" or is_ptr(rv) else (lwhat, rwhat)
            if is_ptr(lv) or is_ptr(rv):
                # A pointer is an integer word: `x < q` compares x with q's low 32 bits read as a binary32
                # (P0F-01.22), as an integer does.
                ptr = self.text_of(k + 1, e) if is_ptr(rv) else self.text_of(s, k)
                self.out.add(line, "int-mix", f"a pointer ({ptr}) and a float ({fwhat}) in one `{op}`: the operator "
                                              "reads the pointer's bits (P0F-01.22): "
                                              f"dereference it (`*{ptr}`) or index it")
            elif env.untyped_param(iwhat):
                self.out.add(line, "untyped-param", f"{iwhat}, an untyped parameter, beside a float ({fwhat}) in "
                                                    f"`{op}`: the compiler takes an untyped parameter as an integer, "
                                                    "so the operator reads its bits; declare its type "
                                                    f"(`{iwhat}: i64`, then convert)")
            else:
                self.out.add(line, "int-mix", f"an integer ({iwhat}) and a float ({fwhat}) in one `{op}`: the operator "
                                              "reads the integer's bits (P0F-01.06); convert it "
                                              "with _bhv_of_int or f64_from into a typed local first")


def is_ptr(v):
    """v is a typed pointer's type (`*f32`, `*int`, `*S:<Name>`): an integer word to the compiler."""
    return v is not None and v.startswith("*")


LINT_WIDTH = 120     # cyrius lint's limit, in characters (measured at 6.7.24: 121 characters warn, whatever the bytes)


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
    for n, line in enumerate(transform(text, ctx.consts, ctx.keep, tiers, ctx.siblings).split("\n"), 1):
        if len(line) > LINT_WIDTH:
            out.add(n, "width", f"its twin's line is {len(line)} columns, past cyrius lint's {LINT_WIDTH} (each "
                                "rename adds 2): wrap this line")
    return out.sorted()


def shared_violations(text, ctx, rel=None):
    """[(line, key, message)] of the type-aware check of one hand-written shared file (Typer, shared), rel its path
    (None for a text in no file): it is never transformed, so no line rule, rename or width applies, and three forms
    are the math helpers' own there (SHARED_ACCEPTED)."""
    out = Problems()
    fns, structs, globals_, _, toks, _, pairs = scan(text)
    Typer(ctx, fns, structs, globals_, toks, pairs, out, shared=True, rel=rel).run()
    for n, (segs, _) in enumerate(lex(text), 1):
        for m in MATCH_OR.finditer(masked(segs)[0]):
            out.add(n, "match-or", next(msg for key, _, msg in LINE_RULES if key == "match-or").format(m=m.group(0)))
    return out.sorted()


def hand_written_shared(root):
    """The shared files written by hand, repo-relative: every shared file but those a script generates
    (GENERATED_SHARED, every src/*_data.cyr)."""
    return [p for p in shared_paths(root) if p not in GENERATED_SHARED and not p.endswith("_data.cyr")]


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
        deferred = name in TWINS_DEFERRED
        if not deferred:
            files[f"src/f64/{name}.cyr"] = HEADER.format(name=name) \
                + transform(text, ctx.consts, ctx.keep, None, ctx.siblings)
        for ext in TEST_EXTS:
            trel = f"tests/{name}{ext}"
            if not os.path.isfile(os.path.join(root, trel)):
                continue
            ttext = read_text(root, trel)
            bad += [f"{trel}:{n}: {msg}" for n, _, msg in violations(ttext, ctx, False, set(tiers))]
            if not deferred:
                files[f"tests/f64/{name}{ext}"] = (TEST_HEADER.format(name=name, ext=ext, what=WHAT[ext])
                                                   + transform(ttext, ctx.consts, ctx.keep, set(tiers), ctx.siblings))
    for tier_file, twin, src, dst, dheader, dtail, leave in PARITY_SETS:
        if not os.path.isfile(os.path.join(root, tier_file)):
            continue
        ttext = read_text(root, tier_file)
        found = violations(ttext, ctx, False, set(tiers))
        bad += [f"{tier_file}:{n}: {msg}" for n, _, msg in found]
        wide = {n for n, key, _ in found if key == "width"}
        twin_text = TEST_TWIN.sub(lambda m: TEST_TWINS[m.group(1)],
                                  transform(ttext, ctx.consts, ctx.keep, set(tiers), ctx.siblings))
        for n, line in enumerate(twin_text.split("\n"), 1):  # the TEST_TWINS renames widen a line too
            if len(line) > LINT_WIDTH and n not in wide:
                bad.append(f"{tier_file}:{n}: its twin's line is {len(line)} columns, past cyrius lint's "
                           f"{LINT_WIDTH}: wrap this line")
        name = os.path.basename(tier_file)
        files[twin] = PARITY_TIER_HEADER.format(name=name) + twin_text
        files[dst] = parity_driver(root, tiers, src, tier_file, twin, dheader, dtail, leave)
    for path, text in sorted(files.items()):
        for n, line in enumerate(text.split("\n")[:2], 1):  # the header: violations() checks the rest
            if len(line) > LINT_WIDTH:
                bad.append(f"{path}:{n}: the generated header is {len(line)} columns, past cyrius lint's "
                           f"{LINT_WIDTH}: the module's name is too long for it")
    for rel in hand_written_shared(root):
        bad += [f"{rel}:{n}: {msg} (a shared file's check)"
                for n, _, msg in shared_violations(read_text(root, rel), ctx, rel)]
    return files, bad


def bundles(root, text=None):
    """{section: [src paths]} of every `[lib]` and `[lib.<name>]` modules list in cyrius.cyml (or in text), in file
    order (gen.py's reader: comments dropped, a list ends at the next section)."""
    out, section, body = {}, None, []

    def close():
        if section is not None:
            m = re.match(r"modules\s*=\s*\[(.*)\]\s*$", " ".join(body), re.S)
            out[section] = re.findall(r'"(src/[^"]+\.cyr)"', m.group(1)) if m else []

    for ln in (read_text(root, "cyrius.cyml") if text is None else text).splitlines():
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


# The f64 tier's bundles (M12; ADR 012 Decision 8), generated into cyrius.cyml after this line, which write mode keeps
# and --check requires current. Above it every bundle is written by hand: the f32 tier's.
BUNDLE_MARK = "# ── GENERATED by scripts/gen_f64.py from the bundles above this line (M12). Do not edit. ──"


def hand_bundles(root):
    """bundles() of cyrius.cyml above BUNDLE_MARK: the hand-written ones, the f32 tier's."""
    return bundles(root, read_text(root, "cyrius.cyml").partition("\n" + BUNDLE_MARK)[0])


def f64_sections(root):
    """The text after BUNDLE_MARK: [lib.f64], [lib.dual] and, for each other hand-written bundle, [lib.<name>64], each
    tier module in its list replaced by its twin in src/f64/ and the shared files kept, in the bundles' order."""
    tiers = set(tier_modules(root))
    hand = hand_bundles(root)

    def twin(p):
        stem = os.path.basename(p)[:-4]
        return f"src/f64/{stem}.cyr" if p == f"src/{stem}.cyr" and stem in tiers else p

    def section(name, what, paths):
        return what + f"[{name}]\nmodules = [\n" + "".join(f'    "{p}",\n' for p in paths) + "]\n"

    lib = hand.get("lib", [])
    out = [section("lib.f64", "# [lib.f64] (3.1.0): [lib]'s list with each f32-tier module replaced by its twin in src/f64/,\n"
                   "# the shared files as they are: dist/bhava-f64.cyr.\n", [twin(p) for p in lib]),
           section("lib.dual", "# [lib.dual]: both tiers in one program, [lib]'s list and then its f64 twins in the same\n"
                   "# order, the shared files once: dist/bhava-dual.cyr.\n",
                   lib + [twin(p) for p in lib if twin(p) != p])]
    for name, paths in hand.items():
        if name == "lib":
            continue
        short = name[4:]
        out.append(section(f"{name}64", f"# [{name}64]: [{name}]'s f64 twin, with dist/bhava-f64.cyr: "
                           f"dist/bhava-{short}64.cyr.\n", [twin(p) for p in paths]))
    return "\n" + "\n".join(out)


def manifest_with_sections(root):
    """cyrius.cyml's text with its generated block as f64_sections gives it (appended when it has none)."""
    head = read_text(root, "cyrius.cyml").partition("\n" + BUNDLE_MARK)[0].rstrip("\n") + "\n"
    return head + "\n" + BUNDLE_MARK + "\n" + f64_sections(root)


def unbundled(root):
    """The tier modules and src/*_shared.cyr / *_data.cyr files no bundle of cyrius.cyml lists: no build compiles
    them, so neither does --build."""
    listed = {p for paths in bundles(root).values() for p in paths}
    want = [f"src/{m}.cyr" for m in tier_modules(root)]
    want += [p for p in shared_paths(root) if p.endswith(("_shared.cyr", "_data.cyr"))]
    return [p for p in sorted(want) if p not in listed]


def full_mismatch(root):
    """[lib.full] (D5, M10) must list [lib]'s files and then every other [lib.*] bundle's, in cyrius.cyml's order, each
    once: [] when it does or when there is none, else the problem."""
    b = hand_bundles(root)
    if "lib.full" not in b:
        return []
    want = []
    for name, paths in b.items():
        if name != "lib.full":
            want += [p for p in paths if p not in want]
    if b["lib.full"] == want:
        return []
    return ["cyrius.cyml: [lib.full] is not [lib]'s files and then each other bundle's, in order, each once"]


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
    bad += full_mismatch(root)
    tiers = tier_modules(root)
    if required is None:
        required = frozenset(tiers) - set(TWINS_DEFERRED)
        bad += [f"TWINS_DEFERRED names {m}, which is no tier module" for m in sorted(set(TWINS_DEFERRED) - set(tiers))]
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
    summary = (f"{len(tiers)} tier modules, {len(shared_paths(root))} shared files ({len(hand_written_shared(root))} "
               f"hand-written, their type-aware check held); {current} twins current, "
               f"{waiting} not generated (TWINS_REQUIRED: {len(required)} modules; deferred: "
               f"{', '.join(sorted(TWINS_DEFERRED)) or 'none'})")
    return bad, summary


def sections_problems(root):
    """--check's hold on cyrius.cyml's generated f64 bundle sections: [] when they are what write mode writes."""
    if read_text(root, "cyrius.cyml") == manifest_with_sections(root):
        return []
    return [f"cyrius.cyml: the f64 bundle sections after its GENERATED line are stale or missing (regenerate: "
            f"{REGENERATE})"]


def check(root):
    bad, summary = check_problems(root)
    bad += sections_problems(root)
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
    manifest = manifest_with_sections(root)
    if read_text(root, "cyrius.cyml") != manifest:
        write_bytes(os.path.join(root, "cyrius.cyml"), manifest)
        changed += 1
        say("gen_f64: wrote cyrius.cyml's f64 bundle sections")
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
    write_bytes(os.path.join(root, dst), head + transform(text, ctx.consts, ctx.keep, None, ctx.siblings))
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

# The binary32 slots at p, as a typed pointer, with no f64 twin: kept by the transform, so refused in a tier module.
#must_use
fn _bhv_sample_slots(p): *f32 {
    return p;
}

struct BhvSamplePair {
    a: f32;
    b: f32;
}
"""

# A narrowing with internals of its own, as src/crf32.cyr had up to 3.1.3: a tier module may call neither.
SAMPLE_CRF32 = """\
fn _bhv_sample_side(d: f64): i64 {
    return load64(&d) >> 63;
}

fn _bhv_sample_mid(y: f64): i64 {
    return (load64(&y) & 0x1FFFFFFF) == 0x10000000;
}
"""

SAMPLE_FILES = [("src/sample_shared.cyr", SAMPLE_SHARED), ("src/sample_crf32.cyr", SAMPLE_CRF32)]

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

# The decay factor 1 − 2^(−elapsed / half-life), as bits (f32): the power in f64, narrowed once (_bhv_narrow), and
# the subtraction in f32, as `apply_decay` computes it (rust-old/src/mood/types.rs:338).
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
    println("bhv_sample: f32 # 0x7F 1e5 f32_from(x) ganita_ shar_ BHV_BELIEF_REINFORCE_DELTA");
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

# The decay factor 1 − 2^(−elapsed / half-life), as bits (f64): the power in f64, narrowed once (_bhv64_narrow), and
# the subtraction in f64, as `apply_decay` computes it (rust-old/src/mood/types.rs:338).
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
    println("bhv_sample: f32 # 0x7F 1e5 f32_from(x) ganita_ shar_ BHV_BELIEF_REINFORCE_DELTA");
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
    ("a direct call into ganita", "fn bhv_t(x: f64): f64 {\n    var y: f64 = ganita_exp_cr(x);\n    return y;\n}",
     [(2, "ganita")]),
    ("ganita's binary32 half", "fn bhv_t(x: f32): i64 {  # f32\n    var y: f32 = ganita_f32_exp_cr(x);\n"
                               "    return y;\n}", [(2, "ganita")]),
    ("a ganita internal", "fn bhv_t(): i64 {\n    return _ganita_cr_exp_l1;\n}", [(2, "ganita")]),
    ("a stdlib f32 function", "fn bhv_t(x: f32): i64 {  # f32\n    var y: f32 = f32_round_ties_away(x);\n"
                              "    return y;\n}", [(2, "f32-builtin")]),
    ("a crf32.cyr internal", "fn bhv_t(d: f64): i64 {\n    return _bhv_sample_side(d);\n}",
     [(2, "crf32-internal")]),
    ("f32_to", "fn bhv_t(x: f32): f64 {\n    var d: f64 = f32_to(x);\n    return d;\n}", [(2, "f32-builtin")]),
    ("an f32 vector", "fn bhv_t(): i64 {\n    var v: f32v4;\n    return 0;\n}", [(2, "f32-builtin")]),
    ("load32 and a mask", "fn bhv_t(x: f32): i64 {\n    var b = load32(&x);\n    return b & 0x7FFFFFFF;\n}",
     [(2, "load32"), (3, "hex")]),
    # store32 in a tier module is refused outright, once: the store32 rule on an f64's low 32 bits is the shared files'.
    ("store32 of an f64", "fn bhv_t(p: *f32, d: f64): i64 {\n    store32(p, d);\n    return 0;\n}", [(2, "load32")]),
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
    ("a crf32.cyr internal that takes bits", "fn bhv_t(y: f64): i64 {\n    return _bhv_sample_mid(y);\n}",
     [(2, "crf32-internal")]),
    ("a name no sibling has", "fn bhv_t(x: f32): i64 {  # f32\n    var r: f32 = shar_muscle_x(x);\n    return r;\n}",
     [(2, "sibling")]),
    ("a sibling's f64-tier name", "fn bhv_t(x: f64): f64 {\n    var r: f64 = _jnt64_clamp(x, 0.0, 1.0);\n"
                                  "    return r;\n}", [(2, "sibling")]),
    ("a sibling's f32 field beside an f64", "fn bhv_t(p: *JntInstinct, d: f64): i64 {\n    return p.priority < d;\n}",
     [(2, "mix")]),
    ("a match arm of two patterns", "fn bhv_t(k): i64 {\n    match k {\n        BHV_A | BHV_B => { return 1; }\n"
                                    "        _ => { return 0; }\n    }\n    return 0;\n}", [(3, "match-or")]),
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
    ("a twin a shared file defines", "fn _bhv_rem_euclid(x: f32, y: f32): i64 {  # f32\n    return x;\n}\n",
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
     [(2, "lit-left"), (2, "narrow")]),
    ("0 - x on an f64", "fn bhv_t(d: f64): f64 {\n    var y: f64 = 0 - d;\n    return y;\n}", [(2, "lit-left")]),
    ("an f32 returned as an f64", "fn bhv_t(x: f32): f64 {\n    return x;\n}", [(2, "widen")]),
    ("an f32 returned unmarked", "fn bhv_t(x: f32): i64 {\n    return x;\n}", [(2, "unmarked")]),
    ("an f64 returned undeclared", "fn bhv_t(d: f64) {\n    return d;\n}", [(2, "undeclared-f64")]),
    ("a literal returned as f32 bits", "fn bhv_t(): i64 {  # f32\n    return 0.5;\n}", [(2, "lit-return")]),
    ("an f64 returned as f32 bits", "fn bhv_t(d: f64): i64 {  # f32\n    return d;\n}", [(2, "narrow")]),
    ("a % on floats", "fn bhv_t(x: f32, y: f32): i64 {  # f32\n    var r: f32 = x % y;\n    return r;\n}",
     [(2, "bitop"), (2, "int-slot")]),
    ("a bit and on a float", "fn bhv_t(d: f64): i64 {\n    var b = d & 1;\n    return b;\n}", [(2, "bitop")]),
    ("a float's bits through load64", "fn bhv_t(d: f64): i64 {\n    return load64(&d);\n}", [(2, "bitop")]),
    ("a float tested by if", "fn bhv_t(x: f32): i64 {\n    if (x) { return 1; }\n    return 0;\n}", [(2, "truth")]),
    ("a float tested by !", "fn bhv_t(x: f32): i64 {\n    var b = !x;\n    return b;\n}", [(2, "truth")]),
    ("a float tested by &&", "fn bhv_t(x: f32, n): i64 {\n    if (n > 0 && x) { return 1; }\n    return 0;\n}",
     [(2, "truth")]),
    # A whole operand tested for truth, a chain included (measured at 6.7.24: each tests the bits, −0.0 true).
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
    ("a kept name that returns *f32", "fn bhv_t(p): i64 {  # f32\n    var y: f32 = *_bhv_sample_slots(p);\n"
                                      "    return y;\n}", [(2, "banned")]),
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
    # Closures (P0-11.01): refused whole, their bodies unread.
    ("a closure literal", "fn bhv_t(x: f32): i64 {  # f32\n    var k: f32 = f32_from(3.0);\n    var cl = |y| k * y;\n"
                          "    var r: f32 = callptr(cl, x);\n    return r;\n}", [(3, "closure")]),
    ("a block closure", "fn bhv_t(n: i64): i64 {\n    var f = |a, b| {\n        var s: f64 = a;\n        return s;\n"
                        "    };\n    return callptr(f, n, 1);\n}", [(2, "closure")]),
    ("a thunk", "fn bhv_t(): i64 {\n    var t = || 42;\n    return callptr(t);\n}", [(2, "closure")]),
    ("a closure passed", "fn bhv_t(x: f32): i64 {\n    return bhv_t_apply(|y| y * 2, x);\n}", [(2, "closure")]),
    # An integer into a float slot keeps its bits (P0F-07, P0F-08): each slot, then each value the compiler does not
    # judge.
    ("an i64 into an f64 variable", "fn bhv_t(n: i64): f64 {\n    var e: f64 = n;\n    return e;\n}",
     [(2, "int-slot")]),
    ("an i64 assigned to an f32", "fn bhv_t(n: i64): i64 {  # f32\n    var f: f32 = f32_from(0.5);\n    f = n;\n"
                                  "    return f;\n}", [(3, "int-slot")]),
    ("an integer local for an f32 parameter", "fn bhv_t(x: f32): i64 {  # f32\n    var n = 7;\n"
                                              "    var r: f32 = _bhv_clamp(x, n, f32_from(1.0));\n    return r;\n}",
     [(3, "int-slot")]),
    ("an i64 into an f32 field", "struct BhvT { s: f32; }\nfn bhv_t(p: *BhvT, n: i64) {\n    p.s = n;\n"
                                 "    return 0;\n}",
     [(3, "int-slot")]),
    ("an i64 into a positional struct literal", "struct BhvT { k; s: f32; }\nfn bhv_t(n: i64): i64 {\n"
                                                "    var p = BhvT { 0, n };\n    return p.k;\n}", [(3, "int-slot")]),
    ("an i64 into a named struct literal", "struct BhvT { k; w: f64; }\nfn bhv_t(n: i64): i64 {\n"
                                           "    var p: BhvT = BhvT { k: 0, w: n };\n    return p.k;\n}",
     [(3, "int-slot")]),
    ("an i64 into a nested struct's leaf", "struct BhvT2 { a: f32; b: f32; }\nstruct BhvT { k; t: BhvT2; }\n"
                                           "fn bhv_t(n: i64): i64 {\n    var p = BhvT { 0, 0.5, n };\n"
                                           "    return p.k;\n}", [(4, "int-slot")]),
    ("an i64 into an f64 element", "fn bhv_t(v: *f64, n: i64) {\n    v[0] = n;\n    return 0;\n}", [(2, "int-slot")]),
    ("7 stored through a *f64", "fn bhv_t(v: *f64) {\n    *v = 7;\n    return 0;\n}", [(2, "int-slot")]),
    ("an i64 stored through a *f32", "fn bhv_t(v: *f32, n: i64) {\n    *v = n;\n    return 0;\n}", [(2, "int-slot")]),
    ("an i64 returned as an f64", "fn bhv_t(n: i64): f64 {\n    return n;\n}", [(2, "int-slot")]),
    ("7 returned as an f64", "fn bhv_t(): f64 {\n    return 7;\n}", [(2, "int-slot")]),
    ("an i64 returned as f32 bits", "fn bhv_t(n: i64): i64 {  # f32\n    return n;\n}", [(2, "int-slot")]),
    ("(7) into an f32", "fn bhv_t(): i64 {  # f32\n    var f: f32 = (7);\n    return f;\n}", [(2, "int-slot")]),
    ("3 + 4 into an f32", "fn bhv_t(): i64 {  # f32\n    var f: f32 = 3 + 4;\n    return f;\n}", [(2, "int-slot")]),
    ("a negated integer const into an f32", "fn bhv_t(): i64 {  # f32\n    var f: f32 = -BHV_CMP_UNORDERED;\n"
                                            "    return f;\n}", [(2, "int-slot")]),
    ("a negated enum member into an f64", "fn bhv_t(): f64 {\n    var e: f64 = -BHV_SAMPLE_KIND_ALERT;\n"
                                          "    return e;\n}",
     [(2, "int-slot")]),
    ("2^52 into an f64", "fn bhv_t(): f64 {\n    var e: f64 = 4503599627370496;\n    return e;\n}", [(2, "int-slot")]),
    ("0 into an f32", "fn bhv_t(): i64 {  # f32\n    var f: f32 = 0;\n    return f;\n}", [(2, "int-slot")]),
    ("an integer for a builtin's f64 parameter", "fn bhv_t(): f64 {\n    var e: f64 = f64_sqrt(4);\n    return e;\n}",
     [(2, "int-slot")]),
    ("a global integer into an f32", "var bhv_t_n = 7;\nfn bhv_t(): i64 {  # f32\n    var f: f32 = bhv_t_n;\n"
                                     "    return f;\n}", [(3, "int-slot")]),
    ("an integer chain into an f64", "fn bhv_t(n: i64): f64 {\n    var e: f64 = n & 1;\n    return e;\n}",
     [(2, "int-slot")]),
    ("an integer chain returned as an f64", "fn bhv_t(n: i64): f64 {\n    return n * 2;\n}", [(2, "int-slot")]),
    ("an integer chain for an f64 parameter", "fn bhv_t(n: i64): f64 {\n    var e: f64 = _bhv64_cr_exp(n + 1);\n"
                                              "    return e;\n}", [(2, "int-slot")]),
    ("an integer chain into an f32 field", "struct BhvT { s: f32; }\nfn bhv_t(p: *BhvT, n: i64) {\n"
                                           "    p.s = n - 1;\n    return 0;\n}", [(3, "int-slot")]),
    ("a struct literal local's f32 into an f64", "struct BhvT { s: f32; }\nfn bhv_t(): f64 {\n"
                                                 "    var p = BhvT { f32_from(0.5) };\n    var e: f64 = p.s;\n"
                                                 "    return e;\n}", [(4, "widen")]),
    ("an untyped field into an f64", "struct BhvT { k; }\nfn bhv_t(p: *BhvT): f64 {\n    var e: f64 = p.k;\n"
                                     "    return e;\n}", [(3, "int-slot")]),
    ("a call's integer bound untyped, into an f32", "fn bhv_t(x: f32): i64 {  # f32\n    var n = _bhv_to_u32(x);\n"
                                                    "    var f: f32 = n;\n    return f;\n}", [(3, "int-slot")]),
    # A known fn's integer result, an integer element, a load and a 0/1 in a slot: integers too (P0-12.07-.09,
    # P0F-07.73-.75).
    ("a known fn's integer into an f32", "fn bhv_t(x: f32): i64 {  # f32\n    var k: f32 = _bhv_to_u32(x);\n"
                                         "    return k;\n}", [(2, "int-slot")]),
    ("a known fn's integer returned as an f64", "fn bhv_t_cnt(): i64 {\n    return 7;\n}\nfn bhv_t(): f64 {\n"
                                                "    return bhv_t_cnt();\n}", [(5, "int-slot")]),
    ("a known fn's integer in a chain", "fn bhv_t_cnt(): i64 {\n    return 7;\n}\nfn bhv_t(p: *f64) {\n"
                                        "    *p = bhv_t_cnt() + 1;\n    return 0;\n}", [(5, "int-slot")]),
    ("a known fn's integer for a builtin's f64 parameter",
     "fn bhv_t_cnt(): i64 {\n    return 7;\n}\nfn bhv_t(): f64 {\n    var e: f64 = f64_sqrt(bhv_t_cnt());\n"
     "    return e;\n}", [(5, "int-slot")]),
    ("a *i64 element into an f64", "fn bhv_t(v: *i64): f64 {\n    var e: f64 = v[0];\n    return e;\n}",
     [(2, "int-slot")]),
    ("a *i64 deref into an f64", "fn bhv_t(v: *i64): f64 {\n    var e: f64 = *v;\n    return e;\n}", [(2, "int-slot")]),
    ("an i64 array's element into an f32 field", "struct BhvT { s: f32; }\nfn bhv_t(p: *BhvT) {\n    var a: i64[2];\n"
                                                 "    a[0] = 7;\n    p.s = a[0];\n    return 0;\n}", [(5, "int-slot")]),
    ("a load into an f64", "fn bhv_t(q): f64 {\n    var e: f64 = load64(q);\n    return e;\n}", [(2, "int-slot")]),
    ("a comparison into an f64", "fn bhv_t(n: i64): f64 {\n    var e: f64 = n > 0;\n    return e;\n}",
     [(2, "int-slot")]),
    ("a logical and returned as f32 bits", "fn bhv_t(n: i64, m: i64): i64 {  # f32\n    return n && m;\n}",
     [(2, "int-slot")]),
    ("a logical not for an f32 parameter", "fn bhv_t(x: f32, n: i64): i64 {  # f32\n"
                                           "    var r: f32 = _bhv_max(x, !n);\n    return r;\n}", [(2, "int-slot")]),
    # Struct literals in parentheses, and with a nested struct given whole (both compile, measured at 6.7.24).
    ("a struct literal in parentheses", "struct BhvT { k; s: f32; }\nfn bhv_t(n: i64): i64 {\n"
                                        "    var p = (BhvT { 0, n });\n    return p.k;\n}", [(3, "int-slot")]),
    ("a nested struct given whole", "struct BhvT2 { a: f32; b: f32; }\nstruct BhvU { w: f64; u: BhvT2; }\n"
                                    "fn bhv_t(n: i64, t: BhvT2): i64 {\n    var p = BhvU { n, t };\n    return 0;\n}",
     [(4, "int-slot")]),
    # A float stored through a name with no pointer type: an 8-byte store (P0F-10.10).
    ("a float through an untyped parameter", "fn bhv_t(v, x: f32): i64 {\n    *v = x;\n    return 0;\n}",
     [(2, "untyped-ptr")]),
    ("a float through an untyped local", "fn bhv_t(x: f32): i64 {\n    var a: f32[2];\n    var p = &a;\n"
                                         "    *p = x;\n    return 0;\n}", [(4, "untyped-ptr")]),
    ("a float through a pointer's untyped copy", "fn bhv_t(q: *f32, x: f32): i64 {\n    var p = q;\n    *p = x;\n"
                                                 "    return 0;\n}", [(3, "untyped-ptr")]),
    ("a float added through an i64", "fn bhv_t(v: i64, d: f64): i64 {\n    *v += d;\n    return 0;\n}",
     [(2, "untyped-ptr")]),
    ("a literal through an untyped parameter", "fn bhv_t(v): i64 {\n    *v = 0.5;\n    return 0;\n}",
     [(2, "untyped-ptr")]),
    ("an f32 fn's bits through an untyped parameter", "fn bhv_t(v, x: f32): i64 {\n    *v = _bhv_abs(x);\n"
                                                      "    return 0;\n}", [(2, "untyped-ptr")]),
    ("a float through a parenthesized untyped parameter", "fn bhv_t(v, x: f32): i64 {\n    *(v) = x;\n    return 0;\n}",
     [(2, "untyped-ptr")]),
    ("a float through a parenthesized untyped local", "fn bhv_t(x: f32): i64 {\n    var p = alloc(8);\n"
                                                      "    *(p) = x;\n    return p;\n}", [(3, "untyped-ptr")]),
    ("a float through an untyped field", "struct BhvT { p; }\nfn bhv_t(t: *BhvT, x: f32): i64 {\n    *t.p = x;\n"
                                         "    return 0;\n}", [(3, "untyped-ptr")]),
    ("a float through an untyped address plus an offset", "fn bhv_t(v, x: f32): i64 {\n    *(v + 4) = x;\n"
                                                          "    return 0;\n}", [(2, "untyped-ptr")]),
    ("a float through an integer address led by a literal", "fn bhv_t(v, x: f32): i64 {\n    *(8 + v) = x;\n"
                                                            "    return 0;\n}", [(2, "untyped-ptr")]),
    # A comparison's or `!`'s 0 or 1 in parentheses or negated is the same integer (P0F-07.77-.79).
    ("a parenthesized comparison into an f64", "fn bhv_t(n: i64): f64 {\n    var e: f64 = (n > 0);\n    return e;\n}",
     [(2, "int-slot")]),
    ("a parenthesized not returned as an f64", "fn bhv_t(n: i64): f64 {\n    return (!n);\n}", [(2, "int-slot")]),
    ("a negated comparison into an f32", "fn bhv_t(n: i64): i64 {  # f32\n    var f: f32 = -(n > 0);\n"
                                         "    return f;\n}", [(2, "int-slot")]),
    ("a parenthesized integer chain into an f64", "fn bhv_t(n: i64): f64 {\n    var e: f64 = (n & 1);\n"
                                                  "    return e;\n}", [(2, "int-slot")]),
    ("a parenthesized sum returned as f32 bits", "fn bhv_t(): i64 {  # f32\n    return (3 + 4);\n}",
     [(2, "int-slot")]),
    # A chain led by a parenthesized integer chain or 0 or 1 is an integer too, and so is `~n` (P0F-07.81-.85).
    ("a chain led by a parenthesized difference into an f32", "fn bhv_t(n: i64, m: i64): i64 {  # f32\n"
                                                             "    var e: f32 = (n - m) / 2;\n    return e;\n}",
     [(2, "int-slot")]),
    ("a parenthesized sum doubled, returned as an f64", "fn bhv_t(n: i64): f64 {\n    return (n + 1) * 2;\n}",
     [(2, "int-slot")]),
    ("two comparisons summed into an f64", "fn bhv_t(n: i64, m: i64): f64 {\n    var e: f64 = (n > 0) + (m > 0);\n"
                                           "    return e;\n}", [(2, "int-slot")]),
    ("a bit not into an f64", "fn bhv_t(n: i64): f64 {\n    var e: f64 = ~n;\n    return e;\n}", [(2, "int-slot")]),
    ("a logical not in a chain into an f64", "fn bhv_t(n: i64): f64 {\n    var e: f64 = !n + 1;\n    return e;\n}",
     [(2, "int-slot")]),
    ("a parenthesized difference beside an f32", "fn bhv_t(x: f32, n: i64): i64 {  # f32\n"
                                                 "    var r: f32 = x * (n - 1);\n    return r;\n}", [(2, "int-mix")]),
    # A float stored at an offset from an untyped local or an integer (P0F-10.19-.20), and through an integer pointer
    # or into an integer array (P0F-10.17-.18): each writes 8 bytes.
    ("a float at an offset from an allocated untyped local", "fn bhv_t(x: f32): i64 {\n    var p = alloc(16);\n"
                                                             "    *(p + 4) = x;\n    return p;\n}",
     [(3, "untyped-ptr")]),
    ("a float at an offset from a pointer's untyped copy", "fn bhv_t(q: *f32, x: f32): i64 {\n    var p = q;\n"
                                                           "    *(p + 4) = x;\n    return 0;\n}",
     [(3, "untyped-ptr")]),
    ("a float at an unknown offset from an i64", "fn bhv_t(v: i64, x: f32): i64 {\n    *(v + BHV_LIB_OFF) = x;\n"
                                                 "    return 0;\n}", [(2, "untyped-ptr")]),
    ("floats stored through an integer pointer and array", "fn bhv_t(v: *i64, x: f32): i64 {\n    *v = x;\n"
                                                           "    v[1] = x;\n    *v = 0.5;\n    var a: i64[2];\n"
                                                           "    a[0] = x;\n    return 0;\n}",
     [(2, "int-ptr"), (3, "int-ptr"), (4, "int-ptr"), (6, "int-ptr")]),
    ("floats passed to integer stores", "fn bhv_t(p: *f32, x: f32, d: f64): i64 {\n    store64(p, x);\n"
                                        "    store64(p, d);\n    store8(p, _bhv_abs(x));\n    return 0;\n}",
     [(2, "int-ptr"), (3, "int-ptr"), (4, "int-ptr")]),
    ("floats through a byte pointer and array", "fn bhv_t(pu8: *u8, x: f32): i64 {\n    *pu8 = x;\n"
                                                "    var au8: u8[8];\n    au8[0] = x;\n    return 0;\n}",
     [(2, "int-ptr"), (4, "int-ptr")]),
    # A deref of a parenthesized address is its address's element (P0F-07.86, P0F-10.21): every slot rule sees it.
    ("integers through a parenthesized f32 address", "fn bhv_t(q: *f32, n: i64): i64 {\n    *(q + 1) = n;\n"
                                                     "    *(q) = n;\n    *(1 + q) = 7;\n    *((q) + 1) = n;\n"
                                                     "    return 0;\n}",
     [(2, "int-slot"), (3, "int-slot"), (4, "int-slot"), (5, "int-slot")]),
    ("an f32 through a parenthesized f64 address", "fn bhv_t(d: *f64, x: f32): i64 {\n    *(d + 1) = x;\n"
                                                   "    return 0;\n}", [(2, "widen")]),
    ("an f64 through a parenthesized f32 address", "fn bhv_t(q: *f32, d: f64): i64 {\n    *(q - 1) = d;\n"
                                                   "    return 0;\n}", [(2, "narrow")]),
    ("floats through a parenthesized integer address", "fn bhv_t(v: *i64, x: f32): i64 {\n    *(v) = x;\n"
                                                       "    *(v + 1) = x;\n    return 0;\n}",
     [(2, "int-ptr"), (3, "int-ptr")]),
    ("a parenthesized deref compared with a literal", "fn bhv_t(q: *f32): i64 {\n"
                                                      "    if (*(q + 1) < 0.5) { return 1; }\n    return 0;\n}",
     [(2, "deref-operand")]),
    # An untyped word anywhere among the address's operands, in parentheses too, and an untyped global (P0F-10.22-.23).
    ("a float beside a parenthesized or trailing untyped local", "fn bhv_t(x: f32): i64 {\n    var p = alloc(16);\n"
                                                                 "    *((p) + 4) = x;\n    *(4 + p) = x;\n"
                                                                 "    return p;\n}",
     [(3, "untyped-ptr"), (4, "untyped-ptr")]),
    ("a float through an untyped global", "var bhv_t_buf = alloc(16);\nfn bhv_t(x: f32): i64 {\n    *bhv_t_buf = x;\n"
                                          "    *(bhv_t_buf + 4) = x;\n    return 0;\n}",
     [(3, "untyped-ptr"), (4, "untyped-ptr")]),
    ("a float through a typed pointer or'd", "fn bhv_t(q: *f32, x: f32): i64 {\n    *(q | 0) = x;\n    return 0;\n}",
     [(2, "untyped-ptr")]),
    ("a float at an offset from a known fn's integer", "fn bhv_t_base(): i64 {\n    return 0;\n}\n"
                                                       "fn bhv_t(x: f32): i64 {\n    *(bhv_t_base() + 4) = x;\n"
                                                       "    return 0;\n}", [(5, "untyped-ptr")]),
    # A `: *T` fn's result is its typed pointer (P0F-10.29-.30): an integer stored through it keeps its bits
    # (P0F-07.87), the pointer into a float slot keeps the address's (P0F-07.88), and its deref is a float operand.
    ("integers through a `: *f32` fn's result", "fn bhv_t_as(p): *f32 {\n    return p;\n}\n"
                                                "fn bhv_t(p, n: i64): i64 {\n    *(bhv_t_as(p) + 1) = n;\n"
                                                "    *bhv_t_as(p) = n;\n    return 0;\n}",
     [(5, "int-slot"), (6, "int-slot")]),
    ("a pointer into a float slot", "fn bhv_t_as(p): *f32 {\n    return p;\n}\n"
                                    "fn bhv_t(p, q: *f32): f64 {\n    var e: f64 = bhv_t_as(p);\n"
                                    "    var f: f32 = q;\n    return e;\n}", [(5, "int-slot"), (6, "int-slot")]),
    ("a pointer beside a float", "fn bhv_t(x: f32, q: *f32): i64 {\n    if (x < q) { return 1; }\n"
                                 "    if (q > x) { return 1; }\n    return 0;\n}", [(2, "int-mix"), (3, "int-mix")]),
    ("a `: *f32` fn's deref compared", "fn bhv_t_as(p): *f32 {\n    return p;\n}\n"
                                       "fn bhv_t(p, y: f32): i64 {\n    if (*bhv_t_as(p) < y) { return 1; }\n"
                                       "    return 0;\n}", [(5, "deref-operand")]),
    ("a `: *i64` fn's result given a float", "fn bhv_t_iv(p): *i64 {\n    return p;\n}\n"
                                             "fn bhv_t(p, x: f32): i64 {\n    *bhv_t_iv(p) = x;\n"
                                             "    *(bhv_t_iv(p) + 1) = x;\n    return 0;\n}",
     [(5, "int-ptr"), (6, "int-ptr")]),
    # An untyped global given a negative literal, or an integer chain of literals and integer names, is an integer.
    ("a negative global integer beside an f32", "var bhv_t_m = -7;\nfn bhv_t(x: f32): i64 {\n"
                                                "    if (x < bhv_t_m) { return 1; }\n    return 0;\n}",
     [(3, "int-mix")]),
    ("a global integer chain beside an f32", "var bhv_t_c = 3 + 4;\nvar bhv_t_k = BHV_CMP_UNORDERED;\n"
                                             "var bhv_t_j = -(bhv_t_c << 1);\nfn bhv_t(x: f32): i64 {\n"
                                             "    if (x < bhv_t_c) { return 1; }\n    if (x < bhv_t_k) { return 1; }\n"
                                             "    if (x < bhv_t_j) { return 1; }\n    return 0;\n}",
     [(5, "int-mix"), (6, "int-mix"), (7, "int-mix")]),
    # A chain of float literals is an f64, computed in binary64 (P0F-09.14): bound untyped it makes an integer that
    # holds the binary64's word (an f32 slot then reads its low 32 bits, P0F-09.16), beside an f32 in parentheses it
    # is an f64 (P0F-01.23), into an f32 slot it is rounded once (P0F-07.89-.91), and returned as f32 bits it is the
    # binary64's word (P0F-08.13).
    ("untyped globals given a float literal chain", "var bhv_t_h = 0.5 + 0.25;\nvar bhv_t_k = 1.0 / 3.0;\n"
                                                    "fn bhv_t(x: f32): i64 {\n    if (x < bhv_t_k) { return 1; }\n"
                                                    "    return 0;\n}", [(1, "untyped-float"), (2, "untyped-float")]),
    ("an untyped local given a float literal chain", "fn bhv_t(): f64 {\n    var u = 1.0 / 3.0;\n    var e: f64 = u;\n"
                                                     "    return e;\n}", [(2, "untyped-float"), (3, "int-slot")]),
    ("parenthesized float literal chains beside an f32", "fn bhv_t(x: f32): i64 {\n"
                                                         "    if (x < (1.0 / 3.0)) { return 1; }\n"
                                                         "    if (x < (0.5 + 0.25)) { return 1; }\n"
                                                         "    if (x < -(0.5 + 0.25)) { return 1; }\n    return 0;\n}",
     [(2, "mix"), (3, "mix"), (4, "mix")]),
    ("float literal chains into f32 slots", "fn bhv_t_id(y: f32): i64 {  # f32\n    return y;\n}\n"
                                            "fn bhv_t(v: *f32): i64 {  # f32\n    var y: f32 = 0.1 * 0.1;\n"
                                            "    var r: f32 = bhv_t_id(0.1 + 0.6);\n    v[0] = 0.1 * 0.1;\n"
                                            "    var t: f32 = 1.0 / 3.0;\n    return r;\n}",
     [(5, "narrow"), (6, "narrow"), (7, "narrow"), (8, "narrow")]),
    ("a float literal chain returned", "fn bhv_t(): i64 {  # f32\n    return 0.1 * 0.1;\n}\n"
                                       "fn bhv_t_u(): i64 {\n    return 1.0 / 3.0;\n}\n"
                                       "fn bhv_t_w(x: f32): i64 {  # f32\n    return 1.0 - x;\n}",
     [(2, "lit-return"), (5, "undeclared-f64"), (8, "lit-left"), (8, "narrow")]),
    # An untyped global given a typed float global's bare name keeps its type, as a local copy does (P0F-09.17-.18).
    ("untyped global copies of typed float globals beside other floats",
     "var bhv_t_f: f64 = 0.5;\nvar bhv_t_c = bhv_t_f;\nvar bhv_t_x: f32 = 0.5;\nvar bhv_t_d = bhv_t_x;\n"
     "fn bhv_t(x: f32): f64 {\n    if (x < bhv_t_c) { return 0.0; }\n    var y: f32 = bhv_t_c;\n"
     "    var w: f64 = bhv_t_d;\n    return w;\n}", [(6, "mix"), (7, "narrow"), (8, "widen")]),
    # An untyped global given a float global's negation is an integer that holds the float's word (`var GN = -GF;`
    # with GF: f64 -1.0 gives `GN > 2` 1, silently: measured by hand), as a local's `var u = -x;` is (P0F-09.05).
    # Its uses are not typed (a global's negation is no copy, scan): its declaration is the one refusal.
    ("an untyped global given a float global's negation", "var bhv_t_f: f64 = 0.5;\nvar bhv_t_g = -bhv_t_f;\n"
                                                          "fn bhv_t(x: f32): f64 {\n    var e: f64 = bhv_t_g;\n"
                                                          "    if (x < bhv_t_g) { return e; }\n    return e;\n}",
     [(2, "untyped-float")]),
    # An untyped parameter is an integer to the compiler (`x < n` and `n * x` read its bits, P0F-01.20, P0F-05.20).
    ("an untyped parameter beside an f32", "fn bhv_t(x: f32, n): i64 {\n    if (x < n) { return 1; }\n    return 0;\n}",
     [(2, "untyped-param")]),
    ("an untyped parameter left of an f32", "fn bhv_t(x: f32, n): i64 {  # f32\n    var r: f32 = n * x;\n"
                                            "    return r;\n}", [(2, "untyped-param")]),
    ("an untyped parameter into an f64", "fn bhv_t(n): f64 {\n    var e: f64 = n;\n    return e;\n}",
     [(2, "untyped-param")]),
    ("an untyped parameter for an f32 parameter", "fn bhv_t(x: f32, n): i64 {  # f32\n"
                                                  "    var r: f32 = _bhv_max(x, n);\n    return r;\n}",
     [(2, "untyped-param")]),
    ("an untyped parameter returned as f32 bits", "fn bhv_t(n): i64 {  # f32\n    return n;\n}",
     [(2, "untyped-param")]),
    # A comment that pairs the precisions: its twin would read "f64 to f64".
    ("a comment pairing the precisions", "# widens the f32 to f64 here\nfn bhv_t(): i64 {\n    return 0;\n}",
     [(1, "precisions")]),
    ("a comment pairing them the other way", "fn bhv_t(): i64 {\n    return 0;  # an f64 or f32 value\n}",
     [(2, "precisions")]),
    ("a comment pairing them by and", "# the f32 and f64 tiers\nfn bhv_t(): i64 {\n    return 0;\n}",
     [(1, "precisions")]),
    ("a comment pairing them with articles", "# widens an f32 to an f64 here\nfn bhv_t(): i64 {\n    return 0;\n}",
     [(1, "precisions")]),
    ("a comment pairing them by into", "fn bhv_t(): i64 {\n    return 0;  # an f32 into an f64, exactly\n}",
     [(2, "precisions")]),
    ("a comment pairing them by a hyphen", "# the f32-to-f64 widening\nfn bhv_t(): i64 {\n    return 0;\n}",
     [(1, "precisions")]),
    ("a comment pairing them the other way with an article", "# rounds the f64 to the f32\nfn bhv_t(): i64 {\n"
                                                             "    return 0;\n}", [(1, "precisions")]),
    ("a comment pairing them by vs", "# f32 vs f64 rounding\nfn bhv_t(): i64 {\n    return 0;\n}", [(1, "precisions")]),
    ("a comment pairing them by an arrow", "fn bhv_t(): i64 {\n    return 0;  # f32 → f64, exactly\n}",
     [(2, "precisions")]),
    ("a comment pairing them in code spans", "# `f32` and `f64` agree here\nfn bhv_t(): i64 {\n    return 0;\n}",
     [(1, "precisions")]),
    ("a comment pairing them possessively", "# the f32's bits and the f64's\nfn bhv_t(): i64 {\n    return 0;\n}",
     [(1, "precisions")]),
    ("a comment pairing them by versus", "# f32 versus f64 rounding\nfn bhv_t(): i64 {\n    return 0;\n}",
     [(1, "precisions")]),
    ("a comment pairing them by &", "fn bhv_t(): i64 {\n    return 0;  # f32 & f64 agree\n}", [(2, "precisions")]),
    ("a comment pairing them by each arrow", "# f32 -> f64\n# f32 <- f64\n# f32 <-> f64\n# f32 => f64\n# f32 <=> f64\n"
                                             "# f32 ← f64\n# f32 ↔ f64\n# f32 ⇒ f64\n# f32 ⇐ f64\n# f32 ⇔ f64\n"
                                             "# f32 --> f64\n# f32 ==> f64\n# f32 ~> f64\n# f32 <-- f64\n"
                                             "# f32 ⟶ f64\n# f32 ⟹ f64\n# f32 ↦ f64\n# f32 ⇢ f64\n"
                                             "fn bhv_t(): i64 {\n    return 0;\n}",
     [(n, "precisions") for n in range(1, 19)]),
    ("a comment pairing them by each hyphenated word", "# the f32-and-f64 pair\n# an f32-or-f64 value\n"
                                                       "# the f32-vs-f64 table\nfn bhv_t(): i64 {\n    return 0;\n}",
     [(1, "precisions"), (2, "precisions"), (3, "precisions")]),
    ("a comment pairing them in code spans, f64 first", "# `f64` and `f32` agree here\nfn bhv_t(): i64 {\n"
                                                        "    return 0;\n}", [(1, "precisions")]),
    ("a comment pairing them possessively, f64 first", "# the f64's bits and the f32's\nfn bhv_t(): i64 {\n"
                                                       "    return 0;\n}", [(1, "precisions")]),
    # A paragraph of full-line comments is read whole: a pairing or a code span may wrap.
    ("a pairing wrapped across comment lines", "# widened from an f32 to\n# an f64 here\nfn bhv_t(): i64 {\n"
                                               "    return 0;\n}", [(1, "precisions")]),
    ("a pairing on a paragraph's second line", "# the value, widened\n# from an f32 to an f64\nfn bhv_t(): i64 {\n"
                                               "    return 0;\n}", [(2, "precisions")]),
    # Rust's cast quoted in a comment: a citation of the spec, or this tier's arithmetic in Rust's notation.
    ("Rust's cast quoted in a comment", "# the power, narrowed once (Rust's `as f32`)\nfn bhv_t(): i64 {\n"
                                        "    return 0;\n}", [(1, "rust-cast")]),
    ("a Rust formula quoted in a comment", "fn bhv_t(): i64 {\n    return 0;  # as Rust's `k as f32 / n as f32`\n}",
     [(2, "rust-cast")]),
    ("Rust's cast in a code span wrapped across lines", "# x scaled, as bits: Rust's `(x * n as\n# f32)` here\n"
                                                        "fn bhv_t(): i64 {\n    return 0;\n}", [(1, "rust-cast")]),
    ("Rust's cast in a double-backtick span", "# the bits, Rust's ``as f32`` here\nfn bhv_t(): i64 {\n    return 0;\n}",
     [(1, "rust-cast")]),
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
    ("a suite's closure", "fn t_c(x: f32): i64 {\n    var f = |y| y;\n    return callptr(f, x);\n}", [(2, "closure")]),
    ("a suite's integer into an f32", "fn t_i(n: i64): i64 {  # f32\n    var f: f32 = n;\n    return f;\n}",
     [(2, "int-slot")]),
    ("a suite's bits through an untyped parameter", "fn t_bits(b): f64 {\n    var x: f64 = b;\n    return x;\n}",
     [(2, "untyped-param")]),
]

# Forms the conventions accept: each tier module text must give no refusal.
ACCEPTED = [
    ("code inside a string", 'fn bhv_t(): i64 {\n    println("0x7F 1e5 f32_to( load32 ganita_ # x < 0.5");\n'
                             '    return 0;\n}'),
    ("a string across lines", 'fn bhv_t(): i64 {\n    println("a \\\n0x7F # f32_to(");\n    return 0;\n}'),
    ("code inside a comment", "# 0x7F 1e5 f32_to( load32 ganita_x shar_x f64_exp( #assert\nfn bhv_t(): i64 {\n"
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
    # at 6.7.24 to compare floats, with the right answer).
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
    # A float chain compared beside a logical operator or as a condition is no truth test (each measured at 6.7.24
    # to compare floats, with the right answer).
    ("float chains compared in conditions", "fn bhv_t(a: f32, b: f32, x: f32, n: i64): i64 {\n"
                                            "    if (a * b != f32_from(0.0)) { return 1; }\n"
                                            "    if (n > 0 && a * b == f32_from(0.0) || a * b < x && n < 0) {\n"
                                            "        return 2;\n    }\n"
                                            "    for (n = 0; a - b < x && n < 3; n = n + 1) { return 3; }\n"
                                            "    while (x < a * b) { return 4; }\n"
                                            "    return 0;\n}"),
    # An untyped parameter used as the integer it is, and integers converted into float slots.
    ("an untyped parameter used as an integer", "fn bhv_t(x: f32, n): i64 {  # f32\n    var b = n;\n"
                                                "    var r: f32 = x;\n    while (b > 1) {\n        r = r * x;\n"
                                                "        b = b - 1;\n    }\n"
                                                "    if (n < 0 || (n & 1) == 1) { return r; }\n    return x;\n}"),
    ("integers converted into float slots", "struct BhvT { s: f32; w: f64; }\n"
                                            "fn bhv_t(p: *BhvT, n: i64, v: *f64): i64 {  # f32\n"
                                            "    var e: f64 = f64_from(n);\n    var f: f32 = _bhv_of_int(n);\n"
                                            "    p.s = f;\n    p.w = e;\n    v[0] = e;\n    *v = 0.0;\n"
                                            "    var q = BhvT { f, e };\n    var z: f32 = 0.0;\n    return z;\n}"),
    ("comments that name the formats", "# narrowed by _bhv_narrow, as f32 bits; f64 islands (Rust's `as f64`), "
                                       "binary32 and binary64, f32/f64 paths\n"
                                       "fn bhv_t(): i64 {\n    return 0;\n}"),
    # Prose between two code spans is no span (CODE_SPAN pairs the backticks left to right), on one line or across a
    # paragraph's lines; a paragraph ends at a blank comment line and at a directive, so a lone backtick pairs with
    # none after either.
    ("prose between code spans", "# returns `r` as f32 bits (`# f32`); `apply_decay` reads them as f32\n"
                                 "fn bhv_t(): i64 {\n    return 0;\n}"),
    ("prose between code spans across lines", "# returns `r` as\n# f32 bits; `apply_decay` reads them\n"
                                              "fn bhv_t(): i64 {\n    return 0;\n}"),
    ("a lone backtick before a blank comment line", "# a lone ` here\n# \n# as f32` there\nfn bhv_t(): i64 {\n"
                                                    "    return 0;\n}"),
    ("backtick runs of unequal length", "# a run ```as f32`` of unequal backticks\nfn bhv_t(): i64 {\n"
                                        "    return 0;\n}"),
    ("a lone backtick before a directive", "# a lone ` here\n#must_use\n# as f32` there\nfn bhv_t(): i64 {\n"
                                           "    return 0;\n}"),
    ("a trailing comment is a paragraph of its own", "fn bhv_t(): i64 {  # a lone ` here\n    # as f32` there\n"
                                                     "    return 0;\n}"),
    # Names the check cannot type stay not known (None), so neither is taken for an integer: a call of a fn it has no
    # signature for (a lib/ fn's result may be a float) and a name it cannot type (a lib/ global).
    ("an unknown call and an unknown name bound untyped", "fn bhv_t(d: f64): f64 {\n    var u = bhv_lib_mean(d);\n"
                                                         "    var w = BHV_LIB_GAIN;\n    var e: f64 = u;\n"
                                                         "    var g: f64 = w;\n    return e;\n}"),
    # The untyped-pointer rule is a float's: an integer through an untyped pointer is an integer's 8-byte store, and a
    # float through a typed pointer is its element's.
    ("stores through pointers", "fn bhv_t(v, q: *f32, n: i64, x: f32): i64 {\n    *v = n;\n    *q = x;\n"
                                "    return 0;\n}"),
    # A typed pointer stepped by + or -, from either side, is still typed (`*(1 + q)` stores q[1]'s 4 bytes:
    # P0F-10.28).
    ("stores through typed addresses", "fn bhv_t(q: *f32, d: *f64, k: i64, x: f32, e: f64): i64 {  # f32\n"
                                       "    *(q + 1) = x;\n    *(1 + q) = x;\n    *(q + k) = x;\n"
                                       "    *((q) + 1) = x;\n    *(q - 1) = x;\n    *(q + 2 * k) = x;\n"
                                       "    *(d + k) = e;\n    *((q + 1) + k) = x;\n    var y: f32 = *(q + k);\n"
                                       "    return y;\n}"),
    # A `: *T` fn's result is its typed pointer, as a typed local is (P0F-10.29-.30: each stores the element's 4 bytes).
    ("stores through a `: *T` fn's result", "fn bhv_t_as(p): *f32 {\n    return p;\n}\n"
                                            "fn bhv_t_d(p): *f64 {\n    return p;\n}\n"
                                            "fn bhv_t(p, x: f32, e: f64): i64 {  # f32\n    *bhv_t_as(p) = x;\n"
                                            "    *(bhv_t_as(p) + 1) = x;\n    *(1 + bhv_t_as(p)) = x;\n"
                                            "    *bhv_t_d(p) = e;\n    var q: *f32 = bhv_t_as(p);\n"
                                            "    var y: f32 = *(bhv_t_as(p) + 1);\n    return y;\n}"),
    # A global's chain on a name the check cannot type (a lib/ global) stays not known, as that name does.
    ("a global chain on an unknown name beside an f32", "var bhv_t_u = BHV_LIB_GAIN + 1;\nfn bhv_t(x: f32): i64 {\n"
                                                        "    if (x < bhv_t_u) { return 1; }\n    return 0;\n}"),
    # The same when a known integer leads the chain: a global given a name is a copy only when the name is its whole
    # value (scan), so this chain is no copy of bhv_t_n.
    ("a global chain led by a known integer with an unknown name beside an f32",
     "var bhv_t_n: i64 = 3;\nvar bhv_t_g = bhv_t_n + BHV_LIB_X;\nfn bhv_t(x: f32): i64 {\n"
     "    if (x < bhv_t_g) { return 1; }\n    return 0;\n}"),
    # An untyped global given a typed float global's bare name keeps its type (P0F-09.15, .17-.18): an f64 copy read
    # into an f64 and compared with one, an f32 copy beside an f32.
    ("untyped global copies of typed float globals", "var bhv_t_f: f64 = 0.5;\nvar bhv_t_c = bhv_t_f;\n"
                                                     "var bhv_t_x: f32 = 0.5;\nvar bhv_t_d = bhv_t_x;\n"
                                                     "fn bhv_t(e: f64, y: f32): f64 {\n    var g: f64 = bhv_t_c;\n"
                                                     "    if (bhv_t_c < e && bhv_t_d < y) { return g; }\n"
                                                     "    return e;\n}"),
    # A chain of float literals where an f64 goes, and its f32 form: each literal f32_from's (P0F-07.92).
    ("float literal chains where an f64 goes", "fn bhv_t_g(d: f64): f64 {\n    return d;\n}\n"
                                               "fn bhv_t(x: f32): f64 {\n    var e: f64 = 1.0 / 3.0;\n"
                                               "    var g: f64 = bhv_t_g(0.5 + 0.25);\n"
                                               "    var y: f32 = f32_from(0.1) * f32_from(0.1);\n"
                                               "    var z: f32 = -0.5;\n    if (x < y || x < z) { return e; }\n"
                                               "    return 1.0 / 3.0;\n}"),
    # A known fn's integer result is typed only in a slot's value: as an operator's operand after a slot it stays
    # not known (the module docstring's "Not seen"; a slot's typing does not leak into the next operator).
    ("a known fn's integer beside a float after a slot", "fn bhv_t_cnt(): i64 {\n    return 7;\n}\n"
                                                         "fn bhv_t(x: f32, d: f64): f64 {\n    var e: f64 = d;\n"
                                                         "    if (x < bhv_t_cnt()) { return e; }\n    return d;\n}"),
    # The same call in parentheses, typed in a slot's value and then as an operator's operand: a group's type is kept
    # per mode (Typer.primary's env.groups), so the slot's typing does not reach the operator either.
    ("a parenthesized call typed in a slot, then beside a float", "fn bhv_t_cnt(): i64 {\n    return 7;\n}\n"
                                                                  "fn bhv_t(d: f64): f64 {\n    var e: f64 = d;\n"
                                                                  "    e = (bhv_t_cnt()) * d;\n    return e;\n}"),
]

# Forms in a hand-written shared file (shared_violations): the type-aware check holds there too, each refused as in a
# tier module (port-parity.md §13's open finding: `if (x < 0.5)` on an f32 in src/mathx.cyr passed every gate step).
SHARED_FORMS = [
    ("a bare literal right of an f32", "fn _bhv_t(x: f32): i64 {\n    if (x < 0.5) { return 1; }\n    return 0;\n}",
     [(2, "lit-f32")]),
    ("an untyped parameter beside an f32", "fn _bhv_t(x: f32, n): i64 {\n    if (x < n) { return 1; }\n"
                                           "    return 0;\n}", [(2, "untyped-param")]),
    ("an integer local beside an f32", "fn _bhv_t(x: f32): i64 {\n    var n = 3;\n    if (x < n) { return 1; }\n"
                                       "    return 0;\n}", [(3, "int-mix")]),
    ("an f32 and an f64 compared", "fn _bhv_t(x: f32, d: f64): i64 {\n    if (x < d) { return 1; }\n    return 0;\n}",
     [(2, "mix")]),
    ("a float tested for truth", "fn _bhv_t(d: f64): i64 {\n    if (d) { return 1; }\n    return 0;\n}",
     [(2, "truth")]),
    ("an f32 fn's bits as an operand", "fn _bhv_t(x: f32, y: f32): i64 {\n    if (_bhv_abs(x) < y) { return 1; }\n"
                                       "    return 0;\n}", [(2, "f32ret-operand")]),
    ("% on floats", "fn _bhv_t(x: f64, y: f64): f64 {\n    var r: f64 = x % y;\n    return r;\n}",
     [(2, "bitop"), (2, "int-slot")]),
    ("an f32 into an f64 variable", "fn _bhv_t(x: f32): f64 {\n    var d: f64 = x;\n    return d;\n}", [(2, "widen")]),
    ("an f64 returned as f32 bits", "fn _bhv_t(d: f64): i64 {  # f32\n    return d;\n}", [(2, "narrow")]),
    ("an f32 returned unmarked", "fn _bhv_t(x: f32): i64 {\n    return x;\n}", [(2, "unmarked")]),
    ("a closure", "fn _bhv_t(): i64 {\n    var t = || 1;\n    return callptr(t);\n}", [(2, "closure")]),
    # Integers that are no bit idiom (Typer.bit_idiom): refused in a shared file too.
    ("an i64 into an f32 field", "struct BhvT { s: f32; }\nfn _bhv_t(p: *BhvT, n: i64) {\n    p.s = n;\n"
                                 "    return 0;\n}", [(3, "int-slot")]),
    ("an untyped parameter into an f64", "fn _bhv_t(n): f64 {\n    var d: f64 = n;\n    return d;\n}",
     [(2, "untyped-param")]),
    ("an integer field returned as an f64", "struct BhvT { k; }\nfn _bhv_t(p: *BhvT): f64 {\n    return p.k;\n}",
     [(3, "int-slot")]),
    ("a bit chain on no float's bits", "fn _bhv_t(n): f64 {\n    var h = (n >> 1) | (n & 1);\n    var hd: f64 = h;\n"
                                       "    return hd;\n}", [(3, "int-slot")]),
    ("a shift on no float's bits", "fn _bhv_t(sh): f64 {\n    var s: f64 = 1 << sh;\n    return s;\n}",
     [(2, "int-slot")]),
    ("a sum on a float's bits", "fn _bhv_t(x: f64): f64 {\n    var r: f64 = load64(&x) + 1;\n    return r;\n}",
     [(2, "int-slot")]),
    ("a decimal returned as f32 bits", "fn _bhv_t(): i64 {  # f32\n    return 0.5;\n}", [(2, "lit-return")]),
    ("a known fn's integer into an f32", "fn _bhv_t(x: f32): i64 {  # f32\n    var k: f32 = _bhv_to_u32(x);\n"
                                         "    return k;\n}", [(2, "int-slot")]),
    ("a float through an untyped pointer", "fn _bhv_t(v, x: f32): i64 {\n    *v = x;\n    return 0;\n}",
     [(2, "untyped-ptr")]),
    ("a parenthesized comparison into an f64", "fn _bhv64_t(n: i64): f64 {\n    var e: f64 = (n > 0);\n"
                                               "    return e;\n}", [(2, "int-slot")]),
    # A hex mask is no float's bits (only a hex pattern spliced in by `|` or `^` is): f64_from dropped.
    ("a hex-masked bit chain on no float's bits", "fn _bhv64_t_u(n): f64 {\n    var h = (n >> 1) | (n & 0x1);\n"
                                                  "    var hd: f64 = h;\n    return hd;\n}", [(3, "int-slot")]),
    ("a hex spliced inside a masked group", "fn _bhv64_t_g(n: i64, m: i64): f64 {\n"
                                            "    var r: f64 = (n | 0x10 | m) & 0xFF;\n    return r;\n}",
     [(2, "int-slot")]),
    ("a hex mask on no float's bits", "fn _bhv64_t_lo(n): f64 {\n    var lo: f64 = n & 0xFFFF_FFFF;\n    return lo;\n}",
     [(2, "int-slot")]),
    # A call is a bit idiom only for a word fn: not for any fn given a float's bits, nor for one whose bit return is
    # a lone hex sentinel.
    ("an integer fn given a float's bits", "fn _bhv_t_len(b): i64 {\n    var c = 0;\n"
                                           "    while (b != 0) { b = b >> 1; c = c + 1; }\n    return c;\n}\n"
                                           "fn _bhv64_t_len(x: f64): f64 {\n    var e: f64 = _bhv_t_len(load64(&x));\n"
                                           "    return e;\n}", [(7, "int-slot")]),
    ("a count with one hex sentinel", "fn _bhv_t_cnt(x: f64): i64 {\n    if (x != x) { return 0xFFFF; }\n"
                                      "    return 3;\n}\nfn _bhv64_t_cnt(x: f64): f64 {\n"
                                      "    var e: f64 = _bhv_t_cnt(x);\n    return e;\n}", [(6, "int-slot")]),
    # A bit local is one every binding of which is a bit idiom, `u = …;` included, and no declared local is one.
    ("a bit local later assigned an integer", "fn _bhv64_t_pick(x: f64, n: i64): f64 {\n    var b = load64(&x);\n"
                                              "    if (n > 0) { b = n; }\n    var r: f64 = b;\n    return r;\n}",
     [(4, "int-slot")]),
    ("a copy of a local bound to bits and an integer", "fn _bhv64_t_pick(x: f64, n: i64): f64 {\n"
                                                       "    var b = load64(&x);\n    b = n;\n    var c = b & n;\n"
                                                       "    var r: f64 = c;\n    return r;\n}", [(5, "int-slot")]),
    ("a bit local stepped by +=", "fn _bhv64_t_up(x: f64): f64 {\n    var b = load64(&x);\n    b += 1;\n"
                                  "    var r: f64 = b;\n    return r;\n}", [(4, "int-slot")]),
    ("a count with a parenthesized hex sentinel",
     "fn _bhv_t_cnt(x: f64): i64 {\n    if (x != x) { return (0xFFFF); }\n    return 3;\n}\n"
     "fn _bhv64_t_cnt(x: f64): f64 {\n    var e: f64 = _bhv_t_cnt(x);\n    return e;\n}", [(6, "int-slot")]),
    # A parameter is a bit parameter only when every call of its fn in the file gives it a float's bits, and no
    # pointer to the fn is taken (its callers would be unseen).
    ("a fn given bits at one call and an integer at another", "fn _bhv_t_core(b) {\n    return b & 0x7FFF;\n}\n"
                                                             "fn _bhv64_t_a(x: f64, n: i64): f64 {\n"
                                                             "    var r: f64 = _bhv_t_core(load64(&x));\n"
                                                             "    var s: f64 = _bhv_t_core(n);\n    return r;\n}",
     [(5, "int-slot"), (6, "int-slot")]),
    ("a fn whose address is taken", "fn _bhv_t_core(b) {\n    return b & 0x7FFF;\n}\n"
                                    "fn _bhv64_t_a(x: f64): f64 {\n    var r: f64 = _bhv_t_core(load64(&x));\n"
                                    "    var p = &_bhv_t_core;\n    return r;\n}", [(5, "int-slot")]),
    ("a field named like a bit local", "struct BhvT { b; }\nfn _bhv64_t_f(p: *BhvT, x: f64, n: i64): f64 {\n"
                                       "    var b = load64(&x);\n    var r: f64 = p.b & n;\n    return r;\n}",
     [(4, "int-slot")]),
    ("a declared integer named like a bit local", "fn _bhv64_t_d(x: f64, n: i64): f64 {\n    if (n > 0) {\n"
                                                  "        var b: i64 = n;\n        var r: f64 = b;\n"
                                                  "        return r;\n    }\n    var b = load64(&x);\n"
                                                  "    return x;\n}", [(4, "int-slot")]),
    # A hex literal spliced in by `|` or `^` is no float's bits: an integer with a pattern or'd in stays an integer.
    ("an i64 with a hex spliced in", "fn _bhv64_t_odd(n: i64): f64 {\n    var d: f64 = n | 0x1;\n    return d;\n}",
     [(2, "int-slot")]),
    ("an i64 xor a hex", "fn _bhv64_t_x(n: i64): f64 {\n    var e: f64 = n ^ 0x8000;\n    return e;\n}",
     [(2, "int-slot")]),
    ("a hex mask placed first", "fn _bhv64_t_lo(n: i64): f64 {\n    var e: f64 = 0xFFFF_FFFF & n;\n    return e;\n}",
     [(2, "int-slot")]),
    ("a hex pattern spliced into an untyped parameter",
     "fn _bhv64_t_one_plus(m): f64 {\n    var r: f64 = (m & 0xF_FFFF_FFFF_FFFF) | 0x3FF0_0000_0000_0000;\n"
     "    return r;\n}", [(2, "int-slot")]),
    ("a tag fn's call", "fn _bhv_t_tag(n: i64): i64 {\n    return n | 0x8;\n}\nfn _bhv64_t_tag(n: i64): f64 {\n"
                        "    var e: f64 = _bhv_t_tag(n);\n    return e;\n}", [(5, "int-slot")]),
    ("a fn whose only bits are a hex spliced in", "fn _bhv_t_unord(o): i64 {\n"
                                                  "    if (o < 0) { return (0 - o) | 0x80000000; }\n    return o;\n}\n"
                                                  "fn _bhv_t_next(y: f64): i64 {  # f32\n    var c = f32_from(y);\n"
                                                  "    return _bhv_t_unord(c + 1);\n}", [(7, "int-slot")]),
    # A load is a float's bits only from a float's address: any other reads an integer word (a count, an exponent).
    ("a load of an integer word", "fn _bhv64_t_cnt(p: *i64): f64 {\n    var d: f64 = load64(p + 8);\n    return d;\n}",
     [(2, "int-slot")]),
    ("a load of an integer's address", "fn _bhv64_t_w(n: i64): f64 {\n    var d: f64 = load64(&n);\n    return d;\n}",
     [(2, "int-slot")]),
    ("a load past a float's address", "fn _bhv64_t_w(x: f64): f64 {\n    var d: f64 = load64(&x + 8);\n"
                                      "    return d;\n}", [(2, "int-slot")]),
    ("a load through an untyped pointer", "fn _bhv_t_at(q, k: i64): i64 {  # f32\n    var x: f32 = load32(q + 4 * k);\n"
                                          "    return x;\n}", [(2, "int-slot")]),
    ("a bit parameter given a loaded integer word", "fn _bhv64_t_v(m, e): f64 {\n    var s: f64 = e;\n"
                                                    "    return s;\n}\nfn _bhv64_t_u(p: *i64): f64 {\n"
                                                    "    var r: f64 = _bhv64_t_v(load64(p), load64(p + 8));\n"
                                                    "    return r;\n}", [(2, "untyped-param")]),
    # A bit local ends at an arithmetic compound (each a fn of its own, so each operator is pinned) and when its
    # address is taken.
    ("bit locals stepped by -=, *=, /= and %=", "fn _bhv64_t_a(x: f64): f64 {\n    var b = load64(&x);\n    b -= 1;\n"
                                                "    var r: f64 = b;\n    return r;\n}\n"
                                                "fn _bhv64_t_b(x: f64): f64 {\n    var b = load64(&x);\n    b *= 3;\n"
                                                "    var r: f64 = b;\n    return r;\n}\n"
                                                "fn _bhv64_t_c(x: f64): f64 {\n    var b = load64(&x);\n    b /= 3;\n"
                                                "    var r: f64 = b;\n    return r;\n}\n"
                                                "fn _bhv64_t_d(x: f64): f64 {\n    var b = load64(&x);\n    b %= 3;\n"
                                                "    var r: f64 = b;\n    return r;\n}",
     [(4, "int-slot"), (10, "int-slot"), (16, "int-slot"), (22, "int-slot")]),
    ("a bit local written through its address", "fn _bhv64_t_st(x: f64, n: i64): f64 {\n    var b = load64(&x);\n"
                                                "    store64(&b, n);\n    var r: f64 = b;\n    return r;\n}",
     [(4, "int-slot")]),
    # A deref of a parenthesized address is its element there too.
    ("an integer through a parenthesized f32 address", "fn _bhv_t(q: *f32, n: i64): i64 {\n    *(q + 1) = n;\n"
                                                       "    return 0;\n}", [(2, "int-slot")]),
    ("floats passed to integer stores of another width", "fn _bhv_t(p: *f32, x: f32, d: f64): i64 {\n"
                                                         "    store64(p, x);\n    store16(p, d);\n    return 0;\n}",
     [(2, "int-ptr"), (3, "int-ptr")]),
    ("an f32 through a parenthesized integer address", "fn _bhv_t(v: *i64, x: f32): i64 {\n    *(v + 1) = x;\n"
                                                       "    return 0;\n}", [(2, "int-ptr")]),
    ("a float through an untyped global", "var _bhv_t_buf = alloc(16);\nfn _bhv_t(x: f32): i64 {\n"
                                          "    *(_bhv_t_buf + 4) = x;\n    return 0;\n}", [(3, "untyped-ptr")]),
    ("an f64 passed to store32", "fn _bhv_t(p: *f32, d: f64): i64 {\n    store32(p, d);\n    return 0;\n}",
     [(2, "int-ptr")]),
    ("integers through a `: *f32` fn's result", "fn _bhv_t_as(p): *f32 {\n    return p;\n}\n"
                                                "fn _bhv_t(p, n: i64): i64 {\n    *(_bhv_t_as(p) + 1) = n;\n"
                                                "    *_bhv_t_as(p) = n;\n    return 0;\n}",
     [(5, "int-slot"), (6, "int-slot")]),
    ("a const's integer chain beside an f32", "const _BHV_T_K = 1 << 4;\nfn _bhv_t(x: f32): i64 {\n"
                                              "    if (x < _BHV_T_K) { return 1; }\n    return 0;\n}",
     [(3, "int-mix")]),
    # A const given a negative float literal is a float literal, as a positive one is (`x < K` with
    # `const K = -0.5;`, P0F-01.25), and one given a chain of float literals an f64 to the check (P0F-01.24).
    ("a const given a negative float literal beside an f32", "const _BHV_T_H = -0.5;\nfn _bhv_t(x: f32): i64 {\n"
                                                             "    if (x < _BHV_T_H) { return 1; }\n    return 0;\n}",
     [(3, "lit-f32")]),
    ("a const's float literal chain beside an f32", "const _BHV_T_K = 1.0 / 3.0;\nfn _bhv_t(x: f32): i64 {\n"
                                                    "    if (x < _BHV_T_K) { return 1; }\n    return 0;\n}",
     [(3, "mix")]),
    ("a const given a parenthesized float literal beside an f32", "const _BHV_T_P = (0.5);\nfn _bhv_t(x: f32): i64 {\n"
                                                                  "    if (x < _BHV_T_P) { return 1; }\n"
                                                                  "    return 0;\n}", [(3, "mix")]),
    # A module-level global given a float, untyped, is no local's bits: an integer holding the binary64's word.
    ("untyped globals given a float", "var _bhv_t_k = 0.75;\nvar _bhv_t_c = 1.0 / 3.0;\nfn _bhv_t(x: f32): i64 {\n"
                                      "    return 0;\n}", [(1, "untyped-float"), (2, "untyped-float")]),
    # A global's copy of a float const declares its type (the compiler's is f64 since 6.7.23, P0F-09.19).
    ("an untyped global copy of a float const", "const _BHV_T_KF = -1.0;\nvar _bhv_t_g = _BHV_T_KF;\n"
                                                "fn _bhv_t(x: f32): i64 {\n    if (x < _bhv_t_g) { return 1; }\n"
                                                "    return 0;\n}", [(2, "untyped-float")]),
    # So does one of a const given a chain of float literals (P0F-09.20) or another float const's name; a const given a
    # float const's name, negated or not, is that float (P0F-01.26-.27), and a const given a chain with a minus an f64
    # (P0F-01.28).
    ("untyped global copies of a float const chain and a const alias",
     "const _BHV_T_K = 1.0 / 3.0;\nvar _bhv_t_g = _BHV_T_K;\nconst _BHV_T_A = 0.5;\nconst _BHV_T_B = _BHV_T_A;\n"
     "var _bhv_t_h = _BHV_T_B;\nfn _bhv64_t(): f64 {\n    var e: f64 = -_bhv_t_g;\n    return e;\n}",
     [(2, "untyped-float"), (5, "untyped-float")]),
    ("const aliases of float consts beside an f32",
     "const _BHV_T_A = 0.5;\nconst _BHV_T_B = _BHV_T_A;\nconst _BHV_T_N = -_BHV_T_A;\nconst _BHV_T_K = 1.0 / 3.0;\n"
     "const _BHV_T_C = _BHV_T_K;\nfn _bhv_t(x: f32): i64 {\n    if (x < _BHV_T_B) { return 1; }\n"
     "    if (x < _BHV_T_N) { return 2; }\n    if (x < _BHV_T_C) { return 3; }\n    return 0;\n}",
     [(7, "lit-f32"), (8, "lit-f32"), (9, "mix")]),
    ("a const's float literal chain with a minus beside an f32", "const _BHV_T_K = 1.0 - 0.25;\n"
                                                                 "fn _bhv_t(x: f32): i64 {\n"
                                                                 "    if (x < _BHV_T_K) { return 1; }\n"
                                                                 "    return 0;\n}", [(3, "mix")]),
]

# The shared files' own forms, which the check refuses in a tier module: accepted in a shared file (src/mathx.cyr's
# _bhv64_abs, _bhv_nan, _bhv_is_finite and _bhv_sqrt; the rest are forms a correctly rounded narrowing of its own
# takes, which src/crf32.cyr had up to 3.1.3).
SHARED_ACCEPTED = [
    ("an integer's bits into an f64", "fn _bhv64_t_abs(x: f64): f64 {\n"
                                      "    var b = load64(&x) & 0x7FFF_FFFF_FFFF_FFFF;\n    var r: f64 = b;\n"
                                      "    return r;\n}"),
    ("an integer's bits assigned to an f64", "fn _bhv64_t_neg(x: f64): f64 {\n    var r: f64 = x;\n"
                                             "    r = load64(&x) ^ 0x8000_0000_0000_0000;\n    return r;\n}"),
    ("a bit pattern returned as f32 bits", "fn _bhv_t_nan(): i64 {  # f32\n    return 0x7FC00000;\n}"),
    ("f32_from's bits bound untyped", "fn _bhv_t_pick(y: f64): i64 {\n    var c = f32_from(y);\n    return c;\n}"),
    ("a float's bits through load32", "fn _bhv_t_fin(x: f32): i64 {\n"
                                      "    return (load32(&x) & 0x7F800000) != 0x7F800000;\n}"),
    ("a narrowing through f32_from", "fn _bhv_t_sqrt(d: f64): i64 {  # f32\n    var s: f64 = f64_sqrt(d);\n"
                                     "    return f32_from(s);\n}"),
    ("a word's value", "fn _bhv_t_val(b): f64 {\n    var v: f64 = f32_to(b);\n    var big: f64 = 0x47F0000000000000;\n"
                       "    if (v > big) { return big; }\n    return v;\n}"),
    # A call's bits: a word fn's (one of this file's fns that returns bit idioms, as _bhv_t_pick returns f32_from's
    # bits), one by its bit parameter (_bhv_t_core, whose every call gives b a float's bits), and one with one bit
    # return beside a step to the next float (the second _bhv_t_pick).
    ("a word fn's bits returned as f32 bits", "fn _bhv_t_pick(y: f64): i64 {\n    var c = f32_from(y);\n"
                                              "    return c;\n}\nfn _bhv_t_exp(y: f64): i64 {  # f32\n"
                                              "    return _bhv_t_pick(y);\n}"),
    ("a word fn by its bit parameter", "fn _bhv_t_core(b, mb) {\n    if (mb > 52) { return b; }\n"
                                       "    var m = (1 << mb) - 1;\n    b = b & ~m;\n    return b;\n}\n"
                                       "fn _bhv64_t_round(x: f64): f64 {\n"
                                       "    var r: f64 = _bhv_t_core(load64(&x), 52);\n    return r;\n}"),
    ("a word fn by one bit return", "fn _bhv_t_unord(o): i64 {\n    if (o < 0) { return (0 - o) | 0x80000000; }\n"
                                    "    return o;\n}\nfn _bhv_t_pick(y: f64, s): i64 {\n    var c = f32_from(y);\n"
                                    "    if (s == 0) { return c; }\n    return _bhv_t_unord(c + s);\n}\n"
                                    "fn _bhv_t_exp(y: f64): i64 {  # f32\n    return _bhv_t_pick(y, 1);\n}"),
    # A bit chain whose float bits are a bit local (a float's bits masked), in parentheses or not, and a bit local
    # masked again.
    ("a bit local masked", "fn _bhv64_t_mask(x: f64, m): f64 {\n    var b = load64(&x);\n    var r: f64 = b & m;\n"
                           "    return r;\n}"),
    ("a bit chain in parentheses", "fn _bhv64_t_mask(x: f64, m): f64 {\n    var r: f64 = (load64(&x) & m);\n"
                                   "    return r;\n}"),
    # A load through a float pointer or array reads a float's bits (its address is a float's).
    ("loads through a float pointer and array", "fn _bhv64_t_at(p: *f64, k: i64): f64 {\n    var d: f64 = load64(p);\n"
                                                "    var e: f64 = load64(p + k);\n    var a: f64[2];\n"
                                                "    var g: f64 = load64(a);\n    return d;\n}"),
    ("an f64's bits through store64", "fn _bhv64_t_st(p: *f64, d: f64): i64 {\n    store64(p, d);\n    return 0;\n}"),
    ("loads through an f32 pointer and array", "fn _bhv_t_at(p: *f32, k: i64): i64 {  # f32\n"
                                               "    var d: f32 = load32(p);\n    var e: f32 = load32(p + k);\n"
                                               "    var a: f32[2];\n    var g: f32 = load32(a);\n    return d;\n}"),
    ("a bit local masked from the right", "fn _bhv64_t_mask(x: f64, m): f64 {\n    var b = load64(&x);\n"
                                          "    var r: f64 = m & b;\n    return r;\n}"),
    ("a field named like a bit local, assigned", "struct BhvT { b; }\nfn _bhv64_t_f(p: *BhvT, x: f64, n: i64): f64 {\n"
                                                 "    var b = load64(&x);\n    p.b = n;\n    var r: f64 = b;\n"
                                                 "    return r;\n}"),
    ("a bit local masked in place", "fn _bhv64_t_mask(x: f64, m): f64 {\n    var b = load64(&x);\n    b &= m;\n"
                                    "    b = b | 1;\n    var r: f64 = b;\n    return r;\n}"),
    ("an f32's bits through store32", "fn _bhv_t_st(p: *f32, x: f32): i64 {\n    store32(p, x);\n    return 0;\n}"),
    ("stores through a `: *f32` fn's result", "fn _bhv_t_as(p): *f32 {\n    return p;\n}\n"
                                              "fn _bhv_t(p, x: f32): i64 {\n    *_bhv_t_as(p) = x;\n"
                                              "    *(_bhv_t_as(p) + 1) = x;\n    return 0;\n}"),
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
    ctx = Context(root, extra_shared=SAMPLE_FILES)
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
    for what, text, want in SHARED_FORMS:
        have = [(n, key) for n, key, _ in shared_violations(text, ctx)]
        if sorted(set(have)) != sorted(set(want)):
            fails.append(f"{what}, in a shared file: refused as {have}, not {want}")
    for what, text in SHARED_ACCEPTED:
        have = shared_violations(text, ctx)
        if have:
            fails.append(f"{what}, in a shared file: refused ({'; '.join(f'{n}: {m}' for n, _, m in have)})")
    # Each new refusal names its form.
    for what, words in (("0 into an f32", "0's bits are +0.0's"), ("7 returned as an f64", "keeps its bits, not its"),
                        ("an untyped parameter beside an f32", "n, an untyped parameter"),
                        ("an untyped parameter into an f64", "n, an untyped parameter"),
                        ("a closure literal", "P0-11.01"), ("a comment pairing the precisions", "`f64 to f64`"),
                        ("Rust's cast quoted in a comment", "_bhv_narrow"),
                        ("a known fn's integer into an f32", "an integer (_bhv_to_u32) into an f32 variable"),
                        ("a float through an untyped parameter", "declare `v: *f32`"),
                        ("a comment pairing them with articles", "`f64 to an f64`"),
                        ("a float through an untyped field", "stored through t.p, an address with no pointer type"),
                        ("a pairing wrapped across comment lines", "`f64 to an f64`"),
                        ("Rust's cast in a code span wrapped across lines", "(`(x * n as f32)`)"),
                        ("a parenthesized comparison into an f64", "an integer ((n > 0)) into an f64 variable"),
                        ("a chain led by a parenthesized difference into an f32",
                         "an integer ((n - m) / 2) into an f32 variable"),
                        ("a float at an offset from an allocated untyped local",
                         "stored through p + 4, an address with no pointer type"),
                        ("floats stored through an integer pointer and array", "an integer pointer or array"),
                        ("floats through a parenthesized integer address", "stored through *(v + 1), an integer"),
                        ("a float through a parenthesized untyped parameter", "stored through v, an address"),
                        ("a float through an untyped global", "stored through bhv_t_buf, an address with no pointer"),
                        ("a float beside a parenthesized or trailing untyped local",
                         "stored through 4 + p, an address with no pointer type"),
                        ("floats passed to integer stores", "passed to store64, an integer store"),
                        ("a pointer into a float slot", "a pointer (bhv_t_as(p)) into an f64 variable keeps the "
                                                        "address's bits"),
                        ("a pointer beside a float", "a pointer (q) and a float (x) in one `<`"),
                        ("float literal chains into f32 slots",
                         "a chain of float literals (0.1 * 0.1) into an f32 variable: the compiler computes it in "
                         "binary64"),
                        ("a float literal chain returned", "a chain of float literals (0.1 * 0.1) returned by an "
                                                           "`# f32` fn comes back as its binary64's bits")):
        if not any(words in m for _, _, m in violations(forms[what], ctx)):
            fails.append(f"{what}: its reason does not say '{words}'")
    shared_forms = {what: text for what, text, _ in SHARED_FORMS}
    if not any("load64(&x)" in m for _, _, m in shared_violations(shared_forms["% on floats"], ctx)):
        fails.append("% on floats, in a shared file: its reason does not say to load the float's bits")
    if not any("passed to store32: it writes the f64's low 32 bits" in m
               for _, _, m in shared_violations(shared_forms["an f64 passed to store32"], ctx)):
        fails.append("an f64 passed to store32, in a shared file: its reason does not say what store32 writes")
    # A comment's f32 is the twin's f64, but in a file name or a path.
    got = transform("    return 0;  # as f32 bits, `: f32`, f32::MAX, a-f32-name, f32/vec3.rs, /f32", set(), set())
    if got != "    return 0;  # as f64 bits, `: f64`, f64::MAX, a-f32-name, f32/vec3.rs, /f32":
        fails.append(f"a comment's f32: {got}")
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
    # A tiered sibling's names take its f64 tier's, but a precision-free one's; one of another sibling's stays.
    got = transform("fn bhv_t(p: *JntInstinct): i64 {  # f32\n    var v: f32 = _jnt_clamp(p.priority, a, b);  # jnt_x\n"
                    "    if (p.instinct_type == JNT_INSTINCT_TYPE_REST) { return bdh_n(v); }\n    return v;\n}",
                    set(), set(), None, ctx.siblings)
    if got != ("fn bhv64_t(p: *Jnt64Instinct): f64 {\n    var v: f64 = _jnt64_clamp(p.priority, a, b);  # jnt_x\n"
               "    if (p.instinct_type == JNT_INSTINCT_TYPE_REST) { return bdh_n(v); }\n    return v;\n}"):
        fails.append(f"a sibling's names: {got!r}")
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
    wrong += [n for n in ("_bhv_arr_push", "_bhv_sample_kind_len") if n not in ctx.keep]
    wrong += [n for n in ("BHV_CMP_UNORDERED",) if n not in ctx.shared_defs]
    wrong += [n for n in ("_BHV_SAMPLE_SCALE", "BHV_SAMPLE_GAIN", "BhvSamplePair", "_bhv_sample_slots",
                          "_bhv_sample_scaled") if n not in ctx.banned]
    wrong += [n for n in ("_bhv_sample_side", "_bhv_sample_mid") if n not in ctx.crf32_internal]
    hand = hand_written_shared(root)
    wrong += [p for p in ("src/mathx.cyr", "src/crf32.cyr") if p not in hand]
    wrong += [p for p in ("src/constants.cyr", "src/traits_data.cyr") if p in hand]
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
    fails += self_test_nested(ctx)
    if fails:
        print("gen_f64 --self-test: FAILED\n  " + "\n  ".join(fails))
        return 1
    print(f"gen_f64 --self-test: ok (the sample's {SAMPLE_F32.count(chr(10))} lines and its fixpoint, {len(REFUSED)} "
          f"refused, {len(SUITE_FORMS)} suite and {len(ACCEPTED)} accepted forms, {len(SHARED_FORMS)} refused and "
          f"{len(SHARED_ACCEPTED)} accepted shared-file forms, strings, includes, --file's header, this checkout's "
          f"{len(ctx.shared_defs)} shared names, {len(DOCTORED)} doctored shared files, {len(TREE_STEPS)} --check and "
          f"write steps and {len(FILE_STEPS)} --file steps on a scratch tree, {len(BUILD_OUTPUTS)} compiler outputs, a "
          f"{NEST_DEPTH}-deep integer chain within {NEST_CALLS} typings)")
    return 0


# A deeply nested integer chain, `((((a * b + 1) * b + 2) …) * b + N)`, in a typed global's initializer, an i64 slot,
# an if condition and an f32 slot: each parenthesized group is typed once (Typer.primary, env.groups), so the check's
# cost grows with the depth, not exponentially (1,154 primary() calls at depth 24 here; round 4, which typed a group
# again inside its parent's typing, twice at each level, made 589,670 for the fn alone at depth 14). The self-test
# bounds the calls (Typer.budget) and the time.
NEST_DEPTH, NEST_CALLS, NEST_SECONDS = 24, 4000, 2.0


def nested_chain(depth):
    """A tier module's text with a depth-deep integer chain in a typed global's initializer and in each of a fn's three
    statements, wrapped at 100 columns."""
    def chain(a, b, lead):
        text = a
        for k in range(1, depth + 1):
            text = f"({text} * {b} + {k})"
        lines, line = [], lead
        for word in text.split(" "):
            if len(line) + len(word) > 100:
                lines.append(line)
                line = "       "
            line += " " + word
        return "\n".join(lines + [line])
    body = chain("a", "b", "")
    return (f"var bhv_t_a: i64 = 3;\nvar bhv_t_b: i64 = 5;\n{chain('bhv_t_a', 'bhv_t_b', 'var bhv_t_g: f32 =')};\n"
            f"fn bhv_t(a: i64, b: i64): i64 {{\n    var k: i64 ={body};\n    if ({body.lstrip()} > k) {{ return k; }}\n"
            f"    var f: f32 ={body};\n    return 0;\n}}\n")


def self_test_nested(ctx):
    """The nested chain's refusals (the two f32 slots' int-slot), within NEST_CALLS calls of Typer.primary and
    NEST_SECONDS."""
    text = nested_chain(NEST_DEPTH)
    out = Problems()
    fns, structs, globals_, _, toks, _, pairs = scan(text)
    typer = Typer(ctx, fns, structs, globals_, toks, pairs, out)
    typer.budget = NEST_CALLS
    start = time.monotonic()
    try:
        typer.run()
    except Budget:
        return [f"a {NEST_DEPTH}-deep integer chain: Typer.primary called more than {NEST_CALLS} times (each "
                "parenthesized group must be typed once)"]
    fails = []
    took = time.monotonic() - start
    if took > NEST_SECONDS:
        fails.append(f"a {NEST_DEPTH}-deep integer chain took {took:.1f} s to check, past {NEST_SECONDS} s")
    lines = text.split("\n")
    want = [(1 + lines.index(next(ln for ln in lines if ln.startswith(start))), "int-slot")
            for start in ("var bhv_t_g: f32", "    var f: f32")]
    have = [(n, key) for n, key, _ in out.sorted()]
    if have != want:
        fails.append(f"a {NEST_DEPTH}-deep integer chain: refused as {have}, not {want}")
    return fails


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
# A hand-written shared file with a bit parameter: the f64 whose bits b are, and its one call, given a float's bits.
SMPB_SHARED = """\
# smpb_shared.cyr — a bit parameter (scripts/gen_f64.py --self-test).

# The f64 whose bits are b.
fn _bhv64_smpb_val(b): f64 {
    var r: f64 = b;
    return r;
}

# x, through its bits.
fn _bhv64_smpb_id(x: f64): f64 {
    var r: f64 = _bhv64_smpb_val(load64(&x));
    return r;
}
"""

# A shared test file that names the bit parameter's fn in a comment and a string only: no call, so no escape.
SMPB_NAMED = """\
# bhava.tcyr — _bhv64_smpb_val, named in a comment.

# 0, naming _bhv64_smpb_val in a string.
fn test_smpb(): i64 {
    println("_bhv64_smpb_val");
    return 0;
}
"""

# A caller that gives the bit parameter an integer, as a bench, fuzz harness or test helper writes it.
SMPB_CALLER = """\
# A caller of _bhv64_smpb_val (scripts/gen_f64.py --self-test).

# 7's bits read as an f64.
fn t_smpb(): i64 {
    var e: f64 = _bhv64_smpb_val(7);
    return 0;
}
"""

# The same call in a second hand-written shared file.
SMPC_SHARED = """\
# smpc_shared.cyr — a caller of _bhv64_smpb_val (scripts/gen_f64.py --self-test).

# n's bits read as an f64.
fn _bhv64_smpc_of(n: i64): f64 {
    var e: f64 = _bhv64_smpb_val(n);
    return e;
}
"""

TREE_STEPS = [
    ("nothing generated", [], ("check", frozenset()), []),
    ("all twins current", [("gen",)], ("check", frozenset()), []),
    ("a shared file's silent form", [("append", "src/smp_shared.cyr", "\n# 1 when x is below one half.\n"
                                                                     "fn _bhv_smp_half(x: f32): i64 {\n"
                                                                     "    if (x < 0.5) { return 1; }\n"
                                                                     "    return 0;\n}\n")],
     ("check", frozenset()), ["src/smp_shared.cyr:"]),
    ("the shared file mended", [("write", "src/smp_shared.cyr", SAMPLE_SHARED)], ("check", frozenset()), []),
    ("a generated _data.cyr's form, unchecked", [("write", "src/smp_data.cyr", "# smp_data.cyr — gen.py's (a stand-in)."
                                                                             "\nfn _bhv_smp_d(x: f32): i64 {\n"
                                                                             "    if (x < 0.5) { return 1; }\n"
                                                                             "    return 0;\n}\n"),
                                                 ("lib", "src/smp_data.cyr")], ("check", frozenset()), []),
    ("the _data.cyr gone", [("unlib", "src/smp_data.cyr"), ("rm", "src/smp_data.cyr")], ("check", frozenset()), []),
    # A bit parameter is judged on its own file's calls, and is none when another file the check reads names its fn
    # (Context.named_outside): here a tier module, then a shared test file, gives it an integer.
    ("a bit parameter its own file's calls give bits", [("write", "src/smpb_shared.cyr", SMPB_SHARED),
                                                        ("lib", "src/smpb_shared.cyr"),
                                                        ("write", "tests/bhava.tcyr", SMPB_NAMED)],
     ("check", frozenset()), []),
    ("a bit parameter a tier module calls", [("rm", "tests/bhava.tcyr"),
                                             ("write", "src/smpt.cyr", "# smpt.cyr\n\n# n as an f64, through bits.\n"
                                                                       "fn bhv_smpt_of(n: i64): f64 {\n"
                                                                       "    var e: f64 = _bhv64_smpb_val(n);\n"
                                                                       "    return e;\n}\n"),
                                             ("lib", "src/smpt.cyr")], ("check", frozenset()),
     ["src/smpb_shared.cyr:5:"]),
    ("a bit parameter a shared test file calls", [("unlib", "src/smpt.cyr"), ("rm", "src/smpt.cyr"),
                                                  ("write", "tests/bhava.tcyr", "# bhava.tcyr\n\n# 7 as an f64.\n"
                                                                                "fn test_smpb(): i64 {\n"
                                                                                "    var e: f64 = _bhv64_smpb_val(7);\n"
                                                                                "    return 0;\n}\n")],
     ("check", frozenset()), ["src/smpb_shared.cyr:5:"]),
    # Every other kind of file the check reads: a shared bench and fuzz harness, a test helper (tests/*.cyr) and a
    # second hand-written shared file.
    ("a bit parameter a shared bench calls", [("rm", "tests/bhava.tcyr"), ("write", "tests/bhava.bcyr", SMPB_CALLER)],
     ("check", frozenset()), ["src/smpb_shared.cyr:5:"]),
    ("a bit parameter a shared fuzz harness calls", [("rm", "tests/bhava.bcyr"),
                                                     ("write", "tests/bhava.fcyr", SMPB_CALLER)],
     ("check", frozenset()), ["src/smpb_shared.cyr:5:"]),
    ("a bit parameter a test helper calls", [("rm", "tests/bhava.fcyr"), ("write", "tests/smpb_help.cyr", SMPB_CALLER)],
     ("check", frozenset()), ["src/smpb_shared.cyr:5:"]),
    ("a bit parameter another shared file calls", [("rm", "tests/smpb_help.cyr"),
                                                   ("write", "src/smpc_shared.cyr", SMPC_SHARED),
                                                   ("lib", "src/smpc_shared.cyr")], ("check", frozenset()),
     ["src/smpb_shared.cyr:5:"]),
    ("the bit parameter's callers gone", [("unlib", "src/smpc_shared.cyr"), ("rm", "src/smpc_shared.cyr"),
                                          ("unlib", "src/smpb_shared.cyr"), ("rm", "src/smpb_shared.cyr")],
     ("check", frozenset()), []),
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
    stopped = False
    # The f64 bundle sections (M12), on the clean tree before the steps: missing until write mode adds them, current
    # after, stale once edited, and their lists the twins of [lib]'s tier modules ([lib.f64]) and both tiers ([lib.dual]).
    write_bytes(os.path.join(base, "cyrius.cyml"), manifest())
    if len(sections_problems(base)) != 1:
        fails.append("the f64 sections: a manifest without them passed --check")
    write(base, quiet=True)
    text = read_text(base, "cyrius.cyml")
    f64 = bundles(base).get("lib.f64", [])
    dual = bundles(base).get("lib.dual", [])
    if sections_problems(base):
        fails.append("the f64 sections: write mode's own sections failed --check")
    if "src/f64/smp.cyr" not in f64 or "src/smp.cyr" in f64 or not {"src/smp.cyr", "src/f64/smp.cyr"} <= set(dual):
        fails.append(f"the f64 sections: [lib.f64] {f64} or [lib.dual] {dual} lists the wrong tier")
    if text.count(BUNDLE_MARK) != 1 or write(base, quiet=True) != 0 or read_text(base, "cyrius.cyml") != text:
        fails.append("the f64 sections: a second write changed the manifest")
    write_bytes(os.path.join(base, "cyrius.cyml"), text + "# an edit\n")
    if len(sections_problems(base)) != 1:
        fails.append("the f64 sections: an edit after the GENERATED line passed --check")
    for d in ("src/f64", "tests/f64"):                # back to the tree the steps start from
        shutil.rmtree(os.path.join(base, d), ignore_errors=True)
    write_bytes(os.path.join(base, "cyrius.cyml"), manifest())
    for what, changes, step, want in TREE_STEPS:
        for c in changes:
            full = os.path.join(base, c[1]) if len(c) > 1 else None
            if c[0] == "gen":
                if write(base, quiet=True) != 0:            # the steps after it read the twins it writes
                    fails.append(f"{what}: write mode failed on the scratch tree; the later steps not run")
                    stopped = True
                    break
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
        if stopped:
            break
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


def feature_sibling(root, feature):
    """The one dependency of a feature in cyrius.cyml's [features] (`psychology = ["bodh"]`), or None."""
    part = read_text(root, "cyrius.cyml").partition("\n[features]\n")[2].partition("\n[")[0]
    m = re.search(rf'^{re.escape(feature)}\s*=\s*\["(\w+)"\]', part, re.M)
    return m.group(1) if m else None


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
    ctx = Context(root, extra_shared=SAMPLE_FILES)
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
    # Each bridge-only bundle (M10) is compiled after the f64 tier with its sibling's bundle, its tier modules' twins
    # included: a binary64-only sibling's one bundle, or a two-tier sibling's f64 bundle (SIBLING_F64_LIB, M12).
    bridges = [(name[4:], feature_sibling(root, name[4:]), paths) for name, paths in hand_bundles(root).items()]
    bridges = [x for x in bridges if x[1] in SIBLINGS]
    in_bridge = {t for t in tiers for _, _, paths in bridges if f"src/{t}.cyr" in paths}
    for t in sorted(tiers - set(in_lib) - in_bridge):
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
    lists = [("f32_tier", f32_list), ("f64_tier", f64_list), ("dual", dual)]
    lists += [(f"f64_{feature}", [f64_of(p) for p in lib] + [SIBLING_F64_LIB.get(sibling, f"lib/{sibling}.cyr")]
               + [f64_of(p) for p in paths]) for feature, sibling, paths in bridges]
    for name, includes in lists:
        status = max(status, compile_one(root, name, includes))
    if status:
        return status
    print(f"gen_f64 --build: ok, both tiers, [lib.dual] and {len(bridges)} f64 bridge bundle(s) compile warning-free "
          f"({len(in_lib) + len(in_bridge)} of {len(tiers)} tier modules and the sample, {len(lib)} files in [lib])")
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
