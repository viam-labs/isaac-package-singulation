"""Writes the machine config. usage: python scripts/build_config.py --org ORG_ID --package NAME --version V [--out machine.json]"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cell import items as I, layout as L, pool

W = "sim-world"; mm = lambda p: {k: round(v * 1e3, 2) for k, v in zip("xyz", p)}
ALONG_X = {"type": "ov_degrees", "value": {"x": 0, "y": 0, "z": 1, "th": 0}}


def eye(name, y, z, x0, x1):
    """A photo-eye whose beam runs along +x from x0 to x1."""
    return {"name": name, "model": "viam-labs:isaac-sim:photo_eye", "type": "sensor", "frame": {"parent": "world", "translation": mm((x0, y, z)), "orientation": ALONG_X}, "attributes": {"world": W, "range_m": round(x1 - x0, 3)}}


def camera(name, at, target, size, fov):
    return {"name": name, "model": "viam-labs:isaac-sim:camera", "type": "camera", "frame": {"parent": "world", "translation": mm(at)}, "attributes": {"world": W, "target": list(target), "width": size[0], "height": size[1], "fov_deg": fov}}


def down(name, at, size, fov):
    """A camera that looks straight down; the picture's width runs along the belt."""
    h = .5 ** .5; c = camera(name, at, (0, 0, 0), size, fov); del c["attributes"]["target"]; c["frame"]["orientation"] = {"type": "quaternion", "value": {"w": 0, "x": h, "y": h, "z": 0}}; return c


def config(org, package, version, module="0.0.8"):
    pkg = "${packages.archive.%s}" % package; props = []
    for k, it in enumerate(I.table()):
        p = {"type": "usd", "name": it["name"], "usd_path": f"{pkg}/item_{k:02d}.usda", "position": list(pool.park(k, it["size"][2]))}
        if it["kind"] == "flat":
            p["ccd"] = True
        props.append(p)
    _, ey, ez = L.on_chute(L.CHUTE_EYE_S, L.CHUTE_EYE_H); xm = sum(L.TABLE_X) / 2
    comps = [{"name": W, "model": "viam-labs:isaac-sim:world", "type": "generic", "attributes": {"headless": True, "livestream": False, "usd_stage": f"{pkg}/station.usda", "physics_dt": 1 / 120, "rendering_dt": 1 / 15, "real_time": True, "camera_idle_sec": .5, "render_quality": "default", "world_state_store": "", "props": props}},
             eye("chute-eye", ey, ez, L.CHUTE_X[0] + .006, L.CHUTE_X[1] - .006), eye("reader-eye", L.READER_Y, L.BELT_Z + L.READER_EYE_H, L.BELT_X[0] + .006, L.BELT_X[1] - .012),
             down("pile-camera", (xm, -.62, 2.05), (1920, 1200), 45.), down("belt-camera", (sum(L.BELT_X) / 2, .32, 1.90), (1920, 1200), 60.),
             camera("overview-camera", (-1.75, 2.15, 2.05), (.45, .25, .80), (1920, 1080), 58.), camera("close-camera", (-.55, .42, 1.55), (.45, -.50, .85), (1920, 1080), 50.), camera("reader-camera", (-.35, 1.55, 1.25), (.45, .72, .74), (1920, 1080), 45.)]
    return {"modules": [{"type": "registry", "name": "isaac-sim", "module_id": "viam-labs:isaac-sim", "version": module, "first_run_timeout": "2h0m0s"}], "packages": [{"name": package, "package": f"{org}/{package}", "type": "archive", "version": version}], "components": comps, "services": []}


if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("--org", required=True); a.add_argument("--package", required=True); a.add_argument("--version", required=True); a.add_argument("--module-version", default="0.0.8"); a.add_argument("--out", default="machine.json"); a = a.parse_args()
    c = config(a.org, a.package, a.version, a.module_version); Path(a.out).write_text(json.dumps(c, indent=1) + "\n"); print("wrote", a.out, len(c["components"]), "components,", len(c["components"][0]["attributes"]["props"]), "items")
