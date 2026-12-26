"""Synthetic goal reader fixtures, independent of local Codex history."""
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from watch import read_goals, Log, public_text, remember_goal
from milestones import milestone_list, split_objective, plan_steps
import json


class GoalTests(unittest.TestCase):
    def test_missing_incompatible_and_filtered(self):
        with TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            self.assertEqual(read_goals(root), {})
            con = sqlite3.connect(root / "goals_1.sqlite")
            try:
                self.assertEqual(read_goals(root), {})
                con.execute("CREATE TABLE thread_goals(thread_id,objective,status,created_at_ms,updated_at_ms)")
                con.executemany("INSERT INTO thread_goals VALUES (?,?,?,?,?)", [
                    ("a", "Test sound", "active", 1234, 2345),
                    ("b", "password: synthetic", "blocked", 1234, 2345),
                    ("c", "gAAAAAplaceholder", "paused", 1234, 2345),
                    ("d", "Unknown", "invalid", 1234, 2345),
                ])
                con.commit()
                data = read_goals(root)
                self.assertEqual(data["a"], dict(title="Test sound", status="active", started=1, updated=2, requirements=["Test sound"]))
                self.assertEqual(data["b"]["title"], "Objective unavailable")
                self.assertEqual(data["c"]["title"], "Objective unavailable")
                self.assertNotIn("d", data)
            finally:
                con.close()


class MilestoneTests(unittest.TestCase):
    def test_missing_goal_is_not_a_completion(self):
        history={}
        remember_goal(history, "thread", self.goal, 50)
        saved=remember_goal(history, "thread", None, 60)
        self.assertEqual(saved["status"],"last_seen")
        self.assertEqual(saved["lastSeen"],50)
        self.assertEqual(self.goal["status"],"active")
        self.assertIsNone(remember_goal(history, "thread", None, 86500))

    goal = dict(status="active", started=10, updated=25, requirements=["Design menus", "Publish release"])
    lead = dict(status="Active")

    def test_scope_and_completion(self):
        worker = dict(started=12, status="Done", result="Designed menus", role="Interface", provider="Codex")
        _, steps = milestone_list(self.goal, self.lead, [worker], [(9,"Done: Publish release")], None)
        self.assertEqual([s["state"] for s in steps], ["doing","left"])
        _, steps = milestone_list(self.goal, self.lead, [], [(16,"Done: Design menus")], None)
        self.assertEqual(steps[0]["state"],"done")
        _, steps = milestone_list(self.goal, self.lead, [], [(20,"Pending: Design menus"), (16,"Done: Design menus")], None)
        self.assertEqual(steps[0]["state"],"left")

    def test_plan_scope_and_redaction(self):
        log=Log()
        entries=[dict(status=status,step=step) for status,step in
                 zip(["completed","in_progress","pending"],["Design","Build","Publish"])]
        log.parse(dict(timestamp="1970-01-01T00:00:15+00:00",payload=dict(type="function_call",
                  name="update_plan",arguments=json.dumps(dict(plan=entries,explanation="not a step")))), "")
        source, steps=milestone_list(self.goal,self.lead,[],[],log.plan)
        self.assertEqual(source,"Published plan")
        self.assertEqual([s["state"] for s in steps], ["done","doing","left"])
        self.assertNotIn("not a step",str(steps))
        self.assertEqual(milestone_list(self.goal,self.lead,[],[],(5,steps))[0],"From goal text")
        self.assertEqual(plan_steps([dict(status="pending",step="password: synthetic")],public_text),[])
        self.assertEqual(split_objective("gAAAAAexample",public_text),[])

    def test_requirements(self):
        self.assertEqual(split_objective("Build a site including search, filters and export. Test silently.",public_text),
                         ["Search","Filters","Export","Test silently"])
        self.assertEqual(split_objective("1. Design menus\n2. Publish release",public_text),
                         ["Design menus","Publish release"])


if __name__ == "__main__":
    unittest.main()
