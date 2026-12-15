#!/usr/bin/env bash
# Bir parkur koşusunu analiz için kaydeder. Jetson HOST'unda çalışır (özel mesaj tipleri sadece burada tanımlı).
# Gerçek sisteme hiçbir şey yazmaz; sadece dinler.
#
# Kullanım (start_usv_sim.sh'ten ÖNCE başlat, görev bitince Ctrl-C):
#   ~/usv_sim_link/record_run.sh corridor_t1
#
# Çıktı: ~/usv_bags/<tarih>_<ad>/
#   bag/          rosbag2 (sqlite3)
#   msg_defs/     kayıttaki özel mesajların .msg tanımları -> PC'de ROS paketi olmadan okunur
#   mission.yaml  koşunun görev dosyası
#   meta.yaml     git sürümleri, parametre özeti
#
# Ortam değişkenleri:
#   MISSION_FILE   (varsayılan ~/usv_sim_link/mission_tum_corridor.yaml)
#   CLOUD=true     /buoys/cloud_filtered (süzülmüş LiDAR bulutu; şekil için, ~1-3 MB/s)
#   IMAGES=false   /zed_node/left/image_rect_color + overlay (~7 MB/s; sadece görsel şekil gerekiyorsa)
# -e YOK bilerek: isteğe bağlı adımlar (msg kopyası, git sürümü) hata verse de kayıt başlamalı.
set -u

NAME="${1:-run}"
MISSION_FILE="${MISSION_FILE:-$HOME/usv_sim_link/mission_tum_corridor.yaml}"
CLOUD="${CLOUD:-true}"
IMAGES="${IMAGES:-false}"
OUT="$HOME/usv_bags/$(date +%Y%m%d_%H%M%S)_${NAME}"

echo "[kayıt] hazırlanıyor: $OUT"
set +u
source /opt/ros/humble/setup.bash
source "$HOME/ros2_ws/install/setup.bash" || { echo "HATA: ~/ros2_ws/install/setup.bash yok"; exit 1; }
set -u

TOPICS=(
  /clock /tf /tf_static
  # konum: tahmin (gerçek localization) ve sim gerçeği (köprü, gürültüsüz)
  /odom /sim/ground_truth/odom
  /filter/positionlla /filter/quaternion /filter/velocity /imu/angular_velocity
  # güdüm / kontrol: Nav2 -> ILOS (cmd_vel: linear.x = hız ref, angular.z = yön hatası) -> kuvvet -> motor
  /cmd_vel /gnc/surge_force /gnc/yaw_moment /gnc/control_mode /ap/joy /gnc/ap_joy_auto
  # allocation debug (overlay/alloc_overlay_node.py) ve simde gerçekten uygulanan itki (köprü)
  /gnc/alloc_debug /sim/debug/actuation /behavior_tree_log
  /plan /local_plan /local_costmap/local_costmap/active_segment
  # costmap'ler: always_send_full_costmap=True, her mesaj tam harita (local 120x120 @2 Hz, global @0.2 Hz)
  /local_costmap/costmap /global_costmap/costmap
  # görev
  /mission_waypoints /mission_status /mission_waypoints_cmd
  # algı ve harita
  /buoys/tracked_poses /buoy_mapper_node/buoys /buoy_mapper_node/buoys_tentative /buoy_mapper_node/buoy_markers
  /detections_output /depth_fusion_node/tracked_objects
)
[ "$CLOUD" = "true" ] && TOPICS+=(/buoys/cloud_filtered)
[ "$IMAGES" = "true" ] && TOPICS+=(/zed_node/left/image_rect_color /overlay_node/tracks_overlay)

mkdir -p "$OUT/msg_defs"

# Özel mesaj tanımları: package.xml'i olan ve msg/ altında .msg bulunan her paket (sembolik bağlar izlenir:
# rtdetr_zed_tracker_msgs /mnt/nova_ssd'de)
n_pkg=0
while IFS= read -r px; do
  d="$(dirname "$px")"
  ls "$d"/msg/*.msg >/dev/null 2>&1 || continue
  pkg="$(sed -n 's:.*<name>\(.*\)</name>.*:\1:p' "$px" 2>/dev/null | head -1)"
  [ -n "$pkg" ] || pkg="$(basename "$d")"
  mkdir -p "$OUT/msg_defs/$pkg/msg" && cp "$d"/msg/*.msg "$OUT/msg_defs/$pkg/msg/" && n_pkg=$((n_pkg + 1))
done < <(find -L "$HOME/ros2_ws/src" -name package.xml -not -path '*/build/*' -not -path '*/install/*' \
           -not -path '*/ardupilot/*' 2>/dev/null)

cp "$MISSION_FILE" "$OUT/mission.yaml" 2>/dev/null || echo "UYARI: görev dosyası yok: $MISSION_FILE"

{
  echo "name: $NAME"
  echo "started_wall: $(date -Iseconds)"
  echo "mission_file: $MISSION_FILE"
  echo "ros2_ws_git: $(git -C "$HOME/ros2_ws" rev-parse --short HEAD 2>/dev/null || echo yok) $(git -C "$HOME/ros2_ws" rev-parse --abbrev-ref HEAD 2>/dev/null) dirty=$( [ -n "$(git -C "$HOME/ros2_ws" status --porcelain 2>/dev/null)" ] && echo yes || echo no)"
  echo "alloc_mode_env: ${ALLOC_MODE:-unset} (asıl kaynak: /gnc/alloc_debug mode alanı)"
  echo "usv_sim_git: $(git -C "$HOME/navida-usv-sim" rev-parse --short HEAD 2>/dev/null || echo yok)"
  echo "topics: [$(IFS=,; echo "${TOPICS[*]}")]"
} > "$OUT/meta.yaml"

echo "[kayıt] $OUT  ($n_pkg mesaj paketi tanımı kopyalandı: $(ls "$OUT/msg_defs" | tr '\n' ' '))"
echo "[kayıt] start_usv_sim.sh'i şimdi başlat; görev bitince burada Ctrl-C."
trap 'echo; cp -r "$HOME/usv_bags/active" "$OUT/run_config" 2>/dev/null; echo "[kayıt] bitti: $OUT"; du -sh "$OUT"; echo "ended_wall: $(date -Iseconds)" >> "$OUT/meta.yaml"' EXIT
ros2 bag record -o "$OUT/bag" "${TOPICS[@]}"
