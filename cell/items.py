"""The items: 40 parcels, each with its own size and mass. Rigid bodies; origin in the middle, length along x, width along y, label on the +z face.

Average size and mass follow published figures for live small mail (Schadler et al. 2022, see README: mean 240 x 180 x 40 mm, 300 g), cut to 100-350 mm and 1 kg.
The mix of kinds is a guess from public videos of such stations. Real mailers bend; these do not."""
import json
import math
from pathlib import Path

import numpy as np

FILE = Path(__file__).resolve().parent / "items.json"
KINDS = dict(mailer=24, carton=10, flat=3, padded=3)
MATERIAL = dict(mailer="poly", carton="card", flat="kraft", padded="kraft")
LABEL = (.075, .050)                      # printed label, long side along x
SEED = 7


def draw(seed=SEED):
    """The table of items. Written to cell/items.json by scripts/build_assets.py; everything else reads that file."""
    r = np.random.default_rng(seed); out = []
    for kind, n in KINDS.items():
        while n:
            l = .24 * math.exp(r.normal(0, .28)); w = l * float(np.clip(r.normal(.74, .10), .5, .95))
            t = {"mailer": lambda: float(np.clip(.035 * math.exp(r.normal(0, .45)), .012, .080)), "carton": lambda: float(np.clip(l * r.uniform(.2, .6), .03, .14)), "flat": lambda: .008, "padded": lambda: float(r.uniform(.010, .022))}[kind]()
            typical = {"mailer": (.22, .035), "carton": (.33, .08), "flat": (.06, .008), "padded": (.11, .013)}[kind]
            m = max(.03, typical[0] * (l * w * t / (.24 * .18 * typical[1])) ** .6 * math.exp(r.normal(0, .5)))
            if .10 <= l <= .35 and w >= .08 and m <= 1.:
                n -= 1; out.append(dict(kind=kind, material=MATERIAL[kind], size=[round(l, 3), round(w, 3), round(t, 3)], mass=round(m, 3)))
    r.shuffle(out)
    for i, it in enumerate(out):
        a, b = flat_part(it); it["name"] = f"i{i:02d}"; it["label"] = [round(float(r.uniform(-1, 1) * max(0, s - e - .004) / 2), 4) for s, e in zip((a, b), LABEL)]
    return out


def table():
    return json.loads(FILE.read_text())


def bulge(it):
    """How far the flat middle of the top and bottom faces stays inside the outline."""
    return 0. if it["kind"] == "carton" else .002 if it["kind"] == "flat" else min(.14 * it["size"][1], it["size"][2] * .9)


def flat_part(it):
    e = bulge(it); return it["size"][0] - 2 * e, it["size"][1] - 2 * e


def outline(l, w, corner):
    """12 points of a rectangle with rounded corners (4 if corner is 0), counter-clockwise."""
    if corner <= 0:
        return [(-l / 2, -w / 2), (l / 2, -w / 2), (l / 2, w / 2), (-l / 2, w / 2)]
    out = []
    for cx, cy, a0 in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)):
        out += [(cx * (l / 2 - corner) + corner * math.cos(math.radians(a0 + d)), cy * (w / 2 - corner) + corner * math.sin(math.radians(a0 + d))) for d in (0, 45, 90)]
    return out


def layers(it):
    """The body as polygons at rising heights: [(points, z)]. Convex, at most 60 points, so that the physics engine takes the hull as it is."""
    l, w, t = it["size"]
    if it["kind"] == "carton":
        return [(outline(l, w, 0), -t / 2), (outline(l, w, 0), t / 2)]
    e = bulge(it); c = .012 if it["kind"] == "flat" else .15 * w
    return [(outline(l - 2 * e * k, w - 2 * e * k, c * (1 - .3 * k)), z * t) for k, z in ((1., -.5), (.28, -.33), (0., 0.), (.28, .33), (1., .5))]


def points(it):
    """Corner points of the body, (n, 3)."""
    return np.array([(x, y, z) for poly, z in layers(it) for x, y in poly])
