"""What the discuss opens with, as one JSON: apex discuss [--json] [--phase PHASE] (`--json` changes nothing)

Read-only: it binds no session and creates nothing. It gives the orchestrator, before its first word to the owner, the
configuration (`config.load`, no other way in), the subprojects, the phase the session is bound to (or `--phase`) with its
last stage and whether this is a re-entry, the open phases and the model of each role the discuss launches (`config.model`).
The shape is Appendix C of plan/3.1-conversacion-discuss.md.

`bound.reentry` is true only when the phase has a `stage` row and the last one is `discuss`: a new phase has no rows, so
only the return from the session (3.2) makes it true.

Exit 0 with the framework on, 1 with it off (one line, nothing more), 2 when it cannot run (outside a git repository, an
unusable configuration, a `--phase` that is not a phase of this project, a flag it does not know).
"""
import json
import os
import re
import sys
from pathlib import Path

from apex import config, state

USAGE = "usage: apex discuss [--json] [--phase PHASE]\n"


class Refused(Exception):
    """The command cannot run; the message is one line for stderr (exit 2)."""


def _subproject_of(root, phase_dir):
    m = re.match(r"subprojects/([^/]+)/", os.path.relpath(phase_dir, str(root)).replace(os.sep, "/"))
    return m.group(1) if m else None


def _bound(cwd, session, phase):
    """`{subproject, phase_dir, stage, reentry}` of `--phase`, else of the session's bound phase; all empty for neither."""
    root = state.plan_root(cwd)
    subproject = None
    if phase is not None:
        found = state.find_phase([phase], cwd, session)  # the team gate refuses another person's phase
        if len(found) > 1:
            raise Refused("%r names %d folders: %s" % (phase, len(found), ", ".join(str(p) for p in found)))
        phase = str(found[0])
        subproject = _subproject_of(root, phase)
    else:
        b = state.read_session(cwd, session)
        if b and b["phase_dir"]:
            full = os.path.normpath(os.path.join(str(root.parent), b["phase_dir"]))
            if os.path.isdir(full) and state.mine(full, state.team_gate(cwd, "find")):  # one a teammate took is no longer bound (D33)
                phase, subproject = full, b["subproject"]
    if phase is None:
        return {"subproject": None, "phase_dir": None, "stage": None, "reentry": False}
    ended = state.last_stage(state._owner(Path(phase)))  # a part has no close of its own
    stage = ended if ended in state.CLOSED_STAGES else state.last_stage(phase)
    return {"subproject": subproject, "phase_dir": phase, "stage": stage, "reentry": stage == "discuss"}


def _open_phases(root, me):
    out = []
    for sub in [None] + state.subprojects(root):
        for p in state.open_phases(state.scope_root(root, sub), me):
            out.append({"dir": str(p), "subproject": sub, "stage": state.last_stage(p)})
    return out


def build(cfg, cwd=None, session=None, phase=None):
    """The JSON of Appendix C as a dict."""
    root = state.plan_root(cwd)
    proj, m = cfg["project"], lambda role, size: config.model(cfg, role, size)
    return {"framework": True, "config": cfg["_source"], "project": proj["name"], "main_checkout": proj["main_checkout"],
            "ui": bool(proj.get("ui")), "verdict_command": proj.get("verdict_command"),
            "verdict_tool": (cfg.get("paths") or {}).get("verdict"),
            "subprojects": state.subprojects(root), "bound": _bound(cwd, session, phase), "open_phases": _open_phases(root, state.team_gate(cwd, "find")),
            "models": {"researcher": {"small": m("researcher", "small"), "normal": m("researcher", "normal")},
                       "demo": {"normal": m("demo", "normal")}}}


def main(argv):
    args = list(argv)
    words = []
    if not args or args.pop(0) != "start":
        sys.stderr.write(USAGE)
        return 2
    while args:
        a = args.pop(0)
        if a == "--json":
            continue
        elif a == "--phase" and args:
            phase = [args.pop(0)]
            while args and not args[0].startswith("--"):
                phase.append(args.pop(0))
            words += phase
        elif a.startswith("--phase="):
            words.append(a[len("--phase="):])
        else:
            sys.stderr.write("apex discuss: unknown argument %r\n%s" % (a, USAGE))
            return 2
    try:
        cfg = config.load()
        if not cfg["framework"]:
            sys.stdout.write("apex discuss: the framework is off for this project (framework: false in .claude/apex.json)\n")
            return 1
        d = build(cfg, session=state.session_id(), phase=" ".join(words) or None)
    except (config.ConfigError, state.StateError, Refused) as e:
        sys.stderr.write("apex discuss: %s\n" % e)
        return 2
    sys.stdout.write(json.dumps(d, indent=2) + "\n")
    return 0
