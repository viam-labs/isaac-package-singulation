"""The scoring script against a stand-in for the simulator, with the items put on the belt as scripts/place.py does."""
import importlib.util
import random
import sys
from pathlib import Path

import pytest

from cell import layout as L, score
from tests.fake import Fake, run


def load(name):
    s = importlib.util.spec_from_file_location(name, Path(__file__).resolve().parents[1] / "scripts" / f"{name}.py"); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m


line, place = load("line"), load("place")


def play(case, n=10, pitch=1.4, shared=False, bound=.05):
    """Everything starts on the table, one script puts items down and the other keeps the score."""
    c = Fake(shared); k = line.Line(c, random.Random(1), log=lambda *a, **b: None); names = list(c.items)[:2 * n if case in place.PAIRS else n]

    async def go():
        for m in names:
            c.p[m] = [.445, -.35, L.TABLE_Z + c.items[m]["size"][2] / 2]; k.where[m], k.seen[m], k.pose[m] = "pile", 0., (c.p[m], [[1, 0, 0], [0, 1, 0], [0, 0, 1]]); k.free.remove(m)
        t = 1.
        for i in range(n):
            if case in place.PAIRS:
                m = names[2 * i:2 * i + 2]; its = [c.items[x] for x in m]
                if case == "stacked" and its[0]["size"][0] * its[0]["size"][1] < its[1]["size"][0] * its[1]["size"][1]:
                    m, its = m[::-1], its[::-1]
                todo = place.pair(case, *its, bound)
            else:
                m = [names[i]]; todo = [place.on_belt(c.items[m[0]], 1.35 if case == "past" else .10, label_down=case != "up")]
            c.script.append((t, lambda m=m, todo=todo: [(c.p.__setitem__(x, list(w[0])), c.q.__setitem__(x, w[1])) for x, w in zip(m, todo)])); t += pitch / L.BELT_V * (2 if case in place.PAIRS else 1)
        while c.t < t + 14:
            await k.step(feeding=False); c.move(.02)
        await k.end()
    run(go()); return k


@pytest.mark.parametrize("shared", (False, True))
def test_good_items_are_singulated(shared):
    k = play("good", shared=shared); assert k.n["singulated"] == 10 and k.n["left the pile"] == 10 and k.c.eyes == 10


@pytest.mark.parametrize("case,reason,share", (("up", score.LABEL_UP, 1.), ("past", score.BYPASSED, 1.), ("stacked", score.NOT_ON_BELT, .5), ("close", score.TOO_CLOSE, 1.)))
def test_wrong_ones_get_the_right_reason(case, reason, share):
    k = play(case); n = len(k.done); assert n == (20 if case in place.PAIRS else 10) and sum(reason in v["reasons"] for v in k.done) == share * n and (case == "stacked" or k.n["singulated"] == 0)


@pytest.mark.parametrize("case", ("near-below", "near-above"))
@pytest.mark.parametrize("shared", (False, True))
def test_near_the_limit_nothing_is_judged_wrong(case, shared):
    k = play(case, shared=shared); wrong = [v for v in k.done if (score.TOO_CLOSE in v["reasons"]) != (case == "near-below") and not v.get("undecided") and not v.get("unjudged")]; assert len(k.done) == 20 and not wrong and k.n["crossed, not judged"] == 0


def test_the_script_leaves_the_pile_alone():
    c = Fake(); k = line.Line(c, random.Random(2), log=lambda *a, **b: None); touched = []; put = c.put

    async def watch(n, p, q):
        touched.append((n, k.where.get(n))); await put(n, p, q)
    c.put = watch

    async def go():
        while c.t < 60:
            await k.step(); c.move(.02)
    run(go()); assert k.n["fed"] >= line.MAX_PILE and len(k.pile()) <= line.MAX_PILE + line.BURST and k.n["left the pile"] == 0 and all(w is None for _, w in touched)
