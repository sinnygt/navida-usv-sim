"""
course.py — 2026 İnsansız Deniz Aracı yarışma parkur üreteci (şartname V1.2, Şekil 3).

Şartnameden alınanlar:
  * Kenar dubaları : armut tip, Ø30 cm, 50 cm (bayrak hariç), turuncu RAL 2003
  * Engel dubaları : armut tip, Ø30 cm, 50 cm (bayrak hariç), sarı RAL 1026
  * Hedef dubaları : Ø640 mm, 950 mm; RAL 9005 (siyah), RAL 3026 (kırmızı), RAL 6037 (yeşil)
  * Karşılıklı 2 kenar dubası arası: 8–12 m; yan yana dubalar arası: değişken
  * Parkur-1: nokta takibi (GN1–GN4, zikzak)
  * Parkur-2: engelli ortamda nokta takibi (GN4 -> GN5, sarı engeller)
  * Parkur-3: kamikaze — 3 renkli hedef dubası
  * Parkur dışında beyaz sosis tip güvenlik dubaları
Şartnameye göre mesafeler, duba sayıları ve parkur uzunluğu yarışma alanına göre değişir;
bu yüzden üreteç tohum (seed) ile her seferinde farklı ama kurallara uygun bir parkur kurar.

Koordinatlar: yerel ENU (x doğu = parkur boyunca, y kuzey = denize doğru), metre.
Başlangıç Bölgesi (BB) orijinde, kıyı y < 0 tarafında.

Komut satırından:
    python course.py --seed 3 --out parkur.json      # parkuru üret ve kaydet
    python course.py --seed 3 --plot parkur.png      # üstten görünüm çiz
"""
import json
import math

import numpy as np

# RAL -> sRGB (yaklaşık)
COLORS = {
    "orange": (0.965, 0.471, 0.157),   # RAL 2003 Pastel turuncu
    "yellow": (1.000, 0.886, 0.000),   # RAL 1026 Parlak sarı (lüminesan)
    "black":  (0.040, 0.040, 0.040),   # RAL 9005 Simsiyah
    "red":    (1.000, 0.165, 0.106),   # RAL 3026 Parlak kırmızı
    "green":  (0.000, 0.561, 0.224),   # RAL 6037 Saf yeşil
    "white":  (0.950, 0.950, 0.950),
}
SPEC = {
    "edge":     dict(kind="pear", diameter=0.52, height=1.05, color="orange", flag=True),   # sahadaki gerçek duba
    "obstacle": dict(kind="pear", diameter=0.52, height=1.05, color="yellow", flag=True),
    "target":   dict(kind="target", diameter=0.64, height=0.95),
}
# Varsayılan coğrafi orijin: bag kayıtlarındaki test alanı (/gnss_pose ilk örneği)
DEFAULT_ORIGIN = (41.2049738, 29.1314930)


def enu_to_latlon(x, y, origin=DEFAULT_ORIGIN):
    lat0, lon0 = origin
    lat = lat0 + y / 111320.0
    lon = lon0 + x / (111320.0 * math.cos(math.radians(lat0)))
    return lat, lon


def _gate_pairs_along(p0, p1, rng, gate_w, pairs=1):
    """p0->p1 doğrusu boyunca eşit aralıklı karşılıklı kenar dubası çiftleri (kapılar)."""
    p0, p1 = np.asarray(p0, float), np.asarray(p1, float)
    d = p1 - p0
    L = np.linalg.norm(d)
    t = d / L
    nrm = np.array([-t[1], t[0]])
    out = []
    for i in range(pairs):
        s = (i + 1) / (pairs + 1) * L
        w = rng.uniform(*gate_w)
        c = p0 + t * s
        jitter = rng.normal(0, 0.25, 2)          # deniz şartlarıyla hafif kayma
        out.append(c + nrm * w / 2 + jitter)
        out.append(c - nrm * w / 2 + rng.normal(0, 0.25, 2))
    return out


def _parkur23(rng, p2_start, y_range, gate_width=(8.0, 12.0), p2_length=(40.0, 50.0), edge_spacing=(10.0, 12.0),
              n_obstacles=(3, 5), target_spacing=6.0, gn_name="GN5"):
    """Parkur-2 (engelli koridor, p2_start -> bitiş noktası) ve Parkur-3 (3 renkli hedef). (dubalar, bitiş GN) döndürür."""
    buoys = []
    p2_start = np.asarray(p2_start, float)
    L2 = rng.uniform(*p2_length)
    y_end = rng.uniform(*y_range)
    gn5 = p2_start + np.array([L2, y_end - p2_start[1]])
    gn_end = dict(name=gn_name, parkur=2, x=float(gn5[0]), y=float(gn5[1]))
    t2 = (gn5 - p2_start) / np.linalg.norm(gn5 - p2_start)
    n2 = np.array([-t2[1], t2[0]])
    phase = rng.uniform(0, 2 * math.pi)
    center = lambda s: p2_start + t2 * s + n2 * 1.5 * math.sin(s / 15.0 + phase)   # hafif dalgalı koridor
    s = 0.0
    edges2 = []
    while s <= L2 + 0.1:
        c = center(s)
        w = rng.uniform(*gate_width) + 2.0                                            # koridor biraz daha geniş
        for sg in (+1, -1):
            q = c + sg * n2 * w / 2 + rng.normal(0, 0.2, 2)
            edges2.append(q)
            buoys.append(dict(type="edge", parkur=2, x=float(q[0]), y=float(q[1])))
        s += rng.uniform(*edge_spacing)
    edges2 = np.array(edges2)
    k = int(rng.integers(n_obstacles[0], n_obstacles[1] + 1))
    placed = []
    for i in range(k):
        for _ in range(50):   # kenarlara ve diğer engellere en az 2.5 m
            s = (i + 0.5 + rng.uniform(-0.25, 0.25)) / k * L2
            side = 1 if i % 2 == 0 else -1
            q = center(s) + n2 * side * rng.uniform(0.0, 3.0)
            others = np.vstack([edges2] + ([np.array(placed)] if placed else []))
            if np.min(np.linalg.norm(others - q, axis=1)) >= 2.5:
                break
        placed.append(q)
        buoys.append(dict(type="obstacle", parkur=2, x=float(q[0]), y=float(q[1])))

    # Parkur-3: hedefler
    base = gn5 + np.array([12.0, 0.0])
    colors = ["red", "green", "black"]
    rng.shuffle(colors)
    for i, c in enumerate(colors):
        q = base + np.array([rng.normal(0, 0.8), (i - 1) * target_spacing])
        buoys.append(dict(type="target", parkur=3, color=c, x=float(q[0]), y=float(q[1])))
    return buoys, gn_end


def generate(seed=0, gate_width=(8.0, 12.0), p1_leg=(14.0, 20.0), p2_length=(40.0, 50.0),
             edge_spacing=(10.0, 12.0), n_obstacles=(3, 5), target_spacing=6.0, gates_per_leg=1,
             perimeter_spacing=3.0, origin=DEFAULT_ORIGIN):
    """Temsili (sadeleştirilmiş) parkur: şartnamedeki yapı korunur, duba sayısı azaltılmıştır.
    Daha yoğun parkur için: gates_per_leg=2, p2_length=(70, 90), edge_spacing=(6, 9), n_obstacles=(7, 10)."""
    rng = np.random.default_rng(seed)
    buoys, gn = [], []

    # ---------------- Parkur-1: zikzak nokta takibi ----------------
    x = 15.0
    y_lo, y_hi = 12.0, 12.0 + rng.uniform(*p1_leg) * 0.8
    pts = []
    for i in range(4):
        y = y_lo if i % 2 == 0 else y_hi
        pts.append(np.array([x, y + rng.normal(0, 1.0)]))
        x += rng.uniform(*p1_leg) * 0.65
    for i, p in enumerate(pts):
        gn.append(dict(name=f"GN{i + 1}", parkur=1, x=float(p[0]), y=float(p[1])))
    for a, b in zip(pts[:-1], pts[1:]):
        for q in _gate_pairs_along(a, b, rng, gate_width, gates_per_leg):
            buoys.append(dict(type="edge", parkur=1, x=float(q[0]), y=float(q[1])))
    # GN1 öncesi giriş kapısı
    t0 = (pts[1] - pts[0]) / np.linalg.norm(pts[1] - pts[0])
    nrm = np.array([-t0[1], t0[0]])
    w = rng.uniform(*gate_width)
    for s in (+1, -1):
        q = pts[0] - t0 * 2.0 + s * nrm * w / 2
        buoys.append(dict(type="edge", parkur=1, x=float(q[0]), y=float(q[1])))

    # ---------------- Parkur-2 ve Parkur-3 ----------------
    b23, gn_end = _parkur23(rng, pts[-1] + np.array([6.0, 0.0]), (12.0, y_hi), gate_width, p2_length,
                            edge_spacing, n_obstacles, target_spacing)
    buoys += b23
    gn.append(gn_end)

    # ---------------- çevre: beyaz sosis dubalar ----------------
    xs = [b["x"] for b in buoys] + [0.0]
    ys = [b["y"] for b in buoys]
    x0, x1 = min(xs) - 6, max(xs) + 8
    y0, y1 = 3.0, max(ys) + 8
    perimeter = []
    for (ax, ay), (bx, by) in [((x0, y0), (x0, y1)), ((x0, y1), (x1, y1)), ((x1, y1), (x1, y0))]:
        L = math.hypot(bx - ax, by - ay)
        m = max(1, int(L / perimeter_spacing))
        for i in range(m):
            f = (i + 0.5) / m
            perimeter.append(dict(x=ax + f * (bx - ax), y=ay + f * (by - ay),
                                  yaw=math.degrees(math.atan2(by - ay, bx - ax))))

    # karşılıklı kenar dubaları çiftler halinde üretildi: her çift bir kapı
    k = 0
    for b in buoys:
        if b["type"] == "edge":
            b["gate"] = k // 2
            k += 1

    for g in gn:
        g["lat"], g["lon"] = enu_to_latlon(g["x"], g["y"], origin)
    for b in buoys:
        b["lat"], b["lon"] = enu_to_latlon(b["x"], b["y"], origin)
    return dict(seed=seed, origin=dict(lat=origin[0], lon=origin[1]),
                start=dict(x=0.0, y=2.0, yaw_deg=math.degrees(math.atan2(gn[0]["y"] - 2.0, gn[0]["x"]))),
                waypoints=gn, buoys=buoys, perimeter=perimeter,
                bounds=dict(x0=x0, x1=x1, y0=y0, y1=y1), spec=SPEC, colors=COLORS)



def generate_corridor(n_gates=4, spacing=8.0, width=6.0, first_x=8.0, center_y=12.0, end_extra=6.0,
                      origin=DEFAULT_ORIGIN, seed=0, with_p23=True):
    """İlk sistem testi için sade parkur: Parkur-1 düz koridor (sağlı sollu n_gates kapı), ardından şartnamedeki
    Parkur-2 (engelli koridor) ve Parkur-3 (kamikaze hedefleri). Parkur-1 görev noktaları kapı ortalarında +
    son kapıdan end_extra m ileride; Parkur-2 bitişi bir sonraki GN.
    Varsayılan: 4 kapı, 8 m aralık, 6 m genişlik -> 30 m koridor (LiDAR detektörü ~6-7 m'den dubayı görür)."""
    rng = np.random.default_rng(seed)
    buoys, gn = [], []
    for i in range(n_gates):
        x = first_x + i * spacing
        buoys.append(dict(type="edge", parkur=1, color="orange", x=x, y=center_y + width / 2))
        buoys.append(dict(type="edge", parkur=1, color="orange", x=x, y=center_y - width / 2))
        gn.append(dict(name=f"GN{i + 1}", parkur=1, x=x, y=center_y))
    gn.append(dict(name=f"GN{n_gates + 1}", parkur=1, x=first_x + (n_gates - 1) * spacing + end_extra, y=center_y))
    if with_p23:
        # kısa Parkur-2: ~25-30 m, kapılar 8-9 m (+2), 3 engel
        b23, gn_end = _parkur23(rng, (gn[-1]["x"] + 6.0, center_y), (center_y - 2.0, center_y + 2.0),
                                gate_width=(6.0, 7.0), p2_length=(25.0, 30.0), edge_spacing=(7.0, 9.0),
                                n_obstacles=(3, 3), target_spacing=5.0, gn_name=f"GN{n_gates + 2}")
        buoys += b23
        gn.append(gn_end)
    k = 0
    for b in buoys:                      # karşılıklı kenar dubaları çiftler halinde: her çift bir kapı
        if b["type"] == "edge":
            b["gate"] = k // 2
            k += 1
    for g in gn:
        g["lat"], g["lon"] = enu_to_latlon(g["x"], g["y"], origin)
    for b in buoys:
        b["lat"], b["lon"] = enu_to_latlon(b["x"], b["y"], origin)
    xs = [b["x"] for b in buoys] + [g["x"] for g in gn]
    ys = [b["y"] for b in buoys] + [g["y"] for g in gn]
    return dict(seed=seed, kind="corridor", origin=dict(lat=origin[0], lon=origin[1]),
                start=dict(x=0.0, y=center_y, yaw_deg=0.0),
                waypoints=gn, buoys=buoys, perimeter=[],
                bounds=dict(x0=-8.0, x1=max(xs) + 8.0, y0=min(ys) - 8.0, y1=max(ys) + 8.0),
                spec=SPEC, colors=COLORS)


def save(course, path):
    with open(path, "w") as f:
        json.dump(course, f, indent=1, ensure_ascii=False)


def save_waypoints_csv(course, path):
    """Görev noktaları, şartnamedeki gibi dd.ddddddd formatında."""
    with open(path, "w") as f:
        f.write("ad,parkur,enlem,boylam\n")
        for g in course["waypoints"]:
            f.write(f"{g['name']},{g['parkur']},{g['lat']:.7f},{g['lon']:.7f}\n")


def save_mission_yaml(course, path, parkur=1, datum=None):
    """Jetson'daki usv_mission/run_mission biçiminde görev dosyası (mission: datum + waypoints [lat, lon]).
    start_usv.sh / start_usv_sim.sh datum'u bu dosyadan okuyup localization'a verir; köprünün
    datum'uyla (bridge_core.DEFAULT_DATUM) aynı enlem/boylam olmalı."""
    lat0, lon0 = datum if datum else DEFAULT_ORIGIN
    wps = [g for g in course["waypoints"] if parkur in (0, None) or g["parkur"] == parkur]
    lines = ["# Simülasyondan üretildi (usv_sim course.py). Parkur: %s" % (parkur or "hepsi"),
             "mission:",
             f"  datum: [{lat0:.7f}, {lon0:.7f}, 0.0]",
             "  waypoints:"]
    lines += [f"    - [{g['lat']:.7f}, {g['lon']:.7f}]   # {g['name']}" for g in wps]
    with open(path, "w") as f:
        f.write("\n".join(lines) + "\n")


def plot(course, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(16, 6))
    b = course["bounds"]
    ax.axhspan(b["y0"] - 8, 0, color="#d9d9d9")
    ax.axhspan(0, b["y1"] + 4, color="#dbe6f7", zorder=0)
    ax.text(b["x1"] - 2, -3, "KARA", ha="right", color="#777")
    ax.text(b["x1"] - 2, b["y1"] + 1, "DENİZ", ha="right", color="#5b7bb5")
    px = [p["x"] for p in course["perimeter"]]
    py = [p["y"] for p in course["perimeter"]]
    ax.plot(px, py, ".", color="white", ms=4, mec="#999", mew=0.4, label="sosis duba (sınır)")
    C = course["colors"]
    for t, lab, ms in (("edge", "kenar dubası", 7), ("obstacle", "engel dubası", 8)):
        q = [bb for bb in course["buoys"] if bb["type"] == t]
        ax.plot([bb["x"] for bb in q], [bb["y"] for bb in q], "o", color=C["orange" if t == "edge" else "yellow"],
                mec="#333", mew=0.5, ms=ms, label=lab)
    for bb in course["buoys"]:
        if bb["type"] == "target":
            ax.plot(bb["x"], bb["y"], "s", color=C[bb["color"]], mec="#333", ms=12)
            ax.annotate(f"hedef ({bb['color']})", (bb["x"], bb["y"]), xytext=(8, -3), textcoords="offset points", fontsize=8)
    w = course["waypoints"]
    ax.plot([g["x"] for g in w], [g["y"] for g in w], "--", color="#2a6fdb", lw=1)
    for g in w:
        ax.plot(g["x"], g["y"], "o", color="#2a6fdb", ms=9)
        ax.annotate(g["name"], (g["x"], g["y"]), xytext=(5, 6), textcoords="offset points", color="#2a6fdb", fontsize=9)
    s = course["start"]
    ax.plot(s["x"], s["y"], "h", color="black", ms=14, label="Başlangıç Bölgesi (BB)")
    ax.set_aspect("equal")
    ax.set_xlabel("x [m] (doğu)")
    ax.set_ylabel("y [m] (kuzey)")
    ax.set_title(f"İDA yarışma parkuru — tohum {course['seed']} (şartname Şekil 3'e göre temsili)")
    ax.legend(loc="upper left", fontsize=8, ncol=2)
    ax.grid(alpha=0.25)
    plt.tight_layout()
    plt.savefig(path, dpi=110)


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", default="")
    ap.add_argument("--csv", default="")
    ap.add_argument("--plot", default="")
    a = ap.parse_args()
    c = generate(a.seed)
    if a.out:
        save(c, a.out)
    if a.csv:
        save_waypoints_csv(c, a.csv)
    if a.plot:
        plot(c, a.plot)
    n = {t: sum(1 for b in c["buoys"] if b["type"] == t) for t in ("edge", "obstacle", "target")}
    print(f"Parkur (tohum {a.seed}): {n['edge']} kenar, {n['obstacle']} engel, {n['target']} hedef dubası, "
          f"{len(c['perimeter'])} sosis; GN: " + ", ".join(f"{g['name']}({g['lat']:.7f},{g['lon']:.7f})" for g in c["waypoints"]))
