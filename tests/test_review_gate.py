#!/usr/bin/env python3
"""gate/review_gate.py: what it posts as `Review gate` for a pull request, run whole (`run`) against a fake GitHub API and the
catalogue and recipe of a toy repository (GATE_REPO). No network, no `gh`.

What a record must say is test_record.py's and what a path or a label weighs is test_tags.py's; here is only what the gate makes of
them: which pull requests it speaks for, whose files, labels and records it joins, what it posts and when it posts nothing.

CASES is one row per decision: the pull requests, and the status wanted (NOTHING: no status at all). BREAKS is one planted break per
protection of the merge: a line of the gate replaced in memory, and the row that must then fail. A break whose line is no longer in
the gate fails too, so the table cannot go stale in silence.

The gate was there first. What BREAKS and the controls do not plant was seen red once, planted in the real file:
  record.py takes any commenter:    FAIL: a valid record by a contributor: got [('success', ...)], want [('pending', ...)]
  an unreadable twin left out:      FAIL: an API error in call 3, `repos/o/r/pulls/8`: got ([('success', ...)], False), want (...)
  a NameError before the post:      FAIL: the head moved while deciding: got [('error', '... is not defined')], want []
  the reason of a status not cut:   FAIL: a long reason keeps who merges: critical [area:hooks]: reviewer 1 ...
  the gate before Dependabot:       FAIL: dependabot, medium, one reviewer: got [('pending', "medium []: the author's model 'dependabot' is no model ...
  trusted.py out of area:gate:      FAIL: lib/apex/core/trusted.py decides merges: its severity in apex's catalogue: got 'high', want 'critical'
"""
import contextlib
import functools
import io
import json
import os
import re
import shutil
import subprocess
import sys
import types
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import helpers  # noqa: E402

ROOT = helpers.ROOT
SCRIPT = os.path.join(ROOT, "gate", "review_gate.py")
HEAD, OLD = "a" * 40, "b" * 40
NOTHING = []
CATALOGUE = {"schema": 1, "unmatched": "medium", "tags": {
    "area:docs": {"floor": "low", "paths": ["**/*.md"]},
    "area:core": {"floor": "high", "paths": ["core/**"]},
    "area:hooks": {"floor": "critical", "paths": ["hooks/**"]}}}
RECIPE = {"project": {"checks": ["make test", "npm run test"]}}
MAKE = json.dumps({"project": {"checks": ["make test"]}})


def load(source, path=SCRIPT):
    """The gate as a module made from `source`, as if it were the file `path`."""
    mod = types.ModuleType("review_gate")
    mod.__file__ = path
    exec(compile(source, path, "exec"), mod.__dict__)
    return mod


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


# Users as GitHub's API shows them: a user is its id, whatever its login says.
DEPENDABOT = {"login": "dependabot[bot]", "id": 49699333, "type": "Bot"}
WEB_FLOW = {"login": "web-flow", "id": 19864447, "type": "User"}
PERSON = {"login": "octocat", "id": 583231, "type": "User"}


def commit(sha=HEAD, author=DEPENDABOT, committer=WEB_FLOW, verified=True):
    """A commit as `pulls/N/commits` lists it. The e-mail is Dependabot's in each: it proves nothing."""
    return {"sha": sha, "author": author, "committer": committer, "commit": {
        "author": {"name": "dependabot[bot]", "email": "49699333+dependabot[bot]@users.noreply.github.com"},
        "verification": {"verified": verified}}}


# ---- a fake GitHub -------------------------------------------------------------------------------------------------


def pr(files, records=(), number=7, labels=(), base="master", state="open", head=HEAD, counted=None, repo="o/r", commits=(), user=None,
       commit_count=None):
    """A pull request: GitHub's pull object (`counted` its changed_files, `commit_count` its commits), its file listing, comments and commits."""
    files = [f if isinstance(f, dict) else {"filename": f, "patch": "@@ -1 +1 @@"} for f in files]
    return {"meta": {"number": number, "state": state, "labels": [{"name": x} for x in labels], "changed_files": counted or len(files),
                     "base": {"ref": base}, "head": {"sha": head, "repo": {"full_name": repo}}, "user": user or PERSON,
                     "commits": len(commits) if commit_count is None else commit_count},
            "files": files, "comments": list(records), "commits": list(commits)}


class GitHub:
    """`gh api` for the repository o/r. A PR the gate has seen before (read, or in the listing) shows `after[number]`; the call number
    `fail` is an HTTP 502; a call the gate has no reason to make fails the test."""

    def __init__(self, prs, after=None, fail=None, default="master"):
        self.prs = {p["meta"]["number"]: p for p in prs}
        self.after, self.fail, self.default = after or {}, fail, default
        self.calls, self.posts, self.seen = [], [], set()

    def __call__(self, args):
        self.calls.append(args)
        if self.fail == len(self.calls) - 1:
            raise RuntimeError("gh api: HTTP 502")
        if args[:2] == ["-X", "POST"]:
            fields = dict(x.split("=", 1) for x in args[4::2])
            assert args[2] == "repos/o/r/statuses/" + HEAD and fields.pop("context") == "Review gate", args
            assert len(fields["description"]) <= 140, "GitHub refuses a description over 140 characters"
            self.posts.append((fields["state"], fields["description"]))
            return "{}"
        if len(args) == 1:
            assert re.fullmatch(r"repos/o/r/pulls/\d+", args[0]), args
            number = int(args[0].rsplit("/", 1)[1])
            now = dict(self.prs[number]["meta"], **(self.after.get(number, {}) if number in self.seen else {}))
            now["base"] = dict(now["base"], repo={"default_branch": self.default})
            self.seen.add(number)
            return json.dumps(now)
        assert args[0] == "--paginate" and args[2:] == ["--jq", ".[]"], args
        listing = re.fullmatch(r"repos/o/r/pulls\?state=open&base=([^&]+)&per_page=100", args[1])
        if listing:  # it has no changed_files
            rows = [{k: v for k, v in p["meta"].items() if k != "changed_files"} for p in self.prs.values()
                    if p["meta"]["state"] == "open" and p["meta"]["base"]["ref"] == listing[1]]
            self.seen.update(m["number"] for m in rows)
        else:
            kind, number, what = args[1][len("repos/o/r/"):].split("/")
            assert (kind, what) in (("pulls", "files"), ("pulls", "commits"), ("issues", "comments")), args
            rows = self.prs[int(number)][what]
        return "\n".join(json.dumps(x, ensure_ascii=False) for x in rows)  # as `gh` prints them: text that is not ASCII stays as it is


def posted(gate, prs, repo, **github):
    """([(state, description)] the gate posted for the first of `prs`, whether its run raised, the calls it made)."""
    api = GitHub(prs, **github)
    raised = False
    with contextlib.redirect_stdout(io.StringIO()), mock.patch.dict(os.environ, {"GATE_REPO": repo}):
        try:
            gate.run("o/r", str(prs[0]["meta"]["number"]), api)
        except AssertionError:
            raise
        except Exception:  # noqa: BLE001
            raised = True
    return api.posts, raised, api.calls


# ---- the review records --------------------------------------------------------------------------------------------

SONNET, OPUS, GEMINI = "claude-sonnet-5-5", "claude-opus-5-5", "gemini-4-neon"


def rec(severity, files, models=None, head=HEAD, assoc="OWNER", at=1, author=OPUS):
    """The comment of a review record of `files`, posted at second `at`; the last reviewer holds the security lens."""
    models = models or ([SONNET] if severity == "medium" else [SONNET, GEMINI])
    seats = [{"model": m, "session": "s-%d" % i, "lens": "general", "looked_at": list(files)} for i, m in enumerate(models)]
    seats[-1]["lens"] = "security"
    body = {"version": 1, "head": head, "severity": severity, "author": {"model": author, "session": "s-author"}, "reviewers": seats,
            "findings": []}
    return {"body": "<!-- apex:review-record -->\n```json\n%s\n```\n" % json.dumps(body), "author_association": assoc,
            "created_at": "2001/01/01 00:00:%02d" % at}


# ---- the decisions -------------------------------------------------------------------------------------------------

DOCS, MEDIUM, HIGH, CRITICAL = ["README.md"], ["src/a.py", "src/b.py"], ["core/a.py", "core/b.py"], ["hooks/a.py", "hooks/b.py"]
OWNER = "; owner merges"
VALID = "review record valid at aaaaaaa"
STALE = "stale: the record is for bbbbbbb, the head is aaaaaaa"
ONE_FAMILY = "high owes two model families (or `fallback` saying why Opus and Sonnet stand in)"
UNREAD = "reviewer 1 (" + SONNET + ") did not read %s"
LOW_PASS = ("success", "low [area:docs]: CI alone")
MED_NONE = ("pending", "medium []: no review record")
MED_PASS = ("success", "medium []: " + VALID)
MED_OWNER = ("pending", "medium []: " + VALID + OWNER)
MED_UNREAD = ("pending", "medium []: " + UNREAD % "src/b.py")
MED_OK = rec("medium", MEDIUM)


def severity_cases():
    """Each severity without and with the record it owes. A critical PR never passes by itself."""
    yield "low, no record", ([pr(DOCS)], [LOW_PASS], {})
    for sev, files, tag in (("medium", MEDIUM, ""), ("high", HIGH, "area:core"), ("critical", CRITICAL, "area:hooks")):
        text, tail = "%s [%s]: " % (sev, tag), OWNER if sev == "critical" else ""
        yield sev + ", no record", ([pr(files)], [("pending", text + "no review record" + tail)], {})
        yield sev + ", a valid record", ([pr(files, [rec(sev, files)])], [("pending" if tail else "success", text + VALID + tail)], {})


GATE_EDIT = ("pending", "critical [area:gate]: no review record" + OWNER)
RENAME = ("pending", "critical [area:docs, area:hooks]: no review record" + OWNER)
CANNOT = "the gate could not decide: "
CUT_SHORT = ("error", CANNOT + "listed 1 of 2 changed files")

# name: (the pull requests, the first of which triggers the run; the statuses wanted; what else GitHub or the repository holds)
CASES = dict(severity_cases())
CASES.update({
    # labels: they only raise, and `review` hands the merge to the owner
    "sev:low on a high PR": ([pr(HIGH, labels=["sev:low"])], [("pending", "high [area:core]: no review record")], {}),
    "sev:high on a low PR": ([pr(DOCS, labels=["sev:high"])], [("pending", "high [area:docs]: no review record")], {}),
    "a low PR labelled review": ([pr(DOCS, labels=["review"])], [("pending", "low [area:docs]: CI alone" + OWNER)], {}),
    "a reviewed PR labelled Review": ([pr(MEDIUM, [MED_OK], labels=["Review"])], [MED_OWNER], {}),
    "owner_merges medium, a valid record": ([pr(MEDIUM, [MED_OK])], [MED_OWNER], {"catalogue": dict(CATALOGUE, owner_merges="medium")}),
    "owner_merges medium, a low PR": ([pr(DOCS)], [LOW_PASS], {"catalogue": dict(CATALOGUE, owner_merges="medium")}),
    # records
    "high, a record for an older head": ([pr(HIGH, [rec("high", HIGH, head=OLD)])], [("pending", "high [area:core]: " + STALE)], {}),
    "high, two reviewers of one family": ([pr(HIGH, [rec("high", HIGH, [SONNET, OPUS])])], [("pending", "high [area:core]: " + ONE_FAMILY)], {}),
    "high, an unread file": ([pr(HIGH, [rec("high", HIGH[:1])])], [("pending", "high [area:core]: " + UNREAD % "core/b.py")], {}),
    # a file GitHub shows no patch for (binary, or cut as too large) is owed like any other
    "a file with no patch, unread": ([pr([MEDIUM[0], {"filename": MEDIUM[1]}], [rec("medium", MEDIUM[:1])])], [MED_UNREAD], {}),
    "a valid record by a contributor": ([pr(MEDIUM, [rec("medium", MEDIUM, assoc="CONTRIBUTOR")])], [MED_NONE], {}),
    "a failing record after a valid one": ([pr(MEDIUM, [MED_OK, rec("medium", MEDIUM[:1], at=2)])], [MED_UNREAD], {}),
    "a comment with line separators other than the newline": (
        [pr(MEDIUM, [MED_OK, {"body": "a\u0085b\u2028c\u2029d", "author_association": "OWNER"}])], [MED_PASS], {}),
    # paths
    "a rename out of hooks/": ([pr([{"filename": "docs/a.md", "previous_filename": "hooks/a.py"}])], [RENAME], {}),
    "a rename into hooks/": ([pr([{"filename": "hooks/a.py", "previous_filename": "docs/a.md"}])], [RENAME], {}),
    "an edit of what the recipe's checks run": ([pr(["Makefile"])], [GATE_EDIT], {}),
    "an edit of a package.json, whatever the checks are": ([pr(["web/package.json"])], [GATE_EDIT], {"recipe": MAKE}),
    "an edit of a lock file, whatever the checks are": ([pr(["uv.lock"])], [GATE_EDIT], {"recipe": MAKE}),
    "an edit of a lock file, no recipe": ([pr(["package-lock.json"])], [GATE_EDIT], {"recipe": None}),
    "an edit of a lock file, a recipe with no checks": ([pr(["package-lock.json"])], [GATE_EDIT], {"recipe": '{"project": {}}'}),
    "a recipe whose checks are null": ([pr(MEDIUM)], [MED_NONE], {"recipe": '{"project": {"checks": null}}'}),
    "a recipe whose project is null": ([pr(MEDIUM)], [MED_NONE], {"recipe": '{"project": null}'}),
    "a rename out of what the checks run": ([pr([{"filename": "docs/a.md", "previous_filename": "Makefile"}])],
                                            [("pending", "critical [area:docs, area:gate]: no review record" + OWNER)], {}),
    # a type change (a symlink made a file) is listed twice and counted once
    "a file listed twice": ([pr(MEDIUM + MEDIUM[:1], [MED_OK], counted=2)], [MED_PASS], {}),
    "a file renamed out of hooks/ in one PR and not in its twin": (
        [pr([{"filename": "docs/a.md", "previous_filename": "hooks/a.py"}]), pr(["docs/a.md"], number=8)], [RENAME], {}),
    # every open PR into the default branch at one head decides that head's one status
    "a reviewed PR, its twin labelled review": ([pr(MEDIUM, [MED_OK]), pr(MEDIUM, number=8, labels=["review"])], [MED_OWNER], {}),
    "a PR labelled review, its twin reviewed": ([pr(MEDIUM, labels=["review"]), pr(MEDIUM, [MED_OK], number=8)], [MED_OWNER], {}),
    "a low PR, its twin changes core/": ([pr(DOCS), pr(HIGH, number=8)], [("pending", "high [area:core, area:docs]: no review record")], {}),
    "a reviewed PR, its twin changes a file no reviewer read": (
        [pr(MEDIUM, [MED_OK]), pr(["src/c.py"], number=8)], [("pending", "medium []: " + UNREAD % "src/c.py")], {}),
    "a low PR, its twin's file listing cut short": ([pr(DOCS), pr(DOCS, number=8, counted=2)], [CUT_SHORT], {}),
    "a reviewed PR into main, the default, its twin labelled review": (
        [pr(MEDIUM, [MED_OK], base="main"), pr(MEDIUM, number=8, labels=["review"], base="main")], [MED_OWNER], {"default": "main"}),
    "a failing record, an older valid one on the twin": (
        [pr(MEDIUM, [rec("medium", MEDIUM[:1], at=2)]), pr(MEDIUM, [MED_OK], number=8)], [MED_UNREAD], {}),
    "control: a PR labelled review at another head": ([pr(DOCS), pr(DOCS, number=8, labels=["review"], head=OLD)], [LOW_PASS], {}),
    "control: a twin closed after it was listed": ([pr(DOCS), pr(DOCS, number=8, labels=["review"])], [LOW_PASS],
                                                   {"after": {8: {"state": "closed"}}}),
    # the pull requests the gate speaks for: a status posted for another would stand for any PR that shares its head
    "a PR into another branch": ([pr(DOCS, base="b1")], NOTHING, {}),
    "a PR into master, the default branch being main": ([pr(DOCS)], NOTHING, {"default": "main"}),
    "a closed PR": ([pr(DOCS, state="closed")], NOTHING, {}),
    "a fork's PR": ([pr(DOCS, repo="fork/r")], [LOW_PASS], {}),
    # the PR changes while the gate decides
    "the head moved while deciding": ([pr(DOCS)], NOTHING, {"after": {7: {"head": {"sha": OLD}}}}),
    "retargeted while deciding": ([pr(DOCS)], NOTHING, {"after": {7: {"base": {"ref": "b1"}}}}),
    "closed while deciding": ([pr(DOCS)], NOTHING, {"after": {7: {"state": "closed"}}}),
    # what the gate cannot read is an error, never a pass
    "a file listing cut short": ([pr(DOCS, counted=2)], [CUT_SHORT], {}),
    "no changed file": ([pr([])], [("error", CANNOT + "no changed path to classify: a parcel is never low by default")], {}),
    "a malformed catalogue": (
        [pr(DOCS)], [("error", CANNOT + "HEAD:.github/tags.json: unmatched: is 'mild', not one of low|medium|high|critical")],
        {"catalogue": dict(CATALOGUE, unmatched="mild")}),
    "a recipe that is not JSON": ([pr(DOCS)], [("error", CANNOT + "Expecting value: line 1 column 1 (char 0)")], {"recipe": "nope"}),
})

# A record whose author is Dependabot: GitHub must show that it opened every pull request at the head and wrote every commit of them.
BOT_OK = rec("medium", MEDIUM, author="dependabot")


def bots(commits=None, user=DEPENDABOT, record=BOT_OK, files=MEDIUM, **kw):
    return pr(files, [record] if record else [], user=user, commits=[commit()] if commits is None else commits, **kw)


def refused(why):
    return [("pending", "medium []: author dependabot, but " + why)]


NOT_ITS = "commit %s of #7 is not its own: "
CASES.update({
    "dependabot, medium, one reviewer": ([bots()], [MED_PASS], {}),
    "dependabot, two commits, one it committed itself": ([bots([commit(OLD, committer=DEPENDABOT), commit()])], [MED_PASS], {}),
    "dependabot, high, a council": ([bots(files=HIGH, record=rec("high", HIGH, author="dependabot"))], [("success", "high [area:core]: " + VALID)], {}),
    "dependabot, high, one reviewer": ([bots(files=HIGH, record=rec("high", HIGH, [SONNET], author="dependabot"))], [
        ("pending", "high [area:core]: high owes two models: two families, or one Claude Opus and one Claude Sonnet with `fallback` (Claude Haiku never counts)")], {}),
    "dependabot, critical": ([bots(files=CRITICAL, record=rec("critical", CRITICAL, author="dependabot"))],
                             [("pending", "critical [area:hooks]: " + VALID + OWNER)], {}),
    "dependabot, opened by a person": ([bots(user=PERSON)], refused("#7 was opened by octocat"), {}),
    "dependabot, opened by another bot with its login": ([bots(user=dict(PERSON, login="dependabot[bot]", type="Bot"))],
                                                      refused("#7 was opened by dependabot[bot]"), {}),
    "dependabot, its id on a user that is no bot": ([bots(user=dict(DEPENDABOT, type="User"))], refused("#7 was opened by dependabot[bot]"), {}),
    "dependabot, a person's commit before its own": ([bots([commit(OLD, author=PERSON), commit()])],
                                                     refused(NOT_ITS % "bbbbbbb" + "author octocat, committer web-flow"), {}),
    "dependabot, its author but a person's committer": ([bots([commit(committer=PERSON)])],
                                                        refused(NOT_ITS % "aaaaaaa" + "author dependabot[bot], committer octocat"), {}),
    "dependabot, a commit not verified": ([bots([commit(verified=False)])],
                                          refused(NOT_ITS % "aaaaaaa" + "author dependabot[bot], committer web-flow, not verified"), {}),
    "dependabot, a commit whose e-mail GitHub gives no user": ([bots([commit(author=None)])],
                                                               refused(NOT_ITS % "aaaaaaa" + "author nobody, committer web-flow"), {}),
    "dependabot, a commit with no verification": ([bots([dict(commit(), commit={})])],
                                                  refused(NOT_ITS % "aaaaaaa" + "author dependabot[bot], committer web-flow, not verified"), {}),
    "dependabot, a short listing": ([bots(commit_count=2)], refused("GitHub lists 1 of the 2 commits of #7"), {}),
    "dependabot, one commit listed twice": ([bots([commit(), commit()])], refused("GitHub lists 1 of the 2 commits of #7"), {}),
    "dependabot, no commit": ([bots([])], refused("GitHub lists 0 of the 0 commits of #7"), {}),
    "dependabot, a listing without the head": ([bots([commit(OLD)])], refused("the commits of #7 do not hold its head"), {}),
    "dependabot, a twin a person opened": ([bots(), bots(number=8, user=PERSON, record=None)], refused("#8 was opened by octocat"), {}),
    "dependabot, a twin of its own": ([bots(), bots(number=8, record=None)], [MED_PASS], {}),
    "dependabot, a reviewer of that name": ([bots(record=rec("medium", MEDIUM, ["dependabot"], author="dependabot"))],
                                            [("pending", "medium []: reviewer 1 (dependabot): no known model family")], {}),
})

# A recipe of a wrong type: the gate cannot decide, and says so on the head.
for bad in (False, 0, "", {}, 5, "make test", {"command": "make test"}):
    CASES["a recipe whose checks are %r" % (bad,)] = (
        [pr(["Makefile"])], [("error", CANNOT + "project.checks is %r, not a list of commands" % (bad,))], {"recipe": json.dumps({"project": {"checks": bad}})})
for bad in (False, 0, "", [], "make test"):
    CASES["a recipe whose project is %r" % (bad,)] = (
        [pr(["Makefile"])], [("error", CANNOT + "project is %r, not a table" % (bad,))], {"recipe": json.dumps({"project": bad})})

# The project's own `protected_paths` of the committed recipe: a changed path one of them covers is critical and the owner's.
def guarded(*globs):
    return {"recipe": json.dumps({"project": {"checks": RECIPE["project"]["checks"], "protected_paths": list(globs)}})}


def protected(tags="area:protected"):
    return [("pending", "critical [%s]: no review record" % tags + OWNER)]


CASES.update({
    "a protected path": ([pr(MEDIUM)], protected(), guarded("src/a.py")),
    "a protected path in another case": ([pr(MEDIUM)], protected(), guarded("SRC/A.*")),
    "a rename out of a protected path": ([pr([{"filename": "src/new.py", "previous_filename": "vault/a.py"}])], protected(), guarded("vault/**")),
    "a rename into a protected path": ([pr([{"filename": "vault/a.py", "previous_filename": "src/old.py"}])], protected(), guarded("vault/**")),
    "a protected path, a valid record": ([pr(MEDIUM, [rec("critical", MEDIUM)])], [("pending", "critical [area:protected]: " + VALID + OWNER)],
                                         guarded("src/**")),
    "protected paths that cover no changed file": ([pr(MEDIUM)], [MED_NONE], guarded("vault/**")),
    "protected paths, no recipe": ([pr(MEDIUM)], [MED_NONE], {"recipe": None}),
    "a recipe whose protected paths are null": ([pr(MEDIUM)], [MED_NONE], {"recipe": '{"project": {"protected_paths": null}}'}),
})
for bad in (False, 0, "", {}, "src/**", [5], ["src/**", None]):
    CASES["a recipe whose protected paths are %r" % (bad,)] = (
        [pr(MEDIUM)], [("error", CANNOT + "project.protected_paths is %r, not a list of globs" % (bad,))],
        {"recipe": json.dumps({"project": {"protected_paths": bad}})})

NO_PATH = ("%r names no path (an outer space, `{`, `\\`, or an empty, `.` or `..` part): write one from the repository's root, "
           "`dir/**` for a folder, one per alternative, `?` for a brace in a name")
for bad in ("", "  ", "src/{a,b}", "vault/", "/vault/**"):  # a status description is cut at 140
    CASES["a recipe whose protected path is %r" % bad] = (
        [pr(MEDIUM)], [("error", (CANNOT + "project.protected_paths: " + NO_PATH % bad)[:140])], guarded(bad))

# The protections of the merge, each broken on purpose: (the text of the gate, what replaces it, the row that must then fail).
BREAKS = [
    ("owner = reaches or OWNER_LABEL in", "owner = OWNER_LABEL in", "critical, a valid record"),
    ('("success" if rec else "pending")', '"success"', "high, no record"),
    ("labels=labels, ", "", "sev:high on a low PR"),
    ("[x.lower() for x in labels]", "labels", "a reviewed PR labelled Review"),
    ("tags.rank(tags.owner_merges(catalogue))", 'tags.rank("critical")', "owner_merges medium, a valid record"),
    (' + [f["previous_filename"] for f in listed if f.get("previous_filename")]', "", "a rename out of hooks/"),
    ("checks, protected = recipe(catalogue_root, tags)", "checks, protected = [], []", "an edit of what the recipe's checks run"),
    ('.get("checks")', '.get("checks") or []', "a recipe whose checks are False"),
    ("if project is not None and not isinstance(project, dict):", "if False:", "a recipe whose project is []"),
    ("trusted=trusted.trusted_edits(paths, checks)", "trusted=()", "an edit of a package.json, whatever the checks are"),
    ('group = [m for m in open_prs if m["head"]["sha"] == head and str(m["number"]) != str(pr)]', "group = []",
     "a reviewed PR, its twin labelled review"),
    ("return decide(parcel, labels, head, files, ", 'return decide(parcel, labels, head, [f["filename"] for f in prs[0][1]], ',
     "a reviewed PR, its twin changes a file no reviewer read"),
    ("for meta, files, _ in prs:", "for meta, files, _ in prs[:1]:", "a low PR, its twin's file listing cut short"),
    ('base=%s&per_page=100" % (repo, default)', 'base=master&per_page=100" % repo',
     "a reviewed PR into main, the default, its twin labelled review"),
    ('key=lambda c: c.get("created_at") or ""', "key=lambda c: 0", "a failing record, an older valid one on the twin"),
    (' and (m.get("base") or {}).get("ref") == default', "", "a PR into another branch"),
    ('m.get("state") == "open" and ', "", "a closed PR"),
    ("if not still(now):", "if False:", "the head moved while deciding"),
    ('if names != meta["changed_files"]:', "if False:", "a file listing cut short"),
    ('post("error", ', 'post("success", ', "a malformed catalogue"),
    ("why = next(", "why = None and next(", "dependabot, opened by a person"),
    ("for m in metas if", "for m in metas[:1] if", "dependabot, a twin a person opened"),
    ("protected=protected, ", "", "a protected path"),
]


@functools.lru_cache(maxsize=None)
def toy(catalogue=json.dumps(CATALOGUE), recipe=json.dumps(RECIPE), lost=None):
    """A repository whose HEAD holds the catalogue and the recipe the gate reads (None: no recipe); git cannot read the folder `lost`."""
    repo = helpers.toy_repo(dict({".github/tags.json": catalogue}, **({".claude/apex.json": recipe} if recipe else {})))
    if lost:
        sha = helpers.git(repo, "rev-parse", "HEAD:" + lost).strip()
        path = os.path.join(repo, ".git", "objects", sha[:2], sha[2:])
        os.chmod(path, 0o600)
        os.remove(path)
    return repo


def case(gate, name):
    """What the gate posts in the row `name`; a run that dies with nothing posted is a crash, which no row wants."""
    prs, _, extra = CASES[name]
    repo = toy(json.dumps(extra.get("catalogue", CATALOGUE)), extra.get("recipe", json.dumps(RECIPE)))
    got, raised, _ = posted(gate, prs, repo, after=extra.get("after"), default=extra.get("default", "master"))
    return [("crash", "nothing posted")] if raised and not got else got


# ---- the gate in a checkout of its own -------------------------------------------------------------------------------


def in_a_copy(source, rules=True, plant=None):
    """[[state, description]] that the gate `source` posts for a low PR from a checkout of its own: without apex's package when `rules`
    is false; with a module at the path `plant` that ends the process when it is imported. The process's last words when it fails."""
    tmp = helpers.mkdtemp("apex-gate-")
    script = helpers.write(tmp, "gate/review_gate.py", source)
    if rules:
        for part in ("lib", "data"):
            shutil.copytree(os.path.join(ROOT, part), os.path.join(tmp, part), ignore=shutil.ignore_patterns("__pycache__"))
    if plant:
        helpers.write(tmp, plant, "raise SystemExit('PLANTED')\n")
    env = {k: v for k, v in helpers.clean_env().items() if k != "PYTHONPATH"}  # an apex on it would stand in for the copy's
    r = subprocess.run([sys.executable, os.path.realpath(__file__), "--probe", script, toy()], env=env, capture_output=True, text=True,
                       timeout=60)
    return json.loads(r.stdout) if r.returncode == 0 else r.stderr.strip()[-300:]


def probe(script, repo):
    gate = load(read(script), script)
    del sys.modules["re"]  # what this file itself imported must not hide what the gate's rules would import
    print(json.dumps(posted(gate, [pr(DOCS)], repo)[0]))


def gh_raises(gate):
    """Whether gh() raises for a `gh` that printed a first page and then failed: a cut list of comments could hide the newest record."""
    with mock.patch.object(gate.subprocess, "run", return_value=subprocess.CompletedProcess([], 1, "{}\n", "HTTP 502")):
        try:
            gate.gh(["--paginate", "x"])
        except RuntimeError:
            return True
    return False


def on_api_errors(gate):
    """Each call of a run that would pass, failed in turn: [(the call, what the gate posted, whether its run raised)]."""
    ready = [pr(MEDIUM, [MED_OK]), pr(MEDIUM, number=8)]
    _, _, calls = posted(gate, ready, toy())
    return [(call,) + posted(gate, ready, toy(), fail=n)[:2] for n, call in enumerate(calls)]


# ---- what the gate loads ---------------------------------------------------------------------------------------------

# Forms of what the gate loads that are not its source files: a package or a compiled module in front of one, a name of the standard library
# beside one, and what git reads when it writes them.
FORMS = ["lib/apex/core/%s%s" % (m, form) for m in ("globs", "record", "tags", "trusted") for form in ("/__init__.py", ".abi3.so")] + [
    "gate/json.py", "lib/shlex.py", "lib/apex.so", "lib/__pycache__/apex.pyc", "lib/apex/__init__.so", "lib/apex/__pycache__/__init__.pyc",
    "lib/apex/core.so", "lib/apex/core/__pycache__/tags.pyc", ".gitattributes", "lib/apex/.gitattributes", "data/.gitattributes"]


def loaded():
    """The source files of this repository that are loaded as modules, this test's own folder aside."""
    files = [os.path.realpath(m.__file__) for m in list(sys.modules.values()) if getattr(m, "__file__", None)]
    here = [os.path.relpath(f, ROOT).replace(os.sep, "/") for f in files if f.startswith(ROOT + os.sep)]
    return sorted(f for f in here if not f.startswith("tests/"))


def main():
    s = helpers.Suite()
    for k in [k for k in os.environ if k.startswith("GIT_")]:
        del os.environ[k]  # the gate starts git itself: a hook's GIT_DIR would send it to another repository
    source = read(SCRIPT)
    gate = load(source)

    def broken(old, new):
        s.eq("the gate holds the text to break, once: %s" % old, source.count(old), 1)
        return source.replace(old, new)

    for name, (_, want, _) in CASES.items():
        s.eq(name, case(gate, name), want)
    for old, new, name in BREAKS:
        got = case(load(broken(old, new)), name)  # a wrong verdict, not an error or a crash
        s.ok("control: %r in place of %r fails the row `%s`" % (new, old, name),
             got != CASES[name][1] and [state for state, _ in got] in (["success"], ["pending"]), repr(got))

    status = case(gate, "a recipe whose protected path is 'vault/'")[0][1]
    s.ok("the status shows every reason a glob is refused for", "`..` part)" in status, status)

    # the commits are read once for each pull request at the head, and only for a record that names Dependabot
    for name, prs, want in (("an ordinary record", [bots(record=MED_OK)], []), ("no record", [bots(record=None)], []),
                            ("a stale record of Dependabot", [bots(record=rec("medium", MEDIUM, head=OLD, author="dependabot"))], []),
                            ("a record of Dependabot", [bots(), bots(number=8, record=None)], [7, 8])):
        calls = posted(gate, prs, toy())[2]
        s.eq("the commits read for %s" % name, [c[1] for c in calls if c[-1] == ".[]" and c[1].endswith("/commits")],
             ["repos/o/r/pulls/%d/commits" % n for n in want])
    ready = [bots()]
    at = [n for n, c in enumerate(posted(gate, ready, toy())[2]) if c[1:2] == ["repos/o/r/pulls/7/commits"]]
    s.eq("an API error when the commits are read: error", [posted(gate, ready, toy(), fail=n)[:2] for n in at],
         [([("error", CANNOT + "gh api: HTTP 502")], True)])

    # a reason too long for GitHub's 140 characters is cut, never who merges
    files = ["hooks/a.py", "hooks/" + "b" * 200]
    text = "".join(what for _, what in posted(gate, [pr(files, [rec("critical", files[:1])])], toy())[0])
    s.ok("a long reason keeps who merges", len(text) == 140 and text.endswith("..." + OWNER), text)

    # tags too many for 140 characters are cut, never the severity, the colon after the tags, who merges or a passed record's text:
    # `apex tags arm`, `apex pr` and the sidebar read them
    many = json.dumps(dict(CATALOGUE, tags=dict(CATALOGUE["tags"], **{
        "area:part-%02d" % i: {"floor": "critical", "paths": ["core/**"]} for i in range(12)})))
    long = ["core/a.py", "core/" + "b" * 200]
    for name, comments, what, tail in (("a valid record", [rec("critical", HIGH)], re.escape(VALID), OWNER),
                                       ("no record", [], "no review record", OWNER),
                                       ("a long reason", [rec("critical", long[:1])], r"reviewer 1 \(claude-sonnet[^;]*\.\.\.", OWNER)):
        got = posted(gate, [pr(long if name == "a long reason" else HIGH, comments)], toy(many))[0]
        text = "".join(d for _, d in got)
        s.ok("many tags, %s: severity, tags, what and who merges" % name,
             len(text) <= 140 and re.fullmatch(r"critical \[area:core, [^\]]*\.\.\.\]: " + what + re.escape(tail), text) is not None, repr(got))
    high = json.dumps(dict(CATALOGUE, tags=dict(CATALOGUE["tags"], **{
        "area:part-%02d" % i: {"floor": "high", "paths": ["core/**"]} for i in range(12)})))
    got = posted(gate, [pr(HIGH, [rec("high", HIGH)])], toy(high))[0]
    s.ok("many tags, a high PR that passes", [state for state, _ in got] == ["success"] and len(got[0][1]) <= 140
         and re.fullmatch(r"high \[area:core, [^\]]*\.\.\.\]: " + re.escape(VALID), got[0][1]) is not None, repr(got))

    # once the first call shows an open PR into the default branch, any failed call posts `error` on its head; before that, nothing
    s.eq("control: with no API error the PR passes", posted(gate, [pr(MEDIUM, [MED_OK]), pr(MEDIUM, number=8)], toy())[0], [MED_PASS])
    errors = on_api_errors(gate)
    for n, (call, got, raised) in enumerate(errors):
        s.eq("an API error in call %d, `%s`" % (n + 1, " ".join(call[:3])), (got, raised),
             ([("error", CANNOT + "gh api: HTTP 502")] if n else NOTHING, True))
    pull, listing = "repos/o/r/pulls/%d", "--paginate"
    s.eq("the API errors covered: the PR, the listing, the twin, both PRs' files and comments, the PR again, the post",
         [call[0] for call, _, _ in errors], [pull % 7, listing, pull % 8] + [listing] * 4 + [pull % 7, "-X"])
    for name, other in (("into another branch", pr(DOCS, base="b1")), ("closed", pr(DOCS, state="closed"))):
        s.eq("a PR %s: decided by the first call, so no later one can fail" % name,
             posted(gate, [other, pr(MEDIUM, [MED_OK], number=8)], toy(), fail=1), (NOTHING, False, [[pull % 7]]))
    s.eq("control: a gate that posts nothing on an API error is seen",
         [got for _, got, _ in on_api_errors(load(broken("except Exception as e:", "except ValueError as e:")))], [NOTHING] * len(errors))
    s.ok("gh() raises when `gh` fails after a first page", gh_raises(gate))
    s.ok("control: a gh() that ignores the exit code is seen", not gh_raises(load(broken(
        'if r.returncode:\n        raise RuntimeError("gh api', 'if False:\n        raise RuntimeError("gh api'))))
    s.eq("control: a gate that splits at every line separator cannot read that comment",
         [state for state, _ in case(load(broken(r'.split("\n")', ".splitlines()")),
                                     "a comment with line separators other than the newline")], ["error"])

    # a recipe or a catalogue that git cannot read is an error, not a repository without one
    for lost, files in ((".claude", ["Makefile"]), (".github", HIGH)):
        got, raised, _ = posted(gate, [pr(files, [rec("medium", files)])], toy(lost=lost))
        s.ok("git cannot read %s: error" % lost, [state for state, _ in got] == ["error"] and "cannot read HEAD:" in got[0][1] and raised, repr(got))

    # the rules come from the gate's own checkout, and nothing beside them stands in for the standard library
    s.eq("no apex package to import: error", in_a_copy(source, rules=False), [["error", CANNOT + "No module named 'apex'"]])
    s.eq("a re.py planted in lib/ is not imported", in_a_copy(source, plant="lib/re.py"), [list(LOW_PASS)])
    s.eq("control: with lib/ first on the import path it is", in_a_copy(broken("sys.path.append(", "sys.path.insert(0, "),
                                                                        plant="lib/re.py"), "PLANTED")

    # with no GATE_REPO the gate judges its own repository, whose catalogue leaves to the owner what the gate imports or reads
    s.eq("apex's own repository, a PR that edits the gate", posted(gate, [pr(["gate/review_gate.py"])], "")[0], [GATE_EDIT])
    tags, _, _ = gate.rules()
    own = tags.validate(json.loads(read(os.path.join(ROOT, ".github", "tags.json"))), "tags.json")
    rules = loaded()
    other = types.ModuleType("other")
    other.__file__ = os.path.join(ROOT, "other", "x.py")
    with mock.patch.dict(sys.modules, {"other": other}):
        s.eq("control: a module loaded from any other folder is listed too", loaded(), sorted(rules + ["other/x.py"]))
    s.ok("the gate imported its rules from lib/", {"lib/apex/core/%s.py" % m for m in ("globs", "record", "tags", "trusted")} <= set(rules),
         repr(rules))
    decides = sorted(rules + FORMS + ["gate/review_gate.py", os.path.relpath(tags.DEFAULT, ROOT).replace(os.sep, "/")])
    for path in decides:
        s.eq("%s decides merges: its severity in apex's catalogue" % path, tags.classify([path], own)["severity"], "critical")
    for glob in own["tags"]["area:gate"]["paths"]:
        if glob.startswith(("gate/", "lib/", "data/", ".gitattributes")):
            less = json.loads(json.dumps(own))
            less["tags"]["area:gate"]["paths"].remove(glob)
            s.ok("control: without `%s` a file the gate loads is not critical" % glob,
                 any(tags.classify([path], less)["severity"] != "critical" for path in decides))
    # a file that the gate does not load keeps the severity of its own area
    for path, want in (("lib/apex/core/stages.py", "high"), ("lib/apex/core/new.py", "high"), ("lib/apex/execute/__init__.py", "high"),
                       ("lib/apex/routes.py", "medium"), ("lib/apex/commands/__init__.py", "medium"),
                       ("orca/.gitattributes", "medium")):
        s.eq("%s decides no merge: its severity in apex's catalogue" % path, tags.classify([path], own)["severity"], want)
    # what every executor starts with is a prompt; what an installed plugin declares and allows is the owner's
    for path, want in (("data/executor-brief.md", "medium"), ("docs/agent-guide.md", "medium"),
                       ("permissions.json", "critical"), (".claude-plugin/plugin.json", "critical"),
                       (".claude-plugin/marketplace.json", "critical"), (".antigravity-plugin/plugin.json", "critical"),
                       ("orca/orca-plugin.json", "critical")):
        s.eq("%s: its severity in apex's catalogue" % path, tags.classify([path], own)["severity"], want)
    s.done()


if __name__ == "__main__":
    probe(*sys.argv[2:]) if sys.argv[1:2] == ["--probe"] else main()
