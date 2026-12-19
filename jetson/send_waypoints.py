#!/usr/bin/env python3
"""JETSON: görev dosyasındaki (mission: datum + waypoints [lat, lon]) noktaları odom çerçevesine çevirip
/mission_waypoints_cmd'ye (nav_msgs/Path) bir kez yayınlar -> waypoint_relay goal'ü gönderir,
/mission_waypoints'i (lane layer) ve /mission_status'u (buoy_mapper: map_only_when_navigating) yayınlar.

Yer istasyonu GUI'sinin radyo köprüsü üzerinden yaptığının aynısı. run_mission /mission_status
yayınlamadığı için onunla duba haritası hiç dolmaz (map_only_when_navigating varsayılan true).

    python3 send_waypoints.py ~/usv_sim_link/mission_tum_corridor.yaml
    python3 send_waypoints.py <görev.yaml> --wait-done 900     # görev bitene kadar bekle (kampanya)

--wait-done SANİYE: onaydan sonra /mission_status'u izler, ilerlemeyi yazar ve görev bitince çıkar.
Çıkış kodu: 0 NAV2_SUCCEEDED, 3 ABORTED/CANCELED/REJECTED, 4 süre doldu, 1 gönderim hatası.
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


STATE = {0: "IDLE", 1: "ACTIVE", 2: "SUCCEEDED", 3: "ABORTED", 4: "CANCELED", 5: "REJECTED"}


def main():
    import argparse
    import time
    ap = argparse.ArgumentParser()
    ap.add_argument("mission")
    ap.add_argument("--wait-done", type=float, default=0.0, help="görev bitene kadar bekle [s duvar saati]; 0 = bekleme")
    a = ap.parse_args()
    doc = yaml.safe_load(open(a.mission))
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
    sys.stdout.flush()

    code = 0
    if a.wait_done > 0:
        if MissionStatus is None:
            sys.exit("HATA: --wait-done için usv_gnc_msgs gerekli (~/ros2_ws/install/setup.bash)")
        t0, last, n_seen, seen_active = time.time(), None, len(status), False
        code = 4
        while time.time() - t0 < a.wait_done:
            rclpy.spin_once(node, timeout_sec=0.2)
            for m in status[n_seen:]:
                key = (int(m.nav2_state), int(m.current_waypoint))
                if key != last:
                    print(f"[görev {time.time() - t0:6.1f} s] {STATE.get(key[0], key[0])}, "
                          f"hedef GN{key[1] + 1}/{int(m.total_waypoints)}", flush=True)
                    last = key
                seen_active |= key[0] == 1
            n_seen = len(status)
            # bitiş durumu ancak bu görev ACTIVE olduktan sonra (ya da doğrudan REJECTED) geçerli
            if last is not None and (last[0] == 5 or (seen_active and last[0] in (2, 3, 4))):
                code = 0 if last[0] == 2 else 3
                break
        print(f"SONUÇ: {'SUCCEEDED' if code == 0 else 'TIMEOUT' if code == 4 else STATE.get(last[0], '?')} "
              f"({time.time() - t0:.0f} s)", flush=True)
    node.destroy_node()
    rclpy.shutdown()
    sys.exit(code)


if __name__ == "__main__":
    main()
