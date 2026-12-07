# scripts/litlen.py — bhava's literal-length check for Cyrius sources (M0 part 2a). The parity harness's fix found two
# eprint calls whose length counted the literal's NUL, which made each log binary to grep; `cyrius lint` checks only
# syscall, sys_write and _aw_write. scripts/gates.sh (M0 part 3) runs it over src/, tests/ and scripts/probes/.
#
# Checks every call that passes a string literal followed directly by an integer literal length:
#   name(..., "literal", N)  or  name(..., "literal", N, ...)
# N must equal the literal's byte length as the Cyrius lexer stores it (cyrius-guide: the escape table; raw UTF-8
# bytes count once; `\` + LF keeps the LF, `\` + CR LF keeps both). A mismatch in a write-like call (print, eprint,
# file_write, sys_write, syscall) is an error: it writes the literal's NUL or drops a byte. Other calls (memcpy,
# memeq, ...) are listed too, since a prefix length there may be intended.
# usage: python3 -I -B litlen.py [--all] <file or dir>...   (exit 1 when any write-like call mismatches)
import os
import sys

WRITERS = {"print", "eprint", "file_write", "sys_write", "_aw_write", "syscall", "fmt_write"}
SIMPLE = {"n": 1, "r": 1, "t": 1, "0": 1, "\\": 1, '"': 1, "'": 1, "a": 1, "b": 1, "f": 1, "v": 1}


def utf8_len(cp):
    return len(chr(cp).encode("utf-8"))


def lex_string(src, i):
    """src[i] is the opening quote. Returns (byte length, index after the closing quote)."""
    n = 0
    i += 1
    while True:
        if i >= len(src):
            raise ValueError("unterminated string")
        c = src[i]
        if c == '"':
            return n, i + 1
        if c == "\\":
            e = src[i + 1]
            if e in SIMPLE:
                n += 1
                i += 2
            elif e == "x":
                int(src[i + 2:i + 4], 16)
                n += 1
                i += 4
            elif e == "u":
                if src[i + 2] == "{":
                    j = src.index("}", i + 3)
                    n += utf8_len(int(src[i + 3:j], 16))
                    i = j + 1
                else:
                    n += utf8_len(int(src[i + 2:i + 6], 16))
                    i += 6
            elif e == "\n":
                n += 1
                i += 2
            elif e == "\r" and src[i + 2] == "\n":
                n += 2
                i += 3
            else:
                raise ValueError("unknown escape \\%s" % e)
            continue
        n += len(c.encode("utf-8"))
        i += 1


def scan(path, show_all):
    src = open(path, encoding="utf-8").read()
    out = []
    i = 0
    line_at = [0]
    for k, c in enumerate(src):
        if c == "\n":
            line_at.append(k + 1)

    def line_of(pos):
        lo, hi = 0, len(line_at) - 1
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if line_at[mid] <= pos:
                lo = mid
            else:
                hi = mid - 1
        return lo + 1

    # The call stack: for each open '(' the name before it.
    stack = []
    while i < len(src):
        c = src[i]
        if c == "#":
            j = src.find("\n", i)
            i = len(src) if j < 0 else j
            continue
        if c == "'":
            # A character literal: 'x' or '\x'.
            if i + 2 < len(src) and src[i + 1] == "\\":
                j = src.find("'", i + 2)
            else:
                j = i + 2
            i = j + 1
            continue
        if c == "(":
            k = i - 1
            while k >= 0 and src[k] in " \t":
                k -= 1
            e = k + 1
            while k >= 0 and (src[k].isalnum() or src[k] == "_"):
                k -= 1
            stack.append(src[k + 1:e])
            i += 1
            continue
        if c == ")":
            if stack:
                stack.pop()
            i += 1
            continue
        if c == '"':
            start = i
            blen, i = lex_string(src, i)
            j = i
            while j < len(src) and src[j] in " \t\r\n":
                j += 1
            if j < len(src) and src[j] == ",":
                j += 1
                while j < len(src) and src[j] in " \t\r\n":
                    j += 1
                k = j
                while k < len(src) and src[k].isdigit():
                    k += 1
                if k > j:
                    m = k
                    while m < len(src) and src[m] in " \t\r\n":
                        m += 1
                    if m < len(src) and src[m] in ",)" and not src[k].isalnum() and src[k] not in "_x.":
                        n = int(src[j:k])
                        fn = stack[-1] if stack else "?"
                        if n != blen or show_all:
                            lit = src[start:i]
                            out.append((line_of(start), fn, lit, n, blen))
            continue
        i += 1
    return out


def main():
    args = sys.argv[1:]
    show_all = False
    if args and args[0] == "--all":
        show_all = True
        args = args[1:]
    files = []
    for a in args:
        if os.path.isdir(a):
            for root, _, names in os.walk(a):
                for nm in sorted(names):
                    if nm.endswith((".cyr", ".tcyr", ".bcyr", ".fcyr")):
                        files.append(os.path.join(root, nm))
        else:
            files.append(a)
    bad_writes = 0
    checked = 0
    for p in sorted(files):
        for ln, fn, lit, n, blen in scan(p, True):
            checked += 1
            if n == blen and not show_all:
                continue
            kind = "ok" if n == blen else ("ERROR" if fn in WRITERS else "differs")
            if kind == "ERROR":
                bad_writes += 1
            print("%s:%d %s %s(%s, %d): literal is %d bytes" % (p, ln, kind, fn, lit, n, blen))
    print("litlen: %d literal+length calls in %d files, %d write-like mismatches" % (checked, len(files), bad_writes))
    sys.exit(1 if bad_writes else 0)


main()
