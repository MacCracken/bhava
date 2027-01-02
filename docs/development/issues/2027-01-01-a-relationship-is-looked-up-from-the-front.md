# A relationship is looked up from the front

**Status:** 🟡 **OPEN**, a request. Nothing is wrong with what comes back.
**Discovered:** 2027-01-01, by the benchmark of joshua's feelings (`joshua/tests/feelings/feelings.bcyr`).
**Reporter:** joshua 1.0.0 port (`joshua/docs/development/joshua-port-plan.md` §7, K20).
**Severity:** Low. It takes a crowd in which everybody knows everybody.
**Affects:** 3.2.2 and before, both tiers (`bhv_relationship_graph_get`, and with it `_record_interaction` and `_upsert`). 2.1.0 in Rust does the same: its graph is a `Vec`, too.

## Summary

A graph compares the two names with those of one relationship after the other, until it finds them or has come to the end. So the time grows with how many somebody knows, and it is longest for whom they don't know.

On an x86_64 with other work going on, `dist/bhava-f64.cyr` of 3.2.2, cyrius 6.7.24:

| Relationships of the source | To find one |
|---:|---:|
| 1 | 87 ns |
| 10 | 185 ns |
| 30 | 360 ns |
| 100 | 1,049 ns |
| 300 | 2,726 ns |

## Reproduction

[`repros/2027-01-01-a-relationship-is-looked-up-from-the-front.cyr`](repros/2027-01-01-a-relationship-is-looked-up-from-the-front.cyr), from the bhava root:

```sh
cyrius build docs/development/issues/repros/2027-01-01-a-relationship-is-looked-up-from-the-front.cyr build/look
./build/look
```

## What could be done

A table from the two names to the place in the list, next to the list, whose order stays as it is for JSON and for the calls that go through all of them. It could be made once a graph has more than some sixteen relationships, so that small ones stay as
small as they are. A lookup would then take about what one with a single relationship takes today.

## Consumer side

In each tick an NPC of joshua's asks for every other NPC in sight what it thinks of them. A hundred NPCs who each see 28 others take 0.54 ms for a tick as strangers, and 2.6 ms when everybody knows everybody, in a frame of 16.7. Nothing waits for it. joshua looks
each one up in every tick, and keeps nothing of its own beside the graph.
