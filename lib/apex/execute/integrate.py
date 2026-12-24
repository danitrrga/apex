"""The only path that writes the phase branch, and the one place that spends a round (3.4 U3; shapes in C.2 of the plan).

Only this module runs `git merge` and `git revert`; nothing in lib/apex/ runs `git rebase` or `git reset --hard`, and the only `git push`
(never forced) is core/ci_gate.py's (tests/test_single_writer.py reads the code to check it). No function here writes a `stage` row, and only `fix_round` writes a
round.

`integrate(cwd, ...)` merges the branches of a wave into the branch the checkout `cwd` is on, with `--no-ff`, in the order
given. It refuses (exit 2, nothing merged) a checkout with uncommitted changes, a branch whose worktree holds a live agent
(`cleanup.lock_state`: the pid lives and its start time is the lock's; a dead agent's lock does not stop it), and, with
`findings`, a set of branches in which no finding has a commit, or a commit carries two findings (a finding with no commit that its fixer's reason names stays open: `_findings_check`). A branch already merged for this run and deleted (a resume) counts as merged and is not merged again. At the first conflict
it aborts that merge and stops (the earlier ones stay). Then it runs the project's `worktree_setup` again in the checkout (a no-op unless a merge changed a dependency file; a failure
stops here with `setup` in the result and exit 1) and then `project.checks_quick`, removes the
worktrees of the branches it merged (only unlocked, clean ones: a stale lock is `cleanup`'s), and, with `final` and everything
green, runs the gate (`core.verify` with `ci=True`: GitHub CI; the project's checks here only when the project has no CI; a conflicting pull request gets the default branch merged in, any other CI failure to answer is exit 2, `owner`) and reports the protected paths of
`<base>..HEAD`, `base` being the sha in the run id. It reports; it spends no round. With `final` and no branch nothing is merged: it is the gate on the head as it
is (the re-entry of `prepare --from gate`).

The result also says what follows (`next_step`): `next` is wave, review, resolve, fix or
owner, `why` the text for `apex wave fix --why`, and `brief` for resolve and fix the path of the brief written for that agent
(execute/brief.py `resolver_facts`, `fixer_facts`), whose BASE is the head the merge left. A brief that cannot be written (no plan, a missing
context file) makes the next step `owner` and says why. The session spends the round with `fix_round` before it launches either agent.

`project.checks_quick` commands get `{base}` replaced by the commit origin holds of the phase branch, else the merge-base with the default branch, else the head before this merge (`scan_base`, `_quick`: a plain substitution in the command text, the same in every shell). `wave_fix_brief(...)` writes the brief of the fixer of a red wave CI (`project.wave_ci`, execute/run.py), scoped to the files of that wave's tasks.

`fix_round(cwd, part_dir, why)` decides whether a failure may be fixed and spends the round for it. A failure is
allowed only when fewer than `rounds` were spent before it: the third round is fixed, only the failure after it ends the job.

`revert(cwd, part_dir, finding_ids)` reverts the commits of each finding (one or more), the newest first, and then runs the setup again like `integrate`
(`setup` in the result on a failure). `summary(...)` says whether the gate
of the run passes, and carries what the part report reads, from the run's own recorded calls (`_kept`; 09.5 T54): `findings` ({reported, fix, consider, note, dismissed, fixed: [{id, commit, severity}], outside}: the passes `wave findings` ended,
and the commits of the `Apex-Finding` trailers of the findings a `wave merge --findings` merged), `criteria`, `outside` (the items of every
report that was read, merged or not), `tried` (one line per round spent), `gaps` and `protected`. Imports the standard library, apex.state, apex.config, apex.plan, apex.plan_form, apex.plan_step, apex.core and execute.base, brief, cleanup and worktree_setup.
"""
import json
import os
import re

from apex import config, plan, plan_form, plan_step, state
from apex.core import ci_gate, evidence, globs, rounds, verify
from apex.execute import brief, cleanup, worktree_setup
from apex.execute.base import WaveError, git, linked, out, require_top


def _top(cwd):
    return os.path.realpath(require_top(cwd))


def _branch(top):
    on = out(top, "symbolic-ref", "--short", "-q", "HEAD")
    if on is None:
        raise WaveError("the checkout %s is on no branch (detached HEAD): the integration checkout is on the phase branch" % top)
    return on


def _clean(top):
    try:
        if verify.is_dirty(top):
            raise WaveError("the integration checkout %s has uncommitted changes: commit or stash them first" % top)
    except state.StateError as e:
        raise WaveError(str(e))


def _commits(top, *rev):
    """[(sha, [finding ids], [runs])] of the non-merge commits of a git revision range, newest first: the values of their
    `Apex-Finding` and `Apex-Run` trailers."""
    r = git(top, "log", *rev, "--no-merges",
            "--format=%H%x1f%(trailers:key=Apex-Finding,valueonly,unfold)%x1f%(trailers:key=Apex-Run,valueonly,unfold)%x1e")
    if r.returncode:
        raise WaveError("git log %s failed: %s" % (" ".join(rev), r.stderr.strip()))
    rows = []
    for rec in r.stdout.split("\x1e"):
        rec = rec.strip("\n")
        if not rec:
            continue
        sha, _, rest = rec.partition("\x1f")
        ids, _, runs = rest.partition("\x1f")
        rows.append((sha.strip(), [i.strip() for i in ids.splitlines() if i.strip()], [x.strip() for x in runs.splitlines() if x.strip()]))
    return rows


def named(ident, text):
    """Whether `text` holds the id as a whole word: `r1-F1` is not in `r1-F10` nor in `r2-r1-F1`."""
    return re.search(r"(?<![\w.-])%s(?!\.?[\w-])" % re.escape(ident), text) is not None


def _findings_check(top, phase, branches, wanted, why, merged=None):
    """{ok, problems, open, why}: no commit for two findings, and at least one finding with a commit. `open` are the findings no commit carries and `why`, the fixer's reason,
    names (one it does not name is a problem: its trailer was forgotten or mistyped): they do not hold the others back, the re-check of a close judges them and a part's `--fix` run ends naming them. A finding fixed in two commits is sound; `revert` takes them all. `merged` ({branch: merge commit}) names the branches a resumed merge found already merged
    and deleted: their commits are the ones that merge brought, `M^2 --not M^1`."""
    merged = merged or {}
    seen = {}
    for b in branches:
        rev = (merged[b] + "^2", "--not", merged[b] + "^1") if b in merged else ("refs/heads/" + b, "--not", phase)
        for sha, found, runs in _commits(top, *rev):
            seen[sha] = (found, runs)
    problems = []
    for sha, (found, runs) in seen.items():
        ids = sorted(set(found))
        if len(ids) > 1:
            problems.append("commit %s carries %s: one commit per finding" % (sha[:8], " and ".join(ids)))
        if ids and not runs:  # `revert` and the part report find a finding's commit by its run
            problems.append("commit %s carries Apex-Finding: %s and no Apex-Run" % (sha[:8], ids[0]))
    bare = [i for i in wanted if not any(i in found for found, _runs in seen.values())]
    left = [i for i in bare if named(i, why)]
    problems += ["%s: no commit carries Apex-Finding: %s" % (i, i) for i in bare if i not in left]
    return {"ok": not problems and len(left) < len(wanted), "problems": problems, "open": left, "why": why}


def _merged_before(top, run, branch):
    """The merge commit of `branch` already on HEAD's first-parent line for this run, or None. `_merge` writes the subject `Merge branch '<b>'`
    and the trailer `Apex-Run: <run>`; both must match exactly, so `T2` is not `T23` and run `-1` is not run `-10`. A `wave merge` that died after
    `git merge` and before its journal row leaves such a commit, and the branch itself is gone."""
    r = git(top, "log", "--merges", "--first-parent", "--fixed-strings", "--grep=Apex-Run: %s" % run,
            "--format=%H%x1f%s%x1f%(trailers:key=Apex-Run,valueonly,unfold)%x1e", "HEAD")
    if r.returncode:
        raise WaveError("git log of the merges failed: %s" % r.stderr.strip())
    for rec in r.stdout.split("\x1e"):
        sha, _, rest = rec.strip("\n").partition("\x1f")
        subject, _, runs = rest.partition("\x1f")
        if subject == "Merge branch '%s'" % branch and run in [x.strip() for x in runs.splitlines()]:
            return sha.strip()
    return None


def _setup_again(top, commands, result, say):
    """The setup of the worktree after the branch changed under it (a merge, a revert): installed again when a dependency file moved
    (a no-op otherwise). True when it failed: `setup` of the result then holds the line, which starts `worktree setup failed:`. The
    main checkout is the owner's own and is left alone."""
    if not commands or not linked(top):
        return False
    try:
        worktree_setup.run(top, commands)
    except (worktree_setup.SetupFailed, WaveError) as e:
        result["setup"] = str(e) if isinstance(e, worktree_setup.SetupFailed) else "worktree setup failed: %s" % e
        say(result["setup"])
        return True
    return False


def scan_base(top, cfg, fallback):
    """The commit `{base}` stands for: what origin already holds of the phase branch (`refs/remotes/origin/<branch>`, as the gate's push leaves it), when
    that is in the history of HEAD, else the merge-base of HEAD and the default branch: exactly the range the next push sends, so a leaking commit that a
    red check left merged and a fixer then removed is still in it. `fallback` (the head before this merge) when neither is known."""
    name = out(top, "symbolic-ref", "--short", "-q", "HEAD")
    ref = "refs/remotes/origin/%s" % name if name else None
    if ref and git(top, "rev-parse", "--verify", "--quiet", ref + "^{commit}").returncode == 0 and git(top, "merge-base", "--is-ancestor", ref, "HEAD").returncode == 0:
        return out(top, "rev-parse", ref) or fallback
    return update_base(top, cfg) or fallback


def fill_base(top, cfg, head, cmds):
    """`cmds` with `{base}` replaced by `scan_base` (worked out once, and only when a command holds it); `cmds` as they are with no `head`."""
    if not head or not any("{base}" in c for c in cmds):
        return list(cmds)
    base = scan_base(top, cfg, head)
    return [c.replace("{base}", base) for c in cmds]


def _quick(top, cfg, say=lambda line: None, base=None):
    """{ran, cmds, rc}: project.checks_quick, run in the checkout, each with `{base}` in its text replaced by `scan_base` (`base`, the head before this merge, when
    origin and the default branch say nothing: a check can scan only the commits about to be pushed; `cmds` keeps the text as written); rc is 0 or the first exit that is not. A check stopped by
    `project.check_timeout_s` is rc 1 as before, and the result also has `timed_out` (those commands) and `limit` (the seconds each
    had), so that it is not taken for a failing check; `say` says so with what to do (only then: the shape is unchanged otherwise)."""
    cmds = evidence.project_commands(cfg["project"]["checks_quick"])
    limit = cfg["project"]["check_timeout_s"]
    used = any("{base}" in c for c in cmds)
    base = scan_base(top, cfg, base) if base and used else base
    rc, late = 0, []
    for c in cmds:
        r = verify.run_check(c.replace("{base}", base) if base else c, top, limit)
        if r["timed_out"]:
            late.append(c)
            say("quick check %s timed out after %d s: raise `project.check_timeout_s` if the check needs longer" % (c, limit))
        if r["rc"] != 0 and rc == 0:
            rc = 1 if r["rc"] is None else r["rc"]
    out = {"ran": bool(cmds), "cmds": cmds, "rc": rc}
    if used and base:
        out["base"] = base  # what `{base}` stood for, so a fixer is told the command as it ran
    if late:
        out.update(timed_out=late, limit=limit)
    return out


def _diff_names(top, *rng):
    """The paths that differ, as the repo names them: a rename gives its source and its destination (a move out of a protected
    file is an edit of it), and no path is quoted (`-z`), so a name with a non-ASCII byte still matches its glob."""
    r = git(top, "diff", "--name-only", "--no-renames", "-z", *rng, "--")
    if r.returncode:
        raise WaveError("git diff %s failed: %s" % (" ".join(rng), r.stderr.strip()))
    return {p for p in r.stdout.split("\0") if p}


def _unmerged(top):
    """The paths a conflicted merge or revert left unmerged, unquoted."""
    r = git(top, "diff", "--name-only", "--diff-filter=U", "-z")
    return [p for p in r.stdout.split("\0") if p] if r.returncode == 0 else []


def _default_refs(top, cfg):
    """The default branch refs that exist: `origin/<name>` and `<name>` for the names of verify.default_names."""
    refs = [ref + n for n in sorted(verify.default_names(top, cfg)) for ref in ("refs/remotes/origin/", "refs/heads/")]
    return [ref for ref in refs if out(top, "rev-parse", "--verify", "--quiet", ref + "^{commit}")]


def _committed(top, base, cfg, to):
    """The paths the commits of `base..to` touch, merges and what a default branch holds left out."""
    r = git(top, "log", "--no-merges", "--no-renames", "--name-only", "--format=", "-z", "%s..%s" % (base, to), "--not", *_default_refs(top, cfg), "--")
    if r.returncode:
        raise WaveError("git log %s..%s failed: %s" % (base, to, r.stderr.strip()))
    return {p for p in r.stdout.split("\0") if p}


def _changed(top, base, cfg, to="HEAD"):
    """The files of the part: those that differ between `base` and `to` and also between `to` and its merge-base with each default
    branch ref that exists (`_default_refs`). What the default branch brought in
    by a merge after the base is not the part's. With no such ref, every file that differs from the base."""
    names = _diff_names(top, "%s..%s" % (base, to))
    for ref in _default_refs(top, cfg):
        mb = out(top, "merge-base", to, ref)
        if mb:
            names &= _diff_names(top, mb, to)
    return sorted(names)


def _oneline(text, limit=600):
    text = " ".join(str(text).split())
    return text if len(text) <= limit else text[:limit - 3] + "..."


def next_step(result, final):
    """(next, why) for a merge result. `next` is `wave` (merged: launch the next wave, or
    merge the last with --final), `review` (the gate is green: review the diff), `resolve` (a conflict: a resolver), `fix` (a red check, a red
    gate, commits that are not one per finding: a fixer) or `owner` (nothing an agent can fix: a verify that could not run, a fixer that
    refused every finding, a failed setup, a live lock, or a result that names no cause). For `resolve` and `fix`, `why` is the text for `apex wave fix --why`."""
    if result["ok"]:
        if not final:
            return "wave", "merged %s on %s: launch the next wave, or merge the last one with --final" % (", ".join(result["merged"]) or "nothing", result["head"])
        return "review", "the gate is green on %s: review the diff since the run's base" % result["head"]
    if result["locked"]:
        return "owner", "a live agent holds %s: nothing was merged" % ", ".join(x["branch"] for x in result["locked"])
    if isinstance(result.get("setup"), str) and result["setup"].strip():
        return "owner", _oneline(result["setup"])
    if result["findings_check"]["ok"] is False:
        if not result["findings_check"]["problems"]:
            return "owner", "no finding got a commit (%s): %s" % (", ".join(result["findings_check"]["open"]), result["findings_check"]["why"])
        return "fix", "the commits were not one per finding: %s" % "; ".join(result["findings_check"]["problems"])
    if result["conflict"]:
        return "resolve", "the branch %s conflicts in %s" % (result["conflict"]["branch"], ", ".join(result["conflict"]["files"]))
    q, v = result["quick"], result["verify"]
    if q["ran"] and q["rc"] != 0:
        why = "checks_quick failed with exit %s on %s: %s" % (q["rc"], result["head"], " ; ".join(c.replace("{base}", q["base"]) if q.get("base") else c for c in q["cmds"]))
        if q.get("base"):
            why += (" (the range base is %s, the start of the range the next push sends: a leak already in that range cannot be removed by a new commit, so if the check "
                    "is red on one, commit nothing and give that as the `reason` of your report)" % q["base"][:12])
        if q.get("timed_out"):
            why += " (stopped after %s s: %s; raise project.check_timeout_s if the check needs longer)" % (q["limit"], " ; ".join(q["timed_out"]))
        return "fix", why
    if v["ran"] and v["rc"] != 0:
        if v["rc"] != 1:
            return "owner", "verify could not run (exit %s): %s" % (v["rc"], v["line"] or "no line")
        return "fix", "the gate failed on %s: %s" % (result["head"], v["line"])
    return "owner", "integrate was not ok and its result says why in no field"


def _owner_dir(part):
    """The folder of the phase a part belongs to: its context and critique are the phase's; a subphase has its own plan and audit."""
    parent = os.path.dirname(part)
    return parent if part in [str(p) for p in state.subphases(parent)] else part


def _trailer_of(top, branch, phase):
    """The `Apex-Task` value of the newest commit of `branch` that has one, or None."""
    r = git(top, "log", "refs/heads/" + branch, "--not", phase, "--no-merges", "--format=%(trailers:key=Apex-Task,valueonly,unfold)%x1e")
    for rec in r.stdout.split("\x1e") if r.returncode == 0 else []:
        if rec.strip():
            return rec.strip().splitlines()[0].strip()
    return None


def _findings_brief(folder, findings):
    """The brief of the fixer that holds the text of the findings: the oldest `_fix-<n>.md` of the run (`_fix.md`, `wave new --fix`, counts as the
    first) that names every id of `findings`, or None. The oldest, because a fixer sent after a refused attempt lists the ids too and points back to
    it; the fixer of a red check or gate names no finding, so it is never the one."""
    briefs = os.path.join(folder, "briefs")
    found = [(int(m.group(1) or 0), f) for f, m in ((f, re.fullmatch(r"%s(?:-(\d+))?\.md" % brief.FIX, f)) for f in (os.listdir(briefs) if os.path.isdir(briefs) else [])) if m]
    for _n, name in sorted(found):
        try:
            with open(os.path.join(briefs, name), encoding="utf-8") as f:
                text = f.read()
        except OSError:
            continue
        if all(named(i, text) for i in findings):
            return os.path.join(briefs, name)
    return None


def note_kind(brief_path, kind):
    """Say beside a fixer's brief what kind of failure it was written for (`_fix-<n>.kind`): `findings` (commits not one per finding), `quick`, `gate`, `review` (findings of a
    review pass) or `wave_ci`. `previous_report` compares it."""
    with open(brief_path[:-len(".md")] + ".kind", "w", encoding="utf-8", newline="\n") as f:
        f.write(kind + "\n")


def previous_report(folder, unit, kind):
    """The path of the kept report of the newest fixer before `unit` (`fix-<n>`) that was written for the same `kind` of failure, when its report was copied, else None
    (never an error). Fixers of another kind in between are passed over (review, gate, review: the third has the first's report, the oscillation case), but a newer fixer of the
    same kind with no copied report yields none, and no older one is passed on in its place. A fixer's kind is the one `note_kind` left beside its brief; the `--fix` run's fixer
    (`_fix.md`) and a base fixer (`prepare`) have none, so they pass no report on. The report is the path `wave run` named in `workers` of the run's state.json for that unit's newest attempt,
    never a file found by its name (the second attempt of the unit `fix` is kept as `reports/fix-2/`); a fixer still running, or whose report was not copied (over `run.REPORT_MAX`), has none.
    The brief of `unit` names it, so a second attempt at a failure starts from what the first saw (`red`, `assumptions`, `outside`)."""
    n = int(unit.rsplit("-", 1)[1])
    briefs = os.path.join(folder, "briefs")
    ran = [int(m.group(1)) for m in (re.fullmatch(r"_fix-(\d+)\.md", f) for f in (os.listdir(briefs) if os.path.isdir(briefs) else [])) if m]
    for k in sorted((k for k in ran if k < n), reverse=True):
        try:
            with open(os.path.join(briefs, "_fix-%d.kind" % k), encoding="utf-8") as f:
                same = f.read().strip() == kind
        except OSError:
            continue  # no kind: a base fixer's brief
        if not same:
            continue
        try:
            with open(os.path.join(folder, "state.json"), encoding="utf-8") as f:
                workers = [w for w in json.load(f)["workers"].values() if isinstance(w, dict) and w.get("unit") == "fix-%d" % k]
        except (OSError, ValueError, KeyError, AttributeError):
            return None
        report = max(workers, key=lambda w: w.get("attempt") or 1).get("report") if workers else None
        return report if isinstance(report, str) and os.path.isfile(report) else None
    return None


def _brief_context(top, part_dir, run, cfg, head=None):
    """(tasks, ctx) of the briefs of a resolver or a fixer: the plan's tasks (and those of its subphases) and what the brief names around them."""
    part = _resolve_part(part_dir)
    try:
        data = plan.load_plan(state.phase_paths(part)["plan"])
    except (plan.PlanError, OSError) as e:
        raise WaveError("the plan of the part cannot be read: %s" % e)
    tasks, subplans = list(data["tasks"]), {}
    for sub in state.subphases(part):
        sp = state.phase_paths(sub)["plan"]
        if sp.is_file():
            try:
                tasks += plan.load_plan(sp)["tasks"]
            except (plan.PlanError, OSError) as e:
                raise WaveError("the plan of %s cannot be read: %s" % (sub.name, e))
            subplans[sub.name] = str(sp)
    owner = state.phase_paths(_owner_dir(part))
    paths = {"context": str(owner["context"]), "plan": str(state.phase_paths(part)["plan"]),
             "config": os.path.join(config.main_checkout(top), config.FILE)}
    if subplans:
        paths["subplans"] = subplans
    folder = brief.folder_of(config.apex_dir(top), run)
    return tasks, {"run": run, "part": os.path.basename(part), "folder": folder, "paths": paths,
                   "quick": fill_base(top, cfg, head, evidence.project_commands(cfg["project"]["checks_quick"]))}


def _write_brief(top, part_dir, run, cfg, result, why, branches, findings):
    """(unit, path) of the brief written for the resolver or the fixer this result calls for, or raise WaveError saying why none could be."""
    tasks, ctx = _brief_context(top, part_dir, run, cfg, result["head"])  # a brief shows `{base}` as the commit it stood for
    folder = ctx["folder"]
    kind = "resolve" if result["next"] == "resolve" else "fix"
    failure = None  # what kind of failure a fixer is for (`note_kind`)
    unit, path = brief.next_unit(folder, kind)
    if kind == "resolve":
        c = result["conflict"]
        facts = brief.resolver_facts(c, result["head"], _trailer_of(top, c["branch"], _branch(top)), unit, ctx,
                                     ("git merge --no-commit %s" % c["branch"], "git merge --abort"))
    else:
        findings_failed = result["findings_check"]["ok"] is False
        earlier = _findings_brief(folder, findings) if findings_failed else None
        q = result.get("quick") or {}
        failure = "findings" if findings_failed else "quick" if q.get("ran") and q.get("rc") != 0 else "gate"
        ctx["previous"] = previous_report(folder, unit, failure)
        facts = brief.fixer_facts(why, result["head"], tasks, unit, ctx, findings=list(findings) if findings_failed else (),
                                  refused=list(branches) if findings_failed else (), fix_brief=earlier)
    missing = brief.agent_missing(facts)
    if missing:
        raise WaveError("; ".join(missing))
    brief.put(path, brief.render_agent(facts))
    if failure:
        note_kind(path, failure)
    return unit, path


def wave_fix_brief(cwd, part_dir, run, head, why, task_ids, beside=None):
    """(unit, path) of the brief of the fixer of a red wave CI (`project.wave_ci`, execute/run.py): scoped to the files of the tasks `task_ids` (the wave's),
    with the `beside` files of the next wave's executors, which run while the fixer does; its BASE is `head`, the wave's merged head. Raises WaveError when the plan or a context file is missing."""
    top = _top(cwd)
    tasks, ctx = _brief_context(top, part_dir, run, config.load(top), head)
    unit, path = brief.next_unit(ctx["folder"], "fix")
    ctx["previous"] = previous_report(ctx["folder"], unit, "wave_ci")
    facts = brief.fixer_facts(why, head, tasks, unit, ctx, beside=None if beside is None else list(beside), wave=task_ids)
    missing = brief.agent_missing(facts)
    if missing:
        raise WaveError("; ".join(missing))
    brief.put(path, brief.render_agent(facts))
    note_kind(path, "wave_ci")
    return unit, path


def _resolve_part(part_dir):
    try:
        return plan_step.resolve(part_dir)
    except plan_step.CannotRun as e:
        raise WaveError(str(e))


def integrate(cwd, part_dir, run, branches, findings=(), final=False, say=lambda line: None, update=False, steps=()):
    """(exit code, result): `_merge`'s result, with `next` and `why` (`next_step`) and `brief` and `unit`: for `resolve` and `fix`, the path
    of the brief written for that agent (execute/brief.py), whose BASE is the head the merge left, and the agent's unit (`resolve-1`, `fix-2`: the folder
    `apex scratch new <run> <unit>` makes, so what `wave report --unit` takes); else None. When the brief cannot be written
    (the plan or a context file is missing) `next` is `owner` and `why` says so, followed by the failure."""
    code, result = _merge(cwd, part_dir, run, branches, findings, final, say, update, steps)
    result["next"], result["why"] = next_step(result, final)
    result["brief"] = result["unit"] = None
    if result["next"] in ("resolve", "fix"):
        try:
            top = _top(cwd)
            result["unit"], result["brief"] = _write_brief(top, part_dir, run, config.load(top), result, result["why"], branches, findings)
        except (WaveError, config.ConfigError, state.StateError, OSError) as e:
            result["next"], result["why"] = "owner", "no brief could be written for the %s (%s): %s" % (
                "resolver" if result["next"] == "resolve" else "fixer", e, result["why"])
    return code, result


def _default_branch(top, cfg):
    """The default branch's name: `project.default_branch`, else the one of `verify.default_names` that has an `origin/` ref here, else None."""
    named = cfg["project"].get("default_branch")
    if isinstance(named, str) and named:
        return named
    there = [n for n in sorted(verify.default_names(top, cfg)) if git(top, "rev-parse", "--verify", "--quiet", "refs/remotes/origin/%s^{commit}" % n).returncode == 0]
    return there[0] if len(there) == 1 else None


def update_base(top, cfg):
    """The merge-base of HEAD and `origin/<default branch>`, or None when the default branch is not known: where a review of the phase starts once the default branch came in."""
    name = _default_branch(top, cfg)
    return out(top, "merge-base", "HEAD", "refs/remotes/origin/" + name) if name else None


def _closing(top, run):
    """Whether `run` is a close (`apex wave close`: its state.json says `from: close`). A close does not fast-forward: a branch identical to the default branch would send the final
    gate to open a draft pull request with no commit in it (GitHub refuses that), where the merge commit it gets from `--no-ff` is one. A `wave merge --update` of a close run by hand
    needs that run's state.json (the one `wave run` keeps); without it the update fast-forwards."""
    try:
        with open(os.path.join(brief.folder_of(config.apex_dir(top), run), "state.json"), encoding="utf-8") as f:
            return ((json.load(f).get("args") or {}).get("from")) == "close"
    except (OSError, ValueError, AttributeError):
        return False


def _update_from_default(top, cfg, run, result, say, soft=False):
    """Merge `origin/<default branch>` into the phase branch, `--no-ff` with the run's `Apex-Run:` trailer (DTC-324: a pull request that conflicts
    gets no CI, and the answer is this merge, not the checks here). None when it merged clean (the quick checks and the setup ran again on the new head;
    `result["ok"]` says whether they passed), else `(1, result)` with `result["verify"]` rc 2 when it could not be done (no default branch,
    no `origin/<it>`, a failed merge that is no conflict), or, for a real conflict, the merge aborted and `result["conflict"]` = {branch:
    `origin/<default>`, files}: `next_step` calls for a resolver, whose branch is merged next as for any conflict. A fetch that fails is said
    and the `origin/<default>` the checkout already has is merged: a stale one leaves the pull request conflicting, which stops the next round.
    `soft` (the merge before the work, `wave merge --update`): a branch that is not behind, or a default branch that is not known, is `(0, result)` with
    `result["ok"]` true, not a stop; and a branch with no commit of its own is fast-forwarded to `origin/<default>` (DTC-400), not given a merge commit that no CI has seen:
    the run's base is then a commit CI checked. A branch with commits of its own is merged as above, and so is any branch in a close run (`_closing`)."""
    lead = "" if soft else "the pull request conflicts with its base, "

    def stop(why, nothing_to_do=False):
        say(why)
        if soft and nothing_to_do:
            result["ok"] = True
            return 0, result
        result["ok"], result["verify"] = False, {"ran": True, "rc": 2, "line": why}
        return 1, result

    name = _default_branch(top, cfg)
    if not name:
        return stop(lead + "the default branch is not known: set project.default_branch", True)
    ref = "refs/remotes/origin/" + name
    fetched = ci_gate._git(top, "fetch", "origin", name, timeout=ci_gate.PUSH_TIMEOUT_S)  # never asks for a password, no stdin, bounded: a timeout is a failed fetch
    if fetched.returncode:
        say("could not fetch origin %s (%s): merging the origin/%s this checkout has" % (name, (fetched.stderr.strip().splitlines() or ["exit %d" % fetched.returncode])[0][:120], name))
    if git(top, "rev-parse", "--verify", "--quiet", ref + "^{commit}").returncode:
        return stop(lead + "there is no origin/%s here to merge" % name, True)
    if git(top, "merge-base", "--is-ancestor", ref, "HEAD").returncode == 0:
        return stop(("origin/%s is already in the phase branch" % name) if soft else "the pull request conflicts with its base, but origin/%s is already in the phase branch: the owner decides" % name, True)
    ff = soft and not _closing(top, run) and git(top, "merge-base", "--is-ancestor", "HEAD", ref).returncode == 0  # no commit of its own: the branch takes the default branch's tip, a commit CI checked
    r = git(top, "merge", "--ff-only", ref) if ff else git(top, "merge", "--no-ff", "--no-edit", "-m", "Merge branch '%s' into %s" % (name, _branch(top)), "-m", "Apex-Run: %s" % run, ref)
    if r.returncode:
        files = _unmerged(top)
        git(top, "merge", "--abort")
        if not files:
            return stop("git merge origin/%s failed, not for a conflict: %s" % (name, r.stderr.strip() or r.stdout.strip()))
        say("origin/%s conflicts with the phase branch in %s" % (name, ", ".join(files)))
        result["ok"], result["conflict"], result["remaining"] = False, {"branch": "origin/" + name, "files": files}, []
        return 1, result
    say(("fast-forwarded the phase branch to origin/%s" if ff else "merged origin/%s into the phase branch") % name)
    before, result["head"] = result["head"], verify.head(top)
    if _setup_again(top, cfg["project"]["worktree_setup"], result, say):
        return 1, result
    result["quick"] = _quick(top, cfg, say, before)
    result["ok"] = result["quick"]["rc"] == 0
    return None


def _merge(cwd, part_dir, run, branches, findings=(), final=False, say=lambda line: None, update=False, steps=()):
    """(exit code, result). The result is C.2's: {ok, head, merged, conflict, remaining (the branches after the one that conflicted,
    not merged yet: the caller merges them after the resolver), locked, findings_check, quick, verify,
    protected, trees ({branch: path} of the named worktrees that are still there)}, and `setup` (the line `worktree setup failed: ...`) only when the setup after the merges failed. Raises WaveError for what stops it before it merges anything.
    `steps` are the run's recorded calls: the reason of the fixer whose branch leaves a finding open is read there (`findings_check.why`).
    `update` merges only the default branch, when the phase branch is behind it (before the work, so a conflict shows up first): `base` is then the new merge-base."""
    top = _top(cwd)
    phase = _branch(top)
    if not os.path.isdir(part_dir):
        raise WaveError("--part-dir %s is not a folder" % part_dir)
    _clean(top)
    cfg = config.load(top)
    base = cleanup.base_of(top, run) if final else None
    gone = {}  # branches a resumed merge finds merged already (branch deleted or left behind): {branch: its merge commit}
    for b in branches:
        if b == phase:
            raise WaveError("%s is the phase branch: it cannot be merged into itself" % b)
        missing = git(top, "rev-parse", "--verify", "--quiet", "refs/heads/" + b).returncode
        # a branch that is gone, or one the earlier run merged but whose cleanup left it (kept worktree, a death before the cleanup): already an
        # ancestor of the phase branch, and `<b> --not <phase>` would show none of its commits
        if missing or git(top, "merge-base", "--is-ancestor", "refs/heads/" + b, "HEAD").returncode == 0:
            m = _merged_before(top, run, b)
            if m is not None:
                gone[b] = m
            elif missing:
                raise WaveError("no branch %s" % b)
    result = {"ok": False, "head": verify.head(top), "merged": [], "conflict": None, "remaining": [], "locked": [],
              "findings_check": {"ok": True, "problems": []}, "quick": {"ran": False, "cmds": [], "rc": 0},
              "verify": {"ran": False, "rc": None, "line": ""}, "protected": []}
    before = result["head"]  # `{base}` of the quick checks: the head before this merge
    if update:
        step = _update_from_default(top, cfg, run, result, say, soft=True)
        if result["head"] != before:
            result["base"] = update_base(top, cfg)
        return step or (0 if result["ok"] else 1, result)
    by_branch = {w["branch"]: w for w in cleanup.worktrees(top)[1:] if w["branch"]}
    result["trees"] = {b: by_branch[b]["path"] for b in branches if b in by_branch}  # what `wave remove` may take: this path with this branch
    for b in branches:
        w = by_branch.get(b)
        if w and cleanup.lock_state(w) in ("live", "unknown"):
            result["locked"].append({"branch": b, "worktree": w["path"], "pid": cleanup.pid_of(w), "lock": w["locked"]})
    if result["locked"]:
        say("a live agent holds %s: nothing merged" % ", ".join(x["branch"] for x in result["locked"]))
        return 2, result
    if findings:
        why = next((r["result"].get("reason") for r in reversed(steps) if r.get("step") == "report" and (r.get("result") or {}).get("branch") in branches), None) or "no reason given"
        result["findings_check"] = _findings_check(top, phase, branches, findings, why, gone)
        if not result["findings_check"]["ok"]:
            say("%s: nothing merged" % ("the commits are not one per finding" if result["findings_check"]["problems"] else "no finding got a commit"))
            return 2, result
    for b in branches:
        if b in gone:  # merged before the last run died: counted, so `remaining` stays aligned, and not merged again
            result["merged"].append(b)
            continue
        r = git(top, "merge", "--no-ff", "--no-edit", "-m", "Merge branch '%s'" % b, "-m", "Apex-Run: %s" % run, "refs/heads/" + b)
        if r.returncode:
            files = _unmerged(top)
            git(top, "merge", "--abort")
            if not files:
                raise WaveError("git merge %s failed, not for a conflict (merged before it: %s): %s"
                                % (b, ", ".join(result["merged"]) or "none", r.stderr.strip() or r.stdout.strip()))
            result["conflict"] = {"branch": b, "files": files}
            result["remaining"] = branches[len(result["merged"]) + 1:]  # not merged yet, after the one that conflicted: the run merges them after the resolver
            break
        result["merged"].append(b)
    known = cleanup.records(top, run)
    for b in result["merged"]:
        w = by_branch.get(b)
        if w and cleanup.lock_state(w) == "none":
            why = cleanup.remove(top, w, verify.default_names(top, cfg), known.get(w["path"]))
            if why:
                say("worktree of %s stays: %s" % (b, why))
            else:
                del result["trees"][b]  # gone: the same path and name are somebody else's from here on
    result["head"] = verify.head(top)
    if result["conflict"]:
        return 1, result
    # A merged lockfile changes what the checks need: the dependencies of this checkout are installed again before any check runs
    # (the marker makes it a no-op when no dependency file changed).
    if _setup_again(top, cfg["project"]["worktree_setup"], result, say):
        return 1, result
    result["quick"] = _quick(top, cfg, say, before)
    result["ok"] = result["quick"]["rc"] == 0
    if final and result["ok"]:
        told = []

        def tell(line):
            told.append(line)
            say(line)
        code, ev = verify.verify(top, part_dir, tell, ci=True)
        if code == verify.CONFLICT:  # the pull request conflicts with the default branch, so CI does not run on it: merge that branch in, then CI again
            result["verify"] = {"ran": False, "rc": None, "line": ""}  # the conflict is no gate result: what the step leaves is what is reported
            step = _update_from_default(top, cfg, run, result, say)
            if step:
                return step
            if not result["ok"]:  # the quick checks failed on the merged head: that failure is the result, and `next_step` sends a fixer
                return 1, result
            code, ev = verify.verify(top, part_dir, tell, ci=True)
            if code == verify.CONFLICT:
                code = 2
                tell("the pull request still conflicts with its base after the merge of the default branch")
        line = verify.evidence_line(ev["sha"], ev["commands"]) if ev else (told[-1] if code == 2 and told else "")
        urls = [u for u in (ev or {}).get("urls") or [] if isinstance(u, str) and u]
        result["verify"] = {"ran": True, "rc": code, "line": line + (" (%s)" % ", ".join(urls) if urls else "")}
        result["ok"] = code == 0
        if result["ok"]:
            result["protected"] = [p for p in _changed(top, base, cfg) if globs.matches_any(p, plan_form.protected_paths(cfg))]
    return (0 if result["ok"] else 1), result


MECHANICAL_LIMIT = 2  # per failure: a merge conflict or a CI repair spends this, apart from the `rounds` of the review fixes


def fix_round(cwd, part_dir, why, steps=None, mechanical=False):
    """(exit code, result): {ok, rounds, why}. Exit 0 when the failure may be fixed, 1 when the rounds were spent. `steps` (a closing run's recorded calls, as
    `wave._steps` reads them) makes the count the run's own: its earlier rounds that were granted, never the phase's audit log (which a one-part phase shares with its
    part), and nothing is written to that audit. `mechanical` (a conflict, a red check or gate) counts only the mechanical rounds since the run's last
    merge step that ended ok against MECHANICAL_LIMIT, from `steps`, and writes nothing to the audit: the review rounds are not spent."""
    _top(cwd)
    if not os.path.isdir(part_dir):
        raise WaveError("--part-dir %s is not a folder" % part_dir)
    if not why.strip():
        raise WaveError("--why needs a reason")
    if steps is None:
        used = rounds.count(state.read_rows(state.phase_paths(part_dir)["audit"]))
    else:
        since = max((i for i, x in enumerate(steps) if x.get("step") == "integrate" and (x.get("result") or {}).get("ok") is True), default=-1) + 1 if mechanical else 0
        used = len([x for x in steps[since:] if x.get("step") == "fix-round" and bool(x.get("args", {}).get("mechanical")) == mechanical and (x.get("result") or {}).get("ok") is True])
    cap = MECHANICAL_LIMIT if mechanical else rounds.cap(part_dir)
    ok = used < cap
    if ok and steps is None:
        rounds.record(part_dir, "use", why)
    return (0 if ok else 1), {"ok": ok, "rounds": "%d/%d" % (used + ok, cap), "why": why}


def revert(cwd, part_dir, ids, say=lambda line: None):
    """(exit code, result): {ok, head, reverted: [{id, commit, revert}], failed}. The commits of each finding (those of the part's newest
    run that fixed it) are reverted, newest first, with no round spent; a revert that conflicts is aborted (the earlier ones stay) and exits 1. As after a merge, the
    worktree's setup runs again when a dependency file moved; a failure is exit 1 with `setup` in the result."""
    top = _top(cwd)
    _branch(top)
    if not os.path.isdir(part_dir):
        raise WaveError("--part-dir %s is not a folder" % part_dir)
    _clean(top)
    history = _commits(top, "HEAD")
    order = [sha for sha, _, _ in history]
    carried = {sha: found for sha, found, _ in history}
    # An id such as `r1-F1` comes back in every run and part: a finding's commits are those of the part's newest run that fixed it
    # (`Apex-Run: <part>-<sha>-<n>`, as prepare names a run), all of them, since a finding may be fixed in several commits. A commit of
    # the id with no `Apex-Run` since the part's first commit belongs to no run that can be told, so the revert is refused.
    part = os.path.basename(os.path.normpath(part_dir))
    ours = re.compile(re.escape(part) + r"-[0-9a-f]{7,40}-\d+\Z")
    first = max((n for n, (_, _, runs) in enumerate(history) if any(ours.match(x) for x in runs)), default=-1)
    chosen = []
    for i in ids:
        loose = [sha for sha, found, runs in history[:first + 1] if i in found and not runs]
        if loose:
            raise WaveError("%s: commit %s carries Apex-Finding: %s and no Apex-Run, so which run it fixed cannot be told: revert by hand"
                            % (i, loose[0][:8], i))
        mine = [(sha, {x for x in runs if ours.match(x)}) for sha, found, runs in history if i in found]
        mine = [(sha, runs) for sha, runs in mine if runs]
        shas = {sha for sha, runs in mine if runs & mine[0][1]}
        if not shas:
            raise WaveError("%s: no commit of part %s carries Apex-Finding: %s" % (i, part, i))
        for sha in shas:
            mixed = sorted(set(carried[sha]))
            if len(mixed) > 1:
                raise WaveError("%s: its commit %s also carries %s, so it cannot be reverted alone"
                                % (i, sha[:8], ", ".join(m for m in mixed if m != i)))
            chosen.append((order.index(sha), i, sha))
    result = {"ok": True, "head": verify.head(top), "reverted": [], "failed": None}
    for _pos, i, sha in sorted(set(chosen)):
        r = git(top, "revert", "--no-edit", sha)
        if r.returncode:
            files = _unmerged(top)
            git(top, "revert", "--abort")
            result.update(ok=False, failed={"id": i, "commit": sha, "files": files})
            break
        result["reverted"].append({"id": i, "commit": sha, "revert": verify.head(top)})
    result["head"] = verify.head(top)
    if result["ok"] and result["reverted"] and _setup_again(top, config.setup_commands(top), result, say):
        result["ok"] = False
    return (0 if result["ok"] else 1), result


def _own_gate(run, steps, ended=""):
    """None when the run's own calls allow a pass, else why not. A run that merged branches passes only through its own gate: its
    last `integrate --final` is green. The evidence row of the part is shared by every run, so without this an earlier run that
    stopped short (a wave failed, the rounds ran out) reported `pass` as soon as a later run, or a hand fix, made the head green.
    One that merged no worker's branch (a closing run cut short in its review) does not pass either, and the reason is how it `ended`.
    A run with no `integrate` (a `--revert` run, whose gate is `apex verify` on the head) is left to the evidence row."""
    merges = [r for r in steps if r.get("step") == "integrate"]
    if not merges:
        return None
    finals = [r for r in merges if r.get("args", {}).get("final")]
    if not finals and not any(r.get("result", {}).get("merged") for r in merges):
        return "run %s has not run its gate and merged no worker's branch%s" % (run, ": " + ended if ended else "")
    if not finals:
        return "run %s merged branches and never ran the gate: no `integrate --final` among its calls" % run
    last = finals[-1]
    if last.get("exit") != 0 or (last.get("result", {}).get("verify") or {}).get("rc") != 0:
        return "the last gate of run %s was red or did not run (`integrate --final` exit %s)" % (run, last.get("exit"))
    return None


def _kept(top, steps, head="HEAD", run=None):
    """What the part report reads from the run's recorded calls, {findings, criteria, outside, tried, gaps, protected}. The commit
    of a fixed finding is the newest one that carries it and, with `run`, the trailer `Apex-Run: <run>`.
    Only what a call that stands leaves counts: a pass `wave findings`
    ended (`fix`, `owner` or `done`: the `verify` call before it carries the same items), a round that was spent, and the findings of a
    `wave merge --findings` that was ok. `outside` is what every report saw, merged or not (a defect outlives the attempt that met it), an item two attempts saw once."""
    found = {"reported": 0, "fix": 0, "consider": [], "note": [], "dismissed": [], "fixed": [], "outside": []}
    criteria, outside, tried, gaps, protected, severity, merged, carried = {}, [], [], [], [], {}, [], []
    report_gaps = {}
    for rec in steps:
        res, args, step = rec.get("result"), rec.get("args"), rec.get("step")
        res, args = res if isinstance(res, dict) else {}, args if isinstance(args, dict) else {}
        if isinstance(res.get("gap"), str) and res["gap"] not in gaps:
            gaps.append(res["gap"])
            if step == "report":
                report_gaps[args.get("unit")] = res["gap"]
        if step == "report":
            for o in res.get("outside") or []:
                if isinstance(o, dict) and o not in outside:
                    outside.append(o)
        if step == "report" and res.get("next") == "merge":
            if report_gaps.get(args.get("unit")) in gaps:  # a rejection the unit's later merged report superseded (a repaired report rejected again, then a relaunch that was good) is no gap
                gaps.remove(report_gaps.pop(args.get("unit")))
        elif step == "findings":
            for c in res.get("criteria") or []:
                if isinstance(c, dict) and "id" in c:
                    criteria[c["id"]] = c
            if res.get("next") in ("fix", "owner", "done"):
                found["reported"] += res.get("reported") or 0
                found["fix"] += len(res.get("fix") or [])
                for f in res.get("fix") or []:
                    severity[f.get("id")] = f.get("severity")
                for group in ("consider", "note", "dismissed"):
                    found[group] += res.get(group) or []
                found["outside"] += res.get("file") or []
        elif step == "fix-round" and res.get("ok") is True:
            text = _oneline(res.get("why", ""), 400)
            tried.append("%s: %s" % (res["rounds"], text) if res.get("rounds") else text)
        elif step == "review":
            carried.clear()
        elif step == "integrate":
            ids = [i for i in args.get("findings") or [] if i not in ((res.get("findings_check") or {}).get("open") or [])]
            bad = (res.get("findings_check") or {}).get("ok") is False or bool(res.get("locked"))
            if res.get("ok") is True:
                merged += [i for i in carried + ids if i not in merged]
                carried.clear()
            elif ids and not bad:
                carried += [i for i in ids if i not in carried]
            if args.get("final"):
                protected = list(res.get("protected") or [])
    commit = {}
    if merged and head:
        for sha, ids, runs in _commits(top, head):
            if run and run not in runs:  # an id such as `r1-F1` comes back in every run: the commit is this run's
                continue
            for i in ids:
                commit.setdefault(i, sha)
    found["fixed"] = [{"id": i, "commit": commit.get(i), "severity": severity.get(i)} for i in merged]
    return {"findings": found, "criteria": list(criteria.values()), "outside": outside, "tried": tried, "gaps": gaps, "protected": protected}


def summary(cwd, part_dir, run=None, steps=(), branch=None, gone=None, ended=""):
    """(exit code, result): {gate, head, evidence_line, rounds, why} and what `_kept` reads from the run's calls. `pass` when the last evidence row of the part is green and is
    the head of `branch` (the run's own, so every checkout of the repo gives the same answer; the cwd's HEAD when the run records none; a recorded branch or checkout (`gone`) that is gone leaves no head and the gate fails), and the run `run` (whose calls are `steps`) passed its own gate (`_own_gate`); `fail` when it is red or another
    commit's, or the run did not pass its gate (exit 1, `why` says it); `none` with no evidence row or no part (exit 2)."""
    top = _top(cwd)
    head = "" if gone else (out(top, "rev-parse", "--verify", "-q", "refs/heads/%s^{commit}" % branch) or "") if branch else verify.head(top)
    kept = _kept(top, steps, head, run)
    if not part_dir:
        return 2, dict({"gate": "none", "head": head, "evidence_line": "", "rounds": None, "why": ""}, **kept)
    rows = state.read_rows(state.phase_paths(part_dir)["audit"])
    cap = rounds.cap(part_dir)
    used = "%d/%d" % (rounds.count(rows), cap)
    seen = [r for r in rows if r.get("kind") == "evidence"]
    if not seen:
        return 2, dict({"gate": "none", "head": head, "evidence_line": "", "rounds": used, "why": ""}, **kept)
    last = seen[-1]
    rc, sha = last.get("rc", "").strip(), last.get("sha", "")
    why = "checkout %s not found" % gone if gone else "branch %s not found" % branch if branch and not head else (_own_gate(run, steps, ended) if run else None)
    gate = "pass" if rc == "0" and sha == head and not why else "fail"
    try:
        commands = json.loads(last.get("detail", ""))["commands"]
        line = verify.evidence_line(sha, commands)
    except (ValueError, KeyError, TypeError):
        line = "evidence %s rc=%s" % (sha, rc)
    return (0 if gate == "pass" else 1), dict({"gate": gate, "head": head, "evidence_line": line, "rounds": used, "why": why or ""}, **kept)


def run_summary(part_dir, run, steps, saved):
    """`summary` of the run whose state file is `saved` ({} for none), as `apex wave --run R` and `--facts` call it: in the run's own checkout (its
    repo may not be this one's), on its own branch; a checkout of the run that is gone fails closed."""
    saved = saved or {}
    where = (saved.get("args") or {}).get("checkout")
    gone = where if where and not os.path.isdir(where) else None
    return summary(where if where and not gone else ".", part_dir, run, steps, saved.get("branch"), gone, (saved.get("result") or {}).get("why") or "")
