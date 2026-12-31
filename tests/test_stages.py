#!/usr/bin/env python3
"""data/stages.json, core.stages and `apex stage`.

The whole table is compared with the one written by hand in this file, and `allowed` is asked for one pair of each kind.
The wiring goes through `bin/apex stage` on a toy repo; the rows are read back with state.read_rows.

Seen red before the code existed (lib/apex/core/stages.py and data/stages.json absent; the test stops at the import):
  FAIL: cannot import apex.core.stages: No module named 'apex.core'

Controls, each seen red on a copy of the repo with one thing changed (52 checks on the good code; first FAIL lines shown, the
counts and the lines of older controls from the longer table and its loop over every pair):
  - `allowed` always says yes (18 failed):
      FAIL: one pair outside it is forbidden: got True, want False
  - `advance` writes the stage it leaves, not the one it goes to (10 failed):
      FAIL: read back with state.last_stage: got 'discuss', want 'premortem'
  - `advance` writes the row before it checks the table (10 failed):
      FAIL: one row: got 2, want 1
  - a nested subphase starts in discuss (3 failed):
      FAIL: a nested subphase with no rows starts in executing: got 'discuss', want 'executing'
      FAIL: legal advance ('reviewing',): discuss -> reviewing is not in data/stages.json
  - `current` decides by the NN.M name alone, not by the parent (2 failed):
      FAIL: a NN.M folder directly under phases/ starts in discuss: got 'executing', want 'discuss'
  - `apex stage` exits 0 on a refusal (1 failed):
      FAIL: discuss -> executing: exit 1: got 0, want 1
  - the table lets premortem go to executing (7 failed):
      FAIL: the whole table is the one written by hand: got {'start': 'discuss', ...
      FAIL: one pair outside it is forbidden: got True, want False
  - the table lacks discuss -> planning, planning -> executing and planning -> discuss (08.3 T31):
      FAIL: small phase: -> planning: exit: got 1, want 0
  - the table has a stage this file does not list (or lacks one it lists; seen on the table of two machines, the added stage in the other one):
      FAIL: the whole table is the one written by hand: got {... 'failed': ['claimed', 'extra'], 'extra': ['done'] ...}
  - data/stages.json has a top-level key this file does not list (`plain` once dropped it and all 52 passed):
      FAIL: the whole table is the one written by hand: got {'start': 'discuss', 'planted': 1, ...
  - the command names the audit file in its own source (1 failed):
      FAIL: outside state.py, lib/ never names the audit file: got ['lib/apex/commands/stage.py'], want []
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import helpers  # noqa: E402

ROOT = helpers.ROOT
sys.path.insert(0, os.path.join(ROOT, "lib"))
s = helpers.Suite()
try:
    from apex import state  # noqa: E402
    from apex.core import stages  # noqa: E402
except ImportError as e:
    print("FAIL: cannot import apex.core.stages: %s" % e)
    sys.exit(1)

# ---- the allowed transitions, by hand ------------------------------------------------------------------------------

SESSION = {
    "discuss": ["premortem", "planning", "cancelled"],
    "premortem": ["planning", "discuss"],
    "planning": ["postmortem", "executing", "discuss"],
    "postmortem": ["planning", "executing", "discuss"],
    "executing": ["reviewing", "phase-review"],
    "reviewing": ["executing", "phase-review"],
    "phase-review": ["executing", "closed", "discuss", "planning"],
}
table = stages.load()


def plain(t):
    """A table with its lists in one order, so that the comparison sees what a table says and not how it is written."""
    return dict(t, transitions={a: sorted(b) for a, b in t["transitions"].items()})


s.eq("the whole table is the one written by hand", plain(table), plain({"start": "discuss", "transitions": SESSION}))
s.eq("one pair of the table is allowed", stages.allowed("discuss", "premortem"), True)
s.eq("one pair outside it is forbidden", stages.allowed("premortem", "executing"), False)
s.ok("an unknown stage is not allowed", not stages.allowed("discuss", "nope") and not stages.allowed("nope", "discuss"))

# ---- advance and current -------------------------------------------------------------------------------------------

repo = helpers.toy_repo()
head = helpers.git(repo, "rev-parse", "HEAD").strip()
phase = os.path.join(repo, ".apex", "milestones", "v1", "phases", "01-x")
os.makedirs(phase)
s.eq("current of a new phase", stages.current(phase), "discuss")


def step(*args, **kw):
    """A legal advance: a refusal is a FAIL line, not a crash."""
    try:
        return stages.advance(*args, **kw)
    except state.StateError as e:
        s.ok("legal advance %s" % (args[1:],), False, str(e))


frm = step(phase, "premortem", "light critique", cwd=repo)
s.eq("advance returns the stage it left", frm, "discuss")
s.eq("read back with state.last_stage", state.last_stage(phase), "premortem")
rows = state.read_rows(state.phase_paths(phase)["audit"])
s.eq("one row", len(rows), 1)
s.eq("the row is a stage row at HEAD", (rows[0]["kind"], rows[0]["sha"]), ("stage", head))
s.eq("the row's detail is the target and the why", rows[0]["detail"], "premortem light critique")
s.eq("current follows the last row", stages.current(phase), "premortem")
try:
    stages.advance(phase, "executing", cwd=repo)
    s.ok("advance premortem -> executing is refused", False, "no error")
except state.StateError as e:
    s.eq("the refusal names both stages and the table", str(e),
         "premortem -> executing is not in data/stages.json")
s.eq("a refused advance adds no row", len(state.read_rows(state.phase_paths(phase)["audit"])), 1)
s.eq("a refused advance leaves the stage", state.last_stage(phase), "premortem")
step(phase, "discuss", cwd=repo)  # no why: the detail is the stage alone
s.eq("advance without a why", state.read_rows(state.phase_paths(phase)["audit"])[-1]["detail"], "discuss")
try:
    stages.advance(os.path.join(repo, "nowhere"), "premortem", cwd=repo)
    s.ok("advance in a folder that is not there", False, "no error")
except state.StateError as e:
    s.ok("advance in a folder that is not there is refused, naming it", "nowhere" in str(e), str(e))

nested = os.path.join(phase.replace("01-x", "03-x"), "03.2-b")
os.makedirs(nested)
s.eq("a nested subphase with no rows starts in executing", stages.current(nested), "executing")
step(nested, "reviewing", cwd=repo)
s.eq("a nested subphase can go to reviewing", state.last_stage(nested), "reviewing")
direct = os.path.join(repo, ".apex", "milestones", "v1", "phases", "02.5-x")
os.makedirs(direct)
s.eq("a NN.M folder directly under phases/ starts in discuss", stages.current(direct), "discuss")
try:
    stages.advance(direct, "reviewing", cwd=repo)
    s.ok("discuss -> reviewing in 02.5-x is refused", False, "no error")
except state.StateError as e:
    s.eq("the refusal", str(e), "discuss -> reviewing is not in data/stages.json")

# ---- apex stage -----------------------------------------------------------------------------------------------------

cli = os.path.join(repo, ".apex", "milestones", "v1", "phases", "04-cli")
os.makedirs(cli)
r = helpers.apex(repo, "stage", cli, "executing")
s.eq("discuss -> executing: exit 1", r.returncode, 1)
s.ok("discuss -> executing: the refusal on stderr", "discuss -> executing is not in data/stages.json" in r.stderr,
     r.stderr)
s.eq("discuss -> executing: no row", state.read_rows(state.phase_paths(cli)["audit"]), [])
s.ok("discuss -> executing: no file made", not os.path.exists(state.phase_paths(cli)["audit"]))
r = helpers.apex(repo, "stage", cli, "premortem", "--why", "first pass")
s.eq("discuss -> premortem: exit 0", (r.returncode, r.stderr), (0, ""))
s.ok("discuss -> premortem: says what it did", "discuss -> premortem" in r.stdout, r.stdout)
rows = state.read_rows(state.phase_paths(cli)["audit"])
s.eq("discuss -> premortem: the row", [(x["kind"], x["detail"], x["sha"]) for x in rows],
     [("stage", "premortem first pass", head)])
# A small phase skips the critiques (08.3 T31): discuss -> planning -> executing, and the planner can send the phase back to discuss.
small = os.path.join(repo, ".apex", "milestones", "v1", "phases", "06-small")
os.makedirs(small)
for code, to in ((0, "planning"), (0, "discuss"), (0, "planning"), (1, "closed"), (0, "executing")):
    r = helpers.apex(repo, "stage", small, to)
    s.eq("small phase: -> %s: exit" % to, r.returncode, code)
    if code:
        s.ok("small phase: -> %s: the refusal is the table's, and says what else it takes" % to,
             "planning -> closed is not in data/stages.json" in r.stderr and "--why" in r.stderr, r.stderr)
s.eq("small phase: the stage is executing and the refused move left no row", state.last_stage(small), "executing")
s.eq("small phase: four moves, four rows", len(state.read_rows(state.phase_paths(small)["audit"])), 4)
# `--why=TEXT` is `--why TEXT`, as `apex rounds --use=TEXT` takes it (a why that starts with `-` is still a why). Seen red on master:
#   FAIL: premortem -> planning with --why=TEXT: exit 0: got (2, 'usage: apex stage <dir> <stage> [--why TEXT | --why-file PATH|-]\n'), want (0, '')
r = helpers.apex(repo, "stage", cli, "planning", "--why=-1 task, D3")
s.eq("premortem -> planning with --why=TEXT: exit 0", (r.returncode, r.stderr), (0, ""))
s.eq("premortem -> planning with --why=TEXT: the row carries the why", state.read_rows(state.phase_paths(cli)["audit"])[-1]["detail"],
     "planning -1 task, D3")
r = helpers.apex(repo, "stage", cli, "postmortem", "--why=")
s.eq("--why= with no text: exit 0, a row with no why (as `--why ''`)", (r.returncode, state.last_stage(cli)), (0, "postmortem"))
r = helpers.apex(repo, "stage", cli)
s.eq("a missing stage is a usage error", r.returncode, 2)
r = helpers.apex(repo, "stage", cli, "premortem", "--bogus")
s.eq("an unknown flag is a usage error", r.returncode, 2)
r = helpers.apex(repo, "stage", os.path.join(repo, "nowhere"), "premortem")
s.eq("a folder that is not there: exit 2, not a refusal by the table", r.returncode, 2)
r = helpers.apex(repo, "help")
s.ok("`apex help` lists stage", any(line.split()[:2] == ["apex", "stage"] for line in r.stdout.splitlines()), r.stdout)

# ---- a stage the table does not have is refused and writes no row ------------------------------------------------------
# Negative control, `advance` letting through a stage the table does not name: FAIL: an unknown stage through apex stage: refused, exit 1: got (0, 'executing -> nosuch'), want (1, '')

rows_before = len(state.read_rows(state.phase_paths(small)["audit"]))
r = helpers.apex(repo, "stage", small, "nosuch", "--why", "x")
s.eq("an unknown stage through apex stage: refused, exit 1", (r.returncode, r.stdout.strip()), (1, ""))
s.eq("an unknown stage: no row written", len(state.read_rows(state.phase_paths(small)["audit"])), rows_before)
# a decision of the owner's review that changes a fact the plan states sends the phase back to planning (the way the post-mortem's
# replan goes), and the amended plan passes the post-mortem again before anything executes.
# Seen red on master: FAIL: session: phase-review -> planning is allowed: got False
#                     FAIL: phase-review -> planning: exit 0: got (1, 'apex stage: phase-review -> planning is not in data/stages.json\n'), want (0, '')
amend = os.path.join(repo, ".apex", "milestones", "v1", "phases", "07-amend")
os.makedirs(amend)
for to in ("premortem", "planning", "postmortem", "executing", "phase-review"):
    step(amend, to, cwd=repo)
r = helpers.apex(repo, "stage", amend, "planning", "--why", "D10 replaces D2")
s.eq("phase-review -> planning: exit 0", (r.returncode, r.stderr), (0, ""))
s.eq("phase-review -> planning: the row", state.read_rows(state.phase_paths(amend)["audit"])[-1]["detail"], "planning D10 replaces D2")
step(amend, "postmortem", cwd=repo)
r = helpers.apex(repo, "stage", amend, "executing")
s.eq("planning -> postmortem -> executing again: exit 0", (r.returncode, r.stderr), (0, ""))
closed = os.path.join(repo, ".apex", "milestones", "v1", "phases", "06-closed")
os.makedirs(closed)
for to in ("premortem", "planning", "postmortem", "executing", "phase-review", "closed"):
    step(closed, to, cwd=repo)
r = helpers.apex(repo, "stage", closed, "planning")
s.eq("closed -> planning stays refused (negative control)", r.returncode, 1)

# ---- closed for work finished outside the steps: from any stage that is not an end, at a reason ---------------------------

# Seen red on the code before it:
#   FAIL: no row: closed with a reason: got (1, 'apex stage: discuss -> closed is not in data/stages.json\n'), want (0, '')
#   FAIL: executing: closed with a reason: got (1, 'apex stage: executing -> closed is not in data/stages.json\n'), want (0, '')
#   FAIL: no reason ('--why', ' '): one line that says what to write: apex stage: discuss -> closed is not in data/stages.json
# and for a part, when every folder took the new way:
#   FAIL: a part: closed with a reason is refused as before, no row: got (0, '', 'closed'), want (1, 'apex stage: executing -> closed is not in data/stages.json\n', None)
# and on the line that only asked for a reason:
#   FAIL: no reason (): one line that says who may, and what to write: apex stage: discuss -> closed needs a reason: pass --why (or --why-file) with where the result of the work lives
out_repo = helpers.toy_repo()
out_env = dict({k: "" for k in helpers.SESSION_VARS}, CLAUDE_CODE_SESSION_ID="sess-out")
done = helpers.apex(out_repo, "phase", "new", "alpha", env=out_env).stdout.strip()
for why in ((), ("--why", " ")):
    r = helpers.apex(out_repo, "stage", done, "closed", *why, env=out_env)
    s.eq("no reason %s: exit 1, no row" % (why,), (r.returncode, state.last_stage(done)), (1, None))
    s.ok("no reason %s: one line that says who may, and what to write" % (why,),
         r.stderr.count("\n") == 1 and all(x in r.stderr for x in ("discuss -> closed is not in data/stages.json", "from phase-review",
                                                                  "owner's word", "where the result of the work lives")), r.stderr)
r = helpers.apex(out_repo, "stage", done, "closed", "--why", "merged by hand in PR 7", env=out_env)
s.eq("no row: closed with a reason", (r.returncode, r.stderr), (0, ""))
r = helpers.apex(out_repo, "phase", "list", "--json", env=out_env)
s.eq("phase list shows it closed", [(p["stage"], p["open"]) for m in json.loads(r.stdout)["milestones"] for p in m["phases"]], [("closed", False)])
r = helpers.apex(out_repo, "session", "--json", env=out_env)
s.eq("session shows it closed", json.loads(r.stdout)["stage"], "closed")
r = helpers.apex(out_repo, "panel", env=out_env)
shown = json.loads(r.stdout)
s.eq("panel shows it closed", (shown["phase"]["stage"], [(p["stage"], p["open"]) for p in shown["roadmap"]]), ("closed", [("closed", False)]))

ran = os.path.join(repo, ".apex", "milestones", "v1", "phases", "08-ran")
os.makedirs(ran)
for to in ("planning", "executing"):
    step(ran, to, cwd=repo)
r = helpers.apex(repo, "stage", ran, "closed", "--why", "shipped from another branch")
s.eq("executing: closed with a reason", (r.returncode, r.stderr), (0, ""))
for to, why in (("closed", "again"), ("executing", "")):
    r = helpers.apex(repo, "stage", ran, to, "--why", why)
    s.eq("closed stays an end: -> %s" % to, r.returncode, 1)
gone = os.path.join(repo, ".apex", "milestones", "v1", "phases", "09-gone")
os.makedirs(gone)
step(gone, "cancelled", cwd=repo)
r = helpers.apex(repo, "stage", gone, "closed", "--why", "done elsewhere")
s.eq("cancelled -> closed with a reason stays refused", (r.returncode, state.last_stage(gone)), (1, "cancelled"))

# a part nested in a phase is not a phase: the steps alone move it
part = os.path.join(repo, ".apex", "milestones", "v1", "phases", "10-parts", "10.1-a")
os.makedirs(part)
r = helpers.apex(repo, "stage", part, "closed", "--why", "done elsewhere")
s.eq("a part: closed with a reason is refused as before, no row", (r.returncode, r.stderr, state.last_stage(part)),
     (1, "apex stage: executing -> closed is not in data/stages.json\n", None))

# ---- which chat leads a phase: a note that `apex stage` writes in Apex's folder ------------------------------------------
# Seen red before the note existed:
#   FAIL: the chat that leads 01-alpha = none, want orca-1
# with Apex's folder asked for without the phase's folder:
#   FAIL: the note is in other/.git/apex, want toy/.git/apex
# with the note written before the table is asked:
#   FAIL: the chat after a refused change = orca-2, want orca-1

lead_repo = helpers.toy_repo()
other_repo = helpers.toy_repo()
PHASE = "milestones/v1/phases/01-alpha"
alpha = os.path.join(lead_repo, ".apex", *PHASE.split("/"))
os.makedirs(os.path.join(alpha, "01.1-a"))
chat = dict({k: "" for k in helpers.SESSION_VARS}, ORCA_AGENT_SESSION_ID="orca-1", CLAUDE_CODE_SESSION_ID="claude-1")


def note(key=PHASE.replace("/", "--"), repository=lead_repo):
    path = os.path.join(repository, ".git", "apex", "leads", key + ".json")
    if not os.path.isfile(path):
        return None
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def leads(label, want, **kw):
    got = (note(**kw) or {}).get("orca", "none")
    s.ok(label, got == want, "%s = %s, want %s" % (label, got, want))


# typed in another repository: the note goes with the phase's documents
before = int(time.time())
r = helpers.apex(other_repo, "stage", alpha, "premortem", env=chat)
s.eq("a stage change in a chat of Orca: the output of today", (r.returncode, r.stdout, r.stderr), (0, "discuss -> premortem\n", ""))
if note() is None and note(repository=other_repo):
    s.ok("where the note lies", False, "the note is in other/.git/apex, want toy/.git/apex")
leads("the chat that leads 01-alpha", "orca-1")
got = note() or {}
s.eq("the shape of the note", {k: v for k, v in got.items() if k != "at"},
     {"schema": 1, "phase": PHASE, "orca": "orca-1", "claude": "claude-1"})
s.ok("at is whole seconds of now", type(got.get("at")) is int and before <= got["at"] <= time.time(), repr(got.get("at")))

r = helpers.apex(lead_repo, "stage", alpha, "closed", env=dict(chat, ORCA_AGENT_SESSION_ID="orca-2"))
s.eq("premortem -> closed without a reason is refused", r.returncode, 1)
leads("the chat after a refused change", "orca-1")

r = helpers.apex(lead_repo, "stage", alpha, "planning", env=dict(chat, ORCA_AGENT_SESSION_ID=""))
s.eq("without Orca's variable: the same output", (r.returncode, r.stdout, r.stderr), (0, "premortem -> planning\n", ""))
leads("an older note stays without Orca's variable", "orca-1")

# a part's change notes the phase that owns it, and the newest chat replaces the one before
r = helpers.apex(lead_repo, "stage", os.path.join(alpha, "01.1-a"), "reviewing",
                 env=dict(chat, ORCA_AGENT_SESSION_ID="orca-3", CLAUDE_CODE_SESSION_ID=""))
s.eq("a part's stage change: exit 0", (r.returncode, r.stderr), (0, ""))
leads("the chat after a part's change", "orca-3")
s.eq("a chat that is not Claude Code's", (note() or {}).get("claude", "absent"), None)
folder = os.path.join(lead_repo, ".git", "apex", "leads")
s.eq("one file for a phase, nothing left beside it", os.listdir(folder) if os.path.isdir(folder) else [],
     ["milestones--v1--phases--01-alpha.json"])

shop = "subprojects/shop/" + PHASE
os.makedirs(os.path.join(lead_repo, ".apex", *shop.split("/")))
helpers.apex(lead_repo, "stage", os.path.join(lead_repo, ".apex", *shop.split("/")), "premortem", env=chat)
s.eq("a subproject's phase", (note(shop.replace("/", "--")) or {}).get("phase"), shop)

silent = os.path.join(lead_repo, ".apex", "milestones", "v1", "phases", "02-silent")
os.makedirs(silent)
r = helpers.apex(lead_repo, "stage", silent, "premortem", env=dict(chat, ORCA_AGENT_SESSION_ID=""))
s.eq("without Orca's variable nothing is written", (r.returncode, note("milestones--v1--phases--02-silent")), (0, None))

# a note that cannot be written never fails the stage
blocked = helpers.toy_repo()
helpers.write(blocked, ".git/apex/leads", "a file where the folder goes\n")
stuck = os.path.join(blocked, ".apex", *PHASE.split("/"))
os.makedirs(stuck)
r = helpers.apex(blocked, "stage", stuck, "premortem", env=chat)
s.eq("a note that cannot be written: the same exit and output", (r.returncode, r.stdout), (0, "discuss -> premortem\n"))
s.ok("a note that cannot be written: one line on stderr", r.stderr.count("\n") == 1 and r.stderr.startswith("apex stage: "), r.stderr)

# ---- no one else writes the audit file -----------------------------------------------------------------------------

needle = "audit" + ".tsv"
hits, scanned = [], 0
for dirpath, _, files in os.walk(os.path.join(ROOT, "lib")):
    for f in files:
        p = os.path.join(dirpath, f)
        if f.endswith(".py") and os.path.relpath(p, os.path.join(ROOT, "lib")) != os.path.join("apex", "state.py"):
            scanned += 1
            with open(p, encoding="utf-8") as fh:
                if needle in fh.read():
                    hits.append(os.path.relpath(p, ROOT))
s.ok("the scan looked at the python files of lib/", scanned > 5, "scanned %d" % scanned)
s.eq("outside state.py, lib/ never names the audit file", hits, [])

s.done()
