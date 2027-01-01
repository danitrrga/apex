"""Which worktrees a run owns, whether an agent still lives in one, and `apex wave remove` (3.4 U3; shape in C.2 of the plan).

Liveness is not `locked`. Claude Code locks the worktree of an agent with the reason `claude agent <id> (pid P start T)`, where
`P` is the `claude` process and `T` is field 22 of `/proc/P/stat`; `kill -9` leaves the lock behind (research/execute-measures.md,
measured), and a pid can be reused. So `lock_state` is `live` only when `/proc/P/stat` exists and its start time is `T`; `stale`
when the pid is gone or has another start time; `unknown` for a lock whose reason is not that form (it is never taken for
stale: it cannot be shown dead); `none` for an unlocked worktree. Without `/proc` (Windows, macOS) the start time cannot be read:
a live pid (`sysutil.pid_alive`) is `live`, so a reused pid keeps a worktree rather than losing one, and a gone pid is `stale`.

A worktree belongs to run `R` only when the run's own files record this path with this branch: `apex wave run` made it (`worktrees` of the
run's `state.json`, a detached reviewer's, branch None, or a commit-less one included), or an `integrate` call of the run named its branch
and left the worktree there (`trees` of its result). The branch alone says nothing (a name is used again), nor the `Apex-Run: R` of its
commits (once the run is merged, every newer branch has them). So a worktree of a run driven by hand whose branch no recorded `wave merge`
named, or one named by a step file with no `trees`, is neither removed nor listed.

`cleanup(cwd, run)` removes what is safe and says why for the rest: an unlocked, clean worktree whose branch is merged
into the checkout's branch goes (`git worktree remove`, never `--force`, then `git branch -d`); a live one, a dirty one, one with
commits that are not merged (a detached one whose HEAD is not on the checkout's branch included), one on the default branch, one at a recorded
path that holds another branch than the run recorded there and one whose lock could not be cleared stay, in `kept` with the reason. A stale lock is cleared
(`git worktree unlock`) and then the worktree is treated like any other. `leftover` lists the processes whose current directory
is inside a worktree of the run (a runaway shell of an agent was the largest thing left running; Linux only, empty without
`/proc`); none is killed. The phase
branch, the main checkout and a worktree of another run are never candidates.

The folder `apex scratch new <run> <unit>` makes in the checkout (`<top>/.apex-agent/<run>/`, which an agent standing there, not in
a worktree of its own, writes in) is removed with the run's worktrees: it is git-ignored, so nothing else would ever clear it. The
folders of other runs and the ignore file stay; `scratch` in the result lists what was removed.

A run whose `state.json` says `active` while its pid lives and its branch lock (`lock_path`, which `run.lock_branch` holds for the life of
the driver) is held is another process's work in progress (a second session sweeping every
run of the repo would take the worktrees and report folders of a live one): `cleanup` refuses it with a WaveError naming the run and the
pid. The one exempt is the pid of the caller itself, which is the live driver cleaning up at the end of its own run.

Imports the standard library, apex.config, apex.sysutil, core.verify and execute.base, orca and spawn. A worktree whose record in the run's state
carries an Orca id is removed through spawn after the same checks; Orca refusing or not answering keeps it with `Orca did not answer`.
"""
import hashlib
import json
import os
import re
import shutil
import sys

from apex import config, sysutil
from apex.core import verify
from apex.execute import orca, spawn
from apex.execute.base import AGENT_DIR, WaveError, git, out, require_top

PROC = "/proc"
_LOCK = re.compile(r"\(pid (\d+) start (\d+)\)\s*\Z")
_RUN = re.compile(r"-([0-9a-f]{7,40})-\d+\Z")


def base_of(top, run):
    """The commit named by the sha in the run id."""
    m = _RUN.search(run)
    sha = m and out(top, "rev-parse", "--verify", "--quiet", m.group(1) + "^{commit}")
    if not sha:
        raise WaveError("run %r does not end in -<sha>-<n> of a commit of this repository" % run)
    return sha


def worktrees(top):
    """Every worktree of the repository: [{path, branch (short name or None), locked (None, or the reason, possibly '')}]; the
    first is the main checkout."""
    r = git(top, "worktree", "list", "--porcelain", "-z")
    if r.returncode:
        raise WaveError("git worktree list failed in %s: %s" % (top, r.stderr.strip()))
    found, cur = [], None
    for field in r.stdout.split("\0"):
        if not field:
            cur = None
            continue
        key, _, value = field.partition(" ")
        if key == "worktree":
            cur = {"path": os.path.realpath(value), "branch": None, "locked": None}
            found.append(cur)
        elif cur is not None and key == "branch":
            cur["branch"] = value[len("refs/heads/"):] if value.startswith("refs/heads/") else value
        elif cur is not None and key == "locked":
            cur["locked"] = value
    return found


def alive(pid, start):
    """Whether process `pid` runs with the start time `start` (field 22 of its stat); without /proc, whether `pid` runs."""
    if not os.path.isdir(PROC):
        return sysutil.pid_alive(pid)
    try:
        with open(os.path.join(PROC, str(pid), "stat"), encoding="utf-8", errors="replace") as f:
            text = f.read()
    except OSError:
        return False
    fields = text.rsplit(")", 1)[-1].split()  # the name holds spaces and parentheses: count from its end
    return len(fields) > 19 and fields[19] == str(start)


def lock_state(wt):
    """`none`, `live`, `stale` or `unknown` (see the module text) for a worktree of `worktrees`."""
    if wt["locked"] is None:
        return "none"
    m = _LOCK.search(wt["locked"])
    if not m:
        return "unknown"
    pid, start = int(m.group(1)), m.group(2)
    return "live" if alive(pid, start) else "stale"


def pid_of(wt):
    m = _LOCK.search(wt["locked"] or "")
    return int(m.group(1)) if m else None


def dirty(wt_path):
    r = git(wt_path, "status", "--porcelain")
    return r.returncode != 0 or bool(r.stdout.strip())


def merged(top, branch):
    """Whether the branch is an ancestor of the checkout's HEAD."""
    return git(top, "merge-base", "--is-ancestor", "refs/heads/" + branch, "HEAD").returncode == 0


def remove(top, wt, defaults, rec=None):
    """Remove an unlocked, clean, merged worktree and its branch: None when it is gone, else why it stayed. Never forces. `defaults` are the names of
    the default branch, whose worktree always stays. `rec` is the run's record of the worktree (`records`): one with an Orca id goes through Orca's `worktree rm`, which its registry needs, any other through git (both in spawn)."""
    if wt["branch"] in defaults:
        return "%s is the default branch" % wt["branch"]
    if dirty(wt["path"]):
        return "dirty: uncommitted or untracked files"
    if wt["branch"] and not merged(top, wt["branch"]):
        return "unmerged commits on %s" % wt["branch"]
    if not wt["branch"]:
        head = out(wt["path"], "rev-parse", "HEAD")
        if not head or git(top, "merge-base", "--is-ancestor", head, "HEAD").returncode:
            return "detached HEAD %s is not on the checkout's branch" % (head or "unknown")[:8]
    try:
        notes = spawn.remove(rec if rec and rec.get("id") else wt, top)
    except orca.OrcaError as e:
        return "Orca did not answer: %s" % e
    except WaveError as e:
        return "worktree not removed: %s" % e
    return "worktree removed, %s" % "; ".join(notes) if notes else None


def leftover(paths):
    """The processes whose current directory is inside one of `paths`: [{pid, cwd, worktree, cmd}], `cmd` the program's name without its arguments; [] without /proc."""
    if not os.path.isdir(PROC):
        return []
    found = []
    for name in sorted(os.listdir(PROC), key=lambda n: (not n.isdigit(), int(n) if n.isdigit() else 0)):
        if not name.isdigit() or int(name) == os.getpid():
            continue
        try:
            cwd = os.readlink(os.path.join(PROC, name, "cwd"))
        except OSError:
            continue
        cwd = cwd[:-len(" (deleted)")] if cwd.endswith(" (deleted)") else cwd
        for p in paths:
            if cwd == p or cwd.startswith(p + os.sep):
                try:
                    with open(os.path.join(PROC, name, "comm"), encoding="utf-8", errors="replace") as f:
                        cmd = f.read().strip()
                except OSError:
                    cmd = ""
                found.append({"pid": int(name), "cwd": cwd, "worktree": p, "cmd": cmd})
                break
    return found


def _scratch(top, run):
    """Remove `<top>/.apex-agent/<run>`; the list of the folders removed (empty when there was none or it could not go)."""
    folder = os.path.join(top, AGENT_DIR, run)
    if not os.path.isdir(folder):
        return []
    shutil.rmtree(folder, ignore_errors=True)
    root = os.path.dirname(folder)
    try:
        if os.listdir(root) == [".gitignore"]:  # no other run's folder: leave nothing behind
            os.remove(os.path.join(root, ".gitignore"))
            os.rmdir(root)
    except OSError:
        pass
    return [] if os.path.exists(folder) else [folder]


def recorded_of(apex_folder, run):
    """{(path, branch)} of the worktrees a run's own files record: those its `integrate` calls named and left, and those `apex wave run` made for it."""
    folder = os.path.join(apex_folder, "runs", run)
    found = set()
    for name in os.listdir(folder) if os.path.isdir(folder) else []:
        try:
            with open(os.path.join(folder, name), encoding="utf-8") as f:
                rec = json.load(f)
        except (OSError, ValueError):
            continue
        if not isinstance(rec, dict):
            continue
        if rec.get("step") == "integrate":
            found.update((path, branch) for branch, path in ((rec.get("result") or {}).get("trees") or {}).items())
        if name == "state.json":
            found.update((os.path.realpath(w["path"]), w.get("branch")) for w in rec.get("worktrees") or [] if isinstance(w, dict) and w.get("path"))
    return found


def records(top, run):
    """{realpath: record} of the worktrees the run's state.json names (spawn's `{path, branch, id, role, unit}`); {} when it has none or cannot be read."""
    try:
        with open(os.path.join(config.apex_dir(top), "runs", run, "state.json"), encoding="utf-8") as f:
            st = json.load(f)
    except (OSError, ValueError, config.ConfigError):
        return {}
    found = st.get("worktrees") if isinstance(st, dict) else None
    return {os.path.realpath(w["path"]): w for w in found or [] if isinstance(w, dict) and isinstance(w.get("path"), str)}


def unplaced(rec):
    """The `kept` item of a worktree record with no path (a start cut inside `worktree create`), or None for one that has its path: the branch is all there is to say."""
    if rec.get("path"):
        return None
    branch = rec.get("branch")
    return {"worktree": "with no path recorded", "branch": branch, "why": "`orca worktree list` may show one on %s" % (branch or "a detached HEAD")}


def lock_path(top, branch):
    """The file of `branch`'s one-run lock, under the apex folder's `runs/`."""
    return os.path.join(config.apex_dir(top), "runs", ".lock-%s" % hashlib.sha1(branch.encode("utf-8")).hexdigest()[:16])


def branch_locked(top, branch):
    """Whether a process holds `branch`'s exclusive run lock: the one sign of a live run that a reused pid cannot fake. An unreadable apex folder
    or lock file counts as held."""
    try:
        return bool(sysutil.held(lock_path(top, branch)))
    except config.ConfigError:
        return True


def running(top, st):
    """Whether the process of the run state `st` still runs: its state is `active`, its pid answers and its branch's lock is held, since a dead
    run's pid reused by another process holds no lock; a state that names no branch has only its pid. An ended run is never probed."""
    if st.get("state") != "active" or not sysutil.pid_alive(st.get("pid")):
        return False
    branch = st.get("branch")
    return not (isinstance(branch, str) and branch.strip()) or branch_locked(top, branch)


def _state(top, run):
    """(path, the run's state), the state None when there is no file. WaveError naming the file that is there and holds no readable object: that run may be live."""
    path = os.path.join(config.apex_dir(top), "runs", run, "state.json")
    try:
        st = sysutil.read_json(path)
    except FileNotFoundError:
        return path, None
    except (OSError, ValueError) as e:
        st = e
    if not isinstance(st, dict):
        raise WaveError("%s cannot be read as a run's state (%.100s): the run may be live, so nothing of it is touched; delete it once no process of that run is left" % (path, st))
    return path, st


def _refuse_live(top, run):
    """Raise WaveError when the run is another live process's (`running`, and its pid is not the caller's). Else the run's state, None with no file."""
    st = _state(top, run)[1]
    if st is not None and st.get("pid") != os.getpid() and running(top, st):
        raise WaveError("run %s is still running (pid %d): its worktrees and report folders are in use; remove them after it ends" % (run, st["pid"]))
    return st


def retire(top, run):
    """`(hold, release_errors)` after retiring a run whose state says `active` but which no process drives (`_refuse_live` found it dead, or its pid
    reused and its branch lock free): each worker not released gets Orca's stop and release, best effort, and the state ends `failed` with the
    why, unless Orca gave no answer (`orca.answered_no`): then it stays `active`, what was released saved, for the next call to ask again, and `hold` is None:
    the caller removes nothing, since the run may be resumed. A machine with no `orca`
    program can never answer, so there the run ends too.
    `hold` is {worktree: why} for a worker Orca would not release (its worktree is kept). Nothing happens for a run that is not `active`
    or whose pid is the caller's (the live driver cleaning up its own run). Call it after `_refuse_live`."""
    path, st = _state(top, run)
    pid = (st or {}).get("pid")
    if st is None or st.get("state") != "active" or pid == os.getpid():
        return {}, []
    hold, errors, passing = {}, [], False
    last = os.path.getmtime(path)  # a resume takes the workers' clocks up from the run's last write (`run.drive`)

    def write():
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8", newline="\n") as f:
            json.dump(st, f, indent=1)
            f.write("\n")
        if st["state"] == "active":  # still resumable: this is not the run's own write
            os.utime(tmp, (last, last))
        sysutil.replace(tmp, path)

    asked = [r for r in (st.get("workers") or {}).values() if isinstance(r, dict) and not r.get("released") and r.get("dispatch")]
    for rec in asked:
        rec["paused"] = True  # as `Run.pause`: a run that stays `active` sends this worker on when it is resumed
    write()  # before the first question: a cut in the loop must not lose the marks
    for rec in asked:
        try:
            orca.release(rec["dispatch"], None, retry=False)  # one question each: a removal must not wait minutes on Orca
            rec["released"] = True
            write()  # a cut later in the loop keeps it
        except orca.OrcaError as e:
            errors.append("%s: %s" % (rec["dispatch"], e))
            passing = passing or not orca.answered_no(e) and sysutil.find_program("orca") is not None
            if isinstance(rec.get("worktree"), str):
                hold[os.path.realpath(rec["worktree"])] = "its worker %s could not be released: %s" % (rec["dispatch"], e)
    if passing:
        sys.stderr.write("apex wave remove: Orca gave no clear answer, so run %s stays active and nothing was removed: run `apex wave remove --run %s` again to ask again\n" % (run, run))
    else:
        dead = isinstance(pid, int) and not isinstance(pid, bool) and not sysutil.pid_alive(pid)
        why = "retired by wave remove: process %s dead" % pid if dead else "retired by wave remove: process %s is not the run's (its branch lock is free)" % pid
        st["state"] = "failed"
        st["result"] = {"status": "failed", "why": why, "kept": [], "removed": [], "leftover": []}
    if errors:
        st.setdefault("release_errors", []).extend(errors)
    write()
    return None if passing else hold, errors


def cleanup(cwd, run, hold=None, keep=None):
    """`{removed, kept, leftover, scratch}` for the run's worktrees, from the checkout `cwd` is in (on the phase branch). `hold` is {path: why}:
    a worktree there is kept with that reason whatever its state (a worker whose release is unconfirmed may still use it). `keep`, when given, is called
    with the paths of the run's worktrees once the run is known not to be live and before anything is removed (the caller saves what a worktree holds
    that git does not: the workers' report.json)."""
    top = os.path.realpath(require_top(cwd))
    phase = out(top, "symbolic-ref", "--short", "-q", "HEAD")
    if phase is None:
        raise WaveError("the checkout %s is on no branch: cleanup runs from the phase branch's checkout" % top)
    base_of(top, run)  # refuses a run of another repository, whose branch names could be this one's too
    st = _refuse_live(top, run)
    defaults = verify.default_names(top, config.load(top, quiet=True))  # before anything is removed: it raises on a configuration it cannot read
    every = worktrees(top)
    recorded = recorded_of(config.apex_dir(top), run)
    owned = {path for path, _ in recorded}
    known = records(top, run)
    lost = [unplaced(w) for w in (st or {}).get("worktrees") or [] if isinstance(w, dict)]
    mine = [w for w in every[1:] if w["path"] != top and w["branch"] != phase and w["path"] in owned]
    if keep:
        keep([w["path"] for w in mine])
    scratch = _scratch(top, run)
    result = {"removed": [], "kept": [x for x in lost if x], "leftover": leftover([w["path"] for w in mine]), "scratch": scratch}
    for w in mine:
        item = {"worktree": w["path"], "branch": w["branch"]}
        state, was_stale = lock_state(w), False
        if w["path"] in (hold or {}):
            result["kept"].append(dict(item, why=hold[w["path"]]))
            continue
        if (w["path"], w["branch"]) not in recorded:
            made = sorted(b or "a detached HEAD" for p, b in recorded if p == w["path"])
            result["kept"].append(dict(item, why="not on %s, as the run made it" % " or ".join(made)))
            continue
        if state == "live":
            result["kept"].append(dict(item, why="live agent (pid %s)" % pid_of(w)))
            continue
        if state == "unknown":
            result["kept"].append(dict(item, why="locked, and the lock does not name a process (%s)" % w["locked"]))
            continue
        if state == "stale":
            r = git(top, "worktree", "unlock", w["path"])
            if r.returncode:
                result["kept"].append(dict(item, why="stale lock, could not unlock: %s" % r.stderr.strip()))
                continue
            was_stale = True
        why = remove(top, w, defaults, known.get(w["path"]))
        if why is None:
            result["removed"].append(item)
        else:
            result["kept"].append(dict(item, why=("stale lock cleared; " if was_stale else "") + why))
    return result
