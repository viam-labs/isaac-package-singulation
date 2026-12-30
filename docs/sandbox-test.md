# Sandbox test notes, 2026-12-29

Module `viam-labs:isaac-sim` 0.0.8, physics at 120 Hz, rendering at 15 Hz, `real_time` on. Each start took about a minute. One other simulation may have been running in the same organization.

## What the tests changed in the scene

| Seen | Changed |
|---|---|
| Every item let go 1.10 m up the chute (8 of 8) ran across the empty table onto the belt | items start 0.12 m up the slope while fewer than 5 lie on the table, 0.32 m otherwise |
| With 10 to 14 items, the pile hung over the belt and 3 of 15 were dragged off | table 0.31 m -> 0.45 m deep; feeding stops at about 10 items |
| Items rolled off the table's sides (2 of 56 in one run) | back plate 45 mm -> 200 mm, lip on the open side 25 mm -> 50 mm |
| Pictures far too dark | brighter lamps |

## The scene after these changes

| Check | Script | Result |
|---|---|---|
| Ten starts from an empty table, 8 items each | `scripts/trials/starts.py --n 10 --seed 65` | 0 of 80 left the table by themselves (4 of 80 before the last change) |
| One minute with nobody taking items | `scripts/line.py --minutes 1 --seed 64` | feeding stopped at 10 items, none left the table |
| Three minutes, items moved off the table one by one | `scripts/line.py --minutes 3 --seed 63` and `scripts/place.py --case bin --every 1.5` | 83 fed, none onto the belt by itself, none on the floor |

After that only the look of the cardboard, padded mailers, concrete and lamps was changed. These checks were not repeated.

## Before the last change (lower table sides, `chute-eye` further up)

| Check | Result |
|---|---|
| Every item once across both belts and the gap, `scripts/trials/belts.py` | 40 of 40 crossed, `reader-eye` counted 40; mean 0.7497 m/s, lowest 0.739, highest 0.750; no turning |
| 40 items set down right, about 25 a minute | none wrongly failed; 4 not read in time, 2 "too close to call" (the script reads faster now; not repeated) |
| Set down wrong on purpose, 10 of each | label up: 10 of 10 failed for it. Past the reader: 10 of 10. Stacked pairs: 10 of 10 failed. |
| Pairs set down close together, real gap measured on its own | in 30 of 30 the verdict agreed with the measured gap within the stated error; 6 were "too close to call" |
| 90 seconds with the limit of 10 items switched off | 31 fed, 9 pushed off the table: the `chute-eye` alone is not enough |

The rule "whole label over the belt" is checked in `tests/test_score.py` only: the side rails keep items on the belt.

No out-of-memory message was found in the machine's logs. The CUDA error 36 at start-up is known and harmless.
