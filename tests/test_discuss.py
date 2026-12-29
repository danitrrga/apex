#!/usr/bin/env python3
"""`apex discuss`: the JSON the discuss opens with, in a toy repo.

The decision checks call `discuss.build(...)` in this process; the wiring checks (exit codes, one line when off, the JSON on
stdout) go through `bin/apex discuss`.

Seen red before the command existed (lib/apex/commands/discuss.py absent; the test stops at the import):
  FAIL: cannot import apex.commands.discuss: cannot import name 'discuss' from 'apex.commands' (lib/apex/commands/__init__.py)
Seen red for the key `waiting` while the command still read the tracker:
  FAIL: the keys are the ones a discuss opens with: got [..., 'verdict_tool', 'waiting'], want [..., 'verdict_tool']

Controls, each seen red on a copy of the repo with discuss.py changed in one place (first FAIL shown; the count is the
number of checks that failed):
  - framework flag not read:
      FAIL: framework off but exit 0
  - a phase with no stage row taken for a re-entry (`last_stage is None` read as `discuss`):
      FAIL: fresh phase reported as reentry
"""
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import helpers  # noqa: E402

sys.path.insert(0, os.path.join(helpers.ROOT, "lib"))
for _k in helpers.SESSION_VARS:
    os.environ.pop(_k, None)
os.environ.update(helpers.GIT_ENV)  # the git identity is read in this process
s = helpers.Suite()
try:
    from apex import config, state  # noqa: E402
    from apex.commands import discuss  # noqa: E402
except ImportError as e:
    print("FAIL: cannot import apex.commands.discuss: %s" % e)
    sys.exit(1)


def toy(cfg=None):
    files = {"README": "toy\n"}
    base = {"schema": 1, "project": {"linear_project": "toy-project"}}
    if cfg is not None:
        base.update(cfg)
    files[".claude/apex.json"] = json.dumps(base)
    return helpers.toy_repo(files)


def load(repo):
    return config.load(repo)


# ---- the framework flag: exit 1 and one line ----
off = toy({"framework": False})
r = helpers.apex(off, "discuss", "--json")
s.ok("framework off but exit 0", r.returncode == 1, "exit %d, stdout %r" % (r.returncode, r.stdout))
s.eq("framework off: one line, nothing else", (len(r.stdout.splitlines()), r.stderr), (1, ""))
on = toy()
r = helpers.apex(on, "discuss", "--json")
s.eq("framework on: exit", r.returncode, 0)
outside = helpers.mkdtemp_nogit()
r = helpers.apex(outside, "discuss", "--json")
s.eq("outside a repository: exit 2", (r.returncode, r.stdout, "git repository" in r.stderr), (2, "", True))
s.eq("an unknown flag: exit 2", helpers.apex(on, "discuss", "--nope").returncode, 2)
r = helpers.apex(on, "discuss", "start")
s.eq("the old name `discuss start`: exit 2 and one line naming `apex discuss`", (r.returncode, r.stderr), (2, "apex discuss start: now 'apex discuss'\n"))

# ---- the phase: new, then back from a later stage ----
repo = toy()
cfg = load(repo)
phase = str(state.new_phase("first", cwd=repo, session="sess-1"))
d = discuss.build(cfg, cwd=repo, session="sess-1")
s.eq("a bound phase: its absolute folder and no stage", (d["bound"]["phase_dir"], d["bound"]["stage"]), (phase, None))
s.ok("fresh phase reported as reentry", d["bound"]["reentry"] is False, "got %r" % d["bound"])
state.append_audit(phase, "stage", "premortem why", cwd=repo)
d = discuss.build(cfg, cwd=repo, session="sess-1")
s.eq("after premortem: stage and no reentry", (d["bound"]["stage"], d["bound"]["reentry"]), ("premortem", False))
state.append_audit(phase, "stage", "discuss premortem: the plan needs the owner", cwd=repo)
d = discuss.build(cfg, cwd=repo, session="sess-1")
s.eq("after premortem then discuss: reentry on the stage discuss", (d["bound"]["stage"], d["bound"]["reentry"]), ("discuss", True))
s.eq("open phases: the folder, no subproject, the stage", d["open_phases"], [{"dir": phase, "subproject": None, "stage": "discuss"}])
d = discuss.build(cfg, cwd=repo, session="other")
s.eq("another session binds nothing and is no reentry", d["bound"], {"subproject": None, "phase_dir": None, "stage": None, "reentry": False})
d = discuss.build(cfg, cwd=repo, session="other", phase=phase)
s.eq("--phase names the phase without a session", (d["bound"]["phase_dir"], d["bound"]["reentry"]), (phase, True))
fresh = str(state.new_phase("second", cwd=repo, session="sess-2", subproject="api"))
d = discuss.build(cfg, cwd=repo, session="sess-2")
s.eq("a phase of a subproject: bound with it", (d["bound"]["subproject"], d["bound"]["phase_dir"]), ("api", fresh))
s.eq("subprojects are listed", d["subprojects"], ["api"])
s.eq("open phases cover the root and every subproject", [(p["subproject"], p["stage"]) for p in d["open_phases"]],
     [(None, "discuss"), ("api", None)])
d2 = discuss.build(cfg, cwd=repo, session="other", phase=fresh)
s.eq("--phase finds its subproject by the path", d2["bound"]["subproject"], "api")
d3 = discuss.build(cfg, cwd=repo, session="other", phase=str(state.new_subphase(fresh, "part")))
s.eq("--phase of a part finds its subproject too", d3["bound"]["subproject"], "api")
r = helpers.apex(repo, "discuss", "--json", "--phase", os.path.join(repo, "nowhere"))
s.eq("--phase that is no phase: exit 2", (r.returncode, r.stdout), (2, ""))
# --phase is a number as `apex phase find` reads it. Seen red before the code (--phase took a path only):
#   FAIL: --phase 01 names the phase: got exit 2, `apex discuss: <cwd>/01 is not a phase folder of <repo>/.apex (no phase folder there)`
for q in ("v1 01", "v1 1", "v1 --phase 1"):
    r = helpers.apex(repo, "discuss", "--json", "--phase", q, env={"CLAUDE_CODE_SESSION_ID": "other"})
    s.eq("--phase %r names the phase" % q, (r.returncode, (js_ := json.loads(r.stdout or "{}")).get("bound", {}).get("phase_dir")), (0, phase))
    s.eq("--phase %r: the phase is not the session's, which is bound to none" % q, js_.get("bound", {}).get("reentry"), True)
# The skill passes the owner's words unquoted, so the words after --phase are one query, repeated --phase included.
# Seen red before the code: FAIL: --phase words ['v1', '1'] name the phase: got exit 2, `apex discuss: unknown argument '1'`
for words in (["v1", "1"], ["v1", "--phase", "1"], ["--phase", "v1", "--phase", "1"]):
    r = helpers.apex(repo, "discuss", "--json", "--phase", *words, env={"CLAUDE_CODE_SESSION_ID": "other"})
    s.eq("--phase words %r name the phase" % words, (r.returncode, json.loads(r.stdout or "{}").get("bound", {}).get("phase_dir")), (0, phase))
r = helpers.apex(repo, "discuss", "--json", "--phase", phase)
s.eq("--phase: the path form still works", (r.returncode, json.loads(r.stdout or "{}").get("bound", {}).get("phase_dir")), (0, phase))
for q, words in (("first", ("a phase number", "v1 --phase 8.1")), ("v1 9", ("no phase 9 in v1", "v1/01-first")), ("v1", ("a phase number",)),
                 ("1", ("`v1 --phase 1`",))):
    r = helpers.apex(repo, "discuss", "--json", "--phase", q, env={"CLAUDE_CODE_SESSION_ID": "other"})
    s.eq("--phase %r: exit 2 and nothing on stdout" % q, (r.returncode, r.stdout), (2, ""))
    s.ok("--phase %r: names the forms or the open phases" % q, all(w in r.stderr for w in words), r.stderr)
state.cancel_phase(fresh)
s.eq("a cancelled phase is not open", [p["dir"] for p in discuss.build(cfg, cwd=repo, session="x")["open_phases"]], [phase])

# ---- the configuration, and nothing by another road ----
r2 = toy({"models": {"researcher": {"small": "haiku", "normal": "opus"}, "demo": {"normal": "opus"}}, "project": {"linear_project": "toy-project", "ui": True,
                                                                    "verdict_command": "make verdict"},
          "paths": {"verdict": "/tool/design.py"}})
d = discuss.build(load(r2), cwd=r2)
s.eq("models: each role's size from config.model", d["models"],
     {"researcher": {"small": "haiku", "normal": "opus"}, "demo": {"normal": "opus"}})
s.eq("ui, verdict_command, verdict_tool follow the configuration", (d["ui"], d["verdict_command"], d["verdict_tool"]),
     (True, "make verdict", "/tool/design.py"))
d = discuss.build(load(on), cwd=on)
s.eq("defaults: no ui, no verdict, the seed's models", (d["ui"], d["verdict_command"], d["verdict_tool"], d["models"]["demo"]),
     (False, None, None, {"normal": "sonnet"}))
s.eq("the keys are the ones a discuss opens with", sorted(d), sorted(["framework", "config", "project", "main_checkout", "ui",
     "verdict_command", "verdict_tool", "subprojects", "bound", "open_phases", "models"]))
s.eq("config is the file read", d["config"], os.path.join(on, ".claude", "apex.json"))
s.eq("read-only: no session file, no .apex/ made", (os.path.exists(os.path.join(on, ".git", "apex")), os.path.exists(os.path.join(on, ".apex"))),
     (False, False))

# ---- the command line: the JSON on stdout ----
r = helpers.apex(on, "discuss", "--json")
j = json.loads(r.stdout) if r.returncode == 0 else {}
s.eq("--json: exit 0 and no key `waiting`", (r.returncode, "waiting" in j), (0, False))
s.eq("--json: framework true, no phase bound", (j.get("framework"), j.get("bound", {}).get("phase_dir")), (True, None))
plain = helpers.apex(on, "discuss")
# Seen red while a text form existed: FAIL: without --json: the same JSON
s.ok("without --json: the same JSON", (plain.returncode, plain.stdout) == (0, r.stdout), plain.stdout)
r = helpers.apex(repo, "discuss", "--json", env={"CLAUDE_CODE_SESSION_ID": "sess-1"})
j = json.loads(r.stdout)
s.eq("the session of the environment is the bound one", (j["bound"]["phase_dir"], j["bound"]["reentry"]), (phase, True))

# ---- authors (09.2 T1): the open phases of the session's own identity, and --phase of another person's phase ----
# Seen red on the code before the author row:
#   FAIL: discuss open_phases leaves out b's phase: got 2 phases, want 1
def who(repo, email, name=None):
    if email is None:
        for k in ("user.email", "user.name"):
            subprocess.run(["git", "-C", repo, "config", "--unset", k], capture_output=True, env=helpers.clean_env())
        return
    helpers.git(repo, "config", "user.email", email)
    helpers.git(repo, "config", "user.name", name or "Person")


tr = toy({"project": {"linear_project": "toy-project", "team": True}})  # authors are a team's
who(tr, "a@example.test", "Ann Ay")
pa = state.new_phase("a-work", cwd=tr, issue="VIT-1")
who(tr, "b@example.test", "Bea Bee")
pbb = state.new_phase("b-work", cwd=tr, issue="VIT-2")
who(tr, "a@example.test", "Ann Ay")
d = discuss.build(load(tr), cwd=tr)
s.eq("discuss open_phases leaves out b's phase: got %d phases, want 1" % len(d["open_phases"]), [os.path.basename(p["dir"]) for p in d["open_phases"]], ["01-a-work"])
r = helpers.apex(tr, "discuss", "--json", "--phase", "v1", "02")
s.eq("--phase of another person's phase: exit 2", r.returncode, 2)
s.ok("--phase of another person's phase: names its author", "b@example.test" in r.stderr and "Bea Bee" in r.stderr, r.stderr)
r = helpers.apex(tr, "discuss", "--json", "--phase", "v1", "01")
s.eq("--phase of one's own phase: exit 0", r.returncode, 0)
who(tr, None)
os.makedirs(os.path.join(tr, ".apex", "milestones", "v1", "phases", "03-old"))
d = discuss.build(load(tr), cwd=tr)
s.eq("no identity: only the authorless phases are open", [os.path.basename(p["dir"]) for p in d["open_phases"]], ["03-old"])
r = helpers.apex(tr, "discuss", "--json", "--phase", "v1", "01")
s.ok("no identity: --phase of an authored phase exits 2 with the git config line", r.returncode == 2 and "git config user.email" in r.stderr, r.stderr)

# D33: a bound phase another person took is no longer bound; and `_bound` keeps no check of its own, the gate refuses (09.2 T7)
# Seen red on 0e924dc: FAIL: A: discuss bound after B's take: bound.phase_dir: got '<root>/.apex/milestones/v1/phases/42-auth', want None
# Negative control, a `_bound` that drops its own check before find_phase calls the gate: FAIL: --phase of another person's phase: exit 0, want 2
who(tr, "a@example.test", "Ann Ay")
p42 = state.new_phase("auth", cwd=tr, session="sess-a", issue="VIT-42")
r = helpers.apex(tr, "discuss", "--json", env={"CLAUDE_CODE_SESSION_ID": "sess-a"})
s.eq("A: discuss bound to its own phase", (r.returncode, json.loads(r.stdout)["bound"]["phase_dir"]), (0, str(p42)))
state.append_audit(p42, "author", "b@example.test Bea Bee")  # B took it
r = helpers.apex(tr, "discuss", "--json", env={"CLAUDE_CODE_SESSION_ID": "sess-a"})
j = json.loads(r.stdout) if r.returncode == 0 else {"bound": {}}
s.eq("A: discuss bound after B's take: exit code", r.returncode, 0)
s.eq("A: discuss bound after B's take: bound.phase_dir", j["bound"].get("phase_dir", "missing"), None)
s.ok("A: discuss after B's take: open_phases holds none of B's", str(p42) not in [p["dir"] for p in j.get("open_phases", [])], r.stdout[:300])
r = helpers.apex(tr, "discuss", "--json", "--phase", "v1", "42")
s.eq("--phase of the phase B took: exit 2", r.returncode, 2)
s.ok("--phase of the phase B took: names B", "b@example.test" in r.stderr, r.stderr)
r = helpers.apex(tr, "discuss", "--json", "--phase", str(p42))
s.ok("--phase as a path of another person's phase: exit 2 naming its author", r.returncode == 2 and "b@example.test" in r.stderr, r.stderr)

# a part has no close of its own: a part of a closed phase reads the phase's `closed`. Seen red before the fix:
#   FAIL: --phase of a part of a closed phase: stage: got ('discuss', True), want ('closed', False)
done = toy()
big = state.new_phase("big", cwd=done)
state.append_audit(state.new_subphase(str(big), "one"), "stage", "discuss", cwd=done)
state.append_audit(big, "stage", "closed why", cwd=done)
b = json.loads(helpers.apex(done, "discuss", "--json", "--phase", "v1", "1.1").stdout or "{}").get("bound", {})
s.eq("--phase of a part of a closed phase: stage", (b.get("stage"), b.get("reentry")), ("closed", False))

s.done()
