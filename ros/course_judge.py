#!/usr/bin/env python3
"""
course_judge.py — simülasyon parkur hakemi. Teknenin gerçek (gürültüsüz) konumunu izler ve sayar:
  * kapı geçişleri: karşılıklı iki kenar dubası arasındaki çizgiyi kesme (her kapı bir kez sayılır)
  * duba çarpmaları: tekne merkezi dubaya (tekne yarı genişliği + duba yarıçapı) mesafeden yakın
  * parkur dışına çıkma: sosis dubalarla çevrili alanın dışı
  * hedef teması (parkur-3)
Şartnamedeki puan formülü uygulanmaz; ham sayılar raporlanır.

Çalıştırma:
    python3 ros/course_judge.py --ros-args -p course:=parkur_seed0.json
Yayın: /sim/judge (std_msgs/String, JSON, 1 Hz). Kapanışta özet yazdırır.
"""
import json
import math
import os

import rclpy
from rclpy.node import Node
from rclpy.parameter import Parameter
from rclpy.qos import QoSProfile

from nav_msgs.msg import Odometry
from std_msgs.msg import String

BOAT_HALF_WIDTH = 0.50     # NAVIDA: ~1 m en
RADIUS = {"edge": 0.26, "obstacle": 0.26, "target": 0.32}   # sahadaki gerçek duba Ø0.52


def seg_intersect(p1, p2, q1, q2):
    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    d1, d2 = cross(q1, q2, p1), cross(q1, q2, p2)
    d3, d4 = cross(p1, p2, q1), cross(p1, p2, q2)
    return (d1 * d2 < 0) and (d3 * d4 < 0)


class Judge:
    """ROS'tan bağımsız hakem mantığı (test edilebilir)."""

    def __init__(self, course):
        self.buoys = course["buoys"]
        self.bounds = course["bounds"]
        gates = {}
        edges = [b for b in self.buoys if b["type"] == "edge"]
        for k, b in enumerate(edges):
            # eski parkur dosyalarında 'gate' yok: kenar dubaları zaten çiftler halinde sıralı
            gates.setdefault(b.get("gate", k // 2), []).append(b)
        self.gates = {g: ((p[0]["x"], p[0]["y"]), (p[1]["x"], p[1]["y"]), p[0]["parkur"])
                      for g, p in gates.items() if len(p) == 2}
        self.passed = {}            # gate -> zaman
        self.touching = set()
        self.collisions = []        # (zaman, tür, indeks)
        self.outside = False
        self.out_events = []
        self.targets_hit = []
        self.prev = None
        self.t0 = None
        self.t = 0.0
        self.dist = 0.0

    def update(self, t, x, y):
        events = []
        if self.t0 is None:
            self.t0 = t
        self.t = t - self.t0
        if self.prev is not None:
            px, py = self.prev
            self.dist += math.hypot(x - px, y - py)
            for g, (a, b, pk) in self.gates.items():
                if g not in self.passed and seg_intersect((px, py), (x, y), a, b):
                    self.passed[g] = self.t
                    events.append(f"Parkur-{pk} kapı {g} geçildi")
        self.prev = (x, y)
        for i, b in enumerate(self.buoys):
            d = math.hypot(x - b["x"], y - b["y"])
            lim = BOAT_HALF_WIDTH + RADIUS[b["type"]]
            if d < lim and i not in self.touching:
                self.touching.add(i)
                if b["type"] == "target":
                    self.targets_hit.append((self.t, b.get("color")))
                    events.append(f"HEDEF teması: {b.get('color')}")
                else:
                    self.collisions.append((self.t, b["type"], i))
                    events.append(f"ÇARPMA: {'kenar' if b['type'] == 'edge' else 'engel'} dubası #{i}")
            elif d > lim + 0.5:
                self.touching.discard(i)
        bx = self.bounds
        out = not (bx["x0"] <= x <= bx["x1"] and y <= bx["y1"])
        if out and not self.outside:
            self.out_events.append(self.t)
            events.append("PARKUR DIŞI")
        self.outside = out
        return events

    def summary(self):
        tot = {1: 0, 2: 0}
        got = {1: 0, 2: 0}
        for g, (_, _, pk) in self.gates.items():
            tot[pk] = tot.get(pk, 0) + 1
            if g in self.passed:
                got[pk] = got.get(pk, 0) + 1
        return dict(sure_s=round(self.t, 1), mesafe_m=round(self.dist, 1),
                    parkur1_kapi=f"{got[1]}/{tot[1]}", parkur2_kapi=f"{got[2]}/{tot[2]}",
                    carpma=len(self.collisions),
                    carpma_engel=sum(1 for c in self.collisions if c[1] == "obstacle"),
                    parkur_disi=len(self.out_events),
                    hedef=[c for _, c in self.targets_hit])


class CourseJudge(Node):
    def __init__(self):
        super().__init__("course_judge", parameter_overrides=[Parameter("use_sim_time", Parameter.Type.BOOL, True)])
        here = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
        path = os.path.expanduser(self.declare_parameter("course", os.path.join(here, "parkur_seed0.json")).value)
        with open(path) as f:
            self.j = Judge(json.load(f))
        # base_link gövde merkezinin ~0.25 m gerisinde (bag TF'i); hakem tekne merkezini kullanır
        self.center_offset = float(self.declare_parameter("center_offset", 0.25).value)
        self.pub = self.create_publisher(String, "/sim/judge", QoSProfile(depth=10))
        self.create_subscription(Odometry, "/sim/ground_truth/odom", self.on_odom, QoSProfile(depth=50))
        self.create_timer(1.0, self.publish)
        self.get_logger().info(f"Hakem: {path} — {len(self.j.gates)} kapı, {len(self.j.buoys)} duba")

    def on_odom(self, m):
        t = m.header.stamp.sec + m.header.stamp.nanosec * 1e-9
        o = m.pose.pose.orientation
        yaw = math.atan2(2.0 * (o.w * o.z + o.x * o.y), 1.0 - 2.0 * (o.y * o.y + o.z * o.z))
        x = m.pose.pose.position.x + self.center_offset * math.cos(yaw)
        y = m.pose.pose.position.y + self.center_offset * math.sin(yaw)
        for e in self.j.update(t, x, y):
            self.get_logger().info(f"[{self.j.t:6.1f} s] {e}")

    def publish(self):
        self.pub.publish(String(data=json.dumps(self.j.summary(), ensure_ascii=False)))


def main():
    rclpy.init()
    n = CourseJudge()
    try:
        rclpy.spin(n)
    except KeyboardInterrupt:
        pass
    finally:
        print("\n=== HAKEM ÖZETİ ===")
        for k, v in n.j.summary().items():
            print(f"  {k}: {v}")
        n.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
