#!/usr/bin/env python3
r"""The closing run's loop (`apex wave close`, lib/apex/execute/run.py `close_review` and `spend`, execute/integrate.py `fix_round`, commands/wave.py): the one review of a phase
reviews, fixes, runs the CI gate (which pushes), re-checks, bounded by `rounds` counted from the close run's own steps; a council seat that ends failed is relaunched once on Claude.

The toy world and its fake `orca` are wave_run_world.py's. A part run ends after its gate (test_wave_run_core.py), so each case first runs the part, then closes the phase.

Seen red on the code before it (the close's pass found a finding and a part run reviewed):
  FAIL: a finding fixed in the close: the close run is done -> got needs-owner: 'the closing review found findings to fix on <head>: ...'
  FAIL: a part's rounds are not the close's: the close run is done -> got failed: 'rounds exhausted (3/3): ...' (the phase's audit.tsv holds the part's 2)
  FAIL: a finding back on every pass: the close ends needs-owner naming r4-F1 -> got needs-owner without the id ('the closing review found findings to fix')
  FAIL: a close fix whose CI stays red: the close run is needs-owner, exit 3 -> got failed, exit 1: 'rounds exhausted (3/3)' (spend counted the phase's audit.tsv)
  FAIL: a council seat that fails once: its second launch is on claude -> got [('antigravity', 'gemini-4-neon'), ('antigravity', 'gemini-4-neon')]
  FAIL: one end mail after the arm: got ['[01-alpha] run ... done'], want ['[01-alpha] close done']
  FAIL: an update with nothing to fix runs the gate: got [{'update': True}], want [{'update': True}, {'final': True}]
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import helpers  # noqa: E402
import test_wave_prepare as wp  # noqa: E402
import wave_run_world as wr  # noqa: E402

ROOT = helpers.ROOT
sys.path.insert(0, os.path.join(ROOT, "lib"))
from apex.core import rounds  # noqa: E402

for k in [k for k in os.environ if k.startswith("GIT_")]:
    del os.environ[k]

s = helpers.Suite()

FINDING = {"id": "F1", "file": "src/a.py", "line": 1, "claim": "a.py drops the last row", "evidence": "line 1", "severity": "medium"}


def fixing(n, **extra):
    """The fixer `fix-n` of a close: it commits `src/a.py` with the finding `r<n>-F1` of the pass before."""
    return dict({"mode": "ok", "files": {"src/a.py": "fixed %d " % n}, "findings": ["r%d-F1" % n]}, **extra)


def close_world(recipe=("true",), units=None, tasks=None, files=None):
    w = wr.world(tasks=tasks or [wp.task("T1", 1, ["src/a.py"])], recipe=recipe, behave={"units": units or {}, "files": files or wr.FILES})
    r = w.run(root=ROOT)
    m = wr.line_of(r)
    s.ok("the part run is done before the close", bool(m) and m.group(2) == "done", "exit %d, %r %r" % (r.returncode, r.stdout[-200:], r.stderr[-200:]))
    return w


def close(w, *flags):
    r = helpers.apex(w.cwd, "wave", "close", "--phase", w.part, *flags, env=w.env())
    runs = [x for x in w.runs() if (w.state(x).get("args") or {}).get("from") == "close"]
    st = w.state(runs[-1]) if runs else {}
    return r, st


def case_fix(S):
    """One finding is fixed inside the close: fixer, the gate, one re-check (never a second council), the run is done."""
    w = close_world(units={"r1": {"mode": "ok", "findings": [FINDING]}, "fix-1": fixing(1)})
    try:
        before = len(w.starts())
        r, st = close(w)
        S.eq("a finding fixed in the close: the close run is done", ((st.get("result") or {}).get("status"), (st.get("result") or {}).get("why", "")[:80]), ("done", (st.get("result") or {}).get("why", "")[:80]))
        S.eq("a finding fixed in the close: the units after the part run", [x["unit"] for x in w.starts()][before:], ["r1", "fix-1", "r2-recheck"])
        S.eq("a finding fixed in the close: one round spent, in the run's own steps", len(w.steps(st["run"], "fix-round")) if st else None, 1)
    finally:
        wr._cleanup_world(w)


def case_open_finding(S):
    """A finding the fixer refused, with its reason, does not hold the others back: the re-check is told of it and judges it, and one it still holds is fixed in the next round.
    The record keeps the refused row, never as fixed. Seen red while the findings check refused all the commits:
      FAIL: a refused finding: the units: got ['r1', 'fix-1', 'fix-2', 'fix-3'], want ['r1', 'fix-1', 'r2-recheck', 'fix-2', 'r3-recheck']"""
    why = "r1-F2 is as the plan asks"
    w = close_world(units={"r1": {"mode": "ok", "findings": [FINDING, dict(FINDING, id="F2", claim="a.py keeps a stale row")]}, "fix-1": fixing(1, reason=why),
                           "r2-recheck": {"mode": "ok", "findings": [dict(FINDING, id="r1-F2", claim="a.py keeps a stale row")], "criteria": [{"id": "r1-F2", "met": "no", "evidence": "line 1"}]},
                           "fix-2": fixing(2, findings=["r2-r1-F2"])})
    try:
        before = len(w.starts())
        r, st = close(w)
        S.eq("a refused finding: the close run is done", (st.get("result") or {}).get("status"), "done")
        S.eq("a refused finding: the units", [x["unit"] for x in w.starts()][before:], ["r1", "fix-1", "r2-recheck", "fix-2", "r3-recheck"])
        read = lambda *path: open(os.path.join(*path), encoding="utf-8").read() if os.path.exists(os.path.join(*path)) else ""
        text = read(w.common, "apex", "runs", st["run"], "briefs", "_review-r2-recheck.md")
        fixed, _, left = text.partition("The fixer changed nothing for the findings below")
        S.ok("a refused finding: the re-check's brief lists it apart, with the reason", "r1-F1" in fixed and "r1-F2" not in fixed and "r1-F2" in left and why in left, text[:900])
        rows = {f["id"]: f for f in json.loads(read(w.part, "research", "close-record.json") or '{"findings": []}')["findings"]}
        S.eq("a refused finding: the record's rows", {i: f["disposition"] for i, f in rows.items()}, {"r1-F1": "fix", "r1-F2": "dismiss", "r2-r1-F2": "fix"})
        gone = rows.get("r1-F2", {}).get("why", "")
        S.ok("a refused finding: its row says where it went on, and neither its text nor the reason", "r2-r1-F2" in gone and why not in gone and "stale row" not in gone, gone)
    finally:
        wr._cleanup_world(w)


def case_low_after_fix(S):
    """A fix that takes the last path above low out of the diff leaves a parcel that owes no seat; its re-check is still seated, judges the finding the fixer refused, and the record passes.
    Seen red while a low parcel got no re-check:
      FAIL: low after the fix, refusal upheld: the units: got ['r1', 'fix-1'], want ['r1', 'fix-1', 'r2-recheck']
      FAIL: low after the fix, refusal upheld: exit 0 and the record is valid -> exit 1
    and, with a re-check on a low parcel only for a refused finding:
      FAIL: low after the fix, refusal overturned: the units: got ['r1', 'fix-1', 'r2-recheck', 'fix-2'], want ['r1', 'fix-1', 'r2-recheck', 'fix-2', 'r3-recheck']
    The brief of that re-check names the file the fix removed, though it no longer differs from the default branch. Seen red while it listed only files that do:
      FAIL: low after the fix, refusal upheld: the re-check's brief names the removed file -> <from>..<to>, the commits of a fix only The default branch was merged in after this run's base: ...
            Review only these files of the diff: none."""
    both, doc = ["src/new.py", "docs/x.md"], ["docs/x.md"]
    f1, f2 = dict(FINDING, file="src/new.py", severity="high"), dict(FINDING, id="F2", file="docs/x.md", severity="high")
    said = lambda met, **kw: dict({"mode": "ok", "looked_at": doc, "criteria": [{"id": "r1-F2", "met": met, "evidence": "line 1"}]}, **kw)
    for label, units, want in (
            ("upheld", {"r2-recheck": said("yes")}, ["r1", "fix-1", "r2-recheck"]),
            ("overturned", {"r2-recheck": said("no", findings=[dict(f2, id="r1-F2")]), "fix-2": {"mode": "ok", "files": {"docs/x.md": "fixed "}, "findings": ["r2-r1-F2"]},
                            "r3-recheck": {"mode": "ok", "looked_at": doc}}, ["r1", "fix-1", "r2-recheck", "fix-2", "r3-recheck"])):
        w = close_world(tasks=[wp.task("T1", 1, both)], files={"T1": {f: "x\n" for f in both}},
                        units=dict({"r1": {"mode": "ok", "looked_at": both, "findings": [f1, f2]},
                                    "fix-1": {"mode": "ok", "files": {"src/new.py": None}, "findings": ["r1-F1"], "reason": "r1-F2 is as the plan asks"}}, **units))
        try:
            before = len(w.starts())
            r, st = close(w)
            S.eq("low after the fix, refusal %s: the close run is done" % label, (st.get("result") or {}).get("status"), "done")
            S.eq("low after the fix, refusal %s: the units" % label, [x["unit"] for x in w.starts()][before:], want)
            with open(os.path.join(w.common, "apex", "runs", st["run"], "briefs", "_review-r2-recheck.md"), encoding="utf-8") as f:
                diff = f.read().split("\n## DIFF\n")[1].split("\n## ")[0]
            S.ok("low after the fix, refusal %s: the re-check's brief names the removed file -> %s" % (label, " ".join(diff.split())[:300]), "\n- src/new.py\n" in diff + "\n" and "The default branch was merged in" not in diff)
            S.ok("low after the fix, refusal %s: the parcel ends low" % label, [x for x in r.stdout.splitlines() if x.startswith("Parcel: ")][-1].startswith("Parcel: low"), r.stdout[:400])
            S.ok("low after the fix, refusal %s: exit 0 and the record is valid -> exit %d" % (label, r.returncode), r.returncode == 0 and "record: valid" in r.stdout, r.stdout[-500:])
        finally:
            wr._cleanup_world(w)


def case_owner_open(S):
    """A close whose gate could not run after a fix (HEAD moves under it) names the finding still open.
    Seen red: FAIL: the gate could not run: the end names r1-F1: verify could not run (exit 2): evidence ..."""
    move = "python3 -c \"import os,subprocess; os.path.exists('BAD') and subprocess.check_call(['git','commit','--allow-empty','-q','-m','moved'])\""
    w = close_world(recipe=(move,), units={"r1": {"mode": "ok", "findings": [FINDING]}, "fix-1": fixing(1, files={"src/a.py": "fixed ", "BAD": "1 "})})
    try:
        _, st = close(w)
        why = (st.get("result") or {}).get("why") or ""
        S.ok("the gate could not run: the end names r1-F1: %s" % why[:60], why.startswith("open: r1-F1; verify could not run"))
    finally:
        wr._cleanup_world(w)


def case_own_rounds(S):
    """A part that spent 2 of the 3 rounds leaves the close its own 3. Red before: `rounds exhausted (3/3)` (the phase's audit.tsv counted)."""
    w = close_world(units={"r1": {"mode": "ok", "findings": [FINDING]}, "fix-1": fixing(1)})
    try:
        rounds.record(w.part, "use", "part round one")
        rounds.record(w.part, "use", "part round two")
        r, st = close(w)
        S.eq("a part's rounds are not the close's: the close run is done", (st.get("result") or {}).get("status"), "done")
        S.ok("a part's rounds are not the close's: the audit.tsv of the phase got no row from the close",
             sum(1 for row in open(os.path.join(w.part, "audit.tsv"), encoding="utf-8") if "\tround\t" in row and "use" in row) == 2 if os.path.exists(os.path.join(w.part, "audit.tsv")) else False, "")
    finally:
        wr._cleanup_world(w)


def case_every_pass(S):
    """The same finding on every pass: three fixes, then needs-owner naming the id still open."""
    units = {"r1": {"mode": "ok", "findings": [FINDING]}}
    for n in range(1, 4):
        units["fix-%d" % n] = fixing(n)
        units["r%d-recheck" % (n + 1)] = {"mode": "ok", "findings": [FINDING]}
    w = close_world(units=units)
    try:
        r, st = close(w)
        res = st.get("result") or {}
        S.eq("a finding back on every pass: needs-owner, exit 3", (res.get("status"), r.returncode), ("needs-owner", 3))
        S.ok("a finding back on every pass: the close ends naming r4-F1 and the rounds -> %r" % res.get("why"), "r4-F1" in (res.get("why") or "") and "3/3" in (res.get("why") or ""))
        S.eq("a finding back on every pass: three fixers, no fourth", [x["unit"] for x in w.starts() if x["unit"].startswith("fix")], ["fix-1", "fix-2", "fix-3"])
    finally:
        wr._cleanup_world(w)


def case_retries_spent(S):
    """A fixer whose attempts fail spends the rounds that are left: the end names the finding still open too.
    Seen red: FAIL: a fixer that fails until the rounds are spent: the end names r1-F1 -> 'rounds exhausted (3/3): fix-1 wrong-base: HEAD is not the base'"""
    w = close_world(units={"r1": {"mode": "ok", "findings": [FINDING]}, "fix-1": "wrong-base"})
    try:
        _, st = close(w)
        res = st.get("result") or {}
        S.ok("a fixer that fails until the rounds are spent: the end names r1-F1 -> %r" % res.get("why"),
             res.get("status") == "needs-owner" and (res.get("why") or "").startswith("rounds exhausted (3/3) (open: r1-F1): "))
    finally:
        wr._cleanup_world(w)


def case_ci_red(S):
    """A close fix whose gate stays red: the finding's fix spends one review round, then each repair of the red gate spends the mechanical limit (2) and the run ends needs-owner
    naming the failure. Red while the first red gate after a finding's fix was charged to the review rounds:
      FAIL: a close fix whose CI stays red: one review round, two mechanical granted and one refused: got [False, False, True, True, True], want [False, True, True, True]"""
    red = lambda n: {"mode": "ok", "files": {"BAD": "still red %d\n" % n}}
    w = close_world(recipe=(wr.BAD,), units={"r1": {"mode": "ok", "findings": [FINDING]}, "fix-1": dict(fixing(1), files={"src/a.py": "fixed 1 ", "BAD": "1\n"}), "fix-2": red(2), "fix-3": red(3), "fix-4": red(4)})
    try:
        r, st = close(w)
        res = st.get("result") or {}
        S.eq("a close fix whose CI stays red: the close run is needs-owner, exit 3", (res.get("status"), r.returncode), ("needs-owner", 3))
        S.ok("a close fix whose CI stays red: the reason names the rounds and open finding -> %r" % res.get("why"),
             "mechanical limit exhausted (2/2)" in (res.get("why") or "") and "the gate failed" in (res.get("why") or ""))
        S.ok("a close fix whose CI stays red: the stop names the finding still open", "(open: r1-F1)" in (res.get("why") or ""), res.get("why"))
        S.eq("a close fix whose CI stays red: one review round, two mechanical granted and one refused", [x["args"]["mechanical"] for x in w.steps(st["run"], "fix-round")] if st else None,
             [False, True, True, True])
    finally:
        wr._cleanup_world(w)


def case_resolved_update_base(S):
    """The close reviews from the default branch's merge-base after the pre-merge, also when that merge conflicted and a resolver's branch brought the default branch in
    (that merge's result has no `base`). Red before: FAIL: a resolved pre-merge: the close reviews from the new merge-base -> got the first commit, want the default branch's tip"""
    from apex.execute import run as run_mod
    repo = helpers.mkdtemp("apex-closebase-")
    helpers.git(repo, "init", "-q")
    helpers.write(repo, "a.txt", "1\n")
    helpers.git(repo, "add", "a.txt")
    helpers.git(repo, "commit", "-qm", "first")
    first = helpers.git(repo, "rev-parse", "HEAD").strip()
    helpers.git(repo, "checkout", "-qb", "phase")
    helpers.write(repo, "p.txt", "p\n")
    helpers.git(repo, "add", "p.txt")
    helpers.git(repo, "commit", "-qm", "phase work")
    helpers.git(repo, "checkout", "-q", "master")
    helpers.write(repo, "m.txt", "m\n")
    helpers.git(repo, "add", "m.txt")
    helpers.git(repo, "commit", "-qm", "incoming")
    tip = helpers.git(repo, "rev-parse", "HEAD").strip()
    helpers.git(repo, "update-ref", "refs/remotes/origin/master", tip)
    helpers.git(repo, "checkout", "-q", "phase")
    r = object.__new__(run_mod.Run)
    r.top, r.args, r.head = repo, {"base": first}, helpers.git(repo, "rev-parse", "HEAD").strip()
    r.st = {}
    r.at = lambda *a, **k: None
    seen = []
    r.review = lambda: seen.append(r.args["base"])

    def resolved(branches, update=False, final=False):  # the resolver's branch, merged by a later call that has no `base`
        if update:
            helpers.git(repo, "merge", "-q", "--no-ff", "-m", "resolved", "refs/remotes/origin/master")
            r.head = helpers.git(repo, "rev-parse", "HEAD").strip()
        return {"ok": True}
    r.merge = resolved
    real = run_mod.config.load
    run_mod.config.load = lambda *a, **k: {"project": {"default_branch": "master"}}
    try:
        r.close_review()
    finally:
        run_mod.config.load = real
    S.eq("a resolved pre-merge: the close reviews from the new merge-base", seen, [tip])


def case_update_cut(S):
    """A close cut inside `wave merge --update` holds the head it started from, so the resume, with HEAD already past the update, gates the merged head before the review.
    Seen red while the step was saved before `close_before`:
      FAIL: a close cut in its update, resumed: got [{'update': True}, 'review'], want [{'update': True}, {'final': True}, 'review']"""
    from apex.execute import run as run_mod
    repo = helpers.toy_repo()
    disk, calls = {}, []

    def closing(st, merge):
        r = object.__new__(run_mod.Run)
        r.top, r.args, r.st = repo, {"base": "b"}, st
        r.save = lambda: (disk.clear(), disk.update(json.loads(json.dumps(r.st))))
        r.review = lambda: calls.append("review")
        r.merge = merge
        r.close_review()

    def cut(branches, update=False, final=False):
        helpers.git(repo, "commit", "-q", "--allow-empty", "-m", "the update")
        raise KeyboardInterrupt
    try:
        closing({}, cut)
    except KeyboardInterrupt:
        pass
    saved = run_mod.integrate.update_base
    run_mod.integrate.update_base = lambda *a, **k: "b"
    try:
        closing(json.loads(json.dumps(disk)), lambda branches, update=False, final=False: calls.append({"update": True} if update else {"final": True}))
    finally:
        run_mod.integrate.update_base = saved
    S.eq("a close cut in its update, resumed", calls, [{"update": True}, {"final": True}, "review"])


def case_update_pushed(S):
    """The update moved HEAD and the review found nothing to fix: the gate runs on the merged head, which pushes it; with no move, or when a fix's final merge already ran, no
    merge is added. Red before: FAIL: an update with nothing to fix runs the gate: got [{'update': True}], want [{'update': True}, {'final': True}]"""
    from apex.execute import run as run_mod
    repo = helpers.mkdtemp("apex-closepush-")
    helpers.git(repo, "init", "-q")
    helpers.write(repo, "a.txt", "1\n")
    helpers.git(repo, "add", "a.txt")
    helpers.git(repo, "commit", "-qm", "first")
    first = helpers.git(repo, "rev-parse", "HEAD").strip()
    real = run_mod.config.load
    run_mod.config.load = lambda *a, **k: {"project": {"default_branch": "master"}}

    def case(moves, st=None):
        r = object.__new__(run_mod.Run)
        r.top, r.args, r.head = repo, {"base": first}, first
        r.st = {} if st is None else st
        r.at = lambda *a, **k: None
        calls = []

        def merge(branches, update=False, final=False):
            calls.append({k: True for k, v in (("update", update), ("final", final)) if v})
            if update and moves:
                r.head = "moved"
            return {"ok": True}
        r.merge = merge
        r.review = lambda: calls.append("review") or False
        run_mod.integrate.update_base = lambda *a, **k: first
        r.close_review()
        return calls
    saved = run_mod.integrate.update_base
    try:
        # Red before: FAIL: an update that moved HEAD gates the merged head before the review: got [{'update': True}, 'review', {'final': True}], want [{'update': True}, {'final': True}, 'review']
        S.eq("an update that moved HEAD gates the merged head before the review, so a gate fix is reviewed", case(True), [{"update": True}, {"final": True}, "review"])
        S.eq("no move: no extra merge", case(False), [{"update": True}, "review"])
        # Red before: FAIL: a resumed close keeps the head it started from: got [{'update': True}, 'review'], want [{'update': True}, {'final': True}, 'review']
        S.eq("a resume (HEAD already past the update) still gates the merged head", case(False, {"close_before": "older"}), [{"update": True}, {"final": True}, "review"])
    finally:
        run_mod.config.load = real
        run_mod.integrate.update_base = saved


def case_no_chat_of_orca(S):
    """A test started from a chat of Orca sees none of that chat's session variable, as on GitHub (issue 142).
    Seen red on the code before: FAIL: clean_env: no chat of Orca is taken over: got 'orca-outer', want None"""
    before = os.environ.get("ORCA_AGENT_SESSION_ID")
    os.environ["ORCA_AGENT_SESSION_ID"] = "orca-outer"
    try:
        S.eq("clean_env: no chat of Orca is taken over", helpers.clean_env().get("ORCA_AGENT_SESSION_ID"), None)
    finally:
        if before is None:
            del os.environ["ORCA_AGENT_SESSION_ID"]
        else:
            os.environ["ORCA_AGENT_SESSION_ID"] = before


def case_end_mail(S):
    """The close inside a live Orca terminal with `--orchestrator` sends one status, `<phase> is reviewed` or `the review of <phase> failed`, from its own terminal, after its last step; its body is the
    close's last line. The closing run's own `finish()` sends no `run <R> ...` mail, a part run still does. Two closes: one with a closing review (the toy's reviewers
    read too little for a medium parcel, so it ends failed: the mail says so) and a low parcel, which ends after the SKIP lines with no GitHub.
    Red before: FAIL: one end mail after the arm: got ['[01-alpha] run ... done'], want ['[01-alpha] close done']
    and while the title held the folder: FAIL: one end mail after the arm (low): the subjects: got ['[01-alpha] close done'], want ['Alpha is reviewed']"""
    docs = {"tasks": [wp.task("T1", 1, ["README.md"])], "files": {"T1": {"README.md": "docs\n"}}}
    for label, units, extra in (("reviewed", {"r1": {"mode": "ok", "findings": [FINDING]}, "fix-1": fixing(1)}, {}), ("low", {}, docs)):
        w = close_world(units=units, **extra)
        try:
            st = w.state_json()
            st.setdefault("terminals", {})["term_ext"] = {"title": "the owner's shell", "worktree": "path:elsewhere", "open": True}
            helpers.write(w.dir, "state.json", json.dumps(st))
            before = len(wr.sent(w, wr.ORCH))
            r = helpers.apex(w.cwd, "wave", "close", "--phase", w.part, "--orchestrator", wr.ORCH, env=w.env(ORCA_TERMINAL_HANDLE="term_ext"))
            got = wr.sent(w, wr.ORCH)[before:]
            phase = os.path.basename(w.part)
            last = [x for x in r.stdout.splitlines() if x.strip()][-1] if r.stdout.strip() else ""
            word = last.split(" ")[2].rstrip(":") if last.startswith("close %s " % phase) else None
            S.ok("one end mail after the arm (%s): the close ends with its last line" % label, word in ("done", "failed"), repr(last))
            S.eq("one end mail after the arm (%s): the subjects" % label, [m["subject"] for m in got], [{"done": "Alpha is reviewed", "failed": "the review of Alpha failed"}.get(word)])
            S.ok("one end mail after the arm (%s): its body is the close's last line, from its own terminal" % label,
                 len(got) == 1 and got[0]["sender"] == "term_ext" and got[0]["body"].strip() == last, "%r / %r" % (got, last))
            if label == "low":
                S.eq("one end mail after the arm (low): done, exit 0", (word, r.returncode, last), ("done", 0, last))
        finally:
            wr._cleanup_world(w)


def case_council_fallback(S):
    """A council seat that ends failed (quota) is relaunched once on Claude with `fallback` set; failing again ends the run failed."""
    crit = [wp.task("T1", 1, ["hooks/a.py"])]
    files = {"T1": {"hooks/a.py": "x\n"}}
    for label, modes, want in (("once", ["fail", "ok"], "done"), ("twice", ["fail", "fail"], "failed")):
        w = close_world(tasks=crit, files=files, units={"r1-review": modes})
        try:
            r, st = close(w)
            got = [(x["agent"], x["model"]) for x in w.starts() if x["unit"] == "r1-review"]
            S.eq("a council seat that fails %s: its launches" % label, got, [("antigravity", "gemini-4-neon-high"), ("claude", "sonnet")])
            S.eq("a council seat that fails %s: the close run ends %s" % (label, want), (st.get("result") or {}).get("status"), want)
            S.ok("a council seat that fails %s: `fallback` is set and says why" % label, "fail" in str((st.get("fallback") or {}).get("why")), str(st.get("fallback")))
        finally:
            wr._cleanup_world(w)


def case_council_start_unsure(S):
    """The council seat's start times out after it took effect: no Claude starts beside it, the close run pauses, and the resume takes the seat back.
    Seen red while a time-out was taken for a refusal:
      FAIL: council start timed out: its launches: got ['antigravity', 'claude'], want ['antigravity']"""
    w = close_world(tasks=[wp.task("T1", 1, ["hooks/a.py"])], files={"T1": {"hooks/a.py": "x\n"}})
    try:
        w.behave["start_unsure"] = {"r1-review": "timed out"}
        w.set_behave()
        _, st = close(w)
        seat = lambda: [x for x in w.starts() if x["unit"] == "r1-review"]
        S.eq("council start timed out: its launches", [x["agent"] for x in seat()], ["antigravity"])
        S.eq("council start timed out: the close run is paused", (st["state"], st.get("fallback")), ("active", None))
        w.run("--resume", st["run"], root=ROOT)
        st = w.state(st["run"])
        S.eq("council start timed out, resumed: done, one start, no fallback", (st["state"], [x["agent"] for x in seat()], st.get("fallback")), ("done", ["antigravity"], None))
        S.eq("council start timed out, resumed: the record has the seat Orca started", [(x["dispatch"], x["agent"], x["model"]) for x in st["workers"].values() if x["unit"] == "r1-review"],
             [(seat()[0]["dispatch"], "antigravity", "gemini-4-neon-high")])
    finally:
        wr._cleanup_world(w)


def case_council_usage_limit(S):
    """A council seat Orca parks at its usage limit (an `escalation`; text and payload of a real one, Orca 1.4.310): the seat is stopped and falls back to Claude at once, and the
    orchestrator is told once, with no reply asked of it. Seen red while an escalation was relayed as a question:
      FAIL: usage limit: the close run is done: got ('failed', 'r1-review waited past its question limit of 15 s and was stopped'), want ('done', ...)"""
    limit = {"mode": "ask", "type": "escalation", "subject": "Worker hit its usage limit", "question": "Error: Antigravity hit its usage limit.",
             "payload": {"taskId": "task_1", "handle": "structworker_1", "agent": "antigravity", "failureKind": "usageLimitReached", "orcaContinues": True}}
    w = close_world(tasks=[wp.task("T1", 1, ["hooks/a.py"])], files={"T1": {"hooks/a.py": "x\n"}}, units={"r1-review": [limit, "ok"]})
    try:
        r, st = close(w, "--orchestrator", wr.ORCH)
        res = st.get("result") or {}
        S.eq("usage limit: the close run is done", (res.get("status"), res.get("why")), ("done", res.get("why")))
        S.eq("usage limit: the seat's launches", [x["agent"] for x in w.starts() if x["unit"] == "r1-review"], ["antigravity", "claude"])
        told = [m for m in wr.sent(w, wr.ORCH) if "usage limit" in m["body"]]
        S.ok("usage limit: the orchestrator is told once, with Orca's text and no reply command -> %s" % told,
             len(told) == 1 and "Error: Antigravity hit its usage limit." in told[0]["body"] and "orchestration reply" not in told[0]["body"])
        S.eq("usage limit: no question is open for it", (st.get("relay"), [x["unit"] for x in st["workers"].values() if x.get("ask_since")]), ({}, []))
    finally:
        wr._cleanup_world(w)


def case_council_fallback_resume(S):
    """F10: on --resume after fallback, replaying the failed antigravity attempt returns False to advance to the Claude attempt rather than raising Stop;
    and a configured-Claude council failure (no fallback) does not trigger fall_back."""
    from apex.execute import run as run_mod

    def probe(agent, fb):
        r = object.__new__(run_mod.Run)
        r.st = {"fallback": fb, "workers": {"r1-review/1": {"unit": "r1-review", "agent": agent, "state": "failed", "line": ""}}}
        r.counts = {"r1-review": 1}
        r.args = {"models": {"reviewer": "opus", "security_reviewer": "opus", "review_verifier": "sonnet", "council": "gemini-4-neon"},
                  "agents": {"council": agent}}
        r.council_owed, r.head = True, "h"
        fell = []
        r.fall_back = lambda why: fell.append(why)
        out = {}

        def run_jobs(jobs):  # as `judge` does: the job carries its worker's record when its line is judged
            jobs[0].rec = r.st["workers"]["r1-review/1"]
            out.update(ret=jobs[0].on_line(""))
        r.run_jobs = run_jobs
        lines = {}
        try:
            r.reviewers([{"role": "reviewer", "unit": "r1-review", "brief": "b", "seat": "council"}], lines)
            return out.get("ret"), fell, lines, None
        except run_mod.Stop as e:
            return None, fell, lines, str(e)

    # 1. Resume replays antigravity failure when fallback is already set -> must return False (advance to attempt 2), not Stop
    ret, fell, _, err = probe("antigravity", {"model": "sonnet", "why": "quota"})
    S.eq("fallback resume: replaying failed antigravity attempt advances instead of crashing", (ret, fell, err), (False, [], None))
    # 2. Control: Claude fallback failure DOES raise Stop
    _, _, _, err2 = probe("claude", {"model": "sonnet", "why": "quota"})
    S.ok("fallback resume, control: failed Claude fallback attempt stops", bool(err2) and "again on Claude sonnet" in err2, repr(err2))
    # 3. Configured-Claude council (no fallback) failure does not trigger fall_back
    ret3, fell3, lines3, err3 = probe("claude", None)
    S.eq("configured-Claude council: failure goes to normal relaunch, not fall_back", (ret3, fell3, lines3, err3), (True, [], {"r1-review": ""}, None))


def case_three_part_high(S):
    """C1 + C5: a three-part high-parcel phase runs zero reviewers/antigravity seats during parts and starts exactly one antigravity seat at close."""
    cat = json.dumps({"schema": 1, "unmatched": "medium", "tags": {"area:core": {"floor": "high", "paths": ["src/core/**"], "description": "core"}}})
    tasks = [wp.task("T1", 1, ["src/core/a.py"]), wp.task("T2", 1, ["src/core/b.py"]), wp.task("T3", 1, ["src/core/c.py"])]
    files = {"T1": {"src/core/a.py": "a\n"}, "T2": {"src/core/b.py": "b\n"}, "T3": {"src/core/c.py": "c\n"}}
    w = wr.world(tasks=tasks, behave={"files": files})
    try:
        helpers.write(w.cwd, ".github/tags.json", cat)
        helpers.git(w.cwd, "add", ".github/tags.json")
        helpers.git(w.cwd, "commit", "-qm", "catalogue")
        helpers.git(w.repo, "update-ref", "refs/heads/master", helpers.git(w.cwd, "rev-parse", "HEAD").strip())
        base_plan = json.loads(open(os.path.join(w.part, "plan.md"), encoding="utf-8").read().split("---")[1])
        sub_dirs = []
        for i, (name, t) in enumerate((("01.1-p1", tasks[0]), ("01.2-p2", tasks[1]), ("01.3-p3", tasks[2])), 1):
            sub = os.path.join(w.part, name)
            helpers.write(sub, "plan.md", wp.front(dict(base_plan, tasks=[dict(t, part=i)])))
            sub_dirs.append(sub)
        w.behave["criteria"] += ["%s/%s" % (n, c) for n in ("01.1", "01.2", "01.3") for c in ("C1", "C2")]
        w.set_behave()
        for sub in sub_dirs:
            r = helpers.apex(w.cwd, "wave", "run", "--part-dir", sub, "--branch", "phase", env=w.env())
            S.eq("three-part high: part %s done" % os.path.basename(sub), r.returncode, 0)
        part_starts = w.starts()
        S.eq("three-part high: zero reviewers or antigravity seats during parts",
             [x["unit"] for x in part_starts if x["unit"].startswith("r")], [])
        r, st = close(w)
        close_starts = w.starts()[len(part_starts):]
        ag = [x for x in close_starts if x["agent"] == "antigravity"]
        S.eq("three-part high: exactly one antigravity seat at close", len(ag), 1)
        S.eq("three-part high: close run is done", (st.get("result") or {}).get("status"), "done")
    finally:
        wr._cleanup_world(w)


def case_check_edit(S):
    """A close fix that edits what the checks run (a file `project.checks` names, a workflow) does not end the loop: the re-check runs, and the parcel is critical, which
    leaves the merge to the owner. Seen red while a green gate stopped on it:
      FAIL: close fix edits check.py: the close run is done: got 'needs-owner', want 'done'
      FAIL: close fix edits check.py: the parcel of the close is critical -> ['Parcel: medium []: src/a.py matches no tag']"""
    for path in ("check.py", ".github/workflows/ci.yml"):
        w = wr.world(tasks=[wp.task("T1", 1, ["src/a.py"])], recipe=("python3 check.py",),
                     behave={"units": {"r1": {"mode": "ok", "findings": [FINDING]}, "fix-1": dict(fixing(1), files={"src/a.py": "fixed\n", path: "# edited "})}})
        try:
            helpers.write(w.cwd, "check.py", "import sys; sys.exit(0)\n")
            helpers.git(w.cwd, "add", "check.py")
            helpers.git(w.cwd, "commit", "-qm", "add check script")
            helpers.git(w.repo, "update-ref", "refs/heads/master", helpers.git(w.cwd, "rev-parse", "HEAD").strip())
            w.put_done(tasks=("T1",))
            r, st = close(w)
            S.eq("close fix edits %s: the close run is done" % path, (st.get("result") or {}).get("status"), "done")
            parcels = [x for x in r.stdout.splitlines() if x.startswith("Parcel: ")]
            S.ok("close fix edits %s: the parcel of the close is critical -> %s" % (path, parcels), bool(parcels) and parcels[-1].startswith("Parcel: critical"))
            S.ok("close fix edits %s: the re-check and the security seat ran" % path, {"r2-recheck", "r2-sec"} <= {x["unit"] for x in w.starts()}, str([x["unit"] for x in w.starts()]))
        finally:
            wr._cleanup_world(w)


if __name__ == "__main__":
    for case in (case_fix, case_open_finding, case_low_after_fix, case_owner_open, case_own_rounds, case_every_pass, case_retries_spent, case_ci_red, case_resolved_update_base, case_update_cut, case_update_pushed, case_no_chat_of_orca, case_end_mail, case_council_fallback,
                 case_council_start_unsure, case_council_usage_limit, case_council_fallback_resume, case_three_part_high, case_check_edit):
        case(s)
    s.done()
