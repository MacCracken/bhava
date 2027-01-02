# Migrating from bhava 2.x to 3.0

bhava 3.0.0 is the Cyrius port of the Rust crate 2.1.0. It computes what 2.1.0 computes, from the same formulas in
the same order, and reads and writes the same JSON. What changes is the language, so the way you call it changes:
the names, how values come back, how memory is owned, how optional parts are chosen, and how an agent is stored.

This guide is for a program moving to the Cyrius library. **A Rust program can stay on 2.x**: 2.1.0 is the final Rust
release, on crates.io as `bhava = "2"`, and keeps working (plan D19; secureyeoman stays there until its own port).

3.0.0 is the f32 tier: 2.1.0's types, f32 where 2.1.0 has f32. 3.1.0 adds the f64 tier beside it (below).

Each section names the decision behind it: `D<n>` is a row of the [port plan](../development/bhava-port-plan.md)'s
§3, and "row n" is a row of [ADR 009](../adr/009-port-api-divergences.md), the register of every place where the
Cyrius form differs from the Rust one.

## Depending on bhava

In your `cyrius.cyml`:

```toml
[deps.bhava]
git = "https://github.com/MacCracken/bhava.git"
tag = "3.2.3"
modules = ["dist/bhava.cyr"]
```

`cyrius deps` vendors the bundle and the stdlib leaves it needs (`dist/bhava.deps`). The core bundle has no
dependency outside the stdlib that Cyrius 6.7.24 pins.

## Cargo features become bundles (D5, row 9)

Cyrius has no source-level features. The core bundle, `dist/bhava.cyr`, is 2.1.0 with `traits`, `mood`, `archetype`,
`sentiment`, `presets` and `ai` all on; dead-code elimination drops what you never call. Every other feature is a
bundle of its own, added after the core and after its sibling's bundle:

| 2.1.0 feature | 3.0 bundle | Sibling it needs |
|---|---|---|
| `traits`, `mood`, `archetype`, `sentiment`, `presets`, `ai` | `dist/bhava.cyr` (the core) | — |
| `sqlite` | `dist/bhava-store.cyr` | patra 1.17.3 |
| `instinct` | `dist/bhava-instinct.cyr` | jantu 2.2.0 |
| `psychology` | `dist/bhava-psychology.cyr` | bodh 2.1.0 |
| `sociology` | `dist/bhava-sociology.cyr` | sangha 2.0.3 |
| `physiology` | `dist/bhava-physiology.cyr` | sharira 2.2.0 |
| `microbiology` | `dist/bhava-microbiology.cyr` | jivanu 2.1.0 |
| `atomic_time` | `dist/bhava-atomic_time.cyr` | tanmatra 2.2.0 |
| `neuroscience` | `dist/bhava-neuroscience.cyr` | mastishk 2.1.0 |
| `full` | `dist/bhava-full.cyr` (everything, in order) | all of the above |
| `tracing` | `-D BHV_TRACING` at build time | — |

For example, the psychology bridge:

```toml
[deps.bodh]
git = "https://github.com/MacCracken/bodh.git"
tag = "2.0.2"
modules = ["dist/bodh.cyr"]

[deps.bhava]
git = "https://github.com/MacCracken/bhava.git"
tag = "3.0.0"
modules = ["dist/bhava.cyr", "dist/bhava-psychology.cyr"]
```

The siblings are the Cyrius releases of the crates 2.1.0 used, so a bridge passes their 2.x types: sangha's
`SngAdjacency` in place of nested slices (row 25), bodh's flat item matrix (row 26), tanmatra's `TmTimeContext`
(row 27), mastishk's f64 brain state (row 24).

`tracing` is compiled out unless you build with `-D BHV_TRACING`. When it is on, `BHAVA_LOG` sets the level, and the
events carry 2.1.0's span names (D12, row 10).

## Names (D4)

Cyrius has one global namespace, so every name carries bhava's prefix:

| 2.1.0 | 3.0 |
|---|---|
| `PersonalityProfile`, `EmotionalState` | `BhvPersonalityProfile`, `BhvEmotionalState` |
| `profile.set_trait(k, l)` | `bhv_personality_profile_set_trait(&profile, k, l)` |
| `EmotionalState::new()` | `bhv_emotional_state_new(&state)` |
| `MoodVector::default()` | `bhv_mood_vector_default(&m)` |
| `sentiment::analyze(text)` | `bhv_analyze(&out, text, len)` |
| `Emotion::Joy`, `TraitLevel::High` | `BHV_EMOTION_JOY`, `BHV_TRAIT_LEVEL_HIGH` |
| `BhavaError::UnknownTrait` | `BHV_ERR_UNKNOWN_TRAIT` |
| a module path (`bhava::mood::…`) | none: the bundle defines everything at once |

A method `T::m` is `bhv_<t>_<m>`, with the type's name in snake case, and takes the value by pointer first. A free
function keeps its name after `bhv_`. Enum members are append-only integers that are never renumbered: the Cyrius form
of `#[non_exhaustive]`, now on every enum, `TraitLevel`, `CosmicArchetype`, `IdentityLayer` and `ValidationError`
included (row 7). A `match` on one keeps an `_ =>` arm.

Names starting `_bhv_` are bhava's own helpers. A few appear in the examples because Cyrius has no other way to reach
them; the next section says which.

## Calling conventions (rows 1–4)

**Values are written into memory you own.** A constructor fills a struct you declared, and every call takes the
value's address:

```cyrius
var state: BhvEmotionalState;
bhv_emotional_state_new(&state);
bhv_emotional_state_stimulate(&state, BHV_EMOTION_JOY, 0.8);
```

**An f32 comes back as its bits in an `i64`** (row 1). Cyrius refuses an `f32` return type, so a function that
returns an f32 is marked `# f32` on its signature line, and you bind its result to a typed local before using it:

```cyrius
var x: f32 = bhv_mood_vector_intensity(&m);    # right
var y = bhv_mood_vector_intensity(&m);         # wrong: y is an integer holding the bits
```

Two more f32 rules follow from Cyrius' typing. Bind such a result before you compare or compute with it
(`bhv_f(&m) < limit` compares bit patterns). In f32 arithmetic, write a literal as `f32_from(0.5)`: `x * 0.5` reads the
low 32 bits of the f64 literal, which are 0. A bare decimal is fine where it initializes or is passed for a typed f32,
as in the `stimulate` call above.

**A nested struct field is reached through a helper.** Cyrius refuses `&p.f`, so the address of a struct held inside
another comes from a generated helper, `_bhv_<type>_<field>_at(p)`: the mood inside an emotional state is
`_bhv_emotional_state_mood_at(&state)`. These helpers are generated by `scripts/oracle/layout.py`; their public
spelling is [ADR 015](../adr/015-generated-field-address-helpers.md)'s open question, so they may gain public names in
a 3.0.x release.

**Text goes in as a pointer and a length,** and comes out through a string builder over your buffer:

```cyrius
var hdr: i64[3];
var buf: u8[4096];
var sb = bhv_sb_on(&hdr, &buf, 4096);
bhv_personality_profile_compose_prompt(sb, &profile);
print(load64(sb), bhv_sb_len(sb));
```

A writer appends as far as the buffer allows and never grows it, so writing text never allocates. It returns the
length the whole text needs: when that is more than you had room for, the text was cut, and you can write it again
into a larger buffer.

**`Option`** becomes a presence flag, a −1 sentinel, or a found flag beside an out-pointer (row 4).
**`Result<T, BhavaError>`** becomes a `BHV_ERR_*` code, or Cyrius' value-form `Result`, which you bind as a pair:

```cyrius
var preset: BhvPersonalityPreset;
var t, found = bhv_get_preset("agnos", 5, &preset);
if (is_ok(t) == 0 || found == 0) { return 1; }
```

**Data-carrying enums** (`DisplayRule`, `RegulationStrategy`, `ActionTendency`) become a kind plus fields, and keep
serde's tagged JSON (row 6). The newtypes `Normalized01` and `Balanced11` are their f32 (row 37).

## Errors (D7, row 5)

The codes are `BhavaError`'s variants in order, then `ValidationError`'s, then three that 3.0 adds:
`BHV_ERR_OUT_OF_MEMORY`, `BHV_ERR_DESERIALIZE` and `BHV_ERR_BUFFER_TOO_SMALL`. Where you want the message, the
failing function fills a `BhvError` record, and `bhv_error_display(sb, &err)` writes 2.1.0's Display text byte for
byte. `BhavaError::Network` is not carried: bhava performs no I/O.

bhava never aborts the process. A failed allocation comes back as `BHV_ERR_OUT_OF_MEMORY`.

## Ownership (D13, D14, row 3)

A type that owns memory (names, causes, histories, graphs, stores) has `bhv_<type>_drop` and `bhv_<type>_clone`.
Cyrius has no destructors, so call `_drop` when you are done; a dropped value is left empty, and dropping it again
does nothing. A type of plain fields, such as `BhvMoodVector`, is copied by assignment.

`HashMap`s whose order showed in a result are ordered arrays now (rows 13, 14): intuition's signals keep their first
insertion's place, and every stable sort keeps 2.1.0's comparator, so the same input gives the same output on every
run.

## Time (D9, rows 16–18)

`chrono::DateTime<Utc>` is `BhvTime { secs, nanos }`, written and read as chrono 0.4.45's RFC 3339 text, so stored
times read back unchanged. `bhv_time_now(&t)` reads the clock; a clock before 1970 gives a valid time where 2.1.0
aborted (row 18).

Every function that reads the wall clock has an `_at` twin that takes a `*BhvTime`
(`bhv_emotional_state_stimulate_at`, `_apply_trigger_at`). A simulation with its own clock calls the `_at` forms only.

## JSON (D6, ADR 011)

Every public type has `bhv_<type>_to_json(sb, &value)` and `bhv_<type>_from_json(text, len, &out)`. The f32 tier reads
2.x's serde_json documents and writes them back byte for byte, for every value its reader keeps: the shortest f32
text, chrono's times, serde's enum names and the trait map's key order. Documents that went through JavaScript (f32
widened to f64 text, as secureyeoman's saved state did) read back to the same f32 values, though not the same bytes.

The reader checks the whole document, where serde_json skipped a member it did not know unread. It refuses, with
`BHV_ERR_DESERIALIZE`:

- nesting past 512 levels, or a lone surrogate escape, inside a member 2.1.0 skipped (row 20; 3.0 and 3.1 refused past
  128 levels);
- bytes that are not UTF-8 anywhere in the document, an unknown member included (row 15);
- a document missing a field that only a feature-gated 2.x build left out (row 9).

A repeated key reads as in 2.1.0 since 3.2.0: a repeated trait keeps its last level, a repeated unknown member is
skipped, and a repeated known field is refused. 3.0 and 3.1 refused a repeated key in any object (row 19).

A number's text is read as the nearest binary32 (row 31); serde_json's default parse could be one unit off.

## Storage and the `.db` migration (D8, ADR 013, rows 21–23)

`SqliteStore` becomes `BhvPatraStore`, on patra, behind `trait BhvStore`, so any backend you write is called the same
way through `dyn BhvStore`. Use the `store` bundle and patra (see the table above). `docs/examples/store.cyr` is a
whole program.

- A load reports **found**, **not found** or **an error** separately; 2.1.0's `Option` folded errors into "not found".
- An id longer than 255 bytes, holding a NUL, or not UTF-8 is refused.
- `open_in_memory` is not carried: open a scratch file and remove it afterwards (row 23).
- There is no busy timeout: a statement on a locked file waits for the lock (row 22).
- A store has a document size limit, 16 MiB when it opens (from 3.1.3; row 42): a save past it is refused
  (`BHV_ERR_STORAGE`), a load refuses one unread, a list of snapshots skips one, and the import leaves one out. Change
  it with `bhv_patra_store_set_max_document(&s, bytes)`; 0 is no limit, as 2.1.0 had.
- Each handle belongs to the thread that opened it (2.1.0's `!Sync`). Call `patra_init()` once on the main thread,
  before opening any store.

An old `.db` file is migrated once, in two steps. Python's own `sqlite3` reads the file without changing it:

```sh
python3 -I -B scripts/migrate_sqlite_v2.py agent.db agent.export
```

Then the new store takes the export in one transaction:

```cyrius
var s: BhvPatraStore;
if (bhv_patra_store_open(&s, "agent.patra") != BHV_ERR_NONE) { return 1; }
var rep: BhvImportReport;
var e = bhv_patra_store_import(&s, "agent.export", &rep);
bhv_patra_store_close(&s);
if (e != BHV_ERR_NONE) { return 1; }
# rep.imported documents (rep.snapshots of them snapshots); rep.refused_ids and rep.unreadable were left out
```

The script names any id that bhava 3 can't store on stderr. `updated_at` and `created_at`, which 2.x wrote and never
read, are left behind.

## Behavior that changed

3.0 matches 2.1.0's results, but not in every case. ADR 009 lists every exception with its reason; the ones you can
observe are:

| Where | 2.1.0 | 3.0 | Row |
|---|---|---|---|
| `sociology::wisdom_of_crowds` | `method: &str`; a misspelling silently gave the mean | `BHV_AGGREGATION_MEAN`, `_MEDIAN`, `_TRIMMED_MEAN`; a non-member gives the mean | 11 |
| `max`, `min` of +0 and −0 | left open by Rust, can differ by target | the second operand, on every target | 32 |
| `clamp` of a zero between zero bounds | left open by Rust | core's two comparisons in order: `clamp(−0, +0, 1)` is −0 | 33 |
| a text parameter's bytes that are not UTF-8 | impossible (`&str`) | read as `String::from_utf8_lossy` reads them: each ill-formed run is one U+FFFD | 15 |
| usize parameters | `usize` | the i64's word read unsigned: −1 is `usize::MAX` | 39 |
| a stored document's size | any | at most the store's limit, 16 MiB unless changed (3.1.3) | 42 |
| `neuroscience` | mastishk 1.3.0's f32 state | mastishk 2.0's f64 state; the effect's values differ by design | 24 |
| `instinct_layer_score` with a NaN priority | depended on the NaN's place | jantu 2.0's rule: NaN ranks below every number | 36 |
| trimmed mean, n ≥ 10 | core's selection order | sangha 2.0's ascending total order | 35 |
| clustering with a pair listed twice | depended on an unstable sort | the first listing's weight | 41 |
| `conformity_pressure`, `social_proof_weight`, `social_loafing` with counts of 2^63 or more | 1.1.0's answers | the same answers, computed past sangha 2.0's refusal | 40 |
| `ArchetypeTemplate` | could be deserialized from `'static` input | generated data; it is written, never read | 12 |

## Not carried

- `environment::apply_environment` and `neuroscience::apply_brain_state`, both deprecated in 2.1.0 because repeated
  calls compound. Use `bhv_environment_adjusted` / `bhv_brain_adjusted` on base states each tick (row 29).
- `SqliteStore::open_in_memory` (row 23) and the busy timeout (row 22).
- `BhavaError::Network` (row 5).
- `trait DecayCurve`: `ExponentialDecay`'s factor is a function (row 8).
- `Debug`, `Hash`, `Send` and `Sync` derives, which no caller reads; `Clone` is `_clone`, `PartialEq` a function where
  2.1.0 tests one (row 30).

## 3.1.0: the f64 tier

3.1.0 adds every module again at binary64, beside the f32 tier: `bhv64_*`, `Bhv64*`, `BHV64_*`, each function
returning a typed `f64`. The enum members and error codes are shared. Take `dist/bhava-f64.cyr` in place of
`dist/bhava.cyr` (or `dist/bhava-dual.cyr` for both tiers in one program, never two of them together); each other
bundle has its f64 twin, `dist/bhava-<feature>64.cyr`, `-store64`, `-full64`. The f64 bridges to jantu and sharira
take their f64 bundles, under the features `instinct64` and `physiology64`. `bhv64_<type>_from_json` reads 2.x
documents as the binary64 nearest their text (row 28), and the f64 tier writes f64 text. Nothing in the f32 tier
changed. [`precision.md`](precision.md) says which tier to take and what moves between them.
