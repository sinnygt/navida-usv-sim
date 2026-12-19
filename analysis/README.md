# analysis/ — koşu kaydından makale şekilleri

`analyze_run.py`, `jetson/record_run.sh` ile alınan bir koşunun klasörünü okur. Sonuçta şekiller (PDF + 300 dpi PNG) ve
metrik tabloları üretir. PC'de çalışır; ROS gerekmez, `rosbags` yeter. Özel mesaj tanımları kaydın içindedir.

```bash
pip install --user rosbags matplotlib numpy pyyaml          # bir kez
rsync -a jetson:usv_bags/ ~/usv_bags/                        # kayıtları PC'ye al (SSHFS'ten okumaktan hızlı)
python3 ~/usv_sim/analysis/analyze_run.py ~/usv_bags/<koşu> --course ~/usv_sim/parkur_corridor.json
#   --lang tr     Türkçe etiketler (varsayılan en)
#   --out DIR     çıktı klasörü (varsayılan <koşu>/analysis)
```

`--course`, koşuda kullanılan parkur olmalı: sim her açılışta `~/usv_sim/parkur_<etiket>.json` yazar.

| Çıktı | İçerik |
| --- | --- |
| `fig1_trajectory` | Harita: gerçek dubalar (tipine göre), haritalanan dubalar (±2σ), görev rotası, gerçek ve tahmin yörüngesi |
| `fig2_tracking` | Hız referansı `u_d` ile gerçek/tahmin `u`; ILOS yön hatası; çapraz yol hatası; sol/sağ motor komutu. Kapı geçişleri kesik turuncu |
| `fig3_localization` | `/odom` − sim gerçeği: konum ve yön hatası |
| `fig4_mapping` | Duba başına harita hatası (LiDAR+kamera / yalnız LiDAR, bildirilen 2σ); onaylı ve kamera etiketli duba sayısı − zaman |
| `fig5_detection_range` | LiDAR ve kamera tespit mesafesi dağılımı |
| `fig6_xte_distribution` | Çapraz yol hatası histogramı |
| `fig7_costmap` | Kapı geçişlerinde local costmap anlık görüntüsü (ilk, en çok kayılan, son kapı): yörünge, tekne yönü, aktif rota bölümü, dubalar. Kayıtta `/local_costmap/costmap` gerekir |
| `metrics.md` / `.json` | Özet tablo: süre, yol, XTE, hız takibi, lokalizasyon, kapılar, haritalama, menzil |
| `gates.csv`, `buoys.csv` | Kapı başına geçiş zamanı ve kayma; duba başına en yakın geçiş, harita hatası, onay zamanı |
| `timeseries.csv` | 20 Hz hizalı zaman serileri (kendi çizimin için) |

Tanımlar:
- **XTE:** başlangıç konumu + görev noktalarından oluşan çoklu çizgiye işaretli uzaklık; + iskele (sol).
  Aktif bölüm geri gitmez.
- **Hız takip hatası:** `u` (sim gerçeği, gövde ileri hızı) − `u_d` (`/cmd_vel.linear.x`). Sadece SOG > 0.2 m/s iken.
  Dikkat: `heading_speed_node` bu komutu `surge_scale` (1.5) ile çarpar; gerçek hız hedefi 0.75 m/s.
- **ILOS yön hatası:** `/cmd_vel.angular.z`. ILOS eklentisi buraya yön hatasını yazar, `heading_speed_node` bunu okur.
- **Kapı kayması:** kapı çizgisini geçerken merkezden uzaklık; + iskele. Pay = yarı genişlik − |kayma| − duba yarıçapı.
- **Harita eşleme:** onaylı dubalar gerçek dubalara açgözlü en yakın eşleme ile bağlanır (2 m eşik).
  Eşleşmeyenler yanlış pozitif, eşleşmeyen gerçek dubalar kaçırılmış sayılır.

## Diğer betikler

```bash
python3 ~/usv_sim/analysis/export_run_for_paper.py ~/usv_bags/<koşu> --course ~/usv_sim/parkur_corridor.json
#   -> <koşu>/paper_export.zip: stats.json (topic hızları, plan XTE, plan sayısı, pivot oranı, pivotta uygulanan X,
#      kamera menzil hatası, metrikler), track.csv, planxte.npy, camerr.npy, costmaps.npz, gates.csv, buoys.csv, run_config
python3 ~/usv_sim/analysis/export_ctrl.py ~/usv_bags/<koşu>
#   -> <koşu>/ctrl_export.zip: ctrl.npz (gt, cmd_vel [u_ref, e_psi], surge/yaw PID çıkışı, /gnc/alloc_debug,
#      /sim/debug/actuation, /gnc/ap_joy_auto, tüm planlar) ve bt.csv (behavior tree geçişleri; nav2_msgs tipi betikte tanımlı)
python3 ~/usv_sim/analysis/offline_alloc.py <koşu1> <koşu2> --names "Run 1,Run 2" --out <klasör>
python3 ~/usv_sim/analysis/run_metrics.py ~/usv_bags/<koşu> --name AD --table ~/usv_bags/runs/all_runs.csv
#   -> <koşu>/analysis/run_metrics.json + fig_speed_position.png; sabit metrik satırı tabloya eklenir
python3 ~/usv_sim/analysis/run_report.py ~/usv_bags/runs/all_runs.csv --names a,b --out <klasör>
#   -> summary.md/csv, fig_compare_metrics, fig_compare_tracks, fig_compare_errors (ayrıntı: run/README.md)
```

`timeseries.csv` artık `yaw_rad` (sim gerçeği yön) sütununu da içerir (gövde-duba açıklığı için).
