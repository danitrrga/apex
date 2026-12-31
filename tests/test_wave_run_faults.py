#!/usr/bin/env python3
"""`apex wave run` under an Orca that fails for a while, and a rejected report that goes back to its own worker (heal 13, lane L1: D1 and D2;
lib/apex/execute/orca.py `retrying`, execute/run.py `repair`). The toy world and its fake `orca` are wave_run_world.py's and fake_orca.py's
(`down_shows`, a `send` that reopens a released worker, `send_fail`).

D1 (a transient Orca error never ends a run `failed`), seen red on the code before it:
  FAIL: down: the run goes on to done: got "run <id> failed: orca: orca orchestration worker-show failed (exit 1): runtime_unavailable: Orca is restarting", want done
  FAIL: down past the bound: the run is fenced, needs-owner, exit 3: got 'failed', want 'needs-owner'
D2 (a report rejected for being broken is rewritten by the same worker; heal 16 moved it from a bad `outside` list, which is kept now, to a `done` with no `branch`), seen red on the code before it:
  (heal 16, the first ones on a report with no `branch`, read as a miss with no note, so nothing was sent back)
  FAIL: repair: one worker, started once: got ['T1', 'T1'], want ['T1']
  FAIL: repair: no worktree of attempt 2: got ['T1', 'T1-a2'] ...
"""
import json
import os
import re
import shlex
import sys

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import helpers  # noqa: E402
from test_wave_prepare import task  # noqa: E402
sys.path.insert(0, os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "lib"))
from wave_run_world import ORCH, ROOT, T, WORLDS, WORLDS_LOCK, finish_run, kill_group, line_of, recorded, start_run, units, wait_for, world  # noqa: E402
import time  # noqa: E402

s = helpers.Suite()
FAST = {"APEX_ORCA_RETRY_POLL_S": "0.02"}


def case_retrying(root, S):
    """`orca.retrying` asks again only for a transient fault: `not_found` (not transient) is raised at the first attempt; a transient one passes after 2 tries; a retry-less call (a run
    that is ending) makes one attempt. Negative control: the same transient error with the bound spent raises OrcaDown."""
    from apex.execute import orca
    os.environ["APEX_ORCA_RETRY_S"], os.environ["APEX_ORCA_RETRY_POLL_S"] = "5", "0.01"
    calls = []

    def flaky(n, why):
        def attempt():
            calls.append(1)
            if len(calls) <= n:
                raise orca.OrcaError(why)
            return "ok"
        return attempt
    S.eq("retrying: a transient fault is asked again", (orca.retrying(flaky(2, "worker-show failed: runtime_unavailable: Orca is restarting")), len(calls)), ("ok", 3))
    del calls[:]
    try:
        orca.retrying(flaky(2, "worker-show failed: selector_not_found: no such dispatch"))
        got = "no error"
    except orca.OrcaError as e:
        got = (type(e).__name__, len(calls))
    S.eq("retrying: another error is raised at the first attempt", got, ("OrcaError", 1))
    del calls[:]
    try:
        orca.retrying(flaky(2, "runtime_unavailable"), retry=False)
    except orca.OrcaError:
        pass
    S.eq("retrying: retry=False makes one attempt", len(calls), 1)
    os.environ["APEX_ORCA_RETRY_S"] = "0.05"
    try:
        orca.retrying(flaky(10 ** 6, "connection refused"))
        got = "no error"
    except orca.OrcaDown as e:
        got = "OrcaDown"
    S.eq("retrying: past the bound OrcaDown", got, "OrcaDown")
    del os.environ["APEX_ORCA_RETRY_S"], os.environ["APEX_ORCA_RETRY_POLL_S"]


def case_down_retried(root, S):
    """Orca answers `runtime_unavailable` to the first 6 `worker-show` calls (it is restarting): the poll loop asks again, the worker's result is judged."""
    w = world(tasks=[task("T1", 1, ["src/a.py"])], behave={"down_shows": 6, "units": {"T1": "ok"}})
    r = w.run(root=root, APEX_ORCA_RETRY_S=str(60 * T), **FAST)
    m = line_of(r)
    S.ok("down: the run goes on to done", bool(m) and m.group(2) == "done", "got %r %r" % (r.stdout[-300:], r.stderr[-200:]))
    S.eq("down: the 6 refusals were all asked, then a normal answer", len([c for c in w.calls() if c.get("refused") == "runtime_unavailable"]), 6)
    S.eq("down: T1 started once", units(w), ["T1"])


def case_down_fenced(root, S):
    """Orca stays down past the bound (APEX_ORCA_RETRY_S): the run is fenced, not failed: needs-owner, exit 3, state `active`, the worker kept (not released);
    after Orca is back `--resume` polls the recorded worker and ends done without starting it again. A call asked only once (`worktree create`) pauses the run at its first such answer.
    Seen red: FAIL: down once: the run is fenced, needs-owner, exit 3: got 1 '... failed: orca: orca worktree create failed (exit 1): internal: runtime_unavailable: Orca is restarting'"""
    for label, down, kept in (("down past the bound", {"down_shows": 10 ** 6}, [False]), ("down once", {"worktree_create_fail": "runtime_unavailable: Orca is restarting"}, [])):
        w = world(tasks=[task("T1", 1, ["src/a.py"])], behave=dict(down, units={"T1": "ok"}))
        r = w.run(root=root, APEX_ORCA_RETRY_S="1", **FAST)
        m = re.search(r"run (\S+) needs-owner: .*--resume ([^`\s]+)", r.stdout.strip().splitlines()[-1] if r.stdout.strip() else "")
        S.ok("%s: the run is fenced, needs-owner, exit 3" % label, bool(m) and m.group(1) == m.group(2) and r.returncode == 3, "got %d %r %r" % (r.returncode, r.stdout[-300:], r.stderr[-200:]))
        if not m:
            continue
        run = m.group(1)
        st = w.state(run)
        S.eq("%s: state stays active, a started worker is kept" % label, (st["state"], [x["released"] for x in st["workers"].values()]), ("active", kept))
        w.behave.update(dict.fromkeys(down, 0))
        w.set_behave()
        r2 = w.run("--resume", run, root=root, **FAST)
        m2 = line_of(r2)
        S.ok("%s: --resume carries on to done" % label, bool(m2) and m2.group(2) == "done", "got %r %r" % (r2.stdout[-300:], r2.stderr[-200:]))
        S.eq("%s: T1 was started once in all" % label, units(w), ["T1"])


def case_repair(root, S):
    """T1's first report is broken (a `done` with no `branch`: rejected, not a miss): the rejection note goes to the same worker as a follow-up (the fake reopens it with a new dispatch id),
    which rewrites the report: no second worker, no worktree of attempt 2, the new dispatch is released at the end.
    The line that sends it back gives the reason. Seen red: FAIL: repair: the line that sends it back gives the reason -> []"""
    w = world(tasks=[task("T1", 1, ["src/a.py"])], behave={"units": {"T1": ["bad-report", "ok"]}})
    r = w.run(root=root)
    m = line_of(r)
    S.ok("repair: the run is done", bool(m) and m.group(2) == "done", "got %r %r" % (r.stdout[-300:], r.stderr[-200:]))
    S.eq("repair: one worker, started once", units(w), ["T1"])
    if not m:
        return
    st = w.state(m.group(1))
    S.eq("repair: one worker record, one worktree", (sorted(st["workers"]), len(st["worktrees"])), (["T1/1"], 1))
    sends = [c for c in w.calls() if c.get("reopened")]
    S.eq("repair: one follow-up, to the first dispatch, carrying the rejection note", (len(sends), "`branch`" in (sends[0]["send"]["body"] if sends else "")), (1, True))
    rec = st["workers"]["T1/1"]
    S.ok("repair: the record holds the new dispatch, released", len(sends) == 1 and rec["dispatch"] == sends[0]["reopened"] and rec["released"] is True, "rec %r" % rec)
    S.ok("repair: every dispatch is released", all(d["released"] for d in w.dispatches().values()))
    S.eq("repair: the repaired report was judged and merged", helpers.git(w.cwd, "log", "--format=%s", "--grep", "work T1").strip(), "work T1")
    said = [x for x in r.stdout.splitlines() if "`branch`" in x]
    S.ok("repair: the line that sends it back gives the reason -> %r" % said, len(said) == 1 and said[0].startswith("worker T1: its report was rejected, sent back to the same worker: "), r.stdout[-600:])


def case_outside_kept(root, S):
    """A done report whose only problem is a malformed `outside` item is kept (heal 16, cause 1): merged at once, the item recorded as unreadable, nothing sent back to the worker.
    Seen red with the old `_read`: FAIL: outside kept: no follow-up, one worker: got (1, ['T1', 'T1']), want (0, ['T1'])
    and with an `issue=None` planted in the record of `keep_outside`: FAIL: outside kept: the journal holds the item as an unreadable record, ...: got [{... 'issue': None}]
    (the fake's `bad-outside` commits its work like `ok`, so the merge and the journal's record are what is looked at)"""
    w = world(tasks=[task("T1", 1, ["src/a.py"])], behave={"units": {"T1": ["bad-outside", "ok"]}})
    r = w.run(root=root)
    m = line_of(r)
    S.ok("outside kept: the run is done", bool(m) and m.group(2) == "done", "got %r %r" % (r.stdout[-300:], r.stderr[-200:]))
    S.eq("outside kept: no follow-up, one worker", (len([c for c in w.calls() if c.get("reopened")]), units(w)), (0, ["T1"]))
    if not m:
        return
    S.eq("outside kept: the task's work was merged", helpers.git(w.cwd, "log", "--format=%s", "--grep", "work T1").strip(), "work T1")
    got = [o for rec in w.steps(m.group(1), "report") if (rec.get("args") or {}).get("unit") == "T1" for o in (rec.get("result") or {}).get("outside") or []]
    S.ok("outside kept: the journal holds the item as an unreadable record, its own text first", len(got) == 1 and got[0].get("what", "").startswith('{"where": "x"}')
         and "unreadable" in got[0]["what"] and sorted(got[0]) == ["fix", "what", "where"] and "T1" in got[0].get("fix", ""), "got %r" % (got,))


def case_repair_follow_up_delivery(root, S):
    """Orca answers `delivery: follow_up` (a settled worker not yet released) or `started_fresh` (a new session in the same worktree, when the old conversation cannot be reopened)
    with a new dispatch id: the repair takes it like `reopened`, and the message says where the whole task is, which a fresh session does not hold. Unit: follow_up accepts
    the three deliveries and raises for another delivery or an unchanged dispatch id (the run then relaunches).
    Seen red on the code before each: FAIL: follow_up delivery: the repair, no second worker: got ['T1', 'T1'], want ['T1']
      FAIL: started_fresh delivery: the repair, no second worker: got ['T1', 'T1'], want ['T1']
      FAIL: started_fresh delivery: the follow-up names the spec of the task: got [], want ['T1-1.md']"""
    for how in ("follow_up", "started_fresh"):
        w = world(tasks=[task("T1", 1, ["src/a.py"])], behave={"units": {"T1": ["bad-report", "ok"]}, "delivery": how})
        r = w.run(root=root)
        m = line_of(r)
        S.ok("%s delivery: the run is done" % how, bool(m) and m.group(2) == "done", "got %r %r" % (r.stdout[-300:], r.stderr[-200:]))
        S.eq("%s delivery: the repair, no second worker" % how, units(w), ["T1"])
        told = [c["send"]["body"] for c in w.calls() if c.get("send") and c["send"]["to"].startswith("dispatch:")]
        specs = [x for b in told for x in re.findall(r"(\S+[/\\]specs[/\\]\S+\.md)", b)]
        S.eq("%s delivery: the follow-up names the spec of the task" % how, [os.path.basename(x) for x in specs if os.path.isfile(x)], ["T1-1.md"])
    from apex.execute import orca
    real = orca.result
    try:
        for delivery, new, want in (("reopened", "ctx_2", "ctx_2"), ("follow_up", "ctx_2", "ctx_2"), ("started_fresh", "ctx_2", "ctx_2"), ("queued", "ctx_2", None), ("follow_up", "ctx_1", None), ("follow_up", None, None)):
            orca.result = lambda *a, d=delivery, n=new: dict({"delivery": d}, **({"dispatchId": n} if n else {}))
            try:
                got = orca.follow_up("t", "ctx_1", "s", "f")
            except orca.OrcaError:
                got = None
            S.eq("follow_up: %s with %s" % (delivery, new), got, want)
    finally:
        orca.result = real


def case_repair_send_fails(root, S):
    """The follow-up is refused (the worker is gone): the run falls back to today's relaunch, a new worker in a new worktree, whose start gives the reason.
    Seen red: FAIL: send fails: the start of the second worker gives the reason -> []
      FAIL: send fails: the relaunch says that the branch is that of its own worktree"""
    w = world(tasks=[task("T1", 1, ["src/a.py"])], behave={"units": {"T1": ["bad-report", "ok"]}, "send_fail": ["T1"]})
    r = w.run(root=root)
    m = line_of(r)
    S.ok("send fails: the run is done", bool(m) and m.group(2) == "done", "got %r %r" % (r.stdout[-300:], r.stderr[-200:]))
    S.eq("send fails: the relaunch started a second T1", units(w), ["T1", "T1"])
    starts = w.starts()
    S.ok("send fails: the relaunch carries the rejection note", len(starts) == 2 and "`branch`" in starts[1]["spec"])
    S.ok("send fails: the relaunch says that the branch is that of its own worktree", len(starts) == 2 and "Your branch is the one this worktree starts on" in starts[1]["spec"])
    said = [x for x in r.stdout.splitlines() if "`branch`" in x]
    S.ok("send fails: the start of the second worker gives the reason -> %r" % said, len(said) == 1 and said[0].startswith("worker T1 started (") and "attempt 2" in said[0], r.stdout[-600:])


def case_repair_no_answer(root, S):
    """A follow-up with no answer may have been delivered, so no second worker starts beside the one it may have reopened: the owner looks, as after a pause.
    Seen red: FAIL: no answer: the run ends needs-owner naming the dispatch: got 'run <id> done: ...'"""
    w = world(tasks=[task("T1", 1, ["src/a.py"])], behave={"units": {"T1": ["bad-report", "ok"]}, "send_timeout": ["T1"]})
    r = w.run(root=root)
    m = line_of(r)
    S.ok("no answer: the run ends needs-owner naming the dispatch", bool(m) and m.group(2) == "needs-owner" and "ctx_1" in m.group(3) and "T1" in m.group(3), "got %r %r" % (r.stdout[-300:], r.stderr[-200:]))
    S.eq("no answer: no second T1", units(w), ["T1"])


def case_progress_closed(root, S):
    """The run's terminal is closed under it: a progress line that cannot be written ends nothing. Seen red: FAIL: progress: a closed terminal is ignored: got 'OSError', want None"""
    from apex.execute import run as run_mod

    class Closed:
        def write(self, text):
            raise OSError(5, "Input/output error")

        def flush(self):
            raise OSError(5, "Input/output error")
    real, sys.stdout = sys.stdout, Closed()
    try:
        run_mod.progress("worker T1 started")
        got = None
    except OSError as e:
        got = type(e).__name__
    finally:
        sys.stdout = real
    S.eq("progress: a closed terminal is ignored", got, None)


def raising(error):
    def fail(*a, **kw):
        raise error
    return fail


def closed_result(fn, argv, patched):
    """What the waiting process hears of `fn(argv)` when every write to its terminal fails. `patched`: (object, name, value) rows set for the call."""
    from apex.execute import relaunch

    class Closed:
        def write(self, text):
            raise OSError(5, "Input/output error")

        flush = lambda self: self.write("")  # noqa: E731
    path = os.path.join(helpers.mkdtemp("apex-end-"), "result.json")
    patched = patched + [(relaunch, "_relaunched", False), (sys, "stdout", Closed()), (sys, "stderr", Closed())]
    real = [(o, n, getattr(o, n)) for o, n, _ in patched]
    os.environ["APEX_WAVE_RUN_RESULT"] = path
    try:
        for o, n, v in patched:
            setattr(o, n, v)
        fn(argv)
    except OSError:
        pass
    finally:
        for o, n, v in real:
            setattr(o, n, v)
        os.environ.pop("APEX_WAVE_RUN_RESULT", None)
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def case_end_closed(root, S):
    """The run's terminal is closed before `wave run` says its end: the waiting process still hears the run's own code and line, whether or not a worktree was kept (a line on stderr
    each, before it). Seen red:
      FAIL: end, closed terminal, nothing kept: the result: got {'code': 1, 'line': 'apex wave run: OSError: [Errno 5] Input/output error'}, want {'code': 3, 'line': 'run r-1 needs-owner: a question'}
      and the same with a kept worktree, there also with only the last line's print guarded
      FAIL: end, closed terminal, a refusal: the result: got {'code': 1, 'line': 'apex wave run: OSError: [Errno 5] Input/output error'}, want {'code': 2, 'line': 'apex wave run: the branch moved'}"""
    from apex.commands import wave as cmd
    from apex.execute import run as run_mod
    kept = {"worktree": "w", "why": "unmerged"}
    patched = [(cmd, "prepared", lambda got, say: (0, {"from": "x"})), (cmd.base, "require_top", lambda cwd: cwd), (run_mod, "lock_branch", lambda top, branch: None)]
    for label, rows in (("nothing kept", []), ("a worktree kept", [kept])):
        got = closed_result(cmd.do_run, ["--part-dir", "p", "--branch", "b"],
                            patched + [(run_mod, "drive", lambda *a, rows=rows: ("needs-owner", "run r-1 needs-owner: a question", rows))])
        S.eq("end, closed terminal, %s: the result" % label, got, {"code": 3, "line": "run r-1 needs-owner: a question"})
    got = closed_result(cmd.do_run, ["--part-dir", "p", "--branch", "b"], patched + [(run_mod, "drive", raising(cmd.base.WaveError("the branch moved")))])
    S.eq("end, closed terminal, a refusal: the result", got, {"code": 2, "line": "apex wave run: the branch moved"})


def case_close_closed(root, S):
    """The twin of case_end_closed for `wave close`: the chat hears the close's own code and line for each end, and a refusal's. The terminal is closed from the first step, and the
    steps after it (the record, the labels, the post, the arm, the end mail, cost.json) are all done. Seen red:
      FAIL: close, closed terminal, exit 0: the result: got {'code': 1, 'line': 'apex wave close: OSError: [Errno 5] Input/output error'}
      FAIL: close, closed terminal, exit 0: the steps after the first: got ([], False, False), want (['label', 'record', 'arm', 'mail'], True, True)
      FAIL: close, closed terminal, a refusal: the result: got {'code': 1, 'line': 'apex wave close: OSError: [Errno 5] Input/output error'}, want {'code': 2, 'line': 'apex wave close: no such phase'}"""
    from apex.commands import wave as cmd
    from apex.execute import close as close_mod
    from apex.execute import run as run_mod
    top = helpers.toy_repo()  # a close reads no cost for a folder in no repository, wherever the machine's temp folder is
    parcel = {"severity": "medium", "tags": [], "why": "src/a.py matches no tag"}
    common = [(cmd.base, "require_top", lambda cwd: top), (cmd.base, "out", lambda top, *a: "b"), (run_mod, "holder", lambda top, branch: None)]
    for code, arm_rc, reuse, end in ((0, 0, ({"head": "b"}, "r-1"), "done"), (1, 2, ({"head": "b"}, "r-1"), "failed"), (3, 0, None, "needs-owner")):
        phase, steps = os.path.join(top, str(code), "01-alpha"), []
        os.makedirs(phase)

        def apex(top, *words, arm_rc=arm_rc, steps=steps):
            steps.append(words[1])
            return (arm_rc if words[1] == "arm" else 0), "said"
        got = closed_result(cmd.do_close, ["--phase", phase, "--pr", "7", "--orchestrator", ORCH], common + [
            (close_mod, "require_top", lambda cwd: top), (close_mod, "out", lambda top, *a: "b"), (close_mod.config, "load", lambda top: {}), (close_mod.config, "apex_dir", lambda top: top),
            (close_mod.plan_step, "resolve", lambda d: d), (close_mod, "_merge_base", lambda *a: "a"), (close_mod.integrate, "whole_plan", lambda p: ({"tasks": []}, {})), (close_mod, "_files", lambda *a: []),
            (close_mod.review, "parcel", lambda *a: parcel), (close_mod.review, "security_asked", lambda *a: []), (close_mod, "_reuse", lambda *a, reuse=reuse: reuse), (close_mod, "_fresh", lambda *a: ("needs-owner", "run r-1 needs-owner: a question", {})),
            (close_mod.record, "record_problems", lambda *a: []), (close_mod.gh, "is_github", lambda top: True), (close_mod, "_apex", apex),
            (close_mod.orca, "own_terminal", lambda: "t"), (close_mod.orca, "send_status", lambda *a, steps=steps, **kw: steps.append("mail" if kw == {"retry": False} else "mail %r" % kw)),
            (cmd, "_phase_cost", lambda d: (d, {})), (cmd.cost, "block", lambda c: ["cost: 1"])])
        S.ok("close, closed terminal, exit %d: the result: got %r" % (code, got), got["code"] == code and got["line"].startswith("close 01-alpha %s: Parcel: medium" % end))
        S.eq("close, closed terminal, exit %d: the steps after the first" % code,
             (steps, os.path.isfile(os.path.join(phase, close_mod.RECORD_FILE)), os.path.isfile(os.path.join(phase, "research", "cost.json"))),
             (["label", "record", "arm", "mail"] if reuse else ["mail"], bool(reuse), True))
    got = closed_result(cmd.do_close, ["--phase", "p", "--orchestrator", ORCH], common + [(close_mod, "close", raising(cmd.base.WaveError("no such phase")))])
    S.eq("close, closed terminal, a refusal: the result", got, {"code": 2, "line": "apex wave close: no such phase"})


def case_repair_rejected_again(root, S):
    """The repair's report is rejected again: one repair per unit, then today's relaunch (a new worker), whose good report is merged.
    Seen red: FAIL: rejected twice: the repair and the start of the second worker each give the reason -> []"""
    w = world(tasks=[task("T1", 1, ["src/a.py"])], behave={"units": {"T1": ["bad-report", "bad-report", "ok"]}})
    r = w.run(root=root)
    m = line_of(r)
    S.ok("rejected twice: the run is done", bool(m) and m.group(2) == "done", "got %r %r" % (r.stdout[-300:], r.stderr[-200:]))
    S.eq("rejected twice: one repair, then one relaunch", (len([c for c in w.calls() if c.get("reopened")]), units(w)), (1, ["T1", "T1"]))
    said = [x.split("(")[0].strip() for x in r.stdout.splitlines() if "`branch`" in x]
    S.ok("rejected twice: the repair and the start of the second worker each give the reason -> %r" % said,
         len(said) == 2 and said[0].startswith("worker T1: its report was rejected") and said[1].startswith("worker T1 started"), r.stdout[-600:])


def _resume_after_repair(root, S, label, behave_t1, want_units):
    """T1 (wave 1) is repaired (or repaired and relaunched), the run is cut while T2 (wave 2) works, then `--resume`: it goes on to done and starts no worker the state held."""
    w = world(tasks=[task("T1", 1, ["src/a.py"]), task("T2", 2, ["src/b.py"])], behave={"units": {"T1": behave_t1, "T2": "later"}})
    p = start_run(w, root, APEX_RUN_LIMIT_S=str(60 * T))
    wait_for(lambda: recorded(w, "T2") or p.poll() is not None, secs=60 * T)
    kill_group(p)
    run = w.runs()[0] if w.runs() else ""
    helpers.write(w.dir, "go-T2", "")
    r = w.run("--resume", run, root=root, APEX_RUN_LIMIT_S=str(60 * T))
    m = line_of(r)
    S.ok("%s: the resumed run goes on to done" % label, bool(m) and m.group(2) == "done" and m.group(1) == run, "got %r %r" % (r.stdout[-300:], r.stderr[-300:]))
    S.eq("%s: no worker the state held is started again" % label, units(w), want_units)


def case_resume_repair(root, S):
    """A resume after a report repair (review F1). The journal holds two `wave report` calls for one worker record: the rejection and the repaired report. Seen red on the code before the fix:
      equal lines:  FAIL: resume repair (equal lines): no worker the state held is started again: got ['T1', 'T2', 'T1'], want ['T1', 'T2']
      other lines:  FAIL: resume repair (other lines): the resumed run goes on to done: got '... failed: the journal of run ... it cannot be resumed'
      rejected again: FAIL: resume repair (rejected again): the resumed run goes on to done: got '... failed: executor T1 returned a report that was rejected ...'"""
    _resume_after_repair(root, S, "resume repair (equal lines)", ["bad-report", "ok"], ["T1", "T2"])
    _resume_after_repair(root, S, "resume repair (other lines)", ["bad-report", {"mode": "ok", "commits": 2}], ["T1", "T2"])
    _resume_after_repair(root, S, "resume repair (rejected again)", ["bad-report", "bad-report", "ok"], ["T1", "T1", "T2"])


def case_repair_refused_not_marked(root, S):
    """A follow-up Orca answered and refused (the worker is gone) leaves the unit unrepaired (review G-F4): the relaunch's own rejection then ends the run, with no third worker.
    Seen red: FAIL: repair refused: only T1 and its relaunch: got ['T1', 'T1', 'T1'], want ['T1', 'T1']"""
    w = world(tasks=[task("T1", 1, ["src/a.py"])], behave={"units": {"T1": ["bad-report", "bad-report", "ok"]}, "send_fail": ["T1"]})
    r = w.run(root=root)
    m = line_of(r)
    S.eq("repair refused: only T1 and its relaunch", units(w), ["T1", "T1"])
    S.ok("repair refused: the run ends failed on the rejection", bool(m) and m.group(2) == "failed" and "rejected" in m.group(3), "got %r" % r.stdout[-300:])


def case_ending_asks_once(root, S):
    """The end mail of a run asks Orca once (review F6): with every status send answering runtime_unavailable the run still ends at once, not after APEX_ORCA_RETRY_S.
    Seen red: FAIL: ending: the end mail does not wait out the retry bound: got 20+ s, want under 10"""
    w = world(tasks=[task("T1", 1, ["src/a.py"])], behave={"status_down": True})
    t0 = time.time()
    r = w.run("--orchestrator", ORCH, root=root, APEX_ORCA_RETRY_S="20", APEX_ORCA_RETRY_POLL_S="0.5")
    took = time.time() - t0
    m = line_of(r)
    S.ok("ending: the run is done", bool(m) and m.group(2) == "done", "got %r %r" % (r.stdout[-300:], r.stderr[-200:]))
    S.ok("ending: the end mail does not wait out the retry bound: got %.0f s, want under %d" % (took, 12 * T), took < 12 * T)


def case_steer_down(root, S):
    """Orca down past the bound during `steer`'s peek is OrcaDown, a fenced run that says so, not a closed terminal (review G-F7).
    Seen red: FAIL: steer down: the stop names Orca, not the terminal: got 'the run's terminal term_1 was closed ...'"""
    w = world(tasks=[task("T1", 1, ["src/a.py"])], behave={"units": {"T1": "hang"}, "down_check": 1})
    r = w.run("--orchestrator", ORCH, root=root, APEX_ORCA_RETRY_S="1", APEX_ORCA_RETRY_POLL_S="0.05")
    last = r.stdout.strip().splitlines()[-1] if r.stdout.strip() else ""
    S.ok("steer down: the stop names Orca, not the terminal: got %r" % last[:200], "did not answer" in last and "was closed" not in last, last)
    S.eq("steer down: fenced (exit 3)", r.returncode, 3)


def case_down_is_caught(root, S):
    """Orca down past the bound where a run must not simply stop on it: the pause lists the worker it could not stop and goes on, and a resume that cannot ask which worker
    a cut start made ends as a paused run does, not with a refusal of its own."""
    from apex.execute import orca, run as run_mod
    r = object.__new__(run_mod.Run)
    r.st = {"workers": {"T1/1": {"unit": "T1", "dispatch": "ctx_1", "line": None, "released": False}}}
    r.save, r.orca_run = lambda: None, "run_1"
    real = orca.stop, orca.worker_in
    orca.stop = orca.worker_in = raising(orca.OrcaDown("Orca did not answer: runtime_unavailable"))
    try:
        try:
            live, failed = r.pause()
        except orca.OrcaDown as e:
            live, failed = None, [str(e)]
        S.ok("down: the pause goes on and names the worker -> %s" % failed, live == [] and len(failed) == 1 and "ctx_1" in failed[0])
        try:
            r.cut_start(run_mod.Job("T1", "executor", "sonnet", "brief.md", "abc1234", None), 1, {"path": "p", "branch": "b"})
            got = None
        except Exception as e:
            got = type(e).__name__
        S.eq("down: a cut start lets Orca down through", got, "OrcaDown")
    finally:
        orca.stop, orca.worker_in = real


def case_no_answer_pauses(root, S):
    """A call Orca gave no answer to (the CLI died: no JSON, no word of TRANSIENT) pauses the run, whichever call it was: needs-owner, exit 3, state `active`.
    Seen red: FAIL: no answer (check): paused -> '... failed: orca: orca orchestration check failed (exit 1): orca: program not found': got (1, 'failed'), want (3, 'active')
      FAIL: no answer: a missing program is no word on a dispatch: got True, want False"""
    from apex.execute import orca, run as run_mod
    ask = {"mode": "ask", "question": "which colour?"}
    for label, cmds, unit, orch in (("check", ["orchestration check", "terminal show"], "hang", True), ("worker-show", ["orchestration worker-show"], "ok", False),
                                    ("worker-read", ["orchestration worker-read"], "ok", False), ("worker-release", ["orchestration worker-release"], "ok", False),
                                    ("send", ["orchestration send"], ask, True), ("run-use", ["orchestration run-use"], "ok", False)):
        w = world(tasks=[task("T1", 1, ["src/a.py"])], behave={"units": {"T1": unit}, "no_answer": cmds})
        args = ["--orchestrator", ORCH] if orch else []
        if label == "run-use":  # asked by a resume only: the run is cut by another lost answer first
            w.behave.update(no_answer=[], down_shows=10 ** 6)
            w.set_behave()
            w.run(root=root, APEX_ORCA_RETRY_S="1", **FAST)
            run = w.runs()[0] if w.runs() else ""
            w.behave.update(no_answer=cmds, down_shows=0)
            w.set_behave()
            args = ["--resume", run]
        r = w.run(*args, root=root, **FAST)
        last = r.stdout.strip().splitlines()[-1] if r.stdout.strip() else ""
        run = w.runs()[0] if w.runs() else ""
        st = w.state(run) if run else {}
        S.eq("no answer (%s): paused -> %r" % (label, last[:200]), (r.returncode, st.get("state")), (3, "active"))

    r = object.__new__(run_mod.Run)
    r.st, r.save, r.orca_run = {"workers": {}}, lambda: None, "run_1"
    real = orca.worker_in
    orca.worker_in = raising(orca.OrcaError("orca orchestration worker-list: [Errno 32] Broken pipe"))
    try:
        r.cut_start(run_mod.Job("T1", "executor", "sonnet", "brief.md", "abc1234", None), 1, {"path": "p", "branch": "b"})
        got = None
    except Exception as e:
        got = type(e).__name__
    finally:
        orca.worker_in = real
    S.eq("no answer (cut start): the run pauses on the error itself", got, "OrcaError")
    S.eq("no answer: a missing program is no word on a dispatch", orca.unknown_dispatch(orca.OrcaError("orca orchestration worker-show: [Errno 2] program not found on PATH: 'orca'")), False)


def case_limit_unanswered(root, S):
    """A worker past its limit or its question limit that Orca gives no answer about pauses the run; only one Orca answered about ends it failed."""
    from apex.execute import orca, run as run_mod
    r = object.__new__(run_mod.Run)
    r.st, r.save, r.ending, r.limit, r.keep_report = {}, lambda: None, False, lambda role: 1, lambda rec: None
    real = orca.show, orca.release
    orca.release = raising(orca.OrcaError("orca orchestration worker-stop: [Errno 32] Broken pipe"))
    try:
        for label, info, more in (("run limit", {"state": "running"}, {}), ("question limit", {"state": "ready", "activity": "idle"}, {"asking": 1.0, "ask_since": 1.0, "asked_idle": True})):
            orca.show = lambda d, retry=True, info=info: dict(info)
            rec = dict({"unit": "T1", "role": "executor", "dispatch": "ctx_1", "released": False, "started": 0.0, "idle_since": None}, **more)
            try:
                r.poll(rec)
                got = None
            except Exception as e:
                got = (type(e).__name__, "was stopped" in str(e))
            S.eq("limit unanswered (%s): the run pauses on the error itself" % label, got, ("OrcaError", False))
    finally:
        orca.show, orca.release = real


def case_idle_looked_twice(root, S):
    """A worker that is idle for the window with no reply line may only have paused: it is looked at once more, a window later, before it is taken as ended and another
    one may start. One seen working again in between is looked at twice the next time too.
    Seen red: FAIL: idle (paused, then its line): got ['still waiting', 'done'], want [None, 'done']"""
    from apex.execute import orca, run as run_mod
    idle, busy = {"state": "ready", "activity": "idle", "waitingOnHuman": False}, {"state": "running"}
    r = object.__new__(run_mod.Run)
    r.st, r.save, r.limit, r.idle_s = {}, lambda: None, lambda role: 10 ** 10, 0
    r.settle = lambda rec, state=None: None
    done = "done /w/.apex-agent/r-1/T1/report.json commits=1"
    real = orca.show
    try:
        for label, shows, texts, want in (("paused, then its line", [idle, idle], ["still waiting", done], [None, "done"]),
                                          ("no line ever", [idle, idle], ["still waiting", "still waiting"], [None, "still waiting"]),
                                          ("working in between", [idle, busy, idle, idle], ["still waiting"] * 3, [None, None, None, "still waiting"])):
            rec = {"unit": "T1", "role": "executor", "dispatch": "ctx_1", "released": False, "started": time.time(), "idle_since": None, "line": None}
            said, got = iter(texts), []
            r.reply = lambda rec: next(said)
            for info in shows:
                orca.show = lambda d, retry=True, info=info: dict(info)
                line = r.poll(rec)
                got.append("done" if line == done else line)
            S.eq("idle (%s)" % label, got, want)
    finally:
        orca.show = real


def case_exited(root, S):
    """A worker whose session exited without settling is judged by its last line: at once when that is a reply line, else after the grace a succeeded one gets.
    No idle window, no second look. An open question of it is waited for, and a paused one is sent on as a stopped one is.
    Seen red: FAIL: exited, not settled, no reply line yet: waited for: got 'cut mid-sentence', want None; FAIL: exited while asking: not judged: got 'done ...', want None;
    FAIL: paused, exited, stop_unknown: sent on: got (None, [], True), want (None, ['T1'], False)"""
    from apex.execute import orca, run as run_mod
    r = object.__new__(run_mod.Run)
    r.st, r.save, r.limit, r.idle_s, r.settle, r.unhold = {}, lambda: None, lambda role: 10 ** 10, 10 ** 10, lambda rec, state=None: None, lambda: None
    sent = []
    r.unpause = lambda rec: (sent.append(rec["unit"]), rec.update(paused=False))
    done = "done /w/.apex-agent/r-1/T1/report.json commits=1"
    said = ["cut mid-sentence"]
    r.reply = lambda rec: said[0]
    real = orca.show

    def rec(**more):
        return dict({"unit": "T1", "role": "executor", "dispatch": "ctx_1", "released": False, "started": time.time(), "idle_since": None, "line": None}, **more)

    def see(state, liveness):
        orca.show = lambda d, retry=True: {"state": state, "liveness": liveness, "waitingOnHuman": "unknown"}

    try:
        see("ready", "exited")
        w = rec()
        S.eq("exited, not settled, no reply line yet: waited for", r.poll(w), None)
        w["settled_since"] = (w.get("settled_since") or time.time()) - 100
        S.eq("exited, not settled, still none after the grace: judged", r.poll(w), "cut mid-sentence")
        said[0] = done
        S.eq("exited, not settled, its reply line there: judged at once", r.poll(rec()), done)
        said[0] = "cut mid-sentence"
        see("failed", "exited")
        S.eq("control: a failed one is judged at once", r.poll(rec()), "cut mid-sentence")
        said[0] = done
        see("ready", "live")
        S.eq("control: a live one is waited on", r.poll(rec()), None)

        see("ready", "exited")
        asking = rec(asking=time.time(), ask_since=time.time())
        S.eq("exited while asking: not judged", r.poll(asking), None)
        r.st["relay"] = {"msg_1": {"dispatch": "ctx_1", "answer": None}}
        S.eq("exited while asking, no answer yet: not judged", r.poll(asking), None)
        r.st["relay"]["msg_1"]["answer"] = "msg_2"
        S.eq("exited, its question answered: judged", r.poll(asking), done)
        r.st = {}

        for label, state, liveness, want in (("paused, exited, stop_unknown: sent on", "stop_unknown", "exited", (None, ["T1"], False)),
                                             ("paused, exited, ready: sent on", "ready", "exited", (None, ["T1"], False)),
                                             ("control: paused, stopping and live: only polled", "stopping", "live", (None, [], True)),
                                             ("control: paused, it succeeded before the stop: judged", "succeeded", "exited", (done, [], False))):
            see(state, liveness)
            del sent[:]
            w = rec(paused=True)
            S.eq(label, (r.poll(w), sent, w["paused"]), want)
    finally:
        orca.show = real


def case_close_refusal(root, S):
    """A paused closing run refuses a second one of its own branch and repository only, and the refusal claims no run number.
    Seen red: FAIL: paused on another branch: a close starts: got 'refused'; FAIL: refused: no run folder is left: got [..'-close-..-1'], want []"""
    from apex import config
    from apex.execute import close as close_mod
    repo, other = helpers.toy_repo(), helpers.toy_repo({"README": "another\n"})
    phase = os.path.join(repo, ".apex", "milestones", "v1", "phases", "01-alpha")
    os.makedirs(phase)
    cfg = config.load(repo, quiet=True)
    head = helpers.git(repo, "rev-parse", "HEAD").strip()
    runs = os.path.join(config.apex_dir(repo), "runs")
    saved = close_mod.prepare.need_orca, close_mod.run_mod.all_states, close_mod.run_mod.drive, close_mod.run_mod.load_state
    close_mod.prepare.need_orca = lambda: None
    close_mod.run_mod.drive = lambda *a: ("done", "", [])
    close_mod.run_mod.load_state = lambda top, run: {}
    try:
        for label, branch, checkout, want in (("paused on another branch: a close starts", "other", repo, "started"), ("paused in another repository: a close starts", "master", other, "started"),
                                             ("paused on this branch of this repository: refused", "master", repo, "refused")):
            st = {"run": "01-alpha-close-abc-1", "state": "active", "branch": branch, "part_dir": phase, "args": {"from": "close", "checkout": checkout}}
            close_mod.run_mod.all_states = lambda top, part_dir=None, st=st: [st]
            before = sorted(os.listdir(runs)) if os.path.isdir(runs) else []
            try:
                close_mod._fresh(repo, cfg, phase, {"size": {"tag": "normal"}, "tasks": []}, head, head, lambda line: None)
                got = "started"
            except close_mod.WaveError:
                got = "refused"
            S.eq(label, got, want)
        S.eq("refused: no run folder is left", sorted(set(os.listdir(runs)) - set(before)), [])
    finally:
        close_mod.prepare.need_orca, close_mod.run_mod.all_states, close_mod.run_mod.drive, close_mod.run_mod.load_state = saved


def case_resume_idle_clock(root, S):
    """A resumed run starts the idle clock of each worker anew: the window and the second look are those of the process that polls.
    Seen red: FAIL: resumed: the idle clock is anew: got (1.0, True), want (None, None)"""
    from apex.execute import run as run_mod
    r = object.__new__(run_mod.Run)
    rec = {"unit": "T1", "idle_since": 1.0, "looked": True}
    r.st, r.counts, r.replay_repairs = {"workers": {"T1/1": rec}}, {}, lambda job, rec: None
    got = r.launch(run_mod.Job("T1", "executor", "m", "b", "h", None))
    S.eq("resumed: the idle clock is anew", (got["idle_since"], got.get("looked")), (None, None))


def case_sent_on_line(root, S):
    """A worker sent on writes in the same session, whose transcript still ends in the line it wrote before until it writes again: that line is not taken at
    once, idle or settled. One that stays through the wait is judged, since a rewritten report may end in the same words.
    Seen red: FAIL: sent on (ready): got ['old', 'new'], want [None, 'new']"""
    from apex.execute import orca, run as run_mod
    r = object.__new__(run_mod.Run)
    r.st, r.save, r.limit, r.idle_s, r.settle = {}, lambda: None, lambda role: 10 ** 10, 0, lambda rec, state=None: None
    old, new = ("done /w/.apex-agent/r-1/T1/report.json commits=%d" % n for n in (1, 2))
    real = orca.show
    try:
        for state, idle_s, then, want in (("ready", 0, new, [None, "new"]), ("ready", 0, old, [None, "old"]), ("succeeded", 60, new, [None, "new"])):
            orca.show = lambda d, retry=True, state=state: {"state": state, "activity": "idle", "waitingOnHuman": False}
            r.idle_s = idle_s
            rec = {"unit": "T1", "role": "executor", "dispatch": "ctx_2", "released": False, "started": time.time(), "idle_since": None, "line": None, "repaired_lines": [old]}
            texts = iter([old, then])
            r.reply = lambda rec: next(texts)
            got = [{old: "old", new: "new"}.get(x, x) for x in (r.poll(rec), r.poll(rec))]
            S.eq("sent on (%s)" % state, got, want)
    finally:
        orca.show = real


def case_idle_window_past_limit(root, S):
    """The window added for a second look is not ended by the worker's limit: the worker is settled and judged as after one window, and the run goes on. A worker
    still waiting for its first look is stopped at its limit as ever.
    Seen red: FAIL: limit in the second window: got 'Stop', want 'still waiting'"""
    from apex.execute import orca, run as run_mod
    r = object.__new__(run_mod.Run)
    r.st, r.save, r.ending, r.idle_s, r.keep_report = {}, lambda: None, False, 0, lambda rec: None
    r.reply, r.settle = lambda rec: "still waiting", lambda rec, state=None: None
    real = orca.show, orca.release
    orca.show, orca.release = lambda d, retry=True: {"state": "ready", "activity": "idle", "waitingOnHuman": False}, lambda *a: None
    try:
        for label, looks, want in (("limit in the second window", 1, "still waiting"), ("limit before the first look", 0, "Stop")):
            r.limit = lambda role: 10 ** 10
            rec = {"unit": "T1", "role": "executor", "dispatch": "ctx_1", "released": False, "started": time.time() - 100, "idle_since": None, "line": None}
            for _ in range(looks):
                r.poll(rec)
            r.limit = lambda role: 1
            try:
                got = r.poll(rec)
            except run_mod.Stop as e:
                got = type(e).__name__
            S.eq(label, got, want)
    finally:
        orca.show, orca.release = real


def case_stop_unconfirmed(root, S):
    """A stop Orca cannot confirm is no answer: a worker past its limit pauses the run, not ends it. One Orca refused to stop ends it, and the reason does not say it was stopped.
    Seen red: FAIL: stop (stop_unknown): got ('Stop', True, False), want ('OrcaRefused', False, False)
      FAIL: stop (internal): got ('Stop', True, False), want ('Stop', False, True)"""
    from apex.execute import orca, run as run_mod
    r = object.__new__(run_mod.Run)
    r.st, r.save, r.ending, r.limit, r.keep_report = {}, lambda: None, False, lambda role: 1, lambda rec: None
    real = orca.show, orca.release
    orca.show = lambda d, retry=True: {"state": "running"}
    try:
        for code, want in (("stop_unknown", ("OrcaRefused", False, False)), ("internal", ("Stop", False, True))):
            orca.release = raising(orca.OrcaRefused("orca orchestration worker-stop failed (exit 1): %s: Stop of ctx_1 is unconfirmed." % code))
            try:
                r.poll({"unit": "T1", "role": "executor", "dispatch": "ctx_1", "released": False, "started": 0.0, "idle_since": None})
                got = None
            except Exception as e:
                got = (type(e).__name__, "was stopped" in str(e), "could not be stopped (" in str(e) and code in str(e))
            S.eq("stop (%s)" % code, got, want)
    finally:
        orca.show, orca.release = real


def case_cut_off_unanswered(root, S):
    """A best-effort job whose follow-up and whose release both get no answer pauses the run with the record whole: its line, why it gave up, and the hold on its worktree.
    A resume then judges the record and starts no second worker.
    Seen red: FAIL: cut off: the paused record is whole: got (None, None, []), want ('failed: no answer to the follow-up', 'no answer to the follow-up', ['wt'])"""
    from apex.execute import orca, run as run_mod
    saved = [{}]
    r = object.__new__(run_mod.Run)
    r.st, r.ending, r.poll_s, r.hold, r.signal, r.keep_report = {}, False, 0, True, None, lambda rec: None
    rec = {"unit": "fix-1", "dispatch": "ctx_1", "worktree": "wt", "state": "succeeded", "released": True, "line": None}
    r.save = lambda: saved.append(json.loads(json.dumps({"rec": rec, "st": r.st})))
    real = orca.release
    orca.release = raising(orca.OrcaError("orca orchestration worker-release: [Errno 32] Broken pipe"))
    try:
        try:
            r.cut_off(rec, run_mod.NoAnswer("needs-owner", "no answer to the follow-up"))
            got = None
        except Exception as e:
            got = type(e).__name__
    finally:
        orca.release = real
    S.eq("cut off: the run pauses on the error itself", got, "OrcaError")
    last = saved[-1]
    S.eq("cut off: the paused record is whole", (last.get("rec", {}).get("line"), last.get("rec", {}).get("gave_up"), list(last.get("st", {}).get("held") or {})),
         ("failed: no answer to the follow-up", "no answer to the follow-up", ["wt"]))


def case_terminal_unanswered(root, S):
    """Only a terminal Orca says is closed or detached fences the run; an Orca that does not answer `terminal show` does not. A follow-up with no answer then ends as any
    other (case_repair_no_answer), the next worker starts, and at the end a terminal Orca would neither close nor show stays named in `release_errors`.
    Seen red: FAIL: unanswered: the second worker starts and the run is done: got "... needs-owner: the run's terminal term_1 was closed; ..."
      FAIL: unanswered: a terminal not closed and not shown stays in the state, named -> {..., 'terminal': None, ...}"""
    w = world(tasks=[task("T1", 1, ["src/a.py"])], behave={"units": {"T1": ["bad-report", "ok"]}, "send_timeout": ["T1"], "down_check": 1})
    r = w.run(root=root)
    m = line_of(r)
    S.ok("unanswered: a follow-up with no answer ends needs-owner naming the dispatch", bool(m) and m.group(2) == "needs-owner" and "ctx_1" in m.group(3), "got %r %r" % (r.stdout[-300:], r.stderr[-200:]))
    S.eq("unanswered: no second T1", units(w), ["T1"])
    w = world(tasks=[task("T1", 1, ["src/a.py"]), task("T2", 2, ["src/b.py"])], behave={"units": {"T1": "ok", "T2": "ok"}, "down_check": 1})
    r = w.run(root=root)
    m = line_of(r)
    S.ok("unanswered: the second worker starts and the run is done", bool(m) and m.group(2) == "done", "got %r %r" % (r.stdout[-300:], r.stderr[-200:]))

    from apex.execute import orca, run as run_mod
    ns = run_mod.Run.__new__(run_mod.Run)
    ns.orchestrator, ns.top = None, helpers.mkdtemp("apex-finish-")
    st = {"run": "r-1", "workers": {}, "worktrees": [], "terminal": "term_1", "terminal_made": True}
    real = orca.result
    orca.result = raising(orca.OrcaError("orca terminal close failed (exit 1): runtime_unavailable: Orca is restarting"))
    try:
        run_mod.finish(ns, st, "done", "")
    finally:
        orca.result = real
    S.ok("unanswered: a terminal not closed and not shown stays in the state, named -> %r" % st, st.get("terminal") == "term_1" and any("term_1" in e for e in st.get("release_errors") or []))


def case_sender_unanswered(root, S):
    """The run's own terminal and the one of the environment are given up only for `closed` or `detached`: with no answer from Orca they stay and no terminal is made.
    Seen red: FAIL: sender: recorded, no answer: got 'term_new', want 'term_1'"""
    from apex.execute import orca, run as run_mod
    real = orca.result, orca.terminal_create, os.environ.get("ORCA_TERMINAL_HANDLE")
    orca.terminal_create = lambda *a, **k: "term_new"
    r = object.__new__(run_mod.Run)
    r.top, r.run, r.save = "top", "r-1", lambda: None
    try:
        for label, env, answer, want in (("recorded, no answer", "", orca.OrcaError("orca terminal show: the CLI died"), "term_1"),
                                         ("environment, no answer", "term_env", orca.OrcaError("orca terminal show: the CLI died"), "term_env"),
                                         ("the words with no refusal", "term_env", orca.OrcaError("orca terminal show failed (exit 1): terminal_not_found"), "term_env"),
                                         ("closed", "term_env", orca.OrcaRefused("terminal_not_found: gone"), "term_new")):
            def result(*args, answer=answer):
                if args[1] == "show":
                    raise answer
                return {}
            orca.result = result
            os.environ["ORCA_TERMINAL_HANDLE"] = env
            r.st = {"terminal": "term_1", "terminal_made": True}
            S.eq("sender: %s" % label, r.sender(), want)
    finally:
        orca.result, orca.terminal_create = real[:2]
        os.environ.pop("ORCA_TERMINAL_HANDLE", None)
        if real[2] is not None:
            os.environ["ORCA_TERMINAL_HANDLE"] = real[2]


def case_worktree_list_retried(root, S):
    """`worktree_list` is asked again while Orca restarts (review G-F9). Seen red: FAIL: worktree list: asked again: raised OrcaError runtime_unavailable"""
    from apex.execute import orca
    real, n = orca.result, [0]

    def flaky(*a):
        n[0] += 1
        if n[0] < 3:
            raise orca.OrcaError("orca worktree list failed (exit 1): runtime_unavailable: Orca is restarting")
        return {"worktrees": [{"path": "p"}]}
    os.environ["APEX_ORCA_RETRY_S"], os.environ["APEX_ORCA_RETRY_POLL_S"] = "5", "0.01"
    orca.result = flaky
    try:
        got = orca.worktree_list()
    except orca.OrcaError as e:
        got = "raised %s" % e
    finally:
        orca.result = real
        del os.environ["APEX_ORCA_RETRY_S"], os.environ["APEX_ORCA_RETRY_POLL_S"]
    S.eq("worktree list: asked again", (got, n[0]), ([{"path": "p"}], 3))


def case_kept_gap(root, S):
    """A rejection that a later merged report of the same unit superseded is no gap in the part report (review O-F11); an unsuperseded one stays.
    Seen red: FAIL: kept: the superseded rejection is no gap: got ['executor T1 returned a report that was rejected: x'], want []"""
    from apex.execute import integrate
    gap = "executor T1 returned a report that was rejected: x"
    stop = {"step": "report", "args": {"unit": "T1"}, "result": {"next": "stop", "gap": gap, "rejected": "x"}}
    good = {"step": "report", "args": {"unit": "T1"}, "result": {"next": "merge", "branch": "b", "outside": []}}
    S.eq("kept: the superseded rejection is no gap", integrate._kept("/t", [stop, good], head="")["gaps"], [])
    S.eq("kept: a rejection nothing superseded stays (control)", integrate._kept("/t", [stop], head="")["gaps"], [gap])


def case_resume_unknown_dispatch(root, S):
    """A resumed run whose recorded worker Orca no longer knows ends needs-owner, not failed (review O-F7). Seen red: FAIL: unknown dispatch: needs-owner: got 'failed'"""
    w = world(tasks=[task("T1", 1, ["src/a.py"])], behave={"down_shows": 10 ** 6, "units": {"T1": "ok"}})
    r = w.run(root=root, APEX_ORCA_RETRY_S="1", APEX_ORCA_RETRY_POLL_S="0.02")
    m = re.search(r"run (\S+) needs-owner", r.stdout)
    if not m:
        S.ok("unknown dispatch: the first run is fenced", False, "got %r" % r.stdout[-300:])
        return
    run = m.group(1)
    w.behave["down_shows"] = 0
    w.set_behave()
    w.edit_fake_state(lambda d: d["dispatches"].clear())
    r2 = w.run("--resume", run, root=root)
    m2 = line_of(r2)
    S.ok("unknown dispatch: needs-owner, naming the dispatch: got %r" % (m2.group(2) if m2 else r2.stdout[-200:]), bool(m2) and m2.group(2) == "needs-owner" and "dispatch" in m2.group(3), "got %r" % r2.stdout[-300:])


def case_start_left_open(root, S):
    """An executor whose start fails and leaves something open is tried once more in a new worktree; when that fails too, the run ends failed with Orca's own words.
    Control, seen red with `orca.left_open` answering False: FAIL: left open once: ... got ('needs-owner', ['T1'], 1), want ('done', ['T1', 'T1'], 2)
    Seen red while they were dropped: FAIL: left open twice: the end of the run says why: 'executor did not return: T1'"""
    w = world(tasks=[task("T1", 1, ["src/a.py"])], behave={"units": {"T1": ["fail", "ok"]}, "start_unsure": {"T1": "left open"}})
    m = line_of(w.run(root=root))
    S.eq("left open once: the run ends done, one worktree for each try", (m and m.group(2), units(w), len({x["worktree"] for x in w.starts()})), ("done", ["T1", "T1"], 2))
    w = world(tasks=[task("T1", 1, ["src/a.py"])], behave={"units": {"T1": "fail"}, "start_unsure": {"T1": "left open"}})
    r = w.run(root=root)
    m = line_of(r)
    S.ok("left open twice: the end of the run says why: %r" % (m and m.group(3)), bool(m) and m.group(2) == "failed" and "the agent never got ready" in m.group(3), r.stdout[-300:])


def case_gate_command_quoted(root, S):
    """A run with every task already on the branch names the command that runs the gate, and a shell reads the part folder and the branch back whole. Seen red with the
    two `shlex.quote` of the line taken out:
      FAIL: gate command: read back: got [... '--part-dir', '...apex-quote-...a', 'b01-x', '--branch', 'apex/a&b', '--from', 'gate']"""
    from apex.execute import orca, run as run_mod
    part = os.path.join(helpers.mkdtemp("apex-quote-"), "a b", "01-x")
    r = run_mod.Run.__new__(run_mod.Run)
    r.part, r.run, r.repo, r.st = part, "r-1", part, {"repo_added": True}
    r.args = {"done": ["T1"], "from": None, "fix": None, "waves": [{"n": 1, "tasks": [{"id": "T1"}]}], "branch": "apex/a&b"}
    r.sender, r.save, r.phase_parent = lambda: "term", lambda: None, lambda: None
    made, orca.run_create = orca.run_create, lambda *a: "orca-run"
    try:
        r.execute()
        why = "no stop"
    except run_mod.Stop as e:
        why = e.reason
    finally:
        orca.run_create = made
    # the review is the close's, not this command's. Seen red: FAIL: gate command: read back: got []
    S.eq("gate command: read back", shlex.split(why.partition("to run the gate on it: ")[2]),
         ["apex", "wave", "run", "--part-dir", part, "--branch", "apex/a&b", "--from", "gate"])


CASES = [case_gate_command_quoted, case_start_left_open, case_retrying, case_down_retried, case_down_fenced, case_repair, case_outside_kept, case_repair_follow_up_delivery, case_repair_send_fails, case_repair_no_answer, case_progress_closed, case_end_closed, case_close_closed, case_repair_rejected_again, case_resume_repair, case_repair_refused_not_marked, case_ending_asks_once, case_steer_down, case_down_is_caught, case_no_answer_pauses, case_limit_unanswered, case_idle_looked_twice, case_idle_window_past_limit, case_exited, case_close_refusal, case_sent_on_line, case_resume_idle_clock, case_stop_unconfirmed, case_cut_off_unanswered, case_terminal_unanswered, case_sender_unanswered, case_worktree_list_retried, case_kept_gap, case_resume_unknown_dispatch]

if __name__ == "__main__":
    try:
        picked = [c for c in CASES if not sys.argv[1:] or c.__name__ in sys.argv[1:]]
        s.ok("the cases named exist -> %d of %r" % (len(picked), sys.argv[1:]), len(picked) == (len(sys.argv[1:]) or len(CASES)))
        for case in picked:
            case(ROOT, s)
    finally:
        with WORLDS_LOCK:
            worlds = list(WORLDS)
        for w in worlds:
            w.stop()
    s.done()
