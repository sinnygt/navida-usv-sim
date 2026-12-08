#!/usr/bin/env python3
"""JETSON: görev dosyasındaki (mission: datum + waypoints [lat, lon]) noktaları odom çerçevesine çevirip
/mission_waypoints_cmd'ye (nav_msgs/Path) bir kez yayınlar -> waypoint_relay goal'ü gönderir,
/mission_waypoints'i (lane layer) ve /mission_status'u (buoy_mapper: map_only_when_navigating) yayınlar.

Yer istasyonu GUI'sinin radyo köprüsü üzerinden yaptığının aynısı. run_mission /mission_status
yayınlamadığı için onunla duba haritası hiç dolmaz (map_only_when_navigating varsayılan true).

    python3 send_waypoints.py ~/usv_sim_link/mission_tum_corridor.yaml
"""
import math
import sys

import rclpy
import yaml
from geometry_msgs.msg import PoseStamped
from nav_msgs.msg import Path

try:   # gnss_odom_node ile birebir aynı dönüşüm
    from usv_localization.gnss_odom_node import _geodetic_to_enu
except ImportError:
    _R = 6378137.0

    def _geodetic_to_enu(lat, lon, alt, lat0, lon0, alt0):
        return (math.radians(lon - lon0) * _R * math.cos(math.radians(lat0)),
                math.radians(lat - lat0) * _R, alt - alt0)


def main():
    if len(sys.argv) < 2:
        sys.exit("kullanım: send_waypoints.py <mission.yaml>")
    doc = yaml.safe_load(open(sys.argv[1]))
    m = doc.get("mission", doc)
    d = m["datum"]
    lat0, lon0, alt0 = d[0], d[1], (d[2] if len(d) > 2 else 0.0)
    pts = [_geodetic_to_enu(w[0], w[1], alt0, lat0, lon0, alt0)[:2] for w in m["waypoints"]]

    rclpy.init()
    node = rclpy.create_node("sim_send_waypoints")
    pub = node.create_publisher(Path, "/mission_waypoints_cmd", 10)
    path = Path()
    path.header.frame_id = "odom"
    for i, (x, y) in enumerate(pts):
        nx, ny = pts[i + 1] if i + 1 < len(pts) else (2 * x - pts[i - 1][0], 2 * y - pts[i - 1][1])
        yaw = math.atan2(ny - y, nx - x)
        ps = PoseStamped()
        ps.header.frame_id = "odom"
        ps.pose.position.x, ps.pose.position.y = float(x), float(y)
        ps.pose.orientation.z, ps.pose.orientation.w = math.sin(yaw / 2), math.cos(yaw / 2)
        path.poses.append(ps)

    # waypoint_relay abone olana kadar bekle (en fazla 30 s), sonra bir kez gönder
    for _ in range(300):
        if pub.get_subscription_count() > 0:
            break
        rclpy.spin_once(node, timeout_sec=0.1)
    else:
        sys.exit("HATA: /mission_waypoints_cmd'yi dinleyen yok (waypoint_relay çalışıyor mu?)")
    path.header.stamp = node.get_clock().now().to_msg()
    pub.publish(path)
    for _ in range(10):
        rclpy.spin_once(node, timeout_sec=0.1)
    print(f"{len(pts)} görev noktası /mission_waypoints_cmd'ye gönderildi (odom):")
    for i, (x, y) in enumerate(pts, 1):
        print(f"  GN{i}: x={x:7.2f}  y={y:7.2f}")
    node.destroy_node()
    rclpy.shutdown()


if __name__ == "__main__":
    main()
