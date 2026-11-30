"""
bridge_core.py — ROS'tan bağımsız köprü çekirdeği: koordinat dönüşümleri, sensör modelleri, joy eşlemesi.
usv_ros_bridge.py bunu kullanır; burada test edilebilsin diye rclpy içermez.

Gerçek tekneden (bag) çıkarılan sözleşmeler:
  /odom            nav_msgs/Odometry, frame 'odom' -> 'base_link'; konum yerel ENU, z = deniz seviyesine göre
                   yükseklik (~37 m); yönelim ENU; twist GÖVDE çerçevesinde; ~393 Hz
  /tf              odom -> base_link (aynı poz); map -> odom sabit birim (tf_static)
  /imu/data        sensor_msgs/Imu, frame 'imu_link' (base_link ile çakışık); yönelim ENU, ivme yerçekimi dahil
  /gnss            sensor_msgs/NavSatFix, frame 'imu_link', ~4 Hz, status 0, kovaryans tipi 2 (diyagonal)
  /gnss_pose       geometry_msgs/PoseStamped: position = (enlem, boylam, yükseklik), orientation = yönelim
  /filter/twist    TwistStamped: doğrusal hız DÜNYA (ENU) çerçevesinde
  /filter/euler    Vector3Stamped: roll, pitch, yaw DERECE
  /filter/positionlla, /filter/quaternion, /filter/velocity (ENU)
  /gnc/ap_joy_auto sensor_msgs/Joy: axes[0] = sol motor, -axes[2] = sağ motor (−1..1); axes[1], axes[3] = NaN
"""
import math

import numpy as np

# Parkur coğrafi orijini (course.DEFAULT_ORIGIN ile aynı): bag'deki ilk /gnss örneği
DEFAULT_DATUM = (41.2049738, 29.1314930, 37.1)

# base_link -> sensör statik dönüşümleri (bag /tf_static)
STATIC_TF = [
    ("base_link", "imu_link", (0.0, 0.0, 0.0), (0.0, 0.0, 0.0, 1.0)),
    ("base_link", "rslidar", (0.55, 0.0, 0.92), (0.663135442658876, 2.4358324922010053e-06,
                                                 0.7484994219611155, -2.7493918966180784e-06)),
    ("base_link", "zed_camera_link", (0.55, 0.0, 0.82), (0.0, 0.0, 0.0, 1.0)),
    # ZED 1 sol objektif + optik çerçeve (zed_wrapper adlandırması; sim görüntüleri bu çerçevede yayınlanır)
    ("zed_camera_link", "zed_left_camera_frame", (0.0, 0.06, 0.0), (0.0, 0.0, 0.0, 1.0)),
    ("zed_left_camera_frame", "zed_left_camera_optical_frame", (0.0, 0.0, 0.0), (-0.5, 0.5, -0.5, 0.5)),
    ("map", "odom", (0.0, 0.0, 0.0), (0.0, 0.0, 0.0, 1.0)),
]


def enu_to_lla(x, y, z, datum=DEFAULT_DATUM):
    """Yerel ENU -> enlem/boylam/yükseklik (course.enu_to_latlon ile aynı düz-dünya yaklaşımı)."""
    lat0, lon0, alt0 = datum
    lat = lat0 + y / 111320.0
    lon = lon0 + x / (111320.0 * math.cos(math.radians(lat0)))
    return lat, lon, alt0 + z


def lla_to_enu(lat, lon, alt, datum=DEFAULT_DATUM):
    lat0, lon0, alt0 = datum
    return ((lon - lon0) * 111320.0 * math.cos(math.radians(lat0)), (lat - lat0) * 111320.0, alt - alt0)


def rot_wxyz(q):
    w, x, y, z = q
    n = math.sqrt(w * w + x * x + y * y + z * z)
    w, x, y, z = w / n, x / n, y / n, z / n
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def euler_deg(q):
    w, x, y, z = q
    roll = math.atan2(2 * (w * x + y * z), 1 - 2 * (x * x + y * y))
    pitch = math.asin(max(-1.0, min(1.0, 2 * (w * y - z * x))))
    yaw = math.atan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z))
    return math.degrees(roll), math.degrees(pitch), math.degrees(yaw)


def quat_mul(a, b):
    w1, x1, y1, z1 = a
    w2, x2, y2, z2 = b
    return (w1 * w2 - x1 * x2 - y1 * y2 - z1 * z2, w1 * x2 + x1 * w2 + y1 * z2 - z1 * y2,
            w1 * y2 - x1 * z2 + y1 * w2 + z1 * x2, w1 * z2 + x1 * y2 - y1 * x2 + z1 * w2)


def small_rot_quat(rx, ry, rz):
    """Küçük açılı (rad) dönme quaternion'u (w, x, y, z)."""
    a = math.sqrt(rx * rx + ry * ry + rz * rz)
    if a < 1e-12:
        return (1.0, 0.0, 0.0, 0.0)
    s = math.sin(a / 2) / a
    return (math.cos(a / 2), rx * s, ry * s, rz * s)


def joy_to_lr(axes):
    """Joy eksenleri -> (sol, sağ). NaN ve eksik eksenler 0 sayılır."""
    def ax(i):
        if axes is None or i >= len(axes):
            return 0.0
        v = float(axes[i])
        return 0.0 if math.isnan(v) else max(-1.0, min(1.0, v))
    return ax(0), -ax(2)


def stamp(t):
    """Saniye -> (sec, nanosec); yuvarlama taşmasında saniyeyi artırır (zaman asla geri gitmez)."""
    ns_total = int(round(t * 1e9))
    return ns_total // 1000000000, ns_total % 1000000000


class SensorModel:
    """Xsens benzeri INS + RTK GNSS gürültü modeli. Varsayılanlar MTi-680G sınıfı bir cihaza göre
    tahmindir; bag'deki GNSS kovaryansı (σ ≈ 1,8 cm yatay) ile uyumludur."""

    def __init__(self, seed=0, gyro_sigma=0.0025, acc_sigma=0.015, att_sigma_deg=(0.1, 0.1, 0.4),
                 gnss_sigma_h=0.018, gnss_sigma_v=0.016, vel_sigma=0.01, datum=DEFAULT_DATUM):
        self.rng = np.random.default_rng(seed)
        self.gyro_sigma = gyro_sigma
        self.acc_sigma = acc_sigma
        self.att_sigma = np.radians(att_sigma_deg)
        self.gnss_sigma_h = gnss_sigma_h
        self.gnss_sigma_v = gnss_sigma_v
        self.vel_sigma = vel_sigma
        self.datum = datum
        self._att_bias = self.rng.normal(0, 1, 3) * self.att_sigma   # yavaş değişen yönelim hatası
        self._gnss_walk = np.zeros(3)

    def ground_truth(self, s):
        """Gürültüsüz odometri: konum (x, y, z_abs), quat wxyz, v_body, w_body, v_world."""
        R = rot_wxyz(s["quat"])
        v_w = np.array(s["v_world"])
        w_w = np.array(s["w_world"])
        x, y, z = s["pos"]
        return dict(pos=(x, y, self.datum[2] + z), quat=tuple(s["quat"]),
                    v_body=tuple(R.T @ v_w), w_body=tuple(R.T @ w_w), v_world=tuple(v_w))

    def odom(self, s, noisy=False):
        g = self.ground_truth(s)
        if not noisy:
            return g
        n = self.rng.normal
        g["pos"] = tuple(np.array(g["pos"]) + n(0, [self.gnss_sigma_h, self.gnss_sigma_h, self.gnss_sigma_v]))
        g["v_body"] = tuple(np.array(g["v_body"]) + n(0, self.vel_sigma, 3))
        g["w_body"] = tuple(np.array(g["w_body"]) + n(0, self.gyro_sigma, 3))
        g["quat"] = self.attitude(s["quat"])
        return g

    def attitude(self, quat_wxyz):
        self._att_bias = 0.999 * self._att_bias + 0.001 * self.rng.normal(0, 1, 3) * self.att_sigma * 30
        e = self._att_bias + self.rng.normal(0, 1, 3) * self.att_sigma * 0.2
        return quat_mul(tuple(quat_wxyz), small_rot_quat(*e))

    def imu(self, s):
        R = rot_wxyz(s["quat"])
        gyro = R.T @ np.array(s["w_world"]) + self.rng.normal(0, self.gyro_sigma, 3)
        acc = np.array(s["f_body"]) + self.rng.normal(0, self.acc_sigma, 3)
        return dict(quat=self.attitude(s["quat"]), gyro=tuple(gyro), acc=tuple(acc))

    def gnss(self, s):
        self._gnss_walk = 0.995 * self._gnss_walk + self.rng.normal(0, 1, 3) * np.array(
            [self.gnss_sigma_h, self.gnss_sigma_h, self.gnss_sigma_v]) * 0.1
        x, y, z = np.array(s["pos"]) + self._gnss_walk + self.rng.normal(
            0, [self.gnss_sigma_h, self.gnss_sigma_h, self.gnss_sigma_v]) * 0.5
        lat, lon, alt = enu_to_lla(x, y, z, self.datum)
        cov = [self.gnss_sigma_h ** 2, 0, 0, 0, self.gnss_sigma_h ** 2, 0, 0, 0, self.gnss_sigma_v ** 2]
        return dict(lat=lat, lon=lon, alt=alt, cov=cov)

    def velocity_enu(self, s):
        return tuple(np.array(s["v_world"]) + self.rng.normal(0, self.vel_sigma, 3))
