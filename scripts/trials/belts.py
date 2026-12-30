"""Every item once across both belts and the gap between them, one after the other (S2): speed, turning, and the reader's count.
usage: python scripts/trials/belts.py"""
import asyncio
import json
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from cell import layout as L
from cell.client import Station, turned

STEP = L.BELT_V * L.LOOP


async def main():
    c = await Station.connect(); names = list(c.items); await asyncio.gather(*[c.park(n) for n in names]); await asyncio.sleep(1.); e0 = (await c.eye("reader-eye"))["count"]; speed, yaw, crossed = [], [], 0
    for k, n in enumerate(names):
        it = c.items[n]; await c.put(n, (sum(L.BELT_X) / 2, .0, L.BELT_Z + it["size"][2] / 2 + .002), turned(0., True)); T = []; y = 0.; R0 = None
        for _ in range(70):
            s = await c.cmd(command="status"); p, R = await c.pose(n)  # one loop after the other: the pose is one loop later than the time
            if y > 0 and p[1] > .25 and p[1] < L.BELT2_Y[1] - .3:
                T.append((float(s["sim_time"]), p[1])); R0 = R0 or R
            y = p[1] or .001
            if y > L.BELT2_Y[1] - .3:
                break
        t = np.array(T); speed.append(float(np.polyfit(t[:, 0], t[:, 1], 1)[0])); yaw.append(abs(math.degrees(math.atan2(R[1][0], R[0][0]) - math.atan2(R0[1][0], R0[0][0])))); crossed += y > L.READER_Y + .2; await c.park(n)
        if k % 10 == 9:
            print(k + 1, "done", flush=True)
    s = np.array(speed); print("RESULT", json.dumps(dict(items=len(names), crossed=crossed, reader_count_up=int((await c.eye("reader-eye"))["count"] - e0), speed_mean=round(s.mean(), 4), speed_lowest=round(s.min(), 3), speed_highest=round(s.max(), 3), turned_deg_worst=round(max(min(v, 360 - v) for v in yaw), 1)))); await c.close()


asyncio.run(main())
