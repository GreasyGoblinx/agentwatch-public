"""Local provider adapters. Keep numeric evidence and fixed vocabulary only."""
from collections import Counter
from datetime import datetime
from pathlib import Path
from contextlib import closing
import hashlib
import json
import os
import re
import sqlite3

from activity import FIELDS

CACHE = {}
AG = Path.home()/".gemini/antigravity-cli"
CLAUDE = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home()/".claude")
TOPICS = {
    "Testing": r"\b(tests?|testing|pytest|regression|assertions?|verification)\b",
    "Animation": r"\b(animation|rigging|keyframes?)\b",
    "Sound": r"\b(audio|music|sound)\b",
    "Design": r"\b(layout|css|interface|dashboard|typography|contrast)\b",
    "Performance": r"\b(latency|memory|fps|performance)\b",
    "Review": r"\b(review|issues?|findings?|risks?|bugs?)\b",
    "Implementation": r"\b(code|patch|function|implementation|class)\b",
    "Data analysis": r"\b(metrics|statistics|analytics|dataset|charts?)\b",
    "Documentation": r"\b(documentation|readme|handoff)\b",
    "Rendering": r"\b(rendering|shader|lighting|texture|sprites?)\b",
    "Debugging": r"\b(debug|crash|error|traceback|failure)\b",
    "Research": r"\b(sources?|research|references?)\b",
}
TOOLS = {"read_file":"other","Read":"other","Write":"patch","Edit":"patch",
         "replace_file_content":"patch","write_to_file":"patch","Bash":"shell",
         "run_command":"shell","WebSearch":"research","WebFetch":"research",
         "Task":"team","Agent":"team"}


def epoch(value):
    return int(datetime.fromisoformat(value.replace("Z","+00:00")).timestamp())


def response(obj, claude):
    m = obj["message"] if claude else obj
    model = m.get("model","")
    if not re.fullmatch(r"[\w.:-]{1,100}", model):
        return
    usage = m.get("usage") or {} if claude else m
    data = Counter()
    if "input_tokens" in usage or "output_tokens" in usage:
        cached = usage.get("cache_read_input_tokens" if claude else "cache_read_tokens",0)
        data.update(input=usage.get("input_tokens",0)+usage.get("cache_creation_input_tokens",0)+cached,
                    cached=cached,output=usage.get("output_tokens",0),samples=1)
    if claude:
        blocks = [b for b in m.get("content",[]) if isinstance(b,dict)]
        tools = [b for b in blocks if b.get("type")=="tool_use"]
        text = " ".join(b["text"] for b in blocks if b.get("type")=="text")
        stopped = m.get("stop_reason") in ("max_tokens","refusal")
        final = not tools and (m.get("stop_reason")=="end_turn" or
                              (text and m.get("stop_reason") is None))
    else:
        tools = m.get("tool_calls") or []
        text = m.get("content") or ""
        stopped = m.get("status") in ("CANCELED","FAILED")
        final = not tools and m.get("status")=="DONE" and bool(text)
    for tool in tools:
        data[TOOLS.get(tool.get("name"),"other")] += 1
        data["calls"] += 1
    topics = [label for label,pattern in TOPICS.items() if final and re.search(pattern,text,re.I)]
    if final:
        data["finishes"] = 1
    if any(type(n)!=int or n<0 for n in data.values()):
        raise ValueError
    return model, data, bool(final), stopped, topics[:3]


def tool_reply(obj):
    """Claude logs tool results and injected context as user rows. They are not prompts."""
    content = (obj.get("message") or {}).get("content")
    return bool(obj.get("isMeta")) or isinstance(content,list) and any(
        isinstance(b,dict) and b.get("type")=="tool_result" for b in content)


def parse(path, claude):
    stat = path.stat()
    key = stat.st_size, stat.st_mtime_ns
    if path in CACHE and CACHE[path][0]==key:
        return CACHE[path][1]
    records = {}
    start = last_user = seen = 0
    cwd = None
    with path.open("rb") as stream:
        for i,line in enumerate(stream):
            try:
                obj = json.loads(line)
                kind = obj.get("type")
                if kind not in (("assistant","user") if claude else ("USER_INPUT","PLANNER_RESPONSE")):
                    continue
                t = epoch(obj["timestamp" if claude else "created_at"])
                start = start or t
                seen = max(seen,t)
                if claude and isinstance(obj.get("cwd"),str):
                    cwd = obj["cwd"]
                if kind in ("user","USER_INPUT"):
                    if not (claude and tool_reply(obj)):
                        last_user = t
                    continue
                entry = response(obj,claude)
                if entry:
                    ident = obj["message"].get("id") if claude else obj.get("step_index")
                    records[i if ident is None else ident] = (t,*entry)
            except (ValueError,AttributeError,KeyError,TypeError,OverflowError):
                continue
    result = start,last_user,seen,cwd,list(records.values())
    CACHE[path] = key,result
    return result


def worker(path, provider, ident, now, meta=None):
    claude = provider=="Claude"
    start,user,seen,cwd,records = parse(path,claude) if path.is_file() else (0,0,0,None,[])
    modified,running,killed = meta or (0,False,False)
    if not (start or modified):
        return
    last = max(modified,user,seen if claude else 0,records[-1][0] if records else 0)
    start = start or modified
    model = provider+" · model pending"
    status = "Unknown"
    events, rows = [], []
    task = "Waiting for model report"
    topics = []
    calls = 0
    for i,(t,model,data,final,stopped,topics) in enumerate(records):
        # Antigravity timestamps the step at launch. Idle session metadata records return.
        if i==len(records)-1 and not running and user<=t:
            t = max(t,modified)
        rows.append((t,model,[data[k] for k in FIELDS]))
        calls += data["calls"]
        status = "Stopped" if stopped else "Done" if final else "Quiet"
        task = "Response interrupted" if stopped else "Response delivered" if final else "Model activity"
        if topics:
            task += " · "+", ".join(topics)
        if data["calls"]:
            task = str(data["calls"])+" tool calls · "+", ".join(k for k in sorted(set(TOOLS.values())) if data[k])
        events.append(dict(time=t,model=model,text=task,kind="done" if final else "stopped" if stopped else "tool"))
    pending = not records or user>records[-1][0]
    if running or pending or (claude and status=="Quiet"):
        status = "Active" if now-last<300 and (claude or running) else "Quiet"
        if pending:
            # A follow-up keeps the last reported model until a reply says otherwise.
            if status=="Active":
                task = "Working on a reply" if records else "Waiting for model report"
            else:
                task = "No recent model report"
                if not records:
                    model = provider+" · unreported"
    if killed:
        status = "Stopped"
    if not events or pending:
        events.append(dict(time=last,model=model,text=task,kind="start"))
    return dict(id=ident,provider=provider,parent=None,project=provider+" CLI",role="Assistant",
                name=provider,model=model,status=status,task=task,last=last,started=start,
                activity=task,result=task if status=="Done" else "",files=[],images=0,
                topics=topics,commands=0,calls=calls,events=events[-30:][::-1],_rows=rows,_cwd=cwd)


def gemini(now):
    metadata = {}
    db = AG/"conversation_summaries.db"
    if db.is_file():
        with closing(sqlite3.connect(db.as_uri()+"?mode=ro",uri=True,timeout=.3)) as con:
            for key,last,status,killed in con.execute(
                    "select conversation_id,last_modified_time,status,killed from conversation_summaries"):
                if re.fullmatch("[a-f0-9-]{36}",key):
                    metadata[key]=(epoch(last),status=="CASCADE_RUN_STATUS_RUNNING",bool(killed))
    paths = {p.name:p for p in (AG/"brain").glob("*") if re.fullmatch("[a-f0-9-]{36}",p.name)}
    for key in paths.keys() | metadata.keys():
        path = AG/"brain"/key/".system_generated/logs/transcript.jsonl"
        a = worker(path,"Gemini","agy-"+key,now,metadata.get(key))
        if a:
            yield a


def claude_code(now):
    for path in (CLAUDE/"projects").rglob("*.jsonl"):
        if path.parent.name!="subagents" and path.parent.parent!=CLAUDE/"projects":
            continue
        if not re.fullmatch(r"(?:agent-)?[a-f0-9-]{6,64}",path.stem):
            continue
        a = worker(path,"Claude","claude-"+path.stem,now)
        if a:
            if path.parent.name=="subagents":
                a["parent"]="claude-"+path.parent.parent.name
            yield a


def reconcile(native, jobs, parents, reviews):
    used = set()
    def match(t,model,start=None,active=False):
        def distance(a):
            return max(0 if active else abs(t-a["last"]),abs(start-a["started"]) if start else 0)
        candidates = sorted((distance(a),a["id"],a) for a in native if a["id"] not in used
                            and (a["model"]==model or a["model"].endswith("pending"))
                            and distance(a)<=4)
        if candidates and len(candidates)>1 and candidates[0][0]==candidates[1][0]:
            # Parallel reviews can have identical second-resolution clocks.
            # Keep the native records, without guessing which parent owns which.
            if start:
                return {"ambiguous":True}
            return
        if candidates:
            used.add(candidates[0][1])
            return candidates[0][2]
    extra = []
    for job in jobs:
        a = match(job["last"],job["model"],job["started"],job["status"]=="Active")
        if a and a.get("ambiguous"):
            continue
        if a:
            a.update(project=job["project"],parent=job["parent"],role=job["role"],task=job["task"])
            if a["model"].endswith("pending"):
                a["model"]=job["model"]
        else:
            extra.append(job)
    for parent,t,model in reviews:
        a = match(t,model)
        if a:
            a.update(parent=parent,project=parents[parent]["project"],role="Delegated work")
        elif not any(abs(x["last"]-t)<=5 and x["model"]==model for x in native+extra):
            ident = hashlib.sha256(f"{parent}:{t}:{model}".encode()).hexdigest()[:24]
            extra.append(dict(id="helper-"+ident,provider="Gemini",model=model,parent=parent,
                project=parents[parent]["project"],name="Gemini",role="Delegated work",task="Helper returned",
                status="Done",result="Helper returned",activity="Helper returned",started=t,last=t,
                calls=0,commands=0,images=0,files=[],events=[dict(time=t,kind="done",model=model,text="Helper returned")]))
    for a in extra:
        counts = Counter(finishes=1)
        a["_rows"]=[(a["last"],a["model"],[counts[k] for k in FIELDS])] if a["status"]=="Done" else []
        a["statusOnly"]=True
    return native+extra

