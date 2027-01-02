# `apply_decay` loses what is below a microsecond, at every call

**Status:** ✅ **RESOLVED** in 3.2.2 by a call beside it: `bhv_mood_vector_fade` and its f64 twin give the mood at an exact time ([ADR 017](../../adr/017-a-mood-at-a-time.md)). `apply_decay` keeps its microseconds, as 2.1.0 has them, so the repro still exits 1. Verified 2027-01-01 against bhava 3.2.0's `dist/bhava-f64.cyr` (cyrius 6.7.24, x86_64). The repro exits 1.
**Discovered:** 2027-01-01, by joshua's Rust → Cyrius port (probe P6, `joshua/docs/development/probes.md`).
**Reporter:** joshua 1.0.0 port (`joshua/docs/development/joshua-port-plan.md` §7, K11).
**Severity:** Low. It takes a caller that counts in nanoseconds and decays often, such as a game at 60 Hz.
**Affects:** 3.2.0 and before, both tiers (`bhv_emotional_state_apply_decay`, `bhv64_emotional_state_apply_decay`). 2.1.0 in Rust does the same.

## Summary

The time between two calls is cut down to whole microseconds (`bhv_time_delta_num_microseconds`), and `last_updated` then becomes `now`. What was cut off is never counted. A tick at 60 Hz is 16,666.67 µs, so two thirds of a microsecond are lost in each.

A joy of 0.8 with a half-life of 300 s, decayed in each of 18,000 ticks, which are 300 s:

| Times | What is left |
|---|---:|
| exact | 0.4 |
| cut to whole microseconds by the caller | 0.4000000000002755 |
| in nanoseconds | 0.40001109050898426 |

In the first of the two nothing is lost, because the caller's own times are whole microseconds and the next tick makes up for the last.

## Reproduction

[`repros/2027-01-01-decay-loses-what-is-below-a-microsecond.cyr`](repros/2027-01-01-decay-loses-what-is-below-a-microsecond.cyr), from the bhava root:

```sh
cyrius build docs/development/issues/repros/2027-01-01-decay-loses-what-is-below-a-microsecond.cyr build/decay
./build/decay; echo "exit=$?"
# exit=1
```

## What could be done

ADR 014 has the difference and its microseconds as chrono has them, for the sake of 2.1.0's rows. So this is bhava's to weigh. Two ways that keep a single call as it is:

- `last_updated` goes on by the microseconds that were counted, and not to `now`. What is left over is then part of the next call. A state's saved `last_updated` can be up to a microsecond before `now`.
- The elapsed time is taken from the seconds and nanoseconds of the difference. That changes the last digits of single calls as well.

## Consumer side

joshua hands bhava whole microseconds, counted from the beginning of the simulation, and loses nothing.
