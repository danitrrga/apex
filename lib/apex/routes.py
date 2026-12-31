"""The names of apex's commands: tool, object, verb (`apex phase new`), and the handler each one runs.

The one table. `bin/apex` reads it to route, to list and to refuse an old name; nothing else decides what a command is called.
It is data and imports nothing, so a command that is asked for loads only its own module.

A row is (new name, old name, module, handler arguments, help):
  - new name: the words after `apex`. An object alone (`wave`, `session`) is the object's default verb.
  - old name: what the command was called before the grammar (None: it did not change). It is refused: exit 2 and one line,
    `apex <old>: now 'apex <new>'`. That line is the only compatibility there is.
  - module, handler arguments: the file of lib/apex/commands/ and the words put before the user's arguments, so the handler keeps
    the argument parsing it always had.
"""

ROWS = [
    # one word
    ("model", None, "model", [], "the model for a role and size: <role> <size>"),
    ("path", None, "model", ["path"], "where a file of the plugin is, on any harness: <file relative to the plugin's folder>"),
    ("rounds", None, "rounds", [], "count a phase's implement-verify rounds against the cap: <dir> [--use MOTIVE | --reset MOTIVE] (or --use-file, --reset-file: PATH, - for stdin)"),
    ("stage", None, "stage", [], "change the stage of a phase where data/stages.json allows it (for work finished outside the steps, and only at the owner's word, a phase is closed with a why): <dir> <stage> [--why TEXT | --why-file PATH]"),
    ("verify", None, "verify", [], "run the project's checks on a clean tree at the exact commit and record the evidence: [--json] [--pr N]"),
    ("discuss", "discuss start", "discuss", ["start"], "what the discuss opens with, as one JSON: [--json] [--phase PHASE]"),
    ("panel", None, "panel", [], "this workspace's phase and its newest run, as one JSON: [--cost] [--prs]"),
    ("card", None, "card", [], "write a card of the chat as a page and print the line that shows it: KIND FOLDER [--words-file PATH|-] [--limit] [--pr N]"),
    # an agent as an Orca worker, for a session that has no `Agent` tool (Codex, agy)
    ("agent start", None, "agent", ["start"], "start a role's agent as an Orca worker with the brief in a file: <role> --brief FILE [--size S] [--agent A --model M] [--worktree P] [--title T]"),
    ("agent wait", None, "agent", ["wait"], "return once that worker settled, exit 0 when it succeeded, 3 when it asks, 124 past the timeout: <dispatch> [--timeout S]"),
    ("agent answer", None, "agent", ["answer"], "answer the open question `agent wait` returned: <dispatch> --body-file FILE (- for stdin)"),
    # the session, the phases, the milestones and the files of the state
    ("session", "state resolve", "state", ["resolve"], "which phase the session is in, binding it when exactly one is open: [--json] [--session ID]"),
    ("session attach", "state use", "state", ["use"], "bind the session to a phase folder, a subproject or the root"),
    ("phase list", "state list", "state", ["list"], "the milestones, phases and heals of a scope, with each phase's stage and whether a heal is open"),
    ("phase find", None, "state", ["find"], "the folder of a phase or part by its number, as in `v1 --phase 8.1` (`.1` only for a part): [vM --phase N[.K]] [--json]"),
    ("phase new", "state new-phase", "state", ["new-phase"], "make the next phase folder and bind the session to it"),
    ("phase remove", "state cancel", "state", ["cancel"], "delete a phase whose discuss was cancelled, and nothing else"),
    ("heal new", None, "state", ["new-heal"], "make the next heal folder (fixes and the small features that fix a problem) of the current milestone: <slug> [--milestone vN] [--subproject S]"),
    ("subphase new", "state new-subphase", "state", ["new-subphase"], "make the next subphase folder of a phase"),
    ("milestone new", "state new-milestone", "state", ["new-milestone"], "make the next milestone (or vN, vN.M) of a scope"),
    ("audit", None, "state", ["audit"], "the rows of a folder's audit log, as TSV under its header: <dir> [--kind K] [--last N]"),
    ("docs commit", None, "state", ["commit-docs"], "commit the .md and .tsv files, the demo/ pages and the board/ files of .apex/ in the main checkout and every file the documents branch tracks, or only those under PATH: -m MESSAGE [PATH...]"),
    ("docs branch", None, "docs_branch", [], "set this clone up to keep .apex/ on origin's apex-docs branch (project.docs_branch), once per clone"),
    # the plan
    ("plan lint", "plan check", "plan", ["check"], "lint the plan files of a phase: <dir> [--json]"),
    ("plan brief", None, "plan", ["brief"], "the brief the agent of a step runs: <dir> <premortem|plan|postmortem> [--head]"),
    ("plan status", None, "plan", ["status"], "the status line of a step once it has run: <dir> <premortem|plan|postmortem>; <dir> alone: where the whole chain stands"),
    # the parcel of a change: its tags and severity, and its review record
    ("tags list", None, "tags", ["list"], "the tag catalogue in force and where it came from: [--base REF] [--json]"),
    ("tags check", None, "tags", ["check"], "the parcel of base...HEAD, `<severity> [<tags>]: <why>`: [--base REF] [--phase DIR] [--labels a,b] [--json]"),
    ("tags audit", None, "tags", ["audit"], "warn where 10+ importers or a hook command put a file above its catalogue floor: [--base REF]"),
    ("tags sync", None, "tags", ["sync"], "list the catalogue's tags and severities missing as GitHub labels; --apply adds them, never edits or deletes: [--base REF] [--apply]"),
    ("tags label", None, "tags", ["label"], "put the parcel of base...HEAD on its PR as labels, a severity only raised: --pr N [--base REF] [--phase DIR]"),
    ("tags arm", None, "tags", ["arm"], "arm GitHub's auto-merge on a PR as the owner when the review gate would let it merge, else say why not: --pr N"),
    ("tags record", None, "tags", ["record"], "check a review record, or post it on the PR: (--check FILE | --post --pr N FILE) [--head SHA] [--base REF]"),
    ("tags judge", None, "tags", ["judge"], "for another program, in JSON: the severity and tags of paths, what patterns cover, a catalogue checked: --ask FILE"),
    # the UI walk
    ("walk start", None, "walk", ["start"], "start the app and a headless browser for a part's walk, and arm the run: --dir D --part N --round K [--repo P]"),
    ("walk stop", None, "walk", ["stop"], "close a run's browser sessions, remove its login and profiles and stop the app: --run R | --dir D"),
    ("walk browser", None, "walk", ["browser"], "drive the run's headless browser as one session, through the agent-browser verbs a walk may use: --run R SESSION VERB [ARGS...]"),
    ("walk converge", None, "walk", ["converge"], "turn the verifiers' verified-*.json of a run into fix.json (for apex wave run --fix) and contradicted.json: --run R"),
    # the factory: threads that run with nobody watching
    ("daemon start", None, "daemon", ["start"], "start the factory's daemon in the background, or say what is missing"),
    ("daemon run", None, "daemon", ["run"], "run the daemon in front, for a server's own service"),
    ("daemon stop", None, "daemon", ["stop"], "end the daemon; the drivers of the threads go on"),
    ("daemon status", None, "daemon", ["status"], "whether the daemon runs, and each thread with its status, what waits for the owner first"),
    ("factory build", None, "factory", ["build"], "make a thread from a plan made by hand, starting the daemon when it is off: <folder with plan.md>"),
    # a pull request
    ("pr status", None, "pr", ["status"], "one line for a PR: its state, checks passed of total, the Review gate, auto-merge and head: N"),
    ("pr wait", None, "pr", ["wait"], "wait on a PR and print that line with its outcome: exit 0 merged, 1 failed or conflicting or closed, 3 the owner's move, 124 still waiting at --timeout (1500 s), 77 no gh: N [--timeout S]"),
    # the waves of a part and the checkout an agent writes in
    ("wave", "wave summary", "wave", ["summary"], "did a run's gate pass (the default of `wave`): --run R [--part-dir D]; --part-dir D --facts: what a finished part left"),
    ("wave new", "wave prepare", "wave", ["prepare"], "prepare a part for `execute`: --part-dir D --branch W [...]"),
    ("wave run", None, "wave", ["run"], "run a whole part as Orca workers, with the flags of `wave new`, or resume one: --part-dir D --branch W [...] | --resume R"),
    ("wave close", None, "wave", ["close"], "close a phase: its parcel, and the one review record at the PR's head the gate accepts, posted with the labels: --phase D [--pr N]"),
    ("wave cost", None, "wave", ["cost"], "what a phase cost, per role, both budgets (the block `wave close` ends with): --phase D [--json]"),
    ("wave list", None, "wave", ["list"], "one line per run: id, part, branch, state, pid, open workers of the total, last step; `--json`: the same with the planned waves, the workers and the last events; `--phase D`: only the runs of that phase folder and its parts; `--open`: only the runs an update must wait for"),
    ("wave merge", "wave integrate", "wave", ["integrate"], "join the branches of a wave and run the gate: --part-dir D --run R (--branches B... | --final)"),
    ("wave report", None, "wave", ["report"], "judge an executor's report and say what comes next: --part-dir D --run R --unit U --line \"<last line>\""),
    ("wave review", None, "wave", ["review"], "write the briefs of a review pass: --part-dir D --run R --from A --to B [--security]"),
    ("wave findings", None, "wave", ["findings"], "read a review pass and say what comes next: --run R (--report \"<last line>\"... | --verdicts \"<last line>\")"),
    ("wave fix", "wave fix-round", "wave", ["fix-round"], "decide whether a failure may be fixed, spending a round: --part-dir D --why TEXT | --why-file PATH [--run R]"),
    ("wave remove", "wave cleanup", "wave", ["cleanup"], "remove what a run's waves left: --run R"),
    ("wave setup", None, "wave", ["setup"], "run the project's worktree setup in the current linked worktree: [--force]"),
    ("worktree phase", None, "worktree", ["phase"], "make the worktree of each repository of a phase, through Orca or git, and print {path, branch, id} per line: --phase D"),
    ("worktree seat", None, "worktree", ["seat"], "make the worktree of a second model's pre-mortem or post-mortem, under the phase worktree when one holds the phase branch, and print {path, branch, id}: --phase D --step premortem|postmortem"),
    ("worktree remove", None, "worktree", ["remove"], "remove a seat once the shared git setup is unchanged and it is clean; exit 3 on a change, 1 on a stray file: --path P"),
    ("base", "wave check-base", "wave", ["check-base"], "step 0 of an agent that writes: exit 42 unless the worktree starts at the commit: <sha> [--worktree P]"),
    ("scratch new", "wave scratch", "wave", ["scratch"], "the folder an agent writes its report and its TMPDIR in: <run> <unit>"),
]

# The names (first item of a row) of the commands that are in TypeScript: bin/apex starts src/door.mjs for them, and src/main.ts has
# each one. Their rows keep the form of the others.
TYPESCRIPT = {"daemon start", "daemon run", "daemon stop", "daemon status", "factory build"}

# A command that is gone with no new name: the words that name it, and the one line that says where its job went. Refused like an old
# name (exit 2, one line, `apex <words>: <text>`), so an agent that still calls it learns what to do instead.
_DECISIONS_NOW = "gone: a phase's decisions are lines of `## Decisions` in its context.md, and an ADR is a file in .apex/adr/"
GONE = {
    ("decision",): _DECISIONS_NOW,
    ("state", "decision"): _DECISIONS_NOW,
    ("project", "state"): "gone: use `apex pr status N` (one PR, its checks and its gate), `gh run list --branch <default> --limit 1` (the default branch's CI) "
                          "and the tracker's own tool (open issues)",
    ("wave", "revert"): "gone: undo a finding's commit with git's `revert <sha>` (its `Apex-Finding` trailer names the finding)",
    ("linear",): "gone: issues are in the project's own tracker, read and written with its own tool (`gh issue` where that is GitHub)",
}
# The one module whose handlers print their own argparse help for `-h` and `--help` after a verb: `route` leaves them that. For every
# other module the router answers with the object's table, so no handler runs (and none needs a key, a project or a configuration).
OWN_HELP = "state"

# The modules whose commands read or make plans, but for the ones of `wave` that only serve a worktree or a run: `bin/apex` starts none of
# them while the documents still have the folder's former name.
PLANS = ("state", "discuss", "plan", "rounds", "stage", "wave", "docs_branch", "card")
NO_PLANS = {"wave": ("list", "cleanup", "setup", "check-base", "scratch")}


def about_plans(module, handler_argv):
    return module in PLANS and (list(handler_argv) + [""])[0] not in NO_PLANS.get(module, ())


def words(name):
    return tuple(name.split())


def table():
    """{new words: row}, and {old words: new name} for every row whose name changed."""
    new = {words(r[0]): r for r in ROWS}
    old = {}
    for r in ROWS:
        if r[1] is not None:
            old[words(r[1])] = r[0]
    return new, old


def objects():
    """{object: [rows]} in table order: the groups of the listing."""
    out = {}
    for r in ROWS:
        out.setdefault(words(r[0])[0], []).append(r)
    return out


def refusal(argv):
    """The one line for an old name at the start of argv, or None when argv does not start with one."""
    _, old = table()
    for n in (3, 2, 1):
        key = tuple(argv[:n])
        if len(key) == n and key in old:
            return "apex %s: now 'apex %s'" % (" ".join(key), old[key])
    for n in (2, 1):
        key = tuple(argv[:n])
        if len(key) == n and key in GONE:
            return "apex %s: %s" % (" ".join(key), GONE[key])
    return None


def route(argv):
    """(module, handler argv) for argv without the leading `apex`. None when the first word is no object; ("verb?", object) when
    the object is known and its verb is not, or it has no default and none was given; ("help", object) for `apex OBJECT --help` and for `-h` or `--help` right after a verb."""
    new, _ = table()
    if not argv:
        return None
    obj, rest = argv[0], list(argv[1:])
    verbs = {w[1] for w in new if len(w) > 1 and w[0] == obj}
    if verbs and rest and rest[0] in ("-h", "--help", "help"):
        return "help", obj
    if rest and rest[0] in verbs:
        key, rest = (obj, rest[0]), rest[1:]
    elif (obj,) in new:
        key = (obj,)
    else:
        return ("verb?", obj) if verbs else None
    row = new[key]
    if rest and rest[0] in ("-h", "--help") and row[2] != OWN_HELP:  # `apex wave run --help`: help, and the handler never runs
        return "help", obj
    return row[2], row[3] + rest


def shown(module, handler_argv):
    """The new name of the command a handler was started as, for the messages it writes: `phase new` for module `state` and
    [`new-phase`]. The module's own name when no row has it."""
    best = None
    for r in ROWS:
        n = len(r[3])
        if r[2] == module and list(handler_argv[:n]) == r[3] and (best is None or n > len(best[3])):
            best = r
    return best[0] if best else module.replace("_", "-")
