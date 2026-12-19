# run/ — tek komutla N koşu, sabit metrikler, karşılaştırma raporu

`run/run.py` PC'de çalışır. Jetson'u ssh ile yönetir (`jetson/run_jetson.sh`). Elle yapılan 8-10 adımı
(temizlik, sim, köprü, algı, yığın, kayıt, görev, kapatma, analiz) her koşu için sırayla yapar.

## Önkoşullar (bir kez)

1. Jetson'da Isaac ROS container açık (ayrı terminal, açık kalmalı):
   `bash /mnt/nova_ssd/workspaces/isaac_ros-dev/src/rtdetr_zed_tracker/scripts/_coldstart.sh`
2. Jetson'daki kopya PC ile aynı commit'te:
   PC: `git push jetson:navida-usv-sim main:refs/remotes/origin/main`, Jetson: `cd ~/navida-usv-sim && git reset --hard origin/main`
3. `ssh jetson` parolasız çalışıyor (rsync ile aynı).

## Kullanım (PC)

```bash
cd ~/usv_sim
python3 run/run.py --name field_base --n 3 --preset field     # saha ayarları (referans)
python3 run/run.py --name best      --n 3 --preset best      # T7/T8 ayarı
python3 run/run.py --name x --n 2 --jetson-env "ALLOC_MODE=brake_priority NAV2_PROFILE=costmap_v2"
python3 run/run.py --name rnd --n 3 --preset best --course sartname --course-seed 0,1,2
python3 run/run.py --report-only --names field_base,best  # grupları karşılaştır
```

| Seçenek | Varsayılan | Not |
|---|---|---|
| `--preset field` / `best` | field | best = `ALLOC_MODE=brake_priority NAV2_PROFILE=costmap_v2,keep_disc,fine_map NAV_BT=conditional` |
| `--jetson-env "..."` | | preset yerine serbest ayar (start_usv_sim.sh değişkenleri) |
| `--course corridor` / `sartname` | corridor | sartname: `--course-seed 0,1,2` koşulara sırayla dağıtılır |
| `--wind`, `--current` | 0 | m/s |
| `--headless` | kapalı | Isaac penceresiz |
| `--no-perception` | kapalı | kamera zinciri başlatılmaz (yalnız LiDAR haritası) |
| `--mission-timeout` | 900 | görev için duvar saati sınırı [s] |

Bir koşu ~8-10 dk (sim açılışı, algı, görev ~0.45x gerçek zaman). Ctrl-C: o anki koşu düzgün kapatılır,
o ana kadarki koşuların raporu yazılır.

## Çıktılar

| Yer | İçerik |
|---|---|
| `~/usv_bags/<tarih>_<grup>_rNN/` | kayıt, `course.json`, `run_logs/`, `analysis/` (analyze_run şekilleri, `run_metrics.json`, `fig_speed_position.png`), `paper_export/` |
| `~/usv_bags/runs/<grup>/runs.csv` | grubun koşu satırları |
| `~/usv_bags/runs/<grup>/report/` | `summary.md/csv`, `fig_compare_metrics`, `fig_compare_tracks`, `fig_compare_errors` |
| `~/usv_bags/runs/all_runs.csv` | bütün gruplar (karşılaştırma raporu bundan) |
| `~/usv_bags/runs/<grup>/logs/` | adım, sim, köprü ve görev logları |

## Sabit metrik seti (`analysis/run_metrics.py`)

| Metrik | Tanım |
|---|---|
| success | Nav2 SUCCEEDED ve tüm kapılar ve temas yok |
| gates_passed / gates_total | kapı çizgisini geçerken iki dubanın arasında mı |
| min_hull_clear_m, contact | gövde dikdörtgeninin (0.993 x 1.006 m, yaw'a göre) en yakın duba yüzeyine mesafesi; < 0 temas. Simde dubalar çarpışmasız, gövde içinden geçebilir |
| min_buoy_dist_m | tekne merkezi ile duba merkezi arası en kısa mesafe |
| xte_rms_m, xte_max_m | görev rotasına (başlangıç + GN'ler) çapraz hata |
| hdg_err_rms_deg | ILOS yön hatası (`/cmd_vel.angular.z`) |
| pivot_pct | hız komutunun sıfır olduğu süre yüzdesi (yerinde dönüş) |
| mission_s, path_m | görev süresi (sim zamanı), katedilen yol |
| map_rms_m, map_max_m, false_buoys, mapped/in_range | harita; 10 m içinden geçilen gerçek dubalara göre |
| speed_err_rms_mps, u_cruise_mps | u (sim gerçeği) - hız hedefi; hedef = 1.5 x `/cmd_vel.linear.x` (surge_scale) |
| loc_pos_err_rms_m, loc_hdg_err_rms_deg | `/odom` - sim gerçeği (GNSS gürültüsü eklenince anlam kazanır) |
| n_plans, plans_per_min | yeniden planlama sıklığı |

Koşu başına şekil `fig_ref_actual`: referans ve gerçek; plan görünüşünde rota ve iz, yanal konum (rota izdüşümü
ve gerçek), yön (ILOS'un istediği ve gerçek), ileri hız (hedef ve gerçek).
Koşu başına şekil `fig_speed_position`: hız (hedef, gerçek, /odom), hız hatası, rotaya XTE, en yakın duba
açıklığı, lokalizasyon hatası; kapı geçişleri dikey çizgi.

Tek başına da kullanılabilir:
```bash
python3 analysis/run_metrics.py ~/usv_bags/<koşu> --name el --table ~/usv_bags/runs/all_runs.csv
python3 analysis/run_report.py ~/usv_bags/runs/all_runs.csv --names a,b --out <klasör>
```

## Jetson tarafı (`jetson/run_jetson.sh`)

`cleanup`, `container`, `perception`, `wait_topic`, `stack`, `wait_ready`, `record`, `stop_record`, `stop_stack`,
`version`. Arka plan süreçleri kendi süreç gruplarında başlar, durdurma gruba SIGINT gönderir (Ctrl-C ile aynı;
kayıt düzgün kapanır, run_config kopyalanır). Loglar: Jetson `~/usv_bags/run_logs/`.
Görev `send_waypoints.py --wait-done` ile gönderilir: relay onayı, ilerleme ve bitiş durumu (çıkış kodu 0/3/4).
