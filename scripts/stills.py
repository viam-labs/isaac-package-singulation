"""Triggered pictures: one from the belt camera each time the reader's photo-eye counts an item, and one from the pile camera every --pile-every seconds.
usage: python scripts/stills.py OUT_DIR [--minutes 5] [--keep 30]   (run scripts/line.py beside it, so that items arrive)"""
import argparse
import asyncio
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cell.client import Station

ap = argparse.ArgumentParser(); ap.add_argument("out"); ap.add_argument("--minutes", type=float, default=5.); ap.add_argument("--pile-every", type=float, default=5.); ap.add_argument("--keep", type=int, default=30, help="pictures kept per camera (the newest)")
ap.add_argument("--all", action="store_true", help="one picture from every camera, then stop"); a = ap.parse_args(); CAMERAS = ("pile-camera", "belt-camera", "overview-camera", "close-camera", "reader-camera")


async def main():
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True); c = await Station.connect(); shots = {"belt": 0, "pile": 0}; took = []; rtf = []; seen = None; t_pile = t_perf = 0.; end = time.monotonic() + a.minutes * 60

    async def shoot(kind):
        t = time.monotonic(); await c.snap(f"{kind}-camera", out / f"{kind}_{shots[kind] % a.keep:03d}.jpg"); took.append(time.monotonic() - t); shots[kind] += 1

    if a.all:
        for n in CAMERAS:
            print(await c.snap(n, out / f"{n}.jpg"), flush=True)
        await c.close(); return
    while time.monotonic() < end:
        t = time.monotonic(); n = int((await c.eye("reader-eye"))["count"])
        if seen is not None and n > seen:
            await shoot("belt")
        elif t - t_pile > a.pile_every:
            t_pile = t; await shoot("pile")
        seen = n
        if t - t_perf > 10.:
            t_perf = t; rtf.append((await c.sync())["perf"]["real_time_factor"])
        await asyncio.sleep(max(0., .2 - (time.monotonic() - t)))
    tk = sorted(took); print("RESULT", json.dumps(dict(pictures=shots, picture_s=dict(median=round(tk[len(tk) // 2], 2), worst=round(tk[-1], 2)) if tk else None, real_time_factor=dict(mean=round(sum(rtf) / len(rtf), 3), lowest=round(min(rtf), 3))))); await c.close()


asyncio.run(main())
