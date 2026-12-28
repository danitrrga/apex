#!/usr/bin/env python3
"""core.rounds and `apex rounds`: the round counter of a phase folder, read from its audit rows.

A round is a `round` row whose detail starts with the word `use`, since the last `round` row whose detail starts with
`reset`. An `evidence` row, red or green, does not count; a `round` row with any other detail does not count. The cap is the configuration's `rounds` (default 3), never a constant in the code. Rows are written with
state.append_audit and read back by the command through state.read_rows; the wiring goes through `bin/apex rounds` on a
toy repo.

Seen red before the code existed (lib/apex/core/rounds.py absent; the test stops at the import):
  FAIL: cannot import apex.core.rounds: cannot import name 'rounds' from 'apex.core' (.../lib/apex/core/__init__.py)

Seen red while each red SHA of the audit was a round, spent or not (a mechanical red gate used up the review rounds):
  FAIL: red shas alone count 0: got 3, want 0
  FAIL: a use row counts 1 whatever evidence is beside it: got 4, want 1

Controls, each seen red on a copy of the repo with one thing changed (first FAIL lines shown):
  - the cap is 3 whatever the configuration says:
      FAIL: cap 2 from .claude/apex.json: got (0, 'rounds 1/3'), want (0, 'rounds 1/2')
  - every round row counts as a use (the detail's first word is not checked):
      FAIL: a round row that is neither use nor reset does not count: got 4, want 0
  - a folder with no audit file is read as zero rounds:
      FAIL: a folder with no audit file: exit 2: got 0, want 2
  - --use and --reset both accepted:
      FAIL: --use and --reset together: exit 2: got 0, want 2
  - a blank motive accepted (both checks, in the command and in core.rounds.record):
      FAIL: --use with a blank motive: exit 2: got 0, want 2
  - `--use` takes the next flag as its motive:
      FAIL: --use swallowing the next flag as its motive: exit 2: got 0, want 2
  - the command names the audit file in its own source:
      FAIL: outside state.py, lib/ never names the audit file: got ['lib/apex/commands/rounds.py'], want []
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import helpers  # noqa: E402

ROOT = helpers.ROOT
sys.path.insert(0, os.path.join(ROOT, "lib"))
s = helpers.Suite()
try:
    from apex import state  # noqa: E402
    from apex.core import rounds  # noqa: E402
except ImportError as e:
    print("FAIL: cannot import apex.core.rounds: %s" % e)
    sys.exit(1)

repo = helpers.toy_repo()
helpers.write(repo, ".claude/apex.json", json.dumps({"schema": 1}))
_n = [0]


def job():
    """A new phase folder with no rows."""
    _n[0] += 1
    d = os.path.join(repo, ".apex", "milestones", "v1", "phases", "%02d-x" % _n[0])
    os.makedirs(d)
    return d


def red(d, sha, rc="1"):
    state.append_audit(d, "evidence", sha=sha, rc=rc, detail="{}")


def use(d, why="merge conflict"):
    state.append_audit(d, "round", detail="use " + why)


def reset(d, why="owner fix"):
    state.append_audit(d, "round", detail="reset " + why)


def run(d, *args):
    r = helpers.apex(repo, "rounds", d, *args)
    return r.returncode, r.stdout.strip(), r.stderr


def count(d):
    return rounds.count(state.read_rows(state.phase_paths(d)["audit"]))


# ---- the counting rule ---------------------------------------------------------------------------------------------

d = job()
red(d, "a" * 40); red(d, "b" * 40); red(d, "c" * 40, rc="2")
s.eq("red shas alone count 0", count(d), 0)
s.eq("red shas alone: exit 0 and the count", run(d)[:2], (0, "rounds 0/3"))
use(d)
s.eq("a use row counts 1 whatever evidence is beside it", count(d), 1)

d = job()
use(d); use(d, "walk fix"); reset(d)
s.eq("a reset after use rows leaves 0", count(d), 0)
s.eq("after --reset's row: rounds 0/3", run(d)[:2], (0, "rounds 0/3"))
use(d)
s.eq("a use row after the reset counts", count(d), 1)

d = job()
state.append_audit(d, "stage", detail="intake")
state.append_audit(d, "round", detail="note something")
state.append_audit(d, "round", detail="user fix")
state.append_audit(d, "round", detail="")
state.append_audit(d, "round", detail="resetting nothing")
s.eq("a stage row, or a round row that is neither use nor reset, does not count", count(d), 0)

# ---- the cap comes from the configuration --------------------------------------------------------------------------

helpers.write(repo, ".claude/apex.json", json.dumps({"schema": 1, "rounds": 2}))
d = job()
use(d)
s.eq("cap 2 from .claude/apex.json", run(d)[:2], (0, "rounds 1/2"))
use(d)
s.eq("cap 2 is exhausted at 2", run(d)[:2], (1, "rounds 2/2"))
helpers.write(repo, ".claude/apex.json", json.dumps({"schema": 1, "rounds": 0}))
code, out, err = run(d)
s.eq("a cap that is not a positive integer: exit 2", code, 2)
s.ok("a bad cap: the message names the key", "rounds" in err, err)
helpers.write(repo, ".claude/apex.json", json.dumps({"schema": 1}))

# ---- apex rounds --use and --reset ----------------------------------------------------------------------------------

d = job()
use(d); use(d)
code, out, err = run(d, "--use", "merge conflict")
s.eq("--use as the third round: rounds 3/3, exit 1", (code, out), (1, "rounds 3/3"))
rows = state.read_rows(state.phase_paths(d)["audit"])
s.eq("--use writes one round row with the motive", [(x["kind"], x["detail"]) for x in rows[-1:]],
     [("round", "use merge conflict")])
s.eq("--use adds exactly one row", len(rows), 3)
code, out, err = run(d, "--reset", "owner fixed it")
s.eq("--reset: rounds 0/3, exit 0", (code, out), (0, "rounds 0/3"))
rows = state.read_rows(state.phase_paths(d)["audit"])
s.eq("--reset writes one round row with the motive", [(x["kind"], x["detail"]) for x in rows[-1:]],
     [("round", "reset owner fixed it")])
s.eq("--reset adds exactly one row", len(rows), 4)
s.eq("plain read after the reset", run(d)[:2], (0, "rounds 0/3"))
s.eq("a plain read writes nothing", len(state.read_rows(state.phase_paths(d)["audit"])), 4)

d = job()
before = os.listdir(d)
s.eq("--use and --reset together: exit 2", run(d, "--use", "x", "--reset", "y")[0], 2)
s.eq("--reset with no motive: exit 2", run(d, "--reset")[0], 2)
s.eq("--use with no motive: exit 2", run(d, "--use")[0], 2)
s.eq("--use with a blank motive: exit 2", run(d, "--use", "  ")[0], 2)
s.eq("--reset with an empty motive: exit 2", run(d, "--reset", "")[0], 2)
s.eq("an unknown flag: exit 2", run(d, "--bogus")[0], 2)
s.eq("--use swallowing the next flag as its motive: exit 2", run(d, "--use", "--reset")[0], 2)
s.eq("a refused option writes nothing", os.listdir(d), before)
s.eq("no folder at all: exit 2", helpers.apex(repo, "rounds").returncode, 2)
s.eq("a folder that is not there: exit 2", run(os.path.join(repo, "nowhere"))[0], 2)
s.eq("--use in a folder that is not there: exit 2", run(os.path.join(repo, "nowhere"), "--use", "x")[0], 2)
s.ok("--use in a folder that is not there makes none", not os.path.exists(os.path.join(repo, "nowhere")))
s.eq("a folder with no audit file: exit 2", run(d)[0], 2)
s.ok("a folder with no audit file: the message says so", "no audit rows" in run(d)[2], run(d)[2])
s.ok("a read makes no audit file", not os.path.exists(state.phase_paths(d)["audit"]))
s.eq("--use in a folder with no rows yet counts 1", run(d, "--use", "first")[:2], (0, "rounds 1/3"))

r = helpers.apex(repo, "help")
s.ok("`apex help` lists rounds", any(line.split()[:2] == ["apex", "rounds"] for line in r.stdout.splitlines()), r.stdout)

# ---- no one else writes or names the audit file --------------------------------------------------------------------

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
