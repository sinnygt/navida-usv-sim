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
| `github_hazirla.sh` | Tek seferlik: `ros2_ws`'i GitHub'a yüklemeye hazırlamak için kullanıldı (submodule + vendor_patches) |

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
# 6  Jetson  gerçek yığın + görev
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

`MISSION_MODE=run_mission` eski yolu kullanır (dikkat: `/mission_status` yayınlamaz, `buoy_mapper` haritalamaz).
`SEND_MISSION=false` görevi göndermez; `USE_RVIZ=true` Jetson'da RViz açar.

## Güncelleme (PC'den, Jetson'da kimlik doğrulaması gerekmez)

```bash
cd ~/usv_sim && git add -A && git commit -m "..." && git push
git -C ~/jetson/navida-usv-sim pull     # Jetson'daki kopya PC'deki ~/usv_sim'den çeker (SSHFS üzerinden)
```
