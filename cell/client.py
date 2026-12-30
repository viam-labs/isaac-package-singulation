"""Talk to the running station through the Viam SDK. Needs VIAM_ADDRESS, VIAM_API_KEY_ID and VIAM_API_KEY in the environment."""
import asyncio
import math
import os
import time
from pathlib import Path

from viam.components.camera import Camera  # the SDK only makes clients for the component types imported before it connects
from viam.components.generic import Generic
from viam.components.sensor import Sensor
from viam.robot.client import RobotClient

from cell import items as I, layout as L, pool, score


def matrix(q):
    """Rotation matrix rows of a (w, x, y, z) quaternion."""
    w, x, y, z = q; return [[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]


def multiply(a, b):
    (w, x, y, z), (p, q, r, s) = a, b; return [w * p - x * q - y * r - z * s, w * q + x * p + y * s - z * r, w * r - x * s + y * p + z * q, w * s + x * r - y * q + z * p]


def turned(yaw=0., label_down=False, slope=0.):
    """Quaternion of an item turned by yaw on a surface that falls by `slope` towards +y."""
    q = multiply([math.cos(yaw / 2), 0, 0, math.sin(yaw / 2)], [0, 1, 0, 0] if label_down else [1, 0, 0, 0]); return multiply([math.cos(slope / 2), -math.sin(slope / 2), 0, 0], q)


class Station:
    def __init__(self, machine, world="sim-world"):
        self.machine = machine; self.world = Generic.from_robot(machine, world); self.items = {it["name"]: it for it in I.table()}; self.index = {n: k for k, n in enumerate(self.items)}; self.calls = 0; self._sim = self._wall = 0.; self._rate = 1.

    @classmethod
    async def connect(cls, wait_s=600):
        opts = RobotClient.Options.with_api_key(api_key=os.environ["VIAM_API_KEY"], api_key_id=os.environ["VIAM_API_KEY_ID"]); t0 = time.time()
        while True:
            try:
                machine = await RobotClient.at_address(os.environ["VIAM_ADDRESS"], opts); c = cls(machine); await c.sync(); n = -1
                while len(machine.resource_names) != n:  # after a start the components come up one by one: wait until the list stops growing
                    n = len(machine.resource_names); await asyncio.sleep(3); await machine.refresh()
                return c
            except Exception as e:  # still booting
                if time.time() - t0 > wait_s:
                    raise
                print("waiting for the station:", str(e)[:100], flush=True); await asyncio.sleep(10)

    async def close(self):
        await self.machine.close()

    async def cmd(self, **kw):
        self.calls += 1; return await self.world.do_command(kw)

    # simulated time: read now and then, carried forward by the wall clock in between
    async def sync(self):
        a = time.monotonic(); s = await self.cmd(command="status"); b = time.monotonic(); w = (a + b) / 2; t = float(s["sim_time"])
        if b - a > .4 and w - self._wall < 6.:  # a slow answer would set the clock wrong
            return s
        if self._wall and w - self._wall > .5:
            self._rate = .7 * self._rate + .3 * (t - self._sim) / (w - self._wall)
        self._sim, self._wall = t, w; return s

    def now(self):
        return self._sim + (time.monotonic() - self._wall) * self._rate

    async def pose(self, name):
        """Middle of an item and its rotation matrix."""
        r = (await self.cmd(command="get_prop_pose", prop=name))["pose"]; return tuple(map(float, r["position"])), matrix(r["orientation_wxyz"])

    span = 0.  # how long the last reads took: the time given for them is off by half of that at most

    def _middle(self, a):
        b = self.now(); self.span = b - a; return (a + b) / 2

    async def one_by_one(self, names):
        return [await self.pose(n) for n in names]

    async def poses(self, names, in_turn=False):
        """Poses of several items asked for at once, the first one also at the end: how far it moved in between tells how far apart in time the reads can be.
        Returns {name: pose}, that distance along the belt (None if the first item was not lying on a belt both times: then it tells nothing), and the simulated time in the middle.
        Commands sent together can be answered in any order; in_turn waits for each answer, so that the others are certain to lie between the two reads of the first."""
        a = self.now(); r = await (asyncio.gather(*[self.pose(n) for n in [*names, names[0]]]) if not in_turn else self.one_by_one([*names, names[0]])); moved = abs(r[-1][0][1] - r[0][0][1]) if all(place_of(self.items[names[0]], *q) == "belt" for q in (r[0], r[-1])) else None; return dict(zip(names, r)), moved, self._middle(a)

    async def gap(self, a, b):
        """Clear belt between a and the item b behind it, and how far off that can be: reads b, a, b in turn. None if they do not both ride the belt.
        Each answer comes at least one simulation loop after the one before, so a was read at least a loop after the first read of b and a loop before the last."""
        got, moved, t = await self.poses([b, a], in_turn=True)
        if moved is None or place_of(self.items[a], *got[a]) != "belt":
            return None, got, t
        (ya, ea), (yb, eb) = ((got[n][0][1], score.extent(self.items[n], *got[n])) for n in (a, b)); return (score.gap((ya - moved / 2, ea), (yb, eb)), max(moved / 2 - L.BELT_V * L.LOOP, 0.) + .010, moved), got, t

    async def put(self, name, position, quat):
        await self.cmd(command="set_prop_pose", prop=name, position=[float(v) for v in position], orientation_wxyz=[float(v) for v in quat])

    async def park(self, name):
        await self.put(name, pool.park(self.index[name], self.items[name]["size"][2]), turned())

    async def eye(self, name):
        self.calls += 1; return await Sensor.from_robot(self.machine, name).get_readings()

    async def snap(self, camera, path):
        for k in range(8):  # the first read after a pause can come too early
            try:
                images, _ = await Camera.from_robot(self.machine, camera).get_images(); Path(path).write_bytes(images[0].data); return path
            except Exception:
                if k == 7:
                    raise
                await asyncio.sleep(1.)


def place_of(it, p, R):
    """Where an item is: "pile" (chute or table, or in the air), "belt", "bin" or "floor"."""
    x, y, z = p; b = L.BIN; low = min(R[2][0] * q[0] + R[2][1] * q[1] + R[2][2] * q[2] for q in I.points(it)) + z
    if b["x"][0] < x < b["x"][1] and b["y"][0] - .02 < y < b["y"][1] and z < L.BELT_Z - .02:
        return "bin"
    if z < .45 and y > -3.:
        return "floor"
    if y >= b["y"][0] - .05:  # over the end of the belt, falling into the bin
        return "belt"
    if y > L.TABLE_Y[1] and L.BELT_X[0] - .05 < x < L.BELT_X[1] + .05 and y < b["y"][0] and low < L.BELT_Z + .16:  # as high as the thickest item, for one that lies on another
        return "belt"
    return "pile"
