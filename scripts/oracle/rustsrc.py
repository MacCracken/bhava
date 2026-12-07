"""The functional spec, read as text: bhava 2.1.0's Rust source (rust-old/src), parsed for the generators.

    python3 -I -B scripts/oracle/rustsrc.py                  # the self-test (also --self-test)
    python3 -I -B scripts/oracle/rustsrc.py --report .       # what the readers find in the spec

Nothing here compiles or runs Rust (ADR 008). The readers are sharira 2.1.1's scripts/oracle/rustsrc.py (jantu's,
mastishk's and rasayan 2.0.1's validate.py before it), adapted to bhava's spec (the survey of M0 part 2a):

- **Modules are named by their path under src**, the directory kept: `mood/types`, `traits/kind`. A directory's
  `mod.rs` is its module (`mood/mod.rs` → `mood`, `traits/mod.rs` → `traits`), whose library part is wiring only.
  `mood/tests.rs` is a test file, not a module. `lib.rs` is read only for the module and feature wiring
  (`lib_wiring`). Items live in full-path namespaces (`mood::types::…`, `aesthetic::…`, `belief::…`), so the two
  `TRAIT_PRESSURE_COEFF`s and the three fn-local `CLASSIFIER`s stay distinct.
- **The library part** of a file ends at its test module: a column-0 `#[cfg(test)]` followed by `mod tests` (a block,
  or `mod tests;` in mood/mod.rs). Every bhava file's test module is its last item (checked).
- **Comments are stripped by a lexer** that knows strings, raw strings, byte strings, char literals and lifetimes, so
  a `//` or `/*` inside a literal is never touched; nested block comments keep their newlines (line numbers hold). A
  second view (`module_code`) blanks every string and char literal's contents, so no scan finds code inside a
  literal (error.rs:13's `-1.0..=1.0` is text, not two literals).
- **Constants.** All 63 const items of the library code (no statics) are scanned into module, `impl <Type>` or
  `fn <name>` scope and classified: scalar `f32` / `f64` / `integer` (generated at M0, `src/constants.cyr`), and
  `table`, `newtype` (`Self(..)`), `assert` (`const _: () = assert!(…)`), `duration` (`Duration::from_secs`) and
  `classifier` (`ThresholdClassifier::new`), each with the milestone that generates it. A scalar's value is per tier
  (D1): an `f32` const in the f32 tier is the nearest binary32 of its decimal text, as rustc rounds it (never
  through binary64), with each operation between constants rounded to binary32; in the f64 tier the nearest binary64
  of the same text. An `f64` const (an f64 island: rhythm's MIN_PERIOD) is binary64 in both tiers. Integers are exact
  (`64 * 1024`).
- **Float literals**: every float literal of the library code, suffixed (`5.0f32`, `0.0_f32`, `2.0f64`), with
  separators (`80_000.0`), as a method receiver (`5.0f32.ln()`, `2.0f64.powf(..)`) or a range bound (`(0.0..24.0)`),
  never a digit inside a string; and the literal check that each rounds to the same binary32 directly and through
  binary64 (port plan §6.1's double-rounding branch point, probe P1-39, I/2026-11-12-no-f32-decimal-parse: a typed f32
  global and `f32_from(<literal>)` round through binary64).
- **Clamps**: every `.clamp(lo, hi)` call, its bounds read as literals where they are (suffixed literals included),
  with its site, for gen.py's math rows.
- **Core constants**: the `f32::` / `f64::` constants and `consts::` values the library code names, each with Rust
  core's own decimal text (or bit pattern, for NaN and the infinities) and its value per tier.

rustfmt's layout is assumed where noted, and every reader fails loudly (ValueError) on a shape it does not model, so a
change in the spec cannot pass silently.

Interface (gen.py's and the other tools'):

    ROOT, SPEC                    the repo root and rust-old/src; set_root(root) re-points both (and clears caches)
    decimal_to(text, width)       the nearest binary32 (32) or binary64 (64) of a decimal text, ties to even, through
                                  MPFR's mpfr_strtofr (mpfr_ref.from_decimal: rustc's literal rounding); a Python
                                  float
    f32(x), bits(x), bits32(x)    mpfr_ref's rounding; the bit patterns of a non-NaN value

  layout
    modules()                     library module names in path order ('active_hours', …, 'mood', 'mood/baseline', …)
    module_file(m), module_relpath(m)   the .rs file ('mood' → rust-old/src/mood/mod.rs) and its path under src
    module_kind(m)                'library', 'wiring' (mood, traits: mod.rs) or 'macro' (macros)
    modpath(m)                    the Rust path of the module ('mood/types' → 'mood::types')
    public_module(m)              the path its pub items are reached by ('mood/types' → 'mood': private submodules
                                  re-exported by mod.rs; 'macros' → None)
    milestone(m)                  the port milestone that ports it ('M1a' … 'M10'; plan §4.1)
    rust_text(m)                  the raw file text (UTF-8)
    library_part(text)            the text up to the test module
    strip_comments(src)           comments removed, literals intact, newlines kept
    mask_literals(src)            the comment-free text with literal contents blanked (same length, newlines kept)
    module_src(m), module_code(m) a module's library part: comment-free / with literals blanked (cached)
    lib_wiring()                  lib.rs: {'mods': [{'name', 'vis', 'gate', 'macro_use'}], 'uses': [text],
                                  'crate_attrs': [text]}
    module_gate(m)                its lib.rs cfg predicate, normalized ('feature = "mood"', 'all(feature = "mood",
                                  feature = "traits")'), or None when ungated
    cargo_features()              rust-old/Cargo.toml's [features]: {name: [entries]}
    feature_closure(names)        the features enabled by names (implications followed; `dep:` entries dropped)
    cfg_holds(pred, features)     a cfg predicate (feature = "x", all, any, not, test) under a feature set

  constants
    scan_items(m)                 every const / static item of a module, in source order (dicts, below)
    all_items()                   every item of the library code, in module order (classified)
    CONST_CLASSES, SCALAR_CLASSES the classes; the three generated at M0
    scalar_items()                the items of SCALAR_CLASSES
    eval_const(expr, env, width)  an initializer of literals, names, unary minus and `* / + -`, in one format
    const_values(width)           {path: value} of every scalar item in a tier (32 or 64): floats at their own
                                  type's precision (item_tier), integers exact
    item_tier(item, width)        64 for an f64 item, else width
    newtype_values(width)         {path: value} of the `Self(lit)` newtype consts, at their field type's precision
    table_elements(item)          the top-level element texts of a table const
    check_asserts()               [(path, holds)] of the `const _: () = assert!(X::ALL.len() == X::COUNT)` items
    doc_comment(m, line)          (doc lines, plain-comment lines) above the item at that line
    upper_snake(name), cyr_base(item), cyr_name(item, width)
                                  generated names: 'TraitKind' → 'TRAIT_KIND'; 'traits::kind::TraitKind::COUNT' →
                                  'TRAITS_KIND_TRAIT_KIND_COUNT'; with 'BHV_' (an f32 at width 32, an integer) or
                                  'BHV64_' (an f32 at width 64, an f64) in front

    An item is a dict:
      path        '<modpath>[::<inline mod>]…[::<Type or fn>]::<NAME>' ('mood::memory::DEFAULT_MEMORY_CAPACITY',
                  'traits::kind::TraitKind::COUNT', 'belief::coherence::N_KINDS'); a repeated path gets '#2', '#3'
                  (only zodiac's two `const _`)
      module, mods ('mood/memory'; inline mod names, outer first), name, ty (whitespace-normalized), expr
      (whitespace-normalized initializer), src (its exact text), vis ('pub', 'pub(crate)', 'pub(super)' or
      'private'), pub (vis == 'pub'), static, scope ('module', 'impl <Type>' or 'fn <name>'), impl (the enclosing
      impl's type, also for a fn-local item, or None), fn (the enclosing fn or None), line (1-based), gate
      (module_gate), doc and comment (lists of lines), class (CONST_CLASSES), milestone ('M0' for a scalar,
      generated at M0; else the module's), and per class: newtype {'newtype', 'inner', 'inner_ty'}, table
      {'element', 'shape' ('slice' or 'array'), 'len'}, assert {'refs'}, duration {'secs'}, classifier
      {'label_ty', 'thresholds' [(text, label)], 'default'}

  literals (the literal check: port plan §6.1, P1-39)
    float_literals()              [Lit] of the library code in module order: module, line, raw ('0.0_f32'), text
                                  (suffix and separators removed: '0.0'), suffix ('f32', 'f64' or None), sep (a
                                  digit separator), receiver (a method is called on it), range (a `..` bound)
    literal_texts()               the distinct texts, sorted
    double_rounding_literals()    [(text, direct bits, via-binary64 bits)] of the texts whose binary32 differs
                                  through binary64 (the literal check; empty for bhava 2.1.0)

  clamps
    clamp_calls()                 every `.clamp(` call: {module, line, fn, impl, args [text, text], lo, hi (each
                                  {'text' ('-1.0', '2'), 'kind' ('float' or 'int'), 'suffix'} or None when not a
                                  literal), literal (both bounds literals), kind ('float', 'int' or None)}
    clamp_pairs()                 {(lo text, hi text, kind): [(module, line, fn)]} of the literal calls, most
                                  frequent first
                                  `kind` is the literals' kind. The receiver's precision (f32 or f64) is not read: it
                                  needs type inference (a bodh or sangha call's result, a local's type), so a pair
                                  used at both precisions is one key ((0.0, 1.0): 82 f32 and 15 f64 sites in 2.1.0),
                                  and gen.py runs every float pair at both widths, as sharira's does

  core constants
    CORE_CONSTS                   {(width, NAME): (decimal text or None, bit pattern or None, doc)}: Rust 1.100
                                  core's constants (its decimal texts; NaN and the infinities as bit patterns)
    core_constants()              [{'rust' ('f32::EPSILON'), 'path' ('core::f32::EPSILON'), 'width', 'name', 'doc',
                                  'sites' [(module, line)], 'tiers' ((32, 64) for an f32 const, (64,) for an f64),
                                  'bits' {tier: pattern}, 'value' {tier: float, None for a NaN}, 'cyr_base'
                                  ('CORE_EPSILON')}]: an f32 const's f64-tier value is the f64 const of the same name
                                  (the f64 tier's types are f64; sharira's CORE_CONSTS rule), so `BHV64_CORE_MAX` is
                                  both f32::MAX's twin and f64::MAX
    core_int_constants()          {'i64::MAX': {'value', 'sites'}}

  other readers (sharira's, for the module milestones)
    matching(text, at), split_top(text, sep=",", angles=False), block(src, head), fn_body(src, name),
    struct_fields(body), struct_names(src, ty), default_fields(src, ty, names)

  float text (D6, D10)
    shortest(x), positional(d, k, int_suffix), positional_literal(x), shortest_digits(x, width, tie_even),
    json_float(x, width), display_float(x, width)

  checks
    report()                      the --report text (lines): const items by class (63, 25 pub), every non-scalar
                                  item, the scalar consts' values per tier and generated names, the newtype values,
                                  the compile-time asserts, the float literals by form, the literal check, the
                                  clamp pairs with counts, the non-literal clamps, the core constants
    SPEC_FACTS, self_test()       the spec's counts the self-test holds the readers to (bhava 2.1.0)
"""
import ast
import collections
import math
import pathlib
import re
import struct
import sys

HERE = pathlib.Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import mpfr_ref  # noqa: E402

ROOT = HERE.parents[1]
SPEC = ROOT / "rust-old" / "src"
_CACHE = {}


def set_root(root):
    """Read the spec under another repo root (its rust-old/src and rust-old/Cargo.toml)."""
    global ROOT, SPEC
    ROOT = pathlib.Path(root).resolve()
    SPEC = ROOT / "rust-old" / "src"
    _CACHE.clear()


def _cached(key, make):
    if key not in _CACHE:
        _CACHE[key] = make()
    return _CACHE[key]


f32 = mpfr_ref.f32


def bits(x):
    return struct.unpack("<Q", struct.pack("<d", x))[0]


def bits32(x):
    return struct.unpack("<I", struct.pack("<f", x))[0]


def decimal_to(text, width):
    """The nearest binary32 (width 32) or binary64 (64) of a decimal text, ties to even, as rustc rounds a literal (no
    digit separators or suffix: pass the text alone). MPFR's mpfr_strtofr (mpfr_ref.from_decimal) returns the ternary
    value mpfr_subnormalize needs to round a subnormal text once."""
    if width not in (32, 64):
        raise ValueError(f"decimal_to: width {width}")
    return mpfr_ref.from_decimal(text, mpfr_ref._F32 if width == 32 else mpfr_ref._F64)


# ── layout: modules, files, milestones ──

TEST_FILES = ("mood/tests",)          # whole-file test modules (`#[cfg(test)] mod tests;` in mood/mod.rs)
WIRING_FILES = ("lib",)               # read by lib_wiring only

# Port plan §4.1: the milestone that ports each module.
MILESTONES = {
    "M1a": ("types", "curves", "error", "macros"),
    "M2": ("traits", "traits/kind", "traits/profile", "traits/ocean", "traits/descriptions"),
    "M3": ("mood", "mood/types", "mood/baseline", "mood/memory", "mood/history", "mood/prompt", "mood/contagion",
           "mood/plutchik", "mood/damping", "mood/triggers"),
    "M4": ("archetype", "spirit", "presets", "sentiment", "monitor", "ai"),
    "M5": ("relationship", "appraisal", "stress", "regulation", "growth", "rhythm", "microexpr", "affective",
           "proximity", "reasoning", "eq", "display_rules"),
    "M6": ("energy", "circadian", "flow", "salience", "actr", "preference", "active_hours", "environment"),
    "M7": ("belief", "intuition", "aesthetic"),
    "M8": ("zodiac",),
    "M9": ("store", "storage"),
    "M10": ("psychology", "sociology", "physiology", "microbiology", "atomic_time", "neuroscience", "compat"),
}
_MILESTONE_OF = {m: ms for ms, mods in MILESTONES.items() for m in mods}


def _source_files():
    """Every .rs file under src, as a path without the suffix ('mood/mod'), in path order."""
    return sorted(p.relative_to(SPEC).with_suffix("").as_posix() for p in SPEC.rglob("*.rs"))


def _module_of_file(rel):
    return rel[: -len("/mod")] if rel.endswith("/mod") else rel


def modules():
    """The spec's library modules, by name, in path order (lib.rs and the test file mood/tests.rs left out)."""
    return _cached("modules", lambda: sorted(_module_of_file(r) for r in _source_files()
                                             if r not in WIRING_FILES and r not in TEST_FILES))


def module_file(module):
    p = SPEC / f"{module}.rs"
    if p.is_file():
        return p
    p = SPEC / module / "mod.rs"
    if p.is_file():
        return p
    raise ValueError(f"no file for module {module!r}")


def module_relpath(module):
    """The module's file under src ('mood' → 'mood/mod.rs')."""
    return module_file(module).relative_to(SPEC).as_posix()


def module_kind(module):
    """'wiring' for a directory's mod.rs (its library part is `mod` and `pub use` only), 'macro' for macros.rs,
    'library' for the rest."""
    if module_file(module).name == "mod.rs":
        return "wiring"
    if module == "macros":
        return "macro"
    return "library"


def modpath(module):
    return module.replace("/", "::")


def milestone(module):
    if module not in _MILESTONE_OF:
        raise ValueError(f"module {module!r} has no milestone")
    return _MILESTONE_OF[module]


def rust_text(module):
    return _cached(("text", module), lambda: module_file(module).read_text(encoding="utf-8"))


_TEST_MOD = re.compile(r"\n#\[cfg\(test\)\][ \t]*\n[ \t]*mod tests\b")


def library_part(text):
    """A Rust source file up to its test module: a column-0 `#[cfg(test)]` line followed by `mod tests` (a block, or
    `mod tests;`). Not the first `#[cfg(test)]`, which may gate a `use` (sharira's ik.rs)."""
    m = _TEST_MOD.search(text)
    return text if m is None else text[: m.start() + 1]


def _test_module_tail(module):
    """What follows the test module of a file (empty when it is the last item), or None without one."""
    code = mask_literals(strip_comments(rust_text(module)))
    m = _TEST_MOD.search(code)
    if m is None:
        return None
    rest = code[m.end():]
    k = len(rest) - len(rest.lstrip(" \t\n"))
    if rest[k] == ";":
        return rest[k + 1:].strip()
    if rest[k] != "{":
        raise ValueError(f"{module}: `mod tests` followed by {rest[k]!r}")
    at = m.end() + k
    return code[matching(code, at) + 1:].strip()


# ── the lexer: comments and literals ──

_RAW_START = re.compile(r'b?r(#*)"')


def _blank(text):
    return re.sub(r"[^\n]", " ", text)


def _scan(src):
    """(stripped, masked): src without its comments (a block comment's newlines kept, so line numbers hold), and the
    same text with every string and char literal's contents blanked (newlines kept); both the same length."""
    keep, mask = [], []
    i, n = 0, len(src)
    while i < n:
        c = src[i]
        if c == "/" and src.startswith("//", i):
            j = src.find("\n", i)
            i = n if j < 0 else j
            continue
        if c == "/" and src.startswith("/*", i):
            depth, j = 1, i + 2
            while depth:
                if j >= n:
                    raise ValueError("unterminated block comment")
                if src.startswith("/*", j):
                    depth, j = depth + 1, j + 2
                elif src.startswith("*/", j):
                    depth, j = depth - 1, j + 2
                else:
                    j += 1
            nl = "\n" * src.count("\n", i, j)
            keep.append(nl)
            mask.append(nl)
            i = j
            continue
        if c in "br" and not (i > 0 and (src[i - 1].isalnum() or src[i - 1] == "_")):
            m = _RAW_START.match(src, i)
            if m:
                close = '"' + m.group(1)
                j = src.find(close, m.end())
                if j < 0:
                    raise ValueError("unterminated raw string")
                keep.append(src[i:j + len(close)])
                mask.append(m.group(0) + _blank(src[m.end():j]) + close)
                i = j + len(close)
                continue
        if c == '"':
            j = i + 1
            while j < n and src[j] != '"':
                j += 2 if src[j] == "\\" else 1
            if j >= n:
                raise ValueError("unterminated string")
            keep.append(src[i:j + 1])
            mask.append('"' + _blank(src[i + 1:j]) + '"')
            i = j + 1
            continue
        if c == "'" and i + 2 < n and (src[i + 1] == "\\" or src[i + 2] == "'"):
            j = src.index("'", i + 3) if src[i + 1] == "\\" else i + 2
            keep.append(src[i:j + 1])
            mask.append("'" + " " * (j - i - 1) + "'")
            i = j + 1
            continue
        keep.append(c)
        mask.append(c)
        i += 1
    return "".join(keep), "".join(mask)


def strip_comments(src):
    """The source with every comment removed (`//`, `///`, `//!`, nested `/* */`), strings, raw strings and char
    literals kept intact, every newline kept."""
    return _scan(src)[0]


def mask_literals(src):
    """src (comments already stripped, or not) with every string and char literal's contents blanked: the same length
    and lines, so offsets agree with strip_comments(src)."""
    return _scan(src)[1]


def module_src(module):
    """A module's library part, comments stripped (literals intact)."""
    return _cached(("scan", module), lambda: _scan(library_part(rust_text(module))))[0]


def module_code(module):
    """A module's library part, comments stripped and literal contents blanked (offsets agree with module_src)."""
    return _cached(("scan", module), lambda: _scan(library_part(rust_text(module))))[1]


def matching(text, at):
    """The index of the bracket closing the one at `at`, skipping string literals (pass masked text where char
    literals may hold a bracket)."""
    depth, i = 0, at
    while i < len(text):
        c = text[i]
        if c == '"':
            i += 1
            while text[i] != '"':
                i += 2 if text[i] == "\\" else 1
        elif c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    raise ValueError("unbalanced bracket")


def split_top(text, sep=",", angles=False):
    """text split at each `sep` outside brackets (and `<>` with angles, for a type), strings and char literals, each
    part stripped; a trailing empty part (a trailing comma) dropped."""
    code = mask_literals(text)
    opens, closes = ("([{<", ")]}>") if angles else ("([{", ")]}")
    parts, depth, start = [], 0, 0
    for k, c in enumerate(code):
        if c in opens:
            depth += 1
        elif c in closes:
            depth -= 1
        elif c == sep and depth == 0:
            parts.append(text[start:k].strip())
            start = k + 1
    parts.append(text[start:].strip())
    if parts and parts[-1] == "":
        parts.pop()
    return parts


# ── lib.rs and Cargo.toml: the module and feature wiring ──

def _norm_pred(text):
    """A cfg predicate with its whitespace normalized: `all(\\n feature = "a",\\n)` → `all(feature = "a")`."""
    t = " ".join(text.split())
    t = re.sub(r"\(\s+", "(", t)
    return re.sub(r",?\s*\)", ")", t)


def lib_wiring():
    """lib.rs's library part, read as wiring: every `mod` (with its visibility, its cfg predicate and #[macro_use]),
    every `use`, and the crate attributes. Anything else in it is refused."""
    def make():
        src = strip_comments(library_part((SPEC / "lib.rs").read_text(encoding="utf-8")))
        code = mask_literals(src)
        out = {"mods": [], "uses": [], "crate_attrs": []}
        attrs, pos = [], 0
        while True:
            while pos < len(code) and code[pos].isspace():
                pos += 1
            if pos >= len(code):
                break
            if code.startswith("#![", pos):
                end = matching(code, pos + 2)
                out["crate_attrs"].append(src[pos:end + 1])
                pos = end + 1
                continue
            if code.startswith("#[", pos):
                end = matching(code, pos + 1)
                attrs.append(src[pos + 2:end])
                pos = end + 1
                continue
            m = re.compile(r"(pub(?:\([^)]*\))?\s+)?mod\s+(\w+)\s*;").match(code, pos)
            if m:
                gate, macro_use = None, False
                for a in attrs:
                    if a.strip() == "macro_use":
                        macro_use = True
                    elif re.fullmatch(r"cfg\((.*)\)", a.strip(), re.S):
                        if gate is not None:
                            raise ValueError(f"lib.rs: two cfgs on mod {m.group(2)}")
                        gate = _norm_pred(re.fullmatch(r"cfg\((.*)\)", a.strip(), re.S).group(1))
                    else:
                        raise ValueError(f"lib.rs: attribute #[{a}] on mod {m.group(2)}")
                vis = (m.group(1) or "").strip() or "private"
                out["mods"].append({"name": m.group(2), "vis": vis, "gate": gate, "macro_use": macro_use})
                attrs, pos = [], m.end()
                continue
            m = re.compile(r"(?:pub\s+)?use\s+[^;]+;").match(code, pos)
            if m:
                out["uses"].append(("".join(f"#[{a}] " for a in attrs)) + " ".join(src[m.start():m.end()].split()))
                attrs, pos = [], m.end()
                continue
            raise ValueError(f"lib.rs: unmodelled wiring at {code[pos:pos + 40]!r}")
        return out
    return _cached("lib_wiring", make)


def module_gate(module):
    """The lib.rs cfg predicate of a module's top-level `mod` (normalized), or None when it is ungated."""
    top = module.split("/")[0]
    hits = [m for m in lib_wiring()["mods"] if m["name"] == top]
    if len(hits) != 1:
        raise ValueError(f"lib.rs declares {top!r} {len(hits)} times")
    return hits[0]["gate"]


def public_module(module):
    """The Rust path a module's pub items are reached by: the module itself when every `mod` on its path is pub, else
    the nearest pub ancestor that re-exports it (mood/mod.rs and traits/mod.rs declare their submodules private and
    `pub use` them); None for a private top-level module (macros)."""
    parts = module.split("/")
    top = [m for m in lib_wiring()["mods"] if m["name"] == parts[0]][0]
    if top["vis"] != "pub":
        return None
    path = parts[0]
    for k in range(1, len(parts)):
        parent = "/".join(parts[:k])
        code = module_code(parent)
        if re.search(rf"(?m)^\s*pub\s+mod\s+{re.escape(parts[k])}\s*;", code):
            path += "::" + parts[k]
        elif re.search(rf"(?m)^\s*mod\s+{re.escape(parts[k])}\s*;", code):
            return path.replace("/", "::")
        else:
            raise ValueError(f"{parent} does not declare mod {parts[k]}")
    return path.replace("/", "::")


def cargo_features():
    """rust-old/Cargo.toml's [features]: {name: [entries]} (`dep:x` entries kept as written)."""
    def make():
        text = (SPEC.parent / "Cargo.toml").read_text(encoding="utf-8")
        m = re.search(r"(?ms)^\[features\]\s*$(.*?)(?=^\[)", text + "\n[end]")
        if not m:
            raise ValueError("Cargo.toml has no [features]")
        out = {}
        for name, body in re.findall(r"(?ms)^([\w-]+)\s*=\s*\[(.*?)\]", m.group(1)):
            out[name] = re.findall(r'"([^"]+)"', body)
        return out
    return _cached("features", make)


def feature_closure(names):
    """The set of features enabled by `names`, every implication followed (`default` only when named; `dep:` and
    `crate/feature` entries are dependencies, not features, and are dropped)."""
    feats, out, stack = cargo_features(), set(), list(names)
    while stack:
        f = stack.pop()
        if f in out:
            continue
        if f not in feats:
            raise ValueError(f"no feature {f!r}")
        out.add(f)
        for e in feats[f]:
            if e.startswith("dep:") or "/" in e:
                continue
            if e in feats:
                stack.append(e)
    return out


def cfg_holds(pred, features):
    """Whether a cfg predicate holds under a set of enabled features: `feature = "x"`, `all(..)`, `any(..)`,
    `not(..)`, and `test` (false: the library part)."""
    p = pred.strip()
    m = re.fullmatch(r'feature\s*=\s*"([^"]+)"', p)
    if m:
        return m.group(1) in features
    if p == "test":
        return False
    m = re.fullmatch(r"(all|any|not)\s*\((.*)\)", p, re.S)
    if not m:
        raise ValueError(f"cfg predicate {pred!r} is not modelled")
    args = split_top(m.group(2))
    if m.group(1) == "not":
        if len(args) != 1:
            raise ValueError(f"not() takes one predicate: {pred!r}")
        return not cfg_holds(args[0], features)
    vals = [cfg_holds(a, features) for a in args]
    return all(vals) if m.group(1) == "all" else any(vals)


# ── blocks and scopes ──

_HDR_PREFIX = r"^(?:#\[[^\]]*\]\s*)*(?:pub(?:\([^)]*\))?\s+)?"
_HDR_IMPL = re.compile(_HDR_PREFIX + r"(?:unsafe\s+)?impl\b(.*)$", re.S)
_HDR_MOD = re.compile(_HDR_PREFIX + r"mod\s+(\w+)$", re.S)
_HDR_TRAIT = re.compile(_HDR_PREFIX + r"(?:unsafe\s+)?trait\s+(\w+)", re.S)
_HDR_FN = re.compile(r"\bfn\s+(\w+)\s*[<(]")


def _impl_type(rest):
    """The self type's name of an impl header's text after `impl`: generics, a trait and a where clause skipped."""
    t = rest.strip()
    if t.startswith("<"):
        depth = 0
        for k, c in enumerate(t):
            depth += c == "<"
            depth -= c == ">"
            if depth == 0:
                t = t[k + 1:]
                break
    t = re.split(r"\bwhere\b", t)[0]
    parts = re.split(r"\bfor\b", t)
    t = parts[-1] if len(parts) > 1 else t
    m = re.match(r"\s*(?:&\s*(?:'\w+\s+)?)?(?:mut\s+)?(?:::)?((?:\w+::)*(\$?\w+))", t)
    if not m:
        raise ValueError(f"impl header {rest!r} is not modelled")
    return m.group(2)


def _classify_header(header):
    m = _HDR_IMPL.match(header)
    if m:
        return "impl", _impl_type(m.group(1))
    m = _HDR_MOD.match(header)
    if m:
        return "mod", m.group(1)
    m = _HDR_TRAIT.match(header)
    if m:
        return "trait", m.group(1)
    m = _HDR_FN.search(header)
    if m:
        return "fn", m.group(1)
    return "other", None


def _blocks(code):
    """[(open, close, kind, name)] of every `{ … }` of masked code, kind 'impl', 'mod', 'trait', 'fn' or 'other', from
    the text since the last `;`, `{` or `}` (the header)."""
    out, stack, start = [], [], 0
    for k, c in enumerate(code):
        if c == "{":
            kind, name = _classify_header(code[start:k].strip())
            stack.append((k, kind, name))
            start = k + 1
        elif c == "}":
            if not stack:
                raise ValueError("unbalanced braces")
            o, kind, name = stack.pop()
            out.append((o, k, kind, name))
            start = k + 1
        elif c == ";":
            start = k + 1
    if stack:
        raise ValueError("unbalanced braces")
    return sorted(out)


def _scope_at(blocks, pos):
    """(mods, impl, fn) enclosing a position: the inline mods outer first, the innermost impl and fn."""
    mods, impl, fn = [], None, None
    for o, c, kind, name in blocks:
        if o < pos < c:
            if kind == "mod":
                mods.append(name)
            elif kind == "impl":
                impl = name
            elif kind == "fn":
                fn = name
            elif kind == "trait":
                raise ValueError(f"an item inside trait {name} is not modelled")
    return mods, impl, fn


# ── const and static items ──

ITEM = re.compile(r"^([ \t]*)((?:pub(?:\([^)]*\))?[ \t]+)?)(const|static)[ \t]+(?:mut[ \t]+)?(\w+)[ \t]*:(?!:)", re.M)
CONST_CLASSES = ("f32", "f64", "integer", "table", "newtype", "assert", "duration", "classifier")
SCALAR_CLASSES = ("f32", "f64", "integer")
INT_TYPES = ("usize", "u64", "u32", "u16", "u8", "isize", "i64", "i32", "i16", "i8")
FLOAT_TYPES = ("f32", "f64")
INT_MAX = {"u8": 2**8 - 1, "u16": 2**16 - 1, "u32": 2**32 - 1, "u64": 2**64 - 1, "usize": 2**64 - 1,
           "i8": 2**7 - 1, "i16": 2**15 - 1, "i32": 2**31 - 1, "i64": 2**63 - 1, "isize": 2**63 - 1}


def _item_extent(code, at):
    """(eq, semi) of an item whose type starts at `at`: the `=` after its type and the `;` ending its initializer,
    each at bracket depth 0."""
    i, depth = at, 0
    while not (depth == 0 and code[i] == "="):
        if code.startswith("->", i):
            i += 2
            continue
        depth += code[i] in "([{<"
        depth -= code[i] in ")]}>"
        i += 1
    j, depth = i + 1, 0
    while not (depth == 0 and code[j] == ";"):
        depth += code[j] in "([{"
        depth -= code[j] in ")]}"
        j += 1
    return i, j


def doc_comment(module, line):
    """(doc, comment) of the item at `line` (1-based): its `///` lines and the plain `//` lines among them, each
    without its marker and one leading space, in order. Walking up, blank lines and attributes (a multi-line one
    included) are skipped, as rustdoc attaches across them; any other line ends the walk."""
    lines = rust_text(module).split("\n")
    docs, comments, k = [], [], line - 2
    while k >= 0:
        s = lines[k].strip()
        if not s:
            k -= 1
        elif s.startswith("///") and not s.startswith("////"):
            rest = s[3:]
            docs.append(rest[1:] if rest.startswith(" ") else rest)
            k -= 1
        elif s.startswith("//!"):
            break
        elif s.startswith("//"):
            rest = s[2:]
            comments.append(rest[1:] if rest.startswith(" ") else rest)
            k -= 1
        elif s.startswith("#[") and s.endswith("]") and s.count("[") == s.count("]"):
            k -= 1
        elif s.endswith("]"):
            h = k
            while h >= 0 and not lines[h].strip().startswith("#["):
                h -= 1
            text = "\n".join(lines[h:k + 1]) if h >= 0 else ""
            if not text.strip().startswith("#[") or text.count("[") != text.count("]"):
                break
            k = h - 1
        else:
            break
    return docs[::-1], comments[::-1]


def scan_items(module):
    """Every const / static item of a module's library part, in source order (see the module docstring)."""
    def make():
        src, code = module_src(module), module_code(module)
        blocks = _blocks(code)
        items, seen = [], {}
        for m in ITEM.finditer(code):
            name = m.group(4)
            eq, semi = _item_extent(code, m.end())
            ty = " ".join(src[m.end():eq].split())
            expr_src = src[eq + 1:semi].strip()
            mods, impl, fn = _scope_at(blocks, m.start(3))
            if fn:
                scope, owner = f"fn {fn}", fn
            elif impl:
                scope, owner = f"impl {impl}", impl
            else:
                scope, owner = "module", None
            segs = [modpath(module)] + mods + ([owner] if owner else []) + [name]
            base = "::".join(segs)
            seen[base] = seen.get(base, 0) + 1
            line = code.count("\n", 0, m.start()) + 1
            vis = m.group(2).strip() or "private"
            doc, comment = doc_comment(module, line)
            items.append({
                "path": base if seen[base] == 1 else f"{base}#{seen[base]}", "module": module, "mods": mods,
                "name": name, "ty": ty, "expr": " ".join(expr_src.split()), "src": expr_src, "vis": vis,
                "pub": vis == "pub", "static": m.group(3) == "static", "scope": scope, "impl": impl, "fn": fn,
                "line": line, "gate": module_gate(module), "doc": doc, "comment": comment,
            })
        for it in items:
            _classify(it)
        return items
    return _cached(("items", module), make)


def _classify(it):
    """Sets an item's class, milestone and class fields; refuses a shape no class models."""
    ty, expr, name = it["ty"], it["expr"], it["name"]
    if it["static"]:
        raise ValueError(f"{it['path']}: a static is not modelled (bhava 2.1.0 has none)")
    if ty in FLOAT_TYPES:
        cls = ty
    elif ty in INT_TYPES:
        cls = "integer"
    elif ty == "Self" and re.fullmatch(r"Self\((.+)\)", expr) and it["impl"] and it["scope"].startswith("impl "):
        cls = "newtype"
        it["newtype"] = it["impl"]
        it["inner"] = re.fullmatch(r"Self\((.+)\)", expr).group(1).strip()
        sm = re.search(rf"\bstruct\s+{re.escape(it['impl'])}\s*\(\s*(?:pub(?:\([^)]*\))?\s+)?(\w+)\s*\)\s*;",
                       module_code(it["module"]))
        if not sm:
            raise ValueError(f"{it['path']}: no tuple struct {it['impl']}(T)")
        it["inner_ty"] = sm.group(1)
    elif name == "_" and ty == "()" and re.fullmatch(r"assert!\((.*)\)", expr):
        cls = "assert"
        it["refs"] = [f"{a}::{b}" for a, b in re.findall(r"\b([A-Z]\w*)::([A-Z_][A-Z0-9_]*)\b", expr)]
    elif ty in ("Duration", "std::time::Duration", "core::time::Duration") and \
            re.fullmatch(r"(?:std::time::)?Duration::from_secs\((\d+)\)", expr):
        cls = "duration"
        it["secs"] = int(re.fullmatch(r"(?:std::time::)?Duration::from_secs\((\d+)\)", expr).group(1))
    elif re.match(r"ThresholdClassifier(?:::<[^>]*>)?::new\(", expr):
        cls = "classifier"
        it["label_ty"] = (re.fullmatch(r"ThresholdClassifier<(\w+)>", ty) or [None, None])[1]
        call = it["src"][it["src"].index("(") : matching(mask_literals(it["src"]), it["src"].index("(")) + 1]
        args = split_top(call[1:-1])
        if len(args) != 2 or not args[0].startswith("&["):
            raise ValueError(f"{it['path']}: ThresholdClassifier::new(..) is not (&[..], default)")
        pairs = []
        for e in split_top(args[0][2:-1]):
            pe = split_top(e.strip()[1:-1])
            if len(pe) != 2:
                raise ValueError(f"{it['path']}: classifier entry {e!r}")
            pairs.append((pe[0], pe[1]))
        it["thresholds"], it["default"] = pairs, args[1]
    elif (ty.startswith("&") and "[" in ty) or ty.startswith("["):
        cls = "table"
        sm = re.fullmatch(r"&(?:'\w+\s*)?\[(.*)\]", ty)
        am = re.fullmatch(r"\[(.*);\s*(\w+)\]", ty)
        if sm:
            it["shape"], it["element"] = "slice", sm.group(1).strip()
            if not expr.startswith("&["):
                raise ValueError(f"{it['path']}: a slice const that is not `&[..]`")
        elif am:
            it["shape"], it["element"] = "array", am.group(1).strip()
            if not expr.startswith("["):
                raise ValueError(f"{it['path']}: an array const that is not `[..]`")
        else:
            raise ValueError(f"{it['path']}: table type {ty} is not modelled")
        it["len"] = len(table_elements(it))
        if it["shape"] == "array" and am.group(2).isdigit() and int(am.group(2)) != it["len"]:
            raise ValueError(f"{it['path']}: [{it['element']}; {am.group(2)}] holds {it['len']}")
    else:
        raise ValueError(f"{it['path']}: const of type {ty} = {expr} is not a class this reader models")
    it["class"] = cls
    it["milestone"] = "M0" if cls in SCALAR_CLASSES else milestone(it["module"])


def table_elements(item):
    """The top-level element texts of a table const (`&[a, b]` or `[a, b]`), whitespace-normalized."""
    s = item["src"]
    at = s.index("[")
    inner = s[at + 1:matching(mask_literals(s), at)]
    return [" ".join(e.split()) for e in split_top(inner)]


def all_items():
    """Every const / static item of the spec's library code, in module order."""
    return _cached("all_items", lambda: [it for mod in modules() for it in scan_items(mod)])


def scalar_items():
    """The items generated at M0 (classes f32, f64 and integer), in module order."""
    return [it for it in all_items() if it["class"] in SCALAR_CLASSES]


def check_asserts():
    """[(path, holds)] of each `const _: () = assert!(X::ALL.len() == X::COUNT)`: the ALL table's length against the
    COUNT const, as rustc would check it."""
    items = all_items()
    out = []
    for it in items:
        if it["class"] != "assert":
            continue
        m = re.fullmatch(r"assert!\((\w+)::(\w+)\.len\(\) == (\w+)::(\w+)\)", it["expr"])
        if not m or m.group(1) != m.group(3):
            raise ValueError(f"{it['path']}: assert {it['expr']} is not modelled")
        table = [x for x in items if x["impl"] == m.group(1) and x["name"] == m.group(2) and x["class"] == "table"]
        count = [x for x in items if x["impl"] == m.group(1) and x["name"] == m.group(4) and x["class"] == "integer"]
        if len(table) != 1 or len(count) != 1:
            raise ValueError(f"{it['path']}: {it['expr']} does not resolve")
        out.append((it["path"], table[0]["len"] == const_values(32)[count[0]["path"]]))
    return out


def eval_const(expr, env, width):
    """An initializer of literals, names of other consts (a bare name, `Type::NAME`, or an integer type's `MAX`), unary
    minus, `* / + -` and tuples, evaluated left to right in the format of `width` (32 or 64; D1): a float literal is
    the nearest binary32 or binary64 of its decimal text, and each float operation rounds to that format. `env(name)`
    resolves a name; a path `Type::NAME` reaches it as `Type__NAME`."""
    text = re.sub(r"(\d)_+(f32|f64|u8|u16|u32|u64|usize|i8|i16|i32|i64|isize)\b", r"\1", expr)
    text = re.sub(r"(?<=\d)(f32|f64|u8|u16|u32|u64|usize|i8|i16|i32|i64|isize)\b", "", text)
    text = re.sub(r"\b(u8|u16|u32|u64|usize|i8|i16|i32|i64|isize)::MAX\b", lambda m: str(INT_MAX[m.group(1)]), text)
    text = re.sub(r"\b([A-Z]\w*)::([A-Z_][A-Z0-9_]*)\b", r"\1__\2", text)
    if re.search(r"[A-Za-z_]+::", text):
        raise ValueError(f"`{expr}` names a path this reader does not model")
    tree = ast.parse(text, mode="eval")
    rnd = f32 if width == 32 else (lambda x: x)

    def lit(node):
        """A float literal's value from its source text (digit separators dropped), not Python's binary64 parse."""
        seg = ast.get_source_segment(text, node).replace("_", "")
        return decimal_to(seg, width)

    def ev(node):
        if isinstance(node, ast.Constant) and type(node.value) is float:
            return lit(node)
        if isinstance(node, ast.Constant) and type(node.value) is int:
            return node.value
        if isinstance(node, ast.Tuple):
            return tuple(ev(e) for e in node.elts)
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            return -ev(node.operand)
        if isinstance(node, ast.BinOp) and type(node.op) in (ast.Add, ast.Sub, ast.Mult, ast.Div):
            a, b = ev(node.left), ev(node.right)
            if type(a) is not type(b):
                raise ValueError(f"mixed types in {expr}")
            if isinstance(a, int):
                if isinstance(node.op, ast.Div):
                    raise ValueError(f"integer division in {expr}")
                return {ast.Add: a + b, ast.Sub: a - b, ast.Mult: a * b}[type(node.op)]
            if isinstance(node.op, ast.Add):
                return rnd(a + b)
            if isinstance(node.op, ast.Sub):
                return rnd(a - b)
            if isinstance(node.op, ast.Mult):
                return rnd(a * b)
            return rnd(a / b)
        if isinstance(node, ast.Name):
            return env(node.id)
        raise ValueError(f"`{expr}` is not an expression modelled here")

    return ev(tree.body)


def item_tier(item, width):
    """The format an item evaluates in: an `f64` const is binary64 in both tiers (an f64 island); anything else
    follows the tier."""
    return 64 if item["ty"] == "f64" else width


def _scalar_value(item, env, width):
    v = eval_const(item["expr"], env, width)
    if item["class"] in FLOAT_TYPES:
        if not isinstance(v, float):
            raise ValueError(f"{item['path']}: {item['ty']} = {v!r} is not a float")
        return v
    if item["class"] == "integer" and isinstance(v, int) and not isinstance(v, bool):
        lo = -(INT_MAX[item["ty"]] + 1) if item["ty"].startswith("i") else 0
        if not lo <= v <= INT_MAX[item["ty"]]:
            raise ValueError(f"{item['path']}: {v} overflows {item['ty']}")
        return v
    raise ValueError(f"{item['path']}: {item['ty']} = {v!r} is not a scalar this reader models")


def const_values(width):
    """{path: value} of every scalar item in a tier (floats at their own type's precision, integers exact). A name in
    an initializer resolves to a sibling in the same fn, then the same impl, then the module's top level (all in the
    item's own module); `Type__NAME` (a path) to the associated const of that impl in any module."""
    def make():
        items = scalar_items()
        cache = {}

        def value(it):
            if it["path"] in cache:
                return cache[it["path"]]

            def env(name):
                same = [x for x in items if x["module"] == it["module"] and x["mods"] == it["mods"]]
                if "__" in name:
                    owner, nm = name.split("__", 1)
                    hits = [x for x in items if x["impl"] == owner and x["fn"] is None and x["name"] == nm]
                else:
                    hits = ([x for x in same if it["fn"] and x["fn"] == it["fn"] and x["impl"] == it["impl"]
                             and x["name"] == name]
                            or [x for x in same if it["impl"] and x["fn"] is None and x["impl"] == it["impl"]
                                and x["name"] == name]
                            or [x for x in same if x["fn"] is None and x["impl"] is None and x["name"] == name])
                if len(hits) != 1:
                    raise ValueError(f"{it['path']}: `{name}` resolves to {len(hits)} scalar items")
                v = value(hits[0])
                if isinstance(v, float) and item_tier(hits[0], width) != item_tier(it, width):
                    raise ValueError(f"{it['path']}: `{name}` crosses precisions")
                return v

            v = _scalar_value(it, env, item_tier(it, width))
            cache[it["path"]] = v
            return v

        return {it["path"]: value(it) for it in items}
    return _cached(("values", width), make)


def newtype_values(width):
    """{path: value} of the `Self(lit)` newtype consts (types.rs's Normalized01 and Balanced11), at their field type's
    precision in a tier (generated with their module, M1a)."""
    out = {}
    for it in all_items():
        if it["class"] != "newtype":
            continue
        if it["inner_ty"] not in FLOAT_TYPES:
            raise ValueError(f"{it['path']}: a newtype of {it['inner_ty']} is not modelled")

        def env(name, it=it):
            raise ValueError(f"{it['path']}: a newtype const naming `{name}` is not modelled")

        out[it["path"]] = float(eval_const(it["inner"], env, 64 if it["inner_ty"] == "f64" else width))
    return out


def upper_snake(name):
    """`TraitKind` → `TRAIT_KIND`, `coherence` → `COHERENCE`, `MAX_X` stays."""
    return re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", name).upper()


def cyr_base(item):
    """The generated constant's name without its prefix: MODULE (the path under src, '/' → '_', upper-cased: mood/memory
    → MOOD_MEMORY), then the inline mods, then SCOPE (the impl type or fn name, upper-snake; none at module level), then
    the Rust name: `traits::kind::TraitKind::COUNT` → `TRAITS_KIND_TRAIT_KIND_COUNT`."""
    if "#" in item["path"]:
        raise ValueError(f"{item['path']}: a repeated path has no generated name")
    owner = item["fn"] or item["impl"]
    parts = [item["module"].replace("/", "_").upper()] + [upper_snake(x) for x in item["mods"]]
    parts += [upper_snake(owner)] if owner else []
    return "_".join(parts + [item["name"]])


def cyr_name(item, width):
    """The generated global's full name: `BHV_<base>` for an f32 const at width 32 (a `var …: f32`) and for an
    integer (a `const`, shared by both tiers); `BHV64_<base>` for an f32 const's f64-tier twin (width 64) and for an
    f64 const (both tiers)."""
    if item["class"] == "integer" or (item["class"] == "f32" and width == 32):
        return "BHV_" + cyr_base(item)
    if item["class"] in ("f32", "f64"):
        return "BHV64_" + cyr_base(item)
    raise ValueError(f"{item['path']}: class {item['class']} is not generated as a constant")


# ── the literal check (port plan §6.1, P1-39): float literals of the library code ──

_DIG = r"\d[\d_]*"
_EXPO = r"[eE][+-]?_*\d[\d_]*"
_SUFFIX = r"(?:_*f(?:32|64))"
# A float literal: not inside an identifier and not a tuple field (`x.0.1`), though a range's `..` may precede it.
FLOAT_LIT = re.compile(
    rf"(?<![\w])(?<![^.]\.)"
    rf"(?:{_DIG}\.\d[\d_]*(?:{_EXPO})?{_SUFFIX}?"
    rf"|{_DIG}{_EXPO}{_SUFFIX}?"
    rf"|{_DIG}{_SUFFIX}"
    rf"|{_DIG}\.(?![.\w]))"
    rf"(?!\w)")
_FLOAT_START = re.compile(r"(?<![\w])(?<![^.]\.)\d[\d_]*\.\d")

Lit = collections.namedtuple("Lit", "module line raw text suffix sep receiver range")


def _lit_parts(raw):
    """(text, suffix, sep) of a literal's raw text: the suffix and every digit separator removed."""
    sm = re.search(r"_*f(32|64)$", raw)
    digits = raw[:sm.start()] if sm else raw
    text = digits.replace("_", "")
    if not re.search(r"[.eE]", text):
        text += ".0"                      # `1f32` is the float 1.0
    return text, ("f" + sm.group(1)) if sm else None, "_" in digits


def float_literals():
    """[Lit] of every float literal in the spec's library code, in module and source order (strings and comments
    never scanned)."""
    def make():
        out = []
        for mod in modules():
            code = module_code(mod)
            starts = set()
            for m in FLOAT_LIT.finditer(code):
                raw = m.group(0)
                text, suffix, sep = _lit_parts(raw)
                after = code[m.end():m.end() + 2]
                before = code[max(0, m.start() - 3):m.start()]
                out.append(Lit(mod, code.count("\n", 0, m.start()) + 1, raw, text, suffix, sep,
                               bool(re.match(r"\.[A-Za-z_]", after)),
                               after == ".." or bool(re.search(r"\.\.=?\s*$", before))))
                starts.add(m.start())
            for m in _FLOAT_START.finditer(code):
                if m.start() not in starts:
                    line = code.count("\n", 0, m.start()) + 1
                    raise ValueError(f"{mod}:{line}: a float literal this reader does not model "
                                     f"({code[m.start():m.start() + 16]!r})")
        return out
    return _cached("float_literals", make)


def literal_texts():
    """The distinct texts of the library code's float literals (suffixes and separators removed), sorted."""
    return sorted({lit.text for lit in float_literals()})


def double_rounding_literals():
    """[(text, direct, via)] of the literal texts whose binary32 through binary64 (Cyrius's `f32_from(<literal>)`)
    differs from rustc's nearest binary32 of the text (bit patterns): each would need a generated bit pattern in the f32
    tier (port plan §6.1's double-rounding branch point; P1-39)."""
    bad = []
    for text in literal_texts():
        direct = bits32(decimal_to(text, 32))
        via = bits32(f32(decimal_to(text, 64)))
        if direct != via:
            bad.append((text, direct, via))
    return bad


# ── clamps ──

_BOUND = re.compile(rf"(-)?\s*({_DIG}(?:\.\d[\d_]*)?(?:{_EXPO})?)"
                    rf"(_*(?:f32|f64|i8|i16|i32|i64|i128|isize|u8|u16|u32|u64|u128|usize))?")


def _bound(arg):
    """A clamp bound that is a literal: {'text', 'kind', 'suffix'}, or None."""
    m = _BOUND.fullmatch(arg.strip())
    if not m:
        return None
    num, suffix = m.group(2), (m.group(3) or "").lstrip("_") or None
    is_float = bool(re.search(r"[.eE]", num)) or (suffix or "").startswith("f")
    text = (m.group(1) or "") + num.replace("_", "")
    if is_float and not re.search(r"[.eE]", text):
        text += ".0"
    if not is_float and re.search(r"[.eE]", num):
        raise ValueError(f"clamp bound {arg!r}")
    return {"text": text, "kind": "float" if is_float else "int", "suffix": suffix}


def clamp_calls():
    """Every `.clamp(` call of the library code, in module and source order (see the module docstring)."""
    def make():
        out = []
        for mod in modules():
            src, code = module_src(mod), module_code(mod)
            blocks = _blocks(code)
            for m in re.finditer(r"\.clamp\(", code):
                op = m.end() - 1
                cl = matching(code, op)
                args = split_top(src[op + 1:cl])
                if len(args) != 2:
                    raise ValueError(f"{mod}: .clamp with {len(args)} arguments")
                _, impl, fn = _scope_at(blocks, m.start())
                lo, hi = _bound(args[0]), _bound(args[1])
                literal = lo is not None and hi is not None
                kind = None
                if literal:
                    if lo["kind"] != hi["kind"]:
                        raise ValueError(f"{mod}: .clamp({args[0]}, {args[1]}) mixes kinds")
                    kind = lo["kind"]
                out.append({"module": mod, "line": code.count("\n", 0, m.start()) + 1, "fn": fn, "impl": impl,
                            "args": [" ".join(a.split()) for a in args], "lo": lo, "hi": hi, "literal": literal,
                            "kind": kind})
        return out
    return _cached("clamp_calls", make)


def clamp_pairs():
    """{(lo text, hi text, kind): [(module, line, fn)]} of the calls with two literal bounds, most frequent first (ties
    by kind, then by the bounds' values)."""
    groups = {}
    for c in clamp_calls():
        if c["literal"]:
            key = (c["lo"]["text"], c["hi"]["text"], c["kind"])
            groups.setdefault(key, []).append((c["module"], c["line"], c["fn"]))
    order = sorted(groups, key=lambda k: (-len(groups[k]), k[2], float(k[0]), float(k[1])))
    return {k: groups[k] for k in order}


# ── Rust core's constants ──

# Rust 1.100.0's library/core/src/num/f32.rs and f64.rs (and their `consts` modules), read as text: each finite
# constant's own decimal text, which rustc rounds as a literal (decimal_to; a `consts` text is the same at both widths),
# and NaN and the infinities as bit patterns (Rust's `f32::NAN` is 0x7FC00000 and `f64::NAN` 0x7FF8000000000000, as
# jantu's `_jnt_nan` and `_jnt64_nan` record). The self-test pins each value bhava uses.
_CONSTS_TEXT = {"PI": "3.14159265358979323846264338327950288", "TAU": "6.28318530717958647692528676655900577",
        "E": "2.71828182845904523536028747135266250", "LN_2": "0.693147180559945309417232121458176568",
        "LN_10": "2.30258509299404568401799145468436421", "SQRT_2": "1.41421356237309504880168872420969808",
        "FRAC_PI_2": "1.57079632679489661923132169163975144", "FRAC_PI_4": "0.785398163397448309615660845819875721",
        "LOG2_E": "1.44269504088896340735992468100189214", "LOG10_E": "0.434294481903251827651128918916605082"}
_CDOC = {"PI": "Archimedes' constant (pi).", "TAU": "The full circle constant (tau = 2 pi).",
         "E": "Euler's number (e).", "LN_2": "ln(2).", "LN_10": "ln(10).", "SQRT_2": "sqrt(2).",
         "FRAC_PI_2": "pi/2.", "FRAC_PI_4": "pi/4.", "LOG2_E": "log2(e).", "LOG10_E": "log10(e)."}
CORE_CONSTS = {
    (32, "EPSILON"): ("1.19209290e-07", None,
                      "Machine epsilon: the difference between 1.0 and the next larger representable number."),
    (64, "EPSILON"): ("2.2204460492503131e-16", None,
                      "Machine epsilon: the difference between 1.0 and the next larger representable number."),
    (32, "MAX"): ("3.40282347e+38", None, "Largest finite value."),
    (64, "MAX"): ("1.7976931348623157e+308", None, "Largest finite value."),
    (32, "MIN"): ("-3.40282347e+38", None, "Smallest finite value."),
    (64, "MIN"): ("-1.7976931348623157e+308", None, "Smallest finite value."),
    (32, "MIN_POSITIVE"): ("1.17549435e-38", None, "Smallest positive normal value."),
    (64, "MIN_POSITIVE"): ("2.2250738585072014e-308", None, "Smallest positive normal value."),
    (32, "INFINITY"): (None, 0x7F800000, "Infinity."),
    (64, "INFINITY"): (None, 0x7FF0000000000000, "Infinity."),
    (32, "NEG_INFINITY"): (None, 0xFF800000, "Negative infinity."),
    (64, "NEG_INFINITY"): (None, 0xFFF0000000000000, "Negative infinity."),
    (32, "NAN"): (None, 0x7FC00000, "Not a Number (NaN): Rust's quiet NaN, 0x7FC00000."),
    (64, "NAN"): (None, 0x7FF8000000000000, "Not a Number (NaN): Rust's quiet NaN, 0x7FF8000000000000."),
}
for _name, _text in _CONSTS_TEXT.items():
    CORE_CONSTS[(32, _name)] = (_text, None, _CDOC[_name] + " (`consts`)")
    CORE_CONSTS[(64, _name)] = (_text, None, _CDOC[_name] + " (`consts`)")

_CORE_REF = re.compile(r"(?<![\w:])(?:(?:std|core)::)?(f32|f64)::(?:(consts)::)?([A-Z][A-Z0-9_]*)\b")
_CORE_INT_REF = re.compile(r"(?<![\w:])(?:(?:std|core)::)?(i8|i16|i32|i64|i128|isize|u8|u16|u32|u64|u128|usize)::"
                           r"(MAX|MIN|BITS)\b")


def _core_value(width, name):
    """(value or None, bits) of a core constant at a width."""
    if (width, name) not in CORE_CONSTS:
        raise ValueError(f"core constant f{width}::{name} is not in CORE_CONSTS")
    text, pattern, _ = CORE_CONSTS[(width, name)]
    if text is None:
        if width == 32:
            isnan = ((pattern >> 23) & 0xFF) == 0xFF and (pattern & 0x7FFFFF) != 0
        else:
            isnan = ((pattern >> 52) & 0x7FF) == 0x7FF and (pattern & 0xFFFFFFFFFFFFF) != 0
        if isnan:
            return None, pattern
        sign = -1.0 if pattern >> (width - 1) else 1.0
        return sign * math.inf, pattern
    v = decimal_to(text, width)
    return v, bits32(v) if width == 32 else bits(v)


def core_constants():
    """The core float constants the library code names, in name order (see the module docstring)."""
    def make():
        sites = {}
        for mod in modules():
            code = module_code(mod)
            if re.search(r"\buse\s+(?:std|core)::f(?:32|64)::consts\b", code):
                raise ValueError(f"{mod}: a `use …::consts` import (bare constant names) is not modelled")
            for m in _CORE_REF.finditer(code):
                key = (int(m.group(1)[1:]), m.group(3), bool(m.group(2)))
                sites.setdefault(key, []).append((mod, code.count("\n", 0, m.start()) + 1))
        out = []
        for (width, name, consts), where in sorted(sites.items(), key=lambda kv: (kv[0][1], kv[0][0])):
            tiers = (32, 64) if width == 32 else (64,)
            vals = {t: _core_value(t, name) for t in tiers}
            rust = f"f{width}::{'consts::' if consts else ''}{name}"
            out.append({"rust": rust, "path": f"core::{rust}", "width": width, "name": name,
                        "doc": CORE_CONSTS[(width, name)][2], "sites": where, "tiers": tiers,
                        "value": {t: vals[t][0] for t in tiers}, "bits": {t: vals[t][1] for t in tiers},
                        "cyr_base": "CORE_" + name})
        return out
    return _cached("core", make)


def core_int_constants():
    """{'i64::MAX': {'value', 'sites'}} of the integer bounds the library code names."""
    out = {}
    for mod in modules():
        code = module_code(mod)
        for m in _CORE_INT_REF.finditer(code):
            ty, nm = m.group(1), m.group(2)
            bits_n = {"isize": 64, "usize": 64}.get(ty, int(ty[1:]))
            signed = ty.startswith("i")
            val = {"MAX": (1 << (bits_n - signed)) - 1, "MIN": -(1 << (bits_n - 1)) if signed else 0,
                   "BITS": bits_n}[nm]
            e = out.setdefault(f"{ty}::{nm}", {"value": val, "sites": []})
            e["sites"].append((mod, code.count("\n", 0, m.start()) + 1))
    return out


# ── other readers (sharira's; the module milestones use them) ──

def block(src, head):
    """The bracketed text that follows `head` (a regex ending at its opening bracket) in comment-free source."""
    m = re.search(head, mask_literals(src))
    if not m:
        raise ValueError(f"no `{head}` in the source")
    at = m.end() - 1
    return src[at:matching(mask_literals(src), at) + 1]


def fn_body(src, name):
    """The braced body of `fn <name>` in comment-free source."""
    return block(src, rf"\bfn {name}\b[^{{;]*\{{")


def struct_fields(body):
    """`field: value` pairs of a struct literal's braced body, values as text (whitespace-normalized); a shorthand
    field (`Self { id, … }`) is (id, id). A `..base` spread, or any other shape, is refused."""
    out = []
    for part in split_top(body.strip()[1:-1]):
        if part.startswith(".."):
            raise ValueError(f"struct literal spread `{part}` is not modelled")
        m = re.fullmatch(r"(\w+)\s*:(?!:)(.*)", part, re.S)
        if m:
            out.append((m.group(1), " ".join(m.group(2).split())))
        elif re.fullmatch(r"\w+", part):
            out.append((part, part))
        else:
            raise ValueError(f"struct literal field `{part}` is not modelled")
    return out


def struct_names(src, ty):
    """A braced struct's field names in declaration order (pub or private), attributes skipped; a tuple or unit struct
    is refused."""
    code = mask_literals(src)
    if re.search(rf"\bstruct\s+{ty}\b(?:<[^>]*>)?\s*[(;]", code):
        raise ValueError(f"struct {ty} is a tuple or unit struct")
    body = block(src, rf"\bstruct {ty}\b[^{{;(]*\{{")
    inner = re.sub(r"#\[[^\]]*\]", "", mask_literals(body[1:-1]))
    names = []
    for part in split_top(inner, angles=True):
        m = re.match(r"(?:pub(?:\([^)]*\))?\s+)?(\w+)\s*:(?!:)", part)
        if not m:
            raise ValueError(f"struct {ty} field `{part}` is not modelled")
        names.append(m.group(1))
    return names


def default_fields(src, ty, names):
    """The `Self { … }` literal of `impl Default for <ty>`'s fn default, as (field, value text) pairs."""
    imp = block(src, rf"impl Default for {ty} \{{")
    g = struct_fields(block(fn_body(imp, "default")[1:], r"Self \{"))
    if [k for k, _ in g] != names:
        raise ValueError(f"{ty}::default fields {[k for k, _ in g]} != {names}")
    return g


# ── Rust's float text: serde_json's and Display's, at both precisions (D6, D10; sharira 2.1.1's) ──

def shortest(x):
    """(digits, k) of |x| > 0: the shortest round-trip binary64 digits (no leading or trailing zeros) and the decimal
    exponent of the first one; ties to even (repr)."""
    r = repr(abs(x))
    m, _, e = r.partition("e")
    e = int(e) if e else 0
    ip, _, fp = m.partition(".")
    if fp == "0":
        fp = ""
    digits = (ip + fp).lstrip("0")
    k = e + len(ip.lstrip("0") or "") - 1 if ip.lstrip("0") else e - (len(fp) - len(fp.lstrip("0"))) - 1
    return digits.rstrip("0") or "0", k


def positional(d, k, int_suffix):
    if k >= len(d) - 1:
        return d + "0" * (k - len(d) + 1) + (".0" if int_suffix else "")
    if k >= 0:
        return d[: k + 1] + "." + d[k + 1:]
    return "0." + "0" * (-k - 1) + d


def positional_literal(x):
    """A positional decimal (no exponent) whose correctly rounded binary64 parse is exactly x: for the generated data
    files, since Cyrius has no exponent literals."""
    if x != x or math.isinf(x):
        raise ValueError("not a finite literal")
    if x == 0:
        return "-0.0" if math.copysign(1.0, x) < 0 else "0.0"
    d, k = shortest(x)
    lit = ("-" if x < 0 else "") + positional(d, k, True)
    if bits(float(lit)) != bits(x):
        raise ValueError(f"{lit} does not round-trip")
    return lit


def shortest_digits(x, width, tie_even):
    """(digits, k) of |x| > 0 in binary32 (width 32) or binary64 (64): the fewest decimal digits that read back to x
    (each candidate read with rustc's correctly rounded decimal → binary, decimal_to), the closest such to x; an exact
    tie between the two closest goes to the even last digit (tie_even: zmij, serde_json) or to the larger magnitude
    (core's Display and Debug). k is the decimal exponent of the first digit. Exact: fractions, no float formatting."""
    from fractions import Fraction
    v = Fraction(abs(x))
    target = abs(x)
    e10 = len(str(v.numerator // v.denominator)) - 1 if v >= 1 else -len(str(v.denominator // v.numerator))
    while Fraction(10) ** e10 > v:
        e10 -= 1
    while Fraction(10) ** (e10 + 1) <= v:
        e10 += 1
    for p in range(1, 18):
        q = e10 - p + 1                      # the unit of the last digit is 10^q
        unit = Fraction(10) ** q
        lo = v // unit
        found = []
        for d in (lo, lo + 1):
            if d <= 0:
                continue
            if decimal_to(f"{d}e{q}", width) == target:
                found.append(d)
        if found:
            if len(found) == 1:
                d = found[0]
            else:
                a, b = found
                da, db = abs(a * unit - v), abs(b * unit - v)
                if da != db:
                    d = a if da < db else b
                elif tie_even:
                    d = a if a % 2 == 0 else b
                else:
                    d = b
            s = str(d)
            k = q + len(s) - 1
            return s.rstrip("0") or "0", k
    raise ValueError(f"no shortest digits for {x!r}")


def _exp_form(sign, d, k, plus):
    mant = d[0] + ("." + d[1:] if len(d) > 1 else "")
    es = ("+" if plus else "") if k > 0 else ("-" if k < 0 else ("+" if plus else ""))
    return f"{sign}{mant}e{es}{abs(k)}"


def json_float(x, width):
    """serde_json 1.0's text of a float: the shortest digits (ties to even), positional while the decimal exponent is in
    −5..=15 (f64) or −6..=12 (f32, selah's recorded rule) with `.0` on an integer, else `d.ddde±x`; `null` for NaN and
    ±∞ (sharira 2.1.1's model; bhava's JSON milestone, M1b, re-checks it against bhava's documents)."""
    if math.isnan(x) or math.isinf(x):
        return "null"
    sign = "-" if math.copysign(1.0, x) < 0 else ""
    if x == 0:
        return sign + "0.0"
    d, k = shortest_digits(x, width, True)
    lo, hi = (-5, 15) if width == 64 else (-6, 12)
    if lo <= k <= hi:
        return sign + positional(d, k, True)
    return _exp_form(sign, d, k, True)


def display_float(x, width):
    """Rust's `{}` of a float: always positional, no `.0`; NaN, inf, -inf; an exact tie rounds up."""
    if math.isnan(x):
        return "NaN"
    if math.isinf(x):
        return "inf" if x > 0 else "-inf"
    sign = "-" if math.copysign(1.0, x) < 0 else ""
    if x == 0:
        return sign + "0"
    d, k = shortest_digits(x, width, False)
    return sign + positional(d, k, False)


# ── --report ──

def _vfmt(v, width):
    if isinstance(v, int):
        return str(v)
    if v != v:
        return "NaN"
    b = f"g:{bits32(v):08x}" if width == 32 else f"f:{bits(v):016x}"
    return f"{b} ({v!r})"


def report():
    """The readers' findings, as text lines."""
    out = []
    items = all_items()
    counts = collections.Counter(it["class"] for it in items)
    pubs = collections.Counter(it["class"] for it in items if it["pub"])
    out.append(f"rustsrc --report: {SPEC}")
    kinds = collections.Counter(module_kind(m) for m in modules())
    out.append(f"modules: {len(modules())} ({', '.join(f'{k} {v}' for k, v in sorted(kinds.items()))})")
    out.append("")
    out.append(f"const items: {len(items)} ({sum(it['pub'] for it in items)} pub), statics: "
               f"{sum(it['static'] for it in items)}")
    for cls in CONST_CLASSES:
        ms = sorted({it["milestone"] for it in items if it["class"] == cls})
        out.append(f"  {cls:<11} {counts[cls]:>3}  ({pubs[cls]} pub)  {', '.join(ms)}")
    scopes = collections.Counter(it["scope"].split()[0] for it in items)
    out.append(f"  scopes: module {scopes['module']}, impl {scopes['impl']}, fn {scopes['fn']}")
    repeated = sorted({it["path"].split("#")[0] for it in items if "#" in it["path"]})
    out.append(f"  repeated paths: {', '.join(repeated) or 'none'}")
    out.append("")
    out.append("non-scalar items (generated with their module):")
    for it in items:
        if it["class"] in SCALAR_CLASSES:
            continue
        extra = {"table": lambda: f"{it['shape']} of {it['element']}, len {it['len']}",
                 "newtype": lambda: f"{it['newtype']}({it['inner']}) : {it['inner_ty']}",
                 "assert": lambda: f"refs {', '.join(it['refs'])}",
                 "duration": lambda: f"{it['secs']} s",
                 "classifier": lambda: f"{len(it['thresholds'])} thresholds, default {it['default']}"}[it["class"]]()
        out.append(f"  {it['milestone']:<4} {it['class']:<10} {it['path']:<52} {extra}")
    out.append("")
    v32, v64 = const_values(32), const_values(64)
    out.append(f"scalar consts ({len(scalar_items())}), value per tier:")
    for it in scalar_items():
        if it["class"] == "integer":
            out.append(f"  {it['path']:<56} {it['ty']:<5} {v32[it['path']]}  ({cyr_name(it, 32)})")
        elif it["class"] == "f32":
            out.append(f"  {it['path']:<56} f32   {it['expr']}: f32 tier {_vfmt(v32[it['path']], 32)}, f64 tier "
                       f"{_vfmt(v64[it['path']], 64)}  ({cyr_name(it, 32)}, {cyr_name(it, 64)})")
        else:
            out.append(f"  {it['path']:<56} f64   {it['expr']}: both tiers {_vfmt(v64[it['path']], 64)}  "
                       f"({cyr_name(it, 64)})")
    nv32, nv64 = newtype_values(32), newtype_values(64)
    out.append("newtype consts (M1a), value per tier:")
    for p in nv32:
        out.append(f"  {p:<56} f32 tier {_vfmt(nv32[p], 32)}, f64 tier {_vfmt(nv64[p], 64)}")
    asserts = check_asserts()
    out.append(f"compile-time asserts: {', '.join(f'{p} holds' if ok else f'{p} FAILS' for p, ok in asserts)}")
    out.append("")
    lits = float_literals()
    texts = literal_texts()
    suffixes = collections.Counter(lit.suffix or "none" for lit in lits)
    out.append(f"float literals in library code: {len(lits)}, {len(texts)} distinct texts (suffixes and separators "
               f"removed)")
    out.append(f"  suffix: {', '.join(f'{k} {v}' for k, v in sorted(suffixes.items()))}; `_` before the suffix: "
               f"{sum(1 for lit in lits if lit.suffix and '_f' in lit.raw)}")
    out.append(f"  digit separators: {sum(lit.sep for lit in lits)} "
               f"({', '.join(f'{lit.module}:{lit.line} {lit.raw}' for lit in lits if lit.sep)})")
    out.append(f"  method receivers: {', '.join(f'{lit.module}:{lit.line} {lit.raw}' for lit in lits if lit.receiver)}")
    out.append(f"  range bounds: {', '.join(f'{lit.module}:{lit.line} {lit.raw}' for lit in lits if lit.range)}")
    out.append(f"  plain (no suffix, no separator): {sum(1 for lit in lits if not lit.suffix and not lit.sep)}")
    by_mod = collections.Counter(lit.module for lit in lits)
    out.append(f"  most: {', '.join(f'{m} {n}' for m, n in by_mod.most_common(8))}")
    bad = double_rounding_literals()
    out.append(f"literal check (port plan §6.1, P1-39): {len(texts)} distinct texts, {len(bad)} round differently "
               f"to binary32 through binary64"
               + (": " + ", ".join(f"{t} (g:{d:08x} vs g:{v:08x})" for t, d, v in bad) if bad else ""))
    out.append("")
    calls = clamp_calls()
    pairs = clamp_pairs()
    lit_calls = [c for c in calls if c["literal"]]
    out.append(f".clamp( calls: {len(calls)}; {len(lit_calls)} with two literal bounds "
               f"({sum(c['kind'] == 'float' for c in lit_calls)} float, {sum(c['kind'] == 'int' for c in lit_calls)} "
               f"int), {len(calls) - len(lit_calls)} with a bound that is not a literal")
    out.append(f"literal clamp pairs: {len(pairs)}")
    for (lo, hi, kind), sites in pairs.items():
        suf = sorted({c["lo"]["suffix"] or c["hi"]["suffix"] for c in lit_calls
                      if (c["lo"]["text"], c["hi"]["text"], c["kind"]) == (lo, hi, kind)} - {None})
        out.append(f"  {kind:<5} ({lo}, {hi}) x{len(sites)}" + (f"  suffixed: {', '.join(suf)}" if suf else ""))
    out.append("clamps with a bound that is not a literal:")
    for c in calls:
        if not c["literal"]:
            out.append(f"  {module_relpath(c['module'])}:{c['line']} {c['fn']}: .clamp({', '.join(c['args'])})")
    out.append("")
    out.append("core constants named by library code (value per tier; an f32 const's f64 tier is f64's own):")
    for c in core_constants():
        vals = ", ".join(f"f{t} tier " + (f"g:{c['bits'][t]:08x}" if t == 32 else f"f:{c['bits'][t]:016x}")
                         for t in c["tiers"])
        out.append(f"  {c['rust']:<22} x{len(c['sites']):<3} {vals}  ({c['cyr_base']})")
    ints = core_int_constants()
    out.append("integer bounds: " + (", ".join(f"{k} x{len(v['sites'])}" for k, v in sorted(ints.items())) or "none"))
    return out


# ── the self-test ──

# The spec's facts this reader must find (bhava 2.1.0, rust-old/ at M0 part 2a), so a reader change that loses or
# invents an item fails here before it reaches a generated file.
SPEC_FACTS = {
    "modules": 58, "test_modules": 43, "code_lines": 11142, "lib_code_lines": 95,
    "items": 63, "pub": 25,
    "classes": {"f32": 13, "f64": 1, "integer": 13, "table": 24, "newtype": 6, "assert": 2, "duration": 1,
                "classifier": 3},
    "scopes": {"module": 32, "impl": 27, "fn": 4},
    "float_literals": 2289, "literal_texts": 123, "double_rounding": 0,
    "clamp_calls": 198, "literal_clamps": 193, "float_literal_clamps": 188, "int_literal_clamps": 5,
    "core": ["f32::EPSILON", "f32::MAX", "f64::INFINITY", "f64::consts::LN_2", "f64::MAX", "f64::NAN",
             "f64::consts::TAU"],
}


def self_test():
    """The readers' unit checks, then the spec's facts (when rust-old/src is present); returns the number of checks."""
    n = 0

    def ok(cond, what):
        nonlocal n
        n += 1
        if not cond:
            raise AssertionError(what)

    def raises(fn, what):
        try:
            fn()
        except ValueError:
            ok(True, what)
            return
        ok(False, what + " did not raise")

    # decimal_to: rustc's rounding, never through binary64; subnormal texts round once.
    ok(bits32(decimal_to("0.1", 32)) == 0x3DCCCCCD and bits(decimal_to("0.1", 64)) == 0x3FB999999999999A, "0.1")
    ok(decimal_to("1e-45", 32) == 2.0 ** -149 and decimal_to("7e-46", 32) == 0.0, "binary32 subnormal")
    ok(decimal_to("7.1e-46", 32) == 2.0 ** -149, "just above half the smallest subnormal")
    ok(decimal_to("3.4028235e38", 32) == 3.4028234663852886e38 and decimal_to("3.5e38", 32) == math.inf, "f32 max")
    ok(decimal_to("2.4703282292062328e-324", 64) == 5e-324, "binary64 subnormal tie above")
    ok(decimal_to("1.00000005960464477539062500", 32) == 1.0, "a binary32 tie goes to even")
    above = "1.0000000596046447753906250000001"     # just above the binary32 midpoint 1 + 2^-24
    ok(decimal_to(above, 32) == 1.0 + 2.0 ** -23 and f32(decimal_to(above, 64)) == 1.0, "a double-rounding text")
    raises(lambda: decimal_to("1_000.0", 64), "decimal_to refuses separators")
    # The lexer: comments go, literals stay, lines hold.
    s = 'let a = "x // y"; // gone\nlet c = \'"\'; /* a /* nested */ b\n */ let d = r#"q"#; let l: &\'static str;'
    st, mk = _scan(s)
    ok(st == 'let a = "x // y"; \nlet c = \'"\'; \n let d = r#"q"#; let l: &\'static str;', f"strip {st!r}")
    ok(len(st) == len(mk) and mk.count("\n") == st.count("\n") and '"      "' in mk and "'\"'" not in mk, "mask")
    ok(_scan("'\\''; '\\\\'; '\\u{2019}'")[1] == "'  '; '  '; '        '", "escaped chars")
    ok(_scan('b"a\\"b" br"c"')[1] == 'b"    " br" "', "byte strings")
    ok(_scan("fn f<'a>(x: &'a str) -> char { '{' }")[1] == "fn f<'a>(x: &'a str) -> char { ' ' }", "lifetimes")
    ok(library_part("a\n#[cfg(test)]\nmod tests {\n}\n") == "a\n" and library_part("a\n#[cfg(test)]\nmod tests;\n")
       == "a\n" and library_part("a\n#[cfg(test)]\nuse x;\n") == "a\n#[cfg(test)]\nuse x;\n", "library_part")
    # Float literals: suffixes, separators, receivers, ranges; never a tuple field, an integer or text.
    code = mask_literals('x(5.0f32.ln(), 0.0_f32, 80_000.0, (0.0..24.0), 2.0f64.powf(y), t.0.1, 1..5, 3u8, 1e-6, '
                         '2f32, 1.5e3_f64, "must be -1.0..=1.0", v1.5, a.0.max(1.0))')
    ok(re.search(r"\.\.=?\s*$", "0..=") and not re.search(r"\.\.=?\s*$", "a.0"), "range bound detection")
    raws = [m.group(0) for m in FLOAT_LIT.finditer(code)]
    ok(raws == ["5.0f32", "0.0_f32", "80_000.0", "0.0", "24.0", "2.0f64", "1e-6", "2f32", "1.5e3_f64", "1.0"],
       f"FLOAT_LIT {raws}")
    ok([_lit_parts(r)[0] for r in raws] == ["5.0", "0.0", "80000.0", "0.0", "24.0", "2.0", "1e-6", "2.0", "1.5e3",
                                            "1.0"], "literal texts")
    ok(_lit_parts("0.0_f32")[1:] == ("f32", False) and _lit_parts("1_000.0")[1:] == (None, True), "suffix, sep")
    # Bounds, predicates, splitting, impl headers, generated names.
    ok(_bound("-1.0") == {"text": "-1.0", "kind": "float", "suffix": None}, "bound -1.0")
    ok(_bound("0.0_f32")["suffix"] == "f32" and _bound("-2")["kind"] == "int" and _bound("lo") is None, "bounds")
    ok(_bound("MAX_SUBSTEPS as f32") is None and _bound("f64::MAX") is None, "non-literal bounds")
    ok(split_top('a, f(b, c), "d,e", \'x\', [1, 2],') == ["a", "f(b, c)", '"d,e"', "'x'", "[1, 2]"], "split_top")
    ok(_norm_pred('all(\n    feature = "a",\n    feature = "b"\n)') == 'all(feature = "a", feature = "b")', "pred")
    ok(cfg_holds('all(feature = "a", not(feature = "b"))', {"a"}) and not cfg_holds('any(feature = "b", test)', {"a"}),
       "cfg_holds")
    raises(lambda: cfg_holds('target_os = "linux"', set()), "cfg_holds refuses an unmodelled predicate")
    for hdr, want in (("impl<'de> Deserialize<'de> for Normalized01", "Normalized01"),
                      ("impl fmt::Display for MoodState", "MoodState"),
                      ("impl<L: Copy + 'static> ThresholdClassifier<L>", "ThresholdClassifier"),
                      ("#[cfg(feature = \"x\")] impl Default for X where X: Sized", "X")):
        ok(_classify_header(hdr) == ("impl", want), f"impl header {hdr}")
    ok(_classify_header("#[must_use]\n pub(crate) const fn new(x: f32) -> Self") == ("fn", "new"), "fn header")
    ok(_classify_header("pub fn evict_min<T>(v: &mut Vec<T>, s: impl Fn(&T) -> f64)") == ("fn", "evict_min"), "fn<T>")
    ok(_classify_header("mod trait_array_serde") == ("mod", "trait_array_serde"), "mod header")
    ok(_classify_header("Some(x) =>") == ("other", None) and _classify_header("") == ("other", None), "other header")
    ok(upper_snake("TraitKind") == "TRAIT_KIND" and upper_snake("coherence") == "COHERENCE", "upper_snake")
    ok(cyr_base({"path": "a", "module": "mood/memory", "mods": [], "fn": None, "impl": None,
                 "name": "DEFAULT_MEMORY_CAPACITY"}) == "MOOD_MEMORY_DEFAULT_MEMORY_CAPACITY", "cyr_base")
    ok(eval_const("64 * 1024", None, 32) == 65536 and eval_const("-1.5_f32", None, 32) == -1.5, "eval_const")
    ok(eval_const("0.1 + 0.2", None, 32) == f32(f32(0.1) + f32(0.2)) and eval_const("0.1 + 0.2", None, 64) == 0.1 + 0.2,
       "eval_const rounds per format")
    raises(lambda: eval_const("Duration::from_secs(5)", None, 64), "eval_const refuses a call")
    # The other readers on a snippet.
    snip = 'struct S {\n    pub a: f32,\n    #[serde(default)]\n    b: &\'static str,\n}\nimpl Default for S {\n' \
           '    fn default() -> Self {\n        Self { a: 0.5, b: "x, y" }\n    }\n}\n'
    ok(struct_names(snip, "S") == ["a", "b"], "struct_names")
    ok(default_fields(snip, "S", ["a", "b"]) == [("a", "0.5"), ("b", '"x, y"')], "default_fields")
    ok(struct_fields("{ id, x: f(1, 2) }") == [("id", "id"), ("x", "f(1, 2)")], "struct_fields shorthand")
    ok(struct_fields('{ level: TraitLevel::Balanced, s: "a: b" }') == [("level", "TraitLevel::Balanced"),
                                                                       ("s", '"a: b"')], "struct_fields paths")
    raises(lambda: struct_fields("{ ..Default::default() }"), "struct_fields refuses a spread")
    ok(struct_names("pub struct M {\n    pub m: HashMap<String, f64>,\n    n: u8,\n}", "M") == ["m", "n"],
       "struct_names with a generic field")
    raises(lambda: struct_names("struct T(f32);", "T"), "struct_names refuses a tuple struct")
    ok(json_float(f32(0.1), 32) == "0.1" and json_float(1e16, 64) == "1e+16" and display_float(f32(0.1), 32) == "0.1",
       "float text")
    ok(positional_literal(1e-7) == "0.0000001" and positional_literal(-0.0) == "-0.0", "positional_literal")
    # Core constants are rustc's roundings of core's texts.
    ok(_core_value(32, "EPSILON")[0] == 2.0 ** -23 and _core_value(64, "EPSILON")[0] == 2.0 ** -52, "EPSILON")
    ok(_core_value(32, "MAX")[1] == 0x7F7FFFFF and _core_value(64, "MAX")[0] == sys.float_info.max, "MAX")
    ok(_core_value(64, "TAU")[1] == 0x401921FB54442D18 and _core_value(64, "LN_2")[1] == 0x3FE62E42FEFA39EF, "TAU LN_2")
    ok(_core_value(64, "PI")[0] == math.pi and _core_value(64, "E")[0] == math.e and
       _core_value(32, "PI")[1] == 0x40490FDB, "PI E")
    ok(_core_value(64, "NAN") == (None, 0x7FF8000000000000) and _core_value(32, "NAN") == (None, 0x7FC00000), "NAN")
    ok(_core_value(64, "INFINITY")[0] == math.inf and _core_value(32, "NEG_INFINITY")[0] == -math.inf, "INFINITY")
    ok(_core_value(64, "MIN_POSITIVE")[0] == sys.float_info.min and _core_value(32, "MIN_POSITIVE")[1] == 0x00800000,
       "MIN_POSITIVE")
    if not SPEC.is_dir():
        print(f"rustsrc: no {SPEC}: the spec's facts are not checked")
        return n
    _spec_facts(ok)
    return n


def _spec_facts(ok):
    mods = modules()
    ok(len(mods) == SPEC_FACTS["modules"], f"{len(mods)} modules")
    ok("mood/tests" not in mods and "lib" not in mods and "mood" in mods and "traits" in mods and "mood/types" in mods
       and "types" in mods, "module names")
    ok(all(milestone(m) for m in mods) and set(_MILESTONE_OF) == set(mods), "every module has one milestone")
    ok(module_kind("mood") == "wiring" and module_kind("traits") == "wiring" and module_kind("macros") == "macro",
       "module kinds")
    ok(public_module("mood/types") == "mood" and public_module("traits/kind") == "traits" and
       public_module("zodiac") == "zodiac" and public_module("macros") is None, "public modules")
    for mod in mods:
        tail = _test_module_tail(mod)
        ok(tail is None or tail == "", f"{mod}: code follows its test module")
    ok(_test_module_tail("mood") == "" and "mod tests" not in module_src("mood"), "mood/mod.rs's `mod tests;`")
    ok(sum(_test_module_tail(m) is not None for m in mods) == SPEC_FACTS["test_modules"], "test modules")
    ok(sum(sum(1 for ln in module_src(m).split("\n") if ln.strip()) for m in mods) == SPEC_FACTS["code_lines"],
       "library code lines")
    lib = strip_comments(library_part((SPEC / "lib.rs").read_text(encoding="utf-8")))
    ok(sum(1 for ln in lib.split("\n") if ln.strip()) == SPEC_FACTS["lib_code_lines"], "lib.rs code lines")
    wiring = lib_wiring()
    ok(len(wiring["mods"]) == 45 and sum(m["gate"] is None for m in wiring["mods"]) == 4, "lib.rs mods")
    ok([m["name"] for m in wiring["mods"] if m["macro_use"]] == ["macros"], "macro_use")
    ok(module_gate("mood/types") == 'feature = "mood"' and module_gate("types") is None, "gates")
    ok(module_gate("store") == 'all(feature = "traits", feature = "mood", feature = "archetype", '
                               'feature = "sentiment")', "store's multi-line gate")
    ok(feature_closure(["default"]) == {"default", "traits", "mood", "archetype", "sentiment"}, "default features")
    ok(feature_closure(["sqlite"]) >= {"traits", "mood", "archetype", "sentiment"}, "sqlite implies the core four")
    full = feature_closure(["full"])
    ok(all(m["gate"] is None or cfg_holds(m["gate"], full) for m in wiring["mods"]), "full enables every module")
    ok(not cfg_holds(module_gate("growth"), feature_closure(["traits"])), "growth needs mood and traits")
    # Constants.
    items = all_items()
    ok(len(items) == SPEC_FACTS["items"] and sum(it["pub"] for it in items) == SPEC_FACTS["pub"], "63 items, 25 pub")
    ok(dict(collections.Counter(it["class"] for it in items)) == SPEC_FACTS["classes"], "classes")
    ok(dict(collections.Counter(it["scope"].split()[0] for it in items)) == SPEC_FACTS["scopes"], "scopes")
    paths = [it["path"] for it in items]
    ok(len(set(paths)) == len(paths) and [p for p in paths if "#" in p] == ["zodiac::_#2"], "paths")
    tpc = sorted(it["path"] for it in items if it["name"] == "TRAIT_PRESSURE_COEFF")
    ok(tpc == ["aesthetic::TRAIT_PRESSURE_COEFF", "belief::TRAIT_PRESSURE_COEFF"], "TRAIT_PRESSURE_COEFF")
    cls = sorted(it["path"] for it in items if it["name"] == "CLASSIFIER")
    ok(cls == ["energy::level::CLASSIFIER", "eq::level::CLASSIFIER", "salience::level::CLASSIFIER"], "CLASSIFIERs")
    ok(all(it["impl"] for it in items if it["name"] == "CLASSIFIER"), "CLASSIFIERs know their impl")
    v32, v64 = const_values(32), const_values(64)
    ok(v32["monitor::MAX_PENDING_BYTES"] == 65536, "64 * 1024")
    ok(bits32(v32["belief::TRAIT_PRESSURE_COEFF"]) == 0x3E4CCCCD and v64["belief::TRAIT_PRESSURE_COEFF"] == 0.2,
       "an f32 const per tier")
    mp = [it for it in items if it["path"] == "rhythm::MIN_PERIOD"]
    ok(v32["rhythm::MIN_PERIOD"] == 1.0 and mp[0]["class"] == "f64" and
       cyr_name(mp[0], 32) == "BHV64_RHYTHM_MIN_PERIOD", "the f64 const")
    ok(v32["traits::kind::TraitKind::COUNT"] == 15 and v32["belief::coherence::N_KINDS"] == 4, "integers")
    bases = [cyr_base(it) for it in scalar_items()]
    ok(len(set(bases)) == len(bases), "generated names are distinct")
    ok("TRAITS_KIND_TRAIT_KIND_COUNT" in bases and "BELIEF_COHERENCE_N_KINDS" in bases and
       "MOOD_MEMORY_DEFAULT_MEMORY_CAPACITY" in bases, "generated names")
    ok(newtype_values(32)["types::Balanced11::MIN"] == -1.0 and len(newtype_values(64)) == 6, "newtypes")
    ok(check_asserts() == [("zodiac::_", True), ("zodiac::_#2", True)], "the compile-time asserts hold")
    ok([it["len"] for it in items if it["path"] == "traits::kind::TraitKind::ALL"] == [15], "TraitKind::ALL")
    dur = [it for it in items if it["class"] == "duration"]
    ok(len(dur) == 1 and dur[0]["secs"] == 5 and dur[0]["milestone"] == "M9", "BUSY_TIMEOUT")
    neg = [it for it in items if it["path"] == "sentiment::NEGATORS"][0]
    ok(neg["doc"][0] == "Words that negate the following sentiment keyword." and neg["doc"][1] == "", "doc lines")
    ok([it["doc"] for it in items if it["path"] == "sentiment::INTENSIFIERS"] == [[]], "INTENSIFIERS has no doc")
    ok([it["comment"] for it in items if it["path"] == "zodiac::_"] ==
       [["Compile-time guard: `ALL` must have exactly `COUNT` entries."]], "a plain comment")
    ok(all(it["milestone"] == "M0" for it in scalar_items()), "scalars are generated at M0")
    # Literals, clamps, core constants.
    lits = float_literals()
    ok(len(lits) == SPEC_FACTS["float_literals"], f"{len(lits)} float literals")
    ok(len(literal_texts()) == SPEC_FACTS["literal_texts"], f"{len(literal_texts())} distinct literal texts")
    ok(len(double_rounding_literals()) == SPEC_FACTS["double_rounding"], "the literal check")
    ok(not any(lit.module == "error" and lit.line == 13 for lit in lits), "error.rs:13's text is not a literal")
    ok({(lit.module, lit.raw) for lit in lits if lit.receiver} ==
       {("traits/ocean", "5.0f32"), ("mood/types", "2.0f64")}, "literal receivers")
    ok(sorted(lit.raw for lit in lits if lit.range) == ["0.0", "24.0"], "range bounds")
    calls = clamp_calls()
    lit_calls = [c for c in calls if c["literal"]]
    ok(len(calls) == SPEC_FACTS["clamp_calls"] and len(lit_calls) == SPEC_FACTS["literal_clamps"], "clamp calls")
    ok(sum(c["kind"] == "float" for c in lit_calls) == SPEC_FACTS["float_literal_clamps"] and
       sum(c["kind"] == "int" for c in lit_calls) == SPEC_FACTS["int_literal_clamps"], "clamp kinds")
    ok(sum(len(v) for v in clamp_pairs().values()) == len(lit_calls), "clamp pairs")
    ok(sorted(c["rust"] for c in core_constants()) == sorted(SPEC_FACTS["core"]), "core constants")
    ok(set(core_int_constants()) == {"i64::MAX"}, "integer bounds")


def main(argv):
    if len(argv) >= 2 and argv[1] == "--report":
        if len(argv) > 2:
            set_root(argv[2])
        print("\n".join(report()))
        return 0
    if len(argv) >= 2 and argv[1] != "--self-test":
        print("usage: python3 -I -B scripts/oracle/rustsrc.py [--self-test | --report <root>]", file=sys.stderr)
        return 2
    n = self_test()
    print(f"rustsrc: self-test passes ({n} checks)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
