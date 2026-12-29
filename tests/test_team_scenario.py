#!/usr/bin/env python3
"""The team flow of apex end to end in a toy world whose documents live on `apex-docs`: a bare remote in a temp folder (no network) and
four clones, A and B who open phases and push them at the same moment, C who never commits, D with no `user.email`. Each clone runs the
real `bin/apex` as its own process. It holds what no other test checks: the set-up of the four clones, the two writers at once, what a
reader sees of them, and a pushed phase removed on the documents branch. The refusals of a teammate's phase, `--take`, a clone with no
identity and the documents-only guard are test_state_cli.py's, test_team_gate_paths.py's and test_discuss.py's.

Seen red before `apex docs branch` existed, on part 2's head with this file copied in:
  FAIL: docs world: A: docs branch: exit code: got 2, want 0   (`apex docs: unknown verb: branch`)
Negative control, `_publishable` leaving out the files the documents branch tracks, so a removed phase's deletion is not saved:
  FAIL: 45 is gone from origin's tree: got ['45-gone'], want []
"""
import glob
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import helpers  # noqa: E402

s = helpers.Suite()
A, B, C = "a@example.test", "b@example.test", "c@example.test"
PHASES = ".apex/milestones/v1/phases"
ORIGIN_PHASES = "apex-docs:milestones/v1/phases"  # where the documents are on origin


def env_of(session):
    e = {k: "" for k in helpers.SESSION_VARS}
    e["CLAUDE_CODE_SESSION_ID"] = session
    # git's own `maintenance run --auto --detach` would outlive a command and keep its pipes open
    e.update(GIT_CONFIG_COUNT="2", GIT_CONFIG_KEY_0="maintenance.auto", GIT_CONFIG_VALUE_0="false", GIT_CONFIG_KEY_1="gc.auto", GIT_CONFIG_VALUE_1="0")
    return e


def run(repo, session, *args):
    return helpers.apex(repo, *args, env=env_of(session))


def spawn(repo, session, *args):
    """The command as a process that runs beside the others; wait() gives its CompletedProcess."""
    return subprocess.Popen([sys.executable, os.path.join(helpers.ROOT, "bin", "apex")] + list(args), cwd=repo,
                            env=helpers.clean_env(**env_of(session)), stdout=subprocess.PIPE, stderr=subprocess.PIPE)


def wait(p):
    out, err = p.communicate()
    text = lambda b: b.decode("utf-8", "replace").replace("\r\n", "\n")
    return subprocess.CompletedProcess(p.args, p.returncode, text(out), text(err))


def exits(label, r):
    """It exits 0, with no traceback."""
    s.eq("%s: exit code" % label, r.returncode, 0)
    s.ok("%s: no traceback" % label, "Traceback" not in r.stderr, r.stderr[-300:])


def js(text):
    try:
        got = json.loads(text)
    except ValueError:
        return {}
    return got if isinstance(got, dict) else {}


def rev(repo, ref="HEAD"):
    return helpers.git(repo, "rev-parse", ref).strip()


def who(repo, email, name=None):
    if email is None:
        for k in ("user.email", "user.name"):
            subprocess.run(["git", "-C", repo, "config", "--unset", k], capture_output=True, env=helpers.clean_env())
        return
    helpers.git(repo, "config", "user.email", email)
    helpers.git(repo, "config", "user.name", name or "Person " + email[0].upper())


def clone(bare, email, name=None):
    d = os.path.join(helpers.mkdtemp("apex-clone-"), "c")
    helpers.git(os.path.dirname(d), "clone", "-q", bare, d)
    who(d, email, name)
    return d


def tip(repo):
    """The head of the branch that holds the documents."""
    return rev(repo, "apex-docs")


def origin_names(bare):
    try:
        return sorted(helpers.git(bare, "ls-tree", "--name-only", ORIGIN_PHASES).split())
    except RuntimeError:  # nothing there on origin
        return []


def listed(repo, session):
    """(folder name, author's email) of each phase `phase list` shows; the list pulls first."""
    r = run(repo, session, "phase", "list", "--json")
    s.eq("phase list in %s: exit code" % os.path.basename(os.path.dirname(repo)), r.returncode, 0)
    return [(p["name"], (p["author"] or "").split(" ")[0]) for m in js(r.stdout).get("milestones", []) for p in m["phases"]]


# ---- the world: origin with the team switch and docs_branch, A, B, C, D --------------------------------------------------------------
seed = helpers.toy_repo({"README": "toy\n", ".claude/apex.json": json.dumps({"schema": 1, "project": {"team": True, "docs_branch": True}}) + "\n"})
bare = helpers.mkdtemp("apex-bare-")
helpers.git(bare, "init", "-q", "--bare", "-b", "master")
helpers.git(seed, "push", "-q", bare, "master")
ca, cb, cc, cd = clone(bare, A, "Ann Ay"), clone(bare, B, "Bea Bee"), clone(bare, C, "Cy Cee"), clone(bare, None)
# A's run creates apex-docs on origin; the others set up from it (D has no identity and creates nothing)
for label, c in (("A", ca), ("B", cb), ("C", cc), ("D", cd)):
    exits("%s: docs branch" % label, run(c, "s-" + label.lower(), "docs", "branch"))

# ---- A and B open phases from their issues at the same moment, then push at the same moment ----------------------------------
pa, pb = spawn(ca, "s-a", "phase", "new", "auth", "--issue", "VIT-42"), spawn(cb, "s-b", "phase", "new", "db", "--issue", "VIT-43")
ra, rb = wait(pa), wait(pb)
exits("A: phase new VIT-42", ra)
exits("B: phase new VIT-43", rb)
a42 = ra.stdout.strip()
b43 = rb.stdout.strip()
s.eq("A's phase takes the issue's number", os.path.basename(a42), "42-auth")
s.eq("B's phase takes the issue's number", os.path.basename(b43), "43-db")

# a commit lands on origin while the first push is in flight, so that push is rejected whoever pushes first
helpers.write(bare, "hooks/pre-receive", "#!/bin/sh\n[ -e raced ] && exit 0\n: > raced\nunset GIT_QUARANTINE_PATH GIT_OBJECT_DIRECTORY GIT_ALTERNATE_OBJECT_DIRECTORIES\n"
              "p=$(git rev-parse refs/heads/apex-docs)\nexport GIT_AUTHOR_NAME=r GIT_AUTHOR_EMAIL=r@example.test GIT_COMMITTER_NAME=r GIT_COMMITTER_EMAIL=r@example.test\n"
              "git update-ref refs/heads/apex-docs \"$(git commit-tree \"$p^{tree}\" -p \"$p\" -m racer)\" \"$p\"\n", mode=0o755)
pa = spawn(ca, "s-a", "docs", "commit", "-m", "A's phase")
pb = spawn(cb, "s-b", "docs", "commit", "-m", "B's phase")
ra, rb = wait(pa), wait(pb)
exits("A: docs commit", ra)
exits("B: docs commit", rb)
s.eq("origin holds both phases", origin_names(bare), ["42-auth", "43-db"])
s.ok("the race was run: one push at least was rejected", os.path.exists(os.path.join(bare, "raced")))
s.ok("origin's head is the head of whoever pushed last",
     tip(bare) in (tip(ca), tip(cb)), "origin %s, A %s, B %s" % (tip(bare), tip(ca), tip(cb)))
s.ok("neither push was forced: both documents commits are in origin's history",
     {tip(ca), tip(cb)} <= set(helpers.git(bare, "rev-list", "apex-docs").split()))

# ---- C never commits and sees both phases with their authors ------------------------------------------------------------
s.eq("C lists 42 and 43 with their authors", listed(cc, "s-c"), [("42-auth", A), ("43-db", B)])
s.eq("C is at origin's head", tip(cc), tip(bare))

# ---- a teammate makes no part in another's phase, with the documents on their own branch ---------------------------------------
listed(cb, "s-b")  # B pulls A's phase
a42_in_b = os.path.join(cb, PHASES, "42-auth")
r = run(cb, "s-b", "subphase", "new", a42_in_b, "sneak")
s.ok("B: subphase new in A's phase: refused, naming A and the way to take it",
     r.returncode == 1 and "was made by " + A in r.stderr and "apex session attach --take" in r.stderr, "%d %s" % (r.returncode, r.stderr[-300:]))
s.eq("B: no part made in A's phase", glob.glob("42.*", root_dir=a42_in_b), [])

# ---- a phase pushed and then cancelled leaves origin on the next docs commit -------------------------------------------------
exits("A: phase new VIT-45", run(ca, "s-a", "phase", "new", "gone", "--issue", "VIT-45"))
exits("A: docs commit of 45", run(ca, "s-a", "docs", "commit", "-m", "A opens 45"))
s.ok("45 is on origin", any(n.startswith("45-") for n in origin_names(bare)), str(origin_names(bare)))
gone = ([n for n in origin_names(bare) if n.startswith("45-")] or ["45-gone"])[0]
exits("A: phase remove 45", run(ca, "s-a", "phase", "remove", os.path.join(ca, PHASES, gone)))
exits("A: docs commit after removing pushed 45", run(ca, "s-a", "docs", "commit", "-m", "A cancels 45"))
s.eq("45 is gone from origin's tree", [n for n in origin_names(bare) if n.startswith("45-")], [])
s.eq("42 and 43 are still on origin", origin_names(bare), ["42-auth", "43-db"])
s.done()
