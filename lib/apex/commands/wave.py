"""Prepare a part, run it, check an executor's base, and join, fix and clean up its waves:
apex wave [new|run|close|cost|list|merge|fix|remove|setup] ..., `apex base`, `apex scratch new`. `apex wave` alone is the summary.
The steps keep their old names inside: in the run's files (`<n>-<step>.json`), in the `step` of a call, in this file's functions.

`wave new --part-dir D --branch W [--fix F] [--from gate|close]` validates the part `D` from the integration checkout (the current folder, on branch `W`) and prints
the `args` of `execute` as one JSON object (execute/prepare.py says what it checks and what it leaves out). Exit 0, 1 when
the base fails its own checks (a needs-owner JSON line on stdout, `rounds <used>/<cap>` on stderr, no round spent), 77 when a
base check ran out of time and none is red (`NOT RUN: ...` on stderr, nothing on stdout, no round spent: the machine was too slow,
the base is not red; run it again), 2 for anything that must stop the run before it starts, with the reason on stderr and nothing
written. A base that ran green is recorded as an `evidence` row of the part, and a second `wave new` on the same base and checks
reuses it. `--from gate` is the way back
into the checks once every task is on the phase branch (the tree's n_C7F loops to n_C7): execute/prepare.py says what it changes.
`--from close` prints the arguments the close builds for its own review, for a driver that runs it itself (execute/close.py `new_args`).

`wave run` takes the flags of `wave new` (or `--resume R`) and `--orchestrator orca_session_id:<uuid>` (the chat that started it: the run sends it each worker's question
and escalation, a stall notice and one line at the end, and the chat answers a worker with a reply to the run's message, `orca orchestration reply --id <its id> --body-file -`,
which the run gives to the worker; saved with the run, accepted again
on `--resume` to refresh it; execute/run.py says how), prepares the part in process, exits as `wave new` does (1, 77, 2) before it
starts anyone, then drives the part to its end with every agent an Orca worker (execute/run.py says how, execute/orca.py is the one module that
talks to Orca) and prints one line, `run <R> <done|failed|needs-owner>: <why>`, exit 0, 1 and 3 for the three; it exits 2 when a live run already
holds the branch (naming it and `--resume`). `wave list` prints one line per run (id, part,
branch, state, pid, whether an active one lives, open workers of the total, last step, the command that resumes a cut one); `wave list --json` prints `{"runs": [...]}` with the planned waves, the workers
and the last progress lines of each (the Orca sidebar's reader takes from it which runs live); `--phase D` keeps the runs of the phase folder `D` and its parts; `wave list --open` prints one line per run an update must wait for (run.open_runs).

`apex base <sha> [--worktree P]` is step 0 of every agent that writes: exit 0 when the current folder is a linked worktree
(the one at `P`, when given) whose HEAD is `<sha>`, 42 when it is not (`wrong base: HEAD <x>, expected <sha>` or `not a linked
worktree: <path>` on stderr), 2 for a usage error. `<sha>` is 7 to 40 hex digits. With the base right it then runs the project's
`worktree_setup` (below), so that the agent's own checks find the dependencies: exit 43 when that fails, with `worktree setup
failed: <command> (exit N, log PATH)` on stderr, which is the reason the agent reports, and in `.apex-agent/worktree-setup-failed.json`
of the worktree, which the workflow reads to end the job; nothing configured prints nothing. It reads
that one field of the configuration (`config.setup_commands`) and no other value: a project that never set it behaves as before,
and a configuration file that cannot be read is 43 too, naming the file (it cannot say whether a setup is owed).

`wave setup [--force]` runs `project.worktree_setup` in the current linked worktree (execute/worktree_setup.py says how, and what it
refuses): exit 0 with a line on stdout saying how many commands ran, that it was already done, or that none is configured; 1 when a
command failed, ran past its limit or left files git does not ignore (the reason on stderr); 2 in the main checkout, outside a
repository, for a configuration it cannot read and for a usage error. `wave new` calls it in the phase worktree before the base runs,
and `wave merge` after the merges and before its checks (a merged lockfile needs the
dependencies again; a failure is exit 1 and `setup` in the JSON).

`apex scratch new <run> <unit>` makes the folder an agent writes its report and its TMPDIR in, inside its own worktree and ignored by git, and
prints its path (execute/base.py says why it is not under `.git`): exit 0, 2 for a usage error or outside a repository.

The rest is 3.4 U3 (execute/integrate.py and execute/cleanup.py say what each does); each prints its result as one JSON
object on stdout and also writes it, with the exit code and its arguments, to `<apex folder>/runs/<run>/<n>-<step>.json`
(`n` counts the run's files; `wave new` and `base` write none, and neither does a call that stops on a usage error or on
something that must stop it before it starts, exit 2 with a reason on stderr):
  wave merge --part-dir D --run R (--branches B... | --final) [--findings IDS] [--final]
      with no branch (only with --final) nothing is merged and the gate runs on the head as it is;
      exit 0 merged and green, 1 a conflict or a red check, 2 refused (a live agent holds a branch, a commit carries two findings or
      no finding has one, the checkout is dirty, a usage error)
  wave merge --part-dir D --run R --update
      merges only the default branch, when the phase branch is behind it (the run does this once before the work, so a conflict shows first);
      a branch that is not behind, or an unknown default branch, is exit 0 with nothing merged
  wave fix --part-dir D --why TEXT [--run R] [--mechanical]     (a file in the run only with --run)
      exit 0 the failure may be fixed (a round spent), 1 the
      rounds are spent and nothing was spent now, 2 usage
  wave remove --run R     exit 0. It takes the worktrees the run's files record, by path and branch (`wave run` made them or `wave merge` left them),
      and works in the checkout the run's `state.json` names (`args.checkout`: a nested repo's phase worktree), else the current folder
  wave report --part-dir D --run R --unit U --line "<last line of the reply>"
      exit 0 with `next` merge|relaunch|retry|owner|stop (execute/report.py says what each means and what it reads); a miss is
      counted from the run's own files, so each call is recorded; 2 a usage error, an unreadable plan or configuration
  wave review --part-dir D --run R --from A --to B [--security]
      exit 0 with `next` launch: the briefs of the pass's reviewer, and of the security reviewer when `--security`, the post-mortem or a
      critical parcel (a protected path makes it one) asks for it (execute/review.py); 2 a ref that is no commit, an unreadable plan, a usage error
  wave findings --run R (--report "<last line of a reviewer's reply>"... | --verdicts "<last line of the verifier's reply>")
      exit 0 with `next` relaunch|stop|verify|fix|owner|done (execute/review.py says what each means): the findings numbered by the pass, the
      verifier above three items or on a high parcel, the verdicts routed; the part is the one the run's `wave review` named; 2 a call with no pass to read
  wave --part-dir D --facts  what the part left, in one short fixed shape (execute/facts.py says which lines, and which run gives the exit code)
  wave --run R [--part-dir D] [--json]  exit 0 gate pass, 1 fail, 2 none; the part comes from the run's files unless given. A run
      passes only when its own last `wave merge --final` was green (`why` says when it was not): the evidence
      row is the part's, so another run's green gate on the same head is not this run's
"""
import functools
import json
import os
import re
import sys

from apex import config, plan, plan_step, routes, state, sysutil, textopts
from apex.core import rounds
from apex.execute import base, cleanup, close, cost, facts, integrate, prepare as prep, relaunch, report, review, run as run_mod, worktree_setup

PREPARE_USAGE = "usage: apex wave new --part-dir D --branch W [--fix F] [--from gate|close]\n"
RUN_USAGE = ("usage: apex wave run --part-dir D --branch W [--fix F] "
             "[--from gate] [--orchestrator orca_session_id:<uuid>]   |   apex wave run --resume R [--orchestrator orca_session_id:<uuid>]\n")
LIST_USAGE = "usage: apex wave list [--json] [--phase D]   |   apex wave list --open\n"
CLOSE_USAGE = "usage: apex wave close --phase D [--pr N] [--reuse] [--no-arm] [--orchestrator orca_session_id:<uuid>]\n"
COST_USAGE = "usage: apex wave cost --phase D [--json]\n"
CHECK_USAGE = "usage: apex base <sha> [--worktree P]   (sha: 7 to 40 hex digits)\n"
SETUP_USAGE = "usage: apex wave setup [--force]\n"
SCRATCH_USAGE = "usage: apex scratch new <run> <unit>   (each one folder name: letters, digits, `.`, `_`, `-`)\n"
USAGES = {
    "integrate": "usage: apex wave merge --part-dir D --run R (--branches B... | --final | --update) [--findings IDS] [--final]\n",
    "fix-round": "usage: apex wave fix --part-dir D (--why TEXT | --why-file PATH|-) [--run R] [--mechanical]\n",
    "cleanup": "usage: apex wave remove --run R\n",
    "summary": "usage: apex wave --run R [--part-dir D] [--json]   |   apex wave --part-dir D --facts\n",
    "report": "usage: apex wave report --part-dir D --run R --unit U --line \"<last line of the reply>\"\n",
    "review": "usage: apex wave review --part-dir D --run R --from A --to B [--security]\n",
    "findings": "usage: apex wave findings --run R (--report \"<last line of a reviewer's reply>\"... | --verdicts \"<last line of the verifier's reply>\")\n",
}
_RUN_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*\Z")
_ORCHESTRATOR = re.compile(r"orca_session_id:[0-9A-Za-z][0-9A-Za-z-]*\Z")


def _parse(argv, flags, valued, many=()):
    """({name: value or True}, [positionals]) or None for an option nobody knows or a valued one with no value. An option of
    `many` takes every word up to the next option (a list)."""
    got, pos, i = {}, [], 0
    while i < len(argv):
        a = argv[i]
        if a in many:
            j = i + 1
            while j < len(argv) and not argv[j].startswith("-"):
                j += 1
            if j == i + 1:
                return None
            got[a] = argv[i + 1:j]
            i = j
            continue
        if a in valued:
            if i + 1 >= len(argv):
                return None
            got[a] = argv[i + 1]
            i += 2
            continue
        if a in flags:
            got[a] = True
        elif a.startswith("-"):
            return None
        else:
            pos.append(a)
        i += 1
    return got, pos


def _tell(stream, line):
    """`line` as it is on `stream`, at once. A closed terminal is ignored: the run or the close goes on, and the waiting process (execute/relaunch.py) still gets its code and
    line. One write, so that relaunch's copy of the stream keeps the end of the line too."""
    try:
        stream.write(line + "\n")
        stream.flush()
    except OSError:
        pass


def prepared(got, say):
    """(exit code, args) for the flags of `wave new`: the args of the part, or the code `wave new` exits with and nothing else (the
    reason is on stderr, a red base's JSON on stdout)."""
    try:
        args = prep.prepare(".", got["--part-dir"], got["--branch"], got.get("--fix"), got.get("--from"), say=say)
    except prep.RedBase as e:
        print(json.dumps(e.status))
        sys.stderr.write("apex wave new: %s\n%s\nrounds %s\n" % (e, e.shown, e.status["rounds"]))
        return 1, None
    except prep.NotRun as e:
        sys.stderr.write("apex wave new: %s\n" % e)
        return 77, None
    except (base.WaveError, config.ConfigError, state.StateError, plan.PlanError, plan_step.CannotRun) as e:
        sys.stderr.write("apex wave new: %s\n" % e)
        return 2, None
    return 0, args


def do_prepare(argv):
    parsed = _parse(argv, (), ("--part-dir", "--branch", "--fix", "--from"))
    if parsed is None or parsed[1] or any(k not in parsed[0] for k in ("--part-dir", "--branch")):
        sys.stderr.write(PREPARE_USAGE)
        return 2

    def say(line):
        sys.stderr.write("apex wave new: %s\n" % line)
    got = parsed[0]
    if got.get("--from") == "close":  # the close's review, for a driver that runs it itself; `wave run` takes no such start
        if "--fix" in got:
            sys.stderr.write(PREPARE_USAGE)
            return 2
        try:
            args = close.new_args(".", got["--part-dir"], got["--branch"])
        except (base.WaveError, config.ConfigError, state.StateError) as e:
            say(e)
            return 2
    else:
        code, args = prepared(got, say)
        if code:
            return code
    print(json.dumps(args))
    return 0


def _say_cut(top, part_dir):
    """One line that names the newest run of the part that was cut and can be resumed, unless a later one ended done or is live: the new run starts all the same."""
    cut = None
    for st in run_mod.all_states(top):
        if facts._same(st.get("part_dir"), part_dir):
            if st.get("state") == "done" or run_mod.running(top, st):
                cut = None
            elif run_mod.resumable(st):
                cut = st
    if cut:
        run_mod.progress("run %s of this part was cut on branch %s: `apex wave run --resume %s` resumes it there" % (cut["run"], cut.get("branch"), cut["run"]))


@relaunch.reporting
def do_run(argv):
    """`wave run`: the flags of `wave new`, or `--resume R`. Exit 0 a run that ended done, 1 failed, 3 needs-owner (its line on stdout);
    before any worker: what `wave new` exits with (1 a red base, 77 a base check out of time, 2 a refusal), and 2 for a live run on the branch."""
    parsed = _parse(argv, (), ("--part-dir", "--branch", "--fix", "--from", "--resume", "--orchestrator"))
    if parsed is None or parsed[1] or ("--resume" not in parsed[0] and any(k not in parsed[0] for k in ("--part-dir", "--branch"))):
        sys.stderr.write(RUN_USAGE)
        return 2
    got = parsed[0]
    orch = got.get("--orchestrator")
    if orch is not None and not _ORCHESTRATOR.match(orch):
        sys.stderr.write("apex wave run: --orchestrator takes orca_session_id:<uuid> (the address of the chat that starts the run), not %r\n" % orch)
        return 2
    lock = None
    try:
        top = base.require_top(os.getcwd())
        if "--resume" not in got:
            _say_cut(top, got["--part-dir"])
        if relaunch.wanted(orch, top, got):  # the run moves into an Orca terminal of its own, where the owner watches it (execute/relaunch.py)
            return relaunch.run_in_terminal(top, argv, got)
        def resumed():
            st = run_mod.load_state(top, got["--resume"]) if _RUN_NAME.match(got["--resume"]) else None
            if st is None:
                raise base.WaveError("--resume %s: no such run (`apex wave list`)" % got["--resume"])
            if not run_mod.resumable(st):
                raise base.WaveError("run %s ended %s: there is nothing to resume" % (st["run"], st.get("state")))
            return st
        saved = None
        if "--resume" in got:
            saved = resumed()
            prep.need_orca()
        branch = saved["branch"] if saved else got["--branch"]
        if saved:  # `prepare` refuses a checkout that is not on the branch for a new run; a resumed run merges into whatever is checked out
            on = base.out(top, "symbolic-ref", "--short", "-q", "HEAD")
            if on != branch:
                raise base.WaveError("run %s works on %s and the checkout %s is on %s: check %s out first" % (saved["run"], branch, top, on or "no branch (detached HEAD)", branch))
            # two repos of one phase share the branch name, and the run's job heads are commits of its own repo only
            own, here = (os.path.realpath(config.repo_checkout(p)) for p in (saved["args"]["checkout"], top))
            if own != here:
                raise base.WaveError("run %s works in the repository %s and the checkout %s is a worktree of %s: resume it from a worktree of %s" % (saved["run"], own, top, here, own))
        try:
            lock = run_mod.lock_branch(top, branch)  # held while the run is driven: the branch lock decides liveness, so a stale state with a reused pid never blocks
        except base.WaveError:
            live = run_mod.holder(top, branch)
            if live:
                raise base.WaveError("run %s is already running on %s (pid %s): wait for it, or start again with `apex wave run --resume %s` once it ended"
                                     % (live["run"], branch, live.get("pid"), live["run"]))
            raise
        if saved:
            saved = resumed()  # read again under the lock: a `wave remove` may have ended the run since
            args, flags = saved["args"], saved["flags"]
            if orch:  # a resumed run goes on to the address given now: the session that started it may be another chat
                flags["orchestrator"] = orch
        else:
            code, args = prepared(got, lambda line: sys.stderr.write("apex wave new: %s\n" % line))
            if code:
                return code
            if not args.get("from"):
                run_mod.progress("base check passed at %s" % args["base"][:8])
            flags = {"orchestrator": orch}
        status, line, kept = run_mod.drive(args, top, flags, saved)
    except (base.WaveError, config.ConfigError, state.StateError) as e:
        _tell(sys.stderr, "apex wave run: %s" % e)
        return 2
    finally:
        if lock:
            lock.close()
    for k in kept:
        _tell(sys.stderr, "apex wave run: kept %s: %s" % (k["worktree"], k["why"]))
    _tell(sys.stdout, line)  # as it is: `progress` would collapse its spaces
    return {"done": 0, "failed": 1, "needs-owner": 3}[status]


@functools.partial(relaunch.reporting, verb="close")
def do_close(argv):
    """`wave close`: the close of a phase (execute/close.py says what it does). Exit 0 done, 1 the record does not pass or the closing review failed, 2 a usage error or a
    refusal, 3 needs-owner (the closing review found something to fix). Prints the `Parcel:` line first, then one line per step, the cost block, and with
    `--orchestrator` (the closing run steers that chat; started outside an Orca terminal it moves into one, as `wave run` does) last the line
    `close <phase> <done|failed|needs-owner>: <the step lines joined by "; ">`, which the chat reads. A live run on the checkout's branch is exit 2 at once."""
    parsed = _parse(argv, ("--reuse", "--no-arm"), ("--phase", "--pr", "--orchestrator"))
    if parsed is None or parsed[1] or "--phase" not in parsed[0] or ("--pr" in parsed[0] and not re.fullmatch(r"[1-9][0-9]*", parsed[0]["--pr"], re.ASCII)):
        sys.stderr.write(CLOSE_USAGE)
        return 2
    got = parsed[0]
    orch = got.get("--orchestrator")
    if orch is not None and not _ORCHESTRATOR.match(orch):
        sys.stderr.write("apex wave close: --orchestrator takes orca_session_id:<uuid> (the address of the chat that starts the close), not %r\n" % orch)
        return 2
    lines = []

    def say(line):
        _tell(sys.stderr, "apex wave close: %s" % line)

    def emit(line):
        lines.append(line)
        _tell(sys.stdout, line)
    try:
        if orch:
            top = base.require_top(os.getcwd())
            branch = base.out(top, "symbolic-ref", "--short", "-q", "HEAD")
            live = run_mod.holder(top, branch) if branch else None
            if live:
                raise base.WaveError("run %s is already running on %s (pid %s): wait for it, or resume it with `apex wave run --resume %s`, then run `apex wave close` again"
                                     % (live["run"], branch, live.get("pid"), live["run"]))
            if relaunch.wanted(orch, top, {}):
                return relaunch.run_in_terminal(top, argv, got, "close", branch)
        code = close.close(os.getcwd(), got["--phase"], got.get("--pr"), say, emit, orch, "--reuse" in got, "--no-arm" in got)
    except (base.WaveError, config.ConfigError, state.StateError) as e:
        _tell(sys.stderr, "apex wave close: %s" % e)
        return 2
    if code in (0, 1, 3):
        _close_cost(got["--phase"])
        if orch:
            _tell(sys.stdout, close.last_line(got["--phase"], code, lines))
    return code


def _phase_cost(phase_dir):
    top = base.require_top(os.getcwd())
    phase = plan_step.resolve(phase_dir)
    return phase, cost.phase_cost(run_mod.runs_folder(top), state.sessions_dir(top), phase, os.path.relpath(phase, str(state.plan_root(phase).parent)),
                                  env_sid=os.environ.get("CLAUDE_CODE_SESSION_ID") or None)


def _close_cost(phase_dir):
    """The cost block after a close's own lines, saved to research/cost.json. The reader never changes the close's exit code: any failure is one NOT RUN line."""
    if rounds.asked_from(phase_dir) is None:  # the cost is read per plan folder of the project: there is none to read for this one
        return
    try:
        phase, c = _phase_cost(phase_dir)
        lines = cost.block(c)
        path = os.path.join(phase, "research", "cost.json")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            json.dump(c, f, indent=2, sort_keys=True)
            f.write("\n")
    except Exception as e:  # noqa: BLE001
        _tell(sys.stderr, "apex wave close: cost: %s" % e)
        lines = ["cost: %s (the reader failed: %s)" % (cost.NOT_ARMED, (str(e).splitlines() or [type(e).__name__])[0])]
    for line in lines:
        _tell(sys.stdout, line)


def do_cost(argv):
    """`wave cost --phase D [--json]`: the cost block of a phase, printed and never saved. Exit 0, 2 with no run of D or a usage error, 77 when no Claude token could be read."""
    parsed = _parse(argv, ("--json",), ("--phase",))
    if parsed is None or parsed[1] or "--phase" not in parsed[0]:
        sys.stderr.write(COST_USAGE)
        return 2
    try:
        _, c = _phase_cost(parsed[0]["--phase"])
    except (base.WaveError, config.ConfigError, state.StateError, plan_step.CannotRun) as e:
        sys.stderr.write("apex wave cost: %s\n" % e)
        return 2
    if not c["workers"]["runs"]:
        sys.stderr.write("apex wave cost: no run of %s\n" % parsed[0]["--phase"])
        return 2
    if "--json" in parsed[0]:
        print(json.dumps(c, indent=2, sort_keys=True))
    else:
        print("\n".join(cost.block(c)))
    return 0 if c["readable"] else 77


def do_list(argv):
    parsed = _parse(argv, ("--json", "--open"), ("--phase",))
    if parsed is None or parsed[1] or ("--open" in parsed[0] and len(argv) > 1):
        sys.stderr.write(LIST_USAGE)
        return 2
    got = parsed[0]
    try:
        if "--open" in got:
            rows = run_mod.open_runs(os.getcwd())
        else:
            top = base.require_top(os.getcwd())
            phase = plan_step.resolve(got["--phase"]) if "--phase" in got else None
            rows = (run_mod.listing_json if "--json" in got else run_mod.listing)(top, phase)
    except (base.WaveError, config.ConfigError, plan_step.CannotRun) as e:
        sys.stderr.write("apex wave list: %s\n" % e)
        return 2
    if "--json" in got:
        print(json.dumps({"runs": rows}))
        return 0
    for row in rows:
        print(row)
    return 0


def do_check_base(argv):
    parsed = _parse(argv, (), ("--worktree",))
    if parsed is None or len(parsed[1]) != 1 or not base.SHA.match(parsed[1][0]):
        sys.stderr.write(CHECK_USAGE)
        return 2
    try:
        code, why = base.check_base(parsed[1][0], os.getcwd(), parsed[0].get("--worktree"))
    except base.WaveError as e:
        code, why = base.WRONG_BASE, str(e)
    if why:
        sys.stderr.write("apex base: %s\n" % why)
    if code:
        return code
    # The base is right: the agent's checks need the project's dependencies in this worktree, so the setup is part of step 0.
    try:
        result = worktree_setup.run(os.getcwd(), config.setup_commands(os.getcwd()))
    except worktree_setup.SetupFailed as e:
        return _setup_failed(str(e))
    except (base.WaveError, config.ConfigError) as e:
        return _setup_failed("worktree setup failed: %s" % e)
    worktree_setup.clear_failure(os.getcwd())
    if result["state"] != "none":
        sys.stderr.write(worktree_setup.summary(result) + "\n")
    return 0


def _setup_failed(line):
    """Exit 43: the line on stderr, and as a record in the worktree for the workflow (worktree_setup.record_failure)."""
    sys.stderr.write("%s\n" % line)
    worktree_setup.record_failure(os.getcwd(), line)
    return base.SETUP_FAILED


def do_setup(argv):
    parsed = _parse(argv, ("--force",), ())
    if parsed is None or parsed[1]:
        sys.stderr.write(SETUP_USAGE)
        return 2
    try:
        top = base.require_top(os.getcwd())
        result = worktree_setup.run(top, config.setup_commands(top), force="--force" in parsed[0])
    except worktree_setup.SetupFailed as e:
        sys.stderr.write("apex wave setup: %s\n" % e)
        return 1
    except (base.WaveError, config.ConfigError) as e:
        sys.stderr.write("apex wave setup: %s\n" % e)
        return 2
    print(worktree_setup.summary(result))
    return 0


def do_scratch(argv):
    parsed = _parse(argv, (), ())
    if parsed is None or len(parsed[1]) != 2 or not all(base.NAME.match(w) for w in parsed[1]):
        sys.stderr.write(SCRATCH_USAGE)
        return 2
    try:
        print(base.scratch(os.getcwd(), *parsed[1]))
    except base.WaveError as e:
        sys.stderr.write("apex scratch new: %s\n" % e)
        return 2
    return 0


def _ids(text):
    return [i.strip() for i in text.split(",") if i.strip()]


def _record(top, run, step, args, result, code):
    """Write the call's result to <apex folder>/runs/<run>/<n>-<step>.json and return the path."""
    folder = os.path.join(config.apex_dir(top), "runs", run)
    os.makedirs(folder, exist_ok=True)
    n = 1 + max([int(m.group(1)) for m in (re.match(r"(\d+)-", f) for f in os.listdir(folder)) if m], default=0)
    path = os.path.join(folder, "%d-%s.json" % (n, step))
    try:
        with open(path, "x", encoding="utf-8", newline="\n") as f:
            json.dump({"step": step, "exit": code, "args": args, "result": result}, f, indent=1)
            f.write("\n")
    except OSError as e:
        raise base.WaveError("cannot write %s: %s" % (path, e))
    return path


def _part_of(top, run):
    """The part folder the run's own files name (the newest call that had one), or None."""
    for rec in reversed(run_mod.steps(top, run)):
        if rec.get("args", {}).get("part_dir"):
            return rec["args"]["part_dir"]
    return None


def do_facts(argv):
    """`wave --part-dir D --facts`: the part's facts as text, from the part's runs (no run is named, and nothing is recorded: it only reads)."""
    parsed = _parse(argv, ("--facts",), ("--part-dir",))
    if parsed is None or parsed[1] or "--part-dir" not in parsed[0]:
        sys.stderr.write(USAGES["summary"])
        return 2
    try:
        top = base.require_top(os.getcwd())
        code, text = facts.build(top, parsed[0]["--part-dir"], run_mod.all_states(top), lambda run: run_mod.steps(top, run))
    except (base.WaveError, config.ConfigError, state.StateError) as e:
        sys.stderr.write("apex wave --facts: %s\n" % e)
        return 2
    sys.stdout.write(text)
    return code


def do_step(step, argv):
    """integrate, fix-round, cleanup, summary, report, review and findings: parse, run, print the JSON, record it."""
    if step == "fix-round":  # the one free-text option of the steps (the others carry fixed-shape lines): `--why-file`
        # eq: the file's text stays one word until the split below, which would else take one that begins with `--why=` for the option
        argv = textopts.expand(argv, ("why",), "apex " + routes.shown("wave", [step]), eq=True)
        if argv is None:
            return 2
        argv = [w for a in argv for w in (["--why", a[len("--why="):]] if a.startswith("--why=") else [a])]  # `--why=TEXT`, as `apex rounds --use=TEXT`
    if step == "summary" and "--facts" in argv:
        return do_facts(argv)
    flags = {"integrate": ("--final", "--update"), "fix-round": ("--mechanical",), "review": ("--security",), "summary": ("--json",)}.get(step, ())  # summary: JSON is its only output
    valued = {"integrate": ("--part-dir", "--run", "--findings"), "fix-round": ("--part-dir", "--why", "--run"),
              "cleanup": ("--run",), "summary": ("--run", "--part-dir"),
              "report": ("--part-dir", "--run", "--unit", "--line"), "review": ("--part-dir", "--run", "--from", "--to"),
              "findings": ("--run", "--verdicts")}[step]
    parsed = _parse(argv, flags, valued, many={"integrate": ("--branches",), "findings": ("--report",)}.get(step, ()))
    need = {"integrate": ("--part-dir", "--run") + (() if parsed and ("--final" in parsed[0] or "--update" in parsed[0]) else ("--branches",)), "fix-round": ("--part-dir", "--why"),
            "cleanup": ("--run",), "summary": ("--run",),
            "report": ("--part-dir", "--run", "--unit", "--line"), "review": ("--part-dir", "--run", "--from", "--to"), "findings": ("--run",)}[step]
    if parsed is None or parsed[1] or any(k not in parsed[0] for k in need) \
            or (step == "findings" and (("--report" in parsed[0]) == ("--verdicts" in parsed[0]))) \
            or ("--run" in parsed[0] and not _RUN_NAME.match(parsed[0]["--run"])) \
            or ("--findings" in parsed[0] and not _ids(parsed[0]["--findings"])) \
            or (step == "report" and not base.NAME.match(parsed[0]["--unit"])):
        sys.stderr.write(USAGES[step])
        return 2
    got = parsed[0]
    run, part = got.get("--run"), got.get("--part-dir")
    findings = _ids(got["--findings"]) if "--findings" in got else []

    def say(line):
        sys.stderr.write("apex %s: %s\n" % (routes.shown("wave", [step]), line))
    try:
        top = base.require_top(os.getcwd())
        if step == "integrate":
            branches = got.get("--branches", [])
            args = {"part_dir": part, "run": run, "branches": branches, "findings": findings, "final": "--final" in got, "update": "--update" in got}
            code, result = integrate.integrate(".", part, run, branches, findings, "--final" in got, say, "--update" in got, run_mod.steps(top, run))
        elif step == "fix-round":
            args = {"part_dir": part, "why": got["--why"], "mechanical": "--mechanical" in got}
            closing = bool(run) and integrate._closing(top, run)  # a closing run counts its own rounds
            code, result = integrate.fix_round(".", part, got["--why"], run_mod.steps(top, run) if closing or "--mechanical" in got else None, "--mechanical" in got)
            sys.stderr.write("rounds %s\n" % result["rounds"])
        elif step == "report":
            args = {"part_dir": part, "run": run, "unit": got["--unit"], "line": got["--line"]}
            code, result = report.judge(".", part, run, got["--unit"], got["--line"], run_mod.steps(top, run))
        elif step == "review":
            args = {"part_dir": part, "run": run, "from": got["--from"], "to": got["--to"], "security": "--security" in got}
            code, result = review.review(".", part, run, got["--from"], got["--to"], "--security" in got, run_mod.steps(top, run))
        elif step == "findings":
            part = _part_of(top, run)
            if part is None:
                raise base.WaveError("no call of run %s names a part: `apex wave review` comes first" % run)
            args = {"part_dir": part, "run": run, "report": got.get("--report"), "verdicts": got.get("--verdicts")}
            code, result = review.findings(".", part, run, got.get("--report"), got.get("--verdicts"), run_mod.steps(top, run))
        elif step == "cleanup":
            args = {"run": run}
            def keep(paths):  # the workers' reports go into the run's folder before their worktrees go
                for why in run_mod.keep_reports(top, run, paths):
                    say("report not kept: " + why)
            st = cleanup._refuse_live(top, run) or {}
            where = (st.get("args") or {}).get("checkout")  # the run's own checkout: its repo may not be this one's
            # a run that can still be resumed: its branch's lock, held until the worktrees are dealt with, so no resume starts while Orca is asked and the state written
            lock = run_mod.lock_branch(top, st["branch"]) if st.get("state") == "active" and st.get("branch") else None
            try:
                hold, release_errors = cleanup.retire(top, run)
                if hold is None:  # the run stayed active: what a resume needs stays
                    result = {"removed": [], "kept": [], "leftover": [], "scratch": []}
                else:
                    result = cleanup.cleanup(where if where and os.path.isdir(where) else ".", run, hold=hold, keep=keep)
            finally:
                if lock:
                    lock.close()
            if release_errors:
                result["release_errors"] = release_errors
            code = 0
        else:
            part = part or _part_of(top, run)
            args = {"run": run, "part_dir": part}
            code, result = integrate.run_summary(part, run, run_mod.steps(top, run), run_mod.load_state(top, run))
            if part is None:
                say("no --part-dir and no call of run %s names one: gate none" % run)
        if run and step != "summary":  # the summary only reads: a file of it would be taken for the end of the run (`cost`)
            _record(top, run, step, args, result, code)
    except (base.WaveError, config.ConfigError, state.StateError) as e:
        sys.stderr.write("apex %s: %s\n" % (routes.shown("wave", [step]), e))
        return 2
    print(json.dumps(result))
    return code


_HELD = []  # the locks this process holds to its end


def main(argv):
    # A driver names the lock of the step it starts: by it the next driver knows whether the step still runs. Taken before anything
    # is done, and out of the environment, since what the step starts is not the step.
    lock = os.environ.pop("APEX_STEP_LOCK", None)
    if lock:
        _HELD.append(sysutil.hold(lock, 10))  # a driver that asks holds it for an instant
    if argv and argv[0] == "prepare":
        return do_prepare(argv[1:])
    if argv and argv[0] == "run":
        return do_run(argv[1:])
    if argv and argv[0] == "list":
        return do_list(argv[1:])
    if argv and argv[0] == "close":
        return do_close(argv[1:])
    if argv and argv[0] == "cost":
        return do_cost(argv[1:])
    if argv and argv[0] == "check-base":
        return do_check_base(argv[1:])
    if argv and argv[0] == "scratch":
        return do_scratch(argv[1:])
    if argv and argv[0] == "setup":
        return do_setup(argv[1:])
    if argv and argv[0] in USAGES:
        return do_step(argv[0], argv[1:])
    sys.stderr.write("usage: apex wave [new|run|close|cost|list|merge|fix|remove|setup] ...   (apex base and apex scratch new are their own commands)\n")
    return 2
