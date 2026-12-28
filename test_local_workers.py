import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import local_workers as workers
from ledger import rollup


class LocalWorkerTests(unittest.TestCase):
    def test_qwen_metadata_only(self):
        job=dict(id="d"*32, started=100, updated=110, role="generate", pid=123,
                 parent="11000000-0000-0000-0000-000000000000", state="running",
                 model="qwen4-35b-a3b", prompt="NEVER PRINT ME", output_text="PRIVATE")
        path=self.root/(job["id"]+".json")
        path.write_text(json.dumps(job))
        with patch.object(workers,"alive",return_value=True):
            a,=workers.qwen_jobs(self.root,115)
            self.assertEqual((a["provider"],a["status"],a["parent"]),("Qwen","Active",job["parent"]))
            self.assertEqual(next(workers.qwen_jobs(self.root,400))["status"],"Unknown")
        with patch.object(workers,"alive",return_value=False):
            self.assertEqual(next(workers.qwen_jobs(self.root,115))["status"],"Unknown")
        job.update(state="done",input=120,cached=10,output=66,updated=119)
        path.write_text(json.dumps(job))
        b,=workers.qwen_jobs(self.root,121)
        self.assertEqual(a["id"],b["id"])
        self.assertNotIn("PRIVATE",json.dumps(b))
        self.assertNotIn("NEVER PRINT ME",json.dumps(b))
        rollup(b,{},121)
        self.assertEqual(b["totals"][job["model"]][:6],[120,10,66,0,0,1])
        self.assertEqual(b["status"],"Done")
        self.assertEqual(list(workers.qwen_jobs(self.root,604921)),[])

    def test_other_local_model(self):
        job=dict(id="b"*32,started=100,updated=102,role="code",state="done",
                 model="example-7b:q4",input=45,output=78)
        path=self.root/(job["id"]+".json")
        path.write_text(json.dumps(job))
        worker,=workers.local_jobs(self.root,103)
        self.assertEqual((worker["provider"],worker["model"]),("Local",job["model"]))
        path.write_text(json.dumps({**job,"model":"unsafe / path"}))
        self.assertEqual(list(workers.local_jobs(self.root,103)),[])

    def test_qwen_invalid_and_failed(self):
        base=dict(id="a"*32,started=100,updated=102,role="batch",state="done",
                  calls=2,model="qwen4-35b-a3b",input=45,output=78)
        path=self.root/(base["id"]+".json")
        for mutation in [dict(id="b"*32),dict(role="private text"),dict(state="invalid"),
                         dict(cached=99),dict(updated=200),dict(model="other"),dict(calls=True)]:
            path.write_text(json.dumps({**base,**mutation}))
            self.assertEqual(list(workers.qwen_jobs(self.root,103)),[])
        path.write_text(json.dumps(base))
        b,=workers.qwen_jobs(self.root,103)
        rollup(b,{},103)
        self.assertEqual(b["totals"][base["model"]][:6],[45,0,78,0,0,2])
        self.assertEqual(b["requests"],2)
        path.write_text(json.dumps({**base,"state":"failed","calls":1}))
        a,=workers.qwen_jobs(self.root,103)
        rollup(a,{},103)
        self.assertEqual(a["status"],"Stopped")
        self.assertEqual(a["totals"][a["model"]][5:7],[0,1])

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

