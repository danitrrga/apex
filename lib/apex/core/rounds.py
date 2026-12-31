"""The round counter of a phase folder: how many implement-verify rounds it has used, against the configured cap.

A round is a `round` row whose detail starts with the word `use`, counted since the last `round` row whose detail starts
with the word `reset`; any other row is none, a red `evidence` row included: whoever starts a fixer spends the round.

The cap is the configuration's `rounds` (config.py), a positive integer; it is never fixed here. The rows are read with
state.read_rows and written with state.append_audit, which this module never bypasses.

Imports only the standard library, state and config.
"""
import os

from apex import config, state


def _word(row):
    """The first word of a row's detail, or ''."""
    words = row.get("detail", "").split(None, 1)
    return words[0] if words else ""


def count(rows):
    """The rounds the rows (as state.read_rows gives them, oldest first) have used."""
    used = 0
    for row in rows:
        if row.get("kind") == "round":
            word = _word(row)
            used = 0 if word == "reset" else used + (word == "use")
    return used


def asked_from(folder):
    """Where the configuration of the plan in `folder` is asked from: `folder`, or None (the checkout the command was started in) when
    `folder` is in no repository, as the temporary folder of another driver is."""
    try:
        config.repo_checkout(folder)
    except config.NoRepository:
        return None
    return folder


def cap(cwd=None):
    """The configured cap, found from `cwd` (a phase folder works: the main checkout is found through git; `asked_from`). Raises
    config.ConfigError for a cap that is not a positive integer."""
    value = config.load(asked_from(cwd))["rounds"]
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise config.ConfigError("rounds is %r in the configuration: it must be a positive integer (the cap of rounds per phase)"
                                 % (value,))
    return value


def status(folder):
    """`(used, cap)` of a phase folder. state.StateError when the folder has no audit rows to count."""
    path = state.phase_paths(folder)["audit"]
    if not os.path.isfile(path):
        raise state.StateError("%s has no audit rows yet: nothing to count (is it a phase folder?)" % folder)
    return count(state.read_rows(path)), cap(str(folder))


def record(folder, kind, motive):
    """Write the `use` or `reset` row; `kind` is one of those two words and `motive` is not blank."""
    if kind not in ("use", "reset"):
        raise state.StateError("a round row is `use` or `reset`, got %r" % (kind,))
    if not str(motive).strip():
        raise state.StateError("--%s needs a motive" % kind)
    if not os.path.isdir(str(folder)):
        raise state.StateError("%s is not a folder" % folder)
    state.append_audit(folder, "round", detail="%s %s" % (kind, motive))
