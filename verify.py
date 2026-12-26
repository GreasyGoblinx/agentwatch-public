"""Agent Watch live smoke checks. No response contents are printed."""
import http.client
import json
import time


def require(condition, label):
    if not condition:
        raise SystemExit("FAIL " + label)


def request(path, mime=None, origin=None):
    connection = http.client.HTTPConnection("127.0.0.1", 48753, timeout=15)
    try:
        connection.request("GET", path, headers={"Origin": origin} if origin else {})
        response = connection.getresponse()
        if mime is None:
            require(response.status in {400, 403, 404}, "expected request refusal")
            return
        require(response.status == 200, path + " HTTP status")
        require(response.headers.get_content_type() == mime, path + " content type")
        body = response.read()
        require(body, path + " body")
        return json.loads(body) if mime == "application/json" else body
    except (OSError, http.client.HTTPException, ValueError):
        raise SystemExit("FAIL local service unavailable or invalid response") from None
    finally:
        connection.close()


def main():
    require(b"<script" in request("/", "text/html").lower(), "dashboard script")
    png = request("/crew.png", "image/png")
    require(png.startswith(b"\x89PNG\r\n\x1a\n") and
            png.endswith(b"IEND\xaeB`\x82"), "portrait atlas")
    for photo in ("reine", "abisko", "lapland", "river", "fjord", "mirror", "lofoten",
                  "peaks", "valley", "forest", "summit", "cast"):
        jpg = request("/" + photo + ".jpg", "image/jpeg")
        require(jpg.startswith(bytes.fromhex("ffd8")), "photograph")
    request("/unknown.jpg")
    request("/../invalid-fixture.png")
    request("/data", origin="https://example.invalid")
    data = request("/data", "application/json")
    require(isinstance(data, dict) and type(data.get("now")) in (int, float) and
            abs(time.time() - data["now"]) < 30, "fresh dashboard clock")
    for font in ("SchibstedGrotesk","SpaceGrotesk"):
        require(request("/"+font+".ttf","font/ttf")[:4]==bytes.fromhex("00010000"),"local typeface")
    request("/data?since=unknown-0", "application/json")
    require(isinstance(data.get("allowance"),dict),"Codex limits")
    for key,w in data["allowance"].get("windows",{}).items():
        require(key in ("300","10080") and 0<=w["used"]<=100 and w["reset"]>data["now"],"limit window")
    agents = data.get("agents")
    require(isinstance(agents, list) and agents, "agent list")
    models=data["usageModels"]
    fields=data["usageFields"]
    require(isinstance(models,list) and all(isinstance(m,str) for m in models),"model labels")
    for agent in agents:
        for row in agent.get("usage",[]):
            require(len(row)==len(fields)+2 and 0<=row[-1]<len(models),"model bucket")
            require(sum(row[-16:-9])==row[fields.index("calls")+1],"tool category totals")
            require(sum(row[-9:-1])==row[fields.index("commands")+1],"command category totals")
        require(isinstance(agent, dict) and
                type(agent.get("started")) in (int, float) and
                isinstance(agent.get("result"), str) and
                isinstance(agent.get("files"), list) and
                all(type(agent.get(k)) is int and agent[k] >= 0
                    for k in ("commands", "calls")), "agent summary")
        require(isinstance(agent.get("events"), list) and
                all(isinstance(e, dict) and isinstance(e.get("kind"), str) and e["kind"]
                    for e in agent["events"]), "event categories")
    print("PASS portraits, dashboard, agent summaries, request limits and clock")


if __name__ == "__main__":
    main()
