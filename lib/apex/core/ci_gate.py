"""GitHub CI as the gate of the end of a part (D26), and as the check of a base (D22).

`run(root, sha, cfg, say, timeout, protected)` is the gate `verify.verify(ci=True)` takes before it runs the project's checks. With a
GitHub origin, the CI workflow `CI_WORKFLOW` at `sha` and a `gh` that answers, it pushes the checkout's branch (`git push origin
refs/heads/<b>:refs/heads/<b>`: never forced, never a branch of `protected`, the default and production branches), finds the open pull
request of that branch or opens a draft one (once), and polls the `pull_request` runs of that workflow on `sha` until all are completed.
It returns the evidence dict, `{sha, clean, source: "ci", commands, rc}`: green (rc 0, one command `ci:<workflow>:run-<ids>` with rc 0)
only when at least one run ended and all ended `success`; red (rc 1, one command per failed job, `ci:<workflow>:run-<id>:<job>`, the run's
URL said) when one ended `failure`. It returns None, after one `say` line, only when the project has no CI the gate can use, and the caller runs the local gate: no
branch or a protected one, no GitHub origin, no CI file at `sha`. With CI it never lets the local gate stand in: a pull request that conflicts
(CI does not run on it) raises `Conflict`, which `verify` returns as `verify.CONFLICT` and `execute.integrate` answers by merging the default branch
into the phase branch; `gh` missing or not answering, a push that was rejected or failed, a run that ended any other way (cancelled, skipped), no
run within `NO_RUN_S`, no result within `timeout` raise `CiStop`, which `verify` returns as exit 2 (the owner decides), except where GitHub was
lost (`CiStop.lost`: no answer to `gh` or to the push), which it returns as `verify.LOST`, and the run pauses. Fail closed, as the base
check does: not being able to ask is never green.

The only `git push` of lib/apex is here, and it is not forced (tests/test_single_writer.py reads the code to check it): the gate runs
inside `apex wave run`, where no session step can come between the final merge and the review, and a push writes the remote, not the branch.
`APEX_CI_POLL_S` and `APEX_CI_NO_RUN_S` shorten the two waits, for the tests.

`start(root, sha, cfg, say, protected)` and `look(root, pend, say)` are the same gate cut in two, for CI after every wave (`project.wave_ci`, execute/run.py): `start`
pushes (the same push, never forced) and returns the pending verdict at once; `look` is one look at it, by the head sha, so a resumed run asks again. The wave's
CI is never a stop: whatever cannot be asked or answered is "lost" and the final gate, unchanged, decides.

`base_green(top, base, say, cfg)` is D22's check of a base that came from the default branch: a green push run of `CI_WORKFLOW` on `base`. A
project with CI (`has_ci`) never falls back to the local checks: it waits for a run in progress and raises `CiStop` for any other answer but green.

Imports the standard library, apex.config, apex.util, core.evidence and core.gh.
"""
import os
import re
import subprocess
import time
from urllib.parse import quote

from apex import config
from apex.core import evidence, gh
from apex.util import env_seconds

CI_WORKFLOW = ".github/workflows/ci.yml"  # the workflow whose last job is `All checks`; on a push to the default branch it runs every suite
GIT_TIMEOUT_S = 30
PUSH_TIMEOUT_S = 120
POLL_S = 15.0
NO_RUN_S = 300.0  # how long a pushed sha may have no run before CI is taken for not running it
_UNREACHABLE = re.compile(r"Could not resolve (?:host|proxy)|Failed to connect to|Could not connect to server|connect to host \S+ port|Connection (?:was )?reset|Connection timed out|"
                          r"Operation timed out|Connection closed by|hung up unexpectedly|unexpected disconnect|returned error: 5\d\d|Network is unreachable|No route to host|"
                          r"Broken pipe", re.IGNORECASE)  # a push that did not reach the server or lost it, in the words of git, curl and ssh
_REFUSED = re.compile(r"rejected|denied|\b403\b", re.IGNORECASE)  # the server's no, which wins: it can stand beside a hang-up


def _git(root, *args, timeout=GIT_TIMEOUT_S):
    """git in `root`, never asking for a password: the CompletedProcess, or one with exit 124 (out of time) or 127 (no git)."""
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0")
    try:
        return subprocess.run(["git", "-C", root] + list(args), capture_output=True, text=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL, timeout=timeout, env=env)
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(list(args), 124, "", "git %s did not finish in %d s" % (args[0], timeout))
    except OSError as e:
        return subprocess.CompletedProcess(list(args), 127, "", "cannot run git (%s)" % e)


def _first_line(text, limit=160):
    return ((text or "").strip().splitlines() or [""])[0][:limit]


class CiStop(Exception):
    """The project has CI (`has_ci`) and CI cannot give the answer: the caller stops and the owner decides; the checks are never run here in its
    place. `detail` is the text for whoever reads the stop (the failed jobs of a red run)."""

    def __init__(self, why, detail="", red=False, lost=False):
        super().__init__(why)
        self.lost = lost  # `lost`: GitHub gave no answer (`gh.GhError.lost`), so the same call can be made later
        self.detail, self.red = detail, red  # `red`: CI ran the commit and it failed (a verdict), not an answer that is missing or undecided


class Conflict(Exception):
    """The pull request of the branch conflicts with its base, so CI does not run on it: the caller merges the base into the branch."""

    def __init__(self, number):
        super().__init__("pull request #%d conflicts with its base, and CI does not run on a conflicting pull request" % number)
        self.number = number


def _ci(root, sha):
    """((owner, repo), None) when CI can be asked about `sha`: `origin` is a GitHub repository (`gh.origin`) and `CI_WORKFLOW` is in the tree of `sha`; else (None, why not)."""
    found = gh.origin(root)
    if not found:
        return None, "no origin remote" if _git(root, "remote", "get-url", "origin").returncode else "the origin is not a GitHub repository"
    if _git(root, "cat-file", "-e", "%s:%s" % (sha, CI_WORKFLOW)).returncode:
        return None, "%s is not at %s" % (CI_WORKFLOW, sha[:7])
    return found, None


def has_ci(root, sha):
    """True when the project has CI at `sha` (`_ci`)."""
    return _ci(root, sha)[0] is not None


def _failed_jobs(top, found, run_id):
    """The names of the failed jobs of a run, best effort (the run is red either way)."""
    try:
        got = gh.api("repos/%s/%s/actions/runs/%s/jobs?per_page=100" % (found[0], found[1], run_id), cwd=top) or {}
        return [j.get("name") for j in got.get("jobs") or [] if isinstance(j, dict) and j.get("conclusion") == "failure" and j.get("name")]
    except gh.GhError:
        return []


def base_green(top, base, say, cfg):
    """True when GitHub has run `CI_WORKFLOW` on a push of the sha `base` to the default branch (`config.default_branch`, that one name), at least once, and
    every such run is completed with the conclusion success (`_verdict`). Only when that push query finds no run is the sha asked for in any event (a
    base that is a phase-branch commit, never pushed to the default branch, has the run of its pull request). A run queued or in progress is polled until it completes (`APEX_CI_POLL_S`), for at most
    `project.check_timeout_s`, and then judged. A project with no CI (`has_ci` false: no GitHub origin, no workflow at `base`) is not asked about: False,
    with one stderr line saying why, and the caller runs the checks here. With CI, a red run, no run, a gh that is missing
    or fails, or a run still going at the limit raises CiStop: the checks are never run here in its place. No row is written for a CI answer."""
    found, why = _ci(top, base)
    if not found:
        say("base checks: CI not used (%s); running the checks here" % why)
        return False

    def undecided(why, detail="", hint=""):
        raise CiStop("base %s: CI cannot show it green: %s%s" % (base[:8], why, hint), detail)

    branch = config.default_branch(top, ((cfg or {}).get("project") or {}).get("default_branch"))
    if not branch:
        undecided("project.default_branch is not set and there is no origin/HEAD", hint=": set it so CI can be asked")
    limit = ((cfg or {}).get("project") or {}).get("check_timeout_s") or 1200
    poll, started, told = env_seconds("APEX_CI_POLL_S", POLL_S), time.monotonic(), False
    try:
        while True:
            runs = (_runs(top, *found, "head_sha=%s&event=push&branch=%s" % (base, quote(branch, safe="")))  # the base of a run that came from the default branch
                    or _runs(top, *found, "head_sha=%s" % base))  # a phase-branch commit that never got a push run: its pull request's run counts
            if not runs:
                undecided("no run of %s for %s on %s or on any pull request: the base is a phase-branch commit that no CI has run" % (CI_WORKFLOW, base[:7], branch),
                          hint="; run `apex wave run ... --from gate` to judge the head, or push it so the pull request's CI runs")
            going = [r for r in runs if r.get("status") != "completed"]
            if not going:
                break
            if time.monotonic() - started >= limit:
                undecided("%s on %s was still running after %d s (project.check_timeout_s)" % (CI_WORKFLOW, branch, limit))
            if not told:
                told = True
                say("base checks: waiting for %s on %s (%s)" % (CI_WORKFLOW, base[:7], ", ".join(str(r.get("html_url") or r.get("id")) for r in going)))
            time.sleep(poll)
        lines = []
        ev, why = _verdict(top, *found, base, runs, lines.append)
    except gh.GhError as e:
        undecided(_first_line(str(e), 400), hint="" if e.lost else " (install or log in to gh)")
    if ev is None:
        undecided(why)
    if ev["rc"]:
        raise CiStop("base %s is red in CI: %s" % (base[:8], "; ".join(lines)), "\n".join(lines), red=True)  # only `failure` is a red verdict
    say("base checks: CI passed %s (%s on %s, success)" % (base[:7], CI_WORKFLOW, branch))
    return True


def _pull(root, owner, repo, branch, cfg, say, info):
    """The number of the open pull request from `branch`: the one that exists, else a draft opened now (to the default branch, from
    `info`, GitHub's answer for the repository, when the project does not name it)."""
    base = "repos/%s/%s" % (owner, repo)
    open_ = gh.api("%s/pulls?state=open&head=%s" % (base, quote("%s:%s" % (owner, branch), safe=":/")), cwd=root)
    if isinstance(open_, list) and open_ and isinstance(open_[0], dict) and isinstance(open_[0].get("number"), int):
        return open_[0]["number"]
    target = ((cfg.get("project") or {}).get("default_branch")) or (info if isinstance(info, dict) else {}).get("default_branch")
    if not isinstance(target, str) or not target:
        raise gh.GhError("the default branch of %s/%s is not known: set project.default_branch" % (owner, repo))
    made = gh.api("%s/pulls" % base, "POST", {"title": "apex: %s" % branch, "head": branch, "base": target, "draft": True,
                                              "body": "Opened by the apex gate so that CI runs on the phase branch. The session marks it ready at the close."}, cwd=root)
    if not isinstance(made, dict) or not isinstance(made.get("number"), int):
        raise gh.GhError("GitHub did not answer with the number of the draft pull request")
    say("opened draft pull request #%d for %s" % (made["number"], branch))
    return made["number"]


def _runs(root, owner, repo, query):
    """The runs of `CI_WORKFLOW` that `query` (it names the sha) finds: [{id, status, conclusion, event, html_url}], without a cancelled run that one of the same
    event started later replaced."""
    got = gh.api("repos/%s/%s/actions/runs?%s&per_page=100" % (owner, repo, query), cwd=root) or {}
    runs = got.get("workflow_runs") if isinstance(got, dict) else None
    if not isinstance(runs, list):
        raise gh.GhError("GitHub answered %s with no workflow_runs" % query)
    runs = [r for r in runs if isinstance(r, dict) and str(r.get("path") or "").split("@")[0] == CI_WORKFLOW]
    def began(r):  # a run started again keeps its id
        return str(r.get("run_started_at") or r.get("created_at") or ""), r.get("id") or 0

    newest = {}
    for r in runs:
        newest[r.get("event")] = max(newest.get(r.get("event"), ("", 0)), began(r))
    return [r for r in runs if r.get("conclusion") != "cancelled" or began(r) >= newest[r.get("event")]]


def _evidence(sha, commands, rc):
    return {"sha": sha, "clean": True, "source": evidence.CI_SOURCE, "commands": commands, "rc": rc}


def _verdict(root, owner, repo, sha, runs, say):
    """(evidence, None) for finished runs that decide the gate, (None, why) when they do not (`run` then stops: the project has CI, so the checks are not run here)."""
    failed = [r for r in runs if r.get("conclusion") == "failure"]
    if failed:
        commands, urls = [], []
        for r in failed:
            jobs = _failed_jobs(root, (owner, repo), r.get("id")) if isinstance(r.get("id"), int) else []  # the names are for the fixer; the run is red either way
            url = r.get("html_url") if isinstance(r.get("html_url"), str) and r.get("html_url") else ""
            if url and url not in urls:
                urls.append(url)
            say("CI failed at %s: run %s, failed jobs: %s, %s" % (sha[:7], r.get("id"), ", ".join(jobs) or "none named", url or "no URL"))
            commands += [{"cmd": "ci:%s:run-%s:%s" % (CI_WORKFLOW, r.get("id"), j), "rc": 1} for j in jobs] or [{"cmd": "ci:%s:run-%s" % (CI_WORKFLOW, r.get("id")), "rc": 1}]
        ev = _evidence(sha, commands, 1)
        if urls:
            ev["urls"] = urls
        return ev, None
    odd = sorted({"run %s ended %s (%s)" % (r.get("id"), r.get("conclusion") or "with no conclusion", r.get("html_url") or "no URL") for r in runs if r.get("conclusion") != "success"})
    if odd:
        return None, "; ".join(odd)
    ids = ",".join(str(r.get("id")) for r in runs)
    return _evidence(sha, [{"cmd": "ci:%s:run-%s" % (CI_WORKFLOW, ids), "rc": 0}], 0), None


def _push(root, owner, repo, branch):
    """gh answers, then `branch` is pushed (never forced): GitHub's answer for the repository. gh.GhError when gh does not answer, CiStop when the push fails."""
    info = gh.api("repos/%s/%s" % (owner, repo), cwd=root)
    got = _git(root, "push", "origin", "refs/heads/%s:refs/heads/%s" % (branch, branch), timeout=PUSH_TIMEOUT_S)
    if got.returncode:
        lost = got.returncode == 124 or bool(_UNREACHABLE.search(got.stderr or "") and not _REFUSED.search(got.stderr or ""))  # 124: `_git`'s time-out
        raise CiStop("the push of %s failed: %s" % (branch, _first_line(got.stderr or got.stdout)), lost=lost)
    return info


def _look(root, owner, repo, number, sha):
    """One look at the pull request and its runs on `sha`. Conflict when GitHub says this head of it conflicts with its base."""
    pr = gh.api("repos/%s/%s/pulls/%d" % (owner, repo, number), cwd=root) or {}
    if pr.get("mergeable") is False and (pr.get("head") or {}).get("sha") == sha:  # right after a push GitHub may still answer for the old head
        raise Conflict(number)
    return _runs(root, owner, repo, "head_sha=%s&event=pull_request" % sha)


def _judge(root, owner, repo, sha, runs, say):
    """`_verdict` once every run is completed, else (None, None)."""
    if not runs or any(r.get("status") != "completed" for r in runs):
        return None, None
    return _verdict(root, owner, repo, sha, runs, say)


def _ready(root, sha, protected):
    """((owner, repo, branch), None) when CI can be asked about `sha` of the checkout's branch, else (None, why not): the checkout is on no branch or on a
    default or production one (`protected`: never pushed), the origin is no GitHub repository, or `CI_WORKFLOW` is not at `sha`."""
    branch = _git(root, "symbolic-ref", "--short", "-q", "HEAD").stdout.strip()
    if not branch:
        return None, "the checkout is on no branch"
    if branch in protected:
        return None, "%s is a default or a production branch: the gate never pushes it" % branch
    found, why = _ci(root, sha)
    return (found + (branch,) if found else None), why


def run(root, sha, cfg, say, timeout, protected):
    """The evidence of the CI run of `sha`, or None when the project has no CI the gate can use (the local gate runs: no branch, a protected
    one, no GitHub origin, no CI file at `sha`). With CI, every other case raises: Conflict for a pull request that conflicts with its base,
    CiStop for the rest (`gh` missing or not answering, a rejected push, a run that ended any way but success or failure, no run within
    `NO_RUN_S`, no result within `timeout`): the checks are never run here in place of CI. `say` receives the progress lines."""
    def no(why):
        say("CI gate not used (%s); running the checks here" % why)
        return None

    def stop(why, lost=False):
        say("CI gate stopped (%s); the checks are not run here, the project has CI" % why)
        raise CiStop(why, lost=lost)

    found, why = _ready(root, sha, protected)
    if not found:
        return no(why)
    owner, repo, branch = found
    poll, patience = env_seconds("APEX_CI_POLL_S", POLL_S), env_seconds("APEX_CI_NO_RUN_S", NO_RUN_S)
    try:
        info = _push(root, owner, repo, branch)
    except gh.GhError as e:
        return stop("%s%s" % (_first_line(str(e)), "" if e.lost else " (install or log in to gh)"), e.lost)
    except CiStop as e:
        return stop(str(e), e.lost)
    say("pushed %s at %s" % (branch, sha[:7]))
    try:
        number = _pull(root, owner, repo, branch, cfg, say, info)
        started = time.monotonic()
        say("waiting for CI on pull request #%d" % number)
        told = False
        while True:
            runs = _look(root, owner, repo, number, sha)
            if runs and not told:  # the run exists: its address, for whoever watches the wait
                told = True
                say("CI run %s" % ", ".join(str(r.get("html_url") or r.get("id")) for r in runs))
            waited = time.monotonic() - started
            ev, why = _judge(root, owner, repo, sha, runs, say)
            if ev or why:
                return ev if ev else stop(why)
            if not runs and waited >= patience:
                return stop("no run of %s for %s in %d s" % (CI_WORKFLOW, sha[:7], patience))
            if waited >= timeout:
                return stop("no result from CI in %d s (project.check_timeout_s)" % timeout)
            time.sleep(poll)
    except gh.GhError as e:
        return stop(_first_line(str(e)), e.lost)


def read(root, sha, say):
    """CI's verdict on `sha`, read and nothing else (`apex verify --pr N`, DTC-408): the evidence dict, green or red as `run` returns it, or None, after one `say` line, when the
    project has no CI at `sha` (the caller runs the local checks). It composes `_ci`, `_runs` and `_verdict` and never `run`: it pushes nothing, opens no pull request
    and waits for nothing. CiStop, after a `say` line, when CI has no answer to give: `gh` does not answer, no run of `CI_WORKFLOW` is finished at `sha` (none, or one still going: push the commit
    and wait, or run `apex verify` again later), or the finished runs ended any way but success or failure. Never the local checks in its place, as in `run`."""
    found, _why = _ci(root, sha)
    if not found:
        say("CI not read (the origin is no GitHub repository, or %s is not at %s); running the checks here" % (CI_WORKFLOW, sha[:7]))
        return None

    def stop(why):
        say("CI not read (%s); the checks are not run here, the project has CI" % why)
        raise CiStop(why)

    owner, repo = found
    try:
        runs = _runs(root, owner, repo, "head_sha=%s&event=pull_request" % sha)
        if not runs:
            return stop("no finished run of %s for %s: push the commit and wait for CI" % (CI_WORKFLOW, sha[:7]))
        if not all(r.get("status") == "completed" for r in runs):
            return stop("a run of %s for %s is still going: run this again when it is finished" % (CI_WORKFLOW, sha[:7]))
        ev, why = _verdict(root, owner, repo, sha, runs, say)
    except gh.GhError as e:
        return stop(_first_line(str(e)))
    return ev if ev else stop(why)


def start(root, sha, cfg, say, protected):
    """CI after a wave (`project.wave_ci`): push the checkout's branch at `sha` (never forced) and find or open its draft pull request, and return at once with
    the pending verdict `{sha, branch, number, since}` (the caller keeps it, in a file: a resume asks again by `sha`), or None, after one `say` line, when CI
    cannot be asked (the cases in which `run` returns None, a gh that does not answer, a push that was rejected): the final gate then is the one that decides.
    The wave's CI never stops the run."""
    found, why = _ready(root, sha, protected)
    if not found:
        say("wave CI not used (%s)" % why)
        return None
    owner, repo, branch = found
    try:
        number = _pull(root, owner, repo, branch, cfg, say, _push(root, owner, repo, branch))
    except (CiStop, gh.GhError) as e:
        say("wave CI not started (%s)" % (e if isinstance(e, CiStop) else _first_line(str(e))))
        return None
    say("pushed %s at %s: CI runs while the next wave starts" % (branch, sha[:7]))
    return {"sha": sha, "branch": branch, "number": number, "since": time.time()}


def look(root, pend, say):
    """One look at the pending verdict of `start`: ("running", None), ("done", the evidence dict, green or red like `run`'s) or ("lost", why): the pull
    request conflicts, a run ended any other way, no run appeared in `NO_RUN_S`, or gh does not answer. A lost verdict is not a failure: the final gate decides."""
    found = gh.origin(root)
    if not found:
        return "lost", "the origin is no GitHub repository"
    owner, repo = found
    sha = pend["sha"]
    try:
        runs = _look(root, owner, repo, pend["number"], sha)
        ev, why = _judge(root, owner, repo, sha, runs, say)
    except Conflict as e:
        return "lost", "pull request #%d conflicts with its base" % e.number
    except gh.GhError as e:
        return "lost", _first_line(str(e))
    if ev or why:
        return ("done", ev) if ev else ("lost", why)
    if not runs and time.time() - pend["since"] >= env_seconds("APEX_CI_NO_RUN_S", NO_RUN_S):
        return "lost", "no run of %s for %s" % (CI_WORKFLOW, sha[:7])
    return "running", None
