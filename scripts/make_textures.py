"""Draws every surface texture and label from random numbers and made-up text; no source images. usage: python scripts/make_textures.py [OUT_DIR]
Albedo maps are sRGB; roughness and normal maps are linear. All but the labels repeat both ways."""
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cell import items as I

ROOT = Path(__file__).resolve().parents[1]
CODE128 = ("212222 222122 222221 121223 121322 131222 122213 122312 132212 221213 221312 231212 112232 122132 122231 113222 123122 123221 223211 221132 221231 213212 223112 312131 311222 321122 321221 312212 322112 322211 212123 212321 232121 "
           "111323 131123 131321 112313 132113 132311 211313 231113 231311 112133 112331 132131 113123 113321 133121 313121 211331 231131 213113 213311 213131 311123 311321 331121 312113 312311 332111 314111 221411 431111 111224 111422 121124 121421 "
           "141122 141221 112214 112412 122114 122411 142112 142211 241211 221114 413111 241112 134111 111242 121142 121241 114212 124112 124211 411212 421112 421211 212141 214121 412121 111143 111341 131141 114113 114311 411113 411311 113141 114131 "
           "311141 411131 211412 211214 211232 2331112").split()


class Draw:
    def __init__(self, out):
        self.out = Path(out); self.out.mkdir(parents=True, exist_ok=True); self.r = np.random.default_rng(11)

    @staticmethod
    def blur(a, sx, sy):
        px, py = min(a.shape[1], int(3 * sx) + 2), min(a.shape[0], int(3 * sy) + 2); b = cv2.GaussianBlur(cv2.copyMakeBorder(a, py, py, px, px, cv2.BORDER_WRAP), (0, 0), sx, sigmaY=sy); return b[py:-py, px:-px]

    def noise(self, h, w, sx, sy=None):
        """Smooth repeating noise in -1..1 with features about (sx, sy) pixels across."""
        n = self.blur(self.r.standard_normal((h, w)).astype(np.float32), sx, sy or sx); return n / (np.abs(n).max() + 1e-9)

    def save(self, name, colour, rough, height, bump):
        gx, gy = ((np.roll(height, -1, a) - np.roll(height, 1, a)) * 4 * bump for a in (1, 0)); n = np.dstack([-gx, gy, np.ones_like(gx)]); n /= np.linalg.norm(n, axis=2, keepdims=True); u = lambda v: (np.clip(v, 0, 1) * 255).astype(np.uint8)
        cv2.imwrite(str(self.out / f"{name}_albedo.png"), u(colour)[..., ::-1]); cv2.imwrite(str(self.out / f"{name}_rough.png"), u(rough)); cv2.imwrite(str(self.out / f"{name}_normal.png"), u(n * .5 + .5)[..., ::-1])

    def scratches(self, h, w, n, spread, longest):
        """Fine straight scratches, mostly along x, that wrap round the edges."""
        a = np.zeros((h * 3, w * 3), np.float32)
        for _ in range(n):
            x, y, d, l = self.r.integers(w, 2 * w), self.r.integers(h, 2 * h), self.r.normal(0, spread), self.r.integers(20, longest); cv2.line(a, (int(x), int(y)), (int(x + l * np.cos(d)), int(y + l * np.sin(d))), float(self.r.uniform(.3, 1)), 1, cv2.LINE_AA)
        return np.max([a[i * h:(i + 1) * h, j * w:(j + 1) * w] for i in range(3) for j in range(3)], 0)

    def plain(self, name, base, size, spot, contrast, rough, rough_var, grain, bump, fibres=0):
        h = w = size; m = self.noise(h, w, spot) * contrast + self.r.standard_normal((h, w)).astype(np.float32) * contrast * .2; s = self.scratches(h, w, fibres, .5, 60) if fibres else 0.
        self.save(name, np.asarray(base, np.float32) * (1 + m - s * .10)[..., None], rough + self.noise(h, w, spot / 2) * rough_var, self.noise(h, w, grain) + s * .1, bump)

    def all(self):
        h, w = 1024, 1024; brushed = self.noise(h, w, 80, .7); s = self.scratches(h, w, 320, .35, 420); wear = np.clip(self.noise(h, w, 120) + .1, 0, 1)
        self.save("steel", np.full((h, w, 3), .56, np.float32) * (1 + brushed * .06 + s * .12 - wear * .08)[..., None], .36 + brushed * .05 + s * .12 + wear * .10, brushed * .4 - s * .5, .25)
        h, w = 512, 512; br = self.noise(h, w, 60, .6); self.save("alu", np.full((h, w, 3), .74, np.float32) * (1 + br * .02)[..., None], .36 + br * .03, br, .05)
        h, w = 640, 2048; y = np.linspace(-1, 1, h)[:, None]; lane = np.exp(-(y / .6) ** 4); st = self.noise(h, w, 300, 1.2); s = self.scratches(h, w, 90, .15, 380); weave = (np.sin(np.arange(w)[None] * np.pi / 3) * np.sin(np.arange(h)[:, None] * np.pi / 3)).astype(np.float32)
        self.save("belt", np.asarray((.050, .053, .056), np.float32) * (1 + st * .12 + lane * .15 + s * .5 + self.noise(h, w, 60) * .12)[..., None], .62 - lane * .14 + s * .1, weave * .12 + self.noise(h, w, 1.4) * .3, .45)
        self.plain("concrete", (.40, .395, .385), 1024, 60, .10, .62, .14, 3., .22)
        self.plain("card", (.62, .455, .295), 512, 40, .05, .82, .05, 1.2, .05, 160); self.plain("kraft", (.70, .50, .30), 512, 30, .05, .75, .05, 6., .18, 120); self.plain("paper", (.88, .87, .84), 512, 40, .025, .7, .05, 1.5, .15, 60)
        h = w = 1024; f = self.noise(h, w, 45) + self.noise(h, w, 18) * .5; crease = -np.abs(self.noise(h, w, 34)) * 2 - np.abs(self.noise(h, w, 60))  # film: soft waves and a few sharp creases
        self.save("poly", np.full((h, w, 3), .86, np.float32) * (1 + f * .03)[..., None], .32 + np.abs(f) * .06, f * 6. + crease * 5., .30)
        for k, it in enumerate(I.table()):
            cv2.imwrite(str(self.out / f"label_{k:02d}_albedo.png"), self.label(k))

    @staticmethod
    def bars(text):
        """Code 128, set B: module widths, dark first."""
        v = [104] + [ord(c) - 32 for c in text]; v += [(v[0] + sum(i * c for i, c in enumerate(v[1:], 1))) % 103, 106]; return [int(c) for x in v for c in CODE128[x]]

    def label(self, k):
        """75 x 50 mm at 16 pixels a millimetre."""
        w, h = 1200, 800; im = np.full((h, w), 246, np.uint8); T = lambda s, x, y, z, t: cv2.putText(im, s, (x, y), cv2.FONT_HERSHEY_SIMPLEX, z, 24, t, cv2.LINE_AA); cv2.rectangle(im, (14, 14), (w - 15, h - 15), 24, 6)
        T("PARCEL", 50, 110, 2.4, 9); T(f"NO {k:04d}", 760, 110, 2., 7); cv2.line(im, (14, 150), (w - 15, 150), 24, 6); T(f"TO  DOCK {1 + k % 12:02d}   ROUTE {chr(65 + k % 6)}{10 + k}", 50, 225, 1.7, 6); cv2.line(im, (14, 260), (w - 15, 260), 24, 4)
        text = f"PKG{k:07d}"; m = 6; b = self.bars(text); x = (w - sum(b) * m) // 2
        for i, n in enumerate(b):
            if i % 2 == 0:
                im[300:670, x:x + n * m] = 20
            x += n * m
        T(text, 360, 745, 2., 6); return im


if __name__ == "__main__":
    Draw(sys.argv[1] if len(sys.argv) > 1 else ROOT / "assets/tex").all(); print("textures written")
