#!/usr/bin/env python3
"""
alloc_overlay_node.py - SIM ONLY drop-in replacement / monitor for usv_gnc/thrust_allocator_node.

Runs on the Jetson from ~/usv_sim_link/overlay without colcon build and without touching ~/ros2_ws.
Same topics, same parameters (read from gnc_params.yaml under the node name thrust_allocator_node),
plus:

    allocation_mode   baseline | asym_scale | surge_priority | weighted | brake_priority  (default baseline)
    publish_cmd       true  -> publishes /ap/joy (remap to /gnc/ap_joy_auto), replaces the real node
                      false -> monitor only: publishes /gnc/alloc_debug next to the real node
    t_fwd_max 8.1, t_rev_max 3.2 [N]   identified thruster model (sysid)
    thruster_arm      lateral thruster offset y_T [m]; default = thruster_separation (0.4)
    w_surge 30.0, w_yaw 1.0            weights of mode 'weighted'

Debug output /gnc/alloc_debug (std_msgs/Float64MultiArray), fields in alloc_modes.DEBUG_FIELDS:
    mode tau_x tau_n X_d N_d c_L c_R T_L T_R X N res_X res_N sat scale
    (c_L, c_R before wiring inversion; T, X, N from the thruster MODEL, not measured.
     The force really applied in Isaac Sim is on /sim/debug/actuation.)

start_usv_sim.sh starts it; see README_overlay.md.
"""
import math
import os
import sys

import rclpy
from rclpy.node import Node
from sensor_msgs.msg import Joy
from std_msgs.msg import Float64, Float64MultiArray, MultiArrayDimension

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import alloc_modes  # noqa: E402

_NAN = float("nan")


class AllocOverlay(Node):
    def __init__(self):
        super().__init__("thrust_allocator_node")
        d = self.declare_parameter
        d("thruster_separation", 0.4)
        d("f_max", 40.0)
        d("cmd_timeout", 0.5)
        d("publish_rate", 20.0)
        d("invert_left", False)
        d("invert_right", False)
        d("allocation_mode", "baseline")
        d("publish_cmd", True)
        d("t_fwd_max", 8.1)
        d("t_rev_max", 3.2)
        d("thruster_arm", -1.0)
        d("w_surge", 30.0)
        d("w_yaw", 1.0)
        g = lambda n: self.get_parameter(n).value  # noqa: E731
        B = float(g("thruster_separation"))
        arm = float(g("thruster_arm"))
        self.alloc = alloc_modes.Allocator(
            mode=str(g("allocation_mode")), B=B, f_max=float(g("f_max")),
            t_fwd=float(g("t_fwd_max")), t_rev=float(g("t_rev_max")),
            arm=(arm if arm > 0 else B), w_surge=float(g("w_surge")), w_yaw=float(g("w_yaw")))
        self.timeout = float(g("cmd_timeout"))
        self.inv_l, self.inv_r = bool(g("invert_left")), bool(g("invert_right"))
        self.publish_cmd = bool(g("publish_cmd"))

        self.tau_x = 0.0
        self.tau_n = 0.0
        self.last_t = None
        self.create_subscription(Float64, "gnc/surge_force", self._sx, 10)
        self.create_subscription(Float64, "gnc/yaw_moment", self._sn, 10)
        self.pub = self.create_publisher(Joy, "/ap/joy", 10) if self.publish_cmd else None
        self.pub_dbg = self.create_publisher(Float64MultiArray, "/gnc/alloc_debug", 10)
        self.create_timer(1.0 / float(g("publish_rate")), self._tick)
        if self.pub is not None:
            # tek yazıcı olmalıyız: gerçek allocator da yayınlıyorsa komutlar karışır (T4 ilk deneme)
            self.create_timer(5.0, self._check_single_writer)
        self.get_logger().warn(
            f"SIM overlay allocator: mode={self.alloc.mode} publish_cmd={self.publish_cmd} "
            f"f_max={self.alloc.f_max} B={self.alloc.B} y_T={self.alloc.y} "
            f"T=[{-self.alloc.t_rev}, {self.alloc.t_fwd}] N k={self.alloc.k:.4f} "
            f"invert=({self.inv_l},{self.inv_r})")

    def _check_single_writer(self):
        infos = self.get_publishers_info_by_topic(self.pub.topic_name)
        if len(infos) > 1:
            self.get_logger().error(
                f"{self.pub.topic_name} üzerinde {len(infos)} yayıncı var: "
                + ", ".join(f"{i.node_namespace.rstrip('/')}/{i.node_name}" for i in infos)
                + " -> gerçek thrust_allocator_node hâlâ çalışıyor olabilir, koşu GEÇERSİZ")

    def _now(self):
        return self.get_clock().now().nanoseconds * 1e-9

    def _sx(self, m):
        self.tau_x = m.data
        self.last_t = self._now()

    def _sn(self, m):
        self.tau_n = m.data
        self.last_t = self._now()

    def _tick(self):
        stale = self.last_t is None or (self._now() - self.last_t) > self.timeout
        r = self.alloc.allocate(0.0 if stale else self.tau_x, 0.0 if stale else self.tau_n)
        cL, cR = (0.0, 0.0) if stale else (r["c_L"], r["c_R"])
        if self.pub is not None:
            msg = Joy()
            msg.header.stamp = self.get_clock().now().to_msg()
            msg.axes = [-cL if self.inv_l else cL, _NAN, -cR if self.inv_r else cR, _NAN]
            msg.buttons = []
            self.pub.publish(msg)
        dbg = Float64MultiArray()
        dbg.layout.dim = [MultiArrayDimension(label=",".join(alloc_modes.DEBUG_FIELDS),
                                              size=len(alloc_modes.DEBUG_FIELDS), stride=1)]
        dbg.data = [float(r[k]) if not (isinstance(r[k], float) and math.isnan(r[k])) else _NAN
                    for k in alloc_modes.DEBUG_FIELDS]
        self.pub_dbg.publish(dbg)


def main():
    rclpy.init()
    n = AllocOverlay()
    try:
        rclpy.spin(n)
    except KeyboardInterrupt:
        pass
    finally:
        n.destroy_node()
        rclpy.try_shutdown()


if __name__ == "__main__":
    main()
