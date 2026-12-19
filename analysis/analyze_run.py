#!/usr/bin/env python3
"""Bir sim koşusunun rosbag'inden makale şekilleri ve metrikleri üretir (PC'de; ROS kurulumu gerekmez).

    python3 analysis/analyze_run.py ~/jetson/usv_bags/20261209_2230_corridor_t1 \
        --course ~/usv_sim/parkur_corridor.json

Girdi: jetson/record_run.sh'in klasörü (bag/, msg_defs/, mission.yaml, meta.yaml).
Çıktı (<koşu>/analysis/ altında):
    fig1_trajectory.{pdf,png}     harita: gerçek dubalar, haritalanan dubalar (2σ), görev rotası, yörünge
    fig2_tracking.{pdf,png}       hız ref/gerçek, ILOS yön hatası, çapraz yol hatası (XTE), motor komutları
    fig3_localization.{pdf,png}   tahmin (/odom) - sim gerçeği konum ve yön hatası
    fig4_mapping.{pdf,png}        duba başına konum hatası, onaylı duba sayısı - zaman
    fig5_detection_range.{pdf,png} LiDAR ve kamera tespit mesafesi dağılımı
    fig6_xte_distribution.{pdf,png}
    metrics.json, metrics.md      sayısal özet (tablo), gates.csv, buoys.csv, timeseries.csv (20 Hz)

Koordinatlar: hepsi odom çerçevesinde. Sim dünyasının orijini = görev datumu = localization datumu, bu yüzden
parkur JSON'undaki x/y, /sim/ground_truth/odom ve /odom doğrudan karşılaştırılabilir.
Zaman: sim zamanı (mesaj başlıkları). Başlıksız mesajlar (/cmd_vel, Float64) bag'deki /clock ile sim
zamanına çevrilir.
"""
import argparse
import csv
import json
import math
import re
import sys
from pathlib import Path

import numpy as np
import yaml

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Circle, Patch  # noqa: E402

try:
    from rosbags.highlevel import AnyReader
    from rosbags.typesys import Stores, get_types_from_msg, get_typestore
except ImportError:
    sys.exit("rosbags gerekli:  pip install --user rosbags  (ROS kurulumu gerekmez)")

# ───────────────────────────── stil ─────────────────────────────
COL1, COL2 = 3.5, 7.16          # IEEE tek / çift sütun genişliği [in]
plt.rcParams.update({
    "font.family": "serif", "font.size": 8, "axes.labelsize": 8, "axes.titlesize": 8,
    "legend.fontsize": 7, "xtick.labelsize": 7, "ytick.labelsize": 7, "lines.linewidth": 1.0,
    "axes.grid": True, "grid.alpha": 0.3, "grid.linewidth": 0.5, "savefig.bbox": "tight",
    "savefig.pad_inches": 0.02, "pdf.fonttype": 42, "ps.fonttype": 42,
})
C_REF, C_GT, C_EST = "#444444", "#1f77b4", "#ff7f0e"
C_L, C_R = "#d62728", "#2ca02c"
BUOY_STYLE = {   # parkur JSON 'type' -> (renk, etiket)
    "edge": ("#ff8c00", "Kapı dubası"), "obstacle": ("#7f7f7f", "Engel"),
    "target": ("#9467bd", "Hedef"),
}
BUOY_RADIUS = 0.26              # scene_models: armut duba çapı 0.52 m


# ───────────────────────────── okuma ─────────────────────────────
def stamp(h):
    return h.stamp.sec + h.stamp.nanosec * 1e-9


def yaw_of(q):
    return math.atan2(2 * (q.w * q.z + q.x * q.y), 1 - 2 * (q.y * q.y + q.z * q.z))


def load_typestore(run):
    ts = get_typestore(Stores.ROS2_HUMBLE)
    defs, consts = {}, {}
    for f in sorted((run / "msg_defs").glob("*/msg/*.msg")):
        name = f"{f.parent.parent.name}/msg/{f.stem}"
        txt = f.read_text()
        try:
            defs.update(get_types_from_msg(txt, name))
        except Exception as e:  # noqa: BLE001
            print(f"  uyarı: {name} çözümlenemedi ({e})")
        consts[name] = {int(m.group(2)): m.group(1) for m in
                        re.finditer(r"^\s*u?int\d+\s+([A-Z][A-Z0-9_]*)\s*=\s*(-?\d+)", txt, re.M)}
    # bağımlılık sırası bilinmiyor: kayıt olmayanları tekrar dene
    pending = dict(defs)
    for _ in range(5):
        failed = {}
        for k, v in pending.items():
            try:
                ts.register({k: v})
            except Exception:  # noqa: BLE001
                failed[k] = v
        if not failed or len(failed) == len(pending):
            pending = failed
            break
        pending = failed
    if pending:
        print(f"  uyarı: kaydedilemeyen tipler (o topic'ler atlanır): {sorted(pending)}")
    return ts, consts


class Bag:
    def __init__(self, run):
        self.run = run
        bag = run / "bag" if (run / "bag").is_dir() else run
        self.ts, self.consts = load_typestore(run)
        self.reader = AnyReader([bag], default_typestore=self.ts)
        self.reader.open()
        self.topics = {c.topic: c for c in self.reader.connections}
        clk = [(t * 1e-9, m.clock.sec + m.clock.nanosec * 1e-9) for t, m in self.iter("/clock")]
        if clk:
            a = np.array(clk)
            self._wall, self._sim = a[:, 0], a[:, 1]
        else:
            self._wall = self._sim = None
            print("  uyarı: /clock yok; başlıksız mesajlar bag zamanıyla kullanılacak")

    def has(self, topic):
        return topic in self.topics

    def iter(self, topic):
        conns = [c for c in self.reader.connections if c.topic == topic]
        if not conns:
            return
        for conn, t, raw in self.reader.messages(connections=conns):
            try:
                yield t, self.reader.deserialize(raw, conn.msgtype)
            except Exception as e:  # noqa: BLE001
                print(f"  uyarı: {topic} çözülemedi ({e}); atlanıyor")
                return

    def sim_time(self, t_bag_ns):
        tw = np.asarray(t_bag_ns, float) * 1e-9
        if self._wall is None:
            return tw
        return np.interp(tw, self._wall, self._sim)


def read_odom(bag, topic):
    rows = [(stamp(m.header), m.pose.pose.position.x, m.pose.pose.position.y, yaw_of(m.pose.pose.orientation),
             m.twist.twist.linear.x, m.twist.twist.linear.y, m.twist.twist.angular.z)
            for _, m in bag.iter(topic)]
    if not rows:
        return None
    a = np.array(rows)
    a = a[np.argsort(a[:, 0])]
    return dict(t=a[:, 0], x=a[:, 1], y=a[:, 2], yaw=a[:, 3], u=a[:, 4], v=a[:, 5], r=a[:, 6])


def read_scalar_series(bag, topic, fn):
    tb, vals = [], []
    for t, m in bag.iter(topic):
        tb.append(t)
        vals.append(fn(m))
    if not tb:
        return None, None
    return bag.sim_time(tb), np.array(vals, float)


def last_msg(bag, topic):
    last = None
    for _, m in bag.iter(topic):
        last = m
    return last


# ───────────────────────────── geometri ─────────────────────────────
def unwrap_diff(a, b):
    return (a - b + np.pi) % (2 * np.pi) - np.pi


def xte_along(px, py, poly):
    """İşaretli çapraz yol hatası (+ = iskele/sol) ve aktif bölüm indeksi.
    Bölüm indeksi geri gitmez: bir sonraki bölüme, tekne onun izdüşüm aralığına girip ona en az mevcut
    bölüm kadar yakın olduğunda geçilir (köşelerde ileri-geri sıçramayı önler)."""
    P = np.asarray(poly, float)
    n = len(P) - 1
    e = np.full(len(px), np.nan)
    seg = np.zeros(len(px), int)

    def proj(j, x, y):
        a, d = P[j], P[j + 1] - P[j]
        s_ = float(np.clip(((x - a[0]) * d[0] + (y - a[1]) * d[1]) / (d @ d), 0.0, 1.0))
        q = a + s_ * d
        dist = math.hypot(x - q[0], y - q[1])
        cross = d[0] * (y - a[1]) - d[1] * (x - a[0])
        return dist, math.copysign(dist, cross), s_

    k = 0
    for i, (x, y) in enumerate(zip(px, py)):
        while k + 1 < n:
            dn, _, sn = proj(k + 1, x, y)
            dk, _, sk = proj(k, x, y)
            if sn > 0.0 and (dn <= dk or sk >= 1.0):
                k += 1
            else:
                break
        _, signed, _ = proj(k, x, y)
        e[i], seg[i] = signed, k
    return e, seg


def path_length(x, y):
    return float(np.sum(np.hypot(np.diff(x), np.diff(y)))) if len(x) > 1 else 0.0


def stats(v):
    v = np.asarray(v, float)
    v = v[np.isfinite(v)]
    if v.size == 0:
        return dict(n=0)
    return dict(n=int(v.size), mean=float(v.mean()), std=float(v.std()), rms=float(np.sqrt(np.mean(v ** 2))),
                mae=float(np.mean(np.abs(v))), max_abs=float(np.max(np.abs(v))),
                p95_abs=float(np.percentile(np.abs(v), 95)))


def gates_from_course(course):
    g = {}
    for b in course["buoys"]:
        if b.get("type") == "edge" and "gate" in b:
            g.setdefault(b["gate"], []).append(b)
    out = []
    for k in sorted(g):
        if len(g[k]) == 2:
            a, b = g[k]
            out.append(dict(gate=k, parkur=a.get("parkur"), a=(a["x"], a["y"]), b=(b["x"], b["y"])))
    return out


def gate_crossings(t, x, y, gates):
    res = []
    for g in gates:
        a, b = np.array(g["a"]), np.array(g["b"])
        c, w = (a + b) / 2, np.linalg.norm(b - a)
        ax = (b - a) / w                              # kapı ekseni
        nrm = np.array([-ax[1], ax[0]])               # kapı normali
        side = (x - c[0]) * nrm[0] + (y - c[1]) * nrm[1]
        along = (x - c[0]) * ax[0] + (y - c[1]) * ax[1]
        idx = np.where(np.sign(side[:-1]) * np.sign(side[1:]) < 0)[0]
        hit = None
        for i in idx:
            f = side[i] / (side[i] - side[i + 1])
            off = along[i] + f * (along[i + 1] - along[i])
            if abs(off) <= w / 2 + 2.0:
                hit = (i, f, off)
                break
        if hit is None:
            res.append(dict(gate=g["gate"], parkur=g["parkur"], width_m=w, passed=False))
            continue
        i, f, off = hit
        tc = t[i] + f * (t[i + 1] - t[i])
        dirv = np.array([x[i + 1] - x[i], y[i + 1] - y[i]])
        # + = teknenin gidiş yönüne göre iskele (sol) tarafa kayma
        left = np.array([-dirv[1], dirv[0]])
        sgn = 1.0 if left @ ax > 0 else -1.0
        off_port = sgn * off
        clear = w / 2 - abs(off) - BUOY_RADIUS
        res.append(dict(gate=g["gate"], parkur=g["parkur"], width_m=w, passed=abs(off) < w / 2 - BUOY_RADIUS,
                        t=tc, offset_port_m=off_port, offset_norm=off_port / (w / 2),
                        clearance_to_buoy_surface_m=clear))
    return res


def match_buoys(mapped, truth, gate_m=2.0):
    """Açgözlü en yakın eşleme (gate_m içinde). mapped/truth: [(x, y), ...]"""
    pairs = []
    if mapped and truth:
        M, T = np.array(mapped, float), np.array(truth, float)
        D = np.hypot(M[:, None, 0] - T[None, :, 0], M[:, None, 1] - T[None, :, 1])
        used_m, used_t = set(), set()
        for flat in np.argsort(D, axis=None):
            i, j = divmod(int(flat), D.shape[1])
            if i in used_m or j in used_t or D[i, j] > gate_m:
                continue
            used_m.add(i)
            used_t.add(j)
            pairs.append((i, j, float(D[i, j])))
    return pairs


# ───────────────────────────── ana ─────────────────────────────
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("run", type=Path, help="record_run.sh klasörü")
    ap.add_argument("--course", type=Path, default=Path.home() / "usv_sim/parkur_corridor.json")
    ap.add_argument("--out", type=Path, default=None)
    ap.add_argument("--lang", choices=["tr", "en"], default="en", help="şekil etiket dili (makale için en)")
    ap.add_argument("--invert-left", type=int, default=1,
                    help="gnc_params thrust_allocator invert_left (1): /ap/joy sol ekseni fiziksel itkinin tersi")
    ap.add_argument("--invert-right", type=int, default=0, help="gnc_params invert_right (0)")
    ap.add_argument("--range-m", type=float, default=10.0,
                    help="haritalama paydası: yörüngeye bu mesafeden yakın geçilen dubalar (algı menzili)")
    a = ap.parse_args()
    run = a.run.expanduser().resolve()
    out = (a.out or run / "analysis").expanduser()
    out.mkdir(parents=True, exist_ok=True)
    L = LABELS[a.lang]

    course = json.loads(a.course.expanduser().read_text())
    print(f"[analiz] {run}\n  parkur: {a.course} ({len(course['buoys'])} duba, {len(course['waypoints'])} GN)")
    bag = Bag(run)
    print(f"  topic'ler: {len(bag.topics)}")

    gt = read_odom(bag, "/sim/ground_truth/odom")
    est = read_odom(bag, "/odom")
    if gt is None and est is None:
        sys.exit("Ne /sim/ground_truth/odom ne /odom var.")
    ref_traj = gt if gt is not None else est
    if gt is None:
        print("  uyarı: sim gerçeği yok; yörünge ve XTE /odom'dan (tahmin)")

    # görev rotası
    wp_msg = last_msg(bag, "/mission_waypoints")
    if wp_msg is not None and len(wp_msg.poses):
        wps = [(p.pose.position.x, p.pose.position.y) for p in wp_msg.poses]
        wp_src = "/mission_waypoints"
    else:
        wps = [(g["x"], g["y"]) for g in course["waypoints"]]
        wp_src = "parkur JSON"

    # görev penceresi: nav2_state ACTIVE -> SUCCEEDED/ABORTED
    t_start = t_end = None
    status = []
    st_names = {}
    for k, v in bag.consts.items():
        if k.endswith("/MissionStatus"):
            st_names = v
    # MissionStatus'ta başlık yok: zaman, bag alım zamanından /clock ile
    for tb, m in bag.iter("/mission_status"):
        tt = stamp(m.header) if hasattr(m, "header") else float(bag.sim_time([tb])[0])
        status.append((tt, int(m.nav2_state), int(getattr(m, "current_waypoint", -1))))
    for tt, s, _ in status:
        nm = st_names.get(s, str(s))
        if t_start is None and "ACTIVE" in nm:
            t_start = tt
        if t_start is not None and t_end is None and any(w in nm for w in ("SUCCEEDED", "ABORTED", "CANCELED")):
            t_end = tt
    final_state = st_names.get(status[-1][1], str(status[-1][1])) if status else "bilinmiyor"

    t_cmd, cmd = read_scalar_series(bag, "/cmd_vel", lambda m: (m.linear.x, m.angular.z))
    if t_start is None:
        if t_cmd is not None and np.any(np.abs(cmd[:, 0]) > 1e-3):
            t_start = float(t_cmd[np.argmax(np.abs(cmd[:, 0]) > 1e-3)])
        else:
            t_start = float(ref_traj["t"][0])
        print("  uyarı: /mission_status ACTIVE yok; başlangıç ilk hız komutundan")
    if t_end is None:
        t_end = float(t_cmd[np.nonzero(np.abs(cmd[:, 0]) > 1e-3)[0][-1]]) if t_cmd is not None and \
            np.any(np.abs(cmd[:, 0]) > 1e-3) else float(ref_traj["t"][-1])
    print(f"  görev: {t_start:.1f} -> {t_end:.1f} s sim ({t_end - t_start:.1f} s), son durum {final_state}")

    # ortak 20 Hz ızgara
    T = np.arange(t_start, t_end, 0.05)
    def rs(src, key):
        return np.interp(T, src["t"], src[key]) if src is not None else np.full(T.shape, np.nan)
    def rs_yaw(src):
        if src is None:
            return np.full(T.shape, np.nan)
        return np.interp(T, src["t"], np.unwrap(src["yaw"]))
    X, Y = rs(ref_traj, "x"), rs(ref_traj, "y")
    U_gt, U_est = rs(gt, "u"), rs(est, "u")
    SOG = np.hypot(rs(ref_traj, "u"), rs(ref_traj, "v"))
    u_ref = np.interp(T, t_cmd, cmd[:, 0]) if t_cmd is not None else np.full(T.shape, np.nan)
    e_ilos = np.interp(T, t_cmd, cmd[:, 1]) if t_cmd is not None else np.full(T.shape, np.nan)

    # XTE: başlangıç konumu + görev noktaları
    poly = [(float(X[0]), float(Y[0]))] + wps
    xte, seg = xte_along(X, Y, poly)

    # lokalizasyon hatası
    if gt is not None and est is not None:
        pos_err = np.hypot(rs(est, "x") - rs(gt, "x"), rs(est, "y") - rs(gt, "y"))
        hdg_err = np.degrees(unwrap_diff(rs_yaw(est), rs_yaw(gt)))
    else:
        pos_err = hdg_err = None

    # motor komutları (thrust_allocator: axes = [sol, NaN, sağ, NaN]); başlık damgası varsa o, yoksa /clock
    jrows = [(t, stamp(m.header), [float(v) for v in m.axes]) for t, m in bag.iter("/ap/joy")]
    if jrows:
        hdr_ok = all(r[1] > 0 for r in jrows[:10])
        t_joy = np.array([r[1] for r in jrows]) if hdr_ok else bag.sim_time([r[0] for r in jrows])
        def lr(ax_):
            left = ax_[0] if len(ax_) > 0 else np.nan
            right = ax_[2] if len(ax_) > 2 and np.isfinite(ax_[2]) else (ax_[1] if len(ax_) > 1 else np.nan)
            return left, right
        joy = np.array([lr(r[2]) for r in jrows], float)
        # /ap/joy ham RC ekseni; thrust_allocator ters bağlı motoru işaretle düzeltir. Fiziksel itki = ham × (−1)^invert
        joy[:, 0] *= -1.0 if a.invert_left else 1.0
        joy[:, 1] *= -1.0 if a.invert_right else 1.0
    else:
        t_joy = joy = None
    t_f, surge = read_scalar_series(bag, "/gnc/surge_force", lambda m: m.data)
    t_m, yawm = read_scalar_series(bag, "/gnc/yaw_moment", lambda m: m.data)

    # kapılar
    gates = gates_from_course(course)
    gx = gate_crossings(T - t_start, X, Y, gates)

    # en yakın geçiş mesafesi (tüm dubalar)
    buoy_xy = np.array([(b["x"], b["y"]) for b in course["buoys"]])
    d_all = np.hypot(X[:, None] - buoy_xy[None, :, 0], Y[:, None] - buoy_xy[None, :, 1])
    min_center = d_all.min(axis=0)

    # haritalama
    buoys_hist = []          # (t, n_confirmed, n_cam)
    first_conf = {}
    final_buoys = None
    for _, m in bag.iter("/buoy_mapper_node/buoys"):
        tt = stamp(m.header)
        n_cam = sum(1 for b in m.buoys if b.class_confidence > 0.5)
        buoys_hist.append((tt, len(m.buoys), n_cam))
        for b in m.buoys:
            first_conf.setdefault(str(b.id), tt)
        final_buoys = m
    mapped = []
    if final_buoys is not None:
        for b in final_buoys.buoys:
            mapped.append(dict(id=str(b.id), x=b.position.x, y=b.position.y, sd=b.position_stddev_m,
                               cam=b.class_confidence > 0.5, cls=b.class_name, obs=int(b.observations),
                               t_first_seen=b.first_seen.sec + b.first_seen.nanosec * 1e-9,
                               t_confirmed=first_conf.get(str(b.id))))
    pairs = match_buoys([(m_["x"], m_["y"]) for m_ in mapped], buoy_xy.tolist())
    for i, j, d in pairs:
        mapped[i]["truth_idx"] = j
        mapped[i]["err_m"] = d
        mapped[i]["dx"] = mapped[i]["x"] - buoy_xy[j, 0]
        mapped[i]["dy"] = mapped[i]["y"] - buoy_xy[j, 1]
    # menzil içine girip haritalanamayanları ayır
    seen_truth = {j for _, j, _ in pairs}
    in_range = set(np.where(min_center <= a.range_m)[0].tolist())

    # tespit menzilleri
    lidar_r = []
    for _, m in bag.iter("/buoys/tracked_poses"):
        tt = stamp(m.header)
        fr = m.header.frame_id
        bx, by = (np.interp(tt, ref_traj["t"], ref_traj["x"]), np.interp(tt, ref_traj["t"], ref_traj["y"])) \
            if fr in ("odom", "map") else (0.0, 0.0)
        lidar_r += [math.hypot(p.position.x - bx, p.position.y - by) for p in m.poses]
    cam_r = []
    for _, m in bag.iter("/depth_fusion_node/tracked_objects"):
        cam_r += [float(o.distance_range_m) for o in m.objects if getattr(o, "depth_valid", True)]

    # ─────────── metrikler ───────────
    win = np.isfinite(xte)
    moving = SOG > 0.2
    metrics = dict(
        run=run.name, course=str(a.course), waypoints_source=wp_src, final_state=final_state,
        mission_time_s=float(t_end - t_start), path_length_m=path_length(X, Y),
        mean_speed_mps=float(np.nanmean(SOG)),
        straight_line_length_m=path_length(np.array(poly)[:, 0], np.array(poly)[:, 1]),
        xte_m=stats(xte[win]),
        speed_tracking_err_mps=stats((U_gt if gt is not None else U_est)[moving] - u_ref[moving]),
        ilos_heading_err_deg=stats(np.degrees(e_ilos[moving])),
        localization_pos_err_m=stats(pos_err) if pos_err is not None else None,
        localization_hdg_err_deg=stats(hdg_err) if hdg_err is not None else None,
        gates_total=len(gx), gates_passed=int(sum(g["passed"] for g in gx)),
        gate_offset_port_m=stats([g["offset_port_m"] for g in gx if "offset_port_m" in g]),
        min_center_dist_to_any_buoy_m=float(min_center.min()),
        mapping=dict(true=len(buoy_xy), in_range=len(in_range), range_m=a.range_m, confirmed=len(mapped),
                     matched=len(pairs), matched_in_range=len(seen_truth & in_range),
                     false_positive=len(mapped) - len(pairs), missed_in_range=len(in_range - seen_truth),
                     missed_in_range_idx=sorted(in_range - seen_truth),
                     camera_labelled=int(sum(m_["cam"] for m_ in mapped)),
                     pos_err_m=stats([m_["err_m"] for m_ in mapped if "err_m" in m_])),
        detection_range_m=dict(lidar=stats(lidar_r), camera=stats(cam_r)),
        thrust=dict(left=stats(joy[:, 0]) if t_joy is not None else None,
                    right=stats(joy[:, 1]) if t_joy is not None else None),
    )
    (out / "metrics.json").write_text(json.dumps(metrics, indent=1, ensure_ascii=False))
    write_tables(out, metrics, gx, mapped, course, buoy_xy, min_center)
    with open(out / "timeseries.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["t_s", "x_m", "y_m", "u_ref_mps", "u_gt_mps", "u_est_mps", "sog_mps", "ilos_hdg_err_rad",
                    "xte_m", "segment", "loc_pos_err_m", "loc_hdg_err_deg", "yaw_rad"])
        YAW = np.angle(np.exp(1j * rs_yaw(ref_traj)))
        for i in range(len(T)):
            w.writerow([f"{T[i] - t_start:.3f}", f"{X[i]:.3f}", f"{Y[i]:.3f}", f"{u_ref[i]:.3f}",
                        f"{U_gt[i]:.3f}", f"{U_est[i]:.3f}", f"{SOG[i]:.3f}", f"{e_ilos[i]:.4f}",
                        f"{xte[i]:.3f}", seg[i], "" if pos_err is None else f"{pos_err[i]:.3f}",
                        "" if hdg_err is None else f"{hdg_err[i]:.2f}", f"{YAW[i]:.4f}"])

    # ─────────── şekiller ───────────
    tr = T - t_start
    gate_t = [g["t"] for g in gx if "t" in g]

    # F1 harita
    fig, ax = plt.subplots(figsize=(COL2, COL2 * 0.42))
    for typ, (c, lab) in BUOY_STYLE.items():
        pts = [(b["x"], b["y"]) for b in course["buoys"] if b.get("type") == typ]
        if pts:
            p = np.array(pts)
            ax.scatter(p[:, 0], p[:, 1], s=28, c=c, edgecolors="k", linewidths=0.4, zorder=3,
                       label=L[typ])
    others = [(b["x"], b["y"]) for b in course["buoys"] if b.get("type") not in BUOY_STYLE]
    if others:
        p = np.array(others)
        ax.scatter(p[:, 0], p[:, 1], s=28, c="#bcbd22", edgecolors="k", linewidths=0.4, zorder=3,
                   label=L["other"])
    for g in gates:
        ax.plot([g["a"][0], g["b"][0]], [g["a"][1], g["b"][1]], ":", c="#ff8c00", lw=0.6, zorder=1)
    for m_ in mapped:
        ax.add_patch(Circle((m_["x"], m_["y"]), 2 * m_["sd"], fill=False, ec="#2ca02c", lw=0.5, zorder=4))
    if mapped:
        mm = np.array([(m_["x"], m_["y"]) for m_ in mapped])
        ax.scatter(mm[:, 0], mm[:, 1], marker="x", s=18, c="#2ca02c", lw=0.9, zorder=5, label=L["mapped"])
    P = np.array(poly)
    ax.plot(P[:, 0], P[:, 1], "--", c=C_REF, lw=0.8, zorder=2, label=L["ref_path"])
    ax.scatter(P[1:, 0], P[1:, 1], marker="D", s=10, c=C_REF, zorder=2)
    for k, (wx, wy) in enumerate(wps):
        ax.annotate(f"WP{k + 1}", (wx, wy), xytext=(2, 3), textcoords="offset points", fontsize=6, color=C_REF)
    if est is not None and gt is not None:
        ax.plot(rs(est, "x"), rs(est, "y"), c=C_EST, lw=0.7, alpha=0.8, zorder=6, label=L["est_traj"])
    ax.plot(X, Y, c=C_GT, lw=1.2, zorder=7, label=L["gt_traj"] if gt is not None else L["est_traj"])
    ax.plot(X[0], Y[0], "o", c=C_GT, ms=4, zorder=8)
    ax.set_aspect("equal")
    ax.set_xlabel(L["x"])
    ax.set_ylabel(L["y"])
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.01), ncol=4, frameon=False)
    save(fig, out, "fig1_trajectory")

    # F2 takip
    n_rows = 4 if t_joy is not None else 3
    fig, axs = plt.subplots(n_rows, 1, figsize=(COL1, 1.25 * n_rows + 0.3), sharex=True)
    axs[0].plot(tr, u_ref, c=C_REF, ls="--", label=L["u_ref"])
    if gt is not None:
        axs[0].plot(tr, U_gt, c=C_GT, label=L["u_gt"])
    if est is not None:
        axs[0].plot(tr, U_est, c=C_EST, lw=0.7, alpha=0.8, label=L["u_est"])
    axs[0].set_ylabel(L["speed"])
    axs[0].legend(ncol=3, loc="lower right", frameon=False)
    axs[1].plot(tr, np.degrees(e_ilos), c=C_GT)
    axs[1].set_ylabel(L["hdg_err"])
    axs[2].plot(tr, xte, c=C_GT)
    axs[2].axhline(0, c="k", lw=0.5)
    axs[2].set_ylabel(L["xte"])
    if t_joy is not None:
        tj = t_joy - t_start
        axs[3].plot(tj, joy[:, 0], c=C_L, lw=0.7, label=L["left"])
        axs[3].plot(tj, joy[:, 1], c=C_R, lw=0.7, label=L["right"])
        axs[3].set_ylabel(L["thrust_cmd"])
        axs[3].set_ylim(-1.05, 1.05)
        axs[3].legend(ncol=2, loc="lower right", frameon=False)
    for ax_ in axs:
        for tg in gate_t:
            ax_.axvline(tg, c="#ff8c00", lw=0.5, ls=":")
    axs[-1].set_xlabel(L["t"])
    axs[-1].set_xlim(0, tr[-1])
    fig.align_ylabels(axs)
    save(fig, out, "fig2_tracking")

    # F3 lokalizasyon
    if pos_err is not None:
        fig, axs = plt.subplots(2, 1, figsize=(COL1, 2.4), sharex=True)
        axs[0].plot(tr, pos_err, c=C_GT)
        axs[0].set_ylabel(L["pos_err"])
        axs[1].plot(tr, hdg_err, c=C_GT)
        axs[1].set_ylabel(L["hdg_est_err"])
        axs[1].set_xlabel(L["t"])
        axs[1].set_xlim(0, tr[-1])
        fig.align_ylabels(axs)
        save(fig, out, "fig3_localization")

    # F4 haritalama
    fig, axs = plt.subplots(1, 2, figsize=(COL2, 2.2), gridspec_kw=dict(width_ratios=[1.3, 1]))
    matched = [m_ for m_ in mapped if "err_m" in m_]
    if matched:
        order = sorted(matched, key=lambda m_: buoy_xy[m_["truth_idx"], 0])
        idx = np.arange(len(order))
        cols = ["#1f77b4" if m_["cam"] else "#7f7f7f" for m_ in order]
        axs[0].bar(idx, [m_["err_m"] for m_ in order], color=cols, width=0.7)
        # mapper'ın kendi bildirdiği 2σ: gerçek hata bunun altındaysa belirsizlik tahmini tutarlı
        axs[0].scatter(idx, [2 * m_["sd"] for m_ in order], marker="_", s=60, c="k", lw=1.0, zorder=3)
        axs[0].set_xticks(idx)
        axs[0].set_xticklabels([str(m_["truth_idx"]) for m_ in order], fontsize=6)
        axs[0].set_xlabel(L["buoy_idx"])
        axs[0].set_ylabel(L["map_err"])
        axs[0].legend(handles=[Patch(color="#1f77b4", label=L["cam_lidar"]),
                               Patch(color="#7f7f7f", label=L["lidar_only"]),
                               Line2D([], [], marker="_", ls="none", c="k", ms=8, mew=1.0, label=L["two_sigma"])],
                      frameon=False, loc="upper left", ncol=2)
        axs[0].set_ylim(0, max(max(m_["err_m"] for m_ in order), max(2 * m_["sd"] for m_ in order)) * 1.5)
    if buoys_hist:
        h = np.array(buoys_hist)
        axs[1].step(h[:, 0] - t_start, h[:, 1], where="post", c=C_GT, lw=2.4, alpha=0.6, label=L["confirmed"])
        axs[1].step(h[:, 0] - t_start, h[:, 2], where="post", c=C_EST, lw=1.0, label=L["cam_labelled"])
        axs[1].axhline(len(in_range), c="k", lw=0.6, ls="--", label=L["true_n"])
        for tg in gate_t:
            axs[1].axvline(tg, c="#ff8c00", lw=0.5, ls=":")
        axs[1].set_xlim(0, tr[-1])
        axs[1].set_xlabel(L["t"])
        axs[1].set_ylabel(L["n_buoys"])
        axs[1].legend(frameon=False, loc="lower right")
    save(fig, out, "fig4_mapping")

    # F5 tespit menzili
    if lidar_r or cam_r:
        fig, ax = plt.subplots(figsize=(COL1, 1.9))
        hi = max(max(lidar_r or [0]), max(cam_r or [0]))
        bins = np.arange(0, math.ceil(hi) + 1, 1.0)
        if lidar_r:
            ax.hist(lidar_r, bins=bins, alpha=0.6, color=C_GT, label=f"LiDAR (n={len(lidar_r)})", density=True)
        if cam_r:
            ax.hist(cam_r, bins=bins, alpha=0.6, color=C_EST, label=f"{L['camera']} (n={len(cam_r)})",
                    density=True)
        ax.set_xlabel(L["range"])
        ax.set_ylabel(L["density"])
        ax.legend(frameon=False)
        save(fig, out, "fig5_detection_range")

    # F7 local costmap anlık görüntüleri: ilk kapı, en çok kayılan kapı, son kapı
    cms = []
    for _, cm_ in bag.iter("/local_costmap/costmap"):
        inf = cm_.info
        cms.append((stamp(cm_.header), inf.resolution, inf.origin.position.x, inf.origin.position.y,
                    np.asarray(cm_.data, np.int16).reshape(inf.height, inf.width)))
    segs = [(stamp(sm.header), [(q.pose.position.x, q.pose.position.y) for q in sm.poses])
            for _, sm in bag.iter("/local_costmap/local_costmap/active_segment")]
    hit = [g for g in gx if "t" in g]
    if cms and hit:
        pick = []
        for g in (hit[0], max(hit, key=lambda g_: abs(g_["offset_port_m"])), hit[-1]):
            if g not in pick:
                pick.append(g)
        pick.sort(key=lambda g_: g_["t"])
        t_cm = np.array([c[0] for c in cms])
        yaw_u = np.unwrap(ref_traj["yaw"])
        fig, axs = plt.subplots(1, len(pick), figsize=(COL2, COL2 / 3 * 1.05), squeeze=False)
        for ax, g in zip(axs[0], pick):
            tg = t_start + g["t"]
            k = int(np.argmin(np.abs(t_cm - tg)))
            tc, res, ox, oy, grid = cms[k]
            h_, w_ = grid.shape
            ax.imshow(np.ma.masked_less(grid, 0), origin="lower", cmap="Greys", vmin=0, vmax=100,
                      extent=[ox, ox + w_ * res, oy, oy + h_ * res], interpolation="nearest", zorder=0)
            sel = (T >= tg - 25) & (T <= tg + 25)
            ax.plot(X[sel], Y[sel], c=C_GT, lw=1.2, zorder=4)
            bx_, by_ = np.interp(tc, ref_traj["t"], ref_traj["x"]), np.interp(tc, ref_traj["t"], ref_traj["y"])
            yw = np.interp(tc, ref_traj["t"], yaw_u)
            ax.annotate("", xy=(bx_ + 1.6 * math.cos(yw), by_ + 1.6 * math.sin(yw)), xytext=(bx_, by_),
                        arrowprops=dict(arrowstyle="-|>", color=C_GT, lw=1.2), zorder=5)
            ax.plot(bx_, by_, "o", c=C_GT, ms=3, zorder=5)
            if segs:
                ks = int(np.argmin([abs(s_[0] - tc) for s_ in segs]))
                sp_ = np.array(segs[ks][1])
                if len(sp_) >= 2:
                    ax.plot(sp_[:, 0], sp_[:, 1], c="#e8c000", lw=1.0, ls="--", zorder=3)
            for typ, (c, _) in BUOY_STYLE.items():
                pts = np.array([(b["x"], b["y"]) for b in course["buoys"] if b.get("type") == typ] or
                               np.empty((0, 2)))
                if len(pts):
                    ax.scatter(pts[:, 0], pts[:, 1], s=16, c=c, edgecolors="k", linewidths=0.4, zorder=6)
            ax.set_xlim(bx_ - 12, bx_ + 12)
            ax.set_ylim(by_ - 9, by_ + 9)
            ax.set_aspect("equal")
            ax.set_title(f"{L['gate']} {g['gate']}: t = {g['t']:.0f} s, {L['offset']} {g['offset_port_m']:+.1f} m")
            ax.set_xlabel(L["x"])
        axs[0][0].set_ylabel(L["y"])
        axs[0][-1].legend(handles=[Line2D([], [], c=C_GT, lw=1.2, label=L["gt_traj"]),
                                   Line2D([], [], c="#e8c000", ls="--", label=L["active_seg"]),
                                   Patch(color="#222222", label=L["lethal"])],
                          frameon=True, framealpha=0.85, loc="lower right", fontsize=6)
        save(fig, out, "fig7_costmap")
    elif not cms:
        print("  not: /local_costmap/costmap kayıtta yok (record_run.sh'in eski sürümü); fig7 atlandı")

    # F6 XTE dağılımı
    fig, ax = plt.subplots(figsize=(COL1, 1.9))
    v = xte[win]
    ax.hist(v, bins=40, color=C_GT, alpha=0.8, density=True)
    ax.axvline(0, c="k", lw=0.5)
    ax.axvline(np.mean(v), c=C_EST, lw=0.8, ls="--", label=f"{L['mean']} {np.mean(v):+.2f} m")
    ax.set_xlabel(L["xte"])
    ax.set_ylabel(L["density"])
    ax.legend(frameon=False)
    save(fig, out, "fig6_xte_distribution")

    print_summary(metrics, out)


def save(fig, out, name):
    fig.savefig(out / f"{name}.pdf")
    fig.savefig(out / f"{name}.png", dpi=300)
    plt.close(fig)


def fmt(s, k="rms", nd=2):
    return "—" if not s or s.get("n", 0) == 0 else f"{s[k]:.{nd}f}"


def write_tables(out, m, gx, mapped, course, buoy_xy, min_center):
    rows = [
        ("Görev süresi [s]", f"{m['mission_time_s']:.1f}"),
        ("Son durum", m["final_state"]),
        ("Yol uzunluğu / referans [m]", f"{m['path_length_m']:.1f} / {m['straight_line_length_m']:.1f}"),
        ("Ortalama hız [m/s]", f"{m['mean_speed_mps']:.2f}"),
        ("XTE RMS / ort. / maks |·| [m]",
         f"{fmt(m['xte_m'])} / {fmt(m['xte_m'], 'mean')} / {fmt(m['xte_m'], 'max_abs')}"),
        ("Hız takip hatası RMS [m/s]", fmt(m["speed_tracking_err_mps"])),
        ("ILOS yön hatası RMS [°]", fmt(m["ilos_heading_err_deg"], nd=1)),
        ("Lokalizasyon konum hatası RMS / maks [m]",
         f"{fmt(m['localization_pos_err_m'])} / {fmt(m['localization_pos_err_m'], 'max_abs')}"),
        ("Lokalizasyon yön hatası RMS [°]", fmt(m["localization_hdg_err_deg"], nd=1)),
        ("Geçilen kapı", f"{m['gates_passed']}/{m['gates_total']}"),
        ("Kapı merkez kayması ort. (+iskele) [m]", fmt(m["gate_offset_port_m"], "mean")),
        ("En yakın duba (merkezden) [m]", f"{m['min_center_dist_to_any_buoy_m']:.2f}"),
        ("Haritalanan / menzile giren duba",
         f"{m['mapping']['matched_in_range']}/{m['mapping']['in_range']} (≤{m['mapping']['range_m']:.0f} m; toplam "
         f"{m['mapping']['true']}, yanlış pozitif {m['mapping']['false_positive']}, kaçan "
         f"{m['mapping']['missed_in_range_idx']})"),
        ("Kamera etiketli", f"{m['mapping']['camera_labelled']}/{m['mapping']['confirmed']}"),
        ("Harita konum hatası RMS / maks [m]",
         f"{fmt(m['mapping']['pos_err_m'])} / {fmt(m['mapping']['pos_err_m'], 'max_abs')}"),
        ("Tespit menzili ort. LiDAR / kamera [m]",
         f"{fmt(m['detection_range_m']['lidar'], 'mean', 1)} / {fmt(m['detection_range_m']['camera'], 'mean', 1)}"),
    ]
    with open(out / "metrics.md", "w") as f:
        f.write(f"# {m['run']}\n\n| Metrik | Değer |\n|---|---|\n")
        for k, v in rows:
            f.write(f"| {k} | {v} |\n")
        f.write("\n## Kapılar\n\n| Kapı | Parkur | Genişlik [m] | Geçti | t [s] | Kayma (+iskele) [m] | "
                "Duba yüzeyine pay [m] |\n|---|---|---|---|---|---|---|\n")
        for g in gx:
            f.write(f"| {g['gate']} | {g['parkur']} | {g['width_m']:.1f} | {'evet' if g['passed'] else 'HAYIR'} | "
                    + (f"{g['t']:.1f} | {g['offset_port_m']:+.2f} | {g['clearance_to_buoy_surface_m']:.2f} |\n"
                       if "t" in g else "— | — | — |\n"))
    with open(out / "gates.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["gate", "parkur", "width_m", "passed", "t", "offset_port_m",
                                          "offset_norm", "clearance_to_buoy_surface_m"])
        w.writeheader()
        for g in gx:
            w.writerow(g)
    by_truth = {m_["truth_idx"]: m_ for m_ in mapped if "truth_idx" in m_}
    with open(out / "buoys.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["truth_idx", "type", "parkur", "x_true", "y_true", "min_pass_dist_m", "mapped", "x_map",
                    "y_map", "err_m", "sd_m", "camera", "observations", "t_first_seen", "t_confirmed"])
        for j, b in enumerate(course["buoys"]):
            mm = by_truth.get(j)
            w.writerow([j, b.get("type"), b.get("parkur"), b["x"], b["y"], f"{min_center[j]:.2f}",
                        int(mm is not None)] + ([f"{mm['x']:.3f}", f"{mm['y']:.3f}", f"{mm['err_m']:.3f}",
                                                 f"{mm['sd']:.3f}", int(mm["cam"]), mm["obs"],
                                                 f"{mm['t_first_seen']:.2f}",
                                                 "" if mm["t_confirmed"] is None else f"{mm['t_confirmed']:.2f}"]
                                                if mm else [""] * 8))


def print_summary(m, out):
    print(f"\n  görev {m['mission_time_s']:.1f} s, yol {m['path_length_m']:.1f} m, kapı "
          f"{m['gates_passed']}/{m['gates_total']}, XTE RMS {fmt(m['xte_m'])} m, hız RMS "
          f"{fmt(m['speed_tracking_err_mps'])} m/s")
    mp = m["mapping"]
    print(f"  harita {mp['matched_in_range']}/{mp['in_range']} menzildeki duba (toplam {mp['true']}; yanlış poz. "
          f"{mp['false_positive']}, kamera {mp['camera_labelled']}),"
          f" hata RMS {fmt(mp['pos_err_m'])} m")
    print(f"[analiz] çıktı: {out}")


LABELS = {
    "en": dict(edge="Gate buoy", obstacle="Obstacle", target="Target", other="Other buoy",
               mapped="Mapped (±2σ)", ref_path="Reference path", est_traj="Estimated (/odom)",
               gt_traj="Ground truth", x="East $x$ [m]", y="North $y$ [m]", u_ref="$u_d$",
               u_gt="$u$ (true)", u_est="$u$ (est.)", speed="Surge [m/s]", hdg_err="ILOS hdg. err. [°]",
               xte="Cross-track err. [m]", left="Left", right="Right", thrust_cmd="Thrust [–]",
               t="Time [s]", pos_err="Pos. error [m]", hdg_est_err="Heading error [°]", buoy_idx="Buoy index",
               map_err="Map error [m]", cam_lidar="LiDAR + camera", lidar_only="LiDAR only",
               confirmed="Confirmed", cam_labelled="Camera-labelled", true_n="In sensor range",
               n_buoys="Buoys", camera="Camera", range="Detection range [m]", density="Density",
               mean="mean", two_sigma="Reported 2σ", gate="Gate", offset="offset",
               active_seg="Active segment", lethal="Lethal (lane wall)"),
    "tr": dict(edge="Kapı dubası", obstacle="Engel", target="Hedef", other="Diğer duba",
               mapped="Haritalanan (±2σ)", ref_path="Referans rota", est_traj="Tahmin (/odom)",
               gt_traj="Gerçek", x="Doğu $x$ [m]", y="Kuzey $y$ [m]", u_ref="$u_d$", u_gt="$u$ (gerçek)",
               u_est="$u$ (tahmin)", speed="İleri hız [m/s]", hdg_err="ILOS yön hatası [°]",
               xte="Çapraz yol hatası [m]", left="Sol", right="Sağ", thrust_cmd="Motor komutu [–]",
               t="Zaman [s]", pos_err="Konum hatası [m]", hdg_est_err="Yön hatası [°]", buoy_idx="Duba no",
               map_err="Harita hatası [m]", cam_lidar="LiDAR + kamera", lidar_only="Yalnız LiDAR",
               confirmed="Onaylı", cam_labelled="Kamera etiketli", true_n="Menzile giren",
               n_buoys="Duba sayısı", camera="Kamera", range="Tespit mesafesi [m]", density="Yoğunluk",
               mean="ort.", two_sigma="Bildirilen 2σ", gate="Kapı", offset="kayma",
               active_seg="Aktif rota bölümü", lethal="Geçilmez (lane duvarı)"),
}

if __name__ == "__main__":
    main()
