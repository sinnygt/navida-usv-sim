#!/usr/bin/env python3
"""
identify_v2.py - surge ve yaw modelini BİRDEN FAZLA saha kaydından, yalnız AUTO bölümlerinden, batarya
voltajıyla birlikte tanımlar.

Model (gövde, 20 Hz):
    u' = a_u * g(V) * (f(L) + f(R)) - b_u * u - c_u * |u| u + d_k        d_k: kayda özgü sabit (akıntı/rüzgar)
    r' = a_r * g(V) * (f(R) - f(L)) - b_r * r - c_r * |r| r
    f(x) = x (x >= 0), k_rev * x (x < 0);   g(V) = (V / V0)^p,  V0 = 18.5 V
L, R: /gnc/ap_joy_auto eksenleri (ArduPilot'a giden itici komutu, [-1, 1]). Kayıtlar arasında eksen işareti
değişmiş (allocator invert_left/right); her kayıt için ileri yön, AUTO'da ileri giderken işaretten bulunur.
Yöntem: 10 s açık çevrim pencereler (5 s kaydırmalı), benzetim hatası en küçük kareler (scipy least_squares).
Doğrulama: bir kaydı dışarıda bırakarak (leave-one-out) 20 s pencereler.

    python3 sysid/identify_v2.py ~/Documents/bags --runs otonom_test,otonom_test2,usv_lidar_otonom,duvarli_plan,duvarli_plan_r100,nav_plan --plot out.png
"""
import argparse
import csv
import json
import os
import sys

import numpy as np
from scipy.optimize import least_squares

FS = 20.0
V0 = 18.5
# (ax0, ax2) işaretleri: L = s0*axes[0], R = s2*axes[2]
SIGNS = {
    # Ağustos 2026 başı (otonom_test*, usv_lidar_otonom): L = axes[0], R = -axes[2]
    "otonom_test": (1, -1), "otonom_test2": (1, -1), "usv_lidar_otonom": (1, -1),
    # nav_plan ve duvarli_plan* oturumları: iki itici de ters (allocator invert ayarı değişmiş)
    "duvarli_plan": (-1, 1), "duvarli_plan_r100": (-1, 1), "nav_plan": (-1, 1),
}


def jl(path, f):
    t, v = [], []
    if not os.path.exists(path):
        return np.array([]), []
    for line in open(path):
        try:
            d = json.loads(line.replace("NaN", "null"))
        except ValueError:
            continue
        t.append(d["t"]); v.append(f(d["msg"]))
    return np.array(t), v


def load(root, name, settle=1.0):
    d = os.path.join(root, name + "_export")
    tj, ax = jl(os.path.join(d, "gnc__ap_joy_auto.jsonl"), lambda m: [np.nan if a is None else a for a in m["axes"]])
    j = np.nan_to_num(np.array(ax, float))
    tm, mv = jl(os.path.join(d, "gnc__control_mode.jsonl"), lambda m: m["data"])
    tb, bv = jl(os.path.join(d, "ap__battery.jsonl"), lambda m: m["voltage"])
    rows = list(csv.DictReader(open(os.path.join(d, "odom.csv"))))
    to = np.array([float(r["t_recv"]) for r in rows])
    vx = np.array([float(r["vx"]) for r in rows]); wz = np.array([float(r["wz"]) for r in rows])
    t = np.arange(max(tj[0], to[0]) + 1, min(tj[-1], to[-1]) - 1, 1 / FS)
    a0 = np.interp(t, tj, j[:, 0]); a2 = np.interp(t, tj, j[:, 2])
    u = np.interp(t, to, vx); r = np.interp(t, to, wz)
    V = np.interp(t, tb, np.array(bv, float)) if len(tb) else np.full(t.shape, V0)
    auto = np.zeros(t.shape, bool)
    for i, (tt, m) in enumerate(zip(tm, mv)):
        te = tm[i + 1] if i + 1 < len(tm) else 1e18
        if m == "AUTO":
            auto |= (t >= tt + settle) & (t < te)
    # Eksen işaretleri kayda göre değişti (allocator invert_left/right ayarı sahada değiştirildi). Dört işaret
    # kombinasyonunun açık çevrim surge uyumu karşılaştırılarak belirlendi (sysid/README); bilinmeyen kayıt
    # için --signs ile verilir, verilmezse ilk kombinasyon (+1, -1) kullanılır.
    s0, s2 = SIGNS.get(name, (1, -1))
    L, R = s0 * a0, s2 * a2
    # sol/sağ ataması: yaw hızı (R - L) ile pozitif ilişkili olmalı (usv_lidar_otonom'da kanallar yer değiştirmiş)
    m = auto & (np.abs(R - L) > 0.3)
    if m.any() and np.corrcoef((R - L)[m], r[m])[0, 1] < 0:
        L, R = R, L
    return dict(name=name, a0=a0, a2=a2, t=t, L=L, R=R, u=u, r=r, V=V, auto=auto, signs=(s0, s2))


def windows(D, length, step):
    out = []
    n, s = int(length * FS), int(step * FS)
    idx = np.flatnonzero(np.diff(np.r_[0, D["auto"].astype(int), 0]))
    for a, b in zip(idx[::2], idx[1::2]):
        for k in range(a, b - n, s):
            out.append((k, k + n))
    return out


def f(x, krev):
    return np.where(x >= 0, x, krev * x)


def simulate(p, D, k0, k1, krev, vexp, dk):
    au, bu, cu, ar, br, cr = p
    L, R, V = D["L"][k0:k1], D["R"][k0:k1], D["V"][k0:k1]
    g = (np.clip(V, 10, 30) / V0) ** vexp
    u, r = D["u"][k0], D["r"][k0]
    U, Rr = np.empty(k1 - k0), np.empty(k1 - k0)
    dt = 1 / FS
    fl, fr = f(L, krev), f(R, krev)
    for i in range(k1 - k0):
        U[i], Rr[i] = u, r
        du = au * g[i] * (fl[i] + fr[i]) - bu * u - cu * abs(u) * u + dk
        dr = ar * g[i] * (fr[i] - fl[i]) - br * r - cr * abs(r) * r
        u += du * dt; r += dr * dt
    return U, Rr


def fit(data, krev, vexp, bias=True):
    wins = [(D, w) for D in data for w in windows(D, 10, 5)]
    names = [D["name"] for D in data]

    def res(x):
        p = x[:6]; dks = x[6:] if bias else np.zeros(len(data))
        out = []
        for D, (k0, k1) in wins:
            U, Rr = simulate(p, D, k0, k1, krev, vexp, dks[names.index(D["name"])])
            out.append(U - D["u"][k0:k1]); out.append(0.5 * (Rr - D["r"][k0:k1]))
        return np.concatenate(out)
    x0 = np.r_[0.3, 0.0, 0.33, 0.5, 1.7, 2.0, np.zeros(len(data) if bias else 0)]
    lb = np.r_[0.01, 0, 0, 0.01, 0, 0, -0.3 * np.ones(len(data) if bias else 0)]
    ub = np.r_[3, 5, 5, 5, 10, 10, 0.3 * np.ones(len(data) if bias else 0)]
    r = least_squares(res, x0, bounds=(lb, ub), x_scale="jac")
    rms = np.sqrt(np.mean(r.fun ** 2))
    return r.x, rms, len(wins)


def evaluate(p, D, krev, vexp, dk=0.0, length=20):
    eu, er = [], []
    for k0, k1 in windows(D, length, 10):
        U, Rr = simulate(p, D, k0, k1, krev, vexp, dk)
        eu.append(U - D["u"][k0:k1]); er.append(Rr - D["r"][k0:k1])
    if not eu:
        return np.nan, np.nan, 0
    return np.sqrt(np.mean(np.concatenate(eu) ** 2)), np.sqrt(np.mean(np.concatenate(er) ** 2)), len(eu)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root")
    ap.add_argument("--runs", required=True)
    ap.add_argument("--plot", default="")
    ap.add_argument("--out", default="identify_v2.json")
    a = ap.parse_args()
    data = [load(a.root, n) for n in a.runs.split(",")]
    for D in data:
        print(f"{D['name']}: AUTO {D['auto'].sum() / FS:.0f} s, V {D['V'][D['auto']].min():.1f}-{D['V'][D['auto']].max():.1f}, "
              f"eksen işaretleri {D['signs']}")
    data = [D for D in data if D["auto"].sum() > 10 * FS]
    best = None
    for krev in (0.3, 0.4, 0.5):
        for vexp in (0.0, 1.0, 2.0):
            x, rms, nw = fit(data, krev, vexp)
            print(f"  k_rev {krev}  V^{vexp}:  eğitim RMS {rms:.4f}  ({nw} pencere)")
            if best is None or rms < best[2]:
                best = (krev, vexp, rms, x)
    krev, vexp, rms, x = best
    p = x[:6]
    print(f"\nEN İYİ: k_rev {krev}, g(V)=(V/{V0})^{vexp}")
    print("  u' = %.3f g (fL+fR) - %.3f u - %.3f |u|u + d_k" % tuple(p[:3]))
    print("  r' = %.3f g (fR-fL) - %.3f r - %.3f |r|r" % tuple(p[3:]))
    print("  kayıt sabitleri d_k [m/s^2]:", {D["name"]: round(float(d), 3) for D, d in zip(data, x[6:])})
    # leave-one-out
    print("\nLeave-one-out doğrulama (20 s pencere, d_k = 0):")
    loo = {}
    for i, D in enumerate(data):
        rest = data[:i] + data[i + 1:]
        xr, _, _ = fit(rest, krev, vexp)
        eu, er, n = evaluate(xr[:6], D, krev, vexp)
        eo_u, eo_r, _ = evaluate(np.array([0.323, 0, 0.335, 0.488, 1.754, 2.062]), D, 0.4, 0.0)
        loo[D["name"]] = dict(new_u=eu, new_r=er, old_u=eo_u, old_r=eo_r, n=n)
        print(f"  {D['name']:18s} u RMSE {eu:.3f} (eski model {eo_u:.3f})   r RMSE {er:.3f} (eski {eo_r:.3f})   {n} pencere")
    json.dump(dict(k_rev=krev, v_exp=vexp, V0=V0, params=dict(zip(["a_u", "b_u", "c_u", "a_r", "b_r", "c_r"], map(float, p))),
                   d_k={D["name"]: float(d) for D, d in zip(data, x[6:])}, train_rms=float(rms), loo=loo,
                   runs=[D["name"] for D in data]), open(a.out, "w"), indent=1)
    if a.plot:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, axs = plt.subplots(len(data), 1, figsize=(7.2, 1.7 * len(data)))
        for ax, D in zip(np.atleast_1d(axs), data):
            ws = windows(D, 20, 20)
            for k0, k1 in ws:
                U, _ = simulate(p, D, k0, k1, krev, vexp, 0.0)
                Uo, _ = simulate(np.array([0.323, 0, 0.335, 0.488, 1.754, 2.062]), D, k0, k1, 0.4, 0.0, 0.0)
                tt = D["t"][k0:k1] - D["t"][0]
                ax.plot(tt, D["u"][k0:k1], c="k", lw=0.9)
                ax.plot(tt, U, c="#2ca02c", lw=0.9)
                ax.plot(tt, Uo, c="#d62728", lw=0.7, ls="--")
            ax.set_title(f"{D['name']}: field (black), free re-fit (green), sim model (red dashed); 20 s open-loop windows", fontsize=6.5)
            ax.set_ylabel("u [m/s]", fontsize=7)
        fig.tight_layout(); fig.savefig(a.plot, dpi=160)


if __name__ == "__main__":
    sys.exit(main())
