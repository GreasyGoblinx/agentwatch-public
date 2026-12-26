import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import local_workers as workers
from ledger import rollup


class LocalWorkerTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        self.folder=self.root/".studio"
        self.folder.mkdir()
        (self.root/"muse.py").write_text(workers.MUSE)
        self.time="2026-01-02T13:01:00"
        self.now=workers.epoch(self.time)
        self.desc="CPU · sample · revise + other · judge"
        (self.folder/"status.json").write_text(json.dumps(dict(time=self.time,pid=123,status=self.desc)))
        (self.folder/"worker.log").write_text(self.time+" start "+self.desc+"\n",encoding="utf8")

    def studio(self,delta=0):
        return list(workers.studio(self.root,"Demo",self.now+delta))

    def test_parallel_and_finish(self):
        with patch.object(workers,"alive",return_value=True):
            active=self.studio()
            self.assertEqual(len(active),2)
            self.assertFalse(self.studio(46))
            with (self.folder/"worker.log").open("a") as f:
                f.write("2026-01-02T13:01:01 finished revise sample\n")
            after=self.studio(1)
            self.assertEqual({x["id"] for x in active},{x["id"] for x in after})
            self.assertEqual([x["status"] for x in after],["Done","Active"])
            for a in after:
                rollup(a,{},self.now+1)
            self.assertEqual(sum(r[6] for a in after for r in a["usage"]),1)
            (self.folder/"stop").touch()
            self.assertEqual(len(self.studio(1)),1)

    def test_stopped_process(self):
        with patch.object(workers,"alive",return_value=False):
            self.assertFalse(self.studio())

    def test_explicit_cli_only(self):
        cmd="& claude.exe -p --no-session-persistence --model claude-opus-5-6"
        item=dict(id="fixture",aggregated_output="model claude-opus-5-6\nPRIVATE tests",exit_code=0)
        self.assertIsNone(workers.invocation("echo claude",item,self.now))
        result=workers.invocation(cmd,item,self.now)
        self.assertEqual(result[:2],("Claude","claude-opus-5-6"))
        self.assertNotIn("PRIVATE",str(result))
        item.update(exit_code=1,aggregated_output="Local request to "+workers.MUSE)
        evidence=workers.invocation("python delegate.py local",item,self.now)
        row=next(workers.helpers(dict(id="p",project="Demo"),[evidence]))
        self.assertEqual(row["status"],"Stopped")
        self.assertFalse(row["_rows"])
        item["aggregated_output"]+="\nGemini request to gemini-4-neon-xhigh"
        self.assertIsNone(workers.invocation("python delegate.py auto",item,self.now))

    def test_desktop_is_tool_evidence_only(self):
        path=self.root/"tools.jsonl"
        path.write_text(json.dumps(dict(timestamp=self.time,toolName="write_file",
                                        arguments="PRIVATE",output="PRIVATE"))+"\n{")
        a=next(workers.desktop(self.now,path))
        rollup(a,{},self.now)
        self.assertNotIn("PRIVATE",str(a))
        self.assertEqual(a["usage"][0][4],1)
        self.assertEqual(a["usage"][0][6],0)
        self.assertEqual(a["status"],"Quiet")

