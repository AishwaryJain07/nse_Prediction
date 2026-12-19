import unittest
from app import research
class Tests(unittest.TestCase):
    def test_timing(self):
        rows = [(str(1000+i),100,101+i%4) for i in range(400)]
        a = research(rows,5)['series']
        rows[350] = (str(1350),100,150)
        b = research(rows,5)['series']
        self.assertEqual(a[78][4:], b[78][4:])
        self.assertEqual(a[:78], b[:78])
        self.assertLess(research(rows,10)['series'][-1][1], b[-1][1])

    def test_flat(self):
        a = research([(str(1000+i),100,100) for i in range(400)],5)
        self.assertEqual((a['forecast'],a['trades'],a['mae']),(100,0,0))

class StrategyTests(unittest.TestCase):
    def setUp(self):
        import numpy as np
        self.rows = [(str(1000+i),100+i/10,100+i/10+2*np.sin(i)) for i in range(500)]

    def test_paired(self):
        import math
        s = research(self.rows,5)['study']
        self.assertGreater(len(s['orders']),5)
        end = 0
        for o in s['orders']:
            t = int(o['signal'])
            self.assertGreaterEqual(t,end)
            self.assertEqual(int(o['entry']),t+1)
            end = int(o['exit'])
            self.assertEqual(end,t+5)
            self.assertAlmostEqual(o['net'],o['sell']/o['buy']*.9995/1.0005-1)
            self.assertEqual(o['kept'],o['forecast']>s['hurdle'])
        for key in ['rule','ml']:
            factor = math.prod(1+o['net'] for o in s['orders'] if key=='rule' or o['kept'])
            self.assertAlmostEqual(s[key]['total'],factor-1)

    def test_no_future_labels(self):
        s = research(self.rows,5)['study']
        idx = 4
        order = s['orders'][idx]
        t = int(order['signal'])-1000
        for i in range(t+1,t+6):
            self.rows[i] = (str(i+1000),200,240)
        updated = research(self.rows,5)['study']['orders']
        self.assertEqual(updated[:idx],s['orders'][:idx])
        self.assertEqual(updated[idx]['forecast'],order['forecast'])
        self.assertNotEqual(updated[idx]['net'],order['net'])

    def test_no_trades(self):
        s = research([(str(1000+i),100,100) for i in range(320)],5)['study']
        self.assertEqual(s['orders'],[])
        self.assertIsNone(s['random'])
        self.assertEqual(s['ml']['total'],0)
        self.assertEqual(s['band']['trades'],0)
        self.assertEqual(s['band']['exposure'],0)
        for key in ['rule','ml','band']:
            self.assertEqual(s[key]['log'],[])

    def test_trade_history_matches_chart_and_costs(self):
        s = research(self.rows,6)['study']
        for i,key in enumerate(['rule','ml','hold','band'],1):
            chart = {row[0]:100*row[i] for row in s['series']}
            log = s[key]['log']
            self.assertEqual(len(log),s[key]['trades'])
            balance = 100
            for t in log:
                self.assertAlmostEqual(t['before'],balance)
                self.assertAlmostEqual(t['fees'],(t['buy']+t['sell'])*t['quantity']*.0006)
                self.assertAlmostEqual(t['pnl'],(t['sell']-t['buy'])*t['quantity']-t['fees'])
                balance += t['pnl']
                self.assertAlmostEqual(balance,chart[t['exit']])
                self.assertTrue(t['whyBuy'] and t['whySell'])
            self.assertAlmostEqual(balance,100*(1+s[key]['total']))
        self.assertEqual([t['signal'] for t in s['ml']['log']],
                         [t['signal'] for t in s['orders'] if t['kept']])

class BandTests(unittest.TestCase):
    def test_next_open_and_fees(self):
        import numpy as np
        from strategy import FIRST, band_rebound
        c = np.full(FIRST+7,100.)
        o = c.copy()
        c[FIRST:FIRST+3] = [70,75,105]
        o[FIRST+1] = 80
        o[FIRST+3] = 110
        curve, stats = band_rebound(o,c,0.001)
        expected = 110*.999/(80*1.001)
        self.assertAlmostEqual(curve[1],75/(80*1.001))
        self.assertAlmostEqual(curve[2],105/(80*1.001))
        np.testing.assert_allclose(curve[3:], expected)
        self.assertAlmostEqual(stats['total'],expected-1)
        self.assertEqual(stats['exposure'],2/6)
        self.assertEqual(stats['trades'],1)
        trade=stats['log'][0]
        self.assertEqual((trade['signal'],trade['entry'],trade['exit']),(FIRST,FIRST+1,FIRST+3))
        self.assertEqual((trade['buy'],trade['sell'],trade['fill']),(80,110,'Open'))
        self.assertIn('₹70.00',trade['whyBuy'])
        self.assertIn('₹105.00',trade['whySell'])

    def test_exit_at_end_of_sample(self):
        import numpy as np
        from strategy import FIRST, band_rebound
        c = np.full(FIRST+8,100.)
        o = c.copy()
        c[-2:] = [60,70]
        curve, stats = band_rebound(o,c,0.001)
        np.testing.assert_allclose(curve[:-1],1)
        self.assertAlmostEqual(curve[-1],70*.999/(100*1.001))
        self.assertEqual(stats['trades'],1)
        self.assertEqual(stats['exposure'],1/7)
        self.assertEqual(stats['log'][0]['fill'],'Close')
        self.assertIn('backtest ended',stats['log'][0]['whySell'])
