"""RoboSense Airy 96 LiDAR ve ZED 1 kamera — Isaac Sim 6.2 RTX sensörleri + ROS 2 yayını.

Yerleşim bag'deki /tf_static değerleriyle birebir aynıdır (bridge_core.STATIC_TF):
    base_link -> rslidar          (0.55, 0, 0.92)  q_xyzw = (0.6631, 0, 0.7485, 0)  # yan yatık, kubbe ileri
    base_link -> zed_camera_link  (0.55, 0, 0.82)  birim
Sim'deki base_link, gövde (ağırlık merkezi) orijinine göre P.base_link_offset kadar kaydırılmış bir
çerçevedir; böylece bag TF'i LiDAR'ı modeldeki direk tepesine oturtur (usv_physics.NavidaCatParams).

Yayınlanan (Isaac'in kendi Humble köprüsüyle, timeline oynarken):
    /rslidar_points                     sensor_msgs/PointCloud2   frame rslidar   10 Hz (x,y,z,intensity)
    /zed_node/left/image_rect_color     sensor_msgs/Image (rgb8)  frame zed_left_camera_optical_frame
    /zed_node/left/camera_info          sensor_msgs/CameraInfo
    /zed_node/depth/depth_registered    sensor_msgs/Image (32FC1, metre)
    /image_rect, /camera_info_rect      aynı görüntü, RT-DETR girişi (gerçekte isaac_ros_zed zed_mono_rect
                                        fragment'ı üretir; simde o fragment çalışmaz)
Topic adları ve 640x360 gerçek yığınla aynıdır (rtdetr_zed_tracker NOTES §3, fusion_params.yaml:
zed.yaml pub_downscale_factor 2.0). Derinlik camera_info'su ayrıca yayınlanmaz: kayıtlı derinlik soldaki
görüntüyle aynı iç parametrelere sahip; depth_fusion'a depth_info_topic:=/zed_node/left/camera_info verilir.

Airy 96 modeli (üretici veri sayfası): 96 kanal, yatay 360° x dikey 0..90° (yarım küre),
yatay çözünürlük 0.4° @10 Hz, dikey ~0.947°, menzil 0.1..60 m (30 m @%10 yansıtıcılık), ±3 cm.
ZED 1: 640x360 yayın (HD720 / 2), fx=329.4 px (~88° x 57° FOV), 12 cm taban çizgisi; derinlik 0.3..20 m. Sol objektif yayınlanır.
"""
from __future__ import annotations

import carb
import numpy as np
from pxr import Gf, Sdf, UsdGeom, Vt

# bag q_xyzw -> USD wxyz
_Q_BAG_XYZW = (0.663135442658876, 2.4358324922010053e-06, 0.7484994219611155, -2.7493918966180784e-06)
LIDAR_T = (0.55, 0.0, 0.92)
LIDAR_Q_WXYZ = (_Q_BAG_XYZW[3], _Q_BAG_XYZW[0], _Q_BAG_XYZW[1], _Q_BAG_XYZW[2])
ZED_T = (0.55, 0.0, 0.82)
ZED_LEFT_Y = 0.06                         # sol objektif: taban çizgisinin yarısı
# zed_camera_link (x ileri, z yukarı) -> USD kamera (-Z bakış, +Y yukarı)
USD_CAM_Q_WXYZ = (0.5, 0.5, -0.5, -0.5)

AIRY = dict(channels=96, elev_min=0.0, elev_max=90.0, hz=10, az_res=0.4, near=0.1, far=60.0,
            far_10pct=30.0, accuracy=0.03)
# Gerçek ZED sol rectified: fx = 658.8 px @1280x720 (buoy_map_params camera_fx_px) -> 88.34° yatay FOV.
# Yayın gerçekte olduğu gibi yarı çözünürlükte (640x360, fx 329.4); FOV çözünürlükten bağımsız.
ZED_FX_PX_HD720 = 658.8
ZED = dict(width=640, height=360, hfov_deg=float(np.degrees(2 * np.arctan(640.0 / ZED_FX_PX_HD720))),
           near=0.3, far=20.0)


def _xform(stage, path, t, q_wxyz=None):
    x = UsdGeom.Xform.Define(stage, path)
    x.ClearXformOpOrder()
    x.AddTranslateOp(UsdGeom.XformOp.PrecisionDouble).Set(Gf.Vec3d(*t))
    if q_wxyz is not None:
        w, a, b, c = q_wxyz
        x.AddOrientOp(UsdGeom.XformOp.PrecisionDouble).Set(Gf.Quatd(w, Gf.Vec3d(a, b, c)).GetNormalized())
    return x.GetPrim()


def _set(prim, name, value, sdf_type):
    attr = prim.GetAttribute(name)
    if not attr.IsValid():
        attr = prim.CreateAttribute(name, sdf_type)
    attr.Set(value)


def _airy_attributes():
    n = AIRY["channels"]
    rate = int(round(360.0 * AIRY["hz"] / AIRY["az_res"]))          # 9000 tik/s -> 0.4° adım
    tick_ns = 1e9 / rate
    fire = [int(i * 1000) for i in range(n)]                         # 96 µs < 111 µs tik süresi
    assert fire[-1] < tick_ns
    e = "omni:sensor:Core:emitterState:s001:"
    F, U, T, B, FA, UA = (Sdf.ValueTypeNames.Float, Sdf.ValueTypeNames.UInt, Sdf.ValueTypeNames.Token,
                          Sdf.ValueTypeNames.Bool, Sdf.ValueTypeNames.FloatArray, Sdf.ValueTypeNames.UIntArray)
    c = "omni:sensor:Core:"
    return [
        ("omni:sensor:marketName", "RoboSense Airy 96 (sim)", Sdf.ValueTypeNames.String),
        ("omni:sensor:tickRate", float(AIRY["hz"]), F),
        (c + "scanType", "ROTARY", T),
        (c + "scanRateBaseHz", AIRY["hz"], U),
        (c + "patternFiringRateHz", rate, U),
        (c + "numberOfEmitters", n, U),
        (c + "numberOfChannels", n, U),
        (c + "validStartAzimuthDeg", 0.0, F),
        (c + "validEndAzimuthDeg", 360.0, F),
        (c + "nearRangeM", AIRY["near"], F),
        (c + "rangeOffsetM", 0.08, F),        # LiDAR gövdesini temsil eden kürenin (r=5.5 cm) içinden görebilsin
        (c + "farRangeM", AIRY["far"], F),
        (c + "rangeCount", 1, U),
        (c + "rangesMinM", Vt.FloatArray([AIRY["near"]]), FA),
        (c + "rangesMaxM", Vt.FloatArray([AIRY["far"]]), FA),
        (c + "minReflectance", 0.1, F),
        (c + "minReflectionRangeM", AIRY["far_10pct"], F),
        (c + "rangeAccuracyM", AIRY["accuracy"], F),
        (c + "maxReturns", 1, U),
        (c + "waveLengthNm", 905.0, F),
        (c + "accumulateOutputs", True, B),
        (e + "azimuthDeg", Vt.FloatArray([0.0] * n), FA),
        (e + "elevationDeg", Vt.FloatArray(np.linspace(AIRY["elev_min"], AIRY["elev_max"], n).tolist()), FA),
        (e + "fireTimeNs", Vt.UIntArray(fire), UA),
        (e + "channelId", Vt.UIntArray(list(range(1, n + 1))), UA),
    ]


# --- LiDAR malzemeleri (SimReady non-visual) ------------------------------------------------------
# Gerçek bag (lidar_multiple, 29 tarama): sahneden ~3900 nokta/tarama, su yüzeyinden belirgin dönüş YOK
# (yükseklik dağılımında su düzlemi tepesi görülmüyor; düşük noktalar < %5). 905 nm'de su ışığı soğurur ve
# aynasal yansıtır -> "water" taban malzemesi bu davranışı verir. Diğer malzemeler gerçek karşılıklarına eşlenir.
NONVISUAL_SETTING = "/rtx/materialDb/nonVisualMaterialCSV/enabled"
_NV_PREFIX = "omni:simready:nonvisual"
_NV_MAP = [  # (malzeme adı parçası, taban)
    ("Water", "water"), ("Land", "stone"),
    ("Steel", "steel"), ("Frame", "aluminum"), ("Motor", "plastic"), ("Black", "plastic"),
    ("NavyHull", "fiberglass"), ("Hull", "fiberglass"), ("WhiteBody", "fiberglass"), ("Hatch", "fiberglass"),
    ("Buoy", "plastic"), ("Target", "plastic"), ("Sausage", "plastic"), ("Latch", "plastic"),
]


def enable_nonvisual_materials():
    """Sahne kurulmadan ÖNCE çağrılmalı (RTX malzeme veritabanı bu ayarı okur)."""
    carb.settings.get_settings().set(NONVISUAL_SETTING, True)


def apply_nonvisual_materials(stage, water_visible=False):
    """/World/Looks altındaki tüm malzemelere non-visual taban/kaplama yazar. Döndürür: {yol: taban}."""
    from pxr import Usd, UsdShade

    out = {}
    for prim in Usd.PrimRange(stage.GetPrimAtPath("/World/Looks")):
        if not prim.IsA(UsdShade.Material):
            continue
        name = prim.GetName()
        base = next((b for key, b in _NV_MAP if key in name), "plastic")
        if base == "water" and water_visible:
            base = "concrete"                       # hata ayıklama: suyu LiDAR'a görünür yap
        _set(prim, f"{_NV_PREFIX}:base", base, Sdf.ValueTypeNames.Token)
        _set(prim, f"{_NV_PREFIX}:coating", "paint" if base == "fiberglass" else "none", Sdf.ValueTypeNames.Token)
        _set(prim, f"{_NV_PREFIX}:attributes", Vt.TokenArray([]), Sdf.ValueTypeNames.TokenArray)
        out[str(prim.GetPath())] = base
    return out


def _enable_ros_extensions():
    mgr = __import__("omni.kit.app", fromlist=["get_app"]).get_app().get_extension_manager()
    for ext in ("isaacsim.sensors.experimental.rtx", "isaacsim.ros2.bridge"):
        if not mgr.is_extension_enabled(ext):
            mgr.set_extension_enabled_immediate(ext, True)
    carb.log_info("[USV] ROS 2 köprü eklentisi etkin")


def build_airy(stage, base_link_path):
    from isaacsim.sensors.experimental.rtx import Lidar

    mount = _xform(stage, f"{base_link_path}/rslidar", LIDAR_T, LIDAR_Q_WXYZ)
    path = f"{mount.GetPath()}/airy96"
    lidar = Lidar(path, tick_rate=float(AIRY["hz"]), aux_output_level="NONE")
    prim = stage.GetPrimAtPath(path)
    for name, value, tp in _airy_attributes():
        _set(prim, name, value, tp)
    return path, lidar


def build_zed(stage, base_link_path):
    _xform(stage, f"{base_link_path}/zed_camera_link", ZED_T)
    left = _xform(stage, f"{base_link_path}/zed_camera_link/zed_left_camera_frame", (0.0, ZED_LEFT_Y, 0.0))
    cam = UsdGeom.Camera.Define(stage, f"{left.GetPath()}/zed_left_optical")
    cam.ClearXformOpOrder()
    w, a, b, c = USD_CAM_Q_WXYZ
    cam.AddOrientOp(UsdGeom.XformOp.PrecisionDouble).Set(Gf.Quatd(w, Gf.Vec3d(a, b, c)))
    ha = 20.955
    f = ha / 2.0 / np.tan(np.radians(ZED["hfov_deg"] / 2.0))
    cam.CreateHorizontalApertureAttr(ha)
    cam.CreateVerticalApertureAttr(ha * ZED["height"] / ZED["width"])
    cam.CreateFocalLengthAttr(float(f))
    cam.CreateClippingRangeAttr(Gf.Vec2f(ZED["near"], ZED["far"]))
    return str(cam.GetPath())


def _tune_camera_graph(graph_path, width, height, frame_skip):
    import omni.graph.core as og

    graph = og.get_graph_by_path(graph_path)
    if graph is None:
        return
    for node in graph.get_nodes():
        tn = node.get_type_name()
        for name, val in (("inputs:width", width), ("inputs:height", height)) if tn.endswith(
                "IsaacCreateRenderProduct") else (("inputs:frameSkipCount", frame_skip),) if "ROS2" in tn else ():
            if node.get_attribute_exists(name):
                og.Controller.attribute(name, node).set(val)


def setup(stage, base_link_path, lidar=True, zed=True, zed_frame_skip=1, water_visible=False,
          zed_rtdetr_input=True):
    """Sensörleri kurar ve ROS 2 graph'larını oluşturur. timeline.play() ÖNCESİ çağrılmalı."""
    _enable_ros_extensions()
    if lidar:
        enable_nonvisual_materials()
        m = apply_nonvisual_materials(stage, water_visible)
        print(f"[USV] LiDAR malzemeleri: {len(m)} malzeme; su = {'GÖRÜNÜR (hata ayıklama)' if water_visible else 'water (dönüş yok denecek kadar az)'}")
    from isaacsim.ros2.nodes import (Ros2CameraGraphConfig, Ros2RtxLidarGraphConfig, create_ros2_camera_graph,
                                     create_ros2_rtx_lidar_graph)
    out = {}
    if lidar:
        lpath, _ = build_airy(stage, base_link_path)
        create_ros2_rtx_lidar_graph(Ros2RtxLidarGraphConfig(
            graph_path="/Graph/ROS_Airy96", lidar_prim=lpath, frame_id="rslidar",
            publish_laser_scan=False, publish_point_cloud=True, point_cloud_topic="/rslidar_points_raw",
            metadata={"Intensity"}))
        out["lidar"] = lpath
        print(f"[USV] Airy 96 LiDAR: {lpath} -> /rslidar_points_raw (köprü su dönüşlerini ayıklayıp /rslidar_points yayınlar; frame rslidar, {AIRY['hz']} Hz, "
              f"{AIRY['channels']} kanal, 0-90°, {AIRY['far']:.0f} m)")
    if zed:
        cpath = build_zed(stage, base_link_path)
        g = create_ros2_camera_graph(Ros2CameraGraphConfig(
            graph_path="/Graph/ROS_ZED", camera_prim=cpath, frame_id="zed_left_camera_optical_frame",
            camera_info_topic="/zed_node/left/camera_info",
            publish_rgb=True, rgb_topic="/zed_node/left/image_rect_color", rgb_type="rgb",
            publish_depth=True, depth_topic="/zed_node/depth/depth_registered"))
        _tune_camera_graph(g, ZED["width"], ZED["height"], zed_frame_skip)
        if zed_rtdetr_input:
            # RT-DETR fragment'ının girişi; ikinci render product (640x360, ucuz)
            g2 = create_ros2_camera_graph(Ros2CameraGraphConfig(
                graph_path="/Graph/ROS_ZED_RTDETR", camera_prim=cpath, frame_id="zed_left_camera_optical_frame",
                camera_info_topic="/camera_info_rect",
                publish_rgb=True, rgb_topic="/image_rect", rgb_type="rgb", publish_depth=False))
            _tune_camera_graph(g2, ZED["width"], ZED["height"], zed_frame_skip)
        out["zed"] = cpath
        fx = ZED["width"] / 2 / np.tan(np.radians(ZED["hfov_deg"] / 2))
        print(f"[USV] ZED 1: {cpath} -> /zed_node/left/image_rect_color, /zed_node/depth/depth_registered"
              f"{', /image_rect' if zed_rtdetr_input else ''} ({ZED['width']}x{ZED['height']}, fx={fx:.1f}, "
              f"frame_skip={zed_frame_skip})")
    return out
