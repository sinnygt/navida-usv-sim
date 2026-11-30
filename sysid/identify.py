#!/usr/bin/env python3
"""
identify.py — Bag export'larından NAVIDA teknesinin hareket modelini tanımlar (sistem tanımlama).

Girdi: export_bag_for_report.py'nin ürettiği klasörler (<bag>_export/), içlerinde:
    gnc__ap_joy_auto.jsonl, gnc__control_mode.jsonl, odom.csv
Model:
    u' = a_u (f(L) + f(R)) - c_u |u| u
    r' = a_r (f(R) - f(L)) - b_r r - c_r |r| r
    f(x) = x (x >= 0),  k_rev x (x < 0)          L = axes[0], R = -axes[2]
Yöntem: yalnızca AUTO bölümleri; 10 sn'lik açık çevrim pencerelerinde (5 sn kaydırmalı) benzetim hatasını
en küçük kareler ile en aza indirir; k_rev ve gecikme ızgara aramasıyla seçilir. Doğrulama 20 sn'lik
pencerelerde yapılır. Eğitim ve test kaydı ayrıdır. Simülatördeki NavidaCatParams bu ayarlarla üretildi.

Kullanım:
    python3 identify.py --train ~/Documents/bags/otonom_test2_export \\
                        --test  ~/Documents/bags/usv_lidar_otonom_export --plot dogrulama.png
Gerekli: numpy, pandas, scipy (matplotlib yalnızca --plot için)
"""
import argparse
import json
import os

import numpy as np
import pandas as pd
from scipy.optimize import least_squares

FS = 20.0   # yeniden örnekleme frekansı [Hz]


def read_jsonl(path, f):
    t, v = [], []
    with open(path) as fh:
        for line in fh:
            d = json.loads(line.replace("NaN", "null"))
            t.append(d["t"])
            v.append(f(d["msg"]))
    return np.array(t), v


def prep(export_dir, settle=2.0):
    jt, axes = read_jsonl(os.path.join(export_dir, "gnc__ap_joy_auto.jsonl"), lambda m: m["axes"])
    j = np.array([[np.nan if a is None else a for a in x] for x in axes], float)
    mt, mv = read_jsonl(os.path.join(export_dir, "gnc__control_mode.jsonl"), lambda m: m["data"])
    od = pd.read_csv(os.path.join(export_dir, "odom.csv"))
    t = np.arange(max(jt[0], od.t_recv.iloc[0]) + 1, min(jt[-1], od.t_recv.iloc[-1]) - 1, 1 / FS)
    L = np.interp(t, jt, np.nan_to_num(j[:, 0]))
    R = np.interp(t, jt, -np.nan_to_num(j[:, 2]))
    u = np.interp(t, od.t_recv, od.vx)
    r = np.interp(t, od.t_recv, od.wz)
    auto = np.zeros_like(t, bool)
    for i, (tt, m) in enumerate(zip(mt, mv)):
        te = mt[i + 1] if i + 1 < len(mt) else 1e18
        if m == "AUTO":
            auto |= (t >= tt + settle) & (t < te)
    return dict(t=t, L=L, R=R, u=u, r=r, auto=auto, name=os.path.basename(export_dir.rstrip("/")))


def segments(mask):
    idx = np.flatnonzero(np.diff(np.r_[0, mask.astype(int), 0]))
    return list(zip(idx[::2], idx[1::2]))


def windows(d, W=400, S=200):
    for a, b in segments(d["auto"]):
        for s in range(a, max(a + 1, b - 40), S):
            yield s, min(s + W, b)


def f_thrust(x, k):
    return np.where(x >= 0, x, k * x)


def simulate(d, p, k, lag, a, b):
    au, cu, ar, br, cr = p
    dt = 1 / FS
    L, R = f_thrust(d["L"], k), f_thrust(d["R"], k)
    if lag:
        L = np.r_[np.full(lag, L[0]), L[:-lag]]
        R = np.r_[np.full(lag, R[0]), R[:-lag]]
    u = np.empty(b - a)
    r = np.empty(b - a)
    u[0], r[0] = d["u"][a], d["r"][a]
    for i in range(1, b - a):
        j = a + i - 1
        u[i] = u[i - 1] + dt * (au * (L[j] + R[j]) - cu * abs(u[i - 1]) * u[i - 1])
        r[i] = r[i - 1] + dt * (ar * (R[j] - L[j]) - br * r[i - 1] - cr * abs(r[i - 1]) * r[i - 1])
    return u, r


def residuals(p, k, lag, data):
    out = []
    for d in data:
        for a, b in windows(d, 200, 100):     # tanımlama: 10 sn pencereler
            u, r = simulate(d, p, k, lag, a, b)
            out += [(u - d["u"][a:b]) / 0.2, (r - d["r"][a:b]) / 0.2]
    return np.concatenate(out)



def rmse(p, k, lag, data):
    eu, er = [], []
    for d in data:
        for a, b in windows(d, 400, 200):     # doğrulama: 20 sn pencereler
            u, r = simulate(d, p, k, lag, a, b)
            eu.append(u - d["u"][a:b])
            er.append(r - d["r"][a:b])
    return np.sqrt(np.mean(np.concatenate(eu) ** 2)), np.sqrt(np.mean(np.concatenate(er) ** 2))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--train", nargs="+", required=True, help="eğitim export klasör(ler)i")
    ap.add_argument("--test", nargs="*", default=[], help="test export klasör(ler)i")
    ap.add_argument("--mass", type=float, default=25.0)
    ap.add_argument("--arm", type=float, default=0.40, help="itici moment kolu (duba merkezinin eksenden uzaklığı) [m]")
    ap.add_argument("--plot", default="")
    a = ap.parse_args()

    train = [prep(os.path.expanduser(x)) for x in a.train]
    test = [prep(os.path.expanduser(x)) for x in a.test]
    for d in train + test:
        print(f"{d['name']}: {d['auto'].sum() / FS:.0f} sn AUTO")

    best = None
    for k in np.arange(0.2, 1.01, 0.1):
        for lag in (0, 2, 4):
            res = least_squares(lambda p: residuals(p, k, lag, train), [0.3, 0.3, 0.4, 1.5, 2.0], bounds=(0, np.inf))
            c = np.sqrt(np.mean(res.fun ** 2))
            if best is None or c < best[0]:
                best = (c, k, lag, res.x)
    _, k, lag, p = best
    au, cu, ar, br, cr = p
    tmax = au * a.mass
    izz = tmax * a.arm / ar
    print("\nTanımlanan model:")
    print(f"  a_u={au:.3f}  c_u={cu:.3f}  a_r={ar:.3f}  b_r={br:.3f}  c_r={cr:.3f}  k_rev={k:.1f}  gecikme={lag / FS:.2f} s")
    print(f"  -> itki {tmax:.2f} N ileri / {k * tmax:.2f} N geri (motor başına), Xuu={cu * a.mass:.2f}, "
          f"Izz_etkin={izz:.2f}, Nr={br * izz:.2f}, Nrr={cr * izz:.2f}  (m={a.mass} kg, kol={a.arm} m)")
    print("  20 sn açık çevrim RMSE  eğitim u=%.3f m/s r=%.3f rad/s" % rmse(p, k, lag, train))
    if test:
        print("                          test   u=%.3f m/s r=%.3f rad/s" % rmse(p, k, lag, test))

    if a.plot:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        d = (test or train)[0]
        t = d["t"] - d["t"][0]
        fig, ax = plt.subplots(3, 1, figsize=(13, 8), sharex=True)
        ax[0].plot(t, d["L"], lw=1, label="sol motor")
        ax[0].plot(t, d["R"], lw=1, label="sağ motor")
        ax[1].plot(t, d["u"], c="#555", label="gerçek")
        ax[2].plot(t, d["r"], c="#555", label="gerçek")
        first = True
        for s, e in windows(d, 400, 400):
            u, r = simulate(d, p, k, lag, s, e)
            ax[1].plot(t[s:e], u, c="#19a974", lw=1.6, label="model" if first else None)
            ax[2].plot(t[s:e], r, c="#19a974", lw=1.6, label="model" if first else None)
            first = False
        for x, lab in zip(ax, ("komut", "u [m/s]", "r [rad/s]")):
            x.set_ylabel(lab)
            x.grid(alpha=0.3)
            x.legend(loc="upper right", fontsize=9)
        ax[0].set_title(f"Model doğrulama — {d['name']}")
        plt.tight_layout()
        plt.savefig(a.plot, dpi=90)
        print(f"Grafik: {a.plot}")


if __name__ == "__main__":
    main()
