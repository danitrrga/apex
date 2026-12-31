#!/usr/bin/env python3
"""lib/apex/cards.py (02.4 T1, T3): what a person reads on the cards of a toy part while it is built, when it is built, when it asks and when it fails or stops,
and on those of a plan, a pull request, a finished phase and a finished clean-up.

A toy repository holds the plans, the run files, the workers' reports and, in a config folder of its own, their transcripts. The time of now is given.

Seen red on variants of cards.py:
  an agent at work without a time:                 FAIL: time of a part at work = none, want 12m
  a missing transcript counted as nothing:         FAIL: price of 01.1 with one transcript missing = $4.00, want none
  a second try counted again:                      FAIL: agents of 01.1 = 4, want 3
  the times of two agents side by side added:      FAIL: time of wave 1 = 20m, want 12m
  an open question alone taken as asking:          FAIL: an agent that went on by itself = asking, want working
  a live run taken as stopped:                     FAIL: stop, on a run that lives = a card, want none
  the folder's name as the title of a phase:       FAIL: title = 01-alpha is built, want Alpha is built
  the words of the gate alone as a waiting merge:  FAIL: merge, for #7 with no review yet = a card, want none
  goals that nobody judged counted:                FAIL: finished = 0 of 5 goals are met, want 5 goals
  a change that nobody had to read:                FAIL: merged = #7, read by 0 reviewers, want #7
  the chats of where the command is typed:         FAIL: price of the phase = $4.00, want $10.00
  a chat that cannot be read left out of the sum:  FAIL: price of the phase with one chat unread = $10.00, want none
  only the runs that name the clean-up's folder:   FAIL: pieces = 1, want 2
  only the checks a merge needs:                   FAIL: merge = ('#9 waits for your merge', ..., ['1 check passed'], ...), want [... '2 checks passed' ...]
  a name as it was written:                        FAIL: names of the agents = ['the facts of a `card`, and the price', ...], want ['The facts of a card, and the price', ...]
"""
import datetime
import json
import os
import shutil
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


def plan(folder, tasks, body="", subphase=None, goals=2):
    """`tasks` is [(id, wave, title)]; a title of None is left out of the frontmatter."""
    rows = [dict({"id": i, "part": 1, "type": "feature", "wave": w, "files": [i], "depends_on": [], "tests": [], "size": "small", "ui": True},
                 **({"title": t} if t else {}), **({"subphase": subphase} if subphase else {})) for i, w, t in tasks]
    head = {"size": {"tag": "small", "parts": 1, "agents": 1}, "criteria": [{"id": "C%d" % n, "text": "t", "measure": "m"} for n in range(1, goals + 1)],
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
            helpers.write(os.getcwd(), report.replace(os.sep, "/"), json.dumps({"status": "done", "did": did}))
            os.utime(report, (m(at), m(at)))
        if cost is not None:
            row = {"type": "assistant", "timestamp": datetime.datetime.fromtimestamp(m(1), datetime.timezone.utc).isoformat(),
                   "message": {"id": "m", "model": "claude-opus-5-5", "usage": {"input_tokens": int(cost * 250_000)}}}  # $4 a million
            helpers.write(os.environ["CLAUDE_CONFIG_DIR"], "projects/%s/s.jsonl" % rec["worktree"], json.dumps(row) + "\n")
    path = helpers.write(os.path.join(os.getcwd(), ".git", "apex", "runs"), name + "/state.json", json.dumps(st))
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

# ---- a name from a heading or a title --------------------------------------------------------------------------------------
NAMES = os.path.join(repo, ".apex", "milestones", "v4", "phases", "01-words")
plan(NAMES, [("P1", 1, "the `part` of names")], subphase="01.1-named")
named = os.path.join(NAMES, "01.1-named")
plan(named, [("T1", 1, None), ("T3", 1, "`apex` runs"), ("T2", 2, "the `door` stays")], "### T1: the facts of a `card`, and the price\n")
at_door = worker("T2", 2, released=False, asking=m(29), ask_since=m(27))
run("named-aaa-1", named, [worker("T1", 0, 1), worker("T3", 0, 1), at_door], state="active", relay={"s1": question(at_door[0]["dispatch"])})
facts = card("waves", named)[0]
eq("names of the agents", [a["title"] for w in facts["waves"] for a in w["agents"]], ["The facts of a card, and the price", "Apex runs", "The door stays"])
eq("names of the waves", [w["name"] for w in facts["waves"]], ["The facts of a card, and the price, Apex runs", "The door stays"])
eq("name of the part", facts.get("sub"), "The part of names")
eq("subject of a question", card("ask", named)[0].get("sub"), "The door stays")
own = {"1": {"name": "the `lead` says", "did": "so."}}
eq("the words of the lead stay as given", card("waves", named, words=own)[0]["waves"][0]["name"], "the `lead` says")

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

# The column left shut by a failed repair printed: FAIL: a failed repair on a built part = ('Repair', None, None), want ('Repair', 'What the checks and reviews found.', True)
mended = os.path.join(PHASE, "01.8-mended")
plan(mended, [("T1", 1, "Build it")])
run("mended-aaa-1", mended, [worker("T1", 0, 5), worker("fix-1", 6, line="failed r.json commits=0"), worker("fix-2", 9, 11)])
column = card("built", mended)[0]["waves"][-1]
eq("a failed repair on a built part", (column["label"], column.get("said"), column.get("opens")), ("Repair", "What the checks and reviews found.", True))
eq("its agents keep their marks", [a["state"] for a in column["agents"]], ["failed", "done"])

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

# ---- the cards of a plan, a pull request and an end: the documents in `repo`, the command typed in `code` -------------------------
FAKE_GH = r'''
import json, os, sys
a = sys.argv[1:]
pulls = json.load(open(os.environ["FAKE_GH"]))
if a == ["api", "--method", "POST", "graphql", "--input", "-"]:
    print(json.dumps({"data": {"repository": {"pullRequest": pulls.get(str(json.load(sys.stdin)["variables"]["number"]))}}}))
elif a[:3] == ["api", "--method", "GET"] and len(a) == 4 and a[3].startswith("repos/example/toy/rules/branches/master"):
    print(json.dumps([{"type": "required_status_checks", "parameters": {"required_status_checks": [{"context": "tests"}]}}]))
elif a == ["api", "--method", "GET", "repos/example/toy/branches/master"]:
    print(json.dumps({"name": "master", "protected": False}))
else:
    sys.exit("fake gh: unexpected arguments: %s" % " ".join(a))
'''


def pull(number, state="OPEN", said=None):
    nodes = [{"__typename": "CheckRun", "name": n, "status": "COMPLETED", "conclusion": "SUCCESS", "isRequired": n == "tests"} for n in ("lint", "tests")]
    if said:
        nodes.append({"__typename": "StatusContext", "context": "Review gate", "state": "PENDING", "description": said, "isRequired": False})
    return {"number": number, "state": state, "isDraft": False, "baseRefName": "master", "headRefOid": "head%d" % number, "mergeStateStatus": "CLEAN",
            "autoMergeRequest": None, "labels": {"nodes": []},
            "commits": {"nodes": [{"commit": {"statusCheckRollup": {"contexts": {"totalCount": len(nodes), "pageInfo": {"hasNextPage": False}, "nodes": nodes}}}}]}}


tools = helpers.mkdtemp("apex-card-gh-")
helpers.stub(tools, "gh", FAKE_GH)
os.environ["PATH"] = tools + os.pathsep + os.environ["PATH"]


def github(**pulls):
    """What the fake gh knows from now on: `n7=pull(...)` is the pull request 7."""
    os.environ["FAKE_GH"] = helpers.write(tools, "pulls.json", json.dumps({k[1:]: v for k, v in pulls.items()}))


github(n7=pull(7, said="critical [area:gate]: owner merges"), n9=pull(9, said="critical [area:gate]: review record valid at abc1234; owner merges"))
code = helpers.toy_repo()
helpers.git(code, "remote", "add", "origin", "https://github" + ".com/example/toy.git")
os.chdir(code)
CODE_RUNS = os.path.join(code, ".git", "apex", "runs")


def got(kind, folder, **kw):
    """The facts of a card that has to be one; `{}` and a FAIL with the reason when it is refused."""
    try:
        return card(kind, folder, **kw)[0]
    except (cards.Nothing, cards.NotTrue) as e:
        s.ok("%s = %s" % (kind, e), False)
        return {}


def audit(folder, *rows):
    """`rows` are (minute, detail) of `stage` rows."""
    iso = lambda at: datetime.datetime.fromtimestamp(m(at), datetime.timezone.utc).isoformat()
    helpers.write(folder, "audit.tsv", "".join("\t".join(r) + "\n" for r in [("date", "kind", "sha", "detail", "rc")] + [(iso(at), "stage", "", d, "") for at, d in rows]))


def step(runs, run_name, n, kind, result, **more):
    helpers.write(runs, "%s/%d-%s.json" % (run_name, n, kind), json.dumps(dict({"step": kind, "result": result}, **more)))


def rows(facts):
    return [(p.get("n"), p.get("name"), p.get("line"), len(p.get("strip", []))) for p in facts.get("parts", [])]


FACTORY = os.path.join(repo, ".apex", "milestones", "v3", "phases", "01-factory")
reader, loop, dropped = (os.path.join(FACTORY, n) for n in ("01.1-reader", "01.2-loop", "01.3-dropped"))
plan(FACTORY, [("P1", 1, "The reader of the files")], subphase="01.1-reader", goals=5)
plan(reader, [("T1", 1, "Read"), ("T2", 1, "Check")])
plan(loop, [("T3", 1, "Run")])
plan(dropped, [("T4", 1, "Never")])
audit(dropped, (0, "cancelled not wanted"))

facts = got("plan", FACTORY)
eq("plan", (facts.get("title"), facts.get("sub"), facts.get("nums"), facts.get("mark")), ("The plan is ready", "Factory", ["2 parts", "3 tasks"], "waits"))
eq("its parts", rows(facts), [("1", "The reader of the files", "2 tasks", 1), ("2", "Loop", "1 task", 1)])
eq("every agent of a plan is still to come", {b["state"] for p in facts.get("parts", []) for r in p["strip"] for b in r}, {"todo"})
facts = got("plan", ALPHA)
eq("plan without subphases", (facts.get("nums"), facts.get("parts")), (["1 task"], None))

# a pull request
GATE = os.path.join(repo, ".apex", "milestones", "v3", "phases", "02-gate")
plan(GATE, [("T1", 1, "Guard")])
seat = lambda unit, **kw: worker(unit, 20, 21, "reviewed r.json looked_at=1", **kw)
run("gate-close-aaa-1", GATE, [seat("r1"), seat("r1-review", agent="antigravity", model="gemini-3-pro"), seat("r1-sec"),
                               seat("r2-recheck")], args={"from": "close"})
found = [{"id": "r1-F%d" % n, "severity": "medium"} for n in (1, 2, 3)]
step(CODE_RUNS, "gate-close-aaa-1", 1, "findings", {"items": found, "routes": {"r1-F1": "fix", "r1-F2": "fix", "r1-F3": "dismissed"}})
step(CODE_RUNS, "gate-close-aaa-1", 2, "integrate", {"ok": True}, args={"findings": ["r1-F1", "r1-F2"]})
def no_card(what, kind, number):
    try:
        card(kind, GATE, pr=number)
        s.ok("%s = a card, want none" % what, False)
    except cards.NotTrue:
        s.ok(what, True)


no_card("merge, for #7 with no review yet", "merge", 7)
no_card("merged, on an open pull request", "merged", 9)
no_card("merged, with no pull request", "merged", None)
no_card("merged, on a number GitHub does not know", "merged", 4)
github(n7=pull(7, "MERGED"), n9=pull(9, said="critical [area:gate]: review record valid at abc1234; owner merges"))
no_card("merge, on a merged pull request", "merge", 7)
facts = got("merged", GATE, pr=7)
eq("merged by two reviewers", (facts.get("title"), facts.get("sub"), facts.get("nums")), ("Gate is merged", "#7, read by two reviewers and Gemini", ["2 of 3 findings repaired"]))
facts = got("merged", loop, pr=7)
eq("merged", facts.get("sub"), "#7")  # nobody had to read this change
eq("its title and findings", (facts.get("title"), facts.get("nums")), ("01.2 is merged", None))
facts = got("merge", reader, pr=9)
eq("merge", (facts.get("title"), facts.get("sub"), facts.get("nums"), facts.get("ticks"), facts.get("mark")),
   ("#9 waits for your merge", "The reader of the files", ["2 checks passed"], {"count": 2, "tone": "plain"}, "waits"))

# a finished phase: one part was built here, one where the documents are, and the closing run is there too
refused("finished, on a phase that is not closed", "finished", FACTORY, cards.NotTrue)
audit(FACTORY, (-60, "executing"), (100, "closed PR https://github.com/example/toy/pull/9"))
audit(reader, (50, "closed PR https://github.com/example/toy/pull/7 filed: x"))
audit(loop, (60, "closed commit abc1234"))
run("reader-aaa-1", reader, [worker("T1", 0, 5, cost=1), worker("T2", 0, 4, cost=1)])
os.chdir(repo)
run("loop-aaa-1", loop, [worker("T3", 10, 16, cost=1)])
run("factory-close-aaa-1", FACTORY, [worker("r1", 20, 22, "reviewed r.json looked_at=1", cost=1)], args={"from": "close"})
os.chdir(code)
# the reports of the documents' runs were written under `repo`, where their relative worktrees are
for name in os.listdir(repo):
    if name.startswith("wt") and not os.path.exists(os.path.join(code, name)):
        shutil.copytree(os.path.join(repo, name), os.path.join(code, name))
judged = [{"id": "C%d" % n, "met": "no" if n == 5 else "yes", "evidence": "e"} for n in range(1, 6)]
step(RUNS, "factory-close-aaa-1", 1, "findings", {"criteria": judged})


def chat(home, sid, cost=None):
    """A chat bound to the phase in the Apex folder of `home`; without `cost` it has no transcript."""
    helpers.write(home, ".git/apex/sessions/%s.json" % sid, json.dumps({"phase_dir": ".apex/milestones/v3/phases/01-factory"}))
    if cost is not None:
        row = {"type": "assistant", "timestamp": datetime.datetime.fromtimestamp(m(1), datetime.timezone.utc).isoformat(),
               "message": {"id": "m", "model": "claude-opus-5-5", "usage": {"input_tokens": int(cost * 250_000)}}}
        helpers.write(os.environ["CLAUDE_CONFIG_DIR"], "projects/lead/%s.jsonl" % sid, json.dumps(row) + "\n")


chat(code, "typing", cost=0)  # a chat of the repository where the command is typed says nothing of the lead's
facts = got("finished", FACTORY)
eq("price of the phase with no chat bound to it", facts.get("price"), None)
chat(repo, "lead", cost=6)
facts = got("finished", FACTORY)
eq("finished", (facts.get("title"), facts.get("sub"), facts.get("nums")), ("Factory is finished", "4 of 5 goals are met", ["4 agents", "13m"]))
eq("price of the phase", facts.get("price"), "$10.00")
eq("its parts", rows(facts), [("1", "The reader of the files", "#7  $2.00", 1), ("2", "Loop", "$1.00", 1)])
chat(repo, "gone")
eq("price of the phase with one chat unread", got("finished", FACTORY).get("price"), None)
os.remove(os.path.join(repo, ".git", "apex", "sessions", "gone.json"))
step(RUNS, "factory-close-aaa-1", 1, "findings", {"criteria": [dict(c, met="yes") for c in judged]})
eq("all goals met", got("finished", FACTORY).get("sub"), "All 5 goals are met")
os.remove(os.path.join(RUNS, "factory-close-aaa-1", "1-findings.json"))
eq("finished", got("finished", FACTORY).get("sub"), "5 goals")  # nobody judged them
# the repairs and reviews of the parts count once beside those of the phase's close, and those of a cancelled part not at all
# The parts loaded again with the phase's close printed: FAIL: agents of a phase with repairs = ['10 agents'], want ['7 agents', '13m']
run("reader-bbb-1", reader, [worker("fix-1", 1, 2)])
run("loop-bbb-1", loop, [worker("r1", 11, 12, "reviewed r.json looked_at=1")])
run("dropped-aaa-1", dropped, [worker("fix-1", 1, line="failed r.json commits=0")])
run("factory-close-bbb-1", FACTORY, [worker("fix-1", 20, 21)], args={"from": "close"}, started=m(20))
eq("agents of a phase with repairs", got("finished", FACTORY).get("nums"), ["7 agents", "13m"])
plan(os.path.join(FACTORY, "01.4-unbuilt"), [("T5", 1, "Later")])
facts = got("finished", FACTORY)
eq("a part with no run here", (facts.get("price"), facts.get("nums"), rows(facts)[-1:]), (None, None, [("4", "Unbuilt", None, 0)]))

# a finished clean-up: one run names its folder, the other a temporary one and is known by its branch
HEAL = os.path.join(repo, ".apex", "milestones", "v2", "heal", "07-clean-up")
status = "# Status: 07-clean-up\n%s\nDone.\nPull requests: 611, 612, example/other#71\n"
helpers.write(HEAL, "status.md", status % "Open")
run("pin-aaa-1", os.path.join(HEAL, "01-pin"), [], branch="apex/v2-heal-07-01-pin")
run("theirs-ddd-1", os.path.join(helpers.mkdtemp("apex-card-tmp-"), "05-theirs"), [], branch="apex/v2-heal-07-05-theirs")  # a heal of the same number of another repository
os.chdir(repo)
run("ask-bbb-1", os.path.join(helpers.mkdtemp("apex-card-tmp-"), "09-consent"), [], branch="apex/v2-heal-07-09-consent")
run("other-ccc-1", os.path.join(helpers.mkdtemp("apex-card-tmp-"), "03-else"), [], branch="apex/v2-heal-070-03-else")
os.chdir(code)
refused("heal, while it is open", "heal", HEAL, cards.NotTrue)
helpers.write(HEAL, "status.md", status % ("Closed: %04d-01-01" % 2000))
facts = got("heal", HEAL)
eq("pieces", (facts.get("ticks") or {}).get("count"), 2)
eq("heal", (facts.get("title"), facts.get("sub"), facts.get("nums"), facts.get("ticks")),
   ("The clean-up is finished", "Heal 07", ["2 pieces", "3 repairs"], {"count": 2, "tone": "good"}))
helpers.write(HEAL, "status.md", "# Status: 07-clean-up\nClosed: %04d-01-01\n" % 2000)
eq("a clean-up with no line of pull requests", got("heal", HEAL).get("nums"), ["2 pieces"])
os.chdir(repo)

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
