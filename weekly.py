"""Weekly account usage. One real reading per provider per minute, for seven days."""
from contextlib import closing
import sqlite3

WEEK = 7*86400
PROVIDERS = ("Codex","Gemini","Claude")


def forecast(name, rows, source, now):
    """Use a contiguous trailing hour in one reset window. Never price tokens."""
    w = source.get("windows",{}).get("10080")
    if not w:
        return {}
    end=source["at"]
    if source.get("failed") or now-end>(600 if name=="Codex" else 900):
        return {"state":"stale"}
    if w["used"]>=100:
        return {"state":"empty"}
    if not w.get("reset"):
        return {"state":"unknown"}
    start=prev=end
    base=w["used"]
    for t,used,reset in reversed(rows):
        if t>=end:
            continue
        if (end-t>3600 or prev-t>1500 or not reset or abs(reset-w["reset"])>60
                or used>base+(1 if name=="Codex" else 0)):
            break
        prev=t
        if used<=base:
            start,base=t,used
    span=end-start
    if span<600:
        return {"state":"learning","span":span}
    rate=(w["used"]-base)*3600/span
    result={"rate":round(rate,4),"span":span}
    if not rate:
        return dict(result,state="flat")
    eta=end+round((100-w["used"])*3600/rate)
    if eta<=now:
        return dict(result,state="due")
    if eta>=w["reset"]:
        return dict(result,state="reset")
    return dict(result,state="burn",exhaust=eta)


class Weekly:
    def __init__(self,path):
        self.path=path
        self.points=None
        self.dirty={}
        self.cutoff=0

    def record(self,name,t,used,reset):
        key=(name,t//60)
        point=(t,used,reset)
        old=self.dirty.get(key) or (self.points or {}).get(key)
        if old is None or (t>=old[0] and point!=old):
            self.dirty[key]=point

    def save(self,now):
        if self.points is not None and not self.dirty and now<self.cutoff:
            return
        self.path.parent.mkdir(exist_ok=True,parents=True)
        with closing(sqlite3.connect(self.path,timeout=.3)) as db:
            if self.points is None:
                db.execute("CREATE TABLE IF NOT EXISTS readings(provider TEXT,minute INTEGER,at INTEGER,used REAL,reset INTEGER,PRIMARY KEY(provider,minute))")
                self.points={(p,m):(t,u,r) for p,m,t,u,r in db.execute("SELECT * FROM readings")}
            with db:
                if self.dirty:
                    db.executemany("""INSERT INTO readings VALUES (?,?,?,?,?)
                        ON CONFLICT(provider,minute) DO UPDATE SET at=excluded.at,used=excluded.used,reset=excluded.reset
                        WHERE excluded.at>=readings.at""", [(*k,*v) for k,v in self.dirty.items()])
                if now>=self.cutoff:
                    db.execute("DELETE FROM readings WHERE at<?",(now-WEEK,))
            for key,row in self.dirty.items():
                if key not in self.points or self.points[key][0]<=row[0]:
                    self.points[key]=row
            self.dirty.clear()
            if now>=self.cutoff:
                self.points={k:v for k,v in self.points.items() if v[0]>=now-WEEK}
                self.cutoff=now+3600

    def snapshot(self,now,codex,external):
        sources={"Codex":codex,**external}
        for name in PROVIDERS:
            source=sources.get(name,{})
            w=source.get("windows",{}).get("10080")
            if w:
                self.record(name,source["at"],w["used"],w.get("reset"))
        self.save(now)
        series={name:[] for name in PROVIDERS}
        for (name,_),point in self.points.items():
            if name in series and now-WEEK<=point[0]<=now:
                series[name].append(point)
        result={}
        for name,rows in series.items():
            rows.sort()
            result[name]=dict(samples=rows,**forecast(name,rows,sources.get(name,{}),now))
        return result
