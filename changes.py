"""Send the page only what changed since its last refresh."""
import json
import time


class ChangeFeed:
    def __init__(self, token=None):
        # A new token after a restart makes every open page reload everything once.
        self.token = token or format(time.time_ns(), "x")
        self.version = 0
        self.agents = {}
        self.sections = {}
        self.gone = {}

    def update(self, snapshot):
        """Record a full snapshot. Unchanged records keep their old version."""
        self.version += 1
        current = {}
        for agent in snapshot["agents"]:
            text = json.dumps(agent)
            old = self.agents.get(agent["id"])
            current[agent["id"]] = old if old and old[1] == text else (self.version, text)
        for ident in self.agents.keys() - current.keys():
            self.gone[ident] = self.version
        for ident in current.keys() & self.gone.keys():
            del self.gone[ident]
        self.agents = current
        for key, value in snapshot.items():
            if key in ("agents", "now"):
                continue
            text = json.dumps(value)
            old = self.sections.get(key)
            if not old or old[1] != text:
                self.sections[key] = (self.version, text)
        self.now = snapshot["now"]

    def body(self, since=""):
        """Everything for a new page, otherwise the changes after its last version."""
        token, _, number = since.partition("-")
        known = int(number) if token == self.token and number.isascii() and number.isdigit() else 0
        if known > self.version:
            known = 0
        parts = ['"now":%d' % self.now, '"version":"%s-%d"' % (self.token, self.version),
                 '"partial":' + ("true" if known else "false"),
                 '"agents":[' + ",".join(t for v, t in self.agents.values() if v > known) + "]"]
        if known:
            parts.append('"gone":' + json.dumps([k for k, v in self.gone.items() if v > known]))
        parts += [json.dumps(k) + ":" + t for k, (v, t) in self.sections.items() if v > known]
        return ("{" + ",".join(parts) + "}").encode()
