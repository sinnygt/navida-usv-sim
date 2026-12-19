# sysid: tekne modelinin saha verisinden tanımlanması

## identify.py (ilk tanımlama)
otonom_test2 ile eğitim, usv_lidar_otonom ile doğrulama. `usv_physics.NavidaCatParams` bu sonuçtan gelir:

    u' = 0.323 (fL+fR) - 0.335 |u|u
    r' = 0.488 (fR-fL) - 1.754 r - 2.062 |r|r
    f(x) = x (x >= 0), 0.4 x (x < 0)

## identify_v2.py (Aralık 2026 yeniden doğrulama)
Altı saha kaydı, yalnız AUTO bölümleri (`gnc__control_mode.jsonl`), batarya voltajı ile:

    python3 sysid/identify_v2.py ~/Documents/bags \
        --runs otonom_test,otonom_test2,usv_lidar_otonom,duvarli_plan,duvarli_plan_r100,nav_plan \
        --plot sysid/fig_sysid_v2.png --out sysid/identify_v2.json

Önemli: `/gnc/ap_joy_auto` eksen işaretleri oturuma göre değişiyor (allocator invert ayarı sahada değiştirilmiş).
`SIGNS` tablosu dört işaret kombinasyonunun açık çevrim uyumu karşılaştırılarak belirlendi:

| kayıt | L | R |
|---|---|---|
| otonom_test, otonom_test2, usv_lidar_otonom | axes[0] | -axes[2] |
| duvarli_plan, duvarli_plan_r100, nav_plan | -axes[0] | axes[2] |

Sonuç: mevcut sim modeli 20 s açık çevrim tekrar oynatmada saha hızını u RMSE 0.09-0.13 m/s, ortalama
sapma -0.05..+0.05 m/s ile izliyor (dolu batarya). Serbest yeniden kestirim leave-one-out testte daha iyi değil,
bu yüzden itki ve sönüm katsayıları değiştirilmedi. İki eksik eklendi (ikisi de varsayılan kapalı):

* Batarya: boş bataryada (nav_plan, 14.4-17.8 V) hız düşüyor. `usv_sim.py --battery-v V` itkiyi (V/18.5)^2 ile ölçekler.
* Bozucu: modelin açıklamadığı ivme sahada std ~0.07 m/s^2 (1.8 N) surge, ~0.15 rad/s^2 (1.0 N m) yaw,
  korelasyon süresi ~1 s. `usv_sim.py --disturb 1.0` bunu Ornstein-Uhlenbeck süreci olarak ekler
  (`run/run.py --disturb 1.0` her koşuya farklı tohum verir).

Not: Sahada aynı hızda daha yüksek `surge_force` görülmesi itki modelinden değil; allocator iki tarafta da aynı
((L+R) = 0.01 tau_x), sahadaki fazla komut bozucu ve hız PID integralinin birikmesinden geliyor.
