"""Every call `apex wave run` makes to Orca, and what a worker's worktree holds before Orca starts a session in it (09.6 T66).

This is the one module that starts a worker, the seam 01-factory adds `claude -p` beside. What it does that a caller cannot forget:
  - every `orca` call loses ORCA_AGENT_SESSION_ID, ORCA_AGENT_SESSION_SPAWN_TOKEN and ORCA_STRUCTURED_SESSION, else Orca binds the launching
    session's run and sends every completion into the orchestrator's chat;
  - `worker-start` is always `--worktree path:<an existing worktree>` with no creation flag (`--name`, `--repo`, `--base-branch`,
    `--display-name`, `--comment`, `--setup`): Orca refuses them together, and the worktree was made beforehand (`worktree_create`, through execute/spawn.py,
    which falls back to git only where `orca` is not on PATH) so that apex could prepare it;
  - a worker is released only once it is settled: a dispatch that ended its turn without `worker_done` stays `ready` and idle, and Orca
    refuses its `worker-release` (`dispatch_inactive`) until `worker-stop` ran (research/orca-boundary.md): the caller stops it first;
  - Orca knows a worktree it made at once; one made with git (the fallback, a legacy phase worktree) only once it has discovered it, a few seconds after `git worktree add` (`selector_not_found` until then; no Orca command makes it
    discover a path at once), so `start` waits until `orca worktree show` finds it and retries a `selector_not_found` of `worker-start`, for DISCOVER_S;
  - `run-create` and `worker-start` are sent from the terminal the run itself runs in (`own_terminal`: `ORCA_TERMINAL_HANDLE`, never closed by apex), else
    from one apex made for the run (`terminal_create`, closed when the run ends), named with `--from`,
    because with those variables gone Orca has no sender for them (`no_active_sender_terminal`; `orchestration send` takes `--from` too, apex sends none,
    the workers do from their own terminals; worker-show, -read, -stop and -release take none); the workers' `worker_done` go to the run's inbox, not to any chat;
  - the calls the poll loop makes (`show`, `last_text`, `worker_in`, `peek_questions`, `peek_answers`, `send_status`, `reply`, `stop`, `release`) and `run_use` are asked again when Orca answers a transient
    fault (`runtime_unavailable`, a refused or reset connection, a CLI time-out), with a growing pause, for RETRY_S in all (APEX_ORCA_RETRY_S; the pause starts at
    APEX_ORCA_RETRY_POLL_S); past it `OrcaDown` (an OrcaError) is raised, and the run is fenced, not failed (execute/run.py). A call that starts something
    (`worker-start`, `run-create`, `worktree create`) is never repeated: the answer that was lost may have been a success;
  - `repo` is added once, and not at all when `orca repo list` already shows the checkout.
  - with an orchestrator (`--orchestrator`), a worker's question is read with `check --peek --types question,escalation` and what the run tells the orchestrator is one
    `status` message from the run's terminal (`peek_questions`, `send_status`, which returns the message's id); the orchestrator replies to that message, and its reply lands in
    the run's inbox as a `status` whose `thread_id` is that id and whose subject is `Re: <subject>` (`peek_answers`, live probe D); the run gives it to the worker with
    `reply --id <question> --from <run terminal>` (`reply`), which wakes it (live probe C: a chat cannot reply in the run's name, `consumer_fenced`; this process, with the session
    variables gone, can).

`prepare_worker` is the part of a start that is apex's: the worktree holds a copy of the main checkout's `.claude/settings.local.json` with
`env.FORCE_PROMPT_CACHING_5M` `1` merged in (a worker is a top-level session and writes its cache at one hour without it; `worker-start`
takes no `--env`, and the settings' `env` was seen to work), its `apex-worker.json` marker (role, run, unit) in its git dir, and the settings
file in `<git-common-dir>/info/exclude` (git reads a linked worktree's excludes from the common dir only), so that `git status` there stays
clean. Imports the standard library, apex.sysutil and execute.base.
"""
import json
import os
import re
import subprocess
import time

from apex import sysutil
from apex.execute.base import WaveError, git, out
from apex.util import env_seconds

PLUGIN = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__)))))
SESSION_VARS = ("ORCA_AGENT_SESSION_ID", "ORCA_AGENT_SESSION_SPAWN_TOKEN", "ORCA_STRUCTURED_SESSION")
SETTLED = ("succeeded", "failed", "stopped")
SETTINGS = ".claude/settings.local.json"  # with / on every OS: a path below the worktree, and the line git's info/exclude matches
MARKER = "apex-worker.json"
REVIEW_ROLES = ("reviewer", "security-reviewer", "review-verifier", "pre-mortem", "post-mortem")  # the council seat is a reviewer
REVIEW_PLUGINS = ("apex@apex", "ponytail@ponytail")
UNUSED_TOOLS = ("Agent", "AskUserQuestion", "ListAgents", "ReportFindings", "ScheduleWakeup", "ShareOnboardingGuide", "Workflow")  # built-in tools no worker called in 175 transcripts
TRANSIENT = ("runtime_unavailable", "connection refused", "connection reset", "econnrefused", "econnreset", "timed out")  # what an OrcaError says of a fault that passes
UNKNOWN = "outcome_unknown"  # Orca's word, in the JSON of a `worker-start` that exits 1, for a start that may have taken effect
LEFT = "residualResources"  # in the same JSON, what a failed start left open (a terminal, a session); absent or empty when nothing (Orca 1.4.311)
REPLY_LINE = re.compile(
    r"(?:(?:done|wrong-base|question|failed) (?:\S+[/\\])?\.apex-agent[/\\]\S+[/\\]report\.json commits=\d+"
    r"|reviewed (?:\S+[/\\])?\.apex-agent[/\\]\S+[/\\]report\.json looked_at=\d+ findings=\d+ criteria_no=\d+ criteria_unproven=\d+"
    r"|verdicts (?:\S+[/\\])?\.apex-agent[/\\]\S+[/\\]report\.json)\Z"
)


RETRY_S, RETRY_POLL_S, RETRY_POLL_MAX_S = 300.0, 2.0, 30.0  # how long a transient fault is asked again in all, the first pause (doubled up to the last); APEX_ORCA_RETRY_S / APEX_ORCA_RETRY_POLL_S
DISCOVER_S, DISCOVER_POLL_S = 60.0, 1.0  # how long `start` waits for Orca to discover a worktree, and how often it asks; APEX_ORCA_DISCOVER_S / APEX_ORCA_DISCOVER_POLL_S


class OrcaError(WaveError):
    """A call to Orca failed or answered something unreadable."""


class OrcaRefused(OrcaError):
    """Orca itself answered that the call failed (JSON whose `ok` is false: an `error` object, or the `result` of a
    `worker-start` or a follow-up that failed), or never came to know the worktree a call needs (`_discover`)."""


class OrcaDown(OrcaError):
    """Orca kept answering a transient fault for the whole of RETRY_S: the caller stops where it is (the run is fenced and resumes)."""


def transient(e):
    """Whether the OrcaError `e` says a fault that passes (Orca restarting, a connection that dropped, a CLI that timed out)."""
    text = str(e).lower()
    return any(t in text for t in TRANSIENT)


def retrying(attempt, retry=True):
    """`attempt()` again, with a pause that doubles, while it raises a transient OrcaError, for RETRY_S in all; past that OrcaDown naming the last answer. Any other
    OrcaError is raised at once. Only for a call that is safe to repeat. `retry` False makes one attempt (a run that is ending must not wait minutes on Orca)."""
    bound, pause = env_seconds("APEX_ORCA_RETRY_S", RETRY_S), env_seconds("APEX_ORCA_RETRY_POLL_S", RETRY_POLL_S)
    deadline = time.monotonic() + bound
    while True:
        try:
            return attempt()
        except OrcaDown:
            raise
        except OrcaError as e:
            if not retry or not transient(e):
                raise
            if time.monotonic() >= deadline:
                raise OrcaDown("Orca did not answer for %d s (last answer: %s)" % (bound, e))
            time.sleep(pause)
            pause = min(pause * 2, RETRY_POLL_MAX_S)


def answered_no(e):
    """Whether the OrcaError `e` is an answer that refused the call (JSON whose `ok` is false, and not a transient fault), as against a transport failure, a time-out, a
    CLI that died with no readable answer or an `outcome_unknown`, after which the call may have been done, or a failed start that left something open in the worktree."""
    return isinstance(e, OrcaRefused) and not transient(e) and UNKNOWN not in str(e) and LEFT not in str(e)


def left_open(e):
    """Whether the OrcaError `e` is the answer of a start that failed for sure and left something open in the worktree."""
    return isinstance(e, OrcaRefused) and LEFT in str(e) and UNKNOWN not in str(e)


def unknown_dispatch(e):
    """Whether the OrcaError `e` says Orca does not know the dispatch (or selector) asked about."""
    text = str(e).lower()
    return "not_found" in text or "not found" in text


def _env():
    return {k: v for k, v in os.environ.items() if k not in SESSION_VARS and k not in ("ORCA_TERMINAL_HANDLE", "APEX_WAVE_RUN_RESULT")}


def call(*args, timeout=120):
    # in a group of its own: a Ctrl-C in the run's terminal reaches every process of the run's group, and would end a `worker-start` before it names the worker it started
    own = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt" else {"start_new_session": True}
    try:
        return subprocess.run([sysutil.program("orca")] + list(args), capture_output=True, text=True, encoding="utf-8", errors="replace", env=_env(), timeout=timeout, **own)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise OrcaError("orca %s: %s" % (" ".join(args[:2]), e))


def _json(r, args):
    try:
        body = json.loads(r.stdout)
    except ValueError:
        body = None
    if r.returncode != 0 or not isinstance(body, dict) or body.get("ok") is not True:
        err = body.get("error") if isinstance(body, dict) else None
        if isinstance(err, dict) and isinstance(err.get("code"), str) and isinstance(err.get("message"), str):
            why = err["code"] + ": " + err["message"]
        else:  # an error object with a null or missing field must stay an OrcaError: a TypeError here skipped the rest of a release
            why = (r.stderr.strip() or r.stdout.strip())[:200]
        if UNKNOWN in r.stdout and UNKNOWN not in why:
            why += " (%s)" % UNKNOWN
        got = body.get("result") if isinstance(body, dict) else None
        if args[1] == "worker-start" and isinstance(got, dict) and got.get(LEFT):  # not a follow-up: its refusal starts the worker again in a new worktree
            why += " (%s: %s)" % (LEFT, json.dumps(got[LEFT])[:200])
        raise (OrcaRefused if isinstance(body, dict) and body.get("ok") is False else OrcaError)("orca %s failed (exit %d): %s" % (" ".join(args[:2]), r.returncode, why))
    return body.get("result") or {}


def result(*args):
    """The `result` of the JSON an `orca ... --json` call prints; OrcaError for any other answer."""
    return _json(call(*args, "--json"), args)


def _first(node, keys, prefix=""):
    if isinstance(node, dict):
        for k in keys:
            v = node.get(k)
            if isinstance(v, str) and v.startswith(prefix) and v:
                return v
        for v in node.values():
            found = _first(v, keys, prefix)
            if found:
                return found
    elif isinstance(node, list):
        for v in node:
            found = _first(v, keys, prefix)
            if found:
                return found
    return None


def ensure_repo(path):
    """`orca repo add --path <path>` unless Orca already lists it."""
    listed = result("repo", "list").get("repos") or []
    if any(isinstance(r, dict) and os.path.realpath(str(r.get("path"))) == os.path.realpath(path) for r in listed):
        return False
    result("repo", "add", "--path", path)
    return True


def own_terminal():
    """The handle of the live Orca PTY terminal this process runs in (`ORCA_TERMINAL_HANDLE`, ignoring non-PTY `structworker_*` and closed handles), or None."""
    handle = os.environ.get("ORCA_TERMINAL_HANDLE") or ""
    if not handle or handle.startswith("structworker_") or not terminal_alive(handle):
        return None
    return handle


def terminal_alive(handle):
    """Whether Orca still has the terminal live: `show` answers ok even for a closed handle, with `connected: false` / `exitCause`
    (Orca 1.4.285) or `orphaned: true` without `connected` (Orca 1.4.273); a background handle not adopted by a UI pane can report
    `orphaned: true` while its PTY is still live (`connected: true`, no `exitCause`)."""
    try:
        got = result("terminal", "show", "--terminal", handle)
    except OrcaError:
        return False
    term = got.get("terminal")
    if not isinstance(term, dict) or term.get("exitCause"):
        return False
    if "connected" in term:
        return term.get("connected") is True
    return term.get("orphaned") is not True


def terminal_state(handle):
    """What Orca says of the terminal, for a caller that must not take a doubt for an end (execute/relaunch.py): "alive"; "closed" when it says the
    terminal ended (`exitCause`, `terminal_not_found`); "detached" when it is not connected or orphaned with no exit cause (closed, or made in the
    background and not yet adopted by a pane); None when Orca did not answer (restarting, a CLI time-out)."""
    try:
        got = result("terminal", "show", "--terminal", handle)
    except OrcaError as e:
        return "closed" if "terminal_not_found" in str(e) else None
    term = got.get("terminal")
    if not isinstance(term, dict):
        return None
    if term.get("exitCause"):
        return "closed"
    if "connected" in term:
        return "alive" if term.get("connected") is True else "detached"
    return "detached" if term.get("orphaned") is True else "alive"


def terminal_close(handle):
    result("terminal", "close", "--terminal", handle)


def run_create(objective, sender):
    got = result("orchestration", "run-create", "--objective", objective, "--from", sender)
    run = _first(got, ("runId", "id"), "run_")
    if not run:
        raise OrcaError("orca run-create named no run: %s" % json.dumps(got)[:200])
    return run


def run_use(run, sender):
    """Bind `run` to the terminal `sender`, which coordinates it from then on, its unread mail included; safe to repeat."""
    retrying(lambda: result("orchestration", "run-use", "--id", run, "--from", sender))


def _not_found(e):
    return "selector_not_found" in str(e)


def _discover(attempt, never):
    """`attempt()` until Orca knows the worktree it names: a `selector_not_found` is retried for DISCOVER_S (every DISCOVER_POLL_S), any other OrcaError is raised,
    and past the bound the OrcaRefused says `never` and the last answer."""
    bound, poll = env_seconds("APEX_ORCA_DISCOVER_S", DISCOVER_S), env_seconds("APEX_ORCA_DISCOVER_POLL_S", DISCOVER_POLL_S)
    deadline = time.monotonic() + bound
    while True:
        try:
            return attempt()
        except OrcaError as e:
            if not _not_found(e):
                raise
            if time.monotonic() >= deadline:
                raise OrcaRefused("%s in %d s (last answer: %s)" % (never, bound, e))
            time.sleep(poll)


def terminal_create(path, title, command=None):
    """A terminal in the worktree `path`, titled `title`, and its handle: the sender `run-create` needs, as the session variables that would have
    named one are stripped (Orca 1.4.273: `no_active_sender_terminal`). It is created in the background, not focused. A worktree made with git is not known to Orca
    at once, so a `selector_not_found` is retried as `start` does. `command` is typed into its shell (PowerShell on Windows), which Orca starts in `path`
    with ORCA_TERMINAL_HANDLE set (execute/relaunch.py)."""
    args = ("terminal", "create", "--worktree", "path:" + path, "--title", title)
    if command is not None:
        args += ("--command", command) + (("--shell", "powershell.exe") if os.name == "nt" else ())
    got = _discover(lambda: result(*args), "orca never discovered the worktree %s" % path)
    handle = _first(got, ("handle",))
    if not handle:
        raise OrcaError("orca terminal create named no handle: %s" % json.dumps(got)[:200])
    return handle


def start(run, spec_file, model, worktree, sender, title=None, agent="claude"):
    """`worker-start` in `worktree`, once Orca knows it: Orca discovers a worktree made with git only after a while (`selector_not_found` until then),
    so ask `worktree show` and retry a `selector_not_found` of `worker-start` for DISCOVER_S; past that, OrcaError naming the worktree (a refusal: nothing was started)."""
    args = ("orchestration", "worker-start", "--spec-file", spec_file, "--run", run, "--agent", agent, "--model", model,
            "--worktree", "path:" + worktree, "--from", sender) + (("--task-title", title) if title else ())

    def attempt():
        result("worktree", "show", "--worktree", "path:" + worktree)
        return result(*args)
    got = _discover(attempt, "orca never discovered the worktree %s" % worktree)
    dispatch = _first(got, ("dispatchId",))
    if not dispatch:
        raise OrcaError("orca worker-start named no dispatch: %s" % json.dumps(got)[:200])
    return dispatch


def show(dispatch, retry=True):
    return retrying(lambda: result("orchestration", "worker-show", "--dispatch", dispatch), retry)


def worker_in(run, worktree):
    """The dispatch of the newest worker the Orca run `run` has in `worktree`, or None when it has none there. OrcaError when the list cannot prove that: a row that
    does not say its worktree (it has one only with `--full`), or a list that goes on past its page."""
    got = retrying(lambda: result("orchestration", "worker-list", "--run", run, "--full"))
    rows = got.get("workers")
    if not isinstance(rows, list) or got.get("nextCursor"):
        raise OrcaError("orca worker-list %s" % ("has more than one page" if isinstance(rows, list) else "named no workers"))
    want, found = os.path.normcase(os.path.realpath(worktree)), None
    for row in rows:  # newest first
        try:
            dispatch, wid = row["dispatchId"], row["resource"]["worktreeId"] if row.get("resource") else row["projection"]["workspace"]["id"]
            path = wid.split("::", 1)[1]  # `<repo-id>::<path>`
        except (AttributeError, IndexError, KeyError, TypeError):
            dispatch = path = None
        if not dispatch or not path:
            raise OrcaError("orca worker-list has a worker that does not say its worktree: %s" % json.dumps(row)[:200])
        if found is None and os.path.normcase(os.path.realpath(path)) == want:
            found = dispatch
    return found


def _messages(node):
    """The messages (dicts with a string `id` and `type`) of an answer, wherever Orca nests them; malformed entries in a list are skipped."""
    if isinstance(node, list):
        found = [x for x in node if isinstance(x, dict) and isinstance(x.get("id"), str) and isinstance(x.get("type"), str)]
        if found:
            return found
    for v in (node.values() if isinstance(node, dict) else node if isinstance(node, list) else ()):
        found = _messages(v)
        if found:
            return found
    return []


def peek_questions(term, run):
    """The unread `question` and `escalation` mail of the run's inbox, as Orca lists it (`--peek` marks nothing read, so a worker's routine
    `worker_done` mail stays unread beside it: Orca 1.4.273, live probe; `--peek` and `--all` cannot be combined)."""
    return _messages(retrying(lambda: result("orchestration", "check", "--terminal", term, "--run", run, "--peek", "--types", "question,escalation")))


def peek_answers(term, run):
    """The unread `status` mail of the run's inbox, whole (`--full`: the concise view cuts a body and drops `thread_id`): the orchestrator's replies are among them."""
    return _messages(retrying(lambda: result("orchestration", "check", "--terminal", term, "--run", run, "--peek", "--types", "status", "--full")))


def send_status(term, to, subject, body_file, retry=True):
    """One `status` message from the run's terminal to `to` (an `orca_session_id:<uuid>` chat): it wakes that chat. An `escalation` from the run's
    terminal is refused (`sender_not_assignee`), a status is not. The message's id, or None when Orca named none."""
    got = retrying(lambda: result("orchestration", "send", "--from", term, "--to", to, "--type", "status", "--subject", subject, "--body-file", body_file), retry)
    return _first(got, ("messageId", "id"), "msg_")  # message ids start `msg_`, as seen in the live probes recorded in DTC-416


def reply(term, msg_id, body_file, request):
    """The run's reply, from its terminal, to the message `msg_id` (a worker's question): Orca delivers it to that worker, which wakes. `request` is a stable id
    (`--retry-request`): a call asked again, after a transient fault or a cut run, replays the first one's result instead of delivering twice, so it is retried as a poll call is."""
    retrying(lambda: result("orchestration", "reply", "--from", term, "--id", msg_id, "--body-file", body_file, "--retry-request", request))


def note(term, dispatch, subject, body):
    """One follow-up message from the run's terminal to the worker of `dispatch` (it reads it in its own session, as an answer of the orchestrator is read)."""
    result("orchestration", "send", "--from", term, "--to", "dispatch:%s" % dispatch, "--subject", subject, "--body", body)


def last_text(dispatch):
    """The last text the worker's assistant wrote, from its transcript (every page of it); None when there is none.
    When a later assistant turn adds closing prose after `worker_done`, the last line matching a worker reply grammar wins."""
    messages, cursor = [], None
    for _ in range(50):
        try:
            got = retrying(lambda: result("orchestration", "worker-read", "--dispatch", dispatch, "--source", "transcript", "--limit", "200",
                                          *(["--cursor", cursor] if cursor else [])))
        except OrcaError as e:
            if not cursor or "source_changed" not in str(e):
                raise
            messages, cursor = [], None  # the cursor and the pages read belong to the old source
            continue
        tr = got.get("transcript") or {}
        batch = tr.get("messages") or []
        messages += batch
        nxt = _first(got, ("nextCursor", "cursor"))
        if not batch or tr.get("limited") is False or not nxt or nxt == cursor:
            break
        cursor = nxt
    fallback = None
    for m in reversed(messages):
        if isinstance(m, dict) and m.get("role") == "assistant":
            texts = [b.get("text") for b in m.get("blocks") or [] if isinstance(b, dict) and b.get("type") == "text" and isinstance(b.get("text"), str)]
            for text in reversed(texts):
                lines = [x.strip() for x in text.strip().splitlines() if x.strip()]
                if not lines:
                    continue
                if fallback is None:
                    fallback = text
                for line in reversed(lines):
                    if REPLY_LINE.match(line):
                        return line
    return fallback


def stop(dispatch, retry=True):
    retrying(lambda: result("orchestration", "worker-stop", "--dispatch", dispatch), retry)


def release(dispatch, state, retry=True):
    """Release a dispatch, stopping it first unless `state` (what Orca last said) is settled."""
    if state not in SETTLED:
        stop(dispatch, retry)
    retrying(lambda: result("orchestration", "worker-release", "--dispatch", dispatch), retry)


def follow_up(term, dispatch, subject, body_file):
    """A follow-up message to the worker of `dispatch`, even one already released: Orca reopens it in the same session with its memory, in the same worktree,
    under a NEW dispatch id (`delivery: reopened`; a settled worker not yet released answers `delivery: follow_up`, also a new dispatch id, same session: both live), or, when the conversation cannot be reopened,
    under a new session there (`delivery: started_fresh`). That id, or OrcaError when Orca did not reopen it (the worker is gone). Not repeated: a lost
    answer may have been a delivery."""
    got = result("orchestration", "send", "--from", term, "--to", "dispatch:" + dispatch, "--subject", subject, "--body-file", body_file)
    new = _first(got, ("dispatchId",))
    if _first(got, ("delivery",)) not in ("reopened", "follow_up", "started_fresh") or not new or new == dispatch:
        raise OrcaError("orca send to dispatch:%s did not take the follow-up: %s" % (dispatch, json.dumps(got)[:200]))
    return new


def agent_body(role):
    """The text of `agents/<role>.md` without its front matter: a worker is started with no agent type, so its spec is the agent."""
    path = os.path.join(PLUGIN, "agents", role + ".md")
    try:
        with open(path, encoding="utf-8") as f:
            text = f.read()
    except OSError as e:
        raise WaveError("no agent file for the role %s (%s)" % (role, e))
    if text.startswith("---\n"):
        end = text.find("\n---\n", 4)
        text = text[end + 5:] if end >= 0 else text
    return text.strip()


def worktree_create(repo, name, base, comment, branch=None, parent=None):
    """`worktree create` of `repo` at `base`, named `name` (Orca answers `-2` for a taken name, on the folder and on the branch): the row Orca answers
    with (id, path, branch, head). `parent` is the path of the worktree it is a child of, None for a top-level row. Setup is skipped: apex prepares the worktree."""
    args = ["worktree", "create", "--repo", "path:" + repo, "--name", name, "--base-branch", base, "--setup", "skip", "--comment", comment]
    args += ["--branch", branch] if branch else []
    args += ["--parent-worktree", "path:" + parent] if parent else ["--no-parent"]
    got = result(*args)
    row = got.get("worktree")
    if not isinstance(row, dict) or not all(isinstance(row.get(k), str) and row[k] for k in ("id", "path")):
        raise OrcaError("orca worktree create named no worktree: %s" % json.dumps(got)[:200])
    return row


def worktree_rm(wid):
    """`worktree rm` by id with its branch, never `--force`: Orca refuses a dirty worktree or a live session, and that refusal stands."""
    result("worktree", "rm", "--worktree", "id:" + wid, "--delete-branch")


def worktree_list():
    return retrying(lambda: result("worktree", "list")).get("worktrees") or []


def make_worktree(main, path, sha, branch=None):
    """A worktree of `main` at `sha` under `path`: on a new `branch` (an executor writes commits), detached otherwise."""
    args = ["worktree", "add", "-q", "-b", branch, path, sha] if branch else ["worktree", "add", "-q", "--detach", path, sha]
    r = git(main, *args)
    if r.returncode:
        raise WaveError("git worktree add %s failed: %s" % (path, r.stderr.strip()))


def _object(path, field):
    """The object `field` of the settings file at `path`; {} when it cannot be read."""
    try:
        with open(path, encoding="utf-8") as f:
            got = json.load(f).get(field)
    except (OSError, ValueError, AttributeError):
        return {}
    return got if isinstance(got, dict) else {}


def _lean(settings, worktree):
    """A review role's settings: every plugin off but REVIEW_PLUGINS (the user's and the project's too, which the local file overrides), no MCP server from any source,
    and every global skill off (each non-dot folder holding a SKILL.md in the user skills folder, and the keys already in `skillOverrides`; a plugin's skills follow their plugin)."""
    home = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(os.path.expanduser("~"), ".claude")
    obj = lambda k: settings.get(k) if isinstance(settings.get(k), dict) else {}  # noqa: E731
    plugins = dict(_object(os.path.join(home, "settings.json"), "enabledPlugins"))  # layered as Claude Code does: user, then project, then the local file
    plugins.update(_object(os.path.join(worktree, ".claude", "settings.json"), "enabledPlugins"))
    plugins.update(obj("enabledPlugins"))
    settings["enabledPlugins"] = {k: (v if k in REVIEW_PLUGINS else False) for k, v in plugins.items()}
    settings["allowedMcpServers"] = []
    skills = os.path.join(home, "skills")
    names = list(obj("skillOverrides")) + sorted(n for n in (os.listdir(skills) if os.path.isdir(skills) else [])
                                                 if not n.startswith(".") and os.path.isfile(os.path.join(skills, n, "SKILL.md")))  # as plasma/skills.py skill_dirs
    settings["skillOverrides"] = {n: "off" for n in names}


def prepare_worker(main, worktree, role, run, unit):
    """The settings copy, the marker and the exclude line a worker's worktree holds before its session starts. Every role starts without the bundled
    skills and UNUSED_TOOLS (a bare tool name in `permissions.deny` takes it out of the context), the project's own deny rules kept. A review role (REVIEW_ROLES) gets a leaner
    copy (`_lean`); an executor keeps the MCP servers, plugins and skills a task can need."""
    src = os.path.join(main, *SETTINGS.split("/"))
    try:
        with open(src, encoding="utf-8") as f:
            settings = json.load(f)
    except FileNotFoundError:
        settings = {}
    except (OSError, ValueError) as e:
        raise WaveError("%s cannot be read as settings (%s): a worker's settings are a copy of it" % (src, e))
    if not isinstance(settings, dict) or not isinstance(settings.get("env", {}), dict):
        raise WaveError("%s: `env` is not an object, so the 5-minute cache switch cannot be merged into it" % src)
    env = settings.setdefault("env", {})
    env["FORCE_PROMPT_CACHING_5M"] = "1"
    rules = settings.setdefault("permissions", {})
    deny = rules.setdefault("deny", []) if isinstance(rules, dict) else None
    if not isinstance(deny, list):
        raise WaveError("%s: `permissions` is not an object with a list `deny`, so the tools a worker does without cannot be added to it" % src)
    deny += [t for t in UNUSED_TOOLS if t not in deny]
    settings["disableBundledSkills"] = True
    if role in REVIEW_ROLES:
        _lean(settings, worktree)
    dest = os.path.join(worktree, *SETTINGS.split("/"))
    where = os.path.realpath(dest)
    if where != os.path.join(os.path.realpath(worktree), *SETTINGS.split("/")):
        raise WaveError("%s NOT written: it resolves to %s" % (dest, where))
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    gitdir, common = (out(worktree, "rev-parse", "--path-format=absolute", x) for x in ("--absolute-git-dir", "--git-common-dir"))
    if not gitdir or not common:
        raise WaveError("%s is not a worktree" % worktree)
    try:
        # Private from its creation (0600; a user-only ACL on Windows): the copy holds the project's `env`. The temp file is renamed onto
        # the destination, so a link planted there after the realpath check above is replaced, never written through; a same-UID
        # process replacing a parent directory between the two is out of scope (it can read the source already).
        sysutil.write_private(dest, json.dumps(settings, indent=1) + "\n")
        with open(os.path.join(gitdir, MARKER), "w", encoding="utf-8", newline="\n") as f:
            json.dump({"role": role, "run": run, "unit": unit}, f)
        exclude = os.path.join(common, "info", "exclude")
        os.makedirs(os.path.dirname(exclude), exist_ok=True)
        if os.path.exists(exclude):
            with open(exclude, encoding="utf-8", errors="replace") as f:
                have = f.read()
        else:
            have = ""
        if SETTINGS not in have.splitlines():
            with open(exclude, "a", encoding="utf-8", newline="\n") as f:
                f.write(("" if not have or have.endswith("\n") else "\n") + SETTINGS + "\n")
    except OSError as e:
        raise WaveError("cannot prepare the worktree %s: %s" % (worktree, e))
