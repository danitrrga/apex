#!/usr/bin/env python3
"""`apex wave run`, part resume of test_wave_run.py: --resume, kept reports, the lock and release, liveness, settings, transcripts, review fixes, discovery (lib/apex/commands/wave.py, execute/run.py, execute/orca.py, execute/cleanup.py).

The toy world, its fake `orca` and the helpers are wave_run_world.py's; the rest of what the former single file said:

The command runs against a fake `orca` (tests/fake_orca.py) on a PATH of its own, which records every call with the Orca variables it
carried, refuses `worker-release` of a dispatch that is not settled (`dispatch_inactive`, as Orca does) and the creation flags beside
`--worktree path:`, and plays each worker at `worker-start`: it commits in the worktree and writes its report as an executor does. The
toy repos are test_wave_prepare.py's. Nothing here reads the real HOME, the real Orca or a real project.

Seen red before the code existed (python3 tests/test_wave_run.py, first lines; `apex wave run` was not a verb):
  FAIL: loop: exit: got 2, want 0 (stderr 'apex wave: unknown verb: run' ...)
  FAIL: loop: stdout is the result line: got '', want 'run <id> done: ...'

Orchestrator steering (`--orchestrator`; case_steer*; Orca 1.4.273 live probe), seen red on the code before it, each case's docstring has its lines:
  FAIL: a question reaches the orchestrator once -> 0 sends over many ticks: got 0, want 1
  FAIL: lines: the run is done -> usage: apex wave run --part-dir D ...
  FAIL: unreachable: needs-owner naming the address, exit 3 -> exit 2, got ''

Visible runs (case_own_terminal, case_fenced), seen red on the code before them (the first lines):
  FAIL: own terminal (success): no terminal was created -> got ['term_8']: got ['term_8'], want []
  FAIL: own terminal (success): run-create names the terminal of the environment: got ['term_8'], want ['term_ext']
  FAIL: fenced: the run stops needs-owner naming its closed terminal: got '... run <id> failed: orca: orca orchestration worker-start failed (exit 1): consumer_fenced: ...'
  FAIL: fenced: exit 3 -> exit 1: got 1, want 3
"""
import json
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import helpers  # noqa: E402
from test_wave_prepare import task  # noqa: E402
from wave_run_world import (ORCH, ROOT, T, WORLDS, WORLDS_LOCK, finish_run, journal_units, kill_group, line_of, orchestra, recorded, sent, start_run, units, wait_for, world)  # noqa: E402
from apex import sysutil  # noqa: E402

s = helpers.Suite()


def held_gate():
    """A part run ends at its gate and reviews nothing, so a run is cut during the gate. The project's one check passes the first time it runs (the base
    checks of `wave new`); the second time (the gate) it says so (`gating`) and waits for `go-gate`. (the check, the folder of the two files)"""
    d = helpers.mkdtemp("apex-gate-").replace(os.sep, "/")
    return ("if [ -f %s/seen ]; then touch %s/gating; while [ ! -f %s/go-gate ]; do sleep 0.1; done; else touch %s/seen; fi" % (d, d, d, d)), d


def gating(d):
    return os.path.exists(os.path.join(d, "gating"))


def case_resume(root, S):
    w = world(tasks=[task("T1", 1, ["src/a.py"])], behave={"units": {"T1": "later"}})
    p = subprocess.Popen(w.argv(root), cwd=w.cwd, env=w.env(APEX_RUN_LIMIT_S=str(60 * T)), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    w.procs.append(p)
    end = time.time() + 20 * T
    while time.time() < end and not (w.runs() and any(x.get("dispatch") for x in w.state(w.runs()[0])["workers"].values())):
        time.sleep(0.1)
    S.eq("resume: the first run started T1", units(w), ["T1"])
    helpers.deliberate_kill("resume case")
    p.kill()
    p.wait()
    run = w.runs()[0] if w.runs() else ""
    # a resumed run merges into whatever is checked out: on another branch it is refused before any step (CodeRabbit 4696262664).
    # Seen red on the code before the fix: FAIL: resume on another branch: exit 2, no step, no worker -> got (0, ...), want (2, ...)
    helpers.git(w.cwd, "checkout", "-q", "-b", "elsewhere")
    r = subprocess.run(w.argv(root, "--resume", run), cwd=w.cwd, env=w.env(), capture_output=True, text=True, timeout=120)
    S.eq("resume on another branch: exit 2, the branch named, no worker started", (r.returncode, "is on elsewhere" in r.stderr and "phase" in r.stderr, units(w)), (2, True, ["T1"]))
    helpers.git(w.cwd, "checkout", "-q", "phase")
    helpers.write(w.dir, "go-T1", "")
    r = subprocess.run(w.argv(root, "--resume", run), cwd=w.cwd, env=w.env(), capture_output=True, text=True, timeout=120)
    m = line_of(r)
    S.ok("resume: the run goes on to done", bool(m) and m.group(2) == "done" and m.group(1) == run, "got %r %r" % (r.stdout[-300:], r.stderr[-300:]))
    S.eq("resume: no worker the state already held is started again", units(w), ["T1"])
    S.ok("resume: every dispatch is released", all(d["released"] for d in w.dispatches().values()))


def case_resume_time_left(root, S):
    """A resumed run gives each worker the time it had left at the run's last write, which a polling run keeps fresh: the hours it was cut off do not count (#132).
    Seen red:
      FAIL: time left: a run that polls an unchanged worker keeps its last write fresh: got False, want True
      FAIL: time left: the worker is not over its limit after five hours cut off: got '... failed: T1 ran past its limit of 3600 s'"""
    w = world(tasks=[task("T1", 1, ["src/a.py"])], behave={"units": {"T1": "later"}})
    p = start_run(w, root, APEX_RUN_LIMIT_S="3600")
    wait_for(lambda: w.runs() and any(x.get("dispatch") for x in w.state(w.runs()[0])["workers"].values()) or p.poll() is not None)
    run = w.runs()[0]
    path = os.path.join(w.common, "apex", "runs", run, "state.json")
    old = time.time() - 100
    os.utime(path, (old, old))
    S.eq("time left: a run that polls an unchanged worker keeps its last write fresh", bool(wait_for(lambda: os.path.getmtime(path) > old + 50)), True)
    kill_group(p)
    st, cut = w.state(run), time.time() - 5 * 3600  # cut five hours ago, the worker 1000 s into its limit
    st["workers"]["T1/1"]["started"] = cut - 1000
    ended = dict(st["workers"]["T1/1"], unit="T0", dispatch="ctx_ended", worktree="/gone", started=cut - 3000, released=True, line="done")
    st["workers"]["T0/1"] = ended
    helpers.write(os.path.dirname(path), "state.json", json.dumps(st))
    os.utime(path, (cut, cut))
    p = start_run(w, root, "--resume", run, APEX_RUN_LIMIT_S="3600")
    wait_for(lambda: os.path.getmtime(path) > cut + 60 or p.poll() is not None)
    time.sleep(2 * T)  # several polls: the limit is judged on each
    helpers.write(w.dir, "go-T1", "")
    out, err = p.communicate(timeout=120)
    S.ok("time left: the worker is not over its limit after five hours cut off", p.returncode == 0, "got %r %r" % (out[-300:], err[-300:]))
    used = time.time() - w.state(run)["workers"]["T1/1"]["started"]
    S.ok("time left: it keeps the 1000 s it had used", 1000 <= used < 1300, "used %.0f s" % used)
    S.eq("time left: a worker that had ended keeps its own start", w.state(run)["workers"]["T0/1"]["started"], cut - 3000)


def case_resume_unpause_time_left(root, S):
    """A worker the run stopped at a pause is sent on with the clock the resume gave it, not with a whole limit (#132).
    Seen red: FAIL: unpause: the worker keeps its clock: got 1 want 0"""
    from apex.execute import run as run_mod
    r = object.__new__(run_mod.Run)
    r.folder, r.save, r.note, r.send_on = "", lambda: None, lambda line: None, lambda *a: "ctx_2"
    rec = {"unit": "T1", "dispatch": "ctx_1", "started": 123.0, "paused": True}
    r.unpause(rec)
    S.eq("unpause: the worker keeps its clock", (rec["dispatch"], rec["started"]), ("ctx_2", 123.0))


def case_resume_remove_keeps_last_write(root, S):
    """A `wave remove` that Orca does not answer leaves the run active: its rewrite of state.json does not move the run's last write, so a later resume still
    knows when the run was cut (#132).
    Seen red: FAIL: remove, no answer: the run's last write stands: got False, want True"""
    from apex.execute import cleanup, orca
    d = helpers.mkdtemp("apex-retire-")
    st = {"state": "active", "pid": 2 ** 22 + 1, "workers": {"T1/1": {"unit": "T1", "dispatch": "ctx_1", "released": False}}}
    path = os.path.join(d, "runs", "r-1", "state.json")
    os.makedirs(os.path.dirname(path))
    helpers.write(os.path.dirname(path), "state.json", json.dumps(st))
    os.utime(path, (1000, 1000))

    def silent(*a, **k):
        raise orca.OrcaError("no answer")
    saved = cleanup.config.apex_dir, orca.release, cleanup.sysutil.find_program
    cleanup.config.apex_dir, orca.release, cleanup.sysutil.find_program = lambda top: d, silent, lambda name: name
    try:
        hold, _ = cleanup.retire(d, "r-1")
    finally:
        cleanup.config.apex_dir, orca.release, cleanup.sysutil.find_program = saved
    S.eq("remove, no answer: the run stays active, marked", (hold, sysutil.read_json(path)["workers"]["T1/1"].get("paused")), (None, True))
    S.eq("remove, no answer: the run's last write stands", os.path.getmtime(path) == 1000, True)


def case_resume_order(root, S):
    """A wave whose two tasks reported in the reverse of plan order (T2 before T1) is resumed, once cut during the gate (DTC-190): the replay walks the
    tasks in plan order, so the journal's reports are matched by their unit, not by their position.
    Seen red on the code before the fix: FAIL: resume order: the resumed run goes on to done: got '... run 01-alpha-<sha>-1 failed: the journal of run
      01-alpha-<sha>-1 has `wave report` at step 0 and the run now makes `wave report`: it cannot be resumed' ''"""
    gate, gd = held_gate()
    w = world(cap=2, tasks=[task("T1", 1, ["src/a.py"]), task("T2", 1, ["src/b.py"])], recipe=[gate], behave={"units": {"T1": "later", "T2": "later"}})
    p = start_run(w, root, APEX_RUN_LIMIT_S=str(60 * T))
    S.ok("resume order: both tasks were started", bool(wait_for(lambda: len(units(w)) == 2 or p.poll() is not None)) and p.poll() is None, "units %r" % units(w))
    helpers.write(w.dir, "go-T2", "")
    wait_for(lambda: journal_units(w) == ["T2"] or p.poll() is not None)
    helpers.write(w.dir, "go-T1", "")
    wait_for(lambda: gating(gd) or p.poll() is not None, secs=60 * T)  # a bound, not a pace: about 20 s to reach the gate on Windows
    S.eq("resume order: the first run's reports came T2 then T1, and it was cut during the gate", (journal_units(w), units(w), p.poll()), (["T2", "T1"], ["T1", "T2"], None))
    kill_group(p)
    run = w.runs()[0] if w.runs() else ""
    helpers.write(gd, "go-gate", "")
    r = w.run("--resume", run, root=root, APEX_RUN_LIMIT_S=str(60 * T))
    m = line_of(r)
    S.ok("resume order: the resumed run goes on to done", bool(m) and m.group(2) == "done" and m.group(1) == run, "got %r %r" % (r.stdout[-300:], r.stderr[-300:]))
    S.eq("resume order: no worker the state already held is started again", units(w), ["T1", "T2"])
    S.eq("resume order: each report is in the journal once, in the order the first run made them", journal_units(w), ["T2", "T1"])


def case_report_kept(root, S):
    """A run's reports outlive its worktrees (DTC-190): each worker's report.json is copied into the run's folder (`runs/<R>/reports/<unit>/report.json`)
    when the worker is released, before the cleanup removes its worktree, so a run cut during its work keeps the workers' evidence. A part run reviews nothing, so here the
    executor runs past its limit (its report is kept as it is stopped); the run ends failed.
    Seen red on the code before the fix: FAIL: report kept: r1's report.json is in the run's folder, as the reviewer wrote it: got None, want {...}"""
    w = world(tasks=[task("T1", 1, ["src/a.py"])], behave={"units": {"T1": "later"}})
    r = w.run(root=root)
    m = line_of(r)
    S.ok("report kept: the run ends failed, the executor past its limit", bool(m) and m.group(2) == "failed" and "T1 ran past its limit" in m.group(3), "got %r %r" % (r.stdout[-300:], r.stderr[-300:]))
    if not m:
        return
    run = m.group(1)
    wts = {x["unit"]: x["worktree"] for x in w.starts()}
    S.ok("report kept: the executor's worktree stays (its commits are not merged), the report is kept beside it", bool(wts.get("T1")) and os.path.exists(wts["T1"]), "worktrees %r" % wts)

    def kept(unit):
        try:
            with open(os.path.join(w.common, "apex", "runs", run, "reports", unit, "report.json"), encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            return None
    got = kept("T1")
    S.eq("report kept: T1's report.json is in the run's folder, as the executor wrote it", got and got.get("status"), "done")
    S.eq("report kept: the state names where each was kept", sorted(os.path.relpath(x["report"], os.path.join(w.common, "apex", "runs", run)).replace(os.sep, "/")
                                                                 for x in w.state(run)["workers"].values() if x.get("report")),
         ["reports/T1/report.json"])


def case_resume_retry(root, S):
    """A wave whose second task in plan order reported first with a retry (its `wave fix` lies between the reports in the journal) is resumed (DTC-190 review):
    the replay finds T1's report past T2's `wave fix`, and T2's `wave fix` is still replayed in its turn, not made again.
    Seen red on the code before the fix: FAIL: resume retry: the resumed run goes on to done: got '... failed: the journal of run ... has `wave report` at step 0
      and the run now makes `wave report`: it cannot be resumed'"""
    gate, gd = held_gate()
    w = world(cap=2, tasks=[task("T1", 1, ["src/a.py"]), task("T2", 1, ["src/b.py"])], recipe=[gate],
              behave={"units": {"T1": "later", "T2": ["failed-report", "ok"]}})
    p = start_run(w, root, APEX_RUN_LIMIT_S=str(60 * T))
    wait_for(lambda: journal_units(w) == ["T2", "T2"] or p.poll() is not None)
    helpers.write(w.dir, "go-T1", "")
    wait_for(lambda: gating(gd) or p.poll() is not None, secs=60 * T)  # a bound, not a pace: about 20 s to reach the gate on Windows
    S.eq("resume retry: the first run's reports came T2 (retry), T2, then T1, and it was cut during the gate", (journal_units(w), units(w), p.poll()),
         (["T2", "T2", "T1"], ["T1", "T2", "T2"], None))
    kill_group(p)
    run = w.runs()[0] if w.runs() else ""
    fixes = [x["words"][:2] for x in w.state(run)["steps"]].count(["wave", "fix"]) if run else None
    helpers.write(gd, "go-gate", "")
    r = w.run("--resume", run, root=root, APEX_RUN_LIMIT_S=str(60 * T))
    m = line_of(r)
    S.ok("resume retry: the resumed run goes on to done", bool(m) and m.group(2) == "done" and m.group(1) == run, "got %r %r" % (r.stdout[-300:], r.stderr[-300:]))
    S.eq("resume retry: no worker the state already held is started again", units(w), ["T1", "T2", "T2"])
    S.eq("resume retry: the journal's reports and its one `wave fix` are each there once", (journal_units(w), fixes,
         [x["words"][:2] for x in w.state(run)["steps"]].count(["wave", "fix"])), (["T2", "T2", "T1"], 1, 1))


def case_resume_retry_mirror(root, S):
    """The mirror of case_resume_retry (DTC-190, second review): the task replayed out of order is the one that retried. T2 reports first, then T1 reports a retry
    (its reply held back by the fake's `reply_delay`), its `wave fix`, its second attempt. On resume T1's report and its `wave fix` are both found past T2's report.
    The cut waits for the gate's own marker file, so it falls where the run is held and nowhere else.
    Seen red on the code before the one rule: FAIL: resume retry mirror: the resumed run goes on to done: got '... failed: the journal of run ... has `wave report`
      at step 0 and the run now makes `wave fix`: it cannot be resumed'"""
    gate, gd = held_gate()
    w = world(cap=2, tasks=[task("T1", 1, ["src/a.py"]), task("T2", 1, ["src/b.py"])], recipe=[gate],
              behave={"units": {"T1": [{"mode": "failed-report", "reply_delay": 1.0 * T}, "ok"], "T2": "ok"}})
    p = start_run(w, root, APEX_RUN_LIMIT_S=str(60 * T), APEX_RUN_IDLE_S=str(4 * T))
    wait_for(lambda: gating(gd) or p.poll() is not None, secs=60 * T)  # a bound, not a pace: about 20 s to reach the gate on Windows
    S.eq("resume retry mirror: the first run's reports came T2, T1 (retry), T1, and it was cut during the gate", (journal_units(w), units(w), p.poll()),
         (["T2", "T1", "T1"], ["T1", "T2", "T1"], None))
    kill_group(p)
    run = w.runs()[0] if w.runs() else ""
    helpers.write(gd, "go-gate", "")
    r = w.run("--resume", run, root=root, APEX_RUN_LIMIT_S=str(60 * T))
    m = line_of(r)
    S.ok("resume retry mirror: the resumed run goes on to done", bool(m) and m.group(2) == "done" and m.group(1) == run, "got %r %r" % (r.stdout[-300:], r.stderr[-300:]))
    S.eq("resume retry mirror: no worker the state already held is started again", units(w), ["T1", "T2", "T1"])
    S.eq("resume retry mirror: the journal's reports and its one `wave fix` are each there once",
         (journal_units(w), [x["words"][:2] for x in w.state(run)["steps"]].count(["wave", "fix"]) if run else None), (["T2", "T1", "T1"], 1))


def cut_start(root, S, label, **behave):
    """A run cut while Orca starts T1: its worktree is made and recorded, no worker is. (the world, the run, the record of the worktree)"""
    w = world(tasks=[task("T1", 1, ["src/a.py"])], behave=dict({"units": {}}, **behave))
    p = start_run(w, root, APEX_RUN_LIMIT_S=str(60 * T))
    got = wait_for(lambda: os.path.exists(os.path.join(w.dir, "hung-T1")) or p.poll() is not None)
    S.ok("%s: the first run is cut while Orca starts T1" % label, bool(got) and p.poll() is None, "run exited %r before Orca hung the start" % p.poll())
    kill_group(p)
    run = w.runs()[0] if w.runs() else ""
    st = w.state(run) if run else {}
    S.eq("%s: T1's worktree is made and recorded, no worker is" % label, (sorted(x["unit"] for x in st.get("worktrees", [])), sorted(st.get("workers", {}))), (["T1"], []))
    return w, run, (st.get("worktrees") or [{}])[0]


def resumed(w, root, S, label, run, started):
    """The end of the resumed run: (status, why, stdout). Whatever it is, Orca started `started` workers in all and never two in one worktree."""
    r = w.run("--resume", run, root=root, APEX_RUN_LIMIT_S=str(60 * T))
    where = [x["worktree"] for x in w.starts()]
    S.eq("%s: workers started, and the worktrees they got" % label, (len(where), len(set(where))), (started, started))
    m = line_of(r)
    return (m.group(2), m.group(3), r.stdout) if m else (None, r.stderr[-300:], r.stdout)


def case_resume_cut_start(root, S):
    """A run cut while Orca starts a worker carries on when resumed. Orca lists no worker in the recorded worktree (`start_hang`): the worktree is removed and the start is made in a new one.
    Orca lists one (`start_lost`: the start took effect and only its answer was lost): it is the worker of this launch, and nothing is started.
    Seen red while the resume refused both:
      FAIL: cut start: the resumed run is done: got 'failed', want 'done'
      FAIL: lost answer: the resumed run is done: got 'failed', want 'done'
    and while the new worktree took the free name of the removed one, where a start still under way would land:
      FAIL: cut start: the new worktree has a path and a branch of its own: got (False, False), want (True, True)"""
    w, run, old = cut_start(root, S, "cut start", start_hang=["T1"])
    status, why, _ = resumed(w, root, S, "cut start", run, 1)
    S.eq("cut start: the resumed run is done", status, "done")
    S.eq("cut start: the old worktree is removed before the new one is made", [c.get("removed") or c.get("created") for c in w.calls() if c.get("removed") or c.get("created")][:3], [old.get("id"), old.get("id"), "wt_2"])
    new = w.state(run)["worktrees"][-1]
    S.eq("cut start: the new worktree has a path and a branch of its own", (new["path"] != old.get("path"), new["branch"] != old.get("branch")), (True, True))
    S.eq("cut start: the spec and the worker are attempt 1's", (sorted(os.listdir(os.path.join(w.common, "apex", "runs", run, "specs"))), sorted(w.state(run)["workers"])), (["T1-1.md"], ["T1/1"]))

    w, run, old = cut_start(root, S, "lost answer", start_lost=["T1"])
    status, why, _ = resumed(w, root, S, "lost answer", run, 1)
    S.eq("lost answer: the resumed run is done", status, "done")
    rec, start = w.state(run)["workers"].get("T1/1") or {}, w.starts()[0]
    S.eq("lost answer: the worker taken back is the one Orca started", [rec.get(x) for x in ("dispatch", "worktree", "agent", "model", "released")],
         [start["dispatch"], old.get("path"), start["agent"], start["model"], True])


def case_resume_cut_removal(root, S):
    """The resume itself was killed after Orca removed the cut start's worktree and before the state said so: the path is gone, which counts as removed, and the branch Orca kept goes too.
    Seen red while Orca was asked to remove it again: FAIL: cut removal: the resumed run is done: got 'failed', want 'done'"""
    w, run, old = cut_start(root, S, "cut removal", start_hang=["T1"])
    orchestra(w, "worktree", "rm", "--worktree", "id:" + old["id"])
    held = lambda: helpers.git(w.repo, "branch", "--list", old["branch"]).strip()
    S.ok("cut removal: the worktree is gone and its branch is not (control)", not os.path.exists(old["path"]) and bool(held()), held())
    status, why, _ = resumed(w, root, S, "cut removal", run, 1)
    S.eq("cut removal: the resumed run is done", status, "done")
    S.eq("cut removal: the branch is gone", held(), "")


def case_resume_start_unsure(root, S):
    """Orca does not say whether a start took effect (here it did): `outcome_unknown` with exit 1, or a CLI that died with no JSON. The run pauses, and the resume takes the worker back.
    Seen red while it ended the run: FAIL: start unsure (outcome_unknown): the run pauses, resumable: got (1, 'failed', 'failed'), want (3, 'needs-owner', 'active')
    and while any exit 1 was a refusal: FAIL: start unsure (died): the run pauses, resumable: got (1, 'failed', 'failed'), want (3, 'needs-owner', 'active')"""
    for how in ("outcome_unknown", "died"):
        label = "start unsure (%s)" % how
        w = world(tasks=[task("T1", 1, ["src/a.py"])], behave={"units": {}, "start_unsure": {"T1": how}})
        r = w.run(root=root)
        m, run = line_of(r), (w.runs() or [""])[0]
        S.eq("%s: the run pauses, resumable" % label, (r.returncode, m and m.group(2), w.state(run)["state"]), (3, "needs-owner", "active"))
        S.ok("%s: it says why" % label, bool(m) and "the start of T1" in m.group(3) and "--resume %s" % run in m.group(3), r.stdout[-400:])
        status, why, _ = resumed(w, root, S, label, run, 1)
        S.eq("%s: the resumed run is done" % label, status, "done")


def case_resume_cut_start_branch(root, S):
    """The branch of the cut start is still there, so the new worktree gets another one: a cut inside `worktree create` left a worktree nobody recorded (the record has no path), or
    the removal kept a branch that holds a commit. The run's lines name it.
    Seen red while the resume refused both, and then with the taken branch asked for again:
      FAIL: no path yet: the resumed run is done: got 'failed', want 'done'
      FAIL: branch kept: the resumed run is done: got 'failed', want 'done'"""
    for label in ("no path yet", "branch kept"):
        w, run, old = cut_start(root, S, label, start_hang=["T1"])
        if label == "no path yet":
            path = os.path.join(w.common, "apex", "runs", run, "state.json")
            st = w.state(run)
            st["worktrees"][0].update(path=None, id=None)
            helpers.write(os.path.dirname(path), "state.json", json.dumps(st))
        else:
            helpers.git(old["path"], "commit", "-q", "--allow-empty", "-m", "left behind")
        status, why, said = resumed(w, root, S, label, run, 1)
        S.eq("%s: the resumed run is done" % label, status, "done")
        S.ok("%s: the new worktree has a path of its own" % label, os.path.basename(w.starts()[0]["worktree"]) == "01-T1-r1", w.starts()[0]["worktree"])
        S.ok("%s: a line names the branch left" % label, any(old["branch"] in x and "T1" in x for x in said.splitlines()), said[-600:])


def case_resume_cut_start_closed(root, S):
    """What Orca does not say for sure fails closed, with the reason: no second worktree and no second worker beside one that may live (`start_lost`: it does).
    An Orca that is restarting when asked to remove the worktree pauses the run again.
    Seen red while it was refused too: FAIL: closed (rm_fail): needs-owner, and why: got ('failed', '... no second worktree is made ... runtime_unavailable: Orca is restarting')
    Seen red while the refusal gave no reason: FAIL: closed (list_fail): failed, and why: got ('failed', '... then start the part again)')
    and with the list of the new Orca run believed: FAIL: closed (run_use_fail): workers started, and the worktrees they got: got (2, 1), want (1, 1)"""
    for cut, behave, reason in (("start_hang", {"rm_fail": "runtime_unavailable: Orca is restarting"}, "--resume"),
                                ("start_lost", {"list_fail": "the list broke"}, "the list broke"), ("start_lost", {"list_next": True}, "more than one page"),
                                ("start_lost", {"list_bare": True}, "does not say its worktree"), ("start_lost", {"run_use_fail": True}, "could not be bound again"),
                                ("start_hang", {"rm_fail": "a session is live there"}, "a session is live there")):
        label = "closed (%s)" % list(behave)[0]
        w, run, old = cut_start(root, S, label, **{cut: ["T1"]})
        w.behave.update(behave)
        w.set_behave()
        status, why, _ = resumed(w, root, S, label, run, 1 if cut == "start_lost" else 0)
        end = ("needs-owner", False) if reason == "--resume" else ("failed", True)
        S.ok("%s: %s, and why" % (label, end[0]), (status, "no worker is" in why) == end and reason in why, "got %r" % ((status, why),))
        S.eq("%s: no second worktree" % label, len([c for c in w.calls() if c.get("created")]), 1)


def case_replay_merge_fence(root, S):
    """The replay never looks past a `wave merge` (DTC-190, second review): with the journal [report T1, merge, report T2, merge], a run that now makes T2's report
    where the journal holds the first merge cannot be resumed, though an identical report lies past that merge; the same journal replayed in its own order passes.
    Seen red on the code before the one rule: FAIL: merge fence: a report asked at a merge entry cannot be resumed: got 'replayed entry 2', want 'cannot be resumed'"""
    from apex.execute import run as run_mod

    def words(*w):
        return ["wave"] + list(w)
    journal = [{"words": words("report", "--unit", "T1"), "rc": 0, "result": {"n": 0}}, {"words": words("merge", "--branches", "a"), "rc": 0, "result": {"n": 1}},
               {"words": words("report", "--unit", "T2"), "rc": 0, "result": {"n": 2}}, {"words": words("merge", "--branches", "b"), "rc": 0, "result": {"n": 3}}]

    def replay(calls):
        r = run_mod.Run.__new__(run_mod.Run)
        r.run, r.seq, r.taken, r.st = "R-1", 0, set(), {"steps": [dict(x) for x in journal]}
        got = []
        try:
            for c in calls:
                got.append("replayed entry %d" % r.step(*c)[1]["n"])
        except run_mod.Stop as e:
            got.append("cannot be resumed" if "cannot be resumed" in e.reason else e.reason)
        return got

    S.eq("merge fence: a report asked at a merge entry cannot be resumed", replay([journal[0]["words"], journal[2]["words"]])[-1], "cannot be resumed")
    S.eq("merge fence: the journal replayed in its own order passes", replay([x["words"] for x in journal]), ["replayed entry %d" % k for k in range(4)])


def case_report_contained(root, S):
    """`keep_report` copies only a report.json whose real path stays in the worker's worktree (report.read_report_json's rule)
    (DTC-190 review): a `.apex-agent/<run>` that is a link (a symlink, or an NTFS junction on Windows) to a folder outside is not followed; a plain report is copied.
    Seen red on the code before the fix: FAIL: contained: a report behind a linked .apex-agent/<run> is not copied: got True, want False"""
    import types
    from apex.execute import run as run_mod
    run = "01-alpha-0000000-1"
    base = helpers.mkdtemp("apex-keep-")

    def keep(wt, unit):
        ns = types.SimpleNamespace(run=run, folder=os.path.join(base, "runfolder-%s" % unit), st={})
        rec = {"worktree": wt, "unit": unit}
        run_mod.Run.keep_report(ns, rec)
        return ns, rec, os.path.join(ns.folder, "reports", unit, "report.json")

    wt = os.path.join(base, "wt", "%s-T1" % run)
    helpers.write(os.path.join(wt, ".apex-agent", run, "T1"), "report.json", json.dumps({"status": "done"}))
    ns, rec, dest = keep(wt, "T1")
    S.ok("contained: a plain report is copied and named", os.path.isfile(dest) and rec.get("report") == dest and not ns.st.get("report_errors"), "rec %r st %r" % (rec, ns.st))

    outside = os.path.join(base, "outside")
    helpers.write(os.path.join(outside, "T3"), "report.json", json.dumps({"status": "secret"}))
    lwt = os.path.join(base, "wt", "%s-T3" % run)
    os.makedirs(os.path.join(lwt, ".apex-agent"))
    link = os.path.join(lwt, ".apex-agent", run)
    if helpers.can_symlink():
        os.symlink(outside, link, target_is_directory=True)
    elif sysutil.WINDOWS:
        subprocess.run(["cmd", "/c", "mklink", "/J", link, outside], capture_output=True)
    if not os.path.isdir(link):
        helpers.not_run_case("contained: a report behind a linked .apex-agent/<run>", helpers.NO_LINK)
        return
    ns, rec, dest = keep(lwt, "T3")
    S.eq("contained: a report behind a linked .apex-agent/<run> is not copied", os.path.exists(dest), False)


def case_released_report_kept(root, S):
    """A worker already released with no report kept, as `wave remove` leaves one in a run that stays active, has its report kept when the run releases it, before the cleanup removes
    its worktree. A report kept under an earlier dispatch is not its report. Seen red:
    FAIL: released: the report is kept: got None, want {'status': 'done'}
    FAIL: released: the report is kept: got {'status': 'rejected'}, want {'status': 'done'}"""
    from apex.execute import run as run_mod
    r = object.__new__(run_mod.Run)
    r.st, r.run, r.folder, r.save = {}, "r-1", helpers.mkdtemp("apex-folder-"), lambda: None
    wt = os.path.realpath(helpers.mkdtemp("apex-released-"))
    rec = {"unit": "T1", "dispatch": "ctx_1", "released": True, "worktree": wt, "attempt": 1}

    def release_reporting(status):
        helpers.write(os.path.join(wt, ".apex-agent", "r-1", "T1"), "report.json", json.dumps({"status": status}))
        r.release(rec)
    release_reporting("rejected")
    r.new_dispatch(rec, "ctx_2")  # sent on, as a repair does, then released by a `wave remove`
    rec["released"] = True
    release_reporting("done")
    kept = None
    if rec.get("report"):
        with open(rec["report"], encoding="utf-8") as f:
            kept = json.load(f)
    S.eq("released: the report is kept", kept, {"status": "done"})


def case_dropped_report_kept(root, S):
    """A run dropped by `wave remove` after a worker was sent on keeps what it wrote since: the copy in the run's folder is then an earlier dispatch's, and the record
    names none. A copy the record names stands. Seen red: FAIL: dropped: the report written since the repair is kept: got {'status': 'rejected'}, want {'status': 'done'}"""
    from apex.execute import run as run_mod
    top = helpers.toy_repo({"README": "toy\n"})
    wt = os.path.realpath(helpers.mkdtemp("apex-dropped-"))
    folder = os.path.join(run_mod.runs_folder(top), "r-1")
    copy = os.path.join(folder, "reports", "T1", "report.json")
    for label, named, want in (("the report written since the repair is kept", None, "done"), ("a copy the record names stands", copy, "rejected")):
        helpers.write(os.path.join(wt, ".apex-agent", "r-1", "T1"), "report.json", json.dumps({"status": "done"}))
        helpers.write(os.path.dirname(copy), "report.json", json.dumps({"status": "rejected"}))
        helpers.write(folder, "state.json", json.dumps({"workers": {"T1": {"unit": "T1", "worktree": wt, "attempt": 1, "report": named}}}))
        run_mod.keep_reports(top, "r-1", [wt])
        with open(copy, encoding="utf-8") as f:
            S.eq("dropped: %s" % label, json.load(f), {"status": want})


def case_report_names(root, S):
    """Each attempt of each unit has its own copy in the run's folder, also where a unit's name ends like another's attempt number (`fix`, second attempt, beside `fix-2`),
    and `wave report` reads that copy once the worktree is gone. Seen red with `-<k>` between the unit and the attempt:
      FAIL: report names: the second attempt of `fix` keeps its own report beside `fix-2`: got ['fix-2', 'fix-2'], want ['fix', 'fix-2']"""
    from apex.execute import report, run as run_mod
    top = helpers.toy_repo({"README": "toy\n"})
    folder = os.path.join(run_mod.runs_folder(top), "r-1")
    kept = []
    for unit, attempt in (("fix", 2), ("fix-2", 1)):
        wt = os.path.realpath(helpers.mkdtemp("apex-names-"))
        helpers.write(os.path.join(wt, ".apex-agent", "r-1", unit), "report.json", json.dumps({"who": unit}))
        kept.append(run_mod.copy_report("r-1", folder, wt, unit, attempt=attempt)[0])
    said = []
    for path in kept:
        with open(path, encoding="utf-8") as f:
            said.append(json.load(f)["who"])
    S.eq("report names: the second attempt of `fix` keeps its own report beside `fix-2`", said, ["fix", "fix-2"])
    helpers.write(folder, "state.json", json.dumps({"workers": {"fix/2": {"unit": "fix", "attempt": 2, "worktree": os.path.join(top, "gone")}}}))
    S.eq("report names: the copy read for a removed worktree is the one that was kept", os.path.realpath(report.recorded_file(top, "r-1", "fix", "")), os.path.realpath(kept[0]))


def case_cut_attempt_kept(root, S):
    """A later attempt whose start was cut before its worker was recorded is known by its worktree alone: `wave remove` keeps its report as that attempt's, beside
    the first attempt's copy. Seen red while the worktree's record named no attempt:
      FAIL: cut attempt: the second attempt's report is kept beside the first's: got ['first', None], want ['first', 'second']"""
    from apex.execute import orca, report, run as run_mod, spawn
    top = helpers.toy_repo({"README": "toy\n"})
    wt = os.path.realpath(helpers.mkdtemp("apex-cut-attempt-"))
    folder = os.path.join(run_mod.runs_folder(top), "r-1")
    r = object.__new__(run_mod.Run)
    r.st, r.counts, r.run, r.folder, r.part, r.orca_run, r.parent = {"workers": {}, "worktrees": [], "terminal": "t"}, {"T1": 1}, "r-1", folder, "/p/01-x", "o", None
    r.top = r.main = r.repo = top
    r.args = {"agents": {"executor": "claude"}}
    r._check_sender = lambda: None
    r.spec = lambda job, k: "spec.md"
    r.save = lambda: helpers.write(folder, "state.json", json.dumps(r.st))

    def create(st, save, **k):
        rec = {"path": wt, "branch": None, "id": None, "role": k["role"], "unit": k["unit"]}
        st["worktrees"].append(rec)
        save()
        return rec

    def cut(*a, **k):
        raise KeyboardInterrupt
    real = spawn.create, orca.prepare_worker, orca.start
    spawn.create, orca.prepare_worker, orca.start = create, lambda *a: None, cut
    try:
        r.launch(run_mod.Job("T1", "executor", "sonnet", "brief", "abc", None))
    except KeyboardInterrupt:
        pass
    finally:
        spawn.create, orca.prepare_worker, orca.start = real
    helpers.write(os.path.dirname(report.kept_path(folder, "T1", 1)), "report.json", json.dumps({"who": "first"}))
    helpers.write(os.path.join(wt, ".apex-agent", "r-1", "T1"), "report.json", json.dumps({"who": "second"}))
    run_mod.keep_reports(top, "r-1", [wt])
    said = []
    for attempt in (1, 2):
        path = report.kept_path(folder, "T1", attempt)
        said.append(json.load(open(path, encoding="utf-8"))["who"] if os.path.exists(path) else None)
    S.eq("cut attempt: the second attempt's report is kept beside the first's", said, ["first", "second"])


def case_cleanup_keeps_reports(root, S):
    """`apex wave remove --run R` (the `cleanup` step) keeps the workers' reports too (DTC-190 follow-up): a run whose coordinator was killed outright released nobody, so no report.json
    was copied, and the cleanup removed worktrees whose report.json (git-ignored, so not "uncommitted work") was the only copy. Two worker worktrees of a finished
    run (state.json names them): T8's report is not in the run's folder, T9's is, with other content. After the cleanup both worktrees are gone, T8's report
    is in `reports/T8/report.json` as written, and T9's copy is untouched (never overwritten).
    Seen red on the code before the fix: FAIL: cleanup keeps reports: T8's report is in the run's folder, as the worker wrote it: got None, want {'status': 'done', 'who': 'T8'}"""
    w = world(tasks=[task("T1", 1, ["src/a.py"])])
    r = w.run(root=root)
    m = line_of(r)
    if not S.ok("cleanup keeps reports: the toy run ends", bool(m), "got %r %r" % (r.stdout[-300:], r.stderr[-300:])):
        return
    run = m.group(1)
    folder = os.path.join(w.common, "apex", "runs", run)
    base = helpers.mkdtemp("apex-keepclean-")
    st = w.state(run)
    wts = {}
    for unit in ("T8", "T9"):
        wt = os.path.realpath(os.path.join(base, "%s-%s" % (run, unit)))
        helpers.git(w.cwd, "worktree", "add", "-q", "--detach", wt)
        helpers.write(os.path.join(wt, ".apex-agent"), ".gitignore", "*\n")
        helpers.write(os.path.join(wt, ".apex-agent", run, unit), "report.json", json.dumps({"status": "done", "who": unit}))
        st["worktrees"].append({"path": wt, "branch": None, "role": "executor", "unit": unit})
        wts[unit] = wt
    helpers.write(folder, "state.json", json.dumps(st))
    helpers.write(os.path.join(folder, "reports", "T9"), "report.json", json.dumps({"status": "kept earlier", "who": "copy"}))

    def kept(unit):
        try:
            with open(os.path.join(folder, "reports", unit, "report.json"), encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            return None
    c = w.apex("wave", "remove", "--run", run)
    S.ok("cleanup keeps reports: the command exits 0 and removes both worktrees", c.returncode == 0 and not any(os.path.exists(p) for p in wts.values()),
         "exit %d, %r %r, worktrees %r" % (c.returncode, c.stdout[-300:], c.stderr[-300:], {u: os.path.exists(p) for u, p in wts.items()}))
    S.eq("cleanup keeps reports: T8's report is in the run's folder, as the worker wrote it", kept("T8"), {"status": "done", "who": "T8"})
    S.eq("cleanup keeps reports: a copy already there (T9) is not overwritten", kept("T9"), {"status": "kept earlier", "who": "copy"})


def case_lock(root, S):
    """Two `wave run` on one branch cannot both pass the check for a live run before either is recorded (CodeRabbit 4696262872): a branch lock held
    for the whole command. Seen red on the code before the fix: FAIL: a branch whose lock is held: the run exits 2 and starts nobody -> got (0, ['T1', 'r1'])."""
    sys.path.insert(0, os.path.join(ROOT, "lib"))
    from apex.execute import run as run_mod
    w = world(tasks=[task("T1", 1, ["src/a.py"])])
    if not S.ok("run.py names the branch lock", hasattr(run_mod, "lock_path")):
        return
    path = run_mod.lock_path(w.repo, "phase")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a+b") as held:
        sysutil.try_lock(held)
        r = w.run(root=root)
        S.eq("a branch whose lock is held: the run exits 2 and starts nobody", (r.returncode, "starting or running" in r.stderr, units(w)), (2, True, []))
    r = w.run(root=root)
    S.eq("the lock released (its holder gone): the run goes", (r.returncode, units(w)), (0, ["T1"]))
    S.ok("the lock file does not read as a run", [x for x in w.apex("wave", "list").stdout.splitlines() if x.strip()] != [] and ".lock" not in w.apex("wave", "list").stdout)


def case_release(root, S):
    """A worker whose release fails keeps its slot and its worktree (CodeRabbit 4696262860, 4696262886, and the null `message` of 4696262711).
    Seen red on the code before the fix:
      FAIL: cap 1, T1 cannot be released: no other worker starts -> ['T1', 'T2', 'T3', 'r1']
      FAIL: the reviewer whose release failed keeps its worktree -> removed
      FAIL: orca's error with a null message is an OrcaError, the run ends with a line -> exit 1 / script error: TypeError"""
    w = world(behave={"release_fail": ["T1"]})
    r = w.run(root=root)
    m = line_of(r)
    S.eq("cap 1, T1 cannot be released: no other worker starts", units(w), ["T1"])
    S.ok("the run ends failed naming the worker that could not be released", bool(m) and m.group(2) == "failed" and "T1 could not be released" in m.group(3), "got %r %r" % (r.stdout[-300:], r.stderr[-300:]))
    S.ok("an orca error whose message is null does not become a script error", not m or "TypeError" not in m.group(3), m.group(3) if m else r.stderr[-200:])
    w = world(tasks=[task("T1", 1, ["src/a.py"])], behave={"release_fail": ["T1"]})
    r = w.run(root=root)
    m = line_of(r)
    reviewer = next((x["worktree"] for x in w.starts() if x["unit"] == "T1"), "")
    S.ok("the executor whose release failed keeps its worktree -> %s" % ("kept" if os.path.isdir(reviewer) else "removed"), bool(reviewer) and os.path.isdir(reviewer))
    S.ok("and the line says it was kept", bool(m) and "kept" in r.stdout and "1 worktree kept" in m.group(3), "got %r" % r.stdout[-300:])
    S.ok("a worker whose release failed is not named a worktree to remove: the kept reason says why", "could not be released" in r.stderr, r.stderr[-300:])


def case_alive(root, S):
    """A pid whose signal 0 is refused (EPERM; ERROR_ACCESS_DENIED on Windows) is a live process (CodeRabbit 4696262805). Seen red on the code before the fix:
    FAIL: pid_alive(pid) when kill answers EPERM -> False"""
    if sysutil.WINDOWS:
        import ctypes
        real_k32 = sysutil._kernel32

        class FakeK32:
            def OpenProcess(self, access, inherit, pid):
                ctypes.set_last_error(5)  # ERROR_ACCESS_DENIED
                return 0
        sysutil._kernel32 = lambda: FakeK32()
        try:
            got = sysutil.pid_alive(4)
        finally:
            sysutil._kernel32 = real_k32
        S.eq("pid_alive(pid) when OpenProcess answers ERROR_ACCESS_DENIED -> %s" % got, got, True)
    else:
        real = os.kill

        def kill(pid, sig):
            raise PermissionError(1, "Operation not permitted")
        os.kill = kill
        try:
            got = sysutil.pid_alive(1)
        finally:
            os.kill = real
        S.eq("pid_alive(pid) when kill answers EPERM -> %s" % got, got, True)
    S.eq("a pid that is gone is not alive", sysutil.pid_alive(2 ** 22 + 12345), False)


def case_settings_mode(root, S):
    """The settings copy of a worker is private when the original is (CodeRabbit 4696262748). Seen red on the code before the fix:
    FAIL: a worker's settings copy is mode 0600 -> 0644"""
    w = world(tasks=[task("T1", 1, ["src/a.py"])])
    os.chmod(os.path.join(w.repo, ".claude", "settings.local.json"), 0o600)
    old = os.umask(0o022)
    try:
        r = w.run(root=root)
    finally:
        os.umask(old)
    starts = w.starts()
    modes = [x["settings_mode"] for x in starts]
    privs = [x["settings_private"] for x in starts]
    S.ok("the run ends done", bool(line_of(r)) and line_of(r).group(2) == "done", r.stderr[-200:])
    if sysutil.WINDOWS:
        S.eq("a worker's settings copy is private -> %s" % privs, privs and set(privs), {True})
    else:
        S.eq("a worker's settings copy is mode 0600 -> %s" % [oct(m) for m in modes], modes and set(modes), {0o600})


def case_transcript(root, S):
    """`orca.last_text` stops on an empty page or `limited: false` even with a non-empty end cursor, and picks the last reply line
    even when closing prose follows `worker_done`; the spec puts `worker_done` before the final reply line.
    Seen red before the fix:
      FAIL: transcript: trailing prose causes no relaunch: got ['T1', 'T1'], want ['T1', 'r1']
      FAIL: transcript: worker-read stops at end cursor (3 for 2-page limited=True, 1 for limited=False): got (50, None), want (3, 1)"""
    w = world(tasks=[task("T1", 1, ["src/a.py"])],
              behave={"units": {"T1": {"mode": "ok", "pages": 2, "trailing": "Done, I sent worker_done to the coordinator."}}})
    r = w.run(root=root)
    m = line_of(r)
    S.ok("transcript: done despite trailing prose and multi-page transcript", bool(m) and m.group(2) == "done", "got %r %r" % (r.stdout[-300:], r.stderr[-300:]))
    S.eq("transcript: trailing prose causes no relaunch", units(w), ["T1"])
    reads = {}
    for c in w.calls():
        if c["argv"][:2] == ["orchestration", "worker-read"]:
            reads[c["dispatch"]] = reads.get(c["dispatch"], 0) + 1
    by_unit = {d["unit"]: reads.get(k, 0) for k, d in w.dispatches().items()}
    S.eq("transcript: worker-read stops at end cursor (3 for 2-page limited=True, 1 for limited=False)", (by_unit.get("T1"),), (3,))
    spec = w.starts()[0]["spec"] if w.starts() else ""
    S.ok("transcript: spec puts worker_done before ending the turn with the reply line",
         "worker_done" in spec and "first" in spec[spec.rfind("worker_done") - 80:] and "When you have returned your last line" not in spec, spec[-260:])


def case_review_fix(root, S):
    """A finding of the review is fixed by a fixer, merged and re-checked. A part run reviews nothing, so the review is the close's: the part runs, `wave close`
    reviews it, fixes the finding and re-checks (the close's loop is test_close_loop.py's). 
    Seen red on the code before the fix (a part run still reviewing): FAIL: review fix: executor, r1, fix-1, r2-recheck: got ['T1'], want ['T1', 'r1', 'fix-1', 'r2-recheck']"""
    finding = {"id": "F1", "file": "src/a.py", "line": 1, "claim": "wrong value", "evidence": "seen", "severity": "high"}
    w = world(tasks=[task("T1", 1, ["src/a.py"])],
              behave={"units": {"r1": {"mode": "ok", "findings": [finding]},
                                "fix-1": {"mode": "ok", "files": {"src/a.py": "fixed "}, "findings": ["r1-F1"]}}})
    r = w.run(root=root)
    m = line_of(r)
    S.ok("review fix: the part run is done", bool(m) and m.group(2) == "done", "got %r %r" % (r.stdout[-300:], r.stderr[-300:]))
    S.eq("review fix: the part run starts the executor only", units(w), ["T1"])
    c = helpers.apex(w.cwd, "wave", "close", "--phase", w.part, env=w.env())
    S.eq("review fix: the close starts r1, fix-1 and the re-check", units(w), ["T1", "r1", "fix-1", "r2-recheck"])
    S.ok("review fix: Apex-Finding trailer merged on phase branch", "Apex-Finding: r1-F1" in helpers.git(w.cwd, "log", "-n", "8"), "close exit %d, %r" % (c.returncode, c.stdout[-300:]))


def case_discover(root, S):
    """Orca knows a worktree only once it has discovered it: `worker-start` of one apex had just made with `git worktree add` answered
    `selector_not_found` (live, Orca 1.4.273, run 10-nested-repos-f97847b-1: `orca orchestration worker-start failed (exit 1): selector_not_found: No workspace
    matches --worktree path:.../10-nested-repos-f97847b-1-T5. Nothing was started; no effects were applied.`). Orca has no command that makes it discover a path at once
    (`orca help worktree`, `orca help repo`: only `worktree create` and `repo add`), so apex retries a `selector_not_found` of `worker-start`.
    Seen red with no retry (the fake knows a worktree only at its third `worker-start`):
    FAIL: discover: a selector_not_found of worker-start is retried and the run is done -> got 'run <id> failed: orca orchestration worker-start failed (exit 1): selector_not_found: ...'."""
    fast = {"APEX_ORCA_DISCOVER_POLL_S": "0.05"}
    w = world(tasks=[task("T1", 1, ["src/a.py"])], behave={"start_not_found": 2})
    r = w.run(root=root, **fast)
    m = line_of(r)
    S.ok("discover: a selector_not_found of worker-start is retried and the run is done", bool(m) and m.group(2) == "done", "got %r %r" % (r.stdout[-300:], r.stderr[-300:]))
    S.eq("discover: the first worker-start of a worktree was tried 3 times", w.state_json()["start_tries"].get(w.starts()[0]["worktree"]) if w.starts() else None, 3)
    w = world(tasks=[task("T1", 1, ["src/a.py"])], behave={"start_not_found": 10 ** 6})
    r = w.run(root=root, APEX_ORCA_DISCOVER_POLL_S="0.05", APEX_ORCA_DISCOVER_S=str(0.4 * T))
    m = line_of(r)
    S.ok("discover: a worktree Orca never knows ends the run failed, naming it", bool(m) and m.group(2) == "failed" and "-T1" in m.group(3) and "never discovered" in m.group(3),
         "got %r %r" % (r.stdout[-300:], r.stderr[-300:]))
    S.eq("discover: no worker started and the worktree is removed", (units(w), [p for p in w.worktrees() if "-T1" in os.path.basename(p)]), ([], []))


def case_relay_resume(root, S):
    """The run gives the orchestrator's answer to its worker once, and saves that at once: a run cut after it and resumed does not give it again, and goes on to done.
    A state written before the relay (`forwarded` only, no `relay`) resumes too (case_steer_resume).
    Seen red on the code before the relay: FAIL: relay resume: the first run gave the answer to the worker and recorded it -> replies [], relay {}"""
    w = world(tasks=[task("T1", 1, ["src/a.py"])], behave={"units": {"T1": {"mode": "ask", "question": "which colour?", "after_answer": "later"}}})
    p = start_run(w, root, "--orchestrator", ORCH, APEX_RUN_LIMIT_S=str(60 * T))

    def status():
        return next((c.get("message") for c in w.calls() if c.get("send") and c["send"]["to"] == ORCH and "which colour?" in c["send"]["subject"]), None)

    def relayed():
        st = w.state(w.runs()[0]) if w.runs() else None
        return {k: v.get("answer") for k, v in ((st or {}).get("relay") or {}).items()}

    def given():
        return [c["reply"] for c in w.calls() if c.get("reply") and c.get("delivered")]

    wait_for(lambda: status() or p.poll() is not None)
    orchestra(w, "orchestration", "reply", "--id", str(status()), "--body", "blue")
    wait_for(lambda: any(relayed().values()) or p.poll() is not None)
    S.ok("relay resume: the first run gave the answer to the worker and recorded it -> replies %s, relay %s" % (given(), relayed()),
         p.poll() is None and len(given()) == 1 and any(relayed().values()))
    kill_group(p)
    run = w.runs()[0] if w.runs() else ""
    r = sysutil.spawn_group(w.argv(root, "--resume", run, "--orchestrator", ORCH), cwd=w.cwd, env=w.env(APEX_RUN_LIMIT_S=str(60 * T)), stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True)
    w.procs.append(r)
    time.sleep(1.0 * T)  # ticks of the resumed run: the reply is still unread in the run's inbox
    helpers.write(w.dir, "go-T1", "")
    res = finish_run(r, timeout=120 * T)
    m = line_of(res)
    S.ok("relay resume: the resumed run is done", bool(m) and m.group(2) == "done", "exit %r, got %r %r" % (res.returncode, res.stdout[-300:], res.stderr[-300:]))
    S.eq("relay resume: the answer was given once across the cut -> %s" % given(), len(given()), 1)
    S.eq("relay resume: the worker was not started again", units(w), ["T1"])


def case_resume_after_remove(root, S):
    """A `wave remove` Orca only partly answers leaves the cut run active with its workers stopped: the resume sends each on in its own worktree, one whose stop Orca could not
    confirm as much as one it released.
    Seen red: FAIL: removed: no second worker is started: got ['T1', 'T1', 'T2', 'T2'], want ['T1', 'T2']; FAIL: removed: both are sent on -> []: got 0, want 2"""
    w = world(cap=2, tasks=[task("T1", 1, ["src/a.py"]), task("T2", 1, ["src/b.py"])], behave={"units": {"T1": ["hang", "ok"], "T2": ["hang", "ok"]}})
    p = start_run(w, root, APEX_RUN_LIMIT_S=str(60 * T))
    S.ok("removed: both workers are recorded", bool(wait_for(lambda: (recorded(w, "T1") and recorded(w, "T2")) or p.poll() is not None)) and p.poll() is None, "units %r" % units(w))
    kill_group(p)
    run = w.runs()[0] if w.runs() else ""
    w.behave["stop_unknown"] = {"T1": 1}
    w.set_behave()
    rem = subprocess.run([sys.executable, os.path.join(root, "bin", "apex"), "wave", "remove", "--run", run], cwd=w.cwd, env=w.env(), capture_output=True, text=True, timeout=120)
    S.eq("removed: exit 0 and the run stays active", (rem.returncode, w.state(run)["state"]), (0, "active"))
    w.behave.pop("stop_unknown")
    w.set_behave()
    r = w.run("--resume", run, root=root, APEX_RUN_LIMIT_S=str(60 * T))
    m = line_of(r)
    S.ok("removed: the resumed run is done", bool(m) and m.group(2) == "done", "got %r %r" % (r.stdout[-300:], r.stderr[-300:]))
    S.eq("removed: no second worker is started", sorted(units(w)), ["T1", "T2"])
    sent_on = sorted(c["send"]["subject"] for c in w.calls() if c.get("reopened"))
    S.eq("removed: both are sent on -> %s" % sent_on, len(sent_on), 2)


# `apex wave remove` cut before its second worker: the process ends there, as with a Ctrl-C, with nothing more written
CUT_REMOVE = """import os, sys
sys.path.insert(0, sys.argv[1])
from apex.execute import cleanup, orca
real, asked = orca.release, []
def release(dispatch, state, retry=True):
    if asked:
        os._exit(9)
    asked.append(dispatch)
    real(dispatch, state, retry)
orca.release = release
cleanup.retire(sys.argv[2], sys.argv[3])
"""


def case_resume_after_cut_remove(root, S):
    """A `wave remove` cut between two workers has stopped the first: the resume sends it on in its own worktree and starts no second worker.
    Seen red: FAIL: cut remove: no second worker is started: got ['T1', 'T1', 'T2'], want ['T1', 'T2']
    and while the releases were saved after the last one: FAIL: cut remove: T1 is saved as released: got {'T1': False, 'T2': False}, want {'T1': True, 'T2': False}"""
    w = world(cap=2, tasks=[task("T1", 1, ["src/a.py"]), task("T2", 1, ["src/b.py"])], behave={"units": {"T1": ["hang", "ok"], "T2": "later"}})
    p = start_run(w, root, APEX_RUN_LIMIT_S=str(60 * T))
    S.ok("cut remove: both workers are recorded", bool(wait_for(lambda: (recorded(w, "T1") and recorded(w, "T2")) or p.poll() is not None)) and p.poll() is None, "units %r" % units(w))
    kill_group(p)
    run = w.runs()[0] if w.runs() else ""
    rem = subprocess.run([sys.executable, "-c", CUT_REMOVE, os.path.join(root, "lib"), w.cwd, run], cwd=w.cwd, env=w.env(), capture_output=True, text=True, timeout=120)
    stopped = [w.dispatches()[c["dispatch"]]["unit"] for c in w.calls() if c.get("argv", [])[:2] == ["orchestration", "worker-stop"]]
    S.eq("cut remove: cut after T1 alone was stopped -> %r" % rem.stderr[-300:], (rem.returncode, stopped), (9, ["T1"]))
    S.eq("cut remove: T1 is saved as released", {x["unit"]: x["released"] for x in w.state(run)["workers"].values()}, {"T1": True, "T2": False})
    helpers.write(w.dir, "go-T2", "")
    r = w.run("--resume", run, root=root, APEX_RUN_LIMIT_S=str(60 * T))
    m = line_of(r)
    S.ok("cut remove: the resumed run is done", bool(m) and m.group(2) == "done", "got %r %r" % (r.stdout[-300:], r.stderr[-300:]))
    S.eq("cut remove: no second worker is started", sorted(units(w)), ["T1", "T2"])


# `apex wave remove`, with a resume of the same run started while it asks Orca: what the resume answered is the last line of stderr
RESUME_MEANWHILE = """import json, subprocess, sys
sys.path.insert(0, sys.argv[1])
from apex.commands import wave
from apex.execute import orca
real, seen = orca.release, []
def release(dispatch, state, retry=True):
    r = subprocess.run([sys.executable, sys.argv[2], "wave", "run", "--resume", sys.argv[3]], capture_output=True, text=True, timeout=120)
    seen.append([r.returncode, "starting or running" in r.stderr])
    real(dispatch, state, retry)
orca.release = release
code = wave.main(["cleanup", "--run", sys.argv[3]])
sys.stderr.write("\\n" + json.dumps(seen))
sys.exit(code)
"""


def case_remove_holds_lock(root, S):
    """A `wave remove` holds the branch's run lock from its check to its last write, so a resume started meanwhile is refused.
    Seen red: FAIL: remove holds the lock: the resume started meanwhile is refused: got '[[1, false]]', want '[[2, true]]'"""
    w = world(tasks=[task("T1", 1, ["src/a.py"])], behave={"units": {"T1": ["hang", "ok"]}})
    p = start_run(w, root, APEX_RUN_LIMIT_S=str(60 * T))
    S.ok("remove holds the lock: the worker is recorded", bool(wait_for(lambda: recorded(w, "T1") or p.poll() is not None)) and p.poll() is None, "units %r" % units(w))
    kill_group(p)
    run = w.runs()[0] if w.runs() else ""
    rem = subprocess.run([sys.executable, "-c", RESUME_MEANWHILE, os.path.join(root, "lib"), os.path.join(root, "bin", "apex"), run], cwd=w.cwd, env=w.env(),
                         capture_output=True, text=True, timeout=240)
    S.eq("remove holds the lock: the resume started meanwhile is refused", (rem.stderr.strip().splitlines() or [""])[-1], "[[2, true]]")
    S.eq("remove holds the lock: the removal ends the run", (rem.returncode, w.state(run)["state"]), (0, "failed"))


# `apex wave run --resume`, with a `wave remove` of the same run that runs to its end just before the resume takes the branch's lock
REMOVE_MEANWHILE = """import subprocess, sys
sys.path.insert(0, sys.argv[1])
from apex.commands import wave
from apex.execute import run
real = run.lock_branch
def lock_branch(top, branch):
    subprocess.run([sys.executable, sys.argv[2], "wave", "remove", "--run", sys.argv[3]], capture_output=True, timeout=120, check=True)
    return real(top, branch)
run.lock_branch = lock_branch
sys.exit(wave.main(["run", "--resume", sys.argv[3]]))
"""


def case_resume_reads_under_lock(root, S):
    """A resume goes by the state as it is once it holds the branch's lock: a run that a `wave remove` ended just before is not driven again.
    Seen red: FAIL: read under the lock: the resume is refused: got (0, False), want (2, True)"""
    w = world(tasks=[task("T1", 1, ["src/a.py"])], behave={"units": {"T1": ["hang", "ok"]}})
    p = start_run(w, root, APEX_RUN_LIMIT_S=str(60 * T))
    S.ok("read under the lock: the worker is recorded", bool(wait_for(lambda: recorded(w, "T1") or p.poll() is not None)) and p.poll() is None, "units %r" % units(w))
    kill_group(p)
    run = w.runs()[0] if w.runs() else ""
    r = subprocess.run([sys.executable, "-c", REMOVE_MEANWHILE, os.path.join(root, "lib"), os.path.join(root, "bin", "apex"), run], cwd=w.cwd, env=w.env(),
                       capture_output=True, text=True, timeout=240)
    S.eq("read under the lock: the resume is refused", (r.returncode, "there is nothing to resume" in r.stderr), (2, True))
    S.eq("read under the lock: the run stays ended and no worker starts", (w.state(run)["state"], units(w)), ("failed", ["T1"]))


CASES = [case_resume_reads_under_lock, case_remove_holds_lock,case_resume_after_cut_remove,case_resume_after_remove, case_resume, case_resume_time_left, case_resume_unpause_time_left, case_resume_remove_keeps_last_write, case_resume_order, case_report_kept, case_resume_retry, case_resume_retry_mirror, case_resume_cut_start, case_resume_cut_removal, case_resume_start_unsure, case_resume_cut_start_branch, case_resume_cut_start_closed, case_replay_merge_fence, case_report_contained, case_cleanup_keeps_reports, case_dropped_report_kept, case_report_names, case_cut_attempt_kept, case_lock, case_released_report_kept, case_release, case_alive, case_settings_mode, case_transcript, case_review_fix, case_discover, case_relay_resume]

if __name__ == "__main__":
    try:
        picked = [c for c in CASES if not sys.argv[1:] or c.__name__ in sys.argv[1:]]  # `test_wave_run_resume.py case_x ...` runs only those cases
        s.ok("the cases named exist -> %d of %r" % (len(picked), sys.argv[1:]), len(picked) == (len(sys.argv[1:]) or len(CASES)))
        for case in picked:
            case(ROOT, s)
    finally:
        with WORLDS_LOCK:
            worlds = list(WORLDS)
        for w in worlds:
            w.stop()
    s.done()
