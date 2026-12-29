"""Where a project keeps the `.apex/` documents it shares through origin: on the default branch (part 2) or on origin's `apex-docs`
(`project.docs_branch`).

Three facts, each read in one place:
  - what the project chose: `config.docs_branch()`;
  - where origin keeps the documents: `place()`, origin's refs after a fetch (`apex-docs` when origin has that branch and the default
    branch holds no `.apex/`, `default` when it has no `apex-docs`, `both` when it has the branch and the default branch still holds `.apex/`);
  - whether this clone is set up: `set_up()`, `.apex/` a worktree on `apex-docs` locked with the reason `apex documents` (the lock is the
    setup's last step, so a half-done clone is not set up).
`disagreement()` is the one line that says they do not fit, or nothing.
"""
import json
import os
import subprocess
import tempfile

from apex import config, state

BRANCH = "apex-docs"
LOCK_REASON = "apex documents"
NET_TIMEOUT_S = 60
# A push also waits for its pre-push hook, which reads every file it sends, and then uploads: a phase's design boards are some MB each.
PUSH_TIMEOUT_S = 600
SECTION = 'the "Moving the documents" section of docs/agent-guide.md'
WAY_OUT = 'project.docs_branch keeps the documents on a branch of their own: see "Keeping the documents on their own branch" in docs/agent-guide.md'


class FetchError(state.StateError):
    """origin could not be read; the message is the line git gave as its reason."""


class Disagreement(state.StateError):
    """The setting, the clone and origin do not fit; the message is `disagreement()`'s line."""


class HookRefused(state.StateError):
    """The clone's own pre-push hook said no; the message holds all it printed. Another try would only run it again."""


def main_hooks(main, repo):
    """The options that make git in `repo` run the hooks of the main checkout: none where it does already; a relative `core.hooksPath` is read
    from the folder git runs in, and `.apex/` has no such folder."""
    a, b = (state._git(d, "rev-parse", "--path-format=absolute", "--git-path", "hooks").stdout.strip() for d in (main, repo))
    return [] if a == b else ["-c", "core.hooksPath=" + a]


def _hook_refused(trace):
    """Whether the pre-push hook of the git that wrote `trace` (GIT_TRACE2_EVENT) said no. The first line is that git's own; a git the hook
    ran writes there too, under another `sid`."""
    with open(trace, encoding="utf-8", errors="replace") as f:
        events = [json.loads(l) for l in f if l.strip()]
    own = [e for e in events if e["sid"] == events[0]["sid"]]
    hooks = {e["child_id"] for e in own if e["event"] == "child_start" and e.get("hook_name") == "pre-push"}
    return any(e["event"] == "child_exit" and e["child_id"] in hooks and e["code"] for e in own)


def remote(main, *args, options=()):
    """git against origin, bounded and never asking for a password; (returncode, the line that says why).
    That is the refused ref's (`! [remote rejected] ...`), else the first `fatal:` or `error:`: git ends with advice or a summary.
    A push its pre-push hook refused raises HookRefused: known by the hook's own exit, since a push that fails over HTTP looks the same."""
    with tempfile.TemporaryDirectory(prefix="apex-push-", ignore_cleanup_errors=True) as scratch:
        env, trace = dict(os.environ, GIT_TERMINAL_PROMPT="0"), os.path.join(scratch, "trace")
        limit = NET_TIMEOUT_S
        if args[0] == "push":
            env["GIT_TRACE2_EVENT"], limit = trace, PUSH_TIMEOUT_S
        try:
            r = subprocess.run(["git", "-C", main, *options, *args], capture_output=True, text=True, encoding="utf-8", errors="replace",
                               env=env, timeout=limit)
        except subprocess.TimeoutExpired:
            return 1, "git %s took longer than %d s" % (args[0], limit)
        refused = r.returncode and os.path.exists(trace) and _hook_refused(trace)
    lines = [l.strip() for l in (r.stderr.strip() or r.stdout.strip()).splitlines()]
    if refused:  # git's last line only says that the push failed; a hook's stdout is as much its answer as its stderr
        said = [l.strip() for l in r.stdout.splitlines()] + lines[:-1]
        raise HookRefused("the pre-push hook refused the push, so nothing reached origin: %s" % (" / ".join(l for l in said if l) or "it printed nothing"))
    why = [l for l in lines if l.startswith("! [")] + [l for l in lines if l.startswith(("fatal: ", "error: "))] + lines[-1:]
    return r.returncode, (why[0] if why else "")


def worktree(main):
    """The `git worktree list --porcelain` record of `.apex/` ({'branch', 'locked': reason or None}), or None when it is no worktree."""
    here = os.path.normcase(os.path.realpath(os.path.join(main, state.PLAN_DIR)))
    out = state._git(main, "worktree", "list", "--porcelain").stdout
    for block in out.split("\n\n"):
        rec = {}
        for line in block.splitlines():
            key, _, value = line.partition(" ")
            rec[key] = value
        if "worktree" in rec and os.path.normcase(os.path.realpath(rec["worktree"])) == here:
            return {"branch": rec.get("branch", ""), "locked": rec["locked"] if "locked" in rec else None}
    return None


def set_up(main):
    w = worktree(main)
    return bool(w) and w["branch"] == "refs/heads/" + BRANCH and w["locked"] == LOCK_REASON


def place(main, default):
    """After a fetch of origin's default branch (and of `apex-docs` when origin has it): `apex-docs`, `default` or `both`."""
    rc, line = remote(main, "ls-remote", "--exit-code", "origin", "refs/heads/" + BRANCH)
    if rc not in (0, 2):  # 2: no such ref
        raise FetchError(line)
    has = rc == 0
    docs = ["+refs/heads/%s:refs/remotes/origin/%s" % (BRANCH, BRANCH)] if has else []
    rc, line = remote(main, "fetch", "-q", "origin", "+refs/heads/%s:refs/remotes/origin/%s" % (default, default), *docs)
    if rc:
        raise FetchError(line)
    if not has:
        return "default"
    held = state._git(main, "ls-tree", "--name-only", "refs/remotes/origin/%s" % default, "--", state.PLAN_DIR).stdout.strip()
    return "both" if held else "apex-docs"


def may_hold_documents(main, default):
    """Whether origin has `apex-docs`, or `.apex/` on its default branch (`default`, or where its HEAD points when that is not known);
    True as well when origin cannot be read."""
    ref = "refs/heads/" + default if default else "HEAD"
    docs, code = (remote(main, "ls-remote", "--exit-code", "origin", r)[0] for r in ("refs/heads/" + BRANCH, ref))
    if docs != 2 or code != 2 and remote(main, "fetch", "-q", "origin", ref)[0]:  # 2: no such ref
        return True
    return code != 2 and bool(state._git(main, "ls-tree", "--name-only", "FETCH_HEAD", "--", state.PLAN_DIR).stdout.strip())


def disagreement(main, default):
    """The one line saying the setting, the clone and origin do not fit, or None. Reads origin (a fetch) only when the clone is not
    already known to be wrong; raises FetchError when origin cannot be read."""
    on = config.docs_branch(main)
    if on and not set_up(main):
        return "the documents are on the apex-docs branch (project.docs_branch) but this clone is not set up: run `apex docs branch`"
    if not on and worktree(main):
        return ("project.docs_branch is off but .apex/ is a worktree of the documents branch: follow %s, then run this again" % SECTION)
    where = place(main, default)
    want = BRANCH if on else "default"
    if where == want:
        return None
    return ("origin keeps the documents %s but project.docs_branch says %s: follow %s, then run this again"
            % ("on both branches" if where == "both" else "on " + ("apex-docs" if where == BRANCH else "the default branch"),
               "apex-docs" if on else "the default branch", SECTION))
