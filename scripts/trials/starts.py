"""Feed an empty table until 8 items are out, several times over (S3b): how many run onto the belt by themselves?
usage: python scripts/trials/starts.py [--n 5] [--seed 1]"""
import argparse
import asyncio
import importlib.util
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from cell.client import Station

s = importlib.util.spec_from_file_location("line", Path(__file__).resolve().parents[1] / "line.py"); line = importlib.util.module_from_spec(s); s.loader.exec_module(line)


async def main():
    a = argparse.ArgumentParser(); a.add_argument("--n", type=int, default=5); a.add_argument("--seed", type=int, default=1); a = a.parse_args(); c = await Station.connect(); out = []
    for k in range(a.n):
        await line.all_waiting(c); await asyncio.sleep(.5); l = line.Line(c, random.Random(100 * a.seed + k), 8, log=lambda *x, **y: None); t = c.now()
        while l.n["fed"] < 8 and c.now() - t < 30:
            await l.step(); await asyncio.sleep(.02)
        t = c.now()
        while c.now() - t < 3.:
            await l.step(feeding=False); await asyncio.sleep(.02)
        out.append((l.n["fed"], l.n["left the pile"] + sum(w in ("belt", "bin", "floor") for w in l.where.values()))); print("start", k + 1, "fed, left the pile:", out[-1], flush=True)
    print("RESULT", json.dumps(dict(starts=len(out), fed=sum(f for f, _ in out), left_by_themselves=sum(g for _, g in out)))); await c.close()


asyncio.run(main())
