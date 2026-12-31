#!/usr/bin/env python3
"""Branch-lock liveness for `apex wave run` and `apex wave remove`, and `apex wave list` on a broken `.claude/apex.json`.

A killed `apex wave run` leaves `state.json` with `"state": "active"` and its old PID; if the OS later reuses that PID for
an unrelated process, checking `/proc/<pid>` alone falsely blocks `--resume` and `wave remove`. The exclusive `flock` on
the branch lock (`run.lock_branch`) is held by the kernel only while a live driver process runs, so the lock decides
liveness. When `state.json` omits `branch`, `cleanup._refuse_live` fails closed to the PID check. `apex wave list` also
catches `config.ConfigError` and exits 2 in one line instead of printing a traceback on an unreadable `.claude/apex.json`.

Red before the fix (python3 plugins/fwx/tests/test_wave_liveness.py on 7b560c1, 13 of 23 checks failed):
  FAIL: stale active + live unrelated pid: wave remove exits 0: got 2, want 0
  FAIL: stale active + live unrelated pid: wave remove is not refused as still running: stderr='apex wave remove: run 01-alpha-be41d10-1 is still running (pid 1677): its worktrees and report folders are in use; remove them after it ends\n'
  FAIL: stale active + live unrelated pid: wave remove cleared scratch: /tmp/apex-wt-4lbcgk95/phase/.apex-agent/01-alpha-be41d10-1/r1
  FAIL: stale active + live unrelated pid: wave run --resume is not refused as already running: exit=2 stderr='apex wave run: run 01-alpha-be41d10-1 is already running on phase (pid 1677): wait for it, or start again with `apex wave run --resume 01-alpha-be41d10-1` once it ended\n' stdout=''
  FAIL: stale active + live unrelated pid: wave run --resume entered drive: exit=2 stderr='apex wave run: run 01-alpha-be41d10-1 is already running on phase (pid 1677): wait for it, or start again with `apex wave run --resume 01-alpha-be41d10-1` once it ended\n' stdout=''
  FAIL: broken apex.json (plain): exit 2: got 1, want 2
  FAIL: broken apex.json (plain): exactly one stderr line: got 46, want 1
  FAIL: broken apex.json (plain): stderr starts with apex wave list:: stderr='Traceback (most recent call last):\n  File ".../plugins/fwx/lib/fwx/config.py", line 125, in _read\n    data = json.loads(text)...'
  FAIL: broken apex.json (plain): no Python traceback: stderr='Traceback (most recent call last):...'
  FAIL: broken apex.json (--json): exit 2: got 1, want 2
  FAIL: broken apex.json (--json): exactly one stderr line: got 46, want 1
  FAIL: broken apex.json (--json): stderr starts with apex wave list:: stderr='Traceback (most recent call last):...'
  FAIL: broken apex.json (--json): no Python traceback: stderr='Traceback (most recent call last):...'

`apex wave list` (plain and `--json`) and `run.holder` decide liveness by the same branch lock (`run.running`). Red before (on 444f9ee,
they asked the pid alone; the live-lock-holder control passed):
  FAIL: stale active + live unrelated pid: wave list --json alive: got [True], want [False]
  FAIL: stale active + live unrelated pid: wave list says dead: stdout='01-alpha-ebe6de1-1 part=01-alpha branch=phase active pid=10830 alive workers=0/0 step=wave 1'
  FAIL: stale active + live unrelated pid: run.holder: got '01-alpha-ebe6de1-1', want 'None'
An ended run is not running and its branch lock is never probed for it (`wave list` is polled; the probe holds the lock for an instant).
Red before (on 0064d1e, `running` probed every row whose pid answered):
  FAIL: ended run, live pid, lock held: wave list --json alive: got [True], want [False]
  FAIL: ended run, live pid, lock held: wave list says neither alive nor dead: stdout='01-alpha-da914fd-1 part=01-alpha branch=phase done pid=1388193 dead workers=0/0 step=wave 1'
  FAIL: ended run, live pid: wave list and holder never probe the branch lock: got '2', want '0'
"""
import errno
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import helpers  # noqa: E402

ROOT = helpers.ROOT
sys.path.insert(0, os.path.join(ROOT, "lib"))
PY = sys.executable

s = helpers.Suite()  # no /proc gate: cleanup reads a pid's liveness through apex.sysutil without it (10.6 T3)


def make_stub_orca():
    """A PATH directory with a stub `orca` that exits 1 immediately so `wave run --resume` passes `need_orca` and fails fast in `drive`."""
    bin_dir = helpers.mkdtemp("apex-stub-orca-")
    helpers.stub(bin_dir, "orca", "import sys\nsys.stderr.write('stub orca: not running\\n')\nsys.exit(1)\n")
    return bin_dir


def make_scene(branch="phase"):
    repo = helpers.toy_repo({"README": "toy\n", ".gitignore": ".apex/\n.claude/\n"})
    helpers.write(repo, ".claude/apex.json", json.dumps({"schema": 1, "project": {"checks": ["true"]}}))
    wt = helpers.add_worktree(repo, branch)
    head = helpers.git(wt, "rev-parse", "HEAD").strip()
    part = os.path.join(wt, ".apex", "milestones", "v1", "phases", "01-alpha")
    os.makedirs(part, exist_ok=True)
    run_id = "01-alpha-%s-1" % head[:7]
    runs_dir = os.path.join(repo, ".git", "apex", "runs")
    run_dir = os.path.join(runs_dir, run_id)
    os.makedirs(run_dir, exist_ok=True)
    return repo, wt, head, part, run_id, run_dir


def write_active_state(run_dir, run_id, branch, part, wt, head, pid, include_branch=True):
    st = {
        "run": run_id,
        "part_dir": part,
        "plane": "session",
        "pid": pid,
        "state": "active",
        "step": "wave 1",
        "orca_run": None,
        "workers": {},
        "worktrees": [],
        "steps": [],
        "args": {
            "run": run_id,
            "part_dir": part,
            "plane": "session",
            "branch": branch,
            "checkout": wt,
            "base": head,
            "cap": 1,
            "waves": [{"n": 1, "tasks": [], "serial": False}],
            "done": [],
            "fix": None,
            "from": None,
            "unattended": False,
            "security": {"needed": False},
            "models": {},
        },
        "flags": {"orchestrator": None},
        "forwarded": {},
        "announced": [],
        "result": None,
        "started": 1000.0,
    }
    if include_branch:
        st["branch"] = branch
    helpers.write(run_dir, "state.json", json.dumps(st))


def stop_proc(proc):
    if proc is None:
        return
    try:
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                helpers.deliberate_kill("test_wave_liveness: stop_proc SIGKILL fallback")
                proc.kill()
                proc.wait(timeout=5)
    except OSError:
        pass


def check_list(wt, run_id, pid, want, label):
    """`wave list --json`, `wave list` and `run.holder` agree with the branch lock on whether the run lives."""
    got = helpers.apex(wt, "wave", "list", "--json")
    rows = [x for x in json.loads(got.stdout)["runs"] if x.get("run") == run_id] if got.returncode == 0 else []
    s.eq("%s: wave list --json alive" % label, [x.get("alive") for x in rows], [want])
    plain = helpers.apex(wt, "wave", "list")
    s.ok("%s: wave list says %s" % (label, "alive" if want else "dead"),
         ("pid=%d %s " % (pid, "alive" if want else "dead")) in plain.stdout, "stdout=%r" % plain.stdout[:300])
    probe = ("import sys\nsys.path.insert(0, %r)\nfrom apex.execute import run\nst = run.holder(%r, 'phase')\nprint(st and st['run'])\n"
             % (os.path.join(ROOT, "lib"), wt))
    res = subprocess.run([PY, "-c", probe], cwd=wt, env=helpers.clean_env(), capture_output=True, text=True)
    s.eq("%s: run.holder" % label, res.stdout.strip(), run_id if want else "None")


def check_ended(wt, run_dir, run_id, pid):
    """An ended run is not running whatever its pid and its branch's lock say, and `wave list` (the Orca panel polls it) never probes the lock
    for it: the probe holds LOCK_EX for an instant, and a `wave run` starting on that branch then would fail `lock_branch`."""
    path = os.path.join(run_dir, "state.json")
    with open(path, encoding="utf-8") as f:
        st = json.load(f)
    st["state"] = "done"
    helpers.write(run_dir, "state.json", json.dumps(st))
    got = helpers.apex(wt, "wave", "list", "--json")
    rows = [x for x in json.loads(got.stdout)["runs"] if x.get("run") == run_id] if got.returncode == 0 else []
    s.eq("ended run, live pid, lock held: wave list --json alive", [x.get("alive") for x in rows], [False])
    plain = helpers.apex(wt, "wave", "list")
    s.ok("ended run, live pid, lock held: wave list says neither alive nor dead", ("done pid=%d workers=" % pid) in plain.stdout, "stdout=%r" % plain.stdout[:300])
    probe = ("import sys\nsys.path.insert(0, %r)\nfrom apex.execute import run, cleanup\ncalls = []\n"
             "cleanup.branch_locked = lambda top, branch: calls.append(branch) or True\n"
             "run.listing(%r); run.listing_json(%r); run.holder(%r, 'phase')\nprint(len(calls))\n" % (os.path.join(ROOT, "lib"), wt, wt, wt))
    res = subprocess.run([PY, "-c", probe], cwd=wt, env=helpers.clean_env(), capture_output=True, text=True)
    s.eq("ended run, live pid: wave list and holder never probe the branch lock", res.stdout.strip(), "0")


def case_stale_active_reused_pid():
    """Case 1: stale active state.json naming a live unrelated PID (no branch lock held) blocks neither `wave remove` nor `wave run --resume`."""
    _, wt, head, part, run_id, run_dir = make_scene()
    stub_bin = make_stub_orca()
    env = {"PATH": stub_bin + os.pathsep + os.environ.get("PATH", "")}
    proc = subprocess.Popen([PY, "-c", "import time; time.sleep(60)"])
    try:
        write_active_state(run_dir, run_id, "phase", part, wt, head, proc.pid)
        scratch = os.path.join(wt, ".apex-agent", run_id, "r1")
        helpers.write(scratch, "report.json", "{}\n")

        rem = helpers.apex(wt, "wave", "remove", "--run", run_id, env=env)
        s.eq("stale active + live unrelated pid: wave remove exits 0", rem.returncode, 0)
        s.ok("stale active + live unrelated pid: wave remove is not refused as still running",
             "is still running" not in rem.stderr, "stderr=%r" % rem.stderr[:240])
        s.ok("stale active + live unrelated pid: wave remove cleared scratch", not os.path.exists(scratch), scratch)

        write_active_state(run_dir, run_id, "phase", part, wt, head, proc.pid)
        check_list(wt, run_id, proc.pid, False, "stale active + live unrelated pid")

        # Restore active state for --resume check
        write_active_state(run_dir, run_id, "phase", part, wt, head, proc.pid)
        res = helpers.apex(wt, "wave", "run", "--resume", run_id, env=env)
        s.ok("stale active + live unrelated pid: wave run --resume is not refused as already running",
             "is already running on" not in res.stderr,
             "exit=%d stderr=%r stdout=%r" % (res.returncode, res.stderr[:240], res.stdout[:240]))
        s.ok("stale active + live unrelated pid: wave run --resume entered drive",
             ("run %s resumed:" % run_id) in res.stdout,
             "exit=%d stderr=%r stdout=%r" % (res.returncode, res.stderr[:240], res.stdout[:240]))
    finally:
        stop_proc(proc)


def case_live_lock_holder():
    """Case 2 (negative control): a real live lock holder still causes BOTH `wave run --resume` and `wave remove` to refuse with exact messages."""
    _, wt, head, part, run_id, run_dir = make_scene()
    stub_bin = make_stub_orca()
    env = {"PATH": stub_bin + os.pathsep + os.environ.get("PATH", "")}
    holder_code = (
        "import sys\n"
        "sys.path.insert(0, %r)\n"
        "from apex.execute import run\n"
        "lock = run.lock_branch(%r, %r)\n"
        "print('LOCKED', flush=True)\n"
        "sys.stdin.read()\n"  # held until stop_proc, however slow the machine is
        % (os.path.join(ROOT, "lib"), wt, "phase")
    )
    holder = subprocess.Popen(
        [PY, "-c", holder_code],
        cwd=wt,
        env=helpers.clean_env(),
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        ready = holder.stdout.readline().strip()
        if not s.eq("live lock holder: child acquired branch lock", ready, "LOCKED"):
            return
        write_active_state(run_dir, run_id, "phase", part, wt, head, holder.pid)
        scratch = os.path.join(wt, ".apex-agent", run_id, "r1")
        helpers.write(scratch, "report.json", "{}\n")

        want_run = (
            "run %s is already running on %s (pid %s): wait for it, or start again with `apex wave run --resume %s` once it ended"
            % (run_id, "phase", holder.pid, run_id)
        )
        res = helpers.apex(wt, "wave", "run", "--resume", run_id, env=env)
        s.eq("live lock holder: wave run --resume exits 2", res.returncode, 2)
        s.ok("live lock holder: wave run --resume prints exact refusal", want_run in res.stderr,
             "got %r, want substring %r" % (res.stderr[:300], want_run))

        want_rem = (
            "run %s is still running (pid %d): its worktrees and report folders are in use; remove them after it ends"
            % (run_id, holder.pid)
        )
        rem = helpers.apex(wt, "wave", "remove", "--run", run_id, env=env)
        s.eq("live lock holder: wave remove exits 2", rem.returncode, 2)
        s.ok("live lock holder: wave remove prints exact refusal", want_rem in rem.stderr,
             "got %r, want substring %r" % (rem.stderr[:300], want_rem))
        s.ok("live lock holder: scratch left untouched", os.path.exists(scratch), scratch)
        with open(os.path.join(run_dir, "state.json"), encoding="utf-8") as f:
            s.eq("live lock holder: state untouched", json.load(f).get("state"), "active")
        check_list(wt, run_id, holder.pid, True, "live lock holder")
        check_ended(wt, run_dir, run_id, holder.pid)
    finally:
        stop_proc(holder)


def case_missing_branch_fails_closed():
    """Fail-closed guard: active state.json without `branch` and with a live PID still refuses `wave remove`."""
    _, wt, head, part, run_id, run_dir = make_scene()
    proc = subprocess.Popen([PY, "-c", "import time; time.sleep(60)"])
    try:
        write_active_state(run_dir, run_id, "phase", part, wt, head, proc.pid, include_branch=False)
        rem = helpers.apex(wt, "wave", "remove", "--run", run_id)
        s.eq("missing branch in state.json: wave remove exits 2", rem.returncode, 2)
        s.ok("missing branch in state.json: wave remove fails closed",
             "is still running (pid %d)" % proc.pid in rem.stderr,
             "stderr=%r" % rem.stderr[:240])
    finally:
        stop_proc(proc)


def case_broken_apex_json_wave_list():
    """Case 3: broken `.claude/apex.json` makes `apex wave list` (and `--json`) exit 2 with one `apex wave list:` line and no traceback."""
    ws = helpers.mkdtemp("apex-broken-cfg-")
    helpers.write(ws, ".claude/apex.json", "{\n")
    sub = os.path.join(ws, "sub")
    os.makedirs(sub)
    helpers.git(sub, "init", "-q", "-b", "master")
    helpers.write(sub, "README", "nested\n")
    helpers.git(sub, "add", "-A")
    helpers.git(sub, "commit", "-q", "-m", "init")

    for label, extra in (("plain", ()), ("--json", ("--json",))):
        r = helpers.apex(sub, "wave", "list", *extra)
        lines = [line for line in r.stderr.splitlines() if line.strip()]
        s.eq("broken apex.json (%s): exit 2" % label, r.returncode, 2)
        s.eq("broken apex.json (%s): stdout empty" % label, r.stdout, "")
        s.eq("broken apex.json (%s): exactly one stderr line" % label, len(lines), 1)
        s.ok("broken apex.json (%s): stderr starts with apex wave list:" % label,
             bool(lines) and lines[0].startswith("apex wave list:"),
             "stderr=%r" % r.stderr[:300])
        s.ok("broken apex.json (%s): no Python traceback" % label,
             "Traceback" not in r.stderr,
             "stderr=%r" % r.stderr[:300])


def case_dead_run_retired():
    """DTC-303: an `active` run whose pid is gone and whose branch lock is free is retired by `wave remove`: state `failed` with the why,
    its unreleased worker stopped and released through Orca (a refusal is named in the JSON, exit stays 0), and `wave list` shows it `failed`.
    Red before the fix: `FAIL: a dead run is retired by wave remove: state got 'active', want 'failed'`."""
    _, wt, head, part, run_id, run_dir = make_scene()
    calls = os.path.join(helpers.mkdtemp("apex-orca-calls-"), "calls.txt")
    stub_bin = helpers.mkdtemp("apex-stub-orca-log-")
    helpers.stub(stub_bin, "orca", "import sys\nwith open(%r, 'a') as f:\n    f.write(' '.join(sys.argv[1:]) + '\\n')\n"
                 "if 'worker-stop' in sys.argv and 'dsp_bad' in sys.argv:\n    print('{\"ok\": false, \"error\": {\"code\": \"internal\", \"message\": \"refused\"}}')\n    sys.exit(1)\n"
                 "print('{\"ok\": true, \"result\": {}}')\n" % calls)
    env = {"PATH": stub_bin + os.pathsep + os.environ.get("PATH", "")}
    gone = subprocess.Popen([PY, "-c", "pass"])
    gone.wait()
    write_active_state(run_dir, run_id, "phase", part, wt, head, gone.pid)
    path = os.path.join(run_dir, "state.json")
    with open(path, encoding="utf-8") as f:
        st = json.load(f)
    st["workers"] = {"T1/1": {"unit": "T1", "role": "executor", "worktree": os.path.join(wt, "w1"), "dispatch": "dsp_ok", "state": "running", "released": False},
                     "T2/1": {"unit": "T2", "role": "executor", "worktree": os.path.join(wt, "w2"), "dispatch": "dsp_bad", "state": "running", "released": False},
                     "T3/1": {"unit": "T3", "role": "executor", "worktree": os.path.join(wt, "w3"), "dispatch": "dsp_done", "state": "done", "released": True}}
    helpers.write(run_dir, "state.json", json.dumps(st))
    rem = helpers.apex(wt, "wave", "remove", "--run", run_id, env=env)
    s.eq("a dead run is retired by wave remove: exit", rem.returncode, 0)
    with open(path, encoding="utf-8") as f:
        after = json.load(f)
    s.eq("a dead run is retired by wave remove: state", after.get("state"), "failed")
    s.eq("a dead run is retired by wave remove: why", (after.get("result") or {}).get("why"), "retired by wave remove: process %d dead" % gone.pid)
    log = open(calls, encoding="utf-8").read() if os.path.exists(calls) else ""
    s.ok("the unreleased worker got stop and release", "worker-stop --dispatch dsp_ok" in log and "worker-release --dispatch dsp_ok" in log, log)
    s.ok("a released worker is left alone", "dsp_done" not in log, log)
    s.ok("a refused stop is named in the JSON", "dsp_bad" in rem.stdout and "refused" in rem.stdout, rem.stdout[:400])
    s.ok("the worker whose release was refused is not marked released", after["workers"]["T2/1"].get("released") is False)
    s.ok("the released worker is marked released", after["workers"]["T1/1"].get("released") is True)
    got = helpers.apex(wt, "wave", "list", "--json")
    rows = [x for x in json.loads(got.stdout)["runs"] if x.get("run") == run_id] if got.returncode == 0 else []
    s.eq("wave list shows the run failed", [x.get("state") for x in rows], ["failed"])


def case_retire_asks_once():
    """With Orca down, `wave remove` of a cut run asks once per open worker, not again for minutes, and names each one it could not release. The fault passes, so the run stays
    `active` and the same command asks again. Until then the removal does nothing more: the run's scratch folder and its worktrees stay, for the resume.
    Seen red: FAIL: orca down: the scratch folder and the worktree stay: got (False, False), want (True, True)
      FAIL: orca down: stderr says that nothing was removed -> '... so run <id> stays active: run `apex wave remove --run <id>` again to ask again'
    Seen red: FAIL: orca down: the run stays active: got 'failed', want 'active'
    Seen red: FAIL: orca down: each worker is asked once: got ['dsp_T1', 'dsp_T1', ..., 'dsp_T2'], want ['dsp_T1', 'dsp_T2']"""
    _, wt, head, part, run_id, run_dir = make_scene()
    calls = os.path.join(helpers.mkdtemp("apex-orca-calls-"), "calls.txt")
    stub_bin = helpers.mkdtemp("apex-stub-orca-log-")
    helpers.stub(stub_bin, "orca", "import json, sys\nopen(%r, 'a').write(' '.join(sys.argv[1:]) + '\\n')\n"
                 "print(json.dumps({'ok': False, 'error': {'code': 'runtime_unavailable', 'message': 'restarting'}}))\nsys.exit(1)\n" % calls)
    gone = subprocess.Popen([PY, "-c", "pass"])
    gone.wait()
    write_active_state(run_dir, run_id, "phase", part, wt, head, gone.pid)
    with open(os.path.join(run_dir, "state.json"), encoding="utf-8") as f:
        st = json.load(f)
    st["workers"] = {u: {"unit": u, "worktree": os.path.join(wt, u), "dispatch": "dsp_" + u, "released": False} for u in ("T1", "T2")}
    seat = os.path.join(helpers.mkdtemp("apex-seat-"), "R1")  # the clean detached worktree of a reviewer that had ended
    helpers.git(wt, "worktree", "add", "-q", "--detach", seat, head)
    st["worktrees"] = [{"path": os.path.realpath(seat), "branch": None, "id": None, "unit": "R1"}]
    helpers.write(run_dir, "state.json", json.dumps(st))
    scratch = os.path.join(wt, ".apex-agent", run_id)
    helpers.write(scratch, "R1/report.json", "{}")
    env = {"PATH": stub_bin + os.pathsep + os.environ.get("PATH", ""), "APEX_ORCA_RETRY_S": "2", "APEX_ORCA_RETRY_POLL_S": "0.1"}

    def remove():
        r = helpers.apex(wt, "wave", "remove", "--run", run_id, env=env)
        with open(calls, encoding="utf-8") as f:
            return r, [x.split()[x.split().index("--dispatch") + 1] for x in f.read().splitlines() if "worker-stop" in x]
    rem, asked = remove()
    s.eq("orca down: each worker is asked once", asked, ["dsp_T1", "dsp_T2"])
    s.ok("orca down: each one is named", rem.returncode == 0 and "dsp_T1" in rem.stdout and "dsp_T2" in rem.stdout, "got %r" % ((rem.returncode, rem.stdout[-400:], rem.stderr[-200:]),))
    with open(os.path.join(run_dir, "state.json"), encoding="utf-8") as f:
        s.eq("orca down: the run stays active", json.load(f).get("state"), "active")
    s.eq("orca down: the scratch folder and the worktree stay", (os.path.isdir(scratch), os.path.isdir(seat)), (True, True))
    s.ok("orca down: stderr says that nothing was removed -> %r" % rem.stderr[-200:], "nothing was removed" in rem.stderr)
    s.ok("orca down: stderr says the same command asks again -> %r" % rem.stderr[-200:], "apex wave remove --run %s` again" % run_id in rem.stderr)
    s.eq("orca down: the second call asks again", remove()[1], ["dsp_T1", "dsp_T2"] * 2)


def case_retire_unanswered():
    """An Orca that dies with no answer leaves the cut run active; a machine with no `orca` program at all can never answer, so there the removal ends the run."""
    from apex import sysutil
    from apex.execute import cleanup, orca
    for label, program, want in (("no answer", "orca", "active"), ("no orca program", None, "failed")):
        _, wt, head, part, run_id, run_dir = make_scene()
        gone = subprocess.Popen([PY, "-c", "pass"])
        gone.wait()
        write_active_state(run_dir, run_id, "phase", part, wt, head, gone.pid)
        with open(os.path.join(run_dir, "state.json"), encoding="utf-8") as f:
            st = json.load(f)
        st["workers"] = {"T1": {"unit": "T1", "worktree": os.path.join(wt, "T1"), "dispatch": "dsp_T1", "released": False}}
        helpers.write(run_dir, "state.json", json.dumps(st))

        def dies(*a, **k):
            raise orca.OrcaError("orca orchestration worker-stop failed (exit 1): ")
        real = orca.call, sysutil.find_program
        orca.call, sysutil.find_program = dies, lambda name, real=real[1], program=program: program if name == "orca" else real(name)
        try:
            cleanup.retire(wt, run_id)
        finally:
            orca.call, sysutil.find_program = real
        with open(os.path.join(run_dir, "state.json"), encoding="utf-8") as f:
            s.eq("retire, %s: the run's state" % label, json.load(f).get("state"), want)


def case_lock_probes():
    """A reader that only asks holds a lock for an instant: neither another reader nor a starting run takes that for a live run. And the probe opens the file for
    writing, which an exclusive lock needs on a network folder. `held_for_an_instant` stands for the other reader: it lets go at the first pause."""
    from apex import sysutil
    from apex.execute import run
    repo = helpers.toy_repo()
    path = os.path.join(helpers.mkdtemp("apex-lock-"), "l")
    open(path, "wb").close()

    def held_for_an_instant(take, give, ask):
        take()
        holding, real = [True], sysutil.time.sleep

        def let_go(seconds):
            if holding:
                holding.pop()
                give()
            real(seconds)
        sysutil.time.sleep = let_go
        try:
            return ask()
        except Exception as e:
            return type(e).__name__
        finally:
            sysutil.time.sleep = real
            if holding:
                give()

    with open(path, "a+b") as other:
        s.eq("probe: another reader's instant is not held", held_for_an_instant(lambda: sysutil.try_lock(other), lambda: sysutil.unlock(other), lambda: sysutil.held(path)), False)
    branch_lock = run.lock_path(repo, "phase")
    os.makedirs(os.path.dirname(branch_lock), exist_ok=True)
    reader = []
    got = held_for_an_instant(lambda: reader.append(sysutil.hold(branch_lock, 0)), lambda: reader[0].close(), lambda: run.lock_branch(repo, "phase"))
    s.ok("probe: a reader's instant does not refuse a starting run -> %r" % got, hasattr(got, "close"))
    if hasattr(got, "close"):
        s.eq("probe: a holder that stays is held (control)", sysutil.is_held(branch_lock), True)
        got.close()

    real_take = sysutil._take

    def as_on_a_network_folder(f):
        if not f.writable():
            raise OSError(errno.EBADF, "Bad file descriptor")
        real_take(f)
    sysutil._take = as_on_a_network_folder
    try:
        s.eq("probe: a free lock on a network folder is free", sysutil.held(path), False)
    finally:
        sysutil._take = real_take
    s.eq("probe: a file that is not there is no lock", sysutil.held(path + ".none"), None)


def case_run_is_alive_by_process_and_lock():
    """A run is alive only with a live process and a held branch lock. A run that was killed left its lock file behind, and its pid may now be another
    process's (this one stands for it); a lock that cannot be read (a folder in the file's place) says nothing, so that run counts as alive.
    Seen red: with every lock file counted as held: FAIL: a run whose process is dead = alive, want dead
      with an unreadable lock counted as free: FAIL: a run whose lock cannot be read = dead, want alive"""
    from apex.execute import cleanup, run
    repo = helpers.toy_repo()
    st = {"state": "active", "branch": "phase", "pid": os.getpid()}

    def seen():
        return "alive" if cleanup.running(repo, st) else "dead"

    code = "import sys\nsys.path.insert(0, %r)\nfrom apex.execute import run\nlock = run.lock_branch(%r, 'phase')\nprint('LOCKED', flush=True)\nsys.stdin.read()\n"
    holder = subprocess.Popen([PY, "-c", code % (os.path.join(ROOT, "lib"), repo)], cwd=repo, env=helpers.clean_env(), stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    try:
        s.eq("the run holds its lock", holder.stdout.readline().strip(), "LOCKED")
        got = seen()
        s.ok("a run whose process lives and holds its lock = %s, want alive" % got, got == "alive")
    finally:
        holder.kill()
        holder.wait(timeout=30)
    path = run.lock_path(repo, "phase")
    s.ok("the killed run left its lock file", os.path.isfile(path))
    got = seen()
    s.ok("a run whose process is dead = %s, want dead" % got, got == "dead")
    os.remove(path)
    os.mkdir(path)
    got = seen()
    s.ok("a run whose lock cannot be read = %s, want alive" % got, got == "alive")


def case_record_with_no_path():
    """A worktree record with no path (a start cut inside `worktree create`) is one `kept` line naming its branch, from `wave remove` and from a run's end that could not clean up.
    Seen red: FAIL: no path: wave remove keeps one line naming the branch -> []
      FAIL: no path: a run's end that could not clean up says the same -> [{'worktree': None, ..., 'why': 'cleanup could not run: disk'}]"""
    from apex.execute import cleanup, run as run_mod
    _, wt, head, part, run_id, run_dir = make_scene()
    write_active_state(run_dir, run_id, "phase", part, wt, head, 0)
    with open(os.path.join(run_dir, "state.json"), encoding="utf-8") as f:
        st = json.load(f)
    st.update(state="failed", worktrees=[{"path": None, "branch": "apex-wt/r-T1", "id": None, "unit": "T1"}])
    helpers.write(run_dir, "state.json", json.dumps(st))
    rem = helpers.apex(wt, "wave", "remove", "--run", run_id)
    kept = json.loads(rem.stdout)["kept"] if rem.returncode == 0 else []
    s.ok("no path: wave remove keeps one line naming the branch -> %r" % kept, len(kept) == 1 and "apex-wt/r-T1" in kept[0]["why"] and kept[0]["worktree"], rem.stderr[-200:])

    r = run_mod.Run.__new__(run_mod.Run)
    r.orchestrator, r.top = None, wt
    real = cleanup.recorded_of

    def cannot(*a):
        raise OSError("disk")
    cleanup.recorded_of = cannot
    try:
        kept = run_mod.finish(r, {"run": run_id, "workers": {}, "worktrees": st["worktrees"]}, "failed", "")["kept"]
    finally:
        cleanup.recorded_of = real
    s.ok("no path: a run's end that could not clean up says the same -> %r" % kept, len(kept) == 1 and "apex-wt/r-T1" in kept[0]["why"] and kept[0]["worktree"])


def case_listed_command_lines():
    """A process left in a worktree is listed by its pid and its program's name, without its arguments. `/proc` is a folder of the test's here."""
    from apex.execute import cleanup
    proc, work = helpers.mkdtemp("apex-proc-"), helpers.mkdtemp("apex-left-")
    helpers.write(os.path.join(proc, "7"), "comm", "tool\n")
    helpers.write(os.path.join(proc, "7"), "cmdline", "tool\0--word\0value")
    real = cleanup.PROC, os.readlink
    cleanup.PROC, os.readlink = proc, lambda p: work
    try:
        got = [(x["pid"], x["cmd"]) for x in cleanup.leftover([work])]
    finally:
        cleanup.PROC, os.readlink = real
    s.eq("listed process: its pid and program, no arguments", got, [(7, "tool")])


def case_unreadable_state():
    """A state file that is there and holds no readable object may be a live run's: `wave remove` refuses it, naming the file and what to do, asks Orca nothing and leaves the scratch folder.
    Seen red: FAIL: a state file that holds {: wave remove exits 2 naming it: got (0, '{"removed": [], ...')
      FAIL: a state file that holds []: wave remove exits 2 naming it: got (1, '', "... AttributeError: 'list' object has no attribute 'get'")
      FAIL: a state file that holds {: the refusal says what to do"""
    for text in ("{", "[]"):
        _, wt, _, _, run_id, run_dir = make_scene()
        path = helpers.write(run_dir, "state.json", text)
        scratch = helpers.write(os.path.join(wt, ".apex-agent", run_id, "r1"), "report.json", "{}\n")
        calls = os.path.join(helpers.mkdtemp("apex-orca-calls-"), "calls.txt")
        stub_bin = helpers.mkdtemp("apex-stub-orca-log-")
        helpers.stub(stub_bin, "orca", "open(%r, 'a').write('called\\n')\n" % calls)
        rem = helpers.apex(wt, "wave", "remove", "--run", run_id, env={"PATH": stub_bin + os.pathsep + os.environ.get("PATH", "")})
        s.ok("a state file that holds %s: wave remove exits 2 naming it" % text, rem.returncode == 2 and os.path.basename(path) in rem.stderr and run_id in rem.stderr,
             "got %r" % ((rem.returncode, rem.stdout[-200:], rem.stderr[-300:]),))
        s.ok("a state file that holds %s: the refusal says what to do" % text, "delete it once no process of that run is left" in rem.stderr, rem.stderr[-300:])
        s.ok("a state file that holds %s: nothing is touched" % text, os.path.exists(scratch) and not os.path.exists(calls))


def opened(cwd, **env):
    """`wave list --open` run in `cwd`: (exit code, its lines)."""
    r = helpers.apex(cwd, "wave", "list", "--open", env=env)
    return r.returncode, r.stdout.splitlines()


def write_state(checkout, name, **st):
    helpers.write(os.path.join(checkout, ".git", "apex", "runs", name), "state.json", json.dumps(dict({"run": name, "part_dir": name[:8], "branch": name}, **st)))


def case_open_runs():
    """`wave list --open`: one line per run that runs or that `--resume` would carry on. A real pause is in test_wave_run_signals.py.
    Red before the four `--open` cases had their code (`wave list` refused the option with its usage):
      FAIL: --open: a living run: got (2, []), want (0, ['01-alpha-8c53cbf-1 part=01-alpha is running (pid 47880): wait for it to end'])
      FAIL: --open: a run that ended done: got (2, []), want (0, [])
      FAIL: --open: a state file that holds { is named: got (2, [])
      FAIL: --open: outside a git repository: got (2, []), want (0, [])
      FAIL: --open: no git is no answer: got (2, '', 'usage: apex wave list [--json]\\n')
      FAIL: --open: a nested repository: got [], want ['01-alpha-aaaaaaa-1']
    Red while every cut run was offered `--resume`:
      FAIL: --open: a cut run whose checkout is gone: got (0, ['01-alpha-b2eafb7-1 part=01-alpha was cut: `apex wave run --resume 01-alpha-b2eafb7-1` carries it on, ...'])"""
    repo, wt, head, part, run_id, run_dir = make_scene()
    s.eq("--open: a run folder with no state is no run", opened(wt), (0, []))
    code = "import sys\nsys.path.insert(0, %r)\nfrom apex.execute import run\nlock = run.lock_branch(%r, 'phase')\nprint('LOCKED', flush=True)\nsys.stdin.read()\n"
    holder = subprocess.Popen([PY, "-c", code % (os.path.join(ROOT, "lib"), wt)], cwd=wt, env=helpers.clean_env(), stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    try:
        s.eq("--open: the living run holds its lock", holder.stdout.readline().strip(), "LOCKED")
        write_active_state(run_dir, run_id, "phase", part, wt, head, holder.pid)
        s.eq("--open: a living run", opened(wt), (0, ["%s part=01-alpha is running (pid %d): wait for it to end" % (run_id, holder.pid)]))
    finally:
        stop_proc(holder)
    cut = (0, ["%s part=01-alpha was cut: `apex wave run --resume %s` carries it on, `apex wave remove --run %s` drops it" % (run_id, run_id, run_id)])
    s.eq("--open: a cut run", opened(wt), cut)
    helpers.write(repo, ".claude/apex.json", "{\n")
    s.eq("--open: a broken apex.json hides no run", opened(wt), cut)
    os.remove(os.path.join(repo, ".claude", "apex.json"))
    s.eq("--open: a missing apex.json hides no run", opened(wt), cut)
    write_active_state(run_dir, run_id, "phase", part, os.path.join(wt, "gone"), head, holder.pid)
    s.eq("--open: a cut run whose checkout is gone", opened(wt), (0, ["%s part=01-alpha was cut and its checkout is gone: `apex wave remove --run %s` drops it" % (run_id, run_id)]))
    for state in ("done", "failed", "needs-owner"):
        write_state(repo, run_id, state=state, pid=os.getpid())
        s.eq("--open: a run that ended %s" % state, opened(wt), (0, []))
    # Seen red: FAIL: --open: a `started` that is no number sorts as 0: got (1, []), want (0, [])
    write_state(repo, "01-alpha-ccccccc-1", state="done", started=1)
    write_state(repo, run_id, state="done", started="soon")
    s.eq("--open: a `started` that is no number sorts as 0", opened(wt), (0, []))
    for text in ("{", "[]", "{}"):
        path = helpers.write(run_dir, "state.json", text)
        code, rows = opened(wt)
        s.ok("--open: a state file that holds %s is named" % text, code == 0 and len(rows) == 1 and rows[0].endswith("delete %s once no process of that run is left" % path), "got %r" % ((code, rows),))


def case_open_runs_nowhere():
    """`wave list --open` where there can be no run prints nothing and exits 0; with no git to ask it exits 2, since that is no answer."""
    empty = helpers.toy_repo()
    s.eq("--open: no runs folder and no apex.json", opened(empty), (0, []))
    helpers.write(empty, ".claude/apex.json", "{\n")
    s.eq("--open: no runs folder and a broken apex.json", opened(empty), (0, []))
    s.eq("--open: outside a git repository", opened(helpers.mkdtemp_nogit()), (0, []))
    r = helpers.apex(empty, "wave", "list", "--open", env={"PATH": helpers.mkdtemp("apex-no-git-")})
    s.ok("--open: no git is no answer", r.returncode == 2 and not r.stdout and "cannot run git" in r.stderr, "got %r" % ((r.returncode, r.stdout, r.stderr[-200:]),))


def case_open_runs_nested():
    """A repository nested in a workspace keeps its runs in the workspace's folder; with the workspace's file broken nobody can tell where they are, so
    that is no answer: exit 2, naming the file. Seen red while both folders were read:
      FAIL: --open: a nested repository, the workspace's apex.json broken: got (0, '01-alpha-aaaaaaa-1 part=01-alpha was cut: ...', '')"""
    ws = helpers.toy_repo()
    helpers.write(ws, ".claude/apex.json", json.dumps({"schema": 1, "project": {"repos": {"code": {"path": "code"}}}}))
    nested = os.path.join(ws, "code")
    os.makedirs(nested)
    helpers.git(nested, "init", "-q")
    write_state(ws, "01-alpha-aaaaaaa-1", state="active", pid=0)
    s.eq("--open: a nested repository", [x.split()[0] for x in opened(nested)[1]], ["01-alpha-aaaaaaa-1"])
    helpers.write(ws, ".claude/apex.json", "{\n")
    r = helpers.apex(nested, "wave", "list", "--open")
    s.ok("--open: a nested repository, the workspace's apex.json broken", r.returncode == 2 and not r.stdout and os.path.join(ws, ".claude", "apex.json") in r.stderr,
         "got %r" % ((r.returncode, r.stdout, r.stderr[-200:]),))


def case_list_phase():
    """`wave list --phase D` shows the runs of the phase folder D and of its parts, whichever checkout each run named, as text and as JSON.
    Seen red with no such option:
      FAIL: --phase: the runs of the phase and its parts: got (2, []), want (0, ['01-alpha-aaaaaaa-1', '01-alpha-aaaaaaa-2', '01-alpha-aaaaaaa-3'])"""
    repo = helpers.toy_repo()
    phases = os.path.join(repo, ".apex", "milestones", "v1", "phases")
    for folder in ("01-alpha", "02-beta"):
        os.makedirs(os.path.join(phases, folder))
    for n, part in enumerate((os.path.join(phases, "01-alpha"), os.path.join(phases, "01-alpha", "01.1-a"), "/gone/.apex/milestones/v1/phases/01-alpha",
                              os.path.join(phases, "02-beta")), 1):
        write_state(repo, "01-alpha-aaaaaaa-%d" % n, state="done", part_dir=part, started=n)
    want = ["01-alpha-aaaaaaa-%d" % n for n in (1, 2, 3)]
    phase = os.path.join(".apex", "milestones", "v1", "phases", "01-alpha")
    r = helpers.apex(repo, "wave", "list", "--phase", phase)
    s.eq("--phase: the runs of the phase and its parts", (r.returncode, [x.split()[0] for x in r.stdout.splitlines()]), (0, want))
    r = helpers.apex(repo, "wave", "list", "--json", "--phase", phase)
    s.eq("--phase: the same as JSON", [x["run"] for x in json.loads(r.stdout or "{}").get("runs", [])], want)
    for label, args in (("a folder that is not there", ["--phase", phase + "x"]), ("beside --open", ["--open", "--phase", phase]), ("no value", ["--phase"])):
        r = helpers.apex(repo, "wave", "list", *args)
        s.eq("--phase: %s is refused" % label, (r.returncode, r.stdout), (2, ""))


def case_open_runs_git_calls():
    """`wave list --open` starts as many programs for one open run beside 40 ended ones as for the open one alone: ended runs are the many."""
    repo = helpers.toy_repo()
    probe = ("import subprocess, sys\nsys.path.insert(0, %r)\nfrom apex.commands import wave\nstarted, real = [], subprocess.Popen.__init__\n"
             "def init(self, *a, **k):\n    started.append(1)\n    real(self, *a, **k)\nsubprocess.Popen.__init__ = init\n"
             "code = wave.main(['list', '--open'])\nprint('exit', code, 'started', len(started))\n" % os.path.join(ROOT, "lib"))

    def count():
        return subprocess.run([PY, "-c", probe], cwd=repo, env=helpers.clean_env(), capture_output=True, text=True).stdout.splitlines()
    write_state(repo, "01-alpha-aaaaaaa-0", state="active", pid=os.getpid())
    alone = count()
    for n in range(1, 41):
        write_state(repo, "01-alpha-aaaaaaa-%d" % n, state="done", pid=os.getpid())
    s.ok("--open: the open run's line and the programs it took", len(alone) == 2 and alone[1].startswith("exit 0 started ") and not alone[1].endswith(" 0"), "got %r" % alone)
    s.eq("--open: as many programs started beside 40 ended runs", count(), alone)


case_stale_active_reused_pid()
case_dead_run_retired()
case_retire_asks_once()
case_retire_unanswered()
case_lock_probes()
case_run_is_alive_by_process_and_lock()
case_listed_command_lines()
case_record_with_no_path()
case_unreadable_state()
case_live_lock_holder()
case_missing_branch_fails_closed()
case_broken_apex_json_wave_list()
case_open_runs()
case_open_runs_nowhere()
case_open_runs_nested()
case_open_runs_git_calls()
case_list_phase()
s.done()
