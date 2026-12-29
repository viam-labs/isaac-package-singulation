import math

import pytest

from cell import items as I, layout as L, pool, score
from cell.client import matrix, place_of, turned

T = {it["name"]: it for it in I.table()}; BOX = next(it for it in T.values() if it["kind"] == "carton"); FLAT = next(it for it in T.values() if it["kind"] == "flat"); XM = sum(L.BELT_X) / 2


def lie(it, down=True, x=None, z=0., tip=0.):
    R = matrix(turned(0., down)); c, s = math.cos(tip), math.sin(tip); R = [[sum(a * R[k][j] for k, a in enumerate(row)) for j in range(3)] for row in ([1, 0, 0], [0, c, -s], [0, s, c])]
    low = min(sum(R[2][k] * q[k] for k in range(3)) for q in I.points(it)); return (XM if x is None else x, .5, L.BELT_Z - low + z), R


@pytest.mark.parametrize("name", list(T))
def test_label_down_on_the_belt_is_right(name):
    assert score.lying(T[name], *lie(T[name])) == []


@pytest.mark.parametrize("name", list(T))
def test_label_up(name):
    assert score.lying(T[name], *lie(T[name], down=False)) == [score.LABEL_UP]


def test_tilt_limit():
    assert score.LABEL_UP not in score.lying(BOX, *lie(BOX, tip=math.radians(29))) and score.LABEL_UP in score.lying(BOX, *lie(BOX, tip=math.radians(31)))


def test_on_another_item():
    assert score.lying(BOX, *lie(BOX, z=.0035)) == [] and score.lying(BOX, *lie(BOX, z=FLAT["size"][2])) == [score.NOT_ON_BELT]


def test_label_beside_the_belt():
    p, R = lie(BOX); _, lab = score.shape(BOX, p, R); inside = L.BELT_X[1] - lab[:, 0].max()
    assert score.LABEL_OFF not in score.lying(BOX, (p[0] + inside - .001, *p[1:]), R) and score.LABEL_OFF in score.lying(BOX, (p[0] + inside + .001, *p[1:]), R)


def test_gap_uses_the_turned_outline():
    R0, R90 = matrix(turned(0., True)), matrix(turned(math.pi / 2, True)); l, w, _ = BOX["size"]
    assert score.gap((1., score.extent(BOX, (0, 0, 0), R0)), (0., score.extent(BOX, (0, 0, 0), R0))) == pytest.approx(1 - w) and score.gap((1., score.extent(BOX, (0, 0, 0), R90)), (0., score.extent(BOX, (0, 0, 0), R0))) == pytest.approx(1 - w / 2 - l / 2)


def test_close():
    assert score.close(.10, .02) == score.TOO_CLOSE and score.close(.14, .02) == score.UNDECIDED and score.close(.16, .02) == score.UNDECIDED and score.close(.18, .02) is None


def test_places():
    it = BOX; assert place_of(it, *lie(it)) == "belt" and place_of(it, (.45, -.3, L.TABLE_Z + .1), lie(it)[1]) == "pile" and place_of(it, (.45, 3.6, .4), lie(it)[1]) == "bin" and place_of(it, (-.3, .5, .1), lie(it)[1]) == "floor"
    assert place_of(it, (.45, .3, 1.3), lie(it)[1]) == "pile"  # in the air above the belt
    assert place_of(it, (.45, 3.4, .74), lie(it)[1]) == "belt" and place_of(it, (.45, 3.5, L.BELT_Z - .015), lie(it)[1]) == "belt"  # tipping off its end into the bin


def test_waiting_places_are_clear_of_each_other_and_touch_the_floor():
    P = [pool.park(k, it["size"][2]) for k, it in enumerate(T.values())]
    assert all(abs(p[2] - it["size"][2] / 2) < .001 for p, it in zip(P, T.values())) and all(math.dist(a[:2], b[:2]) > .39 for i, a in enumerate(P) for b in P[:i]) and max(max(it["size"][:2]) for it in T.values()) < .39 and min(p[0] for p in P) - .2 > 3.26
