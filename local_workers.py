"""Status-only providers. Never publish model text, tool inputs or studio drafts."""
from collections import Counter
from datetime import datetime
from pathlib import Path
import ctypes
import hashlib
import json
import os
import subprocess
import threading
import time
import re

from activity import FIELDS
from providers import TOPICS, epoch

MUSE = "muse-glimmer-1.5:30b"
CLAUDE = r"claude-(?:opus|sonnet|haiku)-[0-9]+(?:[-.][0-9]+)*"
PHASE = {"draft":"Drafting","critique":"Critique","revise":"Revision","judge":"Evaluation"}


def uid(*parts):
    return hashlib.sha256(str(parts).encode()).hexdigest()[:24]


def record(provider, key, project, model, role, start, end, status, label, parent=None):
    kind = {"Active":"start","Stopped":"stopped","Done":"done"}.get(status,"update")
    counts = Counter(finishes=int(status=="Done"))
    return dict(id=provider.lower()+"-job-"+key,provider=provider,project=project,model=model,
                name=provider,role=role,parent=parent,started=start,last=end,status=status,
                task=role,topics=[role],result=label if kind=="done" else "",activity=label,
                calls=0,commands=0,files=[],images=0,statusOnly=True,
                events=[dict(time=end,model=model,text=label,kind=kind)],
                _rows=[(end,model,[counts[k] for k in FIELDS])] if kind=="done" else [])


def invocation(code,item,t):
    """Read explicit command metadata, never count a mere model mention."""
    out = item.get("aggregated_output") or ""
    rc = item.get("exit_code")
    if type(rc)!=int:
        return
    if (re.search(r"""delegate\.py['"]?\s+(local|auto)\b""",code)
            and re.search(r"(?m)^Local request to muse-glimmer-1\.5:30b\s*$",out[:500])
            and "Gemini request to " not in out[:500]):
        provider,model = "Muse",MUSE
    elif ("--no-session-persistence" in code and "--model" in code
          and re.search(r"(?i)\bclaude(?:\.exe)?\b",code)
          and re.search(r"(?<!\S)(?:-p|--print)\b",code)):
        match = re.search(r"\b"+CLAUDE+r"\b",out[:600],re.I)
        if not match:
            return
        provider,model = "Claude",match[0].lower()
    else:
        return
    duration=item.get("duration") or {}
    seconds=duration.get("secs",0) if isinstance(duration,dict) else 0
    start=t-seconds if type(seconds)==int and 0<=seconds<86400 else t
    topics=[k for k,rx in TOPICS.items() if re.search(rx,out[:4000],re.I)]
    return provider,model,start,t,rc,topics[:2],uid(item.get("id"),t,model)


def helpers(parent,records):
    for provider,model,start,t,rc,topics,key in records:
        role=" · ".join(topics) or "Delegated work"
        label=("Command returned" if rc==0 else "Command failed")+" · "+role
        yield record(provider,uid(parent["id"],key),parent["project"],model,role,
                     start,t,"Stopped" if rc else "Done",label,parent["id"])


def desktop(now,path=None):
    path=path or Path.home()/".claude-server-commander/tool-history.jsonl"
    if not path.is_file():
        return
    model="Claude · unreported"
    labels={"start_process":"Started a process","write_file":"File write",
            "read_file":"File read","read_process_output":"Checked process output"}
    groups={}
    with path.open("rb") as f:
        for line in f:
            try:
                row=json.loads(line)
                t=epoch(row["timestamp"])
                tool=row["toolName"]
                if type(tool)!=str or t>now:
                    continue
            except (ValueError,TypeError,KeyError,AttributeError):
                continue
            day=datetime.fromtimestamp(t).date().isoformat()
            groups.setdefault(day,[]).append((t,tool))
    for day,items in groups.items():
        items.sort()
        t=items[-1][0]
        a=record("Claude",uid(day),"Claude Desktop",model,"Desktop tools",
                 items[0][0],t,"Quiet","Tool history")
        a.update(events=[],statusOnly=False,toolOnly=True,calls=len(items))
        for stamp,tool in items:
            cat="shell" if tool in ("start_process","read_process_output") else "patch" if tool=="write_file" else "other"
            counts=Counter(calls=1)
            counts[cat]=1
            a["_rows"].append((stamp,model,[counts[k] for k in FIELDS]))
            a["events"].append(dict(time=stamp,kind="tool",text=labels.get(tool,"Tool call"),model=model))
        a["activity"]=str(len(items))+" calls · "+a["events"][-1]["text"]
        a["events"]=a["events"][-60:][::-1]
        yield a


def alive(pid):
    if type(pid)!=int or pid<=0 or pid>0xffffffff:
        return False
    if os.name=="nt":
        kernel=ctypes.WinDLL("kernel32")
        kernel.OpenProcess.restype=ctypes.c_void_p
        handle=ctypes.c_void_p(kernel.OpenProcess(0x100000,False,pid))
        if not handle:
            return False
        try:
            return kernel.WaitForSingleObject(handle,0)==258
        finally:
            kernel.CloseHandle(handle)
    try:
        os.kill(pid,0)
        return True
    except OSError:
        return False


def assignments(desc):
    if not desc.startswith(("CPU · ","GPU · ")):
        return []
    return re.findall(r"([a-z0-9-]+) · (draft|critique|revise|judge)\b",desc)


def studio(root,project,now):
    folder=root/".studio"
    if not (folder/"worker.log").is_file() or not (folder/"status.json").is_file():
        return
    # Only the supported local Muse studio format. Never execute workspace code.
    source=root/"muse.py"
    if not source.is_file() or MUSE not in source.read_text(encoding="utf8",errors="replace"):
        return
    live=set()
    try:
        heartbeat=json.loads((folder/"status.json").read_text(encoding="utf-8-sig"))
        if (-3<=now-epoch(heartbeat["time"])<=45 and alive(heartbeat["pid"])
                and not any((folder/k).exists() for k in ("stop","pause"))):
            live=set(assignments(heartbeat["status"]))
    except (ValueError,AttributeError,KeyError,TypeError,OSError):
        pass
    pending={}
    finished=set()
    for name in ("previous.log","worker.log"):
        path=folder/name
        if not path.is_file():
            continue
        with path.open(encoding="utf-8-sig",errors="replace") as stream:
            for line in stream:
                try:
                    t=epoch(line[:19])
                except ValueError:
                    continue
                msg=line[20:].strip()
                if msg.startswith("start "):
                    pending={pair:t for pair in assignments(msg[6:])}
                elif msg.startswith(("yielded ","worker stopped")):
                    pending.clear()
                result=re.fullmatch(r"finished (draft|critique|revise|judge) ([a-z0-9-]+)",msg)
                if not result:
                    continue
                role,key=result.groups()
                if (key,role,t) in finished:
                    continue
                finished.add((key,role,t))
                start=pending.pop((key,role),t)
                yield record("Muse",uid(root,key,role,start),project,MUSE,PHASE[role],start,t,
                             "Done",PHASE[role]+" finished · "+key.replace("-"," ").title())
    for key,role in live:
        start=pending.get((key,role))
        if start:
            yield record("Muse",uid(root,key,role,start),project,MUSE,PHASE[role],start,
                         epoch(heartbeat["time"]),"Active",PHASE[role]+" · "+key.replace("-"," ").title())


def studios(roots,now):
    for path,project in roots.items():
        if path.startswith(("\\\\","//")):
            continue
        yield from studio(Path(path),project,now)



# Desktop has several renderer processes. Only print-mode, transcript-free CLI
# requests qualify. The subprocess returns numeric IDs, start times and model IDs.
_PROBE = r"""
Get-CimInstance Win32_Process -Filter "Name='claude.exe'" | ForEach-Object {
  if ($_.CommandLine -match '--no-session-persistence\b' -and
      $_.CommandLine -match '(?:^|\s)(?:-p|--print)\b' -and
      $_.CommandLine -match '--model[ ="]+(claude-(?:opus|sonnet|haiku)-[0-9.-]+|opus|sonnet|haiku)\b') {
    "$($_.ProcessId) $(([DateTimeOffset]$_.CreationDate).ToUnixTimeSeconds()) $($Matches[1])"
  }
}
"""
_sample=(0,[])
_next=0

def _refresh():
    global _sample
    try:
        result=subprocess.run(["powershell.exe","-NoProfile","-NonInteractive","-Command",_PROBE],
                              capture_output=True,timeout=5,creationflags=subprocess.CREATE_NO_WINDOW)
        if result.returncode==0:
            _sample=(time.time(),result.stdout.decode("ascii","ignore").splitlines())
    except (OSError,subprocess.TimeoutExpired):
        pass


def processes(now):
    global _next
    if os.name!="nt":
        return
    if now>=_next:
        _next=now+8
        threading.Thread(target=_refresh,daemon=True).start()
    stamp,lines=_sample
    if now-stamp>12:
        return
    for line in lines:
        match=re.fullmatch(r"(\d+) (\d+) ("+CLAUDE+r"|opus|sonnet|haiku)",line,re.I)
        if match:
            pid,start,model=match.groups()
            a=record("Claude",uid(pid,start),"Claude CLI",model,"CLI request",int(start),
                     int(stamp),"Active","Running · requested model")
            a["transient"]=True
            yield a
