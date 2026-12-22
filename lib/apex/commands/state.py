"""Make, find, bind, record in and check the project's `.apex/` state: apex session|phase|subphase|milestone <verb> [args] (`apex --help` lists them).

A thin layer over lib/apex/state.py, which holds every rule: this file parses the arguments, calls it, and prints. The
commands are `session` and `session attach`, `phase list|new|remove`, `subphase new`, `milestone new`, `audit` (a folder's audit rows)
and `docs commit` (the documents of `.apex/`, committed with git alone, so a skill needs no POSIX pipeline). Exit 0 when it is done, 1 when the state layer refuses or the phase cannot be resolved (one line on stderr, `resolve` also lists the open
phases), 2 when it cannot run: outside a git repository, a usage error, an unusable configuration. Never a traceback.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

from apex import config, docs_branch, plan_form, routes, state
from apex.core import stages

PROG = "apex state"  # main() sets it to the name the command ran under (`apex phase new`), for the messages
SUB_OF_PATH = re.compile(r"/" + re.escape(state.PLAN_DIR) + r"/subprojects/([^/]+)/")


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        sys.stderr.write("%s: %s (%s --help)\n" % (self.prog, message.replace("\n", " "), self.prog))
        sys.exit(2)


def _subproject_of(path):
    m = SUB_OF_PATH.search(os.path.abspath(str(path)).replace(os.sep, "/"))
    return m.group(1) if m else None


def _dump(obj):
    print(json.dumps(obj, indent=2))


# ---- resolve, list, use -----------------------------------------------------------------------------------------

def _unresolved(r):
    if r["candidates"]:
        return ("no phase is bound to this session and %d are open: %s (bind one with `apex session attach PHASE_DIR`)"
                % (len(r["candidates"]), ", ".join(r["candidates"])))
    return "no open phase in %s (`%s` makes one)" % (r["plan_root"], state.new_command())


def _bound_to(r, bound):
    return bool(bound and bound["phase_dir"]) and os.path.normpath(os.path.join(os.path.dirname(r["plan_root"]), bound["phase_dir"])) == r["phase_dir"]


def phase_branch(r):
    """The branch of the phase's worktrees: `apex/[<subproject>/]<milestone>-<phase folder name>`, the same in every repository."""
    return "apex/%s%s-%s" % (r["subproject"] + "/" if r.get("subproject") else "", r["milestone"], os.path.basename(r["phase_dir"]))


def worktree_name(r, repo):
    """What the phase worktree of `repo` (None: the workspace itself) is called: `[<repo>-][<subproject>-]<milestone>-<phase folder name>`,
    so two repositories, and two subprojects' phases of one slug, never share a folder."""
    base = "%s-%s" % (r["milestone"], os.path.basename(r["phase_dir"]))
    if r.get("subproject"):
        base = "%s-%s" % (r["subproject"], base)
    return base if repo is None else "%s-%s" % (repo, base)


def branch_holder(repo, branch):
    """The path of the worktree of `repo` that has `branch` checked out, wherever it is, else None."""
    r = subprocess.run(["git", "-C", repo, "worktree", "list", "--porcelain"], capture_output=True, text=True, encoding="utf-8", errors="replace")
    path = None
    for line in r.stdout.splitlines() if r.returncode == 0 else []:
        if line.startswith("worktree "):
            path = line[len("worktree "):]
        elif line == "branch refs/heads/" + branch:
            return os.path.realpath(path)
    return None


def part_repos(r, always=False):
    """What `apex session --json` prints as `part_repos`: one `{name, path, default_branch, worktree}` per part of the bound phase
    (its subphases in order, or the phase itself), the repository of `project.repos` the part works in and its phase worktree: the
    one that holds the phase branch, else where `apex worktree phase` would make it with git, `<repo>-<milestone>-<phase>` so two
    repositories of one phase never share a folder (the workspace itself, name null, at `<milestone>-<phase>`). A repository the plan
    names and `project.repos` lacks has a null path and worktree (`apex plan lint` refuses that plan). Null with no phase and with no
    `project.repos`, where nothing changes; `always` (the maker's) answers the workspace's own part then too."""
    main, phase = r["main_checkout"], r["phase_dir"]
    try:
        cfg = config.load(main, quiet=True)  # the workspace's own, not the nested repo's entry laid over it where the command runs
    except config.UnreadableFile:  # an apex.json that is no JSON must not stop `apex session`, as in state.summary
        return None
    # any other ConfigError (a wrong `project.repos` entry) stops the command, as it does from inside the nested repo: null would read as "no nested repos"
    repos = cfg["project"]["repos"]
    if not phase or not (repos or always):
        return None
    branch = phase_branch(r)

    def entry(name, path, default_branch):
        made = os.path.join(main, ".claude", "worktrees", worktree_name(r, name))
        return {"name": name, "path": path, "default_branch": default_branch, "worktree": branch_holder(path, branch) or made}

    out = []
    for part in r["subphases"] or [phase]:
        name = plan_form.part_repo(part, cfg)
        if name is None:
            out.append(entry(None, main, cfg["project"]["default_branch"]))
        elif name not in repos:
            out.append({"name": name, "path": None, "default_branch": None, "worktree": None})
        else:
            out.append(entry(name, os.path.normpath(os.path.join(main, repos[name]["path"])), repos[name].get("default_branch")))
    return out


def cmd_resolve(a):
    sid = state.session_id(a.session)
    bound = state.read_session(session=sid)
    r = state.resolve(session=sid)
    rest = state.left_behind(os.path.dirname(r["plan_root"]))  # said here alone, where a session begins, not by every command
    if rest:
        sys.stderr.write("%s: %s/ is used, but git still tracks %d file(s) in %s/: move them over\n" % (PROG, state.PLAN_DIR, rest, state.OLD_PLAN_DIR))
    if r["phase_dir"] and sid and not _bound_to(r, bound):  # the one open phase, found with nothing bound: bind it
        state.write_session(session=sid, subproject=r["subproject"], phase_dir=r["phase_dir"])
    if a.json:
        extra = state.summary(r)
        extra["part_repos"] = part_repos(r)
        # the stage the summary reports (the latest row across the phase and its subphases), so the bar and the chip's stage agree
        extra["progress"] = (stages.progress(extra["stage"] or stages.current(r["phase_dir"]), extra["part"], extra["parts"])
                             if r["phase_dir"] else None)
        _dump(dict(r, **extra))
    elif r["phase_dir"]:
        print("phase_dir: %s" % r["phase_dir"])
        print("subproject: %s" % (r["subproject"] or "root"))
        print("milestone: %s" % r["milestone"])
    if not r["phase_dir"]:
        sys.stderr.write("%s: %s\n" % (PROG, _unresolved(r)))
        return 1
    return 0


def cmd_list(a):
    _pull_default()
    root = state.plan_root()
    scope = state.scope_root(root, a.subproject)
    out = {"plan_root": str(root), "subproject": a.subproject, "subprojects": state.subprojects(root), "milestones": []}
    me = state.team_gate(None, "find")  # False in a project without `team`: nothing is marked there
    for m in state.milestones(scope):
        rows = []
        for p in state.phases(scope, m):
            stage = state.last_stage(p)
            rows.append({"name": p.name, "dir": str(p), "stage": stage, "open": stage not in state.CLOSED_STAGES,
                         "author": state.author(p), "subphases": [x.name for x in state.subphases(p)]})
            if me is not False:
                rows[-1]["yours"] = state.author(p) is not None and state.mine(p, me)
        out["milestones"].append({"name": m, "phases": rows})
    if a.json:
        _dump(out)
        return 0
    for m in out["milestones"]:
        for p in m["phases"]:
            print("%s/%s  %s  %s%s" % (m["name"], p["name"], p["stage"] or "-", "open" if p["open"] else "done",
                                         "  " + p["author"] + ("  (yours)" if p.get("yours") else "") if p["author"] else ""))
            for x in p["subphases"]:
                print("    %s" % x)
    return 0


def cmd_find(a):
    query = [w for w in a.query + [x for v in a.phase for x in v.split()] if w]
    found = state.find_phase(query, session=state.session_id(a.session))
    words = " ".join(query)
    if len(found) > 1:
        raise state.StateError("%r names %d folders: %s" % (words, len(found), ", ".join(str(p) for p in found)))
    if a.json:
        _dump({"query": words, "phase_dir": str(found[0]), "matches": [str(p) for p in found]})
    else:
        print(found[0])
    return 0


def cmd_use(a):
    if a.root:
        sub, phase = None, None
    elif a.subproject is not None:
        sub, phase = a.subproject, None
    else:
        phase = os.path.abspath(a.phase_dir)
        state._check_phase_dir(phase, "use")  # the state layer's own test of what a phase folder is
        sub = _subproject_of(phase)
    state.write_session(session=a.session, subproject=sub, phase_dir=phase, take=a.take)
    print("session %s: %s, phase %s" % (state.session_id(a.session), sub or "root", os.path.relpath(phase, os.path.dirname(str(state.plan_root()))) if phase else "none"))
    return 0


# ---- making and cancelling --------------------------------------------------------------------------------------

def _issue_key(text):
    if not state._ISSUE.match(text):
        raise argparse.ArgumentTypeError("%r is not an issue key (%s)" % (text, state.ISSUE_FORMS))
    return text


def cmd_new_phase(a):
    _pull_default()
    folder = state.new_phase(a.slug, subproject=a.subproject, milestone=a.milestone, session=a.session, issue=a.issue)
    print(folder)
    return 0


def cmd_new_heal(a):
    print(state.new_heal(a.slug, subproject=a.subproject, milestone=a.milestone, session=a.session))
    return 0


def cmd_new_subphase(a):
    print(state.new_subphase(a.phase_dir, a.slug))
    return 0


def cmd_new_milestone(a):
    root = state.plan_root()
    if not root.exists():
        raise state.StateError("%s does not exist: `apex phase new SLUG` makes it with its project.md" % root)
    print(state.new_milestone(state.scope_root(root, a.subproject), a.name))
    return 0


def cmd_cancel(a):
    state.cancel_phase(a.phase_dir)
    print("cancelled %s" % os.path.abspath(a.phase_dir))
    return 0


def cmd_audit(a):
    rows = state.audit_rows(a.dir, a.kind, a.last)
    out = ["\t".join(state.AUDIT_COLUMNS)] + ["\t".join(r.get(c, "") for c in state.AUDIT_COLUMNS) for r in rows]
    sys.stdout.write("\n".join(out) + "\n")
    return 0


DOCS = re.compile(r"(?!(.*/)?ui-walk/)((.*/)?[^/]*\.(md|tsv)|(.*/)?demo/.*\.html)\Z")  # a path under .apex/, with /; never a walk's run folder (app text)


def docs_files(main):
    """The documents `apex docs commit` commits in the checkout `main`, relative to it with /: the .md and .tsv files and the demo/
    pages under `.apex/`, no file whose name starts with a dot (plasma's ignore block un-ignores the same set: tests/test_framework_ignore_block.py)."""
    root = os.path.join(main, state.PLAN_DIR)
    return sorted(os.path.relpath(os.path.join(d, n), main).replace(os.sep, "/") for d, _, names in os.walk(root) for n in names
                  if not n.startswith(".") and DOCS.match(os.path.relpath(os.path.join(d, n), root).replace(os.sep, "/")))


def _ignored(main, paths):
    """The `paths` (relative to the main checkout) its rules ignore, as for an untracked file there. Once `.apex/` is a worktree its own
    `/.apex/` line in .git/info/exclude hides every path, so the rules are asked in a scratch git dir holding that file without the
    line, the main checkout's own `core.excludesFile` and the main checkout as work tree; `git add` inside `.apex/` never sees them."""
    exclude = state._git(main, "rev-parse", "--path-format=absolute", "--git-path", "info/exclude").stdout.strip()
    try:
        with open(exclude, encoding="utf-8", errors="replace") as f:
            kept = [l for l in f.read().splitlines() if l.strip() != "/%s/" % state.PLAN_DIR]
    except OSError:
        kept = []
    local = state._git(main, "config", "--local", "--type=path", "--get", "core.excludesFile").stdout.strip()
    with tempfile.TemporaryDirectory(prefix="apex-ignore-") as scratch:
        if subprocess.run(["git", "init", "-q", scratch], capture_output=True).returncode:
            raise state.StateError("git init failed in a scratch folder: the ignore rules of %s could not be asked" % main)
        os.makedirs(os.path.join(scratch, ".git", "info"), exist_ok=True)
        with open(os.path.join(scratch, ".git", "info", "exclude"), "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(kept) + "\n")
        cfg = ["-c", "core.excludesFile=" + local] if local else []
        r = subprocess.run(["git", "--git-dir", os.path.join(scratch, ".git"), "--work-tree", main] + cfg + ["check-ignore", "--no-index", "-z", "--stdin"],
                           cwd=main, input="\0".join(paths), capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode not in (0, 1):
        raise state.StateError("git check-ignore failed: %s" % r.stderr.strip())
    return {p for p in r.stdout.split("\0") if p}


def _publishable(main, repo, strip, files):
    """Which of `files` (relative to `repo`, whose paths lie under `strip` in the main checkout) `apex docs commit` stages, the same on
    both paths: a document git already tracks in `repo` always (an ignore rule that arrived later must not strand its edits), an untracked
    one only when the main checkout's rules do not ignore it, quietly."""
    tracked = set(state._git(repo, "ls-files", "-z").stdout.split("\0"))
    new = [f for f in files if f not in tracked]
    ignored = _ignored(main, [state.PLAN_DIR + "/" + f if strip else f for f in new]) if new else set()
    return [f for f in files if f in tracked or (state.PLAN_DIR + "/" + f if strip else f) not in ignored]


def _under(paths, files, root, strip):
    """The `files` (relative to git's checkout, `strip` being what their paths there lack of `.apex/`) that `paths`, files or folders as typed, name or hold.
    Compared as text, so a deleted document is found too."""
    key = lambda p: os.path.normcase(os.path.realpath(p)) + os.sep  # noqa: E731
    top, kept = key(root), set()
    for p in paths:
        if not key(p).startswith(top):
            raise state.StateError("%s is outside %s: name files or folders in it" % (p, root))
        found = {f for f in files if key(os.path.join(root, (strip + f)[len(state.PLAN_DIR) + 1:])).startswith(key(p))}
        if not found:
            raise state.StateError("%s matches no document of %s that git tracks or may add" % (p, root))
        kept |= found
    return sorted(kept)


INDEX_WAIT_S = 5  # for another git to end; `git status` holds the lock for an instant


def _while_busy(do):
    """`do()`, again while another process has the index, for INDEX_WAIT_S at most (Windows says PermissionError for a file that is open)."""
    end = time.monotonic() + INDEX_WAIT_S
    while True:
        try:
            return do()
        except (FileExistsError, PermissionError):
            if time.monotonic() > end:
                raise
            time.sleep(0.1)


def _commit(repo, files, message):
    """Commit `files` as they are on disk; False when they are as in HEAD. It works on a copy of the index, so a commit git refuses (a hook)
    leaves the checkout's own index, with what other sessions staged, as it was; `--only` keeps what they staged out of the commit.
    The checkout's index is locked from before the copy until the copy takes its place, as git does for its own commits: a commit made
    in between, from an index without these files, would take them back out of HEAD. So once HEAD moved the index is finished, and only
    then does a `git commit` that failed or was interrupted raise: HEAD may hold this commit (a second run then finds nothing to commit) or another session's."""
    def git(*args, stdin=None, env=None):
        return subprocess.run(["git", "-C", repo] + list(args), input=stdin, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")

    def named(names):  # each as it is: `[id].html` is a pattern to git. Not `--literal-pathspecs`, which reaches the hooks and makes their own patterns match nothing
        return "\0".join(":(literal)" + n for n in names)

    listed, stdin = ("--pathspec-from-file=-", "--pathspec-file-nul"), named(files)
    index = state._git(repo, "rev-parse", "--path-format=absolute", "--git-path", "index").stdout.strip()
    lock = index + ".lock"
    repair = "delete %s when no git runs here, then run `apex docs commit` before any other commit in this checkout" % lock
    try:
        os.close(_while_busy(lambda: os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)))
    except OSError as e:
        raise state.StateError("nothing was committed, the index is locked (%s): run this again; if it stays locked, %s" % (e.strerror, repair))
    release, failed = True, None
    try:
        with tempfile.TemporaryDirectory(prefix="apex-index-") as scratch:
            env = dict(os.environ, GIT_INDEX_FILE=os.path.join(scratch, "index"))
            if os.path.exists(index):
                shutil.copy2(index, env["GIT_INDEX_FILE"])  # with its time: git reads a file changed after it again
            r = git("add", *listed, stdin=stdin, env=env)
            if r.returncode:
                raise state.StateError("git add failed: %s" % r.stderr.strip())
            r = git("diff", "--cached", "--name-only", "--no-renames", "-z", env=env)
            if r.returncode:
                raise state.StateError("git diff failed: %s" % r.stderr.strip())
            changed = sorted(set(files) & set(r.stdout.split("\0")))  # not one staged and then removed, in neither HEAD nor the index: git refuses its path
            if changed:
                head = ("rev-parse", "--quiet", "--verify", "HEAD")
                before = git(*head).stdout
                try:
                    r = git("commit", "-q", "-m", message, "--only", *listed, stdin=named(changed), env=env)
                    if r.returncode:
                        failed = state.StateError("git commit failed: %s" % (r.stderr.strip() or r.stdout.strip()))
                except KeyboardInterrupt as e:
                    failed = e
                if failed and git(*head).stdout == before:
                    raise failed
            release = False  # HEAD may hold the files: if the index cannot take them, the lock stays and stops the commit that would undo them
            r = git("reset", "-q", *listed, stdin=stdin, env=env)  # from HEAD: a hook may have changed what was committed
            if r.returncode:
                raise state.StateError("the documents are in HEAD, but the index could not take them (%s): %s" % (r.stderr.strip(), repair))
            try:
                shutil.copy2(env["GIT_INDEX_FILE"], lock)
                _while_busy(lambda: os.replace(lock, index))
            except OSError as e:
                raise state.StateError("the documents are in HEAD, but the index could not take them (%s): %s" % (e.strerror, repair))
    finally:
        if release:
            os.remove(lock)
    if failed:
        raise failed
    return bool(changed)


def cmd_commit_docs(a):
    """The documents of `.apex/` (its .md and .tsv files and demo/ pages, no file whose name starts with a dot) committed with git alone,
    so it runs from any shell: a log, a capture or any other file stays out, a tracked one included. With PATHs, only what lies under them
    (several sessions share the checkout). In the main checkout; in a clone set
    up on `apex-docs` (project.docs_branch) in `.apex/` itself, a worktree of that branch, from a main checkout on any branch."""
    main = config.main_checkout()
    state.check_moved(main)
    team = config.team(main)
    default = _default_branch(main) if team else None
    if team:
        try:
            line = docs_branch.disagreement(main, default)
        except docs_branch.FetchError:
            line = None  # committed as today: _publish reports the fetch
        if line:
            raise state.StateError(line)  # before any commit: a refused publish leaves nothing behind
    on_docs = config.docs_branch(main) and docs_branch.set_up(main)
    root = os.path.join(main, state.PLAN_DIR)
    if not on_docs and state._git(main, "check-ignore", "-q", state.PLAN_DIR + "/project.md").returncode == 0:
        raise state.StateError("%s/ is ignored in %s (its history lives on the data side): commit it the way the project's "
                               "instructions say" % (state.PLAN_DIR, main))
    if team and not on_docs:
        here = state._git(main, "branch", "--show-current").stdout.strip()
        if here != default:
            raise state.StateError("the main checkout is on %s, not %s: documents are committed on %s only; run `git switch %s` "
                                   "(commit or stash that branch's work first), then run this again" % (here or "a detached HEAD", default, default, default))
    repo, strip = (root, state.PLAN_DIR + "/") if on_docs else (main, "")  # the checkout git runs in, and the prefix of its paths
    files = [f[len(strip):] for f in docs_files(main)]
    files = _publishable(main, repo, strip, files)
    # a tracked document deleted on disk (a removed phase) is committed too, or it stays a dirty file the rebase refuses
    gone = state._git(repo, "ls-files", "--deleted", "-z", "--", *([] if on_docs else [state.PLAN_DIR])).stdout.split("\0")
    files = sorted(set(files) | {f for f in gone if f and not os.path.basename(f).startswith(".") and DOCS.match(f[len(state.PLAN_DIR) + 1:] if not on_docs else f)})
    if a.paths:
        files = _under(a.paths, files, root, strip)
    if files and _commit(repo, files, a.message):
        print("committed %s" % state._git(repo, "rev-parse", "--short", "HEAD").stdout.strip())
    else:
        print("nothing to commit in %s" % root)
    if team:
        _publish(main, default)
    return 0


PUSH_TRIES = 3  # the push, then up to two more after a fetch and a rebase


def _default_branch(main):
    name = config.load(main, quiet=True)["project"].get("default_branch")
    if not name:
        r = state._git(main, "symbolic-ref", "--short", "-q", "refs/remotes/origin/HEAD")
        name = r.stdout.strip().split("/", 1)[-1] if r.returncode == 0 else ""
    if not name:
        raise state.StateError("the default branch is not known: set project.default_branch in .claude/apex.json")
    return name


def _pull_default():
    """Team project: fetch origin and fast-forward where the documents are kept (the default branch of the main checkout, or `.apex/`
    when it is a worktree of `apex-docs`), so what teammates pushed is on disk before a phase is listed or a number is checked. Never
    changes a working file except by the fast-forward; whatever stops it (another branch, a local commit, a change git will not
    fast-forward over, origin unreachable, the setting and origin disagreeing) leaves the checkout as it is and prints one line on
    stderr with the command to run, and the command goes on with what is on disk."""
    main = config.main_checkout()
    if not config.team(main):
        return
    if state._git(main, "remote", "get-url", "origin").returncode:
        return  # no origin: nothing to pull from
    try:
        default = _default_branch(main)
    except (state.StateError, config.ConfigError) as e:
        return sys.stderr.write("%s: not pulled: %s\n" % (PROG, e))
    on_docs = config.docs_branch(main) and docs_branch.set_up(main)
    here = state._git(main, "branch", "--show-current").stdout.strip()
    if here != default and not on_docs:
        return sys.stderr.write("%s: not pulled: the main checkout is on %s, not %s: run `git switch %s`\n"
                                % (PROG, here or "a detached HEAD", default, default))
    try:
        line = docs_branch.disagreement(main, default)
    except docs_branch.FetchError as e:
        return sys.stderr.write("%s: not pulled: fetch from origin failed (%s): run `git pull` when it is reachable\n" % (PROG, e))
    if line:
        return sys.stderr.write("%s: %s\n" % (PROG, line))
    repo, branch = (os.path.join(main, state.PLAN_DIR), docs_branch.BRANCH) if on_docs else (main, default)
    up = "refs/remotes/origin/" + branch
    if state._git(repo, "rev-list", "--count", "%s..HEAD" % up).stdout.strip() != "0":
        return sys.stderr.write("%s: not pulled: %s has a commit that is not on origin/%s: run `%s`\n"
                                % (PROG, branch, branch, "apex docs commit" if on_docs else "git pull"))
    n = state._git(repo, "rev-list", "--count", "HEAD..%s" % up).stdout.strip()
    if n == "0":
        return
    rc, line = docs_branch.remote(repo, "merge", "--ff-only", "-q", up)
    if rc:
        return sys.stderr.write("%s: not pulled: git will not fast-forward over the local changes (%s): run `git pull`%s\n"
                                % (PROG, line, " in .apex/" if on_docs else ""))
    sys.stderr.write("%s: pulled %s commit(s) from origin/%s\n" % (PROG, n, branch))


def _publish(main, default):
    """Team project: the documents reach origin, by a push that never forces, after a rebase only when origin is ahead or a merge is to be
    flattened. On the default branch (part 2): documents
    only, a commit outside `.apex/` is not for this push, so it stops the command with the path. In a clone set up on `apex-docs`: from
    `.apex/`, whatever branch the main checkout is on, with a lease on the tip it rebased on so an `apex-docs` origin no longer has is
    never recreated. Where origin keeps the documents is read again on each try, after its fetch."""
    def read(cwd, *args):
        """What git printed. One that fails (no `origin/<branch>` here: a clone of another single branch) stops the push: no output would read as nothing to refuse."""
        r = state._git(cwd, *args)
        if r.returncode:
            raise state.StateError("git %s failed, so nothing was pushed: %s" % (args[0], (r.stderr.strip().splitlines() or ["exit %d" % r.returncode])[0]))
        return r.stdout

    on_docs = config.docs_branch(main)
    own = state.PLAN_DIR + "/"
    repo, branch = (os.path.join(main, state.PLAN_DIR), docs_branch.BRANCH) if on_docs else (main, default)
    for attempt in range(PUSH_TRIES):
        try:
            line = docs_branch.disagreement(main, default)
        except docs_branch.FetchError as e:
            raise state.StateError("fetch from origin failed, so nothing was pushed: %s" % e)
        if line:
            raise state.StateError("%s (nothing was pushed)" % line)
        up = "refs/remotes/origin/" + branch
        if not on_docs:
            # every commit about to be pushed, not their net tree: a file one commit adds and the next removes would be published
            # A merge is not pushed: the rebase below flattens it (--no-rebase-merges, whatever rebase.rebaseMerges says), so only the
            # non-merge commits are judged, one git call each, with NUL-separated names that cannot be mistaken for anything else.
            for c in read(main, "rev-list", "--no-merges", up + "..HEAD").split():
                names = read(main, "diff-tree", "--root", "-r", "--no-renames", "--name-only", "-z", "--no-commit-id", c)
                for l in names.split("\0"):
                    if l and not l.startswith(own):
                        raise state.StateError("%s is changed by commit %s on the local %s outside %s: only documents are pushed from here, so nothing was pushed"
                                               % (l, c[:7], default, own))
        tip = read(repo, "rev-parse", up).strip()
        # nothing of origin's to take and no merge to flatten: the push needs no rebase, and so no clean tree
        if any(read(repo, "rev-list", "-n", "1", *revs).strip() for revs in (["HEAD.." + up], ["--merges", up + "..HEAD"])):
            dirty = read(repo, "status", "--porcelain", "--untracked-files=no").splitlines()
            if dirty:  # the rebase would refuse it without its name
                raise state.StateError("%s is changed and not committed, and the push needs a rebase, which needs it committed: it may be another session's "
                                       "work, so leave it to that session and run this again after it commits (your documents are committed here, not pushed)"
                                       % dirty[0][3:])
            rc, line = docs_branch.remote(repo, "rebase", "--no-rebase-merges", up)
            if rc:
                docs_branch.remote(repo, "rebase", "--abort")
                raise state.StateError("the rebase onto origin/%s stopped, nothing was pushed (the checkout is as it was): %s" % (branch, line))
        lease = ["--force-with-lease=refs/heads/%s:%s" % (branch, tip)] if on_docs else []
        rc, line = docs_branch.remote(repo, "push", "-q", *lease, "origin", "HEAD:refs/heads/" + branch)
        if rc == 0:
            return
        if attempt == PUSH_TRIES - 1:
            raise state.StateError("origin refused the push after %d tries: %s" % (PUSH_TRIES, line))


def parser():
    p = _Parser(prog=PROG, description=__doc__.strip().splitlines()[0])
    sub = p.add_subparsers(dest="cmd", required=True, metavar="subcommand")

    def add(name, fn, help_):
        sp = sub.add_parser(name, help=help_, description=help_, prog="apex " + routes.shown("state", [name]))
        sp.set_defaults(fn=fn)
        return sp

    sp = add("resolve", cmd_resolve, "where the session is: its phase, binding it when exactly one phase is open")
    sp.add_argument("--json", action="store_true")
    sp.add_argument("--session")
    sp = add("list", cmd_list, "the milestones and phases of a scope, with each phase's stage")
    sp.add_argument("--json", action="store_true")
    sp.add_argument("--subproject")
    sp = add("find", cmd_find, "the folder of a phase or part by its number, as in v1 --phase 8.1")
    sp.add_argument("query", nargs="*", metavar="QUERY")
    sp.add_argument("--phase", action="append", default=[], metavar="N")
    sp.add_argument("--json", action="store_true")
    sp.add_argument("--session")
    sp = add("use", cmd_use, "bind the session to a phase folder, a subproject or the root")
    g = sp.add_mutually_exclusive_group(required=True)
    g.add_argument("phase_dir", nargs="?")
    g.add_argument("--subproject")
    g.add_argument("--root", action="store_true")
    sp.add_argument("--take", action="store_true", help="bind another person's phase and make it yours")
    sp.add_argument("--session")
    sp = add("new-phase", cmd_new_phase, "make the next phase folder and bind the session to it")
    sp.add_argument("slug")
    sp.add_argument("--issue", type=_issue_key, metavar="KEY", help="the issue (%s) whose number the phase takes; required in a team project" % state.ISSUE_FORMS)
    sp.add_argument("--subproject")
    sp.add_argument("--milestone")
    sp.add_argument("--session")
    sp = add("new-heal", cmd_new_heal, "make the next heal folder of the current milestone")
    sp.add_argument("slug")
    sp.add_argument("--subproject")
    sp.add_argument("--milestone")
    sp.add_argument("--session")
    sp = add("new-subphase", cmd_new_subphase, "make the next subphase folder of a phase")
    sp.add_argument("phase_dir")
    sp.add_argument("slug")
    sp = add("new-milestone", cmd_new_milestone, "make the next milestone (or vN, vN.M) of a scope")
    sp.add_argument("name", nargs="?", metavar="vN|vN.M")
    sp.add_argument("--subproject")
    sp = add("cancel", cmd_cancel, "delete a phase whose discuss was cancelled, and nothing else")
    sp.add_argument("phase_dir")
    sp = add("audit", cmd_audit, "the rows of a folder's audit log, as TSV under its header")
    sp.add_argument("dir")
    sp.add_argument("--kind", choices=state.AUDIT_KINDS)
    sp.add_argument("--last", type=int, default=0, metavar="N", help="only the last N rows (0: all)")
    sp = add("commit-docs", cmd_commit_docs, "commit the .md and .tsv files and the demo/ pages of .apex/ in the main checkout")
    sp.add_argument("-m", dest="message", required=True, metavar="MESSAGE")
    sp.add_argument("paths", nargs="*", metavar="PATH", help="only the documents, deleted ones included, under these files or folders of .apex/")
    return p


def main(argv):
    global PROG
    PROG = "apex " + routes.shown("state", argv)
    try:
        a = parser().parse_args(argv)
    except SystemExit as e:  # a usage error (exit 2) or --help (exit 0)
        return e.code or 0
    try:
        return a.fn(a)
    except state.StateError as e:
        sys.stderr.write("%s: %s\n" % (PROG, str(e).replace("\n", " ")))
        return 1
    except config.ConfigError as e:
        sys.stderr.write("%s: %s\n" % (PROG, str(e).replace("\n", " ")))
        return 2
