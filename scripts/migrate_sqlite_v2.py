#!/usr/bin/env python3
"""Export a bhava 2.x SQLite store for bhava 3's (ADR 013 Decision 10; M9).

    python3 -I -B scripts/migrate_sqlite_v2.py <store.db> <export>     # write the export of a 2.x `.db`
    python3 -I -B scripts/migrate_sqlite_v2.py --self-test [.]         # on a database made here, with 2.1.0's tables
    python3 -I -B scripts/migrate_sqlite_v2.py --write-fixture [.]     # rewrite tests/fixtures/export_v2.txt

bhava 2.x kept an agent in SQLite (`SqliteStore`, rust-old/src/storage.rs); bhava 3 keeps one in patra. This reads the
old file, never changing it, with Python's own sqlite3, and writes every document of its six tables to one text file,
which `bhv_patra_store_import` (src/patra_store.cyr) takes into a new store in one transaction.

The export, bytes throughout:
- a line `bhava-export 1`;
- for each document a line `<table> <bytes of the id> <bytes of the document>`, then the id and the document with
  nothing between them, then a newline. The tables come in 2.1.0's order, the ids in the order of their bytes, and an
  id's snapshots in the order of their `seq`, which the import numbers afresh;
- a line `end <documents>`, so that a file cut short is known.
`updated_at` and `created_at`, which 2.x wrote and never read, are left behind.

Every row is exported. bhava 3 takes no id over 255 bytes, none holding a NUL and none that is no UTF-8 (ADR 013), and
no document it can't read: the import counts those it leaves out, and this names the ids now, on stderr. A table the
file does not have is an empty one; a file with none of the six is refused. The exit status is 0, or 1 with a message
and no export written. It refuses to write over an existing file.
"""
import os
import pathlib
import sqlite3
import sys
import tempfile

# storage.rs:130, in order; the last keeps a row a snapshot.
TABLES = ("personality_profiles", "emotional_states", "mood_histories", "relationship_graphs", "spirits",
          "mood_snapshots")
ID_MAX = 255
FIXTURE = "tests/fixtures/export_v2.txt"


class Refusal(Exception):
    """What stops an export, for the user."""


def bytes_of(x):
    """A column's bytes: SQLite gives a TEXT as it is stored (text_factory), and any other type is no document."""
    if isinstance(x, bytes):
        return x
    raise Refusal(f"a row holds {type(x).__name__} where 2.x writes text")


def rows_of(db):
    """[(table, id, document)] of a database, in the export's order."""
    have = {r[0].decode("utf-8", "replace") for r in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    if not have & set(TABLES):
        raise Refusal("none of bhava 2.x's six tables is in it")
    out = []
    for t in TABLES:
        if t in have:
            key = "id, seq" if t == "mood_snapshots" else "id"
            out += [(t, bytes_of(i), bytes_of(d)) for i, d in db.execute(f"SELECT id, data FROM {t} ORDER BY {key}")]
    return out


def refused(ident):
    """Why bhava 3 takes no such id, or None."""
    if len(ident) > ID_MAX:
        return f"{len(ident)} bytes, more than {ID_MAX}"
    if b"\0" in ident:
        return "it holds a NUL"
    try:
        ident.decode("utf-8")
    except UnicodeDecodeError:
        return "it is no UTF-8"
    return None


def export_text(rows):
    return (b"bhava-export 1\n" + b"".join(b"%s %d %d\n%s%s\n" % (t.encode(), len(i), len(d), i, d) for t, i, d in rows)
            + b"end %d\n" % len(rows))


def read(path):
    """rows_of the `.db` at path, opened read-only."""
    if not os.path.isfile(path):
        raise Refusal(f"{path}: no such file")
    uri = pathlib.Path(path).resolve().as_uri() + "?mode=ro"
    db = sqlite3.connect(uri, uri=True)
    try:
        db.text_factory = bytes
        return rows_of(db)
    except sqlite3.Error as e:
        raise Refusal(f"{path}: {e}") from None
    finally:
        db.close()


def migrate(src, dst, err=sys.stderr):
    """Writes dst, the export of src. How many documents it holds."""
    rows = read(src)
    for t, i, _ in rows:
        why = refused(i)
        if why:
            print(f"migrate: {t}: an id bhava 3 will not take ({why}): {i[:40]!r}", file=err)
    try:
        with open(dst, "xb") as f:
            f.write(export_text(rows))
    except FileExistsError:
        raise Refusal(f"{dst}: there already; not written over") from None
    except OSError as e:
        raise Refusal(f"{dst}: {e.strerror}") from None
    return len(rows)


# ── the self-test ──

SCHEMA = "".join(f"CREATE TABLE IF NOT EXISTS {t} (id TEXT PRIMARY KEY, data TEXT NOT NULL, "
                 "updated_at TEXT NOT NULL DEFAULT (datetime('now')));" for t in TABLES[:5]) + (
    "CREATE TABLE IF NOT EXISTS mood_snapshots (id TEXT NOT NULL, seq INTEGER NOT NULL, data TEXT NOT NULL, "
    "created_at TEXT NOT NULL DEFAULT (datetime('now')), PRIMARY KEY (id, seq));")
KINDS = ("Formality Humor Verbosity Directness Warmth Empathy Patience Confidence Creativity RiskTolerance Curiosity "
         "Skepticism Autonomy Pedagogy Precision").split()
ZERO = '{"joy":0.0,"arousal":0.0,"dominance":0.0,"trust":0.0,"interest":0.0,"frustration":0.0}'


def profile(name, **lv):
    return (f'{{"name":"{name}","description":null,"traits":{{'
            + ",".join(f'"{k}":"{lv.get(k, "Balanced")}"' for k in KINDS) + "}}")


def snapshot(joy, at):
    return (f'{{"mood":{ZERO.replace("0.0", joy, 1)},"state":"Calm","deviation":{joy},'
            f'"timestamp":"2026-03-25T00:00:{at:02d}Z"}}')


# What the fixture's store holds, as 2.1.0 writes it: (table, id, document, seq), with what bhava 3 leaves out.
FIXTURE_ROWS = [
    ("personality_profiles", b"agent42", profile("Agent42", Warmth="Highest", Humor="Low").encode(), None),
    ("personality_profiles", "été".encode(), profile("Été").encode(), None),
    ("personality_profiles", b"", profile("nobody").encode(), None),
    ("personality_profiles", b"k" * 256, profile("too long").encode(), None),
    ("personality_profiles", b"bad", b"{not json", None),
    ("emotional_states", b"agent42", (f'{{"mood":{ZERO.replace("0.0", "0.5", 1)},"baseline":{ZERO},'
                                      '"decay_half_life_secs":300.0,"last_updated":"2026-03-25T00:00:00Z",'
                                      '"active_causes":[]}').encode(), None),
    ("mood_histories", b"agent42", f'{{"snapshots":[{snapshot("0.25", 1)}],"capacity":10}}'.encode(), None),
    ("relationship_graphs", b"world1", (b'{"relationships":[{"source":"alice","target":"bob","rel_type":"Neutral",'
                                        b'"affinity":0.5,"trust":0.2,"interaction_count":1,"decay_rate":0.05}]}'), None),
    ("spirits", b"agent42", (b'{"passions":[{"name":"coding","description":"Writing elegant code","intensity":0.9,'
                             b'"is_active":true}],"inspirations":[],"pains":[]}'), None),
    ("mood_snapshots", b"b", snapshot("0.5", 30).encode(), 0),
    ("mood_snapshots", b"a", snapshot("0.2", 12).encode(), 10),
    ("mood_snapshots", b"a", snapshot("0.1", 11).encode(), 9),
    ("mood_snapshots", b"a", b"garbage", 11),
    ("mood_snapshots", b"a", snapshot("0.3", 13).encode(), 12),
]


def fixture_db(path):
    db = sqlite3.connect(path)
    db.executescript(SCHEMA)
    for t, i, d, seq in FIXTURE_ROWS:
        cast = "(CAST(? AS TEXT), CAST(? AS TEXT))" if seq is None else "(CAST(? AS TEXT), CAST(? AS TEXT), ?)"
        db.execute(f"INSERT INTO {t} ({'id, data' if seq is None else 'id, data, seq'}) VALUES {cast}",
                   (i, d) if seq is None else (i, d, seq))
    db.commit()
    db.close()


def self_test(root):
    """[what failed], on a database of its own in a scratch directory."""
    bad = []

    def ok(x, what):
        if not x:
            bad.append(what)
    with tempfile.TemporaryDirectory() as tmp:
        db, out = os.path.join(tmp, "v2 store.db"), os.path.join(tmp, "export")
        fixture_db(db)
        before = pathlib.Path(db).read_bytes()
        log = open(os.path.join(tmp, "log"), "w+", encoding="utf-8")
        n = migrate(db, out, log)
        text = pathlib.Path(out).read_bytes()
        ok(n == len(FIXTURE_ROWS), "every row exported")
        ok(text.startswith(b"bhava-export 1\npersonality_profiles 0 "), "the header, then the empty id first")
        ok(text.endswith(b"\nend %d\n" % n), "the count last")
        ok(text.index(snapshot("0.1", 11).encode()) < text.index(snapshot("0.2", 12).encode())
           < text.index(b"garbage") < text.index(snapshot("0.3", 13).encode()), "an id's snapshots by seq, as numbers")
        ok(pathlib.Path(db).read_bytes() == before, "the database unchanged")
        log.seek(0)
        ok(log.read().count("an id bhava 3 will not take (256 bytes") == 1, "the long id named")
        log.close()
        ok(text == (root / FIXTURE).read_bytes(), f"{FIXTURE} is this export (--write-fixture rewrites it)")
        for src, dst, what in ((db, out, "an export written over"), (os.path.join(tmp, "none"), out + "2", "no file"),
                               (out, out + "3", "no database")):
            try:
                migrate(src, dst, open(os.devnull, "w", encoding="utf-8"))
                bad.append(f"accepted: {what}")
            except Refusal:
                ok(what == "an export written over" or not os.path.exists(dst), f"{what}: nothing written")
        other = os.path.join(tmp, "other.db")
        con = sqlite3.connect(other)
        con.execute("CREATE TABLE t (x)")
        con.commit()
        try:
            read(other)
            bad.append("accepted: another program's database")
        except Refusal:
            pass
        con.execute("CREATE TABLE spirits (id TEXT PRIMARY KEY, data TEXT)")
        con.commit()
        con.close()
        ok(read(other) == [], "five tables missing, one empty: no document")
        ok([refused(x) is None for x in (b"a" * 255, b"a" * 256, b"a\0", b"\xff", "é".encode())]
           == [True, False, False, False, True], "the ids bhava 3 takes")
    return bad


def main(argv):
    root = pathlib.Path(argv[1] if len(argv) > 1 else ".")
    if argv[:1] == ["--self-test"] and len(argv) <= 2:
        bad = self_test(root)
        for b in bad:
            print(f"  FAILED: {b}")
        print(f"migrate_sqlite_v2 --self-test: {'FAILED' if bad else 'ok'} ({len(FIXTURE_ROWS)} documents)")
        return 1 if bad else 0
    if argv[:1] == ["--write-fixture"] and len(argv) <= 2:
        with tempfile.TemporaryDirectory() as tmp:
            db = os.path.join(tmp, "v2.db")
            fixture_db(db)
            (root / FIXTURE).write_bytes(export_text(read(db)))
        print(f"migrate_sqlite_v2: wrote {FIXTURE}")
        return 0
    if len(argv) != 2 or argv[0].startswith("-"):
        print("usage: python3 -I -B scripts/migrate_sqlite_v2.py <store.db> <export> | --self-test [.] | "
              "--write-fixture [.]", file=sys.stderr)
        return 2
    try:
        n = migrate(argv[0], argv[1])
    except Refusal as e:
        print(f"migrate: {e}", file=sys.stderr)
        return 1
    print(f"migrate: {n} documents written to {argv[1]}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
