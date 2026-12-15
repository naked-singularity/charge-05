import unittest
from battery_surrogate import BatteryModelConfig, BatterySurrogate, preview


class BatterySurrogateTest(unittest.TestCase):
    def test_independent_voltage_law_and_cap(self):
        m=BatterySurrogate()
        self.assertEqual(m.demand_ma(10000),0)
        self.assertEqual(m.demand_ma(12000),0)
        self.assertEqual(m.demand_ma(12550),1000)
        self.assertEqual(m.demand_ma(14200),3000)

    def test_coulomb_count_not_wall_clock(self):
        m=BatterySurrogate()
        m.advance(0,0,qualified=True)
        for t in range(100,1100,100):
            m.advance(t,3000,qualified=True)
        self.assertAlmostEqual(m.charge_mas,3000)
        self.assertAlmostEqual(m.soc,3000/108000)
        before=m.soc
        m.advance(1100,0,qualified=True)
        self.assertEqual(m.soc,before)

    def test_reject_unqualified_stale_invalid(self):
        m=BatterySurrogate()
        m.advance(0,0,qualified=True)
        for t,i,q in [(100,1000,False),(251,1000,True),(100,-1,True),
                      (100,3001,True),(100,float('nan'),True),(0,1000,True)]:
            with self.assertRaises(ValueError):
                m.advance(t,i,qualified=q)
        self.assertEqual(m.soc,0)
        self.assertEqual(m.last_ms,0)

    def test_taper_without_charger_phase(self):
        rows=list(preview())
        self.assertEqual(rows[0][4],3000)
        self.assertLess(rows[-1][4],500)
        self.assertTrue(all(a[4]>=b[4] for a,b in zip(rows,rows[1:])))
        self.assertTrue(all(a[3]<=b[3] for a,b in zip(rows,rows[1:])))
        self.assertTrue(all(0<=r[3]<=100 for r in rows))

    def test_float_no_reverse(self):
        m=BatterySurrogate()
        m.charge_mas=m.config.capacity_mah*3600
        self.assertEqual(m.demand_ma(13600),0)
        self.assertEqual(m.demand_ma(14200),0)

    def test_config_and_voltage_bounds(self):
        for kw in (dict(max_ma=3001),dict(capacity_mah=0),
                   dict(resistance_mohm=0),dict(full_mv=15000)):
            with self.assertRaises(ValueError):
                BatteryModelConfig(**kw)
        with self.assertRaises(ValueError):
            BatterySurrogate().demand_ma(15000)
