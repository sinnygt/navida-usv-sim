#!/usr/bin/env python3
"""
heading_speed_overlay_node.py - YALNIZ SİMÜLASYON. usv_gnc/heading_speed_node.py'nin kopyası + hız PID anti-windup.

Gerçek ~/ros2_ws değişmez. start_usv_sim.sh, PID_MODE verilince gerçek heading_speed_node sürecini yalnız o sim
oturumunda durdurur ve bunu aynı isim, topic, QoS ve parametrelerle başlatır.

Sorun (smoke_r01): ILOS pivotta linear.x = 0 gönderir, ama seyirde biriken hız integrali (Ki*I ~ +45) referans
sıfırken de ileri kuvvet ister; 272 sıfır hız komutunun 270'inde tau_x > 0. Çıkış ±200 sınırına hiç ulaşmadığı
için klasik (doyum tabanlı) anti-windup tek başına bunu çözmez.

pid_mode:
  baseline : orijinal davranış, birebir (testle doğrulanır)
  aw       : hız PID'inde
             1) pivot tutma: linear.x <= pivot_on iken pivot; integral çıkışa katılmaz ve güncellenmez.
                Pivottan çıkış linear.x >= pivot_off (histerezis). Girişte integral saklanır, çıkışta
                spd_pivot_restore oranında geri yüklenir (sürükleme pivottan sonra da aynı; 0 = sıfırla).
             2) koşullu integrasyon: integral, çıkışı etkin sınırın (üst max_surge_force, alt -spd_brake_limit)
                dışına iten yönde büyümez; hatayı azaltan yönde her zaman güncellenir.
             3) mod geçişlerinde türev sıçraması olmasın diye önceki hata sıfırlanmaz, güncel hataya eşitlenir.
             Yön PID'i, ILOS, Nav2, allocator ve fizik modeli değişmez.

Güvenlik: use_sim_time true değilse hiçbir şey yayınlamaz.
"""
import math

import rclpy
from rclpy.node import Node
from rclpy.qos import QoSPresetProfiles

from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry
from std_msgs.msg import Float64

_BEST_EFFORT = QoSPresetProfiles.SENSOR_DATA.value


class PID:
    """usv_gnc/heading_speed_node.py'deki sınıfın birebir kopyası (baseline)."""

    def __init__(self, kp, ki, kd, i_max=10.0):
        self.kp, self.ki, self.kd = kp, ki, kd
        self.i_max = i_max
        self._integral = 0.0
        self._prev_err = 0.0

    def update(self, error: float, dt: float) -> float:
        self._integral = max(-self.i_max,
                             min(self.i_max, self._integral + error * dt))
        d = (error - self._prev_err) / dt if dt > 1e-6 else 0.0
        self._prev_err = error
        return self.kp * error + self.ki * self._integral + self.kd * d

    def reset(self):
        self._integral = 0.0
        self._prev_err = 0.0


class SpeedPIDAW(PID):
    """Hız PID'i: pivot tutma + koşullu integrasyon. ROS'suz, test edilebilir."""

    def __init__(self, kp, ki, kd, i_max, out_hi, out_lo, pivot_on=0.01, pivot_off=0.05, restore=1.0):
        super().__init__(kp, ki, kd, i_max)
        self.out_hi, self.out_lo = out_hi, out_lo
        self.pivot_on, self.pivot_off = pivot_on, pivot_off
        self.restore = restore
        self.pivot = False
        self._saved = 0.0
        self.n_pivot = 0

    def step(self, u_ref_raw: float, error: float, dt: float) -> float:
        # pivot durumu (histerezis, ILOS'un ham linear.x'ine göre)
        if not self.pivot and u_ref_raw <= self.pivot_on:
            self.pivot = True
            self.n_pivot += 1
            self._saved = self._integral
            self._integral = 0.0
            self._prev_err = error
        elif self.pivot and u_ref_raw >= self.pivot_off:
            self.pivot = False
            self._integral = max(-self.i_max, min(self.i_max, self.restore * self._saved))
            self._prev_err = error

        d = (error - self._prev_err) / dt if dt > 1e-6 else 0.0
        self._prev_err = error
        if not self.pivot:
            cand = max(-self.i_max, min(self.i_max, self._integral + error * dt))
            u_cand = self.kp * error + self.ki * cand + self.kd * d
            winds_up = (u_cand > self.out_hi and cand > self._integral) or \
                       (u_cand < self.out_lo and cand < self._integral)
            if not winds_up:
                self._integral = cand
        return self.kp * error + self.ki * self._integral + self.kd * d


class HeadingSpeedNode(Node):

    def __init__(self):
        super().__init__('heading_speed_node')

        self.declare_parameter('hdg_kp',    80.0)
        self.declare_parameter('hdg_ki',     2.0)
        self.declare_parameter('hdg_kd',    10.0)
        self.declare_parameter('hdg_i_max', 30.0)
        self.declare_parameter('spd_kp',    50.0)
        self.declare_parameter('spd_ki',     5.0)
        self.declare_parameter('spd_kd',     2.0)
        self.declare_parameter('spd_i_max', 20.0)
        self.declare_parameter('max_surge_force', 200.0)
        self.declare_parameter('max_yaw_moment',  150.0)
        self.declare_parameter('surge_scale',      1.0)
        self.declare_parameter('max_surge_speed',  1.5)
        # overlay
        self.declare_parameter('pid_mode', 'baseline')
        # fren tarafı etkin sınır: 2 motor x 3.2 N geri / k (0.081 N per sanal N) ~ 79
        self.declare_parameter('spd_brake_limit', 79.0)
        self.declare_parameter('spd_pivot_on', 0.01)
        self.declare_parameter('spd_pivot_off', 0.05)
        self.declare_parameter('spd_pivot_restore', 1.0)

        g = lambda n: self.get_parameter(n).value
        self._mode = str(g('pid_mode'))
        if self._mode not in ('baseline', 'aw'):
            raise SystemExit(f'pid_mode bilinmiyor: {self._mode} (baseline|aw)')
        self._sim_ok = bool(g('use_sim_time'))
        if not self._sim_ok:
            self.get_logger().error('use_sim_time false: bu overlay yalnız simülasyon içindir, YAYIN YAPILMAYACAK')

        self._hdg_pid = PID(g('hdg_kp'), g('hdg_ki'), g('hdg_kd'), g('hdg_i_max'))
        self._f_max = g('max_surge_force')
        self._m_max = g('max_yaw_moment')
        if self._mode == 'baseline':
            self._spd_pid = PID(g('spd_kp'), g('spd_ki'), g('spd_kd'), g('spd_i_max'))
        else:
            self._spd_pid = SpeedPIDAW(g('spd_kp'), g('spd_ki'), g('spd_kd'), g('spd_i_max'),
                                       out_hi=self._f_max, out_lo=-abs(g('spd_brake_limit')),
                                       pivot_on=g('spd_pivot_on'), pivot_off=g('spd_pivot_off'),
                                       restore=g('spd_pivot_restore'))
        self._surge_scale = g('surge_scale')
        self._max_surge_speed = g('max_surge_speed')

        self._u_cur = 0.0
        self._prev_t = None

        self.create_subscription(Twist, '/cmd_vel', self._cmdvel_cb, 10)
        self.create_subscription(Odometry, 'odom', self._odom_cb, _BEST_EFFORT)
        self._pub_surge = self.create_publisher(Float64, 'gnc/surge_force', 10)
        self._pub_yaw = self.create_publisher(Float64, 'gnc/yaw_moment', 10)
        self.get_logger().info(f'[pid] overlay hazır: pid_mode={self._mode} sim={self._sim_ok}')

    def _cmdvel_cb(self, msg: Twist):
        now = self.get_clock().now().nanoseconds * 1e-9
        dt = (now - self._prev_t) if self._prev_t else 0.05
        dt = max(1e-6, min(dt, 0.2))
        self._prev_t = now

        e_hdg = msg.angular.z
        u_d = msg.linear.x * self._surge_scale
        u_d = max(-self._max_surge_speed, min(self._max_surge_speed, u_d))
        e_spd = u_d - self._u_cur

        tau_yaw = self._hdg_pid.update(e_hdg, dt)
        if self._mode == 'baseline':
            tau_surge = self._spd_pid.update(e_spd, dt)
        else:
            tau_surge = self._spd_pid.step(msg.linear.x, e_spd, dt)

        tau_surge = max(-self._f_max, min(self._f_max, tau_surge))
        tau_yaw = max(-self._m_max, min(self._m_max, tau_yaw))
        if not self._sim_ok:
            return
        self._pub_surge.publish(Float64(data=tau_surge))
        self._pub_yaw.publish(Float64(data=tau_yaw))

    def _odom_cb(self, msg: Odometry):
        self._u_cur = msg.twist.twist.linear.x


def main(args=None):
    rclpy.init(args=args)
    node = HeadingSpeedNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
