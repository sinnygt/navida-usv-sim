#!/usr/bin/env python3
"""ROS'suz testler: jetson/overlay/heading_speed_overlay_node.py

    python3 tests/test_pid_overlay.py [--orig ~/ros2_ws/src/usv_gnc/usv_gnc/heading_speed_node.py]
"""
import argparse, ast, os, random, sys, types

HERE = os.path.dirname(os.path.abspath(__file__))
OVL = os.path.join(HERE, "..", "jetson", "overlay", "heading_speed_overlay_node.py")


def load_classes(path, names):
    """Dosyadan yalnız verilen sınıfları (ve gerekli importları) ROS olmadan yükler."""
    tree = ast.parse(open(path).read())
    body = [n for n in tree.body if isinstance(n, ast.ClassDef) and n.name in names]
    mod = types.ModuleType("m")
    exec(compile(ast.Module(body=body, type_ignores=[]), path, "exec"), mod.__dict__)
    return mod


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--orig", default=os.path.expanduser("~/ros2_ws/src/usv_gnc/usv_gnc/heading_speed_node.py"))
    a = ap.parse_args()
    ov = load_classes(OVL, {"PID", "SpeedPIDAW"})
    ok = True

    # 1) baseline: orijinal PID sınıfıyla birebir
    if os.path.exists(a.orig):
        org = load_classes(a.orig, {"PID"})
        rng = random.Random(0)
        for trial in range(200):
            kp, ki, kd, im = (rng.uniform(0, 300) for _ in range(4))
            p1, p2 = org.PID(kp, ki, kd, im), ov.PID(kp, ki, kd, im)
            for _ in range(500):
                e = rng.uniform(-3, 3); dt = rng.choice([1e-7, 1e-6, 0.01, 0.05, 0.2, rng.uniform(0, 0.2)])
                if p1.update(e, dt) != p2.update(e, dt):
                    ok = False; print("HATA: baseline orijinalden farklı"); break
        print("baseline == orijinal (100 000 adım):", ok)
    else:
        print("UYARI: orijinal dosya yok, baseline karşılaştırması atlandı:", a.orig)

    # 2) aw: pivot girişinde integral çıkışa katılmaz, çıkışta geri gelir, türev sıçraması yok
    s = ov.SpeedPIDAW(50, 5, 2, 20, out_hi=200, out_lo=-79)
    for _ in range(200):                       # seyir: integral birikir
        s.step(0.5, 0.2, 0.05)
    I_cruise = s._integral
    u = s.step(0.0, -0.6, 0.05)                # pivot girişi
    c1 = s.pivot and abs(u - 50 * -0.6) < 1e-9
    for _ in range(100):
        u = s.step(0.0, -0.4, 0.05)
    c2 = s._integral == 0.0 and u < 0
    s.step(0.03, -0.3, 0.05)                   # histerezis bandı: pivotta kalır
    c3 = s.pivot and s.n_pivot == 1
    for v in (0.0, 0.02, 0.0, 0.03, 0.0):      # salınımlı ref: yeni giriş sayılmaz
        s.step(v, -0.3, 0.05)
    c4 = s.n_pivot == 1
    s.step(0.5, 0.3, 0.05)                     # çıkış
    c5 = (not s.pivot) and abs(s._integral - (I_cruise + 0.3 * 0.05)) < 1e-9
    for name, c in [("pivot girişinde u = P", c1), ("pivotta I=0, fren", c2), ("histerezis", c3),
                    ("salınımda tek giriş", c4), ("çıkışta integral geri", c5)]:
        print(f"{name}: {c}"); ok &= c

    # 3) koşullu integrasyon: doyumda büyüyen yönde birikmez, azaltan yönde birikir
    s = ov.SpeedPIDAW(50, 5, 2, 20, out_hi=200, out_lo=-79)
    for _ in range(200):
        s.step(0.5, 5.0, 0.05)                 # P=250 > 200: I artmamalı
    c6 = s._integral == 0.0
    s._integral = 10.0; s._prev_err = -2.0
    s.step(0.5, -2.0, 0.05)                    # çıkış -50 < -79 değil; sonra alt doyum:
    s._integral = 10.0; s._prev_err = -3.0
    s.step(0.5, -3.0, 0.05)                    # çıkış -150+50 = -100 < -79, I azalırsa daha da doyar: bloklanır
    c7a = s._integral == 10.0
    s._integral = 18.0; s._prev_err = 3.9
    s.step(0.5, 3.9, 0.05)                     # üst doyum (195+90 > 200), e > 0: bloklanır
    s._integral = 18.0; s._prev_err = 3.9
    s.step(0.5, 3.9, 0.05)
    s._integral = 18.0; s._prev_err = -0.5     # hata negatif: I azalıyor, çıkış içeride: izin
    s.step(0.5, -0.5, 0.05)
    c7 = c7a and abs(s._integral - (18.0 - 0.025)) < 1e-9
    for name, c in [("doyumda birikmez", c6), ("hatayı azaltan yönde günceller", c7)]:
        print(f"{name}: {c}"); ok &= c

    # 4) aw, pivot olmayan ve doyumsuz bölgede baseline ile aynı
    p, s = ov.PID(50, 5, 2, 20), ov.SpeedPIDAW(50, 5, 2, 20, out_hi=200, out_lo=-79)
    rng = random.Random(1); same = True
    for _ in range(5000):
        e = rng.uniform(-0.5, 0.5)
        same &= abs(p.update(e, 0.05) - s.step(0.5, e, 0.05)) < 1e-9
    print("doyumsuz seyirde aw == baseline:", same); ok &= same

    print("SONUÇ:", "GEÇTİ" if ok else "KALDI")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
