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
read -r DLAT DLON DALT < <(python3 -c "import yaml,sys; d=yaml.safe_load(open(sys.argv[1]))['mission']['datum']; print(d[0], d[1], d[2] if len(d)>2 else 0.0)" "${MISSION_FILE}")
echo "datum ${DLAT}, ${DLON} (${MISSION_FILE})"

echo "[sim] /clock bekleniyor (PC'de köprü çalışıyor olmalı)..."
# Tip açıkça verilir: verilmezse echo, keşif bitmeden (çok katılımcılı ağda yavaş) "Could not determine the type" deyip hemen çıkar.
timeout 30 ros2 topic echo /clock rosgraph_msgs/msg/Clock --once >/dev/null || { echo "HATA: /clock gelmiyor. PC'de köprü açık mı, ROS_DOMAIN_ID aynı mı, aynı ağda mısınız?"; exit 1; }

pids=()
trap 'kill ${pids[@]} 2>/dev/null; wait' EXIT INT TERM
ros2 launch usv_bringup nav2.launch.py use_sim_time:=true hitl:=true use_rviz:="${USE_RVIZ}" \
    datum_lat:="${DLAT}" datum_lon:="${DLON}" datum_alt:="${DALT}" engage:=false lidar:=false buoys:=true &
pids+=($!)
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
