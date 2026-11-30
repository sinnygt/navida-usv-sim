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
| `bridge_core.py` | Koordinat dönüşümleri, Xsens/RTK sensör gürültü modeli, joy eşlemesi (ROS'tan bağımsız) |
| `usv_ros_bridge.py` | ROS 2 Humble köprü düğümü (sistem Python'u 3.10) |
| `sysid/identify.py` | Bag export'larından tekne hareket modelini tanımlar (`NavidaCatParams` katsayıları buradan) |
| `parkur_seed<N>.json` | Çalıştırınca üretilir: tüm dubalar ve görev noktaları (yerel ENU + enlem/boylam) |
| `gorev_noktalari_seed<N>.csv` | Çalıştırınca üretilir: GN1–GN5, dd.ddddddd formatında |
| `tekne_modeli.png`, `parkur_seed0.png`, `dogrulama.png` | Model, parkur ve bag doğrulama görselleri |

## Gereksinimler

- Ubuntu 22.04 veya 24.04, NVIDIA RTX ekran kartı (bu kurulum: RTX 5070, 12 GB)
- NVIDIA sürücüsü 580 veya üstü (Blackwell kartlar için `-open` sürüm)
- Python 3.12 ortamında Isaac Sim 6.2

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
| LiDAR konumu | `lidar_pos = (0.30, 0, 0.60)` | Fotoğraf; gerçek yükseklikle güncellenmeli |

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

### Hızlı test

```bash
ros2 topic hz /odom                     # ~120 Hz
ros2 topic echo /gnss --once
# iki motor %50 ileri (GNC yokken elle deneme):
ros2 topic pub -r 20 /gnc/ap_joy_auto sensor_msgs/msg/Joy "{axes: [0.5, 0.0, -0.5, 0.0]}"
```

Simülasyon terminalinde mod sütunu `ROS` olmalı. Komut 0,5 sn kesilirse motorlar durur (failsafe, `--ros-timeout`). W/A/S/D'ye basmak ROS komutunu anlık olarak geçersiz kılar.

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
| Köprüde `rclpy` hatası | Köprüyü isaacsim-env içinde değil, `source /opt/ros/humble/setup.bash` yapılmış ayrı terminalde çalıştırın. |

## Henüz yapılmayanlar

- LiDAR (`/rslidar_points`) ve ZED kamera yayını
- Parkur puanlaması (kapı geçişi, çarpma, parkur dışı)
- ArduPilot SITL entegrasyonu
