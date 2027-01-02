# bhava — Current State

> Refreshed every milestone part. `CLAUDE.md` is preferences/process/procedures (durable); this file is **state**
> (volatile).

## Version

**3.2.3** in `VERSION` (2027-01-01, to be tagged): CI and the release by platform; the library is 3.2.2's. **3.2.2**
(2027-01-01, tagged at `fc73986`): a mood at a time, exactly
([ADR 017](../adr/017-a-mood-at-a-time.md)), for joshua. **3.2.1** (2027-01-01): a blended mood and the compatibility are
rounded once ([ADR 016](../adr/016-two-results-rounded-once.md)), for salai. **3.2.0** (2026-12-26): the move to cyrius 6.7.24, whose stdlib takes over the vendored
correctly rounded primitives, float printer and Unicode tables. **3.1.3** (released 2026-12-13) is the store's
document size limit and the audit's research list.
**3.1.2** (tagged at `1a4f4df`, released 2026-12-13) is the P(-1) audit. **3.1.1** (tagged at `b153ee2`, released
2026-12-13) is probe P6 on the library. **3.1.0** (M12,
2026-12-12; tagged at `d493892`, released 2026-12-13) is the Cyrius port's f64 tier beside its f32 tier (3.0.0, M11). The Rust crate 2.1.0 (tag `2.1.0`, `de03300`) is the last Rust release, and the functional spec for the port
until it is done (3.1.0, M12).

## Port progress

The plan of record is [`bhava-port-plan.md`](bhava-port-plan.md), with decisions D1–D19 accepted 2026-12-05
([ADR 008](../adr/008-cyrius-port-rust-spec-accuracy-reference.md)): two precision tiers, f32 first; consumers first
(traits at M2 for agnosai); the bridges last.

| Milestone | Status |
|---|---|
| M0 part 1: steps 0–3 (freeze checks, scaffold, repairs, ADR 008, manifest), the §10 ledger re-checked | done 2026-12-07 |
| M0 part 2a: P1, the oracle core (golden, mpfr_ref, rustsrc, gen), the math layer, constants, the parity harness, ADRs 009–014 | done 2026-12-07 |
| M0 part 2b: `cr_verify.py`, `libm_model.py` (class F), `spec_facts.py` (D17), `gen_f64.py` | done 2026-12-07 |
| M0 part 2c: the text and time oracles (the UCD 18.0.0 extracts, `gen_ucd.py`, `text_ref.py`, `rfc3339_ref.py`) | done 2026-12-07 |
| M0 part 3a: step 8 (`scripts/gates.sh`, CI running it whole) | done 2026-12-07 |
| M0 part 3b: step 9 (probes P0 and P2–P12) | done 2026-12-09 (bite 1 2026-12-08); bite 3 uncommitted at this writing |
| M0 part 3c: step 10 (the upstream drafts and their ledger) | done 2026-12-10 |
| M1a part 1: errors (`error.cyr`), the text writers (`text.cyr`) and the vendored printer (`fmtf.cyr`) | done 2026-12-10 (aef3c48) |
| M1a part 2: `logging.cyr` (`BHAVA_LOG`, `_bhv_span_enter`, events) | done 2026-12-10 (c4fd5f5) |
| M1a part 3: `types.cyr` (the newtypes, the classifier, `evict_min`) | done 2026-12-10 (a6d8552) |
| M1a part 4: `curves.cyr`; M1a's code complete (its JSON items wait for M1b's `json.cyr`) | done 2026-12-10 (a4c2b6e) |
| M1b part 1: `ucd.cyr`, `text.cyr`'s decoder, properties and lowercase (P5's M1b half) | done 2026-12-10 (2330d11) |
| M1b part 2: `{:.N}` (`_bhv_text_fixed`), `time.cyr` | done 2026-12-10 (2f571e7) |
| M1b part 3: `json.cyr` with M1a's JSON codecs and serde tests; `owned.cyr`'s allocator | done 2026-12-10 (d495d42) |
| M1b part 4: `owned.cyr`'s record arrays, arenas, scratch pool and stable sort; M1b done | done 2026-12-10 (50d239a) |
| M2 part 1: the traits enums, their codecs and the descriptions (`traits_shared.cyr`, `traits_data.cyr`, `traits.cyr`) | done 2026-12-10 (5bc3fac) |
| M2 part 2: `PersonalityProfile` (compatibility, blend, `mutate_toward`, `compose_prompt`, JSON) | done 2026-12-10 (93690d3) |
| M2 part 3: the profile's Markdown both ways; OCEAN, entropy and extremity; M2 done | done 2026-12-10 (469ff92) |
| M3 part 1: the mood value types (`Emotion`, `MoodState`, `MoodVector`: `mood_shared.cyr`, `mood.cyr`) | done 2026-12-10 |
| M3 part 2: field-address helpers (`layout.py`, `layout.cyr`, ADR 015), `MoodTrigger` | done 2026-12-10 |
| M3 part 3: `EmotionalState` (causes, `_at` clocks, decay, classify, JSON) | done 2026-12-10 |
| M3 part 4: `MoodSnapshot`, `MoodHistory`, Plutchik's compounds; ADR 009 row 39 (usize) | done 2026-12-10 |
| M3 part 5: the memory bank, contagion, damping | done 2026-12-10 |
| M3 part 6: the baselines, the mood prompt; M3 done | done 2026-12-10 |
| M4 part 1: `archetype` (`archetype_shared.cyr`, `archetype_data.cyr`) | done 2026-12-10 |
| M4 part 2: `spirit`, `presets` (`presets_shared.cyr`, `presets_data.cyr`) | done 2026-12-10 |
| M4 part 3: `sentiment` (`sentiment_shared.cyr`, `sentiment_data.cyr`) | done 2026-12-10 |
| M4 part 4: `monitor`, `ai` (`ai_shared.cyr`); M4 done | done 2026-12-10 |
| M5 part 1: `relationship`, `appraisal` (`relationship_shared.cyr`, `appraisal_shared.cyr`) | done 2026-12-10 |
| M5 part 2: `stress`, `regulation` (`stress_shared.cyr`, `regulation_shared.cyr`) | done 2026-12-10 |
| M5 part 3: `growth`, `rhythm` | done 2026-12-10 |
| M5 part 4: `microexpr`, `affective` | done 2026-12-10 |
| M5 part 5: `proximity`, `reasoning` (`proximity_shared.cyr`, `reasoning_shared.cyr`) | done 2026-12-10 |
| M5 part 6: `eq`, `display_rules` (`eq_shared.cyr`, `display_rules_shared.cyr`); M5 done | done 2026-12-10 |
| M6 part 1: `energy`, `circadian` (`energy_shared.cyr`, `circadian_shared.cyr`) | done 2026-12-10 |
| M6 part 2: `flow`, `salience` (`flow_shared.cyr`, `salience_shared.cyr`) | done 2026-12-10 |
| M6 part 3: `actr`, `preference` | done 2026-12-10 |
| M6 part 4: `active_hours`, `environment` (`environment_shared.cyr`), the `signal_tick` session; M6 done | done 2026-12-10 |
| M7 part 1: `belief` (`belief_shared.cyr`) | done 2026-12-10 |
| M7 part 2: `intuition`, `aesthetic` (`intuition_shared.cyr`, `aesthetic_shared.cyr`); M7 done | done 2026-12-11 |
| M8: `zodiac` (`zodiac_shared.cyr`, `zodiac_data.cyr`); M8 done | done 2026-12-11 |
| M9: `store` (`store_shared.cyr`), `[lib.store]` (`patra_store_shared.cyr`, `patra_store.cyr`), the `.db` migration; M9 done | done 2026-12-11 |
| M10 part 1: the instinct bridge, `compat` (`[lib.instinct]`), and what every bridge is tested and bundled with | done 2026-12-11 |
| M10 part 2: the psychology bridge (`psychology_shared.cyr`, `[lib.psychology]`) | done 2026-12-11 |
| M10 part 3: the sociology bridge (`sociology_shared.cyr`, `[lib.sociology]`) | done 2026-12-11 |
| M10 part 4: the physiology bridge (`[lib.physiology]`) | done 2026-12-11 |
| M10 part 5: the microbiology bridge (`[lib.microbiology]`) | done 2026-12-11 |
| M10 part 6: the atomic_time bridge (`[lib.atomic_time]`) | done 2026-12-11 |
| M10 part 7: the neuroscience bridge (`[lib.neuroscience]`) | done 2026-12-11 |
| M10 part 7b: class F (3), `scripts/oracle/f3_neuroscience.py` | done 2026-12-11 |
| M10's last part: `[lib.full]`, the sweeps; M10 done | done 2026-12-11 |
| M11 part 1: the example, the last bench twins | done 2026-12-11 |
| M11 part 2: the migration guide, the README, usage guide and overview for Cyrius | done 2026-12-11 |
| M11's last part: `VERSION` 3.0.0, class F (1), SECURITY and the threat model, the criteria; M11 done | done 2026-12-11 |
| M12 part 1: the f64 twins (40 modules; compat, physiology deferred) | done 2026-12-12 |
| M12 part 2: the f64 bundles, jantu 2.1.0, the last two twins | done 2026-12-12 |
| M12 part 3a: the harness split, the f64 harness, the f64 rows of types and curves | done 2026-12-12 |
| M12 part 3b: gen.py's tier switch; the f64 rows of traits and mood | done 2026-12-12 |
| M12 part 3c: the f64 rows of every core tier module (M4–M8) | done 2026-12-12 |
| M12 part 3d: the bridges' f64 rows and harness; the f64 corpus complete | done 2026-12-12 |
| M12 part 4: class F (2), `docs/guides/precision.md`, `VERSION` 3.1.0; M12 done | done 2026-12-12 (`d493892`, tag 3.1.0) |
| 3.1.x, P6's library half, bite 1: `scripts/probes/p6_drift.cyr`, P6-01 to P6-05 (mood and damping) | done 2026-12-13 (5b1f153) |
| 3.1.x, P6's library half, bite 2: P6-06 to P6-09 and P6-10.01 (rhythm, circadian, energy, stress, flow) | done 2026-12-13 (ef8580c) |
| 3.1.x, P6's library half, bite 3: P6-10.02 and .03, P6-11, P6-12; all 163 cases on the library | done 2026-12-13 (e4045dd) |
| 3.1.1: the docs give P6's figures as the library's; `VERSION` 3.1.1 | done 2026-12-13 (b153ee2, tag 3.1.1) |
| P(-1) audit, bite 1: four read-only reviews; the memory-safety fixes and their regression tests; `state.md`'s stale sections | done 2026-12-13 (030e2aa) |
| P(-1) audit, bite 2: the JSON arena's ceiling; three invariant tests; the threat model's JSON, value and collection rows | done 2026-12-13 (518d5c5) |
| P(-1) audit, bite 3a: word copies in the array layer and the JSON arena; the cast shims `#inline`; `belief.bcyr`'s rows each in a loop | done 2026-12-13 (d9a519c) |
| P(-1) audit, bite 3b: the belief, activation and preference scans read their array once | done 2026-12-13 (1353849) |
| P(-1) audit, bite 3c: the stable sort compares in its merge; `apply_decay` reads the causes once | done 2026-12-13 (578a368) |
| P(-1) audit, bite 3d: no clamp call for a value in range; `compatibility` in one loop | done 2026-12-13 (d4169b0; full gate passed, 2,390 s) |
| P(-1) audit, bite 3e: names scanned in place; the presets' known text; affective walks the ring | done 2026-12-13 (b329143) |
| P(-1) audit, post-review benchmarks: the bench record re-recorded, its f64 column filled | done 2026-12-13 (07b0202) |
| 3.1.2: the audit's release; `VERSION` 3.1.2 | done 2026-12-13 (1a4f4df, tag 3.1.2; the full gate passed, 2,096 s) |
| P(-1) step 5, external research: the roadmap's research list | done 2026-12-13 |
| 3.1.3: the store's document size limit (ADR 009 row 42); `VERSION` 3.1.3 | done 2026-12-13 (tag 3.1.3; the full gate passed, 2,201 s) |
| 3.2.0: cyrius 6.7.24, the vendored layers retired to its stdlib, the siblings' tags; `VERSION` 3.2.0 | done 2026-12-26, uncommitted at this writing; the full gate passed, 2,024 s |
| 3.2.1: a blended mood and the compatibility rounded once (ADR 016); `VERSION` 3.2.1 | done 2027-01-01, uncommitted at this writing; the full gate ran in 3,326 s and passed but for the stale test ledger, regenerated since |
| 3.2.2: a mood at a time, exactly (ADR 017); `VERSION` 3.2.2 | done 2027-01-01 (tag 3.2.2, released; the full gate passed, 2,556 s) |
| 3.2.3: CI and the release by platform; `scripts/gates.sh` in parts, and it looks at `VERSION`; `VERSION` 3.2.3 | done 2027-01-01 (CI's split is `40f95d4`; the version is uncommitted at this writing); each of the eight jobs passed on a fresh clone |

**M0 part 3b, bite 3, 2026-12-09** (data and measurement; in the working tree, to be committed after the re-pin's
commit, 5f6eddb; every measurement: [`port-parity.md`](port-parity.md) §14.11–§14.14):
- **P4, JSON at the pin** (§14.11): `scripts/probes/p4_json.cyr`, its reference `p4_json.py` and `p4_json.compile`
  (1 fact, `clean P4_DUMP`) print 220 lines, identical on x86_64 ELF, aarch64 and PE: bayan 1.11.1's tree parse of 49
  number tokens and 55 documents, `f64_parse_n` on 12,288 generated tokens (each the nearest binary64), serde_json's and
  JavaScript's text of 185 binary32 values, secureyeoman's five types in serde_json's form and in JavaScript's with
  either member order (45 documents), chrono.cyr's RFC 3339 against chrono's, and bayan's printer (19 texts). At the pin
  `-0` reads as INT 0, an integer past i64 is refused (form 2's `100000002004087730000` among them), and the nearest
  binary64 narrowed once misreads serde_json's `±7.038531e-26` (P4-01.23–.24). chrono.cyr's writer is wrong at every
  instant measured before 1970 and at 10000-01-01, and its reader takes `+01:00` as `Z` and a year before 1970 as 1970
  (P4-06). 7 of bayan's 19 printed texts are not serde_json's (P4-07), so ADR 011's choice of `fmtf.cyr` stands.
- **`scripts/oracle/json_ref.py`** (1,073 lines; its section in `scripts/oracle/README.md`): serde_json 1.0.154's text
  (zmij 1.0.23's shortest digits and layout, the escapes, member order), JavaScript's text for form 2, and serde_json's
  number reader with serde's `as f32`. Its self-test has 82,739 checks (2.3 s); `--xcheck` (2.6 s, the self-test first)
  reads selah 1.0.2's 12,030 recorded rows, all agreeing, never gating.
- **Measured, not pinned** (scratch, x86_64 ELF): the serde_json text of every positive finite nonzero binary32
  (2,139,095,039, printed by sharira 2.1.2's copy of selah's printer). The nearest binary64 narrowed once misreads only
  0x15AE43FD and, by symmetry, its negative; 2.1.0's reading misreads none. So the port's midpoint step is needed for
  serde_json's own f32 text (ADR 011 Decision 3), and M1b re-runs the sweep through `fmtf.cyr` and `json.cyr`,
  expecting 0.
- **The form-2 finding** (ADR 011 Context): no migration in secureyeoman's history creates
  `simulation.composite_states`, so rows in either form probably never existed. The maintainer kept ADR 011's promise
  (2026-12-09): `json.cyr` reads form 2's integers past i64, which bayan at the pin refuses, as floats (M1b).
- **P5, the stdlib's Unicode** (§14.12): `scripts/probes/p5_stdlib.cyr` (541 lines), `p5_stdlib.py` (265) and
  `p5_stdlib.compile` (1 fact, `clean P5_ALL`) hold cyrius 6.7.18's `lib/unicode` (Unicode 17.0.0) to `text_ref.py`
  (Unicode 18.0.0) in 50 gated lines, identical on the three targets: D10's two records (U+0130, Final_Sigma),
  `unicode_fold`, the decoder's acceptances (overlong forms, surrogates, values past U+10FFFF and lead bytes F5 to F7;
  one U+FFFD for each byte of a truncated sequence), and the 21 lowercase and 323 N departures, each N range's
  maximality gated. DerivedAge gives Age 18.0 for every departure but U+0130 (a hand check, not gated). `-D P5_ALL`
  (390 lines; by hand at milestone ends and pin moves) sweeps every code point and finds no other departure. P5 found
  that `str_lower_unicode`'s buffer of 2n + 8 bytes is overrun by ill-formed input whose U+FFFD replacements outgrow it,
  damaging the output (P5-03.10, .11; a 12-letter Windows-1251 word does). No cyrius issue, open or archived, reports
  it, and the port never calls the function (ADR 014 Text 3).
- **P6, the f32 drift** (§14.13; ADR 012, "What f32 costs"): `scripts/p6_drift.py` (2,659 lines) and its record
  `scripts/p6_drift.expected` (163 cases, written only by `--record`) run 2.1.0's formulas in binary32, binary64 and
  exact arithmetic on each tier's inputs (Python and MPFR at 256 bits), reading the spec only through its recorded
  facts. Like P9 and P12's name check it is a script `gates.sh` runs, not a `run.sh` probe, until its library half joins
  `run.sh` at M3. Gated: `--self-test` (31,080 checks, 37 of 37 mutants; 2.6–2.9 s) and `--check` (93 quick cases;
  3.4–3.7 s); `--check --all` by hand (406 s). Figures (model figures until the library half): the f32 tier drops whole
  calls' decay at Δt ≤ 12 µs (the default half-life) to ≤ 26 ms (1 week), and stalls short of the baseline (0.25 short
  at 1 day and 60 Hz); the f64 tier flips at decimal ties where the f32 tier does not (flow at build rate 0.100;
  1,361 of 144,000 damping plans).
- **P7, cost** (§14.14): `scripts/probes/p7_cost.cyr` (1,924 lines), its reference `p7_cost.py` (619) and
  `p7_cost.compile` (1 fact, `clean P7_TIME`) carry 52 timed rows: four floors, the eight correctly rounded primitives
  and their forced accurate paths, the 6.7.18 builtins, ganita's pow and three plain narrowings, bhava's 16 call sites,
  and the substrates of the four library paths (`clock_epoch_ns()`, bayan's parse, the stdlib's Unicode lookups, a
  builder append, `strlen`). The gate holds 45 rows' results to their references (MPFR for the math rows) in 54 lines,
  identical on the three targets. The driver, `scripts/p7_cost.py` (1,285 lines: `--record`, `--dry-run`, `--check` and
  `--self-test`, 56 cases and 40 mutants), records the times by hand on two machines only, this host's x86_64 ELF and a
  Raspberry Pi 4's aarch64; PE and qemu carry bits only.
- **P7's record** (2026-12-09): it ran twice, 7 min 20 s each, quiet at all 16 checks, with no Actions job on either
  machine, before the driver gained the pi's load wait and its SIGTERM and SIGHUP handlers (neither changes a timed
  process). Both verdicts were `re-run`, on the builder rows alone (P7-06.06 on the pi at 6.4% and 5.8%, P7-06.05 on
  x86_64 ELF at 5.7%); no row moved more than 1.0% between the records, and the first record's figures stand. The eight
  cost 40.7–137.1 ns on x86_64 ELF, each below sharira P9's figure, and 487–1,440 ns on the pi; the decay's pow
  130.7 ns, 2.57 times Rust's whole `apply_decay`; the ultradian sin 656.2 ns, 8.71 times sin on set S (its arguments
  past 2^20, reduced by Payne–Hanek); the forced accurate paths 25.1–40.3 times their fast paths; bayan's parse 28.17 ns
  a byte (selah measured 14–25); `clock_epoch_ns()` 1,334 ns on x86_64 ELF and 1,118 ns on the pi. The table, with
  2.1.0's figures beside the rows that have one, is in [`benchmarks-rust-v-cyrius.md`](../benchmarks-rust-v-cyrius.md).
  The dry runs found the host's heat (a process at 75.9 °C ran about 5% slower than two at 40–42 °C: hence the 55 °C
  wait), the pi's per-login session services (hence one held ssh connection) and the builder rows' spread between
  processes; a 75-s pi process timed alone lifted the pi's load toward the bar at a record's next pi check (hence the
  load wait).
- **The harness:** `run.sh` lists 12 probes (P4, P5 and P7 joined; alone, `p4_json` takes 5.2–5.6 s, `p5_stdlib` 1.6 s
  and `p7_cost` 3.9–4.2 s with wine's server running). `gates.sh` runs `json_ref.py --xcheck` beside
  `rfc3339_ref.py --xcheck` (a summary line required, no difference gating), and, after P9's self-test, P6's
  `--self-test` (at least 31,080 checks and 37 mutants, every one caught) and `--check`, and P7's driver's `--self-test`
  (at least 56 cases and 40 mutants, every one caught). It is the lean gate (the maintainer, 2026-12-09): the pieces'
  measured steps add about 20 s, and `-D P5_ALL`, `p6_drift.py --check --all` and P7's record run by hand.
- **The maintainer's decisions (2026-12-09):** form 2 kept (ADR 011 Context); 3.0 keeps 2.1.0's lost and stalled f32
  decay, documented in ADR 012, with "decay at sub-ulp factors" on the 3.2.x backlog and its own ADR then
  ([roadmap](roadmap.md)); the lean gate; P7's costs on this host and the pi only.
- **Verification:** each piece was built, independently verified, fixed and closed. The faults each stage planted in
  scratch copies fail the gate, fail a by-hand run or another tool's self-test, are equivalent, or are named in the
  piece's Not pinned (§14.11–§14.14).
- **Open:**
  - the 5% spread bar for P7's builder rows (P7-06.05, .06), refused in both records, is the maintainer's decision: keep
    it, report the two rows without refusing them, an absolute allowance, more processes, or another warm-up;
  - P7's driver keeps only its Markdown table, so a record's per-process medians cannot be audited afterwards (the
    record's came from a wrapper that runs the driver's `main` unchanged);
  - json_ref's text where it still reads back to its value is guarded by its own self-test and `--xcheck` only: P4's
    lines take json_ref's number texts on both sides (§14.11);
  - for M1b: P4's exhaustive round trip and writer rows through `fmtf.cyr` and `json.cyr`, and `time.cyr`'s
    RFC 3339 rows; P5's sweep of `src/ucd.cyr` and `text.cyr`, and the decoder's suite; P7's text rows on `ucd.cyr` and
    `text.cyr`;
  - from M3: P6's library half (mood and damping at M3, its model cross-checked with gen.py's class T models; M5 to M7;
    the f64 tier's column at M12, where class F (2) lists its tie flips); the bench twins read against P7's floors at M3
    (`apply_decay`, `stimulate_at`, `stimulate`) and M4 (sentiment `analyze`, `compose_system_prompt`);
  - at the pin move: bayan 1.11.2 changes P4-01's INT range, `-0` and `1e400`, P4-02's raw controls and UTF-8, and
    P4-07, and those re-recorded lines are the evidence for retiring ADR 011's stand-ins and row L7, as P4-06's are
    for L2 (§14.11); a `lib/unicode` that changes P5's lines is reviewed and recorded in L3 before P5's departures are
    re-recorded (§14.12, "At the pin move");
  - optional, for the maintainer: lingering for the pi's runner user (`loginctl enable-linger runner`) would stop each
    ssh login from starting its session services, which the driver works around with one held connection;
  - upstream candidates for part 3c (Next).
- **Checks** (the real tree, under its lock, 2026-12-09): `run.sh p4_json`, `p5_stdlib` and `p7_cost` on three targets,
  each ok (`p7_cost` five times, 0 warning lines in its build logs); `-D P5_ALL` on three targets, equal to
  `p5_stdlib.py --all` (390 lines); `json_ref.py --xcheck` (12,030 rows agree); `p6_drift.py --self-test`, `--check` and
  `--check --all`; `p7_cost.py --self-test` and `--check`; P7's two records; `cyrius fmt --check`, `lint` and
  `doc --check` on `p5_stdlib.cyr`.

**M0 part 3b, the sibling re-pin, 2026-12-09** (committed as its own change, 5f6eddb, after bite 2's commit, 9bfabfc;
every measurement: [`port-parity.md`](port-parity.md) §2, §5, §14.6, §14.7):
- **The pins.** `cyrius.cyml`'s `[deps]` name the siblings' repair releases: jantu 2.0.2, bodh 2.0.2, sangha 2.0.2,
  sharira 2.1.2, jivanu 2.0.3, mastishk 2.0.2 and tanmatra 2.1.0; patra stays 1.16.6, the stdlib's. `cyrius.lock` pins
  each by commit (8 commit lines and 58 sha256 lines, the same 50 leaves), and `lib/` is re-vendored with every
  feature: each `lib/<sibling>.cyr` has the sha256 of its tag's `dist/<sibling>.cyr`, and
  `cyrius deps --locked --features <all>` agrees. `scripts/vendor_crmath.py` vendors kimiya 2.0.2 (a4e70e2). pramana
  2.0.2 and ushma 2.0.1 reach bhava only inside the bundles that copy from them (pramana in sangha's, jantu's, bodh's
  and jivanu's; ushma in bodh's). Every sibling release of 2026-12-08 and 2026-12-09 is pinned where bhava pins it,
  CI's kimiya fetch included (`.github/workflows/ci.yml`, held to `KIMIYA_TAG` by a `gates.sh` step).
- **The math layer** (§2): `src/crmath_data.cyr` and `src/crmath.cyr` are re-vendored from kimiya 2.0.2. The six
  tables (46,792 B) are `const` string literals, each line copied byte for byte but its name (`vendor_crmath.py
  --check` holds that), and the 33 scalars stay 264 B of `var`s. The tables' bytes equal the copies in all six
  siblings' bundles (bodh, jivanu and sangha hold four of the six), and each table's bytes occur once in every one of
  P9's 33 gate binaries (measured, not gated). The core's static data falls from 51,224 to 4,408 B on x86_64 ELF
  (aarch64 51,096 → 4,304, PE 49,688 → 2,872), and its string pool grows from 1,601 to 48,399 B.
- **`src/crf32.cyr`** (§5; ADR 010 Decision 5): kimiya 2.0.2 quiets a signaling NaN itself, so the tests in
  `_bhv64_cr_exp`, `_log`, `_pow`, `_sin` and `_cos` are gone and the five are `#inline` forwarders. Two independent
  scratch probes (28 and 40 binary64 arguments, 12 and 14 of them NaN patterns, and 24 and 32 binary32 arguments, with
  every pow and powf pair) found every result of the f64 names and the binary32 functions with 9bfabfc's bits on
  x86_64 ELF, PE and aarch64. The five are about 2–7 ns a call faster than at 9bfabfc
  (interleaved runs, x86_64 ELF only). `_bhv_cr_powf` keeps its test on the binary32 bits, since `f32_to` quiets the
  sNaN before kimiya sees it: in a scratch copy without the test, `cr_verify.py --quick` failed on 18 sweep pairs and
  the parity corpus on 9 `f32::powf` rows.
- **`scripts/oracle/cr_verify.py`** gates the quiet bit of every NaN result in every region, the vendored `_bhv_km_`
  names with their fast and accurate paths included: 252 signaling-NaN results a target were counted, not gated,
  before; none now. `--quick` passes on three targets (34 s); 35 NaN payloads differ, aarch64 against ELF, reported
  and not gated (14 before). A scratch copy re-vendored from kimiya 2.0.1 behind the forwarders failed this gate on
  exp, ln, sin and cos, which no other gate step catches (class C accepts any NaN).
- **P12** (§14.6): P12-07 links and runs tanmatra 2.1.0's `TmTimeContext` and `TmSimulationClock`: the four items
  2.1.0's atomic_time bodies call and the eight more its doc examples and tests name, twelve in all. The probe is 984
  lines and prints 127 (17 new), identical on the three targets. P12-07.03 prints the kind members; the other 16 new
  lines were computed exactly in Python from tanmatra's formulas, and 11 of them also match rows of tanmatra's golden
  corpus. No `BhvTimeContext` stand-in is needed (D11, L8). No build of the probe prints the static-data advisory on any
  target (static data 55,424 / 54,440 / 53,904 B on ELF / aarch64 / PE). `p12_names.py --check .` and `--self-test` pass
  at the new tags (7,527 bundle names, none shared); only its `ALLOWED` note's tag list changed.
- **P9** (§14.7): `SHAPE` is re-recorded from the real tree's `--all --check` on three targets, `---` for all 39 sets,
  and `L10_CROSSINGS` is empty, so `--check` fails any core, one-bridge or store set that prints the advisory (L10
  resolved). Static data on x86_64 ELF: core 4,408 B (51,224 before), physiology 22,904 (137,480), neuroscience 24,760
  (132,952), bridges 50,712 (405,016), full 55,152 (409,464), 75,920 B under the line. `--self-test`: 205 cases, 113
  of 113 mutants caught (198 and 108 before). `--check`: 33 builds, 0 problems, 46.9 s; `--all --check`: 117 builds,
  0 problems, 177.5 s.
- **The survey's facts, now bhava's own** (dependency-watch.md, "Sibling repairs"): sangha 2.x sums a trimmed mean's
  kept values in ascending total order, where sangha 1.1.0 sums them in the order `select_nth_unstable_by` leaves;
  jantu 2.x ranks a NaN priority below every number in `dominant_instinct`, where jantu 1.2.0's `max_by` keeps the
  later of two elements on a NaN comparison; and 2.1.0 built bodh 1.1.0, jantu 1.2.0, sangha 1.1.0 and tanmatra 1.2.1
  with `default-features = false`, so their transcendentals were the `libm` crate's, not glibc's. ADR 009 rows 35
  and 36 and ADR 010 (Context, *What the siblings call*) record them.
- **Verification:** each piece's report was re-checked by an independent verifier, who re-ran its real-tree commands
  and planted faults in scratch copies. No bug was found in the code changes; the checks corrected the proposed doc
  text, and their gaps are listed under Open.
- **Open:**
  - P12 holds the twelve tanmatra items' linking and printed values; that each is called, not read as the field of the
    same name, holds by review (a scratch copy with three calls replaced by field reads printed the same 127 lines);
  - no gate holds P12's build free of the advisory: `run.sh`'s `[lib.full]` rule would still let one pass (P9 holds
    the bundle sets');
  - that each table is stored once is measured, not gated;
  - ganita's correctly rounded tier, read at its tag 1.5.0 (not run), quiets a signaling NaN in its public binary64
    `_cr` names since 1.3.2 (`_gcr_api_quiet`), but its pow still gives 1 for pow(sNaN, ±0) and pow(+1, sNaN), so an L1
    swap needs the signaling-NaN test back in `_bhv64_cr_pow`, or a ganita pow that makes it;
  - the f64 names' gain is measured on x86_64 ELF only, and `cr_verify.py`'s full run (not `--quick`) and P9's
    `--no-dce` are not measured since the change.
- **Checks:** `cyrius test`, `--bounds`, `--win` and `--aarch64`: 23,849 rows ok, 0 warning lines, each log equal to
  ELF's; `cr_verify.py --quick` on three targets and its `--tamper ln` self-test (fails, as designed); `run.sh` p0,
  p1_math, p2_midpoints, p8, p11_curves and p12_bundles on three targets; `vendor_crmath.py --check` (48 functions, 6
  tables, 33 scalars, 1 constant); `gen_f64.py --self-test`, `--check` and `--build`; `p12_names.py --check .` and
  `--self-test`; `p9_bundles.py --self-test`, `--check` and `--all --check`; fmt, lint and `doc --check` on the three
  `src/` files; `litlen.py`; `cyrius vet`, `bench` and `distlib --check`. `cyrius coverage --exec` exits 1 with "no
  public functions found", as before the re-pin (gates.sh skips it until M1a).

**M0 part 3b, bite 2, 2026-12-09** (every measurement: [`port-parity.md`](port-parity.md) §14.6–§14.10):
- **P12, the dependency bundles** (§14.6): the eight optional bundles locked, no shared names, and the bridges' sibling
  items linked and run on three targets. patra 1.16.6 joined `cyrius.cyml` as the eighth optional dependency
  (`[deps.patra]`, feature `store`). `cyrius deps --features <all eight>` vendors the seven bridges' siblings and patra
  into `lib/` with their stdlib leaves, and `cyrius.lock` pins the eight by commit (58 sha256 lines: 8 bundles, 50
  leaves). `scripts/probes/p12_bundles.cyr` (881 lines and 110 lines at bite 2, identical on the three targets) links
  and runs every sibling function (34 calls), struct field (52) and enum member (43) 2.1.0's bridges name; tanmatra
  2.0.2 had no TimeContext, so the probe called two other tanmatra functions (the re-pin, above, adds the twelve
  TimeContext and SimulationClock items). It builds with every feature, a `[lib.full]` build, and at bite 2's tags
  `run.sh` accepted its one static-data advisory. `scripts/p12_names.py` (1,655 lines; gated: `--self-test` and
  `--check .`) finds no name shared among the bundles (7,496 names at bite 2's tags, 7,527 since the re-pin), bhava's
  `src/` (206) and the 50 leaves (3,631),
  compares `#define`s by PP_HASH, as the preprocessor keys a flag, and holds each bundle and each leaf a bundle includes
  (48) to `cyrius.lock`. Its self-test runs 68 planted cases, 8 plants in the real tree's texts, 37 lock faults and 13
  runs on a small tree; 187 of its 199 mutants fail it. When `cyrius.cyml` pins a cyrius other than its `TOOLCHAIN`,
  6.7.18, `--check` exits 2 and the self-test fails. `scripts/p12_matrix.py` (201 lines; no gate runs it) compiles the
  check's measured texts again on a pin move.
- **P9, bundle sizes and the static-data advisory** (§14.7): `scripts/p9_bundles.py` (1,599 lines), run by `gates.sh`
  rather than `run.sh`. Its `--self-test` builds nothing: 198 cases, and 108 of 108 mutants caught, held to those
  floors. `--check` builds `src/main.cyr` for 11 sets (the core, each of the eight features alone, the seven bridges,
  all eight) on three targets and runs each binary (33 builds); `--all --check` adds the 28 pairs (39 sets, 117 builds)
  and runs by hand when a dependency's tag, the lock or the pin moves. The core plus `physiology` (137,480 B of static
  data on ELF) and the core plus `neuroscience` (132,952 B) printed the advisory on all three targets at bite 2's tags,
  since six siblings each carried kimiya's tables (33,512–53,152 B); P9 held both as recorded L10 exceptions
  (`L10_CROSSINGS`, `SHAPE`) until the sibling re-pin removed both (2026-12-09, above).
- **P10, `dyn BhvStore` through patra** (§14.8): `scripts/probes/p10_store.cyr` (1,320 lines; 122 lines, identical on
  the three targets; 13 compile facts), a trait of ADR 013's shape called through `dyn` on a memory store and on patra
  1.16.6. It repeats the plan's planning probe (the five-argument save, the `Result` count), pins a transaction left
  open at the close (rolled back on the store's real handle, its log removed, the descriptor released), and pins 17
  saves of one id (DELETE + INSERT keeps the file at 36,864 bytes; UPDATE ends at 49,152).
- **P3, the memory soak** (§14.9): `scripts/probes/p3_soak.cyr` (1,381 lines; 52 lines, identical on the three
  targets; 1 compile fact) soaks the freelist's record arrays and name arena, plain and under poison mode, and patra
  1.16.6's open, transaction, read and close cycle, with eight built-in controls; it is steady after one cycle.
  `-D P3_LONG` (16,000 cycles; 1,600 for the store) runs by hand. It found that patra 1.16.6 leaks each open's WAL path
  on the bump heap (L18: 32 bytes an open for P3's path; 1.17.0 frees it), and that poison mode alone does not see a
  write after free (P3-04.05 counts, after each patra call, the class-list blocks whose capacity is not all fill).
- **`gen_f64.py`'s open findings closed** (§14.10): `--check` now refuses a closure, an integer into a float slot in
  every form P0 measured, an untyped parameter beside a float or in a float slot, a chain of float literals into an
  f32, a float stored through an untyped or integer pointer, Rust's `as f32` in a comment's code span and a comment
  pairing the precisions. It holds the hand-written shared files (`mathx.cyr`, `crf32.cyr`, `main.cyr`) to its
  type-aware check, their bit idioms accepted. `--self-test`: 253 refused, 7 suite and 33 accepted forms, 62 refused
  and 20 accepted shared-file forms, 27 scratch-tree steps; 301 of the 310 mutants that apply fail it. `p0_forms` grows
  to 80 facts and 252 lines (67 new ids).
- **The harness:** `run.sh` lists 9 probes (P3, P10 and P12 joined). A probe's `<stem>.features` builds it with
  `cyrius.cyml` features, and a probe naming every feature but `default` (P12) is a `[lib.full]` build, whose
  static-data advisory, at most one per build, is not counted as a warning (P12's builds print none since the sibling
  re-pin). `gates.sh` checks the lock with every feature on before anything resolves, and runs `p12_names.py` and
  `p9_bundles.py`.
- **Sibling repairs** (dependency-watch.md): what bhava needs from its siblings was surveyed in this bite; the
  maintainer tagged repair releases at the source on 2026-12-08 and 2026-12-09. `cyrius.cyml` and `cyrius.lock`
  pinned the old tags until the re-pin (above).
- **Verification:** each piece took six to eight rounds of fixing, re-checked by independent verifiers (P12, P3 and
  `gen_f64.py` eight rounds, P9 seven, P10 six); the faults planted in scratch copies were caught, change no
  behaviour, or are listed in the piece's Not pinned.
- **Open:**
  - the two L10 crossings broke CLAUDE.md's rule that no bridge-only bundle prints the advisory; resolved at the
    sibling re-pin, where no P9 set prints it;
  - `gen_f64.py`, in a hand-written shared file: an f64's word passed to store32 (`store32(p, load64(&d))`), an integer
    field of a float's bits, a word fn's integer key or integer return beside its bit return, and a copy of a bit local
    made in a loop before the local is given an integer read as bit idioms; in any file, an `f32[N]` name with its
    subscript forgotten (`x < a`) passes (port-parity §14.10, "Not pinned, and limits");
  - P12's re-measure on a pin move is enforced only by review: with the pin and `TOOLCHAIN` moved together, both
    `p12_names.py` commands pass (§14.6);
  - for M9 (ADR 013): with an index on `id`, DELETE + INSERT saves of one id grow the file, and at patra 1.16.6 a
    VACUUM gives no page back (scratch, not pinned; §14.8, §14.9);
  - three PE runs of `p3_soak` in loaded batch runs stopped after 36 or 37 lines with exit 0, each whole when run again
    alone; if CI's PE run fails that way, run it again before reading it as a regression (§14.9);
  - upstream candidates for part 3c (Next).
- **Checks:** `bash scripts/probes/run.sh`: 9 probes on 3 targets, 33 checks, all ok (71.0 s); alone, `p12_bundles`
  (9.9 s), `p10_store` (20.8 s), `p3_soak` (4.6 s) and `p0_forms` (252 lines), each ok; `p12_names.py --self-test`
  and `--check .` (ok, 12 lines); `p9_bundles.py --self-test` and `--check` (33 builds and runs, 0 problems);
  `gen_f64.py --self-test` (three runs byte-identical), `--check .` and `--build` (0 warnings).

**M0 part 3b, bite 1, 2026-12-08** (every measurement: [`port-parity.md`](port-parity.md) §14):
- **P0, the language facts.** `scripts/probes/p0_lang.cyr` (64 compile facts, 88 lines) pins CLAUDE.md's toolchain
  facts: typed pointer steps, array reserves, attribute placement, `#inline`'s limits, duplicates (the first struct
  wins), `Result` payloads, closures over floats, the f32 slot's whole word. `p0_forms.cyr` (77 facts, 188 lines)
  re-measures port-parity §9's mixed-precision forms and the operator levels, and every way an integer reaches a float
  slot. Run facts run their variants on all three targets.
- **P2**, `p2_midpoints.cyr`: the midpoint scan behind `midpoints32.tsv`, its 34 windows held to MPFR at every argument
  through hashes, the full scans' own code run on a cut table; the full scans, re-run, reproduce the file.
- **P8**, `p8_targets.cyr` (100 lines on ELF and aarch64, 92 on PE): PE's 100 ns clock, case-insensitive getenv with
  its 4,096-byte limit, sharing violations (−13) on an open file's rename, no directory sync; alloc never aborts.
- **P11**, `p11_curves.cyr`: `gen_f64.py --file` on a curves.rs transcription; both tiers in one program, 875 lines
  held to MPFR on all three targets.
- **The harness**, `scripts/probes/run.sh`: compile facts (`refuse`, `warn`, `clean`, `run`, and a `facts` count),
  their pairing and per-target warnings, twins, probe-file rules (includes, directives, forged diagnostics, reference
  spellings), every probe in `PROBES`, every run under `env -i` with six fixed variables, one run per checkout.
  `gates.sh` writes the twins before its lint loop and clears every `CYRIUS_*` knob. `gen_f64.py --file` takes paths
  from the root, writes a two-line header within lint's width, and refuses an OUT that is its IN.
- **Seven rounds of adversarial verification** (a fixer per probe, an independent re-verifier, and from the fourth a
  verifier of the harness): what they measured corrected CLAUDE.md — integers into float slots (only a bare nonzero
  literal under 2^52 in magnitude, or a const, warns; everything else keeps its bits silently), `f32_from(n)` reads an
  integer's bits (`_bhv_of_int(n)` converts), the operator levels against Rust's, duplicates, `#inline`, `Result`
  payloads of any size, the hex threshold.
- **Toolchain:** chrono joined `[deps] stdlib` for `clock_epoch_ns()` (ADR 014, Time 5), ahead of `time.cyr`.
- **Open:**
  - the PE pins were recorded on wine 11.23; CI's apt wine has run none (its first run decides);
  - upstream candidates for part 3c: cyrius's struct-redefinition check ignores an 8-byte field's kind; PE's sharing
    violations and patra's directory sync on PE; `#deprecated` / `#assert` print their string raw.
- **Checks:** `bash scripts/gates.sh` exit 0 (145 s; the probes on three targets 41 s) and `--ci` exit 0 (118 s);
  `bash scripts/probes/run.sh`: 6 probes on 3 targets, 22 checks, all ok; `gen_f64.py --self-test` (9 `--file` steps).

**M0 part 3a, 2026-12-07** (every measurement: [`port-parity.md`](port-parity.md) §13):
- **`scripts/gates.sh`**, sharira's gate adapted to bhava's tooling, in seven sections: the lock, the reference, the
  build and bundle, the corpus on ELF, `--bounds`, PE and aarch64 (each log equal to ELF's), bench, fuzz, coverage,
  the per-file fmt / lint / doc loops (lint and doc read by exit status, L17), vet and audit, the probes on three
  targets, the bookkeeping. 107 s on this host. What has not landed SKIPs with its milestone; surface parity and the
  Rust-test ledger become required at M1a's first public fn. Every step's log is kept in `build/gates/steps/`.
- **CI runs it whole** (`.github/workflows/ci.yml`): Python 3.14, MPFR, qemu-user, wine through binfmt, and kimiya
  2.0.2, selah 1.0.2 and bijli 2.0.1 fetched at their tags, each held to its recorded commit; the logs are uploaded
  on failure. CI is the gate, not a subset (plan §11). `--ci` is a fallback for a host without qemu or wine.
- **Three rounds of fault injection** (port-parity.md §13) found and fixed: a `lib/` edit passed (the first build
  re-vendored `lib/`: the lock is now checked first and the run stops there); an empty fuzz run passed; the PE rerun
  missed a truncation in an earlier suite; suites and hygiene files outside flat globs; one shared step log;
  `rfc3339_ref.py --xcheck` gated on Rust's recorded output against ADR 014 (now counted, never gating); a plain
  directory passed as a verified sibling; `gen_ucd.py`'s self-test ran git in the caller's environment (an inherited
  `GIT_DIR` committed into another repository); a moved sibling tag would pass (every sibling file is now pinned by
  sha256, CI checks each tag's commit); a stale generated file was repaired in place, so a second run passed (it is now
  named and left stale).
- **Tools:** `spec_facts.py --tools` (the record's form and TOOLS from the record, `rust-old/` present or not: the
  gate's branch once `rust-old/` is gone, proposal (d)); `gen_ucd.py`, `rfc3339_ref.py` and `vendor_crmath.py` read
  their siblings at `refs/tags/` with a scrubbed git environment and pinned files; `scripts/probes/run.sh --targets`.
- **Docs:** the plan (step 8 landed, proposal (d), §13), CLAUDE.md's and CONTRIBUTING.md's gate paragraphs, the
  oracle README.
- **Open:**
  - **proposal (d)** awaits the maintainer: once `rust-old/` is gone the gate runs `spec_facts.py --tools`, the same
    TOOLS from the record, their refusals gating;
  - the CI workflow has not yet run on a GitHub runner; its first push is its measurement;
  - the upstream ledger checker (`scripts/upstream_ledger.py`) lands with part 3c.
- **Checks:** `bash scripts/gates.sh` exit 0 (107 s) and `--ci` exit 0 (92 s); `gen_ucd.py --self-test` (244),
  `rfc3339_ref.py --self-test` (1,581,454), `spec_facts.py --self-test` (72) and `--tools` (0 problems); the fetch loop
  under bash against `file://` copies of the three siblings.

**M0 part 2c, 2026-12-07** (every measurement: [`port-parity.md`](port-parity.md) §10–§12; the commands and rules:
`scripts/oracle/README.md`; ADR 014 corrected):
- **Unicode 18.0.0, confirmed from Rust's own text.** Rust 1.100.0's library (the `rust-lang/rust` tag `1.100.0`,
  fetched and read as text, never built) has `UNICODE_VERSION = (18, 0, 0)`, and the UCD 18.0.0 files, through that
  tag's table generator's rules, give exactly the tables it ships. Over every scalar value both new models agree with
  Rust's decoded tables (0 differences).
- **`scripts/oracle/ucd/`**: nine extracts by jantu's method (White_Space, Alphabetic, Cased, Case_Ignorable, Nd, Nl,
  No; `SpecialCasing.txt` whole; `UnicodeData.txt`'s 1,508 simple-lowercase rows), each with its source header, line
  range, URL and the source's sha256; `ucd/README.md`. `.gitattributes` marks them `-text`.
- **`scripts/oracle/gen_ucd.py`** (M0 scope, ADR 014 Text 2): verifies the extracts (every sha256 pinned, the README
  checked), builds the tables (1,564 ranges in five tables, 1,508 lowercase entries) by Rust's generator's rule, and
  asserts ADR 014's facts (U+0130 the only multi-code-point lowercase, Final_Sigma the only language-free condition,
  Rust's fast paths consistent, Cased = Lowercase ∪ Uppercase ∪ Lt). `--stats` has the sizes M1b's encoding choice
  needs. No `src/ucd.cyr` until M1b. Self-test 239 checks.
- **`scripts/oracle/text_ref.py`**, the independent second model: the six char predicates, `to_lowercase` with
  Final_Sigma, the trims, splits, `lines` and pattern searchers, `{:.N}` and `{}` of floats (dragon transcribed),
  `{:0N}`, the integer `{}`, and the UTF-8 decoder. `--sites` holds all 79 text and pattern sites and all 74 format
  placeholders of the spec to hand-read tables; `--agree` is P5's Python half (both models over every scalar value).
  The default self-test is one process (806,576 checks, ~14 s of CPU); `--full` (22.4 million) uses at most 8 workers.
- **`scripts/oracle/rfc3339_ref.py`**: chrono 0.4.45's writer, relaxed reader (its error kinds in its check order),
  fields, `signed_duration_since` and `TimeDelta`; `--sites` holds the 33 chrono sites, 4 DateTime subtractions and 6
  fields; `--xcheck`: selah's 1,169 recorded rows all agree (never gating).
- **Spec facts** (D17): five readers for the text, pattern, format, chrono and DateTime-field sites, then two from the
  review (`format_placeholders`, every `{}` with its argument; `datetime_ops`); the record is 380 facts from 32 readers,
  513,891 bytes. `spec_facts.py` runs `gen_ucd.py --check`, `text_ref.py --sites` and `rfc3339_ref.py --sites` from the
  record without `rust-old/`, and the latter two under `BHAVA_SPEC=check` too.
- **Verification**: seven adversarial verifiers (Rust's decoded tables; the extracts and tamper resistance; string
  semantics with 2,692 hand cases; `{:.N}` over 101 million calls and the decoder over every sequence of up to 4 bytes;
  the reader over 2,533 hand-derived inputs and 1.1 million fuzzed; the writer, civil dates and `sub`; the facts by an
  independent tokenizer), then one fixer per file and a second round for the `{}` model (16.9 million values, 0
  differences). Found and fixed: both models built the lowercase map by a rule that matched Rust's generator only on
  18.0.0's data; the gen_ucd README was never checked, a bad extract hid the report, `--dump` could overwrite the
  spec; a chrono path through `chrono::prelude` was skipped silently; no fact recorded the `{}` placeholders;
  text_ref's self-test forked one worker per host CPU; `display`'s width defaulted to 64 (an f32 at 64 prints other
  digits); a receiver misread; stale citations.
- **ADR 014 corrected** (and ADR 009 row 16): `time.cyr` takes **two** changes from selah's reader, not one: selah
  misses the UTC range check after the offset and accepts `+262142-12-31T23:59:59-00:01`, which chrono refuses; the
  exact lowercase rule, `is_cased`, the Final_Sigma skip rule and Rust's other fast paths; citations
  (`format/parse.rs:585–596` / `:607–646`, `datetime/serde.rs:93–100`, `mood/types.rs:328–330`).
- **Open:**
  - chrono's type can hold a leap second after a second other than :59 (`with_nanosecond`, or `from_local_datetime`
    at an offset that is not whole minutes); 2.1.0 never makes one, but a caller could pass one to an `_at` function,
    and `BhvTime` cannot hold it. Whether it gets an ADR 009 row is the maintainer's call at M1b (ADR 014 Time 1);
  - two models of `{}` exist and agree (`text_ref.display`, dragon; `rustsrc.display_float`, MPFR read-back, which
    writes `src/constants.cyr`'s decimals); M1b's gen.py draws its `{}` rows from `text_ref.display`;
  - M1b inherits from chrono: `00:00:00.5` minus the previous day's `23:59:60.5` is 0 s, and `apply_decay`'s
    millisecond fallback is reachable inside chrono's range;
  - `--agree` (~13 s) and `text_ref.py --self-test` (~14 s of CPU) join `scripts/gates.sh` at part 3; `--full` is for
    the record.
- **Checks:** `gen_ucd.py --self-test` (239), `--check`, `--stats`; `text_ref.py --self-test` (806,576), `--full`
  (22,433,692), `--sites`, `--agree`; `rfc3339_ref.py --self-test` (1,581,446), `--sites`, `--xcheck`; `rustsrc.py`
  (267, both modes); `spec_facts.py --self-test` (72) and `--check` (380 facts, 0 differences, 8 tools and 3 check-mode
  tools); `gen.py --check`; `mpfr_ref.py --check`; `libm_model.py --self-test` (739); `gen_f64.py --check`;
  `vendor_crmath.py --check`; `cyrius build`, `test` and `test --bounds` warning-free, `distlib --check`,
  `deps --locked`, `vet`, `audit` exit 0.

**M0 part 2b, 2026-12-07** (every measurement: [`port-parity.md`](port-parity.md) §5–§9; the commands and rules:
`scripts/oracle/README.md`):
- **`scripts/oracle/cr_verify.py`**, the dense MPFR sweep (ADR 010 Decision 5): 1.28–1.54 million arguments per
  binary64 function and 0.21–0.28 million per binary32 function, on ELF, aarch64 and PE. Every result is correctly
  rounded, with the same bits on every target but 14 NaN payloads (not gated; 35 in `--quick` since the sibling
  re-pin). Beyond sharira's sweep: CORE-MATH's
  round-to-nearest worst cases (80–128 per function, re-measured every run), which catch three fast-path faults the
  old families missed or caught only at 2^-53; the f64 tier's names; bhava's 28 call sites; a quiet-NaN gate. The full
  run takes 200–235 s, `--quick` 36–37 s.
- **`src/crf32.cyr`**: `_bhv64_cr_exp`, `_log`, `_sin` and `_cos` quieted a signaling-NaN argument (`x + x`), which
  gives glibc 2.44's bits on all three targets. Cost: about +0.8 ns (exp) and +2.4 ns (sin) per call, the medians of
  ten interleaved A/B runs on this shared host. The re-pin to kimiya 2.0.2 (2026-12-09) retired these tests with the
  same bits, and the five f64 names became `#inline` forwarders, about 2–7 ns a call faster than at 9bfabfc
  (port-parity §5).
- **`scripts/oracle/libm_model.py`**, class F (1) on glibc 2.44: glibc misrounds 9 (FMA variant) / 8 (SSE2) of the
  5,907 class-C rows that model 2.1.0's calls, each by 1 ulp, with no flips, and 10 of the 18 binary32 midpoint
  arguments. The f64-tier rows with no 2.1.0 counterpart: 1 / 2 of 972. The exact lowerings: 0 of 1,862. 2.1.0's decay
  runs glibc `exp2` in a release build (LLVM rewrites `2.0f64.powf`) and `pow` at opt-level 0.
- **`scripts/oracle/spec_facts.py`** and its record **`spec_facts.txt`** (D17): 373 facts from `rustsrc.py`'s 25
  readers, 506,511 bytes. `gen.py`, `rustsrc.py` and `libm_model.py` read the spec through the record: on a copy without
  `rust-old/`, `gen.py --write` and `--check` give byte-identical files and digests, and the class F report is the same.
  `spec_facts.py --check` exits 0. `rustsrc.py` gained the inventories (the public surface, the tests, the benches,
  2.1.0's bench runs); its self-test has 194 checks.
- **`scripts/gen_f64.py`**, the f64 tier's generator (ADR 012 Decisions 3–6), with a type-aware check of the
  mixed-precision forms cyrius 6.7.18 compiles silently. `--self-test` (127 refused and 14 accepted forms; 253 and 33,
  with 62 refused and 20 accepted shared-file forms, since part 3b bite 2), `--check` (no tier module yet) and
  `--build` (both tiers and `[lib.dual]`, 0 warnings) pass. Its transform reproduces sharira's committed twins on
  every code and string line of 16 modules, and its check found a latent bug in sharira's suites (tests/gait.tcyr:365).
- **Compiler facts** (port-parity.md §9): of 18 mixed-precision forms in one probe only 3 warn, and no comparison
  with an f32 left operand warned in any probe; a CR with no LF after it hides the code after a `#` comment, a CRLF
  does not (`gen.py`'s docstring and the oracle README had said otherwise).
- **The docs:** the plan corrected in place (*corrected 2026-12-07*: §3's glibc calls and bhava's figures, the code
  lines 11,237 and M3 1,284, `src/<module>_shared.cyr`, §7's `--build` question settled); ADRs 008, 010 and 012;
  CLAUDE.md's float rules.
- **Open:**
  - the third review's findings, not yet fixed (a fix pass was stopped unverified; its partial scripts were never
    committed and were deleted on 2026-12-08):
    - `libm_model.py`'s tripwire misses an MPFR value cached across the two runs, one computed at import, and a
      `_call` bound before the swap (or `mpfr_ref.excess`), so "a bypass is refused where it happens" overclaims. The
      proposed fixes are a nudged rerun (every hook one ulp up) and counting at `mpfr_ref._m`. Its labels name the
      function MPFR computed, not always the bypassed row. Its self-test never checks that `_call` is restored, and
      pins only one of `MPFR_ROW`'s eight entries. (The README's count, 737, was corrected to 739 at part 2c.);
    - `gen_f64.py`: a 1,000-term chain, which cyrius compiles, ends in a RecursionError after minutes (cubic typing).
      A raw control byte is silently dropped by the transform. No self-test form pins the brackets fix, and three
      truth-rule mutants survive (`!` on a field, call or parenthesis; a builtin's result tested; `]` after `&&`);
    - `cr_verify.py`: the special section runs on the first target only, so the per-target claim for invalid
      operations rests on the review's measurement (all 133 identical on all three targets). A gated MPFR mismatch on
      an invalid-operation argument is printed as a non-gated NaN difference. 133 counts rows; there are 129 distinct
      arguments. ADR 010's "the one NaN-argument difference" holds on x86_64 only (aarch64 adds the quiet/signaling
      pow pairs);
  - pow and powf keep a negative NaN's sign for an odd-integer y, where glibc 2.44 clears it (2 of 116 and 2 of 113
    special cases), and an invalid operation on non-NaN arguments (log of a negative, sin or cos of ±∞, pow of a
    negative base with a non-integer exponent, and the binary32 forms) gives the positive default NaN where glibc on
    x86_64 gives the negative one (all 133 such special arguments, which `cr_verify.py` now reports on every run);
    reported, not gated (port-parity.md §5); an ADR 009 note if the maintainer wants one;
  - for `scripts/gates.sh` (part 3): `gen.py --write .` before `spec_facts.py --check .`, which runs
    `libm_model.py --report` (it needs the corpus and glibc); then `cr_verify.py --quick`, and `gen_f64.py`'s
    `--self-test`, `--check` and `--build`. Once `rust-old/` is gone `spec_facts.py --check` no longer runs, so
    nothing runs `libm_model.py --lowerings .` and `--report .`; whether they then run in the default mode (their
    refusals gating, glibc's values never gated) is the maintainer's call (plan §7).
- **Checks:** `gen.py --check` (7 files, 23,849 rows, 0 differences); `mpfr_ref.py --check` (6,897 rows, 0 failed);
  `rustsrc.py` (194 checks); `spec_facts.py --check` (0 differences); `libm_model.py --self-test` (739 checks),
  `--lowerings` and `--report`; `cr_verify.py` and `--quick` on three targets; `gen_f64.py --self-test`, `--check` and
  `--build`; `cyrius test tests/parity.tcyr` on ELF, `--bounds`, aarch64 and PE; `cyrius distlib --check`;
  `cyrius audit`.

**M0 part 2a, 2026-12-07** (the details and every measurement: [`port-parity.md`](port-parity.md)):
- **Survey first.** Independent inventories of 2.1.0's library code, kept as cross-checks of the generator: every float
  operation, typed, with its sites (clamp 193, abs 55, max 44, `is_finite` 43, …; 93 float casts; no float-to-`usize`
  cast); all 63 `const` items (25 public, not the plan's 27; no `static`); the spec reader's needs; and a 39-entry P1
  checklist of Rust 1.100's float semantics with exact expected bits. They corrected the plan's counts (now marked
  *corrected 2026-12-07* in the plan).
- **Step 4, P1** (`scripts/probes/p1_math.cyr`, `run.sh`): 435 facts pinned on ELF, aarch64 and PE. 6.7.18 differs
  from Rust in nine places (port-parity.md §1), each covered by a helper or a rule; one is a trap with no warning (an f32 compared with an f64
  literal reads its low 32 bits), now a CLAUDE.md rule.
- **Steps 5–6, the oracle core and the math layer:** `scripts/oracle/{golden,mpfr_ref,rustsrc,gen}.py`;
  `scripts/vendor_crmath.py` → `src/crmath_data.cyr` and `src/crmath.cyr` (kimiya 2.0.2's exp, ln, pow, sin, cos
  since the re-pin, 2.0.1's before; six tables of 46,792 B as `const` string literals and 264 B of scalars);
  `src/crf32.cyr` (binary32 expf, logf, powf with the midpoint tie-break; IEEE's signaling-NaN
  pow); `src/mathx.cyr` (47 Rust-semantics helpers at both precisions); `src/constants.cyr` (the 27 scalar consts and
  8 core constants, generated). `[lib]` holds these five files; `dist/bhava.cyr` is written by `cyrius distlib`.
- **Step 7, the harness:** `tests/parity.tcyr`, `parity_core.cyr`, `parity_const.cyr` (generated), `ulp.cyr`. 23,849
  golden rows (constants 50, math 23,781, midpoints 18; class A 15,966, B 986, C 6,897), all at 0 ulp on ELF,
  `--bounds`, aarch64 and PE.
- **Adversarial verification** (five independent verifiers, then a second round after the fixes): a fresh MPFR sweep
  of 39.8 million records per target, 0 mismatches; 47.4 million cases against an independent Rust-semantics model,
  0 mismatches, plus an exhaustive 2^32 sweep; a 128-case tamper suite on `gen.py --check`; 194 harness mutations.
  What they found and what was fixed: `--check` did not read the corpus on disk, compared generated files in text
  mode and depended on the host's MPFR release; the harness's exit code wrapped at 256, accepted class D rows,
  correction files and empty files, and never checked NaN bits; two `eprint` lengths wrote a NUL; `powf(sNaN, ±0)`
  gave 1 where IEEE and glibc give a quiet NaN. All fixed and re-verified.
- **ADRs 009–014** written, then reviewed by skeptics in three rounds and reconciled with each other and the plan in
  one sequential pass; the plan's facts corrected in place (marked *corrected 2026-12-07*). ADR 009 is a 34-row
  divergence register.
- **Three proposals await the maintainer** (plan header; ADRs 009, 012, 013): (a) a Rust test or bench of an item not
  carried is accounted for by its ADR 009 row (7 tests and 2 benches); (b) ADR 013 decision 9, no in-memory store and
  no busy timeout on patra 1.16.6; (c) ADR 012 Decision 3, generating each f64 twin with its module from M1a instead
  of at M12.
- **Checks:** `gen.py --check` (7 files, 23,849 rows, 0 differences); `mpfr_ref.py --check` (6,897 rows, 0 failed);
  `vendor_crmath.py --check`; `cyrius test` on ELF, `--bounds`, aarch64 and PE; `bash scripts/probes/run.sh`;
  `cyrius build src/main.cyr` warning-free; `cyrius distlib --check`; `cyrius deps --locked`; `cyrius audit` exit 0;
  `scripts/litlen.py` clean.

**M0 part 1, 2026-12-07:**
- **Step 0:**
  - **The start gate (D18) is met.** sharira's port completed as 2.1.0 (2026-12-05) and 2.1.1 (2026-12-06), both
    tiers at once; no 2.0.0 tag exists. Every dependency's Cyrius release is tagged: jantu 2.0.1, bodh 2.0.1,
    sangha 2.0.1, sharira 2.1.1, jivanu 2.0.2, mastishk 2.0.1, tanmatra 2.0.2.
  - 2.1.0 is tagged (`de03300`) and is crates.io's newest bhava (published 2026-12-05).
  - crates.io lists four reverse dependencies, each on a Rust release of a crate that has since ported or moved on:
    **hoosh** 1.3.0 (`^2.0.0`, optional, `sentiment`), **dhvani** 1.1.0 (`^2`, optional), **agnosai** 1.1.0 (`^2`),
    **kiran** 1.0.0 (`^2.0`, optional).
  - The `Cargo.lock` untracking was committed in `41d283e`.
  - The benchmark record (170 benches, 2026-12-04T19:42:37Z, `46e5849-dirty`, code identical to the `2.1.0` tag) is
    the Rust column of [`docs/benchmarks-rust-v-cyrius.md`](../benchmarks-rust-v-cyrius.md).
  - The zugot recipe (`marketplace/bhava.cyml`) still names 2.0.0 as a `rust-crate`. Moving it to 2.1.0 is the
    maintainer's (D19).
- **Step 1:**
  - `cargo clean` removed the 5.8 GB `target/` first, so the scaffold did not move it.
  - `cyrius port .` moved the crate into `rust-old/`: sources, tests, benches, the example, `Cargo.toml` and
    `Cargo.lock`, `Makefile`, `deny.toml`, `codecov.yml`, `rust-toolchain.toml` and `bench-history.csv`. It wrote
    `rust-old/LINES_OF_SOURCE.txt` (33,903: every `.rs` line under `src/`, unit tests and comments included). It
    moves with a plain rename, so nothing was staged.
  - Moved by hand into `rust-old/`: the Rust CI and release workflows (`rust-old/.github/workflows/`, restored from
    `HEAD`, since the scaffold overwrote them in place), `scripts/bench-history.sh`, `scripts/version-bump.sh`,
    `BENCHMARKS.md` and `docs/guides/testing.md`.
  - `rust-old/Cargo.lock` stays ignored: nothing builds the crate.
- **Step 2:** the scaffold overwrote what cyrius issue `2026-11-08-cyrius-port-clobbers-project-docs-and-omits-bench`
  describes (`CLAUDE.md`, the roadmap, both workflows), and wrote its own ADR index, template, architecture index,
  `state.md` and getting-started guide. The repairs:
  - `CLAUDE.md` rewritten as this repo's process with the Cyrius rule translations (plan §5 step 2), the f32
    conventions, the generated f64 tier, the toolchain facts at the pin, and the stdlib-at-the-pin rule;
  - the roadmap rewritten for 3.x (plan §12): the port's milestones and 3.0.0 criteria, 2.1.0's breaking deferrals
    folded into 3.0.0, its model backlog at 3.2.x, its future features kept as written under 3.3 onward;
  - the ADR index lists 001–008 under bhava's three-digit names; the template follows CLAUDE.md's ADR format;
  - the architecture index names `overview.md` and `math.md` (2.1.0's, rewritten at M11);
  - the scaffold's Cyrius CI and release workflows kept. They gain `test --bounds`, `deps --locked`, `audit` and the
    reference checks with `scripts/gates.sh` at M0 part 3;
  - the scaffold stubs documented, so `cyrius audit` passes (the issue's item 4);
  - the getting-started guide and `docs/examples/.gitkeep` removed (not scaffolded empty: the migration guide and
    the example land at M11); a port notice added to the README; `CONTRIBUTING.md` rewritten for the Cyrius workflow;
  - `.gitignore` rewritten for Cyrius: `/build/`, `/tests/golden/` (D2), `__pycache__`, `rust-old/target/` and
    `Cargo.lock`;
  - README, CHANGELOG, `overview.md` and `math.md` were not touched by the scaffold.
  - ADR 008 written.
- **Step 3:** `cyrius.cyml` has:
  - `version = "${file:VERSION}"`, the repository, and `dce = true`;
  - `[deps] stdlib` string, fmt, alloc, str, syscalls, io (the scaffold's `vec` and `args` dropped; the list grows as
    modules land);
  - the seven siblings as optional `[deps.<name>]` by tag, each behind its Rust feature name (D5), none resolved
    without its feature;
  - `bench` in `[test] stdlib` (the issue's item 3).

  `[lib]` is added when the first module lands (M1a); `[lib.store]` at M9; the bridge-only bundles and `[lib.full]`
  at M10; `[lib.f64]` and `[lib.dual]` at M12.
- **The §10 ledger, re-checked against upstream (the maintainer's rule of 2026-12-07):** every cyrius issue the
  ledger cites is still open at 6.7.18. Four gaps are resolved upstream but not in the pin, so they keep their
  stand-ins and are not filed:
  - **L1** ganita 1.3.0 (2026-12-07) adds an opt-in correctly rounded tier; 6.7.18 vendors ganita 1.2.15, so
    kimiya's set stays vendored.
  - **L6** sakshi 2.6.0 (2026-12-07) adds `sakshi_span_enter_at(level, …)`; 6.7.18 vendors sakshi 2.5.10.
  - **L7** bayan 1.11.2 (2026-12-07) adds `JSON_OPT_KEEP_DUPLICATES` and refuses invalid UTF-8 and raw control bytes
    in strings; 6.7.18 vendors bayan 1.11.1.
  - **L9** (first half) patra 1.17.0 (2026-12-07) refuses an over-length `STR` literal instead of comparing its
    255-byte prefix; 6.7.18 vendors patra 1.16.6.
- **Checks:**
  - `cyrius deps` locks 25 stdlib files; `cyrius deps --locked` agrees.
  - `cyrius build` produces 16,384 bytes after DCE, and the binary prints `bhava ready`.
  - `cyrius test` (2 of 2), `cyrius test --bounds` and `cyrius bench` run.
  - `cyrius vet` and `cyrius doc --check` are clean.
  - `cyrius audit` exits 0: fmt, lint, docs, tests and bench.

## Toolchain

- **Cyrius pin**: `6.7.24` (in `cyrius.cyml [package].cyrius`), from 6.7.18 at 3.2.0 (2026-12-26). Its vendored stdlib
  libraries: bayan 1.11.7, sakshi 2.7.1, patra 1.17.3, ganita 1.5.1. A newer upstream release is not used until the pin
  moves ([`dependency-watch.md`](dependency-watch.md)).
- **Reference tooling**: Python 3 (stdlib) plus MPFR 4.2.2 (`libmpfr.so.6`) through ctypes, and glibc's libm (2.44
  here) through ctypes in `libm_model.py` only, measured and never gated. No Rust. The Unicode data is UCD 18.0.0
  (Rust 1.100's), committed as extracts in `scripts/oracle/ucd/`.

## Source

- **Rust spec:** 33,903 lines in `rust-old/src/`, of which 11,237 are library code; frozen and read as text, with what
  the tooling reads recorded in `scripts/oracle/spec_facts.txt` (D17).
- **Cyrius port (3.2.2):** 85 files and 31,782 lines in `src/` (the f32 tier's modules, their `_shared.cyr` and
  generated `_data.cyr` files, and the shared math, text, time, JSON and owned-data layers; the vendored primitives,
  printer and Unicode tables are gone since 3.2.0), and the f64 tier's 42 generated twins in `src/f64/` (20,705
  lines). Surface parity carries 1,398 items of 58 modules (24 not carried, ADR 009).

## Tests

At 3.2.2 (2027-01-01): 345,496 f32 golden rows and 165,698 f64 rows, every one at 0 ulp on x86_64 ELF, PE
and aarch64; 54 suites and their 44 f64 twins (98 corpus runs, every function executed: 1,988 of 1,988); the Rust test
ledger at 1,479 of 1,487 ported and 8 attributed; 43 bench files and 36 f64 twins, every criterion bench with a figure
in both tiers' columns of `docs/benchmarks-rust-v-cyrius.md` (re-recorded after the audit); 13 probes on three targets,
49 checks.

## Dependencies

- **stdlib** (6.7.24, `[deps]`): its vendored bayan 1.11.7, sakshi 2.7.1 and log, ganita 1.5.1 (the correctly rounded
  exp, ln, pow, sin and cos of ADR 010, which bhava vendored from kimiya up to 3.1.3), float_text, unicode and sort,
  and patra 1.17.3 for `[lib.store]`.
- **optional** (D5, D8), each behind its bridge's bundle: jantu 2.2.0 (`instinct`; `[deps.jantu64]` for
  `instinct64`), bodh 2.1.0 (`psychology`), sangha 2.0.3 (`sociology`), sharira 2.2.0 (`physiology`;
  `[deps.sharira64]` for `physiology64`), jivanu 2.1.0 (`microbiology`), mastishk 2.1.0 (`neuroscience`) and
  tanmatra 2.2.0 (`atomic_time`). All are vendored into `lib/` with the stdlib leaves they include and locked by commit
  in `cyrius.lock` (P12); a plain build takes none of them.
- **vendored, not a dependency:** nothing since 3.2.0.
- **test stdlib**: assert, bench, overflow, thread.

## Consumers

- **agnosai** (Cyrius) fills its `agnosai_personality_score` from bhava since its 2.7.0 (2026-12-19); its 2.9.1 pins
  bhava 3.1.3.
- **secureyeoman** 0.5.5 (Rust) uses crates.io `bhava = "2.1"` and stays on 2.x until its own port (D19).
- **hoosh** 3.0.2 (Cyrius) is the named sentiment consumer; its tree carries only svara's scalar bridge today.
- **joshua**: no local repo.

## Next

**M1a part 1 is done (2026-12-10):** `src/error.cyr`, `src/text.cyr` and `src/fmtf.cyr` (vendored, `UPSTREAM(L34)`)
are in `[lib]`; the corpus has 5 modules and 28,505 rows, all ok; `tests/error.tcyr` passes on the three targets.
`scripts/surface_parity.py` and `scripts/rust_test_ledger.py`, which the gate requires from M1a, read the spec through
its recorded facts; each module joins their `PORTED` lists when its part lands.

**M1a part 2 is done (2026-12-10):** `src/logging.cyr` (BHAVA_LOG's grammar, ADR 009 row 10's As-built note); the
corpus has 6 modules and 28,820 rows; `tests/logging.tcyr`, the fuzz harness and `tests/logging.bcyr` pass.

**M1a part 3 is done (2026-12-10):** `src/types.cyr`, the first tier module (ADR 009 rows 37–38); the corpus has 7
modules and 30,551 rows; the ledger counts 43 of 1,487 tests ported, 4 later (types.rs's serde tests, with
`json.cyr`), 1 attributed.

**M1a part 4 is done (2026-12-10), and with it M1a's code:** `src/curves.cyr` (ADR 009 row 8 closed: no kind switch);
the corpus has 8 modules and 33,158 rows, all ok; the ledger counts 58 of 1,487 tests ported, 6 later (the serde tests
of types.rs and curves.rs, with `json.cyr`), 1 attributed; surface parity carries 55 items of M1a's 4 modules, 8 JSON
names later. `libm_model.py --report` measures module rows now (`MODULE_MODELS`): glibc's `exp` matches the
reference on all 2,548 class-C `curves` rows, so 2.1.0's curves already gave these bits. Not yet run for M1a's end: the by-hand milestone sweeps (`-D P5_ALL`, `p6_drift.py --check --all`) and the
range-edge sweep the gate still skips (each M1a grid already holds its bounds and their neighbours).

**M1b part 1 is done (2026-12-10):** `src/ucd.cyr` (gen.py's, hex text in string literals; about 23 KB in every
binary) and `text.cyr`'s decoder, properties and lowercase (ADR 009 row 15 closed: lossy). The corpus has 9 modules
and 40,462 rows; `ucd.tsv` sweeps every scalar value (P5's M1b half: all equal to `text_ref.py`), about 21 s under
qemu aarch64.

**M1b part 2 is done (2026-12-10):** `{:.N}` in `text.cyr` and `src/time.cyr` (ADR 009 row 16 closed). The corpus
has 10 modules and 151,794 rows (`time.tsv` alone 107,864, 20 MB, generated, never committed); gen.py takes about
7 s. **Open for the maintainer:** whether a leap second after a second other than :59, which chrono's type can hold
(`with_nanosecond`) and `BhvTime` cannot, gets an ADR 009 row (ADR 014 Time 1; 2.1.0 never makes one). Next: part 3,
`json.cyr` (bayan, the pre-pass, the f32 midpoint reader, form 2's big integers; ADR 011) with M1a's JSON codecs and
6 serde tests and P4's exhaustive binary32 round trip; part 4, `owned.cyr` (ADR 009 row 14); then M2, traits.

**M1b part 3 is done (2026-12-10):** `src/json.cyr` (ADR 011's As-built note: the `i32` reader, `usize` past i64
left to plan §8's M3 rule, the whole-document UTF-8 check) and M1a's JSON codecs, so M1a's Rust tests are all
accounted for (64 ported, 1 attributed). The corpus has 11 modules and 162,816 rows. **Binary size:** bayan includes
`lib/unicode`'s casefold, category and normalization tables as string literals, which DCE keeps at the pin (cyrius's
open literal-retention issue), so every binary linking bhava grows from about 103 KB to 484 KB. **P4's exhaustive
round trip** (by hand, measured, not pinned; x86_64 ELF, 8 range slices, about 8 min): every positive finite nonzero
binary32 (2,139,095,039) written by `_bhv_jw_num` and read back by `_bhv_num_from_json` gives its own bits, 0
misreads, 0x15AE43FD included (ADR 011 Decision 3's expectation; `port-parity.md` §14.11).

**M1b part 4 is done (2026-12-10), and with it M1b:** `owned.cyr`'s arrays, arenas, scratch pool and
`_bhv_sort_stable` (ADR 009 row 14 closed: NaN keys last in either direction). The corpus has 12 modules and 177,480
rows. Of M1b's exit grid (plan §7) all is in but P7's text rows on `ucd.cyr` and `text.cyr`, which P7's by-hand
record takes (`p7_cost.py --record`, on this host and the pi); `tests/text.bcyr` measures the same paths meanwhile.
Still open from M1a and M1b's ends: the range-edge sweep the gate skips. (The by-hand sweeps, `-D P5_ALL` and
`p6_drift.py --check --all`, were run at M4's end.)

**M2 part 1 is done (2026-12-10):** the traits enums as `BHV_TRAIT_*` members, their methods, Display and JSON,
`TraitValue`, `normalized` / `from_normalized`, and the descriptions table generated from the new recorded fact
`rustsrc.trait_descriptions`. 13 modules and 179,354 rows; 44 of traits' 105 tests and 3 of its 17 benches (6 ns
each).

**M2 part 2 is done (2026-12-10):** `PersonalityProfile` (its levels packed in one word, ADR 001's Cyrius form; its
texts owned as lossy UTF-8, ADR 009 row 3), its float methods, `compose_prompt` and its JSON both ways. 193,922 rows;
151 Rust tests ported; 14 of traits' bench twins. Text writers now copy a word at a time (`_bhv_copy_bytes`). Open:
the JSON layer's open costs 11.4 µs for a profile's 380-byte document (`serde/personality_deserialize` 14.1 µs against
Rust's 1.28), the bayan parse and the pre-pass; a json.cyr review for later. Next: part 3, the profile's Markdown both
ways (`to_markdown`, `from_markdown` with Rust's `lines`, `trim` and `split('|')`) and OCEAN, which completes M2 and
agnosai's surface.

**M2 part 3 is done (2026-12-10), and with it M2:** the profile's Markdown both ways (`from_markdown` returns `Ok(1)`
for Some, `Ok(0)` for None; `text.cyr` gains `_bhv_trim` and a word-at-a-time `_bhv_byte_index`), the two parsers,
`OceanScores` with its JSON, `to_ocean`, `profile_from_ocean`, entropy and extremity. 196,002 rows (traits 18,522);
traits/mod.rs's 105 tests all ported (170 in the ledger); M2's 17 bench twins and the two `serde/personality` ones;
surface parity carries every M2 module, `traits/mod.rs`'s re-exports included. Open: `from_normalized` costs 23 ns a
call (its `round` and `as i8` through the shims), most of `ocean/from_ocean`'s 634 ns and of `personality/blend`'s
530 (Rust 61.8 and 107), a candidate for the mathx review with the JSON layer's open cost above. Next: M3, mood.

**M3 part 1 is done (2026-12-10):** `Emotion`, `MoodState` and `MoodVector` (`src/mood_shared.cyr`, `src/mood.cyr`).
205,052 rows (mood 9,050); 202 Rust tests ported (32 of mood's 144), 118 later; 5 of mood's 23 bench twins
(`intensity` 30 ns, `blend` 33, `decay` 23, `dominant_emotion` 17, `nudge` 16; Rust 6.15, 7.21, 5.62, 3.53, 1.66, the
gap Cyrius's call cost on short bodies). M3's parts follow the Rust files: part 2 brings sharira's field-address
generator (`scripts/oracle/layout.py`, `layout_data.cyr`, its layout test), since a record that owns a `Vec`
(`MoodTrigger`'s responses, `EmotionalState`'s causes, the history's ring, the memory bank) holds a `BhvArray` field
whose address Cyrius gives only through a generated helper (`&p.f` is refused); then `MoodTrigger` and
`EmotionalState` with its `_at` clocks. Parts 3 and 4: the history, memory and Plutchik; the baselines, contagion,
damping and the prompt.

**M3 part 2 is done (2026-12-10):** the field-address helpers and `MoodTrigger`. `scripts/oracle/layout.py` writes
`src/layout.cyr` (the f32 tier's helpers, a tier module whose offsets are `sizeof` sums, so `gen_f64.py`'s renaming
makes the f64 twin's) and `src/layout_shared_data.cyr` (the shared structs', byte offsets), last in `[lib]`; a suite
that reaches a helper includes all of `[lib]`. ADR 015 records the form and awaits the maintainer: it departs from
sharira's two-model form, which would have needed special cases in bhava's `gen_f64.py`. 205,202 rows; 204 Rust tests
ported, 116 later. Next: part 3, `EmotionalState` (its causes as a record array of `BhvActiveCause`, each owning an
id and an emotion array; the `_at` clocks, with `stimulate` and `apply_trigger` tested by structure, ADR 014 Time 6;
`apply_decay`'s f64 island; `classify`; the JSON with RFC 3339 time and `serde(default)` causes).

**M3 part 3 is done (2026-12-10):** `EmotionalState` and `ActiveCause`. 207,371 rows (mood 11,369, P4's secureyeoman
documents in all three forms among them); 246 Rust tests ported, 74 later; 10 of mood's 23 bench twins
(`apply_decay` 334 ns against Rust's 50.8, most of it the correctly rounded binary64 pow, P7's floor; `stimulate`
1.77 µs and `apply_trigger` 1.83 µs read the wall clock, as Rust's 1.85 and 1.45 do). The wall-clock forms have no
golden rows and are tested by structure (ADR 014 Time 6). Next: part 4, `MoodSnapshot` and `MoodHistory`
(with `snapshot`), the memory bank and Plutchik's compounds; then part 5, the baselines, contagion, damping and the
mood prompt, which ends M3.

**M3 part 4 is done (2026-12-10):** the history, the snapshot and Plutchik's compounds. 210,892 rows (mood 14,890);
273 Rust tests ported, 47 later; 14 of mood's 23 bench twins. **Open for the maintainer:** ADR 009 row 39, the rule
plan §8 asked M3 to choose for a `usize`: the port reads the i64 word unsigned (−1 is `usize::MAX`; comparisons with a
capacity unsigned; JSON over the whole u64 range), exact for every value, where sharira and jantu saturate and bodh
refuses. M3 now runs to part 6: part 5 the memory bank (its eviction by `total_cmp`'s minimum and its congruent recall,
a stable sort on `total_cmp`), contagion and damping; part 6 the baselines and the mood prompt.

**M3 part 5 is done (2026-12-10):** the memory bank, contagion and damping. 213,887 rows (mood 17,885); 294 Rust tests
ported, 26 later; 17 of mood's 23 bench twins. `recall_congruent`'s `total_cmp` sort would place a NaN score by its
sign bit, which x86 and aarch64 set differently, so the port puts NaN scores last (ADR 009 row 14's rule, its as-built
note). Next: part 6, the baselines (`AdaptiveBaseline`, `derive_mood_baseline`, `emotion_amplifier`,
`mood_trait_influence`) and the mood prompt (`compose_mood_prompt`, `mood_tone_guide`, `action_tendency`), which ends
M3.

**M3 is done (2026-12-10):** the baselines, `AdaptiveBaseline`, the mood prompt
and `ActionTendency`, the first data enum (a kind and its intensity, ADR 009 row 6; serde's externally tagged JSON).
220,195 rows (mood 24,193); 320 Rust tests ported, none waiting; all 23 of mood's bench twins. **Still open for the
maintainer:** ADR 009 row 39 (a `usize` read as its unsigned i64 word) and ADR 015 (the generated field-address
helpers). Next: M4, identity and language (`archetype`, `spirit`, `presets`, `sentiment`, `monitor`, `ai`; plan §7).

**M4 part 1 is done (2026-12-10):** `archetype`, wholly precision-free and so one shared file. 222,304 rows
(archetype 2,109); 365 Rust tests ported, none waiting; 7 of M4's 27 bench twins. A module that adds a struct needs its
file in every suite, bench and harness that includes `src/layout_shared_data.cyr`. **The fuzz harness had a hole since
M3 part 2:** the later mood readers ran only on inputs the MoodVector reader accepted (14 of 50,000, none accepted by
them). It is closed, with a check that every reader accepts something; no bug was behind it. Next: part 2, `spirit` and
`presets`, then `sentiment` (its keyword tables generated), `monitor` and `ai`.

**M4 part 2 is done (2026-12-10):** `spirit` (a tier module) and `presets` (shared: a profile and an identity hold no
float). 223,022 rows (spirit 702, presets 16); 407 Rust tests ported, none waiting; 11 of M4's 27 bench twins.

**M4 part 3 is done (2026-12-10):** `sentiment`. Its recorded const facts held every table, so it needed no new fact.
226,106 rows (sentiment 3,084); 477 Rust tests ported, none waiting; 19 of M4's 27 bench twins. The analyzers take
their lowercased text from the scratch pool, so a harness that counts live blocks primes the pool first. Next: part 4,
`monitor` (the streaming buffer over `analyze_with_config`) and `ai`'s prompt composition, which ends M4.

**M4 is done (2026-12-10):** `monitor` and `ai`. 227,271 rows (monitor 551, ai 614);
515 Rust tests ported, none waiting; all 27 of M4's bench twins. ADR 009 row 17 is decided for `ai` and `monitor`: each
wall-clock function has an `_at` form; `appraisal`'s follows at M5. 2.1.0's doc example of `SentimentMonitor` (`no_run`)
asserts a joy that its own calls never give; the ported example checks what they do. The by-hand sweeps, due at each
milestone's end and not run at M1's to M3's, pass: `-D P5_ALL` (390 lines, equal to its reference on three targets) and
`p6_drift.py --check --all`. The range-edge sweep (plan §7) is still to write for every module since M1a.

**M5 part 1 is done (2026-12-10):** `relationship` and `appraisal`. 231,101 rows
(relationship 1,417, appraisal 2,413); 567 Rust tests ported, none waiting; 4 of M5's 19 bench twins. P6-11's
relationship session runs on the library (`Relationship::decay_session`) and ends on P6-11's bits: at the default rate
tick 9,854 is the last to change a value, 9,855 the first to change none. ADR 009 row 17 is closed. The `Option<String>` codecs moved to `json.cyr` and the pair-list
codecs take their enum's names.

**M5 part 2 is done (2026-12-10):** `stress` and `regulation`. 233,023 rows (stress 1,091,
regulation 831); 590 Rust tests ported, none waiting. 2.1.0 has no bench for either; `tests/stress.bcyr` times both
(Cyrius-only). P6-09.01's thousand ticks run on the library and equal P6's own model at every tick. `StressState`'s
codec reads the documents secureyeoman saves, as serde writes them and as JavaScript rewrites them (P4).
`RegulationStrategy` is the second data enum (ADR 009 row 6); a `RegulatedMood` keeps a gap at the front of its history,
so a full one costs 90 ns a call, not 1,160.

**M5 part 3 is done (2026-12-10):** `growth` and `rhythm`. 236,594 rows (growth 593, rhythm
2,978); 635 Rust tests ported, none waiting; 8 of M5's 19 bench twins. P6's growth sessions (P6-11.03 to .05) run on the
library and shift at its recorded ticks with its recorded pressures; its ultradian and seasonal sessions, and 2,400
hours of its biorhythm (6,006 steps), equal P6's own model at every step. That is the last of the plan's P6 rows for
M5. `libm_model.py` measures `rhythm`'s class-C rows too, a row of several outputs by its worst: glibc 2.44's sines and
cosines change none of the 2,366, so 2.1.0's rhythms already gave these bits.

**M5 part 4 is done (2026-12-10):** `microexpr` and `affective`. 241,630 rows (microexpr
3,909, affective 1,127); 668 Rust tests ported, none waiting; 12 of M5's 19 bench twins. Neither module allocates.
glibc 2.44's `logf` puts one of `snapshot_granularity`'s 320 rows 1 ulp off the reference, and none of the metrics' 240.
Kuppens' inertia and the entropy are held to their closed forms (plan §6.2).

**M5 part 5 is done (2026-12-10):** `proximity` and `reasoning`. 247,032 rows (proximity
3,966, reasoning 1,436); 704 Rust tests ported, none waiting; 15 of M5's 19 bench twins. A `ProximityHit` the system
gives borrows its rule's tag and trigger (ADR 009 row 3), so evaluating allocates nothing. glibc 2.44's `expf` changes
none of the 3,512 class-C proximity rows. `_bhv_jr_mood_trigger`, the trigger's node reader, is split out of its
document reader.

**M5 is done (2026-12-10):** `eq` and `display_rules`. 252,040 rows (eq 2,570,
display_rules 2,438); 750 Rust tests ported, none waiting; all 232 of M5's tests and 19 of its bench twins.
`DisplayRule` is the last data enum (ADR 009 row 6). `_bhv_mood_distance` (mood.cyr) is the one distance behind
`suppression_gap`, the affective metrics' variability and `cultural_distortion`. The by-hand sweeps due at a milestone's
end pass: `-D P5_ALL` (390 lines, equal to its reference on three targets) and `p6_drift.py --check --all` (493 lines of
163 cases as recorded). The range-edge sweep (plan §7) is still to write for every module since M1a; from M5 on the
golden grids hold most thresholds with their neighbours.

**M6 part 1 is done (2026-12-10):** `energy` and `circadian`. 258,170 rows (energy 2,478,
circadian 3,652); 798 Rust tests ported, none waiting; 48 of M6's 195 tests and 6 of its 20 bench twins. The exit grid's
48 hours of alertness by the minute is `series::alertness` in circadian.tsv; P6-08's drain and ramp sessions run on the
library as class-T rows (`session::…` in energy.tsv). A trajectory's floats are measured against glibc's model like a
class-C row's (`libm_model.py`): a module whose model calls `T32.exp`, `T64.cos` and the like needs its `MODULE_MODELS`
entry before the gate.

**M6 part 2 is done (2026-12-10):** `flow` and `salience`. 263,192 rows (flow 2,552,
salience 2,470); 852 Rust tests ported, none waiting; 102 of M6's 195 tests and 9 of its 20 bench twins. `filter_salient`
is the first module on `_bhv_sort_stable`'s float keys (ADR 009 row 14); it holds one scratch slot while the sort takes
another, so a suite that counts live blocks warms two first. `_bhv_sort_idx_at` and `_bhv_sort_keys_at` (owned.cyr) type
a scratch buffer's two halves.

**M6 part 3 is done (2026-12-10):** `actr` and `preference`. 266,974 rows (actr 2,411,
preference 1,371); 899 Rust tests ported, none waiting; 149 of M6's 195 tests and 13 of its 20 bench twins. The exit
grid's ACT-R activations (class C) and preference learning (class T) are in. Both stores follow the memory bank (owned
tags, a usize's word for the capacity, the new record made before anything is evicted). `_bhv_own_same` (owned.cyr)
compares two of the caller's texts, `_bhv_jr_code` (json.cyr) turns a node reader's 1, 0 or -1 into an error's code, and
`_bhv_bytes_eq` no longer compares a short text byte by byte. ADR 009 row 34 has no divergence left (row 39's word).

**M6 is done (2026-12-10):** `active_hours` and `environment`. 273,096 rows
(active_hours 1,970, environment 4,150, signal_tick 2); 947 Rust tests ported, none waiting, and 4 attributed: of M6's
200, 197 ported and 3 attributed to ADR 009 row 29 (the deprecated `apply_environment`), as is one of its 20 benches.
`tests/golden/signal_tick.tsv` is the exit grid's `signal_tick`: five modules ticked together on P6-12.01's plan, 4,320
values bit for bit (P6 numbers two MoodStates the other way round, so the hashes differ and the values do not). The
by-hand sweeps due at a milestone's end pass: `-D P5_ALL` (390 lines, equal to its reference on three targets) and
`p6_drift.py --check --all` (493 lines of 163 cases as recorded). The range-edge sweep (plan §7) is still to write for
every module since M1a.

**M7 part 1 is done (2026-12-10):** `belief`, 279,898 rows (belief 6,802); 1,023 Rust tests ported, none waiting; 76 of
M7's 140 tests and 12 of its 21 bench twins. The exit grid's world-model updates and insight checks are in, and P6's
conviction row (P6-11.11). The parity harness's text builder grew to 16 KiB for a system's JSON, and a row's texts now
live in one buffer that each row starts again: PE's bump heap (`lib/alloc_windows.cyr`) is 16 MiB and maps every `alloc`
past it on its own, which belief's rows reached (the library allocates from the freelist alone). When `/tmp` is full,
cyrius's dependency check fails every bundle build of the gate with errno 122: run it with `TMPDIR` in `build/tmp`.

**M7 part 2 is done (2026-12-11), and M7 with it:** `intuition` and `aesthetic`, 289,681 rows (intuition 6,839,
aesthetic 2,944); 1,087 Rust tests ported, none waiting; M7's 140 tests and 21 bench twins are all in, with its exit
grid: the world-model updates, the insight checks, the crystallization sessions and P6's conviction rows. A synthesis'
rows are two: each signal's three numbers (class C, all floats, which `libm_model.py` requires) and, in
`synthesize_intuition::labels` (class A), its tag and sources. Under glibc's model none of intuition's rows moves. The
by-hand sweeps due at a milestone's end pass: `-D P5_ALL` (390 lines, equal to its reference on three targets) and
`p6_drift.py --check --all` (493 lines of 163 cases as recorded). The gate's first run failed one check on aarch64, M5's
`display_rules` suite comparing two moods stimulated apart on the real clock, which a stall of some 13 µs between them
tells apart; it now compares a mood with its copy, as Rust's test does. With `bhv_time_now` made to stall at irregular
calls (30 µs to 80 ms, in a scratch copy), no other check of the 40 suites depends on the clock.

**M8 is done (2026-12-11), in one part:** `zodiac`, 293,452 rows (zodiac 3,771); 1,183 Rust
tests ported, none waiting; its 93 tests, 3 doc examples and 6 bench twins are all in. The exit grid is every sign ×
modality × element, and the charts manifested whole. 2.1.0 sorts aspects by strength; between whole signs every aspect
is exact, so each strength is 1 and the order is the planets' own, and the port finds the kind from how many signs apart
two planets are (`angular_separation` of all 144 pairs, and 294 charts' aspects, are rows). The by-hand sweeps due at a
milestone's end pass: `-D P5_ALL` (390 lines, equal to its reference on three targets) and `p6_drift.py --check --all`
(493 lines of 163 cases as recorded). The range-edge sweep (plan §7) is still to write for every module since M1a.

**M9 is done (2026-12-11), in one part:** the store trait in the core and `BhvPatraStore` in
the first bundle beside it, `[lib.store]`. 293,453 rows (the new error code is the one added; storage has no formulas);
1,200 Rust tests ported and 5 attributed, none waiting. ADR 013's decision 9 was accepted on 2026-12-11, and its "As
built" holds what M9 decided. `tests/patra_store.tcyr` runs on scratch files under `build/`, on four threads for the
concurrent appends; `thread` joined `[test]`'s stdlib leaves for it (four files in `lib/`). What an append costs grows
with every snapshot in the store (12.2 ms with 100, 19.2 ms with 10,000: no index, ADR 013), and nothing removes old ones
before 3.3. patra 1.17.1 came out the same day with a fix for a lost INSERT after a rollback, which bhava's calls could
reach at the pin's 1.16.6; it is stood in for (L39), and `dependency-watch.md` lists what can't be. `cyrius distlib
--all` writes both bundles and then exits 1, because it compiles `dist/bhava-store.cyr` without the core; run `--check`
after it. The by-hand sweeps due at a milestone's end pass: `-D P5_ALL` (390 lines, equal to its reference on three
targets) and `p6_drift.py --check --all` (493 lines of 163 cases as recorded). The range-edge sweep (plan §7) is still
to write for every module since M1a. **Still open for the maintainer:** ADR 009 row 39, ADR 015, and plan §6.2's
proposal on items not carried, which 5 attributed tests rest on.

**M10 part 1 is done (2026-12-11):** the instinct bridge, `compat`, on jantu 2.0.2, 298,617
rows (compat 5,164); 1,263 Rust tests ported, none waiting; 48 of M10's 208 unit tests and 15 of its 74 doc examples
(2.1.0 has no bench of it). It sets up what the other six need: `tests/parity_bridges.tcyr` replays the bridges' rows
(`_par_is_bridge` in `tests/parity_core.cyr` lists their modules, so each is replayed by exactly one harness),
`tests/bridges.fcyr` fuzzes them, the gate's `consumer` builds and runs `dist/bhava-<feature>.cyr` on the three targets,
and `gen_f64.py` reads each sibling's bundle for its types and takes jantu's and sharira's f64 names. A trap the rows
found: in a Cyrius `match`, `A | B => {` is the arm of the two patterns' bitwise or (`0 | 1` is 1's alone), with no
diagnostic; `gen_f64.py --check` refuses it, and it is not filed upstream.

**M10 part 2 is done (2026-12-11):** the psychology bridge on bodh 2.0.2, 305,349 rows
(psychology 6,732); 1,309 Rust tests ported, 5 attributed, 173 not yet due; 80 of M10's 208 unit tests, 29 of its 74
doc examples and 4 of its 26 benches. A bridge's fallible call into a binary64 sibling is unwrapped by
`_bhv64_ok_or(t, v, other)` (`src/mathx.cyr`), since a tier module may not read a float out of a word.
`bhv_trait_reliability` is in `psychology_shared.cyr`, one function for both tiers (ADR 012 Decision 7), so its tests are
`tests/psychology_shared.tcyr`'s. `gen_f64.py --build` compiles the f64 twin of each bridge whose sibling is binary64
alone, read from `cyrius.cyml`'s `[features]`; the next five bridges but `physiology` get it with no further work.
**Still open for the maintainer:** as at M9.

**M10 part 3 is done (2026-12-11):** the sociology bridge on sangha 2.0.2, 310,388 rows
(sociology 5,039); 1,352 Rust tests ported, 5 attributed, 130 not yet due; 111 of M10's 208 unit tests, 41 of its 74
doc examples and 8 of its 26 benches. ADR 009 row 11 is closed (a method that is no `BHV_AGGREGATION_*` member gives
the mean), rows 25 and 35 are as built, and two rows are new: 40, counts of 2^63 or more, which sangha 2.0.2 refuses
and bhava answers as 2.1.0 does, and 41, a pair listed twice in `clustering_coefficient` counted by its first
listing. sangha's `ln` in 2.1.0 was the libm crate's, so `libm_model.py --report` counts social loafing's class-C rows
as not measured, as it does psychology's. **Still open for the maintainer:** as at M9.

**M10 part 4 is done (2026-12-11):** the physiology bridge on sharira 2.1.2, 316,822 rows
(physiology 6,434); 1,394 Rust tests ported, 5 attributed, 88 not yet due; 142 of M10's 208 unit tests, 52 of its 74
doc examples and 12 of its 26 benches. Its exponentials and logarithms are bhava's own, glibc's in 2.1.0, so
`libm_model.py` measures its class-C rows by rerunning `physiology_rows` under glibc (MODULE_MODELS): 3 of its 3,117
differ from the reference by 1 ulp (two `stress_from_violation` rows, one `pain_intensity`), class F (1). sharira has
bhava's two tiers; bhava vendors its f32 bundle alone, so the twin was checked by hand on sharira's
`dist/sharira-f64.cyr` (ADR 012 Decision 7, as built). **Still open for the maintainer:** as at M9.

**M10 part 5 is done (2026-12-11):** the microbiology bridge on jivanu 2.0.3, 321,187
rows (microbiology 4,365); 1,427 Rust tests ported, 5 attributed, 55 not yet due; 165 of M10's 208 unit tests, 62 of
its 74 doc examples and 16 of its 26 benches. jivanu 1.1.0, which 2.1.0 built, has the formulas jivanu 2.0.3 ports and
took its `pow` from std, so `libm_model.py` measures this module under glibc too (MODULE_MODELS). **Still open for the
maintainer:** as at M9.

**M10 part 6 is done (2026-12-11):** the atomic_time bridge on tanmatra 2.1.0, 327,376
rows (atomic_time 6,189); 1,452 Rust tests ported, 5 attributed, 30 not yet due; 186 of M10's 208 unit tests, 66 of
its 74 doc examples and 20 of its 26 benches. ADR 009 row 27 is closed: bhava writes and reads serde's forms of
tanmatra's two types itself. The module is binary64 throughout, an f64 island like `curves`, and has no tracing spans,
as 2.1.0's has none. **Still open for the maintainer:** as at M9.

**M10 part 7 is done (2026-12-11):** the neuroscience bridge on mastishk 2.0.2, 338,582
rows (neuroscience 11,206); 1,479 Rust tests ported, 8 attributed, 0 not yet due; all of M10's tests, doc examples and
benches ported or attributed (`apply_brain_state`'s two tests, doc example and bench to ADR 009 row 29). Left in M10:
part 7b, the class F (3) measurement of ADR 009 row 24 (a Python model of mastishk 1.3.0's binary32 path from a brain
state to its effect, against 2.0.2's binary64, every flip of bhava's outputs listed, nothing gated); then `[lib.full]`
and the milestone's two sweeps. **Still open for the maintainer:** as at M9.

**M10 part 7b is done (2026-12-11):** class F (3), `scripts/oracle/f3_neuroscience.py`
(`port-parity.md` §14.15). Over 20,026 states, 11 of the effect's 28 fields can differ, and bhava's 14 outputs differ
in 27,091 of 280,364, by at most 1.19e-07, with no flip. The binary64 model agrees with mastishk 2.0.2's 252 rows of
the methods it transcribes (`--xcheck`, by hand: it reads a mastishk checkout). The gate runs `--check` against
`scripts/oracle/f3_neuroscience.expected`, which `--record` rewrites after review.

**M10 is done (2026-12-11).** Its last part adds `[lib.full]` (`dist/bhava-full.cyr`):
[lib]'s files, then `[lib.store]`'s and the seven bridges', in cyrius.cyml's order, which `gen_f64.py --check` holds.
The gate builds it with every feature after the siblings' bundles and patra's and runs it on the three targets; it is
the one build allowed the static-data advisory, and at 751,568 bytes on x86_64 ELF it does not print it. The sweeps due
at a milestone's end pass: `-D P5_ALL` (390 lines, equal to its reference on three targets) and `p6_drift.py --check
--all` (493 lines of 163 cases as recorded, 408 s). 338,582 rows; every one of 2.1.0's 1,487 tests is ported (1,479) or
attributed (8, plan §6.2's proposal); every public item is carried or recorded as not carried. The range-edge sweep
(plan §7) is still to write for every module since M1a. **Still open for the maintainer:** ADR 009 row 39, ADR 015,
and plan §6.2's proposal on items not carried, which 8 attributed tests rest on. Next: M11, the 3.0.0 release of the
f32 tier (plan §7: `examples/npc_personality.rs`, the `serde` bench group, the ledger at 1,487 of 1,487, the release
checks).

**M11 part 1 is done (2026-12-11):** 2.1.0's example as
`docs/examples/npc_personality.cyr`, its output as `docs/examples/npc_personality.expected` (gen.py's, from the models:
nothing of 2.1.0 is run), held byte for byte by the gate on the three targets; and the `serde` group's last four
twins, so the bench record has 168 twins and 2 attributed of 170. Left for 3.0.0 (roadmap, "3.0.0 criteria"): the
docs (`docs/guides/migration-3.0.md`; README, the usage guide and the architecture overview rewritten for Cyrius), the
class F (1) report in ADR 012, `VERSION` 3.0.0 and the release's CHANGELOG section. Outside this repository: agnosai's
`agnosai_personality_score` filled against bhava, and the zugot recipe (`marketplace/bhava.cyml`), each the
maintainer's to schedule. **Still open for the maintainer:** as at M10.

**M11 part 2 is done (2026-12-11):** `docs/guides/migration-3.0.md`, and README.md,
`docs/guides/usage.md` and `docs/architecture/overview.md` rewritten for the Cyrius library. Their Cyrius samples are
held by the gate (`scripts/doc_samples.py`: three programs, built warning-free with the store bundle and run to exit
0). Left for 3.0.0: the class F (1) report in ADR 012, `VERSION` 3.0.0, the release's CHANGELOG section and the
roadmap's 3.0.0 criteria ticked against the gate.

**M11 is done (2026-12-11): 3.0.0.** `VERSION` 3.0.0 and the CHANGELOG's 3.0.0 section;
class F (1) in ADR 012 ("What 3.0.0 changes from 2.1.0's bits": 9 of 5,907 modelled 2.1.0 calls and 7 of 24,276
module results differ, each by 1 ulp, no flips); SECURITY.md and the threat model for the Cyrius library; the fuzz
harnesses name every reader (six were missing: TraitGroup, TraitLevel, Balanced11, ExponentialDecay, TimeContext on
raw bytes, SimulationClock). The roadmap's 3.0.0 criteria hold but one: **agnosai's `agnosai_personality_score` is
still to fill**, in agnosai's repository (`src/orchestrator/scoring.cyr:268`), the maintainer's to schedule *(filled in
agnosai 2.7.0, 2026-12-19)*. Also the maintainer's: the tag, and the zugot recipe's move to the Cyrius bundle (D19).
**Still open for the maintainer:** ADR 009 row 39 (usize representation), ADR 015 (field-address helpers),
plan §6.2's proposal (the 8 attributed tests and 2 attributed benches); the range-edge sweep (plan §7) is unwritten.

**M12 part 1 is done (2026-12-12):** the f64 tier's twins, generated by `gen_f64.py`: 40
module twins in `src/f64/`, 40 suites, 35 benches and 1 fuzz harness in `tests/f64/`, every one passing warning-free.
Deferred (`TWINS_DEFERRED`): compat, until jantu 2.1.0 ships its f64 tier (jantu's M8; a sibling release, the
maintainer's to schedule), and physiology, until sharira's f64 bundle is vendored with the f64 bridge bundles. M12's
plan from here: (2) gen.py's module models take the tier as a parameter and write the f64 tier's golden rows, which
the parity harnesses replay; (3) `[lib.f64]`, `[lib.dual]`, the f64 bridge bundles and their features, and ADR 012
Decision 8's open question (an f64 store and full bundle); (4) class F (2) in `docs/guides/precision.md`, and 3.1.0.

**M12 part 2 is done (2026-12-12):** jantu re-pinned to 2.1.0; jantu's and sharira's f64
bundles vendored as `[deps.jantu64]` / `[deps.sharira64]` (features `instinct64`, `physiology64`); compat's and
physiology's twins generated (all 42); the f64 bundles generated into `cyrius.cyml` by `gen_f64.py` (`[lib.f64]`,
`[lib.dual]`, the seven `<bridge>64`, `[lib.store64]`, `[lib.full64]`), each built and run by the gate on the three
targets. **For the maintainer:** the f64 store and full bundles settle ADR 012 Decision 8's open question as built;
confirm or drop them. Next: part 3, gen.py's models by tier and the f64 golden rows (jantu 2.1.0 split its parity
harness into a shared part and a tier part that `gen_f64.py` transforms, a pattern to follow); part 4, class F (2) and
3.1.0. While cyrius 6.7.19 is the maintainer's work in progress, the gate runs on 6.7.18 through
`CYRIUS_HOME=$PWD/build/cyhome-6.7.18` (its `bin` and `lib` link `~/.cyrius/versions/6.7.18`).

**M12 part 3a is done (2026-12-12):** the parity harness is split into
`tests/parity_shared.cyr`, `tests/parity_tier.cyr` (transformed by `gen_f64.py` into `tests/f64/parity_tier.cyr`) and
the f32 driver; the f64 driver `tests/f64/parity.tcyr` is generated. gen.py's `MODULES64` writes
`tests/golden/f64/<module>.tsv`: types and curves so far, 4,326 rows at 0 ulp. Next bites, each a group of builders
taking the tier: 3b traits; 3c mood; 3d archetype, spirit, presets, sentiment, monitor, ai; 3e M5's modules; 3f M6's;
3g belief, intuition, aesthetic, zodiac; 3h the bridges (with their harness split). Then part 4: class F (2) and 3.1.0.

**M12 part 3b is done (2026-12-12):** gen.py's `TIER` (binary32 by default; `at_tier(T64)`
while a module's f64 rows are built) and the traits and mood builders converted: 47,041 f64 rows at 0 ulp, every f32
golden file unchanged. Converting a builder: `T32` → `TIER` (an f64 island keeps `T64`), JSON numbers read and written
at `TIER.width`, `total_cmp` keys by `total_key(TIER, x)`, epsilon `TIER.eps`, literals `lit32` (now `TIER.lit`); a
dispatcher's direct `g` test through `_par_kind_g`. Next: 3c archetype, spirit, presets, sentiment, monitor, ai.

**M12 part 3c is done (2026-12-12):** every core tier module's builder reads `TIER`; the
f64 harness replays 35 modules, 120,298 rows at 0 ulp; every f32 golden file and the class F (1) report unchanged. Next:
part 3d, the seven bridges (their builders, and `tests/parity_bridges.tcyr` split as the core harness was); then part 4.

**M12 part 3d is done (2026-12-12): the f64 corpus is complete.** The bridge harness split
and its f64 twin; the seven bridge builders read `TIER`: 45,129 f64 bridge rows at 0 ulp, on jantu 2.1.0's and sharira's
f64 tiers. In all, 165,427 f64 rows (core 120,298, bridges 45,129) beside the f32 tier's 338,582. Left for 3.1.0
(part 4): class F (2), the f64 tier against the f32 tier, in `docs/guides/precision.md` (with P6's f64 tie flips);
the README and migration guide's 3.1.0 sections; `VERSION` 3.1.0.

**M12 is done (2026-12-12, uncommitted at this writing): 3.1.0.** Class F (2) by `scripts/oracle/f2_tiers.py` (74,823
paired rows; 62 flips, 60 of them values past binary32's range) and `docs/guides/precision.md`; the README's and the
migration guide's 3.1.0 sections; `VERSION` 3.1.0. **Open for 3.1.x:** probe P6's library half
(`scripts/probes/p6_drift.cyr`, both tiers on three targets), its figures still the model's (the maintainer,
2026-12-12: ship, follow up). **For the maintainer:** the tag; the f64 store and full bundles (ADR 012 Decision 8, as
built); ADR 009 row 39, ADR 015, plan §6.2's proposal; agnosai's personality score and the zugot recipe, outside this
repository.

**3.2.2 (2027-01-01, released): a mood at a time.** joshua's port needs a mood to within one
unit in the last place at any tick, which `apply_decay` can't give: it counts whole microseconds.
`bhv_mood_vector_fade` is new in both tiers (ADR 017), with `_bhv64_share_after`, `_bhv64_fade` and `_bhv_fade` in
`src/mathx.cyr`. The model takes integer roots where the library takes a series; the corpus has 2,336 rows more. joshua's
filing of it, in `docs/development/issues/`, is resolved by this. **For the maintainer:** the zugot recipe.

**3.2.1 is prepared (2027-01-01, uncommitted at this writing): two results rounded once.** salai's port found that a blend
all the way is not the other mood and that opposites are not 0.0. Both functions are their formula's exact value now, in
both tiers (ADR 016; ADR 009 row 43): `_bhv_mix` and `_bhv_cosine_share` in `src/mathx.cyr`, with the f64 twins
beside them. The model computes the exact values another way, the `math` module has 4,819 rows more, and P6's model and
record follow (`--record --all`, 1,135 s). The full gate ran on this host, a busy one, in 3,326 s: 186 of its 187
steps passed, on three targets where they have them. The other was the Rust-test ledger, whose line numbers the new
tests had moved; it is regenerated and its check passes. **For the maintainer:** the commit, without the three entries
under `docs/development/issues/` that joshua's port filed beside it, the tag 3.2.1 and the zugot recipe.

**3.2.0 is prepared (2026-12-26, uncommitted at this writing): cyrius 6.7.24.** The pin moves from 6.7.18, and the code
bhava carried in the stdlib's place goes: `src/crmath.cyr`, `crmath_data.cyr`, `fmtf.cyr` and `ucd.cyr`, the vendor
scripts, the stable sort, the exact remainder, most of the cast shims, the JSON pre-pass and its number index. What
stays bhava's own, and why, is in the ledger (plan §10): the RFC 3339 reader and writer, the allocation hook, the id
check before patra's. JSON reads a repeated key as 2.1.0 does (ADR 009 row 19), and 512 levels of nesting, 128 before
(row 20). The siblings and patra are at the tags of [`dependency-watch.md`](dependency-watch.md). Every probe was run
again and re-recorded; [`port-parity.md`](port-parity.md) §16 has what changed and what was run by hand. The scripts
that read the toolchain's own rules follow it: `p12_names.py` (its `TOOLCHAIN` and a refused second `#else`),
`p9_bundles.py` (static data is `.data` and `.bss`), `cr_verify.py`, `layout.py` (`offsetof`), `gen_f64.py`. The full
gate passed on the release's tree on this host (2,024 s), and in an Ubuntu 26.04 container (wine 10.0, 2,957 s) before
the last corrections (the regulation history closes its gap with `memmove`, since the two ranges overlap; its test reads
all 256 entries; some wording). **For the maintainer:** the commit, with the new files under `lib/` and
`scripts/probes/`, the tag 3.2.0 and the zugot recipe. **Left:** from the lines below, a trim for the scratch pool,
`from_ocean`'s `round` rewrite, the length tables; P7's cost record on a quiet host.

**3.1.3 is released (2026-12-13, 43e92fe): the store's document size limit.** The maintainer's
decision (2026-12-13): the limit applies to the store and the import only, 16 MiB by default and settable per store,
and a save past it is refused too. `BhvPatraStore` gains `max_document` (`bhv_patra_store_set_max_document`,
`bhv_patra_store_max_document`, `BHV_PATRA_MAX_DOCUMENT_DEFAULT`); a load past it answers `BHV_ERR_STORAGE` ("a
document past the store's size limit"), a snapshot list skips one, the import counts one unreadable (ADR 009 row 42;
tests/patra_store.tcyr, both tiers). The threat model, the migration guide, the roadmap's 3.1.3 section, the plan's
row, `VERSION` 3.1.3, the bundles. The full gate passed on the release's tree (1a4f4df and these files, 2,201 s, every step
exiting 0). **For the maintainer:** the commit, the tag 3.1.3 and the zugot recipe. **Left:** a trim for the scratch pool, `from_ocean`'s `round` rewrite, the length tables.

**P(-1) step 5, external research (2026-12-13; released in 3.1.3).** Done in the session, not by agents:
the models the modules name checked against their sources, each candidate against the code. The roadmap's 3.2.x
section gains a list: ACT-R's fan effect (`spread_activation` ignores the source's link count) and sentiment's VADER
heuristics (exclamation, capitals, dampeners, a contrastive "but") as behavior changes for 3.2.x; ACT-R's retrieval
probability and latency and OCC's ten missing types as append-only additions; Gross's antecedent families left to the
consumer. Docs only. **Open:** the deferred length tables; the maintainer's three decisions.

**3.1.2 is released (2026-12-13, 1a4f4df): the P(-1) audit.** `VERSION` 3.1.2, the
CHANGELOG's `[3.1.2]`, the roadmap's 3.1.2 section (and its 3.0.x line on the audit), the plan's tracking row, README
and the migration guide's `tag`, the bundles' version lines. No library change since 07b0202. The full gate passed on
the release's tree (07b0202 and these files, 2,096 s, every step exiting 0). **For the maintainer:** the commit and the
tag 3.1.2, and the zugot recipe, outside this repository. **Next:** P(-1) step 5,
external research; the maintainer's three decisions.

**P(-1) audit, post-review benchmarks (2026-12-13, 07b0202).** The bench record's Cyrius figures,
both tiers, re-recorded at b329143: the minimum of three runs pinned to CPU 10 at load 1.6–2.1, every bench in each
round; 181 rows changed, the f64 column filled (archetype and presets, shared, marked so; the two benches 2.1.0 has
and the port does not carry, ADR 009 row 29, marked in both columns), patra_store's disk-bound rows kept from M9.
Every large move is one of the audit's bites (`beliefs_of_kind_iterate` 650 → 133 ns, `owned/push_1000` 77.2 →
38.7 µs). **Open:** the full gate before the patch release; the roadmap's next steps (P(-1) step 5, external research;
the deferred generated length tables); for the maintainer, a document size limit, a trim for the scratch pool,
`from_ocean`'s `round` rewrite.

**P(-1) audit, bite 3e (2026-12-13, b329143).** `_bhv_name_at` scans past each name in place;
a preset's identity texts are copied without the lossy reading's check (`_bhv_own_known`,
`_bhv_identity_content_set_known`; tests/presets.tcyr checks every one is UTF-8); `compute_affective_metrics` and its
autocorrelation walk the history ring with a wrapping slot. No bit moves. Interleaved A/B against d4169b0, two runs:
`sign_profile` −33 to −35%, `get_preset` −15 to −18%, `compute_metrics_50` −8 to −13%; `template_apply`, back on its
own code after a first form added a call, within placement. This ends the performance findings that keep every bit;
`from_ocean`'s `round` rewrite stays the maintainer's call. **Open:** the bench tables and the f64 column re-recorded
on a quiet host; generated length tables for the name lists, the presets' profile texts and the templates (a generator
change, deferred); the full gate before the patch release.

**P(-1) audit, bite 3d (2026-12-13, d4169b0; the full gate passed at it, 2,390 s).** `MoodVector::set`, `sanitize_dim`, contagion's
and salience's clamps write `_bhv_clamp`'s two comparisons in place; `Normalized01::new` and `Balanced11::new` return a
value in range first; flow's and appraisal's `clamp_or` sites call only out of range; `compatibility` folds both
profiles in one loop (`_bhv_cosine_of` is the cosine's end, `_bhv_profile_all_kinds` gone). No bit moves. Interleaved
A/B against 578a368 on a host at load 12–30: `balanced11_new` −50%, `normalized01_new` −33%, `compatibility` −44%,
`salience/classify` −29%, `check_conditions` −14% (f64 −27%), `contagion` −13%, `nudge` −20%, one way in most
rounds; some untouched mood rows a few ns slower (placement). **Open:** static text re-measured (presets, templates, `_bhv_name_at`), affective's ring lookups;
the tables and the f64 column re-recorded on a quiet host; a full gate before the patch release.

**P(-1) audit, bite 3c (2026-12-13, 578a368).** The stable sort's comparison is written in its
merge (two calls a comparison before; tests/owned.tcyr now holds the merge to a stable insertion sort over 400
arrays, and an unstable mutant fails it), and `apply_decay` reads the active causes once. No bit moves. Interleaved
A/B against 1353849 on a loaded host, read by round: `sort_64` −30% (7 of 7), `top_preferences` −14% (7 of 7),
`salience/filter_100` −4 to −9% (7 of 7), `apply_decay` −12% in f32 (7 of 7) and not established in f64. **Open:**
clamp layers on values in range, static text re-measured, affective's ring lookups, contagion, compatibility; the
tables and the f64 column re-recorded on a quiet host.

**P(-1) audit, bite 3b (2026-12-13, 1353849).** The belief, activation and preference stores'
scans (finds, evictions, decays, coherence, kind and shadow queries, the models, the sorts' key passes, the JSON
writers, the drops) read the record array's address once and step a typed pointer, three calls a record fewer; scans
that can grow the array keep the accessor. No bit moves. Interleaved A/B against d9a519c (seven rounds on a loaded
host; docs/benchmarks-rust-v-cyrius.md): `beliefs_of_kind` −73%, `shadow_beliefs_query` −61%, `coherence_256` −54%,
`rehearse_100` −23% (f64 −36%), `reinforce_100` −12% (f64 −23%); no row slower. **Open:** the sort's two calls per
comparison, `apply_decay`'s causes, clamp layers on values in range, static text re-measured, affective's ring
lookups, contagion, compatibility; the tables and the f64 column re-recorded on a quiet host.

**P(-1) audit, bite 3a (2026-12-13, d9a519c).** The first performance findings, none moving a
bit (every parity row the same): the array layer's and the JSON arena's copies go a word at a time, and the cast shims
are `#inline`. Interleaved A/B against 518d5c5 (five rounds; docs/benchmarks-rust-v-cyrius.md, its last section):
`owned/push_1000` −50%, `record_interaction` −26%, `keyword_dense` −21%, `build_personality_metadata` −19%,
`top_preferences` −14%, `reinforce_100` −11%; f64 `damped_step` +16%, a placement effect (it calls neither). Found:
`#inline` on the generated layout helpers does nothing, since they come after every caller (ADR 015's order) and a
call is inlined only after the definition (probe); placing them first is a layout change, open. **Open:** the
findings left (accessors re-resolved per element, the sort's two calls per comparison, `apply_decay`'s causes, clamp
layers on values in range, static text re-measured, affective's ring lookups, contagion, compatibility), the module
tables and the f64 column re-recorded; for the maintainer, `from_ocean`'s `round` rewrite.

**P(-1) audit, bite 2 (2026-12-13, 518d5c5).** The JSON reader's freelist arena now stops at
its stated ceiling: after a try at 96 times the text it took 192 times, and now takes 128 times plus 64 KiB
(`_bhv_json_arena_next`, tests/json.tcyr). Three tests pin invariants that golden rows do not hold, each checked
against a mutant: `compose_system_prompt`'s all-Balanced test against 2.1.0's empty-disposition test (tests/ai.tcyr,
every trait at every level), intuition's sources in SignalSource::ALL's order (tests/intuition.tcyr), actr's inline
spreading against a stored self-link (tests/actr.tcyr). The threat model's rows say what is enforced: the JSON
reader's memory bound, the readers that clamp or cap only where 2.1.0's do (the mood vector, the memory bank, the
history, the preference, activation and belief stores), and causes and strategies read whole. **Open:** the
performance findings (A/B on a quiet host) and the f64 bench column; for the maintainer, a document size limit
(store loads, the import), a trim for the scratch pool, `from_ocean`'s `round` rewrite.

**P(-1) audit, bite 1 (2026-12-13, 030e2aa).** Four read-only reviewers: input surfaces, owned
data, performance, module logic against 2.1.0 (no deviation found). Fixed, each with a regression test that fails on
3.1.1: three removals by a record's own name (use after free), the memory bank's mood and preference's time read
after the container changed, `blend` over its input (leak), a history of capacity 0 (SIGFPE), and the store saving a
document a non-member enum field cut short. Documented: lent proximity hits are read only, three inputs that may not
lie in what the call grows. **Open from the reviews:** the performance findings (array copies, per-element accessor
calls, `#inline` on the generated layout helpers, the sort, clamp layers; A/B on a quiet host), three tests that pin
invariants (`compose_system_prompt`'s Balanced test, intuition's source order, actr's inline spreading), the JSON
reader's arena (up to about 100 bytes per input byte, three tries; the threat model's rows), and for the maintainer:
a document size limit, a trim for the scratch pool, `from_ocean`'s `round` rewrite.

**3.1.1 is released (2026-12-13, b153ee2): P6 on the library.** `docs/guides/precision.md`, ADR 012
("What f32 costs", Decision 10's class F (2) note), port-parity.md §14 and §14.13 (the library half, its two copies,
what it leaves), §15, the roadmap (a 3.1.1 section) and the plan (P6's row, §5, a 3.1.1 tracking row) now give P6's
figures as the library's; `gates.sh`'s P6 comment names the library half. `VERSION` 3.1.1. No library change.
**For the maintainer:** the tag 3.1.1 and the zugot recipe, outside this repository. **Next:** a deep P(-1) audit,
when the maintainer starts it.

**P6's library half, bite 3 is done (2026-12-13, e4045dd): all 163 cases run on the library.**
P6-10.02 and .03 (the thresholds and bounds), P6-11 (relationship, growth through `apply_growth` on a copy, preference
decay and learning through the store, belief) and P6-12 (`signal_tick`): 170 quick lines on the three targets (run.sh)
and 305 under `-D P6_ALL` (by hand on the three), each the model's B32 and B64, so the record's figures are the
library's. Flow's effective thresholds, inline in `check_conditions`, are a probe copy beside damping's plan. No
library change. Next: the docs say measured on the library (`docs/guides/precision.md`, ADR 012's "What f32 costs",
port-parity.md §14.13, the roadmap), then 3.1.1.

**P6's library half, bite 2 is done (2026-12-13, ef8580c).** P6-06 to P6-09 and P6-10.01 on the
library (the rhythms, `apply_rhythms` fed back, circadian over every chronotype and offset, energy, stress, flow's
entry tick per build rate): 158 quick lines on the three targets (run.sh) and 283 under `-D P6_ALL` (by hand on the
three), each the model's B32 and B64. No library change. P6-10.02 and .03 (the thresholds and bounds, which read
growth, preference, relationship and belief too) move to bite 3 with P6-11 and P6-12; then the docs and 3.1.1.

**P6's library half, bite 1 is done (2026-12-13, 5b1f153).** `scripts/probes/p6_drift.cyr` (its
tier part `p6_drift_mod.cyr`, twinned by `gen_f64.py --file`) runs P6-01 to P6-05 on the library's two tiers and prints
the B32 and B64 tokens of P6's record, which `scripts/probes/p6_drift.py` extracts (digest checked): every value at
every frame equals the model's B32 and B64, bit for bit, in 142 quick lines on x86_64 ELF, aarch64 and PE (run.sh, 11 s)
and 250 under `-D P6_ALL` (by hand on all three: 44 s on ELF, 26 s under wine, 4 min 26 s under qemu-aarch64). The model now prints B-only tokens where its lines had only error
figures (P6-01's f64 factor and window hashes, P6-02's f64 state, P6-05's per-tier plan hashes, P6-11's learned
valences); the re-record added tokens to 145 of 493 lines and changed none. Damping's plan stays inline in `step`: a
`_bhv_damped_plan` helper cost `mood/damped_step` 6 ns of about 50 in five interleaved A/B rounds, so it was reverted,
and the probe reads a copy built from the library's primitives, which P6-04's sessions hold to `step`. Next: bite 2,
P6-06 to P6-10 (rhythm, circadian, energy, stress, flow, the thresholds and bounds); bite 3, P6-11 and P6-12, then
`docs/guides/precision.md`, ADR 012 and port-parity.md §14.13 say measured on the library, and 3.1.1.

**Handoff (2026-12-10): the next session starts M1a directly, lean** (one module per bite, written in the main
session: gen.py rows, the module, its tests and bench twin, one gate run, a short CHANGELOG and state line, then a
request to commit; no multi-agent verification rounds). Part 3c below is deferred, not resumed first.

**M0 part 3c is done (2026-12-10):** 14 new issues and 17 sections filed in cyrius, bayan, patra and ganita (the last
ones uncommitted in cyrius, patra and ganita at this writing); the `str_lower_unicode` overrun's private report is in
the gitignored `build/security/`, for security@agnosticos.org; `docs/development/issues/README.md`, plan §10's rows
L19–L33 and `scripts/upstream_ledger.py` (gated) record them.

Bite 3 is done and measured in the working tree, to be committed after the re-pin's commit, 5f6eddb (above). Then, in
order:

1. **M0 part 3c**, step 10: the upstream drafts, for cyrius and the stdlib only, and `scripts/upstream_ledger.py`. Among
   them: a cyrius request for the arithmetic warning on f32 comparisons (P1-04.40) and the silent forms of
   port-parity.md §9; L2, L3 and L4 with part 2c's numbers; bite 1's candidates (the struct-redefinition check that
   ignores an 8-byte field's kind, PE's sharing violations and patra's directory sync on PE, `#deprecated` / `#assert`
   printing their string raw); bite 2's: a build that rewrites `cyrius.lock`'s line for an edited `lib/` file outside
   its declared footprint (P12), and, optional, the preprocessor's flag table keyed by PP_HASH alone and a `var` after a
   top-level statement that makes a second storage (P12); `poison_sweep()`'s unbounded walk and `fl_alloc`'s unchecked
   quarantine fill (P3); bhava's measured cost for cyrius's two open DCE issues (P9). Bite 3's: chrono.cyr's RFC 3339
   before 1970 and its reader's departures, as addenda to L2's two issues with P4-06's measurements; `f64_parse_n`'s
   long exponent, an addendum to I/2026-11-17 with P4-01.48–.49's 1 MB tokens; bayan 1.11.1's refusal of form 2's
   integers past i64 (P4-01.29, P4-03), which bayan 1.11.2 reads (ADR 011 Decision 5), so a ledger note, not a filing;
   the stdlib's Unicode departures for L3's draft (the 21 lowercase and 323 N departures, the decoder's acceptances, and
   `str_lower_unicode`'s overrun with its condition: P5-03.10, .11); and P7's substrate costs (the 64-byte builder
   append and `strlen`, as addenda to cyrius's memcpy and strlen issues, and `clock_epoch_ns()` on hpet). Each after a
   duplicate check.
2. **M1a**, the foundation (plan §7): `types`, `curves`, errors and logging on the math layer.

*(Done at 3.2.0, 2026-12-26: port-parity.md §16.)* A toolchain pin move past 6.7.18 is scheduled. P12's `TOOLCHAIN` stop
and its re-arm procedure are part of it (port-parity.md §14.6): on the move, `p12_names.py --check` exits 2 and its
self-test fails until `TOOLCHAIN` is set to the new pin, which comes after its reading rules are re-measured at the new
tag and `scripts/p12_matrix.py`, run with the new release active, prints `matrix: ok` (review alone enforces those two).
The move also re-records P4's bayan lines and, after L3's review, P5's departures (§14.11, §14.12), and `-D P5_ALL` and
`p6_drift.py --check --all` run by hand on it.

Still open from part 2b (above): `libm_model.py`'s tripwire, `gen_f64.py`'s long flat chains (cubic typing), the
raw control byte its transform drops and its self-test gaps, and `cr_verify.py`'s per-target special section.
