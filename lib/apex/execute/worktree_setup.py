"""`apex wave setup`: make a fresh worktree able to run the project's checks, by running `project.worktree_setup` in it.

A worktree is a checkout of the tracked files and nothing else: the project's installed dependencies (a `node_modules`, a
virtual environment) are not in it, so its own checks cannot run and every task would fail its gate for a reason that has
nothing to do with the task. `project.worktree_setup` is a list of shell commands (`["npm ci"]`); this module is the one place
that runs them, and `apex wave setup`, `apex base` (the first step of every executor) and `apex wave new` (the phase
worktree, before its base runs) all call it, so that no agent has to remember it. It was chosen over a link to the main checkout's
dependencies (a task that changes the dependency file would write through the link into the main tree, and the link is an
untracked file that makes every clean-tree check refuse) and over a copy (hundreds of megabytes per worktree): a real install
is correct after a dependency change and shares nothing between concurrent tasks.

`run(cwd, commands, force=False, timeout=TIMEOUT_S)` works in the linked worktree `cwd` is in (WaveError for the main checkout:
a command like `npm ci` there would replace the owner's own dependencies) and returns `{state, ran, log}`:
  none  no command is configured; nothing is touched
  noop  the marker says this worktree was set up against this list and these dependency files; nothing ran
  ran   every command ran, in order, each with a time limit of `timeout` seconds
A command that fails, runs past the limit or leaves files behind raises SetupFailed, whose text is the one line a report quotes:
`worktree setup failed: <command> (exit N, log PATH)`. The commands after a failing one do not run, and no marker is written, so
the next call runs everything again. Another failure (the log or the marker cannot be written) is a WaveError, one line too.

At the limit, or on an interrupt, the command's process group is killed (on Windows its job, `sysutil.spawn_group`, which is also
ended after every command, so that no child holds the log open). On POSIX a child that left the group (`setsid`), and whatever a
command that exited by itself left running, stay: a daemonising tool such as a build server is the project's own business. Nothing
is ever killed by name.

The output of every command goes to `<worktree>/.apex-agent/worktree-setup.log` (rewritten by each run; `base.agent_root` makes
the folder and its `.gitignore`, which hides the log and the marker from git). After the last command `git status --porcelain`
(not counting `.apex/`) must show nothing: a file the setup left that git does not ignore (the project's `.gitignore` must cover
what its setup creates), or a tracked file it changed, would make every later clean-tree check refuse the worktree, so it is named
and refused here instead. That holds for a tree that was already dirty too: its checks would refuse it all the same.

The marker `<worktree>/.apex-agent/worktree-setup.json` holds the command list and a digest of the files that define the
dependencies (the lockfiles and manifests of DEPENDENCY_FILES, wherever they are in the tree, as they are on disk, the tracked ones
and the untracked ones git does not ignore). Beside it `worktree-setup-made.json` lists what the setup made: the git-ignored files
and folders (`node_modules/`) that appeared during a run, kept from run to run while they exist and written after a failed run too.
A changed list, a changed or a new dependency file, or a made folder that is gone or empty runs the setup again, anything else is
a no-op, and `force` runs it regardless. What it does not see: a dependency file that is not in DEPENDENCY_FILES (a `.tool-versions`),
a folder that was already there before the first run (it is not in the made list), a made folder that was replaced by another with
something in it, and a change to the dependency file made after the setup in a worktree nobody calls this in again (an executor's own
`npm install` is its own business). The phase worktree is covered: `prepare` calls this once at the start of a run and `integrate`
and `revert` after the branch changed under it, before their checks, and `apex wave setup` is the call anywhere else.

When `apex base` ends 43 it also leaves the line in `.apex-agent/worktree-setup-failed.json` (`record_failure`), the fact that ends
a job (`apex wave report` reads it, report.py `SETUP_RECORD`).

Imports only the standard library, apex.sysutil and execute.base.
"""
import contextlib
import hashlib
import json
import os
import signal
import subprocess
import threading
import time

from apex import sysutil
from apex.execute.base import AGENT_DIR, WaveError, agent_root, git, linked, require_top, toplevel

TIMEOUT_S = 15 * 60
LOG = "worktree-setup.log"
MARKER = "worktree-setup.json"
MADE = "worktree-setup-made.json"
FAILED = "worktree-setup-failed.json"
# The files whose content says which dependencies the worktree needs. Names, not paths: each is looked for at any depth.
DEPENDENCY_FILES = ("package.json", "package-lock.json", "npm-shrinkwrap.json", "yarn.lock", "pnpm-lock.yaml", "bun.lock", "bun.lockb",
                    "pyproject.toml", "uv.lock", "poetry.lock", "Pipfile.lock", "requirements*.txt",
                    "Gemfile.lock", "Cargo.lock", "go.sum", "composer.lock", ".nvmrc", ".npmrc")


class SetupFailed(Exception):
    """The setup did not leave a worktree that can run its checks; the text is the reason, in one line (or, for left files,
    one line then the files)."""


def _dependency_digest(top):
    """A digest of the dependency files of the worktree, tracked or untracked and not ignored: their paths and their content on disk."""
    r = git(top, "ls-files", "-z", "--cached", "--others", "--exclude-standard", "--", *[":(glob)**/" + name for name in DEPENDENCY_FILES])
    if r.returncode:
        raise WaveError("git ls-files failed in %s: %s" % (top, r.stderr.strip()))
    h = hashlib.sha256()
    for rel in sorted({p for p in r.stdout.split("\0") if p}):
        h.update(rel.encode("utf-8") + b"\0")
        try:
            with open(os.path.join(top, rel), "rb") as f:
                h.update(f.read())
        except OSError:
            h.update(b"<missing>")
        h.update(b"\0")
    return h.hexdigest()


def _status(top):
    """The lines of `git status --porcelain` with every untracked file listed by itself, not counting `.apex/` (the documents the
    clean-tree checks do not count either, core.verify.is_dirty)."""
    r = git(top, "status", "--porcelain", "-uall", "--", ".", ":(exclude).apex")
    if r.returncode:
        raise WaveError("git status failed in %s: %s" % (top, r.stderr.strip()))
    return {line for line in r.stdout.splitlines() if line.strip()}


def _ignored(top):
    """The git-ignored files and folders of the worktree, a folder that is all ignored as one entry (`deps/`), not counting the
    folders of this tool and of `.apex/`."""
    r = git(top, "ls-files", "-z", "--others", "--ignored", "--exclude-standard", "--directory")
    if r.returncode:
        raise WaveError("git ls-files failed in %s: %s" % (top, r.stderr.strip()))
    return {p for p in r.stdout.split("\0") if p and p.split("/")[0] not in (AGENT_DIR, ".apex")}


def _read_marker(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def _read_list(path):
    """The list of strings in the JSON file `path`; empty when it is missing or is not one."""
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return []
    return [m for m in data if isinstance(m, str)] if isinstance(data, list) else []


def _present(top, rel):
    """Whether what the setup made is still there: a file, or a folder with something in it (an emptied one is not)."""
    path = os.path.join(top, rel)
    if rel.endswith("/"):
        try:
            return bool(os.listdir(path))
        except OSError:
            return False
    return os.path.exists(path)


def _valid(marker, fingerprint, top, made):
    """Whether the marker vouches for this worktree: the same list, the same dependency files, and what the setup made (`made`)
    still there."""
    return (isinstance(marker, dict) and marker.get("commands") == fingerprint["commands"]
            and marker.get("dependencies") == fingerprint["dependencies"] and all(_present(top, m) for m in made))


def _remember(path, kept, before, top):
    """Writes down what the setup made so far: what appeared (git-ignored, not there before the run) and what an earlier run made
    that is still there. Written after a failed run too, so that the next success does not take the half-made folder for one that was
    there before. Best effort: a file that cannot be written leaves the old list."""
    try:
        after = {e for e in _ignored(top) if _present(top, e)}  # an empty folder is not something to vouch for: it would never be "there"
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            json.dump(sorted((after - before) | (set(kept) & after)), f)
            f.write("\n")
    except (OSError, WaveError):
        pass


def record_failure(cwd, line):
    """Leaves the line of a failed setup in `<worktree>/.apex-agent/worktree-setup-failed.json`, which the workflow reads (`apex base` calls this on exit 43): the end of a job on a failed setup is a fact the code wrote, not the words an agent chose
    for its report. Best effort: no record means the workflow falls back to the start of the agent's reason."""
    top = toplevel(cwd)
    if top is None:
        return
    try:
        with open(os.path.join(agent_root(top), FAILED), "w", encoding="utf-8", newline="\n") as f:
            json.dump({"setup_failed": line.strip()}, f)
            f.write("\n")
    except OSError:
        pass


def clear_failure(cwd):
    top = toplevel(cwd)
    if top is not None:
        try:
            os.remove(os.path.join(os.path.realpath(top), AGENT_DIR, FAILED))
        except OSError:
            pass


def _run_one(command, cwd, log, timeout):
    """Run `command` with the shell in `cwd`, its output appended to the open file `log`; why it failed, or None when it exited 0.
    The command and what it started live in one process group, killed at the limit or on an interrupt (`_interruptible`)."""
    log.write(("$ %s\n" % command).encode("utf-8"))
    log.flush()  # before the command writes to the same file
    try:
        proc = sysutil.spawn_group([sysutil.posix_shell(), "-c", command], cwd=cwd, stdin=subprocess.DEVNULL, stdout=log,
                                   stderr=subprocess.STDOUT, env=sysutil.shell_env(dict(os.environ)))
    except OSError as e:
        return "could not start: %s" % e
    try:
        rc = proc.wait(timeout=timeout)
    except BaseException as e:  # not by `returncode`: after an interrupt `wait` may have reaped the shell and left its children
        with contextlib.suppress(OSError):
            sysutil.kill_group(proc)
        proc.wait()
        if not isinstance(e, subprocess.TimeoutExpired):
            raise
        return "timed out after %d s" % timeout
    if sysutil.WINDOWS:  # a child left in the job holds the log open
        with contextlib.suppress(OSError):
            sysutil.kill_group(proc)
    return "exit %d" % rc if rc else None


def _interrupt(signum, frame):
    raise KeyboardInterrupt


def _interruptible():
    """{signal: old handler} of the signals now turned into KeyboardInterrupt. `apex base` and `apex wave setup` are processes of their own,
    where SIGTERM and SIGHUP keep their default action: Python dies with no `finally`, and the command's group, a session of its own, runs
    on. Only a signal at its default action is taken, in the main thread: a handler already set (`apex wave run`'s raises KeyboardInterrupt
    and names the signal) is kept."""
    if threading.current_thread() is not threading.main_thread():
        return {}
    sigs = [s for s in (signal.SIGTERM, getattr(signal, "SIGHUP", None)) if s is not None]
    return {s: signal.signal(s, _interrupt) for s in sigs if signal.getsignal(s) is signal.SIG_DFL}


def run(cwd, commands, force=False, timeout=TIMEOUT_S):
    top = require_top(cwd)
    if not commands:
        return {"state": "none", "ran": 0, "log": None}
    if not linked(top):
        raise WaveError("worktree setup runs only in a linked worktree, and %s is the main checkout" % top)
    try:
        root = agent_root(top)
    except OSError as e:
        raise WaveError("cannot make the .apex-agent folder of %s: %s" % (top, e))
    log_path, marker_path, made_path = os.path.join(root, LOG), os.path.join(root, MARKER), os.path.join(root, MADE)
    fingerprint = {"commands": list(commands), "dependencies": _dependency_digest(top)}
    made = _read_list(made_path)
    if not force and _valid(_read_marker(marker_path), fingerprint, top, made):
        return {"state": "noop", "ran": 0, "log": log_path}
    try:
        os.remove(marker_path)
    except FileNotFoundError:
        pass
    except OSError as e:
        raise WaveError("cannot remove %s: %s" % (marker_path, e))
    before = _ignored(top)
    swapped = _interruptible()
    try:
        with open(log_path, "ab") as log:  # appending: a process an earlier setup left running cannot write over the new text
            log.truncate(0)
            for command in commands:
                started = time.monotonic()
                why = _run_one(command, top, log, timeout)
                log.write(("# %.1f s\n" % (time.monotonic() - started)).encode("utf-8"))
                if why:
                    raise SetupFailed("worktree setup failed: %s (%s, log %s)" % (command, why, log_path))
    except OSError as e:
        raise WaveError("cannot write the log of the setup, %s: %s" % (log_path, e))
    finally:
        _remember(made_path, made, before, top)
        for s, old in swapped.items():
            signal.signal(s, old)
    left = sorted(_status(top))
    if left:
        raise SetupFailed("worktree setup failed: the worktree is not clean after the commands, which every clean-tree check would "
                          "refuse; what they create must be in the project's .gitignore (log %s):\n%s"
                          % (log_path, "\n".join("  " + line for line in left)))
    try:
        with open(marker_path, "w", encoding="utf-8", newline="\n") as f:
            json.dump(fingerprint, f)
            f.write("\n")
    except OSError as e:
        raise WaveError("cannot write the marker of the setup, %s: %s" % (marker_path, e))
    return {"state": "ran", "ran": len(commands), "log": log_path}


def summary(result):
    """The line that says what `run` did."""
    if result["state"] == "none":
        return "worktree setup: no worktree_setup configured"
    if result["state"] == "noop":
        return "worktree setup: already done for this worktree and its dependency files; `apex wave setup --force` runs it again"
    n = result["ran"]
    return "worktree setup: %d command%s ran (log %s)" % (n, "" if n == 1 else "s", result["log"])
