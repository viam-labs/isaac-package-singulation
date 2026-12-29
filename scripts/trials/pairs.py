"""How far apart do pairs really ride that scripts/place.py puts down close together? Nothing else runs, so each pair can be read many times, always one after the other in turn.
usage: python scripts/trials/pairs.py CASE... [e.g. close near-below near-above]"""
import asyncio
import importlib.util
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from cell import layout as L, score
from cell.client import Station

s = importlib.util.spec_from_file_location("place", Path(__file__).resolve().parents[1] / "place.py"); place = importlib.util.module_from_spec(s); s.loader.exec_module(place)


async def true_gap(c, a, b):
    """Gap of a before b from alternating reads: a straight line for each item over the simulated time that passes, one loop per command."""
    Y = {a: [], b: []}; E = {}; k = 0
    while k < 24:
        n = (a, b)[k % 2]; p, R = await c.pose(n); Y[n].append((k, p[1])); E[n] = score.extent(c.items[n], p, R); k += 1
        if p[1] > L.BELT2_Y[1] - .4:
            break
    step = L.BELT_V / 15; f = {n: np.array(v) for n, v in Y.items()}; f = {n: v[v[:, 1] > .35] for n, v in f.items()}  # up to speed; `step`: travel per loop
    ya, yb = (np.median(f[n][:, 1] - f[n][:, 0] * step) for n in (a, b)); spread = max(np.ptp(f[n][:, 1] - f[n][:, 0] * step) for n in (a, b)); return score.gap((ya, E[a]), (yb, E[b])), spread


async def main():
    c = await Station.connect(); names = list(c.items); await asyncio.gather(*[c.park(n) for n in names])
    for case in sys.argv[1:]:
        out = []
        for i in range(0, 16, 2):
            a, b = names[i:i + 2]; w = place.pair(case, c.items[a], c.items[b], .05); await c.sync(); await asyncio.gather(c.put(a, *w[0]), c.put(b, *w[1])); await asyncio.sleep(.25); g, sp = await true_gap(c, a, b); out.append((round(1e3 * g), round(1e3 * sp))); await asyncio.gather(c.park(a), c.park(b))
        print(case, "gap, spread in mm:", out, flush=True)
    await c.close()


asyncio.run(main())
