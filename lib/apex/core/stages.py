"""The stage table of data/stages.json and the one way to change a stage: `advance`.

The table is `{start, transitions}`, `transitions` being `{from: [to, ...]}`. Only scripts change a stage, and the
table is the check. A legal change is recorded through `state.append_audit`, which this module never bypasses; the stage a
folder is in is `state.last_stage` (the target of its last `stage` row) or, with no row yet, the table's start.

A phase's start is `discuss`, except in a subphase nested in a phase (`phases/<NN-slug>/<NN.M-slug>`): its discuss and
its plan were done in the phase, so it starts in `executing`. An `NN.M-slug` folder directly under `phases/` (the
converter's) is a phase of its own and starts in `discuss`; the parent tells them apart, never the folder's own name.

`advance` reads the current stage and writes the new one in two steps, with no lock: two scripts changing the same folder
at the same moment are not serialised (one folder has one driver at a time).

Imports only the standard library and `state`.
"""
import json
import os

from apex import state

TABLE = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__))))),
                     "data", "stages.json")


class Refused(state.StateError):
    """The table does not allow the change. A StateError too: callers that only care that nothing was written catch that."""


def load():
    """The table of data/stages.json."""
    try:
        with open(TABLE, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError) as e:
        raise state.StateError("%s cannot be read (%s)" % (TABLE, e))


def allowed(frm, to):
    """Whether `frm -> to` is in the transitions. An unknown stage is False."""
    return to in load()["transitions"].get(frm, ())


def start_of(dir):
    """The stage a folder with no stage row is in: the table's start, but `executing` for a subphase nested in a phase."""
    p = os.path.abspath(str(dir))
    if state._SUBPHASE.match(os.path.basename(p)) and state._PHASE.match(os.path.basename(os.path.dirname(p))):
        return "executing"
    return load()["start"]


def current(dir):
    """The stage a folder is in: the target of its last `stage` row, else `start_of`."""
    return state.last_stage(dir) or start_of(dir)


def advance(dir, to, why="", cwd=None):
    """Move the folder to stage `to` if the table allows it, and return the stage it left. The row is written by
    `state.append_audit` with the HEAD of `cwd` (default: the folder itself) and the detail `<to> <why>`. A change the
    table does not allow raises Refused (a StateError) `<from> -> <to> is not in data/stages.json` and writes nothing.
    A phase (not a part nested in one) also reaches `closed` from any stage that is not an end, at a reason: work finished outside the steps."""
    if not os.path.isdir(str(dir)):
        raise state.StateError("%s is not a folder" % dir)
    frm = current(dir)
    if not allowed(frm, to):
        refused = "%s -> %s is not in data/stages.json" % (frm, to)
        # not table rows: the table cannot ask for a reason. A part nested in a phase (its start is not the table's) is moved by the steps alone
        if to != "closed" or frm in state.CLOSED_STAGES or start_of(dir) != load()["start"]:
            raise Refused(refused)
        if not (why or "").strip():
            raise Refused(refused + ": the steps close a phase from phase-review; work finished outside them is closed only at the owner's word, "
                          "with --why (or --why-file) saying where the result of the work lives")
    detail = ("%s %s" % (to, why or "")).strip()
    state.append_audit(dir, "stage", detail=detail, cwd=str(dir) if cwd is None else cwd)
    return frm


# ---- progress ---------------------------------------------------------------------------------------------------------

SESSION_ORDER = ("discuss", "premortem", "planning", "postmortem", "executing", "reviewing", "phase-review", "closed")
_EXECUTING = SESSION_ORDER.index("executing")


def progress(stage, part=None, parts=None):
    """How far a phase is, 0.0 to 1.0, for a status bar: the owner's rule. The line is the eight stages of
    SESSION_ORDER (the stages of data/stages.json without `cancelled`); each finished stage counts 1, and `executing`
    counts by its parts: the parts finished over `parts`. The result is the units done over 8.
      - a stage before `executing`: its index (`premortem` is 1 of 8).
      - `executing` in part N of P (`part`, `parts`; 1 and 1 when not named): the parts before N are finished, so 4 + (N - 1) / P
        (4 stages done and part 1 of 2 finished, that is part 2 in hand, is 4.5 of 8; part 1 in hand is 4 of 8).
      - `reviewing` and `phase-review` are a part's checks and come once per part: until the last part they add
        nothing past that part's share of `executing` (4 + N / P), so the bar never goes back when the next part starts; on the
        last part `executing` is finished (5) and each of the two is one more (5, 6).
      - `closed`: 8 of 8.
    None where the stage has no place on that line: `cancelled`, a stage not in the table."""
    if stage not in SESSION_ORDER:
        return None
    i = SESSION_ORDER.index(stage)
    if stage == "closed":
        done = len(SESSION_ORDER)
    elif i < _EXECUTING:
        done = i
    else:
        total = max(parts or 1, 1)
        n = min(max(part or 1, 1), total)
        if stage == "executing":
            done = _EXECUTING + (n - 1) / total
        else:
            done = _EXECUTING + n / total + ((i - _EXECUTING - 1) if n == total else 0)
    return round(done / len(SESSION_ORDER), 3)
