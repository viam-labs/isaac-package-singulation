"""Run the station: feed items down the chute, watch the belt, judge every item that crosses the reader line, take back what is done, print the score.
usage: python scripts/line.py [--minutes 5] [--seed 1] [--until-idle]
It never touches an item in the chute, on the table, on a belt or in the air: only items that lie still in the bin or on the floor, or wait in their places."""
import argparse
import asyncio
import collections
import json
import math
import random
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cell import items as I, layout as L, score
from cell.client import Station, place_of, turned

CLEAR_S, BURST, BURST_GAP_S, MAX_PILE = 2., 4, .35, 10   # the chute's eye must be clear this long; then up to BURST items; never more than MAX_PILE in chute and on table
RELEASE_S, RELEASE_H, LOW_S = .26, .03, .12              # items start this far up the slope and above it (from .45 m and higher many slide across the empty table onto the belt); LOW_S while the table is nearly empty, or a single fast item would run onto the belt
FEW = 5                                                  # "nearly empty": fewer items than this on the table
TABLE_S, PILE_S, BELT_S, EYE_S, SYNC_S = 3., 5., 1.3, .7, 1.  # how often each item on the table, further up, the belts, the eyes and the clock are read


class Line:
    def __init__(self, c, rng, max_pile=MAX_PILE, log=print):
        self.c, self.rng, self.max_pile, self.log = c, rng, max_pile, log; self.free = list(c.items); rng.shuffle(self.free); self.before = {}  # before: when each item was last seen off the belts
        self.where = {}; self.seen = {}; self.pose = {}   # active items: where they are, when last read, last pose
        self.unseen = []      # (item, last seen off the belts, found in the bin): items nobody saw on the belt
        self.riding = {}      # item -> dict: what is known of its ride on the belt
        self.done, self.n = [], collections.Counter(); self.gaps = {}  # (front, back) -> (gap, bound), the best measurement
        self.clear_since = self.last_eye = self.last_belt = self.last_sync = self.last_pile = -9.; self.counts = []; self.burst = 0; self.next_drop = 0.; self.waiting = []; self.travel = []; self.stops = collections.Counter()

    # ------------------------------------------------------------ reading
    def pile(self):
        return [n for n, w in self.where.items() if w == "pile"]

    def note(self, n, pose, t):
        p, R = pose; it = self.c.items[n]; w = place_of(it, p, R); elsewhere = self.before.get(n, -9.); old = self.where.get(n); still = n in self.pose and math.dist(self.pose[n][0], p) < .003 and t - self.seen[n] > .2
        if w == "belt" and n not in self.riding:
            self.riding[n] = dict(before=elsewhere, judged=None); self.last_belt = -9.  # read it again together with its neighbours, at once
        if w == "belt":
            r = self.riding[n]; e = r["extent"] = score.extent(it, p, R); r["last"] = (t, p[1]); off = L.BELT_V * self.c.span / 2 + .03  # how far off the place on the belt can be, from the time of the read
            if off <= r.get("off", 9.):
                r["phase"], r["off"] = p[1] - L.BELT_V * t, off  # the phase stays the same while the item rides: keep the surest reading
            if r["judged"] is None and p[1] - e[1] > L.READER_Y:
                r["judged"] = dict(reasons=score.lying(it, p, R), at=t)
        if w == "bin" and old == "pile" and n not in self.riding:  # it rode past unseen: it may have been next to anything that crossed in that time
            self.unseen.append((n, elsewhere, t))
        if w == "pile" and old == "belt":  # lifted off the belt again
            self.riding.pop(n, None)
        self.where[n], self.seen[n], self.pose[n] = w, t, (p, R)
        if w == "pile":
            self.before[n] = t
        if w in ("bin", "floor") and still:
            self.finish(n, w)
        return w

    def finish(self, n, w):
        """An item lies still in the bin or on the floor: put it on the list to be judged and taken back."""
        r = self.riding.pop(n, None); self.waiting.append(dict(item=n, end=w, ride=r, before=self.before.get(n, -9.), t=self.c.now())); self.where[n] = "leaving"

    async def read_belts(self):
        on = sorted([n for n, w in self.where.items() if w == "belt"], key=lambda n: -self.riding[n]["phase"])[::-1]; rest = [n for n, w in self.where.items() if w in ("bin", "floor")]
        if rest:
            got, _, t = await self.c.poses(rest); [self.note(n, q, t) for n, q in got.items()]
        for k in range(0, len(on), 8):
            got, _, t = await self.c.poses(on[k:k + 8]); [self.note(n, q, t) for n, q in got.items()]
        on = sorted([n for n in on if self.where[n] == "belt" and self.pose[n][0][1] > L.BELT1_Y[0] + .10], key=lambda n: self.riding[n]["phase"])
        for b, a in zip(on, on[1:]):  # neighbours, from the rear to the front
            if self.gap_by_clock(a, b)[0] < .45 + self.gap_by_clock(a, b)[1] and self.gaps.get((a, b), (0, 9.))[1] > .03:
                await self.measure(a, b)

    def gap_by_clock(self, a, b):
        """Gap between a and the item b behind it from two separate reads."""
        a, b = (dict(self.rides(None))[n] for n in (a, b)); return score.gap((a["phase"], a["extent"]), (b["phase"], b["extent"])), a["off"] + b["off"]

    async def measure(self, a, b):
        """The distance of two neighbours by reading b, a, b: b's travel between its two reads is the clock, and a was read somewhere in between."""
        g, got, t = await self.c.gap(a, b); ok = [self.note(n, got[n], t) for n in (b, a)] == ["belt", "belt"]
        if ok and g:
            self.travel.append((3, g[2]))
            if (a, b) not in self.gaps or g[1] < self.gaps[a, b][1]:
                self.gaps[a, b] = g[:2]

    def eye_saw(self, t, slack=.25):
        """Did the reader's eye count an item, or was it blocked, about time t? None if it was not read around then."""
        a = [c for c in self.counts if c[0] <= t - slack]; b = [c for c in self.counts if c[0] >= t + slack]
        return None if not a or not b else b[0][1] > a[-1][1] or a[-1][2] or b[0][2]

    # ------------------------------------------------------------ judging
    def judge(self, w, last=False):
        """Verdict for an item that is off the belts (or on them at the end). None while a neighbour may still turn up."""
        n, r = w["item"], w["ride"]
        if r is None or r["judged"] is None:  # not seen behind the reader: did anything cross since it was last seen elsewhere?
            before = r["before"] if r else w["before"]; since = [c for c in self.counts if c[0] >= before - EYE_S - .3]; could = not since or since[-1][1] > since[0][1] or any(c[2] for c in since)
            return dict(item=n, end=w["end"], reasons=[], crossed=True, unjudged=True) if could and w["end"] != "floor" else dict(item=n, end=w["end"], reasons=[score.BYPASSED], crossed=False, seen=dict(elsewhere=round(before, 2), on_belt=r is not None))
        j = r["judged"]; j["cross"] = (L.READER_Y - r["phase"]) / L.BELT_V; slack = max(.25, r["off"] / L.BELT_V)
        if not last and any(self.seen[m] < j["at"] for m in self.pile()):
            return None
        early = j["cross"] < r["before"] - .15 - slack  # it was still seen elsewhere after the moment it should have crossed
        if early or self.eye_saw(j["cross"], slack) is False:
            return dict(item=n, end=w["end"], reasons=[score.BYPASSED], crossed=False, seen=dict(elsewhere=round(r["before"], 2), would_have_crossed=round(j["cross"], 2), eye=[(round(a, 2), b, c) for a, b, c in self.counts if abs(a - j["cross"]) < 1.5]))
        out, undecided, G = list(j["reasons"]), False, []
        for m, q in [(m, q) for m, q in self.rides(n) if "phase" in q and abs(q["phase"] - r["phase"]) < .9 + q["off"] + r["off"]]:
            front, back = ((n, r), (m, q)) if r["phase"] > q["phase"] else ((m, q), (n, r)); g = self.gaps.get((front[0], back[0])) or self.gap_by_clock(front[0], back[0]); v = score.close(*g); G.append([m, round(g[0], 3), round(g[1], 3)])
            if v == score.TOO_CLOSE and v not in out:
                out.append(v)
            undecided |= v == score.UNDECIDED
        undecided |= any(m != n and before - .5 < j["cross"] < found for m, before, found in self.unseen)
        return dict(item=n, end=w["end"], reasons=out, crossed=True, undecided=undecided and score.TOO_CLOSE not in out, gaps=G, t=round(j["cross"], 2))

    def rides(self, n):
        return [(m, q) for m, q in self.riding.items() if m != n] + [(w["item"], w["ride"]) for w in self.waiting if w["ride"] and w["item"] != n] + [(m, q) for m, q in self.past if m != n]

    past = ()

    async def take_back(self, last=False):
        t = self.c.now(); self.past = [x for x in self.past if t - x[1]["last"][0] < 15.]
        for w in list(self.waiting):
            if (v := self.judge(w, last)) is None:
                continue
            self.waiting.remove(w); self.done.append(v); self.count(v); self.log("ITEM", json.dumps(v), flush=True)
            if w["ride"]:
                self.past = [*self.past, (w["item"], w["ride"])]
            if w["end"] != "belt":
                await self.c.park(w["item"]); [d.pop(w["item"], None) for d in (self.where, self.seen, self.pose, self.before)]; self.free.append(w["item"])

    def count(self, v):
        n = self.n; n["left the pile"] += 1; n["crossed"] += v["crossed"]; n["on the floor"] += v["end"] == "floor"
        if v.get("unjudged"):
            n["crossed, not judged"] += 1
        elif v["reasons"]:
            n["failed"] += 1; [n.update({f"failed: {r}": 1}) for r in v["reasons"]]
        elif v["undecided"]:
            n[score.UNDECIDED] += 1
        else:
            n["singulated"] += 1

    # ------------------------------------------------------------ feeding
    def on_table(self):
        return [n for n in self.pile() if L.up_slope(self.pose[n][0])[0] < .08]

    async def feed(self):
        t = self.c.now()
        if not self.burst:
            if self.blocked or t - self.clear_since < CLEAR_S and len(self.on_table()) >= FEW:
                self.stops["eye"] += 1; return
            if len(self.pile()) >= self.max_pile:
                self.stops["count"] += 1; return
            self.burst = self.rng.randint(1, BURST); self.clear_since = t
        if t < self.next_drop or not self.free or len(self.pile()) >= self.max_pile + BURST:
            self.burst = self.burst if self.free and len(self.pile()) < self.max_pile + BURST else 0; return
        if (mine := [n for n in self.pile()]) and len(self.on_table()) < FEW + 1:
            got, _, now = await self.c.poses(mine); [self.note(n, q, now) for n, q in got.items()]  # fresh poses before anything is put near the table
        low = len(self.on_table()) < FEW; s = LOW_S if low else RELEASE_S
        over = [h + max(self.c.items[n]["size"]) / 2 for n in self.pile() for u, h in [L.up_slope(self.pose[n][0])] if -.30 < u - s < .35]  # what lies there already: set the item down above it
        n = self.free.pop(0); it = self.c.items[n]; l, w, h = it["size"]; width = L.CHUTE_X[1] - L.CHUTE_X[0]
        yaw = self.rng.uniform(-math.pi, math.pi) if l < .8 * width else self.rng.choice((-1, 1)) * math.pi / 2 + self.rng.uniform(-.3, .3); room = max(0., width / 2 - math.hypot(l, w) / 2)
        p = L.on_chute(s, h / 2 + RELEASE_H + min(max(over, default=0.), .30), L.FOOT[0] + self.rng.uniform(-room, room)); q = turned(yaw, self.rng.random() < .5, L.SLOPE); await self.c.put(n, p, q)
        t = self.c.now(); self.where[n], self.seen[n], self.pose[n] = "pile", t, (p, [[1, 0, 0], [0, 1, 0], [0, 0, 1]]); self.before[n] = t; self.n["fed"] += 1; self.burst -= 1; self.next_drop = t + (1.2 if low else BURST_GAP_S)

    blocked, crossed = True, False

    # ------------------------------------------------------------ one round
    async def step(self, feeding=True):
        await asyncio.gather(self.watch_eyes(), self.watch_pile(), self.watch_belts())  # side by side: each waits for the simulator most of the time
        if feeding:
            await self.feed()

    async def watch_eyes(self):
        t = self.c.now()
        if t - self.last_sync > SYNC_S:
            self.last_sync = t; await self.c.sync()
        if t - self.last_eye > EYE_S:
            self.last_eye = t; a = self.c.now(); r, ch = await asyncio.gather(self.c.eye("reader-eye"), self.c.eye("chute-eye")); m = (a + self.c.now()) / 2; self.counts = [*self.counts[-60:], (m, int(r["count"]), bool(r["blocked"]))]; self.blocked = bool(ch["blocked"])
            if self.blocked:
                self.clear_since = m
            self.crossed |= len(self.counts) > 1 and self.counts[-1][1] > self.counts[-2][1]

    async def watch_pile(self):
        t = self.c.now(); age = lambda n: t - self.seen[n]; due = [n for n in self.pile() if age(n) > (TABLE_S if L.up_slope(self.pose[n][0])[0] < .08 else PILE_S)]
        if self.crossed:  # something crossed: look at once who is missing from the pile
            self.crossed = False; due = [n for n in self.pile() if age(n) > .6]
        if due := sorted(due, key=age, reverse=True)[:12]:
            got, _, m = await self.c.poses(due); [self.note(n, q, m) for n, q in got.items() if n in self.where]

    async def watch_belts(self):
        t = self.c.now()
        if t - self.last_belt > BELT_S:
            self.last_belt = t; await self.read_belts(); await self.take_back()

    async def end(self):
        """Judge what is still on the belts, once everything in the pile has been read again."""
        t = self.c.now()
        while any(self.seen[n] < t for n in self.where if self.where[n] in ("pile", "belt")):
            names = [n for n in self.where if self.where[n] in ("pile", "belt") and self.seen[n] < t][:5]; got, _, m = await self.c.poses(names); [self.note(n, q, m) for n, q in got.items()]
        for n, r in list(self.riding.items()):
            if r["judged"] or (r["last"][1] > L.READER_Y):
                self.waiting.append(dict(item=n, end="belt", ride=self.riding.pop(n), t=t))
        await self.take_back(last=True)

    def result(self, minutes):
        n = self.n; left = n["left the pile"]; known = left - n["crossed, not judged"] - n[score.UNDECIDED]
        return dict(minutes=round(minutes, 2), singulated=n["singulated"], left_the_pile=left, share=round(n["singulated"] / known, 3) if known else None, per_minute=round(n["singulated"] / minutes, 1), backlog=len(self.pile()), counts=dict(n),
                    travel_mm={k: [round(1e3 * v) for v in (sorted(x)[len(x) // 2], max(x))] for k in sorted({k for k, _ in self.travel}) for x in [[m for q, m in self.travel if q == k]]})


async def main():
    a = argparse.ArgumentParser(); a.add_argument("--minutes", type=float, default=5.); a.add_argument("--seed", type=int, default=1); a.add_argument("--max-pile", type=int, default=MAX_PILE, help="for tests of the chute's eye"); a.add_argument("--events", help="also write every ITEM line to this file"); a = a.parse_args()
    c = await Station.connect(); await all_waiting(c); line = Line(c, random.Random(a.seed), a.max_pile); s0 = await c.sync(); e0 = (await c.eye("reader-eye"))["count"]; t0 = c.now(); calls = c.calls; wall = time.monotonic()
    while c.now() - t0 < a.minutes * 60:
        await line.step(); await asyncio.sleep(.02)
    rate = (c.calls - calls) / (time.monotonic() - wall); await line.end(); r = line.result((c.now() - t0) / 60); s = await c.sync(); r.update(eye_count=int((await c.eye("reader-eye"))["count"] - e0), commands_per_second=round(rate, 1), feed_stopped_by=dict(line.stops), real_time_factor=(s.get("perf") or {}).get("real_time_factor"))
    if a.events:
        Path(a.events).write_text("\n".join(json.dumps(v) for v in line.done) + "\n")
    print("RESULT", json.dumps(r), flush=True); await c.close()


async def all_waiting(c):
    """Start with every item in its waiting place, whatever an earlier run left behind."""
    for n in c.items:
        await c.park(n)


if __name__ == "__main__":
    asyncio.run(main())
