#!/usr/bin/env python3
"""`apex wave --part-dir D --facts` (lib/apex/execute/facts.py): what a finished part left, in one short fixed shape, so no agent pipes
`apex wave --run R --json` through a one-liner of its own (research/context-helpers.md, candidate 1; owner decision D36).

A toy repo on master with a part folder in `.apex/`, an `evidence` row and a `stage` row with `filed:` entries written with
`state.append_audit`, and the files of the part's runs written by hand where `wave run` writes them (`<git common dir>/apex/runs/<R>/`):
`state.json` and one `<n>-<step>.json` per call. The real `bin/apex` runs every case.
"""
import json
import os
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import helpers  # noqa: E402

ROOT = helpers.ROOT
sys.path.insert(0, os.path.join(ROOT, "lib"))
from apex import state  # noqa: E402

s = helpers.Suite()


class Scene:
    def __init__(self):
        self.repo = helpers.toy_repo({"README": "toy\n", ".gitignore": ".apex/\n.claude/\n"})
        helpers.write(self.repo, ".claude/apex.json", json.dumps({"schema": 1, "project": {"checks": ["true"]}}))
        self.part = os.path.join(self.repo, ".apex", "milestones", "v1", "phases", "01-alpha")
        os.makedirs(self.part)
        self.head = helpers.git(self.repo, "rev-parse", "HEAD").strip()
        self.runs = os.path.join(self.repo, ".git", "apex", "runs")
        self.n = {}

    def run(self, name, started, run_state="done", why="the gate and the review passed"):
        folder = os.path.join(self.runs, name)
        os.makedirs(folder)
        helpers.write(folder, "state.json", json.dumps({
            "run": name, "branch": "master", "part_dir": self.part, "plane": "session", "pid": 1, "state": run_state, "step": "end",
            "workers": {}, "args": {"part_dir": self.part, "run": name}, "result": {"status": run_state, "why": why},
            "started": started}))
        return name

    def call(self, run, step, result, args=None, code=0):
        self.n[run] = self.n.get(run, 0) + 1
        helpers.write(os.path.join(self.runs, run), "%d-%s.json" % (self.n[run], step), json.dumps(
            {"step": step, "exit": code, "args": dict(args or {}, part_dir=self.part, run=run), "result": result}))

    def report(self, run, unit, could_not_run, attempt=1):
        """The kept report of a worker of the run, where `wave run` copies it, and the worker in the run's state."""
        folder = os.path.join(self.runs, run)
        st = json.load(open(os.path.join(folder, "state.json"), encoding="utf-8"))
        st["workers"]["%s/%d" % (unit, attempt)] = {"unit": unit, "worktree": os.path.join(self.repo, "gone"), "attempt": attempt}
        helpers.write(folder, "state.json", json.dumps(st))
        helpers.write(os.path.join(folder, "reports", unit if attempt == 1 else "%s.a%d" % (unit, attempt)), "report.json",
                      json.dumps({"status": "done", "could_not_run": could_not_run}))

    def evidence(self, rc=0):
        ev = {"sha": self.head, "clean": True, "source": "profile", "commands": [{"cmd": "true", "rc": rc}], "rc": rc}
        state.append_audit(self.part, "evidence", detail=json.dumps(ev), rc=rc, sha=self.head)

    def facts(self, *extra, cwd=None):
        return helpers.apex(cwd or self.repo, "wave", "--part-dir", self.part, "--facts", *extra)


def item(where, what, size="small"):
    return {"where": where, "what": what, "fix": "the fix", "size": size}


def full_scene():
    sc = Scene()
    r1 = sc.run("01-alpha-aaaaaaa-1", 1)
    sc.call(r1, "report", {"next": "merge", "outside": [item("src/b.py:4", "a small defect"), item("src/c.py:5", "another one")]},
            {"unit": "T1"})
    sc.call(r1, "report", {"next": "retry", "outside": [item("src/retry.py:1", "from a retried attempt")]}, {"unit": "T2"})
    sc.call(r1, "findings", {"next": "fix", "reported": 3, "fix": [{"id": "r1-F1", "severity": "high"}],
                             "consider": [{"id": "r1-F2", "file": "src/a.py", "line": 3, "claim": "a thing to think about", "severity": "low"}],
                             "note": [{"id": "r1-F3"}], "dismissed": [],
                             "file": [item("src/z.py", "a large defect", size="large") | {"where": "src/z.py:9"}],
                             "criteria": [{"id": "C1", "met": "yes", "evidence": "t.py exits 0"},
                                          {"id": "C2", "met": "no", "evidence": "the cap is not read"}]})
    sc.call(r1, "fix-round", {"ok": True, "rounds": "1/3", "why": "fixed the cap"})
    sc.call(r1, "integrate", {"ok": True}, {"findings": ["r1-F1"]})
    sc.call(r1, "integrate", {"ok": True, "verify": {"rc": 0}, "protected": ["hooks/x.sh"]}, {"final": True})
    r2 = sc.run("01-alpha-aaaaaaa-2", 2)  # a later run of the part: the earlier one's items are still listed beside its own
    sc.call(r2, "report", {"next": "merge", "outside": [item("src/later.py:1", "from the later run")]}, {"unit": "fix"})
    sc.call(r2, "integrate", {"ok": True, "verify": {"rc": 0}}, {"final": True})
    sc.evidence(0)
    state.append_audit(sc.part, "round", detail="use earlier", cwd=sc.repo)
    state.append_audit(sc.part, "stage", detail="reviewing part 1 filed: src/z.py:9 - TOY-7", cwd=sc.repo)
    return sc, r1


sc, r1 = full_scene()
r = sc.facts()
s.eq("facts, the whole output: exit", r.returncode, 0)
s.eq("facts, the whole output: stderr", r.stderr, "")
s.ok("facts: short (D35)", len(r.stdout.splitlines()) <= 20, "%d lines" % len(r.stdout.splitlines()))

s.ok("facts: an item of an attempt that did not merge is listed", "\noutside (4):\n" in r.stdout and "  src/retry.py:1 - from a retried attempt - the fix [not filed]\n" in r.stdout, r.stdout)
# Seen red with facts.py reading the newest run only:
#   FAIL: facts: the items of the earlier run and of the newer one are listed
s.ok("facts: the items of the earlier run and of the newer one are listed", "  src/b.py:4 - a small defect" in r.stdout and "  src/later.py:1 - from the later run" in r.stdout, r.stdout)
s.ok("facts: a large item shows the key it was filed under", "\nto file (1):\n  src/z.py:9 - a large defect - the fix [TOY-7]\n" in r.stdout, r.stdout)

# a run whose only attempt failed lists what it saw, and a second attempt that saw it in the same words adds no line; `not run` is for a run that read no report. Seen red:
#   FAIL: facts, the only attempts failed: their item shows, once: ... outside: not run (no executor report)
sf = Scene()
rf = sf.run("01-alpha-3333333-1", 1, run_state="failed", why="T1 failed: boom")
for _ in range(2):
    sf.call(rf, "report", {"next": "retry", "outside": [item("src/c.py:5", "another one")]}, {"unit": "T1"})
sf.evidence(1)
out = sf.facts().stdout
s.ok("facts, the only attempts failed: their item shows, once", "\noutside (1):\n  src/c.py:5 - another one - the fix [not filed]\n" in out, out)
su = Scene()
ru = su.run("01-alpha-4444444-1", 1, run_state="failed", why="executor did not return: T1")
su.call(ru, "report", {"next": "relaunch", "outside": None}, {"unit": "T1"})
su.call(ru, "report", {"next": "stop", "outside": None, "gap": "executor did not return: T1"}, {"unit": "T1"})
su.evidence(1)
out = su.facts().stdout
s.ok("facts, no report was read: `not run`, never `none`", "\noutside: not run (no executor report)\n" in out, out)

# the `filed:` entries: the four forms of a key, for both lists; an entry that cannot be read never takes the next one's key. Seen red:
#   FAIL: facts, filed: each entry gives its item its key, an unreadable one gives none: got ['no Linear', 'no Linear', ...], want ['#42', 'DTC-7', ...]
sx = Scene()
rx = sx.run("01-alpha-5555555-1", 1)
places = ["src/a.py:3", "src/b.py:9", "src/c.py:1", "src/d.py:2", "src/e.py:4", "src/f.py:5", "src/g.py:6"]
sx.call(rx, "report", {"next": "merge", "outside": [item(p, "w") for p in places]}, {"unit": "T1"})
sx.call(rx, "findings", {"next": "done", "file": [item("src/z.py:9", "large", size="large")]})
sx.evidence(0)
state.append_audit(sx.part, "stage", detail="executing filed: src/a.py:3 - #42; filed: src/b.py:9 - DTC-7", cwd=sx.repo)
state.append_audit(sx.part, "stage", detail="reviewing filed: src/c.py:1 - 43; filed: 2 private; filed: src/d.py:2 - owner/my.repo#44; filed: src/e.py:4 - soon; "
                   "filed: src/f.py:5 - 45 and more; filed: src/g.py:6 - owner/repo; filed: src/z.py:9 - #46", cwd=sx.repo)
out = sx.facts().stdout
s.eq("facts, filed: each entry gives its item its key, an unreadable one gives none", [x.rsplit(" [", 1)[1][:-1] for x in out.splitlines() if x.endswith("]") and " - the fix [" in x],
     ["#42", "DTC-7", "43", "owner/my.repo#44", "not filed", "not filed", "not filed", "#46"])

sn = Scene()
rn = sn.run("01-alpha-bbbbbbb-1", 1)
sn.call(rn, "report", {"next": "merge", "outside": [item("src/c.py:5", "another one")]}, {"unit": "T1"})
sn.call(rn, "integrate", {"ok": True, "verify": {"rc": 0}}, {"final": True})
sn.evidence(0)
out = sn.facts().stdout
s.ok("facts, a merged unit with no kept report: `not run` says so, never `none`", "\nnot run: T1: its report was not kept\n" in out, out)

# the gate: red evidence, and a run that merged and never ran its gate (green evidence of the head from elsewhere)
sr = Scene()
rr = sr.run("01-alpha-ccccccc-1", 1, run_state="failed", why="rounds ran out")
sr.call(rr, "integrate", {"ok": True, "verify": {"rc": 0}}, {"final": True})  # its own gate passed: the red is the evidence row's
sr.evidence(1)
r = sr.facts()
s.eq("facts, red evidence: exit", r.returncode, 1)
s.ok("facts, red evidence: the status and the gate lines", r.stdout.startswith("part 01-alpha: failed (run 01-alpha-ccccccc-1)")
     and "\ngate: fail: evidence %s true=1\n" % sr.head in r.stdout, r.stdout)

sg = Scene()
rg = sg.run("01-alpha-ddddddd-1", 1)
sg.call(rg, "integrate", {"ok": True, "merged": ["worktree-agent-x"], "verify": {"rc": 0}}, {"branches": ["worktree-agent-x"]})
sg.evidence(0)
r = sg.facts()
s.eq("facts, a run that merged and never ran the gate: exit", r.returncode, 1)
s.ok("facts, a run that merged and never ran the gate: the gate line says why", "gate: fail: run %s merged branches and never ran the gate" % rg in r.stdout, r.stdout)

# a clean close of a part: the closing run merged nothing and needed no gate of its own, so the gate is the newest run's that has one. Seen red:
#   FAIL: facts, a clean close after the part's run: the gate passes: ... gate: fail: run 01-alpha-7777777-2 has not run its gate and merged no worker's branch
sc2 = Scene()
rp = sc2.run("01-alpha-7777777-1", 1)
sc2.call(rp, "integrate", {"ok": True, "merged": ["worktree-agent-x"], "verify": {"rc": 0}}, {"final": True})
rc2 = sc2.run("01-alpha-7777777-2", 2)
sc2.call(rc2, "integrate", {"ok": True, "merged": []}, {"update": True})
sc2.call(rc2, "findings", {"next": "done", "criteria": [{"id": "C1", "met": "yes", "evidence": "e"}]})
sc2.evidence(0)
r = sc2.facts()
s.ok("facts, a clean close after the part's run: the gate passes", r.returncode == 0 and "\ngate: pass: " in r.stdout, r.stdout)
s.ok("facts, a clean close: the part line is the newest run's, and its criteria are gathered", "(run %s)" % rc2 in r.stdout and "\ncriteria: 1 checked, 0 not met\n" in r.stdout, r.stdout)
rc3 = sc2.run("01-alpha-7777777-3", 3)
sc2.call(rc3, "integrate", {"ok": True, "merged": ["worktree-agent-y"]}, {"branches": ["worktree-agent-y"]})
r = sc2.facts()
s.ok("facts, control: a newer run that merged and never ran the gate fails", r.returncode == 1 and "run %s merged branches and never ran the gate" % rc3 in r.stdout, r.stdout)

# only a run that ended `done` is passed over: a newer run that failed, was cut or still runs without reaching a gate decides. Seen red:
#   FAIL: facts, a newer run that ended failed with no gate of its own fails: ... gate: pass: evidence ... true=0
for state_ in ("failed", "needs-owner", "active"):
    sd2 = Scene()
    rp2 = sd2.run("01-alpha-8888888-1", 1)
    sd2.call(rp2, "integrate", {"ok": True, "merged": ["worktree-agent-x"], "verify": {"rc": 0}}, {"final": True})
    rd2 = sd2.run("01-alpha-8888888-2", 2, run_state=state_, why="the review was cut")
    sd2.call(rd2, "integrate", {"ok": True, "merged": []}, {"update": True})
    sd2.evidence(0)
    r = sd2.facts()
    s.ok("facts, a newer run that ended %s with no gate of its own fails" % state_,
         r.returncode == 1 and "gate: fail: run %s has not run its gate" % rd2 in r.stdout, r.stdout)

# only the newest run's state decides: a close that failed, followed by one that ended done, leaves the part's gate standing. Seen red:
#   FAIL: facts, a failed run between the gate and a clean close: the gate passes: ... gate: fail: run 01-alpha-9999999-2 has not run its gate and merged no worker's branch
sf = Scene()
rp3 = sf.run("01-alpha-9999999-1", 1)
sf.call(rp3, "integrate", {"ok": True, "merged": ["worktree-agent-x"], "verify": {"rc": 0}}, {"final": True})
for number, state_ in ((2, "failed"), (3, "done")):
    rf = sf.run("01-alpha-9999999-%d" % number, number, run_state=state_)
    sf.call(rf, "integrate", {"ok": True, "merged": []}, {"update": True})
sf.evidence(0)
r = sf.facts()
s.ok("facts, a failed run between the gate and a clean close: the gate passes", r.returncode == 0 and "\ngate: pass: " in r.stdout, r.stdout)

# a phase of several parts shares its branch: once another part or the close ran on it, a part's gate is judged at the commit its own final merge left. Seen red:
#   FAIL: facts, a later part moved the shared branch: the earlier part's gate passes: ... gate: fail: evidence ... true=0
sm = Scene()
rm1 = sm.run("01-alpha-6666666-1", 1)
sm.call(rm1, "integrate", {"ok": True, "head": sm.head, "merged": ["worktree-agent-x"], "verify": {"rc": 0}}, {"final": True})
sm.evidence(0)
helpers.git(sm.repo, "commit", "-q", "--allow-empty", "-m", "the next part")
r = sm.facts()
s.ok("facts, control: a commit after the gate with no later run fails", r.returncode == 1 and "\ngate: fail: " in r.stdout, r.stdout)
later = sm.run("02-beta-6666666-1", 2)


def place(run, part, checkout):
    """The run's state says it worked on the part folder `part` in the checkout `checkout`."""
    st = json.load(open(os.path.join(sm.runs, run, "state.json"), encoding="utf-8"))
    helpers.write(os.path.join(sm.runs, run), "state.json", json.dumps(dict(
        st, part_dir=os.path.join(os.path.dirname(sm.part), part), args=dict(st["args"], checkout=checkout))))


place(rm1, "01-alpha", sm.repo)
# a later run that did not move the branch (cut before any merge, a clean close) says nothing about the tip. Seen red:
#   FAIL: facts, control: a later run cut before any merge does not move the judgement: ... gate: pass (the branch is at 1f0c...): evidence ...
place(later, "02-beta", sm.repo)
r = sm.facts()
s.ok("facts, control: a later run cut before any merge does not move the judgement", r.returncode == 1 and "\ngate: fail: " in r.stdout, r.stdout)
sm.call(later, "integrate", {"ok": True, "merged": []}, {"update": True})
r = sm.facts()
s.ok("facts, control: a later clean close that merged nothing does not move the judgement", r.returncode == 1 and "\ngate: fail: " in r.stdout, r.stdout)
sm.call(later, "integrate", {"ok": True, "merged": ["worktree-agent-y"]}, {})
# every repository of a phase has the branch under the same name: a run in another one says nothing about this one's. Seen red:
#   FAIL: facts, control: a later run in another repository of the phase does not move the judgement: ... gate: pass: evidence ... true=0
place(later, "02-beta", helpers.toy_repo())
r = sm.facts()
s.ok("facts, control: a later run in another repository of the phase does not move the judgement", r.returncode == 1 and "\ngate: fail: " in r.stdout, r.stdout)
place(later, "02-beta", sm.repo)
r = sm.facts()
s.ok("facts, a later part moved the shared branch: the earlier part's gate passes", r.returncode == 0 and "\ngate: pass" in r.stdout, r.stdout)
# the commit made by hand between the part's gate and the later run was gated by nobody, and the line says where the branch is. Seen red:
#   FAIL: facts, the judged commit is not the tip: the gate line names the tip: ... gate: pass: evidence ... true=0
tip = helpers.git(sm.repo, "rev-parse", "HEAD").strip()
s.ok("facts, the judged commit is not the tip: the gate line names the tip", "\ngate: pass (the branch is at %s): evidence %s " % (tip[:8], sm.head) in r.stdout, r.stdout)
sm.n[later] -= 1  # in place of the merge of a worker: the default branch merged in by an update, which merges no worker's branch
sm.call(later, "integrate", {"ok": True, "merged": [], "moved": True}, {"update": True})
r = sm.facts()
s.ok("facts, a later update moved the shared branch: the earlier part's gate passes", r.returncode == 0 and "\ngate: pass (the branch is at " in r.stdout, r.stdout)
helpers.git(sm.repo, "reset", "-q", "--hard", "HEAD~1")
helpers.git(sm.repo, "commit", "-q", "--amend", "--allow-empty", "-m", "rewritten")
r = sm.facts()
s.ok("facts, control: a branch that no longer holds the gated commit fails", r.returncode == 1 and "\ngate: fail: " in r.stdout, r.stdout)

# a run that merged a report but never reviewed (cut, or none ran)
sv = Scene()
rv = sv.run("01-alpha-fffffff-1", 1, run_state="needs-owner", why="cut")
sv.call(rv, "report", {"next": "merge", "outside": [item("src/c.py:5", "another one")]}, {"unit": "T1"})
sv.evidence(0)
out = sv.facts().stdout
s.ok("facts, a run with no review: its executor's outside item still shows", "src/c.py:5 - another one - the fix [not filed]" in out, out)

# what the merged executors and fixers could not run is shown, with the run's own gaps. Seen red:
#   FAIL: facts, not run: each merged unit's own list, the newest attempt's, and no unmerged one: got 'not run: a gap of the run'
sk = Scene()
rk = sk.run("01-alpha-1111111-1", 1)
sk.call(rk, "report", {"next": "relaunch", "gap": "a gap of the run"}, {"unit": "T9"})
for unit, nxt in (("T1", "merge"), ("T2", "merge"), ("T3", "retry"), ("fix-1", "merge")):
    sk.call(rk, "report", {"next": nxt}, {"unit": unit})
sk.report(rk, "T1", ["from the first attempt"])
sk.report(rk, "T1", ["tests/test_a.py: Linux only", "x" * 300], attempt=2)
sk.report(rk, "T2", [])
sk.report(rk, "T3", ["from an unmerged report"])
sk.report(rk, "fix-1", "a string, not a list")
sk.evidence(0)
out = sk.facts().stdout
s.eq("facts, not run: each merged unit's own list, the newest attempt's, and no unmerged one",
     next((x for x in out.splitlines() if x.startswith("not run:")), out),
     "not run: a gap of the run; T1: tests/test_a.py: Linux only; T1: %s...; fix-1: a string, not a list" % ("x" * 153))
sk2 = Scene()
rk2 = sk2.run("01-alpha-2222222-1", 1)
sk2.call(rk2, "report", {"next": "merge"}, {"unit": "T1"})
sk2.report(rk2, "T1", [])
sk2.evidence(0)
s.ok("facts, not run: nothing listed is `none`", "\nnot run: none\n" in sk2.facts().stdout, sk2.facts().stdout)

# a run of the version before named a later attempt's copy `reports/<unit>-<k>/`: the record says where it is. Seen red:
#   FAIL: facts, not run: the copy the worker's record names is read: ... not run: T1: its report was not kept
so = Scene()
ro = so.run("01-alpha-2323232-1", 1)
so.call(ro, "report", {"next": "merge"}, {"unit": "T1"})
old = os.path.join(so.runs, ro, "reports", "T1-2")
helpers.write(old, "report.json", json.dumps({"status": "done", "could_not_run": ["from the old name"]}))
st = json.load(open(os.path.join(so.runs, ro, "state.json"), encoding="utf-8"))
st["workers"]["T1/2"] = {"unit": "T1", "worktree": os.path.join(so.repo, "gone"), "attempt": 2, "report": os.path.join(old, "report.json")}
helpers.write(os.path.join(so.runs, ro), "state.json", json.dumps(st))
so.evidence(0)
out = so.facts().stdout
s.ok("facts, not run: the copy the worker's record names is read", "\nnot run: T1: from the old name\n" in out, out)

# `.apex/` a link to a folder elsewhere: the run records the real path, the part is named through the link. Seen red:
#   FAIL: facts, a linked .apex/: the part named through the link finds its run: ... apex wave: no run of ...
if helpers.WINDOWS or helpers.can_symlink():
    sl = Scene()
    dot, away = os.path.join(sl.repo, ".apex"), os.path.join(os.path.realpath(helpers.toy_repo()), "docs")  # in git: the round cap is read from the folder
    named = sl.part
    shutil.move(dot, away)
    if helpers.WINDOWS:
        subprocess.run(["cmd", "/c", "mklink", "/J", dot, away], check=True, capture_output=True)
    else:
        os.symlink(away, dot)
    sl.part = os.path.realpath(named)
    rl = sl.run("01-alpha-3434343-1", 1)
    sl.call(rl, "integrate", {"ok": True, "merged": [], "verify": {"rc": 0}}, {"final": True})
    sl.evidence(0)
    r = helpers.apex(sl.repo, "wave", "--part-dir", named, "--facts")
    s.ok("facts, a linked .apex/: the part named through the link finds its run", r.returncode == 0 and "(run %s)" % rl in r.stdout, r.stdout + r.stderr)
else:
    helpers.not_run_case("facts in a linked .apex/", helpers.NO_LINK)

# no run, no evidence: exit 2 and a reason
se = Scene()
r = se.facts()
s.eq("facts, a part with no run: exit", r.returncode, 2)
s.ok("facts, a part with no run: the reason on stderr, nothing on stdout", r.stdout == "" and "no run" in r.stderr, r.stdout + r.stderr)

# usage
for label, args in (("with --run", ("--run", "R")), ("with --json", ("--json",))):
    r = sc.facts(*args)
    s.eq("facts %s: exit" % label, r.returncode, 2)
    s.ok("facts %s: usage on stderr" % label, "apex wave --part-dir D --facts" in r.stderr, r.stderr)
r = helpers.apex(sc.repo, "wave", "--facts")
s.eq("facts with no --part-dir: exit", r.returncode, 2)
# the old form is untouched
r = helpers.apex(sc.repo, "wave", "--run", r1, "--part-dir", sc.part, "--json")
s.ok("`wave --run R --json` is still there", json.loads(r.stdout).get("gate") in ("pass", "fail"), r.stdout + r.stderr)

# `--facts` compares the part folders as paths: it starts no program per run, however many runs there are. A part named from where one stands is found.
# Seen red while each run's part folder was resolved with git:
#   FAIL: facts: as many programs started beside 40 runs of another part: got ['exit 0 started 49'], want ['exit 0 started 9']
many = Scene()
r0 = many.run("01-alpha-1212121-1", 1)
many.call(r0, "integrate", {"ok": True, "merged": [], "verify": {"rc": 0}}, {"final": True})
many.evidence(0)
probe = ("import subprocess, sys\nsys.path.insert(0, %r)\nfrom apex.commands import wave\nstarted, real = [], subprocess.Popen.__init__\n"
         "def init(self, *a, **k):\n    started.append(1)\n    real(self, *a, **k)\nsubprocess.Popen.__init__ = init\n"
         "code = wave.do_facts(['--part-dir', %r, '--facts'])\nprint('exit', code, 'started', len(started))\n" % (os.path.join(ROOT, "lib"), many.part))


def started():
    return subprocess.run([sys.executable, "-c", probe], cwd=many.repo, env=helpers.clean_env(), capture_output=True, text=True).stdout.splitlines()[-1:]


alone = started()
for n in range(40):
    helpers.write(os.path.join(many.runs, "02-beta-1212121-%d" % n), "state.json", json.dumps(
        {"run": "02-beta-1212121-%d" % n, "branch": "other", "part_dir": os.path.join(os.path.dirname(many.part), "02-beta"), "state": "done", "started": n + 2}))
s.eq("facts: as many programs started beside 40 runs of another part", started(), alone)
below = many.facts().stdout.splitlines()[1:]  # the first line names the part as it was given
r = helpers.apex(many.part, "wave", "--part-dir", ".", "--facts")
s.eq("facts: a part named from inside its folder is the same part", (r.returncode, r.stdout.splitlines()[1:]), (0, below))

s.done()
