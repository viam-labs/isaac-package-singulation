"""The rule for a singulated item. Pure functions: poses in, verdicts out.

An item is singulated when it crosses the reader line (1) with its label down, (2) lying on the belt itself, (3) with the whole label over the belt,
and (4) with at least MIN_GAP of clear belt before and behind it."""
import numpy as np

from cell import items as I, layout as L

MAX_TILT = 30.          # degrees between the label's direction and straight down
ON_BELT = .004          # the lowest point is at most this far above the belt (the thinnest item is 8 mm)
MIN_GAP = .150          # clear belt to the next item; our choice
LABEL_UP, NOT_ON_BELT, LABEL_OFF, TOO_CLOSE, BYPASSED = "label up", "not on the belt", "label beside the belt", "too close", "did not cross the reader"
UNDECIDED = "gap too close to call"


def tilt(R):
    """Angle between the item's label face and straight down, degrees."""
    return float(np.degrees(np.arccos(np.clip(-R[2][2], -1, 1))))


def shape(it, p, R):
    """World points of the item's body and of its label's corners."""
    R = np.asarray(R, float); p = np.asarray(p, float); (lx, ly), (a, b), t = it["label"], I.LABEL, it["size"][2]
    lab = np.array([(lx + i * a / 2, ly + j * b / 2, t / 2) for i in (-1, 1) for j in (-1, 1)]); return I.points(it) @ R.T + p, lab @ R.T + p


def lying(it, p, R):
    """What is wrong with how the item lies: a list of reasons, empty if nothing is."""
    body, label = shape(it, p, R); out = []
    if tilt(R) > MAX_TILT:
        out.append(LABEL_UP)
    if body[:, 2].min() > L.BELT_Z + ON_BELT:
        out.append(NOT_ON_BELT)
    if label[:, 0].min() < L.BELT_X[0] or label[:, 0].max() > L.BELT_X[1]:
        out.append(LABEL_OFF)
    return out


def extent(it, p, R):
    """How far the item reaches along the belt before and behind its middle: (ahead, behind)."""
    y = shape(it, p, R)[0][:, 1] - p[1]; return float(y.max()), float(-y.min())


def gap(front, back):
    """Clear belt between two items that ride one behind the other. Each: (y of the middle at one and the same moment, (ahead, behind))."""
    return (front[0] - front[1][1]) - (back[0] + back[1][0])


def close(g, bound):
    """TOO_CLOSE, UNDECIDED or None for a measured gap whose error is at most bound."""
    return TOO_CLOSE if g + bound < MIN_GAP else UNDECIDED if g - bound < MIN_GAP else None


def singulated(reasons):
    return not reasons
