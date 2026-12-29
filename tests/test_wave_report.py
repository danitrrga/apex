#!/usr/bin/env python3
r"""`apex wave report` (09.5 T51): lib/apex/execute/report.py, lib/apex/commands/wave.py, lib/apex/routes.py.

One command judges an executor's report (a task's, a fixer's, a resolver's) and says what comes next: `merge` its branch,
`relaunch` it once (with the rejection note), `retry` (spend a round with `apex wave fix`, start a new attempt with `last`),
`owner` or `stop`. It decides what execute.js decides at d348f8d (readExec, outsideProblem, waveScope, setupRecord and the
branching of job()), so every case below ends as the scenario of tests/test_execute_workflow.py named in its comment ends there:
status and reason recorded first. A miss is counted from the run's own files (`<n>-report.json`), never from the session's words.

Builds a toy repo (tests/test_wave_prepare.py `Scene`: a linked worktree on `phase`, the part's plan in `.apex/`) and, for each
fake executor, a linked worktree on `worktree-agent-<unit>` born from `phase` that holds its commits and its
`.apex-agent/<run>/<unit>/report.json`, and asks the command through `bin/apex`. Nothing here reads the real HOME or configuration.

Seen red before the code existed (python3 tests/test_wave_report.py: `wave report` was no verb, `apex wave` read it as the summary's
first word and exited 2 with its usage):
  FAIL: a good report: exit: got 2, want 0
  FAIL: a good report: stdout is JSON: got <not JSON: ''>, want an object

"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import helpers  # noqa: E402
import test_wave_prepare as wp  # noqa: E402
from test_wave_prepare import runner  # noqa: E402

ROOT = helpers.ROOT
sys.path.insert(0, os.path.join(ROOT, "lib"))
from apex.execute import facts, integrate, orca, report  # noqa: E402

s = helpers.Suite()
RUN = "01-alpha-abc1234-1"
IDENT = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}
TASKS = [wp.task("T1", 1, ["src/a.py"]), wp.task("T2", 1, ["src/b.py"]), wp.task("T3", 2, ["src/c.py"]), wp.task("T4", 2, ["src/d.py"])]


def J(r):
    try:
        v = json.loads(r.stdout)
    except ValueError:
        return None
    return v if isinstance(v, dict) else None


def item(where="src/z.py:7", size="small", what="z drops the last row", fix="read to the end"):
    return {"where": where, "what": what, "fix": fix, "size": size}


class World:
    """A toy repo with the part's plan (T1, T2 in wave 1; T3, T4 in wave 2), and the executors' worktrees."""

    def __init__(self, tasks=None, protected=None, checks=("true",)):
        project = {"checks": list(checks)}
        if protected:
            project["protected_paths"] = protected
        self.S = wp.Scene(tasks=tasks if tasks is not None else TASKS, config={"project": project})
        self.dirs = {}

    def agent(self, unit, changes=None):
        """A worktree on `worktree-agent-<unit>` from `phase`, one commit for `changes` ({path: text, or None to delete}); its branch."""
        branch = "worktree-agent-" + unit
        wt = os.path.join(helpers.mkdtemp("apex-agent-"), unit)
        helpers.git(self.S.repo, "worktree", "add", "-q", "-b", branch, wt, "phase")
        self.dirs[unit] = os.path.realpath(wt)
        for rel, text in (changes or {}).items():
            if text is None:
                os.remove(os.path.join(wt, rel))
            else:
                helpers.write(wt, rel, text)
        if changes:
            helpers.git(wt, "add", "-A")
            helpers.git(wt, "commit", "-q", "-m", "work\n\nApex-Task: 01-alpha/%s\nApex-Run: %s" % (unit, RUN))
        return branch

    def orphan(self, name):
        """A branch git has that shares no history with `phase`: `HEAD...<it>` cannot be diffed (a real git failure, not a missing branch)."""
        sha = helpers.git(self.S.repo, "commit-tree", helpers.git(self.S.repo, "rev-parse", "HEAD^{tree}").strip(), "-m", "orphan").strip()
        helpers.git(self.S.repo, "branch", name, sha)
        return name

    def record(self, unit, branch=None, base=None, run=RUN):
        """The run's state.json as `wave run` leaves it: the unit's worker, its worktree entry with `branch`, and `args.base`."""
        st = {"workers": {unit + "/1": {"unit": unit, "worktree": self.dir(unit), "attempt": 1}}, "worktrees": [{"path": self.dir(unit), "branch": branch, "unit": unit}],
              "args": {"base": base}}
        helpers.write(os.path.join(self.S.repo, ".git", "apex", "runs", run), "state.json", json.dumps(st))

    def dir(self, unit):
        return self.dirs.setdefault(unit, helpers.mkdtemp("apex-report-"))

    def write(self, unit, status="done", run=RUN, branch=None, **fields):
        rep = {"status": status, "branch": branch if branch is not None else "worktree-agent-" + unit, "worktree": self.dir(unit), "head": "abc",
               "commits": 2, "outside": [], "could_not_run": []}
        rep.update(fields)
        return helpers.write(os.path.join(self.dir(unit), ".apex-agent", run, unit), "report.json", json.dumps(rep))

    def line(self, unit, status="done", run=RUN):
        return "%s %s commits=2" % (status, os.path.join(self.dir(unit), ".apex-agent", run, unit, "report.json"))

    def say(self, R, unit, line, run=RUN):
        r = R(self.S.cwd, "wave", "report", "--part-dir", self.S.part, "--run", run, "--unit", unit, "--line", line, env=dict(self.S.env, **IDENT))
        return r, J(r) or {}

    def judge(self, R, unit, status="done", run=RUN, **fields):
        """Write the unit's report and judge it: (result, what it printed)."""
        self.write(unit, status, run, **fields)
        return self.say(R, unit, self.line(unit, status, run), run)

    def files(self, run=RUN):
        d = os.path.join(self.S.repo, ".git", "apex", "runs", run)
        return sorted(os.listdir(d)) if os.path.isdir(d) else []


def nxt(S, label, v, want):
    """The case's check on `next`: the label names what is expected, and says what came instead."""
    return S.ok("%s -> next %s" % (label, v.get("next")), v.get("next") == want, "want next %r, got %r (%s)" % (want, v.get("next"), json.dumps(v)[:200]))


# ---------------------------------------------------------------------------------------------------- a good report

def case_good(R, S):
    """test_execute_workflow.py check_green: every executor `done`, its branch goes to integrate (status done)."""
    W = World()
    br = W.agent("T1", {"src/a.py": "a2\n"})
    r, v = W.judge(R, "T1", branch=br)
    S.eq("a good report: exit", (r.returncode, r.stderr.strip()[:200]), (0, ""))
    S.ok("a good report: stdout is JSON", bool(v), "got <not JSON: %r>, want an object" % r.stdout[:80])
    nxt(S, "a good report merges its branch", v, "merge")
    S.eq("a good report: the branch, no note, nothing to quote", (v.get("branch"), v.get("note"), v.get("last"), v.get("why")), (br, "", None, ""))
    S.eq("a good report: the call is one file of the run", W.files(), ["1-report.json"])
    try:
        rec = json.load(open(os.path.join(W.S.repo, ".git", "apex", "runs", RUN, "1-report.json"), encoding="utf-8"))
    except OSError:
        rec = {}
    S.eq("a good report: the file keeps the step, the arguments and the result", (rec.get("step"), rec.get("exit"), (rec.get("args") or {}).get("unit"), (rec.get("result") or {}).get("next")),
         ("report", 0, "T1", "merge"))
    # a fixer and a resolver (no task of the plan) have no scope: their diff is not read, but the branch they name must be one git has
    for unit in ("fix-1", "resolve-1", "T3-alone"):
        r, v = W.judge(R, unit, branch=W.agent("x-" + unit, {"src/a.py": unit + "\n"}))
        nxt(S, "a fixer or resolver report (%s) is judged with no scope" % unit, v, "merge")
    W2 = World(tasks=[wp.task("T1", 1, ["src/a.py"])])
    r, v = W2.judge(R, "T1", branch=W2.agent("T1", {"src/a.py": "a2\n"}))
    nxt(S, "a wave of one task is merged", v, "merge")
    S.eq("a wave of one task claims nothing (no sibling to keep a file from)", v.get("claimed"), [])
    # a report with no `outside` is read as none
    path = W.write("T2", run="r-absent", branch=W.agent("T2"))
    rep = json.load(open(path, encoding="utf-8"))
    del rep["outside"]
    helpers.write(os.path.dirname(path), "report.json", json.dumps(rep))
    r, v = W.say(R, "T2", W.line("T2", run="r-absent"), run="r-absent")
    nxt(S, "an absent `outside` is none", v, "merge")


# ---------------------------------------------------------------------------------------------------- a miss

MISS_LABELS = ["a line that is not a report", "an empty reply", "a report that is not there", "a report in the run folder under .git, where agents no longer write",
               "the report of another unit", "a path that climbs out of a scratch folder"]
# a report that was read and is broken is not a miss: it is rejected with the reason, so the worker that wrote it can rewrite it (`run.repair`); the word the note names
BROKEN = {"a report that is not JSON": "not JSON", "a report that is a list": "JSON object", "a report that is JSON null": "JSON object",
          "a status that differs from the line": "`status`", "a `done` with no branch": "`branch`", "a `done` whose branch git does not have": "`branch`",
          "a `question` with no question": "`question`"}


def miss_line(W, label, run):
    """The reply line of the report that is not one, `label` saying how, written for `run`; T1 is the unit."""
    folder = os.path.join(W.dir("T1"), ".apex-agent", run, "T1")
    if label == "a line that is not a report":
        return "I finished the work"
    if label == "an empty reply":
        return ""
    if label == "a report that is not there":
        return "done /elsewhere/T1.json commits=2"
    if label.startswith("a report in the run folder"):
        return "done %s/.git/apex/runs/%s/reports/T1.json commits=2" % (W.S.repo, run)
    if label == "the report of another unit":
        return "done %s commits=2" % W.write("T2", run=run)
    if label.startswith("a path that climbs"):
        # the report is there, at the end of a path that goes through a folder and back: only the `..` makes it a miss
        os.makedirs(os.path.join(W.dir("T1"), "x"), exist_ok=True)
        W.write("T1", run=run)
        return "done %s/x/../.apex-agent/%s/T1/report.json commits=2" % (W.dir("T1"), run)
    if label == "a report that is not JSON":
        helpers.write(folder, "report.json", "{not json")
    elif label == "a report that is a list":
        helpers.write(folder, "report.json", "[1]")
    elif label == "a report that is JSON null":
        helpers.write(folder, "report.json", "null")
    elif label == "a `done` whose branch git does not have":
        W.write("T1", "done", run=run, branch="no-such-branch")
    elif label == "a status that differs from the line":
        W.write("T1", "failed", run=run, reason="x")
        return W.line("T1", "done", run)
    elif label == "a `done` with no branch":
        W.write("T1", "done", run=run, branch="")
    else:
        W.write("T1", "question", run=run)
        return W.line("T1", "question", run)
    return "done %s commits=2" % os.path.join(folder, "report.json")


def case_misses(R, S):
    """check_executor_misses: a null, an empty string, a line that is no report, a report that is not there, one under .git, the report of
    another unit and a path that climbs out of its folder: each is relaunched once with no round spent, and a second miss of the same
    launch is a gap: status failed, reason `executor did not return: T1`."""
    W = World()
    r, v = W.say(R, "T1", "I finished the work", run="r-first")
    nxt(S, "an unreadable first report relaunches the executor", v, "relaunch")
    for i, label in enumerate(MISS_LABELS + list(BROKEN)):
        broken = label in BROKEN
        run = "r-m%d" % i
        line = miss_line(W, label, run)
        r, v = W.say(R, "T1", line, run=run)
        nxt(S, "an unreadable first report (%s) relaunches the executor" % label, v, "relaunch")
        if broken:
            S.ok("a broken report (%s): the note says the report was rejected and names `%s`" % (label, BROKEN[label]),
                 v.get("note", "").startswith("\nYour last report was rejected") and BROKEN[label] in v.get("note", "") and v.get("rejected") and not v.get("branch"), repr(v))
            r, v = W.say(R, "T1", line, run=run)
            nxt(S, "a second broken report (%s) stops the run" % label, v, "stop")
            S.ok("a second broken report (%s): the reason is the rejection, not `did not return`" % label,
                 v.get("why", "").startswith("executor T1 returned a report that was rejected: ") and BROKEN[label] in v.get("why", ""), repr(v.get("why")))
            continue
        S.eq("a miss (%s): no note, no branch, exit 0" % label, (v.get("note"), v.get("branch"), r.returncode), ("", None, 0))
        r, v = W.say(R, "T1", line, run=run)
        nxt(S, "a second miss (%s) stops the run" % label, v, "stop")
        S.eq("a second miss (%s): the reason names the task" % label, v.get("why"), "executor did not return: T1")
    # the count is per unit: a miss of T2 is not the second miss of T1
    r, v1 = W.say(R, "T1", "nothing", run="r-units")
    r, v2 = W.say(R, "T2", "nothing", run="r-units")
    S.eq("a miss is counted per unit", (v1.get("next"), v2.get("next")), ("relaunch", "relaunch"))
    # and per launch: a miss, a failed attempt (a round, a new worktree), a miss again is a first miss
    run = "r-launch"
    steps = []
    steps.append(W.say(R, "T1", "nothing", run=run)[1].get("next"))
    steps.append(W.judge(R, "T1", "failed", run=run, reason="boom")[1].get("next"))
    steps.append(W.say(R, "T1", "nothing", run=run)[1].get("next"))
    steps.append(W.say(R, "T1", "nothing", run=run)[1].get("next"))
    S.eq("a miss after a new attempt is a first miss again (relaunch, retry, relaunch, stop)", steps, ["relaunch", "retry", "relaunch", "stop"])
    # a miss and then a good report: merge, and nothing is left against the next launch
    run = "r-recover"
    br = W.agent("T4")
    steps = [W.say(R, "T4", "nothing", run=run)[1].get("next"), W.judge(R, "T4", run=run, branch=br)[1].get("next")]
    S.eq("a miss, then a good report: relaunch, merge", steps, ["relaunch", "merge"])


# ---------------------------------------------------------------------------------------------------- outside

def case_outside(R, S):
    """An `outside` item has one shape, but a finished task is not dropped for a typo in a side note (heal 16, cause 1: 15 events, ~233 min): a `done` report whose
    only problem is its `outside` list is kept and merged, each bad item recorded as unreadable in the dict shape `facts._keyed` and `integrate._kept` read, with
    the item's own words, so the owner sees it in the part report. The retry of a report that is broken in any other way is the rejection in `case_misses`.
    Seen red before the fix (every case but the accepted ones):
      FAIL: a malformed `outside` (no fix) is kept and merged -> next relaunch: want next 'merge', got 'relaunch' ...
    and, while an item had an `issue`:
      FAIL: outside (an item of each size) is carried as written: got [{... 'z drops the last row [unreadable outside item 1: missing field `issue`]' ..."""
    W = World()
    for u in ("T1", "T2", "T3", "T4"):
        W.agent(u)
    bad = {"no fix": ({k: v for k, v in item().items() if k != "fix"}, "fix"), "a size that is neither": (item(size="medium"), "size"),
           "no line in where": (item(where="src/z.py"), "where"), "an empty what": (item(what=" "), "what"),
           "the old issue field": (dict(item(), issue="DTC-5"), "issue"), "not an object": ("src/z.py:7", "object"), "an unknown field": (dict(item(), extra=1), "extra")}
    for i, (label, (it, word)) in enumerate(bad.items()):
        r, v = W.judge(R, "T1", run="r-o%d" % i, outside=[it])
        nxt(S, "a malformed `outside` (%s) is kept and merged" % label, v, "merge")
        got = v.get("outside") or []
        S.eq("outside shape (%s): the branch is merged, no note, the report is not rejected" % label, (v.get("branch"), v.get("note"), v.get("rejected")), ("worktree-agent-T1", "", None))
        S.eq("outside shape (%s): one record" % label, len(got), 1)
        if len(got) != 1:
            continue
        o = got[0]
        S.eq("outside shape (%s): the record has the keys `facts` and `integrate` read" % label, sorted(o), ["fix", "what", "where"])
        own = it["what"] if isinstance(it, dict) and isinstance(it.get("what"), str) and it["what"].strip() else it if isinstance(it, str) else json.dumps(it)
        S.ok("outside shape (%s): the record starts with the item's own text, then says it is unreadable and why (`%s`)" % (label, word),
             o["what"].startswith(own) and "unreadable" in o["what"][len(own):] and word in o["what"][len(own):], repr(o["what"]))
        S.ok("outside shape (%s): the fix names the task" % label, "T1" in o["fix"], repr(o["fix"]))
        S.ok("outside shape (%s): `facts` prints it as one line" % label, "unreadable" in facts._keyed(o, {}) and "\n" not in facts._keyed(o, {}), facts._keyed(o, {}))
        kept = integrate._kept(W.S.repo, [{"step": "report", "args": {"unit": "T1"}, "result": v}], "HEAD", RUN)
        S.eq("outside shape (%s): `integrate._kept` carries the record to the part report" % label, kept["outside"], got)
    # an item with a `where` that reads keeps it; an item with none is named by its place in the list; good items of the same list are untouched
    good = item(where="lib/q.py:2")
    r, v = W.judge(R, "T2", run="r-o-mix", outside=[good, item(where="src/z.py:7", size="medium"), "loose text"])
    got = v.get("outside") or []
    S.eq("a list with good and bad items: three records, the good one as written", (len(got), got[:1]), (3, [good]))
    S.eq("a list with bad items: the `where` that reads is kept, the other is the place in the list of its task", [o.get("where") for o in got[1:]], ["src/z.py:7", "outside item 3 of T2"])
    r, v = W.judge(R, "T2", run="r-o-notlist", outside="nothing to report")
    nxt(S, "an `outside` that is no list is kept and merged", v, "merge")
    one = (v.get("outside") or [{}])
    S.ok("an `outside` that is no list is one record, starting with its value", len(one) == 1 and one[0].get("what", "").startswith('"nothing to report"') and "list" in one[0].get("what", "")
         and "T2" in one[0].get("fix", ""), json.dumps(v.get("outside")))
    # two tasks with an item that has no place that reads: each is found by its own `filed:` entry. Seen red while the name had no task:
    #   FAIL: filing the unreadable item of T1 leaves T2's not filed (loose text): got ['#42', '#42'], want ['#42', 'not filed']
    for label, bad_list in (("loose text", ["loose text"]), ("no list", "nothing to report")):
        items = [W.judge(R, u, run="r-o-two-%s" % label.replace(" ", "-"), outside=bad_list)[1]["outside"][0] for u in ("T1", "T2")]
        filed = facts._filed([{"kind": "stage", "detail": "reviewing filed: %s - #42" % items[0]["where"]}])
        S.eq("filing the unreadable item of T1 leaves T2's not filed (%s)" % label, [facts._keyed(o, filed).rsplit(" [", 1)[1][:-1] for o in items], ["#42", "not filed"])
    # a broken report is still rejected whole when `outside` is not its only problem
    r, v = W.judge(R, "T1", run="r-o-both", branch="", outside=[item(size="medium")])
    nxt(S, "no branch and a bad `outside`: the report is rejected for its branch", v, "relaunch")
    S.ok("no branch and a bad `outside`: the note names `branch`", "`branch`" in v.get("note", ""), repr(v.get("note")))
    for label, items in (("an item of each size", [item(), item(where="lib/q.py:2", size="large")]), ("none", [])):
        r, v = W.judge(R, "T3", run="r-oa-" + label.replace(" ", "-"), outside=items)
        nxt(S, "outside (%s) is accepted" % label, v, "merge")
        S.eq("outside (%s) is carried as written" % label, v.get("outside"), items)
    # a failed report with a bad item is judged as the failed report it is, quoting the record
    r, v = W.judge(R, "T2", "failed", run="r-o-failed", reason="boom", outside=[item(size="medium")])
    nxt(S, "a failed report with a malformed `outside` is a failed attempt", v, "retry")
    S.eq("a failed attempt with a malformed `outside`: the report to quote holds the record", ["unreadable" in o["what"] for o in (v.get("last") or {}).get("outside", [])], [True])
    # the reviewer keeps the strict reading, and its rejection names the item, the bad value and the shape wanted
    why = report.outside_problem({"outside": [item(), {"where": "x"}]})
    S.ok("a reviewer's bad item: item number, the value and the shape wanted", why is not None and why.startswith("outside item 2: ") and '{"where": "x"}' in why and "path:line" in why and "small|large" in why, repr(why))
    S.eq("a reviewer's good list is none", report.outside_problem({"outside": [item()]}), None)


def case_outside_carried(R, S):
    """The result of every report that was read carries its `outside`, whatever `next` says; one that could not be read carries none (null, which the facts tell from
    an empty list).
    Seen red: FAIL: outside carried (a scope breach): the result holds the item: got [], want [{'where': 'src/z.py:7', ...}]"""
    W = World()
    seen = [item()]
    for label, unit, want, fields in (
            ("failed", "T1", "retry", dict(status="failed", reason="boom")),
            ("wrong base", "T1", "retry", dict(status="wrong-base", reason="HEAD x")),
            ("a question", "T1", "owner", dict(status="question", question="Which one?")),
            ("no code change cures it", "T1", "owner", dict(status="failed", reason="no code change cures this: the disk is full")),
            ("a setup that failed", "T1", "owner", dict(status="failed", reason="worktree setup failed: npm ci")),
            ("a scope breach", "T1", "retry", dict(branch=W.agent("breach", {"src/b.py": "b2\n"}))),
            ("an unproven scope", "T1", "stop", dict(branch=W.orphan("orphan"))),
            ("a branch git lacks", "T1", "relaunch", dict(branch="no-such-branch")),
            ("a fixer with no commit", "fix-1", "owner", dict(branch=W.agent("fix-1"), reason="not a defect"))):
        r, v = W.judge(R, unit, run="r-oc-" + label.replace(" ", "-"), outside=seen, **fields)
        nxt(S, "outside carried (%s)" % label, v, want)
        S.eq("outside carried (%s): the result holds the item" % label, v.get("outside"), seen)
    r, v = W.judge(R, "T1", "failed", run="r-oc-empty", reason="boom")
    S.eq("outside carried: a report that lists none has the empty list", v.get("outside"), [])
    r, v = W.say(R, "T1", "nothing", run="r-oc-miss")
    S.eq("outside carried: a report that could not be read has none", (v.get("next"), "outside" in v, v.get("outside")), ("relaunch", True, None))


# ---------------------------------------------------------------------------------------------------- failed, wrong-base, question

def case_spaced_path(R, S):
    """A reply's path may hold a space: the executor's report in a folder named `a b` is read, and each of the three reply lines from such a folder is one
    `orca.REPLY_LINE` knows. Seen red before:
      FAIL: an executor's reply from a folder with a space -> next relaunch"""
    W = World()
    branch = W.agent("T1", {"src/a.py": "a2\n"})
    W.dirs["T1"] = os.path.join(helpers.mkdtemp("apex-report-"), "a b")
    r, v = W.judge(R, "T1", branch=branch)
    nxt(S, "an executor's reply from a folder with a space", v, "merge")
    path = "D:\\a b\\wt\\.apex-agent\\r\\u\\report.json"
    for label, line in (("an executor's", "done %s commits=2" % path), ("a reviewer's", "reviewed %s looked_at=1 findings=0 criteria_no=0 criteria_unproven=0" % path),
                        ("a verifier's", "verdicts %s" % path)):
        S.ok("%s line with a space in its path is a reply line" % label, orca.REPLY_LINE.match(line), line)
    S.ok("control: a line whose path is no report of a scratch folder is none", not orca.REPLY_LINE.match("verdicts D:\\a b\\report.json"), "")
    #   FAIL: closing prose after a verifier's reply: the reply is found: got 'verdicts are not mine; report at C:/wt/.apex-agent/r/r1/report.json', want ...
    real = orca.result
    try:
        for label, true, prose in (
                ("a verifier's", "verdicts %s" % path, "verdicts are not mine; report at C:/wt/.apex-agent/r/r1/report.json"),
                ("an executor's", "done %s commits=2" % path, "failed checks fixed; done C:/wt/.apex-agent/r/T1/report.json commits=2")):
            said = [{"role": "assistant", "blocks": [{"type": "text", "text": t}]} for t in (true, prose)]
            orca.result = lambda *a, **k: {"transcript": {"messages": said, "limited": False}}
            S.eq("closing prose after %s reply: the reply is found" % label, orca.last_text("d"), true)
    finally:
        orca.result = real


def case_branching(R, S):
    """check_executor_misses: `wrong-base` and `failed` spend a round and launch a new attempt told what the last one returned
    (job(): fixRound, then `prev = rep`); `question` ends the job needs-owner with the question; `done` is merged."""
    W = World()
    rep = {"reason": "wrong base: HEAD x, expected y"}
    r, v = W.judge(R, "T1", "wrong-base", **rep)
    nxt(S, "wrong-base spends a round and starts a new attempt", v, "retry")
    S.eq("wrong-base: why is the text of the round, last is the report", (v.get("why"), v.get("last", {}).get("reason"), v.get("last", {}).get("status"), v.get("branch")),
         ("T1 wrong-base: wrong base: HEAD x, expected y", "wrong base: HEAD x, expected y", "wrong-base", None))
    r, v = W.judge(R, "T2", "failed", reason="no test can fail")
    nxt(S, "failed spends a round and starts a new attempt", v, "retry")
    S.eq("failed: why", v.get("why"), "T2 failed: no test can fail")
    r, v = W.judge(R, "T3", "failed")
    S.eq("failed with no reason: why", v.get("why"), "T3 failed: no reason given")
    r, v = W.judge(R, "T4", "failed", reason="x\n  y " + "z" * 600)
    S.ok("failed: the text of the round is one line of at most 400 characters", len(v.get("why", "")) == 400 and "\n" not in v.get("why", ""), repr(v.get("why", ""))[:80])
    r, v = W.judge(R, "T1", "question", question="Which of the two APIs wins?")
    nxt(S, "question asks the owner", v, "owner")
    S.eq("question: the question is the reason, no branch", (v.get("why"), v.get("branch")), ("Which of the two APIs wins?", None))


# ---------------------------------------------------------------------------------------------------- setup

def case_setup(R, S):
    """check_setup_failed: a setup that failed (exit 43 of `apex base`) fails the same way in every new worktree: the job ends with its own line,
    no round, no new attempt; needs-owner. The signal is the record `apex base` leaves in the
    worktree; the start of the reason is only the second net."""
    line = "worktree setup failed: npm ci (exit 1, log /w/.apex-agent/worktree-setup.log)"
    W = World()
    helpers.write(W.dir("T1"), ".apex-agent/worktree-setup-failed.json", json.dumps({"setup_failed": line}))
    r, v = W.judge(R, "T1", "failed", run="r-s", reason="check-base exit 43")
    nxt(S, "a setup record in the worktree", v, "owner")
    S.eq("a setup record: the line is the reason, there is nothing to quote", (v.get("why"), v.get("last")), (line, None))
    for i, (label, reason) in enumerate((("'Worktree setup failed: ...'", "Worktree setup failed: npm ci (exit 1)"), ("'npm could not install'", "npm could not install"))):
        r, v = W.judge(R, "T1", "failed", run="r-s-w%d" % i, reason=reason)
        nxt(S, "a setup record beats the words of the reason, reason %s" % label, v, "owner")
        S.eq("the record's line is the reason, reason %s" % label, v.get("why"), line)
    # the second net: no record, the reason starts with the phrase, any case, any padding
    W2 = World()
    for reason in ("worktree setup failed: npm ci", "Worktree Setup Failed: npm ci", "  worktree setup failed: npm ci"):
        r, v = W2.judge(R, "T1", "failed", run="r-n-" + str(len(reason)), reason=reason)
        nxt(S, "no record, reason %r: the start of the reason is the second net" % reason, v, "owner")
        S.eq("the second net: the line is the reason, one line of at most 600 characters", v.get("why"), reason.strip())
    # a failure that is not the setup's: no record, another reason: a round, a new attempt
    r, v = W2.judge(R, "T2", "failed", run="r-n-x", reason="check-base exit 43: worktree setup failed: npm ci (exit 1)")
    nxt(S, "the phrase inside other words is an ordinary failure", v, "retry")
    helpers.write(W2.dir("T3"), ".apex-agent/worktree-setup-failed.json", json.dumps({"setup_failed": " "}))
    r, v = W2.judge(R, "T3", "failed", run="r-n-e", reason="no test can fail")
    nxt(S, "an empty record is no record", v, "retry")
    helpers.write(W2.dir("T4"), ".apex-agent/worktree-setup-failed.json", "not json")
    r, v = W2.judge(R, "T4", "failed", run="r-n-j", reason="no test can fail")
    nxt(S, "a record that is not JSON is no record", v, "retry")
    # only a failed report is read for a record: a done one is merged whatever the worktree holds
    helpers.write(W.dir("T2"), ".apex-agent/worktree-setup-failed.json", json.dumps({"setup_failed": line}))
    r, v = W.judge(R, "T2", "done", run="r-s-done", branch=W.agent("T2"))
    nxt(S, "a done report is merged even when a record lies in its worktree", v, "merge")


def case_no_commit(R, S):
    """A fixer or a resolver that ends with no commit leaves the head where it was, so the same check would be red again: the owner reads its own reason, with no round spent
    and no new attempt. One that failed and left commits is tried again, and a task of the plan keeps its retry. Seen red while its empty branch was merged:
      FAIL: fix-1 done with no commit -> next merge: want next 'owner', got 'merge'
      FAIL: fix-2 failed with no commit -> next retry: want next 'owner', got 'retry'"""
    W = World()
    reason = "the test is a flake: it passed twice on this head"
    for unit, status in (("fix-1", "done"), ("fix-2", "failed"), ("resolve-1", "done")):
        run = "r-nm-" + unit
        branch = W.agent(unit)
        W.record(unit, branch, run=run)
        r, v = W.judge(R, unit, status, run=run, branch=branch, reason=reason)
        nxt(S, "%s %s with no commit" % (unit, status), v, "owner")
        S.eq("%s %s with no commit: why names the unit and holds its reason" % (unit, status), (unit in v.get("why", ""), reason in v.get("why", "")), (True, True))
    r, v = W.judge(R, "fix-1", run="r-nm-a", branch="worktree-agent-fix-1", assumptions=["read as a flake", "left alone"])
    S.ok("a done fixer with no `reason`: its assumptions are the reason -> %s" % v.get("why"), "read as a flake; left alone" in v.get("why", ""))
    # a merged fixer's `reason` says which findings it refused (`wave merge`), so its assumptions never stand in for it. Seen red while they did:
    #   FAIL: a merged fixer with no `reason`: got 'F1: read as a flake', want 'no reason given'
    r, v = W.judge(R, "fix-5", run="r-nm-m", branch=W.agent("fix-5", {"src/a.py": "f5\n"}), assumptions=["F1: read as a flake"])
    S.eq("a merged fixer with no `reason`", v.get("reason"), "no reason given")
    # an id past the length other texts are cut at is still a refusal. Seen red while it was cut: FAIL: a merged fixer's long `reason` keeps its last id
    r, v = W.judge(R, "fix-6", run="r-nm-l", branch=W.agent("fix-6", {"src/a.py": "f6\n"}), reason="r1-F1: " + "x " * 1500 + "r1-F2 is right")
    S.ok("a merged fixer's long `reason` keeps its last id", (v.get("reason") or "").endswith("r1-F2 is right"), repr((v.get("reason") or "")[-40:]))
    # with no record of the worker there is no branch to look at, whatever a branch is called. Seen red:
    #   FAIL: a failed fixer with no record of a branch -> next retry: want next 'owner', got 'retry'
    helpers.git(W.S.repo, "branch", "None", W.agent("named", {"src/a.py": "named\n"}))
    nxt(S, "a failed fixer with no record of a branch", W.judge(R, "fix-7", "failed", run="r-nm-none", branch="", reason=reason)[1], "owner")
    branch = W.agent("fix-3", {"src/a.py": "half\n"})
    W.record("fix-3", branch, run="r-nm-c")
    nxt(S, "a failed fixer that left a commit is tried again", W.judge(R, "fix-3", "failed", run="r-nm-c", branch=branch, reason=reason)[1], "retry")
    nxt(S, "a failed task of the plan with no commit is tried again", W.judge(R, "T1", "failed", run="r-nm-t", branch=W.agent("T1"), reason=reason)[1], "retry")


def case_no_cure(R, S):
    """DTC-415 (cause 2a), no new status word: `failed` whose reason starts `no code change cures this:` is the owner's to read, as a failed
    setup is, with no round spent and no new attempt, since another worktree fails the same way.
    Seen red before the fix: FAIL: no code change cures this -> next retry: want next 'owner', got 'retry' ..."""
    W = World()
    reason = "no code change cures this: the deploy key is the owner's step"
    r, v = W.judge(R, "T1", "failed", run="r-nc-s", reason=reason)
    nxt(S, "no code change cures this", v, "owner")
    S.eq("no code change cures this: the unit and the reason are the question, nothing to quote", (v.get("why"), v.get("last"), v.get("branch")), ("T1 failed: " + reason, None, None))
    for label, text in (("any case", "No Code Change Cures This: x"), ("padding", "  no code change cures this: x"), ("two lines", "no code change cures this: a\n  b")):
        r, v = W.judge(R, "T3", "failed", run="r-nc-" + str(len(text)), reason=text)
        nxt(S, "no code change cures this (%s)" % label, v, "owner")
    S.ok("no code change cures this: the reason is one line of at most 600 characters", len(W.judge(R, "T3", "failed", run="r-nc-long", reason="no code change cures this: " + "z " * 400)[1].get("why", "")) == 600, "")
    # not a cure of its own: the phrase inside other words, another status, a done report
    r, v = W.judge(R, "T4", "failed", run="r-nc-in", reason="I think no code change cures this: x")
    nxt(S, "the phrase inside other words is an ordinary failure", v, "retry")
    r, v = W.judge(R, "T4", "wrong-base", run="r-nc-wb", reason=reason)
    nxt(S, "wrong-base with the phrase is a wrong base", v, "retry")
    r, v = W.judge(R, "T4", "done", run="r-nc-d", reason=reason, branch=W.agent("T4"))
    nxt(S, "a done report with the phrase is merged", v, "merge")
    r, v = W.judge(R, "T1", "failed", run="r-nc-n", reason="no code change cures this")
    nxt(S, "the phrase with no colon is an ordinary failure", v, "retry")


# ---------------------------------------------------------------------------------------------------- scope

def case_scope(R, S):
    """check_outside, `outside scope`: what a branch changed is read from git, not from the report. A file that a task beside it lists (a file or
    a folder entry) and a file nobody lists that another branch of the wave already changed are a failed attempt: a round and a new attempt,
    told the file and the task. Paths are NUL-delimited and renames are not followed, so both sides of a rename count."""
    W = World()
    r, v = W.judge(R, "T1", run="r-sc1", branch=W.agent("a", {"src/a.py": "a2\n", "src/b.py": "b2\n"}))
    nxt(S, "a file of a task beside it is a breach", v, "retry")
    S.ok("a breach: the round text names the file, the task and the rule; the report to quote says failed",
         v.get("why", "").startswith("T1 failed: scope breach: ") and "src/b.py is a file of task T2" in v.get("why", "")
         and v.get("last", {}).get("status") == "failed" and v.get("last", {}).get("reason", "").startswith("scope breach: "), json.dumps(v)[:300])
    S.eq("a breach: no branch goes to the merge", v.get("branch"), None)
    r, v = W.judge(R, "T2", run="r-sc2", branch=W.agent("own", {"src/b.py": "b2\n", "lib/own-fix.py": "x\n"}))
    nxt(S, "a file of its own and a file nobody lists are fine", v, "merge")
    # folder entries, a name with a tab, a rename
    F = World(tasks=[wp.task("T1", 1, ["src/a.py"]), wp.task("T2", 1, ["src/auth"]), wp.task("T3", 1, ["src/slash/"]), wp.task("T4", 2, ["src/d.py"])])
    for i, (label, changes, word) in enumerate((("a folder entry covers the file", {"src/auth/x.py": "x\n"}, "src/auth/x.py"),
                                                ("a folder entry written with a slash", {"src/slash/x.py": "x\n"}, "src/slash/x.py"),
                                                ("a name with a tab under a folder entry", {"src/auth/we\tird.py": "x\n"}, "ird.py"))[:2 if os.name == "nt" else 3]):
        # (Windows allows no tab in a file name: the third case runs elsewhere)
        r, v = F.judge(R, "T1", run="r-scf%d" % i, branch=F.agent("v%d" % i, changes))
        nxt(S, "scope (%s)" % label, v, "retry")
        S.ok("scope (%s): the file and the task that lists it" % label, word in v.get("why", "") and ("task T2" in v.get("why", "") or "task T3" in v.get("why", "")), v.get("why", ""))
    r, v = W.judge(R, "T1", run="r-sc-rename", branch=W.agent("mv", {"lib/b.py": "b\n", "src/b.py": None}))
    nxt(S, "a rename away from a task's file shows both paths, so it is a breach", v, "retry")
    S.ok("a rename: the file left behind is named", "src/b.py is a file of task T2" in v.get("why", ""), v.get("why", ""))
    # the diff is the branch's, whatever else bears its name. Seen red before:
    #   FAIL: scope with a tag named like the branch -> next merge: want next 'retry', got 'merge'
    branch = W.agent("same", {"src/b.py": "b3\n"})
    helpers.git(W.S.repo, "tag", branch, "phase")
    r, v = W.judge(R, "T1", run="r-sc-tag", branch=branch)
    nxt(S, "scope with a tag named like the branch", v, "retry")
    # the same file twice: the first to return keeps it
    run = "r-tw"
    r, v = W.judge(R, "T1", run=run, branch=W.agent("t1", {"src/a.py": "a2\n", "lib/z.py": "1\n"}))
    nxt(S, "the first to return keeps a file nobody lists", v, "merge")
    S.eq("the merge says which files outside its own it claimed", v.get("claimed"), ["lib/z.py"])
    r, v = W.judge(R, "T2", run=run, branch=W.agent("t2", {"src/b.py": "b2\n", "lib/z.py": "2\n"}))
    nxt(S, "a file another branch of the wave changed is a breach", v, "retry")
    S.ok("the second to return is told the file is T1's now and to report its defect in `outside`",
         "lib/z.py was already changed by task T1" in v.get("why", "") and "`outside`" in v.get("why", ""), v.get("why", ""))
    r, v = W.judge(R, "T2", run=run, branch=W.agent("t2b", {"src/b.py": "b2\n"}))
    nxt(S, "its new attempt without the file is merged", v, "merge")
    r, v = W.judge(R, "T1", run=run, branch=W.agent("t1b", {"src/a.py": "a3\n", "lib/z.py": "3\n"}))
    nxt(S, "the task that claimed a file may change it again", v, "merge")
    # a claim is the wave's: the next wave starts from a later head, so wave 2 claims for itself
    r, v = W.judge(R, "T3", run=run, branch=W.agent("t3", {"src/c.py": "c2\n", "lib/z.py": "4\n"}))
    nxt(S, "a claim of wave 1 binds nobody in wave 2", v, "merge")
    r, v = W.judge(R, "T4", run=run, branch=W.agent("t4", {"src/d.py": "d2\n", "lib/z.py": "5\n"}))
    nxt(S, "the first to return in wave 2 keeps the file", v, "retry")
    S.ok("wave 2: the file is T3's", "lib/z.py was already changed by task T3" in v.get("why", ""), v.get("why", ""))
    # the claims are the run's own files: another run has none
    r, v = W.judge(R, "T2", run="r-other", branch=W.agent("o2", {"src/b.py": "b2\n", "lib/z.py": "6\n"}))
    nxt(S, "the claims of another run are no claim", v, "merge")
    # a breach claims nothing
    run = "r-nobreach"
    r, v = W.judge(R, "T1", run=run, branch=W.agent("nb1", {"src/a.py": "a2\n", "src/b.py": "b2\n", "lib/y.py": "1\n"}))
    nxt(S, "a breach (setup of the next check)", v, "retry")
    r, v = W.judge(R, "T2", run=run, branch=W.agent("nb2", {"src/b.py": "b2\n", "lib/y.py": "2\n"}))
    nxt(S, "a branch that was a breach claimed none of its files", v, "merge")
    # a serial wave declares its overlap: no sibling's file is a breach
    Z = World(tasks=[wp.task("T1", 1, ["src/a.py"]), wp.task("T2", 1, ["src/a.py", "src/b.py"])])
    r, v = Z.judge(R, "T1", run="r-serial", branch=Z.agent("s1", {"src/b.py": "b2\n"}))
    nxt(S, "a serial wave has no sibling breach (its tasks declare the overlap)", v, "merge")
    # a diff that cannot be read leaves the scope unproven: the run stops
    r, v = W.judge(R, "T1", run="r-sc-bad", branch=W.orphan("no-history"))
    nxt(S, "a branch whose diff cannot be read (no merge base)", v, "stop")
    S.ok("an unproven scope names the task and the branch and says `unproven`", all(w in v.get("why", "") for w in ("T1", "no-history", "unproven")), v.get("why", ""))
    # scope is judged only for a report that was read and is `done`
    r, v = W.judge(R, "T1", "failed", run="r-sc-failed", reason="boom", branch="no-such-branch")
    nxt(S, "a failed report reads no diff", v, "retry")


# ---------------------------------------------------------------------------------------------------- tag floor

def case_tag_floor(R, S):
    """Principle 12, enforced (DTC-417): an agent fixes a small defect beside its task, but a file whose tag floor in the catalogue at HEAD is above the task's own
    severity (the highest floor of its own files and planner tags) is not its to change: that is a failed attempt, told to report the defect in `outside` unfixed. It is
    judged for every `done` report of a task of the plan, alone in its wave and in a serial wave too (those had no scope before), with no new flag or journal word.
    Seen red before the fix:
      FAIL: tag floor: a gate file beside a medium task -> next merge: want next 'retry', got 'merge' ..."""
    W = World()
    r, v = W.judge(R, "T1", run="r-tf1", branch=W.agent("tf1", {"src/a.py": "a2\n", ".github/workflows/x.yml": "on: push\n"}))
    nxt(S, "tag floor: a gate file beside a medium task", v, "retry")
    S.ok("tag floor: the round text names the file, its severity, the task's severity and `outside`",
         all(w in v.get("why", "") for w in (".github/workflows/x.yml", "critical", "medium", "`outside`")) and v.get("branch") is None, v.get("why", ""))
    S.ok("tag floor: the report to quote says failed with the breach", (v.get("last") or {}).get("status") == "failed" and "tag floor" in (v.get("last") or {}).get("reason", ""), json.dumps(v)[:300])
    r, v = W.judge(R, "T1", run="r-tf2", branch=W.agent("tf2", {"src/a.py": "a2\n", "docs/x.md": "x\n", "lib/y.py": "y\n"}))
    nxt(S, "tag floor: a doc and a medium file beside a medium task are fine", v, "merge")
    S.eq("tag floor: they are claimed as before", v.get("claimed"), ["docs/x.md", "lib/y.py"])
    # alone in its wave, and in a serial wave: the cases the early returns skipped
    A = World(tasks=[wp.task("T1", 1, ["src/a.py"])])
    r, v = A.judge(R, "T1", run="r-tf-alone", branch=A.agent("al", {"src/a.py": "a2\n", "hooks/pre.sh": "x\n"}))
    nxt(S, "tag floor: a task alone in its wave", v, "retry")
    r, v = A.judge(R, "T1", run="r-tf-alone2", branch=A.orphan("no-history"))
    nxt(S, "a diff that cannot be read stops the run, for a task alone in its wave too", v, "stop")
    Z = World(tasks=[wp.task("T1", 1, ["src/a.py"]), wp.task("T2", 1, ["src/a.py", "src/b.py"])])
    r, v = Z.judge(R, "T1", run="r-tf-serial", branch=Z.agent("sl", {"src/a.py": "a2\n", "hooks/pre.sh": "x\n"}))
    nxt(S, "tag floor: a task of a serial wave", v, "retry")
    # a task that is critical itself may touch what is critical; a docs task may not touch a medium file; planner tags count
    C = World(tasks=[wp.task("T1", 1, [".github/workflows/ci.yml"]), wp.task("T2", 1, ["docs/a.md"]), dict(wp.task("T3", 2, ["docs/b.md"]), tags=["area:gate"]), wp.task("T4", 2, ["docs/c.md"])])
    r, v = C.judge(R, "T1", run="r-tf-c", branch=C.agent("c1", {".github/workflows/ci.yml": "on: push\n", "hooks/pre.sh": "x\n"}))
    nxt(S, "tag floor: a critical task may change a critical file", v, "merge")
    r, v = C.judge(R, "T2", run="r-tf-d", branch=C.agent("c2", {"docs/a.md": "a\n", "lib/z.py": "z\n"}))
    nxt(S, "tag floor: a docs task (low) may not change a medium file", v, "retry")
    r, v = C.judge(R, "T3", run="r-tf-p", branch=C.agent("c3", {"docs/b.md": "b\n", "hooks/pre.sh": "x\n"}))
    nxt(S, "tag floor: a planner tag raises the task's own severity", v, "merge")
    r, v = C.judge(R, "T4", run="r-tf-q", branch=C.agent("c4", {"docs/c.md": "c\n", "lib/q.md": "q\n"}))
    nxt(S, "tag floor: a docs task may change another doc", v, "merge")
    # folder entries: a task on a folder is as severe as the folder's files
    F = World(tasks=[wp.task("T1", 1, ["hooks/"]), wp.task("T2", 1, ["src/b.py"])])
    r, v = F.judge(R, "T1", run="r-tf-f", branch=F.agent("f1", {"hooks/a.sh": "a\n", "githooks/b.sh": "b\n"}))
    nxt(S, "tag floor: a task on a critical folder may change another critical file", v, "merge")
    # the catalogue is the one at HEAD of the integration checkout, not the branch's: a branch that rewrites it breaks the gate path anyway
    K = World()
    helpers.write(K.S.cwd, ".github/tags.json", json.dumps({"schema": 1, "about": "x", "unmatched": "medium", "tags": {"area:lib": {"floor": "high", "paths": ["lib/**"], "description": "lib"}}}))
    helpers.git(K.S.cwd, "add", "-A")
    helpers.git(K.S.cwd, "commit", "-q", "-m", "catalogue")
    r, v = K.judge(R, "T1", run="r-tf-k", branch=K.agent("k1", {"src/a.py": "a2\n", "lib/y.py": "y\n"}))
    nxt(S, "tag floor: the catalogue of the checkout's HEAD raises lib/ to high", v, "retry")
    S.ok("tag floor: the round text says high", "lib/y.py" in v.get("why", "") and "high" in v.get("why", ""), v.get("why", ""))
    r, v = K.judge(R, "T2", run="r-tf-k2", branch=K.agent("k2", {"src/b.py": "b2\n", ".github/tags.json": json.dumps({"schema": 1, "about": "x", "unmatched": "low", "tags": {}}), "lib/y.py": "y\n"}))
    nxt(S, "tag floor: a branch that rewrites the catalogue is still held to the old one", v, "retry")
    # a catalogue that cannot be read leaves the scope unproven
    B = World()
    helpers.write(B.S.cwd, ".github/tags.json", "not json")
    helpers.git(B.S.cwd, "add", "-A")
    helpers.git(B.S.cwd, "commit", "-q", "-m", "bad catalogue")
    r, v = B.judge(R, "T1", run="r-tf-b", branch=B.agent("b1", {"src/a.py": "a2\n", "lib/y.py": "y\n"}))
    nxt(S, "tag floor: a catalogue that cannot be read, a file outside the task's own", v, "stop")
    S.ok("tag floor: the reason says the scope is unproven", "unproven" in v.get("why", ""), v.get("why", ""))
    # ... but it is read only when a changed file needs it: an in-scope task never stops on it, and one that repairs the catalogue is in scope
    r, v = B.judge(R, "T2", run="r-tf-b2", branch=B.agent("b2", {"src/b.py": "b2\n"}))
    nxt(S, "tag floor: an in-scope task is merged although the catalogue cannot be read", v, "merge")
    BR = World(tasks=[wp.task("T1", 1, [".github/tags.json"]), wp.task("T2", 1, ["src/b.py"])])
    helpers.write(BR.S.cwd, ".github/tags.json", "not json")
    helpers.git(BR.S.cwd, "add", "-A")
    helpers.git(BR.S.cwd, "commit", "-q", "-m", "bad catalogue")
    r, v = BR.judge(R, "T1", run="r-tf-br", branch=BR.agent("br1", {".github/tags.json": json.dumps({"schema": 1, "about": "x", "unmatched": "medium", "tags": {}})}))
    nxt(S, "tag floor: a task that repairs the broken catalogue is merged", v, "merge")
    # a file already refused as a sibling's is refused with that text, with no catalogue read
    r, v = B.judge(R, "T1", run="r-tf-b3", branch=B.agent("b3", {"src/a.py": "a2\n", "src/b.py": "b2\n"}))
    S.ok("tag floor: a sibling's file is refused as before, with no catalogue read", v.get("next") == "retry" and "src/b.py is a file of task T2" in v.get("why", ""), json.dumps(v)[:250])
    # the task's own severity counts its `ui` flag and the files it changed of its own list, not only the paths as declared
    U = World(tasks=[dict(wp.task("T1", 1, ["docs/a.md"]), ui=True), wp.task("T2", 1, ["docs/b.md"]), wp.task("T3", 2, ["hooks"]), wp.task("T4", 2, ["src/d.py"])])
    r, v = U.judge(R, "T1", run="r-tf-ui", branch=U.agent("u1", {"docs/a.md": "a\n", "lib/z.py": "z\n"}))
    nxt(S, "tag floor: a ui task (medium) may change a medium file", v, "merge")
    r, v = U.judge(R, "T2", run="r-tf-ui2", branch=U.agent("u2", {"docs/b.md": "b\n", "lib/z.py": "z\n"}))
    nxt(S, "tag floor (negative control): the same docs task without `ui` may not", v, "retry")
    r, v = U.judge(R, "T3", run="r-tf-own", branch=U.agent("u3", {"hooks/a.sh": "a\n", "githooks/b.sh": "b\n"}))
    nxt(S, "tag floor: a task whose folder entry is not yet a folder is as severe as the files it changed in it", v, "merge")
    r, v = U.judge(R, "T4", run="r-tf-own2", branch=U.agent("u4", {"src/d.py": "d\n", "githooks/b.sh": "b\n"}))
    nxt(S, "tag floor (negative control): a task that changed none of the critical files itself may not", v, "retry")
    # the catalogue is read at the run's base ref as well as at HEAD, the higher floor of the two: a catalogue that a merged task lowered does not free lib/
    L = World()
    helpers.write(L.S.cwd, ".github/tags.json", json.dumps({"schema": 1, "about": "x", "unmatched": "medium", "tags": {"area:lib": {"floor": "high", "paths": ["lib/**"], "description": "lib"}}}))
    helpers.git(L.S.cwd, "add", "-A")
    helpers.git(L.S.cwd, "commit", "-q", "-m", "catalogue")
    base = helpers.git(L.S.cwd, "rev-parse", "HEAD").strip()
    helpers.git(L.S.cwd, "rm", "-q", ".github/tags.json")
    helpers.git(L.S.cwd, "commit", "-q", "-m", "a merged task dropped the catalogue")
    r, v = L.judge(R, "T1", run="r-tf-base0", branch=L.agent("l0", {"src/a.py": "a2\n", "lib/y.py": "y\n"}))
    nxt(S, "tag floor (negative control): with no base recorded only HEAD's catalogue counts", v, "merge")
    L.record("T2", base=base)
    r, v = L.judge(R, "T2", run=RUN, branch=L.agent("l1", {"src/b.py": "b2\n", "lib/y.py": "y\n"}))
    nxt(S, "tag floor: the base ref's catalogue still holds lib/ at high", v, "retry")
    # the project's own protected paths raise the floor to critical
    P = World(protected=["lib/secret/**"])
    r, v = P.judge(R, "T1", run="r-tf-prot", branch=P.agent("p1", {"src/a.py": "a2\n", "lib/secret/k.py": "k\n"}))
    nxt(S, "tag floor: a project-protected path is critical", v, "retry")
    S.ok("tag floor: the round text says critical", "lib/secret/k.py" in v.get("why", "") and "critical" in v.get("why", ""), v.get("why", ""))
    P2 = World()
    r, v = P2.judge(R, "T1", run="r-tf-prot2", branch=P2.agent("p2", {"src/a.py": "a2\n", "lib/secret/k.py": "k\n"}))
    nxt(S, "tag floor (negative control): the same file in a project that protects nothing", v, "merge")
    # a script the project's checks run is what the gate guards (area:gate, critical): a file that is one is not a medium file
    X = World(checks=["python3 scripts/check.py"], tasks=[wp.task("T1", 1, ["src/a.py"]), wp.task("T2", 1, ["src/b.py"])])
    r, v = X.judge(R, "T1", run="r-tf-trusted", branch=X.agent("x1", {"src/a.py": "a2\n", "scripts/check.py": "print(1)\n"}))
    nxt(S, "tag floor: a medium task that changes a script the checks run", v, "retry")
    S.ok("tag floor: the round text names the script and critical", "scripts/check.py" in v.get("why", "") and "critical" in v.get("why", ""), v.get("why", ""))
    XL = World(checks=["python3 scripts/check.py"], tasks=[wp.task("T1", 1, ["scripts/check.py"])])
    r, v = XL.judge(R, "T1", run="r-tf-trusted2", branch=XL.agent("x2", {"scripts/check.py": "print(2)\n"}))
    nxt(S, "tag floor: the task that lists the script changes it freely", v, "merge")
    X2 = World(tasks=[wp.task("T1", 1, ["src/a.py"]), wp.task("T2", 1, ["src/b.py"])])
    r, v = X2.judge(R, "T1", run="r-tf-trusted3", branch=X2.agent("x3", {"src/a.py": "a2\n", "scripts/check.py": "print(1)\n"}))
    nxt(S, "tag floor (negative control): the same script in a project whose checks do not run it", v, "merge")
    # a planner tag that the catalogue at HEAD no longer has (a merged task renamed it) leaves the scope unproven, with the answer, not a traceback
    T = World(tasks=[dict(wp.task("T1", 1, ["src/a.py"]), tags=["area:lib"]), wp.task("T2", 1, ["src/b.py"])])
    helpers.write(T.S.cwd, ".github/tags.json", json.dumps({"schema": 1, "about": "x", "unmatched": "medium", "tags": {"area:lib": {"floor": "medium", "paths": ["lib/**"], "description": "lib"}}}))
    helpers.git(T.S.cwd, "add", "-A")
    helpers.git(T.S.cwd, "commit", "-q", "-m", "catalogue")
    tbase = helpers.git(T.S.cwd, "rev-parse", "HEAD").strip()
    helpers.git(T.S.cwd, "rm", "-q", ".github/tags.json")
    helpers.git(T.S.cwd, "commit", "-q", "-m", "a merged task renamed the tag away")
    T.record("T1", base=tbase, run="r-tf-gone")
    r, v = T.judge(R, "T1", run="r-tf-gone", branch=T.agent("t1", {"src/a.py": "a2\n", "lib/y.py": "y\n"}))
    S.ok("tag floor: a planner tag missing at HEAD stops the run with an answer, no traceback", r.returncode == 0 and v.get("next") == "stop" and "unproven" in v.get("why", ""),
         "exit %s %r %r" % (r.returncode, r.stdout[:120], r.stderr[-160:]))
    r, v = T.judge(R, "T1", run="r-tf-gone2", branch=T.agent("t2", {"src/a.py": "a3\n"}))
    nxt(S, "tag floor: the same task with only its own files never reads the catalogue", v, "merge")
    # a fixer or a resolver (no task of the plan) has no own severity: no check
    r, v = W.judge(R, "fix-1", run="r-tf-fix", branch=W.agent("fx", {".github/workflows/x.yml": "on: push\n"}))
    nxt(S, "tag floor: a fixer is not a task of the plan", v, "merge")


# ---------------------------------------------------------------------------------------------------- usage

def case_usage(R, S):
    W = World()
    base = ["wave", "report", "--part-dir", W.S.part, "--run", RUN, "--unit", "T1", "--line", "x"]

    def without(opt):
        a = list(base)
        i = a.index(opt)
        return a[:i] + a[i + 2:]
    cases = [("no --part-dir", without("--part-dir")), ("no --run", without("--run")), ("no --unit", without("--unit")), ("no --line", without("--line")),
             ("a unit that is a path", base[:7] + ["../T1"] + base[8:]),
             ("an option nobody knows", base + ["--now"]), ("a stray word", base + ["T1"])]
    for label, argv in cases:
        r = R(W.S.cwd, *argv, env=dict(W.S.env, **IDENT))
        S.eq("usage (%s): exit 2 with the usage on stderr" % label, (r.returncode, "usage: apex wave report" in r.stderr, r.stdout), (2, True, ""))
    S.eq("usage: nothing was written for a refused call", W.files(), [])
    r = R(W.S.cwd, *base, env=dict(W.S.env, **IDENT))
    S.eq("usage: the good call runs", r.returncode, 0)
    # Red with TMPDIR inside a worktree while this was a plain mkdtemp: got 0, want 2, and a toy run stood in that repository's .git/apex/runs
    r = R(helpers.mkdtemp_nogit(), *base, env=dict(W.S.env, **IDENT))
    S.eq("outside a repository: exit 2", r.returncode, 2)


def case_recorded(R, S):
    """`wave run` records each unit's worktree in state.json (`workers`, newest attempt last): the report is read from there, and the path the agent
    echoes is a hint (a worker that echoed `.claude/worktrees/x/.apex-agent/...` or `.apex-agent/...` relative to its own worktree had finished work
    counted as missing)."""
    W = World()
    br = W.agent("T1", {"src/a.py": "a2\n"})
    old = helpers.mkdtemp("apex-old-")
    helpers.write(os.path.join(old, ".apex-agent", RUN, "T1"), "report.json", json.dumps({"status": "failed", "reason": "boom"}))
    W.write("T1", branch=br)
    workers = {"T1/1": {"unit": "T1", "worktree": old}, "T1/2": {"unit": "T1", "worktree": W.dir("T1")}}
    helpers.write(os.path.join(W.S.repo, ".git", "apex", "runs", RUN), "state.json", json.dumps({"workers": workers}))
    for label, path in (("no folder before .apex-agent", ".apex-agent/%s/T1/report.json" % RUN),
                        ("a relative folder", ".claude/worktrees/%s-T1/.apex-agent/%s/T1/report.json" % (RUN, RUN))):
        r, v = W.say(R, "T1", "done %s commits=2" % path)
        nxt(S, "a recorded unit is read from its newest worktree, whatever path the line echoes (%s)" % label, v, "merge")
    r, v = W.say(R, "T1", "done %s commits=2" % os.path.join(old, ".apex-agent", RUN, "T1", "report.json"))
    nxt(S, "the echoed path of an older attempt is not read", v, "merge")


def case_branch(R, S):
    """A `done` report whose `branch` is blank or names no branch git has is one to write again, naming the branch the run recorded for the worker (heal 16 review
    round 1), where a run stop was the answer; only a real git failure is `unproven`. A report that is JSON `null` is the not-an-object rejection, not a miss. A path
    that cannot be compared with its worktree (another drive on Windows) is a miss, not `not JSON`.
    Seen red: FAIL: no such branch -> next merge: want next 'relaunch', got 'stop' ...; FAIL: a report that is JSON null ... got 'executor did not return: T1'"""
    W = World()
    for i, (label, br) in enumerate((("blank", ""), ("whitespace", " "), ("no such branch", "no-such-branch"), ("a name with a NUL", "a\u0000b"), ("a name that is a path", "../x"))):
        run = "r-b%d" % i
        W.record("T1", branch="apex-wt/%s-T1" % run, run=run)
        r, v = W.judge(R, "T1", run=run, branch=br)
        nxt(S, "a done report with a branch that is %s is rejected" % label, v, "relaunch")
        S.ok("branch %s: the note names `branch` and the branch the run made for the worker" % label,
             "`branch`" in v.get("note", "") and "apex-wt/%s-T1" % run in v.get("note", "") and v.get("rejected") and v.get("branch") is None, repr(v.get("note")))
    # a done report names the branch the run recorded for its worker, not another one git has. Seen red:
    #   FAIL: a done report that names another branch than the recorded one -> next merge: want next 'relaunch', got 'merge'
    own, other = W.agent("T2", {"src/b.py": "b2\n"}), W.agent("T9", {"src/b.py": "b9\n"})
    W.record("T2", branch=own, run="r-b-other")
    r, v = W.judge(R, "T2", run="r-b-other", branch=other)
    nxt(S, "a done report that names another branch than the recorded one", v, "relaunch")
    S.ok("another branch: the note names the recorded one", "`%s`" % own in v.get("note", "") and v.get("branch") is None, repr(v.get("note")))
    #   FAIL: another branch: the note says that the commits go onto the recorded one
    S.ok("another branch: the note says that the commits go onto the recorded one", "commits on another branch go onto it first" in v.get("note", ""), repr(v.get("note")))
    # a record with no path (its worktree was never made) before the worker's own is skipped. Seen red:
    #   FAIL: another branch, a record with no path before the worker's own -> next merge: want next 'relaunch', got 'merge'
    W.record("T2", branch=own, run="r-b-nopath")
    file = os.path.join(W.S.repo, ".git", "apex", "runs", "r-b-nopath", "state.json")
    with open(file, encoding="utf-8") as f:
        st = json.load(f)
    st["worktrees"].insert(0, {"path": None, "branch": "apex-wt/cut", "unit": "T2"})
    helpers.write(os.path.dirname(file), "state.json", json.dumps(st))
    r, v = W.judge(R, "T2", run="r-b-nopath", branch=other)
    nxt(S, "another branch, a record with no path before the worker's own", v, "relaunch")
    S.ok("a record with no path: the note names the worker's own branch", "`%s`" % own in v.get("note", ""), repr(v.get("note")))
    W.record("T2", branch=own, run="r-b-own")
    r, v = W.judge(R, "T2", run="r-b-own", branch=own)
    nxt(S, "a done report that names the recorded branch", v, "merge")
    W2 = World()
    r, v = W2.judge(R, "T1", run="r-b-norec", branch="no-such-branch")
    S.ok("branch: with no record of the worker the note still names `branch`", v.get("next") == "relaunch" and "`branch`" in v.get("note", "") and "no such branch" in v.get("note", ""), repr(v))
    r, v = W2.judge(R, "T1", run="r-b-ok", branch=W2.agent("T1", {"src/a.py": "a2\n"}))
    nxt(S, "branch: a branch git has is merged", v, "merge")
    r, v = W2.judge(R, "T1", "failed", run="r-b-failed", reason="boom", branch="no-such-branch")
    nxt(S, "branch: only a done report's branch is looked up", v, "retry")
    # a path that cannot be compared with its worktree is a miss
    from unittest import mock
    folder = helpers.mkdtemp("apex-rj-")
    helpers.write(os.path.join(folder, ".apex-agent", "r", "u"), "report.json", "{}")
    with mock.patch.object(os.path, "relpath", side_effect=ValueError("path is on mount 'C:', start on mount 'D:'")):
        S.eq("read_report: relpath refusing two drives is a miss, not `not JSON`", report.read_report(os.path.join(folder, ".apex-agent", "r", "u", "report.json"), folder), (None, None))
    S.eq("read_report: a file of JSON null says so (it was read)", report.read_report(helpers.write(os.path.join(folder, ".apex-agent", "r", "n"), "report.json", "null"), folder),
         (None, "the report is JSON null"))


CASES = [case_good, case_misses, case_outside, case_outside_carried, case_spaced_path, case_branching, case_setup, case_no_commit, case_no_cure, case_scope, case_tag_floor, case_branch, case_usage, case_recorded]

if __name__ == "__main__":
    real = runner(ROOT)
    fast = helpers.inproc_runner(ROOT)
    for case in CASES:
        case(real if case is case_good else fast, s)
    s.done()
