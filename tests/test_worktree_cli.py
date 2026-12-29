#!/usr/bin/env python3
"""`apex worktree phase --phase DIR`: the one maker of a phase's worktrees, end to end through bin/apex in a toy workspace with nested
repositories and the fake orca (tests/fake_orca.py, which makes real git worktrees under $FAKE_ORCA_DIR/workspaces/).

It asks Orca for `--name [<subproject>-]<milestone>-<phase>` (`<repo>-` first for a nested repository), `--branch apex/[<subproject>/]<milestone>-<phase>`,
`--base-branch <default>`, `--no-parent` and `--setup skip`, and prints one JSON line {path, branch, id} per distinct repository, however many parts
name it. A second call finds the worktree that holds the branch and makes none. Without `orca` on PATH it makes the git worktree `branch.md` made by
hand. With a failing Orca it exits 1 naming Orca's error and `git worktree list` is unchanged.

Seen red before the command existed:
  FAIL: worktree phase: exit code: got 2, want 0 (stderr 'apex: unknown command: worktree')
Controls, each seen red on commands/worktree.py changed in one place (first FAIL lines):
  - the call asks Orca for the default branch's sha instead of its name:  FAIL: orca asked: --base-branch: got '<sha>', want 'main'
  - a second call makes another worktree:                                  FAIL: second call: no worktree create: got 2, want 1
  - git fallback after an Orca failure:                                    FAIL: orca failing: git worktree list is unchanged: got 3 rows, want 2
"""
import glob
import json
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import helpers  # noqa: E402

sys.path.insert(0, os.path.join(helpers.ROOT, "lib"))
from apex import state  # noqa: E402
from apex.execute import guard  # noqa: E402

for k in helpers.SESSION_VARS:
    os.environ.pop(k, None)
s = helpers.Suite()
FAKE = os.path.join(helpers.ROOT, "tests", "fake_orca.py")
REAL_PATH = os.environ["PATH"]
real_name = os.path.realpath


def nested_repo(ws, name, branch):
    d = os.path.join(ws, name)
    os.makedirs(d)
    helpers.git(d, "init", "-q", "-b", branch)
    helpers.write(d, "README", "nested %s\n" % name)
    helpers.git(d, "add", "-A")
    helpers.git(d, "commit", "-q", "-m", name)
    return real_name(d)


def js(text):
    return json.loads(text)


def lines(text):
    return [json.loads(x) for x in text.splitlines() if x.strip()]


def world(**behave):
    """A workspace holding repo `a` (default branch `main`), a phase `cross` of three parts (a, the workspace, a again), and a fake orca on a
    PATH of its own: (ws, a, phase dir, fake orca dir, env for apex)."""
    ws = real_name(helpers.toy_repo({"README": "toy\n", ".gitignore": ".apex/\na/\n"}))
    a = nested_repo(ws, "a", "main")
    helpers.write(ws, ".claude/apex.json", json.dumps({"schema": 1, "project": {"name": "ws", "default_branch": "master",
                                                                                 "repos": {"a": {"path": "a", "default_branch": "main"}}}}))
    env = {"CLAUDE_CODE_SESSION_ID": "sess-1"}
    phase = helpers.apex(ws, "phase", "new", "cross", env=env).stdout.strip()
    for n, repo in (("x", "a"), ("y", None), ("z", "a")):
        folder = state.new_subphase(phase, n)
        helpers.write(folder, "plan.md", "---\n%s\n---\n" % json.dumps({"repo": repo} if repo else {}))
    d = helpers.mkdtemp("apex-wt-cli-orca-")
    helpers.stub(os.path.join(d, "bin"), "orca", "import runpy, sys\nsys.argv[0] = %r\nrunpy.run_path(%r, run_name='__main__')\n" % (FAKE, FAKE))
    helpers.write(d, "behave.json", json.dumps(behave))
    env.update(FAKE_ORCA_DIR=d, PATH=os.path.join(d, "bin") + os.pathsep + REAL_PATH, CLAUDE_CONFIG_DIR=helpers.mkdtemp("apex-wt-cli-conf-"))  # a seat's lean copy reads it
    return ws, a, phase, d, env


def calls(d, *prefix):
    try:
        with open(os.path.join(d, "calls.jsonl"), encoding="utf-8") as f:
            rows = [json.loads(x)["argv"] for x in f if x.strip()]
    except OSError:
        rows = []
    return [r for r in rows if r[:len(prefix)] == list(prefix)]


def flag(argv, name):
    return argv[argv.index(name) + 1] if name in argv else None


def rows(repo):
    return helpers.git(repo, "worktree", "list", "--porcelain").count("worktree ")


# ---- with orca on PATH -----------------------------------------------------------------------------------------------
ws, a, phase, d, env = world()
r = helpers.apex(ws, "worktree", "phase", "--phase", phase, env=env)
s.eq("worktree phase: exit code", r.returncode, 0)
got = lines(r.stdout)
s.eq("worktree phase: one line per distinct repository (a and the workspace, not three)", len(got), 2)
creates = calls(d, "worktree", "create")
s.eq("orca asked: two creations", len(creates), 2)
by_repo = {flag(c, "--repo"): c for c in creates}
ca, cw = by_repo.get("path:" + a, []), by_repo.get("path:" + ws, [])
s.eq("orca asked: the nested repository's name", flag(ca, "--name"), "a-v1-01-cross")
s.eq("orca asked: the workspace's name", flag(cw, "--name"), "v1-01-cross")
s.eq("orca asked: --branch", flag(ca, "--branch"), "apex/v1-01-cross")
s.eq("orca asked: --base-branch (the repository's default branch, its full ref)", flag(ca, "--base-branch"), "refs/heads/main")
s.eq("orca asked: --base-branch of the workspace", flag(cw, "--base-branch"), "refs/heads/master")
for c in (ca, cw):
    s.ok("orca asked: --no-parent and --setup skip", "--no-parent" in c and flag(c, "--setup") == "skip", " ".join(c))
s.eq("the lines: the branch of each", [x["branch"] for x in got], ["apex/v1-01-cross"] * 2)
s.ok("the lines carry Orca's id", all(x.get("id", "").startswith("wt_") and x.get("path") for x in got), repr(got))
paths = {x["path"] for x in got}
s.ok("the paths are Orca's, under its workspaces", all(os.sep + "workspaces" + os.sep in x for x in paths), repr(paths))
held = helpers.git(a, "worktree", "list", "--porcelain")
s.ok("the nested repository's worktree holds the branch", "branch refs/heads/apex/v1-01-cross" in held, held)

before = (rows(a), rows(ws))
r2 = helpers.apex(ws, "worktree", "phase", "--phase", phase, env=env)
s.eq("second call: exit code", r2.returncode, 0)
s.eq("second call: the same worktrees", sorted(x["path"] for x in lines(r2.stdout)), sorted(paths))
s.eq("second call: no worktree create", len(calls(d, "worktree", "create")), 2)
s.eq("second call: git worktree lists unchanged", (rows(a), rows(ws)), before)

# `apex session --json`: part_repos[].worktree is the worktree that holds the phase branch
# Seen red: FAIL: part_repos worktree = <ws>/.claude/worktrees/a-v1-01-cross, want <orca>/workspaces/a/a-v1-01-cross
sess = js(helpers.apex(ws, "session", "--json", env=env).stdout)
pr = sess.get("part_repos") or []
by_name = {os.path.basename(x["path"]): x["path"] for x in got}
s.eq("part_repos: the worktrees of the parts", [e["worktree"] for e in pr],
     [by_name.get("a-v1-01-cross"), by_name.get("v1-01-cross"), by_name.get("a-v1-01-cross")])

# ---- a subproject's phase: the name and the branch carry it --------------------------------------------------------------
ws2, a2, _, d2, env2 = world()
sub = helpers.apex(ws2, "phase", "new", "feat", "--subproject", "web", env=env2).stdout.strip()
helpers.write(sub, "plan.md", "---\n%s\n---\n" % json.dumps({"repo": "a"}))
r = helpers.apex(ws2, "worktree", "phase", "--phase", sub, env=env2)
s.eq("subproject phase: exit code", r.returncode, 0)
c = calls(d2, "worktree", "create")
s.eq("subproject phase: name", flag(c[0], "--name") if c else None, "a-web-v1-01-feat")
s.eq("subproject phase: branch", flag(c[0], "--branch") if c else None, "apex/web/v1-01-feat")

# ---- with no orca on PATH: the git worktree branch.md made by hand ----------------------------------------------------------
ws, a, phase, d, env = world()
only_git = helpers.mkdtemp("apex-wt-cli-git-")
env["PATH"] = helpers.git_tools(only_git)
r = helpers.apex(ws, "worktree", "phase", "--phase", phase, env=env)
s.eq("no orca: exit code", r.returncode, 0)
got = lines(r.stdout)
want_a = os.path.join(ws, ".claude", "worktrees", "a-v1-01-cross")
s.eq("no orca: the paths under the workspace's .claude/worktrees", sorted(x["path"] for x in got),
     sorted([want_a, os.path.join(ws, ".claude", "worktrees", "v1-01-cross")]))
s.ok("no orca: no id", all(x.get("id") is None for x in got), repr(got))
s.ok("no orca: the branch is held there", "branch refs/heads/apex/v1-01-cross" in helpers.git(a, "worktree", "list", "--porcelain"))
s.eq("no orca: from the default branch", os.path.isdir(want_a) and helpers.git(want_a, "rev-parse", "HEAD").strip(), helpers.git(a, "rev-parse", "main").strip())
r2 = helpers.apex(ws, "worktree", "phase", "--phase", phase, env=env)
s.eq("no orca, second call: exit code and the same paths", (r2.returncode, sorted(x["path"] for x in lines(r2.stdout))), (0, sorted(x["path"] for x in got)))

# ---- no default_branch in the configuration: origin/HEAD names it, and with neither the refusal names the field ------------------------
# Red before, with origin/HEAD there and without it (the negative control):
#   FAIL: no default_branch, origin/HEAD there: exit code: got 1, want 0
#   FAIL: no default_branch nor origin/HEAD, the workspace: the refusal names the field: apex worktree: the repository None has no default_branch in project.repos
for missing in ("the workspace", "a nested repository"):
    ws, a, phase, d, env = world()
    env["PATH"] = helpers.git_tools(helpers.mkdtemp("apex-wt-cli-git-"))
    helpers.write(ws, ".claude/apex.json", json.dumps({"schema": 1, "project": {
        "name": "ws", "default_branch": None if missing == "the workspace" else "master",
        "repos": {"a": {"path": "a", **({"default_branch": "main"} if missing == "the workspace" else {})}}}}))
    repo, branch, field = (ws, "master", "project.default_branch") if missing == "the workspace" else (a, "main", "project.repos.a.default_branch")
    r = helpers.apex(ws, "worktree", "phase", "--phase", phase, env=env)
    s.ok("no default_branch nor origin/HEAD, %s: the refusal names the field" % missing,
         r.returncode == 1 and "set %s in .claude/apex.json" % field in r.stderr and "None" not in r.stderr, r.stderr)
    helpers.git(repo, "update-ref", "refs/remotes/origin/" + branch, branch)
    helpers.git(repo, "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/" + branch)
    r = helpers.apex(ws, "worktree", "phase", "--phase", phase, env=env)
    s.eq("no default_branch, origin/HEAD there, %s: exit code" % missing, r.returncode, 0)
    s.eq("no default_branch, origin/HEAD there, %s: a worktree per repository" % missing, len(lines(r.stdout)), 2)

# ---- a declared folder that is no git repository of its own: refused, naming it; control: the nested repository -------------------------
# Red before:
#   FAIL: the declared folder is plain: exit code: got 0, want 1
for folder, code in (("plain", 1), ("a", 0)):
    ws, a, phase, d, env = world()
    env["PATH"] = helpers.git_tools(helpers.mkdtemp("apex-wt-cli-git-"))
    os.makedirs(os.path.join(ws, "plain"))
    helpers.write(ws, ".claude/apex.json", json.dumps({"schema": 1, "project": {"name": "ws", "default_branch": "master", "repos": {"a": {"path": folder}}}}))
    for repo, branch in ((ws, "master"), (a, "main")):
        helpers.git(repo, "update-ref", "refs/remotes/origin/" + branch, branch)
        helpers.git(repo, "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/" + branch)
    r = helpers.apex(ws, "worktree", "phase", "--phase", phase, env=env)
    s.eq("the declared folder is %s: exit code" % folder, r.returncode, code)
    if code:
        s.ok("the declared folder is plain: one line names it", len(r.stderr.splitlines()) == 1 and os.path.join(ws, "plain") in r.stderr, r.stderr)
        s.eq("the declared folder is plain: nothing made", (r.stdout, helpers.git(ws, "branch", "--list", "apex/*")), ("", ""))
    else:
        s.eq("the declared folder is a: a worktree per repository", len(lines(r.stdout)), 2)

# ---- a failing orca: exit 1 naming its error, nothing made ----------------------------------------------------------------
ws, a, phase, d, env = world(worktree_create_fail="boom from orca")
before = (rows(a), rows(ws))
r = helpers.apex(ws, "worktree", "phase", "--phase", phase, env=env)
s.eq("orca failing: exit code", r.returncode, 1)
s.ok("orca failing: stderr names Orca's error", "boom from orca" in r.stderr)
s.eq("orca failing: nothing on stdout", r.stdout.strip(), "")
s.eq("orca failing: git worktree list is unchanged", (rows(a), rows(ws)), before)
s.ok("orca failing: no .claude/worktrees folder", not os.path.exists(os.path.join(ws, ".claude", "worktrees")))

# ---- the phase branch exists already and no worktree holds it: it is checked out as it is, Orca on PATH or not ------------------
for label, with_orca in (("orca", True), ("no orca", False)):
    ws, a, phase, d, env = world()
    if not with_orca:
        env["PATH"] = helpers.git_tools(helpers.mkdtemp("apex-wt-cli-git-"))
    want = helpers.git(ws, "commit-tree", "HEAD^{tree}", "-p", "HEAD", "-m", "ahead").strip()
    helpers.git(ws, "branch", "apex/v1-01-cross", want)
    r = helpers.apex(ws, "worktree", "phase", "--phase", phase, env=env)
    s.eq("phase branch there already (%s): exit code" % label, r.returncode, 0)
    s.eq("phase branch there already (%s): the workspace's worktree is at its commit" % label,
         [helpers.git(x["path"], "rev-parse", "HEAD").strip() for x in lines(r.stdout)][1:], [want])

# ---- the phase branch is on origin alone (the phase was begun in another clone): the worktree starts at origin's commit ------------
# Seen red before the fix, the branch made again from the default branch:
#   FAIL: phase branch on origin alone (orca): the workspace's worktree is at its commit: got ['<default>'], want ['<origin>']
#   FAIL: phase branch on origin alone (no orca): the workspace's worktree is at its commit: got ['<default>'], want ['<origin>']
for label, with_orca in (("orca", True), ("no orca", False)):
    ws, a, phase, d, env = world()
    if not with_orca:
        env["PATH"] = helpers.git_tools(helpers.mkdtemp("apex-wt-cli-git-"))
    want = helpers.git(ws, "commit-tree", "HEAD^{tree}", "-p", "HEAD", "-m", "pushed").strip()
    helpers.git(ws, "remote", "add", "origin", "https://example.test/x.git")
    helpers.git(ws, "update-ref", "refs/remotes/origin/apex/v1-01-cross", want)  # as a fetch leaves it
    r = helpers.apex(ws, "worktree", "phase", "--phase", phase, env=env)
    s.eq("phase branch on origin alone (%s): exit code" % label, r.returncode, 0)
    s.eq("phase branch on origin alone (%s): the workspace's worktree is at its commit" % label,
         [helpers.git(x["path"], "rev-parse", "HEAD").strip() for x in lines(r.stdout)][1:], [want])

# ---- and when that worktree is not made, the branch the call made does not stay (the next call would check it out as it is, however stale) ---
# Seen red before the fix:
#   FAIL: branch from origin, orca failing: no local branch stays: got 'apex/v1-01-cross', want ''
#   FAIL: branch from origin, git worktree add failing: no local branch stays: got 'apex/v1-01-cross', want ''
#   FAIL: branch from the default branch, git worktree add failing: no local branch stays: got 'apex/v1-01-cross', want ''
# Control, seen red with the branch deleted whether this call made it or not: FAIL: branch there before, orca failing: it stays
for label, with_orca, source in (("from origin, orca failing", True, "origin"), ("from origin, git worktree add failing", False, "origin"),
                                 ("from the default branch, git worktree add failing", False, None)):
    ws, a, phase, d, env = world(**({"worktree_create_fail": "boom"} if with_orca else {}))
    repo = a if with_orca else ws  # the repository whose worktree fails
    if not with_orca:
        env["PATH"] = helpers.git_tools(helpers.mkdtemp("apex-wt-cli-git-"))
        helpers.write(ws, ".claude/worktrees/v1-01-cross/in-the-way", "x\n")
    if source:
        helpers.git(repo, "remote", "add", "origin", "https://example.test/x.git")
        helpers.git(repo, "update-ref", "refs/remotes/origin/apex/v1-01-cross", "HEAD")
    r = helpers.apex(ws, "worktree", "phase", "--phase", phase, env=env)
    s.eq("branch %s: exit code" % label, r.returncode, 1)
    s.eq("branch %s: no local branch stays" % label, helpers.git(repo, "branch", "--list", "apex/*").strip(), "")
ws, a, phase, d, env = world(worktree_create_fail="boom")
helpers.git(a, "branch", "apex/v1-01-cross")
helpers.git(a, "update-ref", "refs/remotes/origin/apex/v1-01-cross", "HEAD")
helpers.apex(ws, "worktree", "phase", "--phase", phase, env=env)
s.eq("branch there before, orca failing: it stays", helpers.git(a, "branch", "--list", "apex/*").strip(), "apex/v1-01-cross")

# ---- usage ---------------------------------------------------------------------------------------------------------------------
r = helpers.apex(ws, "worktree", "phase", env=env)
s.eq("no --phase: exit code", r.returncode, 2)
r = helpers.apex(ws, "worktree", "phase", "--phase", os.path.join(ws, "nowhere"), env=env)
s.eq("a folder that is no phase: exit code", r.returncode, 1)

# ---- apex worktree seat / remove: a second model's critique seat (16.3 T2) -----------------------------------------------------
# Seen red before the subcommands existed:
#   FAIL: worktree seat: exit code: got 2, want 0 (stderr 'apex worktree: argument subcommand: invalid choice' / usage)
# and, with `remove` that skipped the guard:  FAIL: planted core.hooksPath: remove exited 0 and the worktree is gone, want exit 3 and kept
# Controls: a remove with the guard's compare dropped fails "planted core.hooksPath"; with its stray check dropped fails "stray file".
def seat_of(ws, phase, step, env):
    """The seat's printed path, "" when the command printed none."""
    try:
        return js(helpers.apex(ws, "worktree", "seat", "--phase", phase, "--step", step, env=env).stdout).get("path", "")
    except ValueError:
        return ""


ws, a, phase, d, env = world()
r = helpers.apex(ws, "worktree", "seat", "--phase", phase, "--step", "premortem", env=env)
s.eq("worktree seat: exit code", r.returncode, 0)
seat = js(r.stdout) if r.returncode == 0 else {}
c = calls(d, "worktree", "create")
s.eq("seat before the phase worktree: top-level (--no-parent)", ("--no-parent" in c[0], flag(c[0], "--parent-worktree")) if c else None, (True, None))
s.eq("seat: named for the phase and step", flag(c[0], "--name") if c else None, "v1-01-cross-premortem")
s.eq("seat: made in the workspace's repository", flag(c[0], "--repo") if c else None, "path:" + ws)
s.ok("seat: prints path, branch and id", bool(seat.get("path")) and bool(seat.get("branch")) and str(seat.get("id", "")).startswith("wt_"), repr(seat))
sp = seat.get("path", "")
s.eq("seat: at the default branch's head", helpers.git(sp, "rev-parse", "HEAD").strip() if sp else None, helpers.git(ws, "rev-parse", "master").strip())
gitdir = helpers.git(sp, "rev-parse", "--absolute-git-dir").strip() if sp else ""
try:
    with open(os.path.join(gitdir, "apex-worker.json"), encoding="utf-8") as f:
        marker = json.load(f)
except OSError:
    marker = {}
s.eq("seat: marker role", marker.get("role"), "pre-mortem")
s.ok("seat: the settings copy is there", os.path.isfile(os.path.join(sp, ".claude", "settings.local.json")) if sp else False)
kept = sorted(glob.glob(os.path.join(helpers.git(ws, "rev-parse", "--path-format=absolute", "--git-common-dir").strip(), "apex", "seats", "*.json")))
try:
    with open(kept[0], encoding="utf-8") as f:
        saved = json.load(f)
except (IndexError, OSError):
    saved = {}
s.ok("seat: the guard's snapshot is saved under the apex folder, not in the seat's git dir", isinstance((saved.get("snapshot") or {}).get("refs"), dict) and saved.get("head")
     and not os.path.exists(os.path.join(gitdir, "apex-seat-guard.json")), repr(saved)[:200])

r = helpers.apex(ws, "worktree", "remove", "--path", sp, env=env)
s.eq("clean seat: remove exit code", r.returncode, 0)
s.ok("clean seat: the worktree is gone", not os.path.exists(sp))
s.eq("clean seat: Orca asked to remove it once", len(calls(d, "worktree", "rm")), 1)

# a planted core.hooksPath between seat and remove
ws, a, phase, d, env = world()
sp = seat_of(ws, phase, "postmortem", env)
helpers.git(ws, "config", "core.hooksPath", os.path.join(ws, "evil"))
r = helpers.apex(ws, "worktree", "remove", "--path", sp, env=env)
s.eq("planted core.hooksPath: exit code", r.returncode, 3)
s.ok("planted core.hooksPath: stderr names it", "core.hookspath" in r.stderr.lower(), r.stderr)
s.ok("planted core.hooksPath: the worktree is kept", os.path.isdir(sp))
s.eq("planted core.hooksPath: Orca was not asked to remove", len(calls(d, "worktree", "rm")), 0)

# a stray file in a read-only seat: kept, named, exit 1
ws, a, phase, d, env = world()
sp = seat_of(ws, phase, "premortem", env)
if sp:
    helpers.write(sp, "notes-left-behind.txt", "x\n")
r = helpers.apex(ws, "worktree", "remove", "--path", sp, env=env)
s.eq("stray file: exit code", r.returncode, 1)
s.ok("stray file: stderr names it", "notes-left-behind.txt" in r.stderr, r.stderr)
s.ok("stray file: the worktree is kept", os.path.isdir(sp))

# a relative core.hooksPath (plasma's own `githooks`, husky's `.husky/_`) set before the seat and never touched: a clean seat is removed
# Seen red before the fix: FAIL: relative hooksPath: remove exit code: got 3, want 0 (the hooks path changed to <seat>/githooks)
ws, a, phase, d, env = world()
helpers.write(ws, "githooks/pre-commit", "#!/bin/sh\n")
helpers.git(ws, "config", "core.hooksPath", "githooks")
sp = seat_of(ws, phase, "premortem", env)
r = helpers.apex(ws, "worktree", "remove", "--path", sp, env=env)
s.eq("relative hooksPath: remove exit code", r.returncode, 0)
s.ok("relative hooksPath: the worktree is gone", sp != "" and not os.path.exists(sp), r.stderr)
# and a change after the seat is still caught (negative control)
ws, a, phase, d, env = world()
helpers.git(ws, "config", "core.hooksPath", "githooks")
sp = seat_of(ws, phase, "premortem", env)
helpers.git(ws, "config", "core.hooksPath", "elsewhere")
r = helpers.apex(ws, "worktree", "remove", "--path", sp, env=env)
s.eq("relative hooksPath changed after the seat: exit code", r.returncode, 3)

# a phase branch held by a worktree Orca does not list (a legacy .claude/worktrees one): the seat is top-level, and the repository is registered first
# Seen red before the fix: FAIL: legacy holder: seat is top-level: got (False, 'path:<ws>/.claude/worktrees/v1-01-cross'), want (True, None)
ws, a, phase, d, env = world()
legacy = os.path.join(ws, ".claude", "worktrees", "v1-01-cross")
helpers.git(ws, "worktree", "add", "-q", "-b", "apex/v1-01-cross", legacy)
r = helpers.apex(ws, "worktree", "seat", "--phase", phase, "--step", "postmortem", env=env)
s.eq("legacy holder: seat exit code", r.returncode, 0)
c = calls(d, "worktree", "create")
s.eq("legacy holder: seat is top-level", ("--no-parent" in c[-1], flag(c[-1], "--parent-worktree")) if c else None, (True, None))
s.eq("legacy holder: the repository was registered with Orca", len(calls(d, "repo", "add")), 1)

# once the phase worktree holds the phase branch the seat is its child
ws, a, phase, d, env = world()
wts = {os.path.basename(x["path"]): x["path"] for x in lines(helpers.apex(ws, "worktree", "phase", "--phase", phase, env=env).stdout)}
r = helpers.apex(ws, "worktree", "seat", "--phase", phase, "--step", "premortem", env=env)
s.eq("child seat: exit code", r.returncode, 0)
c = calls(d, "worktree", "create")[-1]
s.eq("child seat: --parent-worktree is the phase worktree", flag(c, "--parent-worktree"), "path:" + wts.get("v1-01-cross", ""))

# no orca on PATH: a detached git worktree, removed by git
ws, a, phase, d, env = world()
env["PATH"] = helpers.git_tools(helpers.mkdtemp("apex-wt-cli-git-"))
r = helpers.apex(ws, "worktree", "seat", "--phase", phase, "--step", "premortem", env=env)
s.eq("no orca seat: exit code", r.returncode, 0)
sp = js(r.stdout)["path"] if r.returncode == 0 else ""
s.ok("no orca seat: under .claude/worktrees, no id", os.sep + os.path.join(".claude", "worktrees") + os.sep in sp and "\"id\": null" in r.stdout, sp)
r = helpers.apex(ws, "worktree", "remove", "--path", sp, env=env)
s.eq("no orca seat: remove exit code", r.returncode, 0)
s.ok("no orca seat: removed", not os.path.exists(sp))

# the baseline is not in the seat's git dir (the shared .git/worktrees/<name>/, which the watched seat can rewrite): a file planted there is not read
# Seen red before the fix: FAIL: forged baseline in the seat's git dir: remove exit code: got 0, want 3 (the worktree was removed)
ws, a, phase, d, env = world()
sp = seat_of(ws, phase, "premortem", env)
helpers.git(ws, "config", "core.hooksPath", os.path.join(ws, "evil"))
gd = helpers.git(sp, "rev-parse", "--absolute-git-dir").strip()
forged = guard.snapshot(ws, "refs/heads/apex/v1-01-cross", ["refs/heads/master"])  # the tampered state, passed off as the baseline
with open(os.path.join(gd, "apex-seat-guard.json"), "w", encoding="utf-8", newline="\n") as f:
    json.dump({"head": helpers.git(sp, "rev-parse", "HEAD").strip(), "snapshot": forged}, f)
r = helpers.apex(ws, "worktree", "remove", "--path", sp, env=env)
s.eq("forged baseline in the seat's git dir: remove exit code", r.returncode, 3)
s.ok("forged baseline in the seat's git dir: the worktree is kept", os.path.isdir(sp))

# a path that is no seat: a directory outside any repository, and a path that does not exist (with a baseline file in the current folder)
# Seen red before the fix: FAIL: remove of a directory outside any repository: stderr names it, no traceback: Traceback ... TypeError: expected str, bytes or os.PathLike object, not NoneType
#   and: FAIL: remove of a path that does not exist: stderr names it and says it is no seat: ... the seat <path> is read-only and left HEAD moved ...
ws, a, phase, d, env = world()
outside = real_name(helpers.mkdtemp("apex-wt-cli-outside-"))
r = helpers.apex(ws, "worktree", "remove", "--path", outside, env=env)
s.eq("remove of a directory outside any repository: exit code", r.returncode, 1)
s.ok("remove of a directory outside any repository: stderr names it, no traceback", outside in r.stderr and "Traceback" not in r.stderr, r.stderr)
helpers.write(ws, "apex-seat-guard.json", json.dumps({"head": "0" * 40, "snapshot": guard.snapshot(ws, "refs/heads/apex/v1-01-cross", ["refs/heads/master"])}))
missing = os.path.join(ws, "nowhere")
r = helpers.apex(ws, "worktree", "remove", "--path", missing, env=env)
s.eq("remove of a path that does not exist: exit code", r.returncode, 1)
s.ok("remove of a path that does not exist: stderr names it and says it is no seat", missing in r.stderr and "not a seat" in r.stderr, r.stderr)
s.eq("remove of a path that does not exist: Orca was not asked to remove", len(calls(d, "worktree", "rm")), 0)

# ---- git and Orca are handed the default branch by its full ref: the local one, which may hold commits not pushed yet, else origin's --------
# Seen red: FAIL: origin ahead of the local default branch (orca): the phase worktree starts at the local one: got ['<origin>'], want ['<local>']
for label, with_orca in (("orca", True), ("no orca", False)):
    for what, local in (("origin ahead of the local default branch", True), ("no local default branch", False)):
        ws, a, phase, d, env = world()
        if not with_orca:
            env["PATH"] = helpers.git_tools(helpers.mkdtemp("apex-wt-cli-git-"))
        other = helpers.git(ws, "commit-tree", "HEAD^{tree}", "-p", "HEAD", "-m", "other").strip()
        helpers.git(ws, "remote", "add", "origin", "https://example.test/x.git")  # with it, git can set an upstream from origin's ref
        helpers.git(ws, "update-ref", "refs/remotes/origin/master", other)
        helpers.git(ws, "tag", "master", other if local else "HEAD")
        want = helpers.git(ws, "rev-parse", "refs/heads/master").strip() if local else other
        if not local:
            helpers.git(ws, "checkout", "-q", "-b", "side")
            helpers.git(ws, "branch", "-q", "-D", "master")
        r = helpers.apex(ws, "worktree", "phase", "--phase", phase, env=env)
        s.eq("%s (%s): the phase worktree starts at %s" % (what, label, "the local one" if local else "origin's"),
             [helpers.git(x["path"], "rev-parse", "HEAD").strip() for x in lines(r.stdout)][1:], [want])
        s.eq("%s (%s): the phase branch tracks nothing" % (what, label), helpers.git(ws, "config", "--default", "", "--get", "branch.apex/v1-01-cross.merge").strip(), "")
        sp = seat_of(ws, phase, "premortem", env)
        s.eq("%s (%s): the seat starts there too" % (what, label), helpers.git(sp, "rev-parse", "HEAD").strip() if sp else None, want)

# ---- a seat whose folder is gone: the shared git setup is compared all the same, and a clean one gives up its baseline ----------------------
for changed, code in ((True, 3), (False, 0)):
    ws, a, phase, d, env = world()
    env["PATH"] = helpers.git_tools(helpers.mkdtemp("apex-wt-cli-git-"))
    sp = seat_of(ws, phase, "premortem", env)
    shutil.rmtree(sp, onerror=lambda f, p, e: (os.chmod(p, 0o700), f(p)))
    if changed:
        helpers.git(ws, "config", "core.hooksPath", os.path.join(ws, "evil"))
    r = helpers.apex(ws, "worktree", "remove", "--path", sp, env=env)
    label = "seat folder gone, setup changed" if changed else "seat folder gone"
    s.eq("%s: exit code" % label, r.returncode, code)
    if changed:
        s.ok("%s: stderr names it" % label, "core.hookspath" in r.stderr.lower(), r.stderr)
    s.eq("%s: the baseline is kept only with a change" % label, len(glob.glob(os.path.join(ws, ".git", "apex", "seats", "*.json"))), 1 if changed else 0)

# ---- remove takes the seat as it was made: its branch and Orca's id, not what is checked out in it now ----------------------------------------
for with_orca in (True, False):
    ws, a, phase, d, env = world()
    if not with_orca:
        env["PATH"] = helpers.git_tools(helpers.mkdtemp("apex-wt-cli-git-"))
    sp = seat_of(ws, phase, "premortem", env)
    helpers.git(sp, "checkout", "-q", "-b", "keep-me")
    r = helpers.apex(ws, "worktree", "remove", "--path", sp, env=env)
    s.eq("seat on another branch (orca %s): exit code" % with_orca, r.returncode, 0)
    s.eq("seat on another branch (orca %s): that branch stays" % with_orca, helpers.git(ws, "branch", "--list", "keep-me").strip(), "keep-me")

# a baseline that holds no record of the seat is no seat's
ws, a, phase, d, env = world()
sp = seat_of(ws, phase, "premortem", env)
for f in glob.glob(os.path.join(ws, ".git", "apex", "seats", "*.json")):
    with open(f, encoding="utf-8") as h:
        kept = json.load(h)
    kept.pop("branch", None)
    with open(f, "w", encoding="utf-8") as h:
        json.dump(kept, h)
r = helpers.apex(ws, "worktree", "remove", "--path", sp, env=env)
s.eq("a baseline with no record: refused as no seat", (r.returncode, "not a seat" in r.stderr, os.path.isdir(sp)), (1, True, True))

# ---- remove: the id is the one Orca lists for the path, the branch is the seat's own, and the baseline has one shape -----------------------------
def edit_baseline(ws, change):
    for f in glob.glob(os.path.join(ws, ".git", "apex", "seats", "*.json")):
        with open(f, encoding="utf-8") as h:
            kept = json.load(h)
        change(kept)
        with open(f, "w", encoding="utf-8") as h:
            json.dump(kept, h)


ws, a, phase, d, env = world()
env["PATH"] = helpers.git_tools(helpers.mkdtemp("apex-wt-cli-git-"))
sp = seat_of(ws, phase, "premortem", env)
helpers.git(ws, "branch", "keep-me")
edit_baseline(ws, lambda k: k.update(branch="keep-me"))
r = helpers.apex(ws, "worktree", "remove", "--path", sp, env=env)
s.eq("the branch deleted is the seat's own",
     (r.returncode, os.path.exists(sp), helpers.git(ws, "branch", "--list", "keep-me").strip()), (0, False, "keep-me"))

# Seen red: FAIL: baseline shape, a NUL in the branch: one line: got (1, False, 28, False), want (1, True, 1, True)
for label, change in (("a number for a branch", lambda k: k.update(branch=7)),
                      ("a list for the hook files", lambda k: k["snapshot"].update(hooks=[])),
                      ("no sha for the default branch", lambda k: k["snapshot"]["refs"].update({"refs/heads/master": None})),
                      ("a list for the whole file", lambda k: k.update(snapshot=[])),
                      ("a NUL in the branch", lambda k: k.update(branch="\x00/" + os.path.basename(sp))),
                      ("brackets too deep to read", None)):
    ws, a, phase, d, env = world()
    sp = seat_of(ws, phase, "premortem", env)
    if change:
        edit_baseline(ws, change)
    else:
        for f in glob.glob(os.path.join(ws, ".git", "apex", "seats", "*.json")):
            helpers.write(os.path.dirname(f), os.path.basename(f), "[" * 100000)
    r = helpers.apex(ws, "worktree", "remove", "--path", sp, env=env)
    s.eq("baseline shape, %s: one line" % label,
         (r.returncode, "not a seat" in r.stderr, len(r.stderr.strip().splitlines()), os.path.isdir(sp)), (1, True, 1, True))

# ---- a seat whose folder is gone leaves no registration behind, so the next one of its step is made in its place --------------------------------
for with_orca in (True, False):
    ws, a, phase, d, env = world()
    if not with_orca:
        env["PATH"] = helpers.git_tools(helpers.mkdtemp("apex-wt-cli-git-"))
    sp = seat_of(ws, phase, "premortem", env)
    shutil.rmtree(sp, onerror=lambda f, p, e: (os.chmod(p, 0o700), f(p)))
    r = helpers.apex(ws, "worktree", "remove", "--path", sp, env=env)
    s.eq("folder gone (orca %s): removed, with nothing left to say" % with_orca, (r.returncode, js(r.stdout or "{}").get("notes")), (0, []))
    s.eq("folder gone (orca %s): the next seat takes its place" % with_orca, seat_of(ws, phase, "premortem", env), sp)

ws, a, phase, d, env = world()
env["PATH"] = helpers.git_tools(helpers.mkdtemp("apex-wt-cli-git-"))
sp = seat_of(ws, phase, "premortem", env)
shutil.rmtree(sp, onerror=lambda f, p, e: (os.chmod(p, 0o700), f(p)))
helpers.git(ws, "worktree", "prune")  # Seen red: FAIL: folder and registration gone: nothing is said to stay: {..."git still lists ...
r = helpers.apex(ws, "worktree", "remove", "--path", sp, env=env)
s.ok("folder and registration gone: nothing is said to stay", r.returncode == 0 and "still lists" not in r.stdout and "not a working tree" in r.stdout, r.stdout + r.stderr)

ws, a, phase, d, env = world(rm_fail="boom")
sp = seat_of(ws, phase, "premortem", env)
shutil.rmtree(sp, onerror=lambda f, p, e: (os.chmod(p, 0o700), f(p)))
r = helpers.apex(ws, "worktree", "remove", "--path", sp, env=env)
s.ok("folder gone and Orca refuses: the line says it stays", r.returncode == 0 and "Orca still lists" in r.stdout, r.stdout + r.stderr)

# ---- the seat starts at the configured default branch, whatever origin/HEAD's is called ----------------------------------------------------
ws, a, phase, d, env = world()
other = helpers.git(ws, "commit-tree", "HEAD^{tree}", "-p", "HEAD", "-m", "other").strip()
helpers.git(ws, "update-ref", "refs/remotes/origin/develop", other)
helpers.git(ws, "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/develop")
sp = seat_of(ws, phase, "premortem", env)
s.eq("seat beside another branch on origin/HEAD: at the configured one's head", helpers.git(sp, "rev-parse", "HEAD").strip() if sp else None,
     helpers.git(ws, "rev-parse", "refs/heads/master").strip())

# usage
r = helpers.apex(ws, "worktree", "seat", "--phase", phase, "--step", "bogus", env=env)
s.eq("seat with an unknown step: exit code", r.returncode, 2)
r = helpers.apex(ws, "worktree", "remove", "--path", os.path.join(ws, "nowhere"), env=env)
s.eq("remove of a folder that is no seat: exit code", r.returncode, 1)

s.done()
