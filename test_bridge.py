import os
import subprocess
import unittest
from unittest.mock import patch
from bridge import Peer, send


def sample(model,at):
    return dict(now=at,usageFields=["calls"],usageModels=[model],issues=[],
                gameTitles={},weekly={},providerLimits={},partial=False,
                allowance={"at":at,"windows":{"10080":{"used":20}}},
                agents=[dict(id="one",parent=None,usage=[[100,2,0]])])


class BridgeTests(unittest.TestCase):
    def test_sender_uses_background_ssh(self):
        with patch("bridge.subprocess.Popen", side_effect=InterruptedError) as launch:
            with self.assertRaises(InterruptedError):
                send("example", "receive")
        args, options = launch.call_args
        self.assertIn("BatchMode=yes", args[0])
        self.assertIn("StrictHostKeyChecking=yes", args[0])
        self.assertIs(options["stdin"], subprocess.PIPE)
        self.assertEqual(options["creationflags"], subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)

    def test_combined(self):
        p=Peer()
        p.update(sample("remote",100))
        p.update(dict(partial=True,now=101,agents=[dict(id="two",parent="one")]))
        local=sample("local",99)
        local["usageFields"]=("calls",)
        out=p.combine(local)
        self.assertEqual([a["id"] for a in out["agents"]],["one","pc:one","pc:two"])
        self.assertEqual(out["agents"][2]["parent"],"pc:one")
        self.assertEqual(out["usageModels"],["local","remote"])
        self.assertEqual(out["agents"][1]["usage"],[[100,2,1]])
        self.assertEqual(out["allowance"]["at"],100)
        self.assertEqual(p.combine(sample("remote",100))["agents"][1]["usage"],[[100,2,0]])
        p.update(dict(partial=True,now=102,agents=[],gone=["two"]))
        self.assertEqual(len(p.combine(sample("local",102))["agents"]),2)
        self.assertFalse(p.combine(sample("local",130))["peerOnline"])
        p.update(sample("new",131))
        out=p.combine(sample("local",131))
        self.assertTrue(out["peerOnline"])
        self.assertEqual(out["usageModels"],["local","new"])
