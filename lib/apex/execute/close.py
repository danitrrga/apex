"""`apex wave close --phase DIR [--pr N] [--reuse] [--no-arm]`: the close of a phase (12.4 T4): one review record at the PR's head that the review gate accepts.

Every part's review was judged over its own diff, so the records of the parts alone cannot show that a reviewer read every file of the phase
(core.record: `reviewer 1 (...) did not read <a file of the other part>`). The close computes the parcel of the whole phase (core.tags over the default branch's
merge-base to HEAD, with the tasks' tags and `ui` of the phase plan and its subparts), and asks for the seats that parcel owes (review.seats):
  - low, when neither the plan nor the post-mortem asks for the security review: no record is owed, only the labels and the `Parcel:` line;
  - a closing review of this phase that already ended `done` at the head (finished by `apex wave run --resume`, or a close whose post failed): it stands, with no
    second pass (`reuse`): the record is built from the run's own files (the seats' last workers, what each read, the findings with their verdicts) and checked as the
    gate checks it;
  - else a closing review: a run of its own (`args.from == "close"`, run.py `close_review`) starts FRESH workers through orca.start for the seats over
    base..HEAD, then fixes any findings, runs the gate and re-checks over the fix diff (bounded by the close run's own rounds; rounds exhausted
    ends it needs-owner).
The record is written to `<phase>/research/close-record.json`, checked by core.record, and posted with `apex tags record --post --pr N`, the PR
labelled by `apex tags label` (a severity is only raised). With no GitHub origin, or no --pr, the post and the labels are SKIP lines and the record stays in
the phase folder. `--reuse` starts nobody: with no finished review to reuse the close ends 1. `--no-arm` leaves the automatic merge out. Prints `Parcel: <severity> [<tags>]: <why>` first: the line that goes to the top of the PR body.

`close(cwd, phase_dir, pr, say, emit, orchestrator=None, reuse=False, no_arm=False)` is the exit code (the closing run steers `orchestrator`, as `wave run --orchestrator` does), each line given to `emit` as it is known (the `Parcel:` line is the first, before the closing review's own progress lines): 0 done, 1 the record does not pass (or the closing review failed), 3 needs-owner;
WaveError for what stops it before anything is written. Imports the standard library, apex.config, apex.plan_step, apex.core and
execute.base, integrate, orca, prepare, review and run.
"""
import json
import os
import posixpath
import re
import subprocess
import sys

from apex import config, plan_step
from apex.core import gh, record, tags, verify
from apex.execute import integrate, orca, prepare, review, run as run_mod
from apex.execute.base import WaveError, out, require_top

RECORD_FILE = os.path.join("research", "close-record.json")
WITHHELD = "not fixed: its text is withheld here and kept in the run's files"
FIXED = "fixed on this branch: its text is withheld here and kept in the run's files"
UNIT = re.compile(r"r\d+(-review|-sec|-recheck)?\Z")
STATUS = {0: "done", 1: "failed", 3: "needs-owner"}
TITLE = {0: "%s is reviewed", 1: "the review of %s failed", 3: "the review of %s needs you"}  # of the end mail
SEATS = {"": "reviewer", "-review": "council", "-sec": "security-reviewer", "-recheck": "reviewer"}


def _merge_base(top, cfg, head):
    for name in sorted(verify.default_names(top, cfg), key=lambda n: (n != cfg["project"].get("default_branch"), n)):
        for ref in ("refs/remotes/origin/" + name, "refs/heads/" + name):
            mb = out(top, "merge-base", head, ref)
            if mb:
                return mb
    raise WaveError("no default branch to compare %s with: set project.default_branch in the configuration" % head[:8])


def _files(top, base, head):
    """The files base...head changes, both names of a rename: what each reviewer of the record must have read."""
    try:
        return tags.changed(top, base, head)
    except tags.TagsError as e:
        raise WaveError(str(e))


def _concluded(steps, i):
    """Whether a `findings` step after index `i` reached an end (`done` or `fix`): a pass that was asked for and never concluded is no re-check."""
    return any(r.get("step") == "findings" and (r.get("result") or {}).get("next") in ("done", "fix") for r in steps[i + 1:])


def _landed(steps, at, ident):
    """Whether the fix of finding `ident` (routed by the `findings` step at index `at`) landed: a later final merge that was ok and named it (or a follow-up repair
    final merge after the branch with `ident` cleared `findings_check` and hit a red check or conflict), and a review pass after that merge whose findings were concluded."""
    carried = set()
    for j in range(at + 1, len(steps)):
        r = steps[j]
        step = r.get("step")
        if step == "review":
            carried.clear()
        elif step == "integrate":
            args, res = r.get("args") or {}, r.get("result") or {}
            ids = set(args.get("findings") or [])
            bad = (res.get("findings_check") or {}).get("ok") is False or bool(res.get("locked"))
            if res.get("ok") is True:
                landed = ids | carried
                carried.clear()
                if args.get("final") and ident in landed:
                    nxt = [k for k in range(j + 1, len(steps)) if steps[k].get("step") == "review"]
                    return bool(nxt) and _concluded(steps, nxt[0])
            elif ids and not bad:
                carried |= ids
    return False


def _inside(path, roots):
    """The path in the repository, with forward slashes, of a file a reviewer says it read, absolute in one of the working trees `roots` or already relative;
    None for any other: it is no file of the change, so it never counts as one that was read."""
    def plain(p):
        return posixpath.normpath(re.sub(r"\A/([A-Za-z])(?=/|\Z)", r"\1:", str(p).strip().replace("\\", "/")))  # Git Bash writes `C:/x` as `/c/x`
    p = plain(path)
    if not re.match(r"/|\w+:/|(~|\.\.?)(/|\Z)", p):
        return p
    fold = str.lower if p[1:2] == ":" else str  # only a drive path ignores case
    for root in sorted((plain(r) + "/" for r in roots), key=len, reverse=True):  # a worktree may lie inside the checkout
        if fold(p[:len(root)]) == fold(root):
            return p[len(root):]
    return None


def record_of_run(top, st, head, parcel):
    """The review record the run `st` (its state.json) supports at `head`, or None when it holds no review. The seats are the units `rN`, `rN-review`,
    `rN-sec` and `rN-recheck`: each unit's LAST worker is the entry (its dispatch is the session) and the model is the one that worker was STARTED with (the run's record of the start, so a
    relaunched or fallen-back seat is named as it ran); `looked_at` is strictly what that worker reported reading, as paths in the repository (`_inside`), `read_at` is the pass's `to`
    commit, and fix-diff passes (`rN-recheck`, re-seated `rN-sec`) carry `recheck: true`. Findings are the rows of every pass (the last row of an id wins); a finding routed `fix` is `fixed:`
    only when its fix landed, a later pass concluded (a fixed blocker is then re-checked at the head) and did not raise the rest of it again; one its fixer refused is `dismiss` once the re-check judged it; otherwise a blocker stays open. The record is posted as a PR comment and any seat can
    raise a security weakness, so it holds no finding's text and no reason, which stay in the run's own files: a fixed one says FIXED, any other WITHHELD. When the council runs on Claude,
    by the run's fallback or by configuration, `fallback` says so in a fixed sentence, never with the run's own reason, which can quote a worker (core.record: Opus and Sonnet then stand for the two families)."""
    steps = run_mod.steps(top, st["run"])
    reviews = [r for r in steps if r.get("step") == "review"]
    if not reviews:
        return None
    models = st["args"]["models"]
    fall = st.get("fallback")
    reads = {(r.get("result") or {}).get("pass"): (r.get("result") or {}).get("to") for r in reviews}
    recheck_units = {row["unit"] for r in reviews for row in (r.get("result") or {}).get("reviewers") or [] if row.get("recheck")}
    workers = {}
    for w in sorted(st.get("workers", {}).values(), key=lambda w: w.get("started") or 0):
        if UNIT.match(w.get("unit") or ""):
            workers[w["unit"]] = w  # the last worker of a unit is its reviewer: a relaunched seat is named as it ran
    trees = [top, st["args"].get("checkout")] + [w.get("path") for w in st.get("worktrees") or []] + [w.get("worktree") for w in workers.values()]
    trees = [t for t in trees if t]  # a worktree Orca has not answered for has no path
    looked = {}
    for r in steps:
        if r.get("step") == "findings":
            for unit, files in ((r.get("result") or {}).get("looked_at") or {}).items():
                looked.setdefault(unit, set()).update(p for p in (_inside(f, trees) for f in files) if p)
    revs, council_on_claude = [], None
    suffixes = list(SEATS)
    for unit, last in sorted(workers.items(), key=lambda kv: (int(kv[0].split("-")[0][1:]), suffixes.index(UNIT.match(kv[0]).group(1) or ""))):
        tag, suffix = unit.split("-")[0], UNIT.match(unit).group(1) or ""
        seat = SEATS[suffix]
        model = last["model"]
        if seat == "council" and record.family(model) == "claude":
            council_on_claude = "the council seat runs on Claude (agents.council): Opus and Sonnet stand for the two model families"
            if fall:
                named = ", ".join(x for x in ((st["args"].get("agents") or {}).get("council"), models.get("council")) if x)
                council_on_claude = "the council seat%s could not run: Opus and Sonnet stand for the two model families; the details are kept in the run's files" % (" (%s)" % named if named else "")
        seen = set(looked.get(unit, set()))
        entry = {"model": model, "session": last.get("dispatch") or "%s/%s" % (st["run"], last["unit"]),
                 "lens": "security" if seat == "security-reviewer" else "general", "looked_at": sorted(seen)}
        if reads.get(tag):
            entry["read_at"] = reads[tag]
        is_recheck = unit in recheck_units or suffix == "-recheck" or (
            suffix == "-sec" and any(u.endswith("-sec") and int(u.split("-")[0][1:]) < int(tag[1:]) for u in workers))
        if is_recheck:
            entry["recheck"] = True
        revs.append(entry)
    rows = {}
    for i, r in enumerate(steps):
        if r.get("step") == "findings":
            for row in (r.get("result") or {}).get("record") or []:
                rows[row["id"]] = dict(row, at=i)
    refused = {i for r in steps if r.get("step") == "integrate" for c in [(r.get("result") or {}).get("findings_check") or {}] if c.get("ok") for i in c.get("open") or []}
    findings = []
    for row in rows.values():
        at = row.pop("at")
        landed = row["disposition"] == "fix" and _landed(steps, at, row["id"])
        again = next((i for i in rows if i.endswith("-" + row["id"])), None)  # what the re-check still holds of it is a row of its own
        if not landed:
            row["why"] = WITHHELD
        elif row["id"] in refused:  # the re-check judged the fixer's reason
            row.update(disposition="dismiss", why="%s; %s" % (WITHHELD, "raised again as %s" % again if again else "the re-check did not raise it again"))
        else:
            row["why"] = "%s; raised again as %s" % (WITHHELD, again) if again else FIXED
            if row["severity"] == "blocker":
                row["rechecked_at"] = head
        findings.append(row)
    rec = {"version": 1, "head": head, "severity": parcel["severity"],
           "author": {"model": models["fixer"], "session": "run:%s" % st["run"]}, "reviewers": revs, "findings": findings}
    if council_on_claude:
        rec["fallback"] = council_on_claude
    return rec


def _reuse(top, phase, base, head, parcel, files, asked):
    """A record from a closing review of `phase` (`args.from == "close"`, say one finished by `apex wave run --resume`) that ended `done`, one of whose reviews began at `base` (the first one's start is older when the default branch came in after it),
    whose last review covers `head` and whose last findings concluded `done`, which seated every seat the phase owes (`asked`: review.security_asked), when it passes the gate's rules: (record, run id), else None. A run that failed or
    stopped is never reused: its findings were not all fixed. A part's own run reviews nothing (it ends at its gate), so it has no review to reuse."""
    for st in reversed(run_mod.all_states(top)):
        args = st.get("args") or {}
        if os.path.realpath(args.get("part_dir") or "") != os.path.realpath(phase) or args.get("from") != "close" or st.get("state") != "done":
            continue
        steps = run_mod.steps(top, st["run"])
        reviews = [r for r in steps if r.get("step") == "review"]
        done = [r for r in steps if r.get("step") == "findings"]
        if not reviews or base not in [r.get("result", {}).get("from") for r in reviews] or reviews[-1].get("result", {}).get("to") != head or not done or (done[-1].get("result") or {}).get("next") != "done":
            continue
        if set(review.seats(parcel["severity"], bool(asked))) - {s for r in reviews for s in (r.get("result") or {}).get("seats") or []}:
            continue
        rec = record_of_run(top, st, head, parcel)
        if rec and not record.record_problems(rec, parcel["severity"], head, files):
            return rec, st["run"]
    return None


def _branch(top):
    branch = out(top, "symbolic-ref", "--short", "-q", "HEAD")
    if not branch:
        raise WaveError("the checkout %s is on no branch (detached HEAD): the closing review runs on the phase branch" % top)
    return branch


def _review_args(top, cfg, phase, data, base, branch):
    """The args of the closing review of `phase` over base..HEAD of `branch`; `run` is None until the caller claims its number."""
    size, tasks = data["size"]["tag"], data["tasks"]
    return {
        "run": None, "cap": config.cap(cfg, "executor"), "part_dir": phase,
        "checkout": top, "branch": branch, "base": base,
        "models": {"executor": {}, "fixer": config.model(cfg, "executor", size),
                   "reviewer": prepare._apart(cfg, "reviewer", size, tasks), "council": config.model(cfg, "council", size),
                   "review_verifier": config.model(cfg, "review-verifier", "small"), "security_reviewer": prepare._apart(cfg, "security-reviewer", size, tasks)},
        "agents": {r: config.agent(cfg, r) for r in ("executor", "reviewer", "council", "review-verifier", "security-reviewer")},
        "waves": [], "done": [], "fix": None, "from": "close",
    }


def new_args(cwd, part_dir, branch):
    """`wave new --from close`: what the close would hand its own review run now, with its run folder made."""
    prepare.need_orca()
    top = require_top(cwd)
    cfg = config.load(top)
    try:
        phase = str(plan_step.resolve(part_dir))
    except plan_step.CannotRun as e:
        raise WaveError(str(e))
    on = _branch(top)
    if on != branch:
        raise WaveError("the checkout %s is on %s, not on %s" % (top, on, branch))
    head = out(top, "rev-parse", "HEAD")
    data, _ = integrate.whole_plan(phase)
    args = _review_args(top, cfg, phase, data, _merge_base(top, cfg, head), branch)
    args["run"] = prepare._run_id(top, phase, head, "-close")
    return args


def _fresh(top, cfg, phase, data, base, head, say, orchestrator=None):
    """The closing review: a run of its own, driven to its end. (status, line, state of the run)."""
    branch = _branch(top)
    prepare.need_orca()
    args = _review_args(top, cfg, phase, data, base, branch)
    lock = run_mod.lock_branch(top, branch)  # the run lock `wave run` takes, held until this returns
    try:
        for st in run_mod.all_states(top, phase):  # under the branch lock, an `active` close run of the phase is a paused or a cut one: a second one pays its review again
            theirs = (st.get("args") or {}).get("checkout") or ""
            if (run_mod.resumable(st) and (st.get("args") or {}).get("from") == "close" and st.get("branch") == branch and os.path.isdir(theirs)
                    and os.path.realpath(config.repo_checkout(theirs)) == os.path.realpath(config.repo_checkout(top))):  # as `--resume` compares them
                raise WaveError("closing run %s is paused or was cut: `apex wave run --resume %s` carries it on (`apex wave remove --run %s` drops it)" % ((st["run"],) * 3))
        args["run"] = run = prepare._run_id(top, phase, head, "-close")  # after the refusal, which takes no number
        status, line, kept = run_mod.drive(args, top, {"orchestrator": orchestrator}, None)
    finally:
        lock.close()
    for k in kept:
        say("kept %s: %s" % (k["worktree"], k["why"]))
    return status, line, run_mod.load_state(top, run)


def _apex(top, *words):
    r = subprocess.run([sys.executable, run_mod.APEX] + list(words), cwd=top, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return r.returncode, (r.stdout + r.stderr).strip()


def last_line(phase_dir, code, lines):
    """The close's last line, which the chat reads: `close <phase> <done|failed|needs-owner>: <the step lines joined by "; ">`."""
    return "close %s %s: %s" % (os.path.basename(os.path.normpath(phase_dir)), STATUS[code], "; ".join(lines))


def close(cwd, phase_dir, pr, say, emit, orchestrator=None, reuse=False, no_arm=False):
    """The exit code: the module's text. With an orchestrator, the one end mail (`<nr> is reviewed`, or `the review of <nr> failed` or `needs you`: run.py `short_name`; the last line as its body) goes from the close's own
    terminal after the last step; the closing run sends none of its own."""
    lines = []

    def keep(line):
        lines.append(line)
        emit(line)
    code = _close(cwd, phase_dir, pr, say, keep, orchestrator, reuse, no_arm)
    if orchestrator and code in (0, 1, 3):
        term = orca.own_terminal()
        if term is None:
            say("no live Orca terminal of its own: the end mail to %s was not sent" % orchestrator)
        else:
            top = require_top(cwd)
            body = os.path.join(config.apex_dir(top), "close-end-mail.md")
            try:
                os.makedirs(os.path.dirname(body), exist_ok=True)
                with open(body, "w", encoding="utf-8", newline="\n") as f:
                    f.write(last_line(phase_dir, code, lines) + "\n")
                orca.send_status(term, orchestrator, TITLE[code] % run_mod.short_name(phase_dir), body, retry=False)
            except (orca.OrcaError, OSError) as e:
                say("the end mail to %s was not sent: %s" % (orchestrator, e))
    return code


def _close(cwd, phase_dir, pr, say, emit, orchestrator, reuse, no_arm):
    top = require_top(cwd)
    cfg = config.load(top)
    try:
        phase = plan_step.resolve(phase_dir)
    except plan_step.CannotRun as e:
        raise WaveError(str(e))
    head = out(top, "rev-parse", "HEAD")
    base = _merge_base(top, cfg, head)
    data, subplans = integrate.whole_plan(str(phase))
    parcel = review.parcel(top, data, cfg, base, head)
    emit("Parcel: " + tags.line(parcel))
    files = _files(top, base, head)
    rec, how = None, None
    asked = review.security_asked(str(phase), data, subplans, cfg)
    if parcel["severity"] == "low" and not asked:
        emit("record: not owed (a low parcel needs no review)")
    else:
        shut = _reuse(top, phase, base, head, parcel, files, asked)
        if shut:
            rec, how = shut[0], "reused the closing review of run %s (it covered %s)" % (shut[1], head[:8])
        elif reuse:
            emit("closing review: no finished review of %s to reuse" % head[:8])
            return 1
        else:
            status, line, st = _fresh(top, cfg, phase, data, base, head, say, orchestrator)
            if status != "done" or not st:
                emit("closing review: %s" % line)
                return 3 if status == "needs-owner" else 1
            head = out(top, "rev-parse", "HEAD")  # the closing run's fixes moved the branch: the record is for the head they made
            base = _merge_base(top, cfg, head)
            files = _files(top, base, head)
            moved = review.parcel(top, data, cfg, base, head)
            if moved != parcel:
                parcel = moved
                emit("Parcel: " + tags.line(parcel))
            rec, how = record_of_run(top, st, head, parcel), "closing review run %s: fresh seats over %s..%s" % (st["run"], base[:8], head[:8])
            if rec is None:
                emit("closing review: run %s recorded no review pass" % st["run"])
                return 1
        emit("record: " + how)
        problems = record.record_problems(rec, parcel["severity"], head, files)
        path = os.path.join(phase, RECORD_FILE)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            json.dump(rec, f, indent=2, sort_keys=True)
            f.write("\n")
        if problems:
            emit("record: %s (written to %s)" % (problems[0], path))
            return 1
        emit("record: valid, written to %s" % path)
    github = gh.is_github(top)
    if not github:
        emit("post: SKIP (origin is not GitHub): the record stays in %s" % os.path.join(phase, RECORD_FILE))
        emit("labels: SKIP (origin is not GitHub)")
        return 0
    if not pr:
        emit("post: SKIP (no --pr)")
        emit("labels: SKIP (no --pr)")
        return 0
    common = ["--base", base, "--phase", phase]
    rc, text = _apex(top, "tags", "label", "--pr", str(pr), *common)
    for x in text.splitlines():
        emit("labels: " + x)
    labels_failed = bool(rc)
    code = 1 if rc else 0
    branch = out(top, "symbolic-ref", "--short", "-q", "HEAD")
    pushed = out(top, "rev-parse", "--verify", "--quiet", "refs/remotes/origin/" + branch) if branch else None
    if rec is not None and pushed != rec["head"]:
        emit("post: SKIP (origin/%s is not at %s: push the branch, then run the close again)" % (branch or "HEAD", rec["head"]))
        return 1  # a close that did not post is not done: exit 0 would let the orchestrator move on with the gate pending
    elif rec is not None:
        rc, text = _apex(top, "tags", "record", "--post", "--pr", str(pr), *common, os.path.join(phase, RECORD_FILE))
        emit("post: " + (text.splitlines() or [""])[-1])
        code = code or (1 if rc else 0)  # any failure, `NOT RUN, NOT ARMED` (exit 2) included: a close that did not post is not done
    if labels_failed:  # the labels can raise a PR to owner-merges and the arm reads them from GitHub: without them it would compute low
        emit("merge: SKIP (labels failed; not arming without the PR's labels)")
        return code
    if no_arm:
        emit("merge: SKIP (--no-arm)")
        return code
    rc, text = _apex(top, "tags", "arm", "--pr", str(pr))
    for x in text.splitlines():
        emit("merge: " + x)
    return code or (1 if rc not in (0, 1, 77) else 0)  # 1 (SKIP, owner merges, an untrusted gate) and 77 (NOT RUN) are not a failure; 2 (gh failed) is
