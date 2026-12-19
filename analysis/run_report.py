#!/usr/bin/env python3
"""
run_report.py - koşu gruplarını karşılaştıran tablo ve şekiller.

  python3 analysis/run_report.py ~/usv_bags/runs/all_runs.csv --out ~/usv_bags/runs/report
  python3 analysis/run_report.py runs.csv --names field_baseline,t8_best --out <klasör>

Girdi: run_metrics.py'nin yazdığı satır tablosu (her satır bir koşu).
Çıktı:
  summary.csv, summary.md        grup başına n, başarı, temas, metriklerin ortalama ± std (min-max)
  fig_compare_metrics.png/pdf   her metrik için grup başına kutu + tek tek koşular
  fig_compare_tracks.png/pdf    grup başına tüm koşuların rotası, parkur dubaları (aynı parkursa)
  fig_compare_errors.png/pdf    |rota XTE| birikimli dağılım, hız hatası dağılımı, kapı başına gövde açıklığı
"""
import argparse
import csv
import json
import math
import sys
from collections import OrderedDict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_metrics import SURGE_SCALE, hull_clearance, load_ts  # noqa: E402

METRICS = [  # sütun, etiket, iyi yön (+1 büyük iyi, -1 küçük iyi), referans çizgisi
    ("min_hull_clear_m", "Min hull clearance [m]", +1, 0.0),
    ("xte_rms_m", "Route XTE RMS [m]", -1, None),
    ("xte_max_m", "Route XTE max [m]", -1, None),
    ("hdg_err_rms_deg", "ILOS heading error RMS [deg]", -1, None),
    ("pivot_pct", "Pivot share [%]", -1, None),
    ("mission_s", "Mission time [s]", -1, None),
    ("speed_err_rms_mps", "Speed error RMS [m/s]", -1, None),
    ("map_rms_m", "Map error RMS [m]", -1, None),
    ("false_buoys", "False buoys", -1, None),
    ("loc_pos_err_rms_m", "Localisation error RMS [m]", -1, None),
    ("plans_per_min", "Plans per minute", -1, None),
    ("gates_passed", "Gates passed", +1, None),
]
COLORS = ["#1f77b4", "#ff7f0e", "#2ca02c", "#d62728", "#9467bd", "#8c564b", "#e377c2", "#7f7f7f"]
BUOY_STYLE = {"edge": "#ff8c00", "obstacle": "#7f7f7f", "target": "#9467bd"}


def num(v):
    try:
        x = float(v)
        return x if math.isfinite(x) else None
    except (TypeError, ValueError):
        return None


def truth(v):
    return str(v).strip().lower() in ("true", "1", "yes")


def load(table, only=None):
    with open(table) as f:
        rows = list(csv.DictReader(f))
    groups = OrderedDict()
    for r in rows:
        c = r.get("name") or "(adsız)"
        if only and c not in only:
            continue
        groups.setdefault(c, []).append(r)
    if only:
        groups = OrderedDict((c, groups[c]) for c in only if c in groups)
    return groups


def summarize(groups, out):
    lines, recs = [], []
    head = ["name", "n", "success", "all_gates", "contact", "config"] + [m[0] for m in METRICS]
    for c, rs in groups.items():
        rec = OrderedDict(name=c, n=len(rs),
                          success=f"{sum(truth(r['success']) for r in rs)}/{len(rs)}",
                          all_gates=f"{sum(truth(r['all_gates']) for r in rs)}/{len(rs)}",
                          contact=f"{sum(truth(r['contact']) for r in rs)}/{len(rs)}",
                          config=f"{rs[0].get('alloc_mode')} / {rs[0].get('nav2_profile')} / {rs[0].get('nav_bt')}")
        for k, *_ in METRICS:
            v = [x for x in (num(r.get(k)) for r in rs) if x is not None]
            rec[k] = "" if not v else (f"{np.mean(v):.2f}" if len(v) == 1 else
                                       f"{np.mean(v):.2f} ± {np.std(v, ddof=1):.2f} ({min(v):.2f}-{max(v):.2f})")
        recs.append(rec)
    with open(out / "summary.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=head)
        w.writeheader()
        w.writerows(recs)
    # markdown: gruplar sütun, metrikler satır (okunması kolay)
    lab = {"n": "Koşu sayısı", "success": "Başarılı (tüm kapılar, temas yok, SUCCEEDED)", "all_gates": "Tüm kapılar",
           "contact": "Temas", "config": "Ayar (alloc / nav2 profili / BT)"}
    lab.update({k: l for k, l, *_ in METRICS})
    lines.append("| Metrik | " + " | ".join(recs_c["name"] for recs_c in recs) + " |")
    lines.append("| --- |" + " --- |" * len(recs))
    for k in head[1:]:
        lines.append(f"| {lab.get(k, k)} | " + " | ".join(str(r[k]) for r in recs) + " |")
    (out / "summary.md").write_text("\n".join(lines) + "\n\nDeğerler: ortalama ± std (min-max), n koşu.\n")
    return recs


def fig_metrics(groups, out, plt):
    camps = list(groups)
    n = len(METRICS)
    cols = 4
    fig, axs = plt.subplots(math.ceil(n / cols), cols, figsize=(7.2, 1.9 * math.ceil(n / cols)))
    for ax, (k, lab, better, ref) in zip(axs.flat, METRICS):
        data = [[x for x in (num(r.get(k)) for r in groups[c]) if x is not None] for c in camps]
        pos = np.arange(1, len(camps) + 1)
        if any(len(d) > 1 for d in data):
            ax.boxplot([d if d else [np.nan] for d in data], positions=pos, widths=0.5, showfliers=False,
                       medianprops=dict(color="k"))
        rng = np.random.default_rng(0)
        for i, d in enumerate(data):
            ax.scatter(pos[i] + rng.uniform(-0.12, 0.12, len(d)), d, s=12, color=COLORS[i % len(COLORS)], zorder=3)
        if ref is not None:
            ax.axhline(ref, c="#d62728", lw=0.8, ls="--")
        ax.set_title(lab + ("  (higher better)" if better > 0 else ""), fontsize=6.5)
        ax.set_xticks(pos)
        ax.set_xticklabels(camps, rotation=25, ha="right", fontsize=5.5)
        ax.tick_params(labelsize=6)
    for ax in list(axs.flat)[n:]:
        ax.axis("off")
    succ = ", ".join(f"{c}: {sum(truth(r['success']) for r in rs)}/{len(rs)}" for c, rs in groups.items())
    fig.suptitle("Success (all gates, no contact): " + succ, fontsize=7.5)
    fig.tight_layout()
    save(fig, out, "fig_compare_metrics", plt)


def course_of(r):
    rd = Path(r.get("run_dir", ""))
    for p in (rd / "course.json",):
        if p.exists():
            return json.loads(p.read_text())
    try:
        m = json.loads((rd / "analysis" / "metrics.json").read_text())
        return json.loads(Path(m["course"]).read_text())
    except Exception:  # noqa: BLE001
        return None


def fig_tracks(groups, out, plt):
    camps = list(groups)
    fig, axs = plt.subplots(len(camps), 1, figsize=(7.2, 1.9 * len(camps) + 0.3), squeeze=False)
    for ax, c in zip(axs[:, 0], camps):
        course = course_of(groups[c][0])
        if course:
            for b in course["buoys"]:
                ax.scatter(b["x"], b["y"], s=14, c=BUOY_STYLE.get(b["type"], "k"), edgecolors="k", linewidths=0.4, zorder=5)
            wp = [(course["start"]["x"], course["start"]["y"])] + [(w["x"], w["y"]) for w in course["waypoints"]]
            wp = np.array(wp)
            ax.plot(wp[:, 0], wp[:, 1], "--", c="#444444", lw=0.7, zorder=2)
        for i, r in enumerate(groups[c]):
            ts_p = Path(r.get("run_dir", "")) / "analysis" / "timeseries.csv"
            if not ts_p.exists():
                continue
            ts = load_ts(ts_p)
            ok = truth(r["success"])
            ax.plot(ts["x_m"], ts["y_m"], lw=0.9, alpha=0.85, color=COLORS[i % len(COLORS)],
                    ls="-" if ok else (0, (3, 1.5)), label=f"r{i + 1} {'ok' if ok else 'FAIL'}")
        ax.set_aspect("equal", adjustable="datalim")
        ax.set_title(c, fontsize=7)
        ax.legend(fontsize=5.5, ncol=8, loc="upper left")
        ax.tick_params(labelsize=6)
    axs[-1, 0].set_xlabel("East x [m]")
    fig.tight_layout()
    save(fig, out, "fig_compare_tracks", plt)


def fig_errors(groups, out, plt):
    fig, axs = plt.subplots(1, 3, figsize=(7.2, 2.3))
    for i, (c, rs) in enumerate(groups.items()):
        col = COLORS[i % len(COLORS)]
        xte, se, gclear = [], [], []
        for r in rs:
            rd = Path(r.get("run_dir", ""))
            ts_p = rd / "analysis" / "timeseries.csv"
            if not ts_p.exists():
                continue
            ts = load_ts(ts_p)
            xte.append(np.abs(ts["xte_m"]))
            sp = SURGE_SCALE * ts["u_ref_mps"]
            se.append((ts["u_gt_mps"] - sp)[sp > 0.01])
            course = course_of(r)
            g_p = rd / "analysis" / "gates.csv"
            if course and g_p.exists() and "yaw_rad" in ts:
                buoys = [(b["x"], b["y"]) for b in course["buoys"]]
                cl = hull_clearance(ts["x_m"], ts["y_m"], ts["yaw_rad"], buoys)
                with open(g_p) as f:
                    for g in csv.DictReader(f):
                        if g.get("t"):
                            j = np.argmin(np.abs(ts["t_s"] - float(g["t"])))
                            w = slice(max(j - 40, 0), j + 40)          # kapı çizgisi ± 2 s
                            gclear.append((int(g["gate"]), float(np.nanmin(cl[w]))))
        if xte:
            a = np.sort(np.concatenate(xte))
            axs[0].plot(a, np.arange(1, len(a) + 1) / len(a), c=col, lw=1.0, label=c)
        if se:
            axs[1].hist(np.concatenate(se), bins=np.arange(-0.8, 0.81, 0.04), density=True, histtype="step", color=col, lw=1.0)
        if gclear:
            g = np.array(gclear)
            axs[2].scatter(g[:, 0] + 0.12 * (i - len(groups) / 2), g[:, 1], s=10, color=col)
    axs[0].set_xlabel("|Cross-track error to route| [m]"); axs[0].set_ylabel("Cumulative fraction"); axs[0].legend(fontsize=5.5)
    axs[1].set_xlabel("Speed error while cruising [m/s]"); axs[1].set_ylabel("Density")
    axs[2].axhline(0, c="#d62728", lw=0.8, ls="--"); axs[2].set_xlabel("Gate index"); axs[2].set_ylabel("Hull clearance at gate [m]")
    for a in axs:
        a.tick_params(labelsize=6)
    fig.tight_layout()
    save(fig, out, "fig_compare_errors", plt)


def save(fig, out, name, plt):
    for ext in ("png", "pdf"):
        fig.savefig(out / f"{name}.{ext}", dpi=200)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("table")
    ap.add_argument("--names", default="", help="virgülle; verilmezse tablodaki hepsi (bu sırayla çizilir)")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.size": 7, "axes.grid": True, "grid.alpha": 0.3})
    out = Path(a.out).expanduser()
    out.mkdir(parents=True, exist_ok=True)
    groups = load(a.table, [c for c in a.names.split(",") if c] or None)
    if not groups:
        sys.exit("tabloda grup yok")
    summarize(groups, out)
    fig_metrics(groups, out, plt)
    fig_tracks(groups, out, plt)
    fig_errors(groups, out, plt)
    print((out / "summary.md").read_text())
    print(f"-> {out}")


if __name__ == "__main__":
    main()
