# Sandbox test notes, 2026-12-29

Module `viam-labs:isaac-sim` 0.0.8, physics at 120 Hz, rendering at 15 Hz, `real_time` on. Starting took one to three minutes. One other simulation may have been running in the same organization.

## What the tests changed in the scene

| Seen | Changed |
|---|---|
| Every item let go 1.10 m up the chute (8 of 8) ran across the empty table, then 0.31 m deep, onto the belt | items start 0.12 m up the slope while fewer than 5 lie on the table, 0.26 m otherwise |
| With 10 to 14 items, the pile hung over the belt and 3 of 15 were dragged off | table 0.31 m -> 0.45 m deep; feeding stops at about 10 items |
| Items rolled off the table's sides (2 of 56 in one run) | back plate 75 mm -> 230 mm, lip on the open side 55 mm -> 80 mm |
| Pictures far too dark | brighter lamps |
| The end of the belt's side rail stood 20 mm inside the table's open side, in the way of items slid along it | belts 388 mm -> 410 mm wide, in line with the table |

## The scene as it is now (scene package 0.0.3)

These tests ran on the private working package 0.0.3. The public package, `package-singulation-scene` 0.0.1, is the same archive:
SHA-256 `0be8bc691967a839d1b0f0f2b1a368fc13cf67edc00813450ba643c6149ef892`.

| Check | Script | Result |
|---|---|---|
| Every item once across both belts and the gap | `scripts/trials/belts.py` | 40 of 40 crossed, `reader-eye` counted 40, 0.750 m/s for every item, no turning |
| Starts from an empty table, 8 items each | `scripts/trials/starts.py --n 10 --seed 81`, then `--seed 91` | 2 of 80 and 2 of 80 left the table by themselves |
| Three minutes, items moved off the table one by one | `scripts/line.py --minutes 3 --seed 82` and `scripts/place.py --case bin --n 400 --every 1.5`, stopped with it | 88 fed, 1 counted by the `reader-eye`, none on the floor |
| Five minutes with nobody taking items | `scripts/line.py --minutes 5 --seed 102` | 10 fed, then feeding stopped; none left the table |
| Two minutes with 30 items set down correctly | `scripts/line.py --minutes 2` and `scripts/place.py --case good --n 30` | 30 of 30 crossed, none failed: 27 singulated, 3 not read in time. A 31st item, a light carton, fell from the table to the floor by itself |
| Set down wrong on purpose, 10 items each | `scripts/place.py --case up`, `stacked`, `close` | label up: 10 failed for it. Stacked: 8 failed, 2 too close to call. Close together: 8 failed, 2 too close to call. None passed |
| Items sliding across the empty table onto the belt: along the open side, in the middle, along the back | `scripts/trials/slide.py --n 14` | 10, 13 and 13 of 14 got onto the belt. The others came to rest on the table; one of them, in the middle, lay across the joint to the belt |
| Real-time factor in these runs | | 1.00 |

## From-scratch setup

Done once by a Claude session that had only this repository (scene package 0.0.1, the same but for belts 22 mm narrower): all ten steps of `CLAUDE.md` worked. In its two-minute run 30 of 30 items set down by `scripts/place.py` crossed the reader; 28 were judged singulated and 2 were not read in time.

## Scoring, on an earlier build (lower table sides, narrower belts)

| Check | Result |
|---|---|
| Set down wrong on purpose, 10 of each | label up: 10 of 10 failed for it. Past the reader: 10 of 10. Stacked pairs: 10 of 10 failed. |
| Pairs set down close together, real gap measured on its own | 30 items: no verdict contradicted the measured gap. For 8 both were clear and agreed; for the others the measured gap was too near the limit to decide |
| 90 seconds with the limit of 10 items switched off | 31 fed, 9 pushed off the table: the `chute-eye` alone is not enough |

The rule "whole label over the belt" is checked in `tests/test_score.py` only: the side rails keep items on the belt.

No out-of-memory message was found in the machine's logs. The CUDA error 36 at start-up is known and harmless.
