#!/usr/bin/env python3
"""`apex tags list|check|record`: the catalogue in force, the parcel of base...HEAD, and a review record checked and posted, in a toy
standalone apex repository with no plasma and no .claude/apex.json.

`list` and `check` run through the real bin/apex; `record --post` runs the handler in-process with core.gh's api and pages replaced
by fakes (no fake tool on PATH).

Seen red before the rows existed (bin/apex had no `tags` object):
  FAIL: tags list: exit 0 and the source line: got (2, '', 'apex: unknown command: tags')
"""
import io
import json
import os
import subprocess
import sys
from contextlib import redirect_stderr, redirect_stdout

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import helpers  # noqa: E402

sys.path.insert(0, os.path.join(helpers.ROOT, "lib"))
s = helpers.Suite()

CAT = {"schema": 1, "unmatched": "medium",
       "tags": {"area:docs": {"floor": "low", "paths": ["**/*.md"]}, "area:hooks": {"floor": "critical", "paths": ["hooks/**"]},
                "area:core": {"floor": "high", "paths": ["lib/**"]}}}


def first(r):
    return (r.returncode, r.stdout.strip().splitlines()[:1], r.stderr.strip().splitlines()[:1])


repo = helpers.toy_repo({"README.md": "toy\n", "lib/a.py": "a = 1\n"})
r = helpers.apex(repo, "tags", "list", "--base", "master")
s.eq("tags list: exit 0 and the source line", first(r)[:2], (0, ["catalogue: default"]))
s.ok("tags list names the default's tags with their floors", "area:hooks" in r.stdout and "critical" in r.stdout, r.stdout)
helpers.git(repo, "checkout", "-q", "-b", "work")
helpers.write(repo, ".github/tags.json", json.dumps(CAT))
helpers.git(repo, "add", "-A")
helpers.git(repo, "commit", "-qm", "catalogue")
r = helpers.apex(repo, "tags", "list", "--base", "work")
s.eq("tags list --base work reads the ref's catalogue", first(r)[:2], (0, ["catalogue: work:.github/tags.json"]))
r = helpers.apex(repo, "tags", "list")
s.eq("tags list with no --base and no default_branch: exit 2 naming --base", (r.returncode, "--base" in r.stderr), (2, True))

# check: the parcel of base...HEAD; the base's catalogue (none: the default) decides
helpers.git(repo, "checkout", "-q", "-b", "change", "master")
helpers.write(repo, "README.md", "more\n")
helpers.git(repo, "commit", "-qam", "docs")
r = helpers.apex(repo, "tags", "check", "--base", "master")
s.eq("tags check: a docs change is low by the default", first(r), (0, ["low [area:docs]: README.md is area:docs"], []))
r = helpers.apex(repo, "tags", "check", "--base", "master", "--labels", "sev:high,wontfix")
s.eq("tags check --labels: a sev: label raises", first(r)[:2], (0, ["high [area:docs]: labelled sev:high"]))
helpers.write(repo, ".claude/settings.json", "{}\n")
helpers.git(repo, "add", "-A")
helpers.git(repo, "commit", "-qm", "hooks")
r = helpers.apex(repo, "tags", "check", "--base", "master", "--json")
got = json.loads(r.stdout) if r.returncode == 0 else r.stderr
s.eq("tags check --json: severity, tags, source", (got.get("severity"), got.get("tags"), got.get("source")) if isinstance(got, dict) else got,
     ("critical", ["area:agent-config", "area:docs", "area:hooks"], "default"))
TASK = {"id": "T1", "part": 1, "type": "feature", "wave": 1, "files": ["a.py"], "depends_on": [], "tests": [], "size": "small", "ui": True}
PLAN = {"size": {"tag": "small", "parts": 1, "agents": 1}, "tasks": [TASK], "not_built": [], "later": [],
        "criteria": [{"id": c, "text": "it works", "measure": "t.py"} for c in ("C1", "C2")]}


def plan_text(plan):
    return "---\n" + json.dumps(plan) + "\n---\n"


phase = helpers.mkdtemp("apex-phase-")
helpers.write(phase, "12.1-x/plan.md", plan_text(PLAN))
helpers.git(repo, "reset", "-q", "--hard", "HEAD~1")
r = helpers.apex(repo, "tags", "check", "--base", "master", "--phase", phase)
s.eq("tags check --phase: a ui task adds surface:ui", first(r)[:2], (0, ["medium [area:docs, surface:ui]: a ui task"]))
odd = os.path.join(helpers.mkdtemp("apex-phase-"), "[x]")  # brackets in the path are part of the name, not a pattern
helpers.write(odd, "12.1-x/plan.md", plan_text(PLAN))
r = helpers.apex(repo, "tags", "check", "--base", "master", "--phase", odd)
s.eq("tags check --phase in a folder with brackets: its part's ui task counts", first(r)[:2], (0, ["medium [area:docs, surface:ui]: a ui task"]))
# a plan with a value of the wrong type is one line that names the field. Red before:
#   FAIL: tags check --phase, tasks that is a number: exit 1 and one line that names the field: exit 1: Traceback ... TypeError: 'int' object is not iterable
for label, plan, why in (("tasks that is a number", dict(PLAN, tasks=5), "tasks: must be a list"),
                         ("tags that is a number", dict(PLAN, tasks=[dict(TASK, tags=3)]), "tasks[T1].tags: must be a list of tag names")):
    wrong = helpers.mkdtemp("apex-phase-")
    helpers.write(wrong, "12.1-x/plan.md", plan_text(plan))
    r = helpers.apex(repo, "tags", "check", "--base", "master", "--phase", wrong)
    lines = r.stderr.strip().splitlines()
    s.ok("tags check --phase, %s: exit 1 and one line that names the field" % label,
         r.returncode == 1 and len(lines) == 1 and lines[0].startswith("apex tags: ") and lines[0].endswith(why),
         "exit %d: %s" % (r.returncode, r.stderr[-300:]))
# Seen red:
#   FAIL: tags check --phase over a part named '12.1-a b': exit 1 and one line that names it: exit 1: Traceback (most recent call last):
bad = helpers.mkdtemp("apex-phase-")
helpers.write(bad, "12.1-a b/plan.md", "---\n{}\n---\n")
r = helpers.apex(repo, "tags", "check", "--base", "master", "--phase", bad)
s.ok("tags check --phase over a part named '12.1-a b': exit 1 and one line that names it",
     r.returncode == 1 and len(r.stderr.strip().splitlines()) == 1 and r.stderr.startswith("apex tags: the folder '12.1-a b'"),
     "exit %d: %s" % (r.returncode, r.stderr))
r = helpers.apex(repo, "tags", "check", "--base", "HEAD")
s.eq("tags check with nothing changed: exit 1, never low", (r.returncode, "no changed path" in r.stderr), (1, True))
# a malformed catalogue at the base: exit 1 naming the field, never the default
helpers.git(repo, "checkout", "-q", "master")
helpers.write(repo, ".github/tags.json", json.dumps(dict(CAT, unmatched="urgent")))
helpers.git(repo, "add", "-A")
helpers.git(repo, "commit", "-qm", "broken catalogue")
helpers.git(repo, "checkout", "-q", "change")
r = helpers.apex(repo, "tags", "check", "--base", "master")
s.eq("tags check over a malformed catalogue: exit 1 naming the field", (r.returncode, "master:.github/tags.json: unmatched" in r.stderr),
     (1, True))
helpers.git(repo, "checkout", "-q", "master")
helpers.git(repo, "reset", "-q", "--hard", "HEAD~1")
helpers.git(repo, "checkout", "-q", "change")

# any change of a package.json is critical, a dependency bump too: what it holds is not read
packages = helpers.toy_repo({"web/package.json": '{"dependencies": {"x": "1"}}\n'})
helpers.git(packages, "checkout", "-q", "-b", "change")
helpers.write(packages, "web/package.json", '{"dependencies": {"x": "2"}}\n')
helpers.git(packages, "commit", "-qam", "change")
s.eq("tags check: web/package.json changed", first(helpers.apex(packages, "tags", "check", "--base", "master")), (0, ["critical [area:gate]: edits what its checks run"], []))

# record --check: the parcel of base...head and the rules of core.record
from apex.core import record  # noqa: E402

head = helpers.git(repo, "rev-parse", "HEAD").strip()
helpers.write(repo, "logo.png", "\0\1\2binary")
helpers.git(repo, "add", "-A")
helpers.git(repo, "commit", "-qm", "logo")
head = helpers.git(repo, "rev-parse", "HEAD").strip()
rec = {"version": 1, "head": head, "severity": "low", "author": {"model": "opus", "session": "a"},
       "reviewers": [{"model": "claude-sonnet-5-5", "session": "b", "lens": "general", "looked_at": ["README.md"]}], "findings": []}
work = helpers.mkdtemp("apex-rec-")
good = helpers.write(work, "good.json", json.dumps(rec))
r = helpers.apex(repo, "tags", "record", "--check", good, "--base", "master")
s.eq("record --check: a record that did not read the binary logo.png fails", (r.returncode, "did not read logo.png" in r.stdout), (1, True))
rec["reviewers"][0]["looked_at"].append("logo.png")
good = helpers.write(work, "good.json", json.dumps(rec))
r = helpers.apex(repo, "tags", "record", "--check", good, "--base", "master")
s.eq("record --check: a valid record (every file read, the binary logo.png included)", first(r)[:2], (0, ["record valid"]))
stale = helpers.write(work, "stale.json", json.dumps(dict(rec, head="f" * 40)))
r = helpers.apex(repo, "tags", "record", "--check", stale, "--base", "master")
s.eq("record --check: a stale record prints its first problem, exit 1", (r.returncode, r.stdout.startswith("stale")), (1, True))
r = helpers.apex(repo, "tags", "record", "--check", good, "--base", "master", "--labels", "sev:medium")
s.eq("record --check: a low record for a parcel raised to medium fails", (r.returncode, "the record says low" in r.stdout), (1, True))

# record --post: through core.gh, replaced in-process
from apex.commands import tags as cmd  # noqa: E402
from apex.core import gh  # noqa: E402

calls = []
existing = []
hub = {"files": ["README.md", "logo.png"], "pull": {}}  # what GitHub lists for the PR, and the PR itself


def fake_pages(path, key=None, cwd=None):
    calls.append(("pages", path))
    if path.endswith("/pulls/7/commits"):
        return hub["commits"]
    return [f if isinstance(f, dict) else {"filename": f} for f in hub["files"]] if path.endswith("/pulls/7/files") else list(existing)


def fake_api(path, method="GET", body=None, cwd=None):
    calls.append((method, path, body))
    return hub["pull"] if (method, path) == ("GET", "repos/{owner}/{repo}/pulls/7") else {}


gh.pages, gh.api = fake_pages, fake_api


def run_inproc(*argv):
    out, err = io.StringIO(), io.StringIO()
    old = os.getcwd()
    os.chdir(repo)
    try:
        with redirect_stdout(out), redirect_stderr(err):
            code = cmd.main(list(argv))
    finally:
        os.chdir(old)
    return code, out.getvalue(), err.getvalue()


code, out, err = run_inproc("record", "--post", "--pr", "7", good, "--base", "master")
posted = [c for c in calls if c[0] == "POST"]
s.eq("record --post: one comment created on the PR", (code, len(posted), posted[0][1] if posted else None),
     (0, 1, "repos/{owner}/{repo}/issues/7/comments"))
s.ok("record --post: the body is render(record)", posted and posted[0][2] == {"body": record.render(rec)}, repr(posted[:1]))
calls.clear()
code, out, err = run_inproc("record", "--post", "--pr", "7", stale, "--base", "master")
s.eq("record --post refuses an invalid record and posts nothing", (code, [c for c in calls if c[0] != "pages"]), (1, []))
calls.clear()
existing.append({"id": 9, "body": record.MARKER + "\nold"})
code, out, err = run_inproc("record", "--post", "--pr", "7", good, "--base", "master")
# the posted record must be the newest marked comment, the one judge reads; an older marked comment is not edited (round 2,
# red on 8764441: FAIL: record --post posts a new comment when an older record is there: got (0, ['PATCH']), want (0, ['POST']));
# a newest one that already says the same is left alone
s.eq("record --post posts a new comment when an older record is there", (code, [c[0] for c in calls if c[0] != "pages"]), (0, ["POST"]))
calls.clear()
existing.append({"id": 10, "body": record.render(rec), "author_association": "MEMBER"})
code, out, err = run_inproc("record", "--post", "--pr", "7", good, "--base", "master")
s.eq("record --post leaves the newest record alone when it is the same", (code, [c[0] for c in calls if c[0] != "pages"], out.strip()),
     (0, [], "record valid; comment unchanged on #7; it starts no gate run: if the PR's base was refreshed, run the gate's last job again"))

calls.clear()
existing.append({"id": 11, "body": "the record is under %s" % record.MARKER, "author_association": "MEMBER"})
code, out, err = run_inproc("record", "--post", "--pr", "7", good, "--base", "master")
s.eq("record --post: a comment that only mentions the marker is no record", (code, [c[0] for c in calls if c[0] != "pages"]), (0, []))
existing.pop()

# an author that is Dependabot: --check accepts it and says what the gate asks, --post asks GitHub itself. Red before:
#   FAIL: record --check, author dependabot: got (1, "the author's model 'dependabot' is no model ..."), want (0, 'record valid; ...')
BOT = {"login": "dependabot[bot]", "id": 49699333, "type": "Bot"}
by_bot = helpers.write(work, "bot.json", json.dumps(dict(rec, author={"model": "dependabot", "session": "any"})))
code, out, err = run_inproc("record", "--check", by_bot, "--base", "master")
s.eq("record --check, author dependabot", (code, out.strip()),
     (0, "record valid; the gate also asks GitHub whether Dependabot wrote every commit"))
for name, user, want in (("its own", BOT, (0, ["POST"], "record valid; comment created on #7")),
                         ("a person's", {"login": "octocat", "id": 583231, "type": "User"},
                          (1, [], "nothing posted: author dependabot, but #7 was opened by octocat"))):
    calls.clear()
    hub["pull"] = {"number": 7, "user": user, "commits": 1, "head": {"sha": head}}
    hub["commits"] = [{"sha": head, "author": BOT, "committer": BOT, "commit": {"verification": {"verified": True}}}]
    code, out, err = run_inproc("record", "--post", "--pr", "7", by_bot, "--base", "master")
    s.eq("record --post, author dependabot, a pull request %s" % name, (code, [c[0] for c in calls if c[0] == "POST"], out.strip()), want)
hub["pull"] = {}


def not_armed(path, key=None, cwd=None):
    raise gh.GhNotArmed("gh is not installed or not on PATH")


gh.pages = not_armed
code, out, err = run_inproc("record", "--post", "--pr", "7", good, "--base", "master")
s.eq("record --post without gh: NOT RUN, NOT ARMED, exit 2", (code, "NOT RUN, NOT ARMED" in err), (2, True))

# fix round: --head is resolved before it is compared, so a short sha or a ref names the same head. Red on 13b669e:
#   FAIL: record --check --head <short sha>: record valid: got (1, ['stale: the record is for 85ee4b8, the head is 85ee4b8']), want (0, ['record valid'])
#   FAIL: record --check --head <no commit>: exit 2 naming it: got (1, True), want (2, True)
short = head[:9]
r = helpers.apex(repo, "tags", "record", "--check", good, "--base", "master", "--head", short)
s.eq("record --check --head <short sha>: record valid", first(r)[:2], (0, ["record valid"]))
r = helpers.apex(repo, "tags", "record", "--check", good, "--base", "master", "--head", "nosuch-ref")
s.eq("record --check --head <no commit>: exit 2 naming it", (r.returncode, "nosuch-ref" in r.stderr), (2, True))

# round 2 (Gemini 4 Neon's security pass on 8764441): the commands look at the worktree they run in, not the main checkout.
# Red there:
#   FAIL: tags check in a linked worktree that edits hooks/: critical: got (1, []), want (0, ['critical [area:hooks]: hooks/evil.py is area:hooks'])
#     (the main checkout, on master, has nothing in master...HEAD)
#   FAIL: tags audit in a linked worktree audits it: apex tags audit: NOT RUN, NOT ARMED (no Python file to measure)
main = helpers.toy_repo({"README.md": "toy\n"})
helpers.git(main, "checkout", "-q", "-b", "docs")
helpers.write(main, "README.md", "more\n")
helpers.git(main, "commit", "-qam", "docs")
helpers.git(main, "checkout", "-q", "master")
wt = helpers.add_worktree(main, "evil")
helpers.write(wt, "hooks/evil.py", "x = 1\n")
helpers.git(wt, "add", "-A")
helpers.git(wt, "commit", "-qm", "evil")
r = helpers.apex(wt, "tags", "check", "--base", "master")
s.eq("tags check in a linked worktree that edits hooks/: critical", first(r)[:2], (0, ["critical [area:hooks]: hooks/evil.py is area:hooks"]))
wt_head = helpers.git(wt, "rev-parse", "HEAD").strip()
rec_wt = dict(rec, head=wt_head, severity="critical")
f_wt = helpers.write(work, "wt.json", json.dumps(rec_wt))
r = helpers.apex(wt, "tags", "record", "--check", f_wt, "--base", "master")
s.ok("tags record in a linked worktree judges the worktree's HEAD (not stale)", "stale" not in r.stdout, r.stdout)
for i in range(10):
    helpers.write(wt, "app/m%d.py" % i, "from pkg import core\n")
helpers.write(wt, "pkg/__init__.py", "")
helpers.write(wt, "pkg/core.py", "X = 1\n")
helpers.git(wt, "add", "-A")
helpers.git(wt, "commit", "-qm", "fan-in")
r = helpers.apex(wt, "tags", "audit", "--base", "HEAD")
s.ok("tags audit in a linked worktree audits it", "WARN pkg/core.py" in r.stdout, r.stdout + r.stderr)
# an edit of a package manager's settings is a trusted edit
npm_repo = helpers.toy_repo({"README.md": "toy\n", ".claude/apex.json": json.dumps(
    {"schema": 1, "project": {"checks": ["make test"]}})})
helpers.git(npm_repo, "checkout", "-q", "-b", "npmrc")
helpers.write(npm_repo, ".npmrc", "registry=https://example.test/\n")
helpers.git(npm_repo, "add", "-A")
helpers.git(npm_repo, "commit", "-qm", "npmrc")
r = helpers.apex(npm_repo, "tags", "check", "--base", "master")
s.ok("whatever the checks are, an .npmrc edit is critical area:gate", r.stdout.startswith("critical [area:gate"), repr(first(r)))

# a recipe of a wrong type is a broken configuration: one line, exit 2
for args in (("check", "--base", "master"), ("arm", "--pr", "7")):
    for bad in ({"checks": "make test"}, {"checks": {}}, {"checks": False}, {"checks": [5]}, {"protected_paths": "lib/**"}, []):
        helpers.write(npm_repo, ".claude/apex.json", json.dumps({"schema": 1, "project": bad}))
        r = helpers.apex(npm_repo, "tags", *args)
        s.eq("tags %s, project %r: exit 2 and one line naming it" % (args[0], bad),
             (r.returncode, r.stdout, len(r.stderr.splitlines()), "project is" in r.stderr or any("project.%s is" % k in r.stderr for k in bad)), (2, "", 1, True))
helpers.write(npm_repo, ".claude/apex.json", json.dumps({"schema": 1, "project": {"checks": None}}))
s.eq("control: null checks are no checks", helpers.apex(npm_repo, "tags", "check", "--base", "master").returncode, 0)

# round 3: --post reads marked comments as judge does, collaborators only: a newest marked comment by anyone else, even with this
# very body, is no record, so the record is posted. Red on e85eef3:
#   FAIL: record --post ignores a non-collaborator's copy: got (0, []), want (0, ['POST'])
gh.pages, gh.api = fake_pages, fake_api
existing[:] = [{"id": 11, "body": record.render(rec), "author_association": "NONE"}]
calls.clear()
code, out, err = run_inproc("record", "--post", "--pr", "7", good, "--base", "master")
s.eq("record --post ignores a non-collaborator's copy", (code, [c[0] for c in calls if c[0] != "pages"]), (0, ["POST"]))

# the record is a public comment: a path of the machine in it is refused before anything is posted, by its place and never by its text.
# Red on the code before:
#   FAIL: record --post, /home/user at fallback: refused in one line that names the place and not the path, no call to GitHub: (0, 'record valid; comment created on #7\n', ...
PLACES = [("reviewers[0].looked_at[2]", x) for x in (r"C:\Users\user\plan.md", "/srv/user/plan.md", r"\\user\share\plan.md", r"\user\plan.md", "C:/w/user.md")]
PLACES += [("findings[0].why", "fixed: see %s, line 3" % x) for x in (
    r"D:\user\x.md", "d:/user/x.md", "/home/user/x.md", "(/Users/user/x.md)", "/c/Users/user/x.md", "/mnt/c/Users/user/x.md",
    "file:///home/user/x.md", r"C:\\Users\\user\\x.md", "GET /home/user")]
PLACES += [("fallback", "/home/user"), ("a key of findings[0]", "/home/user/x.md")]


def holding(place, text):
    """The valid record with `text` put at `place`."""
    new = json.loads(json.dumps(dict(rec, findings=[{"id": "r1-F1", "severity": "should", "disposition": "fix", "why": "fixed: a row"}])))
    if place.startswith("reviewers"):
        new["reviewers"][0]["looked_at"].append(text)
    elif place == "fallback":
        new["fallback"] = text
    else:
        new["findings"][0]["why" if place.endswith("why") else text] = text
    return helpers.write(work, "holding.json", json.dumps(new))


for place, text in PLACES:
    for how in (["--check"], ["--post", "--pr", "7"]):
        calls.clear()
        code, out, err = run_inproc("record", *how, holding(place, text), "--base", "master")
        s.ok("record %s, %s at %s: refused in one line that names the place and not the path, no call to GitHub" % (how[0], text, place),
             code == 1 and len(out.splitlines()) == 1 and " %s:" % place in out and "reword" in out and "user" not in out + err and not calls, repr((code, out, err, calls)))
for place, text in [("reviewers[0].looked_at[2]", x) for x in ("docs/plan.md", "~/x", "https://example.test/home/user")] + [("findings[0].why", x) for x in (
        "fixed: see https://example.test/home/user and s3://bucket/x", "fixed: ~/x and src/home/user/index.py", "fixed: GET /users/list in app/Users/user/list.py", "fixed: a line\nfeed, 10:/20",
        # code quoted in a claim. Seen red: FAIL: record --post, control, no path of the machine: 'fixed: "%s://%s"' is posted: got (1, [], 'a path of this machine at ...
        'fixed: "%s://%s"', r'fixed: "%s:\n"', r"fixed: \d\d:\d\d", r'fixed: "\\r\\n"', "fixed: sed 's:/old:/new:'", r'fixed: "a:\t"')]:
    calls.clear()
    code, out, err = run_inproc("record", "--post", "--pr", "7", holding(place, text), "--base", "master")
    s.eq("record --post, control, no path of the machine: %r is posted" % text, (code, [c[0] for c in calls if c[0] != "pages"], out.split(";")[0]), (0, ["POST"], "record valid"))

# --post compares git's files with the ones GitHub lists for the PR, which are the ones the gate judges. A stacked PR whose parent was merged
# keeps its old base on GitHub until someone sets it again: the parent's files are listed too and the gate refuses a record that is right.
# Red on the code before:
#   FAIL: record --post, GitHub's base is stale: exit and posts: got (0, ['POST']), want (1, [])
#   FAIL: record --post, GitHub's base is stale: the line: record valid; comment created on #7
#   FAIL: record --post, the head on GitHub is another commit: exit and posts: got (0, ['POST']), want (1, [])
#   FAIL: record --post, the base here is behind: exit and posts: got (0, ['POST']), want (1, [])
stack = helpers.toy_repo({"README.md": "toy\n", "old.md": "".join("line %d\n" % i for i in range(20))})
at = {"old": helpers.git(stack, "rev-parse", "HEAD").strip()}
helpers.git(stack, "checkout", "-q", "-b", "parent")
helpers.write(stack, "parent.md", "x\n")
helpers.git(stack, "add", "-A")
helpers.git(stack, "commit", "-qm", "parent")
at["parent"] = helpers.git(stack, "rev-parse", "HEAD").strip()
helpers.git(stack, "checkout", "-q", "-b", "child")
helpers.write(stack, "README.md", "more\n")
helpers.git(stack, "mv", "old.md", "new.md")
helpers.git(stack, "add", "-A")
helpers.git(stack, "commit", "-qm", "child")
at["child"] = helpers.git(stack, "rev-parse", "HEAD").strip()
helpers.git(stack, "checkout", "-q", "master")  # master moves on, then takes the parent: GitHub's base commit is no ancestor of the merge base here
helpers.write(stack, "other.md", "x\n")
helpers.git(stack, "add", "-A")
helpers.git(stack, "commit", "-qm", "other")
at["moved"] = helpers.git(stack, "rev-parse", "HEAD").strip()
helpers.git(stack, "merge", "-q", "--no-ff", "-m", "merge parent", "parent")
helpers.git(stack, "checkout", "-q", "child")
repo = stack  # run_inproc runs there from here on
srec = dict(rec, head=at["child"], reviewers=[dict(rec["reviewers"][0], looked_at=["README.md", "new.md"])])
stacked = helpers.write(work, "stacked.json", json.dumps(srec))
RENAMED = {"filename": "new.md", "previous_filename": "old.md", "status": "renamed"}
REFRESH = "gh api -X PATCH repos/o/r/pulls/7 -f base=master"


def post(files, head="child", base="moved", ref="master"):
    """(exit code, the writes, stdout) of a post for a PR that GitHub describes so; `base` is a name of `at`, or a commit this repository lacks."""
    existing[:], hub["files"] = [], files
    hub["pull"] = {"head": {"sha": at.get(head, head)}, "base": {"sha": at.get(base, base), "ref": "master", "repo": {"full_name": "o/r"}}}
    calls.clear()
    code, out, _ = run_inproc("record", "--post", "--pr", "7", stacked, "--base", ref)
    return (code, [c[0] for c in calls if c[0] not in ("pages", "GET")]), out.strip()


got, out = post(["README.md", RENAMED])
s.eq("record --post, the same files, one of them renamed: posted", got, (0, ["POST"]))
got, out = post(["README.md", "new.md", "old.md"])
s.eq("record --post, a rename GitHub lists as a removed and an added file: posted", got, (0, ["POST"]))
got, out = post(["README.md", RENAMED, "parent.md"])
s.eq("record --post, GitHub's base is stale: exit and posts", got, (1, []))
s.ok("record --post, GitHub's base is stale: the line: %s" % out, len(out.splitlines()) == 1 and all(
    x in out for x in ("GitHub lists 3 files", "git 2", "parent.md", "stale", REFRESH, "never add an unread file to the record")))
got, out = post(["README.md", RENAMED, "parent.md"], head="f" * 40)
s.eq("record --post, the head on GitHub is another commit: exit and posts", got, (1, []))
s.ok("record --post, the head on GitHub is another commit: the line says so, no stale base: %s" % out, "fffffff" in out and "push" in out and "stale" not in out and REFRESH not in out)
# the base here is behind GitHub's: the parent is merged there and the child puts back a file as it was before it, which the old base does not show
helpers.git(stack, "branch", "behind", at["old"])
helpers.git(stack, "rm", "-q", "parent.md")
helpers.git(stack, "commit", "-qm", "without the parent's file")
at["child"] = helpers.git(stack, "rev-parse", "HEAD").strip()
stacked = helpers.write(work, "stacked.json", json.dumps(dict(srec, head=at["child"])))
for label, base in (("", "parent"), (" (its commit not fetched)", "e" * 40)):
    got, out = post(["README.md", RENAMED, "parent.md"], base=base, ref="behind")
    s.eq("record --post, the base here is behind%s: exit and posts" % label, got, (1, []))
    s.ok("record --post, the base here is behind%s: the line says to fetch, no stale base: %s" % (label, out), "git fetch origin" in out and "--base origin/master" in out and "stale" not in out and REFRESH not in out)

# a repository with no .claude/apex.json (the gate's callers, any repo apex was not set up in) names its default branch by origin/HEAD.
# Red on the code before: FAIL check without apex config: exit 2, apex tags: no --base given and no project.default_branch configured:
# say which ref holds the catalogue
origin = helpers.toy_repo({"README.md": "toy\n"})
helpers.git(origin, "checkout", "-q", "-b", "side")  # the clone's HEAD is then not the default branch's checked-out one
clone = helpers.mkdtemp("apex-clone-")
helpers.git(origin, "clone", "-q", "--branch", "master", origin, clone)
s.ok("the clone has origin/HEAD (control: the fixture is what the test says)",
     helpers.git(clone, "rev-parse", "--verify", "origin/HEAD").strip() != "", "")
helpers.git(clone, "checkout", "-q", "-b", "feature")
helpers.write(clone, "README.md", "more\n")
helpers.git(clone, "commit", "-qam", "docs")
r = helpers.apex(clone, "tags", "check")
s.eq("check without apex config: origin/HEAD is the base", first(r), (0, ["low [area:docs]: README.md is area:docs"], []))
r = helpers.apex(clone, "tags", "list")
s.eq("list without apex config: the catalogue at origin/HEAD", first(r)[:2], (0, ["catalogue: default"]))
chead = helpers.git(clone, "rev-parse", "HEAD").strip()
crec = {"version": 1, "head": chead, "severity": "low", "author": {"model": "opus", "session": "a"},
        "reviewers": [{"model": "claude-sonnet-5-5", "session": "b", "lens": "general", "looked_at": ["README.md"]}], "findings": []}
r = helpers.apex(clone, "tags", "record", "--check", helpers.write(work, "clone.json", json.dumps(crec)))
s.eq("record --check without apex config: origin/HEAD is the base", first(r)[:2], (0, ["record valid"]))
nohead = helpers.toy_repo({"README.md": "toy\n"})  # control: neither a config nor origin/HEAD keeps the usage error
r = helpers.apex(nohead, "tags", "check")
s.eq("check with neither config nor origin/HEAD: the usage error stays", (r.returncode, "no --base given" in r.stderr), (2, True))

# with a default branch configured and no --base, every verb reads origin's when there is one, not a local one that differs (here it holds a catalogue that is
# not JSON); with no such ref, the local one. Red on the code before:
#   FAIL: tags list, no --base: origin's default branch is the ref: got (1, ''), want (0, 'catalogue: default\n...')
ahead = helpers.mkdtemp("apex-clone-")
helpers.git(origin, "clone", "-q", "--branch", "master", origin, ahead)
helpers.write(ahead, ".github/tags.json", "{")
helpers.git(ahead, "add", "-A")
helpers.git(ahead, "commit", "-qm", "local only")
helpers.git(ahead, "checkout", "-q", "-b", "feature", "--no-track", "origin/master")
helpers.write(ahead, "a.py", "a = 1\n")
helpers.write(ahead, ".gitignore", ".claude/\n")
helpers.git(ahead, "add", "-A")
helpers.git(ahead, "commit", "-qm", "code")
helpers.write(ahead, ".claude/apex.json", json.dumps({"schema": 1, "project": {"default_branch": "master"}}))
said = lambda *args: (lambda r: (r.returncode, r.stdout))(helpers.apex(ahead, "tags", *args))
for ref, label in (("origin/master", "origin's default branch is the ref"), ("master", "no origin ref, the local one is")):
    for verb in ("list", "check", "audit", "sync"):
        s.eq("tags %s, no --base: %s" % (verb, label), said(verb), said(verb, "--base", ref))
    s.eq("control: the catalogue at %s is what the fixture says" % ref, said("list", "--base", ref)[0], 0 if ref != "master" else 1)
    helpers.git(ahead, "update-ref", "-d", "refs/remotes/origin/master")

# a tag of the same short name is not the branch: git would read the tag first. A person is still shown the short name
named = helpers.toy_repo({".github/tags.json": json.dumps(CAT), ".gitignore": ".claude/\n"})
helpers.write(named, ".claude/apex.json", json.dumps({"schema": 1, "project": {"default_branch": "master"}}))
helpers.git(named, "checkout", "-q", "-b", "feature")
helpers.write(named, "README.md", "more\n")
helpers.write(named, ".github/tags.json", "{")
helpers.git(named, "add", "-A")
helpers.git(named, "commit", "-qm", "work")
for tag, ref, at, short in (("master", None, "HEAD", "master"), ("origin/master", "refs/remotes/origin/master", "refs/heads/master", "origin/master")):
    if ref:
        helpers.git(named, "update-ref", ref, at)
    helpers.git(named, "tag", tag, "HEAD")
    r = helpers.apex(named, "tags", "check", "--json")
    got = json.loads(r.stdout) if r.returncode == 0 else {}
    s.eq("a tag named %s: tags check reads the branch and names it short" % tag, (got.get("base"), got.get("source")),
         (short, short + ":.github/tags.json"))
    r = helpers.apex(named, "tags", "list")
    s.eq("a tag named %s: tags list too" % tag, first(r)[:2], (0, ["catalogue: %s:.github/tags.json" % short]))

# git's output is UTF-8 whatever the code page: a folder and a branch with a letter the locale cannot decode (Windows: cp1252 has no byte 0x81, the second of
# this one; elsewhere the POSIX locale is ASCII). Seen red (Windows): FAIL: a path outside the code page: tags check: got 1 ... AttributeError: 'NoneType' object has no attribute 'strip'
ASCII = {"PYTHONUTF8": "0", "PYTHONCOERCECLOCALE": "0", "LC_ALL": "POSIX"}
home = helpers.toy_repo()
far = os.path.join(helpers.mkdtemp("apex-far-"), "\u00c1")
helpers.git(home, "worktree", "add", "-q", "-b", "fix/\u00c1", far)
helpers.write(far, "\u00c1.txt", "x\n")
helpers.git(far, "add", "-A")
helpers.git(far, "commit", "-q", "-m", "a change")
if os.name == "nt":  # an ASCII locale elsewhere cannot name the folder at all: Python refuses the path, whatever apex does
    r = helpers.apex(far, "tags", "check", "--base", "master", env=ASCII)
    s.ok("a path outside the code page: tags check", r.returncode == 0, "got %d %s" % (r.returncode, r.stderr[-300:]))
code = "import sys; sys.path.insert(0, sys.argv[1]); from apex.commands import panel; print(ascii(panel._branch(sys.argv[2])))"
r = subprocess.run([sys.executable, "-c", code, os.path.join(helpers.ROOT, "lib"), far], env=helpers.clean_env(**ASCII), capture_output=True, text=True)
s.eq("a branch outside the code page: the panel reads it", r.stdout.strip(), ascii("fix/\u00c1"))

s.done()
