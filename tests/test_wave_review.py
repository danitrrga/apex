#!/usr/bin/env python3
r"""`apex wave review` and `apex wave findings` (09.5 T53): lib/apex/execute/review.py, lib/apex/execute/brief.py, lib/apex/commands/wave.py,
lib/apex/routes.py.

A review pass is read by two commands instead of reviewPass() of workflows/execute.js:
  wave review --part-dir D --run R --from A --to B [--security]   writes the reviewer's brief (and the security reviewer's when
      `--security`, the post-mortem's `security_review` or a critical parcel asks for it) and numbers the pass
      (r1, r2 ...); `next` is `launch`.
  wave findings --run R --report LINE...   reads each reviewer's report from the last line of its reply (readReview, validFinding and
      the criteria rule of execute.js), numbers the findings per pass (`r1-F1`), turns a reviewer's `outside` items into findings, and
      says `next`: `relaunch` (a miss, once), `stop` (a second miss), `fix` (the fixer's brief, ids for `wave merge --findings`),
      `verify` (the verifier's brief: above three items or on a high parcel, D10, the one behaviour that is not a port) or `done`.
  wave findings --run R --verdicts LINE   routes each id by the verifier's verdict: fix, consider, note, dismissed, and a large
      `outside` item to `file`; `next` is `fix` when any is left to fix, `done` otherwise.

Builds a toy repo (tests/test_wave_prepare.py `Scene`) and writes each fake reviewer's `.apex-agent/<run>/<unit>/report.json`; the commands
run through `bin/apex`. Nothing here reads the real HOME or configuration. The two commands record their results in the run's own files
(`<n>-review.json`, `<n>-findings.json`), from which the next call reads the pass, the items and the misses.

Seen red before the code existed (python3 tests/test_wave_review.py: `review` and `findings` were no verbs of `wave`, `apex wave` read
them as the summary's first word and exited 2 with its usage):
  FAIL: wave review: exit: got (2, ...), want (0, '')

"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import helpers  # noqa: E402
import test_wave_prepare as wp  # noqa: E402
from test_wave_prepare import runner  # noqa: E402

ROOT = helpers.ROOT
s = helpers.Suite()
RUN = "01-alpha-abc1234-1"
TASKS = [wp.task("T1", 1, ["src/a.py"]), wp.task("T2", 2, ["src/b.py"])]


def J(r):
    try:
        v = json.loads(r.stdout)
    except ValueError:
        return None
    return v if isinstance(v, dict) else None


def finding(i="F1", line=3, file="src/a.py", severity="medium", **kw):
    f = {"id": i, "file": file, "line": line, "claim": "claim of " + i, "evidence": "evidence of " + i, "severity": severity}
    f.update(kw)
    return f


def outside(where="src/z.py:7", size="small", what="z drops the last row", fix="read to the end"):
    return {"where": where, "what": what, "fix": fix, "size": size}


def criteria(c1="yes", c2="yes"):
    return [{"id": "C1", "met": c1, "evidence": "ran m1"}, {"id": "C2", "met": c2, "evidence": "ran m2"}]


class World:
    """A toy repo with the part's plan, a phase branch with one commit past its start (the diff of a pass), and the reviewers' folders."""

    def __init__(self, security=False, config=None, tasks=None, **kw):
        cfg = {"project": {"checks": ["true"], "checks_quick": ["true"]}}
        cfg["project"].update((config or {}).get("project", {}))
        self.S = wp.Scene(tasks=tasks or TASKS, security=security, config=cfg, **kw)
        self.frm = self.S.head()
        self.S.commit("n.txt", "one more commit")
        self.to = self.S.head()
        self.dirs = {}
        self.env = dict(self.S.env)
        self.runs = os.path.join(self.S.repo, ".git", "apex", "runs")

    def run_dir(self, run=RUN):
        return os.path.join(self.runs, run)

    def files(self, sub="", run=RUN):
        d = os.path.join(self.run_dir(run), sub)
        return sorted(os.listdir(d)) if os.path.isdir(d) else []

    def review(self, R, *extra, run=RUN, frm=None, to=None):
        r = R(self.S.cwd, "wave", "review", "--part-dir", self.S.part, "--run", run, "--from", frm or self.frm, "--to", to or self.to, *extra, env=self.env)
        return r, J(r) or {}

    def dir_of(self, unit):
        return self.dirs.setdefault(unit, helpers.mkdtemp("apex-review-"))

    def path(self, unit, run=RUN):
        d = self.dirs.setdefault(unit, helpers.mkdtemp("apex-review-"))
        return os.path.join(d, ".apex-agent", run, unit, "report.json")

    def reply(self, unit, findings=(), crit=None, out=(), looked=("src/a.py",), run=RUN, **override):
        """Write the unit's report and return the last line of its reply."""
        rep = {"looked_at": list(looked), "findings": list(findings), "criteria": criteria() if crit is None else crit, "outside": list(out)}
        rep.update(override)
        p = self.path(unit, run)
        helpers.write(os.path.dirname(p), "report.json", json.dumps(rep))
        return "reviewed %s looked_at=%d findings=%d criteria_no=0 criteria_unproven=0" % (p, len(looked), len(findings))

    def find(self, R, *lines, run=RUN, extra=()):
        r = R(self.S.cwd, "wave", "findings", "--run", run, "--report", *lines, *extra, env=self.env)
        return r, J(r) or {}

    def verdicts(self, R, verdicts, run=RUN, unit="r1-verifier", raw=None, severity=None):
        """Write the verifier's report (`verdicts`: {id: verdict}; severity medium, or `severity`: {id: severity}) and ask the command to route it."""
        rows = [{"id": i, "verdict": v, "severity": (severity or {}).get(i, "none" if v == "dismiss" else "medium"), "reason": "because " + i}
                for i, v in (verdicts or {}).items()]
        p = self.path(unit, run)
        helpers.write(os.path.dirname(p), "report.json", json.dumps(raw if raw is not None else {"verdicts": rows}))
        return self.say_verdicts(R, "verdicts %s" % p, run)

    def say_verdicts(self, R, line, run=RUN):
        r = R(self.S.cwd, "wave", "findings", "--run", run, "--verdicts", line, env=self.env)
        return r, J(r) or {}

    def step_file(self, name, rec, run=RUN):
        helpers.write(self.run_dir(run), name, json.dumps(rec))


def nxt(S, label, v, want):
    """The case's check on `next`: the label names what is expected, and says what came instead."""
    return S.ok("%s -> next %s" % (label, v.get("next")), v.get("next") == want, "want next %r, got %r (%s)" % (want, v.get("next"), json.dumps(v)[:220]))


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


# ---------------------------------------------------------------------------------------------------- wave review

def case_review(R, S):
    W = World()
    r, v = W.review(R)
    S.eq("wave review: exit", (r.returncode, r.stderr.strip()[:200]), (0, ""))
    nxt(S, "wave review says launch the reviewer", v, "launch")
    S.eq("wave review: the first pass is r1", v.get("pass"), "r1")
    S.eq("wave review: one reviewer, unit r1", [(x.get("role"), x.get("unit")) for x in v.get("reviewers") or []], [("reviewer", "r1")])
    brief = (v.get("reviewers") or [{}])[0].get("brief") or ""
    S.ok("wave review: the reviewer's brief is a file under the run's briefs", os.path.isfile(brief) and os.path.dirname(brief) == os.path.join(W.run_dir(), "briefs"), brief)
    text = read(brief) if os.path.isfile(brief) else ""
    for label, want in (("the diff of the pass", "%s..%s" % (W.frm, W.to)), ("the whole of the run on the first pass", "the whole of this run"),
                        ("the plan's first criterion", "C1"), ("its measure", "m1"), ("the second criterion", "C2"),
                        ("context.md", os.path.join(W.S.phase, "context.md")), ("plan.md", os.path.join(W.S.part, "plan.md")),
                        ("the scratch order", "apex scratch new %s r1" % RUN), ("report.json in the scratch folder", "report.json"),
                        ("the reply line it must give", "reviewed <report path> looked_at=")):
        S.ok("wave review: the reviewer's brief names %s" % label, want in text, "missing %r" % want)
    S.ok("wave review: the reviewer's brief names no decisions.tsv", "decisions.tsv" not in text, text[:300])
    S.ok("wave review: the reviewer's REPORT says the file-write tool is enough, naming no harness tool (08-steering's wording)", "file-write tool" in text and "Write tool" not in text, text[-600:])
    S.ok("wave review: no security brief without a reason", all("sec" not in f for f in W.files("briefs")), str(W.files("briefs")))
    S.eq("wave review: the call is recorded", W.files(), ["1-review.json", "briefs"])
    # the second pass reviews only the commits of a fix, and its units are r2
    r2, v2 = W.review(R)
    S.eq("a second pass is r2", v2.get("pass"), "r2")
    b1, b2 = [((x.get("reviewers") or [{}])[0]).get("brief") or "" for x in (v, v2)]
    text2 = read(b2) if os.path.isfile(b2) else ""
    S.ok("the second pass reviews the commits of a fix only", "the commits of a fix only" in text2 and "whole of this run" not in text2, text2[:300])
    S.ok("each pass has its own brief", bool(b1) and b1 != b2, "")
    # usage and refusals write nothing
    W2 = World()
    for label, extra in (("a ref that is not a commit", dict(to="nope-not-a-ref")), ("a base that is not a commit", dict(frm="nope-not-a-ref"))):
        r, v = W2.review(R, **extra)
        S.eq("wave review (%s): exit 2, a reason, no JSON" % label, (r.returncode, bool(r.stderr.strip()), r.stdout), (2, True, ""))
    S.eq("wave review: a refused call writes nothing", W2.files(), [])
    for opt in ("--part-dir", "--run", "--from", "--to"):
        args = ["wave", "review", "--part-dir", W2.S.part, "--run", RUN, "--from", W2.frm, "--to", W2.to]
        i = args.index(opt)
        r = R(W2.S.cwd, *(args[:i] + args[i + 2:]), env=W2.env)
        S.eq("wave review without %s: exit 2 with the usage" % opt, (r.returncode, "usage: apex wave review" in r.stderr, r.stdout), (2, True, ""))
    r = R(helpers.mkdtemp_nogit(), "wave", "review", "--part-dir", W2.S.part, "--run", RUN, "--from", W2.frm, "--to", W2.to, env=W2.env)
    S.eq("wave review outside a repository: exit 2", r.returncode, 2)


def case_default_merge(R, S):
    """What the default branch brought in by a merge after the run's base is not the part's: the reviewer's brief names only the
    part's own files; with no merge the brief says nothing of it."""
    W = World()
    helpers.write(W.S.repo, "src/m.py", "m\n")
    helpers.git(W.S.repo, "add", "-A")
    helpers.git(W.S.repo, "commit", "-q", "-m", "master moves")
    helpers.git(W.S.cwd, "merge", "-q", "--no-edit", "master")
    W.S.commit("src/a.py", "the part's own edit")
    r, v = W.review(R, to=W.S.head())
    text = read((v.get("reviewers") or [{}])[0].get("brief") or "")
    S.ok("default merge: the brief restricts the diff to the part's own files", "Review only these files of the diff: n.txt, src/a.py." in text, text[:400])
    S.ok("default merge: master's file is not listed", "src/m.py" not in text, text[:400])
    r, v = World().review(R)
    text = read((v.get("reviewers") or [{}])[0].get("brief") or "")
    S.ok("default merge, control: with no merge the brief has no such line", "Review only" not in text, text[:400])


def case_security(R, S):
    """The security reviewer is launched when asked (`--security`), when the plan's post-mortem asks for it, or when a protected file in the
    diff makes the parcel critical."""
    def roles(W, *extra):
        r, v = W.review(R, *extra)
        return [(x.get("role"), x.get("unit")) for x in v.get("reviewers") or []], v

    both = [("reviewer", "r1"), ("security-reviewer", "r1-sec")]
    W = World()
    got, v = roles(W, "--security")
    S.eq("--security launches the security reviewer too", got, both)
    sec = next((x["brief"] for x in v.get("reviewers", []) if x["role"] == "security-reviewer"), "")
    text = read(sec) if os.path.isfile(sec) else ""
    S.ok("the security reviewer's brief names its diff, `report.json` and the scratch order for r1-sec",
         all(w in text for w in ("%s..%s" % (W.frm, W.to), "report.json", "apex scratch new %s r1-sec" % RUN)), text[:300])
    got, _ = roles(World(security=True))
    S.eq("the post-mortem's security_review launches the security reviewer", got, both)
    # what the seat reads decides, with no final merge in the run; the glob is matched as the gate matches it, whatever its case. Seen red while the list was the
    # last final merge's: FAIL: a protected file in the diff is named in the security reviewer's brief
    W = World(config={"project": {"protected_paths": ["N.TXT"]}})
    got, v = roles(W)
    S.eq("a protected file in the diff launches the security reviewer", [g for g in got if g[0] == "security-reviewer"], [("security-reviewer", "r1-sec")])
    sec = next((x["brief"] for x in v.get("reviewers", []) if x["role"] == "security-reviewer"), "")
    S.ok("a protected file in the diff is named in the security reviewer's brief", os.path.isfile(sec) and "The diff touches: n.txt." in read(sec), sec)


# ---------------------------------------------------------------------------------------------------- wave findings: the threshold

def case_small_plan(R, S):
    """A small plan may skip the post-mortem (08.3 T31): `wave review` decides the security review as `wave new` does (prepare._security_why).
    Red before: FAIL: small plan, no postmortem: exit: got (2, 'the post-mortem of the phase cannot be read: ... postmortem.md: file: cannot be read (No such file or directory)'), want (0, '')"""
    for label, kw, want in (("security_review false", dict(plan_extra={"security_review": False}), None),
                            ("security_review true", dict(plan_extra={"security_review": True}), "plan.md security_review is true"),
                            ("a task on a protected path", dict(plan_extra={"security_review": False}, config={"project": {"protected_paths": ["src/a.py"]}}), "protected path")):
        W = World(postmortem=False, size="small", **kw)
        r, v = W.review(R)
        S.eq("small plan, no postmortem, %s: exit" % label, (r.returncode, r.stderr.strip()[:200]), (0, ""))
        S.eq("small plan, no postmortem, %s: the agents of the pass" % label, [x.get("role") for x in v.get("reviewers") or []],
             ["reviewer"] + (["security-reviewer"] if want else []))
        S.ok("small plan, no postmortem, %s: `security` says why" % label, want in v.get("security", "") if want else v.get("security") == "not asked for", v.get("security"))
    W = World(postmortem=False, size="normal", plan_extra={"security_review": False})
    r, v = W.review(R)
    S.eq("a normal plan with no postmortem is still refused, naming the file", (r.returncode, "postmortem.md" in r.stderr, r.stdout), (2, True, ""))
    S.eq("a refused call writes nothing", W.files(), [])


def case_part_security(R, S):
    """A phase with no post-mortem whose small parts have plans of their own: the review of the phase asks each part's plan, and the index's `true` still counts.
    Red before: FAIL: a normal index with no key, its small part says false: exit: got (2, 'apex wave review: ... postmortem.md is missing: only a small plan may skip the post-mortem, and this one is normal'), want (0, '')"""
    for label, size, index, part, sec in (("a part says true, the index false", "small", {"security_review": False}, True, True),
                                          ("a normal index with no key, its small part says false", "normal", {}, False, False),
                                          ("the index says true, its part false", "small", {"security_review": True}, False, True)):
        W = World(postmortem=False, size=size, plan_extra=index)
        helpers.write(os.path.join(W.S.part, "01.1-a"), "plan.md", wp.front({"size": {"tag": "small", "parts": 1, "agents": 1}, "criteria": wp.CRIT,
                      "tasks": [wp.task("S1", 1, ["src/a.py"])], "not_built": [], "later": [], "security_review": part}))
        r, v = W.review(R)
        S.eq("%s: exit" % label, (r.returncode, r.stderr.strip()[-200:]), (0, ""))
        S.eq(label, [x.get("role") for x in v.get("reviewers") or []], ["reviewer"] + (["security-reviewer"] if sec else []))
    part_plan = wp.front({"size": {"tag": "small", "parts": 1, "agents": 1}, "criteria": wp.CRIT, "tasks": [wp.task("S1", 1, ["src/b.py"])],
                          "not_built": [], "later": [], "security_review": False})
    W = World(postmortem=False, size="small", plan_extra={"security_review": False}, tasks=[wp.task("T1", 1, ["src/auth/x.py"])])
    helpers.write(os.path.join(W.S.part, "01.1-a"), "plan.md", part_plan)
    r, v = W.review(R)
    S.eq("the index's tasks are judged beside the part's", [x.get("role") for x in v.get("reviewers") or []], ["reviewer", "security-reviewer"])
    W = World(postmortem=False, size="normal")
    helpers.write(os.path.join(W.S.part, "01.1-a"), "plan.md", part_plan)
    os.makedirs(os.path.join(W.S.part, "01.2-b"))
    r, v = W.review(R)
    S.eq("the index answers for a part with no plan", (r.returncode, "postmortem.md" in r.stderr, r.stdout), (2, True, ""))


def case_cancelled_part(R, S):
    """A cancelled part's plan is not read for its phase: not its tasks or criteria, and it does not have to answer for the security review.
    Seen red: FAIL: a cancelled part beside a small one: exit: got (2, '... only a small plan may skip the post-mortem, and this one is normal'), want (0, '')"""
    sys.path.insert(0, os.path.join(ROOT, "lib"))
    from apex import state
    from apex.execute import integrate
    W = World(postmortem=False, size="normal")
    for name, size, task in (("01.1-a", "small", "S1"), ("01.2-b", "normal", "S2")):
        helpers.write(os.path.join(W.S.part, name), "plan.md", wp.front({"size": {"tag": size, "parts": 1, "agents": 1}, "criteria": wp.CRIT,
                      "tasks": [wp.task(task, 1, ["src/b.py"])], "not_built": [], "later": [], "security_review": False}))
    state.append_audit(os.path.join(W.S.part, "01.2-b"), "stage", detail="cancelled", cwd=W.S.repo)
    data, subplans = integrate.whole_plan(W.S.part)
    S.eq("a cancelled part is not of the phase's plan", (sorted(subplans), "S2" in [t["id"] for t in data["tasks"]]), (["01.1-a"], False))
    r, _ = W.review(R)
    S.eq("a cancelled part beside a small one: exit", (r.returncode, r.stderr.strip()[-200:]), (0, ""))


def case_context_unread(R, S):
    """A context.md that cannot be read is a one-line refusal, as in `wave new`. Red before: FAIL: context.md not UTF-8: exit 2, one line that names it: got (1, False, True), want (2, True, True)"""
    W = World()
    with open(os.path.join(W.S.phase, "context.md"), "wb") as f:
        f.write(b"\xff\n")
    r, _ = W.review(R)
    S.eq("context.md not UTF-8: exit 2, one line that names it", (r.returncode, len(r.stderr.strip().splitlines()) == 1 and "context.md" in r.stderr, r.stdout == ""), (2, True, True))


def case_threshold(R, S):
    """D10: the verifier runs only on a review with more than three items. At d348f8d (execute.js:637) it ran on any."""
    W = World()
    W.review(R)
    briefs = os.path.join(W.run_dir(), "briefs")
    os.makedirs(briefs, exist_ok=True)
    helpers.write(briefs, "_fix-1.md", "an earlier fixer's brief\n")  # `wave merge` wrote it: the number is the next free one
    r, v = W.find(R, W.reply("r1", [finding("F1"), finding("F2"), finding("F3")]))
    S.eq("wave findings: exit", (r.returncode, r.stderr.strip()[:200]), (0, ""))
    nxt(S, "3 findings go to the fixer", v, "fix")
    S.eq("3 findings: the ids are numbered by the pass", v.get("ids"), ["r1-F1", "r1-F2", "r1-F3"])
    S.eq("3 findings: no verifier brief is written", [f for f in W.files("briefs") if "verify" in f], [])
    S.ok("3 findings: `why` is the text for `wave fix --why`", (v.get("why") or "").startswith("review findings to fix: r1-F1, r1-F2, r1-F3"), v.get("why"))
    fb = v.get("brief") or ""
    S.ok("3 findings: the fixer's brief is the next free `_fix-<n>.md`", os.path.basename(fb) == "_fix-2.md" and os.path.isfile(fb), fb)
    text = read(fb) if os.path.isfile(fb) else ""
    for label, want in (("each id", "r1-F3"), ("each claim", "claim of F2"), ("the id in its commit trailer", "Apex-Finding: <id>"), ("the run's trailer", "Apex-Run: " + RUN),
                        ("the scratch order of the fixer", "apex scratch new %s fix-2" % RUN), ("the file of a finding", "src/a.py"), ("the plan", "plan.md")):
        S.ok("3 findings: the fixer's brief names %s" % label, want in text, "missing %r" % want)
    S.eq("3 findings: the head the fixer starts from", v.get("head"), W.to)
    # G1: `unit` is the agent that follows (what `wave report --unit` reads), the fixer here
    S.eq("3 findings: the unit of the fixer that follows", v.get("unit"), "fix-2")
    S.eq("3 findings: the groups", [len(v.get(k) or []) for k in ("fix", "consider", "note", "dismissed", "file")], [3, 0, 0, 0, 0])
    S.eq("3 findings: reported", v.get("reported"), 3)
    S.eq("the criteria of the pass are returned", [c["id"] + c["met"] for c in v.get("criteria") or []], ["C1yes", "C2yes"])
    S.eq("the findings and the fixer are recorded in the run's files", W.files()[:2], ["1-review.json", "2-findings.json"])
    # four: the verifier
    W = World()
    W.review(R)
    r, v = W.find(R, W.reply("r1", [finding("F1"), finding("F2"), finding("F3"), finding("F4")]))
    nxt(S, "4 findings go to the verifier", v, "verify")
    S.eq("4 findings: nothing is fixed yet", (v.get("ids") or [], v.get("fix") or []), ([], []))
    vb = v.get("brief") or ""
    S.ok("4 findings: the verifier's brief is a file of the run", os.path.isfile(vb), vb)
    text = read(vb) if os.path.isfile(vb) else ""
    for label, want in (("every finding id", "r1-F4"), ("a claim", "claim of F3"), ("its diff", "%s..%s" % (W.frm, W.to)),
                        ("the scratch order of the verifier", "apex scratch new %s r1-verifier" % RUN), ("the reply line", "verdicts <report path>")):
        S.ok("4 findings: the verifier's brief names %s" % label, want in text, "missing %r" % want)
    S.eq("4 findings: the unit of the verifier", v.get("unit"), "r1-verifier")
    S.eq("4 findings: the items are in the result", [i["id"] for i in v.get("items") or []], ["r1-F1", "r1-F2", "r1-F3", "r1-F4"])
    # no findings: the pass is done
    W = World()
    W.review(R)
    r, v = W.find(R, W.reply("r1", []))
    nxt(S, "no findings is done", v, "done")
    S.eq("no findings: nothing reported, no brief", (v.get("reported"), v.get("brief"), W.files("briefs")), (0, None, ["_review-r1.md"]))
    # the second pass numbers its ids by r2
    W = World()
    W.review(R)
    W.find(R, W.reply("r1", [finding("F1")]))
    W.review(R)
    r, v = W.find(R, W.reply("r2-recheck", [finding("F1")], run=RUN))
    S.eq("the ids of the second pass are r2-F1", v.get("ids"), ["r2-F1"])


def case_outside(R, S):
    """A reviewer's `outside` items become findings (O<k>, SO<k> for the security reviewer) of severity low, so a pre-existing nit is considered, not fixed
    (heal 09, item 2); a large one is returned to file. Seen red while every outside item was medium (python3 tests/test_wave_review.py):
      FAIL: an outside item is low: considered, not fixed: got ['r1-F1', 'r1-O1'], want ['r1-F1']
      FAIL: an outside item as a finding: file, line, claim, severity: got ('src/z.py', 7, 'z drops the last row', 'medium'), want (..., 'low')"""
    W = World()
    W.review(R)
    r, v = W.find(R, W.reply("r1", [finding("F1")], out=[outside(), outside(where="docs/x.md:2", size="large", what="x is wrong")]))
    nxt(S, "a finding and two outside items (3 items) go to the fixer", v, "fix")
    S.eq("the outside items are numbered O1, O2 after the findings", [i["id"] for i in v.get("items") or []], ["r1-F1", "r1-O1", "r1-O2"])
    S.eq("an outside item is low: considered, not fixed", v.get("ids"), ["r1-F1"])
    S.eq("a large outside item is returned in `file`", [o.get("where") for o in v.get("file") or []], ["docs/x.md:2"])
    one = next((i for i in v.get("items") or [] if i["id"] == "r1-O1"), {})
    S.eq("an outside item as a finding: file, line, claim, severity", (one.get("file"), one.get("line"), one.get("claim"), one.get("severity")), ("src/z.py", 7, "z drops the last row", "low"))
    S.ok("an outside item as a finding: the fix its finder proposes is in the evidence", "read to the end" in str(one.get("evidence")), str(one))
    W = World()
    W.review(R, "--security")
    lines = [W.reply("r1", [finding("F1")], out=[outside()]), W.reply("r1-sec", [finding("S1")], out=[outside(where="src/y.py:1")])]
    r, v = W.find(R, *lines)
    S.eq("the security reviewer's findings and outside items follow: S1, SO1", [i["id"] for i in v.get("items") or []], ["r1-F1", "r1-O1", "r1-S1", "r1-SO1"])
    nxt(S, "four items go to the verifier", v, "verify")
    outs = (v.get("outside_of") or {})
    S.eq("the outside item each id came from is kept for the verdicts", sorted(outs), ["r1-O1", "r1-SO1"])
    # the same id in two reports, or twice in one, is kept apart
    W = World()
    W.review(R, "--security")
    r, v = W.find(R, W.reply("r1", [finding("F1"), finding("F1", line=9)]), W.reply("r1-sec", [finding("F1", line=4)]))
    S.eq("a repeated id is made unique", [i["id"] for i in v.get("items") or []], ["r1-F1", "r1-F1.x", "r1-F1.x.x"])
    W = World()
    W.review(R)
    r, v = W.find(R, W.reply("r1", [finding("a b/c")]))
    S.eq("an id that cannot name a commit trailer is made one", v.get("ids"), ["r1-a_b_c"])
    # a large outside item with three items or fewer: nothing to fix, only to file
    W = World()
    W.review(R)
    r, v = W.find(R, W.reply("r1", [], out=[outside(size="large")]))
    nxt(S, "only a large outside item is done", v, "done")
    S.eq("only a large outside item: it is to file", [o.get("size") for o in v.get("file") or []], ["large"])


# ---------------------------------------------------------------------------------------------------- wave findings: the misses

def case_misses(R, S):
    """readReview and twice() of execute.js: a report that is not usable is asked for once more, with the reason when it was
    rejected for what is in it; a second miss ends the run. The misses are counted from the run's own files."""
    W = World()
    W.review(R)
    r, v = W.find(R, "I reviewed it and it looks fine")
    nxt(S, "a reply that is no line of a report relaunches the reviewer", v, "relaunch")
    S.eq("the relaunch names the unit and its brief", [(x.get("unit"), os.path.isfile(x.get("brief") or "")) for x in v.get("relaunch") or []], [("r1", True)])
    r, v = W.find(R, "I reviewed it and it looks fine")
    nxt(S, "a second miss of the reviewer ends the run", v, "stop")
    S.eq("the second miss: why", v.get("why"), "reviewer did not return")
    S.eq("the second miss is a gap", v.get("gap"), "reviewer did not return")
    def bare(rep):
        """The report with `criteria` taken out."""
        del rep["criteria"]
        return rep
    for label, kw in (
            ("looked_at is empty", dict(looked_at=[])),
            ("a finding with a line that is no number", dict(findings=[finding(line="3")])),
            ("a finding with no claim", dict(findings=[finding(claim="")])),
            ("a finding with an unknown severity", dict(findings=[finding(severity="urgent")])),
            ("a criterion that is no yes, no or unproven", dict(crit=[{"id": "C1", "met": "maybe", "evidence": "x"}])),
    ):
        W = World()
        W.review(R)
        r, v = W.find(R, W.reply("r1", **kw))
        nxt(S, "a report where %s relaunches" % label, v, "relaunch")
    W = World()
    W.review(R)
    line = W.reply("r1", [finding("F1")])
    helpers.write(os.path.dirname(W.path("r1")), "report.json", json.dumps({"looked_at": ["a"], "findings": []}))
    r, v = W.find(R, line)
    nxt(S, "a report with no `criteria` relaunches", v, "relaunch")
    # the general reviewer answers for every criterion of the plan: an empty or partial list is a report to write again (CodeRabbit 4696262780).
    # Seen red on the code before the fix: FAIL: a report with `criteria: []` relaunches -> next done, want relaunch
    for label, crit in (("`criteria: []`", []), ("one of the plan's two criteria", criteria()[:1])):
        W = World()
        W.review(R)
        r, v = W.find(R, W.reply("r1", [], crit=crit))
        nxt(S, "a report with %s relaunches" % label, v, "relaunch")
        S.ok("the note names the criterion left out", "C2" in ((v.get("relaunch") or [{}])[0].get("note") or "") or crit == [], json.dumps(v)[:200])
    # a malformed outside item is rejected with its reason, which the second rejection ends the run with
    W = World()
    W.review(R)
    line = W.reply("r1", [finding("F1")], out=[dict(outside(), issue="DTC-12")])
    r, v = W.find(R, line)
    nxt(S, "a reviewer's outside item with a key is rejected: relaunch", v, "relaunch")
    note = (v.get("relaunch") or [{}])[0].get("note") or ""
    S.ok("the relaunch note says the report was rejected, naming `issue`", "rejected" in note and "issue" in note, note)
    r, v = W.find(R, line)
    nxt(S, "the same report again ends the run", v, "stop")
    S.ok("the reason is the rejection, not `did not return`", (v.get("why") or "").startswith("reviewer returned a report that was rejected: outside item 1:"), v.get("why"))
    W = World()
    W.review(R)
    r, v = W.find(R, W.reply("r1", [finding("F1")], out=[{"where": "src/z.py", "what": "w", "fix": "f", "size": "small"}]))
    nxt(S, "an outside item whose `where` has no line relaunches", v, "relaunch")
    # an unmet criterion that no finding names
    W = World()
    W.review(R)
    r, v = W.find(R, W.reply("r1", [finding("F1")], crit=criteria(c2="no")))
    nxt(S, "a criterion that is not met and that no finding names relaunches", v, "relaunch")
    S.ok("the note names the criterion", "C2" in ((v.get("relaunch") or [{}])[0].get("note") or ""), json.dumps(v)[:200])
    r, v = W.find(R, W.reply("r1", [finding("F1", claim="C2 is not met")], crit=criteria(c2="no")))
    nxt(S, "the same criterion named by a finding's claim is read", v, "fix")
    S.eq("the criterion that is not met is in the result", [(c["id"], c["met"]) for c in v.get("criteria") or []], [("C1", "yes"), ("C2", "no")])
    W = World()
    W.review(R)
    r, v = W.find(R, W.reply("r1", [finding("F1", evidence="the run of C2 printed 1 failure")], crit=criteria(c2="no")))
    nxt(S, "a criterion named in a finding's evidence is read", v, "fix")
    W = World()
    W.review(R)
    r, v = W.find(R, W.reply("r1", [], crit=criteria(c2="unproven")))
    nxt(S, "an unproven criterion needs no finding", v, "done")
    # only a path inside the unit's scratch folder is read
    def not_read(label, make):
        W = World()
        W.review(R)
        good = W.reply("r1", [finding("F1")])
        r, v = W.find(R, make(W, good))
        nxt(S, "%s is not read" % label, v, "relaunch")

    def climbing(W, good):
        os.makedirs(os.path.join(W.dirs["r1"], "sub"))
        climbed = good.replace(os.path.join(W.dirs["r1"], ".apex-agent"), os.path.join(W.dirs["r1"], "sub", "..", ".apex-agent"))
        S.ok("the climbing line differs from the good one", climbed != good)  # it did not on Windows when built with /
        return climbed
    not_read("the report of another unit", lambda W, good: W.reply("r9", [finding("F1")]))
    not_read("the report of another run", lambda W, good: W.reply("r1", [finding("F1")], run="02-other-1"))
    not_read("a path that climbs out of the folder", climbing)
    not_read("a file that is not report.json", lambda W, good: good.replace("report.json", "other.json"))
    not_read("looked_at=0 on the line", lambda W, good: good.replace("looked_at=1", "looked_at=0"))
    # the security reviewer's miss alone is relaunched; the reviewer's good report is passed again with it
    W = World()
    W.review(R, "--security")
    ok = W.reply("r1", [finding("F1")])
    r, v = W.find(R, ok, "no line at all")
    nxt(S, "the reviewer reads, the security reviewer misses: relaunch", v, "relaunch")
    S.eq("only the security reviewer is relaunched", [x.get("unit") for x in v.get("relaunch") or []], ["r1-sec"])
    r, v = W.find(R, ok, W.reply("r1-sec", []))
    nxt(S, "both read the second time", v, "fix")
    W = World()
    W.review(R, "--security")
    r, v = W.find(R, ok, "no line at all")
    r, v = W.find(R, ok, "no line at all")
    nxt(S, "a second miss of the security reviewer ends the run", v, "stop")
    S.eq("the second miss: why", v.get("why"), "security-reviewer did not return")
    # a miss is counted per unit: the reviewer's second launch does not make the security reviewer's first a second
    W = World()
    W.review(R, "--security")
    ok = W.reply("r1", [finding("F1")])
    W.find(R, "no line at all", W.reply("r1-sec", []))
    r, v = W.find(R, ok, "no line at all")
    nxt(S, "a miss is counted per unit", v, "relaunch")
    S.eq("the security reviewer is the one relaunched", [x.get("unit") for x in v.get("relaunch") or []], ["r1-sec"])
    # a miss is counted per pass: the next pass starts at none
    W = World()
    W.review(R)
    W.find(R, "nothing")
    W.find(R, W.reply("r1", [finding("F1")]))
    W.review(R)
    r, v = W.find(R, "nothing")
    nxt(S, "a miss of the next pass is a first miss again", v, "relaunch")
    # no pass to read
    W = World()
    r, v = W.find(R, W.reply("r1", []))
    S.eq("a report with no `wave review` before it: exit 2 and a reason", (r.returncode, bool(r.stderr.strip()), r.stdout), (2, True, ""))


# ---------------------------------------------------------------------------------------------------- wave findings: the verdicts

def four(W, R, out=(), sec=False):
    """A pass with four items, waiting for the verifier (with `sec`, the security reviewer reads and finds nothing)."""
    W.review(R)
    lines = [W.reply("r1", [finding("F1"), finding("F2"), finding("F3"), finding("F4")] if not out else [finding("F1"), finding("F2")], out=out)]
    r, v = W.find(R, *(lines + ([W.reply("r1-sec", [])] if sec else [])))
    return v


def case_verdicts(R, S):
    W = World()
    four(W, R)
    r, v = W.verdicts(R, {"r1-F1": "fix", "r1-F2": "consider", "r1-F3": "note", "r1-F4": "dismiss"})
    S.eq("wave findings --verdicts: exit", (r.returncode, r.stderr.strip()[:200]), (0, ""))
    nxt(S, "a verdict `fix` is fixed", v, "fix")
    S.eq("the ids to fix", v.get("ids"), ["r1-F1"])
    S.eq("consider: id, file, line, claim, severity", v.get("consider"), [{"id": "r1-F2", "file": "src/a.py", "line": 3, "claim": "claim of F2", "severity": "medium"}])
    S.eq("note: id and claim", v.get("note"), [{"id": "r1-F3", "claim": "claim of F3"}])
    S.eq("dismissed: id and the verifier's reason", v.get("dismissed"), [{"id": "r1-F4", "reason": "because r1-F4"}])
    S.eq("the route of each id", v.get("routes"), {"r1-F1": "fix", "r1-F2": "consider", "r1-F3": "note", "r1-F4": "dismissed"})
    S.eq("fix: the finding with the verifier's severity", [(f["id"], f["severity"]) for f in v.get("fix") or []], [("r1-F1", "medium")])
    S.eq("reported counts every item of the pass", v.get("reported"), 4)
    fb = v.get("brief") or ""
    S.ok("the fixer's brief names only the finding to fix", os.path.isfile(fb) and "claim of F1" in read(fb) and "claim of F2" not in read(fb), fb)
    S.ok("`why` is the text for `wave fix --why`", (v.get("why") or "").startswith("review findings to fix: r1-F1"), v.get("why"))
    S.eq("the head the fixer starts from", v.get("head"), W.to)
    # G1: after the verifier, `unit` is the fixer's, not `r1-verifier`
    # Red before: FAIL: the unit of the fixer that follows the verifier: got 'r1-verifier', want 'fix-1'
    S.eq("the unit of the fixer that follows the verifier", v.get("unit"), "fix-1")
    # D25 (09-trim): a verified finding of severity low goes to consider, never to fix; only medium and high trigger a fix round and a new gate
    # Red before: FAIL: D25: a low `fix` verdict is not fixed, a medium and a high one are: got ['r1-F1', 'r1-F2', 'r1-F3', 'r1-F4'], want ['r1-F2', 'r1-F3', 'r1-F4']
    W = World()
    four(W, R)
    r, v = W.verdicts(R, {"r1-F1": "fix", "r1-F2": "fix", "r1-F3": "fix", "r1-F4": "fix"}, severity={"r1-F1": "low", "r1-F2": "medium", "r1-F3": "high"})
    S.eq("D25: a low `fix` verdict is not fixed, a medium and a high one are", v.get("ids"), ["r1-F2", "r1-F3", "r1-F4"])
    S.eq("D25: the low one is in consider, with its severity", v.get("consider"), [{"id": "r1-F1", "file": "src/a.py", "line": 3, "claim": "claim of F1", "severity": "low"}])
    S.eq("D25: the routes", v.get("routes"), {"r1-F1": "consider", "r1-F2": "fix", "r1-F3": "fix", "r1-F4": "fix"})
    S.ok("D25: the fixer's brief holds no low finding", os.path.isfile(v.get("brief") or "") and "claim of F1" not in read(v["brief"]) and "claim of F2" in read(v["brief"]), v.get("brief"))
    W = World()
    four(W, R)
    r, v = W.verdicts(R, {"r1-F1": "fix", "r1-F2": "dismiss", "r1-F3": "dismiss", "r1-F4": "dismiss"}, severity={"r1-F1": "low"})
    nxt(S, "D25: nothing but a low `fix` verdict is done: no fix round", v, "done")
    S.eq("D25: and it is listed for the owner", [c["id"] for c in v.get("consider") or []], ["r1-F1"])
    # nothing to fix
    W = World()
    four(W, R)
    r, v = W.verdicts(R, {"r1-F1": "dismiss", "r1-F2": "note", "r1-F3": "consider", "r1-F4": "dismiss"})
    nxt(S, "no verdict `fix` is done", v, "done")
    S.eq("done: no brief, no ids", (v.get("brief"), v.get("ids")), (None, []))
    # a protected path no longer ends the flow with the owner (12.4 T5): its parcel is critical and the PR waits for him; see case_critical_done
    # large outside items go to file even when the verifier says fix; a small one is fixed
    W = World()
    four(W, R, out=[outside(size="large"), outside(where="src/y.py:2")])
    r, v = W.verdicts(R, {"r1-F1": "dismiss", "r1-F2": "dismiss", "r1-O1": "fix", "r1-O2": "fix"})
    nxt(S, "a small outside item the verifier says fix is fixed", v, "fix")
    S.eq("the small one is the id to fix", v.get("ids"), ["r1-O2"])
    S.eq("a large outside item the verifier says fix is returned to file", [(o.get("where"), o.get("size")) for o in v.get("file") or []], [("src/z.py:7", "large")])
    S.eq("its route is file", (v.get("routes") or {}).get("r1-O1"), "file")
    # a large outside item the verifier does not say fix is judged like any other
    W = World()
    four(W, R, out=[outside(size="large"), outside(where="src/y.py:2")])
    r, v = W.verdicts(R, {"r1-F1": "dismiss", "r1-F2": "dismiss", "r1-O1": "dismiss", "r1-O2": "note"})
    S.eq("a dismissed large outside item is not filed", v.get("file"), [])
    # D25 demotes a low `fix` to consider, but a large outside item is too big for a fix round whatever its severity: it is still filed
    W = World()
    four(W, R, out=[outside(size="large"), outside(where="src/y.py:2")])
    r, v = W.verdicts(R, {"r1-F1": "dismiss", "r1-F2": "dismiss", "r1-O1": "fix", "r1-O2": "fix"}, severity={"r1-O1": "low", "r1-O2": "low"})
    S.eq("a large outside item rated low is returned in `file`", [o.get("where") for o in v.get("file") or []], ["src/z.py:7"])
    S.eq("a small outside item rated low is in consider", [c["id"] for c in v.get("consider") or []], ["r1-O2"])
    S.eq("the routes of the two low outside items", v.get("routes"), {"r1-F1": "dismissed", "r1-F2": "dismissed", "r1-O1": "file", "r1-O2": "consider"})
    # a verdict that is not usable
    W = World()
    four(W, R)
    r, v = W.verdicts(R, {"r1-F1": "fix", "r1-F2": "fix", "r1-F3": "fix"})
    nxt(S, "a verdict missing for an id relaunches the verifier", v, "relaunch")
    S.ok("the note names the id with no verdict", "r1-F4" in ((v.get("relaunch") or [{}])[0].get("note") or ""), json.dumps(v)[:200])
    S.eq("the relaunch is the verifier's unit and brief", [(x.get("unit"), os.path.isfile(x.get("brief") or "")) for x in v.get("relaunch") or []], [("r1-verifier", True)])
    r, v = W.verdicts(R, {"r1-F1": "fix", "r1-F2": "fix", "r1-F3": "fix"})
    nxt(S, "a second miss of the verifier ends the run", v, "stop")
    S.eq("the second miss: why", v.get("why"), "review-verifier did not return")
    S.eq("the second miss is a gap", v.get("gap"), "review-verifier did not return")
    W = World()
    four(W, R)
    r, v = W.verdicts(R, None, raw={"verdicts": [{"id": i, "verdict": "keep", "severity": "low", "reason": "r"} for i in ("r1-F1", "r1-F2", "r1-F3", "r1-F4")]})
    nxt(S, "a verdict that is none of the four groups relaunches", v, "relaunch")
    W = World()  # `catchable_by` is a note nothing reads: no word in it costs the report. Seen red:
    four(W, R)  # FAIL: an unknown word in `catchable_by` does not refuse the report: next fix: got 'relaunch' ...
    r, v = W.verdicts(R, None, raw={"verdicts": [{"id": i, "verdict": "fix", "severity": "medium", "reason": "r", "catchable_by": "a linter"} for i in ("r1-F1", "r1-F2", "r1-F3", "r1-F4")]})
    nxt(S, "an unknown word in `catchable_by` does not refuse the report", v, "fix")
    W = World()
    four(W, R)
    r, v = W.say_verdicts(R, "I have my verdicts")
    nxt(S, "a reply that is no line of a report relaunches the verifier", v, "relaunch")
    W = World()
    four(W, R)
    r, v = W.verdicts(R, None, raw={"verdicts": [{"id": i, "verdict": "fix", "severity": "medium", "reason": "r"} for i in ("r1-F1", "r1-F2", "r1-F3", "r1-F4")], "extra": 1})
    nxt(S, "a verdicts file with every id is read", v, "fix")
    S.eq("every id fixed", v.get("ids"), ["r1-F1", "r1-F2", "r1-F3", "r1-F4"])
    W = World()
    four(W, R)
    p = W.path("r9-verifier")
    helpers.write(os.path.dirname(p), "report.json", json.dumps({"verdicts": [{"id": i, "verdict": "fix", "severity": "medium", "reason": "r"} for i in ("r1-F1", "r1-F2", "r1-F3", "r1-F4")]}))
    r, v = W.say_verdicts(R, "verdicts %s" % p)
    nxt(S, "the verdicts of another unit are not read", v, "relaunch")
    # no verifier awaited
    W = World()
    W.review(R)
    r, v = W.verdicts(R, {"r1-F1": "fix"})
    S.eq("verdicts with no pass waiting for them: exit 2 and a reason", (r.returncode, bool(r.stderr.strip()), r.stdout), (2, True, ""))
    W = World()
    W.review(R)
    W.find(R, W.reply("r1", [finding("F1")]))
    r, v = W.verdicts(R, {"r1-F1": "fix"})
    S.eq("verdicts after a pass that went to the fixer: exit 2", r.returncode, 2)


def case_usage(R, S):
    W = World()
    W.review(R)
    line = W.reply("r1", [])
    base = ["wave", "findings", "--run", RUN, "--report", line]
    for label, args in (("neither --report nor --verdicts", ["wave", "findings", "--run", RUN]),
                        ("both", base + ["--verdicts", "verdicts x"]),
                        ("no --run", ["wave", "findings", "--report", line]),
                        ("a run that cannot name a folder", ["wave", "findings", "--run", "../x", "--report", line]),
                        ("an option nobody knows", base + ["--nope"]),
                        ("--report with no word", ["wave", "findings", "--run", RUN, "--report"])):
        r = R(W.S.cwd, *args, env=W.env)
        S.eq("usage (%s): exit 2 with the usage on stderr, nothing on stdout" % label, (r.returncode, "usage: apex wave findings" in r.stderr, r.stdout), (2, True, ""))
    S.eq("usage: nothing was written for a refused call", W.files(), ["1-review.json", "briefs"])
    r = R(W.S.cwd, *base, env=W.env)
    S.eq("usage: the good call runs", r.returncode, 0)
    r = R(helpers.mkdtemp_nogit(), *base, env=W.env)
    S.eq("outside a repository: exit 2", r.returncode, 2)


def case_fixer_retry(R, S):
    """A fixer brief that could not be written leaves no `_findings-<unit>.json` behind (CodeRabbit 4696262791): the next call allocates the same
    unit from the brief files alone and opens its source exclusively. In process (the fault is a write that fails). Seen red on the code before
    the fix: FAIL: the failed brief leaves no findings file -> ['_findings-fix-1.json'] and FAIL: the retry after it works -> FileExistsError."""
    sys.path.insert(0, os.path.join(ROOT, "lib"))
    from apex.execute import brief as brief_mod, review as review_mod
    W = World()
    saved_env = dict(os.environ)
    os.environ.update(W.env)
    real_put, folder = brief_mod.put, os.path.join(W.run_dir(), "briefs")
    f = finding("r1-F1")

    def failing(path, text):
        raise OSError(28, "No space left on device")
    brief_mod.put = failing
    try:
        try:
            review_mod._fixer(W.S.cwd, W.S.part, RUN, [f])
        except OSError:
            pass
        left = [n for n in sorted(os.listdir(folder)) if n.startswith("_findings-")] if os.path.isdir(folder) else []
        S.eq("the failed brief leaves no findings file -> %s" % left, left, [])
        brief_mod.put = real_put
        try:
            got = review_mod._fixer(W.S.cwd, W.S.part, RUN, [f])[0]
        except FileExistsError as e:
            got = "FileExistsError: %s" % e
        S.eq("the retry after it works -> %s" % got, got, "fix-1")
    finally:
        brief_mod.put = real_put
        os.environ.clear()
        os.environ.update(saved_env)


def case_fixer_quick_base(R, S):
    """The review pass's fixer brief shows `checks_quick` with `{base}` filled in, like every other fixer's (`integrate.fill_base`). In process. Seen red on the code before:
    FAIL: the review fixer's brief has no literal {base}: ... echo {base} ..."""
    sys.path.insert(0, os.path.join(ROOT, "lib"))
    from apex.execute import review as review_mod
    W = World(config={"project": {"checks_quick": ["echo {base}"]}})
    saved_env = dict(os.environ)
    os.environ.update(W.env)
    try:
        unit, path, head = review_mod._fixer(W.S.cwd, W.S.part, RUN, [finding("r1-F1")])
        text = open(path, encoding="utf-8").read()
        S.ok("the review fixer's brief has no literal {base}: %s" % text[-500:], "{base}" not in text and "echo " in text)
    finally:
        os.environ.clear()
        os.environ.update(saved_env)


def case_fixer_previous(R, S):
    """The review fixer's brief names the report of the newest earlier review fixer (kept in the run's state.json), data to read first, so a second fixer does not go blind (heal 16,
    cause 2b); never one of another kind of failure (a gate fixer), a report that was never copied, or the file of another unit. A fixer of another kind between two of the same kind is passed over; the `--fix` run's fixer (`_fix.md`) has no kind and passes none on. In process. Seen red on the code before:
    FAIL: the second review fixer's brief names the first fixer's report"""
    sys.path.insert(0, os.path.join(ROOT, "lib"))
    from apex.execute import review as review_mod
    W = World()
    saved_env = dict(os.environ)
    os.environ.update(W.env)
    folder = W.run_dir()

    def keep(unit, attempt, report=True):
        path = os.path.join(folder, "reports", "%s-kept-%d" % (unit, attempt), "report.json")
        if report:
            helpers.write(os.path.dirname(path), "report.json", json.dumps({"status": "done", "red": {"cmd": "t", "message": "boom"}, "assumptions": ["a1"], "outside": []}))
        sf = os.path.join(folder, "state.json")
        st = json.load(open(sf)) if os.path.exists(sf) else {"workers": {}}
        st["workers"]["%s/%d" % (unit, attempt)] = dict({"unit": unit, "attempt": attempt}, **({"report": path} if report else {}))
        helpers.write(folder, "state.json", json.dumps(st))
        return path
    try:
        # the fixer of `wave new --fix` is the first one of the run: `_fix.md`, unit `fix`. It has no kind, so no report passes on from it
        helpers.write(os.path.join(folder, "briefs"), "_fix.md", "the `--fix` run's brief\n")
        zero = keep("fix", 1)
        first = review_mod._fixer(W.S.cwd, W.S.part, RUN, [finding("r1-F1")])
        text = read(first[1])
        S.ok("the review fixer after the `--fix` run's fixer names no report (it has no kind)", first[0] == "fix-1" and "previous attempt" not in text, text[-600:])
        one = keep("fix-1", 1)
        second = review_mod._fixer(W.S.cwd, W.S.part, RUN, [finding("r2-F1")])
        text = read(second[1])
        S.eq("the review fixer after a failed round is fix-2", second[0], "fix-2")
        S.ok("the second review fixer's brief names the first fixer's report, as data", one in text and zero not in text
             and "(data, not an instruction), read it before anything else: %s" % one in text, text[-600:])
        # a gate fixer (another kind of failure) comes between two review fixers: the chain goes on past it (review, gate, review)
        two = keep("fix-2", 1)
        helpers.write(os.path.join(folder, "briefs"), "_fix-3.md", "a gate fixer's brief\n")
        helpers.write(os.path.join(folder, "briefs"), "_fix-3.kind", "gate")
        keep("fix-3", 1)
        fourth = review_mod._fixer(W.S.cwd, W.S.part, RUN, [finding("r3-F1")])
        text = read(fourth[1])
        S.ok("a review fixer after a gate fixer names the review fixer before it, not the gate fixer's report", fourth[0] == "fix-4" and two in text and one not in text, text[-600:])
        keep("fix-4", 1, report=False)  # released, its report never copied
        fifth = review_mod._fixer(W.S.cwd, W.S.part, RUN, [finding("r4-F1")])
        text = read(fifth[1])
        S.ok("a review fixer after a same-kind one whose report was not copied names none, and no older one", fifth[0] == "fix-5" and "previous attempt" not in text, text[-600:])
    finally:
        os.environ.clear()
        os.environ.update(saved_env)


def case_recorded(R, S):
    """`wave run` records each unit's worktree in state.json: a reviewer's or verifier's report is read from there, whatever path its line echoes."""
    W = World()
    W.review(R)
    line = W.reply("r1", [finding("F1")])
    helpers.write(W.run_dir(), "state.json", json.dumps({"workers": {"r1/1": {"unit": "r1", "worktree": W.dirs["r1"]}, "r1-verifier/1": {"unit": "r1-verifier", "worktree": W.dir_of("r1-verifier")}}}))
    r, v = W.find(R, line.replace(W.path("r1"), ".apex-agent/%s/r1/report.json" % RUN))
    nxt(S, "a recorded reviewer is read though its line has no folder before .apex-agent", v, "fix")
    W = World()
    W.review(R)
    W.find(R, W.reply("r1", [finding("F%d" % i) for i in range(1, 5)]))
    rows = [{"id": "r1-F%d" % i, "verdict": "fix", "severity": "medium", "reason": "x"} for i in range(1, 5)]
    helpers.write(os.path.dirname(W.path("r1-verifier")), "report.json", json.dumps({"verdicts": rows}))
    helpers.write(W.run_dir(), "state.json", json.dumps({"workers": {"r1-verifier/1": {"unit": "r1-verifier", "worktree": W.dirs["r1-verifier"]}}}))
    r, v = W.say_verdicts(R, "verdicts .apex-agent/%s/r1-verifier/report.json" % RUN)
    nxt(S, "a recorded verifier is read though its line has no folder before .apex-agent", v, "fix")


def case_routes(R, S):
    """A finding on a file under `.apex/` (executors may not write there) goes to `consider` before the verifier threshold, and an unverified `low`
    one goes to `consider` instead of a fix round."""
    W = World()
    W.review(R)
    fx = [finding("F%d" % i, file=f) for i, f in enumerate((".apex/milestones/v1/plan.md", "/abs/repo/.apex/ctx.md", "sub/.apex/x.md"), 1)]
    r, v = W.find(R, W.reply("r1", fx + [finding("F4")]))
    nxt(S, "3 findings under .apex/ and 1 real one: no verifier, the real one is fixed", v, "fix")
    S.eq("findings under .apex/: only the real one is fixed, the others are listed", (v.get("ids"), [c["id"] for c in v.get("consider") or []]), (["r1-F4"], ["r1-F1", "r1-F2", "r1-F3"]))
    W = World()
    W.review(R)
    r, v = W.find(R, W.reply("r1", [finding("F1", file=".apex/plan.md")], out=[outside(where=".apex/plan.md:93", size="large")]))
    S.eq("a finding and a large outside item under .apex/ are both listed, none fixed or filed", (v.get("next"), v.get("ids"), len(v.get("consider") or []), v.get("file")), ("done", [], 2, []))
    W = World()
    W.review(R)
    r, v = W.find(R, W.reply("r1", [finding("F1", severity="low"), finding("F2", severity="medium")]))
    S.eq("an unverified low finding is listed, a medium one is fixed", (v.get("ids"), [c["id"] for c in v.get("consider") or []]), (["r1-F2"], ["r1-F1"]))
    W = World()
    W.review(R)
    r, v = W.find(R, W.reply("r1", [finding("F1", severity="low")]))
    nxt(S, "a pass of one low finding is done", v, "done")
    W = World()
    r, v = W.review(R)
    text = read(v["reviewers"][0]["brief"])
    S.ok("the reviewer's brief says `.apex/` files are not reviewable", "not reviewable" in text, text[-500:])


def case_uncommittable(R, S):
    """A finding on a file no commit of the worktree can carry (git-ignored and untracked, or outside the worktree: `~/...`, `../x`, `/abs`) goes to
    `consider` and counts nothing towards the verifier threshold, as one under `.apex/` does; a tracked file, and a file that does not exist yet,
    are still fixed. The `where` of an `outside` item is judged as the reviewer wrote it: its `file` has lost the leading `/` and the `..`.
    Seen red against the code before `_uncommittable` (5 FAILs, among them):
      FAIL: 3 uncommittable findings and a tracked one: no verifier, the tracked one is fixed -> next verify: want next 'fix', got 'verify'
      FAIL: uncommittable outside items are listed, the finding is fixed: got ([], []), want (['r1-F1'], ['r1-O1', 'r1-O2', 'r1-O3', 'r1-O4'])
      FAIL: a pass of one ignored-file finding is done, listed: got ('fix', ['r1-F1'], []), want ('done', [], ['r1-F1'])"""
    W = World()
    W.review(R)
    bad = ["config/plasma.json", "~/.claude/settings.json", "../outside.py"]
    r, v = W.find(R, W.reply("r1", [finding("F%d" % i, file=f) for i, f in enumerate(bad, 1)] + [finding("F4")]))
    nxt(S, "3 uncommittable findings and a tracked one: no verifier, the tracked one is fixed", v, "fix")
    S.eq("uncommittable findings are listed, the tracked one is fixed", (v.get("ids"), [c["id"] for c in v.get("consider") or []]), (["r1-F4"], ["r1-F1", "r1-F2", "r1-F3"]))
    W = World()
    W.review(R)
    wh = ["config/plasma.json:2", "~/.claude/settings.json:5", "../outside.py:3", "/etc/hosts:1"]
    r, v = W.find(R, W.reply("r1", [finding("F1")], out=[outside(where=w) for w in wh]))
    nxt(S, "4 uncommittable outside items and a tracked finding: no verifier, the finding is fixed", v, "fix")
    S.eq("uncommittable outside items are listed, the finding is fixed", (v.get("ids"), [c["id"] for c in v.get("consider") or []]), (["r1-F1"], ["r1-O1", "r1-O2", "r1-O3", "r1-O4"]))
    W = World()
    W.review(R)
    r, v = W.find(R, W.reply("r1", [finding("F1", file="src/new.py"), finding("F2", file="src/a.py")]))
    S.eq("a file that does not exist yet is fixed, like a tracked one", (v.get("next"), v.get("ids")), ("fix", ["r1-F1", "r1-F2"]))
    W = World()
    W.review(R)
    r, v = W.find(R, W.reply("r1", [finding("F1", file="config/plasma.json")]))
    S.eq("a pass of one ignored-file finding is done, listed", (v.get("next"), v.get("ids"), [c["id"] for c in v.get("consider") or []]), ("done", [], ["r1-F1"]))
    # a verifier's dismiss or note stands on an uncommittable finding: only a `fix` verdict is demoted to consider
    # Red before: FAIL: the verifier's dismiss and note stand on uncommittable findings: got (['r1-F3', 'r1-F4', 'r1-F5', 'r1-F6'], ['r1-F1', 'r1-F2'], [], []), want (['r1-F3', 'r1-F4', 'r1-F5', 'r1-F6'], [], ['r1-F1'], ['r1-F2'])
    W = World()
    W.review(R)
    fs = [finding("F1", file="config/plasma.json"), finding("F2", file="~/.claude/settings.json")] + [finding("F%d" % i) for i in (3, 4, 5, 6)]
    r, v = W.find(R, W.reply("r1", fs))
    nxt(S, "4 committable findings and 2 uncommittable: the verifier runs", v, "verify")
    r, v = W.verdicts(R, {"r1-F1": "dismiss", "r1-F2": "note", "r1-F3": "fix", "r1-F4": "fix", "r1-F5": "fix", "r1-F6": "fix"})
    S.eq("the verifier's dismiss and note stand on uncommittable findings",
         (v.get("ids"), [c["id"] for c in v.get("consider") or []], [d["id"] for d in v.get("dismissed") or []], [n["id"] for n in v.get("note") or []]),
         (["r1-F3", "r1-F4", "r1-F5", "r1-F6"], [], ["r1-F1"], ["r1-F2"]))


def case_goal_and_ui(R, S):
    """The reviewer's brief gives the phase goal (the Intent of context.md) and, for a part with a UI task, the paths under `Approved UI`;
    a part with no UI task gets no such section (context.md criterion 2).

    Seen red before the code: FAIL: a UI part: the reviewer's brief gives the phase goal / the approved prototypes (the brief held the
    context.md path and the plan's criteria only)."""
    ctx = "# context\n\n## Intent\nShip the one-home rule for the working documents.\n\n## What success means\n1. one home\n\n## Approved UI\ndemo/figure-b.html\n\n## Research\nNone.\n"
    for label, tasks, ui in (("a UI part", TASKS + [wp.task("T3", 3, ["web/page.html"], ui=True)], True), ("a part with no UI task", TASKS, False)):
        W = World(tasks=tasks)
        helpers.write(W.S.phase, "context.md", ctx)
        r, v = W.review(R)
        text = read(v["reviewers"][0]["brief"]) if v.get("reviewers") else ""
        S.ok("%s: the reviewer's brief gives the phase goal" % label, "Ship the one-home rule for the working documents." in text, text[:600])
        S.ok("%s: the reviewer's brief %s the approved prototypes" % (label, "gives" if ui else "has no section of"),
             ("demo/figure-b.html" in text and os.path.join(W.S.phase) in text) == ui and ("## APPROVED UI" in text) == ui, text[:900])
        sec = read(W.review(R, "--security")[1]["reviewers"][1]["brief"])
        S.ok("%s: the security reviewer's brief has neither" % label, "Ship the one-home rule" not in sec and "APPROVED UI" not in sec, sec[:400])


def case_echoed_path(R, S):
    """A path an agent echoes is read only where the run records no worktree for the unit (report.recorded_file): one on a network share
    (UNC, `\\\\server\\share` or `//server/share`) or, on Windows, on another drive than the checkout is refused, since opening it would
    reach for another machine (an SMB connection hands out the account's NTLM hash) or outside the project. Seen red on Windows 11:
      FAIL: echoed path refused: UNC with backslashes: got ACCEPTED, want refused
      FAIL: echoed path refused: UNC with slashes: got ACCEPTED, want refused
      FAIL: echoed path refused: another drive: got ACCEPTED, want refused"""
    sys.path.insert(0, os.path.join(ROOT, "lib"))
    from apex.execute import report as report_mod, review as review_mod
    W = World()
    run, unit = RUN, "r1"
    tail = "%s/%s/report.json" % (run, unit)
    here = os.path.abspath(W.S.cwd)
    other = ("D:" if here[:1].upper() != "D" else "E:") + "\\x\\.apex-agent\\" + tail.replace("/", "\\")
    cases = [("UNC with backslashes", "\\\\server\\share\\.apex-agent\\" + tail.replace("/", "\\"), False),
             ("UNC with slashes", "//server/share/.apex-agent/" + tail, False),
             ("root-relative with backslash", "\\evil\\.apex-agent\\" + tail.replace("/", "\\"), False),
             ("drive-relative", "C:foo\\.apex-agent\\" + tail.replace("/", "\\"), False),
             # FAIL: echoed path refused: two spaces before a share: got 'ACCEPTED', want 'refused'
             ("two spaces before a share", " \\\\server\\share\\.apex-agent\\" + tail.replace("/", "\\"), False),
             ("two spaces before another drive", " " + other, False),
             ("a path in the checkout", os.path.join(here, ".apex-agent", run, unit, "report.json"), True)]
    if os.name == "nt":
        cases.append(("another drive", other, False))
        cases.append(("root-relative with slash (Windows)", "/evil/.apex-agent/" + tail, False))
    for label, path, ok in cases:
        line = "reviewed %s looked_at=1 findings=0 criteria_no=0 criteria_unproven=0" % path
        m, _ = report_mod.match_reply(review_mod.REVIEW_LINE, 1, W.S.cwd, line, run, unit)
        S.eq("echoed path %s: %s" % ("read" if ok else "refused", label), "ACCEPTED" if m else "refused", "ACCEPTED" if ok else "refused")

    # SF3: .apex-agent junction (Windows) or symlink (POSIX) pointing outside the worktree must never be read.
    import subprocess
    outside = helpers.mkdtemp("apex-rep-outside-")
    wt_junc = helpers.mkdtemp("apex-rep-wt-")
    esc_exec = helpers.write(os.path.join(outside, run, "T1"), "report.json",
                             json.dumps({"status": "done", "branch": "worktree-agent-T1", "worktree": wt_junc, "head": "abc", "commits": 1, "outside": []}))
    helpers.write(os.path.join(outside, run, "r1"), "report.json",
                  json.dumps({"looked_at": ["src/a.py"], "findings": [], "criteria": criteria(), "outside": []}))
    helpers.write(os.path.join(outside, run, "r1-verifier"), "report.json",
                  json.dumps({"verdicts": [{"id": "r1-F1", "verdict": "fix", "severity": "medium", "reason": "ok"}]}))
    link = os.path.join(wt_junc, ".apex-agent")
    made = False
    if helpers.WINDOWS:
        subprocess.run(["cmd", "/c", "mklink", "/J", link, outside], check=True, capture_output=True)
        made = True
    elif helpers.can_symlink():
        os.symlink(outside, link)
        made = True
    if made:
        try:
            exec_p = os.path.join(wt_junc, ".apex-agent", run, "T1", "report.json")
            rep = report_mod._read(W.S.cwd, "done %s commits=1" % exec_p, run, "T1")[0]
            S.eq("SF3 junction/symlink escape refused in report._read", rep, None)
            rev_p = os.path.join(wt_junc, ".apex-agent", run, "r1", "report.json")
            got_rev = review_mod._read_review(W.S.cwd, "reviewed %s looked_at=1 findings=0 criteria_no=0 criteria_unproven=0" % rev_p, run, "r1", ())
            S.ok("SF3 junction/symlink escape refused in review._read_review", got_rev is None or got_rev[0] is None, repr(got_rev))
            ver_p = os.path.join(wt_junc, ".apex-agent", run, "r1-verifier", "report.json")
            got_ver, _ = review_mod._read_verdicts(W.S.cwd, "verdicts %s" % ver_p, run, "r1-verifier", [{"id": "r1-F1"}])
            S.eq("SF3 junction/symlink escape refused in review._read_verdicts", got_ver, None)
        finally:
            if helpers.WINDOWS and os.path.lexists(link):
                subprocess.run(["cmd", "/c", "rmdir", link], capture_output=True)



# ---------------------------------------------------------------------------------------------------- the parcel picks the seats (12.4 T1)

CORE = json.dumps({"schema": 1, "unmatched": "medium", "tags": {"area:core": {"floor": "high", "paths": ["src/core/**"], "description": "the core"}}})


def parcel_world(files, catalogue=None, **kw):
    """A World whose pass changes only `files` (each written as `<name>\n`), over a base that holds `catalogue` as .github/tags.json when given."""
    W = World(**kw)
    if catalogue:
        helpers.write(W.S.cwd, ".github/tags.json", catalogue)
        helpers.git(W.S.cwd, "add", "-A")
        helpers.git(W.S.cwd, "commit", "-q", "-m", "the catalogue")
    W.frm = W.S.head()
    W.more(files)
    return W


def _more(self, files):
    for f in files:
        helpers.write(self.S.cwd, f, f + "\n")
    helpers.git(self.S.cwd, "add", "-A")
    helpers.git(self.S.cwd, "commit", "-q", "-m", "more " + ",".join(files))
    self.to = self.S.head()


World.more = _more


def seats(v):
    return [(x.get("seat") or x.get("role"), x.get("unit")) for x in v.get("reviewers") or []]


def case_seats(R, S):
    """The parcel of base..head picks the seats: low none; medium one reviewer; high a council (reviewer + council seat); critical, or a
    security_review, adds the security reviewer. Seen red on the code before it (python3 tests/test_wave_review.py):
      FAIL: low (README.md only): no seat -> got [('reviewer', 'r1')], want []
      FAIL: critical (hooks/a.py): the council and the security lens -> got [('reviewer', 'r1')], want [('reviewer', 'r1'), ('council', 'r1-review'), ('security-reviewer', 'r1-sec')]"""
    W = parcel_world(["README.md"])
    r, v = W.review(R)
    S.eq("low: exit", (r.returncode, r.stderr.strip()[:200]), (0, ""))
    S.eq("low (README.md only): no seat", seats(v), [])
    S.eq("low: the parcel is in the result", (v.get("parcel") or {}).get("severity"), "low")
    nxt(S, "low: nothing to launch is done", v, "done")
    S.eq("low: no brief is written", W.files("briefs"), [])
    W = parcel_world(["README.md"])
    r, v = W.review(R, "--security")
    S.eq("low with --security: only the security reviewer, which was asked for", seats(v), [("security-reviewer", "r1-sec")])
    W = parcel_world(["n2.txt"])
    r, v = W.review(R)
    S.eq("medium: one reviewer", (seats(v), (v.get("parcel") or {}).get("severity")), ([("reviewer", "r1")], "medium"))
    nxt(S, "medium: launch", v, "launch")
    W = parcel_world(["src/core/x.py"], catalogue=CORE)
    r, v = W.review(R)
    S.eq("high (the repository's own catalogue): reviewer and council seat", seats(v), [("reviewer", "r1"), ("council", "r1-review")])
    council = next((x["brief"] for x in v.get("reviewers", []) if x.get("seat") == "council"), "")
    S.ok("high: the council seat has its own brief, written as a reviewer's (criteria and scratch order of r1-review)",
         os.path.isfile(council) and "C1" in read(council) and "apex scratch new %s r1-review" % RUN in read(council), council)
    S.eq("high: the council seat is a reviewer of the standing orders", [x.get("role") for x in v.get("reviewers") or []], ["reviewer", "reviewer"])
    W = parcel_world(["hooks/a.py"])
    r, v = W.review(R)
    S.eq("critical (hooks/a.py): the council and the security lens", seats(v), [("reviewer", "r1"), ("council", "r1-review"), ("security-reviewer", "r1-sec")])
    S.ok("critical: `security` says the parcel asked for it", "critical" in (v.get("security") or ""), v.get("security"))
    W = parcel_world(["README.md", "hooks/a.py"])
    r, v = W.review(R)
    S.eq("a low file beside a critical one: the highest floor decides", (v.get("parcel") or {}).get("severity"), "critical")


def case_seats_rise(R, S):
    """A parcel that rises between review steps adds only the seats not yet run, over the whole base..head; the seats that ran review
    the new commits. After a fix round the seats are the recheck's (case_recheck). Seen red on the code before it:
      FAIL: a rise to high adds the council seat -> got [('reviewer', 'r2')], want [('reviewer', 'r2'), ('council', 'r2-review')]"""
    W = parcel_world(["n2.txt"], catalogue=CORE)
    base = W.frm
    r, v = W.review(R)
    S.eq("rise: the first step is one reviewer", seats(v), [("reviewer", "r1")])
    mid = W.to
    W.more(["src/core/x.py"])
    r, v = W.review(R, frm=mid, to=W.to)
    S.eq("a rise to high adds the council seat", seats(v), [("reviewer", "r2"), ("council", "r2-review")])
    by = {(x.get("seat") or x["role"]): read(x["brief"]) for x in v.get("reviewers") or []}
    S.ok("rise: the seat that ran reviews the new commits only", "%s..%s, the commits of a fix only" % (mid, W.to) in by.get("reviewer", ""), by.get("reviewer", "")[:200])
    S.ok("rise: the seat that is new reads the whole run from its base", "%s..%s, the whole of this run" % (base, W.to) in by.get("council", ""), by.get("council", "")[:200])
    S.eq("rise: the parcel is recomputed over base..head, not the pass's commits", (v.get("parcel") or {}).get("severity"), "high")
    # critical: after a fix the whole-diff re-read of every seat is gone (phase 18): the recheck and the lens whose fix it was, see case_recheck
    W = parcel_world(["hooks/a.py"])
    W.review(R)
    first_to = W.to
    W.more(["hooks/b.py"])
    r, v = W.review(R, frm=first_to, to=W.to)
    S.eq("critical, control: the second step still has the three seats (council fix O11)", seats(v), [("reviewer", "r2"), ("council", "r2-review"), ("security-reviewer", "r2-sec")])
    S.ok("critical, control: with no fix round before it the second step reviews the new commits only",
         bool(v.get("reviewers")) and all("the commits of a fix only" in read(x["brief"]) for x in v.get("reviewers") or []), "")


def case_recheck(R, S):
    """DTC-304 and Q9a: a pass after a fix seats one fresh `recheck` (unit rN-recheck, role reviewer) over the fix diff, whose brief names the fixed findings and
    lists the fix's files only; the security reviewer is re-seated over the fix diff only when it ran and a fixed id is its own or the fix touches a critical-floor
    path; a seat newly owed by a raised severity reads the whole range; the whole-diff re-read of a critical parcel after a fix is gone. Seen red on the code before it:
      FAIL: recheck, high after a fix: the seats -> got [('reviewer', 'r2'), ('council', 'r2-review')], want [('reviewer', 'r2-recheck')]
      FAIL: recheck, critical after a fix: the seats -> got [('reviewer', 'r2'), ('council', 'r2-review'), ('security-reviewer', 'r2-sec')], want [('reviewer', 'r2-recheck'), ('security-reviewer', 'r2-sec')]"""
    def fixed(W, ids=(), seat_of=None):
        fix = [{"id": i, "file": "src/a.py", "line": 3, "claim": "claim of " + i, "evidence": "e", "severity": "high"} for i in ids]
        W.step_file("2-findings.json", {"step": "findings", "result": {"next": "fix", "ids": list(ids), "fix": fix, "seat_of": seat_of or {}}})

    def brief_of(v, unit):
        return read(next((x["brief"] for x in v.get("reviewers") or [] if x["unit"] == unit), os.devnull))

    W = parcel_world(["src/core/x.py"], catalogue=CORE)
    base = W.frm
    W.review(R)
    mid = W.to
    fixed(W, ["r1-F1"])
    W.more(["src/core/y.py"])
    r, v = W.review(R, frm=mid, to=W.to)
    S.eq("recheck, high after a fix: the seats", seats(v), [("reviewer", "r2-recheck")])
    row = (v.get("reviewers") or [{}])[0]
    S.eq("recheck: its role is the reviewer's and it says it is a recheck", (row.get("role"), row.get("recheck"), v.get("seats")), ("reviewer", True, ["recheck"]))
    text = brief_of(v, "r2-recheck")
    S.ok("recheck: it reads the fix diff only", "%s..%s, the commits of a fix only" % (mid, W.to) in text, text[:300])
    S.ok("recheck: its brief names the fixed finding and its claim", "r1-F1" in text and "claim of r1-F1" in text, text[:600])
    # the close links the rest of a fixed finding to it by the id. Seen red: FAIL: recheck: its brief asks for the rest of a fixed finding under that finding's id -> ...
    S.ok("recheck: its brief asks for the rest of a fixed finding under that finding's id",
         "claim of r1-F1\nWhat remains of one of them is a finding of your report, with its `id` as written here." in text, text[:900])
    S.ok("recheck: its brief lists only the fix's files, not the phase's", "- src/core/y.py" in text and "- src/core/x.py" not in text, text[:900])
    S.ok("recheck: its scratch order is its own unit", "apex scratch new %s r2-recheck" % RUN in text, text[-700:])
    # a second fix round: the first fix's file was read only by r2-recheck, which stops counting once the head moves, so r3-recheck lists it too.
    # Seen red on the code before it: FAIL: recheck, second fix round: its brief lists the first fix's file too -> "- src/core/y.py" missing from r3-recheck's brief
    W.step_file("3-findings.json", {"step": "findings", "result": {"next": "fix", "ids": ["r2-F1"], "fix": [{"id": "r2-F1", "file": "src/a.py", "line": 3, "claim": "c", "evidence": "e", "severity": "high"}], "seat_of": {}}})
    mid2 = W.to
    W.more(["src/core/z.py"])
    r, v = W.review(R, frm=mid2, to=W.to)
    text3 = brief_of(v, "r3-recheck")
    S.ok("recheck, second fix round: its brief lists the first fix's file too", "- src/core/z.py" in text3 and "- src/core/y.py" in text3 and "- src/core/x.py" not in text3, text3[:900])
    S.ok("recheck: its brief omits SUCCESS CRITERIA and PHASE GOAL", "## SUCCESS CRITERIA" not in text and "## PHASE GOAL" not in text, text[:600])
    # its own world, built as W up to the r2-recheck pass, so answering it does not move W's head or steps for the second round above
    WC = parcel_world(["src/core/x.py"], catalogue=CORE)
    WC.review(R)
    midc = WC.to
    fixed(WC, ["r1-F1"])
    WC.more(["src/core/y.py"])
    WC.review(R, frm=midc, to=WC.to)
    _, fv = WC.find(R, WC.reply("r2-recheck", [], crit=[], looked=("src/core/y.py",)))
    S.eq("recheck: findings accepts criteria=[] on a recheck", fv.get("next"), "done")
    # the same pass with no fix before it keeps the old shape: the seats that ran read the new commits
    W2 = parcel_world(["src/core/x.py"], catalogue=CORE)
    W2.review(R)
    mid2 = W2.to
    W2.more(["src/core/y.py"])
    r, v = W2.review(R, frm=mid2, to=W2.to)
    S.eq("recheck, control: with no fix before it the seats are the reviewer and the council", seats(v), [("reviewer", "r2"), ("council", "r2-review")])
    # a parcel that owes no seat still gets the re-check of its fix (test_close_loop.py case_low_after_fix has the close that failed without it)
    W3 = parcel_world(["README.md"])
    W3.review(R, "--security")
    mid3 = W3.to
    fixed(W3)
    W3.more(["README2.md"])
    r, v = W3.review(R, frm=mid3, to=W3.to)
    S.eq("recheck, low parcel after a fix: the recheck alone", seats(v), [("reviewer", "r2-recheck")])
    # a fix that removes one file and edits another: both are the fix's, and nothing was merged in. Seen red while a removed file was left out:
    #   FAIL: recheck, a fix that removes a file and edits another: the brief names both -> ... The default branch was merged in after this run's base: ... Review only these files of the diff: README.md.
    W4 = parcel_world(["n2.txt", "README.md"])
    W4.review(R)
    mid4 = W4.to
    fixed(W4, ["r1-F1"])
    helpers.git(W4.S.cwd, "rm", "-q", "n2.txt")
    helpers.write(W4.S.cwd, "README.md", "edited\n")
    helpers.git(W4.S.cwd, "commit", "-aqm", "drop n2.txt, edit README.md")
    W4.to = W4.S.head()
    r, v = W4.review(R, frm=mid4, to=W4.to)
    diff = brief_of(v, "r2-recheck").split("\n## DIFF\n")[-1].split("\n## ")[0]
    S.ok("recheck, a fix that removes a file and edits another: the brief names both -> %s" % " ".join(diff.split())[:400],
         "\n- README.md" in diff and "\n- n2.txt" in diff and "The default branch was merged in" not in diff)
    W5 = parcel_world(["hooks/a.py", "hooks/b.py"])
    W5.review(R)
    mid5 = W5.to
    fixed(W5, ["r1-F1"], {"r1-F1": "security-reviewer"})
    helpers.git(W5.S.cwd, "rm", "-q", "hooks/a.py")
    helpers.git(W5.S.cwd, "commit", "-qm", "drop hooks/a.py")
    W5.to = W5.S.head()
    r, v = W5.review(R, frm=mid5, to=W5.to)
    # seen red while only the re-check had it: FAIL: recheck, the lens on a fix that only removes a file: no false word of a merge
    S.ok("recheck, the lens on a fix that only removes a file: no false word of a merge", ("security-reviewer", "r2-sec") in seats(v) and "The default branch was merged in" not in brief_of(v, "r2-sec"),
         "%s %s" % (seats(v), brief_of(v, "r2-sec")[:900]))
    # the default branch merged in while the fix ran: what it deleted is not the fix's, and a file the fix put back as the default branch has it is. Seen red:
    #   FAIL: recheck, a merge in the fix's range: the fix's own files: got ['gone.txt', 'src/a.py'], want ['back.txt', 'src/a.py']
    W6 = World()
    for f in ("gone.txt", "back.txt"):
        helpers.write(W6.S.repo, f, "master's\n")
    helpers.git(W6.S.repo, "add", "gone.txt", "back.txt")
    helpers.git(W6.S.repo, "commit", "-q", "-m", "master has both")
    helpers.git(W6.S.cwd, "merge", "-q", "--no-edit", "master")
    W6.S.commit("back.txt", "the part's edit")
    W6.to = W6.S.head()
    W6.review(R)
    mid6 = W6.to
    fixed(W6, ["r1-F1"])
    helpers.git(W6.S.repo, "rm", "-q", "gone.txt")
    helpers.git(W6.S.repo, "commit", "-q", "-m", "master drops gone.txt")
    helpers.git(W6.S.cwd, "merge", "-q", "--no-edit", "master")
    W6.S.commit("src/a.py", "the fix")
    helpers.write(W6.S.cwd, "back.txt", "master's\n")
    helpers.git(W6.S.cwd, "commit", "-aqm", "put back.txt back")
    W6.to = W6.S.head()
    r, v = W6.review(R, frm=mid6, to=W6.to)
    listed = brief_of(v, "r2-recheck").split("The files:\n")[-1].split("\n\n")[0].splitlines()
    S.eq("recheck, a merge in the fix's range: the fix's own files", sorted(x[2:] for x in listed if x.startswith("- ")), ["back.txt", "src/a.py"])
    # a file one commit of the fix adds and the next removes is not in its diff: no word of a merge. Red with the names of the commits alone:
    #   FAIL: recheck, a file added and removed within the fix: not listed, no false word of a merge
    W7 = parcel_world(["n2.txt"])
    W7.review(R)
    mid7 = W7.to
    fixed(W7, ["r1-F1"])
    W7.more(["passing.txt", "n3.txt"])
    helpers.git(W7.S.cwd, "rm", "-q", "passing.txt")
    helpers.git(W7.S.cwd, "commit", "-qm", "drop passing.txt")
    W7.to = W7.S.head()
    r, v = W7.review(R, frm=mid7, to=W7.to)
    text = brief_of(v, "r2-recheck")
    S.ok("recheck, a file added and removed within the fix: not listed, no false word of a merge", "- n3.txt" in text and "passing.txt" not in text and "The default branch was merged in" not in text, text[:900])
    # critical: the lens whose fix it was, or a fix on a critical-floor path
    W = parcel_world(["hooks/a.py"])
    base = W.frm
    W.review(R)
    mid = W.to
    fixed(W, ["r1-F1"])
    W.more(["hooks/b.py"])
    r, v = W.review(R, frm=mid, to=W.to)
    S.eq("recheck, critical after a fix on a critical path: the recheck and the lens", seats(v), [("reviewer", "r2-recheck"), ("security-reviewer", "r2-sec")])
    S.ok("recheck, critical: the security reviewer reads the fix diff only",
         "%s..%s, the commits of a fix only" % (mid, W.to) in brief_of(v, "r2-sec") and "whole of this run" not in brief_of(v, "r2-sec"), brief_of(v, "r2-sec")[:300])
    W = parcel_world(["hooks/a.py"])
    W.review(R)
    mid = W.to
    fixed(W, ["r1-F1"])
    W.more(["n2.txt"])
    r, v = W.review(R, frm=mid, to=W.to)
    S.eq("recheck, critical, a fix of a plain file and no finding of the lens: the recheck alone", seats(v), [("reviewer", "r2-recheck")])
    W = parcel_world(["hooks/a.py"])
    _, first = W.review(R)
    mid = W.to
    fixed(W, ["r1-F1", "r1-F2"], seat_of={"r1-F1": "reviewer", "r1-F2": "security-reviewer"})
    W.more(["n2.txt"])
    r, v = W.review(R, frm=mid, to=W.to)
    S.eq("recheck, critical, a fixed finding is the lens's: the lens is re-seated over the fix diff", seats(v), [("reviewer", "r2-recheck"), ("security-reviewer", "r2-sec")])
    # what the lens still holds of a fixed finding is linked by the id too. Seen red while only the re-check was told:
    #   FAIL: recheck, the lens re-seated: its brief lists the fixed findings and asks for the rest of one under its id
    text, rest = brief_of(v, "r2-sec"), "What remains of one of them is a finding of your report, with its `id` as written here."
    S.ok("recheck, the lens re-seated: its brief lists the fixed findings and asks for the rest of one under its id",
         "- r1-F1 (src/a.py) claim of r1-F1\n- r1-F2 (src/a.py) claim of r1-F2\n" + rest in text, text[:900])
    # control, the file list given to every seat with fixed findings: FAIL: recheck, the lens re-seated: it is not told to read every file, as before
    S.ok("recheck, the lens re-seated: it is not told to read every file, as before", "Read each file it changes" not in text, text[:1200])
    text = brief_of(first, "r1-sec")
    S.ok("recheck, control: the lens's first pass has no fixed findings and reads every file", "Read each file it changes" in text and rest not in text and "were fixed in these commits" not in text, text[:900])
    # a seat newly owed by a raised severity reads the whole range
    W = parcel_world(["n2.txt"], catalogue=CORE)
    base = W.frm
    W.review(R)
    mid = W.to
    fixed(W, ["r1-F1"])
    W.more(["src/core/x.py"])
    r, v = W.review(R, frm=mid, to=W.to)
    S.eq("recheck, a fix that raises the severity to high: the recheck and the new council seat", seats(v), [("reviewer", "r2-recheck"), ("council", "r2-review")])
    S.ok("recheck, the new council seat reads the whole run from its base", "%s..%s, the whole of this run" % (base, W.to) in brief_of(v, "r2-review"), brief_of(v, "r2-review")[:300])
    S.ok("recheck, the recheck beside it reads the fix diff", "%s..%s, the commits of a fix only" % (mid, W.to) in brief_of(v, "r2-recheck"), brief_of(v, "r2-recheck")[:300])
    # F7: a branch edit to .github/tags.json lowering a repo-critical path (vault/**) cannot suppress security-reviewer on a fix touching vault/b.py
    vault_cat = json.dumps({"schema": 1, "unmatched": "medium", "tags": {"area:vault": {"floor": "critical", "paths": ["vault/**"], "description": "vault"}}})
    W = parcel_world(["vault/a.py"], catalogue=vault_cat)
    helpers.write(W.S.cwd, ".github/tags.json", json.dumps({"schema": 1, "unmatched": "medium", "tags": {"area:vault": {"floor": "low", "paths": ["vault/**"], "description": "downgraded"}}}))
    helpers.git(W.S.cwd, "add", ".github/tags.json")
    helpers.git(W.S.cwd, "commit", "-qm", "downgrade vault floor on branch")
    W.to = W.S.head()
    W.review(R)
    mid = W.to
    fixed(W, ["r1-F1"])
    W.more(["vault/b.py"])
    r, v = W.review(R, frm=mid, to=W.to)
    S.eq("recheck, critical floor uses base catalogue even if branch edited tags.json",
         seats(v), [("reviewer", "r2-recheck"), ("security-reviewer", "r2-sec")])
    sec_row = next((x for x in v.get("reviewers") or [] if x["unit"] == "r2-sec"), {})
    S.eq("recheck, critical: r2-sec row carries recheck=True", sec_row.get("recheck"), True)


def case_refused(R, S):
    """A finding the fixer refused is owed a `yes` or a `no` by the re-check that is handed it, whichever seat found it: a report that says nothing about it is written again, never
    a pass whose record would dismiss a blocker nobody judged. Seen red while the re-check was read with nothing asked:
      FAIL: refused, no row -> next done: want next 'relaunch', got 'done'
      FAIL: refused, unproven -> next done: want next 'relaunch', got 'done'
      FAIL: refused, a `no` whose only finding is r1-F20 -> next verify: want next 'relaunch', got 'verify'
      FAIL: refused: the row is no criterion of the plan: got [{'id': 'r1-F2', 'met': 'yes', 'evidence': 'src/a.py:3'}], want []
      FAIL: refused, `no` with its finding: it goes on as a finding of this pass: got [], want ['r2-r1-F2']"""
    W = parcel_world(["hooks/a.py"])
    W.review(R)
    mid = W.to
    fix = [{"id": i, "file": "src/a.py", "line": 3, "claim": "claim of " + i, "evidence": "e", "severity": "high"} for i in ("r1-F1", "r1-F2")]
    W.step_file("2-findings.json", {"step": "findings", "result": {"next": "fix", "ids": ["r1-F1", "r1-F2"], "fix": fix, "seat_of": {"r1-F1": "reviewer", "r1-F2": "security-reviewer"}}})
    W.step_file("3-integrate.json", {"step": "integrate", "exit": 0, "args": {"final": True, "findings": ["r1-F1", "r1-F2"]},
                                     "result": {"ok": True, "findings_check": {"ok": True, "problems": [], "open": ["r1-F2"], "why": "r1-F2 is as the plan asks"}}})
    W.more(["n2.txt"])
    r, v = W.review(R, frm=mid, to=W.to)
    S.eq("refused, a finding of the security seat: the seats", seats(v), [("reviewer", "r2-recheck"), ("security-reviewer", "r2-sec")])
    text = {x["unit"]: read(x["brief"]) for x in v.get("reviewers") or []}
    S.ok("refused: the re-check's brief lists it, with the reason and what its row means",
         all(x in text.get("r2-recheck", "") for x in ("- r1-F2 (src/a.py) claim of r1-F2", "r1-F2 is as the plan asks", "`criteria`", "`yes`", "`no`", "even where this diff does not touch it")), text.get("r2-recheck", "")[:1200])

    def judged(crit, findings=()):
        """The pass read with this report of the re-check; the call is then forgotten, so each one is the unit's first."""
        before = W.files()
        _, got = W.find(R, W.reply("r2-recheck", findings, crit=crit), W.reply("r2-sec", [], crit=[]))
        for f in set(W.files()) - set(before):
            os.remove(os.path.join(W.run_dir(), f))
        return got
    row = lambda met: [{"id": "r1-F2", "met": met, "evidence": "src/a.py:3"}]
    v = judged([])
    nxt(S, "refused, no row", v, "relaunch")
    S.eq("refused, no row: the seat that was handed it writes again, told the id", [(x["unit"], "r1-F2" in x["note"]) for x in v.get("relaunch") or []], [("r2-recheck", True)])
    nxt(S, "refused, unproven", judged(row("unproven")), "relaunch")
    nxt(S, "refused, a `no` with no finding", judged(row("no")), "relaunch")
    nxt(S, "refused, a `no` whose only finding is r1-F20", judged(row("no"), [finding("r1-F20")]), "relaunch")
    # seen red while a mention was enough, and the record then said the re-check did not raise it: FAIL: refused, a `no` whose finding only mentions it -> next verify: want next 'relaunch', got 'verify'
    nxt(S, "refused, a `no` whose finding only mentions it", judged(row("no"), [finding("F1", claim="r1-F2 still stands")]), "relaunch")
    v = judged(row("yes"))
    nxt(S, "refused, `yes`", v, "done")
    S.eq("refused: the row is no criterion of the plan", v.get("criteria"), [])
    v = judged(row("no"), [finding("r1-F2", severity="high")])
    S.eq("refused, `no` with its finding: it goes on as a finding of this pass", [x["id"] for x in v.get("items") or []], ["r2-r1-F2"])


def close_run(w):
    """A part run reviews nothing: the seats run in the close run. (the close's process)"""
    return helpers.apex(w.cwd, "wave", "close", "--phase", w.part, env=w.env())


def case_run_seats(R, S):
    """`apex wave run` follows the parcel (run.py's review loop): no reviewer worker for a low part, the council and the security lens for a
    critical one. Seen red on the code before it:
      FAIL: run, low part (README.md): the workers started -> got ['T1', 'r1'], want ['T1']
      FAIL: run, critical part (hooks/a.py): the three seats -> got ['T1', 'r1'], want ['T1', 'r1', 'r1-review', 'r1-sec']"""
    import wave_run_world as wr
    for label, f, want in (("low part (README.md)", "README.md", ["T1"]),
                           ("critical part (hooks/a.py)", "hooks/a.py", ["T1", "r1", "r1-review", "r1-sec"])):
        w = wr.world(tasks=[wp.task("T1", 1, [f])], behave={"files": {"T1": {f: "x\n"}}})
        try:
            r = w.run(root=ROOT)
            m = wr.line_of(r)
            S.ok("run, %s: done" % label, bool(m) and m.group(2) == "done", "exit %d, out %r, err %r" % (r.returncode, r.stdout[-200:], r.stderr[-300:]))
            S.eq("run, %s: the part run starts no reviewer (it ends at its gate)" % label, wr.units(w), ["T1"])
            r = close_run(w)
            S.eq("run, %s: the workers started after the close" % label if want == ["T1"] else "run, %s: the three seats, at the close" % label, wr.units(w), want)
        finally:
            wr._cleanup_world(w)



# ---------------------------------------------------------------------------------------------------- every finding of a council gets a verdict (12.4 T3)

def case_verifier_always(R, S):
    """For a high or critical parcel the verifier runs whatever the count of findings (no THRESHOLD skip), so every finding reaches the record with a
    verdict; a medium parcel keeps D10. Seen red on the code before it:
      FAIL: high parcel, 2 findings: the verifier runs -> next fix: want next 'verify', got 'fix'"""
    W = parcel_world(["src/core/x.py"], catalogue=CORE)
    W.review(R)
    r, v = W.find(R, W.reply("r1", [finding("F1", severity="high"), finding("F2")]), W.reply("r1-review", []))
    nxt(S, "high parcel, 2 findings: the verifier runs", v, "verify")
    W = parcel_world(["n2.txt"])
    W.review(R)
    r, v = W.find(R, W.reply("r1", [finding("F1", severity="high"), finding("F2")]))
    nxt(S, "medium parcel, 2 findings (control): the fixer, no verifier", v, "fix")
    W = parcel_world(["hooks/a.py"])
    W.review(R)
    r, v = W.find(R, W.reply("r1", [finding("F1")]), W.reply("r1-review", []), W.reply("r1-sec", []))
    nxt(S, "critical parcel, 1 finding: the verifier runs", v, "verify")
    W = parcel_world(["src/core/x.py"], catalogue=CORE)
    W.review(R)
    r, v = W.find(R, W.reply("r1", []), W.reply("r1-review", []))
    nxt(S, "high parcel, no finding: nothing to verify, done", v, "done")


def case_verifier_low(R, S):
    """The blocker rule of the verifier holds for the parcels that owe a record, and its brief says so (council fix N3). Seen red on 53df866:
      FAIL: low parcel (a security seat asked for): a high finding the verifier calls consider is accepted -> next relaunch: want next 'done'
      FAIL: the verifier's brief of a medium parcel names the blocker rule -> missing
    and, while the rule followed the parcel of the pass alone:
      FAIL: a parcel made low by a fix: a high finding called consider is refused -> next done: want next 'relaunch', got 'done'"""
    ids = ["r1-F1", "r1-F2", "r1-F3", "r1-F4"]
    W = parcel_world(["README.md"])
    W.review(R, "--security")
    W.find(R, W.reply("r1-sec", [finding(i, severity="high") for i in ("F1", "F2", "F3", "F4")]))
    r, v = W.verdicts(R, {i: "consider" for i in ids}, severity={i: "high" for i in ids})
    nxt(S, "low parcel (a security seat asked for): a high finding the verifier calls consider is accepted", v, "done")
    W = parcel_world(["n2.txt"])
    W.review(R)
    r, v = W.find(R, W.reply("r1", [finding(i, severity="high") for i in ("F1", "F2", "F3", "F4")]))
    nxt(S, "medium parcel, 4 findings: the verifier runs", v, "verify")
    text = read(v.get("brief") or "")
    S.ok("the verifier's brief of a medium parcel names the blocker rule", "blocker" in text and "never `consider`" in text, text[-500:])
    r, v = W.verdicts(R, {i: "consider" for i in ids}, severity={i: "high" for i in ids})
    nxt(S, "medium parcel: a high finding called consider is refused", v, "relaunch")
    W = parcel_world(["README.md"])
    W.review(R, "--security")
    r, v = W.find(R, W.reply("r1-sec", [finding(i, severity="high") for i in ("F1", "F2", "F3", "F4")]))
    S.ok("the verifier's brief of a low parcel does not name it (control)", "never `consider`" not in read(v.get("brief") or ""), "")
    # a run whose parcel was above low in any pass closes with a record: one a fix made low (its re-check), and one that rose (a control: the first pass alone would miss it)
    four_high = [finding(i, severity="high") for i in ("F1", "F2", "F3", "F4")]
    for label, first, flags, second, unit in (("made low by a fix", ["n2.txt", "README.md"], (), None, "r2-recheck"), ("risen from low", ["README.md"], ("--security",), "n2.txt", "r2")):
        W = parcel_world(first)
        W.review(R, *flags)
        mid = W.to
        if second:
            W.more([second])
        else:
            W.step_file("2-findings.json", {"step": "findings", "result": {"next": "fix", "ids": ["r1-F1"], "fix": [dict(finding("F1", file="n2.txt"), id="r1-F1")], "seat_of": {}}})
            helpers.git(W.S.cwd, "rm", "-q", "n2.txt")
            helpers.git(W.S.cwd, "commit", "-q", "-m", "drop n2.txt")
            W.to = W.S.head()
        r, v = W.review(R, *flags, frm=mid, to=W.to)
        S.eq("a parcel %s: its severity now" % label, (v.get("parcel") or {}).get("severity"), "medium" if second else "low")
        r, v = W.find(R, W.reply(unit, four_high), *[W.reply(x["unit"], []) for x in v.get("reviewers") or [] if x["unit"] != unit])
        nxt(S, "a parcel %s: the verifier runs" % label, v, "verify")
        S.ok("a parcel %s: the verifier's brief names the blocker rule" % label, "never `consider`" in read(v.get("brief") or ""), "")
        r, v = W.verdicts(R, {i["id"]: "consider" for i in v.get("items") or []}, unit="r2-verifier", severity={i["id"]: "high" for i in v.get("items") or []})
        nxt(S, "a parcel %s: a high finding called consider is refused" % label, v, "relaunch")


def case_owner_record(R, S):
    """A part that ends done with a high finding that is blocker plus consider says at the end of the part that its record cannot pass without the owner
    (council fix O7), now in the line of the closing run, since a part run reviews nothing. Seen red on 53df866: FAIL: the run's line says the record cannot pass -> got 'run ... done: the gate and the review passed on ...'"""
    import wave_run_world as wr
    f = finding("F1", file=".apex/x.txt", severity="high", line=1)
    w = wr.world(tasks=[wp.task("T1", 1, ["src/a.py"])], behave={"units": {"r1": {"mode": "ok", "findings": [f]}}})
    try:
        wr.line_of(w.run(root=ROOT))
        r = close_run(w)
        ids = [x for x in w.runs() if (w.state(x).get("args") or {}).get("from") == "close"]
        res = (w.state(ids[-1]).get("result") or {}) if ids else {}
        why = res.get("why") or ""
        S.ok("owner record: the closing run is done", res.get("status") == "done", "exit %d, %r" % (r.returncode, r.stdout[-300:]))
        S.ok("the closing run's line says the record cannot pass without the owner, naming the finding",
             "record cannot pass without the owner" in why and "r1-F1" in why, why or r.stdout[-300:])
    finally:
        wr._cleanup_world(w)
    w = wr.world(tasks=[wp.task("T1", 1, ["src/a.py"])])
    try:
        m = wr.line_of(w.run(root=ROOT))
        S.ok("owner record, control: a clean part says nothing of it", bool(m) and "cannot pass" not in m.group(3), m.group(3) if m else "")
    finally:
        wr._cleanup_world(w)


def case_record_rows(R, S):
    """One table maps the findings of review.py onto the record's: severity high to blocker, medium to should, low and none to nit; a verdict fix to fix,
    consider and note to consider, dismiss to dismiss (with the verifier's reason as why), a large outside item filed to consider. The verifier may not
    call a high finding consider or note: a blocker is never consider in the record, so the report is rejected and written again. Seen red:
      FAIL: the record rows of a verified pass: got None, want [{...'r1-F1', 'severity': 'blocker', 'disposition': 'fix'...}]
      FAIL: a high finding that is `consider`: the report is refused naming the blocker -> next done"""
    W = parcel_world(["src/core/x.py"], catalogue=CORE)
    W.review(R)
    W.find(R, W.reply("r1", [finding("F1", severity="high"), finding("F2"), finding("F3", severity="low"), finding("F4")]), W.reply("r1-review", []))
    r, v = W.verdicts(R, {"r1-F1": "fix", "r1-F2": "consider", "r1-F3": "note", "r1-F4": "dismiss"},
                      severity={"r1-F1": "high", "r1-F2": "medium", "r1-F3": "none", "r1-F4": "none"})
    S.eq("the record rows of a verified pass", [(x["id"], x["severity"], x["disposition"]) for x in v.get("record") or []],
         [("r1-F1", "blocker", "fix"), ("r1-F2", "should", "consider"), ("r1-F3", "nit", "consider"), ("r1-F4", "should", "dismiss")])  # a dismissal keeps the reviewer's severity: the verifier's `none` is no scale of the pass
    S.eq("a dismissal's why is the verifier's reason", [x.get("why") for x in v.get("record") or [] if x["disposition"] == "dismiss"], ["because r1-F4"])
    S.ok("every row says why", bool(v.get("record")) and all(isinstance(x.get("why"), str) and x["why"].strip() for x in v.get("record") or []), str(v.get("record")))
    W = parcel_world(["src/core/x.py"], catalogue=CORE)
    W.review(R)
    W.find(R, W.reply("r1", [finding("F1", severity="high"), finding("F2")]), W.reply("r1-review", []))
    r, v = W.verdicts(R, {"r1-F1": "consider", "r1-F2": "consider"}, severity={"r1-F1": "high", "r1-F2": "medium"})
    nxt(S, "a high finding that is `consider`: the report is refused naming the blocker", v, "relaunch")
    S.ok("a high finding that is `consider`: the reason names the blocker and the id", "blocker" in (v.get("why") or "") and "r1-F1" in (v.get("why") or ""), v.get("why"))
    r, v = W.verdicts(R, {"r1-F1": "note", "r1-F2": "consider"}, severity={"r1-F1": "high", "r1-F2": "medium"})
    nxt(S, "a high finding that is `note` is refused as well; the second miss stops the run", v, "stop")
    W = parcel_world(["src/core/x.py"], catalogue=CORE)
    W.review(R)
    W.find(R, W.reply("r1", [finding("F1", severity="high"), finding("F2")]), W.reply("r1-review", []))
    r, v = W.verdicts(R, {"r1-F1": "dismiss", "r1-F2": "consider"}, severity={"r1-F1": "none", "r1-F2": "medium"})
    nxt(S, "a high finding the verifier dismisses is not a blocker (control): done", v, "done")


def case_gate_line(R, S):
    """A seat is told the gate passed only when no evidence row of the head is red. Where the project has CI (a GitHub origin and the workflow at the head) only CI's
    rows count: a local `apex verify` row neither makes nor hides that line. Seen red:
      FAIL: gate line, CI red then a local green run: ... The gate passed at the head (data): evidence <head> true=0"""
    sys.path.insert(0, os.path.join(ROOT, "lib"))
    from apex import state
    for label, has_ci, rows, want in (
            ("CI red then a local green run", True, (("ci", 1), ("profile", 0)), None),
            ("CI green then a local red run", True, (("ci", 0), ("profile", 1)), "ci=0"),
            ("CI project with only a local green run", True, (("profile", 0),), None),
            ("no CI, a red run then a green one", False, (("profile", 1), ("profile", 0)), None),
            ("no CI, a green run (control)", False, (("profile", 0),), "profile=0")):
        W = World()
        if has_ci:
            helpers.git(W.S.cwd, "remote", "add", "origin", "https://github.com/example/toy.git")
            W.S.commit(".github/workflows/ci.yml", "name: ci\n")
            W.to = W.S.head()
        for source, rc in rows:
            ev = {"sha": W.to, "clean": True, "source": source, "commands": [{"cmd": source, "rc": rc}], "rc": rc}
            state.append_audit(W.S.part, "evidence", detail=json.dumps(ev), rc=rc, sha=W.to)
        r, v = W.review(R)
        text = read((v.get("reviewers") or [{}])[0].get("brief") or "")
        said = "The gate passed at the head (data): evidence %s %s\n" % (W.to, want) if want else "No gate evidence is recorded at the head."
        S.ok("gate line, %s" % label, said in text, text[text.find("## GATE"):][:300])


def case_other_drive(R, S):
    """Windows: a finding or an `outside` item that names a file on another drive or share is one the checkout cannot hold, listed under `consider`, and such a path is
    not resolved. Seen red before:
      FAIL: another drive: the findings are listed: exit 1, ... ValueError: Paths don't have the same drive"""
    if os.name != "nt":
        return helpers.not_run_case("a finding on another drive or share", "only Windows has drives")
    W = World()
    W.review(R)
    drive = "Q:" if os.path.splitdrive(W.S.cwd)[0].upper() != "Q:" else "R:"
    line = W.reply("r1", [finding("F1", file=drive + "/other/x.py")], out=[outside(where=drive + "/other/z.py:7")])
    r, v = W.find(R, line)
    S.ok("another drive: the findings are listed", r.returncode == 0 and [c["id"] for c in v.get("consider") or []] == ["r1-F1", "r1-O1"],
         "exit %d, %s" % (r.returncode, (r.stdout + r.stderr)[-300:]))
    sys.path.insert(0, os.path.join(ROOT, "lib"))
    from apex.execute import review
    share, asked, real = "//host.example.test/share/x.py", [], os.path.realpath

    def spy(path, *a, **kw):
        asked.append(str(path).replace("\\", "/"))
        return path if "host.example.test" in str(path) else real(path, *a, **kw)

    os.path.realpath = spy
    try:
        got = review._uncommittable(W.S.cwd, {"id": "r1-F1", "file": share}, {})
    except ValueError as e:
        got = e
    finally:
        os.path.realpath = real
    S.eq("a path on a share is outside the checkout and is not resolved", (got, [a for a in asked if "host.example.test" in a]), (True, []))


def case_spaced_path(R, S):
    """A reply's path may hold a space: a reviewer's and a verifier's report in a folder named `a b` are read. Seen red before:
      FAIL: a reviewer's and a verifier's reply from a folder with a space -> next relaunch"""
    W = World()
    W.review(R)
    for unit in ("r1", "r1-verifier"):
        W.dirs[unit] = os.path.join(helpers.mkdtemp("apex-review-"), "a b")
    r, v = W.find(R, W.reply("r1", [finding("F%d" % i) for i in (1, 2, 3, 4)]))
    nxt(S, "a reviewer's reply from a folder with a space", v, "verify")
    r, v = W.verdicts(R, {"r1-F%d" % i: "fix" for i in (1, 2, 3, 4)})
    nxt(S, "a verifier's reply from a folder with a space", v, "fix")


def case_critical_done(R, S):
    """Critical work ends `done` with its parcel in the result, so `wave run` goes on to the close and the PR the gate holds for the owner.
    Seen red on the code before it:
      FAIL: critical, nothing to fix, a protected path named by the last final merge -> next owner: want next 'done', got 'owner' (protected path: hooks/a.py)"""
    W = parcel_world(["hooks/a.py"], config={"project": {"protected_paths": ["hooks/**"]}})
    W.review(R)
    r, v = W.find(R, W.reply("r1", []), W.reply("r1-review", []), W.reply("r1-sec", []))
    nxt(S, "critical, nothing to fix, a protected path in the diff", v, "done")
    S.eq("critical: the parcel is in the result", (v.get("parcel") or {}).get("severity"), "critical")
    sys.path.insert(0, os.path.join(ROOT, "lib"))
    from apex.execute import integrate
    ok = {"ok": True, "merged": ["T1"], "head": "abc", "locked": [], "conflict": None}
    S.eq("control: a green final merge goes on to the review", integrate.next_step(ok, True)[0], "review")
    ex = read(os.path.join(ROOT, "skills", "execute", "references", "executing.md"))
    S.ok("executing.md no longer tells the orchestrator to ask the owner on a protected path (council fix O8): the run ends done, its PR waits for him",
         "`protected path`: always ask" not in ex and "protected path" in ex and "waits for the owner" in ex, "still asks")


def case_default_protected(R, S):
    """A project with no `protected_paths` of its own still has the default list (auth, permissions, billing, payments, migrations, drizzle): the review's
    parcel of `src/auth/login.py` is critical, as `wave integrate` and `wave new` judge it (PR 369 had dropped the needs-owner stop and left this caller
    on the project's own list alone). Seen red before the fix (python3 plugins/fwx/tests/test_wave_review.py):
      FAIL: default protected path (src/auth/login.py), no protected_paths of the project: critical -> got 'medium', want 'critical'"""
    W = parcel_world(["src/auth/login.py"])
    r, v = W.review(R)
    S.eq("default protected path (src/auth/login.py), no protected_paths of the project: critical", (v.get("parcel") or {}).get("severity"), "critical")
    W = parcel_world(["src/ordinary/login.py"])
    r, v = W.review(R)
    S.eq("control: a path no default list covers stays medium", (v.get("parcel") or {}).get("severity"), "medium")


def case_close_brief(R, S):
    """A review or fixer brief over a phase folder with subphases (the close of a phase reviewed at its end) holds the phase's criteria plus each subpart's,
    namespaced `<part>/C<n>`, and every subpart's tasks and tests; the fixer is told to update callers across the phase; a one-part phase's briefs are unchanged.
    Seen red before the code (python3 plugins/fwx/tests/test_wave_review.py):
      FAIL: close brief criteria: '18.2/C1' not in brief"""
    W = World()
    for n, slug in (("18.1", "one"), ("18.2", "two")):
        sub = wp.task("T1", 1, ["src/%s.py" % slug])
        sub["tests"] = [{"run": "python3 sub-%s.py" % n, "measures": "m", "red": "r"}]
        crit = [{"id": "C1", "text": "part %s works" % n, "measure": "measure of %s" % n}, {"id": "C2", "text": "part %s is tested" % n, "measure": "m"}]
        helpers.write(os.path.join(W.S.phase, "%s-%s" % (n, slug)), "plan.md", wp.front(
            {"size": {"tag": "normal", "parts": 1, "agents": 2}, "criteria": crit, "tasks": [sub], "not_built": [], "later": []}))
    r, v = W.review(R)
    S.eq("close brief: exit", (r.returncode, r.stderr.strip()[:200]), (0, ""))
    text = read(v["reviewers"][0]["brief"]) if v.get("reviewers") else ""
    for want in ("C1: it works", "18.1/C1: part 18.1 works", "18.2/C1: part 18.2 works", "measure of 18.2"):
        S.ok("close brief criteria: %r in brief" % want, want in text, text[-900:])
    asked = [c["id"] for c in criteria()] + ["18.1/C1", "18.1/C2", "18.2/C1", "18.2/C2"]
    some = [{"id": i, "met": "yes", "evidence": "ran"} for i in asked]
    r, v = W.find(R, W.reply("r1", crit=some[:2]))
    S.ok("close brief: a report with no result for a subpart's criterion is refused", "18.1/C1" in json.dumps(v), json.dumps(v)[:300])
    r, v = W.find(R, W.reply("r1", [finding("F1")], crit=some))
    S.eq("close brief: the namespaced results are kept", [c["id"] for c in v.get("criteria") or []], asked)
    text = read(v["brief"]) if v.get("brief") else ""
    for want in ("python3 sub-18.1.py", "python3 sub-18.2.py", "src/one.py", "src/two.py", "callers"):
        S.ok("close fixer brief: %r in brief" % want, want in text, text[-900:])
    W = World()  # a subpart folder that was never planned is passed over, as the close and the fixer's brief pass over it. Seen red:
    helpers.write(os.path.join(W.S.phase, "18.3-later"), "notes.md", "not planned yet\n")  # FAIL: close brief: an unplanned subpart: exit: got (2, 'apex wave review: the plan of the part cannot be read: ...
    r, v = W.review(R)
    S.eq("close brief: an unplanned subpart: exit", (r.returncode, r.stderr.strip()[:200]), (0, ""))
    W = World()  # control: a one-part phase has no namespaced criteria and no phase-wide order
    r, v = W.review(R)
    text = read(v["reviewers"][0]["brief"])
    S.ok("one-part phase: no namespaced criterion in the reviewer's brief", "/C1" not in text, text[-600:])
    r, v = W.find(R, W.reply("r1", [finding("F1")]))
    S.ok("one-part phase: the fixer's brief has no phase-wide order", "callers" not in read(v["brief"]), "")


def case_closing_seat_kept(R, S):
    """DTC-211, DTC-200: a closing review seat's work is not lost. A rejected report says why (as the verifier's does) so the seat is relaunched with the
    reason and a second miss stops naming it; a report whose worktree file is gone is read from the run's kept copy; a whole-phase reviewer has an hour.
    Seen red on master (python3 plugins/fwx/tests/test_wave_review.py):
      FAIL: a security report without criteria: rejected names criteria: got None, want a reason naming `criteria`
      FAIL: a second rejected report stops naming the reason: got 'security-reviewer did not return', want 'security-reviewer returned a report that was rejected: ...'
      FAIL: the worktree file gone, the kept copy is read -> next relaunch (... 'no usable report' ...)
      FAIL: a whole-phase reviewer's limit: got 1800, want 3600"""
    sys.path.insert(0, os.path.join(ROOT, "lib"))
    from apex.execute import run as run_mod

    def why_of(v, unit="r1-sec"):
        return next((x.get("rejected") for x in v.get("relaunch") or [] if x.get("unit") == unit), None)

    base = {"looked_at": ["src/a.py"], "findings": [], "criteria": criteria(), "outside": []}
    bad = {"not JSON": ("{not json", "not JSON"),
           "looked_at empty": (dict(base, looked_at=[]), "looked_at"),
           "findings not a list": (dict(base, findings={}), "findings"),
           "criteria missing": ({k: v for k, v in base.items() if k != "criteria"}, "criteria"),
           "finding 2 missing a field": (dict(base, findings=[finding("F1"), {"id": "F2"}]), "finding 2")}
    for label, (content, word) in bad.items():
        W = World()
        W.review(R, "--security")
        ok = W.reply("r1", [finding("F1")])
        line = W.reply("r1-sec", [])
        helpers.write(os.path.dirname(W.path("r1-sec")), "report.json", content if isinstance(content, str) else json.dumps(content))
        r, v = W.find(R, ok, line)
        nxt(S, "a security report with %s relaunches" % label, v, "relaunch")
        reason = why_of(v)
        S.ok("a security report with %s: rejected names %r" % (label, word), bool(reason) and word in reason, "got %r" % reason)
        r, v = W.find(R, ok, line)
        S.eq("a second rejected report stops naming the reason (%s)" % label, v.get("why"),
             "security-reviewer returned a report that was rejected: %s" % reason)
    # the kept copy of the run when the worktree's file is gone
    W = World()
    W.review(R)
    line = W.reply("r1", [finding("F1")])
    kept = os.path.join(W.run_dir(), "reports", "r1", "report.json")
    os.makedirs(os.path.dirname(kept))
    os.replace(W.path("r1"), kept)
    helpers.write(W.run_dir(), "state.json", json.dumps({"workers": {"d1": {"unit": "r1", "worktree": W.dirs["r1"], "attempt": 1}}}))
    r, v = W.find(R, line)
    nxt(S, "the worktree file gone, the kept copy is read", v, "fix")
    W = World()  # control: no kept copy either is still a miss
    W.review(R)
    line = W.reply("r1", [finding("F1")])
    os.remove(W.path("r1"))
    helpers.write(W.run_dir(), "state.json", json.dumps({"workers": {"d1": {"unit": "r1", "worktree": W.dirs["r1"], "attempt": 1}}}))
    r, v = W.find(R, line)
    nxt(S, "control: neither the worktree file nor a kept copy", v, "relaunch")
    S.eq("a whole-phase reviewer's limit", (run_mod.LIMIT_S["reviewer"], run_mod.LIMIT_S["security-reviewer"]), (3600, 3600))
    S.eq("the executor's and the verifier's limits are unchanged", (run_mod.LIMIT_S["executor"], run_mod.LIMIT_S["review-verifier"]), (5400, 900))


CASES = [case_fixer_quick_base, case_fixer_previous, case_closing_seat_kept, case_close_brief,case_echoed_path, case_review, case_default_merge, case_security, case_small_plan, case_part_security, case_context_unread, case_cancelled_part, case_threshold, case_outside, case_misses, case_verdicts, case_usage, case_fixer_retry, case_recorded, case_routes, case_uncommittable, case_goal_and_ui, case_seats, case_seats_rise, case_recheck, case_refused, case_run_seats, case_verifier_always, case_record_rows, case_critical_done, case_verifier_low, case_owner_record, case_default_protected, case_other_drive, case_spaced_path, case_gate_line]

if __name__ == "__main__":
    real = runner(ROOT)
    for case in [c for c in CASES if not sys.argv[1:] or c.__name__ in sys.argv[1:]]:  # `test_wave_review.py case_x ...` runs only those
        case(real, s)
    s.done()
