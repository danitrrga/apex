#!/usr/bin/env python3
"""`apex panel` prints, as one JSON, what the Orca sidebar shows for the workspace it runs in: the phase of that workspace, the roadmap,
the phase's newest run with each worker (unit, role, agent, model, state, start, worktree), the activity log newest first, and, on
request, the cost (`--cost`) and the phase's open pull requests (`--prs`).

Rules the test holds:
- The phase is the workspace's: a phase branch `apex/<milestone>-<NN>-...` names phase NN, a worker branch `apex-wt/<run>-<unit>` names the
  phase of that run, and anywhere else (the main checkout) it is the one open phase, or none with the open ones as `candidates`.
- The run is the phase's newest; each worker carries its model, agent, start and worktree, which `wave list --json` leaves out.
- The activity is the phase's audit rows and the run's worker starts, newest first, each with an ISO time.
- Without `--cost` and `--prs` neither is read (both null); `--prs` in a checkout with no GitHub origin gives `prs` null and says why
  in `prs_error`, never a traceback.
- It answers fast: the sidebar polls it.

Seen red before the command existed (exit 2, `apex panel` unknown):
  FAIL: main checkout, one open phase: exit 0 and JSON: got (2, False), want (0, True)
Control, the worker branch not followed (the `apex-wt/` rule removed from `_phase_of_branch`), seen red:
  FAIL: a worker's worktree (apex-wt/<run>-T1): its run's phase: got None, want '01-alpha'
Passing: python3 tests/test_panel.py
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import helpers  # noqa: E402

for _k in helpers.SESSION_VARS:
    os.environ.pop(_k, None)
s = helpers.Suite()
ENV = {k: "" for k in helpers.SESSION_VARS}
RUN = "01-alpha-abc1234-1"


def panel(cwd, *args):
    r = helpers.apex(cwd, "panel", *args, env=ENV)
    try:
        return r.returncode, json.loads(r.stdout), r
    except ValueError:
        return r.returncode, None, r


def iso(t):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))


repo = os.path.realpath(helpers.toy_repo({"README": "toy\n", ".gitignore": ".apex/\n",
                                          ".claude/apex.json": json.dumps({"schema": 1, "project": {"name": "toy", "default_branch": "master"}})}))
helpers.apex(repo, "phase", "new", "alpha", env=ENV)
phase = os.path.join(repo, ".apex", "milestones", "v1", "phases", "01-alpha")
s.ok("the toy phase was made", os.path.isdir(phase), phase)

# an audit row an hour ago, and a run of the phase with two workers
t0 = time.time() - 3600
with open(os.path.join(phase, "audit.tsv"), "a", encoding="utf-8", newline="\n") as f:
    f.write("%s\tstage\t\tpremortem\t\n" % iso(t0))
wt1 = os.path.join(repo, "..", "wt-T1")
state = {"run": RUN, "branch": "apex/v1-01-alpha", "part_dir": phase, "plane": "session", "pid": None, "state": "active", "step": "wave 1",
         "started": t0 + 60, "orca_run": "run_1", "args": {"waves": [{"n": 1, "tasks": [{"id": "T1"}, {"id": "T2"}]}], "done": []},
         "events": ["worker T1 started (executor, sonnet)"],
         "workers": {"T1": {"unit": "T1", "role": "executor", "agent": "claude", "model": "sonnet", "state": "running", "released": False,
                            "line": None, "started": t0 + 120, "worktree": wt1, "dispatch": "ctx_1"},
                     "T2": {"unit": "T2", "role": "executor", "agent": "claude", "model": "opus", "state": "succeeded", "released": True,
                            "line": "done T2", "started": t0 + 130, "worktree": wt1 + "2", "dispatch": "ctx_2"}}}
helpers.write(repo, ".git/apex/runs/%s/state.json" % RUN, json.dumps(state))

# ---- the main checkout, one open phase ----------------------------------------------------------------------------------
t = time.time()
rc, got, r = panel(repo)
took = time.time() - t
s.eq("main checkout, one open phase: exit 0 and JSON", (rc, got is not None), (0, True))
got = got or {}
s.eq("main checkout: the phase", (got.get("phase") or {}).get("name"), "01-alpha")
s.eq("main checkout: the project", got.get("project"), "toy")
s.eq("main checkout: the roadmap marks the phase current", [(p.get("name"), p.get("current")) for p in got.get("roadmap") or []], [("01-alpha", True)])
run = got.get("run") or {}
s.eq("the newest run of the phase", run.get("run"), RUN)
workers = {w.get("unit"): w for w in run.get("workers") or []}
s.eq("each worker: model, agent, role", [(u, workers[u].get("model"), workers[u].get("agent"), workers[u].get("role")) for u in sorted(workers)],
     [("T1", "sonnet", "claude", "executor"), ("T2", "opus", "claude", "executor")])
s.eq("each worker: its start and worktree", (workers.get("T1", {}).get("started"), workers.get("T1", {}).get("worktree")), (t0 + 120, wt1))
s.eq("the planned waves", run.get("waves"), [{"n": 1, "tasks": ["T1", "T2"]}])
acts = got.get("activity") or []
s.ok("activity: newest first", [a.get("at") for a in acts] == sorted((a.get("at") for a in acts), reverse=True), str(acts))
texts = " | ".join(a.get("text", "") for a in acts)
s.ok("activity: the audit row and the worker starts", "premortem" in texts and "T1 started" in texts and "T2 started" in texts, texts)
s.eq("without --cost and --prs: neither is read", (got.get("cost"), got.get("prs")), (None, None))
s.ok("it answers fast (under %.1f s)" % (3 * helpers.time_scale()), took < 3 * helpers.time_scale(), "%.2f s" % took)

# ---- --prs with no GitHub origin: null and a reason, no traceback ---------------------------------------------------------
rc, got, r = panel(repo, "--prs")
s.eq("--prs with no GitHub origin: exit 0, prs null", (rc, (got or {}).get("prs", "MISSING")), (0, None))
s.ok("--prs with no GitHub origin: prs_error says why", "origin" in ((got or {}).get("prs_error") or ""), str(got and got.get("prs_error")))
s.ok("--prs: no traceback", "Traceback" not in r.stderr, r.stderr[-300:])

# ---- --cost: the transcripts of a worker's worktree, priced --------------------------------------------------------------
claude = helpers.mkdtemp("apex-claude-")
key = __import__("re").sub(r"[^A-Za-z0-9]", "-", wt1)
helpers.write(claude, "projects/%s/s.jsonl" % key, json.dumps({"message": {"id": "m1", "model": "claude-sonnet-5-5", "usage": {
    "input_tokens": 1000000, "output_tokens": 0, "cache_read_input_tokens": 0, "cache_creation_input_tokens": 0}}}) + "\n")
r = helpers.apex(repo, "panel", "--cost", env=dict(ENV, CLAUDE_CONFIG_DIR=claude))
try:
    got = json.loads(r.stdout)
except ValueError:
    got = {}
s.eq("--cost: exit 0", r.returncode, 0)
per = ((got.get("cost") or {}).get("workers") or {})
s.eq("--cost: a worker's $ from its worktree's transcripts (1M input tokens of sonnet)", (per.get("T1") or {}).get("usd"), 2.0)
s.eq("--cost: a worker with no transcript is null, never $0", (per.get("T2") or {}).get("usd", "MISSING"), None)

# ---- a second open phase: the main checkout has none, the worktrees have theirs -------------------------------------------
helpers.apex(repo, "phase", "new", "beta", env=ENV)
rc, got, r = panel(repo)
s.eq("main checkout, two open phases: no phase", (got or {}).get("phase", "MISSING"), None)
s.eq("main checkout, two open phases: both are candidates", sorted((got or {}).get("candidates") or []), ["01-alpha", "02-beta"])

pwt = helpers.add_worktree(repo, "apex/v1-01-alpha")
rc, got, r = panel(pwt)
s.eq("the phase's worktree (apex/v1-01-alpha): that phase", ((got or {}).get("phase") or {}).get("name"), "01-alpha")

wwt = helpers.add_worktree(repo, "apex-wt/%s-T1" % RUN)
rc, got, r = panel(wwt)
s.eq("a worker's worktree (apex-wt/<run>-T1): its run's phase", ((got or {}).get("phase") or {}).get("name"), "01-alpha")

bwt = helpers.add_worktree(repo, "apex/v1-02-beta")
rc, got, r = panel(bwt)
s.eq("the other phase's worktree: that phase, and no run", (((got or {}).get("phase") or {}).get("name"), (got or {}).get("run", "MISSING")), ("02-beta", None))

# a heal keeps its run's part under .git/apex, not in a phase: its worker's worktree is answered as any other checkout. Red before:
#   FAIL: a heal worker's worktree: exit 0, no phase, the open ones as candidates: got (2, None, []), want (0, None, ['01-alpha', '02-beta'])
HRUN = "heal01-abc1234-1"
helpers.write(repo, ".git/apex/runs/%s/state.json" % HRUN, json.dumps(dict(state, run=HRUN, part_dir=os.path.join(repo, ".git", "apex", "heal01", "parts", "walk"))))
hwt = helpers.add_worktree(repo, "apex-wt/%s-T1" % HRUN)
rc, got, r = panel(hwt)
s.eq("a heal worker's worktree: exit 0, no phase, the open ones as candidates", (rc, (got or {}).get("phase"), sorted((got or {}).get("candidates") or [])),
     (0, None, ["01-alpha", "02-beta"]))

# a part right under a heal's folder is no phase, though a milestone is two folders above. Red before:
#   FAIL: a worker of a part under a heal's folder: exit 0, no phase, the open ones as candidates
URUN = "heal02-abc1234-1"
helpers.write(repo, ".git/apex/runs/%s/state.json" % URUN, json.dumps(dict(state, run=URUN, part_dir=os.path.join(repo, ".apex", "milestones", "v1", "heal", "02-x", "walk"))))
uwt = helpers.add_worktree(repo, "apex-wt/%s-T1" % URUN)
rc, got, r = panel(uwt)
s.eq("a worker of a part under a heal's folder: exit 0, no phase, the open ones as candidates", (rc, (got or {}).get("phase"), sorted((got or {}).get("candidates") or [])),
     (0, None, ["01-alpha", "02-beta"]))

# ---- the PR decisions, in process: which PRs are the phase's, and what the owner may press (review round 1, F1 F2) ----------------------
sys.path.insert(0, os.path.join(helpers.ROOT, "lib"))
from apex.commands import panel as panel_mod  # noqa: E402

rows = [{"number": n, "headRefName": h, "isCrossRepository": False} for n, h in ((1, "apex/v1-01-alpha"), (2, "apex/v1-01.1-part"), (3, "apex/v1-010-other"),
                                                         (4, "apex/v1-02-beta"), (5, "feature/x"), (6, "apex/sub/v1-01-alpha"))]
s.eq("the phase's PRs: its branch and its parts', not phase 010, another phase, a stray branch or a subproject's",
     [r["number"] for r in panel_mod._mine(rows, "apex/v1-01-alpha")], [1, 2])
s.eq("a subproject phase's PRs", [r["number"] for r in panel_mod._mine(rows, "apex/sub/v1-01-alpha")], [6])

# PR 18, S2: anyone can open a PR from a fork's branch of that name. Seen red before the fix: got [1, 2], want [1]
s.eq("a fork's PR is not the phase's, nor one that does not say where it is from",
     [r["number"] for r in panel_mod._mine([rows[0], dict(rows[1], isCrossRepository=True), {"number": 7, "headRefName": "apex/v1-01-alpha"}], "apex/v1-01-alpha")], [1])


def facts(**over):
    f = {"number": 7, "state": "open", "checks": (3, 3), "failed": [], "pending": [], "gate": ("success", "medium []: review record valid at abc"),
         "truncated": False, "required": True, "unread": False, "incomplete": False, "moved": False, "rows": [], "repo": ("o", "r"),
         "armed": False, "labels": set(), "merge_state": "CLEAN", "head": "a" * 40}
    f.update(over)
    return f


HELD = ("pending", "critical [area:security]: review record valid at abc; owner merges")
v = panel_mod._pr_view({"title": "t"}, facts())
s.eq("all green, not armed: the owner may arm or merge, with no --admin", (v["owner"], v["can_arm"], v["can_merge"], v["merge_needs_admin"]), (True, True, True, False))
v = panel_mod._pr_view({}, facts(gate=HELD))
s.eq("held for the owner, every check green: merge with --admin, never arm", (v["can_arm"], v["can_merge"], v["merge_needs_admin"], v["severity"]), (False, True, True, "critical"))
# Review round 1, F1: --admin would also skip a required check still running. Seen red before the fix (can_merge was True):
#   FAIL: held for the owner, a required check still running: no merge (the admin bypass would skip it): got True, want False
v = panel_mod._pr_view({}, facts(gate=HELD, checks=(2, 3), pending=["All checks"], merge_state="BLOCKED"))
s.eq("held for the owner, a required check still running: no merge (the admin bypass would skip it)", v["can_merge"], False)
# PR 18, S3: held for the owner is not reviewed. Seen red before the fix (can_merge was True for each but the last two):
for why, over, want in (
        ("the gate still owes a review", {"gate": ("pending", "critical [area:gate]: no review record; owner merges")}, False),
        ("the gate still owes reviewers", {"gate": ("pending", "critical [area:gate]: owes 2 reviewers of two families, 0 read so far; owner merges")}, False),
        ("a `review` label, and the gate has not posted", {"gate": None, "labels": {"review"}}, False),
        ("a `review` label, and a gate text nobody knows", {"gate": ("pending", ""), "labels": {"review"}}, False),
        ("no check has reported", {"gate": HELD, "checks": (0, 0), "required": False}, False),
        # as `pr wait` counts it. Seen red: FAIL: merge offered: only the gate is required, and it passed: got False, want True
        ("only the gate is required, and it passed", {"gate": HELD, "checks": (0, 0), "required": True}, True),
        ("no check has reported, not held", {"checks": (0, 0), "required": False}, False),
        ("a low change: CI alone is what the gate asks", {"gate": ("pending", "low [area:docs]: CI alone; owner merges")}, True),
        ("a `review` label on a reviewed PR", {"labels": {"review"}}, True)):
    s.eq("merge offered: %s" % why, panel_mod._pr_view({}, facts(**over))["can_merge"], want)
for listed, want in (("area:core, area:part-00, ...", ["area:core", "area:part-00"]), ("...", [])):
    v = panel_mod._pr_view({}, facts(gate=("pending", "critical [%s]: no review record; owner merges" % listed)))
    s.eq("`...` for the tags the status leaves out is no tag: [%s]" % listed, (v["severity"], v["tags"]), ("critical", want))
v = panel_mod._pr_view({}, facts(checks=(2, 3), failed=["lint"]))
s.eq("a failing check: neither arm nor merge", (v["can_arm"], v["can_merge"]), (False, False))

# ---- an author row is an identity, not an event (review round 1, F11) -------------------------------------------------------------
with open(os.path.join(phase, "audit.tsv"), "a", encoding="utf-8", newline="\n") as f:
    f.write("%s\tauthor\t\tperson@example.com A Person\t\n" % iso(time.time() - 30))
rc, got, r = panel(pwt)
s.ok("the activity leaves out author rows", not any("example.com" in a.get("text", "") for a in (got or {}).get("activity") or []), str(got and got.get("activity")))

# ---- a subproject: a worker branch keeps its phase's subproject (review round 1, F4) ----------------------------------------------
sub = os.path.realpath(helpers.toy_repo({"README": "toy\n", ".gitignore": ".apex/\n", "a/README": "a\n", ".claude/apex.json": json.dumps({
    "schema": 1, "project": {"name": "ws", "default_branch": "master", "repos": {"a": {"path": "a"}}}})}))
made = helpers.apex(sub, "phase", "new", "gamma", "--subproject", "a", env=ENV)
sphase = (made.stdout.strip().splitlines() or [""])[-1]
s.ok("the toy subproject phase was made", os.path.isdir(sphase), made.stdout + made.stderr)
SRUN = "01-gamma-abc1234-1"
helpers.write(sub, ".git/apex/runs/%s/state.json" % SRUN, json.dumps(dict(state, run=SRUN, part_dir=sphase, branch="apex/a/v1-01-gamma")))
swt = helpers.add_worktree(sub, "apex-wt/%s-T1" % SRUN)
rc, got, r = panel(swt)
s.eq("a subproject worker's worktree: its phase, its branch and its milestone's roadmap",
     (((got or {}).get("phase") or {}).get("name"), ((got or {}).get("phase") or {}).get("branch"), [x["name"] for x in (got or {}).get("roadmap") or []]),
     ("01-gamma", "apex/a/v1-01-gamma", ["01-gamma"]))

# ---- a protected default branch, `.apex/` tracked: the run names the phase in the phase's worktree, another checkout has its own copy (PR 18, F3) --------
prot = os.path.realpath(helpers.toy_repo({"README": "toy\n", "Shop/README": "a\n", ".claude/apex.json": json.dumps({
    "schema": 1, "project": {"name": "ws", "default_branch": "master", "default_branch_protected": True, "repos": {"Shop": {"path": "Shop"}}}})}))
at = ".apex/subprojects/Shop/milestones/v1/phases/01-delta"
helpers.write(prot, at + "/audit.tsv", "date\tkind\tsha\tdetail\trc\n%s\tstage\t\texecuting\t\n" % iso(t0))
top = ".apex/milestones/v1/phases/01-eps"
helpers.write(prot, top + "/audit.tsv", "date\tkind\tsha\tdetail\trc\n%s\tstage\t\texecuting\t\n" % iso(t0))
helpers.git(prot, "add", "-A")
helpers.git(prot, "commit", "-qm", "plan")
dwt = helpers.add_worktree(prot, "apex/Shop/v1-01-delta")
DRUN = "01-delta-abc1234-1"
helpers.write(prot, ".git/apex/runs/%s/state.json" % DRUN, json.dumps(dict(state, run=DRUN, part_dir=os.path.join(dwt, *at.split("/")), branch="apex/Shop/v1-01-delta")))
ERUN = "01-eps-abc1234-1"
helpers.write(prot, ".git/apex/runs/%s/state.json" % ERUN, json.dumps(dict(state, run=ERUN, part_dir=os.path.join(dwt, *top.split("/")), branch="apex/v1-01-eps")))
rc, got, r = panel(prot)
s.eq("protected: the main checkout shows the run of the phase's worktree", (((got or {}).get("phase") or {}).get("name"), ((got or {}).get("run") or {}).get("run")), ("01-eps", ERUN))
ewt = helpers.add_worktree(prot, "apex-wt/%s-T1" % DRUN)
rc, got, r = panel(ewt)
s.eq("protected: a subproject worker's worktree: its run, its phase's branch and roadmap, the phase current",
     (((got or {}).get("run") or {}).get("run"), ((got or {}).get("phase") or {}).get("branch"), [(x["name"], x["current"]) for x in (got or {}).get("roadmap") or []]),
     (DRUN, "apex/Shop/v1-01-delta", [("01-delta", True)]))

# ---- outside a repository: exit 2, no traceback --------------------------------------------------------------------------
nogit = helpers.mkdtemp_nogit()
r = helpers.apex(nogit, "panel", env=ENV)
s.eq("outside a repository: exit 2", r.returncode, 2)
s.ok("outside a repository: no traceback", "Traceback" not in r.stderr, r.stderr[-300:])

s.done()
