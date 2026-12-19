# NAVIDA İDA — Isaac Sim USV Simülasyonu

90 cm'lik NAVIDA katamaranının Isaac Sim 6.2 simülasyonu. Teknenin hareket modeli gerçek bag kayıtlarından çıkarıldı, geometrisi CAD çizimine göre kuruldu. Parkur 2026 İDA yarışma şartnamesine göre temsili olarak üretiliyor.

## Dosyalar

| Dosya | İçerik |
| --- | --- |
| `usv_sim.py` | Ana betik: sahneyi kurar, fizik modelini PhysX'e bağlar, klavye/otopilot, takip kamerası, kayıt |
| `usv_physics.py` | Dalga (JONSWAP), kaldırma (CAD kesit tablosu), sönüm, rüzgar, akıntı, iticiler; `NavidaCatParams` ve `VesselParams` (WAM-V) |
| `scene_models.py` | Tekne, armut duba, hedef duba ve sosis duba 3B modelleri (yalnızca `pxr`) |
| `course.py` | Şartname parkur üreteci; tek başına da çalışır |
| `sim_link.py` | Isaac Sim ↔ ROS köprüsü arasındaki yerel UDP protokolü (iki tarafta da kullanılır) |
| `bridge_core.py` | Koordinat dönüşümleri, Xsens/RTK sensör gürültü modeli, joy eşlemesi, LiDAR su süzgeci (ROS'tan bağımsız) |
| `usv_sensors.py` | RoboSense Airy 96 RTX LiDAR ve ZED 1 kamera; Isaac'in Humble köprüsüyle `/rslidar_points_raw` ve `/zed_node/...` yayını |
| `run_sensors.sh` | Sensörlü başlatıcı: Isaac'in Humble kütüphanelerini ayarlar, `usv_sim.py --ros --sensors all` çalıştırır |
| `jetson/` | Jetson tarafı: gerçek yığını sime bağlayan başlatıcı, görev gönderici ve görev dosyaları (Jetson'da `~/usv_sim_link`). Ayrıntı: `jetson/README.md` |
| `run_bridge_jetson.sh` | Köprüyü Jetson yığınıyla başlatır (`/odom` Jetson'da, motor komutu `/ap/joy`'dan) |
| `usv_ros_bridge.py` | ROS 2 Humble köprü düğümü (sistem Python'u 3.10) |
| `ros/sim_gnc.py` | GEÇİCİ yedek GNC: görev noktalarına LOS güdüm + usv_gnc benzeri kontrol + allocation → `/gnc/ap_joy_auto` |
| `ros/course_judge.py` | Parkur hakemi: kapı geçişi, duba çarpması, parkur dışı, hedef teması |
| `sysid/identify.py` | Bag export'larından tekne hareket modelini tanımlar (`NavidaCatParams` katsayıları buradan) |
| `jetson/overlay/` | Yalnız sim: allocation modları (`alloc_modes.py`, `alloc_overlay_node.py`) ve nav2 parametre profilleri (`nav2_profile.py`, `nav2_profiles/`). `ros2_ws`'e dokunmaz |
| `tests/` | İzole actuation testleri (`isolated_tests.py`, `analyze_isolated.py`) ve allocation birim testi |
| `analysis/offline_alloc.py` | Bitmiş koşuların kuvvet/moment taleplerini tüm allocation modlarından geçirir (açık çevrim) |
| `analysis/analyze_run.py` | Bir koşunun şekilleri ve metrikleri (`analysis/README.md`) |
| `analysis/export_run_for_paper.py` | Bir koşudan makale için küçük paket: `paper_export.zip` (istatistik, iz, plan XTE, kamera hatası, costmap kesitleri) |
| `run/run.py` | Tek komutla N koşu (temizlik, sim, köprü, algı, yığın, kayıt, görev, kapatma, analiz) ve karşılaştırma raporu. Ayrıntı: `run/README.md` |
| `analysis/run_metrics.py`, `analysis/run_report.py` | Sabit metrik seti (koşu başına satır + hız/konum hatası şekli) ve grup karşılaştırma tablosu/şekilleri |
| `analysis/export_ctrl.py` | Kontrol zinciri teşhisi: `ctrl_export.zip` (cmd_vel, PID çıkışları, alloc_debug, uygulanan itki, tüm planlar, behavior tree geçişleri) |
| `results/` | Tarihli sonuç klasörleri (figürler PNG + PDF, metrikler) |
| `parkur_seed<N>.json` | Çalıştırınca üretilir: tüm dubalar ve görev noktaları (yerel ENU + enlem/boylam) |
| `gorev_noktalari_seed<N>.csv` | Çalıştırınca üretilir: GN1–GN5, dd.ddddddd formatında |
| `sim_env.json` | Çalıştırınca üretilir: dalga parametreleri (köprünün LiDAR su süzgeci okur) |
| `tekne_modeli.png`, `parkur_seed0.png`, `dogrulama.png` | Model, parkur ve bag doğrulama görselleri |

## Gereksinimler

- Ubuntu 22.04 veya 24.04, NVIDIA RTX ekran kartı (bu kurulum: RTX 5070, 12 GB)
- NVIDIA sürücüsü 580 veya üstü (Blackwell kartlar için `-open` sürüm)
- Python 3.12 ortamında Isaac Sim 6.2
- ROS 2 Humble (köprü, yedek GNC, hakem ve RViz için; sistem Python'u 3.10)

## Kurulum

```bash
# 1. Sürücü (Blackwell / RTX 50 serisi)
sudo apt update && sudo apt install nvidia-driver-580-open
sudo reboot
nvidia-smi                      # kart ve sürücü görünmeli

# 2. Python 3.12 ortamı (sistem Python'una dokunmaz)
sudo apt install -y curl
curl -LsSf https://astral.sh/uv/install.sh | sh
source ~/.bashrc
uv venv --python 3.12 ~/isaacsim-env
source ~/isaacsim-env/bin/activate

# 3. Isaac Sim
uv pip install "isaacsim[all,extscache]==6.2.0.0" \
    --extra-index-url https://pypi.nvidia.com --index-strategy unsafe-best-match

# 4. İlk açılış (EULA'ya "Yes"; shader derlemesi 5–10 dk sürebilir)
isaacsim

# 5. RViz2 (ROS 1 rviz'i değil)
sudo apt install ros-humble-rviz2
```

## Çalıştırma

```bash
source ~/isaacsim-env/bin/activate
cd ~/usv_sim
python usv_sim.py
```

Terminalde `[USV] Parkur (tohum 0): ...` satırı görünmeli.

### Seçenekler

| Seçenek | Varsayılan | Açıklama |
| --- | --- | --- |
| `--vessel navida\|wamv` | `navida` | Tekne: NAVIDA katamaranı veya 4,9 m WAM-V |
| `--course none` | — | Boş deniz; verilmezse şartname parkuru kurulur |
| `--course-seed N` | `0` | Parkur yerleşimi; her N kurallara uyan farklı bir parkur verir, aynı N her zaman aynı parkuru |
| `--hs` | `0.10` | Belirgin dalga yüksekliği [m] (Deniz Durumu-2 ≈ 0,1–0,5) |
| `--tp` | `2.2` | Dalga tepe periyodu [s] |
| `--wave-dir` | `20` | Dalga yönü [°] |
| `--wind`, `--wind-dir` | `3.0`, `40` | Rüzgar hızı [m/s] ve yönü [°] |
| `--current`, `--current-dir` | `0.1`, `90` | Akıntı hızı [m/s] ve yönü [°] |
| `--buoy-motion` | `1.0` | Dubaların dalgayla salınım katsayısı (0 = sabit) |
| `--autopilot` | kapalı | Test otopilotuyla başla |
| `--headless` | kapalı | Pencere açmadan çalıştır (otopilot açık) |
| `--duration` | `0` | Saniye; 0 = pencere kapanana kadar |
| `--log dosya.csv` | — | Konum, yönelim, hız, motor komutu ve itkiyi kaydet |
| `--physics-hz` | `120` | Fizik adım frekansı |
| `--ros` | kapalı | ROS 2 köprüsüyle UDP üzerinden konuş |
| `--sensors none\|lidar\|zed\|all` | `none` | RTX LiDAR / ZED (`run_sensors.sh` ile başlatın) |
| `--zed-frame-skip` | `1` | ZED yayınında atlanan kare; 0 = her kare |

Örnekler:

```bash
python usv_sim.py --course-seed 5            # farklı parkur
python usv_sim.py --hs 0.25 --wind 6         # daha dalgalı deniz
python usv_sim.py --course none              # boş deniz
python usv_sim.py --headless --autopilot --duration 200 --log run.csv
python course.py --seed 3 --plot parkur.png --csv gn.csv   # parkuru Isaac Sim'siz üret ve çiz
```

### Klavye (simülasyon penceresine bir kez tıklayın)

| Tuş | İşlev |
| --- | --- |
| W / S | İleri / geri gaz |
| A / D | Sola / sağa dönüş (gaz yokken yerinde dönmeye çalışır) |
| P | Test otopilotu: GN1 → GN5 → bir hedef. Engelden kaçmaz. |
| C | Takip kamerasını aç/kapat |
| Boşluk | Otopilotu kapat |

## Tekne parametreleri

Tüm değerler `usv_physics.py` içindeki `NavidaCatParams` sınıfında.

| Parametre | Değer | Kaynak |
| --- | --- | --- |
| Kütle | 25 kg | Ekip |
| İleri / geri itki (motor başına) | 8,1 / 3,2 N | Bag (sistem tanımlama) |
| İleri direnç | 8,4 N·s²/m² | Bag |
| Dönüş sönümü | 11,5 N·m·s + 13,6 N·m·s² | Bag |
| Etkin Izz | 6,6 kg·m² | Bag + itici kolu 0,40 m |
| Duba boyu × eni × yüksekliği | 993 × 212 × 310 mm | CAD |
| Duba merkezleri arası | 794 mm | CAD |
| Kesit profili | `section_table` (19 nokta) | CAD önden görünüş |
| Yanal kayma direnci, roll/pitch atalet, dikey sönüm | — | Varsayım (gerçek ölçümle güncellenmeli) |
| LiDAR / ZED konumu | base_link + (0.55, 0, 0.92) / (0.55, 0, 0.82) | Bag `/tf_static` |
| base_link | Ağırlık merkezinin 0,25 m gerisi, 0,32 m altı (`base_link_offset`) | Bag TF'ini modeldeki direğe oturtacak şekilde |

Bir değeri değiştirince simülasyonu yeniden başlatmak yeterli.

## ROS 2 bağlantısı

Isaac Sim 6.2 Python 3.12 ile çalışır, Humble'ın `rclpy`'si ise Python 3.10 için derlenmiştir; ikisi aynı süreçte yüklenemez. Bu yüzden iki süreç çalışır: Isaac Sim tekne durumunu yerel UDP ile gönderip motor komutlarını UDP'den alır (`--ros`), `usv_ros_bridge.py` ise sistemdeki Humble ile gerçek teknedeki topic'leri yayınlar. Nav2, `usv_gnc` ve algılama zinciri değişmeden çalışır; ArduPilot'un yerini simülasyon alır.

**Terminal 1 — simülasyon:**

```bash
source ~/isaacsim-env/bin/activate
cd ~/usv_sim
python usv_sim.py --ros
```

**Terminal 2 — köprü** (isaacsim-env etkin DEĞİLKEN):

```bash
source /opt/ros/humble/setup.bash
cd ~/usv_sim
python3 usv_ros_bridge.py
```

**Terminal 3 — kendi yığınınız:** `/clock` yayınlandığı için düğümlerinizi `use_sim_time:=true` ile başlatın (Nav2: `use_sim_time:=True` launch argümanı).

### Topic'ler (bag'deki gerçek tekneyle aynı isim, tip, frame ve QoS)

| Yön | Topic | Tip | Not |
| --- | --- | --- | --- |
| Giren | `/gnc/ap_joy_auto`, `/gnc/ap_joy_manual` | sensor_msgs/Joy | axes[0] = sol, −axes[2] = sağ motor; en son gelen geçerli |
| Çıkan | `/clock` | rosgraph_msgs/Clock | Simülasyon zamanı |
| Çıkan | `/odom` | nav_msgs/Odometry | odom → base_link; konum yerel ENU, z = yükseklik (~37 m); twist gövde çerçevesinde |
| Çıkan | `/tf`, `/tf_static` | tf2_msgs/TFMessage | odom → base_link; map → odom, base_link → imu_link / rslidar / zed_camera_link |
| Çıkan | `/imu/data` | sensor_msgs/Imu | imu_link; yönelim ENU, ivme yerçekimi dahil, Xsens benzeri gürültü |
| Çıkan | `/gnss` | sensor_msgs/NavSatFix | 4 Hz, RTK benzeri σ ≈ 1,8 cm |
| Çıkan | `/gnss_pose` | geometry_msgs/PoseStamped | position = (enlem, boylam, yükseklik) |
| Çıkan | `/filter/positionlla`, `/filter/quaternion`, `/filter/euler` (derece), `/filter/twist` (ENU), `/filter/velocity` | Xsens filtre çıktıları | |
| Çıkan | `/sim/ground_truth/odom` | nav_msgs/Odometry | Gürültüsüz gerçek konum (değerlendirme için) |
| Çıkan | `/sim/debug/actuation` | std_msgs/Float64MultiArray | Fizik adımında (120 Hz) GERÇEKTEN uygulanan değerler, gövde ekseni: t dt cmd_L cmd_R motor_L motor_R T_L T_R X_thr N_thr X_damp N_damp Fx_b Fy_b Mz_b u v r (etiketler `layout.dim[0].label`'da) |

Yüksek hızlı topic'ler fizik adımında yayınlanır (varsayılan 120 Hz). Gerçek teknedeki ~400 Hz için `python usv_sim.py --ros --physics-hz 400`.

### Köprü parametreleri (`--ros-args -p ad:=değer`)

| Parametre | Varsayılan | Açıklama |
| --- | --- | --- |
| `publish_odom` | `true` | `/odom` + odom → base_link TF. Kendi Xsens → odom düğümünüzü çalıştıracaksanız `false` |
| `publish_clock` | `true` | `/clock`; `false` ise mesajlar duvar saatiyle damgalanır |
| `publish_static_tf` | `true` | Sensör statik TF'leri; kendi launch'ınız yayınlıyorsa `false` |
| `noise` | `true` | Sensör gürültüsü |
| `gnss_rate` | `4.0` | `/gnss` hızı [Hz] |
| `max_rate` | `400.0` | Yüksek hızlı topic'lerin üst sınırı [Hz] |
| `datum_lat`, `datum_lon`, `datum_alt` | parkur orijini | ENU orijini; görev noktaları CSV'si de aynı orijinle üretilir |
| `sim_host`, `state_port`, `cmd_port` | `127.0.0.1`, `47001`, `47002` | Isaac Sim başka makinedeyse `sim_host` (ve simde `--ros-host`) |
| `lidar_filter` | `true` | `/rslidar_points_raw` → su süzgeci → `/rslidar_points` |
| `water_margin`, `water_keep` | `0.05`, `0.008` | Su sayılan yükseklik payı [m] ve bırakılan su noktası oranı |

### Yedek GNC ile parkur-1 testi (gerçek usv_gnc/Nav2 yokken)

`ros/sim_gnc.py`, gerçek yığının işini aynı topic'lerle taklit eder: `/odom` → LOS güdüm → `/cmd_vel` → hız/dönüş hızı kontrolü → `/gnc/surge_force`, `/gnc/yaw_moment` → allocation (moment kolu 0,40 m, geri itki %40 telafili) → `/gnc/ap_joy_auto` (20 Hz). Görev noktalarını şartnamedeki enlem/boylam dosyasından okur. Engelden kaçınmaz; parkur-1 içindir.

Dört terminal (2–4 için önce `source /opt/ros/humble/setup.bash && cd ~/usv_sim`):

```bash
# 1) simülasyon (isaacsim-env)
python usv_sim.py --ros --course-seed 0
# 2) köprü
python3 usv_ros_bridge.py
# 3) hakem
python3 ros/course_judge.py --ros-args -p course:=parkur_seed0.json
# 4) yedek GNC (en son başlatın; tekne hemen hareket eder)
python3 ros/sim_gnc.py --ros-args -p waypoints:=gorev_noktalari_seed0.csv -p parkur:=1
```

Hakem her kapı geçişini, çarpmayı ve parkur dışına çıkışı terminale yazar; 3. terminalde Ctrl+C ile özet alınır. Canlı izlemek için: `ros2 topic echo /sim/judge`.

Çevrimdışı kapalı çevrim testinde (5 parkur × Hs 0,10 ve 0,25 m) tüm denemelerde parkur-1 4/4 kapı, 0 çarpma, 82–106 sn.

Yedek GNC parametreleri: `speed` (0,8 m/s), `accept_radius` (2,0 m), `lookahead` (4,0 m), `parkur` (1; 0 = tüm GN'ler).

### Hızlı test

```bash
ros2 topic hz /odom                     # ~120 Hz
ros2 topic echo /gnss --once
# iki motor %50 ileri (GNC yokken elle deneme):
ros2 topic pub -r 20 /gnc/ap_joy_auto sensor_msgs/msg/Joy "{axes: [0.5, 0.0, -0.5, 0.0]}"
```

Simülasyon terminalinde mod sütunu `ROS` olmalı. Komut 0,5 sn kesilirse motorlar durur (failsafe, `--ros-timeout`). W/A/S/D'ye basmak ROS komutunu anlık olarak geçersiz kılar.

## LiDAR ve ZED kamera (`--sensors`)

Sensörler Isaac Sim 6.2'nin RTX sensörleriyle üretilir ve Isaac'in kendi ROS 2 Humble köprüsüyle yayınlanır (durum/joy ise eskisi gibi UDP köprüsünden gider). Yerleşim bag'deki `/tf_static` ile aynıdır:

| Sensör | Topic | Frame | TF (base_link'e göre) | Model |
| --- | --- | --- | --- | --- |
| RoboSense Airy 96 | `/rslidar_points` (PointCloud2: x, y, z, intensity) | `rslidar` | (0.55, 0, 0.92), yan yatık: kubbe ileri bakar | 96 kanal, 360° × 0–90°, 0.4° × 0.947°, 10 Hz, 0.1–60 m (30 m @ %10), ±3 cm |
| ZED 1 (sol objektif) | `/zed_node/left/image_rect_color` (rgb8), `/zed_node/left/camera_info`, `/zed_node/depth/depth_registered` (32FC1, m); RT-DETR girişi `/image_rect`, `/camera_info_rect` | `zed_left_camera_optical_frame` | (0.55, 0, 0.82) + sol objektif 6 cm | 640×360 (gerçekteki gibi HD720/2), fx 329.4 (88° × 57°), derinlik 0.3–20 m |

**base_link:** Sim'de tekne gövdesinin orijini ağırlık merkezidir. Bag TF'inin sensörleri modeldeki direğe oturtması için `/odom` ve `/tf`'te yayınlanan `base_link`, ağırlık merkezinin 0.25 m gerisinde ve 0.32 m altındadır (`NavidaCatParams.base_link_offset`). Hakem bunu `center_offset` parametresiyle (varsayılan 0.25) geri ekler.

```bash
# Terminal 1 — simülasyon + sensörler (isaacsim-env'i etkinleştirmeye gerek yok; /opt/ros/humble'ı source ETMEYİN)
cd ~/usv_sim && ./run_sensors.sh                 # = --ros --sensors all
./run_sensors.sh --sensors lidar                 # sadece LiDAR (daha hafif)
./run_sensors.sh --sensors all --zed-frame-skip 0   # ZED her karede (tam)

# Terminal 2 — UDP köprüsü (TF, saat, odom, IMU, GNSS) — eskisi gibi
source /opt/ros/humble/setup.bash && cd ~/usv_sim && python3 usv_ros_bridge.py

# Terminal 3 — kontrol
source /opt/ros/humble/setup.bash
ros2 topic hz /rslidar_points                    # ~10 Hz
ros2 topic hz /zed_node/left/image_rect_color
ros2 run tf2_ros tf2_echo base_link rslidar      # bag değeriyle aynı olmalı
rviz2 --ros-args -p use_sim_time:=true           # sim saati ŞART (yoksa mesajlar "queue is full" ile atılır)
# RViz: Fixed Frame base_link; Add > By topic: /rslidar_points (PointCloud2, Size 0.05), /zed_node/left/image_rect_color (Image)
# Ayarları File > Save Config As ile sim.rviz'e kaydedip: rviz2 -d sim.rviz --ros-args -p use_sim_time:=true
```

Tam düzen dört terminaldir: (1) `./run_sensors.sh`, (2) köprü, (3) isteğe bağlı yedek GNC + hakem, (4) RViz. Tüm sensörler açıkken simülasyon gerçek zamanın ~0,4 katında akar (RTX 5070); LiDAR sim saatinde 10 Hz'dir, duvar saatinde ~4 Hz görünür. Yalnız LiDAR ile gerçek zamana yaklaşır.

Notlar:
- Sensör zaman damgaları Isaac'in simülasyon saatinden, `/clock` köprüden gelir; ikisi de aynı fizik adımı toplamıdır. Tüm düğümler `use_sim_time:=true` ile çalışmalı.
- LiDAR kendi teknesini de görür (gerçekteki gibi); detektörün gövde kutusu filtresi bunu ayıklamalı.
- **Su dönüşleri ayıklanır.** Gerçek bag'de (`lidar_multiple`) taramada ~6200 nokta var: ~2260'ı 1 m içinde (kendi tekne), ~3900'ü sahne; su düzleminden belirgin dönüş yok (< ~200 nokta). Isaac'in RTX LiDAR'ı ise suyu katı yüzey gibi görüp taramada 25–30 bin nokta üretir (malzeme ataması bunu değiştirmedi). Bu yüzden Isaac bulutu `/rslidar_points_raw`'a yayınlar; köprü her noktayı dünya çerçevesine taşır, simülasyondaki dalga yüksekliğini (aynı `WaveField`, `sim_env.json`) o noktada hesaplar, yüzeyin 5 cm üstüne kadar olanları atar, %0.8'ini bırakır ve `/rslidar_points` olarak yayınlar. Çevrimdışı testte su noktalarının %99'u atıldı, duba noktalarının %97'si kaldı. Ayar: `--ros-args -p water_margin:=0.05 -p water_keep:=0.008`; kapatmak için `-p lidar_filter:=false`. Köprü 5 sn'de bir `LiDAR: … nokta (su ayıklandı: %…)` yazar.
- Airy için hazır Isaac profili olmadığından tarama deseni veri sayfasından kurulmuştur (eşit aralıklı 96 kanal). Gerçek kanal açıları ve yoğunluk eğrisi kalibrasyon dosyasından alınırsa `usv_sensors.py` içindeki `AIRY` / `_airy_attributes()` güncellenebilir.

## Jetson'daki gerçek yığınla (usv_gnc + Nav2 + duba detektörü)

Simde gerçek Jetson yazılımı değiştirilmeden çalışır: Isaac Sim ve köprü PC'de, algı (RT-DETR + fusion) Jetson'daki
Isaac ROS container'ında, usv_gnc + Nav2 + buoy_mapper Jetson'da. Sim'e özel her şey bu depoda (`jetson/`, `jetson/overlay/`);
`~/ros2_ws`'e hiçbir şey yazılmaz.

### Kurulum (bir kez)

```bash
# PC: depoyu Jetson'a kopyala ve ~/usv_sim_link olarak bağla
git clone ~/usv_sim ~/jetson/navida-usv-sim            # SSHFS bağlıyken
ssh jetson 'mv ~/usv_sim_link ~/usv_sim_link.bak 2>/dev/null; ln -s ~/navida-usv-sim/jetson ~/usv_sim_link'
```
Ön koşullar: `ssh jetson` parolasız çalışır; PC'de `/opt/ros/humble`, `pip install --user rosbags matplotlib numpy pyyaml`.

### Kodu güncelleme (her değişiklikten sonra)

```bash
# PC
cd ~/usv_sim && git add -A && git commit -m "..." && git push origin main
git push jetson:navida-usv-sim main:refs/remotes/origin/main      # SSHFS gerekmez
# Jetson
cd ~/navida-usv-sim && git reset --hard origin/main && git log --oneline -1
```

### Ayarlar

| Ad | Jetson ortamı (`start_usv_sim.sh`) | Not |
|---|---|---|
| `field` | (boş) | Saha yazılımı ve parametreleri, değişiklik yok |
| `best` | `ALLOC_MODE=brake_priority NAV2_PROFILE=costmap_v2,keep_disc,fine_map NAV_BT=conditional` | Simde en iyi bilinen (T7/T8, smoke); aşağıdaki bölümlere bakın |

### A) Tek komut: `run/run.py` (önerilen)

Temizlik, sim, köprü, algı, yığın, kayıt, görev, kapatma, rsync ve analizi her koşu için sırayla yapar.
```bash
# Jetson, ayrı terminal, AÇIK KALMALI (container zaten çalışıyorsa gerekmez: docker ps)
bash /mnt/nova_ssd/workspaces/isaac_ros-dev/src/rtdetr_zed_tracker/scripts/_coldstart.sh
# PC
cd ~/usv_sim
python3 run/run.py --name smoke --n 1 --preset best                 # tek koşu
python3 run/run.py --name field_base --n 3 --preset field           # 3 koşu, saha ayarı
python3 run/run.py --name best --n 3 --preset best
python3 run/run.py --report-only --names field_base,best           # grupları karşılaştır
```
Bir koşu ~7-8 dk. Ctrl-C o anki koşuyu düzgün kapatır. Çıktılar: koşu klasörü `~/usv_bags/<tarih>_<grup>_rNN/`
(`analysis/fig_speed_position.png` dahil), grup `~/usv_bags/runs/<grup>/` (`runs.csv`, `report/`), tüm koşular
`~/usv_bags/runs/all_runs.csv`. Seçenekler ve metrik tanımları: `run/README.md`.

### B) Elle, adım adım

Terminaller: PC T1-T3; Jetson J0 (container), J1 (algı, kontrol, görev), J2 (yığın), J3 (kayıt); hepsi `ssh jetson`.

**0. Temizlik** (önceki oturumdan kalan düğümler topic'leri ikiler, koşuyu geçersiz kılar)
```bash
~/usv_sim_link/run_jetson.sh cleanup                                      # J1, "temiz" yazmalı
pkill -f usv_sim.py; pkill -f usv_ros_bridge.py                           # PC
source /opt/ros/humble/setup.bash && ros2 daemon stop; ros2 daemon start  # PC (bozuk daemon /clock'u gizler)
```

**1. Sim ve köprü (PC)**
```bash
cd ~/usv_sim && ./run_sensors.sh --sensors all --zed-frame-skip 2 --course corridor --wind 0 --current 0   # T1
cd ~/usv_sim && ./run_bridge_jetson.sh                                                                    # T2
```
Sim her açılışta `~/usv_sim/mission_tum_corridor.yaml` ve `parkur_corridor.json` yazar.

**2. Algı (Jetson)**
```bash
bash /mnt/nova_ssd/workspaces/isaac_ros-dev/src/rtdetr_zed_tracker/scripts/_coldstart.sh   # J0, container yoksa; açık kalır
~/usv_sim_link/run_jetson.sh perception                       # J1: RT-DETR + fusion arka planda (log: ~/usv_bags/run_logs/)
~/usv_sim_link/run_jetson.sh wait_topic /depth_fusion_node/tracked_objects 180   # J1, "ok" yazmalı
```
Ön planda ayrı terminallerde görmek isterseniz: `start_perception_sim.sh rtdetr` ve `start_perception_sim.sh fusion`.

**3. Gerçek yığın, görev göndermeden (Jetson J2)**
```bash
SEND_MISSION=false ALLOC_MODE=brake_priority NAV2_PROFILE=costmap_v2,keep_disc,fine_map NAV_BT=conditional \
  MISSION_FILE=~/usv_sim_link/mission_tum_corridor.yaml ~/usv_sim_link/start_usv_sim.sh
# saha ayarı için yalnız: SEND_MISSION=false MISSION_FILE=... ~/usv_sim_link/start_usv_sim.sh
```
Logda: profil satırları, `[alloc] gerçek allocator durduruldu`, `/gnc/ap_joy_auto yayıncı sayısı: 1`, Nav2 aktif.
`HATA` ile başlayan satır varsa devam etmeyin. Kontrol (J1, önce `source /opt/ros/humble/setup.bash && source ~/ros2_ws/install/setup.bash`):
`ros2 topic echo /gnc/alloc_debug --once` (ilk alan 4 = E modu), `ros2 topic info /gnc/ap_joy_auto` (yayıncı 1).

**4. RViz (PC T3, isteğe bağlı)**
```bash
source /opt/ros/humble/setup.bash && rviz2 -d ~/usv_sim/rviz/usv_sim.rviz --ros-args -p use_sim_time:=true
```

**5. Kayıt ve görev (Jetson)**
```bash
~/usv_sim_link/record_run.sh corridor_tN                                                   # J3, önce kayıt
source /opt/ros/humble/setup.bash && source ~/ros2_ws/install/setup.bash && \
  python3 ~/usv_sim_link/send_waypoints.py ~/usv_sim_link/mission_tum_corridor.yaml --wait-done 900   # J1
```
`send_waypoints.py` waypoint_relay'i bekler, görevin alındığını `/mission_status` ile doğrular ("relay onayladı"),
`--wait-done` ile ilerlemeyi yazar ve görev bitince çıkar.

**6. Bitiş**
```bash
# J3: kayıtta Ctrl-C, "[kayıt] bitti: ..." satırını bekle
# J2: yığında Ctrl-C
~/usv_sim_link/start_perception_sim.sh stop                                                # J1, algıyı kapat
# PC: T1, T2, T3'te Ctrl-C
rsync -a --info=progress2 jetson:usv_bags/ ~/usv_bags/                                     # PC
```

**7. Analiz (PC)**
```bash
R=$(ls -td ~/usv_bags/*corridor_tN*/ | head -1); C=~/usv_sim/parkur_corridor.json
python3 ~/usv_sim/analysis/analyze_run.py $R --course $C              # şekiller + metrics.json
python3 ~/usv_sim/analysis/export_run_for_paper.py $R --course $C     # makale paketi (plan sayısı vb.)
python3 ~/usv_sim/analysis/run_metrics.py $R --name elle --course $C --table ~/usv_bags/runs/all_runs.csv
python3 ~/usv_sim/analysis/export_ctrl.py $R                          # isteğe bağlı: kontrol zinciri teşhisi
```

Sorunlar: `/clock` gelmiyorsa PC'de ros2 daemon'u yeniden başlatın (0. adım); ssh zaman aşımı yoğun DDS trafiğinde
geçici olabilir, tekrar deneyin. Ayrıntı ve Jetson tarafı seçenekleri: `jetson/README.md`.

## Thrust allocation: ileri/geri itki asimetrisi (yalnız sim, 2026-12-15)

**Sorun.** `usv_gnc/thrust_allocator_node` τx ve τn'yi sanal birimde (F_max = 100) motorlara böler ve ortak
ölçekler; iticilerin ileri 8.1 N / geri 3.2 N asimetrisini bilmez. Pivotta hız PID'i fren ister (τx ≈ -25),
yaw doymuştur (τn = 150); sonuç c_L = -1, c_R ≈ +0.88 olur ve fiziksel net kuvvet +3.9 N İLERİdir.
t1/t3 kayıtlarında pivot örneklerinin %96-97'sinde fren isteği ileri itkiye dönüşüyor (`results/alloc_20261215/offline`).
Asimetri sahadan tanımlandığı (k_rev = 0.4) ve gerçek allocator aynı olduğu için etki gerçek teknede de beklenir.

**Modlar** (`jetson/overlay/alloc_modes.py`; sanal → fiziksel k = 8.1/100, PID kazançları değişmez):

| Mod | Davranış |
| --- | --- |
| A `baseline` | Mevcut algoritma, birebir (birim testte fark 0) |
| B `asym_scale` | Fiziksel birimde, [-3.2, 8.1] N sınırlarına göre ortak ölçekleme; X:N oranı korunur |
| C `surge_priority` | Önce X_d, kalan aralık yaw'a |
| D `weighted` | min w_x (X-X_d)² + (w_n/y²)(N-N_d)², kapalı form (w_surge = 30) |
| E `brake_priority` | Fren isteğinde C, diğer durumlarda B. **Önerilen** |

Erişilebilir bölge: pür dönüşte (X = 0) en fazla 2.56 N m; tam diferansiyel 4.52 N m ama +4.9 N ileri kuvvetle.
Pivotta istenen yaw (τn = 150 → 12.2 N m) her modda karşılanamaz; düzeltme dönüşü yavaşlatır, sıkılaştırır.

**İzole testler, Isaac Sim** (`tests/`, boş deniz, Hs 0.10 m; yön/hız kontrolü heading_speed_node emülasyonu;
`results/alloc_20261215/isolated_isaac`, ham CSV PC'de `~/usv_bags/isolated/ros_20261215_154708.csv`):

| Test | A baseline | E brake_priority | Not |
| --- | --- | --- | --- |
| 1-4 tek itici, uygulanan itki | +8.075 / -3.23 N | aynı | Model ile birebir; moment işaretleri doğru |
| 6 duruştan "yerinde dön" | 17.5°/s, **0.58 m/s ileri** | 11.0°/s, 0.06 m/s | Hipotez Isaac'te doğrudan doğrulandı |
| 7 0.5 m/s'den fren | 7.1 s, 2.2 m | 5.9 s, 1.6 m (D: 4.0 s, 1.1 m) | Dalga hızı ±0.1 m/s oynatıyor; durma ölçütü (u < 0.05) gürültülü |
| 8 90° iskele dönüş | yarıçap 2.27 m, pivotta 0.55 m/s, net X +3.6 N | 1.17 m, 0.19 m/s, -1.2 N | 90°'ye varış 6.2 s → 9.4 s |
| 9 180° dönüş | yanal kayma 3.9 m | 0.74 m | varış 12.2 s → 17.8 s |
| 10 90° sancak dönüş | 2.40 m | 1.30 m | 8 ile simetrik: asimetri yön yanlılığı üretmiyor |
| 11 tam ileri + tam yaw | 14.7°/s, 0.79 m/s | 16.6°/s, 0.65 m/s | C ve D burada yaw'ı neredeyse sıfırlıyor; E'nin varlık nedeni |
| 12 düz çizgi | XTE RMSE 0.004 m | 0.004 m | Doyma yokken tüm modlar aynı |

Model ön izlemesi (`tests/isolated_tests.py --backend model`, `results/alloc_20261215/isolated_model_preview`)
Isaac'le aynı eğilimi verdi. `/gnc/alloc_debug`'daki model kuvveti ile `/sim/debug/actuation`'daki uygulanan kuvvet
arasındaki korelasyon 0.986 (medyan fark 0.05 N).

**Çalıştırma**
```bash
# izole testler (PC; Jetson gerekmez): bkz. tests/README.md
./run_sensors.sh --sensors none --course none --hs 0.10 --tp 2.2 --wind 0 --current 0   # T1
./run_bridge_jetson.sh                                                                  # T2
python3 tests/isolated_tests.py --backend ros --out ~/usv_bags/isolated                 # T3
python3 tests/analyze_isolated.py $(ls -t ~/usv_bags/isolated/ros_*.csv | head -1)
# bitmiş koşular üzerinde açık çevrim karşılaştırma
python3 analysis/offline_alloc.py <koşu1> <koşu2> --names "Run 1,Run 2" --out <klasör>
# parkurda mod seçimi (Jetson): bkz. jetson/README.md
ALLOC_MODE=brake_priority MISSION_FILE=... ~/usv_sim_link/start_usv_sim.sh
```

**Sınırlar.** Açık çevrim analiz baseline'ın kapalı çevrim taleplerini kullanır. İzole testlerde kontrol, gerçek
düğümün emülasyonudur. Parkurdaki sonuç (T6) bir sonraki bölümde. Overlay sahaya taşınmadı; bu ayrı karar.

## Toplu koşu: run (2026-12-19)

`run/run.py` ile aynı ayarla N koşu tek komutla (yukarıda "A) Tek komut"). Her koşu `~/usv_bags/runs/all_runs.csv`'ye
sabit metriklerle bir satır ekler: başarı, kapı, gövde-duba açıklığı ve temas, rotaya XTE, yön hatası, pivot, süre,
harita hatası, yanlış duba, hız hatası (hedef 0.75 m/s), lokalizasyon hatası, plan sıklığı. Rapor: grup özet tablosu,
metrik kutu grafikleri, tüm rotalar, XTE ve hız hatası dağılımları, kapı başına açıklık. Ayrıntı: `run/README.md`.
İlk deneme (smoke, best ayarı): SUCCEEDED, 8/8 kapı, temas yok, rotaya XTE RMS 0.83 m, en küçük gövde açıklığı 0.24 m.

## Path following: planlama düzeltmeleri (yalnız sim, 2026-12-16)

T5 ve T6 kayıtlarının kontrol zinciri (`analysis/export_ctrl.py`) incelendi. Son kapıdaki temasın ve koridordaki
zikzağın asıl kaynağı allocation değil planlama çıktı. Hepsi yalnız sim oturumunda, `ros2_ws`'e dokunmadan düzeltildi.

| Bulgu | Kanıt | Düzeltme (Jetson, `start_usv_sim.sh`) |
| --- | --- | --- |
| `nav2.launch.py` varsayılanı `nav_to_pose_bt:=stock`: Nav2'nin kendi ağacı, duvar saatine göre saniyede bir yeniden planlar. Parkur-1 ağacı (BuoyWorldChanged) bu yolda çalışmıyor | `/behavior_tree_log`: RateController + ComputePathToPose. Sim gerçek zamanın ~0.45'i hızında, bu yüzden sim zamanında ~2 Hz | `NAV_BT=conditional` (usv_bringup'taki koşullu ağaç: yalnız hedef değişince veya yol geçersizleşince) |
| 1.0 m global costmap'te NavFn planlarının ~1/4'ü 1.2 m'lik geri ve sancağa dönük bir "kanca" ile başlıyor (başlangıç ızgaraya oturuyor) | İlk koridor: T5 23/78, T6 26/109 plan. 25°'den büyük ILOS yön sıçramalarının 12/15 ve 15/16'sı yeni plandan sonraki 0.15 s içinde | `NAV2_PROFILE=...,fine_map`: global çözünürlük 0.5 m. Boş harita (`maps/empty_map.yaml`) aynı kapsam ve orijinle yeniden üretilir |
| lane_layer, tekne disk + `robot_inside_margin_m` (1.0 m) içindeyken dubayı DİSKİYLE birlikte siler; sonraki plan dubanın içinden geçer | T5'te duba tekne 1.4 m'deyken iki costmap'ten de kayboldu, 3 s sonra temas | `NAV2_PROFILE=...,keep_disc`: margin 0 (disk yalnız merkez diskin içindeyken, yani temastan sonra kalkar) |
| Allocation asimetrisi (önceki bölüm) | T5'te pivotta uygulanan net X +3.3 N | `ALLOC_MODE=brake_priority` |

**Sonuçlar** (`results/path_following_20261216/`, `runs_summary.csv`; aynı parkur, aynı görev):

| Koşu | Ayar | Kapı | Rotaya XTE RMS / max | Dubaya en yakın | Plan | Pivot | Pivotta uygulanan X | ILOS yön hatası RMS |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| T5 | baseline + costmap_v2 | 7/8 | 1.78 / 4.54 m | 0.04 m (temas) | 278 | %30 | +3.3 N | 37° |
| T6 | brake_priority + costmap_v2 | 7/8 | 1.34 / 3.12 m | 0.05 m (temas) | 350 | %23 | +0.3 N | 29° |
| T7 | T6 + keep_disc, fine_map, conditional | 8/8 | 0.71 / 2.45 m | 1.66 m | 21 | %4 | +0.7 N | 10° |
| T8 | T7 ile aynı (kamera füzyonu açık) | 8/8 | 0.82 / 2.64 m | 1.07 m | 22 | %14 | +0.4 N | 19° |

T6'da brake_priority pivottaki ileri itkiyi kaldırdı ama koridordaki zikzak büyüdü: bir itici geri çalışırken E modu
baseline'dan az yaw momenti veriyor (N/τn 0.039 vs 0.058), plan kancalarının tetiklediği düzeltmeler uzadı. T7 ile T8'de ilk
koridorda kanca yok, yön hatası RMS 3 ile 6°, yanal salınım 0.17 ile 0.23 m (T5 0.49, T6 0.82 m). T7'de kamera füzyonu
başlatılmamıştı (harita yalnız LiDAR); makale için T8 kullanıldı.

**Not, hız hedefi:** `heading_speed_node` ILOS'un 0.5 m/s komutunu `surge_scale` 1.5 ile çarpar; gerçek hedef 0.75 m/s.
`analyze_run.py`'nin "hız takip hatası" ölçeklenmemiş 0.5'e göre hesaplanır.

**Açık kalanlar**
- T8'de 6. ve 7. kapı arasında, yeni onaylanan dubalar yolu geçersiz kılınca ardışık planlar engel dubayı (58.8, 10.9)
  bir iskeleden bir sancaktan geçti (iki yolun maliyeti neredeyse eşit), yaklaşık 16 s kayıp. Önceki planın tarafını
  tercih eden bir histerezis gerekli.
- İkinci kısımda ~12 s periyotlu, ~35° genlikli yavaş yön salınımı; yön PID'i daha yüksek seyir hızına (0.6 m/s) göre
  yeniden ele alınmalı.
- Her ayar 1 ile 2 koşu. Üç planlama düzeltmesinin ayrı katkısı ölçülmedi.
- Sahaya aktarım ayrı karar. En kolayları `nav_to_pose_bt:=conditional` ve `robot_inside_margin_m: 0`. Sahada da stock
  ağacın yeniden planlama hızı kontrol edilmeli.

**Çalıştırma**
```bash
# Jetson (tam sıra ve temizlik: jetson/README.md)
SEND_MISSION=false ALLOC_MODE=brake_priority NAV2_PROFILE=costmap_v2,keep_disc,fine_map NAV_BT=conditional \
  MISSION_FILE=~/usv_sim_link/mission_tum_corridor.yaml ~/usv_sim_link/start_usv_sim.sh
~/usv_sim_link/record_run.sh corridor_t8
python3 ~/usv_sim_link/send_waypoints.py ~/usv_sim_link/mission_tum_corridor.yaml
# PC
rsync -a jetson:usv_bags/ ~/usv_bags/
python3 analysis/analyze_run.py ~/usv_bags/<koşu> --course parkur_corridor.json
python3 analysis/export_run_for_paper.py ~/usv_bags/<koşu> --course parkur_corridor.json
python3 analysis/export_ctrl.py ~/usv_bags/<koşu>
```

## Sistem tanımlamayı yeniden çalıştırma

Yeni bag kayıtlarıyla katsayıları güncellemek için (numpy, pandas, scipy gerekir):

```bash
python3 sysid/identify.py --train ~/Documents/bags/otonom_test2_export \
                          --test  ~/Documents/bags/usv_lidar_otonom_export --plot dogrulama.png
```

Çıkan katsayılar `usv_physics.py` içindeki `NavidaCatParams` sınıfına elle aktarılır.

## Sorun giderme

| Belirti | Neden / çözüm |
| --- | --- |
| `python: command not found` | Ortam etkin değil: `source ~/isaacsim-env/bin/activate` |
| Eski sahne açılıyor | Başka klasördeki eski bir kopya çalışıyor, ya da eski pencere açık. `cd ~/usv_sim` ve eski pencereyi kapatın. |
| İlk karede `Segmentation fault` | Başka bir Isaac Sim örneği açık: `pkill -f isaacsim` sonra tekrar deneyin. |
| İlk açılış çok uzun | Shader derlemesi; yalnızca ilk seferde. |
| Simülasyon yavaş | `powerprofilesctl set performance`; `--water-res 96` ile su mesh'ini küçültün. |
| Klavye çalışmıyor | Simülasyon penceresine bir kez tıklayın. |
| `uv pip install` bağımlılık hatası | `--index-strategy unsafe-best-match` bayrağını ekleyin. |
| Köprü "0 durum paketi" diyor | Simülasyon `--ros` ile çalışmıyor, ya da portlar farklı. |
| Mod `ROS-bekliyor` kalıyor | Joy gelmiyor: `ros2 topic hz /gnc/ap_joy_auto`; GNC AUTO modda mı? |
| Nav2 zaman hatası / TF extrapolation | Düğümler `use_sim_time:=true` ile başlatılmalı. |
| `/rslidar_points` yok | Köprü çalışıyor mu? (Su süzgeci köprüde; Isaac yalnızca `/rslidar_points_raw` yayınlar.) |
| `/rslidar_points_raw` yok | Simülasyon `./run_sensors.sh` ile mi başladı? Terminalde `[USV] Airy 96 LiDAR` satırı görünmeli. `ROS_DOMAIN_ID` iki tarafta aynı olmalı. |
| ZED topic'leri yok | Simülasyon `--sensors lidar` ile başlatılmış: `--sensors all` kullanın. |
| Sensörlü açılışta `libros` / `rclpy` / sembol hatası | Terminal 1'de `/opt/ros/humble` source edilmiş: yeni bir terminal açıp yalnızca `./run_sensors.sh` çalıştırın. |
| Sensörlerle simülasyon yavaş | `--sensors lidar` ya da `--zed-frame-skip 3`. |
| RViz: `Message Filter dropping message ... queue is full` | RViz sim saatiyle açılmamış: `rviz2 --ros-args -p use_sim_time:=true`; köprü de çalışıyor olmalı (TF ve `/clock` köprüden gelir). |
| `Could not contact ROS master` | ROS 1 rviz'i açılmış: `rviz2` yazın (gerekirse `sudo apt install ros-humble-rviz2`). |
| Köprüde `rclpy` hatası | Köprüyü isaacsim-env içinde değil, `source /opt/ros/humble/setup.bash` yapılmış ayrı terminalde çalıştırın. |

## Henüz yapılmayanlar

- Jetson'daki güncel LiDAR duba tespiti, usv_gnc ve Nav2 ile kapalı çevrim test
- RT-DETR kamera tespiti, ZED nokta bulutu (`/zed_node/point_cloud/cloud_registered`)
- ArduPilot SITL entegrasyonu
- Path following ayarlarının tekrarları (senaryo başına en az 3 koşu) ve üç planlama düzeltmesinin ayrı ayrı denenmesi
- Engel çevresinde plan tarafı histerezisi; yön PID'inin 0.6 m/s seyir için ayarı
- ILOS lookahead taraması (`NAV2_PROFILE=lookahead_2` / `lookahead_3`)
- Sim ayarlarının sahaya aktarılması (ayrı karar)
