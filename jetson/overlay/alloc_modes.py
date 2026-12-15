"""
alloc_modes.py - differential thrust allocation modes (pure Python, no ROS, no numpy).

Used by alloc_overlay_node.py on the Jetson (sim only) and by the offline analysis on the PC,
so both run exactly the same arithmetic.

Interface (same as usv_gnc/thrust_allocator_node):
    input  tau_x [virtual N], tau_n [virtual N m]  from /gnc/surge_force, /gnc/yaw_moment
    output c_L, c_R in [-1, 1]  (BEFORE the wiring inversion invert_left / invert_right)

Physical thruster model (identified from field data, sysid/identify.py):
    T(c) = t_fwd * c   (c >= 0),   T(c) = t_rev * c   (c < 0)
    X = T_L + T_R,  N = y_T * (T_R - T_L)      (left thruster at +y_T, right at -y_T)

Virtual -> physical mapping used by the physical modes (keeps the small-signal loop gain of the
baseline in the forward region, so the PID gains need not change):
    X_d = k * tau_x,  N_d = k * tau_n,   k = t_fwd / f_max   (0.081 for 8.1 N / 100)
    (exact for N as long as thruster_arm == thruster_separation, which is 0.4 in gnc_params.yaml)

Modes
    baseline        A: the current algorithm, bit for bit (virtual forces, common scaling on f_max,
                       linear normalisation). Does not know the forward/reverse asymmetry.
    asym_scale      B: physical forces, common scaling against the asymmetric limits
                       [-t_rev, t_fwd]. Keeps the X:N ratio, so a braking request stays braking.
    surge_priority  C: X_d is met first (clipped to [-2 t_rev, 2 t_fwd]), the remaining range is
                       used for yaw. Exact surge, best-effort yaw.
    brake_priority  E: surge_priority while braking (X_d < 0), asym_scale otherwise. Added after the
                       isolated-test preview: C and D starve yaw when full forward thrust is also
                       demanded (test 11), E keeps the ratio there and still never turns a braking
                       request into forward thrust.
    weighted        D: min w_x (X-X_d)^2 + (w_n/y_T^2) (N-N_d)^2  over the thrust box, closed form
                       (interior optimum, else the best of the four box edges).
"""
import math

MODES = ("baseline", "asym_scale", "surge_priority", "weighted", "brake_priority")
MODE_ID = {m: i for i, m in enumerate(MODES)}

# order of /gnc/alloc_debug (std_msgs/Float64MultiArray)
DEBUG_FIELDS = ("mode", "tau_x", "tau_n", "X_d", "N_d", "c_L", "c_R", "T_L", "T_R",
                "X", "N", "res_X", "res_N", "sat", "scale")


def _clip(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


class Allocator:
    def __init__(self, mode="baseline", B=0.4, f_max=100.0, t_fwd=8.1, t_rev=3.2,
                 arm=None, w_surge=30.0, w_yaw=1.0):
        if mode not in MODES:
            raise ValueError(f"allocation_mode '{mode}' unknown; one of {MODES}")
        self.mode, self.B, self.f_max = mode, float(B), float(f_max)
        self.t_fwd, self.t_rev = float(t_fwd), float(t_rev)
        self.y = float(arm if arm is not None else B)
        self.k = self.t_fwd / self.f_max
        self.w_x = float(w_surge)
        self.w_n = float(w_yaw) / (self.y * self.y)

    # ---- thruster model -------------------------------------------------------------------
    def thrust(self, c):
        return self.t_fwd * c if c >= 0.0 else self.t_rev * c

    def cmd(self, T):
        c = T / self.t_fwd if T >= 0.0 else T / self.t_rev
        return _clip(c, -1.0, 1.0)

    def wrench(self, TL, TR):
        return TL + TR, self.y * (TR - TL)

    # ---- modes ------------------------------------------------------------------------------
    def _baseline(self, tx, tn):
        fl = 0.5 * tx - tn / (2.0 * self.B)
        fr = 0.5 * tx + tn / (2.0 * self.B)
        peak = max(abs(fl), abs(fr))
        s = 1.0
        if peak > self.f_max:
            s = self.f_max / peak
            fl *= s
            fr *= s
        return _clip(fl / self.f_max, -1.0, 1.0), _clip(fr / self.f_max, -1.0, 1.0), s

    def _asym_scale(self, X, N):
        TL = 0.5 * (X - N / self.y)
        TR = 0.5 * (X + N / self.y)
        s = 1.0
        for T in (TL, TR):
            if T > self.t_fwd:
                s = min(s, self.t_fwd / T)
            elif T < -self.t_rev:
                s = min(s, self.t_rev / -T)
        return TL * s, TR * s, s

    def _surge_priority(self, X, N):
        Xc = _clip(X, -2.0 * self.t_rev, 2.0 * self.t_fwd)
        m = 0.5 * Xc
        dmax = max(0.0, min(self.t_fwd - m, m + self.t_rev))
        d_des = N / (2.0 * self.y)
        d = _clip(d_des, -dmax, dmax)
        s = 1.0 if abs(d_des) < 1e-12 else d / d_des
        return m - d, m + d, s

    def _cost(self, TL, TR, X, N):
        x, n = self.wrench(TL, TR)
        return self.w_x * (x - X) ** 2 + self.w_n * (n - N) ** 2

    def _weighted(self, X, N):
        lo, hi = -self.t_rev, self.t_fwd
        TL = 0.5 * (X - N / self.y)
        TR = 0.5 * (X + N / self.y)
        if lo <= TL <= hi and lo <= TR <= hi:
            return TL, TR, 1.0
        a, b = self.w_x, self.w_n * self.y * self.y
        # J = a (TL+TR-X)^2 + b (TR-TL-N/y)^2 ; on an edge one variable is fixed
        q = N / self.y
        best = None
        for fixed in (lo, hi):
            # TL fixed -> minimise over TR:  dJ/dTR = 2a(TL+TR-X) + 2b(TR-TL-q) = 0
            tr = _clip((a * (X - fixed) + b * (fixed + q)) / (a + b), lo, hi)
            # TR fixed -> minimise over TL:  2a(TL+TR-X) - 2b(TR-TL-q) = 0
            tl = _clip((a * (X - fixed) + b * (fixed - q)) / (a + b), lo, hi)
            for cand in ((fixed, tr), (tl, fixed)):
                J = self._cost(cand[0], cand[1], X, N)
                if best is None or J < best[0]:
                    best = (J, cand)
        TLb, TRb = best[1]
        return TLb, TRb, float("nan")

    # ---- entry point ------------------------------------------------------------------------
    def allocate(self, tau_x, tau_n):
        Xd, Nd = self.k * tau_x, self.k * tau_n
        if self.mode == "baseline":
            cL, cR, s = self._baseline(tau_x, tau_n)
            TL, TR = self.thrust(cL), self.thrust(cR)
        else:
            f = {"asym_scale": self._asym_scale, "surge_priority": self._surge_priority,
                 "weighted": self._weighted,
                 "brake_priority": (self._surge_priority if Xd < 0.0 else self._asym_scale)}[self.mode]
            TL, TR, s = f(Xd, Nd)
            cL, cR = self.cmd(TL), self.cmd(TR)
            TL, TR = self.thrust(cL), self.thrust(cR)      # what the model will really produce
        X, N = self.wrench(TL, TR)
        sat = 1.0 if max(abs(cL), abs(cR)) >= 0.999 else 0.0
        return dict(mode=float(MODE_ID[self.mode]), tau_x=tau_x, tau_n=tau_n, X_d=Xd, N_d=Nd,
                    c_L=cL, c_R=cR, T_L=TL, T_R=TR, X=X, N=N, res_X=Xd - X, res_N=Nd - N,
                    sat=sat, scale=s)

    def limits(self):
        """Corners of the feasible (X, N) region for the asymmetric box (for plots)."""
        lo, hi = -self.t_rev, self.t_fwd
        return [self.wrench(a, b) for a, b in ((lo, lo), (hi, lo), (hi, hi), (lo, hi))]
