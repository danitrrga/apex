"""What the Orca sidebar shows for the workspace it runs in, as one JSON: apex panel [--cost] [--prs].

The phase is the workspace's: a phase branch `apex/[<subproject>/]<milestone>-<NN>-...` (or a part's, `<NN>.<K>-...`) names phase NN of that
milestone; a worker's branch `apex-wt/<run>-<unit>` names the phase of that run; anywhere else it is the phase `apex session` resolves (the
bound one, else the only open one), or none, with the open phases as `candidates`. Nothing is written and no session is bound.

The JSON: `project`, `phase` ({name, dir, milestone, stage, part, parts, branch, progress} or null), `candidates`, `roadmap` (the phases of
the milestone: {name, stage, open, current, parts: [{name, stage}]}), `run` (the phase's newest run: {run, part, state, alive, step, started,
result, waves, workers: [{unit, role, agent, model, state, released, asking, line, started, worktree}]} or null), `activity` (newest first, at
most ACTIVITY: {at, kind, text}), `cost` and `prs`.

`--cost` adds `cost`: {workers: {unit: {usd, tokens}}, phase: {usd, unread}}: a worker's tokens are those of the transcripts of its
worktree, priced at the API list price (`usd` null when nothing was read or a model has no price, never 0); the phase's is `apex wave cost`'s
total. `--prs` adds `prs`, the open pull requests whose head is the phase's branch or a part's, each read as `apex pr status` reads it, with
what the owner may do there (`can_arm`, `can_merge`, `merge_needs_admin`); with no GitHub origin or no `gh`, `prs` is null and `prs_error`
says why. Both are slow (seconds) and the sidebar asks for them less often than for the rest, which reads only files.
"""
import concurrent.futures
import json
import os
import re
import subprocess
import sys
import time

from apex import config, state, sysutil
from apex.core import gh, stages
from apex.execute import cost, run as run_mod

USAGE = "usage: apex panel [--cost] [--prs]\n"
ACTIVITY = 40
_PHASE_BRANCH = re.compile(r"apex/(?:([^/]+)/)?(v\d+(?:\.\d+)?)-(\d+)(?:[.-]|\Z)")
_WORKER_BRANCH = re.compile(r"apex-wt/(.+)")
_GATE = re.compile(r"(\w+) \[([^\]]*)\]")


def _iso(t):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))


def _same(a, b):
    return os.path.normcase(os.path.realpath(a)) == os.path.normcase(os.path.realpath(b))


def _inside(path, folder):
    """Whether a run's part is the phase `folder` or in it, whichever checkout each path names: with a protected default branch the run
    names the phase's worktree, and every checkout has its own copy of the plans."""
    p, f = cost._plan_path(path), cost._plan_path(folder)
    return p == f or p.startswith(f + "/")


def _states(top):
    """Every run's state, oldest first, as `run.all_states` gives them, with the runs folder found once (all_states asks git for it once
    per run, seconds in a checkout with many runs, and the sidebar polls this)."""
    folder = run_mod.runs_folder(top)
    found = []
    for name in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
        try:
            data = sysutil.read_json(os.path.join(folder, name, "state.json"))
        except (OSError, ValueError):
            continue
        if isinstance(data, dict):
            found.append(data)
    found.sort(key=lambda st: (st.get("started") or 0, st.get("run") or ""))
    return found


def _branch(cwd):
    r = subprocess.run(["git", "-C", cwd, "rev-parse", "--abbrev-ref", "HEAD"], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else ""


def _phase_of_part(part):
    """The phase folder of a phase or part folder."""
    part = os.path.normpath(part)
    return part if os.path.basename(os.path.dirname(part)) == "phases" else os.path.dirname(part)


def _phase_of_branch(branch, root, runs):
    """(phase folder, subproject) that a phase or worker branch names, or (None, None)."""
    m = _PHASE_BRANCH.match(branch)
    if m:
        sub, milestone, number = m.group(1), m.group(2), int(m.group(3))
        scope = state.scope_root(root, sub)
        for p in state.phases(scope, milestone) if milestone in state.milestones(scope) else []:
            if int(p.name.split("-", 1)[0].split(".")[0]) == number:
                return str(p), sub
        return None, None
    m = _WORKER_BRANCH.match(branch)
    if m:
        for st in runs:
            name = st.get("run")
            if isinstance(name, str) and m.group(1).startswith(name + "-") and isinstance(st.get("part_dir"), str):
                phase = _phase_of_part(st["part_dir"])
                if state._MILESTONE.match(os.path.basename(os.path.dirname(os.path.dirname(phase)))):  # a heal's part is in no phase
                    return phase, _subproject_of(phase)
    return None, None


def _subproject_of(phase):
    """The subproject a phase folder sits in (`.apex/subprojects/<name>/milestones/<milestone>/phases/<phase>`), or None at the root."""
    parts = os.path.normpath(phase).split(os.sep)
    return parts[-5] if parts[-7:-5] == [state.PLAN_DIR, "subprojects"] else None


def _phase(cwd, runs):
    """(phase folder or None, subproject, candidates)."""
    root = state.plan_root(cwd)
    found, sub = _phase_of_branch(_branch(cwd), root, runs)
    if found:
        return found, sub, []
    r = state.resolve(cwd)
    return r["phase_dir"], r["subproject"], [os.path.basename(c) for c in r["candidates"]]


def _phase_info(phase, sub, cwd):
    milestone = os.path.basename(os.path.dirname(os.path.dirname(phase)))
    parts = [str(p) for p in state.subphases(phase)]
    s = state.summary({"phase_dir": phase, "subphases": parts}, cwd)
    stage = s["stage"] or state.last_stage(phase)
    return s["project"], {"name": os.path.basename(phase), "dir": phase, "milestone": milestone, "stage": stage, "part": s["part"],
                          "parts": s["parts"], "branch": s["branch"] or "apex/%s%s-%s" % (sub + "/" if sub else "", milestone, os.path.basename(phase)),
                          "progress": stages.progress(stage, s["part"], s["parts"]) if stage else None}


def _roadmap(cwd, phase, sub):
    root = state.plan_root(cwd)
    scope = state.scope_root(root, sub)
    milestone = os.path.basename(os.path.dirname(os.path.dirname(phase))) if phase else state.current_milestone(scope)
    rows = []
    for p in state.phases(scope, milestone) if milestone else []:
        stage = state.last_stage(p)
        rows.append({"name": p.name, "stage": stage, "open": stage not in state.CLOSED_STAGES, "current": bool(phase) and p.name == os.path.basename(phase),
                     "parts": [{"name": x.name, "stage": state.last_stage(x)} for x in state.subphases(p)]})
    return rows


def _workers(st):
    raw = st.get("workers") if isinstance(st.get("workers"), dict) else {}
    out = []
    for w in raw.values():
        if isinstance(w, dict):
            out.append({k: w.get(k) for k in ("unit", "role", "agent", "model", "state", "line", "started", "worktree")}
                       | {"released": bool(w.get("released")), "asking": bool(w.get("asking"))})
    out.sort(key=lambda w: (w["started"] or 0, w["unit"] or ""))
    return out


def _run(top, st):
    if st is None:
        return None
    args = st.get("args") if isinstance(st.get("args"), dict) else {}
    waves = [{"n": w.get("n"), "tasks": [t["id"] for t in w.get("tasks") or [] if isinstance(t, dict) and isinstance(t.get("id"), str)]}
             for w in (args.get("waves") if isinstance(args.get("waves"), list) else []) if isinstance(w, dict)]
    return {"run": st.get("run"), "part": os.path.basename(st.get("part_dir") or ""), "state": st.get("state"), "alive": run_mod.running(top, st),
            "step": st.get("step"), "started": st.get("started"), "result": st.get("result"), "waves": waves, "workers": _workers(st)}


def _activity(phase, runs, top):
    folder = run_mod.runs_folder(top)
    items = []
    for d in [phase] + [str(p) for p in state.subphases(phase)]:
        part = "" if _same(d, phase) else " (%s)" % os.path.basename(d)
        for row in state.read_rows(state.phase_paths(d)["audit"]):
            kind, detail = row.get("kind", ""), " ".join(row.get("detail", "").split())
            if kind == "author":  # who took the phase in a team project: an identity, not an event
                continue
            text = {"stage": "stage %s" % detail, "evidence": "checks %s%s" % ("passed" if row.get("rc") == "0" else "failed (rc %s)" % row.get("rc"),
                                                                              " at %s" % row["sha"][:7] if row.get("sha") else ""),
                    "round": "round %s" % detail}.get(kind, "%s %s" % (kind, detail))
            if row.get("date"):
                items.append({"at": row["date"], "kind": kind, "text": text + part})
    for st in runs:
        name = st.get("run")
        if isinstance(st.get("started"), (int, float)):
            items.append({"at": _iso(st["started"]), "kind": "run", "text": "wave run %s started" % name})
        for w in _workers(st):
            if isinstance(w["started"], (int, float)):
                items.append({"at": _iso(w["started"]), "kind": "worker",
                              "text": "%s started (%s, %s)" % (w["unit"], w["role"] or "?", w["model"] or w["agent"] or "?")})
        result = st.get("result") if isinstance(st.get("result"), dict) else None
        if result and result.get("status"):
            path = os.path.join(folder, name, "state.json")
            when = os.path.getmtime(path) if os.path.isfile(path) else None
            if when:
                items.append({"at": _iso(when), "kind": "run", "text": "wave run %s %s%s" % (name, result["status"],
                                                                                            ": " + result["why"] if result.get("why") else "")})
    order = {id(x): i for i, x in enumerate(items)}  # rows of one second keep the order they were written in, newest first
    items.sort(key=lambda x: (x["at"], order[id(x)]), reverse=True)
    return items[:ACTIVITY]


def _cost(top, phase, st):
    projects = cost.projects_dir()
    workers = {}
    for w in _workers(st) if st else []:
        tokens = cost._folder_tokens(projects, w["worktree"]) if w["worktree"] else None
        usd = None
        if tokens:
            priced = [cost.price(m, t) for m, t in tokens.items()]
            usd = round(sum(priced), 4) if all(p is not None for p in priced) else None
        workers[w["unit"]] = {"usd": usd, "tokens": sum(sum(t.values()) for t in tokens.values()) if tokens else None}
    try:
        c = cost.phase_cost(run_mod.runs_folder(top), state.sessions_dir(top), phase, os.path.relpath(phase, str(state.plan_root(phase).parent)),
                            env_sid=os.environ.get("CLAUDE_CODE_SESSION_ID") or None)
        whole = {"usd": c["total"]["usd"], "unread": c["total"]["unread"]}
    except Exception as e:  # noqa: BLE001 - the phase's figure is a bonus; a reader that fails leaves it null, never the worker figures
        whole = {"usd": None, "unread": ["phase: %s" % (str(e).splitlines() or [type(e).__name__])[0]]}
    return {"workers": workers, "phase": whole}


def _pr_view(row, f):
    """What the sidebar shows of one PR (`row` from `gh pr list`, `f` the facts `pr.read` gives) and what the owner may do there. Merge is
    offered on the owner's move with a check reported, every check that counts green and nothing owed to the gate; `--admin`
    (merge_needs_admin) only where the gate holds the PR for the owner, since the admin bypass would also skip what is still owed."""
    from apex.commands import pr
    gate_state, gate_text = f["gate"] or (None, "")
    sev = _GATE.match(gate_text or "")
    code, _ = pr.decide(f)
    what, why = pr.action(f)
    held = pr._held(f)
    open_ = f["state"] == "open"
    said = pr.GATE_TEXT.fullmatch(gate_text or "")
    reviewed = gate_state == "success" or (gate_state == "pending" and said is not None and pr._passed(re.sub(r"; ?owner merges$", "", said.group("what"))))
    ci_green = f["checks"][1] > 0 and not f["failed"] and not f["pending"] and not f["truncated"] and f["checks"][0] == f["checks"][1]
    return {"number": f["number"], "title": row.get("title"), "url": row.get("url"), "head_ref": row.get("headRefName"), "state": f["state"],
            "head": f["head"], "severity": sev.group(1) if sev else None, "tags": [t for t in sev.group(2).split(", ") if t] if sev else [],
            "gate": {"state": gate_state, "text": gate_text} if f["gate"] else None,
            "checks": {"passed": f["checks"][0], "total": f["checks"][1], "failed": f["failed"], "pending": f["pending"]},
            "armed": f["armed"], "merge_state": f["merge_state"], "owner": code == 3, "action": what, "why": why,
            "can_arm": open_ and not f["armed"] and not held and not f["failed"] and gate_state not in ("failure", "error"),
            "can_merge": open_ and code == 3 and ci_green and reviewed and f["merge_state"] != "DIRTY", "merge_needs_admin": held}


def _pr_entry(row):
    from apex.commands import pr  # only --prs needs it
    try:
        return _pr_view(row, pr.read(row["number"]))
    except Exception as e:  # noqa: BLE001 - one PR that cannot be read is said so, the others still show
        return {"number": row["number"], "title": row.get("title"), "url": row.get("url"), "error": (str(e).splitlines() or [type(e).__name__])[0]}


def _mine(rows, branch):
    """The rows of `gh pr list` whose head is the phase's branch or one of its parts' (`apex/<milestone>-<NN>` then `-` or `.`), in this
    repository: anyone may open a PR from a fork's branch of that name."""
    m = _PHASE_BRANCH.match(branch or "")
    if not m:
        return []
    prefix = re.compile(r"%s(?:[.-]|\Z)" % re.escape(branch[:m.end(3)]))
    return [x for x in rows if isinstance(x, dict) and x.get("isCrossRepository") is False and prefix.match(x.get("headRefName") or "")]


def _prs(cwd, info):
    """(list, None) or (None, why)."""
    where = gh.origin(cwd)
    if where is None:
        return None, "the origin of this checkout is not a GitHub repository"
    try:
        r = subprocess.run([sysutil.program("gh"), "pr", "list", "--repo", "%s/%s" % where, "--state", "open", "--limit", "100",
                            "--json", "number,title,url,headRefName,isCrossRepository"],
                           cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
    except (OSError, subprocess.TimeoutExpired) as e:
        return None, "gh did not run: %s" % e
    if r.returncode:
        return None, "gh pr list failed: %s" % (r.stderr.strip().splitlines() or ["no output"])[-1]
    rows = _mine(json.loads(r.stdout or "[]"), info["branch"])
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
        return list(ex.map(_pr_entry, rows)), None


def main(argv):
    flags = set(argv)
    if flags - {"--cost", "--prs"} or len(flags) != len(argv):
        sys.stderr.write(USAGE)
        return 2
    cwd = os.getcwd()
    try:
        top = config.main_checkout(cwd)
        runs = _states(top)
        phase, sub, candidates = _phase(cwd, runs)
        out = {"project": None, "phase": None, "candidates": candidates, "roadmap": _roadmap(cwd, phase, sub), "run": None, "activity": [],
               "cost": None, "prs": None}
        if phase is None:
            out["project"] = state.summary({"phase_dir": None}, cwd)["project"]
        else:
            out["project"], out["phase"] = _phase_info(phase, sub, cwd)
            mine = [st for st in runs if isinstance(st.get("part_dir"), str) and _inside(st["part_dir"], phase)]
            newest = mine[-1] if mine else None  # all_states sorts oldest first
            out["run"] = _run(top, newest)
            out["activity"] = _activity(phase, mine, top)
            if "--cost" in flags:
                out["cost"] = _cost(top, phase, newest)
            if "--prs" in flags:
                out["prs"], why = _prs(cwd, out["phase"])
                if why:
                    out["prs_error"] = why
    except (config.ConfigError, state.StateError) as e:
        sys.stderr.write("apex panel: %s\n" % e)
        return 2
    print(json.dumps(out, sort_keys=True))
    return 0
