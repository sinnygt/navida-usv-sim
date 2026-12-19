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

    # waypoint_relay'in KENDİSİ abone olana kadar bekle (en fazla 30 s). Yalnızca abone sayısına bakmak
    # yetmiyor: record_run.sh'in bag kaydı da bu topic'e abone, sayı > 0 olsa da relay henüz eşleşmemiş
    # olabilir (2026-12-15 T5: görev gönderildi ama relay hiç almadı, tekne kıpırdamadı).
    def subscribers():
        return [i.node_name for i in node.get_subscriptions_info_by_topic("/mission_waypoints_cmd")]
    for _ in range(300):
        if "waypoint_relay" in subscribers():
            break
        rclpy.spin_once(node, timeout_sec=0.1)
    else:
        sys.exit("HATA: waypoint_relay /mission_waypoints_cmd'ye abone değil (yığın çalışıyor mu?). "
                 f"Abone olanlar: {subscribers() or 'yok'}")

    # Relay görevi alınca /mission_status'u (latched) hemen total_waypoints ile yayınlar. Bunu görmek
    # için usv_gnc_msgs gerekir (~/ros2_ws/install/setup.bash source edilmiş olmalı); yoksa doğrulamasız
    # tek gönderim yapılır.
    try:
        from usv_gnc_msgs.msg import MissionStatus
    except ImportError:
        MissionStatus = None
        print("UYARI: usv_gnc_msgs bulunamadı (~/ros2_ws/install/setup.bash source edilmedi?); "
              "görev doğrulamasız gönderilecek")
    status = []
    if MissionStatus is not None:
        from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy
        qos = QoSProfile(depth=1, reliability=ReliabilityPolicy.RELIABLE,
                         durability=DurabilityPolicy.TRANSIENT_LOCAL)
        node.create_subscription(MissionStatus, "/mission_status", status.append, qos)
    for _ in range(10):        # eşleşme iki yönde otursun; eski (latched) durum mesajı burada gelir
        rclpy.spin_once(node, timeout_sec=0.1)

    # Gönder. Yeniden gönderim relay'de görevi baştan başlatır (önceki hedef iptal, harita sıfırlanır),
    # bu yüzden YALNIZCA relay'den gönderimden sonra hiç durum mesajı gelmediyse tekrar dene.
    accepted = False
    for attempt in range(1, 4):
        n0 = len(status)
        path.header.stamp = node.get_clock().now().to_msg()
        pub.publish(path)
        if MissionStatus is None:
            for _ in range(10):
                rclpy.spin_once(node, timeout_sec=0.1)
            break
        for _ in range(100):   # 10 s
            rclpy.spin_once(node, timeout_sec=0.1)
            if any(int(m.total_waypoints) == len(pts) for m in status[n0:]):
                accepted = True
                break
        if accepted:
            break
        if len(status) > n0:
            sys.exit(f"HATA: relay yanıt verdi ama total_waypoints={int(status[-1].total_waypoints)} "
                     f"(gönderilen {len(pts)}); tekrar gönderilmedi")
        print(f"UYARI: relay {attempt}. gönderimden sonra 10 s içinde yanıt vermedi"
              + (", tekrar gönderiliyor" if attempt < 3 else ""))
    if MissionStatus is not None and not accepted:
        sys.exit("HATA: waypoint_relay görevi 3 denemede onaylamadı (/mission_status gelmedi)")
    print(f"{len(pts)} görev noktası /mission_waypoints_cmd'ye gönderildi (odom)"
          + (", relay onayladı" if accepted else "") + ":")
    for i, (x, y) in enumerate(pts, 1):
        print(f"  GN{i}: x={x:7.2f}  y={y:7.2f}")
    node.destroy_node()
    rclpy.shutdown()


if __name__ == "__main__":
    main()
