#!/usr/bin/env bash
# Isaac Sim'i LiDAR + ZED ROS 2 yayınıyla başlatır.
# Isaac'in kendi Humble kütüphaneleri (Python 3.12) kullanılır; /opt/ros/humble BU kabukta source EDİLMEMELİ.
#   ./run_sensors.sh                       -> --ros --sensors all
#   ./run_sensors.sh --sensors lidar       -> sadece LiDAR (ek argümanlar usv_sim.py'ye geçer)
set -e
VENV="${ISAACSIM_VENV:-$HOME/isaacsim-env}"
ISAAC="$VENV/lib/python3.12/site-packages/isaacsim"
ROSLIB="$ISAAC/exts/isaacsim.ros2.core/humble/lib"
[ -d "$ROSLIB" ] || { echo "Humble kütüphaneleri bulunamadı: $ROSLIB"; exit 1; }

# sistem ROS ortamından gelen (Python 3.10) yolları temizle
unset PYTHONPATH AMENT_PREFIX_PATH COLCON_PREFIX_PATH CMAKE_PREFIX_PATH
LD_LIBRARY_PATH="$(echo "${LD_LIBRARY_PATH:-}" | tr ':' '\n' | grep -v '/opt/ros' | paste -sd: -)"

export ROS_DISTRO=humble
export RMW_IMPLEMENTATION=rmw_fastrtps_cpp
export ROS_DOMAIN_ID="${ROS_DOMAIN_ID:-0}"
export LD_LIBRARY_PATH="$ROSLIB${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"

cd "$(dirname "$0")"
EXTRA=("$@")
[[ " ${EXTRA[*]} " == *" --sensors "* ]] || EXTRA=(--sensors all "${EXTRA[@]}")
exec "$VENV/bin/python" usv_sim.py --ros "${EXTRA[@]}"
