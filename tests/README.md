# İzole testler (plan madde 9)

PC'de, Jetson yığını OLMADAN çalışır: script /gnc/surge_force ve /gnc/yaw_moment yayınlar ve her mod için
`jetson/overlay/alloc_overlay_node.py`'yi kendisi başlatır (o da /ap/joy yayınlar).

```bash
# Terminal 1 (PC): boş deniz, koşularla aynı dalga
./run_sensors.sh --sensors none --course none --hs 0.10 --tp 2.2 --wind 0 --current 0
# Terminal 2 (PC): köprü
./run_bridge_jetson.sh
# Terminal 3 (PC): testler (ROS 2 Humble ortamı)
source /opt/ros/humble/setup.bash
python3 tests/isolated_tests.py --backend ros --out ~/usv_bags/isolated
python3 tests/analyze_isolated.py ~/usv_bags/isolated/ros_<tarih>.csv
```

Testler: 1-4 tek itici ileri/geri (doğrudan komut), 5 saf ileri, 6 duruştan saf yaw, 7 0.5 m/s'den fren,
8/10 hareket halinde 90° iskele/sancak, 9 180°, 11 tam ileri + tam yaw, 12 düz çizgi.
8-10 ve 12'de yön/hız kontrolü heading_speed_node'un EMÜLASYONUDUR (aynı kazanç ve hız takvimi).

`--backend model`: Isaac olmadan aynı fizik modelini Python'da entegre eder (ön izleme; Isaac sonucu değildir).
