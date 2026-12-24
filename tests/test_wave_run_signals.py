#!/usr/bin/env python3
"""Signal handling in `apex wave run` (SIGTERM, SIGHUP, SIGINT): lib/apex/execute/run.py `drive()`.

Reuses World and fake_orca helpers from tests/wave_run_world.py without modifying it. Each signal is sent to a live
`apex wave run` subprocess holding an active worker and a created sender terminal. An interrupt is a pause: the run exits 3,
stops (never releases) every active dispatch, leaves its state `active` and names both ways on; `--resume` carries on. No
signal reaches a Windows child, so `case_interrupt` raises the interrupt inside the run and runs everywhere.

Seen red while an interrupt ended the run (`case_interrupt`):
  FAIL: interrupt: the run is paused, exit 3 -> exit 1, 'run <id> failed: interrupted by SIGINT'
  FAIL: interrupt: the state stays active: got 'failed', want 'active'
  FAIL: interrupt: --resume reaches done: exit 2, 'apex wave: run <id> ended failed: there is nothing to resume'

Seen red before any signal handling, when an interrupt still ended the run failed, on unfixed execute/run.py (7b560c1):
  FAIL: SIGTERM: exits cleanly with code 1: got -15, want 1
  FAIL: SIGTERM: dispatch ctx_1 received worker-stop then worker-release: got [], want ['worker-stop', 'worker-release']
  FAIL: SIGTERM: created sender terminal was closed: terminals={'term_1': {'title': 'apex run ...', 'worktree': '...', 'open': True}}
  FAIL: SIGTERM: state.json state is failed: got 'active', want 'failed'
  FAIL: SIGTERM: state.json why names SIGTERM: result=None
  FAIL: SIGHUP: exits cleanly with code 1: got -1, want 1
  FAIL: SIGHUP: dispatch ctx_1 received worker-stop then worker-release: got [], want ['worker-stop', 'worker-release']
  FAIL: SIGHUP: created sender terminal was closed: terminals={'term_1': {'title': 'apex run ...', 'worktree': '...', 'open': True}}
  FAIL: SIGHUP: state.json state is failed: got 'active', want 'failed'
  FAIL: SIGHUP: state.json why names SIGHUP: result=None
  FAIL: SIGINT: exits cleanly with code 1: got -2, want 1
  FAIL: SIGINT: state.json state is failed: got 'active', want 'failed'
  FAIL: SIGINT: state.json why names SIGINT: result=None

(The three controls that ran these cases against a copy of run.py without its signal handling are cut: the owner's cut of inline mutants to
security and data-loss invariants; the cases are the plain checks.)

Seen red on 6801f69 before Run.call interrupt propagation and full-exit finish() signal guard:
  FAIL: gate grandchild: sleep grandchild dies within 2.0 s: grandchild pid 11292 still alive after SIGTERM to wave run
  FAIL: revert grandchild: sleep grandchild dies within 2.0 s: grandchild pid 11488 still alive after SIGTERM to wave run
  FAIL: finish signal guard: probe exited 0: rc=-2 stderr='... File ".../lib/apex/execute/run.py", line 810, in _on_signal\n    raise KeyboardInterrupt\nKeyboardInterrupt\n'
"""
import json
import os
import signal
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import helpers  # noqa: E402
import wave_run_world as twr  # noqa: E402

ROOT = helpers.ROOT
T = twr.T
SIGNALS = [s for s in (signal.SIGTERM, getattr(signal, "SIGHUP", None), signal.SIGINT) if s is not None]


def _pid_dead(pid):
    sys.path.insert(0, os.path.join(ROOT, "lib"))
    from apex import sysutil
    return not sysutil.pid_alive(pid)


def _stop_child(p):
    if p is None:
        return
    if p.poll() is None:
        try:
            p.terminate()
            p.wait(timeout=5 * T)
        except (OSError, subprocess.TimeoutExpired):
            if p.poll() is None:
                helpers.deliberate_kill("test_wave_run_signals child cleanup")
                p.kill()
                p.wait()
    for stream in (p.stdout, p.stderr):
        if stream:
            try:
                stream.close()
            except OSError:
                pass


def _start_signalable(w, root, *flags, **env):
    """Launch `apex wave run` with SIGINT/SIGHUP/SIGTERM un-ignored in the child so signals always reach it."""
    saved = {}
    for sig in SIGNALS:
        cur = signal.getsignal(sig)
        if cur == signal.SIG_IGN:
            saved[sig] = cur
            signal.signal(sig, signal.default_int_handler if sig == signal.SIGINT else signal.SIG_DFL)
    try:
        return twr.start_run(w, root, *flags, **env)
    finally:
        for sig, prev in saved.items():
            signal.signal(sig, prev)


def case_signal(root, S, sig):
    name = signal.Signals(sig).name
    w = twr.World(tasks=[twr.task("T1", 1, ["src/a.py"])], behave={"units": {"T1": ["hang", "ok"]}})
    p = None
    try:
        p = _start_signalable(w, root, APEX_RUN_LIMIT_S="60")
        started = twr.wait_for(
            lambda: p.poll() is not None or (
                w.runs()
                and any(x.get("dispatch") for x in w.state(w.runs()[0])["workers"].values())
                and any(t.get("open") for t in w.terminals().values())
            ),
            secs=20 * T,
        )
        S.ok("%s: run started an active worker and sender terminal" % name,
             bool(started) and p.poll() is None,
             "poll=%r runs=%r terminals=%r" % (p.poll(), w.runs(), w.terminals()))
        if not started or p.poll() is not None:
            return
        run = w.runs()[0]
        dispatches = [x["dispatch"] for x in w.state(run)["workers"].values() if x.get("dispatch")]
        S.ok("%s: at least one active dispatch in state.json" % name, bool(dispatches), "workers=%r" % w.state(run)["workers"])

        p.send_signal(sig)
        res = twr.finish_run(p, timeout=20 * T)
        S.eq("%s: exits cleanly with code 3" % name, res.returncode, 3)
        m = twr.line_of(res)
        S.ok("%s: result line is a pause naming %s" % (name, name),
             bool(m) and m.group(2) == "needs-owner" and "paused by %s" % name in m.group(3),
             "stdout=%r stderr=%r" % (res.stdout[-300:], res.stderr[-300:]))

        calls = w.calls()
        for did in dispatches:
            ops = [c["argv"][1] for c in calls if c.get("dispatch") == did and c["argv"][:2] in (["orchestration", "worker-stop"], ["orchestration", "worker-release"])]
            S.eq("%s: dispatch %s was stopped and not released" % (name, did), ops, ["worker-stop"])
        S.eq("%s: state.json stays active" % name, w.state(run).get("state"), "active")
        res = w.run("--resume", run, root=root)
        m = twr.line_of(res)
        S.ok("%s: --resume reaches done" % name, bool(m) and m.group(2) == "done", "stdout=%r stderr=%r" % (res.stdout[-300:], res.stderr[-300:]))
        S.eq("%s: the worker was started once" % name, twr.units(w), ["T1"])
    finally:
        _stop_child(p)
        w.stop()
        for d in (w.dir, w.scene.repo, w.scene.conf, os.path.dirname(w.scene.cwd)):
            helpers.remove(d)


INTERRUPTED = r"""
import runpy, sys
sys.path.insert(0, %r)
from apex.execute import run as run_mod
poll = run_mod.Run.poll

def interrupted(self, rec):
    if rec["unit"] == "T2":
        raise KeyboardInterrupt
    return poll(self, rec)

run_mod.Run.poll = interrupted
sys.argv = %r
runpy.run_path(sys.argv[0], run_name="__main__")
"""


def case_interrupt(root, S):
    """T2 (wave 2) is running when the run is interrupted. The pause stops it and keeps everything; `--resume` sends it one follow-up and carries on; `apex wave remove` drops
    the run instead. A worker Orca would not stop is named, and the resume polls it. One whose stop Orca could not confirm is named too, and the resume waits for Orca to know
    and then sends it on. Seen red while only a confirmed stop was marked: FAIL: interrupt, stop unconfirmed: no worker was started twice: got ['T1', 'T2', 'T2'], want ['T1', 'T2']"""
    for label, extra in (("interrupt", {}), ("interrupt, stop refused", {"stop_fail": {"T2": ["internal", "cannot stop"]}}), ("interrupt, stop unconfirmed", {"stop_unknown": {"T2": 3}, "units": {"T2": ["hang", "ok"]}}),
                         ("interrupt, dropped", {})):
        w = twr.world(tasks=[twr.task("T1", 1, ["src/a.py"]), twr.task("T2", 2, ["src/b.py"])], behave=dict({"units": {"T2": "later"}}, **extra))
        code = INTERRUPTED % (os.path.join(root, "lib"), w.argv(root)[1:])
        r = subprocess.run([sys.executable, "-c", code], cwd=w.cwd, env=w.env(), capture_output=True, text=True, timeout=60 * T)
        m = twr.line_of(r)
        run, why = (m.group(1), m.group(3)) if m else (w.runs()[0], "")
        S.ok("%s: the run is paused, exit 3" % label, r.returncode == 3 and bool(m) and m.group(2) == "needs-owner" and "paused by SIGINT" in why, "exit %d, %r %r" % (r.returncode, m and m.group(0), r.stderr[-300:]))
        S.ok("%s: the message names both ways on" % label, "apex wave run --resume %s" % run in why and "apex wave remove --run %s" % run in why, why)
        S.eq("%s: the state stays active" % label, w.state(run)["state"], "active")
        # Seen red before `--open` existed: FAIL: interrupt: `wave list --open` names the paused run: got ''
        said = helpers.apex(w.cwd, "wave", "list", "--open", env=w.env()).stdout
        S.ok("%s: `wave list --open` names the paused run" % label, said.startswith(run + " ") and "`apex wave run --resume %s`" % run in said, "got %r" % said)
        t2 = [d for d in w.dispatches().values() if d["unit"] == "T2"]
        S.eq("%s: T2 is stopped, not released" % label, [(d["state"], d["released"]) for d in t2], [("running" if "stop_fail" in extra else "stopped", False)])
        if extra:
            S.ok("%s: the message names the worker" % label, "NOT stopped: T2" in why, why)
            for key in ("stop_fail", "stop_unknown"):
                w.behave.pop(key, None)
            w.set_behave()
        if "dropped" in label:
            r = helpers.apex(w.cwd, "wave", "remove", "--run", run, env=w.env())
            S.ok("%s: `wave remove` releases T2 and ends the run" % label, r.returncode == 0 and w.state(run)["state"] != "active" and all(d["released"] for d in w.dispatches().values()),
                 "exit %d, %r, state %r" % (r.returncode, (r.stdout + r.stderr)[-300:], w.state(run)["state"]))
            r = helpers.apex(w.cwd, "wave", "list", "--open", env=w.env())
            S.eq("%s: the run is open no more" % label, (r.returncode, r.stdout), (0, ""))
            continue
        helpers.write(w.dir, "go-T2", "")
        r = w.run("--resume", run, root=root)
        m = twr.line_of(r)
        S.ok("%s: --resume reaches done" % label, bool(m) and m.group(2) == "done", "exit %d, %r" % (r.returncode, (r.stdout + r.stderr)[-300:]))
        S.eq("%s: no worker was started twice" % label, twr.units(w), ["T1", "T2"])
        mail = [c["send"]["body"] for c in w.calls() if c.get("send") and c["send"]["to"].startswith("dispatch:")]
        S.eq("%s: the stopped worker gets one follow-up, which blames no git change" % label, (len(mail), any("setup had changed" in x for x in mail)), (0 if "stop_fail" in extra else 1, False))


CUT = r"""
import runpy, signal, sys
sys.path.insert(0, %r)
from apex.execute import orca
real, n = orca.%s, [0]

def cut(*a, **k):
    got = real(*a, **k)
    n[0] += 1
    if n[0] == %d:
        signal.raise_signal(signal.SIGINT)
    return got

orca.%s = cut
sys.argv = %r
runpy.run_path(sys.argv[0], run_name="__main__")
"""


def case_interrupt_start(root, S):
    """An interrupt that comes once Orca has started a worker, or reopened it on the resume, and before the run has its dispatch: it waits until the record is saved, so the pause
    stops that worker and the resume knows it. Seen red while it was acted on at once:
      FAIL: interrupt during a start: T2 is recorded and stopped: got ([], ['running']), want (['ctx_2'], ['stopped'])"""
    w = twr.world(tasks=[twr.task("T1", 1, ["src/a.py"]), twr.task("T2", 2, ["src/b.py"])], behave={"units": {"T2": ["hang", "hang", "ok"]}})

    def cut_run(name, nth, *flags):
        code = CUT % (os.path.join(root, "lib"), name, nth, name, w.argv(root, *flags)[1:])
        r = subprocess.run([sys.executable, "-c", code], cwd=w.cwd, env=w.env(), capture_output=True, text=True, timeout=60 * T)
        m = twr.line_of(r)
        rows = [x["dispatch"] for x in w.state(w.runs()[0])["workers"].values() if x["unit"] == "T2"]
        states = [d["state"] for d in w.dispatches().values() if d["unit"] == "T2"]
        return bool(m) and "paused by SIGINT, T2 stopped" in m.group(3), rows, states, (r.stdout + r.stderr)[-300:]
    paused, rows, states, said = cut_run("start", 2)
    S.eq("interrupt during a start: T2 is recorded and stopped", (rows, states), (["ctx_2"], ["stopped"]))
    S.ok("interrupt during a start: the run says it stopped T2", paused, said)
    run = w.runs()[0]
    paused, rows, states, said = cut_run("follow_up", 1, "--resume", run)
    S.eq("interrupt during a follow-up: the new dispatch is recorded and stopped", (rows, states), (["ctx_3"], ["stopped", "stopped"]))
    S.ok("interrupt during a follow-up: the run says it stopped T2", paused, said)
    r = w.run("--resume", run, root=root)
    m = twr.line_of(r)
    S.ok("interrupt during a start: --resume reaches done", bool(m) and m.group(2) == "done", "exit %d, %r" % (r.returncode, (r.stdout + r.stderr)[-300:]))
    S.eq("interrupt during a start: no worker was started twice", twr.units(w), ["T1", "T2"])
    # the parent row is asked for before the start (Orca down can take minutes there), so an interrupt then is acted on at once. Seen red while it was asked for inside the hold:
    #   FAIL: interrupt before a start: T2 was not started: got ['T1', 'T2'], want ['T1']
    w = twr.world(tasks=[twr.task("T1", 1, ["src/a.py"]), twr.task("T2", 2, ["src/b.py"])])
    cut_run("worktree_list", 2)
    S.eq("interrupt before a start: T2 was not started", twr.units(w), ["T1"])
    r = w.run("--resume", w.runs()[0], root=root)
    m = twr.line_of(r)
    S.ok("interrupt before a start: --resume reaches done", bool(m) and m.group(2) == "done", "exit %d, %r" % (r.returncode, (r.stdout + r.stderr)[-300:]))


def case_interrupt_terminal(root, S):
    """The documented path: the run lives in its own terminal A and is interrupted there, `--resume` moves it to a new one, B, and a second pause to C. A Run obeys only the terminal it is
    bound to, so the resume binds the same Run to its terminal (`run-use`) and each worker is sent on in its worktree. Seen red while a resume elsewhere made a new Run:
      FAIL: interrupt, other terminal: T2 was sent on by term_b: got [('consumer_fenced', 'term_b')], want [(None, 'term_b')]
      FAIL: interrupt, other terminal: T2 was started once: got ['T1', 'T2', 'T2'], want ['T1', 'T2']
    With a Run Orca no longer has (`run_not_found`), a new one is made and said, as before."""
    for label, gone in (("interrupt, other terminal", False), ("interrupt, the Run is gone", True)):
        w = twr.world(tasks=[twr.task("T1", 1, ["src/a.py"]), twr.task("T2", 2, ["src/b.py"])], behave={"units": {"T2": ["hang", "ok"] if gone else ["hang", "hang", "ok"]}})
        terms = {"term_%s" % x: {"title": x, "worktree": "path:elsewhere", "open": True} for x in "abc"}
        helpers.write(w.dir, "state.json", json.dumps({"repos": [], "runs": 0, "n": 0, "dispatches": {}, "launches": {}, "terminals": terms, "n_terms": 7}))

        def cut_run(term, *flags):
            code = INTERRUPTED % (os.path.join(root, "lib"), w.argv(root, *flags)[1:])
            return subprocess.run([sys.executable, "-c", code], cwd=w.cwd, env=w.env(ORCA_TERMINAL_HANDLE=term), capture_output=True, text=True, timeout=60 * T)
        cut_run("term_a")
        run = w.runs()[0]
        if gone:
            w.behave["run_use_fail"] = True
            w.set_behave()
        else:
            r = subprocess.run([sys.executable, "-c", (CUT % (os.path.join(root, "lib"), "follow_up", 1, "follow_up", w.argv(root, "--resume", run)[1:]))],
                               cwd=w.cwd, env=w.env(ORCA_TERMINAL_HANDLE="term_b"), capture_output=True, text=True, timeout=60 * T)
            mail = [(c.get("refused"), c.get("sender")) for c in w.calls() if c.get("send") and str(c["send"]["to"]).startswith("dispatch:") or c.get("refused") == "consumer_fenced"]
            S.eq("%s: T2 was sent on by term_b" % label, mail, [(None, "term_b")])
            S.ok("%s: the second pause stops T2" % label, "paused by SIGINT, T2 stopped" in r.stdout, r.stdout[-300:] + r.stderr[-200:])
        r = w.run("--resume", run, root=root, ORCA_TERMINAL_HANDLE="term_c")
        m = twr.line_of(r)
        S.ok("%s: the last resume reaches done" % label, bool(m) and m.group(2) == "done", "exit %d, %r" % (r.returncode, (r.stdout + r.stderr)[-300:]))
        made = len([c for c in w.calls() if c.get("objective")])
        S.eq("%s: T2 was started %s" % (label, "again" if gone else "once"), (twr.units(w), made), (["T1", "T2", "T2"], 2) if gone else (["T1", "T2"], 1))
        if gone:
            S.ok("%s: the run says so" % label, "run_not_found" in r.stdout, r.stdout[-600:])


CTRL_C = r"""
import os, signal, subprocess, sys, threading, time
sys.path.insert(0, %r)
from apex import sysutil
from apex.execute import orca
if os.name == "nt":
    import ctypes
    ctypes.windll.kernel32.SetConsoleCtrlHandler(None, False)
    press = lambda: ctypes.windll.kernel32.GenerateConsoleCtrlEvent(0, 0)
else:
    press = lambda: os.killpg(0, signal.SIGINT)
seen = []
signal.signal(signal.SIGINT, lambda *a: seen.append(1))
sysutil.program = lambda name: sys.executable
threading.Timer(1.5, press).start()
r = orca.call("-c", "import time; time.sleep(4); print('started ctx_1')")
with open(sys.argv[1], "w") as f:
    f.write("%%d %%s %%s" %% (r.returncode, r.stdout.strip(), "seen" if seen else "not seen"))
"""


def case_ctrl_c_spares_orca(root, S):
    """A Ctrl-C in the run's terminal goes to every process of its group: the `orca` call it is waiting on lives through it, so a start already asked for still names its worker.
    Here a console (Windows) or a session (POSIX) of its own takes it. Seen red (Windows) while the call shared the run's group:
      FAIL: ctrl-c: the orca call ends well, the run got the signal: got '3221225786  seen', want '0 started ctx_1 seen'"""
    d = helpers.mkdtemp("apex-ctrl-c-")
    out = os.path.join(d, "out.txt")
    own = {"start_new_session": True}
    if os.name == "nt":
        own = {"creationflags": subprocess.CREATE_NEW_CONSOLE, "startupinfo": subprocess.STARTUPINFO(dwFlags=subprocess.STARTF_USESHOWWINDOW, wShowWindow=0)}
    try:
        r = subprocess.run([sys.executable, "-c", CTRL_C % os.path.join(root, "lib"), out], env=helpers.clean_env(), stdin=subprocess.DEVNULL, timeout=30 * T, **own)
        got = "exit %d, no result" % r.returncode
        if os.path.exists(out):
            with open(out, encoding="utf-8") as f:
                got = f.read()
        S.eq("ctrl-c: the orca call ends well, the run got the signal", got, "0 started ctx_1 seen")
    finally:
        helpers.remove(d)


def case_interrupt_in_call(root, S):
    """An interrupt while an `apex` child runs ends the child and stays an interrupt. Seen red on Windows, where SIGINT cannot be sent to a child:
      FAIL: interrupt in a call: the child is ended and the interrupt goes on: got ('ValueError', False), want ('KeyboardInterrupt', True)"""
    from apex.execute import run as run_mod
    top = helpers.mkdtemp("apex-call-")
    r = object.__new__(run_mod.Run)
    r.top, child, real, apex = top, [], subprocess.Popen.communicate, run_mod.APEX

    def cut(p, *a, **k):
        child.append(p)
        raise KeyboardInterrupt
    helpers.write(top, "sleeper.py", "import time\ntime.sleep(60)\n")
    subprocess.Popen.communicate, run_mod.APEX = cut, os.path.join(top, "sleeper.py")
    try:
        r.call(["wave"], None)
        got = None
    except BaseException as e:
        got = type(e).__name__
    finally:
        subprocess.Popen.communicate, run_mod.APEX = real, apex
    S.eq("interrupt in a call: the child is ended and the interrupt goes on", (got, child[0].poll() is not None), ("KeyboardInterrupt", True))
    _stop_child(child[0])
    helpers.remove(top)


def case_finish_signal_guard(root, S):
    """`drive()` ignores SIGTERM, SIGHUP, and SIGINT before `finish()`, or an interrupt's `pause()`, through `r.save()` on all exit
    paths (normal done, KeyboardInterrupt/second SIGINT, and fenced), then restores all previous handlers."""
    top = helpers.mkdtemp("apex-sig-guard-")
    probe = r"""
import json, os, signal, sys
sys.path.insert(0, %r)
from apex.execute import run as run_mod

top = %r
part = os.path.join(top, "part")
os.makedirs(part, exist_ok=True)
run_mod.runs_folder = lambda _t: os.path.join(top, "runs")
run_mod.config.main_checkout = lambda _t: top
run_mod.config.repo_checkout = lambda _t: top
run_mod.record_end = lambda r, st, why: None

sigs = [s for s in (signal.SIGTERM, getattr(signal, "SIGHUP", None), signal.SIGINT) if s is not None]
for s in sigs:
    signal.signal(s, signal.default_int_handler if s == signal.SIGINT else signal.SIG_DFL)
before = {s: signal.getsignal(s) for s in sigs}

results = {}
for mode in ("done", "interrupt", "fenced"):
    seen = {"called": False, "all_ign": False, "survived_signals": False}

    def fake_execute(self, _mode=mode):
        if _mode == "done":
            return "ok"
        if _mode == "interrupt":
            raise KeyboardInterrupt
        raise run_mod.Fenced("terminal closed")

    def fake_finish(r, st, folder, status, why, _seen=seen):
        _seen["called"] = True
        _seen["all_ign"] = all(signal.getsignal(s) == signal.SIG_IGN for s in sigs)
        for s in sigs:
            os.kill(os.getpid(), s)
        _seen["survived_signals"] = True
        return {"kept": [], "removed": [], "leftover": []}

    def fake_pause(self, _finish=fake_finish, **_kw):
        _finish(self, None, None, None, None)
        return [], []

    run_mod.Run.execute = fake_execute
    run_mod.Run.pause = fake_pause
    run_mod.finish = fake_finish
    args = {"run": "01-alpha-0000000-" + mode, "branch": "phase", "part_dir": part, "plane": "session",
            "cap": 1, "base": "0" * 40, "waves": []}
    status, line, kept = run_mod.drive(args, top, {})
    st_path = os.path.join(top, "runs", args["run"], "state.json")
    st = json.load(open(st_path, encoding="utf-8"))
    after = {s: signal.getsignal(s) for s in sigs}
    results[mode] = {
        "status": status, "state": st.get("state"),
        "finish_called": seen["called"], "all_ign": seen["all_ign"], "survived": seen["survived_signals"],
        "restored": after == before,
    }
print(json.dumps(results))
""" % (os.path.join(root, "lib"), top)
    try:
        res = subprocess.run([sys.executable, "-c", probe], env=helpers.clean_env(), capture_output=True, text=True, timeout=20 * T)
    finally:
        helpers.remove(top)
    S.ok("finish signal guard: probe exited 0", res.returncode == 0,
         "rc=%d stderr=%r" % (res.returncode, res.stderr[-400:]))
    if res.returncode != 0:
        return
    data = json.loads(res.stdout.strip().splitlines()[-1])
    for mode, want_status, want_state, want_finish in (
        ("done", "done", "done", True),
        ("interrupt", "needs-owner", "active", True),
        ("fenced", "needs-owner", "active", False),
    ):
        row = data[mode]
        S.eq("finish signal guard (%s): status and persisted state" % mode,
             (row["status"], row["state"], row["finish_called"]), (want_status, want_state, want_finish))
        if want_finish:
            S.ok("finish signal guard (%s): SIGTERM/SIGHUP/SIGINT ignored and survived in finish() or pause()" % mode,
                 row["all_ign"] and row["survived"], "row=%r" % row)
        S.ok("finish signal guard (%s): previous handlers restored after drive()" % mode, row["restored"], "row=%r" % row)


def case_all_signals(root, S):
    for sig in SIGNALS:
        case_signal(root, S, sig)
    case_finish_signal_guard(root, S)


if __name__ == "__main__":
    s = helpers.Suite()
    try:
        case_interrupt(ROOT, s)
        case_interrupt_start(ROOT, s)
        case_interrupt_terminal(ROOT, s)
        case_ctrl_c_spares_orca(ROOT, s)
        case_interrupt_in_call(ROOT, s)
    finally:
        for world in list(twr.WORLDS):
            twr._cleanup_world(world)
    if os.name == "nt":
        helpers.not_run_case("SIGTERM, SIGHUP and SIGINT sent to a running `apex wave run`", "Windows has no SIGHUP, and its SIGTERM and SIGINT to a child run no handler")
    else:
        case_all_signals(ROOT, s)
    s.done()
