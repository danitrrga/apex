#!/usr/bin/env python3
"""lib/apex/cards.py (02.4 T1): what a person reads on the cards of a toy part while it is built, when it is built, when it asks and when it fails or stops.

A toy repository holds the plans, the run files, the workers' reports and, in a config folder of its own, their transcripts. The time of now is given.

Seen red on variants of cards.py:
  an agent at work without a time:                 FAIL: time of a part at work = none, want 12m
  a missing transcript counted as nothing:         FAIL: price of 01.1 with one transcript missing = $4.00, want none
  a second try counted again:                      FAIL: agents of 01.1 = 4, want 3
  the times of two agents side by side added:      FAIL: time of wave 1 = 20m, want 12m
  an open question alone taken as asking:          FAIL: an agent that went on by itself = asking, want working
  a live run taken as stopped:                     FAIL: stop, on a run that lives = a card, want none
  the folder's name as the title of a phase:       FAIL: title = 01-alpha is built, want Alpha is built
"""
import datetime
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import helpers  # noqa: E402
sys.path.insert(0, os.path.join(helpers.ROOT, "lib"))
from apex import cards  # noqa: E402

s = helpers.Suite()
T0 = 1_000_000.0
QUESTION = "Which of the two secret words do you want?"
KEYS = {"kind", "mark", "title", "sub", "nums", "price", "waves", "strip", "parts", "ticks"}
WAVE_KEYS = {"label", "name", "said", "time", "price", "opens", "fold", "agents"}
AGENT_KEYS = {"role", "state", "title", "did", "time", "commits", "price"}
ROLES, STATES = {"build", "review", "fix"}, {"done", "working", "asking", "failed", "stopped", "todo"}


def eq(what, got, want):
    s.ok("%s = %s, want %s" % (what, "none" if got is None else got, "none" if want is None else want), got == want)


def m(minutes):
    return T0 + 60 * minutes


repo = helpers.toy_repo()
os.environ.update(helpers.GIT_ENV)
os.environ["CLAUDE_CONFIG_DIR"] = helpers.mkdtemp("apex-card-claude-")
os.chdir(repo)
PHASE = os.path.join(repo, ".apex", "milestones", "v1", "phases", "01-base")
ALPHA = os.path.join(repo, ".apex", "milestones", "v2", "phases", "01-alpha")
RUNS = os.path.join(repo, ".git", "apex", "runs")


def plan(folder, tasks, body="", subphase=None):
    """`tasks` is [(id, wave, title)]; a title of None is left out of the frontmatter."""
    rows = [dict({"id": i, "part": 1, "type": "feature", "wave": w, "files": [i], "depends_on": [], "tests": [], "size": "small", "ui": True},
                 **({"title": t} if t else {}), **({"subphase": subphase} if subphase else {})) for i, w, t in tasks]
    head = {"size": {"tag": "small", "parts": 1, "agents": 1}, "criteria": [{"id": "C%d" % n, "text": "t", "measure": "m"} for n in (1, 2)],
            "tasks": rows, "not_built": [], "later": []}
    helpers.write(folder, "plan.md", "---\n%s\n---\n\n%s" % (json.dumps(head), body))


made = []


def worker(unit, began, ended=None, line="done r.json commits=1", cost=None, did=None, agent="claude", released=True, attempt=1, **more):
    """A record of state.json, with its report (written at minute `ended`) and a transcript of `cost` dollars. The worktree is a short relative name: under the toy
    repository the folder key of a full path doubled it, over the length Windows takes."""
    made.append(unit)
    wt = "wt%d" % len(made)
    rec = dict({"unit": unit, "worktree": wt, "dispatch": "d%d" % len(made), "released": released, "line": line if released else None, "started": m(began),
                "agent": agent, "model": "opus", "attempt": attempt}, **more)
    return rec, ended, did, cost


def run(name, part, workers, state="done", ended=30, **more):
    st = dict({"run": name, "part_dir": part, "started": T0, "state": state, "pid": os.getpid(), "args": {}, "workers": {}}, **more)
    for rec, at, did, cost in workers:
        st["workers"]["%s/%d" % (rec["unit"], rec["attempt"])] = rec
        if at is not None:
            report = os.path.join(rec["worktree"], ".apex-agent", name, rec["unit"], "report.json")
            helpers.write(repo, report.replace(os.sep, "/"), json.dumps({"status": "done", "did": did}))
            os.utime(report, (m(at), m(at)))
        if cost is not None:
            row = {"type": "assistant", "timestamp": datetime.datetime.fromtimestamp(m(1), datetime.timezone.utc).isoformat(),
                   "message": {"id": "m", "model": "claude-opus-5-5", "usage": {"input_tokens": int(cost * 250_000)}}}  # $4 a million
            helpers.write(os.environ["CLAUDE_CONFIG_DIR"], "projects/%s/s.jsonl" % rec["worktree"], json.dumps(row) + "\n")
    path = helpers.write(RUNS, name + "/state.json", json.dumps(st))
    os.utime(path, (m(ended), m(ended)))


def card(kind, folder, now=30, **kw):
    return cards.card(kind, folder, m(now), **kw)


def refused(what, kind, folder, error, now=30):
    try:
        card(kind, folder, now)
    except error:
        return s.ok(what, True)
    except (cards.Nothing, cards.NotTrue) as e:
        return s.ok("%s: %r, want %s" % (what, e, error.__name__), False)
    s.ok("%s = a card, want none" % what, False)


plan(PHASE, [("P1", 1, "The first steps")], subphase="01.1-first")

# ---- a part that is built ---------------------------------------------------------------------------------------------
first = os.path.join(PHASE, "01.1-first")
plan(first, [("T1", 1, "The ground"), ("T2", 1, None), ("T3", 2, None)], "### T2: The door\n\n```\n### T3: not a heading\n```\n")
run("first-aaa-1", first, [
    worker("T1", 0, line="failed r.json commits=0", cost=1),
    worker("T1", 0, 12, "done r.json commits=4", cost=1, did="The folder   is there.\nWith checks.", attempt=2),
    worker("T2", 2, 10, cost=2, did=["not a text"]),
    worker("T3", 13, 18, cost=1, did="x" * 200),
])
facts, about, missing = card("built", first)
eq("title", facts["title"], "01.1 is built")
eq("sub", facts.get("sub"), "The first steps")
eq("agents of 01.1", sum(len(w["agents"]) for w in facts["waves"]), 3)
eq("nums", facts["nums"], ["3 agents", "17m"])
eq("price of 01.1", facts.get("price"), "$5.00")
one, two = facts["waves"]
eq("time of wave 1", one.get("time"), "12m")
eq("price of wave 1", one.get("price"), "$4.00")
eq("name of a wave with two tasks", one["name"], "The ground, The door")
eq("its sentence", one.get("said"), None)
eq("wave 1", (one["label"], one.get("opens")), ("Wave 1", True))
eq("the first agent", one["agents"][0], {"role": "build", "state": "done", "title": "The ground", "did": "The folder is there. With checks.",
                                         "time": "12m", "commits": "4 commits", "price": "$2.00"})
eq("an agent whose report has no sentence", one["agents"][1], {"role": "build", "state": "done", "title": "The door", "time": "8m", "commits": "1 commit", "price": "$2.00"})
eq("name of a wave with one task", two["name"], "T3")
eq("its sentence, cut", two.get("said"), "x" * 160)
eq("the words still needed", missing, ["wave 1 needs a name and a sentence. Its tasks: The ground: The folder is there. With checks. | The door"])
words = {"1": {"name": "The floor", "did": "A place for the new code."}}
facts, about2, missing = card("built", first, words=words)
eq("the words of the lead", (facts["waves"][0]["name"], facts["waves"][0]["said"], missing), ("The floor", "A place for the new code.", []))
s.ok("words make another card", about != about2)
refused("waves, when all are done", "waves", first, cards.Nothing)
facts = card("look", first)[0]
eq("look", (facts["title"], facts["mark"], facts["nums"], facts["price"]), ("01.1 is ready to look at", "waits", ["3 agents", "17m"], "$5.00"))
eq("its strip", [[b["state"] for b in row] for row in facts["strip"]], [["done", "done"], ["done"]])
os.remove(os.path.join(os.environ["CLAUDE_CONFIG_DIR"], "projects", "wt%d" % len(made), "s.jsonl"))
facts = card("built", first)[0]
eq("price of 01.1 with one transcript missing", facts.get("price"), None)
eq("price of the wave that has all of them", facts["waves"][0].get("price"), "$4.00")

# ---- a part at work ---------------------------------------------------------------------------------------------------
work = os.path.join(PHASE, "01.2-at-work")
plan(work, [("T1", 1, "Read"), ("T4", 1, "Other"), ("T2", 2, "Write"), ("T3", 3, "Prove")])
run("work-aaa-1", work, [worker("T1", 0, 4, cost=1), worker("T4", 0, 3, agent="codex"), worker("T2", 4, released=False)], state="active")
facts = card("waves", work, now=12)[0]
eq("title", facts["title"], "01.2, one of three waves done")
eq("sub of a part the phase's plan does not name", facts.get("sub"), "At work")
eq("agents that have begun", facts["nums"][0], "3 agents")
eq("time of a part at work", (facts["nums"] + [None])[1], "12m")
eq("price with an agent at work that has no transcript yet", facts.get("price"), None)
eq("price of the wave with another program in it", facts["waves"][0].get("price"), "$1.00")
eq("what the waves say", [(w.get("said"), w.get("opens")) for w in facts["waves"][1:]], [("At work now.", None), ("Still to come.", None)])
eq("an agent still to come", facts["waves"][2]["agents"], [{"role": "build", "state": "todo", "title": "Prove"}])
refused("built, on a run that did not end", "built", work, cards.NotTrue)
refused("fail, on a run that lives", "fail", work, cards.NotTrue)
refused("stop, on a run that lives", "stop", work, cards.NotTrue)
refused("ask, with no question", "ask", work, cards.NotTrue)
run("work-aaa-1", work, [worker("T1", 0, released=False)], state="active")
refused("waves, with none done", "waves", work, cards.Nothing)

# ---- a question -------------------------------------------------------------------------------------------------------
ask = os.path.join(PHASE, "01.3-asking")
plan(ask, [("T1", 1, "Answer it"), ("T2", 1, "Went on"), ("T3", 1, "Was told")])


def question(dispatch, answer=None):
    return {"question": "q-" + dispatch, "dispatch": dispatch, "unit": "T", "text": QUESTION, "answer": answer}


asking = worker("T1", 0, released=False, asking=m(29), ask_since=m(27))
went_on = worker("T2", 0, released=False, asking=None)
told = worker("T3", 0, released=False, asking=m(29))
relay = {"s1": question(asking[0]["dispatch"]), "s2": question(went_on[0]["dispatch"]), "s3": question(told[0]["dispatch"], "a1")}
run("ask-aaa-1", ask, [asking, went_on, told], state="active", relay=relay)
facts, about, _ = card("ask", ask)
states = [b["state"] for b in facts["strip"][0]]
eq("an agent that went on by itself", states[1], "working")
eq("an agent that was answered", states[2], "working")
eq("ask", (facts["title"], facts["sub"], facts["nums"], facts["mark"], facts.get("price")),
   ("01.3 has a question", "Answer it, the others go on", ["3m"], "waits", None))
s.ok("no text of a question is in the card", QUESTION not in json.dumps([facts, about]) and "secret" not in json.dumps([facts, about]))
s.ok("about names the open question alone", "s1" in about and "s2" not in about and "s3" not in about, about)
eq("a question of under a minute", card("ask", ask, now=27.5)[0].get("nums"), None)

# ---- a part that does not get finished ---------------------------------------------------------------------------------
fail = os.path.join(PHASE, "01.4-red")
plan(fail, [("T1", 1, "Build it")])
repairs = [worker("T1", 0, 5), worker("fix-1", 6, 8), worker("fix-2", 9, 11), worker("fix-3", 12, line="failed r.json commits=0")]


def stopped_for(why, conflict=None, state="needs-owner"):
    run("red-aaa-1", fail, repairs, state=state, ended=18, result={"status": state, "why": why})
    helpers.write(RUNS, "red-aaa-1/3-integrate.json", json.dumps({"step": "integrate", "result": {"ok": False, "conflict": conflict}}))
    return card("fail", fail)[0]


facts = stopped_for("mechanical limit exhausted (3/3), a merge conflict or a red check or gate: " + QUESTION)
eq("fail", (facts["title"], facts.get("sub"), facts["nums"], facts["mark"]), ("01.4 needs you", "The checks are still red after three repairs", ["12m"], "failed"))
eq("its strip", [[(b["role"], b["state"]) for b in row] for row in facts["strip"]], [[("build", "done")], [("fix", "done"), ("fix", "done"), ("fix", "failed")]])
eq("sub after a conflict", stopped_for("mechanical limit exhausted (3/3)", conflict={"branch": "b", "files": ["f"]}).get("sub"), None)
eq("sub with the rounds used up", stopped_for("rounds exhausted (2/2): " + QUESTION, state="failed").get("sub"), "Its repairs are used up")
facts = stopped_for(QUESTION)
eq("sub of any other ending", facts.get("sub"), None)
s.ok("no other text of a run goes on a card", "secret" not in json.dumps(facts), json.dumps(facts))
refused("built, on a run that failed", "built", fail, cards.NotTrue)

# ---- a run that stopped -----------------------------------------------------------------------------------------------
stop = os.path.join(PHASE, "01.5-cut")
plan(stop, [("T1", 1, "First"), ("T2", 2, "Second")])
run("cut-aaa-1", stop, [worker("T1", 0, 5), worker("T2", 6, released=False)], state="active", branch="apex/v1-01-base", ended=9)  # its branch's lock is free
facts, about, _ = card("stop", stop)
eq("stop", (facts["title"], facts.get("sub"), facts["nums"], facts["mark"]), ("The run stopped", None, ["21m"], "failed"))
eq("its strip", [[b["state"] for b in row] for row in facts["strip"]], [["done"], ["stopped"]])
eq("stop at a usage limit", card("stop", stop, limit=True)[0]["sub"], "Usage limit")
os.utime(os.path.join(RUNS, "cut-aaa-1", "state.json"), (m(10), m(10)))
s.ok("a run that was cut again makes another card", card("stop", stop)[1] != about)

# ---- repairs, many waves and long times --------------------------------------------------------------------------------
many = os.path.join(PHASE, "01.6-many")
plan(many, [("T%d" % n, n, "Wave %d" % n) for n in range(1, 9)] + [("T9%d" % n, 5, "Side %d" % n) for n in range(6)])
crowd = [worker("T%d" % n, n, n + 1, cost=1) for n in range(1, 9)] + [worker("T9%d" % n, 5, 6, cost=1) for n in range(5)]
crowd.append(worker("T95", 5, line="failed r.json commits=0", cost=1))
run("many-aaa-1", many, crowd, state="failed", result={"status": "failed", "why": ""})
run("many-bbb-1", many, [worker("fix", 20, 21, cost=1, did="The check is green."), worker("resolve-1", 22, 23, cost=1)],
    args={"fix": {"brief": "b"}, "done": ["T95"]}, started=m(19), ended=60 * 50)
facts = card("built", many, now=60 * 60)[0]
cols = facts["waves"]
eq("columns", [c["name"] for c in cols], ["Waves 1 to 4", "Wave 5, Side 0, Side 1, Side 2, Side 3, Side 4, Side 5", "Wave 6", "Wave 7", "Wave 8", "Two repairs"])
eq("the folded column", (cols[0]["said"], cols[0]["fold"], len(cols[0]["agents"])), ("Four agents. A click shows them.", [1, 1, 1, 1], 4))
eq("the repairs", (cols[-1]["label"], cols[-1]["said"], [a["title"] for a in cols[-1]["agents"]]),
   ("Repair", "What the checks and reviews found.", ["After the first review", "A conflict between two branches"]))
eq("a task the newest run found done", cols[1]["agents"][-1]["state"], "done")
eq("a failed agent without a report hides the time", (cols[1].get("time"), facts["nums"]), (None, ["16 agents"]))
run("many-aaa-1", many, crowd, state="failed", result={"status": "failed", "why": ""})
run("many-bbb-1", many, [], state="failed", args={"done": []}, started=m(19))
rows = card("fail", many)[0]["strip"]
eq("the strip, the last six waves and five blocks each", [len(r) for r in rows], [1, 1, 5, 1, 1, 1])
eq("a failed agent is always in its five blocks", [b["state"] for b in rows[2]], ["done", "done", "done", "done", "failed"])
long = os.path.join(PHASE, "01.7-long")
plan(long, [("T1", 1, "Slow")])
run("long-aaa-1", long, [worker("T1", 0, 60 * 52 + 5)])
eq("a time of more than 48 hours", card("built", long)[0]["nums"][1], "2d 4h")

# ---- a phase without subphases, and what is refused --------------------------------------------------------------------
plan(ALPHA, [("T1", 1, "Only")])
run("alpha-aaa-1", ALPHA, [worker("T1", 0, 1, did="It works.")])
run("alpha-close-aaa-1", ALPHA, [worker("fix-1", 2, 3)], args={"from": "close"})
facts = card("built", ALPHA)[0]
eq("title", facts["title"], "Alpha is built")
eq("sub of a phase without subphases", facts.get("sub"), None)
eq("a run of a close is left out", [w["label"] for w in facts["waves"]], ["Wave 1"])
refused("a part with no run", "built", os.path.join(PHASE, "01.9-none"), cards.NotTrue)
eq("the kinds", sorted(cards.KINDS), sorted(["waves", "built", "merged", "finished", "heal", "plan", "ask", "look", "merge", "fail", "stop"]))
for kind in ("merged", "merge", "finished", "heal", "plan"):
    refused("%s, not there yet" % kind, kind, ALPHA, cards.NotTrue)

# ---- the samples: the facts of the 16 states of the settled page -------------------------------------------------------
with open(os.path.join(helpers.ROOT, "tests", "card_samples.json"), encoding="utf-8") as f:
    samples = json.load(f)
eq("the states", sorted(samples), sorted(["waves", "built", "built-open", "merged", "finished", "heal", "plan", "ask", "look", "merge", "fail", "stop", "many",
                                          "long", "built-light", "ask-light"]))
for name, data in samples.items():
    waves = data.get("waves", [])
    blocks = [b for row in data.get("strip", []) + [r for p in data.get("parts", []) for r in p["strip"]] for b in row]
    agents = [a for w in waves for a in w["agents"]]
    s.ok("sample %s has the shape of the facts" % name,
         {"kind", "title"} <= set(data) <= KEYS and data["kind"] in cards.KINDS and all(set(w) <= WAVE_KEYS for w in waves)
         and all(set(a) <= AGENT_KEYS for a in agents) and all(a["role"] in ROLES and a["state"] in STATES for a in agents + blocks))

s.done()
