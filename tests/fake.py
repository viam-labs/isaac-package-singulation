"""A stand-in for the simulator: items ride the belts at belt speed, fall into the bin, slide down the chute. No physics. Every command takes one loop of simulated time."""
import asyncio

from cell import items as I, layout as L, pool, score
from cell.client import Station, matrix, turned

LOOP = 1 / 15


class Fake(Station):
    def __init__(self, shared_loop=False):
        self.items = {it["name"]: it for it in I.table()}; self.index = {n: k for k, n in enumerate(self.items)}; self.calls = 0; self.t = 0.; self.p = {n: list(pool.park(k, it["size"][2])) for (n, it), k in zip(self.items.items(), range(40))}; self.q = {n: turned() for n in self.items}; self.eyes = 0; self.blocked = False; self.shared = shared_loop; self.script = []

    def now(self):
        return self.t

    async def sync(self):
        self.tick(); return dict(sim_time=self.t)

    def tick(self):
        self.calls += 1; self.move(LOOP)

    def move(self, dt):
        for _ in range(8):
            self.t += dt / 8; now = False
            for n, p in self.p.items():
                it = self.items[n]; low = p[2] - it["size"][2] / 2; on = L.TABLE_Y[1] < p[1] < L.BELT2_Y[1] and L.BELT_Z - .01 < low < L.BELT_Z + .15 and L.BELT_X[0] < p[0] < L.BELT_X[1] + .02
                s, h = L.up_slope(p)
                if on:
                    p[1] += L.BELT_V * dt / 8; e = score.extent(it, p, matrix(self.q[n])); now |= low < L.BELT_Z + .004 and p[1] - e[1] < L.READER_Y < p[1] + e[0]
                    if p[1] > L.BELT2_Y[1]:
                        p[1] = 3.6; p[2] = L.BIN["floor"] + it["size"][2] / 2
                elif s > .02 and h < .3 and p[1] < L.TABLE_Y[0]:
                    q = L.on_chute(max(0., s - .2), it["size"][2] / 2, p[0]); p[:] = q if s > .2 else [p[0], -.35, L.TABLE_Z + it["size"][2] / 2]
            self.eyes += now and not self.blocked; self.blocked = now
        while self.script and self.script[0][0] <= self.t:
            self.script.pop(0)[1]()

    async def pose(self, n):
        self.tick() if not self.shared else None; return tuple(self.p[n]), matrix(self.q[n])

    async def poses(self, names, **kw):
        self.tick() if self.shared else None; return await super().poses(names, **kw)

    async def put(self, n, position, quat):
        self.tick(); self.p[n] = list(position); self.q[n] = quat

    async def eye(self, name):
        self.tick(); return dict(count=self.eyes, blocked=self.blocked if name == "reader-eye" else False)


def run(coro):
    return asyncio.run(coro)
