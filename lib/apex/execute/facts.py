"""What a finished part left, in one short fixed shape: `apex wave --part-dir D --facts`.

The part report and the pull request body at the close read the same facts from the part's runs and the part's audit file; this prints
them once, in the order the report fills them, so nobody pipes `apex wave --run R --json` through a one-liner of their own. Exit as `apex wave --run R` does for the part's newest run or, when that one
ended done without a gate or a merge, for the last run that has one: 0 the gate passes, 1 it fails, 2 there is nothing to say (no run of the part, or no evidence row).

The lines, always all of them (`none` when empty):
  part <folder>: <state of the newest run> (run <R>), rounds <used>/<cap>
  gate: <pass|fail|none>[ (the branch is at <tip>)][: <why>]: <the evidence line>
  runs: each run with its counts of findings, or `review: not run` when no review pass of it ended
  criteria: how many were checked, and each one not met or unproven with its evidence (`not run (no review)` when no run was reviewed;
      the same for `consider` and `to file`, and `not run (no executor report)` for `outside` when no executor's report was read: a count taken
      from nothing is never printed as zero)
  consider: the reviewer's items that were not fixed
  outside: the items the executors, fixers and resolvers reported outside their task, also when the attempt did not merge
  to file: the reviewers' large items. Each item of both lists ends with the key of the `filed: <where> - <KEY>` entry of the part's `stage`
      rows (entries are separated by `;`, a key is 42, #42, VIT-42 or owner/repo#42), or with `not filed`
  not run: what the runs say they could not do (their `gaps`), and what each merged executor or fixer lists in `could_not_run` of its kept report,
      as `<unit>: <item>`
  tried: one entry per fix round the runs spent (`<used>/<cap>: <why>`), `none` when no round ran
  protected: the protected paths the part's final merge changed, `none` when it changed none
The facts of a run are `integrate._kept`'s: the same ones `apex wave --run R --json` has. Imports the standard library, apex.state,
apex.plan_step, execute.integrate and execute.report.
"""
import os
import re

from apex import plan_step, state
from apex.execute import integrate, report
from apex.execute.base import WaveError

FILED = re.compile(r"filed: (\S.*) - (\S+)\s*\Z")  # one entry; `_filed` checks the key
REPO = re.compile(r"[\w.-]+/[\w.-]+(?=#)")  # what a key in another repository has before its `#42`
REVIEWED = ("fix", "owner", "done")  # the `wave findings` results that end a review pass, as `integrate._kept` counts them
GROUPS = ("reported", "fixed", "consider", "note", "dismissed")


def _same(a, b):
    def real(p):
        try:
            return os.path.realpath(plan_step.resolve(p))
        except plan_step.CannotRun:
            return os.path.realpath(str(p))
    return bool(a) and bool(b) and real(a) == real(b)


def _count(found, group):
    v = found.get(group)
    return v if isinstance(v, int) else len(v or [])


def _filed(rows):
    """{where: key} of the `filed:` entries of the `stage` rows. An entry ends at `;`, at the next `filed:` or at the end of the text; one that cannot be read is skipped alone."""
    found = {}
    for r in rows:
        for entry in re.split(r";|(?=\bfiled: )", r.get("detail", "")) if r.get("kind") == "stage" else ():
            m = FILED.search(entry)
            if m and state._ISSUE.match(REPO.sub("", m.group(2), count=1)):
                found[m.group(1)] = m.group(2)
    return found


def _keyed(o, filed):
    """`where - what - fix [KEY]` of one outside item: the key a stage row filed it under, or `not filed`."""
    key = filed.get(o.get("where"), "not filed")
    return "%s - %s - %s [%s]" % (integrate._oneline(o.get("where"), 160), integrate._oneline(o.get("what"), 160), integrate._oneline(o.get("fix"), 160), key)


def _not_run(top, run, unit):
    """`<unit>: <item>` of each check the kept report of `unit` says it could not run."""
    rep = report.read_report_json(report.recorded_file(top, run, unit, ""))
    items = rep.get("could_not_run") if isinstance(rep, dict) else "its report was not kept"
    return ["%s: %s" % (unit, x) for x in (items if isinstance(items, list) else [items] if items else [])]


def build(top, part_dir, states, steps_of):
    """(exit code, text) of the part `part_dir`. `states` are the runs' state files, oldest first; `steps_of(run)` the calls a run recorded."""
    mine = [st for st in states if _same(st.get("part_dir"), part_dir)]
    if not mine:
        raise WaveError("no run of %s (`apex wave list`): there is nothing a part left" % part_dir)
    newest = mine[-1]
    steps = {st["run"]: steps_of(st["run"]) for st in mine}
    # a newest run that ended done with no gate and no merge (a clean close) leaves the last run that has one standing; one that failed, was cut or still runs decides
    gated = newest if newest.get("state") != "done" else next((st for st in reversed(mine) if any(
        r.get("step") == "integrate" and ((r.get("args") or {}).get("final") or (r.get("result") or {}).get("merged")) for r in steps[st["run"]])), newest)
    at = None  # the parts of a phase share its branch: once another part or the close moved it in the same checkout, the tip is no longer this part's
    where = (gated.get("args") or {}).get("checkout")  # each repository of a phase has the branch under the same name
    if any(st.get("branch") == gated.get("branch") and _same((st.get("args") or {}).get("checkout"), where) and not _same(st.get("part_dir"), part_dir)
           and any(r.get("step") == "integrate" and ((r.get("result") or {}).get("merged") or (r.get("result") or {}).get("moved")) for r in steps_of(st["run"]))
           for st in states[states.index(gated) + 1:]):
        at = next(((r.get("result") or {}).get("head") for r in reversed(steps[gated["run"]]) if r.get("step") == "integrate" and (r.get("args") or {}).get("final")), None)
    code, gate = integrate.run_summary(part_dir, gated["run"], steps[gated["run"]], gated, at)
    rows = state.read_rows(state.phase_paths(part_dir)["audit"])
    filed = _filed(rows)
    kept = {st["run"]: integrate._kept(top, steps[st["run"]], gate["head"], st["run"]) for st in mine}
    result = newest.get("result") if isinstance(newest.get("result"), dict) else {}
    state_word = "running" if newest.get("state") == "active" else newest.get("state")
    out = ["part %s: %s (run %s), rounds %s" % (os.path.basename(os.path.normpath(part_dir)), state_word, newest["run"], gate["rounds"] or "unknown")]
    if newest.get("state") not in ("active", "done") and result.get("why"):
        out[0] += ": " + integrate._oneline(result["why"], 160)
    moved = " (the branch is at %s)" % gate["tip"][:8] if gate.get("tip") else ""
    out.append("gate: %s%s%s: %s" % (gate["gate"], moved, ": " + integrate._oneline(gate["why"], 160) if gate["why"] else "", gate["evidence_line"] or "no evidence row"))
    reviewed = [st for st in mine if any(r.get("step") == "findings" and (r.get("result") or {}).get("next") in REVIEWED for r in steps[st["run"]])]
    merged = {run: list(dict.fromkeys((r.get("args") or {}).get("unit") for r in calls if r.get("step") == "report" and (r.get("result") or {}).get("next") == "merge"))
              for run, calls in steps.items()}
    read = any(r.get("step") == "report" and isinstance((r.get("result") or {}).get("outside"), list) for calls in steps.values() for r in calls)
    runs = ["%s (%s)" % (st["run"], ", ".join("%s %d" % (g, _count(kept[st["run"]]["findings"], g)) for g in GROUPS) if st in reviewed else "review: not run")
            for st in mine]
    out.append("runs: %s" % "; ".join(runs))
    criteria, consider, outside, to_file, gaps, tried, protected = {}, [], [], [], [], [], []
    for st in mine:
        k = kept[st["run"]]
        criteria.update({c["id"]: c for c in k["criteria"]})
        consider += k["findings"]["consider"]
        outside += k["outside"]
        to_file += k["findings"]["outside"]
        gaps += [g for g in k["gaps"] + [x for unit in merged[st["run"]] for x in _not_run(top, st["run"], unit)] if g not in gaps]
        tried += k["tried"]
        protected += [p for p in k["protected"] if p not in protected]
    if reviewed:
        out.append("criteria: %d checked, %d not met" % (len(criteria), sum(1 for c in criteria.values() if c.get("met") != "yes")))
        out += ["  %s %s: %s" % (c["id"], c.get("met"), integrate._oneline(c.get("evidence"), 160)) for c in criteria.values() if c.get("met") != "yes"]
    else:
        out.append("criteria: not run (no review)")
    for label, items, text, ran, why in (("consider", consider, lambda f: "%s:%s [%s] %s" % (f.get("file"), f.get("line"), f.get("severity"), integrate._oneline(f.get("claim"), 160)),
                                          reviewed, "no review"),
                                         ("outside", outside, lambda o: _keyed(o, filed), read, "no executor report"),
                                         ("to file", to_file, lambda o: _keyed(o, filed), reviewed, "no review")):
        if not ran:
            out.append("%s: not run (%s)" % (label, why))
            continue
        seen = []
        for it in items:
            line = text(it)
            if line not in seen:
                seen.append(line)
        out.append("%s (%d):" % (label, len(seen)) if seen else "%s: none" % label)
        out += ["  " + line for line in seen]
    out.append("not run: %s" % ("; ".join(integrate._oneline(g, 160) for g in gaps) or "none"))
    out.append("tried: %s" % ("; ".join(integrate._oneline(x, 100) for x in tried) or "none"))
    out.append("protected: %s" % (", ".join(integrate._oneline(x, 100) for x in protected) or "none"))
    return code, "\n".join(out) + "\n"
