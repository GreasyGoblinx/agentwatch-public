"""Build goal checklists from explicit plans or the objective's own requirements."""
import re

STATES = {"completed": "done", "in_progress": "doing", "pending": "left"}
SENSITIVE = re.compile(r"(?i)\[hidden\]|<[^>]+>|-----BEGIN|\b(?:password|secret|credential|bearer|api[_-]?key)\b")
ACTION = (r"add|build|create|design|develop|deliver|deploy|document|enable|fix|implement|"
          r"integrate|launch|publish|release|report|run|ship|test|update|use|validate|verify|write")


def plan_steps(entries, sanitize):
    """Only accept typed, published plan steps. Ignore explanations and other fields."""
    if not isinstance(entries, list) or not 1 <= len(entries) <= 60:
        return []
    steps = []
    for entry in entries:
        if not isinstance(entry, dict) or not isinstance(entry.get("status"),str) or entry["status"] not in STATES:
            return []
        title = sanitize(entry.get("step"))
        if not title or SENSITIVE.search(title):
            return []
        steps.append(dict(title=title, state=STATES[entry["status"]], evidence="Published plan"))
    return steps


def split_objective(text, sanitize):
    """Use explicit lists and action clauses. Don't invent a schedule for prose."""
    if not isinstance(text, str) or text.startswith("gAAAAA"):
        return []
    text = text[:4000]
    if SENSITIVE.search(text) or "[hidden]" in sanitize(text):
        return []
    rows = re.split(r"(?:\n+|;\s*|(?<!\d)(?<=[.!?])\s+|\s+(?=\d+[.)]\s+))", text)
    titles = []
    for row in rows:
        row = re.sub(r"^\s*(?:[-*•]|\d+[.)])?\s*(?:\[[ xX]\]\s*)?", "", row).strip(" .")
        if not row or row.endswith(":") or re.fullmatch(r"\d+",row):
            continue
        parts = re.split(r"(?i)\bincluding\s+|\brequirements?:\s*|\bmilestones?:\s*", row, maxsplit=1)
        if len(parts)==2:
            # The main clause is the goal heading. Preserve a verification requirement.
            if re.search(r"(?i)\b(?:verify|validate)\b", parts[0]):
                titles.append("Verify the integrated result")
            pieces = re.split(r",\s*(?:and\s+)?|\s+and\s+", parts[1], flags=re.I)
        else:
            pieces = re.split(rf"(?i)(?:,\s*(?:and\s+)?|\s+(?:and|then)\s+)(?=(?:{ACTION})\b)", row)
        for piece in pieces:
            label = sanitize(piece.strip(" ,.-"))
            if label and not SENSITIVE.search(label):
                titles.append(label[:1].upper()+label[1:])
    return list(dict.fromkeys(titles))[:40]


def terms(text):
    words = re.findall(r"[a-z0-9]+", text.lower())
    return {w.rstrip("s") for w in words if len(w)>2 and w not in {
        "the","and","for","with","use","all","this","that","are","from","into","using","new",
        "add","make","build","create","real","verify","report","implement","final","update",
        "silently","result","complete","work","task","goal","finish","done"}}


def related_sentence(words, text):
    for sentence in re.split(r"(?<=[.!?])\s+",text):
        if words.intersection(terms(sentence)):
            return sentence
    return ""


def milestone_list(goal, lead, workers, reports, plan):
    start = goal["started"]
    end = goal["updated"] if goal["status"]=="complete" else float("inf")
    if plan and start <= plan[0] <= end:
        return "Published plan", plan[1]
    notes = [(t,text) for t,text in reports if start<=t<=end]
    related = [w for w in workers if start<=w["started"]<=end]
    steps = []
    for title in goal.get("requirements", []):
        state, evidence = "left", "No confirmation yet"
        words = terms(title)
        if "test" in words:
            words.update(("testing","check","tested","verification"))
        if "staging" in words or "spatial" in words:
            words.update(("depth","placement","3d"))
        if "integrated" in words:
            words.update(("integration","integrate"))
        label = title.lower()
        if goal["status"]=="complete":
            state, evidence = "done", "Goal marked complete"
        elif re.search(r"\bgemini\b", label) and re.search(r"\b(qa|review|reviews)\b", label):
            reviews = [w for w in related if w["provider"]=="Gemini"]
            returned = sum(w["status"]=="Done" for w in reviews)
            if reviews:
                state = "done" if returned==len(reviews) else "doing"
                evidence = f"{returned} of {len(reviews)} reviews returned"
        elif re.match(r"(?:swarm|delegate|parallelize)\b",label) and any(w["provider"]=="Codex" for w in related):
            state,evidence = "done","Assignments recorded"
        else:
            # A related public report is evidence of work, not proof of acceptance.
            for _,text in notes:
                sentence=related_sentence(words,text)
                if sentence:
                    state,evidence = "doing",sentence
                    break
            if state=="left":
                for w in related:
                    if w["provider"]=="Gemini":
                        continue
                    text=w["result"] or w["task"]
                    sentence=related_sentence(words,text)
                    if sentence or words.intersection(terms(w["role"])):
                        state,evidence="doing",sentence or text
                        break
            if len(goal.get("requirements",[]))==1 and state=="left" and lead["status"]=="Active" and notes:
                state,evidence="doing",notes[0][1]
        # Only explicit lead declarations can close or reopen an inferred requirement.
        for _,text in notes if goal["status"]!="complete" else []:
            match=re.search(r"(?i)(?:^|[.;]\s+)(done|completed|verified|in progress|remaining|pending)\s*[-:]\s*"+re.escape(title)+r"(?=$|[.;])",text)
            if match:
                state={"remaining":"left","pending":"left","in progress":"doing"}.get(match[1].lower(),"done")
                evidence=text
                break
        steps.append(dict(title=title,state=state,evidence=evidence))
    return "From goal text", steps

# A lead's published opening note describes the current turn. Later reports can
# narrow its scope or confirm deliveries. Never read the original user prompt.
def inferred_goal(lead, log):
    if not lead["started"] or lead["status"] in ("Stopped","Unknown"):
        return None
    start=lead["started"]
    notes=[(t,text) for t,text in log.reports if t>=start and not SENSITIVE.search(text)]
    plan=log.plan if log.plan and log.plan[0]>=start else None
    opening=log.opening
    if not opening or SENSITIVE.search(opening):
        opening=plan[1][0]["title"] if plan else ""
    if not opening:
        return None
    title=re.split(r"(?<=[.!?])\s+",opening)[0]
    title=re.sub(r"^I(?:[’']ll| will) (?:use the [\w-]+ skill to )?","",title,flags=re.I)
    title=title[:1].upper()+title[1:]
    steps=[]
    if plan:
        steps=plan[1]
    else:
        # Use only affirmative lead statements for delivery evidence. These are
        # reported checkpoints, never a denominator for overall goal completion.
        delivered=[]
        doing=[]
        left=[]
        for t,note in notes:
            for sentence in re.split(r"(?<=[.!?])\s+",note):
                if not 8<=len(sentence)<=165 or not sentence.endswith((".","!")):
                    continue
                if re.search(r"(?i)\b(?:not|failed|didn.t|haven.t|isn.t|hasn.t|couldn.t|but|unless|if|still need)\b",sentence):
                    continue
                state=None
                if re.match(r"(?i)^(?:I.m|we.re|currently|now I.m)\s+\w+ing\b",sentence) and t==notes[0][0] and lead["status"]=="Active":
                    state="doing"
                elif re.match(r"(?i)^(?:next[,:]|remaining[,:]|left to do[,:]|I.ll |we.ll )",sentence) and t==notes[0][0] and lead["status"]!="Done":
                    state="left"
                elif re.search(r"(?i)\b(?:passed|are drawn|is fixed|is ready|are ready|is live|are live|is complete|are complete|was delivered|were delivered|is integrated|are integrated|has shipped|have shipped)\b",sentence) or re.match(r"(?i)^(?:(?:I|we)(?:.ve)? )?(?:added|built|completed|created|fixed|implemented|integrated|verified|saved|shipped|updated)\b",sentence):
                    state="done"
                if not state:
                    continue
                target={"done":delivered,"doing":doing,"left":left}[state]
                if not any(x["title"]==sentence for x in target):
                    target.append(dict(title=sentence,state=state,evidence="Lead report",time=t))
        steps=delivered[:4]+doing[:2]+left[:2]
    result=dict(title=title,started=start,updated=lead["last"],status=lead["status"].lower(),
                source="Published plan" if plan else "Lead reports",inferred=True,milestones=steps)
    if notes:
        result["latest"]=notes[0][1]
    return result


def plan_eta(history, steps, start, now):
    """Forecast only a stable, measured plan with multiple completion observations."""
    if not steps or not any(s["state"]=="doing" for s in steps):
        return None
    names=tuple(s["title"] for s in steps)
    samples=[]
    for t,labels,count in history:
        if t<start or labels!=names or (samples and count<samples[-1][1]):
            samples=[]
        if t>=start and labels==names and (not samples or count>samples[-1][1]):
            samples.append((t,count))
    if len(samples)<3:
        return None
    first,n=samples[0]
    last,m=samples[-1]
    if last-first<30 or m>=len(steps):
        return None
    estimate=last+round((last-first)*(len(steps)-m)/(m-n))
    return estimate if estimate>now else None
