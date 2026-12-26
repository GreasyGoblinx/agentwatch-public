import json
import os
import tempfile
import unittest
from pathlib import Path
from providers import worker, reconcile
from ledger import Ledger,rollup
from activity import FIELDS
from watch import claude_project, project_path


class ProviderCases(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.file=Path(tmp.name)/"events.jsonl"
        self.date="1970-01-01T00:01:40Z"

    def write(self,*rows):
        self.file.write_text("".join(json.dumps(r)+"\n" for r in rows)+"{",encoding="utf8")

    def test_claude_fragments_and_redaction(self):
        block=dict(type="assistant",timestamp=self.date,message=dict(id="a",model="claude-test",
            usage=dict(input_tokens=10,cache_read_input_tokens=20,output_tokens=9),
            content=[dict(type="thinking",thinking="PRIVATE"),
                     dict(type="tool_use",name="Read",input="PRIVATE")]))
        self.write(block,block,dict(type="assistant",timestamp=self.date,message=dict(
            id="b",model="claude-test2",stop_reason="end_turn",
            content=[dict(type="text",text="PRIVATE testing")])) )
        a=worker(self.file,"Claude","id",110)
        rollup(a,{},110)
        self.assertEqual(a["status"],"Done")
        self.assertEqual(a["calls"],1)
        self.assertEqual(a["usage"][0][1:4],[30,20,9])
        self.assertEqual(a["topics"],["Testing"])
        self.assertNotIn("PRIVATE",json.dumps(a))
        self.assertEqual(len(a["totals"]),2)

    def test_gemini_history(self):
        self.write(dict(type="USER_INPUT",created_at=self.date,content="PRIVATE"),
                   dict(type="PLANNER_RESPONSE",model="gemini-4-neon-xhigh",created_at=self.date,
                       input_tokens=15,cache_read_tokens=80,output_tokens=7,step_index=1,
                       status="DONE",thinking="PRIVATE",content="PRIVATE review"))
        a=worker(self.file,"Gemini","agy-id",145,(130,False,False))
        self.assertEqual(a["last"],130)
        merged=reconcile([a],[],{"parent":{"project":"Example"}},[("parent",131,a["model"])])
        self.assertEqual(len(merged),1)
        self.assertEqual(a["parent"],"parent")
        rollup(a,{},100000)
        self.assertFalse(a["usage"])
        path=self.file.with_suffix(".sqlite")
        archive=Ledger(path)
        archive.sync([a],{"stable":"Example"})
        archive.sync([a],{"stable":"Example"})
        rows=[]
        Ledger(path).sync(rows,{"stable":"Renamed"})
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]["project"],"Renamed")
        self.assertEqual(rows[0]["totals"][a["model"]][FIELDS.index("finishes")],1)
        self.assertNotIn("PRIVATE",json.dumps(rows))

    def test_stale_and_cancel(self):
        self.write(dict(type="USER_INPUT",created_at=self.date))
        for now,status in [(101,"Active"),(1000,"Quiet")]:
            self.assertEqual(worker(self.file,"Gemini","a",now,(100,True,False))["status"],status)
        self.write(dict(type="PLANNER_RESPONSE",status="CANCELED",model="gemini-test",
                        created_at=self.date,content="not finished"))
        a=worker(self.file,"Gemini","a",101)
        self.assertEqual(a["status"],"Stopped")
        self.assertEqual(a["_rows"][0][2][FIELDS.index("finishes")],0)

    def test_parallel_jobs(self):
        job=dict(model="gemini-test",last=120,started=100,status="Done",parent=None)
        native=[dict(job,id=str(i)) for i in range(2)]
        self.assertEqual(len(reconcile(native,[job,job],{},[])),2)

    def claude_rows(self,*tail):
        folder=str(Path("X:/PRIVATE/Example"))
        def row(kind,content,**extra):
            return dict(type=kind,timestamp=self.date,cwd=folder,message=dict(content=content),**extra)
        call=row("assistant",[dict(type="tool_use",name="Bash",input="PRIVATE")])
        call["message"].update(id="a",model="claude-test",stop_reason="tool_use")
        self.write(row("user","PRIVATE prompt"),*([call] if tail else []),*[row(*t[:2],**t[2]) for t in tail])
        return folder

    def test_claude_keeps_model_after_tool_results(self):
        result=("user",[dict(type="tool_result",content="PRIVATE")],{})
        folder=self.claude_rows(result)
        a=worker(self.file,"Claude","id",110)
        self.assertEqual((a["model"],a["status"]),("claude-test","Active"))
        self.assertNotIn("Waiting",a["task"])
        self.assertEqual(worker(self.file,"Claude","id",1000)["model"],"claude-test")
        self.assertEqual(a.pop("_cwd"),folder)
        self.assertNotIn("PRIVATE",json.dumps(a))

    def test_claude_follow_up_and_first_prompt(self):
        self.claude_rows(("user","PRIVATE follow-up",{}))
        # The follow-up needs a later clock than the last reply.
        rows=self.file.read_text(encoding="utf8").splitlines()
        rows[2]=rows[2].replace("00:01:40Z","00:01:45Z")
        self.file.write_text("\n".join(rows),encoding="utf8")
        a=worker(self.file,"Claude","id",110)
        self.assertEqual((a["model"],a["status"],a["task"]),("claude-test","Active","Working on a reply"))
        self.claude_rows()
        a=worker(self.file,"Claude","id",110)
        self.assertEqual((a["model"],a["task"]),("Claude · model pending","Waiting for model report"))
        self.assertEqual(worker(self.file,"Claude","id",1000)["model"],"Claude · unreported")

    def test_claude_project_names(self):
        root=str(Path.home()/"Code"/"example-game")
        roots={project_path(root):"Example Game"}
        cases={root:"Example Game",
               os.path.join(root,"tools"):"Example Game",
               os.path.join(root,".claude","worktrees","fix-one"):"Example Game",
               str(Path.home()/"Code"/"Other"):"Other",
               str(Path.home()):"Unassigned chats",
               str(Path.home()/"scratch-workspaces"/"a"/"scratch-1"):"Unassigned chats",
               os.path.join(tempfile.gettempdir(),"PRIVATE"):"Unassigned chats",
               None:"Claude CLI"}
        for cwd,name in cases.items():
            self.assertEqual(claude_project(cwd,roots),name)
