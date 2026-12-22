"""Run the project's checks on a clean tree at the exact commit and record the evidence: apex verify [--json] [--pr N] [--dir PATH].

The checks are the recipe of `project.checks` in `.claude/apex.json`, or the package.json scripts test, lint, typecheck and build
(core.verify says how a run goes). Progress and the tail of every red check go to stderr; stdout gets the line
`evidence <sha> <cmd>=<rc> ...` for the phase report, or with `--json` the evidence as JSON, `{sha, clean, source, commands,
rc}`, the shape of `facts.evidence`. The row is written to `--dir` (the factory passes the job's folder) or to the session's
phase. `--pr N` creates or edits in place the PR's comment marked `<!-- apex:evidence -->`, only when the PR's head on GitHub is this checkout's HEAD and the run proved it
(a run that ends exit 2 posts nothing); if `gh` fails the row stays written and the exit is 2 with gh's error. On a project with CI, `--pr N` posts CI's verdict on HEAD, read and not waited for or pushed, instead of running the checks (a
head with no finished run is exit 2, nothing posted). Exit 0 green, 1 a check is red, 2 it could not prove the commit (dirty tree, no checks,
HEAD moved, no git repository, a bad option, or gh failed).
"""
import json
import sys

from apex import config, state
from apex.core import ci_gate, gh, verify

USAGE = "usage: apex verify [--json] [--pr N] [--dir PATH]\n"


def _say(line):
    sys.stderr.write(line + "\n" if line.startswith("\n") else "apex verify: %s\n" % line)


def _parse(argv):
    """`(as_json, pr, dir)`, or an error message."""
    as_json, pr, dir_, args = False, None, None, list(argv)
    while args:
        a = args.pop(0)
        if a == "--json":
            as_json = True
        elif a in ("--pr", "--dir"):
            if not args or args[0].startswith("-"):
                return "%s needs a value" % a
            v = args.pop(0)
            if a == "--dir":
                dir_ = v
            elif not v.isdigit() or int(v) < 1:
                return "--pr takes a PR number, got %r" % v
            else:
                pr = int(v)
        else:
            return "unknown argument %r" % a
    return as_json, pr, dir_


def _pr_head(pr, cwd):
    """The sha of the head of pull request `pr` on GitHub: what a comment on it is evidence for. The repository is the origin's, as `ci_gate.read` takes it (gh's own default
    is the upstream first); where the origin is no GitHub repository, gh's default. GhError when it cannot be read."""
    found = ci_gate._repo(cwd)[0]
    got = gh.api("repos/%s/pulls/%d" % ("%s/%s" % found if found else "{owner}/{repo}", pr), cwd=cwd)
    sha = ((got or {}).get("head") or {}).get("sha") if isinstance(got, dict) else None
    if not isinstance(sha, str) or not sha:
        raise gh.GhError("GitHub answered PR %d with no head sha" % pr)
    return sha


def main(argv):
    parsed = _parse(argv)
    if isinstance(parsed, str):
        sys.stderr.write("apex verify: %s\n%s" % (parsed, USAGE))
        return 2
    as_json, pr, dir_ = parsed
    try:
        code, ev = verify.verify(".", dir_, _say, read_ci=pr is not None)
    except (state.StateError, config.ConfigError) as e:
        sys.stderr.write("apex verify: %s\n" % e)
        return 2
    if ev is None:
        return code
    line = verify.evidence_line(ev["sha"], ev["commands"])
    if as_json:
        print(json.dumps({k: v for k, v in ev.items() if k in ("sha", "clean", "source", "commands", "rc")}))  # the documented shape: no CI urls
        sys.stderr.write(line + "\n")
    else:
        print(line)
    if pr is not None:
        if code == 2:  # HEAD moved while it ran (`clean` false): it proves neither commit
            sys.stderr.write("apex verify: the evidence row is written, but nothing is posted on PR %d: the run could not prove the commit\n" % pr)
            return 2
        try:
            theirs = _pr_head(pr, verify.toplevel("."))
            if theirs != ev["sha"]:
                sys.stderr.write("apex verify: the head of PR %d is %s and this checkout is at %s: nothing posted (push this commit, or run it where the PR's head is)\n" % (pr, theirs, ev["sha"]))
                return 2
            done = gh.upsert_comment(pr, verify.COMMENT_MARKER, verify.comment_body(ev["sha"], ev["commands"]),
                                     cwd=verify.toplevel("."))
        except (gh.GhError, state.StateError) as e:
            sys.stderr.write("apex verify: the evidence row is written, but the comment on PR %d is not: %s\n" % (pr, e))
            return 2
        _say("comment on PR %d %s" % (pr, done))
    return code
