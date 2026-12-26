import unittest
from activity import Allowance

class Limits(unittest.TestCase):
    def setUp(self):
        self.q=Allowance()
    def add(self,t,v,reset=30000):
        self.q.observe(t,dict(limit_id='codex',primary=dict(window_minutes=10080,used_percent=v,resets_at=reset)))
    def test_forecast(self):
        for t,v in [(1000,45),(1900,49),(2000,48),(3200,51),(4600,55)]:
            self.add(t,v,30000+t%7)
        data=self.q.snapshot(4600)['windows']
        self.assertNotIn('300',data)
        self.assertEqual(data['10080']['exhaust'],20800)
        self.assertNotIn('rate',self.q.snapshot(5400)['windows']['10080'])
    def test_reset(self):
        self.add(1000,20)
        self.add(4500,60,20000)
        self.assertNotIn('rate',self.q.snapshot(4500)['windows']['10080'])
        self.assertFalse(self.q.snapshot(20000)['windows'])
    def test_two_windows(self):
        self.q.observe(5000,dict(primary=dict(window_minutes=300,used_percent=23,resets_at=6000),
          secondary=dict(window_minutes=10080,used_percent=32,resets_at=25000)))
        self.q.observe(5100,dict(limit_id='other',primary=dict(window_minutes=300,used_percent=80,resets_at=6000)))
        self.assertEqual(self.q.snapshot(5200)['windows']['300']['used'],23)
        self.assertEqual(self.q.snapshot(6000)['windows']['10080']['used'],32)
