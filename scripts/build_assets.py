"""Writes everything under assets/ from the code: python scripts/build_assets.py [--redraw-items]
--redraw-items draws the item table cell/items.json anew from its seed; without it the table is taken as it is."""
import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from cell import items as I, usd

a = argparse.ArgumentParser(); a.add_argument("--redraw-items", action="store_true"); a = a.parse_args(); out = ROOT / "assets"
if a.redraw_items or not I.FILE.exists():
    I.FILE.write_text("[\n" + ",\n".join(" " + json.dumps(x) for x in I.draw()) + "\n]\n")
for f in [*out.glob("*.usda"), *out.glob("tex/*.png")]:
    f.unlink()
usd.station_file(out / "station.usda"); T = I.table()
for k, it in enumerate(T):
    usd.item_file(out / f"item_{k:02d}.usda", k, it)
subprocess.run([sys.executable, str(ROOT / "scripts/make_textures.py"), str(out / "tex")], check=True); print("station and", len(T), "items,", round(sum(f.stat().st_size for f in out.rglob("*") if f.is_file()) / 1e6, 1), "MB")
