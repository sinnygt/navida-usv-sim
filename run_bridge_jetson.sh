#!/usr/bin/env bash
# Köprüyü Jetson'daki GERÇEK yığınla çalışacak şekilde başlatır (bu PC'de, Humble terminalinde).
#   - /odom ve odom->base_link'i Jetson'daki gnss_odom_node üretir  -> publish_odom:=false
#   - map->odom, base_link->rslidar/zed_camera_link Jetson'da yayınlanır -> static_tf_mode:=extras
#   - motor komutu ArduPilot'un dinlediği /ap/joy'dan (mode_mux çıkışı) alınır
#   - işaretler Jetson'daki thrust_allocator ayarının (invert_left: true, invert_right: false) tersi
set -e
source /opt/ros/humble/setup.bash
cd "$(dirname "$0")"
exec python3 usv_ros_bridge.py --ros-args \
    -p publish_odom:=false \
    -p static_tf_mode:=extras \
    -p "joy_topics:=['/ap/joy']" \
    -p joy_sign_left:=-1.0 -p joy_sign_right:=1.0 \
    "$@"
