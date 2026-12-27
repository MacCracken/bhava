# 013 — Storage: trait BhvStore and BhvPatraStore on patra

## Status: Accepted

**Date:** 2026-12-07. It records D8, which the maintainer accepted with the port plan on 2026-12-05 ("Accept all"; see
[ADR 008](008-cyrius-port-rust-spec-accuracy-reference.md)). M9 implements it. One decision goes beyond D8's text:
decision 9, no busy timeout and no in-memory store, which the maintainer accepted on 2026-12-11. M9 landed the same day;
"As built" below settles what this ADR left to it.

## Context

**What 2.1.0 has.** Two modules, 367 library code lines, 17 unit tests and no benchmarks
([plan §4.1](../development/bhava-port-plan.md), M9):

- `rust-old/src/store.rs`: the `BhavaStore` trait, 14 methods; all but `list_profile_ids` take a caller-chosen string
  id. It is compiled with the four default features (`rust-old/src/lib.rs:180-187`) and is object-safe:
  `rust-old/tests/integration.rs:509-514` checks that `&dyn BhavaStore` compiles. [ADR 005](005-pluggable-storage.md)
  records why it is a trait.
- `rust-old/src/storage.rs`: `SqliteStore`, behind the `sqlite` feature (rusqlite 0.43 with SQLite bundled, plus
  serde_json; `Cargo.toml`). It holds one rusqlite `Connection` (`storage.rs:70-72`), keeps one JSON document per id
  in five tables and appends snapshots to a sixth:

| Table (`storage.rs:130-167`) | Columns | Written by | Read by |
|---|---|---|---|
| `personality_profiles` | `id TEXT PRIMARY KEY`, `data TEXT`, `updated_at` | `save_profile`; `delete_profile` | `load_profile`; `list_profile_ids` (`ORDER BY id`) |
| `emotional_states` | the same | `save_emotional_state` | `load_emotional_state` |
| `mood_histories` | the same | `save_mood_history` | `load_mood_history` |
| `relationship_graphs` | the same | `save_relationships` | `load_relationships` |
| `spirits` | the same | `save_spirit` | `load_spirit` |
| `mood_snapshots` | `id`, `seq INTEGER`, `data TEXT`, `created_at`; key `(id, seq)` | `append_snapshot` | `load_snapshots` |

How 2.1.0 behaves:

- A save is `INSERT OR REPLACE`. `updated_at` and `created_at` are written with `datetime('now')`, and no method reads
  them back.
- `load_*` returns `Option<T>`. A missing row, a database error and a row that fails to decode are all `None`
  (`load_json`, `storage.rs:107-128`). `list_profile_ids` and `load_snapshots` return an empty `Vec` on a database
  error and skip a row whose read fails (`storage.rs:225`, silently; `:335`, logged), and `load_snapshots` also skips
  a row that fails to decode (`test_corrupt_rows_return_none`).
- `append_snapshot` allocates `seq` as `COALESCE(MAX(seq), -1) + 1` inside one `INSERT … SELECT`, so the first
  snapshot of an id is 0. 2.1.0 made it one statement because a separate `SELECT MAX` and `INSERT` let two writers
  collide (CHANGELOG 2.1.0); `test_append_snapshot_concurrent_connections` runs 4 threads × 25 appends, each thread on
  its own connection, and expects `seq` 0 to 99.
- A connection waits up to 5 s on a locked file and then fails (`BUSY_TIMEOUT`, `storage.rs:23`;
  `test_busy_timeout_set`).
- `open_in_memory` (`storage.rs:94`) opens a database that lives only in memory. 16 of the 17 tests open their store
  through it (`test_store`, `:442`), `test_busy_timeout_set` among them; the concurrent-append test opens a temporary
  file.
- A `Connection` is `Send` and not `Sync` (rusqlite 0.43.0, the version `rust-old/Cargo.lock` records,
  `src/lib.rs:367-373` and `:1289-1291`), so the compiler keeps a `SqliteStore` on one thread at a time.
- Errors are logged with the operation, the table and an error category, never row data (`storage.rs:39-67`).
- A failure is `BhavaError::Storage` carrying rusqlite's or serde_json's message after `storage error: `.

2.1.0's roadmap put this under its breaking API changes: "`load_*` return `Option<T>` and conflate 'not found' with
DB/decode errors → `Result<Option<T>>`; add `delete_*`/`prune_snapshots`; `PRAGMA user_version` migrations; document
`SqliteStore: !Sync`" (`git show 2.1.0:docs/development/roadmap.md`, line 50).

**What Cyrius 6.7.18 gives.**

- **Traits and `dyn`.** `trait` declarations with checked impls arrived in cyrius 6.7.0, and checked `dyn` trait objects
  in 6.7.8 (2026-10-10): a `dyn Tr` is a 16-byte {data, vtable} value whose vtable the compiler builds and checks
  against the trait. A call through a `dyn` takes any number of arguments by position and returns one value or a `:
  Result` pair; a generic member, a variadic member or one without an untyped `self` cannot be called through it (cyrius
  `CHANGELOG.md` [6.7.0] and [6.7.8]; `docs/guides/cyrius-guide.md` §"Trait objects: `dyn` (6.7.8)"). Measured at 6.7.18
  by P10's compile facts (`scripts/probes/p10_store.compile`; port-parity.md §14.8), which pin those three refusals and
  a fourth, a member returning several values (`P10_GENERIC`, `P10_VARIADIC`, `P10_NOSELF`, `P10_MULTI`): a call through
  a `dyn` refuses named arguments (`P10_NAMED`) and, as every call does, a wrong argument count (`P10_COUNT`). At
  forming it refuses an impl whose `self` is an 8-byte struct taken by value (`P10_SELFVAL`; a 16-byte one forms,
  measured in scratch, not pinned), and an impl whose parameter type differs from the trait's (`P10_PARAMTYPE`: an
  untyped parameter, which is i64, where the trait says `*i64`). It also refuses `return h.o;` of a dyn field
  (`P10_RETFIELD`; I/2026-12-06-return-of-a-dyn-field-is-refused, open at 6.7.18 and accepted at 6.7.24), so a field is
  copied into a local first. A record of two dyns is 32 bytes (P10-01.04). A one-name bind of a `: Result` member is
  refused (`P10_ONEBIND`), as it is for a direct call (measured, not pinned): that is the general `Result` rule, not a
  dyn limit. Ported libraries already use both: pramana 2.0.1 (`src/rng.cyr:15`, `trait PmnRng`, called as `dyn PmnRng`
  by `src/monte_carlo.cyr:442`) and sandhi at tag 1.14.0 (`src/http/conn.cyr:1073`, `trait SandhiClientTransport`,
  called through a `dyn` from `:1142`; `src/server/mod.cyr:3112`, `trait SandhiServerTransport`, with a `dyn
  SandhiServerTransport` struct field at `:3124`).
- **No SQLite.** No `.cyr` file under `~/Repos` binds SQLite (plan D8; re-checked 2026-12-07).
- **patra 1.16.6** (*1.17.3 since 3.2.0; the table's last paragraph says what changed*), as 6.7.18 vendors it
  (`~/.cyrius/versions/6.7.18/lib/patra.cyr`, "Version: 1.16.6"; byte-identical to `dist/patra.cyr` at patra's tag
  `1.16.6`). Its facts that shape the store, all read in that file:

| patra 1.16.6 | Where | What it means for bhava |
|---|---|---|
| A `STR` column is a fixed 256-byte slot: 255 bytes and a NUL | `COL_STR_SZ`, line 60; `row_write_str`, 2128-2132 | an id fits a `STR` only up to 255 bytes |
| A `STR` value over 255 bytes is refused with `PATRA_ERR_ROWSZ` by SQL `INSERT`, by `UPDATE … SET` and by `patra_insert_row` (since patra 1.13.6) | `_exec_insert`, 6907-6916; `tbl_update`, 5280-5286; `_patra_insert_row_impl`, 9987 | a save with a long id fails in patra already |
| A `STR` literal over 255 bytes in a `WHERE` is not refused: an index probe hashes its 255-byte prefix, and `where_eval` compares the whole literal, so `=` matches nothing. On a `STR` column with an index, `patra_insert_row_or_ignore` probes with the prefix before the length check, so a long id can match a different stored id and be answered as a duplicate. patra indexes a table by itself only when its first column is `INT`, so bhava's tables have no index on `id` unless M9 adds one, and bhava does not call `patra_insert_row_or_ignore` (decision 5) | `_str_hash64`, 2180-2193; `_streq_pl`, 3569; the probe, 9871-9884, before the check at 9987; `tbl_create`'s auto-index, 4840-4841 and 4880-4884; patra's archived issue `2026-11-05-agnostic-over-length-query-literal-clamped.md` | a load or delete with a long id answers "not found", not an error. **Fixed in patra 1.17.0** (2026-12-07; its CHANGELOG, *Breaking*), which 6.7.18 does not vendor (ledger L9, first half) |
| A `TEXT` column holds any length, in a page chain | comment at 49-53 | JSON documents go in `TEXT` |
| A `WHERE` on a `TEXT` column never matches, and `TEXT` cannot be indexed: patra's documented contract since 1.10.2 | `where_eval`, 3736-3738; comment at 3673-3676 | an id cannot be `TEXT`. Unchanged at patra's tag 1.17.0 (`src/where.cyr:130`, `:204`; ledger L9, second half) |
| The SQL subset has no `PRIMARY KEY`, `UNIQUE`, `REPLACE`, `INSERT … SELECT`, `COALESCE`, `DEFAULT` or `datetime` | `_classify_ident`, 2683-2725; `INSERT` requires `VALUES`, 3137 | neither `INSERT OR REPLACE` nor 2.1.0's one-statement `seq` can be written, and patra cannot fill a timestamp column itself |
| `MAX` is an integer aggregate, and over no matching rows it answers 0, not NULL | 8856-8930 | "no snapshot yet" and "highest `seq` is 0" look alike |
| `patra_begin` takes an exclusive `flock` that `patra_commit` / `patra_rollback` release | 8087-8186; `_db_lock_ex`, 8006; the releases, 8161 and 8182 | statements inside one transaction are serialized against every other handle on the file |
| Inside its own transaction a handle skips the statement mutex; its write statements re-request a `flock` its own descriptor already holds, which returns at once, and its `SELECT`s request none. A second `patra_begin` on it joins the open transaction. patra documents that a transaction stays on one thread | `_stmt_lock`, 8254-8259; `_db_lock_ex`, 8009 and 8013; `_db_lock_sh`, 8064; `patra_begin`, 8089; comments at 6118-6123 and 8243-8245 | nothing excludes another thread using the same handle (decision 8) |
| Statements wait for a held lock: `patra_lock_ex` / `patra_lock_sh` are `flock` without `LOCK_NB`, and nothing retries or times out. Only `patra_open` tries a non-blocking lock, and when it is held skips recovery instead of failing | 265-267; `_pt_flock`, 173; `patra_open`, 6393; "there is no timeout", 8238 | there is no busy timeout |
| A write statement outside a transaction (`patra_exec`, `patra_exec_prepared` and its two `_returning` forms, `patra_insert_row`, `patra_insert_row_or_ignore`) takes the process-wide statement mutex and then waits for the `flock` holding it; `patra_prepare` takes the mutex for its parse. `SELECT`s (`patra_query`, `patra_query_prepared`) and `patra_begin` take no mutex and wait for the `flock` alone | `_stmt_lock`'s callers, 8305, 9276, 9413, 9443, 9462, 9763, 9785; `patra_query`, 8615-8617; `_patra_query_exec`, 8807-8814; `patra_query_prepared`, 9501-9512; the lock-order comment, 8227-8247 | bhava's loads, lists, saves and appends wait without the mutex (decisions 5 and 6). `delete_profile` and creating the tables when a store opens are writes outside a transaction unless M9 runs them in one (Left to M9). A write outside a transaction, anywhere in the process, holds up every `patra_prepare` outside a transaction while it waits, a bhava load's included |
| `patra_open(path)` opens or creates a file, and is the only way to open a database; there is no in-memory database | 6312 | `open_in_memory` has no counterpart |
| `patra_init()` must run once, before threads; `patra_open` refuses until it has | 6146-6172 | the caller initializes patra |

*At patra 1.17.3, the pin since 3.2.0 (2026-12-26), three of these have changed.* A literal over 255 bytes, and a `STR`
value holding a NUL, are refused (1.17.0 and 1.17.1). A rollback makes the handle forget each table's last page
(1.17.1), so the append that could be lost under "As built" no longer needs bhava's help. An open keeps nothing on the
global heap after its close (1.17.0). The rest of the table holds at 1.17.3: probe P10 passes on it, on the three
targets.

The plan's first text of D8, §1.2 row 6 and L9 said patra silently truncates `STR` columns. That was patra before
1.13.6 (its `CHANGELOG.md`, [1.13.6]). At the pin the gap is the query literal, not the write: hashed by its 255-byte
prefix but compared whole, so a `WHERE` finds nothing, and only `patra_insert_row_or_ignore`'s probe can match a
different stored id (the table above).

**The model.** libro 2.11.3 keeps an audit log in patra 1.16.6 (`libro/cyrius.cyml:128-130`; `src/patra_store.cyr`). It
binds every value (`patra_prepare` + `patra_bind_text`) and never splices one into SQL (its 2.8.1 and 2.8.11 fixes);
parses each statement on the calling thread, because a prepared statement cached on one thread crashes another
(`_patrastore_prepare_stmts`, line 181; 2.8.9); refuses a field over 255 bytes before patra sees it
(`_ps_field_too_long`, line 240); refuses to open before `patra_init()` (`_ps_patra_ready`, line 47); and tells an
unreadable store from an empty one (`patrastore_load_all_or_err`, line 358; 2.8.11). libro has no trait: its
`src/store.cyr:3` predates cyrius 6.7.0 ("Cyrius has no traits"), and its MemoryStore, FileStore and PatraStore only
share a naming pattern.

**The consumers.** None uses storage today, and none persists bhava state through `BhavaStore`. secureyeoman, whose
saved state is the main body of stored 2.x documents, enables `presets` and six of the seven bridge features, not
`sqlite` (`secureyeoman/crates/sy-core/Cargo.toml:56`), and stays on crates.io 2.x (D19). agnosai keeps a
`PersonalityProfile` inside its own agent definitions, read from JSON and YAML files
(`agnosai/rust-old/src/core/agent.rs:56–57`, `src/definitions/loader.rs:14–47`). agnosai's and dhvani's Rust trees
take the four default features (`agnosai/rust-old/Cargo.toml:99`, `dhvani/rust-old/Cargo.toml:52`).

## Decision

**`trait BhvStore`** in the core bundle (`src/store.cyr`, `[lib]`, D5), and **`BhvPatraStore`** on patra in
`[lib.store]` (`src/patra_store.cyr`), under the feature name `store`. Old `.db` files move over once, through
`scripts/migrate_sqlite_v2.py` and `bhv_patra_store_import`. ADR 009 records what changes from 2.1.0: row 21 (the
store), row 22 (the busy timeout) and row 23 (the in-memory database), the last two by decision 9.

1. **The trait has 2.1.0's 14 methods**, in order and with the same meaning, as `BhvStore` members.
   - Each member returns a `BHV_ERR_*` code (D7) and writes its result through out-pointers (plan §1.2 row 4).
     Cyrius has `Option` and `Result` sum types (`lib/tagged.cyr`, `lib/result.cyr`), but a variant carries
     one word, not a struct, so a load reports presence with a flag. No small struct travels as a `Result` payload,
     the shape of the defect ledger L14 records (its stand-in: records by pointer).
   - Every member takes an untyped `self` and is neither generic nor variadic, so all 14 can be called through a
     `dyn BhvStore`. That is 2.1.0's object-safety test in Cyrius terms, and a consumer can still bring its own
     backend (ADR 005).

| 2.1.0 method | 2.1.0 returns | The port's member returns |
|---|---|---|
| `save_profile`, `save_emotional_state`, `save_mood_history`, `save_relationships`, `save_spirit` | `Result<()>` | a code |
| `load_profile`, `load_emotional_state`, `load_mood_history`, `load_relationships`, `load_spirit` | `Option<T>` | a code, a presence flag and the value |
| `delete_profile` | `Result<bool>` | a code and an existed flag |
| `list_profile_ids` | `Vec<String>` | a code and the ids, in 2.1.0's `ORDER BY id` order |
| `append_snapshot` | `Result<()>` | a code |
| `load_snapshots(id, limit)` | `Vec<MoodSnapshot>` | a code and up to `limit` of the newest snapshots, oldest first |

2. **"Not found" is distinct from a storage or decode error**, which closes the first part of 2.1.0's roadmap item
   (not-found against error) in the shape it asked for, `Result<Option<T>>`; its other parts are left to M9 (a schema
   version) and to 3.3+ (`delete_*`, `prune_snapshots`; Neutral). A load answers "found", "not found" (success with
   the presence flag clear), a storage failure (`BHV_ERR_STORAGE`, the code of 2.1.0's `Storage` variant; its Display
   text keeps `storage error: ` byte for byte, D7) or a stored document that fails to read (`BHV_ERR_DESERIALIZE`,
   D7). `list_profile_ids` and
   `load_snapshots` return a code too, so a failed query is never an empty list (libro's 2.8.11 lesson).
3. **The schema keeps 2.1.0's six table names and keys**: one row per id in the five document tables, and one per
   (`id`, `seq`) in `mood_snapshots`. Ids are `STR` columns, documents `TEXT` and `seq` an `INT`. An id has to be
   `STR`, because a `WHERE` on `TEXT` never matches; a document has to be `TEXT`, because `STR` holds 255 bytes. The
   documents are the same 2.x JSON text (D6, ADR 011). Whether the tables also keep `updated_at` and `created_at` is
   left to M9 (below).
4. **Ids over 255 bytes are refused** by every member that takes an id, saves and loads alike. bhava checks the length
   before any patra call and writes nothing (libro's `_ps_field_too_long`). patra 1.16.6 already refuses such an id in
   a write, but in a query answers it as no match, not as an error. Checking in bhava gives the same answer whatever
   patra does: at 1.16.6, and after a pin move to 1.17.0, which refuses the long literal itself. The check is the ledger
   L9 stand-in, marked `UPSTREAM(L9)`. *(The pin moved to patra 1.17.3 at 3.2.0, 2026-12-26. The check stays, as bhava's
   own rule: it answers `BHV_ERR_INVALID_ID` before a statement is made, in every store, where patra answers with a
   storage error.)*
5. **Replace is DELETE + INSERT in one transaction.** A save runs `patra_begin`, deletes the id's row, inserts the new
   one and commits; on any failure it rolls back, and the old document stays. patra has no `PRIMARY KEY` or
   `REPLACE`, so this is how a save keeps exactly one row per id. The insert is a bound SQL `INSERT` (decision 7),
   never `patra_insert_row_or_ignore`, whose index probe a long id could mislead (the table above). P10-07
   (port-parity.md §14.8) measures its cost on disk at patra 1.16.6: 17 saves of one id, each of a 10,000-byte document
   (the 17th a different one), keep the file at the 36,864 bytes (9 pages) of the first save, and after a reopen the id
   holds the 17th save's document. An UPDATE in place, then INSERT when no row changed, ends at 49,152 bytes (12
   pages): 3 pages more, as many as the document's chain. In scratch (not pinned) that growth came at the second save
   and then held over 200.
6. **The snapshot `seq` is computed in code**, inside the append's transaction. The append reads the id's highest
   `seq`, telling "no snapshot yet" apart from a highest `seq` of 0 (which `MAX` alone cannot), and inserts the next
   one, starting at 0 as 2.1.0 does. The transaction's exclusive lock covers the read and the insert, so two writers
   on one file, each on its own handle (decision 8), still cannot take the same `seq`, the guarantee 2.1.0's
   one-statement fix gave.
7. **libro's practice, kept:** every value is bound, never spliced into SQL; each statement is parsed on the calling
   thread and none is cached across threads; `patra_init()` is the caller's, once on the main thread, and opening a
   store refuses when `patra_initialized()` is 0. Logging follows 2.1.0 and D12: the operation, the table and the
   error, never an id or row data.
8. **A `BhvPatraStore` handle belongs to one thread; each thread opens its own.** This is how 2.1.0's "document
   `SqliteStore: !Sync`" lands: Cyrius has no `Sync` to enforce it, so it is a documented rule. Inside a transaction
   patra skips its statement mutex, and the transaction's `flock` belongs to the handle's own descriptor, so nothing
   excludes a second thread on the same handle. A handle shared between threads would run one thread's load inside
   another's save, between its DELETE and its INSERT, and answer "not found" for an id that exists; a second save
   would join the first's transaction, and one commit or rollback would end both. Separate handles are separate open
   file descriptions, whose `flock`s exclude each other, which is what decision 6 relies on. Outside a transaction
   too, patra's connection-per-thread model rules out sharing a handle, even between readers: concurrent `SELECT`s
   on one handle race its header and file offset (`patra.cyr:8608-8614`), and a prepared statement's binds are not
   per-thread (:9498-9499).
9. **No busy timeout, and no in-memory store** *(a proposal until the maintainer accepted it, 2026-12-11)*. D8's text decides neither,
   and the first text of plan §4.4 said nothing observable is dropped except `BhavaError::Network` and the two
   deprecated functions. Both drops follow from what patra 1.16.6 lacks (the table above), and ADR 008 lets a feature
   leave 3.0's scope only for a reason written against the language review (plan §1.2). Plan §1.2 row 6 and §4.4 were
   corrected on 2026-12-07 to name the two gaps and this decision as a proposal, and it goes to the maintainer with
   them.
   - A statement on a locked file waits for the lock however long it is held, as patra's statements do; bhava adds no
     timeout of its own (see Alternatives). ADR 009 row 22.
   - `open_in_memory` is not carried: opening a `BhvPatraStore` takes a path, and a caller that wants a throwaway
     store, the ported tests included, opens a scratch file. ADR 009 row 23.
   - `test_busy_timeout_set` has no counterpart. The test ledger attributes it to ADR 009 row 22, under ADR 009's rule
     on items not carried, which still awaits the maintainer.
10. **The one-time migration.** `scripts/migrate_sqlite_v2.py` reads a 2.x `.db` with Python's standard-library
    `sqlite3` (no packages and no Rust, ADR 008) and exports its six tables; `bhv_patra_store_import` reads the export
    into a `BhvPatraStore`. An id over 255 bytes is reported, not imported. M11's `docs/guides/migration-3.0.md`
    documents it.
11. **The pin.** patra is `[deps.patra]` (plan §5 step 3), optional and selected by the `store` feature (D5), at git
    tag `1.16.6`, as libro's is. That tag's `dist/patra.cyr` is the copy 6.7.18 vendors; never 1.17.0 (ADR 008, the
    stdlib at the pin). *(The same rule gives tag `1.17.3` since 3.2.0, the copy 6.7.24 vendors.)*
12. **The names.** The profile is `[lib.store]` and the feature is `store`: not `sqlite`, because there is no SQLite,
    and not `patra`, because an explicit `[features]` entry named like its own optional dependency never activates it
    (I/2026-12-03-feature-naming-its-own-optional-dep-never-activates-it; only the dependency's implicit feature would),
    the shape D5 rules out for the bridges. *(Such an entry activates it since cyrius 6.7.20. The name stays.)*

**Left to M9**, because D8 does not decide them (*each settled at M9: "As built" below*):

- the export format of `migrate_sqlite_v2.py`;
- whether the tables keep `updated_at` and `created_at`, which 2.1.0 writes with SQLite's `datetime('now')` on every
  save and append and never reads (`storage.rs:136-162`; `:178`, `:294`), and so whether the export carries them.
  patra cannot fill them (no `DEFAULT`, no `datetime`), so a kept column is written by bhava: each save and append then
  reads the wall clock (`bhv_time_now()`, ADR 014 Time 5), writes it in a text format chosen then, and falls under
  ADR 014's rule for functions that read the clock (Time 6). Dropped, the tables hold `id`, `data` and `seq` only;
- the code an over-length id returns;
- how `load_snapshots` treats a negative or huge `limit`, under the rule M3 chooses for integer parameters (ADR 009's
  candidate row; `test_load_snapshots_huge_limit`, `storage.rs:642-650`, passes `usize::MAX`);
- whether `delete_profile`, creating the tables on open and the importer's writes run inside a transaction, so that
  no bhava write holds patra's statement mutex while it waits for the lock (the table above; Consequences);
- a store closed with a transaction open. P10-04 measures patra 1.16.6's close with a transaction open (port-parity.md
  §14.8). `patra_close` resolves it and unlinks its log (P10-04.02), rolls it back (a profile removed inside it is not
  found on the same handle before the close, and is found with its old document after a reopen: P10-04.01 and .08),
  and releases the handle's descriptor (P10-04.06; the descriptor is read from patra's handle layout and compared, and
  its reuse was measured under wine, not on real Windows). A second handle opens on a file whose first handle holds a
  transaction, since `patra_open`'s own lock does not wait (`LOCK_EX + LOCK_NB`, patra.cyr:6393), and its first
  statement then waits on the lock with no timeout (`flock`, patra.cyr:265). P10-04 stops when the close leaves the
  log. Without that stop, a run whose close cleared the handle before calling `patra_close`, so the first handle
  stayed open with its transaction, hung at the reopen's `CREATE TABLE` on all three targets (measured in scratch,
  built directly, not pinned: a marker after the reopen's `patra_open` printed and one after its first `CREATE TABLE`
  did not). This is decision 9's wait for a held lock (a blocking `flock` with no timeout), met inside one process;
- whether `bhv_patra_store_import` copies each document's text unchanged or decodes and re-encodes it, and what it
  does with a document the port cannot read (one 2.1.0 could not decode either, or a `usize` above `i64::MAX`);
- ids containing a NUL byte. Read from patra 1.16.6, a `STR` slot is NUL-terminated and `_streq_pl` (line 3569)
  compares `strlen`, so such an id would be stored and never found, and the id made of its bytes before the NUL would
  match it. P10 measures it at patra 1.16.6 (P10-03.32–.34, port-parity.md §14.8): the document saved under spirit
  id `"n"` NUL `"x"` is found by `"n"` and not by its own 3 bytes. M9 decides what bhava does with such an id;
- whether `list_profile_ids` and `load_snapshots` keep skipping a row they cannot read, and `load_snapshots` one that
  fails to decode (the second half of `test_corrupt_rows_return_none`), or report it;
- a schema version, which is what 2.1.0's `PRAGMA user_version` item asked for (patra has no `PRAGMA`);
- an index on `id`, if M9's measurements call for one. Measured in scratch on x86_64 ELF at patra 1.16.6
  (port-parity.md §14.8, not pinned), with `CREATE INDEX ON personality_profiles (id)` and a 33-byte document:
  decision 5's saves of one id grow the file by 2 pages at the 64th save and by a page every 32 saves after it. With
  `personality_profiles` and `spirits` in the file, it goes from 8 pages after the first save to 14 after the 200th
  (patra's page count 7 to 13). A `VACUUM personality_profiles` after the 200th returned 0 and gave no page back: it
  compacts the index's leaves in place (on P3's table it removed the 200 tombstones and freed no page, port-parity.md
  §14.9), and the growth resumed at the 263rd save; after 400 saves the file was 19 pages (77,824 bytes) against 20
  (81,920 bytes) without the VACUUM. Without an index (decision 3's tables as they stand) the file keeps the pages of
  the first save: P10-07 pins 17 saves, and scratch held it over 200;
- how the 17 tests map. If decision 9 is confirmed, 15 of the 16 that open through `open_in_memory` open a scratch
  file and the 16th, `test_busy_timeout_set`, is decision 9's; if not, they follow the maintainer's decision. The
  concurrent-connections test keeps its shape, one store per thread (decision 8), with `patra_init()` run on the main
  thread first and each statement parsed on the thread that runs it.

**Left to M12**, because neither D8 nor ADR 012 decides it: whether the f64 tier stores. As accepted, M12 gives every
module an f64 twin (plan §7), and neither `src/store.cyr` nor `src/patra_store.cyr` is one of ADR 012's shared files, so
`gen_f64.py` would transform both (`Bhv64Store`, `Bhv64PatraStore`, D4's names). But ADR 012 Decision 8 and M12's row
name no f64 store bundle beside `[lib.f64]`, the f64 bridge-only bundles and `[lib.dual]`. M12 also settles whether
one store file may hold both tiers' documents: the f64 tier writes f64 text and reads a number as the binary64 nearest
its text (ADR 012 Decision 2), and the f32 tier reads it as the nearest binary32 (ADR 011; ADR 009 row 31). If the
maintainer confirms ADR 012 Decision 3's proposal, twins come with their modules, so M9 decides whether `gen_f64.py`
transforms or excludes `store.cyr` and `patra_store.cyr`, and M12 settles only the bundle and whether the tiers share
a file.

**Measured later.** Probe **P10** ran at M0 part 3b (2026-12-08; port-parity.md §14.8): a trait of decision 1's
shape, called through a `dyn` on a memory store and on patra 1.16.6, on x86_64 ELF, aarch64 and x86_64 PE. Its
five-argument save and its `Result` count repeat the plan's planning probe. Probe **P3** (memory soak: owned arrays,
arenas, the store) ran at M0 part 3b too (2026-12-09; port-parity.md §14.9). M9's golden grid is round trips for every
stored type, refused ids, and a migration from a 2.x `.db` fixture (plan §7). Per-operation costs are first benchmarked
at M9 (P10's run times are no benchmark). 2.1.0 has no storage benchmarks, so there is no Rust column to compare
against.

## As built (M9, 2026-12-11)

`src/store_shared.cyr` and `src/store.cyr` are in `[lib]`; `src/patra_store_shared.cyr` and `src/patra_store.cyr` are
`[lib.store]`, `dist/bhava-store.cyr`, which a program includes after the core and patra (D5). What was left to M9:

| Left open | As built |
|---|---|
| the export's format | a line `bhava-export 1`; for each document a line `<table> <bytes of the id> <bytes of the document>`, then the id and the document with nothing between them and a newline; a line `end <documents>`. Lengths, not quoting, so every byte passes as it is, and a file cut short is known |
| `updated_at`, `created_at` | dropped. Nothing in 2.1.0 reads them, and without them no store member reads the clock (ADR 014, Time 6) |
| the code of a refused id | `BHV_ERR_INVALID_ID` (15, appended to the error codes), also for an id holding a NUL (`UPSTREAM(L32)`) or no UTF-8, which Rust's `&str` excludes. An empty id is one, as in 2.1.0 |
| `limit` | a `usize`'s word (ADR 009 row 39): 0 gives an empty list, and from 10⁹ up there is no `LIMIT` |
| transactions | every write runs in one: saves, appends, `delete_profile`, the tables' creation and the whole import, so none holds patra's statement mutex while it waits for the file. Opening a store that has its tables only reads |
| a store closed with a transaction open | can't be by bhava: each member ends its own. A closed store answers `BHV_ERR_STORAGE`, and a second close does nothing |
| the import | one transaction, all or nothing. Each document is read once to see that bhava can, then kept as its own text. `BhvImportReport` counts the documents taken, those under a refused id and those that can't be read. Snapshots go after any the id has, numbered afresh |
| rows that can't be read | a snapshot that fails to decode is left out, as in 2.1.0, and counted in `BhvStoreSnapshots.skipped`; a read that fails is an error's code |
| a schema version | no table for one: a store without one is version 1, and the first schema to differ adds it |
| an index on `id` | none (below) |
| the 17 tests | 16 ported onto scratch files in `tests/patra_store.tcyr`; `test_busy_timeout_set` is row 22's |
| the f64 twins | `gen_f64.py` transforms `store.cyr` and `patra_store.cyr` as it does every tier module; their bundle, and whether one file holds both tiers' documents, stay with M12 |
| a transaction undone | patra 1.16.6's handle remembers each table's last page and a rollback does not clear it, so an append after a refused import could answer success and be lost, or land in another table's page, when a second writer had brought the file to the same generation. bhava clears it, as patra 1.17.1 does (`UPSTREAM(L39)`). *Since 3.2.0 patra 1.17.3 does it* |
| L17's stand-in | `scripts/gates.sh` lints `src/patra_store.cyr` behind an `include` of `src/store.cyr`. `cyrius distlib --all` has the same limit one level up: it compiles each bundle alone, so it writes `dist/bhava-store.cyr` and then exits 1 on the core's and patra's names. `distlib --check` passes, and the gate builds and runs a consumer of the shipped bundles, `docs/examples/store.cyr`, on the three targets. *(Since 3.2.0, 2026-12-26: L17 is closed, so the gate lints the file like every other. `distlib --all` still compiles each bundle alone and exits 1.)* |

**No index.** Measured on x86_64 ELF, scratch, not pinned, in µs a call:

| | no index | an index on `id` |
|---|---:|---:|
| a load, among 2,000 ids | 1,321 | 51 |
| the ten newest snapshots of an id that has 500 of 5,000 | 4,153 | 1,787 |
| a save | 12,847 | 27,755 |

A save is nearly all waiting for the disk, and an index doubles it; it also makes the file grow without end where one id
is saved again and again, which is what keeping an agent's mood does (above). Without one, a load's and an append's cost
grow with the whole table: `tests/patra_store.bcyr` (the minimum of five runs) has a load at 64 µs among 10 profiles and
662 µs among 1,000, and an append at 12.2 ms with 100 snapshots stored and 19.2 ms with 10,000, whatever their id. Nothing
removes old snapshots before 3.3 (`prune_snapshots`), so a program that appends for months should keep that in view.

## Consequences

- **Positive**
  - Storage ports, as everything does (ADR 008): the trait with all 14 methods, a ready-made backend, and `dyn`.
  - "Not found" is finally distinct from a failure, at every load and list.
  - No C library and no foreign-function layer: patra is Cyrius source inside the pinned stdlib.
  - A long id gets the same answer at patra 1.16.6 and since the pin moved to 1.17.3.
  - The documents are 2.x JSON text in both stores (D6), so the migration need change the container only, not the
    documents (whether the importer copies their text unchanged is left to M9).
- **Negative**
  - A 2.x `.db` cannot be opened. It needs the one-time migration.
  - Ids over 255 bytes, which SQLite stored, are refused, so a 2.x `.db` holding one cannot be imported whole.
  - There is no busy timeout (decision 9): a statement that finds the file locked waits as long
    as the lock is held, instead of failing after 5 s. bhava's loads and lists are `SELECT`s, and its saves and
    appends start with `patra_begin`, so none of them holds patra's process-wide statement mutex while it waits, and
    since M9 neither do `delete_profile`, the table creation on open and the import. A write statement outside a
    transaction would: while it waits, every other call in the process that takes the mutex,
    on any patra file, waits behind it, among them another such write and any `patra_prepare` outside a transaction,
    which a bhava load runs to bind its id (decision 7; the table above; the lock-order comment,
    `patra.cyr:8227-8247`).
  - There is no in-memory store (decision 9); tests use scratch files.
  - The one-thread rule is a contract, not a check. Rust refuses to share a `SqliteStore` between threads at compile
    time; nothing stops a Cyrius caller from sharing a handle.
  - An append is two statements in a transaction instead of one statement. The ported concurrent-append test is what
    shows the `seq` guarantee holds.
  - The text after `storage error: ` describes a patra failure, not SQLite's message. No 2.1.0 test reads that text
    from a store.
  - bhava depends on patra's `STR` width and its `TEXT` contract, and carried the L9 stand-in until the pin moved
    (3.2.0).
  - The trait and its impl sit in two modules, and `cyrius lint` refuses, file by file, an `impl` of a trait declared
    in a sibling module (`cyrius/docs/development/issues/2026-12-06-lint-refuses-impl-of-a-sibling-module-trait.md`,
    open at 6.7.18): on `src/patra_store.cyr` it would print "does not parse or compile, so lint checks were NOT run"
    and exit 1. sharira's and jantu's per-file loops (`sharira/scripts/gates.sh:205`,
    `jantu/scripts/cleanliness.sh:17`) grep lint's output for warning lines and never read its exit status, so a gate
    copied from them would pass the file with lint silently skipped: on the issue's reproduction, cyrius 6.7.18's lint
    exits 1 and prints no warning line, and the loop counts no failure. This is the "grep-read lint" gap of plan §11.
    bhava's gate must fail on lint's exit status. This is ledger L17 (plan §10): the gate fails on lint's exit
    status, and the stand-in for the refusal, marked `UPSTREAM(L17)`, is chosen at M9. Measured at 6.7.18 in
    scratch, not pinned (P10, port-parity.md §14.8): the impl's file alone exits 1 and prints no warning line. The same
    file with an `include` of the trait's file lints clean, and so does a single file holding both, as the P10 probe
    does. `src/` never includes, so the refusal falls on `src/patra_store.cyr`. *(Closed: cyrius lints such an `impl`
    since 6.7.20, and the gate lints the file like every other one since 3.2.0. It still fails on lint's exit status.)*
- **Neutral**
  - secureyeoman is unaffected: it does not enable `sqlite`, and stays on 2.x (D19).
  - `delete_*` and `prune_snapshots`, from the same 2.1.0 item, wait for 3.3+ (the roadmap's "Folded into 3.0.0"
    storage item, plan §12). A Cyrius trait member may have a default body (cyrius 6.7.0), so adding them later need
    not break an implementor.
  - ADR 005's design, one trait and one JSON document per id, carries over. Its `SqliteStore` half is what this ADR
    replaces.
  - When the pin moves to patra 1.17.0, bhava's length check duplicates patra's own refusal; whether to keep it is
    decided then. *(The pin moved to 1.17.3 at 3.2.0, and the check stays: decision 4.)*
  - L9's second half, `TEXT` in `WHERE`, is a request for a feature, not a defect: bhava's schema never puts `TEXT`
    in a `WHERE`. Whether to file it is decided at M0 step 10.

## Alternatives considered

- **(b) The trait plus an in-memory store in 3.0, and patra storage in 3.x.** Smaller, but 3.0 would have no
  counterpart for the `sqlite` feature, against "everything ports" (ADR 008), and 2.1.0's 17 storage tests would wait
  for a later release. It stays the fallback if the maintainer prefers a smaller 3.0 (plan D8, §11).
- **(c) A JSON-lines `FileStore`**, libro's other backend. libro's is append-only (`libro/src/file_store.cyr:1-3`),
  and bhava's members replace, delete, list sorted ids and read the newest N snapshots. On an append-only file each
  of those needs a rewrite or a whole-file scan, with no transaction and no write-ahead log. patra has both.
- **A Cyrius SQLite binding.** None exists, and one would put a C library back under bhava, the library rusqlite's
  `bundled` feature carried.
- **Ids in `TEXT` columns, to lift the 255-byte limit.** A `WHERE` on `TEXT` never matches, so a lookup would read
  every row and compare ids in code. patra copies every `TEXT` payload in a result set into a heap buffer while the
  query runs (`_rs_materialize`, `patra.cyr:8647-8660`), so a load that selects the documents with the ids would copy
  every document in the table.
- **A busy timeout of bhava's own.** patra's statements call a blocking `flock` and take no timeout, so bhava would
  try the lock first (`LOCK_NB`, retried for 5 s), on one of two descriptors.
  - On a descriptor of its own, it must release the lock before patra's statement takes it, and another writer can
    take it in between, so the wait is still unbounded. Keeping it instead would block patra's own descriptor, since
    a `flock` belongs to the open file description.
  - On patra's descriptor, read through patra's private `_db_fd` (`patra.cyr:6530`), a save or an append has no
    window: `patra_begin`'s `flock` on the same description returns at once, and `patra_commit` /
    `patra_rollback` release it (8161, 8182). Not chosen: it relies on a private helper and on lock internals patra
    does not document. A lock bhava holds outside a transaction is one patra cannot see, so any patra call under it
    that takes the statement mutex (`patra_prepare` among them) recreates the deadlock patra's lock-order comment
    describes (8229-8236); and a load's shared lock still blocks when patra converts it to exclusive to replay a
    write-ahead log left behind (`_db_lock_sh`, 8073).
- **patra 1.17.0**, which refuses a long query literal itself. Rejected by the maintainer's rule: the stdlib only at
  the toolchain's pin (ADR 008). *(3.2.0 is on 1.17.3, which 6.7.24 vendors.)*
