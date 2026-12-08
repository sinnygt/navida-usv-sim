#!/usr/bin/env bash
# JETSON'da çalışır: ros2_ws'i GitHub'a (private) yüklemeye hazırlar. Hiçbir şey PUSH ETMEZ.
#   bash ~/usv_sim_link/github_hazirla.sh
# Sonunda ne commit'lendiğini gösterir; push PC'den yapılır.
set -euo pipefail
cd ~/ros2_ws
WS=$(pwd)

echo "=== 1) usv_buoy_detection: yerel değişiklikler kendi deposuna commit'leniyor"
if [[ -n "$(git -C src/usv_buoy_detection status --porcelain)" ]]; then
    git -C src/usv_buoy_detection add -A
    git -C src/usv_buoy_detection commit -q -m "Jetson çalışma kopyası: detektör ve ayar güncellemeleri"
fi
git -C src/usv_buoy_detection log --oneline -3

echo "=== 2) Üçüncü taraf paketlerdeki yerel değişiklikler yama olarak saklanıyor (vendor_patches/)"
mkdir -p vendor_patches
git -C src/rslidar_sdk diff > vendor_patches/rslidar_sdk.patch
git -C src/ros2_ws diff -- src/xsens_mti_ros2_driver > vendor_patches/xsens_mti_ros2_driver.patch
# NTRIP kullanıcı adı ve parolası GitHub'a GİTMEZ: yer tutucuyla değiştirilir.
git -C src/ros2_ws diff -- src/ntrip \
    | sed -E 's/^([+-][[:space:]]*(username|password)[[:space:]]*:).*/\1 "<DOLDUR>"/' \
    > vendor_patches/ntrip.patch
if grep -Eq '^[+-][[:space:]]*(username|password)[[:space:]]*:[[:space:]]*[^"<[:space:]]' vendor_patches/ntrip.patch; then
    echo "HATA: ntrip.patch içinde hâlâ kimlik bilgisi var, durduruldu."; exit 1
fi
cat > vendor_patches/README.md <<EOF
# Üçüncü taraf paketlerdeki yerel değişiklikler

Bu paketler submodule olarak upstream commit'ine sabitlendi; teknedeki ayarlar burada yama olarak duruyor.

| Paket | Upstream | Commit | Yama |
| --- | --- | --- | --- |
| src/rslidar_sdk | $(git -C src/rslidar_sdk remote get-url origin) | $(git -C src/rslidar_sdk rev-parse --short HEAD) | rslidar_sdk.patch (config/config.yaml) |
| src/rslidar_msg | $(git -C src/rslidar_msg remote get-url origin) | $(git -C src/rslidar_msg rev-parse --short HEAD) | — |
| src/ros2_ws (Xsens + NTRIP) | $(git -C src/ros2_ws remote get-url origin) | $(git -C src/ros2_ws rev-parse --short HEAD) | xsens_mti_ros2_driver.patch, ntrip.patch |

Uygulamak için (klonladıktan sonra):

    git submodule update --init --recursive
    git -C src/rslidar_sdk apply ../../vendor_patches/rslidar_sdk.patch
    git -C src/ros2_ws apply ../../vendor_patches/xsens_mti_ros2_driver.patch ../../vendor_patches/ntrip.patch

ntrip.patch'teki kullanıcı adı ve parola "<DOLDUR>" olarak bırakıldı; teknede elle girin.
EOF

echo "=== 3) İç içe depolar submodule olarak ekleniyor (dosyalara dokunulmaz)"
add_sub() {  # yol url
    if ! git config -f .gitmodules --get "submodule.$1.url" >/dev/null 2>&1; then
        git submodule add -q "$2" "$1"
    fi
}
add_sub src/rslidar_sdk        https://github.com/RoboSense-LiDAR/rslidar_sdk.git
add_sub src/rslidar_msg        https://github.com/RoboSense-LiDAR/rslidar_msg.git
add_sub src/ros2_ws            https://github.com/xsenssupport/Xsens_MTi_ROS_Driver_and_Ntrip_Client.git
add_sub src/usv_buoy_detection https://github.com/sinnygt/usv_buoy_detection.git

echo "=== 4) Ana depo commit'i"
grep -qx '\*.bak' .gitignore || printf '\n# yedek dosyalar\n*.bak\n' >> .gitignore
git add .gitignore .gitmodules vendor_patches scripts/record.sh src/usv_recorder \
        scripts/start_usv.sh src/usv_gnc/config/gnc_params.yaml src/usv_mission/config/mission_teknofest.yaml
git commit -q -m "Saha sonrası güncellemeler; usv_recorder; sürücüler submodule, yerel ayarlar vendor_patches/"

echo
echo "=== HAZIR. Commit içeriği:"
git show --stat --oneline HEAD | head -40
echo
echo "Kalan commit'lenmemiş değişiklik (boş olmalı):"
git status --short
