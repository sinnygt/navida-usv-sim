#!/usr/bin/env python3
"""
sim_gnc.py — GEÇİCİ yedek GNC: gerçek usv_gnc + Nav2 bu makinede yokken simülasyon zincirini uçtan uca
denemek için. Gerçek yığının yaptığı işi aynı topic'lerle taklit eder:

  /odom ──► güdüm (LOS yol takibi, Nav2 yerine) ──► /cmd_vel
        ──► kontrol (usv_gnc yerine): hız/dönüş hızı takibi ──► /gnc/surge_force, /gnc/yaw_moment
        ──► allocation ──► /gnc/ap_joy_auto  (axes[0] = sol, axes[2] = −sağ; 20 Hz)

Görev noktaları şartnamedeki gibi enlem/boylam dosyasından okunur (gorev_noktalari_seed<N>.csv).
Engelden KAÇINMAZ; parkur-1 (nokta takibi) içindir.

Kontrolcü, bag'den tanımlanan tekne modelini kullanır ve allocation ölçülen geometriyle yapılır:
moment kolu 0,40 m, ileri itki 8,1 N, geri itki 3,2 N (geri komut 1/0,4 ile ölçeklenir).

Çalıştırma (köprüyle aynı türden bir terminalde: source /opt/ros/humble/setup.bash):
    python3 ros/sim_gnc.py --ros-args -p waypoints:=gorev_noktalari_seed0.csv -p parkur:=1
Parametreler: waypoints, parkur (0 = hepsi), speed (0.8 m/s), accept_radius (2.0 m), lookahead (4.0 m),
              datum_lat/lon/alt (köprüyle aynı), use_sim_time (varsayılan true)
"""
import csv
import math
import os
import sys

import rclpy
from rclpy.node import Node
from rclpy.parameter import Parameter
from rclpy.qos import QoSProfile

from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry
from sensor_msgs.msg import Joy
from std_msgs.msg import Float64, String

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import bridge_core as bc  # noqa: E402

# bag'den tanımlanan model (usv_physics.NavidaCatParams ile aynı)
MASS = 25.0
T_FWD = 0.323 * MASS          # 8.1 N / motor
T_REV = 0.4 * T_FWD           # 3.2 N / motor
XUU = 0.335 * MASS            # ileri kuadratik direnç
ARM = 0.40                    # itici moment kolu [m]
IZZ = T_FWD * ARM / 0.488     # etkin Izz
NR, NRR = 1.754 * IZZ, 2.062 * IZZ


def wrap(a):
    return (a + math.pi) % (2 * math.pi) - math.pi


def load_waypoints(path, parkur, datum):
    pts = []
    with open(path) as f:
        for row in csv.DictReader(f):
            if parkur and int(row["parkur"]) != parkur:
                continue
            x, y, _ = bc.lla_to_enu(float(row["enlem"]), float(row["boylam"]), datum[2], datum)
            pts.append((row["ad"], x, y))
    return pts


class Guidance:
    """Nav2 yerine: bacaklar boyunca görüş hattı (LOS) yol takibi -> (v, ω) komutu."""

    def __init__(self, wps, speed, accept, lookahead, w_max=0.6):
        self.wps, self.speed, self.accept, self.look, self.w_max = wps, speed, accept, lookahead, w_max
        self.i = 0
        self.prev = None
        self.done = False

    def step(self, x, y, yaw):
        if self.done or not self.wps:
            return 0.0, 0.0, None
        if self.prev is None:
            self.prev = (x, y)
        name, tx, ty = self.wps[self.i]
        px, py = self.prev
        dx, dy = tx - px, ty - py
        L = math.hypot(dx, dy) or 1e-6
        ex, ey = dx / L, dy / L
        along = (x - px) * ex + (y - py) * ey
        dist = math.hypot(tx - x, ty - y)
        if dist < self.accept or along > L:
            self.prev = (tx, ty)
            self.i += 1
            if self.i >= len(self.wps):
                self.done = True
                return 0.0, 0.0, f"{name} (son)"
            v, w, _ = self.step(x, y, yaw)
            return v, w, name
        cross = -(x - px) * ey + (y - py) * ex          # sola pozitif
        psi_d = math.atan2(ey, ex) + math.atan2(-cross, self.look)
        err = wrap(psi_d - yaw)
        v = self.speed * max(0.0, math.cos(err)) ** 2   # büyük yön hatasında yavaşla
        if dist < 3 * self.accept:
            v = min(v, 0.5 * self.speed + 0.5 * self.speed * dist / (3 * self.accept))
        w = max(-self.w_max, min(self.w_max, 1.2 * err))
        return v, w, None


class Controller:
    """usv_gnc yerine: (v, ω) takibi -> (surge kuvveti, yaw momenti) -> sol/sağ komut."""

    def __init__(self):
        self.iu = 0.0
        self.ir = 0.0

    def step(self, v_d, w_d, u, r, dt):
        eu, er = v_d - u, w_d - r
        self.iu = max(-1.0, min(1.0, self.iu + eu * dt))
        self.ir = max(-1.0, min(1.0, self.ir + er * dt))
        tau_u = XUU * abs(v_d) * v_d + MASS * (1.5 * eu + 0.3 * self.iu)
        tau_r = NR * w_d + NRR * abs(w_d) * w_d + IZZ * (2.0 * er + 0.5 * self.ir)
        return tau_u, tau_r

    @staticmethod
    def allocate(tau_u, tau_r):
        """Doğru moment kolu ve asimetrik itkiyle; doyumda dönüşe öncelik verir."""
        def to_cmd(T):
            return T / T_FWD if T >= 0 else T / T_REV

        def cmds(tu):
            tl = tu / 2 - tau_r / (2 * ARM)
            tr = tu / 2 + tau_r / (2 * ARM)
            return to_cmd(tl), to_cmd(tr)

        left, right = cmds(tau_u)
        if max(abs(left), abs(right)) > 1.0:       # ileri kuvveti kısarak dönüşü koru
            lo, hi = 0.0, 1.0
            for _ in range(20):
                mid = (lo + hi) / 2
                l2, r2 = cmds(tau_u * mid)
                if max(abs(l2), abs(r2)) <= 1.0:
                    lo = mid
                else:
                    hi = mid
            left, right = cmds(tau_u * lo)
        return max(-1.0, min(1.0, left)), max(-1.0, min(1.0, right))


class SimGnc(Node):
    def __init__(self):
        super().__init__("sim_gnc", parameter_overrides=[Parameter("use_sim_time", Parameter.Type.BOOL, True)])
        p = self.declare_parameter
        here = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
        wp_file = p("waypoints", os.path.join(here, "gorev_noktalari_seed0.csv")).value
        parkur = int(p("parkur", 1).value)
        datum = (float(p("datum_lat", bc.DEFAULT_DATUM[0]).value),
                 float(p("datum_lon", bc.DEFAULT_DATUM[1]).value),
                 float(p("datum_alt", bc.DEFAULT_DATUM[2]).value))
        self.wps = load_waypoints(os.path.expanduser(wp_file), parkur, datum)
        self.guid = Guidance(self.wps, float(p("speed", 0.8).value), float(p("accept_radius", 2.0).value),
                             float(p("lookahead", 4.0).value))
        self.ctrl = Controller()
        q = QoSProfile(depth=10)
        self.create_subscription(Odometry, "/odom", self.on_odom, q)
        self.pub_cmd = self.create_publisher(Twist, "/cmd_vel", q)
        self.pub_joy = self.create_publisher(Joy, "/gnc/ap_joy_auto", q)
        self.pub_fu = self.create_publisher(Float64, "/gnc/surge_force", q)
        self.pub_mr = self.create_publisher(Float64, "/gnc/yaw_moment", q)
        self.pub_mode = self.create_publisher(String, "/gnc/control_mode", q)
        self.state = None
        self.last_t = None
        self.create_timer(0.05, self.tick)        # 20 Hz, gerçek GNC gibi
        self.get_logger().info(
            f"{len(self.wps)} görev noktası yüklendi ({wp_file}, parkur={parkur or 'hepsi'}): "
            + ", ".join(f"{n}({x:.1f},{y:.1f})" for n, x, y in self.wps))

    def on_odom(self, m):
        o = m.pose.pose.orientation
        yaw = math.atan2(2 * (o.w * o.z + o.x * o.y), 1 - 2 * (o.y * o.y + o.z * o.z))
        self.state = (m.pose.pose.position.x, m.pose.pose.position.y, yaw,
                      m.twist.twist.linear.x, m.twist.twist.angular.z)

    def tick(self):
        if self.state is None:
            return
        now = self.get_clock().now().nanoseconds * 1e-9
        dt = 0.05 if self.last_t is None else max(1e-3, min(0.2, now - self.last_t))
        self.last_t = now
        x, y, yaw, u, r = self.state
        v_d, w_d, reached = self.guid.step(x, y, yaw)
        if reached:
            self.get_logger().info(f"Görev noktasına ulaşıldı: {reached}")
        tw = Twist()
        tw.linear.x, tw.angular.z = float(v_d), float(w_d)
        self.pub_cmd.publish(tw)
        if self.guid.done:
            left = right = 0.0
            tau_u = tau_r = 0.0
        else:
            tau_u, tau_r = self.ctrl.step(v_d, w_d, u, r, dt)
            left, right = self.ctrl.allocate(tau_u, tau_r)
        self.pub_fu.publish(Float64(data=float(tau_u)))
        self.pub_mr.publish(Float64(data=float(tau_r)))
        self.pub_mode.publish(String(data="AUTO" if not self.guid.done else "DONE"))
        j = Joy()
        j.header.stamp = self.get_clock().now().to_msg()
        j.axes = [float(left), float("nan"), float(-right), float("nan")]
        self.pub_joy.publish(j)


def main():
    rclpy.init()
    n = SimGnc()
    try:
        rclpy.spin(n)
    except KeyboardInterrupt:
        pass
    finally:
        n.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
