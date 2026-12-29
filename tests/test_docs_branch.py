#!/usr/bin/env python3
"""`apex docs branch`: setting a clone up to keep `.apex/` on origin's `apex-docs` branch, and the agent guide's two procedures for a live
team that moves its documents. Toy worlds only: a bare remote in a temp folder, clones of it, each clone running the real `bin/apex`.

Seen red first, before `apex docs branch` existed (the first FAIL lines):
  FAIL: A: docs branch: exit code: got 2, want 0   (`apex docs: unknown verb: branch`)
Controls, each seen against a deliberately wrong version of the command:
  - origin's documents written with no per-file check: FAIL: B's other project.md refused: exit code: got 0, want 1 (B's copy overwritten)
  - a rerun that unregisters with `git worktree remove --force .apex`: FAIL: stop after repair: own.md byte-identical after the rerun: file missing
  - a rerun that does not start with `git worktree prune`: FAIL: stop between add and repair: rerun: exit code: got 128, want 0
    (`fatal: 'apex-docs' is already used by worktree at '.apex-new'`)
  - `worktree add -B` with no check of the local branch: FAIL: local apex-docs commit refused: exit code: got 0, want 1
  - an off rebuild with no `git worktree unlock`: FAIL: off rebuild: git worktree list still lists .apex (a locked worktree survives
    `git worktree prune`, git 2.56.1)
  - no held-open probe: FAIL: held-open file refused, nothing changed: `error: unable to unlink old '.apex/...'` and .git/info/exclude
    holds /.apex/
  - a probe of files only: FAIL: working directory inside .apex/ refused: exit code: got 0, want 1
"""
import http.server
import json
import os
import re
import shutil
import subprocess
import sys
import threading

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lib"))
import helpers  # noqa: E402
from apex import state, sysutil  # noqa: E402
from apex.core import verify as core_verify  # noqa: E402

s = helpers.Suite()
A, B = "a@example.test", "b@example.test"
WINDOWS = os.name == "nt"
README = os.path.join(helpers.ROOT, "docs", "agent-guide.md")  # the procedures live in the agent guide
# git's own `maintenance run --auto --detach` would outlive a command and keep its pipes open (helpers.git switches it off for the test's
# calls; the commands under test run git themselves)
NO_SESSION = dict({k: "" for k in helpers.SESSION_VARS}, GIT_CONFIG_COUNT="2", GIT_CONFIG_KEY_0="maintenance.auto", GIT_CONFIG_VALUE_0="false",
                  GIT_CONFIG_KEY_1="gc.auto", GIT_CONFIG_VALUE_1="0")


def rev(repo, ref="HEAD"):
    try:
        return helpers.git(repo, "rev-parse", ref).strip()
    except RuntimeError:
        return "missing " + ref


def has_ref(repo, ref):
    return subprocess.run(["git", "-C", repo, "rev-parse", "-q", "--verify", ref], capture_output=True, env=helpers.clean_env()).returncode == 0


def git_bytes(repo, *args, input=None):
    r = subprocess.run(["git", "-C", repo] + list(args), capture_output=True, input=input, env=helpers.clean_env())
    if r.returncode:
        raise RuntimeError("git %s failed: %s" % (" ".join(args), r.stderr.decode("utf-8", "replace").strip()))
    return r.stdout


def tree_files(repo, ref):
    """{path: bytes} of every file of `ref`'s tree."""
    try:
        names = git_bytes(repo, "ls-tree", "-r", "--name-only", "-z", ref).decode("utf-8").split("\0")
    except RuntimeError:  # no such ref
        return {}
    return {n: git_bytes(repo, "cat-file", "blob", "%s:%s" % (ref, n)) for n in names if n}


def folder_files(root):
    """{relative path with /: bytes} of every file under `root` (an absent folder holds none)."""
    out = {}
    for d, _, names in os.walk(root):
        for n in names:
            p = os.path.join(d, n)
            with open(p, "rb") as f:
                out[os.path.relpath(p, root).replace(os.sep, "/")] = f.read()
    return out


def read(path):
    try:
        with open(path, "rb") as f:
            return f.read().decode("utf-8")
    except FileNotFoundError:
        return ""


def who(repo, email, name):
    helpers.git(repo, "config", "user.email", email)
    helpers.git(repo, "config", "user.name", name)


def seed_world(project, files=None, docs=None, shared=None):
    """A bare origin on master holding README, a tracked .gitignore and .claude/apex.json with `project`; `files` beside them
    (default branch); `docs` ({path: text}) as an orphan branch `apex-docs` made with plain git."""
    base = {"README": "toy\n", ".gitignore": "*.log\n"}
    if project is not None:
        base[".claude/apex.json"] = json.dumps({"schema": 1, "project": project}) + "\n"
    base.update(files or {})
    seed = helpers.toy_repo(base)
    bare = helpers.mkdtemp("apex-bare-")
    helpers.git(bare, "init", "-q", "--bare", "-b", "master")
    helpers.git(seed, "push", "-q", bare, "master")
    if docs is not None:
        helpers.git(seed, "checkout", "-q", "--orphan", "apex-docs")
        helpers.git(seed, "rm", "-rqf", ".")
        for rel, text in docs.items():
            helpers.write(seed, rel, text)
        helpers.git(seed, "add", "-A")
        helpers.git(seed, "commit", "-q", "--allow-empty", "-m", "apex documents")
        helpers.git(seed, "push", "-q", bare, "apex-docs")
    return bare


def clone(bare, email=A, name="Ann Ay"):
    d = os.path.join(helpers.mkdtemp("apex-clone-"), "c")
    helpers.git(os.path.dirname(d), "clone", "-q", bare, d)
    who(d, email, name)
    return d


def apex(repo, *args, env=None):
    return helpers.apex(repo, *args, env=dict(NO_SESSION, **(env or {})))


def docs_branch(repo):
    return apex(repo, "docs", "branch")


def exclude(repo):
    return read(os.path.join(repo, ".git", "info", "exclude"))


def worktrees(repo):
    """{normalised path: (branch, lock reason or None)} of the worktrees `git worktree list --porcelain` names."""
    out = {}
    for block in helpers.git(repo, "worktree", "list", "--porcelain").split("\n\n"):
        rec = {}
        for line in block.splitlines():
            k, _, v = line.partition(" ")
            rec[k] = v
        if "worktree" in rec:
            out[os.path.normcase(os.path.realpath(rec["worktree"]))] = (rec.get("branch"), rec["locked"] if "locked" in rec else None)
    return out


def apex_worktree(repo):
    return worktrees(repo).get(os.path.normcase(os.path.realpath(os.path.join(repo, ".apex"))))


def snap(repo, bare):
    """Everything a refused command must leave as it was: the clone's HEAD, branches, `.apex/` (every file, `.git` included), exclude
    file and worktree registrations, and origin's refs."""
    return {"head": rev(repo), "heads": helpers.git(repo, "for-each-ref", "refs/heads"), "apex": folder_files(os.path.join(repo, ".apex")),
            "exclude": exclude(repo), "worktrees": helpers.git(repo, "worktree", "list", "--porcelain"),
            "origin": helpers.git(bare, "for-each-ref") if bare else ""}


def lines(r):
    return [l for l in r.stderr.strip().splitlines() if l]


def refused(label, repo, bare, *names, run=docs_branch):
    """The command exits 1 with one line naming each of `names`, and changes nothing."""
    before = snap(repo, bare)
    r = run(repo)
    s.eq("%s: exit code" % label, r.returncode, 1)
    s.ok("%s: one line on stderr, no traceback" % label, len(lines(r)) == 1 and "Traceback" not in r.stderr, repr(r.stderr[-400:]))
    for n in names:
        s.ok("%s: the line names %s" % (label, n), n in r.stderr, r.stderr)
    after = snap(repo, bare)
    s.ok("%s: nothing changed" % label, before == after, "; ".join(k for k in before if before[k] != after[k]))
    return r


def set_up_ok(label, repo, bare):
    """The clone's `.apex/` is a worktree of apex-docs locked `apex documents`, hidden by one `/.apex/` line, and the main checkout is clean."""
    s.eq("%s: .apex/ is a locked worktree of apex-docs" % label, apex_worktree(repo), ("refs/heads/apex-docs", "apex documents"))
    s.eq("%s: /.apex/ once in .git/info/exclude" % label, exclude(repo).splitlines().count("/.apex/"), 1)
    s.eq("%s: git status --porcelain prints nothing" % label, helpers.git(repo, "status", "--porcelain"), "")
    s.eq("%s: git add -A --dry-run prints nothing" % label, helpers.git(repo, "add", "-A", "--dry-run"), "")


# ---- A first, with two documents of its own --------------------------------------------------------------------------------------
bare = seed_world({"team": True, "docs_branch": True})
ca = clone(bare)
OWN = {"project.md": "A's project é\n", "milestones/v1/phases/01-own/context.md": "A's context\r\nline\n"}
for rel, text in OWN.items():
    p = os.path.join(ca, ".apex", *rel.split("/"))
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "wb") as f:
        f.write(text.encode("utf-8"))
gitignore, master0 = read(os.path.join(ca, ".gitignore")), rev(bare, "master")
r = docs_branch(ca)
s.eq("A: docs branch: exit code", r.returncode, 0)
s.ok("A: docs branch: no traceback", "Traceback" not in r.stderr, r.stderr[-400:])
if has_ref(bare, "refs/heads/apex-docs"):
    s.eq("A: origin's apex-docs is one commit", helpers.git(bare, "rev-list", "--count", "apex-docs").strip(), "1")
    empty = subprocess.run(["git", "mktree"], input=b"", capture_output=True, env=helpers.clean_env()).stdout.decode().strip()
    s.eq("A: origin's apex-docs is an empty tree", rev(bare, "apex-docs^{tree}"), empty)
else:
    s.ok("A: origin gained apex-docs", False, "no refs/heads/apex-docs on origin")
s.eq("A: origin's default branch did not move", rev(bare, "master"), master0)
set_up_ok("A", ca, bare)
s.eq("A: both documents byte-identical", {k: v for k, v in folder_files(os.path.join(ca, ".apex")).items() if not k.startswith(".git")},
     {k: v.encode("utf-8") for k, v in OWN.items()})
s.eq("A: both documents untracked in .apex/", sorted(helpers.git(os.path.join(ca, ".apex"), "ls-files", "--others").split()) if apex_worktree(ca) else None, sorted(OWN))
s.eq("A: nothing tracked in .apex/ yet", helpers.git(os.path.join(ca, ".apex"), "ls-files") if apex_worktree(ca) else None, "")
s.eq("A: the tracked .gitignore is unchanged", read(os.path.join(ca, ".gitignore")), gitignore)
r = apex(ca, "docs", "commit", "-m", "A's documents")
s.eq("A: docs commit: exit code", r.returncode, 0)
s.eq("A: docs commit published both documents to apex-docs", sorted(tree_files(bare, "apex-docs")) if has_ref(bare, "refs/heads/apex-docs") else None, sorted(OWN))
s.eq("A: origin's default branch did not move after the documents", rev(bare, "master"), master0)

# ---- a second run changes nothing ---------------------------------------------------------------------------------------------
before = snap(ca, bare)
r = docs_branch(ca)
s.eq("A: second run: exit code", r.returncode, 0)
s.ok("A: second run says the clone is set up", "set up" in r.stdout, r.stdout)
s.ok("A: second run changed nothing", before == snap(ca, bare))

# ---- B: a project.md other than A's refused, then moved out ------------------------------------------------------------------
cb = clone(bare, B, "Bea Bee")
helpers.write(cb, ".apex/project.md", "B's project\n")
helpers.write(cb, ".apex/milestones/v1/phases/02-bees/context.md", "B's phase\n")
r = refused("B's other project.md refused", cb, bare, "project.md", "merge")
moved = os.path.join(helpers.mkdtemp("apex-moved-"), "project.md")
os.replace(os.path.join(cb, ".apex", "project.md"), moved)
r = docs_branch(cb)
s.eq("B: project.md moved out: exit code", r.returncode, 0)
set_up_ok("B", cb, bare)
mine = folder_files(os.path.join(cb, ".apex"))
s.eq("B: A's documents byte-identical to origin's", {k: v for k, v in mine.items() if k in OWN}, tree_files(bare, "apex-docs"))
s.eq("B: its own phase kept", mine.get("milestones/v1/phases/02-bees/context.md"), b"B's phase\n")
s.ok("B: the line says what is left to publish", "docs commit" in r.stdout and "02-bees" in r.stdout, r.stdout)
r = apex(cb, "docs", "commit", "-m", "B's phase")
s.eq("B: docs commit: exit code", r.returncode, 0)
s.ok("B: docs commit published B's phase", "milestones/v1/phases/02-bees/context.md" in tree_files(bare, "apex-docs"))

# ---- two clones, neither set up, whose first push races ----------------------------------------------------------------------
bare2 = seed_world({"team": True, "docs_branch": True})
cx, cy = clone(bare2, A, "Ann Ay"), clone(bare2, B, "Bea Bee")


def fwd(path):
    return path.replace("\\", "/")


def hook(repo, body, name="pre-push"):
    """A hook of the clone that runs `body` the first time only."""
    gitdir = os.path.join(repo, ".git")
    fired = fwd(os.path.join(gitdir, "fired"))
    helpers.write(gitdir, "hooks/" + name, "#!/bin/sh\nunset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE GIT_PREFIX\n[ -e '%s' ] && exit 0\n: > '%s'\n%s\n"
                  % (fired, fired, body), mode=0o755)
    return fired


fired = hook(cx, "cd '%s' && '%s' '%s' docs branch >/dev/null" % (fwd(cy), fwd(sys.executable), fwd(os.path.join(helpers.ROOT, "bin", "apex"))))
r = docs_branch(cx)
s.ok("race: the hook ran Y's command during X's push", os.path.exists(fired))
s.eq("race loser: exit code", r.returncode, 1)
s.ok("race loser: one line asking to run it again", len(lines(r)) == 1 and "again" in r.stderr and "Traceback" not in r.stderr, r.stderr)
s.ok("race loser: nothing made", apex_worktree(cx) is None and "/.apex/" not in exclude(cx) and not os.path.exists(os.path.join(cx, ".apex")))
set_up_ok("race winner Y", cy, bare2)
r = docs_branch(cx)
s.eq("race loser: run again: exit code", r.returncode, 0)
set_up_ok("race loser X", cx, bare2)
s.eq("race loser sets up from the winner's branch", (rev(cx, "apex-docs"), rev(bare2, "apex-docs")), (rev(cy, "apex-docs"),) * 2)

# ---- each refusal changes nothing ----------------------------------------------------------------------------------------------
c = clone(seed_world({"team": True}))
refused("setting off", c, None, "project.docs_branch")

bare3 = seed_world({"team": True, "docs_branch": True})
c = clone(bare3)
helpers.git(c, "remote", "remove", "origin")
refused("no origin", c, None, "origin")

# The team's documents are on the branch's former name: an empty apex-docs beside it would hide them. Red before the check:
# "origin still on fwx-docs: exit code: got 0, want 1"
bare3 = seed_world({"team": True, "docs_branch": True}, docs={"project.md": "published\n"})
helpers.git(bare3, "branch", "-m", "apex-docs", "fwx-docs")
helpers.git(bare3, "branch", "me/apex-docs", "fwx-docs")  # another branch whose name ends alike is not the new one
refused("origin still on fwx-docs", clone(bare3), bare3, "fwx-docs", "rename that branch to apex-docs")

bare3 = seed_world({"team": True, "docs_branch": True}, files={".apex/project.md": "on the default branch\n"})
refused(".apex/ on origin's default branch", clone(bare3), bare3, "Moving the documents")

bare3 = seed_world({"team": True, "docs_branch": True}, files={".apex/project.md": "on the default branch\n"}, docs={"project.md": "on apex-docs\n"})
refused(".apex/ on both branches", clone(bare3), bare3, "Moving the documents")

bare3 = seed_world({"team": True, "docs_branch": True})
c = clone(bare3)
helpers.write(c, ".apex/project.md", "tracked locally\n")
helpers.git(c, "add", "-f", ".apex/project.md")
helpers.git(c, "commit", "-q", "-m", "tracks .apex")
refused("the main checkout tracks .apex/", c, bare3, "git pull")

bare3 = seed_world({"team": True, "docs_branch": True}, docs={"project.md": "published\n"})
c = clone(bare3)
helpers.git(c, "fetch", "-q", "origin", "apex-docs")
extra = helpers.git(c, "commit-tree", "origin/apex-docs^{tree}", "-p", "origin/apex-docs", "-m", "local only").strip()
helpers.git(c, "branch", "apex-docs", extra)
refused("local apex-docs commit refused", c, bare3, "apex-docs")

bare3 = seed_world({"team": True, "docs_branch": True})
c = clone(bare3)
helpers.write(c, ".apex-new", "in the way\n")
refused("a file at .apex-new", c, bare3, ".apex-new")

# ---- a run stopped before its last step, finished by the next ------------------------------------------------------------------
PUB = {"project.md": "published\n", "milestones/v1/phases/05-pub/context.md": "published phase\n"}


def half_world(label):
    bare_h = seed_world({"team": True, "docs_branch": True}, docs=PUB)
    c = clone(bare_h)
    helpers.write(c, ".apex/own.md", "not published ü\n")
    helpers.git(c, "fetch", "-q", "origin", "apex-docs")
    with open(os.path.join(c, ".git", "info", "exclude"), "a") as f:
        f.write("/.apex/\n")
    return bare_h, c


def finished(label, bare_h, c, before):
    r = docs_branch(c)
    s.eq("%s: rerun: exit code" % label, r.returncode, 0)
    s.ok("%s: rerun: no traceback" % label, "Traceback" not in r.stderr, r.stderr[-400:])
    set_up_ok(label, c, bare_h)
    now = {k: v for k, v in folder_files(os.path.join(c, ".apex")).items() if k != ".git"}
    for k, v in before.items():
        s.eq("%s: %s byte-identical after the rerun" % (label, k), now.get(k, "file missing"), v)
    s.eq("%s: origin's documents in place" % label, {k: v for k, v in now.items() if k in PUB}, {k: v.encode() for k, v in PUB.items()})
    r = apex(c, "docs", "commit", "-m", "the unpublished one")
    s.eq("%s: docs commit: exit code" % label, r.returncode, 0)
    s.eq("%s: docs commit published own.md" % label, tree_files(bare_h, "apex-docs").get("own.md"), "not published ü\n".encode("utf-8"))


# stopped after `git worktree repair`, files written, lock not yet taken
bare_h, c = half_world("stop after repair")
helpers.git(c, "worktree", "add", "-q", "--no-checkout", "-B", "apex-docs", ".apex-new", "origin/apex-docs")
os.replace(os.path.join(c, ".apex-new", ".git"), os.path.join(c, ".apex", ".git"))
os.rmdir(os.path.join(c, ".apex-new"))
helpers.git(c, "worktree", "repair", ".apex")
helpers.git(os.path.join(c, ".apex"), "reset", "-q", "--hard")
s.eq("stop after repair: the worktree is registered, not locked", apex_worktree(c), ("refs/heads/apex-docs", None))
before = {k: v for k, v in folder_files(os.path.join(c, ".apex")).items() if k != ".git"}
finished("stop after repair", bare_h, c, before)

# stopped between `git worktree add` and `git worktree repair`: the `.git` file moved in, `.apex-new` removed, the registration still
# naming `.apex-new`
bare_h, c = half_world("stop between add and repair")
helpers.git(c, "worktree", "add", "-q", "--no-checkout", "-B", "apex-docs", ".apex-new", "origin/apex-docs")
os.replace(os.path.join(c, ".apex-new", ".git"), os.path.join(c, ".apex", ".git"))
os.rmdir(os.path.join(c, ".apex-new"))
before = {k: v for k, v in folder_files(os.path.join(c, ".apex")).items() if k != ".git"}
finished("stop between add and repair", bare_h, c, before)

# ---- a protected default branch: origin refuses every push to it, and only to it ------------------------------------------------------
# Seen red before the change:
#   FAIL: protected, no docs_branch: the line carries git's reason (`origin refused the push after 3 tries: error: failed to push some refs to ...`)
#   FAIL: protected, docs_branch: set up: exit code: got 2, want 0 (`project.docs_branch is true beside project.default_branch_protected`)
#   FAIL: set-up says the documents are pushed, before the push (stdout empty)
WAY_OUT = ("project.docs_branch", "Keeping the documents on their own branch")
SAID = "pushed to the branch apex-docs of origin each time they are saved"
PUBLIC = "in a public repository everyone can read them"


def refuse_push(bare_r, ref):
    """origin's pre-receive hook: every push that touches `ref` is refused."""
    helpers.write(bare_r, "hooks/pre-receive", "#!/bin/sh\nwhile read old new ref; do [ \"$ref\" = %s ] && exit 1; done\nexit 0\n" % ref, mode=0o755)


def save_refused(label, project, ref="refs/heads/master"):
    """A team without docs_branch whose first save origin refuses: the clone, origin and what the command said."""
    bare_r = seed_world(None, files={".gitignore": ".claude/apex.json\n"})  # as in a real clone, the generated file is no change of the tree
    refuse_push(bare_r, ref)
    c = clone(bare_r)
    helpers.write(c, ".claude/apex.json", json.dumps({"schema": 1, "project": project}) + "\n")
    helpers.write(c, ".apex/project.md", "ours\n")
    r = apex(c, "docs", "commit", "-m", "first save")
    s.eq("%s: exit code" % label, r.returncode, 1)
    s.ok("%s: the line carries git's reason" % label, len(lines(r)) == 1 and "[remote rejected]" in r.stderr and "pre-receive hook declined" in r.stderr, r.stderr)
    return bare_r, c, r


bare_p, cp, r = save_refused("protected, no docs_branch", {"team": True, "default_branch_protected": True})
s.ok("protected, no docs_branch: the line names the way out", all(w in r.stderr for w in WAY_OUT), r.stderr)
_, _, r = save_refused("not protected, another cause", {"team": True})
s.ok("not protected, another cause: no way out named", not any(w in r.stderr for w in WAY_OUT), r.stderr)

# the way out, taken after that refusal: the setting, then the setup, which names how to take the refused commit back
both = {"team": True, "docs_branch": True, "default_branch_protected": True}
helpers.write(cp, ".claude/apex.json", json.dumps({"schema": 1, "project": both}) + "\n")
# origin's default branch has moved on since the refused save, as it does by pull request: a file changed, another new
bz = clone(bare_p, B, "Bea Bee")
helpers.write(bz, "README", "toy v2\n")
helpers.write(bz, "new.txt", "new\n")
helpers.git(bz, "add", "-A")
helpers.git(bz, "commit", "-q", "-m", "by pull request")
helpers.git(bz, "push", "-q", "origin", "HEAD:refs/heads/next")
helpers.git(bare_p, "update-ref", "refs/heads/master", "refs/heads/next")
# Seen red before: FAIL: protected, docs_branch: the refused save is still on the local default branch: the line names on master: `git reset $(git merge-base HEAD origin/master)`, then `git pull`
PULL = "git pull --no-rebase"
BACK = "`git reset $(git merge-base HEAD origin/%s)`, then `" + PULL + "`"
refused("protected, docs_branch: the refused save is still on the local default branch", cp, bare_p, "on master: " + BACK % "master")
s.ok("the guide names the same way back", BACK % "<default>" in read(README).replace("\r\n", "\n"))


def pull(repo):
    """The pull of the guide's way back: (exit code, stderr)."""
    r = subprocess.run(["git", "-C", repo, *PULL.split()[1:], "-q"], env=helpers.clean_env(), capture_output=True, text=True, encoding="utf-8", errors="replace")
    return r.returncode, r.stderr


def way_back(repo):
    """The two commands of the guide; what the pull answers."""
    helpers.git(repo, "reset", "-q", helpers.git(repo, "merge-base", "HEAD", "origin/master").strip())
    return pull(repo)


bare_reset = os.path.join(helpers.mkdtemp("apex-clone-"), "c")
shutil.copytree(cp, bare_reset)
helpers.git(bare_reset, "reset", "-q", "origin/master")
s.eq("control: the reset alone shows origin's newer work as changed and deleted", helpers.git(bare_reset, "status", "--porcelain").splitlines(),
     [" M README", " D new.txt", "?? .apex/"])
s.eq("the way back: the pull", way_back(cp), (0, ""))
s.eq("the way back: only .apex/ is left, untracked", helpers.git(cp, "status", "--porcelain").splitlines(), ["?? .apex/"])
s.eq("the way back: origin's newer work and the document are there", [read(os.path.join(cp, f)) for f in ("README", "new.txt", ".apex/project.md")],
     ["toy v2\n", "new\n", "ours\n"])

# origin deleted a document the refused saves changed (the move by pull request). Control: a rebase stops half way, on the older text.
bare_d = seed_world(None, files={".gitignore": ".claude/apex.json\n", ".apex/project.md": "old\n"})
cd = clone(bare_d)
for text in ("mine\n", "mine, newest\n"):
    helpers.write(cd, ".apex/project.md", text)
    helpers.git(cd, "commit", "-q", "-a", "-m", "refused save")
helpers.write(cd, "README", "toy, mine\n")
helpers.git(cd, "commit", "-q", "-a", "-m", "no document")
still = os.path.join(helpers.mkdtemp("apex-clone-"), "c")
shutil.copytree(cd, still)
s.eq("the way back, origin not moved: every commit comes back as a change", (way_back(still), helpers.git(still, "status", "--porcelain").splitlines()),
     ((0, ""), [" M .apex/project.md", " M README"]))
bz = clone(bare_d, B, "Bea Bee")
helpers.git(bz, "rm", "-r", "-q", "--cached", ".apex")
helpers.write(bz, "new.txt", "new\n")
helpers.git(bz, "add", "new.txt")
helpers.git(bz, "commit", "-q", "-m", "the move")
helpers.git(bz, "push", "-q", "origin", "master")
helpers.git(cd, "fetch", "-q")
rebased = os.path.join(helpers.mkdtemp("apex-clone-"), "c")
shutil.copytree(cd, rebased)
r = subprocess.run(["git", "-C", rebased, "pull", "-q", "--rebase"], env=helpers.clean_env(), capture_output=True)
s.eq("control: a rebase stops half way, on the older text", (r.returncode != 0, os.path.isdir(os.path.join(rebased, ".git", "rebase-merge")), read(os.path.join(rebased, ".apex/project.md"))),
     (True, True, "mine\n"))
# Seen red before, with a plain `git pull`:
#   FAIL: the way back, a document origin deleted, pull.rebase=true: the pull names it and changes nothing: error: cannot pull with rebase: You have unstaged changes.
for label in ("a document origin deleted", "a document origin deleted, pull.rebase=true"):
    c = os.path.join(helpers.mkdtemp("apex-clone-"), "c")
    shutil.copytree(cd, c)
    if "pull.rebase" in label:
        helpers.git(c, "config", "pull.rebase", "true")
    code, err = way_back(c)
    s.ok("the way back, %s: the pull names it and changes nothing" % label, code != 0 and ".apex/project.md" in err, err)
    kept = os.path.join(helpers.mkdtemp("apex-kept-"), "project.md")
    shutil.move(os.path.join(c, ".apex", "project.md"), kept)
    helpers.git(c, "restore", ".apex/project.md")
    code, err = pull(c)
    s.ok("the way back, %s: the same pull again" % label, code == 0, err)
    os.makedirs(os.path.join(c, ".apex"), exist_ok=True)
    shutil.move(kept, os.path.join(c, ".apex", "project.md"))
    s.eq("the way back, %s: the newest text, origin's file and the other commit's change are there" % label,
         [read(os.path.join(c, f)) for f in (".apex/project.md", "new.txt", "README")], ["mine, newest\n", "new\n", "toy, mine\n"])
    s.eq("the way back, %s: at origin's commit, no rebase under way" % label, (rev(c), os.path.exists(os.path.join(c, ".git", "rebase-merge"))),
         (rev(bare_d, "master"), False))

r = docs_branch(cp)
s.eq("protected, docs_branch: set up: exit code", r.returncode, 0)
s.ok("protected, docs_branch: set-up says who can read the documents", SAID in r.stdout and PUBLIC in r.stdout, r.stdout)
s.ok("a clone already set up is not told again", SAID not in docs_branch(cp).stdout)
master_p = rev(bare_p, "master")
r = apex(cp, "phase", "new", "auth", "--issue", "42")
s.eq("protected, docs_branch: phase new: exit code", r.returncode, 0)
r = apex(cp, "docs", "commit", "-m", "phase 42")
s.eq("protected, docs_branch: docs commit: exit code", r.returncode, 0)
s.ok("protected, docs_branch: the documents are on apex-docs", {"project.md", "milestones/v1/phases/42-auth/context.md"} <= set(tree_files(bare_p, "apex-docs")),
     sorted(tree_files(bare_p, "apex-docs")))
s.eq("protected, docs_branch: the default branch did not move", rev(bare_p, "master"), master_p)
wp = helpers.add_worktree(cp, "phase-branch")
r = apex(wp, "phase", "list")
s.ok("protected, docs_branch: a linked worktree lists the phase of the main checkout's .apex/", r.returncode == 0 and "42-auth" in r.stdout, r.stdout + r.stderr)
s.ok("protected, docs_branch: the linked worktree holds no .apex/", not os.path.exists(os.path.join(wp, ".apex")))
cq = clone(bare_p, B, "Bea Bee")
helpers.write(cq, ".claude/apex.json", json.dumps({"schema": 1, "project": both}) + "\n")
r = docs_branch(cq)
s.ok("a second clone is told too", r.returncode == 0 and SAID in r.stdout, r.stdout + r.stderr)

# said before the first push: origin refuses apex-docs itself, and the sentence is there all the same
bare_p = seed_world(both)
refuse_push(bare_p, "refs/heads/apex-docs")
r = docs_branch(clone(bare_p))
s.ok("set-up says the documents are pushed, before the push", r.returncode == 1 and SAID in r.stdout and "[remote rejected]" in r.stderr, r.stdout + r.stderr)

# a team that is protected and has no docs_branch, its documents on the default branch by pull request: as before the pair was allowed
bare_p = seed_world({"team": True, "default_branch_protected": True}, files={".apex/milestones/v1/phases/07-old/context.md": "by pull request\n"})
refuse_push(bare_p, "refs/heads/master")
c = clone(bare_p)
r = apex(c, "docs", "commit", "-m", "nothing new")
s.eq("protected, documents by pull request: nothing to save: exit code", r.returncode, 0)
s.ok("protected, documents by pull request: no line about apex-docs", r.stderr == "" and not has_ref(bare_p, "refs/heads/apex-docs"), r.stderr)
w = helpers.add_worktree(c, "phase-branch")
helpers.write(w, ".apex/milestones/v1/phases/08-here/context.md", "in the worktree\n")
r = apex(w, "phase", "list")
s.ok("protected, documents by pull request: the worktree's own .apex/ is the live copy", r.returncode == 0 and "07-old" in r.stdout and "08-here" in r.stdout, r.stdout + r.stderr)

# ---- the agent guide's two procedures, run as written -------------------------------------------------------------------------------
STUBS = helpers.mkdtemp("apex-stubs-")
helpers.stub(STUBS, "apex", "import subprocess, sys\nsys.exit(subprocess.call([%r, %r] + sys.argv[1:]))\n"
             % (sys.executable, os.path.join(helpers.ROOT, "bin", "apex")))
# plasma's sync, as far as this setting goes: .claude/apex.json's project.docs_branch follows the shared file
helpers.stub(STUBS, "plasma", """import json, sys
assert sys.argv[1:] == ["sync", "--apply"], sys.argv
shared = json.load(open(".claude/plasma-project.json"))
d = json.load(open(".claude/apex.json"))
if shared.get("docs_branch"):
    d["project"]["docs_branch"] = True
else:
    d["project"].pop("docs_branch", None)
open(".claude/apex.json", "w").write(json.dumps(d))
""")


def readme_blocks(*path):
    """The fenced `sh` blocks, in order, of the agent guide's subsection `path` (headings, outermost first, under "Moving the documents")."""
    text = read(README).replace("\r\n", "\n")
    sec = re.search(r"^### Moving the documents\n(.*?)(?=^### |^## |\Z)", text, re.S | re.M)
    if not sec:
        s.ok("the agent guide has a section 'Moving the documents'", False)
        return []
    body = sec.group(1)
    for depth, name in enumerate(path, start=4):
        m = re.search(r"^%s %s\n(.*?)(?=^#{1,%d} |\Z)" % ("#" * depth, re.escape(name), depth), body, re.S | re.M)
        if not m:
            s.ok("agent guide: Moving the documents has '%s'" % name, False)
            return []
        body = m.group(1)
    return re.findall(r"^```sh\n(.*?)^```", body, re.S | re.M)


def procedure(repo, block, default="master"):
    """One block of the guide run in `repo` as written (`<default>` the default branch's name), with apex and plasma on PATH."""
    script = "set -e\n" + block.replace("<default>", default)
    r = subprocess.run([sysutil.posix_shell(), "-c", script], cwd=repo, capture_output=True, text=True, encoding="utf-8", errors="replace",
                       env=helpers.clean_env(PATH=STUBS + os.pathsep + os.environ.get("PATH", ""), **NO_SESSION))
    return r


def run_block(label, repo, block):
    r = procedure(repo, block)
    s.eq("%s: exit code" % label, r.returncode, 0)
    if r.returncode:
        print(r.stdout[-600:], r.stderr[-600:])
    return r


def team_clone(bare_t, email, name, on):
    """A clone with the generated .claude/apex.json plasma would write (untracked) and the shared file's setting."""
    c = clone(bare_t, email, name)
    helpers.write(c, ".claude/apex.json", json.dumps({"schema": 1, "project": dict({"team": True}, **({"docs_branch": True} if on else {}))}))
    return c


def edit_shared(repo, on):
    helpers.write(repo, ".claude/plasma-project.json", json.dumps(dict({"team": True}, **({"docs_branch": True} if on else {}))) + "\n")
    helpers.git(repo, "add", ".claude/plasma-project.json")  # the guide says to stage it


def team_seed(on, docs_on_default=None, docs_on_origin=None):
    files = {".gitignore": ".claude/apex.json\n", ".claude/plasma-project.json": json.dumps(dict({"team": True}, **({"docs_branch": True} if on else {}))) + "\n"}
    files.update({".apex/" + k: v for k, v in (docs_on_default or {}).items()})
    return seed_world(None, files=files, docs=docs_on_origin)


PHASES = {"project.md": "the team's project\n", "milestones/v1/phases/42-auth/plan.md": "plan\n", "milestones/v1/phases/42-auth/audit.tsv": "a\tb\n"}
PUBLISH = readme_blocks("Turning it on", "Everyone, first")
ON_MOVER = readme_blocks("Turning it on", "The person who moves")
ON_OTHERS = readme_blocks("Turning it on", "Everyone else")

bare_on = team_seed(False, docs_on_default=PHASES)
am, bm = team_clone(bare_on, A, "Ann Ay", False), team_clone(bare_on, B, "Bea Bee", False)
former = rev(bare_on, "master:.apex")
s.eq("on: the guide has one publish block, three for the mover and two for the others", (len(PUBLISH), len(ON_MOVER), len(ON_OTHERS)), (1, 3, 2))
if (len(PUBLISH), len(ON_MOVER), len(ON_OTHERS)) == (1, 3, 2):
    for who_, c in (("A", am), ("B", bm)):
        r = run_block("on: %s publishes" % who_, c, PUBLISH[0])
        s.ok("on: %s publishes until it says nothing to commit" % who_, "nothing to commit" in r.stdout, r.stdout)
    run_block("on: mover pulls and takes .apex out of the index", am, ON_MOVER[0])
    edit_shared(am, True)  # the guide's prose step: the setting goes in the shared file, in the same commit
    run_block("on: mover commits and pushes", am, ON_MOVER[1])
    s.eq("on: origin's apex-docs tree is the former .apex tree", rev(bare_on, "apex-docs^{tree}"), former)
    s.eq("on: origin's default branch has no .apex/", helpers.git(bare_on, "ls-tree", "--name-only", "master", "--", ".apex"), "")
    run_block("on: mover syncs and sets up", am, ON_MOVER[2])
    set_up_ok("on: mover", am, bare_on)
    run_block("on: B pulls", bm, ON_OTHERS[0])
    run_block("on: B rebuilds", bm, ON_OTHERS[1])
    set_up_ok("on: B", bm, bare_on)
    s.eq("on: B's documents byte-identical to origin's", folder_files(os.path.join(bm, ".apex")).keys() - {".git"}, set(PHASES))
    s.eq("on: B's documents byte-identical", {k: v for k, v in folder_files(os.path.join(bm, ".apex")).items() if k != ".git"}, tree_files(bare_on, "apex-docs"))

# on, when the default branch takes pull requests only: the same blocks, the commit on a branch the owner merges. Control: the block
# pushed to the default branch itself is refused by origin, and the atomic push leaves apex-docs unmade.
bare_pr = team_seed(False, docs_on_default=PHASES)
refuse_push(bare_pr, "refs/heads/master")
pm = team_clone(bare_pr, A, "Ann Ay", False)
if len(ON_MOVER) == 3:
    run_block("on by pull request: mover pulls and takes .apex out of the index", pm, ON_MOVER[0])
    helpers.git(pm, "switch", "-q", "-c", "move-documents")
    edit_shared(pm, True)
    refused_push = procedure(pm, ON_MOVER[1])
    s.ok("on by pull request: the push to the default branch is refused whole", refused_push.returncode != 0 and not has_ref(bare_pr, "refs/heads/apex-docs"), refused_push.stderr)
    helpers.git(pm, "reset", "-q", "--soft", "HEAD~1")
    r = procedure(pm, ON_MOVER[1], default="move-documents")
    s.eq("on by pull request: mover pushes its branch: exit code", r.returncode, 0)
    helpers.git(bare_pr, "update-ref", "refs/heads/master", "refs/heads/move-documents")  # the owner merges the pull request
    helpers.git(pm, "fetch", "-q", "origin")
    helpers.git(pm, "switch", "-q", "-C", "master", "origin/master")
    run_block("on by pull request: mover syncs and sets up", pm, ON_MOVER[2])
    set_up_ok("on by pull request: mover", pm, bare_pr)
    s.eq("on by pull request: the documents byte-identical to origin's", {k: v for k, v in folder_files(os.path.join(pm, ".apex")).items() if k != ".git"},
         {k: v.encode("utf-8") for k, v in PHASES.items()})

# off: a team set up on apex-docs
OFF_MOVER = readme_blocks("Turning it off", "The person who moves")
OFF_OTHERS = readme_blocks("Turning it off", "Everyone else")
bare_off = team_seed(True)
ao, bo = team_clone(bare_off, A, "Ann Ay", True), team_clone(bare_off, B, "Bea Bee", True)
r = docs_branch(ao)
s.eq("off world: A set up", r.returncode, 0)
for rel, text in PHASES.items():
    helpers.write(ao, ".apex/" + rel, text)
s.eq("off world: A publishes the phases", apex(ao, "docs", "commit", "-m", "phases").returncode, 0)
s.eq("off world: B set up", docs_branch(bo).returncode, 0)
s.eq("off: the guide has two blocks for the mover and one for the others", (len(OFF_MOVER), len(OFF_OTHERS)), (2, 1))
if (len(OFF_MOVER), len(OFF_OTHERS)) == (2, 1):
    for who_, c in (("A", ao), ("B", bo)):
        r = run_block("off: %s publishes" % who_, c, PUBLISH[0] if PUBLISH else "apex docs commit -m x")
    held = tree_files(bare_off, "apex-docs")
    run_block("off: mover unlocks and takes .apex/ out of its worktree", ao, OFF_MOVER[0])
    edit_shared(ao, False)  # the guide's prose step: the setting is cleared in the shared file
    run_block("off: mover commits and pushes", ao, OFF_MOVER[1])
    s.eq("off: origin's default branch holds every document of the former apex-docs",
         {k[len(".apex/"):]: v for k, v in tree_files(bare_off, "master").items() if k.startswith(".apex/")}, held)
    s.ok("off: origin has no apex-docs", not has_ref(bare_off, "refs/heads/apex-docs"))
    run_block("off: B rebuilds", bo, OFF_OTHERS[0])
    s.ok("off rebuild: git worktree list lists no .apex", apex_worktree(bo) is None, helpers.git(bo, "worktree", "list"))
    s.ok("off rebuild: no /.apex/ line", "/.apex/" not in exclude(bo).splitlines())
    s.ok("off rebuild: .apex/ is a plain folder", not os.path.exists(os.path.join(bo, ".apex", ".git")))
    s.eq("off rebuild: .apex/ byte-identical to origin's default branch's", folder_files(os.path.join(bo, ".apex")),
         {k[len(".apex/"):]: v for k, v in tree_files(bare_off, "master").items() if k.startswith(".apex/")})
    s.eq("off rebuild: B's setting is off", json.loads(read(os.path.join(bo, ".claude", "apex.json")))["project"].get("docs_branch"), None)

# off, when the default branch takes pull requests only: the mover pushes only its branch, and apex-docs goes after the merge. Control: the
# block's own push, to the default branch, is refused whole and leaves apex-docs.
bare_op = team_seed(True)
refuse_push(bare_op, "refs/heads/master")
oa, ob = team_clone(bare_op, A, "Ann Ay", True), team_clone(bare_op, B, "Bea Bee", True)
s.eq("off by pull request: A set up", docs_branch(oa).returncode, 0)
for rel, text in PHASES.items():
    helpers.write(oa, ".apex/" + rel, text)
s.eq("off by pull request: A publishes the phases", apex(oa, "docs", "commit", "-m", "phases").returncode, 0)
s.eq("off by pull request: B set up", docs_branch(ob).returncode, 0)
if (len(OFF_MOVER), len(OFF_OTHERS)) == (2, 1):
    before_push, _, after_push = OFF_MOVER[1].partition("git push --atomic origin HEAD:refs/heads/<default> :refs/heads/apex-docs\n")
    s.ok("off by pull request: the block's push was found", bool(after_push))
    ONLY_BRANCH, DELETE = "git push origin HEAD:refs/heads/move-documents", "git push origin :apex-docs"
    # Seen red before: FAIL: off by pull request: the guide names both pushes
    s.ok("off by pull request: the guide names both pushes", all("`%s`" % x in read(README) for x in (ONLY_BRANCH, DELETE)))
    held = tree_files(bare_op, "apex-docs")
    run_block("off by pull request: mover unlocks", oa, OFF_MOVER[0])
    helpers.git(oa, "switch", "-q", "-c", "move-documents")
    edit_shared(oa, False)
    run_block("off by pull request: mover commits", oa, before_push)
    r = procedure(oa, "git push --atomic origin HEAD:refs/heads/<default> :refs/heads/apex-docs\n")
    s.ok("off by pull request: the block's push is refused whole", r.returncode != 0 and has_ref(bare_op, "refs/heads/apex-docs"), r.stderr)
    run_block("off by pull request: mover pushes only its branch", oa, ONLY_BRANCH)
    helpers.git(bare_op, "update-ref", "refs/heads/master", "refs/heads/move-documents")  # the owner merges the pull request
    run_block("off by pull request: after the merge", oa, "git fetch origin\ngit switch -C <default> origin/<default>\n%s\n%s" % (DELETE, after_push))
    run_block("off by pull request: B rebuilds", ob, OFF_OTHERS[0])
    s.ok("off by pull request: origin has no apex-docs", not has_ref(bare_op, "refs/heads/apex-docs"))
    for who_, c in (("A", oa), ("B", ob)):
        s.eq("off by pull request: %s holds every document of the former apex-docs" % who_, folder_files(os.path.join(c, ".apex")), held)
        s.eq("off by pull request: %s's tree is clean" % who_, helpers.git(c, "status", "--porcelain"), "")

# ---- a document the main checkout's rules keep ignored is not published -------------------------------------------------------
# Seen red on a head that ran `git add` inside .apex/, where those rules no longer apply: FAIL: ignored: origin's apex-docs holds only the unignored documents: got ['project.md', 'subprojects/s/notes.md', 'subprojects/s/private/secret.md'], want ['project.md', 'subprojects/s/notes.md']
bare_i = seed_world(None, files={".claude/plasma-project.json": json.dumps({"team": True, "docs_branch": True}) + "\n",
                                 ".gitignore": ".claude/apex.json\n*.md\n!/.apex/**/*.md\n/.apex/subprojects/*/private/\n"})
ci = team_clone(bare_i, A, "Ann Ay", True)
s.eq("ignored: set up", docs_branch(ci).returncode, 0)
for rel, text in (("project.md", "project\n"), ("subprojects/s/notes.md", "notes\n"), ("subprojects/s/private/secret.md", "secret\n")):
    helpers.write(ci, ".apex/" + rel, text)
r = apex(ci, "docs", "commit", "-m", "docs")
s.eq("ignored: docs commit exit code", r.returncode, 0)
s.eq("ignored: origin's apex-docs holds only the unignored documents", sorted(k for k in tree_files(bare_i, "apex-docs") if k.endswith(".md")),
     ["project.md", "subprojects/s/notes.md"])

# Run from a subfolder, the anchored rule `/.apex/subprojects/*/private/` matched nothing (check-ignore ran with the process folder), so a
# private document was published. The rule stands alone here: with `*.md` and its anchored `!` line beside it, `*.md` hides the file by itself.
# Seen red: FAIL: subfolder: origin's apex-docs holds only the unignored documents: got ['project.md', 'subprojects/s/private/secret.md'], want ['project.md']
# Control: the same rule from the main folder leaves the private file out (the case above, and `main folder` below).
for where in ("main folder", "subfolder"):
    bare_c = seed_world(None, files={".claude/plasma-project.json": json.dumps({"team": True, "docs_branch": True}) + "\n",
                                     ".gitignore": ".claude/apex.json\n/.apex/subprojects/*/private/\n"})
    cc = team_clone(bare_c, A, "Ann Ay", True)
    s.eq("%s: set up" % where, docs_branch(cc).returncode, 0)
    for rel, text in (("project.md", "project\n"), ("subprojects/s/private/secret.md", "secret\n")):
        helpers.write(cc, ".apex/" + rel, text)
    helpers.write(cc, "sub/keep", "x\n")
    r = apex(os.path.join(cc, "sub") if where == "subfolder" else cc, "docs", "commit", "-m", "docs")
    s.eq("%s: docs commit exit code" % where, r.returncode, 0)
    s.eq("%s: origin's apex-docs holds only the unignored documents" % where, sorted(k for k in tree_files(bare_c, "apex-docs") if k.endswith(".md")),
         ["project.md"])

# ---- one rule for which documents are published: tracked ones always, untracked ones unless the rules ignore them ---------------
# Seen red before the helper: FAIL: tracked: a published document that became ignored: publish exit code: got 1, want 0; FAIL: solo: an ignored untracked document does not fail the commit: exit code: got 1, want 0; FAIL: excludesFile: published documents: got [project.md, subprojects/s/mine.md], want [project.md]; the no-rule control passes
def md_in(bare, ref="apex-docs"):
    return {k: v for k, v in tree_files(bare, ref).items() if k.endswith(".md")}


RULES = ".claude/apex.json\n*.md\n!/.apex/**/*.md\n"
bare_t = seed_world(None, files={".claude/plasma-project.json": json.dumps({"team": True, "docs_branch": True}) + "\n", ".gitignore": RULES})
ct = team_clone(bare_t, A, "Ann Ay", True)
s.eq("tracked: set up", docs_branch(ct).returncode, 0)
helpers.write(ct, ".apex/project.md", "project\n")
helpers.write(ct, ".apex/subprojects/s/private/x.md", "v1\n")
s.eq("tracked: first publish", apex(ct, "docs", "commit", "-m", "one").returncode, 0)
helpers.write(ct, ".gitignore", RULES + "/.apex/subprojects/*/private/\n")  # the rule arrives after x.md was published
helpers.write(ct, ".apex/subprojects/s/private/x.md", "v2\n")
r = apex(ct, "docs", "commit", "-m", "two")
s.eq("tracked: a published document that became ignored: publish exit code", r.returncode, 0)
s.eq("tracked: it is published still", md_in(bare_t).get("subprojects/s/private/x.md"), b"v2\n")
helpers.write(ct, ".apex/project.md", "project 2\n")
s.eq("tracked: the next publish exit code", apex(ct, "docs", "commit", "-m", "three").returncode, 0)
s.eq("tracked: the next publish reached origin", md_in(bare_t).get("project.md"), b"project 2\n")
s.eq("tracked: nothing left modified in .apex/", helpers.git(os.path.join(ct, ".apex"), "status", "--porcelain"), "")

# solo, default branch: an untracked ignored document beside a normal one
bare_s = seed_world({}, files={".gitignore": RULES + "/.apex/subprojects/*/private/\n"})
cs = clone(bare_s)
helpers.write(cs, ".apex/project.md", "project\n")
helpers.write(cs, ".apex/subprojects/s/private/x.md", "x\n")
r = apex(cs, "docs", "commit", "-m", "docs")
s.eq("solo: an ignored untracked document does not fail the commit: exit code", r.returncode, 0)
s.eq("solo: the normal document is committed, the ignored one is not",
     sorted(k for k in helpers.git(cs, "ls-files", ".apex").split("\n") if k), [".apex/project.md"])

# a rule in the main checkout's own core.excludesFile
for label, rule in (("excludesFile", True), ("excludesFile control (no rule)", False)):
    bare_e = seed_world(None, files={".claude/plasma-project.json": json.dumps({"team": True, "docs_branch": True}) + "\n", ".gitignore": ".claude/apex.json\n"})  # no un-ignore line: it outranks core.excludesFile
    ce = team_clone(bare_e, A, "Ann Ay", True)
    s.eq("%s: set up" % label, docs_branch(ce).returncode, 0)
    ex = os.path.join(helpers.mkdtemp("apex-excl-"), "excludes")
    helpers.write(os.path.dirname(ex), "excludes", "/.apex/**/mine.md\n" if rule else "# no rule\n")
    helpers.git(ce, "config", "core.excludesFile", ex)
    helpers.write(ce, ".apex/project.md", "project\n")
    helpers.write(ce, ".apex/subprojects/s/mine.md", "mine\n")
    s.eq("%s: exit code" % label, apex(ce, "docs", "commit", "-m", "docs").returncode, 0)
    s.eq("%s: published documents" % label, sorted(md_in(bare_e)), ["project.md"] if rule else ["project.md", "subprojects/s/mine.md"])

# ---- a project of one person: docs_branch without team, and a pre-push hook that reads what is pushed ---------------------------
# The toy hook stands for a personal-data check: it logs each ref with the checkout it ran in, reads every commit origin lacks and
# speaks on stdout, as a check does.
# Seen red while docs_branch needed a team:
#   FAIL: solo: set up: exit code: got 2, want 0 (`project.docs_branch is true but project.team is not`)
# and, that refusal gone, while a refused push was read as one line of git's stderr and tried again:
#   FAIL: solo: the first push refused: the line names toy check: not today: ... failed (error: failed to push some refs to '...'): run this again
#   FAIL: solo: a save refused: one line, with what the hook said: origin refused the push after 3 tries: error: failed to push some refs to '...'
#   FAIL: solo: a save refused: the hook ran once: got 3, want 1
def hooked(repo):
    """An absolute core.hooksPath outside the clone. Returns (the refs pushed, each with its checkout; the file that refuses all)."""
    d = helpers.mkdtemp("apex-hooks-")
    log, no = os.path.join(d, "log"), os.path.join(d, "refuse-all")
    helpers.write(d, "pre-push", """#!/bin/sh
rc=0
while read -r _ sha ref _; do
    echo "$ref $(git rev-parse --show-toplevel)" >> '%s'
    for c in $(git rev-list "$sha" --not --remotes=origin); do
        git grep -q FORBIDDEN "$c" && { echo "toy check: commit $c holds a planted text"; rc=1; }
    done
done
[ -e '%s' ] && { echo "toy check: not today"; rc=1; }
exit $rc
""" % (fwd(log), fwd(no)), mode=0o755)
    helpers.git(repo, "config", "core.hooksPath", d)

    def ran():
        return [(ref, os.path.normcase(os.path.realpath(top))) for ref, _, top in (l.partition(" ") for l in read(log).splitlines())]
    return ran, no


def save(repo):
    return apex(repo, "docs", "commit", "-m", "documents")


bare_1 = seed_world({"docs_branch": True})
c1 = clone(bare_1)
ran, no = hooked(c1)
REF, IN_MAIN, IN_DOCS = "refs/heads/apex-docs", *(os.path.normcase(os.path.realpath(p)) for p in (c1, os.path.join(c1, ".apex")))
helpers.write(c1, ".apex/project.md", "mine\n")
helpers.write(os.path.dirname(no), "refuse-all", "")
refused("solo: the first push refused", c1, bare_1, "toy check: not today")
s.eq("solo: the first push refused: the hook ran once", ran(), [(REF, IN_MAIN)])
if os.path.exists(no):
    os.remove(no)
r = docs_branch(c1)
s.eq("solo: set up: exit code", r.returncode, 0)
set_up_ok("solo", c1, bare_1)
s.eq("solo: the hook ran for the first push of apex docs branch", ran(), [(REF, IN_MAIN)] * 2)
s.eq("solo: phase new needs no issue", apex(c1, "phase", "new", "auth").returncode, 0)
for n, text in enumerate(("mine 2\n", "mine 3\n"), start=1):
    helpers.write(c1, ".apex/project.md", text)
    r = save(c1)
    s.eq("solo: save %d: exit code" % n, (r.returncode, r.stderr), (0, ""))
    s.eq("solo: save %d is on origin" % n, tree_files(bare_1, "apex-docs").get("project.md"), text.encode())
    s.eq("solo: save %d: the hook ran, from .apex/" % n, ran()[2:], [(REF, IN_DOCS)] * n)
c2 = clone(bare_1, B, "Bea Bee")
s.eq("solo: a second clone sets up", docs_branch(c2).returncode, 0)
helpers.write(c1, ".apex/later.md", "later\n")
save(c1)
r = apex(c2, "phase", "list")
s.ok("solo: a second clone pulls before it lists, and no author is named",
     r.returncode == 0 and "01-auth" in r.stdout and "@" not in r.stdout and "pulled 1 commit" in r.stderr, r.stdout + r.stderr)
s.ok("solo: a document saved since is on its disk", os.path.exists(os.path.join(c2, ".apex", "later.md")))

# the hook refuses a save: said whole, tried once, nothing on origin, the save kept here
helpers.write(c1, ".apex/project.md", "FORBIDDEN\n")
helpers.write(c1, ".apex/notes.md", "notes\n")
origin0, runs = rev(bare_1, "apex-docs"), len(ran())
r = save(c1)
bad = rev(c1, "apex-docs")
s.eq("solo: a save refused: exit code", r.returncode, 1)
s.ok("solo: a save refused: one line, with what the hook said", len(lines(r)) == 1 and "toy check: commit %s holds a planted text" % bad in r.stderr, r.stderr)
s.eq("solo: a save refused: the hook ran once", len(ran()) - runs, 1)
s.eq("solo: a save refused: origin did not move", rev(bare_1, "apex-docs"), origin0)
s.eq("solo: a save refused: committed here", tree_files(c1, "apex-docs").get("project.md"), b"FORBIDDEN\n")
# corrected in a commit on top: the first one still holds the text, so the hook refuses again, until it is taken back as the line says
helpers.write(c1, ".apex/project.md", "corrected\n")
r = save(c1)
s.ok("solo: corrected on top: refused for the earlier commit", r.returncode == 1 and bad in r.stderr, r.stderr)
s.eq("solo: corrected on top: origin did not move", rev(bare_1, "apex-docs"), origin0)
back = re.search(r"`(git -C [^`]* reset -q [^`]*)`", r.stderr)
s.ok("solo: the line names the command that takes the commits back", bool(back), r.stderr)
if back:
    def take_back():
        """The command of the line, as typed in a shell."""
        r = subprocess.run([sysutil.posix_shell(), "-c", back.group(1)], env=helpers.clean_env(), capture_output=True, text=True, encoding="utf-8", errors="replace")
        s.eq("solo: the command that takes the commits back: exit code", (r.returncode, r.stderr), (0, ""))

    helpers.write(c2, ".apex/theirs.md", "theirs\n")  # origin moves on after the refusal, and this clone hears of it
    s.eq("solo: the second clone saves meanwhile", save(c2).returncode, 0)
    apex(c1, "phase", "list")
    take_back()
    r = save(c1)
    s.eq("solo: taken back and saved again: exit code", (r.returncode, r.stderr), (0, ""))
    now = tree_files(bare_1, "apex-docs")
    s.eq("solo: every document is on origin, corrected", [now.get(f) for f in ("project.md", "notes.md", "later.md")], [b"corrected\n", b"notes\n", b"later\n"])
    s.eq("solo: what the other clone saved meanwhile is there still", now.get("theirs.md"), b"theirs\n")
    # typed again later, when the documents are on origin: nothing to take back. Seen red with the commit written in the line:
    #   FAIL: solo: the same command later moves nothing: got (False, ' M project.md\n?? notes.md\n'), want (True, '')
    take_back()
    s.eq("solo: the same command later moves nothing",
         (rev(c1, "apex-docs") == rev(bare_1, "apex-docs"), helpers.git(os.path.join(c1, ".apex"), "status", "--porcelain")), (True, ""))
    s.eq("solo: no commit on origin holds the text", helpers.git(bare_1, "log", "--format=%h", "-SFORBIDDEN", "apex-docs"), "")

# the line's command is for a shell, so it names a checkout with a `$` in its path as that folder. Red while the path stood in
# double quotes:
#   FAIL: a checkout with a `$` in its path: the command runs: got (128, "fatal: cannot change to .<tmp>/a /.apex.: No such file or directory")
odd = os.path.join(helpers.mkdtemp("apex-odd-"), "a $b")
os.rename(clone(seed_world({"docs_branch": True})), odd)
hooked(odd)
s.eq("a checkout with a `$` in its path: set up: exit code", docs_branch(odd).returncode, 0)
helpers.write(odd, ".apex/project.md", "FORBIDDEN\n")
back = re.search(r"`(git -C [^`]* reset -q [^`]*)`", save(odd).stderr)
if s.ok("a checkout with a `$` in its path: the line names the command", bool(back)):
    r = subprocess.run([sysutil.posix_shell(), "-c", back.group(1)], env=helpers.clean_env(), capture_output=True, text=True, encoding="utf-8", errors="replace")
    s.eq("a checkout with a `$` in its path: the command runs", (r.returncode, r.stderr), (0, ""))

# a relative core.hooksPath names a folder of the main checkout, for a save too: its commit and its push
# Seen red: FAIL: relative hooks: a save runs the commit's hook and the push's: got [], want [('pre-commit', ...), ('pre-push', ...)]
bare_r = seed_world({"docs_branch": True})
c3 = clone(bare_r)
hook_log = os.path.join(helpers.mkdtemp("apex-hooks-"), "log")
for name in ("pre-commit", "pre-push"):
    helpers.write(c3, "toy-hooks/" + name, "#!/bin/sh\necho \"%s $(git rev-parse --show-toplevel)\" >> '%s'\n[ ! -e '%s' ]\n" % (name, fwd(hook_log), fwd(hook_log) + "-no-" + name),
                  mode=0o755)
helpers.git(c3, "config", "core.hooksPath", "toy-hooks")


def hooks_ran():
    """The hooks that ran since the last call, each with its checkout."""
    out = [(n, os.path.normcase(os.path.realpath(top))) for n, _, top in (l.partition(" ") for l in read(hook_log).splitlines())]
    helpers.write(os.path.dirname(hook_log), "log", "")
    return out


TOP, IN_APEX = (os.path.normcase(os.path.realpath(p)) for p in (c3, os.path.join(c3, ".apex")))
s.eq("relative hooks: set up", docs_branch(c3).returncode, 0)
s.eq("relative hooks: the first push runs the push's", hooks_ran(), [("pre-push", TOP)])
helpers.write(c3, ".apex/project.md", "one\n")
s.eq("relative hooks: a save", save(c3).returncode, 0)
s.eq("relative hooks: a save runs the commit's hook and the push's", hooks_ran(), [("pre-commit", IN_APEX), ("pre-push", IN_APEX)])
helpers.write(os.path.dirname(hook_log), "log-no-pre-push", "")
helpers.write(c3, ".apex/project.md", "two\n")
r = save(c3)
s.ok("relative hooks: the push's hook refuses a save", r.returncode == 1 and "the pre-push hook refused the push" in r.stderr, r.stderr)
s.eq("relative hooks: and nothing reached origin", tree_files(bare_r, "apex-docs").get("project.md"), b"one\n")

# a push that fails over HTTP ends as a hook's refusal does, exit 1 and no line for a ref, with no hook here: tried again, no hook named
# Seen red: FAIL: http: ... the pre-push hook refused the push, so nothing reached origin: error: Cannot access URL ...
bare_h = seed_world({"docs_branch": True}, docs={"project.md": "published\n"})
c5 = clone(bare_h)
s.eq("http: set up", docs_branch(c5).returncode, 0)
helpers.git(bare_h, "update-server-info")


class Files(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), lambda *a: Files(*a, directory=bare_h))
threading.Thread(target=server.serve_forever, daemon=True).start()
try:
    helpers.git(c5, "remote", "set-url", "origin", "http://127.0.0.1:%d/" % server.server_port)
    helpers.write(c5, ".apex/project.md", "mine\n")
    r = apex(c5, "docs", "commit", "-m", "documents", env={"no_proxy": "127.0.0.1"})
    s.ok("http: a failed push is tried again and names no hook", r.returncode == 1 and "after 3 tries" in r.stderr and "hook" not in r.stderr, r.stderr)
finally:
    server.shutdown()
    server.server_close()

# the list of what origin lacks is what a save takes
# Seen red: FAIL: ignored: the set-up lists what a save takes: documents origin lacks (3): AGENTS.local.md, private/x.md, project.md: ...
bare_g = seed_world({"docs_branch": True}, files={".gitignore": "/.apex/private/\n"})
c6 = clone(bare_g)
for rel, text in ((".gitignore", "AGENTS.local.md\n"), ("AGENTS.local.md", "mine alone\n"), ("private/x.md", "x\n"), ("project.md", "project\n")):
    helpers.write(c6, ".apex/" + rel, text)
r = docs_branch(c6)
s.ok("ignored: the set-up lists what a save takes", "documents origin lacks (1): project.md:" in r.stdout, r.stdout + r.stderr)
s.eq("ignored: the save", save(c6).returncode, 0)
s.eq("ignored: what the save took", sorted(tree_files(bare_g, "apex-docs")), ["project.md"])

# control: neither a team nor a documents branch: the save stays here
bare_0 = seed_world({})
c0 = clone(bare_0)
ran0, _ = hooked(c0)
helpers.write(c0, ".apex/project.md", "mine\n")
r = save(c0)
s.ok("solo, no docs_branch: committed here", r.returncode == 0 and ".apex/project.md" in tree_files(c0, "HEAD"), r.stderr)
s.eq("solo, no docs_branch: nothing pushed", (ran0(), rev(bare_0, "master") == rev(c0, "HEAD^")), ([], True))

# ---- a phase open while the documents move: its worktree, whose branch still tracks the old `.apex/`, goes on -------------------------
# The session, the list and the save were right once docs_branch needed no team; a folder of the old copy was not:
#   FAIL: open phase: a stage on the branch's old copy is refused, absolute path: got 0, want 2 (the row went to the old copy, and was lost)
OPEN, OTHER = "milestones/v1/phases/07-open", "milestones/v1/phases/08-other"
HEADER = "date\tkind\tsha\tdetail\trc\n"
bare_m = seed_world(None, files=dict({".gitignore": ".claude/apex.json\n"}, **{".apex/%s/%s" % (p, f): t for p in (OPEN, OTHER)
                                                                              for f, t in (("context.md", p + "\n"), ("audit.tsv", HEADER))}))
cm = clone(bare_m)
helpers.write(cm, ".claude/apex.json", json.dumps({"schema": 1, "project": {"default_branch_protected": True}}))
wm = helpers.add_worktree(cm, "phase-7")
SESSION = {"CLAUDE_CODE_SESSION_ID": "open-7"}


def real(path):
    return os.path.normcase(os.path.realpath(path or ""))


def answer(repo, *args):
    r = apex(repo, *args, "--json", env=SESSION)
    return json.loads(r.stdout) if r.stdout else {}


old, live = (os.path.join(d, ".apex", *OPEN.split("/")) for d in (wm, cm))
s.eq("open phase: bound before the move", apex(wm, "session", "attach", old, env=SESSION).returncode, 0)
s.eq("open phase: before the move its worktree's copy is the live one", real(answer(wm, "session").get("phase_dir")), real(old))
helpers.git(cm, "rm", "-r", "-q", "--cached", ".apex")
helpers.git(cm, "commit", "-q", "-m", "move the documents to apex-docs")
helpers.git(cm, "push", "-q", "origin", "%s:refs/heads/apex-docs" % helpers.git(cm, "commit-tree", "HEAD^:.apex", "-m", "apex documents").strip(),
            "HEAD:refs/heads/master")
helpers.write(cm, ".claude/apex.json", json.dumps({"schema": 1, "project": {"default_branch_protected": True, "docs_branch": True}}))
r = docs_branch(cm)
s.eq("open phase: the clone is set up: exit code", (r.returncode, r.stderr), (0, ""))
s.ok("open phase: its branch still tracks the old copy", ".apex/%s/context.md" % OPEN in helpers.git(wm, "ls-files"))
found = answer(wm, "session").get("phase_dir")
s.eq("open phase: the session bound before the move finds it in the main checkout", real(found), real(live))
s.eq("open phase: phase list reads the main checkout's .apex/", real(answer(wm, "phase", "list").get("plan_root")), real(os.path.join(cm, ".apex")))
r = apex(wm, "stage", found or "none", "planning", env=SESSION)
s.eq("open phase: a stage written from its worktree: exit code", (r.returncode, r.stderr), (0, ""))
s.ok("open phase: the row is in the main checkout's .apex/", "planning" in read(os.path.join(live, "audit.tsv")))
s.eq("open phase: and not in the branch's old copy", read(os.path.join(old, "audit.tsv")), HEADER)
for label, folder in (("absolute", old), ("relative", ".apex/" + OPEN)):  # what a session told before the move still types
    r = apex(wm, "stage", folder, "planning", env=SESSION)
    s.eq("open phase: a stage on the branch's old copy is refused, %s path" % label, r.returncode, 2)
    s.ok("open phase: the line names the main checkout's .apex/, %s path" % label, len(lines(r)) == 1 and fwd(os.path.join(cm, ".apex")) in fwd(r.stderr), r.stderr)
    s.eq("open phase: the old copy is untouched, %s path" % label, read(os.path.join(old, "audit.tsv")), HEADER)
# the one writer of audit.tsv refuses it, whoever asks. Seen red, `wave fix` past the gate of the others:
#   FAIL: open phase: a round of `wave fix` for the old copy is refused: rounds 1/3 (exit 0, the row in the old copy)
helpers.write(cm, ".claude/apex.json", json.dumps({"schema": 1, "project": {"default_branch_protected": True, "docs_branch": True, "checks": ["git --version"]}}))
for label, args in (("a round of `wave fix`", ("wave", "fix", "--part-dir", old, "--why", "a red check")),
                    ("a round", ("rounds", old, "--use", "red")), ("a part", ("subphase", "new", old, "piece"))):
    r = apex(wm, *args, env=SESSION)
    s.ok("open phase: %s for the old copy is refused" % label, r.returncode != 0 and "is an old copy" in r.stderr + r.stdout and "Traceback" not in r.stderr, r.stdout + r.stderr)
# the evidence is refused before any check runs (`wave merge --final` hands its folder on). Seen red with the writer's refusal alone:
#   FAIL: open phase: evidence for the old copy is refused before any check runs: ... ran: [.running 1 check from the project at <sha>., ...]
ran = []
try:
    core_verify.verify(wm, dir=old, say=ran.append)
    refusal = "no refusal"
except state.StateError as e:
    refusal = str(e)
s.ok("open phase: evidence for the old copy is refused before any check runs", "is an old copy" in refusal and not ran, "%s; ran: %s" % (refusal, ran))
s.eq("open phase: the old copy is as it was", (read(os.path.join(old, "audit.tsv")), sorted(os.listdir(old))), (HEADER, ["audit.tsv", "context.md"]))
s.eq("open phase: docs commit from its worktree", apex(wm, "docs", "commit", "-m", "stage", env=SESSION).returncode, 0)
s.ok("open phase: the stage is on origin's apex-docs", b"planning" in tree_files(bare_m, "apex-docs").get(OPEN + "/audit.tsv", b""))

# ---- each question goes to origin once: the calls of a command that reach it ------------------------------------------------------
# Seen red with the answer read again before the first push, one fetch per branch and the former name asked for every time:
#   FAIL: calls: docs branch: got ['ls-remote', 'fetch', 'fetch', 'ls-remote'], want ['ls-remote', 'fetch']
#   FAIL: calls: a save on apex-docs: got ['ls-remote', 'fetch', 'fetch', 'ls-remote', 'fetch', 'fetch', 'push'], want ['ls-remote', 'fetch', 'push']
#   FAIL: calls: a list: got ['ls-remote', 'fetch', 'fetch'], want ['ls-remote', 'fetch']
#   FAIL: calls: a save on the default branch: got ['ls-remote', 'fetch', 'ls-remote', 'fetch', 'push'], want ['ls-remote', 'fetch', 'push']
def calls(label, repo, *args):
    trace = os.path.join(helpers.mkdtemp("apex-trace-"), "trace")
    r = apex(repo, *args, env={"GIT_TRACE2": trace, "GIT_TRACE2_BRIEF": "1"})
    s.eq("%s: exit code" % label, (r.returncode, r.stderr), (0, ""))
    return re.findall(r"^start \S*git(?:\.exe)? .*? (ls-remote|fetch|push) ", read(trace), re.M)


SAVE = ["ls-remote", "fetch", "push"]
bare_n = seed_world({"docs_branch": True}, docs={"project.md": "published\n"})
cn = clone(bare_n)
s.eq("calls: docs branch", calls("calls: docs branch", cn, "docs", "branch"), ["ls-remote", "fetch"])
helpers.write(cn, ".apex/notes.md", "n\n")
s.eq("calls: a save on apex-docs", calls("calls: a save on apex-docs", cn, "docs", "commit", "-m", "n"), SAVE)
s.eq("calls: a list", calls("calls: a list", cn, "phase", "list"), ["ls-remote", "fetch"])
helpers.git(cn, "remote", "set-url", "origin", os.path.join(helpers.mkdtemp("apex-none-"), "no-such-repo"))
helpers.write(cn, ".apex/notes.md", "offline\n")
r = apex(cn, "docs", "commit", "-m", "offline")
s.eq("calls: origin out of reach: exit code", r.returncode, 1)
s.ok("calls: origin out of reach: the save says nothing was pushed", "fetch from origin failed, so nothing was pushed" in r.stderr, r.stderr)
cn = clone(seed_world({"team": True}))
helpers.write(cn, ".apex/notes.md", "n\n")
s.eq("calls: a save on the default branch", calls("calls: a save on the default branch", cn, "docs", "commit", "-m", "n"), SAVE)

# ---- the default branch is fetched by its full ref: a list takes what origin's branch holds ----------------------------------------
# Seen red: FAIL: full ref: phase list pulled the branch: got '', want 'n\n'
cn = clone(seed_world({"team": True}))
mover = clone(helpers.git(cn, "remote", "get-url", "origin").strip(), B, "Bea Bee")
helpers.git(mover, "tag", "master")
helpers.write(mover, ".apex/notes.md", "n\n")
helpers.git(mover, "add", ".apex/notes.md")
helpers.git(mover, "commit", "-q", "-m", "notes")
helpers.git(mover, "push", "-q", "origin", "refs/heads/master", "refs/tags/master")
r = apex(cn, "phase", "list")
s.eq("full ref: phase list: exit code", r.returncode, 0)
s.eq("full ref: phase list pulled the branch", read(os.path.join(cn, ".apex", "notes.md")), "n\n")

# ---- what the documents branch tracks already is saved whatever its ending, changed or deleted, named or not ----------------------
# Seen red while only the documents' own names were taken:
#   FAIL: tracked, named: a changed .json: exit code: got (1, 'apex docs commit: .apex/named.json matches no document of <clone>/.apex ...')
#   FAIL: tracked: the changed .json is saved, the deleted one is gone, ...: got close-record.json and cost.json as before ({... b'1\n' ...})
P = "milestones/v1/phases/01-a/"
bare_k = seed_world({"docs_branch": True}, docs={"project.md": "p\n", P + "research/cost.json": "1\n", P + "close-record.json": "1\n", "named.json": "1\n"})
ck = clone(bare_k)
s.eq("tracked: set up", docs_branch(ck).returncode, 0)
for rel, text in ((P + "research/cost.json", "2\n"), ("named.json", "2\n"), ("new.json", "n\n"), (".new.md", "n\n")):
    helpers.write(ck, ".apex/" + rel, text)
r = apex(ck, "docs", "commit", "-m", "named", ".apex/named.json")
s.eq("tracked, named: a changed .json: exit code", (r.returncode, r.stderr), (0, ""))
s.eq("tracked, named: only it is on origin", [tree_files(bare_k, "apex-docs").get(k) for k in ("named.json", P + "research/cost.json")], [b"2\n", b"1\n"])
r = apex(ck, "docs", "commit", "-m", "new", ".apex/new.json")
s.ok("tracked: a new .json named is refused", r.returncode == 1 and "matches no document" in r.stderr, r.stderr)
os.remove(os.path.join(ck, ".apex", *(P + "close-record.json").split("/")))
r = apex(ck, "docs", "commit", "-m", "all")
s.eq("tracked: a save with no PATH: exit code", (r.returncode, r.stderr), (0, ""))
s.eq("tracked: the changed .json is saved, the deleted one is gone, the new .json and the new dot file stay out", tree_files(bare_k, "apex-docs"),
     {"project.md": b"p\n", "named.json": b"2\n", P + "research/cost.json": b"2\n"})
os.remove(os.path.join(ck, ".apex", "named.json"))
r = apex(ck, "docs", "commit", "-m", "gone", ".apex/named.json")
s.eq("tracked, named: a deleted .json: exit code", (r.returncode, r.stderr), (0, ""))
s.ok("tracked, named: a deleted .json is gone from origin", "named.json" not in tree_files(bare_k, "apex-docs"))
# on the default branch the documents stay the only files taken
ck = clone(seed_world({}, files={".apex/x.json": "1\n"}))
helpers.write(ck, ".apex/x.json", "2\n")
r = apex(ck, "docs", "commit", "-m", "docs")
s.ok("tracked on the default branch: a changed .json stays out", "nothing to commit" in r.stdout, r.stdout + r.stderr)

# ---- "tracked" is what the branch's own commit holds, whatever somebody staged or removed in the index ---------------------------
# Seen red while the index was read: FAIL: index: ... got {... '.new': b'n\\n', 'new.json': b'n\\n', 'named.json': b'1\\n', 'old.json': b'1\\n', 'plain.json': b'1\\n'}
bare_i = seed_world({"docs_branch": True}, docs={"project.md": "p\n", "named.json": "1\n", "plain.json": "1\n", "old.json": "1\n"})
ci = clone(bare_i)
s.eq("index: set up", docs_branch(ci).returncode, 0)
wi = os.path.join(ci, ".apex")
for rel in ("new.json", ".new"):
    helpers.write(ci, ".apex/" + rel, "n\n")
helpers.git(wi, "add", "-f", "new.json", ".new")
helpers.git(wi, "rm", "-q", "named.json", "plain.json")
r = apex(ci, "docs", "commit", "-m", "named", ".apex/named.json")
s.eq("index, named: a `git rm`ed .json: exit code", (r.returncode, r.stderr), (0, ""))
s.ok("index, named: a `git rm`ed .json is gone from origin", "named.json" not in tree_files(bare_i, "apex-docs"), r.stdout)
helpers.git(wi, "mv", "old.json", "moved.json")
r = apex(ci, "docs", "commit", "-m", "all")
s.eq("index: a save with no PATH: exit code", (r.returncode, r.stderr), (0, ""))
s.eq("index: the removed and the moved .json are gone, the staged new files stay out", tree_files(bare_i, "apex-docs"), {"project.md": b"p\n"})
s.eq("index: what was staged stays staged", sorted(helpers.git(wi, "diff", "--cached", "--name-only").split()), [".new", "moved.json", "new.json"])
# the same for a document on the default branch
# Seen red: FAIL: index, default: ... got ['.apex/a.md', '.apex/b.md', '.apex/c.md'], want ['.apex/c.md']
ci = clone(seed_world({}, files={".apex/a.md": "a\n", ".apex/b.md": "b\n"}))
helpers.git(ci, "rm", "-q", ".apex/a.md")
r = apex(ci, "docs", "commit", "-m", "gone", ".apex/a.md")
s.eq("index, default, named: a `git rm`ed .md: exit code", (r.returncode, r.stderr), (0, ""))
helpers.git(ci, "mv", ".apex/b.md", ".apex/c.md")
r = apex(ci, "docs", "commit", "-m", "moved")
s.eq("index, default: a save after `git mv`: exit code", (r.returncode, r.stderr), (0, ""))
s.eq("index, default: the removed and the moved .md are gone", sorted(k for k in tree_files(ci, "HEAD") if k.startswith(".apex/")), [".apex/c.md"])
# a branch with no commit yet
ci = helpers.mkdtemp("apex-unborn-")
helpers.git(ci, "init", "-q", "-b", "master")
who(ci, A, "Ann Ay")
helpers.write(ci, ".apex/notes.md", "n\n")
r = apex(ci, "docs", "commit", "-m", "first")
s.eq("index: no commit yet: the document is saved", (r.returncode, r.stderr, list(tree_files(ci, "HEAD"))), (0, "", [".apex/notes.md"]))

# ---- a new ignored document that somebody force-staged stays out on the default branch too ----------------------------------------
# Seen red while the index said what was tracked there: FAIL: force-staged: the ignored document stays out: got (0, ['.apex/private/x.md', '.apex/project.md']), want (0, ['.apex/project.md'])
cf = clone(seed_world({}, files={".gitignore": "/.apex/private/\n"}))
for rel in ("project.md", "private/x.md"):
    helpers.write(cf, ".apex/" + rel, "n\n")
helpers.git(cf, "add", "-f", ".apex/private/x.md")
r = save(cf)
s.eq("force-staged: the ignored document stays out", (r.returncode, sorted(k for k in tree_files(cf, "HEAD") if k.startswith(".apex/"))), (0, [".apex/project.md"]))
s.eq("force-staged: and stays staged", helpers.git(cf, "diff", "--cached", "--name-only").split(), [".apex/private/x.md"])

# ---- every state a document can be in, on both branches: in HEAD, in the index, on the disk, matched by the ignore rules ---------
# A file is named by what holds it: h HEAD, i the index, d the disk, each `-` when it does not; under ign/ the rules match it.
# ign/kept.md was taken out with `git rm --cached` and not edited.
# Seen red, on both branches: FAIL: states on apex-docs: what the branch holds: got {'ign/h-d.md': b'new\n', ...}, want {..., 'ign/h-d.md': b'old\n', ...}
STATES = [(g, h + i + d) for g in ("ign", "ok") for h in ("h", "-") for i in ("i", "-") for d in ("d", "-")] + [("ign", "kept")]
held = {"%s/%s.md" % (g, c): "old\n" for g, c in STATES if c[0] != "-"}
for label, docs_on in (("states on apex-docs", True), ("states on the default branch", False)):
    bare_s = seed_world({"docs_branch": True}, docs=held) if docs_on else seed_world({}, files={".apex/" + p: t for p, t in held.items()})
    cs = clone(bare_s)
    if docs_on:
        s.eq("%s: set up" % label, docs_branch(cs).returncode, 0)
    repo, pre = (os.path.join(cs, ".apex"), "") if docs_on else (cs, ".apex/")
    helpers.write(cs, ".gitignore", "/.apex/ign/\n")
    for g, c in STATES:
        path = "%s/%s.md" % (g, c)
        disk = os.path.join(cs, ".apex", g, c + ".md")
        if c == "kept":
            helpers.git(repo, "rm", "-q", "--cached", pre + path)
            continue
        if c[:2] == "h-":
            helpers.git(repo, "rm", "-q", "--cached", pre + path)
        if c[2] == "d" or c[:2] == "-i":
            helpers.write(cs, ".apex/" + path, "new\n")
        if c[:2] == "-i":
            helpers.git(repo, "add", "-f", pre + path)
        if c[2] == "-" and os.path.exists(disk):
            os.remove(disk)
    r = save(cs)
    s.eq("%s: the save" % label, (r.returncode, r.stderr), (0, ""))
    saved = tree_files(bare_s, "apex-docs") if docs_on else tree_files(cs, "HEAD")
    want = {"%s/%s.md" % (g, c): b"new\n" for g, c in STATES if c[2] == "d" and (g == "ok" or c[:2] == "hi")}
    want.update({"ign/h-d.md": b"old\n", "ign/kept.md": b"old\n"})
    s.eq("%s: what the branch holds" % label, {k[len(pre):]: v for k, v in saved.items() if k.startswith(pre)}, want)
    s.eq("%s: the file taken out of git stays on the disk, and out of the index" % label,
         (read(os.path.join(cs, ".apex", "ign", "h-d.md")), helpers.git(repo, "ls-files", pre + "ign/h-d.md")), ("new\n", ""))

# ---- a clone of one other branch saves and sets up: the fetch writes the default branch's ref, so the question is answered ---------
# Seen red: FAIL: one other branch: set up: got (1, '... fetch from origin failed (fatal: Not a valid object name refs/remotes/origin/master) ...'), want (0, '')
bare_u = seed_world({"docs_branch": True, "default_branch": "master"}, docs={"project.md": "published\n"})
helpers.git(bare_u, "branch", "dev", "master")
cu = os.path.join(helpers.mkdtemp("apex-clone-"), "c")
helpers.git(os.path.dirname(cu), "clone", "-q", "--single-branch", "--branch", "dev", bare_u, cu)
who(cu, A, "Ann Ay")
r = docs_branch(cu)
s.eq("one other branch: set up", (r.returncode, r.stderr), (0, ""))
helpers.write(cu, ".apex/notes.md", "n\n")
r = save(cu)
s.eq("one other branch: a save reaches origin", (r.returncode, r.stderr, tree_files(bare_u, "apex-docs").get("notes.md")), (0, "", b"n\n"))

# ---- an answer nobody got is not a no ------------------------------------------------------------------------------------------
# the branch's former name: origin answers twice and then not, so whether it still holds `fwx-docs` is not known
# Seen red: FAIL: unanswered former name: exit code: got 0, want 1
bare_w3 = seed_world({"docs_branch": True}, docs={"project.md": "published\n"})
helpers.git(bare_w3, "branch", "-m", "apex-docs", "fwx-docs")
cw3 = clone(bare_w3)
asked_log = os.path.join(helpers.mkdtemp("apex-asked-"), "log")
helpers.write(os.path.dirname(asked_log), "upload-pack", "#!/bin/sh\necho >> '%s'\n[ $(wc -l < '%s') -eq 3 ] && exit 1\nexec git-upload-pack \"$@\"\n"
              % ((fwd(asked_log),) * 2), mode=0o755)
helpers.git(cw3, "config", "remote.origin.uploadpack", "'%s'" % fwd(os.path.join(os.path.dirname(asked_log), "upload-pack")))
refused("unanswered former name", cw3, bare_w3, "fetch from origin failed")
s.eq("unanswered former name: the command stopped at the unanswered question", read(asked_log).count("\n"), 3)

# ---- Windows: a file held open, then a working directory inside .apex/ ---------------------------------------------------------
if not WINDOWS:
    helpers.not_run_case("a stale .apex/ file held open and a working directory inside .apex/", "Windows only: a held handle blocks git's unlink there")
else:
    bare_w = seed_world({"team": True, "docs_branch": True}, docs={"project.md": "published\n"})
    cw = clone(bare_w, B, "Bea Bee")
    helpers.write(cw, ".apex/stale/held.md", "stale\n")
    held = os.path.join(cw, ".apex", "stale", "held.md")
    holder = subprocess.Popen([sys.executable, "-c", "import sys\nf = open(sys.argv[1], 'rb')\nprint('ready', flush=True)\nsys.stdin.read()", held],
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE, env=helpers.clean_env())
    holders = [holder]
    try:
        s.eq("held-open file: the holder is ready", holder.stdout.readline().strip(), b"ready")
        refused("held-open file refused, nothing changed", cw, bare_w, "held.md")
        cwd_holder = subprocess.Popen([sys.executable, "-c", "import sys\nprint('ready', flush=True)\nsys.stdin.read()"], cwd=os.path.join(cw, ".apex", "stale"),
                                      stdin=subprocess.PIPE, stdout=subprocess.PIPE, env=helpers.clean_env())
        holders.append(cwd_holder)
        holder.stdin.close()
        holder.wait()
        s.eq("working directory: the holder is ready", cwd_holder.stdout.readline().strip(), b"ready")
        refused("working directory inside .apex/ refused", cw, bare_w, "stale")
    finally:
        for p in holders:
            if p.stdin and not p.stdin.closed:
                p.stdin.close()
            p.wait()
    r = docs_branch(cw)
    s.eq("held-open file and working directory ended: exit code", r.returncode, 0)
    set_up_ok("released", cw, bare_w)

# ---- a push gets longer than the other calls to origin: its pre-push hook reads every file of the push, then the upload ------------
# A board of some MB was checked for longer than the one limit. Red before PUSH_TIMEOUT_S:
#   FAIL: a push whose hook outlasts the limit of a fetch: got (1, 'git push took longer than 1 s'), want (0, '')
from apex import docs_branch as db_timeouts  # noqa: E402

bare_t = helpers.mkdtemp("apex-bare-slow-")
helpers.git(bare_t, "init", "-q", "--bare")
slow = helpers.toy_repo({"README": "slow\n"})
helpers.git(slow, "remote", "add", "origin", bare_t)
helpers.write(slow, ".git/hooks/pre-push", "#!/bin/sh\nsleep 4\n", 0o755)
net, db_timeouts.NET_TIMEOUT_S = db_timeouts.NET_TIMEOUT_S, 1
try:
    s.eq("a push whose hook outlasts the limit of a fetch", db_timeouts.remote(slow, "push", "-q", "origin", "HEAD:refs/heads/slow"), (0, ""))
finally:
    db_timeouts.NET_TIMEOUT_S = net

s.done()
