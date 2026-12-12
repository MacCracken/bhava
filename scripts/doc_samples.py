#!/usr/bin/env python3
"""Write the Cyrius samples of bhava's guides as programs, which the gate builds and runs (M11 part 2).

    python3 -I -B scripts/doc_samples.py --write DIR [ROOT]    # write DIR/<name>.cyr for each document below
    python3 -I -B scripts/doc_samples.py --self-test           # the extraction, on texts made here

A document's samples are its ```cyrius blocks, in order:
- README.md's one block is a whole program, written as it stands;
- docs/guides/usage.md's and docs/guides/migration-3.0.md's blocks are fragments of one program: each is dedented and
  placed, in order, in one `main` after the document's preamble below (the values its prose takes as given), so a
  later block may use what an earlier one declared.

The programs include the core bundle and the store bundle, so they build with `--features store`. A program that
builds warning-free and exits 0 shows the samples are current: the names exist, the types agree, and each sample's own
checks pass (the usage guide's store round trip and JSON read). The gate runs each in a scratch directory, where the
migration guide's import reads tests/fixtures/export_v2.txt as `agent.export`. Exit status: 0, or 1 with a message.
"""
import pathlib
import re
import sys
import textwrap

BLOCK = re.compile(r"^( *)```cyrius\n(.*?)^\1```", re.S | re.M)
INCLUDES = 'include "dist/bhava.cyr"\ninclude "dist/bhava-store.cyr"\n'
# name: (document, whole program or fragments, the preamble inside main)
DOCS = {
    "readme": ("README.md", "whole", ""),
    "usage": ("docs/guides/usage.md", "fragments", ""),
    "migration": ("docs/guides/migration-3.0.md", "fragments", """patra_init();
var profile: BhvPersonalityProfile;
bhv_personality_profile_new(&profile, "Agent", 5);
var m: BhvMoodVector;
bhv_mood_vector_neutral(&m);
"""),
}


class Refusal(Exception):
    """What stops the write, for the user."""


def blocks(text):
    """The text of each ```cyrius block, in order, its fence's indent taken off (a block in a list item is one too)."""
    return [textwrap.dedent(m.group(2)) for m in BLOCK.finditer(text)]


def program(text, kind, preamble):
    """The program a document's blocks make."""
    found = blocks(text)
    if not found:
        raise Refusal("no ```cyrius block")
    if kind == "whole":
        if len(found) != 1:
            raise Refusal(f"{len(found)} ```cyrius blocks, want 1")
        return found[0]
    parts = [textwrap.dedent(preamble)] if preamble else []
    for i, b in enumerate(found):
        parts.append(f"# sample {i + 1}\n" + textwrap.dedent(b))
    body = "".join(parts)
    inner = "".join(("    " + line if line.strip() else "") + "\n" for line in body.splitlines())
    return (INCLUDES + "\n# The samples, in their document's order.\nfn main(): i64 {\n    alloc_init();\n" + inner
            + "    return 0;\n}\n\nvar rc = main();\nsys_exit_group(rc);\n")


def write(out, root):
    out.mkdir(parents=True, exist_ok=True)
    for name, (doc, kind, pre) in DOCS.items():
        try:
            text = (root / doc).read_text(encoding="utf-8")
            (out / f"{name}.cyr").write_text(program(text, kind, pre), encoding="utf-8")
        except (OSError, Refusal) as e:
            raise Refusal(f"{doc}: {e}") from e
    print(f"doc_samples: wrote {len(DOCS)} programs to {out}")


def self_test():
    doc = "a\n```cyrius\nvar x = 1;\n```\ntext\n  ```cyrius\n  var y = x;\n  ```\n```sh\nls\n```\n"
    got = blocks(doc)
    assert got == ["var x = 1;\n", "var y = x;\n"], got
    item = "- item\n\n  ```cyrius\n  var y = 2;\n  ```\n"
    assert blocks(item) == ["var y = 2;\n"], blocks(item)
    p = program("```cyrius\nvar a = 1;\n```\n```cyrius\n    var b = a;\n```\n", "fragments", "var z = 0;\n")
    assert "    var z = 0;\n    # sample 1\n    var a = 1;\n    # sample 2\n    var b = a;\n" in p, p
    assert p.startswith(INCLUDES) and p.endswith("sys_exit_group(rc);\n"), p
    for bad, kind in (("no block\n", "whole"), ("```cyrius\na\n```\n```cyrius\nb\n```\n", "whole")):
        try:
            program(bad, kind, "")
        except Refusal:
            continue
        raise AssertionError(bad)
    print("doc_samples --self-test: ok")


def main(argv):
    if argv[:1] == ["--self-test"]:
        self_test()
        return 0
    if argv[:1] != ["--write"] or len(argv) not in (2, 3):
        print(__doc__.strip().splitlines()[2], file=sys.stderr)
        return 1
    root = pathlib.Path(argv[2] if len(argv) == 3 else ".")
    try:
        write(pathlib.Path(argv[1]), root)
    except Refusal as e:
        print(f"doc_samples: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
