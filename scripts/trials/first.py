"""First look at a running station (S1 in docs/sandbox-test.md): both eyes, the command rate, how far apart in time batched reads are.
usage: python scripts/trials/first.py"""
import asyncio
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from cell import layout as L
from cell.client import Station, turned

XM = sum(L.BELT_X) / 2


async def main():
    c = await Station.connect(); out = {}; names = list(c.items); [await c.park(n) for n in names]; await asyncio.sleep(1.); out["eyes_clear"] = [await c.eye(e) for e in ("reader-eye", "chute-eye")]
    for k in (1, 5, 10, 20):  # commands sent together: seconds of wall time for the whole batch
        t = time.monotonic(); await asyncio.gather(*[c.pose(n) for n in names[:k]]); out[f"batch_{k}_s"] = round(time.monotonic() - t, 3)
    t = time.monotonic(); [await c.pose(names[0]) for _ in range(20)]; out["one_by_one_per_s"] = round(20 / (time.monotonic() - t), 1)
    for k in (2, 4, 9):  # an item riding the belt read first and last: its travel is the clock error
        moved = []
        for r in range(6):
            n = names[r]; await c.put(n, (XM, .0, L.BELT_Z + c.items[n]["size"][2] / 2 + .002), turned(0., True)); await asyncio.sleep(.6); _, m, _ = await c.poses([n, *names[20:20 + k]]); moved.append(m); await asyncio.sleep(.1); await c.park(n)
        out[f"travel_mm_{k + 2}_reads"] = [None if m is None else round(1e3 * m, 1) for m in moved]
    n = names[0]; e0 = (await c.eye("reader-eye"))["count"]; await c.put(n, (XM, .0, L.BELT_Z + c.items[n]["size"][2] / 2 + .002), turned(0., True)); track = []
    for _ in range(12):
        s = await c.sync(); p, _ = await c.pose(n); track.append((s["sim_time"], p[1])); await asyncio.sleep(.15)
    a, b = track[3], track[-1]; out["belt_speed"] = round((b[1] - a[1]) / (b[0] - a[0]), 3); await asyncio.sleep(2.); out["reader_count_up"] = (await c.eye("reader-eye"))["count"] - e0; await c.park(n)
    p = L.on_chute(L.CHUTE_EYE_S, c.items[n]["size"][2] / 2 + .002); await c.put(n, p, turned(0., False, L.SLOPE)); seen = []
    for _ in range(6):
        seen.append(bool((await c.eye("chute-eye"))["blocked"]))
    out["chute_eye_saw_item"] = any(seen); await asyncio.sleep(2.); out["slid_to"] = [round(v, 3) for v in (await c.pose(n))[0]]; await c.park(n); s = await c.sync(); out["perf"] = s.get("perf"); print("RESULT", json.dumps(out)); await c.close()


asyncio.run(main())
