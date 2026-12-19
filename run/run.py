#!/usr/bin/env python3
"""
run/run.py - aynı ayarla N koşuyu baştan sona otomatik çalıştırır (PC'de).

Her koşu: temizlik (PC + Jetson) -> Isaac Sim -> köprü -> /clock -> algı (RT-DETR + fusion) -> gerçek yığın
(SEND_MISSION=false) -> Nav2 hazır -> kayıt -> görev (send_waypoints --wait-done) -> kayıt durdur ->
yığın/algı/sim kapat -> rsync -> analyze_run + export_run_for_paper + run_metrics -> tabloya satır.
Grubun sonunda run_report ile özet tablo ve şekiller.

  python3 run/run.py --name t8_best --n 3 --preset best
  python3 run/run.py --name field_base --n 3 --preset field
  python3 run/run.py --name custom --n 2 --jetson-env "ALLOC_MODE=brake_priority NAV2_PROFILE=costmap_v2"
  python3 run/run.py --name rnd --n 3 --preset best --course sartname --course-seed 0,1,2
  python3 run/run.py --report-only            # tüm koşu gruplarının raporunu yeniden üret

Önkoşullar:
  - Jetson'da Isaac ROS container çalışıyor (ayrı terminal: _coldstart.sh). Betik kontrol eder.
  - ~/jetson SSHFS'e GEREK YOK; Jetson'a ssh (`ssh jetson`) ve rsync yeter.
  - Jetson'daki navida-usv-sim, PC'deki commit ile aynı (betik karşılaştırır, farklıysa uyarır).
  - PC'de: /opt/ros/humble, rosbags/numpy/matplotlib (analiz).

Çıktılar (PC):
  ~/usv_bags/<tarih>_<grup>_rNN/    her koşunun kaydı + analysis/ (fig_speed_position.png dahil) + course.json
  ~/usv_bags/runs/<grup>/      run.json, logs/, runs.csv, report/
  ~/usv_bags/runs/all_runs.csv     bütün grupların koşu satırları (karşılaştırma için)
"""
import argparse
import datetime as dt
import json
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
BAGS = Path.home() / "usv_bags"
RUNS_DIR = BAGS / "runs"
JETSON = os.environ.get("JETSON_HOST", "jetson")
JH = "~/usv_sim_link/run_jetson.sh"

PRESETS = {
    # saha yazılımı, saha parametreleri (Runs 1-2)
    "field": "",
    # T7/T8: simde en iyi bilinen ayar
    "best": "ALLOC_MODE=brake_priority NAV2_PROFILE=costmap_v2,keep_disc,fine_map NAV_BT=conditional",
    # best + hız PID anti-windup (pivot tutma + koşullu integrasyon)
    "best_aw": "ALLOC_MODE=brake_priority NAV2_PROFILE=costmap_v2,keep_disc,fine_map NAV_BT=conditional PID_MODE=aw",
}


class Abort(Exception):
    pass


def log(msg):
    print(f"[{dt.datetime.now():%H:%M:%S}] {msg}", flush=True)


def jet(args, timeout=120, check=True, logf=None):
    """Jetson'da run_jetson.sh çalıştır. Bağlantı KURULAMADIYSA (komut hiç çalışmadı) tekrar dener:
    yoğun DDS trafiğinde (LiDAR + kamera aynı ağda) ssh'in ilk bağlantısı zaman aşımına düşebiliyor."""
    cmd = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=20", "-o", "ServerAliveInterval=10",
           "-o", "ServerAliveCountMax=6", JETSON, f"{JH} {args}"]
    for attempt in range(1, 6):
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        except subprocess.TimeoutExpired:
            raise Abort(f"Jetson komutu zaman aşımı ({timeout} s): {args}")
        out = (r.stdout + r.stderr).strip()
        if r.returncode == 255 and re.search(r"connect to host|Connection timed out|No route to host|"
                                             r"Connection refused|Could not resolve", out) and attempt < 5:
            log(f"  ssh bağlanamadı ({attempt}/5), tekrar: {out.splitlines()[-1] if out else ''}")
            time.sleep(5 * attempt)
            continue
        break
    if logf:
        logf.write(f"$ jetson {args}\n{out}\n")
        logf.flush()
    if check and r.returncode != 0:
        raise Abort(f"Jetson '{args.split()[0]}' başarısız:\n{out}")
    return r.returncode, out


def start_stack(env, name, lf):
    """Yığını başlat. ssh bazen bağlanıp komutu hiç çalıştırmadan asılı kalıyor (2026-12-19 best_aw_r01:
    stack.env yazılmadı, 60 s zaman aşımı). Komut tek seferlik olduğu için körlemesine tekrar edilmez:
    her denemeye bir RUN_TOKEN eklenir, zaman aşımında Jetson'daki stack.env'de bu jeton var mı bakılır.
    Varsa yığın başlamıştır; yoksa yeniden denenir."""
    for attempt in range(1, 4):
        token = f"{name}_{int(time.time())}_{attempt}"
        try:
            jet(f"stack {env} RUN_TOKEN={token}", timeout=45, logf=lf)
            return
        except Abort as e:
            if "zaman aşımı" not in str(e):
                raise
            rc, out = jet(f"has_token {token}", timeout=45, check=False, logf=lf)
            if rc == 0:
                log("  stack: ssh cevabı gecikti ama yığın başlamış (jeton bulundu)")
                return
            log(f"  stack: ssh asılı kaldı, komut çalışmamış ({attempt}/3), temizleyip tekrar")
            jet("stop_stack", timeout=60, check=False, logf=lf)   # geç başlamış bir yığın kalmasın (algı açık kalır)
            time.sleep(5)
    raise Abort("yığın 3 denemede başlatılamadı (ssh asılı kalıyor)")


def ros_pc(cmd):
    return ["bash", "-c", f"source /opt/ros/humble/setup.bash && {cmd}"]


class PCProc:
    """PC'de kendi süreç grubunda çalışan arka plan süreci."""

    def __init__(self, name, cmd, logpath, cwd):
        self.name = name
        self.f = open(logpath, "w")
        self.p = subprocess.Popen(cmd, cwd=cwd, stdout=self.f, stderr=subprocess.STDOUT,
                                  stdin=subprocess.DEVNULL, start_new_session=True)

    def alive(self):
        return self.p.poll() is None

    def stop(self, wait=15):
        if self.alive():
            try:
                os.killpg(self.p.pid, signal.SIGINT)
                self.p.wait(wait)
            except (subprocess.TimeoutExpired, ProcessLookupError):
                try:
                    os.killpg(self.p.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
        self.f.close()


def pc_cleanup():
    for pat in ("usv_sim.py", "usv_ros_bridge.py"):   # RViz açık kalabilir (izlemek için)
        subprocess.run(["pkill", "-INT", "-f", pat], capture_output=True)
    time.sleep(3)
    for pat in ("usv_sim.py", "usv_ros_bridge.py"):
        subprocess.run(["pkill", "-KILL", "-f", pat], capture_output=True)
    time.sleep(1)
    left = subprocess.run(["pgrep", "-af", "usv_sim.py|usv_ros_bridge.py"], capture_output=True, text=True).stdout.strip()
    if left:
        raise Abort(f"PC'de kapanmayan süreçler:\n{left}")
    restart_daemon()


def restart_daemon():
    """ros2 CLI daemon'u bozulunca (xmlrpc Fault: !rclpy.ok()) her 'ros2 topic' çağrısı hata verir."""
    subprocess.run(ros_pc("ros2 daemon stop; ros2 daemon start"), capture_output=True, text=True, timeout=60)


def wait_clock(timeout, procs):
    """Köprünün /clock'unu bekle. ros2 CLI'nin ilk keşfi birkaç saniye sürer, deneme süresi bu yüzden uzun."""
    t0, last_msg, err = time.time(), 0, ""
    while time.time() - t0 < timeout:
        for p in procs:
            if not p.alive():
                raise Abort(f"PC: {p.name} kapandı (log: {p.f.name})")
        r = subprocess.run(ros_pc("timeout 20 ros2 topic echo /clock rosgraph_msgs/msg/Clock --once"),
                           capture_output=True, text=True)
        if r.returncode == 0:
            return time.time() - t0
        err = (r.stdout + r.stderr).strip()[-300:]
        if "rclpy.ok" in err or "xmlrpc" in err:
            log("  ros2 daemon bozuk, yeniden başlatılıyor")
            restart_daemon()
        if time.time() - last_msg > 30:
            log(f"  /clock bekleniyor ({time.time() - t0:.0f} s)")
            last_msg = time.time()
        time.sleep(2)
    raise Abort(f"/clock {timeout} s içinde gelmedi (sim veya köprü açılmadı). Son deneme: {err or 'çıktı yok'}")


def course_tag(course, seed):
    return "corridor" if course == "corridor" else f"seed{seed}"


def run_one(a, i, seed, cdir, table):
    name = f"{a.name}_r{i:02d}"
    tag = course_tag(a.course, seed)
    logs = cdir / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    lf = open(logs / f"{name}_steps.log", "w")
    sim = bridge = None
    run_dir_j = None
    t_start = time.time()
    result = dict(run=name, course=tag, status="?")
    try:
        log(f"=== {name} ({i}/{a.n}) parkur {tag} ===")
        log("temizlik (Jetson + PC)")
        jet("cleanup", timeout=90, logf=lf)
        pc_cleanup()

        log("Isaac Sim başlatılıyor")
        sim_cmd = ["./run_sensors.sh", "--sensors", a.sensors, "--zed-frame-skip", str(a.zed_frame_skip),
                   "--course", a.course, "--wind", str(a.wind), "--current", str(a.current)]
        if a.course == "sartname":
            sim_cmd += ["--course-seed", str(seed)]
        if a.disturb > 0:
            sim_cmd += ["--disturb", str(a.disturb), "--disturb-seed", str(i)]   # koşu başına farklı, tekrarlanabilir
        if a.battery_v:
            sim_cmd += ["--battery-v", str(a.battery_v)]
        if a.headless:
            sim_cmd += ["--headless"]
        sim_cmd += shlex.split(a.sim_args)
        sim = PCProc("sim", sim_cmd, logs / f"{name}_sim.log", REPO)
        time.sleep(5)
        bridge = PCProc("köprü", ros_pc("exec ./run_bridge_jetson.sh"), logs / f"{name}_bridge.log", REPO)
        dt_clock = wait_clock(a.sim_timeout, [sim, bridge])
        log(f"/clock geldi ({dt_clock:.0f} s)")

        mission = REPO / f"mission_tum_{tag}.yaml"
        course = REPO / f"parkur_{tag}.json"
        for p in (mission, course):
            if not p.exists() or time.time() - p.stat().st_mtime > 900:
                raise Abort(f"sim bu oturumda {p.name} yazmadı")
        mission_j = f"usv_bags/run_logs/mission_{tag}.yaml"
        subprocess.run(["scp", "-q", str(mission), f"{JETSON}:{mission_j}"], check=True)

        if not a.no_perception:
            log("algı: RT-DETR + fusion")
            jet("perception", timeout=60, logf=lf)
            jet(f"wait_topic /depth_fusion_node/tracked_objects {a.perception_timeout}",
                timeout=a.perception_timeout + 30, logf=lf)

        log(f"gerçek yığın: {a.jetson_env or '(saha ayarları)'}")
        start_stack(f"MISSION_FILE=$HOME/{mission_j} {a.jetson_env}", name, lf)
        rc, out = jet(f"wait_ready {a.stack_timeout}", timeout=a.stack_timeout + 30, logf=lf)
        log(out.splitlines()[-1] if out else "hazır")

        log("kayıt")
        rc, out = jet(f"record {name} $HOME/{mission_j}", timeout=90, logf=lf)
        m = re.search(r"RUN_DIR=(\S+)", out)
        if not m:
            raise Abort(f"kayıt klasörü alınamadı:\n{out}")
        run_dir_j = m.group(1)

        log(f"görev gönderiliyor, bitişi bekleniyor (en fazla {a.mission_timeout} s)")
        cmd = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=20", "-o", "ServerAliveInterval=10",
               "-o", "ServerAliveCountMax=12", JETSON,
               "bash -c 'source /opt/ros/humble/setup.bash && source ~/ros2_ws/install/setup.bash && "
               f"python3 ~/usv_sim_link/send_waypoints.py $HOME/{mission_j} --wait-done {a.mission_timeout}'"]
        with open(logs / f"{name}_mission.log", "w") as mf:
            p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            for line in p.stdout:
                mf.write(line)
                mf.flush()
                if line.startswith(("[görev", "SONUÇ", "HATA", "UYARI")) or "relay onayladı" in line:
                    log("  " + line.rstrip())
            rc = p.wait()
        result["status"] = {0: "SUCCEEDED", 3: "NAV2_FAIL", 4: "TIMEOUT"}.get(rc, f"SEND_ERROR({rc})")
        time.sleep(3)
    except Abort as e:
        result["status"] = "ABORT"
        result["error"] = str(e)
        log(f"HATA: {e}")
    except KeyboardInterrupt:
        result["status"] = "INTERRUPTED"
        log("kullanıcı durdurdu; kapatılıyor")
        raise
    finally:
        log("kapatma")
        if run_dir_j:
            try:
                jet("stop_record", timeout=60, check=False, logf=lf)
            except Abort as e:
                log(f"  {e}")
        for c in ("stop_stack", "cleanup"):
            try:
                jet(c, timeout=90, check=False, logf=lf)
            except Abort as e:
                log(f"  {e}")
        for p in (bridge, sim):
            if p:
                p.stop()
        lf.close()

    result["wall_s"] = round(time.time() - t_start)
    if run_dir_j and result["status"] not in ("ABORT",) and not a.no_analysis:
        run_dir = BAGS / Path(run_dir_j).name
        log(f"rsync -> {run_dir}")
        subprocess.run(["rsync", "-a", f"{JETSON}:{run_dir_j}/", f"{run_dir}/"], check=True)
        shutil.copy(REPO / f"parkur_{tag}.json", run_dir / "course.json")
        shutil.copytree(logs, run_dir / "run_logs", dirs_exist_ok=True,
                        ignore=lambda d, names: [n for n in names if not n.startswith(name)])
        try:
            analyse(run_dir, a.name, table)
            result["run_dir"] = str(run_dir)
        except subprocess.CalledProcessError as e:
            log(f"analiz hatası: {e}")
            result["status"] += "+ANALYSIS_ERROR"
    with open(cdir / "runs_status.jsonl", "a") as f:
        f.write(json.dumps(result, ensure_ascii=False) + "\n")
    log(f"=== {name}: {result['status']} ({result['wall_s']} s) ===")
    return result


def analyse(run_dir, group, table):
    py = sys.executable
    course = run_dir / "course.json"
    log("analiz: analyze_run")
    subprocess.run([py, str(REPO / "analysis/analyze_run.py"), str(run_dir), "--course", str(course)],
                   check=True, stdout=subprocess.DEVNULL)
    log("analiz: export_run_for_paper")
    subprocess.run([py, str(REPO / "analysis/export_run_for_paper.py"), str(run_dir), "--course", str(course)],
                   check=True, stdout=subprocess.DEVNULL)
    log("analiz: metrikler")
    for t in (table, RUNS_DIR / "all_runs.csv"):
        subprocess.run([py, str(REPO / "analysis/run_metrics.py"), str(run_dir), "--name", group,
                        "--course", str(course), "--table", str(t)], check=True,
                       stdout=subprocess.DEVNULL if t != table else None)


def report(table, out, names=""):
    args = [sys.executable, str(REPO / "analysis/run_report.py"), str(table), "--out", str(out)]
    if names:
        args += ["--names", names]
    subprocess.run(args, check=False)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--name", help="grup adı (koşular <ad>_rNN)")
    ap.add_argument("--n", type=int, default=3, help="koşu sayısı")
    ap.add_argument("--preset", choices=sorted(PRESETS), help="hazır Jetson ayarı")
    ap.add_argument("--jetson-env", default=None, help='start_usv_sim.sh ortamı, ör. "ALLOC_MODE=brake_priority NAV_BT=conditional"')
    ap.add_argument("--course", choices=["corridor", "sartname"], default="corridor")
    ap.add_argument("--course-seed", default="0", help="sartname için tohum(lar), virgülle; koşulara sırayla dağıtılır")
    ap.add_argument("--sensors", default="all", choices=["all", "lidar"])
    ap.add_argument("--zed-frame-skip", type=int, default=2)
    ap.add_argument("--wind", type=float, default=0.0)
    ap.add_argument("--current", type=float, default=0.0)
    ap.add_argument("--headless", action="store_true", help="Isaac Sim penceresiz")
    ap.add_argument("--disturb", type=float, default=0.0,
                    help="saha seviyesi bozucu (1.0 = saha kayıtlarındaki model dışı ivme), koşu no tohum olur")
    ap.add_argument("--battery-v", type=float, default=None, help="batarya voltajı [V] (itki (V/18.5)^2)")
    ap.add_argument("--sim-args", default="", help="usv_sim.py'ye ek argümanlar")
    ap.add_argument("--no-perception", action="store_true", help="kamera zincirini başlatma (yalnız LiDAR)")
    ap.add_argument("--sim-timeout", type=int, default=420)
    ap.add_argument("--perception-timeout", type=int, default=180)
    ap.add_argument("--stack-timeout", type=int, default=180)
    ap.add_argument("--mission-timeout", type=int, default=900, help="görev için duvar saati sınırı [s]")
    ap.add_argument("--no-analysis", action="store_true")
    ap.add_argument("--report-only", action="store_true", help="koşu yapma, all_runs.csv'den rapor üret")
    ap.add_argument("--names", default="", help="--report-only ile: karşılaştırılacak gruplar (virgülle)")
    a = ap.parse_args()

    RUNS_DIR.mkdir(parents=True, exist_ok=True)
    if a.report_only:
        report(RUNS_DIR / "all_runs.csv", RUNS_DIR / "report", a.names)
        return
    if not a.name:
        ap.error("--name gerekli")
    if a.jetson_env is None:
        a.jetson_env = PRESETS.get(a.preset or "field", "")
    cdir = RUNS_DIR / a.name
    cdir.mkdir(parents=True, exist_ok=True)
    table = cdir / "runs.csv"
    seeds = [int(s) for s in a.course_seed.split(",") if s.strip()]

    # ön kontroller
    log(f"Jetson: {JETSON}")
    jet("container", timeout=30)
    pc_head = subprocess.run(["git", "-C", str(REPO), "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
    _, j_head = jet("version", timeout=30)
    if pc_head and j_head and pc_head != j_head.strip():
        log(f"UYARI: PC {pc_head}, Jetson {j_head.strip()} commit'inde. Jetson güncel değilse: "
            f"git push {JETSON}:navida-usv-sim main:refs/remotes/origin/main ve Jetson'da git reset --hard origin/main")
    dirty = subprocess.run(["git", "-C", str(REPO), "status", "--porcelain", "jetson/"], capture_output=True, text=True).stdout.strip()
    if dirty:
        log("UYARI: jetson/ altında commit edilmemiş değişiklik var; Jetson bunları görmez")

    cfg = dict(name=a.name, started=dt.datetime.now().isoformat(timespec="seconds"), n=a.n, preset=a.preset,
               jetson_env=a.jetson_env, course=a.course, seeds=seeds, sensors=a.sensors, wind=a.wind,
               current=a.current, disturb=a.disturb, battery_v=a.battery_v, headless=a.headless, sim_args=a.sim_args, pc_commit=pc_head,
               jetson_commit=j_head.strip())
    (cdir / "run.json").write_text(json.dumps(cfg, indent=1, ensure_ascii=False))
    log(f"grup {a.name}: {a.n} koşu, {a.course}, ayar: {a.jetson_env or 'saha'}")

    results = []
    try:
        for i in range(1, a.n + 1):
            results.append(run_one(a, i, seeds[(i - 1) % len(seeds)], cdir, table))
    except KeyboardInterrupt:
        pass
    log("özet: " + ", ".join(f"{r['run']}={r['status']}" for r in results))
    if table.exists():
        report(table, cdir / "report")
        log(f"rapor: {cdir / 'report'}")


if __name__ == "__main__":
    main()
