#!/usr/bin/env python3
"""The judging steps (`apex wave new|report|merge|review|findings|fix|close`), `apex wave` alone and `apex rounds --reset` on a plan in a
folder that is in no repository, as another driver than `apex wave run` calls them: the rounds are those of the checkout the command was
started in (danitrrga/apex issue 115).

Seen red on the code before it:
  FAIL: wave fix: exit: got (2, 'apex wave fix: not in a git repository: ...'), want (0, '')
"""
import json
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import helpers  # noqa: E402
import test_close_record as cr  # noqa: E402
import test_wave_prepare as wp  # noqa: E402
import wave_run_world as wr  # noqa: E402

s = helpers.Suite()
IDENT = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}


def report(worktree, run, unit, body):
    """The report an agent writes in the folder `apex scratch new` makes in its worktree; its path."""
    folder = helpers.apex(worktree, "scratch", "new", run, unit).stdout.strip()
    return helpers.write(folder, "report.json", json.dumps(body))


def case_outside():
    sc = wp.Scene(tasks=[wp.task("T1", 1, ["docs/a.md"])], config={"rounds": 5})  # not the default cap: the checkout's file is the one read
    env = dict(sc.env, **IDENT)
    part = os.path.join(helpers.mkdtemp_nogit(), "01-alpha")
    for name in ("plan.md", "postmortem.md"):
        with open(os.path.join(sc.part, name), encoding="utf-8") as f:
            helpers.write(part, name, f.read())
    helpers.write(part, "context.md", "# context\n\n## Intent\nit works\n")
    ran = []

    def step(name, *argv):
        r = helpers.apex(sc.cwd, *argv, env=env)
        s.eq("%s: exit" % name, (r.returncode, r.stderr.strip()[:300] if r.returncode else ""), (0, ""))
        if not r.returncode:
            ran.append(name)
        return r

    def answer(r):
        try:
            return json.loads(r.stdout)
        except ValueError:
            return {}

    args = answer(step("wave new", "wave", "new", "--part-dir", part, "--branch", "phase"))
    run, base = args.get("run"), args.get("base")
    if not s.ok("wave new: prints the run", bool(run)):
        return
    wt = os.path.join(helpers.mkdtemp("apex-agent-"), "T1")
    helpers.git(sc.repo, "worktree", "add", "-q", "-b", "worktree-agent-T1", wt, "phase")
    helpers.write(wt, "docs/a.md", "a2\n")
    helpers.git(wt, "add", "-A")
    helpers.git(wt, "commit", "-qm", "work\n\nApex-Task: 01-alpha/T1\nApex-Run: %s" % run)
    path = report(wt, run, "T1", {"status": "done", "branch": "worktree-agent-T1", "outside": []})
    v = answer(step("wave report", "wave", "report", "--part-dir", part, "--run", run, "--unit", "T1", "--line", "done %s commits=1" % path))
    s.eq("wave report: next", v.get("next"), "merge")

    v = answer(step("wave fix", "wave", "fix", "--part-dir", part, "--run", run, "--why", "a red check"))
    s.eq("wave fix: the round is counted against the checkout's cap", v.get("rounds"), "1/5")

    v = answer(step("wave merge", "wave", "merge", "--part-dir", part, "--run", run, "--branches", "worktree-agent-T1", "--final"))
    s.eq("wave merge: the gate is green", v.get("next"), "review")

    v = answer(step("wave review", "wave", "review", "--part-dir", part, "--run", run, "--from", base or "HEAD", "--to", "HEAD", "--security"))
    units = [x["unit"] for x in v.get("reviewers") or []]
    if s.eq("wave review: the seats", units, ["r1-sec"]):
        path = report(sc.cwd, run, "r1-sec", {"looked_at": ["docs/a.md"], "findings": [], "criteria": []})
        v = answer(step("wave findings", "wave", "findings", "--run", run, "--report", "reviewed %s looked_at=1 findings=0 criteria_no=0 criteria_unproven=0" % path))
        s.eq("wave findings: next", v.get("next"), "done")

    v = answer(step("wave (summary)", "wave", "--run", run))
    s.eq("wave (summary): the gate and the rounds", (v.get("gate"), v.get("rounds")), ("pass", "1/5"))

    r = step("wave close", "wave", "close", "--phase", part)
    s.ok("wave close: no cost line for a folder whose cost cannot be read", "cost" not in r.stdout + r.stderr, (r.stdout + r.stderr)[-300:])

    judged = ["wave " + x for x in ("new", "report", "merge", "review", "findings", "fix", "close")]
    s.eq("the judging steps that ran", sorted(x for x in ran if x in judged), sorted(judged))

    r = step("rounds --reset", "rounds", part, "--reset", "the owner fixed it")
    s.eq("rounds --reset: the count restarts under the checkout's cap", r.stdout.strip(), "rounds 0/5")


def case_close_outside():
    """The close of a change that owes a review, on a phase folder that is in no repository: `wave new --from close`, a closing
    review, then `wave close --reuse` takes its record from the run, posts it and labels the PR (a fake gh).

    Control, with `_reuse` of execute/close.py passing over a phase outside the checkout:
      FAIL: close --reuse outside: exit, workers started: got (1, 0), want (0, 0)"""
    w = cr.two_part(wr)
    try:
        part = os.path.join(helpers.mkdtemp_nogit(), "01-alpha")
        shutil.copytree(w.part, part)
        w.part = part
        branch = helpers.git(w.cwd, "symbolic-ref", "--short", "HEAD").strip()
        r = helpers.apex(w.cwd, "wave", "new", "--part-dir", part, "--branch", branch, "--from", "close", env=w.env())
        args = json.loads(r.stdout) if r.returncode == 0 else {}
        s.eq("wave new --from close outside: exit, the folder of the arguments",
             (r.returncode, os.path.realpath(args.get("part_dir") or "")), (0, os.path.realpath(part)))

        r = cr.close(w)
        s.eq("close outside: the closing review is finished", (r.returncode, r.stderr.strip()[-300:] if r.returncode else ""), (0, ""))

        helpers.git(w.cwd, "remote", "add", "origin", "https://" + "github" + ".com/o/r.git")
        head = helpers.git(w.cwd, "rev-parse", "HEAD").strip()
        helpers.git(w.cwd, "update-ref", "refs/remotes/origin/" + branch, head)
        gbin, _ = cr.fake_gh(helpers.mkdtemp("apex-gh-"))
        before = len(w.starts())
        r = cr.close(w, "--reuse", "--pr", "7", PATH=gbin + os.pathsep + w.env()["PATH"])
        lines = r.stdout.splitlines()
        s.eq("close --reuse outside: exit, workers started", (r.returncode, len(w.starts()) - before), (0, 0))
        s.ok("close --reuse outside: the record comes from the finished review", "reused the closing review" in r.stdout, r.stdout[-400:])
        record = os.path.join(part, "research", "close-record.json")
        s.ok("close --reuse outside: the record is written in the folder", "record: valid, written to %s" % os.path.realpath(record) in r.stdout
             and os.path.isfile(record), r.stdout[-600:])
        s.ok("close --reuse outside: the record is posted and the PR labelled",
             "post: record valid; comment created on #7" in lines and any(x.startswith("labels: github: #7 added") for x in lines), r.stdout[-600:])
    finally:
        wr._cleanup_world(w)


if __name__ == "__main__":
    case_outside()
    case_close_outside()
    s.done()
