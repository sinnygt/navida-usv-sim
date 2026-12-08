"""
scene_models.py — USV ve İDA yarışma parkuru bileşenlerinin USD modelleri (Isaac Sim'den bağımsız,
yalnızca pxr kullanır).

  * build_navida_boat : CAD çizimine göre 993 x 999 x 641 mm katamaran
                        (mercek planlı V kesitli dubalar, beyaz gövde, kemer kollar,
                        direk + LiDAR, ZED kamera, antenler, kıç iticiler)
  * pear_buoy         : armut tip bayraklı duba (Ø30 x 50 cm, şartname)
  * target_buoy       : hedef dubası (Ø640 x 950 mm, şartname Şekil 2)
  * sausage_line      : beyaz sosis güvenlik dubaları (PointInstancer)
"""
import math

import numpy as np
from pxr import Gf, Sdf, UsdGeom, UsdPhysics, UsdShade, Vt


# ----------------------------------------------------------------------------
# genel yardımcılar
# ----------------------------------------------------------------------------
def make_material(stage, path, color, roughness=0.5, metallic=0.0, opacity=1.0, emissive=None):
    mat = UsdShade.Material.Define(stage, path)
    sh = UsdShade.Shader.Define(stage, path + "/Shader")
    sh.CreateIdAttr("UsdPreviewSurface")
    sh.CreateInput("diffuseColor", Sdf.ValueTypeNames.Color3f).Set(Gf.Vec3f(*color))
    sh.CreateInput("roughness", Sdf.ValueTypeNames.Float).Set(roughness)
    sh.CreateInput("metallic", Sdf.ValueTypeNames.Float).Set(metallic)
    sh.CreateInput("opacity", Sdf.ValueTypeNames.Float).Set(opacity)
    if emissive is not None:
        sh.CreateInput("emissiveColor", Sdf.ValueTypeNames.Color3f).Set(Gf.Vec3f(*emissive))
    mat.CreateSurfaceOutput().ConnectToSource(sh.ConnectableAPI(), "surface")
    return mat


def bind(prim, mat):
    UsdShade.MaterialBindingAPI.Apply(prim).Bind(mat)


def make_mesh(stage, path, points, faces, mat=None, double_sided=True):
    """faces: köşe indeks listelerinin listesi (üçgen/dörtgen/çokgen)."""
    mesh = UsdGeom.Mesh.Define(stage, path)
    pts = np.asarray(points, np.float32)
    mesh.CreatePointsAttr(Vt.Vec3fArray.FromNumpy(pts))
    mesh.CreateFaceVertexCountsAttr(Vt.IntArray([len(f) for f in faces]))
    mesh.CreateFaceVertexIndicesAttr(Vt.IntArray([int(i) for f in faces for i in f]))
    mesh.CreateSubdivisionSchemeAttr("none")
    mesh.CreateDoubleSidedAttr(double_sided)
    lo, hi = pts.min(0), pts.max(0)
    mesh.CreateExtentAttr(Vt.Vec3fArray([Gf.Vec3f(*lo.tolist()), Gf.Vec3f(*hi.tolist())]))
    if mat is not None:
        bind(mesh.GetPrim(), mat)
    return mesh


def revolve(profile_rz, n_seg=32, z0=0.0):
    """(r, z) profilini Z ekseni etrafında döndürerek mesh üretir (alt/üst kutuplar r=0)."""
    prof = np.asarray(profile_rz, float)
    pts, faces = [], []
    rings = len(prof)
    for r, z in prof:
        for k in range(n_seg):
            a = 2 * math.pi * k / n_seg
            pts.append((r * math.cos(a), r * math.sin(a), z + z0))
    for i in range(rings - 1):
        for k in range(n_seg):
            a, b = i * n_seg + k, i * n_seg + (k + 1) % n_seg
            c, d = (i + 1) * n_seg + (k + 1) % n_seg, (i + 1) * n_seg + k
            faces.append((a, b, c, d))
    return pts, faces


def set_pose(prim, pos, quat_wxyz=None, scale=None):
    xf = UsdGeom.Xformable(prim)
    xf.ClearXformOpOrder()
    xf.AddTranslateOp().Set(Gf.Vec3d(*map(float, pos)))
    if quat_wxyz is not None:
        xf.AddOrientOp().Set(Gf.Quatf(*map(float, quat_wxyz)))
    if scale is not None:
        xf.AddScaleOp().Set(Gf.Vec3f(*map(float, scale)))


def quat_from_z_to(d):
    """Z eksenini d yönüne çeviren quaternion (w, x, y, z)."""
    d = np.asarray(d, float)
    d = d / np.linalg.norm(d)
    z = np.array([0.0, 0.0, 1.0])
    c = float(np.dot(z, d))
    if c > 0.999999:
        return (1, 0, 0, 0)
    if c < -0.999999:
        return (0, 1, 0, 0)
    ax = np.cross(z, d)
    s = math.sqrt((1 + c) * 2)
    return (s / 2, ax[0] / s, ax[1] / s, ax[2] / s)


def capsule_between(stage, path, p0, p1, radius, mat):
    p0, p1 = np.asarray(p0, float), np.asarray(p1, float)
    cap = UsdGeom.Capsule.Define(stage, path)
    cap.CreateRadiusAttr(radius)
    cap.CreateHeightAttr(float(np.linalg.norm(p1 - p0)))
    cap.CreateAxisAttr("Z")
    set_pose(cap.GetPrim(), (p0 + p1) / 2, quat_from_z_to(p1 - p0))
    bind(cap.GetPrim(), mat)
    return cap


def cylinder(stage, path, center, radius, height, axis, mat):
    c = UsdGeom.Cylinder.Define(stage, path)
    c.CreateRadiusAttr(radius)
    c.CreateHeightAttr(height)
    c.CreateAxisAttr(axis)
    set_pose(c.GetPrim(), center)
    bind(c.GetPrim(), mat)
    return c


# ----------------------------------------------------------------------------
# Tekne
# ----------------------------------------------------------------------------
def pontoon_mesh(P, y_center, x_off, nx=48, m=10):
    """Mercek planlı (iki uç sivri), V/kadeh kesitli duba.
    Fizik modeliyle aynı tanım: b(h) = W f(x) (h/H0)^n, omurga burunda yükselir."""
    from usv_physics import hull_bottom_z
    L, W, H0, n = P.length, P.pontoon_width, P.pontoon_height, P.section_exponent
    tab = getattr(P, "section_table", None)
    tab = np.array(tab) if tab else None
    top = P.pontoon_bottom_z + P.pontoon_height
    xs = np.linspace(-L / 2, L / 2, nx)
    pts, faces = [], []
    ring = 2 * m + 1
    for x in xs:
        f = max(1.0 - (2 * x / L) ** 2, 0.02)
        zk = float(hull_bottom_z(P, x))
        Hx = top - zk
        hs = Hx * (np.arange(1, m + 1) / m)
        eta = np.clip(hs, 0, None) / H0
        bn = np.interp(eta, tab[:, 0], tab[:, 1]) if tab is not None else eta ** n
        half = 0.5 * W * f * bn
        ringpts = [(x, 0.0, zk)]
        ringpts += [(x, -hw, zk + h) for h, hw in zip(hs, half)]           # sol kenar yukarı
        ringpts += [(x, +hw, zk + h) for h, hw in zip(hs[::-1], half[::-1])]  # sağ kenar aşağı
        pts += [(px + x_off, py + y_center, pz) for px, py, pz in ringpts]
    for i in range(nx - 1):
        for j in range(ring):
            a, b = i * ring + j, i * ring + (j + 1) % ring
            faces.append((a, b, (i + 1) * ring + (j + 1) % ring, (i + 1) * ring + j))
    faces.append(tuple(range(ring))[::-1])                     # kıç kapak
    faces.append(tuple(range((nx - 1) * ring, nx * ring)))     # burun kapak
    return pts, faces


def build_navida_boat(stage, root_path, P):
    m_hull = make_material(stage, "/World/Looks/NavyHull", (0.04, 0.07, 0.20), roughness=0.25)
    m_white = make_material(stage, "/World/Looks/WhiteBody", (0.92, 0.92, 0.90), roughness=0.45)
    m_black = make_material(stage, "/World/Looks/Black", (0.03, 0.03, 0.03), roughness=0.35)
    m_orange = make_material(stage, "/World/Looks/LatchOrange", (1.0, 0.42, 0.05), roughness=0.5)
    off = getattr(P, "hull_x_offset", 0.0)

    for side, y in (("left", P.pontoon_y), ("right", -P.pontoon_y)):
        pts, faces = pontoon_mesh(P, y, off)
        mesh = make_mesh(stage, f"{root_path}/pontoon_{side}", pts, faces, m_hull)
        UsdPhysics.CollisionAPI.Apply(mesh.GetPrim())
        UsdPhysics.MeshCollisionAPI.Apply(mesh.GetPrim()).CreateApproximationAttr("convexHull")
        top = P.pontoon_bottom_z + P.pontoon_height
        # güverte kapağı (siyah) + turuncu mandallar
        lid = UsdGeom.Cube.Define(stage, f"{root_path}/lid_{side}")
        lid.CreateSizeAttr(1.0)
        set_pose(lid.GetPrim(), (off - 0.18, y, top + 0.012), scale=(0.34, 0.11, 0.025))
        bind(lid.GetPrim(), m_black)
        for k, xl in enumerate((-0.33, -0.04)):
            cl = UsdGeom.Cube.Define(stage, f"{root_path}/latch_{side}_{k}")
            cl.CreateSizeAttr(1.0)
            set_pose(cl.GetPrim(), (off + xl, y + (0.06 if y > 0 else -0.06), top + 0.02), scale=(0.025, 0.02, 0.03))
            bind(cl.GetPrim(), m_orange)
        # itici: kıç ucunda omurga hizasında (gövde + pervane halkası)
        tx = P.thruster_x + off
        cylinder(stage, f"{root_path}/thruster_{side}", (tx, y, P.thruster_z), 0.035, 0.10, "X", m_black)
        cylinder(stage, f"{root_path}/thruster_ring_{side}", (tx - 0.05, y, P.thruster_z), 0.042, 0.03, "X", m_black)
        capsule_between(stage, f"{root_path}/thruster_mount_{side}", (tx + 0.02, y, P.thruster_z),
                        (tx + 0.06, y, top - 0.12), 0.012, m_black)

    # merkez gövde (pod): basık elipsoid
    pc, ps = np.array(P.pod_center), np.array(P.pod_size)
    pod = UsdGeom.Sphere.Define(stage, f"{root_path}/pod")
    pod.CreateRadiusAttr(1.0)
    set_pose(pod.GetPrim(), pc, scale=ps / 2)
    bind(pod.GetPrim(), m_white)
    # üst kapak hattı
    hatch = UsdGeom.Sphere.Define(stage, f"{root_path}/pod_hatch")
    hatch.CreateRadiusAttr(1.0)
    set_pose(hatch.GetPrim(), pc + np.array([-0.04, 0, 0.012]), scale=ps / 2 * np.array([0.72, 0.78, 0.96]))
    bind(hatch.GetPrim(), make_material(stage, "/World/Looks/Hatch", (0.86, 0.86, 0.84), roughness=0.6))

    # kemer kollar: pod yanından duba üstüne yukarı kavisli tüp (kuadratik bezier)
    top = P.pontoon_bottom_z + P.pontoon_height
    arm_mount = {}     # anten tabanları: kol üzerinde (fotoğraftaki gibi)
    for side, sg in (("left", 1), ("right", -1)):
        aw = getattr(P, "arm_width", 0.09)
        r_arm = 0.04
        dxs = (0.0,) if aw <= 2 * r_arm + 1e-6 else tuple(np.linspace(-(aw / 2 - r_arm), aw / 2 - r_arm, 3))
        for kk, xa in enumerate(dxs):
            xa = getattr(P, "arm_x", 0.0) + xa
            # CAD önden görünüş: kol pod yanından neredeyse yatay çıkar, duba üstüne yumuşakça iner
            p0 = np.array([xa, sg * ps[1] * 0.45, pc[2] - 0.03])
            p2 = np.array([xa, sg * P.pontoon_y, top - 0.6 * r_arm])   # uç kapak duba içine gömülür
            p1 = np.array([xa, sg * (P.pontoon_y * 0.78), pc[2] - 0.01])
            prev = p0
            N = 9
            for i in range(1, N + 1):
                t = i / N
                q = (1 - t) ** 2 * p0 + 2 * (1 - t) * t * p1 + t ** 2 * p2
                capsule_between(stage, f"{root_path}/arm_{side}_{kk}_{i}", prev, q, r_arm, m_white)
                prev = q
            ta = 0.55
            arm_mount.setdefault(side, []).append((1 - ta) ** 2 * p0 + 2 * (1 - ta) * ta * p1 + ta ** 2 * p2)
        # duba üstünde tek, ince ve basık bağlantı flanşı (eski üç şişkin küre yerine)
        fl = UsdGeom.Sphere.Define(stage, f"{root_path}/arm_flange_{side}")
        fl.CreateRadiusAttr(1.0)
        set_pose(fl.GetPrim(), (getattr(P, "arm_x", 0.0), sg * P.pontoon_y, top + 0.002),
                 scale=(aw / 2 + 0.015, min(0.06, P.pontoon_width / 2 * 0.85), 0.008))
        bind(fl.GetPrim(), m_white)

    # ZED kamera (pod önü), direk + LiDAR, antenler
    cx, cy, cz = P.camera_pos
    zed = UsdGeom.Cube.Define(stage, f"{root_path}/zed")
    zed.CreateSizeAttr(1.0)
    # kutunun ön yüzü objektif düzleminde (sensör prim'i camera_pos'ta; kutu onun hemen arkasında)
    set_pose(zed.GetPrim(), (cx - 0.0195, cy, cz), scale=(0.035, 0.175, 0.032))
    bind(zed.GetPrim(), m_black)
    lx, ly, lz = P.lidar_pos
    mast_base = np.array([lx - 0.02, 0.0, pc[2] + ps[2] / 2 - 0.02])
    capsule_between(stage, f"{root_path}/mast", mast_base, (lx, ly, lz - 0.06), 0.018, m_white)
    bracket = UsdGeom.Cube.Define(stage, f"{root_path}/mast_bracket")
    bracket.CreateSizeAttr(1.0)
    set_pose(bracket.GetPrim(), mast_base + np.array([0, 0, 0.02]), scale=(0.07, 0.06, 0.05))
    bind(bracket.GetPrim(), m_white)
    lid_ = UsdGeom.Sphere.Define(stage, f"{root_path}/lidar")
    lid_.CreateRadiusAttr(0.055)
    set_pose(lid_.GetPrim(), (lx, ly, lz))
    bind(lid_.GetPrim(), m_black)
    for side, sg in (("left", 1), ("right", -1)):
        ab = np.mean(arm_mount[side], axis=0) + np.array([0.0, 0.0, r_arm + 0.015])   # kol üst yüzeyine oturur
        cylinder(stage, f"{root_path}/antenna_base_{side}", ab, 0.022, 0.04, "Z", m_white)
        cylinder(stage, f"{root_path}/antenna_{side}", ab + np.array([0, 0, 0.08]), 0.014, 0.12, "Z", m_black)


# ----------------------------------------------------------------------------
# Dubalar
# ----------------------------------------------------------------------------
# Armut duba profili (r, z), birim ölçek: z=0 alt, yükseklik 0.50, Ø0.30 (şartname çizimi)
PEAR_PROFILE = [(0.0, 0.0), (0.03, 0.004), (0.07, 0.018), (0.11, 0.045), (0.138, 0.085), (0.150, 0.14),
                (0.148, 0.20), (0.138, 0.26), (0.118, 0.32), (0.092, 0.38), (0.064, 0.43), (0.040, 0.47),
                (0.020, 0.493), (0.0, 0.50)]
# Sahada kullanılan GERÇEK duba (usv_buoy_detection/config/lidar_buoy_detection.yaml, lab ölçümü):
# LiDAR'da su üstü yükseklik ~0.82-0.83 m, genişlik ~0.49-0.57 m; bayrak direğiyle küme 0.94-1.45 m.
# Şartname çizimindeki Ø30x50 cm bundan küçük ve detektörün boyut kapısından (0.65-1.50 / 0.35-0.90)
# geçmiyor; sim gerçek dubayı modeller.
PEAR_DIAMETER = 0.52          # [m] en geniş yer
PEAR_ABOVE_WATER = 0.82       # [m] su hattından gövde tepesine
PEAR_DRAFT = 0.23             # [m] suyun altında kalan kısım
PEAR_HEIGHT = PEAR_ABOVE_WATER + PEAR_DRAFT
TARGET_DRAFT = 0.35


def pear_buoy(stage, path, color, flag_color=None, mats=None):
    """Armut tip bayraklı duba (sahadaki gerçek ölçülerde). Yerel çerçevede z=0 su hattı."""
    mats = mats if mats is not None else {}
    key = tuple(round(c, 3) for c in color)
    if key not in mats:
        nm = "Buoy_" + "_".join(str(int(c * 255)) for c in color)
        mats[key] = make_material(stage, f"/World/Looks/{nm}", color, roughness=0.35)
    body_mat = mats[key]
    if "pole" not in mats:
        mats["pole"] = make_material(stage, "/World/Looks/BuoyPole", (0.75, 0.75, 0.78), roughness=0.3, metallic=0.7)
    root = UsdGeom.Xform.Define(stage, path)
    sr, sz = PEAR_DIAMETER / 0.30, PEAR_HEIGHT / 0.50
    prof = [(r * sr, z * sz) for r, z in PEAR_PROFILE]
    pts, faces = revolve(prof, 28, z0=-PEAR_DRAFT)
    body = make_mesh(stage, f"{path}/body", pts, faces, body_mat)
    UsdPhysics.CollisionAPI.Apply(body.GetPrim())
    UsdPhysics.MeshCollisionAPI.Apply(body.GetPrim()).CreateApproximationAttr("convexHull")
    # alt göz halkası
    cylinder(stage, f"{path}/eye", (0, 0, -PEAR_DRAFT - 0.02), 0.02, 0.04, "Z", mats["pole"])
    # bayrak direği + bayrak: LiDAR'ın görebileceği kalınlıkta (küme yüksekliği ~1.2-1.3 m olur)
    z_top = PEAR_ABOVE_WATER
    cylinder(stage, f"{path}/pole", (0, 0, z_top + 0.22), 0.015, 0.44, "Z", mats["pole"])
    fz0, fz1 = z_top + 0.20, z_top + 0.42
    fpts = [(0, 0, fz0), (0.30, 0.0, fz0 + 0.03), (0.30, 0.0, fz1 - 0.02), (0, 0, fz1)]
    make_mesh(stage, f"{path}/flag", fpts, [(0, 1, 2, 3)], mats.get(("flag",) + key, body_mat), double_sided=True)
    return root


def target_buoy(stage, path, color, mats):
    """Hedef dubası Ø640 x 950 mm (yuvarlatılmış silindir + üst göz). z=0 su hattı."""
    nm = "Target_" + "_".join(str(int(c * 255)) for c in color)
    mat = make_material(stage, f"/World/Looks/{nm}", color, roughness=0.3)
    root = UsdGeom.Xform.Define(stage, path)
    R, Ht = 0.32, 0.95
    prof = [(0.0, 0.0), (0.16, 0.01), (0.26, 0.035), (0.31, 0.075), (R, 0.12), (R, Ht - 0.12),
            (0.31, Ht - 0.075), (0.26, Ht - 0.035), (0.16, Ht - 0.01), (0.0, Ht)]
    pts, faces = revolve(prof, 36, z0=-TARGET_DRAFT)
    body = make_mesh(stage, f"{path}/body", pts, faces, mat)
    UsdPhysics.CollisionAPI.Apply(body.GetPrim())
    UsdPhysics.MeshCollisionAPI.Apply(body.GetPrim()).CreateApproximationAttr("convexHull")
    if "steel" not in mats:
        mats["steel"] = make_material(stage, "/World/Looks/Steel", (0.7, 0.7, 0.72), roughness=0.25, metallic=0.9)
    zt = Ht - TARGET_DRAFT
    cylinder(stage, f"{path}/eye_post", (0, 0, zt + 0.04), 0.02, 0.08, "Z", mats["steel"])
    ring = UsdGeom.Cylinder.Define(stage, f"{path}/eye_ring")
    ring.CreateRadiusAttr(0.05)
    ring.CreateHeightAttr(0.02)
    ring.CreateAxisAttr("Y")
    set_pose(ring.GetPrim(), (0, 0, zt + 0.12))
    bind(ring.GetPrim(), mats["steel"])
    return root


def sausage_line(stage, path, items, color=(0.95, 0.95, 0.95)):
    """Beyaz sosis dubalar: tek bir PointInstancer (hafif)."""
    inst = UsdGeom.PointInstancer.Define(stage, path)
    proto = UsdGeom.Capsule.Define(stage, f"{path}/proto")
    proto.CreateRadiusAttr(0.09)
    proto.CreateHeightAttr(0.55)
    proto.CreateAxisAttr("X")
    bind(proto.GetPrim(), make_material(stage, "/World/Looks/Sausage", color, roughness=0.5))
    inst.CreatePrototypesRel().SetTargets([proto.GetPath()])
    inst.CreateProtoIndicesAttr(Vt.IntArray([0] * len(items)))
    inst.CreatePositionsAttr(Vt.Vec3fArray([Gf.Vec3f(it["x"], it["y"], 0.0) for it in items]))
    ors = []
    for it in items:
        a = math.radians(it["yaw"]) / 2
        ors.append(Gf.Quath(math.cos(a), 0, 0, math.sin(a)))
    inst.CreateOrientationsAttr(Vt.QuathArray(ors))
    return inst
