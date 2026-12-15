#!/usr/bin/env python3
"""
isolated_tests.py - isolated actuation tests (plan items 9.1-9.12) for the allocation modes.

Two back-ends run exactly the same test scripts and controller emulation:

  --backend ros    PC, against Isaac Sim (run with --course none). Needs the bridge
                   (run_bridge_jetson.sh) and NOT the Jetson stack: this script publishes
                   /gnc/surge_force and /gnc/yaw_moment itself and starts
                   jetson/overlay/alloc_overlay_node.py (one per mode) which publishes /ap/joy.
                   Logs ground truth (/sim/ground_truth/odom), applied thrust (/sim/debug/actuation)
                   and allocation debug (/gnc/alloc_debug).
  --backend model  no ROS: same usv_physics.USVDynamics wrench integrated as a 6-DOF rigid body
                   in Python. A PREVIEW of the physics model, not an Isaac Sim result.

Heading/speed control in tests 8-10 and 12 is an EMULATION of heading_speed_node with the gains
of gnc_params.yaml (P+D heading, P+I speed, same limits and speed schedule); it is not the node.

Output: <out>/<backend>_<tests>.csv (one row per sample) + metrics with analyze_isolated.py
Usage:
  python3 tests/isolated_tests.py --backend model --out ~/usv_bags/isolated
  python3 tests/isolated_tests.py --backend ros   --out ~/usv_bags/isolated --tests 5,6,7,8,10
"""
import argparse
import csv
import math
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "jetson", "overlay"))
import alloc_modes  # noqa: E402

MODES = alloc_modes.MODES
# gnc_params.yaml (field configuration)
KP_H, KD_H, TN_MAX = 200.0, 15.0, 150.0
KP_U, KI_U, TX_MAX = 50.0, 5.0, 200.0
U_CRUISE, E1, E2 = 0.5, 0.20, 0.60
ALLOC_PARAMS = dict(B=0.4, f_max=100.0, t_fwd=8.1, t_rev=3.2)


def wrap(a):
    return (a + math.pi) % (2 * math.pi) - math.pi


def clip(v, a):
    return max(-a, min(a, v))


def speed_schedule(e):
    e = abs(e)
    if e <= E1:
        return U_CRUISE
    if e >= E2:
        return 0.0
    return U_CRUISE * (E2 - e) / (E2 - E1)


class Emu:
    """heading_speed_node emulation: tau_n = Kp e - Kd r ; tau_x = Kp (u_d-u) + Ki int."""

    def __init__(self):
        self.i_u = 0.0

    def step(self, e_psi, r, u_d, u, dt):
        tn = clip(KP_H * e_psi - KD_H * r, TN_MAX)
        err = u_d - u
        self.i_u = clip(self.i_u + err * dt, TX_MAX / KI_U)
        tx = clip(KP_U * err + KI_U * self.i_u, TX_MAX)
        return tx, tn


# ------------------------------------------------------------------------------- test scripts
# each test: list of phases; phase = dict(name, dur, kind, ...); kinds:
#   cmd  : direct thruster commands cL, cR (bypasses the allocator)
#   tau  : constant virtual tau_x, tau_n
#   accel: tau_x = +100 until u >= u_target (max dur)
#   brake: emulated speed loop with u_d = 0, tau_n = 0
#   turn : emulated heading + speed loop to heading psi0 + dpsi (with the speed schedule)
#   line : LOS on the line through the phase start along the start heading, cruise speed
TESTS = {
    1: ("left thruster forward", [dict(name="run", dur=6, kind="cmd", cL=1.0, cR=0.0)]),
    2: ("left thruster reverse", [dict(name="run", dur=6, kind="cmd", cL=-1.0, cR=0.0)]),
    3: ("right thruster forward", [dict(name="run", dur=6, kind="cmd", cL=0.0, cR=1.0)]),
    4: ("right thruster reverse", [dict(name="run", dur=6, kind="cmd", cL=0.0, cR=-1.0)]),
    5: ("pure surge", [dict(name="run", dur=15, kind="tau", tx=100.0, tn=0.0)]),
    6: ("pure yaw from rest", [dict(name="run", dur=8, kind="tau", tx=0.0, tn=150.0)]),
    7: ("active braking from 0.5 m/s", [dict(name="accel", dur=25, kind="accel", u=0.5),
                                         dict(name="brake", dur=12, kind="brake")]),
    8: ("90 deg turn while moving (port)", [dict(name="accel", dur=25, kind="accel", u=0.5),
                                             dict(name="turn", dur=20, kind="turn", dpsi=90.0)]),
    9: ("180 deg turn while moving (port)", [dict(name="accel", dur=25, kind="accel", u=0.5),
                                              dict(name="turn", dur=25, kind="turn", dpsi=179.0)]),
    10: ("90 deg turn while moving (starboard)", [dict(name="accel", dur=25, kind="accel", u=0.5),
                                                   dict(name="turn", dur=20, kind="turn", dpsi=-90.0)]),
    11: ("saturation, max surge and yaw", [dict(name="run", dur=8, kind="tau", tx=200.0, tn=150.0)]),
    12: ("straight line tracking", [dict(name="accel", dur=25, kind="accel", u=0.5),
                                     dict(name="line", dur=25, kind="line")]),
}
MODE_FREE = {1, 2, 3, 4}          # direct thruster tests: run once, mode irrelevant


# ------------------------------------------------------------------------------- back-ends
class ModelPlant:
    """usv_physics wrench + 6-DOF rigid body (semi-implicit Euler, 120 Hz). Preview only."""

    def __init__(self, hs=0.10, tp=2.2, wave_dir=20.0, seed=1):
        import numpy as np
        import usv_physics as U
        self.np, self.U = np, U
        self.P = U.NavidaCatParams()
        self.dyn = U.USVDynamics(self.P, U.WaveField(hs=hs, tp=tp, direction_deg=wave_dir, seed=seed)
                                 if hs > 0 else U.WaveField(hs=0.0))
        self.dt = 1.0 / 120.0
        self.t = 0.0
        self.pos = np.array([0.0, 0.0, 0.0])
        self.q = np.array([1.0, 0.0, 0.0, 0.0])
        self.v = np.zeros(3)
        self.w = np.zeros(3)
        self.I = np.array(self.P.inertia)
        self.cmd = (0.0, 0.0)
        self._settle_heave()

    def _settle_heave(self):
        for _ in range(int(10 / self.dt)):
            self._step((0.0, 0.0), damp=True)
        self.t = 0.0
        self.pos[:2] = 0.0
        self.v[:] = 0.0
        self.w[:] = 0.0

    def _step(self, cmd, damp=False):
        np, U = self.np, self.U
        F, T = self.dyn.compute_wrench(self.pos, self.q, self.v, self.w, self.t, cmd, self.dt)
        F = F + np.array([0.0, 0.0, -9.81 * self.P.mass])
        R = U.quat_wxyz_to_rot(self.q)
        wb = R.T @ self.w
        Tb = R.T @ T
        dwb = (Tb - np.cross(wb, self.I * wb)) / self.I
        self.v = self.v + F / self.P.mass * self.dt
        wb = wb + dwb * self.dt
        if damp:
            self.v[:2] *= 0.98
            wb *= 0.98
        self.w = R @ wb
        self.pos = self.pos + self.v * self.dt
        w0, w1, w2 = wb
        qw, qx, qy, qz = self.q
        dq = 0.5 * np.array([-qx * w0 - qy * w1 - qz * w2, qw * w0 + qy * w2 - qz * w1,
                             qw * w1 - qx * w2 + qz * w0, qw * w2 + qx * w1 - qy * w0])
        self.q = self.q + dq * self.dt
        self.q /= np.linalg.norm(self.q)
        self.t += self.dt

    def state(self):
        np, U = self.np, self.U
        R = U.quat_wxyz_to_rot(self.q)
        vb = R.T @ self.v
        wb = R.T @ self.w
        yaw = math.atan2(R[1, 0], R[0, 0])
        L_ = self.dyn.last
        act = dict(T_L=L_["thrust"][0], T_R=L_["thrust"][1], X_thr=L_["X_thr"], N_thr=L_["N_thr"],
                   X_damp=L_["X_damp"], N_damp=L_["N_damp"], motor_L=self.dyn.motor[0],
                   motor_R=self.dyn.motor[1])
        return dict(t=self.t, x=self.pos[0], y=self.pos[1], yaw=yaw, u=vb[0], v=vb[1], r=wb[2]), act

    def advance(self, cL, cR, horizon):
        """apply (cL, cR) for `horizon` seconds; returns list of (state, act)."""
        out = []
        n = max(1, int(round(horizon / self.dt)))
        for _ in range(n):
            self._step((cL, cR))
            out.append(self.state())
        return out


class RosPlant:
    """Isaac Sim through the bridge. Commands go through the real overlay allocator node."""

    def __init__(self, gnc):
        import rclpy
        from rclpy.node import Node
        from nav_msgs.msg import Odometry
        from sensor_msgs.msg import Joy
        from std_msgs.msg import Float64, Float64MultiArray
        self.rclpy = rclpy
        rclpy.init()
        self.node = Node("isolated_tests")
        self.node.set_parameters([rclpy.parameter.Parameter("use_sim_time", value=True)])
        self.Float64, self.Joy = Float64, Joy
        self.p_tx = self.node.create_publisher(Float64, "/gnc/surge_force", 10)
        self.p_tn = self.node.create_publisher(Float64, "/gnc/yaw_moment", 10)
        self.p_joy = self.node.create_publisher(Joy, "/ap/joy", 10)
        self.st, self.act, self.dbg = None, None, None
        self.buf = []
        self.node.create_subscription(Odometry, "/sim/ground_truth/odom", self._odom, 50)
        self.node.create_subscription(Float64MultiArray, "/sim/debug/actuation", self._act, 200)
        self.node.create_subscription(Float64MultiArray, "/gnc/alloc_debug", self._dbg, 50)
        self.gnc = gnc
        self.proc = None
        self.inv_l = gnc.get("invert_left", True)

    def _odom(self, m):
        q = m.pose.pose.orientation
        yaw = math.atan2(2 * (q.w * q.z + q.x * q.y), 1 - 2 * (q.y * q.y + q.z * q.z))
        self.st = dict(t=m.header.stamp.sec + 1e-9 * m.header.stamp.nanosec, x=m.pose.pose.position.x,
                       y=m.pose.pose.position.y, yaw=yaw, u=m.twist.twist.linear.x,
                       v=m.twist.twist.linear.y, r=m.twist.twist.angular.z)

    def _act(self, m):
        d = m.data
        f = ("t", "dt") + tuple(m.layout.dim[0].label.split(",")[2:]) if m.layout.dim else None
        self.act = dict(zip(f, d)) if f else None
        if self.st is not None and self.act is not None:
            self.buf.append((dict(self.st), dict(self.act)))

    def _dbg(self, m):
        self.dbg = list(m.data)

    def start_alloc(self, mode):
        self.stop_alloc()
        if mode is None:
            return
        args = [sys.executable, os.path.join(ROOT, "jetson", "overlay", "alloc_overlay_node.py"),
                "--ros-args", "-r", "__node:=thrust_allocator_node", "-p", "use_sim_time:=true",
                "-p", f"allocation_mode:={mode}", "-p", "publish_cmd:=true"]
        for k, v in self.gnc.items():
            args += ["-p", f"{k}:={str(v).lower() if isinstance(v, bool) else v}"]
        self.proc = subprocess.Popen(args)
        time.sleep(3.0)

    def stop_alloc(self):
        if self.proc is not None:
            self.proc.terminate()
            self.proc.wait(timeout=5)
            self.proc = None

    def spin_for(self, wall):
        end = time.monotonic() + wall
        while time.monotonic() < end:
            self.rclpy.spin_once(self.node, timeout_sec=0.005)

    def send_tau(self, tx, tn):
        self.p_tx.publish(self.Float64(data=float(tx)))  # noqa
        self.p_tn.publish(self.Float64(data=float(tn)))

    def send_cmd(self, cL, cR):
        m = self.Joy()
        m.header.stamp = self.node.get_clock().now().to_msg()
        nan = float("nan")
        cL, cR = float(cL), float(cR)          # Joy.axes yalnız float kabul eder (int 0 reddedilir)
        m.axes = [-cL if self.inv_l else cL, nan, cR, nan]
        self.p_joy.publish(m)

    def close(self):
        self.stop_alloc()
        self.node.destroy_node()
        self.rclpy.try_shutdown()


# ------------------------------------------------------------------------------- runner
FIELDS = ["backend", "test", "mode", "phase", "t", "x", "y", "yaw", "u", "v", "r",
          "tau_x", "tau_n", "u_d", "e_psi", "c_L", "c_R", "T_L", "T_R", "X_thr", "N_thr",
          "X_damp", "N_damp", "X_d", "N_d", "X_model", "N_model", "sat"]


def run_model(tests, modes, out_csv, hs):
    w = csv.DictWriter(open(out_csv, "w", newline=""), FIELDS)
    w.writeheader()
    CTRL_DT = 0.05                                   # allocator publishes at 20 Hz
    for tid in tests:
        for mode in (["direct"] if tid in MODE_FREE else modes):
            plant = ModelPlant(hs=hs)
            al = alloc_modes.Allocator(mode if mode != "direct" else "baseline", **ALLOC_PARAMS)
            emu = Emu()
            st, _ = plant.state()
            for ph in TESTS[tid][1]:
                t0 = st["t"]
                psi0, x0, y0 = st["yaw"], st["x"], st["y"]
                while st["t"] - t0 < ph["dur"]:
                    tx = tn = 0.0
                    ud = e = float("nan")
                    if ph["kind"] == "cmd":
                        cL, cR, dbg = ph["cL"], ph["cR"], None
                    else:
                        if ph["kind"] == "tau":
                            tx, tn = ph["tx"], ph["tn"]
                        elif ph["kind"] == "accel":
                            if st["u"] >= ph["u"]:
                                break
                            tx, tn = 100.0, clip(KP_H * wrap(psi0 - st["yaw"]) - KD_H * st["r"], TN_MAX)
                        elif ph["kind"] == "brake":
                            ud = 0.0
                            tx, _ = emu.step(0.0, st["r"], 0.0, st["u"], CTRL_DT)
                        elif ph["kind"] == "turn":
                            e = wrap(psi0 + math.radians(ph["dpsi"]) - st["yaw"])
                            ud = speed_schedule(e)
                            tx, tn = emu.step(e, st["r"], ud, st["u"], CTRL_DT)
                        elif ph["kind"] == "line":
                            ye = -math.sin(psi0) * (st["x"] - x0) + math.cos(psi0) * (st["y"] - y0)
                            e = wrap(psi0 - math.atan2(ye, 1.0) - st["yaw"])
                            ud = speed_schedule(e)
                            tx, tn = emu.step(e, st["r"], ud, st["u"], CTRL_DT)
                        dbg = al.allocate(tx, tn)
                        cL, cR = dbg["c_L"], dbg["c_R"]
                    for s, a in plant.advance(cL, cR, CTRL_DT):
                        row = dict(backend="model", test=tid, mode=mode, phase=ph["name"], **s,
                                   tau_x=tx, tau_n=tn, u_d=ud, e_psi=e, c_L=cL, c_R=cR,
                                   T_L=a["T_L"], T_R=a["T_R"], X_thr=a["X_thr"], N_thr=a["N_thr"],
                                   X_damp=a["X_damp"], N_damp=a["N_damp"])
                        if dbg:
                            row.update(X_d=dbg["X_d"], N_d=dbg["N_d"], X_model=dbg["X"],
                                       N_model=dbg["N"], sat=dbg["sat"])
                        w.writerow(row)
                    st = s
            print(f"[model] test {tid:2d} {TESTS[tid][0]:<38s} {mode:<15s} done")


def run_ros(tests, modes, out_csv, gnc):
    plant = RosPlant(gnc)
    w = csv.DictWriter(open(out_csv, "w", newline=""), FIELDS)
    w.writeheader()
    try:
        plant.spin_for(2.0)
        if plant.st is None or plant.act is None:
            raise SystemExit("no /sim/ground_truth/odom or /sim/debug/actuation: bridge and updated usv_sim.py running?")
        for tid in tests:
            for mode in (["direct"] if tid in MODE_FREE else modes):
                plant.start_alloc(None if mode == "direct" else mode)
                emu = Emu()
                # settle: zero commands until still
                t_end = time.monotonic() + 40
                while time.monotonic() < t_end:
                    (plant.send_cmd(0, 0) if mode == "direct" else plant.send_tau(0, 0))
                    plant.spin_for(0.05)
                    if abs(plant.st["u"]) < 0.02 and abs(plant.st["r"]) < 0.01:
                        break
                st = plant.st
                for ph in TESTS[tid][1]:
                    t0, psi0, x0, y0 = st["t"], st["yaw"], st["x"], st["y"]
                    plant.buf.clear()
                    while plant.st["t"] - t0 < ph["dur"]:
                        st = plant.st
                        tx = tn = 0.0
                        ud = e = float("nan")
                        if ph["kind"] == "cmd":
                            plant.send_cmd(ph["cL"], ph["cR"])
                        else:
                            if ph["kind"] == "tau":
                                tx, tn = ph["tx"], ph["tn"]
                            elif ph["kind"] == "accel":
                                if st["u"] >= ph["u"]:
                                    break
                                tx, tn = 100.0, clip(KP_H * wrap(psi0 - st["yaw"]) - KD_H * st["r"], TN_MAX)
                            elif ph["kind"] == "brake":
                                ud = 0.0
                                tx, _ = emu.step(0.0, st["r"], 0.0, st["u"], 0.05)
                            elif ph["kind"] == "turn":
                                e = wrap(psi0 + math.radians(ph["dpsi"]) - st["yaw"])
                                ud = speed_schedule(e)
                                tx, tn = emu.step(e, st["r"], ud, st["u"], 0.05)
                            elif ph["kind"] == "line":
                                ye = -math.sin(psi0) * (st["x"] - x0) + math.cos(psi0) * (st["y"] - y0)
                                e = wrap(psi0 - math.atan2(ye, 1.0) - st["yaw"])
                                ud = speed_schedule(e)
                                tx, tn = emu.step(e, st["r"], ud, st["u"], 0.05)
                            plant.send_tau(tx, tn)
                        plant.spin_for(0.05)
                        dbg = plant.dbg
                        for s, a in plant.buf:
                            row = dict(backend="ros", test=tid, mode=mode, phase=ph["name"], **s,
                                       tau_x=tx, tau_n=tn, u_d=ud, e_psi=e,
                                       c_L=a.get("cmd_L"), c_R=a.get("cmd_R"), T_L=a.get("T_L"),
                                       T_R=a.get("T_R"), X_thr=a.get("X_thr"), N_thr=a.get("N_thr"),
                                       X_damp=a.get("X_damp"), N_damp=a.get("N_damp"))
                            if dbg and mode != "direct":
                                f = alloc_modes.DEBUG_FIELDS
                                row.update(X_d=dbg[f.index("X_d")], N_d=dbg[f.index("N_d")],
                                           X_model=dbg[f.index("X")], N_model=dbg[f.index("N")],
                                           sat=dbg[f.index("sat")])
                            w.writerow(row)
                        plant.buf.clear()
                    st = plant.st
                print(f"[ros] test {tid:2d} {TESTS[tid][0]:<38s} {mode:<15s} done")
    finally:
        for _ in range(10):
            plant.send_tau(0, 0)
            plant.send_cmd(0, 0)
        plant.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--backend", choices=["model", "ros"], required=True)
    ap.add_argument("--tests", default=",".join(str(k) for k in TESTS))
    ap.add_argument("--modes", default=",".join(MODES))
    ap.add_argument("--out", default=os.path.expanduser("~/usv_bags/isolated"))
    ap.add_argument("--hs", type=float, default=0.10, help="model back-end wave height (ros: set in usv_sim.py)")
    a = ap.parse_args()
    tests = [int(x) for x in a.tests.split(",")]
    modes = [m for m in a.modes.split(",") if m]
    os.makedirs(a.out, exist_ok=True)
    out_csv = os.path.join(a.out, f"{a.backend}_{time.strftime('%Y%m%d_%H%M%S')}.csv")
    if a.backend == "model":
        run_model(tests, modes, out_csv, a.hs)
    else:
        gnc = dict(thruster_separation=0.4, f_max=100.0, cmd_timeout=0.5, publish_rate=20.0,
                   invert_left=True, invert_right=False)
        run_ros(tests, modes, out_csv, gnc)
    print("written", out_csv)


if __name__ == "__main__":
    main()
