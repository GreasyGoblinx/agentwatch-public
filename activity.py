"""Count recorded Codex events by second. No prompts or tool arguments retained."""
import time
import re

FIELDS = ("input", "cached", "output", "calls", "commands", "finishes", "errors", "edits", "images", "samples")


TOOL_FIELDS = ("shell", "patch", "visual", "research", "team", "browser", "other")
COMMAND_FIELDS = ("checks", "builds", "writes", "git", "reads", "network", "delegations", "misc")
FIELDS += TOOL_FIELDS + COMMAND_FIELDS

# One primary category per command. Ignore quoted multiline task bodies.
_COMMAND_RULES = [(key,re.compile(pattern,re.I)) for key,pattern in [
    ("delegations", r"\bdelegate\.py\b"),
    ("checks", r"\b(pytest|unittest|vitest|jest|ctest|playwright test|npm (?:run )?test|cargo test|go test|(?:test[\w.-]*|verify|check)\.(?:js|py|ps1|sh))\b"),
    ("builds", r"\b(build(?:\.bat|\.ps1|\.sh)?|cmake|msbuild|make|ninja|tsc|compileall|gcc|g\+\+|clang|dotnet publish)\b"),
    ("git", r"\bgit(?:\.exe)?\s+[\w-]+"),
    ("writes", r"\b(set-content|add-content|out-file|write_text|write_bytes|writeFileSync|copy-item|move-item|new-item|mkdir|touch|tee)\b"),
    ("network", r"\b(invoke-restmethod|invoke-webrequest|curl|wget|urlopen|requests\.get)\b"),
    ("reads", r"\b(get-content|get-childitem|get-item|select-string|test-path|get-process|rg|grep|ls|cat|head|tail|find|read_text|readFileSync)\b")
]]

def command_group(text):
    return next((key for key,rule in _COMMAND_RULES if rule.search(text[:4096])), "misc")

def tool_group(name):
    if name in {"exec_command","shell","shell_command","write_stdin"}: return "shell"
    if name == "apply_patch": return "patch"
    if name in {"image_gen__imagegen","view_image"}: return "visual"
    if name in {"web__run","web_search"}: return "research"
    if name in {"spawn_agent","followup_task","send_message","wait_agent","list_agents","update_plan","interrupt_agent"}: return "team"
    if "cua_repl" in name: return "browser"
    return "other"


# Store only the first six public counters for historical project comparisons.
HOURLY = FIELDS[:6]


def hour_bucket(hours, t):
    # Offset at the event preserves distinct hours at a daylight-saving fold.
    offset = time.localtime(t).tm_gmtoff
    start = t - (t + offset) % 3600
    return hours.setdefault(start, [0]*len(HOURLY))


class Meter:
    def __init__(self):
        self.buckets = {}
        self.lifetime = {}
        self.hours = {}
        self.model = None
        self.previous = None
        self.cutoff = int(time.time()) - 86400

    def record(self, t, **values):
        label = self.model or "Unreported"
        total = self.lifetime.setdefault(label, [0]*len(FIELDS))
        for key, value in values.items():
            total[FIELDS.index(key)] += value
        hour = hour_bucket(self.hours,t)
        for key,value in values.items():
            if key in HOURLY:
                hour[HOURLY.index(key)] += value
        if t <= self.cutoff:
            return
        bucket = self.buckets.setdefault((t,self.model), [0]*len(FIELDS))
        for key, value in values.items():
            bucket[FIELDS.index(key)] += value

    def tokens(self, t, info):
        if not isinstance(info, dict):
            return
        total = info.get("total_token_usage")
        last = info.get("last_token_usage")
        if not isinstance(total, dict):
            return
        keys = ("input_tokens", "cached_input_tokens", "output_tokens")
        current = tuple(total.get(k, 0) for k in keys)
        if not all(type(n) is int and n >= 0 for n in current) or current == self.previous:
            return
        # The first snapshot may include pre-fork usage. Only count the last request.
        if self.previous is None or any(x < y for x,y in zip(current,self.previous)):
            delta = tuple(last.get(k,0) for k in keys) if isinstance(last,dict) else None
        else:
            delta = tuple(x-y for x,y in zip(current,self.previous))
        self.previous = current
        if not delta or not all(type(n) is int and n >= 0 for n in delta):
            return
        incoming, cached, outgoing = delta
        self.record(t,input=incoming,cached=min(incoming,cached),output=outgoing,samples=1)

    def snapshot(self, now, models=None):
        self.cutoff=now-86400
        rows=[]
        for key,values in list(self.buckets.items()):
            t,model=key
            if t<=self.cutoff:
                del self.buckets[key]
            elif t<=now:
                row=[t,*values]
                if models is not None:
                    label=model or "Unreported"
                    row.append(models.setdefault(label,len(models)))
                rows.append(row)
        return rows


class Allowance:
    """Only retain numeric Codex window readings from the last 24 hours."""
    def __init__(self):
        self.history = {}

    def observe(self, t, limits):
        if not isinstance(limits, dict) or limits.get("limit_id") not in (None, "codex"):
            return
        windows = {}
        for key in ("primary", "secondary"):
            w = limits.get(key)
            if not isinstance(w, dict):
                continue
            length, used, reset = (w.get(k) for k in ("window_minutes","used_percent","resets_at"))
            if (length in (300,10080) and type(used) in (int,float) and 0 <= used <= 100
                    and type(reset) is int and t < reset <= t + length*60 + 120):
                windows[int(length)] = (used,reset)
        if windows:
            self.history[t] = windows

    def snapshot(self, now):
        self.history = {t:w for t,w in self.history.items() if now-86400 < t <= now}
        if not self.history:
            return {}
        end = max(self.history)
        result = {"at":end, "windows":{}}
        for length,(used,reset) in self.history[end].items():
            if now >= reset:
                continue
            data = {"used":used,"reset":reset}
            result["windows"][str(length)] = data
            if now-end > 600 or used >= 100:
                continue
            start = end
            base = used
            for t in sorted((t for t in self.history if end-3600 <= t < end),reverse=True):
                reading = self.history[t].get(length)
                if not reading or abs(reading[1]-reset)>60 or reading[0] > base+1:
                    break
                # Concurrent turns can report adjacent rounded percentages out of order.
                if reading[0] <= base:
                    start,base = t,reading[0]
            if end-start >= 1200 and used-base >= 2:
                rate = (used-base)*3600/(end-start)
                finish = end+round((100-used)*3600/rate)
                if finish > now:
                    data.update(rate=round(rate,2),span=end-start,exhaust=finish if finish<reset else None)
        return result
