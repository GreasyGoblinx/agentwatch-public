import json
import unittest
from changes import ChangeFeed


def snap(now, *agents, **extra):
    return dict(now=now, agents=[dict(id=i, status=s) for i, s in agents], **extra)


class ChangeTests(unittest.TestCase):
    def test_only_changes_after_first_load(self):
        feed = ChangeFeed("t")
        feed.update(snap(1, ("a", "Active"), ("b", "Done"), issues=[], weekly={"x": 1}))
        first = json.loads(feed.body())
        self.assertFalse(first["partial"])
        self.assertEqual(len(first["agents"]), 2)
        self.assertEqual(first["weekly"], {"x": 1})
        feed.update(snap(2, ("a", "Done"), ("c", "Active"), issues=[], weekly={"x": 1}))
        change = json.loads(feed.body(first["version"]))
        self.assertTrue(change["partial"])
        self.assertEqual({a["id"] for a in change["agents"]}, {"a", "c"})
        self.assertEqual(change["gone"], ["b"])
        self.assertNotIn("weekly", change)
        self.assertEqual(change["now"], 2)
        # A slower tab that missed a refresh still receives both rounds.
        feed.update(snap(3, ("a", "Done"), ("b", "Done"), ("c", "Active"), issues=["Muse"], weekly={"x": 1}))
        late = json.loads(feed.body(first["version"]))
        self.assertEqual({a["id"] for a in late["agents"]}, {"a", "b", "c"})
        self.assertEqual(late["gone"], [])
        self.assertEqual(late["issues"], ["Muse"])
        quiet = json.loads(feed.body(late["version"]))
        self.assertEqual((quiet["agents"], quiet["gone"]), ([], []))

    def test_unknown_versions_reload_everything(self):
        feed = ChangeFeed("t")
        feed.update(snap(1, ("a", "Active")))
        for since in ("", "old-1", "t-9", "t-x", "t-", "t-²", "-1"):
            self.assertFalse(json.loads(feed.body(since))["partial"], since)


if __name__ == "__main__":
    unittest.main()
