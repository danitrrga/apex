"""Change the stage of a phase, only if data/stages.json allows it: apex stage <dir> <stage> [--why TEXT | --why-file PATH].
`--why=TEXT` is `--why TEXT`, as `apex rounds` takes `--use=TEXT`.

`<dir>` is a phase or a subphase. A legal change adds a
`stage` row through state.append_audit (the target stage and the why, at the HEAD of the folder) and prints
`<from> -> <to>`. Exit 0 on a change, 1 when the table refuses it (the message names both stages, and no
row is written), 2 for a usage error or a folder or table that cannot be used.

For work finished outside the steps, and only at the word of the owner, `closed --why "<where the result lives>"` is taken on a phase folder from any stage that is not an end.

A change taken in a chat of Orca also notes that chat as the one that leads the phase (`### apex stage` of the guide).
"""
import json
import os
import sys
import time
from pathlib import Path

from apex import config, state, sysutil, textopts
from apex.core import stages

USAGE = "usage: apex stage <dir> <stage> [--why TEXT | --why-file PATH|-]\n"


def _note_lead(folder):
    """Writes `leads/<key>.json` in Apex's folder of the repository that holds `folder`, not of the one the command is typed in.
    Nothing without Orca's variable. A note that cannot be written is one line on stderr: the stage has already changed."""
    orca = os.environ.get("ORCA_AGENT_SESSION_ID")
    parts = state._owner(Path(os.path.abspath(folder))).parts
    if not orca or state.PLAN_DIR not in parts:
        return
    # from the end, so a checkout that lies inside another `.apex` folder does not mislead it
    phase = parts[len(parts) - parts[::-1].index(state.PLAN_DIR):]
    note = {"schema": 1, "phase": "/".join(phase), "orca": orca, "claude": os.environ.get("CLAUDE_CODE_SESSION_ID") or None,
            "at": int(time.time())}
    try:
        leads = os.path.join(config.apex_dir(folder), "leads")
        os.makedirs(leads, exist_ok=True)
        path = os.path.join(leads, "--".join(phase) + ".json")
        tmp = "%s.%d.tmp" % (path, os.getpid())
        with open(tmp, "w", encoding="utf-8", newline="\n") as f:
            json.dump(note, f)
        sysutil.replace(tmp, path)
    except (OSError, config.ConfigError) as e:
        sys.stderr.write("apex stage: the chat that leads the phase was not noted: %s\n" % e)


def main(argv):
    argv = textopts.expand(argv, ("why",), "apex stage")
    if argv is None:
        return 2
    args, why, given, i = [], "", 0, 0
    while i < len(argv):
        flag, eq, text = argv[i].partition("=")
        if flag != "--why":
            args.append(argv[i])
            i += 1
            continue
        if not eq:
            if i + 1 >= len(argv):
                sys.stderr.write(USAGE)
                return 2
            text = argv[i + 1]
        why, given = text, given + 1
        i += 1 if eq else 2
    if given > 1 or len(args) != 2 or any(a.startswith("-") for a in args):
        sys.stderr.write(USAGE)
        return 2
    folder, to = args
    try:
        if os.path.isdir(folder):  # a folder that is not there is the command's own error below
            state.team_gate(folder, "find", str(state._owner(Path(os.path.abspath(folder)))))  # a teammate's phase takes no stage change from this person: the refusal names the author and `--take`
        frm = stages.advance(folder, to, why)
    except stages.Refused as e:
        sys.stderr.write("apex stage: %s\n" % e)
        return 1
    except (state.StateError, config.ConfigError) as e:
        sys.stderr.write("apex stage: %s\n" % e)
        return 2
    _note_lead(folder)
    print("%s -> %s" % (frm, to))
    return 0
