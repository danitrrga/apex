#!/usr/bin/env python3
"""The end-of-part gate on GitHub CI (09.6 T64, D26): lib/apex/core/ci_gate.py, core/verify.py `ci=`, core/evidence.py, execute/integrate.py,
execute/prepare.py `_record`. (Its cases of `apex decide`, CI evidence judged by the merge decision, went with that command, deleted as
parked code.)

`apex wave merge --final` keeps running `checks_quick`, then, with a GitHub origin, a `gh` that answers and the CI workflow at the head,
the gate is CI: the phase branch is pushed (never forced, never the default or a production branch), a draft pull request is opened
once, and the `pull_request` runs of `.github/workflows/ci.yml` on that exact sha are polled until all are completed. Green when at
least one ran and all succeeded, red when one failed (naming its failed jobs and URL), and in every other case (offline, no GitHub
origin, no CI file at the head) the local gate runs with one line saying why; with CI, a gh that does not answer, a rejected push, a cancelled run, no
run or no result in `project.check_timeout_s` is verify exit 2 (`owner`) and a conflicting draft is answered by merging the default branch in (DTC-324).
`apex verify` by hand keeps the local gate.

A toy world, no network: the repo's `origin` URL is a GitHub one (so the regex matches) and its `pushurl` a local bare repository (so a
push lands there and nowhere else); `gh` is a script that answers from a scenario file and logs every call; PATH holds git, bash, sh and
that script only. The waits are shortened by `APEX_CI_POLL_S` and `APEX_CI_NO_RUN_S`, which the code reads for this purpose.

Seen red at 3bb7ef7 (no core/ci_gate.py, `verify` with no `ci`), the first FAILs: 82 checks, all the CI ones failing because the local gate was
the only one:
  FAIL: a green CI run of the head is the gate: the local checks did not run: got 1, want 0
  FAIL: the phase branch is pushed to origin, at the head: got '', want '<sha>'
"""
import json
import os
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import helpers  # noqa: E402
from test_wave_integrate import IDENT, J, Scene, stop_scenes  # noqa: E402
from test_wave_prepare import Scene as PrepScene  # noqa: E402
from test_wave_prepare import counting, evidence_rows, ran, runner  # noqa: E402

ROOT = helpers.ROOT
sys.path.insert(0, os.path.join(ROOT, "lib"))
from apex import state  # noqa: E402

s = helpers.Suite()
URL = "https://github.com/example/toy.git"
CI = ".github/workflows/ci.yml"
RUN_URL = "https://github.com/example/toy/actions/runs/%d"

FAKE_GH = '''#!__PY__
import json, os, subprocess, sys
D = os.path.dirname(os.path.abspath(__file__))
args = sys.argv[1:]
with open(os.path.join(D, "calls"), "a") as f:
    f.write(" ".join(args) + "\\n")
SC = json.load(open(os.path.join(D, "scenario.json")))
ST = os.path.join(D, "state.json")
state = json.load(open(ST)) if os.path.exists(ST) else {"polls": 0, "prs": [], "created": []}


def done(obj):
    json.dump(state, open(ST, "w"))
    print(json.dumps(obj))
    sys.exit(0)


def fail(msg):
    sys.stderr.write(msg + "\\n")
    sys.exit(1)


if SC.get("down"):
    fail("gh: connection refused")
method, path, body, rest = "GET", None, None, args[1:]
while rest:
    a = rest.pop(0)
    if a == "--method":
        method = rest.pop(0)
    elif a == "--input":
        rest.pop(0)
        body = json.load(sys.stdin)
    else:
        path = a
P = "repos/example/toy"
if args[:1] != ["api"] or not path:
    fail("unexpected: %s" % " ".join(args))
route, _, query = path.partition("?")
q = dict(kv.split("=", 1) for kv in query.split("&") if "=" in kv)
if route == P + "/pulls" and method == "GET":
    head = q.get("head", "")
    want = head.split(":", 1)[1] if q.get("state") == "open" and head.startswith("example:") else None
    done([pr for pr in state["prs"] if pr["head"]["ref"] == want])
if route == P + "/pulls" and method == "POST":
    pr = {"number": 7, "head": {"ref": body["head"]}, "base": body["base"], "draft": body.get("draft")}
    state["prs"].append(pr)
    state["created"].append(body)
    done(pr)
if route in (P + "/pulls/7", "repos/{owner}/{repo}/pulls/7"):
    mergeable = SC.get("mergeable", True)
    state["reads"] = state.get("reads", 0) + 1
    if SC.get("merge_fixes") and state["reads"] > 1:  # the first read finds the conflict; the merge that answers it makes the pull request mergeable
        mergeable = True
    tip = subprocess.run(["git", "--git-dir", SC["bare"], "rev-parse", "refs/heads/phase"], capture_output=True, text=True).stdout.strip()
    if SC.get("pr_head"):  # `apex verify --pr 7` reads the head the pull request has on GitHub
        tip = SC["pr_head"]
    if state["reads"] <= SC.get("stale_reads", 0):  # right after a push GitHub still answers for the old head, which conflicts
        tip, mergeable = "0" * 40, False
    done({"number": 7, "mergeable": mergeable, "head": {"ref": "phase", "sha": tip}})
if route == P:
    done({"default_branch": SC.get("default_branch", "master")})
if route == P + "/actions/runs":
    ok = q.get("event") == "pull_request" and SC["sha"] in ("*", q.get("head_sha"))
    state["polls"] += 1
    polls = SC["polls"] if ok else [[]]
    done({"workflow_runs": polls[min(state["polls"], len(polls)) - 1]})
if route in (P + "/issues/7/comments", "repos/{owner}/{repo}/issues/7/comments"):  # `apex verify --pr 7`'s comment (gh fills in `{owner}/{repo}`): kept in the state, for the test to read
    if method == "POST":
        state.setdefault("posted", []).append(body["body"])
        done({"id": 1, "body": body["body"]})
    done([])
if route.startswith(P + "/actions/runs/") and route.endswith("/jobs"):
    done({"jobs": SC.get("jobs", {}).get(route.split("/")[-2], [])})
fail("unexpected: %s" % " ".join(args))
'''


def run_of(n, status="completed", conclusion=None):
    return {"id": n, "path": CI, "status": status, "conclusion": conclusion, "html_url": RUN_URL % n}


GREEN = [[run_of(101, "in_progress")], [run_of(101, "completed", "success")]]


class World:
    """A Scene (the integration checkout on `phase`, the part's folder) with the CI workflow committed on `phase`, a GitHub-looking origin
    that pushes into a bare repository, and a PATH of git, bash, sh and a fake `gh` that answers from `scenario`."""

    def __init__(self, polls=GREEN, quick=False, gh=True, origin=URL, ci_file=True, project=None, check_timeout_s=None, mergeable=True,
                 jobs=None, sha="head", down=False, env=None, stale_reads=0, pr_head=None):
        d = helpers.mkdtemp("apex-ci-")
        self.runs, self.qruns = os.path.join(d, "runs"), os.path.join(d, "qruns")
        self.sc = Scene(quick=[counting(self.qruns, "q")] if quick else (), checks=[counting(self.runs)], check_timeout_s=check_timeout_s)
        sc = self.sc
        if project:
            cfg = os.path.join(sc.repo, ".claude", "apex.json")
            data = json.load(open(cfg))
            data["project"].update(project)
            open(cfg, "w").write(json.dumps(data))
        if ci_file:
            helpers.write(sc.cwd, CI, "name: CI\n")
            helpers.git(sc.cwd, "add", "-A")
            helpers.git(sc.cwd, "commit", "-q", "-m", "the CI workflow")
        sc.base = sc.head()  # the run's base is the commit with the workflow, so the diff since it names no trusted edit
        sc.run = "01-alpha-%s-1" % sc.base[:7]
        self.bare = os.path.join(d, "origin.git")
        helpers.git(d, "init", "-q", "--bare", self.bare)
        if origin:
            helpers.git(sc.repo, "remote", "add", "origin", origin)
            helpers.git(sc.repo, "config", "remote.origin.pushurl", self.bare)
            # A fetch of the GitHub URL reaches the bare repository, never the network (`gh.origin` reads the URL as configured, not as rewritten)
            helpers.git(sc.repo, "config", "url.%s.insteadOf" % self.bare.replace("\\", "/"), origin)
        self.tools = helpers.mkdtemp("apex-tools-")
        self.path = helpers.git_tools(self.tools)
        if gh:
            helpers.stub(self.tools, "gh", FAKE_GH.split("\n", 1)[1])
        self.scenario = {"sha": sc.head() if sha == "head" else sha, "polls": polls, "mergeable": mergeable, "jobs": jobs or {}, "down": down, "bare": self.bare, "stale_reads": stale_reads,
                         "pr_head": sc.head() if pr_head == "head" else pr_head}
        helpers.write(self.tools, "scenario.json", json.dumps(self.scenario))
        self.extra_env = env or {}

    def env(self):
        return dict(IDENT, PATH=self.path, APEX_CI_POLL_S="0.05", APEX_CI_NO_RUN_S="0.4", GIT_TERMINAL_PROMPT="0", **self.extra_env)

    def final(self, R, *branches):
        sc = self.sc
        args = ["--branches"] + list(branches) if branches else []
        return R(sc.cwd, "wave", "merge", "--part-dir", sc.part, "--run", sc.run, *args, "--final", env=self.env())

    def by_hand(self, R):
        return R(self.sc.cwd, "verify", env=self.env())

    def pr(self, R, *extra):
        return R(self.sc.cwd, "verify", "--pr", "7", *extra, env=self.env())

    def posted(self):
        return self.gh_state().get("posted", [])

    def calls(self):
        p = os.path.join(self.tools, "calls")
        return open(p).read().splitlines() if os.path.exists(p) else []

    def gh_state(self):
        p = os.path.join(self.tools, "state.json")
        return json.load(open(p)) if os.path.exists(p) else {"polls": 0, "prs": [], "created": []}

    def pushed(self):
        r = subprocess.run(["git", "-C", self.bare, "rev-parse", "--verify", "-q", "refs/heads/phase"], env=helpers.clean_env(),
                           capture_output=True, text=True)
        return r.stdout.strip()

    def rows(self):
        return [dict(json.loads(r["detail"]), row_rc=r.get("rc", "").strip()) for r in self.sc.audit() if r.get("kind") == "evidence"]

    def ran(self):
        return ran(self.runs)

    def quick_ran(self):
        return ran(self.qruns)


def case_green(R, S):
    w = World(quick=True)
    head = w.sc.head()
    r = w.final(R)
    v = J(r) or {}
    S.eq("a green CI run of the head is the gate: exit, ok, gate rc", (r.returncode, v.get("ok"), (v.get("verify") or {}).get("rc")), (0, True, 0))
    S.eq("a green CI run of the head is the gate: the local checks did not run", w.ran(), 0)
    S.eq("checks_quick still runs first", w.quick_ran(), 1)
    S.eq("the phase branch is pushed to origin, at the head", w.pushed(), head)
    created = w.gh_state()["created"]
    S.eq("one draft pull request, from the phase branch to the default branch", [(c["head"], c["base"], c["draft"]) for c in created], [("phase", "master", True)])
    S.eq("the runs were polled until completed (two polls)", w.gh_state()["polls"], 2)
    S.ok("the poll asks for the pull_request runs of this exact sha", any("actions/runs?head_sha=%s&event=pull_request" % head in c for c in w.calls()), "\n".join(w.calls()))
    S.eq("the row is CI's: source, sha, rc and one command naming the workflow and the run",
         [(x["source"], x["sha"], x["rc"], x["row_rc"], x["commands"]) for x in w.rows()],
         [("ci", head, 0, "0", [{"cmd": "ci:%s:run-101" % CI, "rc": 0}])])
    S.ok("the result line is the evidence line of the row", (v.get("verify") or {}).get("line", "").startswith("evidence %s ci:%s:run-101=0" % (head, CI)), repr(v.get("verify")))
    r2 = w.final(R)
    # The run's URL is said as soon as the run exists (the owner watches the gate wait; `apex wave run` echoes these lines). Seen red before the line:
    #   FAIL: the URL of the CI run is said while waiting -> stderr 'apex wave merge: pushed phase at ...\napex wave merge: waiting for CI on pull request #1\n...' has no 'CI run '
    S.ok("the URL of the CI run is said while waiting", "CI run %s" % (RUN_URL % 101) in r.stderr, r.stderr)
    S.eq("a second gate on the same head: green again", (r2.returncode, w.ran()), (0, 0))
    S.eq("the draft is opened once", len(w.gh_state()["created"]), 1)
    stop_scenes()


def case_red(R, S):
    w = World(polls=[[run_of(102, "completed", "failure")]], jobs={"102": [{"name": "suite", "conclusion": "failure"}, {"name": "lint", "conclusion": "success"}]})
    r = w.final(R)
    v = J(r) or {}
    S.eq("a failed CI run is a red gate: exit and gate rc", (r.returncode, (v.get("verify") or {}).get("rc")), (1, 1))
    S.eq("a failed CI run is a red gate: the local checks did not run", w.ran(), 0)
    S.eq("the red row is CI's, rc 1, one command per failed job", [(x["source"], x["row_rc"], [c["cmd"] for c in x["commands"]]) for x in w.rows()],
         [("ci", "1", ["ci:%s:run-102:suite" % CI])])
    S.ok("stderr names the failed job and the run's URL", "suite" in r.stderr and RUN_URL % 102 in r.stderr, r.stderr)
    S.ok("a fixer is the next step", v.get("next") == "fix" and "suite" in (v.get("why") or ""), "%r %r" % (v.get("next"), v.get("why")))
    # Seen red before passing `urls` through verify/integrate:
    #   FAIL: a red CI run's URL reaches `why` and the fixer's brief: why='the gate failed on ...: evidence ... ci:...:run-102:suite=1' brief_has=False
    brief = open(v["brief"], encoding="utf-8").read() if v.get("brief") and os.path.exists(v["brief"]) else ""
    S.ok("a red CI run's URL reaches `why` and the fixer's brief", RUN_URL % 102 in (v.get("why") or "") and RUN_URL % 102 in brief,
         "why=%r brief_has=%s" % (v.get("why"), RUN_URL % 102 in brief))
    S.ok("the audited CI evidence row carries no extra `urls` key", "urls" not in (w.rows()[0] if w.rows() else {}), repr(w.rows()[:1]))
    stop_scenes()


def case_log_command(R, S):
    """A red CI verdict names, in the fixer's brief, the failed jobs and per red run the command that reads its log; the gate downloads no log (the end of a real
    one is post-job noise, never the failing test).
    Seen red: FAIL: log: the brief gives the command of each red run: got [], want ['gh run view 102 -R example/toy --log-failed', ...]"""
    w = World(polls=[[run_of(102, "completed", "failure"), run_of(103, "completed", "failure")]],
              jobs={"102": [{"name": "suite", "conclusion": "failure"}], "103": [{"name": "lint", "conclusion": "failure"}]})
    r = w.final(R)
    v = J(r) or {}
    brief = open(v["brief"], encoding="utf-8").read() if v.get("brief") and os.path.exists(v["brief"]) else ""
    commands = [x for x in brief.split("`") if x.startswith("gh run view")]
    S.eq("log: the brief gives the command of each red run", commands, ["gh run view %d -R example/toy --log-failed" % n for n in (102, 103)])
    S.ok("log: the brief names the failed jobs", "run-102:suite" in brief and "run-103:lint" in brief, brief[:600])
    S.ok("log: the brief says what to search for", "`FAIL`" in brief and "`##[error]`" in brief, brief[-600:])
    S.eq("log: the gate downloads no log", [c for c in w.calls() if c.startswith("run view")], [])
    stop_scenes()


def case_runs(R, S):
    other = dict(run_of(201, "completed", "failure"), path=".github/workflows/checks.yml")
    w = World(polls=[[other, run_of(202, "completed", "success"), run_of(203, "in_progress")], [other, run_of(202, "completed", "success"), run_of(203, "completed", "success")]])
    r = w.final(R)
    S.eq("every run of the workflow is waited for: two polls, green", (r.returncode, w.gh_state()["polls"], w.ran()), (0, 2, 0))
    S.eq("one command names all the runs of the workflow, and none of another workflow's", [x["commands"] for x in w.rows()], [[{"cmd": "ci:%s:run-202,203" % CI, "rc": 0}]])
    stop_scenes()
    w = World(polls=[[dict(run_of(204, "completed", "success"), path=CI + "@refs/pull/7/merge")]])
    r = w.final(R)
    S.eq("a run path that carries its ref is the workflow's", (r.returncode, [x["source"] for x in w.rows()]), (0, ["ci"]))
    stop_scenes()
    # Seen red:
    #   FAIL: a cancelled run a newer one of the same event replaced is not counted: got (1, []), want (0, [...run-102...])
    w = World(polls=[[run_of(101, "completed", "cancelled"), run_of(102, "completed", "success")]])
    r = w.final(R)
    S.eq("a cancelled run a newer one of the same event replaced is not counted", (r.returncode, [x["commands"] for x in w.rows()]), (0, [[{"cmd": "ci:%s:run-102" % CI, "rc": 0}]]))
    stop_scenes()
    # an older run started again keeps its id, so the one that started last is the newest: its cancel stops the gate
    # Seen red:
    #   FAIL: an older run started again and cancelled is not replaced by a higher id: got (0, 0), want (1, 2)
    w = World(polls=[[dict(run_of(101, "completed", "cancelled"), run_started_at="2"), dict(run_of(102, "completed", "success"), run_started_at="1")]])
    r = w.final(R)
    S.eq("an older run started again and cancelled is not replaced by a higher id", (r.returncode, ((J(r) or {}).get("verify") or {}).get("rc")), (1, 2))
    stop_scenes()
    # a run of another event replaces nothing
    # Seen red with the event left out of what groups the runs:
    #   FAIL: a cancelled run of one event beside a green one of another still stops: got (0, 0), want (1, 2)
    w = World(polls=[[dict(run_of(101, "completed", "cancelled"), event="push"), dict(run_of(102, "completed", "success"), event="pull_request")]])
    r = w.final(R)
    S.eq("a cancelled run of one event beside a green one of another still stops", (r.returncode, ((J(r) or {}).get("verify") or {}).get("rc")), (1, 2))
    stop_scenes()
    # a closed pull request and a fork have no `pull_requests`: their cancelled run is still replaced by a later one of the event
    # Seen red:
    #   FAIL: a cancelled run with no pull request is replaced by a later green one: got (1, []), want (0, [...run-102...])
    w = World(polls=[[dict(run_of(101, "completed", "cancelled"), pull_requests=[]), dict(run_of(102, "completed", "success"), pull_requests=[{"number": 7}])]])
    r = w.final(R)
    S.eq("a cancelled run with no pull request is replaced by a later green one", (r.returncode, [x["commands"] for x in w.rows()]), (0, [[{"cmd": "ci:%s:run-102" % CI, "rc": 0}]]))
    stop_scenes()
    # a run cancelled before it started has no `run_started_at`: its `created_at` orders it
    # Seen red:
    #   FAIL: a later run cancelled before it started stops: got (0, 0), want (1, 2)
    w = World(polls=[[dict(run_of(101, "completed", "success"), run_started_at="1"), dict(run_of(102, "completed", "cancelled"), run_started_at=None, created_at="2")]])
    r = w.final(R)
    S.eq("a later run cancelled before it started stops", (r.returncode, ((J(r) or {}).get("verify") or {}).get("rc")), (1, 2))
    stop_scenes()


def case_quick_red(R, S):
    w = World(project={"checks_quick": ["exit 1"]})
    r = w.final(R)
    S.eq("a red checks_quick stops before the gate: exit 1", r.returncode, 1)
    S.eq("a red checks_quick pushes nothing and asks GitHub nothing", (w.pushed(), w.calls()), ("", []))
    stop_scenes()


FALLBACKS = [  # the project has no CI the gate can use: the local gate runs
    # label, World kwargs, what the one line says
    ("the origin is not GitHub", dict(origin="https://git.example.org/o/r.git"), "not a GitHub repository"),
    ("there is no origin", dict(origin=None), "no origin remote"),
    ("the CI workflow is not at the head", dict(ci_file=False), "is not at"),
]
STOPS = [  # the project has CI and it cannot answer (DTC-324): verify exit 2, `owner`, the checks never run here
    ("gh is not installed", dict(gh=False), "gh is not installed"),
    ("gh does not answer", dict(down=True), "connection refused"),
    ("a cancelled run", dict(polls=[[run_of(103, "completed", "cancelled")]]), "cancelled"),
    ("no run within the window", dict(polls=[[]]), "no run of"),
    ("no result within check_timeout_s", dict(polls=[[run_of(104, "in_progress")]], check_timeout_s=1), "no result"),
]


def case_fallback(R, S):
    """Seen failing on the code before DTC-324 (every STOPS case ran the recipe here):
      FAIL: gh is not installed: CI exists, so exit 1 and no local check: got (0, 1), want (1, 0)
      FAIL: gh is not installed: the line says the checks are not run here: ... has no 'CI gate stopped'
    The FALLBACKS (no CI the gate can use) are the negative control: the local gate still runs."""
    for label, kw, said in FALLBACKS:
        w = World(**kw)
        r = w.final(R)
        S.eq("%s: the local gate runs and is green" % label, (r.returncode, w.ran()), (0, 1))
        S.eq("%s: one line says why" % label, r.stderr.count("CI gate not used"), 1)
        S.ok("%s: the line says %r" % (label, said), said in r.stderr, r.stderr)
        S.eq("%s: the row is the local gate's" % label, [x["source"] for x in w.rows()], ["profile"])
        stop_scenes()
    for label, kw, said in STOPS:
        w = World(**kw)
        r = w.final(R)
        v = J(r) or {}
        S.eq("%s: CI exists, so exit 1 and no local check" % label, (r.returncode, w.ran()), (1, 0))
        S.eq("%s: the gate could not run (exit 2) and the next step is the owner" % label, ((v.get("verify") or {}).get("rc"), v.get("next")), (2, "owner"))
        S.ok("%s: the line says the checks are not run here, and why (%r)" % (label, said), "CI gate stopped" in r.stderr and said in r.stderr, r.stderr)
        S.ok("%s: the owner's reason carries the line" % label, said in (v.get("why") or ""), repr(v.get("why")))
        S.eq("%s: no row was written" % label, w.rows(), [])
        if "gh" in label:
            # gh is asked before the push: a gate that cannot ask GitHub pushes nothing.
            S.eq("%s: nothing is pushed" % label, w.pushed(), "")
        stop_scenes()
    for label, project in (("the default branch", {"default_branch": "phase"}), ("a production branch", {"production": {"branches": ["phase"], "commands": []}})):
        w = World(project=project)
        r = w.final(R)
        S.eq("%s is never pushed: the local gate runs" % label, (r.returncode, w.ran(), w.pushed(), w.calls()), (0, 1, "", []))
        S.ok("%s: the line says so" % label, "never pushes" in r.stderr and r.stderr.count("CI gate not used") == 1, r.stderr)
        stop_scenes()
    w = World()
    other = helpers.git(w.sc.repo, "commit-tree", "-m", "elsewhere", "master^{tree}").strip()
    helpers.git(w.sc.repo, "push", w.bare, "%s:refs/heads/phase" % other)
    r = w.final(R)
    S.eq("a rejected push is never forced: the remote branch is as it was", w.pushed(), other)
    S.eq("a rejected push stops: no local gate, one line", (r.returncode, w.ran(), r.stderr.count("CI gate stopped"), "push" in r.stderr), (1, 0, 1, True))
    S.eq("a rejected push opened no pull request", w.gh_state()["created"], [])
    S.eq("a rejected push is an answer, not a loss: the run ends", (J(r) or {}).get("lost"), None)
    stop_scenes()
    # git's own words for a host it cannot reach (nothing listens on port 9). Seen red: FAIL: a push that cannot reach the host is lost, as a read is: got (None, 0), want (True, 0)
    w = World()
    helpers.git(w.sc.repo, "config", "remote.origin.pushurl", "https://127.0.0.1:9/toy.git")
    r = w.final(R)
    S.eq("a push that cannot reach the host is lost, as a read is", ((J(r) or {}).get("lost"), w.ran()), (True, 0))
    stop_scenes()


def case_push_words(R, S):
    """What a failed push is: lost (the run pauses) when the connection was not made or broke, an answer (the run ends) when the server refused it, even where the
    connection broke after. Seen red: FAIL: push, a connection reset: lost: got False, want True (and the 503 and the time-out with no words)"""
    from apex.core import ci_gate
    real = ci_gate._git, ci_gate.gh.api
    ci_gate.gh.api = lambda *a, **k: {}
    try:
        for label, rc, err, lost in (("a connection reset", 128, "error: RPC failed; curl 56 Recv failure: Connection was reset\nfatal: the remote end hung up unexpectedly", True),
                                     ("a server error", 128, "fatal: unable to access 'https://example.com/x.git/': The requested URL returned error: 503", True),
                                     ("the time-out, by its exit code", 124, "", True),
                                     ("a refusal beside a hang-up", 1, " ! [remote rejected] phase -> phase (pre-receive hook declined)\nfatal: the remote end hung up unexpectedly", False),
                                     ("a 403", 128, "fatal: unable to access 'https://example.com/x.git/': The requested URL returned error: 403", False)):
            ci_gate._git = lambda *a, rc=rc, err=err, **k: subprocess.CompletedProcess([], rc, "", err)
            try:
                ci_gate._push(".", "o", "r", "phase")
                got = None
            except ci_gate.CiStop as e:
                got = e.lost
            S.eq("push, %s: lost" % label, got, lost)
    finally:
        ci_gate._git, ci_gate.gh.api = real


def case_conflict(R, S):
    """DTC-324: a pull request that conflicts with its base gets no CI, and the answer is a merge of the default branch, not the checks here.
    The default branch moves (`master` of the toy gets a commit); the fake gh answers `mergeable: false` until the merge is pushed.
    Clean case: the phase branch gets a `--no-ff` merge commit with the run's `Apex-Run:` trailer, the gate runs again (CI, green) and no local check runs.
    Real conflict: the merge is aborted (the tree is clean, no merge in progress), `next` is `resolve` with a brief whose branch is `origin/master`
    and the files, and no local check runs. No default branch known here to merge (no origin/ ref), or it is already in the phase branch: exit 2, `owner`.
    Seen failing on the code before (the gate returned None at the conflict and the recipe ran here):
      FAIL: a conflicting pull request, clean merge: a merge commit with the run's trailer, CI green, no local check: got (0, 1, 1), want (0, 0, 2)
      FAIL: a conflicting pull request, real conflict: next is resolve: got 'owner', want 'resolve'"""
    def moved(w, rel, text):
        """`master` gets a commit and the bare repository (the toy's GitHub) gets `master`: the phase branch's fetch must bring it."""
        helpers.write(w.sc.repo, rel, text)
        helpers.git(w.sc.repo, "add", "-A")
        helpers.git(w.sc.repo, "commit", "-q", "-m", "master moved on")
        helpers.git(w.sc.repo, "push", "-q", w.bare, "master:refs/heads/master")
        helpers.git(w.sc.repo, "update-ref", "-d", "refs/remotes/origin/master")  # git knows the bare path as origin and recorded the push: the fetch must make it

    # Right after a push GitHub may answer for the old head with `mergeable: false`: that is not a conflict of the sha just pushed, so the wait goes on.
    # Seen failing on d9b05e14: FAIL: a stale `mergeable: false` of the old head is no conflict: CI green, no local check, no merge: got (1, 0), want (0, 0)
    w = World(polls=GREEN, sha="*", stale_reads=1)
    r = w.final(R)
    S.eq("a stale `mergeable: false` of the old head is no conflict: CI green, no local check, no merge", (r.returncode, w.ran()), (0, 0))
    S.eq("a stale `mergeable: false`: the head is the one pushed, no merge commit", len(helpers.git(w.sc.cwd, "rev-list", "--parents", "-n", "1", "HEAD").split()) - 1, 1)
    stop_scenes()
    w = World(mergeable=False, polls=GREEN, sha="*", project={"default_branch": "master"})
    helpers.write(w.tools, "scenario.json", json.dumps(dict(w.scenario, merge_fixes=True)))
    before = w.sc.head()
    moved(w, "src/other.py", "other\n")
    S.eq("no origin/master before the gate: the fetch has to bring it", subprocess.run(["git", "-C", w.sc.repo, "rev-parse", "--verify", "-q", "refs/remotes/origin/master"],
                                                                                       env=helpers.clean_env(), capture_output=True, text=True).returncode, 1)
    r = w.final(R)
    v = J(r) or {}
    head = w.sc.head()
    parents = helpers.git(w.sc.cwd, "rev-list", "--parents", "-n", "1", "HEAD").split()
    S.eq("a conflicting pull request, clean merge: a merge commit with the run's trailer, CI green, no local check",
         (r.returncode, w.ran(), len(parents) - 1), (0, 0, 2))
    S.ok("the merge commit carries Apex-Run and has the old head as its first parent", "Apex-Run: %s" % w.sc.run in helpers.git(w.sc.cwd, "log", "-1", "--format=%B")
         and parents[1] == before, "%r" % parents)
    S.eq("the merge is on the phase branch and pushed", (w.pushed(), v.get("head")), (head, head))
    S.eq("the row is CI's", [x["source"] for x in w.rows()], ["ci"])
    stop_scenes()
    w = World(mergeable=False, polls=GREEN, sha="*", project={"default_branch": "master"})
    helpers.write(w.sc.cwd, "src/a.py", "mine\n")
    helpers.git(w.sc.cwd, "add", "-A")
    helpers.git(w.sc.cwd, "commit", "-q", "-m", "phase edits a.py\n\nApex-Run: %s" % w.sc.run)
    mine = w.sc.head()
    moved(w, "src/a.py", "theirs\n")
    r = w.final(R)
    v = J(r) or {}
    S.eq("a conflicting pull request, real conflict: next is resolve, no local check", (r.returncode, v.get("next"), w.ran()), (1, "resolve", 0))
    S.eq("the conflict names origin/master and the file", v.get("conflict"), {"branch": "origin/master", "files": ["src/a.py"]})
    S.eq("the merge was aborted: the head is as it was and the tree is clean", (w.sc.head(), helpers.git(w.sc.cwd, "status", "--porcelain").strip()), (mine, ""))
    S.ok("a resolver's brief was written for it", bool(v.get("brief")) and "origin/master" in open(v["brief"], encoding="utf-8").read(), repr(v.get("brief")))
    stop_scenes()
    # Quick checks that fail on the merged head: that failure is the result (a fixer), not the stale CONFLICT code of the gate before the merge.
    # Seen failing on d9b05e14: FAIL: the quick checks fail after the merge: next is fix and the gate result is not the conflict: got ('fix', 3), want ('fix', None)
    w = World(mergeable=False, polls=GREEN, sha="*", project={"default_branch": "master", "checks_quick": ["test ! -f src/other.py"]})
    helpers.write(w.tools, "scenario.json", json.dumps(dict(w.scenario, merge_fixes=True)))
    moved(w, "src/other.py", "other\n")
    r = w.final(R)
    v = J(r) or {}
    S.eq("the quick checks fail after the merge: next is fix and the gate result is not the conflict", (r.returncode, v.get("next"), (v.get("verify") or {}).get("rc"), w.ran()), (1, "fix", None, 0))
    S.ok("the quick check is what the fixer is told", "checks_quick failed" in (v.get("why") or ""), repr(v.get("why")))
    stop_scenes()
    # A conflict that outlives the merge of the default branch: the reason handed to the owner says the merge was done.
    # Seen failing on d9b05e14: FAIL: a conflict after the merge: the owner's reason says the default branch was merged: 'verify could not run (exit 2): CI gate: pull request #7 conflicts ...'
    w = World(mergeable=False, polls=GREEN, sha="*", project={"default_branch": "master"})
    moved(w, "src/other.py", "other\n")
    r = w.final(R)
    v = J(r) or {}
    S.eq("a conflict after the merge: exit 1, owner, no local check", (r.returncode, v.get("next"), w.ran()), (1, "owner", 0))
    S.ok("a conflict after the merge: the owner's reason says the default branch was merged", "after the merge of the default branch" in (v.get("why") or ""), repr(v.get("why")))
    stop_scenes()
    w = World(mergeable=False, project={"default_branch": "master"})
    r = w.final(R)
    v = J(r) or {}
    S.eq("the bare repository has no master to fetch: exit 1, owner, no local check", (r.returncode, v.get("next"), w.ran()), (1, "owner", 0))
    S.ok("the line says there is no origin/master", "no origin/master" in (v.get("why") or ""), repr(v.get("why")))
    stop_scenes()
    w = World(mergeable=False)
    r = w.final(R)
    v = J(r) or {}
    S.eq("no default branch known: exit 1, owner, no local check", (r.returncode, v.get("next"), w.ran()), (1, "owner", 0))
    S.ok("the line says the default branch is not known here", "not known" in (v.get("why") or ""), repr(v.get("why")))
    stop_scenes()


def case_by_hand(R, S):
    w = World()
    r = w.by_hand(R)
    S.eq("apex verify by hand: exit 0, the local checks ran", (r.returncode, w.ran()), (0, 1))
    S.eq("apex verify by hand pushes nothing", w.pushed(), "")
    S.eq("apex verify by hand asks GitHub nothing", w.calls(), [])
    S.eq("apex verify by hand writes the local row", [x["source"] for x in w.rows()], ["profile"])
    stop_scenes()


def case_verify_pr(R, S):
    """DTC-408: `apex verify --pr N` on a CI project reads CI's verdict at HEAD and posts it, and never pushes, opens a pull request or runs a local check (read-only: no `ci_gate.run`).
    A head with no finished run is exit 2 with nothing posted. A project with no CI, and `apex verify` without `--pr`, keep the local gate. Seen red on the code before:
      FAIL: verify --pr, green CI at HEAD: exit 0, no local check, nothing pushed, one comment: got (0, 1, '', 1), want (0, 0, '', 1)
      FAIL: verify --pr, no run at HEAD: exit 2, nothing posted, no local check: got (0, 1, 1), want (2, 0, 0)
    The comment names the origin's repository, as the head is read. Seen red:
      FAIL: verify --pr, green CI at HEAD: no pull request opened, no write to GitHub but the comment: got (..., ['api --method POST repos/{owner}/{repo}/issues/7/comments --input -']), want (..., ['api --method POST repos/example/toy/issues/7/comments --input -'])"""
    w = World(polls=[[run_of(101, "completed", "success")]], pr_head="head")
    r = w.pr(R)
    S.eq("verify --pr, green CI at HEAD: exit 0, no local check, nothing pushed, one comment", (r.returncode, w.ran(), w.pushed(), len(w.posted())), (0, 0, "", 1))
    S.eq("verify --pr, green CI at HEAD: the row is CI's", [x["source"] for x in w.rows()], ["ci"])
    S.ok("verify --pr, green CI at HEAD: the comment is CI's evidence line", "ci:%s:run-101=0" % CI in "".join(w.posted()), repr(w.posted()))
    S.ok("verify --pr, green CI at HEAD: the PR's head is asked of the origin's repository (R4), not gh's default", "api --method GET repos/example/toy/pulls/7" in w.calls(), "\n".join(w.calls()))
    S.eq("verify --pr, green CI at HEAD: no pull request opened, no write to GitHub but the comment",
         (w.gh_state().get("created"), [c for c in w.calls() if "--method POST" in c or "--method PATCH" in c]), ([], ["api --method POST repos/example/toy/issues/7/comments --input -"]))
    stop_scenes()
    w = World(polls=[[run_of(101, "completed", "failure")]], jobs={"101": [{"name": "unit", "conclusion": "failure"}]}, pr_head="head")
    r = w.pr(R)
    S.eq("verify --pr, red CI at HEAD: exit 1, no local check, nothing pushed, the comment says so", (r.returncode, w.ran(), w.pushed(), "ci:%s:run-101:unit=1" % CI in "".join(w.posted())), (1, 0, "", True))
    r = w.pr(R, "--json")
    ev = J(r) or {}
    S.eq("verify --pr --json: the documented shape, no urls", (r.returncode, sorted(ev)), (1, ["clean", "commands", "rc", "sha", "source"]))
    stop_scenes()
    w = World(polls=[[]], pr_head="head")
    r = w.pr(R)
    S.eq("verify --pr, no run at HEAD: exit 2, nothing posted, no local check", (r.returncode, len(w.posted()), w.ran()), (2, 0, 0))
    S.eq("verify --pr, no run at HEAD: nothing pushed, no row", (w.pushed(), w.rows()), ("", []))
    S.ok("verify --pr, no run at HEAD: a line says there is no finished run", "no finished run" in r.stderr, r.stderr)
    stop_scenes()
    w = World(polls=[[run_of(101, "in_progress")]], pr_head="head")
    r = w.pr(R)
    S.eq("verify --pr, a run still going: exit 2, nothing posted, no local check, nothing pushed", (r.returncode, len(w.posted()), w.ran(), w.pushed()), (2, 0, 0, ""))
    stop_scenes()
    w = World(polls=[[run_of(101, "completed", "cancelled")]], pr_head="head")
    r = w.pr(R)
    S.eq("verify --pr, a cancelled run: exit 2, nothing posted", (r.returncode, len(w.posted()), w.ran()), (2, 0, 0))
    stop_scenes()
    w = World(ci_file=False, pr_head="head")
    r = w.pr(R)
    S.eq("verify --pr, a project with no CI: the local checks run and the comment is posted", (r.returncode, w.ran(), len(w.posted()), [x["source"] for x in w.rows()]), (0, 1, 1, ["profile"]))
    stop_scenes()
    # the evidence is for the local HEAD: a pull request on GitHub whose head is another commit gets nothing posted (the row of this run stays), and a HEAD that moved while the checks ran
    # (exit 2, `clean` false) is not posted either. Seen red on the code before:
    #   FAIL: verify --pr, the pull request's head is not HEAD: exit 2, nothing posted: got (0, 1), want (2, 0)
    #   FAIL: verify --pr, HEAD moved while the checks ran: exit 2, nothing posted: got (2, 1), want (2, 0)
    w = World(polls=[[run_of(101, "completed", "success")]], pr_head="0" * 40)
    r = w.pr(R)
    S.eq("verify --pr, the pull request's head is not HEAD: exit 2, nothing posted", (r.returncode, len(w.posted())), (2, 0))
    S.ok("verify --pr, the pull request's head is not HEAD: the line names both", "0" * 40 in r.stderr and w.sc.head() in r.stderr and "nothing posted" in r.stderr, r.stderr)
    stop_scenes()
    w = World(ci_file=False, pr_head="head", project={"checks": ["git commit --allow-empty -q -m moved"]})
    r = w.pr(R)
    S.eq("verify --pr, HEAD moved while the checks ran: exit 2, nothing posted", (r.returncode, len(w.posted())), (2, 0))
    stop_scenes()
    w = World(polls=[[run_of(101, "completed", "success")]], pr_head="head")
    r = w.by_hand(R)
    S.eq("verify without --pr, CI project: the local gate, asks GitHub nothing", (r.returncode, w.ran(), w.calls()), (0, 1, []))
    stop_scenes()


def case_final_after_merge(R, S):
    w = World(polls=GREEN, sha="*")
    b = w.sc.agent("one", [("src/a.py", "a1\n", None)])
    r = w.final(R, b)
    v = J(r) or {}
    S.eq("a merge with --final: green on CI, no local check", (r.returncode, w.ran()), (0, 0))
    S.eq("the pushed head is the merge's", w.pushed(), v.get("head"))
    S.ok("the poll asks for the merge's sha", any("head_sha=%s&" % v.get("head") in c for c in w.calls()), "\n".join(w.calls()))
    stop_scenes()


def case_base_reuse(R, S):
    runs = os.path.join(helpers.mkdtemp("apex-runs-"), "runs")
    sc = PrepScene(recipe=[counting(runs)])
    other = "0" * 40
    ev = {"sha": other, "clean": True, "source": "ci", "commands": [{"cmd": "ci:%s:run-9" % CI, "rc": 0}], "rc": 0}
    state.append_audit(sc.part, "evidence", detail=json.dumps(ev), rc=0, sha=other)
    r = sc.prepare(R)
    S.eq("a green CI row of another sha is not the base's checks: the checks run", (r.returncode, ran(runs)), (0, 1))
    sc2 = PrepScene(recipe=[counting(runs, "y")])
    state.append_audit(sc2.part, "evidence", detail=json.dumps({"sha": sc2.head(), "clean": True, "source": "ci", "commands": [{"cmd": "ci:%s:run-9" % CI, "rc": 1}], "rc": 1}),
                       rc=1, sha=sc2.head())
    n = ran(runs)
    r = sc2.prepare(R)
    S.eq("a red CI row is not the base's checks: the checks run", (r.returncode, ran(runs)), (0, n + 1))
    sc3 = PrepScene(recipe=[counting(runs, "z")])
    ev = {"sha": sc3.head(), "clean": True, "source": "ci", "commands": [{"cmd": "ci:%s:run-9" % CI, "rc": 0}], "rc": 0}
    state.append_audit(sc3.part, "evidence", detail=json.dumps(ev), rc=0, sha=sc3.head())
    n = ran(runs)
    r = sc3.prepare(R)
    S.eq("a green CI row of the base stands in for its checks: none runs", (r.returncode, ran(runs)), (0, n))
    S.ok("and says it reused the record", "base checks: reused the passing record of %s" % sc3.head()[:7] in r.stderr, r.stderr)
    S.eq("it writes no second row", len(evidence_rows(sc3)), 1)
    sc5 = PrepScene(recipe=[counting(runs, "v")])
    ev = {"sha": sc5.head(), "clean": True, "source": "ci", "commands": [{"cmd": "ci:%s:run-9" % CI, "rc": 0}, {"cmd": "ci:%s:run-10" % CI, "rc": 1}], "rc": 0}
    state.append_audit(sc5.part, "evidence", detail=json.dumps(ev), rc=0, sha=sc5.head())
    n = ran(runs)
    r = sc5.prepare(R)
    S.eq("a CI row with a command that failed is not the base's checks: the checks run", (r.returncode, ran(runs)), (0, n + 1))
    sc4 = PrepScene(recipe=[counting(runs, "w")])
    ev = {"sha": sc4.head(), "clean": True, "source": "profile", "commands": [{"cmd": "something else", "rc": 0}], "rc": 0}
    state.append_audit(sc4.part, "evidence", detail=json.dumps(ev), rc=0, sha=sc4.head())
    n = ran(runs)
    r = sc4.prepare(R)
    S.eq("a green row of other checks that is not CI's still stands in for nothing", (r.returncode, ran(runs)), (0, n + 1))


CASES = [case_green, case_red, case_log_command, case_runs, case_quick_red, case_push_words, case_fallback, case_conflict, case_by_hand, case_verify_pr, case_final_after_merge, case_base_reuse]


if __name__ == "__main__":
    real = runner(ROOT)
    real.root = ROOT
    for case in CASES:
        case(real, s)
    s.done()
