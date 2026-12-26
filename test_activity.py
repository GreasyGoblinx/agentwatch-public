"""All fixtures are synthetic. Nothing reads the local Codex history."""
from datetime import datetime, timezone
import unittest
import time

from activity import Meter, FIELDS
from watch import Log, project_name, project_path
from milestones import inferred_goal, plan_eta


def usage(x):
    return dict(input_tokens=x, cached_input_tokens=x//2, output_tokens=x//10)


class ProjectTests(unittest.TestCase):
    def test_registry_labels(self):
        roots={project_path("/workspace"):"Parent",project_path("/workspace/old"):"Current"}
        self.assertEqual(project_name("/workspace/old/child",None,roots),"Current")
        self.assertEqual(project_name("/workspace/old", "Explicit",roots),"Explicit")
        self.assertEqual(project_name("/Codex/2026-12-21/hey",None,roots),"Unassigned chats")
        self.assertEqual(project_name("/other/2026-12-21/Name",None,roots),"Name")
        self.assertEqual(project_path(r"\\?\C:\Games\Folder"),project_path(r"C:\Games\Folder"))
        self.assertEqual(project_path(r"\\?\UNC\host\share"),project_path(r"\\host\share"))


class MeterTests(unittest.TestCase):
    def test_snapshot_delta_replay_reset_and_window(self):
        t=int(time.time())
        m=Meter()
        for offset,total,last in [(0,5000,100),(1,5000,100),(2,5200,200),(3,50,50)]:
            m.tokens(t+offset,dict(total_token_usage=usage(total),last_token_usage=usage(last)))
        rows=m.snapshot(t+3)
        self.assertEqual(len(rows),3)
        self.assertEqual([sum(x) for x in zip(*(r[1:4] for r in rows))],[350,175,35])
        self.assertEqual(m.snapshot(t+86403),[])

    def test_hourly_archive_crosses_midnight_and_survives_expiry(self):
        t=int(datetime(2025,1,2).timestamp())
        meter=Meter()
        meter.record(t-1,input=25,cached=8,output=5,calls=1)
        meter.model="second"
        meter.record(t,commands=2,finishes=1)
        meter.record(t+1,output=12)
        self.assertEqual(meter.snapshot(t+90000),[])
        self.assertEqual(meter.hours,{t-3600:[25,8,5,1,0,0],t:[0,0,12,0,2,1]})

    def test_fork_and_command(self):
        log=Log()
        t=int(time.time())
        def event(kind,**args):
            log.parse(dict(timestamp=datetime.fromtimestamp(t,timezone.utc).isoformat(),
                           payload=dict(type=kind,**args)),"/root/worker")
        event("function_call",name="exec")
        event("agent_message",recipient="/root/worker",content=[dict(text="NEW_TASK Payload: Check docs")])
        event("item_completed",item=dict(type="CommandExecution",exit_code=1))
        event("token_count",info=dict(total_token_usage=usage(5000),last_token_usage=usage(20)))
        row=dict(zip(FIELDS,log.meter.snapshot(t)[0][1:]))
        self.assertEqual((row["calls"],row["commands"],row["errors"],row["input"]),(0,1,1,20))

    def test_switch_in_same_second(self):
        log=Log()
        t=int(time.time())
        def emit(kind,**args):
            log.parse(dict(timestamp=datetime.fromtimestamp(t,timezone.utc).isoformat(),
                           type=kind,payload=args),"")
        for n,name in enumerate(["example-a","example-b"]):
            emit("event_msg",type="task_started")
            emit("turn_context",model=name)
            emit("response_item",type="function_call",name="apply_patch")
            emit("event_msg",type="token_count",info=dict(total_token_usage=usage((n+1)*80),last_token_usage=usage(80)))
            emit("event_msg",type="task_complete")
        models={}
        rows=log.meter.snapshot(t,models)
        self.assertEqual(models,{"example-a":0,"example-b":1})
        self.assertEqual([r[-1] for r in rows],[0,1])
        for row in rows:
            data=dict(zip(FIELDS,row[1:]))
            self.assertEqual([data[k] for k in ("input","finishes","calls","patch")],[80,1,1,1])
        self.assertEqual(log.events[0]["model"],"example-b")

    def test_command_categories(self):
        from activity import command_group
        for cmd,expected in [("npm run build","builds"),("py -3 -m unittest test_activity","checks"),
                             ("Get-Content file.txt","reads"),("Set-Content a.md","writes"),
                             ("git diff","git"),("curl.exe -s","network"),("python delegate.py gemini","delegations"),
                             ("unclassified","misc")]:
            self.assertEqual(command_group(cmd),expected)

    def test_review_marker(self):
        log=Log()
        t=int(time.time())
        for cmd,rc in [("python delegate.py gemini",0),("python delegate.py gemini",1),("echo test",0)]:
            log.parse(dict(timestamp=datetime.fromtimestamp(t,timezone.utc).isoformat(),
                           payload=dict(type="item_completed",item=dict(type="CommandExecution",
                           command=[cmd],exit_code=rc,aggregated_output="Gemini request to gemini-example\nprivate fixture"))),"")
        self.assertEqual(log.reviews,[[t,"gemini-example"]])
        self.assertNotIn("private fixture",str(log.events))

    def test_inferred_goal(self):
        log=Log()
        log.opening="I’ll build three pages. Then check them."
        log.reports=[(20,"All three pages passed review. I’m checking links."),(1,"Earlier work passed review.")]
        lead=dict(status="Active",started=10,last=20)
        result=inferred_goal(lead,log)
        self.assertTrue(result["inferred"])
        self.assertEqual(result["title"],"Build three pages.")
        self.assertEqual([s["state"] for s in result["milestones"]],["done","doing"])
        log.reports=[(25,"Tests have not passed. I’ll fix the error.")]
        self.assertFalse(any(s["state"]=="done" for s in inferred_goal(lead,log)["milestones"]))

    def test_eta_needs_stable_plan(self):
        steps=[dict(title=s,state="doing" if s=="C" else "done") for s in "ABC"]
        data=[(10,tuple("ABC"),0),(30,tuple("ABC"),1),(50,tuple("ABC"),2)]
        self.assertEqual(plan_eta(data,steps,1,52),70)
        self.assertIsNone(plan_eta(data,steps,1,71))
        self.assertIsNone(plan_eta(data[1:],steps,1,52))
        steps[2]["title"]="Changed"
        self.assertIsNone(plan_eta(data,steps,1,52))


if __name__=="__main__":
    unittest.main()
