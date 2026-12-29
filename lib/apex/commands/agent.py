"""Run a role's agent as an Orca worker from any harness: apex agent start|wait|answer.

`start <role> --brief FILE [--size S] [--agent A --model M] [--worktree PATH] [--title T]` starts the agent `.claude/apex.json` names for the
role (`agents`, default claude) with the model of the role at the size (`--size`, default normal), in `--worktree` (default: the checkout the
command runs in) with the body of `agents/<role>.md` and the brief as its spec: a worker has no `subagent_type`, so this is what Claude
Code's `Agent` tool does for a session that is not Claude Code. `--agent` and `--model` together replace what the configuration says (the
owner's `model: <name>` for a critique); the model is checked against the agent's names as the configuration is. It prints one JSON object,
`{dispatch, run}`, and says on stderr that a question of the worker is heard only by `wait`. When no terminal of the caller's own can be the sender it makes one, a tab titled `apex agent <role>`. Exit 0, 2 for a usage error, an unknown role or a configuration that cannot be used, 1 when Orca refused.

`wait <dispatch> [--timeout S]` returns once the worker settled and prints `{state, line}`, `line` being the last reply line
of the worker: exit 0 for `succeeded`, 1 for `failed` or `stopped` or an Orca that stopped answering, 124 past `--timeout`. It also returns,
with exit 3, while a question of the worker is open: `{state, question, answer}`, `state` being `question` or `escalation` and `answer` the
command that answers it; then run `wait` again. A worker whose session exited without settling (`liveness` `exited`), with no question open, ends it too: exit 1, its state and
last line. It only peeks: Orca tells a worker whose question was taken to decide alone. Once the
worker settled it closes the tab `start` made for it, found from what Orca says (`_close_sender`). The poll pauses APEX_AGENT_POLL_S seconds (default 5).

`answer <dispatch> --body-file FILE|-` gives the text (`-`: stdin) to the worker as the reply to that same question. Exit 0 when given, 1 when no
question is open, the text is empty or Orca refused, 2 for a usage error.
"""
import json
import os
import sys
import tempfile
import time
import uuid

from apex import config, textopts
from apex.execute import orca
from apex.execute.base import WaveError, git
from apex.util import env_seconds

START_USAGE = ("usage: apex agent start <role> --brief FILE [--size small|normal|big] [--agent A --model M] [--worktree PATH] [--title TEXT]\n"
               "  roles: %s\n" % ", ".join(config.ROLES))
WAIT_USAGE = "usage: apex agent wait <dispatch> [--timeout SECONDS]\n"
ANSWER_USAGE = "usage: apex agent answer <dispatch> --body-file FILE|-\n"
TITLE = "apex agent "  # of the tab `start` makes, with the role after it
END = ("When your work is done, send `worker_done` as the Orca preamble above asks (`orca orchestration send --type worker_done`) first, "
       "then end your turn with ONLY the reply line your standing orders give and nothing after it.")


def _parse(argv, valued):
    """(positionals, {option: value}) or None when an option is unknown or lacks its value."""
    pos, got, i = [], {}, 0
    while i < len(argv):
        if argv[i] in valued:
            if i + 1 >= len(argv):
                return None
            got[argv[i]] = argv[i + 1]
            i += 2
        elif argv[i].startswith("-"):
            return None
        else:
            pos.append(argv[i])
            i += 1
    return pos, got


def _seat(cfg, role, got):
    """(agent, model): the configured ones, or the pair given on the command line (both, and the model must fit the agent)."""
    size = got.get("--size", "normal")
    if ("--agent" in got) != ("--model" in got):
        raise config.ConfigError("--agent and --model go together: a model belongs to one agent")
    if "--agent" not in got:
        return config.agent(cfg, role), config.model(cfg, role, size)
    config.agent(cfg, role)  # the role is checked
    agent, model = got["--agent"], got["--model"]
    if agent not in config.AGENTS:
        raise config.ConfigError("unknown agent %r (agents: %s)" % (agent, ", ".join(config.AGENTS)))
    what, fits = config.AGENTS[agent]
    if not fits(model):
        raise config.ConfigError("--model %r is not %s, which agent %s takes" % (model, what, agent))
    return agent, model


def _spec(role, brief):
    return "%s\n\nYour brief is %s. Read it first and follow it.\n\n%s\n" % (orca.agent_body(role), brief, END)


def start(argv):
    parsed = _parse(argv, ("--brief", "--size", "--agent", "--model", "--worktree", "--title"))
    if parsed is None or len(parsed[0]) != 1 or "--brief" not in parsed[1]:
        sys.stderr.write(START_USAGE)
        return 2
    (role,), got = parsed
    brief = os.path.abspath(got["--brief"])
    if not os.path.isfile(brief):
        sys.stderr.write("apex agent: the brief %s is not a file\n" % got["--brief"])
        return 2
    try:
        cfg = config.load()
        agent, model = _seat(cfg, role, got)
        spec = _spec(role, brief)
        top = os.path.realpath(got["--worktree"]) if "--worktree" in got else None
        if top is None:
            r = git(os.getcwd(), "rev-parse", "--show-toplevel")
            if r.returncode:
                raise config.ConfigError("not in a git repository: pass --worktree")
            top = os.path.realpath(r.stdout.strip())
    except (config.ConfigError, WaveError) as e:
        sys.stderr.write("apex agent: %s\n" % e)
        return 2
    made, sender = None, orca.own_terminal()
    fd, spec_file = tempfile.mkstemp(prefix="apex-agent-", suffix=".md")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(spec)
        if sender is None:
            made = sender = orca.terminal_create(top, TITLE + role)
        run = orca.run_create("apex agent %s" % role, sender)
        dispatch = orca.start(run, spec_file, model, top, sender, title=got.get("--title") or "apex %s" % role, agent=agent)
    except orca.OrcaError as e:
        if made:
            _close(made)
        sys.stderr.write("apex agent: %s\n" % e)
        return 1
    finally:
        os.remove(spec_file)
    print(json.dumps({"dispatch": dispatch, "run": run}))
    sys.stderr.write("apex agent: a question of the worker is heard only while `apex agent wait %s` runs\n" % dispatch)
    return 0


def _close(terminal):
    try:
        orca.terminal_close(terminal)
    except orca.OrcaError:
        pass


def _sender(task):
    """The terminal Orca names as the creator of `task`: the mailbox a worker's question goes to."""
    return (orca.result("orchestration", "dispatch-show", "--task", task or "").get("dispatch") or {}).get("creator_handle")


def _question(dispatch, shown, sender):
    """The oldest open question, or escalation of its own, of the worker `shown` in the mailbox of `sender`; None when it has none."""
    for m in orca.peek_questions(sender, shown.get("runId") or "") if sender else ():
        payload = m.get("payload")
        if not isinstance(payload, dict) or payload.get("dispatchId") != dispatch:
            continue
        if m["type"] == "question" or not set(payload) - {"taskId", "dispatchId"}:  # an escalation of Orca's own adds a fact (`Run.steer`), and no answer clears it
            return m
    return None


def _text(m):
    text = [x for x in (m.get("subject"), m.get("body")) if isinstance(x, str) and x.strip()]
    if m["payload"].get("options"):
        text.append("Options: " + ", ".join(map(str, m["payload"]["options"])))
    return "\n\n".join(dict.fromkeys(text))


def _close_sender(task):
    """Close the tab `start` made for the worker of `task`: the terminal Orca names as its creator, when it has the title `start` gives and is not
    the caller's own. In any doubt it stays open."""
    try:
        sender = _sender(task)
        if not sender or sender == os.environ.get("ORCA_TERMINAL_HANDLE"):
            return
        tab = orca.result("terminal", "show", "--terminal", sender).get("terminal") or {}
    except orca.OrcaError:
        return
    if (tab.get("title") or "").startswith(TITLE):
        _close(sender)


def wait(argv):
    parsed = _parse(argv, ("--timeout",))
    if parsed is None or len(parsed[0]) != 1:
        sys.stderr.write(WAIT_USAGE)
        return 2
    (dispatch,), got = parsed
    try:
        limit = float(got["--timeout"]) if "--timeout" in got else None
    except ValueError:
        sys.stderr.write(WAIT_USAGE)
        return 2
    pause, deadline = env_seconds("APEX_AGENT_POLL_S", 5.0), None if limit is None else time.monotonic() + limit
    sender = None
    try:
        while True:
            shown = orca.show(dispatch)
            state = shown.get("state")
            if state in orca.SETTLED:
                break
            try:
                sender = sender or _sender(shown.get("taskId"))
                asked = _question(dispatch, shown, sender)
                if asked:
                    print(json.dumps({"state": asked["type"], "question": _text(asked), "answer": "apex agent answer %s --body-file -" % dispatch}))
                    return 3
            except orca.OrcaError:
                pass  # the mailbox is out of reach (the sender's tab was closed): the worker may be fine, so wait on
            if shown.get("liveness") == "exited":  # an exited session never settles; its open question came first
                break
            if deadline is not None and time.monotonic() >= deadline:
                sys.stderr.write("apex agent: the worker %s is still running after %s s\n" % (dispatch, got["--timeout"]))
                return 124
            time.sleep(pause)
        line = orca.last_text(dispatch)
    except (orca.OrcaError, orca.OrcaDown) as e:
        sys.stderr.write("apex agent: %s\n" % e)
        return 1
    _close_sender(shown.get("taskId"))
    print(json.dumps({"state": state, "line": line}))
    return 0 if state == "succeeded" else 1


def answer(argv):
    if "--body-file" not in argv:
        sys.stderr.write(ANSWER_USAGE)
        return 2
    argv = textopts.expand(argv, ("body",), "apex agent")
    if argv is None:
        return 2
    parsed = _parse(argv, ("--body",))
    if parsed is None or len(parsed[0]) != 1:
        sys.stderr.write(ANSWER_USAGE)
        return 2
    (dispatch,), got = parsed
    if not got["--body"].strip():
        sys.stderr.write("apex agent: the answer is empty\n")
        return 1
    fd, body_file = tempfile.mkstemp(prefix="apex-agent-", suffix=".md")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(got["--body"])
        shown = orca.show(dispatch)
        sender = None if shown.get("state") in orca.SETTLED else _sender(shown.get("taskId"))  # a reply must not reopen a worker that ended
        asked = _question(dispatch, shown, sender)
        if not asked:
            sys.stderr.write("apex agent: the worker %s has no open question\n" % dispatch)
            return 1
        orca.reply(sender, asked["id"], body_file, str(uuid.uuid5(uuid.NAMESPACE_URL, asked["id"])))  # the same id each time: a repeat delivers once
    except (orca.OrcaError, orca.OrcaDown) as e:
        sys.stderr.write("apex agent: %s\n" % e)
        return 1
    finally:
        os.remove(body_file)
    return 0


def main(argv):
    if argv[:1] == ["start"]:
        return start(argv[1:])
    if argv[:1] == ["wait"]:
        return wait(argv[1:])
    if argv[:1] == ["answer"]:
        return answer(argv[1:])
    sys.stderr.write("usage: apex agent <start|wait|answer> ...\n")
    return 2
