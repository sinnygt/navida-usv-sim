"""
usv_physics.py — Isaac Sim'den bağımsız USV hidrodinamik modeli (saf numpy).

İçerik:
  * WaveField   : JONSWAP spektrumlu, yönsel yayılımlı lineer (Airy) dalga alanı
  * VesselParams: WAM-V 16 tipi katamaran parametreleri (VRX referans değerleri)
  * USVDynamics : her fizik adımında tekneye etkiyen toplam kuvvet/torku hesaplar
      - nokta bazlı kaldırma kuvveti (dalga yüzeyine göre batma derinliği)
      - dalga parçacık hızına göre bağıl dikey sönüm (heave/roll/pitch)
      - Fossen tipi lineer + kuadratik sönüm (surge, sway, yaw, roll, pitch)
      - akıntı (bağıl hız üzerinden)
      - rüzgar sürüklemesi (yön bağımlı rüzgar alanı)
      - iki itici (diferansiyel sürüş), 1. dereceden motor gecikmesi,
        ileri/geri asimetrik itki eğrisi, pervane sudan çıkınca itki kesilir

Yerçekimi PhysX tarafından uygulanır; burada eklenmez.
Koordinatlar: dünya Z yukarı, gövde ekseni x ileri, y sol, z yukarı. Birimler SI.
"""
import numpy as np

G = 9.81
RHO_WATER = 1025.0
RHO_AIR = 1.225


# ----------------------------------------------------------------------------
# Yardımcılar
# ----------------------------------------------------------------------------
def quat_wxyz_to_rot(q):
    w, x, y, z = q
    n = np.sqrt(w * w + x * x + y * y + z * z)
    w, x, y, z = w / n, x / n, y / n, z / n
    return np.array([
        [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
        [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
        [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
    ])


def quat_wxyz_to_euler(q):
    """roll, pitch, yaw [rad]"""
    w, x, y, z = q
    roll = np.arctan2(2 * (w * x + y * z), 1 - 2 * (x * x + y * y))
    pitch = np.arcsin(np.clip(2 * (w * y - z * x), -1.0, 1.0))
    yaw = np.arctan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z))
    return roll, pitch, yaw


def wrap_pi(a):
    return (a + np.pi) % (2 * np.pi) - np.pi


def hull_bottom_z(p, x):
    """Duba tabanının x'teki yüksekliği. bow_rise_start tanımlıysa taban
    buruna doğru parabolik yükselir (V/kaşık burun), yoksa düz."""
    xs = getattr(p, "bow_rise_start", None)
    if xs is None:
        return p.pontoon_bottom_z * np.ones_like(np.asarray(x, float))
    xb = p.length / 2
    s = np.clip((np.asarray(x, float) - xs) / (xb - xs), 0.0, 1.0)
    top = p.pontoon_bottom_z + p.pontoon_height
    return p.pontoon_bottom_z + 0.85 * (top - p.pontoon_bottom_z) * s ** 2


# ----------------------------------------------------------------------------
# Dalga alanı
# ----------------------------------------------------------------------------
class WaveField:
    """Derin su lineer dalgaları, JONSWAP spektrumu.

    hs  : belirgin dalga yüksekliği [m]
    tp  : tepe periyodu [s]
    direction_deg : dalgaların ilerleme yönü (dünya x ekseninden, derece)
    """

    def __init__(self, hs=0.5, tp=4.0, direction_deg=0.0, n_components=24,
                 spread_deg=25.0, gamma=3.3, seed=1):
        self.hs = hs
        if hs <= 0.0:
            self.n = 0
            return
        rng = np.random.default_rng(seed)
        wp = 2 * np.pi / tp
        w = np.linspace(0.6 * wp, 3.0 * wp, n_components)
        dw = w[1] - w[0]
        sigma = np.where(w <= wp, 0.07, 0.09)
        r = np.exp(-((w - wp) ** 2) / (2 * sigma ** 2 * wp ** 2))
        s_pm = (5.0 / 16.0) * hs ** 2 * wp ** 4 * w ** -5 * np.exp(-1.25 * (wp / w) ** 4)
        s = (1 - 0.287 * np.log(gamma)) * s_pm * gamma ** r
        amp = np.sqrt(2 * s * dw)
        # kesik spektrumu tam Hs'ye ölçekle: Hs = 4*sqrt(m0), m0 = sum(a^2)/2
        amp *= (hs / 4.0) / np.sqrt(np.sum(amp ** 2) / 2.0)

        dirs = np.deg2rad(direction_deg) + np.deg2rad(spread_deg) * rng.uniform(-1, 1, n_components)
        k = w ** 2 / G
        self.n = n_components
        self.amp = amp
        self.w = w
        self.kx = k * np.cos(dirs)
        self.ky = k * np.sin(dirs)
        self.phase = rng.uniform(0, 2 * np.pi, n_components)

    def _theta(self, x, y, t):
        x = np.asarray(x, dtype=float)[..., None]
        y = np.asarray(y, dtype=float)[..., None]
        return self.kx * x + self.ky * y - self.w * t + self.phase

    def elevation(self, x, y, t):
        if self.n == 0:
            return np.zeros(np.broadcast(np.asarray(x), np.asarray(y)).shape)
        return np.sum(self.amp * np.cos(self._theta(x, y, t)), axis=-1)

    def vertical_velocity(self, x, y, t):
        """Yüzeyin dikey hızı d(eta)/dt."""
        if self.n == 0:
            return np.zeros(np.broadcast(np.asarray(x), np.asarray(y)).shape)
        return np.sum(self.amp * self.w * np.sin(self._theta(x, y, t)), axis=-1)


# ----------------------------------------------------------------------------
# Tekne parametreleri (WAM-V 16 — VRX wamv modelinden)
# ----------------------------------------------------------------------------
class VesselParams:
    mass = 180.0                          # kg
    inertia = (120.0, 393.0, 446.0)       # Ixx, Iyy, Izz [kg m^2]

    # geometri (gövde çerçevesi, orijin = ağırlık merkezi)
    length = 4.9                          # duba boyu [m]
    pontoon_width = 0.5
    pontoon_height = 0.5
    pontoon_y = 1.03                      # dubaların merkez hattı y=±1.03
    pontoon_bottom_z = -0.5               # duba tabanı
    deck_z = 0.45

    # kaldırma örnekleme ızgarası (duba başına)
    n_len = 14
    n_wid = 2
    # dikey bağıl hız sönümü, birim su hattı alanı başına [N s / m / m^2]
    heave_damping_per_area = 1200.0

    # Fossen/VRX sönüm katsayıları
    Xu, Xuu = 51.3, 72.4                  # surge
    Yv, Yvv = 40.0, 0.0                   # sway
    Kp = 50.0                             # roll
    Mq = 50.0                             # pitch
    Nr, Nrr = 400.0, 0.0                  # yaw
    # ek kütle (added mass) — ileri ve yanal ivmeye karşı
    Xu_dot = -0.0
    Yv_dot = -0.0

    # itici
    thruster_x = -2.373
    thruster_y = 1.027
    thruster_z = -0.72                    # pervane, duba tabanının altında
    thrust_fwd_max = 250.0                # N (tam ileri)
    thrust_rev_max = 100.0                # N (tam geri)
    motor_time_constant = 0.3             # s

    thrust_exponent = 2.0                 # itki = Tmax * |cmd|^n * sign(cmd)

    # rüzgar
    wind_cd = 1.1
    area_front = 1.2                      # su üstü önden izdüşüm alanı [m^2]
    area_side = 2.8                       # yandan izdüşüm alanı [m^2]
    windage_center = (-0.2, 0.0, 0.9)     # rüzgar basınç merkezi (gövde)

    # görsel ölçek (sahnedeki dikme, güverte vb. süs parçaları için)
    visual_scale = 1.0


class NavidaCatParams(VesselParams):
    """90 cm / 25 kg katamaran — bag verisinden tanımlanmış (sistem tanımlama).

    Bag'den tanımlananlar (otonom_test2 ile 10 s pencerelerle eğitildi, usv_lidar_otonom ile doğrulandı;
    20 s açık çevrim test RMSE: u 0.089 m/s, r 0.063 rad/s). Yeniden üretmek için: sysid/identify.py
        u' = 0.323*(fL+fR) - 0.335*|u|u
        r' = 0.488*(fR-fL) - 1.754*r - 2.062*|r|r
        f(x) = x (x>=0), 0.4*x (x<0)     -> geri itki ileri itkinin %40'ı
        komut gecikmesi ~0 (20 Hz çözünürlükte)
    Geometri CAD çiziminden: 993 x 999 x 641 mm (boy x en x yükseklik).
    Dubalar: üstten mercek (iki uç sivri), önden V/kadeh kesit, ~190 mm en, ~340 mm yükseklik,
    merkezleri y = ±0.40 m; iticiler dubaların kıç ucunda, omurga hizasında.
        Izz etkin = Tmax*d / 0.488 = 8.1*0.40/0.488 ≈ 6.6 kg m^2 (ek kütle dahil).

    Aralık 2026 yeniden doğrulama (sysid/identify_v2.py, 6 saha kaydı, yalnız AUTO bölümleri):
        Bu parametrelerle 20 s açık çevrim tekrar oynatmada u RMSE 0.09-0.13 m/s, ortalama hız sapması
        kayıt başına -0.05..+0.05 m/s (dolu batarya). Serbest yeniden kestirim (leave-one-out) daha iyi
        sonuç vermedi; itki ve sönüm katsayıları değiştirilmedi.
        Batarya: boş bataryalı nav_plan kaydında (14.4-17.8 V) hız -0.12 m/s düşük; itki ~ (V/18.5)^2
        ölçeklemesi bunu 0.22 -> 0.15 m/s RMSE'ye indiriyor -> USVDynamics(battery_v=...).
        Bozucu: modelin açıklayamadığı ivme saha kayıtlarında std 0.07 m/s^2 (~1.8 N) surge,
        0.15 rad/s^2 (~1.0 N m) yaw, korelasyon süresi ~1 s -> USVDynamics(disturb=1.0).
    """
    battery_v_ref = 18.5                  # itki katsayılarının geçerli olduğu voltaj
    thrust_voltage_exp = 2.0              # itki ~ (V / V_ref)^n
    disturb_force_std = 1.8               # N, surge (gövde x), disturb=1.0 iken
    disturb_sway_std = 1.0                # N, sway (varsayım: surge'ün ~yarısı)
    disturb_moment_std = 1.0              # N m, yaw
    disturb_tau = 1.0                     # s, Ornstein-Uhlenbeck korelasyon süresi
    mass = 25.0
    thruster_y = 0.40                     # CAD: duba merkez hattı
    thrust_fwd_max = 0.323 * 25.0         # 8.1 N / motor
    thrust_rev_max = 0.4 * thrust_fwd_max  # 3.2 N / motor
    thrust_exponent = 1.0                 # bag: komuta lineer
    motor_time_constant = 0.05
    inertia = (2.4, 2.0, thrust_fwd_max * thruster_y / 0.488)   # Izz ≈ 6.6 (etkin)

    hull_shape = "lens_v"                 # istasyon bazlı kesit kaldırma modeli
    length = 0.993
    pontoon_width = 0.212                 # CAD önden: en geniş yer
    pontoon_height = 0.31                 # CAD önden: omurga ucu -> duba üstü
    pontoon_y = 0.397                     # CAD: merkezler arası ~795 mm
    pontoon_bottom_z = -0.20              # omurga (gövde orijini ~ su hattı civarı)
    deck_z = 0.11                         # duba üst yüzü
    section_exponent = 0.5                # (section_table yoksa kullanılır)
    # CAD önden görünüşten ölçülen kesit: (h/H, b/B) — altta ince omurga kanadı, üstte dik duvar
    section_table = [(0.00, 0.00), (0.03, 0.08), (0.05, 0.10), (0.10, 0.13), (0.15, 0.17), (0.20, 0.23),
                     (0.25, 0.30), (0.30, 0.46), (0.35, 0.62), (0.40, 0.70), (0.45, 0.80), (0.50, 0.87),
                     (0.55, 0.93), (0.60, 0.94), (0.65, 0.98), (0.70, 1.00), (0.90, 1.00), (0.95, 0.98),
                     (1.00, 0.96)]
    bow_rise_start = 0.15                 # omurga bu x'ten sonra buruna doğru yükselir
    hull_x_offset = 0.041                 # gövde geometrisi ağırlık merkezine göre bu kadar önde
                                          # (LCG = LCB; batarya/iticiler kıçta)
    n_len = 16
    n_wid = 1
    heave_damping_per_area = 600.0
    # üst yapı (görsel)
    pod_center = (0.091, 0.0, 0.318)      # CAD: hull merkezinin ~5 cm önünde; üstü omurgadan 641 mm
    pod_size = (0.60, 0.42, 0.245)        # boy, en, yükseklik (CAD)
    arm_x = 0.141                         # CAD üstten: kollar hull merkezinin ~10 cm önünde
    arm_width = 0.20                      # CAD üstten: yassı kol eni

    Xu, Xuu = 0.0, 0.335 * 25.0           # 8.4 N s^2/m^2
    Yv, Yvv = 10.0, 30.0                  # VARSAYIM (sway bag'de zayıf uyarılmış)
    Kp = 1.0
    Mq = 1.0
    Nr = 1.754 * inertia[2]               # ≈ 10.5
    Nrr = 2.062 * inertia[2]              # ≈ 12.3

    thruster_x = -0.47
    thruster_z = -0.15

    area_front = 0.18
    area_side = 0.26
    windage_center = (0.05, 0.0, 0.30)
    visual_scale = 0.9 / 4.9

    # sensörler (gövde çerçevesi). base_link, bag'deki tf_static (base_link->rslidar = 0.55, 0, 0.92) LiDAR'ı
    # direk tepesine oturtacak şekilde seçildi; ZED de aynı TF'e göre (0.55, 0, 0.82) -> direkte, LiDAR'ın 10 cm altı.
    lidar_pos = (0.30, 0.0, 0.60)         # pod'un ön üstünde kısa direk (fotoğraf)
    base_link_offset = (lidar_pos[0] - 0.55, 0.0, lidar_pos[2] - 0.92)   # (-0.25, 0, -0.32): gövde orijinine göre
    camera_pos = (base_link_offset[0] + 0.55, 0.0, base_link_offset[2] + 0.82)   # (0.30, 0, 0.50)


VESSELS = {"navida": NavidaCatParams, "wamv": VesselParams}


# ----------------------------------------------------------------------------
# Dinamik model
# ----------------------------------------------------------------------------
class USVDynamics:
    def __init__(self, params=None, waves=None,
                 wind_speed=0.0, wind_dir_deg=0.0,
                 current_speed=0.0, current_dir_deg=0.0,
                 battery_v=None, disturb=0.0, disturb_seed=1):
        self.p = params or VesselParams()
        # batarya voltajı: None -> referans voltaj (ölçek 1)
        vref = getattr(self.p, "battery_v_ref", None)
        if battery_v and vref:
            self.thrust_scale = (battery_v / vref) ** getattr(self.p, "thrust_voltage_exp", 2.0)
        else:
            self.thrust_scale = 1.0
        # saha seviyesinde bozucu (gövde çerçevesi surge/sway kuvveti + yaw momenti, OU süreci)
        self.disturb = float(disturb or 0.0)
        self._drng = np.random.default_rng(disturb_seed)
        self._dstate = np.zeros(3)
        self._dstd = self.disturb * np.array([getattr(self.p, "disturb_force_std", 0.0),
                                              getattr(self.p, "disturb_sway_std", 0.0),
                                              getattr(self.p, "disturb_moment_std", 0.0)])
        self._dtau = getattr(self.p, "disturb_tau", 1.0)
        self.waves = waves or WaveField(hs=0.0)
        self.wind = wind_speed * np.array([np.cos(np.deg2rad(wind_dir_deg)),
                                           np.sin(np.deg2rad(wind_dir_deg)), 0.0])
        self.current = current_speed * np.array([np.cos(np.deg2rad(current_dir_deg)),
                                                 np.sin(np.deg2rad(current_dir_deg)), 0.0])
        self.motor = np.zeros(2)          # [sol, sağ] gerçekleşen komut
        self._build_buoyancy_points()
        self.last = {}

    def _build_lens_stations(self):
        """Mercek planlı, V/kadeh kesitli dubalar: her duba boyunca istasyonlar.
        Kesit genişliği b(h) = W f(x) (h/H)^n  ->  batmış alan A(d) = k d^(n+1),
        k = W f(x) / ((n+1) H^n). Omurga burunda yükselir (hull_bottom_z)."""
        p = self.p
        xs = (np.arange(p.n_len) + 0.5) / p.n_len * p.length - p.length / 2
        f = np.clip(1.0 - (2 * xs / p.length) ** 2, 0.03, None)          # mercek planı
        zk = hull_bottom_z(p, xs)
        H = (p.pontoon_bottom_z + p.pontoon_height) - zk
        H0 = p.pontoon_height
        # kesit tablosu: b(η), B(η)=∫b, M(η)=∫ηb   (η = h/H0)
        tab = np.array(getattr(p, "section_table", None) or
                       [(e, e ** p.section_exponent) for e in np.linspace(0, 1, 41)])
        self.eta = np.linspace(0, 1, 401)
        self.bn = np.interp(self.eta, tab[:, 0], tab[:, 1])
        de = self.eta[1] - self.eta[0]
        self.Bc = np.concatenate([[0], np.cumsum((self.bn[1:] + self.bn[:-1]) / 2 * de)])
        em = self.eta * self.bn
        self.Mc = np.concatenate([[0], np.cumsum((em[1:] + em[:-1]) / 2 * de)])
        k = p.pontoon_width * f   # istasyon genişlik ölçeği (W f)
        pts, ks, hs = [], [], []
        off = getattr(p, "hull_x_offset", 0.0)
        for yc in (p.pontoon_y, -p.pontoon_y):
            for x, z, kk, hh in zip(xs, zk, k, H):
                pts.append((x + off, yc, z)); ks.append(kk); hs.append(hh)
        self.lens = True
        self.b_pts = np.array(pts)
        self.s_k = np.array(ks)
        self.s_dx = p.length / p.n_len
        self.b_maxdepth = np.array(hs)
        self.b_area = None
        self.thr_pts = np.array([[p.thruster_x + off, p.thruster_y, p.thruster_z],
                                 [p.thruster_x + off, -p.thruster_y, p.thruster_z]])

    def _build_buoyancy_points(self):
        p = self.p
        self.lens = False
        if getattr(p, "hull_shape", None) == "lens_v":
            return self._build_lens_stations()
        xs = (np.arange(p.n_len) + 0.5) / p.n_len * p.length - p.length / 2
        ys_local = (np.arange(p.n_wid) + 0.5) / p.n_wid * p.pontoon_width - p.pontoon_width / 2
        pts = []
        for yc in (p.pontoon_y, -p.pontoon_y):
            for x in xs:
                for yl in ys_local:
                    pts.append((x, yc + yl, hull_bottom_z(p, x)))
        self.b_pts = np.array(pts)
        self.b_area = p.length * p.pontoon_width / (p.n_len * p.n_wid)
        # her noktanın batabileceği en büyük derinlik (taban -> güverte)
        self.b_maxdepth = (p.pontoon_bottom_z + p.pontoon_height) - self.b_pts[:, 2]
        self.thr_pts = np.array([[p.thruster_x, p.thruster_y, p.thruster_z],
                                 [p.thruster_x, -p.thruster_y, p.thruster_z]])

    def thrust_curve(self, cmd):
        p = self.p
        mag = np.abs(cmd) ** p.thrust_exponent
        return self.thrust_scale * np.where(cmd >= 0, p.thrust_fwd_max * mag, -p.thrust_rev_max * mag)

    def compute_wrench(self, pos, quat_wxyz, lin_vel, ang_vel, t, cmd, dt):
        """Dünya çerçevesinde (ağırlık merkezine göre) toplam kuvvet ve tork.

        cmd: [sol, sağ] itici komutu, -1..1
        """
        p = self.p
        pos = np.asarray(pos, float)
        v = np.asarray(lin_vel, float)
        w = np.asarray(ang_vel, float)
        R = quat_wxyz_to_rot(quat_wxyz)

        F = np.zeros(3)
        T = np.zeros(3)

        # --- kaldırma kuvveti + dikey sönüm ---
        r_pts = self.b_pts @ R.T                       # COM'a göre dünya ofsetleri
        w_pts = pos + r_pts                            # dünya konumları
        eta = self.waves.elevation(w_pts[:, 0], w_pts[:, 1], t)
        deta = self.waves.vertical_velocity(w_pts[:, 0], w_pts[:, 1], t)
        depth = np.clip(eta - w_pts[:, 2], 0.0, self.b_maxdepth)
        wet = depth > 0.0
        v_pts = v + np.cross(w, r_pts)
        if self.lens:
            # istasyon bazlı kesit (tablo): A(d) = W f H0 B(d/H0), su hattı genişliği W f b(d/H0)
            H0 = p.pontoon_height
            e = depth / H0
            Bv = np.interp(e, self.eta, self.Bc)
            area = self.s_k * H0 * Bv
            wl_width = self.s_k * np.interp(e, self.eta, self.bn)
            fz = RHO_WATER * G * area * self.s_dx
            fz -= wet * p.heave_damping_per_area * wl_width * self.s_dx * (v_pts[:, 2] - deta)
            # kuvvet, batmış kesitin ağırlık merkezinden uygulanır (omurga + h_c)
            hc = H0 * np.interp(e, self.eta, self.Mc) / np.maximum(Bv, 1e-9)
            r_pts = r_pts + np.outer(hc, R[:, 2])
        else:
            fz = RHO_WATER * G * self.b_area * depth
            fz -= wet * p.heave_damping_per_area * self.b_area * (v_pts[:, 2] - deta)
        f_pts = np.zeros_like(r_pts)
        f_pts[:, 2] = fz
        F += f_pts.sum(axis=0)
        T += np.cross(r_pts, f_pts).sum(axis=0)
        wet_frac = wet.mean()

        # --- hidrodinamik sönüm (gövde çerçevesi, akıntıya göre bağıl) ---
        v_rel_b = R.T @ (v - self.current)
        w_b = R.T @ w
        u, vv = v_rel_b[0], v_rel_b[1]
        pr, q, r = w_b
        f_b = np.array([-(p.Xu + p.Xuu * abs(u)) * u,
                        -(p.Yv + p.Yvv * abs(vv)) * vv,
                        0.0]) * wet_frac
        t_b = np.array([-p.Kp * pr,
                        -p.Mq * q,
                        -(p.Nr + p.Nrr * abs(r)) * r]) * wet_frac
        F += R @ f_b
        T += R @ t_b

        # --- rüzgar ---
        v_air = self.wind - v
        v_air[2] = 0.0
        sp = np.linalg.norm(v_air)
        if sp > 1e-3:
            v_air_b = R.T @ v_air
            beta = np.arctan2(v_air_b[1], v_air_b[0])
            area = p.area_front * abs(np.cos(beta)) + p.area_side * abs(np.sin(beta))
            f_wind = 0.5 * RHO_AIR * p.wind_cd * area * sp * v_air
            r_w = R @ np.array(p.windage_center)
            F += f_wind
            T += np.cross(r_w, f_wind)

        # --- iticiler ---
        cmd = np.clip(np.asarray(cmd, float), -1.0, 1.0)
        a = 1.0 - np.exp(-dt / p.motor_time_constant)
        self.motor += a * (cmd - self.motor)
        thrust = self.thrust_curve(self.motor)
        r_thr = self.thr_pts @ R.T
        w_thr = pos + r_thr
        eta_thr = self.waves.elevation(w_thr[:, 0], w_thr[:, 1], t)
        submerged = w_thr[:, 2] < eta_thr
        fwd = R[:, 0]
        for i in range(2):
            if submerged[i]:
                f_t = thrust[i] * fwd
                F += f_t
                T += np.cross(r_thr[i], f_t)

        # --- saha bozucusu (OU: d' = -d/tau + std*sqrt(2/tau)*beyaz gürültü) ---
        f_d = np.zeros(3)
        if self.disturb > 0.0 and dt > 0.0:
            ad = np.exp(-dt / self._dtau)
            self._dstate = ad * self._dstate + np.sqrt(1.0 - ad * ad) * self._dstd * self._drng.standard_normal(3)
            f_d = self._dstate * wet_frac
            F += R @ np.array([f_d[0], f_d[1], 0.0])
            T += R @ np.array([0.0, 0.0, f_d[2]])

        th_app = thrust * submerged
        self.last = dict(X_dist=float(f_d[0]), N_dist=float(f_d[2]), wet_frac=wet_frac, thrust=th_app,
                         eta_here=float(self.waves.elevation(pos[0], pos[1], t)),
                         # gövde çerçevesi, ağırlık merkezine göre (debug: /sim/debug/actuation)
                         X_thr=float(th_app.sum()), N_thr=float(-(self.thr_pts[:, 1] * th_app).sum()),
                         X_damp=float(f_b[0]), N_damp=float(t_b[2]),
                         F_body=R.T @ F, T_body=R.T @ T)
        return F, T
