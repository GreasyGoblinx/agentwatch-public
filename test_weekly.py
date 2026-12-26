import tempfile
import unittest
from pathlib import Path

from weekly import Weekly, forecast, WEEK


def account(t,used,reset=50000):
    return {"at":t,"windows":{"10080":{"used":used,"reset":reset}}}


class WeeklyTests(unittest.TestCase):
    def test_pace(self):
        for name in ("Codex","Gemini","Claude"):
            result=forecast(name,[(2000,70,50000),(2900,72,50000)],account(3800,75),3800)
            self.assertEqual(result,dict(rate=10,span=1800,state="burn",exhaust=12800))

    def test_no_false_predictions(self):
        for rows,source,now,state in [
            ([(3201,70,50000)],account(3800,75),3800,"learning"),
            ([(2000,70,50000)],account(3800,75),3800,"learning"),
            ([(3000,70,45000)],account(3800,75),3800,"learning"),
            ([(3000,70,50000)],account(3800,70),3800,"flat"),
            ([(3000,70,3900)],account(3800,75,3900),3800,"reset"),
            ([(3000,70,50000)],account(3800,75),4900,"stale"),
            ([],account(3800,100),3800,"empty"),
            ([],account(3800,80,None),3800,"unknown"),
        ]:
            result=forecast("Claude",rows,source,now)
            self.assertEqual(result["state"],state)
            self.assertNotIn("exhaust",result)

    def test_restart_and_retention(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"weekly.sqlite3"
            store=Weekly(path)
            store.snapshot(3000,{},{"Gemini":account(3000,10)})
            store.snapshot(3010,{},{"Gemini":account(3010,11)})
            history=Weekly(path).snapshot(4000,{},{"Gemini":account(4000,12)})
            self.assertEqual(history["Gemini"]["samples"],[(3010,11,50000),(4000,12,50000)])
            self.assertEqual(Weekly(path).snapshot(4001+WEEK,{}, {})["Gemini"]["samples"],[])

