#!/usr/bin/env python3
"""The options of the close and of `wave new` for a driver that runs the review itself: `apex wave close --reuse` uses a finished closing
review of the head or ends with 1, and starts nobody; `--no-arm` leaves the automatic merge out; `apex wave new --from close` prints the
arguments the close builds for its own review.

The toy world and its fake `orca` are wave_run_world.py's.

Seen red on the code before it:
  FAIL: reuse with no finished review: exit: got (2, 'usage: apex wave close --phase D [--pr N] ...'), want (1, '')
  FAIL: --from close: exit: got (2, "apex wave new: --from is 'close', not one of gate"), want (0, '')
and with `--reuse` read and not used:
  FAIL: reuse with no finished review: workers started: got 1, want 0
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import helpers  # noqa: E402
import test_wave_prepare as wp  # noqa: E402
import wave_run_world as wr  # noqa: E402

s = helpers.Suite()

# the fake `gh`: what `tags label` and `tags arm` of a low parcel ask on PR 7, anything else is refused
FAKE_GH = r'''
import json, os, sys
a = sys.argv[1:]
body = sys.stdin.read() if "--input" in a else ""
open(os.environ["FAKE_GH_LOG"], "a").write(json.dumps([a, body]) + "\n")
def out(x):
    print(json.dumps(x)); sys.exit(0)
if a[0] != "api":
    sys.stderr.write("unknown command %s\n" % a[0]); sys.exit(1)
route = [x for x in a[1:] if x == "graphql" or x.startswith("repos/")][0].split("?")[0]
head = os.environ["FAKE_GH_HEAD"]
if route == "graphql":
    out({"data": {}})
table = {"repos/{owner}/{repo}": {"default_branch": "master", "allow_auto_merge": True},
         "repos/{owner}/{repo}/pulls/7": {"number": 7, "node_id": "PR_node7", "state": "open", "draft": False, "base": {"ref": "master", "sha": os.environ["FAKE_GH_BASE"]},
                                          "head": {"sha": head}, "labels": []},
         "repos/{owner}/{repo}/pulls/7/files": [{"filename": "README.md"}],
         "repos/{owner}/{repo}/rules/branches/master": [{"type": "required_status_checks", "parameters": {"required_status_checks": [{"context": "Review gate"}]}}],
         "repos/{owner}/{repo}/labels": [], "repos/{owner}/{repo}/issues/7/labels": [],
         "repos/{owner}/{repo}/commits/%s/status" % head: {"statuses": []}}
if route in table:
    out(table[route])
sys.stderr.write("gh: Not Found (HTTP 404): %s\n" % route); sys.exit(1)
'''


def close(w, *flags, **env):
    before = len(w.starts())
    r = helpers.apex(w.cwd, "wave", "close", "--phase", w.part, *flags, env=w.env(**env))
    return r, len(w.starts()) - before


def case_reuse():
    """A low parcel whose post-mortem asks for the security review owes one seat."""
    w = wr.world(tasks=[wp.task("T1", 1, ["docs/a.md"])], security=True, behave={"units": {"r1-sec": {"mode": "ok", "looked_at": ["docs/a.md"]}}})
    try:
        helpers.write(w.cwd, "docs/a.md", "docs\n")
        helpers.git(w.cwd, "add", "-A")
        helpers.git(w.cwd, "commit", "-qm", "docs")
        r, started = close(w, "--reuse")
        s.eq("reuse with no finished review: exit", (r.returncode, r.stderr.strip()[:200] if r.returncode != 1 else ""), (1, ""))
        s.eq("reuse with no finished review: workers started", started, 0)
        s.ok("reuse with no finished review: the close says why", "no finished review" in r.stdout, r.stdout[-300:])

        r = helpers.apex(w.cwd, "wave", "new", "--part-dir", w.part, "--branch", "phase", "--from", "close", env=w.env())
        s.eq("--from close: exit", (r.returncode, r.stderr.strip()[:200] if r.returncode else ""), (0, ""))
        printed = json.loads(r.stdout) if r.returncode == 0 else {}

        r, started = close(w)
        s.eq("the close with its own review: exit, one seat", (r.returncode, started), (0, 1))
        runs = [x for x in w.runs() if w.state(x)["args"].get("from") == "close"]
        real = w.state(runs[-1])["args"] if runs else {}
        head = helpers.git(w.cwd, "rev-parse", "HEAD").strip()
        s.ok("--from close: the run is named as a close's at the head", str(printed.get("run")).startswith("01-alpha-close-%s-" % head[:7]), str(printed.get("run")))
        s.ok("--from close: the base is where the branch left the default branch, not the head", printed.get("base") not in (None, head), str(printed.get("base")))
        s.eq("--from close: the arguments are the close's own", {k: v for k, v in printed.items() if k != "run"}, {k: v for k, v in real.items() if k != "run"})

        r, started = close(w, "--reuse")
        s.eq("reuse with a finished review: exit, workers started", (r.returncode, started), (0, 0))
        s.ok("reuse with a finished review: the record comes from it", "reused the closing review" in r.stdout, r.stdout[-300:])
    finally:
        wr._cleanup_world(w)


def case_no_arm():
    """A low parcel owes no record: the close labels the PR and arms its merge. The control without the option shows the fake sees the arming."""
    w = wr.world(tasks=[wp.task("T1", 1, ["README.md"])])
    try:
        helpers.write(w.cwd, "README.md", "docs\n")
        helpers.git(w.cwd, "add", "-A")
        helpers.git(w.cwd, "commit", "-qm", "docs")
        helpers.git(w.repo, "remote", "add", "origin", "https://github" + ".com/example/toy.git")
        helpers.stub(w.bin, "gh", FAKE_GH)
        log = os.path.join(w.dir, "gh.log")
        env = {"FAKE_GH_LOG": log, "APEX_GH_BACKOFF_S": "0", "FAKE_GH_HEAD": helpers.git(w.cwd, "rev-parse", "HEAD").strip(),
               "FAKE_GH_BASE": helpers.git(w.cwd, "rev-parse", "master").strip()}

        def armed(*flags):
            if os.path.exists(log):
                os.remove(log)
            r, _ = close(w, "--pr", "7", *flags, **env)
            asked = ""
            if os.path.exists(log):  # a refused command asks GitHub nothing
                with open(log, encoding="utf-8") as f:
                    asked = f.read()
            return r, "enablePullRequestAutoMerge" in asked

        r, merge = armed()
        s.eq("close --pr: exit, the merge is armed", (r.returncode, merge), (0, True)) or print(r.stdout, r.stderr)
        r, merge = armed("--no-arm")
        s.eq("close --pr --no-arm: exit, the merge is armed", (r.returncode, merge), (0, False))
        s.ok("close --pr --no-arm: the close says the merge was left out", "merge: SKIP (--no-arm)" in r.stdout, r.stdout[-300:])
    finally:
        wr._cleanup_world(w)


if __name__ == "__main__":
    case_reuse()
    case_no_arm()
    s.done()
