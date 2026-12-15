#!/usr/bin/env python3
"""
usv_ros_bridge.py — Isaac Sim USV simülasyonu ile ROS 2 Humble arasında köprü düğümü.

Sistem Python'u (3.10) + ROS 2 Humble ile çalışır; Isaac Sim ile yerel UDP üzerinden konuşur
(bkz. sim_link.py). Gerçek teknedeki topic isimlerini, mesaj tiplerini, frame'leri ve QoS'u kullanır;
böylece Nav2, usv_gnc ve algılama zinciri değişmeden simülasyonda çalışır.

Çalıştırma (Isaac Sim'den AYRI bir terminalde, isaacsim-env etkin DEĞİLKEN):
    source /opt/ros/humble/setup.bash
    cd ~/usv_sim
    python3 usv_ros_bridge.py
    # örnek parametreler:
    python3 usv_ros_bridge.py --ros-args -p publish_odom:=false -p noise:=false

Yayınlanan:  /clock  /odom  /tf (odom->base_link)  /tf_static  /imu/data  /gnss  /gnss_pose
             /filter/positionlla  /filter/quaternion  /filter/euler  /filter/twist  /filter/velocity
             /sim/ground_truth/odom (gürültüsüz, değerlendirme için)
             /sim/debug/actuation (Float64MultiArray: t, dt, sim_link.DBG_FIELDS; uygulanan itki)
             /imu/angular_velocity  /imu/acceleration (Xsens sürücüsü gibi, Vector3Stamped)
Dinlenen:    joy_topics (varsayılan /gnc/ap_joy_auto, /gnc/ap_joy_manual; Jetson yığınıyla /ap/joy)

Parametreler (--ros-args -p ad:=değer):
    publish_clock (true)    /clock yayınla; sizin düğümleriniz use_sim_time:=true ile çalışmalı
    publish_odom (true)     /odom + odom->base_link TF. Kendi Xsens->odom düğümünüzü çalıştıracaksanız false.
    publish_static_tf (true) base_link->imu_link/rslidar/zed_camera_link ve map->odom (bag'deki değerler)
    static_tf_mode (all)    all | extras (Jetson yığını varken yalnızca imu_link ve ZED optik çerçeveleri) | none
    joy_topics              dinlenen Joy topic'leri; Jetson yığını: ['/ap/joy'] (mode_mux çıkışı = ArduPilot girişi)
    joy_sign_left (1.0), joy_sign_right (-1.0)   sol = işaret·axes[0], sağ = işaret·axes[2]
                            (bag'e göre); Jetson'daki güncel ayar için -1.0 / 1.0
    noise (true)            sensörlere Xsens/RTK benzeri gürültü ekle
    gnss_rate (4.0)         /gnss yayın hızı [Hz]
    max_rate (400.0)        yüksek hızlı topic'lerin üst sınırı [Hz] (odom, imu, tf, gnss_pose, filter/*)
    datum_lat/lon/alt       ENU orijini (varsayılan: parkur orijini = bag'deki test alanı)
    sim_host, state_port (47001), cmd_port (47002)
    lidar_filter (true)     /rslidar_points_raw (Isaac) -> su dönüşlerini ayıkla -> /rslidar_points
    water_margin (0.05)     dalga yüzeyinin bu kadar üstüne kadar olan noktalar su sayılır [m]
    water_keep (0.008)      su noktalarının rastgele bırakılan oranı (gerçekteki seyrek dönüşler)
    sim_env (sim_env.json)  usv_sim.py'nin yazdığı dalga parametreleri
"""
import os
import sys

import numpy as np

import rclpy
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy, DurabilityPolicy, HistoryPolicy

from builtin_interfaces.msg import Time
from geometry_msgs.msg import (PoseStamped, QuaternionStamped, TransformStamped, TwistStamped,
                               Vector3Stamped)
from nav_msgs.msg import Odometry
from rosgraph_msgs.msg import Clock
from std_msgs.msg import Float64MultiArray, MultiArrayDimension
from sensor_msgs.msg import Imu, Joy, NavSatFix, NavSatStatus, PointCloud2
from tf2_ros import StaticTransformBroadcaster, TransformBroadcaster

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bridge_core as bc  # noqa: E402
import sim_link  # noqa: E402


def to_time(t):
    s, ns = bc.stamp(t)
    return Time(sec=s, nanosec=ns)


class UsvRosBridge(Node):
    def __init__(self):
        super().__init__("usv_sim_bridge")
        p = self.declare_parameter
        self.publish_clock = p("publish_clock", True).value
        self.publish_odom = p("publish_odom", True).value
        self.publish_static = p("publish_static_tf", True).value
        self.static_mode = str(p("static_tf_mode", "all").value).lower()
        if not self.publish_static:
            self.static_mode = "none"
        self.joy_topics = list(p("joy_topics", ["/gnc/ap_joy_auto", "/gnc/ap_joy_manual"]).value)
        self.joy_sign = (float(p("joy_sign_left", 1.0).value), float(p("joy_sign_right", -1.0).value))
        self.noise = p("noise", True).value
        self.gnss_rate = float(p("gnss_rate", 4.0).value)
        self.max_rate = float(p("max_rate", 400.0).value)
        datum = (float(p("datum_lat", bc.DEFAULT_DATUM[0]).value),
                 float(p("datum_lon", bc.DEFAULT_DATUM[1]).value),
                 float(p("datum_alt", bc.DEFAULT_DATUM[2]).value))
        host = p("sim_host", "127.0.0.1").value
        sport = int(p("state_port", sim_link.DEFAULT_STATE_PORT).value)
        cport = int(p("cmd_port", sim_link.DEFAULT_CMD_PORT).value)

        self.sensors = bc.SensorModel(seed=1, datum=datum)
        self.link = sim_link.BridgeSide(host, sport, cport)

        qos = QoSProfile(history=HistoryPolicy.KEEP_LAST, depth=10,
                         reliability=ReliabilityPolicy.RELIABLE, durability=DurabilityPolicy.VOLATILE)
        P = self.create_publisher
        self.pub_clock = P(Clock, "/clock", qos) if self.publish_clock else None
        self.pub_odom = P(Odometry, "/odom", qos) if self.publish_odom else None
        self.pub_gt = P(Odometry, "/sim/ground_truth/odom", qos)
        # simde gerçekten uygulanan itki/kuvvetler (değerlendirme için; gerçek teknede karşılığı yok)
        self.pub_act = P(Float64MultiArray, "/sim/debug/actuation", qos)
        self.act_dim = [MultiArrayDimension(label="t,dt," + ",".join(sim_link.DBG_FIELDS),
                                            size=2 + len(sim_link.DBG_FIELDS), stride=1)]
        self.pub_imu = P(Imu, "/imu/data", qos)
        self.pub_gnss = P(NavSatFix, "/gnss", qos)
        self.pub_gnss_pose = P(PoseStamped, "/gnss_pose", qos)
        self.pub_lla = P(Vector3Stamped, "/filter/positionlla", qos)
        self.pub_quat = P(QuaternionStamped, "/filter/quaternion", qos)
        self.pub_euler = P(Vector3Stamped, "/filter/euler", qos)
        self.pub_ftwist = P(TwistStamped, "/filter/twist", qos)
        self.pub_fvel = P(Vector3Stamped, "/filter/velocity", qos)
        self.pub_imu_w = P(Vector3Stamped, "/imu/angular_velocity", qos)
        self.pub_imu_a = P(Vector3Stamped, "/imu/acceleration", qos)
        self.tf = TransformBroadcaster(self) if self.publish_odom else None
        if self.static_mode != "none":
            tfs = [t for t in bc.STATIC_TF
                   if self.static_mode == "all" or (t[0], t[1]) in bc.STATIC_TF_EXTRAS]
            self.static_tf = StaticTransformBroadcaster(self)
            self.static_tf.sendTransform([self._tf(parent, child, xyz, q_xyzw, Time())
                                          for parent, child, xyz, q_xyzw in tfs])

        # LiDAR su süzgeci (Isaac -> /rslidar_points_raw, burada -> /rslidar_points)
        self.last_state = None
        self.water = None
        self.n_cloud = [0, 0, 0]          # mesaj, giren nokta, çıkan nokta
        if p("lidar_filter", True).value:
            here = os.path.dirname(os.path.abspath(__file__))
            self.env_path = os.path.join(here, p("sim_env", "sim_env.json").value)
            self.water_margin = float(p("water_margin", 0.05).value)
            self.water_keep = float(p("water_keep", 0.008).value)
            sensor_qos = QoSProfile(history=HistoryPolicy.KEEP_LAST, depth=5,
                                    reliability=ReliabilityPolicy.BEST_EFFORT, durability=DurabilityPolicy.VOLATILE)
            self.pub_cloud = P(PointCloud2, "/rslidar_points",
                               QoSProfile(history=HistoryPolicy.KEEP_LAST, depth=5,
                                          reliability=ReliabilityPolicy.RELIABLE,
                                          durability=DurabilityPolicy.VOLATILE))
            self.create_subscription(PointCloud2, "/rslidar_points_raw", self.on_cloud, sensor_qos)

        for topic in self.joy_topics:
            self.create_subscription(Joy, topic, self.on_joy, qos)

        self.last_hi = -1e9
        self.last_gnss = -1e9
        self.n_state = 0
        self.n_joy = 0
        self.last_t = None
        self.create_timer(0.002, self.tick)
        self.create_timer(5.0, self.report)
        self.get_logger().info(
            f"Köprü hazır: durum <- :{sport}, komut -> {host}:{cport} | clock={self.publish_clock} "
            f"odom={self.publish_odom} static_tf={self.static_mode} joy={self.joy_topics} işaret={self.joy_sign} gürültü={self.noise} "
            f"datum=({datum[0]:.7f}, {datum[1]:.7f}, {datum[2]:.1f})")

    # ------------------------------------------------------------------ yardımcılar
    def _tf(self, parent, child, xyz, q_xyzw, t):
        m = TransformStamped()
        m.header.stamp = t
        m.header.frame_id = parent
        m.child_frame_id = child
        m.transform.translation.x, m.transform.translation.y, m.transform.translation.z = map(float, xyz)
        (m.transform.rotation.x, m.transform.rotation.y,
         m.transform.rotation.z, m.transform.rotation.w) = map(float, q_xyzw)
        return m

    @staticmethod
    def _set_quat(msg_q, q_wxyz):
        msg_q.w, msg_q.x, msg_q.y, msg_q.z = map(float, q_wxyz)

    def _odom_msg(self, o, stamp, child="base_link"):
        m = Odometry()
        m.header.stamp = stamp
        m.header.frame_id = "odom"
        m.child_frame_id = child
        m.pose.pose.position.x, m.pose.pose.position.y, m.pose.pose.position.z = map(float, o["pos"])
        self._set_quat(m.pose.pose.orientation, o["quat"])
        m.twist.twist.linear.x, m.twist.twist.linear.y, m.twist.twist.linear.z = map(float, o["v_body"])
        m.twist.twist.angular.x, m.twist.twist.angular.y, m.twist.twist.angular.z = map(float, o["w_body"])
        return m

    # ------------------------------------------------------------------ giriş: joy -> sim
    def on_joy(self, msg):
        left, right = bc.joy_to_lr(list(msg.axes), *self.joy_sign)
        self.link.send_cmd(left, right)
        self.n_joy += 1

    # ------------------------------------------------------------------ LiDAR su süzgeci
    def on_cloud(self, msg):
        s = self.last_state
        if s is None:
            return
        try:
            mt = os.path.getmtime(self.env_path)
        except OSError:
            mt = None
        if self.water is None or mt != self.water_env_t:      # sim yeniden başlarsa dosya değişir
            env = bc.load_sim_env(self.env_path)
            if env is None:
                self.get_logger().warn(f"{self.env_path} yok; LiDAR süzülmeden aktarılıyor", throttle_duration_sec=5.0)
                self.pub_cloud.publish(msg)
                return
            if self.water is None:
                self.get_logger().info(f"LiDAR su süzgeci: Hs={env['hs']} m, pay={self.water_margin} m, "
                                       f"bırakılan oran={self.water_keep}")
            self.water = bc.WaterReturnFilter(env, self.water_margin, self.water_keep)
            self.water_env_t = mt
        n = msg.width * msg.height
        if n == 0:
            self.pub_cloud.publish(msg)
            return
        off = {f.name: f.offset for f in msg.fields}
        raw = np.frombuffer(msg.data, dtype=np.uint8).reshape(n, msg.point_step)
        xyz = np.stack([raw[:, off[k]:off[k] + 4].copy().view(np.float32).ravel() for k in "xyz"], -1)
        keep = self.water.mask(xyz.astype(np.float64), s["pos"], s["quat"], s["t"])
        out = PointCloud2()
        out.header = msg.header
        out.height = 1
        out.width = int(keep.sum())
        out.fields = msg.fields
        out.is_bigendian = msg.is_bigendian
        out.point_step = msg.point_step
        out.row_step = msg.point_step * out.width
        out.is_dense = msg.is_dense
        out.data = raw[keep].tobytes()
        self.pub_cloud.publish(out)
        self.n_cloud[0] += 1
        self.n_cloud[1] += n
        self.n_cloud[2] += out.width

    # ------------------------------------------------------------------ çıkış: sim -> ROS
    def tick(self):
        states = self.link.recv_states()
        for d in self.link.pop_debug():
            m = Float64MultiArray()
            m.layout.dim = self.act_dim
            m.data = [float(d["t"]), float(d["dt"])] + [float(x) for x in d["vals"]]
            self.pub_act.publish(m)
        if not states:
            return
        self.last_state = states[-1]
        for s in states:
            self.n_state += 1
            t = s["t"]
            if self.last_t is not None and t < self.last_t - 1.0:   # simülasyon yeniden başladı
                self.get_logger().warn("Simülasyon zamanı geri gitti; zamanlayıcılar sıfırlandı.")
                self.last_hi = self.last_gnss = -1e9
            self.last_t = t
            st = to_time(t) if self.publish_clock else self.get_clock().now().to_msg()
            if self.pub_clock is not None:
                self.pub_clock.publish(Clock(clock=to_time(t)))
            if t - self.last_hi >= 1.0 / self.max_rate - 1e-6:
                self.last_hi = t
                self.publish_high_rate(s, st)
            if t - self.last_gnss >= 1.0 / self.gnss_rate - 1e-6:
                self.last_gnss = t
                self.publish_gnss(s, st)

    def publish_high_rate(self, s, st):
        sm = self.sensors
        gt = sm.ground_truth(s)
        self.pub_gt.publish(self._odom_msg(gt, st))
        if self.pub_odom is not None:
            o = sm.odom(s, noisy=self.noise)
            self.pub_odom.publish(self._odom_msg(o, st))
            self.tf.sendTransform(self._tf("odom", "base_link", o["pos"],
                                           (o["quat"][1], o["quat"][2], o["quat"][3], o["quat"][0]), st))
        imu = sm.imu(s) if self.noise else dict(quat=gt["quat"], gyro=gt["w_body"], acc=tuple(s["f_body"]))
        m = Imu()
        m.header.stamp = st
        m.header.frame_id = "imu_link"
        self._set_quat(m.orientation, imu["quat"])
        m.angular_velocity.x, m.angular_velocity.y, m.angular_velocity.z = map(float, imu["gyro"])
        m.linear_acceleration.x, m.linear_acceleration.y, m.linear_acceleration.z = map(float, imu["acc"])
        m.orientation_covariance = [3e-6, 0.0, 0.0, 0.0, 3e-6, 0.0, 0.0, 0.0, 5e-5]
        m.angular_velocity_covariance = [6e-6, 0.0, 0.0, 0.0, 6e-6, 0.0, 0.0, 0.0, 6e-6]
        m.linear_acceleration_covariance = [2e-4, 0.0, 0.0, 0.0, 2e-4, 0.0, 0.0, 0.0, 2e-4]
        self.pub_imu.publish(m)
        for pub, vec in ((self.pub_imu_w, imu["gyro"]), (self.pub_imu_a, imu["acc"])):
            v3 = Vector3Stamped()
            v3.header = m.header
            v3.vector.x, v3.vector.y, v3.vector.z = map(float, vec)
            pub.publish(v3)

        lat, lon, alt = bc.enu_to_lla(*s["pos"], datum=sm.datum)
        gp = PoseStamped()
        gp.header.stamp = st
        gp.header.frame_id = "imu_link"
        gp.pose.position.x, gp.pose.position.y, gp.pose.position.z = lat, lon, alt
        self._set_quat(gp.pose.orientation, imu["quat"])
        self.pub_gnss_pose.publish(gp)

        v = Vector3Stamped()
        v.header = gp.header
        v.vector.x, v.vector.y, v.vector.z = lat, lon, alt
        self.pub_lla.publish(v)

        q = QuaternionStamped()
        q.header = gp.header
        self._set_quat(q.quaternion, imu["quat"])
        self.pub_quat.publish(q)

        e = Vector3Stamped()
        e.header = gp.header
        e.vector.x, e.vector.y, e.vector.z = bc.euler_deg(imu["quat"])
        self.pub_euler.publish(e)

        vel = sm.velocity_enu(s) if self.noise else gt["v_world"]
        tw = TwistStamped()
        tw.header = gp.header
        tw.twist.linear.x, tw.twist.linear.y, tw.twist.linear.z = map(float, vel)
        tw.twist.angular.x, tw.twist.angular.y, tw.twist.angular.z = map(float, imu["gyro"])
        self.pub_ftwist.publish(tw)
        fv = Vector3Stamped()
        fv.header = gp.header
        fv.vector.x, fv.vector.y, fv.vector.z = map(float, vel)
        self.pub_fvel.publish(fv)

    def publish_gnss(self, s, st):
        g = self.sensors.gnss(s) if self.noise else dict(
            zip(("lat", "lon", "alt"), bc.enu_to_lla(*s["pos"], datum=self.sensors.datum)),
            cov=[3.24e-4, 0, 0, 0, 3.24e-4, 0, 0, 0, 2.56e-4])
        m = NavSatFix()
        m.header.stamp = st
        m.header.frame_id = "imu_link"
        m.status.status = NavSatStatus.STATUS_FIX
        m.status.service = 0
        m.latitude, m.longitude, m.altitude = float(g["lat"]), float(g["lon"]), float(g["alt"])
        m.position_covariance = [float(c) for c in g["cov"]]
        m.position_covariance_type = NavSatFix.COVARIANCE_TYPE_DIAGONAL_KNOWN
        self.pub_gnss.publish(m)

    def report(self):
        self.get_logger().info(f"son 5 sn: {self.n_state} durum paketi ({self.n_state / 5:.0f} Hz), "
                               f"{self.n_joy} joy komutu" +
                               ("" if self.n_state else " — Isaac Sim 'python usv_sim.py --ros' ile çalışıyor mu?"))
        self.n_state = 0
        self.n_joy = 0
        if self.n_cloud[0]:
            m, a, b = self.n_cloud
            self.get_logger().info(f"LiDAR: {m} tarama, ortalama {a / m:.0f} -> {b / m:.0f} nokta "
                                   f"(su ayıklandı: %{100 * (1 - b / max(a, 1)):.0f})")
            self.n_cloud = [0, 0, 0]


def main():
    rclpy.init()
    node = UsvRosBridge()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.link.close()
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
