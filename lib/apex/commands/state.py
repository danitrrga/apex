"""Make, find, bind, record in and check the project's `.apex/` state: apex session|phase|heal|subphase|milestone <verb> [args] (`apex --help` lists them).

A thin layer over lib/apex/state.py, which holds every rule: this file parses the arguments, calls it, and prints. The
commands are `session` and `session attach`, `phase list|new|find|remove`, `heal new`, `subphase new`, `milestone new`, `audit` (a
folder's audit rows) and `docs commit` (the documents of `.apex/`, committed with git alone, so a skill needs no POSIX pipeline). Exit 0 when it is done, 1 when the state layer refuses or the phase cannot be resolved (one line on stderr, `resolve` also lists the open
phases), 2 when it cannot run: outside a git repository, a usage error, an unusable configuration. Never a traceback.
"""
import argparse
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile

from apex import config, docs_branch, plan_form, routes, state

PROG = "apex state"  # main() sets it to the name the command ran under (`apex phase new`), for the messages


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        sys.stderr.write("%s: %s (%s --help)\n" % (self.prog, message.replace("\n", " "), self.prog))
        sys.exit(2)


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

    def entry(name, path, named):
        made = os.path.join(main, ".claude", "worktrees", worktree_name(r, name))
        return {"name": name, "path": path, "default_branch": config.default_branch(path, named), "worktree": branch_holder(path, branch) or made}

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
            stage, author = state.last_stage(p), state.author(p)
            rows.append({"name": p.name, "dir": str(p), "stage": stage, "open": stage not in state.CLOSED_STAGES,
                         "author": author, "subphases": [x.name for x in state.subphases(p)]})
            if me is not False:
                rows[-1]["yours"] = author is not None and state.mine(p, me)
        out["milestones"].append({"name": m, "phases": rows,
                                  "heals": [{"name": h.name, "dir": str(h), "open": state.heal_open(h)} for h in state.heals(scope, m)]})
    if a.json:
        _dump(out)
        return 0
    for m in out["milestones"]:
        for p in m["phases"]:
            print("%s/%s  %s  %s%s" % (m["name"], p["name"], p["stage"] or "-", "open" if p["open"] else "done",
                                         "  " + p["author"] + ("  (yours)" if p.get("yours") else "") if p["author"] else ""))
            for x in p["subphases"]:
                print("    %s" % x)
        for h in m["heals"]:
            print("%s/heal/%s  %s" % (m["name"], h["name"], "open" if h["open"] else "closed"))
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
        sub = state.subproject_of(phase)
    state.write_session(session=a.session, subproject=sub, phase_dir=phase, take=a.take)
    print("session %s: %s, phase %s" % (state.session_id(a.session), sub or "root", os.path.relpath(phase, os.path.dirname(str(state.plan_root()))) if phase else "none"))
    return 0


# ---- making and cancelling --------------------------------------------------------------------------------------

def _issue_key(text):
    if not state._ISSUE.match(text):
        raise argparse.ArgumentTypeError("%r is not an issue key (%s)" % (text, state.ISSUE_FORMS))
    return text


def cmd_new_phase(a):
    _pull_default(makes=True)
    folder = state.new_phase(a.slug, subproject=a.subproject, milestone=a.milestone, session=a.session, issue=a.issue)
    print(folder)
    return 0


def cmd_new_heal(a):
    _pull_default(makes=True)
    print(state.new_heal(a.slug, subproject=a.subproject, milestone=a.milestone, session=a.session))
    return 0


def cmd_new_subphase(a):
    print(state.new_subphase(a.phase_dir, a.slug))
    return 0


def cmd_new_milestone(a):
    _pull_default(makes=True)
    print(state.new_milestone(state.scope_root(state.plan_root(), a.subproject), a.name))
    return 0


def cmd_cancel(a):
    state.cancel_phase(a.phase_dir)
    print("deleted %s" % os.path.abspath(a.phase_dir))
    return 0


def cmd_audit(a):
    rows = state.audit_rows(a.dir, a.kind, a.last)
    out = ["\t".join(state.AUDIT_COLUMNS)] + ["\t".join(r.get(c, "") for c in state.AUDIT_COLUMNS) for r in rows]
    sys.stdout.write("\n".join(out) + "\n")
    return 0


# A path under .apex/, with /; never a walk's run folder (app text). A board/ folder holds a phase's design boards: drawings and
# pictures. One inside demo/ or research/ does not: those hold an agent's screenshots of the app.
DOCS = re.compile(r"(?!(.*/)?ui-walk/)((.*/)?[^/]*\.(md|tsv)|(.*/)?demo/.*\.html|(?!(.*/)?(demo|research)/)(.*/)?board/.*\.(excalidraw|svg|png|jpg))\Z")


def docs_files(main):
    """The documents `apex docs commit` commits in the checkout `main`, relative to it with /: the .md and .tsv files, the demo/
    pages and the board/ drawings and pictures under `.apex/`, no file whose name starts with a dot. plasma's ignore block un-ignores
    all but the board/ files (tests/test_framework_ignore_block.py), so a project's own rule keeps a picture local."""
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
    """What `apex docs commit` saves of `files` (relative to `repo`, whose paths lie under `strip` in the main checkout) and, in the documents
    worktree (`strip` set), of every file the branch's commit holds, whatever its name. The rule, the same on both paths: a save takes each
    of them as the disk has it, a missing one as deleted, except that a file on the disk that HEAD and the index do not both hold stays as
    it is when the main checkout's rules ignore it. HEAD says what is the branch's: what is only staged is not."""
    tracked = set(state._git(repo, "ls-tree", "-r", "--name-only", "-z", "HEAD").stdout.split("\0")) - {""}
    indexed = set(state._git(repo, "ls-files", "-z").stdout.split("\0"))
    name = lambda f: state.PLAN_DIR + "/" + f if strip else f  # noqa: E731
    files = set(files) | (tracked if strip else set())
    ask = [name(f) for f in files if (f not in tracked or f not in indexed) and os.path.lexists(os.path.join(repo, f))]
    ignored = _ignored(main, ask) if ask else set()
    return sorted(f for f in files if name(f) not in ignored)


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


def _commit(repo, files, message, options=()):
    """Commit `files` as they are on disk; False when they are as in HEAD. `--only` keeps what other sessions staged out of the commit. Only
    a new file is staged first, and taken out again when git refuses the commit (a hook), so the index is then as it was. `options` are git's own."""
    def git(*args, stdin=None, env=None):
        r = subprocess.run(["git", "-C", repo, *options, *args], input=stdin, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
        if r.returncode:
            raise state.StateError("git %s failed: %s" % (args[0], r.stderr.strip() or r.stdout.strip()))
        return r.stdout

    def named(names, *args):  # each as it is: `[id].html` is a pattern to git. Not `--literal-pathspecs`, which reaches the hooks and makes their own patterns match nothing
        git(*args, "--pathspec-from-file=-", "--pathspec-file-nul", stdin="\0".join(":(literal)" + n for n in names))

    # The disk against HEAD, in an index of its own: what another session staged says nothing about either
    with tempfile.TemporaryDirectory(prefix="apex-index-") as scratch:
        env = dict(os.environ, GIT_INDEX_FILE=os.path.join(scratch, "index"))
        if state._git(repo, "rev-parse", "--quiet", "--verify", "HEAD").returncode == 0:
            git("read-tree", "HEAD", env=env)
        git("update-index", "--add", "--remove", "-z", "--stdin", stdin="".join(f + "\0" for f in files), env=env)
        fields = git("diff", "--cached", "--name-status", "--no-renames", "-z", env=env).split("\0")
    changed = dict(zip(fields[1::2], fields[::2]))  # {path: A, M or D}
    if not changed:
        return False
    tracked = set(git("ls-files", "-z").split("\0"))
    new = [f for f in changed if changed[f] == "A" and f not in tracked]
    if new:
        named(new, "add")
    try:
        named(changed, "commit", "-q", "-m", message, "--only")
    except state.StateError:
        if new:
            named(new, "reset", "-q")
        raise
    return True


def cmd_commit_docs(a):
    """The documents of `.apex/` (its .md and .tsv files, demo/ pages and board/ files, no file whose name starts with a dot) committed with git alone,
    so it runs from any shell: a log, a capture or any other file stays out, unless the documents branch tracks it already. With PATHs, only what lies under them
    (several sessions share the checkout). In the main checkout; in a clone set
    up on `apex-docs` (project.docs_branch) in `.apex/` itself, a worktree of that branch, from a main checkout on any branch."""
    main = config.main_checkout()
    shared = config.docs_shared(main)
    default = _default_branch(main) if shared else None
    asked = False  # origin has answered, so the first push does not ask again
    if shared:
        try:
            line = docs_branch.disagreement(main, default)
            asked = True
        except docs_branch.FetchError:
            line = None  # committed as today: _publish reports the fetch
        if line:
            raise state.StateError(line)  # before any commit: a refused publish leaves nothing behind
    on_docs = config.docs_branch(main)  # set up too, or `disagreement` has said so above
    root = os.path.join(main, state.PLAN_DIR)
    if not on_docs and state._git(main, "check-ignore", "-q", state.PLAN_DIR + "/project.md").returncode == 0:
        raise state.StateError("%s/ is ignored in %s (its history lives on the data side): commit it the way the project's "
                               "instructions say" % (state.PLAN_DIR, main))
    if shared and not on_docs:
        if default in ((config.load(main, quiet=True)["project"].get("production") or {}).get("branches") or []):
            raise state.StateError("%s is a production branch (project.production.branches), so no documents are pushed to it: %s" % (default, docs_branch.WAY_OUT))
        here = state._git(main, "branch", "--show-current").stdout.strip()
        if here != default:
            raise state.StateError("the main checkout is on %s, not %s: documents are committed on %s only; run `git switch %s` "
                                   "(commit or stash that branch's work first), then run this again" % (here or "a detached HEAD", default, default, default))
    repo, strip = (root, state.PLAN_DIR + "/") if on_docs else (main, "")  # the checkout git runs in, and the prefix of its paths
    files = [f[len(strip):] for f in docs_files(main)]
    files = _publishable(main, repo, strip, files)
    if not on_docs:  # a tracked document deleted on disk (a removed phase) is committed too, or it stays a dirty file the rebase refuses
        # HEAD against the disk: `ls-files --deleted` misses what `git rm` already took out of the index; a D that is on the disk is `--cached`
        gone = state._git(repo, "diff-index", "--name-only", "--diff-filter=D", "-z", "HEAD", "--", state.PLAN_DIR).stdout.split("\0")
        files = sorted(set(files) | {f for f in gone if f and not os.path.lexists(os.path.join(repo, f)) and not os.path.basename(f).startswith(".") and DOCS.match(f[len(state.PLAN_DIR) + 1:])})
    if a.paths:
        files = _under(a.paths, files, root, strip)
    if files and _commit(repo, files, a.message, docs_branch.main_hooks(main, repo)):
        print("committed %s" % state._git(repo, "rev-parse", "--short", "HEAD").stdout.strip())
    else:
        print("nothing to commit in %s" % root)
    if shared:
        _publish(main, default, asked)
    return 0


PUSH_TRIES = 3  # the push, then up to two more after a fetch and a rebase


def _default_branch(main):
    name = config.default_branch(main, config.load(main, quiet=True)["project"].get("default_branch"))
    if not name:
        raise state.StateError("the default branch is not known: set project.default_branch in .claude/apex.json")
    return name


def _pull_default(makes=False):
    """Shared documents (`config.docs_shared`): fetch origin and fast-forward where they are kept (the default branch of the main
    checkout, or `.apex/` when it is a worktree of `apex-docs`), so what others pushed is on disk before a phase is listed, a number
    is checked or a missing `.apex/` is made. Never changes a working file except by the fast-forward; whatever stops it (another
    branch, a local commit, a change git will not fast-forward over, origin unreachable, the setting and origin disagreeing) leaves the
    checkout as it is and prints one line on stderr with the command to run, and the command goes on with what is on disk. A command that
    `makes` something stops with that line instead when the setting, the clone and origin disagree, or when there is no `.apex/` and
    origin may hold one: what it made would stand in the way of the command the line names."""
    main = config.main_checkout()
    if not config.docs_shared(main):
        return
    if state._git(main, "remote", "get-url", "origin").returncode:
        return  # no origin: nothing to pull from
    default = None
    try:
        try:
            default = _default_branch(main)
        except (state.StateError, config.ConfigError) as e:
            raise state.StateError("not pulled: %s" % e)
        _pull(main, default)
    except state.StateError as e:
        if makes and (isinstance(e, docs_branch.Disagreement) or not state.plan_root().exists() and docs_branch.may_hold_documents(main, default)):
            raise
        sys.stderr.write("%s: %s\n" % (PROG, e))


def _pull(main, default):
    """The fetch and the fast-forward of `_pull_default`; what stops them is a StateError holding the line."""
    on_docs = config.docs_branch(main)
    try:
        line = docs_branch.disagreement(main, default)
    except docs_branch.FetchError as e:
        raise state.StateError("not pulled: fetch from origin failed (%s): run `git pull` when it is reachable" % e)
    if line:
        raise docs_branch.Disagreement(line)
    here = state._git(main, "branch", "--show-current").stdout.strip()
    if here != default and not on_docs:
        raise state.StateError("not pulled: the main checkout is on %s, not %s: run `git switch %s`" % (here or "a detached HEAD", default, default))
    repo, branch = (os.path.join(main, state.PLAN_DIR), docs_branch.BRANCH) if on_docs else (main, default)
    up = "refs/remotes/origin/" + branch
    if state._git(repo, "rev-list", "--count", "%s..HEAD" % up).stdout.strip() != "0":
        raise state.StateError("not pulled: %s has a commit that is not on origin/%s: run `%s`"
                               % (branch, branch, "apex docs commit" if on_docs else "git pull"))
    n = state._git(repo, "rev-list", "--count", "HEAD..%s" % up).stdout.strip()
    if n == "0":
        return
    rc, line = docs_branch.remote(repo, "merge", "--ff-only", "-q", up)
    if rc:
        raise state.StateError("not pulled: git will not fast-forward over the local changes (%s): run `git pull`%s"
                               % (line, " in .apex/" if on_docs else ""))
    sys.stderr.write("%s: pulled %s commit(s) from origin/%s\n" % (PROG, n, branch))


def _publish(main, default, asked):
    """Shared documents: they reach origin, by a push that never forces, after a rebase only when origin is ahead or a merge is to be
    flattened. On the default branch (part 2): documents
    only, a commit outside `.apex/` is not for this push, so it stops the command with the path. In a clone set up on `apex-docs`: from
    `.apex/`, whatever branch the main checkout is on, with a lease on the tip it rebased on so an `apex-docs` origin no longer has is
    never recreated. Where origin keeps the documents is read again on each try, after its fetch; on the first only when the caller has not
    `asked` and been answered."""
    def read(cwd, *args):
        """What git printed. One that fails stops the push: no output would read as nothing to refuse."""
        r = state._git(cwd, *args)
        if r.returncode:
            raise state.StateError("git %s failed, so nothing was pushed: %s" % (args[0], (r.stderr.strip().splitlines() or ["exit %d" % r.returncode])[0]))
        return r.stdout

    on_docs = config.docs_branch(main)
    own = state.PLAN_DIR + "/"
    repo, branch = (os.path.join(main, state.PLAN_DIR), docs_branch.BRANCH) if on_docs else (main, default)
    for attempt in range(PUSH_TRIES):
        if attempt or not asked:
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
        try:
            rc, line = docs_branch.remote(repo, "push", "-q", *lease, "origin", "HEAD:refs/heads/" + branch, options=docs_branch.main_hooks(main, repo))
        except docs_branch.HookRefused as e:
            here = "git -C %s" % shlex.quote(repo.replace(os.sep, "/"))
            raise state.StateError("%s. The documents are committed here: correct them and run this again. When the hook reads every commit, the "
                                   "earlier ones keep the refused text: take them back first with `%s reset -q $(%s merge-base HEAD origin/%s)` "
                                   "(the files stay as they are)" % (e, here, here, branch))
        if rc == 0:
            return
        if attempt == PUSH_TRIES - 1:
            protected = not on_docs and "[remote rejected]" in line and config.load(main, quiet=True)["project"].get("default_branch_protected") is True
            raise state.StateError("origin refused the push after %d tries: %s%s" % (PUSH_TRIES, line, "; " + docs_branch.WAY_OUT if protected else ""))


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
    sp = add("list", cmd_list, "the milestones, phases and heals of a scope, with each phase's stage and whether a heal is open")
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
    sp = add("commit-docs", cmd_commit_docs, "commit the .md and .tsv files, the demo/ pages and the board/ files of .apex/ in the main checkout, and every file the documents branch tracks")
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
