"""Idempotent worker totals. No prompts, transcripts or command strings on disk."""
import json
import sqlite3
from contextlib import closing
from activity import FIELDS, HOURLY, hour_bucket

class Ledger:
    def __init__(self, path):
        self.path = path
        self.saved = None

    def sync(self,agents,names=None):
        names=names or {}
        ids={name:pid for pid,name in names.items() if list(names.values()).count(name)==1}
        self.path.parent.mkdir(parents=True,exist_ok=True)
        current = {}
        for a in agents:
            if a.get("transient"): continue
            meta = {k:a[k] for k in ("id","project","provider","model","last","started","status","totals")}
            meta["hours"]=a.get("hours",{})
            if a["project"] in ids:
                meta["projectId"]=ids[a["project"]]
            if a["provider"]!="Codex":
                meta["topics"] = [x for x in a.get("topics",[])]
            current[a["id"]]=json.dumps(meta,separators=(",",":"))
        with closing(sqlite3.connect(self.path,timeout=.4)) as db:
            if self.saved is None:
                db.execute("create table if not exists workers (id text primary key, data text)")
                self.saved = dict(db.execute("select id,data from workers"))
            changes = [(k,v) for k,v in current.items() if self.saved.get(k)!=v]
            # A native transcript may arrive after its provisional status record.
            merged = [(k,) for k in self.saved.keys()-current.keys()
                      if k.startswith(("gemini-","helper-")) and
                      any(a["id"].startswith("agy-") and a["model"]==old["model"] and
                          (abs(a["last"]-old["last"])<=5 or abs(a["started"]-old["started"])<=4)
                          for old in [json.loads(self.saved[k])] for a in agents)]
            if changes or merged:
                with db:
                    db.executemany("delete from workers where id=?",merged)
                    db.executemany("insert or replace into workers values (?,?)",changes)
                self.saved.update(changes)
                for k, in merged: self.saved.pop(k)
        for k in self.saved.keys()-current.keys():
            a = json.loads(self.saved[k])
            a["project"]=names.get(a.pop("projectId",None),a["project"])
            if a["status"] not in ("Done","Stopped"):
                a["status"]="Unknown"
            label = "Archived session"+"".join(" · "+x for x in a.get("topics",[]))
            agents.append(dict(a,archived=True,events=[],files=[],parent=None,role="Archive",
                 activity=label,name=a["provider"],task=label,result="",images=0,calls=0,commands=0,usage=[]))


def rollup(a,models,now):
    a["usage"]=[]
    a["totals"]={}
    a["hours"]={}
    for t,model,counts in a.pop("_rows",[]):
        hour=hour_bucket(a["hours"],t)
        for i in range(len(HOURLY)):
            hour[i]+=counts[i]
        dest = a["totals"].setdefault(model,[0]*len(FIELDS))
        for i,n in enumerate(counts):
            dest[i]+=n
        if now-86400<t<=now:
            a["usage"].append([t,*counts,models.setdefault(model,len(models))])

