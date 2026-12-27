# scripts/p12_names.py — probe P12's name check (port plan §5 step 9, P12; D4, D5, D8; port-parity.md §14.6).
# Cyrius has one global namespace (I/2026-11-11): of two conflicting fns, enum members or constant globals the last wins
# at every use, of two structs the first, and a computed global defined twice gives no warning at all, the earlier
# initializer still running (CLAUDE.md, the toolchain facts; P0-09). Two globals of one name are one storage even when
# their texts are equal: what one source writes, the other reads (measured at M0 part 3b: two files that each declare
# `var X = 0;` build with no warning and share X). [lib.full] links bhava's [lib] with every optional dependency's
# bundle (the seven bridges' siblings and patra, D5 and D8), so a name two of them define would be a silent wrong call,
# a wrong layout or shared state. This reads, as text, every top-level definition of
#   - each vendored bundle: lib/<name>.cyr for every dependency a cyrius.cyml [features] entry selects (`cyrius deps
#     --features <all>` vendors them; scripts/probes/p12_bundles.cyr builds them into one program);
#   - bhava's own sources: src/*.cyr, and src/f64/*.cyr once it exists;
#   - the stdlib leaves: every other .cyr under lib/ (the leaves the bundles include, with the [deps] and [test] stdlib
#     and each platform's alternatives),
# a definition being a fn (`const fn` and `async fn` too, and a fn written inside a top-level statement's block, which
# cyrius 6.7.24 defines as a global fn), var, const, struct, union, enum and each enum member, trait, an impl's method,
# and a #define, wherever it stands (one inside a fn body too: the preprocessor reads lines, not braces). cyrius ends a
# top-level statement that ends with a block (`if (c) { .. }`) at its `}`; this reads one to its first `;` or, when no
# `;` comes first, to the next declaration, so it reads such a statement with the ones after it. An impl's
# method is registered under both names the compiler may give it, `T_m` and `T_Tr_m` for `impl Tr for T`, with the
# trait's default methods an impl inherits: cyrius 6.7.24 defines one of the two (`T_Tr_m` only when two traits, or a
# trait and an inherent impl, give T the same method), so registering both is a conservative superset.
# The text is read as cyrius 6.7.24 reads it. Only LF ends a line (a lone CR does not: PP_SKIPLINE). A `#` opens a
# comment to the line's end, unless it starts a directive (below) or spells one of the lexer's ten attribute words
# (`#assert`, `#regalloc`, `#deprecated`, `#must_use`, `#pure`, `#io`, `#alloc`, `#naked`, `#inline`, `#pe_import`,
# then a blank, the line's end or, for `#assert`, `#deprecated` and `#pe_import`, a `(`: LEXATTRWORD), anywhere in a
# line of code: the rest of that line is code (measured: `#must_use fn f() {...}` and `fn g() {...} #inline fn f()
# {...}` both define f). A top-level `#assert` is read to its `;` (or to the next declaration), and `#pe_import`,
# which registers an import by a string, is an unread form. An `include "file"` that starts a line is followed wherever
# it stands, in a fn body too (ISINCLUDE reads lines).
# Two definitions of one name are `identical` when neither is a `var` and their token texts are equal (comments and
# layout aside): they mean one thing. cyrius 6.7.24 takes an identical struct, union, enum or object-like #define
# silently, warns on an identical fn or impl method (`duplicate fn '<name>' (last definition wins; ...)`) and refuses
# an identical const, trait or function-like #define (`declared twice`; `function-like macro '<name>' is defined in an
# included file`), so a copied fn, method, const, trait or function-like #define fails a warning-free build too
# (measured on two included files holding the same line; a function-like #define in an included file is refused even
# once). Otherwise they are `conflicting`, and a name two `var`s define is always
# conflicting, since the two share one storage. A function-like `#define NAME(...)` is read as a definition of NAME
# (conservative: cyrius 6.7.24 takes one only in the main source, makes no flag of it, and expands it only where NAME
# starts with A-Z, PP_MACRO_START). It fails (exit 1) on
#   - a name a bundle shares with bhava's sources, conflicting;
#   - a name two bundles share, conflicting, unless ALLOWED below records the pair with what was measured and why it
#     is harmless or who fixes it; an ALLOWED entry that no longer matches a conflicting pair fails too, so the list
#     stays measured;
#   - a stdlib leaf's name a bundle defines too, conflicting, and the same for bhava's sources;
#   - a bundle's or a stdlib leaf's name in bhava's namespace (D4: `bhv_`, `_bhv_`, `Bhv`, `BHV_` and their `64`
#     forms), which a module that lands later would collide with;
#   - a name defined twice, conflicting, within one bundle or within bhava's sources. Two arms of one conditional
#     (#ifdef, #ifndef, #ifplat or #if, with its #elif and #else arms) are alternatives, not two definitions, and so are
#     two arms that need one flag (#ifdef, #ifndef or #ifplat) both defined and undefined. An #if or #elif test is not
#     evaluated, so arms of two conditionals, in one file or two, that differ only by such tests are not. A second
#     #else, or an #elif after the #else, is an error since 6.7.20 (REFUSED below; before, the arm it opened was never
#     compiled), so the definitions of such an arm are not read. Directives are read wherever they stand, in fn bodies
#     too, and an #ifdef's, #ifndef's or #define's operand is the word cyrius hashes: to the first blank or line end
#     (PP_HASH), so `#ifndef X;` tests a name `X;` that no #define makes. cyrius keys a flag by that 64-bit hash, not by
#     its name, so two words with one hash are one flag, here as there;
#   - a #define, at any depth, of a name another source tests, at any depth, with #ifdef, #ifndef, #ifplat, #if or
#     #elif (it would switch that source's code), or of another name with the same PP_HASH;
#   - a form this check does not read, which could hide a name: at the top level `mod`, `use`, `#pe_import`, or a
#     statement outside the build's entry, src/main.cyr (`kernel;`, `shared;` and `object;` among them: each is a mode
#     directive that switches the whole build's output, and outside the entry cyrius refuses it since 6.7.22); and at
#     any depth `#derive`, `#ref` (it defines its file's keys as names), an #ifplat of a platform cyrius 6.7.24 does not
#     know, or an #else, #elif or #endif at another brace depth than its conditional's opening line (arms that open or
#     close a brace hide what they enclose from a reading across both arms);
#   - a bundle not pinned by cyrius.lock: the sha256 of its bytes is not the lock's, there is no commit line at its
#     cyrius.cyml tag, or its header's `# Version:` is not that tag; and a stdlib leaf in a bundle's include closure
#     (the leaves it includes, the leaves they include, and so on, each platform's alternatives among them) that is
#     missing from lib/ or whose bytes' sha256 is not the lock's.
# It prints one line per bundle with its counts. The lock check is relative to cyrius.lock: it ties the names read to
# the locked bytes, and does not prove the lock is what the tags resolve. `cyrius deps --locked --features <all>`
# (scripts/gates.sh step 0, which runs before this) is what proves lib/ and cyrius.lock are what the tags resolve.
#
#   python3 -I -B scripts/p12_names.py [--check] [ROOT]   # the check (the default); ROOT defaults to this checkout
#   python3 -I -B scripts/p12_names.py --self-test        # plants collisions and other faults, each must be caught
#                                                        # (it writes a small tree under build/p12_names/selftest/)
#
# Exit 0 when clean, 1 on a problem, 2 on a usage error, an unreadable input, or a cyrius.cyml whose [package].cyrius
# is not TOOLCHAIN (below): every rule above is cyrius 6.7.24's, so a pin move stops the check until they are
# re-measured. Standard library only; it reads rust-old/ never and runs no compiler (ADR 008). The compiler side of
# its rules is scripts/p12_matrix.py, a developer tool that the gates do not run.
import contextlib
import hashlib
import io
import pathlib
import re
import shutil
import sys
import tomllib

# Bundle pairs whose conflicting names are accepted: (name, bundle, bundle, what was measured, why it is harmless or
# who fixes it). Empty: at the tags cyrius.cyml pins (jantu 2.2.0, bodh 2.1.0, sangha 2.0.3, sharira 2.2.0,
# jivanu 2.1.0, mastishk 2.1.0, tanmatra 2.2.0, patra 1.17.3) no two bundles share a name.
ALLOWED = []

# The cyrius release whose preprocessor, lexer and top-level parser this reads sources as. The rules were measured on
# 6.7.18 at M0 part 3b, and measured or read again on 6.7.24 (port-parity.md §14.6 says which of the two). A pin move
# can add an attribute word, a fn prefix or a directive, and a definition after an attribute word this does not know is
# read as a comment, so a cyrius.cyml whose [package].cyrius pins another release stops the check (exit 2) until the
# rules are re-measured and TOOLCHAIN moves with them: the functions port-parity.md §14.6 names re-read at the new tag,
# and MEASURED, REFUSED and ATTRS compiled again with the new compiler (`python3 -I -B scripts/p12_matrix.py`, which
# must print `matrix: ok`). Nothing here enforces the re-measure.
TOOLCHAIN = "6.7.24"

KINDS =("fn", "var", "const", "struct", "union", "enum", "member", "trait", "method", "define")
# A `#` that spells an attribute word is code, and so is the rest of its line (LEXATTRWORD and LEXATTRBOUND at the
# tag: the word, then a space, a tab, CR, LF or the end, or a `(` after the three whose parenthesised form is syntax).
TOKEN = re.compile(r"""
    (?P<ws>[ \t\r\n\f\v]+)
  | (?P<attr>\#(?:(?:assert|deprecated|pe_import)(?=[ \t\r\n(]|\Z)
                |(?:regalloc|must_use|pure|io|alloc|naked|inline)(?=[ \t\r\n]|\Z)))
  | (?P<hash>\#[^\n]*)
  | (?P<str>"(?:[^"\\]|\\.)*")
  | (?P<chr>'(?:\\.|[^'\\\n])[^'\n]*')
  | (?P<id>[A-Za-z_][A-Za-z0-9_]*)
  | (?P<num>[0-9][0-9A-Za-z_.]*)
  | (?P<bad>["'])
  | (?P<p>.)
""", re.X | re.S)
# A directive is `#` and its word with no space between (measured: `#  define X` is a comment to cyrius 6.7.24, and
# `#define X` is not), at the start of a line or after spaces and tabs (PP_SKIP_WS: a CR there makes it no directive;
# the `#` then opens a comment or, spelling an attribute word, code), whatever the brace depth. A word that takes an
# argument is followed by a space or a tab, and #else, #endif and #endplat by a blank or the line's end (ISDEFINE ...
# ISENDPLAT at the tag); any other `#` line is a comment or an attribute's (measured: a bare `#elif`, or `#else;`,
# inside an #ifdef leaves both arms compiled). `#ref "file"` defines the file's keys as names (cyrius 6.7.24,
# PP_REF_LINE), so it is an unread form.
DIRECTIVE = re.compile(r"#(?:(define|ifdef|ifndef|ifplat|if|elif)[ \t]|(else|endif|endplat)(?=[ \t\r]|$)"
                       r"|(derive|ref)\b)[ \t]*(.*)")
# An #ifdef's, #ifndef's or #define's operand as cyrius hashes it: to the first space, tab, CR or LF (PP_HASH).
OPERAND = re.compile(r"[^ \t\r\n]*")
IDENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
UNREAD = ("mod", "use")
# The tokens that open a top-level declaration: a top-level #assert, or a statement, ends before one when it has no
# `;` (a statement that ends with a block, `if (c) { .. }`, has none).
DECL = {"fn", "var", "const", "async", "struct", "union", "enum", "trait", "impl", "include", "mod", "use", "pub",
        "public", "private"}
# The prefixes cyrius 6.7.24 takes before `fn` (_IS_FN_KW: `const fn` since 6.7.2, `async fn` since 6.3.11).
FN_PREFIX = ("const", "async")
# bhava's names (D4): `bhv_` / `_bhv_` fns, `Bhv` types, `BHV_` constants and members, each with its f64 tier's `64`.
OURS = re.compile(r"_*(bhv|Bhv|BHV)(64)?(_|[A-Z]|$)")
# `#ifplat P` is `#ifdef CYRIUS_ARCH_<P>` for the two platforms cyrius 6.7.24 knows (PP_IFPLAT_MATCH: the word, then a
# blank or the line's end). Any other P is false there whatever is defined, and an unread form here. `#endplat` is
# `#endif`.
PLAT = {"x86": "CYRIUS_ARCH_X86", "aarch64": "CYRIUS_ARCH_AARCH64"}
PLAT_WORD = re.compile(r"(x86|aarch64)(?=[ \t\r]|$)")


class Problem(Exception):
    """An input the check cannot read (exit 2)."""


class PinMoved(Problem):
    """cyrius.cyml pins a toolchain other than TOOLCHAIN (exit 2; the self-test fails on it too)."""


def pp_hash(word):
    """cyrius 6.7.24's PP_HASH of a flag's name: h · 31 + byte over its bytes, mod 2^64. The preprocessor keys every
    flag by this value (PP_DEFINE, PP_DEFINED, PP_GETVAL, PP_IFPLAT_MATCH), not by its name, so two names with one hash
    are one flag (measured at M0 part 3b: `#define P12_BB 1` in one included file makes `#ifdef P12_Aa` in another
    true)."""
    h = 0
    for b in word.encode("utf-8"):
        h = (h * 31 + b) & 0xFFFFFFFFFFFFFFFF
    return h


class Def:
    """One top-level definition: its kind, name, token text, condition (held()) and where."""

    __slots__ = ("kind", "name", "text", "cond", "where")

    def __init__(self, kind, name, text, cond, where):
        self.kind, self.name, self.text, self.cond, self.where = kind, name, text, cond, where

    def key(self):
        return (self.kind, self.text)


class Parsed:
    """What one source file defines."""

    def __init__(self, path):
        self.path = path
        self.defs = []
        self.includes = []
        self.unread = []
        self.tested = set()
        self.traits = {}
        self.impls = []


def tokens(text, path):
    """The file's tokens: (kind, value, line). Comments go; the directives DIRECTIVE names stay as `dir`, with (word,
    operand cut at a `#` and stripped, operand as written), and the attribute words as `attr`."""
    out = []
    line = 1
    for m in TOKEN.finditer(text):
        k = m.lastgroup
        v = m.group()
        if k == "bad":
            what = "string" if v == '"' else "character literal"
            raise Problem(f"{path}:{line}: an unterminated {what}")
        if k == "hash":
            start = text.rfind("\n", 0, m.start()) + 1
            if not text[start:m.start()].strip(" \t"):
                d = DIRECTIVE.match(v)
                if d:
                    word = d.group(1) or d.group(2) or d.group(3)
                    out.append(("dir", (word, d.group(4).split("#")[0].strip(), d.group(4)), line))
        elif k != "ws":
            out.append((k, v, line))
        line += v.count("\n")
    return out


def skip_group(toks, i):
    """toks[i] opens a group; the index after its close."""
    depth = 0
    n = len(toks)
    while i < n:
        k, v, _ = toks[i]
        if k == "p" and v in "([{":
            depth += 1
        elif k == "p" and v in ")]}":
            depth -= 1
            if depth == 0:
                return i + 1
        i += 1
    raise Problem(f"an unclosed group from line {toks[-1][2] if toks else 0}")


def to_end(toks, i, brace_ends):
    """From i, the index after the form: a `;` outside every group, or (brace_ends) after a top `{...}`."""
    n = len(toks)
    while i < n:
        k, v, _ = toks[i]
        if k == "p" and v == ";":
            return i + 1
        if k == "p" and v == "{" and brace_ends:
            return skip_group(toks, i)
        if k == "p" and v in "([{":
            i = skip_group(toks, i)
            continue
        i += 1
    return n


def text_of(toks):
    return " ".join(t[1] for t in toks if t[0] != "dir")


def enum_members(body, cond, where):
    """Each member of an enum's body: `NAME`, `NAME = expr` or `NAME(payload)`, its text with its value."""
    items, cur, depth = [], [], 0
    for t in body:
        if t[0] == "dir":
            continue
        if t[0] == "p" and t[1] in "([{":
            depth += 1
        elif t[0] == "p" and t[1] in ")]}":
            depth -= 1
        if depth == 0 and t[0] == "p" and t[1] in ";,":
            if cur:
                items.append(cur)
            cur = []
        else:
            cur.append(t)
    if cur:
        items.append(cur)
    out = []
    val = -1
    for it in items:
        if it[0][0] != "id":
            raise Problem(f"{where}:{it[0][2]}: an enum member that is no name")
        if len(it) > 2 and it[1] == ("p", "=", it[1][2]):
            expr = text_of(it[2:])
            try:
                val = int(expr.replace(" ", ""), 0)
            except ValueError:
                val = None
            value = expr if val is None else str(val)
        else:
            val = None if val is None else val + 1
            value = "?" if val is None else str(val)
        out.append(Def("member", it[0][1], f"{text_of(it)} @ {value}", cond, f"{where}:{it[0][2]}"))
    return out


_PARSED = {}


def parse(text, path, entry=False):
    """Every top-level definition of one file (each text read once: the self-test checks copies of the real texts)."""
    key = (path, entry, text)
    if key not in _PARSED:
        _PARSED[key] = _parse(text, path, entry)
    return _PARSED[key]


def held(levels):
    """The conditions under which the arm being read is compiled: (key, value) pairs; two pairs with one key and other
    values never hold together. None when it is never compiled. A conditional's level is [base, chain, arm, elsed]:
    base is the (("def", PP_HASH of its flag), holds) an #ifdef, #ifndef or #ifplat opens with (None for an #if; the
    hash, as cyrius keys a flag); chain is the key of
    its #if / #elif tests, one per conditional (None while an #ifdef-like one has no #elif); arm counts the #elif and
    #else lines read; elsed is 0 before the level's #else, 1 after it, and 2 after a second #else or an #elif there. As
    in cyrius 6.7.24's PP_PASS, an #elif after any of the four opens a test of its own, so an arm past the first holds
    only when the base does not and no earlier arm did. A second #else, or an #elif after the #else, is an error
    (REFUSED), so no arm it opens is ever compiled."""
    out = []
    for base, chain, arm, elsed in levels:
        if elsed == 2:
            return None
        if base is not None:
            out.append((base[0], base[1] if arm == 0 else not base[1]))
        if chain is not None:
            out.append((chain, arm))
    return tuple(out)


def directives(toks, path, r):
    """Reads every directive of the file, whatever the brace depth, as cyrius 6.7.24's preprocessor does (it reads
    lines, not braces): the names each tests (r.tested), each #define (r.defs), and the unread forms among them
    (r.unread). A conditional whose #else, #elif or #endif stands at another brace depth than its opening line is an
    unread form: its arms open or close a brace, so the braces read across both arms do not delimit the definitions.
    Returns held() before each token, for the top-level definitions."""
    at = []
    cond = []
    opened = []
    chain = 0
    depth = 0
    for k, v, ln in toks:
        at.append(held(cond))
        if k == "p" and v in "([{":
            depth += 1
        elif k == "p" and v in ")]}":
            depth -= 1
        if k != "dir":
            continue
        where = f"{path}:{ln}"
        if v[0] in ("ifdef", "ifndef", "ifplat", "if"):
            opened.append(depth)
        elif v[0] in ("elif", "else", "endif", "endplat") and opened and opened[-1] != depth:
            r.unread.append((where, f"#{v[0]} at brace depth {depth}, its conditional opened at {opened[-1]}"))
        if v[0] in ("endif", "endplat") and opened:
            opened.pop()
        d, rest, raw = v
        word = OPERAND.match(raw).group()
        live = held(cond) is not None
        outer = held(cond[:-1]) is not None
        if d == "define":
            if not word:
                raise Problem(f"{where}: a #define with no name")
            # `#define NAME(` is a function-like macro named NAME (PP_PASS: a `(` before the first blank).
            name = word.split("(", 1)[0]
            tail = raw[len(word):].split("#")[0].strip()
            if live:
                r.defs.append(Def("define", name, f"#define {word} {tail}".strip(), held(cond), where))
        elif d in ("ifdef", "ifndef"):
            if live:
                r.tested.add(word)
            cond.append([(("def", pp_hash(word)), d == "ifdef"), None, 0, 0])
        elif d == "ifplat":
            m = PLAT_WORD.match(raw)
            if m:
                if live:
                    r.tested.add(PLAT[m.group(1)])
                cond.append([(("def", pp_hash(PLAT[m.group(1)])), True), None, 0, 0])
            else:
                r.unread.append((where, f"#ifplat {rest} (a platform cyrius 6.7.24 does not know)"))
                cond.append([(("plat", word), True), None, 0, 0])
        elif d == "if":
            if live:
                r.tested.update(x for x in IDENT.findall(rest) + [word] if x != "defined")
            # Every conditional's tests are its own: two #if blocks, in one file or two, are never alternatives.
            chain += 1
            cond.append([None, ("if", path, chain), 0, 0])
        elif d in ("elif", "else"):
            if cond:
                lv = cond[-1]
                if lv[3]:
                    lv[3] = 2
                else:
                    if d == "elif":
                        if outer:
                            r.tested.update(x for x in IDENT.findall(rest) + [word] if x != "defined")
                        if lv[1] is None:
                            chain += 1
                            lv[1] = ("if", path, chain)
                    else:
                        lv[3] = 1
                    lv[2] += 1
        elif d in ("endif", "endplat"):
            if cond:
                cond.pop()
        elif d in ("derive", "ref"):
            r.unread.append((where, f"#{d} " + rest))
    return at


def form_end(toks, i):
    """toks[i] starts a top-level statement or #assert (`#assert EXPR [,] ["message"] [;]`, cyrius 6.7.24's
    _tl_assert): the index after its `;` outside every group, or of the next declaration keyword or attribute word
    outside every group when it has none (measured at M0 part 3b: after `if (r == 0) { r = 1; }` or `while (..) { .. }`
    at the top level, cyrius 6.7.24 defines the fn or global that follows)."""
    n = len(toks)
    j = i
    while j < n:
        k, v, _ = toks[j]
        if k == "p" and v == ";":
            return j + 1
        if j > i and (k == "attr" or (k == "id" and v in DECL)):
            return j
        if k == "p" and v in "([{":
            j = skip_group(toks, j)
            continue
        j += 1
    return n


def name_at(toks, j, where, what):
    """The name a declaration's keyword is followed by."""
    if j >= len(toks) or toks[j][0] != "id":
        raise Problem(f"{where}: a {what} with no name")
    return toks[j][1]


def block_fns(toks, i, e, at, path, r):
    """Each fn written inside the top-level statement toks[i:e], with a `const` or `async` before it: a fn inside a
    top-level block is a global fn to cyrius 6.7.24, which refuses a nested fn only inside a fn body or a closure
    (measured at M0 part 3b: `if (r == 0) { fn p12_blk(): i64 { return 4; } }` defines p12_blk, and after an included
    `fn p12_blk` warns `duplicate fn`)."""
    j = i
    while j < e:
        if toks[j][:2] == ("id", "fn") and j + 1 < e and toks[j + 1][0] == "id":
            s = j - 1 if j > i and toks[j - 1][0] == "id" and toks[j - 1][1] in FN_PREFIX else j
            f = to_end(toks, j, True)
            if at[s] is not None:
                r.defs.append(Def("fn", toks[j + 1][1], text_of(toks[s:f]), at[s], f"{path}:{toks[j][2]}"))
            j = f
        else:
            j += 1


def _parse(text, path, entry):
    toks = tokens(text, path)
    r = Parsed(path)
    at = directives(toks, path, r)
    i, n = 0, len(toks)
    while i < n:
        k, v, ln = toks[i]
        where = f"{path}:{ln}"
        if k == "dir":
            i += 1
            continue
        c = at[i]
        if k == "attr":
            # A fn's attribute is skipped, with `#deprecated`'s message; `#assert` is a declaration-phase check.
            if v == "#assert":
                # One with no `;` runs on to the next declaration: a fn in a block it runs over is read.
                e = form_end(toks, i)
                block_fns(toks, i, e, at, path, r)
                i = e
            elif v == "#pe_import":
                e = to_end(toks, i, False)
                r.unread.append((where, text_of(toks[i:e])[:80]))
                i = e
            elif v == "#deprecated" and i + 1 < n and toks[i + 1][:2] == ("p", "("):
                i = skip_group(toks, i + 1)
            else:
                i += 1
            continue
        if k == "id" and v in ("pub", "public", "private"):
            i += 1
            # The file-private marker takes an optional `;` (cyrius 6.7.24's _TL_VIS; measured at M0 part 3b: an
            # included file that opens with `private;` builds, and its `pub fn` is called).
            if v == "private" and i < n and toks[i][:2] == ("p", ";"):
                i += 1
            continue
        if k == "id" and v == "include":
            if i + 1 < n and toks[i + 1][0] == "str":
                i += 2
                if i < n and toks[i] == ("p", ";", toks[i][2]):
                    i += 1
                continue
        if k == "id" and v in UNREAD:
            e = to_end(toks, i, False)
            r.unread.append((where, text_of(toks[i:e])[:80]))
            i = e
            continue
        # A definition in an arm cyrius never compiles (c is None) is passed over.
        if k == "id" and (v == "fn" or (v in FN_PREFIX and i + 1 < n and toks[i + 1][:2] == ("id", "fn"))):
            # `const fn NAME` and `async fn NAME` define the fn NAME (measured at M0 part 3b: `const fn p12_cf` after an
            # included `fn p12_cf` warns `duplicate fn`, and so does `async fn` with CYRIUS_ASYNC=1).
            f = i if v == "fn" else i + 1
            name = name_at(toks, f + 1, where, "fn")
            e = to_end(toks, f, True)
            if c is not None:
                r.defs.append(Def("fn", name, text_of(toks[i:e]), c, where))
            i = e
        elif k == "id" and v in ("var", "const"):
            e = to_end(toks, i, False)
            j = i + 1
            while j < e and c is not None:
                if toks[j][0] == "id":
                    r.defs.append(Def(v, toks[j][1], text_of(toks[i:e]), c, where))
                j += 1
                if j < e and toks[j][0] == "p" and toks[j][1] == ",":
                    j += 1
                    continue
                break
            i = e
        elif k == "id" and v in ("struct", "union", "enum", "trait"):
            j = i
            while j < n and not (toks[j][0] == "p" and toks[j][1] in "{;"):
                j += 1
            if j >= n:
                raise Problem(f"{where}: a {v} with no body")
            e = skip_group(toks, j) if toks[j][1] == "{" else j + 1
            body = toks[j + 1:e - 1] if toks[j][1] == "{" else []
            if e < n and toks[e][0] == "p" and toks[e][1] == ";":
                e += 1
            name = name_at(toks, i + 1, where, v)
            if c is not None:
                r.defs.append(Def(v, name, text_of(toks[i:e]), c, where))
                if v == "enum":
                    r.defs.extend(enum_members(body, c, path))
                if v == "trait":
                    r.traits[name] = members_of(body)
            i = e
        elif k == "id" and v == "impl":
            j = i + 1
            head = []
            while j < n and toks[j] != ("p", "{", toks[j][2]):
                head.append(toks[j][1])
                j += 1
            if j >= n or not head:
                raise Problem(f"{where}: an impl with no body")
            e = skip_group(toks, j)
            typ = head[-1]
            trait = head[0] if len(head) == 3 and head[1] == "for" else None
            ms = members_of(toks[j + 1:e - 1])
            if c is not None:
                for m, has_body, mtext in ms:
                    body = f"impl {' '.join(head)} :: {mtext}"
                    r.defs.append(Def("method", f"{typ}_{m}", body, c, where))
                    if trait:
                        r.defs.append(Def("method", f"{typ}_{trait}_{m}", body, c, where))
                r.impls.append((trait, typ, {m for m, _, _ in ms}, c, where))
            i = e
        else:
            # A statement: read in the build's entry, an unread form elsewhere. A fn written inside its block is read.
            e = form_end(toks, i)
            if not entry:
                r.unread.append((where, text_of(toks[i:e])[:80]))
            block_fns(toks, i, e, at, path, r)
            i = e
    # An `include "file"` that starts a line is expanded wherever it stands, in a fn body too (cyrius 6.7.24's
    # ISINCLUDE reads lines, not braces; measured at M0 part 3b: a fn body's `include "ib_a.cyr"` declares that file's
    # var in the fn), so the closure follows each one, and every top-level one.
    depth = 0
    for j, (k, v, ln) in enumerate(toks):
        if k == "p" and v in "([{":
            depth += 1
        elif k == "p" and v in ")]}":
            depth -= 1
        elif (k, v) == ("id", "include") and j + 1 < n and toks[j + 1][0] == "str" and (
                depth == 0 or j == 0 or toks[j - 1][2] < ln):
            r.includes.append(toks[j + 1][1][1:-1])
    r.unread.sort(key=lambda u: int(u[0].rsplit(":", 1)[1]))
    return r


def members_of(body):
    """The fns of an impl's or a trait's body: (name, has a body, text)."""
    out = []
    k = 0
    while k < len(body):
        if body[k][0] == "id" and body[k][1] == "fn":
            e = to_end(body, k, True)
            out.append((body[k + 1][1], body[e - 1][1] == "}", text_of(body[k:e])))
            k = e
        else:
            k += 1
    return out


def side_defs(parsed):
    """One source set's definitions by name, with the default methods each `impl Tr for T` inherits from a trait the
    set declares."""
    traits = {}
    for p in parsed:
        traits.update(p.traits)
    out = {}
    for p in parsed:
        for d in p.defs:
            out.setdefault(d.name, []).append(d)
        for trait, typ, own, c, where in p.impls:
            for m, has_body, mtext in traits.get(trait, ()):
                if has_body and m not in own:
                    body = f"impl {trait} for {typ} :: default {mtext}"
                    for name in (f"{typ}_{m}", f"{typ}_{trait}_{m}"):
                        out.setdefault(name, []).append(Def("method", name, body, c, where))
    return out


def same(a, b):
    """1 when two definition lists of one name are identical: the same token texts, and no `var` among them (two
    globals of one name are one storage, whatever their texts)."""
    if any(d.kind == "var" for d in list(a) + list(b)):
        return False
    return sorted({d.key() for d in a}) == sorted({d.key() for d in b})


def exclusive(c1, c2):
    """1 when two conditions (held()) can never hold together (two arms of one conditional among them)."""
    for k1, b1 in c1:
        for k2, b2 in c2:
            if k1 == k2 and b1 != b2:
                return True
    return False


def counts(defs):
    c = {k: 0 for k in KINDS}
    for ds in defs.values():
        for d in ds:
            c[d.kind] += 1
    return c


def fmt_counts(c):
    return ", ".join(f"{k} {c[k]:,}" for k in KINDS if c[k])


def internal(defs):
    """Names defined more than once in one source set, in one configuration: (identical, conflicting) name lists."""
    ident, confl = [], []
    for name, ds in defs.items():
        if len(ds) < 2:
            continue
        clash = False
        differ = False
        for a in range(len(ds)):
            for b in range(a + 1, len(ds)):
                if exclusive(ds[a].cond, ds[b].cond):
                    continue
                clash = True
                if not same([ds[a]], [ds[b]]):
                    differ = True
        if clash:
            (confl if differ else ident).append(name)
    return sorted(ident), sorted(confl)


def show(ds):
    d = ds[0]
    t = d.text if len(d.text) <= 70 else d.text[:67] + "..."
    return f"{d.kind} at {d.where}: {t}"


def check(bundles, ours, leaves, allowed, entry=None):
    """The check proper. bundles: {name: {"path", "text", ...}} in order; ours and leaves: {path: text}. Returns
    (problems, stats)."""
    problems = []
    bp = {b: parse(v["text"], v["path"]) for b, v in bundles.items()}
    op = [parse(t, p, entry=(p == entry)) for p, t in ours.items()]
    lp = [parse(t, p) for p, t in leaves.items()]
    bd = {b: side_defs([p]) for b, p in bp.items()}
    od = side_defs(op)
    ld = side_defs(lp)
    for p in list(bp.values()) + op + lp:
        for where, what in p.unread:
            problems.append(f"UNREAD {where}: a form this check does not read: {what}")
    # Internal duplicates.
    for label, defs in [("bhava's sources", od)] + [(f"bundle {b}", d) for b, d in bd.items()]:
        ident, confl = internal(defs)
        for name in confl:
            problems.append(f"CONFLICT {name}: defined twice in {label}, conflicting: {show(defs[name])}")
    # #define against what another source tests, by the flag's PP_HASH (cyrius keys a flag by it, so a #define of
    # another name with the same hash switches the test too).
    sources = [("bhava", op)] + [(b, [p]) for b, p in bp.items()] + [("the stdlib leaves", lp)]
    for sname, ps in sources:
        tested = {}
        for p in ps:
            for w in p.tested:
                tested.setdefault(pp_hash(w), set()).add(w)
        for oname, ops in sources:
            if oname == sname:
                continue
            for p in ops:
                for d in p.defs:
                    words = tested.get(pp_hash(d.name), set()) if d.kind == "define" else set()
                    if d.name in words:
                        problems.append(f"CONFLICT {d.name}: #define at {d.where} switches a test in {sname}")
                    elif words:
                        problems.append(f"CONFLICT {d.name}: #define at {d.where} switches a test in {sname} (of "
                                        f"{', '.join(sorted(words))}, which has the same PP_HASH)")
    stats = {"bhava": od, "bundles": bd, "leaves": ld, "pairs": 0, "shared": 0, "identical": 0, "conflicting": 0,
             "allowed": 0, "per": {}}
    allow = {}
    for e in allowed:
        allow[(e[0], frozenset(e[1:3]))] = e
    used = set()
    names = list(bundles)
    for b in names:
        stats["per"][b] = {"bhava": [0, 0], "bundles": [0, 0], "leaves": [0, 0]}
    for b in names:
        for name in sorted(set(bd[b]) & set(od)):
            ok = same(bd[b][name], od[name])
            stats["per"][b]["bhava"][0 if ok else 1] += 1
            if not ok:
                problems.append(f"CONFLICT {name}: bundle {b} ({show(bd[b][name])}) and bhava ({show(od[name])})")
        for name in sorted(set(bd[b]) & set(ld)):
            ok = same(bd[b][name], ld[name])
            stats["per"][b]["leaves"][0 if ok else 1] += 1
            if not ok:
                problems.append(f"CONFLICT {name}: bundle {b} ({show(bd[b][name])}) and a stdlib leaf "
                                f"({show(ld[name])})")
    for x in range(len(names)):
        for y in range(x + 1, len(names)):
            a, b = names[x], names[y]
            stats["pairs"] += 1
            for name in sorted(set(bd[a]) & set(bd[b])):
                stats["shared"] += 1
                ok = same(bd[a][name], bd[b][name])
                for z in (a, b):
                    stats["per"][z]["bundles"][0 if ok else 1] += 1
                if ok:
                    stats["identical"] += 1
                    continue
                stats["conflicting"] += 1
                k = (name, frozenset((a, b)))
                if k in allow:
                    used.add(k)
                    stats["allowed"] += 1
                    continue
                problems.append(f"CONFLICT {name}: bundles {a} ({show(bd[a][name])}) and {b} ({show(bd[b][name])})")
    for k, e in allow.items():
        if k not in used:
            problems.append(f"STALE allow-list entry {e[0]} ({e[1]}, {e[2]}): no longer a conflicting pair")
        elif not (len(e) == 5 and e[3].strip() and e[4].strip()):
            problems.append(f"STALE allow-list entry {e[0]}: it needs what was measured and why")
    for name in sorted(set(od) & set(ld)):
        if not same(od[name], ld[name]):
            problems.append(f"CONFLICT {name}: bhava ({show(od[name])}) and a stdlib leaf ({show(ld[name])})")
    for label, defs in [(f"bundle {b}", d) for b, d in bd.items()] + [("the stdlib leaves", ld)]:
        for name in sorted(n for n in defs if OURS.match(n)):
            problems.append(f"CONFLICT {name}: {label} defines a name in bhava's namespace ({show(defs[name])})")
    return problems, stats


def source(p):
    """A source file's text as cyrius reads it: its UTF-8 bytes, every CR kept (only LF ends a line; a lone CR is a
    blank inside one, so a `#` after it opens a comment). One that is not UTF-8 is an input this cannot read."""
    try:
        return p.read_bytes().decode("utf-8")
    except UnicodeDecodeError as e:
        raise Problem(f"{p} is not UTF-8 ({e.reason} at byte {e.start})") from None


def closure(root, includes):
    """Every lib/ file reachable from these includes, whatever #ifdef they sit under, missing ones included: {path: the
    fewest includes that reach it (1 for one of these)}."""
    seen, todo = {}, [(f, 1) for f in includes]
    k = 0
    while k < len(todo):
        f, depth = todo[k]
        k += 1
        if f in seen:
            continue
        seen[f] = depth
        p = root / f
        if p.is_file():
            todo.extend((g, depth + 1) for g in parse(source(p), f).includes)
    return seen


def lock_problems(root, bundles, lock_text):
    """A bundle not pinned by the lock, or a leaf of its include closure missing from lib/ or from the lock. Every
    sha256 is of the file's bytes, as cyrius.lock's are."""
    problems = []
    sums, commits = {}, {}
    for line in lock_text.splitlines():
        f = line.split("\t")
        if len(f) == 5 and f[0] == "commit":
            commits[f[2]] = (f[1], f[4])
        else:
            g = line.split()
            if len(g) == 2 and re.fullmatch(r"[0-9a-f]{64}", g[0]):
                sums[g[1]] = g[0]
    reached = {}
    for b, v in bundles.items():
        got = hashlib.sha256(v["bytes"]).hexdigest()
        if sums.get(v["path"]) != got:
            problems.append(f"UNLOCKED {v['path']}: its sha256 is not cyrius.lock's ({sums.get(v['path'], 'absent')})")
        c = commits.get(v["dep"])
        if c is None or c[1] != v["tag"]:
            problems.append(f"UNLOCKED {v['dep']}: no cyrius.lock commit line at tag {v['tag']} ({c})")
        m = re.search(r"^# Version: (\S+?)[ \t\r]*$", v["text"], re.M)
        if not m or m.group(1) != v["tag"]:
            problems.append(f"UNLOCKED {v['path']}: its header's version is {m.group(1) if m else 'absent'}, "
                            f"cyrius.cyml's tag {v['tag']}")
        for inc in closure(root, v["includes"]):
            reached.setdefault(inc, []).append(v["path"])
    for inc in sorted(reached):
        p = root / inc
        by = ", ".join(reached[inc])
        if not p.is_file():
            problems.append(f"LEAF {inc} (in the include closure of {by}): not in lib/")
        elif sums.get(inc) != hashlib.sha256(p.read_bytes()).hexdigest():
            problems.append(f"LEAF {inc} (in the include closure of {by}): its sha256 is not cyrius.lock's")
    return problems, commits, len(reached)


def load(root):
    """Reads the manifest, the bundles (text and bytes), bhava's sources and the leaves."""
    man = tomllib.loads((root / "cyrius.cyml").read_text(encoding="utf-8"))
    pkg = man.get("package")
    pin = pkg.get("cyrius") if isinstance(pkg, dict) else None
    if pin != TOOLCHAIN:
        raise PinMoved(f"cyrius.cyml pins {'no cyrius' if pin is None else f'cyrius {pin}'}, and p12_names.py reads "
                       f"sources as cyrius {TOOLCHAIN} does: re-measure its rules (port-parity.md §14.6), then update "
                       "TOOLCHAIN")
    deps = man.get("deps", {})
    bundles = {}
    for feat, ds in man.get("features", {}).items():
        for dep in ds:
            spec = deps.get(dep)
            if not isinstance(spec, dict):
                raise Problem(f"cyrius.cyml: feature {feat} selects {dep}, which has no [deps.{dep}]")
            for mod in spec.get("modules", []):
                # `cyrius deps` vendors a module as lib/<file> when its stem is its dependency's name, and as
                # lib/<dependency>_<file> when not ([deps.jantu64]'s dist/jantu-f64.cyr: lib/jantu64_jantu-f64.cyr;
                # measured at M12 on cyrius 6.7.24).
                mp = pathlib.PurePosixPath(mod)
                path = "lib/" + (mp.name if mp.stem == dep else f"{dep}_{mp.name}")
                f = root / path
                if not f.is_file():
                    raise Problem(f"no {path} (run `cyrius deps --features <every feature>`)")
                text = source(f)
                bundles[pathlib.PurePosixPath(mod).stem] = {
                    "path": path, "text": text, "bytes": f.read_bytes(), "dep": dep, "tag": spec.get("tag", "?"),
                    "feature": feat, "includes": list(dict.fromkeys(parse(text, path).includes))}
    if not bundles:
        raise Problem("cyrius.cyml selects no optional dependency in [features]")
    ours = {}
    for d in ("src", "src/f64"):
        for p in sorted((root / d).glob("*.cyr")):
            ours[str(p.relative_to(root))] = source(p)
    bpaths = {v["path"] for v in bundles.values()}
    leaves = {}
    for p in sorted((root / "lib").rglob("*.cyr")):
        rel = str(p.relative_to(root))
        if rel not in bpaths:
            leaves[rel] = source(p)
    entry = man.get("build", {}).get("entry", "src/main.cyr")
    return bundles, ours, leaves, entry


def tier_sets(bundles):
    """The programs whose bundles meet, [(tier, {name: bundle})]: the f32 tier's, every feature but the f64 tier's own
    (`<feature>64`, M12), and, when there are such features, the f64 tier's, each bridge's f64 feature in place of its
    f32 one. A sibling's f32 and f64 bundles each hold its shared files and never meet in one build, so they are never
    checked against each other; every other pair is, in the set it is linked in."""
    f64_features = {v["feature"] for v in bundles.values() if v["feature"].endswith("64")}
    f32 = {b: v for b, v in bundles.items() if v["feature"] not in f64_features}
    f64 = {b: v for b, v in bundles.items() if v["feature"] in f64_features or v["feature"] + "64" not in f64_features}
    return [("f32", f32), ("f64", f64)] if f64_features else [("f32", f32)]


def run_check(root):
    try:
        bundles, ours, leaves, entry = load(root)
        problems, stats = [], {}
        for tier, tb in tier_sets(bundles):
            pr, stats[tier] = check(tb, ours, leaves, ALLOWED, entry)
            problems += [p for p in pr if p not in problems]
        st = stats["f32"]
        lp, commits, nreached = lock_problems(root, bundles, (root / "cyrius.lock").read_text(encoding="utf-8"))
    except (Problem, OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as e:
        print(f"p12_names: cannot read the inputs: {e}")
        return 2
    problems = lp + problems
    od = st["bhava"]
    nf = sum(1 for p in ours if p.startswith("src/f64/"))
    print(f"p12_names: bhava's sources ({len(ours)} files in src/, {nf} in src/f64/): {sum(map(len, od.values())):,} "
          f"definitions of {len(od):,} names ({fmt_counts(counts(od))})")
    for b, v in bundles.items():
        bst = next(x for x in stats.values() if b in x["bundles"])
        d = bst["bundles"][b]
        per = bst["per"][b]
        c = commits.get(v["dep"], ("?", "?"))
        leaves_needed = closure(root, v["includes"])
        print(f"p12_names: {b} {v['tag']} ({v['path']}, feature {v['feature']}, commit {c[0][:8]}): "
              f"{sum(map(len, d.values())):,} definitions of {len(d):,} names ({fmt_counts(counts(d))}); "
              f"{len(v['includes'])} stdlib includes, {len(leaves_needed)} leaves with theirs; shared with bhava "
              f"{sum(per['bhava'])}, with the other bundles {sum(per['bundles'])}, with the leaves "
              f"{sum(per['leaves'])} (conflicting {per['bhava'][1]}, {per['bundles'][1]}, {per['leaves'][1]})")
    ld = st["leaves"]
    for tier, x in stats.items():
        print(f"p12_names: the {tier} tier's bundle pairs {x['pairs']}: {x['shared']} shared names ({x['identical']} "
              f"identical, {x['conflicting']} conflicting, {x['allowed']} of them allow-listed; {len(ALLOWED)} "
              "allow-list entries)")
    print(f"p12_names: the stdlib leaves ({len(leaves)} files): {len(ld):,} names, defined again by "
          f"{sum(1 for p in problems if 'stdlib leaf' in p)} bundle or bhava definitions; {nreached} of them in the "
          f"bundles' include closures, each checked against cyrius.lock")
    for p in problems:
        print(f"p12_names: {p}")
    if problems:
        print(f"p12_names: FAILED ({len(problems)} problems)")
        return 1
    print(f"p12_names: ok: {len(bundles)} bundles, each locked (against cyrius.lock), share no conflicting name with "
          "bhava, with each other or with the stdlib leaves")
    return 0


# ── the self-test ──────────────────────────────────────────────────────────────────────────────────────────────────

# Texts measured against cyrius 6.7.24, each with the fns it compiles twice: built on x86_64 ELF under every set of the
# flags it tests (4 to 32 sets; the platform flag as `#define CYRIUS_ARCH_AARCH64 1`), each text warns `duplicate fn`
# for exactly these names, under some set, and for no other (scripts/p12_matrix.py compiles them again). --self-test
# reads each the same way.
MEASURED = {
    # #ifdef, #ifndef and #if blocks that can both hold, against alternatives.
    "e": ("#ifdef P12_A\nfn e1() { return 1; }\n#endif\n#ifdef P12_B\nfn e1() { return 2; }\n#endif\n"
          "#ifdef P12_A\nfn e2() { return 1; }\n#endif\n#ifdef P12_A\nfn e2() { return 2; }\n#endif\n"
          "#ifdef P12_A\nfn e3() { return 1; }\n#endif\n#ifndef P12_A\nfn e3() { return 2; }\n#endif\n"
          "#ifdef P12_A\nfn e4() { return 1; }\n#else\nfn e5() { return 0; }\n#endif\nfn e4() { return 2; }\n"
          "#ifdef P12_A\nfn e6() { return 1; }\n#else\nfn e7() { return 1; }\n#endif\n"
          "#ifndef P12_A\nfn e7() { return 2; }\n#endif\n"
          "  #ifdef P12_E\nfn e8() { return 1; }\n  #else\nfn e8() { return 2; }\n  #endif\n"
          "#if P12_C\nfn h1() { return 1; }\n#elif P12_D\nfn h1() { return 2; }\n#else\nfn h1() { return 3; }\n"
          "#endif\n#if P12_C\nfn h2() { return 1; }\n#endif\n#if P12_D\nfn h2() { return 2; }\n#endif\n"
          "#if P12_C\nfn h3() { return 1; }\n#else\nfn h4() { return 1; }\n#endif\n"
          "#if P12_D\nfn h4() { return 2; }\n#endif\n"
          "#if P12_C\nfn h5() { return 1; }\n#endif\n#ifdef P12_A\nfn h6() { return 1; }\n#elif P12_B\n"
          "fn h5() { return 2; }\n#endif\n", ["e1", "e2", "e4", "e7", "h2", "h4", "h5"]),
    # An #elif after an #ifdef-like line, and #ifplat as #ifdef CYRIUS_ARCH_<P>.
    "k": ("#ifdef P12_A\nfn k1() { return 1; }\nfn k3() { return 1; }\n#elif P12_B\nfn k1() { return 2; }\n"
          "fn k2() { return 1; }\n#else\nfn k1() { return 3; }\nfn k4() { return 1; }\n#endif\n"
          "#ifndef P12_A\nfn k2() { return 2; }\nfn k3() { return 2; }\n#endif\n"
          "#ifdef P12_A\nfn k4() { return 2; }\n#endif\n"
          "#ifplat aarch64\nfn k5() { return 1; }\n#elif P12_B\nfn k5() { return 2; }\n#endplat\n"
          "#ifdef CYRIUS_ARCH_AARCH64\nfn k6() { return 1; }\n#endif\n"
          "#ifplat aarch64\nfn k6() { return 2; }\nfn k7() { return 1; }\n#endplat\n"
          "#ifndef CYRIUS_ARCH_AARCH64\nfn k7() { return 2; }\n#endif\n", ["k2", "k6"]),
    # Nested: #ifplat / #elif inside #ifdef, #elif / #else against nested #ifndefs (the round-3 verifier's nest.cyr).
    "n": ("#ifdef P12_A\n#ifplat aarch64\nfn n1() { return 1; }\n#elif P12_B\nfn n1() { return 2; }\n#endplat\n#else\n"
          "fn n1() { return 3; }\n#endif\n#ifndef P12_A\nfn n1() { return 4; }\n#endif\n"
          "#ifdef P12_A\nfn n2() { return 1; }\n#elif P12_B\nfn n3() { return 1; }\n#else\nfn n2() { return 2; }\n"
          "#endif\n#ifndef P12_A\n#ifndef P12_B\nfn n2() { return 3; }\n#endif\n#endif\n"
          "#ifdef CYRIUS_ARCH_AARCH64\n#ifdef P12_B\nfn n5() { return 1; }\n#endif\n#endif\n"
          "#ifplat aarch64\n#elif P12_B\n#else\nfn n5() { return 2; }\n#endplat\n", ["n1", "n2"]),
    # A directive word with no blank after it is a comment: a bare #elif or #if, and #else;.
    "z": ("#ifdef P12_A\nfn z2() { return 1; }\n#elif\nfn z2() { return 2; }\n#endif\n"
          "#ifdef P12_A\nfn z3() { return 1; }\n#else;\nfn z3() { return 2; }\n#endif\n"
          "#ifdef P12_B\nfn z5() { return 1; }\n#if\n#else\nfn z5() { return 2; }\n#endif\n", ["z2", "z3"]),
    # A <TAB> after each directive word (t1-t4); a mid-line #else (m1); an operand cyrius reads to its first blank (g1,
    # g2: `P12_A;` and `P12_A#c` are names of their own; g3: a comment after a blank); a `#` after a lone CR, mid-line
    # or at a line's start (c1, c2), and CRLF line ends (c3, c4).
    "w": ("#ifdef\tP12_A\nfn t1() { return 1; }\n#else\nfn t1() { return 2; }\n#endif\n"
          "#ifndef\tP12_A\nfn t2() { return 1; }\n#else\nfn t2() { return 2; }\n#endif\n"
          "#if\tP12_B\nfn t3() { return 1; }\n#elif\tP12_A\nfn t3() { return 2; }\n#else\nfn t3() { return 3; }\n"
          "#endif\n#define\tP12_TD 1\n#ifdef P12_TD\nfn t4() { return 1; }\n#else\nfn t4() { return 2; }\n#endif\n"
          "#ifdef P12_A\nfn m1() { return 1; } #else\nfn m1() { return 2; }\n#endif\n"
          "#ifndef P12_A;\nfn g1() { return 1; }\n#endif\n#ifdef P12_A\nfn g1() { return 2; }\n#endif\n"
          "#ifdef P12_A#c\nfn g2() { return 1; }\n#endif\n#ifndef P12_A\nfn g2() { return 2; }\n#endif\n"
          "#ifdef P12_A # a comment\nfn g3() { return 1; }\n#endif\n#ifndef P12_A\nfn g3() { return 2; }\n#endif\n"
          "#ifdef P12_A\nfn c1() { return 1; }\r#else\nfn c1() { return 2; }\n#endif\n"
          "#ifdef P12_A\nfn c2() { return 1; }\n\r#else\nfn c2() { return 2; }\n#endif\n"
          "#ifdef P12_A\r\nfn c3() { return 1; }\r\n#else\r\nfn c3() { return 2; }\r\n#endif\r\n"
          "#ifdef P12_A\r\nfn c4() { return 1; }\r\n#endif\r\n#ifndef P12_A\r\nfn c4() { return 2; }\r\n#endif\r\n",
          ["c1", "c2", "g1", "g2", "m1"]),
}
# Texts cyrius refuses under every set of the flags they test, each with its error (scripts/p12_matrix.py builds them
# again): a second #else, and an #elif after the #else. Up to 6.7.19 both built, and the arm after was never compiled.
REFUSED = {
    "n4": ("#ifdef P12_A\nfn n4() { return 1; }\n#else\nfn n4() { return 2; }\n#else\nfn n4() { return 3; }\n#endif\n",
           "#else after #else"),
    "n6": ("#ifdef P12_A\nfn n6() { return 1; }\n#else\nfn n6() { return 2; }\n#elif P12_B\nfn n6() { return 3; }\n"
           "#endif\n", "#elif after #else"),
}
# Attribute words: each fn here but at7, at10 and at12 is defined (measured at M0 part 3b; scripts/p12_matrix.py).
ATTRS = ('struct Pt { a; b; }\n#inline fn at1() { return 0; }\n#deprecated("old") fn at2() { return 0; }\n'
         '#assert 1 == 1, "m"; fn at3() { return 0; }\n#assert 2 == 2, "m"\nfn at4() { return 0; }\n'
         'fn at5() { return 0; } #pure fn at6() { return 0; }\n#ioctl fn at7() { return 0; }\n'
         '#must_use #pure fn at8() { return 0; }\n#pure fn at9() { return 0; } # fn at10() { return 0; }\n'
         '#assert sizeof(Pt) == 16, "a\nb";\nfn at11() { return 0; }\n#inline(always) fn at12() { return 0; }\n')


def _side(text, path="t.cyr"):
    return side_defs([parse(text, path)])


def _selftest_parse(fails):
    t = '''# fn ghost() { }  a comment
var s = "fn in_string() { # not a comment"; var c = '{'; var q = '"'; var e = '\\'';
fn real(a: f64, b): f64 { if (a < 0.0) { return "}"; } return a; }
pub fn exported() { return 0; }
enum Flat { F_A = 3; F_B; F_C = 0x10, F_D }
enum Result2<T, E>: stack { Ok2(v); Err2(e); }
struct Pt<T> { x: T; y; }
union Un { w; d: f64; }
var a1, a2 = pair();
const K = 7;
var tab: f64[2] = {1.0, 2.0};
#define P12_FLAG 1
    #define P12_INDENTED 1
#  define P12_COMMENT 1
#ifdef CYRIUS_TARGET_WIN
fn alt() { return 1; }
#else
fn alt() { return 2; }
#endif
#ifplat x86
fn plat() { return 1; }
fn after() { return 1; }
#else
fn plat() { return 2; }
#endplat
fn after() { return 2; }
trait Show { fn show(self): i64; fn twice(self): i64 { return self.show() * 2; } }
impl Show for Pt { fn show(self): i64 { return 1; } }
impl Pt { fn new(x): Pt { var p: Pt; return p; } }
'''
    d = _side(t)
    want = {"s", "c", "q", "e", "real", "exported", "Flat", "F_A", "F_B", "F_C", "F_D", "Result2", "Ok2", "Err2", "Pt",
            "Un", "a1", "a2", "K", "tab", "P12_FLAG", "P12_INDENTED", "alt", "plat", "after", "Show", "Pt_show",
            "Pt_Show_show", "Pt_twice", "Pt_Show_twice", "Pt_new"}
    if set(d) != want:
        fails.append(f"parse: names {sorted(set(d) ^ want)} differ from the planted set")
    if "ghost" in d or "in_string" in d:
        fails.append("parse: a name in a comment or a string was read as a definition")
    vals = {n: d[n][0].text for n in ("F_A", "F_B", "F_C", "F_D") if n in d}
    if vals != {"F_A": "F_A = 3 @ 3", "F_B": "F_B @ 4", "F_C": "F_C = 0x10 @ 16", "F_D": "F_D @ 17"}:
        fails.append(f"parse: the enum members' values {vals}")
    ident, confl = internal(d)
    # `after` is defined under #ifplat and again after its #endplat, so the two can both hold: #endplat must pop.
    if ident or confl != ["after"]:
        fails.append(f"parse: #ifdef / #ifplat alternatives, want only `after` conflicting ({ident}, {confl})")
    d2 = _side("fn twice() { return 1; }\nfn twice() { return 2; }\nvar g2 = 0;\nvar g2 = 0;\n")
    if internal(d2)[1] != ["g2", "twice"]:
        fails.append(f"parse: a fn defined twice, differently, or a global twice, is not a conflict ({internal(d2)})")
    # The measured texts: what cyrius 6.7.24 compiles twice under some set of defines is exactly what this reads as
    # conflicting.
    for key, (text, want) in MEASURED.items():
        got = internal(_side(text, f"{key}.cyr"))
        if got != ([], want):
            fails.append(f"parse: measured text {key} read as {got}, where cyrius 6.7.24 compiles twice {want}")
    # An arm cyrius refuses adds no definition: n4 and n6 stay two alternatives.
    for key, (text, _) in REFUSED.items():
        got = _side(text, f"{key}.cyr")
        if internal(got) != ([], []) or len(got.get(key, [])) != 2:
            fails.append(f"parse: refused text {key} read as {[(d.name, d.where) for d in got.get(key, [])]}")
    d4 = parse(MEASURED["k"][0], "k.cyr")
    if d4.tested != {"P12_A", "P12_B", "CYRIUS_ARCH_AARCH64"} or d4.unread:
        fails.append(f"parse: the flags an #ifdef, #ifndef, #elif or #ifplat tests ({sorted(d4.tested)}, {d4.unread})")
    d7 = parse(MEASURED["w"][0], "w.cyr")
    if (d7.tested != {"P12_A", "P12_B", "P12_A;", "P12_A#c", "P12_TD"}
            or [(x.name, x.where) for x in d7.defs if x.kind == "define"] != [("P12_TD", "w.cyr:18")]):
        fails.append(f"parse: <TAB> after a directive word, or an operand to its first blank "
                     f"({sorted(d7.tested)}, {[(x.name, x.where) for x in d7.defs if x.kind == 'define']})")
    p = parse("#ifplat x86_64\nfn k8() { return 1; }\n#endplat\n#ifplat\tx86\nfn k8() { return 2; }\n#endplat\n"
              "#ifdef P12_Z\n#ifplat x86_64\n#endplat\nfn k9() { return 1; }\n#else\nfn k9() { return 2; }\n#endif\n"
              "#ifplat x86#c\n#endplat\n#ifplat foo x86\n#endplat\n#ifplat aarch64\r\n#endplat\r\n", "t5.cyr")
    if ([w for w, _ in p.unread] != ["t5.cyr:1", "t5.cyr:8", "t5.cyr:14", "t5.cyr:16"]
            or p.tested != {"CYRIUS_ARCH_X86", "CYRIUS_ARCH_AARCH64", "P12_Z"} or "k9" in internal(side_defs([p]))[1]):
        fails.append(f"parse: #ifplat x86_64, x86#c, foo x86, <TAB>x86 and aarch64<CR>, and #endplat ({p.unread}, "
                     f"{p.tested}, {internal(side_defs([p]))})")
    # Directives in bodies are read (the preprocessor reads lines), and so is a #define's first word alone; an arm after
    # a second #else, or after an #elif that follows the #else, is refused (REFUSED), so its #define and its tests are
    # not read either.
    p = parse("fn b1() {\n#ifdef P12_IN\n    return 1;\n#endif\n#define P12_INDEF 1\n    return 0;\n}\n"
              "struct Sb {\n#ifndef P12_IN2\n    a;\n#endif\n    b;\n}\n#define P12_NAMED OTHER_NAME\n"
              "#ifdef P12_Q\n#else\n#else\n#define P12_DEAD 1\nfn dead() { return 0; }\n#ifdef P12_DT\n#elif P12_DE3\n"
              "#endif\n#endif\n"
              "#ifdef P12_Q\n#else\n#elif P12_DE\n#define P12_DEAD2 1\n#endif\n", "b.cyr")
    got = sorted((x.name, x.where) for x in p.defs if x.kind in ("define", "fn"))
    if p.tested != {"P12_IN", "P12_IN2", "P12_Q"} or got != [("P12_INDEF", "b.cyr:5"), ("P12_NAMED", "b.cyr:14"),
                                                             ("b1", "b.cyr:1")]:
        fails.append(f"parse: directives in a body, a #define's name, or an arm never compiled ({sorted(p.tested)}, "
                     f"{got})")
    # A conditional whose arms move the brace depth hides what they enclose from a reading across both arms (measured
    # at M0 part 3b: without P12_A, cyrius 6.7.24 compiles p12_inner below as a top-level fn; with it, it refuses `fn
    # 'p12_inner' is defined inside fn 'p12_wrap'`), so each such #endif is an unread form.
    p = parse("#ifdef P12_A\nfn p12_wrap(): i64 {\n#endif\nfn p12_inner(): i64 { return 5; }\n#ifdef P12_A\n"
              "    return 1;\n}\n#endif\n", "br.cyr")
    if [w for w, _ in p.unread] != ["br.cyr:3", "br.cyr:8"]:
        fails.append(f"parse: a conditional whose arms open or close a brace was read ({p.unread})")
    # The same for an #else or an #elif at another depth (the round-4 verifier's form, measured at M0 part 3b: without
    # P12_A cyrius 6.7.24 compiles vec_new below as a top-level fn, so after an included vec_new it warns `duplicate
    # fn`; with P12_A it builds cleanly), and for #ifplat / #endplat.
    tn = ("fn al_pre(): i64 {\n#ifdef P12_A\n    if (1 == 1) {\n#else\n    return 2;\n}\n"
          "fn vec_new(): i64 { return 9; }\n#endif\n#ifdef P12_A\n        return 1;\n    }\n#else\n"
          "fn al_post(): i64 {\n#endif\n    return 0;\n}\n")
    wrap = "#ifplat x86\nfn al_wrap(): i64 {\n#endplat\nfn vec_new(): i64 { return 5; }\n#ifplat x86\n    return 1;\n"
    for what, text, want in (("#else", tn, ["bd.cyr:4", "bd.cyr:12"]),
                             ("#elif", tn.replace("#else", "#elif P12_B"), ["bd.cyr:4", "bd.cyr:12"]),
                             ("#endplat", wrap + "}\n#endplat\n", ["bd.cyr:3", "bd.cyr:8"])):
        p = parse(text, "bd.cyr")
        if [w for w, _ in p.unread] != want:
            fails.append(f"parse: an {what} at another brace depth than its conditional's opening line ({p.unread})")
    # A `#` that spells an attribute word is code, and so is the rest of its line; any other is a comment (measured at
    # M0 part 3b: each fn below but at7, at10 and at12 is defined).
    d = _side(ATTRS)
    if (set(d) != {"Pt", "at1", "at2", "at3", "at4", "at5", "at6", "at8", "at9", "at11"}
            or parse(ATTRS, "t.cyr").unread):
        fails.append(f"parse: a definition after an attribute word ({sorted(d)}, {parse(ATTRS, 't.cyr').unread})")
    # Each one-word attribute word, and a bare `#deprecated`, starts code whether a blank or a CR ends it, and so do
    # `#deprecated` and `#assert` with a CR before their argument (LEXATTRBOUND takes byte 13; measured at M0 part 3b:
    # `#io`, `#alloc`, `#regalloc` and `#naked fn p12_vn` after an included `fn p12_vn` each warn `duplicate fn`, and so
    # do `#inline<CR>fn p12_vn`, `#deprecated<CR>("x") fn p12_vn` and `#assert<CR>1 == 1, "m"; fn p12_vn`).
    for w in ("regalloc", "must_use", "pure", "io", "alloc", "naked", "inline", "deprecated"):
        for sep in (" ", "\r"):
            got = sorted(_side(f"#{w}{sep}fn aw() {{ return 0; }}\n"))
            if got != ["aw"]:
                fails.append(f"parse: `#{w}` then {sep!r} before a fn, read as {got}")
    got = sorted(_side('#deprecated\r("x") fn aw1() { return 0; }\n#assert\r1 == 1, "m"; fn aw2() { return 0; }\n'))
    if got != ["aw1", "aw2"]:
        fails.append(f"parse: `#deprecated` or `#assert` then a CR before its argument, read as {got}")
    # A top-level #assert with no `;` ends before the next declaration keyword or attribute word, and a fn in a block
    # it runs over is read (measured at M0 part 3b: `#assert 1 == 1, "m"` then `const P12_K = 4;` defines P12_K,
    # `#pe_import(...)` after such an #assert registers its import, and `if (r == 0) { fn p12_vn() {..} }` after one
    # warns `duplicate fn` after an included `fn p12_vn`).
    p = parse('#assert 1 == 1, "m"\nconst K_AS = 9;\n#assert 2 == 2, "m"\n#pe_import("k.dll", "W");\n'
              'fn aw3() { return 0; }\n#assert 3 == 3, "m"\nif (r == 0) { fn aw4() { return 0; } }\n', "as.cyr")
    if sorted(x.name for x in p.defs) != ["K_AS", "aw3", "aw4"] or [w for w, _ in p.unread] != ["as.cyr:4"]:
        fails.append(f"parse: a definition after an #assert with no `;` ({[x.name for x in p.defs]}, {p.unread})")
    # `const fn` and `async fn` are fns (cyrius 6.7.24's _IS_FN_KW; measured at M0 part 3b: two `const fn`s define
    # both, `pub const fn p12_vn` after an included `fn p12_vn` warns `duplicate fn`, and `async fn p12_vn` there is
    # refused as a duplicate with CYRIUS_ASYNC=1); the declarations after them are read.
    t = ("const fn cf1(): i64 { return 1; }\nfn cf2() { return 2; }\nvar cf3 = 1;\npub const fn cf4() { return 4; }\n"
         "async fn cf5(): i64 { return 5; }\nconst cf6 = 6;\n")
    d = _side(t)
    if (sorted(d) != ["cf1", "cf2", "cf3", "cf4", "cf5", "cf6"] or parse(t, "t.cyr").unread
            or [d[x][0].text.split()[0] for x in ("cf1", "cf4", "cf5")] != ["const", "const", "async"]):
        fails.append(f"parse: `const fn` and `async fn` ({sorted((x, d[x][0].text[:12]) for x in d)}, "
                     f"{parse(t, 't.cyr').unread})")
    # PP_HASH keys a flag: `#ifdef P12_Aa` and `#ifndef P12_BB` are alternatives (measured at M0 part 3b: with no
    # #define the program below exits 2, and with `#define P12_BB 1` it exits 1, each with no diagnostic).
    if internal(_side("#ifdef P12_Aa\nfn hx() { return 1; }\n#endif\n#ifndef P12_BB\nfn hx() { return 2; }\n#endif\n")
                ) != ([], []):
        fails.append("parse: two arms that test one PP_HASH both defined and undefined are no alternatives")
    # PP_HASH is reduced mod 2^64, as cyrius's i64 `h * 31 + pc` wraps: this name's hash before reduction is
    # 59543768760179719685630346061, past 2^64.
    if pp_hash("SAKSHI_DISABLE_INFO") != 7158593794643084109:
        fails.append(f"parse: PP_HASH of SAKSHI_DISABLE_INFO is {pp_hash('SAKSHI_DISABLE_INFO')}, not "
                     "7158593794643084109")
    # The file-private marker, with its optional `;` or without it, defines nothing (cyrius 6.7.24's _TL_VIS steps
    # both), whatever follows it: a declaration, an attribute word, or the file's end (measured at M0 part 3b: an
    # included file holding `private;`, a `#must_use fn`, a `pub fn` and a last `private;` with no LF after it builds,
    # and its `pub fn` is called); `kernel;`, `shared;` and `object;` switch the build's output mode, and outside the
    # entry are unread forms; `pub` takes no `;` (measured: `pub;` is refused, `unexpected ';'`), which stays unread.
    t = ("private;\nfn pv1() { return 0; }\nprivate\nfn pv2() { return 0; }\n"
         "private;\n#must_use fn pv3() { return 0; }\nkernel;\nshared;\nobject;\npub;\nprivate;")
    p = parse(t, "pv.cyr")
    if sorted(x.name for x in p.defs) != ["pv1", "pv2", "pv3"] or p.unread != [
            ("pv.cyr:7", "kernel ;"), ("pv.cyr:8", "shared ;"), ("pv.cyr:9", "object ;"), ("pv.cyr:10", ";")]:
        fails.append(f"parse: `private;`, `private`, the mode directives and `pub;` ({[x.name for x in p.defs]}, "
                     f"{p.unread})")
    # An `include "file"` that starts a line counts in a fn body too (measured at M0 part 3b: ib).
    p = parse('fn f() {\ninclude "lib/inbody.cyr"\n    return 0;\n}\ninclude "lib/top.cyr"\n', "in.cyr")
    if p.includes != ["lib/inbody.cyr", "lib/top.cyr"]:
        fails.append(f"parse: the includes of a file, one in a fn body ({p.includes})")
    p = parse('mod m;\n#ref "k.toml"\n#pe_import("kernel32.dll", "WriteFile");\nfn main() { return 0; }\n',
              "src/main.cyr", entry=True)
    if [w for w, _ in p.unread] != ["src/main.cyr:1", "src/main.cyr:2", "src/main.cyr:3"]:
        fails.append(f"parse: a `mod`, a `#ref` or a `#pe_import` in the entry was read silently ({p.unread})")
    p = parse('fn ok() { return 0; }\nfoo(1);\nmod m;\n#derive(Serialize)\nstruct S { a; }\n#ref "k.toml"\n'
              '#pe_import("kernel32.dll", "WriteFile");\nfn inb() {\n#ref "k.toml"\n#ifplat x86_64\n#endplat\n}\n',
              "u.cyr")
    if [w for w, _ in p.unread] != ["u.cyr:2", "u.cyr:3", "u.cyr:4", "u.cyr:6", "u.cyr:7", "u.cyr:9", "u.cyr:10"]:
        fails.append(f"parse: unread forms {p.unread}, want a statement, a mod, a #derive, a #ref, a #pe_import, and a "
                     f"#ref and an unknown #ifplat in a body")
    if parse("var r = main();\nsys_exit_group(r);\n", "src/main.cyr", entry=True).unread:
        fails.append("parse: the entry's statements were reported")
    # A statement that ends with a block ends there, and a fn inside a top-level block is a global fn (measured at M0
    # part 3b: in the entry, `while (..) { .. }` then `var p12_q = 5;` declares a global a later fn reads, and beside an
    # included file's `var p12_q = 1;` a second p12_q, silently; `if (..) { .. }` then `fn p12_vn`, `fn p12_vn` inside
    # the blocks of `if (..) { if (..) { .. } else { .. } }`, and `{ fn p12_vn() {..} }`, each warn `duplicate fn` after
    # an included one); one in an arm never compiled is not read.
    p = parse("var r = main();\nwhile (r < 3) { r = r + 1; }\nvar eq = 5;\n{ fn ebb() { return 0; } }\n"
              "if (r == 0) { r = 1; }\nfn ef() { return 0; }\nif (r == 0) { if (r == 0) { fn eb(): i64 { return 4; } } "
              "else {\n    const fn ec() { return 1; } } }\nif (r == 0) { r = 2; }\n"
              "async fn ea() { return 0; }\n"
              "#ifdef P12_Q\n#else\n#else\nif (r == 0) { fn edead() { return 0; } }\n#endif\n"
              "sys_exit_group(r);\n", "src/main.cyr", entry=True)
    if sorted((x.kind, x.name, x.text.split()[0]) for x in p.defs) != [
            ("fn", "ea", "async"), ("fn", "eb", "fn"), ("fn", "ebb", "fn"), ("fn", "ec", "const"), ("fn", "ef", "fn"),
            ("var", "eq", "var"), ("var", "r", "var")] or p.unread:
        fails.append(f"parse: the entry's statements and the fns in their blocks ({[x.name for x in p.defs]}, "
                     f"{p.unread})")
    try:
        parse('var s = "open;\n', "bad.cyr")
        fails.append("parse: an unterminated string was not refused")
    except Problem:
        pass


def _selftest_check(fails, real):
    """Planted cases on small sources, then plants in copies of the real tree's texts. Returns the two counts."""
    base_b = {"alpha": "fn al_one() { return 1; }\n", "beta": "fn be_one() { return 1; }\n"}
    ours = "fn _bhv_x(): i64 { return 0; }\nfn shared_helper(): i64 { return 0; }\n"
    leaf = "fn vec_new(): i64 { return 0; }\n"
    main = "fn main(): i64 { return 0; }\nvar r = main();\nsys_exit_group(r);\n"
    two = ("fn twin(x) { return x; }\n", "fn twin(x) { return x + 1; }\n")
    two_if = ("#if P12_X\nfn _bhv_q() { return 0; }\n#else\nfn _bhv_dupe(): i64 { return 1; }\n#endif\n",
              "#if P12_Y\nfn _bhv_dupe(): i64 { return 2; }\n#endif\n")
    # (what, plants {bundle: text}, plants {bhava's file: text}, plants {leaf file: text}, allow-list, the problem
    # prefixes wanted: none means clean). A plant is appended to the file, or is the file when it is a new one.
    cases = [
        ("clean", {}, {}, {}, [], []),
        ("a bundle's fn conflicting with bhava's", {"alpha": "fn _bhv_x(): i64 { return 1; }\n"}, {}, {}, [],
         ["CONFLICT _bhv_x: bundle alpha"]),
        ("a bundle's fn identical to bhava's", {"alpha": "fn shared_helper(): i64 { return 0; }\n"}, {}, {}, [], []),
        ("a bundle's name in bhava's namespace, even identical", {"alpha": "fn _bhv_x(): i64 { return 0; }\n",
                                                                 "beta": "fn bhv_future() { return 0; }\n"
                                                                         "var BHV64_PLANT = 1;\n"}, {}, {}, [],
         ["CONFLICT _bhv_x: bundle alpha defines a name in bhava's", "CONFLICT bhv_future: bundle beta",
          "CONFLICT BHV64_PLANT: bundle beta"]),
        ("a bundle's struct in bhava's `Bhv` namespace", {"alpha": "struct BhvPlant { a; }\n"}, {}, {}, [],
         ["CONFLICT BhvPlant: bundle alpha defines a name in bhava's namespace"]),
        ("a stdlib leaf's fn in bhava's namespace", {}, {}, {"lib/vec.cyr": "fn bhv_leaf() { return 0; }\n"}, [],
         ["CONFLICT bhv_leaf: the stdlib leaves defines a name in bhava's namespace"]),
        ("a conflicting pair of bundles", {"alpha": two[0], "beta": two[1]}, {}, {}, [],
         ["CONFLICT twin: bundles alpha"]),
        ("the same pair, allow-listed", {"alpha": two[0], "beta": two[1]}, {}, {},
         [("twin", "alpha", "beta", "measured: two bodies", "a planted pair")], []),
        ("an allow-list entry with no reason", {"alpha": two[0], "beta": two[1]}, {}, {},
         [("twin", "alpha", "beta", "", "")], ["STALE allow-list entry twin"]),
        ("a stale allow-list entry", {}, {}, {}, [("gone", "alpha", "beta", "m", "r")],
         ["STALE allow-list entry gone"]),
        ("an identical fn in two bundles", {"alpha": "fn same(x) { return x; }\n", "beta": "fn same(x)  {return x;}\n"},
         {}, {}, [], []),
        ("an identical const, struct, enum and #define in two bundles",
         {"alpha": "const K_SAME = 5;\nstruct Sx { a; }\nenum Ex { EX_A = 1; }\n#define P12_SAME 1\n",
          "beta": "const K_SAME = 5;\nstruct Sx { a; }\nenum Ex { EX_A = 1; }\n#define P12_SAME 1\n"}, {}, {}, [], []),
        ("an identical global in two bundles: one storage", {"alpha": "var K_SHARED = 5;\n",
                                                             "beta": "var K_SHARED = 5;\n"}, {}, {}, [],
         ["CONFLICT K_SHARED: bundles alpha"]),
        ("the same global, allow-listed", {"alpha": "var K_SHARED = 5;\n", "beta": "var K_SHARED = 5;\n"}, {}, {},
         [("K_SHARED", "alpha", "beta", "measured: one storage", "a planted pair")], []),
        ("an identical global in a bundle and bhava", {"alpha": "var g_both = 0;\n"},
         {"src/x.cyr": "var g_both = 0;\n"}, {}, [], ["CONFLICT g_both: bundle alpha"]),
        ("an identical global in a bundle and a leaf", {"alpha": "var g_leaf = 0;\n"}, {},
         {"lib/vec.cyr": "var g_leaf = 0;\n"}, [], ["CONFLICT g_leaf: bundle alpha"]),
        ("an identical computed global in two bundles", {"alpha": "var G_SHARED = make_g();\n",
                                                         "beta": "var G_SHARED = make_g();\n"}, {}, {}, [],
         ["CONFLICT G_SHARED: bundles alpha"]),
        ("enum members of other values", {"alpha": "enum A { P12_M = 1; }\n", "beta": "enum B { P12_M = 2; }\n"}, {},
         {}, [], ["CONFLICT P12_M: bundles alpha"]),
        ("a const against an enum member", {"alpha": "enum A { P12_N = 1; P12_O = 2; }\n",
                                            "beta": "const P12_O = 2;\n"}, {}, {}, [], ["CONFLICT P12_O: bundles"]),
        ("a stdlib leaf redefined", {"alpha": "fn vec_new(): i64 { return 1; }\n"}, {}, {}, [],
         ["CONFLICT vec_new: bundle alpha"]),
        ("a stdlib leaf copied", {"alpha": "fn vec_new(): i64 { return 0; }\n"}, {}, {}, [], []),
        ("bhava redefining a stdlib leaf", {}, {"src/x.cyr": "fn vec_new(): i64 { return 2; }\n"}, {}, [],
         ["CONFLICT vec_new: bhava"]),
        ("an impl method's mangled name", {"alpha": "struct Foo { a; }\nimpl Foo { fn bar(self) { return 1; } }\n",
                                           "beta": "fn Foo_bar(p) { return 2; }\n"}, {}, {}, [],
         ["CONFLICT Foo_bar: bundles"]),
        ("a trait's inherited default method", {"alpha": "trait Tw { fn one(self): i64 { return 1; } }\n"
                                                         "struct Pq { a; }\nimpl Tw for Pq { }\n",
                                                "beta": "fn Pq_one(p): i64 { return 2; }\n"}, {}, {}, [],
         ["CONFLICT Pq_one: bundles"]),
        ("a struct with an 8-byte field's type changed", {"alpha": "struct Q2 { a; b; }\n",
                                                          "beta": "struct Q2 { a; b: f64; }\n"}, {}, {}, [],
         ["CONFLICT Q2: bundles"]),
        ("a union with a field's type changed", {"alpha": "union U2 { a; b; }\n", "beta": "union U2 { a; b: f64; }\n"},
         {}, {}, [], ["CONFLICT U2: bundles"]),
        ("an enum with a member more", {"alpha": "enum E2 { P12_E2A = 1; }\n",
                                        "beta": "enum E2 { P12_E2A = 1; P12_E2B = 2; }\n"}, {}, {}, [],
         ["CONFLICT E2: bundles"]),
        ("a #define switching bhava's #ifdef", {"alpha": "#define BHV_TRACING 1\n"},
         {"src/x.cyr": "#ifdef BHV_TRACING\nfn _bhv_t() { return 0; }\n#endif\n"}, {}, [],
         ["CONFLICT BHV_TRACING: #define"]),
        ("a bundle's #define switching a leaf's #ifdef", {"alpha": "#define CYRIUS_POISON 1\n"}, {},
         {"lib/vec.cyr": "#ifdef CYRIUS_POISON\nfn vec_poison() { return 0; }\n#endif\n"}, [],
         ["CONFLICT CYRIUS_POISON: #define at lib/alpha.cyr:2 switches a test in the stdlib leaves"]),
        ("a bundle's #define switching a leaf's #if", {"alpha": "#define P12_LEVEL 2\n"}, {},
         {"lib/vec.cyr": "#if P12_LEVEL >= 1\nfn vec_level() { return 0; }\n#endif\n"}, [],
         ["CONFLICT P12_LEVEL: #define at lib/alpha.cyr:2 switches a test in the stdlib leaves"]),
        ("a bundle's #define switching a leaf's #ifplat", {"alpha": "#define CYRIUS_ARCH_AARCH64 1\n"}, {},
         {"lib/vec.cyr": "#ifplat aarch64\nfn vec_pl() { return 7; }\n#else\nfn vec_pl() { return 0; }\n#endplat\n"},
         [], ["CONFLICT CYRIUS_ARCH_AARCH64: #define at lib/alpha.cyr:2 switches a test in the stdlib leaves"]),
        ("an #ifplat of a platform cyrius does not know, in a leaf", {}, {},
         {"lib/vec.cyr": "#ifplat x86_64\nfn vec_pq() { return 7; }\n#endplat\n"}, [], ["UNREAD lib/vec.cyr:2"]),
        ("a bundle's #define switching another bundle's #ifdef", {"alpha": "#define P12_BETA_FLAG 1\n",
                                                                  "beta": "#ifdef P12_BETA_FLAG\n"
                                                                          "fn be_f() { return 0; }\n#endif\n"}, {}, {},
         [], ["CONFLICT P12_BETA_FLAG: #define at lib/alpha.cyr:2 switches a test in beta"]),
        ("a statement in a bundle", {"alpha": "fn f() { return 0; }\nf();\n"}, {}, {}, [], ["UNREAD lib/alpha.cyr:3"]),
        ("a `#ref` in a bundle", {"alpha": '#ref "k.toml"\n'}, {}, {}, [], ["UNREAD lib/alpha.cyr:2"]),
        ("a `mod` in bhava's sources", {}, {"src/y.cyr": "mod m;\n"}, {}, [], ["UNREAD src/y.cyr:1"]),
        ("a `#derive` in a stdlib leaf", {}, {}, {"lib/vec.cyr": "#derive(Serialize)\nstruct Lz { a; }\n"}, [],
         ["UNREAD lib/vec.cyr:2"]),
        ("a name in a comment and a string", {"alpha": '# fn _bhv_x() { }\nvar s = "fn _bhv_x() { }";\n'}, {}, {}, [],
         []),
        ("a conflicting duplicate inside one bundle", {"alpha": "fn d() { return 1; }\nfn d() { return 2; }\n"}, {},
         {}, [], ["CONFLICT d: defined twice in bundle alpha"]),
        ("a conflicting duplicate across two of bhava's files", {}, {"src/y.cyr": "fn _bhv_x(): i64 { return 9; }\n"},
         {}, [], ["CONFLICT _bhv_x: defined twice in bhava's sources"]),
        ("one global in two of bhava's files", {}, {"src/x.cyr": "var _bhv_g = 0;\n", "src/y.cyr": "var _bhv_g = 0;\n"},
         {}, [], ["CONFLICT _bhv_g: defined twice in bhava's sources"]),
        ("#if blocks in two of bhava's files are no alternatives", {}, {"src/x.cyr": two_if[0], "src/y.cyr": two_if[1]},
         {}, [], ["CONFLICT _bhv_dupe: defined twice in bhava's sources"]),
        ("two #if blocks in one of bhava's files are no alternatives", {}, {"src/z.cyr": two_if[0] + two_if[1]}, {}, [],
         ["CONFLICT _bhv_dupe: defined twice in bhava's sources"]),
        ("#elif chains in two of bhava's files", {},
         {"src/x.cyr": "#ifdef P12_A\nfn _bhv_k() { return 0; }\n#elif P12_B\nfn _bhv_e() { return 1; }\n#endif\n",
          "src/y.cyr": "#ifdef P12_D\nfn _bhv_k2() { return 0; }\n#elif P12_E\nfn _bhv_k3() { return 0; }\n#else\n"
                       "fn _bhv_e() { return 2; }\n#endif\n"}, {}, [],
         ["CONFLICT _bhv_e: defined twice in bhava's sources"]),
        ("an #elif arm of an #ifdef and an #ifndef of its flag, in bhava's sources", {},
         {"src/z.cyr": "#ifdef P12_A\nfn _bhv_k() { return 0; }\n#elif P12_B\nfn _bhv_d() { return 1; }\n#endif\n"
                       "#ifndef P12_A\nfn _bhv_d() { return 2; }\n#endif\n"}, {}, [],
         ["CONFLICT _bhv_d: defined twice in bhava's sources"]),
        ("a bundle's #define switching a leaf's #ifdef inside a fn", {"alpha": "#define P12_SW 1\n"}, {},
         {"lib/vec.cyr": "fn vec_sw() {\n#ifdef P12_SW\n    return 1;\n#endif\n    return 0;\n}\n"}, [],
         ["CONFLICT P12_SW: #define at lib/alpha.cyr:2 switches a test in the stdlib leaves"]),
        ("a bundle's #define inside a fn switching a leaf's #ifdef",
         {"alpha": "fn al_def() {\n#define P12_SW2 1\n    return 0;\n}\n"}, {},
         {"lib/vec.cyr": "#ifdef P12_SW2\nfn vec_sw2() { return 1; }\n#endif\n"}, [],
         ["CONFLICT P12_SW2: #define at lib/alpha.cyr:3 switches a test in the stdlib leaves"]),
        ("a bundle's #define switching bhava's #ifdef inside a fn", {"alpha": "#define BHV_TRACING 1\n"},
         {"src/x.cyr": "fn _bhv_tr() {\n#ifdef BHV_TRACING\n    return 1;\n#endif\n    return 0;\n}\n"}, {}, [],
         ["CONFLICT BHV_TRACING: #define at lib/alpha.cyr:2 switches a test in bhava"]),
        ("a #define in an arm cyrius never compiles",
         {"alpha": "#ifdef P12_Q\n#else\n#else\n#define P12_DEAD 1\n#endif\n"}, {},
         {"lib/vec.cyr": "#ifdef P12_DEAD\nfn vec_dead() { return 0; }\n#endif\n"}, [], []),
        ("a bundle's `#inline fn` redefining a leaf's", {"alpha": "#inline fn vec_new(): i64 { return 9; }\n"}, {}, {},
         [], ["CONFLICT vec_new: bundle alpha"]),
        ("a bundle's `#pure fn` in bhava's namespace, after a fn on its line",
         {"alpha": "fn al_two() { return 2; } #pure fn bhv_future() { return 0; }\n"}, {}, {}, [],
         ["CONFLICT bhv_future: bundle alpha defines a name in bhava's namespace"]),
        ("a statement in one of bhava's files other than the entry", {}, {"src/x.cyr": "p12_stmt(1);\n"}, {}, [],
         ["UNREAD src/x.cyr:3"]),
        ("bhava's function-like #define named as a leaf's fn (conservative: cyrius refuses a function-like #define "
         "outside the main source, and expands a macro only where its name starts with A-Z)", {},
         {"src/x.cyr": "#define vec_new(a) (a)\n"}, {}, [], ["CONFLICT vec_new: bhava"]),
        ("a bundle's #define inside an #ifdef arm switching a leaf's #ifdef inside a fn",
         {"alpha": "#ifdef P12_ARM\n#define P12_SW3 1\n#endif\n"}, {},
         {"lib/vec.cyr": "fn vec_sw3() {\n#ifdef P12_SW3\n    return 1;\n#endif\n    return 0;\n}\n"}, [],
         ["CONFLICT P12_SW3: #define at lib/alpha.cyr:3 switches a test in the stdlib leaves"]),
        ("two bundles' #defines of one name with two values",
         {"alpha": "#define P12_LV 1\n", "beta": "#define P12_LV 2\n"}, {}, {}, [], ["CONFLICT P12_LV: bundles alpha"]),
        ("a bundle's #define of a name with the PP_HASH of one a leaf tests", {"alpha": "#define P12_BB 1\n"}, {},
         {"lib/vec.cyr": "fn vec_hc() {\n#ifdef P12_Aa\n    return 9;\n#endif\n    return 0;\n}\n"}, [],
         ["CONFLICT P12_BB: #define at lib/alpha.cyr:2 switches a test in the stdlib leaves (of P12_Aa"]),
        ("a bundle's `#naked`, `#regalloc`, `#alloc` and `#io` fns redefining leaves'",
         {"alpha": "#naked fn vec_new(): i64 { return 9; }\n#regalloc fn vec_r(): i64 { return 9; }\n"
                   "#alloc fn vec_a(): i64 { return 9; }\n#io fn vec_i(): i64 { return 9; }\n"}, {},
         {"lib/vec.cyr": "fn vec_r(): i64 { return 0; }\nfn vec_a(): i64 { return 0; }\n"
                         "fn vec_i(): i64 { return 0; }\n"}, [],
         ["CONFLICT vec_new: bundle alpha", "CONFLICT vec_r: bundle alpha", "CONFLICT vec_a: bundle alpha",
          "CONFLICT vec_i: bundle alpha"]),
        ("bhava's #assert with no `;`, then a const named as a leaf's fn",
         {}, {"src/x.cyr": '#assert 1 == 1, "m"\nconst vec_new = 9;\n'}, {}, [], ["CONFLICT vec_new: bhava"]),
        ("a bundle's `#inline<CR>fn` redefining a leaf's, after a fn on its line",
         {"alpha": "fn al_a() { return 0; } #inline\rfn vec_new(): i64 { return 9; }\n"}, {}, {}, [],
         ["CONFLICT vec_new: bundle alpha"]),
        ("a bundle's `#deprecated<CR>(\"x\") fn` redefining a leaf's",
         {"alpha": '#deprecated\r("x") fn vec_new(): i64 { return 9; }\n'}, {}, {}, [],
         ["CONFLICT vec_new: bundle alpha"]),
        ("a bundle's `const fn` redefining a leaf's", {"alpha": "const fn vec_new(): i64 { return 9; }\n"}, {}, {}, [],
         ["CONFLICT vec_new: bundle alpha"]),
        ("a bundle's `const fn`, then a fn redefining a leaf's",
         {"alpha": "const fn al_c(): i64 { return 9; }\nfn vec_new(): i64 { return 9; }\nvar al_v = 1;\n"}, {}, {},
         [], ["CONFLICT vec_new: bundle alpha"]),
        ("a bundle's `const fn` in bhava's namespace", {"alpha": "const fn bhv_cf(): i64 { return 9; }\n"}, {}, {}, [],
         ["CONFLICT bhv_cf: bundle alpha defines a name in bhava's namespace"]),
        ("two `const fn`s of one name in bhava's sources, two bodies",
         {}, {"src/x.cyr": "const fn _bhv_c(): i64 { return 1; }\nconst fn _bhv_c(): i64 { return 2; }\n"}, {}, [],
         ["CONFLICT _bhv_c: defined twice in bhava's sources"]),
        ("a bundle's `async fn` redefining a leaf's", {"alpha": "async fn vec_new(): i64 { return 9; }\n"}, {}, {}, [],
         ["CONFLICT vec_new: bundle alpha"]),
        ("a fn inside a top-level block of the entry, redefining a leaf's",
         {}, {"src/main.cyr": "if (r == 0) { fn vec_new(): i64 { return 4; } }\n"}, {}, [],
         ["CONFLICT vec_new: bhava"]),
        ("a fn after a top-level block of the entry, redefining a leaf's",
         {}, {"src/main.cyr": "if (r == 0) { r = 1; }\nfn vec_new(): i64 { return 4; }\n"}, {}, [],
         ["CONFLICT vec_new: bhava"]),
        ("a global after a top-level loop of the entry, a leaf's global",
         {}, {"src/main.cyr": "while (r < 3) { r = r + 1; }\nvar vec_g = 5;\n"},
         {"lib/vec.cyr": "var vec_g = 0;\n"}, [], ["CONFLICT vec_g: bhava"]),
    ]
    for what, bplant, oplant, lplant, allow, want in cases:
        bundles = {b: {"path": f"lib/{b}.cyr", "text": t + bplant.get(b, "")} for b, t in base_b.items()}
        ours_c = {"src/main.cyr": main, "src/x.cyr": ours}
        leaves_c = {"lib/vec.cyr": leaf}
        for dst, plants in ((ours_c, oplant), (leaves_c, lplant)):
            for f, t in plants.items():
                dst[f] = dst.get(f, "") + t
        probs, _ = check(bundles, ours_c, leaves_c, allow, "src/main.cyr")
        if want and not all(any(p.startswith(w) for p in probs) for w in want):
            fails.append(f"check: {what}: want {want}, got {probs}")
        if not want and probs:
            fails.append(f"check: {what}: want no problem, got {probs}")
    if real is None:
        return len(cases), 0
    # On the real tree's texts: each plant in a copy of a real bundle is caught (or, for a verbatim copy of a leaf's or
    # another bundle's fn, passes), and the copies without a plant are clean.
    bundles, ours_r, leaves_r, entry = real
    # Each tier's program (tier_sets): the f64 tier's must be clean too, and the plants go into the f32 tier's.
    for tier, tb in tier_sets(bundles):
        if check(tb, ours_r, leaves_r, ALLOWED, entry)[0]:
            fails.append(f"real tree: the {tier} tier's texts as vendored are not clean, so the plants prove nothing")
            return len(cases), 0
    bundles = tier_sets(bundles)[0][1]
    od = side_defs([parse(t, p) for p, t in ours_r.items()])
    ld = side_defs([parse(t, p) for p, t in leaves_r.items()])
    first, second = list(bundles)[:2]
    fd = side_defs([parse(bundles[first]["text"], bundles[first]["path"])])
    ours_fn = next(d for ds in od.values() for d in ds if d.kind == "fn")
    leaf_fn = ld["vec_new"][0]
    their_fn = next(d for ds in fd.values() for d in ds if d.kind == "fn")
    their_var = next(d for ds in fd.values() for d in ds if d.kind == "var")
    plants = [
        ("a real bhava fn, redefined in a real bundle", first, f"fn {ours_fn.name}() {{ return 12; }}\n", None,
         f"CONFLICT {ours_fn.name}: bundle {first} ("),
        ("a real bhava fn, copied into a real bundle", first, ours_fn.text + "\n", None,
         f"CONFLICT {ours_fn.name}: bundle {first} defines a name in bhava's namespace"),
        ("a real stdlib leaf's fn, redefined in a real bundle", second, "fn vec_new(): i64 { return 0; }\n", None,
         f"CONFLICT vec_new: bundle {second}"),
        ("a real stdlib leaf's fn, copied into a real bundle", second, leaf_fn.text + "\n", None, None),
        ("a real bundle's fn, copied into another", second, their_fn.text + "\n", None, None),
        ("a real bundle's fn, redefined in another", second, f"fn {their_fn.name}() {{ return 12; }}\n", None,
         f"CONFLICT {their_fn.name}: bundles {first}"),
        ("a real bundle's global, copied into another", second, their_var.text + "\n", None,
         f"CONFLICT {their_var.name}: bundles {first}"),
        ("one new fn in two real bundles, two bodies", first, two[0].replace("twin", "p12_selftest_twin"),
         (second, two[1].replace("twin", "p12_selftest_twin")), "CONFLICT p12_selftest_twin: bundles"),
    ]
    for what, b, plant, other, want in plants:
        bb = {k: dict(v) for k, v in bundles.items()}
        bb[b]["text"] = bb[b]["text"] + plant
        if other:
            bb[other[0]]["text"] = bb[other[0]]["text"] + other[1]
        probs, _ = check(bb, ours_r, leaves_r, ALLOWED, entry)
        if want and not any(p.startswith(want) for p in probs):
            fails.append(f"real tree: {what}: not caught ({probs[:3]})")
        if not want and probs:
            fails.append(f"real tree: {what}: want no problem, got {probs[:3]}")
    return len(cases), len(plants)


def _selftest_lock(fails, root, real):
    """Faults in copies of the real bundles' bytes and of the real lock's text. Returns the number of faults."""
    if real is None:
        return 0
    bundles = real[0]
    lock = (root / "cyrius.lock").read_text(encoding="utf-8")
    if lock_problems(root, bundles, lock)[0]:
        fails.append("lock: the real tree's bundles are not all locked, so the planted faults below prove nothing")
        return 0
    b = next(iter(bundles))
    v = bundles[b]
    faults = 0

    def caught(what, bad, lock_text, want, by=None):
        """Each prefix in want starts a problem; with by, a LEAF problem's closure list names that bundle."""
        try:
            got = lock_problems(root, bad, lock_text)[0]
        except (OSError, Problem) as e:
            fails.append(f"lock: {what}: {e!r}")
            return
        hit = [p for p in got if any(p.startswith(w) for w in want)]
        if not all(any(p.startswith(w) for p in got) for w in want):
            fails.append(f"lock: {what}: not caught (want {want}, got {got[:3]})")
        elif by and not any(by in p.split(" (in the include closure of ", 1)[-1].split("): ")[0].split(", ")
                            for p in hit):
            fails.append(f"lock: {what}: the LEAF line does not name {by} ({hit[:2]})")

    bad = {k: dict(x) for k, x in bundles.items()}
    bad[b]["bytes"] = v["bytes"] + b"\nfn p12_selftest_extra() { return 0; }\n"
    caught("a bundle edited after it was locked", bad, lock, [f"UNLOCKED {v['path']}: its sha256"])
    # Only the bytes change here, as a CRLF checkout's do (the text read stays the same).
    bad = {k: dict(x) for k, x in bundles.items()}
    bad[b]["bytes"] = v["bytes"].replace(b"\n", b"\r\n")
    caught("a bundle with CRLF line ends", bad, lock, [f"UNLOCKED {v['path']}: its sha256"])
    # The same bundle with CRLF line ends, its text and the lock's line both of the CRLF bytes, is locked.
    bad = {k: dict(x) for k, x in bundles.items()}
    bad[b]["bytes"] = v["bytes"].replace(b"\n", b"\r\n")
    bad[b]["text"] = bad[b]["bytes"].decode("utf-8")
    line = [ln for ln in lock.splitlines() if ln.endswith("  " + v["path"])]
    crlf = lock.replace(line[0], hashlib.sha256(bad[b]["bytes"]).hexdigest() + "  " + v["path"]) if line else lock
    got = lock_problems(root, bad, crlf)[0]
    if len(line) != 1 or got:
        fails.append(f"lock: a bundle with CRLF line ends, locked as such: {got[:2]}")
    bad = {k: dict(x) for k, x in bundles.items()}
    bad[b]["tag"] = "0.0.0"
    caught("a manifest tag other than the lock's and the header's", bad, lock,
           [f"UNLOCKED {v['dep']}: no cyrius.lock commit line at tag 0.0.0", f"UNLOCKED {v['path']}: its header's"])
    bad = {k: dict(x) for k, x in bundles.items()}
    bad[b]["includes"] = list(v["includes"]) + ["lib/p12_selftest_missing.cyr"]
    caught("a leaf missing from lib/", bad, lock, ["LEAF lib/p12_selftest_missing.cyr"])
    faults += 5
    # For every bundle: its sha line removed; a leaf it includes with its lock line changed; and the leaf it reaches
    # through the most includes (the first by name among them), with its lock line changed and removed. A leaf's LEAF
    # line must name the bundle, whichever bundle comes first in the manifest.
    for b, v in bundles.items():
        line = [ln for ln in lock.splitlines() if ln.endswith("  " + v["path"])]
        if len(line) != 1:
            fails.append(f"lock: {v['path']} has {len(line)} lock lines")
            continue
        caught(f"{b}'s sha line removed", bundles, lock.replace(line[0] + "\n", ""),
               [f"UNLOCKED {v['path']}: its sha256 is not cyrius.lock's (absent)"])
        faults += 1
        cl = closure(root, v["includes"])
        deep = sorted(f for f in cl if cl[f] > 1)
        far = max(deep, key=lambda f: cl[f]) if deep else None
        for what, leaf in (("a leaf it includes", v["includes"][0] if v["includes"] else None),
                           (f"the leaf it reaches through {cl.get(far)} includes", far)):
            if leaf is None:
                fails.append(f"lock: {b} has no {what}, so that fault proves nothing")
                continue
            lines = [ln for ln in lock.splitlines() if ln.endswith("  " + leaf)]
            if len(lines) != 1:
                fails.append(f"lock: {leaf} has {len(lines)} lock lines")
                continue
            plants = [("changed", lock.replace(lines[0], "0" * 64 + "  " + leaf))]
            if leaf in deep:
                plants.append(("removed", lock.replace(lines[0] + "\n", "")))
            for how, planted in plants:
                caught(f"{b}: {what}, its lock line {how} ({leaf})", bundles, planted, [f"LEAF {leaf} "],
                       by=v["path"])
                faults += 1
    return faults


def _selftest_edit(base, edits):
    """Writes each edited file (bytes as they are, text as UTF-8; None removes it)."""
    for f, t in edits.items():
        if t is None:
            (base / f).unlink()
        elif isinstance(t, bytes):
            (base / f).write_bytes(t)
        else:
            (base / f).write_text(t, encoding="utf-8")


def _selftest_tree(fails, root):
    """run_check end to end on a small tree under build/p12_names/selftest/ (removed first and last): its manifest,
    lock, bundles, three leaves (a bundle includes one, which includes the second, which includes the third, in a
    subdirectory of lib/), src/ and src/f64/. Returns the number of cases."""
    base = root / "build" / "p12_names" / "selftest"
    pin = f'cyrius = "{TOOLCHAIN}"\n'
    # Another pin: the next patch release, which a pin move most often is.
    stem, patch = TOOLCHAIN.rsplit(".", 1)
    other = f"{stem}.{int(patch) + 1}"
    files = {
        "cyrius.cyml": f'[package]\nname = "t"\n{pin}\n[build]\nentry = "src/main.cyr"\n\n[deps.alpha]\ntag = "1.0.0"\n'
                       'modules = ["dist/alpha.cyr"]\n\n[deps.beta]\ntag = "2.0.0"\nmodules = ["dist/beta.cyr"]\n\n'
                       '[features]\ndefault = []\nfa = ["alpha"]\nfb = ["beta"]\n',
        "lib/alpha.cyr": '# Version: 1.0.0\ninclude "lib/leaf.cyr"\nfn al_x() { return 1; }\n',
        "lib/beta.cyr": "# Version: 2.0.0\nfn be_x() { return 1; }\n",
        "lib/leaf.cyr": 'include "lib/deep.cyr"\nfn leaf_x() { return 0; }\n',
        "lib/deep.cyr": 'include "lib/sub/deeper.cyr"\nfn deep_x() { return 0; }\n',
        "lib/sub/deeper.cyr": "fn sub_x() { return 0; }\n",
        "src/main.cyr": "fn main() { return 0; }\nvar r = main();\nsys_exit_group(r);\n",
        "src/f64/x64.cyr": "fn _bhv64_x() { return 0; }\n",
    }
    # (what, file edits, lock the edits or not, the exit wanted, a line wanted in the output)
    cases = [
        ("a clean tree", {}, True, 0, "p12_names: ok: 2 bundles"),
        ("a bundle against src/f64/, locked", {"lib/beta.cyr": files["lib/beta.cyr"] + "fn _bhv64_x() { return 1; }\n"},
         True, 1, "p12_names: CONFLICT _bhv64_x: bundle beta ("),
        ("a bundle edited after the lock", {"lib/alpha.cyr": files["lib/alpha.cyr"] + "fn al_y() { return 2; }\n"},
         False, 1, "p12_names: UNLOCKED lib/alpha.cyr: its sha256"),
        ("a bundle given CRLF line ends after the lock",
         {"lib/beta.cyr": files["lib/beta.cyr"].replace("\n", "\r\n").encode()}, False, 1,
         "p12_names: UNLOCKED lib/beta.cyr: its sha256"),
        ("a leaf edited after the lock", {"lib/leaf.cyr": 'include "lib/deep.cyr"\nfn leaf_x() { return 1; }\n'}, False,
         1, "p12_names: LEAF lib/leaf.cyr (in the include closure of lib/alpha.cyr)"),
        ("a leaf reached only through another, edited after the lock",
         {"lib/deep.cyr": 'include "lib/sub/deeper.cyr"\nfn deep_x() { return 1; }\n'}, False, 1,
         "p12_names: LEAF lib/deep.cyr (in the include closure of lib/alpha.cyr)"),
        ("a leaf reached through three includes, in lib/sub/, edited after the lock",
         {"lib/sub/deeper.cyr": "fn sub_x() { return 1; }\n"}, False, 1,
         "p12_names: LEAF lib/sub/deeper.cyr (in the include closure of lib/alpha.cyr)"),
        ("a bundle redefining a leaf in lib/sub/, locked", {"lib/beta.cyr": files["lib/beta.cyr"] + "fn sub_x() { }\n"},
         True, 1, "p12_names: CONFLICT sub_x: bundle beta ("),
        ("a lone CR before an #else in src/", {"src/x.cyr": b"#ifdef BHV_TRACING\nfn _bhv_cr() { return 1; }\r#else\n"
                                                         b"fn _bhv_cr() { return 2; }\n#endif\n"}, True, 1,
         "p12_names: CONFLICT _bhv_cr: defined twice in bhava's sources"),
        ("a leaf included only from a fn body, with no lock line",
         {"lib/beta.cyr": files["lib/beta.cyr"] + 'fn be_inc() {\ninclude "lib/inbody.cyr"\n    return be_loc;\n}\n',
          "lib/inbody.cyr": "var be_loc = 1;\n"}, True, 1,
         "p12_names: LEAF lib/inbody.cyr (in the include closure of lib/beta.cyr): its sha256 is not cyrius.lock's"),
        ("a bundle missing", {"lib/beta.cyr": None}, True, 2, "p12_names: cannot read the inputs: no lib/beta.cyr"),
        ("the toolchain pin moved", {"cyrius.cyml": files["cyrius.cyml"].replace(
            pin, f'cyrius = "{other}"\n')}, True, 2,
         f"p12_names: cannot read the inputs: cyrius.cyml pins cyrius {other}, and p12_names.py reads "
         f"sources as cyrius {TOOLCHAIN} does: re-measure its rules (port-parity.md §14.6)"),
        ("no toolchain pin", {"cyrius.cyml": files["cyrius.cyml"].replace(pin, "")}, True, 2,
         "p12_names: cannot read the inputs: cyrius.cyml pins no cyrius,"),
    ]
    for what, edits, relock, want_rc, want_line in cases:
        shutil.rmtree(base, ignore_errors=True)
        for f, t in files.items():
            (base / f).parent.mkdir(parents=True, exist_ok=True)
            (base / f).write_text(t, encoding="utf-8")
        if relock:
            _selftest_edit(base, edits)
        lock = "commit\t" + "1" * 40 + "\talpha\tgit\t1.0.0\ncommit\t" + "2" * 40 + "\tbeta\tgit\t2.0.0\n"
        for f in ("lib/alpha.cyr", "lib/beta.cyr", "lib/leaf.cyr", "lib/deep.cyr", "lib/sub/deeper.cyr"):
            if (base / f).is_file():
                lock += f"{hashlib.sha256((base / f).read_bytes()).hexdigest()}  {f}\n"
        (base / "cyrius.lock").write_text(lock, encoding="utf-8")
        if not relock:
            _selftest_edit(base, edits)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = run_check(base)
        if rc != want_rc or not any(ln.startswith(want_line) for ln in out.getvalue().splitlines()):
            fails.append(f"tree: {what}: exit {rc} (want {want_rc}), no line starting {want_line!r}: "
                         f"{out.getvalue().splitlines()[-3:]}")
        if what == "the toolchain pin moved":
            # The self-test reading this tree as the real one fails too, and does not skip its plants quietly.
            moved = []
            with contextlib.redirect_stdout(io.StringIO()):
                got = _real_tree(base, moved)
            if got is not None or len(moved) != 1 or not moved[0].startswith("the real tree: cyrius.cyml pins cyrius "):
                fails.append(f"tree: {what}: the self-test's reading of the real tree gave {moved}")
    shutil.rmtree(base.parent, ignore_errors=True)
    return len(cases)


def _real_tree(root, fails):
    """The real tree's inputs for the plants, or None. A toolchain pin other than TOOLCHAIN fails the self-test: its
    measured texts are cyrius 6.7.24's, not the pinned release's."""
    try:
        return load(root)
    except PinMoved as e:
        fails.append(f"the real tree: {e}")
    except (Problem, OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as e:
        # Its bundles not vendored, a TOML error in cyrius.cyml, a source that is not UTF-8: --check exits 2 there.
        print(f"p12_names --self-test: the real tree cannot be read ({e}); the plants in its texts and the lock faults "
              "are skipped")
    return None


def self_test(root):
    fails = []
    real = _real_tree(root, fails)

    def part(name, fn, *args, none=0):
        """A part that raises (an input it refuses, a crash) fails the self-test with what it raised."""
        try:
            return fn(*args)
        except Exception as e:
            fails.append(f"{name}: raised {e!r}")
            return none

    part("parse", _selftest_parse, fails)
    # The two programs (M12): a sibling's f32 and f64 bundles are in one each, a one-tier sibling's in both.
    ts = tier_sets({"a": {"feature": "instinct"}, "b": {"feature": "psychology"}, "a-f64": {"feature": "instinct64"}})
    if [(t, sorted(b)) for t, b in ts] != [("f32", ["a", "b"]), ("f64", ["a-f64", "b"])]:
        fails.append(f"tier_sets: {[(t, sorted(b)) for t, b in ts]}")
    if [t for t, _ in tier_sets({"a": {"feature": "instinct"}})] != ["f32"]:
        fails.append("tier_sets: an f64 set with no f64 feature")
    nc, np = part("check", _selftest_check, fails, real, none=(0, 0))
    nl = part("lock", _selftest_lock, fails, root, real)
    nt = part("tree", _selftest_tree, fails, root)
    if not (nc and nt) or (real is not None and not (np and nl)):
        fails.append(f"a part ran no case ({nc} planted cases, {np} plants, {nl} lock faults, {nt} tree runs)")
    for f in fails:
        print(f"p12_names --self-test: FAILED: {f}")
    if fails:
        return 1
    print(f"p12_names --self-test: ok (the parser's forms, {nc} planted cases, {np} plants in the real tree's texts, "
          f"{nl} lock faults and {nt} runs on a small tree: each caught, or passed where it must be)")
    return 0


def main(argv):
    mode = "--check"
    root = pathlib.Path(__file__).resolve().parents[1]
    args = list(argv)
    if args and args[0] in ("--check", "--self-test"):
        mode = args.pop(0)
    if len(args) > 1 or (args and args[0].startswith("-")):
        print("usage: python3 -I -B scripts/p12_names.py [--check | --self-test] [ROOT]", file=sys.stderr)
        return 2
    if args:
        root = pathlib.Path(args[0]).resolve()
    if mode == "--self-test":
        return self_test(root)
    return run_check(root)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
