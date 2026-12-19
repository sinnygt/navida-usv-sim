"""
usv_sim.py — Isaac Sim 6.x için gerçekçi USV simülasyonu (NAVIDA katamaranı + İDA yarışma parkuru)

Çalıştırma (isaacsim-env etkinken, bu klasörde):
    python usv_sim.py                          # varsayılan: navida teknesi, parkur tohum 0
    python usv_sim.py --course-seed 5          # farklı parkur yerleşimi
    python usv_sim.py --hs 0.25 --wind 6       # daha dalgalı deniz (Deniz Durumu-2 civarı)
    python usv_sim.py --course none            # boş deniz
    python usv_sim.py --vessel wamv            # 4.9 m WAM-V ile karşılaştırma
    python usv_sim.py --headless --autopilot --duration 200 --log run.csv
    python usv_sim.py --ros                    # ROS 2: ikinci terminalde usv_ros_bridge.py çalıştırın

Klavye (simülasyon penceresi odaktayken):
    W / S : ileri / geri gaz       A / D : sola / sağa dönüş
    P     : otopilot (GN1..GN5 + hedef; engelden KAÇMAZ, sahne testi içindir)
    C     : takip kamerası aç/kapat   Boşluk: otopilotu kapat
    --ros modunda tuşa basılmadığı sürece GNC'den gelen /gnc/ap_joy_auto komutu uygulanır;
    W/A/S/D'ye basmak ROS komutunu anlık olarak geçersiz kılar (elle müdahale).

Her çalıştırmada parkur, şartnamedeki formatta dışa aktarılır:
    parkur_seed<N>.json            tüm dubalar + görev noktaları (yerel ENU ve enlem/boylam)
    gorev_noktalari_seed<N>.csv    GN1..GN5, dd.ddddddd formatında

Dosyalar:
    usv_physics.py   dalga, kaldırma (V kesitli dubalar), sönüm, rüzgar, akıntı, iticiler
                     NavidaCatParams: bag verisinden tanımlanmış tekne parametreleri
    scene_models.py  tekne ve duba 3B modelleri (CAD çizimi + şartname ölçüleri)
    course.py        Şartname parkur üreteci (python course.py --seed 3 --plot parkur.png)
"""
import argparse
import os
import sys

parser = argparse.ArgumentParser(description="Isaac Sim USV simülasyonu")
parser.add_argument("--headless", action="store_true")
parser.add_argument("--vessel", choices=["navida", "wamv"], default="navida",
                    help="navida: bag'den tanımlanan 90 cm/25 kg katamaran; wamv: 4.9 m WAM-V")
parser.add_argument("--hs", type=float, default=None, help="belirgin dalga yüksekliği [m]")
parser.add_argument("--tp", type=float, default=None, help="dalga tepe periyodu [s]")
parser.add_argument("--wave-dir", type=float, default=20.0, help="dalga yönü [derece]")
parser.add_argument("--wind", type=float, default=None, help="rüzgar hızı [m/s]")
parser.add_argument("--wind-dir", type=float, default=40.0, help="rüzgarın estiği yön [derece]")
parser.add_argument("--current", type=float, default=None, help="akıntı hızı [m/s]")
parser.add_argument("--current-dir", type=float, default=90.0, help="akıntı yönü [derece]")
parser.add_argument("--battery-v", type=float, default=None,
                    help="batarya voltajı [V]; itki (V/18.5)^2 ile ölçeklenir (varsayılan: 18.5, ölçek 1)")
parser.add_argument("--disturb", type=float, default=0.0,
                    help="saha seviyesi bozucu katsayısı (1.0 = saha kayıtlarındaki model dışı ivme; 0 = kapalı)")
parser.add_argument("--disturb-seed", type=int, default=None, help="bozucu tohumu (varsayılan: --seed)")
parser.add_argument("--autopilot", action="store_true", help="zigzag otopilotla başla")
parser.add_argument("--duration", type=float, default=0.0, help="saniye; 0 = pencere kapanana dek")
parser.add_argument("--seed", type=int, default=1)
parser.add_argument("--log", type=str, default="", help="CSV kayıt dosyası")
parser.add_argument("--physics-hz", type=int, default=120)
parser.add_argument("--water-size", type=float, default=None, help="görsel su alanı kenarı [m]")
parser.add_argument("--water-res", type=int, default=None, help="görsel su ızgara çözünürlüğü")
parser.add_argument("--course", choices=["sartname", "corridor", "none"], default="sartname",
                    help="sartname: şartnameye göre üretilmiş parkur; none: boş deniz")
parser.add_argument("--course-seed", type=int, default=0, help="parkur yerleşimi tohumu")
parser.add_argument("--corridor-gates", type=int, default=4, help="--course corridor: kapı (duba çifti) sayısı")
parser.add_argument("--corridor-spacing", type=float, default=8.0, help="--course corridor: kapılar arası [m]")
parser.add_argument("--corridor-width", type=float, default=6.0, help="--course corridor: kapı genişliği [m]")
parser.add_argument("--buoy-motion", type=float, default=1.0, help="dubaların dalgayla salınım katsayısı (0 = sabit)")
parser.add_argument("--ros", action="store_true",
                    help="ROS 2 köprüsü (usv_ros_bridge.py) ile UDP üzerinden konuş: durum gönder, motor komutu al")
parser.add_argument("--ros-host", default="127.0.0.1", help="köprünün çalıştığı makine")
parser.add_argument("--ros-state-port", type=int, default=47001)
parser.add_argument("--ros-cmd-port", type=int, default=47002)
parser.add_argument("--ros-timeout", type=float, default=0.5,
                    help="bu kadar saniye komut gelmezse motorlar durur (failsafe)")
parser.add_argument("--sensors", default="none", choices=["none", "lidar", "zed", "all"],
                    help="RTX sensörleri + Isaac'in ROS 2 yayını: Airy 96 -> /rslidar_points, ZED 1 -> /zed_node/... "
                         "(ROS ortam değişkenleri gerekir: ./run_sensors.sh ile başlat)")
parser.add_argument("--lidar-water-visible", action="store_true",
                    help="hata ayıklama: su yüzeyini LiDAR'a yansıtıcı yap (varsayılan: gerçek gibi neredeyse hiç dönüş yok)")
parser.add_argument("--zed-frame-skip", type=int, default=1,
                    help="ZED yayınında atlanan kare sayısı (1 = her iki kareden biri)")
parser.add_argument("--no-zed-rtdetr-input", action="store_true",
                    help="/image_rect + /camera_info_rect (RT-DETR girişi) yayınlama")
args, _ = parser.parse_known_args()

# tekneye göre varsayılan deniz durumu (küçük tekne için sakin göl/liman)
_DEFAULTS = {"navida": dict(hs=0.10, tp=2.2, wind=3.0, current=0.1, water_size=70.0, water_res=140),
             "wamv": dict(hs=0.5, tp=4.0, wind=5.0, current=0.3, water_size=80.0, water_res=96)}
for _k, _v in _DEFAULTS[args.vessel].items():
    if getattr(args, _k) is None:
        setattr(args, _k, _v)

try:
    from isaacsim import SimulationApp
except ImportError:  # eski sürümler
    from omni.isaac.kit import SimulationApp

simulation_app = SimulationApp({"headless": args.headless, "width": 1600, "height": 900})
if args.sensors in ("lidar", "all"):
    import carb.settings as _cs   # LiDAR non-visual malzemeleri: sahne kurulmadan önce açılmalı
    _cs.get_settings().set("/rtx/materialDb/nonVisualMaterialCSV/enabled", True)

# --- SimulationApp'ten SONRA içe aktarılmalı ---
import numpy as np
import carb
import omni.usd
import omni.timeline
import omni.physx
from pxr import Gf, Sdf, Usd, UsdGeom, UsdLux, UsdPhysics, UsdShade, PhysxSchema, PhysicsSchemaTools, Vt

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from usv_physics import (USVDynamics, VESSELS, WaveField, quat_wxyz_to_euler,
                         quat_wxyz_to_rot, wrap_pi)
import scene_models as sm
import course as course_mod

if args.course == "sartname":
    COURSE = course_mod.generate(args.course_seed)
elif args.course == "corridor":
    COURSE = course_mod.generate_corridor(args.corridor_gates, args.corridor_spacing, args.corridor_width)
else:
    COURSE = None

USV_PATH = "/World/USV"
P = VESSELS[args.vessel]()
BASE_LINK_OFFSET = np.array(getattr(P, "base_link_offset", (0.0, 0.0, 0.0)), float)
SMALL = P.length < 3.0
CAM_BACK = 2.25 * P.length + 1.5
CAM_UP = 0.9 * P.length + 0.7


# ============================================================================
# Sahne kurulumu
# ============================================================================
def make_material(stage, path, color, roughness=0.5, metallic=0.0, opacity=1.0):
    mat = UsdShade.Material.Define(stage, path)
    sh = UsdShade.Shader.Define(stage, path + "/Shader")
    sh.CreateIdAttr("UsdPreviewSurface")
    sh.CreateInput("diffuseColor", Sdf.ValueTypeNames.Color3f).Set(Gf.Vec3f(*color))
    sh.CreateInput("roughness", Sdf.ValueTypeNames.Float).Set(roughness)
    sh.CreateInput("metallic", Sdf.ValueTypeNames.Float).Set(metallic)
    sh.CreateInput("opacity", Sdf.ValueTypeNames.Float).Set(opacity)
    mat.CreateSurfaceOutput().ConnectToSource(sh.ConnectableAPI(), "surface")
    return mat


def bind(prim, mat):
    UsdShade.MaterialBindingAPI.Apply(prim).Bind(mat)


def add_box(stage, path, center, size, mat=None, collide=True):
    cube = UsdGeom.Cube.Define(stage, path)
    cube.CreateSizeAttr(1.0)
    xf = UsdGeom.XformCommonAPI(cube)
    xf.SetTranslate(Gf.Vec3d(*center))
    xf.SetScale(Gf.Vec3f(*size))
    if collide:
        UsdPhysics.CollisionAPI.Apply(cube.GetPrim())
    if mat is not None:
        bind(cube.GetPrim(), mat)
    return cube


def build_wamv_boxes(stage, m_hull, m_frame, m_motor):
    zc = P.pontoon_bottom_z + P.pontoon_height / 2
    s = P.visual_scale
    beam = 2 * P.pontoon_y + P.pontoon_width
    for side, y in (("left", P.pontoon_y), ("right", -P.pontoon_y)):
        add_box(stage, f"{USV_PATH}/pontoon_{side}", (0, y, zc),
                (P.length, P.pontoon_width, P.pontoon_height), m_hull)
        # burun: kısa, eğimli uç
        nose = add_box(stage, f"{USV_PATH}/nose_{side}", (P.length / 2 + 0.03 * P.length, y, zc + 0.15 * P.pontoon_height),
                       (0.08 * P.length, P.pontoon_width * 0.9, P.pontoon_height * 0.7), m_hull, collide=False)
        UsdGeom.XformCommonAPI(nose).SetRotate(Gf.Vec3f(0, -20, 0))
        # dikmeler
        for x in (-0.25 * P.length, 0.25 * P.length):
            add_box(stage, f"{USV_PATH}/strut_{side}_{'a' if x < 0 else 'f'}",
                    (x, y * 0.75, (zc + P.deck_z) / 2), (0.08 * s * 3, 0.5 * P.pontoon_y, P.deck_z - zc), m_frame, collide=False)
        # motor + şaft + pervane
        mz = P.pontoon_bottom_z + P.pontoon_height
        add_box(stage, f"{USV_PATH}/motor_{side}", (P.thruster_x, y, mz + 0.03), (0.1 * P.length, 0.08 * P.length, 0.08 * P.length), m_motor, collide=False)
        add_box(stage, f"{USV_PATH}/shaft_{side}", (P.thruster_x, y, (mz + P.thruster_z) / 2), (0.015, 0.015, mz - P.thruster_z), m_motor, collide=False)
        add_box(stage, f"{USV_PATH}/prop_{side}", (P.thruster_x, y, P.thruster_z), (0.04, 0.07, 0.07), m_motor, collide=False)
    add_box(stage, f"{USV_PATH}/deck", (-0.02 * P.length, 0, P.deck_z), (0.55 * P.length, beam * 0.85, 0.02 + 0.06 * s), m_frame)
    pb = 0.25 * P.length
    add_box(stage, f"{USV_PATH}/payload", (0.05 * P.length, 0, P.deck_z + pb * 0.4), (pb, 0.7 * pb, 0.6 * pb), m_motor, collide=False)
    mast_h = 0.18 * P.length + 0.4 if SMALL else 0.9
    add_box(stage, f"{USV_PATH}/mast", (0.12 * P.length, 0, P.deck_z + mast_h / 2), (0.02 + 0.03 * s, 0.02 + 0.03 * s, mast_h), m_frame, collide=False)
    add_box(stage, f"{USV_PATH}/lidar", (0.12 * P.length, 0, P.deck_z + mast_h + 0.04), (0.1, 0.1, 0.07), m_motor, collide=False)



def build_course(stage):
    """İDA yarışma parkuru: armut kenar/engel dubaları, hedefler, sosis çevre.
    Dubalar kinematik rijit cisim: tekne çarpabilir, her karede dalgayla salınırlar."""
    C = COURSE["colors"]
    mats = {}
    UsdGeom.Xform.Define(stage, "/World/Course")
    prims = []
    for i, b in enumerate(COURSE["buoys"]):
        path = f"/World/Course/{b['type']}_{i:02d}"
        if b["type"] == "target":
            root = sm.target_buoy(stage, path, C[b["color"]], mats)
        else:
            root = sm.pear_buoy(stage, path, C["orange" if b["type"] == "edge" else "yellow"], mats=mats)
        p = root.GetPrim()
        UsdPhysics.RigidBodyAPI.Apply(p).CreateKinematicEnabledAttr(True)
        sm.set_pose(p, (b["x"], b["y"], 0.0), (1, 0, 0, 0))
        prims.append((p, b["x"], b["y"]))
    if COURSE["perimeter"]:
        sm.sausage_line(stage, "/World/Course/perimeter", COURSE["perimeter"])
    return prims


def _xform_child(stage, path, t):
    x = UsdGeom.Xform.Define(stage, path)
    x.ClearXformOpOrder()
    x.AddTranslateOp(UsdGeom.XformOp.PrecisionDouble).Set(Gf.Vec3d(*t))
    return path


def build_scene(stage):
    UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.z)
    UsdGeom.SetStageMetersPerUnit(stage, 1.0)
    UsdGeom.Xform.Define(stage, "/World")

    # fizik sahnesi
    scene = UsdPhysics.Scene.Define(stage, "/World/physicsScene")
    scene.CreateGravityDirectionAttr(Gf.Vec3f(0, 0, -1))
    scene.CreateGravityMagnitudeAttr(9.81)
    px = PhysxSchema.PhysxSceneAPI.Apply(scene.GetPrim())
    px.CreateTimeStepsPerSecondAttr(args.physics_hz)
    px.CreateEnableCCDAttr(False)

    # ışıklar
    sky = UsdLux.DomeLight.Define(stage, "/World/Sky")
    sky.CreateIntensityAttr(900.0)
    sky.CreateColorAttr(Gf.Vec3f(0.75, 0.85, 1.0))
    sun = UsdLux.DistantLight.Define(stage, "/World/Sun")
    sun.CreateIntensityAttr(2500.0)
    sun.CreateAngleAttr(0.6)
    UsdGeom.XformCommonAPI(sun).SetRotate(Gf.Vec3f(-50, 15, 30))

    # malzemeler
    m_water = make_material(stage, "/World/Looks/Water", (0.02, 0.16, 0.24), roughness=0.05)
    m_hull = make_material(stage, "/World/Looks/Hull", (0.85, 0.85, 0.82), roughness=0.4)
    m_frame = make_material(stage, "/World/Looks/Frame", (0.25, 0.25, 0.28), roughness=0.3, metallic=0.8)
    m_motor = make_material(stage, "/World/Looks/Motor", (0.05, 0.05, 0.05), roughness=0.4)
    m_orange = make_material(stage, "/World/Looks/BuoyOrange", (0.95, 0.35, 0.05), roughness=0.5)
    m_green = make_material(stage, "/World/Looks/BuoyGreen", (0.05, 0.6, 0.15), roughness=0.5)
    m_red = make_material(stage, "/World/Looks/BuoyRed", (0.8, 0.05, 0.05), roughness=0.5)

    # ---------------- USV (WAM-V tipi katamaran) ----------------
    root = UsdGeom.Xform.Define(stage, USV_PATH)
    sx, sy, syaw = (COURSE["start"]["x"], COURSE["start"]["y"], COURSE["start"]["yaw_deg"]) if COURSE else (0.0, 0.0, 0.0)
    z0 = 0.0 if args.vessel == "navida" else P.deck_z
    a = np.deg2rad(syaw) / 2
    sm.set_pose(root.GetPrim(), (sx, sy, z0), (np.cos(a), 0, 0, np.sin(a)))
    prim = root.GetPrim()
    UsdPhysics.RigidBodyAPI.Apply(prim)
    mass = UsdPhysics.MassAPI.Apply(prim)
    mass.CreateMassAttr(P.mass)
    mass.CreateCenterOfMassAttr(Gf.Vec3f(0, 0, 0))
    mass.CreateDiagonalInertiaAttr(Gf.Vec3f(*P.inertia))
    mass.CreatePrincipalAxesAttr(Gf.Quatf(1, 0, 0, 0))
    prb = PhysxSchema.PhysxRigidBodyAPI.Apply(prim)
    prb.CreateLinearDampingAttr(0.0)
    prb.CreateAngularDampingAttr(0.0)
    prb.CreateSleepThresholdAttr(0.0)  # teknenin "uyumasını" engelle

    if args.vessel == "navida":
        sm.build_navida_boat(stage, USV_PATH, P)
    else:
        build_wamv_boxes(stage, m_hull, m_frame, m_motor)

    # ---------------- parkur ----------------
    buoy_prims = build_course(stage) if COURSE else []

    # ---------------- su yüzeyi (görsel, her karede dalgaya göre güncellenir) ----------------
    n = args.water_res
    mesh = UsdGeom.Mesh.Define(stage, "/World/Water")
    idx = np.arange(n * n).reshape(n, n)
    quads = np.stack([idx[:-1, :-1], idx[:-1, 1:], idx[1:, 1:], idx[1:, :-1]], axis=-1).reshape(-1)
    mesh.CreateFaceVertexCountsAttr(Vt.IntArray([4] * ((n - 1) ** 2)))
    mesh.CreateFaceVertexIndicesAttr(Vt.IntArray(quads.tolist()))
    mesh.CreateSubdivisionSchemeAttr("none")
    mesh.CreateDoubleSidedAttr(True)
    lin = np.linspace(-args.water_size / 2, args.water_size / 2, n)
    gx, gy = np.meshgrid(lin, lin)
    pts = np.stack([gx.ravel(), gy.ravel(), np.zeros(n * n)], -1).astype(np.float32)
    mesh.CreatePointsAttr(Vt.Vec3fArray.FromNumpy(pts))
    mesh.CreateExtentAttr(Vt.Vec3fArray([Gf.Vec3f(-1e4, -1e4, -10), Gf.Vec3f(1e4, 1e4, 10)]))
    bind(mesh.GetPrim(), m_water)

    # deniz tabanı (görsel referans, çok derinde)
    floor = UsdGeom.Mesh.Define(stage, "/World/DeepWater")
    s = 2000.0
    zf = -0.7 * args.hs - 0.01      # uzak deniz düzlemi: yakın dalga mesh'inin çukurlarının hemen altında
    floor.CreatePointsAttr([Gf.Vec3f(-s, -s, zf), Gf.Vec3f(s, -s, zf), Gf.Vec3f(s, s, zf), Gf.Vec3f(-s, s, zf)])
    floor.CreateFaceVertexCountsAttr([4])
    floor.CreateFaceVertexIndicesAttr([0, 1, 2, 3])
    bind(floor.GetPrim(), m_water)
    if COURSE:   # kara şeridi (kıyı y < 0)
        land = UsdGeom.Cube.Define(stage, "/World/Land")
        land.CreateSizeAttr(1.0)
        sm.set_pose(land.GetPrim(), ((COURSE["bounds"]["x0"] + COURSE["bounds"]["x1"]) / 2, -15.0, 0.2),
                    scale=(COURSE["bounds"]["x1"] - COURSE["bounds"]["x0"] + 200, 26.0, 0.8))
        bind(land.GetPrim(), make_material(stage, "/World/Looks/Land", (0.55, 0.47, 0.40), roughness=0.9))

    # takip kamerası
    cam = UsdGeom.Camera.Define(stage, "/World/ChaseCam")
    cam.CreateFocalLengthAttr(18.0)
    cam.CreateClippingRangeAttr(Gf.Vec2f(0.1, 5000.0))
    return mesh, gx.ravel(), gy.ravel(), buoy_prims


# ============================================================================
# Kontrol: klavye + otopilot
# ============================================================================
class Controls:
    def __init__(self, autopilot):
        self.keys = set()
        self.autopilot = autopilot
        self.follow_cam = True
        self._sub = None
        if args.headless:
            return
        try:
            import omni.appwindow
            appwin = omni.appwindow.get_default_app_window()
            self._input = carb.input.acquire_input_interface()
            self._sub = self._input.subscribe_to_keyboard_events(appwin.get_keyboard(), self._on_key)
        except Exception as e:  # klavye yoksa otopilotla devam
            carb.log_warn(f"[USV] Klavye bağlanamadı ({e}); otopilot açılıyor.")
            self.autopilot = True

    def _on_key(self, event, *_):
        K = carb.input.KeyboardInput
        name = event.input
        if event.type == carb.input.KeyboardEventType.KEY_PRESS:
            self.keys.add(name)
            if name == K.P:
                self.autopilot = not self.autopilot
                print(f"[USV] Otopilot: {'AÇIK' if self.autopilot else 'KAPALI'}")
            elif name == K.C:
                self.follow_cam = not self.follow_cam
            elif name == K.SPACE:
                self.autopilot = False
        elif event.type == carb.input.KeyboardEventType.KEY_RELEASE:
            self.keys.discard(name)
        return True

    wp_i = 0
    ros_cmd = None     # ROS modunda: (sol, sağ) ya da None

    def command(self, t, yaw, yaw_rate, pos=None):
        if self.autopilot and COURSE and pos is not None:
            # basit görüş hattı (LOS) rehberliği: GN1..GN5, sonra rastgele bir hedef dubası.
            # Engelden kaçınmaz — sahne/fizik testi içindir; gerçek otonomi Nav2/GNC'de.
            wps = [(g["x"], g["y"]) for g in COURSE["waypoints"]]
            tg = [b for b in COURSE["buoys"] if b["type"] == "target"]
            if tg:
                wps.append((tg[0]["x"], tg[0]["y"]))
            if self.wp_i >= len(wps):
                return np.zeros(2)
            dx, dy = wps[self.wp_i][0] - pos[0], wps[self.wp_i][1] - pos[1]
            if np.hypot(dx, dy) < 2.0:
                print(f"[USV] Otopilot: nokta {self.wp_i + 1}/{len(wps)} geçildi")
                self.wp_i += 1
                return self.command(t, yaw, yaw_rate, pos)
            err = wrap_pi(np.arctan2(dy, dx) - yaw)
            steer = np.clip(1.2 * err - 0.6 * yaw_rate, -0.7, 0.7)
            thr = 0.8 if abs(err) < 0.6 else 0.3
            return np.clip([thr - steer, thr + steer], -1.0, 1.0)
        if self.autopilot:
            # 30° zigzag: her 20 saniyede rota değişir, PD rota kontrolcüsü
            target = np.deg2rad(30.0) * (1 if int(t // 20) % 2 == 0 else -1)
            err = wrap_pi(target - yaw)
            steer = np.clip(1.5 * err - 0.8 * yaw_rate, -0.6, 0.6)
            thr = 0.75
        else:
            K = carb.input.KeyboardInput
            thr = (1.0 if K.W in self.keys else 0.0) - (1.0 if K.S in self.keys else 0.0)
            steer = (0.6 if K.A in self.keys else 0.0) - (0.6 if K.D in self.keys else 0.0)
            if thr == 0.0 and steer == 0.0 and self.ros_cmd is not None:
                # tuşa basılmıyorsa ROS'tan (GNC'den) gelen sol/sağ komut geçerli
                return np.clip(np.array(self.ros_cmd, float), -1.0, 1.0)
            if thr == 0.0:
                steer *= 1.4  # yerinde dönüş
        # sola dönüş (+yaw) için sağ itici daha fazla
        return np.clip([thr - steer, thr + steer], -1.0, 1.0)


# ============================================================================
# PhysX köprüsü
# ============================================================================
class PhysxBridge:
    """omni.physx üzerinden poz okur, kuvvet/tork uygular.
    Hızlar pozun sonlu farkından hesaplanır (API sürümünden bağımsız)."""

    def __init__(self, stage, path):
        self.path = path
        self.px = omni.physx.get_physx_interface()
        self.sim = omni.physx.get_physx_simulation_interface()
        self.stage_id = omni.usd.get_context().get_stage_id()
        self.body_id = PhysicsSchemaTools.sdfPathToInt(path)
        self.prev = None
        self.v = np.zeros(3)
        self.w = np.zeros(3)
        self._has_torque = hasattr(self.sim, "apply_torque")

    def read(self, dt):
        tr = self.px.get_rigidbody_transformation(self.path)
        if not tr or not tr.get("ret_val", True):
            return None
        p = np.array([tr["position"][0], tr["position"][1], tr["position"][2]], float)
        r = tr["rotation"]  # x, y, z, w
        q = np.array([r[3], r[0], r[1], r[2]], float)
        if self.prev is not None and dt > 0:
            p0, q0 = self.prev
            self.v = (p - p0) / dt
            # q_rel = q * conj(q0)
            w1, x1, y1, z1 = q
            w0, x0, y0, z0 = q0[0], -q0[1], -q0[2], -q0[3]
            dq = np.array([
                w1 * w0 - x1 * x0 - y1 * y0 - z1 * z0,
                w1 * x0 + x1 * w0 + y1 * z0 - z1 * y0,
                w1 * y0 - x1 * z0 + y1 * w0 + z1 * x0,
                w1 * z0 + x1 * y0 - y1 * x0 + z1 * w0,
            ])
            if dq[0] < 0:
                dq = -dq
            self.w = 2.0 * dq[1:] / dt
        self.prev = (p, q)
        return p, q, self.v.copy(), self.w.copy()

    def apply(self, com, F, T):
        c = carb.Float3(*com.tolist())
        self.sim.apply_force_at_pos(self.stage_id, self.body_id, carb.Float3(*F.tolist()), c, "Force")
        if np.linalg.norm(T) < 1e-9:
            return
        if self._has_torque:
            self.sim.apply_torque(self.stage_id, self.body_id, carb.Float3(*T.tolist()))
        else:
            # saf tork = iki zıt kuvvet (kuvvet çifti)
            a = np.cross(T, [1.0, 0.0, 0.0])
            if np.linalg.norm(a) < 1e-6 * np.linalg.norm(T):
                a = np.cross(T, [0.0, 1.0, 0.0])
            a /= np.linalg.norm(a)
            f = np.cross(T, a) / 2.0
            for s in (1.0, -1.0):
                self.sim.apply_force_at_pos(self.stage_id, self.body_id, carb.Float3(*(s * f).tolist()),
                                            carb.Float3(*(com + s * a).tolist()), "Force")


# ============================================================================
# Ana program
# ============================================================================
def main():
    ctx = omni.usd.get_context()
    ctx.new_stage()
    simulation_app.update()
    stage = ctx.get_stage()
    water_mesh, wx0, wy0, buoy_prims = build_scene(stage)
    if COURSE:
        tag = "corridor" if args.course == "corridor" else f"seed{args.course_seed}"
        course_mod.save(COURSE, f"parkur_{tag}.json")
        course_mod.save_waypoints_csv(COURSE, f"gorev_noktalari_{tag}.csv")
        course_mod.save_mission_yaml(COURSE, f"mission_parkur1_{tag}.yaml", parkur=1)   # Jetson run_mission
        course_mod.save_mission_yaml(COURSE, f"mission_tum_{tag}.yaml", parkur=0)       # Parkur-1 + Parkur-2
        nb = {k: sum(1 for b in COURSE["buoys"] if b["type"] == k) for k in ("edge", "obstacle", "target")}
        print(f"[USV] Parkur ({tag}): {nb['edge']} kenar, {nb['obstacle']} engel, {nb['target']} hedef dubası. "
              f"Kaydedildi: parkur_{tag}.json, gorev_noktalari_{tag}.csv")
    simulation_app.update()

    if args.sensors != "none":
        import usv_sensors
        bl = _xform_child(stage, f"{USV_PATH}/base_link", getattr(P, "base_link_offset", (0.0, 0.0, 0.0)))
        usv_sensors.setup(stage, bl, lidar=args.sensors in ("lidar", "all"), zed=args.sensors in ("zed", "all"),
                          zed_frame_skip=args.zed_frame_skip, water_visible=args.lidar_water_visible,
                          zed_rtdetr_input=not args.no_zed_rtdetr_input)
        simulation_app.update()

    if not args.headless:
        try:
            from omni.kit.viewport.utility import get_active_viewport
            get_active_viewport().camera_path = "/World/ChaseCam"
        except Exception as e:
            carb.log_warn(f"[USV] Takip kamerası ayarlanamadı: {e}")

    waves = WaveField(hs=args.hs, tp=args.tp, direction_deg=args.wave_dir, seed=args.seed)
    # ROS köprüsünün LiDAR su süzgeci aynı dalga alanını kurabilsin diye
    import json
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "sim_env.json"), "w") as f:
        json.dump(dict(hs=args.hs, tp=args.tp, wave_dir=args.wave_dir, seed=args.seed,
                       water_animated=not args.headless, floor_z=-0.7 * args.hs - 0.01), f)
    dyn = USVDynamics(P, waves, wind_speed=args.wind, wind_dir_deg=args.wind_dir,
                      current_speed=args.current, current_dir_deg=args.current_dir,
                      battery_v=args.battery_v, disturb=args.disturb,
                      disturb_seed=args.seed if args.disturb_seed is None else args.disturb_seed)
    ctrl = Controls(args.autopilot or (args.headless and not args.ros))
    bridge = PhysxBridge(stage, USV_PATH)
    link = None
    if args.ros:
        import sim_link
        link = sim_link.SimSide(args.ros_host, args.ros_state_port, args.ros_cmd_port, args.ros_timeout)
        print(f"[USV] ROS modu: durum -> {args.ros_host}:{args.ros_state_port}, komut <- :{args.ros_cmd_port} "
              f"(failsafe {args.ros_timeout} s). Köprü: python3 usv_ros_bridge.py")

    state = {"t": 0.0, "pose": None, "cmd": np.zeros(2), "last_print": -1.0,
             "v_prev": None, "acc": np.zeros(3), "ros_fresh": False}
    log_f = open(args.log, "w") if args.log else None
    if log_f:
        log_f.write("t,x,y,z,roll,pitch,yaw,u,v,r,cmd_l,cmd_r,thrust_l,thrust_r,eta\n")

    def on_physics_step(dt):
        s = bridge.read(dt)
        if s is None:
            return
        pos, q, v, w = s
        t = state["t"]
        _, _, yaw = quat_wxyz_to_euler(q)
        if link is not None:
            l_, r_, fresh = link.command()
            ctrl.ros_cmd = (l_, r_)
            state["ros_fresh"] = fresh
            # IMU için özgül kuvvet: dünya ivmesi (süzülmüş sonlu fark) + yerçekimi tepkisi, gövde çerçevesinde
            if state["v_prev"] is not None and dt > 0:
                a = (v - state["v_prev"]) / dt
                state["acc"] = 0.7 * state["acc"] + 0.3 * a
            state["v_prev"] = v.copy()
            Rb = quat_wxyz_to_rot(q)
            f_body = Rb.T @ (state["acc"] + np.array([0.0, 0.0, 9.81]))
            # ROS'a gövde orijini değil base_link gönderilir (bag TF'i sensörleri doğru yere koysun diye)
            arm = Rb @ BASE_LINK_OFFSET
            link.send_state(t, pos + arm, q, v + np.cross(w, arm), w, f_body)
        cmd = ctrl.command(t, yaw, w[2], pos)
        F, T = dyn.compute_wrench(pos, q, v, w, t, cmd, dt)
        bridge.apply(pos, F, T)
        if link is not None:
            # gerçekten uygulanan itki ve kuvvetler (köprü -> /sim/debug/actuation)
            L_ = dyn.last
            vb = quat_wxyz_to_rot(q).T @ v
            wb = quat_wxyz_to_rot(q).T @ w
            link.send_debug(t, dt, (cmd[0], cmd[1], dyn.motor[0], dyn.motor[1], L_["thrust"][0], L_["thrust"][1],
                                    L_["X_thr"], L_["N_thr"], L_["X_damp"], L_["N_damp"],
                                    L_["F_body"][0], L_["F_body"][1], L_["T_body"][2], vb[0], vb[1], wb[2]))
        state["t"] = t + dt
        state["pose"] = (pos, q, v, w)
        state["cmd"] = cmd

    sub = omni.physx.get_physx_interface().subscribe_physics_step_events(on_physics_step)

    timeline = omni.timeline.get_timeline_interface()
    timeline.play()
    print("[USV] Simülasyon başladı. W/S gaz, A/D dümen, P otopilot, C kamera, Boşluk dur.")
    print(f"[USV] Tekne: {args.vessel} ({P.length} m, {P.mass} kg, itki {P.thrust_fwd_max:.1f}/{P.thrust_rev_max:.1f} N ileri/geri)")
    print(f"[USV] Deniz: Hs={args.hs} m, Tp={args.tp} s | Rüzgar {args.wind} m/s | Akıntı {args.current} m/s"
          f" | Batarya {args.battery_v or 18.5} V (itki x{dyn.thrust_scale:.2f}) | Bozucu x{args.disturb}")

    while simulation_app.is_running():
        simulation_app.update()
        if not timeline.is_playing() or state["pose"] is None:
            continue
        t = state["t"]
        pos, q, v, w = state["pose"]
        R = quat_wxyz_to_rot(q)
        roll, pitch, yaw = quat_wxyz_to_euler(q)

        if not args.headless:
            # su mesh'ini tekneyle birlikte kaydır (ızgara adımına oturtarak)
            step = args.water_size / (args.water_res - 1)
            cx, cy = np.round(pos[0] / step) * step, np.round(pos[1] / step) * step
            xs, ys = wx0 + cx, wy0 + cy
            zs = waves.elevation(xs, ys, t)
            pts = np.stack([xs, ys, zs], -1).astype(np.float32)
            water_mesh.GetPointsAttr().Set(Vt.Vec3fArray.FromNumpy(pts))

            if buoy_prims and args.buoy_motion > 0:
                bx = np.array([b[1] for b in buoy_prims]); by = np.array([b[2] for b in buoy_prims])
                k = args.buoy_motion
                ez = waves.elevation(bx, by, t) * k
                sx_ = (waves.elevation(bx + 0.25, by, t) - waves.elevation(bx - 0.25, by, t)) / 0.5 * k
                sy_ = (waves.elevation(bx, by + 0.25, t) - waves.elevation(bx, by - 0.25, t)) / 0.5 * k
                for (bp, x0_, y0_), z_, gx_, gy_ in zip(buoy_prims, ez, sx_, sy_):
                    # dalga eğimi kadar yatma (küçük açı): x eğimi -> y ekseni etrafında
                    ax_, ay_ = -np.clip(gy_, -0.3, 0.3) / 2, np.clip(gx_, -0.3, 0.3) / 2
                    nq = np.sqrt(1 + ax_ * ax_ + ay_ * ay_)
                    sm.set_pose(bp, (x0_, y0_, z_), (1 / nq, ax_ / nq, ay_ / nq, 0))

            if ctrl.follow_cam:
                fwd = np.array([np.cos(yaw), np.sin(yaw), 0.0])
                eye = pos - CAM_BACK * fwd + np.array([0, 0, CAM_UP])
                target = pos + 0.6 * P.length * fwd
                view = Gf.Matrix4d().SetLookAt(Gf.Vec3d(*eye), Gf.Vec3d(*target), Gf.Vec3d(0, 0, 1))
                cam_prim = stage.GetPrimAtPath("/World/ChaseCam")
                xf = UsdGeom.Xformable(cam_prim)
                ops = xf.GetOrderedXformOps()
                op = ops[0] if ops else xf.AddTransformOp()
                op.Set(view.GetInverse())

        v_b = R.T @ v
        if log_f:
            th = dyn.last.get("thrust", np.zeros(2))
            log_f.write(f"{t:.3f},{pos[0]:.3f},{pos[1]:.3f},{pos[2]:.3f},{np.degrees(roll):.2f},"
                        f"{np.degrees(pitch):.2f},{np.degrees(yaw):.2f},{v_b[0]:.3f},{v_b[1]:.3f},"
                        f"{np.degrees(w[2]):.2f},{state['cmd'][0]:.2f},{state['cmd'][1]:.2f},"
                        f"{th[0]:.1f},{th[1]:.1f},{dyn.last.get('eta_here', 0):.3f}\n")
        if t - state["last_print"] >= 1.0:
            state["last_print"] = t
            sp = np.linalg.norm(v[:2])
            print(f"t={t:6.1f}s  hız={sp:4.2f} m/s ({sp * 1.944:4.1f} kn)  rota={np.degrees(yaw):6.1f}°  "
                  f"roll={np.degrees(roll):5.1f}°  pitch={np.degrees(pitch):5.1f}°  z={pos[2]:5.2f} m  "
                  f"motor=[{state['cmd'][0]:+.2f} {state['cmd'][1]:+.2f}]  "
                  f"{'AP' if ctrl.autopilot else ('ROS' if (link and state['ros_fresh']) else ('ROS-bekliyor' if link else 'EL'))}")
        if args.duration and t >= args.duration:
            break

    sub = None
    if link is not None:
        link.close()
    if log_f:
        log_f.close()
        print(f"[USV] Kayıt yazıldı: {args.log}")
    timeline.stop()
    simulation_app.close()


if __name__ == "__main__":
    main()
