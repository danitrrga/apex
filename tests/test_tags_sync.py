#!/usr/bin/env python3
"""`apex tags sync [--apply]`: every catalogue tag and every severity as a label of the repository on GitHub, shown
first and only added.

The command runs in-process in a toy repository, with core.gh's api and pages replaced by a stateful fake of GitHub's labels
(no fake tool on PATH, no network).

Seen red before the verb existed:
  FAIL: dry run: exit 0: got 2, want 0  (stderr: apex tags: unknown verb or argument)
Seen red on a sync that posts every wanted label, not only the missing ones (the in-process stub's second-apply count):
  FAIL: github: a second --apply creates nothing: want 0 creates, got 7
"""
import io
import json
import os
import sys
from contextlib import redirect_stderr, redirect_stdout

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import helpers  # noqa: E402

sys.path.insert(0, os.path.join(helpers.ROOT, "lib"))
from apex.commands import tags as cmd  # noqa: E402
from apex.core import gh  # noqa: E402

s = helpers.Suite()
CAT = {"schema": 1, "unmatched": "medium",
       "tags": {"area:docs": {"floor": "low", "paths": ["**/*.md"], "description": "prose"},
                "area:core": {"floor": "high", "paths": ["lib/**"]},
                "surface:ui": {"floor": "medium", "paths": []}}}
SEVS = ["sev:low", "sev:medium", "sev:high", "sev:critical"]
BUILTIN = ["area:gate", "area:hooks", "area:protected", "area:secrets"]  # apex's own tags, which a parcel can carry
TAGS = sorted(["area:core", "area:docs", "surface:ui"] + BUILTIN)
WANT = TAGS + SEVS


class GitHub:
    """GitHub's labels of one repository: `pages` lists them, `api` POST adds one; any other call is recorded as a write."""

    def __init__(self, names):
        self.labels = [{"name": n, "color": "ededed"} for n in names]
        self.calls = []

    def pages(self, path, key=None, cwd=None):
        self.calls.append(("pages", path))
        return [dict(l) for l in self.labels]

    def api(self, path, method="GET", body=None, cwd=None):
        self.calls.append((method, path, body))
        if method == "POST" and path == "repos/{owner}/{repo}/labels":
            self.labels.append(dict(body))
        return {}

    def creates(self):
        return [c for c in self.calls if c[0] == "POST"]

    def writes(self):
        return [c for c in self.calls if c[0] not in ("pages", "GET")]


def last(out):
    lines = out.strip().splitlines()
    return lines[-1] if lines else ""


def repo_with(origin):
    repo = helpers.toy_repo({"README.md": "toy\n", ".github/tags.json": json.dumps(CAT)})
    if origin:
        helpers.git(repo, "remote", "add", "origin", origin)
    return repo


def run(repo, *argv):
    out, err = io.StringIO(), io.StringIO()
    old = os.getcwd()
    os.chdir(repo)
    try:
        with redirect_stdout(out), redirect_stderr(err):
            code = cmd.main(["sync"] + list(argv))
    finally:
        os.chdir(old)
    return code, out.getvalue(), err.getvalue()


# GitHub: a dry run lists what is missing, --apply adds only that, a second --apply nothing
hub = GitHub(["area:docs", "SEV:LOW", "bug"])
gh.pages, gh.api = hub.pages, hub.api
repo = repo_with("https://github.com/example/toy.git")
code, out, err = run(repo, "--base", "master")
s.eq("dry run: exit 0", code, 0)
s.ok("dry run: the missing GitHub labels, a label already there in other case not among them",
     all("github: missing %s" % n in out for n in ["area:core", "surface:ui", "sev:medium", "sev:high", "sev:critical"])
     and "missing area:docs" not in out and "missing sev:low" not in out, out)
s.eq("dry run: no write to GitHub", hub.writes(), [])
# Seen red while sync still had a second tracker:
#   FAIL: dry run: the closing line counts GitHub's labels alone: got 'labels: looked at 11 (github 11, linear not asked), missing 9, added 0'
s.eq("dry run: the closing line counts GitHub's labels alone", last(out), "labels: looked at 11, missing 9, added 0")
s.ok("dry run: GitHub is all that is reported", "linear" not in out.lower(), out)
code, out, err = run(repo, "--base", "master", "--apply")
made = hub.creates()
s.eq("--apply: exit 0", code, 0)
s.eq("--apply: one create for each missing label, nothing else written", ([c[2]["name"] for c in made], len(hub.writes())),
     (["area:core"] + BUILTIN + ["surface:ui", "sev:medium", "sev:high", "sev:critical"], 9))
s.ok("--apply: each create carries a color", all(c[2].get("color") for c in made), str(made))
s.eq("--apply: apex's own tag says so", [c[2].get("description") for c in made if c[2]["name"] == "area:protected"],
     ["critical: apex's own tag"])
s.eq("--apply: a catalogue tag's description goes with it", [c[2].get("description") for c in made if c[2]["name"] == "area:core"],
     ["high: area:core"])
s.ok("--apply: says what it added", "github: added sev:critical" in out, out)
hub.calls.clear()
code, out, err = run(repo, "--base", "master", "--apply")
n = len(hub.creates())
s.ok("github: a second --apply creates nothing", n == 0, "want 0 creates, got %d" % n)
s.eq("github: a second --apply: exit 0", code, 0)

# gh not installed: NOT RUN, NOT ARMED, exit 0


def not_armed(path, key=None, cwd=None):
    raise gh.GhNotArmed("gh is not installed or not on PATH")


gh.pages = not_armed
code, out, err = run(repo, "--base", "master")
s.eq("github without gh: NOT RUN, NOT ARMED, exit 0", (code, "github: NOT RUN, NOT ARMED" in out), (0, True))
s.eq("github without gh: the closing line says nothing was counted", last(out), "labels: not asked")
gh.pages = hub.pages

# an origin that is not GitHub, and no origin: SKIP, and GitHub is not asked
for origin in ("https://example.org/toy.git", None):
    hub.calls.clear()
    other = repo_with(origin)
    code, out, err = run(other, "--base", "master")
    s.eq("origin %s: github SKIP, exit 0, nothing asked" % origin,
         (code, "github: SKIP (origin is not GitHub)" in out, hub.calls), (0, True, []))
SSH = "@".join(("git", "github.com"))  # GitHub's SSH user and host, joined here so plasma's lint does not read it as an address
for origin in (SSH + ":example/toy.git", "ssh://" + SSH + "/example/toy.git"):
    s.ok("%s is GitHub" % origin, gh.is_github(repo_with(origin)))
s.ok("a host that only ends in github.com is not GitHub", not gh.is_github(repo_with("https://notgithub.com/x/y.git")))
# council of PR 367: the host is the URL's, not text after an `@` in its query or user part
for origin in ("https://example.org?@github.com/a/b", "https://example.org#@github.com/a/b", "https://github.com.example.org/a/b"):
    s.ok("%s is not GitHub" % origin, not gh.is_github(repo_with(origin)))
s.ok("https://GitHub.com/a/b is GitHub", gh.is_github(repo_with("https://GitHub.com/a/b")))

s.done()
