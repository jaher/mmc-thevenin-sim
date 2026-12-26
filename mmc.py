"""Switched three-wire half-bridge MMC. SI units. Upper abc, then lower abc."""
from dataclasses import dataclass
import numpy as np

ARMS = ("AU", "BU", "CU", "AL", "BL", "CL")
I = np.eye(3)
J = np.ones((3, 3))
P = I - J / 3
D = np.hstack((I, -I))           # arm currents -> AC currents
Z = np.hstack((I, I)) / 2        # arm currents -> circulating currents
DC = np.ones(6) / 2              # sum of circulating currents
PHASE = np.arange(3) * 2 * np.pi / 3


@dataclass(frozen=True)
class Case:
    n: int = 49
    vdc: float = 100e3
    vll: float = 50e3
    freq: float = 50
    c: float = .008
    la: float = .018
    ra: float = .16
    ls: float = .008
    rs: float = .20
    ld: float = .012
    rd: float = .35
    period: float = 50e-6
    duration: float = .36
    start_power: float = -16e6
    final_power: float = 32e6
    q: float = 0.
    bandwidth: float = 1200.
    z_gain: float = 35.
    sum_gain: float = .006
    diff_gain: float = .016

    @property
    def peak(self):
        return self.vll * np.sqrt(2 / 3)

    def power(self, t):
        return np.interp(t, [0, .06, .12, .20],
                         [0, self.start_power, self.start_power, self.final_power])


def switches(voltage, current, command):
    """Select actual SMs using voltage ranks in each row. A tie uses SM order."""
    count = np.clip(np.rint(command / voltage.mean(axis=1)), 0, voltage.shape[1]).astype(int)
    order = np.argsort(np.where(current[:, None] >= 0, voltage, -voltage),
                       axis=1, kind="stable")
    mask = np.empty_like(voltage, dtype=bool)
    np.put_along_axis(mask, order, np.arange(voltage.shape[1]) < count[:, None], axis=1)
    return mask


def capacitor_rhs(s, current, c):
    return s * (current[:, None] / c)


class Circuit:
    def __init__(self, p):
        self.p = p
        self.r = p.ra * np.eye(6) + p.rs * D.T @ D + p.rd * np.outer(DC, DC)
        self.l = p.la * np.eye(6) + p.ls * D.T @ D + p.ld * np.outer(DC, DC)
        # Inverse inductance on the subspace sum(i_ac)=0.
        bz = np.linalg.inv(p.la * I + p.ld * J / 2)
        self.k = 2 * Z.T @ bz @ Z + D.T @ (P / (p.ls + p.la / 2)) @ D / 4
        # Z Z^T = I/2, so a common drive f in both arms must yield bz @ f.

    def grid(self, t):
        return self.p.peak * np.cos(2 * np.pi * self.p.freq * t - PHASE)

    def drive(self, t):
        return self.p.vdc * DC - D.T @ self.grid(t)

    def rhs(self, t, x, v, s):
        force = self.drive(t) - self.r @ x - (s * v).sum(axis=1)
        return self.k @ force, capacitor_rhs(s, x, self.p.c)

    def step(self, t, x, v, s, h):
        """Implicit midpoint. Eliminate all capacitor unknowns for the 6x6 solve."""
        a = h / 2
        forcing = self.drive(t + a) - (v * s).sum(axis=1)
        r_mid = self.r + np.diag(a * s.sum(axis=1) / self.p.c)
        mid = np.linalg.solve(np.eye(6) + a * self.k @ r_mid, x + a * self.k @ forcing)
        return 2 * mid - x, v + h * capacitor_rhs(s, mid, self.p.c)

    def energy(self, x, v):
        return (x @ self.l @ x + self.p.c * np.sum(v * v)) / 2


class Control:
    def __init__(self, p):
        self.p = p
        self.integral = np.zeros(2)
        self.history = np.zeros((round(1 / (p.freq * p.period)), 6))
        self.slot = 0

    def command(self, t, x, v):
        p = self.p
        theta = 2 * np.pi * p.freq * t - PHASE
        park = np.array([np.cos(theta), -np.sin(theta)])
        dq = 2 / 3 * park @ (D @ x)
        power = p.power(t)
        error = np.array([power, -p.q]) / (1.5 * p.peak) - dq
        le, re = p.ls + p.la / 2, p.rs + p.ra / 2
        # PI with synchronous cross-coupling cancellation.
        u = (np.array([p.peak, 0]) + le * p.bandwidth * error + self.integral
             + 2 * np.pi * p.freq * le * np.array([-dq[1], dq[0]]))
        self.integral += p.period * p.bandwidth * re * error
        ac = park.T @ u

        self.history[self.slot] = v.sum(axis=1) - p.vdc
        self.slot = (self.slot + 1) % len(self.history)
        upper, lower = self.history.mean(axis=0).reshape(2, 3)
        z_ref = (power / (3 * p.vdc) - p.sum_gain * (upper + lower) / 2
                 + p.diff_gain * (upper - lower) * park[0])
        z = Z @ x
        common = (p.vdc - p.rd * z.sum()) / 2 - p.ra * z + p.z_gain * (z - z_ref)
        return np.concatenate([common - ac, common + ac])


def simulate(p=Case(), substeps=1):
    """Return endpoint states and interval masks plus independent balance checks."""
    steps = round(p.duration / p.period)
    times = np.arange(steps + 1) * p.period
    x = np.zeros((steps + 1, 6))
    v = np.full((steps + 1, 6, p.n), p.vdc / p.n)
    s = np.zeros((steps, 6, p.n), dtype=bool)
    plant, control = Circuit(p), Control(p)
    h = p.period / substeps
    initial = plant.energy(x[0], v[0])
    work = turnover = worst_kvl = worst_energy = 0.
    for k, t in enumerate(times[:-1]):
        a, b = x[k], v[k]
        s[k] = switches(b, a, control.command(t, a, b))
        for j in range(substeps):
            tj = t + j * h
            an, bn = plant.step(tj, a, b, s[k], h)
            mid, rate = (an + a) / 2, (an - a) / h
            i, z = D @ mid, Z @ mid
            di, dz = D @ rate, Z @ rate
            e = plant.grid(tj + h / 2)
            dc = p.vdc - p.rd * z.sum() - p.ld * dz.sum()
            vu, vl = (s[k] * ((b + bn) / 2)).sum(axis=1).reshape(2, 3)
            rac = P @ ((vl - vu) / 2 - e) - (p.rs + p.ra / 2) * i - (p.ls + p.la / 2) * di
            rz = (dc - vu - vl) / 2 - p.ra * z - p.la * dz
            worst_kvl = max(worst_kvl, abs(rac).max(), abs(rz).max())
            losses = p.rd * z.sum()**2 + p.rs * (i @ i) + p.ra * (mid @ mid)
            work += h * (p.vdc * z.sum() - e @ i - losses)
            turnover += h * abs(e @ i)
            worst_energy = max(worst_energy, abs(plant.energy(an, bn) - initial - work))
            a, b = an, bn
        x[k+1], v[k+1] = a, b
    checks = dict(max_kvl_V=worst_kvl, max_energy_error_J=worst_energy,
                  ac_throughput_J=turnover, max_kcl_A=abs((x @ D.T).sum(axis=1)).max())
    return times, x, v, s, checks
