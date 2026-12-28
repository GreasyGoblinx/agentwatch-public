"""Read-only, loopback-only Codex activity monitor. Python 3.11+."""
from pathlib import Path
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer as HTTPServer
from threading import Lock, Thread
lock=Lock()
import json, os, re, sqlite3, tempfile, time, webbrowser, sys
from urllib.parse import parse_qs, urlsplit
from urllib.request import urlopen
from changes import ChangeFeed
from milestones import milestone_list, plan_steps, split_objective, inferred_goal, plan_eta
from activity import Meter, FIELDS, Allowance, tool_group, command_group
allowance = Allowance()

BASE = Path(__file__).resolve().parent
HOME = Path(os.environ.get("CODEX_HOME") or Path.home()/".codex")
import providers, ledger, local_workers
from game_titles import TitleCache
from provider_limits import ProviderLimits
from weekly import Weekly, WEEK
week_history=Weekly(HOME/"AgentWatch"/"weekly.sqlite3")
provider_limits = ProviderLimits()
title_cache = TitleCache()
archive = ledger.Ledger(HOME/"AgentWatch"/"workers.sqlite3")
HOST = "127.0.0.1"
PORT = 48753
URL = f"http://{HOST}:{PORT}"
cache = {}
# Stable model numbers keep unchanged agents identical between refreshes.
model_index = {}
log_paths = {}
feed = ChangeFeed()
peer = None
last_request = 0
last_build = 0
goal_history = {}

def remember_goal(history, thread, goal, now):
    """Keep one last observed checklist per thread for this server process."""
    if goal:
        history[thread]=(now,goal)
        return goal
    if thread in history:
        seen,previous=history[thread]
        if now-seen<86400:
            return dict(previous,status="last_seen",lastSeen=seen)
        del history[thread]
    return None

def clean(text):
    text = re.sub(r"(?i)(?:\b(?:bearer|token|api[_-]?key|secret|password)\b[\s:=]+|sk-|ghp_)\S+|[\w-]{36,}", "[hidden]", text or "")
    return " ".join(text.split())[:210]

def summary(text):
    text=re.sub(r'!?\[([^\]]*)\]\([^)]+\)',r'\1',text)
    text=re.sub(r'(?:[A-Z]:[\\/]|https?://)\S+', '[link]', text)
    return clean(text.replace('**','').replace(chr(96),''))

# Only published activity is eligible. Assignments sometimes have a public
# header and an encrypted body. Use the visible work as a fallback in that case.
def public_text(value):
    if not isinstance(value,str) or value.startswith("gAAAAA"): return ""
    return summary(value[:4000])

def spawn_info(source):
    try:
        obj=json.loads(source) if isinstance(source,str) and source.startswith("{") else {}
        spawn=obj.get("subagent",{}).get("thread_spawn")
        return spawn if isinstance(spawn,dict) else {}
    except (ValueError,AttributeError): return {}

def describe(r,log,path):
    key=path.rsplit("/",1)[-1]
    lead=not key or key=="root"
    role=r["agent_role"] or ("Lead" if lead else key.replace("_"," ").replace("-"," ").title())
    task=log.task
    if not task and lead:
        task=log.note or public_text(r["title"])
    if not task:
        task=log.note or log.result
    if not task:
        recent=next((e["text"] for e in log.events if e["time"]>=log.started and
                     e["kind"] in ("file","command","image","update") and " · " in e["text"]),None)
        task=recent or ("Working with "+", ".join(sorted(log.files)[:4]) if log.files else None)
    if not task: task=role+" · "+("Follow-up" if log.turns>1 else "Assignment received" if log.assigned else "Session")
    return role,task

class Log:
    def __init__(self):
        self.offset=self.turns=self.last=0
        self.assigned=False
        self.spawned=set()
        self.last_turn=None
        self.status="Unknown"
        self.events=[]
        self.reports=[]
        self.plan=None
        self.plan_history=[]
        self.meter=Meter()
        self.reviews=[]
        self.helpers=[]
        self.reset(0)

    def reset(self,t):
        self.started=t
        self.commands=self.calls=self.images=0
        self.files=set()
        self.task=self.note=self.result=self.opening=""
        self.has_public_answer=False

    def event(self,t,text,kind):
        if not text or text.startswith("::"): return
        self.last=max(t,self.last)
        self.events.insert(0,dict(time=t,text=clean(text),kind=kind,model=self.meter.model))
        del self.events[80:]
        if kind in ("update","result"):
            self.reports.insert(0,(t,clean(text)))
            del self.reports[100:]

    def parse(self,row,path):
        p=row.get("payload")
        if not isinstance(p,dict): return
        if row.get("type")=="turn_context":
            model=p.get("model")
            if isinstance(model,str) and re.fullmatch(r"[a-zA-Z0-9_.:/-]{1,100}",model):
                self.meter.model=model
                if self.events and self.events[0]["kind"]=="start":
                    self.events[0]["model"]=model
            return
        k=p.get("type")
        if k=="token_count":
            t=int(datetime.fromisoformat(row["timestamp"]).timestamp())
            if t>time.time()-WEEK:
                allowance.observe(t,p.get("rate_limits"))
                entry=allowance.history.get(t,{}).get(10080)
                if entry:
                    week_history.record("Codex",t,*entry)
            self.meter.tokens(t,p.get("info"))
            return
        if k not in ("task_started","task_complete","turn_aborted","item_completed","agent_message","function_call","custom_tool_call","message","error"): return
        t=int(datetime.fromisoformat(row["timestamp"]).timestamp())
        if k=="task_started":
            self.meter.model=None
            self.last_turn=p.get("turn_id")
            self.reset(t)
            self.turns+=1
            self.status="Active"
            self.event(t,"Started a new turn","start")
        elif k in ("task_complete","turn_aborted"):
            if self.last_turn and p.get("turn_id") and p["turn_id"]!=self.last_turn: return
            if k=="task_complete" and not self.result:
                self.result=public_text(p.get("last_agent_message"))
                if self.result: self.event(t,self.result,"result")
            self.status="Done" if k=="task_complete" else "Stopped"
            if self.status=="Done": self.meter.record(t,finishes=1)
            self.event(t,"Finished" if self.status=="Done" else "Turn interrupted","finish")
        elif k=="error":
            self.event(t,"Runtime error reported","error")
        elif k=="agent_message" and path and p.get("recipient")==path:
            msg=" ".join(x.get("text","") for x in p.get("content",[]) if isinstance(x,dict) and isinstance(x.get("text"),str))
            if "NEW_TASK" in msg[:60] or "FOLLOWUP_TASK" in msg[:60]:
                if not self.assigned:
                    # Forked rollouts can contain the lead's entire activity history.
                    self.events.clear()
                    self.reports.clear()
                    self.plan=None
                    self.plan_history.clear()
                    model=self.meter.model
                    self.meter=Meter()
                    self.meter.model=model
                    self.reviews.clear()
                    self.helpers.clear()
                    self.spawned.clear()
                    self.turns=1
                    self.assigned=True
                    self.reset(t)
                elif self.status!="Active":
                    self.turns+=1
                    self.reset(t)
                self.status="Active"
                self.task=public_text(msg.partition("Payload:")[2].strip())
                self.event(t,"Received follow-up" if self.turns>1 else "Received assignment","assignment")
            elif "Message Type: MESSAGE" in msg[:65]:
                self.event(t,"Received a team update","team")
        elif k=="message" and p.get("role")=="assistant" and p.get("phase") in ("commentary","final_answer"):
            label=public_text(" ".join(x.get("text","") for x in p.get("content",[]) if x.get("type")=="output_text"))
            if not label or label.startswith("::"): return
            if p["phase"]=="final_answer":
                self.has_public_answer=True
                self.result=label
                self.event(t,label,"result")
            else:
                if not self.opening: self.opening=label
                self.note=label
                self.event(t,label,"update")
        elif k in ("function_call","custom_tool_call"):
            self.calls+=1
            name=p.get("name","")
            if name=="exec":
                tools=re.findall(r"tools\.([a-zA-Z0-9_]+)\(",p.get("input",""))
                name=next(iter(tools),"exec")
            category=tool_group(name)
            self.meter.record(t,calls=1,**{category:1})
            if k=="function_call" and name=="update_plan":
                entries=json.loads(p.get("arguments","{}")).get("plan")
                steps=plan_steps(entries,public_text)
                if steps:
                    self.plan=(t,steps)
                    self.plan_history.append((t,tuple(s["title"] for s in steps),sum(s["state"]=="done" for s in steps)))
                    del self.plan_history[:-100]
                    self.event(t,"Updated milestone plan","update")
                return
            label={"image_gen__imagegen":"Requested artwork","exec_command":"Launched a local command","spawn_agent":"Delegating work","followup_task":"Assigning follow-up","wait":"Checking tool progress","apply_patch":"Editing project files","web__run":"Looking up sources","list_agents":"Checking the team","js":"Checking the browser","exec":"Running a tool","send_message":"Coordinating with another agent"}.get(name,name.replace("_"," "))
            if name in ("spawn_agent","followup_task","send_message"):
                args=json.loads(p.get("arguments","{}"))
                label+=" · "+(args.get("target") or args.get("task_name",""))
            self.event(t,label,"tool")
        elif k=="item_completed":
            item=p.get("item",{})
            ty=item.get("type")
            if ty=="SubAgentActivity":
                if item.get("kind") in ("spawned","spawn") and item.get("agent_thread_id"):
                    self.spawned.add(item["agent_thread_id"])
                if item.get("agent_path"):
                    self.event(t,"Team activity · "+item["agent_path"].split("/")[-1],"team")
            elif ty=="ImageView":
                self.event(t,"Reviewed an image","image")
            elif item.get("kind")=="image_gen.generation" and item.get("status")=="completed":
                self.images+=1
                self.meter.record(t,images=1)
                self.event(t,f"Generated image {self.images} this turn","image")
            elif ty=="CommandExecution":
                self.commands+=1
                cmd=item.get("command",[])
                code=cmd[-1] if isinstance(cmd,list) and cmd else str(cmd)
                short=re.sub(r"(?s)@['\"].*?\n['\"]@", " ", code)
                names=re.findall(r'(?i)\b[\w-]+\.(?:pyw?|html|css|js|gd|md|tsx?|json|png|csv|toml|txt|ps1)\b',short)
                names=list(dict.fromkeys(names))[:4]
                self.files.update(names)
                label="Ran a command"
                for pattern,desc in [(r'(?i)(?:verify|check|tests?)\.py|pytest|npm test','Ran checks'),(r'(?i)Set-Content|Out-File|write_text','Wrote local files'),(r'(?i)git (?:status|diff|log)','Reviewed Git changes'),(r'(?i)Invoke-RestMethod|Invoke-WebRequest','Checked a service'),(r'(?i)Get-Content|Select-String','Inspected files'),(r'(?i)Get-ChildItem','Listed files')]:
                    if re.search(pattern,short):
                        label=desc
                        break
                if names: label+=" · "+", ".join(names)
                rc=item.get("exit_code")
                helper=local_workers.invocation(code,item,t)
                if helper: self.helpers.append(helper)
                # Only a successful explicit helper invocation and its model announcement.
                # Do not retain the command, task, or response body.
                if rc==0 and t>time.time()-86400 and re.search(r"""delegate\.py['"]?\s+gemini\b""",code):
                    model=re.search(r"(?m)^Gemini request to (gemini-[a-zA-Z0-9.-]{1,60})\s*$",
                                    (item.get("aggregated_output") or "")[:500])
                    if model:
                        self.reviews.append([t,model[1]])
                self.meter.record(t,commands=1,errors=int(bool(rc)),**{command_group(short):1})
                if rc is not None: label+=f" · Exit {rc}"
                self.event(t,label,"error" if rc else "command")
            elif ty=="FileChange":
                self.meter.record(t,edits=1)
                changes=item.get("changes",[])
                names=[Path(c["path"]).name for c in changes if isinstance(c,dict) and "path" in c]
                self.files.update(names)
                self.event(t,"File edit · "+", ".join(names),"file")
            elif ty=="McpToolCall":
                self.event(t,"Tool returned · "+str(item.get("tool","")).replace("_"," "),"tool")

    def read(self,file,agent_path):
        size=file.stat().st_size
        if size==self.offset: return
        if size<self.offset: self.__init__()
        with file.open("rb") as f:
            f.seek(self.offset)
            while line:=f.readline():
                if not line.endswith(b"\n"): break
                self.offset=f.tell()
                if b'"reasoning"' in line[:160] or b'"type":"Reasoning"' in line[:320] or len(line)>1000000 and b'"item_completed"' not in line[:200]: continue
                try: self.parse(json.loads(line),agent_path)
                except (ValueError,KeyError,IndexError,AttributeError,TypeError): continue

def read_goals(home):
    """Read only public-facing objective summaries from the optional goals store."""
    try:
        db=max(home.glob("goals_*.sqlite"),key=lambda p:p.stat().st_mtime)
        if db.resolve().parent!=home.resolve(): return {}
        con=sqlite3.connect(db.as_uri()+"?mode=ro",uri=True,timeout=.25)
        try:
            rows=con.execute("SELECT thread_id, objective, status, created_at_ms, updated_at_ms FROM thread_goals")
            goals={}
            for thread,objective,status,created,updated in rows:
                if status not in ("active","paused","blocked","usage_limited","budget_limited","complete"): continue
                if not isinstance(created,int) or not isinstance(updated,int): continue
                title=public_text(objective)
                if not title or re.search(r"(?i)\[hidden\]|<[^>]+>|-----BEGIN|\b(?:password|secret|credential|bearer|api[_-]?key)\b",title):
                    title="Objective unavailable"
                goals[thread]=dict(title=title,status=status,started=created//1000,updated=updated//1000)
                if title!="Objective unavailable":
                    goals[thread]["requirements"]=split_objective(objective,public_text)
            return goals
        finally: con.close()
    except (OSError,ValueError,sqlite3.Error):
        return {}

def project_path(value):
    # Rollouts use extended Windows paths while the project registry does not.
    path = os.path.normpath(value)
    if path[:8].lower() == "\\\\?\\unc\\":
        path = "\\\\" + path[8:]
    return os.path.normcase(path.removeprefix("\\\\?\\"))


def project_name(cwd, explicit, roots):
    if explicit:
        return explicit
    path = Path(project_path(cwd))
    for candidate in (path, *path.parents):
        if str(candidate) in roots:
            return roots[str(candidate)]
    if path.parent.parent.name.lower()=="codex" and re.fullmatch(r"\d{4}-\d{2}-\d{2}",path.parent.name):
        return "Unassigned chats"
    return Path(cwd).name or "Other"



def claude_project(cwd, roots):
    """Name a Claude session's project from its folder. The path itself is never published."""
    if not cwd:
        return "Claude CLI"
    # A worktree belongs to the repository that holds it.
    cwd = re.split(r"[\\/]\.claude[\\/]worktrees[\\/]",cwd)[0]
    path = Path(project_path(cwd))
    temp = Path(project_path(tempfile.gettempdir()))
    if (path==Path(project_path(str(Path.home()))) or path.is_relative_to(temp)
            or any(p.name=="scratch-workspaces" for p in (path,*path.parents))):
        return "Unassigned chats"
    return project_name(cwd,None,roots)


def log_path(raw):
    """Check each session log's location once. None means it is outside Codex home."""
    if raw not in log_paths:
        f = Path(os.path.normpath(raw).removeprefix(chr(92)*2+"?"+chr(92)))
        if not f.is_file(): return None
        log_paths[raw] = f if f.suffix==".jsonl" and f.resolve().is_relative_to(HOME.resolve()) else None
    return log_paths[raw]


def snapshot(watched=True):
    db = max(HOME.glob("state_*.sqlite"),key=lambda p:p.stat().st_mtime)
    con = sqlite3.connect(db.as_uri()+"?mode=ro",uri=True,timeout=1)
    con.row_factory = sqlite3.Row
    try:
        rows = con.execute("""select t.id, t.cwd, t.title, t.rollout_path, t.agent_path,
        t.source,t.agent_role,t.agent_nickname,t.model,t.updated_at,e.parent_thread_id, p.name as project
        from threads t left join thread_spawn_edges e on e.child_thread_id=t.id
        left join projects p on t.project_id=p.id order by t.updated_at desc""").fetchall()
        names = dict(con.execute("select id,name from projects"))
        roots = {project_path(path):names[pid] for path,pid in con.execute("select path,project_id from project_roots") if pid in names}
    finally: con.close()
    now = int(time.time())
    goals=read_goals(HOME)
    models = model_index
    agents = []
    for r in rows:
        ident = r["id"]
        log = cache.setdefault(ident, Log())
        meta = spawn_info(r["source"])
        path = r["agent_path"] or meta.get("agent_path") or ""
        parent = r["parent_thread_id"] or meta.get("parent_thread_id")
        if not path and parent: path="/root/subagent"
        try:
            f = log_path(r["rollout_path"])
            if f: log.read(f,path)
        except OSError: pass
        status = log.status
        if status=="Active" and now-log.last>120: status="Quiet"
        project = project_name(r["cwd"],r["project"],roots)
        role,task=describe(r,log,path)
        name = r["agent_nickname"] or meta.get("agent_nickname") or ("Codex · "+ident[-5:])
        if status=="Unknown" and log.result: status="Done"
        if log.has_public_answer and status in ("Quiet","Active") and now-log.last>30: status="Done"
        if status in ("Active","Quiet") and now-log.last>86400: status="Unknown"
        activity=log.events[0]["text"] if log.events else "No activity recorded"
        if status=="Done": activity=log.result or log.note or "Finished without a published summary"
        if status=="Stopped": activity="Interrupted · "+(log.note or "No final result")
        agents.append(dict(id=ident,parent=parent,provider="Codex",project=project,name=name,role=role,
            task=task,opening=log.opening,goal=goals.get(ident),
            model=log.meter.model or r["model"] or "Unreported",status=status,last=log.last or r["updated_at"],
            activity=activity,events=list(log.events),images=log.images,started=log.started,
            commands=log.commands,calls=log.calls,files=sorted(log.files),result=log.result))
    by_id = {a["id"]:a for a in agents}
    for ident in by_id:
        for child in cache[ident].spawned:
            if child in by_id and child!=ident and not by_id[child]["parent"]:
                by_id[child]["parent"]=ident
    for a in agents:
        if a["parent"] not in by_id: a["parent"]=None
        root=a
        seen={a["id"]}
        while root["parent"] in by_id:
            root=by_id[root["parent"]]
            if root["id"] in seen:
                a["parent"]=None
                break
            seen.add(root["id"])
        a["project"]=root["project"]
    now=int(time.time())
    import gemini_watch
    issues = []
    def collect(provider, reader):
        result = []
        try:
            result.extend(reader(now))
        except (sqlite3.Error,OSError,ValueError,KeyError,TypeError,AttributeError):
            issues.append(provider)
        return result
    native = collect("Gemini",providers.gemini)
    jobs = collect("Gemini jobs",gemini_watch.agents)
    reviews = [(key,t,m) for key in by_id for t,m in cache[key].reviews if t>now-86400]
    extra = providers.reconcile(native,jobs,by_id,reviews)
    extra.extend(collect("Claude",providers.claude_code))
    extra.extend(collect("Claude CLI",local_workers.processes))
    extra.extend(collect("Claude Desktop",local_workers.desktop))
    extra.extend(collect("Muse",lambda stamp:local_workers.studios(roots,stamp)))
    extra.extend(collect("Qwen",lambda stamp:local_workers.qwen_jobs(HOME/"AgentWatch"/"qwen-jobs",stamp)))
    extra.extend(collect("Local AI",lambda stamp:local_workers.local_jobs(HOME/"AgentWatch"/"local-jobs",stamp)))
    for parent in agents:
        extra.extend(local_workers.helpers(parent,cache[parent["id"]].helpers))
    for a in extra:
        cwd=a.pop("_cwd",None)
        if a["provider"]=="Claude" and a["project"]=="Claude CLI" and cwd:
            a["project"]=claude_project(cwd,roots)
        if a["id"] in by_id: continue
        by_id[a["id"]]=a
        ledger.rollup(a,models,now)
        agents.append(a)
    for a in extra:
        if a["parent"] not in by_id: a["parent"]=None
        else: a["project"]=by_id[a["parent"]]["project"]
    for a in agents:
        log=cache.get(a["id"])
        if not log: continue
        a["usage"]=log.meter.snapshot(now,models)
        log.reviews=[pair for pair in log.reviews if pair[0]>now-86400]
        a["totals"]=log.meter.lifetime
        a["hours"]=log.meter.hours
        goal=a.get("goal")
        if not goal:
            old=remember_goal(goal_history,a["id"],None,now)
            if not a["parent"] and (a["status"] in ("Active","Quiet") or now-a["last"]<3600):
                inferred=inferred_goal(a,log)
                a["focus"]=inferred
                if inferred and inferred["source"]=="Published plan":
                    inferred["eta"]=plan_eta(log.plan_history,inferred["milestones"],inferred["started"],now)
            a["goal"]=old
            continue
        members={a["id"]}
        while True:
            children={w["id"] for w in agents if w["parent"] in members}
            if children<=members: break
            members.update(children)
        crew=[w for w in agents if w["id"] in members and w is not a]
        goal["source"],goal["milestones"]=milestone_list(goal,a,crew,log.reports,log.plan)
        if goal["source"]=="Published plan" and goal["status"]=="active":
            goal["eta"]=plan_eta(log.plan_history,goal["milestones"],goal["started"],now)
        goal.pop("requirements",None)
        remember_goal(goal_history,a["id"],goal,now)
    try:
        archive.sync(agents,names)
    except (OSError,sqlite3.Error,ValueError):
        issues.append("History")
    titles=title_cache.labels(roots)
    limits=allowance.snapshot(now)
    # Account checks run signed-in tools, so they wait until someone is looking.
    external=provider_limits.snapshot(now) if watched else {}
    try:
        trends=week_history.snapshot(now,limits,external)
    except (OSError,sqlite3.Error):
        trends={}
        issues.append("Weekly history")
    return dict(now=int(time.time()),agents=agents,gameTitles=titles,issues=issues,usageFields=FIELDS,
                usageModels=list(models),allowance=limits,providerLimits=external,weekly=trends)

def respond(since=""):
    """Tabs that ask within the same second share one snapshot."""
    global last_request,last_build
    with lock:
        last_request=time.monotonic()
        if not last_build or last_request-last_build>1:
            current = snapshot()
            feed.update(peer.combine(current) if peer else current)
            last_build=time.monotonic()
        return feed.body(since)


def keep_ready():
    """Read new history while no page is open, so the next visit loads at once."""
    while True:
        try:
            with lock:
                if not last_request or time.monotonic()-last_request>60: snapshot(watched=False)
        except Exception: pass # The next page request reports a lasting problem.
        time.sleep(60)


class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def do_GET(self):
        if self.headers.get("Host")!=f"{HOST}:{PORT}" or self.headers.get("Origin",URL)!=URL or self.headers.get("Sec-Fetch-Site") in ("cross-site","same-site") and self.path!="/":
            return self.send_error(403)
        if self.path=="/":
            data=(BASE/"index.html").read_bytes()
            mime="text/html"
        elif self.path in ("/SchibstedGrotesk.ttf","/SpaceGrotesk.ttf"):
            data=(BASE/self.path[1:]).read_bytes()
            mime="font/ttf"
        elif self.path in ("/lofoten.jpg","/cast.jpg","/summit.jpg","/crew.png","/forest.jpg","/valley.jpg","/peaks.jpg",
                           "/reine.jpg","/abisko.jpg","/lapland.jpg","/river.jpg","/fjord.jpg","/mirror.jpg"):
            file=BASE/self.path[1:]
            if not file.is_file() or file.resolve().parent!=BASE: return self.send_error(404)
            mime="image/png" if file.suffix==".png" else "image/jpeg"
            data=file.read_bytes()
        elif urlsplit(self.path).path=="/data":
            try: data=respond(parse_qs(urlsplit(self.path).query).get("since",[""])[0])
            except Exception: return self.send_error(503)
            mime="application/json"
        else: return self.send_error(404)
        self.send_response(200)
        self.send_header("Content-Type",mime+"; charset=utf-8")
        self.send_header("Cache-Control","private, max-age=60" if mime.startswith("image/") else "no-store")
        self.send_header("Content-Security-Policy","default-src 'none'; connect-src 'self'; font-src 'self'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'")
        self.send_header("Content-Length",str(len(data)))
        self.end_headers()
        self.wfile.write(data)

if __name__=="__main__":
    if os.name=="nt":
        # Windows allows simultaneous listeners when SO_REUSEADDR is set.
        HTTPServer.allow_reuse_address=False
    try: server=HTTPServer((HOST,PORT),Handler)
    except OSError:
        with urlopen(URL+"/data",timeout=5) as response:
            if "agents" in json.load(response) and "--silent" not in sys.argv: webbrowser.open(URL)
        sys.exit()
    if "--receive-pc" in sys.argv:
        from bridge import Peer
        peer = Peer()
        Thread(target=peer.listen,daemon=True).start()
    if "--silent" not in sys.argv: webbrowser.open(URL)
    Thread(target=keep_ready,daemon=True).start()
    server.serve_forever()
