"""Builders for the USD files of the station and the items. Needs usd-core and numpy; PhysX settings are written by attribute name.
The basic helpers come from github.com/viam-labs/isaac-conveyor-tray-packing (Apache 2.0)."""
import math

import numpy as np
from pxr import Gf, Kind, Sdf, Usd, UsdGeom, UsdLux, UsdPhysics, UsdShade

from cell import items as I, layout as L

# Friction. Two touching surfaces get the average of their values. Steel and items are chosen so that item on steel gives the published dynamic values for a smooth plate
# (poly .29, card .22, kraft .19); the belt gives .46, .39 and .36 (published .39, .43, .54). Item on item is .17-.37.
FRICTION = dict(steel=.21, belt=.55, wall=.15, floor=.6, poly=.37, card=.23, kraft=.17)
TEX = "./tex/"


def new_stage(path, root):
    st = Usd.Stage.CreateNew(str(path)); UsdGeom.SetStageMetersPerUnit(st, 1); UsdGeom.SetStageUpAxis(st, UsdGeom.Tokens.z); st.SetDefaultPrim(UsdGeom.Xform.Define(st, root).GetPrim()); return st


def physx(prim, api, **attrs):
    prim.AddAppliedSchema(api); T = Sdf.ValueTypeNames
    for k, v in attrs.items():
        t = T.Bool if isinstance(v, bool) else T.Int if isinstance(v, int) else T.Float if isinstance(v, float) else T.Token if isinstance(v, str) else T.Vector3f; prim.CreateAttribute(k, t, False).Set(v)


def material(st, path, mu):
    m = UsdShade.Material.Define(st, path); a = UsdPhysics.MaterialAPI.Apply(m.GetPrim()); a.CreateStaticFrictionAttr(mu * 1.1); a.CreateDynamicFrictionAttr(mu); a.CreateRestitutionAttr(0.)
    physx(m.GetPrim(), "PhysxMaterialAPI", **{"physxMaterial:frictionCombineMode": "average"}); return m


def collide(prim, mat, contact=.002):
    UsdPhysics.CollisionAPI.Apply(prim); physx(prim, "PhysxCollisionAPI", **{"physxCollision:contactOffset": float(contact), "physxCollision:restOffset": 0.})
    UsdShade.MaterialBindingAPI.Apply(prim).Bind(mat, UsdShade.Tokens.weakerThanDescendants, "physics")


def moving_surface(prim, v):
    """A belt is a body that stays put while its surface carries what lies on it."""
    UsdPhysics.RigidBodyAPI.Apply(prim).CreateKinematicEnabledAttr(True)
    physx(prim, "PhysxSurfaceVelocityAPI", **{"physxSurfaceVelocity:surfaceVelocityEnabled": True, "physxSurfaceVelocity:surfaceVelocityLocalSpace": False, "physxSurfaceVelocity:surfaceVelocity": Gf.Vec3f(*map(float, v))})


def box(st, path, c, size, mat=None, look=None, turn=0.):
    """A box centred at c, turned by `turn` radians about x."""
    b = UsdGeom.Cube.Define(st, path); b.CreateSizeAttr(1.); b.CreateExtentAttr([Gf.Vec3f(-.5), Gf.Vec3f(.5)]); b.AddTranslateOp().Set(Gf.Vec3d(*map(float, c)))
    b.AddOrientOp().Set(Gf.Quatf(math.cos(turn / 2), math.sin(turn / 2), 0, 0)); b.AddScaleOp().Set(Gf.Vec3f(*map(float, size)))
    if mat is not None:
        collide(b.GetPrim(), mat)
    if look is not None:
        bind(b, look)
    return b


def bind(geom, look):
    UsdShade.MaterialBindingAPI.Apply(geom.GetPrim()).Bind(look)


def solid(layers):
    """Points and faces of the convex solid through polygons at rising heights."""
    n, k = len(layers[0][0]), len(layers); pts = [(float(x), float(y), float(z)) for poly, z in layers for x, y in poly]
    return pts, [list(range(n - 1, -1, -1)), list(range((k - 1) * n, k * n))] + [[j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i] for j in range(k - 1) for i in range(n)]


def mesh(st, path, pts, faces, uv=None, normals=None, look=None):
    m = UsdGeom.Mesh.Define(st, path); m.CreatePointsAttr([Gf.Vec3f(*map(float, p)) for p in pts]); m.CreateFaceVertexCountsAttr([len(f) for f in faces]); m.CreateFaceVertexIndicesAttr([i for f in faces for i in f]); m.CreateSubdivisionSchemeAttr("none")
    a = np.array(pts, float); m.CreateExtentAttr([Gf.Vec3f(*map(float, a.min(0))), Gf.Vec3f(*map(float, a.max(0)))])
    if uv is not None:
        UsdGeom.PrimvarsAPI(m).CreatePrimvar("st", Sdf.ValueTypeNames.TexCoord2fArray, UsdGeom.Tokens.faceVarying).Set([Gf.Vec2f(*map(float, q)) for q in uv])
    if normals is not None:
        m.CreateNormalsAttr([Gf.Vec3f(*map(float, n)) for n in normals]); m.SetNormalsInterpolation(UsdGeom.Tokens.faceVarying)
    if look is not None:
        bind(m, look)
    return m


def hull(m, mat):
    collide(m.GetPrim(), mat); UsdPhysics.MeshCollisionAPI.Apply(m.GetPrim()).CreateApproximationAttr("convexHull")


def surface(st, path, colour, rough=.5, metal=0., glow=None):
    m = UsdShade.Material.Define(st, path); sh = UsdShade.Shader.Define(st, path + "/s"); sh.CreateIdAttr("UsdPreviewSurface"); T = Sdf.ValueTypeNames
    sh.CreateInput("diffuseColor", T.Color3f).Set(Gf.Vec3f(*colour)); sh.CreateInput("roughness", T.Float).Set(float(rough)); sh.CreateInput("metallic", T.Float).Set(float(metal))
    if glow is not None:
        sh.CreateInput("emissiveColor", T.Color3f).Set(Gf.Vec3f(*glow))
    m.CreateSurfaceOutput().ConnectToSource(sh.ConnectableAPI(), "surface"); return m


def pbr(st, path, tex, tint=None, rough=.5, metal=0., bump=1., tile=None, maps=True):
    """OmniPBR material (named, not copied: the renderer supplies it). tile: size in metres of one texture tile, laid on by position; None: by the mesh's own coordinates."""
    m = UsdShade.Material.Define(st, path); sh = UsdShade.Shader.Define(st, path + "/s"); sh.CreateImplementationSourceAttr(UsdShade.Tokens.sourceAsset); sh.SetSourceAsset(Sdf.AssetPath("OmniPBR.mdl"), "mdl"); sh.SetSourceAssetSubIdentifier("OmniPBR", "mdl"); T = Sdf.ValueTypeNames

    def put(k, t, v, space=None):
        a = sh.CreateInput(k, t); a.Set(v); a.GetAttr().SetColorSpace(space) if space else None

    put("reflection_roughness_constant", T.Float, float(rough)); put("metallic_constant", T.Float, float(metal)); put("diffuse_texture", T.Asset, Sdf.AssetPath(f"{TEX}{tex}_albedo.png"), "sRGB")
    if tint is not None:
        put("diffuse_tint", T.Color3f, Gf.Vec3f(*tint))
    if maps:
        put("reflectionroughness_texture", T.Asset, Sdf.AssetPath(f"{TEX}{tex}_rough.png"), "raw"); put("reflection_roughness_texture_influence", T.Float, 1.); put("normalmap_texture", T.Asset, Sdf.AssetPath(f"{TEX}{tex}_normal.png"), "raw"); put("bump_factor", T.Float, float(bump))
    if tile:
        put("project_uvw", T.Bool, True); put("world_or_object", T.Bool, True); put("texture_scale", T.Float2, Gf.Vec2f(1 / tile, 1 / tile))
    for out in ("Surface", "Displacement", "Volume"):
        getattr(m, f"Create{out}Output")("mdl").ConnectToSource(sh.ConnectableAPI(), "out")
    return m


# ---------------------------------------------------------------- items

TINT = dict(mailer=((.42, .44, .47), (.86, .87, .88), (.16, .17, .19), (.55, .60, .66)), carton=((1, 1, 1), (.92, .90, .88), (1.05, 1.0, .95)), flat=((.95, .94, .90),), padded=((1., .97, .92),))
SKIN = dict(mailer=("poly", .30), carton=("card", .30), flat=("paper", .30), padded=("kraft", .25))


def item_file(path, k, it):
    """One item as its own file: the root is the body, and its physics material and looks are inside it, because a prop loses whatever it refers to outside itself."""
    st = new_stage(path, "/item"); root = st.GetDefaultPrim(); Usd.ModelAPI(root).SetKind(Kind.Tokens.component); l, w, t = it["size"]
    UsdPhysics.RigidBodyAPI.Apply(root); m = UsdPhysics.MassAPI.Apply(root); m.CreateMassAttr(float(it["mass"])); m.CreateCenterOfMassAttr(Gf.Vec3f(0, 0, 0)); m.CreateDiagonalInertiaAttr(Gf.Vec3f(*[float(it["mass"] * v / 12) for v in (w * w + t * t, l * l + t * t, l * l + w * w)])); m.CreatePrincipalAxesAttr(Gf.Quatf(1))
    # never asleep: a body that has fallen asleep while something held it stays hanging in the air when it is let go
    physx(root, "PhysxRigidBodyAPI", **{"physxRigidBody:solverPositionIterationCount": 8, "physxRigidBody:solverVelocityIterationCount": 1, "physxRigidBody:maxDepenetrationVelocity": 1., "physxRigidBody:sleepThreshold": 0., "physxRigidBody:stabilizationThreshold": 0.})
    phys = material(st, "/item/phys", FRICTION[it["material"]]); UsdGeom.Scope.Define(st, "/item/looks"); tex, tile = SKIN[it["kind"]]; skin = pbr(st, "/item/looks/skin", tex, tint=TINT[it["kind"]][k % len(TINT[it["kind"]])]); lab = pbr(st, "/item/looks/label", f"label_{k:02d}", rough=.45, maps=False)
    pts, faces = solid(I.layers(it)); P = np.array(pts); fn = []
    for f in faces:
        n = np.cross(P[f[1]] - P[f[0]], P[f[2]] - P[f[1]]); fn.append(n / np.linalg.norm(n))
    vn = np.zeros_like(P)
    for f, n in zip(faces[2:], fn[2:]):
        vn[f] += n
    round_ = it["kind"] in ("mailer", "padded"); uv, nor = [], []
    for j, (f, n) in enumerate(zip(faces, fn)):
        a = int(np.argmax(np.abs(n))); u, v = [q for q in range(3) if q != a]; uv += [(P[i][u] / tile + k * .37, P[i][v] / tile + k * .21) for i in f]
        for i in f:  # soft items: normals flow over the sides; the middle of the top and bottom stays flat
            q = vn[i] / np.linalg.norm(vn[i]) + (0 if j > 1 else n * 1.2) if round_ else n; nor.append(q / np.linalg.norm(q))
    hull(mesh(st, "/item/body", pts, faces, uv, nor, skin), phys); (x, y), (a, b), z = it["label"], I.LABEL, t / 2 + .0003
    mesh(st, "/item/label", [(x - a / 2, y - b / 2, z), (x + a / 2, y - b / 2, z), (x + a / 2, y + b / 2, z), (x - a / 2, y + b / 2, z)], [[0, 1, 2, 3]], [(0, 0), (1, 0), (1, 1), (0, 1)], look=lab)
    if it["kind"] == "carton":  # packing tape over the middle, under the label
        tape = surface(st, "/item/looks/tape", (.50, .38, .22), .22); h = .024; z = t / 2 + .00015
        mesh(st, "/item/tape", [(-l / 2, -h, z), (l / 2, -h, z), (l / 2, h, z), (-l / 2, h, z)], [[0, 1, 2, 3]], look=tape); mesh(st, "/item/tape_under", [(-l / 2, h, -z), (l / 2, h, -z), (l / 2, -h, -z), (-l / 2, -h, -z)], [[0, 1, 2, 3]], look=tape)
    st.GetRootLayer().Save()


# ---------------------------------------------------------------- station

def belt(st, path, y0, y1, mat, look):
    """A belt body with rounded-off ends (10 mm chamfers), so that nothing catches where one belt hands over to the next."""
    (x0, x1), z, t, c = L.BELT_X, L.BELT_Z, L.THICK, .008; r = lambda a, b: [(x0, a), (x1, a), (x1, b), (x0, b)]
    pts, faces = solid([(r(y0 + c, y1 - c), z - t), (r(y0, y1), z - c), (r(y0 + c, y1 - c), z)]); uv = [((pts[i][1]) / 1.9, (pts[i][0] - x0) / (x1 - x0)) for f in faces for i in f]
    m = mesh(st, path, pts, faces, uv, look=look); hull(m, mat); moving_surface(m.GetPrim(), (0, L.BELT_V, 0)); return m


def station_file(path):
    """Everything that does not move by itself. Root /World: the module puts the items under it."""
    st = new_stage(path, "/World"); P = {k: material(st, f"/World/phys/{k}", FRICTION[k]) for k in ("steel", "belt", "wall", "floor")}; K = looks(st); T = L.THICK
    box(st, "/World/floor", (0, 0, -.10), (40, 40, .20), P["floor"], K["concrete"])
    (x0, x1), (y0, y1), xm = L.TABLE_X, L.TABLE_Y, sum(L.TABLE_X) / 2; w = x1 - x0; up = (0, math.sin(L.SLOPE), math.cos(L.SLOPE))
    box(st, "/World/table/top", (xm, (y0 + y1) / 2, L.TABLE_Z - T / 2), (w, y1 - y0, T), P["steel"], K["steel"])
    for name, x, h in (("near", x0 - .006, .080), ("far", x1 + .006, .230)):
        box(st, f"/World/table/lip_{name}", (x, (y0 + y1) / 2, L.TABLE_Z + h / 2 - .03), (.012, y1 - y0, h + .06), P["wall"], K["steel"])
    box(st, "/World/chute/bed", L.on_chute(L.CHUTE_LEN / 2, -T / 2), (w + .016, L.CHUTE_LEN, T), P["steel"], K["steel"], -L.SLOPE)
    s0 = L.CHUTE_MOUTH; ln = L.CHUTE_LEN - s0
    for name, x in (("near", x0 - .004), ("far", x1 + .004)):
        box(st, f"/World/chute/wall_{name}", L.on_chute(s0 + ln / 2, L.CHUTE_WALL / 2 - .01, x), (.008, ln, L.CHUTE_WALL + .02), P["wall"], K["steel"], -L.SLOPE)
    for name, (a, b) in (("belt1", L.BELT1_Y), ("belt2", L.BELT2_Y)):
        belt(st, f"/World/{name}", a, b, P["belt"], K["belt"])
        for side, x in (("near", L.BELT_X[0] - .008), ("far", L.BELT_X[1] + .008)):
            box(st, f"/World/rails/{name}_{side}", (x, (a + b) / 2, L.BELT_Z + .01), (.012, b - a, .07), P["wall"], K["alu"])
    (bx0, bx1), (by0, by1), bz, bt = L.BIN["x"], L.BIN["y"], L.BIN["floor"], L.BIN["top"]; cx, cy, h = (bx0 + bx1) / 2, (by0 + by1) / 2, bt - bz
    box(st, "/World/bin/floor", (cx, cy, bz - .06), (bx1 - bx0 + .08, by1 - by0 + .08, .12), P["floor"], K["blue"])
    for name, c, s in (("a", (bx0 - .02, cy), (.04, by1 - by0 + .08)), ("b", (bx1 + .02, cy), (.04, by1 - by0 + .08)), ("c", (cx, by0 - .02), (bx1 - bx0, .04)), ("d", (cx, by1 + .02), (bx1 - bx0, .04))):
        top = h + (.25 if name == "d" else 0)  # the far wall is higher: it stops what comes off the belt
        box(st, f"/World/bin/{name}", (*c, bz + top / 2), (*s, top), P["wall"], K["blue"])
    dress(st, K); st.GetRootLayer().Save()


def looks(st):
    UsdGeom.Scope.Define(st, "/World/looks"); p = "/World/looks/"
    return dict(steel=pbr(st, p + "steel", "steel", metal=.75, bump=.4, tile=.7), alu=pbr(st, p + "alu", "alu", metal=.45, tile=.33), belt=pbr(st, p + "belt", "belt", bump=.8), concrete=pbr(st, p + "concrete", "concrete", tile=1.6), card=pbr(st, p + "card", "card", tile=.6),
                blue=surface(st, p + "blue", (.05, .16, .38), .45), dark=surface(st, p + "dark", (.03, .03, .035), .5), frame=surface(st, p + "frame", (.10, .20, .33), .4, .2), yellow=surface(st, p + "yellow", (.90, .62, .04), .6), wall=surface(st, p + "wall", (.70, .71, .72), .9),
                rack=surface(st, p + "rack", (.04, .12, .32), .45, .2), beam=surface(st, p + "beam", (.80, .30, .04), .45, .1), lamp=surface(st, p + "lamp", (.9, .9, .9), .5, 0., (6., 6., 5.8)), red=surface(st, p + "red", (.5, .02, .02), .3, 0., (2.5, .05, .05)), green=surface(st, p + "green", (.02, .4, .08), .3, 0., (.1, 2., .3)))


def dress(st, K):
    """Everything that is only seen: frames, legs, rollers, reader, hall, racks, lights."""
    n = [0]; UsdGeom.Xform.Define(st, "/World/dress")

    def B(name, c, size, look, turn=0.):
        n[0] += 1; box(st, f"/World/dress/{name}_{n[0]}", c, size, None, K[look], turn)

    def cyl(name, c, r, h, axis, look):
        n[0] += 1; b = UsdGeom.Cylinder.Define(st, f"/World/dress/{name}_{n[0]}"); b.CreateRadiusAttr(float(r)); b.CreateHeightAttr(float(h)); b.CreateAxisAttr(axis); b.AddTranslateOp().Set(Gf.Vec3d(*map(float, c))); e = [r, r, r]; e["XYZ".index(axis)] = h / 2; b.CreateExtentAttr([Gf.Vec3f(*[-float(v) for v in e]), Gf.Vec3f(*map(float, e))]); bind(b, K[look])

    (x0, x1), (y0, y1), xm = L.TABLE_X, L.TABLE_Y, sum(L.TABLE_X) / 2
    for x in (x0 + .03, x1 - .03):  # table and chute stand on frames
        for y in (y0 + .03, y1 - .03):
            B("leg", (x, y, .35), (.05, .05, .70), "frame"); B("foot", (x, y, .006), (.11, .11, .012), "dark")
        for s in (.45, 1.15):
            _, y, z = L.on_chute(s, -L.THICK); B("post", (x, y, z / 2), (.05, .05, z), "frame"); B("foot", (x, y, .006), (.11, .11, .012), "dark")
        B("stringer", L.on_chute(L.CHUTE_LEN / 2, -L.THICK - .03, x), (.05, L.CHUTE_LEN - .1, .06), "frame", -L.SLOPE)
    for y in (y0 + .03, y1 - .03):
        B("tie", (xm, y, .18), (x1 - x0, .04, .04), "frame")
    B("feed_hood", L.on_chute(1.36, .13), (x1 - x0 + .10, .16, .36), "frame", -L.SLOPE); B("feed_belt", L.on_chute(1.52, .02), (x1 - x0, .30, .05), "dark")  # where items come from: the end of a feed conveyor behind a hood
    for (a, b), legs in ((L.BELT1_Y, (.05, .62)), (L.BELT2_Y, (1.05, 1.75, 2.45, 3.15))):
        ym, ln = (a + b) / 2, b - a; bx = sum(L.BELT_X) / 2; bw = L.BELT_X[1] - L.BELT_X[0]
        for x in (L.BELT_X[0] - .008, L.BELT_X[1] + .008):
            B("side", (x, ym, L.BELT_Z - .10), (.03, ln, .13), "frame")
            for y in legs:
                B("leg", (x, y, .30), (.045, .045, .60), "frame"); B("foot", (x, y, .006), (.10, .10, .012), "dark")
        for y in legs:
            B("tie", (bx, y, .25), (bw, .035, .035), "frame")
        for y in (a + .045, b - .045):
            cyl("roller", (bx, y, L.BELT_Z - .10), .035, bw, "X", "alu")
        B("return", (bx, ym, L.BELT_Z - .125), (bw - .01, ln - .1, .006), "dark"); B("motor", (L.BELT_X[1] + .12, b - .2, L.BELT_Z - .12), (.18, .26, .15), "dark")
    xm = sum(L.BELT_X) / 2; B("reader", (xm, L.READER_Y, .36), (.46, .24, .22), "yellow"); B("reader_window", (xm, L.READER_Y, .472), (.38, .03, .006), "red"); B("reader_stand", (xm, L.READER_Y, .12), (.20, .16, .25), "dark")  # looks up through the gap
    for x, look in ((L.BELT_X[0] - .03, "green"), (L.BELT_X[1] + .03, "green")):
        B("eye", (x, L.READER_Y, L.BELT_Z + .06), (.03, .03, .04), "dark"); B("eye_lamp", (x, L.READER_Y, L.BELT_Z + .083), (.012, .012, .006), look)
    B("cabinet", (1.25, -.75, .85), (.35, .70, 1.70), "wall"); B("cabinet_door", (1.073, -.75, .88), (.004, .62, 1.5), "alu"); cyl("stack", (1.25, -.75, 1.74), .03, .07, "Z", "green"); cyl("stack", (1.25, -.75, 1.81), .03, .07, "Z", "yellow"); cyl("stack", (1.25, -.75, 1.88), .03, .07, "Z", "red")
    for y in (-2.2, 4.6):
        B("line", (-.4, y, .001), (4.4, .08, .002), "yellow")
    B("line", (-1.4, 1.2, .001), (.08, 6.8, .002), "yellow")
    # hall: walls, columns, two bays of racking with cartons, trusses and rows of high-bay lamps
    B("wall", (3.2, 1.5, 3.), (.12, 22, 6.), "wall"); B("wall", (-2.5, 12.5, 3.), (12, .12, 6.), "wall"); B("wall", (-2.5, -9.5, 3.), (12, .12, 6.), "wall"); B("band", (3.13, 1.5, .5), (.02, 22, 1.), "blue")
    for y in range(-8, 13, 4):
        B("column", (3.02, y, 3.), (.24, .24, 6.), "wall"); B("column_guard", (3.0, y, .5), (.30, .30, 1.0), "yellow"); B("truss", (-2.4, y, 5.6), (11, .14, .30), "wall")
    r = np.random.default_rng(5)
    for y in (-3.6, 4.4, 7.2):
        for yy in (y, y + 2.6):
            for x in (2.05, 2.85):
                B("upright", (x, yy, 1.9), (.08, .08, 3.8), "rack")
        for z in (.12, 1.35, 2.6):
            for x in (2.05, 2.85):
                B("rackbeam", (x, y + 1.3, z), (.05, 2.6, .11), "beam")
            B("deck", (2.45, y + 1.3, z + .06), (.8, 2.5, .02), "alu"); at = y + .1
            while at < y + 2.2:
                d, h = r.uniform(.3, .6), r.uniform(.25, .75); B("stock", (2.45 + r.uniform(-.05, .05), at + d / 2, z + .07 + h / 2), (r.uniform(.45, .7), d, h), "card"); at += d + r.uniform(.03, .18)
    for x in (-4.5, -1.6, 1.2):
        for y in (-6., -2.4, 1.2, 4.8, 8.4):
            B("lamp_body", (x, y, 5.12), (.36, 1.30, .10), "dark"); B("lamp", (x, y, 5.065), (.30, 1.22, .01), "lamp"); l = UsdLux.RectLight.Define(st, f"/World/dress/light_{n[0]}")
            l.CreateIntensityAttr(32000.); l.CreateWidthAttr(.30); l.CreateHeightAttr(1.22); l.CreateColorAttr(Gf.Vec3f(1., .97, .93)); l.AddTranslateOp().Set(Gf.Vec3d(x, y, 5.05))
    d = UsdLux.DomeLight.Define(st, "/World/dress/fill"); d.CreateIntensityAttr(1150.); d.CreateColorAttr(Gf.Vec3f(.93, .96, 1.))
