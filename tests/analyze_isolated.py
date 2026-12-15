#!/usr/bin/env python3
"""
analyze_isolated.py - metrics and figures of isolated_tests.py output (model or ros back-end).

  python3 tests/analyze_isolated.py <csv> [--out <dir>]

Writes <dir>/isolated_metrics.csv, isolated_metrics.json and figures (PNG + PDF):
  fig_iso_braking_turn   speed and heading during braking (test 7) and turns (tests 8, 10)
  fig_iso_tracks         trajectories of the turn tests per allocation mode
  fig_iso_saturation     thruster saturation share per test and mode
"""
import argparse
import json
import math
import os

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

plt.rcParams.update({"font.family": "serif", "font.size": 8, "axes.labelsize": 8, "legend.fontsize": 7,
                     "xtick.labelsize": 7, "ytick.labelsize": 7, "axes.grid": True, "grid.alpha": 0.3,
                     "savefig.bbox": "tight", "savefig.pad_inches": 0.02})
COL = {"baseline": "#555555", "asym_scale": "#1f77b4", "surge_priority": "#2ca02c", "weighted": "#d62728",
       "brake_priority": "#9467bd", "direct": "#000000"}
LAB = {"baseline": "A baseline", "asym_scale": "B asymmetric scaling", "surge_priority": "C surge priority",
       "weighted": "D weighted", "brake_priority": "E brake priority",
       "direct": "direct command"}


def save(fig, out, name):
    fig.savefig(os.path.join(out, name + ".png"), dpi=300)
    fig.savefig(os.path.join(out, name + ".pdf"))
    plt.close(fig)


def turn_metrics(g, dpsi):
    g = g[g.phase == "turn"]
    if g.empty:
        return {}
    t = g.t.values - g.t.values[0]
    psi = np.unwrap(g.yaw.values)
    target = psi[0] + math.radians(dpsi)
    err = np.degrees(target - psi) * np.sign(dpsi)          # >0 still to go, <0 overshoot
    reach = np.where(err <= 5.0)[0]
    t_reach = t[reach[0]] if len(reach) else float("nan")
    seg = slice(0, reach[0] + 1) if len(reach) else slice(None)
    xy = np.c_[g.x.values, g.y.values]
    path = np.sum(np.hypot(*np.diff(xy[seg], axis=0).T)) if len(xy[seg]) > 1 else float("nan")
    radius = path / abs(math.radians(dpsi)) if len(reach) else float("nan")
    piv = np.abs(g.e_psi.values) > 0.60
    after = t >= (t_reach if len(reach) else t[-1])
    # lateral excursion from the start line, along the initial heading
    psi0 = psi[0]
    lat = -math.sin(psi0) * (xy[:, 0] - xy[0, 0]) + math.cos(psi0) * (xy[:, 1] - xy[0, 1])
    fwd = math.cos(psi0) * (xy[:, 0] - xy[0, 0]) + math.sin(psi0) * (xy[:, 1] - xy[0, 1])
    return dict(t_reach_s=t_reach, overshoot_deg=float(max(0.0, -err[after].min())) if after.any() else float("nan"),
                path_to_target_m=float(path), turn_radius_m=float(radius),
                advance_m=float(fwd[seg].max()), transfer_m=float(np.abs(lat[seg]).max()),
                u_pivot_mean=float(g.u.values[piv].mean()) if piv.any() else float("nan"),
                pivot_s=float(piv.sum() * np.median(np.diff(g.t.values))),
                X_thr_pivot_mean=float(g.X_thr.values[piv].mean()) if piv.any() else float("nan"),
                N_thr_pivot_mean_abs=float(np.abs(g.N_thr.values[piv]).mean()) if piv.any() else float("nan"),
                r_max_degs=float(np.degrees(np.abs(g.r.values).max())))


def brake_metrics(g):
    g = g[g.phase == "brake"]
    t = g.t.values - g.t.values[0]
    stop = np.where(g.u.values < 0.05)[0]
    xy = np.c_[g.x.values, g.y.values]
    k = stop[0] if len(stop) else len(t) - 1
    return dict(u0=float(g.u.values[0]), stop_time_s=float(t[k]) if len(stop) else float("nan"),
                stop_dist_m=float(np.sum(np.hypot(*np.diff(xy[:k + 1], axis=0).T))),
                X_thr_mean=float(g.X_thr.values[:k + 1].mean()))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("csv")
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    out = a.out or os.path.join(os.path.dirname(os.path.abspath(a.csv)), "analysis")
    os.makedirs(out, exist_ok=True)
    d = pd.read_csv(a.csv)
    backend = d.backend.iloc[0]
    rows = []
    for (test, mode), g in d.groupby(["test", "mode"]):
        r = dict(test=int(test), mode=mode, sat_frac=float(np.nanmean(np.maximum(np.abs(g.c_L), np.abs(g.c_R)) >= 0.999)))
        if test in (1, 2, 3, 4):
            last = g[g.t >= g.t.max() - 2]
            r.update(T_L=float(last.T_L.mean()), T_R=float(last.T_R.mean()), X_thr=float(last.X_thr.mean()),
                     N_thr=float(last.N_thr.mean()), u_end=float(last.u.mean()), r_end_degs=float(np.degrees(last.r.mean())))
        elif test == 5:
            last = g[g.t >= g.t.max() - 3]
            r.update(u_steady=float(last.u.mean()), X_thr=float(last.X_thr.mean()), yaw_drift_deg=float(np.degrees(np.unwrap(g.yaw)[-1] - g.yaw.iloc[0])))
        elif test in (6, 11):
            last = g[g.t >= g.t.max() - 3]
            r.update(r_steady_degs=float(np.degrees(last.r.mean())), u_steady=float(last.u.mean()),
                     X_thr=float(last.X_thr.mean()), N_thr=float(last.N_thr.mean()),
                     drift_m=float(math.hypot(g.x.iloc[-1] - g.x.iloc[0], g.y.iloc[-1] - g.y.iloc[0])))
        elif test == 7:
            r.update(brake_metrics(g))
        elif test in (8, 9, 10):
            r.update(turn_metrics(g, {8: 90.0, 9: 179.0, 10: -90.0}[int(test)]))
        elif test == 12:
            l = g[g.phase == "line"]
            psi0 = l.yaw.iloc[0]
            ye = -math.sin(psi0) * (l.x - l.x.iloc[0]) + math.cos(psi0) * (l.y - l.y.iloc[0])
            r.update(xte_rmse_m=float(np.sqrt(np.mean(ye ** 2))), xte_max_m=float(np.abs(ye).max()),
                     u_mean=float(l.u.mean()))
        rows.append(r)
    m = pd.DataFrame(rows)
    m.to_csv(os.path.join(out, "isolated_metrics.csv"), index=False)
    json.dump(rows, open(os.path.join(out, "isolated_metrics.json"), "w"), indent=1, default=float)
    with pd.option_context("display.width", 200, "display.max_columns", 30):
        print(m.round(3).to_string(index=False))

    modes = [x for x in ["baseline", "asym_scale", "surge_priority", "weighted", "brake_priority"] if x in set(d["mode"])]
    # figure: braking and turns
    fig, axs = plt.subplots(2, 3, figsize=(7.16, 4.2))
    for j, (test, title) in enumerate([(7, "Braking from 0.5 m/s"), (8, "90° turn to port"),
                                       (10, "90° turn to starboard")]):
        for mode in modes:
            g = d[(d.test == test) & (d["mode"] == mode)]
            if g.empty:
                continue
            ph = g[g.phase == ("brake" if test == 7 else "turn")]
            t = ph.t.values - ph.t.values[0]
            axs[0, j].plot(t, ph.u.to_numpy(), c=COL[mode], lw=0.9, label=LAB[mode])
            if test == 7:
                axs[1, j].plot(t, ph.X_thr.to_numpy(), c=COL[mode], lw=0.9)
            else:
                axs[1, j].plot(t, np.degrees(np.unwrap(ph.yaw.to_numpy()) - ph.yaw.values[0]), c=COL[mode], lw=0.9)
        axs[0, j].set_title(title, fontsize=8)
        axs[0, j].set_ylabel("Surge speed u [m/s]")
        axs[1, j].set_xlabel("Time [s]")
        axs[1, j].set_ylabel("Applied surge force X [N]" if test == 7 else "Heading change [deg]")
        if test != 7:
            axs[1, j].axhline(90 if test == 8 else -90, c="k", ls=":", lw=0.7)
    axs[0, 0].legend(fontsize=6)
    fig.tight_layout()
    save(fig, out, "fig_iso_braking_turn")
    # figure: tracks of turn tests
    fig, axs = plt.subplots(1, 3, figsize=(7.16, 2.6))
    for j, test in enumerate((8, 9, 10)):
        for mode in modes:
            g = d[(d.test == test) & (d["mode"] == mode)]
            if g.empty:
                continue
            ph = g[g.phase == "turn"]
            psi0 = ph.yaw.iloc[0]
            X = ph.x - ph.x.iloc[0]
            Y = ph.y - ph.y.iloc[0]
            fx = math.cos(psi0) * X + math.sin(psi0) * Y
            fy = -math.sin(psi0) * X + math.cos(psi0) * Y
            axs[j].plot(fx.to_numpy(), fy.to_numpy(), c=COL[mode], lw=0.9, label=LAB[mode])
        axs[j].set_aspect("equal", adjustable="datalim")
        axs[j].set_title({8:"90° turn to port",9:"180° turn",10:"90° turn to starboard"}.get(test,f"Test {test}"), fontsize=8)
        axs[j].set_xlabel("Along initial heading [m]")
    axs[0].set_ylabel("Lateral, port positive [m]")
    axs[0].legend(fontsize=6)
    fig.tight_layout()
    save(fig, out, "fig_iso_tracks")
    # figure: saturation
    fig, ax = plt.subplots(figsize=(7.16, 2.2))
    tests = sorted(set(d.test) - {1, 2, 3, 4})
    wbar = 0.8 / max(1, len(modes))
    for k, mode in enumerate(modes):
        vals = [m[(m.test == t) & (m["mode"] == mode)].sat_frac.mean() * 100 for t in tests]
        ax.bar(np.arange(len(tests)) + k * wbar, vals, width=wbar, color=COL[mode], label=LAB[mode])
    ax.set_xticks(np.arange(len(tests)) + 0.4 - wbar / 2)
    ax.set_xticklabels([f"Test {t}" for t in tests])
    ax.set_ylabel("Thruster saturation [%]")
    ax.legend(ncol=4, fontsize=6, loc="upper center", bbox_to_anchor=(0.5, 1.2), frameon=False)
    save(fig, out, "fig_iso_saturation")
    print("backend:", backend, "->", out)


if __name__ == "__main__":
    main()
