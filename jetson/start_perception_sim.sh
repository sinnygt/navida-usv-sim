#!/usr/bin/env bash
# Kamera algı zincirini (RT-DETR -> depth_fusion [+ renk]) Isaac ROS container'ında, ZED SÜRÜCÜSÜZ başlatır.
# Jetson HOST'unda çalışır. Gerçek rtdetr_zed_tracker deposundaki hiçbir dosyayı değiştirmez; sadece
# container'da onun launch/betiklerini farklı argümanlarla çağırır.
#
#   Gerçek:  ZED sürücüsü + zed_mono_rect fragment'ı -> /image_rect -> RT-DETR -> /detections_output
#   Sim:     Isaac Sim (PC) -> /image_rect, /zed_node/left/..., /zed_node/depth/... -> aynı RT-DETR
#
# Kullanım (iki ayrı terminal, ikisi de Jetson'da):
#   ~/usv_sim_link/start_perception_sim.sh rtdetr     # 1) RT-DETR (TensorRT), sadece rtdetr fragment'ı
#   ~/usv_sim_link/start_perception_sim.sh fusion     # 2) depth_fusion + class_remap + renk + overlay
#   ~/usv_sim_link/start_perception_sim.sh stop       # ikisini de kapat
#
# Container çalışmıyorsa önce (ayrı terminalde, açık kalmalı):
#   bash /mnt/nova_ssd/workspaces/isaac_ros-dev/src/rtdetr_zed_tracker/scripts/_coldstart.sh
#
# Ortam değişkenleri:
#   CONF=0.8        RT-DETR güven eşiği (gerçekteki pipeline.sh ile aynı). Sim render'ında tespit
#                   gelmezse düşürüp dene: CONF=0.4
#   COLOR=true      class_remap + renk sınıflandırma (start_all_color.sh ile aynı; engage'e kapılı)
#   OVERLAY=true    /overlay_node/tracks_overlay (RViz/rqt'de kutulu görüntü)
set -euo pipefail

CONTAINER="isaac_ros_dev-aarch64-container"
WS="/workspaces/isaac_ros-dev"                       # container İÇİ yol
S="$WS/src/rtdetr_zed_tracker/scripts"
CONF="${CONF:-0.8}"
COLOR="${COLOR:-true}"
OVERLAY="${OVERLAY:-true}"

running() { [ -n "$(docker ps -q --filter "name=$CONTAINER" --filter status=running 2>/dev/null)" ]; }

case "${1:-}" in
  rtdetr)
    # pipeline.sh'in son satırı, zed_mono_rect OLMADAN. interface_specs gerçek sistemdeki dosya (640x360);
    # sim de 640x360 yayınlıyor, ResizeNode girişi birebir aynı.
    CMD="source /opt/ros/humble/setup.bash; source $WS/install/setup.bash 2>/dev/null; \
export FASTRTPS_DEFAULT_PROFILES_FILE=$WS/src/rtdetr_zed_tracker/shm_profile.xml; \
ros2 launch isaac_ros_examples isaac_ros_examples.launch.py launch_fragments:=rtdetr \
  engine_file_path:=$WS/isaac_ros_assets/models/rtdetr/best.plan \
  interface_specs_file:=$WS/isaac_ros_assets/isaac_ros_rtdetr/zed_quickstart_interface_specs.json \
  confidence_threshold:=$CONF" ;;
  fusion)
    # run_tracking.sh kendi profilini ayarlar ve eski kopyaları öldürür. Derinlik camera_info'su sim'de
    # ayrı yayınlanmıyor (kayıtlı derinlik = sol görüntünün iç parametreleri), o yüzden sol camera_info.
    ARGS="depth_info_topic:=/zed_node/left/camera_info enable_overlay:=$OVERLAY"
    [ "$COLOR" = "true" ] && ARGS="enable_class_remap:=true enable_color_refinement:=true $ARGS"
    CMD="bash '$S/run_tracking.sh' $ARGS" ;;
  stop)
    running || { echo "container çalışmıyor"; exit 0; }
    docker exec -u root "$CONTAINER" bash -c \
      'pkill -f "launch_fragments:=rtdetr" ; pkill -f component_container ; \
       for n in depth_fusion_node overlay_node color_classification_node class_remap_node; do \
         pkill -9 -f "lib/rtdetr_zed_tracker/$n"; done' || true
    echo "algı düğümleri durduruldu"; exit 0 ;;
  *)
    sed -n '2,22p' "$0"; exit 2 ;;
esac

running || { echo "Container '$CONTAINER' çalışmıyor. Önce ayrı terminalde:"; \
  echo "  bash /mnt/nova_ssd/workspaces/isaac_ros-dev/src/rtdetr_zed_tracker/scripts/_coldstart.sh"; exit 1; }

# _attach.sh ile aynı giriş: admin kullanıcısı, workspace cwd, login shell.
# terminal yoksa (campaign_jetson.sh arka planda başlatır) -t verilmez
TTY=-i; [ -t 0 ] && TTY=-it
exec docker exec $TTY -u admin -w "$WS" "$CONTAINER" bash -lc "$CMD"
