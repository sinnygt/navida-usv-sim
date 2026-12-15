"""
sim_link.py — Isaac Sim (Python 3.12) ile ROS 2 köprü düğümü (Python 3.10, Humble) arasında
yerel UDP bağlantısı. Hiçbir ROS kütüphanesine bağımlı değildir; iki tarafta da aynı dosya kullanılır.

Neden UDP: Isaac Sim 6.x Python 3.12 ile çalışır, Humble'ın rclpy'si Python 3.10 için derlenmiştir;
ikisi aynı süreçte birlikte yüklenemez. Bu yüzden durum ve komut küçük paketlerle iki süreç arasında taşınır.

Paketler (little-endian, sabit boyut):
  DURUM  sim -> köprü  (varsayılan port 47001)
    magic 'USVS' | seq u32 | t f64 | pos[3] | quat_wxyz[4] | v_world[3] | w_world[3] | f_body[3]
    pos: yerel ENU [m] (orijin = parkur coğrafi orijini), z = su hattına göre
    v_world: dünya (ENU) doğrusal hız [m/s], w_world: dünya açısal hız [rad/s]
    f_body: gövde çerçevesinde özgül kuvvet (ivmeölçerin göreceği), yerçekimi dahil [m/s^2]
  KOMUT  köprü -> sim  (varsayılan port 47002)
    magic 'USVC' | seq u32 | left f64 | right f64        (−1..1, sol/sağ itici)
  DEBUG  sim -> köprü  (durum portu, isteğe bağlı; eski köprü boyutundan dolayı yok sayar)
    magic 'USVD' | seq u32 | t f64 | dt f64 | DBG_FIELDS (f64 her biri)
"""
import socket
import struct
import time

STATE_FMT = "<4sI d 3d 4d 3d 3d 3d"
STATE_SIZE = struct.calcsize(STATE_FMT)
CMD_FMT = "<4sI d d"
CMD_SIZE = struct.calcsize(CMD_FMT)
DBG_FIELDS = ("cmd_L", "cmd_R", "motor_L", "motor_R", "T_L", "T_R", "X_thr", "N_thr",
              "X_damp", "N_damp", "Fx_b", "Fy_b", "Mz_b", "u", "v", "r")
DBG_FMT = "<4sI d d " + " ".join("d" for _ in DBG_FIELDS)
DBG_SIZE = struct.calcsize(DBG_FMT)
DBG_MAGIC = b"USVD"
STATE_MAGIC = b"USVS"
CMD_MAGIC = b"USVC"
DEFAULT_STATE_PORT = 47001
DEFAULT_CMD_PORT = 47002


def pack_state(seq, t, pos, quat_wxyz, v_world, w_world, f_body):
    return struct.pack(STATE_FMT, STATE_MAGIC, seq & 0xFFFFFFFF, float(t),
                       *map(float, pos), *map(float, quat_wxyz),
                       *map(float, v_world), *map(float, w_world), *map(float, f_body))


def unpack_state(data):
    if len(data) != STATE_SIZE:
        return None
    v = struct.unpack(STATE_FMT, data)
    if v[0] != STATE_MAGIC:
        return None
    return dict(seq=v[1], t=v[2], pos=v[3:6], quat=v[6:10], v_world=v[10:13],
                w_world=v[13:16], f_body=v[16:19])


def pack_debug(seq, t, dt, vals):
    return struct.pack(DBG_FMT, DBG_MAGIC, seq & 0xFFFFFFFF, float(t), float(dt), *map(float, vals))


def unpack_debug(data):
    if len(data) != DBG_SIZE:
        return None
    v = struct.unpack(DBG_FMT, data)
    if v[0] != DBG_MAGIC:
        return None
    return dict(seq=v[1], t=v[2], dt=v[3], vals=v[4:])


def pack_cmd(seq, left, right):
    return struct.pack(CMD_FMT, CMD_MAGIC, seq & 0xFFFFFFFF, float(left), float(right))


def unpack_cmd(data):
    if len(data) != CMD_SIZE:
        return None
    v = struct.unpack(CMD_FMT, data)
    if v[0] != CMD_MAGIC:
        return None
    return dict(seq=v[1], left=v[2], right=v[3])


class SimSide:
    """Isaac Sim tarafı: durumu gönderir, en son komutu tutar."""

    def __init__(self, host="127.0.0.1", state_port=DEFAULT_STATE_PORT, cmd_port=DEFAULT_CMD_PORT,
                 timeout=0.5):
        self.dst = (host, state_port)
        self.tx = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.rx = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.rx.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.rx.bind(("0.0.0.0", cmd_port))
        self.rx.setblocking(False)
        self.timeout = timeout
        self.seq = 0
        self.cmd = (0.0, 0.0)
        self.cmd_wall = 0.0
        self.n_cmd = 0

    def send_state(self, t, pos, quat_wxyz, v_world, w_world, f_body):
        self.seq += 1
        try:
            self.tx.sendto(pack_state(self.seq, t, pos, quat_wxyz, v_world, w_world, f_body), self.dst)
        except OSError:
            pass

    def send_debug(self, t, dt, vals):
        self.dseq = getattr(self, "dseq", 0) + 1
        try:
            self.tx.sendto(pack_debug(self.dseq, t, dt, vals), self.dst)
        except OSError:
            pass

    def poll(self):
        """Bekleyen tüm komut paketlerini okur; en sonuncusu geçerli olur."""
        while True:
            try:
                data, _ = self.rx.recvfrom(256)
            except (BlockingIOError, OSError):
                break
            c = unpack_cmd(data)
            if c is not None:
                self.cmd = (c["left"], c["right"])
                self.cmd_wall = time.monotonic()
                self.n_cmd += 1

    def command(self):
        """(sol, sağ, taze_mi). Zaman aşımında komut sıfırlanır (gerçek teknedeki failsafe gibi)."""
        self.poll()
        fresh = (time.monotonic() - self.cmd_wall) < self.timeout
        return (self.cmd[0], self.cmd[1], fresh) if fresh else (0.0, 0.0, False)

    def close(self):
        self.tx.close()
        self.rx.close()


class BridgeSide:
    """Köprü tarafı: durum paketlerini alır, komut gönderir."""

    def __init__(self, sim_host="127.0.0.1", state_port=DEFAULT_STATE_PORT, cmd_port=DEFAULT_CMD_PORT):
        self.rx = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.rx.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.rx.bind(("0.0.0.0", state_port))
        self.rx.setblocking(False)
        self.tx = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.dst = (sim_host, cmd_port)
        self.seq = 0
        self.debug = []          # recv_states sırasında gelen DEBUG paketleri (pop_debug ile alınır)

    def recv_states(self, max_n=1000):
        out = []
        for _ in range(max_n):
            try:
                data, _ = self.rx.recvfrom(512)
            except (BlockingIOError, OSError):
                break
            s = unpack_state(data)
            if s is not None:
                out.append(s)
            elif len(data) == DBG_SIZE:
                d = unpack_debug(data)
                if d is not None and len(self.debug) < 5000:
                    self.debug.append(d)
        return out

    def pop_debug(self):
        d, self.debug = self.debug, []
        return d

    def send_cmd(self, left, right):
        self.seq += 1
        try:
            self.tx.sendto(pack_cmd(self.seq, left, right), self.dst)
        except OSError:
            pass

    def close(self):
        self.rx.close()
        self.tx.close()
