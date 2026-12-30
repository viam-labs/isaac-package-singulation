"""Set items on the belt by moving them there directly. This does not do the task: nothing takes hold of an item, it is simply put in its new place.
It shows that the end state can be reached and that the score notices what is wrong. Run it beside scripts/line.py.
usage: python scripts/place.py [--n 40] [--pitch 1.4] [--case good|up|stacked|close|past|near-below|near-above|bin] [--every S] [--bound .05]
good: label down, one at a time, --pitch metres apart. bin: from the table straight into the bin, to keep items coming. The others are done wrong on purpose:
up: label up; stacked: on top of another item; close: 50 mm apart; past: set down beyond the reader; near-below, near-above: gaps of 150 mm -+ (bound + 20 mm)."""
import argparse
import asyncio
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cell import items as I, layout as L, score
from cell.client import Station, matrix, place_of, turned

XM = sum(L.BELT_X) / 2; PAIRS = ("stacked", "close", "near-below", "near-above")


def on_belt(it, y, label_down=True, x=None, yaw=0., z=0.):
    """Position and quaternion for an item lying on the belt with its length across it, its label within the belt."""
    q = turned(yaw, label_down); return (XM if x is None else x, y, L.BELT_Z + it["size"][2] / 2 + .001 + z), q


def half(it, q):
    return score.extent(it, (0, 0, 0), matrix(q))[0]


def pair(case, a, b, bound):
    """Places for two items that go down together: the one in front, the one behind."""
    q = turned(0., True)
    if case == "stacked":
        return on_belt(a, .10), on_belt(b, .10, z=a["size"][2] + .001)
    g = dict(close=.05).get(case) or score.MIN_GAP + (1 if case == "near-above" else -1) * (bound + .02); front = .55 - half(a, q); return on_belt(a, front), on_belt(b, front - half(a, q) - g - half(b, q))


async def main():
    a = argparse.ArgumentParser(); a.add_argument("--n", type=int, default=40); a.add_argument("--pitch", type=float, default=1.4); a.add_argument("--case", default="good", choices=("good", "up", "past", "bin", *PAIRS)); a.add_argument("--every", type=float, help="seconds between items; replaces --pitch"); a.add_argument("--bound", type=float, default=.05); a.add_argument("--log", help="write what was placed to this file"); a = a.parse_args()
    c = await Station.connect(); every = a.every or a.pitch / L.BELT_V * (2 if a.case in PAIRS else 1); placed = []; next_t = c.now(); need = 2 if a.case in PAIRS else 1; dry = 0; names, table = list(c.items), []; found = c.now()
    while len(placed) < a.n:
        if c.now() < next_t:
            await asyncio.sleep(.02); continue
        await c.sync(); waiting = [m for m in names if m not in table]; look = [*table, *waiting[:6 if len(table) >= need else 12]]; got = (await c.poses(look))[0]  # the simulator answers 15 commands a second: read the items known to be on the table, and a few of the others in turn
        names = [m for m in names if m not in look] + look; table = [m for m in look if place_of(c.items[m], *got[m]) == "pile" and got[m][0][1] < L.TABLE_Y[1]]
        ready = sorted([(-p[2], n) for n, (p, R) in got.items() if place_of(c.items[n], p, R) == "pile" and L.TABLE_Y[0] - .10 < p[1] < L.TABLE_Y[1] and p[2] < L.TABLE_Z + .35 and p[2] > L.TABLE_Z])  # on the table, the topmost first
        if len(ready) < need:
            dry += 1; await asyncio.sleep(.3)
            if c.now() - max(next_t, found) > 60.:
                print("no items on the table for a minute: is scripts/line.py running?"); break
            continue
        found = c.now(); n = [m for _, m in ready[:need]]; table = [m for m in table if m not in n]; its = [c.items[m] for m in n]; t = c.now()
        if a.case == "bin":
            todo = [(( (L.BIN["x"][0] + L.BIN["x"][1]) / 2, sum(L.BIN["y"]) / 2, L.BIN["floor"] + .20), turned())]
        elif a.case in PAIRS:
            if a.case == "stacked" and its[0]["size"][0] * its[0]["size"][1] < its[1]["size"][0] * its[1]["size"][1]:
                its, n = its[::-1], n[::-1]  # the larger one below
            todo = pair(a.case, *its, a.bound)
        else:
            todo = [on_belt(its[0], 1.35 if a.case == "past" else .10, label_down=a.case != "up")]
        await asyncio.gather(*[c.put(m, *w) for m, w in zip(n, todo)]); next_t = max(next_t + every, t + .2); real = {}
        if a.case in PAIRS and a.case != "stacked":  # the two start to move a few loops apart, so their gap is not the one asked for: measure it once they ride
            await asyncio.sleep(.35); g = (await c.gap(*n))[0]; real = dict(gap=[round(v, 3) for v in g[:2]]) if g else {}
        placed += [dict(item=m, t=round(t, 2), y=round(w[0][1], 3), **real) for m, w in zip(n, todo)]
    if a.log:
        Path(a.log).write_text(json.dumps(dict(case=a.case, placed=placed)) + "\n")
    print("RESULT", json.dumps(dict(case=a.case, placed=len(placed), waited_for_items=dry, seconds=round(placed[-1]["t"] - placed[0]["t"], 1) if placed else 0))); await c.close()


if __name__ == "__main__":
    asyncio.run(main())
