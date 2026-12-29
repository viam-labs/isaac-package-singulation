import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
from pxr import Usd, UsdGeom, UsdPhysics

from cell import items as I, layout as L

ROOT = Path(__file__).resolve().parents[1]; A = ROOT / "assets"; T = I.table()


@pytest.mark.parametrize("k", range(len(T)))
def test_item_file(k):
    st = Usd.Stage.Open(str(A / f"item_{k:02d}.usda")); it = T[k]; root = st.GetDefaultPrim(); assert root.HasAPI(UsdPhysics.RigidBodyAPI) and Usd.ModelAPI(root).GetKind() == "component" and UsdPhysics.MassAPI(root).GetMassAttr().Get() == pytest.approx(it["mass"])
    body = np.array(UsdGeom.Mesh(st.GetPrimAtPath("/item/body")).GetPointsAttr().Get()); assert len(body) <= 60 and np.allclose(body.max(0) - body.min(0), it["size"], atol=1e-5) and np.allclose(body.max(0) + body.min(0), 0, atol=1e-5)
    m = UsdGeom.Mesh(st.GetPrimAtPath("/item/body")); idx = np.array(m.GetFaceVertexIndicesAttr().Get()); at = 0
    for n in m.GetFaceVertexCountsAttr().Get():  # convex: every point is on or behind every face, so the physical hull is the drawn body
        f = body[idx[at:at + n]]; at += n; u = np.cross(f[1] - f[0], f[2] - f[1]); u /= np.linalg.norm(u); assert ((body - f[0]) @ u).max() < 2e-4
    lab = np.array(UsdGeom.Mesh(st.GetPrimAtPath("/item/label")).GetPointsAttr().Get()); assert (np.abs(lab[:, :2]).max(0) <= np.array(I.flat_part(it)) / 2 + 1e-4).all() and (abs(lab[:, 2] - it["size"][2] / 2) < .001).all()
    for p in st.Traverse():
        for r in p.GetRelationships():
            assert all(str(t).startswith("/item") for t in r.GetTargets()), r


def test_item_table():
    assert len(T) == 40 and [it["name"] for it in T] == [f"i{k:02d}" for k in range(40)] and all(.10 <= it["size"][0] <= .35 and it["size"][1] >= .08 and it["size"][2] >= .008 and .03 <= it["mass"] <= 1 for it in T) and T == I.draw()


def test_nothing_points_outside():
    for f in A.glob("*.usda"):
        for ref in re.findall(r"@([^@]*)@", f.read_text()):
            assert ref == "OmniPBR.mdl" or (ref.startswith("./tex/") and (A / ref).exists()), (f.name, ref)


def test_colliders_that_items_land_on_are_thick():
    st = Usd.Stage.Open(str(A / "station.usda")); C = UsdGeom.BBoxCache(0, ["default"])
    for p in ("/World/floor", "/World/table/top", "/World/chute/bed", "/World/belt1", "/World/belt2", "/World/bin/floor"):
        q = st.GetPrimAtPath(p); assert q.HasAPI(UsdPhysics.CollisionAPI), p; s = np.array(C.ComputeUntransformedBound(q).ComputeAlignedRange().GetSize()); s = s * ([v for o in UsdGeom.Xformable(q).GetOrderedXformOps() if "scale" in o.GetName() for v in [o.Get()]] or [(1, 1, 1)])[0]; assert min(s) >= L.THICK - 1e-6, (p, s)
    for p in st.Traverse():
        assert not (str(p.GetPath()).startswith("/World/dress") and p.HasAPI(UsdPhysics.CollisionAPI))


def test_belts():
    st = Usd.Stage.Open(str(A / "station.usda"))
    for b in ("/World/belt1", "/World/belt2"):
        q = st.GetPrimAtPath(b); assert tuple(q.GetAttribute("physxSurfaceVelocity:surfaceVelocity").Get()) == (0, L.BELT_V, 0) and UsdPhysics.RigidBodyAPI(q).GetKinematicEnabledAttr().Get()


def test_config_is_what_the_script_writes(tmp_path):
    f = ROOT / "machine.json"
    if not f.exists():
        pytest.skip("machine.json not written yet")
    c = json.loads(f.read_text()); org, name = c["packages"][0]["package"].split("/"); out = tmp_path / "m.json"; subprocess.run([sys.executable, str(ROOT / "scripts/build_config.py"), "--org", org, "--package", name, "--version", c["packages"][0]["version"], "--out", str(out)], check=True, capture_output=True); assert json.loads(out.read_text()) == c
