#!/usr/bin/env python3
"""
export_ctrl.py - control chain signals of one run for the path-following diagnosis.

  python3 analysis/export_ctrl.py ~/usv_bags/<run>
  -> <run>/ctrl_export.zip  (ctrl.npz: gt, cmd, gnc, alloc, act, plans; bt.csv; run_config)

Uses the reader of analyze_run.py. Times are sim time [s].
"""
import csv
import sys
import zipfile
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import analyze_run as A  # noqa: E402


def series(bag, topic, fn):
    if not bag.has(topic):
        print(f"  yok: {topic}")
        return np.zeros((0, 2))
    tb, rows = [], []
    for t, m in bag.iter(topic):
        try:
            v = fn(m)
        except Exception:  # noqa: BLE001
            continue
        tb.append(t)
        rows.append(v)
    if not rows:
        return np.zeros((0, 2))
    ts = bag.sim_time(np.array(tb))
    return np.column_stack([ts, np.array(rows, float).reshape(len(rows), -1)])


def main():
    R = Path(sys.argv[1]).expanduser().resolve()
    bag = A.Bag(R)
    try:   # nav2_msgs is not in msg_defs; Humble definition
        from rosbags.typesys import get_types_from_msg
        bag.ts.register(get_types_from_msg(
            "builtin_interfaces/Time timestamp\nstring node_name\nstring previous_status\nstring current_status",
            "nav2_msgs/msg/BehaviorTreeStatusChange"))
        bag.ts.register(get_types_from_msg(
            "builtin_interfaces/Time timestamp\nnav2_msgs/BehaviorTreeStatusChange[] event_log",
            "nav2_msgs/msg/BehaviorTreeLog"))
        bag.reader.close()
        bag.reader = A.AnyReader([R / "bag" if (R / "bag").is_dir() else R], default_typestore=bag.ts)
        bag.reader.open()
    except Exception as e:  # noqa: BLE001
        print(f"  nav2_msgs kaydı: {e}")
    out = {}
    gt = A.read_odom(bag, "/sim/ground_truth/odom")
    out["gt"] = (np.column_stack([gt[k] for k in ("t", "x", "y", "yaw", "u", "v", "r")])
                 if gt is not None else np.zeros((0, 7)))                        # t x y yaw u v r
    out["cmd"] = series(bag, "/cmd_vel", lambda m: (m.linear.x, m.angular.z))   # t u_ref e_psi
    out["surge"] = series(bag, "/gnc/surge_force", lambda m: (m.data,))
    out["yawm"] = series(bag, "/gnc/yaw_moment", lambda m: (m.data,))
    out["alloc"] = series(bag, "/gnc/alloc_debug", lambda m: tuple(m.data))
    out["act"] = series(bag, "/sim/debug/actuation", lambda m: tuple(m.data))
    out["joy"] = series(bag, "/gnc/ap_joy_auto", lambda m: tuple(m.axes[:4]))

    # plans: time + downsampled points (every 2nd pose, max 60)
    pt, pts = [], []
    if bag.has("/plan"):
        for t, m in bag.iter("/plan"):
            p = np.array([(q.pose.position.x, q.pose.position.y) for q in m.poses], float)
            if len(p) == 0:
                continue
            p = p[::2][:60]
            pt.append(bag.sim_time(np.array([t]))[0])
            pts.append(np.pad(p, ((0, 60 - len(p)), (0, 0)), constant_values=np.nan))
    out["plan_t"] = np.array(pt)
    out["plan_xy"] = np.array(pts) if pts else np.zeros((0, 60, 2))

    exp = R / "ctrl_export"
    exp.mkdir(exist_ok=True)
    np.savez_compressed(exp / "ctrl.npz", **out)

    # behaviour tree transitions
    n_bt = 0
    with open(exp / "bt.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["t", "node", "prev", "cur"])
        if bag.has("/behavior_tree_log"):
            for _, m in bag.iter("/behavior_tree_log"):
                for e in m.event_log:
                    ts = e.timestamp.sec + e.timestamp.nanosec * 1e-9
                    w.writerow([f"{ts:.3f}", e.node_name, e.previous_status, e.current_status])
                    n_bt += 1
        else:
            print("  yok: /behavior_tree_log")

    zp = R / "ctrl_export.zip"
    with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED) as z:
        for f in exp.iterdir():
            z.write(f, f"ctrl_export/{f.name}")
        rc = R / "run_config"
        if rc.is_dir():
            for f in rc.iterdir():
                z.write(f, f"ctrl_export/run_config/{f.name}")
    for k, v in out.items():
        print(f"  {k:8s} {np.shape(v)}")
    print(f"  bt geçiş: {n_bt}")
    print(f"-> {zp} {zp.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
