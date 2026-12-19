#!/usr/bin/env bash
# Toplu koşu (run) yardımcısı, JETSON tarafı. PC'deki run/run.py bunu ssh ile çağırır;
# elle de kullanılabilir. Gerçek sisteme (~/ros2_ws) hiçbir şey yazmaz.
#
#   run_jetson.sh cleanup                     önceki oturumdan kalan her şeyi kapat, temiz olduğunu doğrula
#   run_jetson.sh container                   Isaac ROS container'ı çalışıyor mu
#   run_jetson.sh perception                  RT-DETR + fusion'ı arka planda başlat
#   run_jetson.sh wait_topic TOPIC SANİYE     topic'ten bir mesaj gelene kadar bekle
#   run_jetson.sh stack KEY=VAL ...           start_usv_sim.sh'i (SEND_MISSION=false) arka planda başlat
#   run_jetson.sh has_token JETON              stack.env bu jetonla mı yazıldı (run.py zaman aşımı kontrolü)
#   run_jetson.sh wait_ready SANİYE           Nav2 aktif + (ALLOC_MODE/PID_MODE varsa) tek yayıncı doğrulaması
#   run_jetson.sh record AD GÖREV.yaml        record_run.sh'i arka planda başlat, kayıt klasörünü yaz
#   run_jetson.sh stop_record                 kaydı Ctrl-C ile durdur (run_config kopyalanır)
#   run_jetson.sh stop_stack                  yığını Ctrl-C ile durdur
#   run_jetson.sh version                     navida-usv-sim commit'i
#
# Arka plan süreçleri kendi süreç gruplarında başlar (start_bg); durdurma, gruba SIGINT gönderir
# (elle Ctrl-C ile aynı).
set -u
L="$HOME/usv_sim_link"
LOGD="$HOME/usv_bags/run_logs"
mkdir -p "$LOGD"
PAT="${HOME}/ros2_ws/install/|${HOME}/.usv_sim_overlay/|alloc_overlay_node.py|heading_speed_overlay_node.py|/opt/ros/humble/lib/nav2_"
CONTAINER="isaac_ros_dev-aarch64-container"

ros_env() { set +u; source /opt/ros/humble/setup.bash; source "$HOME/ros2_ws/install/setup.bash"; set -u; }

# Bir süreç grubuna sinyal gönder (pid dosyasından), en fazla $3 s bekle, sonra KILL
stop_group() {   # pidfile isim bekleme
    local pf="$1" name="$2" wait_s="${3:-20}" pid pgid
    [ -f "$pf" ] || { echo "$name: pid dosyası yok"; return 0; }
    pid="$(cat "$pf")"
    pgid="$(ps -o pgid= -p "$pid" 2>/dev/null | tr -d ' ')"
    if [ -z "$pgid" ]; then echo "$name: zaten kapalı"; rm -f "$pf"; return 0; fi
    kill -INT -- "-$pgid" 2>/dev/null
    for _ in $(seq 1 "$((wait_s * 5))"); do
        kill -0 -- "-$pgid" 2>/dev/null || { echo "$name: durdu (INT)"; rm -f "$pf"; return 0; }
        sleep 0.2
    done
    kill -KILL -- "-$pgid" 2>/dev/null
    echo "$name: INT ile durmadı, KILL"; rm -f "$pf"
}

# Yeni oturum/süreç grubunda başlat, grubun liderinin pid'ini yaz. Python ile: bash'in '&'i çocukta
# SIGINT'i yok sayılır yapar ve exec'ten sonra da öyle kalır; Popen ile başlayan süreçte SIGINT varsayılandır.
start_bg() {     # pidfile logfile komut...
    python3 -c 'import subprocess, sys
p = subprocess.Popen(sys.argv[3:], stdout=open(sys.argv[2], "w"), stderr=subprocess.STDOUT,
                     stdin=subprocess.DEVNULL, start_new_session=True)
open(sys.argv[1], "w").write(str(p.pid))' "$@"
}

cmd="${1:-}"; shift || true
case "$cmd" in
  cleanup)
    stop_group "$LOGD/record.pid" kayıt 20 >/dev/null
    stop_group "$LOGD/stack.pid" yığın 15 >/dev/null
    "$L/start_perception_sim.sh" stop >/dev/null 2>&1
    pkill -INT -f "ros2 bag record" 2>/dev/null
    pkill -INT -f "$PAT" 2>/dev/null; sleep 4
    pkill -KILL -f "$PAT" 2>/dev/null; pkill -KILL -f "ros2 bag record" 2>/dev/null; sleep 1
    ros_env; ros2 daemon stop >/dev/null 2>&1; ros2 daemon start >/dev/null 2>&1
    left="$(pgrep -af "$PAT|ros2 bag record" || true)"
    if [ -n "$left" ]; then echo "HATA: kapanmayan süreçler:"; echo "$left"; exit 1; fi
    echo "temiz" ;;

  container)
    [ -n "$(docker ps -q --filter "name=$CONTAINER" --filter status=running 2>/dev/null)" ] && echo ok || {
        echo "HATA: $CONTAINER çalışmıyor. Ayrı terminalde (açık kalmalı):"
        echo "  bash /mnt/nova_ssd/workspaces/isaac_ros-dev/src/rtdetr_zed_tracker/scripts/_coldstart.sh"; exit 1; } ;;

  perception)
    start_bg "$LOGD/rtdetr.pid" "$LOGD/rtdetr.log" "$L/start_perception_sim.sh" rtdetr
    sleep "${RTDETR_WAIT:-15}"
    start_bg "$LOGD/fusion.pid" "$LOGD/fusion.log" "$L/start_perception_sim.sh" fusion
    echo "başladı (log: $LOGD/rtdetr.log, $LOGD/fusion.log)" ;;

  wait_topic)
    topic="$1"; secs="${2:-60}"; ros_env
    end=$(( $(date +%s) + secs ))
    while [ "$(date +%s)" -lt "$end" ]; do
        timeout 8 ros2 topic echo "$topic" --once --no-arr >/dev/null 2>&1 && { echo "ok: $topic"; exit 0; }
        sleep 2
    done
    echo "HATA: $topic ${secs} s içinde gelmedi"; exit 1 ;;

  stack)
    rm -f "$LOGD/stack.log"
    printf '%s\n' "$@" > "$LOGD/stack.env"
    start_bg "$LOGD/stack.pid" "$LOGD/stack.log" env "$@" SEND_MISSION=false "$L/start_usv_sim.sh"
    echo "başladı (log: $LOGD/stack.log)" ;;

  has_token)
    # run.py: stack zaman aşımına düştüyse komut gerçekten çalıştı mı
    grep -qx "RUN_TOKEN=${1:?jeton}" "$LOGD/stack.env" 2>/dev/null && { echo "jeton var"; exit 0; }
    echo "jeton yok"; exit 1 ;;

  wait_ready)
    secs="${1:-150}"; ros_env
    end=$(( $(date +%s) + secs ))
    pid="$(cat "$LOGD/stack.pid" 2>/dev/null)"
    active=false
    while [ "$(date +%s)" -lt "$end" ]; do
        if grep -q "^HATA" "$LOGD/stack.log" 2>/dev/null || ! kill -0 "$pid" 2>/dev/null; then
            echo "HATA: yığın durdu:"; grep -A6 "^HATA" "$LOGD/stack.log" | head -20; tail -5 "$LOGD/stack.log"; exit 1
        fi
        if [ "$active" = false ] && ros2 lifecycle get /bt_navigator 2>/dev/null | grep -q "^active"; then
            active=true; echo "Nav2 aktif"
        fi
        if [ "$active" = true ]; then
            # ALLOC_MODE verildiyse start_usv_sim tek yayıncı kontrolünü yazar; onu da bekle
            ready=true
            if grep -q "^ALLOC_MODE=." "$LOGD/stack.env" 2>/dev/null; then
                grep -q "^\[alloc\] /gnc/ap_joy_auto yayıncı sayısı: 1" "$LOGD/stack.log" || ready=false
            fi
            if grep -q "^PID_MODE=." "$LOGD/stack.env" 2>/dev/null; then
                grep -q "^\[pid\] /gnc/surge_force yayıncı sayısı: 1" "$LOGD/stack.log" || ready=false
            fi
            [ "$ready" = true ] && { sleep 3; echo "hazır"; exit 0; }
        fi
        sleep 2
    done
    echo "HATA: yığın ${secs} s içinde hazır olmadı"; tail -15 "$LOGD/stack.log"; exit 1 ;;

  record)
    name="$1"; mission="$2"; rm -f "$LOGD/record.log"
    start_bg "$LOGD/record.pid" "$LOGD/record.log" env MISSION_FILE="$mission" "$L/record_run.sh" "$name"
    for _ in $(seq 1 60); do
        grep -q "start_usv_sim.sh'i şimdi başlat" "$LOGD/record.log" 2>/dev/null && break; sleep 0.5
    done
    out="$(sed -n 's/^\[kayıt\] hazırlanıyor: //p' "$LOGD/record.log" | head -1)"
    [ -n "$out" ] || { echo "HATA: kayıt başlamadı"; cat "$LOGD/record.log"; exit 1; }
    sleep 3   # ros2 bag aboneliklerini kursun
    echo "RUN_DIR=$out" ;;

  stop_record)
    stop_group "$LOGD/record.pid" kayıt 30
    grep "^\[kayıt\] bitti" "$LOGD/record.log" || echo "UYARI: 'bitti' satırı yok" ;;

  stop_stack)
    stop_group "$LOGD/stack.pid" yığın 20 ;;

  version)
    git -C "$HOME/navida-usv-sim" rev-parse --short HEAD ;;

  *)
    sed -n '2,16p' "$0"; exit 2 ;;
esac
