"""Read subscription limits with installed CLIs. Export numeric fields only."""
from datetime import datetime
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import threading
import time


INTERVAL = 600


def window(used, reset, now):
    if type(used) not in (int,float) or not 0 <= used <= 100:
        return None
    if reset:
        if not isinstance(reset,str):
            return None
        try:
            reset=int(datetime.fromisoformat(reset.replace("Z","+00:00")).timestamp())
        except (ValueError,OverflowError,OSError):
            return None
        if reset<=now:
            return None
    return {"used":round(used,2),"reset":reset or None}


def gemini_limits(data,now):
    # Antigravity's separate Claude/GPT allocation is not Claude Pro usage.
    windows={}
    for group in data["command"]["data"]["groups"]:
        if group["name"].casefold() not in ("gemini models","gemini"):
            continue
        for bucket in group["buckets"]:
            key={"weekly":"10080","5h":"300"}.get(bucket.get("window"))
            fraction=bucket.get("remaining_fraction")
            if key and type(fraction) in (int,float) and 0<=fraction<=1:
                reading=window(100*(1-fraction),bucket.get("reset_time"),now)
                if reading:
                    windows[key]=reading
    return {"at":now,"windows":windows}


def claude_limits(data,now):
    cached=data.get("cachedUsageUtilization") or {}
    account=(data.get("oauthAccount") or {}).get("accountUuid")
    if not account or cached.get("accountUuid")!=account:
        return {}
    at=cached["fetchedAtMs"]//1000
    if not now-86400<at<=now+5:
        return {}
    windows={}
    for field,key in (("seven_day","10080"),("five_hour","300")):
        value=cached["utilization"].get(field) or {}
        used=value.get("utilization_precise")
        reading=window(value.get("utilization") if used is None else used,value.get("resets_at"),now)
        if reading:
            windows[key]=reading
    return {"at":int(at),"windows":windows}


def run_usage(name,args):
    suffix=".exe" if os.name=="nt" else ""
    binary=Path.home()/".local"/"bin"/(name+suffix)
    if not binary.is_file():
        binary=shutil.which(name+suffix)
    if not binary or Path(binary).resolve().parent==Path.cwd().resolve():
        raise FileNotFoundError
    with tempfile.TemporaryDirectory(prefix="aw-quota-") as cwd:
        result=subprocess.run([str(binary),*args],cwd=cwd,stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
                              timeout=25,check=True,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    return json.loads(result.stdout)


def read_gemini():
    return gemini_limits(run_usage("agy",["usage","--json"]),int(time.time()))


def read_claude():
    config=os.getenv("CLAUDE_CONFIG_DIR")
    path=Path(config)/".claude.json" if config else Path.home()/".claude.json"
    def cached():
        if not path.is_file():
            return {}
        return claude_limits(json.loads(path.read_text(encoding="utf-8-sig")),int(time.time()))
    data=cached()
    if "10080" not in data.get("windows",{}) or time.time()-data["at"]>=INTERVAL:
        # The built-in slash command refreshes Claude's own account cache.
        # No user prompt, tools, project directory, or persistent conversation.
        result=run_usage("claude",["-p","--no-session-persistence","--tools","",
                                   "--strict-mcp-config","--output-format","json","/usage"])
        if result.get("is_error") or result.get("num_turns")!=0:
            return data
        data=cached()
    return data


class ProviderLimits:
    def __init__(self):
        self.next_check=0
        self.latest={}

    def refresh(self):
        for name,read in (("Gemini",read_gemini),("Claude",read_claude)):
            try:
                result=read()
            except (OSError,subprocess.SubprocessError,TypeError,KeyError,AttributeError,ValueError,OverflowError):
                result=dict(self.latest.get(name,{}),failed=True)
            self.latest[name]=result

    def snapshot(self,now):
        # Called under the dashboard lock. Never hold it while waiting for a CLI.
        if now>=self.next_check:
            self.next_check=now+INTERVAL
            threading.Thread(target=self.refresh,daemon=True).start()
        out={}
        for name in ("Gemini","Claude"):
            data=self.latest.get(name,{"pending":True})
            windows={key:w for key,w in data.get("windows",{}).items()
                     if (not w["reset"] or w["reset"]>now) and now-data["at"]<86400}
            out[name]=dict(data,windows=windows)
        return out
