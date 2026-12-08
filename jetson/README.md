# jetson/ — gerçek yığını simülasyona bağlayan Jetson tarafı

Bu klasör Jetson'da `~/usv_sim_link` olarak görünür (`~/navida-usv-sim/jetson`'a sembolik bağ).
Jetson'daki `ros2_ws`'e dokunmaz; sadece onu sensör sürücüleri ve ArduPilot olmadan, Isaac Sim'e bağlı başlatır.

| Dosya | İş |
| --- | --- |
| `start_usv_sim.sh` | Nav2 + usv_gnc + localization + duba detektörü/haritası (`use_sim_time`, `hitl:=true`), sonra görevi gönderir |
| `start_perception_sim.sh` | Kamera zinciri: Isaac ROS container'ında RT-DETR (ZED sürücüsü olmadan) + depth_fusion/renk. Sim kamerası `/image_rect` ve `/zed_node/...` yayınlar |
| `send_waypoints.py` | Görev dosyasını odom'a çevirip `/mission_waypoints_cmd`'ye yollar (yer istasyonu GUI'si gibi → `waypoint_relay` → `/mission_status` ACTIVE → duba haritası dolar) |
| `mission_*.yaml` | Simin ürettiği görev dosyaları (`run_mission` biçimi). Sim her açılışta `~/usv_sim`'e de yazar |
| `github_hazirla.sh` | Tek seferlik: `ros2_ws`'i GitHub'a yüklemeye hazırlamak için kullanıldı (submodule + vendor_patches) |

## Çalıştırma

```bash
# PC: önce sim, sonra köprü
cd ~/usv_sim && ./run_sensors.sh --sensors all --zed-frame-skip 2 --course corridor --wind 0 --current 0
cd ~/usv_sim && ./run_bridge_jetson.sh
# Jetson — kamera zinciri (container açık değilse önce _coldstart.sh, ayrı terminalde)
~/usv_sim_link/start_perception_sim.sh rtdetr      # terminal A
~/usv_sim_link/start_perception_sim.sh fusion      # terminal B
# Jetson — gerçek yığın
MISSION_FILE=~/usv_sim_link/mission_tum_corridor.yaml ~/usv_sim_link/start_usv_sim.sh
```

`MISSION_MODE=run_mission` eski yolu kullanır (dikkat: `/mission_status` yayınlamaz, `buoy_mapper` haritalamaz).
`SEND_MISSION=false` görevi göndermez; `USE_RVIZ=true` Jetson'da RViz açar.

## Güncelleme (PC'den, Jetson'da kimlik doğrulaması gerekmez)

```bash
cd ~/usv_sim && git add -A && git commit -m "..." && git push
git -C ~/jetson/navida-usv-sim pull     # Jetson'daki kopya PC'deki ~/usv_sim'den çeker (SSHFS üzerinden)
```
