# Issues — bhava

bhava's issues folder. What bhava raises in another repository is filed **in that repository** (its
`docs/development/issues/`), where its maintainers read it; this folder records where each request went (plan §10).
A draft waits here only until it is filed; `python3 -I -B scripts/upstream_ledger.py --check` fails on a draft here
that the plan's §10 ledger does not name.

## Filed at M0 part 3c (2026-12-09/10)

Before each filing the target was checked for the same ask: its open and archived issues and proposals by content,
its uncommitted files, its CHANGELOG and commits since the pinned tag, every sibling repository's pending drafts, and,
for the stdlib libraries cyrius folds in (bayan, patra, sakshi, ganita), their own latest releases and `main`, so
nothing already repaired and waiting for the next cyrius fold was filed. Each was reproduced on cyrius 6.7.18, or on
the folded library's latest release.

**Every request in this table is resolved upstream** (checked 2026-12-26, at the move to cyrius 6.7.24). The cyrius
files are in its `docs/development/issues/archived/` at the tag 6.7.24, each with the release that closed it (6.7.19 to
6.7.23); bayan's, patra's and ganita's are resolved in the releases 6.7.24 vendors (bayan 1.11.7, patra 1.17.3, ganita
1.5.1), each in that repository's archive folder. The plan's §10 says what each one changed in bhava.

| Kind | Filed in | Request |
|---|---|---|
| new issue | bayan `docs/development/issues/2026-12-09-json-number-past-f64-range-refuses-a-member-serde-skips.md` | Since 1.11.2 a number past binary64's range refuses the whole document even inside a member a serde reader skips (serde_json's ignore_integer / ignore_decimal / ignore_exponent check digits only). |
| new issue | cyrius `docs/development/issues/2026-12-09-a-second-else-or-an-elif-after-else-is-accepted-silently.md` | Report a second `#else` in one conditional, and an `#elif` after its `#else`, the way 6.6.20 reports a stray one. |
| new issue | cyrius `docs/development/issues/2026-12-09-an-included-files-kernel-shared-or-object-switches-the-build-output.md` | Refuse or warn on a top-level `kernel;`, `shared;` or `object;` that comes from an included file rather than the build's entry. |
| new issue | cyrius `docs/development/issues/2026-12-09-deprecated-and-assert-messages-print-control-bytes-raw.md` | Print a `#deprecated("…")` or `#assert …, "…"` message with its control bytes escaped, or refuse such a message at the directive. |
| new issue | cyrius `docs/development/issues/2026-12-09-deps-relocks-an-edited-lib-file-outside-the-footprint.md` | A resolve that owes a lock write (any named dep resolved, e.g. |
| new issue | cyrius `docs/development/issues/2026-12-09-f32-comparison-and-other-float-mixes-are-not-diagnosed.md` | Warn on an f32 comparison whose right operand is not an f32 (P1-04.40: `x < 0.5`, `x == 0.5`, `x < 1`, `x < n`, `x < d`), as kind 0 already does for an f64 left operand, with literal 0 exempt. |
| new issue | cyrius `docs/development/issues/2026-12-09-fl-alloc-refills-a-quarantined-block-without-checking-it.md` | In poison mode, check a recycled freelist block's quarantine fill before refilling it, and report a write after free (side 3, as `_poison_report` already does for bump blocks). |
| new issue | cyrius `docs/development/issues/2026-12-09-pe-a-file-another-descriptor-holds-open-cannot-be-renamed-or-unlinked.md` | Decision row 1: open files on Windows with FILE_SHARE_DELETE (dwShareMode 7, as Rust's std does), so a file another descriptor holds open can be renamed from and unlinked as on Linux. |
| new issue | cyrius `docs/development/issues/2026-12-09-pe-getenv-reads-an-empty-value-as-unset.md` | On Windows getenv reads an empty value as absent (Linux reads it as present and empty). |
| new issue | cyrius `docs/development/issues/2026-12-09-poison-sweep-walks-its-lists-without-a-bound.md` | Bound poison_sweep()'s two list walks by `_poison_nlisted` and `_poison_fl_n`, and report a list that does not end. |
| new issue | cyrius `docs/development/issues/2026-12-09-struct-redefinition-ignores-an-8-byte-fields-type.md` | Warn when a struct or union is redefined with only an 8-byte field's type changed (between i64, u64, f64 and a `*T`). |
| new issue | cyrius `docs/development/issues/2026-12-09-unicode-has-no-full-lowercase-properties-or-utf8-decoder.md` | lib/unicode: full lowercase (SpecialCasing's unconditional rows, Final_Sigma); |
| section | cyrius `docs/development/issues/2026-10-29-anuenue-dce-keeps-literals-of-dead-code.md` | Add bhava's cost to 'DCE keeps the string literals only dead code reads', and note two facts for the fix: the libraries' tables moved into literals, and identical literals are stored once across bundl… |
| section | cyrius `docs/development/issues/2026-11-02-memcpy-memset-byte-loops-dominate-frame-copies.md` | Add the first native-aarch64 measurement of the byte-loop memcpy (through str_builder_add_a), and ideally a native timing of the proposed unaligned 8-byte chunks, which the fix waits on. |
| section | cyrius `docs/development/issues/2026-11-08-small-struct-result-payload-read-as-address.md` | Add that a 16- or 24-byte struct in `Ok(..)` is not refused at 6.7.18. |
| section | cyrius `docs/development/issues/2026-11-09-an-attribute-before-a-var-attaches-to-the-next-fn.md` | Add the forms the issue lists as unreproduced: `#inline` before a `var` or `const` attaches to the next fn, which then warns '#inline ignored'; |
| section | cyrius `docs/development/issues/2026-11-09-chrono-dates-before-1970-silently-wrong.md` | Append P4-06 to the pre-1970 issue: the `iso8601` writer emits bytes outside 0-9 and NULs before 1970, and fails at year 10000. |
| section | cyrius `docs/development/issues/2026-11-11-f64-min-max-drop-nan-only-as-first-operand.md` | bhava's L16 addendum: Rust's `round` (half away from zero) and `is_infinite`, at both precisions. |
| section | cyrius `docs/development/issues/2026-11-11-no-stable-sort.md` | Add bhava's requirement: a stable sort whose result stays defined, and never goes out of bounds, when the comparator is not a total order (Rust's partial_cmp().unwrap_or(Equal) over NaN keys). |
| section | cyrius `docs/development/issues/2026-11-12-no-f32-decimal-parse.md` | Correct the f32-parse issue's severity line: serde_json's own text for the f32 0x15AE43FD, 7.038531e-26, reads back as 0x15AE43FE through f32_from(f64_parse_n), and an exhaustive sweep finds it to be… |
| section | cyrius `docs/development/issues/2026-11-14-chrono-rfc3339-has-no-fraction-or-offset.md` | Correct the RFC 3339 issue's premise. |
| section | cyrius `docs/development/issues/2026-11-15-closure-captured-f64-is-untyped-in-arithmetic.md` | Add that a captured f32 left of `*` multiplies the bit patterns as integers with no warning at all, where the issue's f64 case at least warns. |
| section | cyrius `docs/development/issues/2026-11-16-f64-truth-test-is-not-diagnosed.md` | Add the f32 forms and the expression forms, each silent and wrong on three targets: `if (x)` and `!x` on an f32 at −0.0; |
| section | cyrius `docs/development/issues/2026-11-16-guide-builtin-result-compare-note-is-stale.md` | Add that the IEEE compare holds only when a builtin's argument is a typed float. |
| section | cyrius `docs/development/issues/2026-12-03-fmt-float-buf-is-not-rusts-fixed-precision.md` | Add bhava as a consumer of Rust's {:.N}: 8 f32 sites in library text. |
| section | cyrius `docs/development/issues/2026-12-03-test-win-drops-the-tail-of-a-test-output.md` | Tell cyrius the PE output loss is not specific to `cyrius test --win`'s runner: a direct `wine prog.exe > file` run also lost its tail, with exit 0, under batch load. |
| section | cyrius `docs/development/issues/2026-12-07-cli-define-name-equals-value-is-silent.md` | Validate a `-D` value as `CYRIUS_DEFINES` and `[build] defines` already are, by running `_cfg_defines_ok`, and check that it is an identifier. |
| section | cyrius `docs/development/issues/2026-12-07-dce-keeps-globals-only-dead-fns-use.md` | Add bhava's measured cost to 'DCE keeps a global that only dead fns use', and say what the libraries did instead of the issue's workaround. |
| section | cyrius `docs/development/issues/2026-12-08-fl-alloc-and-vec-growth-have-no-failure-injection.md` | Public freelist accounting (per-class free-list lengths, a block's capacity, the live-list length) beside the fl_alloc failure hook the issue asks for, so a freelist owner's soak needs no private name… |
| new issue | ganita `docs/development/issues/2026-12-09-pow-cr-gives-1-for-a-signaling-nan.md` | ganita_f64_pow_cr returns 1 for pow(sNaN, ±0) and pow(+1, sNaN) (_gcr_pow_cases, crmath.cyr:1521–1523), where IEEE 754-2019 §9.2.1, glibc 2.44 and kimiya 2.0.2 give a quiet NaN. |
| new issue | patra `docs/development/issues/2026-12-09-str-value-holding-a-nul-matches-its-prefix.md` | A STR value holding a NUL, bound with its length, is stored but compared by strlen (`_streq_pl`, where.cyr:26–29). Also in it: the WAL slot's dedup list `patra_close` never frees, and the PE directory-sync comment. |

## Considered and not filed

| Verdict | Candidate | Target | Why |
|---|---|---|---|
| duplicate | CY-10 + G-BUILD-15 L13 | cyrius | `cyrius port` overwrites project docs, writes version 0.1.0, omits bench, and its --dry-run under-reports (items 1–5). — Open, with seen-again sections from pravash, ushma and soorat. |
| duplicate | CY-5b dce-roots | cyrius | bhava's measured cost for the rule that an `&f` in a dead fn keeps f alive. — The issue is open with no sections. |
| duplicate | CY-6 L11 | cyrius | `f32` as a generic type argument. — Open (jantu's, with sharira's section). |
| duplicate | CY-9 L17 | cyrius | Lint an `impl` of a trait declared in a sibling [lib] module. — Open, filed from yantra, no sections. |
| duplicate | CY-NC7 f32-fn-bits-operand | cyrius | An `# f32` fn's result, its bits in an i64, used as an operand compares bit patterns. — Open (soorat's). |
| duplicate | CY-NC8 other-P0-pins | cyrius | P0's other pins against open cyrius issues: #inline's limits, the field store of a struct call, &p.f's advice, exponent literals, duplicate-fn last-wins. — All five exist and are open (verified); |
| duplicate | G-PLAT-04 + patra-directory-sync-on-pe | patra | patra's _pt_sync_dir is a no-op on Windows: the O_DIRECTORY open succeeds, the flush of the read-only handle is -13, and the result is discarded, so a WAL's cre… — Conflict resolved: tooling said new-issue, libs said duplicate. |
| duplicate | G-PLAT-05 cyrius-dir-flush-pe | cyrius | cyrius: xfsync or fdatasync of a directory opened read-only gives -13 on Windows (Linux 0), and there is no portable directory flush. — Documented divergence (6.6.7), repeated in io.cyr and in the guide's Durability section. |
| duplicate | L12 str-builder-never-frees | cyrius | Free the outgrown builder buffer on grow. — Open, with pramana's and bodh's sections. |
| duplicate | M1b f64-parse-long-exponent | cyrius | Add P4-01.48–.49 to I/2026-11-17. — Lines 26–27 hold the same two 1 MB tokens with the same results (verified). |
| duplicate | P7 strlen | cyrius | Add P7-06.07 to the strlen alignment issue. — The issue is about per-offset cost. |
| duplicate | bayan lone-surrogate-in-unread-member | bayan | Accept a lone surrogate escape inside a member a serde reader skips. — pramana's, bijli's and soorat's addenda are already on that issue. |
| duplicate | bayan nesting-past-4096 | bayan | Read nesting deeper than 4,096 inside a member a serde reader skips. — JSON_MAX_DEPTH_CEILING is a deliberate stack guard; |
| duplicate | bayan parse-cost | bayan | bayan's tree parse costs about 28 ns a byte (P7-06.02). — CHANGELOG [1.11.2]: 12.4 → 9.7 µs on 191 B; |
| duplicate | patra tombstone-index-growth | patra | DELETE + INSERT of one id on an indexed table grows the file by one page every 32 saves. — Deferred in the roadmap until a delete-heavy consumer measures it. |
| duplicate | patra vacuum-gives-no-page-back | patra | VACUUM compacts index leaves but frees no page. — Deferred until a consumer needs the file to shrink. |
| low-impact-skip | CY-11 + G-BUILD-17 PP_HASH | cyrius | Key the preprocessor's flag table by name, not by PP_HASH alone. — One of the maintainer's four skips. |
| low-impact-skip | CY-12 + G-BUILD-18 var-second-storage | cyrius | Diagnose a `var` written in the build's entry after a top-level loop and named as an included file's global; — One of the maintainer's four skips. |
| low-impact-skip | CY-NC6 lone-CR | cyrius | Treat a lone CR as a line end, or warn on one. — Rust's line comments also end only at LF, no consumer hit it, and bhava's own texts are corrected. |
| low-impact-skip | G-BUILD-13 stats-aarch64 | cyrius | CYRIUS_STATS=1 prints nothing on an aarch64 build. — A diagnostic knob, not a wrong result. |
| low-impact-skip | G-BUILD-14 concurrent-disagree | cyrius | Six bayan-using P9 singles once failed with 'cyrius.lock and the pinned stdlib snapshot DISAGREE' under concurrent runs. — Unreproduced; |
| low-impact-skip | G-BUILD-16 L10-sharira-advisory | cyrius | sharira's draft: the large-static-data advisory counts initialized read-only tables (L10). — One of the maintainer's four skips. |
| low-impact-skip | NEW clock-vdso | cyrius | Read the clock through the vDSO where the clocksource has a user-space path (the aarch64 arch timer, a usable TSC), instead of the raw syscall in clock_epoch_ns… — Changed from the stdlib group's new-issue. |
| low-impact-skip | patra-L9 text-in-where | patra | A WHERE on a TEXT column that can match. — One of the maintainer's four skips. |
| not-a-defect | G-PLAT-07 pe-getenv-case | cyrius | getenv on PE finds a name in another letter case. — BHAVA_LOG's grammar handles it (M1a). |
| not-a-defect | P7 clock-epoch-ns-hpet | cyrius | clock_epoch_ns() costs 1.33 µs on this host's hpet clocksource. — cyrius measured libc's vDSO at 2,456 ns against the raw syscall's 2,277 ns on hpet (paired): the cost is the clocksource's. |
| not-a-defect | patra nested-begin-joins | patra | A dangling transaction is joined by the next patra_begin. — ADR 013 decision 5 rolls back on failure. |
| not-a-defect | patra no-busy-timeout | patra | A second handle's statement waits with no timeout on a held lock (2.1.0 gives up after 5 s). — It cannot reach 3.0 at the pin either way. |
| not-a-defect | patra page-slab-outside-poison-checks | patra | patra's page slab hides pre-poison buffers from fl_free's redzone checks. — A test-method fact: poison before patra_init. |
| reported privately | L3b str-lower-unicode-overrun | cyrius | a heap overrun in `str_lower_unicode` / `str_upper_unicode` on ill-formed UTF-8: reported through cyrius SECURITY.md (security@agnosticos.org), not as a public issue |
| resolved-upstream | L15 exact-fmod | ganita | An exact f64 fmod and rem_euclid (circadian.rs:145, atomic_time.rs:180). — Merged from the stdlib and libs groups (same verdict). |
| resolved-upstream | L8 tanmatra-simulation-clock | tanmatra | SimulationClock and TimeContext (2.1). — Added by the critic: no group listed plan §10 L8. |
| resolved-upstream | M1b shortest-float-digits | bayan | A shortest round-trip float printer in serde_json's and Display's layouts (the printer half of I/2026-11-13; — Merged: the libs group's 'bayan json rows' entry also listed the printer, with the same verdict; |
| resolved-upstream | bayan form2-integers-past-i64 | bayan | Read secureyeoman's form-2 integers past i64 (JavaScript's text for a widened binary32) as floats. — CHANGELOG [1.11.2] 'Integers past i64' (verified). |
| resolved-upstream | bayan json-rows-resolved | bayan | Plan §10's M1b bayan rows, other than the printer: raw control bytes, integers outside i64, -0, 1e400 as ±inf, no number span, the 128-level cap. — The printer is counted under 'M1b shortest-float-digits'. |
| resolved-upstream | bayan unicode-tables-in-every-binary | bayan | A program that includes bayan 1.11.1 carries its Unicode tables (390,272 B on ELF, 364,933 B of it strings). — CHANGELOG [1.11.2] '### Changed — markdown carries its own Unicode tables (ADR 0016)': a json-only program goes from 411,072 to 118,432 B. |
| resolved-upstream | bayan-L7 duplicates-and-utf8 | bayan | An opt-in that keeps duplicate keys, and refusal of invalid UTF-8 in strings. — The stand-ins (ADR 009 rows 15 and 19) stay until the pin moves *(it moved at 3.2.0, and they are gone)*. |
| resolved-upstream | ganita-L1 correctly-rounded-tier | ganita | A correctly rounded math tier. — Verified: CHANGELOG [1.3.0] '### Added — the correctly rounded tier (ADR 0006)', and [1.3.2] `_gcr_api_quiet`. |
| resolved-upstream | patra-L18 wal-path | patra | patra_open keeps each open's WAL path on the bump heap. — Verified: CHANGELOG [1.17.0] line ~156 ('kept its WAL path on the bump heap', test_open_close_keeps_nothing). |
| resolved-upstream | patra-L9 overlength-str-literal | patra | Refuse an over-length STR query literal. — bhava keeps its 255-byte id check (ADR 013 Decision 4). |
| resolved-upstream | sakshi-L6 span-level-check | sakshi | A level check in span_enter. — Verified: CHANGELOG [2.6.0] line 696 adds sakshi_span_enter_at and _exit_at, at src/span.cyr:178. |

## Reported to bhava

| Filed | By | Issue |
|---|---|---|
| 2027-01-01 | joshua 1.0.0 port (its K11) | [`2027-01-01-decay-loses-what-is-below-a-microsecond.md`](2027-01-01-decay-loses-what-is-below-a-microsecond.md): resolved in 3.2.2 by `bhv_mood_vector_fade` (ADR 017) |
| 2027-01-01 | joshua 1.0.0 port (its K20) | [`2027-01-01-a-relationship-is-looked-up-from-the-front.md`](2027-01-01-a-relationship-is-looked-up-from-the-front.md): open, a request. 1 µs among a hundred relationships |
