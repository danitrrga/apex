#!/usr/bin/env python3
"""The team gate at the three entry points that take a phase folder by path: `apex subphase new`, `apex stage` and `apex rounds`.

A phase made by A is refused to B wherever B runs the command from; before the fix `state.new_subphase` read the team switch from the
process folder (`team_gate(None, ...)`), so run from a folder outside the team's clone the gate was off, and `apex stage` and
`apex rounds` never called it. Seen red:
  FAIL: B, subphase new from outside the clone: exit code: got 0, want 1
  FAIL: B, stage: exit code: got 0, want 2
  FAIL: B, rounds --use: exit code: got 0, want 2
Controls in the same file: A (the author) is let through by all three, and B in the same folder is let through in a project with no
`team` switch (the refusal is the team's, not the command's).
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lib"))
import helpers  # noqa: E402
from apex import state  # noqa: E402

s = helpers.Suite()
A, B = "a@example.test", "b@example.test"
ENV = {k: "" for k in helpers.SESSION_VARS}


def run(cwd, *args):
    return helpers.apex(cwd, *args, env=ENV)


def who(repo, email):
    helpers.git(repo, "config", "user.email", email)
    helpers.git(repo, "config", "user.name", "Person")


def world(team):
    repo = helpers.toy_repo({"README": "toy\n", ".claude/apex.json": json.dumps({"schema": 1, "project": {"team": True} if team else {}}) + "\n"})
    who(repo, A)
    r = run(repo, "phase", "new", "auth", "--issue", "VIT-42") if team else run(repo, "phase", "new", "auth")
    assert r.returncode == 0, r.stderr
    return repo, r.stdout.strip()


outside = helpers.toy_repo()  # a repository with no team switch: the process folder of a caller that is not in the team's clone
for team in (True, False):
    repo, phase = world(team)
    who(repo, B)
    want = 1 if team else 0
    label = "team" if team else "no team"
    r = run(outside, "subphase", "new", phase, "first")
    s.eq("%s, B, subphase new from outside the clone: exit code" % label, r.returncode, want)
    r = run(repo, "stage", phase, "premortem")  # stage and rounds end a refused folder with exit 2, as for any folder they cannot use
    s.eq("%s, B, stage: exit code" % label, r.returncode, 2 if team else 0)
    r = run(repo, "rounds", phase, "--use", "a motive")
    s.eq("%s, B, rounds --use: exit code" % label, r.returncode, 2 if team else 0)
    if team:
        s.ok("B's refusals name the author", A in r.stderr, r.stderr)
        s.eq("B's refusals wrote nothing: no stage row", state.last_stage(phase), None)
        s.eq("B's refusals made no subphase", [n for n in os.listdir(phase) if n.startswith("42.")], [])
    who(repo, A)
    s.eq("%s, A, stage: exit code" % label, run(repo, "stage", phase, "planning").returncode, 0)
    s.eq("%s, A, rounds --use: exit code" % label, run(repo, "rounds", phase, "--use", "a motive").returncode, 0)
    s.eq("%s, A, subphase new from outside the clone: exit code" % label, run(outside, "subphase", "new", phase, "first").returncode, 0)
    # a part has no author row of its own: its phase's author counts (seen red: team, B, rounds --use on A's part: exit code: got 0, want 2)
    part = [os.path.join(phase, n) for n in os.listdir(phase) if re.match(r"\d+\.\d+-", n)][0]
    who(repo, B)
    s.eq("%s, B, rounds --use on a part: exit code" % label, run(repo, "rounds", part, "--use", "a motive").returncode, 2 if team else 0)
    if team:
        s.eq("team, B, stage on a part: exit code", run(repo, "stage", part, "planning").returncode, 2)
        s.eq("team, B, no stage row written on the part", state.last_stage(part), None)
# a converted phase named `NN.M-slug` directly under phases/ is a phase, not a part: its own author counts. Red while it was read as
# a part, whose author is that of the folder above:
#   FAIL: B, a phase of A named NN.M-slug: stage, rounds --use and subphase new are refused: got [0, 0, 1], want [2, 2, 1]
repo, phase = world(True)
converted = os.path.join(os.path.dirname(phase), "02.5-converted")
os.rename(phase, converted)
who(repo, B)
s.eq("B, a phase of A named NN.M-slug: stage, rounds --use and subphase new are refused",
     [run(repo, "stage", converted, "premortem").returncode, run(repo, "rounds", converted, "--use", "a motive").returncode,
      run(repo, "subphase", "new", converted, "first").returncode], [2, 2, 1])
who(repo, A)
s.eq("control: A is let through", run(repo, "rounds", converted, "--use", "a motive").returncode, 0)
# the author cell of audit.tsv is shown quoted, so a control character in it is text on the screen. Red while it was printed raw:
#   FAIL: phase list: the author is shown, quoted: got (True, False), want (False, True)
repo, _ = world(True)
helpers.git(repo, "config", "user.name", "Per\x1b[2Json")
phase = run(repo, "phase", "new", "second", "--issue", "VIT-43").stdout.strip()


def quoted(label, r):
    text = r.stdout + r.stderr
    s.eq("%s: the author is shown, quoted" % label, ("\x1b" in text, "Per\\x1b[2Json" in text), (False, True))


quoted("phase list", run(repo, "phase", "list"))
who(repo, B)
quoted("a refusal", run(repo, "stage", phase, "premortem"))
helpers.git(repo, "config", "user.email", "")
quoted("a refusal in a clone with no identity", run(repo, "stage", phase, "premortem"))
# a folder outside any repository: the team switch cannot be read; a clean message and exit 2, no traceback (seen red: got a traceback, exit 1)
plain = helpers.mkdtemp_nogit()
os.makedirs(os.path.join(plain, "p"))
r = run(plain, "stage", os.path.join(plain, "p"), "planning")
s.eq("stage in a folder outside a repository: exit code", r.returncode, 2)
s.ok("stage in a folder outside a repository: no traceback", "Traceback" not in r.stderr, r.stderr[-300:])
s.done()
