import unittest
import numpy as np
from numpy.testing import assert_allclose, assert_array_equal

from mmc import Case, Circuit, D, Z, switches, capacitor_rhs, simulate


class DeviceTests(unittest.TestCase):
    def test_balancing_both_directions(self):
        v = np.array([[10., 13., 11., 12.]] * 2)
        s = switches(v, np.array([20., -20.]), np.array([24., 24.]))
        assert_array_equal(s, [[1, 0, 1, 0], [0, 1, 0, 1]])

    def test_clamp_and_all_fifty_counts(self):
        v = np.full((52, 49), 2.)
        s = switches(v, np.ones(52), np.arange(-1, 51) * 2.)
        assert_array_equal(s.sum(axis=1), np.clip(np.arange(-1, 51), 0, 49))

    def test_bypass_charge_discharge(self):
        dv = capacitor_rhs(np.array([[0, 1], [1, 0]]), np.array([5., -2.]), .01)
        assert_array_equal(dv, [[0, 500], [-200, 0]])

    def test_rhs_obeys_full_arm_loops(self):
        p = Case()
        plant = Circuit(p)
        rng = np.random.default_rng(121)
        x = np.array([201., 46., 73., 1., 150., 169.])
        v = rng.uniform(2000, 2050, size=(6, p.n))
        s = rng.random(v.shape) > .5
        dx, dv = plant.rhs(.007, x, v, s)
        self.assertAlmostEqual(dx[:3].sum(), dx[3:].sum(), places=7)
        idc, didc = x[:3].sum(), dx[:3].sum()
        terminal = p.vdc - p.rd * idc - p.ld * didc
        ac = plant.grid(.007) + p.rs * (D @ x) + p.ls * (D @ dx)
        drops = (s * v).sum(axis=1) + p.ra * x + p.la * dx
        assert_allclose(drops[:3] + drops[3:], terminal, atol=1e-8)
        neutral = terminal / 2 - drops[:3] - ac
        assert_allclose(neutral, neutral.mean(), atol=1e-8)
        assert_allclose(dv * p.c, s * x[:, None])

    def test_midpoint_matches_rhs(self):
        p = Case()
        plant = Circuit(p)
        x = np.zeros(6)
        v = np.full((6, p.n), p.vdc / p.n)
        s = np.arange(p.n)[None, :] < np.array([9, 34, 34, 40, 15, 15])[:, None]
        a, b = plant.step(0., x, v, s, p.period)
        dx, dv = plant.rhs(p.period / 2, (x+a)/2, (v+b)/2, s)
        assert_allclose(a, x + p.period * dx, atol=1e-10)
        assert_allclose(b, v + p.period * dv, atol=1e-10)


class CaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p = Case()
        cls.t, cls.x, cls.v, cls.s, cls.checks = simulate(cls.p)
        cls.ac = cls.x @ D.T

    def test_conservation(self):
        self.assertLess(self.checks["max_energy_error_J"], 1e-5)
        self.assertLess(self.checks["max_kvl_V"], 1e-6)
        self.assertLess(self.checks["max_kcl_A"], 1e-7)

    def test_individual_states(self):
        self.assertEqual(self.v.shape, (7201, 6, 49))
        self.assertEqual(self.s.dtype, bool)
        self.assertTrue(self.s.any(axis=0).all())
        self.assertFalse(self.s.all(axis=0).any())
        self.assertLess(np.ptp(self.v, axis=2).max(), 4.)
        self.assertGreater(self.v.min(), 1900.)
        self.assertLess(self.v.max(), 2200.)

    def test_reference_tracking_in_both_directions(self):
        plant = Circuit(self.p)
        grid = np.array([plant.grid(t) for t in self.t])
        power = (grid * self.ac).sum(axis=1)
        dc = (self.x @ Z.T).sum(axis=1)
        for k, ref in [(2400, -16e6), (7200, 32e6)]:
            self.assertAlmostEqual(power[k-400:k].mean()/ref, 1., delta=.015)
            self.assertAlmostEqual(dc[k-400:k].mean()*self.p.vdc/ref, 1., delta=.03)

    def test_steady_state(self):
        sums = self.v[-801:-1].sum(axis=2)
        assert_allclose(sums.mean(axis=0), self.p.vdc, rtol=.005)
        self.assertLess(np.ptp(sums, axis=0).max(), 4500.)
        rms = np.sqrt(np.mean(self.ac[-801:-1]**2, axis=0))
        self.assertLess(np.ptp(rms) / rms.mean(), .005)

    def test_half_step_sensitivity(self):
        _, x, v, _, checks = simulate(self.p, substeps=2)
        assert_allclose(v[-801:-1].sum(axis=2).mean(axis=0),
                        self.v[-801:-1].sum(axis=2).mean(axis=0), atol=300.)
        assert_allclose(np.ptp(v[-801:-1].sum(axis=2), axis=0),
                        np.ptp(self.v[-801:-1].sum(axis=2), axis=0), atol=150.)
        assert_allclose((x[-801:-1] @ Z.T).sum(axis=1).mean(),
                        (self.x[-801:-1] @ Z.T).sum(axis=1).mean(), atol=4.)
        self.assertLess(checks["max_energy_error_J"], 1e-5)
