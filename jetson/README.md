# jetson/ — gerçek yığını simülasyona bağlayan Jetson tarafı

Bu klasör Jetson'da `~/usv_sim_link` olarak görünür (`~/navida-usv-sim/jetson`'a sembolik bağ).
Jetson'daki `ros2_ws`'e dokunmaz; sadece onu sensör sürücüleri ve ArduPilot olmadan, Isaac Sim'e bağlı başlatır.

| Dosya | İş |
| --- | --- |
| `start_usv_sim.sh` | Nav2 + usv_gnc + localization + duba detektörü/haritası (`use_sim_time`, `hitl:=true`), sonra görevi gönderir |
| `start_perception_sim.sh` | Kamera zinciri: Isaac ROS container'ında RT-DETR (ZED sürücüsü olmadan) + depth_fusion/renk. Sim kamerası `/image_rect` ve `/zed_node/...` yayınlar |
| `record_run.sh` | Koşuyu analiz için kaydeder (rosbag + mesaj tanımları + görev dosyası) → `~/usv_bags/`. PC'de `analysis/analyze_run.py` ile şekillere dönüşür |
| `send_waypoints.py` | Görev dosyasını odom'a çevirip `/mission_waypoints_cmd`'ye yollar (yer istasyonu GUI'si gibi → `waypoint_relay` → `/mission_status` ACTIVE → duba haritası dolar) |
| `mission_*.yaml` | Simin ürettiği görev dosyaları (`run_mission` biçimi). Sim her açılışta `~/usv_sim`'e de yazar |
| `overlay/` | YALNIZ SİM: allocation modları ve nav2 parametre profilleri. `ros2_ws`'e dokunmaz, build gerekmez. Ayrıntı: `overlay/README_overlay.md` |
| `github_hazirla.sh` | Tek seferlik: `ros2_ws`'i GitHub'a yüklemeye hazırlamak için kullanıldı (submodule + vendor_patches) |

## Temizlik (her oturumdan önce)

Önceki oturumdan kalan düğümler topic'leri ikiler ve koşuyu geçersiz kılar (T4, T4b). `start_usv_sim.sh` bunları bulursa durur.
Kısa yol: `~/usv_sim_link/run_jetson.sh cleanup` (aşağıdakilerin hepsi + doğrulama). Elle:
```bash
~/usv_sim_link/start_perception_sim.sh stop                                                        # Jetson
pkill -KILL -f "ros2_ws/install/|.usv_sim_overlay/|alloc_overlay_node.py|/opt/ros/humble/lib/nav2_"  # Jetson
ros2 daemon stop; ros2 daemon start                                                                # Jetson
pkill -f usv_sim.py; pkill -f usv_ros_bridge.py; pkill -f rviz2                                    # PC
```
Kod güncellemesi SSHFS takılırsa: PC'de `git push jetson:navida-usv-sim main:refs/remotes/origin/main`,
Jetson'da `cd ~/navida-usv-sim && git reset --hard origin/main`.

## Çalıştırma (tam kurulum, bu sırayla)

```bash
# 1  PC    sim (LiDAR + ZED)
cd ~/usv_sim && ./run_sensors.sh --sensors all --zed-frame-skip 2 --course corridor --wind 0 --current 0
# 2  PC    köprü (/clock, /filter/*, /imu/*; motor komutu /ap/joy)
cd ~/usv_sim && ./run_bridge_jetson.sh
# 3  Jetson  Isaac ROS container (zaten çalışıyorsa atla; terminal açık kalmalı)
bash /mnt/nova_ssd/workspaces/isaac_ros-dev/src/rtdetr_zed_tracker/scripts/_coldstart.sh
# 4  Jetson  RT-DETR (ZED sürücüsüz)
~/usv_sim_link/start_perception_sim.sh rtdetr
# 5  Jetson  depth_fusion + renk + overlay
~/usv_sim_link/start_perception_sim.sh fusion
# 5b Jetson  (isteğe bağlı) kayıt — görevden ÖNCE başlat, bitince Ctrl-C
~/usv_sim_link/record_run.sh corridor_t1
# 6  Jetson  gerçek yığın + görev (saha ayarları; önerilen sim ayarları için aşağıdaki T8 satırı)
MISSION_FILE=~/usv_sim_link/mission_tum_corridor.yaml ~/usv_sim_link/start_usv_sim.sh
# 7  PC    RViz (füzyon haritası, planlar, costmap, kamera kutuları)
source /opt/ros/humble/setup.bash && rviz2 -d ~/usv_sim/rviz/usv_sim.rviz --ros-args -p use_sim_time:=true
```

Görev bitince (tekne GN6'da):

```bash
# 8  Jetson  kayıt terminalinde Ctrl-C ("[kayıt] bitti: ..." satırını bekle)
# 9  PC    kaydı al ve analiz et (şekiller + metrikler -> <koşu>/analysis/)
rsync -a jetson:usv_bags/ ~/usv_bags/
RUN=$(ls -td ~/usv_bags/*/ | head -1); echo "$RUN"
python3 ~/usv_sim/analysis/analyze_run.py "$RUN" --course ~/usv_sim/parkur_corridor.json
```

Kapatma: Jetson'da `~/usv_sim_link/start_perception_sim.sh stop`, diğerleri Ctrl-C.

### Deney değişkenleri (yalnız bu oturum için, `ros2_ws` değişmez)

| Değişken | Varsayılan | Etki |
| --- | --- | --- |
| `ALLOC_MODE` | boş: gerçek `thrust_allocator_node` + yanında izleyici (`/gnc/alloc_debug`) | `baseline`, `asym_scale`, `surge_priority`, `weighted`, `brake_priority`: gerçek allocator bu oturumda durdurulur, yerine `overlay/alloc_overlay_node.py` |
| `ALLOC_ARGS` | boş | Ek parametre, örn. `"-p w_surge:=10.0"` |
| `NAV2_PROFILE` | boş | `overlay/nav2_profiles/<ad>.yaml` değişiklikleri (virgülle birden fazla). `costmap_v2`: 20 m duvarlar kapalı, yumuşak şerit maliyeti açık, local inflation 2.0 m. `keep_disc`: tekne yaklaşınca duba diski silinmez (robot_inside_margin_m 0). `fine_map`: global costmap (planlayıcı) 0.5 m; boş harita aynı kapsamla yeniden üretilir. `lookahead_2`, `lookahead_3`: ILOS Δ |
| `NAV_BT` | `stock` | `conditional`: usv_bringup'ın koşullu navigate_to_pose ağacı (yalnız hedef değişince / yol geçersizleşince planlar). `stock` duvar saatine göre saniyede bir planlar |

Kullanılan ayarlar (`run_config.yaml`, varsa üretilen `nav2_params_used.yaml`) kayıt klasörüne `run_config/` olarak kopyalanır.

```bash
# 2x2 parkur karşılaştırması (her biri ayrı oturum; önce record_run.sh)
MISSION_FILE=~/usv_sim_link/mission_tum_corridor.yaml ~/usv_sim_link/start_usv_sim.sh                                          # T3 baseline
ALLOC_MODE=brake_priority MISSION_FILE=~/usv_sim_link/mission_tum_corridor.yaml ~/usv_sim_link/start_usv_sim.sh                 # T4
NAV2_PROFILE=costmap_v2 MISSION_FILE=~/usv_sim_link/mission_tum_corridor.yaml ~/usv_sim_link/start_usv_sim.sh                   # T5
ALLOC_MODE=brake_priority NAV2_PROFILE=costmap_v2 MISSION_FILE=~/usv_sim_link/mission_tum_corridor.yaml ~/usv_sim_link/start_usv_sim.sh   # T6
ALLOC_MODE=brake_priority NAV2_PROFILE=costmap_v2,keep_disc,fine_map NAV_BT=conditional MISSION_FILE=~/usv_sim_link/mission_tum_corridor.yaml ~/usv_sim_link/start_usv_sim.sh   # T7 / T8 (önerilen; görevi elle: SEND_MISSION=false + send_waypoints.py)
```

Kontrol: `ros2 topic echo /gnc/alloc_debug --once` (ilk alan: 0 A, 1 B, 2 C, 3 D, 4 E).

`MISSION_MODE=run_mission` eski yolu kullanır (dikkat: `/mission_status` yayınlamaz, `buoy_mapper` haritalamaz).
`SEND_MISSION=false` görevi göndermez; `USE_RVIZ=true` Jetson'da RViz açar.

## Güncelleme (PC'den, Jetson'da kimlik doğrulaması gerekmez)

```bash
cd ~/usv_sim && git add -A && git commit -m "..." && git push
git -C ~/jetson/navida-usv-sim pull     # Jetson'daki kopya PC'deki ~/usv_sim'den çeker (SSHFS üzerinden)
```

## run_jetson.sh (toplu koşu yardımcısı)

PC'deki `run/run.py` bunu ssh ile çağırır; elle de kullanılabilir: `cleanup`, `container`, `perception`,
`wait_topic TOPIC SN`, `stack KEY=VAL...`, `wait_ready SN`, `record AD GÖREV.yaml`, `stop_record`, `stop_stack`, `version`.
Arka plan süreçlerinin logları `~/usv_bags/run_logs/`. Ayrıntı: `../run/README.md`.
