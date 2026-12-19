#!/usr/bin/env bash
# JETSON'da çalışır: gerçek yığını (Nav2 + usv_gnc + localization + duba haritası/detektör + görev)
# sensör sürücüleri ve ArduPilot OLMADAN, Isaac Sim'e (PC) bağlı olarak başlatır.
#
#   MISSION_FILE=~/usv_sim_link/mission_parkur1_seed0.yaml ~/usv_sim_link/start_usv_sim.sh
#   USE_RVIZ=true SEND_MISSION=false ...   (görevi elle göndermek için)
#   MISSION_MODE=relay (varsayılan): görev waypoint_relay üzerinden gider (yer istasyonu GUI'si gibi) ->
#       /mission_status ACTIVE yayınlanır, buoy_mapper haritalamaya başlar (map_only_when_navigating).
#   MISSION_MODE=run_mission: usv_mission/run_mission ile (dikkat: /mission_status yayınlamaz, harita dolmaz).
#
#   NAV2_PROFILE (boş=varsayılan): nav2_params.yaml değişiklikleri, yalnız bu oturum için, ros2_ws'e dokunmadan
#       (overlay/nav2_profiles/<ad>.yaml; virgülle birden fazla, sırayla). Örn. NAV2_PROFILE=costmap_v2
#   ALLOC_MODE (boş=varsayılan): gerçek usv_gnc/thrust_allocator_node aynen çalışır; yanında yalnızca
#       izleyen overlay (/gnc/alloc_debug, komut YAYINLAMAZ) açılır. ALLOC_MONITOR=false ile o da kapanır.
#   ALLOC_MODE=baseline|asym_scale|surge_priority|weighted|brake_priority: gerçek allocator süreci SADECE bu sim oturumunda
#       durdurulur, yerine ~/usv_sim_link/overlay/alloc_overlay_node.py aynı isim/topic/parametrelerle çalışır.
#       ~/ros2_ws'e hiçbir şey yazılmaz. ALLOC_ARGS="-p w_surge:=30.0" gibi ek parametre verilebilir.
#   PID_MODE (boş=varsayılan): gerçek usv_gnc/heading_speed_node aynen çalışır.
#   PID_MODE=baseline|aw: gerçek heading_speed_node SADECE bu sim oturumunda durdurulur, yerine
#       ~/usv_sim_link/overlay/heading_speed_overlay_node.py aynı isim/topic/parametrelerle çalışır.
#       aw: hız PID'inde pivot tutma + koşullu integrasyon (integral windup düzeltmesi). PID_ARGS ile ek parametre.
#   NAV_BT=stock|conditional (varsayılan stock): nav2.launch.py'nin nav_to_pose_bt argümanı. stock: Nav2'nin
#       kendi ağacı, duvar saatine göre saniyede bir yeniden planlar (sim gerçek zamandan yavaşsa sim
#       zamanında ~2 Hz). conditional: usv_bringup'taki ağaç, yalnız hedef değişince ya da yol geçersizleşince.
#
# Başlatılmayanlar (sim yerine geçiyor): micro-ROS agent/ArduPilot, Xsens, RoboSense, ZED, radyo.
# PC'de önce: ./run_sensors.sh --sensors lidar   ve   ./run_bridge_jetson.sh
set -eo pipefail
source /opt/ros/humble/setup.bash
source "${HOME}/ros2_ws/install/setup.bash"
export FASTRTPS_DEFAULT_PROFILES_FILE="${FASTRTPS_DEFAULT_PROFILES_FILE:-${HOME}/ros2_ws/config/fastdds_profile.xml}"
export ROS_DOMAIN_ID="${ROS_DOMAIN_ID:-0}"

MISSION_FILE="${MISSION_FILE:?MISSION_FILE verin (simin ürettiği mission_parkur1_seed<N>.yaml)}"
USE_RVIZ="${USE_RVIZ:-false}"
SEND_MISSION="${SEND_MISSION:-true}"
MISSION_DELAY="${MISSION_DELAY:-25}"
MISSION_MODE="${MISSION_MODE:-relay}"
HERE="$(cd "$(dirname "$0")" && pwd)"
ALLOC_MODE="${ALLOC_MODE:-}"
ALLOC_MONITOR="${ALLOC_MONITOR:-true}"
ALLOC_ARGS="${ALLOC_ARGS:-}"
PID_MODE="${PID_MODE:-}"
PID_ARGS="${PID_ARGS:-}"
NAV2_PROFILE="${NAV2_PROFILE:-}"
NAV_BT="${NAV_BT:-stock}"
GNC_PARAMS="${HOME}/ros2_ws/install/usv_gnc/share/usv_gnc/config/gnc_params.yaml"

# Koşu ayarları record_run.sh tarafından kayıt klasörüne kopyalanır (çıkışta)
ACTIVE="${HOME}/usv_bags/active"
rm -rf "${ACTIVE}" && mkdir -p "${ACTIVE}"
if [[ -n "${NAV2_PROFILE}" ]]; then
    PFX="$(python3 "${HERE}/overlay/nav2_profile.py" "${NAV2_PROFILE}" | tail -1)"
    [[ -d "${PFX}" ]] || { echo "HATA: nav2 profili kurulamadı"; exit 1; }
    export AMENT_PREFIX_PATH="${PFX}:${AMENT_PREFIX_PATH}"
    cp "${PFX}/share/usv_bringup/config/nav2_params.yaml" "${ACTIVE}/nav2_params_used.yaml"
    echo "[nav2] profil ${NAV2_PROFILE}: ${PFX}"
fi
{
  echo "alloc_mode: ${ALLOC_MODE:-real_node}"
  echo "pid_mode: ${PID_MODE:-real_node}"
  echo "nav2_profile: ${NAV2_PROFILE:-none}"
  echo "nav_to_pose_bt: ${NAV_BT}"
  echo "mission_file: ${MISSION_FILE}"
  echo "started_wall: $(date -Iseconds)"
} > "${ACTIVE}/run_config.yaml"
read -r DLAT DLON DALT < <(python3 -c "import yaml,sys; d=yaml.safe_load(open(sys.argv[1]))['mission']['datum']; print(d[0], d[1], d[2] if len(d)>2 else 0.0)" "${MISSION_FILE}")
echo "datum ${DLAT}, ${DLON} (${MISSION_FILE})"

echo "[sim] /clock bekleniyor (PC'de köprü çalışıyor olmalı)..."
# Tip açıkça verilir: verilmezse echo, keşif bitmeden (çok katılımcılı ağda yavaş) "Could not determine the type" deyip hemen çıkar.
timeout 30 ros2 topic echo /clock rosgraph_msgs/msg/Clock --once >/dev/null || { echo "HATA: /clock gelmiyor. PC'de köprü açık mı, ROS_DOMAIN_ID aynı mı, aynı ağda mısınız?"; exit 1; }

# Önceki oturumlardan kalan (öksüz) gerçek-yığın düğümleri varsa başlama: eski mode_mux /ap/joy'a
# yazmaya devam eder ve tekneyi yönetir (2026-12-15 T5 denemesi: sabit komutla daire).
# Nav2'nin C++ düğümleri /opt/ros altında çalışır; profil kullanılınca komut satırlarında ros2_ws geçmez
stray="$(pgrep -af "${HOME}/ros2_ws/install/|${HOME}/.usv_sim_overlay/|alloc_overlay_node.py|heading_speed_overlay_node.py|/opt/ros/humble/lib/nav2_" || true)"
if [[ -n "${stray}" ]]; then
    echo "HATA: önceki oturumdan kalan düğümler çalışıyor, önce kapat:"
    echo "${stray}"
    echo "  kapatmak için: pkill -KILL -f \"${HOME}/ros2_ws/install/|${HOME}/.usv_sim_overlay/|alloc_overlay_node.py|heading_speed_overlay_node.py|/opt/ros/humble/lib/nav2_\""
    exit 1
fi
pids=()
trap 'kill ${pids[@]} 2>/dev/null; wait' EXIT INT TERM
ros2 launch usv_bringup nav2.launch.py use_sim_time:=true hitl:=true use_rviz:="${USE_RVIZ}" \
    datum_lat:="${DLAT}" datum_lon:="${DLON}" datum_alt:="${DALT}" engage:=false lidar:=false buoys:=true nav_to_pose_bt:="${NAV_BT}" &
pids+=($!)

# ---- allocation overlay (yalnız sim) ----
# gnc_params.yaml'daki thrust_allocator_node bölümü -p argümanlarına çevrilir (izleyici farklı isimle çalışır)
alloc_params() {
    python3 - "$GNC_PARAMS" <<'PY'
import sys, yaml
d = yaml.safe_load(open(sys.argv[1]))["thrust_allocator_node"]["ros__parameters"]
print(" ".join(f"-p {k}:={str(v).lower() if isinstance(v, bool) else v}" for k, v in d.items()))
PY
}
OVL="${HERE}/overlay/alloc_overlay_node.py"
if [[ -n "${ALLOC_MODE}" ]]; then
    echo "[alloc] gerçek thrust_allocator_node bekleniyor (bu oturumda durdurulacak, mod=${ALLOC_MODE})..."
    for _ in $(seq 1 60); do pgrep -f "lib/usv_gnc/thrust_allocator_node" >/dev/null && break; sleep 0.5; done
    echo "[alloc] durdurulacak süreç(ler):"; pgrep -af "lib/usv_gnc/thrust_allocator_node" || echo "  (eşleşen süreç YOK)"
    # INT -> TERM -> KILL; her adımda en fazla 5 s bekle (Jetson'da rclpy kapanışı 1 s'den uzun sürebiliyor)
    stopped=false
    for sig in INT TERM KILL; do
        pkill -"${sig}" -f "lib/usv_gnc/thrust_allocator_node" || true
        for _ in $(seq 1 25); do
            pgrep -f "lib/usv_gnc/thrust_allocator_node" >/dev/null || { stopped=true; break; }
            sleep 0.2
        done
        [[ "${stopped}" == "true" ]] && { echo "[alloc] gerçek allocator durduruldu (SIG${sig})"; break; }
    done
    if [[ "${stopped}" != "true" ]]; then
        echo "HATA: gerçek allocator durmadı:"; pgrep -af "lib/usv_gnc/thrust_allocator_node"; exit 1
    fi
    # shellcheck disable=SC2046,SC2086
    python3 "${OVL}" --ros-args -r __node:=thrust_allocator_node -r /ap/joy:=/gnc/ap_joy_auto \
        $(alloc_params) -p use_sim_time:=true -p allocation_mode:="${ALLOC_MODE}" -p publish_cmd:=true ${ALLOC_ARGS} &
    pids+=($!)
    # doğrulama: /gnc/ap_joy_auto'da tek yayıncı (overlay) olmalı
    sleep 6
    npub=$(ros2 topic info /gnc/ap_joy_auto 2>/dev/null | sed -n 's/Publisher count: //p')
    echo "[alloc] /gnc/ap_joy_auto yayıncı sayısı: ${npub:-?}"
    if [[ "${npub}" != "1" ]]; then
        echo "HATA: /gnc/ap_joy_auto'da ${npub:-?} yayıncı var (1 olmalı). Çalışan allocator süreçleri:"
        pgrep -af "thrust_allocator_node|alloc_overlay_node"
        exit 1
    fi
elif [[ "${ALLOC_MONITOR}" == "true" ]]; then
    # shellcheck disable=SC2046
    python3 "${OVL}" --ros-args -r __node:=alloc_monitor $(alloc_params) -p use_sim_time:=true \
        -p allocation_mode:=baseline -p publish_cmd:=false &
    pids+=($!)
fi

# ---- hız/yön PID overlay (yalnız sim) ----
if [[ -n "${PID_MODE}" ]]; then
    pid_params() {
        python3 - "$GNC_PARAMS" <<'PY'
import sys, yaml
d = yaml.safe_load(open(sys.argv[1]))["heading_speed_node"]["ros__parameters"]
print(" ".join(f"-p {k}:={str(v).lower() if isinstance(v, bool) else v}" for k, v in d.items()))
PY
    }
    REAL_HS="lib/usv_gnc/heading_speed_node"
    echo "[pid] gerçek heading_speed_node bekleniyor (bu oturumda durdurulacak, mod=${PID_MODE})..."
    for _ in $(seq 1 60); do pgrep -f "${REAL_HS}" >/dev/null && break; sleep 0.5; done
    stopped=false
    for sig in INT TERM KILL; do
        pkill -"${sig}" -f "${REAL_HS}" || true
        for _ in $(seq 1 25); do
            pgrep -f "${REAL_HS}" >/dev/null || { stopped=true; break; }
            sleep 0.2
        done
        [[ "${stopped}" == "true" ]] && { echo "[pid] gerçek heading_speed_node durduruldu (SIG${sig})"; break; }
    done
    [[ "${stopped}" == "true" ]] || { echo "HATA: gerçek heading_speed_node durmadı:"; pgrep -af "${REAL_HS}"; exit 1; }
    # shellcheck disable=SC2046,SC2086
    python3 "${HERE}/overlay/heading_speed_overlay_node.py" --ros-args -r __node:=heading_speed_node \
        $(pid_params) -p use_sim_time:=true -p pid_mode:="${PID_MODE}" ${PID_ARGS} &
    pids+=($!)
    sleep 6
    npub=$(ros2 topic info /gnc/surge_force 2>/dev/null | sed -n 's/Publisher count: //p')
    echo "[pid] /gnc/surge_force yayıncı sayısı: ${npub:-?}"
    if [[ "${npub}" != "1" ]]; then
        echo "HATA: /gnc/surge_force'ta ${npub:-?} yayıncı var (1 olmalı):"; pgrep -af "heading_speed"; exit 1
    fi
fi

if [[ "${SEND_MISSION}" == "true" ]]; then
    sleep "${MISSION_DELAY}"
    if [[ "${MISSION_MODE}" == "run_mission" ]]; then
        ros2 run usv_mission run_mission --ros-args -p mission_file:="${MISSION_FILE}" -p use_sim_time:=true &
        pids+=($!)
    else
        python3 "${HERE}/send_waypoints.py" "${MISSION_FILE}"
    fi
fi
wait
