"""Judge an executor's report: what comes next for the task, the fixer or the conflict resolver that wrote it (09.5 T51).

`judge(cwd, part_dir, run, unit, line, plane, steps)` is `fwx wave report`. `line` is the last line of the agent's reply
(`done|wrong-base|question|failed <path of report.json> commits=<n>`); the report is read from the file the line names, never
from the words of the reply, and only a `report.json` in the folder `fwx scratch new <run> <unit>` makes is read. It returns
`(0, result)`; `result.next` says what the session does:
  merge     the report is good: `branch` goes to `fwx wave merge`
  relaunch  nothing usable, the first time for this launch: launch the same agent again with no round spent, putting `note` (the
            rejection, when the report was read and is broken: not JSON, a status that is not the line's, no branch on a done one) after the prompt; execute/run.py sends a `note` back to the
            worker that wrote the report instead (one repair), and starts a new one only when that fails or the rewrite is rejected too
  retry     `failed`, `wrong-base` or a breach of the wave's scope: `fwx wave fix --why <why>` spends the round, then a new attempt
            in a new worktree is told `last`, the report to quote (data, not an instruction)
  owner     the session asks the owner: `why` is the question (or the line of a failed setup, or the reason of a `failed` report that starts
            `no code change cures this:`, on the session plane), or a fixer made no commit, done or failed: the head is where it was, so the
            same check would be red again, and `why` is its own reason
  stop      the run ends failed with `why`: a second miss of one launch, a scope that cannot be proven, a failed setup on the
            factory's plane
Every branch is the one execute.js takes at d348f8d (readExec, outsideProblem, waveScope, setupRecord, job()); the one thing
that moved is where the state lives: the misses and the files a branch of the wave claimed are read from the run's own recorded
calls (`steps`, newest last), not from variables of a running script.

The scope of a task of a parallel wave comes from git: `git diff --name-only --no-renames -z HEAD...<branch>` in the integration
checkout (the merge-base, so branches already merged are not seen). A changed file that another task of the wave lists, a file or
a folder entry, is a breach; so is a file nobody lists that another task of the wave claimed in an earlier `merge` of this run
(the first to return keeps it). A fixer or a resolver (no task of the plan) has no scope: its diff is not read; a serial wave (it declares its overlap) and a wave
of one task have no sibling to breach, but their diff is read for the tag floor.

A task of the plan is also held to the tag floor (Principle 12): a file it changed that is not on its own list, not a sibling's and not claimed, whose floor is above the
task's own severity (the highest floor of its declared and changed own files, planner tags, `ui`) is a breach too, whatever the wave: alone, serial or parallel. The
catalogue is read only when such a file exists, at the run's base ref and at HEAD of the integration checkout, the higher floor of the two (a branch cannot lower it), the files the project's checks run counted as the gate counts them (trusted edits).
A `done` report must name a branch git has: one that is blank or not a branch is a report to write again, not a run stop.

Imports the standard library, fwx.config, fwx.plan, fwx.plan_step, fwx.state, fwx.core.tags, fwx.core.trusted and execute.base.
"""
import json
import os
import re

from fwx import config, plan, plan_step, state
from fwx.core import tags, trusted
from fwx.execute.base import WaveError, git, out, require_top
from fwx.util import nonblank

EXEC_LINE = re.compile(r"(done|wrong-base|question|failed) (\S+) commits=(\d+)\Z")
SETUP_FAILED = re.compile(r"\s*worktree setup failed:", re.I)
SETUP_RECORD = os.path.join(".fwx-agent", "worktree-setup-failed.json")
FIXER = re.compile(r"(fix|resolve)(-\d+)?\Z")  # the unit of a fixer or a conflict resolver: no task of the plan
NO_CURE = re.compile(r"\s*no code change cures this:", re.I)
OUTSIDE_KEYS = ("where", "what", "fix", "size", "issue")
WHERE = re.compile(r"\S.*:\d+\Z")
ISSUE = re.compile(r"[A-Z][A-Z0-9]*-\d+\Z")
ITEM_SHAPE = "{where: path:line, what: a sentence, fix: a sentence, size: small|large, issue: %s}"


class Unproven(Exception):
    """The diff of a branch could not be read: its scope is unproven, and the run stops."""


def one_line(v, n):
    return re.sub(r"\s+", " ", str(v)).strip()[:n]


def last_line(v):
    return str(v).strip().split("\n")[-1].strip()


def norm_path(p):
    """A path as git prints it, however an agent wrote it: no `./`, no `a/../`, no trailing slash."""
    out = []
    for seg in str(p).strip().replace("\\", "/").split("/"):
        if seg in ("", "."):
            continue
        if seg == "..":
            if out:
                out.pop()
        else:
            out.append(seg)
    return "/".join(out)


def covers(entry, f):
    """An entry of a task's `files` is a file or a folder: it covers the file itself and everything under it."""
    e = norm_path(entry)
    return e != "" and (f == e or f.startswith(e + "/"))


def item_problem(o, who, linear):
    """What is wrong with one item of an `outside` list, naming the field, or None. `who` is `executor` (it files what it does not fix and
    puts the key in `issue`; with Linear on an item with no key is malformed) or `reviewer` (it files nothing: `issue` is null)."""
    if not isinstance(o, dict):
        return "it is not an object"
    for k in o:
        if k not in OUTSIDE_KEYS and not (k == "issue_error" and who == "executor"):
            return "unknown field `%s`" % k
    for k in OUTSIDE_KEYS:
        if k not in o:
            return "missing field `%s`" % k
    if not (nonblank(o["where"]) and WHERE.match(o["where"])):
        return "`where` is path:line, got %s" % json.dumps(o["where"])
    if not nonblank(o["what"]):
        return "`what` is a sentence, got %s" % json.dumps(o["what"])
    if not nonblank(o["fix"]):
        return "`fix` is a sentence, got %s" % json.dumps(o["fix"])
    if o["size"] not in ("small", "large"):
        return "`size` is small or large, got %s" % json.dumps(o["size"])
    if who == "reviewer":
        return None if o["issue"] is None else "`issue` is null in a review (a reviewer files nothing), got %s" % json.dumps(o["issue"])
    if o["issue"] is not None and not (isinstance(o["issue"], str) and ISSUE.match(o["issue"])):
        return "`issue` is the Linear key you filed it under (like DTC-12) or null, got %s" % json.dumps(o["issue"])
    # `issue_error` is the first line of the error when filing failed (Linear unreachable: the owner works offline at times). A run never fails
    # for that: the item goes the Linear-off way, into the part report. It needs `issue: null` and a sentence.
    if "issue_error" in o and (o["issue"] is not None or not nonblank(o["issue_error"])):
        return "`issue_error` is the first line of the error, with `issue: null`, got %s" % json.dumps(o["issue_error"])
    if o["issue"] is None and linear and "issue_error" not in o:
        return ("Linear is on for this project, so file the item with `fwx linear new --template general` (JSON on stdin) and put its key in `issue`; "
                "if that fails, `issue: null` and `issue_error` with the first line of the error")
    return None


def outside_problem(rep, who, linear):
    """The problem of a report's `outside` ("outside item 2: ..."), or None; absent is none. It names the item, the value that is wrong and the shape wanted. A
    reviewer's report with one is rejected as a whole (its agent is launched again and told why); an executor's is kept (`keep_outside`)."""
    if "outside" not in rep:
        return None
    if not isinstance(rep["outside"], list):
        return "`outside` is a list of items, got %s" % one_line(json.dumps(rep["outside"]), 120)
    for k, o in enumerate(rep["outside"]):
        why = item_problem(o, who, linear)
        if why:
            return "outside item %d: %s (the item is %s; an item is %s)" % (k + 1, why, one_line(json.dumps(o), 160), ITEM_SHAPE % ("null" if who == "reviewer" else "<Linear key>|null"))
    return None


def keep_outside(rep, linear, unit):
    """A done report's `outside` list with each item that has a problem replaced by a record that says so, in the dict shape the part report reads
    (`facts._keyed`, `integrate._kept`): where (the item's own when it reads, else its place in the list), what (the item's own text first, then that it is
    unreadable and why), fix (read it in the report of `unit`), and the Linear key the item already holds, or `issue: null` with `issue_error` when it has none.
    What is wrong in a side note never costs a finished task its merge, and never hides the note from the owner."""
    items = rep["outside"]
    fix = "read the item in the report of task %s and handle it by hand" % unit
    if not isinstance(items, list):
        return [dict(where="outside", what="%s [unreadable: %s]" % (one_line(json.dumps(items), 300), outside_problem(rep, "executor", linear)), fix=fix,
                     issue=None, issue_error="unreadable, so it was not filed")]
    kept = []
    for k, o in enumerate(items, 1):
        why = item_problem(o, "executor", linear)
        if not why:
            kept.append(o)
            continue
        dic = isinstance(o, dict)
        where = o["where"] if dic and isinstance(o.get("where"), str) and WHERE.match(o["where"]) else "outside item %d" % k
        own = o["what"] if dic and isinstance(o.get("what"), str) and o["what"].strip() else o if isinstance(o, str) else json.dumps(o)
        rec = dict(where=where, what="%s [unreadable outside item %d: %s]" % (one_line(own, 300), k, why), fix=fix, issue=None)
        if dic and isinstance(o.get("issue"), str) and ISSUE.match(o["issue"]):
            rec["issue"] = o["issue"]
        else:
            rec["issue_error"] = "unreadable, so it was not filed"
        kept.append(rec)
    return kept


def recorded_file(top, run, unit, echoed):
    """The report.json to read: the one in the worktree `wave run` recorded for the unit's newest attempt (`workers` of state.json, newest last), since the
    path an agent echoes can be relative to its own worktree; with that file gone (the cleanup removed the worktree), the run's kept copy,
    `reports/<unit>[-<attempt>]/report.json`; `echoed` only where the run records no such unit."""
    folder = os.path.join(config.fwx_dir(top), "runs", run)
    try:
        with open(os.path.join(folder, "state.json"), encoding="utf-8") as f:
            w = [w for w in json.load(f)["workers"].values() if w["unit"] == unit][-1]
        worktree = w["worktree"]
        attempt = w.get("attempt") or 1
    except (OSError, ValueError, KeyError, TypeError, IndexError):
        return echoed
    file = os.path.join(worktree, ".fwx-agent", run, unit, "report.json")
    kept = os.path.join(folder, "reports", unit if attempt == 1 else "%s-%d" % (unit, attempt), "report.json")
    return file if os.path.isfile(file) or not os.path.isfile(kept) else kept


def report_tail(run, unit):
    """The path suffix every agent's report.json must end with."""
    return "/.fwx-agent/%s/%s/report.json" % (run, unit)


def match_reply(pattern, path_group, top, line, run, unit):
    """(match, file) when `last_line(line)` matches `pattern` and its echoed path ends with `report_tail(run, unit)` with no `..`; else (None, None)."""
    m = pattern.match(last_line(line))
    if not m:
        return None, None
    raw = m.group(path_group)
    path = raw.replace("\\", "/")
    tail = report_tail(run, unit)
    if not ("/" + path).endswith(tail) or ".." in path.split("/"):
        return None, None
    # Read where the run records no worktree for the unit: never on another machine (a UNC path; on Windows opening one makes an SMB
    # connection that hands out the account's NTLM hash), never root-relative (\..., or /... without drive on Windows), never
    # drive-relative (C:foo), nor, on Windows, on another drive than the checkout.
    drive, rest = os.path.splitdrive(raw)
    if path.startswith("//") or raw.startswith("\\"):
        return None, None
    if re.match(r"^[A-Za-z]:(?![/\\])", raw):
        return None, None
    if os.name == "nt":
        if not drive and raw.startswith("/"):
            return None, None
        if drive and not (rest.startswith("\\") or rest.startswith("/")):
            return None, None
        if drive and os.path.normcase(drive) != os.path.normcase(os.path.splitdrive(os.path.abspath(top))[0]):
            return None, None
    return m, recorded_file(top, run, unit, raw)


def read_report(file, worktree=None):
    """(data, why): `file` as JSON only when its resolved real path stays inside its worktree with no symlink or Windows NTFS directory junction along the
    report path. `why` is None for a missing file or an escape (nothing was read), `not JSON` for a file that was read and is not, and says so for a file that holds JSON `null`
    (data None too)."""
    abs_file = os.path.abspath(file)
    wt = os.path.abspath(worktree) if worktree is not None else os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(abs_file))))
    wt_real = os.path.realpath(wt)
    file_real = os.path.realpath(abs_file)
    try:
        rel = os.path.relpath(abs_file, wt)
        if rel.startswith("..") or os.path.normcase(os.path.commonpath([wt_real, file_real])) != os.path.normcase(wt_real):
            return None, None
        if os.path.normcase(file_real) != os.path.normcase(os.path.normpath(os.path.join(wt_real, rel))):
            return None, None
    except ValueError:  # two drives (Windows), or a NUL in a path: not comparable, so nothing was read
        return None, None
    try:
        with open(file_real, encoding="utf-8") as f:
            data = json.load(f)
    except OSError:
        return None, None
    except ValueError:
        return None, "the report is not JSON"
    return data, None if data is not None else "the report is JSON null"


def read_report_json(file, worktree=None):
    """The JSON `read_report` reads, or None on escape, a missing file or unreadable JSON."""
    return read_report(file, worktree)[0]


def recorded_branch(top, run, unit):
    """The branch the run made for the unit's newest worker (the entry of `worktrees` of its state.json for the worker's worktree), or None."""
    try:
        with open(os.path.join(config.fwx_dir(top), "runs", run, "state.json"), encoding="utf-8") as f:
            st = json.load(f)
        w = [w for w in st["workers"].values() if w["unit"] == unit][-1]
        want = os.path.normcase(os.path.realpath(w["worktree"]))
        return next((x["branch"] for x in st["worktrees"] if os.path.normcase(os.path.realpath(x["path"])) == want and isinstance(x.get("branch"), str)), None)
    except (OSError, ValueError, KeyError, TypeError, IndexError):
        return None


def _branch_problem(top, run, unit, branch):
    """What is wrong with the `branch` of a done report, or None: blank, not text, or no branch git has (naming the branch the run recorded for the worker).
    Unproven when git itself fails."""
    named = recorded_branch(top, run, unit)
    wanted = "`branch` is the name of the branch your commits are on%s, a non-empty string" % (" (the run made yours `%s`)" % named if named else "")
    if not (isinstance(branch, str) and branch.strip()):
        return "%s, got %s" % (wanted, one_line(json.dumps(branch), 60))
    if "\0" in branch:
        return "%s, got %s" % (wanted, one_line(json.dumps(branch), 60))
    r = git(top, "rev-parse", "--verify", "-q", "refs/heads/%s^{commit}" % branch)
    if r.returncode == 1 and not r.stderr.strip():
        return "%s that exists in the repository, got %s and no such branch exists" % (wanted, one_line(json.dumps(branch), 60))
    if r.returncode != 0:
        raise Unproven("the branch %s of %s could not be looked up (%s): its scope is unproven" % (branch, unit, one_line(r.stderr, 120)))
    return None


def _read(top, line, run, unit, linear):
    """(report, worktree, rejection): the report the line names, or None for a miss (nothing was read: no such file, a path that is not the unit's). `rejection` is the
    reason when the report was read but is one to write again (not JSON, `null`, not an object, a `status` that is not the line's, a `done` with no branch git has, a
    `question` with no text), and then the report is None too (Unproven when git cannot look the branch up); the worker that wrote it is told (`run.repair`). A bad `outside` item is not one: it is kept (`keep_outside`)."""
    m, file = match_reply(EXEC_LINE, 2, top, line, run, unit)
    if not m:
        return None, None, None
    rep, why = read_report(file)
    if rep is None:
        return None, None, (why + ": write report.json as one JSON object, as the brief says") if why else None
    if not isinstance(rep, dict):
        return None, None, "report.json holds %s, and it must be one JSON object ({\"status\": ..., \"branch\": ...})" % one_line(json.dumps(rep), 60)
    if rep.get("status") != m.group(1):
        return None, None, ("`status` in report.json is %s, and the last line of your reply says %s: they are the same word (done, wrong-base, question or failed)"
                            % (one_line(json.dumps(rep.get("status")), 60), m.group(1)))
    if m.group(1) == "done":
        why = _branch_problem(top, run, unit, rep.get("branch"))
        if why:
            return None, None, why
    if m.group(1) == "question" and not nonblank(rep.get("question")):
        return None, None, "`question` is the question for the owner, a non-empty string, got %s" % one_line(json.dumps(rep.get("question")), 60)
    if "outside" in rep:
        rep["outside"] = keep_outside(rep, linear, unit)
    return rep, file.replace("\\", "/")[:-len(report_tail(run, unit))], None


def _chain(steps, unit):
    """(misses, rejection) of the launch the unit is in: the `relaunch` results at the end of its recorded calls, and the newest rejection in them."""
    n, rejected = 0, None
    for rec in reversed(steps):
        if rec.get("step") != "report" or (rec.get("args") or {}).get("unit") != unit:
            continue
        res = rec.get("result") or {}
        if res.get("next") != "relaunch" and not (res.get("next") == "stop" and res.get("rejected")):  # a rejection ended in `stop` (a repair rejected again) is a miss of the chain too
            break
        n += 1
        rejected = rejected or res.get("rejected")
    return n, rejected


def _result(next_, **kw):
    r = {"next": next_, "branch": None, "why": "", "note": "", "last": None, "rejected": None, "claimed": [], "outside": []}
    r.update(kw)
    return r


def _miss(steps, unit, rejection):
    """An agent that returns nothing, or without what its brief asks for, is launched once more with no round spent; a second miss is a gap."""
    n, earlier = _chain(steps, unit)
    rejection = rejection or earlier
    if n >= 1:
        why = "executor %s returned a report that was rejected: %s" % (unit, rejection) if rejection else "executor did not return: %s" % unit
        return _result("stop", why=why, rejected=rejection, gap=why)
    note = "\nYour last report was rejected, so write it again: %s." % rejection if rejection else ""
    return _result("relaunch", why=rejection or "the report is missing or is not one", note=note, rejected=rejection)


def _setup_line(worktree, rep):
    """The line of a failed worktree setup, or None. The first source is the record `fwx base` leaves in the worktree (a fact the code wrote);
    the start of the reason is only the second net."""
    rec = None
    try:
        wt_real = os.path.realpath(worktree)
        path = os.path.join(worktree, SETUP_RECORD)
        real = os.path.realpath(path)
        expected = os.path.join(wt_real, SETUP_RECORD)
        if os.path.normcase(real) == os.path.normcase(expected):
            with open(real, encoding="utf-8") as f:
                rec = json.load(f)
    except (OSError, ValueError):
        rec = None
    if isinstance(rec, dict) and nonblank(rec.get("setup_failed")):
        return one_line(rec["setup_failed"], 600)
    return one_line(rep.get("reason"), 600) if SETUP_FAILED.match(str(rep.get("reason"))) else None


def _said(rep, limit=2000):
    """Why an agent did what it did, in its words: its `reason`, else what it assumed, else what it could not run; cut at `limit` characters (None: whole)."""
    said = rep.get("reason") or rep.get("assumptions") or rep.get("could_not_run") or "no reason given"
    return one_line("; ".join(map(str, said)) if isinstance(said, list) else said, limit)


def _plan(part_dir):
    try:
        path = state.phase_paths(plan_step.resolve(part_dir))["plan"]
        return plan.load_plan(path, "plan.md")
    except (plan_step.CannotRun, plan.PlanError, state.StateError) as e:
        raise WaveError("the plan of %s cannot be read, so the scope of a task is unproven: %s" % (part_dir, e))


def _catalogues(top, base):
    """The tag catalogues a floor is read in: the run's base ref (the default branch's merge-base, as `review.parcel` reads) and the integration checkout's HEAD. TagsError
    when one cannot be read."""
    found = []
    for ref in ([base] if base else []) + ["HEAD"]:
        cat = tags.load(top, ref)[0]
        if cat not in found:
            found.append(cat)
    return found


def _severity(catalogues, paths, project, edited=True, **kw):
    """The highest severity of `paths` in any of `catalogues`, as `review.parcel` classifies a change: the project's protected paths count, and with `edited` the files
    the project's checks or worktree setup run (what the gate trusts: area:gate, critical)."""
    recipe = trusted.raw_commands(project.get("checks") or []) or None
    edits = trusted.trusted_edits(paths, recipe, setup=project.get("worktree_setup") or ()) if edited else []
    found = [tags.classify(paths, c, protected=project.get("protected_paths") or [], trusted=edits, **kw)["severity"] for c in catalogues]
    return max(found, key=tags.rank)


def _run_base(top, run):
    try:
        with open(os.path.join(config.fwx_dir(top), "runs", run, "state.json"), encoding="utf-8") as f:
            base = json.load(f)["args"]["base"]
    except (OSError, ValueError, KeyError, TypeError):
        return None
    return base if isinstance(base, str) and base else None


def _own_severity(top, catalogues, task, changed, mine, project):
    """The severity of the task's own files: its declared files (a folder entry standing for the files under it) and the changed files its list covers, with its planner
    tags and `ui`; a trusted file it changed counts too. It is the higher of the base's and HEAD's catalogues, as the floors of the files it is compared with are: a task
    is held to the stricter of the two for what it may not touch, and credited the higher of the two for what it was given, so a catalogue a merged task changed cannot
    make a task that was fine yesterday a breach today."""
    declared = []
    for e in task["files"]:
        n = norm_path(e)
        if n:
            declared.append(n + "/x" if str(e).strip().endswith(("/", "\\")) or os.path.isdir(os.path.join(top, n)) else n)
    own = [f for f in changed if any(covers(e, f) for e in mine)]
    kw = dict(tags=task.get("tags") or [], ui=bool(task.get("ui")))
    found = [_severity(catalogues, declared + own or ["x"], project, edited=False, **kw)]
    if own:
        found.append(_severity(catalogues, own, project, **kw))
    return max(found, key=tags.rank)


def _scope(top, run, part_dir, unit, branch, steps, project):
    """(breach text or None, claimed files): the files the branch changed against the scope of the task `unit`: the files of a task beside it in a parallel wave, a file
    that wave already claimed, and a file outside the task's own list whose tag floor is above the task's own severity (the catalogue at the run's base and at HEAD, so a
    branch cannot lower it; read only when such a file exists). Raises Unproven when the diff or the catalogue cannot be read, which stops the run: an unproven scope is
    not a pass."""
    data = _plan(part_dir)
    tasks = data["tasks"]
    task = next((t for t in tasks if t["id"] == unit), None)
    if task is None:
        return None, []
    wave = [t for t in tasks if t["wave"] == task["wave"]]
    parallel = not any(c["wave"] == task["wave"] for c in plan._clashes("plan.md", data)) and len(wave) >= 2
    r = git(top, "diff", "--name-only", "--no-renames", "-z", "HEAD..." + branch, "--")
    if r.returncode != 0:
        raise Unproven("the files that %s changed could not be read from its branch %s: its scope is unproven" % (unit, branch))
    changed = sorted({norm_path(p) for p in r.stdout.split("\0") if norm_path(p)})
    ids = {t["id"] for t in wave}
    claimed = {}
    for rec in steps if parallel else ():
        res = rec.get("result") or {}
        other = (rec.get("args") or {}).get("unit")
        if rec.get("step") == "report" and res.get("next") == "merge" and other in ids:
            for f in res.get("claimed") or []:
                claimed.setdefault(f, other)
    mine = [norm_path(f) for f in task["files"]]
    problems, unchecked = [], []
    for f in changed:
        owner = next((o for o in wave if o["id"] != unit and any(covers(e, f) for e in o["files"])), None) if parallel else None
        if owner:
            problems.append("%s is a file of task %s, which runs beside you: keep to your own files and report that defect in `outside` with its fix, unfixed" % (f, owner["id"]))
        elif any(covers(e, f) for e in mine):
            continue
        elif f in claimed and claimed[f] != unit:
            problems.append("%s was already changed by task %s in this wave, which is kept: drop your change to it and report that defect in `outside` with its fix, unfixed" % (f, claimed[f]))
        else:
            unchecked.append(f)
    if unchecked:
        try:
            catalogues = _catalogues(top, _run_base(top, run))
            own = _own_severity(top, catalogues, task, changed, mine, project)
            floors = {f: _severity(catalogues, [f], project) for f in unchecked}
        except tags.TagsError as e:  # a catalogue that cannot be read, or a planner tag one of them lacks (renamed at HEAD by a merged task)
            raise Unproven("the tag catalogue could not be read, so the scope of %s is unproven: %s" % (unit, e))
        for f in unchecked:
            if tags.rank(floors[f]) > tags.rank(own):
                problems.append("tag floor: %s is %s, above your task's own %s: drop your change to it and report that defect in `outside` with its fix, unfixed" % (f, floors[f], own))
    if problems:
        return "; ".join(problems), []
    return None, [f for f in changed if not any(covers(e, f) for e in mine)] if parallel else []


def judge(cwd, part_dir, run, unit, line, plane, steps):
    """(exit code, result) of the report an executor named in `line`; see the module's text. `steps` are the run's recorded calls, oldest first."""
    top = require_top(cwd)
    project = config.load(top)["project"]
    linear = bool(project.get("linear_project"))  # an unfixed `outside` item needs its key only where there is a Linear project
    try:
        rep, worktree, rejection = _read(top, line, run, unit, linear)
    except Unproven as e:
        return 0, _result("stop", why=str(e))
    if rep is None:
        return 0, _miss(steps, unit, rejection)
    status = rep["status"]
    claimed = []
    if status == "done":
        # What the branch changed is read from git, not from the report: a breach of the wave's scope is a failed attempt.
        try:
            breach, claimed = _scope(top, run, part_dir, unit, rep["branch"], steps, project)
        except Unproven as e:
            return 0, _result("stop", why=str(e))
        if breach:
            rep, status = {"status": "failed", "reason": "scope breach: " + breach}, "failed"
    # The head would not move: no gate of the same commit again and no other fixer.
    branch = rep["branch"] if status == "done" else recorded_branch(top, run, unit)
    idle = FIXER.match(unit) and status in ("done", "failed") and not out(top, "rev-list", "-1", "refs/heads/%s" % branch, "--not", "HEAD")
    if status == "done" and not idle:
        # `wave merge` reads in `reason` which findings the fixer refused, so its assumptions do not stand in for it and no id is cut off
        return 0, _result("merge", branch=rep["branch"], claimed=claimed, outside=rep.get("outside") or [], reason=_said({"reason": rep.get("reason")}, None))
    if status == "question":
        return 0, _result("owner", why=rep["question"])
    # A setup that failed (exit 43 of `fwx base`) fails the same way in every new worktree: it ends the job with its own line,
    # takes no round and launches no new attempt.
    if status == "failed":
        setup = _setup_line(worktree, rep)
        if setup:
            return 0, _result("owner" if plane == "session" else "stop", why=setup)
    if idle:
        return 0, _result("owner", why="%s %s with no commit: %s" % (unit, status, _said(rep)), last=rep)
    if status == "failed":
        # A failure no code change cures (an owner's step, a thing outside the worktree) is the same: a new attempt would meet it again, so no round is spent.
        if NO_CURE.match(str(rep.get("reason"))):
            return 0, _result("owner" if plane == "session" else "stop", why=one_line("%s failed: %s" % (unit, rep["reason"]), 600))
    why = one_line("%s %s: %s" % (unit, status, rep.get("reason") or "no reason given"), 400)
    return 0, _result("retry", why=why, last=rep)
