"""Smoke-test the local dashboard without displaying server data."""
import json
import time
from urllib.request import ProxyHandler, build_opener


def check(ok, label):
    if not ok:
        raise SystemExit("FAIL " + label)


def get(path, mime):
    try:
        with build_opener(ProxyHandler({})).open(
            "http://127.0.0.1:48753" + path, timeout=10
        ) as response:
            check(response.status == 200, path + " status")
            check(response.headers.get_content_type() == mime, path + " type")
            return response.read().decode("utf-8")
    except Exception:
        raise SystemExit("FAIL request " + path) from None


def timestamp(value):
    return type(value) in (int, float) and 0 <= value <= time.time() + 60


def main():
    html = get("/", "text/html").lower()
    check("<html" in html and "<body" in html, "dashboard HTML")
    try:
        data = json.loads(get("/data", "application/json"))
    except ValueError:
        raise SystemExit("FAIL malformed JSON") from None
    check(isinstance(data, dict) and timestamp(data.get("now")), "clock")
    check(abs(data["now"] - time.time()) < 60, "stale clock")
    agents = data.get("agents")
    check(isinstance(agents, list) and agents, "agent list")
    parents = {}
    for agent in agents:
        check(isinstance(agent, dict), "agent object")
        fields = "id project name role task model status activity".split()
        check(all(isinstance(agent.get(k), str) for k in fields), "agent fields")
        key = agent["id"]
        check(key.strip() and key not in parents, "unique ID")
        check("parent" in agent and (agent["parent"] is None or
              isinstance(agent["parent"], str)), "parent ID")
        parents[key] = agent["parent"]
        check(timestamp(agent.get("last")), "last timestamp")
        check(isinstance(agent.get("images"), int) and agent["images"] >= 0, "images")
        check(isinstance(agent.get("events"), list), "events")
        for event in agent["events"]:
            check(isinstance(event, dict) and timestamp(event.get("time"))
                  and isinstance(event.get("text"), str), "event fields")
    for key in parents:
        seen = set()
        while key:
            check(key in parents, "missing parent")
            check(key not in seen, "parent cycle")
            seen.add(key)
            key = parents[key]
    check(all(a["project"].strip() for a in agents), "project")
    print("PASS dashboard, schema, relationships and project")


if __name__ == "__main__":
    main()
