import json
import unittest
from dataclasses import asdict
import numpy as np
from numpy.testing import assert_allclose
from mmc import ARMS, Case, D, simulate
from results import OUT


class ExportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = np.genfromtxt(OUT/'run.csv', names=True, delimiter=',')
        cls.stats = json.loads((OUT/'metrics.json').read_text())

    def test_csv_matches_simulation(self):
        t, x, v, s, _ = simulate()
        a = self.data
        assert_allclose(a['ms'], t[:-1]*1e3)
        self.assertEqual(len(a), 7200)
        # Allow small platform-dependent differences in floating-point tie breaking.
        for j, arm in enumerate(ARMS):
            assert_allclose(a['sum_kV_'+arm], v[:-1, j].sum(axis=1)/1e3, atol=.05)
            assert_allclose(a['arm_A_'+arm], x[:-1, j], atol=8.)
            assert_allclose(a['count_'+arm], s[:, j].sum(axis=1), atol=1)
        for j, phase in enumerate('ABC'):
            assert_allclose(a['ac_A_'+phase], (x[:-1] @ D.T)[:, j], atol=8.)

    def test_published_metrics(self):
        self.assertEqual(self.stats['case'], asdict(Case()))
        data = self.data[-800:]
        for arm in ARMS:
            volts = data['sum_kV_'+arm]
            row = self.stats['arms'][arm]
            self.assertAlmostEqual(row['mean_kV'], volts.mean(), places=6)
            self.assertAlmostEqual(row['ripple_pct'], np.ptp(volts)*100/volts.mean(), places=6)
        self.assertAlmostEqual(self.stats['P_MW'], data['P_MW'].mean(), places=6)
        self.assertAlmostEqual(self.stats['dc_A'], data['dc_A'].mean(), places=6)
        for file in ['sums.png', 'signals.png']:
            png = (OUT/file).read_bytes()
            self.assertEqual(png[:8], b'\x89PNG\r\n\x1a\n')
            self.assertGreater(len(png), 100000)
