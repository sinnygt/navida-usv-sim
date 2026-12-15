#!/usr/bin/env python3
"""export_run_for_paper.py - one finished run -> small export for the paper (paper_export.zip)."""
import argparse, json, math, os, shutil, sys, zipfile
from pathlib import Path
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import analyze_run as A
ZED_T = np.array([0.55, 0.06, 0.82])

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("run"); ap.add_argument("--course", required=True); a = ap.parse_args()
    R = Path(a.run).expanduser(); out = R / "paper_export"; shutil.rmtree(out, ignore_errors=True); out.mkdir()
    course = json.load(open(a.course)); TB = np.array([(b["x"], b["y"]) for b in course["buoys"]])
    bag = A.Bag(R); res = {"run": R.name}
    gt = A.read_odom(bag, "/sim/ground_truth/odom")
    st = [(float(bag.sim_time([tb])[0]), m.nav2_state) for tb, m in bag.iter("/mission_status")]
    t0 = [s for s, v in st if v == 1][0]; t1 = ([s for s, v in st if v == 2 and s > t0] or [gt["t"][-1]])[0]
    res["t0"], res["t1"] = t0, t1
    sel = (gt["t"] >= t0 - 5) & (gt["t"] <= t1 + 5)
    np.savetxt(out / "track.csv", np.c_[gt["t"][sel] - t0, gt["x"][sel], gt["y"][sel], gt["yaw"][sel], gt["u"][sel], gt["r"][sel]],
               delimiter=",", header="t,x,y,yaw,u,r", comments="", fmt="%.4f")
    rates = {}
    for top in ["/cmd_vel", "/gnc/surge_force", "/plan", "/odom", "/ap/joy", "/gnc/ap_joy_auto", "/buoy_mapper_node/buoys"]:
        if top in bag.reader.topics:
            ts = np.array(bag.sim_time([t for t, _ in bag.iter(top)])); ts = ts[(ts >= t0) & (ts <= t1)]
            rates[top] = len(ts) / (t1 - t0)
    res["rates_hz"] = rates
    plans = [(A.stamp(m.header), np.array([(p.pose.position.x, p.pose.position.y) for p in m.poses])) for _, m in bag.iter("/plan")]
    plans = [p for p in plans if len(p[1]) >= 2]; pt = np.array([p[0] for p in plans])
    s2 = (gt["t"] >= t0) & (gt["t"] <= t1); Tg = np.arange(t0, t1, 0.1)
    Xg = np.interp(Tg, gt["t"][s2], gt["x"][s2]); Yg = np.interp(Tg, gt["t"][s2], gt["y"][s2]); Ug = np.interp(Tg, gt["t"][s2], gt["u"][s2])
    e = []
    for t, x, y, u in zip(Tg, Xg, Yg, Ug):
        k = np.searchsorted(pt, t) - 1
        if k < 0 or u <= 0.05: continue
        P = plans[k][1]; d = P[1:] - P[:-1]; L2 = (d ** 2).sum(1); L2[L2 == 0] = 1e-9
        s = np.clip(((x - P[:-1, 0]) * d[:, 0] + (y - P[:-1, 1]) * d[:, 1]) / L2, 0, 1)
        qx = P[:-1, 0] + s * d[:, 0]; qy = P[:-1, 1] + s * d[:, 1]; dist = np.hypot(x - qx, y - qy); j = dist.argmin()
        segL = np.sqrt(L2); rem = (1 - s[j]) * segL[j] + segL[j + 1:].sum()
        if rem < 3.0: continue
        cr = d[j, 0] * (y - P[j, 1]) - d[j, 1] * (x - P[j, 0]); e.append(math.copysign(dist[j], cr))
    e = np.array(e); ae = np.abs(e); np.save(out / "planxte.npy", e)
    res["plan_xte"] = dict(n=len(e), median_abs=float(np.median(ae)), p95=float(np.percentile(ae, 95)), max=float(ae.max()),
                           within05=float(np.mean(ae < 0.5)), frac_starboard=float(np.mean(e < 0)))
    res["n_plans"] = int(((pt >= t0) & (pt <= t1)).sum())
    tc, cmd = A.read_scalar_series(bag, "/cmd_vel", lambda m: (m.linear.x, m.angular.z))
    w = (tc >= t0) & (tc <= t1); tc = tc[w]; cmd = cmd[w]; ug = np.interp(tc, gt["t"], gt["u"])
    res["cruise_u_median"] = float(np.median(ug[cmd[:, 0] >= 0.45])); res["pivot_frac"] = float(np.mean(cmd[:, 0] < 0.05))
    res["u_during_pivot"] = float(np.mean(ug[cmd[:, 0] < 0.05])); piv_t = tc[cmd[:, 0] < 0.05]
    if "/sim/debug/actuation" in bag.reader.topics:
        act = [(bag.sim_time([t])[0], np.array(m.data)) for t, m in bag.iter("/sim/debug/actuation")]
        ta = np.array([x[0] for x in act]); AA = np.array([x[1] for x in act]); k = np.clip(np.searchsorted(ta, piv_t), 0, len(ta) - 1)
        res["applied_X_pivot_mean"] = float(AA[k, 8].mean()) if len(k) else None
    if "/gnc/alloc_debug" in bag.reader.topics:
        res["alloc_modes"] = sorted({float(m.data[0]) for _, m in bag.iter("/gnc/alloc_debug")})
    yaw_u = np.unwrap(gt["yaw"]); cerr = []
    if "/depth_fusion_node/tracked_objects" in bag.reader.topics:
        for _, m in bag.iter("/depth_fusion_node/tracked_objects"):
            t = A.stamp(m.header)
            if t < t0 or t > t1: continue
            bx = np.interp(t, gt["t"], gt["x"]); by = np.interp(t, gt["t"], gt["y"]); yw = np.interp(t, gt["t"], yaw_u)
            c, s_ = math.cos(yw), math.sin(yw); cx = bx + c * ZED_T[0] - s_ * ZED_T[1]; cy = by + s_ * ZED_T[0] + c * ZED_T[1]
            for o in m.objects:
                if not o.depth_valid: continue
                fx, lx = o.position.z, -o.position.x; wx = cx + c * fx - s_ * lx; wy = cy + s_ * fx + c * lx
                dd = np.hypot(TB[:, 0] - wx, TB[:, 1] - wy); j = dd.argmin()
                if dd[j] < 1.5:
                    rx, ry = TB[j, 0] - cx, TB[j, 1] - cy; tf = c * rx + s_ * ry; cerr.append((tf, fx, fx - tf))
    cerr = np.array(cerr); np.save(out / "camerr.npy", cerr)
    if len(cerr): res["cam_err"] = dict(n=len(cerr), median=float(np.median(cerr[:, 2])), median_rel=float(np.median(cerr[:, 2] / cerr[:, 0])))
    lerr = []
    for _, m in bag.iter("/buoys/tracked_poses"):
        t = A.stamp(m.header)
        if t0 <= t <= t1:
            for p in m.poses:
                dd = np.hypot(TB[:, 0] - p.position.x, TB[:, 1] - p.position.y); j = dd.argmin()
                if dd[j] < 1.5: lerr.append(dd[j])
    res["lidar_det_err_median"] = float(np.median(lerr)) if lerr else None
    cm = {}
    for top, key in (("/global_costmap/costmap", "g"), ("/local_costmap/costmap", "l")):
        msgs = [(A.stamp(c.header), c) for _, c in bag.iter(top)]; msgs = [(t, c) for t, c in msgs if t0 <= t <= t1]
        for n, i in enumerate([i for i in range(len(msgs)) if i % max(1, len(msgs) // 40) == 0]):
            t, c = msgs[i]; G = np.asarray(c.data, np.int8).reshape(c.info.height, c.info.width)
            ox, oy, rr = c.info.origin.position.x, c.info.origin.position.y, c.info.resolution
            i0 = max(0, int((2 - oy) / rr)); i1 = min(G.shape[0], int((22 - oy) / rr)); j0 = max(0, int((50 - ox) / rr)); j1 = min(G.shape[1], int((75 - ox) / rr))
            if i1 <= i0 or j1 <= j0: continue
            cm[f"{key}{n:03d}"] = G[i0:i1, j0:j1]; cm[f"{key}{n:03d}_meta"] = np.array([t - t0, ox + j0 * rr, oy + i0 * rr, rr])
    np.savez_compressed(out / "costmaps.npz", **cm)
    if (R / "analysis" / "metrics.json").exists(): res["metrics"] = json.load(open(R / "analysis" / "metrics.json"))
    for f in ("gates.csv", "buoys.csv"):
        if (R / "analysis" / f).exists(): shutil.copy(R / "analysis" / f, out / f)
    if (R / "run_config").exists(): shutil.copytree(R / "run_config", out / "run_config")
    json.dump(res, open(out / "stats.json", "w"), indent=1, default=float)
    zp = R / "paper_export.zip"
    with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED) as z:
        for f in out.rglob("*"):
            if f.is_file(): z.write(f, f.relative_to(R))
    print(json.dumps({k: res[k] for k in ("rates_hz", "plan_xte", "n_plans", "pivot_frac", "u_during_pivot") if k in res}, indent=1, default=float))
    print("->", zp, f"{zp.stat().st_size / 1e6:.1f} MB")

if __name__ == "__main__":
    main()
