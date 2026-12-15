# Allocation overlay (yalnız simülasyon)

Gerçek `~/ros2_ws` değişmez. Bu klasördeki düğüm, sim oturumunda `usv_gnc/thrust_allocator_node`
yerine (veya yanında izleyici olarak) çalışır. Saha teknesine taşınması ayrı bir karar ve ayrı bir adımdır.

## Neden

t1 ve t3 kayıtlarında pivot sırasında hız PID'i fren istiyor (τx < 0, örneklerin %97'si), ama mevcut
allocator ileri/geri itki asimetrisini (8.1 N / 3.2 N) bilmediği için ortak ölçeklemeden sonra
c_L = -1, c_R ≈ +0.88 çıkıyor ve fiziksel net kuvvet +3.6 N ileri oluyor. Ayrıntı: `analysis/offline_alloc.py`.

## Modlar (`allocation_mode`)

| Mod | Ne yapar |
|---|---|
| `baseline` (A) | Mevcut algoritma, birebir aynı (20 000 rastgele girdide fark 0) |
| `asym_scale` (B) | Fiziksel birimde, asimetrik sınırlara göre ortak ölçekleme; X:N oranı korunur |
| `surge_priority` (C) | Önce X_d, kalan aralık yaw'a. Tam ileri + tam yaw isteğinde yaw'ı aç bırakır (test 11) |
| `weighted` (D) | min w_x (X-X_d)² + (w_n/y²)(N-N_d)², kapalı form. `w_surge` varsayılan 30 |
| `brake_priority` (E) | Fren isteğinde (X_d < 0) C, diğer durumlarda B |

Sanal → fiziksel: X_d = k·τx, N_d = k·τn, k = 8.1/100 = 0.081. İleri bölgedeki küçük sinyal kazancı
baseline ile aynı kalır, PID kazançlarına dokunulmaz.

## Jetson'da (sim oturumu)

```bash
# varsayılan: gerçek allocator + yanında izleyici (/gnc/alloc_debug, komut yayınlamaz)
MISSION_FILE=~/usv_sim_link/mission_tum_corridor.yaml ~/usv_sim_link/start_usv_sim.sh
# gerçek allocator bu oturumda durdurulur, yerine overlay:
ALLOC_MODE=brake_priority MISSION_FILE=... ~/usv_sim_link/start_usv_sim.sh
ALLOC_MODE=weighted ALLOC_ARGS="-p w_surge:=10.0" MISSION_FILE=... ~/usv_sim_link/start_usv_sim.sh
```

Kontrol: `ros2 topic echo /gnc/alloc_debug --once` (ilk alan mod numarası: 0 A, 1 B, 2 C, 3 D, 4 E).
Kayıt (`record_run.sh`) artık `/gnc/alloc_debug`, `/gnc/ap_joy_auto` ve `/sim/debug/actuation` alır.

## Debug topic'leri

- `/gnc/alloc_debug` (Jetson, overlay): mode tau_x tau_n X_d N_d c_L c_R T_L T_R X N res_X res_N sat scale.
  T, X, N itici MODELİNDEN hesaplanır.
- `/sim/debug/actuation` (PC, köprü, 120 Hz): t dt cmd_L cmd_R motor_L motor_R T_L T_R X_thr N_thr
  X_damp N_damp Fx_b Fy_b Mz_b u v r. Isaac Sim'de GERÇEKTEN uygulanan itki ve kuvvetler (gövde ekseni).
  Güncel `usv_sim.py` + `usv_ros_bridge.py` gerekir; eski köprü yeni paketi sessizce yok sayar.

## Nav2 profilleri (`NAV2_PROFILE`, virgülle birden fazla, sırayla birleşir)

`nav2_profile.py`, kurulu `usv_bringup` paketinin bir kopyasını `~/.usv_sim_overlay/<profiller>` altında kurar
(dosyalar sembolik bağ, `config/nav2_params.yaml` birleştirilmiş). Profilde üst düzey `_map: {resolution: ...}` varsa
`maps/empty_map.yaml` aynı kapsam ve orijinle yeniden üretilir (global costmap çözünürlüğü static_layer'dan gelir).

| Profil | Değişiklik |
|---|---|
| `costmap_v2` | 20 m dış bariyerler kapalı, yumuşak şerit maliyeti (lane_long_falloff_m 3.0) açık, local inflation 2.0 m |
| `keep_disc` | `robot_inside_margin_m` 1.0 -> 0.0: tekne yaklaşınca duba diski costmap'ten silinmez |
| `fine_map` | Global costmap (planlayıcı) 1.0 -> 0.5 m; plan başındaki "kanca" yok olur |
| `lookahead_2`, `lookahead_3` | ILOS Δ 2 veya 3 m |

Davranış ağacı ayrı değişkenle seçilir: `NAV_BT=conditional` (varsayılan `stock`).
Önerilen (T7/T8): `ALLOC_MODE=brake_priority NAV2_PROFILE=costmap_v2,keep_disc,fine_map NAV_BT=conditional`.
