#!/usr/bin/env python3
"""
run_metrics.py - bir koşunun sabit metrik satırı + hız/konum hatası şekli.

analyze_run.py (ve varsa export_run_for_paper.py) çıktılarından okur; bag'i tekrar açmaz.

  python3 analysis/run_metrics.py ~/usv_bags/<koşu> [--name AD] [--table runs.csv]
  -> <koşu>/analysis/run_metrics.json, <koşu>/analysis/fig_speed_position.png (+pdf)
     --table verilirse satır CSV'ye eklenir (aynı koşu varsa güncellenir)

Metrikler (sabit set, her koşu için aynı):
  outcome            Nav2 son durumu (SUCCEEDED / ABORTED / ...)
  gates_passed       geçilen kapı / toplam; all_gates: hepsi geçildi mi
  min_buoy_dist_m    tekne merkezinin herhangi bir duba merkezine en yakın mesafesi
  min_hull_clear_m   gövde dikdörtgeninin (0.993 x 1.006 m, yaw'a göre) duba yüzeyine en yakın mesafesi;
                     < 0 ise temas. contact: min_hull_clear_m < 0
  success            SUCCEEDED ve tüm kapılar ve temas yok
  xte_rms_m, xte_max_m    görev rotasına (başlangıç + GN'ler) çapraz hata
  hdg_err_rms_deg    ILOS yön hatası (/cmd_vel.angular.z) RMS
  pivot_pct          görev süresinin hız komutunun sıfır olduğu (yerinde dönüş) yüzdesi
  mission_s, path_m  görev süresi (sim), katedilen yol
  map_rms_m, map_max_m, false_buoys, mapped, in_range   harita (10 m içindeki gerçek dubalara göre)
  speed_err_rms_mps  u (sim gerçeği) - hız hedefi; hedef = surge_scale * /cmd_vel.linear.x (yalnız hedef > 0 iken)
  u_cruise_mps       hedef > 0 iken medyan ileri hız
  loc_pos_err_rms_m, loc_pos_err_max_m, loc_hdg_err_rms_deg   /odom - sim gerçeği (lokalizasyon)
  n_plans, plans_per_min  (export_run_for_paper çalıştıysa)

Şekiller (<koşu>/analysis/):
  fig_ref_actual     referans ve gerçek: x(t), y(t) (referans = görev rotasında aktif bölüme izdüşüm),
                     yön (ILOS'un istediği yön = gerçek yön + yön hatası), ileri hız (hedef = 1.5 x cmd_vel)
  fig_speed_position hız, hız hatası, rotaya XTE, gövde-duba açıklığı, lokalizasyon hatası
"""
import argparse
import csv
import json
import math
import sys
from pathlib import Path

import numpy as np

SURGE_SCALE = 1.5                 # heading_speed_node: u_d = linear.x * surge_scale (gnc_params.yaml)
HULL_L, HULL_W = 0.993, 1.006     # usv_physics NavidaCatParams: boy; en = 2 * (0.397 + 0.212/2)
HULL_X0 = 0.041                   # gövde geometrisi ağırlık merkezine göre önde
BUOY_R = 0.26
FIELDS = ["name", "run", "course", "alloc_mode", "nav2_profile", "nav_bt", "outcome", "success",
          "gates_passed", "gates_total", "all_gates", "contact", "min_buoy_dist_m", "min_hull_clear_m",
          "xte_rms_m", "xte_max_m", "hdg_err_rms_deg", "pivot_pct", "mission_s", "path_m",
          "map_rms_m", "map_max_m", "false_buoys", "mapped", "in_range",
          "speed_err_rms_mps", "u_cruise_mps", "loc_pos_err_rms_m", "loc_pos_err_max_m", "loc_hdg_err_rms_deg",
          "n_plans", "plans_per_min", "run_dir"]


def load_ts(path):
    with open(path) as f:
        r = csv.reader(f)
        head = next(r)
        rows = [[float(v) if v not in ("", "nan") else np.nan for v in row] for row in r]
    a = np.array(rows, float)
    return {h: a[:, i] for i, h in enumerate(head)}


def yaml_kv(path):
    d = {}
    if path.exists():
        for line in path.read_text().splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                d[k.strip()] = v.strip()
    return d


def hull_clearance(x, y, yaw, buoys):
    """Her örnek için gövde dikdörtgeninin en yakın duba yüzeyine mesafesi (negatif = iç içe)."""
    best = np.full(len(x), np.inf)
    hx, hy = HULL_L / 2, HULL_W / 2
    c, s = np.cos(yaw), np.sin(yaw)
    for bx, by in buoys:
        dx, dy = bx - x, by - y
        near = np.hypot(dx, dy) < 4.0
        if not near.any():
            continue
        lx = c[near] * dx[near] + s[near] * dy[near] - HULL_X0
        ly = -s[near] * dx[near] + c[near] * dy[near]
        ox, oy = np.maximum(np.abs(lx) - hx, 0), np.maximum(np.abs(ly) - hy, 0)
        inside = (ox == 0) & (oy == 0)
        d = np.where(inside, -np.minimum(hx - np.abs(lx), hy - np.abs(ly)), np.hypot(ox, oy)) - BUOY_R
        best[near] = np.minimum(best[near], d)
    return best


def compute(run, name="", course_path=None):
    run = Path(run).expanduser().resolve()
    an = run / "analysis"
    m = json.loads((an / "metrics.json").read_text())
    ts = load_ts(an / "timeseries.csv")
    cfg = yaml_kv(run / "run_config" / "run_config.yaml")
    course_path = Path(course_path) if course_path else Path(m.get("course", ""))
    if not course_path.exists() and (run / "course.json").exists():
        course_path = run / "course.json"
    course = json.loads(course_path.read_text())
    buoys = [(b["x"], b["y"]) for b in course["buoys"]]

    t = ts["t_s"]
    has_yaw = "yaw_rad" in ts
    clear = hull_clearance(ts["x_m"], ts["y_m"], ts["yaw_rad"], buoys) if has_yaw else np.full(len(t), np.nan)
    sp = SURGE_SCALE * ts["u_ref_mps"]
    cruise = sp > 0.01
    serr = ts["u_gt_mps"] - sp
    stats_p = run / "paper_export" / "stats.json"
    st = json.loads(stats_p.read_text()) if stats_p.exists() else {}
    mp = m["mapping"]

    def f(v, n=3):
        return None if v is None or (isinstance(v, float) and not math.isfinite(v)) else round(float(v), n)

    outcome = str(m.get("final_state", "?")).replace("NAV2_", "")
    gp, gt = int(m["gates_passed"]), int(m["gates_total"])
    contact = bool(np.nanmin(clear) < 0) if has_yaw else bool(m["min_center_dist_to_any_buoy_m"] < 0.76)
    row = dict(
        name=name, run=run.name, course=course_path.stem,
        alloc_mode=cfg.get("alloc_mode", "?"), nav2_profile=cfg.get("nav2_profile", "?"),
        nav_bt=cfg.get("nav_to_pose_bt", "stock"),
        outcome=outcome, gates_passed=gp, gates_total=gt, all_gates=gp == gt, contact=contact,
        success=(outcome == "SUCCEEDED" and gp == gt and not contact),
        min_buoy_dist_m=f(m["min_center_dist_to_any_buoy_m"], 2),
        min_hull_clear_m=f(np.nanmin(clear), 2) if has_yaw else None,
        xte_rms_m=f(m["xte_m"]["rms"], 2), xte_max_m=f(m["xte_m"]["max_abs"], 2),
        hdg_err_rms_deg=f(m["ilos_heading_err_deg"]["rms"], 1),
        pivot_pct=f(100 * np.mean(~cruise), 1),
        mission_s=f(m["mission_time_s"], 1), path_m=f(m["path_length_m"], 1),
        map_rms_m=f((mp.get("pos_err_m") or {}).get("rms"), 2),
        map_max_m=f((mp.get("pos_err_m") or {}).get("max_abs"), 2),
        false_buoys=int(mp["false_positive"]), mapped=int(mp["matched_in_range"]), in_range=int(mp["in_range"]),
        speed_err_rms_mps=f(np.sqrt(np.nanmean(serr[cruise] ** 2)) if cruise.any() else None, 3),
        u_cruise_mps=f(np.nanmedian(ts["u_gt_mps"][cruise]) if cruise.any() else None, 2),
        loc_pos_err_rms_m=f((m.get("localization_pos_err_m") or {}).get("rms"), 3),
        loc_pos_err_max_m=f((m.get("localization_pos_err_m") or {}).get("max_abs"), 3),
        loc_hdg_err_rms_deg=f((m.get("localization_hdg_err_deg") or {}).get("rms"), 2),
        n_plans=st.get("n_plans"),
        plans_per_min=f(st["n_plans"] / m["mission_time_s"] * 60, 1) if "n_plans" in st else None,
        run_dir=str(run),
    )
    (an / "run_metrics.json").write_text(json.dumps(row, indent=1, ensure_ascii=False))
    figure(run, ts, sp, serr, clear, m, row)
    figure_ref(run, ts, sp, course, row)
    return row


def figure(run, ts, sp, serr, clear, m, row):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.size": 8, "axes.grid": True, "grid.alpha": 0.3})
    t = ts["t_s"]
    gates_csv = run / "analysis" / "gates.csv"
    gate_t = []
    if gates_csv.exists():
        with open(gates_csv) as f:
            for r in csv.DictReader(f):
                if r.get("t") not in (None, ""):
                    gate_t.append(float(r["t"]))
    fig, ax = plt.subplots(5, 1, figsize=(7.2, 9.0), sharex=True)
    ax[0].plot(t, sp, c="k", ls="--", lw=0.9, label=f"setpoint ({SURGE_SCALE} x cmd_vel)")
    ax[0].plot(t, ts["u_gt_mps"], c="#1f77b4", lw=1.0, label="u, ground truth")
    ax[0].plot(t, ts["u_est_mps"], c="#ff7f0e", lw=0.8, alpha=0.8, label="u, /odom")
    ax[0].set_ylabel("Surge speed [m/s]"); ax[0].legend(fontsize=6.5, ncol=3, loc="upper right")
    e = np.where(sp > 0.01, serr, np.nan)
    ax[1].plot(t, e, c="#1f77b4", lw=0.9); ax[1].axhline(0, c="k", lw=0.6)
    ax[1].set_ylabel("Speed error [m/s]")
    ax[1].set_title(f"RMS {row['speed_err_rms_mps']} m/s while cruising, pivot {row['pivot_pct']} % of mission", fontsize=7)
    ax[2].plot(t, ts["xte_m"], c="#2ca02c", lw=1.0); ax[2].axhline(0, c="k", lw=0.6)
    ax[2].set_ylabel("Cross-track error\nto route [m] (+ port)")
    ax[2].set_title(f"RMS {row['xte_rms_m']} m, max {row['xte_max_m']} m", fontsize=7)
    ax[3].plot(t, clear, c="#d62728", lw=1.0); ax[3].axhline(0, c="k", lw=0.8)
    ax[3].set_ylim(-0.3, 3.0); ax[3].set_ylabel("Hull clearance to\nnearest buoy [m]")
    ax[3].set_title(f"min {row['min_hull_clear_m']} m ({'CONTACT' if row['contact'] else 'no contact'})", fontsize=7)
    ax[4].plot(t, ts["loc_pos_err_m"], c="#9467bd", lw=1.0, label="position")
    ax[4].set_ylabel("Localisation\nposition error [m]")
    a2 = ax[4].twinx(); a2.plot(t, ts["loc_hdg_err_deg"], c="#8c564b", lw=0.7, alpha=0.7); a2.set_ylabel("heading err [deg]", fontsize=7)
    ax[4].set_xlabel("Time since mission start [s]")
    for a in ax:
        for g in gate_t:
            a.axvline(g, c="#ff8c00", ls=":", lw=0.7)
    fig.suptitle(f"{row['run']}  |  {row['outcome']}, gates {row['gates_passed']}/{row['gates_total']}", fontsize=8)
    fig.tight_layout()
    for ext in ("png", "pdf"):
        fig.savefig(run / "analysis" / f"fig_speed_position.{ext}", dpi=200)
    plt.close(fig)


def route_projection(ts, course):
    """Her örnek için görev rotasının aktif bölümüne (analyze_run'ın 'segment' sütunu) izdüşüm."""
    poly = np.array([(ts["x_m"][0], ts["y_m"][0])] + [(w["x"], w["y"]) for w in course["waypoints"]], float)
    seg = np.clip(np.nan_to_num(ts["segment"]).astype(int), 0, len(poly) - 2)
    a, b = poly[seg], poly[seg + 1]
    d = b - a
    p = np.column_stack([ts["x_m"], ts["y_m"]])
    t = np.clip(np.einsum("ij,ij->i", p - a, d) / np.maximum(np.einsum("ij,ij->i", d, d), 1e-9), 0, 1)
    return a + t[:, None] * d


def figure_ref(run, ts, sp, course, row):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.size": 8, "axes.grid": True, "grid.alpha": 0.3})
    t = ts["t_s"]
    ref = route_projection(ts, course)
    psi = np.unwrap(ts["yaw_rad"]) if "yaw_rad" in ts else None
    gate_t = gate_times(run)
    fig = plt.figure(figsize=(7.2, 9.0))
    gs = fig.add_gridspec(4, 1, height_ratios=[1.15, 1, 1, 1])
    m0 = fig.add_subplot(gs[0])
    ax = [m0] + [fig.add_subplot(gs[i]) for i in (1, 2, 3)]
    for i in (2, 3):
        ax[i].sharex(ax[1])
    # plan görünüşü: referans rota (başlangıç + GN), gerçek iz, dubalar
    poly = np.array([(ts["x_m"][0], ts["y_m"][0])] + [(w["x"], w["y"]) for w in course["waypoints"]])
    for bb in course["buoys"]:
        m0.scatter(bb["x"], bb["y"], s=14, edgecolors="k", linewidths=0.4, zorder=5,
                   c={"edge": "#ff8c00", "obstacle": "#7f7f7f", "target": "#9467bd"}.get(bb["type"], "k"))
    m0.plot(poly[:, 0], poly[:, 1], "k--", lw=0.9, marker="D", ms=3, label="reference route (start + waypoints)")
    m0.plot(ts["x_m"], ts["y_m"], c="#1f77b4", lw=1.1, label="actual (ground truth)")
    m0.set_aspect("equal", adjustable="datalim"); m0.set_xlabel("East x [m]"); m0.set_ylabel("North y [m]")
    m0.legend(fontsize=6.5, loc="upper left", ncol=2)
    ax = [ax[0]] + ax[1:]
    k = 1
    ax[k].plot(t, ref[:, 1], c="k", ls="--", lw=1.0, label="reference (route, active segment)")
    ax[k].plot(t, ts["y_m"], c="#1f77b4", lw=1.1, label="actual (ground truth)")
    ax[k].set_ylabel("North y [m]")
    ax[k].legend(fontsize=6.5, loc="lower left")
    ax[1].set_title(f"lateral position, cross-track error to route: RMS {row['xte_rms_m']} m, max {row['xte_max_m']} m", fontsize=7)
    if psi is not None:
        psi_d = psi + ts["ilos_hdg_err_rad"]
        ax[2].plot(t, np.degrees(psi_d), c="k", ls="--", lw=0.9, label="desired (ILOS)")
        ax[2].plot(t, np.degrees(psi), c="#1f77b4", lw=1.1, label="actual")
        ax[2].legend(fontsize=6.5, loc="upper left")
        ax[2].set_title(f"heading error RMS {row['hdg_err_rms_deg']} deg", fontsize=7)
    ax[2].set_ylabel("Heading [deg]")
    ax[3].plot(t, sp, c="k", ls="--", lw=0.9, label=f"setpoint ({SURGE_SCALE} x cmd_vel)")
    ax[3].plot(t, ts["u_gt_mps"], c="#1f77b4", lw=1.1, label="actual (ground truth)")
    ax[3].set_ylabel("Surge speed [m/s]"); ax[3].legend(fontsize=6.5, loc="lower left")
    ax[3].set_title(f"speed error RMS {row['speed_err_rms_mps']} m/s while cruising", fontsize=7)
    ax[3].set_xlabel("Time since mission start [s]")
    for a in ax[1:]:
        for g in gate_t:
            a.axvline(g, c="#ff8c00", ls=":", lw=0.7)
    fig.suptitle(f"{row['run']}  |  reference vs actual (dotted: gate passages)", fontsize=8)
    fig.tight_layout()
    for ext in ("png", "pdf"):
        fig.savefig(run / "analysis" / f"fig_ref_actual.{ext}", dpi=200)
    plt.close(fig)


def gate_times(run):
    out = []
    g = run / "analysis" / "gates.csv"
    if g.exists():
        with open(g) as f:
            for r in csv.DictReader(f):
                if r.get("t") not in (None, ""):
                    out.append(float(r["t"]))
    return out


def append(table, row):
    table = Path(table).expanduser()
    rows = []
    if table.exists():
        with open(table) as f:
            rows = [r for r in csv.DictReader(f) if r.get("run") != row["run"]]
    rows.append({k: row.get(k) for k in FIELDS})
    table.parent.mkdir(parents=True, exist_ok=True)
    with open(table, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("runs", nargs="+")
    ap.add_argument("--name", default="")
    ap.add_argument("--course", default=None, help="parkur json (varsayılan: metrics.json'daki ya da <koşu>/course.json)")
    ap.add_argument("--table", default=None, help="satırların ekleneceği CSV")
    a = ap.parse_args()
    for r in a.runs:
        row = compute(r, a.name, a.course)
        if a.table:
            append(a.table, row)
        print(json.dumps({k: row[k] for k in ("run", "outcome", "success", "gates_passed", "min_hull_clear_m",
                                             "xte_rms_m", "hdg_err_rms_deg", "pivot_pct", "mission_s")},
                         ensure_ascii=False))


if __name__ == "__main__":
    sys.exit(main())
