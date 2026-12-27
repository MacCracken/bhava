"""The functional spec, read as text: bhava 2.1.0's Rust source (rust-old/), parsed for the tooling.

    python3 -I -B scripts/oracle/rustsrc.py                  # the self-test (also --self-test)
    python3 -I -B scripts/oracle/rustsrc.py --report .       # what the readers find in the spec

Nothing here compiles or runs Rust (ADR 008). The readers are sharira 2.1.1's scripts/oracle/rustsrc.py (jantu's,
mastishk's and rasayan 2.0.1's validate.py before it), adapted to bhava's spec (the survey of M0 part 2a), plus the
readers of the surface, the tests, the benches, the example and the bench record that sharira's surface_parity.py and
rust_test_ledger.py (jantu's before them) keep in their own scripts (M0 part 2b), and the text and time sites the text
and RFC 3339 oracles account for (M0 part 2c; ADR 014).

**The spec's facts (D17).** Every reader that reads rust-old/ is a spec fact (`@fact`, spec_facts.py): by default it
answers from the record, scripts/oracle/spec_facts.txt, so the tooling runs once rust-old/ is gone; BHAVA_SPEC=check
reads rust-old/ and requires the record's answer, and `spec_facts.py --check` / `--freeze` check and rewrite the whole
record. A fact answers with data (names, numbers, small texts: an attribute, a normalized signature, a constant's
initializer, kept exact because the table and classifier readers split it), never a file's text. The readers that
only transform an answer are not facts and run live: classification and milestones (scan_items), constant values
(const_values), the literal check, clamp bounds and pairs, core constants' values, reachability (public_surface),
doc-test names, the inventories. The 32 facts are `modules`, `module_files`, `lib_wiring`, `public_modules`,
`cargo_features`, `const_items`, `float_literal_sites`, `clamp_call_sites`, `clamp_or_calls`, `float_method_sites`,
`core_const_sites`, `core_int_sites`, `code_lines`, `lib_code_lines`, `test_modules`, `public_items`, `rust_files`,
`rust_tests`, `doc_fences`, `benches`, `bench_harness`, `examples`, `cargo_toml`, `bench_runs`, `bench_run`, and the
text and time facts (M0 part 2c) `text_method_sites`, `str_pattern_sites`, `format_spec_sites`,
`format_placeholders`, `chrono_sites`, `datetime_fields` and `datetime_ops`.

**Text access.** The text accessors module_file, rust_text, module_src, module_code and doc_comment (and the private
_source_files, _file_text and _bench_csv) read rust-old/ itself, through _spec_text and _spec_rs, which
spec_facts.need_text guards. Only a fact's body calls them; a tool asks a fact instead. Without rust-old/ a read raises
spec_facts.SpecTextError, naming the tool's line that asked; while rust-old/ exists it succeeds, and
`spec_facts.py --check` finds it by running the tools without rust-old/. No tool calls them: gen.py's clamp_or_triples
asks clamp_or_calls(), and libm_model.py's --lowerings asks float_method_sites(); only under BHAVA_SPEC=check does
--lowerings read rust-old/ itself, for SPEC_SHA256's digest of its source, behind need_text. gen.py --check, this file's
self-test and --report, and libm_model.py's --report and --lowerings (that one also under BHAVA_SPEC=check) are
--check's tools.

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
  binary64 (port plan §6.1's double-rounding branch point, probe P1-39, I/2026-11-12-no-f32-decimal-parse:
  `f32_from(<literal>)` rounds through binary64, as a typed f32 did before cyrius 6.7.23).
- **Clamps**: every `.clamp(lo, hi)` call, its bounds read as literals where they are (suffixed literals included),
  with its site, for gen.py's math rows.
- **Core constants**: the `f32::` / `f64::` constants and `consts::` values the library code names, each with Rust
  core's own decimal text (or bit pattern, for NaN and the infinities) and its value per tier.
- **Text and time** (M0 part 2c; ADR 014, D9, D10): the sites text_ref.py and rfc3339_ref.py account for, each a
  (name, module, line), a placeholder or a field, so a tool's hand-read table can be held to them once rust-old/ is
  gone. Name scans over module_code, which read no receiver's type: every call of a Unicode, UTF-8, char-boundary,
  whitespace, line, case or number-text method (TEXT_METHODS; [u8] and BufRead share a few names, so the tool's
  table classifies each receiver), `.name(` or a path (`str::trim`, `<str>::trim`); every call of a pattern-taking
  str or String method (STR_PATTERN_METHODS: `find`, `contains`, `split`, … are Vec, iterator and Option methods
  too, so the tool classifies each by hand); every import, path and CHRONO_METHODS call of chrono's API (`use
  chrono::…`, `Utc::now`, `.num_milliseconds(`). Over module_src: every placeholder of a format string, escapes
  decoded, with its spec (format_spec_sites: those with one, `{:.1}`, `{:02}`, `{:?}`) and the argument it formats
  (format_placeholders: `{}` too, `self.0`, `.value`), and every struct field whose type mentions DateTime, with its
  serde attributes and its struct's derives. Over module_code again: every operator, format use and non-chrono
  method a DateTime operand meets (datetime_ops: `now - then`, `now < then`, `now.to_string()`). Refused: a macro
  the format reader cannot classify, a placeholder with no argument, an unbound `Duration::` path, a renamed chrono
  import, a chrono path through another prefix than chrono's root and modules (`prelude::Utc::now()` after `use
  chrono::prelude;`) or a qualified path naming chrono's items (`<chrono::Utc as chrono::TimeZone>::…`), a
  DateTime in an enum variant or a type alias, and any DateTime the code names that is no field, no parameter or
  local typed `DateTime<…>`, and no path (a fn returning one, an `Option<DateTime<Utc>>` local).

rustfmt's layout is assumed where noted, and every reader fails loudly (ValueError) on a shape it does not model, so a
change in the spec cannot pass silently.

Interface (gen.py's and the other tools'; [fact] marks a recorded reader):

    ROOT, RUST, SPEC              the repo root, rust-old/ and rust-old/src; set_root(root) re-points them (and
                                  spec_facts's reading of rust-old/), and clears the caches
    decimal_to(text, width)       the nearest binary32 (32) or binary64 (64) of a decimal text, ties to even, through
                                  MPFR's mpfr_strtofr (mpfr_ref.from_decimal: rustc's literal rounding); a Python
                                  float
    f32(x), bits(x), bits32(x)    mpfr_ref's rounding; the bit patterns of a non-NaN value

  layout
    modules() [fact]              library module names in path order ('active_hours', …, 'mood', 'mood/baseline', …)
    module_file(m), module_relpath(m)   the .rs file ('mood' → rust-old/src/mood/mod.rs; text access: a fact's body
                                  only) and its path under src (module_files() [fact]: {module: path})
    module_kind(m)                'library', 'wiring' (mood, traits: mod.rs) or 'macro' (macros)
    modpath(m)                    the Rust path of the module ('mood/types' → 'mood::types')
    public_module(m)              the path its pub items are reached by ('mood/types' → 'mood': private submodules
                                  re-exported by mod.rs; 'macros' → None; public_modules() [fact]: the table)
    milestone(m)                  the port milestone that ports it ('M1a' … 'M10'; plan §4.1)
    rust_text(m)                  the raw file text (UTF-8; text access)
    library_part(text)            the text up to the test module
    strip_comments(src)           comments removed, literals intact, newlines kept
    mask_literals(src)            the comment-free text with literal contents blanked (same length, newlines kept)
    module_src(m), module_code(m) a module's library part: comment-free / with literals blanked (cached; text
                                  access)
    lib_wiring() [fact]           lib.rs: {'mods': [{'name', 'vis', 'gate', 'macro_use'}], 'uses': [text],
                                  'crate_attrs': [text]}
    module_gate(m)                its lib.rs cfg predicate, normalized ('feature = "mood"', 'all(feature = "mood",
                                  feature = "traits")'), or None when ungated
    cargo_features() [fact]       rust-old/Cargo.toml's [features]: {name: [entries]}
    feature_closure(names)        the features enabled by names (implications followed; `dep:` entries dropped)
    cfg_holds(pred, features)     a cfg predicate (feature = "x", all, any, not, test) under a feature set

  constants
    const_items(m) [fact]         a module's const / static items as read (the dicts below without pub, gate,
                                  class, milestone and expr, which scan_items derives from src; `tuple_ty` for a
                                  `Self` item of a one-field tuple struct)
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
    doc_comment(m, line)          (doc lines, plain-comment lines) above the item at that line (text access)
    upper_snake(name), cyr_base(item), cyr_name(item, width)
                                  generated names: 'TraitKind' → 'TRAIT_KIND'; 'traits::kind::TraitKind::COUNT' →
                                  'TRAITS_KIND_TRAIT_KIND_COUNT'; with 'BHV_' (an f32 at width 32, an integer) or
                                  'BHV64_' (an f32 at width 64, an f64) in front

    An item is a dict:
      path        '<modpath>[::<inline mod>]…[::<Type or fn>]::<NAME>' ('mood::memory::DEFAULT_MEMORY_CAPACITY',
                  'traits::kind::TraitKind::COUNT', 'belief::coherence::N_KINDS'); a repeated path gets '#2', '#3'
                  (only zodiac's two `const _`)
      module, mods ('mood/memory'; inline mod names, outer first), name, ty (whitespace-normalized), expr
      (the initializer whitespace-normalized: derived from src), src (its exact text), vis ('pub', 'pub(crate)',
      'pub(super)' or 'private'), pub (vis == 'pub'), static, scope ('module', 'impl <Type>' or 'fn <name>'), impl
      (the enclosing impl's type, also for a fn-local item, or None), fn (the enclosing fn or None), line (1-based),
      gate (module_gate), doc and comment (lists of lines), class (CONST_CLASSES), milestone ('M0' for a scalar,
      generated at M0; else the module's), and per class: newtype {'newtype', 'inner', 'inner_ty'}, table
      {'element', 'shape' ('slice' or 'array'), 'len'}, assert {'refs'}, duration {'secs'}, classifier
      {'label_ty', 'thresholds' [(text, label)], 'default'}

  literals (the literal check: port plan §6.1, P1-39)
    float_literal_sites(m) [fact] [(line, raw, receiver, range)] of a module's float literals
    float_literals()              [Lit] of the library code in module order: module, line, raw ('0.0_f32'), text
                                  (suffix and separators removed: '0.0'), suffix ('f32', 'f64' or None), sep (a
                                  digit separator), receiver (a method is called on it), range (a `..` bound)
    literal_texts()               the distinct texts, sorted
    double_rounding_literals()    [(text, direct bits, via-binary64 bits)] of the texts whose binary32 differs
                                  through binary64 (the literal check; empty for bhava 2.1.0)

  clamps
    clamp_call_sites(m) [fact]    [{line, fn, impl, args}] of a module's `.clamp(` calls
    clamp_or_calls() [fact]       [{module, line, fn, impl, name, args}] of every `clamp_or(` / `clamp_or_f64(` call
                                  (gen.py's clamp_or triples; the two definitions are not calls)
    FLOAT_METHODS, float_method_sites() [fact]   [(name, module, line)] of the library code's calls of the float
                                  methods libm_model.py accounts for, and of every `%` (its --lowerings scan)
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
    core_const_sites(), core_int_sites() [facts]   the sites the two read: [(width, name, consts, [(module, line)])]
                                  and [(type, name, module, line)]

  layout facts (the self-test's)
    code_lines(), lib_code_lines(), test_modules() [facts]   {module: non-blank comment-free library lines}, lib.rs's,
                                  {module: its test module is its last item and the library part leaves it out}

  the surface (D17; surface_parity.py's input, port plan §6.2)
    public_items(m) [fact]        the items of a module's library part that make or shape the public API, in source
                                  order: {kind, name, line, owner (a member's type or trait), sig (normalized: _norm),
                                  attrs (outer attributes but cfg, normalized), cfg (its own and its enclosing mods',
                                  impl's or trait's predicates), mods (inline mods), …}. kind is 'fn', 'method',
                                  'const' (not private), 'struct', 'union', 'enum', 'trait', 'type' (any visibility),
                                  'field' and 'variant' (theirs; a tuple field is named '0', '1'), 'trait_fn'
                                  (provided: it has a body), 'impl' (a trait impl: name is the trait's last segment,
                                  trait its text, fns the fns it defines, a Default impl's default {'fields':
                                  [(field, value)]} or {'expr': text}, and `impl_display!`'s via and display
                                  [(variant, literal)]), 'use' (a pub use: name is its tree), 'mod', 'macro',
                                  'inner_attrs'; a type declared in a fn body, and its members, have in_fn
                                  ('ExponentialDecay::deserialize')
    item_vis(item)                'pub', 'pub(crate)', 'pub(super)' or 'private' (a variant, trait fn, impl: 'pub')
    public_surface()              the public API: the public_items a user can name, each with module, path
                                  ('mood::Emotion::Joy'), gate (every cfg predicate it needs: lib.rs's, a pub use's,
                                  its own, its owner's) and alias (a root re-export: 'BhavaError')
    use_paths(tree)               [(path, name)] of a use tree's leaves
    _norm(src)                    a signature's text, whitespace normalized outside literals (one text for rustfmt's
                                  horizontal and vertical layouts)

  the tests, the benches, the example and the record (D17; rust_test_ledger.py's and the bench record's input)
    rust_files() [fact]           every .rs below rust-old/ (src/, tests/, benches/, examples/), sorted
    rust_tests(rel) [fact]        [{name, line, attrs, cfg, mods, modules}] of a file's #[test] fns (modules: the
                                  bhava modules an integration test's body names)
    doc_fences(rel) [fact]        [(item, line, info)] of a src file's doc-comment fences; is_doc_test(info) and
                                  doc_tests(rel) [(name, line, info)] (`doc <item>[ #k]`: sharira's naming, k
                                  counted per item over the file) derive
    test_inventory()              every Rust test: {file, name, kind (unit, integration, doc), module, milestone, …}
    benches() [fact]              [{id ('mood/classify'), fn, line, cfg, modules}] of every criterion bench
    bench_harness() [fact]        {fns: {fn: {line, cfg, modules}}, groups (criterion_group!), mains
                                  (criterion_main!)}; bench_milestone(bench) derives a bench's milestone
    examples() [fact]             [{name, path, code_lines, fns, modules}] of rust-old/examples/
    cargo_toml() [fact]           rust-old/Cargo.toml as data (tomllib)
    bench_runs() [fact]           [(timestamp, commit, branch, benches)] of rust-old/bench-history.csv
    bench_run(ts) [fact]          [(bench id, estimate_ns text)] of a run: 2.1.0's runs (BENCH_COMMIT) are recorded;
                                  RUST_BENCH_RUN is the bench record's Rust column
    inventory()                   the counts (files, code lines, tests, doc tests, benches by milestone, the
                                  surface by kind, serde types, …) that SPEC_FACTS['inventory'] freezes

  text and time (D9, D10; ADR 014: text_ref.py's and rfc3339_ref.py's input). Each site answer is in module order,
  then source order; a name scan reads no receiver's type
    TEXT_METHODS, text_method_sites() [fact]   [(name, module, line)] of every call of a str / char / String / u8
                                  / [u8] method whose result depends on Unicode tables, UTF-8 or UTF-16 decoding, a
                                  char boundary, or whitespace, line, case, digit or number-text rules, by name
                                  (`.name(`, `.name::<T>(`, and a `char::` / `str::` / `String::` / `u8::` path, or
                                  `<str>::` / `<[u8]>::`: `.map(str::trim)`; a [u8] or BufRead call of a shared name
                                  is recorded too): ('trim', 'monitor', 113)
    STR_PATTERN_METHODS, str_pattern_sites() [fact]   [(name, module, line)] of every call of a pattern-taking str or
                                  String method, by name only (`.find(` on an iterator is recorded too: the tool's
                                  table classifies): ('rsplit_once', 'belief', 667)
    FORMAT_MACROS, PLAIN_MACROS, format_spec_sites() [fact]   [(spec, module, line)] of every placeholder with a spec
                                  in a format string: the format-string argument of a FORMAT_MACROS macro (std's;
                                  tracing's message), in a macro_rules body too, and thiserror's `#[error("…")]`;
                                  escapes decoded, `{{` / `}}` text, the line the placeholder's `{`'s: ('.1',
                                  'spirit', 153). A macro in neither table is refused
    format_placeholders() [fact]  [(spec, arg, module, line)] of every placeholder of those format strings, a spec or
                                  not: the argument it formats as Rust resolves it (a positional or named argument's
                                  text, an inline capture's name, a thiserror field '.value'): ('', '.value', 'error',
                                  13), ('', 'self.0', 'types', 87); its rows with a spec are format_spec_sites'
    CHRONO_METHODS, chrono_sites() [fact]   [(name, module, line)] of every import, path and CHRONO_METHODS call of
                                  chrono's API: 'use:<leaf>' per `use chrono::…` leaf, '<Type>::<name>' per path
                                  ('Utc::now'), '<name>' per method call ('num_milliseconds'; generic names such as
                                  'timestamp' and 'second' by name). std::time::Duration's paths (storage.rs) are not
                                  sites; a path through another prefix, or a qualified one naming chrono, is refused
    datetime_fields() [fact]      [(module, struct, field, type_text, serde_attrs, derives)] of every struct field
                                  whose type mentions DateTime: ('mood/types', 'EmotionalState', 'last_updated',
                                  'DateTime<Utc>', '', 'Debug, Clone, Serialize, Deserialize'); serde_attrs is the
                                  field's `#[serde(…)]` attributes, space-separated, '' if none
    datetime_ops() [fact]         [(op, module, line)] of every operator, format use ('fmt') and method outside
                                  CHRONO_METHODS ('to_string') applied to a DateTime operand (a parameter or local
                                  typed `DateTime<…>`, a DateTime field's access or name, `Utc::now()`): ('-',
                                  'belief', 192); any other DateTime the code names is refused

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
                                  clamp pairs with counts, the non-literal clamps, the core constants, the
                                  inventories, the text and time sites (per name; the placeholders per spec; the
                                  DateTime fields and operations whole)
    SPEC_FACTS, self_test()       the spec's counts the self-test holds the readers to (bhava 2.1.0); main prints
                                  `rustsrc: self-test passes (<n> checks)` (267 at M0 part 2c)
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
import spec_facts  # noqa: E402

fact = spec_facts.fact
ROOT = HERE.parents[1]
RUST = ROOT / "rust-old"
SPEC = RUST / "src"
_CACHE = {}


def set_root(root):
    """Read the spec under another repo root (its rust-old/); the recorded facts are this file's (spec_facts)."""
    global ROOT, RUST, SPEC
    ROOT = pathlib.Path(root).resolve()
    RUST = ROOT / "rust-old"
    SPEC = RUST / "src"
    spec_facts.set_root(ROOT)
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


# ── the spec's text: every read of rust-old/ (a fact's body only) ──

def _spec_text(path):
    """The text of a file under rust-old/ (UTF-8). Every reader's read of a file goes through here, guarded by
    spec_facts.need_text: without rust-old/ it raises SpecTextError, naming the tool's line that asked."""
    spec_facts.need_text(path)
    return path.read_text(encoding="utf-8")


def _spec_rs(directory):
    """The .rs files below a directory of rust-old/ (guarded as _spec_text)."""
    spec_facts.need_text(directory)
    return directory.rglob("*.rs")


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
    return sorted(p.relative_to(SPEC).with_suffix("").as_posix() for p in _spec_rs(SPEC))


def _module_of_file(rel):
    return rel[: -len("/mod")] if rel.endswith("/mod") else rel


@fact("rustsrc.modules")
def modules():
    """The spec's library modules, by name, in path order (lib.rs and the test file mood/tests.rs left out)."""
    return sorted(_module_of_file(r) for r in _source_files() if r not in WIRING_FILES and r not in TEST_FILES)


def module_file(module):
    """The module's .rs file under rust-old/src (a path: the readers' text access, never a fact)."""
    spec_facts.need_text(SPEC, f"rust-old/src's file of module {module!r}")
    p = SPEC / f"{module}.rs"
    if p.is_file():
        return p
    p = SPEC / module / "mod.rs"
    if p.is_file():
        return p
    raise ValueError(f"no file for module {module!r}")


@fact("rustsrc.module_files")
def module_files():
    """{module: its file under src} ('mood' → 'mood/mod.rs'), in module order."""
    return {m: module_file(m).relative_to(SPEC).as_posix() for m in modules()}


def module_relpath(module):
    """The module's file under src ('mood' → 'mood/mod.rs')."""
    files = _cached("module_files", module_files)
    if module not in files:
        raise ValueError(f"no file for module {module!r}")
    return files[module]


def module_kind(module):
    """'wiring' for a directory's mod.rs (its library part is `mod` and `pub use` only), 'macro' for macros.rs,
    'library' for the rest."""
    if module_relpath(module).split("/")[-1] == "mod.rs":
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
    return _cached(("text", module), lambda: _spec_text(module_file(module)))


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


@fact("rustsrc.lib_wiring")
def lib_wiring():
    """lib.rs's library part, read as wiring: every `mod` (with its visibility, its cfg predicate and #[macro_use]),
    every `use`, and the crate attributes. Anything else in it is refused."""
    def make():
        src = strip_comments(library_part(_spec_text(SPEC / "lib.rs")))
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
    return make()


def _wiring():
    return _cached("lib_wiring", lib_wiring)


def module_gate(module):
    """The lib.rs cfg predicate of a module's top-level `mod` (normalized), or None when it is ungated."""
    top = module.split("/")[0]
    hits = [m for m in _wiring()["mods"] if m["name"] == top]
    if len(hits) != 1:
        raise ValueError(f"lib.rs declares {top!r} {len(hits)} times")
    return hits[0]["gate"]


def _public_module(module):
    parts = module.split("/")
    top = [m for m in _wiring()["mods"] if m["name"] == parts[0]][0]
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


@fact("rustsrc.public_modules")
def public_modules():
    """{module: the Rust path its pub items are reached by, or None}, in module order (public_module)."""
    return {m: _public_module(m) for m in modules()}


def public_module(module):
    """The Rust path a module's pub items are reached by: the module itself when every `mod` on its path is pub, else
    the nearest pub ancestor that re-exports it (mood/mod.rs and traits/mod.rs declare their submodules private and
    `pub use` them); None for a private top-level module (macros)."""
    return _cached("public_modules", public_modules)[module]


@fact("rustsrc.cargo_features")
def cargo_features():
    """rust-old/Cargo.toml's [features]: {name: [entries]} (`dep:x` entries kept as written)."""
    text = _spec_text(RUST / "Cargo.toml")
    m = re.search(r"(?ms)^\[features\]\s*$(.*?)(?=^\[)", text + "\n[end]")
    if not m:
        raise ValueError("Cargo.toml has no [features]")
    out = {}
    for name, body in re.findall(r"(?ms)^([\w-]+)\s*=\s*\[(.*?)\]", m.group(1)):
        out[name] = re.findall(r'"([^"]+)"', body)
    return out


def feature_closure(names):
    """The set of features enabled by `names`, every implication followed (`default` only when named; `dep:` and
    `crate/feature` entries are dependencies, not features, and are dropped)."""
    feats, out, stack = _cached("features", cargo_features), set(), list(names)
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


@fact("rustsrc.const_items", over=lambda: [(m,) for m in modules()])
def const_items(module):
    """The const / static items of a module's library part as read, in source order: each item's fields from the text
    (see the module docstring's item; `tuple_ty`, set for a `Self`-typed item of an impl whose type is a one-field
    tuple struct of this module, is that field's type). The initializer is recorded once, as its exact text (`src`);
    scan_items derives `expr` from it and adds the rest."""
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
        it = {"path": base if seen[base] == 1 else f"{base}#{seen[base]}", "module": module, "mods": mods,
              "name": name, "ty": ty, "src": expr_src, "vis": vis,
              "static": m.group(3) == "static", "scope": scope, "impl": impl, "fn": fn, "line": line, "doc": doc,
              "comment": comment}
        if ty == "Self" and impl:
            sm = re.search(rf"\bstruct\s+{re.escape(impl)}\s*\(\s*(?:pub(?:\([^)]*\))?\s+)?(\w+)\s*\)\s*;", code)
            if sm:
                it["tuple_ty"] = sm.group(1)
        items.append(it)
    return items


def scan_items(module):
    """Every const / static item of a module's library part, in source order (see the module docstring): the read
    fields (const_items, with `expr` derived from `src` after `ty`), then `pub`, `gate`, the class, its fields and the
    milestone."""
    def make():
        items = []
        for read in const_items(module):
            it = {}
            for k, v in read.items():
                it[k] = v
                if k == "ty":
                    it["expr"] = " ".join(read["src"].split())
            items.append(it)
        for it in items:
            it["pub"] = it["vis"] == "pub"
            it["gate"] = module_gate(module)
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
        if "tuple_ty" not in it:
            raise ValueError(f"{it['path']}: no tuple struct {it['impl']}(T)")
        it["inner_ty"] = it["tuple_ty"]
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


@fact("rustsrc.float_literal_sites", over=lambda: [(m,) for m in modules()])
def float_literal_sites(module):
    """[(line, raw, receiver, range)] of every float literal in a module's library code, in source order: the
    literal's raw text, whether a method is called on it, whether it bounds a `..` range (strings and comments never
    scanned; a digit run this reader does not model raises)."""
    code = module_code(module)
    out, starts = [], set()
    for m in FLOAT_LIT.finditer(code):
        after = code[m.end():m.end() + 2]
        before = code[max(0, m.start() - 3):m.start()]
        out.append((code.count("\n", 0, m.start()) + 1, m.group(0), bool(re.match(r"\.[A-Za-z_]", after)),
                    after == ".." or bool(re.search(r"\.\.=?\s*$", before))))
        starts.add(m.start())
    for m in _FLOAT_START.finditer(code):
        if m.start() not in starts:
            line = code.count("\n", 0, m.start()) + 1
            raise ValueError(f"{module}:{line}: a float literal this reader does not model "
                             f"({code[m.start():m.start() + 16]!r})")
    return out


def float_literals():
    """[Lit] of every float literal in the spec's library code, in module and source order (float_literal_sites, with
    each raw text's decimal text, suffix and separator flag)."""
    def make():
        out = []
        for mod in modules():
            for line, raw, receiver, rng in float_literal_sites(mod):
                text, suffix, sep = _lit_parts(raw)
                out.append(Lit(mod, line, raw, text, suffix, sep, receiver, rng))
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


def _call_sites(module, pattern, nargs):
    """[{'line', 'fn', 'impl', ['name',] 'args'}] of the calls matching `pattern` (a regex ending at the call's `(`;
    its group 1, if it has one, is the `name`) in a module's library code, each argument's text whitespace-normalized;
    a call with another argument count raises."""
    src, code = module_src(module), module_code(module)
    blocks = _blocks(code)
    out = []
    for m in re.finditer(pattern, code):
        op = m.end() - 1
        args = split_top(src[op + 1:matching(code, op)])
        if len(args) != nargs:
            raise ValueError(f"{module}: {m.group(0)} with {len(args)} arguments")
        _, impl, fn = _scope_at(blocks, m.start())
        site = {"line": code.count("\n", 0, m.start()) + 1, "fn": fn, "impl": impl}
        if m.groups():
            site["name"] = m.group(1)
        site["args"] = [" ".join(a.split()) for a in args]
        out.append(site)
    return out


@fact("rustsrc.clamp_call_sites", over=lambda: [(m,) for m in modules()])
def clamp_call_sites(module):
    """[{'line', 'fn', 'impl', 'args'}] of every `.clamp(` call of a module's library code, in source order."""
    return _call_sites(module, r"\.clamp\(", 2)


@fact("rustsrc.clamp_or_calls")
def clamp_or_calls():
    """[{'module', 'line', 'fn', 'impl', 'name', 'args'}] of every `clamp_or(` and `clamp_or_f64(` call of the library
    code (types.rs:277, :289's helpers, whose definitions are not calls; four arguments each), in module and source
    order: gen.py's clamp_or rows."""
    return [{"module": mod, **c} for mod in modules() for c in _call_sites(mod, r"(?<!fn )\b(clamp_or(?:_f64)?)\(", 4)]


# The float methods whose calls libm_model.py's lowerings table accounts for (its SCANNED; class F (1)): every Rust
# f32 / f64 method that lowers to a libm call or needs a model of its own. libm_model.py requires SCANNED ⊆ this.
FLOAT_METHODS = ("exp", "exp2", "exp_m1", "ln", "log", "log2", "log10", "ln_1p", "powf", "powi", "sqrt", "cbrt",
                 "hypot", "sin", "cos", "tan", "sin_cos", "asin", "acos", "atan", "atan2", "sinh", "cosh", "tanh",
                 "asinh", "acosh", "atanh", "mul_add", "floor", "ceil", "round", "round_ties_even", "trunc", "fract",
                 "rem_euclid", "div_euclid", "gamma", "ln_gamma", "erf", "erfc", "recip", "to_degrees", "to_radians",
                 "signum", "abs_sub", "midpoint", "lerp")


@fact("rustsrc.float_method_sites")
def float_method_sites():
    """[(name, module, line)] of the library code's calls of FLOAT_METHODS (`.name(`, and a `f32::name` / `f64::name`
    path), then of every `%` (name '%': a float `%` is fmod; the operands' type is not read), per module in module
    order: the calls libm_model.py's --lowerings holds to its SITES_TEXT."""
    call = re.compile(r"\.\s*(" + "|".join(FLOAT_METHODS) + r")\s*\(")
    path = re.compile(r"\b(?:f32|f64)::(" + "|".join(FLOAT_METHODS) + r")\b")
    out = []
    for mod in modules():
        code = module_code(mod)
        for mt in list(call.finditer(code)) + list(path.finditer(code)):
            out.append((mt.group(1), mod, code.count("\n", 0, mt.start()) + 1))
        out += [("%", mod, code.count("\n", 0, k) + 1) for k, ch in enumerate(code) if ch == "%"]
    return out


def clamp_calls():
    """Every `.clamp(` call of the library code, in module and source order (see the module docstring): the sites
    (clamp_call_sites), each bound read as a literal where it is one."""
    def make():
        out = []
        for mod in modules():
            for c in clamp_call_sites(mod):
                lo, hi = _bound(c["args"][0]), _bound(c["args"][1])
                literal = lo is not None and hi is not None
                kind = None
                if literal:
                    if lo["kind"] != hi["kind"]:
                        raise ValueError(f"{mod}: .clamp({c['args'][0]}, {c['args'][1]}) mixes kinds")
                    kind = lo["kind"]
                out.append({"module": mod, "line": c["line"], "fn": c["fn"], "impl": c["impl"], "args": c["args"],
                            "lo": lo, "hi": hi, "literal": literal, "kind": kind})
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


# ── text and time: the sites text_ref.py and rfc3339_ref.py account for (M0 part 2c; ADR 014, D9, D10) ──

# The str, char, String, u8 and [u8] methods whose result depends on Unicode tables, UTF-8 (or UTF-16) decoding, a
# char boundary, or the whitespace, line, case, digit or number-text rules, read off Rust 1.100.0's library text
# (core/src/char/methods.rs and mod.rs, core/src/str/mod.rs and lossy.rs, core/src/slice/ascii.rs, alloc/src/str.rs and
# string.rs; every `pub fn` of those files was diffed against this list and STR_PATTERN_METHODS, and the rest read no
# text rule: pointers, lengths, capacity, unchecked slices, byte ranges, conversions that keep the bytes; core::str's
# from_utf8 family, in converts.rs, is here by name). text_method_sites records each call by name, and no receiver is
# read. Other types share some of these names ([u8]'s is_ascii,
# eq_ignore_ascii_case, make_ascii_*, trim_ascii*, escape_ascii and as_ascii; BufRead's lines; a slice's split_at and
# split_at_checked): such a call is recorded too, and text_ref.py's hand-read table classifies each site's receiver.
# 1.100's unstable case and property names (to_titlecase, is_titlecase, case, is_cased, is_case_ignorable,
# to_casefold_unnormalized, eq_ignore_case_unnormalized, is_assigned, …) are in it, so a use would be seen; Rust has no
# stable case folding. Left out, as names every collection shares (a name scan would record every HashMap and Vec
# call): a str's get, get_mut and get_unchecked (a slice by range, like `text[a..b]`, which str_pattern_sites' docstring
# leaves out too), and String's char-boundary edits drain, truncate, insert, remove, pop, retain and split_off (Vec's
# names; monitor.rs:209's `drain(..start)` cuts just after an ASCII terminator). Byte views (bytes, as_bytes, len) and
# repeat read no text rule.
TEXT_METHODS = (
    "to_lowercase", "to_uppercase", "to_titlecase", "to_ascii_lowercase", "to_ascii_uppercase", "make_ascii_lowercase",
    "make_ascii_uppercase", "eq_ignore_ascii_case", "to_casefold_unnormalized", "eq_ignore_case_unnormalized",
    "is_alphanumeric", "is_alphabetic", "is_numeric", "is_whitespace", "is_lowercase", "is_uppercase", "is_titlecase",
    "case", "is_cased", "is_case_ignorable", "is_control", "is_digit", "is_assigned", "is_default_ignorable",
    "is_private_use",
    "is_ascii", "is_ascii_alphabetic", "is_ascii_uppercase", "is_ascii_lowercase", "is_ascii_alphanumeric",
    "is_ascii_digit", "is_ascii_octdigit", "is_ascii_hexdigit", "is_ascii_punctuation", "is_ascii_graphic",
    "is_ascii_whitespace", "is_ascii_control", "as_ascii",
    "split_whitespace", "split_ascii_whitespace", "trim", "trim_start", "trim_end", "trim_left", "trim_right",
    "trim_ascii", "trim_ascii_start", "trim_ascii_end", "trim_matches", "trim_start_matches", "trim_end_matches",
    "trim_left_matches", "trim_right_matches", "lines", "lines_any",
    "chars", "char_indices", "into_chars", "len_utf8", "len_utf16", "encode_utf8", "encode_utf16", "is_char_boundary",
    "floor_char_boundary", "ceil_char_boundary", "split_at", "split_at_checked", "split_at_mut",
    "split_at_mut_checked", "to_digit", "from_digit", "from_u32", "from_u32_unchecked", "decode_utf16", "from_utf8",
    "from_utf8_mut", "from_utf8_lossy", "from_utf8_lossy_owned", "into_utf8_lossy", "from_utf8_unchecked",
    "from_utf8_unchecked_mut", "utf8_chunks", "from_utf16", "from_utf16_lossy", "from_utf16le", "from_utf16le_lossy",
    "from_utf16be", "from_utf16be_lossy", "parse",
    "escape_debug", "escape_default", "escape_unicode", "escape_ascii",
)
_TEXT_OWNERS = ("char", "str", "String", "u8", "[u8]")

# The str and String methods that take a pattern (Rust 1.100.0: every `pub fn … <P: Pattern>` of core/src/str/mod.rs,
# alloc/src/str.rs and alloc/src/string.rs; trim_matches and its kin are text only, in TEXT_METHODS), whose names Vec,
# slice, iterator, Option and range methods share (`find`, `contains`, `split`, `starts_with`, …): str_pattern_sites
# records every call by name, and text_ref.py's hand-read table says which are on text.
STR_PATTERN_METHODS = ("contains", "starts_with", "ends_with", "find", "rfind", "matches", "rmatches", "match_indices",
                       "rmatch_indices", "split", "rsplit", "split_inclusive", "split_terminator", "rsplit_terminator",
                       "splitn", "rsplitn", "split_once", "rsplit_once", "strip_prefix", "strip_suffix",
                       "strip_circumfix", "trim_prefix", "trim_suffix", "replace", "replacen", "remove_matches",
                       "replace_first", "replace_last")
_STR_OWNERS = ("str", "String")

# chrono 0.4.45's methods (src/time_delta.rs, datetime/mod.rs, traits.rs, offset/mod.rs, offset/utc.rs, round.rs;
# every `pub fn` of those files was diffed against this list): TimeDelta's readers, constructors and std conversions,
# Timelike and Datelike, DateTime's own, TimeZone's, MappedLocalTime's (single, earliest, latest, and_*), and the
# SubsecRound and DurationRound traits (round.rs; SubsecRound is in chrono::prelude). Left out are the names Rust's own
# types share and that say nothing of time (abs, new, zero, checked_add, checked_sub, checked_mul, checked_div, from,
# map, unwrap, offset, date, fmt, sum), and the operator and derive traits' methods (add, sub, add_assign, sub_assign,
# mul, div, neg, cmp, partial_cmp, eq, hash, default, from_str, serialize, deserialize): an operator on a DateTime is
# datetime_ops', and a derive is datetime_fields'. Several names are generic (timestamp, hour, second, time, format,
# day, year, seconds, single, is_zero, fix): chrono_sites records them by name, and rfc3339_ref.py's hand-read table
# says which are chrono's.
CHRONO_METHODS = (
    "num_weeks", "num_days", "num_hours", "num_minutes", "num_seconds", "num_milliseconds", "num_microseconds",
    "num_nanoseconds", "subsec_nanos", "subsec_micros", "subsec_millis", "as_seconds_f32", "as_seconds_f64",
    "weeks", "days", "hours", "minutes", "seconds", "milliseconds", "microseconds", "nanoseconds",
    "try_weeks", "try_days", "try_hours", "try_minutes", "try_seconds", "try_milliseconds", "is_zero", "to_std",
    "from_std", "max_value", "min_value",
    "hour", "hour12", "minute", "second", "nanosecond", "num_seconds_from_midnight", "year", "year_ce", "month",
    "month0", "day", "day0", "ordinal", "ordinal0", "weekday", "iso_week", "num_days_from_ce", "num_days_in_month",
    "quarter", "years_since", "with_year", "with_month", "with_month0", "with_day", "with_day0", "with_ordinal",
    "with_ordinal0", "with_hour", "with_minute", "with_second", "with_nanosecond", "with_time",
    "timestamp", "timestamp_millis", "timestamp_micros", "timestamp_nanos", "timestamp_nanos_opt",
    "timestamp_subsec_millis", "timestamp_subsec_micros", "timestamp_subsec_nanos", "signed_duration_since",
    "with_timezone", "timezone", "naive_utc", "naive_local", "date_naive", "time", "fixed_offset", "to_utc",
    "checked_add_signed", "checked_sub_signed", "checked_add_days", "checked_sub_days", "checked_add_months",
    "checked_sub_months", "to_rfc3339", "to_rfc3339_opts", "to_rfc2822", "format", "format_with_items",
    "format_localized", "format_localized_with_items", "parse_from_rfc3339", "parse_from_rfc2822", "parse_from_str",
    "parse_and_remainder", "from_timestamp", "from_timestamp_opt", "from_timestamp_millis", "from_timestamp_micros",
    "from_timestamp_nanos", "from_timestamp_secs", "from_naive_utc_and_offset", "from_utc", "from_local",
    "timestamp_opt", "timestamp_millis_opt", "with_ymd_and_hms", "from_utc_datetime", "from_local_datetime",
    "from_utc_date", "from_local_date", "datetime_from_str", "ymd", "ymd_opt", "yo", "yo_opt", "isoywd", "isoywd_opt",
    "from_offset", "offset_from_utc_date", "offset_from_utc_datetime", "offset_from_local_date",
    "offset_from_local_datetime", "fix", "single", "earliest", "latest", "and_time", "and_hms_opt",
    "and_hms_milli_opt", "and_hms_micro_opt", "and_hms_nano_opt",
    "trunc_subsecs", "round_subsecs", "duration_round", "duration_trunc", "duration_round_up",
)
# chrono's types and traits a path names (`Utc::now`, `chrono::Duration::hours`, `Datelike::ordinal0`): a path of one
# of them names a CHRONO_METHODS name, `now` or `today`, or chrono_sites refuses it. `Duration` is chrono's (TimeDelta's
# alias) or std::time's, told apart by its path (`std::time::Duration::from_secs`) or by the module's own `use`
# (storage.rs's `use std::time::Duration;`: its paths are std's, never sites).
_CHRONO_TYPES = ("Utc", "Local", "FixedOffset", "DateTime", "NaiveDateTime", "NaiveDate", "NaiveTime", "TimeDelta",
                 "Duration", "Timelike", "Datelike", "TimeZone", "SubsecRound", "DurationRound")
_CHRONO_TYPE_RE = re.compile(r"(?<![\w$])(" + "|".join(_CHRONO_TYPES) + r")\s*::")
# The prefixes a chrono type's path may carry, whitespace removed: none (the module's `use`), the crate's root, and its
# offset, naive and prelude modules. std's and core's `time::` mark std::time::Duration. Any other prefix (`prelude::`
# after `use chrono::prelude;`, `crate::mood::`, `self::`) is refused: the path is not chrono's by its text.
_CHRONO_PREFIXES = ("", "chrono::", "chrono::offset::", "chrono::naive::", "chrono::prelude::")
_STD_TIME_PREFIXES = ("std::time::", "core::time::")
_CHRONO_WORD = re.compile(r"\b(?:chrono|" + "|".join(_CHRONO_TYPES) + r")\b")
# A field type naming another chrono type than DateTime: datetime_fields does not model it. A `chrono::` path to
# DateTime or Utc (chrono::DateTime<chrono::offset::Utc>) is the modelled type and is read without its prefix first
# (_CHRONO_QUALIFIED); any other `chrono` left is another chrono item.
_OTHER_CHRONO = re.compile(r"\b(?:NaiveDateTime|NaiveDate|NaiveTime|TimeDelta|FixedOffset|Local|chrono)\b")
_CHRONO_QUALIFIED = re.compile(r"(?<![\w$])(?:::\s*)?chrono\s*::\s*(?:(?:offset|prelude)\s*::\s*)?"
                               r"(?=(?:DateTime|Utc)\b)")


def _alt(names):
    """A regex alternation of names, longest first (deterministic)."""
    return "|".join(sorted(names, key=lambda s: (-len(s), s)))


def _name_sites(code, names, owners=()):
    """[(name, offset)] of code's calls of `names`: `.name(` (`.name::<T>(` too) and, for each of `owners`, a path
    `owner::name` or `<owner>::name` (`<&owner>`, `<&mut owner>` too: a call or a fn value: `char::from_u32(..)`,
    `.map(str::trim)`, `<str>::to_lowercase(s)`, `<[u8]>::is_ascii(b)`; `std::str::from_utf8` reads as
    `str::from_utf8`), in source order; a range's end (`a..find(x)`) is no method call. code is masked (mask_literals),
    so text inside a literal is never a site."""
    alt = _alt(names)
    found = [(m.group(1), m.start()) for m in re.finditer(rf"(?<!\.)\.\s*({alt})\s*(?:::\s*<[^<>()]*>\s*)?\(",
                                                            code)]
    if owners:
        own = "|".join(re.escape(o) for o in sorted(owners, key=lambda s: (-len(s), s)))
        path = rf"(?:(?<![\w$])(?:{own})|<\s*(?:&\s*(?:mut\s+)?)?(?:{own})\s*>)\s*::\s*({alt})\b"
        found += [(m.group(1), m.start()) for m in re.finditer(path, code)]
    return sorted(found, key=lambda x: x[1])


def _sites_per_module(scan):
    """[(name, module, line)] of scan(module) ([(name, offset)] in module_code's offsets) over every module, in module
    order."""
    out = []
    for mod in modules():
        code = module_code(mod)
        out += [(name, mod, code.count("\n", 0, at) + 1) for name, at in scan(mod)]
    return out


@fact("rustsrc.text_method_sites")
def text_method_sites():
    """[(name, module, line)] of the library code's calls of TEXT_METHODS (`.name(`, and a `char::`, `str::`,
    `String::`, `u8::` or `[u8]` path, `<str>::name` too), per module in module order, each in source order: the text
    sites text_ref.py accounts for (ADR 014, D10). A name scan over module_code, which reads no receiver: a name that
    [u8] or BufRead shares (is_ascii, trim_ascii, lines, split_at) is recorded on them too, and text_ref.py's table
    classifies each receiver. A str's get and String's Vec-named edits are not recorded (TEXT_METHODS' comment)."""
    return _sites_per_module(lambda mod: _name_sites(module_code(mod), TEXT_METHODS, _TEXT_OWNERS))


@fact("rustsrc.str_pattern_sites")
def str_pattern_sites():
    """[(name, module, line)] of every call of STR_PATTERN_METHODS (`.name(`, and a `str::` or `String::` path,
    `<str>::name` too), per module in module order, each in source order. A pure name scan over module_code: Vec,
    slice, iterator, Option and range methods share these names, so most sites are not on text, and text_ref.py's
    hand-read table classifies each. Byte slicing at a char boundary (`text[start..i]` after char_indices, and a str's
    `get(range)`, a name every map and Vec shares) is not recorded."""
    return _sites_per_module(lambda mod: _name_sites(module_code(mod), STR_PATTERN_METHODS, _STR_OWNERS))


# The macros whose argument is a format string, with that argument's index (std's macros; tracing's take the first
# argument that is a string literal, after their fields: 'tracing'). Every other macro the library code calls must be
# in PLAIN_MACROS, which take none, or format_spec_sites refuses it.
FORMAT_MACROS = {"format": 0, "format_args": 0, "print": 0, "println": 0, "eprint": 0, "eprintln": 0, "panic": 0,
                 "unreachable": 0, "todo": 0, "unimplemented": 0, "write": 1, "writeln": 1, "assert": 1,
                 "debug_assert": 1, "assert_eq": 2, "assert_ne": 2, "debug_assert_eq": 2, "debug_assert_ne": 2,
                 "trace": "tracing", "debug": "tracing", "info": "tracing", "warn": "tracing", "error": "tracing"}
PLAIN_MACROS = ("vec", "matches", "params", "impl_display", "concat", "stringify", "include_str", "env", "cfg", "line",
                "file", "column", "module_path")
_MACRO_USE = re.compile(r"(?<![\w$:])((?:::\s*)?(?:\w+\s*::\s*)*\w+)!\s*([({\[])")
_ERROR_ATTR = re.compile(r"#\[\s*error\s*\(")
_LIT_CODE = re.compile(r'r(#*)"[ \n]*"\1|"[ \n]*"')
_TRACING_FIELD = re.compile(r"(?:[?%]\s*)?[\w.]+(?:\s*=\s*.+)?|(?:target|parent|name)\s*:.+", re.S)
_ESCAPES = {"n": "\n", "r": "\r", "t": "\t", "\\": "\\", "0": "\0", "'": "'", '"': '"'}
_FMT_ARG = re.compile(r"(?:\d+|[^\W\d]\w*)?")
_FMT_SPEC = re.compile(r"(?:[^{}][<^>]|[<^>])?[+-]?#?0?(?:\d+\$?|[^\W\d]\w*\$)?"
                       r"(?:\.(?P<prec>\d+\$?|[^\W\d]\w*\$|\*))?(?:\?|[xX]\?|[^\W\d]\w*)?", re.S)
_NAMED_ARG = re.compile(r"([^\W\d]\w*)\s*=(?![=>])")


def _str_units(lit):
    """[(char, offset)] of a string literal's value, each char with the offset in `lit` (the literal's source text,
    quotes included) of the text that wrote it: a raw string's contents as written; a string's escapes decoded (\\n,
    \\r, \\t, \\\\, \\0, \\', \\", \\xNN up to 0x7F, \\u{…}; a backslash before a newline skips the newline and the
    whitespace after it). A byte string, or any other escape, raises ValueError."""
    m = re.fullmatch(r'r(#*)"(.*)"\1', lit, re.S)
    if m:
        return [(c, m.start(2) + k) for k, c in enumerate(m.group(2))]
    if len(lit) < 2 or lit[0] != '"' or lit[-1] != '"':
        raise ValueError(f"not a string literal: {lit[:40]!r}")
    out, i, n = [], 1, len(lit) - 1
    while i < n:
        c = lit[i]
        if c != "\\":
            out.append((c, i))
            i += 1
            continue
        e = lit[i + 1]
        if e in _ESCAPES:
            out.append((_ESCAPES[e], i))
            i += 2
        elif e == "x" and re.fullmatch(r"[0-7][0-9a-fA-F]", lit[i + 2:i + 4]):
            out.append((chr(int(lit[i + 2:i + 4], 16)), i))
            i += 4
        elif e == "u" and re.match(r"\{[0-9a-fA-F][0-9a-fA-F_]*\}", lit[i + 2:]):
            u = re.match(r"\{([0-9a-fA-F][0-9a-fA-F_]*)\}", lit[i + 2:])
            digits = u.group(1).replace("_", "")
            cp = int(digits, 16)
            if len(digits) > 6 or cp > 0x10FFFF or 0xD800 <= cp <= 0xDFFF:
                raise ValueError(f"escape \\u{{{u.group(1)}}} is no scalar value")
            out.append((chr(cp), i))
            i += 2 + u.end()
        elif e in "\r\n":
            i += 1
            while i < n and lit[i] in " \t\r\n":
                i += 1
        else:
            raise ValueError(f"escape \\{e} in {lit[:40]!r} is not modelled")
    return out


def _placeholders(units):
    """[(argument, spec, star, offset)] of a format string's placeholders, from its units (_str_units): `{{` and `}}`
    are escapes, a placeholder is `{` [argument] [`:` spec] `}`; argument is '' (implicit), an integer or an identifier
    as written, spec the text after `:` ('' when none), star whether its precision is `.*` (it takes the next implicit
    argument too), offset its `{`'s. A spec outside Rust's grammar (std::fmt: [[fill]align][sign]['#']['0'][width]
    ['.' precision][type]), an argument that is not an integer or an identifier, and an unmatched `{` or `}` raise
    ValueError."""
    out, i, n = [], 0, len(units)
    while i < n:
        c = units[i][0]
        if c in "{}" and i + 1 < n and units[i + 1][0] == c:
            i += 2
            continue
        if c == "}":
            raise ValueError("an unmatched `}` in a format string")
        if c == "{":
            j = i + 1
            while j < n and units[j][0] not in "{}":
                j += 1
            if j >= n or units[j][0] != "}":
                raise ValueError("an unterminated placeholder in a format string")
            body = "".join(u[0] for u in units[i + 1:j])
            arg, _, spec = body.partition(":")
            sm = _FMT_SPEC.fullmatch(spec)
            if not _FMT_ARG.fullmatch(arg) or not sm:
                raise ValueError(f"placeholder {{{body}}} is outside Rust's format grammar")
            out.append((arg, spec, sm.group("prec") == "*", units[i][1]))
            i = j + 1
            continue
        i += 1
    return out


def _format_specs(units):
    """[(spec, offset)] of a format string's placeholders that carry a spec (the text after `:`, non-empty): the
    _placeholders with a spec, which raises on what it does not model."""
    return [(spec, at) for _, spec, _, at in _placeholders(units) if spec]


def _format_args(code, at, name, args):
    """The span (a, b) of a macro call's format string among its argument spans, or None when it has none (writeln!(s),
    assert!(c), a tracing event of fields only); a format-string position holding no string literal raises."""
    rule = FORMAT_MACROS[name]
    if rule == "tracing":
        for a, b in args:
            if _LIT_CODE.fullmatch(code[a:b]):
                return a, b
            if not _TRACING_FIELD.fullmatch(code[a:b]):
                raise ValueError(f"{name}!'s argument {code[a:b][:40]!r} before its message is not a field")
        return None
    if len(args) <= rule:
        return None
    a, b = args[rule]
    if not _LIT_CODE.fullmatch(code[a:b]):
        raise ValueError(f"{name}!'s format string at offset {at} is not a string literal: {code[a:b][:40]!r}")
    return a, b


def _format_strings(src, code):
    """[(a, b, rest, attr_end)] of one module's format strings, in source order: the string literal's span (a, b), the
    spans of the arguments after it (rest), and, for a thiserror attribute, the offset after its `]` (else None).
    Every call of a FORMAT_MACROS macro (path-qualified too: `tracing::warn!`; in a macro_rules body too) and every
    thiserror `#[error("…")]` attribute, whose first argument is a format string. A macro in neither FORMAT_MACROS nor
    PLAIN_MACROS raises."""
    out = []
    for m in _MACRO_USE.finditer(code):
        name = re.sub(r"\s+", "", m.group(1)).split("::")[-1]
        if name in PLAIN_MACROS:
            continue
        if name not in FORMAT_MACROS:
            raise ValueError(f"macro {m.group(1)}! is in neither FORMAT_MACROS nor PLAIN_MACROS")
        op = m.end() - 1
        args = _split_spans(code, op + 1, matching(code, op), False)
        span = _format_args(code, m.start(), name, args)
        if span:
            out.append((span[0], span[1], args[args.index(span) + 1:], None))
    for m in _ERROR_ATTR.finditer(code):
        op = m.end() - 1
        args = _split_spans(code, op + 1, matching(code, op), False)
        if not args or code[args[0][0]:args[0][1]] == "transparent":
            continue
        a, b = args[0]
        if not _LIT_CODE.fullmatch(code[a:b]):
            raise ValueError(f"#[error(…)] at offset {m.start()} has no format string: {code[a:b][:40]!r}")
        out.append((a, b, args[1:], matching(code, m.start() + 1) + 1))
    return sorted(out, key=lambda x: x[0])


def _format_sites(src, code):
    """[(spec, offset)] of one module's placeholders with a spec (format_spec_sites), in source order, over
    _format_strings."""
    out = [(spec, a + k) for a, b, _, _ in _format_strings(src, code)
           for spec, k in _format_specs(_str_units(src[a:b]))]
    return sorted(out, key=lambda x: x[1])


_ERROR_OWNER = re.compile(r"(?:pub(?:\s*\([^)]*\))?\s+)?(?:(struct|enum|union)\s+)?(\w+)\s*(?:<[^{(;]*>\s*)?")


def _error_members(code, pos):
    """The members of the variant or struct a thiserror attribute ending at pos is on (its other attributes,
    visibility and `struct` keyword skipped): {'0', '1', …} of a tuple, its field names for braces, none for a unit
    variant. An attribute on an enum or union, or on nothing a variant's grammar reads, raises."""
    _, _, p = _attrs_at(code, code, pos, len(code))
    m = _ERROR_OWNER.match(code, p)
    if not m or m.group(1) in ("enum", "union"):
        raise ValueError(f"#[error(…)] before offset {p} is on no variant or struct: {code[p:p + 40]!r}")
    q = _skip_ws(code, m.end(), len(code))
    if q >= len(code) or code[q] not in "({":
        return set()
    spans = _split_spans(code, q + 1, matching(code, q), True)
    if code[q] == "(":
        return {str(k) for k in range(len(spans))}
    names = set()
    for a, b in spans:
        _, _, f = _attrs_at(code, code, a, b)
        fm = re.compile(r"(?:pub(?:\s*\([^)]*\))?\s+)?(\w+)\s*:(?!:)").match(code, f, b)
        if not fm:
            raise ValueError(f"#[error(…)]'s field {code[a:b][:40]!r} is not modelled")
        names.add(fm.group(1))
    return names


def _format_placeholders(src, code):
    """[(spec, arg, offset, how)] of one module's placeholders (format_placeholders), in source order: the argument
    each formats, as Rust's format_args! and thiserror resolve it. Implicit (`{}`) and indexed (`{0}`) placeholders
    take the positional arguments after the format string, a `.*` precision the next implicit one first (a `N$` or
    `name$` width or precision is the spec's text, no row); a name takes the named argument `name = expr` when there
    is one, else it is an inline capture of that name. In a thiserror attribute, an index or a name that is a member
    of its variant or struct is that field, written with thiserror's shorthand ('.0', '.value'). arg is the text,
    normalized (_norm), and how says which: an argument's ('arg'), the captured name ('capture') or the field
    ('field'). A placeholder with no argument to take raises."""
    out = []
    for a, b, rest, attr_end in _format_strings(src, code):
        pos, named = [], {}
        for sa, sb in rest:
            nm = _NAMED_ARG.match(code, sa, sb)
            if nm:
                va = _skip_ws(code, nm.end(), sb)
                named[nm.group(1)] = _norm(src[va:sb], code[va:sb])
            else:
                pos.append(_norm(src[sa:sb], code[sa:sb]))
        members = set() if attr_end is None else _error_members(code, attr_end)
        k = 0
        for arg, spec, star, at in _placeholders(_str_units(src[a:b])):
            if star:
                if k >= len(pos):
                    raise ValueError(f"placeholder {{{arg}:{spec}}} at offset {a + at}: no argument for its precision")
                k += 1
            how = "arg"
            if arg == "":
                if k >= len(pos):
                    raise ValueError(f"placeholder {{:{spec}}} at offset {a + at}: no argument left for it")
                value, k = pos[k], k + 1
            elif arg in members and arg not in named:
                value, how = "." + arg, "field"
            elif arg.isdigit():
                if int(arg) >= len(pos):
                    raise ValueError(f"placeholder {{{arg}:{spec}}} at offset {a + at}: no argument {arg}")
                value = pos[int(arg)]
            elif arg in named:
                value = named[arg]
            else:
                value, how = arg, "capture"
            out.append((spec, value, a + at, how))
    return sorted(out, key=lambda x: x[2])


@fact("rustsrc.format_spec_sites")
def format_spec_sites():
    """[(spec, module, line)] of every placeholder with a format spec (`{:.1}` → '.1', `{x:02}` → '02', `{:?}` → '?')
    in the library code's format strings: the string literal a format!, write!, writeln!, print!, println!, eprint!,
    eprintln!, panic!, format_args!, assert! (and kin) or tracing macro takes as its format string, in a macro_rules
    body too, and thiserror's `#[error("…")]`; read from module_src (literals intact, escapes decoded), per module in
    module order, each in source order. `{{` and `}}` are escapes; a placeholder without a spec is not recorded here
    (format_placeholders records every placeholder, with its argument). The line is the placeholder's `{`.
    text_ref.py's {:.N} printer accounts for these sites (ADR 014, Text 4)."""
    return _sites_per_module(lambda mod: _format_sites(module_src(mod), module_code(mod)))


_DESC_FNS = ("trait_level_name", "trait_behavior")
_DESC_ARM = re.compile(r'\(TraitKind::(\w+),\s*TraitLevel::(\w+)\)\s*=>\s*\{?\s*"([^"\\]*)"\s*,?\s*\}?')


@fact("rustsrc.trait_descriptions")
def trait_descriptions():
    """{fn: [(kind, level, text)]} of traits/descriptions.rs's two tables, each in source order (M2; the generated
    src/traits_data.cyr): `trait_level_name`'s `(TraitKind::K, TraitLevel::L) => "text"` arms, and `trait_behavior`'s,
    whose `(_, TraitLevel::Balanced) => return None` arm and early `if level == TraitLevel::Balanced { return None; }`
    are checked here and recorded as no arm. Each text is one plain literal with no escape (ValueError otherwise), and
    every arm of each match is read: the body's `=>` count must equal the arms read (plus the Balanced arm)."""
    src = module_src("traits/descriptions")
    out = {}
    for i, fn in enumerate(_DESC_FNS):
        a = src.index(f"pub fn {fn}(")
        b = src.index(f"pub fn {_DESC_FNS[i + 1]}(") if i + 1 < len(_DESC_FNS) else len(src)
        body = src[a:b]
        arms = [(m.group(1), m.group(2), m.group(3)) for m in _DESC_ARM.finditer(body)]
        extra = 0
        if fn == "trait_behavior":
            if "if level == TraitLevel::Balanced {" not in body or "(_, TraitLevel::Balanced) => return None" not in body:
                raise ValueError("trait_behavior: its Balanced return None is not where the reader expects it")
            extra = 1
        if body.count("=>") != len(arms) + extra:
            raise ValueError(f"{fn}: {body.count('=>')} arms, {len(arms)} read")
        if len(set((k, lv) for k, lv, _ in arms)) != len(arms):
            raise ValueError(f"{fn}: a (kind, level) pair twice")
        out[fn] = arms
    return out


_PREAMBLE_PIECE = re.compile(r's\.push_str\("((?:[^"\\]|\\n)*)"\);'
                             r'|writeln!\(s, "([^"\\]*)", layer, layer\.description\(\)\);')
_TEMPLATE_LAYER = re.compile(r'\(\s*IdentityLayer::(\w+),\s*"([^"\\]*)",?\s*\)')


@fact("rustsrc.archetype_tables")
def archetype_tables():
    """archetype.rs's static text (M4 part 1; the generated src/archetype_data.cyr), each text a plain literal as the
    source writes it (its `\\n` escapes kept): 'description', [(layer, text)] of `IdentityLayer::description`;
    'preamble', the ordered pieces of `compose_preamble`, ('text', literal) for a `push_str` and ('layers', format)
    for the loop's `writeln!` over `IdentityLayer::ALL` with the layer and its description; 'templates', [(fn, name,
    description, [(layer, text)])] of the `template_*` fns in source order; 'list', `list_templates`' names; 'get',
    [(name, fn)] of `get_template`'s arms. Every arm, piece and pair is read: each body's own count of them must equal
    what was read (ValueError otherwise)."""
    src = module_src("archetype")

    def body(head):
        at = src.index(head)
        o = src.index("{", at)
        return src[o + 1:matching(src, o)]
    desc = re.findall(r'Self::(\w+) => "([^"\\]*)",', body("pub fn description(self)"))
    if body("pub fn description(self)").count("=>") != len(desc):
        raise ValueError("IdentityLayer::description: an arm was not read")
    pre, b = [], body("pub fn compose_preamble()")
    for m in _PREAMBLE_PIECE.finditer(b):
        pre.append(("text", m.group(1)) if m.group(1) is not None else ("layers", m.group(2)))
    if b.count("push_str(") + b.count("writeln!(") + b.count("write!(") != len(pre):
        raise ValueError("compose_preamble: a piece was not read")
    if [k for k, _ in pre].count("layers") != 1 or "for &layer in IdentityLayer::ALL {" not in b:
        raise ValueError("compose_preamble: its loop over the layers is not where the reader expects it")
    temps = []
    for m in re.finditer(r"pub fn (template_\w+)\(\) -> ArchetypeTemplate \{", src):
        tb = body(m.group(0)[:-1])
        n = re.search(r'name: "([^"\\]*)",', tb)
        d = re.search(r'description: "([^"\\]*)",', tb)
        pairs = [(x.group(1), x.group(2)) for x in _TEMPLATE_LAYER.finditer(tb)]
        if not n or not d or not pairs or tb.count("IdentityLayer::") != len(pairs):
            raise ValueError(f"{m.group(1)}: a field or a layer was not read")
        temps.append((m.group(1), n.group(1), d.group(1), pairs))
    names = re.findall(r'"([^"\\]*)"', body("pub fn list_templates()"))
    gb = body("pub fn get_template(")
    arms = re.findall(r'"([^"\\]*)" => Some\((template_\w+)\(\)\),', gb)
    if gb.count("=>") != len(arms) + 1 or "_ => None," not in gb:
        raise ValueError("get_template: an arm was not read")
    return {"description": desc, "preamble": pre, "templates": temps, "list": names, "get": arms}


@fact("rustsrc.preset_tables")
def preset_tables():
    """presets.rs's static data (M4 part 2; the generated src/presets_data.cyr): 'presets', one dict a preset fn in
    source order: 'fn', 'id', 'name', 'summary', 'profile' (the profile's name), 'description', 'traits' [(kind,
    level)] as `set_trait` sets them and 'identity' [(layer, text)] as `set` sets them; 'list', `list_presets`' ids;
    'get', [(id, fn)] of `get_preset`'s arms. A text is its literal with each line continuation (a backslash, a newline
    and the next line's leading whitespace) taken out; any other escape is refused, and each body's own count of its
    calls must equal what was read (ValueError otherwise)."""
    src = module_src("presets")
    lit = r'"((?:[^"\\]|\\\n\s*)*)"'

    def text(x):
        return re.sub(r"\\\n\s*", "", x)

    def body(head):
        at = src.index(head)
        o = src.index("{", at)
        return src[o + 1:matching(src, o)]
    out = []
    for m in re.finditer(r"\nfn (\w+)\(\) -> PersonalityPreset \{", src):
        b = body(m.group(0)[1:-1])
        one = {"fn": m.group(1)}
        for key, pat in (("id", r"\bid: " + lit), ("name", r"\bname: " + lit), ("summary", r"\bsummary: " + lit),
                         ("profile", r"PersonalityProfile::new\(" + lit + r"\)"),
                         ("description", r"profile\.description\s*=\s*Some\(" + lit + r"\.into\(\)\)")):
            found = re.findall(pat, b)
            if len(found) != 1:
                raise ValueError(f"presets {m.group(1)}: {key} read {len(found)} times")
            one[key] = text(found[0])
        one["traits"] = re.findall(r"profile\.set_trait\(TraitKind::(\w+), TraitLevel::(\w+)\);", b)
        one["identity"] = [(k, text(x)) for k, x in
                           re.findall(r"identity\.set\(\s*IdentityLayer::(\w+),\s*" + lit + r",?\s*\);", b)]
        if b.count("set_trait(") != len(one["traits"]) or b.count("identity.set(") != len(one["identity"]):
            raise ValueError(f"presets {m.group(1)}: a trait or a layer was not read")
        out.append(one)
    gb = body("pub fn get_preset(")
    arms = re.findall(r'"([^"\\]*)" => Some\((\w+)\(\)\),', gb)
    if gb.count("=>") != len(arms) + 1 or "_ => None," not in gb:
        raise ValueError("get_preset: an arm was not read")
    return {"presets": out, "list": re.findall(r'"([^"\\]*)"', body("pub fn list_presets()")), "get": arms}


@fact("rustsrc.zodiac_tables")
def zodiac_tables():
    """zodiac.rs's static data (M8; the generated src/zodiac_data.cyr): 'signs', [(sign, [(kind, level)])] as
    `sign_profile`'s arms call `set_trait`, and 'venus', [(element, [(add fn, name, description, strength)])] as
    `venus_spirit`'s arms add them, both in source order. An escape in a text is refused, and each body's own count of
    its calls must equal what was read (ValueError otherwise)."""
    src = module_src("zodiac")

    def arms(head, pat):
        at = src.index(head)
        o = src.index("{", at)
        b = src[o + 1:matching(src, o)]
        out = []
        for m in re.finditer(pat, b):
            i = m.end() - 1
            out.append((m.group(1), b[i + 1:matching(b, i)]))
        if b.count("=> {") != len(out):
            raise ValueError(f"zodiac {head}: an arm was not read")
        return out
    signs = []
    for sign, b in arms("pub fn sign_profile(", r"ZodiacSign::(\w+) => \{"):
        got = re.findall(r"p\.set_trait\((\w+), (\w+)\);", b)
        if b.count("set_trait(") != len(got):
            raise ValueError(f"zodiac {sign}: a trait was not read")
        signs.append((sign, got))
    venus = []
    for element, b in arms("fn venus_spirit(", r"Element::(\w+) => \{"):
        got = re.findall(r'spirit\.(add_\w+)\(\s*"([^"\\]*)",\s*"([^"\\]*)",\s*([\d.]+),?\s*\);', b)
        if b.count("spirit.add_") != len(got):
            raise ValueError(f"zodiac {element}: an element of the spirit was not read")
        venus.append((element, got))
    return {"signs": signs, "venus": venus}


@fact("rustsrc.format_placeholders")
def format_placeholders():
    """[(spec, arg, module, line)] of every placeholder in the library code's format strings (format_spec_sites'
    strings), with or without a spec: spec '' for Display (`{}`, `{name}`, `{0}`), and arg the argument it formats as
    _format_placeholders resolves it: the expression's text ('self.0', 'members.len()', 'p.intensity'), an inline
    capture's name ('layer'), or a thiserror field ('.value', '.0'). Per module in module order, each in source order;
    the line is the placeholder's `{`. Its rows with a spec are format_spec_sites' (the self-test holds the two
    together). The type of each argument is read by hand where a tool accounts for the text: an f32 or f64 `{}` is the
    shortest form (display_float; src/text.cyr's _bhv_text_float), an integer's `{}` its decimal text (ADR 014, Text 4).
    tracing's fields
    (`k = v`, `?v`, `%v`) are no placeholders and are not recorded: their text is the log's (D12)."""
    out = []
    for mod in modules():
        code = module_code(mod)
        out += [(spec, arg, mod, code.count("\n", 0, at) + 1)
                for spec, arg, at, _ in _format_placeholders(module_src(mod), code)]
    return out


def _use_leaves(code, lo, hi, prefix=""):
    """[(path, alias or None, offset)] of the leaves of the use tree code[lo:hi] (the text after `use`, without its
    `;`): `a::{b, c::d as e}` → a::b, a::c::d as e; the path's whitespace removed, a leading `::` dropped."""
    a = _skip_ws(code, lo, hi)
    k = code.find("{", a, hi)
    if k >= 0:
        head = re.sub(r"\s+", "", code[a:k])
        close = matching(code, k)
        if code[close + 1:hi].strip() or not re.fullmatch(r"(?:::)?(?:\w+::)*", head):
            raise ValueError(f"use tree {code[a:hi][:60]!r} is not modelled")
        out = []
        for sa, sb in _split_spans(code, k + 1, close, False):
            out += _use_leaves(code, sa, sb, prefix + head)
        return out
    m = re.fullmatch(r"((?:::\s*)?(?:\w+\s*::\s*)*(?:\w+|\*))(?:\s+as\s+(\w+))?\s*", code[a:hi])
    if not m:
        raise ValueError(f"use tree {code[a:hi][:60]!r} is not modelled")
    return [(re.sub(r"\s+", "", prefix + m.group(1)).removeprefix("::"), m.group(2), a)]


def _uses(code):
    """[(path, alias, offset, (start, end))] of every leaf of every `use` declaration in code (at any depth: a fn's own
    `use` too), with its declaration's span."""
    out = []
    for m in re.finditer(r"(?<![\w$])use\s", code):
        end = _end_semi(code, m.end(), len(code))
        out += [(p, al, at, (m.start(), end)) for p, al, at in _use_leaves(code, m.end(), end)]
    return out


def _chrono_sites(code):
    """[(name, offset)] of one module's uses of chrono's API (chrono_sites), in source order."""
    uses = _uses(code)
    found = []
    for path, alias, at, _ in uses:
        if path == "chrono" or path.startswith("chrono::"):
            if alias:
                raise ValueError(f"`use {path} as {alias}` at offset {at}: a renamed chrono item would hide its path "
                                 f"calls from the scan")
            found.append(("use:" + (path[len("chrono::"):] if path != "chrono" else "self"), at))
    bound = {("std" if p in ("std::time::Duration", "core::time::Duration") else "chrono")
             for p, al, _, _ in uses if (al or p.split("::")[-1]) == "Duration"
             and p in ("std::time::Duration", "core::time::Duration", "chrono::Duration", "chrono::TimeDelta")}
    spans = [s for _, _, _, s in uses]
    for ty, name, at, prefix in _chrono_paths(code, spans):
        if ty == "Duration" and prefix in _STD_TIME_PREFIXES:
            continue
        if prefix not in _CHRONO_PREFIXES:
            raise ValueError(f"path {prefix}{ty}::{name} at offset {at}: the prefix `{prefix}` is not chrono's by its "
                             f"text (one of {', '.join(repr(p) for p in _CHRONO_PREFIXES)}), so the path is not "
                             f"modelled")
        if ty == "Duration" and not prefix:
            if len(bound) != 1:
                raise ValueError(f"`Duration::{name}` at offset {at}: the module's `use` binds Duration to "
                                 f"{sorted(bound) or 'nothing'}, not to one of std's or chrono's")
            if bound == {"std"}:
                continue
        if name not in CHRONO_METHODS and name not in ("now", "today"):
            raise ValueError(f"chrono path {ty}::{name} at offset {at} is not modelled")
        found.append((f"{ty}::{name}", at))
    found += _name_sites(code, CHRONO_METHODS)
    return sorted(found, key=lambda x: x[1])


def _angle_close(code, lt):
    """The index of the `>` closing the `<` at lt (the `>` of `->` and `=>` not counted), or None when a `;`, `{` or
    `}` comes first."""
    depth = 0
    for k in range(lt, len(code)):
        c = code[k]
        if c == "<":
            depth += 1
        elif c == ">" and code[k - 1] not in "-=":
            depth -= 1
            if depth == 0:
                return k
        elif c in ";{}":
            return None
    return None


def _angle_start(code, gt):
    """The index of the `<` the `>` at gt closes (as _angle_close, backwards), or None."""
    depth = 0
    for k in range(gt, -1, -1):
        c = code[k]
        if c == ">" and (k == 0 or code[k - 1] not in "-="):
            depth += 1
        elif c == "<":
            depth -= 1
            if depth == 0:
                return k
        elif c in ";{}":
            return None
    return None


def _path_prefix(code, at):
    """(start, prefix) of the path segments ending at `at`: ('chrono::offset::' with its whitespace removed, a leading
    `::` dropped when a segment follows it), '' when none. A segment after a `>` (`<T as U>::`, `Vec<T>::`) or a lone
    leading `::` gives the prefix `<…>::` or `::`, which no table holds."""
    k, segs = at, ""
    while True:
        j = k
        while j > 0 and code[j - 1].isspace():
            j -= 1
        if j < 2 or code[j - 2:j] != "::":
            return k, segs
        e = j - 2
        while e > 0 and code[e - 1].isspace():
            e -= 1
        i = e
        while i > 0 and (code[i - 1].isalnum() or code[i - 1] in "_$"):
            i -= 1
        if i == e:
            if e > 0 and code[e - 1] == ">":
                return e - 1, "<…>::" + segs
            return (j - 2, segs) if segs else (j - 2, "::")
        segs = code[i:e] + "::" + segs
        k = i


def _chrono_paths(code, spans):
    """[(type, name, offset, prefix)] of every path of a chrono type or trait (_CHRONO_TYPES) in masked code outside
    the `use` declarations' spans, in source order: `Utc::now` → ('Utc', 'now', its offset, ''),
    `::chrono::offset::Utc::now` → ('Utc', 'now', the offset of its first `::`, 'chrono::offset::'), a turbofish
    skipped (`DateTime::<Utc>::from_timestamp`); the offset is the path's first segment's. A type followed by `::` and
    no name raises. So does a qualified or generic path whose angle brackets name a chrono item (`<chrono::Utc as
    chrono::TimeZone>::timestamp_opt`, `<DateTime<Utc>>::from`, `DateTime<Utc>::MIN_UTC`): its type is not read from
    its text. A turbofish of another type (`Vec::<DateTime<Utc>>::new`) only mentions one."""
    out = []
    for m in _CHRONO_TYPE_RE.finditer(code):
        if any(a <= m.start() < b for a, b in spans):
            continue
        ty = m.group(1)
        p = _skip_ws(code, m.end(), len(code))
        if p < len(code) and code[p] == "<":
            close = _angle_close(code, p)
            nm = None if close is None else re.compile(r"\s*::\s*(\w+)\b").match(code, close + 1)
        else:
            nm = re.compile(r"(\w+)\b").match(code, p)
        if not nm:
            raise ValueError(f"path {ty}::{code[p:p + 20]!r} at offset {m.start()} is not modelled")
        start, prefix = _path_prefix(code, m.start())
        out.append((ty, nm.group(1), start, prefix))
    for m in re.finditer(r">\s*::\s*\w", code):
        gt = m.start()
        if (gt > 0 and code[gt - 1] in "-=") or any(a <= gt < b for a, b in spans):
            continue
        lt = _angle_start(code, gt)
        if lt is None or not _CHRONO_WORD.search(code, lt + 1, gt):
            continue
        j = lt
        while j > 0 and code[j - 1].isspace():
            j -= 1
        if code[j - 2:j] == "::":
            continue
        i = j
        while i > 0 and (code[i - 1].isalnum() or code[i - 1] == "_"):
            i -= 1
        if i < j and code[i:j] not in _CHRONO_TYPES:
            continue
        at = i if i < j else lt
        raise ValueError(f"path `{_norm(code[at:gt + 1])}::…` at offset {at}: a qualified or generic path naming "
                         f"chrono's items is not modelled")
    return sorted(out, key=lambda x: x[2])


@fact("rustsrc.chrono_sites")
def chrono_sites():
    """[(name, module, line)] of every import, path and CHRONO_METHODS call of chrono's API in the library code, per
    module in module order, each in source order: each leaf of a `use chrono::…` declaration ('use:DateTime',
    'use:Timelike'; a rename is refused, since it would hide its paths), every path of a chrono type or trait
    ('Utc::now', 'Duration::hours', 'DateTime::from_timestamp', 'Datelike::ordinal0'; with no prefix, or through
    `chrono::`, `::chrono::` or chrono's offset, naive or prelude module), and every `.name(` call of CHRONO_METHODS
    ('num_milliseconds', 'timestamp', 'ordinal0'), by name: generic names (timestamp, hour, second, format, time,
    single, is_zero) are recorded too, for rfc3339_ref.py's hand-read table. A type mention (`DateTime<Utc>`) is not a
    site: a field's type is datetime_fields'. `Duration::` paths through std::time or core::time, or in a module whose
    `use` binds Duration to std::time's (storage.rs's `Duration::from_secs`), are std's and not recorded; an unbound or
    doubly bound `Duration::` path raises. Refused (unmodelled): a path of a chrono type through any other prefix
    (`prelude::Utc::now()` after `use chrono::prelude;`, `crate::mood::Utc::now()`), a qualified or generic path whose
    angle brackets name a chrono item (`<chrono::Utc as chrono::TimeZone>::timestamp_opt`), and a path to a name
    outside CHRONO_METHODS, `now` and `today`. What a DateTime value meets beyond these (an operator, a format argument,
    a method outside CHRONO_METHODS: `now - then`, `now < then`, `now.to_string()`) is datetime_ops'."""
    return _sites_per_module(lambda mod: _chrono_sites(module_code(mod)))


def _items_with_locals(src, code):
    """The items of a module (_items), with the structs, enums and unions declared in its fns' bodies (walked as
    items: kind, name, attrs, body, …)."""
    raw = _items(src, code)
    line_of = _line_index(code)
    for fn in [x for x in raw if x["kind"] == "fn" and x["body"]]:
        o, c = fn["body"]
        for m in _LOCAL_TYPE.finditer(code, o + 1, c):
            k, ch = _end_head(code, m.end(), c)
            _walk(src, code, m.start(), matching(code, k) + 1 if ch == "{" else k + 1,
                  {"cfg": fn["cfg"], "mods": fn["mods"], "impl": None, "trait": None}, raw, line_of)
    return raw


def _datetime_fields(module, src, code):
    """[(module, struct, field, type_text, serde_attrs, derives)] of one module's struct fields whose type mentions
    DateTime (datetime_fields), in source order."""
    raw = _items_with_locals(src, code)
    line_of = _line_index(code)
    chrono_duration = any(p in ("chrono::Duration", "chrono::TimeDelta", "chrono::*", "chrono::prelude::*")
                          for p, _, _, _ in _uses(code))
    out = []
    for it in sorted(raw, key=lambda x: x["at"]):
        kind = it["kind"]
        if kind == "type" and re.search(r"\bDateTime\b", it["sig"]):
            raise ValueError(f"{module}:{it['line']}: a type alias of DateTime is not modelled")
        if kind == "enum" and it["body"]:
            for v in _members(src, code, it["body"][0] + 1, it["body"][1], False, line_of, it, "variant", it["name"]):
                if re.search(r"\bDateTime\b", v["sig"]):
                    raise ValueError(f"{module}:{v['line']}: a DateTime in enum variant {it['name']}::{v['name']} is "
                                     f"not modelled")
        if kind not in ("struct", "union"):
            continue
        if it["body"]:
            fields = _members(src, code, it["body"][0] + 1, it["body"][1], True, line_of, it, "field", it["name"])
        else:
            po = code.find("(", it["at"], it["head_end"])
            fields = [] if po < 0 else _members(src, code, po + 1, matching(code, po), True, line_of, it, "field",
                                                it["name"], tuple_fields=True)
        for f in fields:
            named = r"\w+\s*:\s*" if not f["name"].isdigit() else ""
            ty = re.fullmatch(r"(?:pub(?:\([^)]*\))?\s+)?" + named + r"(.+)", f["sig"], re.S).group(1)
            bare = _CHRONO_QUALIFIED.sub("", ty)
            if _OTHER_CHRONO.search(bare) or (chrono_duration and re.search(r"\bDuration\b", ty)):
                raise ValueError(f"{module}:{f['line']}: field {it['name']}.{f['name']}: {ty} is not modelled")
            if not re.search(r"\bDateTime\b", ty):
                continue
            if f.get("cfg"):
                raise ValueError(f"{module}:{f['line']}: a cfg-gated DateTime field is not modelled")
            sattrs = it["attrs"]
            if any(a.startswith("serde(") or ("derive" in a and not a.startswith("derive(")) or
                   ("serde" in a and not a.startswith("derive(")) for a in sattrs):
                raise ValueError(f"{module}:{it['line']}: struct {it['name']}'s attributes {sattrs} are not modelled "
                                 f"(a struct-level serde attribute or a cfg_attr derive)")
            fattrs = f.get("attrs", [])
            if any("serde" in a and not a.startswith("serde(") for a in fattrs):
                raise ValueError(f"{module}:{f['line']}: field {it['name']}.{f['name']}'s attributes {fattrs} are not "
                                 f"modelled")
            derives = ", ".join(a[len("derive("):-1] for a in sattrs if a.startswith("derive("))
            serde = " ".join(f"#[{a}]" for a in fattrs if a.startswith("serde("))
            out.append((module, it["name"], f["name"], ty, serde, derives))
    return out


@fact("rustsrc.datetime_fields")
def datetime_fields():
    """[(module, struct, field, type_text, serde_attrs, derives)] of every struct field of the library code whose type
    mentions DateTime (`DateTime<Utc>`, `Option<DateTime<Utc>>`, `Vec<…>`; a struct declared in a fn body too), per
    module in module order, each in source order: type_text normalized (_norm), serde_attrs the field's `#[serde(…)]`
    attributes as written, normalized ('' if none), derives its struct's derive list, normalized ('Debug, Clone,
    Serialize, Deserialize'). chrono's serde writes and reads these fields as RFC 3339 (ADR 014, Time 2), so
    rfc3339_ref.py accounts for each. A `chrono::` path to DateTime or Utc (`chrono::DateTime<chrono::Utc>`, through
    chrono's offset or prelude module too) is the modelled type, recorded as written. Refused (unmodelled): a DateTime
    in an enum variant or a type alias, a field of another chrono type (NaiveDateTime, NaiveDate, NaiveTime, TimeDelta,
    chrono's Duration, FixedOffset, Local, or any other `chrono::` path), a cfg-gated DateTime field, a struct-level
    serde attribute or a cfg_attr derive on a struct holding one. A DateTime outside a field (a parameter, a local) is
    not a field: datetime_ops reads those."""
    return [row for mod in modules() for row in _datetime_fields(mod, module_src(mod), module_code(mod))]




# ── DateTime operations: what a DateTime value meets beyond chrono's API ──

_DT_PATH = r"(?:(?:::\s*)?chrono\s*::\s*(?:(?:offset|prelude)\s*::\s*)?)?"
# A binding typed as a DateTime: a fn parameter, a `let` or a closure parameter, `name: DateTime<…>` (by reference
# too; through a chrono:: path too). Group 2 is its `DateTime`.
_DT_BIND = re.compile(r"(?<![\w$.])(?:mut\s+)?([^\W\d]\w*)\s*:(?!:)\s*(?:&\s*(?:'\w+\s+)?(?:mut\s+)?)?" + _DT_PATH
                      + r"(DateTime)\s*<[^<>]*>(?![\w<>])")
_UTC_NOW = re.compile(r"(?<![\w$:])" + _DT_PATH + r"Utc\s*::\s*now\s*\(\s*\)")
_FN_ITEM = re.compile(r"(?<![\w$])fn\s+([^\W\d]\w*)")
_LET = re.compile(r"(?<![\w$])let\s+(?:mut\s+)?([^\W\d]\w*)\s*=(?![=>])")
_METHOD_AFTER = re.compile(r"\s*\.\s*([^\W\d]\w*)\s*(?:::\s*<[^<>]*>\s*)?\(")
# Longest first, so `..=` is never read as `..` and `<=` never as `<`.
_DT_OPERATORS = ("..=", "..", "<=", ">=", "==", "!=", "+=", "-=", "<", ">", "+", "-")
_KEYWORDS = ("if", "while", "match", "return", "in", "else", "let", "move", "break", "for", "loop", "await", "yield",
             "as", "mut", "ref", "where", "unsafe")


def _open_of(code, close):
    """The index of the bracket the `)`, `]` or `}` at close closes (masked code), scanning back."""
    pair = {")": "(", "]": "[", "}": "{"}[code[close]]
    depth = 0
    for k in range(close, -1, -1):
        if code[k] == code[close]:
            depth += 1
        elif code[k] == pair:
            depth -= 1
            if depth == 0:
                return k
    raise ValueError("unbalanced bracket")


def _back_ws(code, k):
    while k > 0 and code[k - 1].isspace():
        k -= 1
    return k


def _word_before(code, k):
    """The identifier ending at k (whitespace before k skipped), or ''."""
    j = _back_ws(code, k)
    i = j
    while i > 0 and (code[i - 1].isalnum() or code[i - 1] in "_$"):
        i -= 1
    return code[i:j]


def _chain_start(code, dot):
    """The start of the postfix chain (`self.beliefs[i]`, `f(x)`, `b`) whose member the `.` at dot reads."""
    k = dot
    while True:
        j = _back_ws(code, k)
        if j > 0 and code[j - 1] in ")]":
            k = _open_of(code, j - 1)
            continue
        i = j
        while i > 0 and (code[i - 1].isalnum() or code[i - 1] in "_$"):
            i -= 1
        if i == j:
            return k
        k = i
        h = _back_ws(code, k)
        if h > 0 and code[h - 1] == ".":
            k = h - 1
        elif h > 1 and code[h - 2:h] == "::":
            k = h - 2
        else:
            return k


def _op_after(code, e):
    """(operator, offset) of the binary operator after an operand ending at e (whitespace skipped), or None: `->`,
    `=>`, `<<`, `>>`, `<<=`, `>>=` and `=` are none."""
    k = _skip_ws(code, e, len(code))
    for op in _DT_OPERATORS:
        if code.startswith(op, k):
            nxt = code[k + len(op):k + len(op) + 1]
            if (op in ("<", ">") and nxt in ("<", ">")) or (op == "-" and nxt == ">"):
                return None
            return op, k
    return None


def _op_before(code, s):
    """(operator, offset) of the binary operator before an operand starting at s, or None: a unary `-`, `->`, `=>`
    and a shift are none; `..` and `..=` count with no left operand (`..now`)."""
    j = _back_ws(code, s)
    for op in _DT_OPERATORS:
        k = j - len(op)
        if k < 0 or code[k:j] != op:
            continue
        prev = code[k - 1] if k > 0 else ""
        if (op in ("<", ">") and prev in ("<", ">", "-", "=")) or (op == "<=" and prev == "<") or \
                (op == ">=" and prev == ">") or (op == ".." and prev == "."):
            return None
        if op not in ("..", "..="):
            h = _back_ws(code, k)
            if h == 0 or not (code[h - 1].isalnum() or code[h - 1] in "_)]'\"") or \
                    _word_before(code, h) in _KEYWORDS:
                return None
        return op, k
    return None


def _format_values(code):
    """{(a, b)} of the spans of the values one module's format macros format (masked code): each argument after a
    format string (a named one's value), and each field value of a tracing event (`k = v`, `?v`, `%v`, `v`), with a
    leading `&`, `*`, `?`, `%` or `mut` skipped."""
    out = set()
    for m in _MACRO_USE.finditer(code):
        name = re.sub(r"\s+", "", m.group(1)).split("::")[-1]
        if name not in FORMAT_MACROS:
            continue
        op = m.end() - 1
        args = _split_spans(code, op + 1, matching(code, op), False)
        span = _format_args(code, m.start(), name, args)
        k = args.index(span) if span else len(args)
        vals = list(args[k + 1:])
        if FORMAT_MACROS[name] == "tracing":
            vals += [s for s in args[:k] if not re.match(r"(?:target|parent|name)\s*:(?!:)", code[s[0]:s[1]])]
        for a, b in vals:
            nm = _NAMED_ARG.match(code, a, b)
            if nm:
                a = nm.end()
            while True:
                a = _skip_ws(code, a, b)
                if a < b and code[a] in "&*?%":
                    a += 1
                elif re.match(r"mut\s", code[a:a + 4]):
                    a += 3
                else:
                    break
            out.add((a, b))
    return out


def _dt_names(code, lo, hi, skip):
    """{name: [offsets of their `DateTime`]} of the bindings typed as a DateTime in code[lo:hi] (_DT_BIND), the spans
    in `skip` (struct and union declarations) left out."""
    names = {}
    for m in _DT_BIND.finditer(code, lo, hi):
        if not any(a <= m.start() < b for a, b in skip):
            names.setdefault(m.group(1), []).append(m.start(2))
    return names


def _dt_operand(text, names, fields):
    """Whether an expression's masked text is a DateTime operand: a name typed as one, a field access whose last member
    is a DateTime field's name, or `Utc::now()` (a leading `&`, `*` or `mut` and a trailing `.clone()` dropped)."""
    t = re.sub(r"\s+", " ", text).strip()
    t = re.sub(r"^(?:[&*]\s*|mut\s+)+", "", t).replace(" ", "")
    while t.endswith(".clone()"):
        t = t[:-len(".clone()")]
    if t in names or _UTC_NOW.fullmatch(t):
        return True
    m = re.fullmatch(r"[\w$.\[\]()]*\.([^\W\d]\w*)", t)
    return bool(m and m.group(1) in fields)


def _dt_uses(code, s, e, hi, values):
    """[(op, offset)] of what the DateTime operand code[s:e] meets: a method outside CHRONO_METHODS (its name; a
    `.clone()` is the operand again; with a method called, an operator beside the chain is its result's), else a
    binary operator on either side, and a format macro's or tracing event's argument ('fmt'). Parentheses holding the
    operand alone are its own."""
    while True:
        ps, ne = _back_ws(code, s), _skip_ws(code, e, hi)
        word = _word_before(code, ps - 1) if ps > 0 else ""
        h = _back_ws(code, ps - 1) if ps > 0 else 0
        call = h > 0 and (code[h - 1] in ")]>!" or (word and word not in _KEYWORDS))
        if ps > 0 and code[ps - 1] == "(" and ne < hi and code[ne] == ")" and not call:
            s, e = ps - 1, ne + 1
            continue
        break
    out = []
    method = None
    while True:
        mm = _METHOD_AFTER.match(code, e)
        if not mm or mm.group(1) != "clone":
            method = mm
            break
        e = matching(code, mm.end() - 1) + 1
    if method:
        if method.group(1) not in CHRONO_METHODS:
            out.append((method.group(1), method.start(1)))
        return out
    op = _op_after(code, e)
    if op:
        out.append(op)
    ps = s
    while True:
        h = _back_ws(code, ps)
        if h > 0 and code[h - 1] in "&*":
            ps = h - 1
        elif _word_before(code, h) == "mut":
            ps = _back_ws(code, h) - 3
        else:
            break
    op = _op_before(code, ps)
    if op:
        out.append(op)
    if (s, e) in values:
        out.append(("fmt", s))
    return out


def _datetime_ops(module, src, code, fields):
    """[(op, offset)] of one module's operations on a DateTime operand (datetime_ops), in source order. fields: the
    names of the library code's `DateTime<…>` fields."""
    raw = _items_with_locals(src, code)
    line_of = _line_index(code)
    skip = [(it["at"], (it["body"][1] if it["body"] else it["head_end"]) + 1) for it in raw
            if it["kind"] in ("struct", "union")]
    uses = [s for _, _, _, s in _uses(code)]
    fns = []
    for m in _FN_ITEM.finditer(code):
        p = _skip_ws(code, m.end(), len(code))
        if code.startswith("<", p):
            q = _angle_close(code, p)
            if q is None:
                raise ValueError(f"{module}:{line_of(m.start())}: fn {m.group(1)}'s generics are not modelled")
            p = _skip_ws(code, q + 1, len(code))
        if not code.startswith("(", p):
            raise ValueError(f"{module}:{line_of(m.start())}: fn {m.group(1)} has no parameter list")
        close = matching(code, p)
        k, ch = _end_head(code, close + 1, len(code))
        if re.search(r"\bDateTime\b", code[close + 1:k]):
            raise ValueError(f"{module}:{line_of(m.start())}: fn {m.group(1)} returns or bounds a DateTime, so its "
                             f"callers' operands would not be read: not modelled")
        fns.append((m.start(), k, matching(code, k) if ch == "{" else k))
    # Every DateTime the code names is a binding typed `DateTime<…>`, a struct or union's field (datetime_fields), a
    # path's (chrono_sites), or in a `use`: nothing else makes a DateTime value the operand scan could not see.
    bound = {at for lo, _, hi in fns for ats in _dt_names(code, lo, hi, skip).values() for at in ats}
    for m in re.finditer(r"\bDateTime\b", code):
        at = m.start()
        if at in bound or any(a <= at < b for a, b in skip + uses) or re.match(r"DateTime\s*::", code[at:at + 40]):
            continue
        raise ValueError(f"{module}:{line_of(at)}: the DateTime in {_norm(code[max(0, at - 30):at + 30])!r} is no "
                         f"parameter, local or field typed `DateTime<…>`, nor a path: not modelled")
    values = _format_values(code)
    captures = [(arg, at) for _, arg, at, how in _format_placeholders(src, code) if how == "capture"]
    found = {}
    for lo, k, hi in fns:
        if hi == k:
            continue
        names = _dt_names(code, lo, hi, skip)
        for f in fields:
            names.setdefault(f, [])
        changed = True
        while changed:
            changed = False
            for m in _LET.finditer(code, k, hi):
                semi = _end_semi_or_none(code, m.end(), hi) or hi
                if m.group(1) not in names and _dt_operand(code[m.end():semi], names, fields):
                    names[m.group(1)] = []
                    changed = True
        atoms = []
        if names:
            for m in re.compile(rf"(?<![\w$.])(?<!::)(?:{_alt(names)})\b").finditer(code, k, hi):
                if not re.match(r"\s*(?:\(|!|::|:(?!:))", code[m.end():m.end() + 4]):
                    atoms.append((m.start(), m.end()))
        if fields:
            for m in re.compile(rf"\.\s*(?:{_alt(fields)})\b(?!\s*(?:\(|::|!))").finditer(code, k, hi):
                atoms.append((_chain_start(code, m.start()), m.end()))
        atoms += [(m.start(), m.end()) for m in _UTC_NOW.finditer(code, k, hi)]
        for s, e in atoms:
            if not any(a <= s < b for a, b in skip):
                for op in _dt_uses(code, s, e, hi, values):
                    found[op] = True
        for arg, at in captures:
            if k < at < hi and arg in names:
                found[("fmt", at)] = True
    return sorted(found, key=lambda x: x[1])


@fact("rustsrc.datetime_ops")
def datetime_ops():
    """[(op, module, line)] of everything the library code does to a DateTime operand beyond chrono_sites' imports,
    paths and CHRONO_METHODS calls, per module in module order, each in source order: a binary operator on either side
    ('-', '+', '<', '<=', '==', '+=', '..', …: `now - self.last_updated`, `now < then`), a method outside
    CHRONO_METHODS (its name: 'to_string', the Display text that is not RFC 3339; 'cmp', 'max'; a `.clone()` is the
    operand again), and a format argument, a tracing field or an inline capture (`{now}`) ('fmt'). A DateTime operand
    is a parameter, `let` or closure parameter typed `DateTime<…>` (by reference too), a `let` bound to an operand, a
    field access whose last member is the name of a `DateTime<…>` field of datetime_fields, a bare name that is such a
    field's (a field destructured by shorthand, `let Belief { formed_at, .. } = b;`), or `Utc::now()`, each alone in
    its parentheses. A field's name counts by name alone: a same-named field or local of another type is recorded too,
    and the tool's table classifies it. Refused (unmodelled): any other DateTime the code names (a fn returning one, an
    `Option<DateTime<…>>` parameter or local, a turbofish, an impl header) and a DateTime field of another type than
    `DateTime<…>`; with those refused, a DateTime value comes from these operands or from a chrono path or method
    (chrono_sites, whose result is not followed). Not followed either: an operand passed to a fn (a bhava fn's
    parameter is typed, and read there; a generic or std fn's is not), a closure's or an iterator's result
    (`.map(|b| b.formed_at).max()`), a field destructured under another name (`{ formed_at: f, .. }`), and a derived
    impl (datetime_fields' derives). 2.1.0's four are the Subs ADR 014 cites (Time 4), each read by num_*;
    rfc3339_ref.py accounts for those."""
    rows = [r for mod in modules() for r in _datetime_fields(mod, module_src(mod), module_code(mod))]
    odd = [f"{r[0]} {r[1]}.{r[2]}: {r[3]}" for r in rows if not re.fullmatch(_DT_PATH + r"DateTime\s*<[^<>]*>", r[3])]
    if odd:
        raise ValueError(f"DateTime fields of another type than DateTime<…> are not modelled: {odd}")
    fields = {r[2] for r in rows}
    out = []
    for mod in modules():
        code = module_code(mod)
        out += [(op, mod, code.count("\n", 0, at) + 1) for op, at in _datetime_ops(mod, module_src(mod), code, fields)]
    return out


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


@fact("rustsrc.core_const_sites")
def core_const_sites():
    """[(width, name, consts, [(module, line)])] of the `f32::` / `f64::` constants the library code names (`consts`:
    named through `consts::`), by name then width; a `use …::consts` import (bare names) raises."""
    sites = {}
    for mod in modules():
        code = module_code(mod)
        if re.search(r"\buse\s+(?:std|core)::f(?:32|64)::consts\b", code):
            raise ValueError(f"{mod}: a `use …::consts` import (bare constant names) is not modelled")
        for m in _CORE_REF.finditer(code):
            key = (int(m.group(1)[1:]), m.group(3), bool(m.group(2)))
            sites.setdefault(key, []).append((mod, code.count("\n", 0, m.start()) + 1))
    return [(w, n, c, where) for (w, n, c), where in sorted(sites.items(), key=lambda kv: (kv[0][1], kv[0][0]))]


def core_constants():
    """The core float constants the library code names, in name order (see the module docstring): the sites
    (core_const_sites), each with Rust core's value per tier."""
    def make():
        out = []
        for width, name, consts, where in core_const_sites():
            tiers = (32, 64) if width == 32 else (64,)
            vals = {t: _core_value(t, name) for t in tiers}
            rust = f"f{width}::{'consts::' if consts else ''}{name}"
            out.append({"rust": rust, "path": f"core::{rust}", "width": width, "name": name,
                        "doc": CORE_CONSTS[(width, name)][2], "sites": where, "tiers": tiers,
                        "value": {t: vals[t][0] for t in tiers}, "bits": {t: vals[t][1] for t in tiers},
                        "cyr_base": "CORE_" + name})
        return out
    return _cached("core", make)


@fact("rustsrc.core_int_sites")
def core_int_sites():
    """[(type, name, module, line)] of each integer bound (`i64::MAX`, `u32::BITS`, …) the library code names, in
    module and source order."""
    out = []
    for mod in modules():
        code = module_code(mod)
        for m in _CORE_INT_REF.finditer(code):
            out.append((m.group(1), m.group(2), mod, code.count("\n", 0, m.start()) + 1))
    return out


def core_int_constants():
    """{'i64::MAX': {'value', 'sites'}} of the integer bounds the library code names (core_int_sites, each bound's
    value computed)."""
    out = {}
    for ty, nm, mod, line in core_int_sites():
        bits_n = {"isize": 64, "usize": 64}.get(ty, int(ty[1:]))
        signed = ty.startswith("i")
        val = {"MAX": (1 << (bits_n - signed)) - 1, "MIN": -(1 << (bits_n - 1)) if signed else 0, "BITS": bits_n}[nm]
        e = out.setdefault(f"{ty}::{nm}", {"value": val, "sites": []})
        e["sites"].append((mod, line))
    return out


# ── the layout the self-test holds (facts: the text is gone with rust-old/) ──

@fact("rustsrc.code_lines")
def code_lines():
    """{module: its library part's non-blank lines, comments stripped}, in module order (port plan §4.1's counts)."""
    return {m: sum(1 for ln in module_src(m).split("\n") if ln.strip()) for m in modules()}


@fact("rustsrc.lib_code_lines")
def lib_code_lines():
    """lib.rs's library part's non-blank lines, comments stripped."""
    lib = strip_comments(library_part(_spec_text(SPEC / "lib.rs")))
    return sum(1 for ln in lib.split("\n") if ln.strip())


@fact("rustsrc.test_modules")
def test_modules():
    """{module: ok} of each module with a test module (a column-0 `#[cfg(test)]`, then `mod tests`): ok when it is the
    file's last item and the library part leaves it out."""
    out = {}
    for m in modules():
        tail = _test_module_tail(m)
        if tail is not None:
            out[m] = tail == "" and not re.search(r"\bmod\s+tests\b", module_code(m))
    return out


# ── the item walker: the surface, the tests, the benches (D17; port plan §6.2) ──

def _norm(src, code=None):
    """A span of comment-free source, its whitespace normalized outside literals: one space between tokens, none inside
    `()`, `[]` or `{}` next to the bracket, none before `,` or `;`, none after a `<` or before a `>` where the line
    breaks (rustfmt's vertical generic list; a comparison keeps its spaces), and a trailing comma before a closing
    bracket dropped, so rustfmt's horizontal and vertical layouts of one signature or use list give one text
    (`Self {a: 1}`, `use a::{b, c}`). String and char literals are kept byte for byte. `code` is src with its literal
    contents masked (mask_literals(src) by default)."""
    if code is None:
        code = mask_literals(src)
    s, pend, nl, i, n = "", False, False, 0, len(src)
    while i < n:
        c = code[i]
        if c.isspace():
            pend, nl, i = True, nl or c == "\n", i + 1
            continue
        if c == '"':
            j = code.index('"', i + 1)
        elif c == "'" and i + 1 < n and code[i + 1] == " ":
            j = code.index("'", i + 1)
        else:
            j = i
        if c in ")]}>":
            t = s.rstrip(" ")
            comma = t.endswith(",")
            if comma:
                s = t[:-1]
            if c in ")]}" or nl:
                s, pend = s.rstrip(" "), False
        elif c in ",;":
            s, pend = s.rstrip(" "), False
        if pend and s and s[-1] not in "([{" and not (nl and s[-1] == "<"):
            s += " "
        s += src[i:j + 1]
        pend, nl, i = False, False, j + 1
    return s


def _skip_ws(code, pos, hi):
    while pos < hi and code[pos].isspace():
        pos += 1
    return pos


def _split_spans(code, lo, hi, angles):
    """[(a, b)] of code[lo:hi]'s parts between its top-level commas (brackets `([{`, and `<>` with angles, the `>` of
    `->` and `=>` not counted), each without its surrounding whitespace; an empty last part (a trailing comma)
    dropped."""
    parts, depth, start = [], 0, lo
    for k in range(lo, hi):
        c = code[k]
        if c in "([{" or (angles and c == "<"):
            depth += 1
        elif c in ")]}" or (angles and c == ">" and code[k - 1] not in "-="):
            depth -= 1
        elif c == "," and depth == 0:
            parts.append((start, k))
            start = k + 1
    parts.append((start, hi))
    out = []
    for a, b in parts:
        a = _skip_ws(code, a, b)
        while b > a and code[b - 1].isspace():
            b -= 1
        out.append((a, b))
    if out and out[-1][0] == out[-1][1]:
        out.pop()
    return out


def _attrs_at(src, code, pos, hi):
    """(outer, inner, pos): the normalized texts of the `#[…]` and `#![…]` attributes from pos on, and the position
    after them (whitespace skipped)."""
    outer, inner = [], []
    pos = _skip_ws(code, pos, hi)
    while pos < hi and (code.startswith("#[", pos) or code.startswith("#![", pos)):
        ob = pos + (2 if code[pos + 1] == "!" else 1)
        cb = matching(code, ob)
        (inner if code[pos + 1] == "!" else outer).append(_norm(src[ob + 1:cb], code[ob + 1:cb]))
        pos = _skip_ws(code, cb + 1, hi)
    return outer, inner, pos


_CFG_ATTR = re.compile(r"cfg\((.*)\)", re.S)
_ITEM_KW = re.compile(r"(pub(?:\s*\([^)]*\))?\s+)?((?:(?:const|async|unsafe|default)\s+|extern\s+(?:\"\s*\"\s+)?)*)"
                      r"(fn|struct|enum|union|trait|impl|mod|type|const|static|use)\b")
_MACRO_DEF = re.compile(r"macro_rules!\s*(\w+)\s*([({\[])")
_LOCAL_TYPE = re.compile(r"(?:#\[[^\]]*\]\s*)*(?:pub(?:\([^)]*\))?\s+)?(?<![\w.])(?:struct|enum|union)\s+\w+")
_MACRO_CALL = re.compile(r"(\w+(?:::\w+)*)\s*!\s*([({\[])")


def _end_semi(code, pos, hi):
    """The `;` ending an item at depth 0, every bracket counted (`use a::{b, c};`, `const X: T = T { … };`)."""
    depth = 0
    for k in range(pos, hi):
        c = code[k]
        if c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
        elif c == ";" and depth == 0:
            return k
    raise ValueError(f"no `;` ends the item at {code[pos:pos + 40]!r}")


def _end_head(code, pos, hi):
    """(index, char) of the `{` or `;` ending an item's header: the first at parenthesis and bracket depth 0."""
    depth = 0
    for k in range(pos, hi):
        c = code[k]
        if c in "([":
            depth += 1
        elif c in ")]":
            depth -= 1
        elif depth == 0 and c in "{;":
            return k, c
    raise ValueError(f"no `{{` or `;` ends the header at {code[pos:pos + 40]!r}")


def _impl_parts(hdr):
    """(trait text or None, the self type's name) of a normalized impl header."""
    t = re.sub(r"^(?:unsafe\s+)?impl\b", "", hdr).strip()
    if t.startswith("<"):
        depth = 0
        for k, c in enumerate(t):
            if c == "<":
                depth += 1
            elif c == ">" and t[k - 1] not in "-=":
                depth -= 1
            if depth == 0:
                t = t[k + 1:].strip()
                break
    t = re.split(r"\bwhere\b", t)[0].strip()
    parts = re.split(r"\s+for\s+", t, maxsplit=1)
    return (parts[0].strip() if len(parts) == 2 else None), _impl_type(hdr[hdr.index("impl") + 4:])


def _line_index(code):
    starts = [0] + [k + 1 for k, c in enumerate(code) if c == "\n"]
    import bisect
    return lambda pos: bisect.bisect_right(starts, pos)


def _walk(src, code, lo, hi, ctx, out, line_of):
    """Appends the items of the item list code[lo:hi] to out, recursing into inline mods, impls and traits (never into
    a fn body). Each item: kind ('use', 'const', 'static', 'type', 'fn', 'struct', 'union', 'enum', 'trait', 'impl',
    'mod', 'macro', 'macro_call', 'inner_attrs'), name, vis, sig (its normalized header), attrs (the outer attributes
    other than cfg), cfg (the cfg predicates of the item and its enclosing mods, impl or trait), mods, impl ((type,
    trait) of the enclosing impl), trait (the enclosing trait), line (its keyword's), start (its first attribute's
    offset), at (its keyword's), body ((open, close) of its braces, or None). Refuses an item it does not model."""
    pos = lo
    while True:
        start = _skip_ws(code, pos, hi)
        attrs, inner, pos = _attrs_at(src, code, start, hi)
        if inner:
            out.append({"kind": "inner_attrs", "name": None, "attrs": inner, "line": line_of(start), "start": start,
                        "at": start, "body": None, "cfg": list(ctx["cfg"]), "mods": ctx["mods"], "impl": ctx["impl"],
                        "trait": ctx["trait"], "vis": "private", "sig": ""})
        if pos >= hi:
            if attrs:
                raise ValueError(f"attributes with no item at line {line_of(start)}")
            return
        if code[pos] == ";":
            pos += 1
            continue
        own = [_norm_pred(_CFG_ATTR.fullmatch(a).group(1)) for a in attrs if _CFG_ATTR.fullmatch(a)]
        it = {"line": line_of(pos), "start": start, "at": pos,
              "attrs": [a for a in attrs if not _CFG_ATTR.fullmatch(a)], "cfg": ctx["cfg"] + own, "mods": ctx["mods"],
              "impl": ctx["impl"], "trait": ctx["trait"], "body": None}
        m = _ITEM_KW.match(code, pos)
        if m:
            kw = m.group(3)
            it["kind"], it["vis"] = kw, re.sub(r"\s+", "", m.group(1) or "") or "private"
            if kw in ("use", "const", "static", "type"):
                end = _end_semi(code, pos, hi)
                cut = end
                if kw in ("const", "static"):
                    cut = _item_extent(code, code.index(":", m.end()) + 1)[0]
                    if cut > end:
                        raise ValueError(f"line {line_of(pos)}: a {kw} without an initializer")
                it["sig"] = _norm(src[pos:cut], code[pos:cut])
                nm = re.match(r"\s*(?:mut\s+)?(\w+)", code[m.end():end])
                it["name"] = re.sub(r"^(?:pub(?:\([^)]*\))? )?use ", "", it["sig"]) if kw == "use" else nm.group(1)
                pos = end + 1
                out.append(it)
                continue
            k, ch = _end_head(code, m.end(), hi)
            it["head_end"] = k
            it["sig"] = _norm(src[pos:k], code[pos:k]).rstrip(",").rstrip()
            nm = re.match(r"\s*(\w+)", code[m.end():k])
            it["name"] = nm.group(1) if kw != "impl" and nm else None
            if ch == "{":
                it["body"] = (k, matching(code, k))
                pos = it["body"][1] + 1
            else:
                pos = k + 1
            out.append(it)
            if it["body"] and kw in ("mod", "impl", "trait"):
                sub = dict(ctx, cfg=it["cfg"])
                if kw == "mod":
                    sub["mods"] = ctx["mods"] + [it["name"]]
                elif kw == "impl":
                    it["trait_text"], it["name"] = _impl_parts(it["sig"])
                    sub["impl"] = (it["name"], it["trait_text"])
                else:
                    sub["trait"] = it["name"]
                _walk(src, code, it["body"][0] + 1, it["body"][1], sub, out, line_of)
            continue
        m = _MACRO_DEF.match(code, pos) or _MACRO_CALL.match(code, pos)
        if m:
            close = matching(code, m.end() - 1)
            it.update({"kind": "macro" if m.re is _MACRO_DEF else "macro_call", "name": m.group(1), "vis": "private",
                       "sig": f"macro_rules! {m.group(1)}" if m.re is _MACRO_DEF else f"{m.group(1)}!",
                       "body": (m.end() - 1, close)})
            pos = close + 1
            out.append(it)
            continue
        raise ValueError(f"an item this reader does not model at line {line_of(pos)}: {code[pos:pos + 40]!r}")


def _items(src, code):
    """Every item of a comment-free text (see _walk), in source order."""
    out = []
    _walk(src, code, 0, len(code), {"cfg": [], "mods": [], "impl": None, "trait": None}, out, _line_index(code))
    return out


def _rec(kind, it, name, sig, owner=None, line=None, attrs=None, cfg=None, **extra):
    """A recorded item: kind, name, line, owner (when it has one), sig, and attrs, cfg and mods when not empty."""
    r = {"kind": kind, "name": name, "line": it["line"] if line is None else line}
    if owner is not None:
        r["owner"] = owner
    r["sig"] = sig
    for k, v in (("attrs", it["attrs"] if attrs is None else attrs), ("cfg", it["cfg"] if cfg is None else cfg),
                 ("mods", it["mods"])):
        if v:
            r[k] = list(v)
    r.update(extra)
    return r


def _members(src, code, lo, hi, angles, line_of, parent, kind, owner, tuple_fields=False):
    """The fields (kind 'field') or variants (kind 'variant') between lo and hi: each its attributes, cfg (the
    parent's and its own) and normalized text; a tuple field is named by its index."""
    out = []
    for k, (a, b) in enumerate(_split_spans(code, lo, hi, angles)):
        attrs, _, p = _attrs_at(src, code, a, b)
        own = [_norm_pred(_CFG_ATTR.fullmatch(x).group(1)) for x in attrs if _CFG_ATTR.fullmatch(x)]
        rest = [x for x in attrs if not _CFG_ATTR.fullmatch(x)]
        sig = _norm(src[p:b], code[p:b])
        if tuple_fields:
            name = str(k)
        else:
            m = re.match(r"(?:pub(?:\s*\([^)]*\))?\s+)?(\w+)", code[p:b])
            if not m:
                raise ValueError(f"{owner}: member {sig!r} is not modelled")
            name = m.group(1)
        out.append(_rec(kind, parent, name, sig, owner=owner, line=line_of(p), attrs=rest, cfg=parent["cfg"] + own))
    return out


def _default_value(src, code, fn_item):
    """A `fn default()` body's value: {'fields': [(field, value)]} for `Self { … }`, else {'expr': text}; a body with a
    statement before its value is refused."""
    o, c = fn_item["body"]
    a, b = _skip_ws(code, o + 1, c), c
    while b > a and code[b - 1].isspace():
        b -= 1
    if _end_semi_or_none(code, a, b) is not None:
        raise ValueError(f"line {fn_item['line']}: a Default body with statements is not modelled")
    m = re.match(r"Self\s*\{", code[a:b])
    if m and matching(code, a + m.end() - 1) == b - 1:
        fields = []
        for fa, fb in _split_spans(code, a + m.end(), b - 1, False):
            fm = re.match(r"(\w+)\s*(:(?!:))?", code[fa:fb])
            if not fm or code[fa:fb].startswith(".."):
                raise ValueError(f"line {fn_item['line']}: Default field {src[fa:fb]!r} is not modelled")
            fields.append((fm.group(1), _norm(src[fa + fm.end():fb], code[fa + fm.end():fb]) if fm.group(2)
                           else fm.group(1)))
        return {"fields": fields}
    return {"expr": _norm(src[a:b], code[a:b])}


def _end_semi_or_none(code, lo, hi):
    try:
        return _end_semi(code, lo, hi)
    except ValueError:
        return None


def _display_table(src, code, it):
    """[(variant, its text's literal)] of an `impl_display!(Type { Variant => "text", … })` call, and the type."""
    o, c = it["body"]
    m = re.match(r"\s*(\w+)\s*\{", code[o + 1:c])
    if not m:
        raise ValueError(f"line {it['line']}: impl_display! of an unmodelled shape")
    bo = o + 1 + m.end() - 1
    bc = matching(code, bo)
    table = []
    for a, b in _split_spans(code, bo + 1, bc, False):
        vm = re.fullmatch(r"(\w+)\s*=>\s*(\"\s*\")", code[a:b])
        if not vm:
            raise ValueError(f"line {it['line']}: impl_display! arm {src[a:b]!r}")
        table.append((vm.group(1), src[a + vm.start(2):a + vm.end(2)]))
    return m.group(1), table


@fact("rustsrc.public_items", over=lambda: [(m,) for m in modules()])
def public_items(module):
    """The items of a module's library part that make or shape its public surface, in source order (dicts; see the
    module docstring): every fn, method and const that is not private (a const's sig stops before its `=`:
    const_items holds the initializer), every struct, union, enum, trait and type alias (private too: serde's `…Raw`
    helpers), their fields and variants, every trait impl (the fns it defines; a Default impl's value;
    `impl_display!`'s table), every `pub use`, inline mod, macro and trait fn. A struct or enum declared in a fn body
    (curves.rs's `Raw`, in ExponentialDecay's hand-written Deserialize) is recorded too, with `in_fn` naming the fn
    (`ExponentialDecay::deserialize`)."""
    src, code = module_src(module), module_code(module)
    raw = _items(src, code)
    line_of = _line_index(code)
    for fn in [x for x in raw if x["kind"] == "fn" and x["body"]]:
        o, c = fn["body"]
        for m in _LOCAL_TYPE.finditer(code, o + 1, c):
            k, ch = _end_head(code, m.end(), c)
            local = []
            _walk(src, code, m.start(), matching(code, k) + 1 if ch == "{" else k + 1,
                  {"cfg": fn["cfg"], "mods": fn["mods"], "impl": None, "trait": None}, local, line_of)
            for it in local:
                it["in_fn"] = f"{fn['impl'][0]}::{fn['name']}" if fn["impl"] else fn["name"]
            raw += local
    out = []
    for it in raw:
        kind, vis, impl, trait = it["kind"], it["vis"], it["impl"], it["trait"]
        if kind == "use":
            if vis != "private":
                out.append(_rec("use", it, it["name"], it["sig"]))
        elif kind == "fn":
            if impl is not None:
                if impl[1] is None and vis != "private":
                    out.append(_rec("method", it, it["name"], it["sig"], owner=impl[0]))
            elif trait is not None:
                out.append(_rec("trait_fn", it, it["name"], it["sig"], owner=trait, provided=it["body"] is not None))
            elif vis != "private":
                out.append(_rec("fn", it, it["name"], it["sig"]))
        elif kind in ("const", "static"):
            if trait is not None:
                out.append(_rec(kind, it, it["name"], it["sig"], owner=trait))
            elif impl is not None:
                if impl[1] is None and vis != "private":
                    out.append(_rec(kind, it, it["name"], it["sig"], owner=impl[0]))
            elif vis != "private":
                out.append(_rec(kind, it, it["name"], it["sig"]))
        elif kind == "type":
            if trait is not None:
                out.append(_rec("type", it, it["name"], it["sig"], owner=trait))
            elif impl is None:
                out.append(_rec("type", it, it["name"], it["sig"]))
        elif kind in ("struct", "union", "enum", "trait", "mod", "macro"):
            local = {"in_fn": it["in_fn"]} if "in_fn" in it else {}
            first = len(out)
            out.append(_rec(kind, it, it["name"], it["sig"], **local))
            if kind in ("struct", "union") and it["body"]:
                out += _members(src, code, it["body"][0] + 1, it["body"][1], True, line_of, it, "field", it["name"])
            elif kind in ("struct", "union"):
                po = code.find("(", it["at"], it["head_end"])
                if po >= 0:
                    out += _members(src, code, po + 1, matching(code, po), True, line_of, it, "field", it["name"],
                                    tuple_fields=True)
            elif kind == "enum":
                out += _members(src, code, it["body"][0] + 1, it["body"][1], False, line_of, it, "variant",
                                it["name"])
            for r in out[first + 1:]:
                r.update(local)
        elif kind == "impl":
            if it["trait_text"] is None:
                continue
            fns = [x for x in raw if x["kind"] == "fn" and it["body"][0] < x["at"] < it["body"][1]]
            extra = {"trait": it["trait_text"], "fns": [x["name"] for x in fns]}
            if re.sub(r"<.*", "", it["trait_text"]).split("::")[-1] == "Default":
                d = [x for x in fns if x["name"] == "default"]
                if len(d) != 1:
                    raise ValueError(f"{module}:{it['line']}: impl Default without one fn default")
                extra["default"] = _default_value(src, code, d[0])
            out.append(_rec("impl", it, re.sub(r"<.*", "", it["trait_text"]).split("::")[-1], it["sig"],
                            owner=it["name"], **extra))
        elif kind == "macro_call":
            if it["name"] != "impl_display":
                raise ValueError(f"{module}:{it['line']}: item macro {it['name']}! is not modelled")
            ty, table = _display_table(src, code, it)
            out.append(_rec("impl", it, "Display", f"impl_display!({ty})", owner=ty, trait="core::fmt::Display",
                            via="impl_display!", display=table))
        elif kind == "inner_attrs":
            out.append(_rec("inner_attrs", it, None, ""))
    return sorted(out, key=lambda r: r["line"])


def item_vis(item):
    """A recorded item's visibility, from its sig: 'pub', 'pub(crate)', 'pub(super)' or 'private'; a variant, a trait
    fn and an impl are as visible as their owner ('pub')."""
    if item["kind"] in ("variant", "trait_fn", "impl"):
        return "pub"
    m = re.match(r"(pub(?:\([^)]*\))?)[ (]", item["sig"] + " ")
    return m.group(1) if m else "private"


TYPE_KINDS = ("struct", "union", "enum", "trait", "type")


def public_surface():
    """Every item of 2.1.0's public API, in module and source order: the public_items entries a user of the crate can
    name (live: a transform of the recorded facts). Each is its public_items dict plus 'module', 'path' (the Rust path
    it is reached by: `mood::Emotion`, `mood::Emotion::Joy`, `traits::PersonalityProfile::compose_prompt`; a root
    re-export adds 'alias', `BhavaError`) and 'gate' (every cfg predicate it needs: its module's lib.rs gate, a
    re-export's cfg, its own and its owner's). An item of a module whose path is public is reached when it is `pub`;
    one of a private submodule (mood/types, traits/kind) when its parent's `pub use` names it (a glob names all);
    a member (a method, an associated const, a variant, a pub field, a trait fn, an impl) when its owner is reached,
    the owner looked up in its own module first, else by a crate-wide unique name."""
    def make():
        roots = {}
        for u in _wiring()["uses"]:
            m = re.fullmatch(r"pub use (\w+)::(\w+);", u)
            if m:
                roots[(m.group(1), m.group(2))] = m.group(2)
        reached, out = {}, []
        for mod in modules():
            pm = public_module(mod)
            if pm is None:
                continue
            items = public_items(mod)
            exported = {}
            if pm == modpath(mod):
                for it in items:
                    if "owner" not in it and "mods" not in it and it["kind"] not in ("use", "impl", "mod", "macro",
                                                                                       "inner_attrs") \
                            and item_vis(it) == "pub":
                        exported[it["name"]] = []
            else:
                parent, sub = mod.rsplit("/", 1)
                for u in public_items(parent):
                    if u["kind"] != "use" or item_vis(u) != "pub":
                        continue
                    for path, name in use_paths(re.sub(r"^self::", "", u["name"])):
                        segs = path.split("::")
                        if segs[0] != sub:
                            continue
                        hits = [it["name"] for it in items if "owner" not in it and item_vis(it) == "pub" and
                                (segs[1] == "*" or it["name"] == segs[1])]
                        for h in hits:
                            exported[h] = list(u.get("cfg", []))
            gate0 = [module_gate(mod)] if module_gate(mod) else []
            for it in items:
                if "owner" in it or it["name"] not in exported or it["kind"] in ("use", "impl", "mod", "macro"):
                    continue
                r = dict(it, module=mod, path=f"{pm}::{it['name']}",
                         gate=gate0 + exported[it["name"]] + list(it.get("cfg", [])))
                if (mod.split("/")[0], it["name"]) in roots:
                    r["alias"] = it["name"]
                out.append(r)
                if it["kind"] in TYPE_KINDS:
                    reached.setdefault(it["name"], []).append(r)
        for mod in modules():
            for it in public_items(mod):
                if "owner" not in it or item_vis(it) != "pub" and it["kind"] != "field":
                    continue
                if it["kind"] == "field" and not it["sig"].startswith("pub "):
                    continue
                owners = [o for o in reached.get(it["owner"], []) if o["module"] == mod] or reached.get(it["owner"], [])
                if len(owners) != 1:
                    continue
                o = owners[0]
                gate = list(o["gate"]) + [c for c in it.get("cfg", []) if c not in o["gate"]]
                if module_gate(mod) and module_gate(mod) not in gate:
                    gate.insert(0, module_gate(mod))
                out.append(dict(it, module=mod, path=f"{o['path']}::{it['name']}", gate=gate))
        return out
    return _cached("public_surface", make)


# ── the tests, the doc tests, the benches and the example ──

@fact("rustsrc.rust_files")
def rust_files():
    """Every .rs file of the crate below rust-old/ (src/, tests/, benches/, examples/), sorted."""
    return sorted(p.relative_to(RUST).as_posix() for d in ("src", "tests", "benches", "examples")
                  for p in _spec_rs(RUST / d))


def _files(prefix):
    return [f for f in _cached("rust_files", rust_files) if f.startswith(prefix)]


def _crate_exports():
    """{name: module} of lib.rs's root re-exports (`pub use error::BhavaError;`)."""
    out = {}
    for u in _wiring()["uses"]:
        m = re.fullmatch(r"pub use (\w+)::(\w+);", u)
        if m:
            out[m.group(2)] = m.group(1)
    return out


def use_paths(tree):
    """[(path, name)] of a use tree's leaves (`a::{b, c::{d as e}, f::*}` → ('a::b', 'b'), ('a::c::d', 'e'),
    ('a::f::*', '*')); `self` names its parent path."""
    tree = " ".join(tree.split())
    m = re.match(r"(.*?)\{(.*)\}$", tree)
    if not m:
        am = re.fullmatch(r"(.+?)(?: as (\w+))?", tree)
        path, alias = am.group(1).strip(), am.group(2)
        last = path.split("::")[-1]
        if last == "self":
            path = path[: -len("::self")]
            last = path.split("::")[-1]
        return [(path, alias or last)]
    prefix = m.group(1)
    out = []
    for part in split_top(m.group(2)):
        out += use_paths(prefix + part if part != "self" else prefix.rstrip(":") + "::self")
    return out


def _imports(src, code):
    """A file's `use bhava::…` statements, anywhere in it (a fn's or a closure's included): {'names': {name: module},
    'aliases': {module}, 'globs': [(module, lo, hi)]}: each imported name with the top-level bhava module it comes
    from, the modules imported as such, and each glob import (`use bhava::intuition::*;`) with the span of the
    innermost block it sits in (the whole file at the top level)."""
    mods = {m["name"] for m in _wiring()["mods"]}
    exports = _crate_exports()
    out = {"names": {}, "aliases": set(), "globs": []}
    blocks = None
    for m in re.finditer(r"\buse\s+bhava::([^;]+);", code):
        tree = src[m.start(1):m.end(1)]
        for path, name in use_paths("bhava::" + tree):
            segs = path.split("::")
            if len(segs) == 2 and segs[1] in mods:
                out["aliases"].add(segs[1])
            elif segs[1] in mods and name == "*":
                blocks = blocks if blocks is not None else _blocks(code)
                inner = [(o, c) for o, c, _, _ in blocks if o < m.start() < c]
                lo, hi = max(inner) if inner else (0, len(code))
                out["globs"].append((segs[1], lo, hi))
            elif segs[1] in mods:
                out["names"][name] = segs[1]
            elif segs[1] in exports:
                out["names"][name] = exports[segs[1]]
            else:
                raise ValueError(f"`use {path}` names no bhava module")
    return out


def _modules_named(code, lo, hi, imp):
    """The bhava modules code[lo:hi] (masked) names: a `bhava::<module>::` path or a root re-export, an imported
    module's `<module>::`, an imported name, or a glob import whose block holds the span."""
    mods = {m["name"] for m in _wiring()["mods"]}
    span = code[lo:hi]
    used = {m for m in re.findall(r"\bbhava::(\w+)", span) if m in mods}
    used |= {_crate_exports()[n] for n in re.findall(r"\bbhava::(\w+)", span) if n in _crate_exports()}
    used |= {m for m in re.findall(r"(?<![\w:])(\w+)::", span) if m in imp["aliases"]}
    used |= {mod for name, mod in imp["names"].items() if re.search(rf"\b{re.escape(name)}\b", span)}
    used |= {mod for mod, glo, ghi in imp["globs"] if glo <= lo and hi <= ghi}
    return sorted(used)


def _file_text(rel):
    text = _spec_text(RUST / rel)
    src = strip_comments(text)
    return text, src, mask_literals(src)


@fact("rustsrc.rust_tests", over=lambda: [(f,) for f in _files(("src/", "tests/"))])
def rust_tests(rel):
    """[{'name', 'line', ['attrs'], ['cfg'], ['mods'], ['modules']}] of each `#[test]` fn of rust-old/<rel>, in source
    order: its line (the `fn`'s), its other attributes (`ignore`, `should_panic`, `allow(…)`), its cfg predicates
    (its own and its enclosing mods', `test` left out), the inline mods it sits in below the file's `mod tests`, and
    for a file of tests/ the bhava modules its body names (sharira's ledger reads them to know when an integration
    test is due)."""
    _, src, code = _file_text(rel)
    imp = _imports(src, code) if rel.startswith("tests/") else None
    out = []
    for it in _items(src, code):
        if it["kind"] != "fn" or "test" not in it["attrs"]:
            continue
        r = {"name": it["name"], "line": it["line"]}
        attrs = [a for a in it["attrs"] if a != "test"]
        cfg = [c for c in it["cfg"] if c != "test"]
        mods = it["mods"][1:] if it["mods"][:1] == ["tests"] else it["mods"]
        for k, v in (("attrs", attrs), ("cfg", cfg), ("mods", mods)):
            if v:
                r[k] = list(v)
        if rel.startswith("tests/"):
            r["modules"] = _modules_named(code, it["body"][0], it["body"][1], imp)
        out.append(r)
    return out


@fact("rustsrc.doc_fences", over=lambda: [(f,) for f in _files("src/")])
def doc_fences(rel):
    """[(item, line, info)] of every fenced block in a doc comment of rust-old/<rel>, in source order: the item the
    comment documents (`Type::fn` for a method or trait fn, the module's name for `//!` docs), the opening fence's
    line, and its info string (what follows the ```, stripped). doc_tests names the ones rustdoc runs."""
    text, src, code = _file_text(rel)
    module = _module_of_file(rel[len("src/"):-len(".rs")])
    raw = [it for it in _items(src, code) if it["kind"] != "inner_attrs"]
    lines, clines = text.split("\n"), code.split("\n")
    starts = sorted((it["start"], it) for it in raw)
    line_of = _line_index(code)
    fences, open_fence = [], None
    for n, (ln, cl) in enumerate(zip(lines, clines), 1):
        s = ln.strip()
        m = re.match(r"(///|//!)(?!/)\s?(.*)$", s)
        if not m or cl.strip():
            continue
        body = m.group(2).strip()
        if body.startswith("```"):
            if open_fence is None:
                open_fence = (n, body[3:].strip(), m.group(1))
            else:
                fences.append(open_fence + (n,))
                open_fence = None
    if open_fence is not None:
        raise ValueError(f"{rel}:{open_fence[0]}: an unclosed doc fence")
    out = []
    for line, info, marker, close in fences:
        if marker == "//!":
            item = module
        else:
            nxt = [it for s, it in starts if line_of(s) > close]
            if not nxt:
                raise ValueError(f"{rel}:{line}: a doc fence documents no item")
            it = nxt[0]
            owner = it["impl"][0] if it["impl"] else it["trait"]
            item = f"{owner}::{it['name']}" if owner and it["kind"] != "impl" else (it["name"] or "?")
        out.append((item, line, info))
    return out


# rustdoc's attributes of a code block it compiles as a test (sharira's ledger); `ignore`, `text` or another
# language makes it no test. `no_run` is compiled, not run, and counts.
RUSTDOC = {"rust", "should_panic", "no_run", "compile_fail", "test_harness", "standalone_crate", "edition2015",
           "edition2018", "edition2021", "edition2024"}


def is_doc_test(info):
    """Whether a fence with this info string is a doc test rustdoc compiles."""
    return all(w.strip() in RUSTDOC for w in info.split(",") if w.strip())


def doc_tests(rel):
    """[(name, line, info)] of the doc tests of rust-old/<rel>: `doc <item>`, and ` #k` after the k-th (k ≥ 2) of one
    item. These are sharira's ledger's names with two changes: a trait's provided fn is `Trait::fn` (sharira's leaves
    it bare), and k counts an item's doc tests over the whole file (sharira's counts within one doc comment, so two
    items of one name there share a name). In 2.1.0 no item has two doc tests and no trait fn has one: the 90 names
    are the same either way."""
    seen, out = {}, []
    for item, line, info in doc_fences(rel):
        if not is_doc_test(info):
            continue
        seen[item] = seen.get(item, 0) + 1
        out.append((f"doc {item}" + (f" #{seen[item]}" if seen[item] > 1 else ""), line, info))
    return out


def _rust_string(src_text):
    """The value of a plain Rust string literal without escapes (`"traits"`), or ValueError."""
    m = re.fullmatch(r'"([^"\\]*)"', src_text.strip())
    if not m:
        raise ValueError(f"not a plain string literal: {src_text!r}")
    return m.group(1)


def _bench_file():
    files = _files("benches/")
    if files != ["benches/benchmarks.rs"]:
        raise ValueError(f"bench files {files}: one, benches/benchmarks.rs, is modelled")
    return files[0]


@fact("rustsrc.benches")
def benches():
    """[{'id', 'fn', 'line', ['cfg'], 'modules'}] of every criterion bench of rust-old/benches/benchmarks.rs, in source
    order: its id `<group>/<name>` (the `benchmark_group("…")` its bench fn last opened, then `bench_function("…",
    …)`'s name; the ids bench-history.csv records), its bench fn, the call's line, the fn's cfg predicates and the bhava
    modules the bench's closure names (with its own `use`s)."""
    rel = _bench_file()
    _, src, code = _file_text(rel)
    imp = _imports(src, code)
    line_of = _line_index(code)
    out = []
    for it in _items(src, code):
        if it["kind"] != "fn" or not it["body"]:
            continue
        o, c = it["body"]
        group = None
        calls = [(o + m.start(), m.group(1), o + m.end() - 1)
                 for m in re.finditer(r"\.(benchmark_group|bench_function)\(", code[o:c])]
        for at, what, op in calls:
            args = _split_spans(code, op + 1, matching(code, op), False)
            if what == "benchmark_group":
                group = _rust_string(src[args[0][0]:args[0][1]])
                continue
            if group is None or len(args) != 2:
                raise ValueError(f"{rel}:{line_of(at)}: a bench_function outside a group, or not (name, closure)")
            r = {"id": f"{group}/{_rust_string(src[args[0][0]:args[0][1]])}", "fn": it["name"], "line": line_of(at)}
            if it["cfg"]:
                r["cfg"] = list(it["cfg"])
            r["modules"] = _modules_named(code, args[1][0], args[1][1], imp)
            out.append(r)
    return out


@fact("rustsrc.bench_harness")
def bench_harness():
    """{'fns': {fn: {'line', ['cfg'], 'modules'}}, 'groups': [{'name', 'fns', ['cfg']}], 'mains': [{'groups', ['cfg']}]}
    of rust-old/benches/benchmarks.rs: every fn (its line, cfg predicates and the bhava modules its body names), every
    `criterion_group!` and every `criterion_main!`, in source order."""
    rel = _bench_file()
    _, src, code = _file_text(rel)
    imp = _imports(src, code)
    out = {"fns": {}, "groups": [], "mains": []}
    for it in _items(src, code):
        if it["kind"] == "fn":
            f = {"line": it["line"]}
            if it["cfg"]:
                f["cfg"] = list(it["cfg"])
            f["modules"] = _modules_named(code, it["body"][0], it["body"][1], imp)
            out["fns"][it["name"]] = f
        elif it["kind"] == "macro_call" and it["name"] in ("criterion_group", "criterion_main"):
            o, c = it["body"]
            args = [_norm(src[a:b], code[a:b]) for a, b in _split_spans(code, o + 1, c, False)]
            r = {"name": args[0], "fns": args[1:]} if it["name"] == "criterion_group" else {"groups": args}
            if it["cfg"]:
                r["cfg"] = list(it["cfg"])
            out["groups" if it["name"] == "criterion_group" else "mains"].append(r)
        elif it["kind"] not in ("use",):
            raise ValueError(f"{rel}:{it['line']}: a {it['kind']} item is not modelled")
    return out


@fact("rustsrc.examples")
def examples():
    """[{'name', 'path', 'code_lines', 'fns', 'modules'}] of rust-old/examples/*.rs: the example's name, its file, its
    non-blank code lines (comments stripped), its fns, and the bhava modules it names."""
    out = []
    for rel in _files("examples/"):
        _, src, code = _file_text(rel)
        imp = _imports(src, code)
        out.append({"name": rel[len("examples/"):-len(".rs")], "path": rel,
                    "code_lines": sum(1 for ln in src.split("\n") if ln.strip()),
                    "fns": [it["name"] for it in _items(src, code) if it["kind"] == "fn"],
                    "modules": _modules_named(code, 0, len(code), imp)})
    return out


@fact("rustsrc.cargo_toml")
def cargo_toml():
    """rust-old/Cargo.toml as data (tomllib): the package, the features, the dependencies with their versions and
    features, and the bench, test and example targets with their required features."""
    import tomllib
    return tomllib.loads(_spec_text(RUST / "Cargo.toml"))


# 2.1.0's own benchmark record: the runs of the 2.1.0 tag's code (46e5849; the tag's commit changed only version
# files) in rust-old/bench-history.csv. RUST_BENCH_RUN is the Rust column of docs/benchmarks-rust-v-cyrius.md (port
# plan §5 step 0). BENCHMARKS.md is bench-history.sh's table of the CSV's last three runs, not another record.
BENCH_COMMIT = "46e5849"
RUST_BENCH_RUN = "2026-12-04T19:42:37Z"


def _bench_csv():
    import csv
    import io
    rows = list(csv.reader(io.StringIO(_spec_text(RUST / "bench-history.csv"))))
    if rows[0] != ["timestamp", "commit", "branch", "benchmark", "estimate_ns"]:
        raise ValueError(f"bench-history.csv's header is {rows[0]}")
    return rows[1:]


@fact("rustsrc.bench_runs")
def bench_runs():
    """[(timestamp, commit, branch, benches)] of every run in rust-old/bench-history.csv, in file order."""
    out = []
    for ts, commit, branch, _, _ in _bench_csv():
        if out and out[-1][0] == ts:
            out[-1] = (ts, commit, branch, out[-1][3] + 1)
        elif any(r[0] == ts for r in out):
            raise ValueError(f"bench-history.csv: run {ts} is not contiguous")
        else:
            out.append((ts, commit, branch, 1))
    return out


@fact("rustsrc.bench_run", over=lambda: [(r[0],) for r in bench_runs() if r[1].startswith(BENCH_COMMIT)])
def bench_run(timestamp):
    """[(bench id, estimate_ns as recorded)] of one run of rust-old/bench-history.csv, in its order (the estimate is
    the CSV's text, exact). Only 2.1.0's runs (BENCH_COMMIT) are recorded."""
    out = [(b, ns) for ts, _, _, b, ns in _bench_csv() if ts == timestamp]
    if not out:
        raise ValueError(f"bench-history.csv has no run {timestamp}")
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


# ── the inventories (live, from the facts): what the ledger, surface parity and the bench record count ──

MILESTONE_ORDER = ("M0", "M1a", "M1b", "M2", "M3", "M4", "M5", "M6", "M7", "M8", "M9", "M10", "M11")


def _latest(milestones):
    return max(milestones, key=MILESTONE_ORDER.index)


def file_module(rel):
    """The library module a file under src/ belongs to ('src/mood/tests.rs' → 'mood', 'src/mood/mod.rs' → 'mood'), or
    None for lib.rs and the files outside src/."""
    if not rel.startswith("src/") or rel == "src/lib.rs":
        return None
    m = _module_of_file(rel[len("src/"):-len(".rs")])
    return {t: t.rsplit("/", 1)[0] for t in TEST_FILES}.get(m, m)


def test_inventory():
    """Every Rust test of 2.1.0, in file and source order: {'file', 'name', 'kind' ('unit', 'integration' or 'doc'),
    'module', 'milestone', 'line', and 'cfg', 'attrs', 'modules' where recorded}. A unit or doc test's milestone is its
    file's module's; an integration test's is M11 (port plan §4.1, §7)."""
    out = []
    for rel in _files(("src/", "tests/")):
        mod = file_module(rel)
        for t in rust_tests(rel):
            out.append(dict(t, file=rel, kind="unit" if mod else "integration", module=mod,
                            milestone=milestone(mod) if mod else "M11"))
        if rel.startswith("src/"):
            for name, line, info in doc_tests(rel):
                if mod is None:
                    raise ValueError(f"{rel}: a doc test outside a module")
                out.append({"name": name, "line": line, "info": info, "file": rel, "kind": "doc", "module": mod,
                            "milestone": milestone(mod)})
    return out


def bench_milestone(bench):
    """The milestone a bench's twin lands at: M11 for the `serde` group (port plan §4.1), else the latest milestone of
    the modules its closure names (its bench fn's when the closure names none)."""
    if bench["id"].split("/")[0] == "serde":
        return "M11"
    mods = bench["modules"] or _cached("bench_harness", bench_harness)["fns"][bench["fn"]]["modules"]
    if not mods:
        raise ValueError(f"bench {bench['id']} names no bhava module")
    return _latest(milestone(m) for m in mods)


def inventory():
    """The spec's counts, from the facts: {'files', 'code_lines' (by milestone, lib.rs apart), 'tests' (by kind),
    'unit_tests', 'doc_tests' and 'benches' (by milestone), 'doc_fences' (doc tests and other fences), 'surface' (the
    public API by kind, and fns + methods), 'serde_types' (public, private), 'examples', 'bench_runs',
    'rust_bench_run' (the benches of RUST_BENCH_RUN)}; SPEC_FACTS['inventory'] holds 2.1.0's."""
    def by_ms(pairs):
        c = collections.Counter()
        for ms, n in pairs:
            c[ms] += n
        return {ms: c[ms] for ms in MILESTONE_ORDER if c[ms]}

    tests = test_inventory()
    surface = public_surface()
    kinds = collections.Counter(x["kind"] for x in surface)
    serde = []
    for mod in modules():
        items = public_items(mod)
        for it in items:
            if it["kind"] in ("struct", "union", "enum"):
                derives = " ".join(a for a in it.get("attrs", []) if a.startswith("derive("))
                manual = any(x["kind"] == "impl" and x["owner"] == it["name"] and x["name"] in ("Serialize",
                                                                                                "Deserialize")
                             for x in items)
                if re.search(r"\b(?:Serialize|Deserialize)\b", derives) or manual:
                    serde.append(item_vis(it) == "pub")
    fences = [info for rel in _files("src/") for _, _, info in doc_fences(rel)]
    runs = bench_runs()
    return {
        "files": len(_files("")),
        "code_lines": dict(by_ms((milestone(m), n) for m, n in code_lines().items()), lib=lib_code_lines()),
        "tests": dict(collections.Counter(t["kind"] for t in tests)),
        "unit_tests": by_ms((t["milestone"], 1) for t in tests if t["kind"] == "unit"),
        "doc_tests": by_ms((t["milestone"], 1) for t in tests if t["kind"] == "doc"),
        "doc_fences": {"doc tests": sum(map(is_doc_test, fences)),
                       "other": dict(collections.Counter(f for f in fences if not is_doc_test(f)))},
        "benches": by_ms((bench_milestone(b), 1) for b in benches()),
        "surface": dict(sorted(kinds.items()), **{"fn+method": kinds["fn"] + kinds["method"]}),
        "serde_types": {"public": sum(serde), "private": len(serde) - sum(serde)},
        "examples": [e["name"] for e in examples()],
        "bench_runs": len(runs),
        "rust_bench_run": len(bench_run(RUST_BENCH_RUN)),
    }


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
    out.append(f"rustsrc --report: bhava 2.1.0's spec ({SPEC}), answered from {spec_facts.source()}")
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
    out.append("")
    inv = inventory()

    def ms(d):
        return ", ".join(f"{k} {v:,}" for k, v in d.items())

    out.append(f"inventories (D17): {inv['files']} .rs files; library code lines {sum(inv['code_lines'].values()):,}"
               f" ({ms(inv['code_lines'])})")
    out.append(f"  tests {sum(inv['tests'].values()):,}: {ms(inv['tests'])}")
    out.append(f"  unit tests by milestone: {ms(inv['unit_tests'])}")
    out.append(f"  doc tests by milestone: {ms(inv['doc_tests'])}; other doc fences: {ms(inv['doc_fences']['other'])}")
    out.append(f"  integration tests (M11): {inv['tests']['integration']}; examples: {', '.join(inv['examples'])}")
    out.append(f"  benches {sum(inv['benches'].values())} by milestone: {ms(inv['benches'])}")
    out.append(f"  public surface: {ms(inv['surface'])}")
    out.append(f"  serde types: {inv['serde_types']['public']} public, {inv['serde_types']['private']} private")
    out.append(f"  bench-history.csv: {inv['bench_runs']} runs; {RUST_BENCH_RUN} (the bench record's Rust column) "
               f"{inv['rust_bench_run']} benches; 2.1.0's runs recorded: "
               + ", ".join(f"{r[0]} ({r[1]}, {r[3]})" for r in bench_runs() if r[1].startswith(BENCH_COMMIT)))
    out.append("")
    out.append("text and time sites (M0 part 2c; ADR 014), by name:")
    for label, fn in (("text methods", text_method_sites), ("str pattern methods, by name", str_pattern_sites),
                      ("format specs", format_spec_sites), ("chrono", chrono_sites)):
        sites = fn()
        out.append(f"  {label}: {len(sites)} sites: "
                   + ", ".join(f"{k} x{v}" for k, v in sorted(collections.Counter(s[0] for s in sites).items())))
    ph = format_placeholders()
    out.append(f"  format placeholders: {len(ph)}: "
               + ", ".join(f"{{{':' + k if k else ''}}} x{v}"
                           for k, v in sorted(collections.Counter(p[0] for p in ph).items())))
    fields = datetime_fields()
    out.append(f"  DateTime fields: {len(fields)}: "
               + ", ".join(f"{f[1]}.{f[2]} ({module_relpath(f[0])}, {f[3]})" for f in fields))
    ops = datetime_ops()
    out.append(f"  DateTime operations: {len(ops)}: "
               + ", ".join(f"{op} ({module_relpath(m)}:{ln})" for op, m, ln in ops))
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
    # The inventories (D17; port plan header table, §4.1 and §6.2), as inventory() counts them. The plan's code lines
    # are 2 more at M3 (1,286) and in all (11,239): it counts mood/mod.rs's `#[cfg(test)]` / `mod tests;` lines, which
    # the library part leaves out.
    "inventory": {
        "files": 63,
        "code_lines": {"M1a": 268, "M2": 918, "M3": 1284, "M4": 1322, "M5": 1768, "M6": 1629, "M7": 1463, "M8": 1055,
                       "M9": 367, "M10": 1068, "lib": 95},
        "tests": {"unit": 1362, "doc": 90, "integration": 35},
        "unit_tests": {"M1a": 59, "M2": 105, "M3": 144, "M4": 169, "M5": 232, "M6": 195, "M7": 140, "M8": 93, "M9": 17,
                       "M10": 208},
        "doc_tests": {"M1a": 6, "M4": 1, "M5": 1, "M6": 5, "M8": 3, "M10": 74},
        "doc_fences": {"doc tests": 90, "other": {"text": 8, "ignore": 1}},
        "benches": {"M1a": 5, "M2": 17, "M3": 23, "M4": 27, "M5": 19, "M6": 20, "M7": 21, "M8": 6, "M10": 26,
                    "M11": 6},
        "surface": {"const": 25, "enum": 36, "field": 292, "fn": 190, "impl": 73, "method": 359, "struct": 90,
                    "trait": 2, "trait_fn": 15, "type": 1, "variant": 214, "fn+method": 549},
        "serde_types": {"public": 121, "private": 7},
        "examples": ["npc_personality"],
        "bench_runs": 42,
        "rust_bench_run": 170,
    },
    # The text and time sites (M0 part 2c; ADR 014): text_method_sites, str_pattern_sites and chrono_sites per name
    # with their totals, format_spec_sites and datetime_fields whole.
    "text_methods": {"char_indices": 1, "chars": 3, "eq_ignore_ascii_case": 3, "is_alphanumeric": 2, "len_utf8": 1,
                     "lines": 1, "split_whitespace": 1, "to_lowercase": 5, "trim": 12, "trim_end_matches": 1,
                     "trim_matches": 1},
    "text_method_sites": 31,
    "str_patterns": {"contains": 13, "ends_with": 2, "find": 24, "match_indices": 1, "rsplit_once": 1, "split": 1,
                     "starts_with": 4, "strip_prefix": 2},
    "str_pattern_sites": 48,
    "format_specs": [("02", "active_hours", 145), ("02", "active_hours", 145), (".0", "active_hours", 145),
                     (".1", "display_rules", 48), (".1", "display_rules", 49), (".2", "display_rules", 59),
                     (".0", "eq", 279), ("?", "macros", 23), (".1", "spirit", 153), (".1", "spirit", 166),
                     (".1", "spirit", 179)],
    "chrono": {"Utc::now": 4, "hour": 1, "minute": 1, "num_microseconds": 1, "num_milliseconds": 4, "ordinal0": 1,
               "second": 1, "timestamp": 2, "use:DateTime": 8, "use:Datelike": 1, "use:Timelike": 1, "use:Utc": 8},
    "chrono_sites": 33,
    # format_placeholders (every placeholder, review of M0 part 2c): the total, per spec, and the Display (`{}`) of
    # an f32 or an integer, read by hand off rust-old/src (ADR 014, Text 4: the shortest form, the decimal text):
    # MoodOutOfRange.value and InvalidDecayRate.rate (f32; :25's rate is built by `secs as f32`, so -0.0 prints "-0"),
    # Normalized01's and Balanced11's Display (f32), ValidationError's lengths and bounds, the crew's and the rule
    # set's counts (usize), and from_numeric's i8 (signed).
    "format_placeholders": 74,
    "format_placeholder_specs": {"": 63, ".0": 2, ".1": 5, ".2": 1, "02": 2, "?": 1},
    "format_numeric_displays": [("", ".value", "error", 13), ("", ".rate", "error", 25), ("", "self.0", "types", 87),
                                ("", "self.0", "types", 168), ("", "length", "archetype", 308),
                                ("", "max", "archetype", 308), ("", "length", "archetype", 311),
                                ("", "min", "archetype", 311), ("", "members.len()", "archetype", 479),
                                ("", "self.rules.len()", "display_rules", 104), ("", "n", "traits/kind", 259)],
    # datetime_ops: ADR 014's four Subs (Time 4), each read by num_* (chrono_sites).
    "datetime_ops": [("-", "belief", 192), ("-", "belief", 200), ("-", "mood/types", 328), ("-", "rhythm", 232)],
    "datetime_fields": [("belief", "Belief", "formed_at"), ("belief", "Belief", "last_updated"),
                        ("mood/history", "MoodSnapshot", "timestamp"), ("mood/types", "EmotionalState", "last_updated"),
                        ("preference", "PreferenceEntry", "last_exposure"), ("rhythm", "BiorhythmSet", "epoch")],
}


def self_test():
    """The readers' unit checks, then the spec's facts (SPEC_FACTS) against the readers' answers: from the record by
    default, from rust-old/ under BHAVA_SPEC=check; returns the number of checks."""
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
    # The D17 readers' pieces: the normalizer, use trees, rustdoc's fence rule, the item walker on a snippet.
    ok(_norm("fn f(\n    a: f32,\n    b: Vec<(u8, f64)>,\n) -> f32") == "fn f(a: f32, b: Vec<(u8, f64)>) -> f32" and
       _norm("use a::{\n    b, c,\n}") == "use a::{b, c}" and _norm('Self { a: 1,  s: "x  ,  y" }') ==
       'Self {a: 1, s: "x  ,  y"}' and _norm("a < b && c > d") == "a < b && c > d" and
       _norm("Vec<\n    T,\n>") == "Vec<T>", "_norm")
    ok(use_paths("a::{b, c::{d as e}, f::*, g::{self}}") == [("a::b", "b"), ("a::c::d", "e"), ("a::f::*", "*"),
                                                            ("a::g", "g")], "use_paths")
    ok(is_doc_test("") and is_doc_test("no_run") and is_doc_test("rust, should_panic") and not is_doc_test("text")
       and not is_doc_test("ignore"), "is_doc_test")
    snip = ('#[derive(Debug, Serialize)]\n#[non_exhaustive]\npub enum E {\n    #[cfg(feature = "x")]\n    A(u8),\n'
            '    B { s: String },\n}\nimpl Default for S {\n    fn default() -> Self {\n        Self { a: 0.5, b: '
            'Vec::new() }\n    }\n}\nimpl S {\n    #[must_use]\n    pub fn get(&self) -> f32 {\n        self.a\n'
            '    }\n    fn hidden() {}\n}\nimpl_display!(E { A => "a", B => "b" });\n#[cfg(test)]\nmod tests {\n'
            '    #[test]\n    #[ignore]\n    fn t() {}\n}\n')
    code = mask_literals(snip)
    raw = _items(snip, code)
    ok([(x["kind"], x["name"]) for x in raw] == [("enum", "E"), ("impl", "S"), ("fn", "default"), ("impl", "S"),
                                                ("fn", "get"), ("fn", "hidden"), ("macro_call", "impl_display"),
                                                ("mod", "tests"), ("fn", "t")], "the item walker")
    ok(raw[0]["attrs"] == ["derive(Debug, Serialize)", "non_exhaustive"] and raw[4]["impl"] == ("S", None) and
       raw[2]["impl"] == ("S", "Default") and raw[8]["cfg"] == ["test"] and raw[8]["attrs"] == ["test", "ignore"],
       "the walker's context")
    ok(_default_value(snip, code, raw[2]) == {"fields": [("a", "0.5"), ("b", "Vec::new()")]}, "a Default's value")
    ok(_display_table(snip, code, raw[6]) == ("E", [("A", '"a"'), ("B", '"b"')]), "impl_display!'s table")
    members = _members(snip, code, raw[0]["body"][0] + 1, raw[0]["body"][1], False, _line_index(code), raw[0],
                       "variant", "E")
    ok([(v["name"], v["sig"], v.get("cfg")) for v in members] == [("A", "A(u8)", ['feature = "x"']),
                                                                  ("B", "B {s: String}", None)], "variants")
    raises(lambda: _items("pub fn f() {}\nmacro_x!();\nwhat is this", mask_literals("pub fn f() {}\nmacro_x!();\n"
                                                                                      "what is this")),
           "the walker refuses an unmodelled item")
    # The text and time readers' pieces (M0 part 2c; ADR 014), on snippets: name scans, string units, format specs,
    # format strings, use trees, chrono sites, DateTime fields, and what each refuses.
    code = mask_literals('let a = s.trim().to_lowercase(); v.map(str::trim); std::char::from_u32(9); x.my_trim(); '
                         '"t.trim()"; w.split_whitespace\n    (); c.is_ascii_digit(); y.trim_matches::<char>(f); '
                         'let r = 0..lines(z);')
    ok([n for n, _ in _name_sites(code, TEXT_METHODS, _TEXT_OWNERS)] ==
       ["trim", "to_lowercase", "trim", "from_u32", "split_whitespace", "is_ascii_digit", "trim_matches"],
       "text name sites: calls, paths, a turbofish; never a longer name or a literal")
    ok([n for n, _ in _name_sites(mask_literals('v.iter().find(f); s.split(\' \'); x.contains(&y); r.split_at(2)'),
                                  STR_PATTERN_METHODS, _STR_OWNERS)] == ["find", "split", "contains"],
       "pattern name sites")
    ok(not set(TEXT_METHODS) & set(STR_PATTERN_METHODS) and not set(TEXT_METHODS) & set(FLOAT_METHODS) and
       len(set(TEXT_METHODS)) == len(TEXT_METHODS) and len(set(CHRONO_METHODS)) == len(CHRONO_METHODS),
       "the vocabularies are disjoint and without repeats")
    ok(not (set(TEXT_METHODS) | set(STR_PATTERN_METHODS)) & set(CHRONO_METHODS) and
       len(set(STR_PATTERN_METHODS)) == len(STR_PATTERN_METHODS), "the text and chrono vocabularies are disjoint")
    # The names a diff of Rust 1.100's and chrono 0.4.45's `pub fn`s added (review of M0 part 2c), and UFCS paths.
    code = mask_literals('<str>::to_lowercase(x); v.iter().map(<str>::trim); <char>::is_alphanumeric(c); '
                         '<[u8]>::is_ascii(b); <&str>::trim(s); s.parse::<f32>(); s.split_at(3); '
                         'String::from_utf16le(v); char::decode_utf16(u); m.get(k); s.split_at_checked(1);')
    ok([n for n, _ in _name_sites(code, TEXT_METHODS, _TEXT_OWNERS)] ==
       ["to_lowercase", "trim", "is_alphanumeric", "is_ascii", "trim", "parse", "split_at", "from_utf16le",
        "decode_utf16", "split_at_checked"],
       "text name sites: `<owner>::name` paths, parse, split_at, UTF-16; a collection's get is no site")
    ok([n for n, _ in _name_sites(mask_literals('s.remove_matches(p); s.replace_first(a, b); <str>::contains(s, p); '
                                                's.replace_last(a, b);'), STR_PATTERN_METHODS, _STR_OWNERS)] ==
       ["remove_matches", "replace_first", "contains", "replace_last"], "String's pattern methods, a UFCS path")
    ok(_str_units('"a\\u{7b}\\n"') == [("a", 1), ("{", 2), ("\n", 8)] and
       _str_units('r#"{x}"#') == [("{", 3), ("x", 4), ("}", 5)] and
       [c for c, _ in _str_units('"a\\\n   b\\x41"')] == ["a", "b", "A"], "string units")
    for bad, what in (('"\\q"', "an unknown escape"), ('b"x"', "a byte string"), ('"\\u{d800}"', "a surrogate"),
                      ('"\\x80"', "a \\x escape past 0x7F")):
        raises(lambda b=bad: _str_units(b), f"_str_units refuses {what}")

    def specs(lit):
        return [s for s, _ in _format_specs(_str_units(lit))]
    ok(specs('"{{x}} {:.1} {a:>8} {0:#?} {} {:02}% {:}"') == [".1", ">8", "#?", "02"], "format specs")
    ok(specs('"\\u{7b}:.3}"') == [".3"] and specs('"{{:.3}}"') == [],
       "an escaped brace opens a placeholder; {{ is text")
    for bad, what in (('"{"', "an unterminated placeholder"), ('"}"', "an unmatched }"), ('"{:q!}"', "a bad spec"),
                      ('"{a b}"', "a bad argument"), ('"{}}"', "a stray } after a placeholder")):
        raises(lambda b=bad: _format_specs(_str_units(b)), f"_format_specs refuses {what}")
    snip = ('fn f() { let _ = write!(s, "{:.2} {}", a, "{:?}"); tracing::warn!(n = 1, k = ?e, "w {x:>3}"); '
            'writeln!(s); assert!(c); x.push_str("{:.9}"); ::core::panic!("{:5}"); }\n'
            'macro_rules! m { () => { format!(r"{:e}", 1.0) }; }\n#[error("bad {0:?}")]\n')
    ok([s for s, _ in _format_sites(snip, mask_literals(snip))] == [".2", ">3", "5", "e", "?"],
       "format strings: write!, tracing's message, a ::core path, a macro_rules body, #[error]; not an argument or "
       "push_str's text")
    for bad, what in (("fn f() { foo!(x); }", "an unclassified macro"), ("fn f() { format!(FMT); }",
                                                                          "a format string that is no literal"),
                      ('fn f() { warn!(a + b, "x"); }', "a tracing argument that is no field")):
        raises(lambda b=bad: _format_sites(b, mask_literals(b)), f"_format_sites refuses {what}")

    def phs(s):
        return [(sp, a, how) for sp, a, _, how in _format_placeholders(s, mask_literals(s))]
    ok(phs('fn f() { write!(s, "{:.2} {} {x} {0:?} {y} {:.*}", a, b.len(), 3, v, y = c.d); }') ==
       [(".2", "a", "arg"), ("", "b.len()", "arg"), ("", "x", "capture"), ("?", "a", "arg"), ("", "c.d", "arg"),
        (".*", "v", "arg")], "placeholders: implicit, a capture, an index, a named argument, a `.*` precision")
    snip = ('#[derive(Debug, thiserror::Error)]\npub enum E {\n    #[error("bad {value} = {n:?} {MAX}")]\n'
            '    A { value: f32, n: u8 },\n    #[error("io {0}")]\n    #[cfg(feature = "x")]\n'
            '    B(#[from] std::io::Error),\n    #[error("unit")]\n    C,\n}\n#[derive(thiserror::Error)]\n'
            '#[error("s {code}")]\npub struct S {\n    #[source]\n    pub code: u8,\n}\n')
    ok(phs(snip) == [("", ".value", "field"), ("?", ".n", "field"), ("", "MAX", "capture"), ("", ".0", "field"),
                     ("", ".code", "field")], "thiserror placeholders: a variant's and a struct's fields, a capture")
    ok(phs('fn f() { tracing::warn!(n = 1, "w {}", x); assert_eq!(a, b, "{} {k}", c, k = d.e()); }') ==
       [("", "x", "arg"), ("", "c", "arg"), ("", "d.e()", "arg")], "tracing's and assert_eq!'s format arguments")
    for bad, what in (('fn f() { format!("{} {}", a); }', "a placeholder with no argument left"),
                      ('fn f() { format!("{1}", a); }', "an index past the arguments"),
                      ('fn f() { format!("{:.*}", v); }', "a `.*` precision with no value"),
                      ('#[error("x {0}")]\nenum E {\n    A,\n}\n', "an #[error] on an enum")):
        raises(lambda b=bad: _format_placeholders(b, mask_literals(b)), f"_format_placeholders refuses {what}")
    tree = " a::{b, c::{d as e}, f::*}"
    ok([(p, al) for p, al, _ in _use_leaves(tree, 0, len(tree))] ==
       [("a::b", None), ("a::c::d", "e"), ("a::f::*", None)], "use leaves")
    snip = ('use chrono::{DateTime, Datelike, offset::Utc};\nuse std::time::Duration;\nfn f(t: DateTime<Utc>) {\n'
            '    let n = Utc::now();\n    t.timestamp() + t.ordinal0();\n    Duration::from_secs(5);\n'
            '    chrono::Duration::hours(1);\n    Datelike::year(&t);\n}\n')
    ok([n for n, _ in _chrono_sites(mask_literals(snip))] ==
       ["use:DateTime", "use:Datelike", "use:offset::Utc", "Utc::now", "timestamp", "ordinal0", "Duration::hours",
        "Datelike::year"], "chrono sites: use leaves, paths, methods; std's Duration and type mentions are not sites")
    for bad, what in (("use chrono::Duration as D;", "a renamed chrono item"),
                      ("fn f() { Duration::seconds(1); }", "a Duration path no use binds"),
                      ("use chrono::Utc;\nfn f() { Utc::weird(); }", "an unmodelled chrono path")):
        raises(lambda b=bad: _chrono_sites(mask_literals(b)), f"_chrono_sites refuses {what}")
    snip = ('use chrono::prelude::*;\nfn f(n: DateTime<Utc>) {\n    chrono::prelude::Utc::now();\n'
            '    ::chrono::offset::Utc::now();\n    std::time::Duration::from_secs(5);\n'
            '    DateTime::<Utc>::from_timestamp(0, 0);\n    Vec::<DateTime<Utc>>::new();\n    n.trunc_subsecs(3);\n'
            '    n.timezone();\n    n.with_time(t);\n    d.to_std();\n}\n')
    ok([n for n, _ in _chrono_sites(mask_literals(snip))] ==
       ["use:prelude::*", "Utc::now", "Utc::now", "DateTime::from_timestamp", "trunc_subsecs", "timezone",
        "with_time", "to_std"],
       "chrono paths through chrono's root and modules, a turbofish; std::time's Duration and a turbofish of Vec are "
       "not sites; SubsecRound's, DateTime's and TimeDelta's names")
    for bad, what in (("use chrono::prelude;\nfn f() { prelude::Utc::now(); }", "a path through a module alias"),
                      ("fn f() { crate::mood::Utc::now(); }", "a path through another module"),
                      ("fn f() { self::Utc::now(); }", "a path through self"),
                      ("fn f() { <chrono::Utc as chrono::TimeZone>::timestamp_opt(&chrono::Utc, 0, 0); }",
                       "a qualified path naming chrono's items"),
                      ("fn f() { <DateTime<Utc>>::from(x); }", "a generic path naming a DateTime")):
        raises(lambda b=bad: _chrono_sites(mask_literals(b)), f"_chrono_sites refuses {what}")
    snip = ('#[derive(Debug, Serialize)]\npub struct S {\n    pub a: f32,\n    #[serde(default)]\n'
            '    pub t: Option<DateTime<Utc>>,\n}\nstruct T(DateTime<Utc>);\nfn g() {\n    struct L {\n'
            '        v: Vec<DateTime<Utc>>,\n    }\n}\n')
    ok(_datetime_fields("m", snip, mask_literals(snip)) ==
       [("m", "S", "t", "Option<DateTime<Utc>>", "#[serde(default)]", "Debug, Serialize"),
        ("m", "T", "0", "DateTime<Utc>", "", ""), ("m", "L", "v", "Vec<DateTime<Utc>>", "", "")],
       "DateTime fields: named, tuple, fn-local; serde attributes and derives")
    for bad, what in (("enum E {\n    A(DateTime<Utc>),\n}\n", "a DateTime in an enum variant"),
                      ('#[serde(from = "R")]\nstruct S {\n    t: DateTime<Utc>,\n}\n',
                       "a struct-level serde attribute"),
                      ("struct S {\n    d: NaiveDate,\n}\n", "another chrono type"),
                      ("type D = DateTime<Utc>;\n", "a type alias")):
        raises(lambda b=bad: _datetime_fields("m", b, mask_literals(b)), f"_datetime_fields refuses {what}")
    snip = ("pub struct S {\n    pub t: chrono::DateTime<chrono::Utc>,\n"
            "    u: ::chrono::DateTime<chrono::offset::Utc>,\n}\n")
    ok(_datetime_fields("m", snip, mask_literals(snip)) ==
       [("m", "S", "t", "chrono::DateTime<chrono::Utc>", "", ""),
        ("m", "S", "u", "::chrono::DateTime<chrono::offset::Utc>", "", "")],
       "a DateTime field through chrono's paths is the modelled type, recorded as written")
    raises(lambda: _datetime_fields("m", "struct S {\n    w: chrono::Weekday,\n}\n",
                                    mask_literals("struct S {\n    w: chrono::Weekday,\n}\n")),
           "_datetime_fields refuses another chrono:: path")

    def dt_ops(s):
        code = mask_literals(s)
        return [(o, code.count("\n", 0, a) + 1) for o, a in _datetime_ops("m", s, code, {"last_updated", "epoch"})]
    snip = ('impl S {\n    fn a(&self, now: DateTime<Utc>) -> i64 {\n        let _s = now.to_string();\n'
            '        if now < self.last_updated || x {}\n        (now + (now - self.epoch)).timestamp()\n    }\n'
            '    fn b(&mut self, now: &DateTime<Utc>) {\n        let s = format!("{} {now}", now);\n'
            '        tracing::warn!(at = %now, "x");\n        let t = self.last_updated;\n        if t == *now {}\n'
            '        now.clone().max(t);\n        let d = Utc::now() - t;\n        (t) - x;\n'
            '        now.timestamp() + now.hour() as i64;\n        self.f(now);\n        self.last_updated = now;\n'
            '    }\n    fn c(&self, now: f64) -> f64 {\n        let Self { epoch, .. } = self;\n'
            '        now - self.x + epoch.timestamp() as f64 + (epoch < x) as f64\n    }\n}\n')
    ok(dt_ops(snip) == [("to_string", 3), ("<", 4), ("+", 5), ("-", 5), ("fmt", 8), ("fmt", 8), ("fmt", 9),
                        ("==", 11), ("max", 12), ("-", 13), ("-", 14), ("<", 21)],
       "DateTime operations: Display, a comparison, Add, Sub, format arguments, a capture, a tracing field, a let, "
       "Ord's max, Utc::now(), parentheses, a destructured field; not a chrono method, an argument, an assignment or "
       "another type's `now`")
    for bad, what in (("fn f() -> DateTime<Utc> {\n    x\n}\n", "a fn returning a DateTime"),
                      ("fn f(t: Option<DateTime<Utc>>) {}\n", "an Option of a DateTime parameter"),
                      ("fn f() {\n    let v: Vec<DateTime<Utc>> = vec![];\n}\n", "a Vec of DateTime local"),
                      ("fn f() {\n    x.collect::<Vec<DateTime<Utc>>>();\n}\n", "a DateTime in a turbofish"),
                      ("impl Foo for DateTime<Utc> {}\n", "an impl on DateTime")):
        raises(lambda b=bad: _datetime_ops("m", b, mask_literals(b), set()), f"_datetime_ops refuses {what}")
    # The text guard (D17): every read of rust-old/ is _spec_text's or _spec_rs's, and without rust-old/ each text
    # accessor raises SpecTextError (spec_facts.need_text) instead of reading.
    own = pathlib.Path(__file__).read_text(encoding="utf-8")
    ok(own.count(".read" + "_text(") == 2 and own.count(".rg" + "lob(") == 1 and own.count("op" + "en(") == 0,
       "rust-old/ is read in _spec_text and _spec_rs only (and this file by this check)")
    saved = spec_facts.RUST
    try:
        spec_facts.RUST = ROOT / "no-rust-old"
        for name, fn in (("module_file", lambda: module_file("types")), ("rust_text", lambda: rust_text("no/such")),
                         ("module_code", lambda: module_code("no/such")), ("doc_comment", lambda: doc_comment("x", 1)),
                         ("_file_text", lambda: _file_text("src/x.rs")), ("_bench_csv", _bench_csv),
                         ("_source_files", _source_files)):
            try:
                fn()
            except spec_facts.SpecTextError:
                ok(True, name)
                continue
            ok(False, f"{name} reads without rust-old/")
    finally:
        spec_facts.RUST = saved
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
    tm = test_modules()
    for mod, last in tm.items():
        ok(last, f"{mod}: code follows its test module, or the library part keeps it")
    ok(tm.get("mood") is True, "mood/mod.rs's `mod tests;`")
    ok(len(tm) == SPEC_FACTS["test_modules"], "test modules")
    ok(sum(code_lines().values()) == SPEC_FACTS["code_lines"], "library code lines")
    ok(lib_code_lines() == SPEC_FACTS["lib_code_lines"], "lib.rs code lines")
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
    ok([c["name"] for c in clamp_or_calls()] and {c["name"] for c in clamp_or_calls()} <= {"clamp_or", "clamp_or_f64"}
       and all(len(c["args"]) == 4 for c in clamp_or_calls()), "clamp_or calls")
    # The inventories (D17): the surface, the tests, the benches, the example, the bench record.
    inv = inventory()
    for k, want in SPEC_FACTS["inventory"].items():
        ok(inv[k] == want, f"inventory {k}: {inv[k]} (frozen: {want})")
    surface = public_surface()
    paths = [x["path"] for x in surface]
    spaces = [(x["path"], x["kind"] == "field", x["kind"] == "impl" and x["name"]) for x in surface]
    ok(len(set(spaces)) == len(spaces), "public paths are distinct in each namespace (Appraisal::event: a field and "
                                        "a method)")
    ok({"mood::Emotion", "mood::Emotion::Joy", "traits::PersonalityProfile::compose_prompt", "error::BhavaError",
        "curves::DecayCurve::decay_factor"} <= set(paths), "public paths")
    ok([x.get("alias") for x in surface if x["path"] == "error::BhavaError"] == ["BhavaError"], "the root re-export")
    dmb = [x for x in surface if x["path"] == "mood::derive_mood_baseline"]
    ok(len(dmb) == 1 and dmb[0]["gate"][:2] == ['feature = "mood"', 'feature = "traits"'], "a re-export's gate")
    ok(sorted(x["path"] for x in surface if any(a.startswith("deprecated") for a in x.get("attrs", []))) ==
       ["environment::apply_environment", "neuroscience::apply_brain_state"], "the deprecated fns")
    ok(not any(x["module"] == "traits/profile" and x["name"] in ("serialize", "deserialize") for x in surface),
       "trait_array_serde's fns are private")
    raw_local = [it for it in public_items("curves") if it.get("in_fn") == "ExponentialDecay::deserialize"]
    ok([(it["kind"], it["name"]) for it in raw_local] == [("struct", "Raw"), ("field", "half_life")], "a fn-local Raw")
    defaults = [it for m in modules() for it in public_items(m) if it["kind"] == "impl" and it["name"] == "Default"]
    ok(len(defaults) == 25 and sum("fields" in d["default"] for d in defaults) == 20, "the Default impls")
    ok(sum(1 for m in modules() for it in public_items(m) if it.get("via") == "impl_display!") == 27, "impl_display!")
    tests = test_inventory()
    ok(len({(t["file"], t["name"]) for t in tests}) == len(tests), "test names are distinct per file")
    ok([t["attrs"] for t in tests if t.get("attrs")] == [["allow(deprecated)"]] * 4, "the tests' attributes")
    ok(not any("ignore" in t.get("attrs", []) or "should_panic" in t.get("attrs", []) for t in tests),
       "no #[ignore] or #[should_panic] test")
    ok({(t["file"], t["line"]) for t in tests if t["name"] in ("test_error_is_send_sync", "test_busy_timeout_set")} ==
       {("src/error.rs", 125), ("src/storage.rs", 632)}, "the plan's cited test lines")
    ids = [b["id"] for b in benches()]
    ok(len(set(ids)) == len(ids) == 170 and set(ids) == {b for b, _ in bench_run(RUST_BENCH_RUN)},
       "every bench is in 2.1.0's record, and only those")
    ok({b["line"] for b in benches() if b["id"] in ("environment/apply_environment", "neuroscience/apply_brain_state")}
       == {1690, 1801}, "the plan's cited bench lines")
    harness = bench_harness()
    grouped = {f for g in harness["groups"] for f in g["fns"]}
    ok(grouped == {b["fn"] for b in benches()}, "every bench fn is in a criterion_group!")
    ok(dict(bench_run(RUST_BENCH_RUN))["mood/classify"] == "8.5284" and
       [r for r in bench_runs() if r[0] == RUST_BENCH_RUN] == [(RUST_BENCH_RUN, "46e5849-dirty", "main", 170)],
       "the bench record's run")
    ok(cargo_toml()["package"]["version"] == "2.1.0" and cargo_toml()["features"] == cargo_features(),
       "Cargo.toml's two readings agree")
    # The text and time sites (M0 part 2c): the counts, and the sites ADR 014 cites.
    for fact_fn, key, total in ((text_method_sites, "text_methods", "text_method_sites"),
                                (str_pattern_sites, "str_patterns", "str_pattern_sites"),
                                (chrono_sites, "chrono", "chrono_sites")):
        sites = fact_fn()
        ok(len(sites) == SPEC_FACTS[total], f"{total}: {len(sites)} (frozen: {SPEC_FACTS[total]})")
        ok(dict(sorted(collections.Counter(s[0] for s in sites).items())) == SPEC_FACTS[key],
           f"{total} per name: {dict(collections.Counter(s[0] for s in sites))}")
        ok([s for s in sites if s[1] not in mods] == [] and
           [(s[1], s[2]) for s in sites] == sorted(((s[1], s[2]) for s in sites), key=lambda x: (mods.index(x[0]),
                                                                                                x[1])),
           f"{total}: in module order, then source order")
    text = set(text_method_sites())
    ok({("to_lowercase", "sentiment", k) for k in (190, 196, 377, 524)} | {("to_lowercase", "belief", 907)} |
       {("split_whitespace", "sentiment", 394), ("trim_matches", "sentiment", 396),
        ("trim_end_matches", "sentiment", 399), ("chars", "sentiment", 189), ("char_indices", "sentiment", 588),
        ("lines", "traits/profile", 313)} | {("chars", "archetype", k) for k in (154, 168)} |
       {("eq_ignore_ascii_case", "belief", k) for k in (668, 1224, 1229)} |
       {("trim", "sentiment", k) for k in (545, 590, 598)} | {("trim", "monitor", k) for k in (113, 118, 200, 219)} |
       {("trim", "traits/profile", k) for k in (316, 317, 328, 332, 347)} <= text, "ADR 014's text sites")
    ok(format_spec_sites() == SPEC_FACTS["format_specs"], "the format specs (ADR 014: {:.0} x2, {:.1} x5, {:.2} x1)")
    ph = format_placeholders()
    ok(len(ph) == SPEC_FACTS["format_placeholders"] and
       dict(sorted(collections.Counter(p[0] for p in ph).items())) == SPEC_FACTS["format_placeholder_specs"],
       f"format_placeholders: {len(ph)}, per spec {dict(collections.Counter(p[0] for p in ph))}")
    ok([(s, m, ln) for s, _, m, ln in ph if s] == format_spec_sites(),
       "format_placeholders' rows with a spec are format_spec_sites'")
    ok(set(SPEC_FACTS["format_numeric_displays"]) <= set(ph), "the f32 and integer Display placeholders")
    ok([(p[2], p[3]) for p in ph] == sorted(((p[2], p[3]) for p in ph), key=lambda x: (mods.index(x[0]), x[1])),
       "format_placeholders: in module order, then source order")
    ok(datetime_ops() == SPEC_FACTS["datetime_ops"], "ADR 014's DateTime operations: the four Subs")
    chrono = chrono_sites()
    ok([s[2] for s in chrono if s[0] == "Utc::now"] == [289, 301, 354, 415] and
       {s[1] for s in chrono if s[0] == "Utc::now"} == {"mood/types"}, "ADR 014's four Utc::now sites")
    ok({(s[0], s[1], s[2]) for s in chrono if not s[0].startswith(("use:", "Utc::"))} ==
       {("num_microseconds", "mood/types", 329), ("num_milliseconds", "mood/types", 330),
        ("num_milliseconds", "belief", 192), ("num_milliseconds", "belief", 200), ("num_milliseconds", "rhythm", 232),
        ("hour", "circadian", 138), ("minute", "circadian", 138), ("second", "circadian", 138),
        ("timestamp", "active_hours", 92), ("timestamp", "rhythm", 90), ("ordinal0", "rhythm", 163)},
       "ADR 014's chrono operations")
    fields = datetime_fields()
    ok([f[:3] for f in fields] == SPEC_FACTS["datetime_fields"], "ADR 014's six DateTime fields in five structs")
    ok({f[3:] for f in fields} == {("DateTime<Utc>", "", "Debug, Clone, Serialize, Deserialize")},
       "each a DateTime<Utc> with no serde attribute, in a derived Serialize / Deserialize struct")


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
