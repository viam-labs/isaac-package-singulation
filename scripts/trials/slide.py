"""Do items get from the table onto the belt when they slide across, also along the table's sides? Each is let go high on the chute, which carries it over the empty table.
usage: python scripts/trials/slide.py [--n 14]"""
import argparse
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from cell import layout as L
from cell.client import Station, turned


async def main():
    a = argparse.ArgumentParser(); a.add_argument("--n", type=int, default=14); a = a.parse_args(); c = await Station.connect(); await asyncio.gather(*[c.park(n) for n in c.items]); out = {}
    for side in ("near", "middle", "far"):
        stuck = []
        for n in list(c.items)[:a.n]:
            it = c.items[n]; l, w, h = it["size"]; x = {"near": L.CHUTE_X[0] + w / 2 + .012, "middle": L.FOOT[0], "far": L.CHUTE_X[1] - w / 2 - .012}[side]
            await c.put(n, L.on_chute(1.10, h / 2 + .01, x), turned(1.5708, False, L.SLOPE)); await asyncio.sleep(2.2); p, _ = await c.pose(n)
            if p[1] < L.READER_Y - .3:
                await asyncio.sleep(.8); q, _ = await c.pose(n); stuck += [(n, [round(v, 3) for v in q])] if abs(q[1] - p[1]) < .05 else []
            await c.park(n)
        out[side] = dict(let_go=a.n, not_on_the_belt=stuck); print(side, out[side], flush=True)
    print("RESULT", json.dumps({k: [v["let_go"], len(v["not_on_the_belt"])] for k, v in out.items()})); await c.close()


asyncio.run(main())
