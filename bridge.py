"""Optional one-way Agent Watch feed. No incoming network listeners."""
import http.client
import json
import os
from pathlib import Path
import re
import socket
import subprocess
import sys
import threading
import time


class Peer:
    def __init__(self):
        self.rows = {}
        self.metadata = {}
        self.lock = threading.Lock()

    def update(self, packet):
        with self.lock:
            if not packet["partial"]:
                self.rows.clear()
                self.metadata.clear()
            for key in packet.get("gone", []):
                self.rows.pop(key, None)
            for row in packet["agents"]:
                self.rows[row["id"]] = row
            self.metadata.update({k:v for k,v in packet.items() if k not in ("agents","gone")})

    def combine(self, data):
        with self.lock:
            meta = self.metadata.copy()
            rows = list(self.rows.values())
        for row in data["agents"]:
            row["machine"] = "Mac"
        data["peerOnline"] = False
        if abs(data["now"] - meta.get("now", 0)) > 20 or meta.get("usageFields") != list(data["usageFields"]):
            return data
        models = data["usageModels"]
        indices = []
        for name in meta["usageModels"]:
            if name not in models:
                models.append(name)
            indices.append(models.index(name))
        for row in rows:
            copy = dict(row, machine="PC", id="pc:"+row["id"],
                        parent="pc:"+row["parent"] if row.get("parent") else None)
            copy["usage"] = [[*u[:-1], indices[u[-1]]] for u in row.get("usage", [])]
            data["agents"].append(copy)
        data["gameTitles"] = {**meta.get("gameTitles",{}), **data["gameTitles"]}
        data["issues"].extend("PC "+issue for issue in meta.get("issues",[]))
        data["peerOnline"] = True
        # Select a single account sample per provider. Never add quotas together.
        for name in ("Codex","Claude","Gemini"):
            key = "allowance" if name=="Codex" else "providerLimits"
            local, remote = data[key], meta.get(key,{})
            if name!="Codex":
                local, remote = local.get(name,{}), remote.get(name,{})
            if remote.get("windows") and remote.get("at",0)>local.get("at",0):
                if name=="Codex":
                    data[key] = remote
                else:
                    data[key][name] = remote
                data["weekly"][name] = meta.get("weekly",{}).get(name,{})
        return data

    def listen(self):
        path = channel()
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        if path.is_socket():
            path.unlink()
        with socket.socket(socket.AF_UNIX) as sock:
            sock.bind(str(path))
            path.chmod(0o600)
            sock.listen(1)
            while True:
                client,_ = sock.accept()
                try:
                    with client, client.makefile("rb") as stream:
                        client.settimeout(45)
                        for line in stream:
                            self.update(json.loads(line))
                except (OSError, ValueError, KeyError, TypeError):
                    pass


def channel():
    return Path.home()/".agentwatch"/"feed.sock"


def receive():
    with socket.socket(socket.AF_UNIX) as client:
        client.connect(str(channel()))
        for line in sys.stdin.buffer:
            client.sendall(line)


def send(host, remote_command):
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]*",host):
        raise ValueError("Use an SSH host alias")
    while True:
        proc = subprocess.Popen(["ssh","-T","-C","-o","BatchMode=yes","-o","StrictHostKeyChecking=yes",
                                 "-o","ServerAliveInterval=15","-o","ServerAliveCountMax=2",
                                 host,remote_command],stdin=subprocess.PIPE,
                                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
        version = ""
        try:
            while proc.poll() is None:
                conn = http.client.HTTPConnection("127.0.0.1",48753,timeout=120)
                try:
                    conn.request("GET","/data?since="+version)
                    res = conn.getresponse()
                    if res.status!=200:
                        break
                    packet = res.read()
                finally:
                    conn.close()
                version = json.loads(packet)["version"]
                proc.stdin.write(packet+b"\n")
                proc.stdin.flush()
                time.sleep(2)
        except (OSError,http.client.HTTPException,ValueError,KeyError):
            pass
        finally:
            proc.terminate()
            proc.wait()
        time.sleep(10)


if __name__=="__main__":
    if sys.argv[1:]==["receive"]:
        receive()
    elif len(sys.argv)==4 and sys.argv[1]=="send":
        send(*sys.argv[2:])
    else:
        raise SystemExit("Expected receive or send HOST RECEIVER_COMMAND")
